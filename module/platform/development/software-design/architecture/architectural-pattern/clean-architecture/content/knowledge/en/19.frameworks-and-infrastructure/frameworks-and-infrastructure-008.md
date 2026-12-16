# Assessing Impact When Upgrading Frameworks and Changing Infrastructure Providers

## 1. When an "outer-ring" change can break the entire system

A learning platform has adopted Clean Architecture: course-completion rules live in the domain; the certificate-issuing use case works through ports; HTTP controllers, databases, and PDF storage services are wired at the composition root.

The engineering team receives two proposals:

1. **Upgrade the HTTP framework** from version A to version B to retain security patches, current runtime support, and lower maintenance cost.
2. **Migrate certificate file storage** from Object Storage X to Object Storage Y to meet operational, data-residency, and cost requirements.

On the surface, both belong to **Frameworks and Infrastructure**—the outer ring of Clean Architecture. It is tempting to argue: "We already have adapters, so swapping a framework or vendor only means swapping the adapter." That is a **worthy architectural goal**, yet **never a guarantee merely because the code has an interface**.

A new framework version can change:

- How routes register and parameters parse.
- Ordering of authentication middleware, error handling, and response streaming.
- How exceptions propagate from asynchronous handlers.
- Upload mechanics, body limits, headers, or timeouts.
- Runtime version, bundled libraries, and serialization behavior.

A new infrastructure provider can differ in:

- Atomicity of object writes and conditional writes.
- When a file is considered durably committed and readable back.
- ETag/checksums, metadata, and access permissions.
- How signed URLs are generated, link TTLs, and download domains.
- Rate limits, timeouts, error codes, retries, quotas, and size limits.
- Pricing for storage, API calls, egress bandwidth, backups, and data migration.

Ignoring those differences lets the system **compile cleanly** while returning wrong HTTP 200s, issuing duplicate certificates for one request, leaking private PDFs, or losing data during cutover.

> **Lesson goal:** Assess the **true impact of a framework/vendor change** across contracts, dependencies, data, consistency, security, operations, and cutover plans; identify what can stay isolated in adapters, what requires updating use cases/domain **because business requirements genuinely changed**, and use tests as proof instead of guesswork.

### 1.1. Outputs of an impact assessment

After analysis, the team should produce at least:

1. A map of affected components and contracts.
2. A **current -> target** behavior comparison table for the framework/provider.
3. A register of risks, unverified assumptions, and severity levels.
4. Tests to run at boundaries and in production-like environments.
5. Rollout, migration, observability, and rollback plans.
6. Verifiable **go/no-go** criteria prior to shifting real traffic.

Never equate "swapped the SDK/imports" with "impact assessment complete."

## 2. Distinguish three categories of change

| Change category | Example | Key assessment question |
| --- | --- | --- |
| **Framework version upgrade** | HTTP framework A v1 -> v2 | Same library, yet did contracts, runtime, or middleware behavior change? |
| **Swapping tech within the same infrastructure class** | ORM A -> ORM B; SQL driver A -> B | Are transactions, mappings, isolation, and error handling equivalent? |
| **Changing infrastructure provider** | Object Storage X -> Y; broker X -> Y | Same "store file/send message" concept, yet do consistency, durability, permissions, and operations match? |

One initiative can combine all three: switching cloud providers pulls in new SDKs and runtimes; upgrading frameworks can force replacing auth middleware or session stores.

**Changing technology does not mean changing business logic.** If the policy "a learner receives at most one valid certificate per qualifying completion" stays unchanged, the domain must not import the new storage library. Conversely, if the business also changes certificate expiration rules at the same time, the domain **must** change intentionally. Never force the domain to stay frozen at all costs and hide new policies inside adapters.

### 2.1. Change surface and change propagation

**Change surface** is where code, configuration, data, tests, or operational procedures actually have to be modified. **Change propagation** is how far one change forces edits across other parts.

Clean Architecture aims to bound propagation from outer-ring details into inner policies. To verify this, inspect **source code dependencies and runtime contracts**, not just whether folders are named `adapters` or `infrastructure`.

## 3. Scope analysis under the Dependency Rule

An intentional architecture can be sketched as:

```mermaid
flowchart LR
    CLIENT["Web/mobile"] --> SERVER["HTTP framework<br/>router / auth middleware"]
    SERVER --> CTRL["CertificateController<br/>inbound adapter"]
    CTRL --> INPUT["Input port<br/>IssueCertificate"]
    UC["Use-case interactor"] --> INPUT
    UC --> DOMAIN["Domain<br/>issuance invariants"]
    UC --> ARCHIVE["Output port<br/>CertificateArchive"]
    UC --> REPO["Output port<br/>CertificateRepository"]
    STORE["Storage Y adapter"] --> ARCHIVE
    DATABASE["SQL adapter"] --> REPO
    STORE --> SDK["Vendor SDK / storage API"]
    ROOT["Composition root"] --> SERVER
    ROOT --> CTRL
    ROOT --> UC
    ROOT --> STORE
    ROOT --> DATABASE
```

Arrows point toward what a component **imports/depends on**. At runtime, the controller invokes the interactor, the interactor invokes output ports, and adapters execute those ports using concrete frameworks and SDKs. Use case code **never** imports the SDK; the domain knows **nothing** of signed URLs or HTTP status codes.

### 3.1. Matrix of "has a reason to change or not"

| Component | HTTP framework upgrade | Storage vendor swap | When must the core change too? |
| --- | --- | --- | --- |
| Domain entities/policies | Usually no | Usually no | Issuance policy, access rules, or invariants genuinely change |
| Use case input/output models | No if contracts stay intact | No if ports keep promises | Current contract misses a business state that must be distinguished |
| HTTP controller/presenter | May need mapping and lifecycle edits | Usually unchanged, unless presenting new features | Public API contract changes intentionally |
| Authentication/session adapter | Review middleware/context carefully | May affect signed URLs/IAM | Access rights/security policies change |
| `CertificateArchive` port | Usually no | Change only if old guarantee is impossible or needs change | Port mis-specified the required capability |
| Storage adapter | Usually no | **Yes** | N/A: this is the provider integration layer |
| Composition root/config | **Yes** | **Yes** | Never make domain read environment variables |
| Data migration and ops | Usually minor; maybe sessions | **Usually heavy** | Never put migration logic into entities |
| Domain/use case unit tests | Keep if policies unchanged | Keep if port contracts hold | Update when business behavior changes |
| Adapter/integration/security tests | **Must re-evaluate/rerun** | **Must re-evaluate/rerun** | Core tests cannot replace provider verification |

The word **"usually"** matters: if a framework upgrade alters the caller identity type or a storage switch breaks single-write uniqueness, revisit the **system contract** rather than claiming everything is seamlessly hidden.

### 3.2. Signs of an insufficient boundary

- Application methods accept `FrameworkRequest` or return `FrameworkResponse`.
- Use cases call `VendorObjectClient.upload()`, inspect buckets, and classify vendor error codes themselves.
- Domain stores expiring signed URLs as permanent attributes of certificates.
- Output ports return raw `VendorUploadResult` containing bucket, region, and vendor ETag.
- HTTP controllers check course-completion eligibility themselves using custom rules.
- The composition root exists only on paper; interactors instantiate SDKs with credentials themselves.
- An interface renames methods while its types and semantics still mirror the old SDK.

These signs do not always break immediately, yet predict **wide change propagation** and painful contract testing when swapping providers.

## 4. Establish a baseline before upgrading or migrating

You cannot measure impact without knowing **what the system currently guarantees**. Before changing technology, capture a baseline:

| Baseline area | Questions to answer | Minimum evidence |
| --- | --- | --- |
| **Functionality** | How do issuing, viewing, and downloading certificates work? | API contracts, use-case tests, user flows |
| **Access control** | Who may view/download? How long do signed URLs live? | Policies, middleware tests, audited access logs |
| **Consistency** | Does a retry create two files? How are post-commit lost responses handled? | Idempotency contracts, concurrency tests |
| **Data** | How many objects, checksums, metadata, retention? | Inventory and counts from authoritative sources |
| **Performance** | Upload/download p95, typical and max sizes? | Measured observability and load tests |
| **Reliability** | SLOs, timeouts, retries, backups, recovery? | SLOs/SLIs, runbooks, recovery drills |
| **Operations** | Who deploys, updates config, manages secrets, runs canaries? | Release procedures, approval permissions |
| **Cost** | Storage, egress, requests, support, migration? | Billing/cost models with documented assumptions |

