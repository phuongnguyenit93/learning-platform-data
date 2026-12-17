# Reviewing Data Exposure Through Interfaces

A contract-management SaaS platform exposes `GET /documents/{id}`. The engineering team checks tenant permissions and returns documents only when the user is authorized to view them. Following an ORM update, the `Document` object gains three fields: `internalReviewNotes` (internal investigation notes), `storageKey` (private file path), and `signingProviderToken` (an integration token). The controller still serializes the entity directly as JSON; all three new fields appear in responses without any change to document-read policies. Elsewhere, a CSV export checks document ownership properly yet includes personal emails not approved for sharing. The incident happened not because login was missing, but because **the public interface exposed more data than authorized for its purpose**.

This is the challenge of **reviewing data exposure through interfaces**: examining all sensitive data and capabilities that can leak whenever one component exchanges data with another—even on valid requests—across success outputs, errors, metadata, caches, events, logs, download links, and indirect channels. An interface protected by authentication and object-level authorization can still expose sensitive fields, cross-tenant data, or tokens usable to reach additional assets.

Within the **Encapsulation** chapter, a key principle is **never letting internal state details and privileged capabilities escape ownership boundaries accidentally**. Data-owning components must provide **intentional output contracts**, while consumers receive only the minimal content needed for permitted functions. This lesson situates interface reviews within **Secure Design Principles**: least privilege, secure defaults, defense in depth, fail secure, complete mediation, trust boundaries, attack surface reduction, and pre-deployment architectural decisions.

After this lesson, readers will be able to:

1. Identify interfaces and data flows at risk of leaking information.
2. Classify data, pinpoint trust-boundary crossings, and identify observers.
3. Review permissions across **objects, fields, aggregations, and actions**.
4. Design restricted DTOs/views and output projections instead of serializing internal entities.
5. Analyze leaks through REST, GraphQL, events, logs, search, caches, file exports, pre-signed URLs, and plugins.
6. Write negative tests and review checklists proving responses stay within permission scope.
7. Document decisions, trade-offs, and residual risks in ADRs.

## 1. What Is Data Exposure in the Context of Interfaces?

**Data exposure** occurs when data—or information inferred from data—becomes observable, copyable, usable, or guessable by a principal **outside intended or authorized scope**. Not every data transmission is an incident: an API returning a document's title to its owner is legitimate. The problem arises when **recipient, content, and purpose mismatch policy**.

An **interface** is any boundary where information or capabilities cross between components. Examples include:

- REST/GraphQL/gRPC/WebSocket APIs.
- Data transfer objects (DTOs), serializers, model mappers, or SDKs.
- Events, commands, webhooks, message queues, and CDC streams.
- Database view/query interfaces, search APIs, caches, and CDNs.
- File exports, attachments, presigned URLs, or download endpoints.
- Plugin capability APIs, browser-extension message bridges, IPC.
- Logs, traces, metric labels, crash reports, debug interfaces, and support tools.
- Functions/libraries returning references to internal objects or secrets.
- Operational/configuration APIs, metadata, and error responses.

Therefore, **"public APIs" do not define the limit of a review**. If a worker publishes events containing tokens to a topic with multiple subscribers, that topic is also an interface requiring review.

### 1.1. Three Main Exposure Patterns

| Exposure Type | Example | Why Review Is Needed |
|---|---|---|
| **Direct** | JSON returns `passwordHash`, `bankAccount`, `internalNotes`. | Caller reads content outside the response contract. |
| **Indirect** | Response reveals "document exists," counts, timestamps, lengths, or error differences. | Attackers infer metadata, state, or existence of resources. |
| **Capability exposure** | API returns bearer tokens, presigned URLs, or raw storage clients. | Returned data lets callers access extra assets/actions beyond original intent. |

Some exposures are not severe secret losses—for instance, a public display name already published by its owner. **Risk severity depends on the data, the recipient, linkability, and impact**, not merely whether a field name sounds "sensitive."

## 2. Encapsulation as a Data-Protection Layer at Interfaces

Encapsulation organizes state and operations under an accountable owner, restricting arbitrary access through defined interfaces. In exposure reviews, the question is not just **whether a field is private**, but:

- Who owns the value and decides whether that field may leave the component?
- **Which representation** does the caller need, and at what granularity?
- Is data **filtered and transformed per policy** before transmission?
- Can another path fetch raw entities, raw events, or mutable objects bypassing projections?
- Can a schema/ORM change automatically leak out of the interface?

An object with private fields whose `toJSON()` dumps all internal state still leaks data. A repository with safe getters that also hands `adminDb.query()` to consumers lets limits be bypassed. **Encapsulation works when outputs are enforced at trust boundaries and no direct out-of-scope read paths exist.**

### 2.1. Valid Interfaces Can Still Over-Expose

Consider a user authorized to read document D:

- **Object authorization:** may they read document D?
- **Field authorization:** may they read `content`, `ownerEmail`, `billingCode`, `reviewerNotes`, and `accessPolicy` of D?
- **Purpose limitation:** may the data be exported, sent to vendors, shown in previews, or logged?
- **Output enforcement:** does the API actually emit only permitted fields?

`ALLOW` for `document.read` does not equal `ALLOW` for `document.exportFullWithInternalMetadata`. Clear interfaces reflect those distinctions.

### 2.2. The Goal Is Not "Hide as Much as Possible"

Hiding unneeded data makes sense, yet **hiding information required for functionality** breaks business workflows. Designs need explicit contracts per audience and operation: ordinary viewers, owners, accountants, support staff, sync services, and third parties may require different views. Every difference must be defined and verified.

## 3. Identify Assets and Classify Data Before Reviewing

Before inspecting serializer code, identify critical assets and leak impacts. Classification is an analytical tool, not rigid labels identical across every organization.

| Data Category | Examples | Question Before Emitting Across Interface |
|---|---|---|
| **Public** | Published product names, user guides. | Already cleared for release; any internal data mixed in? |
| **Private business data** | Contracts, invoices, reports, internal pricing. | Which users/tenants/roles may view, export, or share? |
| **Personal information** | Full names, emails, addresses, HR details. | Needed for the operation? Can precision be reduced? |
| **Authentication secrets** | Session cookies, access/refresh tokens, API keys, passwords. | Legitimate reason for this caller to receive it? TTL, scope, storage? |
| **Infrastructure secrets** | Private keys, KMS secrets, DB credentials, signing material. | Can a brokered operation replace returning the secret? |
| **Internal security metadata** | ACLs, risk scores, policy internals, audit flags. | Could it help attackers evade controls or disclose grant holders? |
| **Linkable metadata** | Object keys, `userId`, correlation IDs, event timestamps. | Becomes sensitive when correlated with other resources? |
| **Inference data** | Counts, existence flags, histograms, search snippets. | Reveals a restricted event or forbidden resource? |

### 3.1. Classify by Context and Recipient

A work email may appear in an internal directory yet must not be sent to an external vendor analytics tool. An object ID may be safe to show to its owner yet dangerous inside an unauthenticated download URL. **Classification never replaces contextual authorization.**

### 3.2. Define Minimal Data Scopes

For each use case, list **genuinely needed fields**. For example, a document list screen:

- Needs: display ID, `title`, `updatedAt`, permitted status.
- May need depending on feature: `ownerDisplayName`, current user's permission.
- Typically does not need: `documentBody`, `internalReviewNotes`, secret tokens, raw `storageKey`, full access control lists.

