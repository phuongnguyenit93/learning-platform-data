# Reducing Rules and Exceptions

A multi-tenant system initially had simple authorization rules: employees view only their own organization's data; administrators operate within their granted scope; deny by default when no permission exists. After several years, the system accumulated dozens of rules such as "allow group X to view report Y," "exception for legacy endpoint," "allow tenant A on reconciliation day," and "skip checks in background jobs." Some rules duplicate others, some overlap or conflict, and nobody is certain which rule applies first.

**The risk does not lie only in a single wrong rule.** Risk also lies in humans struggling to understand the entire rule set, struggling to verify whether a change opens access elsewhere, and readily adding new exceptions as temporary fixes. Attackers can exploit an obscure processing path even when most protective mechanisms work properly.

In the **Economy of mechanism** chapter, the principle of *mechanisms simple and small enough to understand and verify* is applied to **reduce rules and exceptions**. The goal is to express security decisions with as few independent mechanisms as possible, with clear semantics, concrete scope, and invariants that remain unchanged as the system scales.

This contributes to the goals of *Secure Design Principles*: **least privilege, secure defaults, defense in depth, fail securely**, identifying **trust boundaries**, reducing the **attack surface**, and reviewing architectural decision risks before implementation.

## 1. What Is Economy of Mechanism?

**Economy of mechanism** is a security design principle emphasizing keeping protection designs and mechanisms **simple, compact, and easy to evaluate**. For a policy set, this means:

- Having an authorization or control model easily expressed in business language.
- Each rule has a clear purpose, scope, owner, and precedence.
- Common conditions are expressed in shared policy rather than copied into multiple endpoints.
- Rare exceptions are managed with expiration and bounded privileges, avoiding slowly turning into defaults nobody understands.
- Policy decisions can be tested for valid operations, denied operations, and dependency failures.

**Fewer rules are not automatically more secure.** A single `allow * on *` rule can replace hundreds of rules while eliminating all authorization. Conversely, multiple independent rules may be necessary to restrict distinct assets, tenants, and actions.

The right criterion is **the complexity that must be managed to uphold security invariants**. If merging rules cuts line count yet widens privileges, increases processing branches, or hides exceptions, that is not a successful application of economy of mechanism.

### How Are Rules and Exceptions Understood?

- **Rule:** a condition and outcome defined by policy. Example: "users with the `report_viewer` role read only reports belonging to authorized tenants."
- **Exception:** an allowance or handling different from normal rules, typically for rare or temporary needs. Example: an operator granted access to another tenant's report to handle an approved ticket, for two hours.
- **Security invariant:** a condition that must always hold, regardless of how rules or exceptions are configured. Example: "an account cannot perform administrative actions if identity is unverified."
- **Precedence:** the rule determining the final decision when multiple rules match. Example: mandatory organization-level blocks are evaluated ahead of ordinary scoped allow permissions.

It is vital to distinguish **intentional, controlled exceptions** from **accidental bypass paths**. If an API skips authorization when the policy component times out, that is a fail-open bug, not a valid exception.

## 2. Why Do Rules and Exceptions Grow Over Time?

Rule growth usually starts with seemingly reasonable decisions:

1. One customer needs different permissions from the rest; developers add `if (tenant === "A")`.
2. A legacy endpoint does not support the new policy yet; the team adds a `skipAuthorization` flag.
3. An internal job needs multi-tenant data; the team grants global permissions to the service.
4. Users report being denied; the team appends an `allow` downstream without knowing the original blocking rule.
5. A new release adds a check at the gateway while the service keeps different conditions, creating two policy sources.

Over time, the effective decision depends on **execution order, per-endpoint quirks, configuration across multiple systems, and data passed across trust boundaries**. Fixing one case can accidentally break or widen another.

The growth of complexity can be seen in this diagram:

