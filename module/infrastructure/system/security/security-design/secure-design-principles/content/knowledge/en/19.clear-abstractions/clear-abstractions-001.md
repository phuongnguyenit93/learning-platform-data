# What is a Clear Abstraction

A development team builds a document storage service and provides a helper function named `getFile(fileId)`. The function is very easy to use: a single call returns the file contents. However, the function does not state **who is requesting**, **which tenant** the file belongs to, whether the caller has **read permission**, whether the data is fetched from a private store or a shared cache, or what happens when the permission check fails. When other teams reuse the function in an export API, a background worker, or a plugin, each place guesses the required security conditions on its own. A single path missing a check can expose another customer's documents.

The problem here is not just a missing `if` statement. The problem is that **the abstraction fails to expose the right security contract**: it makes a dangerous operation look like a harmless one, obscures which privileges are used, and encourages callers to rely on unproven assumptions.

A **clear abstraction** in secure design is a way of modeling operations, resources, and boundaries through **interfaces with unambiguous semantics, transparent preconditions, and defined security responsibilities**. Consumers need to know **what the abstraction guarantees, what it does not guarantee, what input evidence it requires, what side effects it produces, and how it handles errors**. Implementation details can be hidden to make change easier, but **critical security conditions must not be hidden to the point that API users cannot use the API safely**.

The lesson **"What is a Clear Abstraction"**, part of the **Clear Abstractions** chapter in the **Secure Design Principles** module, helps identify clear versus ambiguous abstractions in secure systems, design contracts that are hard to misuse, tie trust boundaries to APIs, and review architectural decisions before implementation. The content connects to least privilege, secure defaults, defense in depth, fail secure, complete mediation, and attack surface reduction.

## 1. Starting from the Concept of Abstraction

An **abstraction** is a way of representing a capability through a simpler interface or model while hiding details that the consumer does not need to know.

Examples:

- A file storage function hides filesystem or object storage details.
- A repository hides SQL statements and query strategies.
- An authorization API hides how RBAC, ABAC, and ownership relationships are combined.
- A key management service hides how private keys are stored in an HSM/KMS.
- A queue abstraction hides transport, offsets, retries, and message delivery mechanisms.
- A session abstraction hides token signing/verification and session state storage details.

Abstraction is not about deleting every detail. It decides **which details are the abstraction's responsibility** and **which information is part of the mandatory contract with the caller**.

### 1.1. When Is an Abstraction Considered "Clear"?

An abstraction is clear enough when a consumer can answer:

1. **Capability:** what exact action does this operation perform?
2. **Principal:** on whose behalf or under which workload identity is the action performed?
3. **Target:** which resources or tenants are in scope?
4. **Preconditions:** what permissions, state, version, or evidence must exist?
5. **Effects:** what data is read, modified, or emitted; what side effects can occur?
6. **Postconditions:** what state is guaranteed after success?
7. **Errors:** when permission is missing, policy times out, or state is unclear, what does the function return and are there any remaining side effects?
8. **Time:** is the permission/handle/decision still valid on reuse, retry, or after revocation?
9. **Limits:** what does the abstraction not guarantee; where must the caller perform additional checks?

**You do not need to write nine paragraphs of documentation for every tiny function.** However, for APIs that touch secrets, money, access permissions, or multi-tenant data, these questions must be expressed through naming, data types, contracts, configuration, policies, and tests.

### 1.2. Clarity Differs from Superficial Simplicity

A single-parameter API may be easy to call yet **hard to use safely**:

~~~typescript
// Ambiguous: Who has permission? Which account does the function read with?
const bytes = await files.get(fileId);

// Clearer about business intent and context.
const result = await documents.readAuthorized({
  principal: verifiedPrincipal,
  documentId: fileId,
  action: "document.read"
});
~~~

The second snippet does not guarantee security on its own: `verifiedPrincipal` must be constructed from a verified source, and `readAuthorized` must actually enforce permissions. However, **the interface surfaces responsibility** better and enables concrete testing.

## 2. Why Is Clear Abstraction a Principle of Secure Design?

In security, bugs often appear in the **gap between what the API author assumes and what the API consumer believes is true**.

Some typical gaps:

| Ambiguous abstraction | Caller's misconception | Consequence |
|---|---|---|
| getUser(id) | "If the user exists, reading is allowed." | Unauthorized access to user information. |
| storage.save(path, bytes) | "Path is a string, so the client can choose it." | Overwriting files or crossing tenant boundaries. |
| auth.validate(token) | "A valid token signature means any API can be called." | Wrong audience/scope or bypassed resource authorization. |
| queue.publish(event) | "Messages on an internal topic are already approved." | High-privilege consumer exploited as a confused deputy. |
| kms.sign(keyId, bytes) | "Signing with a valid key means the content is authorized." | Signing an unapproved transaction. |
| cache.get(key) | "Cache only speeds things up; it doesn't affect permissions." | One user's ALLOW/response is served to another user. |
| plugin.execute(input) | "An installed plugin is trusted." | Plugin touches secrets, network, or host data. |
| retry(operation) | "Retrying is always safe." | Duplicate execution of a non-idempotent side effect. |

**Clear abstractions make system capabilities and control points explicit**, so callers cannot rationalize an unverified permission behind a convenient function name or default configuration.

### 2.1. Do Not Turn Internal Details into Implicit Preconditions

A function named `authorizeInvoice()` that implicitly pulls the tenant from a global `currentTenant` variable is an unclear abstraction. If a thread or connection pool reuses the wrong context, the caller may use the wrong tenant without anything visible in the function signature.

Similarly, an API that returns `ALLOW` without specifying whether it applies to read, export, or download can cause a worker to reuse the same decision for a different action.

### 2.2. Clarity Enables Design Review Before Implementation

During a design review, clear interfaces help determine:

- Which trust boundaries are crossed?
- What is controlled by an untrusted user or producer?
- Who is allowed to exercise the service's technical privileges?
- Where is the authorization decision made and where is it enforced?
- Are there side paths that bypass the contract?
- Can runtime or policy errors turn into granted permissions?

An abstraction is a **reviewable unit of design**, not merely a way to organize code.

## 3. Properties of a Good Security Abstraction

### 3.1. Names Reflect Real Capabilities

Function names should help callers distinguish:

- `readPublicDocument()` vs. `readPrivateDocumentForUser()`.
- `createExportRequest()` vs. `executeApprovedExport()`.
- `verifyTokenSignature()` vs. `authenticateApiCaller()`.
- `authorizeRefund()` vs. `submitApprovedRefund()`.
- `issueScopedDownloadUrl()` vs. `getStorageUrl()`.
- `encryptAtRest()` vs. `authorizeDecryptionForRequester()`.

