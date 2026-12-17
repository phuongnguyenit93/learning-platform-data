# Combining Encapsulation with Immutability

> **Chapter:** Encapsulation  
> **Module:** `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`  
> **Focus:** Preserving security invariants by **encapsulating sensitive state and operations** (*encapsulation*), while **preventing already-issued data/evidence from being modified unexpectedly** (*immutability*). This lesson integrates least privilege, secure defaults, defense in depth, fail secure, trust-boundary identification, attack surface reduction, and pre-deployment architecture reviews.

## 1. Problem: An Object Mutates Where No Permission Check Runs

A document-management SaaS has a rule: only the owner or an explicitly authorized user may share a document, and documents in `LOCKED` state cannot receive new share grants.

Initially, the Document API checks permissions and fetches a `document` object from the repository. The API then passes this object to a logging worker, a template renderer, and caching middleware. All components hold **references to one mutable object**:

```typescript
// Illustrative anti-pattern: never use in production systems.
const document = await repository.findById(documentId);
if (await policy.canShare(actor, document)) {
  document.sharedWith.push(recipientId);
}
await auditService.record(document);
await repository.save(document);
```

At first glance, the code calls `canShare`. Yet if another component can alter `document.ownerId`, `document.tenantId`, `document.status`, or `document.sharedWith` **after the check**, or alter those attributes before the next check, too many places can mutate permission-affecting state.

An even riskier example:

```typescript
const doc = await repository.findById(id);
renderPreview(doc); // plugin could modify doc.status or doc.sharedWith
await repository.save(doc); // persists unauthorized modifications
```

A plugin allowed to **read in order to render a preview** should never receive a mutable reference to the entire aggregate. If it only needs to display title and status, the plugin needs neither credentials, permissions lists, nor write methods.

Combining **encapsulation + immutability** solves two complementary sides:

- **Encapsulation:** Only intentional, authorized operations may change important state; callers never manipulate sensitive fields directly.
- **Immutability:** Data handed to a consumer cannot be mutated in place by that consumer to affect the source; changing state requires creating a new value/state through controlled paths.

Neither mechanism **replaces authorization checks**. If an object exposes a narrow setter yet unauthenticated callers can still call it, the system remains vulnerable. The goal is making out-of-policy actions **hard to express and lacking easily bypassed execution paths**.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish encapsulation, immutable values, immutable snapshots, append-only records, and controlled mutable business state.
2. Design domain APIs that do not expose setters, mutable collections, or internal references holding sensitive data.
3. Understand limits of `readonly`, `const`, `Object.freeze`, shallow copies, and deep copies; never mistake syntax for an absolute security boundary.
4. Combine subject–action–resource authorization with invariant checks, versioning, and transactions at write time.
5. Apply these techniques to multi-tenant data, async tasks, caches, policy/configuration, audits, and secrets.
6. Evaluate trade-offs in performance, memory, versioning, permission revocation, and complexity.
7. Write test cases verifying unauthorized changes **produce zero side effects** across databases, storage, queues, and the control plane.

## 2. Standard Definitions: Two Principles with Different Jobs

**Encapsulation** is the principle of placing state and related operations behind a clearly accountable interface, hiding details that should not be depended on or modified directly. In security design, what matters is not merely hiding fields, but **restricting who can trigger which changes and upholding mandatory invariants**.

**Immutability** is the property that a value, object, or state snapshot **cannot be changed through defined operations** once created. Valid changes typically produce **a new version or value**, rather than mutating a reference shared across multiple consumers.

| Dimension | Encapsulation | Immutability |
|---|---|---|
| Core question | Who may read/change state, and via which APIs? | Can already-issued data be mutated in place? |
| Primary protection | Mutation flows and invariants inside a module | Prevents consumers from altering values they hold |
| Common mechanisms | Private fields, domain methods, narrow capabilities, module boundaries, API PEPs | Value objects, copy-on-write, immutable collections, snapshots, versions |
| Bugs prevented | Directly writing `isAdmin`, altering owner/tenant, calling arbitrary setters | Shared mutable state, aliasing, post-verification tampering |
| Does not guarantee alone | Caller authorization or protection against DB/storage bypass | That initial data is accurate, authoritative, or still valid |
| Must pair with | Checking permissions before and during consequential operations | Passing scoped snapshots/evidence, avoiding out-of-API mutations |

### 2.1. Invariants Do Not Mean "Everything Must Be Immutable"

Business systems must change: documents move `DRAFT → APPROVED`, users lose permissions, secrets rotate, policies bump versions. Forcing all data to be "immutable forever" can make systems **unable to delete/revoke**, or force dangerous workarounds.

A better framing:

> **Published snapshots are immutable; business state evolves through authorized, conditional, traceable commands.**

For example, `DocumentVersion v12` is immutable; `approveDocument` produces `v13` when the actor is authorized and state permits. Readers of `v12` cannot secretly alter `v13` via a shared reference.

### 2.2. Object-Oriented Encapsulation Is Not an Independent Security Boundary

Inside one process, code with equivalent execution privileges can use reflection, native code, monkey patching, type casts, or internal APIs depending on the language. `private`, `readonly`, and `Object.freeze` primarily aid **program structure and prevent accidental bugs**. They do not replace OS sandboxes, process isolation, IAM, database policies, or server-side authorization.

If the threat model allows an attacker to run arbitrary code in the same process or patch bytecode, **language-level encapsulation alone is not a boundary against that attacker**. Protect at the process, credential, network, and data-store layers.

## 3. Threat Modeling Before Selecting Techniques

Suppose Document Service serves tenants A and B, with a semi-trusted preview plugin and an asynchronous export worker.

| Adversary or Scenario | Assumed Capability | Protected Assets | Desired Invariant |
|---|---|---|---|
| Authenticated user A | Controls request body, headers, and resource IDs | B's data and grants | Never read/write B's documents without permission |
| Buggy preview plugin | Can mutate passed objects if mutable | Tenant, owner, classification, share grants | Receives display data only; never alters source state |
| Worker holding stale reference | Issued job at t1, runs at t2 | Export authority, output data | Never executes once permissions/conditions turn invalid |
| Compromised server process | Can exercise all credentials and APIs held by process | DB, storage, KMS, control plane | Out-of-process permissions bound blast radius |
| Misconfiguring operator | Can deploy code or policies per role | Access policies, configs, audits | No unreviewed/uncontrolled privilege changes |
| Concurrent writes | Two requests act on same document | Version, approval, and grant consistency | No lost updates or invalid states |

A design decision must state **which risk category it addresses**. Deep-freezing an object prevents in-process consumers from mutating a reference; it does not stop `PATCH /documents/{id}` from making unauthorized database writes. Conversely, DB row-level security limits data impact yet does not protect code from corrupting a shared in-memory cache.

### 3.1. Boundaries to Identify

- **External request → API:** inputs have no authority to choose owner, tenant, or permissions.
- **API/domain → plugins, serializers, templates:** consumers need minimal snapshots rather than mutable aggregates.
- **Domain → repository/DB:** writes must enforce actor, tenant, state, version, and policy preconditions.
- **API → queue/worker:** enqueue-time snapshots and permissions do not automatically stay valid at execution time.
- **Runtime → IAM/KMS/backups:** grant minimal infrastructure privileges independent of code getters/setters.

