# Compression, Encryption, and CPU vs. Storage/I/O Trade-Offs

## 1. A Record Can Shrink on Disk While Costing More CPU on Read

In NoSQL systems, data is typically stored across multiple nodes, replicated over the network, appended to logs, compressed inside data files, and served across thousands or millions of queries. At scale, **storage capacity**, **read/write I/O**, **network bandwidth**, and **CPU** are all finite resources.

Two mechanisms often placed side by side are:

- **Compression:** transforms representation to reduce bytes stored or transmitted, at the cost of CPU time for compression and decompression.
- **Encryption:** protects data confidentiality against parties lacking appropriate permissions or keys; typically adds CPU cost, key management, and metadata rather than shrinking size.

Compression and encryption have an important **ordering** relationship. Well-encrypted data has high entropy and rarely compresses further. Consequently, many systems compress data first and encrypt it when storing or transmitting. However, **compressing secret data together with attacker-controlled input can leak information via length**, so you must never apply "always compress before encrypting" mechanically.

Illustrative example: a NoSQL system stores 100 GiB of logical data. If compression shrinks the corresponding payload to 40 GiB, the system can cut bytes read/written on certain paths and reduce disk usage. Yet to read a record, it may have to read a block, decrypt, decompress, filter, and return the result. If CPU is already saturated, heavier compression can **raise p99 latency** even as disk usage drops.

Conversely, when slow storage or network bandwidth is the bottleneck, compression can **improve speed** because cutting bytes transferred saves more time than decompression CPU costs.

### Learning Objectives

After this lesson, you should be able to:

1. Distinguish compression across application, request, database, storage, backup, and replication layers.
2. Compute compression ratios, post-compression sizes, and estimate the CPU–I/O break-even point.
3. Explain why JSON with repeated keys compresses well while ciphertext and already-compressed data do not.
4. Choose compression algorithms by read/write workload, block size, latency, throughput, and operability.
5. Distinguish encryption **in transit**, **at rest**, **application/field-level**, and key-management mechanisms.
6. Understand compression–encryption ordering, AEAD, nonces, AAD, KMS, and related security risks.
7. Evaluate impacts on indexes, queries, caches, compaction, replication, backups, TTL, and restores.
8. Design benchmarks measuring CPU, I/O, space, p95/p99 latency, and total cost rather than looking only at compression ratio.

## 2. Start from the Data Path

A real NoSQL system can span these layers:

```mermaid
flowchart TD
    A["Application: object / JSON / binary"] --> B["Serializer / optional app compression"]
    B --> C["Optional application-level encryption"]
    C --> D["Client and TLS transport"]
    D --> E["NoSQL engine: parse, index, WAL/commit log"]
    E --> F["Database block/file compression"]
    F --> G["Encryption at rest / storage encryption"]
    G --> H["Disk / object store / SSTable"]
    E --> I["Replication / CDC"]
    H --> J["Snapshot / backup"]
    J --> K["Backup encryption and retention"]
```

This is a **conceptual** diagram, not a mandatory pipeline order for every engine. A service might encrypt at the storage layer before writing, compress per column family, compress during snapshots, or replicate in a different representation than final storage.

Answer three questions before enabling any option:

- **Which layer processes the bytes?** Application, database engine, disk layer, or network?
- **Which layer sees plaintext?** This governs filtering, indexing, and the threat model.
- **Which resource decreases, and which increases?** Storage, network, CPU, memory, latency, data copies, or operational complexity?

### 2.1. Multi-Layer Compression Ratios Do Not Add Simply

Suppose a serializer shrinks JSON from 1,000 bytes to 700 bytes, and a second compressor reduces 700 bytes to 500 bytes. Never add savings percentages across layers as "30% + 28.6% = 58.6%" without checking denominators.

The total remaining ratio is:

\[
r_{\text{total}} = \frac{500}{1{,}000} = 0.5
\]

Total savings are 50% relative to the original 1,000 bytes. A second compression pass may also yield almost zero reduction if data is already encrypted or well compressed.

### 2.2. The Same Record Has Multiple Size Measurements

| Concept | Meaning | Used for |
|---|---|---|
| Application payload | Bytes after serializer (JSON/Protobuf/BSON...) | Network, request size, serialization |
| Logical item size | Logical size per database rules | Item/document limits, unit-based billing if applicable |
| Compressed payload | Bytes after chosen compression algorithm | Estimating CPU and bytes moved/stored at that layer |
| Encrypted payload | Ciphertext + nonce/tag/header (if any) | Estimating security overhead |
| Physical storage | Actual disk/block bytes, including indexes/logs/metadata per scope | Capacity planning |
| Replicated footprint | Space across serving replicas | Cluster cost and fault tolerance |
| Backup footprint | Snapshots/full/incremental/logs, possibly with separate compression/dedup | Retention and DR forecasting |

A compression ratio measured on an export file cannot substitute directly for production SSTable or collection compression ratios, because input format and measurement scope differ.

## 3. Defining Compression Ratio and Savings Percentage

Let:

- \(U\): uncompressed size (*uncompressed bytes*);
- \(C\): compressed size (*compressed bytes*).

One representation:

\[
r = \frac{C}{U}
\]

- \(r = 0.4\) means the data shrinks to 40% of its original size.
- Savings are \(1 - r = 0.6\), or 60%.

Another representation is **compression factor**:

\[
f = \frac{U}{C} = \frac{1}{r}
\]

- \(f = 2.5\) means uncompressed data is 2.5× larger than compressed data.

**Avoid reporting confusion:** "compression ratio 2.5:1" and "compressed size ratio 0.4" describe the same effect with inverted numerator and denominator.

### 3.1. Example with 100 GiB and Three Replicas

Suppose 100 GiB of base data compresses at ratio \(r = 0.35\).

Compressed size:

\[
C = 100 \times 0.35 = 35\ \text{GiB}
\]

Space saved for **one copy**:

\[
100-35 = 65\ \text{GiB}
\]

Assuming **three full replicas** of that exact data with identical compression:

\[
S_{\text{uncompressed replicas}} = 3 \times 100 = 300\ \text{GiB}
\]

\[
S_{\text{compressed replicas}} = 3 \times 35 = 105\ \text{GiB}
\]

Theoretical savings: **195 GiB** before indexes, logs, metadata, compaction, snapshots, backups, disk headroom, and per-node skew.

Never treat 195 GiB as a guaranteed real-world saving. Inside a database, not all bytes compress with the same codec or ratio; indexes, WALs, tombstones, and backups can follow separate paths.

### 3.2. Logical-Capacity Billing May Not Drop

Some managed NoSQL services bill or enforce quotas by **logical item size**, read/write capacity units, and requests—not purely by compressed physical bytes on the provider's internal disks.

App-level compression can shrink item size seen by the service, yet can forfeit field indexing/filtering, consume CPU, and turn a readable item into an opaque binary blob.

Check your service's pricing and quota contract before assuming "50% compression = 50% lower bill."

## 4. Which Data Compresses Easily or Poorly?

Compressibility depends on **repetition, cardinality, and entropy**.

| Data | Compression tendency | Reason |
|---|---|---|
| JSON with repeated keys | Usually good | Field names, syntax, and repeated values |
| Structured log text | Usually good | Repeated message templates and prefixes |
| Events with similar values | Often good | Similar field types and nearby values |
| Same-type columnar data | Often very good | Adjacent values, dictionary, run-length, delta encoding |
| Random IDs or UUIDs | Usually poorer | Low local repetition |
| JPEG/PNG images, modern video | Usually little extra reduction | Already encoded with lossy/lossless codecs |
| ZIP/GZIP archives | Almost no further compression | Redundancy already removed |
| Ciphertext from valid AEAD | Practically incompressible | Indistinguishable from random noise |
| Tiny events | Can expand | Header/dictionary/block overhead |
| Nested, wide-variance payloads | Cannot guess from schema alone | Actual field distributions and contents decide |

Not all JSON compresses well. A JSON document carrying Base64-encoded compressed bytes or pseudorandom tokens may barely shrink. Measure representative samples rather than guessing from file extensions.

### 4.1. Entropy and Group Repetition

A document:

```json
{
  "tenantId": "t17",
  "deviceId": "d42",
  "type": "TEMPERATURE",
  "unit": "CELSIUS",
  "temperature": 28.4
}
```

When storing one million similar events, strings like `tenantId`, `deviceId`, `type`, `unit`, and property keys repeat continuously. A compressor operating across blocks containing many events exploits those patterns.

By contrast, compressing each small event **individually** with its own header and no shared dictionary yields far less benefit than compressing a multi-event block.

### 4.2. Row-Based vs. Column-Oriented Encoding

In column-oriented layouts, values of the same field sit next to each other:

```text
status: PAID, PAID, PAID, PAID, PENDING, PENDING, ...
amount: 100, 101, 100, 100, 102, 105, ...
```

Dictionary encoding, run-length encoding, and delta encoding excel here. Yet "wide-column NoSQL" and "columnar OLAP storage" are not synonymous; Cassandra, Bigtable, ClickHouse, and Parquet organize physical blocks differently.

