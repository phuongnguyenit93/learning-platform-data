# Trade-Offs Between Base64, MTOM, and Temporary File Storage

> **Chapter:** Performance and Operations  
> **Module:** SPRING_WEB_SERVICES — contract-first SOAP service development with Spring Web Services, XSD/WSDL design, JAXB mapping, building endpoints and SOAP clients; handling SOAP Faults, interceptors, XML security, WS-Security, certificates, and compatibility testing for stable enterprise system integration.

## 1. The Binary Transport Problem in SOAP

When a SOAP operation must carry images, PDFs, digitally signed documents, or archives, there are several ways to represent and store the data. Three options are commonly compared:

- **Inline Base64:** binary data is encoded as text inside an XML element of the SOAP Body.
- **MTOM/XOP:** SOAP XML contains an XOP reference; binary data travels in a MIME attachment.
- **Temporary files:** the application streams data to disk or intermediate storage to avoid keeping the entire content on the heap.

Separate two orthogonal axes. Base64 and MTOM govern **how binary data is represented on the wire**. Temporary files govern **where data is buffered/stored during processing**. An application can receive MTOM and spool the attachment to a temporary file, or receive Base64, decode it, and write it to a file. Hence, these three options are not mutually exclusive.

Choosing poorly can bloat payloads, increase heap pressure, create multiple copies, fill disks, leak temporary data, or break partner parsing. Choosing well balances performance, interoperability, security, and operations.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish inline Base64, MTOM/XOP, and temporary-file buffering.
2. Estimate Base64 expansion and memory/copy costs across layers.
3. Understand MIME multipart, XOP Include, and attachment Content-IDs.
4. Select JAXB binary mappings matching the contract and actual implementation.
5. Design stream-to-file, file-to-stream, and safe cleanup lifecycles.
6. Bound bytes, concurrency, temp disk, duration, and file counts.
7. Evaluate interoperability, WS-Security, antivirus scanning, and data-at-rest protection.
8. Handle timeouts, retries, partial failures, idempotency, and file lifecycles.
9. Write an architecture decision record backed by measured workload evidence.

**Principle:** Base64/MTOM is a wire contract decision; temp files are a buffering/storage decision. Never substitute one decision for the other.

## 2. Three Options and Typical Architecture

~~~mermaid
flowchart TB
    A["SOAP client"] --> B{"Binary representation"}
    B --> C["Base64 element in XML"]
    B --> D["MTOM/XOP MIME package"]
    C --> E["SOAP Body / XML parser"]
    D --> F["SOAP root part + MIME attachment"]
    E --> G["Decode / stream / temp storage"]
    F --> G
    G --> H["Validation / malware scan / business"]
    H --> I["Durable storage or downstream"]
~~~

The diagram shows that both wire representations can ultimately pass through a buffering/storage stage. Temporary files may appear on the client before sending, on the server on receipt, during antivirus scanning, or when staging for object storage.

| Option | Wire Representation | Buffering / Storage |
|---|---|---|
| Inline Base64 | Text inside SOAP XML | May sit in XML buffer, String/byte[], or file after decoding |
| MTOM/XOP | MIME multipart; XML references binary | Can stream, buffer, or spool attachment |
| Temporary file | Does not define a wire format itself | Intermediate disk/file/object storage; pairs with Base64 or MTOM |

## 3. How Inline Base64 Works

Base64 represents binary bytes using an ASCII character set safe to embed inside XML elements.

~~~xml
<doc:UploadDocumentRequest
    xmlns:doc="urn:example:documents:v1">
  <doc:documentId>DOC-1001</doc:documentId>
  <doc:fileName>invoice.pdf</doc:fileName>
  <doc:content>JVBERi0xLjQKJ...</doc:content>
</doc:UploadDocumentRequest>
~~~

In Java, the contract may map `content` to `byte[]`:

~~~java
public class UploadDocumentRequest {
    private String documentId;
    private String fileName;
    private byte[] content;

    // getters/setters
}
~~~

JAXB typically encodes `byte[]` to Base64 text on marshal and decodes it on unmarshal. This mapping is convenient and simple for small files with broad consumer tooling support, yet it does not imply streaming. One file may exist simultaneously as a `byte[]`, XML text/buffers, and copies inside the transport/parser.