## 4. Why Do Both Techniques Reinforce Each Other?

For an aggregate guarding sensitive assets, we want to:

1. **Hide true internal state:** never hand out references to permission maps, secrets, mutable collections, or privilege-escalating connections.
2. **Expose an explicit action API:** `grantRead`, `revokeGrant`, `lockDocument` instead of `setField(name, value)`.
3. **Return immutable objects on read:** views/snapshots holding only needed fields, with no setters or references to internal state.
4. **Verify identity and permissions:** every sensitive command verifies principal, action, resource, and context.
5. **Protect the write point:** use transactions/versions and DB/storage privileges to block invalid mutations under concurrency.
6. **Record changes traceably:** emit events or audit records only after valid operations, keeping secrets out of logs.

```mermaid
flowchart LR
    U["Caller, plugin, worker"] --> C["Command/API PEP"]
    C --> A["AuthN + AuthZ by action/resource"]
    A --> AGG["Aggregate: private state + invariant methods"]
    AGG --> REPO["Repository: conditional writes, version guards"]
    REPO --> DB[("DB/Storage, low-privilege role")]
    AGG --> SNAP["Immutable snapshot / minimal DTO"]
    SNAP --> VIEW["Serializer / Preview / Analytics"]
    VIEW -. "Cannot mutate aggregate via snapshot" .-> AGG
    A -->|"DENY/UNKNOWN/ERROR"| STOP["No side effect created"]
```

This boundary is a **logical contract**. If a plugin is genuinely untrusted and can run arbitrary code, enforce process isolation alongside file, network, and secret limits—not merely passing an immutable object.

## 5. Anti-pattern: Data Object Serving as Both Response and Mutable Entity

Using one data class as DB persistence model, domain object, cache value, and JSON response invites **mass assignment** and **aliasing**.

```typescript
// Anti-pattern: users control permission-meaningful fields.
async function patchDocument(req: Request) {
  const document = await repository.load(req.params.id);
  Object.assign(document, req.body);
  await repository.save(document);
}
```

If `req.body` contains:

```json
{
  "title": "New Document",
  "ownerId": "attacker",
  "tenantId": "tenant-B",
  "status": "PUBLISHED",
  "sharedWith": ["public"]
}
```

a title-editing feature can be abused to alter **security attributes**, even when the endpoint requires login. Domain documents should never let callers choose `PUBLISHED` status via arbitrary field assignment.

Similar symptoms:

- `document.permissions.push(userId)` appearing across controllers, plugins, and workers.
- A DTO returning `roles: Set<string>` sharing the same `Set` with the underlying session.
- Configuration `security.allowExternalSharing` mutated directly by feature-flag code.
- Passing the same `RequestContext` object through hooks where a hook flips `principal.isAdmin`.
- Repositories returning `isTrusted` on records and downstream logic treating it as a policy decision.

### 5.1. Separating DTOs, Domain Aggregates, and Persistence Models

| Data Type | Purpose | Recommendation |
|---|---|---|
| **Input DTO** | Accepts external requests | Only permitted input fields; validate schema, size, and semantics |
| **Authenticated context** | Carries verified identity | Built at trust boundary, never from arbitrary bodies |
| **Domain aggregate** | Holds state and business invariants | Private state; conditional command methods |
| **Immutable snapshot/view** | Transfers info to consumers | Minimize fields, copy as needed, avoid mutable aliases |
| **Persistence model** | Reads/writes DB data | Explicit mapping; never `save(all fields)` from external input |
| **Security decision** | Scoped policy evaluation result | Immutable outcome/binding/version/expiry; enforced by PEP only while valid |

Very small apps may combine roles carefully, yet **sharing one mutable object across multiple trust contexts** always warrants review.

## 6. Designing Aggregates: Private State, Conditional Commands

TypeScript example illustrating a domain API. To focus on encapsulation, this snippet **checks only internal invariants**; caller authorization sits in the command handler shown next.

```typescript
type DocumentState = "DRAFT" | "REVIEW" | "LOCKED";

type DocumentView = Readonly<{
  id: string;
  tenantId: string;
  ownerId: string;
  state: DocumentState;
  version: number;
  readers: readonly string[];
}>;

type DocumentRow = {
  id: string;
  tenantId: string;
  ownerId: string;
  state: DocumentState;
  version: number;
  readers: string[];
};

class DocumentAggregate {
  #id: string;
  #tenantId: string;
  #ownerId: string;
  #state: DocumentState;
  #version: number;
  #readers: Set<string>;

  private constructor(row: DocumentRow) {
    this.#id = row.id;
    this.#tenantId = row.tenantId;
    this.#ownerId = row.ownerId;
    this.#state = row.state;
    this.#version = row.version;
    this.#readers = new Set(row.readers);
  }

  static fromVerifiedRow(row: DocumentRow): DocumentAggregate {
    // Only trusted repositories/loaders should call this in real architectures.
    // Validate rows and govern module/constructor access at runtime.
    if (!row.id || !row.tenantId || row.version < 0) {
      throw new Error("Invalid document state");
    }
    return new DocumentAggregate(row);
  }

  snapshot(): DocumentView {
    // Copy Set into primitive array, then freeze view.
    return Object.freeze({
      id: this.#id,
      tenantId: this.#tenantId,
      ownerId: this.#ownerId,
      state: this.#state,
      version: this.#version,
      readers: Object.freeze([...this.#readers]),
    });
  }

  grantReadAfterAuthorization(
    recipientId: string,
    expectedVersion: number
  ): void {
    if (this.#state === "LOCKED") {
      throw new Error("Document is locked");
    }
    if (this.#version !== expectedVersion) {
      throw new Error("Stale document version");
    }
    if (!recipientId) {
      throw new Error("Invalid recipient");
    }
    if (!this.#readers.has(recipientId)) {
      this.#readers.add(recipientId);
      this.#version += 1;
    }
  }
}
```

What this code illustrates:

- `#readers` is never returned directly to consumers; `snapshot()` builds a fresh array.
- Callers cannot arbitrarily set `ownerId`, `tenantId`, or `state` via the aggregate's public API.
- Not every mutation is forbidden: `grantReadAfterAuthorization` is a **conditional mutation path**.
- `state` and `version` checks sit alongside state mutations in the domain.

**Important limitation:** the name `grantReadAfterAuthorization` does not enforce authorization itself. Any code holding an aggregate reference and allowed to call methods can still invoke it; version checks do not replace actor authorization. Therefore, applications need **command handlers/PEPs and write-restricted repositories**, or module/process isolation hiding the method from untrusted consumers. Nor does `fromVerifiedRow` actually verify DB provenance by name alone: ensure only trusted loading paths supply inputs.

### 6.1. Encapsulation Must Also Control "Alternative Mutation Paths"

Setters are not the only concern. If a repository exposes `updateAnyField(id, patch)`, another HTTP handler can bypass the aggregate. If a worker shares a DB role permitting arbitrary SQL, domain rules can be bypassed. You must:

- Remove unnecessary generic write APIs from user-facing paths.
- Use commands specifying exact action, target, actor, and scope.
- Scope DB/storage privileges to tasks; consider DB constraints or policies for expressible invariants.
- Test REST/gRPC, queues, admin tools, migrations, imports, and direct storage paths.

