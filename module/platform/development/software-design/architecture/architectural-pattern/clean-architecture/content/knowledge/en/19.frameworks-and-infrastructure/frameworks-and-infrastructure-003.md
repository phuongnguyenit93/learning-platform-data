# Encapsulating HTTP Clients, File Access, Queues, and Data Connections in Adapters

## 1. Goal: infrastructure serves the use case, not the other way around

An instructor uploads a PDF material to a course. The platform needs to verify publishing permission, inspect the content via an HTTP service, store the file, write metadata to PostgreSQL, and emit an event so other services can send notifications. That flow uses at least four external technologies:

- **HTTP client** to call the content-inspection service.
- **File system/object storage** to store the material's bytes.
- **Database driver/connection pool** to write metadata and the outbox.
- **Message broker client** to publish an event after the change has committed.

If the use case directly imports `fetch`, `node:fs`, `pg`, an S3 SDK, or a Kafka producer, business policies become tightly locked to those technologies. Tests will require real networking, disk, and databases even just to verify a single rule; changing a vendor will also ripple into the inner layer.

**Clean Architecture** solves this by placing I/O capabilities behind **output ports** defined around the application's needs. **Infrastructure adapters** are responsible for turning those contracts into calls to frameworks, drivers, or SDKs, translating data and errors into stable representations.

This lesson belongs to the **Frameworks and Infrastructure** chapter of the **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE** module. The module goal is to apply Clean Architecture to separate business policy from the UI, database, and frameworks under the **Dependency Rule**; and to design entities, use cases, boundaries, adapters, composition roots, and dependency tests to refactor systems for easier change. The topic of this lesson is **"Encapsulating HTTP Clients, File Access, Queues, and Data Connections in Adapters."**

After this lesson, you will be able to:

1. Identify which parts of HTTP, file systems, queues, and databases belong in adapters.
2. Define neutral output ports carrying business meaning without "copy-pasting" an SDK's API into the application.
3. Write patterns for HTTP clients, file gateways, database transaction adapters, and queue publishers.
4. Distinguish business errors from transport/infrastructure errors, placing timeouts/retries/idempotency in the right places.
5. Recognize **local transaction** limits when a use case touches files, a DB, and a broker.
6. Use outbox, reconciliation, and duplicate-delivery handling to increase reliability.
7. Wire implementations at the composition root and test dependency boundaries.

> **Central idea:** The use case says **"I need to inspect content, save bytes, persist metadata atomically, and emit a reliable event"**; the adapter decides **"How I accomplish that with HTTP, a filesystem, PostgreSQL, and a broker."**

## 2. Where do infrastructure and frameworks sit?

In Clean Architecture, technical details such as web frameworks, ORMs, HTTP clients, filesystem APIs, queue SDKs, and connection pools sit **outside policy**. Not because they are "less important," but because they change independently of business logic.

| Component | What does policy/application need? | What does the adapter decide? |
| --- | --- | --- |
| External HTTP service | Check whether the material may be published | Endpoint, token, TLS, headers, timeout, JSON, retry |
| File storage | Store or read a binary object by safe key | Local disk, S3, Azure Blob, path, checksum, stream |
| Message queue | Publish business events reliably | Kafka/RabbitMQ, topic, partition, serialization, ACK |
| Database | Query/save metadata and outbox transactionally | PostgreSQL, SQL, ORM, pool, isolation, commit/rollback |
| Clock/ID generator | Obtain timestamps/IDs for commands | System clock, UUID provider, deterministic fake |
| Observability | Trace interactions/errors | Logger, traces, metrics, and service configuration |

### 2.1. A port is an inward need, not an SDK mirror

Good port:

```ts
export interface ContentScanner {
  inspect(input: Readonly<{
    bytes: Uint8Array;
    mediaType: string;
  }>): Promise<"allowed" | "blocked">;
}
```

Coupling-prone port:

```ts
// WRONG: application must know the HTTP library and vendor structures.
import type { AxiosResponse } from "axios";

export interface ScannerPort {
  scan(
    request: AxiosRequestConfig
  ): Promise<AxiosResponse<VendorScanResponse>>;
}
```

In the good example, the use case knows two meaningful outcomes. In the wrong example, the use case must know vendor headers, status codes, JSON schemas, and retry semantics.

**Do not oversimplify to the point of losing semantics.** If the scanner times out or returns a malformed payload, the adapter **must not return** `blocked` or `allowed` as a fallback. That is an **indeterminate inspection error**, which must be represented/propagated through a separate error contract.

### 2.2. An adapter does not have to be a separately deployed service

An adapter can be a TypeScript class in the same process as the use case, a function calling a driver, a mapping module, or a worker processing a queue. **Source code boundaries** differ from network, process, or container boundaries.

For example, a monolith can contain all HTTP adapters, file adapters, PostgreSQL adapters, and outbox relays while keeping the application/domain independent as long as import directions are right.

### 2.3. Source code dependency diagram

```mermaid
flowchart TB
    Domain["Domain: policies, entities, value objects"]
    App["Application: use cases + output ports"]
    Inbound["HTTP inbound adapter"]
    HttpOut["HTTP scanner adapter"]
    Files["File storage adapter"]
    Pg["PostgreSQL adapter"]
    Queue["Broker publisher adapter"]
    Bootstrap["Composition root"]

    App --> Domain
    Inbound --> App
    HttpOut --> App
    Files --> App
    Pg --> App
    Queue --> App
    Bootstrap --> Inbound
    Bootstrap --> HttpOut
    Bootstrap --> Files
    Bootstrap --> Pg
    Bootstrap --> Queue
    Bootstrap --> App
```

Arrows here represent **source dependencies/imports**, not runtime call flow. There are no edges from application to `node:fs`, `pg`, broker SDKs, or HTTP frameworks. The composition root is allowed to know concrete implementations to configure and inject them.

## 3. End-to-end scenario: publishing course material

The **PublishCourseMaterial** use case for an authenticated instructor:

1. The instructor selects a course and provides a PDF file.
2. The system verifies the actor has permission to publish material in the course's tenant.
3. The system restricts input size and format.
4. An external content-scanning service confirms the file can be accepted.
5. The system saves bytes to the file store under a system-generated key, never using the user's filename as a path.
6. The database persists the material record and an **outbox event** in one transaction.
7. An outbox relay publishes `CourseMaterialPublished` through the broker.
8. Consumers can update the syllabus index or send notifications, with duplicate-processing protection.

These are **illustrative lesson rules**, not requirements of every platform. File limits, allowed content types, retention duration, scanning requirements, and instructor permissions must be confirmed per actual product.

### 3.1. Why pick this example?

It forces us to address all four kinds of I/O:

- The HTTP scanner can time out or return invalid JSON.
- File storage can run out of space, fail permissions, or crash mid-write.
- The database can roll back or commit while the client loses connection.
- The queue can publish duplicates or the broker can be temporarily unavailable.

No ordinary transaction automatically spans **files on disk + PostgreSQL + message broker + external HTTP vendor**. Therefore, encapsulating I/O behind adapters goes hand in hand with designing **success/failure semantics**.

### 3.2. Runtime interaction flow

```mermaid
flowchart LR
    Teacher["Instructor"]
    Controller["HTTP Controller"]
    UC["PublishCourseMaterial Use Case"]
    Auth["CourseAccess Port"]
    Scan["ContentScanner Port"]
    File["BinaryObjectStore Port"]
    DBPort["MaterialCommit Port"]
    External["Scanner HTTP API"]
    Disk[("File Storage")]
    DB[("PostgreSQL + Outbox")]
    Relay["Outbox Relay"]
    Broker[("Message Broker")]

    Teacher --> Controller --> UC
    UC --> Auth
    UC --> Scan --> External
    UC --> File --> Disk
    UC --> DBPort --> DB
    DB --> Relay --> Broker
```

Arrows represent **runtime interaction direction**. In reality, ports are implemented by outer adapters; the diagram omits that detail to highlight where data flows.

## 4. Defining responsibilities per layer