```mermaid
flowchart TD
    A[Clear initial rules] --> B[New business needs]
    B --> C[Add custom condition or exception]
    C --> D[Rules overlap and precedence becomes unclear]
    D --> E[Tests miss rare combinations]
    E --> F[Hard to explain why Allow or Deny]
    F --> G[Add another rule to patch unexpected behavior]
    G --> D
```

This loop creates **policy debt** akin to technical debt: a small change requires many analysis steps and carries high regression risk. Economy of mechanism seeks to address the structural root of the loop rather than continually adding conditions to treat symptoms.

## 3. Classify Rules Before Simplifying

Do not lump all security policies into a single bucket. Each rule category has distinct scope and decision requirements.

| Rule Group | Example | Boundary That Must Be Clear |
| --- | --- | --- |
| Authentication | Token must have valid signature, matching `issuer`, and `audience` | Do not trust unverified claims |
| Business authorization | Only authorized users read or edit invoices | Permission on **exact resource and action** |
| Tenant isolation | Tenant A cannot read tenant B's private data | Tenant from trusted source and consistent policy |
| Network and service | Only service X may call port Y of database | Connection identity, source, destination, protocol |
| Data | Do not export payment columns out of scope | Query, response, export, cache, and replicas |
| Workflow | Request creator cannot self-approve | Real identity, transaction state, and version |
| Configuration | Debug mode disabled in production | Environment, config source, and fail-secure behavior |
| Operations | Break-glass is session-scoped and audited | Approver, expiration, scope, and revocation |

A policy can standardize how rules are written and tested, yet **context-aware decisions must still reside where sufficient information exists**. Gateways can check tokens and rate limits; services usually must check per-resource permissions; databases restrict read/write privileges and may enforce row policies. Do not "simplify" by deleting checks at necessary independent boundaries.

## 4. Signs a Rule Set Has Grown Too Complex

A rule audit can begin with these signs:

- **Duplication:** multiple rules share the same subject, resource, action, and conditions, yet are maintained in different places.
- **Overlap:** `allow` and `deny` rules both match a request; the result depends on declaration order or deployment config.
- **Unreachable rules:** a rule sits behind a broader rule and therefore never affects outcomes.
- **Special shortcuts:** `if admin`, `isInternal`, or `legacyMode` conditions skip all downstream controls.
- **Overly broad wildcards:** `*` used to fix a missing permission case accidentally grants unrelated permissions.
- **Non-expiring exceptions:** temporary access becomes permanent, with no owner or rationale remaining.
- **Vague conditions:** "allow if internal," without defining "internal" via identity and trusted sources.
- **Unexplainable decisions:** inability to tell which rule produced `ALLOW`/`DENY` or whether any rule was skipped.
- **Environment drift:** staging uses different policies than production due to accumulated, poorly tested configuration.
- **Unpredictable changes:** editing one rule requires manually testing dozens of undocumented cases.

These are signs calling for **inventorying and modeling**, not proof that rules can be deleted immediately. A rarely matched rule may still protect an emergency scenario or highly sensitive asset.

## 5. End-to-End Example: Report Read Permissions in a Multi-Tenant System

Suppose a SaaS platform has roles `viewer`, `analyst`, and `tenant_admin`. Only certain reports may be shared with external-tenant users through an approved mechanism.

### 5.1. Overlapping and Hard-to-Maintain Rules

The following code is an **insecure example**, used solely to illustrate the problem:

```ts
// DO NOT use in production.
function canReadReport(user, report, request) {
  if (user.role === "tenant_admin") return true;
  if (user.role === "viewer" && user.tenantId === report.tenantId) return true;
  if (user.role === "analyst" && user.tenantId === report.tenantId) return true;
  if (request.headers["x-internal"] === "true") return true;
  if (user.email.endsWith("@example.com")) return true;
  if (report.id === "legacy-42") return true;
  if (request.query.temporary === "1") return true;
  return false;
}
```

Risks appear in multiple places:

1. `tenant_admin` is allowed **without checking the report's tenant**.
2. Caller-controlled `x-internal` header and `temporary` query param can be spoofed.
3. Email domain is insufficient to prove permission to view a resource.
4. Special ID is hardcoded without an owner or expiration.
5. `viewer` and `analyst` rules duplicate the same condition.
6. If another endpoint checks differently, behavior becomes inconsistent.

Adding more `if` conditions for individual customers increases the chance of missing an access path. Decisions must move to a **structured policy model**.

### 5.2. Moving to Fewer, Clearer Invariants

Business rules can be described with core principles:

1. **Trusted identity:** only validly authenticated principals can read private reports.
2. **Default scope:** users only read reports belonging to tenants they are authorized for and with action `report.read`.
3. **Controlled sharing:** cross-tenant access is allowed only via a separate approved grant bound to a specific resource, recipient/group, read permission, expiration, and revocation status.
4. **Invariant guardrail:** a grant cannot override policies prohibiting sharing of sensitive data classifications; it cannot bypass authentication or expose out-of-scope fields.

At this point, `viewer` and `analyst` can both carry capability `report.read`, rather than having two copy-pasted rules. Other functional differences live in separate capabilities without affecting report-read rules.

### Decision Diagram

```mermaid
flowchart TD
    R[Report read request] --> A{Identity verified?}
    A -->|No| D[Deny]
    A -->|Yes| P{Mandatory policy permits?}
    P -->|No or unknown| D
    P -->|Yes| T{Valid tenant and action permission?}
    T -->|Yes| L[Return allowed fields]
    T -->|No| G{Valid share grant, matching resource and scope?}
    G -->|Yes| L
    G -->|No or error| D
```

This diagram is a **design framework**; the policy evaluator and query path must process data in the right order, without reading or disclosing another tenant's report before deciding permission. In practice, looking up minimal metadata using a restricted service identity may be necessary to evaluate permissions without returning sensitive content.

### 5.3. Pseudocode with a Clear Decision Flow

```ts
// Pseudocode: auth, policy, and repository functions require real implementation.
async function canReadReport(actor, reportMetadata, context) {
  if (!actor?.verified) return "DENY";
  if (context?.action !== "report.read") return "DENY";

  // Invariants that ordinary exceptions cannot override.
  const mandatory = await mandatoryPolicy.evaluate({
    actor,
    resource: reportMetadata,
    action: "report.read"
  });
  if (mandatory !== "ALLOW") return "DENY";

  const tenantAccess = await tenantAccessPolicy.evaluate({
    actor,
    resource: reportMetadata,
    action: "report.read"
  });
  if (tenantAccess === "ALLOW") return "ALLOW";

  // Use only explicit grants from server-side storage.
  // Never treat errors or unknown states as permitted.
  const grantAccess = await shareGrants.evaluate({
    actor,
    resource: reportMetadata,
    action: "report.read",
    at: context.now
  });
  return grantAccess === "ALLOW" ? "ALLOW" : "DENY";
}
```

The illustration assumes `mandatoryPolicy` holds required constraints, `tenantAccessPolicy` decides standard access, and `shareGrants` processes only server-stored grants with scope and expiration. In a real system, **technical failures** must be distinguished from **policy denials** for proper error responses and monitoring, though neither produces access permission.

The key is **an explainable, testable decision contract**, rather than an uncontrolled list of special branches.

## 6. How to Reduce Rules While Preserving Permitted Access

Rules cannot be safely merged by string comparison alone. You must compare **semantics**: which `(principal, action, resource, context)` tuples receive `ALLOW` or `DENY` before and after the change?

### Example of a Valid Merge

Two rules:

```text
allow viewer  report.read if same_verified_tenant
allow analyst report.read if same_verified_tenant
```

Can be expressed as:

```text
grant capability report.read to viewer, analyst
allow actor with report.read on report if same_verified_tenant
```

