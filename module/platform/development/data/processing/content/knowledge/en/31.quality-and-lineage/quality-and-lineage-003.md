# Recording Versions of Sources, Schemas, Configurations, and Processing Rules

> **Chapter:** Quality and Lineage  
> **Module:** `DATA_PROCESSING` — Designing data processing pipelines through normalization, filtering, transformation, grouping, joins, and aggregation, combining Java Collections and the Stream API. Learners distinguish batch, streaming, and distributed processing while addressing state, time windows, backpressure, failures, and result verification.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **source identity**, **source version/snapshot**, **schema version**, **configuration snapshot**, **business rule version**, **deployment code version**, **reference data version**, and **output version**.
2. Explain why `filePath`, execution timestamp, or `git branch` is insufficient to assert a report is reproducible; it must be bound to immutable content, artifacts, and dependencies.
3. Design a `RunManifest` containing fingerprints/checksums, source ranges, schema/rule/config versions, input/output counts, per-group `SUM/COUNT`, publication state, and lineage links.
4. Construct canonical representations, SHA-256 digests, and **byte-level** checksums, clearly stating what is actually hashed (raw input, normalized records, artifacts, or outputs).
5. Distinguish *backward/forward compatible* schema changes, operational configuration changes, and rule changes that alter result semantics.
6. Write a Java 17 example using `BigDecimal`, `Instant`, `TreeMap`, and the Stream API to compute partial aggregates by chunk, build a manifest, reconcile source-to-target with an independent loop oracle, and verify stable fingerprints when reordering ordinal-tagged inputs.
7. Design lineage for a `read → validate → normalize → filter → dedup → join/enrich → groupBy → publish` pipeline, including CDC/revision updates, rejected records, and temporal reference data.
8. State requirements for checkpoints, replays, late events, distributed partition ownership, retries, atomic publication, access control, and configuration secrets that Java Collections/Stream API **do not provide out of the box**.
9. Build a test matrix covering reproducibility, completeness, compatibility, integrity, conflicts, and recovery across batch, streaming, and distributed pipelines.

## 2. Why Does Identical Code with Different Versions Still Produce Different Results?

Suppose the same job calculates revenue from the Payment table on November 29, 2026:

```text
Run A, executed at 10:00:
  payments-2026-11-29.csv
  schema payment-v1
  config prod.yml
  rule revenue-paid-v1
  reference customers-current
  output revenue.csv = 185.50

Run B, executed at 15:00:
  same path payments-2026-11-29.csv
  schema payment-v2
  same config name prod.yml (but values changed)
  rule revenue-paid-v2
  reference customers-current (updated)
  output revenue.csv = 205.50
```

If only `jobName` and `runAt` are saved, you cannot tell whether the amount differed because **source data changed**, **the parser/schema changed**, **the calculation rule changed**, or **reference data was updated**. Two runs at the exact same `git commit` can still yield different outputs if configuration and reference data differ.

**Reproducibility** requires pinpointing every **input that influences the result** at a given point in time, not merely remembering filenames.

```mermaid
flowchart TD
    S["Source snapshot + source content fingerprint"] --> R["Processing run"]
    H["Schema ID + fingerprint + parser version"] --> R
    C["Effective configuration snapshot + digest"] --> R
    B["Business rule version + artifact digest"] --> R
    D["Code/dependency/container build"] --> R
    X["Reference data snapshot / as-of"] --> R
    R --> O["Canonical output + checksum"]
    R --> M["Run manifest / lineage edges"]
    O --> M
    M --> P["Published report version"]
```

**A version is an immutable identity of a defined state**, not merely a convenient label. Labels like `latest` or `prod` are **mutable pointers**, not frozen snapshots usable for reconciliation.

## 3. Six Version Axes to Record Separately

| Axis | Example Metadata | Question It Answers | What Not to Use Instead |
|---|---|---|---|
| **Source** | `sourceId`, `snapshotId`, object generation, byte checksum, offset range | Which exact bytes/events were read? | File path or timestamp alone |
| **Schema** | `schemaId`, fingerprint, parser/codec version | Under which rules were fields/types/nulls/defaults parsed? | CSV column indexes |
| **Configuration** | `configVersion`, effective non-secret config digest | What were batch size, timezone, flags, and limits at runtime? | Filename `prod.yml` |
| **Rules** | `ruleId`/`ruleVersion`, canonical spec, rule artifact hash | Which payments counted and how were they aggregated? | Writing `"current rules"` |
| **Deployment** | Full Git commit, build/artifact SHA-256, dependency lock, runtime | Which machine code and libraries executed the rules? | Branch name or generic app version |
| **Reference** | Dimension snapshot, FX table version, as-of timestamp | Which external data state was used for join/enrich? | Querying `customers_current` during replay |

Beyond these six axes, also track:

- **Run/attempt identity:** `jobId`, `runId`, `attemptId`, `partitionId` to distinguish execution attempts.
- **Output identity:** `reportVersion`, output content checksum, manifest generation, and publication pointer.
- **Event business identity:** `eventId`, `paymentId`, `revision`; distinct from source/chunk/task IDs.
- **Validation/quality policy version:** may live inside rules/config, yet must be explicit if it alters the accepted dataset.

Never collapse every version into one vague `"version=1"` string: version of what, within what scope, and made immutable by what mechanism?

## 4. Source Versioning: An Address Is Not Enough to Reproduce

### Batch Files/Objects

A source may look like:

```text
sourceId        = payments-daily
logicalDate     = 2026-11-29
uri             = s3://data/payments/2026-11-29.csv
objectVersionId = 3Lg... (value provided by object store)
byteSize        = 24382940
rawSha256       = <actual SHA-256 computed over exact source bytes>
schemaId        = payment-v1
```

These values are **manifest shape examples**, not assertions that a specific object/version exists.

- **URI** locates an object, which can be overwritten.
- **Object version/generation** retrieves the exact version when supported by storage and not yet garbage-collected.
- **Raw SHA-256** verifies byte equality against the chosen version.
- **Size** catches truncated data quickly, yet does not prove full integrity.
- **ETag** has storage-specific semantics and is *not by default* an MD5/SHA of contents.
- **Last-modified timestamp** is neither an immutable key nor a checksum.

For SQL sources, define the snapshot transaction/LSN/binlog position, isolation level, and queried scope; running the same query does not guarantee identical rows when tables mutate.

### Kafka/CDC/Streaming Sources

For topics or changelogs, required metadata typically includes:

```text
clusterId/topicId
topicName/partition
startOffsetInclusive/endOffsetExclusive
schemaId per record or event
eventId / revision / eventTime
retention / source incarnation / log generation
checkpoint or snapshot epoch
```

Offsets must be bound to the **exact cluster/topic/partition and source state**; `offset=100` does not uniquely identify an event across systems. Once logs expire past retention or a topic is recreated, offsets alone cannot support replay.

### Raw Hashes and Normalized-Content Hashes Differ

Suppose two CSVs differ in LF vs. CRLF newlines or column ordering while sharing identical semantic data:

- `rawSha256` of **original file bytes** will differ.
- `canonicalRecordSha256` after parsing, normalizing, and deterministic sorting may match.

Both are useful, yet answer **two different questions**. Never call a checksum of normalized records "the hash of the raw source file" unless computed over the file's actual raw bytes.

## 5. Schema Versions: Data Types and Parsing Semantics

A `schemaVersion` must specify *which schema* interpreted raw inputs. Example:

```text
payment-v1:
  eventId: string, required
  customerId: string, required
  status: enum(PAID, PENDING)
  amountUsd: decimal(scale=2), nonnegative
  eventTime: instant UTC

payment-v2:
  eventId: string, required
  customerId: string, required
  status: enum(PAID, PENDING, REFUNDED)
  amount: decimal(scale=2)
  currency: string, required
  eventTime: instant UTC
```

Renaming `amountUsd` to `amount` + `currency` is a schema change; it also affects business rules because summing money now requires currency normalization.

### Three Compatibility Questions

- **Backward compatibility:** can newer readers interpret data written by older writers?
- **Forward compatibility:** can older readers interpret data written by newer writers?
- **Full compatibility:** do both directions satisfy the chosen rules?

Compatibility **depends on format and evolvability conventions** (Avro/Protobuf/JSON Schema/CSV), required/default constraints, schema registries, and field mapping logic. Never claim "adding a column is always safe" if a CSV parser reads by column index or a consumer rejects unknown fields.

### Schema Fingerprints

`schemaId` is a label; `schemaFingerprint` is a digest of a **defined canonical schema representation**. When a registry provides an ID or numeric fingerprint, record both the registry namespace/subject and version under that registry's semantics.

A hash of a hand-written schema string, even if stable, only proves the string did not change. It does not guarantee identical parser libraries, coercions, timezone handling, or default behaviors; record the codec/implementation version whenever it affects outputs.

## 6. Actual Configuration Used: Effective Snapshot, Not Just Filename

A job may merge configuration from:

```text
default config
  + environment profile
  + deployment variables
  + command-line overrides
  + feature flags
  + dynamic configuration service
  + secrets references
  = effective configuration at runtime
```

The manifest should capture the **resolved (effective) snapshot**, typed and versioned. Recording only the path `config/prod.yml` allows two runs with the same path to have different contents due to deployment settings or environment variables.

### Categorizing Configuration

| Category | Examples | Impact |
|---|---|---|
| **Semantic config** | businessDay timezone, currency, rounding mode | Can change business outputs |
| **Execution config** | chunk size, worker count, batch flush interval | Usually changes execution only, yet still requires invariant testing |
| **Fault tolerance config** | retry budget, checkpoint interval, dedup TTL | Can affect completeness / once-only guarantees |
| **External dependency** | reference dataset version, schema registry, API endpoint/contract | Can change enrichment results |
| **Secret/credential** | tokens, passwords, KMS keys | **Never write secret values** to manifests/logs |

Changing `chunkSize=3 → 4` **should not alter** `SUM/COUNT` if associative merge operations are implemented properly; still, record it because it affects memory, progress, and debugging. With floating-point numbers, addition order can alter result bits; with `BigDecimal` and fixed scale as in the example, currency addition is far more reproducible.