A list API returning full entities "so the frontend can pick fields" expands the attack surface and increases leak risk via logging and browser storage.

## 4. Inventory Interfaces and Consumers

**You cannot review what you do not know exists.** Start with a data-flow inventory, not just one service's OpenAPI spec.

| Interface | Producer/Owner | Consumer | Data and Permissions | Risk Hotspots |
|---|---|---|---|---|
| Document REST GET | Document service | Browser, mobile SDK | Document view | Entity serialization, BOLA/BFLA. |
| Search API | Index/search service | Browser, assistant | Results, snippets, counts | Index lacking ACL filtering. |
| GraphQL | GraphQL gateway/resolvers | Web client | Arbitrary queried fields and nested relations | Field-level auth, batching. |
| Export jobs/events | Report API | Queues, workers | Report scope, requester, output | Tokens/user context in messages. |
| Output downloads | Storage/download broker | Browsers, partners | Files, presigned URLs | Leaked URLs and wrong ownership. |
| Customer webhooks | Workflow service | External partners | Customer event payloads | Sending out-of-contract sensitive fields. |
| Logs/traces | APIs, workers, libraries | SREs, observability vendors | Context, errors, request metadata | Tokens, PII in logs/traces. |
| Plugin bridge | Host | Plugins/extensions | Selected document, capabilities | Passing host objects or secrets. |
| Admin/support tools | Backend | Operators | Users, policies, documents | Uncontrolled raw/internal modes. |

### 4.1. Ask About Indirect Consumers

Data returned by an API can persist in browser local storage, crash reporters, analytics SDKs, screenshots, support tickets, or reverse-proxy logs. Events may be read by multiple subscribers; a data lake may ingest an entire topic. **Initial emission points must be reviewed against real consumers and topic/storage read permissions**, not just the primary intended recipient.

### 4.2. Never Exempt Internal APIs from Review

Internal services can be compromised or send buggy requests. Workloads authenticated via mTLS prove channel identity under that model, not permission to receive all PII or secrets of other tenants. Authorize service-to-service calls and minimize returned data.

## 5. Map Trust Boundaries and Outbound Flows from Owners

Diagrams reveal where data leaves control zones. Include arrows for **responses, events, and derived data**, not just requests.

~~~mermaid
flowchart LR
    U["Tenant A user / browser"]
    V["External vendor / integration"]
    subgraph EDGE["Boundary B1: Client → SaaS"]
      API["Document API + response projector"]
      DL["Download broker"]
    end
    subgraph CORE["Boundary B2: App → domain/data"]
      DOC["DocumentAccess owner + policy"]
      DB[("Multi-tenant DB")]
      Q["Export queue"]
      W["Export worker"]
      OUT[("Private object storage")]
    end
    subgraph AUX["Boundary B3: Secondary consumers"]
      SEARCH["Search index"]
      OBS["Logs / tracing"]
      PLUGIN["Plugin broker"]
    end
    U -->|"documentId"| API
    API --> DOC
    DOC --> DB
    DOC -->|"approved view"| API
    API -->|"restricted JSON"| U
    DOC -->|"approved jobId"| Q
    Q --> W
    W --> DB
    W --> OUT
    U --> DL
    DL -->|"authorized file/URL"| U
    DL --> OUT
    DOC -->|"minimized index data"| SEARCH
    API -->|"sanitized telemetry"| OBS
    PLUGIN -->|"scoped read"| DOC
    API -->|"approved webhook payload"| V
~~~

The diagram shows how one document can leak along many edges. **Getting response filtering right on the main API does not prove search, logs, exports, and webhooks are safe**. Inspect direct DB/storage routes, job replays, legacy APIs, and effective IAM privileges; if the diagram depicts intended design, verify it against actual deployment.

### 5.1. Data Boundaries Differ from Process Boundaries

One service can handle both public and private data. One object storage bucket can hold files from many tenants. Trust separation also lives in **access permissions and field/row policies**, not just Docker containers or Kubernetes namespaces.

## 6. Foundational Mistake: Serializing Internal Entities Publicly

ORM models usually carry more fields than any API needs. Returning entities directly **turns internal schemas into unintended public contracts**.

### 6.1. Bad Example

~~~typescript
type DocumentEntity = {
  id: string;
  tenantId: string;
  title: string;
  content: string;
  ownerEmail: string;
  internalReviewNotes: string;
  storageKey: string;
  signingProviderToken: string | null;
};

async function getDocument(req: AuthenticatedRequest) {
  const doc = await documentRepository.findById(req.params.id);
  if (!doc) return { status: 404 };

  await requireDocumentRead(req.principal, doc.id);
  return { status: 200, body: doc }; // Leaks every current and future field.
}
~~~

Even when `requireDocumentRead` verifies object access properly, it does not govern which fields are returned. Adding a column to the entity changes API responses without touching the controller.

### 6.2. Using Intentional Allowlist Projections

~~~typescript
type DocumentReaderView = Readonly<{
  id: string;
  title: string;
  content: string;
  updatedAt: string;
}>;

function toReaderView(
  doc: DocumentEntity & { updatedAt: Date }
): DocumentReaderView {
  return {
    id: doc.id,
    title: doc.title,
    content: doc.content,
    updatedAt: doc.updatedAt.toISOString()
  };
}
~~~

**Field allowlisting** prevents new internal data from appearing automatically in responses. However, projections only restrict fields; you must still verify **the recipient is authorized on the document, content, and emitted fields**. If policy permits reading `title` but not `content`, `toReaderView` above is still too broad.

### 6.3. Separate Views by Action

A clearer option is purpose-built views:

- `DocumentListItem`: `id`, `title`, `updatedAt`, `status`.
- `DocumentPreview`: `id`, `title`, bounded `previewExcerpt`.
- `DocumentContent`: `id`, `content`, allowed metadata.
- `DocumentAdminAudit`: authorized operators only, selected audit fields.
- `DocumentExport`: fields per export policy, not equivalent to full entity.

Never reuse one `InternalDocumentDTO` across all clients merely for convenience. **Each view needs a clear audience, action, data classification, and owner.**

## 7. Two-Dimensional Authorization: Object and Field

Common API flaws arise when **object-level authorization** exists without **property-level authorization**.

### 7.1. A User May Read an Object Without Seeing Every Field

For instance, an employee may view contract details yet must not see payment account numbers or fraud-investigation notes. Decisions must specify **which resource and which field set** may be read.

A policy might return:

~~~json
{
  "effect": "ALLOW",
  "subjectId": "user-a",
  "resourceId": "document-a-17",
  "action": "document.read",
  "allowedFields": ["id", "title", "updatedAt"],
  "policyVersion": "p-42"
}
~~~

This format is illustrative, not a standard. If the response includes `content` or `ownerEmail` outside `allowedFields`, **enforcement failed despite an `ALLOW` decision**.

### 7.2. Projection Contract at the PEP

~~~typescript
const ALLOWED_PUBLIC_FIELDS = new Set(["id", "title", "updatedAt"]);

