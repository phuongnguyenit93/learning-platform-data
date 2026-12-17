# Separating Secure Operations from Raw Operations

A document management application lets users download files they are permitted to read. Initially the development team creates `downloadDocument(user, documentId)` to authenticate the user, check permissions on the document, and then fetch content from object storage. Later, for code reuse, they also expose `storage.getObject(key)` to controllers, workers, and helper tools.

A new endpoint accepts `documentId` from the client, looks up `storageKey` in the database, and calls `storage.getObject(storageKey)` directly. This endpoint passes functional tests, yet completely skips checking **whether the caller has permission to read that specific document**. Any logged-in attacker need only swap the ID to download another tenant's files.

The bug is not using object storage: reading bytes by key is a necessary infrastructure capability. The bug is **exposing a raw operation as if it were a secure operation**, letting new code access protected assets without going through the security contract.

In the **Clear Abstractions** chapter, **"Separating Secure Operations from Raw Operations"** focuses on designing APIs and modules with explicit security semantics: **business-facing capabilities are exposed only as operations that enforce mandatory preconditions; raw operations remain confined within controlled infrastructure boundaries**.

This lesson belongs to the *Secure Design Principles* module, connecting to **least privilege, secure defaults, defense in depth, and fail-secure error handling**. We will map trust boundaries, shrink the attack surface, and review architectural decisions prior to implementation.

> **Core invariant:** a caller cannot achieve the same sensitive effect through a less-protected raw API than through the secure API, unless it is an explicitly designed, bounded, and audited special privilege.

## 1. What Are Secure Operations and Raw Operations?

### Raw Operations: Performing a Technical Task Without Understanding Business Permissions

A **raw operation** is a direct technical-layer operation, such as:

- `blobStore.getObject(storageKey)`: fetch bytes by storage key.
- `db.execute(sql, params)`: execute a database query.
- `paymentSdk.refund(paymentId, amount)`: invoke a partner API.
- `queue.publish(topic, payload)`: publish a message.
- `httpClient.fetch(url)`: open a network connection.
- `kms.decrypt(ciphertext)`: decrypt using a KMS key via technical privileges.
- `fileSystem.readFile(path)`: read a file at a path.

These operations are **not inherently wrong or insecure**. They provide capabilities the system needs. However, they typically do not know **who is requesting**, **what they are permitted to do**, **which objects are protected**, or **which business rules must hold**.

### Secure Operations: Expressing Protected Actions with a Concrete Contract

A **secure operation** is a capability exposed to business or service callers with **defined security semantics**:

- `readDocument(actor, documentId)`: read only the document the actor is authorized to read.
- `approveInvoice(actor, invoiceId)`: approve an invoice within permitted scope and state.
- `requestRefund(actor, paymentId, reason)`: verify permission, limits, and state before issuing a refund command.
- `createTenantExport(actor, requestedIds)`: create an export job covering only authorized data.
- `fetchApprovedPartnerResource(resourceRef)`: call only approved partners/destinations.
- `decryptForAuthorizedUse(actor, resourceId)`: decrypt content solely for an authorized purpose.

A secure operation may invoke several raw operations internally. The difference is that **callers cannot bypass the conditions that the secure operation must enforce**.

### Side-by-Side Comparison

| Aspect | Raw operation | Secure operation |
| --- | --- | --- |
| Primary question | "How do I execute this technical task?" | "Who may perform which action on which resource?" |
| Typical inputs | `key`, `path`, `SQL`, `URL`, `payload` | Verified principal, explicit action, resource ID, context |
| Aware of tenant/owner? | Usually not | Must evaluate when impacting permissions |
| Aware of business policy? | Usually not | Yes, or invokes authoritative policy |
| Missing-permission handling | No permission semantics | Rejects; zero unauthorized side effects |
| Exposed to user-facing code? | Only when genuinely safe per contract and privilege scope | Yes, via authenticated entry points |
| Example | `storage.get(key)` | `documents.read(actor, id)` |

**Simply prefixing `secure` or renaming a function does not create security.** Contracts must be enforced by verifiable authorization decisions and technical constraints.

## 2. Why Does Clear Abstraction Matter for Security?

**Clear abstractions** help callers understand **what an operation permits, which preconditions must hold, and what it guarantees upon completion**.

An ambiguous abstraction can hide that a function queries the database with admin credentials or assumes permission checks are "the controller's job". When code is reused from a GraphQL resolver, worker, webhook, or admin tool, that assumption breaks easily.

For instance, this API is overly broad:

```ts
repository.update(table, id, arbitraryFields);
```

If any module can call it, an invoice-editing path can alter `tenantId`, `approvedBy`, or `isAdmin` even without privilege over those fields.

Business APIs with clearer semantics:

```ts
invoices.updateDraftDescription(actor, invoiceId, description);
invoices.approve(actor, invoiceId, approvalContext);
```

Both operations still require trustworthy implementations. However, the contract distinguishes **editing a draft description** from **approving**, enabling separate permissions, tests, and auditing for each action.

### Three Goals at Once

1. **Reduce confusion:** developers do not have to remember manual permission checks before every raw API call.
2. **Eliminate bypass paths:** new entry points cannot easily reach a privileged capability outside the contract.
3. **Bound impact:** if a secure operation has a bug, IAM/DB/storage still constrains the raw adapter's scope.

This is **secure by default**: normal usage paths are already protected rather than relying on an optional `requireAuthorization=true` flag callers might forget.

## 3. Distinguishing Logical Boundaries from Real Security Boundaries

Splitting classes into `RawDocumentStore` and `SecureDocumentService` is only source organization. It **does not create a real security boundary** if:

- Any controller can import and instantiate `RawDocumentStore`.
- All services share the same overly broad DB/storage credentials.
- Any worker can enqueue jobs running with admin privileges.
- A low-privilege principal can alter the dependency injection container or policy config.
- Another endpoint accesses the database or public object URLs directly.

### Target Access Graph

```mermaid
flowchart TD
    API[REST/GraphQL/CLI entrypoints] --> S[Secure operation]
    W[Worker with verified job context] --> S
    S --> P{Authorization and domain policy}
    P -->|ALLOW| R[Internal raw adapter]
    P -->|DENY or error| X[Reject, no side effects]
    R --> D[(DB / Storage / Partner)]
    API -. Do not expose directly .-> R
    W -. Do not bypass policy .-> R
```

**Libraries, modules, and access modifiers are only one part.** Runtime protection also requires scoped credentials, DB/IAM permissions, proper configuration, tenant isolation, and tests across real call paths.

## 4. Identifying Assets That Require Secure Operations

Not every raw operation needs a complex business layer. Start with **actions that can affect confidentiality, integrity, availability, or another party's rights**.

| Asset / side effect | Raw capability | Secure operation to expose |
| --- | --- | --- |
| Private documents | `getObject(key)` | Read documents authorized by object/tenant |
| Invoices | `UPDATE invoices ...` | Modify allowed fields in valid states |
| Payment approvals | `setStatus(APPROVED)` | Approve within limits and separation of duties |
| Accounts/roles | `insertRoleGrant(user, role)` | Grant roles within actor's administrative scope |
| Refunds | `provider.refund(id, amount)` | Request refunds with permission, idempotency, limits |
| Data reports | `SELECT * FROM ...` | Export rows/fields within verified scope |
| KMS / secrets | `decrypt(ciphertext)` | Decrypt for approved purpose and resource permission |
| HTTP client | `fetch(url, headers)` | Call approved hosts/operations with audience-bound tokens |
| Queue | `publish(topic, payload)` | Create jobs with verified permission, state, and scope |
| Filesystem | `readFile(path)` | Read valid resources within sandbox and caller permissions |