Always tie compression choices to the storage engine's **actual layout** and access patterns.

## 5. Choosing Algorithms: Speed, Ratio, and Resources

Common codec families in storage and data pipelines:

| Algorithm/family | General profile | When to consider |
|---|---|---|
| **Snappy** | Prioritizes fast compress/decompress, moderate ratio | Fast read/write workloads with limited CPU |
| **LZ4** | Very focused on throughput/latency, non-maximal ratio | Low-latency data paths, SSTable/block compression |
| **Zstandard (Zstd)** | Broad level range, balances ratio and CPU via levels/dicts | Text/event data, storage, or backups |
| **zlib/DEFLATE** | Ubiquitous, wide compatibility, level-dependent ratio/CPU | Exports, medium workloads, legacy compatibility |
| **Gzip** | Container format based on DEFLATE | Widely exchanged files/objects/logs |
| **Brotli** | Strong on web/text payloads, level-dependent CPU | HTTP/static assets, certain pipelines |
| **Dictionary/RLE/delta** | Exploits within-column repetition | Columnar formats and specialized codecs |

This table shows **tendencies**, not fixed rankings. Any benchmark must specify the exact codec, level, block size, dataset, and library version.

### 5.1. Higher Compression Levels Are Not Always Better

Multi-level compressors trade off:

- Lower levels use less compression CPU with lower ratios.
- Higher levels shave extra bytes at higher compression CPU and time.
- Decompression speed does not always scale symmetrically with compression speed.
- In some codecs, dictionaries and window sizes affect memory footprint.

Never pick the highest level solely because disks are expensive. On read/write-heavy OLTP workloads, adding heavy compression CPU to the write path can spike tail latency or drop throughput.

### 5.2. Compression Dictionaries

Some algorithms support pre-trained dictionaries for homogeneous records. For tiny, repetitive records, dictionaries can dramatically improve ratios.

In return, you must manage:

- Dictionary version/ID embedded in payloads or metadata.
- Distributing dictionaries to all readers and workers.
- Backing up and restoring dictionaries alongside compressed data.
- Security scope if dictionaries were trained on sensitive data.
- Compatibility when rotating codecs or dictionaries.
- Ability to decode historical records years later.

A record storing only "compressed bytes" without codec, version, and dictionary ID can become **unreadable data** when libraries or configs change.

## 6. Per-Record, Per-Block, or Whole-File Compression?

### 6.1. Per-Record Compression

```text
Record A -> Compress(A)
Record B -> Compress(B)
Record C -> Compress(C)
```

Pros:

- Decompress one record without reading/decompressing neighbors.
- Easy to attach codec version to each value.
- Can pass compressed values between services under contract.

Cons:

- Many tiny headers.
- Misses cross-record repetition.
- High CPU overhead across millions of small records.
- App-level compression creates blobs whose inner fields the database cannot index or filter.

### 6.2. Per-Block Compression

```text
Block 1: [Record A | Record B | Record C | ...] -> Compressed Block 1
Block 2: [Record D | Record E | Record F | ...] -> Compressed Block 2
```

Pros:

- Exploits cross-record repetition.
- Cuts disk I/O for scans and range reads.
- Storage engine manages compression transparently without schema changes.

Cons:

- Reading one record may decompress an entire block.
- Large blocks increase CPU, temporary memory, and update write amplification.
- Small random reads across unrelated records waste decompression work.
- Block corruption can affect multiple records; requires checksums and recovery.

### 6.3. Whole-File / Snapshot Compression

Suited to exports, snapshots, or sequentially read archives, whereas random access requires index/block framing or decompressing large spans.

A tightly compressed file on disk **does not automatically imply** low API read latency. Random access differs fundamentally from streaming full backups.

### 6.4. Block Size Affects Ratio and Latency

Compare 4 KiB, 32 KiB, and 256 KiB blocks:

| Block | Potential advantage | Risk |
|---|---|---|
| Small | Random reads decompress less waste; low temp memory | Lower ratio, higher metadata overhead |
| Medium | Balances random reads and scans | Requires workload-specific benchmarking |
| Large | Higher ratio on homogeneous data | Reading 1 record processes many bytes; tail latency/RAM rise |

Never assume "256 KiB is always better than 32 KiB." Engines with block caches and prefetching have different optima.

## 7. CPU–I/O Model: When Does Compression Make Reads Faster?

Suppose a query must read \(U\) uncompressed bytes. With compressed size ratio \(r\), compressed bytes read are \(rU\).

Let:

- \(B\): effective storage read bandwidth (bytes/sec);
- \(D\): effective decompression throughput in **uncompressed bytes/sec**;
- \(r\): compressed size ratio.

A **non-pipelined, uncached model ignoring other overhead**:

\[
T_{\text{plain}} \approx \frac{U}{B}
\]

\[
T_{\text{compressed}} \approx \frac{rU}{B} + \frac{U}{D}
\]

Compression is faster in this model when:

\[
\frac{rU}{B}+\frac{U}{D}<\frac{U}{B}
\]

Simplifying:

\[
\frac{1}{D}<\frac{1-r}{B}
\]

Or:

\[
D > \frac{B}{1-r}
\]

This is a **theoretical throughput break-even point**, not a law of production latency.

### 7.1. Example Reading 4 GiB

Illustrative assumptions:

| Variable | Value |
|---|---:|
| Original data | \(U=4096\) MiB |
| Compressed ratio | \(r=0.4\) |
| Effective read bandwidth | \(B=500\) MiB/s |
| Decompression speed | \(D=1024\) MiB/s |

Uncompressed:

\[
T_{\text{plain}} = \frac{4096}{500}\approx 8.19\ \text{seconds}
\]

Compressed:

\[
T_{\text{compressed}}
= \frac{0.4\times4096}{500}+\frac{4096}{1024}
\]

\[
\approx 3.28+4.00=7.28\ \text{seconds}
\]

In this sequential model, reading compressed data is **~0.91 seconds faster** while cutting I/O bytes. If decompression is slower or CPU is busy, the outcome reverses.

In reality, I/O and decompression can pipeline, run across multiple cores, hit page caches, or incur network and query execution overhead. Always measure end-to-end.

### 7.2. The Bottleneck Can Shift from I/O to Decompression CPU

Suppose storage is very fast (e.g., NVMe bandwidth exceeding available decompression CPU). Saving I/O matters less while decompression CPU becomes the bottleneck.

In a cluster simultaneously serving queries, compacting, and replicating, compression/decompression CPU competes with:

- Query predicate evaluation.
- Serialization/deserialization.
- TLS encryption.
- Garbage collection.
- Background index maintenance.
- Read repair and replica coordination.
- Compaction, flushes, snapshots, and backup jobs.

Looking at disk I/O alone cannot predict p99 latency when CPU saturates.

### 7.3. What If Data Is Cached?

Some databases cache **decompressed data** in page/block caches; others cache **compressed blocks** or use multi-tier caches. On a cache hit, I/O savings approach zero on that path; decompression CPU either dominates (if caching compressed) or disappears (if caching uncompressed).

Understand your engine's cache design and inspect:

- Block cache hit/miss rates.
- Compressed vs. uncompressed cached bytes.
- Decompression operation counts.
- CPU usage and cache evictions.
- Warm-cache vs. cold-cache read latency.

## 8. CPU–I/O Model on the Write Path

Writes pass through serialization, validation, indexes, WAL/commit logs, optional compression, encryption, and replication.

Let \(E\) be compression speed in uncompressed bytes/sec and \(B_w\) be write bandwidth.

Simple sequential model:

\[
T_{\text{write, plain}} \approx \frac{U}{B_w}
\]

\[
T_{\text{write, compressed}}
\approx
\frac{U}{E} + \frac{rU}{B_w}
\]

If \(E\) is low, compression CPU can slow writes despite fewer bytes written. However, databases may compress during flushes or compaction **off the request latency path**, and not every write waits for compressed disk blocks.

### 8.1. Do Not Apply Direct Write Formulas to All LSM Engines

In many LSM systems, writes hit the log/memtable and flush/compact later. Compression often happens in the background:

```mermaid
flowchart TD
    A["Write request"] --> B["WAL / commit log"]
    A --> C["Memtable"]
    C --> D["Flush: create SSTable"]
    D --> E["Compress blocks per codec"]
    E --> F["SSTable on storage"]
    F --> G["Compaction reads + decompresses + recompresses"]
```

Thus compression may not add directly to per-request ACK latency the way synchronous app-side compression before `PUT` does, yet it still consumes background CPU/I/O and affects throughput, queueing, and tail latency.

### 8.2. Compaction Multiplies Recompression

In some workloads, the same data is:

1. Written to memtable/WAL.
2. Flushed to a compressed SSTable.
3. Read during compaction.
4. Decompressed and merged.
5. Recompressed into a new SSTable.
6. Potentially compacted several times before deletion.

Measure **write amplification** in total physical bytes and compression CPU over the data lifecycle, not just initial ingestion.

### 8.3. Does Compression Help Network Replication?

