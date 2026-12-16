# Verifying Emulator Behavior Against Target Storage Services

## Learning Objectives

An integration test saves a file to MinIO or LocalStack, reads it back successfully, and concludes "storage works fine." When deployed to the cloud, a `HeadObject` request suddenly returns `403` instead of `404`; presigned URLs only work when path-style access is enabled; an object's metadata differs after a multipart upload; or a delete request returns success while the old object version remains because the bucket has versioning enabled. **Tests against an emulator can be completely green while the real system is still wrong.**

This lesson belongs to the **Files and Storage** chapter of the **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST** module. The module's goal is learning integration testing to verify real interactions across APIs, services, databases, messaging, and external dependencies using JUnit 5, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation for a stable CI test suite.

In this lesson, an **emulator** is a local/test-environment system that provides a subset of the target storage service's protocol. For example, LocalStack emulates a set of AWS APIs; MinIO is an independent S3-compatible object storage implementation, **not a source-code clone or full reproduction of all Amazon S3 semantics**. A **target service** is the backend that the real product calls, such as Amazon S3, another vendor's S3-compatible service, Azure Blob Storage, or Google Cloud Storage. These APIs are not identical.

After this lesson, you will be able to:

- Distinguish emulator success, storage adapter success, and target compatibility evidence.
- Build a **contract matrix**: upload/download/delete, keys, checksums, ETag, metadata, list/pagination, versioning, permissions, errors, signed URLs, and failure recovery.
- Design a **contract suite runnable against both emulator and target** using the same test vectors with different endpoints, credentials, buckets, and namespaces.
- Use JUnit 5, Spring TestContext, AWS SDK for Java v2, MinIO/LocalStack Testcontainers, and PostgreSQL Testcontainers to observe real data.
- Classify discrepancies caused by environment, SDK configuration, missing emulator features, or wrong application assumptions.
- Test timeouts, partial uploads, cleanup, and transaction boundaries between the metadata database and object storage.
- Plan **fast local CI** alongside **real-provider sandbox verification** without touching production data or credentials.

## 1. Why Passing on an Emulator Is Not the Final Verdict

An emulator brings developers closer to production than mocks do. It supports verifying that the application builds requests for the right endpoint, uses the real SDK, serializes requests, uploads bytes, and receives responses. However, it still has limitations:

- API support varies by emulator version and enabled features.
- Error codes, timing, headers, IAM/policies, ACLs, and encryption may differ.
- Features like versioning, multipart lifecycle, retention, or signed URLs may only be partially emulated.
- Cloud service characteristics such as durability, replication, region redirects, networking, or throttling **cannot be inferred** from a local container.
- Some emulators are more permissive by default than production regarding permissions, content headers, or checksum validation.
- Some real S3-compatible targets implement proprietary extensions or specific restrictions.

**Key takeaway:** *An emulator is a useful test partner, not the source of truth for every target behavior.* The source of truth is **the published contract verified against the actual target service at its real version and configuration**.

### Distinguishing Four Kinds of Evidence

| Evidence | Proved | Not Yet Proved |
| --- | --- | --- |
| Unit test mocking `S3Client` | Service invokes adapter with expected arguments | HTTP, authentication, serialization, object persistence |
| Integration test with emulator container | SDK/adapter and a local backend exchange real data | Full IAM compatibility, versioning, service limits |
| Contract test on target sandbox | Real target behavior **for the tested account/bucket/policy** | Every region, production load, every rare error |
| Controlled production monitoring/chaos | Certain behaviors under live conditions | Cannot replace regression tests and contracts |

Avoid both extremes: do not treat an emulator as real production, and do not discard emulators just because they cannot simulate everything. Emulators fit the majority of fast regression tests; a target sandbox verifies high-risk differences.

## 2. File Flow Through an Adapter and Where Differences Arise

Context: a Documents API stores file metadata in PostgreSQL and blob contents via `BlobStorageAdapter` in S3-compatible storage.

~~~mermaid
flowchart LR
    C["HTTP Client"] --> API["Spring MVC /api/files"]
    API --> S["FileApplicationService"]
    S --> DB["PostgreSQL metadata"]
    S --> A["BlobStorageAdapter"]
    A --> SDK["AWS SDK v2 / HTTP"]
    SDK --> E["Emulator: MinIO/LocalStack"]
    SDK -. "Target verification" .-> T["Target: S3 or S3-compatible"]
    S --> J["Cleanup/outbox/reconciliation"]
~~~

Across the same business API, observe:

1. The controller authenticates the user, checks owner/tenant, and enforces multipart/body size limits.
2. The service creates a logical file ID, an opaque storage key, and checksum/version metadata.
3. The adapter sends the right `PutObject` or multipart upload request and reads the response/ack.
4. The metadata DB transitions to `ACTIVE` only when the object is stored per contract.
5. `GetObject` returns exact bytes and range/metadata/headers when supported.
6. `DeleteObject` is interpreted correctly, including on versioned buckets.
7. On storage timeout or permission denied, the service does not falsely record successful metadata.
8. When DB commit fails after a blob put, the application has a cleanup/reconciliation path.

An integration test that only creates a DB row and mocks the adapter **does not test storage**. A test that only calls the SDK directly **does not test the business workflow**. Both test groups complement each other.

## 3. Identifying the Target and Required Preconditions Before Testing

The label "S3-compatible" is not enough to know semantics. Create a controlled *target profile*:

| Attribute | Example Entry for the Test Profile |
| --- | --- |
| Provider/API | Amazon S3 or named S3-compatible product |
| Endpoint/region | Approved test endpoint, specific region |
| Credentials | **Test-only** account/role/service principal; never production keys |
| Bucket/container | Dedicated bucket per run or prefix with lifecycle cleanup |
| ACL/IAM | Put/get/list/delete policies, versioning, SSE, presigning |
| Versioning | Disabled/Enabled/Suspended and retention |
| Encryption | SSE-S3, SSE-KMS, SSE-C, service-managed, or provider-specific |
| Object lock | Disabled/Enabled, legal hold/retention if applicable |
| Request/size limits | Part count, minimum part size, max object/key, metadata quota |
| Consistency | Read-after-write, list, overwrite/delete per the target's own docs |
| HTTP transport | TLS, path-style/virtual-hosted-style, proxy, DNS, redirects |
| Retry/throttling | 429/503, rate limits, SDK retry strategy |
| SDK version | AWS SDK for Java v2 version pinned in the build |

These values must come from team-chosen configuration, not guesswork based on brand names. Never treat a test running with admin credentials as proof that user/application roles have the right permissions.

### Contracts Must Be Written in Observable Terms

For instance, instead of saying "S3 is like a filesystem," state:

- A `PutObject` returning success must create an object with the contracted key, logical bytes, and checksum.
- `GetObject` with an existing key and valid permissions returns all required bytes and metadata.
- When a user lacks permission, the adapter must not blindly translate `403` into "file not found" without evidence.
- Deletion must make the logical resource inaccessible; purging all physical versions requires an explicit policy.
- Operations should be idempotent using **service-generated business keys**, not filenames.

## 4. Behavior Matrix to Cross-Check