An API must do more than identify **object types**. It must separate **actions**: viewing a document does not imply permission to download originals, share, edit, or delete; creating a payment does not imply permission to refund.

## 5. End-to-End Example: Multi-Tenant Private Documents

Suppose a document-management SaaS has:

- User A in `tenant_A`, allowed to read `document_A1`.
- User B in `tenant_B`, allowed to read `document_B1`.
- Document metadata in DB: `id`, `tenant_id`, `classification`, `storage_key`, `version`.
- Actual file bytes in private object storage.
- Access paths: REST, GraphQL, preview worker, and admin tools.

### Invariants to Preserve

**Invariant 1:** no actor receives document bytes without `document.read` permission or an equivalently scoped valid capability.

**Invariant 2:** knowing an ID or `storageKey` is never a license to download data.

**Invariant 3:** privileges on a parent tenant or project do not automatically grant access to child documents with stricter ACLs.

**Invariant 4:** no entry point calls the raw store to return content to users while skipping permission checks.

**Invariant 5:** denied access never produces signed URLs, public cache entries, or out-of-scope exports.

**Invariant 6:** when policy cannot be verified, never fall back to granting access just because the raw path still works.

## 6. Anti-Pattern: Exposing Raw Storage in a Controller

```ts
// INTENTIONALLY WRONG: knowing documentId suffices to download.
app.get("/api/documents/:id/download", requireLogin, async (req, res) => {
  const document = await documentMetadata.findById(req.params.id);
  if (!document) return res.sendStatus(404);

  const bytes = await blobStore.getObject(document.storageKey);
  return res.send(bytes);
});
```

`requireLogin` proves only that the user is logged in. `findById` may return metadata from another tenant. `blobStore.getObject` uses infrastructure privileges and has no idea who is allowed to read.

Another variant drops metadata altogether:

```ts
// INTENTIONALLY WRONG: turns raw object key into a public API.
app.get("/api/raw-file", requireLogin, async (req, res) => {
  const bytes = await blobStore.getObject(req.query.key);
  res.send(bytes);
});
```

If another document's `key` is reachable, any logged-in account becomes a file-reading proxy using server credentials.

**Unpredictable UUIDs or hidden routes do not solve this.** Server-side authorization must be enforced on the exact resource.

## 7. Designing a Secure Document Operation

Protection can follow six steps:

1. Receive a **verified principal** from a trusted entry point.
2. Determine the principal's tenant/organization scope from authoritative data.
3. Look up resource metadata within scope; never trust client-sent owner/tenant.
4. Evaluate **actor + action + resource + context**.
5. Only when the decision is explicitly `ALLOW`, call raw storage using the key from verified metadata.
6. Return content/stream under designed display, cache, audit, and lifecycle constraints.

### TypeScript Pseudocode

```ts
type Actor = {
  userId: string;
  activeTenantId: string; // Verified by trusted identity/tenant service
};

type DocumentMeta = {
  id: string;
  tenantId: string;
  storageKey: string;
  classification: "PUBLIC" | "INTERNAL" | "RESTRICTED";
  state: "ACTIVE" | "DELETED";
  version: number;
};

interface DocumentMetadataPort {
  findInTenant(id: string, tenantId: string): Promise<DocumentMeta | null>;
}

interface ObjectBytesPort {
  get(key: string): Promise<Uint8Array>;
}

interface DocumentPolicy {
  evaluate(input: {
    actor: Actor;
    action: "document.read";
    document: DocumentMeta;
  }): Promise<"ALLOW" | "DENY" | "INDETERMINATE">;
}

function createAuthorizedDocumentReader(deps: {
  metadata: DocumentMetadataPort;
  objects: ObjectBytesPort;
  policy: DocumentPolicy;
  audit: { record(event: object): Promise<void> };
}) {
  return {
    async read(actor: Actor, documentId: string): Promise<Uint8Array> {
      const doc = await deps.metadata.findInTenant(
        documentId,
        actor.activeTenantId
      );
      if (!doc || doc.state !== "ACTIVE") {
        throw new ResourceUnavailable();
      }

      const decision = await deps.policy.evaluate({
        actor,
        action: "document.read",
        document: doc
      });
      if (decision !== "ALLOW") {
        throw new AccessDenied();
      }

      // storageKey comes from trusted metadata; never from the client.
      const bytes = await deps.objects.get(doc.storageKey);
      await deps.audit.record({
        actorId: actor.userId,
        action: "document.read",
        documentId: doc.id,
        tenantId: doc.tenantId,
        decision: "ALLOW"
      });
      return bytes;
    }
  };
}
```

**This is architectural pseudocode, not a drop-in production library.** A real system needs runtime actor/context authentication, file size bounds, streaming, audit failure handling, classification checks, response headers, caching, URL signing, permission changes, and resource versioning per policy.

Core takeaway: **expose only the secure document reader to entry points**; never inject `ObjectBytesPort` into every controller or business module.

### Thin Controllers Without Reimplementing Security

```ts
app.get("/api/documents/:id/download", async (req, res) => {
  const actor = await requireVerifiedActor(req);
  const documentId = parseDocumentId(req.params.id);

  // Reader is a guarded use-case API; controller never touches raw store.
  const data = await documents.read(actor, documentId);
  res.type("application/octet-stream");
  res.setHeader("Cache-Control", "private, no-store");
  res.send(data);
});
```

Example cache headers fit private documents that should not linger in client caches; in practice choose `Content-Type`, `Content-Disposition`, CSP/`nosniff`, and format-specific rendering controls so untrusted content cannot execute as scripts. **Content headers never replace authorization.**

## 8. Secure Operation Contracts Must Be Clearer Than Method Names

A contract can specify:

```text
Operation: DocumentReader.read(actor, documentId)

Preconditions:
  - actor is authenticated and tenant context is valid
  - documentId is parsed; never infer permission from ID
  - metadata is within actor's scope and from a trusted source
  - document.read policy returns ALLOW
  - document is in a readable state

Postconditions on success:
  - only the authorized document's content is returned
  - no out-of-contract links/public caches are issued
  - audited per policy with correlation ID

Postconditions on denial:
  - no unauthorized bytes/links/capabilities issued
  - no sensitive side effects triggered
  - response reveals no metadata unless policy permits

Failure behavior:
  - missing identity, policy timeout, or inconsistent data
    never turns into ALLOW
```

A raw adapter carries a different contract:

```text
Operation: ObjectBytesPort.get(storageKey)

Assumptions:
  - caller already holds appropriate technical capability
  - storageKey is a canonicalized internal key
  - adapter holds least-privilege credentials/permissions

Guarantees:
  - fetches bytes from the specified key or reports an error
  - makes no user-level document.read decisions itself
```

Separating contracts avoids the misconception that "if an object exists in storage, it can be returned to the request".

## 9. Where Should Raw Operations Live?

A reference module layout:

```text
document/
  application/
    authorized-document-reader.ts
    share-document-usecase.ts
  domain/
    document.ts
    document-policy.ts
  ports/
    document-metadata-port.ts
    object-bytes-port.ts
  infrastructure/
    object-storage-adapter.ts
    sql-document-repository.ts
  api/
    document-controller.ts
  composition/
    create-document-module.ts
```

This is only one code-organization suggestion. What matters:

- APIs, GraphQL resolvers, and workers receive **appropriate use cases** via dependency injection.
- Raw adapters are instantiated only in the composition root or infrastructure-owning module.
- Internal interfaces do not silently turn into public REST/gRPC operations.
- Special operational tasks get dedicated secure operations instead of "raw fallbacks".
- Runtime scopes/IAM protect assets if code boundaries break due to bugs, mis-imports, or compromise.

### Do Not Treat `private` or Non-Exported Symbols as Absolute Security Boundaries

In TypeScript/JavaScript:

- `private`, `protected`, branded types, and export controls help **prevent accidental API misuse in normal code**.
- They do not replace **runtime authentication and authorization**, and do not stop malicious code running with the same process privileges.
- TypeScript types are erased at runtime and can be cast or bypassed from plain JavaScript.
- If a user controls the payload, an `AuthorizedRequest` type does not make that data verified.

Use **process/workload separation, IAM, database permissions, network policies, or runtime capabilities** whenever your threat model demands hard boundaries.

## 10. Use Types to Express State, Never to Replace Permission Checks

Type-safe APIs reduce "forgot to check permissions" bugs when it is clear who may construct values representing authorization.

Example:

```ts
// Internal type; must never be constructed directly from client JSON.
declare const authorizedReadBrand: unique symbol;

type AuthorizedRead = {
  readonly documentId: string;
  readonly tenantId: string;
  readonly actorId: string;
  readonly version: number;
  readonly [authorizedReadBrand]: true;
};

async function authorizeDocumentRead(
  actor: Actor,
  doc: DocumentMeta,
  policy: DocumentPolicy
): Promise<AuthorizedRead> {
  const decision = await policy.evaluate({
    actor, action: "document.read", document: doc
  });
  if (decision !== "ALLOW") throw new AccessDenied();

  return {
    documentId: doc.id,
    tenantId: doc.tenantId,
    actorId: actor.userId,
    version: doc.version
  } as AuthorizedRead;
}
```

This is a **compile-time mistake-reduction hint**. Only trusted code should mint `AuthorizedRead` values, bound to the **exact actor, resource, action, state, and lifetime if needed**.

**Technical warning:** TypeScript branded types **are not unforgeable security tokens**. `as AuthorizedRead` or plain JavaScript can construct an equivalent object. When data crosses HTTP/queues or processes with differing trust levels, use **runtime-verifiable proof**: look up grants from a trusted store, use signed tokens bound to scope/audience, or recheck policy. Never deserialize JSON into `AuthorizedRead` and trust the privilege.

### Avoid Contextless "Boolean Permissions"

```ts
// Design smell: unclear which object/action ALLOW applies to.
function downloadByKey(key: string, isAuthorized: boolean) { /* ... */ }
```

If callers pass `true` themselves, permission checks become optional. Better for the secure operation to **evaluate permissions itself**, or accept a grant/capability with a verified issuer, explicit scope, and lifetime.

## 11. Object-Level Authorization Must Sit Inside the Secure API Contract

In multi-tenant systems, common conditions include:

- Valid principal belonging to the tenant.
- Granted action: `document.read` differs from `document.share` or `document.delete`.
- Specific resource within the authorized scope.
- Matching owner, membership, ACL, classification, and grant expiry conditions.
- No violation of business constraints or deny rules.
- Explicit `ALLOW` decision; missing data never grants access.

### Illustrative Policy Matrix

| Principal | Resource | Action | Outcome |
| --- | --- | --- | --- |
| User A in tenant A | Document A1 shared with A | `read` | ALLOW |
| User A in tenant A | Document B1 in tenant B | `read` | DENY |
| User A with `read` | A1 | `delete` | DENY if lacking delete permission |
| User A is project member | Child file more sensitive than project | `read` | Depends on file's specific ACL |
| Reporting worker A | Export B | `download` | DENY if lacking authorization or grant |
| Approved system migration job | Designated resource set | `migrate` | ALLOW strictly within scope |

Never infer "admin role" means reading every tenant. Admin rights may apply only to one project, tenant, capability, or time window.

### Filter Immediately at Data Access

```sql
SELECT id, tenant_id, storage_key, classification, version
FROM documents
WHERE id = $1
  AND tenant_id = $2;
```

`$2` must come from a server-verified tenant context. Scoped queries are a **risk-reduction layer**, not a replacement for object-level policy when documents carry individual ACLs.

## 12. Secure Writes Differ from Raw Writes

Reading data is not the only risk. A raw operation like `db.update("invoices", id, fields)` lets callers overwrite out-of-scope fields if unguarded.

### Anti-Pattern: Mass Assignment

```ts
// INTENTIONALLY WRONG: user can submit tenantId, approvedBy, or status.
app.patch("/api/invoices/:id", requireLogin, async (req) => {
  return invoiceRepository.update(req.params.id, req.body);
});
```

### A Secure Operation Named After Business Intent

```ts
async function changeDraftInvoiceDescription(
  actor: VerifiedActor,
  invoiceId: string,
  description: string
) {
  const invoice = await invoices.findForUpdate(invoiceId);
  if (!invoice) throw new ResourceUnavailable();

  const allowed = await invoicePolicy.evaluate({
    actor,
    action: "invoice.edit_description",
    resource: invoice
  });
  if (allowed !== "ALLOW") throw new AccessDenied();
  if (invoice.status !== "DRAFT") throw new InvalidState();

  // Repository accepts only the field to modify, never arbitrary bodies.
  return invoices.updateDescriptionIfVersionMatches({
    id: invoice.id,
    tenantId: invoice.tenantId,
    expectedVersion: invoice.version,
    description: validateDescription(description)
  });
}
```

In real implementations, **transactions or conditional operations** must tie state checks to the write step to prevent race conditions. Avoid evaluating policy on a stale snapshot while the repository updates an altered state.

### Illustrative Conditional Update

```sql
UPDATE invoices
SET description = $4,
    version = version + 1
WHERE id = $1
  AND tenant_id = $2
  AND status = 'DRAFT'
  AND version = $3
RETURNING id, version;
```

If zero rows update, never retry with a weaker `UPDATE`. Report conflict/not-found/denied per contract without leaking unauthorized metadata.

**This SQL does not perform actor authorization by itself.** It enforces only tenant, state, and version invariants once the service has decided the action is valid.

## 13. TOCTOU: Secure at Check Time Yet Raw at Use Time

**Time-of-check to time-of-use (TOCTOU)** happens when permission or state changes between checking and using a resource.

Example:

1. Service verifies A may read D at 10:00.
2. A's permission is revoked at 10:01.
3. Worker reads D at 10:05 via the raw store because it carried `authorized=true`.

Another variant: document edits are allowed only when `status=DRAFT`, yet status flips to `FINALIZED` before the raw write executes.

### Handling Principles

- For sensitive mutations, bind checks and updates in suitable transactions, locks, or conditional writes.
- Pass `version`/`etag` and enforce conditions at write time; never reuse an old decision on a different object/version.
- For async jobs, choose **recheck at execution** or **scoped durable authorization** with explicit expiry/revocation.
- When issuing signed URLs, consider TTL and revocation policies, since they act as capabilities allowing downloads without revisiting the secure API.
- For long-lived streams, clarify whether permissions apply at stream open or need ongoing checks; avoid promising instant revocation if the mechanism lacks it.
- For side effects outside DB transactions, design idempotency and reconciliation rather than assuming local rollback reverses external effects.

**You do not need to call the policy service on every line of code**, yet secure operations must preserve permission semantics at the **exact time of use** and never widen scope when permissions or state change.

## 14. Separating Raw DB Operations from Business Operations

A generic repository `executeRawSql(sql)` may be useful in migrations or maintenance tools, yet dangerous if exposed to user-facing APIs.