Sometimes, depending on the system:

- Some replication streams send uncompressed logical mutations.
- Some ship compressed blocks or files.
- Some use separate transport compression.
- Some managed services do not expose this setting.
- Rebalancing, repair, and streaming may use different formats/codecs than live writes.

To estimate replication bandwidth savings, measure **bytes transmitted per replica stream** rather than multiplying network traffic by SSTable compression ratios.

## 9. Compression and Durability Are Related, Not Synonymous

In the *Storage and Durability* chapter, distinguish three properties:

- **Compression:** shrinks byte representation.
- **Encryption:** protects confidentiality and, within cryptographic scope, integrity.
- **Durability:** ensures acknowledged changes survive and recover per the system's failure model.

A system can compress brilliantly yet lose data if it skips `fsync`, logging, or replication per contract. A fully encrypted system can still lose data if keys are lost or snapshots are inconsistent.

### 9.1. Links in the Durability Chain

A write may depend on:

- Write acknowledgment and consistency level.
- WAL/commit log or persistence mechanism.
- Replica/leader failover.
- Filesystem and storage guarantees.
- Checksums or integrity verification.
- Snapshots/backups and restores.
- Key management to decrypt backups.
- Corruption detection and repair procedures.

Compression often shrinks bytes across layers, making backups or replication faster. Yet **enabling compression never replaces redundancy, `fsync`, backups, or testing**.

### 9.2. Block Corruption and Checksums

If a few bytes in a compressed block corrupt, decompression can fail or corrupt multiple records in that block. You need:

- Checksums to detect corruption per product design.
- Authentication/integrity tags at the right cryptographic layer.
- Healthy replicas or backups for recovery.
- Metrics and alerts on block read errors.
- Runbooks distinguishing disk faults, corrupt compressed blocks, and wrong decryption keys.

**Checksums do not replace AEAD** against deliberate tampering, and AEAD cannot reconstruct lost bytes on its own. Place both inside a clear threat model.

## 10. Encryption in NoSQL: Protecting Against Whom?

Before enabling encryption, write a **threat model**: who are you preventing from reading data without authorization?

- Someone stealing physical disks or storage snapshots.
- Someone with access to backup files.
- Internal or Internet network eavesdroppers.
- Users authorized to query the database who must not see certain sensitive fields.
- Infrastructure operators.
- A compromised service or over-privileged client.
- An attacker tampering with data or responses in transit.

No single encryption layer solves all of these.

### 10.1. Encryption in Transit

TLS protects channels between clients and databases or between cluster components when properly configured and verified:

```text
App -- TLS --> Database endpoint
Node -- TLS --> Node
Worker -- TLS --> Object storage
```

TLS defends against eavesdropping and in-transit tampering within endpoint authentication boundaries. Once a legitimate endpoint decrypts traffic, data is still processed in endpoint memory.

Verify:

- Is TLS strictly enforced, with no silent downgrade?
- Are certificates and hostnames properly verified?
- Are inter-node and replica connections encrypted?
- Are secret/cert rotations and permissions managed?
- Are sensitive payloads kept out of logs?

Never enable "TLS compression" by habit. Compressing secrets alongside attacker-controlled data creates **length side channels**. Modern TLS avoids TLS-level compression; enable app-level compression only after a security review.

### 10.2. Encryption at Rest

Encryption at rest protects data on devices, volumes, files, or service storage:

```text
Database plaintext in memory
       |
       v
Storage engine / encryption layer
       |
       v
Encrypted blocks on disk
```

It protects data if disks, backups, or storage media are accessed without keys.

**Limitation:** anyone authorized to query through the database still reads plaintext if the engine holds decryption access. At-rest encryption does not replace database authorization, row/field access policies, or auditing.

### 10.3. Application-Level or Field-Level Encryption

An application can encrypt `phoneNumber`, `nationalId`, or a secret before sending it to the database.

```text
Application plaintext
     |
     v
App encrypt(value)
     |
     v
Database sees only ciphertext
```

Benefit: with independent key management where the DB lacks decryption rights, DB operators and DB compromise scenarios cannot directly read sensitive values.

Trade-offs:

- Database cannot filter, sort, or range-query on plaintext.
- Secondary indexes on ciphertext generally cannot serve original semantic queries.
- Deterministic encryption for equality queries risks leaking equality patterns.
- Key rotation, re-encryption, and record compatibility become complex.
- Application CPU and value sizes grow.
- If the app/server holding the keys is compromised, ciphertext can still be decrypted.
- Backups must coordinate with key protection and recovery procedures.

Design field-level encryption alongside access patterns—never bolt it on at the last minute for a field needing range queries.

### 10.4. Encryption Scopes

| Mechanism | Who typically sees plaintext? | DB queries on field | Risks / limitations |
|---|---|---|---|
| TLS | Both valid endpoints | Unchanged by TLS | Does not protect storage/backend after decryption |
| Disk/volume encryption | DB engine with decryption access | Usually unchanged | DB admins can still query |
| Database TDE/storage encryption | DB engine per contract | Usually unchanged | Does not enforce field-level authorization |
| App-level randomized encryption | App holding keys | Usually not directly queryable in plaintext | Hard to index, extra CPU, key management |
| Deterministic encryption | App/crypto tier holding keys | Can support equality by design | Leaks equality/frequency; unsuitable for low-cardinality fields |
| Specialized queryable encryption | Depends on scheme/product/version | Subset of queries supported | Specific limits, overhead, and leakage profiles |

Never label a setup "strong encryption" without specifying **key custody, attack model, leakage, and query semantics**.

## 11. Ordering Compression and Encryption: Why Usually Compress First?

### 11.1. Plaintext Has Structure; Ciphertext Does Not

For repetitive JSON:

```text
JSON 1,000 B
   |
   | Compression
   v
Compressed bytes 350 B
   |
   | Authenticated encryption
   v
Ciphertext + nonce + tag + header
```

If encrypted first:

```text
JSON 1,000 B
   |
   | Encryption
   v
Ciphertext ~ 1,000 B + overhead
   |
   | Compression
   v
Virtually no further reduction
```

Modern ciphers with proper nonces produce output statistically close to random noise; compressors find no useful structure to exploit.

### 11.2. Security Exception: Compression Oracle / Length Leakage

Suppose a single compressed region combines:

- A server-held secret, such as a session token.
- An attacker-controlled string, such as part of a request.
- A compressor running over both together.
- An attacker observing ciphertext or response lengths across probes.

The attacker can measure length changes when injecting guesses, inferring secret bytes via a **compression side channel**. CRIME and BREACH attacks illustrate this risk in specific web/protocol setups.

Therefore:

- Never compress secrets together with attacker-controlled data if lengths are observable and the threat model permits probing.
- Separate compression boundaries, disable compression on sensitive payloads, or apply vetted padding/policies after review.
- Do not assume a few bytes of padding defeat all length inference.
- Never turn "compress then encrypt" into an unconditional security dogma.

**Rule:** compressing before encrypting usually improves ratios, **yet always check length leakage and input provenance before deciding**.

### 11.3. App-Encrypted Fields Affect DB-Layer Compression

If an app writes randomized ciphertext into MongoDB or Cassandra, the storage engine sees high-entropy bytes in that field. DB-level compression struggles to shrink that field, even while surrounding plaintext fields in the same block still compress.

Systems with many app-encrypted PII fields therefore compress less than synthetic plaintext tests suggest. Benchmarks must use realistic post-serializer/post-encryption payloads at the right layer.

## 12. Encryption Overhead: Encrypted Data Is Slightly Larger

With AES-GCM and an illustrative envelope:

- 12-byte nonce.
- 16-byte authentication tag (128-bit tag).
- 1-byte format version.
- Ciphertext matching plaintext length (unpadded AES-GCM).

Minimum overhead in this example is:

\[
12 + 16 + 1 = 29\ \text{bytes}
\]

This excludes key identifiers, outer checksums, compression headers, alignment, metadata, or application record envelopes.

### 12.1. Small Records Pay High Relative Overhead

If a value is only 80 bytes before encryption:

\[
S_{\text{after}} = 80 + 29 = 109\ \text{bytes}
\]

Overhead is \(29/80 \approx \mathbf{36.25\%}\) of the original value.

For an 8 KiB value, the same 29 bytes are tiny. This explains why encrypting **millions of tiny fields individually** adds substantial metadata overhead, whereas encrypting larger blocks yields a cleaner footprint.

This is only an envelope illustration; real products use different schemes, tags, nonces, framing, and metadata.

### 12.2. Encryption Does Not Replace Compression or Index Tuning

Encryption adds CPU and modest bytes, yet the bigger performance hit is often **losing query paths**: encrypting `email` prevents the database from indexing plaintext emails. If the app must scan many items and decrypt to filter, CPU and read capacity spike far beyond AES math cost.

Design security alongside **access paths**, rather than only benchmarking `encrypt()` microseconds.

## 13. Key Management: More Critical Than Calling an Encrypt API

Encryption is not secure merely because you picked a popular cipher. **Who holds keys, when they are issued, and how they are recovered** defines the real threat model.