### 3.1. Base64 Expansion

Approximate Base64 character count:

[
L = 4 \times \lceil N/3 \rceil
]

Where N is the number of binary bytes. For large files, overhead is roughly 33.3% above raw binary size, before XML tags, whitespace, and SOAP headers.

Approximate examples:

| Original Binary | Approximate Base64 Characters |
|---:|---:|
| 300 KiB | 400 KiB |
| 3 MiB | 4 MiB |
| 15 MiB | 20 MiB |
| 75 MiB | 100 MiB |

These figures reflect Base64 text wire size only; heap usage can be higher due to character encoding, object graphs, temporary buffers, and copies. Never apply a single fixed multiplier to predict heap across all JDKs/parsers.

### 3.2. Advantages and Limitations

**Advantages**
- Simple XML contract; binary sits directly inside the payload element.
- Easy to inspect with standard XML tools and test fixtures.
- Supported by many SOAP clients without requiring MTOM.
- Easy to adopt for small binaries with strict size bounds.

**Limitations**
- Larger XML due to Base64 expansion.
- JAXB `byte[]` usually materializes the full content.
- Logging/copying XML creates additional large copies.
- Hard to stream incrementally across multiple framework layers.
- The XML parser must process a giant text node.
- Retrying resends the entire binary, costing bandwidth/CPU.

Base64 is a sensible choice for small payloads when compatibility is critical; do not assume it fits large files.

## 4. MTOM/XOP: Separating Binary Data from XML Text

MTOM (SOAP Message Transmission Optimization Mechanism) pairs with XOP (XML-binary Optimized Packaging) to optimize binary transmission in SOAP. The root SOAP part remains an XML infoset, while binary content can be moved into a MIME attachment referenced via `xop:Include`.

~~~xml
<doc:UploadDocumentRequest
    xmlns:doc="urn:example:documents:v1"
    xmlns:xop="http://www.w3.org/2004/08/xop/include">
  <doc:documentId>DOC-1001</doc:documentId>
  <doc:fileName>invoice.pdf</doc:fileName>
  <doc:content>
    <xop:Include href="cid:attachment-001"/>
  </doc:content>
</doc:UploadDocumentRequest>
~~~

The MIME package holds the root SOAP XML part and the attachment part with a matching `Content-ID`. Transport and message factory collaborate to represent binaries using MTOM/XOP.

### 4.1. MTOM Does Not Turn the Business Contract into a Different File Type

Fundamentally, MTOM optimizes how binary data is serialized in a SOAP message. The schema still defines a binary element (typically `xs:base64Binary`); consumers must understand MTOM/XOP and MIME packaging to reconstruct the content.

A consumer that only supports inline XML/Base64 may fail to read an MTOM package even though the XSD still specifies `base64Binary`. Therefore, MTOM is an interoperability choice that must be validated across all client and server stacks.

### 4.2. Advantages

- Avoids Base64 expansion inside the root XML part when optimized.
- Allows handling MIME attachments separately from XML control metadata.
- Well suited for large binaries when contracts require file transfer over SOAP.
- Cuts parser overhead on massive Base64 text nodes.
- Can support streaming/spooling depending on transport and implementation.

### 4.3. Limitations

- Requires both client and server to support MTOM/XOP.
- MIME multipart, `Content-ID`, boundaries, and root parts complicate transport.
- Message factories/HTTP senders may still buffer attachments in memory.
- Security signatures/encryption covering attachments require proper configuration.
- Proxies/gateways may alter MIME messages or lack support.
- Plain XML log debugging will not show attachment bytes.

### 4.4. Thresholds and Enabling Optimization

Some stacks support a size threshold deciding when binaries stay inline versus moving to an attachment. Threshold values depend on workload, client support, and implementation version. Never assume every tool shares the same default threshold.

When enabling MTOM, verify:
- The client enabled MTOM on its binding/marshaller.
- The server message factory/transport supports attachments.
- The XSD and WSDL contract are published accurately.
- MIME requests/responses work over real HTTP.
- Payloads smaller and larger than the threshold work properly.
- Attachment integrity and cleanup on failure.

## 5. Temporary Files Are a Buffering Strategy, Not a SOAP Wire Format