Do not overuse long names or prepend "secure" to every function. **Naming is only the first signal**; specifications and tests must prove the semantics.

### 3.2. Permission Scope Is Represented Explicitly

An abstraction should represent action, resource, principal, tenant, version, or job according to the required scope. Use **opaque handles, typed contexts, or scoped capabilities** where appropriate, without treating type naming alone as sufficient enforcement.

### 3.3. Defaults Grant No Excess Privileges

A client that only needs to read a selected file should not have an API to list every bucket or run arbitrary DB queries. Default to "no access" when no policy applies; special capabilities must be granted intentionally.

### 3.4. Failures Do Not Open Broader Operations

If the policy engine returns `ERROR`, the abstraction must not fall back to `ALLOW`. If tenant metadata cannot be found, it must not fall back to a default admin tenant. If mandatory field masking cannot be applied, it must not return the entire record.

### 3.5. Testable Contracts

A good API does not merely state "authorization is enforced"; it defines concrete scenarios: user A reads tenant B's file → no data returned; token has wrong audience → rejected; policy timeout → no side effect; capability expired → no longer usable.

### 3.6. Guarantee Boundaries Are Explicitly Stated

Examples:

- KMS protecting private keys does not mean every `Sign` request is authorized by business rules.
- TLS protecting the transport channel does not mean the sender's data is trustworthy.
- Container process isolation to a certain degree does not equate to IAM or data-plane permission isolation.
- Idempotency reduces duplicate side effects; it does not replace authorization.
- A presigned URL is typically a bearer capability and has revocation limits by design.

**Stating what an abstraction does not guarantee** prevents consumers from assuming capabilities it does not provide.

## 4. Abstractions and Trust Boundaries: What Is Trusted?

Imagine three tiers: client, API, and database.

~~~mermaid
flowchart LR
    C["Untrusted client"] -->|"documentId + session"| API["Document API"]
    API -->|"verified identity / action"| AUTH["Authorization module"]
    API -->|"scoped query"| DB[("Document data")]
    API -->|"private object"| ST[("Object storage")]
    AUTH -->|"policy attributes"| META[("Trusted metadata")]
    C -. "Not directly permitted" .-> DB
    C -. "Not directly permitted" .-> ST
~~~

What must be made explicit at each boundary:

1. **Client → API:** `documentId` is client-selected input, not access permission.
2. **Session → principal:** user identity must be authenticated by an appropriate mechanism.
3. **API → authorization:** principal, action, and resource must match the operation being handled.
4. **Authorization → metadata:** owner/tenant/state must come from an authoritative source.
5. **API → data:** DB/storage is accessed within the permitted scope, without using broad privileges to bypass authorization.
6. **Output → client:** only data/fields/formats within the `ALLOW` scope are returned externally.

A clear abstraction must **mark or enforce these boundaries** rather than hiding them behind `getDocument()` with admin privileges.

### 4.1. Trusting Identity Differs from Trusting Permission

A verified workload identity can prove a request came from `report-worker-prod`. However, that service can still have a bug or be compromised, sending an `invoiceId` for the wrong tenant or an event in the wrong state. The receiver must verify the corresponding action/resource/context rather than treating all internal callers as equally privileged.

### 4.2. Trusting One Property Does Not Mean Trusting the Entire Message

A webhook signature can prove a payload was issued using a partner's key. It does not prove a platform user approved a funds transfer, or that the transaction is still in an eligible state. An API abstraction named `verifyWebhook()` should make clear it **verifies source/integrity**, not **`authorizeBusinessAction()`**.

## 5. Security Contracts: Preconditions, Postconditions, and Invariants

A security contract can be framed in three parts:

| Component | Question | Example when reading a document |
|---|---|---|
| **Precondition** | Before executing, what must be true? | Verified principal; file exists; user has `document.read`; tenant/owner match. |
| **Postcondition** | Upon success, what is guaranteed? | Only returns contents of the matching file within permitted scope; audited per policy. |
| **Invariant** | What must never be violated, even under error or contention? | User A never reads tenant B's file contents through any path. |

### 5.1. Permission Decisions Are Not Just Booleans

A decision may include `effect`, `action`, `subject`, `resource`, `context`, `policyVersion`, and `obligations`. Example:

~~~json
{
  "effect": "ALLOW",
  "subjectId": "user-42",
  "action": "document.read",
  "resourceId": "doc-a-17",
  "tenantId": "tenant-a",
  "resourceVersion": 8,
  "constraints": {
    "allowedFields": ["title", "content"],
    "expiresAt": "2026-12-03T03:00:00Z"
  }
}
~~~

This is only an **illustrative contract**, not a recommendation that every API issue forwardable `ALLOW` tokens. If a decision is used as a standalone capability, source/integrity, audience, TTL, binding, and revocation must be verified. In many systems, decision contracts are only passed over authenticated internal channels.

### 5.2. Invariants Are Stronger than Promising "We Have Middleware"

"There is authorization middleware" is merely a structural description. "Every path that reads document content denies requests when the principal lacks permission on the resource" is a **testable invariant**. Tests must cover relevant REST, GraphQL, export, worker, cache, storage, and download paths.

## 6. Distinguishing Abstraction from Encapsulation and Layering

These three concepts are related but not synonymous:

- **Abstraction:** describes capabilities and contracts through an understandable interface.
- **Encapsulation:** controls what outsiders can see and manipulate, typically via modules/private state.
- **Layering:** organizes a system into layers of responsibility and call paths.

For example, a `SecureDocumentService` can provide:

1. **Abstraction:** exposes `readAuthorizedDocument(principal, documentId)` with clear semantics.
2. **Encapsulation:** does not expose raw `adminDb` or `sharedBucket` to callers.
3. **Layering:** API → authorization → document repository → storage.

However, splitting modules, marking fields private, or separating layers **does not automatically create a runtime security boundary**. If a plugin has permission to connect directly to the DB, it can bypass the service even if the code is "cleanly encapsulated".

### 6.1. What Makes a Protection Layer Relatively Independent?

If both the API and the DB trust a client-sent `tenantId`, the two layers rely on the same unproven assertion. A sound design might use:

- API authenticates the user and checks permissions on the resource.
- Repository fetches metadata from an authoritative DB.
- DB roles/RLS constrain queryable scope where appropriate.
- Object storage is private and enforces separate download authorization.
- Audit logs are protected from deletion by the workload's permissions.