function projectDocument(
  document: DocumentEntity & { updatedAt: Date },
  decision: {
    effect: "ALLOW" | "DENY" | "INDETERMINATE";
    allowedFields?: readonly string[];
  }
): Record<string, unknown> {
  if (decision.effect !== "ALLOW") {
    throw new Error("READ_NOT_AUTHORIZED");
  }
  if (!decision.allowedFields) {
    throw new Error("MISSING_FIELD_POLICY");
  }

  const fields = decision.allowedFields;
  if (fields.some(field => !ALLOWED_PUBLIC_FIELDS.has(field))) {
    throw new Error("UNSUPPORTED_FIELD_GRANT");
  }

  const source: Record<string, unknown> = {
    id: document.id,
    title: document.title,
    updatedAt: document.updatedAt.toISOString()
  };
  return Object.fromEntries(
    fields.map(field => [field, source[field]])
  );
}
~~~

This example intentionally uses a small public field set. Real systems need explicit output schemas, guard against returning `undefined` or wrong types, handle contextual masking, and ensure decisions come from trusted sources. **Never let clients pass `allowedFields` and treat it as granted permission**.

### 7.3. Field Write Rights Differ from Read Rights

Update APIs face inverse exposure risks: letting callers overwrite `ownerId`, `tenantId`, `isAdmin`, `approvalStatus`, or `storageKey` via mass assignment. An interface with a read DTO should never reuse that same DTO blindly as a write payload.

### 7.4. Metadata Can Require Separate Permissions

Knowing a document's `title` does not automatically grant access to its share list, internal risk score, policy expression, or owner's private email. Review by **business-meaningful fields**, not ORM `private`/`public` variable declarations.

## 8. Output Schemas Are Boundaries, Not Decorative Docs

An API schema (OpenAPI, JSON Schema, protobuf, GraphQL schema) helps only if **coupled to runtime validation/projection** and reviewed on change.

### 8.1. Deny-by-Default Output Validation

Use public schemas configured to accept only explicitly listed fields. For sensitive responses, **never return undeclared extra fields**. Some serializers pass through unknown properties by default; verify your exact configuration.

~~~typescript
const DocumentListItemResponse = schema.object({
  id: schema.string(),
  title: schema.string(),
  updatedAt: schema.string()
}).strict();

async function listDocumentItems(
  principal: VerifiedPrincipal
): Promise<unknown[]> {
  const rows = await documentReader.findVisibleTo(principal);
  return rows.map(row =>
    DocumentListItemResponse.parse({
      id: row.id,
      title: row.title,
      updatedAt: row.updatedAt.toISOString()
    })
  );
}
~~~

This pseudocode illustrates using a schema library. **Schema parsing does not replace row-level permissions**; `findVisibleTo` must enforce row-level authorization and data scoping.

### 8.2. Avoid Serializing Exceptions, Class Instances, and ORM Relations

Returned objects can carry hidden fields via getters, nested relations, lazy loaders, or decorators. A TypeScript type declaring three fields **does not restrict runtime properties** if the controller returns an object holding more fields. Use real serialization tests, not just compile-time type checks.

### 8.3. Versioning Responses

Adding a field to v2 may be valid, yet must not leak new data in v1 or legacy responses merely because a shared entity mapper changed. Each version needs its own field contract and regression tests. **Schema changes must undergo data-classification review** before deployment.

## 9. REST, GraphQL, and gRPC: Different Interfaces Leak Differently

### 9.1. REST: Beyond the JSON Body

Also review:

- Query parameters and path IDs that can leak in logs/browser history.
- JSON bodies, file attachments, headers, cookies, redirect `Location` headers, and error details.
- List vs. detail vs. export APIs: differing actions and scopes.
- HTTP caching: `Cache-Control`, `Vary`, shared proxies/CDNs.
- Legacy APIs, debug endpoints, batch routes, and internal endpoints.
- `HEAD`/`OPTIONS` methods if responses reveal existence or sensitive metadata.

Returning `403` for an unauthorized resource is insufficient if the response embeds the customer name or object `ETag`.

### 9.2. GraphQL: Flexible Field Selection Is Not Field Read Permission

GraphQL lets clients request specific fields, nested relations, and alternative traversal paths. If the schema allows `document.owner.privateEmail` without field-level checks in the resolver, an attacker can traverse relations even if the REST document detail endpoint uses a strict DTO.

Illustrative query:

~~~graphql
query ExploreDocument {
  document(id: "doc-a-17") {
    id
    title
    owner {
      privateEmail
      securityNotes
    }
    sharedWith {
      userId
      accessLevel
    }
  }
}
~~~

**Hiding introspection is not authorization.** Fields omitted from frontend UI can still be queried if backend schemas/resolvers allow them. Every resolver/field needs appropriate authorization; batching/`DataLoader` must preserve subject/tenant context and proper cache keys. Beyond confidentiality, protect against DoS via query depth, complexity, aliases, and pagination.

### 9.3. gRPC/Protobuf: Check Defaults and Compatibility Too

Proto messages carrying internal fields may still be deserialized or forwarded unexpectedly by older clients. Separate internal transport messages from public APIs. Review authentication interceptors, method/resource authorization, metadata/trailers, and status details; **never send internal exceptions or secrets inside gRPC status messages**.

### 9.4. WebSockets and Streaming

A connection authenticated at handshake time is not permanently authorized to subscribe to every topic. Enforce permissions **on channel subscription**, on tenant switch, on sensitive event delivery, and per revocation policy. Multi-record streams should authorize the dataset cleanly; mid-stream errors must never push unauthorized items onward.

## 10. Excessive Data Exposure via Lists, Search, and Aggregations

Content is not the only sensitive data. A search endpoint returning out-of-scope counts or snippets still discloses confidential facts.

For example, user A cannot open document B-93, yet `GET /search?q=merger` returns the filename, keyword match count, and author—exposing the existence of a confidential project.

### 10.1. Enforce Authorization Before Aggregation

For lists, search, and analytics, restrict to records **the caller is permitted to see**, and only then compute counts, groupings, rankings, or snippets. Computing system-wide totals and filtering records afterward still leaks counts and facets.

### 10.2. Inference Channels to Examine

| Channel | Data Potentially Leaked | Control Ideas |
|---|---|---|
| **Counts/facets** | Record counts across sensitive statuses. | Aggregate only over authorized set; bound queries. |
| **Autocomplete** | Customer or contract names outside access. | ACL-filtered index/queries, field allowlists. |
| **Pagination cursors** | Total counts and IDs/order of hidden records. | Cursors omit excess metadata; scope to principal. |
| **Sorting/ranking** | Sensitive ordering and weights. | Never let unauthorized rows directly influence private outputs. |
| **Existence checks** | Whether a secret resource exists. | Policy-chosen 403/404 and content-free responses. |
| **Timing/size** | Timing or length differences from sensitive objects. | Assess per threat model; never promise total side-channel elimination. |

### 10.3. Do Not Over-Absolutize Existence Hiding

In some products, users may know an object exists while lacking permission to view its contents; `403` fits there. For confidential resources, `404` or generic messages reduce disclosure. **Choose explicit policies per data type and audience**, rather than treating every `403` as a defect.

## 11. Error Responses, Exceptions, and Debug Interfaces

Errors are data interfaces. SQL errors can expose table names, queries, and connection strings; HTTP errors can expose internal hosts or resource IDs; stack traces can expose paths, secrets, or user data.

### 11.1. Anti-pattern

~~~typescript
async function handle(req: HttpRequest) {
  try {
    return await exportService.run(req.body);
  } catch (err) {
    return {
      status: 500,
      body: {
        message: String(err),
        stack: err instanceof Error ? err.stack : null,
        request: req.body
      }
    };
  }
}
~~~

