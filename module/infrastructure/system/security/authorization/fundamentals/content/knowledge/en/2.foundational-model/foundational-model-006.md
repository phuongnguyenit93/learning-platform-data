# Policy in Authorization Systems

## 1. What Is a Policy and What Problem Does It Solve?

An **authorization policy** is a set of rules specifying **which subject can perform which action on which resource, under which conditions**. When an access request arrives, the system evaluates the policy against request details to produce an **allow** or **deny** decision.

For example, in an enterprise document management application:

> A member with the `editor` role may update documents belonging to their tenant while the document is unlocked; exporting confidential documents requires the `admin` role and an MFA-verified login session.

The rule above is a **policy**. Assigning the `editor` or `admin` role to a person is granted-access data (*entitlement*); verifying that the user has logged in is *authentication*; and **authorization** is evaluating a specific request against the policy and enforcing the decision server-side. These three concepts are related, yet perform distinct responsibilities.

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, policy is the foundational component connecting the **subject – action – resource – context** model with RBAC, ABAC, object-level access, tenant boundaries, server-side enforcement, governance, auditing, and access-control testing.

### Learning Objectives

After this lesson, learners can:

1. Describe the structure of a policy and distinguish a policy from roles, permissions, and entitlements.
2. Explain how a system evaluates a policy for a request, including **deny by default** and how conflicting rules are resolved.
3. Write sample policies combining RBAC, resource attribute conditions, and tenant boundaries.
4. Identify where policies are enforced on the server, how they are versioned, how decisions are logged, and how to build test suites.

## 2. Decision Model: Subject, Action, Resource, Context

An authorization request can be modeled as follows:

```text
decision = Evaluate(policy, subject, action, resource, context)
```

| Component | Question | Example |
| --- | --- | --- |
| **Subject** | Who is making the request? | User `u42`; `editor` role in tenant `T1`; active membership |
| **Action** | What do they want to do? | `document:read`, `document:update`, `document:export` |
| **Resource** | What is being acted upon? | Document `D9`, belongs to `T1`, status `draft`, classification `restricted` |
| **Context** | What conditions apply? | Verified active tenant, MFA session, timestamp, or device trust |
| **Policy** | What conditions determine allow/deny? | Only an `editor` may update unlocked documents within their own tenant |

Two requests from **the same user** can yield different outcomes when the action, resource, or context changes. For example, the `document:update` permission does not mean being able to update **every** document. Likewise, having the `admin` role in tenant `T1` does not automatically grant `admin` in `T2`.

Request fields require trusted sources:

- **Identity and session attributes** are confirmed from server-verified sessions/tokens; never trust client-asserted `userId`, `role`, or `mfa=true`.
- **Roles, memberships, and object permissions** are fetched from a trusted authorization data store, while also checking scope and validity.
- **Resource attributes** are read on the server, preferably via tenant-scoped queries; user-supplied `documentId` is merely an identifier to look up.
- **Context** such as active tenant, current time, or authentication assurance level must be established and verified by an authoritative system component.

## 3. How Is a Policy Structured?

Depending on the system, a policy may take the form of a permission table, configuration, source code, or a dedicated policy language. A rule model typically has the following parts:

| Part | Function | Example |
| --- | --- | --- |
| **ID and version** | Identification, change control, and auditability | `document-access`, `v3` |
| **Scope** | Constrains where the policy applies | Entire service, a single tenant, a resource type |
| **Target** | Selects requests to which the rule applies | `action = document:update` |
| **Effect** | Rule outcome | `ALLOW` or `DENY` |
| **Condition** | Evaluates conditions on subject, resource, and context | `resource.tenantId == activeTenantId` |
| **Combining rule** | Resolves multiple matching rules | `deny-overrides` (deny rules win) |
| **Default** | Behavior when no allow rule matches | `DENY` |

Below is an **illustrative policy YAML example**, not syntax directly executable in a specific engine:

```yaml
id: document-access
version: 3
scope: tenant
defaultEffect: DENY
combiningAlgorithm: deny-overrides

rules:
  - id: deny-cross-tenant
    effect: DENY
    when: >-
      resource.tenantId != context.activeTenantId

  - id: deny-inactive-member
    effect: DENY
    when: >-
      subject.membership.active != true

  - id: allow-update-draft
    effect: ALLOW
    action: document:update
    when: >-
      subject.membership.tenantId == context.activeTenantId
      and subject.membership.role in [editor, admin]
      and resource.status == draft

  - id: allow-export-restricted
    effect: ALLOW
    action: document:export
    when: >-
      subject.membership.tenantId == context.activeTenantId
      and subject.membership.role == admin
      and resource.classification == restricted
      and context.mfaVerified == true
```

In this example, two `DENY` rules block cross-tenant access and inactive memberships. The `ALLOW` rule for updating draft documents takes effect only when no deny rule triggers. There is no rule allowing document reads or normal exports, so those operations are **denied by default** in this illustrative policy set; a real system must add policies for every business operation it intends to support.

The condition `resource.tenantId != context.activeTenantId` **does not replace** verifying that the user holds membership in the active tenant: both valid membership and resource attributes must be checked. To adopt a policy engine, you must explicitly map its syntax, data types, missing-value semantics, combining algorithms, and error-handling behavior.

## 4. From Policy to Decision: Evaluation and Rule Combining

A policy typically produces one of the following logical outcomes:

- **`ALLOW`**: qualifying allow rules matched and were not overridden by a higher-priority deny rule.
- **`DENY`**: a deny rule applied, or there is no basis to grant access under the deny-by-default principle.
- **`NOT_APPLICABLE`**: the policy or rule does not apply to this request (present only in certain engines/tools).
- **`INDETERMINATE`/`ERROR`**: reliable evaluation failed due to missing required attributes, policy loading failure, data-source failure, or execution errors (engine-dependent).

Key security rule: **only execute the action when the final overall decision is a valid `ALLOW`**. Never infer that `NOT_APPLICABLE` or an evaluation error means allow.

Common combining strategies when multiple rules apply:

| Strategy | Interpretation | When to Consider? |
| --- | --- | --- |
| **Deny-overrides** | If an effective `DENY` rule applies, the final result is deny even if an `ALLOW` exists | Usually suited for safety guardrails such as blocking cross-tenant access |
| **Permit-overrides** | An `ALLOW` can take precedence over a `DENY` | Use only when you fully understand how the engine combines errors and exceptions; prone to unintended grants |
| **First-applicable** | Takes the outcome of the first matching rule | Requires stable, well-tested, and reviewed rule ordering |
| **Only-one-applicable** | Only one policy may apply; multiple matches indicate an error to resolve | Useful when policy scopes must remain strictly disjoint |

Exact names and semantics depend on the engine. For example, one engine returns `DENY` on missing attributes while another returns an error; some support *obligations* or *advice* attached to the decision. Therefore, the engineering team must **explicitly define the evaluation contract** and test invalid, missing, overlapping, or conflicting rules.

### Request Evaluation Flow

```mermaid
flowchart TD
    A["API receives request"] --> B["Authenticate and obtain trusted subject"]
    B --> C["Load membership, resource, context, and current policy"]
    C --> D{"Required data complete and valid?"}
    D -->|No| E["Do not execute; return safe error/denial"]
    D -->|Yes| F["Evaluate rules + combining strategy"]
    F --> G{"Final decision = ALLOW?"}
    G -->|No| H["PEP denies operation"]
    G -->|Yes| I["PEP allows operation execution"]
    E --> J["Record appropriate event/audit"]
    H --> J
    I --> J
```

A policy may apply to **a single action**, **a resource type**, **a tenant**, or **an organizational scope**. The engine must combine scopes properly so that a broad `ALLOW` does not bypass an object-level or tenant-level deny policy.