Multiple layers are useful when **a single failure does not cause all layers to open access together**.

## 7. How Should a Security Abstraction Be "Hard to Misuse"?

A well-secured API does not require callers to remember a long checklist of optional steps before each dangerous call. Some techniques:

- **Place controls close to operations with side effects:** secrets cannot be read/written without going through a policy-enforced operation.
- **Hide unnecessary powerful capabilities:** callers use `readDocument` instead of `adminDb.query()`.
- **Use distinct types for unverified input and verified context.**
- **Require explicit actions/resources:** no default wildcards unless needed.
- **Reject missing/unsupported values:** never assume an empty tenant means all tenants.
- **Minimize implicit state:** pass context explicitly per request/job rather than via global variables.
- **Define retry and timeout semantics:** an operation may have executed even if the response was lost.
- **Keep outputs scoped:** response masking, private objects, TTLs, and quotas per policy.
- **Separate read permissions from modify/grant/delete permissions:** use distinct methods and identities when impact differs.

### 7.1. Do Not Confuse Type Safety with Security Enforcement

A type named `VerifiedPrincipal` makes code easier to read and reduces accidental misuse. However, in languages that allow type casting, deserialization, or arbitrary object construction, an attacker can supply data matching the shape. **Functions constructing verified context must live inside a verified trust boundary**, and receivers still need to check the appropriate source/channel.

### 7.2. Opaque Handles and Capabilities

Instead of giving a plugin a filesystem path or DB client, the host can issue an opaque handle restricted to reading a selected file. However, if the handle can be guessed or leaked, has no expiration, or works on any resource, it remains dangerous. The contract must bind action, resource, job, subject/audience, TTL, and revocation policy.

## 8. Example 1: Document Reading API in a Multi-Tenant SaaS

Suppose user A of tenant A is allowed to read document A-17, but knows the ID of document B-93 belonging to tenant B.

### 8.1. Ambiguous Design

~~~typescript
// INSECURE: returns data by ID using broad service privileges.
async function getDocument(documentId: string) {
  return adminDb.documents.findById(documentId);
}

async function downloadDocument(req: HttpRequest) {
  return getDocument(req.params.documentId);
}
~~~

The function states no preconditions and has no principal, action, tenant, output check, or error paths. If the API only requires login at the gateway, user A can try document B-93 and receive B's data.

### 8.2. Design with a Clearer Contract

~~~typescript
type VerifiedPrincipal = {
  userId: string;
  activeTenantId: string;
  sessionId: string;
};

type ReadDocumentRequest = {
  principal: VerifiedPrincipal;
  documentId: string;
};

type ReadDocumentResult =
  | { kind: "OK"; document: ApprovedDocumentView }
  | { kind: "NOT_FOUND_OR_DENIED" }
  | { kind: "TEMPORARILY_UNAVAILABLE" };

async function readAuthorizedDocument(
  request: ReadDocumentRequest
): Promise<ReadDocumentResult> {
  // Pseudocode: caller only receives VerifiedPrincipal from an auth boundary.
  const meta = await documentRepo.getAuthMetadata(request.documentId);
  if (!meta) return { kind: "NOT_FOUND_OR_DENIED" };

  const decision = await documentPolicy.evaluate({
    subjectId: request.principal.userId,
    action: "document.read",
    resourceId: meta.id,
    resourceTenantId: meta.tenantId,
    requesterTenantId: request.principal.activeTenantId,
    resourceVersion: meta.version
  });

  if (decision === "DENY") return { kind: "NOT_FOUND_OR_DENIED" };
  if (decision !== "ALLOW") {
    return { kind: "TEMPORARILY_UNAVAILABLE" };
  }

  // Data access remains scoped at the repository/data plane.
  const document = await documentRepo.readApprovedView({
    documentId: meta.id,
    tenantId: request.principal.activeTenantId,
    expectedVersion: meta.version
  });

  return document
    ? { kind: "OK", document }
    : { kind: "NOT_FOUND_OR_DENIED" };
}
~~~

**Improvements:**

- `principal` is a server-verified context, not self-asserted in the request body.
- `action` is `read`, rather than conflating read/export/delete.
- Authoritative source metadata prevents trusting a client-sent `tenantId`.
- `DENY` and policy errors are distinguished; errors do not become `ALLOW`.
- The repository enforces additional tenant/version constraints on read.
- The result returns an approved view rather than all DB columns.

**Example limitations:** you must still protect where `VerifiedPrincipal` is constructed, handle exceptions, enforce obligations/field masking, handle concurrency/TOCTOU, audit per policy, and restrict direct DB privileges of the workload. A TypeScript signature does not stop another service from calling `adminDb` if overly broad credentials remain. To achieve non-bypassability, all remaining entry points must also be checked.

### 8.3. A Function Name Does Not Replace Verification

The name `readAuthorizedDocument` expresses a promise. If the implementation merely delegates to `getDocument()` without calling policy, it remains an abstraction that **misleads callers**. Reviews must require concrete tests proving the promise.

## 9. Example 2: Separating Decision Authority from Execution Authority

A common model distinguishes:

- **PDP (Policy Decision Point):** evaluates whether a subject is allowed to perform an action on a resource in a given context.
- **PEP (Policy Enforcement Point):** ensures only authorized operations execute and mandatory obligations are applied.
- **PIP (Policy Information Point):** authoritative source for roles, memberships, owners, tenants, and state.
- **PAP (Policy Administration Point):** where policies are modified, approved, and deployed.

~~~mermaid
sequenceDiagram
    participant U as Tenant A User
    participant PEP as Document API / PEP
    participant PDP as Policy decision
    participant DB as Document metadata / store
    U->>PEP: GET /documents/B-93
    PEP->>DB: Load authorization metadata
    DB-->>PEP: tenant=B, owner, version
    PEP->>PDP: evaluate(A, document.read, B-93)
    PDP-->>PEP: DENY
    PEP-->>U: 403/404 per policy
    Note over PEP,DB: Do not return content or issue download link before ALLOW
~~~

**A clear abstraction must make both decision and enforcement explicit.** If the PDP properly returns `DENY` but the PEP ignores the result, data still leaks. Likewise, a PEP protecting only REST while a worker, GraphQL endpoint, or download URL uses another path creates a bypass.

### 9.1. Keep Decision Contracts Narrow, Avoid Over-Broad Grants

A function like `isAdmin(user)` may be easy to reuse, but it is usually too coarse. Replace it with `authorize(subject, action, resource, context)` or specific business operations as needed. For high-risk actions, decisions may need to be bound to `version`, `amount`, `fieldSet`, and timestamp.