Temporary files help lower peak heap for large data. Instead of keeping an entire binary in `byte[]`, the application copies the stream to a file and processes it in chunks.

~~~text
HTTP/MIME stream
    → bounded input stream
    → temporary file
    → size/checksum validation
    → malware/content scan
    → durable storage
    → delete temporary file
~~~

Temporary files can pair with:
- Base64 decoded by a parser and written to disk.
- MTOM attachment streams spooled to disk.
- Outbound upload files already on disk sent via MTOM.
- Downloaded SOAP responses streamed to a file rather than materialized as `byte[]`.

### 5.1. Benefits

- Avoids holding large binaries on the heap.
- Lets scanners/parsers process the file sequentially.
- Enables downstream retries from the staged file without re-fetching from the source.
- Fits pipelines requiring checksums, scanning, inspection, or promotion to durable storage.
- Decouples message receipt lifecycle from business processing lifecycle when backed by clear queues/jobs.

### 5.2. Costs and Risks

- Higher disk I/O, latency, and storage consumption.
- Requires quotas, cleanup, and orphan handling.
- Files may contain PII/secrets and require at-rest protection.
- Must prevent path traversal, symlink attacks, and filename injection.
- Disk full or permission failures can fail requests.
- Concurrent uploads can exhaust disk space or inodes.
- Temp files do not automatically make the transport streaming; upstream layers may still buffer the whole message.

### 5.3. Temporary Directories and Filenames

Never construct paths directly from caller-controlled filenames. Generate random names using OS/framework APIs, write to a private directory with tight permissions, and never expose it under a web root.

~~~java
Path tempFile = Files.createTempFile(
        configuredTempDirectory,
        "soap-upload-",
        ".part");
~~~

Prefix/suffix names are not the place to embed sensitive metadata. Read `configuredTempDirectory` from server configuration rather than hardcoding a developer path. Verify the directory exists, is writable, sits on a quota-enforced volume, and does not follow symlinks outside controlled boundaries.

## 6. Resource Cost Comparison

| Criterion | Inline Base64 | MTOM/XOP | Temp File |
|---|---|---|---|
| Wire bytes for binary | ~1/3 expansion | Near binary size plus MIME overhead | Depends on Base64/MTOM used |
| XML parsing | Huge text node | Smaller root XML, separate attachment | Not a wire choice |
| Heap | Easy to create String/byte[] copies | Can be lower with streaming/spooling; implementation-dependent | Reduces binary heap if truly streamed |
| CPU | Base64 encode/decode | MIME/XOP packaging/parsing | Disk I/O, checksum/scan |
| Disk | Not required | Not required, though may spool | Requires quotas and cleanup |
| Compatibility | Broader | Must confirm MTOM support | Internal implementation detail |
| Debugging | Readable, though XML is huge | Needs MIME-aware tooling | Needs file lifecycle tracing |
| Failure modes | Heap/CPU, payload size | MIME/Content-ID, streaming, negotiation | Disk full, orphans, permissions |
| Best suited for | Small/bounded binaries | Large binaries over SOAP | Staging/scanning/retry workflows |

No single option is always fastest. MTOM cuts wire/heap expansion, yet MIME/transports may still buffer. Temp files cut heap, yet shift cost to disk, I/O, and lifecycle management.

## 7. JAXB Mapping and Avoiding Large File Materialization

### 7.1. `byte[]` Mapping

The standard JAXB mapping for `xs:base64Binary` is `byte[]`. This works well when:
- Payloads are small or have a low maximum cap.
- Business logic needs all bytes at once.
- A heap budget is measured and concurrency is bounded.

Never accept unbounded files into `byte[]` on an endpoint serving concurrent requests.

### 7.2. `DataHandler`/`DataSource` and Attachment-Aware Mapping

Some JAXB/activation/SOAP stacks use `DataHandler` or `DataSource` to represent binaries/attachments depending on bindings and implementation. This can enable stream access or deferred content better than `byte[]`, though it does not guarantee end-to-end streaming.

Verify:
- Actual binding customizations.
- How long `DataHandler` streams remain valid and who owns/closes them.
- Whether the framework materializes attachments before invoking the endpoint.
- Whether streams are one-shot or repeatable.
- Whether retries require rewinding/copying or retaining a staged file.
- Whether files get deleted before async processing finishes.