Reading reports still checks tenant matching and capability. If the `analyst` role later gains separate analytics permissions, only the relevant capability is added without modifying duplicated tenant conditions.

### Example of a Dangerous Merge

Two rules:

```text
allow support ticket.read if assigned_to_ticket
allow finance invoice.read if same_tenant_and_finance_role
```

Cannot be merged into:

```text
allow support,finance read any_resource if same_tenant
```

Because the new rule lets support staff read every invoice in the tenant, and finance staff read every ticket, even though neither was granted.

**A proper merge must preserve the allowed decision set**, unless policy owners approve an intentional permission change. When merging widens the `ALLOW` set, it is a security change requiring separate evaluation.

### A Practical Approach

1. **Normalize representation:** put each rule into subject/permission group, action, resource, conditions, validity, and outcome form.
2. **Find true overlap:** which logic is genuinely identical in meaning, scope, and trusted data sources?
3. **Define shared rules:** extract common conditions into explicit policies or capabilities.
4. **Handle exceptions separately:** do not force semantically distinct exceptions into a shared rule via a wildcard.
5. **Compare decisions:** run identical input scenarios against old and new policies, logging `ALLOW → DENY` and `DENY → ALLOW` differences.
6. **Approve differences:** accept only differences with clear business purpose, owners, and corresponding tests.

## 7. Define Unambiguous Precedence

When multiple rules apply, **how decisions are combined** must be defined. Some systems use *deny overrides*, *first match*, *explicit allow*, or custom combiners. No single default fits every platform; the design team must understand the exact engine in use.

Example policy using a model:

```text
No valid principal                      => DENY
Mandatory constraint violated           => DENY
No explicit permission evidence         => DENY
In-scope permission and not prohibited  => ALLOW
Policy error or missing required context => DENY / fail-secure error
```

This model reduces order dependency: mandatory constraints cannot be overridden by a broadly scoped `allow` rule.

**Distinguish mandatory deny rules from default deny rules.** If an engine applies "deny overrides" across **all** rules and a default `deny all` rule is written as an explicit deny, it can block every request. Better to define the combining algorithm and default state clearly upfront, then write tests for conflicts.

### Firewall and Network Policy Example

Suppose initial network rules are:

```text
allow frontend -> api:443
allow worker   -> api:443
allow api      -> db:5432
allow debug-host -> db:5432   # exception from an old investigation
deny all other traffic        # default
```

You can replace the first two rules with a trusted identity group `api_clients` when frontend and worker genuinely share the same API-calling purpose and permission; **never merge into "allow every workload in the subnet to call the database."**

The `debug-host -> db` exception must have an owner, evidence of need, and expiration; once no longer needed, delete both the rule and its corresponding access path. Different firewall engines have differing rule ordering, connection states, and defaults: always verify **effective decisions** in real infrastructure rather than reading text policies alone.

## 8. How May Exceptions Exist?

An exception may be a legitimate business need: authorized customer support, incident data recovery, or temporary operational access. Yet every exception must be treated as **elevated privilege with a lifecycle**.

### Minimum Contract for an Exception

| Field | Question to Answer | Example |
| --- | --- | --- |
| Subject | Which user or workload uses the exception? | `support_user_12` |
| Purpose | Which task/ticket requires access? | Ticket `INC-1042` |
| Action | Which extra permission is granted? | `report.read` |
| Resource | Which exact resource/tenant? | Report `R-8` of tenant B |
| Conditions | Approvals, data classification, MFA, or environment? | Approved by tenant B owner |
| Duration | When does it start and expire? | Two hours during support shift |
| Owner | Who approves and is responsible for revocation? | Authorized tenant administrator |
| Evidence | Who used it, when, and which Allow/Deny decision? | Audit event with resource ID |
| Hard guardrails | What can the exception never override? | No access to sharing-prohibited data |