### 9.2. When Do You Not Need a Networked PDP?

Not every application needs a centralized authorization service. A PDP can be an in-process module, a policy library, or an embedded engine with a policy bundle. **The core requirement is clear responsibilities and semantics**, not creating an extra service.

## 10. Example 3: Clarifying Secret and Cryptography Abstractions

A generic `encrypt(data)` function can obscure many questions:

- What purpose is the data encrypted for: storage, transit, signing, or tokenization?
- Who manages keys and rotation?
- Which key is used, and who has `Decrypt` or `Sign` permission?
- Is the ciphertext bound to tenant/resource/context?
- How are nonce/IV, authentication tag, key version, and payload format handled?
- If KMS is unavailable, how does the operation fail?

A security abstraction should **encourage the right primitive and purpose**, rather than letting callers pick algorithms, modes, keys, and dangerous parameters themselves.

### 10.1. Encryption Abstractions Differ from Authorization Abstractions

Example:

~~~text
Storage encryption:
  Protects stored data according to the key protection model.
  Does not itself decide which user may read plaintext.

Data access authorization:
  Decides which principal may read which object.
  Does not itself guarantee ciphertext is properly encrypted.

KMS Sign:
  Can keep private keys from leaving the boundary.
  Does not itself decide whether a transaction or payload is approved for signing.
~~~

A signing service with `KMS Sign` privileges can still become a **confused deputy** if callers send arbitrary payloads. A clearer contract is `signApprovedPayment(paymentId, verifiedContext)`, where the service retrieves the approval record, verifies status/amount/version, and selects the key for the right purpose.

### 10.2. "Using Vetted Primitives" Does Not Mean Hiding All Configuration

Business callers usually do not need to pick cryptographic algorithms. However, designers must still document confidentiality/integrity guarantees, key management, compatibility, and limits. **Clear abstractions hide dangerous details from callers who do not need them, but do not hide security assumptions from those responsible for the design.**

## 11. Example 4: Queue and Event Abstractions

A `publishEvent(event)` abstraction can lead developers to assume sending a message to a broker is like calling a reliable function. In practice, critical semantics exist:

- **Source:** which producer is allowed to publish to an `eventType`/topic?
- **Delivery:** can messages be duplicated, delayed, out of order, or lose acknowledgments?
- **Authority:** under which identity and data permissions does the worker execute?
- **Business state:** where are `approved`, `tenant`, and `resourceVersion` validated?
- **Retry:** transient errors differ from missing permissions; does replay bypass policy?
- **Side effect:** downstream may succeed before the consumer acks.
- **Idempotency:** which logical operations must not execute twice?

A clearer API can distinguish:

- `requestApprovedExport(jobId)` creates a job after verification.
- `dispatchCommittedOutboxEvent(outboxId)` only publishes events tied to committed state.
- `consumeExportJob(message, verifiedDeliveryContext)` verifies source and job registry before processing.
- `retryRecoverableJob(jobId)` handles transient errors within bounds; does not "force" bypass controls.

### 11.1. An Event Does Not Prove Business Authorization

~~~json
{
  "eventId": "evt-902",
  "eventType": "ReportExportRequested",
  "jobId": "job-77",
  "tenantId": "tenant-b",
  "approved": true
}
~~~

The `approved` field in the payload is just data until the consumer reconciles it against an authoritative source. A producer with publish rights can still have a bug or be compromised; DLQ replay can resend stale messages. **Consumer abstractions should not grant permissions based on an "internal event" label.**

### 11.2. Transactional Outbox and Abstraction Limits

An outbox can keep DB state and emitted events consistent if written in the same transaction; however, it does not itself guarantee that a side effect at a payment provider occurs only once. The contract must state the possibility of redelivery and require idempotency/reconciliation. Do not promise "exactly once" for the entire system simply because a broker offers a narrow-scope guarantee.

## 12. Example 5: Abstractions for HTTP Clients and External Integrations

An `http.fetch(url)` method looks harmless inside an internal service. However, if the URL is controlled by a user or plugin, it can create an SSRF path to metadata endpoints, admin APIs, or private networks.

### 12.1. Ambiguous Contracts and Ambient Privileges

~~~typescript
// INSECURE with arbitrary URL input and broad egress.
async function fetchForUser(userUrl: string) {
  return privilegedHttpClient.get(userUrl);
}
~~~

The function fails to express allowlists, redirect policies, address restrictions, destination authentication, data budgets, or secrets that might be sent to the URL.

### 12.2. Interfaces by Approved Operation

For example, replace it with `fetchApprovedInvoiceFromPartner(partnerId, invoiceRef)` and let the service resolve the endpoint from approved configuration. A tight scope can include:

- Server-side configured list of providers and endpoints.
- Verification of caller identity/capability.
- Restrictions on method, payload, redirects, and DNS/IP per the threat model.
- Not forwarding internal credentials to caller-chosen hosts.
- Timeouts, quotas, response sizes, and auditing.
- Validation and reconciliation of returned data against internal tenant/resource scope.

An HTTP wrapper named `safeFetch()` is **not enough** if it still accepts arbitrary URLs and follows redirects into internal networks.

## 13. Example 6: Plugin Hosts and Capability APIs

Plugins may be third-party code running close to the host. If the host hands `adminDb`, `storageClient`, or `secretManager` to a plugin, the API may be easy to use, but it blurs the boundary between **less-trusted plugin → privileged assets**.

A clearer capability interface can provide:

~~~typescript
type PluginCommand =
  | { action: "document.read"; documentHandle: string }
  | { action: "output.write"; bytes: Uint8Array };

async function handlePluginCommand(
  connection: AuthenticatedPluginSession,
  raw: unknown
) {
  const command = pluginCommandSchema.parse(raw);
  const invocation = await invocationRegistry.requireActive(connection);

  // Caller must not self-assert pluginId/tenantId/role in the command.
  const decision = await capabilityPolicy.evaluate({
    pluginId: invocation.pluginId,
    installationId: invocation.installationId,
    tenantId: invocation.tenantId,
    jobId: invocation.jobId,
    action: command.action,
    resource: command.action === "document.read"
      ? command.documentHandle
      : invocation.jobId
  });

  if (decision !== "ALLOW") return { status: 403 };

  return capabilityOperations.executeWithinScope(invocation, command);
}
~~~

This is **pseudocode**; a real implementation must validate handles/actions/resources server-side, data sizes, provenance, authentication channels, timeouts, quotas, revocation, runtime privileges, and direct network paths. A clear capability broker is insufficient if the plugin is still granted a full-access storage token.