## 5. Relationship Between Policy and Authorization Models

A policy describes **decision rules**; RBAC, ABAC, and relationship/object-based permissions describe **data sources or ways of expressing conditions** that a policy can rely on.

| Model | Example Policy Condition | Risk of Superficial Checks |
| --- | --- | --- |
| **RBAC** – Role-Based Access Control | `membership.role in {editor, admin}` for `document:update` | Role leaks across tenants or applies to every object |
| **ABAC** – Attribute-Based Access Control | `resource.status == draft` and `context.mfaVerified == true` | Attributes taken from client or missing blocking conditions |
| **ACL / Object-Level Permissions** | `(subject.id, document.id, write)` present in allow list | Checking permission only at the resource-type level while ignoring target object |
| **ReBAC** – Relationship-Based Access Control | `subject` is `owner` or `collaborator` of the document | Stale relationships, wrong traversal, or scope confusion |
| **Tenant isolation** | `membership.tenantId == context.activeTenantId == resource.tenantId` | Cross-tenant data exposure or modification despite seemingly valid role/permission |

A single policy can combine multiple models. For instance, the role `editor` (RBAC) **and** document in `draft` (ABAC) **and** matching tenant (scope check) may all have to hold simultaneously. You do not have to force an entire system into one single model.

A **permission** such as `document:update` describes an action that can be granted; an **entitlement** is the fact that a permission, role, or feature has been granted to a subject/tenant; a **policy** decides whether that entitlement together with other conditions is sufficient to allow **the current request**. In a pure ABAC model, a policy can decide from attributes and relationships without requiring an explicit entitlement list.

## 6. Implementation Example: Server-Side Document Policy

Consider a document service using the following rules:

1. Without an active membership or when the document is outside the active tenant, always deny.
2. Roles `viewer`, `editor`, and `admin` may view documents in their tenant when the document is not `deleted`.
3. Roles `editor` and `admin` may update **draft documents** within the same tenant.
4. Only `admin` may export `restricted` documents, and the session must satisfy MFA. Normal documents may be exported by `editor` or `admin` under the same tenant condition, without requiring MFA in this example.
5. All other cases are denied.

For clear testing, we write a **pure** policy function decoupled from HTTP and the database:

```ts
type Action = "document:read" | "document:update" | "document:export";
type Role = "viewer" | "editor" | "admin";
type Effect = "ALLOW" | "DENY";

type Subject = {
  userId: string;
  membership: { tenantId: string; role: Role; active: boolean } | null;
};

type Document = {
  id: string;
  tenantId: string;
  status: "draft" | "published" | "deleted";
  classification: "normal" | "restricted";
};

type AuthzInput = {
  subject: Subject;
  action: Action;
  resource: Document | null;
  context: { activeTenantId: string; mfaVerified: boolean };
};

type Decision = {
  effect: Effect;
  reason: string;
  policyId: "document-access";
  policyVersion: 3;
};

function evaluateDocumentPolicy(input: AuthzInput): Decision {
  const deny = (reason: string): Decision => ({
    effect: "DENY",
    reason,
    policyId: "document-access",
    policyVersion: 3,
  });
  const allow = (reason: string): Decision => ({
    effect: "ALLOW",
    reason,
    policyId: "document-access",
    policyVersion: 3,
  });

  const { subject, action, resource, context } = input;
  const membership = subject.membership;

  // Guardrails applied before any ALLOW rules.
  if (!membership?.active) return deny("inactive-or-missing-membership");
  if (!resource) return deny("resource-not-found");
  if (
    membership.tenantId !== context.activeTenantId ||
    resource.tenantId !== context.activeTenantId
  ) return deny("tenant-mismatch");
  if (resource.status === "deleted") return deny("resource-deleted");

  const role = membership.role;
  if (action === "document:read") {
    return allow("read-with-active-membership");
  }
  if (action === "document:update") {
    if (resource.status !== "draft") return deny("not-a-draft");
    if (role === "editor" || role === "admin") {
      return allow("draft-editor");
    }
  }
  if (action === "document:export") {
    if (resource.classification === "restricted") {
      if (role === "admin" && context.mfaVerified) {
        return allow("restricted-export-with-mfa");
      }
      return deny("restricted-export-requires-admin-and-mfa");
    }
    if (role === "editor" || role === "admin") {
      return allow("normal-export");
    }
  }

  return deny("no-allow-rule-matched");
}
```