### Hashing Config Without Leaking Secrets

- Include only **approved** fields in auditable representations.
- For secrets, record a **secret reference/version** or access-controlled metadata, never raw secret values.
- **Hashing a weak secret** does not make it safe for public exposure: viewers can run offline dictionary attacks.
- Redact access tokens, API keys, and personal data before writing logs and reports.
- If dynamic flags can change mid-job, pin a **configuration epoch/snapshot** or record versions per partition/chunk; never assume an entire run used identical flags unless locked.

## 7. Business Rules and Code Versions Are Not Identical

A rule defines *semantics*:

```text
ruleId      = revenue-paid
ruleVersion = v1
predicate   = status == PAID
groupKey    = customerId
measure     = SUM(amountUsd), COUNT(PAID events)
currency    = USD
amountScale = 2
```

Whereas running code involves:

```text
gitCommit          = <immutable commit>
artifactSha256     = <hash of actual JAR/container image>
dependencyLockHash = <hash of dependency lockfile>
javaRuntime        = 17.x + vendor/build (if impactful)
ruleSpecSha256     = <hash of canonical rule spec>
```

**One rule version can have multiple implementations** (for example, optimizing an algorithm while preserving semantics); conversely, the same binary can execute different rules if rules are config-driven. Therefore, store **both semantic identifiers and execution identifiers**.

### Recording a Rule Name Alone Is Not Enough

A record `ruleVersion=v1` does not prove the running binary actually applied v1. Production systems can:
- Sign/pin rule artifacts and compute digests from deployed bytes.
- Attach build provenance (commit, dependencies, image digest).
- Control deployments/feature flags by epoch.
- Run oracle comparison / acceptance tests.
- Log all rule parameters that affect the accepted/aggregated dataset.

In the Java example below, `ruleSpecSha256` **hashes only the declared canonical rule text**, without pretending to checksum actual bytecode or a JAR.

## 8. Lineage Framework: Input, Transformation, Output, and Manifest

A minimal lineage graph:

```mermaid
flowchart LR
    SRC["Source snapshot v1 + checksum"] --> PARSE["parse(schema-v1)"]
    SCH["Schema fingerprint"] --> PARSE
    PARSE --> VALID["validate + normalize"]
    CFG["Effective config digest"] --> VALID
    VALID --> FILTER["filter(status=PAID)"]
    RULE["Rule version + artifact digest"] --> FILTER
    FILTER --> AGG["groupBy(customerId) + SUM/COUNT"]
    AGG --> STG["Versioned output staging"]
    STG --> PUB["Published report + checksum"]
    SRC --> MAN["Run/Output manifest"]
    SCH --> MAN
    CFG --> MAN
    RULE --> MAN
    AGG --> MAN
    PUB --> MAN
```

A lineage edge should answer:
- **Which records/tables were sources?** Version, scope, snapshot/offsets.
- **Which stage transformed them?** Stage ID, rule/config/artifact versions.
- **What was filtered or rejected?** Outcome, error code, source locator.
- **Which records contributed to each group?** `eventId`/revision → `customerId` → amount/count.
- **Which output received the result?** Report version, file/partition/checksum/sink transaction.
- **Can it be reproduced?** Whether raw sources remain, reference snapshots remain, and where code/codecs/rules are stored.

You do not have to write billions of per-record lineage edges into one in-memory table; combine **dataset/job/chunk-level lineage** with per-record provenance in audits/errors/ledgers within your storage budget and compliance rules.

## 9. Running Example: Payment Snapshot, PAID Rule, and Customer Grouping

Suppose an immutable source snapshot holds **7 payments**, deliberately ordered differently from `sourceOrdinal` in the `List`:

| sourceOrdinal | eventId | customerId | status | amountUsd | eventTime UTC |
|---:|---|---|---|---:|---|
| 4 | e-04 | c-02 | PAID | 5.00 | 10:04 |
| 1 | e-01 | c-01 | PAID | 100.00 | 10:01 |
| 5 | e-05 | c-03 | PENDING | 999.00 | 10:05 |
| 3 | e-03 | c-02 | PAID | 40.00 | 10:03 |
| 7 | e-07 | c-03 | PAID | 7.50 | 10:07 |
| 2 | e-02 | c-01 | PAID | 20.50 | 10:02 |
| 6 | e-06 | c-03 | PAID | 12.50 | 10:06 |

All timestamps fall on `2026-11-29`; `eventTime` is represented with `Instant` and ISO-8601 `Z` strings. ID fields are restricted to ASCII characters for simple, verifiable canonical serialization (disallowing `|` or newlines in IDs).

Demo contract:
- `schemaId=payment-v1`, all records are validated (including PENDING).
- `ruleVersion=revenue-paid-v1`: only PAID records contribute, grouped by `customerId`.
- `configVersion=cfg-chunk-v1`, `chunkSize=3`, using chunked partial merging.
- `sourceId=payments-daily`, `snapshotId=demo-snapshot-2026-11-29-v1`; these two IDs **are simulated labels**, not proof of immutable storage.
- `codeBuild=demo-java17-build-v1`, `referenceSnapshotId=NONE` because the demo performs no external joins.
- SHA-256 is computed over canonical source records, canonical schema text, canonical config text, rule spec text, and canonical output; it **does not** claim to hash raw bytes of an external CSV file.

Expected output:

| customerId | SUM(amountUsd) | COUNT(PAID) |
|---|---:|---:|
| c-01 | 120.50 | 2 |
| c-02 | 45.00 | 2 |
| c-03 | 20.00 | 2 |
| **Total** | **185.50** | **6** |

Invariants:

\[
\mathrm{recordsRead}=7
=\mathrm{paid}(6)+\mathrm{filtered}(1),
\]

\[
\sum_k\mathrm{groupCount}[k]=6,\qquad
\sum_k\mathrm{groupSum}[k]=185.50.
\]

## 10. Complete Java 17 Example: Canonical Fingerprints, Manifest, and Reconciliation

Save the program below as `ProcessingLineageExample.java`. No dependencies outside Java 17 are required.

**Verification intent:** reversing the `List` order does not alter the canonical digest **when each record retains its `sourceOrdinal`**, whereas changing `chunkSize` from 3 to 4 alters the **config digest** while preserving exact revenue totals. The code computes results via chunks + the Stream API, checks against a direct-loop oracle, and asserts the three expected `Stats`.