**Exceptions that should not be permitted:** bypassing authentication, passing through on policy timeout, disabling mandatory auditing, granting system-wide permissions for a single ticket, or using an untraceable shared admin account.

### Exception Lifecycle

```mermaid
stateDiagram-v2
    [*] --> Requested: Special need arises
    Requested --> Rejected: Insufficient authority / violates policy
    Requested --> Approved: Scoped approval granted
    Approved --> Active: Effective start time
    Active --> Expired: Past expiration
    Active --> Revoked: Revoked / task completed
    Expired --> [*]
    Revoked --> [*]
    Rejected --> [*]
```

Merely "scheduling deletion" of an exception is not enough to guarantee expiration: **the authorization check path must verify expiration at time of use**. Likewise, decision caches and issued tokens need appropriate TTLs or revocation mechanisms. An `Approved` state also does not confer active permission before activation conditions are met.

### When Should an Exception Be Replaced by a Standard Feature?

If an exception recurs across many tenants and reflects a common legitimate need, design a **standard capability with clear conditions** instead of repeated manual approvals. Before replacing, determine whether every tenant should receive the feature, how far permissions extend, and which data classes remain prohibited.

Example: replace 40 rules saying "let support view all data of tenant X" with a **support access feature featuring request, approval, scope, and expiration**. This simplifies the mechanism without turning support staff into global data readers.

## 9. Reduce Duplicated Logic Without Creating a Single Point of Failure

Centralizing policy in a shared component often lowers duplication, yet you must distinguish:

- **Shared decision source:** the same logic and rules maintained in one controlled place.
- **Enforcement points:** every relevant access path must still enforce the decision, including APIs, workers, service-to-service calls, and exports.
- **Additional protection layers:** databases, IAM, networks, and data limits can still contain blast radius if application policy fails or is bypassed.

A centralized authorization system where a service still has a direct DB query path using admin credentials **does not guarantee dangerous exceptions have been eliminated**.

If the policy service becomes a critical dependency, engineer for availability, versioning, bounded-TTL caching, auditing, and incident handling. Never use `catch { return true; }` just to keep the system "running" when the policy evaluator fails.

### Trust Boundaries of Policy Inputs

Conditions like `tenantId`, `isAdmin`, `approvedBy`, and `internalService` are trustworthy only when obtained/verified from an appropriate source.

- Client headers or query strings are input data, never self-proving permissions.
- Token claims carry meaning only when the token is verified and matches audience/scope.
- Workers must verify job origin and approval state from trusted systems rather than trusting queue payloads alone.
- An `internal` group should not automatically be allowed to do everything; workload identities need task-scoped permissions.
- Policies may inspect resource metadata to decide, yet must avoid reading or leaking sensitive content before permission is confirmed.

Reducing rule count while keeping untrusted data sources lowers security, even if the policy diagram looks cleaner.

## 10. Measuring Policy Complexity

There is no "optimal" number for rule count. Combine indicators tied to comprehensibility and risk.

| Metric | What to Observe | Limitation |
| --- | --- | --- |
| Active rules per asset/tenant | Scope needing maintenance and review | Few rules can still grant overly broad access |
| Active and overdue exceptions | Reliance on special handling | One small exception can be lower risk than a broad general rule |
| Duplicate/overlapping rule rate | Opportunities to reduce logic branches | Textually similar rules may differ semantically |
| Rules lacking owner/rationale | Governance and revocability | Must verify necessity before deleting |
| Policy enforcement points outside standard flow | Potential bypasses and drift | Valid independent enforcement points are not bad duplication |
| Allow/Deny and failure test coverage | Verification depth of behavior | Tests may miss new data combinations |
| Decision explainability | Traceable back to rule, version, actor/context? | Logs must not leak secrets |
| Policy changes causing regressions | Model quality and review rigor | Distinguish business bugs from security flaws |
| Time from exception request to revocation | Special privilege lifecycle | Do not optimize speed by skipping approvals |

