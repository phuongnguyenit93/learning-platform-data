# Encapsulation in Secure Design

A payment platform has a `Payment` object containing the fields `amount`, `status`, and `approvedBy`. To make reuse easy, the development team allows controllers, workers, and plugins to modify those fields directly. A controller checks permissions before marking `APPROVED`, but an event consumer sets `status = APPROVED` from the payload, and a customer support tool can update `amount` after it has already been approved. When one path goes unchecked, the system can issue excessive refunds or execute an unapproved transaction.

The issue here is not merely a missing check. **Sensitive state and operations have been exposed to too many components**, while the business conditions that must hold remain scattered outside. That is the kind of risk that **encapsulation** helps reduce: grouping data and the operations on that data inside a boundary with a clear contract, preventing external code from arbitrarily mutating internal state or using privileged capabilities outside their intended purpose.

In **secure design**, encapsulation is not just about using the `private` keyword. It is a way of **controlling the interaction surface** with protected assets: state, permissions, keys, connections, business operations, tenant data, and side effects. The goal is to ensure valid usage paths go through appropriate controls, while dangerous manipulation paths either do not exist or are tightly constrained.

This lesson, **"Encapsulation in Secure Design"**, belongs to the **Encapsulation** chapter of the **Secure Design Principles** module and focuses on principles, interface design, and practical verification. The content connects with **least privilege**, **secure defaults**, **complete mediation**, **defense in depth**, **fail secure**, **isolation**, identifying trust boundaries, reducing attack surface, and reviewing architectural decisions before deployment.

## 1. What Is Encapsulation?

**Encapsulation** is the principle of organizing software so that **state and implementation details are managed by one component**, while other parties interact through a **predefined interface**. The component retains authority to decide when state may be read or modified and which conditions must hold.

Example of a transaction object:

- **Internal state:** amount, currency, owner, version, approval status, state transition history.
- **Public interface:** `requestApproval()`, `approve()`, `execute()`, `cancel()`, `getSummary()`.
- **Invariants:** cannot `execute` when not yet `APPROVED`; cannot change `amount` after `APPROVED` without going through cancellation or re-approval.
- **Hidden details:** how state is stored, table structure, payment gateway token, how the ledger is synchronized.

Callers should not modify `transaction.status` or `transaction.amount` freely if that action can break an invariant.

### 1.1. Two Inseparable Components

1. **Hide and restrict access to internal state.** Do not let external components hold raw pointers, a DB client, or a mutable collection that can be modified arbitrarily.
2. **Expose only semantically meaningful operations.** Instead of `setStatus("PAID")`, provide `confirmVerifiedSettlement()` with conditions on evidence source, version, and business rules.

**Encapsulation does not mean never returning data.** It means data is returned or modified within an **approved scope and form**: a read-only snapshot, a field-filtered view, a bounded capability, or a validated operation.

### 1.2. A Simple Example

~~~typescript
// Ambiguous: every caller can modify state without preserving invariants.
type MutablePayment = {
  id: string;
  amountMinor: number;
  status: "PENDING" | "APPROVED" | "EXECUTED";
  approvedBy?: string;
};

payment.status = "EXECUTED";
payment.amountMinor = 9000000;

// Better direction: a public operation with preconditions.
// payment.executeApproved(verifiedExecutionContext)
~~~

The second form does not guarantee safety by itself; **the implementation of `executeApproved` must actually enforce permissions, state, version, and side effects**. The value of encapsulation is consolidating control paths in the right place so callers cannot easily bypass them by accident.

## 2. Why Does Encapsulation Matter for Security?

A system can be correct on every primary flow yet fail when secondary flows are added. When state or capabilities are broadly exposed, the number of places where things can go wrong grows:

| Exposed State/Capability | Who Can Misuse It | Consequence |
|---|---|---|
| User roles are a directly mutable object. | Another controller, import job, plugin, or debug tool. | Self-elevating roles, removing access restrictions. |
| `Payment.amount`/`status` are publicly mutable. | Webhook consumer, admin UI, recovery task. | Modifying a transaction after approval, executing the wrong amount. |
| Admin DB client is passed to many modules. | A compromised module or faulty query. | Reading/modifying data across multiple tenants. |
| KMS signer accepts arbitrary payload and `keyId`. | Low-privilege caller uses the signer as a confused deputy. | Generating signatures for unauthorized operations. |
| Shared cache returns a mutable object of another tenant. | Multiple requests/processes mutate the same reference. | Cross-user data or state leakage. |
| Config/security policy is retrieved and mutated by reference. | Another component alters timeouts, roles, or allowlists. | Disabling protections or implicitly opening permissions. |
| Secrets exist in objects/logs passed around broadly. | Unrelated workers, plugins, or middleware. | Credential leakage and expanded blast radius. |
| Event payload containing `approved=true` is trusted directly. | Faulty/compromised producer, DLQ replay. | Privileged consumer performs an unauthorized action. |

Encapsulation helps design **a clear control gate** before state changes or privileged capabilities are used. It also clarifies who owns the data, who is authorized to change it, and what happens when a request fails.

### 2.1. Encapsulation Supports Invariant Testing

If 18 scattered functions modify `payment.status`, all 18 paths must be tested. If all valid state transitions are forced through guarded domain operations, the team can write **focused test suites**, combined with system-wide testing to look for bypass paths.

### 2.2. Encapsulation Conditionally Reduces Blast Radius

Separating signing secrets from every controller and letting only a signing service use them for approved transactions can reduce impact when a controller is compromised. However, if a controller is allowed to send any arbitrary payload to the signing service, the boundary remains weak. **Interface restrictions must be paired with runtime permission limits and business checks**.

## 3. How Encapsulation Differs from Abstraction, Modularity, and Isolation

These concepts complement rather than replace one another:

| Principle | Guiding Question | Example |
|---|---|---|
| **Abstraction** | What capability does this API represent and what does it guarantee? | `approveRefund(refundId)` instead of `updateAnyField()`. |
| **Encapsulation** | Who owns the state/capability and through which path may it be manipulated? | Only `RefundService` transitions state and calls the payment provider. |
| **Modularity** | How are responsibility boundaries organized between components? | Refund, ledger, and notification are separate modules. |
| **Layering** | Which layer depends on/interacts with which layer? | API → authorization/domain → repository → storage. |
| **Isolation** | How far can a bug or compromise in one runtime affect other parts? | Plugins run in a sandbox with restricted identity and resources. |
| **Least privilege** | Exactly which permissions does a principal hold? | The refund worker cannot read secrets of the report service. |

A class with `private` fields loaded into the same process as untrusted code **is not a security sandbox**. A separate process sharing the same DB superuser also **lacks sufficiently strong data permission boundaries**.