Never mix `javax.activation` and `jakarta.activation` types. Package namespaces depend on your JDK and framework generation.

### 7.3. Contract DTOs vs. Internal Commands

Keep JAXB wire DTOs at the boundary:

~~~text
SOAP Base64/MTOM
   → JAXB DTO / attachment handle
   → validate size + checksum + policy
   → staging/storage adapter
   → internal document reference
   → business service
~~~

Business services should work with document references/metadata or managed stream abstractions rather than passing huge `byte[]` arrays across layers unnecessarily.

## 8. Spring-WS and MTOM Configuration

Spring-WS uses `WebServiceMessageFactory`, the marshalling layer, and transport senders to handle SOAP messages. Exact configuration depends on the Spring-WS release, SOAP message implementation (such as SAAJ or others), JAXB provider, and activation APIs.

Verify in your application:
- Does `MessageFactory` support MIME attachments and MTOM?
- Is the marshaller configured as MTOM-enabled per its API/provider?
- Do message senders/receivers preserve attachment stream lifecycles properly?
- Do both server and client advertise/enable the required profile?
- Does the servlet/container have appropriate body limits?
- Do interceptors/logging avoid copying full attachments into memory?
- Does WS-Security policy cover signing/encrypting attachments if required?

Do not toggle one MTOM boolean and assume streaming works. Inspect actual HTTP multipart wire messages and heap profiles on large payloads.

## 9. Temporary-File Lifecycle: Create, Use, Promote, and Delete

Every temporary file needs an explicit lifecycle. Example:

~~~mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Receiving
    Receiving --> Validating
    Validating --> Scanning
    Scanning --> Promoting
    Promoting --> Durable
    Durable --> Deleted
    Receiving --> Failed
    Validating --> Failed
    Scanning --> Failed
    Promoting --> Failed
    Failed --> Cleanup
    Cleanup --> Deleted
    Deleted --> [*]
~~~

### 9.1. Lifecycle Rules

1. Create the file in a controlled directory with a random name.
2. Stream in chunks and enforce maximum bytes while reading.
3. Upon completion, flush/close the stream and verify actual size.
4. Compute checksums if required by contract or workflow.
5. Verify content type from actual file content, not just filename/headers.
6. Scan/quarantine before allowing downstream use.
7. Promote/copy to durable storage using a transaction/idempotency strategy.
8. Record metadata and job status consistently.
9. Delete the temporary file after durable commit or terminal failure.
10. Run scheduled cleanup for orphaned files left by crashes or restarts.

Never delete the temp file when the HTTP request finishes if an async worker still needs it. Transfer ownership explicitly from request scope to the job/storage lifecycle.

### 9.2. Cleanup in Java

~~~java
Path temp = Files.createTempFile(tempDirectory, "soap-", ".tmp");

try {
    try (InputStream in = attachmentStream;
         OutputStream out = Files.newOutputStream(temp)) {
        in.transferTo(out);
    }

    validateFile(temp);
    scanFile(temp);
    promoteToDurableStorage(temp);
} finally {
    Files.deleteIfExists(temp);
}
~~~

This suits synchronous processing where promotion completes before `finally` runs. For async jobs, do not delete in the HTTP thread's `finally` block; transfer file ownership to the job record and let the worker/cleanup process handle deletion.

## 10. Resource Limits and Abuse Prevention

Apply independent limits at each layer:

| Limit | Purpose |
|---|---|
| Max HTTP request bytes | Reject oversized bodies at ingress |
| Max decompressed bytes | Block compression expansion bombs |
| Max attachment count | Prevent excessive MIME parts |
| Max bytes per attachment | Cap individual files |
| Max total attachment bytes | Cap aggregate request volume |
| Max XML depth/elements | Bound parser complexity |
| Max temp disk per request/tenant | Prevent volume exhaustion |
| Max concurrent uploads | Bound peak memory and disk I/O |
| Max upload duration | Prevent indefinite resource holding |
| Max queued jobs | Prevent backlogs from pinning files/metadata |

Enforce byte limits while reading the stream, not merely by inspecting `Content-Length`, since headers may be absent or untrustworthy across some transports/proxies. Enforce decompressed byte limits if HTTP compression is enabled.