Instead of reporting only "cut from 120 down to 40 rules," state clearly: **the permission set stays within approved scope, unneeded exceptions were revoked, no known bypass paths remain, and tests verify key decisions**.

## 11. Safe Rule Refactoring Process

### Step 1 — Define Scope and Security Requirements

List assets, actors, actions, and invariants that must hold. Example: "No user in tenant A may modify tenant B data without valid authorization per policy."

Pick a concrete scope: report policies, inter-service firewall policies, or access permissions for a bucket. Avoid altering every rule category simultaneously without sufficient evidence.

### Step 2 — Collect **Currently Effective** Rules and Exceptions

Inventory from source code, policy engines, API gateways, databases, IAM, firewalls, and deployment configs. For each rule, record **owner, source, version, scope, expiration, purpose, and usage evidence**.

Do not merely grep repositories: runtime rules created via ops consoles, feature flags, migration scripts, or dynamic grants may not appear in code.

### Step 3 — Normalize the Decision Model

Represent rules in the same frame:

```text
principal / role / capability
+ action
+ resource / tenant
+ conditions / context
+ effect: ALLOW or DENY
+ precedence / mandatory constraints
+ owner / reason / version / expiry
```

This reveals duplicate rules, unreachable rules, conflicts, and non-expiring exceptions. Account for the **actual semantics of the policy engine**, because differing ordering and combining algorithms can alter permissions.

### Step 4 — Propose Canonical Rules and Exception Lifecycle

Extract genuinely shared conditions; remove rules proven unneeded; replace recurring exceptions with scoped capabilities where sensible. Retain mandatory guardrails and independent protection layers.

Document rationale for every change: which rule was replaced, why it is equivalent, which permissions were intentionally adjusted, and residual risk.

### Step 5 — Compare Before/After Decisions on Representative Data

Build diverse test scenarios: tenants, roles, resources, states, expirations, revoked permissions, unauthenticated requests, dependency errors, and internal paths. Run both old and new policies to compare decisions.

| Old → New Decision | Meaning | How to Handle |
| --- | --- | --- |
| `ALLOW → ALLOW` | Permission preserved | Verify context and data still match |
| `DENY → DENY` | Denial preserved | Verify missing permissions remain blocked |
| `ALLOW → DENY` | Narrowed permission or functional regression | Owner must verify intent and transition plan |
| `DENY → ALLOW` | New permission opened | Requires explicit security/authorization review, especially for sensitive data |
| `ERROR → ALLOW` | Fail-open risk | Unacceptable without appropriate dedicated protective policy |

Parallel evaluation can run in **shadow mode** on properly handled live traffic, yet the new policy in shadow **must never trigger side effects** or expose data. Manage result logs, strip sensitive information, and understand latency/performance impact. Shadow mode is supplemental evidence, not a substitute for testing rare or unseen scenarios.

### Step 6 — Automated Testing and Phased Rollout

Example test matrix for report read permissions:

| Case | Expected Decision |
| --- | --- |
| User with `report.read` in resource's tenant | `ALLOW` unless blocked by other constraints |
| User in same tenant without `report.read` | `DENY` |
| User with read permission on resource in another tenant | `DENY` unless valid grant exists |
| Valid grant matching report, actor, and expiration | `ALLOW` within grant scope and mandatory policy |
| Grant for another report, another action, or expired | `DENY` |
| Unauthenticated subject or wrong token audience | `DENY` |
| Mandatory policy prohibits sharing this data type | `DENY` even with a grant |
| Policy fails to load or required attributes missing | Do not grant permission; return error per design |
| Background job invokes report export path | Must verify identity/scope per separate contract |
| Cache holds stale decision after grant revocation | Must not extend permission past allowed window/policy |

Roll out in small scopes and monitor unexpected denials, policy errors, latency, and newly opened permissions. Have a **versioned policy rollback** plan, without automatically enabling an "allow all" mode during incidents.