| Group | Mandatory Cases | Where Emulators Easily Differ from Target |
| --- | --- | --- |
| Create | Small put, 0-byte put, overwrite, metadata | Checksum/ETag, MIME metadata |
| Read | Full GET, HEAD, binary integrity | 403/404 errors, ranges, stream timeouts |
| List | Prefix, delimiter, pagination, continuation token | Ordering, page limits, and list permissions |
| Update | Put new key, pointer swap, optimistic version | Object visibility and replace semantics |
| Delete | Delete missing/existing, repeated delete | Versioned delete markers, retention |
| Multipart | Initiate, upload parts, complete, abort | Part-size limits, ETag, orphan parts |
| Concurrency | Two writers, read-during-delete | Race timing, conditional requests |
| Identity | Key charset, UTF-8, percent-encoding, slashes | Path/host encoding and signing |
| Permissions | Put-only, Get-only, List-only, denied key | IAM/ACL/policy fidelity |
| Signed URL | GET/PUT, method, expiry, headers | Signing host, clock skew, redirects |
| Encryption | SSE headers and KMS | Emulator lacks real KMS/policies |
| Resilience | Timeouts, 429/503, interrupted streams | Cloud network/region behavior |
| Quota/billing | Large objects, throughput, request charges | Local containers do not simulate cloud limits/billing |
| Observability | Request ID, retry attempts, traces | Different headers and logging |

You do not need to run every case above on every PR. **Group by risk and simulability**, keeping a minimal shared contract and a set of target-only tests for capabilities the emulator cannot faithfully reproduce.

## 5. Types of Divergences to Recognize

### 5.1. Data Semantics Differences

- ETag can vary by upload method, encryption, and provider; it is not always MD5.
- Content-Type/user metadata may be stored or normalized differently.
- A zero-byte object may be valid to the object store even if your business policy forbids it.
- Range requests, checksum headers, prefix delimiters, and multipart completion follow specific rules.

### 5.2. Authentication/Authorization Differences

- A local emulator using a root access key or simulated IAM may allow every request.
- The target uses real roles/service principals with bucket/resource policies.
- `HEAD`/`GET` on a missing key may return 403 when the principal lacks `ListBucket`; 404 is not invariant across all credentials.
- Presigned URLs depend on signature, host, region, expiry, method, and signed headers.

### 5.3. Deployment/Operational Differences

- Docker network endpoints differ from public URLs with verified hostnames/certificates.
- A local server has low latency and lacks real multi-region replication or partitions.
- Throttling, retries, and error responses differ from the target.
- Versioning, retention, replication, and encryption may be incompletely emulated.

### 5.4. SDK Configuration Differences

- The emulator may only work with `pathStyleAccessEnabled(true)` while the target supports virtual-hosted-style.
- Disabling TLS certificate validation to make a test pass and accidentally shipping it to production.
- Wrong region/endpoint overrides causing signature mismatches.
- The SDK retryer "fixing" transient issues so tests fail to observe actual attempt counts.
- Clients automatically following redirects or handling exceptions differently across HTTP transports.

**Record divergences at the right layer**: adapter behavior, emulator implementation, IAM/account config, or application contract. Never loosen shared assertions just to turn a build green.

## 6. Which Emulator Fits Which Kind of Test?

| Option | Appropriate Purpose | Limitations to State |
| --- | --- | --- |
| In-memory fake `BlobStorage` | Unit-testing workflow/validation without network | Does not test SDK, HTTP, or provider errors |
| Local filesystem adapter + `@TempDir` | Streams, checksums, path traversal, atomic move | Does not test S3 signing, IAM, or multipart APIs |
| MinIO container | S3-compatible object operations over real HTTP, local data lifecycle | Not full Amazon S3/IAM/KMS/region behavior |
| LocalStack container | Emulated subset of AWS APIs, multi-service integration tests | Feature parity varies by version/edition/config; does not prove production IAM |
| Target provider sandbox | Real provider behavior in a test account/project | Cost, network/credentials, cleanup, and quotas |
| Approved synthetic monitor | Scheduled drift detection on target | Does not replace contract suite; must limit side effects |

**Note:** MinIO is an S3-compatible object storage server, not simply an AWS "mock." It has its own behavior that should be treated as a real backend if production **actually runs MinIO**. In that case, MinIO tests may be closer to the target than LocalStack, though deployment config, versioning, permissions, and TLS of production MinIO still require verification.

## 7. Designing a Contract Suite That Runs Against Two Backends

Avoid copying two test suites and tweaking assertions independently. Use a shared set of **common test vectors** and a factory that builds the adapter/backend per profile.

~~~mermaid
flowchart TD
    V["Shared Storage Contract Tests"] --> A["StorageClient / Adapter Factory"]
    A --> E["Emulator profile: Testcontainers endpoint"]
    A --> T["Target profile: sandbox endpoint"]
    V --> X["Common assertions: bytes, size, key, errors"]
    V --> P["Explicitly documented provider-specific assertions"]
    E --> R["Report: emulator result"]
    T --> R2["Report: target result"]
    R --> D["Diff + risk classification"]
    R2 --> D
~~~

Conditions required for valid comparison:

- Same *logical* request: key/value/headers, not necessarily identical host/bucket names.
- Same SDK version and adapter code (do not alter behavior via an "emulator mode" if your goal is verifying portability).
- Same fixture data and cross-checked bucket configuration.
- All side effects use per-test-run namespaces and are cleaned up.
- Shared assertions must express **product invariants**, not incidental implementation details.
- When differences are legitimate provider variations (e.g., HTTP statuses/headers), normalize into explicitly documented domain results/errors instead of deleting tests.

### Action-Oriented Contract Example

~~~text
Contract: putObject_ThenReadBack_ReturnsIdenticalBytes
Given: dedicated bucket, generated key, binary fixture
When : upload -> HEAD -> GET
Then : GET bytes == input
       declared/observed size == input length
       app-computed SHA-256 == SHA-256(GET bytes)
       bucket/key match fixture
Cleanup: delete created object(s)
Profiles: emulator + target sandbox
~~~

Test cases can run at two layers:

1. **SDK contract test:** calls the S3 client directly to prove backend semantics.
2. **Application integration test:** calls Spring MVC/service through the adapter + PostgreSQL to prove metadata/transactions/security.

If the SDK test passes while the application test fails, the cause likely lies in domain mappers, request validation, transactions, or cleanup orchestration rather than the provider.

## 8. Separating the Portable Contract from Target-Only Features

A shared `BlobStorage` interface should describe behaviors every supported provider can satisfy:

~~~java
import java.io.IOException;
import java.io.InputStream;

public interface BlobStorage {

    StoredBlob put(
        String storageKey, InputStream data,
        long knownSize, String contentType
    ) throws IOException;

    BlobRead open(String storageKey) throws IOException;

    BlobHead head(String storageKey) throws IOException;

    void delete(String storageKey) throws IOException;
}

public record StoredBlob(
    String storageKey,
    long sizeBytes,
    String sha256
) {}

public record BlobHead(
    String storageKey,
    long sizeBytes,
    String contentType,
    String etag
) {}

public record BlobRead(
    InputStream body,
    long sizeBytes,
    String contentType
) implements AutoCloseable {

    @Override
    public void close() throws IOException {
        body.close();
    }
}
~~~

In this version, **the service generates the `storageKey`** so tests can reuse the same logical key across both backends. The adapter must validate keys, enforce byte/size limits, and refuse overwrites if the product contract forbids them. Another design may let the adapter generate keys; what matters is that keys **never come from untrusted filenames** and semantics are documented.

For APIs like S3 versioning, legal holds, retention policies, or presigned URLs, create **provider-specific capability interfaces** rather than adding methods that cannot be implemented faithfully on every backend:

~~~java
interface VersionedObjectOperations {
    String putVersion(String key, byte[] bytes);
    void deleteSpecificVersion(String key, String versionId);
}