| Component | Allowed to do | Should not do |
| --- | --- | --- |
| HTTP inbound controller | Authenticate/receive trusted principal, parse upload, validate shape, call input port, present outcome | Write SQL directly, decide business permissions, or call scanner directly |
| Application use case | Check permission via port, orchestrate flow, pick outcome, request I/O via output ports | Import HTTP client, file/broker SDKs, connection pools |
| Domain policy | Check pure business invariants | Know HTTP statuses, filesystem paths, or broker topics |
| HTTP scanner adapter | Call vendor, validate response, timeouts, translate errors | Decide whether an instructor has publishing permission |
| File adapter | Store bytes, generate/validate keys, checksums, cleanup | Decide which courses may hold materials |
| PostgreSQL adapter | Transactions, SQL, constraints, mapping, atomic outbox | Throw ORM entities/raw SQL exceptions into domain |
| Queue adapter/relay | Serialize events, publish, ACK, retries, and delivery policy | Mutate domain state without going through the corresponding use case |
| Composition root | Initialize pools, clients, config, adapters, DI, lifecycle | Contain course enrollment/publishing policies |

Not every responsibility requires its own class. In a small codebase, a mapper can be a function inside an adapter; however, the **reason to change** must still sit on the right side.

## 5. Designing application contracts before choosing technology

First, write input/output contracts **without importing infrastructure libraries**.

### 5.1. Command and result DTOs

```ts
// application/PublishCourseMaterial.ts
export type ActorContext = Readonly<{
  actorId: string;
  tenantId: string;
}>;

export type PublishMaterialCommand = Readonly<{
  actor: ActorContext;
  courseId: string;
  displayName: string;
  mediaType: string;
  bytes: Uint8Array;        // Example for small, bounded files.
  idempotencyKey: string;
}>;

export type PublishMaterialResult =
  | Readonly<{ kind: "published"; materialId: string }>
  | Readonly<{ kind: "already_published"; materialId: string }>
  | Readonly<{ kind: "idempotency_conflict" }>
  | Readonly<{ kind: "forbidden" }>
  | Readonly<{ kind: "content_rejected" }>;

export interface PublishMaterialInput {
  execute(command: PublishMaterialCommand):
    Promise<PublishMaterialResult>;
}
```

The command contains only facts the use case needs. `bytes` is a binary copy/value already bounded by the inbound upload adapter. It is **not** `Express.Multer.File`, `Request`, `FormData`, or a framework-specific stream.

In a larger deployment, a neutral stream port can avoid buffering entire files in RAM; Section 17 discusses that trade-off separately.

### 5.2. Business-capability-oriented output ports

```ts
// application/ports/MaterialPorts.ts
export interface CourseAccess {
  canPublishMaterial(input: Readonly<{
    actorId: string;
    tenantId: string;
    courseId: string;
  }>): Promise<boolean>;
}

export interface ContentScanner {
  inspect(input: Readonly<{
    bytes: Uint8Array;
    mediaType: string;
  }>): Promise<"allowed" | "blocked">;
}

export type StoredObject = Readonly<{
  key: string;             // Internal key, not a local path.
  byteCount: number;
  sha256: string;
}>;

export interface BinaryObjectStore {
  put(input: Readonly<{
    tenantId: string;
    objectId: string;
    bytes: Uint8Array;
    mediaType: string;
  }>): Promise<StoredObject>;

  // Used only by cleanup routines after verifying references.
  deleteIfExists(key: string): Promise<void>;
}

export type MaterialCommitInput = Readonly<{
  tenantId: string;
  actorId: string;
  courseId: string;
  materialId: string;
  displayName: string;
  mediaType: string;
  object: StoredObject;
  idempotencyKey: string;
  payloadFingerprint: string;
  occurredAtIso: string;
}>;

export type MaterialCommitResult =
  | Readonly<{ kind: "created"; materialId: string }>
  | Readonly<{ kind: "duplicate"; materialId: string }>
  | Readonly<{ kind: "conflict" }>;

export interface MaterialCommit {
  // Persist material and outbox atomically in the SAME transaction.
  commitWithOutbox(
    input: MaterialCommitInput
  ): Promise<MaterialCommitResult>;
}

export interface MaterialIdSource {
  next(): string;
}

export interface Clock {
  nowIso(): string;
}

export interface Fingerprint {
  ofCommand(input: Readonly<{
    courseId: string;
    bytes: Uint8Array;
    displayName: string;
    mediaType: string;
  }>): string;
}
```

**Why are there no `HttpClientPort.request(url, options)` or `DatabasePort.query(sql)`?** Abstractions too close to SDKs force the application to know URLs, headers, SQL, or schemas. The ports above describe **what the application needs achieved**, keeping technology changes inside adapters.

`MaterialCommit` owns a specific contract: **the material record and outbox must commit together**. How transactions are implemented can change from one SQL library to another without the use case ever knowing `BEGIN/COMMIT` syntax.

### 5.3. Error contracts also belong to the boundary

Technical errors must not masquerade as business outcomes. Neutral errors can be defined:

```ts
// application/errors.ts
export class ExternalDependencyUnavailable extends Error {
  constructor(readonly dependency: string) {
    super("EXTERNAL_DEPENDENCY_UNAVAILABLE");
  }
}

export class ObjectStorageFailed extends Error {
  constructor() {
    super("OBJECT_STORAGE_FAILED");
  }
}

export class MaterialPersistenceFailed extends Error {
  constructor() {
    super("MATERIAL_PERSISTENCE_FAILED");
  }
}
```

The application/adapter can choose result unions over exceptions as long as **scanner blocked the file** is distinguished from **scanner did not respond**. Error types crossing the port must never import `AxiosError`, `PrismaClientKnownRequestError`, or `KafkaJSConnectionError`.

## 6. Use case orchestrates without performing I/O itself

An illustrative implementation for small files:

```ts
// application/PublishCourseMaterial.ts
import type {
  CourseAccess, ContentScanner, BinaryObjectStore,
  MaterialCommit, Clock, MaterialIdSource, Fingerprint
} from "./ports/MaterialPorts";

export class PublishCourseMaterial implements PublishMaterialInput {
  constructor(
    private readonly access: CourseAccess,
    private readonly scanner: ContentScanner,
    private readonly objects: BinaryObjectStore,
    private readonly materials: MaterialCommit,
    private readonly ids: MaterialIdSource,
    private readonly clock: Clock,
    private readonly fingerprint: Fingerprint
  ) {}

  async execute(
    cmd: PublishMaterialCommand
  ): Promise<PublishMaterialResult> {
    if (!cmd.actor.actorId.trim() ||
        !cmd.actor.tenantId.trim() ||
        !cmd.courseId.trim() ||
        !cmd.displayName.trim() ||
        !cmd.idempotencyKey.trim()) {
      throw new Error("INVALID_PUBLISH_COMMAND");
    }

    if (cmd.mediaType !== "application/pdf" ||
        cmd.bytes.length === 0 ||
        cmd.bytes.length > 5 * 1024 * 1024) {
      throw new Error("INVALID_MATERIAL_DATA");
    }

    const allowed = await this.access.canPublishMaterial({
      actorId: cmd.actor.actorId,
      tenantId: cmd.actor.tenantId,
      courseId: cmd.courseId
    });

    if (!allowed) return { kind: "forbidden" };

    const verdict = await this.scanner.inspect({
      bytes: cmd.bytes,
      mediaType: cmd.mediaType
    });
    if (verdict === "blocked") {
      return { kind: "content_rejected" };
    }

    const materialId = this.ids.next();
    const fingerprint = this.fingerprint.ofCommand({
      courseId: cmd.courseId,
      bytes: cmd.bytes,
      displayName: cmd.displayName,
      mediaType: cmd.mediaType
    });

    // File is stored prior to the DB transaction.
    const object = await this.objects.put({
      tenantId: cmd.actor.tenantId,
      objectId: materialId,
      bytes: cmd.bytes,
      mediaType: cmd.mediaType
    });

    // May create an orphan file if commit fails; see Section 12.
    const committed = await this.materials.commitWithOutbox({
      tenantId: cmd.actor.tenantId,
      actorId: cmd.actor.actorId,
      courseId: cmd.courseId,
      materialId,
      displayName: cmd.displayName,
      mediaType: cmd.mediaType,
      object,
      idempotencyKey: cmd.idempotencyKey,
      payloadFingerprint: fingerprint,
      occurredAtIso: this.clock.nowIso()
    });

    switch (committed.kind) {
      case "created":
        return { kind: "published", materialId: committed.materialId };
      case "duplicate":
        return {
          kind: "already_published",
          materialId: committed.materialId
        };
      case "conflict":
        return { kind: "idempotency_conflict" };
    }
  }
}
```

Design highlights:

1. The use case imports only **application-owned interfaces**.
2. A scanner block is a business outcome; a scanner network failure is a technical error.
3. IDs and clock are injected, enabling deterministic tests.
4. File storage paths, SQL drivers, and broker SDKs **never appear**.
5. Database/outbox writes sit behind a port with transactional semantics.
6. **Never call the broker directly** at the end of the use case, because events are easily lost between DB commit and publish.

**Scope note:** This code only illustrates separation mechanisms. Production needs real PDF signature/format verification, up-to-date publishing permissions, size enforcement right in the upload middleware, trusted time sources, protection against invalid retries, and an orphan-file deletion policy.

### 6.1. Why not delete the file in every `catch`?

There is a case where the database **committed successfully**, yet the client lost its connection before receiving the ACK. If the use case catches the exception and deletes the file immediately, committed metadata may point to a file that was just deleted.

Therefore, do not write:

```ts
// DANGEROUS: commit outcome may be uncertain.
try {
  await materials.commitWithOutbox(input);
} catch {
  await objects.deleteIfExists(object.key);
  throw new Error("FAILED");
}
```

A safer solution is **checked reconciliation/garbage collection**: mark uploaded files as candidates, then after a grace period verify the DB holds no corresponding reference or idempotency operation before deleting. For errors confirmed as definite rollbacks, early cleanup is possible, provided the contract distinguishes **known rollback** from **commit outcome unknown**.

### 6.2. Content scanners can expose user data

Sending bytes to a vendor transfers data externally. Product contracts, privacy, and data-handling requirements may mandate an internal scanner or scanning only hashes/metadata if the vendor supports it. **Ports do not automatically solve data governance**; adapter choices must comply with security and storage policies.

## 7. Inbound HTTP controllers differ from outbound HTTP clients

Both use HTTP, yet play opposite roles:

- **Inbound HTTP controller** receives requests from the instructor, maps `principal -> command`, and calls the input port.
- **Outbound HTTP client adapter** is called indirectly by the use case via `ContentScanner` to inspect bytes.

Do not confuse "returning an HTTP response" with outbound integration. Classify by **who initiates the use case** and **which port is implemented**.

### 7.1. HTTP controller only translates transport

```ts
// adapters/http/publishRoute.ts — illustrative form
type AuthenticatedPrincipal = Readonly<{
  subject: string;
  tenantId: string;
}>;

type UploadedFile = Readonly<{
  data: Uint8Array;
  originalName: string;
  mediaType: string;
}>;

type HttpRequest = {
  params: { courseId?: unknown };
  headers: { idempotencyKey?: unknown };
  principal?: AuthenticatedPrincipal;
  file?: UploadedFile;
};

type HttpResponse = {
  status(code: number): {
    json(value: unknown): void;
  };
};

function parseText(value: unknown, max: number): string | null {
  if (typeof value !== "string") return null;
  const normalized = value.trim();
  return normalized && normalized.length <= max
    ? normalized : null;
}

export function makePublishRoute(useCase: PublishMaterialInput) {
  return async (req: HttpRequest, res: HttpResponse): Promise<void> => {
    if (!req.principal) {
      res.status(401).json({ error: "UNAUTHENTICATED" });
      return;
    }

    const courseId = parseText(req.params.courseId, 80);
    const key = parseText(req.headers.idempotencyKey, 120);
    const file = req.file;

    if (!courseId || !key || !file ||
        file.data.length === 0 ||
        file.data.length > 5 * 1024 * 1024) {
      res.status(400).json({ error: "INVALID_UPLOAD" });
      return;
    }

    const command: PublishMaterialCommand = {
      actor: {
        actorId: req.principal.subject,
        tenantId: req.principal.tenantId
      },
      courseId,
      displayName: file.originalName,
      mediaType: file.mediaType,
      bytes: file.data,
      idempotencyKey: key
    };

    try {
      const result = await useCase.execute(command);
      switch (result.kind) {
        case "published":
          res.status(201).json({ material_id: result.materialId });
          return;
        case "already_published":
          res.status(200).json({ material_id: result.materialId });
          return;
        case "idempotency_conflict":
          res.status(409).json({ error: result.kind });
          return;
        case "forbidden":
          res.status(403).json({ error: result.kind });
          return;
        case "content_rejected":
          res.status(422).json({ error: result.kind });
          return;
      }
    } catch {
      // Production error handler classifies timeout/DB/file errors.
      res.status(503).json({ error: "SERVICE_UNAVAILABLE" });
    }
  };
}
```

The example uses custom transport types to focus on mapping. Middleware must enforce size limits **while streaming multipart input**, not only after allocating all RAM. `principal` must come from verified authentication middleware, never extracting actor/tenant from the request body.

`originalName` is user-supplied metadata and **must never be used directly to construct a file storage path**. `mediaType` is also untrusted; the adapter/pipeline should verify actual file signatures and content. If production supports Unicode filenames, normalize and constrain them for display to prevent control characters and `Content-Disposition` injection.

## 8. Outbound HTTP client: isolating endpoints, tokens, and protocols

Suppose a scanner vendor accepts PDF bytes over HTTPS:

- Request: `POST /scan` with content type and bearer credential.
- Valid responses: HTTP 200, JSON `{"verdict":"ALLOW"}` or `{"verdict":"BLOCK"}`.
- Timeout, 429, 503, malformed body schema: technical error, not a verdict.

The application only knows `ContentScanner.inspect(...)`.

### 8.1. Illustrative HTTP adapter

```ts
// adapters/http-client/RemoteContentScanner.ts
import type { ContentScanner } from "../../application/ports/MaterialPorts";
import { ExternalDependencyUnavailable } from "../../application/errors";

export class RemoteContentScanner implements ContentScanner {
  constructor(
    private readonly endpoint: string, // trusted config, never from user
    private readonly apiToken: string,
    private readonly timeoutMs: number
  ) {}

  async inspect(input: {
    bytes: Uint8Array;
    mediaType: string;
  }): Promise<"allowed" | "blocked"> {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), this.timeoutMs);

    try {
      const response = await fetch(this.endpoint, {
        method: "POST",
        headers: {
          Authorization: "Bearer " + this.apiToken,
          "Content-Type": input.mediaType
        },
        body: Buffer.from(input.bytes),
        redirect: "error",
        signal: controller.signal
      });

      if (response.status !== 200) {
        throw new ExternalDependencyUnavailable("content-scanner");
      }

      const body: unknown = await response.json();
      if (body === null || typeof body !== "object" ||
          !("verdict" in body)) {
        throw new ExternalDependencyUnavailable("content-scanner");
      }

      const verdict = (body as { verdict?: unknown }).verdict;
      if (verdict === "ALLOW") return "allowed";
      if (verdict === "BLOCK") return "blocked";

      throw new ExternalDependencyUnavailable("content-scanner");
    } catch {
      // Never return AxiosError/FetchError or vendor response body.
      throw new ExternalDependencyUnavailable("content-scanner");
    } finally {
      clearTimeout(timer);
    }
  }
}
```

This example uses `fetch` and `Buffer` in a supporting Node.js runtime. If switching to Axios/undici or an SDK, only the adapter changes. The application contract stays untouched.

**What production still requires:** host allowlisting, valid HTTPS/TLS, response size caps, secret redaction in logs, retry policy for transient failures, latency metrics, a circuit breaker if needed, and detection of vendor schema drift. Never pass a user-supplied URL directly to the client; that can create **SSRF**.

### 8.2. Timeout means "indeterminate," not "safe"

If the scanner times out, the material **has no allow verdict yet**. The use case must not publish the material anyway. It can return 503 and let the user retry, or accept the material into a quarantine zone and scan asynchronously per a designed workflow.

Conversely, if the scanner returns a valid `BLOCK`, that is a rejected outcome. Never conflate the two cases just to reduce branches.

### 8.3. Retries and idempotency for external HTTP

Reading via GET and sending bytes via POST have different semantics. Never retry every request blindly; that can inflate costs, duplicate processing, or cause request storms. For a scanner designed to be pure and idempotent, bounded retries with backoff/jitter can make sense, after verifying the vendor's contract.

Retries belong in the **adapter or an outer resilience decorator**, without forcing domain policy to know HTTP 429, proxy statuses, or DNS errors.

### 8.4. HTTP adapters must validate responses at runtime

TypeScript type assertions do not validate JSON arriving over the network:

```ts
// INSUFFICIENT:
const body = await response.json() as VendorScanResponse;
```