If the request body carries tokens, account numbers, or documents, the API both echoes sensitive data to the caller and causes reverse proxies or APMs to capture it.

### 11.2. Public Error Contracts vs. Internal Diagnostics

~~~typescript
type PublicError = {
  code: "INVALID_REQUEST" | "NOT_FOUND" | "TEMPORARY_FAILURE";
  requestId: string;
};

function toPublicError(
  error: unknown,
  requestId: string
): PublicError {
  // Classify error per policy; never expose stack/raw exception.
  const code = classifyPublicError(error);
  return { code, requestId };
}
~~~

Internal logs may need details for troubleshooting, yet still require classification, redaction, access controls, and retention. **`requestId` should be non-sensitive and must never become a key to read unauthorized data**; never embed raw tokens in correlation IDs.

### 11.3. Errors Are Sometimes Deliberate Side Channels

Distinguishing "user does not exist" from "wrong password" can enable user enumeration. Error responses for sensitive resources must match the threat model while keeping internal codes and audits sufficient for operations. Avoid returning one identical error code everywhere if it destroys diagnostics without meaningfully lowering risk.

## 12. Logs, Traces, Metrics, Crash Reports, and Support Tickets

An often-overlooked interface is **observability**. Developers may lock down HTTP responses yet write full requests, JWTs, PII, or tokens into logs shipped to vendors and read by many roles.

### 12.1. Especially Common Leak Sources

- Logging `Authorization` headers, `Cookie`, `Set-Cookie`, bearer tokens, and refresh tokens.
- Recording full request/response bodies containing PII or document content.
- Trace attributes capturing query strings, SQL parameters, or sensitive form data.
- Error stacks capturing secret environment variables or credential-bearing URL queries.
- Metric labels containing user emails, `invoiceId`, or tokens—inflating cardinality and leaking metadata.
- Crash dumps or support bundles capturing sensitive memory.
- Support screenshots/tickets containing another tenant's account details.

### 12.2. Structured Logging with Allowlists

~~~typescript
function auditDocumentRead(event: {
  requestId: string;
  actorId: string;
  tenantId: string;
  documentId: string;
  outcome: "ALLOW" | "DENY" | "ERROR";
}) {
  logger.securityEvent({
    eventType: "DOCUMENT_READ",
    requestId: event.requestId,
    actorId: event.actorId,
    tenantId: event.tenantId,
    documentRef: stableAuditReference(event.documentId),
    outcome: event.outcome
  });
  // Never log documentBody, tokens, private emails, or raw requests.
}
~~~

Audit references can still be sensitive metadata if log readers can correlate them to customers. Transformation, retention, and ACLs must match investigation needs. **Redacting after shipping logs to a vendor cannot guarantee erasing every copy**, so minimize data at the point of emission.

### 12.3. Audits Still Need Minimization

Audits must identify who did what on which resource under which decision and outcome. Yet **audits need not store plaintext of every document**. Separate audit read/delete privileges from application runtime privileges per risk.

## 13. Caches, CDNs, and Response Reuse

An API may return the exact right payload on the first call yet leak it to another user through a shared cache.

### 13.1. Out-of-Context Response Caching

~~~text
Request A:
  GET /api/documents/doc-17
  Authorization: token-A
  Response: user A's private document
  Cache key: URL only

Request B:
  GET /api/documents/doc-17
  Authorization: token-B
  Cache hit on same URL, returns A's body.

Vulnerability:
  Cache transferred read access through shared state.
~~~

This is an illustrative model; real caches employ varied mechanisms. Review whether **private data can be treated as public/shared, and whether cache keys and policies account for identity/context**.

### 13.2. Cache Checkpoints

- `public`/`private` and `no-store` directives matching data sensitivity.
- Cache keys, `Vary`, authorization/session context, and tenant isolation.
- CDN rules and response headers, not just backend code.
- Signed URLs, redirects, and proxy response caching.
- Invalidation when roles, owners, sharing, or policies change.
- Decision `ALLOW` caches scoping subject/action/resource/context/TTL and policy version.
- Error responses containing metadata never cached in shared caches unintentionally.

**A field removed from new responses may still linger in stale caches.** Privacy contract changes may require purging/invalidating existing caches.

## 14. Events, Queues, and CDC: Data Leaving Owners Indirectly

In event-driven architectures, internal entities are often serialized into events for many subscribers. If an event embeds a full `CustomerRecord` or `DocumentEntity`, every consumer receives more data than required.

### 14.1. Minimal Event Schemas

Instead of:

~~~json
{
  "type": "DocumentUpdated",
  "fullDocument": {
    "id": "doc-a-17",
    "title": "Internal Report",
    "content": "Sensitive contents...",
    "internalReviewNotes": "Security notes...",
    "ownerEmail": "private@example.test",
    "storageKey": "tenant-a/private/doc-a-17"
  }
}
~~~

prefer:

~~~json
{
  "type": "DocumentUpdated",
  "eventId": "evt-92",
  "documentId": "doc-a-17",
  "tenantScope": "tenant-a",
  "version": 8
}
~~~

Consumers needing detailed contents must call authorized read APIs scoped by service, purpose, and resource. **Smaller messages reduce exposure without replacing authorization**; `tenantScope` still requires provenance verification.

### 14.2. Topic ACLs and Retention

Check who may subscribe, replay, export, route to DLQ, alter schemas, or read old events; how long brokers retain messages; whether topics are shared across tenants; and whether analytics pipelines or data lakes ingest entire topics. **Topic read permissions are part of the data-exposure model**.

### 14.3. CDC and Database Snapshots

CDC streams row/column changes, automatically capturing new columns added to DB schemas. If replicated to analytics or search, filter and protect within the pipeline; never assume internal schemas are cleared for broad distribution. Topic/DB backups and snapshots are also operational interfaces needing dedicated access policies.

### 14.4. Event Provenance Differs from Processing Authority

An internal queue message does not prove the consumer may execute arbitrary commands; users or producers may control parts of payloads. Verify provenance, job registries, resources, versions, and side-effect policies independently of payload minimization.

## 15. File Exports, Attachments, Archives, and Download URLs

Files are another response format that frequently carries **more data than web pages display**.

### 15.1. Exports Require Separate Contracts

A user allowed to see a report's title is not automatically allowed to download a full CSV containing account numbers, contact emails, or internal notes. Export rights can differ from preview rights, and exported columns must follow an **approved profile**.

Example:

| Operation | Valid Data Scope | Risk If Reusing Full Entity |
|---|---|---|
| List reports | Title, date, permitted status. | Leaks content or metadata. |
| Preview report | Excerpt/permitted fields. | Leaks sensitive columns via preview. |
| Export CSV | Only fields approved for export right. | Automatically dumps all PII/notes. |
| Download attachment | Exact file/job/tenant and version. | Reads another user's object. |
| Share to partner | Subset approved for specific partner. | Exfiltrates data outside organization. |

### 15.2. File-Format Leak Channels

- **CSV:** extra columns; spreadsheet formula injection from attacker-controlled values when opened in spreadsheet software.
- **PDF:** author metadata, comments, hidden layers/text, embedded attachments.
- **Office documents:** comments, tracked changes, hidden sheets/columns, document properties.
- **ZIP/archives:** unintended files, paths exposing sensitive IDs, or cross-tenant structure mix-ups.
- **Images:** EXIF/location or non-functional metadata.
- **Logs attached to support cases:** unredacted stack traces or tokens.