interface PresignedUploadOperations {
    java.net.URI presignPut(
        String key, java.time.Duration validity);
}
~~~

**Do not** treat a missing method on the base adapter as proof that a provider lacks support; it may be an intentional domain contract choice. The shared contract suite must verify the guarantees the real application relies on.

### Normalizing Errors at the Adapter Boundary

~~~java
sealed interface StorageFailure
    permits StorageNotFound, StorageForbidden,
            StorageUnavailable, StorageConflict {}

record StorageNotFound(String key) implements StorageFailure {}
record StorageForbidden(String operation) implements StorageFailure {}
record StorageUnavailable(boolean retryable) implements StorageFailure {}
record StorageConflict(String reason) implements StorageFailure {}
~~~

These types describe domain error classification, not a complete exception hierarchy. A real adapter needs to map HTTP statuses/SDK exceptions with **permission and operation context**, rather than collapsing `403`/`404` into one case when they differ for security.

## 9. Selecting Test Bytes to Catch Real Serialization Bugs

Use an intentional set of fixtures:

| Fixture | Purpose | Assertion |
| --- | --- | --- |
| `byte[]{0,1,2,(byte)255}` | Ensure bytes are not passed through String/UTF-8 | Exact byte equality |
| Tiny file (1 byte) | SDK boundary | Exact content length |
| 0-byte file | Separate storage contract from business policy | SDK may accept; domain may forbid |
| 1–5 MiB binary | Streaming/payload | SHA-256 + size |
| Above multipart threshold | Multipart logic | Complete, abort, byte integrity |
| Vietnamese filename | Header/metadata encoding | Does not corrupt storage key; safe download name |
| Key with slash/space/Unicode | URL encoding/signing | Proper behavior per provider and key policy |
| Spoofed Content-Type | Do not trust client MIME | Domain validation detects mismatch |
| Metadata near provider limits | Header count/size | Rejection or success per contract |
| Keys sharing prefix | List/pagination | No omitted or duplicate keys |

**Never include production data or customer documents in fixtures.** Generate deterministic binary files via a seeded PRNG or non-sensitive static test bytes, and never hardcode real credentials.

### Independent Checksum Instead of Assuming ETag Is a Digest

~~~java
import java.security.MessageDigest;
import java.util.HexFormat;

static String sha256Hex(byte[] content) throws Exception {
    return HexFormat.of().formatHex(
        MessageDigest.getInstance("SHA-256").digest(content));
}
~~~

An application-computed digest verifies **logical bytes**. S3 ETag must not be treated by default as the file's SHA-256 or MD5, especially with multipart uploads or encryption; if server-side checksums are needed, use the provider's dedicated checksum API and test it specifically.

## 10. CRUD: What Should Each Operation Observe?

### Create/Put

- SDK/adapter returns success, and the object exists at the expected key.
- `HEAD` and `GET` read back the exact size, content type, and bytes.
- Client-supplied metadata is neither lost nor altered.
- For an existing key, overwrite/conditional put policy is enforced properly.
- When an upload fails mid-stream, no complete object is referenced by ACTIVE metadata.
- If multipart was initiated but not completed, an abort/lifecycle cleanup path exists.

### Read/Get/Head

- GET body matches exact bytes; streams are closed on all branches.
- HEAD returns size/content type/metadata matching the contract.
- Range/conditional GETs are required only when the API explicitly declares support.
- A missing key with an authorized principal may return `404`; with a principal lacking `ListBucket`, some S3 APIs may return `403`, so test with accurate permission profiles.
- Objects not yet ready or logically deleted must not be served publicly even if the blob still exists.

### List

- Prefix, delimiter, `maxKeys`, and continuation tokens are all verified.
- Listings are not guaranteed to be lexicographically sorted across all bucket configurations/providers; do not assert ordering beyond what the target guarantees.
- Never mix objects from two namespaces/tests; a client may lack list permissions even when authorized to GET a specific key.
- Across multiple pages, exhaust continuation tokens; an empty page does not always mean no objects remain if a next token is present.

### Delete

- The key disappears from the logical view per provider and account configuration.
- Repeated delete is safe/idempotent if chosen by the domain contract.
- Versioning may create delete markers; do not infer physical byte erasure from a `204` response.
- Cleanup/metadata jobs in PostgreSQL maintain corresponding pending/done/retry states.

## 11. Understanding Consistency and When to Observe

With modern Amazon S3, PUT/overwrite/DELETE and LIST operations provide strong read-after-write consistency within the documented API scope. However, this **does not mean** every S3-compatible provider, cache/CDN layer, cross-region replication, event notification, or downstream business component offers the same guarantees. Before writing retries or polling, identify the real target and the exact layer under test.

~~~mermaid
sequenceDiagram
    participant C as Test
    participant S as Object store
    participant D as Metadata DB
    C->>S: PUT key=abc
    S-->>C: Success
    C->>S: HEAD/GET abc
    S-->>C: Bytes + metadata
    C->>D: COMMIT row storage_key=abc
    D-->>C: Done
    Note over C,D: DB and object store are still two separate commits
~~~

Observations are not equivalent:

| Observation | Meaning |
| --- | --- |
| `PUT` ack | Object write acknowledged by backend per contract |
| `GET` returns new data | Read visibility exists for current client/query |
| `LIST` shows key | Index/list visibility |
| Metadata DB commit | Business resource pointing to key is persisted |
| `ObjectCreated` event reaches consumer | Event notification delivered; may be async or duplicated |
| Replica/backup has bytes | Depends on replication/backup; cannot be inferred from PUT ack |

If a product requires a "read-after-write within N seconds" policy, bounded polling may be used in tests; **do not mask a violation of a true strong-consistency contract with long sleeps**. For eventually consistent layers like CDNs or replicas, tests must specify the consistency window and data source.

## 12. Versioning, Delete Markers, and "Successful Deletion"

When versioning is enabled, a key can point to multiple object versions. In an S3-style versioned bucket, deleting a key **without specifying `versionId`** typically creates a delete marker making the current version inaccessible as before; older object versions may still exist under their version IDs and remain recoverable depending on retention policies.

~~~mermaid
flowchart TD
    K["Key docs/report.pdf"] --> V1["Version v1: bytes A"]
    K --> V2["Version v2: bytes B"]
    K --> M["Delete marker (current)"]
    M --> GET["GET key without versionId → not found per contract"]
    V1 --> R1["GET versionId=v1 when permitted"]
    V2 --> R2["GET versionId=v2 when permitted"]
~~~

**Do not** rely on an unversioned emulator to conclude sensitive data has been purged. Things to test on the target:

- Create v1, v2; verify version IDs if exposed by the API.
- Delete without specifying a version → verify current GET/HEAD semantics and delete marker behavior.
- Delete a specific version → verify only that version is deleted and requires appropriate permissions.
- Retention/object lock/legal hold → deletes may fail or be prevented from purging.
- Correctness of cleanup jobs when metadata tracks `storageKey` without storing `versionId`.
- Backup/replication obligations cannot be inferred from a single SDK delete response.

### Physical Erasure vs. Logical Hiding

An application's `DELETE /api/files/{id}` endpoint may return `202 Accepted` after moving metadata to `DELETING` and recording a cleanup job. Clients can no longer read the file, while the object store may still retain bytes in versions or snapshots. Tests must separate **logical access revocation** from **physical deletion** and retention policies.

## 13. Authorization: 403/404 Errors Differ Across Backends