```java
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashSet;
import java.util.HexFormat;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class ProcessingLineageExample {
    enum Status { PAID, PENDING }

    record Payment(
        long sourceOrdinal,
        String eventId,
        String customerId,
        Status status,
        BigDecimal amountUsd,
        Instant eventTime
    ) {}

    record Stats(BigDecimal sumUsd, long count) {
        Stats plus(Stats other) {
            return new Stats(
                sumUsd.add(other.sumUsd()),
                Math.addExact(count, other.count())
            );
        }
    }

    record ConfigSnapshot(String version, int chunkSize) {}

    record RunManifest(
        String runId,
        String sourceId,
        String snapshotId,
        String canonicalSourceSha256,
        String schemaId,
        String schemaSha256,
        String configVersion,
        String configSha256,
        String ruleVersion,
        String ruleSpecSha256,
        String codeBuild,
        String referenceSnapshotId,
        long recordsRead,
        long recordsValidated,
        long paidRecords,
        long filteredRecords,
        long outputGroups,
        BigDecimal totalAmountUsd,
        String resultSha256
    ) {}

    static final String SCHEMA_SPEC =
        "SCHEMA-V1\n"
        + "schemaId=payment-v1\n"
        + "sourceOrdinal=int64-positive\n"
        + "eventId=ascii-id\n"
        + "customerId=ascii-id\n"
        + "status=PAID|PENDING\n"
        + "amountUsd=decimal-scale-2-nonnegative\n"
        + "eventTime=instant-utc\n";

    static final String RULE_SPEC =
        "RULE-SPEC-V1\n"
        + "ruleVersion=revenue-paid-v1\n"
        + "eligible=status:PAID\n"
        + "groupKey=customerId\n"
        + "metrics=SUM(amountUsd),COUNT(PAID events)\n"
        + "amountScale=2\n";

    static Payment p(
            long ordinal, String id, String customer,
            Status status, String amount, String utcTime) {
        return new Payment(
            ordinal, id, customer, status,
            new BigDecimal(amount), Instant.parse(utcTime)
        );
    }

    static void validate(Payment p) {
        if (p == null
                || p.sourceOrdinal() <= 0
                || p.eventId() == null
                || !p.eventId().matches("e-[0-9]{2}")
                || p.customerId() == null
                || !p.customerId().matches("c-[0-9]{2}")
                || p.status() == null
                || p.amountUsd() == null
                || p.amountUsd().scale() != 2
                || p.amountUsd().signum() < 0
                || p.eventTime() == null) {
            throw new IllegalArgumentException("INVALID_PAYMENT");
        }
    }

    static void validateSource(List<Payment> source) {
        if (source == null) {
            throw new IllegalArgumentException("NULL_SOURCE");
        }
        Set<Long> ordinals = new HashSet<>();
        Set<String> eventIds = new HashSet<>();
        for (Payment payment : source) {
            validate(payment);
            if (!ordinals.add(payment.sourceOrdinal())
                    || !eventIds.add(payment.eventId())) {
                throw new IllegalArgumentException(
                    "DUPLICATE_SOURCE_ORDINAL_OR_EVENT_ID");
            }
        }
    }

    static String configCanonical(ConfigSnapshot config) {
        if (config == null || config.version() == null
                || !config.version().matches("cfg-chunk-v[0-9]+")
                || config.chunkSize() <= 0) {
            throw new IllegalArgumentException("INVALID_CONFIG");
        }
        return "CONFIG-SPEC-V1\n"
            + "configVersion=" + config.version() + "\n"
            + "chunkSize=" + config.chunkSize() + "\n";
    }

    // Hashes only the canonical String defined here;
    // does not claim to be the raw-file SHA of an external object.
    static String sha256(String canonicalText)
            throws NoSuchAlgorithmException {
        byte[] digest = MessageDigest.getInstance("SHA-256")
            .digest(canonicalText.getBytes(StandardCharsets.UTF_8));
        return HexFormat.of().formatHex(digest);
    }

    static String canonicalSource(List<Payment> source) {
        StringBuilder out = new StringBuilder(
            "SOURCE-CANONICAL-V1\n");
        source.stream()
            .sorted(Comparator.comparingLong(Payment::sourceOrdinal))
            .forEach(payment -> out
                .append(payment.sourceOrdinal()).append('|')
                .append(payment.eventId()).append('|')
                .append(payment.customerId()).append('|')
                .append(payment.status().name()).append('|')
                .append(payment.amountUsd().toPlainString()).append('|')
                .append(payment.eventTime().toString()).append('\n'));
        return out.toString();
    }

    // Execution job: each chunk produces partial SUM/COUNT;
    // merged by customerId using controlled addition.
    static Map<String, Stats> aggregateByChunks(
            List<Payment> source, int chunkSize) {
        if (chunkSize <= 0) {
            throw new IllegalArgumentException("INVALID_CHUNK_SIZE");
        }
        Map<String, Stats> totals = new TreeMap<>();
        for (int start = 0; start < source.size();) {
            int end = start
                + Math.min(chunkSize, source.size() - start);
            Map<String, Stats> partial = source.subList(start, end)
                .stream()
                .filter(p -> p.status() == Status.PAID)
                .collect(Collectors.toMap(
                    Payment::customerId,
                    p -> new Stats(p.amountUsd(), 1L),
                    Stats::plus,
                    TreeMap::new
                ));
            partial.forEach((customer, stats) ->
                totals.merge(customer, stats, Stats::plus));
            start = end;
        }
        return totals;
    }

    // Independent oracle for the chunked Stream pipeline.
    static Map<String, Stats> directOracle(
            List<Payment> source) {
        Map<String, Stats> out = new TreeMap<>();
        for (Payment payment : source) {
            validate(payment);
            if (payment.status() == Status.PAID) {
                out.merge(
                    payment.customerId(),
                    new Stats(payment.amountUsd(), 1L),
                    Stats::plus
                );
            }
        }
        return out;
    }

    // Canonical output with deterministic order + LF newlines.
    static String canonicalOutput(Map<String, Stats> totals) {
        StringBuilder out = new StringBuilder(
            "RESULT-CANONICAL-V1\ncustomerId|sumUsd|count\n");
        new TreeMap<>(totals).forEach((customer, stats) ->
            out.append(customer).append('|')
                .append(stats.sumUsd().toPlainString()).append('|')
                .append(stats.count()).append('\n'));
        return out.toString();
    }

    static BigDecimal sumAmounts(Map<String, Stats> totals) {
        return totals.values().stream()
            .map(Stats::sumUsd)
            .reduce(new BigDecimal("0.00"), BigDecimal::add);
    }

    static long sumCounts(Map<String, Stats> totals) {
        return totals.values().stream()
            .mapToLong(Stats::count)
            .reduce(0L, Math::addExact);
    }

    static void require(boolean condition, String code) {
        if (!condition) {
            throw new AssertionError(code);
        }
    }

    public static void main(String[] args)
            throws NoSuchAlgorithmException {
        List<Payment> source = List.of(
            p(4, "e-04", "c-02", Status.PAID,
                "5.00", "2026-11-29T10:04:00Z"),
            p(1, "e-01", "c-01", Status.PAID,
                "100.00", "2026-11-29T10:01:00Z"),
            p(5, "e-05", "c-03", Status.PENDING,
                "999.00", "2026-11-29T10:05:00Z"),
            p(3, "e-03", "c-02", Status.PAID,
                "40.00", "2026-11-29T10:03:00Z"),
            p(7, "e-07", "c-03", Status.PAID,
                "7.50", "2026-11-29T10:07:00Z"),
            p(2, "e-02", "c-01", Status.PAID,
                "20.50", "2026-11-29T10:02:00Z"),
            p(6, "e-06", "c-03", Status.PAID,
                "12.50", "2026-11-29T10:06:00Z")
        );

        // Validate full snapshot before filter, including PENDING.
        validateSource(source);
        ConfigSnapshot config = new ConfigSnapshot(
            "cfg-chunk-v1", 3);
        ConfigSnapshot otherConfig = new ConfigSnapshot(
            "cfg-chunk-v2", 4);

        String sourceDigest = sha256(canonicalSource(source));
        String schemaDigest = sha256(SCHEMA_SPEC);
        String configDigest = sha256(configCanonical(config));
        String ruleDigest = sha256(RULE_SPEC);

        Map<String, Stats> computed = aggregateByChunks(
            source, config.chunkSize());
        Map<String, Stats> oracle = directOracle(source);
        Map<String, Stats> expected = Map.of(
            "c-01", new Stats(new BigDecimal("120.50"), 2L),
            "c-02", new Stats(new BigDecimal("45.00"), 2L),
            "c-03", new Stats(new BigDecimal("20.00"), 2L)
        );

        long paidCount = source.stream()
            .filter(p -> p.status() == Status.PAID)
            .count();
        long filteredCount = source.size() - paidCount;
        String resultDigest = sha256(canonicalOutput(computed));

        RunManifest manifest = new RunManifest(
            "demo-run-001",
            "payments-daily",
            "demo-snapshot-2026-11-29-v1",
            sourceDigest,
            "payment-v1",
            schemaDigest,
            config.version(),
            configDigest,
            "revenue-paid-v1",
            ruleDigest,
            "demo-java17-build-v1",
            "NONE",
            source.size(),
            source.size(),
            paidCount,
            filteredCount,
            computed.size(),
            sumAmounts(computed),
            resultDigest
        );

        // Check that reordering List keeps source ordinal
        // and yields the same canonical source fingerprint.
        List<Payment> reordered = new ArrayList<>(source);
        Collections.reverse(reordered);
        validateSource(reordered);
        boolean sameSourceDigest =
            sourceDigest.equals(sha256(canonicalSource(reordered)));

        // Different chunkSize yields a different config fingerprint
        // yet must not change the business result.
        Map<String, Stats> otherResult = aggregateByChunks(
            source, otherConfig.chunkSize());
        boolean sameOutput = computed.equals(otherResult)
            && resultDigest.equals(
                sha256(canonicalOutput(otherResult)));
        boolean differentConfig = !configDigest.equals(
            sha256(configCanonical(otherConfig)));

        require(source.size() == 7
            && paidCount == 6 && filteredCount == 1,
            "SOURCE_COUNTS");
        require(computed.equals(oracle)
            && computed.equals(expected)
            && sumCounts(computed) == 6
            && sumAmounts(computed).compareTo(
                new BigDecimal("185.50")) == 0, "RECONCILIATION");
        require(sameSourceDigest && sameOutput
            && differentConfig, "VERSION_INVARIANTS");
        require(manifest.sourceId().equals("payments-daily")
            && manifest.snapshotId().equals(
                "demo-snapshot-2026-11-29-v1")
            && manifest.referenceSnapshotId().equals("NONE")
            && manifest.recordsValidated() == 7
            && manifest.outputGroups() == 3
            && manifest.canonicalSourceSha256().length() == 64
            && manifest.schemaSha256().length() == 64
            && manifest.configSha256().length() == 64
            && manifest.ruleSpecSha256().length() == 64
            && manifest.resultSha256().length() == 64,
            "MANIFEST_INTEGRITY");

        System.out.println(
            "Rows=7 Validated=7 Paid=6 Filtered=1");
        new TreeMap<>(computed).forEach((customer, stats) ->
            System.out.println(
                customer
                + " sum=" + stats.sumUsd().toPlainString()
                + " count=" + stats.count()));
        System.out.println("Total=185.50 Groups=3");
        System.out.println(
            "Source/Schema/Config/Rule/Result SHA-256: 64 hex each");
        System.out.println(
            "ReorderedSourceSameDigest=" + sameSourceDigest);
        System.out.println(
            "DifferentChunkConfigSameOutput=" + sameOutput);
        System.out.println(
            "ConfigFingerprintChanged=" + differentConfig);
        System.out.println("Reconciled=true");
    }
}
```

Expected output (fingerprints are checked for length rather than printed):

```text
Rows=7 Validated=7 Paid=6 Filtered=1
c-01 sum=120.50 count=2
c-02 sum=45.00 count=2
c-03 sum=20.00 count=2
Total=185.50 Groups=3
Source/Schema/Config/Rule/Result SHA-256: 64 hex each
ReorderedSourceSameDigest=true
DifferentChunkConfigSameOutput=true
ConfigFingerprintChanged=true
Reconciled=true
```

**Exact boundaries of this example:**

- SHA-256 is computed on **canonical strings defined by the program and UTF-8 encoded**. To record `rawSha256` in a real system, hash the **exact source bytes** before or at the parser boundary; never infer raw checksums from `Payment`.
- `schemaDigest` and `ruleDigest` are **descriptive** fingerprints of the schema/rule text, **not proof that parser/JAR code obeys them**.
- `sourceId/snapshotId/codeBuild` in the demo are simulated labels; production must reference object generations, immutable commit/build artifacts/digests, and appropriate retention.
- `referenceSnapshotId=NONE` is intentional because no enrichment/join occurs; any external lookup must record the actual reference version.
- `RunManifest` is built **only in RAM**. There is no staging, atomic publish, checkpoint, or transaction. It illustrates **the fields to record**, not a published output.
- Reordering elements in the `List` does not change the digest because the canonical form includes a unique `sourceOrdinal` and sorts by it; if business semantics depend on physical order not captured in an ordinal, equivalence cannot be inferred this way.

## 11. Analyzing the Example: Fingerprints vs. Output and Run Identity

The program in Section 10 records **five digests with distinct purposes**:

| Digest | Content Hashed | What Changes Does It Detect? |
|---|---|---|
| `canonicalSourceSha256` | 7 validated records sorted by `sourceOrdinal`, canonicalized, UTF-8 | Changes to records, ordinals, amounts, status, or `eventTime` in canonical input |
| `schemaSha256` | `SCHEMA_SPEC` containing schema ID, types, and scale rules | Changes to the pinned schema description |
| `configSha256` | `configVersion` and `chunkSize` | Changes to the execution config snapshot |
| `ruleSpecSha256` | `RULE_SPEC` covering PAID, grouping key, and metrics | Changes to the rule specification |
| `resultSha256` | Summary lines sorted by customer ID, `toPlainString` amounts, LF | Changes to normalized results or output serialization |

By changing `chunkSize=3` to `4`, the program demonstrates:

```text
configSha256(v1) != configSha256(v2)
aggregate(source, v1) == aggregate(source, v2)
resultSha256(v1) == resultSha256(v2)
```

That is a **metamorphic invariant**: purely operational configuration changes while business results stay identical. Conversely, changing the rule from `PAID` to `PAID or PENDING` certainly changes the sum because the PENDING record of `999.00` enters the calculation. If code still applies the old rule while `ruleVersion` changed labels, the manifest lies—**no checksum automatically fixes mismatches between metadata and code**.

### Run ID Is Not Result ID

Two executions can have different `runId` values yet share identical:

```text
source version + schema/rule/config/reference version
→ identical output canonical SHA-256
```

A retried run may create a new `attemptId`, yet must process **a single logical result** for the same job/chunk/snapshot under the protocol.

Conversely, if two different jobs coincidentally produce the same summary `c-01,120.50,2`, matching `resultSha256` **does not prove they read the same source**. You must inspect source, versions, and scope in the manifest, not only the result digest.

### A Checksum Alone Does Not Prove Tamper Resistance

SHA-256 verifies byte-level consistency of hashed data. If an attacker has write access to **both the file and the checksum**, the two can still match. For tamper resistance, store manifests in write-restricted audit stores, use digital signatures/HMACs per security architecture, preserve build provenance, and enforce access control. Content hashing does not replace authentication or authorization.

## 12. Canonicalization: Defining Exact Bytes Before Hashing

`SHA-256` operates on bytes, whereas applications think in JSON/YAML/Objects/Maps. Two representations carrying identical logical data yet differing in field order, whitespace, or normalization produce **different hashes**.

### A Minimal Canonicalization Contract

Pin down:

1. **Fields included in the hash** and their fixed order; never accidentally omit `status`/`revision` when they affect outputs.
2. **Record ordering:** `sourceOrdinal` if the input is ordered; key/ordinal with tie-breakers otherwise; check uniqueness before sorting.
3. **Encoding:** UTF-8; avoid relying on the default platform charset.
4. **Newline:** LF or another fixed rule; never use OS-dependent line separators when hashing.
5. **Time format:** `Instant` UTC ISO-8601 with consistent precision.
6. **Number format:** explicit `BigDecimal` scale/rounding; avoid scientific notation like `1E+3` when the schema expects decimal strings.
7. **Null/empty:** distinguish missing fields, empty strings, zero, null, and malformed data.
8. **Unicode normalization:** NFC/NFD only when required by the business contract; never silently alter raw IDs.
9. **Delimiters:** escape or length-prefix so two distinct field tuples never serialize to the same text.
10. **Domain separation:** tag hash types, e.g., `SOURCE-CANONICAL-V1` vs. `RESULT-CANONICAL-V1`.
11. **Canonicalizer version:** if serialization changes, bump the version and document migrations.
12. **Duplicate/invalid handling:** never silently drop records before computing raw input fingerprints.

### Why Can a Simple Delimiter Collide?

With `String.join("|", ...)`:

```text
fields A = ["a|b", "c"] → "a|b|c"
fields B = ["a", "b|c"] → "a|b|c"
```

Two distinct records yielding the same canonical string is a **serialization bug**, not a cryptographic SHA-256 collision. The demo avoids this by **restricting IDs via ASCII regexes that forbid `|`** and bounding other field formats. For arbitrary inputs, use a well-defined canonical serializer, length-prefix encoding, or a schema-driven binary format.

Conceptual length-prefix example:

```text
lenUtf8(field1):field1 + lenUtf8(field2):field2 + ...
```

Lengths must count **UTF-8 bytes**, never `String.length()` when Unicode is allowed. With nullable fields, use an explicit marker to distinguish `null` from empty strings.

### Raw Byte Hashes and Semantic Data Hashes Coexist

A useful manifest can store:

```text
rawInputSha256
canonicalizerId/canonicalizerVersion
normalizedRecordsSha256
schemaId/schemaFingerprint
processedOutputSha256
```

If raw digests differ while normalized digests match, the cause may merely be newlines/encoding/formatting; if normalized digests differ, inspect fields/records. Having **both digests does not guarantee the raw source still exists** for replay: retention and immutable storage remain necessary.

## 13. Example RunManifest in YAML/JSON: Scoped and Versioned

Below is an **illustrative manifest schema example**, not a file to create, and `<...>` values are placeholders to be replaced by actual metadata in real deployments:

```yaml
manifestSchemaVersion: "run-manifest-v1"
jobId: "revenue-daily-2026-11-29"
runId: "run-001"
attemptId: "attempt-003"
status: "VALIDATED"

input:
  sourceId: "payments-daily"
  sourceSnapshotId: "demo-snapshot-2026-11-29-v1"
  sourceUri: "example://payments/daily"
  sourceObjectVersion: "<actual-immutable-object-generation>"
  rawByteSha256: "<hash-over-actual-raw-bytes>"
  canonicalRecordSha256: "<hash-over-canonical-records>"
  canonicalizerVersion: "source-canonical-v1"
  ranges:
    - partition: "file-part-0"
      firstOrdinal: 1
      lastOrdinalInclusive: 7
  recordsRead: 7

interpretation:
  schemaId: "payment-v1"
  schemaFingerprint: "<schema-digest>"
  parserArtifactSha256: "<actual-parser-artifact-digest>"
  configVersion: "cfg-chunk-v1"
  effectiveConfigSha256: "<config-digest>"
  ruleVersion: "revenue-paid-v1"
  ruleSpecSha256: "<rule-spec-digest>"
  implementationBuildSha256: "<actual-jar-image-digest>"
  referenceSnapshots: []
  timezone: "UTC"

quality:
  recordsValidated: 7
  recordsRejected: 0
  recordsFiltered: 1
  recordsPaid: 6
  distinctBusinessEvents: 7
  outputGroups: 3
  paidAmountUsd: "185.50"
  perGroupReconciliationSha256: "<canonical-stats-digest>"

output:
  reportVersion: "revenue-2026-11-29-v1"
  outputSchemaId: "revenue-summary-v1"
  canonicalOutputSha256: "<output-digest>"
  fileBytes: "<measured-size>"
  outputState: "STAGED"

publication:
  committedManifestId: null
  publishedAtUtc: null
```

### Distinguishing Manifest States

A controllable state machine:

```mermaid
stateDiagram-v2
    [*] --> PLANNED
    PLANNED --> RUNNING: Lock versions/snapshots
    RUNNING --> STAGED: Write partial outputs
    STAGED --> VALIDATED: Verify coverage/SUM/COUNT/checksums
    VALIDATED --> PUBLISHED: Commit manifest + version pointer
    RUNNING --> FAILED: Error / cancel
    STAGED --> FAILED: Failed verification
    VALIDATED --> FAILED: Unrecoverable publish failure
    PUBLISHED --> [*]
    FAILED --> [*]
```

In practice, when publication times out with uncertain outcome, **check committed state** before flipping to `FAILED`/retrying; never overwrite a published version just because the client missed a response.

### Output Versions Should Be Immutable

One implementation writes:

```text
/reports/revenue/2026-11-29/version-v1/...
/reports/revenue/2026-11-29/version-v2/...
/reports/revenue/2026-11-29/CURRENT  → version-v2
```

Directory `version-v1` stays intact; pointer `CURRENT` switches atomically per backend capabilities (e.g., compare-and-set/fencing in the catalog). When sources or rules change, create a new version so readers and auditors can compare. **Never silently overwrite a file with the same name and lose prior results.**

## 14. Dataset, Chunk, Record, and Field-Level Lineage

Not every problem needs field-level lineage stored at the exact same tier. Choose granularity based on debugging, compliance, and cost.

| Level | Question | Representative Metadata |
|---|---|---|
| **Dataset/run** | Which sources/schemas/rules produced the report? | Manifest, source snapshot IDs, output version |
| **Partition/chunk** | Which range and attempt did this partial read? | `partitionId`, offsets/ranges, `chunkId`, checksums |
| **Record** | Which group did payment e-02 contribute to? | `sourceLocator`, `eventId`, `revision`, `customerId` |
| **Field** | Which source fields and rules derived `amountUsd`? | Input field paths, normalization rule, currency/FX version |
| **Business effect** | How many valid times did the payment commit to the sink? | Idempotency key, transaction/event ledger, effect version |

### Provenance-Carrying Record Envelopes

A DTO design might look like:

```java
record SourceLocator(
    String sourceId,
    String sourceVersion,
    String partition,
    long sourceOrdinal
) {}

record RecordEnvelope<T>(
    SourceLocator locator,
    String schemaId,
    String ruleVersion,
    String configDigest,
    T payload
) {}
```

When `filter` excludes PENDING, you can still write an audit entry:

```text
source=payments-daily
version=snapshot-v1
ordinal=5
eventId=e-05
stage=filter-paid
rule=revenue-paid-v1
outcome=FILTERED_BY_STATUS
```

That ensures **no output row** is never mistaken for a **lost input row**.

### Field Lineage During Normalization/Joins

For example, `output.revenueUsd` may derive from:

```text
source.payment.amount
 + source.payment.currency
 + fxRates(snapshotId, asOfDate, currencyPair)
 + round(ruleVersion, mode, scale)
 → normalizedPayment.amountUsd
 → SUM(groupBy(customerId))
 → output.revenueUsd
```

Changing the FX snapshot can make the exact same raw `Payment` yield a different number even when code and schema did not change. **Lineage is only useful when it explicitly records reference dependencies too.**