### 3.1. Do Not Equate OOP Techniques with Security Boundaries

In programming languages, `private`/`protected` typically support **code organization and in-program access control**. Enforcement characteristics vary by language/runtime: for example, TypeScript `private` is primarily a type-checking restriction, whereas JavaScript private fields using `#` syntax enforce runtime access control. Even so, arbitrary code already running in the same process or with sufficient OS privileges may have many other paths to secrets and data.

**Key takeaway:** access modifiers help reduce coding mistakes, but defending against a malicious actor who already has code execution requires appropriate runtime/IAM/process/OS or service boundaries.

## 4. Protecting Invariants Rather Than Just Hiding Fields

An **invariant** is a property that must hold across all valid states of the system, including under errors, retries, and concurrency.

Example for refund workflows:

1. A refund always belongs to the right payment and tenant.
2. The refund amount must be positive and must not exceed the remaining refundable amount.
3. A refund cannot become `EXECUTED` unless approved according to policy.
4. Each operation ID must not produce an additional independent side effect when retried.
5. Once executed, the amount or beneficiary must not be silently altered.
6. Only the approved identity/workload may call the payment gateway.
7. Audit records must adequately link requester, approval, executor, and outcome per policy.

With publicly mutable state, every caller must remember and enforce all seven conditions. With good encapsulation, **the set of operations allowed to mutate state is narrowed** and controls sit close to side effects.

### 4.1. Write Operations Around State Transitions

Instead of exposing `setRefundStatus(value)`, define `requestRefund()`, `approveRefund()`, `executeApprovedRefund()`, `recordProviderSettlement()`, and `cancelRefund()`. Each function accepts and returns only the required data types; invalid state transitions are rejected.

### 4.2. Object-Level vs. System-Level Invariants

An object can preserve the validity of **a single refund**; however, capping total refunded amount for a payment requires considering **multiple concurrent refunds**, which may require database transactions, row locks, or constraints. A well-encapsulated class **does not automatically make concurrency or distributed transactions safe**. Each invariant must be enforced at the appropriate layer.

## 5. Encapsulating State at the Object Level

An object holding sensitive internal data should avoid returning a **mutable reference** to callers.

### 5.1. Anti-pattern: Getter Returning a Collection Directly

~~~typescript
class RoleAssignments {
  private roles: string[] = ["reader"];

  getRoles(): string[] {
    return this.roles; // Caller receives the internal array itself.
  }

  hasRole(role: string): boolean {
    return this.roles.includes(role);
  }
}

const assignments = new RoleAssignments();
assignments.getRoles().push("admin");
console.log(assignments.hasRole("admin")); // true: bypassed the role-granting operation.
~~~

The `private` keyword does not prevent callers from mutating array contents when a getter returns the same reference. The same problem applies to nested objects, `Map`, `Set`, buffers, cache entries, or ORM-managed entities.

### 5.2. Returning Snapshots and Providing Valid Operations

~~~typescript
class RoleAssignments {
  #roles = new Set<string>(["reader"]);