This function demonstrates writing a policy with **precedence-first deny guardrails** and explicit allow branches. It accepts data already prepared from trusted sources; it does **not** itself verify tokens, load memberships, or query objects. `Action` is an explicitly declared set; a real API must validate inputs at runtime, even when using TypeScript.

### Where to Call the Policy in an API

The pseudocode below shows the execution sequence; `load...` and `audit...` represent application services:

```ts
async function updateDocument(request: Request, documentId: string, patch: unknown) {
  const session = await requireValidSession(request);
  const activeTenantId = await resolveVerifiedTenant(session);
  const membership = await loadMembership(session.userId, activeTenantId);
  const resource = await loadDocumentInTenant(documentId, activeTenantId);

  const decision = evaluateDocumentPolicy({
    subject: { userId: session.userId, membership },
    action: "document:update",
    resource,
    context: {
      activeTenantId,
      mfaVerified: session.mfaVerified,
    },
  });

  await auditAuthorization({
    subjectId: session.userId,
    action: "document:update",
    resourceId: documentId,
    tenantId: activeTenantId,
    ...decision,
  });

  if (decision.effect !== "ALLOW" || !resource) {
    throw new ForbiddenError();
  }

  // Validate payload, then update using both ID and tenant, with appropriate
  // status conditions in the same transaction when consistency is required.
  const validatedPatch = validateDocumentPatch(patch);
  return updateDraftInTenantTransaction({
    documentId: resource.id,
    tenantId: activeTenantId,
    patch: validatedPatch,
  });
}
```

Filtering resources by tenant during queries and checking tenant in the policy are **two complementary layers of defense**. Never let the client specify `role`, `policyVersion`, effective `tenantId`, or an `ALLOW` result. For writes, handle the gap between check time and update time (*time-of-check to time-of-use*): use transactions, conditional updates, or re-checks if state or permissions may change concurrently. Data returned by reads, list queries, and exports must also enforce object-level restrictions, not just endpoint-level checks.

**Note on the example:** the `read` branch allows every active membership to read non-deleted documents within the same tenant because that is the assumed business policy. Systems holding sensitive data typically need further restrictions by classification, ACL, owner, or department. Do not copy an illustrative policy as a secure default for every product.

## 7. Where Do Policies Live in Architecture?

In a simple application, the policy function and enforcement point can live inside the same service. As systems grow, architectures commonly separate responsibilities:

| Component | Role | Example |
| --- | --- | --- |
| **PAP (Policy Administration Point)** | Author, review, approve, and publish policies | Reviewed policy repository, release pipeline |
| **PDP (Policy Decision Point)** | Evaluate requests against policies and return decisions | `evaluateDocumentPolicy()` or an authorization service |
| **PEP (Policy Enforcement Point)** | Block or allow actions at access points | Middleware/API handler, service method, data gateway |
| **PIP (Policy Information Point)** | Supply attributes and facts needed for evaluation | IAM, membership store, relationship store, resource database |

```mermaid
sequenceDiagram
    actor User as User
    participant PEP as API / PEP
    participant PIP as Permission data / PIP
    participant PDP as Policy evaluator / PDP
    participant DB as Resource store
    User->>PEP: Request operation
    PEP->>PEP: Authenticate and determine tenant
    PEP->>PIP: Fetch role, membership, attributes
    PIP-->>PEP: Verified data
    PEP->>PDP: subject, action, resource, context
    PDP-->>PEP: ALLOW or DENY + reason/version
    alt ALLOW
        PEP->>DB: Tenant-scoped operation
        DB-->>PEP: Result
        PEP-->>User: Success response
    else DENY or unable to evaluate
        PEP-->>User: Denial / appropriate error
    end
```