The adapter must verify required fields, enums, size bounds, versions, and error mappings. If the vendor renames `ALLOW` to `CLEAN` without the adapter knowing, raise a **protocol/compatibility error**, never defaulting it to `BLOCK` or `ALLOW`.

## 9. File adapter: from binary objects to directories or object storage

The application wants to "store an object," not "open a file handle at `C:\...` and call `fs.writeFile`."

### 9.1. Neutral file storage contract

`BinaryObjectStore.put` takes tenant, ID, and bytes, and returns:

- `key`: opaque identifier of the object in the store.
- `byteCount`: number of bytes stored.
- `sha256`: fingerprint for content verification.

Never return a local absolute path to the use case or API. If local disk is replaced by cloud object storage, the same internal key can be mapped by the adapter to a different bucket/object key.

### 9.2. Illustrative local filesystem adapter

```ts
// adapters/file/LocalBinaryObjectStore.ts
import { createHash, randomUUID } from "node:crypto";
import { mkdir, rename, unlink, writeFile } from "node:fs/promises";
import { join } from "node:path";
import type {
  BinaryObjectStore, StoredObject
} from "../../application/ports/MaterialPorts";
import { ObjectStorageFailed } from "../../application/errors";

function safePart(value: string): string {
  if (!/^[a-zA-Z0-9-]{1,100}$/.test(value)) {
    throw new ObjectStorageFailed();
  }
  return value;
}

export class LocalBinaryObjectStore implements BinaryObjectStore {
  constructor(private readonly root: string) {}

  async put(input: {
    tenantId: string;
    objectId: string;
    bytes: Uint8Array;
    mediaType: string;
  }): Promise<StoredObject> {
    const tenant = safePart(input.tenantId);
    const id = safePart(input.objectId);
    const directory = join(this.root, tenant);
    const key = tenant + "/" + id + ".bin";
    const target = join(directory, id + ".bin");
    const staging = join(directory, ".tmp-" + randomUUID());

    try {
      await mkdir(directory, { recursive: true });
      await writeFile(staging, input.bytes, {
        flag: "wx", mode: 0o600
      });

      // Same filesystem: atomic visibility once rename succeeds.
      await rename(staging, target);

      return {
        key,
        byteCount: input.bytes.byteLength,
        sha256: createHash("sha256")
          .update(input.bytes).digest("hex")
      };
    } catch {
      await unlink(staging).catch(() => undefined);
      throw new ObjectStorageFailed();
    }
  }

  async deleteIfExists(key: string): Promise<void> {
    // In real code, parse key with a strict schema and verify
    // caller authority/origin; never accept arbitrary paths.
    const parts = key.split("/");
    if (parts.length !== 2 ||
        !parts[1].endsWith(".bin")) {
      throw new ObjectStorageFailed();
    }

    const tenant = safePart(parts[0]);
    const id = safePart(parts[1].slice(0, -4));
    const file = join(this.root, tenant, id + ".bin");

    try {
      await unlink(file);
    } catch (error) {
      if ((error as { code?: string }).code !== "ENOENT") {
        throw new ObjectStorageFailed();
      }
    }
  }
}
```

This code demonstrates **safe keys, staging files, error mapping, and checksums**, not a complete production implementation. Points that must be completed before real operation:

- `rename` within one filesystem can provide **atomic visibility**, yet does not by itself guarantee data survives a power-loss crash. If strong durability is required, `fsync` the file/directory per platform semantics or use an object store with a durability contract.
- On some operating systems, `rename` may **overwrite the destination** if it already exists. Use create-if-absent semantics or conditional puts to prevent collisions; random IDs only lower probability, they do not replace an invariant.
- The local root must be a **system-controlled** configured directory, never under a public web root if materials require authorization.
- Guard against symlink/hardlink traversal and set proper filesystem permissions; a regex check on keys alone is insufficient if an attacker controls disk layout.
- Implement quotas, file cleanup, backups, retention, versioning, encryption at rest, and access controls as required.
- The original filename is display metadata only; never use it as a path.
- `sha256` checks byte integrity; it **does not** replace digital signatures or determine malicious content.

### 9.3. Why not use the user's filename?

An upload named:

```text
../../config/production-secrets.json
```

If concatenated directly into a filesystem path, an attacker could attempt to write outside the storage directory. Unicode, OS-specific separators, and symlinks complicate matters further.

The right approach: generate `materialId` internally, use a validated internal key, and store the display name separately in the database. Issue signed download URLs or stream bytes through an authorized controller without exposing local filesystem paths.

### 9.4. Replacing local disk with object storage

A cloud adapter can implement the exact same port:

```ts
export class CloudBinaryObjectStore implements BinaryObjectStore {
  constructor(private readonly client: CloudBlobClient) {}

  async put(input: {
    tenantId: string;
    objectId: string;
    bytes: Uint8Array;
    mediaType: string;
  }): Promise<StoredObject> {
    // Pseudocode example: conditional put, checksum, encryption.
    // Never return SDK responses to the application.
    throw new Error("Adapter implementation specific");
  }

  async deleteIfExists(key: string): Promise<void> {
    throw new Error("Adapter implementation specific");
  }
}
```

The application still knows only `BinaryObjectStore`; only the adapter and composition root change. However, **port semantics** must be preserved: when `put` resolves, read-after-write guarantees, non-overwrite conditions, errors, and durability. You cannot swap cloud providers and assume the contract holds if consistency characteristics differ.

## 10. Database adapter: hiding drivers, pools, transactions, and schemas

The application needs to **persist the material and outbox in a single transaction**. It does not need to know whether the SQL driver uses `pg.Pool`, an ORM unit-of-work, or `BEGIN`. A database adapter must:

- Manage connection acquisition/release.
- Begin, commit, and roll back transactions.
- Parameterize SQL statements.
- Enforce constraints and idempotency.
- Map DB rows/errors back to the contract.
- Never return connection handles or ORM proxies to the use case.

### 10.1. Illustrative schema

```sql
CREATE TABLE course_materials (
  tenant_id TEXT NOT NULL,
  material_id TEXT NOT NULL,
  course_id TEXT NOT NULL,
  created_by_actor_id TEXT NOT NULL,
  display_name TEXT NOT NULL,
  media_type TEXT NOT NULL,
  storage_key TEXT NOT NULL,
  content_sha256 CHAR(64) NOT NULL,
  byte_count INTEGER NOT NULL CHECK (byte_count > 0),
  idempotency_key TEXT NOT NULL,
  payload_fingerprint TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL,
  PRIMARY KEY (tenant_id, material_id),
  UNIQUE (tenant_id, created_by_actor_id, idempotency_key)
);

CREATE TABLE outbox_events (
  event_id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  event_type TEXT NOT NULL,
  aggregate_id TEXT NOT NULL,
  payload_json JSONB NOT NULL,
  created_at TIMESTAMPTZ NOT NULL,
  published_at TIMESTAMPTZ NULL
);
```

This is an illustrative schema. Real systems need tenant-aware foreign keys to Course/Actor, indexes for the relay, retention, partitioning at high load, and data-access constraints. `storage_key` is an opaque reference, not an absolute path.

### 10.2. Atomic commit and outbox

An illustrative SQL transaction:

```sql
BEGIN;

INSERT INTO course_materials (
  tenant_id, material_id, course_id, created_by_actor_id,
  display_name, media_type, storage_key, content_sha256,
  byte_count, idempotency_key, payload_fingerprint, created_at
)
VALUES (
  $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12
)
ON CONFLICT (tenant_id, created_by_actor_id, idempotency_key)
DO NOTHING
RETURNING material_id;

-- Only when the INSERT above creates a new row:
INSERT INTO outbox_events (
  event_id, tenant_id, event_type, aggregate_id,
  payload_json, created_at
)
VALUES (
  $13, $1, 'CourseMaterialPublished', $2,
  $14::jsonb, $12
);

COMMIT;
```

**Check `RETURNING`**: if nothing was inserted due to an idempotency conflict, the adapter must read the existing record and compare `payload_fingerprint`: same payload -> return `duplicate` + existing ID, different payload -> `conflict`. Never insert another outbox row for a duplicate.

If two transactions race on the same key, the **unique constraint is the final line of defense**; you may need to wait for the conflicting transaction, retry, or handle unique violations per isolation level. Never rely solely on a pre-INSERT `SELECT` check.