### Avoid Over-Storing Sensitive Data

Lineage often touches sources, personal keys, rules, object paths, and internal IDs. When audits are required, enforce ACLs/retention and avoid dumping PII payloads across logs; use auditable business-key tokens/pseudonyms when appropriate. SHA-256 of a low-entropy email/phone **does not automatically make it safe for public display**.

## 15. Which Versions Change When Schema, Config, and Rules Evolve?

Changes fall into three groups:

| Scenario | Version to Bump/Pin | Can Output Change? | Verification Action |
|---|---|---|---|
| Adding an optional field ignored by readers | Schema/codec | Possibly not | Compatibility tests + canonical field inclusion policy |
| `amountUsd` string → decimal scale 2 | Schema + parser | Yes | Golden record parse tests and `SUM/COUNT` |
| Changing business-day timezone | Semantic config | Yes | Day boundary / DST / window tests |
| Changing chunk size 3 → 4 | Execution config | **Should not**, if contract unchanged | Metamorphic partial-merge test |
| Increasing parallelism 1 → 8 | Execution config | Should not with exact decimal addition | Race, order-dependent logic, and overflow tests |
| PAID-only → include REFUNDED as negative | Rule + schema if enum expanded | Yes | Expected output & sign/retraction tests |
| Changing dedup TTL | Fault-tolerance config | Yes when replaying past TTL | Replay horizon test |
| Replacing source object at same path | Source version/raw hash | Yes | Diff input records/manifest |
| Updating customer table version | Reference snapshot | Yes | As-of join/backfill tests |
| Changing JSON/CSV codec | Parser/implementation artifact | Possibly | Round-trip and schema contract tests |
| Editing log text only | Code build | Usually not | Source/output equivalence and artifact pinning |
| Changing CSV export comparator | Output spec/config/rule | Output hash changes | Deterministic ordering test |

A change that leaves sample outputs identical **does not prove** outputs stay identical across all inputs. Maintain contracts and tests covering edge cases.

### Effective Intervals for Versions

Some rules only take effect from a boundary:

```text
rule v1 effective [2026-11-01T00:00Z, 2026-12-01T00:00Z)
rule v2 effective [2026-12-01T00:00Z, +infinity)
```

Specify whether rule selection uses **`eventTime`, `processingTime`, `businessDate`**, or job run time. If you backfill November events in December and accidentally pick v2 by `processingTime`, the same records may compute differently from the original run. The manifest must record the rule version **actually selected** for the event set or scope, not merely whichever rule is "latest".

## 16. CDC and Corrections: Distinguishing Delivery, Business Entity, and Revision

In Change Data Capture or event-update streams, one payment can arrive across multiple updates:

```text
delivery A:
  paymentId=p-01, revision=1, customer=c-01, amount=100.00

delivery B:
  paymentId=p-01, revision=2, customer=c-02, amount=120.00

delivery C (replay):
  paymentId=p-01, revision=2, customer=c-02, amount=120.00
```

Three distinct units exist:

- **Delivery:** one physical arrival; C is still a physical delivery.
- **Revision:** a new state of the payment; A and B are distinct valid revisions.
- **Effective current state:** only revision=2 of p-01 contributes in a current-state report.

If the current-state report computes `SUM/COUNT` by customer:

```text
Before correction (rev1):
  c-01 += 100.00, count += 1

After correction (rev2):
  c-01 -= 100.00, count -= 1
  c-02 += 120.00, count += 1

Replay rev2:
  no-op (same revision and payload already applied)
```

You cannot just throw records into `Set<Payment>` and sum every revision as a new payment. You need state/ledgers keyed by `paymentId`, monotonic revision numbers or ordering/fencing mechanisms; if two differing payloads share the same revision, enforce an explicit conflict policy.

### Versioning Sources Under CDC and Late Events

- `source partition/offset` locates the delivery log.
- `paymentId + revision` identifies business state.
- `ruleVersion` determines correction handling.
- `referenceSnapshot/effective date` determines enrichment for that revision.
- `windowStart` identifies affected event-time windows.
- `resultVersion` identifies the published result after correction.

If `eventTime` changes between revisions, a correction may need to **retract its contribution from the old window and add it to the new window**. Lineage must retain both `before` and `after` or enough state to perform retraction.

## 17. Coverage, Quality Counters, and Per-Stage Reconciliation

A manifest should not only list versions. It must also prove **complete processing** across the published scope.

A typical pipeline:

```mermaid
flowchart LR
    A["Source rows read"] --> B["Parse/validate"]
    B -->|Valid| C["Normalize"]
    B -->|Invalid| E["Error / quarantine"]
    C --> D["Business dedup"]
    D -->|Unique| F["Filter PAID"]
    D -->|Duplicate| G["Duplicate ledger"]
    F -->|Eligible| H["Join/enrich → groupBy"]
    F -->|Filtered| I["Filtered audit"]
    H --> J["Partial SUM/COUNT"]
    J --> K["Reconcile → output manifest"]
```

Track at least:
- `recordsRead`: input records within source scope.
- `recordsParsed` and `recordsRejectedParse`.
- `recordsValidated`, `recordsRejectedValidation`.
- `duplicateDeliveries`, `uniqueBusinessEvents`.
- `recordsFilteredByBusinessRule`.
- `recordsAcceptedToAggregation`.
- `recordsMissingReference` / `joinCardinalityViolations`.
- `effectiveContributions` and `retractedContributions` when corrections occur.
- `groupsProduced`, per-group `SUM/COUNT`.
- `records/bytesWritten` and `publishedArtifactCount`.

### Stating Invariants Over the Exact Scope

When every read input belongs exclusively to parse-success or parse-failure:

\[
\mathrm{recordsRead}
=\mathrm{recordsParsed}+\mathrm{recordsRejectedParse}.
\]

When every parsed record is either valid or invalid:

\[
\mathrm{recordsParsed}
=\mathrm{recordsValidated}+\mathrm{recordsRejectedValidation}.
\]

When every validated delivery is classified as unique or duplicate:

\[
\mathrm{recordsValidated}
=\mathrm{uniqueEvents}+\mathrm{duplicateDeliveries}.
\]

When the PAID/PENDING policy applies to **unique valid events**:

\[
\mathrm{uniqueEvents}
=\mathrm{acceptedForAggregation}+\mathrm{filtered}.
\]

When each accepted payment contributes to exactly one group without join fan-out:

\[
\sum_k\mathrm{groupCount}[k]
=\mathrm{acceptedForAggregation}.
\]

These equations must be adjusted when other states, error side outputs, streaming in-flight items, 1:N joins, or CDC retractions exist. Never force every pipeline into `SUM(count)==inputRecords`.

### A Global Total Cannot Catch Misgrouped Records

A bug shifting `20.50 USD` from `c-01` to `c-02` **does not change the grand total `185.50`**, yet breaks the per-customer report. Therefore reconcile:
- Key sets before and after.
- Per-key `SUM/COUNT`.
- Processed `eventId`/revision sets (or per-partition digests/checksums).
- Source coverage/chunk ranges.
- Version dependencies—not just one global revenue number.

### Reconciliation Checkpoints

While a job is still running, there may be `inFlight` records, unresolved errors, or uncommitted partials. Never assert `recordsRead=accepted+rejected` for the entire job while inputs remain unclassified. The manifest needs an explicit `RUNNING/PARTIAL` state; transition to `VALIDATED` only when full scope and applicable invariants hold.

## 18. Reference Data: As-Of Joins Require Snapshots

A pipeline enriching `Payment` with customer tiers, exchange rates, or product categories often depends on **time-varying dimension tables**.

Example:

```text
payment e-01:
  eventTime = 2026-11-29T10:01Z
  customerId = c-01

dimension customer_tier:
  c-01 GOLD   valid [2026-11-01, 2026-11-20)
  c-01 SILVER valid [2026-11-20, 2026-12-10)
  c-01 GOLD   valid [2026-12-10, +infinity)
```

If the rule requires the **tier at `eventTime`**, choose `SILVER` on Nov 29—never query `customers_current` during a December replay (when it may be `GOLD`). Record:

```text
dimensionDatasetId
dimensionSnapshotId / dimensionVersion
asOfPolicy = payment.eventTime
joinKey = customerId
effectiveInterval = [validFrom, validTo)
missingReferencePolicy
multipleMatchPolicy
referenceSchemaVersion
```

### Join Cardinality and Overlaps

If the dimension erroneously holds two active `c-01` rows on Nov 29, a 1:2 join can **duplicate the Payment** in a subsequent `groupBy`. You must:
- Specify `expectedCardinality=0..1` or `exactly 1`.
- Verify non-overlapping intervals where policy requires.
- Record `JOIN_REFERENCE_MISSING` or `JOIN_CARDINALITY_VIOLATION`.
- Never call `findFirst()` on an unordered source to "pick an arbitrary row".
- Reconcile revenue before and after enrichment whenever enrichment must not alter amounts.

### Snapshots of External Systems

If an HTTP service supplies customer tiers per record and its state can mutate mid-job, storing only the URL cannot reproduce runs. Consider:
- Versioned APIs or bulk snapshots/extracts.
- Caches pinned by version/effective date.
- Response digests/lookup ledgers when retention and security allow.
- Replay fallbacks if an old service stops supporting prior versions.
- Ensuring timeouts/rate limits do not convert failed lookups into "missing reference".

## 19. Manifests and Publication State Across Retries/Crashes

A batch or streaming job faces multiple failure points:

| Failure Point | Risk | Required Behavior |
|---|---|---|
| After source read, before validate | Source advanced without committed effect | Replay/re-read from source version/offset |
| After validate, before partial write | Results exist only in RAM | Do not ACK/commit chunk as complete |
| After partial staging write, before checksum | Partial/incomplete file | Keep `STAGED/FAILED`, never publish |
| After partial commit, before coordinator receives result | Retry creates two attempts | Select one winner by logical chunk ID |
| After all partials, before reconciliation | Gaps or overlapping ranges possible | Verify source coverage, schema/rule/config consistency |
| After reconciliation, before publish | Output is valid yet invisible | Retry atomic manifest/pointer with idempotency |
| After publish succeeds, before response ACK | Client does not know commit happened | Query committed state before retry; avoid duplicate versions |
| Source ACK before sink commit finishes | Lost or replayed events | Sink ledger/transaction prevents double effects |
| Config/rule changes mid-run | Chunks span different epochs | Fence/lock snapshot or split report versions |