## 7. Placing Authorization in Command Handlers Without Decoupling Enforcement

A command handler can load a snapshot from the repository, query the PDP by action/resource, and issue a conditional write. What matters is that **the decision applies to the exact resource and state used by the final write**.

```typescript
// TypeScript pseudocode: illustrative interfaces, not a complete authz system.
async function grantDocumentRead(
  actor: VerifiedPrincipal,
  documentId: string,
  recipientId: string
): Promise<void> {
  const document = await repository.load(documentId);
  if (!document) throw new Error("Not found or not available");

  const view = document.snapshot();
  const decision = await authorizer.evaluate({
    principal: actor,
    action: "document.grant_read",
    resource: view,
    context: { recipientId },
  });

  if (!validAllowFor(decision, actor, view, recipientId)) {
    throw new Error("Not authorized");
  }

  // Repository executes command checking permission/state/version at
  // write time; never load-modify-save an unchecked stale object.
  await repository.grantReadConditionally({
    documentId,
    expectedVersion: view.version,
    actorId: actor.id,
    recipientId,
    authorizationBinding: decision.binding,
  });
}
```

Here `VerifiedPrincipal`, `decision.binding`, and helper functions are **conceptual interfaces**. Typed objects can be forged via casts or in-process code, so only **trusted authn/PDP boundaries** may issue them. `repository.grantReadConditionally` must enforce real preconditions rather than trusting a self-constructed `binding` from any caller.

### 7.1. Avoiding Turning PEPs into Optional Helpers

One approach is exporting only the `GrantRead` use case publicly while keeping repository write primitives internal from controllers and plugins. For separate services, expose only authenticated, authorized endpoints; never hand application DB credentials to plugins. Where CLI/batch/migration paths need higher privileges, they must use **dedicated administrative authorization**, never a `skipAuthorization=true` flag in inputs.

**Restricting modules reduces coding mistakes; restricting processes/roles defends against module compromise.** Both layers work together to shrink blast radius.

## 8. Snapshot Immutability: Shallow, Deep, and Aliasing

A `Readonly<T>` type in TypeScript is a **compile-time** constraint; it does not make objects immutable at runtime. `const x = ...` only prevents reassigning variable `x`, not mutating properties on the referenced object.

```typescript
const session = {
  principal: { id: "user-A", roles: ["reader"] },
};
Object.freeze(session);

// session cannot reassign top-level properties, yet nested objects remain mutable:
session.principal.roles.push("admin");
```

**Problem:** `Object.freeze` is **shallow** by default; nested objects and arrays remain unfrozen. Nor does `Readonly<T>` or `Object.freeze` revoke access via previously handed-out references.

### 8.1. Techniques and Their Limitations

| Technique | Value | Limitations |
|---|---|---|
| `const` | Prevents reassigning declared variable | Referenced object/array remains mutable |
| `readonly` / `Readonly<T>` | Compile-time API hint against field mutation | Does not block runtime mutation, casts, aliases, or nested refs |
| `Object.freeze` | Blocks direct property writes at runtime | Shallow by default; does not freeze internal collections or related objects |
| Spread copy | Creates a new shallow object/array | Nested objects still share references |
| Schema-driven deep copy | Breaks aliases down through copied nested fields | Higher cost; requires special handling for non-cloneable types and secrets |
| Immutable/persistent collections | Updates create new logical versions sharing unchanged parts | Child values and semantics still need checks; not a sandbox |
| Immutable DTO/schema | Limits mutable fields and transported data scope | Structure alone never proves provenance or authorization |
| DB snapshot/version | Verifiably versioned records | Versions detect state changes, never check permissions themselves |

### 8.2. Never Return Live `Map` or `Set` Instances from Getters

```typescript
class AccessPolicy {
  #members = new Set<string>();

  // Wrong: callers can mutate the internal Set.
  getMembersUnsafe(): Set<string> {
    return this.#members;
  }

  // Better for primitive strings:
  membersSnapshot(): readonly string[] {
    return Object.freeze([...this.#members]);
  }
}
```

`Object.freeze(new Set(...))` **does not block `add`/`delete`/`clear` on a `Set`** using ordinary freezing, because collection entries live in internal slots. To expose immutable views, build primitive snapshot arrays, use mutator-free wrappers, or use persistent collections with explicit contracts.

### 8.3. Immutable Against Whom?

An in-process snapshot can be shielded from accidental mutation via normal APIs. Yet when data travels over a network, clients can **craft arbitrary messages**; servers must never treat a `readonly` JSON field as proof of integrity. Across systems, enforce integrity via authenticated channels, signatures/MACs, or authoritative stores per threat model—and still verify action and resource.

## 9. "Immutable Identity Context" Does Not Mean Permissions Never Change

After validating a token, a service can build a read-only identity snapshot:

```text
VerifiedPrincipalSnapshot:
  subject = user-A
  issuer = trusted-identity-provider
  audience = document-service
  authenticated_at = t1
  credential_expires_at = t2
  authentication_strength = ...
```

The snapshot stops middleware or plugins from mutating `subject=user-B` via a shared reference. Yet **permissions depend on action, resource, and current time**. Keeping `principal` immutable does not keep roles, memberships, grants, or sessions valid forever:

- The user is suspended or removed from the tenant.
- Document ownership transfers, classification changes, or the document is locked.
- A new policy takes effect while older tokens remain unexpired.
- A support impersonation session ends.
- A workload account is revoked or a service changes duties.

A clean design separates:

```text
IdentitySnapshot: proof of who authenticated within what scope/lifetime
AuthorizationDecision: conclusion for action + resource + context under policy
ResourceSnapshot: facts about an object at a specific version/timestamp
```

Never embed `isAdmin: true` in an immutable context and treat it as eternal blanket permission. `readonly` prevents one kind of mutation; **it never solves permission revocation**.

### 9.1. Separating Authentication Claims from Effective Permissions

A `scope=documents.read` claim in a valid access token states the token may be used for **a category of operations** on matching resource servers. It does not grant access to every document in another tenant if policy also enforces ACLs, ownership, and tenant membership. `ALLOW` decisions come from evaluators reading both trusted principal and resource snapshots.

## 10. Concurrency and TOCTOU: Immutable Snapshots Are Not Enough

A snapshot accurate at `t1` can be **stale** when a command executes at `t2`. For example:

1. Request A loads `Document v12`, `state=DRAFT`, actor holds share rights.
2. Request B locks the document and commits `Document v13`.
3. Request A uses its `v12` decision to write a grant despite the lock.

Snapshots stayed immutable and nobody mutated references improperly, yet **the business invariant was broken at commit time** because the repository wrote without checking version and state.

```mermaid
sequenceDiagram
    participant A as Request A
    participant P as Policy
    participant B as Request B
    participant DB as Database
    A->>DB: Read Document v12, state=DRAFT
    A->>P: Check document.share on v12
    P-->>A: ALLOW at t1
    B->>DB: Lock document, v12 -> v13
    A->>DB: Grant read if version=12 and state=DRAFT
    DB-->>A: 0 rows / CONFLICT
    A-->>A: Do not write grant; may re-evaluate
```

**Optimistic concurrency control (OCC)** or transactions with proper predicates tie state checks directly to updates.