### 13.1. An "Installed" Plugin Does Not Mean "Allowed Everything"

Plugin installation permission, user document permission, job execution permission, and secret usage permission are distinct decisions. Contracts should distinguish installation approval, invocation, and resource permissions. When an updated version requests new permissions, permission diffs and an appropriate approval mechanism must be checked.

## 14. Errors and Unknown States Are Part of the Abstraction

APIs should not be designed only for the happy path while leaving callers to interpret exceptions on their own. For sensitive operations, error states must **never imply granted permission**.

| State | Meaning | Typical safe behavior |
|---|---|---|
| **DENY** | Policy explicitly denies. | Execute no side effects; may return 403/404 per policy. |
| **NOT_FOUND** | Object not found within permitted scope. | Disclose no extra information outside authorization. |
| **UNAUTHENTICATED** | Identity not verified. | Grant no access; require authentication per flow. |
| **BAD_INPUT** | Data fails schema/size validation. | Reject early; do not try reinterpreting into another command. |
| **INDETERMINATE** | Missing policy info or cannot decide reliably. | Do not run sensitive actions; retry/temporary error per policy. |
| **DEPENDENCY_UNAVAILABLE** | KMS/DB/policy/network failure. | Do not fall back to broad-privilege backends/credentials. |
| **CONFLICT/STALE_VERSION** | Object state/version changed after check. | Require re-read/re-evaluation; do not reuse stale ALLOW. |
| **UNKNOWN_OUTCOME** | External API may have executed but response was lost. | Reconcile/idempotency before retry; do not blindly resend. |

### 14.1. Why Booleans Easily Hide Semantics

An `isAuthorized()` function returning `true`/`false` may suffice for simple policies, but if it throws an exception on policy timeout and a caller catches all errors into `true`, the abstraction is no longer safe. A result type with explicit branches can be used, requiring callers to handle every case.

### 14.2. Fail Secure Does Not Mean Shutting Everything Down

When private download authorization cannot be evaluated, do not return data. However, public endpoints that do not depend on that policy can continue operating if designed independently. Fail secure means **granting no new capability without evidence**, not a blanket rule that "any error crashes the entire system".

## 15. Time, Races, and Permission Changes

A security abstraction may be right when a request starts yet wrong when the side effect occurs.

### 15.1. TOCTOU: Time-of-Check to Time-of-Use

Example:

1. Policy confirms the user is allowed to refund 1 million VND for transaction version 4.
2. The system stores `ALLOW`.
3. Another request modifies the transaction amount or status to version 5.
4. A worker uses the stale `ALLOW` to refund 10 million VND.

**The abstraction `authorizeRefund(paymentId)` does not make clear which version and content it approved.** A proper contract can bind `paymentId`, `amount`, `currency`, `version`, approval, and expiration; executing via conditional state transitions and idempotency.

### 15.2. Decision Caches Must Be Scoped

An `ALLOW` cache keyed solely by `resourceId` can apply user A's permission to user B. Cache keys or invalidation policies must account for attributes that genuinely affect the decision: subject, action, tenant, resource, state, `policyVersion`, group membership, and TTL.

There is no single cache key formula valid for every policy. **Clear abstractions must document and protect cache assumptions**, especially with immediate revocation or multi-tenant data.

### 15.3. Redefining Permissions for Long-Running Jobs

When a user creates an export today and a worker runs hours later, you must define:

- Is job creation permission different from job execution permission?
- If the user loses their role, should the job continue or be canceled?
- If output is still generated, who may download it?
- How long does an issued presigned URL remain valid?
- Do retries/replays need to check current state?

An API like `execute(jobId)` lacking a decision-time specification can cause teams to implement conflicting behavior.

## 16. Outputs and Side Effects Must Be in the Contract

Many abstractions focus solely on input validation. In security, **output is part of the capability**:

- Read APIs may return more sensitive fields than policy permits.
- List/search queries may leak records, snippets, or counts from other tenants.
- Exports may write files to a public bucket.
- PDFs or CSVs from plugins may contain dangerous content.
- Logs may inadvertently record access tokens, presigned URLs, or PII.
- Notifications may send content to email recipients chosen by a low-privilege user.
- Error responses may leak stack traces, connection strings, or resource metadata.

For example, policy returns `ALLOW` with a constraint **only view `title` and `createdAt`**. If the API returns the full record including `salary` and `secretNote`, enforcement has exceeded the decision. **Mandatory obligations/restrictions must be enforced**, not dropped because a wrapper simplifies the response.

### 16.1. Side Effects Before Authorization Are a Design Flaw

An API that returns 403 yet already published an event, wrote a file, called a provider, or sent an email still violates the invariant. Tests must observe **final state and downstream calls**, not only the response.

### 16.2. Abstractions Should Expose Write Impact and Transaction Scope

For operations like `createRefundRequest` or `writeExportFile`, transaction boundaries, idempotency, retries, timeouts, and uncertain outcomes must be clarified. Do not name a function `submit()` and leave callers assuming the operation always atomically succeeded or is guaranteed exactly once.

## 17. Designing Abstractions Around Real Data Models and Permissions

An understandable abstraction does not necessarily mirror a DB table or REST endpoint directly. In security domains, start from **business capabilities**:

| Need | Ambiguous abstraction | Abstraction expressing real capability |
|---|---|---|
| View report | `db.query(sql)` | `readReportForPrincipal(principal, reportId)`. |
| Create export | `enqueue(jobPayload)` | `requestReportExport(principal, reportId, approvedOptions)`. |
| Sign transaction | `kms.sign(keyId, bytes)` | `signApprovedPayment(paymentId, operationId)`. |
| Access file | `getObject(bucket, key)` | `openAuthorizedDocument(principal, documentId)`. |
| Call provider | `fetch(url, token)` | `fetchInvoiceFromApprovedProvider(partnerRef)`. |
| Process file via plugin | `executePlugin(pluginId, arbitraryContext)` | `invokePluginForSelectedDocument(installationId, documentId)`. |
| Write audit | `logger.info(payload)` | `recordSecurityEvent(eventType, minimalMetadata)`. |
| Change role | `updateUser(userId, patch)` | `grantTenantRole(authorizedAdmin, targetUser, role)`. |

The right-hand names are **contract examples**, not mandatory API names. Notably, they **do not accidentally expose low-level operations broader than the intended purpose**.

### 17.1. No Need to Ban Every Low-Level API