A major part of distinguishing an emulator from the target is using **accurate application identities and policies**.

| Identity/Config | Operation | What to Verify |
| --- | --- | --- |
| Test admin/root key | PUT/GET/DELETE | Backend smoke test; **does not** prove least privilege |
| Application writer | PUT into allowed prefix | Succeeds; cannot read/delete outside scope |
| Application reader | GET/HEAD into allowed prefix | Succeeds; PUT is denied |
| Identity with GetObject only, no ListBucket | GET a missing key | May return `403` instead of `404` per S3 semantics |
| Identity from another tenant/prefix | GET another tenant's object | Denied; no leaked bytes or metadata |
| Application delete role | Delete in valid prefix | Succeeds per versioning policy |
| Role lacking KMS decrypt | GET SSE-KMS object | Denied even if S3 GetObject appears permitted |
| Presigned anonymous client | GET/PUT signed URL | Succeeds within signed scope/expiry/headers |

An emulator may not faithfully simulate all IAM features, bucket policy conditions, KMS grants, resource-based policies, or temporary credentials. Treat **negative permission tests on a target sandbox** as critical evidence using restricted test-only roles.

### Do Not Leak Existence Through the Adapter

If business policy forbids revealing another tenant's files, the controller must validate scoped metadata **before** calling storage. A `403`/`404` response from the cloud provider does not replace application-level resource authorization. Never let users pass raw object keys to bypass metadata lookups.

## 14. Multipart Upload, Abort, and Incomplete States

When a file exceeds the threshold, the SDK may perform a multipart upload:

~~~mermaid
flowchart LR
    A["CreateMultipartUpload"] --> P1["UploadPart #1"]
    P1 --> P2["UploadPart #2 ..."]
    P2 --> C{"CompleteMultipartUpload?"}
    C -->|Success| O["Complete object"]
    C -->|Error/cancel| X["AbortMultipartUpload"]
    X --> Y["Cleanup orphan parts"]
~~~

**Cases that must be tested:**

- Files below threshold: normal upload; GET returns exact bytes.
- Files above threshold: parts assemble in the right order with valid checksums.
- Failed part: upload is not considered complete; abort/uncommitted parts are cleaned up.
- Complete request errors/times out: outcome may be unknown; check HEAD/status per provider before retrying or cleaning up.
- Client disconnects mid-upload: do not leave orphaned multipart sessions indefinitely.
- Part numbers, ETags, and minimum part sizes: enforce **real target rules**, do not infer from the emulator.
- Retrying a part may overwrite the part with the same part number; verify proper response/error handling.
- Abort does not always immediately release parts being uploaded concurrently; proper cleanup/lifecycle rules are needed.

S3 multipart ETags are typically not content MD5s; avoid substituting them for application digests. If the SDK triggers multipart automatically, tests must identify the **threshold and client implementation**; small test files might never hit the multipart path.

### Contract Test for Mid-Upload Failures

~~~text
Given: fresh test bucket + unique key + large deterministic bytes
When : multipart upload, inject failure on part 2
Then : adapter returns clear retryable/permanent classification
       no ACTIVE DB metadata points to incomplete object
       in-progress multipart session is aborted or has cleanup plan
       if remote outcome is unknown, do not delete existing key from another session
After: retry per policy -> GET exact bytes/digest
~~~

Do not rely on a fake that does not actually execute `CreateMultipartUpload`/`AbortMultipartUpload` and claim the multipart path is tested. If an emulator accepts the API calls while ignoring parts, mark that case as **target-only verification**.

## 15. Presigned URLs: Signatures, Hostnames, and Expiry

When an application lets browsers upload/download directly, the API may issue a **presigned URL**. Signed URLs typically bind method, bucket, key, host, query parameters, signed headers, and validity duration. A URL working against a `localhost` emulator may fail on the target due to TLS, region, virtual-hosted-style addressing, DNS, or CORS.

~~~mermaid
sequenceDiagram
    participant U as Browser
    participant A as Documents API
    participant S as Presigner
    participant O as Object store
    U->>A: Request upload session
    A->>A: Check tenant/quota + generate opaque key
    A->>S: Presign PUT key, expiry, headers
    S-->>A: URL and required headers
    A-->>U: Signed URL
    U->>O: PUT bytes + signed headers
    O-->>U: HTTP result
    U->>A: Complete(uploadId)
    A->>O: HEAD/GET size, checksum, key
    A-->>U: ACTIVE or reject/quarantine
~~~

| Test | Expectation |
| --- | --- |
| Send exact URL and signed headers | Object lands at the exact signed key |
| Alter signed HTTP method, key, or query | Signature is rejected |
| Missing or wrong signed Content-Type | Rejected if that header was signed |
| Host/region mismatch | Does not silently write to another key |
| Expired URL | Target rejects per clock/policy |
| Wrong browser CORS preflight origin | Denied per bucket CORS |
| Complete when object does not exist | No ACTIVE metadata created |
| Complete with wrong size/checksum | File not accepted as valid |
| Complete from another tenant | Cannot escalate privileges even by guessing uploadId |

A test asserting only that `presignPutObject()` returns a non-null URI **does not prove** upload/download works. Use an independent HTTP client to call the URL against both the emulator and target sandbox, and verify browser CORS when relevant. Never log full presigned URLs because their signatures act as temporary credentials.

## 16. SDK Errors and Retry Semantics Must Be Tested Properly

AWS SDK v2 generally raises `S3Exception` on HTTP errors from the backend and `SdkClientException` on transport/TLS/DNS/timeout errors. A simple classification:

~~~java
import software.amazon.awssdk.core.exception.SdkClientException;
import software.amazon.awssdk.services.s3.model.S3Exception;

enum StorageErrorKind {
    NOT_FOUND, FORBIDDEN, RETRYABLE, OUTCOME_UNKNOWN,
    BAD_REQUEST
}

static StorageErrorKind classify(RuntimeException error) {
    if (error instanceof S3Exception remote) {
        int code = remote.statusCode();
        if (code == 403) return StorageErrorKind.FORBIDDEN;
        if (code == 404) return StorageErrorKind.NOT_FOUND;
        if (code == 429 || code == 500 || code == 502
                || code == 503 || code == 504) {
            return StorageErrorKind.RETRYABLE;
        }
        return StorageErrorKind.BAD_REQUEST;
    }
    if (error instanceof SdkClientException) {
        // Timeout after PutObject can occur when the remote
        // wrote the object but the response was lost.
        return StorageErrorKind.OUTCOME_UNKNOWN;
    }
    return StorageErrorKind.OUTCOME_UNKNOWN;
}
~~~

This is **preliminary classification pseudocode**, not covering all HTTP methods, provider-specific `SlowDown` codes, IAM policies, or request body semantics. Do not parse raw exception messages to distinguish permissions, missing keys, and timeouts.

### Essential Tests

- `403` must not be converted to `NOT_FOUND` without considering principal and operation.
- `HEAD` on a missing key when the caller lacks `ListBucket` may return `403` on S3, not necessarily `404`.
- `PutObject` timeout has an **outcome unknown**: you may HEAD/GET/verify checksum on a stable key rather than blindly creating a new blob.
- `DeleteObject` timeout may also have completed deletion; the adapter should expose an idempotent delete contract.
- The SDK may retry before the business layer sees an error; tests should measure **attempts per layer** rather than inferring from a single exception.
- Retrying 503s must be bounded with a deadline; avoid retry storms across SDK + service + cleanup worker.