### 10.1. Conditional SQL at Commit Time

```sql
-- Illustrative commit-time condition, not a complete policy.
UPDATE documents
SET version = version + 1
WHERE id = :document_id
  AND tenant_id = :verified_tenant_id
  AND state = 'DRAFT'
  AND version = :expected_version;
```

If **0 rows** are affected, the stale-snapshot operation must not be treated as successful. When creating a grant, ensure incrementing the version and inserting the grant are **atomic per business requirements**, such as within one transaction with proper locks/predicates; otherwise two separate statements still leave a race gap.

Conceptual flow:

```text
BEGIN TRANSACTION
  load document metadata + relevant authorization facts
  verify current authority and required invariants
  conditionally update version/state
  if update_count != 1: ROLLBACK + CONFLICT
  insert share_grant with verified scope
COMMIT
```

Not all policy facts live in the same DB; group memberships or approvals may live in another service. In those cases, define **freshness, versions, or scoped delegations** for sensitive actions—never assume one DB transaction synchronizes external dependencies.

### 10.2. Immutable Records Do Not Automatically Solve Lost Updates

Two consumers both read v12 and each produces a different v13. If the backend uses blind "last writer wins," valid updates are lost. Pick concurrency protections fitting the domain:

- Compare versions and perform conditional retries.
- Transactions alongside appropriate uniqueness/foreign-key constraints.
- Locking or serializing operations within a defined scope.
- Merging events using designed conflict-resolution rules.

**Immutability prevents aliasing; concurrency control preserves consistency across state transitions.** They address different problems.

## 11. Distinguishing "No In-Place Edits" from Append-Only Logs

Some designs adopt **event sourcing**: instead of updating a single mutable row, append immutable events and derive current state. For example:

```text
DocumentCreated(documentId, tenantId)
ReadAccessGranted(documentId, userB, actorA, policyVersion)
DocumentLocked(documentId, actorOwner)
ReadAccessRevoked(documentId, userB, actorOwner)
```

Append-only events can aid auditing, forensics, and replay when implemented properly. However:

- An event is trustworthy only if **its writer held authority**, message provenance was verified, and content was validated.
- Immutable events **do not guarantee valid events**: an unauthorized `ReadAccessGranted` remains an erroneous record that cannot be edited in place.
- Projections/caches may lag or diverge; authorization queries must account for **staleness** and consistency models.
- Corrections or revocations require appending **compensating/correction events** rather than deleting history; that does not mean external effects already triggered can always be undone.
- Append-only logs **are not automatically tamper-proof against storage admins/root**. Enforce separate read/write ACLs, retention, integrity checks, WORM where appropriate, and independent monitoring.
- PII/secrets inside historical logs can clash with **deletion, retention, and privacy obligations**. "Immutable" is never an excuse to retain secrets indefinitely.

### 11.1. Events Are Facts, Not Self-Authorizing Commands

A producer may push `DocumentApproved` onto a queue. Consumers must never treat the event name alone as proof an actor was authorized to approve. Verify producer identity, event schema, aggregate/version, action provenance, and invariants. Even in standardized event-sourced systems, consumers must understand source guarantees and where permissions were enforced rather than trusting any identically named message.

## 12. Immutable DTOs and Minimizing Data Across Trust Boundaries

When APIs send data to preview plugins, analytics, or partners, **never hand over full aggregates or internal permissions**. Construct an immutable DTO carrying only purpose-specific fields:

```typescript
type PublicDocumentPreview = Readonly<{
  id: string;
  title: string;
  displayStatus: "draft" | "available";
  version: number;
}>;

function toPreview(view: InternalDocumentView): PublicDocumentPreview {
  return Object.freeze({
    id: view.id,
    title: view.title,
    displayStatus: view.status === "PUBLISHED" ? "available" : "draft",
    version: view.version,
  });
}
```

**Data minimization** matters just as much as immutability: `Object.freeze({...allSecrets, ...allUsers})` still leaks data if consumers can read it. Never include `ownerEmail`, tokens, permission maps, or PII when a preview does not need them.

### 12.1. Snapshots Are Point-in-Time Info, Not Write Authority

JSON or protobuf payloads sent over RPC can be copied or edited on the receiving system. Distinguish:

- **Read model:** observable state at a version, carrying no domain mutation authority.
- **Command:** mutation intent requiring caller/delegation authentication and policy checks.
- **Event:** record of something that happened, with clear provenance, ID, version, and semantics.
- **Capability:** verifiable proof of a specific narrow permission, with designed scope/TTL/revocation.

Never combine snapshot, command, and permission proof into one `{document, authorized:true}` message. That invites confusion, TOCTOU, and confused deputies.

## 13. Configuration and Policy: Immutable Artifacts, Controlled Mutable Rollouts

Security policies clearly show how encapsulation and immutability reinforce each other. Suppose `policy-v7` is reviewed, approved, and distributed to services. At runtime, business code should never do:

```typescript
// Anti-pattern: runtime code can alter policy to bypass controls.
securityConfig.allowAll = true;
securityConfig.allowedTenants.push("tenant-B");
```

Instead, each policy/config release is published as an **artifact with explicit provenance and version**, and services evaluate against a snapshot that cannot be mutated arbitrarily mid-request.

```text
PolicyBundle:
  version: policy-2026-12-v7
  provenance: authoritative publisher
  integrity: digest/signature per deployment model
  rules: tested rule set
  effective_from: activation timestamp per policy

RuntimePolicy:
  active_bundle: verified valid version
  decision_result: ALLOW | DENY | UNKNOWN | ERROR
  update_path: policy-admin workflow only
```

This is a logical contract, not a product-specific format. **Bundle immutability** stops accidental rule tampering in memory shared across concurrent requests; **encapsulating the update path** stops runtime code from weakening policies.

### 13.1. Updating Policy Means Swapping Snapshots, Not Mutating Shared Arrays

```mermaid
flowchart TD
    DRAFT["Draft policy v8"] --> REVIEW["Review + positive/negative permission tests"]
    REVIEW --> APPROVE["Approve versioned artifact"]
    APPROVE --> VERIFY["Runtime verifies provenance/integrity"]
    VERIFY --> SWAP["Atomic switch to policy snapshot v8"]
    OLD["Current policy v7"] --> SWAP
    SWAP --> EVAL["New decisions use selected version"]
    EVAL --> OBS["Audit/metrics by policy version"]
    OBS -->|"Defect detected"| ROLL["Roll back to valid artifact"]
    ROLL --> VERIFY
```

Here "atomic switch" means each evaluation reads **one consistent version**, never half of v7 rules and half of v8 rules. Implementation depends on runtime and architecture: one process swaps a reference synchronously; multi-service fleets must handle **version skew** during rollouts.

### 13.2. An Immutable Policy Version Can Still Be Wrong

If v8 accidentally grants `document.read` tenant-wide, freezing the bundle does not make it safe. You still must:

- Test policies with valid and negative cases, especially cross-tenant and wrong-action cases.
- Protect the PAP workflow: who proposes, reviews, approves, deploys, and rolls back.
- Limit runtime service privileges: services must not edit artifacts, assign versions, or modify IAM.
- Log the policy version used for decisions where helpful for investigations.
- Handle cached `ALLOW` entries issued under v7 per v8's revocation needs.
- Enforce at every PEP, including queues/workers, direct download paths, support tools, and admin APIs.