### Logical Job ID, Run ID, Attempt ID, and Commit Winner

```text
jobId = revenue-daily-2026-11-29
sourceSnapshotId = snapshot-v1
reportVersion = v1
chunkId = 0007

attempt-A → staged part-A / checksum-A
attempt-B → staged part-B / checksum-B

coordinator:
  claim chunkId=0007 by one eligible attempt
  reject duplicate winner
  verify checksum & source range
  publish exactly one accepted partial for chunkId=0007
```

Never merge partials using `Set<Stats>` because **two completely different chunks can easily have identical `SUM/COUNT`**. Rely on **logical chunk identity and ownership/fencing**, not numeric equality of totals.

### Atomic Publication Depends on Storage

On filesystems, object stores, or databases, "atomic" mechanisms differ. Use atomic renames where the filesystem guarantees them, compare-and-set pointers, catalog transactions, or immutable manifests with generation checks. **Never assume every `rename`/`put` shares identical atomicity or durability.**

Record `publishedAt`, `manifestId`, output checksum, writer attempt, source/rule/config snapshots, and transition conditions for `CURRENT`. Staged outputs are not automatically published.

## 20. Streaming and Event Time: Versioning Alongside Offsets, Windows, and Watermarks

A streaming job has no single "finite input file" like batch. Inputs may be unbounded partitions, periodic checkpoints, and continuously updating keyed/window state.

### Milestones That Must Never Be Confused

| Milestone | Example | Meaning |
|---|---|---|
| `sourceOffset` | `topicA/partition-0/offset-101` | Delivery position in a specific log/partition |
| `checkpointId` | `checkpoint-0042` | Protocol-confirmed snapshot of state + source progress |
| `eventTime` | `2026-11-29T10:04Z` | Business occurrence timestamp of the event |
| `watermark` | `2026-11-29T10:05Z` | Event-time progress estimate used to decide window completion |
| `windowStart/windowEnd` | `[10:00,10:05)` | Time grouping bounds |
| `ruleEpoch/configEpoch` | `rules-v3/cfg-19` | Rule/config set in effect for that data |
| `outputVersion` | `window-c01-1000-v2` | Published or corrected result version |
| `sinkTransactionId` | `tx-...` | Commit identity in a specific sink |

Calling Java Flow's `Subscription.request(100)` or pulling 100 events in a Java Stream **is not a checkpoint**. Elements entering RAM **do not** prove durable persistence.

### Out-of-Order Events Example

```text
offset 100 → eventTime 10:04 → window [10:00,10:05)
offset 101 → eventTime 10:01 → window [10:00,10:05)
offset 102 → eventTime 10:07 → window [10:05,10:10)
```

Once the watermark passes 10:05 and the first window is published, a late arrival may require a **new version/retraction** depending on allowed lateness. A window manifest should contain:

```text
windowKey = (customerId, windowStart, windowEnd)
timeZone/ruleEpoch
inputSourceRanges / checkpointId
watermarkAtEmission
lateEventPolicyVersion
outputVersion / updateKind (UPSERT, DELETE, RETRACT...)
resultSha256
```

### Never Switch Rules on Old Events Just Because "Current" Changed

Suppose rule-v2 deploys at 10:08, and a late event arrives with `eventTime=10:03`. Depending on contract:
- Apply rule by **event-time effective interval** → event 10:03 may use rule-v1.
- Apply rule by **processing epoch** → event arriving at 10:08 uses rule-v2.
- Apply rule pinned to **report window version** → must use the rule pinned for that window.

All three appear in different systems, yet require an **explicit selection policy recorded in lineage**. Never blindly pull the "latest" version without checking policy.

### Retention and Replayability

Checkpoints storing offsets and state are insufficient if source logs have expired past retention, reference snapshots were deleted, or old rule JARs are gone. To guarantee 90-day backfills/reproducibility, retain **sources + dependencies + code + config + metadata** for at least 90 days under matching policies.

## 21. Distributed Processing: Version Consistency Across Partitions

In distributed systems, a major hazard is workers applying different versions within the same report without the coordinator noticing.

Example:

```text
Task A reads partition 0:
  schema-v1, rule-v1, cfg-v1 → partialA

Task B reads partition 1:
  schema-v1, rule-v2, cfg-v1 → partialB

Coordinator merges partialA + partialB:
  output may be syntactically valid yet semantically mixed!
```

### Pin Versions Before Execution

A job context is created at the start of a run:

```text
JobContext:
  jobId/runId
  inputSnapshotManifestId
  schemaFingerprint
  effectiveConfigDigest
  ruleArtifactDigest + ruleVersion
  implementationBuildDigest
  referenceSnapshotIds
  outputSchemaId + publicationPolicyVersion
```

Each task/chunk records the dependencies it **actually used**. The coordinator merges partials into the same report only when compatible with the job context per policy; planned mid-flight migrations require explicit report versions or epochs.

### Input Partitions Must Cover the Exact Full Scope

Suppose three chunks exist:

```text
C1: source ordinal [1, 101)
C2: source ordinal [101, 201)
C3: source ordinal [201, 301)
```

Half-open intervals `[start,end)` make contiguity checks easy: `end(C1)==start(C2)` and `end(C2)==start(C3)`. However, when sources have non-contiguous ordinals or multiple partitions, verify coverage using **true source semantics** instead of forcing every range into contiguous integers.

For Kafka, track `(topicId,partition,startOffset,endOffsetExclusive)` plus snapshots/epochs. For files, track byte ranges/record ordinals and parser boundaries. Never derive byte offsets from `String.length()`; multiline CSVs have physical lines distinct from logical records.

### Rebalances and Speculative Attempts

Two workers may claim the same partition/chunk during rescaling or retries:
- Require a **task/partition epoch** or fencing token.
- Permit only one owner/attempt to commit at a time where the sink requires it.
- Reject partials from older owners once the epoch advances.
- Coordinator logs winner, input range, checksum, and rule/config fingerprints.
- Finishing faster does not decide which worker is authoritative.

### Hot Keys and State Locality

If 80% of records hit one `customerId`, one reducer can overload. Partial aggregation or salting helps when merges remain exact; however, schema/rule versions must stay consistent and CDC revisions still require per-key ownership/ordering. Store **partial aggregation stage** metadata so outputs know which ranges merged into them.

## 22. Collecting Runtime Versions and Protecting Metadata

Even with pinned sources/schemas/rules, builds can behave differently due to runtime and external dependencies. Decide what to capture by risk level:

```text
application:
  gitCommit / gitTree
  artifactDigest / containerImageDigest
  dependencyLockDigest / SBOM reference
  javaVendorAndVersion
  parserCodecVersion
  os/architecture (when it affects outputs)
  nativeLibraryVersions (if used)

runtime:
  jobStartTimeUtc
  executionConfigDigest
  effectiveFeatureFlagSnapshot
  timezone/locale/charset
  resourceLimits, partitionCount, chunkSize
  sourceConnectorVersion / sinkConnectorVersion
```

Not every OS/CPU change alters outputs, yet with floating-point math, timezone databases, native parsers, or non-associative aggregations, runtime environment can affect reproducibility.

### Never Use Mutable Tags Instead of Artifact Digests

`docker:image:latest`, `branch=main`, or `dependency=1.+` are **mutable pointers**. Record full image digests, full git commits, resolved dependencies, and pinned rule artifact versions. Even a dependency lockfile may fall short if an untrusted repository swaps artifacts in place.

### Manifests Need Their Own Schema Version

If the manifest format evolves over time, include `manifestSchemaVersion` and reader migrations. Never let an old consumer misread a new manifest's `inputRows` as `acceptedRows`. Metadata versioning is itself part of data lineage.

### Metadata Security and Responsibility

Manifests can reveal:
- Customer IDs, bucket/path names, internal databases/tables.
- Service endpoints, tenant IDs, sensitive business rules.
- Secret references/versions or production topology.
- Error messages containing personal payloads.

Enforce ACLs, audit logs, retention, encryption where needed, and field filtering. **Never log passwords, access tokens, or private keys**, not even as brute-forceable hashes. If manifest authenticity must be verified, use digital signatures, HMACs, or append-only ledgers per security policy; plain SHA-256 only verifies byte integrity when the digest itself is trusted.

### Data Lineage Does Not Grant Automatic Data Read Access

Someone permitted to view a lineage graph is not necessarily permitted to download raw `Payment` files or PII snapshots. Manifest URLs must be gated by storage/catalog authorization; never embed long-lived presigned URLs in widely shared metadata.

## 23. Investigating Discrepancies: Comparing Two Manifests in Causal Order

When two reports for the same day yield different revenue, do not start by guessing "the Stream API is flaky". Compare in order:

```text
(1) Input scope/snapshot/range/raw hash
     ↓
(2) Schema fingerprint + parser artifact
     ↓
(3) Effective config + semantic flags/timezone
     ↓
(4) Rule version/spec + code artifact
     ↓
(5) Reference snapshots/as-of join
     ↓
(6) Validation/filter/dedup/join counters
     ↓
(7) Per-key SUM/COUNT + record IDs
     ↓
(8) Output canonical hash + publication state
```

### Example Comparing Two Manifests

```text
Manifest A:
  sourceCanonicalSha256 = SHA_A
  schemaSha256 = SCH_1
  configSha256 = CFG_1
  ruleSpecSha256 = RULE_1
  resultSha256 = OUT_A
  recordsRead=7, paid=6, filtered=1, total=185.50

Manifest B:
  sourceCanonicalSha256 = SHA_A
  schemaSha256 = SCH_1
  configSha256 = CFG_2
  ruleSpecSha256 = RULE_1
  resultSha256 = OUT_A
  recordsRead=7, paid=6, filtered=1, total=185.50
```