## 17. Configuring AWS SDK v2 for an Emulator

A test client using the S3-compatible API over real HTTP:

~~~java
import java.net.URI;
import software.amazon.awssdk.auth.credentials.AwsBasicCredentials;
import software.amazon.awssdk.auth.credentials.StaticCredentialsProvider;
import software.amazon.awssdk.regions.Region;
import software.amazon.awssdk.services.s3.S3Client;
import software.amazon.awssdk.services.s3.S3Configuration;

static S3Client emulatorClient(
        URI endpoint, String key, String secret) {
    return S3Client.builder()
        .endpointOverride(endpoint)
        .region(Region.of("us-east-1"))
        .credentialsProvider(
            StaticCredentialsProvider.create(
                AwsBasicCredentials.create(key, secret)))
        .serviceConfiguration(
            S3Configuration.builder()
                .pathStyleAccessEnabled(true)
                .build())
        .build();
}
~~~

**Use static test credentials only on the emulator.** The target sandbox requires approved identities/roles/temporary credentials; never hardcode production keys or disable TLS verification.

Real PUT/HEAD/GET/DELETE:

~~~java
import java.util.UUID;
import software.amazon.awssdk.core.sync.RequestBody;
import software.amazon.awssdk.services.s3.model.*;

String bucket = "it-files";
String key = "contract/" + UUID.randomUUID() + ".bin";
byte[] original = {0, 1, 2, (byte)255};

s3.putObject(
    PutObjectRequest.builder()
        .bucket(bucket).key(key)
        .contentType("application/octet-stream")
        .build(),
    RequestBody.fromBytes(original));

var head = s3.headObject(
    HeadObjectRequest.builder()
        .bucket(bucket).key(key).build());

byte[] downloaded = s3.getObjectAsBytes(
    GetObjectRequest.builder()
        .bucket(bucket).key(key).build())
    .asByteArray();

assertThat(head.contentLength()).isEqualTo(original.length);
assertThat(downloaded).isEqualTo(original);

s3.deleteObject(
    DeleteObjectRequest.builder()
        .bucket(bucket).key(key).build());
~~~

This test snippet assumes `S3Client s3`, an existing bucket, and AssertJ. Large files require `Path`/streaming/transfer-manager APIs rather than `RequestBody.fromBytes` on multi-GiB arrays. This tests only the SDK/storage boundary, not the HTTP API or PostgreSQL metadata.

## 18. MinIO + PostgreSQL Testcontainers and Spring TestContext

Spring Boot 3.1+, JUnit 5, PostgreSQL Testcontainers, and MinIO container example:

~~~java
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.containers.wait.strategy.Wait;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@SpringBootTest
@Testcontainers
class StorageEmulatorIntegrationIT {
    private static final String USER = "it-access";
    private static final String PASS = "it-secret-test-only";

    @Container
    static final GenericContainer<?> minio =
        new GenericContainer<>(
            "minio/minio:RELEASE.2025-02-07T23-21-09Z")
            .withEnv("MINIO_ROOT_USER", USER)
            .withEnv("MINIO_ROOT_PASSWORD", PASS)
            .withCommand("server", "/data", "--address", ":9000")
            .withExposedPorts(9000)
            .waitingFor(
                Wait.forHttp("/minio/health/ready")
                    .forPort(9000));

    @Container
    @ServiceConnection
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void storageProperties(
            DynamicPropertyRegistry registry) {
        registry.add("app.storage.endpoint", () ->
            "http://" + minio.getHost()
            + ":" + minio.getMappedPort(9000));
        registry.add("app.storage.access-key", () -> USER);
        registry.add("app.storage.secret-key", () -> PASS);
        registry.add("app.storage.region", () -> "us-east-1");
        registry.add("app.storage.path-style", () -> "true");
        registry.add("app.storage.bucket", () -> "it-files");
    }

    // Autowire real S3Client/BlobStorage/JdbcTemplate/MockMvc.
    // Create test bucket before each suite.
}
~~~

**Project-specific adjustments required:** Spring Boot must provide `S3Client`/adapter beans reading `app.storage.*`, run PostgreSQL migrations, and create the bucket before tests run. Testcontainers does not auto-provision an S3 client or bucket when a MinIO `GenericContainer` starts. The image/tag is an example that projects must pin and verify in their registry; authoring this guide **did not execute Docker or a build**. Root keys in the container only prove basic APIs, not Amazon S3 IAM.

You can create the bucket in a non-static `@BeforeAll` with `@TestInstance(PER_CLASS)` after the S3 client is injected, or in an explicitly ordered setup bean. Do not access uninitialized `@Autowired` instance fields from static methods. Watch out for ApplicationContext caching keeping an adapter pointed at a stopped container.

## 19. Shared Contract Tests Running Against Two Backends

Create a JUnit base class sharing test vectors and assertions:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import java.util.*;
import org.junit.jupiter.api.*;
import software.amazon.awssdk.core.sync.RequestBody;
import software.amazon.awssdk.services.s3.S3Client;
import software.amazon.awssdk.services.s3.model.*;

abstract class SharedS3Contract {
    protected abstract S3Client s3();
    protected abstract String bucket();

    private final List<String> cleanupKeys = new ArrayList<>();

    @Test
    void putGetHead_haveSameBytesAndSize() {
        String key = "contract/" + UUID.randomUUID() + ".bin";
        cleanupKeys.add(key);
        byte[] data = {0, 1, 2, (byte)255};

        s3().putObject(
            PutObjectRequest.builder()
                .bucket(bucket()).key(key)
                .contentType("application/octet-stream")
                .build(),
            RequestBody.fromBytes(data));

        var head = s3().headObject(
            HeadObjectRequest.builder()
                .bucket(bucket()).key(key).build());

        byte[] actual = s3().getObjectAsBytes(
            GetObjectRequest.builder()
                .bucket(bucket()).key(key).build())
            .asByteArray();

        assertThat(head.contentLength()).isEqualTo(data.length);
        assertThat(head.contentType())
            .isEqualTo("application/octet-stream");
        assertThat(actual).isEqualTo(data);
    }

    @AfterEach
    void cleanup() {
        for (String key : cleanupKeys) {
            s3().deleteObject(
                DeleteObjectRequest.builder()
                    .bucket(bucket()).key(key).build());
        }
        cleanupKeys.clear();
    }
}
~~~

One subclass provides the emulator S3 client and another provides the target sandbox S3 client for the abstract methods. Clients and buckets are injected per test profile; avoid hidden globals.

**Cleanup assumption:** A suite-shared bucket has versioning/retention disabled and the caller holds `DeleteObject`. With a versioned target, track and delete specific **version IDs/delete markers** rather than calling an unversioned delete and claiming data was purged.

Shared tests should also cover binary SHA-256, metadata headers, list pagination, wrong permissions, missing objects, ETag/versioning, and multipart uploads. Target-only capabilities belong in dedicated tests with explicit evidence.

## 20. Target Sandbox Tests Must Be Opt-In and Safely Guarded

~~~java
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;

@EnabledIfEnvironmentVariable(
    named = "RUN_STORAGE_TARGET_TESTS",
    matches = "true")
class TargetSandboxContractIT extends SharedS3Contract {
    // S3Client uses approved sandbox identity/region.
    // Before PUT/DELETE, verify account ID and bucket allowlist.
}
~~~

A target sandbox runner should:

1. Verify caller identity via the appropriate service (e.g., AWS STS) against a **test account allowlist**.
2. Confirm bucket/prefix/region belong to the sandbox, never production.
3. Use a least-privilege role; never fall back to production credentials when config is missing.
4. Scope keys under `it/<run-id>/<case-id>`, keep them unique, and clean them up.
5. Enforce limits on object count, bytes, duration, and cost.
6. Track `versionId` and multipart upload IDs for proper cleanup.
7. Never run unrestricted load or chaos tests against the live cloud.
8. Never log access keys, `Authorization` headers, or presigned URLs.

**Skipped target tests do not mean compatibility PASS.** Pipelines should surface `SKIPPED_TARGET_NOT_VERIFIED` and apply appropriate release gates for mandatory target cases.

## 21. Differential Report: Comparing Results Structurally

An observation record:

~~~json
{
  "case": "put-head-get",
  "profile": "emulator",
  "observed": {
    "putSucceeded": true,
    "sizeBytes": 4,
    "etagPresent": true,
    "sha256": "<digest-of-test-fixture>"
  }
}
~~~

| Emulator | Target | Interpretation |
| --- | --- | --- |
| PASS | PASS | Invariant verified across both test profiles |
| PASS | FAIL | **Portability risk**; investigate before release |
| FAIL | PASS | Local emulator/config may lack parity |
| FAIL | FAIL | Possible application bug or contract/fixture issue |
| PASS | SKIPPED | **No evidence on target yet** |
| UNSUPPORTED | PASS | Target-only test mandatory if feature is used |

Example:

~~~text
CASE: head-missing-without-list-permission
EMULATOR: 404 NoSuchKey
TARGET: 403 AccessDenied
CLASSIFICATION: Permission-dependent difference
APPLICATION IMPACT: Do not map 403 to missing file
ACTION: Add target-only IAM test + fix adapter mapping
~~~

Never rewrite a shared contract to "accept any 4xx." Separate operation, principal, bucket policy, and the business meaning of the outcome.

## 22. IAM, Versioning, and Encryption Require Target-Only Evidence

An emulator running with root credentials can allow operations that production IAM, KMS, or retention policies reject:

| Principal / Config | Operation | What to Verify on Target |
| --- | --- | --- |
| Writer scoped to prefix A | PUT A/key, PUT B/key | Allowed for A, denied for B |
| Reader scoped to prefix A | GET A/key, DELETE A/key | Allowed for GET, denied for DELETE |
| Reader lacking ListBucket | HEAD missing key | Status matches permission contract |
| Role lacking KMS decrypt | GET SSE-KMS object | Denied for the right reason |
| Cleanup role | Delete valid prefix/version | Cannot delete out-of-scope objects |
| Versioning enabled | DELETE key | Delete marker vs. remaining versions |
| Object lock/retention | Delete locked object | Restricted per policy |
| Presigned anonymous client | GET/PUT signed URL | Only signed method/key/time allowed |

The application must still verify owner/tenant in PostgreSQL metadata **before** calling object storage, because the application's S3 role may have broader prefix access than an individual end user. An authorization test using a mock JWT does not prove target IAM; both permission layers require separate tests.

## 23. Concurrency, Conditional Requests, and Revision Consistency

A backend may support conditional requests like `If-Match`/`If-None-Match` on some operations, yet you cannot assume every S3-compatible provider supports all write conditions identically to a POSIX filesystem. Applications should favor **immutable blob keys** and track the current revision in a metadata row using optimistic locking.

~~~mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant S as File Service
    participant O as Object Store
    participant D as PostgreSQL
    A->>S: Update file If-Match "v3"
    B->>S: Update file If-Match "v3"
    S->>O: PUT opaque newKey-A
    S->>O: PUT opaque newKey-B
    S->>D: CAS revision v3 -> v4, point newKey-A
    D-->>S: COMMIT
    S->>D: CAS revision v3 -> v4, point newKey-B
    D-->>S: Conflict
    S->>O: Cleanup newKey-B (best effort)
    S-->>A: 200, ETag "v4"
    S-->>B: 412 Precondition Failed
~~~

Race matrix:

| Scenario | Correct Outcome | Pitfall to Avoid |
| --- | --- | --- |
| Two updates with same version | One commits, one gets 412/409 | Silent overwrite |
| GET before pointer swap | One intact revision | Mixing bytes from two revisions |
| GET after pointer swap | New revision with matching checksum | New metadata pointing to old blob |
| DELETE after replace | Cleanup job deletes exact old key | Deleting current active key due to race |
| PUT times out after storing object | Reconcile by key/digest | Blindly creating new keys endlessly |
| Duplicate cleanup | Idempotent delete | Accidentally deleting another test's object |
| LIST during concurrent writes | Follows target contract | Assuming snapshot/order guarantees not provided |
| Multipart complete timeout | Inspect remote outcome | Declaring fail/abort when remote completed |

If a download already opened a stream on the old revision, immediate cleanup may break the client read depending on the filesystem/provider. When guarantees require reading an in-flight revision cleanly, add a retention window, lease/ref-count, or versioning policy. Test concurrency with barriers/latches at deterministic points rather than relying on `Thread.sleep` to hope a race reproduces.

## 24. Fault Injection: What to Test on the Emulator vs. Target?

| Fault | Appropriate Tool | Evidence |
| --- | --- | --- |
| Network read timeout | Proxy/fault decorator in CI | Unknown outcome and retry policy |
| Storage returns 503 | Proxy/adapter injection | Bounded retry, no fake ACTIVE metadata |
| Put success, DB commit fail | PostgreSQL Testcontainers + test fault | Orphan cleanup/reconciliation |
| DB commit, blob delete fail | Fault-injected storage | DELETING + retry job |
| Multipart part fail | Proxy if emulator faithfully supports multipart | Abort/cleanup incomplete parts |
| Presigned URL altered signed header | Call signed URL via HTTP client | Signature rejected |
| Misconfigured bucket IAM policy | Real restricted role on target | Denied for exact principal/action |
| Missing KMS decrypt permission | Target sandbox with KMS | Encryption auth behavior |
| Region redirect/TLS | Real staging/target network | Proper adapter config |
| Provider rate limiting | Bounded simulation or approved sandbox | Retry budget and deadline |
| Object version lock/retention | Target versioned bucket | Deletion follows policy |
| Object store notifications | Target if emulator lacks parity | Event routing/deduplication |

You can build a per-key fault decorator:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;

final class OneShotDeleteFault implements BlobStorage {
    private final BlobStorage delegate;
    private final Set<String> failKeys =
        ConcurrentHashMap.newKeySet();

    OneShotDeleteFault(BlobStorage delegate) {
        this.delegate = delegate;
    }

    void failNextDelete(String key) {
        failKeys.add(key);
    }

    public void delete(String key) throws IOException {
        if (failKeys.remove(key)) {
            throw new IOException("Injected storage outage");
        }
        delegate.delete(key);
    }

    public StoredBlob put(
            String key, InputStream in, long length, String type)
            throws IOException {
        return delegate.put(key, in, length, type);
    }

    public BlobRead open(String key) throws IOException {
        return delegate.open(key);
    }

    public BlobHead head(String key) throws IOException {
        return delegate.head(key);
    }
}
~~~

This fault decorator tests **application behavior when the adapter throws an error**; it does not prove the real target throws that exact exception. Tracking state per key prevents interfering with parallel tests compared to a global boolean. Tests must confirm the fault actually fired and then inspect side effects.

### Timeout Retries Must Answer Two Questions