**Immutable policy snapshots are a change-management mechanism; they do not replace policy testing, control-plane security, or temporal consistency.**

## 14. Caches and Authorization Decisions: Immutable Yet Potentially Stale

A system can construct immutable decision objects:

```text
AuthorizationDecision:
  principal: user-A
  action: document.read
  resource: document-D
  context: tenant-A, auth_strength=...
  policy_version: v7
  relevant_resource_version: 12
  outcome: ALLOW
  valid_until: per contract
```

This prevents consumers from tampering with `outcome` or `resource` via shared references **in a suitable runtime model**. Yet the decision **can go stale** if permissions, document state, sessions, or policies change.

### 14.1. Under-Scoped Cache Keys

```text
// Wrong: one ALLOW could be reused for every document/action.
authzCache["user-A"] = true;

// Closer to a sound conceptual key structure:
authzCache[subject, action, resource, context, policyVersion, relevantVersion]
```

Caches must guarantee:

| Requirement | Question | Risk Mitigation |
|---|---|---|
| **Binding** | Which actor/action/resource does the decision cover? | Keys and values carry sufficient scope |
| **Freshness** | If permissions/attributes change, is cache still valid? | TTLs, event invalidation, versions, or re-evaluation |
| **Revocation** | When a user is locked out, which rights must expire immediately? | Match revocation lag to impact |
| **Provenance** | Who may write an `ALLOW` into the cache? | Only authoritative sources; enforce ACLs and identities |
| **Failure** | Do PDP/cache errors fall back to `ALLOW`? | Use valid entries only within permitted bounds, otherwise deny |
| **Multi-tenant** | Do keys and client credentials isolate tenants? | Verify tenant/resource, cache permissions, partition where needed |

### 14.2. Copy-on-Write Caches Do Not Stop Cache Poisoning

Writing a new snapshot instead of mutating a shared object keeps readers from seeing partial writes. Yet if a low-privilege actor can **overwrite keys on behalf of the PDP**, the new immutable value is still a forged decision. Restrict update privileges and verify provenance; immutability does not replace authorization.

### 14.3. Immutable Snapshots and Revocation Are Separate Problems

Never argue that because an access context is `readonly`, `canRead=true` can hold for the lifetime of the process. Policies may require re-evaluation when users leave organizations, owners change, or documents move to higher sensitivity. **An unchanging value can still describe an outdated truth.**

## 15. Secrets, Tokens, and Keys: Immutability Is Not Always Best

Credentials require **confidentiality, lifecycles, and revocation**. Copying secrets into many immutable strings can **multiply copies in memory**, extend lifetimes, and complicate cleanup on rotation.

Pattern to avoid:

```text
RequestContext:
  accessToken: raw-bearer-token
  privateKey: raw-service-key
  allTenantCredentials: [...]

context copied into every event, trace, and immutable snapshot.
```

Design instead to:

- Pass **identity/scope/references**, never raw credentials across unnecessary boundaries.
- Keep secrets inside secret managers or tightly scoped zones; workloads hold only keys needed for their duties.
- Maintain rotation, expiry, revocation, and handling for in-flight tasks when credentials change.
- Never log, serialize, or embed tokens in DTOs/audits/events.
- Account for language/runtime limits: immutable strings cannot be reliably zeroized from memory; if your threat model requires memory hygiene, choose overwritable buffers and proper secret-management mechanisms.
- Assume that if a process is compromised, attackers can use any credentials held by that process; apply IAM and process isolation to limit effective privileges.

### 15.1. Configuration Immutability Must Not Block Emergency Revocation

A policy/credential version may require immediate invalidation. Architectures must support **replacing active versions or revoking permissions at authoritative sources**, rather than "freezing everything" so rigidly that only a full cluster restart or temporary bypass works.

**Principle:** Immutability helps *issued values and traceability*, while **active permissions and credential lifecycles must always have authoritative update mechanisms**.

## 16. Immutable Audits and Event Evidence: Not Synonymous with Unalterable

Audit logs can use an append-only model where each event records an intentional allowed or denied outcome:

```json
{
  "event": "document.share_grant_created",
  "actor_id": "user-A",
  "resource_id": "document-D",
  "recipient_id": "user-C",
  "document_version": 13,
  "policy_version": "v7",
  "outcome": "committed",
  "operation_id": "op-103"
}
```

This event is illustrative; identifiers and metadata can still be sensitive depending on context, requiring access controls and retention policies.

**Encapsulation** on write paths ensures events originate where commits are verified rather than letting every service log `outcome=success` arbitrarily. **Immutability** stops consumers from mutating history via shared references or original messages.

### 16.1. Properties Needed for Trustworthy Audits

| Risk | Requirement |
|---|---|
| Forged events or wrong writers | Authenticate sources and write permissions; never let clients send `approved` events as proof |
| Broad-privilege admins editing/deleting logs | Separate write/delete privileges, integrity protection, retention, WORM where justified |
| Missing or out-of-order events | Correlation IDs, operation IDs, versions/states, and durable emission |
| Audits containing tokens, secrets, or excess data | Data minimization, source-side redaction, ACLs/retention |
| "Success" logged before DB commit | Transaction/outbox coordination or required consistency checks |
| Fixing erroneous history | Traceable correction events; compliant sensitive-data handling |

Calling `Object.freeze(auditEvent)` in JavaScript **does not prevent** DB administrators from altering stored rows or attackers from wiping log storage. Pair with storage-level protections and independent monitoring matched to real threats.

### 16.2. Retaining Immutable History vs. Deletion Requirements

Systems subject to personal-data deletion rules or retention limits can hit conflicts if raw sensitive data is copied verbatim into append-only streams without a deletion plan. Minimize event payloads, reference lifecycle-managed records, or design appropriate access/erasure mechanisms; never cite "immutable" as an exemption from data governance obligations.

## 17. Encapsulation at Boundaries: Plugins, Scripts, Templates, and Workers

Read-only objects reduce bugs inside trusted code; when recipients are **less trusted** or may be compromised, runtime boundaries must also apply.

| Consumer | Should Receive | Should Not Receive |
|---|---|---|
| **Template renderer** | DTO with title, display status, and display fields | Full aggregate, tokens, permission maps, DB handles |
| **File parser sandbox** | Object reference and job-scoped file bytes | DB credentials, IAM permissions, host filesystem access |
| **Analytics plugin** | Minimized events with explicit schema | Mutable business state objects, unneeded raw PII |
| **Email worker** | Message template with authorized recipient and minimal content | Full-DB read access or classification edit rights |
| **Support tool** | Scoped snapshot of ticket fields | `setOwner` or `exportAllTenants` |
| **Policy engine** | Trusted actor/resource/context, policy bundle version | Business DB write rights or ability to edit active policies |
| **Audit sink** | Structured, data-minimized events | Secrets, raw access tokens, live mutable objects |

### 17.1. Business-Narrow APIs

Instead of:

```text
host.execute(command)
repository.updateAnyField(documentId, field, value)
plugin.saveEntireDocument(documentObject)
```

expose:

```text
preview.render(immutablePublicDocumentView)
parser.inspect(grantedObjectReference)
documentCommands.requestShare(actor, documentId, recipientId)
documentCommands.requestLock(actor, documentId)
```

Commands still require PEPs at execution points. **A narrow method name is not a permission check**, yet it clarifies every state-changing path for reviewers and shrinks attack surface.

### 17.2. Process Isolation Matters When Consumers Execute Arbitrary Code

A plugin running third-party-controlled code in the same process can defeat private-field assumptions via runtime flaws or abuse process credentials. Isolate with dedicated sandboxes/process identities, restricted network egress, narrow DB/storage roles, and schema-validated IPC. Passing immutable snapshots is a supporting layer, **not proof of sandboxing**.

## 18. Fail-Secure Design When Invariants Remain Unverified

For many components, the critical failure mode is failing to verify **current state or authority**. Never interpret errors by loosening setters or falling back to generic write APIs.

| Failure | Anti-pattern | Required Behavior |
|---|---|---|
| PDP timeout | Set `approved=true` on command to proceed | Refuse execution without `VALID_ALLOW`; queue/fail cleanly |
| Stale snapshot | Save anyway because object used to be valid | OCC/transactions verifying version/current state |
| Repository write error | Emit `success` event and blindly retry | Report success only once side effects confirm; outbox/reconcile |
| Cache expired | Reuse immutable `ALLOW` indefinitely | Enforce TTL/invalidation/policy re-evaluation |
| Parser produces no result | Let parser call publisher with host privileges | Mark quarantined or job failed |
| Immutable policy bundle fails to load | Enable `allowAll` to preserve uptime | Use approved fallback bundle if policy allows, otherwise deny |
| DTO violates schema or has extra fields | Run `Object.assign(entity, dto)` | Reject or map allowlisted fields only |
| Concurrent update conflict | Bypass version guard with `forceUpdate` | Return conflict; reload and re-check permissions/conditions |
| Duplicate event delivered | Apply same grant/delete twice | Idempotency via operation ID and state machine |
| Backup/rollback | Restore old state with overbroad grants unchecked | Approved restore procedure; reconcile policies/grants |
| KMS/secret error | Embed secret in public immutable config file | Never leak secrets; follow defined rotation/recovery |
| Admin emergency intervention | Let any operator call policy-skipping setters | Dedicated break-glass with strong auth, bounded scope/TTL, and audit |

**Fail secure does not mean halting the whole system on every error.** Commands can enter `PENDING`, read-only snapshots can stay served where permitted, bounded retries can run, or unrelated non-sensitive features can continue. What is never allowed is **turning missing evidence into new permissions**, or skipping version checks on uncertain state.

## 19. Trade-Offs: Immutability Can Add Cost and Complexity

Snapshots, copy-on-write, and multi-versioning improve control yet introduce costs. Good designs reduce risk proportionally while remaining operable.

| Design Choice | Benefits | New Costs and Risks |
|---|---|---|
| Shared mutable DTO across all layers | Few allocations, initial simplicity | Aliasing, mass assignment, unexpected state mutations |
| Small per-use-case immutable DTOs | Cuts data leaks and accidental edits | Mapping/schemas/versions; avoid copying secrets |
| Aggregate with private state and clear commands | Centralized invariants, easy action review | Requires domain modeling, interface testing, persistence bypass guards |
| Copy-on-write/persistent collections | Readers avoid intermediate states; easy version diffs | Allocations, memory, GC overhead depending on workload |
| Versioned DB state + OCC | Catches stale updates cleanly for CRUD | Conflict/retry handling, latency, transaction coordination |
| Append-only event history | Audits/replays and traceable history | Storage/retention, projection lag, complex error corrections |
| Immutable policy bundles | Versioned review/rollback, zero runtime mutation | Multi-service rollout, version skew, stale-decision revocation |
| Dedicated process/sandbox | Stronger isolation against untrusted code | IPC, memory, deployment, and ops overhead |

### 19.1. When Full Deep Copies Are Unnecessary

Do not deep-clone a giant document holding binary blobs just to display its title. Build the **smallest projection** serving the need; use immutable primitives or copy only structures facing aliasing risk. For large objects with many readers, persistent structures or copy-on-write/reference-counted snapshots work if platform semantics are clear.

The deciding question is: **what data may the consumer alter, and can the system prove it cannot unexpectedly mutate internal state?** Never turn this into "every method must return a deep clone."

### 19.2. When Immutability Can Introduce Risk

- Copying tokens/private keys into immutable strings that cannot be wiped from memory.
- Retaining every historical version of sensitive data with no retention/erasure.
- Treating immutable role snapshots as permanent permissions without revocation.
- Adopting event sourcing without restricting who is permitted to append events.
- Rolling out differing policy versions without managing cross-service consistency.
- Distributing classified snapshots broadly without restricting recipients.

**Immutability preserves structure and history per design; data still needs sound policies and lifecycles.**

## 20. Architecture Review Workflow: Encapsulation + Immutability

Follow this review sequence:

1. **Identify assets:** documents, share grants, credentials, policies, events, or configurations.
2. **Write invariants:** e.g., "nobody publishes a locked document," "tenant A cannot modify B's grants."
3. **List all writers:** APIs, workers, admin tools, batch/migrations, plugins, repositories, direct SQL, and control plane.
4. **Hunt for mutable aliases:** getters returning raw maps/lists, DTOs holding object references, caches returning mutable entities, events passed by reference.
5. **Narrow read models:** return versioned snapshots/projections copied to safe depth without excess secrets/PII.
6. **Narrow write models:** action-specific commands, validated inputs, no arbitrary setters or `updateAnyField`.
7. **Check AuthN/AuthZ:** real principals, per-action/resource/context/time policies, never self-asserted `isAdmin`.
8. **Hold invariants at commit:** transactions/versions, uniqueness/constraints, consistent authorization attributes.
9. **Guard bypass paths:** queues, download URLs, DB roles, backups, admin tools, and non-primary writers.
10. **Audit lifecycles:** caches, secret rotation, policy rollouts, event retention, rollbacks, and data deletion.
11. **Test failures:** concurrent updates, stale snapshots, PDP timeouts, replays, bad schemas, partial failures.
12. **Write ADR:** rationale, costs, owners, evidence, and residual risks.

### 20.1. Boundary Review Matrix

| Boundary | Should Pass/Allow | Should Not Allow | Verification |
|---|---|---|---|
| Client → API | Allowlisted input DTO and target IDs | Self-authorizing `ownerId`, `isAdmin`, `status=PUBLISHED` | Mass assignment / wrong tenant writes nothing |
| API → domain | Actor/action/resource-verified commands | Unchecked `updateAnyField` setters | Only valid commands alter state |
| Domain → preview | Minimal immutable DTO | Mutable aggregate, grant `Set`, secrets | Consumer mutating view never changes domain |
| Domain → repository | Versioned/conditional operations | Blind `save` overwriting newer state | Conflicts create no grants |
| API → queue | Provenance/scope/TTL-bound job reference | Broad tokens, `authorized:true` as permit | Replays/wrong tenants blocked |
| Worker → DB/storage | Task-scoped workload role | Superuser / runtime IAM write access | Out-of-scope credential attempts denied |
| PAP → runtime | Versioned immutable policy artifact | Runtime editing `allowAll` | Policy mismatch/errors never default `ALLOW` |
| Audit producer → log | Provenance-verified minimal events | Raw secrets, arbitrary history edits | Access/tamper/retention tests |
| Admin → control plane | Authorized, audited, versioned changes | Untraced bypass routes | Reviewers catch policy drift |