**Never fabricate baseline numbers.** If p95, error rates, or dataset sizes have not been measured, mark them **unknown** and add measurements. An "unverified" cell is far more useful than an unsubstantiated claim.

### 4.1. Identify non-negotiable invariants

In our example, assume the product confirms:

1. Only eligible learners receive certificates.
2. Never issue two active certificates for the same issuance identifier due to retried requests.
3. A certificate reported as **ready** must have a retrievable PDF per contract.
4. One learner's certificate data must never leak via APIs, buckets, or URLs.
5. Indeterminate commit outcomes must be reconciled, never assumed "definitely unsaved."
6. Side effects like emails fire only after the corresponding business state has committed.

These belong to domain/application or cross-boundary contracts; swapping vendors must **maintain them or accompany an approved business change**. Framework upgrades must never accidentally bypass authentication or authorization.

## 5. A repeatable impact assessment process

Rather than guessing which files to touch, follow a structured sequence:

1. **Define:** What changes, why, when, and in which environments?
2. **Inventory:** List affected systems, adapters, ports, middleware, jobs, and data.
3. **Compare:** Contrast current vs. target contracts across functional and non-functional dimensions.
4. **Classify:** Tag each change as compatible, adapter-mappable, migration-requiring, or needing a business decision.
5. **Prove:** Assign specific tests or experiments to every key assumption and high-impact risk.
6. **Stage:** Phase deployment, data transfer, traffic shifting, and rollback criteria.
7. **Observe:** Measure divergence in canary/production before expanding scope.
8. **Decide:** Proceed, defer, or pick an alternative using go/no-go gates.

### 5.1. A practical risk register row

For each significant risk, record:

| Field | Illustrative entry |
| --- | --- |
| Component | Certificate PDF storage adapter |
| Change | Storage X -> Storage Y |
| Current behavior | Writes only if object absent, with durable receipt |
| Target behavior | Whether Provider Y offers atomic conditional create: **unverified** |
| Impact | High if writes lack atomicity |
| Likelihood | Unknown; depends on concurrency/workload |
| Detection | Contract test issuing concurrent writes with the same certificate ID |
| Mitigation | Verified conditional write or DB coordination |
| Owner | Adapter/platform team and certificate product owner |
| Go/no-go | Do not cut over until duplicate-write prevention is proven |

Likelihood × impact can be scored on a defined scale; avoid inventing fake numerical precision without data. For certificate leakage risks, **high impact** alone can block rollout even if likelihood is unknown.

## 6. Upgrading the HTTP framework: assess behavior changes, not just APIs

Upgrading a framework version can look like swapping imports and route definitions. In reality, a framework provides **many runtime contracts** that HTTP controllers rely on.

### 6.1. Surfaces to inspect

| Surface | Question after upgrade | Tests/evidence |
| --- | --- | --- |
| Route matching | Do params, wildcards, trailing slashes, and URL decoding keep semantics? | Route contract tests |
| Body parsing | How are malformed JSON, content-types, and oversized bodies handled? | Negative HTTP tests, upload size limits |
| Authentication | Does auth middleware run before handlers without issuing fake principals? | 401/403/security integration tests |
| Error propagation | Do rejected promises/async exceptions reach the global error handler? | Integration tests with intentional failures |
| Request lifecycle | Did client disconnect/cancel, abort signals, or timeouts change? | Network fault tests |
| Serialization | Are JSON shapes, headers, cookies, encodings, and 204 statuses right? | Golden-response/contract tests |
| Streaming/uploads | Backpressure, multipart parsing, max sizes, and stream completion? | Upload/download tests with large files |
| Sessions/CORS/CSRF | Are cookie attributes, credentials, and origin policies compatible? | Browser integration/security tests |
| Dependencies/runtime | Are runtime versions and middleware plugins supported? | Dependency inventory, build matrix |
| Logging/tracing | Are request IDs, error causes, and span contexts preserved? | Telemetry smoke tests |

Do not assume **any particular framework version** changed a row in this table. It is a **verification checklist** to validate against target changelogs/compatibility guides and real app tests—not a claim that every upgrade hits all of them.

### 6.2. "Compiles cleanly" does not prove runtime equivalence

TypeScript may accept a refactored handler signature while:

- Middleware runs out of order, letting a route skip authentication.
- A promise rejection stops reaching the expected handler.
- Percent-encoded routes decode differently.
- A 204 response accidentally emits a body or drops validation headers.
- Multipart uploads buffer fully in memory, spiking RAM on large files.

Tests must execute **through the real framework's router, middleware, and serializer**, not only invoke controller functions with fake objects. Controller unit tests still matter: they prove internal mapping did not change; integration tests prove **framework bindings** stay intact.

### 6.3. Isolate framework APIs from controllers to shrink edit scope

Design controllers around plain request/response models:

```ts
// certificates/adapters/http/certificate-http-contract.ts
export type CertificateHttpRequest = Readonly<{
  principal: Readonly<{ learnerId: string }> | null;
  certificateId: unknown;
}>;

export type CertificateHttpReply = Readonly<{
  statusCode: number;
  headers?: Readonly<Record<string, string>>;
  body: unknown;
}>;

export interface CertificateHttpController {
  get(request: CertificateHttpRequest): Promise<CertificateHttpReply>;
}
```

Framework bindings stay in the outer ring:

```ts
// Pseudocode: illustrates mapping placement only, not a real API
// of any specific framework.
function bindCertificateRoute(
  framework: FrameworkRouter,
  controller: CertificateHttpController
): void {
  framework.registerGet(
    "/certificates/:certificateId",
    async (rawRequest, rawResponse) => {
      // trustedPrincipal() is populated only after auth middleware.
      const response = await controller.get({
        principal: trustedPrincipal(rawRequest),
        certificateId: rawRequest.params.certificateId
      });
      rawResponse.send(response.statusCode, response.headers, response.body);
    }
  );
}
```

`FrameworkRouter`, `registerGet`, `trustedPrincipal`, and `send` are **pseudocode** marking where framework code swaps out, not exact APIs of any framework version. Never cite this wrapper as proof of security: `principal` is trustworthy only when real auth middleware runs and is integration-tested.

### 6.4. Work still exists outside controllers

A framework upgrade can still require updating:

- Composition root and container bindings.
- Authentication/session plugins.
- Logging/tracing integrations.
- Global exception handlers.
- Startup/shutdown and graceful draining.
- Health/readiness endpoints and reverse proxy settings.
- Test harnesses, request injection, runtimes, and CI/CD pipelines.

Hence claiming "upgrading a framework only touches controllers" can also mislead. **Good boundaries make edit scope predictable**, rather than making migration work vanish.

## 7. Changing storage providers: compare guarantees, not just API names

Suppose Storage X and Storage Y both offer an "upload object" API. Two similar-looking APIs can have different **observable behaviors**. List every guarantee the certificate-issuance use case depends on.

### 7.1. Provider comparison matrix

| Aspect | Question about current Storage X | Must verify on Storage Y | Consequence if different |
| --- | --- | --- | --- |
| **Conditional create** | Can we write only if the key does not exist? | Is there an atomic create-unique operation or equivalent condition? | Risk of duplicate writes/overwrites |
| **Durability** | What commitment level does "upload succeeded" mean? | Which response status warrants returning `STORED`? | Reporting completion before data is durable |
| **Read-after-write** | After writing, do HEAD/GET see the file and metadata immediately? | Is the same guarantee held in our actual read path/region? | Reconciliation/readback reports false misses |
| **Checksums** | Which field name and hash algorithm? | Is `ETag` truly a content digest? Is there a dedicated checksum API? | Broken integrity checks |
| **Object identity** | How are keys, version IDs, and metadata represented? | Are keys/versions durable; can logical certificate IDs stay intact? | Business IDs tied to storage quirks |
| **Overwrite/delete** | Are overwrites and deletes conditional? | Are retention, soft deletes, and object locks equivalent? | Data loss or compliance failure |
| **Signed URLs** | Who can mint URLs, and how long do they live? | Permissions, TTLs, hostnames, signing, revocation? | Exposed URLs or premature expiration |
| **Encryption/IAM** | How are encryption in transit/at rest and access enforced? | Service identities, KMS, private-by-default settings? | Leakage of personal documents |
| **Timeout/retry** | Which errors are retryable, and when is commit ambiguous? | Error codes, throttling, retry-after, limits? | Duplicate uploads or mistaking errors for "not found" |
| **Object limits** | Current size, chunk, and multipart limits? | Max sizes, metadata limits, part counts, cleanup? | Large files failing mid-upload |
| **Region/replication** | Where is data stored; current RPO/RTO? | Regions, backups/restores, data residency? | Operational or compliance violations |
| **Billing/egress** | Storage, reads/writes, retrieval, bandwidth? | Direct fees and migration transfer costs? | Saving storage fees while raising total bill |