| Access path | Actual privilege needed | Appropriate API |
| --- | --- | --- |
| User views order | Only permitted orders | `orders.getForActor(actor, orderId)` |
| User edits order description | Only allowed fields/state | `orders.changeDraftDescription(...)` |
| Worker builds tenant report | Report data within job scope | `reports.readAuthorizedScope(job)` |
| Schema migrations | Special DDL rights, approved | Dedicated migration runner, separate audit and secrets |
| Emergency ops | Ticket/scope/TTL-bound task | Controlled break-glass operation |

### Database Roles as a Layer Bounding Raw Capabilities

- Read APIs do not need `DROP TABLE` privileges.
- Notification workers do not need `UPDATE users.roles` privileges.
- A tenant A service does not need credentials reading all tenants if architecture permits isolation.
- Migration runners need elevated rights yet should never share credentials with runtime request paths.
- DB roles and Row-Level Security where suitable reduce impact if application checks miss a filter.

A raw adapter with broad methods in code running under **genuinely restricted runtime credentials** has a smaller blast radius than one using superuser credentials. Even so, least-privilege DB rights do not eliminate object- and business-level authorization.

### Caution with RLS

In PostgreSQL, Row-Level Security can scope queries by tenant, yet verify whether the role is subject to policies, lacks `BYPASSRLS` or superuser status, and where the tenant context originates.

If a compromised service can freely set `app.tenant_id`, RLS relying on a service-supplied variable is not a hard security boundary against an attacker controlling that service. Combine **trusted tenant provenance, IAM, DB roles, application policy, and compartmentalization**.

## 15. Secure Queue Operations Differ from Raw Publish

A queue is a raw transport. Publishing a message does not prove the sender is authorized to trigger the downstream side effect.

### Anti-Pattern

```ts
// WRONG: user can choose arbitrary job types or tenants.
await queue.publish(req.body.topic, {
  jobType: req.body.jobType,
  tenantId: req.body.tenantId,
  scope: req.body.scope,
  runAsAdmin: req.body.runAsAdmin
});
```

If a worker holding admin privileges consumes the message, raw publish becomes a **confused deputy** vector.

### Secure Operation "Request Export"

```ts
async function requestDocumentExport(actor, requestedIds) {
  const scope = await exportPolicy.authorizeScope({
    actor,
    action: "document.export",
    documentIds: requestedIds
  });
  if (!scope) throw new AccessDenied();

  const job = await jobStore.createAuthorized({
    kind: "TENANT_DOCUMENT_EXPORT",
    requester: actor.id,
    tenantId: scope.tenantId,
    documentIds: scope.documentIds,
    fields: scope.allowedFields,
    expiresAt: scope.expiresAt,
    state: "PENDING"
  });
  await outbox.schedule(job.id);
  return { jobId: job.id };
}
```

The queue needs only `jobId` and a message type per contract. The worker reads the job from a **trusted job store**, verifying scope, permissions, and state at execution time before calling raw DB/storage. Self-asserted `runAsAdmin` messages are never proof of permission.

### What If an Admin Tool Needs Raw Publish?

An ops tool may need special message dispatch, yet it must be a **dedicated operational task** with principal, approval, job type, tenant/target, expiry, auditing, quotas, and privilege bounds. Never add a `skipSecurity` toggle to normal functions and treat it as a safe exception.

## 16. Secure Payment Operations Differ from Raw Provider APIs

A payment SDK may expose `refund(paymentId, amount)`. That is a technical capability granted by partner credentials, yet is insufficient to know whether the user may refund that payment.

### What Must a Secure Refund Verify?

- Caller is authenticated and permitted to execute `payment.refund` on the specific payment.
- Payment belongs to the matching tenant or authorized scope.
- Transaction is eligible for refund and not exceeding limits.
- Amount, currency, and recipient come from authoritative data, not self-asserted request bodies.
- Approval/SoD workflows where applicable (e.g., creator cannot self-approve).
- Stable idempotency key across retries of the same operation.
- State after timeout is never assumed "not refunded".
- Partner outcomes are verified, recorded, and reconciled.

```ts
// Business-level operation pseudocode.
async function requestRefund(actor, paymentId, amountMinor, reason) {
  const payment = await payments.readTrusted(paymentId);

  if (await refundPolicy.evaluate({
    actor, action: "payment.refund", payment, amountMinor
  }) !== "ALLOW") {
    throw new AccessDenied();
  }

  const attempt = await refunds.reserveIfEligible({
    payment,
    amountMinor,
    reason: validateReason(reason),
    requestedBy: actor.id
  });

  return refundProviderAdapter.submitWithIdempotency({
    providerPaymentId: payment.providerPaymentId,
    amountMinor: attempt.amountMinor,
    idempotencyKey: attempt.id
  });
}
```

This design is illustrative; limit and eligibility logic in `reserveIfEligible` must run inside appropriate transactions or atomic operations. A provider timeout must record an indeterminate/reconcile state rather than blindly sending a fresh request.

**Never hand `refundProviderAdapter` directly to controllers**, especially when its credentials can refund across the entire partner account.

## 17. Raw HTTP Clients and Secure Integration Adapters

An HTTP client like `fetch(url)` is a raw operation. If a service uses the same client to call internal APIs and fetch user-provided callback URLs, it creates **SSRF and credential-leakage** risks.

### Anti-Pattern

```ts
// WRONG: user controls destination, service attaches credentials automatically.
await fetch(req.body.url, {
  headers: { Authorization: "Bearer " + privilegedPartnerToken }
});
```

### What a Secure Adapter Should Enforce

1. API destinations are configured server-side, never taken from arbitrary client URLs.
2. Only permitted operations, paths, methods, and payloads per contract.
3. Credentials matched to partner, environment, action, audience, and scope.
4. TLS/certificates verified; never disable checks on error.
5. Timeouts/deadlines, response sizes, content types, schemas, and bounded retries.
6. Never forward tokens across redirects or to out-of-scope hosts.
7. Outputs normalized; never mass-assign responses into domain objects.
8. Egress/network policies as a damage-limiting layer if the adapter fails.

```ts
type PaymentIntentInput = {
  amountMinor: number;
  currency: "VND" | "USD";
  merchantReference: string;
  idempotencyKey: string;
};

// Interface exposes only well-defined actions.
interface PaymentProviderPort {
  createIntent(input: PaymentIntentInput): Promise<ProviderIntent>;
}

// Implementation keeps fixed origin and keys in infrastructure config.
```

If a product genuinely needs user-registered callback URLs, make it a **separate secure operation** with URL-management policies, registration permissions, DNS/redirect/target checks, a low-privilege egress worker, and contract-bound outbound payloads. Never reuse a client carrying payment credentials.

## 18. Raw Crypto Primitives Differ from Secure Encryption Services

A crypto library may expose `encrypt(key, iv, plaintext)`. Callers selecting algorithms, keys, nonces/IVs, and verification themselves can make severe mistakes even when primitives are sound.

An application-level secure encryption operation should define:

- Vetted algorithms and modes suited to the purpose; **never invent algorithms**.
- Authenticated encryption when confidentiality and integrity are both required.
- Keys provisioned/managed via KMS or an appropriate key-management system.
- Nonces/IVs generated per algorithm requirements, avoiding dangerous reuse.
- Purpose, tenant, resource, and version bound via metadata or AAD where appropriate.
- Decryption permission checked against caller and resource.
- Plaintext or secrets never written to unpermitted logs/caches.
- Plans for rotation, re-encryption, revocation, and ciphertext authentication failures.

### High-Level Contract