1. Did the request already execute the external side effect?
2. Can database state and cleanup jobs recover without creating orphans or lost files?

If the first question cannot be answered immediately, switch to **reconciliation** using stable keys and HEAD/GET/checksums or appropriate provider APIs; never equate a timeout with "it definitely failed."

## 25. PostgreSQL Metadata + Object Storage: Full Integration

A file CRUD test suite must combine the service/domain with the storage adapter and PostgreSQL. For example:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Documents API
    participant O as MinIO or Target
    participant D as PostgreSQL
    participant W as Cleanup worker
    C->>A: POST /api/files multipart
    A->>O: PUT generated blob key
    O-->>A: Success
    A->>D: INSERT stored_files ACTIVE
    alt DB commit succeeds
        D-->>A: COMMIT
        A-->>C: 201 + fileId + ETag
    else DB commit fails
        D-->>A: ROLLBACK
        A->>W: Best-effort delete/reconcile
        A-->>C: Failure
    end
~~~

An integration suite should assert at **three places**:

- **HTTP:** `201`/`200`/`202`, ID, ETag, headers, binary body, and permissions.
- **PostgreSQL:** `stored_files` has the right owner, tenant, checksum, current storage key, version/status; `blob_cleanup_jobs` holds the exact old key.
- **Object store:** GET bytes match checksum, object appears/disappears at the right time, versioning/retry/lifecycle behave per provider.

### When Metadata and Blobs Diverge

| Failure Window | DB | Object Store | Recovery |
| --- | --- | --- | --- |
| PUT incomplete | Not ACTIVE | Incomplete/staging | Abort/sweep |
| PUT done, DB rollback | No new metadata | Orphan blob | Cleanup/sweeper |
| DB pointer update committed, old key delete failed | New key ACTIVE | Old key remains | Cleanup job retry |
| DELETE moved to DELETING, object delete timed out | DELETING | May remain or be gone | Reconcile/idempotent delete |
| Object delete succeeded, mark job DONE failed | DELETING/job pending | Object gone | Retry delete + finalize |
| ACTIVE metadata but object missing | ACTIVE | Missing | Incident, do not fake 404 to user |
| Two updates at same version | One revision wins | Two new blobs may be created | Clean up loser key |

Never put `@Transactional` on a full integration test and assume rolling back the test thread rolls back S3 objects. JDBC transactions do not roll back external PUT/DELETE calls; Kafka consumers or HTTP server threads may also run in independent transactions.

### Direct Target Tests: Choosing Scope

For CRUD logic and orphan cleanup, a MinIO + PostgreSQL suite provides strong evidence. On the target sandbox, run only the business flows affected by **provider-specific behavior** or release-critical paths: IAM, signed URLs, versioning, encryption, lifecycle, and object-store notifications.

## 26. When Messaging Is Involved: Outbox and Storage Events Still Need Verification

An application may emit `FileUploaded`/`FileDeleted` over Kafka or consume object-store notifications to trigger scanning or indexing.

- Write DB metadata + outbox record inside the **same PostgreSQL transaction**.
- Relay publishes to Kafka after commit; Kafka ACK does not prove the file was scanned or is downloadable.
- Consumers must be idempotent by event ID and version; replay must never delete an ACTIVE key belonging to a newer revision.
- Object-store notifications can be asynchronous, duplicated, or out of global order. Event contracts must be grounded in the real target.
- With antivirus scanning, objects must not become ACTIVE/downloadable before passing safety checks; test `PENDING`/`SCANNING`/`QUARANTINED` states.
- If the emulator does not emit notifications like the target, test consumer contracts with Kafka Testcontainers and run a dedicated target sandbox test to verify notification wiring.

| Case | Evidence |
| --- | --- |
| DB commit fails after PUT | No successful `FileUploaded` emitted |
| Outbox relay crashes after Kafka ACK | Event may duplicate; consumer deduplicates |
| Blob deleted then cleanup event redelivered | Does not delete new current key |
| Target notification arrives late | Consumer handles right version/state |
| Unparseable notification payload | Quarantined/DLT per policy |
| Scan timeout | Unsafe content is not published |

Broker events, SQL commits, and blob PUTs are **three separate resources**. Testing "message published" does not prove the complete file was stored properly.

## 27. Observability and Evidence for Analyzing Discrepancies

A useful differential test result should capture:

- Test case ID, SDK version, adapter commit/revision.
- Emulator version or target provider/region/bucket capability profile.
- Operation (PUT/HEAD/GET/LIST/DELETE), file size, fixture SHA-256.
- HTTP status, SDK error code, request ID/provider trace ID if present.
- Relevant response headers, excluding credentials/signed queries.
- SDK/service retry attempts, duration/deadline, failure-injection point.
- PostgreSQL row/version/cleanup status after the operation.
- Result: `PASS`, `FAIL`, `SKIPPED_TARGET_NOT_CONFIGURED`, `NOT_SUPPORTED_EMULATOR`.
- Expected difference, severity, owner, and action.

Example:

~~~text
CASE: delete-versioned-key
EMULATOR PROFILE: versioning disabled
TARGET PROFILE: versioning enabled
EMULATOR OBSERVED: GET after delete -> missing
TARGET OBSERVED: delete marker; historical versions remain
CLASSIFICATION: Configuration/semantics difference
RISK: Not sufficient for physical erasure requirement
ACTION: Test version-specific delete and lifecycle/retention
OWNER: Storage integration team
~~~

Never log access keys, full presigned URLs, `Authorization` headers, sensitive customer/file names, or raw contents. Harmless fixture SHA-256 values can be logged, whereas production data digests are also subject to security policies since they could allow probing whether known files exist.

## 28. CI Isolation and Target Execution Cadence

~~~mermaid
flowchart TD
    PR["PR changes"] --> U["Unit tests"]
    U --> I["Integration: PostgreSQL + MinIO/LocalStack"]
    I --> C["Shared portable contract + injected faults"]
    C --> P{"PASS?"}
    P -->|No| F["Fail PR"]
    P -->|Yes| Q["Merge candidate"]
    Q --> T["Guarded target sandbox tests"]
    T --> R["Differential report"]
    R --> G{"Required checks PASS?"}
    G -->|No| B["Block release / investigate"]
    G -->|Yes| OK["Release decision"]
~~~

Implementation rules:

1. Pin emulator image/tag/digest and SDK version for repeatable tests.
2. Use container dynamic ports and readiness probes; avoid fixed sleeps.
3. Give each suite/test its own namespace: `it/<run-id>/<case-id>`.
4. Never share a Kafka consumer group between test observers and application listeners.
5. Never use global mutable failure flags under parallel execution.
6. Use Awaitility/bounded polling for async cleanup/notifications with finite deadlines.
7. Track keys, versions, multipart upload IDs, and staging objects for complete cleanup.
8. Clean up exact recorded resources only; never delete-all across a bucket or table.
9. Guard bucket/account allowlists **before** any destructive target operations.
10. Avoid real customer data, credentials, or production buckets.
11. On versioned buckets, cleanup must delete specific versions/delete markers; a single `DeleteObject` may be insufficient.
12. Skipped tests must be reported accurately, never turned into compatibility passes.
13. If costs are high, move target-only capabilities to nightly/release gates while keeping fast emulator CI on PRs.
14. Whenever SDKs, emulators, or target bucket policies change, rerun the differential suite with owner review.

### Test Statuses and Quality Gates