### 10.3. Transaction runner hides connection lifecycle

```ts
// adapters/postgres/TransactionRunner.ts — pseudocode
type SqlClient = {
  query(sql: string, params?: readonly unknown[]):
    Promise<{ rows: unknown[]; rowCount: number }>;
  release(): void;
};

type SqlPool = {
  connect(): Promise<SqlClient>;
};

export class PostgresTransactionRunner {
  constructor(private readonly pool: SqlPool) {}

  async run<T>(
    work: (client: SqlClient) => Promise<T>
  ): Promise<T> {
    const client = await this.pool.connect();
    try {
      await client.query("BEGIN");
      const result = await work(client);
      await client.query("COMMIT");
      return result; // resolves only after COMMIT.
    } catch (error) {
      try {
        await client.query("ROLLBACK");
      } catch {
        // Safe technical log: connection may already be lost.
      }
      throw error;
    } finally {
      client.release();
    }
  }
}
```

The code underscores the key point: **the Promise resolves only after commit**. When a network failure occurs right at `COMMIT`, the transaction outcome may be **indeterminate**. A `ROLLBACK` after a `COMMIT` error does not guarantee a committed transaction rolled back; idempotency/reconciliation must be used.

A production runner also needs isolation controls, timeouts, deadlock retries, cancellation, connection health, credential rotation, and telemetry. With PostgreSQL, prefer a battle-tested library/driver transaction primitive over inventing a complex custom runner.

### 10.4. Repository/commit adapter implements the port

```ts
// adapters/postgres/PostgresMaterialCommit.ts — pseudocode
export class PostgresMaterialCommit implements MaterialCommit {
  constructor(private readonly tx: PostgresTransactionRunner) {}

  async commitWithOutbox(
    input: MaterialCommitInput
  ): Promise<MaterialCommitResult> {
    return this.tx.run(async (client) => {
      // 1. INSERT material with unique idempotency key.
      // 2. If inserted: INSERT outbox event in same transaction.
      // 3. If duplicate key: read existing row and compare fingerprint.
      // 4. Map created / duplicate / conflict.
      // 5. Never publish directly to broker inside this transaction.
      throw new Error("SQL implementation omitted for clarity");
    });
  }
}
```

In the real implementation, `MaterialCommitInput` stays a neutral DTO; SQL syntax, DB error codes, row mapping, and outbox payload versioning live in the adapter. Never let SQL exceptions leak into the domain.

### 10.5. Pool is long-lived infrastructure, not a field of a command

Never create a new connection pool per HTTP request:

```ts
// WRONG:
async function publishRoute(req: Request) {
  const pool = new Pool(/* ... */);
  // ...
}
```

Initialize the pool at bootstrap, inject repository/transaction adapters, acquire connections per operation, and return connections to the pool in `finally`. Size the pool limit based on workload and DB capacity; too many connections can overload the database even when the app appears to "scale."

The use case must never call `pool.connect()` or `client.query()`. It needs a port with transactional semantics, not connection acquisition logic.

## 11. Queue adapter: outbox relay and broker publisher

If a command commits to the database and then calls the broker directly:

```ts
await db.commitMaterialAndMetadata(material);
await kafka.send(event); // process can crash before this line.
```

then metadata may commit while the event is never emitted. Conversely, publishing before commit lets consumers see an event for a material that subsequently rolls back.

A **transactional outbox** handles this better: write the material and event record in the same database transaction; an independent worker reads the outbox and publishes to the broker.

### 11.1. Distinguishing output ports from message envelopes

The application can define a neutral event:

```ts
export type CourseMaterialPublished = Readonly<{
  eventId: string;
  tenantId: string;
  materialId: string;
  courseId: string;
  actorId: string;
  occurredAtIso: string;
  schemaVersion: 1;
}>;

export interface PublishedEventSender {
  publish(event: CourseMaterialPublished): Promise<void>;
}
```

A broker adapter implements `PublishedEventSender`, translating it into topics, routing keys, headers, and serialization. If the app runs its outbox relay strictly in infrastructure, the port can be owned by the relay/application workflow; what matters is **not coupling the core to the broker SDK**.

### 11.2. Outbox relay runtime flow

```mermaid
sequenceDiagram
    autonumber
    participant Use as Publish Use Case
    participant DB as PostgreSQL
    participant Relay as Outbox Relay
    participant Broker as Message Broker
    participant Consumer as Catalog Consumer

    Use->>DB: Transaction: material + outbox
    DB-->>Use: Commit succeeded
    Relay->>DB: Read unpublished events
    DB-->>Relay: Outbox event
    Relay->>Broker: Publish(eventId, payload)
    Broker-->>Relay: Broker ACK
    Relay->>DB: Mark published
    Broker->>Consumer: Deliver event
    Consumer->>Consumer: Deduplicate eventId
```

If the relay publishes successfully and crashes before marking the outbox, it may publish **again** after restart. Therefore, a typical outbox provides **at-least-once delivery**, **not guaranteed exactly-once side effects**. Consumers must be idempotent.

### 11.3. Illustrative queue publisher adapter

```ts
// adapters/queue/BrokerEventSender.ts
import type {
  PublishedEventSender, CourseMaterialPublished
} from "../../application/ports/Events";

interface BrokerClient {
  send(input: {
    destination: string;
    key: string;
    payload: Uint8Array;
  }): Promise<void>;  // Resolves only per broker ACK contract.
}

export class BrokerEventSender implements PublishedEventSender {
  constructor(
    private readonly client: BrokerClient,
    private readonly destination: string
  ) {}

  async publish(event: CourseMaterialPublished): Promise<void> {
    const payload = Buffer.from(JSON.stringify(event), "utf8");

    await this.client.send({
      destination: this.destination,
      key: event.materialId, // example key for per-aggregate ordering.
      payload
    });
  }
}
```

`BrokerClient` is a small adapter-level abstraction; a production implementation must pick proper partition/routing semantics, ACK levels, batching, backpressure, TLS/auth, and message size limits. `publish()` does not mean consumers have finished processing; usually it only means the broker received the message under its acknowledgement policy.

### 11.4. Producers differ from consumers

- **Outbound publisher** is called by a workflow/outbox relay to emit events.
- **Inbound consumer** receives messages from a broker to trigger another use case.

Both may use Kafka/RabbitMQ, yet are classified by **which side initiates the interaction**. Never build a use case taking a raw `KafkaMessage` or `AmqpMessage`; the inbound consumer maps the envelope -> neutral command and must verify origin, schema/version, and deduplication.

### 11.5. Consumer duplicate-processing protection

A consumer can record `processed_event_id` with a unique constraint in the same transaction as its side effect:

```sql
BEGIN;

INSERT INTO processed_events (consumer_name, event_id)
VALUES ($1, $2)
ON CONFLICT DO NOTHING;

-- Only if the INSERT created a row:
-- update read model / trigger appropriate downstream business work.

COMMIT;
```

This pseudocode must check `rowCount` and ensure **dedup + side effect** commit atomically when sharing a DB. For non-DB side effects such as sending emails, use an outbox/idempotency scheme as appropriate. ACK the message only after critical changes have committed/persisted per workflow.

## 12. Boundaries between files, databases, and queues: there is no magic transaction

### 12.1. Failure window table

| Failure point | Possible state | How to handle |
| --- | --- | --- |
| HTTP scanner timeout | No verdict, no file/DB write | Fail closed or quarantine; controlled retry |
| File write fails | No material metadata | Return technical error; clean up temp file |
| File saved, DB clearly rolled back | Possible orphan file | Clean up once verified unreferenced |
| File saved, DB commit outcome unknown | DB may have committed | **Do not delete hastily**; reconcile via key/idempotency |
| DB commit material + outbox succeeds | Metadata and outbox coexist | Relay can resume after restart |
| Broker unavailable | Outbox still unpublished | Relay retries, monitor backlog |
| Broker ACKed then relay crashes | Event may be published twice | Idempotent consumer keyed by `eventId` |
| Consumer updates DB but fails before ACK | Broker redelivers | Deduplicate and ACK safely |
| File deleted accidentally | DB points to missing object | Monitoring/repair/recovery, checksums, and retention |

### 12.2. Orphan objects and reconciliation

Because files are typically written **before** the DB transaction, failed commits can leave unreferenced objects. A cleanup routine can:

1. List objects in candidate state or past a grace period.
2. Check whether the database has a referencing material record or active idempotency operation.
3. Avoid deleting objects still used by an in-flight transaction.
4. Delete only unreferenced objects per retention policy.
5. Emit metrics on orphan counts, cleanup failures, and wasted space.

In multi-node systems, guard against races between cleanup and commits. Use leased staging states, an upload-intent table, and transaction-aware reconciliation; never run an arbitrary scan-and-delete loop that can collide with active uploads.

### 12.3. When stronger consistency is needed

If the requirement is "as soon as the DB commits, the file is guaranteed ready and downloadable," pick storage with suitable durability/read-after-write contracts and commit only after `put` completes under that contract. For even stricter needs, a **staged upload -> validated -> atomic metadata-pointer publish** pattern is easier to control.

If scanning takes a long time, do not hold a database transaction open across the vendor HTTP request. Split the workflow into `UPLOADED/SCANNING/READY/REJECTED` with async workers using outbox/inbox/idempotency. That is a **use case lifecycle policy change**, not merely an adapter swap.

## 13. Distinguishing domain events from transport messages

A domain event expresses a business fact that occurred, e.g., "a material was published." A transport message adds:

- Topic, partition, routing key.
- Broker headers, delivery tag, offset.
- Serialization format.
- Trace context, retry count.
- Producer schema version.

Never put the full broker envelope into a domain event. Adapters translate domain/application events into transport messages, and inbound consumers do the reverse.

### 13.1. Event versioning

```json
{
  "eventId": "evt-123",
  "schemaVersion": 1,
  "type": "CourseMaterialPublished",
  "tenantId": "school-a",
  "materialId": "mat-100",
  "courseId": "clean-101",
  "actorId": "teacher-9",
  "occurredAtIso": "2026-12-10T10:00:00.000Z"
}
```

Schemas/versions are an **integration contract**. When adding or changing fields, design so old and new consumers can coexist during rolling deploys. Never serialize an entire ORM entity or raw HTTP request as a message payload; that leaks data and causes schema changes to propagate widely.

### 13.2. Do not use a queue to dodge transaction failures

Queues help decouple and absorb load, yet **do not eliminate** the need for idempotency, ordering, retries, poison-message handling, or outboxes. If a broker is the source of truth for a workflow, the architecture differs; define data boundaries and consistency guarantees before picking technologies.

## 14. Error management and semantic translation across adapters

### 14.1. Error classification

| Error source | Raw external example | What the inside should see |
| --- | --- | --- |
| HTTP scanner | Network timeout, 503, invalid JSON | `ExternalDependencyUnavailable` |
| Valid scanner returns BLOCK | Verdict `BLOCK` | Business `content_rejected` |
| Local file | `ENOSPC`, `EACCES`, IO timeout | `ObjectStorageFailed` |
| PostgreSQL | Deadlock/connection loss | Normalized persistence error, policy-driven retry |
| PostgreSQL uniqueness | Duplicate idempotency key | `already_published` or `conflict` based on fingerprint |
| Message broker | Broker unavailable | Relay retries, outbox waits |
| Message consumer | Invalid payload schema | Dead-letter/quarantine per policy |
| HTTP input | Missing file, invalid type | 400/422 before use case |
| Authentication | Invalid credentials | 401, do not call use case |
| Authorization | Teacher lacks course permission | `forbidden` -> 403/404 per API policy |

A business error is a meaningful decision from a valid state. An infrastructure error is **being unable to know or complete** the operation. Never turn a database connection failure into "course not found," or a scanner timeout into "malicious file."

### 14.2. Using observable technical errors without leaking secrets

Adapters can write approved technical metadata to structured logs:

- Dependency name.
- Operation ID or correlation ID.
- Retry count.
- Latency and error category.
- A controlled internal identifier.

Never log bearer tokens, raw file bytes, connection strings, SQL params containing personal data, or raw vendor responses that may hold secrets.

The HTTP presenter converts normalized errors into safe status codes and bodies. SDK exception messages must never be returned verbatim to clients.

### 14.3. Distinguishing timeout from cancellation

- **Timeout:** the system waited past its deadline; the outcome on the external system may be unknown.
- **Cancellation:** the caller stopped waiting; the external I/O operation may still continue or have committed.
- **Connection reset:** can happen after the request was already processed.

Never assume every timeout means "nothing was written." For side effects, use idempotency keys, receipt IDs, or status queries to determine outcomes before retrying.

## 15. Retries, circuit breakers, and resource limits

Resilience mechanisms usually live in **adapters or outer decorators**, yet must honor application semantics.

### 15.1. Retries by operation type

| Operation | Retryable? | Conditions |
| --- | --- | --- |
| Idempotent HTTP scanner | Bounded | Vendor contract, backoff, deadline |
| File `put` with conditional key | Yes | Stable key and content fingerprint |
| DB transaction failing due to serialization/deadlock | Yes | Retry entire transaction; avoid external I/O in callback |
| DB commit timeout | No blind retry | Check idempotency/reconciliation |
| Outbox broker publish | Yes | Idempotent consumer, relay manages ACK |
| Sending email | Only with dedup | Provider idempotency/outbox and receipt |

Retry configuration must not rely solely on HTTP status codes or exception classes. You must know whether the operation is idempotent and whether the outcome is certain.

### 15.2. Circuit breakers do not make business decisions

If the scanner service fails repeatedly, a circuit breaker can temporarily stop calling the vendor to avoid overload. It should return a `dependency unavailable` error, never `"allowed"` just to boost availability. Deciding fail-open vs. fail-closed is a **business/security rule**, not an arbitrary choice of an HTTP client SDK.

### 15.3. Backpressure and bulkheads

Large uploads, slow HTTP scans, and limited DB pools can exhaust RAM/connections. Configure:

- Upload size caps and concurrency limits at the inbound adapter.
- HTTP connection pools, timeouts, and response size caps.
- File write concurrency/quotas.
- DB pool max and queue timeouts.
- Outbox batch sizes and broker rate limits.
- Circuit breakers, retries with jitter, and metrics.

Tune numbers against real load. Do not enable 10 retries at every layer: stacked retries amplify request storms.

## 16. Security boundaries: each adapter has its own threat surface

### 16.1. HTTP client: SSRF, TLS, credentials

- Endpoints come from trusted configuration, never user-supplied URLs.
- Restrict redirects and allowed hosts; validate DNS/network policy against the threat model.
- Enforce TLS certificate validation, secret management, and credential rotation.
- Never write tokens to logs/traces.
- Bound response sizes and timeouts.
- Parse JSON at runtime; never trust `as VendorType`.

### 16.2. File adapter: path traversal and access control

- Use opaque storage keys, never original filenames as paths.
- Protect root directories; never serve private materials statically.
- Validate keys and enforce path-traversal/symlink policies.
- Use conditional puts to prevent overwrites and races.
- Enforce file size/quotas, checksums, encryption, backups, and retention.
- Downloads must go through authorization, not rely solely on unguessable keys.

### 16.3. Database adapter: injection, tenant scope, secrets

- Parameterize SQL statements; never concatenate user input into SQL.
- Load connection credentials from secret stores/config, never hardcode.
- Use least-privilege DB roles.
- Enforce tenant scope in all required lookups/updates; use composite FKs or RLS where suitable.
- Define transaction boundaries and unique/check constraints.
- Set query timeouts and pool capacities.

### 16.4. Queue adapter: provenance and deserialization

- Authenticate and authorize with the broker.
- Validate event schemas/versions, message sizes, and source identity.
- Never deserialize arbitrary dangerous objects.
- Enforce dedup, event versioning, and replay controls.
- Configure dead-letter queues with retention and controlled access.
- Omit sensitive data from events when consumers do not need it.

**Minimization applies to both data and privileges:** an adapter should know only the credentials and scopes needed to fulfill its port.

## 17. Large files and streams: avoid loading everything into RAM

The `Uint8Array` example fits small, bounded files only. For large materials, loading entire files into RAM and copying them repeatedly for scanning and storage causes memory pressure.

### 17.1. Neutral streaming port

```ts
export interface BinaryStream {
  // Contract as an async iterator, not an Express request stream.
  chunks(): AsyncIterable<Uint8Array>;
}

export interface StreamingObjectStore {
  put(input: Readonly<{
    tenantId: string;
    objectId: string;
    stream: BinaryStream;
    declaredSize?: number;
  }>): Promise<StoredObject>;
}
```

The port must specify ownership/lifetime:

- Can the stream be read once or replayed?
- Who closes resources on error/cancellation?
- Are total byte counts and checksums verified?
- Does backpressure propagate?
- Can retries re-open the stream from the source?
- Should the scanner read the stream before or concurrently with storage?
- Before scanning finishes, does the object sit in quarantine or is it published?

Do not push `Express.Request` or `pg.Cursor` directly into the domain just to avoid a wrapper. If only one adapter streams, keep streaming in infrastructure and pass a validated upload reference into the application.

### 17.2. Quarantine pipeline

An alternative workflow for large files:

1. Inbound adapter streams the file into a **quarantine object store**.
2. Use case creates a `SCANNING` record.
3. Outbox triggers a scanning worker.
4. Scanner returns a verdict.
5. Worker transitions state to `READY` and emits an event, or `REJECTED` and deletes/retains in quarantine.
6. Users can only download materials in `READY` state.

This model shortens HTTP request duration at the cost of extra lifecycle states, retries, and monitoring. **Adapters provide the mechanism; the use case/domain owns state semantics.**

## 18. Composition root: wiring implementations and managing lifecycles

The composition root is the only place that needs full knowledge of frameworks, drivers, SDKs, and configuration.

```ts
// bootstrap/main.ts — illustrative wiring diagram
const dbPool = createPgPool(databaseConfig);
const transactionRunner = new PostgresTransactionRunner(dbPool);

const scanner: ContentScanner = new RemoteContentScanner(
  scannerConfig.url,
  scannerConfig.token,
  scannerConfig.timeoutMs
);

const objects: BinaryObjectStore =
  new LocalBinaryObjectStore(storageConfig.root);

const commits: MaterialCommit =
  new PostgresMaterialCommit(transactionRunner);

const useCase: PublishMaterialInput = new PublishCourseMaterial(
  new PostgresCourseAccess(transactionRunner),
  scanner,
  objects,
  commits,
  new UuidMaterialIdSource(),
  new SystemClock(),
  new Sha256CommandFingerprint()
);

httpServer.post(
  "/courses/:courseId/materials",
  makePublishRoute(useCase)
);

// During startup/shutdown:
// start health checks, relay worker, graceful shutdown,
// close db pool, stop accepting new uploads.
```

`createPgPool`, `databaseConfig`, `httpServer`, and the concrete implementations in the snippet represent project bootstrap code, not built-in functions or a standalone runnable example.

When switching from local files to cloud storage, bootstrap swaps `LocalBinaryObjectStore` for `CloudBinaryObjectStore`. When changing brokers, the relay swaps `BrokerEventSender`. The use case and domain stay independent if **port semantics** remain intact.

### 18.1. Do not instantiate adapters inside use cases

```ts
// WRONG:
class PublishCourseMaterial {
  private readonly scanner = new RemoteContentScanner(
    process.env.SCANNER_URL!,
    process.env.SCANNER_TOKEN!,
    3000
  );

  private readonly pg = new Pool();
}
```

That creates concrete dependencies from application to infrastructure; unit tests would have to fake `process.env`, the network, and DB clients. Constructor injection makes dependencies explicit, port faking easy, and configuration centralized.

### 18.2. Startup and shutdown belong to infrastructure

- Validate missing configuration before serving requests.
- Initialize pools once and bound connection counts.
- Stop accepting new requests and drain active transactions/uploads per policy.
- Stop the outbox relay and flush messages within a deadline.
- Close HTTP agents, broker producers, and DB pools.
- Never shut down abruptly and lose unacknowledged state; the outbox enables replaying committed events.

Never put framework lifecycle APIs inside domain entities.

## 19. Testing adapters at the right level

### 19.1. Use case unit tests with fake ports

```ts
const calls: string[] = [];

const access: CourseAccess = {
  canPublishMaterial: async () => {
    calls.push("authorize");
    return true;
  }
};

const scanner: ContentScanner = {
  inspect: async () => {
    calls.push("scan");
    return "allowed";
  }
};

const objects: BinaryObjectStore = {
  put: async () => {
    calls.push("store");
    return { key: "school-a/mat-1.bin", byteCount: 8, sha256: "digest" };
  },
  deleteIfExists: async () => {}
};

const materials: MaterialCommit = {
  commitWithOutbox: async () => {
    calls.push("commit");
    return { kind: "created", materialId: "mat-1" };
  }
};

const useCase = new PublishCourseMaterial(
  access, scanner, objects, materials,
  { next: () => "mat-1" },
  { nowIso: () => "2026-12-10T10:00:00.000Z" },
  { ofCommand: () => "fingerprint" }
);

const result = await useCase.execute({
  actor: { actorId: "teacher-9", tenantId: "school-a" },
  courseId: "clean-101",
  displayName: "lesson.pdf",
  mediaType: "application/pdf",
  bytes: new Uint8Array([37, 80, 68, 70, 45, 49, 46, 52]),
  idempotencyKey: "cmd-42"
});

console.assert(result.kind === "published");
console.assert(calls.join(",") === "authorize,scan,store,commit");
```

Fakes prove **orchestration flow and dependency injection**, not real SQL transactions, file durability, or broker ACKs.

### 19.2. HTTP adapter contract tests

Verify using a fake HTTP server or recorded responses:

- HTTP 200 + `ALLOW` -> `allowed`.
- HTTP 200 + `BLOCK` -> `blocked`.
- HTTP 200 + unknown enum or missing JSON field -> protocol error.
- HTTP 429/503, DNS error, TLS failure, timeout -> dependency unavailable.
- Authorization header is sent properly and **never appears in logs**.
- Endpoint comes from trusted config; redirects do not violate host policy.
- Oversized responses are bounded; cancellation leaks no timers or connections.

Do not use the real internet in unit tests; integration tests with a vendor sandbox can be added when needed.

### 19.3. File adapter tests

Using a dedicated test directory, check:

- `put` returns properly formatted key, accurate byte count, and accurate SHA-256.
- Written and read-back bytes match identically.
- Keys/tenants containing path traversal are rejected.
- Original filename does not affect physical paths.
- File-write failures are normalized.
- Existing objects are not overwritten per production contract.
- Staging files are cleaned up on failure.
- Cleanup does not delete objects still referenced by the DB.
- If the contract requires strong durability, test crash/restart behavior in an appropriate environment.

### 19.4. PostgreSQL adapter integration tests

Use a real test database to verify:

- Material and outbox commit together.
- Rollback leaves neither row written.
- Unique idempotency keys hold under concurrency.
- Duplicate with same payload -> returns original material ID, adds no extra event.
- Duplicate with different payload -> conflict.
- Tenant scope is enforced in every query/update.
- Connections are released after both success and failure.
- Unknown commit outcomes do not trigger erroneous object deletion.
- DB constraints and mappings work with the real driver.

### 19.5. Queue adapter/relay tests

- Events have the right schema/version and destination.
- Broker ACKs are interpreted properly.
- Broker outages leave outbox items waiting for retry without dropping events.
- Re-publishing after a crash causes no duplicate side effects in consumers.
- Malformed schema events route to dead-letter/quarantine with observability.
- Consumers handle versions/ordering per contract.
- Relay shutdown and restart resume from the proper offset/outbox state.

### 19.6. Architecture tests

Import rules can be:

```text
domain/**       must not import application/**, adapters/**, SDKs/frameworks
application/**  may import domain/** and its own ports/contracts;
                must not import node:fs, pg, axios, kafka client, Express
adapters/**     may import application ports, domain types when needed,
                and concrete SDKs/drivers
bootstrap/**    wires concrete implementations
```

In TypeScript, `import type` is still a **source dependency**. Check path aliases, generated types, barrel exports, and dependency cycles too.

## 20. Common mistakes