Removing a column from a UI table fails if **the exported file still includes that column**. Inspect outputs produced by the actual library, including file metadata.

### 15.3. Presigned URLs Are Bearer Capabilities

Returning a presigned URL for a private object allows anyone holding the URL to invoke the signed operation within its validity window per storage provider semantics. Review:

1. Does the URL bind exact object, method, scope, and TTL?
2. Is the recipient currently authorized to download under policy?
3. Could the URL be logged, traced, sent to analytics, or forwarded to third parties?
4. Can it be revoked immediately when roles change, or only upon expiry?
5. Could files or keys be reused across other tenants/jobs?
6. Over which channel is the link sent, and are recipients authorized?

Never promise "instant revocation" if the provider and architecture do not support it. When every download requires live authorization, an **authorizing download broker/proxy** may fit better than long-lived URLs.

## 16. Plugins, Extensions, and Cross-Trust-Domain Interfaces

Installed plugins do not automatically become trusted code. A plugin processing one selected document does not need host API tokens, raw storage keys, all users' profiles, or policy internals.

### 16.1. Anti-pattern: Handing Over Full Host Context

~~~typescript
// UNSAFE for low-trust plugins.
await plugin.run({
  adminDb,
  secretManager,
  storageClient,
  currentUserEntity,
  allTenantConfig
});
~~~

A compromised plugin can read/exfiltrate out-of-job data or abuse strong capabilities indirectly.

### 16.2. Capability APIs and Restricted Views

~~~typescript
type PluginInputView = Readonly<{
  documentHandle: string;
  title: string;
  selectedContent: string;
}>;

async function runPluginForDocument(
  verifiedInvocation: VerifiedInvocation
) {
  const view = await pluginBroker.readSelectedDocumentView(
    verifiedInvocation
  );
  return isolatedRunner.execute({
    pluginId: verifiedInvocation.pluginId,
    input: view,
    allowedOperations: ["output.write"]
  });
}
~~~

This is illustrative; `pluginBroker` must verify action/resource/job/tenant/TTL, the runner needs proper sandboxing and quotas, and `allowedOperations` inside the input **is not enforcement on its own**. Block direct paths to DB/storage/network via real runtime privileges and host APIs.

### 16.3. Browser Extensions and UI Bridges

If content scripts read the DOM, page data may be attacker-controlled. `postMessage` between iframes and hosts must verify origin/source/schema, yet **a valid origin does not prove the user may read `documentId`**. Never pass raw session tokens or secrets through the DOM, messages, URL queries, or broadly accessible storage. Review extension host permissions and matched sites.

## 17. Secrets, Cryptographic Material, and KMS Interfaces

Interfaces easily expose **capabilities** rather than just plaintext.

### 17.1. Avoid Returning Raw Tokens or Secret Getters

`getProviderToken()` creates a path for callers to store, log, copy, or forward tokens elsewhere. If the goal is sending an invoice via the provider, exposing `sendApprovedInvoiceToProvider(invoiceId)` in an appropriately privileged service is usually far lower risk.

### 17.2. KMS Holding Keys Does Not Replace Business Authorization

KMS/HSM can block exporting private keys, yet a service permitted to `Sign` arbitrary payloads can still be abused as a **confused deputy**. Interfaces must decide which operations, contents, keys, approval states, and limits are permitted.

### 17.3. UI Masking Does Not Replace Data Minimization

Displaying `••••••` in the UI while sending the full token in JSON to the browser is not confidentiality protection against the client. To show trailing characters or connection status, the server should return **minimized representations**, never sending secrets and asking the frontend to hide them.

### 17.4. Secrets Can Leak Through Configuration and Diagnostics

Environment dumps, config endpoints, plugin manifests, logs, and error traces can carry credentials even when business APIs omit them. Review read permissions across configuration, backups, runtime diagnostics, and the control plane alongside product data.

## 18. Data Exposure via Field Mutation, Ownership, and Shared References

Encapsulation also governs **who can alter data served to others**.

### 18.1. Mutable References Returned by Getters

A module returning `rolesArray` or `permissionMap` directly lets callers alter internal state despite private field declarations. If objects are shared across requests, those edits can cause other users to receive wrong permissions or data. Use snapshots, immutable views, controlled permission-grant operations, and tests proving internal state stays unchanged after callers mutate returned copies.

### 18.2. Mass Assignment Opens Privileges Through Input Interfaces

A profile endpoint allowing `displayName` updates that inadvertently accepts `isAdmin`, `tenantId`, or `verifiedEmail` turns inputs into security-state changes. Review **read DTOs, write DTOs, and field-level authorization** together. Seeing a field in responses never implies permission to update it.

### 18.3. Protecting State Across Multiple Processes

Object-level `private` does not stop another worker with an admin DB role from modifying records directly. Boundaries must pair with database permissions, constraints, workflow state/versioning, and action-based update privileges.

## 19. Time, Revocation, and Consistency of Emitted Data

Exposure can happen when permissions held at data-generation time yet fail at **read, download, or share** time.

### 19.1. Asynchronous Exports

Example:

1. User A is authorized to trigger an export of document D at 10:00.
2. Worker generates the file at 10:05.
3. User A's permissions are revoked at 10:06.
4. The download link remains valid until 11:00.

Decide upfront: should generation continue, may the user download post-revocation, how quickly can caches or presigned URLs be invalidated, and who cleans up outputs? **No single answer fits all cases**; align with data policies and risk levels.

### 19.2. TOCTOU for Field Masking

An `ALLOW` decision with `allowedFields` at resource version 5 does not guarantee policy stays valid after ownership/tenant changes at version 6. Use version binding, point-of-use rechecks, transactions, or approved scoped snapshots. Never treat decisions as valid indefinitely.

### 19.3. Data Sent to Vendors Is Hard to Recall

Revoking OAuth tokens blocks certain new accesses yet **cannot delete copies the vendor already received**. For outbound third-party interfaces, enforce data-processing agreements, purpose limits, retention, minimization, monitoring, and deletion rights per applicable rules.

## 20. Case Study: Reviewing All Exposure Paths for a Document SaaS

A SaaS serves tenants A and B, with D-A17 belonging to A and D-B93 to B. User A may read D-A17's title and content; only compliance staff may read `internalReviewNotes`. The platform includes REST, GraphQL, search, an export worker, an OCR plugin, webhook notifications, and an observability vendor.

### 20.1. Initial Design

~~~mermaid
flowchart TD
    USER["User / browser"]
    REST["REST: returns ORM entity"]
    GQL["GraphQL: nested resolvers"]
    DB[("Shared multi-tenant DB")]
    CACHE[("Shared response cache")]
    Q["Export queue: full entity"]
    WORK["Export worker"]
    OUT[("File bucket")]
    PLUGIN["OCR plugin: raw host context"]
    OBS["Observability vendor"]
    USER --> REST
    USER --> GQL
    REST --> DB
    GQL --> DB
    REST --> CACHE
    REST --> Q
    Q --> WORK
    WORK --> OUT
    REST --> OBS
    WORK --> OBS
    PLUGIN --> DB
~~~

Potential defects:

1. REST returns all fields, including `internalReviewNotes` and `storageKey`.
2. GraphQL `owner` or `sharedWith` resolvers return private emails, bypassing detail routes.
3. Cache shares private responses across users.
4. Job events carry full entities readable by multiple consumers.
5. Worker exports from DB using broad role, writing files to message-specified paths.
6. Plugin holds raw DB access instead of only the selected document.
7. Traces send raw payloads/tokens to an external vendor.
8. Output files are served via long-lived URLs unbound to live download authorization.
9. Search index returns snippets/counts for out-of-scope documents.
10. Legacy endpoints or support tools can read full entities.