### 13.1. Never Hardcode Keys

Mistake:

```text
const secretKey = "my-production-secret-key";
```

Never place production keys in source code, test fixtures, documentation, container images, or logs. Once a key leaks, every ciphertext under it within scope is exposed.

### 13.2. Envelope Encryption

A common pattern:

1. Generate a **Data Encryption Key (DEK)** to encrypt the payload.
2. Wrap the DEK using a **Key Encryption Key (KEK)** protected by a KMS/HSM or trusted key manager.
3. Store ciphertext, codec metadata, and the wrapped DEK or key reference in the record/file.
4. Authorized readers unwrap the DEK per policy and decrypt the payload.
5. Rotating the KEK can avoid re-encrypting every payload under a new DEK.

```mermaid
flowchart LR
    A["Plaintext record"] --> B["Compress if safe & beneficial"]
    B --> C["Encrypt with DEK + AEAD"]
    C --> D["Ciphertext + nonce/tag + key metadata"]
    K["KMS/HSM managing KEK"] --> W["Wrap/Unwrap DEK"]
    W --> C
    D --> S["NoSQL / object storage / backup"]
```

Not every app needs to build custom envelope encryption. Many managed databases include at-rest encryption and KMS integration. Verify their protection scope before adding an extra app layer.

### 13.3. Types of Rotation

| Operation | Meaning | Do not confuse with |
|---|---|---|
| Rotate KEK/KMS wrapping key | Changes the KEK protecting DEKs per KMS contract | Automatically changing every DEK or ciphertext |
| Rewrap DEK | Re-wraps the same DEK under a new KEK | Re-encrypting payloads under a new DEK |
| Re-encrypt data | Reads/decrypts and re-encrypts with a new key/nonce | Merely updating key-ID metadata |
| Rotate TLS certificates | Replaces transport certificates | Rotating at-rest data encryption keys |
| Destroy key | Renders dependent ciphertext undecryptable if no key copy remains | Erasing all plaintext/ciphertext from storage |

Any rotation plan must cover **availability and restores**: deleting an old key while historical backups still rely on it renders those backups unusable.

### 13.4. Key IDs and Ciphertext Versioning

A data envelope might store:

```json
{
  "recordId": "U42",
  "encodingVersion": 2,
  "compressionCodec": "zstd",
  "encryptionAlgorithm": "AES-256-GCM",
  "keyId": "customer-data-key-v7",
  "nonce": "<base64>",
  "ciphertext": "<base64>",
  "tagLocation": "appended"
}
```

This illustrates **structural metadata**, not valid ciphertext or a universal product format. Use vetted APIs and formats, and authenticate critical metadata—for example via AEAD AAD or envelope integrity.

### 13.5. Losing Keys Means Losing Data

A "successful" backup without the key required to decrypt it cannot restore. Runbooks need:

- Key access inside DR environments.
- Key retention policies aligned with backup retention.
- Key rotation procedures that preserve readability of older data.
- Auditing of unwrap/decrypt calls.
- Recovery plans for region or account outages.
- Incident playbooks for key compromise.
- Restore drills proving data actually decrypts.

## 14. AEAD, Nonces, and Integrity

Use vetted, vendor-supported schemes such as **AES-GCM** or an environment-appropriate AEAD rather than inventing custom ciphers.

### 14.1. Authenticated Encryption

AEAD (*Authenticated Encryption with Associated Data*) simultaneously encrypts and verifies integrity/authenticity of ciphertext and AAD per contract.

For instance, AAD can bind:

- Tenant ID.
- Record ID.
- Record type.
- Format version or usage context.

If a record is copied into another identity or metadata is tampered with, decryption with mismatched AAD fails. Yet AAD protects only what the app passes and checks consistently; it **does not** replace database authorization.

### 14.2. Unique Nonces per Key

With AES-GCM, reusing the same nonce with the same key has severe cryptographic consequences. In designs using random nonces, generate them via a **cryptographically secure RNG** with sufficient length and know collision probabilities at scale.

When encrypting huge numbers of records under one DEK, enforce key/nonce rotation policies and usage limits. Never use short timestamps, unsynchronized per-node counters, or insecure PRNGs as nonces.

### 14.3. Never Decompress Before Authenticating

In a compress → encrypt pipeline, on read:

1. Parse envelope with strict size and version bounds.
2. Resolve the matching key and algorithm.
3. Verify AEAD tag and decrypt.
4. Decompress only after ciphertext authenticates.
5. Cap decompressed output size.
6. Deserialize and validate against current schema.

Feeding unauthenticated bytes into a decompressor expands attack surface. Moreover, **compression bombs** exploit extreme compression ratios to force huge RAM/CPU allocations, so always cap input and output sizes.

### 14.4. Checksums and AEAD Differ

- **Checksum:** detects accidental bit flips from transmission/storage faults; does not defend against deliberate tampering.
- **AEAD tag:** verifies ciphertext/AAD under a secret key, detecting unauthorized modification per scheme guarantees.
- **Content hash:** supports integrity/deduplication under assumptions, yet without keys/signatures does not authenticate origin.

A database may use storage checksums while another layer handles encryption. Never skip engine checksums just because the app uses AEAD, and never treat checksums as a security substitute.

## 15. Java Example: Compress Then Encrypt a Value

This example demonstrates **compress → AES-GCM encrypt → verify/decrypt → bounded decompress**. It runs on Java 17 using the standard library; the ephemeral generated key is **for demonstration only**, not production use. In real systems, keys come from proper key management and key ID/format metadata is stored for reading back.

```java
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.zip.DeflaterOutputStream;
import java.util.zip.InflaterInputStream;

public class CompressEncryptDemo {
    private static final byte FORMAT_VERSION = 1;
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;
    private static final int TAG_BYTES = TAG_BITS / 8;
    private static final int MAX_OUTPUT_BYTES = 16 * 1024 * 1024;
    private static final SecureRandom RNG = new SecureRandom();

    static byte[] compress(byte[] input) throws Exception {
        try (ByteArrayOutputStream out = new ByteArrayOutputStream();
             DeflaterOutputStream z = new DeflaterOutputStream(out)) {
            z.write(input);
            z.finish();
            return out.toByteArray();
        }
    }

    static byte[] decompressBounded(byte[] input) throws Exception {
        try (InflaterInputStream in = new InflaterInputStream(
                    new ByteArrayInputStream(input));
             ByteArrayOutputStream out = new ByteArrayOutputStream()) {

            byte[] buffer = new byte[8192];
            int n;

            while ((n = in.read(buffer)) != -1) {
                if (n > MAX_OUTPUT_BYTES - out.size()) {
                    throw new IllegalArgumentException(
                        "Decompressed payload exceeds limit"
                    );
                }
                out.write(buffer, 0, n);
            }
            return out.toByteArray();
        }
    }

    static byte[] seal(
            byte[] plaintext,
            SecretKey key,
            String recordIdentity
    ) throws Exception {

        // In real systems, validate input size before compressing.
        if (plaintext.length > MAX_OUTPUT_BYTES) {
            throw new IllegalArgumentException("Payload too large");
        }

        byte[] compressed = compress(plaintext);
        byte[] nonce = new byte[NONCE_BYTES];
        RNG.nextBytes(nonce);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
            Cipher.ENCRYPT_MODE,
            key,
            new GCMParameterSpec(TAG_BITS, nonce)
        );

        // AAD binds ciphertext to format version and record identity context.
        cipher.updateAAD(new byte[] { FORMAT_VERSION });
        cipher.updateAAD(
            recordIdentity.getBytes(StandardCharsets.UTF_8)
        );

        byte[] ciphertextAndTag = cipher.doFinal(compressed);
        return ByteBuffer.allocate(
                1 + NONCE_BYTES + ciphertextAndTag.length
            )
            .put(FORMAT_VERSION)
            .put(nonce)
            .put(ciphertextAndTag)
            .array();
    }

    static byte[] open(
            byte[] envelope,
            SecretKey key,
            String recordIdentity
    ) throws Exception {

        if (envelope.length < 1 + NONCE_BYTES + TAG_BYTES) {
            throw new IllegalArgumentException("Invalid envelope");
        }

        ByteBuffer input = ByteBuffer.wrap(envelope);
        byte format = input.get();
        if (format != FORMAT_VERSION) {
            throw new IllegalArgumentException(
                "Unsupported format: " + format
            );
        }

        byte[] nonce = new byte[NONCE_BYTES];
        input.get(nonce);

        byte[] ciphertextAndTag = new byte[input.remaining()];
        input.get(ciphertextAndTag);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
            Cipher.DECRYPT_MODE,
            key,
            new GCMParameterSpec(TAG_BITS, nonce)
        );
        cipher.updateAAD(new byte[] { format });
        cipher.updateAAD(
            recordIdentity.getBytes(StandardCharsets.UTF_8)
        );

        // Authenticate tag first; wrong key/AAD/ciphertext fails here.
        byte[] compressed = cipher.doFinal(ciphertextAndTag);

        // Decompress only after authentication and within output cap.
        return decompressBounded(compressed);
    }

    public static void main(String[] args) throws Exception {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256);
        SecretKey demoKey = generator.generateKey();

        byte[] original = (
            "{\"tenantId\":\"t17\",\"eventType\":\"TEMPERATURE\","
            + "\"deviceId\":\"d42\",\"value\":28.4}"
        ).getBytes(StandardCharsets.UTF_8);

        byte[] encrypted = seal(original, demoKey, "t17:event:E1");
        byte[] restored = open(encrypted, demoKey, "t17:event:E1");

        System.out.println("Before: " + original.length + " bytes");
        System.out.println("Envelope: " + encrypted.length + " bytes");
        System.out.println(
            "Restored matches: "
            + java.util.Arrays.equals(original, restored)
        );
    }
}
```