**Never auto-fill "yes" in Storage Y's column because an API shares Storage X's name.** Every critical guarantee needs verification: official docs for the exact product/version, service SLAs, and **contract tests in a suitable environment**.

### 7.2. "ETag" across services is not always a content hash

A system might once have treated storage `ETag` values as the PDF's SHA-256. Switching backends, `ETag` might reflect another algorithm, multipart chunk structure, metadata, or a proprietary validator.

Therefore do not write:

```ts
// Counterexample: assumption not guaranteed by all providers.
const sha256 = providerResponse.etag;
```

If business rules need to prove two PDFs have identical bytes, the system must **compute a defined hash over trusted bytes** or use a checksum API with an explicit contract. Comparing opaque `ETag` strings is insufficient if the vendor does not guarantee that hash semantics.

### 7.3. Concerns beyond basic upload

A certificate storage service also needs:

- Read-only access scoped to the right learner's PDF; prevent accidental public buckets.
- Retention/deletion policies compliant with archival rules.
- History and recovery mechanisms during migration or accidental deletion.
- Metadata supporting reconciliation without holding secrets.
- Logs that never record signed URLs or tokens granting file access.
- An export path to extract all data if leaving the vendor later.

These are **architectural and operational consequences**, not reasons for the domain to call the new SDK directly.

## 8. Designing a stable contract before swapping providers

We need an output port expressing the **business capability the application genuinely requires**: storing a PDF once for a given certificate ID without overwriting, recognizing retried requests and content conflicts.

### 8.1. Application-side port

```ts
// certificates/application/ports/certificate-archive.ts
export type ArchiveCertificateInput = Readonly<{
  certificateId: string;
  pdfBytes: Uint8Array;
}>;

export type ArchiveReceipt =
  | Readonly<{ kind: "STORED"; archiveId: string }>
  | Readonly<{ kind: "ALREADY_STORED"; archiveId: string }>
  | Readonly<{ kind: "CONFLICTING_CONTENT" }>;

export interface CertificateArchive {
  // Same certificateId + same content: idempotent.
  // Same certificateId + different content: never overwrite.
  storeOnce(input: ArchiveCertificateInput): Promise<ArchiveReceipt>;
}

export class ArchiveUnavailableError extends Error {
  constructor() {
    super("Certificate archive is temporarily unavailable");
  }
}

export class ArchiveCommitUnknownError extends Error {
  constructor() {
    super("Certificate archive commit status is unknown");
  }
}
```

**Real contracts must state more than method names:**

1. `STORED` returns only after data is committed under the system's durability standard.
2. `ALREADY_STORED` returns only with proof that an object belongs to that certificate and matches the **same content** under the agreed comparison.
3. `CONFLICTING_CONTENT` returns when the same logical ID already holds a valid object with different content.
4. Connection failures, schema errors, or indeterminate commits **must never** be converted into `ALREADY_STORED`, `CONFLICTING_CONTENT`, or `STORED`.
5. Bucket names, regions, vendor object keys, vendor ETags, and credentials **never** enter the use-case contract.

This port does not decide whether a learner qualifies for a certificate. **Issuance eligibility** stays in the use case/domain; the input is assumed to be the PDF of a certificate already validated by the workflow.

### 8.2. Issuance policy must not live inside the adapter

A valid workflow can be:

1. Use case verifies learner eligibility and caller permission.
2. Domain assigns a consistent certificate/issuance identifier per business invariants.
3. PDF generator adapter renders the document from verified data.
4. Application calls `CertificateArchive.storeOnce` and receives a receipt.
5. Workflow persists issuance status and outbox accordingly, marking "ready" only once guarantees are met.

**Cross-service atomicity note:** writing a PDF to object storage and updating certificate status in SQL **do not form an atomic distributed transaction**. Production use cases need intermediate states (e.g., `ISSUING`, `ARCHIVED`), receipts, idempotency, reconciliation, and recovery workflows. A storage adapter hides vendor APIs; it does not solve consistency across SQL, object storage, and email by itself.

### 8.3. Identifier ownership

`certificateId` is the learning platform's identifier. Even if backends use different bucket/object key schemes, the application should maintain a stable **logical archive ID**; adapters map logical IDs to storage keys. Never store expiring download URLs in the domain as permanent certificate identities.

## 9. TypeScript example: adapter implementing the contract on the new provider

Assuming we **verified** that Storage Y supports an atomic conditional create on an object key, `HEAD` returns reconcilable metadata, and the client distinguishes indeterminate commit errors from definite failures. If those assumptions do not hold, **never use this implementation verbatim**; add database coordination or adjust the strategy.

### 9.1. External driver contract, kept separate from the application port

```ts
// certificates/adapters/storage/storage-y-client.ts
export type StoredObjectInfo = Readonly<{
  sha256Hex: string; // metadata written and verified by adapter
  byteLength: number;
}>;

export type PutIfAbsentReply =
  | Readonly<{ kind: "CREATED" }>
  | Readonly<{ kind: "EXISTS" }>;

export interface StorageYClient {
  putIfAbsent(input: Readonly<{
    key: string;
    bytes: Uint8Array;
    sha256Hex: string;
    byteLength: number;
    contentType: "application/pdf";
  }>): Promise<PutIfAbsentReply>;

  head(key: string): Promise<StoredObjectInfo | null>;
}

export interface PdfDigest {
  // Implementation lives in outer ring; hash computed on real bytes.
  sha256Hex(bytes: Uint8Array): Promise<string>;
}

// These technical errors belong to the adapter.
export class StorageYTemporarilyUnavailableError extends Error {}
export class StorageYCommitIndeterminateError extends Error {}
export class StorageYProtocolError extends Error {}
```

In real integration, `StorageYClient` must map accurately from vendor SDK operations/responses. `putIfAbsent` **must never be emulated** as `head(key)` followed by unconditional `put(key)`, because two concurrent requests can pass the check and overwrite each other.

### 9.2. Adapter enforcing conditions, mapping, and semantic errors

```ts
// certificates/adapters/storage/storage-y-certificate-archive.ts
import {
  type CertificateArchive,
  type ArchiveCertificateInput,
  type ArchiveReceipt,
  ArchiveUnavailableError,
  ArchiveCommitUnknownError
} from "../../application/ports/certificate-archive";
import {
  type StorageYClient,
  type PdfDigest,
  StorageYTemporarilyUnavailableError,
  StorageYCommitIndeterminateError,
  StorageYProtocolError
} from "./storage-y-client";

function keyFor(certificateId: string): string {
  // Assumes ID format already constrained by domain/application.
  if (!/^[A-Za-z0-9_-]{1,80}$/.test(certificateId)) {
    throw new Error("Invalid archive certificate ID");
  }
  return "certificates/" + certificateId + ".pdf";
}

export class StorageYCertificateArchive
  implements CertificateArchive {
  constructor(
    private readonly client: StorageYClient,
    private readonly digest: PdfDigest
  ) {}

  async storeOnce(
    input: ArchiveCertificateInput
  ): Promise<ArchiveReceipt> {
    const key = keyFor(input.certificateId);
    // Snapshot stable bytes for hashing and uploading so caller
    // cannot mutate the same Uint8Array between async steps.
    const bytes = Uint8Array.from(input.pdfBytes);
    const sha256Hex = await this.digest.sha256Hex(bytes);
    const byteLength = bytes.byteLength;

    try {
      const write = await this.client.putIfAbsent({
        key,
        bytes,
        sha256Hex,
        byteLength,
        contentType: "application/pdf"
      });

      if (write.kind === "CREATED") {
        // Per verified contract: CREATED = committed/durable.
        return {
          kind: "STORED",
          archiveId: input.certificateId
        };
      }
      if (write.kind !== "EXISTS") {
        throw new StorageYProtocolError();
      }

      // Provider confirms object exists: verify matching content,
      // never assume a retried request is automatically safe.
      const existing = await this.client.head(key);
      if (existing === null) {
        throw new ArchiveCommitUnknownError();
      }
      if (!/^[a-f0-9]{64}$/.test(existing.sha256Hex) ||
          !Number.isSafeInteger(existing.byteLength) ||
          existing.byteLength < 0) {
        throw new ArchiveUnavailableError();
      }
      if (existing.sha256Hex !== sha256Hex ||
          existing.byteLength !== byteLength) {
        return { kind: "CONFLICTING_CONTENT" };
      }
      return {
        kind: "ALREADY_STORED",
        archiveId: input.certificateId
      };
    } catch (error) {
      if (error instanceof ArchiveCommitUnknownError ||
          error instanceof ArchiveUnavailableError) {
        throw error;
      }
      if (error instanceof StorageYCommitIndeterminateError) {
        throw new ArchiveCommitUnknownError();
      }
      if (error instanceof StorageYTemporarilyUnavailableError ||
          error instanceof StorageYProtocolError) {
        throw new ArchiveUnavailableError();
      }
      // Unclassified/programming errors must never turn into
      // business outcomes like "stored" or "conflicting content."
      throw error;
    }
  }
}
```