Key takeaway: **the PDP makes the decision, and the PEP ensures the decision is enforced**. A system with a sound policy on paper still has a vulnerability if an endpoint, background job, file download path, or internal operation bypasses the PEP. Checking buttons in the frontend improves UX only and is not a data protection mechanism.

If policies run in a dedicated service, align on API contracts, latency, timeout bounds, input schemas, logging, behavior when the PDP is unavailable, and cache update strategies. **Never allow access just because the authorization service encountered an error.**

## 8. Policy Lifecycle Governance

Policies evolve with business needs and security requirements. Every change can broaden or narrow access for many users, so policies must be managed as production assets:

1. **Design and naming:** define clear actions/resources, with a policy ID, scope, owner, deny-by-default behavior, and rationale for every exception. Avoid vague names like `fullAccess` that omit tenant/resource scope.
2. **Review under least privilege:** grant only what is needed for approved work; prefer specific conditions and time-bounded access where appropriate.
3. **Review and test before release:** inspect newly permitted behaviors, newly blocked behaviors, impact across different tenants, and rarely used access paths.
4. **Controlled versioning and rollout:** version policies, record author/reviewer, use staging environments, roll out gradually, and maintain rollback paths.
5. **Auditing:** record policy changes (who, when, what changed) and runtime decisions (subject, action, resource, tenant, outcome, policy ID/version, reason code) without logging tokens or unnecessary sensitive data.
6. **Revocation and synchronization:** when membership or entitlements are revoked, determine update propagation latency across caches, tokens, and services; choose TTLs or invalidation mechanisms matching sensitivity.
7. **Behavioral observability:** monitor anomalous `DENY` rates, PDP/PIP errors, unexpected grants, and blocked cross-tenant attempts; audit events must support investigation without leaking secrets.

In multi-service systems, policies may be authored centrally for unified governance while evaluated locally to reduce latency, or evaluated centrally via an authorization service. Each choice must address **version skew across services** and **how long decisions can safely be cached**. No single cache setting is safe for all systems: the more sensitive the data, the tighter the tolerance for stale grants after revocation must be.

## 9. Testing Policies as a Security Contract

Do not test only `ALLOW` cases. Test suites must cover the boundary between valid requests and requests that must be denied.

| Test Case | Core Input | Expected Outcome |
| --- | --- | --- |
| Valid read | Active `viewer` in `T1`, reading non-deleted `T1` document | `ALLOW` |
| Valid draft edit | `editor` in `T1`, updating `draft` document in `T1` | `ALLOW` |
| Edit published document | `editor` in `T1`, updating `published` document | `DENY` |
| Viewer attempts edit | `viewer` in `T1`, updating `draft` document | `DENY` |
| Revoked membership | `editor` with `active=false`, `T1` document | `DENY` |
| Cross-tenant object | `admin` in `T1`, requesting `T2` document | `DENY` |
| Context vs membership tenant mismatch | `T1` membership but `T2` active tenant | `DENY` |
| Valid restricted export | `admin` in `T1`, `restricted` document, MFA verified | `ALLOW` |
| Restricted export without MFA | `admin` in `T1`, `restricted` document, MFA unverified | `DENY` |
| Missing resource | `resource=null` | `DENY` |
| Deleted document | Any role, `status=deleted` | `DENY` |
| Undefined action | Unexpected input after HTTP parsing | Rejected at validation layer, never executed |
| Policy/permission data load failure | PIP/PDP error or timeout | Do not execute; log error and respond appropriately |

Critical integration-level checks:

- **BOLA/IDOR:** swap `documentId` with the ID of an object owned by another user/tenant; confirm the API neither returns nor modifies unauthorized data, even when called directly bypassing the UI.
- **Path parity:** confirm the same policy is enforced across single-item read APIs, list APIs, file downloads, exports, GraphQL resolvers, background jobs, and internal data-access services.
- **Policy conflicts:** an `ALLOW` rule matches while a `DENY` rule applies; verify the outcome follows the published combining rule.
- **Missing data, type mismatches, expired tokens, newly revoked permissions:** verify no unintended `ALLOW` occurs when attributes are empty or caches lag; also test concurrent resource state updates.
- **Policy diffs:** compare decision sets before and after a new version, especially transitions from `DENY` to `ALLOW`, so reviewers clearly see expanded access.

A useful test property is: **for every document in `T2`, any membership existing only in `T1` can never receive `ALLOW`**, regardless of role, action, or MFA. This can be expressed as a table-driven test or property-based test. It establishes a *security invariant* stronger than testing a single cross-tenant ID.

## 10. Common Policy Design Mistakes

| Mistake | Failure Scenario | Remediation |
| --- | --- | --- |
| **Default allow** | A new action is added without a policy and still runs | Accept only a valid `ALLOW`; deny everything else |
| **Checking role only** | `admin` of tenant A downloads tenant B's document | Bind membership, active tenant, and resource tenant |
| **Trusting client-sent attributes** | Client self-asserts `role=admin`, `mfaVerified=true` | Read authentication, membership, and state from trusted sources |
| **Sound policy left unenforced** | Export endpoint forgets to invoke the PEP | Enforce at service boundaries and all data-access paths |
| **Overlapping rules without clear precedence** | A broad `ALLOW` overrides a `DENY` guardrail | Define combining rules, conflict test suites, and reviews |
| **Inconsistent policies across services** | One service allows while another denies the same operation | Govern versions/scopes clearly, contract-test, and synchronize rollouts |
| **Stale permissions live too long** | Departed member keeps using old tokens/caches | Design lifetimes, re-verification, or cache invalidation |
| **Inconsistent gap between check and write** | Document becomes locked right after edit permission was granted | Use conditional updates, transactions, or re-verification near execution |

## 11. Applied Exercise

A customer support product has two tenants `A` and `B`, with roles `agent`, `lead`, and `auditor`. Tickets have attributes `tenantId`, `assigneeId`, `status`, and `containsSensitiveData`.

Business requirements:

1. An `agent` may only update tickets in their own tenant that are assigned to themselves and still `open`.
2. A `lead` may reassign tickets within their own tenant, but cannot act across tenants.
3. An `auditor` may read tickets in their own tenant; if the ticket contains sensitive data, the session must satisfy MFA.
4. Anyone without an active membership must be denied all operations.

**Design on your own:** an appropriate set of actions (`ticket:read`, `ticket:update`, `ticket:assign`), `ALLOW`/`DENY` policies, server-side attributes to read, PEP placement, and at least six test cases (including cross-tenant access, wrong assignee, and missing MFA).

**Reference solution:** checking `membership.tenantId == ticket.tenantId` and `membership.active` serves as a guardrail for **every** action; `ticket:update` additionally requires `role=agent`, `assigneeId=subject.id`, and `status=open`; `ticket:assign` requires `role=lead`; `ticket:read` by an `auditor` requires MFA if `containsSensitiveData=true`. If the business wants `agent` or `lead` to read tickets as well, you must **specify an explicit `ALLOW` branch** rather than implicitly inferring it from update or assignment rights.

## 12. Key Takeaways

A quality policy must answer **who – does what – on which resource – in which context**, state `ALLOW` cases explicitly, and ensure every unsubstantiated case is safely denied. Policies must be **evaluated using trusted data**, **enforced server-side**, versioned, audited, and regularly tested. This is the foundation for implementing RBAC, ABAC, object-level, and tenant permissions while keeping access-control vulnerabilities under control.