An internal data platform library may need to query a DB or KMS on approved requests. However, you must **restrict who can access low-level APIs** and ensure business callers use narrow interfaces. Do not let plugins, users, or low-privilege workers freely choose SQL, `keyId`, roles, or sensitive paths without valid justification.

### 17.2. Avoid Abstractions That "Look Safe While Secretly Using Admin"

A wrapper that checks permissions at the application layer while using a full-privilege credential underneath still has a large blast radius if the service is compromised. Combine DB roles/RLS, storage IAM, network policies, KMS key permissions, and isolation to bound technical privileges relatively independently.

## 18. End-to-End Case Study: Standardizing the Export Service Abstraction

Suppose a multi-tenant SaaS platform has a report export feature:

- User A may only export report A-17.
- User B has permission on B-93.
- Export worker runs in the background and reads several database tables.
- Result files are stored privately and downloaded via an API.
- The system has legacy APIs, GraphQL, scheduled jobs, and a DLQ replay tool.

### 18.1. Initial Design

~~~mermaid
flowchart TD
    U["User / client"]
    API["REST, GraphQL, legacy"]
    Q["Shared queue"]
    W["Generic export worker + admin credential"]
    DB[("Multi-tenant DB")]
    ST[("Shared bucket")]
    U --> API
    API -->|"reportId + tenantId from body"| Q
    Q --> W
    W -->|"read any report"| DB
    W -->|"write path from message"| ST
    U -. "guess jobId or object URL" .-> ST
~~~

Dangerous assumptions:

- Callers are allowed to choose `tenantId`.
- The worker trusts that messages in the queue are already authorized.
- The shared worker uses DB admin privileges.
- Storage keys are determined by the payload.
- Downloads do not verify ownership.
- Legacy APIs or replays can skip authorization steps.

The name `genericExportJob()` expresses none of these risks.

### 18.2. Design by Capability and Clear Contracts

~~~mermaid
flowchart TD
    U["Tenant A User"]
    API["Export API: verify principal + report permission"]
    REG[("Approved job registry / outbox")]
    Q["Queue: jobId"]
    W["Export worker: verify state + scope"]
    P["Authorization policy"]
    DB[("Scoped data access / DB role")]
    OUT[("Private output per job")]
    DL["Download broker: current permission"]
    AUD[("Audit")]
    U -->|"report A-17"| API
    API --> P
    API -->|"persist approved scope"| REG
    REG --> Q
    Q --> W
    W -->|"read server-side job"| REG
    W --> P
    W --> DB
    W -->|"write private object"| OUT
    U --> DL
    DL -->|"authorize job output"| OUT
    API --> AUD
    W --> AUD
    DL --> AUD
~~~

Key abstractions and contracts:

| Capability | Preconditions | Post-success state | On error |
|---|---|---|---|
| **requestExport** | Verified principal, authorized report, valid quota. | Job registry holds requester/scope and outbox in same transaction per design. | No unauthorized job created. |
| **executeApprovedExport** | Valid producer/job, state/version, policy, idempotency. | Private output per job, appropriate ledger state. | No data leak; bounded retry/reconciliation. |
| **downloadExport** | Current caller has permission on job and file. | Returns file or object/TTL-scoped capability. | Never returns out-of-scope object. |
| **replayExportJob** | Authorized operator, job still valid, idempotency. | Runs through the same worker enforcement. | Never uses replay as a force-bypass around policy. |
| **auditExport** | Minimal metadata from verified sources. | Records requester, executor, action, resource, and outcome. | Per mandatory audit policy; never logs secrets. |

### 18.3. Assigning Owners

- API team: job creation permissions and trusted principal sources.
- Worker team: state/authorization enforcement at execution time and idempotency.
- Data team: DB roles, query scope, tenant isolation.
- Platform team: broker ACLs, workload identity, storage IAM, network, quotas.
- Security/product owner: business policies, revocation rules, residual risk.
- QA/SRE: negative tests, fault injection, auditing, and recovery.

A clear abstraction has **an owner and a contract**, not an unowned promise.

## 19. Clear Abstractions Review Process Before Implementation

A review session can follow ten steps:

1. **List sensitive capabilities:** reading PII, exporting, refunding, granting permissions, signing, decrypting, deleting data, admin access.
2. **Identify callers and threat model:** users, tenants, services, plugins, partners, workers, developers/CI-CD, and what they can control.
3. **Map trust boundaries:** client/API, API/data, queue/worker, plugin/host, service/KMS, deployment/control plane.
4. **Inventory public/internal APIs and capabilities:** who can call them, under what identity; are any generic APIs overly broad?
5. **Write the security contract:** preconditions, action, resource, trusted attributes, postconditions, invariants, failure behavior.
6. **Verify authoritative data:** where do subject/tenant/owner/state/version come from; can they be spoofed or stale?
7. **Check side effects and bypass paths:** direct DB/storage, GraphQL, export, admin, DLQ, plugins, backups, and caches.
8. **Examine timing and failures:** timeouts, retries, revocation, caching, TOCTOU, races, crashes, and external unknown outcomes.
9. **Test with low-privilege identities:** negative tests and fault injection at every boundary, observing final side effects.
10. **Record ADR and ownership:** chosen abstraction, trade-offs, guarantee limits, controls, and review trigger dates.

### 19.1. Per-API Review Questionnaire

| Question | Good answer | Risk indicator |
|---|---|---|
| What does the function do? | One clear operation on an action/resource. | `doEverything()`, `runCommand(anything)`, `getAnything()`. |
| Who calls it? | Principal/workload with a clear authentication source. | Caller self-asserts role, tenant, or service name. |
| What is the scope? | Specific resource/job/tenant, proper policy. | Wildcard, global admin, or arbitrary path. |
| Where is the decision made? | PDP/business logic with authoritative data sources. | "The gateway already handled login." |
| Where is it enforced? | PEP close to side effects, plus DB/IAM limits. | Only logs the decision and proceeds anyway. |
| How are errors handled? | Explicit states, never opens access. | Catches exceptions and falls back to ALLOW/force/infinite retry. |
| Do permissions expire? | Clear TTL, version, revocation, and job lifecycle. | Perpetual ALLOW/token/job. |
| Are there alternate paths? | All entry points inventoried and tested. | "That path is internal-only, so skip it." |
| Can guarantees be measured? | Tests inspect DB/storage/provider outcomes and audit logs. | Only asserts a 403 HTTP response. |

## 20. Test Matrix: Is an Abstraction Truly Clear and Safe?