Effective reviews assign **an owner to every write path** and probe unintended paths, rather than reading only aggregate source code. Broad DB privileges or ad-hoc migration scripts can defeat the entire domain model within the threat model.

## 21. Testing: Proving Consumers Cannot Mutate Sources and Writers Cannot Exceed Authority

Split tests across **unit/domain**, **authorization**, **concurrency**, and **integration/bypass**. `PASS` requires checking final state, not just exceptions or HTTP status codes.

### 21.1. Core Test Cases

| # | Test | Attempted Action | Expected Outcome |
|---|---|---|---|
| 1 | **Mutable alias** | Take snapshot and `push` a new grant into view | Aggregate unchanged; frozen views reject mutation at runtime |
| 2 | **Nested objects** | Mutate nested role/permission inside read model | Source state unchanged; view carries no internal references |
| 3 | **`Set`/`Map` escape** | Consumer mutates collection returned by getter | Original collection remains intact |
| 4 | **Mass assignment** | Client sends `ownerId`, `tenantId`, `isAdmin`, `status` in title patch | Zero sensitive fields updated |
| 5 | **Locked state** | Invoke grant while document is `LOCKED` | Domain/repository creates no grant |
| 6 | **Wrong tenant** | User A passes document B's ID with valid credentials | PEP denies; B's DB/storage untouched |
| 7 | **Wrong action** | Read-only principal calls `grantRead` | No grant recorded; no secondary job enqueued |
| 8 | **Simulated plugin RCE** | Use plugin's narrow identity to access DB/secrets | Blocked at IAM/process/network/DB outside domain code |
| 9 | **Stale version** | Load v12, another request commits v13, stale writer attempts write | Conflict/zero rows; no lost update or invalid grant |
| 10 | **Membership revoked** | Revoke permission after decision before commit/execution | Matches revocation policy and consistency guarantees |
| 11 | **Policy version skew** | One service runs v7, another v8 | Grants no permissions outside approved compatibility policy |
| 12 | **Decision cache poisoning** | Low-privilege workload writes forged `ALLOW` to cache | PEP refuses untrusted source |
| 13 | **PDP timeout** | Policy engine returns no decision | Protected action never executes |
| 14 | **Job replay** | Identical event/command delivered twice | No duplicate side effects violating idempotency |
| 15 | **Direct storage** | Use object key without capability | Private object cannot be downloaded |
| 16 | **Audit forging** | Caller emits forged `DocumentApproved` | Not treated as authority; audits record true origin |
| 17 | **Secrets in snapshots** | Serialize previews/events/logs | Contains no unnecessary tokens or keys |
| 18 | **Control-plane abuse** | Runtime role edits IAM/policies or disables audit | Blocked or requires dedicated admin authority |
| 19 | **Rollback/recovery** | Restore old version carrying revoked grant | Does not reopen access against current policy |
| 20 | **Legitimate flow** | Owner grants share on `DRAFT` document | Succeeds within scope/version with audit trail |

### 21.2. Unit Test Example for Immutable Snapshots

```typescript
// Illustrative code: plug in your test library's assertions when implementing.
const document = DocumentAggregate.fromVerifiedRow({
  id: "doc-A",
  tenantId: "tenant-A",
  ownerId: "owner-A",
  state: "DRAFT",
  version: 12,
  readers: ["user-X"],
});

const view = document.snapshot();
const before = document.snapshot();

try {
  // Type cast solely to simulate an unsafe consumer in test.
  (view.readers as string[]).push("attacker");
} catch {
  // A frozen view may throw at runtime.
}

const after = document.snapshot();
assert(after.readers.length === before.readers.length);
assert(!after.readers.includes("attacker"));
assert(after.version === before.version);
```

This is an **anti-aliasing test**, not an authorization test. Write separate tests with an authenticated actor lacking `document.grant_read` to verify **they cannot invoke authoritative write paths**.

### 21.3. Concurrency and Side-Effect Test Example

```text
TEST: revoked-or-locked-document-cannot-be-shared-from-stale-view
Initial:
  - Document D at version 12, state DRAFT, tenant A.
  - Actor holds policy permission at t1.
Flow:
  1. Request R1 loads snapshot D v12 and receives ALLOW.
  2. Request R2 locks D and commits v13.
  3. R1 attempts writing grant with expectedVersion=12.
Expected:
  - R1 gets conflict/does not commit.
  - D stays LOCKED with version >= 13 per versioning model.
  - Zero new grants, queue messages, or out-of-scope download URLs.
  - Audit distinguishes conflict from DENY or technical errors.
Evidence:
  - DB state, transaction outcome, grant rows,
    queue/storage state, policy decision, and audit.
PASS:
  - Zero business invariant violations occurred.
```

**Note:** in systems where permissions can be revoked from an external store, tests must also verify permission freshness/synchronization or delegation constraints, not merely document version.

## 22. Illustrative ADR: Protecting Document-Sharing Permission Changes

**Context:** Document API serves multiple endpoints, plugins, and workers. Currently repositories return mutable entities to controllers; several endpoints use `Object.assign` for updates. A preview plugin can retain references to grant sets. Permissions are cached by user ID; writes lack version guards.

| ADR Section | Content |
|---|---|
| **Assets** | Document state, owner/tenant, grants, policy decisions, copies, and credentials |
| **Threat model** | User A submits disallowed fields, plugin mutates aliases, two writers race, worker honors stale decisions |
| **Invariants** | Only authorized commands modify owner/tenant/grant/state; never modify another tenant's documents; `LOCKED` documents cannot be shared |
| **Option A** | Keep shared mutable entities, add manual validation per endpoint |
| **Option B** | Aggregate encapsulating state + narrow commands, immutable read DTOs, PEP, conditional writes/version guards |
| **Option C** | Immediately adopt event sourcing / append-only history across the entire domain |
| **Illustrative decision** | Choose B; use controlled audits/events where needed without forcing C globally unnecessarily |
| **Rationale** | B addresses aliasing, mass assignment, and core TOCTOU without C's storage/projection complexity |
| **Permissions and boundaries** | Plugins view snapshots only; runtime DB roles narrow; admin/CI-CD never share user write paths |
| **Policy lifecycle** | Authorizer evaluates per action/resource/version; scoped caches with revocation SLAs |
| **Failure handling** | Without `VALID ALLOW` or on version conflict → no write; zero fail-open |
| **Trade-offs** | Adds DTO mapping, command handlers, conditional repository operations, concurrency tests |
| **Evidence** | Mass assignment, deep alias, wrong tenant, wrong action, stale snapshot, decision cache, worker replay |
| **Residual risks** | Command handler bugs, legacy broad DB privileges, process RCE, faulty policies, over-privileged control plane |
| **Monitoring** | Conflict/retry rates, unauthorized attempts, state-transition errors, policy version drift, p95 latency |
| **Owners** | Domain team, API/worker teams, data/IAM/security, and operations |
| **Re-evaluation triggers** | High write concurrency scaling, new event-audit mandates, retention shifts, or adding untrusted plugins |