| Mistake | Why it is problematic | How to fix |
| --- | --- | --- |
| Use case imports a concrete HTTP client | Coupled to network protocol/vendor | `ContentScanner` port, HTTP adapter implementation |
| Port named `HttpClient.request(url, config)` | Copies SDK API verbatim into core | Port shaped around business meaning |
| Using uploaded filename as storage path | Path traversal, overwrites, server layout leaks | System-generated opaque key |
| Passing `fs.ReadStream`/`Express.Request` into domain | Framework-specific I/O leaks into inner layer | Neutral binary DTO/stream abstraction |
| Creating a DB pool per request | Connection exhaustion, setup overhead | Long-lived pool in bootstrap |
| Database adapter returns raw ORM models | Domain coupled to schema/tracking | Map -> domain entity/read DTO |
| Scanner timeout returns `allowed` | Bypasses safety check | Fail closed or quarantine |
| Scanner timeout returns `blocked` | Fabricates a business verdict | Clear dependency unavailable error |
| Deleting saved file immediately on DB error | May delete a file already committed in DB | Reconciliation when commit outcome is unknown |
| Writing DB then publishing directly | Crash between steps drops events | Transactional outbox |
| Assuming broker delivers exactly once | Consumers can receive duplicates | Event ID, dedup, and idempotent side effects |
| Retrying every POST operation | Duplicate side effects, request storms | Contract-aware/idempotent/bounded retries |
| Dumping all SDK response fields into DTOs | Leaks technology, security issues, bloated payloads | Whitelist required fields |
| Returning verbatim broker/SQL errors to clients | Leaks secrets and implementation | Error translation at boundary |
| Splitting everything into microservices | Unnecessary latency/ops overhead | Adapters can share a process/monolith |
| Creating endless pass-through mapper classes | Adds complexity with no semantic gain | Keep concise mappers inside adapters when sufficient |

## 21. Controlled implementation workflow

1. **List use cases** and needed behaviors; avoid starting from SDK method names.
2. **Finalize business rules**: who may publish, which file types, what constitutes success.
3. **Define neutral ports** for scanner, file store, commit/outbox, and access control.
4. **Clarify error/consistency contracts**: timeouts, commit unknown, durability, duplicates, retries.
5. **Write use case unit tests with fake ports** before wiring I/O.
6. **Implement the HTTP scanner adapter**, validating responses/schemas and protecting secrets.
7. **Implement the file adapter** with system-generated keys, quotas, cleanup, and content integrity.
8. **Implement the DB adapter** with pools, transactions, constraints, and outbox.
9. **Implement relay/queue publishers**, retries, and consumer deduplication.
10. **Wire at the composition root**, managing health checks, pools, and graceful shutdown.
11. **Run integration/failure tests**: crashes, duplicates, partial failures, tenants, backpressure.
12. **Enable observability** for latency, dependency errors, orphan files, outbox backlog, DLQ.
13. **Evaluate scaling needs**: switch large files to streaming/quarantine, scale DB, or move to cloud storage based on data.
14. **Verify the Dependency Rule** via import rules in CI.

This sequence embodies moving **from business contracts to implementations**, without requiring every project to build every adapter and abstraction on day one. A use case needing only a database should not invent file/queue ports "just in case."

## 22. Practice exercises

### Exercise 1 — Naming the right ports

A `GenerateLearningCertificate` use case needs to load progress from a DB, call a PDF renderer service, store the PDF, and emit an event. Name four output ports by **business capability**. Explain why `AxiosPort`, `FsPort`, or `PgClientPort` are poor names.

### Exercise 2 — Fixing invalid dependencies

Current code:

```ts
class PublishCourseMaterial {
  async execute(req: Express.Request) {
    const scanner = new Axios(/* config */);
    const storage = new S3Client(/* ... */);
    const pool = new Pool(/* ... */);
    // ...
  }
}
```

Extract input DTOs, three output ports, concrete adapters, and a composition root. Sketch the import graph before and after.

### Exercise 3 — Handling timeouts with proper semantics

The scanner returns HTTP 503 or times out. Should the use case treat the material as blocked or allowed? Propose the status/error and how the frontend notifies the user. If switching to asynchronous processing, how do `SCANNING` and `READY` fit in?

### Exercise 4 — File path traversal

A user uploads a file named `../../admin/.env`. Design an object key independent of filename, validation/download authorization checks, and an anti-overwrite test. Why might `path.basename` alone not be enough?

### Exercise 5 — File + DB partial failure

The file was saved, yet the DB transaction timed out at `COMMIT`. State the two possible resulting states. Why must the file not be deleted immediately? Design a reconciliation routine with a grace period, DB reference check, and safe cleanup.

### Exercise 6 — Outbox relay crash

The relay publishes `CourseMaterialPublished` to the broker, receives an ACK, and crashes before marking the outbox as published. Predict what happens after restart. Write how to deduplicate by event ID and ACK the consumer only after side effects commit.

### Exercise 7 — PostgreSQL connection pool

An HTTP handler creates a new pool per request and fails to release the client on exceptions. Describe the impact under load, then design the proper transaction runner and bootstrap. How do you test that connections return to the pool after errors?

### Exercise 8 — Retries and idempotency

A client resends an upload command with the same key after a timeout. Design a unique constraint and fingerprint to distinguish a legitimate retry with the same payload from misuse reusing the key with an altered payload. Explain why a unique constraint matters more than a `SELECT` before `INSERT`.

### Exercise 9 — Large files

The system needs to support 1 GB videos. Propose a streaming port/quarantine workflow that never loads 1 GB into RAM, supporting checksums, cancellation, async scanning, and status notifications. Compare trade-offs with this lesson's `Uint8Array` example.

### Exercise 10 — Testing adapter replacement

Initially files are stored locally. Later the system moves to a cloud object store. List the contract tests that must be re-run to prove semantic equivalence on keys, durability, read-after-write, conditional puts, deletes, and error translation.

### Self-check questions

1. **Should a use case import `fetch`, `fs`, `pg`, or a Kafka SDK?** No; use application-side output ports.
2. **Must a port be named after technology?** No; it should describe the capability the use case needs.
3. **Are HTTP controllers and HTTP clients both outbound?** No; controllers receiving requests are inbound, while vendor clients called by the use case are outbound.
4. **Does a scanner timeout mean the content was blocked?** No; it is an indeterminate inspection error.
5. **Should FileStore return an absolute path?** Not needed; return a safe opaque key.
6. **Does `rename` automatically guarantee durability and non-overwrite on every OS?** No; storage contracts must be verified explicitly.
7. **Is there a single ACID transaction across local files + PostgreSQL + broker?** Not by default; use workflows and compensation/reconciliation.
8. **Does an outbox guarantee exactly-once delivery?** No; it can republish after a crash.
9. **Is it certain nothing was written on a retry after a DB `COMMIT` timeout?** No; idempotency/reconciliation is required.
10. **Should connection pools be created inside use cases?** No; create at bootstrap and manage lifecycle in adapters.
11. **Does `Uint8Array` fit every file size?** No; large files need streaming/quarantine.
12. **Do fake port tests prove SQL constraints?** No; integration tests against a real DB are required.

## 23. Infrastructure adapter review checklist

- **Right-meaning ports?** Application defines needs rather than copying the entire SDK.
- **Dependency Rule upheld?** Domain/application never import frameworks, drivers, or concrete adapters.
- **Safe HTTP clients?** Trusted endpoints, TLS, timeouts, response validation, secret handling.
- **Safe file adapters?** Keys independent of filename, path protection, checksums, and access control.
- **Managed data connections?** Long-lived pools, transactions resolving only after commit, release in `finally`.
- **Transactional outbox?** Material and event record commit together; relay has retries and metrics.
- **Idempotent consumers?** Clear event IDs, versioning/dedup, and side-effect semantics.
- **Planned partial failures?** Orphan cleanup, commit-unknown reconciliation, quarantine if needed.
- **Accurate error semantics?** Business rejections kept distinct from network/storage/DB errors.
- **Bounded retries?** Deadlines, backoff, preventing duplicate side effects.
- **Data security?** Never leak tokens, raw file bytes, SQL params, or internal paths into logs/APIs.
- **Operational readiness?** Metrics for dependency latency, pool saturation, outbox lag, DLQ, orphan counts.
- **Sufficient testing?** Use case unit tests, adapter contracts, DB/broker integration, fault injection, import rules.
- **No overengineering?** Add adapters, mappers, and queues only when genuinely needed.

**Conclusion:** Encapsulating **HTTP clients, file access, queues, and data connections** in adapters is not merely moving libraries into an `infrastructure` folder. Each adapter must **implement a contract the use case needs**, translate data and errors into the inner language, protect credentials/resources, and clarify success semantics. The database adapter owns transactions, the file adapter owns keys/durability, the HTTP adapter owns protocols/timeouts, and the queue adapter owns publish/ACK/retries; the application orchestrates workflows and the domain guards rules. When all source code dependencies point inward toward the core under the **Dependency Rule**, swapping frameworks or vendors never forces rewriting business policies.