```ts
interface SensitiveDocumentCrypto {
  encryptForDocument(input: {
    documentId: string;
    tenantId: string;
    plaintext: Uint8Array;
  }): Promise<EncryptedDocument>;

  decryptForAuthorizedDocument(input: {
    authorizedRead: VerifiedDocumentAccess;
    encrypted: EncryptedDocument;
  }): Promise<Uint8Array>;
}
```

**Important:** `VerifiedDocumentAccess` must be trusted permission proof, not a client-crafted object. An interface with `"Authorized"` in its name does not guarantee who constructed the value.

This example omits primitive implementations because each KMS/SDK has its own contract. The principle is **never forcing business developers to pick nonces or keys** when a secure abstraction can provide a vetted choice.

### Cases Where Raw Decrypt Must Still Exist

Key migration, data recovery, or forensic tools may require special capabilities. Use **dedicated workloads/roles and workflows**, bounded scope, approvals where needed, auditing, and revocation; never expose `decryptAny(ciphertext)` across all APIs just for exceptions.

## 19. File Operations: Distinguishing Raw Paths from Permitted Resources

`fs.readFile(path)` has no idea whether a path belongs to a user's directory. An API accepting `path` from a request body and passing it straight to the filesystem can expose config files, tokens, or other tenants' data.

### Avoid Accepting Raw Paths When Business Needs Only an Object ID

Instead of:

```ts
// WRONG: request picks server path directly.
await fs.readFile(req.query.path);
```

Do:

```ts
const actor = await requireVerifiedActor(req);
const attachment = await attachments.authorizeRead({
  actor,
  attachmentId: parseAttachmentId(req.params.id)
});
// Raw path/key comes from trusted metadata and a scoped sandbox.
return attachmentContent.readVerified(attachment);
```

Protect against path normalization issues, symlinks/traversal, file permissions, mounts, sandboxes, and TOCTOU per the threat model. A naive `path.startsWith(baseDir)` check can fail against symlinks or unusual paths; many platforms offer safer file-open APIs/flags.

With object storage, also check bucket policies, signed URL TTLs, key prefixes, caches, replication, and backups. **Never create public links just because a secure API checked permissions once** if the capability's lifetime does not fit the sensitivity level.

## 20. What Callers Should and Should Not Control

A secure abstraction should accept inputs at the level of **business intent**. Callers must never choose **security enforcement** parameters directly.

| Caller may propose | Server must decide or verify itself |
| --- | --- |
| `documentId` to download | Ownership/tenant, ACL, state, actual storage key |
| `recipientId` to share with | Valid recipient, share permission, maximum grant level |
| Number of items to export | Permitted item set, exportable fields, quotas |
| Refund amount per business case | Limits, amount/currency from payment, approval |
| Requested report type | Report-type permission, data scope |
| Parsed form data | Editable fields allowlist, domain invariants |
| Registered callback URL | Registration rights, host/scheme/redirect/egress, outbound data scope |
| `jobId` to check | Owner, tenant, status, and permission to view results |
| Document to decrypt | Plaintext read permission, system-chosen key/algorithm |
| Payment to process | Stable idempotency key and state transition |

**Never expose switches like `bypassAuth`, `skipTenantFilter`, `runAsAdmin`, or `disableAudit` in everyday APIs.** Where valid operational needs exist, design a separate tightly constrained privileged path rather than letting low-privilege callers flip switches.

## 21. "One Abstraction to Rule Them All" Can Also Be Dangerous

A generic function:

```ts
performOperation({
  resourceType,
  action,
  tenantId,
  bypassPolicy,
  outputKey,
  sql
});
```

may reduce function count, yet forces callers to decide many things that belong inside an authoritative service.

This connects to **economy of mechanism**: mechanisms should be simple enough to verify, yet "having just one function" does not equal security simplicity. An API overloaded with mode flags, exceptions, and permissions can be more complex than several well-named operations.

### When Should You Split?

- Actions have **different permission policies**: `read`, `share`, `delete`.
- Different trust boundaries: user export vs. admin export.
- One path carries markedly stronger runtime privileges or secrets.
- Different consequences: viewing a report vs. initiating a funds transfer.
- Different audit, approval, lifetime, or quota requirements.
- Different business states: `draft.edit` vs. `finalized.approve`.

### When Can You Share?

- Pure functions carrying no credentials or user state.
- Standard schema-validation, encoding/serialization libraries used per contract.
- Policy engines with strict PEPs at every entry point.
- Infrastructure adapters with bounded identity/scope exposed only to the owning module.
- Shared infrastructure with verified tenant/resource isolation.

**You can share internal implementations while keeping business APIs distinct.** You do not need to duplicate all code to provide operations with separate contracts.

## 22. Secure Operations and Capability-Based Design

One way to avoid passing raw object IDs or privileged flags is using a **capability**: scoped proof permitting a specific action on a specific resource.

For example, a file-download capability can bind:

```text
Resource: document D1
Action: read bytes
Audience: download-service
Subject/grantee: user A or bearer holder per design
Expiry: 10 minutes
Constraints: version, content disposition, usage limits if supported
Issuer: trusted capability service
```

Capabilities can be **grant records**, signed tokens, or signed URLs. Each carries its own risk profile:

- **Grant record:** service verifies against a trusted store; easy to revoke, yet needs availability/caching.
- **Signed token:** verifiable offline, yet requires key rotation, audience, scope, TTL, and revocation strategy.
- **Signed URL:** anyone holding the URL can download within its scope/lifetime. Forwarding the link transfers access to another recipient.

Never treat "a JSON blob saying `approved=true`" as a capability. Values must be **issued by an authoritative mechanism and verified at point of use**.

### Restricting Privileges When Forwarding Capabilities

If a user may read D1, an OCR worker only needs to read D1's content inside job J; it does not need to read D2 or grant shares. Capabilities passed to workers should **attenuate** privileges and carry short lifetimes.

Raw readers still sit underneath authorization. Yet if the worker holds credentials able to read every bucket regardless of capability, also inspect IAM and runtime boundaries to bound damage if the worker is compromised.

## 23. Never Let Secure Operations Be Bypassed via Async Paths

Even when HTTP controllers call only secure APIs, a worker can call raw repositories directly:

```mermaid
flowchart TD
    C[Client] --> API[HTTP secure use case]
    API --> Q[Job queue]
    Q --> W[Worker]
    W -. Bypass .-> RAW[Raw DB/storage operation]
    API --> SEC[Secure operation]
    SEC --> P{Policy}
    P --> RAW
```

To prevent bypasses:

1. API verifies **job-creation permission** and writes a scoped authoritative job record.
2. Queue enforces producer/consumer ACLs; never treat messages as permits.
3. Worker verifies job identity, state, scope, and permissions at execution time per the chosen model.
4. Worker calls raw adapters **only after** conditions are satisfied.
5. Worker credentials are scoped to the task; never use DB admin just for convenience.
6. Job replays, DLQs, and admin consoles uphold the same invariants.
7. Output files have separately protected download paths.

### A Fail-Open Example to Avoid

```ts
// INTENTIONALLY WRONG: policy outage turns into permission.
async function mayExport(job) {
  try {
    return await policy.canExport(job);
  } catch {
    return true;
  }
}
```

When policy fails to respond, the worker must **not run the privileged operation** without proof of authorization, instead placing it in wait/reject per contract. Bounded retries and incident handling must never be replaced with admin privileges.

## 24. Secure Operations May Have Multiple Entry Points, Yet Must Preserve One Invariant

A sensitive action is often reachable from:

- REST controllers.
- GraphQL resolvers.
- Admin consoles.
- Webhooks.
- Queues/workers.
- Scheduled jobs.
- CLI/migrations.

Not all need the same HTTP middleware. However, **every path capable of producing the same security effect** must uphold equivalent authorization conditions and invariants.

### Recommended Structure

```mermaid
flowchart LR
    REST[REST Controller] --> USE[Authorized Use Case]
    GQL[GraphQL Resolver] --> USE
    CMD[CLI with verified principal] --> USE
    WORK[Worker with job grant] --> USE
    USE --> POL[Policy/domain invariants]
    POL --> DB[Scoped repository]
    DB --> STORE[(DB / Object storage)]
```

A scheduler running **system-owned cleanup** can have its own use case and identity; it does not need to impersonate a user. Equally, users must never send arbitrary messages to turn the scheduler into a global data-deletion tool.

### Explicit Exception Contracts

When data migrations cannot run through user-facing use cases, design:

- A dedicated migration executable or workload.
- Elevated credentials granted only for the required window.
- Scope plans, change reviews, and appropriate backups/rollbacks.
- Auditing of actual operations.
- Zero bypass paths exposed on public APIs.
- Removal/revocation of temporary credentials and permissions afterward.

"Internal only" does not make a raw operation safe if any compromised service can invoke it.

## 25. Fail Securely and Abstraction Error Models

A secure API must distinguish **denied** from **unverifiable**. Neither should execute unauthorized side effects, yet they may trigger different responses and monitoring.

| State | Semantics | Behavior |
| --- | --- | --- |
| Principal missing/unauthenticated | Valid caller unknown | Reject; never access sensitive data |
| Policy returns `DENY` | Caller lacks permission | Reject; zero side effects |
| Policy returns `INDETERMINATE` or times out | Permission unverified | Do not execute; fail/wait safely |
| Resource nonexistent or out of scope | Content not granted | `404`/`403` per policy; leak no unauthorized metadata |
| Domain invariant unsatisfied | Action invalid under business rules | Do not execute; report appropriate state |
| Version conflict | Data changed before write | Never drop checks; retry valid flow if needed |
| Raw DB/storage failure | Task cannot complete | Never claim success; avoid leaking stack traces |
| External side effect unknown after timeout | Uncertain whether action occurred | Use idempotency/reconciliation; never resend blindly |
| Mandatory audit fails | Depends on policy/risk | Never skip audit and fake success when mandatory |

### Policy Result Pattern

```ts
type AuthorizationDecision =
  | { kind: "ALLOW"; policyVersion: string }
  | { kind: "DENY"; reasonCode: string }
  | { kind: "INDETERMINATE"; errorCode: string };

function assertAllowed(decision: AuthorizationDecision) {
  if (decision.kind !== "ALLOW") throw new AccessDenied();
}
```

In real systems, `INDETERMINATE` should typically be logged/monitored differently from `DENY` so operations can investigate outages. Never use a technical error as a reason to grant permission.

## 26. Observability Must Not Turn Raw Data into an Exposure Path

Even when a secure operation is right, debug logging might capture:

- Access tokens, API keys, session cookies.
- Raw SQL queries with sensitive values.
- Full document bodies or CSV exports.
- Signed URLs, KMS plaintexts, or private keys.
- PII from third-party requests/responses.

Log instead:

```text
requestId / traceId
verified actor or workload identity
action and minimal resource ID/scope
policy decision and version where appropriate
operation outcome, latency, categorized error
jobId / audit event ID when asynchronous
```

Never let log/raw-dump stores readable by low-privilege groups become an alternate data-access path for records blocked by the secure API. Log read access, retention, and masking are part of the design.

## 27. Checking Security Boundaries with a Dependency Graph

Map **caller → secure API → raw API → asset** and add every shortcut.

```mermaid
flowchart TD
    USER[User/tenant] --> REST[REST/GraphQL]
    REST --> SEC[Authorized service]
    SEC --> POLICY[Policy + domain]
    POLICY --> RAW[Raw adapter]
    RAW --> DATA[(Data/side effect)]
    ADMIN[Admin tool] --> ADMSEC[Approved privileged operation]
    ADMSEC --> RAW
    WORKER[Worker] --> JOB[Trusted job authorization]
    JOB --> RAW
    LEGACY[Legacy endpoint] -. Bypass risk .-> RAW
    DIRECT[Direct storage/DB path] -. Bypass risk .-> DATA
```

For every edge, ask:

1. Can the caller **invoke** that path?
2. Can they **control authoritative inputs** such as tenant, role, key, SQL, URL, or job type?
3. What credentials are used at each point, and how broad is their reach?
4. Can raw operations be reached from another path before policy runs?
5. On denial, do any unblocked side effects remain?
6. If an entry point is fully compromised, do IAM/data boundaries limit blast radius?
7. Who can alter dependency injection, roles, policies, or deployments to open a bypass?

A source-code dependency graph **is not enough**: inspect runtime privileges, queues, storage paths, the control plane, and operational scripts.

## 28. Contract Testing: What Proves Secure Is Safer Than Raw?

No single unit test proves an entire architecture secure. Multiple test layers are needed.

### 28.1. Unit Tests for Secure Operations

- Actor with permission on the object reads properly.
- Wrong-tenant actor is denied.
- Same tenant without object-level permission is denied.
- `read` does not imply `delete`/`share`.
- Wrong resource state or classification is blocked.
- `INDETERMINATE` policy leads to zero raw reads/writes.
- Tenant and storage keys come from trusted sources.
- Outputs contain only authorized fields.

### 28.2. Integration Tests with Real Adapters or Contract Fidelity

- Worker credentials cannot read out-of-scope buckets/secrets.
- DB roles cannot modify unnecessary tables or columns.
- RLS/query scoping leaks no tenants across connection pool reuse.
- Signed URLs issue only when permitted, with proper TTL/target.
- Unauthorized jobs generate no files or payment requests.
- Retries/idempotency produce no duplicate side effects.
- Error paths never turn errors into `ALLOW`.

### 28.3. Architecture / Static Tests

Add build or review rules such as:

- Disallow importing raw storage/DB/payment adapters from unapproved controllers, resolvers, and business modules.
- Disallow public `skipAuth`, `runAsAdmin`, `executeRawSql` methods in user-facing APIs.
- Allow DI wiring of raw adapters only in authorized composition roots.
- Require APIs named `authorized` to carry contract tests demonstrating real checks.
- Isolate migration/admin paths with separate packages, credentials, and deployment permissions.
- Disallow hardcoded long-lived keys/capabilities in source.

**Limitation:** static checks can be bypassed via runtime reflection, dynamic imports, deployment changes, or infrastructure permissions. They prevent developer mistakes rather than replacing runtime testing.

## 29. Bypass-Path Test Matrix

| Scenario | Expected outcome |
| --- | --- |
| User A reads document A1 with valid permission | Succeeds with valid data |
| User A swaps `documentId` to tenant B's document | Receives no bytes/links/capabilities for B |
| User A sends raw `storageKey` directly | Controller exposes no raw get-by-key |
| User A has `read` and calls `delete` | Denied by action check |
| GraphQL resolver accesses child document | Calls secure reader/policy for exact resource |
| Worker receives forged export message | Never calls raw DB/storage when job lacks grant |
| Queue replays expired job | Never reuses stale out-of-scope permission |
| Admin tool uses raw adapter without ticket | Blocked by policy/IAM per design |
| Policy service times out | Zero raw reads/writes or new side effects |
| Cache holds admin response and user requests same object | Never returns fields outside user's permission |
| Object changes tenant/state before mutation | Transaction/version blocks stale write |
| User self-sets `isAdmin=true` | Never escalates to privileged operation |
| Low-privilege service tries raw payment refund | Lacks permission/credentials |
| Callback URL points to internal network | Secure HTTP adapter/egress rejects |
| Crypto decrypt targets wrong resource/tenant | Never returns plaintext |
| Notification worker DB role tries creating grants | DB denies |
| User-plane CI/CD tries deploying privileged worker | Control plane denies |
| Expired signed URL reused | Download blocked per capability rules |
| Crash between external side effect and commit | Idempotency/reconciliation prevents duplicates |
| Valid flow after refactoring | Continues working with accurate data and latency |