### 15.1. What Is Correctly Demonstrated?

- Encrypting the value **after compressing**.
- Generating a fresh nonce from a secure RNG for each encryption.
- Using a 128-bit AEAD tag verified by `Cipher.doFinal`.
- AAD binding ciphertext to version and record identity; the same identity is required on decrypt.
- Never decompressing before tag verification.
- Bounding output size to block basic decompression bombs.
- Not logging plaintext or keys.

### 15.2. What Is Missing Before Production?

- KMS/HSM and envelope encryption with key ID / wrapped DEK.
- Rotation, revoked keys, multi-region restores, and key metadata storage.
- Nonce-reuse prevention per key at production scale.
- Input ciphertext size caps and memory checks **before** allocating buffers.
- Classifying authentication, codec, corruption, and rate-limit errors.
- Compression-oracle/length-leakage review on real payloads.
- Caller authentication/authorization and record identity binding.
- Key caching, retrieval latency, and resilience during KMS outages.
- Unit/integration tests for huge payloads, bad tags, tampered AAD, and unsupported versions.
- Sensitive data in heap, GC, and memory diagnostics.
- Workload-appropriate codec selection (using `Deflater` here only because it ships in the JDK).

**Never copy this demo into production as a complete cryptographic protocol.** The goal is seeing boundaries and safeguards clearly, not hand-rolling a KMS or crypto framework.

### 15.3. Tiny Values Can Backfire

A short JSON value may barely shrink while adding 29 bytes of AES-GCM envelope. Consequently, post-`seal` bytes can be **larger** than the original payload.

Applications can adopt a policy "only compress values above a size threshold where compression saves bytes," recording `compressionCodec = none` vs. `deflate` in metadata so readers decode properly. Also check length side channels when selectively compressing sensitive data.

## 16. Compression and Encryption Layers Across Common NoSQL Systems

Never assume every system toggles codecs in the same place. Options vary by version, engine, and managed service; consult official product docs before configuring.

### 16.1. MongoDB / WiredTiger

MongoDB uses WiredTiger in many deployments, managing data and index compression internally. Commonly cited compressors include Snappy, zlib, and Zstandard, with availability/options varying by version and deployment.

In MongoDB, distinguish:

- Collection/block compression inside the storage engine.
- At-rest encryption per deployment or managed service features.
- TLS protecting connections.
- Client-Side Field Level Encryption (CSFLE) or Queryable Encryption where supported.
- Network compression when client/driver and server are configured accordingly.

With CSFLE, client-generated ciphertext reduces storage compression effectiveness on those fields. Plaintext filter queries also do not work automatically on ciphertext; supported queries depend on scheme, driver, and version.

**Recommended check:** inspect deployment storage/compression metrics and query performance, comparing encrypted-field documents against representative unencrypted ones; never measure ratios on a JSON dump and attribute them to WiredTiger.

### 16.2. Apache Cassandra

Cassandra stores data in SSTables and supports table-level compression per version format/settings. LZ4 is widely used; check exact algorithms, options, and defaults in version docs.

Illustrative CQL **showing a configuration property** (verify against your version):

```sql
CREATE TABLE sensor_events (
    tenant_id text,
    device_id text,
    bucket_day date,
    observed_at timestamp,
    event_id uuid,
    payload blob,
    PRIMARY KEY (
        (tenant_id, device_id, bucket_day),
        observed_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    observed_at DESC,
    event_id DESC
)
AND compression = {
    'class': 'LZ4Compressor',
    'chunk_length_in_kb': '64'
};
```

This configures **SSTable data compression**; it does not mean commit logs, hints, network replication, and backups all use the exact same codec.

Verify:

- Pre/post SSTable sizes, partition sizes, and block cache behavior.
- Flush/compaction/decompression CPU.
- Impact on read latency and read amplification.
- Repair/streaming times and bandwidth.
- Tombstones/TTL, compaction, and recovery.
- Whether altering compression requires rewriting existing SSTables to take effect on old data.

For encryption at rest, self-managed Cassandra or managed deployments may rely on filesystem, storage, or service-level encryption. Verify actual capabilities rather than assuming "Cassandra natively has full TDE identical to database X."

### 16.3. RocksDB / LSM-Based KV Engines

RocksDB commonly allows per-level or per-file compression via its APIs and integrations. Supported codecs typically include Snappy, LZ4, Zstd, and others depending on build options.

Common pattern:

- Newer/hot levels prefer fast codecs.
- Older/cold levels may use higher-ratio codecs.
- Compaction moves data across levels, decompressing and recompressing.
- Dictionaries and compression options affect CPU and memory.
- Block cache determines how many reads actually decompress.

Never apply RocksDB per-level tuning to a managed service built on RocksDB that **does not expose** those knobs; managed offerings may control them internally.

### 16.4. Amazon DynamoDB

DynamoDB is a managed NoSQL service offering encryption at rest per service capabilities and supported key-management options. Applications do not get a generic "swap SSTable compressor" knob as in self-hosted engines.

If the application compresses a large attribute and stores it as binary:

- Include version/codec metadata.
- Pay extra app CPU on writes/reads to compress/decompress.
- Attributes inside the compressed blob can no longer be indexed or filtered by DynamoDB like top-level attributes.
- Account for item sizes, API limits, and billing models based on how DynamoDB meters size.
- App-level encryption adds similar trade-offs and loses queryability.
- GSI projections, replication, TTL, and backups/PITR operate under service contracts.

A common pattern is compressing only a **large, non-filtered payload**, keeping partition/sort keys and queryable metadata separate.

### 16.5. Redis

Redis is primarily an in-memory data store; distinguish:

- Data in RAM.
- Persistence via RDB/AOF per configuration.
- Replication to replicas.
- TLS in transit.
- Application-side value compression if needed.

Some persistence formats have version/config-specific compression options, which does not mean live in-RAM values are compressed identically to snapshots. If the app compresses JSON before `SET`:

- RAM for values may shrink in some cases, while key/object metadata overhead remains.
- Each `GET` adds app-side decompression CPU.
- Data-type commands (hash/list/set/sorted set) no longer operate on JSON compressed into an opaque blob.
- TTL, eviction, RDB/AOF, and replication still need separate measurement.

For small Redis caches, compressing 100-byte values rarely beats CPU and header costs. For large, rarely mutated values, compression is worth benchmarking.

### 16.6. Bigtable, HBase, and Column-Family Systems

Systems with row keys, column families, and cells may configure compression per family, block, or storage layer depending on the product.

Distinguish:

- A column family holding cold/large values can use a different policy than hot metadata families, where supported.
- Compression affects scans and random row reads differently.
- Once the app encrypts a blob, the engine cannot exploit redundancy inside it as well as plaintext.
- Managed cloud offerings may restrict changing compression codecs.
- Backups/exports and replication follow semantics independent of data-block compression.

Never equate Bigtable with Cassandra merely because both are wide-column NoSQL; storage formats and configurability differ.

## 17. How Compression Helps Backups and Disaster Recovery

Backups typically involve huge byte volumes, cross-region bandwidth, object storage, and long retention. Stronger compression can save substantial cost when backups run in batches outside user request latency paths.

### 17.1. Backups Favor Throughput Over Request p99

Examples:

- Production OLTP prioritizes fast codecs to keep latency low.
- Nightly exports/backups can use higher-ratio codecs within dedicated CPU budgets.
- Cold archives tolerate slower decompression if restores are rare.
- Check **RTO**: tiny backups that take too long to decompress during restore can still breach recovery targets.

Never pick backup compression purely by disk size. Run real restore drills.

### 17.2. Compress Before Encrypting Backups

Conceptual workflow:

```text
Consistent export/snapshot
 -> Compression (if safe/applicable)
 -> Encryption with authenticated format
 -> Offsite backup storage
 -> Verification and retention
```

However, not all cloud backups follow this exact sequence. A low-level encrypted volume snapshot may still undergo service-specific block handling/deduplication or face cross-account/region key restrictions.

When backups already hold app-encrypted ciphertext, post-hoc compression barely shrinks them. To reduce size, systems often compress **before app-level encryption**, or use compatible backup/dedup features without exposing plaintext outside the threat model.

### 17.3. Restores Can Be Blocked by Old Codecs or Keys