### 9.3. Read this example as a contract, not a ready-made SDK

The snippet deliberately separates `StorageYClient` from the application interface so you can see **every point requiring vendor verification**:

- Is `putIfAbsent` genuinely **atomic**?
- Does `CREATED` genuinely guarantee the object is durable and metadata is committed?
- Can `head` immediately read metadata right after the object exists?
- Can adapter-managed `sha256Hex` metadata be altered independently of the content?
- Which errors distinguish a timeout after commit?
- Does the provider guarantee the required data integrity and overwrite protection?

In products with strict integrity needs, comparing only adapter-written metadata is **insufficient** if the provider permits modifying metadata independently of bytes. Verify real checksums, object immutability/versioning, and write permissions so the same ID always corresponds to the exact same PDF.

If Storage Y **lacks suitable conditional create**, never fake it with a racy `HEAD` then `PUT`. Use a SQL unique constraint/CAS record as the coordination point, tracking upload states and reconciling files; redesign the workflow before claiming it still satisfies `CertificateArchive.storeOnce`.

Copying `Uint8Array` ensures identical bytes are hashed and uploaded, at the cost of extra memory. For large certificates or streams, use an **immutable snapshot/stream, streaming checksums, and backpressure** within comparable resource bounds; never buffer entire large files in RAM solely to match a sample signature.

### 9.4. "Commit unknown" errors differ from conflicts

When an upload request was dispatched and the connection drops before returning a result, the object **may already be stored**. The adapter must not return `CONFLICTING_CONTENT` or `STORED` without proof. `ArchiveCommitUnknownError` lets the application place the request into a **reconcile** state using logical IDs/idempotency keys.

Switching providers can change the **rate of indeterminate states**; measure and design recovery rather than masking it with infinite retries.

## 10. Composition root is the provider switch point

When ports remain stable, adapter selection belongs in the composition root or equivalent wiring mechanism.

```ts
// bootstrap/certificate-wiring.ts — illustrative wiring
import { type CertificateArchive } from
  "../certificates/application/ports/certificate-archive";
import { StorageYCertificateArchive } from
  "../certificates/adapters/storage/storage-y-certificate-archive";

export function buildArchive(
  config: Readonly<{ provider: "storage-x" | "storage-y" }>,
  clients: Readonly<{
    storageX: StorageXClient;
    storageY: StorageYClient;
    digest: PdfDigest;
  }>
): CertificateArchive {
  if (config.provider === "storage-y") {
    return new StorageYCertificateArchive(
      clients.storageY,
      clients.digest
    );
  }
  return new StorageXCertificateArchive(
    clients.storageX,
    clients.digest
  );
}
```

`StorageXClient` and `StorageXCertificateArchive` are **illustrative concepts** for the existing implementation, not included in full here. Key point: **the application receives `CertificateArchive`**, unaware of any `provider` flag; the composition root chooses and configures the concrete implementation.

### 10.1. Do not turn flags into business branches in the domain

Counterexample:

```ts
// AVOID: domain/use case knows cloud provider names.
if (process.env.STORAGE_PROVIDER === "storage-y") {
  await storageYSdk.put(...);
} else {
  await storageXSdk.upload(...);
}
```

Client initialization order, credentials, regions, connection pools, retry config, shutdown hooks, and health checks belong in **bootstrap/infrastructure**. If both providers must be exercised concurrently during migration, an outer **composite adapter** can coordinate them, provided semantics are defined when one succeeds and the other fails—never pretend two external operations commit atomically.

### 10.2. Check dependency paths, not just constructors

Good review questions:

- Does `domain/` or `application/` directly import `StorageYClient` or framework routers?
- Does any port return a response type from the new provider?
- Do domain unit tests force instantiating cloud SDKs?
- Is there genuine dependency inversion rather than merely renaming an adapter class?

Use import-boundary linting or dependency graphs in CI. Whether using a DI container or manual constructor wiring, **import direction** must hold.

## 11. Turn assumptions into contract tests

When upgrading frameworks or changing vendors, unchanged core unit tests are **a good sign, yet insufficient**. Prove the new implementation **preserves port behavior** with tests independent of private SDK internals.

### 11.1. Multi-level test matrix

| Test level | HTTP framework upgrade | Storage X -> Y swap |
| --- | --- | --- |
| **Domain unit** | Issuance rules untouched | Issuance rules unchanged |
| **Use-case unit** | Input/output ports and result classification unchanged | Use case handles `STORED`/`ALREADY_STORED`/`CONFLICTING_CONTENT` properly |
| **Adapter unit** | Request parsing, statuses, headers, error mapping | Maps client replies/metadata/errors accurately |
| **Contract test** | Endpoints uphold response and security contracts | `storeOnce` preserves uniqueness/no-overwrite on Y |
| **Integration** | Real router, middleware, async errors, streaming on new runtime | Real client, IAM, checksums, timeouts, and retrieval |
| **Concurrency/fault** | Aborted requests, dropped connections | Concurrent conditional creates, commit unknown, duplicates/reconciliation |
| **E2E** | Learner logs in, downloads certificate on web/mobile | Real issuance and retrieval via Y |
| **Operational smoke** | Startup, readiness, shutdown, tracing | Secrets, network policies, metrics, retries, backup/restore |

**Run the exact same test suite against both old and new implementations** whenever possible. When a shared `CertificateArchive` test passes on X and fails on Y, that is evidence of differing contracts or implementations, not merely "bad mocks."

### 11.2. Unit testing the adapter with a fake client

This example uses no specific SDK and checks that the adapter honors `putIfAbsent` and `head` contracts:

```ts
// certificates/adapters/storage/storage-y-certificate-archive.test.ts
import { strict as assert } from "node:assert";
import { test } from "node:test";
import {
  ArchiveCommitUnknownError
} from "../../application/ports/certificate-archive";
import {
  type PdfDigest,
  type StorageYClient,
  type StoredObjectInfo,
  StorageYCommitIndeterminateError
} from "./storage-y-client";
import {
  StorageYCertificateArchive
} from "./storage-y-certificate-archive";

// Deterministic fake digest, NOT real SHA-256.
const fakeDigest: PdfDigest = {
  sha256Hex: async (bytes) =>
    bytes[0] === 1 ? "a".repeat(64) : "b".repeat(64)
};

class FakeStorageYClient implements StorageYClient {
  private readonly objects = new Map<string, StoredObjectInfo>();
  putCalls = 0;

  async putIfAbsent(input: {
    key: string;
    bytes: Uint8Array;
    sha256Hex: string;
    byteLength: number;
    contentType: "application/pdf";
  }) {
    this.putCalls++;
    if (this.objects.has(input.key)) {
      return { kind: "EXISTS" } as const;
    }
    this.objects.set(input.key, {
      sha256Hex: input.sha256Hex,
      byteLength: input.byteLength
    });
    return { kind: "CREATED" } as const;
  }

  async head(key: string): Promise<StoredObjectInfo | null> {
    return this.objects.get(key) ?? null;
  }
}

test("same ID and PDF: retried request is recognized", async () => {
  const client = new FakeStorageYClient();
  const archive = new StorageYCertificateArchive(client, fakeDigest);
  const input = {
    certificateId: "cert-11",
    pdfBytes: new Uint8Array([1, 2, 3])
  };

  assert.deepEqual(await archive.storeOnce(input), {
    kind: "STORED", archiveId: "cert-11"
  });
  assert.deepEqual(await archive.storeOnce(input), {
    kind: "ALREADY_STORED", archiveId: "cert-11"
  });
  assert.equal(client.putCalls, 2);
});

test("same ID but different PDF: does not overwrite", async () => {
  const client = new FakeStorageYClient();
  const archive = new StorageYCertificateArchive(client, fakeDigest);
  await archive.storeOnce({
    certificateId: "cert-11",
    pdfBytes: new Uint8Array([1, 2])
  });

  assert.deepEqual(await archive.storeOnce({
    certificateId: "cert-11",
    pdfBytes: new Uint8Array([2, 3])
  }), { kind: "CONFLICTING_CONTENT" });
});

test("indeterminate commit must not return fake STORED", async () => {
  const unstable: StorageYClient = {
    putIfAbsent: async () => {
      throw new StorageYCommitIndeterminateError();
    },
    head: async () => null
  };
  const archive = new StorageYCertificateArchive(
    unstable, fakeDigest
  );

  await assert.rejects(
    archive.storeOnce({
      certificateId: "cert-11",
      pdfBytes: new Uint8Array([1])
    }),
    ArchiveCommitUnknownError
  );
});
```