**Important:** verify **final state in the database, queues, storage, providers, and audits**, not just HTTP status codes. An endpoint returning `403` after enqueueing an unauthorized job still breaks the contract.

### Illustrative Gherkin

```gherkin
Scenario: Raw storage is not a public operation
  Given user A is authenticated but lacks read access to document B
  When A calls the download endpoint with B's documentId
  Then the secure reader returns no data for B
  And no valid signed URL for B is issued

Scenario: Raw adapters are never called without permission
  Given policy returns DENY for user A on document D
  When A requests to download D
  Then the raw object adapter is never called to serve D to A
  And the request is audited appropriately

Scenario: Workers never bypass secure export
  Given job message J lacks a valid authorization record
  When the export worker receives J
  Then the worker executes no raw data queries
  And creates no export file with sensitive data

Scenario: Policy failures never fail open
  Given policy service cannot verify invoice.approve permission
  When actor submits an approve request
  Then the invoice does not transition to APPROVED
  And no approval event is published

Scenario: Domain invariants hold on new entry points
  Given invoice I is already FINALIZED
  When a GraphQL resolver calls secure updateDescription
  Then the operation rejects
  And raw update never modifies invoice I

Scenario: Low-privilege accounts cannot invoke raw refunds
  Given payment worker holds read-only status permissions
  When worker attempts to call the refund provider API
  Then workload credentials are rejected per policy
  And no refund transaction is created
```

## 30. Reviewing Architectural Decisions Through an ADR

**Context:** A document SaaS has REST, GraphQL, an export worker, and a support tool. Legacy controllers and workers accessed `ObjectBytesPort` directly using broad credentials. Several download paths relied on IDs without object-level authorization.

### Illustrative ADR

```text
Title:
  Expose secure document operations, isolate raw storage access.

Security invariant:
  No entrypoint returns document bytes or valid download capability
  unless the requester has permission for that document and action.

Decision:
  - All user-facing reads call AuthorizedDocumentReader.read.
  - Document metadata/tenant scope comes from trusted server-side data.
  - Policy evaluates actor + action + resource + context.
  - Raw blob adapter is internal; controllers and resolvers do not import it.
  - Worker uses trusted job record and execution authorization.
  - DB/storage workload identity follows least privilege.
  - Download output remains private or has scoped short-lived capability.
  - Policy failures deny execution; no admin fallback.
  - Migration/incident operations have a separate scoped privileged path.
  - Audit covers actor, operation, scope and outcomes.

Alternatives:
  A. Every controller remembers to call checkPermission.
  B. Expose raw store but require caller boolean isAuthorized.
  C. Secure operations as the normal module API + isolated raw adapters.

Chosen:
  C, because A/B leave caller-controlled bypass paths.

Trade-offs:
  More contracts and tests; less accidental bypass,
  clearer API semantics and reduced blast radius.

Acceptance:
  Cross-tenant ID, direct storage key, fake queue job, policy timeout,
  role revoke, data state change and privileged tool misuse are denied;
  valid reads and exports still work.
```

The ADR must name **actual enforcement mechanisms**. If the raw adapter remains exposed over a shared HTTP service callable by all workloads, renaming a class "internal" does not fix the bypass.

### Trade-Offs to Acknowledge

| Decision | Value | Cost / risk |
| --- | --- | --- |
| Shared secure use case for REST/GraphQL | Consistent policies | Must design reusable context/contracts |
| Internal raw adapters | Cuts accidental bypasses | Needs dedicated path for migrations/maintenance |
| Separate identities for privileged operations | Shrinks blast radius | More credentials and deployments to manage |
| Authorization at point of execution | No reliance on UI/middleware | Adds latency or need for proper policy caching |
| Policy decision caching | Cuts latency | Requires key/TTL/invalidation by principal/action/resource |
| Data-layer RLS/roles | Defends if app logic fails | Must test DB privileges, pools, and tenant context |
| Short-lived capabilities | Efficient downloads | Revocation and link leakage must be designed |

You do not need a separate microservice for every secure operation. In a monolith, module boundaries and sound DB permissions can suffice depending on the threat model. For highly sensitive data, process, cloud account, or infrastructure credential isolation may be warranted.

## 31. Refactoring Roadmap for Widely Exposed Raw APIs

### Step 1 — Inventory Existing Raw Operations

Locate uses of `getObject`, `executeRaw`, `updateAny`, `publish`, `refund`, `decrypt`, `fetch`, and equivalents across HTTP/gRPC, workers, schedulers, GraphQL, support scripts, and CI/CD.

Do not rely solely on function-name search; dynamic dispatch, stored procedures, or alternate SDK wrappers can create equivalent paths.

### Step 2 — Classify Callers and Actions

Record:

- Caller/principal or workload identity.
- Business action and target object.
- Caller's real privileges vs. the raw adapter's credentials.
- Tenant, owner, state, and data characteristics.
- Unnecessary paths that can be removed.
- Intentional operational tasks needing a separate privileged contract.

### Step 3 — Write Invariants and Negative Tests First

For example: "User A cannot read tenant B's file even if knowing `documentId` or `storageKey`." Add tests for REST, GraphQL, and workers. For side effects, check zero unauthorized data/transactions.

### Step 4 — Build Business-Semantic Secure APIs

Name by **action + resource**, accept trusted context, enforce policy and domain invariants, and bound raw calls. Avoid passing raw request objects or `skipPolicy` flags inward.

### Step 5 — Tighten Raw Adapter Privileges

Restrict imports/dependencies and runtime permissions. Update DB/service accounts, storage IAM, queue ACLs, and secret mappings as needed. Prove old paths no longer carry overly broad credentials.

### Step 6 — Migrate Entry Points Incrementally

Migrate REST first, then GraphQL, workers, and CLI/admin tools—or prioritize by risk. Never leave old paths alive indefinitely without an owner and deprecation deadline.

### Step 7 — Remove Bypasses and Unnecessary Raw Capabilities

Delete public routes/feature flags and revoke legacy credentials and excess grants. Do not merely add a secure facade while old raw paths remain live.

### Step 8 — Test and Monitor Post-Change

Verify valid functionality, policy denies, credential mismatches, tenant leaks, TOCTOU, latency, auditing, and recovery. If rollback is needed, the rollback plan **must never reopen unchecked system-wide privileges**.

## 32. Common Misconceptions

**"Raw operations are dangerous so they must be banned completely."** Raw I/O and SDK operations are essential building blocks. What matters is **who can call them, with what privileges, under what conditions**.

**"A function named `secureGet` is automatically secure."** Names do not replace authorization, trust-boundary validation, or side-effect testing.

**"TypeScript `private`/brands make it impossible for callers to forge permissions."** Compile-time constraints curb developer mistakes; they do not replace tokens/grants or runtime checks.

**"JWT middleware handles permissions everywhere."** A valid JWT proves identity per contract; it does not authorize reading every document, deleting every object, or issuing refunds.