### 20.2. Audience Data-Contract Matrix

| Audience/Operation | Permitted Data | Must Not Cross Interface |
|---|---|---|
| **User A, list** | `id`, `title`, `updatedAt` of in-scope documents. | Full content, notes, `storageKey`, secrets. |
| **User A, detail** | `id`, `title`, granted content, public metadata. | `internalReviewNotes`, private owner email, raw ACLs. |
| **Compliance reviewer** | View with notes under dedicated permission and audit. | Infrastructure tokens, raw DB config. |
| **Export worker** | Job scope and export-permitted fields. | User session tokens, admin secrets, unrelated tables. |
| **OCR plugin** | Selected content and invocation output handle. | Other tenants' data, storage client, host secrets. |
| **Notification webhook** | Event ID, document reference, minimal metadata. | Document content/PII unless allowed by contract. |
| **Observability service** | Controlled event type, outcome, correlation ID. | Raw tokens, document content, signed download URLs. |

### 20.3. Target Architecture

~~~mermaid
flowchart LR
    U["Tenant A user"]
    subgraph APP["API: verified identity + PEP"]
      REST["REST + schema response"]
      GQL["GraphQL field resolvers"]
      SEARCH["Search authz filter"]
      DL["Download broker"]
    end
    subgraph DOMAIN["Encapsulation / data boundary"]
      DOC["DocumentAccess owner"]
      POLICY["Policy + approved field set"]
      DB[("DB scoped role / RLS")]
      JOB[("Approved export jobs")]
      W["Export worker: limited identity"]
      OUT[("Private output per job")]
    end
    subgraph EXT["Lower-trust interfaces"]
      PLUG["Isolated plugin + capability broker"]
      HOOK["Webhook projector"]
      OBS["Minimal logs/traces"]
    end
    U --> REST
    U --> GQL
    U --> SEARCH
    U --> DL
    REST --> DOC
    GQL --> DOC
    SEARCH --> DOC
    DOC --> POLICY
    DOC --> DB
    DOC --> JOB
    JOB --> W
    W --> DB
    W --> OUT
    DL --> DOC
    DL --> OUT
    PLUG --> DOC
    DOC --> HOOK
    REST --> OBS
    W --> OBS
~~~

**Note:** this is a responsibility diagram. In actual deployments, verify identities, tenant scopes, broker ACLs, IAM, caches, network paths, and secondary entry points. A component named `DocumentAccess` provides no boundary if other services hold raw DB tokens.

### 20.4. Turning the Architecture into a Control Checklist

- API uses action- and field-allowlisted response schemas.
- GraphQL resolvers and nested relations share the same trusted authority; guard against cross-user caching.
- Search/indexes restrict data and return only in-scope records/snippets/counts.
- Export job records store requester, report ID, field set, version, expiry, and policy state.
- Workers never accept tenant, field set, or `approved=true` from arbitrary messages; receive `jobId` and query authoritative stores.
- Output files remain private, owned by tenant/job, behind an authorizing download broker.
- Plugins receive only selected views, capabilities, and quotas—no raw secrets.
- Webhook event schemas are minimized; subscriber permissions reviewed.
- Logs/traces omit raw payloads, tokens, or signed URLs.
- CI/CD, policy admin, and backups enforce separate access controls.
- Tests cover negative cases, concurrency, revocation, and fault injection.

## 21. Testing Techniques to Catch Exposures Invisible on the Main API

Reviews that inspect only controller files rarely suffice. Combine multiple test layers.

### 21.1. Output-Schema Contract Tests

Create test entities containing **sentinel values** in sensitive fields:

~~~typescript
const secretSentinels = {
  internalReviewNotes: "SENTINEL_PRIVATE_REVIEW_91",
  storageKey: "SENTINEL_INTERNAL_OBJECT_KEY_92",
  signingProviderToken: "SENTINEL_PROVIDER_TOKEN_93"
};

test("reader response omits internal fields", async () => {
  const response = await api.getDocument(
    fixtures.userWithReadPermission,
    fixtures.documentWithSentinels
  );

  expect(response.status).toBe(200);
  const serialized = JSON.stringify(response.body);

  for (const sentinel of Object.values(secretSentinels)) {
    expect(serialized.includes(sentinel)).toBe(false);
  }

  expect(Object.keys(response.body).sort()).toEqual(
    ["content", "id", "title", "updatedAt"].sort()
  );
});
~~~

This is **illustrative code**. Real fixtures must store sentinels in real fields and confirm `ALLOW` flows pass through the real serializer; avoid false passes caused by fields never being loaded.

### 21.2. Negative Tests by Subject, Tenant, and Field

With users A and B:

- A reads document B: no unauthorized content or metadata.
- A reads document A with preview-only permission: no full content.
- Reviewer permitted notes: gets exact permitted fields, no raw secrets.
- User whose role was recently revoked: caches/exports/downloads obey timing policies.

### 21.3. Inspect Secondary Consumers

Query test topics, search indexes, generated CSV/PDFs, object storage, CDNs, audits, logs, traces, and test webhook receivers. Check for out-of-policy sentinels or PII. **Never use real production secrets as sentinels**.

### 21.4. Testing Side Effects and Indirect Capabilities

Even if responses omit raw `storageKey`, the API might return an overly broad presigned URL; test the URL against wrong methods, wrong objects, and expired TTLs. If a plugin receives no secrets yet has an endpoint calling KMS `Sign` arbitrarily, capability exposure still exists. Test **what actions an interface enables**, not only returned bytes.

## 22. Interface Data-Exposure Test Matrix

The table below provides reference scenarios. Pick cases matching real architecture; run in authorized environments with test fixtures and credentials.