**Do not confuse these tests with proof that Storage Y is truly atomic.** The fake uses an in-process `Map`; it does not simulate two racing service instances, post-commit timeouts, metadata consistency, or IAM policies. Those guarantees must be tested against the real provider/adapter.

### 11.3. Shared contract test suite for Storage X and Storage Y

A test suite taking a factory that returns `CertificateArchive` in an isolated environment verifies identical invariants:

```ts
// Test harness pseudocode: each provider implementation must
// create an isolated test namespace/bucket and clean up data.
function archiveContractSuite(
  name: string,
  createFixture: () => Promise<ArchiveTestFixture>
) {
  test(name + ": an ID is never overwritten", async () => {
    const fixture = await createFixture();
    try {
      const a = fixture.pdf([1, 2, 3]);
      const b = fixture.pdf([5, 6, 7]);

      const first = await fixture.archive.storeOnce({
        certificateId: fixture.uniqueId,
        pdfBytes: a
      });
      const second = await fixture.archive.storeOnce({
        certificateId: fixture.uniqueId,
        pdfBytes: b
      });

      assert.equal(first.kind, "STORED");
      assert.equal(second.kind, "CONFLICTING_CONTENT");
      await fixture.assertStoredBytes(fixture.uniqueId, a);
    } finally {
      await fixture.cleanup();
    }
  });
}

// archiveContractSuite("Storage X", xFixture);
// archiveContractSuite("Storage Y", yFixture);
```

This snippet is **not standalone runnable** because `ArchiveTestFixture`, `fixture.pdf`, and the factories are test harness parts the project must build. Tests running against Provider Y need cost caps, cleanup permissions, and isolation away from production buckets.

### 11.4. Add real concurrency tests

| Scenario | Must prove |
| --- | --- |
| Two requests: **same ID, same bytes** | No overwrite; valid receipts; final object intact |
| Two requests: **same ID, different bytes** | Only one payload persists; the other never returns `STORED` |
| Timeout before send | Never claims stored; retries per contract |
| Timeout **after** operation may have committed | Never returns "definitely unsaved"; reconciliation works |
| `HEAD` metadata lags / unavailable immediately | Never treats as nonexistent and overwrites |
| Large objects/multipart | Never reports durable before finalize; catches bad checksums |
| Misconfigured permissions | Never exposes files via public URLs/buckets |
| Throttling/429 or equivalent | Controlled backoff without retry storms |

### 11.5. Testing the HTTP framework after upgrade

An integration test suite should send requests **through the real framework** and verify:

```text
GET /certificates/cert-11 with valid principal
  → matches public API contract, never exposes object key

GET /certificates/cert-11 without token
  → 401, does NOT invoke privileged use case

GET /certificates/cert-11 belonging to another learner
  → denied per policy; leaks no metadata

POST malformed or oversized JSON body
  → proper protocol error; never reaches use case

Interactor throws unexpected error
  → global error handler responds safely; leaks no stack trace

Client disconnects mid-PDF download
  → stream resources cleaned up; no indefinitely held connections
```

In tests, use real auth middleware or tightly controlled test doubles, alongside dedicated security integration tests. **Testing a controller with fake principals does not prove the framework actually verified tokens properly.**

## 12. Swapping storage with existing data: design migration before cutover

Changing vendors is not just changing where **new data is written**. The system also holds previously issued certificates, old references, metadata records, and historical events. A migration plan must answer:

- How many objects exist? Total bytes, max size, breakdown by region/tenant?
- Are object keys stable, or do they contain sensitive information?
- Must metadata, content types, encryption, and retention be preserved?
- Which SHA-256/checksum source is trusted, and must hashes be recomputed?
- Are PDFs still being written to X while copying runs?
- If cutting over mid-flight, which side is the **source of truth**?
- Can we fall back to X after new writes have landed on Y?
- Are there legal or security requirements on where data moves?

### 12.1. Three common strategies

| Strategy | Advantage | Risks/limits | When to consider |
| --- | --- | --- | --- |
| **Maintenance window / brief write freeze** | Clean snapshot and easy verification counts | Feature downtime; tough for large datasets | Small volume and acceptable pause window |
| **Background copy + catch-up** | Minimal cutover downtime; copies large data in batches | Must track new changes and reconcile | Product must stay continuously available |
| **Temporary read fallback or dual-read** | Reads from X when Y lacks the file yet | Complexity in consistency, latency, permissions, logging | Multi-phase migration with explicit precedence policy |

**Dual-write** (writing both X and Y) can assist validation, yet is not atomic across two services. If one side succeeds and the other fails, the workflow needs a **partial** state, retry/reconciliation, and a defined source of truth. Never report `STORED` under the old port contract if that promise requires both sides durable while only one committed.

### 12.2. Per-certificate migration state machine

Migration metadata can be stored separately rather than putting provider flags on domain entities:

```mermaid
stateDiagram-v2
    [*] --> X_ONLY
    X_ONLY --> COPYING: Start copy
    COPYING --> VERIFIED_ON_Y: Checksum + metadata + access pass
    COPYING --> COPY_FAILED: Copy/check error
    COPY_FAILED --> COPYING: Controlled retry
    VERIFIED_ON_Y --> Y_PRIMARY: Cutover authorized
    Y_PRIMARY --> CLEANUP_ELIGIBLE: Fallback window expired
    CLEANUP_ELIGIBLE --> [*]: Purge X per retention policy
```

State names are illustrative. Marking an object `VERIFIED_ON_Y` requires **evidence**: matching bytes/checksum, complete required metadata, verified read permissions, and configured retention—never rely solely on an SDK returning "upload success."

### 12.3. Copying must not miss newly created objects

During background copy, a snapshot list taken at `T0` misses certificates issued at `T1`. A safe procedure needs:

1. Initial inventory and a reliable change-tracking mechanism (event log/outbox, trusted monotonic versions/timestamps, or another change feed).
2. Batched data copying with throttled throughput to protect production.
3. Verification of checksums, metadata, and access controls on Y.
4. Catch-up runs for objects created/updated after the snapshot, anchored to a consistent watermark.
5. At cutover, verify **backlog reaches 0 or an explicitly accepted threshold** and read paths lose no data.
6. Continue independent reconciliation post-cutover; never delete X until retention and rollback windows pass.

If source X allows overwrites, track object versions or checksums to avoid copying an older version after a newer one is issued. "Last modified" timestamps alone may be unreliable across versions or clock skew.

### 12.4. Never assume rollback is just flipping a flag

Before cutover, rollback may simply mean keeping reads/writes on X. Once new PDFs are written to Y, flipping a flag back to X can make **newly issued certificates vanish from view** because X never received them.

Therefore, rollback plans must clarify:

- Is there reverse sync `Y -> X`?
- Do we write to X in parallel and reconcile?
- During rollback, is issuance paused while catch-up runs?
- Is there a point-of-no-return threshold of new data where rollback becomes unsafe?
- Who has authority to approve a forward fix instead of rollback?

**Code rollback, traffic rollback, and data rollback are three separate jobs.** Redeploying an older build does not restore objects missing from the old storage backend.