### Step 7 — Remove Legacy Paths and Lock Down Evidence

Once callers move to the new mechanism, remove unused `if` branches, feature flags, and legacy rules; revoke expired grants/credentials/exceptions; update ADRs, documentation, and owners.

Keeping legacy paths around indefinitely "just in case" usually prevents real complexity reduction. Any contingency path must have an expiration and never bypass mandatory policy.

## 12. Relationship with Other Secure Design Principles

### Least Privilege

Simplification must **preserve or narrow** permissions by subject, action, resource, condition, and duration. Do not collapse distinct permissions into `admin` or wildcards for management convenience.

### Secure Defaults

Without a valid `ALLOW` rule, deny. An exception lacking an owner, approval, expiration, or context should never become perpetual access.

### Defense in Depth

Eliminate pointless duplication within a single conditional flow while **keeping layers capable of independently limiting impact**. For example, object-level authorization in the service and workload-scoped DB permissions serve two complementary goals.

### Fail Securely

If the policy engine times out, rules fail to load, or grant state cannot be verified, the system must not flip to allow. Depending on the asset and function, return an appropriate operational error while preserving security invariants.

### Minimize Attack Surface

Removing unused legacy paths, entry points, network exceptions, privileges, and components shrinks the attack surface. An expired rule whose debug port remains open illustrates checking **both the rule and execution reachability**.

### Trust Boundaries

Centralized decisions must still verify data sources at each boundary. If policy relies on a client-supplied `tenantId`, merging 20 rules into one does not make access decisions trustworthy.

## 13. Cases Where Rules Should Not Be Merged

Sometimes a high rule count is a **rational consequence of independent requirements**, such as:

- Data with differing classifications and access obligations.
- Tenants with custom sharing prohibitions that cannot be replaced by one open shared policy.
- Production administrative tasks needing separate approvals or restrictions.
- Service-to-service network policies restricting specific source–destination pairs rather than opening a broad subnet.
- Actions requiring stronger authentication or two independent approvers.
- Data flow steps protected at multiple layers due to the risk of one layer being bypassed.

In these situations, reduce complexity by **improving structure, naming, ownership, condition reuse, and test tooling**, rather than shrinking rule count by widening permissions.

Practical principle: **simplify the model and maintenance, while preserving necessary distinctions in security policy.**

## 14. Mistakes to Avoid

**"All deny rules complicate the policy; deleting some makes it easier to understand."** Some deny rules are mandatory invariants. Deleting them just to cut line count can expose data or break separation of duties.

**"Grouping many roles into one large role is economy of mechanism."** Overly broad roles give users permissions unrelated to their tasks. Capabilities can be standardized without collapsing everything into `admin`.

**"With a policy service, other services don't need to check permissions."** A centralized component defines decisions; each access path must still enforce them and verify callers. Data layers also maintain separate permission limits.

**"Rarely triggered rules can definitely be deleted."** A rule might guard backups, quarter-end operations, emergency scenarios, or rare attack patterns. Verify the rule's need and effect first.

**"Allow non-expiring exceptions to reduce paperwork."** Leftover exceptions become shadow privileges that are hard to revoke. Design structured request, time-bounded grant, and owner management processes.

**"Merging policies by text matching is enough."** Two rules with similar keywords may differ in tenant, expiration, identity, data source, or precedence. Compare **decision outcomes**, not syntax alone.

**"If policy fails, allow so the system stays up."** For actions requiring authorization checks, that is a fail-open path. Engineer availability and fail-secure error handling instead.

## 15. Practice Scenarios

### Scenario A — Per-Tenant Permissions

A system has 30 rules like "if user belongs to tenant X, read report X," one per tenant. A developer proposes replacing them with `allow any authenticated user to read any report`.

*Hint:* the new rule opens cross-tenant access. Use one generalized rule: `actor has report.read and is authorized for report.tenantId`; verify tenant via trusted identity and attributes.