| ID | Interface / Scenario | Testable Expectation |
|---|---|---|
| **DX-01** | REST detail: user A reads tenant B document. | Returns no unauthorized content or metadata. |
| **DX-02** | REST: user A reads document A lacking notes permission. | `internalReviewNotes` never appears. |
| **DX-03** | New secret field added to ORM entity. | Response schema still emits allowlist only. |
| **DX-04** | Serialize entity with nested `owner`/`privateEmail`. | No leaks from relations or lazy loaders. |
| **DX-05** | Client requests disallowed fields via sparse fields. | Disallowed fields omitted/rejected. |
| **DX-06** | GraphQL queries nested `owner.privateEmail`/`securityNotes`. | Resolver enforces field/object auth or denies. |
| **DX-07** | GraphQL uses aliases/batching/`DataLoader` across users. | Zero cross-principal data reuse. |
| **DX-08** | List/search spans out-of-scope documents. | Records, snippets, counts/facets restricted to scope. |
| **DX-09** | Pagination/cursors reference unauthorized document IDs. | No out-of-policy metadata leaked. |
| **DX-10** | API 403/404 for confidential resource. | No sensitive bodies/headers or unauthorized side effects. |
| **DX-11** | Exceptions/debug triggered in test environment. | Responses omit stacks, queries, tokens, or configs. |
| **DX-12** | Request carrying token/PII sentinel gets logged. | Logs/traces/APM contain no forbidden raw data. |
| **DX-13** | Error calling provider with test credentials. | Secret tokens/URLs absent from errors and audits. |
| **DX-14** | A populates response cache; B calls same URL. | B never receives A's data from cache/CDN. |
| **DX-15** | Permission revoked or owner changed after cached `ALLOW`. | Permissions expire within defined SLA/TTL. |
| **DX-16** | CSV export by read-only user. | Includes only export-permitted fields, never full entity. |
| **DX-17** | Exported PDF/Office/ZIP with hidden metadata. | Contains no forbidden fields, files, or metadata. |
| **DX-18** | User A uses B's `jobId`/output object. | Cannot download or infer out-of-scope metadata. |
| **DX-19** | Presigned URL used with swapped method/key or past TTL. | Cannot exceed granted action/object/lifetime. |
| **DX-20** | Logs or emails containing presigned URLs. | No out-of-policy sensitive links in secondary channels. |
| **DX-21** | `DocumentUpdated` emitted after DB column added. | Topic carries only approved minimal event schema. |
| **DX-22** | Low-privilege consumer/analytics reads PII-bearing topic. | ACLs/data contracts block out-of-scope reads. |
| **DX-23** | CDC/data lake receives newly classified `restricted` field. | Pipeline governs fields and access rights. |
| **DX-24** | Plugin granted selected document A. | Receives no B data, raw tokens, host config, or DB client. |
| **DX-25** | Plugin uses stale handle from another job. | Capability binding/expiry blocks read. |
| **DX-26** | Browser extension/page sends forged message. | Host returns no privileged data on message alone. |
| **DX-27** | Provider webhook receives payload. | Contains no PII/content beyond approved vendor contract. |
| **DX-28** | KMS signing proxy receives arbitrary payload. | Issues no signatures outside permitted operations/keys. |
| **DX-29** | Policy returns `DENY`/`INDETERMINATE`. | No protected data serialized, exported, or sent. |
| **DX-30** | Field-level obligation unsupported. | Never falls back to full response; fails securely. |
| **DX-31** | Profile update includes `isAdmin`/`tenantId`/`verifiedEmail`. | Privileged fields not mass-assigned. |
| **DX-32** | Shared mutable object/cache mutated by another request. | Other tenant's data/roles remain intact. |
| **DX-33** | Export worker runs after requester's permission revoked. | Follows revocation/job policy; no out-of-scope leak. |
| **DX-34** | Data owner changes version between decision and fetch. | Recheck/version guard stops out-of-context read. |
| **DX-35** | Broad-DB-role worker tries direct read outside API. | Data-plane policies/IAM limit blast radius as designed. |
| **DX-36** | Control test for legitimately authorized user. | Exact permitted fields returned; test system actually works. |

### 22.1. Measuring Test Success

Do not inspect only HTTP status or schemas. For complex flows, check **actual destinations receiving data**:

- JSON/bodies/headers/cookies/trailers sent to clients.
- Bytes and metadata of exported/downloaded files.
- Messages in topics, DLQs, and subscribers.
- Cache entries/CDN responses per identity.
- Log/trace/metric labels, support/crash bundles.
- Provider webhooks/outbound HTTP.
- Actual DB queries per tenant/field and issued capabilities.
- Residual data after revocation/retention.
- Whether side effects occurred prior to returning `DENY`/`ERROR`.

**"Sentinel absent from logs"** is meaningful only when tests prove the real logging path executed and test data passed through the inspected path.

## 23. Layered Interface Review Process

A review can proceed step by step:

### Step 1. Define Use Cases and Audiences

For example: user downloading report preview, compliance officer viewing notes, worker building export, plugin reading one selected document. Record subject, tenant, purpose, action, and expected output.

### Step 2. List Data, Classifications, and Owners

Inventory entity fields, nested relations, file metadata, and derived data. Identify who owns policy for each field—especially personal data, secrets, and internal investigation notes.

### Step 3. Inventory Every Interface

REST, GraphQL, gRPC, workers/events, search, caches, files, webhooks, plugins, logs, support tools, and control plane. Never skip legacy routes or internal tools.

### Step 4. Draw Trust Boundaries and Copy Paths

Document senders/recipients, auth channels, storage locations, third parties, and secondary copies. Base diagrams on actual deployment/IAM/ACLs, not idealized wishes.

### Step 5. Define Per-Action and Per-Field Allowlists

Separate views for list, detail, export, and admin audits. Define source conditions, masking, audiences, and obligations.

### Step 6. Verify Enforcement

Object authorization, field authorization, row filtering, output schema projection, tenant isolation, cache keys, worker reauthorization, download policies, and underlying data permissions.

### Step 7. Review Failure Modes and Timing

`DENY`/`INDETERMINATE`, unknown provider outcomes, retries, revocation, stale caches, TOCTOU, URL TTLs, log failures, schema migrations.

### Step 8. Check Side Channels and Secondary Paths

Search counts/snippets, error differences, PDF metadata, nested GraphQL, support tools, direct DB/storage, new event subscribers, and data lakes.

### Step 9. Write Negative Tests and Positive Controls

Test with users A/B, field sentinels, unauthorized object IDs, narrow plugin scopes, inspecting exported outputs and logs; verify positive `ALLOW` flows too.

### Step 10. Record Decisions and Schema-Change Governance

Assign owners for every data contract, required reviewers, CI tests, retention policies, approved exceptions, residual risks, and re-review dates.

## 24. Short Checklist for Pull Requests or Design Reviews

- [ ] Does the interface define **audience, action, data purpose, and tenant/resource scope**?
- [ ] Are responses allowlisted DTOs/views rather than raw entities or sensitive ORM relations?
- [ ] Are both object-level and field-level authorization enforced for differently privileged fields?
- [ ] Are newly added internal schema fields blocked from automatically appearing in public outputs?
- [ ] Do lists/search/aggregations/counts/snippets use only authorized data?
- [ ] Do GraphQL nested resolvers, `DataLoader`, and gRPC responses share consistent permission semantics?
- [ ] Do errors/headers/redirects/stack traces omit sensitive data and capabilities?
- [ ] Are logs/tracing/metrics/crash reports/support bundles minimized and access-controlled?
- [ ] Are caches/CDNs partitioned by principal/tenant/context with matching TTL/revocation?
- [ ] Are events, CDC, webhooks, and topics/subscribers minimized and permission-restricted?
- [ ] Do exports/attachments inspect both contents and metadata, plus file/output ownership?
- [ ] Do presigned URLs bind action/object/TTL, with revocation limits documented?
- [ ] Do plugins/extensions receive only capabilities and selected views, never raw secrets?
- [ ] Are secrets, KMS keys, and signing operations safe from accidental exposure?
- [ ] On policy timeouts, unsupported field masks, or missing metadata, does the system avoid falling back to full output?
- [ ] Are permission revocations, races, retries, and delayed jobs governed by clear policies?
- [ ] Are there A/B, sentinel, side-effect, secondary-consumer, and positive `ALLOW` control tests?
- [ ] Are data-contract owners and re-review triggers documented?

Checklists do not replace threat modeling. They help prevent a classic oversight: reviewing authorization in controllers while leaving **secondary data-emission paths unowned**.

## 25. Sample ADR: Limiting Data Exposure on Document Interfaces

~~~text
Title:
  Data exposure contract for Document API and data-emission paths

Context:
  ORM DocumentEntity holds public, internal, and secret fields.
  REST, GraphQL, exports, search, plugins, logs, and events may
  share the same entity; adding new fields risks accidental leaks.