| Situation | Appropriate Reporting |
| --- | --- |
| Emulator pass + target pass | Verified across both profiles |
| Emulator pass + target not yet run | Emulator PASS, target NOT VERIFIED |
| Emulator lacks feature support | NOT_SUPPORTED_EMULATOR; do not fail overall if target test covers it |
| Target credentials missing | CONFIGURATION BLOCKER at release gate if mandatory |
| Target diverges from contract | Compatibility FAIL; requires investigation |
| Infrastructure outage | Separate infra failure; bounded CI retry |

A cloud test returning 503 due to an outage is no reason to relax requirements to "accept any outcome"; separate environment incidents from product regressions.

## 29. Emulator–Target Regression Matrix

| Capability | Emulator CI | Target Sandbox | Evidence |
| --- | --- | --- | --- |
| Binary Put/Get | Mandatory | Mandatory | Exact bytes, digest, size |
| HEAD metadata/type | Mandatory | Mandatory | Contracted fields |
| Zero-byte vs. business rule | Yes | As needed | API validation without leaks |
| Missing GET with list permission | Yes | Yes | Proper NOT_FOUND |
| Missing GET without list permission | If IAM supported | **Mandatory when policy applies** | 403/404 |
| Key encoding (UTF-8, spaces, slashes) | Yes | Yes | Correct signed path/key |
| List prefix 2+ pages | Yes | Yes | Continuation omits nothing |
| Repeated delete | Yes | Yes | Idempotent per contract |
| Versioned delete marker | If parity exists | Mandatory if versioning enabled | Versions/markers |
| Multipart complete/abort | If parity exists | Mandatory when used | Parts, checksum, cleanup |
| Signed URL expiry/headers | Yes | Mandatory when used | Real HTTP client |
| SSE-KMS | Do not infer IAM from emulator | Mandatory when used | KMS permissions |
| Object lock/retention | When supported | Mandatory when used | Deny/retention |
| 503/timeout | Injected fault | Optional approved | Retry/unknown outcome |
| DB commit fail after PUT | PostgreSQL + emulator | Risk-based | Orphan cleanup |
| Two concurrent revisions | PostgreSQL + emulator | Risk-based | `@Version`/CAS |
| DELETE cleanup fail/retry | Yes | Risk-based | DELETING, retry DONE |
| Cross-tenant HTTP access | Spring integration | Separate target IAM as needed | No content leakage |
| Object-store events | If supported | When app uses them | Notification routing/dedup |
| Re-run CI twice | Mandatory | Budget permitting | Fixture isolation |

Target-only rows may not run on every PR, but must never be omitted from the verification plan. Update the matrix whenever target policies change, the SDK alters signing behavior, or the emulator is upgraded.

## 30. Practical Exercise

**Context:** A Documents API uses Spring Boot, PostgreSQL metadata, and an S3-compatible `BlobStorageAdapter`. PR tests run against a MinIO/LocalStack container; production targets a specific object store. Prove compatibility **by evidence**, rather than trusting the "S3-compatible" label.

Tasks:

1. Document the target profile: provider, region, bucket, IAM policies, versioning, encryption/KMS, multipart threshold, signed URL style, SDK version.
2. Define the `put/open/head/delete` adapter contract and invariants for opaque keys, byte lengths, checksums, and errors.
3. Stand up PostgreSQL and MinIO Testcontainers with dynamic endpoints, test-only buckets, and real migrations.
4. Write a shared JUnit suite testing Put/Head/Get/Delete with binary fixtures and app-computed SHA-256.
5. Re-run the shared suite against the target sandbox using test-only roles/credentials and account/bucket guards.
6. Add list pagination, tricky key encoding, Unicode/display names, and missing-key semantics.
7. Create reader/writer/denied roles and verify Get/Head/Delete permissions, especially 403 vs. 404.
8. Write presigned PUT/GET tests with an independent HTTP client covering method, headers, host, and expiry.
9. When the target enables versioning, test two versions, delete markers, and version-specific cleanup; avoid unversioned cleanup assumptions.
10. Test multipart complete/abort and verify behavior on part failures without leaving orphaned incomplete parts.
11. Write a full-context Spring test: HTTP upload → S3 adapter → PostgreSQL ACTIVE → HTTP download exact bytes.
12. Inject a DB commit failure after PUT and a blob delete 503 after logical delete; verify cleanup and orphan reconciliation.
13. Test two concurrent updates with the same `If-Match`, ensuring only one version wins and the loser's blob is cleaned up.
14. If using notifications/Kafka, verify after-commit outbox publishing and consumer deduplication via Testcontainers; verify target notifications separately.
15. Produce a differential report distinguishing invariants, expected differences, unsupported emulator features, and unrun target tests.
16. Create a CI plan: emulator suite on PRs, target sandbox suite nightly/at release, quota/cost guards, and exact prefix/version cleanup.
17. Re-run the suite at least twice to confirm zero dependence on stale fixtures and zero cross-run resource deletion.

**Completion criteria:** Three distinct conclusions are proven:

- **Application integration works:** API/service/PostgreSQL/adapter return accurate results and data.
- **Emulator integration works:** SDK calls the real local backend with accurate bytes/metadata/errors within supported scope.
- **Target compatibility verified for required features:** against the specific sandbox role/bucket/configuration; anything untested must be marked **NOT VERIFIED**, never reported as PASS.

## 31. Pre-Review Checklist

| Question | Evidence |
| --- | --- |
| Are fakes, emulators, and targets distinguished? | Profile and scope limits |
| Are target/region/bucket/IAM clearly defined? | Capability matrix |
| Are SDK and emulator versions pinned? | CI config |
| Does a shared contract suite run across both backends? | Identical test vectors |
| Are portable invariants separated from provider-only traits? | Classification report |
| Do PUT/GET verify byte-for-byte and SHA? | Binary fixtures/checksums |
| Is ETag not assumed to be MD5/SHA-256? | Independent app digest |
| Are HEAD content type and size accurate? | Response assertions |
| Do Missing/Forbidden match permissions? | Target IAM tests |
| Are list prefixes and pagination tested? | Multi-page tests |
| Are presigned URLs tested over real HTTP? | Signed method/header/expiry/host |
| Are multipart complete/abort tested? | Part failure fixtures |
| Are versioning/delete markers tested when used? | Target versions |
| Are SSE-KMS/retention tested when used? | Sandbox permissions |
| Are unsupported emulator features flagged? | NOT_SUPPORTED instead of PASS |
| Are Spring MVC + PostgreSQL + object store tested together? | Full-context tests |
| Do orphan blobs after DB commit failure recover? | Sweeper/fault injection |
| Are physical and logical DELETE separated? | DELETING + cleanup job |
| Does concurrent replace/delete protect the current key? | CAS/`@Version` tests |
| Are notifications/Kafka tested if present? | Outbox/consumer tests |
| Is fault injection scoped and bounded? | Per-key gates, deadlines |
| Does CI avoid production credentials/buckets? | Account guard |
| Are version/part cleanups tracked? | Key/version/uploadId tracking |
| Are skipped tests prevented from looking like passes? | Release gate |
| Is telemetry captured for provider differences? | Request IDs, SDK errors, diff |
| Is re-verification scheduled on SDK/target config changes? | Regression plan/owner |

**Remember:** Emulators provide a fast, isolated test environment, yet **only the target storage service supplies final proof for the specific semantics the real product relies on**. Test bytes, metadata, and workflows together; test permissions, signing, versioning, multipart, and retention specifically on the target. A "PASS on MinIO/LocalStack" holds only within its verified simulation boundaries and never replaces target sandbox verification.