Evidence-based conclusion: **canonical input/schema/rule/output stayed unchanged**, while config changed. Diff `CFG_1` vs. `CFG_2` to check whether chunk size, parallelism, or something else changed; never assert two runs are identical merely because revenue totals match.

If `resultSha256` changes while all input, schema, rule, config, reference, and code digests **match**, investigate:
- Nondeterministic output ordering (`HashMap` iteration, race conditions).
- Unpinned canonicalizer or runtime dependency.
- Unversioned external I/O or caches returning varying responses.
- Side effects or leftover state from prior runs.
- Concurrency bugs, arithmetic issues, or missing source coverage.
- Dependencies omitted from the manifest.

### Narrowing Down Techniques

- Diff source ranges, object generations, and raw bytes prior to decoding.
- Run the parser with the same schema on a small fixture and compare record envelopes.
- Compare validation/reject counts and error codes per stage.
- Trace an incorrect `customerId` backward: output → contributing event IDs/revisions → source locators.
- Use per-chunk/per-key checksums to isolate mismatches quickly.
- If only one partition differs, inspect attempt winners, version drift, hot keys, and checkpoint gaps.
- When fixing, publish a **new `reportVersion`** without erasing evidence of the old version.

## 24. Test Matrix for Versioning, Lineage, and Reproducibility

| Case | Change / Action | Expected Result |
|---|---|---|
| Same input, re-run | Identical source/schema/config/rule | Canonical digests and per-key `SUM/COUNT` match |
| Reorder List preserving ordinal | Same `Payment` set | Canonical source and output digests match in the example |
| Change one amount | e-02 `20.50` → `21.50` | Source digest, `c-01` SUM, and output digest change |
| Change `eventTime` | e-02 time changes | Source digest changes; summary may stay unchanged if rule ignores time |
| Change one `customerId` | e-02 `c-01` → `c-02` | Grand total may stay equal; per-key and output digests must change |
| Change status PENDING → PAID | e-05 amount `999.00` | Rule output/COUNT and source digest change |
| Change `chunkSize` 3 → 4 | Execution config | Config digest changes; summary stays identical |
| Change PAID-only rule | Include other status | Rule version/digest and expected output must change |
| Edit rule text without changing code | Metadata drift | Test semantic/spec consistency; never trust labels alone |
| Rename schema ID with unchanged text | Alias/version rename | Manifest reflects identity; check compatibility policy |
| Change schema field type | decimal → floating point | Schema digest changes; test parsing/precision |
| Add optional field | Payment v2 | Reader compatibility tests per format |
| CSV columns swap position | Index-based reader | Test catches parse corruption and requires schema |
| Input has duplicate `eventId` | Two records in snapshot | Demo fails rather than silently double-counting |
| Same `eventId`, different payload | Conflict | Quarantine/fail per contract; never keep arbitrarily |
| Invalid decimal scale | `20.5` instead of `20.50` | Validation fails per demo |
| Null input field | `customerId=null` | Cleanly rejected, keeping source locator |
| Unicode canonicalization | NFC/NFD | Follows normalization policy or distinct digests |
| Canonical delimiter collision | ID contains `\|` | Serializer must escape/length-prefix; demo regex rejects |
| LF vs. CRLF file | Semantically identical CSV | Raw byte hash differs; normalized digest may match |
| Hashing object ETag | Multipart storage object | Never assume ETag equals SHA/MD5 |
| Reference snapshot changes | Different tier/FX table | Manifest pins version; as-of join re-verifies |
| Temporal join overlap | Two valid records at same time | Reports cardinality violation |
| Config flag changes mid-job | Chunk A/B across epochs | Reject mixed partials or split report epochs |
| Code artifact changes | Build v1 → v2 | Record artifact digest; run equivalence/acceptance tests |
| Source log retention expired | Replay offset gone | Report irreproducibility from source; never fake success |
| Partial chunk retry | Two attempts for same chunk | Picks one winner; no double `SUM` |
| Two distinct chunks, same `Stats` | Identical `SUM/COUNT` | Both retained because `chunkId` differs |
| Overlapping chunk ranges | Lost completeness | Reconciliation FAILS before publish |
| Missing chunk range | Gap | Never published as a complete report |
| Sink commits, ACK lost | Replay | Idempotent effect by business ID |
| Incomplete output staging | Crash before checksum | Never transitions to `PUBLISHED` |
| Manifest pointer race | Two report versions publish | Backend CAS/fencing |
| Streaming late event | Already published window | Versioned correction per policy |
| CDC customer change | rev1→rev2 | Retract old/add new; update lineage |
| Valid hash on tampered manifest | Attacker edits both | Integrity trust requires signatures/ACLs |
| Secrets in manifest | Printing raw config | Redaction/permission tests block write |
| Re-run differs with identical digests | Nondeterminism / missing dependency | Fail and trace root cause; never claim reproducible |
| Output totals equal, IDs differ | Swapped contributions across customers | Per-key + lineage tests catch it |
| Only terminal `Stream.collect` succeeds | No sink commit | Never report as published |

### Testing at Multiple Levels

**Unit tests:** canonicalization, schema/rule/config version parsing, SHA-256 UTF-8 byte encoding, validation, decimal precision, duplicate detection, mappers, and expected manifest fields.

**Metamorphic/property tests:** reorder inputs while preserving ordinals; vary chunk size/parallelism; compare per-key outputs; mutate fields/records; test canonical round-trip decoding and escaping.

**Integration tests:** versioned object stores/registries, reference snapshots, staging/atomic publication, CAS/fencing, checkpoints, restore/replay, and lost responses after commit.

**Governance/security tests:** manifest access control, retention, secret redaction, tamper detection, audit logs, and reporting reproducibility when an artifact expires.

## 25. Monitoring Metrics and Pre-Publication Quality Gates

Metrics fall into four/six operational groups:

| Group | Metric | Meaning |
|---|---|---|
| **Input coverage** | `sourceRecordsExpected/Read`, ranges, byte count | Was the exact scope read? |
| **Quality** | `parseRejected`, `validationRejected`, `duplicateCount`, `referenceMisses` | Are there missing, invalid, or conflicting records? |
| **Processing** | `processedByRuleVersion`, `stageLatency`, `retryAttempts`, `inFlight` | Is there version drift, latency, or retry activity? |
| **Business reconciliation** | `PAID_COUNT`, per-key `SUM`, output rows, result digest | Are numerical results accurate? |
| **Publication** | `stagedParts`, `validatedParts`, `committedManifestVersion` | Was the final version published safely? |
| **Lineage completeness** | `missingSourceVersion`, `unknownRuleDigest`, `unversionedReferenceLookups` | Are any dependencies unpinned? |

### Contract-Driven Gating, Not Arbitrary Thresholds

For example, a financial report may require:
- 100% of source ranges/chunks in the snapshot processed or explicitly rejected per policy.
- Zero unresolved `UNKNOWN_SCHEMA`, `RULE_VERSION_MISMATCH`, or `JOIN_CARDINALITY_VIOLATION`.
- `sum(groupCount)`, per-key totals, and output checksums reconcile as PASS.
- All partials share the permitted schema/config/rule/reference epoch.
- No staging manifest treated as published.
- Source/code/reference artifacts remain accessible within committed retention.

Non-critical analytics pipelines may tolerate a rejection rate **under a versioned policy**; specify denominator, scope, and rationale rather than adopting "under 5% is fine" everywhere.

### Metrics Do Not Replace Underlying Data

Identical checksums/digests and counters can still miss bugs if the schema ignores an important field or one erroneous event cancels out another by the exact same amount. Maintain authorized access to record-level provenance/ledgers for investigation.

### Alerts and Evidence Sources

Trigger alerts when:
- A version falls outside the approved set.
- Source/manifest checksums mismatch.
- A partition stalls or checkpoints lag.
- One chunk produces multiple "winners" or fencing fails.
- Output fingerprints change when input/dependency identities supposedly remained identical.
- Duplicate/validation error counts spike abnormally.
- A new canonicalizer yields different outputs on golden fixtures.

Alerts should link to `runId`, `manifestId`, `jobVersion`, stage, and error code; never push raw `Payment` records containing PII into metric labels.

## 26. Step-by-Step Practical Process for Building Lineage

1. **Define the output contract first:** published metrics, group keys, currencies, precision, time windows, ordering, and update/retraction semantics.
2. **Classify dependencies:** raw sources, schemas/parsers, rules, configs, code/dependencies, references, sink schemas, and publication policies.
3. **Lock namespaces and formats per version:** `sourceId + generation`, `schema subject/version`, `ruleId/version`, `configDigest`, `artifact digest`.
4. **Pin source snapshots or offset ranges:** sufficient retention and source incarnation/partition IDs; never read "latest" in a reproducible run.
5. **Pin effective rules/configs/references:** including dynamic flags, temporal joins, and code artifacts.
6. **Define canonical serialization:** field order, encoding, newlines, nulls, numbers/timezones, delimiter escaping, version; distinguish raw vs. normalized hashes.
7. **Attach lineage envelopes:** source locators, schema/rule/config IDs, event/revision IDs at the ingest/normalize boundary.
8. **Separate errors/filtered/duplicates from accepted records:** preserve metrics and error logs so zero output is not mistaken for failure.
9. **Design partial aggregates + manifests:** chunk ID/ranges, worker attempt, content checksums, counts, `SUM`, dependency digests.
10. **Prevent mixed-version merges:** coordinator verifies all partials match the job context and ownership.
11. **Reconcile independently:** source coverage, per-key `SUM/COUNT`, per-stage counts, numeric precision, record IDs, and expected schema.
12. **Write immutable staging outputs:** file/schema versions and checksums; prevent readers from seeing staging as published.
13. **Publish via storage-appropriate commit protocol:** transactions/CAS/manifest pointers/fencing with idempotent retries.
14. **Bind lifecycle/retention:** retain inputs, references, and code for the required reproducibility window; enforce access control.
15. **Test with fault injection:** crashes before/during/after sink commit, source replays, chunk retries, rescaling, late events.
16. **Investigate mismatches:** diff manifests along input→schema→config→rule→reference→output; create new report versions when fixing bugs.
17. **Respect QA workflow boundaries:** creating Markdown and marking `WRITTEN` is only an authoring state; academic QA/publishing comes later in the pipeline.