**"Tenant was checked in the controller, so the repository can take raw keys."** Workers, GraphQL, or other endpoints can bypass controllers. Secure operations must preserve permission contracts on reuse.

**"With RLS enabled, we don't need secure operations."** RLS bounds data rows, yet cannot understand payment approvals, workflows, actions, or out-of-DB exports.

**"If a raw operation stays inside a private subnet, there is no risk."** Internal workloads can be compromised, tokens/secrets leaked, or actors routed indirectly through queues/proxies.

**"Long UUIDs or any signed URL suffice."** UUIDs are not permissions. Signed URLs are capabilities needing scope, TTL, protection, and a fitting revocation model.

**"Workers have DB admin rights to process all jobs, so just trust messages."** That is a confused deputy path. Workers must verify jobs and run with constrained identities.

**"On policy timeout, invoke the raw method to avoid outages."** That is fail-open, turning missing permission verification into unchecked access.

**"Splitting raw and secure into two packages is enough."** If runtime still uses one full-privilege credential and raw paths remain exposed, the boundary has no effect.

**"A generic CRUD API is simpler than separate secure operations."** Generic CRUD lets callers alter unpermitted fields and hides domain invariants.

**"Security code is solely the security team's responsibility."** Designers of use cases, data layers, workers, and infrastructure must all understand contracts and enforcement points.

## 33. Practice Scenarios

### Scenario A — Raw File Download

A controller has `requireLogin` yet calls `storage.getObject(req.query.key)`. A user knows another tenant's object key.

*Task:* design a secure operation by actor, document, action, and tenant; identify the trusted source of `storageKey` and how to test zero byte disclosure on insufficient permission.

*Hint:* raw keys are not permissions; tests must also confirm no mis-scoped signed URLs are issued.

### Scenario B — Generic Repository Update

`repository.update(table, id, fields)` is shared across APIs. A user allowed to edit their profile can pass `isAdmin=true` in the body.

*Task:* replace with an operation carrying a field allowlist, action permission, domain invariants, and data constraints; avoid `Object.assign(entity, req.body)`.

### Scenario C — System-Wide Export Worker

Users create export jobs with `tenantId` and `isPrivileged`. The worker holds credentials reading all tenants and runs raw queries.

*Task:* identify the confused deputy, design a trusted job record, recheck/grants, queue ACLs, DB privileges, and output storage.

### Scenario D — Decrypting Data

A service exposes `decrypt(ciphertext, keyId)` to all internal services. An email service needing only recipient names can decrypt any secret.

*Task:* propose resource/purpose-scoped APIs, workload IAM, key management, and blast-radius bounds if one service is compromised.

### Scenario E — Convenient Admin Bypass

When a user job fails permission checks, a support tool provides a "Retry as admin" button reusing the same message without auditing.

*Task:* explain why raw privileged execution must never serve as a fallback; design a privileged workflow with tickets, scope, expiry, and auditing.

### Scenario F — Race Condition on Invoice Approval

A use case checks `DRAFT` status and approver permission, then calls a raw update. Another request edits the amount between check and update.

*Task:* design transaction/version/approval bindings to state; explain why a single `ALLOW` decision does not guarantee unchanged data.

### Scenario G — Raw HTTP Fetch

An adapter uses the same partner credential to call payment APIs and fetch user-supplied callback URLs.

*Task:* split secure adapters by purpose, prevent SSRF, constrain egress/redirects, token scopes, and response validation.

### Scenario H — Secure Facade Still Bypassable

The team built `AuthorizedDocumentReader` yet kept `GET /internal/blob/:key` authenticated by a shared internal token. Workers and other-tenant services can call it.

*Task:* evaluate whether the secure abstraction created a real boundary; propose removing the endpoint, tightening IAM, network, service AuthZ, and testing from low-privilege workloads.

### Scenario I — Flawed Policy Cache

A service caches `isAllowed[userId] = true` and reuses it across every resource/action after the first document read.

*Task:* clarify attributes affecting decisions; design caching by principal/action/resource/tenant/policy state plus TTL/invalidation.

## 34. Pre-Implementation Review Checklist

1. Have all raw operations capable of reading data, mutating state, decrypting, granting permissions, sending money, or making network calls been identified?
2. Does each raw operation sit behind an appropriate secure business operation where needed?
3. Do secure API names/contracts reflect **action and resource**, rather than ambiguous mode flags?
4. Can callers pass `isAdmin`, `skipAuth`, `rawSql`, `storageKey`, `providerUrl`, or authoritative fields from untrusted input?
5. Are principal, tenant, and resource metadata verified server-side from trusted sources?
6. Does policy evaluate actor + action + resource + context, executing only on explicit `ALLOW`?
7. Are domain invariants such as state, limits, approvals, and role-granting rules upheld?
8. Can raw adapters be invoked directly from REST, GraphQL, workers, CLI, or another service to bypass checks?
9. Do public exports/DI containers/package boundaries hide raw adapters and back them with real IAM/DB limits?
10. Do raw adapter credentials follow least privilege, avoiding superuser accounts for normal paths?
11. Are tenant and object scopes preserved in queries, storage, and caches?
12. Are raw writes bound to transactions/versions/conditional updates with security preconditions where needed?
13. When policy times out or returns `INDETERMINATE`, is raw fallback strictly forbidden?
14. Do async jobs have trusted provenance/expiry/scope verified at execution?
15. Do signed URLs/tokens/grants carry appropriate scope, audience, lifetime, and revocation?
16. Do callback/HTTP adapters restrict destinations, credentials, redirects, DNS, and egress?
17. Do crypto wrappers use standard primitives, manage keys/nonces safely, and enforce decryption permissions?
18. Do migration/admin/break-glass paths have separate identities, scope, approvals, and auditing?
19. Can low-privilege callers alter control plane/CI/CD to change a raw service's identity or policy?
20. Do caches/logs/search/exports create data-access paths outside secure operations?
21. Are there unit tests for policy/domain, integration tests for DB/IAM grants, and end-to-end bypass tests?
22. Do denial tests verify **no unauthorized bytes/files/jobs/transactions/grants occurred**, not just HTTP status?
23. Do tests assume attackers alter IDs, tenants, actions, tokens, messages, and retry operations after revocation?
24. Does the ADR explain secure/raw boundaries, enforcement points, trade-offs, and residual risks?

## Key Takeaways

- **Raw operations** are technical capabilities; **secure operations** are actions carrying explicit permission conditions and business invariants.
- **Separate abstractions to clarify responsibility, not just rename methods:** normal paths must enforce checks, while raw adapters stay bounded in call reach and runtime privileges.
- **Never let callers declare themselves authorized** via `isAuthorized` or `runAsAdmin` flags; pull principals, resources, and grants from trusted sources.
- **Types, packages, and interfaces curb coding errors**, yet never replace runtime AuthZ, IAM, DB policies, and testing.
- **Secure defaults and complete mediation:** every REST, GraphQL, worker, CLI, queue, and storage path must uphold relevant invariants.
- **Fail securely:** without an explicit `ALLOW`, trigger zero raw side effects; infrastructure errors never justify escalating privileges.
- **Defense in depth:** data-layer scoping, DB/IAM roles, secret isolation, transactions/idempotency, and auditing bound damage if one layer fails.

Ask one final question in every architecture review: **"If a developer bypasses the secure API and calls the raw operation directly, what stops them in the codebase and at runtime, and which test proves the asset stays safe?"** The answer must point to **contracts, enforcement points, infrastructure privileges, and test evidence**, not merely a method prefixed with `secure`.