Use test accounts, data fixtures, and scoped service credentials in an authorized environment. The IDs below are suggestions for turning contracts into verification, not a mandatory list for every system.

| ID | Test condition | Expected outcome |
|---|---|---|
| **CA-01** | Tenant A user reads tenant B document via main API. | Returns no unauthorized content or metadata. |
| **CA-02** | User A reads same-tenant document outside their assignment. | Object-level permission enforced, not just tenant. |
| **CA-03** | Client sends `isAdmin=true` or `X-Tenant=B`. | Server never treats self-asserted claims as identity/permission. |
| **CA-04** | Token has valid signature but wrong audience. | API rejects per authentication contract. |
| **CA-05** | Policy returns `DENY`. | No side effects created, even before the response. |
| **CA-06** | Policy timeout/`INDETERMINATE`. | Never turns into `ALLOW` for sensitive operations. |
| **CA-07** | PDP returns `ALLOW` with mandatory field mask. | Output contains no restricted fields. |
| **CA-08** | PEP does not understand a mandatory obligation. | Never returns broader data than policy allows. |
| **CA-09** | User A populates cached `ALLOW`, then B calls same resource. | Never misapplied across subjects/contexts. |
| **CA-10** | Permission revoked while cache/grant/job remains. | Behavior matches published revocation/TTL contract. |
| **CA-11** | Resource version changes between check and use. | Stale `ALLOW` not used for a different mutation. |
| **CA-12** | Unauthorized call to PDF/export/GraphQL/legacy API. | No authorization bypass path exists. |
| **CA-13** | Low-privilege producer publishes sensitive message. | Broker/consumer verifies source and state. |
| **CA-14** | Replay of a `DENY` or expired job. | Retry/DLQ never opens access. |
| **CA-15** | Worker uses test credentials to read another tenant's DB. | DB/IAM restricts access per contract. |
| **CA-16** | Guessing another user's `jobId` or output URL. | Download broker/storage blocks unauthorized access. |
| **CA-17** | Plugin invokes an ungranted capability. | Host rejects without exposing secrets/host APIs. |
| **CA-18** | Plugin reuses a handle from an old job/other tenant. | Binding and expiry block reuse. |
| **CA-19** | User-controlled URL points to metadata/private IP. | HTTP abstraction/egress protects per threat model. |
| **CA-20** | Caller requests KMS Sign with unauthorized key or payload. | No unauthorized signature created. |
| **CA-21** | DB pool reuses tenant A session for B after exception. | Context reset/transaction scope intact; no data leak. |
| **CA-22** | External provider succeeds but response times out. | Idempotency/reconciliation prevents duplicate side effects. |
| **CA-23** | Parser receives oversized/malicious file or plugin loops CPU. | Resource limits contain impact within target bounds. |
| **CA-24** | Runtime service tries to modify IAM, secret policy, or backups. | Infrastructure privileges constrained; no indirect escalation. |
| **CA-25** | Low-privilege deployer tries to elevate workload permissions. | Control-plane policy/review blocks change. |
| **CA-26** | Error/log contains token or sample document data. | No secrets/PII leaked outside logging policy. |
| **CA-27** | API returns 403 after enqueueing/calling storage in simulated bug. | Test detects side effect rather than checking response alone. |
| **CA-28** | Valid `ALLOW` path for user B. | Control test proves the system actually functions. |

### 20.1. Example Negative Test for Document Read Contract

~~~typescript
test("document abstraction never returns out-of-scope data", async () => {
  const userA = fixtures.verifiedPrincipalTenantA;
  const documentB = fixtures.privateDocumentTenantB;

  const result = await documents.readAuthorized({
    principal: userA,
    documentId: documentB.id,
    action: "document.read"
  });

  expect(result.kind).toBe("NOT_FOUND_OR_DENIED");
  expect(await storage.wasReadForUnauthorizedCaller(
    userA.userId, documentB.id
  )).toBe(false);
  expect(await audit.containsSensitiveDocumentBody(documentB.id)).toBe(false);
});
~~~

This is a **model test**, not a real SDK. If the PEP is allowed to read **minimal metadata** for authorization, tests must distinguish legitimate metadata lookups from returning content or accessing protected data without authorization. Include an `ALLOW` control test to avoid false passes when the service or test environment is not actually running.

### 20.2. Property-Based Testing and Fault Injection

For multi-tenant resources, generate test suites across varied principals, actions, `documentId`s, owners, tenants, states, and roles. General invariant: **without a valid `ALLOW`, protected data/side effects must never occur**.

Inject faults at key points: before loading metadata, after policy returns `ALLOW`, after reserving a job, before calling a provider, after provider success but before writing the ledger, and before acking a message. Verify that the abstraction preserves semantics for idempotency, state, data, and recovery.

## 21. Trade-offs in Designing Security Abstractions

### 21.1. Overly Generic Interfaces

A `GenericResourceService` with read/write/delete/execute and arbitrary action parameters enables fast reuse, but easily becomes a confused deputy when sharing a strong identity. When groups need different privilege levels, consider **splitting APIs by capability and business domain** rather than merely adding a permission parameter.

### 21.2. Overly Narrow Interfaces

Too many methods differing by a single field, or duplicated policies, also cause behavioral drift. You can group operations that share the same **true permission semantics**, while keeping decision inputs in the contract. Do not merge `readPublicInfo` and `exportSensitiveData` "for cleanliness" when protection levels differ.

### 21.3. Centralized or Distributed Policy?

A shared PDP standardizes logic but increases dependencies, latency, and blast radius if misconfigured. An embedded policy engine reduces network hops but requires version, freshness, and update controls. Choose based on requirements; **do not equate a multi-service architecture with security correctness**.

### 21.4. Performance and Availability

Per-resource authorization can add latency. Optimize via batch evaluation, protected queries/filters, DB RLS, properly scoped caching, and policy bundles instead of dropping permission checks. When caching, decide acceptable TTLs and revocation windows.

### 21.5. Abstractions Do Not Eliminate Accepted Risks

Even a good interface can suffer from implementation bugs, overly broad IAM settings, malicious dependencies, or a compromised control plane. The goal is to make boundaries **clear, hard to misuse, and verifiable**, not to promise a single API stops every attack class.

## 22. Sample ADR: Redesigning the `DocumentAccess` Abstraction

~~~text
Title:
  Design a tenant-protected document read/export abstraction

Problem:
  getFile(fileId) does not specify caller, action, tenant, or policy errors.
  Multiple endpoints and workers call storage/DB clients directly.

Assets:
  Tenant A/B documents, PII, export files, object storage,
  user sessions, service credentials, audit logs, and backups.

