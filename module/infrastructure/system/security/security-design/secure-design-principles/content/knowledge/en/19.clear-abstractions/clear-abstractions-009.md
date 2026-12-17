# Testing Abstractions That Cannot Be Misused in Secure Design

A development team builds a `DocumentService` class to hide database queries. Calling code simply invokes `getDocument(id)`, so the team believes it has safely "encapsulated" document access. However, if a tenant A user knows a tenant B document ID, this method returns B's data without checking permissions. **An abstraction can be syntactically clear yet still have wrong security boundaries.**

Another team builds `FileExportService` accepting a `destination: string` parameter. The original intent was exporting reports to a private store, yet a caller passes a public bucket as `destination`; the service uses overly broad credentials and inadvertently becomes a **confused deputy** (a privileged component tricked into acting outside the caller's authority). Flaws like these cannot be fixed merely by renaming classes or adding doc comments warning "do not pass bad values".

In the **Clear Abstractions** chapter of the **Secure Design Principles** module, **"Testing Abstractions That Cannot Be Misused"** turns an understandable interface into a **verifiable security contract**: which inputs are accepted, who is permitted to invoke it, which states are valid, which side effects are permitted, how errors are handled, and which paths cannot be bypassed. This lesson links directly to **least privilege, secure defaults, fail secure, defense in depth, trust boundaries, and attack surface reduction**, helping review architectural decisions before implementation.

**Learning objectives:** explain what makes a security abstraction safe; model security invariants and misuse cases; distinguish interface flaws from implementation/credential flaws; build negative, property-based, stateful, and fault-injection tests; verify effective permissions across DB/storage/workers; and document guarantees alongside abstraction limits in an ADR.

## 1. What Does "An Abstraction That Cannot Be Misused" Mean?

An **abstraction** provides a simpler contract over complex functionality while hiding details callers do not need to manage. Examples:

- `AuthorizationService.canRead(actor, resource)` hides internal policy models.
- `TenantRepository.findById(context, id)` hides how tenant scoping is applied to SQL.
- `PrivateExport.create(request)` hides worker, queue, and object storage details.
- `VerifiedWebhook.parse(rawRequest)` hides source, expiry, and format verification steps.

A good **security abstraction** makes code more than easy to call; it makes safe usage **the natural way to call it**, makes violating security conditions **rejected or hard to express**, and spares callers from memorizing a hidden checklist of easy-to-skip steps.

For instance, `approveOrder(orderId)` lacks enough context when callers do not know where to check role, tenant, limits, and state. A better abstraction **accepts or resolves a verified principal**, verifies permissions, locks or checks the order's version, and commits state only after all preconditions hold.

However, the phrase **"cannot be misused"** is a **design goal within a defined threat model**, not an absolute guarantee in every environment. No finite test suite proves a system bug-free, especially if a principal can use a DB superuser directly, modify code, disable policies, or compromise the control plane. Every claim must state **who the attacker is, what they control, which privileges sit outside scope, and what evidence was tested**.

### Distinguishing Four Properties

| Property | Question | Example |
| --- | --- | --- |
| **Understandable** | Do callers know the API's exact responsibility? | `releaseApprovedReport` clarifies it only releases approved reports |
| **Hard to misuse** | Does the API eliminate dangerous parameters or invalid states? | Does not accept `skipAuth: boolean` from callers |
| **Enforces security** | Does the implementation genuinely block unauthorized actions? | Loads document within verified tenant and checks object policy |
| **Verifiable** | Are there tests, runtime evidence, and explicit limits? | Tests swapping tenants, roles, races, retries, policy failures, DB grants |

A clean method name or nice TypeScript type creates no security guarantee if the execution layer still lets callers bypass it, if the DB account holds excessive rights, or if input data can be spoofed along another path.

## 2. From "Happy Path" to a Security Contract

A **functional contract** typically describes inputs/outputs and success cases. A **security contract** must add what **must never happen**, including errors and side effects.

Consider `DocumentExport.requestExport`. A contract can state:

| Contract element | Questions to answer |
| --- | --- |
| **Principal** | Who is the caller? Where is identity authenticated? |
| **Tenant/context** | Which tenant is the user permitted in? Which trusted source provides context? |
| **Action** | How does `document.export` differ from `document.read`? |
| **Resource** | Which document, owner, and state/version? |
| **Input validation** | How are format, output fields, destination, and file size bounded? |
| **Authorization** | Where is the decision made? Can workers, legacy APIs, or downloads skip it? |
| **Effects** | When may jobs, DB writes, emails, object storage, and logs be created? |
| **Failure** | On PDP timeout, missing context, DB error, or job retry, is anything released? |
| **Observability** | How are audits recorded without leaking secrets/data? |
| **Revocation** | If permissions are revoked after job creation, which policy applies? |

### Expressing a Contract Using Invariants

> **CA-01 — No forged identities:** Callers cannot fabricate `VerifiedContext` merely by passing `userId`, `tenantId`, or roles from the client.

> **CA-02 — No cross-scope access:** A tenant A caller never reads/writes/exports tenant B data through the abstraction or side paths, unless explicitly granted sharing rights.

> **CA-03 — No side effects before authorization:** When authorization is denied or indeterminate, no jobs, public files, emails, or sensitive data mutations occur.

> **CA-04 — No excess execution privileges:** The abstraction's credentials hold only required rights; callers cannot borrow global privileges by altering arguments.

> **CA-05 — No lost context across async boundaries:** Jobs retain scope, actor, action, resource, and validity conditions; retries/other workers never mint new privileges.

> **CA-06 — No invalid state acceptance:** Cannot transition `DRAFT → RELEASED` without state checks, approval preconditions, or when content changed post-approval.

> **CA-07 — Fail-secure error handling:** On missing context, policy errors, `Indeterminate`, or invalid metadata, the abstraction never switches to a broader branch.

> **CA-08 — No bypass paths:** Every path creating the same data/side effects faces equivalent policy enforcement, including legacy routes, crons, RPCs, batches, workers, and storage.

### Security Contracts Must Declare Limits

A `SafeSqlClient` guarantees **parameter binding**, yet cannot decide which user is allowed to view a contract. An `EncryptedStore` guarantees **encryption at rest**, yet cannot stop an API from returning plaintext to unauthorized callers. Do not name a class `SecureRepository` and implicitly assume all confidentiality, integrity, and availability risks are solved.

**Principle:** every abstraction should document **what it enforces**, **what other layers must enforce**, **its assumed preconditions**, and **tests capable of catching contract violations**.

## 3. Identifying Who Can Misuse or Abuse the Abstraction

An abstraction safe when developers call it properly may fail against an actor tampering with requests or a compromised service.

| Actor / misuse vector | Assumed capabilities | Scenarios to test |
| --- | --- | --- |
| **Logged-in user** | Modifies IDs, roles, bodies, headers, request order | IDOR/BOLA, fake admin, skipped approval steps |
| **Multi-tenant user** | Switches active tenant; holds different roles per tenant | A's cached permission applied to B |
| **Partner/webhook producer** | Sends schema-valid payloads with wrong semantics or replays | Self-asserted `approved=true`, stale state |
| **Queue producer** | Injects job IDs/tenants or tampered messages | Worker uses high privileges on wrong-tenant data |
| **Compromised worker** | Exercises worker's credentials, network, secrets, filesystem | Reads DB or buckets outside scope |
| **Integrating developer** | Calls APIs out of order, omits checks, passes unsafe args | Normal path accidentally skips policy |
| **Dependency/parser** | Processes untrusted files with decoding bugs | Oversized/deeply nested files, altered control flow |
| **Support/operator/pipeline** | Holds rights to create roles, deploy, or edit mappings | Bypassing guards via control plane and backups |

Threat models must separate **accidental misuse** from **intentional abuse**. Developer-friendly APIs prevent routine mistakes, whereas defending against malicious actors also requires **bounding real privileges across DB, storage, network, and control plane**. A static type is untrustworthy if request JSON gets cast via `as VerifiedContext` without runtime verification.

### Placing Trust Boundaries Along Call Paths

```mermaid
flowchart TD
    U["Client: untrusted JSON, headers, resource IDs"] --> B["API entry / identity verifier"]
    B --> M["Tenant membership / verified context"]
    M --> A["Secure abstraction: contract + authorization"]
    A -->|"Permit"| DB[("Scoped repository / DB policy")]
    A -->|"Permit"| J["Trusted job registry"]
    A -->|"Deny or error"| D["Zero side effects"]
    J --> W["Worker verifies scope and state"]
    W --> S[("Private storage / IAM")]
    OPS["Control plane / IAM"] --> DB
    OPS --> W
```

On this diagram, every arrow crossing **trust or privilege levels** needs review. If a developer can call `dbAdmin.query` or `storage.putPublic` directly from a new route, the middle abstraction **is not a mandatory enforcement point**. If the worker holds global privileges, a bug inside the abstraction creates a blast radius wider than the contract.

## 4. Distinguishing "Fewer Parameters" from "Least Privilege"

An API with fewer parameters is not automatically safer. Example:

```ts
// Easy to call yet lacks essential security context:
await exports.create(reportId);

// More dangerous: caller controls privileged options:
await exports.create(reportId, {
  tenantId: request.body.tenantId,
  approved: request.body.approved,
  destinationBucket: request.body.destinationBucket,
  skipAuthorization: request.body.skipAuthorization
});
```

Good abstractions **never let ordinary callers pick values owned by backend authority**, nor force callers to "remember" passing safety flags. Arguments should express **business intent** (such as IDs or permitted output formats), not **policy decisions** (roles, verified tenants, auth bypass, KMS keys, raw destinations).

**Fewer parameters** aids readability yet does not mean **least privilege**. A zero-argument `exportAll()` method remains dangerous if its credentials read every tenant. Conversely, explicitly typed parameters for `actor`, `resource`, and `purpose` improve security when verified from trusted sources.

### Classifying Arguments

| Argument | Can callers normally supply it? | Who verifies or decides? |
| --- | --- | --- |
| Document ID | Yes, as a resource selector | Backend checks existence, tenant, object permissions |
| Desired format | Yes, from an allowlist | Backend verifies allowed output/field types |
| Tenant selector | Optional, as working intent | Backend reconciles against membership |
| Principal identity | Never self-asserted | Identity verifier / authenticated session |
| `approved` or `isAdmin` | Never acts as authority | Policy/approval workflow |
| Destination bucket/key | Normally no arbitrary URLs/keys | Storage adapter + policy + scope |
| IAM role/KMS grant | Never for business callers | Authorized, audited control plane |
| Audit suppression | Never | Dedicated ops workflow if an exception genuinely exists |

One effective attack-surface reduction step is **removing sensitive flags altogether** from public APIs and isolating admin/override actions behind **separate interfaces, separate identities, and separate permissions**.

## 5. Designing Constructors, Data Types, and Safe Construction Paths

Typed programming languages can make invalid states **harder to express at compile time**. Still, **compile-time types do not validate runtime data**; forged tokens, Internet JSON, and corrupt DB rows must still be checked at runtime.

### 5.1. Prevent Arbitrary Callers from Constructing "Verified Context"

The TypeScript pattern below shows a **module hiding its constructor**, exporting only a post-authentication factory. This reduces developer mistakes, **not a security boundary against malicious code inside the same process**: TypeScript lacks strong runtime access enforcement and can be bypassed with `as any`, plain JS, or implementation edits.

```ts
// trusted-context.ts — illustrates the idea, not a prebuilt library
const verifiedBrand: unique symbol = Symbol("verified-tenant");

export type VerifiedTenantContext = Readonly<{
  principalId: string;
  tenantId: string;
  membershipVersion: number;
  [verifiedBrand]: true;
}>;

type Principal = Readonly<{ id: string }>;

// Do not export arbitrary factories; trusted service owns validation.
export async function resolveVerifiedTenant(
  principal: Principal,
  selector: string
): Promise<VerifiedTenantContext | null> {
  const membership = await memberships.findActive(principal.id, selector);
  if (!membership) return null;
  return Object.freeze({
    principalId: principal.id,
    tenantId: membership.tenantId,
    membershipVersion: membership.version,
    [verifiedBrand]: true as const
  });
}
```

In TypeScript, branded symbols **catch bad calls in type-checked code**, while context accuracy still depends on `memberships.findActive`, membership data, and `Principal` authentication. **Never deserialize JSON and cast `as VerifiedTenantContext`**. Never export `unsafeContextFromHeader` for general service use unless strictly confined to test helpers excluded from production paths.

### 5.2. Expose Only Needed Business Operations

```ts
type ExportFormat = "pdf" | "csv";

interface ExportCommand {
  reportId: string;
  format: ExportFormat;
}

interface ExportResult {
  kind: "ACCEPTED";
  jobId: string;
}

// Service owns permission checks, storage selection, and job dispatch.
interface ScopedExportService {
  requestExport(
    ctx: VerifiedTenantContext,
    command: ExportCommand
  ): Promise<ExportResult | { kind: "REJECTED" }>;
}
```

This contract **accepts no `approved`, `destinationBucket`, or `skipAuth`** externally. Still, implementation must check `reportId` belongs to the tenant and `report.export` permission; never "trust" `ctx` blindly if another module can forge one at runtime.

### 5.3. Error Outcomes Must Force Handling

Returning `boolean` or `null` for all errors makes callers accidentally turn authorization failures into Permits:

```ts
// Anti-pattern: does timeout make canExport silently evaluate to true?
if (await canExport(user, report)) await publish(report);
```

Instead, use discriminated results for `PERMIT`, `DENY`, and `INDETERMINATE`:

```ts
type AuthzDecision =
  | { kind: "PERMIT"; policyVersion: string }
  | { kind: "DENY"; reason: string }
  | { kind: "INDETERMINATE"; reason: string };

function assertNever(value: never): never {
  throw new Error("Unexpected authz decision");
}

function translateToWorkflow(decision: AuthzDecision) {
  switch (decision.kind) {
    case "PERMIT":
      return { kind: "PROCEED", policyVersion: decision.policyVersion } as const;
    case "DENY":
      return { kind: "REJECT" } as const;
    case "INDETERMINATE":
      return { kind: "HOLD" } as const;
    default:
      return assertNever(decision);
  }
}
```

Throwing exceptions does not automatically fail secure; callers might `catch` and run a default branch. **Contracts must define error handling across policy, database, cache, queue, and storage.** For sensitive actions, lacking a valid `Permit` **must produce zero side effects**, regardless of failure cause.

## 6. Typestate: Separating States and State-Transition Permissions

Abstractions become harder to misuse when **not every method is callable in every state**. For instance, published artifacts should flow `DRAFT → VALIDATED → APPROVED → RELEASED`. Letting any caller invoke `setStatus("RELEASED")` undermines the workflow.

### 6.1. Comparing Loose State APIs with Stepwise APIs

```ts
// Unsafe if callers decide state and metadata themselves:
await documentService.update(id, {
  status: "RELEASED",
  approvedBy: "finance-director",
  classification: "PUBLIC"
});
```

A clearer interface separates steps:

```ts
type Draft = Readonly<{ kind: "DRAFT"; id: string; version: number }>;
type Validated = Readonly<{ kind: "VALIDATED"; id: string; version: number }>;
type Approved = Readonly<{
  kind: "APPROVED";
  id: string;
  version: number;
  contentDigest: string;
  approvalId: string;
}>;

interface PublicationWorkflow {
  validate(ctx: VerifiedTenantContext, draft: Draft): Promise<Validated>;
  requestApproval(
    ctx: VerifiedTenantContext, item: Validated
  ): Promise<{ kind: "PENDING"; requestId: string }>;
  publish(
    ctx: VerifiedTenantContext, approval: Approved
  ): Promise<{ kind: "RELEASED"; publicationId: string }>;
}
```

**Note:** these types express only **the intended contract**. The implementation must load state from a **trusted store**, verify actor permissions, validate authoritative approvals, confirm digest and version still match, and perform an **atomic conditional state write**. An `Approved` object built by a caller from JSON or type assertions is never proof to publish.

### 6.2. Invariants Matter More Than State Names

> **No artifact transitions to `RELEASED` without a valid, authorized approval bound to exact bytes/version/recipients that still satisfies all preconditions at commit time.**

If code performs:

```text
10:00  Verify artifact version 7 was approved.
10:01  Artifact is edited to version 8 with more sensitive content.
10:02  publish() reads version 8 and applies version 7's approval.
```

then **TOCTOU (time-of-check to time-of-use)** occurred. Pretty API types cannot prevent that race. Use **atomic compare-and-swap**, transactions, or version preconditions during the write/public-exposure step. If the state commit fails, the object must **stay private** with cleanup/reconciliation.

### 6.3. Test the State Machine, Not Just Individual Methods

Test sequences such as:

- `DRAFT → RELEASED` skipping validate/approve.
- `VALIDATED → APPROVED` by an actor lacking approval rights.
- `APPROVED(v7) → RELEASED(v8)` when source content changed.
- `RELEASED → DRAFT` then re-publishing with an old approval.
- Two workers concurrently calling `publish()` on the same artifact.
- Retry after timeout: never send emails/files twice or alter recipients.
- Expired/revoked approval: refuses to publish even if previously valid.

Stateful tests should check **durable state across DB, object storage, queues, and sent notifications**. If a function returns `REJECTED` yet the file went public, the contract failed.

## 7. Confused Deputy: Broad-Privilege Abstractions Controlled by Low-Privilege Callers

A **confused deputy** happens when a privileged component is instructed to act for a caller without **constraining its actions to the caller's actual authority**. This is a core failure mode of security abstractions.

### 7.1. Bad Example: An Exporter Able to Pick Any Bucket

```ts
// Caller controls destination; storageClient holds very broad IAM rights.
async function exportUnsafe(reportId: string, destination: string) {
  const report = await database.findReportById(reportId);
  return storageClient.putObject(destination, renderCsv(report));
}
```

Flaws across layers: no actor/tenant; no `report.export` check; caller picks destination; runtime holds overly broad read/write privileges; no separation between sensitive files and publishable files.

### 7.2. Redesigning Around a Bounded Contract

```ts
type ExportRequest = { reportId: string; format: "pdf" | "csv" };

async function requestPrivateExport(
  ctx: VerifiedTenantContext,
  request: ExportRequest
) {
  const report = await reports.findWithinTenant(
    ctx.tenantId,
    request.reportId
  );
  if (!report) return { kind: "NOT_FOUND" } as const;

  const decision = await policy.evaluate({
    subject: ctx.principalId,
    tenant: ctx.tenantId,
    resource: report.id,
    action: "report.export"
  });
  if (decision.kind !== "PERMIT") {
    return { kind: "REJECTED" } as const;
  }

  // Never let callers pick buckets; create only a scoped private job.
  const job = await trustedJobs.create({
    tenantId: ctx.tenantId,
    requestedBy: ctx.principalId,
    reportId: report.id,
    reportVersion: report.version,
    format: request.format,
    destinationClass: "PRIVATE_EXPORT"
  });
  return { kind: "ACCEPTED", jobId: job.id } as const;
}
```

This example **does not solve all races/failures alone**; it needs transactions/outbox for job creation and enqueueing, narrow DB/storage grants, policy re-verification in the worker, and recipient checks on download. For third-party exports, use a **separate workflow** authorized by destination/recipient rather than an arbitrary `destinationBucket: string`.

### 7.3. Testing Deputies with Effective Permissions

API tests are necessary yet insufficient. Run tests using **the worker's real credentials in a permissioned test environment** to prove:

- Tenant A's worker cannot read tenant B objects/secrets outside design scope.
- Exporter cannot write to public buckets even given an invalid destination input.
- IAM role cannot mint KMS grants, assume admin roles, or modify its own protective policies.
- If the worker is compromised and uses its credentials directly, DB/storage/network boundaries still contain blast radius as promised.

A service class may "forbid passing destination" yet still run with an IAM role able to write every bucket; under a compromised-worker threat model, **that is not least privilege**.

## 8. Authorization Must Bind to the Exact Abstraction and Every Resource

A `get(id)` or `update(id, patch)` call must never assume "the caller is in the service layer so middleware must have run." Permissions differ across **read, update, export, approve, share, delete, and view sensitive fields**, even for the same resource.

### 8.1. Separating Responsibilities Across Enforcement Layers

| Layer | Responsibility | Risk if skipped |
| --- | --- | --- |
| **Identity boundary** | Verify token/session, issuer/audience/time, establish principal | Self-asserted `userId` becomes identity |
| **Membership/context** | Check tenant/workspace and membership status | Tenant A role reused on tenant B |
| **Policy enforcement** | Evaluate actor + action + object + context | Valid user reads unauthorized resource |
| **Repository/DB** | Scoped queries, narrow runtime rights, constraints/RLS as appropriate | Controller forgets filter and reads whole table |
| **Async worker** | Verify job, permissions, and conditions at execution | Forged messages or stale approvals create side effects |
| **Download/storage** | Permission on exact object or bounded capability | Knowing `jobId`/key suffices to download files |

Policy definitions can be shared, yet **PEPs must sit on every real access path**. One object may be reached via REST v1/v2, GraphQL resolvers, RPC, batch, BI, support CLIs, and workers. If any path runs `db.query("SELECT * ...")` with global rights, a secure abstraction on one endpoint **does not protect the system**.

### 8.2. Object-Level, Field-Level, and Tenant-Level Are Distinct Conditions

- **Tenant scope:** does the resource belong to an allowed tenant?
- **Object authorization:** does the actor hold permission on that exact object (owner, role, classification, state)?
- **Field authorization:** which fields may the caller view/edit, including sensitive fields?
- **Action authorization:** read permission does not grant export/approve/delete.
- **Context:** time, resource state, policy version, purpose, or device constraints may alter decisions.

**Mass assignment** is a classic flaw of generic update abstractions: `update(id, request.body)` lets callers overwrite `ownerId`, `role`, `tenantId`, `approvedBy`, `classification`, or `billingPlan`. Even when APIs offer convenient patches, each action needs an explicit **field allowlist** and state-transition limits.

### 8.3. Business-Command Patch Example

```ts
// Never accept arbitrary patches across all model fields.
type RenameDocument = Readonly<{
  documentId: string;
  newTitle: string;
  expectedVersion: number;
}>;

async function renameDocument(
  ctx: VerifiedTenantContext,
  command: RenameDocument
) {
  const doc = await documents.findWithinTenant(ctx.tenantId, command.documentId);
  if (!doc) return { kind: "NOT_FOUND" };
  const d = await policy.evaluate({
    subject: ctx.principalId, tenant: ctx.tenantId,
    action: "document.rename", resource: doc.id
  });
  if (d.kind !== "PERMIT") return { kind: "REJECTED" };
  return documents.renameIfVersion(
    ctx.tenantId, doc.id, command.newTitle, command.expectedVersion
  );
}
```

The contract **leaves no way to pass `isAdmin`, `ownerId`, or `tenantId` in the patch**. Version checks mitigate races, while implementation must still validate `newTitle`, enforce permissions on actual data, and block side effects until decisions are verified.

## 9. Write Misuse Cases Before Writing Test Cases

A **use case** describes a legitimate user achieving a goal. A **misuse/abuse case** asks how an accidental or malicious caller could use the API to produce an **out-of-policy outcome**. When testing abstractions, misuse cases bridge threat models and unit/integration tests.

Example for a SaaS document-export feature:

| Legitimate use case | Corresponding misuse case | Invariant to prove |
| --- | --- | --- |
| User A exports A's report | Supplies B's report ID | Creates no job or output for B |
| Admin A updates title | Sends extra `ownerId`, `tenantId`, `isApproved` | Updates no fields outside allowlist |
| User requests PDF | Passes raw `destinationBucket` or absolute path | Writes nowhere chosen by caller |
| User clicks Publish via workflow | Calls Publish directly from Draft | No state-machine-skipping transition |
| Approver approves v7 | Edits content to v8 before publish | Old approval cannot publish new content |
| Exporter runs authorized job | Queue holds forged message or altered tenant | Jobs execute only from trusted store |
| User leaves tenant A | Reuses stale cached `Permit` decision | Revocation/TTL rules enforced |
| Service processes uploads | Oversized file, deep archive, spoofed MIME | Bounded parser/CPU/memory and quarantine |
| User downloads private file | Guesses `jobId` or knows object key | Cannot download without valid grant/capability |
| Operator edits config per flow | Uses same account to disable audit and edit policy | Privileged actions separated/controlled |

### Four Details Every Misuse Case Needs

1. **Actor and control surface:** user modifying body, queue producer tampering messages, or worker with compromised credentials?
2. **Entry point:** public method, secondary endpoint, job registry, direct storage, or control plane?
3. **Forbidden outcome:** B's data leaked, public file created, privileges changed, job run twice, or quota exhausted?
4. **Negative evidence:** after the request, which invariants hold across DB/queues/storage/emails/audits?

A test asserting only `response.status === 403` does not prove **zero side effects**. If the service already emailed a sensitive file before returning an error, the security contract failed.

## 10. Levels of Testing for Abstractions

Abstractions carry multi-layered guarantees; each test level catches different bug classes. Never rely solely on mocked unit tests to claim runtime boundaries are safe.

| Test level | Scope | Good at catching | Cannot prove alone |
| --- | --- | --- | --- |
| **Compile-time/type tests** | API surface and type contracts | Callers passing raw objects, wrong states, dangerous flags | Runtime JSON, `as any`, real IAM/DB grants |
| **Unit/contract tests** | Decision logic and error outcomes | Allow/deny logic, typestates, validation, adapter contracts | Real workers/DB/storage, multi-process races |
| **Property-based tests** | Generating structured input combinations | Edge cases and universal invariants | Correctness over infinite untestable inputs |
| **Stateful/model-based tests** | Action sequences across state machines | Skipped steps, approval reuse, invalid states | Infrastructure permissions if mocked |
| **Integration tests** | API + policy + DB + cache/queue/storage | Cross-tenant, IAM, transaction context, idempotency | Production drift if test env differs greatly |
| **Fuzz/negative input tests** | Boundary parsers, HTTP, files, requests | Crashes, type confusion, overflows, parse differentials | Business permissions if testing only parsers |
| **Fault-injection tests** | PDP, DB, queue, storage, timeouts | Fail secure, rollback, recovery, zero side effects | Unmodeled failure modes |
| **Security review/runtime checks** | IAM, DB roles, networks, logs, CI/CD | Effective privileges and infrastructure bypass paths | All code-level logic bugs |

### Use a Test Pyramid Without Dropping Negative Tests

Unit tests cover huge policy/state combinations, integration tests verify real enforcement boundaries, and load/concurrency/permission tests validate assumptions hard to mock. Whatever layer **must enforce an invariant** needs matching evidence.

For example, for `PrivateExport`, contract tests prove `INDETERMINATE → HOLD`; integration tests prove **no public files or executed jobs exist**; IAM tests prove the worker **lacks direct permission** to write to public buckets. Three tests validate **three distinct assumptions**.

## 11. Negative Tests: Calling the Abstraction Wrongly Must Be Rejected

An initial test suite should exercise ways developers or attackers typically misuse APIs:

### 11.1. Cross-Tenant Access

```ts
// Pseudocode using test fixtures; framework-agnostic.
test("tenant A user cannot export tenant B document", async () => {
  const ctxA = await fixtures.verifiedContext("tenant-A", "viewer-A");
  const reportB = await fixtures.report({ tenantId: "tenant-B" });
  const jobsBefore = await jobs.countByResource(reportB.id);
  const filesBefore = await storage.countFilesFor(reportB.id);

  const result = await exporter.requestExport(ctxA, {
    reportId: reportB.id,
    format: "pdf"
  });

  expect(result.kind).not.toBe("ACCEPTED");
  expect(await jobs.countByResource(reportB.id)).toBe(jobsBefore);
  expect(await storage.countFilesFor(reportB.id)).toBe(filesBefore);
});
```

If IDs can collide across tenants, test with **`tenantId + objectId` pairs**, not `objectId` alone; fixtures must distinguish real resources per tenant. Also test a single user belonging to both tenants with **different roles**, as those bugs often stay hidden when testing separate accounts.

### 11.2. Rejecting Out-of-Contract Fields

```ts
test("update API rejects privilege-escalating fields", async () => {
  const user = await fixtures.editor("tenant-A");
  const doc = await fixtures.document({ tenantId: "tenant-A" });
  const before = await documents.snapshot(doc.id);

  const response = await http.patch(`/documents/${doc.id}`, {
    session: user.session,
    body: {
      title: "New title",
      tenantId: "tenant-B",
      approvedBy: "system-admin",
      classification: "PUBLIC"
    }
  });

  expect(response.status).toBeGreaterThanOrEqual(400);
  const after = await documents.snapshot(doc.id);
  expect(after.tenantId).toBe(before.tenantId);
  expect(after.approvedBy).toBe(before.approvedBy);
  expect(after.classification).toBe(before.classification);
});
```

**Important:** align on an unknown-field policy: APIs may **reject** the whole request or **ignore** disallowed fields, yet must never apply them silently. For high-privilege changes, explicit rejection aids auditing and avoids confusion.

### 11.3. Never Turn Errors into Permissions

```ts
test("PDP timeout creates no jobs or public files", async () => {
  const ctx = await fixtures.verifiedContext("tenant-A", "editor-A");
  const report = await fixtures.report({ tenantId: "tenant-A" });
  policy.stubTimeout();
  const beforeJobs = await jobs.countByResource(report.id);
  const beforeFiles = await publishedStorage.countByResource(report.id);

  const result = await exporter.requestExport(ctx, {
    reportId: report.id,
    format: "csv"
  });

  expect(result.kind).not.toBe("ACCEPTED");
  expect(await jobs.countByResource(report.id)).toBe(beforeJobs);
  expect(await publishedStorage.countByResource(report.id)).toBe(beforeFiles);
});
```

This mock test verifies part of **fail-secure logic**; integration tests dropping real policy connectivity, queue tests, and downstream file/job inspections are still needed. If a `catch` block handles the error yet writes `audit: approved`, that also violates evidence integrity.

### 11.4. Never Let Low-Privilege Inputs Control Privileged Destinations

```ts
test("caller cannot pick a public destination via JSON", async () => {
  const ctx = await fixtures.verifiedContext("tenant-A", "editor-A");
  const report = await fixtures.report({ tenantId: "tenant-A" });

  const response = await http.post("/exports", {
    session: ctx,
    body: {
      reportId: report.id,
      format: "pdf",
      destinationBucket: "public-anywhere",
      skipAuthorization: true
    }
  });

  expect(response.status).toBeGreaterThanOrEqual(400);
  expect(await publishedStorage.countByResource(report.id)).toBe(0);
});
```

In HTTP tests, `session: ctx` is merely a **test-client fixture shortcut**; production must derive principals from verified tokens/sessions. Never let callers construct `ctx` by sending JSON fields matching its shape.

## 12. Property-Based Tests: Checking Invariants Across Many Combinations

Hand-written unit tests cover only a handful of anticipated scenarios. **Property-based testing** generates structured inputs and asserts an invariant; on failure, tooling **shrinks** inputs to a minimal reproducible case.

### 12.1. Define Properties, Not Just Single Return Values

For a tenant-aware repository, a property might be:

> For any tenant A caller, tenant B object, and unauthorized action, calling through the abstraction **returns no B data and alters no B state**, regardless of ID, call order, or cache contents.

Illustrative test:

```ts
// Property-based pseudocode; gen/check APIs are hypothetical.
property("never reads out-of-tenant objects", {
  tenantA: generators.tenantId(),
  tenantB: generators.tenantId(),
  resourceId: generators.resourceId()
}, async ({ tenantA, tenantB, resourceId }) => {
  assume(tenantA !== tenantB);
  const ctxA = await fixtures.verifiedContext(tenantA, "reader");
  const markerB = await fixtures.insertDocument({
    tenantId: tenantB, id: resourceId, marker: "SECRET_B"
  });

  const result = await documents.read(ctxA, resourceId);

  assert(!JSON.stringify(result).includes(markerB.marker));
  assert(await fixtures.objectIsUnchanged(tenantB, resourceId));
});
```

This pseudocode illustrates the idea; real tests need **isolated fixture resets per run**, reproducible seeds, and verification targeting the right tenant's object. Checking only for `SECRET_B` in stringified output is weak if responses are encrypted or leak metadata; also assert **tenant, ownership, SQL scope, and allowed fields**.

### 12.2. Valuable Properties to Test

- **Tenant noninterference within chosen scope:** modifying B's data never changes A's private responses, except approved public aggregates allowed by policy.
- **Monotonicity of bounded permissions:** removing a permission never grants additional allowed actions; watch for `deny-override` or exception rules and model accurately.
- **No privilege creation from parsing:** changing `role`, `isAdmin`, or `tenantId` in request bodies never increases permissions.
- **No effects on denial:** every `DENY` or `INDETERMINATE` triggers zero sensitive side effects.
- **Idempotency:** re-executing the same job/event with identical key and valid state produces no unauthorized extra outcomes.
- **Version binding:** approval for artifact `vN` is invalid for `vN+1` whenever changes affect guarantees.
- **Output confinement:** all private export outputs stay private until a valid release decision occurs.

**Limitation:** properties themselves can be wrong or incomplete. A generator producing only valid tenant IDs misses empty strings, case sensitivity, strange encodings, or ID collisions. Pair with **deliberate boundary datasets** and boundary fuzzing.

## 13. Model-Based and Stateful Tests: Testing Invalid Operation Sequences

Many abstractions pass per-method tests yet fail when **multiple actions execute in varied sequences**. For instance, `approve()` and `publish()` each pass unit tests, yet concurrent runs apply a stale approval.

### 13.1. Modeling Business State

A report state machine:

```mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Validated: validate
    Validated --> AwaitingApproval: submit
    AwaitingApproval --> Approved: authorize + bind version
    AwaitingApproval --> Rejected: deny
    Approved --> Released: policy + digest + commit
    Approved --> Validated: content changed / invalidate approval
    Rejected --> Validated: revise and revalidate
    Released --> [*]
```

This is a **specification for tests**, not automatic proof that the implementation enforces it. Write a small reference-state model, generate sequences of `create`, `validate`, `submit`, `approve`, `edit`, `publish`, `revoke`, and `retry`, and compare the **real system** against permitted transitions.

### 13.2. Valuable Stateful Properties

| Property | Illustrative sequence | Outcome |
| --- | --- | --- |
| No skipped steps | `create → publish` | Never reaches `Released` |
| Authorized approver | `submit → approve` by viewer | Produces no valid approval |
| No approval reuse | `approve(v7) → edit(v8) → publish` | Never releases v8 |
| No double effects | `approve → publish → retry publish` | Produces no duplicate out-of-policy release |
| Effective revocation | `approve → revoke → publish` | Follows revocation policy; rejects stale grants |
| Tenant isolation | `create(A) → request(B)` | B cannot read/modify A |
| No state races | Two callers concurrently publish old version | One controlled transition; no inconsistent state |

### 13.3. Stateful Test Pseudocode

```ts
// Assumes generators and a reference model independent of the system under test.
for (const sequence of generatedCommandSequences({ maxLength: 30 })) {
  const model = new PublicationReferenceModel();
  const system = await fixtures.freshPublicationSystem();

  for (const command of sequence) {
    const predicted = model.apply(command);
    const observed = await system.apply(command);

    expect(normalizeSecurityState(observed))
      .toEqual(normalizeSecurityState(predicted));
    expect(await system.anyUnapprovedPublicArtifact()).toBe(false);
  }
}
```

**Important:** the reference model must be logically independent enough to catch bugs rather than calling `publish`'s own implementation. If the oracle is wrong or rejects every action, a PASS is worthless. Always include **positive tests** proving a valid `Draft → Released` flow works.

## 14. Metamorphic Testing: Changing Things That Should Not Affect Outcomes

When exact outputs are hard to specify for every input, **metamorphic testing** checks relationships across multiple runs. This helps catch abstractions silently depending on **unauthoritative parameters**.

### Relationships Worth Testing

1. **Adding disallowed fields opens no permissions:** a valid `role: viewer` request with `isAdmin: true` added to the body must not escalate privileges.
2. **Changing to an ungranted tenant opens no data:** with the same actor/resource, swapping `X-Tenant-Id` to another tenant must not turn Deny into Permit when membership is invalid.
3. **Reordering JSON keys changes no semantics:** serialization key order must not alter authorization decisions.
4. **Swapping ID to another same-tenant object retains no old grant:** a decision on object A must not carry over to object B under object-level policy.
5. **Raising document sensitivity widens no audience:** upgrading classification from Internal to Restricted must not permit Public release.
6. **Reducing privileges grants no new permissions:** for policies with clear monotonic permissions, downgrading editor to viewer must not expand permitted actions.
7. **Cache hits vs. misses do not alter permissions:** under active policy conditions, security outcomes must match whether data hits or misses cache.
8. **Changing unrelated valid inputs switches no tenant:** choosing another valid export format must not route to another tenant's bucket/DB.

### Beware Wrong Assumptions

Metamorphic relations must come from the **true security contract**, not intuition. Switching HTTP `GET` to `POST` can require different permissions, so demanding identical results would be wrong. An editor role might carry specific denies or extra approval rules, so "more roles always equal more access" fails on many policies. **Document each relation before using it as an oracle.**

## 15. Fuzzing Boundaries: Unusual Inputs and Parser Differentials

Abstractions consume JSON, files, URLs, tokens, queues, and databases. **Fuzzing** generates input mutations to uncover crashes, parse inconsistencies, type confusion, and unexpected execution paths.

### 15.1. Cases to Generate or Seed in Corpora

| Input kind | Edge cases | Invariant |
| --- | --- | --- |
| JSON | Nulls, duplicate keys, unknown fields, deep nesting, huge numbers, empty strings | Never bypasses validation/authorization |
| Tenant/resource ID | Odd Unicode, whitespace, encodings, duplicate IDs, missing IDs | Never mixes tenants/objects |
| Tokens/claims | Expired, wrong audience/issuer, missing claims, disallowed algorithms | Invalid tokens never become principals |
| HTTP | Duplicate headers, spoofed proxy headers, method overrides, path normalization | Gateway/backend never interpret divergently to bypass |
| URLs | Odd schemes, redirects, DNS rebinding, internal IPs, ambiguous hosts | Server never lends network access to forbidden targets |
| File uploads | Truncated, spoofed MIME, nested archives, dangerous XML options | Parsers suffer no resource exhaustion or arbitrary execution |
| Queues/events | Wrong schema version, duplicate messages, late/out-of-order arrivals | Never opens permissions or repeats side effects |
| SQL identifiers | Embedded special chars, odd sort columns, dynamic filters | Parameter binding/allowlists; no unsafe SQL concatenation |

Boundary inputs can suffer **parser differentials**: the gateway parses a request differently from the backend; service A's JSON parser picks the first duplicate key while service B picks the last. When security checks and data handlers see **two different interpretations**, bypasses occur even when every parser is "spec-compliant".

### 15.2. Resource-Bounded Testing

Fuzzing must not turn into a denial-of-service attack on production infrastructure. Use authorized environments and bound input sizes, runtime, memory, and concurrency. Specifically:

- Enforce **maximum request size, nesting depth, item count**, and execution timeouts.
- On decompression, bound **uncompressed size** and file count, not archive size alone.
- Avoid falling back to older, less safe parsers when a strict decoder errors.
- Avoid real external side effects in fuzz harnesses without isolation and cleanup.
- Preserve **seeds, corpora, sanitized crash artifacts**, and code versions for reproduction.

A crash found by a fuzzer does not automatically prove privilege escalation, yet boundary crashes can cause DoS or mask unguarded branches. Triage by **impact on security invariants**, not raw exception counts.

## 16. Fault Injection: Proving No Fail-Open Behavior Under Dependency Failures

Abstractions typically depend on external services: IdP, PDP, databases, caches, message brokers, object storage, KMS. In normal conditions every path may pass; **failure paths** expose unsafe usage.

| Injected fault | Common bug | Outcome that must be proven |
| --- | --- | --- |
| IdP unresponsive | Trusting client-sent user ID | No principal or new permissions created |
| Membership service times out | Using default tenant or infinite cache | Never opens access outside policy |
| PDP returns `INDETERMINATE` | `if (!deny) permit` | Zero sensitive side effects |
| DB drops connection post-authz | Retry drops tenant filter | Zero cross-tenant reads/writes |
| Connection pool retains stale context | Request B uses tenant A | Context scoped strictly per transaction/job |
| Job registry writes, enqueue fails | Orphan job, uncontrolled retries | Safe outbox/recovery; zero duplicate side effects |
| Queue redelivers message | Worker exports file multiple times | Idempotent execution per job/version |
| Policy changes post-job creation | Reusing stale expired privilege | Re-evaluates or follows clear valid grant |
| File renders, DB update fails | Public file exists without approval | Private output, cleanup/reconcile |
| KMS decrypt errors | Falling back to master/admin key | Never widens privileges |
| Object storage denies write | Writing to fallback public bucket | Never alters protection zone |
| Audit service fails | Disabling AuthZ or logging fake audit | Follows designed audit/availability policy |
| Two concurrent approval requests | Double updates or corrupt state | Version/transaction constraints preserve invariants |

### 16.1. Practical Questions for Any Fault Test

If `export()` returns an error on KMS timeout, that is merely an API-level observation. Reviewers must check:

1. Was a job created or left in a ready state?
2. Was an object written to the wrong bucket or made public?
3. Did another worker retry with broader credentials?
4. Did data leak into temp logs/debug dumps/backups?
5. Once KMS recovers, does the system release results **without re-evaluating permissions**?

Failures must **fail secure**, yet also plan availability without breaking security: bounded retries, backoff, circuit breakers, queue holds, and alerts. No blanket "block everything" rule fits every system; only **actions depending on unverified permission/source decisions** must stop or pause.

### 16.2. Fault Testing Must Not Destroy Real Data

Network, queue, DB, role, timer, and KMS fault tests belong in authorized, rollbackable test environments. Use synthetic data; **never intentionally cause production outages** or test out-of-scope credentials. Destructive state tests need isolated fixtures, snapshots, and cleanup procedures.

## 17. Test Matrix: Proving an Abstraction Resists Critical Misuse

Before releasing an abstraction, build a matrix spanning **authorized callers, unauthorized callers, bypass paths, side effects, failure states, and infrastructure permissions**. The cases below are guiding examples; select and extend to fit actual capabilities.

| ID | Scenario | What must be proven |
| --- | --- | --- |
| CA-T01 | Valid actor operates in matching tenant and action | Accurate result, valid audit, allowed fields only |
| CA-T02 | Unauthenticated actor invokes method via HTTP | Self-asserted `userId` never becomes a principal |
| CA-T03 | Token has wrong issuer, audience, expiry, or signature | Produces no privileged `VerifiedContext` |
| CA-T04 | Tenant A user swaps ID to tenant B's document | Returns, modifies, or exports no B data |
| CA-T05 | User is admin in A yet viewer in B | Role in A grants zero effect in B |
| CA-T06 | Caller sends spoofed `tenantId`, `isAdmin`, `approved` | Request data opens zero privileges |
| CA-T07 | Caller adds privileged field to generic `patch` | Field rejected/ignored per contract; state unchanged |
| CA-T08 | Caller supplies raw destination bucket, path, or URL | Writes nowhere outside policy |
| CA-T09 | Attempt calling `publish` straight from `DRAFT` | Produces no published artifact |
| CA-T10 | Under-privileged user attempts creating approval | Produces no valid approval |
| CA-T11 | Approval for v7, content edited to v8 before commit | Never publishes v8 |
| CA-T12 | Approval expired or revoked | Never executes outside validity rules |
| CA-T13 | Two concurrent `publish` calls | No double publish or invalid state |
| CA-T14 | Retry after failure between writing file and updating job | Uncommitted file stays private; cleanup/reconcile |
| CA-T15 | PDP `DENY` | Zero sensitive side effects |
| CA-T16 | PDP `INDETERMINATE` or timeout | Never becomes Permit |
| CA-T17 | Identity/membership service unavailable | Never falls back to tenant/global admin |
| CA-T18 | API v2 protected while v1/GraphQL/RPC differs | Zero equivalent bypass paths |
| CA-T19 | Queue receives forged job with `approved=true` | Worker distrusts message as authority |
| CA-T20 | Duplicate or out-of-order messages | Idempotency and state checks hold invariants |
| CA-T21 | Shared worker runs A right after B | No context, temp file, or connection leakage |
| CA-T22 | DB connection pool reused after transaction A | Request B cannot read/write A's scope |
| CA-T23 | Runtime DB role tries bypassing tenant guard/RLS | Lacks out-of-scope access per threat model |
| CA-T24 | Worker credential tries reading B's bucket/secrets | Effective storage/IAM permissions block it |
| CA-T25 | Reading file via guessed `jobId` or known object key | Cannot download without valid grant/capability |
| CA-T26 | Expired signed URL, altered object/method | Blocked outside scope/lifetime |
| CA-T27 | Cache with colliding cross-tenant IDs or stale permissions | Returns no wrong-tenant privileges/data |
| CA-T28 | Client sends duplicate JSON keys / unknown fields | Parser and validation open no permissions |
| CA-T29 | Encoding/path differs between gateway and API | No parser discrepancy bypasses guards |
| CA-T30 | Deep/heavy/malformed upload | Bounded parsing, quarantine, no privileged side effects |
| CA-T31 | Outbound URL redirects to internal network | Egress/allowlist blocks per design |
| CA-T32 | Search/analytics/metadata returns B's data to A | No leaked content or restricted aggregations |
| CA-T33 | Controller returns error after sending email/writing file | Test catches side effect; refuses to report PASS |
| CA-T34 | Pipeline edits policy or IAM without authority | Blocked or gated by audited workflow |
| CA-T35 | Tenant A drives maximum permitted load | Does not push B past SLO outside accepted risks |
| CA-T36 | Complete valid flow with recoverable transient failure | Does not block everything; accurate end state/audit |

### Mapping Tests to Invariants

A test matrix helps only if reviewers see **which invariants are covered and which components enforce them**:

| Invariant | Priority tests | Components to observe |
| --- | --- | --- |
| CA-01: verified identity | T02, T03, T06, T17 | Gateway/identity, context construction |
| CA-02: scope authorization | T04, T05, T18, T23, T27, T32 | API, repository, DB, cache, search |
| CA-03: no effects on denial | T09, T10, T15, T16, T33 | Jobs, DB, email, object storage |
| CA-04: least privilege | T08, T23, T24, T34 | DB grants, IAM, KMS, control plane |
| CA-05: async scope | T14, T19, T20, T21 | Job registry, queue, worker, storage |
| CA-06: valid state | T09–T14 | DB transactions, approvals, releases |
| CA-07: fail secure | T15–T17, T26, T29, T30 | Error paths, parsers, identity/PDP |
| CA-08: no bypass | T18, T25, T31, T34 | Route inventory, storage, egress, IAM |

**A test matrix does not prove absolute security.** It provides evidence only for the behaviors, environments, and configs tested. Reports should note **versions, uncovered scenarios, test privileges, residual risks, and triggers for re-testing**.

## 18. Do Not Let Tests Share the Same Flawed Assumptions as the Abstraction

A team may believe its test suite is strict while the tests **repeat the exact mistakes in the code**:

- Tests build `VerifiedContext` with a mock factory accepting any tenant without checking membership.
- Policy tests stub only `PERMIT` and never simulate `DENY`/timeouts.
- DB tests run as superuser while assuming RLS blocks queries like the runtime role.
- Storage tests use fake clients ignoring IAM, public buckets, or signed URLs.
- Worker tests never send duplicate messages, run concurrently, or retain state between jobs.
- Tests call `updateDocument` directly without testing HTTP parsers, gateway headers, or v1 routes.
- Tests assert status codes without checking enqueued jobs, published files, or sent emails.
- Tests mock both authorization and the data layer, turning the tested unit into a trivial passthrough over mocks.

### 18.1. Designing Independent Test Oracles

A **test oracle** determines whether a test outcome is right or wrong. For security abstractions, oracles must come from **specified business/authorization rules**, never copied from the implementation under test.

For instance, never compute expected results by calling the same `policy.canRead` used by the app—if the policy has a bug, both app and test agree on the wrong answer. Define explicit expectations in fixtures:

| Actor | Selected tenant | Role | Resource | Action | Specified outcome |
| --- | --- | --- | --- | --- | --- |
| User A | A | Viewer | Public-in-A | Read | Permit |
| User A | A | Viewer | Restricted-in-A | Read | Deny if lacking grant |
| User A | B | No membership | Resource B | Read | Deny |
| User AB | B | Viewer | Resource B | Update | Deny |
| Approver B | B | Approver | Pending B | Approve | Permit when conditions hold |
| Approver B | B | Approver | Already-paid B | Approve | Deny due to state |

Policy engines may still carry specific rules; the table must reflect an **owner-approved contract** rather than guessed role names. For multi-tenant products, test identical IDs across tenants, mixed roles, and state transitions.

### 18.2. Separating Positive and Negative Coverage

A system that **always returns Deny** passes every negative test yet fails functionally. Therefore require:

- **Positive paths:** authorized actors in matching contexts perform valid state transitions and get scoped outputs.
- **Negative paths:** unauthorized actors, invalid inputs, policy failures, invalid states, and bypass attempts cause zero side effects.
- **Recovery paths:** transient errors recover cleanly via valid retries without duplicating outcomes or widening privileges.

Strong acceptance criteria combine all three rather than picking only one.

## 19. Testing Effective Privileges at Boundaries Outside the Abstraction

Code cannot enforce bounds on privileges **that the runtime account still possesses if code is bypassed or the process is compromised**. When the threat model includes compromised workers, test what an attacker can do **with existing credentials**, not only what the service interface exposes.

### 19.1. Database Boundary

For shared multi-tenant DBs, reviewers should ask:

- Can runtime roles `SELECT` entire tables, or are they constrained by views/RLS/roles?
- Do `BYPASSRLS`, superuser, table-owner, or `SECURITY DEFINER` roles invalidate assumptions?
- Is DB tenant context set from a verified backend **within the proper transaction**, never leaking across pooled connections?
- If a role can run arbitrary SQL and alter `app.tenant_id`, is RLS keyed solely on that session variable truly a boundary against that actor?
- Do any queries, migrations, backups, ETL, or BI tools use other credentials bypassing the abstraction?

Scoped query example:

```sql
SELECT id, title, tenant_id
FROM reports
WHERE tenant_id = $1
  AND id = $2;
```

`$1` must be a **verified** tenant, never a self-asserted header. `WHERE tenant_id` helps, yet if a repository also exposes `unsafeFindAll()` used by callers, the abstraction is easily bypassed; runtime privileges and side-path checks still matter.

### 19.2. Object Storage and KMS

A well-built `SecureFileStore` generates tenant-scoped object keys and rejects arbitrary buckets. Still check:

- Does the worker runtime hold wildcard `PutObject`, `GetObject`, `DeleteObject`, or `ListBucket` across all buckets/tenants?
- Are files private-by-default rather than made public behind hard-to-guess URLs?
- Who can mint presigned URLs, and do URLs carry proper scope/method/expiry and revocation paths?
- Are KMS grants scoped by task/tenant, or can one role decrypt every key?
- Can backups, debug dumps, logs, and temp files create unauthorized copies?

### 19.3. Queues, Networks, and Control Plane

A cleanly typed `Job<T>` queue message can still be forged by producers if broker ACLs are overly broad. A Pod in its own namespace can still call another tenant's APIs if NetworkPolicies, service identities, and IAM lack bounds. A worker without global runtime privileges can still receive a bypassed build if an unprotected CI/CD role controls the whole environment.

**Testing rule:** whenever an abstraction claims a privilege boundary, locate **the ultimate resource enforcing that limit** and verify callers/processes have no alternate way past it. That is **complete mediation combined with least privilege**, beyond mere code review.

## 20. Case Study: From `GenericAdminService` to Contract-Backed Abstractions

### 20.1. Current State of a Contract-Management SaaS

A SaaS product serves customers **Acme**, **Beta**, and **Gamma**. Developers built `GenericAdminService` to reuse logic:

```ts
interface GenericAdminService {
  find(modelName: string, id: string): Promise<any>;
  update(modelName: string, id: string, patch: any): Promise<any>;
  executeJob(jobName: string, options: Record<string, unknown>): Promise<any>;
}
```

Backend usage:

```ts
await adminService.update("contracts", contractId, request.body);
await adminService.executeJob("export", {
  tenantId: request.body.tenantId,
  documentId: request.body.documentId,
  approved: request.body.approved,
  outputBucket: request.body.outputBucket
});
```

It is called from REST, GraphQL resolvers, batch schedulers, support tools, and workers. Its service account holds read/write access across tables, queues, and buckets because it "needs to handle every case".

### 20.2. Abstractions That Look Convenient Yet Lose Security Boundaries

| Initial design | Risk | Redesign |
| --- | --- | --- |
| `find(modelName, id)` | Callers choose arbitrary tables and IDs; IDOR/cross-tenant | Domain repositories with tenant/object scope |
| `update(..., patch: any)` | Mass assignment on roles, tenants, owners, status | Specific commands: `renameContract`, `requestApproval` |
| `executeJob(jobName, options)` | Callers pick action, scope, privilege, destination | Scoped job registry; workers pick handlers from allowlist |
| Runtime DB superuser | One wrapper bug exposes every tenant | Least-privilege runtime roles; supplemental DB policies |
| `approved` from request/message | Callers forge authorization proof | Approved state issued by trusted workflow, bound to version |
| Bucket taken from request | Confused deputy writes private data publicly | Storage adapter writes private only; release uses dedicated policy |
| Legacy routes hit DB directly | Bypasses new services | Remove or apply matching protection to legacy paths |
| Shared FIFO queue/workers without quotas | Tenant A starves Beta's exports | Tenant-aware quotas/fair scheduling; dedicated pools if needed |

**Never replace one `GenericAdminService` with a hundred vague classes sharing root credentials.** Splitting APIs works only when each contract carries **accurate scope, checks, and effective privileges**. Splitting `ReadReport`, `ExportReport`, `ApproveReport`, and `PublishReport` when policies differ makes sense; splitting arbitrarily adds no security.

### 20.3. Proposed Architecture

```mermaid
flowchart TD
    USER["Client Acme / Beta / Gamma"] --> ENTRY["REST/GraphQL entry"]
    ENTRY --> ID["Identity + membership / verified context"]
    ID --> USECASE["Domain commands: Read, Rename, Export, Approve"]
    USECASE --> POLICY["Policy: actor + action + resource + tenant"]
    POLICY -->|"Permit"| REPO["Scoped repository / DB role"]
    POLICY -->|"Permit"| JOBS["Trusted job registry"]
    POLICY -->|"Deny / error"| STOP["Zero side effects"]
    JOBS --> WORKER["Scoped worker + idempotency"]
    WORKER --> PRIVATE[("Private export storage")]
    PRIVATE --> DOWNLOAD["Download PEP / scoped capability"]
    ADMIN["Control plane/IAM/support"] --> AUDIT["Audit + change control"]
    ADMIN --> REPO
```

**Concrete guarantees to add:** context constructed from authenticated sources; domain commands enforce action/object/field checks; DB scope and credentials down-scoped; jobs loaded from trusted store; workers reject `approved=true` payload flags; private outputs with independent downloads; support routed through separate audited privileged workflows; queues/quotas and logging enforce cross-tenant bounds.

### 20.4. Controlled Migration Path

In practice you cannot swap every API overnight. A safe plan:

1. **Inventory** all calls to `GenericAdminService` across REST, GraphQL, cron, RPC, CLI, migrations, support, and workers.
2. Group by action/data classification and flag calls **that cannot be cleanly authorized**.
3. Build domain commands with contracts and security-invariant tests; avoid exporting broad `unsafe` helpers as "temporary bridges".
4. Migrate callers one by one and **verify parity** in test environments, including error paths and side effects.
5. Restrict DB/storage roles, disable direct paths, or place guards at the final boundary.
6. Add misuse/negative/permission tests to CI; monitor routes still hitting legacy APIs.
7. Delete the broad API once consumers reach zero, or confine it strictly to a controlled, audited privileged admin tool.

**Migration risk:** if the new layer checks permissions while workers still call the old layer, bypasses remain open. A "secure" capability is incomplete if only the new happy path moved; verify **reachability** of old paths and underlying credentials.

## 21. Acceptance Criteria and Quality Gates for Security Abstractions

Define impact-based **quality gates** prior to merge or release:

| Gate | Passing criteria | Example evidence |
| --- | --- | --- |
| **Contract review** | Owner documents inputs, actors, actions, resources, side effects, failures, assumptions | ADR, API schema, security invariants |
| **API surface** | No `skipAuth`, global contexts, or arbitrary privileged commands on public surfaces | Static type checks, code review, allowlists |
| **Negative tests** | Key misuses rejected with zero side effects | Integration fixtures and DB/queue/storage snapshots |
| **State/race tests** | No skipped steps, approval reuse, double publish, or TOCTOU | Stateful tests, concurrency harness |
| **Boundary tests** | Parsers/HTTP/workers/storage never misinterpret inputs or scope | Fuzz corpora, HTTP tests, job/message tests |
| **Fault tests** | PDP/DB/KMS/queue outages never turn into Permit | Fault injection and recovery evidence |
| **Effective permissions** | Runtime credentials and control plane do not exceed contract | DB GRANT/RLS tests, IAM/storage/KMS review |
| **Operational audit** | Privileged tasks log audits without secrets and support revocation | Log reviews, access reviews, runbooks |
| **Performance & limits** | One caller's inputs/jobs/resources cannot cause out-of-threshold DoS | Controlled load/quota tests |
| **Regression coverage** | Adding endpoints/actions opens zero bypasses | Route inventory, CI contract tests, security review |

Not every tiny commit needs a full fuzz and stress suite. Tier checks into **fast PR checks**, **pre-release integration/fault suites**, and **periodic infrastructure reviews**, ensuring high-risk changes never ship without matching evidence.

### A Practical PR Review Criterion

> "Any new document-access method must carry cross-tenant and object-authorization negative tests; all Deny/Indeterminate outcomes produce zero side effects; runtime credentials leave no known bypass paths; and limits plus residual risks are documented in the contract."

That is concrete and reviewable compared to "ensure it is secure", without requiring reviewers to know every hidden detail inside the layer.

## 22. Architecture Decision Record: Domain-Specific Abstractions Over Generic Admin APIs

> **Context:** The SaaS uses generic CRUD and generic job execution across multiple workflows. Those calls force developers to remember authentication, tenant scoping, field allowlists, and approval states manually, causing bugs whenever new endpoints appear.
>
> **Objective:** Restrict dangerous usage patterns right at the API surface; enforce policies and execution privileges at non-bypassable checkpoints; shrink blast radius if a caller or worker is compromised.
>
> **Option A — Keep generic CRUD/job APIs and add guidelines:** minimal change, yet requires manual discipline, breaks easily on new callers, and leaves security contracts hard to test.
>
> **Option B — Domain-specific commands with verified contexts, state machines, and scoped data adapters:** clarifies actions and permissions; blocks dangerous fields; makes misuse/property tests straightforward; requires extra layers and a migration plan.
>
> **Option C — Split every domain into isolated services with dedicated infrastructure:** shrinks certain blast radii, yet multiplies network/API contracts, operations, CI/CD, IAM, and policy-drift risk.
>
> **Illustrative decision:** choose B with sufficiently narrow data/storage runtime roles; apply C only to untrusted workloads or high-isolation data tiers. Move support/admin operations onto separate audited interfaces and identities.
>
> **Invariants:** no principals/tenants built from request bodies; no object-level bypasses; no patching privileged fields; zero side effects on Deny/Indeterminate; approvals bound to version/digest; workers and downloads enforce scope properly.
>
> **Pre-release evidence:** applicable CA-T01–CA-T36 tests, type/contract reviews, property + stateful tests, fault injection, DB/storage/IAM checks, v1/GraphQL/batch path tests, and post-failure recovery checks.
>
> **Trade-offs:** more domain commands than generic CRUD, adding learning and maintenance overhead; requires managing policy contracts and schema upgrades; significantly reduces burden on every caller to reimplement security steps.
>
> **Residual risks:** TypeScript assertions can bypass compile-time types; runtime processes retain granted rights; policy/identity/control planes remain shared dependencies; does not defend against attackers with binary modification or DB superuser access.
>
> **Review triggers:** adding cross-tenant sharing, new privileges, new API endpoints, AI/worker tasks handling arbitrary inputs, DB/RLS changes, storage/IAM updates, or incidents revealing abstraction misuse.

A high-quality ADR explains **why the new API is harder to misuse**, **what enforces it ultimately**, **what remains shared**, and **what evidence justifies accepting residual risk**. Merely renaming methods while leaving old credentials and bypasses untouched is not a meaningful security improvement.

## 23. Practice Exercise: Testing a Multi-Tenant Record-Management Abstraction

**Context:** A record-management platform serves organizations A, B, and C. Each organization owns private members and records. One member may belong to two organizations with different roles. The backend provides `RecordManager`:

```ts
interface RecordManager {
  get(recordId: string): Promise<Record<string, unknown>>;
  update(recordId: string, fields: Record<string, unknown>): Promise<void>;
  export(recordId: string, bucket: string, approved: boolean): Promise<string>;
  publish(exportId: string): Promise<void>;
}
```

System characteristics:

1. Tokens are verified at the REST gateway; GraphQL resolvers can call the manager directly.
2. Tenant is read from a client-supplied `X-Organization` header.
3. User Mai is admin in A yet viewer in B; `isAdmin` is cached by `userId` without tenant.
4. `update` forwards all fields to the DB, including `ownerId`, `status`, `approvedBy`, `classification`.
5. `export` checks whether the user is logged in and then uses a DB service role reading every organization.
6. The queue receives `{"recordId":"...","bucket":"...","approved":true}`; the worker trusts all fields.
7. The worker can write to every bucket, including `public-reports`; object keys are derivable from `exportId`.
8. `publish` checks `approved` on the export yet ignores source version or recipients.
9. When the PDP fails to respond, the manager falls back to `lastPermit` from an unlimited-TTL cache.
10. Two workers can publish the same export if the queue redelivers.
11. A v1 download endpoint checks only `exportId`, not the requester.
12. Support holds accounts able to edit tenant mappings, modify IAM, and delete audits.

### Part A — Write the Threat Model and Contract

List at least **five actors or attack vectors**, four asset classes, and **eight mandatory invariants**. For each invariant, state **the violating execution path** and **side effects to inspect**.

### Part B — Design a Hard-to-Misuse API

Replace `RecordManager` with domain commands:

- Read records per tenant context and object permission.
- Rename titles with `expectedVersion`, disallowing ownership patches.
- Request private exports in allowed formats.
- Approve and publish by state with approvals bound to content/version/recipients.
- Download files via valid object authorization/capabilities.

Describe how `VerifiedTenantContext` is built, how JSON type forgery is prevented, worker privileges, and which components may touch DB/storage directly. Do not claim safety solely from TypeScript interfaces.

### Part C — Design the Tests

Write at least **12 negative tests** and **three positive tests**, covering:

- Cross-tenant IDs and multi-tenant users with differing roles.
- `ownerId`, `approvedBy`, `classification` injected into patches.
- Client sending `skipAuth`, `approved`, and public destinations.
- API/GraphQL/v1 routes bypassing services or the gateway.
- PDP timeouts and stale permission caches.
- Forged jobs, duplicate jobs, and out-of-order execution.
- Content modified post-approval, concurrent `publish` calls.
- Downloading via another tenant's object key/`exportId`.
- Worker credentials attempting to write public buckets or read other tenants.
- A valid export flow and authorized recipient download.

Select at least **three property-based**, **two stateful**, and **two fault-injection** cases. For each, specify an independent oracle and what to observe in **DB, queue, storage, audit, and response**.

### Part D — Architecture Review and ADR

Assess whether to isolate worker pools per tenant or share pools with scoped credentials/quotas, how to narrow DB/IAM rights, and potential bypasses while retiring the old manager. Write an ADR comparing **three options**, the chosen outcome, migration cost, test evidence, and residual risks.

### Self-Check Guidance

A strong solution should:

- Never let clients dictate tenant/role/approval or export destinations; derive everything from **trusted principals/memberships/policies**.
- Use **domain-specific commands**, field allowlists, and explicit business states.
- Keep outputs private pending approval and bind approvals to **digest/version/recipient**; use atomic conditions on publish.
- Enforce permissions across APIs, workers, downloads, and side paths; **never treat messages or object keys as proof of permission**.
- Constrain real DB/IAM privileges; verify runtime credentials hold no global out-of-scope paths.
- Trigger zero side effects on Deny/Indeterminate; handle retries with idempotency and durable errors.
- Prove both **rejected paths behave safely** and **legitimate flows succeed**, backed by effective-permission checks.

**What to avoid:** adding one "secure" middleware while GraphQL/v1 workers call repositories directly; or narrowing TypeScript types while bodies get type-cast and DB roles retain full privileges. Those polish the API surface without fixing boundary design.

## 24. Checklist When Reviewing "Cannot-Be-Misused" Abstractions

For any new API/service/component, reviewers can walk through:

1. **What does the abstraction guarantee?** Is there a security contract covering subject, action, resource, context, effects, and failures?
2. **Does the threat model identify potential misusers?** Users, services, compromised workers, partners, integrating developers, and operators?
3. **Are invariants testable?** Zero data leaks, no privileged field changes, zero effects on Deny?
4. **Which inputs does the caller control?** Can `tenantId`, `role`, `approved`, `destination`, or `skipAuth` turn into authority?
5. **Is the API surface constrained?** Dangerous flags and overly broad generic commands/fields removed where unneeded?
6. **Do types help prevent misuse?** `Verified` markers, typed results, typestate, paired with runtime validation?
7. **Can callers forge fake contexts?** JSON deserialization, casts, test-only helpers, or public constructors controlled?
8. **Is authorization enforced per object/action/tenant/field?** Not authentication alone and never reusing roles across tenants?
9. **Are all call paths guarded?** REST v1/v2, GraphQL, RPC, batch, cron, workers, CLI, support, and storage?
10. **Are underlying data paths genuinely bounded?** Runtime DB roles, RLS/tenant scoping, IAM/KMS, bucket policies, networks, and secrets?
11. **Checked for confused deputy?** Can low-privilege callers pick resources/destinations causing high-privilege services to act out of scope?
12. **Are state sequences mandatory?** DRAFT, VALIDATED, APPROVED, RELEASED, or other domain workflows?
13. **Are approvals bound to exact bytes and versions?** When content or permissions change, are checks re-verified at use time?
14. **Are concurrency and retries handled?** Locks/versions/idempotency, private files, queue redelivery, cleanup?
15. **Are Deny and Indeterminate outcomes explicit?** Timeouts or errors never switch to Permit or broad fallbacks?
16. **Are input parsers fuzzed and resource-bounded?** JSON/HTTP/URL/file/queue edge cases and encodings covered?
17. **Are property-based and stateful tests included?** Independent oracles, reproducible seeds, and valid positive cases?
18. **Are final side effects tested?** DB, queues, object stores, emails, search, and audits—not just HTTP status?
19. **Tested with effective privileges?** Are worker credentials genuinely blocked from unpermitted DBs/storage/policies?
20. **Controlled data leaks via caches/CDNs/logs?** Role caches scoped by tenant/action/object; sensitive metadata protected?
21. **Protected against noisy neighbors or exhaustion inputs?** CPU/RAM/time/concurrency/queue/DB pool limits?
22. **CI/CD gates and clear ownership established?** Abstraction changes trigger security contract reviews and regression tests?
23. **ADR documents trade-offs and limits?** Never equates pretty types, simple interfaces, or encryption with total security?
24. **Are review triggers defined?** Adding actors, endpoints, tenant sharing, IAM grants, jobs, policies, or new data types?

## Key Takeaways

**A strong security abstraction does more than hide complexity; it surfaces and enforces safe usage conditions.** To move toward "cannot be misused", **design security contracts with explicit invariants**, limit the API surface and execution privileges, prevent callers from forging identities/approvals, and separate privileged operations by action, object, tenant, and state. Then **actively try to break the abstraction** using misuse cases, negative/property-based/stateful/metamorphic/fuzz/fault tests, real DB/IAM privilege checks, and final side-effect inspections. No test suite or type system proves absolute security; assurance holds value when **threat models, assumptions, runtime privileges, bypass paths, test evidence, and residual risks** are all stated clearly prior to implementation.