### 10.1. Admission Control

If heap or temp volume nears capacity, reject or queue new work per policy rather than accepting files until OOM or disk full. Use bounded queues, per-partner quotas, and controlled error responses.

### 10.2. Untrusted File Content

Never trust:
- Filename extensions.
- Caller-supplied `Content-Type`.
- `Content-Length`.
- Caller-supplied checksums before verifying them.
- XML metadata claiming file type.

Validate file signatures/content against a business allowlist, scan for malware as required, and never render or execute received files on the server.

## 11. Security: Data in Transit, Temp Storage, and Message Integrity

### 11.1. TLS and WS-Security

TLS protects the HTTP transport; WS-Security provides message-level signatures/encryption per policy. When payloads use MTOM, verify whether policy properly covers attachment data. Never assume signing the SOAP Body XML automatically protects binary attachments unless configured by the profile.

### 11.2. Temp Files at Rest

Temporary files require:
- Directory permissions restricted to the service account.
- Encryption at rest or encrypted volumes per data classification.
- Never sitting under a web root or public shared volume.
- Filenames free of PII or business secrets.
- Short retention and automated cleanup.
- Auditing of file access, promotion, and deletion.
- Backup/snapshot controls so deleted files do not linger unintentionally.

Deleting a file via `Files.delete` does not guarantee physical media overwrite across storage backends. Where strict secure deletion is required, rely on storage/encryption key lifecycles rather than manual overwriting.

### 11.3. Malware Scanning and Quarantine

Stage files in quarantine before downstream consumption. Define policies for scan timeouts, scanner outages, password-protected files, archive recursion, and unknown formats. Never equate SOAP schema validation with malware or content validation.

### 11.4. XML Security and Attachment Security

XXE and XML parser protections still apply to the root SOAP XML part. Attachments need separate limits on size, file type, archive expansion, and scanning. If attachment references are passed onward, never use guessable reference IDs that let one tenant download another tenant's files.

## 12. Handling Failures, Retries, and Idempotency

A file pipeline has multiple failure points: interrupted uploads, full disks, checksum mismatches, unavailable scanners, durable store timeouts, database commit failures, or lost HTTP responses after the server saved the file.

| Failure Point | Required Behavior |
|---|---|
| Stream truncated | Mark incomplete, clean up temp, do not promote |
| Exceeds size limit | Stop reading, reject, clean up |
| Disk full | Fail cleanly, delete partial file, alert on quota |
| Checksum mismatch | Quarantine/reject, do not commit business state |
| Malware scan failure | Do not promote; retry or dead-letter per policy |
| Durable store succeeds, DB fails | Reconciliation / idempotent promotion |
| DB succeeds, response lost | Client retry does not create duplicate document |
| Worker crash | Job lease/recovery and orphan cleanup |

### 12.1. Idempotency Keys

Use an idempotency key or document ID scoped to the authenticated partner/tenant. Persist processing state and checksum; on retry:
- Same key and same content: return stored outcome or resume safely.
- Same key with different content: reject with conflict.
- Job in progress: do not trigger a second promotion.
- Terminal failure: follow explicit retry policy.

Never use filename as the sole idempotency key.

### 12.2. File Promotion and Database Consistency

Filesystems/object stores and databases rarely share a single ACID transaction. Design a state machine such as `RECEIVING`, `SCANNED`, `STORED`, `COMMITTED`, `FAILED`, with reconciliation for files promoted before metadata committed and vice versa. Use an outbox/job table and durable object keys so workers can resume after restarts.

## 13. Client-Side Strategy

Clients may:
- Encode Base64 from `byte[]` for small files.
- Use an MTOM-capable client stack for attachments.
- Read source files via `InputStream` and use streaming/attachment APIs.
- Stage local temp files when a generated stream needs retries/rewinds.
- Preserve checksum/idempotency metadata across retries.

Do not read entire potentially large files into `byte[]` just to populate a DTO. Still, before picking streaming, verify the client SOAP stack truly supports it without materializing full content inside the marshaller.

Client-side temp files need their own lifecycle: retain them long enough for transport completion/retries per policy, close file handles, delete upon terminal completion, and reap orphans after crashes.

## 14. Server-Side Strategy in Spring-WS

Servers should follow a structured pipeline:

~~~text
HTTP ingress limits
  → SOAP MessageFactory / MIME parsing
  → WS-Security and message validation
  → identify binary/attachment handle
  → bounded stream to staging
  → size/checksum/content validation
  → malware scan / quarantine
  → durable storage
  → commit document metadata/idempotency state
  → SOAP response
~~~

Exact ordering of WS-Security and payload handling depends on policy and framework. Critically, never promote business files before verifying signer identity, authorization, and signed content integrity. Check attachment signature coverage per your security profile.

Never retain attachment bytes in singleton fields or shared mutable DTOs. Close streams per ownership, handle client disconnects, abort staging on cancelled requests, and ensure async workers never depend on files wiped by request cleanup.

## 15. Observability and Capacity Planning

Useful metrics:
- Request bytes, attachment count, and total attachment bytes.
- Base64 vs. MTOM usage.
- In-memory buffer size / attachment spool bytes if exposed by the implementation.
- Temp directory used bytes, free space, file count, and age.
- Upload duration, scan duration, and promote duration.
- Concurrent in-flight uploads.
- Rejected requests by limit reason.
- Cleanup failures and orphan file counts.
- Heap allocations/GC pauses and disk I/O latency.

Use low-cardinality labels such as operation, version, and outcome. Never put document IDs, filenames, arbitrary tenant IDs, or payload text into metric tags.

Base alerts on disk free space, quota utilization, file age, queue depth, and cleanup failures. Perform capacity planning using peak concurrency and worst-case file sizes, not average file sizes alone.

## 16. Case Study: Base64 Uploads Causing OOM, Migrating to MTOM and Staging

### 16.1. Symptoms

A service receives 25 MiB PDFs as Base64 inside the SOAP Body. When multiple partners send concurrently, heap spikes and GC pauses lengthen. An audit interceptor also copies the entire request into a `String`. Client retries on timeout further amplify bandwidth.

### 16.2. Evaluating Options

- Keep Base64: easy compatibility, yet XML text is ~33% larger than binary, and JAXB `byte[]` plus logging allocate heavily.
- Switch to MTOM: removes binary text from root XML, but requires partner stack support; must verify whether the actual implementation streams/spools or still buffers.
- Add temp staging: lowers heap if attachment streams spool in chunks, at the cost of quotas, encryption, cleanup, and durable promotion.

### 16.3. Target Design

1. Keep Base64 for small, strictly capped files.
2. Enable MTOM for partners confirmed to support it.
3. Spool large attachments to an encrypted staging volume with byte limits.
4. Validate checksums/content and scan before promoting.
5. Persist document metadata and idempotency state.
6. Have workers promote to object storage, then clean up staging.
7. Remove full-body logging; log redacted metadata only.
8. Bound concurrency and total temp bytes.
9. Test timeouts and retries after durable store completion.

### 16.4. Acceptance Criteria

- Peak heap, allocation rate, and p95/p99 improve under the same concurrency/profile.
- Binary bytes and checksums remain unchanged.
- Partner clients produce and read MTOM properly.
- Oversized requests are rejected and partial temp files cleaned up.
- Malware or validation failures never promote.
- Crashes/retries produce no duplicate documents.
- Temp volume has quotas/alerts and orphan cleanup.
- WS-Security/integrity requirements remain satisfied.

## 17. Self-Check Exercises

**Exercise 1 — Base64 overhead:** Roughly how many Base64 characters does a 30 MiB binary file produce?

**Answer:** Roughly 40 MiB of characters, excluding XML markup and buffers.

**Exercise 2 — Does MTOM automatically stream?**

**Answer:** Not automatically. MessageFactory, HTTP senders, marshallers, and proxies can still buffer. Profile the actual path.

**Exercise 3 — Is a temp file a third wire format?**

**Answer:** No. Temporary files are a buffering/storage strategy; the wire format remains Base64 or MTOM.

**Exercise 4 — JAXB `byte[]`:** Why is it risky for very large files?

**Answer:** The full binary materializes on the heap, potentially alongside XML Strings, buffers, copies, and concurrency amplification.

**Exercise 5 — Caller-supplied filename:** Can it be used directly as the temp path?

**Answer:** No. Use random names inside a controlled directory to prevent path traversal, symlink attacks, and data leakage.