This ADR is a **decision-making example**, not a claim that event sourcing is unsafe or that encapsulation requires OOP classes. A pure functional module with immutable inputs and command handlers can enforce identical invariants. Pick mechanisms fitting your ecosystem and failure impact, not superficial style.

## 23. Scenario Exercise: Refactoring a Document Service with Multiple Mutation Paths

A SaaS architecture includes:

```text
Browser -> Public API -> Document Service -> DB
                              |
                              +-> Preview Plugin
                              +-> Export Queue -> Worker -> Result Bucket
Support Tool -> Internal Document API
CI/CD -> Policy Config + IAM
Backup Job -> Data Export
```

Details:

1. `PATCH /documents/{id}` runs `Object.assign(document, req.body)` then `save(document)`.
2. `Document.getReaders()` returns the live `Set<string>`.
3. `PreviewPlugin.render(document)` receives the full aggregate and can invoke state-updating methods.
4. `UserContext` is frozen with `Object.freeze`, yet `roles` is a mutable nested array.
5. Worker receives `{docId, tenantId, authorized:true}` and runs an hour later.
6. `authzCache[userId]=ALLOW` omits action/resource/version.
7. Repository `save` overwrites records even if another request locked the document since load.
8. Audit service logs success before DB commit and includes raw access tokens in payloads.
9. On PDP timeout, internal API allows requests because they "come from inside the VPC."
10. CI/CD holds one credential capable of editing policies, bucket ACLs, and runtime roles.

### Tasks

1. Identify at least **eight encapsulation, immutability, or authorization violations**, distinguishing in-memory object bugs from infrastructure bypasses.
2. Write invariants: owner/tenant cannot change via ordinary patches, grants cannot change when `LOCKED`, user A cannot edit B, workers execute only valid jobs.
3. Propose allowlisted input DTOs, immutable read models, and domain commands `rename`, `grantRead`, `lock` with clear responsibilities.
4. Write code or pseudocode returning snapshots so consumers hold no aliases to sensitive `Set`/`Map`/nested state.
5. Pinpoint where PEPs verify actor–action–resource–context; explain why `Object.freeze` does not replace PEPs.
6. Design conditional repository writes and concurrency tests for two parallel requests; describe version-conflict handling.
7. Design lifecycles for permission caches, policy bundles, and jobs to prevent stale `ALLOW` reuse.
8. Design properly sourced, timed, token-free audit events; explain recovery when audit emission fails.
9. Restrict privileges of plugins, workers, DB, storage, and CI/CD even assuming internal code compromise.
10. Write at least **six negative tests**, one concurrency test, and one positive test, checking evidence across DB/queues/storage/IAM.
11. Draft an ADR comparing shared mutable entities, encapsulated aggregates + immutable DTOs, and event sourcing, including performance and complexity criteria.

### Solution Hints

- **Stop mass assignment:** map only editable DTO fields into commands; owner/tenant/state/permissions never update via generic patches.
- **Break mutable aliases:** every consumer read model is a fresh snapshot with safe nested copying; never return internal `Set`/`Map`.
- **Untrusted low-privilege code:** give plugins minimal data views; for untrusted code execution, apply true runtime isolation.
- **Keep AuthZ independent:** authenticated principals are not automatically permitted to `grantRead`; PEPs check object and scope, never `authorized:true` flags.
- **Block stale updates:** enforce version/state predicates at write time and wrap grants in transactions; never `forceSave` on conflict.
- **Revocation and errors:** immutable decisions do not last forever; `UNKNOWN`/`ERROR` timeouts never become `ALLOW`.
- **Audits and privacy:** emit events from authoritative sources with minimal fields once commits confirm, protecting retention.
- **Infrastructure:** compromised processes must hold no excess DB/KMS/IAM roles; guard every write path outside the main API.

**Discussion question:** If a document uses `Object.freeze(document)`, yet the API accepts `tenantId=B` and directly calls a DB stored procedure that writes permissions under a superuser account, is the system secure? **No.** In-memory immutable objects block only reference-based mutation, whereas the stored procedure and credentials remain an active bypass path. You need AuthZ, narrow scopes/identities, and asset-level enforcement.

## 24. Pre-Deployment Checklist

- [ ] Clearly documented invariants for owners, tenants, grants, states, and authorized editors?
- [ ] Distinguished encapsulation, immutability, immutable snapshots, and append-only history?
- [ ] Sensitive fields unexposed via generic setters or `Object.assign` from inputs?
- [ ] Input DTOs accept only allowed fields, with schemas and values validated at trust boundaries?
- [ ] Domain exposes only meaningful commands, preventing plugins/controllers from directly mutating permissions/state?
- [ ] Getters never return references to internal mutable `Set`/`Map`/arrays/objects?
- [ ] Read models are scoped projections omitting unneeded secrets or personal data?
- [ ] `readonly`, `const`, or shallow `Object.freeze` never mistaken for deep immutability or RCE protection?
- [ ] Low-trust layers constrained by process/OS/IAM isolation beyond code encapsulation when threats require?
- [ ] Every command enforces AuthN/AuthZ per subject–action–resource–context, not merely `isAuthenticated`?
- [ ] PEPs block side effects before DB writes, queue publishes, object writes, or provider calls?
- [ ] Domain invariants and DB/storage constraints/roles reinforce each other without direct-write bypasses?
- [ ] Repositories write with version/state/transaction checks, handling 0-row conflicts and TOCTOU?
- [ ] `ALLOW` caches bind action/resource/context/version or enforce equivalent invalidation?
- [ ] Identity snapshots and policy decisions are never honored indefinitely after revocation?
- [ ] Async tasks separate creation, execution, publishing, and download, enforcing job scope/TTL/idempotency?
- [ ] Policies/configs deploy as versioned/provenance-verified artifacts; runtimes cannot alter permissions?
- [ ] Policy rollouts/rollbacks, version skew, and stale caches handled safely?
- [ ] Append-only audits/events have verified provenance, timing, integrity, access controls, and retention?
- [ ] Logs, DTOs, snapshots, and queues avoid copying tokens, private keys, or unneeded PII?
- [ ] Secret rotation/revocation and data deletion still work despite immutable snapshots?
- [ ] When PDP/PIP/cache/DB/workers fail, systems never fail-open or drop version guards?
- [ ] Debug, support, admin, migration, backup, and direct-storage paths checked against bypasses?
- [ ] Tests verify mass assignment, aliasing, nested state, stale versions, wrong tenants, and real side effects?
- [ ] ADR captures threat model, design, costs, owners, residual risks, and re-review triggers?

**Key takeaway:** *Encapsulation* protects **which paths may alter state**, while *immutability* protects **shared values/snapshots from unintended modification**. Combined properly, they eliminate mutable aliases, mass assignment, half-baked intermediate states, and reliance on arbitrary setters. Still, an immutable snapshot can be **wrong, stale, or handed to an unauthorized recipient**. Secure design must continue verifying principals, evaluating permissions per action/resource/context, executing with minimal credentials, and binding versions/states at commit time. Use both principles to shrink attack surfaces and make invariants testable—**never as a substitute for authorization, isolation, fail-secure behavior, or infrastructure-level data controls**.