### Scenario B — Debug Exception in Firewall

A rule `allow debug-host -> database:5432` was created six months ago with no ticket and no owner.

*Hint:* verify no active recovery/investigation need remains; if none, remove the rule, revoke dedicated credentials, and test connection paths. If emergency access is still needed, grant scoped access by request and expiration.

### Scenario C — Overlapping Rules

The engine has `deny all unauthenticated` and `allow if trusted_internal_header`, where external clients can send that header themselves.

*Hint:* verify identity source and trust boundary. Remove or fix trusting the header; do not merely reorder rules. Services must verify identity, policy, and sender per design.

### Scenario D — Two Layers Checking Tenant

The service checks tenant per principal, and the database has RLS matching the connection context. Developers want to delete RLS because "the application already has a rule."

*Hint:* two controls at two layers contain damage if an endpoint misses a tenant filter. Context propagation can be standardized to cut errors and maintenance, rather than removing the independent layer by default.

### Scenario E — Recurring Exceptions

Support staff need two-hour access to a customer's report to resolve a ticket; currently every request requires adding a hardcoded `if`.

*Hint:* design a support grant with principal, resource, action, tenant, owner, approval, and expiration. Do not open read access to all customer data for support teams.

### Scenario F — Unintended Decision Changes

A new policy cuts 80 rules down to 15. Shadow testing reports 20 `DENY → ALLOW` cases, which the deployer assumes are "normal side effects of merging."

*Hint:* every permission-widening change must be classified and explicitly approved per business requirements. Trace which conditions were lost and add negative tests before rollout.

## 16. Pre-Change Policy Review Checklist

1. Have assets, subjects, resources, actions, and **security invariants** that must hold been identified?
2. Have **currently effective** rules and exceptions been inventoried across code, policy engine, infrastructure, and runtime?
3. Does every rule have a clear owner, purpose, source, and scope?
4. Are there duplicate, overlapping, unreachable rules, or non-expiring exceptions to resolve?
5. Does the `ALLOW`/`DENY` combining mechanism have clear semantics, precedence, and default deny?
6. Are common conditions reused via structured capabilities/policies **without widening permissions**?
7. Are mandatory constraints such as tenant, data classification, authentication, and separation of duties preserved?
8. Do remaining necessary exceptions specify principal, action, resource, expiration, approval, auditing, and revocation?
9. Does policy use claims/headers/tenants from **trusted sources** at each boundary?
10. Do APIs, workers, internal services, data stores, and potential bypass paths use consistent decisions?
11. When policy errors, lacks a rule, lacks context, or a grant expires, are sensitive actions denied?
12. Have before/after decisions for `ALLOW → DENY` and `DENY → ALLOW` been compared with documented explanations?
13. Do negative tests and valid functional tests exist, covering cross-tenant, different permissions, cache, and dependency failures?
14. Does the rollout have versioning, auditing, safe rollback, and a plan to remove legacy paths after success?
15. Does reducing rule count genuinely **simplify understanding and verifying policy**, while preserving necessary defense in depth?

## Takeaways

- **Economy of mechanism** prioritizes simple, understandable, verifiable security mechanisms; **fewer rules do not mean looser permissions**.
- Merge conditions that are **semantically equivalent**; do not merge permissions across differing resources, tenants, or contexts merely because syntax looks similar.
- Define **default deny, clear precedence, and invariant guardrails** so no rule or exception overrides mandatory controls.
- Valid exceptions require **subject, purpose, scope, expiration, approval, audit, and revocation**; a fail-open path is not an exception.
- Verify improvements via **before/after decision comparison, denial-case testing, and monitoring**, while preserving valuable independent protection layers.

When reviewing a policy, ask: **"If I delete or merge this rule, who exactly gains access, loses access, or crosses a different trust boundary?"** If the model and test evidence cannot answer that yet, the rule set is not clear enough to simplify safely.