**Exercise 6 — Cleanup in `finally`:** Is it always right when an async worker reads the file?

**Answer:** No. Transfer ownership to the job lifecycle; delete only after terminal worker completion or cleanup policy execution.

**Exercise 7 — `Content-Type`:** Does a caller sending `application/pdf` prove the file is a PDF?

**Answer:** No. Inspect actual file content/magic signatures and policy rather than trusting headers or extensions.

**Exercise 8 — Disk full:** Should the server keep buffering incoming bytes in heap?

**Answer:** No. Stop reading, fail cleanly, delete partial data, and trigger quota alerts.

**Exercise 9 — TLS:** Does TLS protect temp files at rest?

**Answer:** No. Storage permissions, encryption at rest, retention, and cleanup are required.

**Exercise 10 — Retry after commit:** Response was lost after the server saved the file. What is needed?

**Answer:** An idempotency key, checksum, and processing state so retries do not create duplicates.

**Exercise 11 — MTOM and WS-Security:** Does signing the SOAP Body always sign attachments?

**Answer:** Never assume so. Configure a profile that covers attachment references/content per policy.

**Exercise 12 — Choosing an approach:** 200 KiB files, partners lack MTOM support. What should you use?

**Answer:** Inline Base64 can be appropriate if payload/concurrency bounds are enforced and profiling confirms the memory budget.

## 18. Decision and Operations Checklist

### Choosing Wire Representation
- [ ] Measured real binary sizes and p95/p99 distributions.
- [ ] Confirmed partner/client support for Base64 vs. MTOM.
- [ ] Calculated Base64 expansion and XML/parser overhead.
- [ ] Evaluated MTOM/XOP, MIME boundaries, `Content-ID`, and SOAP version.
- [ ] Tested actual threshold/behavior across all SOAP stacks.
- [ ] Avoided treating temp files as a wire format.

### Heap and Streaming
- [ ] Checked actual JAXB `byte[]`/`DataHandler`/`DataSource` mappings.
- [ ] Profiled marshaller, message factory, and transport buffers.
- [ ] Verified end-to-end streaming or spooling behavior.
- [ ] Eliminated unnecessary full-attachment copies into Strings/`byte[]`.
- [ ] Enforced in-flight upload, concurrency, and bounded queue limits.
- [ ] Established a memory budget under peak load.

### Temp File Lifecycle
- [ ] Controlled directory with restricted permissions.
- [ ] Random filenames; never trust caller paths.
- [ ] Per-file and total byte limits enforced while streaming.
- [ ] Disk, file count, and retention quotas configured.
- [ ] Streams closed according to ownership.
- [ ] Partial/orphan files cleaned up after errors/crashes.
- [ ] Async workers retain file ownership until terminal state.
- [ ] Durable storage promotion includes reconciliation.

### Security and Data Integrity
- [ ] TLS/WS-Security enforced per policy.
- [ ] Attachment signature/encryption coverage verified.
- [ ] Content type verified by inspecting file content.
- [ ] Checksums computed and verified.
- [ ] Malware scanning/quarantine applied per risk.
- [ ] Encryption at rest and access controls enforced.
- [ ] Logs/metrics contain no file content, PII, or secrets.

### Failure/Retry and Observability
- [ ] Tested disconnects, timeouts, disk full, and checksum mismatches.
- [ ] Idempotency prevents duplicates after lost responses.
- [ ] State machine/reconciliation bridges storage and database.
- [ ] Monitored temp bytes, free space, age, and cleanup failures.
- [ ] Monitored heap, GC, throughput, latency, and concurrency.
- [ ] Maintained performance and interoperability regression tests.

**Key Takeaway:** Base64 is simple and broadly compatible for small binaries, but enlarges XML by roughly one-third and usually forces full data materialization. MTOM/XOP moves binaries into MIME attachments, cutting XML expansion, yet only pays off when the whole stack supports it and buffering is controlled. Temporary files offload peak memory to disk and enable scanning/retries, in exchange for quotas, encryption, lifecycle management, cleanup, and reconciliation. The best choice is often hybrid: Base64 for small payloads, MTOM for large binaries where partners support it, and controlled staging/storage for workflows needing durable files—all measured under real concurrency while preserving contract and security semantics.