## 13. Upgrading frameworks safely: compatibility testing and phased rollout

A framework upgrade can proceed in stages:

1. Lock target technical goals, runtime version, compatible plugins/middleware, target date, and security policies.
2. Run CI/builds on the new framework **without altering business logic**; fix compile/lint breaks in the outer ring.
3. Run domain/application unit suites to confirm policies remain intact.
4. Run HTTP contract/security tests through the new router, middleware, and serializer.
5. Run load/fault tests on critical routes and streaming/uploads if present.
6. Deploy to canary or suitable shadow environments; avoid executing duplicate side effects on shadow traffic.
7. Measure error rates, p95 latency, memory, authentication failures, request cancellations, and traces.
8. Ramp traffic incrementally as criteria pass; roll back **app/runtime** if signals degrade.

### 13.1. Canary does not automatically catch every bug

A small canary percentage may never hit:

- Large multipart uploads.
- Older un-logged-out user sessions.
- Rare role/tenant permission combinations.
- Low-traffic deep links.
- Network faults occurring only for downloads from specific geographies.

Thus **canaries complement contract/fault tests** rather than replacing deliberate compatibility checklists. A high overall "HTTP 2xx rate" can mask a broken security route unless metrics are segmented by endpoint and error class.

### 13.2. When to split two migration projects

Upgrading the HTTP framework **at the exact same time** as swapping the storage provider multiplies moving parts. If certificate downloads break in a combined release, it is hard to tell whether the culprit is the router/streaming layer, IAM, signed URLs, or data migration.

One way to lower risk:

- Keep the old storage, upgrade the framework, and verify HTTP contracts first.
- Once stable, swap the adapter/storage in controlled phases.

When hard deadlines or runtime constraints force coordination, build a **combinatorial test matrix** and independent per-axis rollbacks rather than one big "migrate all" flag.

## 14. Security, privacy, and compliance in impact assessments

There is never a reason to defer security to "we'll check later" just because changes sit in the outer ring. In a certificate system, PDFs contain full names and academic records.

### 14.1. Security checklist for framework upgrades

- Auth middleware still executes before routes serving private data.
- Principals cannot be spoofed via client headers or bodies.
- Session cookies, CSRF/CORS, `SameSite`/`Secure`/`HttpOnly` retain required policies.
- JSON/body parsers enforce size caps and reject out-of-contract formats.
- Global error handlers never expose stack traces, internal SQL, or secrets.
- Streaming/download layers do not introduce path traversal or authorization bypasses.
- Audit trails, correlation IDs, and rate limiting stay intact on sensitive endpoints.

### 14.2. Security checklist for new providers

- Buckets/containers default to private; runtime permissions are least-privilege.
- IAM/service identities/role bindings and key rotation have clear procedures.
- Encryption in transit/at rest and key ownership meet policy.
- Signed URLs are minted **only after** the use case verifies authorization; TTLs and scopes are bounded.
- Signed URLs, tokens, and sensitive metadata are excluded from telemetry logs.
- Lifecycle/retention rules neither delete documents prematurely nor retain beyond limits.
- Storage region/replication evidence satisfies data-residency constraints.
- Test copies and migrations enforce access controls, keeping real user data out of unsuitable test environments.

### 14.3. Never treat a signed URL as business authorization

A signed URL is a **time-bounded technical capability token**. It does not establish whether a learner was entitled to view the certificate in the first place. The use case/controller must verify identity and product policy **before** minting the URL. Once issued, a URL may remain usable until expiration depending on vendor capabilities; design TTLs and revocation matching requirements.

Never store expiring signed URLs as persistent identifiers in the domain. Store the logical certificate ID and generate URLs on demand in interface/infrastructure adapters.

## 15. Comparing cost and non-functional capabilities

A new provider may share basic features while differing sharply in **cost and operational behavior**. Do not compare per-GB storage price alone:

```text
Total cost over evaluation period
  = existing and new data storage
  + read / write / list / metadata request charges
  + egress / cross-region bandwidth
  + replication, backups, encryption, and observability
  + ongoing operational / support effort
  + one-time costs to copy, verify, and cut over
  + downtime or rollback risk (evaluate separately)
```

These line items form an evaluation framework, not a single accounting formula. Rates, quotas, and egress terms change; teams must check **the exact region, tier, term, and active contract** before making purchasing or cutover decisions.

### 15.1. Measure against real workloads

Instead of assuming "Provider Y has higher specs," measure:

| Characteristic | Experiments to run |
| --- | --- |
| **Upload latency p50/p95/p99** | Small, medium, and large PDFs; normal and peak load |
| **Download time** | Learners from real geographies, and via CDN if used |
| **Throughput** | Multiple workers issuing certificates concurrently |
| **Retry amplification** | Do disconnects/throttling trigger excessive request surges? |
| **App memory/CPU** | Does the SDK buffer entire files or support streaming? |
| **Quotas/concurrency** | Request and connection ceilings while migration runs alongside production |
| **Recovery time** | Restoring objects or metadata after misconfiguration or accidental delete |
| **Observability** | Are request IDs, error categories, and latencies traceable? |

SLOs must reflect the **end-to-end user path**, not just a single SDK call's latency. Downloading a certificate involves auth, SQL metadata lookup, URL minting, file retrieval, and possibly a CDN; faster `PUT` latency does not guarantee faster learner downloads.

### 15.2. Data residency and "lock-in"

Exportability of data, metadata, and security policies is a major component of vendor exit cost. A service with cheap storage that makes bulk export painful or strips metadata/retention creates steep future migration costs.

In Clean Architecture, **small, neutral ports** reduce source-code lock-in; however, data formats, backups, IAM policies, and operational runbooks still require designing for portability.

### 15.3. Do not add abstractions merely "because we might switch clouds"

Wrapping every SDK command adds code without protecting use cases. Create ports only for **application-meaningful capabilities**—like "store a certificate PDF once"—rather than copying `listBuckets()`, `setAcl()`, and `getObjectTagging()` into the application.

If a specialized vendor capability is why the product chose that provider, isolate it in an adapter or a narrow dedicated port. Never force every provider to pretend to support features it lacks; that creates **false abstractions**, harder to spot than direct dependencies.

## 16. Observability and incident handling post-rollout

A migration can pass tests yet fail under production traffic, real datasets, or live permissions. Impact assessments therefore require **metrics, logs, traces, and runbooks** ready before enabling traffic.

### 16.1. Classify failures instead of lumping under one label

| Incident | Example | Proper handling |
| --- | --- | --- |
| **Validation/request** | Malformed certificate ID | 400 or contract error; do not call storage |
| **Authorization** | User does not own certificate | Deny per policy; do not mint URL |
| **Business conflict** | ID already holds a PDF with different bytes | `CONFLICTING_CONTENT`; do not overwrite |
| **Storage unavailable** | Throttling/timeout before or during request | Infrastructure error; bounded retry when safe |
| **Commit unknown** | Network drop after upload may have completed | Reconcile; do not assert `STORED` or `NOT_STORED` |
| **Data corruption** | Checksum mismatch or corrupt metadata | Block exposure, investigate, recover |
| **Framework binding** | Route no longer matches as expected | HTTP contract tests/canary, roll back or fix |
| **Security regression** | Auth middleware bypassed | Halt rollout immediately, contain, and remediate |
| **Migration lag** | Object missing on Y yet | Monitored read policy/fallback and catch-up |

**Major risk:** if new code catches `catch (_) { return null; }` on storage timeout, the use case may assume "does not exist" and re-issue, producing wrong state. Normalize technical failures into error types distinct from valid negative outcomes.

### 16.2. Recommended metrics

- HTTP request success/error rates **per route**, separating business 4xx from infrastructure 5xx.
- Auth rejection rates, 401/403 spikes after framework upgrades.
- Certificate view/download p95/p99 latency; cancelled request counts.
- Storage `putIfAbsent` counts: created / existing / conflict / indeterminate commit.
- Pending migration object counts; unverified bytes; checksum mismatches.
- X fallback read rates and Y read-miss counts.
- Retries and timeouts per provider/operation, never lumping all SDK errors together.
- Certificates awaiting reconciliation and age of oldest pending record.
- Request/egress spend and batch copy throughput.
- Worker backlog, outbox lag, and event redelivery counts.

Never log PDF bytes, tokens, signed URLs, or personal data just to compute metrics. Use identifiers/trace references compliant with approved privacy and retention policies.