If a backup was compressed with an old codec/dictionary version and encrypted with a rotated or destroyed key, having all backup files still fails to guarantee recovery.

Restore runbooks need:

- Recovery point milestones and integrity checks.
- Schema/serializer versions.
- Codec and dictionary versions.
- Encryption algorithm, key IDs, and key access.
- Compatible engine/tool versions.
- Decompression time, I/O, CPU, and temp storage requirements.
- Import/replay steps and business invariant verification.

Preserving decoding metadata is just as vital as preserving payloads.

## 18. Query and Index Trade-Offs Introduced by Encryption

### 18.1. Randomized Encryption and Equality Filters

Suppose an application previously ran:

```text
Find User WHERE email = "an@example.test"
```

If the app stores `emailEncrypted` using AEAD with a fresh random nonce per write, the same plaintext produces different ciphertexts. Querying by re-encrypting the search email and comparing ciphertexts **fails on a normal equality index**.

Options to evaluate:

- Dedicated keyed lookup tokens / HMAC with independently protected keys, if threat model and data allow.
- Products offering vetted queryable encryption.
- Storing a less-sensitive lookup index if policy permits.
- Routing lookups by ID rather than email.
- Decrypting in app memory after narrowing candidates via unencrypted fields.

Never roll homegrown deterministic encryption or unsalted/unkeyed email hashes thinking email is hidden: email domains are predictable and vulnerable to dictionary attacks.

### 18.2. Deterministic Encryption and Equality-Pattern Leakage

If identical plaintexts map to identical ciphertexts, an equality index works, yet it leaks **which records share equal values** to observers of ciphertext; frequency distributions also leak.

For low-cardinality attributes like `gender`, `status`, `countryCode`, or region codes, frequencies are trivial to infer. Never say "nobody knows the key so it's safe" when your threat model must defeat frequency analysis.

### 18.3. Range/Sort Queries and Encryption

Standard AEAD does not preserve numeric or date order. If you encrypt `amountMinor`, the database cannot use a standard B-tree/range index to query `amountMinor > 1_000_000` over plaintext.

Specialized schemes support limited encrypted queries with specific costs and leakage models. Never invent custom "order-preserving encryption" just to keep sorting; perform formal security review and use vetted tools.

### 18.4. Compressing a JSON Blob Also Breaks Queryability

It is not only encryption. If you compress an entire JSON document and store:

```json
{
  "id": "U42",
  "codec": "zstd",
  "payload": "<compressed-binary>"
}
```

the database cannot filter directly on `payload.address.city` as with structured JSON unless another index/path exists.

A common **hybrid** layout:

```json
{
  "id": "U42",
  "tenantId": "t17",
  "createdAt": "2026-11-14T08:00:00Z",
  "status": "ACTIVE",
  "payloadCodec": "zstd",
  "encryptedPayload": "<binary>"
}
```

Queryable metadata stays separate while sensitive/bulky fields are encrypted/compressed. Still, audit exposed metadata against your threat model—not every attribute may remain plaintext.

## 19. Caches, Memory, and Garbage Collection

Compression can reduce disk I/O while increasing pressure on other resources.

### 19.1. Temporary Memory During Decompression

Decompressing a 2 MiB blob can allocate:

- Input ciphertext buffer.
- Decrypted compressed buffer.
- Decompressed buffer.
- Deserialized object graph.
- Response serialization/copy buffers.

If every stage allocates a copy on heap, peak memory far exceeds final payload size.

In the JVM, this drives up allocation rate and GC pressure, inflating p99 latency. Evaluate streaming decoders, bounded pooling, payload caps, and zero-copy/buffer reuse where supported.

### 19.2. Cache Compressed or Uncompressed?

Common cache patterns:

| Cache model | Advantage | Trade-off |
|---|---|---|
| Cache decompressed plaintext | Fast read hits, no per-hit decompression | Higher RAM; sensitive plaintext in cache memory |
| Cache compressed bytes | Lower RAM if ratio is good | Decompression CPU on every hit |
| Cache ciphertext | Limits plaintext exposure in cache tier | Must decrypt and access keys on every hit |
| Cache deserialized objects | Avoids deserialization | GC/object memory overhead, mutable state risk |

Never choose "compress the cache" just to save RAM: a CPU-bound service may run far better caching uncompressed hot records while compressing cold storage.

### 19.3. Higher CPU Can Force Autoscaling

In the cloud, cutting disk by 30% may not offset doubling compute instances to decompress during peak hours. Real cost:

\[
C_{\text{total}}
=
C_{\text{storage}}
+
C_{\text{compute}}
+
C_{\text{network}}
+
C_{\text{ops}}
+
C_{\text{risk}}
\]

Here \(C_{\text{risk}}\) conceptually reminds us that latency, recovery failures, and security exposures also carry real cost even before being quantified.

## 20. Hot/Cold Data Design by Workload

Not all data needs the same codec, level, or encryption scheme.

IoT example:

| Data type | Access pattern | Considerations |
|---|---|---|
| Latest sensor state | Extremely frequent reads, tiny values | May skip per-value compression; prioritize latency |
| Last 7 days of events | Continuous writes, reads by device/time | Fast codec, matched block size |
| 1–12 month events | Low writes, batch scans/analytics | Stronger compression ratio, cold tier |
| Aggregated reports | Columnar data, batch | Columnar encoding + tailored compression |
| Image/video attachments | Already compressed | Avoid wasteful recompression |
| Sensitive fields | Strict access control | Threat-model encryption, potentially trading queryability |

### 20.1. Hot Tier

Characteristics:

- Continuous reads and writes.
- Strict p99 targets.
- Prefers light CPU and fast random access.
- Caches work best with right-sized blocks.

Favor fast compressors or compress only large payloads, depending on product.

### 20.2. Cold Tier

Characteristics:

- Infrequent access.
- Stable data, often batch-processed.
- Storage and transfer dominate costs.
- Restore latency has separate SLAs.

Heavier compression works well here, provided long-term decoding and RTO remain verified.

### 20.3. Tiering Has Migration Cost

Compaction or tiering transitions must:

- Read data from hot storage.
- Decompress or decode old format.
- Recompress/rewrite in the new codec.
- Encrypt and update metadata.
- Transfer across network/storage.
- Preserve versions, rollback safety, and checksums.

Never assume "switching codecs today" immediately shrinks all historical data; older data often rewrites only when compaction or migration runs.

## 21. Compression and Encryption in Replication and Backups

A distributed system holds multiple copies and logs. Separate each cost line.

### 21.1. Replication Factor Is Not Compression Factor

If compressed data takes 35 GiB with three replicas, base footprint is roughly 105 GiB **for identically replicated data**, yet:

- Per-node metadata and logs differ.
- Sharded topologies do not put 3 copies of the entire dataset on each node.
- Replicas may compress differently by block/version.
- Snapshots/backups may use copy-on-write or deduplication.
- Network replication may ship uncompressed mutations.

Use cluster-wide metrics rather than multiplying blindly.

### 21.2. Replica/Region Encryption Keys

A multi-region cluster may enforce distinct key policies. On failover, surviving replicas must still decrypt served data. Cross-region backups/restores also need valid key grants in the target region.

If all nodes depend on one KMS in a downed region, a replica with intact disks may still fail to serve if it cannot unwrap keys. **Key services are an availability dependency.**

### 21.3. Backup Retention and Crypto-Erasure

Some designs destroy specific keys to render encrypted data unreadable. Yet "destroying a key" works only within strict boundaries:

- No usable key copy or wrapped DEK remains.
- No plaintext persists in caches, logs, exports, search indexes, or external data lakes.
- Keys shared with retained records are not destroyed.
- KMS deletion schedules and audit proofs are explicit.
- Backups/restores do not need that key for valid surviving data.

Never claim crypto-erasure equals **physically erasing every byte** or fulfilling every compliance duty without verification.

## 22. A Reusable Benchmark Matrix

Problem: a `sensor_events` collection holds 50 million records averaging 800 logical bytes/record, mostly JSON text—70% writes, 20% time-range reads, and 10% ID lookups. All figures are **hypothetical data for designing an experiment**.

Compare three setups:

- **A:** no compression at the target layer.
- **B:** fast codec (e.g., LZ4/Snappy per engine).
- **C:** higher-ratio codec (e.g., a suitable Zstd level).

If also evaluating field-level encryption, separate it into its own experimental axis to isolate cost drivers.

### 22.1. Input Data Must Be Representative

Include:

- Small, median, and p99 large records.
- Skewed tenant/device load.
- Both repetitive JSON fields and high-entropy fields.
- A realistic share of pre-compressed payloads like images/files.
- Aging records, TTLs, and tombstones as in production.
- Backfill and late-arriving event load.
- Hot and cold cache regimes.
- Realistic read/write ratios and peak QPS.

Never benchmark compression ratio on one million copies of `"hello"`: unrealistically compressible inputs make ratios look great while misrepresenting production.

### 22.2. Mandatory Metrics