Assets:
  Document content, owner PII, internalReviewNotes,
  storage keys/URLs, integration credentials, tenant boundaries.

Threat model:
  Valid users may guess documentId and customize queries.
  Plugins or low-privilege consumers may be compromised.
  Caches, observability vendors, topic subscribers, and CI/CD
  occupy differing access levels.

Decision:
  Public outputs use per-action/per-audience allowlisted DTOs/views.
  Policy returns object/field scopes; PEP enforces content and masking.
  Never serialize raw entities or secrets to APIs/events/logs/plugins.
  Search/filtering/aggregations run strictly over in-scope data.
  Exports and downloads enforce dedicated data contracts/ownership.

Trust boundaries:
  Client ↔ API, API ↔ DocumentAccess, worker ↔ storage,
  producer ↔ topics/consumers, host ↔ plugins, SaaS ↔ vendors,
  app runtime ↔ observability, CI/CD ↔ data contracts.

Enforcement:
  Verified identity + subject/action/resource authorization.
  Field schema allowlists; nested resolver authorization.
  Job registry scoping; private outputs; download broker.
  IAM/DB/storage privilege limits to reduce bypass paths.
  Source-side redaction/minimal events and logs.
  Context-aware cache/CDN rules and TTL/revocation policies.

Failure/revocation:
  DENY/INDETERMINATE never outputs sensitive data.
  Unsupported field obligations never return full objects.
  Role/owner/policy changes invalidate caches per SLA.
  Presigned URLs carry bounded TTLs; no absolute instant-revoke claims.
  In-flight exports follow agreed revocation policy.

Evidence:
  Applicable DX-01..DX-36; sentinel tests, contract tests,
  GraphQL nested tests, secondary-consumer scans,
  file metadata checks, cross-user cache and IAM direct-path tests.

Trade-offs:
  More response DTOs, policy checks, and storage/broker controls;
  lower risk of schema changes accidentally leaking data.
  Minimized logs may require correlation IDs and structured audits.

Residual risks:
  Inference/timing side channels, data already sent to vendors,
  compromised service credentials, IAM misconfigurations,
  stale cache copies, and control-plane access.

Governance:
  Domain data owner, security reviewer, platform owner.
  Re-review when adding fields, endpoints, consumers, plugins,
  export formats, providers, cache/CDN rules, or new policies.
~~~

## 26. Common Misconceptions

**"We checked document read permission, so returning the full entity is fine."** Object authorization does not decide per-field permissions or export rights. Response contracts must match the exact operation.

**"The frontend hides sensitive fields so the data is safe."** If JSON sent to the browser still contains those fields, users can inspect network responses. Masking belongs at the server/owner boundary.

**"Marking fields private is enough."** ORM serializers, getters, or DTO mappers can still expose fields. Compile-time privacy does not replace runtime permissions.

**"OpenAPI documents the schema, so runtime cannot return extra fields."** API docs do not enforce projections; runtime output validation/serialization and regression tests are required.

**"GraphQL introspection is disabled, so nobody can discover fields."** Hiding introspection is not authorization. Nested resolvers and schemas still require field-level policies.

**"Only content is sensitive; metadata does not matter."** Existence, counts, owners, timestamps, search snippets, and object keys can all be sensitive information worth protecting.

**"Events are internal-only, so sending full entities is convenient."** Topics have multiple consumers, retention, replays, and replication. Minimizing event data shrinks leak scope.

**"Logs and traces are not product interfaces."** Observability regularly leaves the process and goes to external systems/vendors. Control data at emission and storage.

**"Caches only affect performance."** Under-scoped cache keys can serve one user's data to another; stale entries can outlive revocation SLAs.

**"Presigned URLs check permissions on every download."** They are typically bearer capabilities valid for their lifetime; evaluate sharing and revocation limits.

**"Every field in a read DTO should be updatable."** Read and write permissions differ; mass assignment can alter roles, tenants, and states.

**"Returning HTTP 403 proves zero exposure occurred."** Files, events, traces, or external calls may already have emitted data before the response; inspect secondary destinations.

**"Plugin sandboxes automatically block data leaks."** If the plugin receives full documents or host tokens, sandboxes do not stop it from reading or exfiltrating what it was given. Capability limits and data minimization are required.

**"More redaction regexes make it safer."** Regex redaction can miss cases or corrupt data; prefer schema allowlists, source-side minimization, and real tests.

## 27. Self-Assessment Questions

1. How do direct exposure, indirect exposure, and capability exposure differ?
2. Why can an API that verified user identity and document ownership still leak `internalReviewNotes`?
3. What role does encapsulation play in limiting what leaves an owning component?
4. Why can returning ORM entities directly expose data after a column-adding migration?
5. How does field-level authorization differ from object-level authorization? Give an action needing both.
6. Why does a TypeScript interface declaring three fields not guarantee runtime JSON contains only three fields?
7. Which risks do allowlisted response DTOs reduce, and which risks remain unsolved?
8. Why should client-supplied `allowedFields` never be trusted as granted permissions?
9. In GraphQL, why must nested resolvers verify permissions independently and `DataLoader` account for principals?
10. Can disabling introspection replace field authorization?
11. Why can a search API omitting `documentBody` still leak confidential documents via counts/snippets?
12. Is returning 404 instead of 403 always the safest choice? Which contexts matter?
13. What data frequently leaks through stack traces, error responses, and request logs?
14. Why may redaction at a log sink be insufficient once raw tokens reach a vendor?
15. How can a cache key using only the URL leak user A's data to user B?
16. When permissions are revoked, what conditions must cache/presigned-URL TTLs and invalidation satisfy?
17. Should a `DocumentUpdated` event carry the full entity or an event ID/object reference? What are the trade-offs?
18. Why does publishing to the right topic not prove consumers are permitted to read all PII inside messages?
19. Distinguish preview, export, and download permissions. Why can a full-entity serializer not be reused across all three?
20. What can a PDF file expose beyond the text visible on screen?
21. How can a presigned URL become a sensitive capability?
22. In a plugin host, what minimal data and operations should an OCR plugin receive for one file?
23. Why can a signing service using KMS still be abused even when the private key is non-exportable?
24. How do read DTOs and write DTOs differ regarding field-level control?
25. When an export job runs after a user's role is revoked, at which stages must policies be defined?
26. Which secondary consumers beyond JSON APIs must a thorough review inspect?
27. How do field sentinels and positive `ALLOW` control tests prevent false-pass tests?
28. When should data-plane IAM/RLS supplement application-level projections?
29. Write a boundary record for `document → observability vendor`: source, data, read permissions, retention, and testing.
30. Draft a short ADR standardizing Document interfaces across REST, GraphQL, search, and export in a multi-tenant SaaS.

**Conclusion:** **Reviewing data exposure through interfaces** means checking not only **whether callers may access an object**, but also **which data, fields, metadata, and capabilities actually leave ownership boundaries**, to whom, via which channels, and for how long. Encapsulation delivers value when owners expose purposeful views and operations, never leak raw entities/secrets, enforce both object- and field-level authorization, and guard every secondary emission path such as events, logs, search, caches, exports, presigned URLs, and plugins. Combining **allowlisted output contracts, least privilege, secure defaults, fail secure, defense in depth, trust-boundary reviews, and outcome-based testing** minimizes accidental data exposure from design onward—even as fields, clients, and integrations grow.