### 16.3. Incident response runbook

A concise runbook should cover:

1. Which signals mandate **halting traffic ramp-up** immediately?
2. Who has authority to disable issuance, switch read paths, or roll back the runtime?
3. If only Storage Y fails, can verified files still be served from X?
4. On indeterminate commits, who runs reconciliation and what evidence confirms state?
5. How do we prevent automated retries from duplicating side effects?
6. Which metrics prove errors are cleared and data is back in sync?
7. What conditions allow resuming rollout, and when must a security incident be declared?

A "rollback" button without a plan for new data written only to Y is **not a complete recovery plan**.

## 17. Go/no-go gates: evidence-based decisions

Never cut over simply because release day arrived. Establish **decision gates**:

### Gate A — Contracts and Dependency Rule

- No new SDK/framework types leaked into domain/application.
- Critical output ports are defined around use case needs.
- No essential capabilities missing: conditional writes, checksums, permissions, durability.
- Vendor exceptions map to meaningful application errors.

### Gate B — Functionality, security, and consistency

- Domain/use-case tests preserve business behavior.
- HTTP framework integration tests pass on the new runtime/router/middleware.
- Storage Y contract tests pass, including concurrent same-ID writes and commit unknown.
- Authentication, tenant isolation, signed URLs, and retention are verified.
- No un-reconciled migrated objects are served as ready on the read path.

### Gate C — Data and operations

- Source inventory is complete with a catch-up mechanism.
- Copied object checksums and metadata meet defined acceptance thresholds.
- Logs/metrics/traces, alerting, secret rotation, and backup/restore are ready.
- Rollback/forward-fix runbooks have named owners.
- Cost, latency, and capacity meet agreed criteria.

### Gate D — Live rollout

- Canary covers diverse requests, tenants, and file sizes.
- Zero security regressions or invariant violations observed.
- Error rates, p95 latency, and reconciliation lag stay within bounds.
- On-call operators cover cutover and post-cutover monitoring.

**Example decision:** if Storage Y has not proven atomic conditional create, **you cannot mark "Gate B PASS"** just because uploading one sample file succeeded. Redesign or choose another provider before cutover.

## 18. Sample filled impact assessment table

Assume the team surveyed these components; unverified items remain explicitly flagged:

| Component | Planned change | Impact | Required evidence | Action |
| --- | --- | --- | --- | --- |
| HTTP router | New framework and compatible runtime | Routes/headers may differ | API contract tests | Adapt bindings + canary |
| Auth middleware | Updated plugin | Risk of shifting trust boundary | Security integration tests | Block rollout if 401/403 wrong |
| Async error handler | Error propagation may change | 500/stack leak or hung requests | Fault injection | Update global handler |
| Certificate issuance use case | Keep contract | **No planned edits** | Unit tests and dependency scan | Freeze business behavior |
| `CertificateArchive` port | Requires atomic `storeOnce` | Risk adapter cannot satisfy | Capability review + concurrent contract tests | Block or design DB coordination |
| Storage adapter | SDK X -> SDK Y | API, error, metadata changes | Unit + integration | Write dedicated implementation |
| Object metadata | Migrate checksum/retention | Integrity loss or lost retention | Readback + audit | Migration mapping |
| Existing data | Copy X -> Y | Missing new objects/unverified copies | Reconciliation report | Copy + catch-up |
| Signed URLs | Signed by Y | Different permissions, TTLs, domains | Access/expiry tests | URL adapter + policy review |
| CI/CD | New runtime and secrets | Build/deploy/startup may fail | Build matrix + smoke tests | Update pipeline |
| Observability | Provider-aligned metrics and traces | Blind spots during cutover | Dashboard drill | Instrument before migration |
| Rollback | Data may exist only on Y | Code rollback alone insufficient | Restore rehearsal | Reverse sync/fallback plan |

This table is an **assessment template**, not a signed-off audit of any concrete Storage Y. Each row's owner must supply evidence against the real product/version before changing status from "unverified" to "passed."

### 18.1. Tag change types so you do not edit the wrong ring

Assign each row a change type:

- **Adapter-only:** outer integration changes only; port semantics stay intact.
- **Bootstrap/config:** dependency wiring, secrets, or deployment settings change.
- **Data migration:** persistent external state changes.
- **Public API change:** affects clients; needs versioning/compatibility and communication.
- **Port contract change:** real capabilities or application needs changed; update tests/use cases deliberately.
- **Domain policy change:** new business requirements, never disguised as a framework fix.

This classifies the **reason to change**, not folder names. One row may span multiple types, yet tagging helps reviewers ask domain vs. infra questions and control scope.

## 19. Concise Architecture Decision Record (ADR)

For major changes, write an **Architecture Decision Record** clear enough for future maintainers to see why an option was chosen:

**Title:** Migrate certificate PDF storage to Storage Y while preserving the `CertificateArchive` port.

**Context:** Storage X has cost/data-residency constraints; business requirements are unchanged. Dataset holds personal documents whose issuance state lives in SQL.

**Options:**

1. Keep X and adjust operational settings only.
2. Migrate to Y behind an adapter sharing the same contract, with background copy and reconciliation.
3. Use SQL as the idempotency authority if Y lacks atomic conditional create.

**Criteria:** uniqueness protection, durability, access control, data residency, long-term cost, exit portability, operational complexity, and rollback safety.

**Conditional decision:** adopt Option 2 only if Y proves the port's guarantees and the migration plan passes all gates. Otherwise pick Option 3 or defer. **Never declare an option "chosen"** while core capabilities remain unverified.

**Consequences:** write the new storage adapter, provider tests, migration/catch-up jobs, dashboards, and runbooks; keep domain/use cases intact if contracts hold. If ports must change, record an updated ADR on the semantic shift.

**Open questions:** conditional create, `HEAD` consistency, real checksums, legal retention, quotas, and egress fees. Assign owners and due dates—never leave "TBD" indefinitely.

### 19.1. When is a separate decision required?

If the organization also changes **certificate issuance policy** from "one certificate per qualifying completion" to "one certificate per assessment term," that is a **domain decision**: IDs/invariants may change and use-case tests must update. Never bundle that under "storage migration"; separating ADRs clarifies ownership and root causes of regressions.

## 20. Practice exercise: swapping message brokers and upgrading frameworks together

A training platform receives completion events from a content system and sends learner notifications. The team wants to switch **Message Broker A -> Broker B** while upgrading the HTTP framework. Lesson-completion use cases and domain policies must stay intact.

Confirmed facts in this **hypothetical exercise**:

1. A learner completes a lesson; the database persists progress state alongside an event in a transactional outbox.
2. A worker reads the outbox and publishes `LessonCompleted`.
3. Consumers update aggregate analytics and send notifications.
4. Events can be delivered multiple times; consumers must prevent duplicate side effects.
5. Event ordering within the **same enrollment** matters to the progress read model.
6. Broker B requires explicit acknowledgements; its partitioning, ordering, retry, and dead-letter behavior are **unverified**.
7. The new framework changes HTTP request bindings and global error handlers and **must be verified with tests**.

### 20.1. Tasks

1. Sketch the Dependency Rule across domain/application, outbox publisher, broker adapter, and HTTP controller.
2. List which Broker B capabilities must be verified before switching: delivery semantics, acks, ordering, partitioning, message sizes, retries, redelivery, DLQ, retention, auth, quotas.
3. Design a minimal output/transport interface for the publisher without copying Broker A's full SDK.
4. Specify event ID, aggregate ID, aggregate version, and schema version; show where mapping to Broker B headers/topics happens.
5. Propose a contract test proving an event delivered twice does not update analytics **twice**.
6. Propose a test for the second event arriving before the first event within the same aggregate.
7. Specify how to handle the broker accepting a message while the publisher loses the acknowledgement.
8. Build separate impact rows for HTTP framework, broker adapter, consumer, deployment config, metrics, and data migration/backlog.
9. Define a cutover/rollback strategy covering unsent outbox rows, messages sitting in Broker A, and new messages entering Broker B.
10. Write a measurable go/no-go decision rather than "build passes."

### 20.2. Reference direction: neutral contract

```ts
// messaging/application/ports/outbox-event-transport.ts
export type OutboxEvent = Readonly<{
  eventId: string;
  aggregateId: string;
  aggregateVersion: number;
  eventType: "LessonCompleted";
  schemaVersion: number;
  payload: Readonly<{
    learnerId: string;
    courseId: string;
    lessonId: string;
  }>;
}>;

export interface OutboxEventTransport {
  // Accepts an event with a known ID.
  // Transport failures must be distinct from published outcomes.
  publish(event: OutboxEvent): Promise<void>;
}
```