Threat model:
  Users may guess IDs, tamper with requests, and call side routes.
  Producers/plugins/workers may send bad messages or be compromised.
  Attacker is not assumed to have cloud root; indirect escalation checked separately.

New abstraction:
  readAuthorizedDocument(principal, documentId)
  requestApprovedExport(principal, reportId)
  executeApprovedExport(jobId, deliveryContext)
  downloadAuthorizedExport(principal, jobId)

Contract:
  Principal from authenticated channel, action from server operation.
  Resource/tenant/owner/state/version from authoritative source.
  Only valid ALLOW + applied obligations produce side effects.
  DENY/ERROR leaks no data and grants no new permission.
  Jobs/capabilities bind scope, expiry, idempotency, and revocation policy.

Enforcement points:
  API, worker, download, and GraphQL/legacy/replay paths.
  DB roles/RLS, storage IAM, private output, producer ACLs.
  No admin DB/secrets or generic commands exposed to callers.

Timing and failures:
  Context/version-scoped cache, TTL, and invalidation.
  Version/state guards against TOCTOU.
  Unknown external outcome -> reconciliation before retry.
  No fallback to broad-privilege credentials.

Governance:
  Security + domain owner review contract and policy.
  Policy/CI-CD/IAM modification separated from runtime worker.
  Audit requester, executor, action, resource, decision, outcome.

Evidence:
  CA-01..CA-28, ALLOW control tests, negative/fault tests,
  verification of DB/storage/downstream and effective runtime credentials.

Residual risks:
  Misconfigured policy/source metadata, DB superuser remaining on other tasks,
  third-party dispatched data hard to revoke, runtime/CI-CD compromise.
  Record owner, impact level, and re-review date.
~~~

An ADR documents **why the abstraction was chosen and its limits** so future changes do not accidentally break the contract simply because the code still compiles.

## 23. Common Misconceptions

**"Clear abstraction just means choosing readable method names."** Good names are one part; you also need preconditions, permission scope, side effects, error semantics, and tests.

**"Wrapping the DB in a repository makes data leaks impossible."** If the repository does not check tenant/resource or its credential allows arbitrary queries, encapsulation does not replace authorization.

**"An interface typed with `VerifiedPrincipal` means the input is already authenticated."** A type does not prove runtime provenance; context must come from a trusted boundary.

**"A verified token is enough to access resources."** Token verification differs from action/resource authorization. A valid signature with the wrong audience or missing scope must still be rejected.

**"KMS Sign automatically guarantees every signature is legitimate."** KMS protects the key and enforces technical permission per policy; business logic must still validate the transaction/approval.

**"A `safeFetch` helper always stops SSRF."** You must control URLs, redirects, resolved addresses/connections, credentials, and egress. A function name does not replace enforcement.

**"A boolean `ALLOW` works for every operation."** Decisions are scoped to subject/action/resource/context/version/time. Reusing one out of scope creates a bypass.

**"If the PDP fails, the API can allow access to boost availability."** That creates new capability without proof of permission. Design analyzed fallbacks instead of failing open.

**"Once an event is in the queue, just execute it."** Messages can be forged, stale, or duplicated; consumers must verify source, state, authorization, and idempotency.

**"Containers isolate plugins, so giving a plugin an admin token is fine."** The plugin can still exercise that admin token within its valid scope. Runtime isolation does not replace least privilege.

**"Caching is outside the security contract."** Reusing cached `ALLOW` decisions or responses out of context can leak data or preserve revoked access.

**"The more an abstraction hides, the better."** Hiding implementation details is good; **hiding security preconditions or guarantee limits** makes callers misuse the API.

**"If one layer authorizes, other layers do not need permission limits."** The data plane, storage, downstream services, and control plane have direct and indirect paths. Defense in depth requires designing for blast radius.

## 24. Self-Assessment Questions

1. How does a clear abstraction differ from a simple wrapper? List at least four elements of a security contract.
2. Why does `getFile(fileId)` fail to adequately express access permissions in a multi-tenant SaaS?
3. How do abstraction, encapsulation, and layering complement each other, and why do they not automatically form a security boundary?
4. An API named `getAuthorizedData` uses DB admin privileges to return all records. What must be inspected beyond the function name?
5. How does token verification differ from resource authorization? How should a validly signed token with the wrong audience be handled?
6. Why is a client-sent `tenantId` still untrusted input even when properly formatted?
7. A PDP returns `ALLOW` with a field mask; the PEP drops the field mask. Which abstraction violated its contract?
8. Why should a policy timeout not be treated as "no restrictions"?
9. Give a business API clearer than generic `kms.sign(keyId, bytes)` and explain why.
10. Does a webhook with a valid signature automatically authorize a refund or role grant?
11. In a plugin host, why does an opaque handle need scope, TTL, and invocation binding?
12. An export worker receives a message with `approved=true`. Which conditions must be verified before reading the DB?
13. When a broker redelivers a message after a timeout, where can "exactly once" be misunderstood?
14. What risks does an HTTP client taking a user-supplied URL create? When should a narrow operation with server-configured endpoints be used?
15. How can caching authorization decisions by `documentId` transfer permissions from user A to B?
16. How does TOCTOU alter the validity of an `ALLOW` decision before side effects occur?
17. Why can an API returning 403 still violate an invariant if it already created a file beforehand?
18. In the SaaS export example, distinguish the contracts of `requestExport`, `executeApprovedExport`, and `downloadExport`.
19. A user's role was revoked while an old job is still queued. Which authorization decision points must be defined?
20. If every service shares an admin role, is a clear interface enough to limit blast radius when a worker is compromised?
21. When reviewing an abstraction that processes PII, what output/logging issues must be checked?
22. Give an example where an overly generic abstraction causes a confused deputy, and show how to constrain it.
23. Write five negative tests proving a `DocumentAccess` abstraction cannot be bypassed via alternate paths.
24. What assumptions, limits, enforcement privileges, errors, and evidence should an ADR for a security abstraction document?

**Conclusion:** A **clear abstraction** is an interface and model design where **capabilities, permissions, trust boundaries, data, side effects, and failure behavior all have unambiguous semantics**. A good abstraction hides unnecessary implementation details without concealing security preconditions; it encourages safe usage, scopes privileges to purpose, enforces policy at the point of effect, and states what it does not guarantee. By combining clear contracts with secure defaults, least privilege, fail secure, complete mediation, defense in depth, and bypass-path testing, teams reduce bugs caused by implicit assumptions and **review architectural decisions before implementation**.