| Group | Metrics | Why needed |
|---|---|---|
| Capacity | Logical bytes, compressed physical bytes, index bytes | Shows where space is saved |
| Reads | Read latency p50/p95/p99, QPS, bytes read | Exposes tail latency and throughput |
| Writes | Write latency p50/p95/p99, ACK rate, retries | Exposes write-path pressure |
| CPU | User/system CPU, compressor/decompressor CPU | Spots bottleneck shifts |
| Memory | Heap/RSS, allocation rate, GC pauses, cache hit rate | Measures decompression overhead |
| Storage | IOPS, read/write MB/s, queue depth | Pinpoints I/O bottlenecks |
| LSM | Flush/compaction time, bytes rewritten | Quantifies background costs |
| Network | Replica bytes, client transfer, cross-region traffic | Verifies bandwidth savings |
| Encryption | Crypto CPU, key retrieval latency, failures | Identifies KMS bottlenecks |
| Backups | Backup size/duration, restore throughput/RTO | Protects DR targets |
| Reliability | Checksum/decrypt errors, timeouts, OOMs | Surfaces errors and safety limits |

### 22.3. Measure Compression and Encryption Separately

Use a 2×3 matrix to avoid mixing root causes:

| Setup | No compression | Fast codec | Higher-ratio codec |
|---|---|---|---|
| No app-level encryption | A0 | B0 | C0 |
| App-level AEAD on payload | A1 | B1 | C1 |

Database at-rest encryption may always be enabled by service policy; if it cannot be turned off, document it as a shared baseline. Keep query/write mix, page sizes, and batching constant across runs.

Never disable data protections in production just to benchmark if policy forbids it; use test environments with synthetic data and proper permissions.

### 22.4. Separate Warm-Up from Steady State

Run in phases:

1. Load a sufficiently large dataset.
2. Wait for or control background compaction/index builds per test design.
3. Measure cold-cache reads.
4. Warm caches under consistent load.
5. Measure steady-state throughput/latency.
6. Run peak write/read mix.
7. Run concurrent background compaction/backups.
8. Execute a restore drill on a real backup.
9. Repeat enough times to observe variance.
10. Record exact codec, database, hardware, and config versions.

A 30-second benchmark right after inserting misses background CPU and compaction later.

### 22.5. Interpreting Results Properly

**Hypothetical** example:

| Metric | A: uncompressed | B: fast codec | C: high ratio |
|---|---:|---:|---:|
| Dataset physical bytes | 100 GiB | 52 GiB | 35 GiB |
| Average CPU under load | 45% | 57% | 82% |
| Read p95 | 28 ms | 24 ms | 32 ms |
| Read p99 | 65 ms | 60 ms | 115 ms |
| Write p95 | 18 ms | 21 ms | 37 ms |

The conclusion is not "C is best because it saves 65 GiB." Here:

- B cuts footprint substantially and improves read p95/p99.
- C shrinks disk further, yet pushes CPU and latencies up sharply.
- If the p99 SLA forbids 115 ms, C is unsuitable for the hot tier.
- For batch cold backups off the request path, C may still shine.

**Do not treat this table as measurements of Cassandra, MongoDB, or any specific codec.** It illustrates multi-metric decision-making.

## 23. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| "Stronger compression is always better" | CPU and p99 can surge | Benchmark ratio alongside latency/throughput |
| "60% compression cuts total bill by 60%" | Ignores CPU, indexes, replicas, billing units, backups | Model total cost across actual resources |
| Inferring SSTable ratio from a JSON export | Storage layouts differ | Measure physical bytes at the exact layer |
| Compressing 80-byte documents individually | Headers/CPU outweigh savings | Set thresholds and use blocks/dictionaries |
| Compressing ciphertext | Nearly zero gain | Check pipeline order and length side channels |
| Always compressing secrets + untrusted input before encrypting | Risks length leakage | Assess compression oracles and isolate data |
| Enabling TLS only and thinking disks are encrypted | TLS does not protect storage | Add at-rest encryption per threat model |
| Enabling disk encryption only and thinking DB admins can't read | Engine holds decryption access | Use authorization and field/app encryption if required |
| Hand-rolling deterministic encryption for queries | Leaks equality/frequency; crypto flaws | Use vetted queryable solutions |
| Encrypting filtered/ranged fields while keeping old queries | Indexes stop working as before | Design access patterns and schemes upfront |
| Hardcoding encryption keys | Keys leak via repos/images | Use KMS/HSM, least privilege, audits |
| Reusing AES-GCM nonces | Catastrophic confidentiality/integrity risk | Safe nonce policies and key limits |
| Skipping tag verification before decompressing | Expands attack surface | Verify AEAD first, cap output size |
| Omitting codec/key versioning | Old records become unreadable | Envelope metadata, migration, retention |
| Destroying old keys before backup retention ends | Backups fail to restore | Tie key lifecycle to backups |
| Measuring write ACK and concluding compression takes zero CPU | CPU runs during flush/compaction | Monitor background work |
| Assuming disk compression compresses replication traffic | Different layers use different codecs | Measure replica network bytes |
| Ignoring compaction | Write amplification exceeds budgets | Benchmark steady state and peaks |
| Extrapolating warm-cache results to cold scans | Misses true I/O and decompression cost | Test both warm and cold caches |
| Forgetting PII in backups/indexes/logs | Sensitive data persists | Inventory, encrypt, enforce retention and purges |
| Compressing payloads into blobs without query planning | Loses field filters/indexes | Keep query metadata or separate read models |
| Picking a codec unsupported in DR environments | Restores fail even with intact backups | Retain decoders/dictionaries and drill restores |

## 24. Decision Process for Compression and Encryption

```mermaid
flowchart TD
    A["Describe workload, data, and threat model"] --> B{"Is data structurally compressible?"}
    B -->|Unknown| C["Sample and measure ratio/CPU"]
    B -->|Yes| C
    B -->|No or already compressed| D["Evaluate whether extra compression helps"]
    C --> E{"Are I/O/storage/network the bottleneck?"}
    E -->|Yes| F["Test fast codec, appropriate block size"]
    E -->|No| G["Prioritize latency/CPU; consider skipping that layer"]
    F --> H["Benchmark read/write/compaction/restore"]
    G --> H
    D --> H
    H --> I["Design encryption per threat model"]
    I --> J["Check compression-oracle risks, index/query impact, key custody"]
    J --> K["Canary/rollout with rollback"]
    K --> L["Monitor CPU, I/O, p99, backups, decode errors"]
```

### Step 1 — Inventory Data and Access Paths

For each dataset:

- Payload sizes: p50/p95/p99/max?
- Already compressed or encrypted upstream?
- Which fields need filtering, sorting, or indexing?
- Mostly random point lookups or range scans?
- Read/write ratio?
- Hot vs. cold retention durations?
- Replication, cross-region, backups, exports?
- Per-field PII/confidentiality requirements?

### Step 2 — Pick Compression Scope

Candidates:

- Application payload values.
- Network transport.
- Database collections/tables/SSTables/blocks.
- Object storage/archives.
- Backup files.

Never stack compression across multiple layers without measuring—recompressing burns CPU for minimal byte savings.

### Step 3 — Pick Encryption Scope

Specify:

- In-transit TLS across clients, nodes, and services.
- At-rest encryption for primaries, replicas, backups, and object storage.
- Field/app-level encryption where separate key custody is required.
- KMS grants, rotation, and auditing.
- Restore compatibility with historical keys/dictionaries.
- Impact on indexes, queries, pagination, search, and schemas.

### Step 4 — Test Under Realistic Load

Measure:

- Ratios and physical footprint.
- Compression, decompression, and crypto CPU.
- IOPS and throughput.
- Read/write p95/p99.
- Compaction/flush CPU.
- GC and caches.
- Replication network bytes.
- Backup duration and restore RTO.

### Step 5 — Deploy and Roll Back Safely

- Version every new format/encryption change.
- Upgrade readers before writers emit incompatible formats.
- Handle legacy formats and unknown codec/key IDs cleanly.
- Roll out per collection/table/tenant where supported.
- Ensure app rollbacks do not break reading newly written payloads.
- Retain old keys, dictionaries, and decoders through retention.
- Verify new indexes and backups before retiring old data.

## 25. Hands-On Exercises

### Exercise 1 — Computing Compression Ratios

A NoSQL table holds 800 GiB of logical data that compresses down to 280 GiB.

**Tasks:**

1. Compute \(r = C/U\).
2. Compute space savings percentage.
3. Compute compression factor \(f=U/C\).
4. Assuming RF=3 with identical copies, estimate base footprint before overhead.

**Hint:**

\[
r = 280/800 = 0.35
\]

65% savings; factor roughly \(2.86:1\). Three compressed replicas ≈ 840 GiB for that data alone, excluding metadata, logs, indexes, backups, and compaction.

### Exercise 2 — CPU vs. I/O

Original data to read is 2,048 MiB; read bandwidth is 400 MiB/s. A codec shrinks data to 50%, decompressing at 800 MiB/s.

**Task:** compute using the non-pipelined model from Section 7 and compare against uncompressed.

**Hint:**

\[
T_{\text{plain}}=2048/400=5.12\ \text{seconds}
\]