This is a **transport port for the outbox worker**, not an invitation for domain entities to publish directly to a broker. The Broker B adapter can:

- Map `aggregateId` to a partition/routing key when **the provider actually guarantees required ordering**.
- Map `eventId` to message ID/headers per contract.
- Serialize payloads with schema versions.
- Map timeouts, quotas, and broker-unavailable failures to meaningful infrastructure errors.
- Keep domain code free of message consumers, SDKs, or topic names.

**Calling `publish()` alone is not enough.** If publish succeeds and the ACK is lost, the worker may resend the same event; consumers must deduplicate by `eventId` using real storage/idempotency or idempotent writes. When ordering is required, consumers can check `aggregateVersion` to detect gaps/out-of-order arrivals and buffer or handle per policy. Base this mechanism on authoritative data rather than assuming Broker B "probably keeps order."

### 20.3. Reference test matrix for broker migration

| Scenario | Expected behavior | Where to verify |
| --- | --- | --- |
| Event published once | Consumer processes accurate data | Contract/integration test |
| Event redelivered after lost ACK | Never sends email or increments stats twice | Consumer idempotency integration |
| Two events for same aggregate arrive out of order | Buffered/rejected/reconciled per policy; never regresses state | Consumer + read model tests |
| Broker timeout | Outbox retains item for retry; no lost events | Fault injection |
| Consumer fails to parse new schema | Dead-lettered or quarantined with alert | Schema compatibility test |
| Wrong topic/permissions | Deploy blocked / readiness fails; no lost messages | Operational smoke |
| Cutover while A still has backlog | Drained or forwarded cleanly without duplicates | Migration rehearsal |
| HTTP framework upgrade | Route/auth/error semantics remain valid | HTTP security integration tests |

### 20.4. Reference direction: proper boundary placement

Reasonable responsibility diagram:

```mermaid
flowchart LR
    CLIENT["HTTP client"] --> HTTP["HTTP adapter / new framework"]
    HTTP --> UC["Application use case"]
    UC --> DOMAIN["Domain"]
    UC --> TX["Persistence output port"]
    SQL["SQL adapter + transactional outbox"] --> TX
    WORKER["Outbox publisher worker"] --> TRANSPORT["OutboxEventTransport port"]
    B["Broker B adapter"] --> TRANSPORT
    B --> SDK["Broker B SDK"]
    CONSUMER["Event inbound adapter"] --> APPLY["Application consumer use case"]
    APPLY --> DEDUP["Dedup / projection port"]
```

Events enter the outbox only after domain/application confirms a valid business state change. Workers and broker adapters are outer details. Consumers receive messages via inbound adapters, validate schemas and IDs, and call the application; the domain never depends on broker topics or callbacks.

### 20.5. Reference direction: controlled rollout plan

One plausible approach:

1. Keep Broker A primary; build Broker B adapter and run contract tests.
2. Inventory active topics, backlogs, offsets, consumer groups, and event schemas.
3. Add event ID/dedup support if missing **before** switching producers.
4. Deploy Consumer B in a controlled verification mode without triggering duplicate real side effects.
5. Decide how to drain Broker A's backlog or bridge safely with deduplication tracking.
6. Switch publishers via outer config flags; monitor publish success, lag, DLQs, and version gaps.
7. Ramp traffic only while zero events drop or duplicate side effects and read models stay consistent.
8. Preserve recovery if Broker B fails; rollback must account for messages stranded in B, not just flipping the client back to A.

This is a **reference outline**, not a mandatory script for every broker. If A and B have incompatible semantics or backlogs cannot easily transfer, the team may need a brief write pause, an intermediate bridge relay, or consumer redesign prior to cutover.

### 20.6. Exercise completion criteria

A strong solution:

- Identifies the **evidence** needed to verify each broker/framework assumption.
- Never promises "exactly once" without defining **once with respect to which side effect**.
- Includes tests for redelivery, ordering, schema errors, unavailability, and backlog cutover.
- Keeps domain/use cases independent of frameworks and broker SDKs.
- Distinguishes rolling back code, topic routing, event backlogs, and consumer state.
- Defines pre-rollout decision gates rather than relying on a vague sense of safety.

## 21. Review checklist before approving a framework/vendor change

### 21.1. Architecture and contracts

- **Scope:** Have all affected communication paths and callers been listed?
- **Dependency Rule:** Do domain/application remain free of new framework/SDK imports?
- **Port semantics:** Do existing ports express true business capabilities rather than mirroring vendor APIs?
- **Policy:** Are new business requirements separated from technical migration?
- **Substitutability:** Do both implementations pass the same contract tests?
- **Error semantics:** Are not-found, conflict, unavailable, and indeterminate commit still distinct?
- **Composition root:** Are concrete clients and config wired outside the core?

### 21.2. Data and consistency

- **Data inventory:** Are counts, sizes, metadata, retention, and sources of truth known?
- **Atomicity:** Is there an atomic write/unique constraint preventing duplicate violations?
- **Idempotency:** Do retried requests/events avoid executing side effects twice?
- **Durability:** Does the definition of "safely stored" still hold?
- **Checksums:** Are byte integrity checks real rather than assuming `ETag` is a hash?
- **Commit unknown:** Is reconciliation in place when errors occur after possible commits?
- **Copy/catch-up:** Are objects created during migration tracked?
- **Data rollback:** Are objects written only on the new provider handled if rolling back?
- **Outbox:** Are state and event intent saved consistently per contract?

### 21.3. Security and operations

- **Authentication:** Does the new middleware/runtime enforce auth policies properly?
- **Authorization:** Are signed URLs/access paths blocked when permissions are missing?
- **Secrets/IAM:** Are least privilege, key rotation, secret injection, and audits ready?
- **Data residency:** Have storage location, retention, encryption, and data-protection rules been verified?
- **SLOs:** Are p95/p99, error rates, throughput, and recovery times baselined with targets?
- **Cost:** Have request, storage, egress, migration, backup, and support costs been calculated?
- **Alerting:** Will mismatches, backlogs, retry storms, timeouts, and unauthorized access trigger alerts?
- **Incident response:** Are runbooks and owners ready for rollback or forward fixes?
- **Rollout:** Are canaries and metric-based stop criteria defined?
- **Testing:** Are roles clear across unit, contract, concurrency, security, migration rehearsal, and rollback rehearsal?

### 21.4. Decisions and evidence

- Are unverified assumptions explicitly flagged rather than silently assumed true?
- Does every high-impact risk have an owner, proving test, and mitigation?
- Can go/no-go gates genuinely block rollout when a key guarantee fails?
- Does an ADR record alternatives considered, rationale, consequences, and revisit triggers?
- Is there a post-cutover plan to measure, reconcile, and retire temporary fallbacks on schedule?

## 22. Conclusion

In Clean Architecture, frameworks, database drivers, brokers, and cloud storage are **outer-ring details**, while entities, use cases, and core policies are what must be protected. The Dependency Rule reduces the blast radius of framework upgrades and vendor migrations; however, **a well-named interface does not automatically guarantee identical runtime behavior, data, security, or operations**.

An impact assessment must begin with **existing invariants and contracts**, trace dependency paths, compare capabilities and behaviors between old and new technologies, prove claims with tests, plan data migration, and design phased rollouts and recovery. Upgrading an HTTP framework demands checking real routes, middleware, error propagation, and runtime behavior. Swapping storage or brokers demands checking atomicity, durability, ordering, idempotency, permissions, indeterminate commits, and cost/reliability—not just changing packages or endpoints.

**Domain needs no edits when business rules stay unchanged; adapters often change heavily when technology changes; ports require review when new guarantees are incompatible.** What matters is separating **technical changes**, **contract changes**, and **business policy changes** into explicit, evidence-backed decisions.

After a successful migration, the measure of success is not how many wrapper classes were added, but that **learners remain protected by the same rules and access controls, data is fully reconciled, agreed operational metrics hold, and the next infrastructure change can be evaluated systematically**.

**Final self-check question:** "If this framework or provider changes tomorrow, do we know exactly which contracts must be preserved, which assumptions require test proof, which data must migrate, and which conditions would make us halt deployment?"