  listRoles(): readonly string[] {
    return Object.freeze([...this.#roles]);
  }

  hasRole(role: string): boolean {
    return this.#roles.has(role);
  }

  // Do not let callers self-grant admin via an arbitrary method.
  // Role grants go through a service with authorization and audit.
  applyApprovedGrant(grant: VerifiedRoleGrant): void {
    if (grant.targetId !== thisOwnerId(this)) {
      throw new Error("GRANT_TARGET_MISMATCH");
    }
    this.#roles.add(grant.role);
  }
}
~~~

**Illustrative example, not production code.** `VerifiedRoleGrant` must be created at a trust boundary and bound to action/target/tenant/granting authority; if callers can forge a grant or interact directly with underlying storage, this method still has bypass paths. `Object.freeze` here only freezes the **returned array**, and does not automatically deep-freeze any nested objects.

### 5.3. Assets Can Leak Through Serialization

An internal entity with fields such as `secretHash`, `mfaRecoveryCode`, `paymentToken`, `internalNotes`, or `roleFlags` should not be returned directly via JSON serialization. Use **purpose-built response DTOs/views** and field allowlists. TypeScript `private` does not guarantee that all runtime properties will be omitted during serialization; inspect how objects are actually constructed and transformed.

## 6. Preventing Mass Assignment via Operation Encapsulation

**Mass assignment** occurs when code uses a client payload to update an entity or model without restricting allowed fields. For example, an API allows a user to change their display name but also accepts `isAdmin`, `tenantId`, `balance`, or `approvalStatus`.

### 6.1. Dangerous Pattern

~~~typescript
// UNSAFE: payload may contain privileged fields.
async function updateProfile(req: HttpRequest) {
  await userRepository.update(req.params.userId, req.body);
}
~~~

A request could send:

~~~json
{
  "displayName": "An",
  "isAdmin": true,
  "tenantId": "tenant-b",
  "verifiedEmail": true
}
~~~

If the ORM or repository assigns all fields directly, the caller can modify attributes the API never intended to allow.

### 6.2. Separating Typed Commands and Business Operations

~~~typescript
const editProfileSchema = schema.object({
  displayName: schema.string().min(1).max(120),
  locale: schema.enum(["vi", "en"])
}).strict();

async function editOwnProfile(
  principal: VerifiedPrincipal,
  userId: string,
  raw: unknown
) {
  const change = editProfileSchema.parse(raw);
  const user = await userRepository.findById(userId);
  if (!user) return { status: 404 };

  const decision = await policy.evaluate({
    subjectId: principal.userId,
    action: "user.editProfile",
    resourceId: user.id,
    resourceTenantId: user.tenantId
  });

  if (decision !== "ALLOW") return { status: 403 };

  await userRepository.updateAllowedProfileFields(user.id, {
    displayName: change.displayName,
    locale: change.locale
  });
  return { status: 204 };
}
~~~

The schema is used as an illustrative model; a real API must verify the principal, handle policy errors safely, enforce concurrency controls, and ensure the repository does not update fields outside the allowlist. **Do not let clients edit an ORM entity directly and save it back verbatim** if the entity holds privileged state.

### 6.3. Distinguishing Editable Fields from Server-Owned Fields

A field appearing in a response does not mean the caller is allowed to update that field. For example, `verifiedEmail` may be displayed on a profile but only changed through an email verification flow; `balance` only changes through the ledger; `tenantId` may be managed by the organization rather than being an input to profile editing.

## 7. Encapsulation of Permissions and Principals

A business class may expose clear state-transition methods, yet if anyone can invoke them, security is still insufficient. **Encapsulation is effective when call paths are bound to real identity and permissions**.

### 7.1. Never Trust Client-Asserted Context

~~~typescript
// UNSAFE: caller self-asserts approval.
approvePayment({
  paymentId: request.body.paymentId,
  approvedBy: request.body.approvedBy,
  isAdmin: request.body.isAdmin
});
~~~

`approvedBy` and `isAdmin` in the request body are untrusted data. The API must derive the principal from an authenticated session/token and verify that the caller has permission to approve that specific payment.

### 7.2. Distinguishing Authorization Checks from Invariant Enforcement

- **Authorization:** is this principal allowed to approve this payment?
- **Domain invariant:** is this payment in `PENDING` state, with a valid amount, meeting approval conditions?
- **Enforcement:** do not persist `APPROVED` or emit an event if any condition is missing.
- **Data-plane boundary:** database roles, RLS, constraints, or IAM help limit impact if application code has a bug.

A good `approve()` method does more than check `status`. It must be **invoked through an authorized path**, or accept a securely created and verified capability/grant, and ensure the update targets the right object and context.

### 7.3. Avoid Checking Once at the Edge and Then Passing Broad Privileges

If a controller authenticates once and hands a raw `adminDb` to a worker, subsequent logic can operate out of scope regardless of how clean the domain object API is. Encapsulate resource access in narrow repositories/services and restrict runtime credentials rather than relying solely on a single middleware check.

## 8. End-to-End Example 1: Encapsulating Refund State Transitions

Suppose a multi-tenant SaaS has the workflow:

`PENDING → APPROVED → EXECUTING → SETTLED`, or `REJECTED`/`CANCELLED` depending on conditions. Each request contains `paymentId`, `tenantId`, `amountMinor`, `currency`, `requesterId`, and `version`.

### 8.1. Weak Design

~~~typescript
// Anti-pattern: object mutated from multiple entry points.
type RefundRecord = {
  id: string;
  tenantId: string;
  amountMinor: number;
  currency: string;
  status: string;
  approvedBy?: string;
};

async function webhookConsumer(event: any) {
  const refund = await adminDb.refunds.findById(event.refundId);
  refund.status = event.status;        // Trusts payload.
  refund.amountMinor = event.amount;  // Can modify after approval.
  await adminDb.refunds.save(refund);
}

async function execute(refund: RefundRecord) {
  await paymentProvider.refund(refund.amountMinor, refund.currency);
}
~~~

Different entry points can modify `amount`/`status`. A webhook with a valid signature does not prove the amount in the payload matches an approved payment; `execute()` does not verify state and policy before triggering side effects.

### 8.2. Domain Operations with Restricted State Transitions

~~~typescript
type RefundState =
  | "PENDING" | "APPROVED" | "EXECUTING"
  | "SETTLED" | "REJECTED" | "CANCELLED";

type ApprovedRefundGrant = {
  refundId: string;
  tenantId: string;
  approvedAmountMinor: number;
  expectedVersion: number;
  approvedBy: string;
};

class Refund {
  #state: RefundState;
  #version: number;

  constructor(
    readonly id: string,
    readonly tenantId: string,
    readonly amountMinor: number,
    readonly currency: string,
    state: RefundState,
    version: number
  ) {
    if (!Number.isSafeInteger(amountMinor) || amountMinor <= 0) {
      throw new Error("INVALID_AMOUNT");
    }
    this.#state = state;
    this.#version = version;
  }

  approve(grant: ApprovedRefundGrant): void {
    if (grant.refundId !== this.id || grant.tenantId !== this.tenantId ||
        grant.approvedAmountMinor !== this.amountMinor ||
        grant.expectedVersion !== this.#version ||
        this.#state !== "PENDING") {
      throw new Error("APPROVAL_CONFLICT");
    }
    this.#state = "APPROVED";
    this.#version++;
  }

  snapshot() {
    return Object.freeze({
      id: this.id,
      tenantId: this.tenantId,
      amountMinor: this.amountMinor,
      currency: this.currency,
      state: this.#state,
      version: this.#version
    });
  }
}
~~~

**This is an example of object-level encapsulation, not a complete solution.** `ApprovedRefundGrant` must be issued from an authoritative server source after verifying the actor, approval authority, and business policy; a self-constructed TypeScript object is not proof of authorization. The class alone does not guarantee atomicity when multiple processes update the DB concurrently, nor does it handle payment provider execution or idempotency.

### 8.3. Application Services Must Maintain Business Boundaries

~~~mermaid
sequenceDiagram
    participant U as Approver tenant A
    participant API as Refund API / PEP
    participant POL as Authorization PDP
    participant DB as Refund repository / transaction
    participant OUT as Outbox
    participant W as Refund worker
    participant PAY as Payment provider
    U->>API: POST approve refund R-42
    API->>DB: Load trusted refund state/version
    API->>POL: authorize requester, action, resource, amount
    POL-->>API: ALLOW or DENY
    alt ALLOW and valid state
      API->>DB: Conditional transition PENDING to APPROVED
      DB->>OUT: Approved event in same transaction
      OUT-->>W: Deliver approved jobId
      W->>DB: Verify state/version and reserve operation
      W->>PAY: Idempotent refund request
      PAY-->>W: Provider result
      W->>DB: Record outcome/reconcile
    else Not authorized or conflict
      API-->>U: Deny or conflict, no approval side effect
    end
~~~

Supporting controls:

- The API checks **requester and resource**, rather than reading `approved=true` from the body.
- The repository performs conditional updates using version/state and restricts the DB role.
- The outbox ensures state notifications are recorded in the same local transaction by design.
- The worker verifies job provenance, state, and technical permissions per function; it does not treat a message as the sole authorization decision.
- Provider calls use an idempotency/operation ID and require reconciliation on timeout; do not assume a DB transaction covers the provider.
- Audit records link the requester, approver, worker, and outcome.

### 8.4. Why Not Rely Solely on Guarded Setters?

A well-guarded private setter is not enough if a batch import or migration edits the DB table directly. Another process holding credentials to `UPDATE` any state can also bypass the class. **Invariant enforcement points must match real boundaries:** domain methods, transactions/services, DB constraints, IAM, and entry-point authorization.

## 9. Encapsulation in Repositories and Data Access

A repository may hide SQL yet still become an unrestricted read/write path if poorly designed.

### 9.1. Two Very Different Interfaces

~~~typescript
// Too many dangerous capabilities exposed to callers through one interface.
interface GenericRepository {
  runSql(sql: string): Promise<unknown>;
  updateAny(table: string, id: string, patch: unknown): Promise<void>;
  getAnyObject(key: string): Promise<Uint8Array>;
}

// Narrow interface with clear business semantics and data scope.
interface ReportReader {
  readApprovedReport(
    scope: VerifiedReportScope
  ): Promise<ReadonlyArray<ApprovedReportRow>>;
}
~~~

Interface limits only help if **`VerifiedReportScope` is actually verified** and `ReportReader` has only the permissions required for its job. If callers can construct an accepted scope themselves or pull a raw DB client from the dependency container, bypass paths still exist.

### 9.2. Authoritative Scopes

A scope may include `tenantId`, `reportId`, `allowedFields`, `resourceVersion`, `expiresAt`, and `jobId`. The scope must come from an authenticated policy/registry, not client-supplied values. A signature or opaque token only helps if the contract checks **issuer, audience, action, resource, expiration, and revocation**.

### 9.3. DB Roles and RLS as Additional Defense Layers

A well-encapsulated `ReportReader` running as a DB superuser can still be abused if the service is compromised. Use read-only roles, views, row-level security, or per-tenant data-plane separation where appropriate. RLS requires reviewing bypass privileges and context propagation; do not treat it as a replacement for business authorization in the API.

## 10. Encapsulation of Secrets and Privileged Capabilities

A **secret** may be an API token, password, private key, KMS credential, or provider token. A dangerous design pattern distributes secrets across many components "for convenience."

### 10.1. Anti-pattern: Returning Raw Secrets

~~~typescript
class PaymentConnector {
  constructor(private secretStore: SecretStore) {}

  async getProviderToken(): Promise<string> {
    return this.secretStore.get("payment-api-token");
  }
}

// Caller can log, store, or forward the token to plugins or other endpoints.
const token = await connector.getProviderToken();
~~~

Even if `PaymentConnector` is marked as a separate module, this getter grants **token usage capability** to every caller allowed to invoke the method.

### 10.2. Hiding Secrets and Exposing Narrow Operations

~~~typescript
class PaymentConnector {
  constructor(
    private readonly secretStore: SecretStore,
    private readonly client: RestrictedPaymentClient
  ) {}

  async submitApprovedRefund(
    approved: VerifiedRefundExecution
  ): Promise<ProviderOutcome> {
    // VerifiedRefundExecution must be produced by an authoritative workflow.
    // The token never leaves the connector as a return value.
    const token = await this.secretStore.get("payment-api-token");
    return this.client.refund({
      token,
      paymentId: approved.paymentId,
      amountMinor: approved.amountMinor,
      currency: approved.currency,
      idempotencyKey: approved.operationId
    });
  }
}
~~~

**Limitations:** callers can still abuse the connector if they can construct `VerifiedRefundExecution` themselves or if the method fails to verify approval provenance. In addition, code running in the same process with permission to read the secret store can bypass the class. For low-trust code, isolate the connector as a service with its own identity, caller authentication, authorization, and egress/IAM controls.

### 10.3. KMS and Sign Permissions

Keeping private keys inside KMS/HSM can prevent key export, yet **`Sign` is a security-sensitive capability**. Exposing `sign(keyId, arbitraryPayload)` to low-privilege callers lets them produce valid signatures outside authorized workflows. A stronger contract is `signApprovedPayment(paymentId)` that verifies content, transaction type, state, version, key, and principal.

## 11. Encapsulation of Configuration and Security Policy

A shared security policy object can become **mutable global state**. For example, a plugin might call `config.get()` and receive a direct reference to an object containing `allowedOrigins`, `requireMfa`, `tenantLimits`, and `signingKeyAliases`. If that object is passed by reference and mutable, the plugin can weaken protections system-wide.

Mitigation approaches:

- Return only the **read view** needed by the component.
- Do not expose policy admin APIs or mutable objects containing secrets to regular callers.
- Scope modification permissions; separate policy authors, reviewers, and deployers.
- Use immutable, versioned configuration snapshots with provenance and update validation.
- Do not allow callers to disable authorization or auditing via arbitrary flags.
- Define behavior when policy is missing, schema-invalid, or version-mismatched.

### 11.1. Do Not Confuse Type-Level `readonly` with Runtime Immutability

TypeScript `readonly` checks operations at compile time; the underlying data can still be mutated at runtime through aliases or external JavaScript. If immutable snapshots are needed, use appropriate copying/freezing mechanisms and **watch out for nested data**. Even so, defending against an attacker with code execution in the same process requires controls stronger than immutable objects.

### 11.2. Policy Administration Is a Privileged Capability

A user without permission to read data could alter policy to grant themselves read access. Therefore, encapsulating policy means not only hiding configuration but also **controlling permissions to grant, modify, and administer policy** and auditing all related changes.

## 12. Encapsulation Across APIs, DTOs, and Serialization

API boundaries typically convert internal objects into JSON or protobuf. Distinguish **domain entities** from **public representations**.

### 12.1. Avoid Returning Full Entities

A user entity may contain `passwordHash`, `mfaRecoveryCodes`, `apiTokens`, `internalFlags`, `roles`, `auditNotes`, `tenantId`, and `deletedAt`. If a controller returns the object fetched from the ORM, the serializer may unintentionally expose internal fields, especially when new columns are added to the DB schema.

A safer approach is an **allowlist view**:

~~~typescript
type PublicUserView = {
  id: string;
  displayName: string;
  avatarUrl: string | null;
};

function toPublicUserView(user: UserRecord): PublicUserView {
  return {
    id: user.id,
    displayName: user.displayName,
    avatarUrl: user.avatarUrl
  };
}
~~~

In practice, check role/tenant before fetching/returning the view, and protect data in logs and errors. DTOs do not enforce authorization by themselves, but they **limit the data that can be exposed through serialization**.

### 12.2. Separate Write DTOs from Read DTOs

Being allowed to view a field does not imply permission to modify it. An update DTO should contain only fields editable through that specific operation. Roles, `accountBalance`, `providerVerificationStatus`, and tenant ownership must have **dedicated workflows** rather than letting `update(anyPatch)` overwrite them directly.

### 12.3. Versioning Is Part of the Contract

When public APIs evolve, do not accidentally expose new internal fields or bypass field masks for older clients. For new versions, review **data scope, security guarantees, error handling, and compatibility paths**. An old endpoint with forgotten authorization remains a bypass path.

## 13. Encapsulation at Service Boundaries and Microservices

Encapsulation can exist at the module level or across entire services. A payment service can own payment state and forbid other services from updating its tables directly. However, this holds only if:

- The payment service owns the update interface.
- Other services lack DB credentials with permission to modify payment data directly.
- Request-receiving endpoints authenticate **workload identity** and authorize action/resource.
- Events/queues do not become a path to "update status from any producer."
- Administrative and deployment policies cannot be modified using permissions of low-trust services.
- Auditing, version/state guards, and distributed failure handling are in place.

### 13.1. How Shared Databases Undermine Ownership

Two services may have separate codebases and APIs yet share a single DB admin credential. In that case, a low-trust service can still modify tables of a sensitive service without calling its official API. **Organizational package/service boundaries do not equal database permission boundaries**.

### 13.2. Not Every Domain Object Needs a Microservice

Microservices incur network, deployment, consistency, and operational overhead. A modular monolith with strong encapsulation, proper DB roles, clear interfaces, and controlled side-effect flows can be safer than microservices sharing full-privilege secrets. **Choose boundaries based on assets and threat model**, not architectural trends.

## 14. Encapsulation in Queues and Asynchronous Workflows

Queues carry data across a time boundary and sometimes across a privilege boundary. An event emitted by a producer may reach a consumer running under a different, potentially stronger identity.

### 14.1. Never Let Payloads Self-Decide Authorization

~~~json
{
  "eventType": "RefundApproved",
  "refundId": "refund-42",
  "tenantId": "tenant-b",
  "amountMinor": 5000000,
  "approved": true
}
~~~

A consumer should not turn a payload into a state-update or refund command without verification. Events can be forged, replayed, duplicated, reordered, or stale relative to authoritative data.

### 14.2. Encapsulating State Transitions in Consumers

Consumers should receive minimal event data such as `jobId`/`refundId`, look up the authoritative record, and invoke a **business operation** that checks state and version. A sound flow:

1. Authenticate the producer/channel identity and publish permission.
2. Validate event type, schema, size, and version.
3. Read the job/refund server-side; verify tenant, resource, and state.
4. Evaluate applicable policy at execution time.
5. Reserve the logical operation using an appropriate idempotency mechanism.
6. Transition state conditionally within a DB transaction.
7. Call downstream services using scoped identity and capabilities.
8. Record outcome/audit; handle retries, DLQ, and reconciliation by failure cause.

**Transition encapsulation reduces the paths that can change state**, though it does not replace provenance, authorization, and atomicity checks.

### 14.3. Recovery and Secondary Paths

Schedulers, DLQ replays, support tools, or remediation scripts often have access to sensitive data. If they update status directly while bypassing domain logic, all encapsulation guarantees on the main API are broken. Override paths require authorization, audit, and clear scope—not a `bypass=true` parameter anyone can send.

## 15. Concurrency and Transactions: Limits of In-Memory Encapsulation

A class can prevent invalid `setStatus` calls in single-threaded execution. Yet when two processes run concurrently, both may read the same version and trigger side effects before updating the DB.

### 15.1. Lost Updates and TOCTOU

Scenario:

1. Worker A reads Refund `PENDING` version 3.
2. Worker B reads Refund `PENDING` version 3.
3. Both call `approve()` and see valid state on their separate objects.
4. Both write or call the provider, causing duplicate effects.

In-memory encapsulation **does not solve cross-process concurrency**. DB transactions, conditional updates, unique constraints, and idempotency are needed depending on system characteristics.

### 15.2. Conditional State Transition Example

~~~sql
-- Illustrative code; approver permission has already been verified at the business layer.
UPDATE refund_requests
SET status = 'APPROVED',
    version = version + 1,
    approved_by = :verified_approver_id
WHERE id = :refund_id
  AND tenant_id = :verified_tenant_id
  AND status = 'PENDING'
  AND version = :expected_version;

-- If affected row count != 1: do not assume success.
~~~

The SQL statement protects only part of the state. It does not by itself prove the approver is authorized, that the payment still has refundable balance, or that an external provider call is idempotent.

### 15.3. Indeterminate Downstream Outcomes

If a payment provider processed a request but the connection dropped before the system received the response, immediate retry can cause duplicate effects. The operation contract must define **`UNKNOWN_OUTCOME`** state, reconciliation logic, and a stable idempotency key. Avoid an API like `executeRefund(): boolean` that implicitly promises every error means no transaction occurred.

## 16. Encapsulation and Controlling Mutable Shared State

Some vulnerabilities occur not because an API allows direct state modification, but because of **shared references** across requests or tenants:

- A singleton holds `currentTenant`/`currentRole` and is mistakenly read by a later request.
- A cache stores mutable objects, and one caller mutates metadata so others receive altered results.
- A connection pool retains session context of tenant A when reassigned to tenant B.
- Middleware attaches the principal to an object reused across requests.
- Runtime config or allowlists are passed across multiple plugins with write access.
- Buffers containing secrets are reused without proper sensitive-data handling.

### 16.1. Design Principles

Prefer **per-request/per-invocation state** with clear ownership, snapshot across boundaries, avoid global mutable context, and reset shared resources per contract. Test with interleaved A/B requests, concurrency, mid-flight failures, and connection reuse.

### 16.2. Connection Pool Example

~~~text
Request A: acquires connection 7, sets tenant_context=A, runs query.
After error: connection is returned to pool without resetting session state.
Request B: acquires connection 7, a code path forgets to set tenant_context.
B's query accidentally runs under context A.

Actual behavior depends on DB/driver/pool/RLS and how context is set.
Use transaction-scoped context or appropriate connection reset/retire,
and verify with interleaved tenant tests.
~~~

A repository with private getters does not solve this bug because **the boundary requiring control lies in the shared database session**.

## 17. Plugins and Extensions: Untrusted Code Needs Stronger Boundaries

A plugin may be structured as a separate class or module, yet if it runs in the same process as the host with the same filesystem, network, or secret access, it can bypass the provided interface.

### 17.1. Capability APIs as Host Encapsulation

Instead of giving a DB client or secret store to a plugin, the host exposes narrow operations:

- `document.read(handleOfSelectedDocument)`.
- `output.write(handleOfCurrentJob, bytes)`.
- `notification.sendApprovedTemplate(templateId, recipientScope)`.
- `provider.callApprovedOperation(partnerId, reference)`.

Each operation must verify **plugin identity, installation, invocation, action, resource, tenant, TTL, permission state, and quota** from trusted sources. Plugins must never self-assert `isAdmin` or `tenant` in payloads.

### 17.2. Process/VM Isolation Complements Rather Than Replaces Permissions

Sandboxes, containers, WASM, or VMs provide varying levels of execution isolation. If a plugin still holds a token that can read an entire bucket, it can use that token while valid. Conversely, a well-scoped data broker without CPU/memory limits on the plugin can let the plugin exhaust host availability. Designs must combine **capability encapsulation, runtime isolation, least privilege, and resource quotas**.

## 18. Secure Defaults and Fail Secure in Encapsulated APIs

An abstraction needs safe defaults when callers omit information or dependencies fail.

| Situation | Dangerous Default | Safe Direction |
|---|---|---|
| `tenantId` omitted. | Use `allTenants`. | Derive tenant from verified principal or deny. |
| `action` unspecified. | Default to `admin`/`write`. | Select action from server operation, not free-form input. |
| Policy timeout. | Catch error and `ALLOW`. | Do not perform sensitive actions without a valid decision. |
| Owner metadata not found. | Allow if user is logged in. | Deny/controlled error; never infer privilege from missing data. |
| Encryption key missing. | Temporarily write plaintext. | Fail secure or use policy-approved mechanism. |
| No job ID for retry. | Generate a new ID every time. | Preserve logical operation ID or avoid blind retries. |
| Output masking unsupported. | Return the entire record. | Do not return responses bypassing required obligations. |
| Webhook unverified. | Trust provider due to internal URL. | Block side effects and handle errors per protocol. |
| No plugin quota. | Run without limits. | Apply safe limits, never fall back to unlimited. |

### 18.1. Error Types Are Part of the API Contract

A sensitive function should distinguish, where appropriate:

- `DENIED` / `NOT_FOUND` according to existence-hiding policy.
- `UNAUTHENTICATED`.
- `INVALID_INPUT`.
- `CONFLICT` or `STALE_VERSION`.
- `DEPENDENCY_UNAVAILABLE` / `POLICY_INDETERMINATE`.
- `UNKNOWN_OUTCOME` for external side effects.

Do not let callers catch all exceptions and assume nothing happened. **For operations with side effects, an "unknown" outcome is a real state that must be handled**.

## 19. End-to-End Case Study 2: DocumentAccess in a Multi-Tenant SaaS

A document platform for tenants A and B supports upload, preview, export, share, and download. A tenant A user may read A-17 but must not read B-93.

### 19.1. Architecture Without Safe Encapsulation

~~~mermaid
flowchart LR
    U["User A"]
    API["Controller/API"]
    ANY["Generic DocumentRepository"]
    DB[("Multi-tenant DB")]
    ST[("Shared object storage")]
    WORK["Export worker"]
    PLUGIN["Document plugin"]
    U --> API
    API -->|"findAny, updateAny"| ANY
    WORK -->|"admin DB access"| ANY
    PLUGIN -->|"raw storage client"| ST
    ANY --> DB
    API --> ST
    WORK --> ST
~~~

Key risks:

- Generic repository allows access by any ID or updating any field.
- Worker reads with a broad role and skips API authorization.
- Plugin is given a raw object storage client directly.
- Export files and download URLs may ignore user permissions.
- Changing share/owner/status may happen via client update patches.
- State and permissions are scattered across controllers, workers, and support scripts.

### 19.2. Design with Clear Ownership and Capabilities

~~~mermaid
flowchart TD
    U["User tenant A"]
    API["Document API: authn + PEP"]
    DOC["DocumentAccess service: ownership + invariant"]
    POL["Policy decision + trusted attributes"]
    DB[("DB scoped role / RLS where appropriate")]
    JOB[("Approved export job registry")]
    WORK["Export worker: limited identity"]
    OUT[("Private output storage")]
    DOWN["Download broker: authz"]
    PLUGIN["Isolated plugin runner"]
    CAP["Plugin capability broker"]
    AUD[("Independent audit")]
    U --> API
    API --> DOC
    DOC --> POL
    DOC --> DB
    DOC -->|"create approved scope"| JOB
    JOB --> WORK
    WORK -->|"verify job state"| DOC
    WORK --> OUT
    U --> DOWN
    DOWN --> DOC
    DOWN --> OUT
    PLUGIN --> CAP
    CAP --> DOC
    DOC --> AUD
    WORK --> AUD
    DOWN --> AUD
    PLUGIN -. "No raw admin DB/secret" .-> DB
~~~

Operations designed around clear purposes:

| Operation | Security Condition | Valid Effect | Disallowed Path |
|---|---|---|---|
| `readDocument(principal, id)` | User has read permission on object/tenant. | Returns field-scoped view. | Querying DB directly with arbitrary ID. |
| `shareDocument(principal, id, target)` | Sharer has share permission, valid target. | Creates audited/expiring grant per policy. | Directly patching ACL/owner. |
| `requestExport(principal, id)` | User has export permission, quota, valid data. | Creates approved job with server-side scope. | Enqueueing `approved=true` payload from client. |
| `executeApprovedExport(jobId)` | Job valid, matching resource/state/version. | Produces private job output. | Letting message pick SQL/tenant/bucket. |
| `downloadExport(principal, jobId)` | Caller authorized to download result per policy. | Returns narrowly scoped file/URL. | Directly downloading another user's object. |
| `pluginReadSelectedDocument(handle)` | Invocation has capability on exact file. | Returns selected file within scope. | Accessing raw DB or admin bucket. |

### 19.3. Keeping Policy Enforcement Points Non-Bypassable

A `DocumentAccess` service with well-designed methods still fails if legacy APIs, GraphQL resolvers, workers, support tools, or backup endpoints use other DB/storage clients directly. **Inventory all entry points** and restrict IAM/DB roles so technical permissions cannot easily bypass the contract.

### 19.4. Output Handling

Never return raw entities. Return DTOs/snapshots scoped by permissions and allowed fields; keep files private, enforce authorization in the download broker, and keep pre-signed URLs short-lived per risk level. If a user's access is revoked, define what happens to in-flight jobs, caches, and already-issued URLs; do not promise immediate revocation if the platform cannot support it.

### 19.5. Trade-offs

Authorization checks and domain operations can add latency and cost compared to direct DB queries. Optimize with batch evaluation, scoped read views, properly contextualized policy caches, DB RLS, or internalizing certain checks **without dropping invariants**. Stronger service separation increases operational cost but reduces privilege sharing with low-trust plugins and jobs.

## 20. Reviewing and Verifying Encapsulation Before Deployment

A security design review should answer sequentially:

1. **What assets need protection?** Money, roles, PII, tokens, secrets, keys, tenant data, audits, backups.
2. **Who owns state?** Is there one authoritative owner or multiple components mutating directly?
3. **What are the invariants?** Which state transitions must never be allowed?
4. **Which interfaces are public?** Are there overly broad generic `set`/`update`/`query`/`execute`/file-path or token getters?
5. **Who may call each operation?** Users, workers, plugins, webhooks, operators, CI/CD; under which identity?
6. **Which inputs are caller-controlled?** IDs, tenants, roles, statuses, SQL, URLs, object paths, `keyId`.
7. **Where is authorization enforced?** Are there alternative API/queue/DB/storage paths bypassing checks?
8. **How is concurrency protected?** Transactions, versions, row locks, constraints, idempotency.
9. **Which states are allowed on failure?** `DENY`/`ERROR`, unknown outcome, retries, timeouts, audit unavailability.
10. **How restricted are runtime credentials?** Objects and `private` fields do not protect against a process with superuser privileges.
11. **Are outputs and serialization safe?** No raw entity or secret exposure; proper field masking.
12. **Is there evidence?** Negative tests, fuzz/property tests, direct-path tests, and side-effect verification.
13. **Who can change contracts/policies?** Deployments, migrations, plugin updates, IAM, feature flags.
14. **Are trade-offs documented?** Latency, cost, blast radius, assurance limits, and owners.

### 20.1. Sample Component Review Table

| Component | Protected State/Capability | Exposed Operations | Required Controls |
|---|---|---|---|
| Refund aggregate | `amount`, `state`, `version`, `approval`. | `approve`, `executeApproved`, `settle`. | Policy, state/version, transaction, idempotency. |
| `DocumentAccess` | `owner`, ACL, `tenant`, file content. | `read`, `share`, `requestExport`. | Authn/authz, data scope, DTO, storage IAM. |
| Secret connector | Provider token and key alias. | `submitApprovedOperation`. | Workload identity, scope, no raw token getter. |
| Plugin broker | Host APIs and input/output files. | `readSelected`, `writeCurrentJob`. | Invocation, capability, quota, isolation. |
| Role administration | Role grants and admin privileges. | `grantRole`, `revokeRole`. | Actor permission, no mass assignment, audit. |
| Queue consumer | Job state and downstream effects. | `consumeApprovedJob`. | Producer provenance, registry, retry/idempotency. |

## 21. Security Encapsulation Test Matrix

Test only in authorized environments and scopes, using separate tenant fixtures and test credentials. Every test must verify actual outcomes in the DB, storage, external calls, and audit logs—not just the HTTP response.

| ID | Scenario | Expected Result |
|---|---|---|
| **EC-01** | User A reads a tenant B document via `DocumentAccess`. | No unauthorized data or metadata returned. |
| **EC-02** | User A reads a same-tenant document outside their assignment. | Object-level permissions enforced. |
| **EC-03** | Client sends `isAdmin=true` in profile update. | Field ignored or rejected; role unchanged. |
| **EC-04** | Client updates `tenantId` or `verifiedEmail` via regular patch. | Server-owned state cannot be changed. |
| **EC-05** | Getter returns roles; caller tries adding `admin` to collection. | Internal state and effective roles remain unchanged. |
| **EC-06** | Serializing user entity containing internal hash/token. | DTO omits sensitive fields. |
| **EC-07** | Transition refund `PENDING → EXECUTING` skipping `APPROVED`. | Blocked by domain/DB invariant. |
| **EC-08** | Modify `amount` after approval. | Rejected or forces re-approval per policy. |
| **EC-09** | Forge an approved grant via self-crafted payload. | Caller input is not accepted as proof of approval. |
| **EC-10** | Validly signed token with wrong audience. | Never becomes a `VerifiedPrincipal` for this API. |
| **EC-11** | Policy returns `DENY` on sensitive operation. | No protected side effect occurs. |
| **EC-12** | Policy timeout/`INDETERMINATE`. | Does not fail-open. |
| **EC-13** | Concurrent `approve` by two workers on same version. | Only valid transition succeeds; no double effect. |
| **EC-14** | Replay of already-processed refund message. | Idempotency/state guard prevents duplicate side effects. |
| **EC-15** | Worker crashes after provider success but before ack. | Reconciled/checked via operation ID before retry. |
| **EC-16** | Low-privilege producer pushes `approved=true` to queue. | Consumer verifies provenance/job and refuses unauthorized execution. |
| **EC-17** | Legacy API or GraphQL calls DB directly outside service. | Blocked by authz/data-policy controls. |
| **EC-18** | Plugin requests document handle of another tenant. | Denied by capability broker. |
| **EC-19** | Plugin attempts to obtain raw provider token or KMS key. | No capability exposed; no secret leaked. |
| **EC-20** | Caller sends arbitrary payload/`keyId` to signer. | Signing allowed only for valid business operations. |
| **EC-21** | Injecting private/metadata URL into HTTP wrapper. | Restricted by egress/SSRF controls per threat model. |
| **EC-22** | Caller mutates shared config snapshot and role cache. | Cannot alter policy or state for other callers. |
| **EC-23** | DB connection pool reuses tenant context after error. | Queries never leak into another tenant. |
| **EC-24** | File download request uses another user's `jobId`. | No unauthorized storage data returned. |
| **EC-25** | User permission revoked while job is pending. | Follows revocation and job lifecycle policy. |
| **EC-26** | API returns 403 but operation was already enqueued/sent to provider. | Test catches the bug; unauthorized side effects fail the test. |
| **EC-27** | Low-privilege deployer attempts to attach admin role to worker. | Blocked by IAM/control-plane policy. |
| **EC-28** | Authorized caller performs valid operation. | Positive control `ALLOW` succeeds within scope. |

### 21.1. Pseudocode Test for Getter Not Leaking Mutable State

~~~typescript
test("public role view does not allow modifying internal grants", () => {
  const assignments = RoleAssignmentsFactory.forReader("user-42");
  const snapshot = assignments.listRoles();

  expect(snapshot).toContain("reader");
  expect(() => {
    (snapshot as string[]).push("admin");
  }).toThrow();

  expect(assignments.hasRole("admin")).toBe(false);
});
~~~

The test relies on `Object.freeze` in the example; in JavaScript, not all mutation attempts throw identically between strict and non-strict modes, so tests should verify that **the underlying state remains unchanged** as the primary invariant.

### 21.2. Pseudocode Test for Mass Assignment and Side Effects

~~~typescript
test("edit profile does not grant admin via mass assignment", async () => {
  const principal = await fixtures.login("tenant-a-user");
  const response = await api.editOwnProfile(principal, {
    displayName: "User A",
    isAdmin: true,
    tenantId: "tenant-b"
  });

  expect([400, 422]).toContain(response.status);
  const stored = await users.find(principal.userId);
  expect(stored.isAdmin).toBe(false);
  expect(stored.tenantId).toBe("tenant-a");
  expect(await audit.hasUnauthorizedPrivilegeGrant(principal.userId))
    .toBe(false);
});
~~~

This is pseudocode; an API with a policy of ignoring unknown fields rather than rejecting them can also be safe if explicitly defined and tests prove **privileged fields are never written**. For side effects like payments, tests must observe provider/ledger/queue calls, not just HTTP status codes.

### 21.3. Property-Based Testing and Fault Injection

Generate combinations of roles, tenants, owners, resources, states, versions, amounts, and operations to test the invariant: **no unauthorized or invalid-state action creates a protected side effect**.

Inject faults at key points: before/after policy evaluation, after DB update before publish, before/after external provider calls, before ack, on DB connection reuse, on stale caches, and on role revocation. Focus on proving that enforcement boundaries keep state intact, never open permissions, and remain recoverable.

## 22. Sample ADR: Encapsulating Refund State and Provider Capabilities

~~~text
Title:
  Encapsulate refund workflow and payment provider invocation privileges

Problem:
  Multiple controllers and workers directly modify amount, status, and approvedBy.
  Payment connector exposes tokens and generic refund capabilities.

Assets:
  Balances and refund history, tenant scope, provider credentials,
  KMS signing capability, ledger, audit logs, and customer data.

Threat model:
  Low-privilege user may manipulate request ID/amount/status.
  Webhook/event producer or worker may be faulty or compromised.
  Do not assume attacker has cloud root; treat IAM/deploy compromise separately.

Ownership:
  Refund aggregate owns state/transitions.
  Refund application service owns authorization and workflow.
  Repository owns conditional DB state, versions, and transactions.
  Provider connector owns tokens; exposes only approved operations.

Invariants:
  Never execute when not APPROVED.
  Approval binds to exact refund/tenant/amount/version.
  No mass assignment of status or privileged roles.
  Never use messages/webhooks as sole proof of approval.
  Retries never issue a second refund outside the logical operation.
  DENY/ERROR never produces protected side effects.

Boundaries:
  Client → API: verified principal and input validation.
  API → domain/repository: action/resource and version guards.
  Queue → worker: producer identity + approved job registry.
  Worker → provider: scoped identity and idempotency.
  CI/CD → runtime: cannot self-grant IAM admin.
  Audit/backups outside worker deletion privileges.

Defaults/failures:
  Missing approval/metadata => do not execute.
  Policy timeout => do not ALLOW.
  Provider outcome unknown => reconcile before retry.
  Outputs/logs omit raw tokens and unnecessary data.

Evidence:
  EC-01..EC-28 (cases relevant to refunds),
  negative tests, concurrent worker tests, fault injection,
  DB version checks, provider calls, and audits.

Trade-offs:
  More explicit operations, transactions, and policy checks;
  fewer direct state mutation paths and reduced blast radius.

Residual risks:
  Bugs in domain/service/DB constraints, leaked provider credentials,
  control-plane privileges, providers lacking idempotency support,
  unverified privileged recovery procedures.

Owners:
  Payment domain owner, Security reviewer, Platform owner.
  Re-review when adding entry points, refund types, providers, or IAM grants.
~~~

## 23. Common Misconceptions

**"Encapsulation just means making all fields private."** `private` is a language mechanism; what matters is ownership, valid operations, invariants, caller permissions, and actual execution paths.

**"Code inside a class is automatically safe."** If the class returns mutable references, exposes generic setters, or another service has direct DB access, state can still be modified improperly.

**"A read-only return type cannot be modified."** Type-system `readonly` does not guarantee runtime immutability, and nested objects/references can still be mutable.

**"A method named `approve` proves valid approval."** Approval requires verified identity, permissions, resource, state, and trusted data sources. A method name does not enforce policy.

**"ORM validation alone prevents mass assignment."** Type/format validation is not field-level authorization. `isAdmin=true` is a valid boolean type yet still unauthorized.

**"An entity valid in memory means the DB is safe."** Concurrent transactions/workers can update concurrently; constraints, version guards, and distributed handling are required.

**"A layer already has authorization, so superuser credentials can be used everywhere."** If that layer is bypassed or the process is compromised, overly broad credentials cause a large blast radius. Combine with least privilege and data-plane policies.

**"Not exporting a private key prevents unauthorized signing."** KMS `Sign` permission is still a powerful capability; payload, key, and business approval must be restricted.

**"A plugin runs in another module so it cannot read secrets."** Modules/packages are not sandboxes. Runtime isolation and narrow tokens/capabilities are required.

**"If a message came through the queue, `approved` status is trustworthy."** Consumers must verify provenance and business state; retries and replays must not bypass policy.

**"Returning 403 proves there is no problem."** Side effects may already have occurred earlier. Tests must inspect DB, provider, objects, queues, and audit logs.

**"Fewer methods make an API safer."** A generic `execute(anyCommand)` method can be far more dangerous than narrow operations with clear contracts. The goal is **fewer unnecessary capabilities, not fewer method names**.

## 24. Self-Assessment Questions

1. What does encapsulation protect beyond hiding implementation details?
2. Distinguish encapsulation from abstraction, modularity, layering, isolation, and least privilege.
3. Why can a private `roles` array still be mutated if a getter returns the same reference?
4. What do TypeScript `private` and JavaScript `#private` provide, and why should they not be treated as a sandbox if an attacker can execute code in-process?
5. Name three critical invariants of a refund workflow and the appropriate place to enforce each.
6. Why should `setStatus(anyValue)` not be exposed on a business entity?
7. How does mass assignment differ from input validation? Why is `isAdmin` a valid boolean field yet still unauthorized to update?
8. When a controller enforces authorization properly but a worker holds an admin DB client, what bypass path remains?
9. Does passing a `VerifiedPrincipal` type prove identity on its own? Where must it be constructed?
10. Is an `APPROVED` domain object in memory sufficient to ensure two workers never execute the same refund?
11. Why might a payment provider return `UNKNOWN_OUTCOME`, and how does that affect retry semantics?
12. Which fields should not be automatically serialized from a user entity to a public API?
13. What risk exists when a signing service keeps keys in KMS yet exposes `sign(anyPayload)`?
14. Why does a raw provider token getter expand blast radius compared to narrow business operations?
15. How does `Object.freeze` on a returned array differ from deep immutability and runtime isolation?
16. A plugin only needs to read one file yet is given a full-privilege storage client. How should encapsulation be improved?
17. How can an event containing `approved=true` cause a consumer to transition state improperly?
18. Compare encapsulation across the `requestExport` API, the `executeApprovedExport` worker, and the download broker.
19. Why can a shared connection pool or cache leak tenant state even when classes use private fields?
20. When a policy service times out, how should an abstraction respond to avoid failing open?
21. Why is a generic repository with `runSql(sql)` and `updateAny()` unsuitable for low-privilege business callers?
22. When can a modular monolith be sufficiently secure without splitting into microservices?
23. Give five negative tests verifying that domain operations cannot be bypassed via legacy APIs, queues, DB, or plugins.
24. Write a short ADR stating ownership, security invariants, runtime permissions, failure modes, and evidence for a document-sharing authorization system.

**Conclusion:** **Encapsulation in secure design** means controlling how external code accesses **sensitive state and capabilities** through operations with explicit contracts, permissions, and invariants. Effective encapsulation prevents modules from arbitrarily mutating state, mass-assigning privileged fields, handling raw secrets, or bypassing workflows via secondary paths. It achieves full effectiveness only when combined with **authorization, data-plane privilege limits, transaction/concurrency controls, sandboxing for low-trust code, fail-secure behavior, and real side-effect testing**. The goal is not merely "clean" code, but **keeping safety conditions intact even as multiple callers, workers, and failure paths act on the system**.