\[
T_{\text{comp}}
=(0.5\times2048)/400 + 2048/800
=2.56+2.56=5.12\ \text{seconds}
\]

Both tie in the coarse model, while production adds overhead, parallelism, and caches. You cannot conclude p99 latencies are identical.

### Exercise 3 — Encryption Alters Query Paths

A collection previously queried `WHERE email = :email`. After switching to app-level AES-GCM with random nonces, the app keeps an index on `emailEncrypted`.

**Question:** will equality queries work by re-encrypting the lookup email? Propose design options and security trade-offs.

**Hint:** no, because identical plaintext yields different ciphertexts. Consider supported queryable encryption, keyed lookup tokens vetted against the threat model, or ID-based lookups. Avoid unsalted/unkeyed email hashes as a default privacy solution.

### Exercise 4 — Compression Before Encryption

An API response packs a secret token alongside a client-controlled string. The server compresses both together then encrypts, while an attacker observes response lengths.

**Question:** why can compress-before-encrypt leak secrets even with strong encryption? Give two mitigations.

**Hint:** compression ratio varies with overlap between attacker input and the secret, leaking information via length. Isolate compression boundaries / exclude secrets, or disable compression in sensitive contexts; evaluate padding and endpoint design against the threat model.

### Exercise 5 — AES-GCM Envelope Overhead

An app encrypts each 100-byte value with a 12-byte nonce, 16-byte tag, and 1-byte version header, with no other metadata.

**Task:** calculate minimum encrypted size in this model and percentage overhead relative to the original value.

**Hint:** 129 bytes; overhead \(29/100=29\%\). Real data formats may also add key IDs, alignment, and compression metadata.

### Exercise 6 — Database Compression and Backups

A system holds 90-day backups encrypted under key K1. The team rotates to K2 and plans to destroy K1 immediately while old backups still rely on K1.

**Question:** what is the risk, and what process is needed?

**Hint:** old backups become impossible to decrypt/restore. Maintain a key inventory, rewrap/re-encrypt where appropriate, align with retention, drill restores, and destroy keys only once zero dependencies remain or loss of old recoverability is formally approved.

### Exercise 7 — Choosing Codecs for Hot vs. Cold

A system has:

- Hot KV: 95% reads of 200-byte values, p99 target under 10 ms.
- Cold event archive: 10 TB of event text, read once monthly in batch.
- JPEG image attachments, rarely updated.

**Task:** choose compression strategies for each tier and list metrics to benchmark.

**Hint:** hot KV may skip per-value compression or use a very light codec; cold archive suits a higher-ratio codec within CPU/RTO budgets; JPEGs rarely shrink further. Measure p99, footprint, CPU, and restore time rather than naming one "best" codec for all three.

### Exercise 8 — Compression + LSM Compaction

An LSM cluster ingests rapidly into memtables, yet CPU spikes during compaction hours after enabling a new compression codec.

**Question:** why would a 5-minute write-latency benchmark miss this? What must be measured?

**Hint:** compression runs repeatedly during flushes and compaction. Test long steady state, compaction backlogs, bytes rewritten, CPU, caches, p99, and write/read throughput during active compaction.

### Exercise 9 — Encryption Scope

A system uses TLS and cloud database encryption at rest. Database administrators can still query `nationalId` in plaintext.

**Question:** which protections exist, and what is missing if the threat model forbids DB operators from reading that field?

**Hint:** TLS protects transit; at-rest protects storage media per contract without blocking authorized engine queries. You may need app/client-side field encryption with separated key custody, accepting query/index limitations.

### Exercise 10 — Data-Driven Decision

Two hypothetical setups:

| Metric | Fast codec | High-ratio codec |
|---|---:|---:|
| Dataset size | 520 GiB | 350 GiB |
| Peak CPU | 65% | 91% |
| Read p99 | 58 ms | 125 ms |
| Backup size | 450 GiB | 310 GiB |
| Restore time | 25 min | 68 min |

Hot read p99 SLA = 80 ms; RTO = 45 minutes.

**Task:** which option meets both requirements here? If you want the high-ratio codec for cold backups, how should you split the paths?

**Hint:** the fast codec satisfies both p99 and RTO under these hypothetical numbers; the high-ratio codec misses both. You can use the fast codec on hot storage and the high-ratio codec on archives, with restore CPU sizing meeting RTO or keeping slow archives off the critical restore path.

## 26. Checklist Before Changing Compression/Encryption

### Data and Access Paths

- [ ] Are real payload sizes (p50/p95/p99/max) and entropy known?
- [ ] Are any fields already compressed or encrypted?
- [ ] Do fields turning into blobs need indexing, range queries, or filters?
- [ ] Have hot random reads, range scans, and cold backups been separated?
- [ ] Is sensitive data mixed with attacker-controlled input inside the same compression scope?

### Resources and Performance

- [ ] Were ratios measured at the actual storage layer/format?
- [ ] Were compression, decompression, and crypto CPU measured under peak load?
- [ ] Were read/write p95/p99, compaction, GC, and caches checked?
- [ ] Are storage, network, index, backup, and replica costs accounted for?
- [ ] Are decompressed payload caps and compression-bomb protections in place?

### Security and Keys

- [ ] Is TLS strictly enforced with proper endpoint verification?
- [ ] Does at-rest encryption cover all required volumes, replicas, and backups?
- [ ] Does field encryption match the threat model and queryability needs?
- [ ] Are KMS/HSM, least-privilege grants, audits, and rotation plans defined?
- [ ] Does the design prevent AEAD nonce reuse per key?
- [ ] Is metadata/AAD authenticated when binding ciphertext to record identity?
- [ ] Have compression side channels been evaluated?

### Durability and Recoverability

- [ ] Are codec/version/dictionary/key IDs stored to read legacy records?
- [ ] Have backup/restore drills tested both new and old keys within retention?
- [ ] Are decoders retained for historical backups/snapshots?
- [ ] Do RPO/RTO targets still hold after changing codecs?
- [ ] Are corruption, checksum/AEAD errors, and alerts tested?
- [ ] Is there a rollback plan once records are written in the new format?

## 27. References

When configuring production systems, consult documentation for your **exact version, driver, edition, deployment, and cloud service**:

- [MongoDB Documentation](https://www.mongodb.com/docs/manual/) — WiredTiger compression, storage engine, TLS connections, and encryption.
- [MongoDB Client-Side Field Level Encryption](https://www.mongodb.com/docs/manual/core/csfle/) — client-side encryption, key management, and query limits.
- [MongoDB Queryable Encryption](https://www.mongodb.com/docs/manual/core/queryable-encryption/) — supported query types and threat model by version.
- [Apache Cassandra Documentation](https://cassandra.apache.org/doc/latest/) — SSTable compression, compaction, consistency, repair, and storage.
- [RocksDB Wiki](https://github.com/facebook/rocksdb/wiki) — compression options, block cache, compaction, and per-level configuration.
- [Amazon DynamoDB Developer Guide](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Introduction.html) — encryption at rest, item sizes, binary attributes, and capacity.
- [Redis Documentation](https://redis.io/docs/latest/) — persistence, compression options, TLS, and Redis memory behavior.
- [Google Cloud Bigtable Documentation](https://cloud.google.com/bigtable/docs) — storage, backup/restore, schema design, and encryption.
- [Apache Avro Specification](https://avro.apache.org/docs/current/specification/) — encoding and schema resolution across format changes.
- [Zstandard Documentation](https://facebook.github.io/zstd/) — compression levels, performance, dictionaries, and decoders.
- [LZ4 Project](https://lz4.org/) — LZ4 frame format and performance.
- [OWASP Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html) — key management, algorithms, and data protection.
- [NIST SP 800-38D](https://csrc.nist.gov/pubs/sp/800/38/d/final) — GCM specification and usage requirements.
- [NIST Key Management Publications](https://csrc.nist.gov/projects/key-management) — key lifecycles and cryptographic guidance.

Documentation evolves over time. All numbers in this article are **hypothetical illustrations of calculations**, not benchmarks or feature guarantees for the mentioned products.

## 28. Conclusion

**Compression trades CPU for fewer bytes; encryption trades CPU, metadata, and key management to protect data under a threat model.** When storage or I/O is the bottleneck, compression can save space and speed up reads. When CPU is saturated, the same codec can push tail latency higher. When encrypting at the application layer, previously filterable/indexed fields can become unqueryable ciphertext.

Compression and encryption also shape the data lifecycle: formats, codecs, and keys must outlive backup retention; compaction can recompress data multiple times; backups, replicas, and exports compress differently; encryption does not provide durability by itself, and compression does not protect confidentiality.

Therefore follow the sequence: **define workload and threat model → measure real data → pick the right compression/encryption layers → benchmark CPU/I/O/latency/footprint → design key/codec lifecycle and restores → roll out with monitoring**.

The most important question is not **"which codec compresses best?"** but **"for this dataset and these access paths, how many bytes and I/Os do we save, how much CPU and latency do we pay, and can we still safely recover, decrypt, and query data under contract?"**