### Minimum Manifest Checklist for a Published Report

| Question | Required Evidence |
|---|---|
| Which data was read? | Source snapshot/version + ranges + distinct raw/normalized digests |
| What was the actual schema? | Schema ID/fingerprint + parser/codec version |
| Which rules/config applied? | Effective config digest + rule version/artifact |
| Were reference tables used? | Reference snapshot + as-of policy or `NONE` |
| Which code executed? | Commit/build artifact digest + key dependencies |
| Was data complete? | Coverage/quality counters, chunk manifests, and checksums |
| Are numbers accurate? | Per-key `SUM/COUNT` + independent oracle/acceptance tests |
| Who was allowed to commit? | Winner/fencing/transaction record |
| Is the output versioned? | Output schema, report version, result checksum |
| Was publication safe? | Committed manifest + pointer version/published state |
| Is it replayable? | Retention/raw sources/references/rule artifacts/offsets |
| Is metadata protected? | ACLs, secret redaction, integrity/audit policy |

## 27. Common Anti-Patterns and Fixes

### 27.1. Recording Only a File Path or Name

**Wrong:** `source="payments.csv"`. Files can be overwritten.

**Fix:** record `sourceId, object generation/snapshotId, raw byte checksum, size, source range` and preserve immutable sources within retention.

### 27.2. Recording Only `gitBranch=main`

**Wrong:** branches move to different commits.

**Fix:** pin commit/build artifact digests, dependency locks, rule artifacts, and key runtime versions.

### 27.3. Using `config=prod.yml`

**Wrong:** overrides, environment variables, and feature flags can differ.

**Fix:** snapshot effective config (excluding secrets) and its digest; keep secret references/versions under ACLs.

### 27.4. Reading `current` References During Replay

**Wrong:** customer tiers or FX rates changed since the event occurred.

**Fix:** use pinned reference snapshots/as-of joins with effective intervals; surface missing/overlapping reference errors clearly.

### 27.5. Deduplicating Records Using a `Set`

**Wrong:** Java `equals/hashCode` may not match business ID/revision semantics; a valid correction might be dropped or summed twice.

**Fix:** ledger keyed by business key, revision/state transitions, conflict detection, and idempotent sinks.

### 27.6. Hashing Outputs Without Defining a Canonicalizer

**Wrong:** `HashMap` iteration order, locale, CRLF, and decimal formatting cause identical logical results to yield different digests.

**Fix:** canonical schema/order/encoding/number/time/normalization + canonicalizer version and golden fixtures.

### 27.7. Treating Schema/Rule Text Hashes as Binary Hashes

**Wrong:** deployed code may diverge from documentation.

**Fix:** record **both spec fingerprints and artifact digests/build provenance**, and run acceptance tests.

### 27.8. Merging Partials by Output Values

**Wrong:** two different chunks sharing identical `Stats` may be dropped, while retried chunks may be counted twice.

**Fix:** logical `chunkId`, source ranges, `attemptId`, fencing/winners, and manifests.

### 27.9. Using a Result Digest as Proof of Input Completeness

**Wrong:** dropping one 10.00 transaction and double-counting another 10.00 transaction preserves the grand total.

**Fix:** source coverage, per-group stats, event IDs/provenance, and validation/filter/duplicate counters.

### 27.10. Marking `PUBLISHED` Immediately After a Write Succeeds

**Wrong:** missing partials, checksum failures, or lost commit responses may still exist.

**Fix:** staged → reconciled → committed manifest → published pointer; idempotent retries per report version.

### 27.11. Using the Job Clock as Event Time

**Wrong:** backfills/replays shift dates and windows when re-run.

**Fix:** preserve original `eventTime`, timezone, watermark/lateness policies, and rule effective intervals.

### 27.12. Putting Secrets/PII Into Manifests and Only Hashing Them

**Wrong:** leaks sensitive information or allows hash guessing.

**Fix:** redact and enforce access control, store secret references/versions, and separate sensitive content from broad-access metadata.

## 28. Applied Exercises

**Exercise 1 — Classifying versions.** Given fields `sourceUri`, `sourceVersionId`, `rawSha256`, `schemaId`, `featureFlagVersion`, `ruleVersion`, `jarSha256`, `referenceSnapshot`, and `reportVersion`, classify them into the six dependency axes and two run/output axes; explain which can change on a mere worker retry.

**Exercise 2 — Running the Java 17 example.** Run `ProcessingLineageExample`, verifying `SUM/COUNT` = `185.50/6`. Change `chunkSize=3` to 1, 2, 4, and 7, record the differing config digests, and prove canonical outputs remain identical. For very large inputs, what memory/partial-state bounds are needed?

**Exercise 3 — Modifying an amount.** Change e-02 amount from `20.50` to `21.50`. Predict changes to source digest, result digest, `SUM(c-01)`, and overall `SUM`; which schema/config/rule digests **do not need to change**?

**Exercise 4 — Modifying a non-aggregated field.** Change e-02 `eventTime` from 10:02 to 10:03 (keeping status, amount, customer unchanged). Explain why `canonicalSourceSha256` changes while `resultSha256` under the sample rule stays unchanged. If the rule switched to tumbling windows, when would the result change?

**Exercise 5 — Confusing raw vs. canonical hashes.** Two CSVs hold identical records, one using LF and one using CRLF. Raw byte hashes differ; state conditions making normalized digests identical. Propose metadata to retain proof of which file was read.

**Exercise 6 — Delimiter collision.** If `eventId` allowed `|`, prove two distinct field tuples could yield the same `|`-joined canonical string. Design UTF-8 escaping or length-prefixing, add round-trip tests, and bump `canonicalizerVersion`.

**Exercise 7 — Schema migration.** Payment v2 replaces `amountUsd` with `amount` + `currency`. Write v1→v2 migration rules and compatibility tests handling USD/VND. Why is renaming the schema alone insufficient?

**Exercise 8 — Rule effective time.** Rule-v2 takes effect on 2026-12-01. An `eventTime=2026-11-29` event is replayed on 2026-12-03. Compare selecting rules by event time vs. processing time, analyze output differences, and record the policy in the manifest.

**Exercise 9 — Feature flag drift.** Partition A enables `includeRefunded=false` while B enables `true` in the same report. Design config epoch pinning, reject mixed partials, and migrate cleanly to a new version when a rule truly must change.

**Exercise 10 — Reference temporal join.** Customer c-01 is GOLD until Nov 20, SILVER from Nov 20. A payment has `eventTime` Nov 29, yet the job replays on Dec 15 after the dimension reverts to GOLD. Select the right tier, list metadata to preserve, and add interval-overlap tests.

**Exercise 11 — CDC correction.** Payment p-01 rev1 has 100 USD for c-01; rev2 has 120 USD for c-02; rev2 is replayed. Compute retractions/additions and per-key `COUNT`; design idempotent keys, latest-revision storage, and before/after lineage.

**Exercise 12 — Two chunks with identical Stats.** Two different chunks both yield `SUM=200,COUNT=5`. One chunk retries across two attempts. Why does `Set<Stats>` drop revenue while summing every partial doubles it? Design chunk manifests and winner/fencing.

**Exercise 13 — Publish crash drill.** Write a timeline: crash at 70% of staged file, crash after checksum before manifest, crash after publish before response. For each point, determine durable state, retry conditions, and recovery path.

**Exercise 14 — Streaming checkpoints.** A partition has offsets 40, 41, 42; the sink committed 40 and 42 while 41 is still pending. Which `nextOffset` is safe to checkpoint without other durable handoffs? What after 41 commits? Why does calling `onNext` or `request(n)` not change the answer?

**Exercise 15 — Reproducibility investigation.** Two manifests differ in `configSha256` and `resultSha256`, while sharing identical `source/schema/rule/artifact`. Outline an investigation across semantic configs, nondeterministic ordering, missing reference snapshots, and numeric precision; list evidence to gather.

**Exercise 16 — Retention and security.** Policy requires 180-day replayability, yet source log retention is 30 days and old rule JARs purge after 60 days. Propose a retention plan, ACLs, artifact mirrors, secret-reference policies, and how to report honestly when missing dependencies prevent reproduction.

**Exercise 17 — Quality matrix.** Given 10,000 inputs with 100 parse errors, 50 validation errors among parsed rows, 200 duplicate deliveries among validated rows, and 900 PENDING among unique rows: compute `recordsParsed`, `recordsValidated`, `uniqueEvents`, and `acceptedPaid` assuming only PAID/PENDING exist; write group-count invariants and add a join fan-out scenario forcing the invariant to change.

**Exercise 18 — Capstone design.** Build a `read → parse → validate → normalize → dedup → enrich → groupBy → publish` pipeline for `DATA_PROCESSING`. Create a manifest schema, source/chunk lineage envelopes, effective config snapshots, schema/rule/reference versions, canonicalizer, error side outputs, per-key `SUM/COUNT`, checkpoint policies, and a publication state machine. Explain how re-running the same snapshot proves a new report produces the exact same canonical digest when all dependencies are pinned.

### Key Takeaways

**An output can be reliably reconciled and reproduced only when you know the exact versions of the source, schema, configuration, rules, execution code, and reference data that produced it.** `runId` identifies one execution; `sourceVersion` identifies inputs; `ruleVersion` defines processing semantics; `outputVersion` identifies published artifacts. SHA-256 means something only when **the exact hashed bytes**, canonicalization, and trusted digest storage are defined. In `DATA_PROCESSING`, preserve provenance across filters/joins/aggregations, record full coverage and per-key `SUM/COUNT`, prevent duplicates on retries, and publish only after reconciliation. **A manifest is technical evidence of a verified pipeline—not a substitute for source data, checkpoints, idempotent sinks, or security audits.**
