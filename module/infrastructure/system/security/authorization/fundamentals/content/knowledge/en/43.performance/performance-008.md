# Policy indexing — indexing policies to accelerate authorization

## Learning objectives

After this lesson, you can:

- Explain what **policy indexing** is and why systems with many RBAC/ABAC rules, ACLs, tenants, or resources need indexing before evaluation.
- Distinguish **finding potentially applicable policies** (*candidate retrieval*) from **final authorization evaluation** (*policy evaluation*).
- Design indexes by action, resource type, tenant scope, and indexable attributes **without omitting deny rules** or general rules.
- Identify risks from missed policies, wildcard rules, ordering/combining algorithms, stale data, concurrent policy updates, and permission caching.
- Measure effectiveness via end-to-end latency, rules examined, index build cost, memory, and decision outcomes; write tests comparing indexed vs. non-indexed evaluation.

## 1. What is policy indexing?

In an authorization system, every request must answer the question:

> May this *subject* perform this *action* on this *resource* within the current *context*?

A simple model:

~~~text
authorize(subject, action, resource, context)
    -> ALLOW | DENY | NOT_APPLICABLE | INDETERMINATE
~~~

With only a handful of rules, the Policy Decision Point (PDP) can loop over every rule and evaluate its conditions. However, with thousands to millions of policies, rules, or authorization relationships, scanning the entire rule set for every request wastes CPU, memory, and latency.

**Policy indexing** is building data structures that quickly identify **which policies/rules need examination** based on request information, rather than scanning everything. For example, for action `invoice:approve`, the PDP can focus on rules relevant to `invoice:approve` and rules applying to all actions (wildcards).

Crucially:

**An index does not decide `ALLOW` or `DENY` on its own.** The index supplies a *candidate* set to the policy evaluator. The evaluator must still verify full RBAC, ABAC, object-level permissions, tenant, account status, MFA, business conditions, and decision combination.

### How does policy indexing differ from permission caching?

| Mechanism | What does it store? | Purpose | Risks to control |
| --- | --- | --- | --- |
| **Policy indexing** | Mapping from lookup keys -> potentially applicable rules/policies | Reduce number of rules to inspect | Missing rules that affect outcome |
| **Compiled policy** | Optimized representation / execution plan of policies | Cut interpretation overhead | Compiled result out of sync with version or semantics |
| **Decision cache** | Computed `ALLOW`/`DENY` results for requests/contexts | Avoid re-evaluation | Old permissions remaining valid after role/ACL/tenant changes |
| **Attribute/data index** | Database indexes for memberships, ACLs, relations, or resources | Speed up attribute loading for PDP | Lagging replica/cache data, wrong scope |

These three layers often coexist. A system may **index rules**, use **DB indexes** to look up roles/ACLs, and **cache** low-risk decisions. Optimizing one layer never removes the security responsibilities of the others.

## 2. Example: why index?

Suppose an application manages:

- 200 tenants, each with custom policies.
- Permission groups: `invoice:read`, `invoice:approve`, `report:export`, `member:assign_role`.
- Common rules: account lockouts, tenant isolation, forbidding self-approval of invoices, and requiring MFA.
- Specific rules: user groups, approval thresholds, resource status, per-object ACLs.

Request: `alice` wants to perform `invoice:approve` on invoice `inv-42` of `org-a`.

Without an index, the PDP might iterate over report export rules, document read rules, membership management rules, and unrelated tenants' policies. With an index by action, resource type, and scope, the PDP retrieves potentially relevant rules, **yet must still include common guard rules** such as locked accounts or self-approval bans.

~~~mermaid
flowchart TD
    A["Authenticated request"] --> B["Get tenant, action, resource type from trusted data"]
    B --> C["Lookup current policy revision index"]
    C --> D["Candidates: specific rules + wildcards + mandatory guards"]
    D --> E["Load current RBAC/ABAC/ACL attributes"]
    E --> F["Evaluate policies and combining algorithm"]
    F --> G{"Valid ALLOW result?"}
    G -->|Yes| H["PEP allows within checked scope"]
    G -->|No or error| I["PEP denies safely"]
~~~

Performance gains come from reducing **candidate count** and sometimes avoiding expensive attribute fetches. However, if the index returns the wrong candidate set, the system can return wrong authorization decisions—a far worse failure than slow processing.

## 3. Most important security principle: never miss a rule that can affect the decision

Let:

- `P` be the set of all valid policies/rules for a revision.
- `r` be an access request.
- `Candidates(r)` be the candidate set returned by the index.
- `Applicable(p, r)` mean policy `p` can affect the decision when evaluating request `r`.

To optimize while preserving semantics, ensure:

~~~text
For every p in P and every request r:
    If Applicable(p, r) then p must belong to Candidates(r).

In other words:
    ApplicableRules(r) ⊆ Candidates(r)
~~~

**False positives**—retrieving extra irrelevant rules—merely cost performance since the evaluator discards `NOT_APPLICABLE`. **False negatives**—missing an applicable rule—can flip `DENY` to `ALLOW` or vice versa.

### Example of missing a deny rule

~~~text
R1: PERMIT if role = invoice-approver
R2: DENY if invoice.createdBy = subject.id
R3: DENY if subject does not belong to invoice's tenant

Index stores only rules with effect = PERMIT:
  invoice:approve -> [R1]

Alice has role invoice-approver, yet created the invoice herself:
  R1 -> PERMIT
  R2 -> DENY (not retrieved)
  => Wrong optimized outcome: ALLOW
~~~

If the policy uses **deny-overrides**, relevant `DENY` rules must enter evaluation. Never index only "granting rules" while omitting restricting rules.

Similarly, selecting only rules with an exact action match will drop rules like "deny all actions when account is locked." Such rules have general targets and must appear via wildcard/common guard branches or an independently proven equivalent protection mechanism.

### Rule for `INDETERMINATE`

A rule can fail due to unfetchable attributes, policy errors, or indeterminate evaluation semantics. In languages like XACML, error states can influence combining algorithms. Therefore, **never assume potentially failing rules are not applicable** to shrink the candidate set.

Server-side PEPs may permit only when a valid policy `ALLOW` exists and all mandatory obligations have been enforced; `NOT_APPLICABLE` and `INDETERMINATE` must never default to `ALLOW`.

## 4. Dimensions commonly used for indexing

| Dimension | Example values | Benefit | Watch out for |
| --- | --- | --- | --- |
| **Action** | `report:read`, `report:export`, `member:assign_role` | Excludes rules for other actions | Retain action-wildcard or general-target rules |
| **Resource type** | `invoice`, `report`, `document` | Narrows policies by object kind | Resource type must be verified server-side |
| **Tenant scope** | `org-a`, `org-b`, `global` | Narrows rules by org scope | Never omit global rules; never trust self-asserted tenant |
| **Subject/group/role** | `viewer`, `editor`, group ID | Finds RBAC grants | Role inheritance, multi-tenant, revoked roles |
| **Resource ID / relation** | `doc-42`, owner, ACL principal | Speeds up object-level permissions | Resources/ACLs change often; high cardinality |
| **Static policy target** | Fixed action type or namespace | Easy to prove candidate completeness | Dynamic targets still need real evaluator checks |
| **Policy version** | `revision-23` or `generation-104` | Prevents mixing rules from two releases | Index must publish atomically with revision |

**Prioritize indexing conditions provable from stable data.** For instance:

- Policy `report-export-only` with static target action = `report:export` and resource type = `report`: goes in the corresponding bucket.
- Policy `account-disabled` applying to all actions/resources: must live in the wildcard bucket or mandatory guard.
- ABAC rule "allow only when report sensitivity fits, MFA was just completed, and quota is unexceeded" usually still needs **dynamic evaluation** and cannot be safely pruned using a pre-cached attribute.

A good index does not necessarily have as many dimensions as possible. Over-dimensioned indexes inflate memory, update costs, and risk using inaccurate values.

## 5. From full scan to two-tier indexing

A simple design splits into:

1. **Static candidate selector**: based on verified action, resource type, and policy scope.
2. **Full evaluator**: based on subject, tenant, resource, context, roles, ACLs, status, MFA, and combining algorithm.

~~~text
Policy bundle revision 23
  exact("report:read",   "report") -> [P3, P7]
  exact("report:export", "report") -> [P5, P9]
  exact("member:assign_role", "membership") -> [P12]
  wildcard("report", *)             -> [P2]
  wildcard(*, *)                    -> [P0, P1]

Request: report:export / report
  candidates = [P5, P9, P2, P0, P1]
  evaluator  = runs real targets/conditions and combines decisions
~~~

This is a conceptual diagram: not every system uses exactly four buckets. The key point is that broad-scope rules are returned alongside specific rules.

### Avoid inferring tenant or resource type from unverified requests

If a client sends `tenantId=org-a` while the resource ID actually belongs to `org-b`, indexing by the client's tenant could drop `org-b`'s guards or pick the wrong policy. Always:

- Authenticate the principal from a verified cookie/token.
- Fetch the actual resource with scoped queries and verify its tenant/type attributes.
- Determine applicable policy scope from registries and server data; never let clients choose policy revisions or roles.
- Keep tenant isolation checks as an invariant across PEP, service, and data queries.

"No policy found in index" must never be interpreted as default allow.

## 6. TypeScript example: indexing by action and resource type

The following is a **pedagogical** example illustrating how to keep the candidate set a **superset** of applicable rules. It is not a full PDP or an XACML/OPA implementation.

~~~ts
type Action = "report:read" | "report:export" | "member:assign_role";
type ResourceType = "report" | "membership";

type PolicyRule = {
  id: string;
  action?: Action;              // undefined = applies to all actions
  resourceType?: ResourceType;  // undefined = applies to all types
  // Dynamic target/condition and effect are executed later by evaluator.
  effect: "PERMIT" | "DENY";
  evaluate: (facts: TrustedFacts) =>
    "PERMIT" | "DENY" | "NOT_APPLICABLE" | "INDETERMINATE";
};

type TrustedFacts = {
  actorId: string;              // server-authenticated
  action: Action;
  resourceId: string;
  resourceType: ResourceType;  // verified from resource
  tenantId: string;             // actual tenant of resource
  // In practice also roles, ACLs, membership, MFA, status...
};

type PolicyIndex = {
  revision: string;
  byKey: ReadonlyMap<string, readonly PolicyRule[]>;
};

function key(action: string, resourceType: string): string {
  return JSON.stringify([action, resourceType]);
}

// Built from a verified immutable policy bundle.
function buildIndex(
  revision: string,
  rules: readonly PolicyRule[]
): PolicyIndex {
  const buckets = new Map<string, PolicyRule[]>();

  for (const rule of rules) {
    const bucketKey = key(rule.action ?? "*", rule.resourceType ?? "*");
    const bucket = buckets.get(bucketKey) ?? [];
    bucket.push(rule);
    buckets.set(bucketKey, bucket);
  }

  return { revision, byKey: buckets };
}

function candidates(index: PolicyIndex, facts: TrustedFacts): PolicyRule[] {
  const selectors = [
    key(facts.action, facts.resourceType),
    key(facts.action, "*"),
    key("*", facts.resourceType),
    key("*", "*")
  ];

  // Map prevents duplicate rules when multiple selectors reach the same rule.
  const found = new Map<string, PolicyRule>();
  for (const selector of selectors) {
    for (const rule of index.byKey.get(selector) ?? []) {
      found.set(rule.id, rule);
    }
  }
  return [...found.values()];
}

type Decision =
  | "PERMIT" | "DENY" | "NOT_APPLICABLE" | "INDETERMINATE";

// Conservative simplified "deny-overrides", not the full
// XACML standard Indeterminate handling table.
function combineForDemo(decisions: Decision[]): Decision {
  if (decisions.includes("DENY")) return "DENY";
  if (decisions.includes("INDETERMINATE")) return "INDETERMINATE";
  if (decisions.includes("PERMIT")) return "PERMIT";
  return "NOT_APPLICABLE";
}

function authorizeWithIndex(
  index: PolicyIndex,
  facts: TrustedFacts
): Decision {
  const rules = candidates(index, facts);
  // Never skip DENY rules and never assume "no rules" = ALLOW.
  const results = rules.map(rule => {
    try {
      return rule.evaluate(facts);
    } catch {
      return "INDETERMINATE" as Decision;
    }
  });
  return combineForDemo(results);
}
~~~

### Why does this example preserve wildcard rules?

Each rule is placed in a bucket defined by its **static target**: specific action or `*`, specific resource type or `*`. For a `report:export` request on a `report` resource, `candidates` fetches all four combinations:

~~~text
("report:export", "report")
("report:export", "*")
("*", "report")
("*", "*")
~~~

Thus, a rule "locked accounts are denied all operations" remains in bucket `("*", "*")`. A rule "deny export without MFA" sits in the action-specific bucket, while `role=exporter` is evaluated only after candidate retrieval.

**Prerequisite:** all targets must be accurately represented by static action/resource types or wildcards. If the policy engine supports complex targets (multiple actions, negation expressions, resource-type hierarchies, inherited rules, order-based precedence), do not use this pattern unchanged without extending the index builder to preserve semantics.

**For `first-applicable`**, never arbitrarily reorder rules by bucketing into a `Map`. The system must preserve original policy order and apply the exact same combining algorithm as without an index. `deny-overrides` must also handle `INDETERMINATE` per the real policy language.

### What has this index not yet addressed?

The pattern above does not implement:

- Role hierarchies, user–tenant grants, object permissions, and delegation.
- Nested policy sets, obligations/advice, rule priorities, and full error semantics.
- ACL versioning, policy invalidation, distributed data, or revoked permissions.
- Scoped DB queries, current attribute lookups, and TOCTOU.

Those belong to the policy engine, data access layer, and PEP. The code aims to show **how to index safely by static targets**; do not rely on it alone for production authorization.

## 7. Indexing by tenant, user, and resource

### 7.1. Policy indexing by tenant

In a multi-tenant system, rule sets can be separated into:

~~~text
globalPolicyIndex:
  mandatory guards and shared policies

tenantPolicyIndex[org-a]:
  rules belonging to org-a

tenantPolicyIndex[org-b]:
  rules belonging to org-b

CandidateRules(request):
  globalPolicyIndex + tenantPolicyIndex[verifiedResourceTenant]
~~~

Prove that cross-tenant policies or cross-tenant sharing relationships remain evaluated. Never drop global rules for speed. A `tenant-admin` in `org-a` does not automatically gain access in `org-b` even if role names match.

If tenants have policy overrides, clearly define and test precedence, inheritance, and combining algorithms across global, tenant, and resource layers. Indexing changes only **how rules are found**, never silently altering precedence.

### 7.2. Membership and role assignment indexes

Another problem is quickly loading effective roles:

~~~text
subject_id + tenant_id -> active role assignments
role_id                -> permissions and inherited roles
action                 -> relevant permissions/roles list
~~~

Proper database indexes can cut JOIN time, yet you must always:

- Verify current account and membership status.
- Support role revocation and invalidation of stale permission copies.
- Compute the transitive closure of role hierarchies accurately when parent/child roles change.
- Never merge roles from tenant A into tenant B context.
- Protect dynamic conditions such as quotas, MFA, and resource state.

Precomputed structures like `effective_permissions(user, tenant)` should only be used with clear update strategies and revocation lag bounds. For sensitive actions, check permission versions/trusted sources rather than relying solely on a stale permission snapshot.

### 7.3. Indexing ACLs and object-level relationships

If the product supports document sharing, finding which users can view which resources may require relationship tables or *relationship-based authorization*:

~~~text
ACL(resource_id, principal_id, relation, tenant_id)

Example data indexes:
  (resource_id, principal_id, relation)
  (principal_id, relation, tenant_id)
~~~

Real index choices depend on the data model, queries, and DBMS. Avoid creating every index combination: each index adds memory, write, and update cost. With nested group permissions or multi-hop delegations, compute **transitive relations** and other conditions accurately; looking up a single direct ACL row may be insufficient.

## 8. Lifecycle of a policy index

### 8.1. Building from an immutable revision

Policies are typically deployed by version. To prevent requests from seeing half old and half new rules:

1. Receive an **immutable policy bundle** with revision ID and hash/signature if architecture requires.
2. Parse, validate, compile, and **build the new index** off the request hot path.
3. Run smoke tests and critical regression cases against the new index.
4. Publish **one new snapshot** containing policy bundle, index, combining algorithm, and version metadata.
5. Swap the active pointer atomically per scope; requests consistently use a single snapshot.
6. Retire indexes and decision caches of the old revision per deployment and safety policy.

~~~mermaid
sequenceDiagram
    participant O as Policy Control
    participant B as Bundle/Registry
    participant I as Index Builder
    participant P as PDP/PEP
    O->>B: Select new revision
    B-->>I: Immutable bundle
    I->>I: Validate + build + test
    I-->>O: Valid snapshot (revision, index)
    O->>P: Publish new generation
    P->>P: Atomic swap snapshot
    P-->>O: Confirm active revision
    P->>P: Drop decision cache of old revision
~~~

**Never mutate an index structure while concurrent requests read it** unless synchronization guarantees consistency. Immutable snapshots reduce partial-state reads and enable controlled rollbacks.

### 8.2. Updating roles/ACLs is not updating the policy index

A **policy definition** index may stay valid when a user's role assignment or ACL changes, yet **effective permission data** and decision caches must update. Conversely, changing a rule's target, effect, or combining algorithm usually requires rebuilding the index.

Example:

| Change | Policy index | Permission data / decision cache |
| --- | --- | --- |
| Revoke user's `editor` role | May keep existing bundle index | Must re-evaluate roles, invalidate old decisions |
| Add new `invoice:approve` policy | Must rebuild/switch corresponding index | Invalidate affected decisions |
| Change combining algorithm | Must update snapshot and combination logic | Never reuse old results violating semantics |
| Remove tenant membership | Policy index usually unchanged | Tenant permissions must be revoked |
| Change document owner/ACL | No need to rebuild policy bundle | Must update ACL/relations and related caches |
| Change resource status to `locked` | May keep static rule targets | Must re-evaluate dynamic state |

### 8.3. Rollback and propagation lag

Policy rollback means **re-publishing a verified snapshot**, not merely editing a version name in a registry. If some instances still run the faulty revision, having a new index in the control plane **does not yet guarantee** safe access control.

For high-risk actions, you may need to temporarily block requests on unsynchronized instances, verify active generation against a sufficiently consistent source, or drain instances from serving traffic. Event invalidation speeds things up yet should not be the sole defense when near-instant revocation is required.

### 8.4. Fail closed when the index is unavailable

If an index is corrupted, a snapshot fails signature verification, a policy bundle is incompatible, or the current revision cannot be confirmed:

- Never return `PERMIT` from an empty or incomplete candidate set.
- If feasible, use a **verified, consistent full-policy snapshot scan fallback** to preserve decisions (trading higher latency).
- If fallback cannot guarantee exact semantics, **deny sensitive actions** and report a system error.
- Emit metrics, audits, and alerts for investigation; avoid logging tokens, cookies, or sensitive data.

**Failing open for performance** can turn an optimization component failure into an authorization bypass.

## 9. Indexing and combining algorithms

The interaction between indexing and decision combination is a frequent source of security bugs.

| Combining algorithm | Indexing consideration |
| --- | --- |
| **Deny-overrides** | Must never drop rules that can `DENY`, including global and wildcard rules |
| **Permit-overrides** | Must never drop rules that can `PERMIT`; mandatory constraints belong in unbypassable layers |
| **First-applicable** | Must preserve policy/rule **ordering**, never reordering via buckets or hash maps |
| **Only-one-applicable** | Must detect overlapping policy targets, never picking one candidate and dropping others |
| **XACML variants** | Must preserve `Indeterminate` handling, policy targets, obligations, and engine-version semantics |

For example, if the index returns [R3, R1, R2] while the original policy orders [R1, R2, R3] under `first-applicable`, outcomes can flip. The combiner must restore original order or the index structure must preserve policy AST order.

For `deny-overrides`, never optimize by "running role grants first and stopping on `PERMIT`"—because a `DENY` rule may sit in another bucket.

## 10. Measuring performance properly

### 10.1. Latency decomposition

An authorization request can spend time across multiple steps:

~~~text
T_total = T_identity
        + T_resource_lookup
        + T_attribute_fetch
        + T_index_lookup
        + T_policy_evaluation
        + T_network / orchestration
~~~

This is an **observational decomposition model**, not an exact timing formula when steps run in parallel. Indexing may cut `T_policy_evaluation` while raising `T_index_lookup`, memory, and update cost. If the biggest bottleneck is fetching ACLs from the DB or calling remote services, optimizing rule lookup may barely alter end-to-end latency.

### 10.2. Metrics to monitor

| Metric | Why important |
| --- | --- |
| **End-to-end authorization latency p50/p95/p99** | Reflects typical users and abnormally slow requests |
| **Candidate count / evaluated rule count** | Measures search-space reduction |
| **Lookup latency and evaluation latency** | Separates index cost from rule execution cost |
| **Index size / memory footprint** | Measures RAM usage, GC, and scalability |
| **Index build/rebuild time** | Evaluates impact on deploys and rollbacks |
| **Policy update propagation lag** | Measures time for PDP/PEPs to converge on a revision |
| **Decision mismatch rate** | Security metric: indexed results differing from reference evaluator |
| **Denied/indeterminate rate** | Detects policy bugs or missing attributes |
| **Latency by tenant/action/resource type** | Identifies huge tenants, skewed keys, or expensive queries |

**Never conclude an index is safe based on throughput alone.** A fast index that omits `DENY` rules can make benchmarks look great while opening a critical vulnerability.

### 10.3. Complexity and limits

Scanning N rules typically costs `O(N)` candidate selection per request. With hash tables on static keys, bucket lookup averages near `O(1)` plus the cost of reading and evaluating K candidates, roughly `O(K)`. However:

- Wildcard/global rules can make K approach N.
- Complex ABAC conditions and attribute queries may still dominate cost.
- Multi-dimensional indexes add build, update, and memory overhead.
- Distributed data access and network latency are not fully captured by `O(...)`.

This is qualitative analysis for design selection, not a latency promise. Benchmark on real workloads and distributions.

### 10.4. Minimum benchmark scenarios

1. **Cold start:** from process startup until the index is built and ready.
2. **Warm steady state:** repeated requests following realistic action/resource distributions.
3. **Worst-case wildcard:** requests hitting many global or wildcard rules.
4. **Heavy tenant skew:** one tenant with far more policies than others.
5. **Update burst:** continuous policy, role, and ACL updates measuring rebuild/invalidation.
6. **Concurrent requests:** high traffic during new revision publication.
7. **Dependency failure:** policy/attribute DB, registry, or cache fails.
8. **Negative-heavy workload:** many `DENY` requests to verify optimization does not favor `PERMIT`.

In every scenario, measure **both speed and decision equivalence** between indexed and non-indexed versions.

## 11. Testing policy index correctness

### 11.1. Differential testing with a reference evaluator

The single most important strategy: run the same request set through both a **full-scan evaluator** and the **indexed evaluator**:

~~~text
DecisionWithoutIndex(request, policyRevision)
    == DecisionWithIndex(request, samePolicyRevision)
~~~

Compare not only the decision string if the engine also returns **obligations, advice, attributes, or reasons affecting enforcement**. Hold policy version, permission data, timestamps, and context identical for both runs; if data mutates in between, the comparison is meaningless.

### 11.2. Test matrix

| Case | What to prove |
| --- | --- |
| `PERMIT` rule with specific action/type | Index retrieves all valid granting rules |
| `DENY` rule with specific action/type | Index never drops denial constraints |
| Wildcard `DENY` rule | Global rules still block when required |
| No matching rules | Returns `NOT_APPLICABLE` and PEP denies |
| Attribute fetch failure | Never turns `INDETERMINATE` into `PERMIT` |
| `first-applicable` with overlapping rules | Preserves exact order and outcome |
| `only-one-applicable` with two matching policies | Never drops a policy and masks overlaps |
| Role granted in `org-a`, accessing `org-b` | Tenant isolation unchanged |
| Role, ACL, or membership revoked | Never reuses `ALLOW` from stale data |
| New policy revision / rollback | Never mixes rules across two revisions |
| Batch APIs, export jobs, WebSockets | Enforcement points still check permissions on time |
| Index unavailable or hash mismatch | Safe fallback or denial, never auto-permits |

### 11.3. Simple property-based test example

The TypeScript template below illustrates the idea; `generateTrustedFacts` and `makePolicyBundle` are hypothetical test helpers, and the full evaluator must be implemented independently of indexing logic.

~~~ts
import { describe, it, expect } from "vitest";

describe("policy index preserves decisions", () => {
  it("matches a full-scan evaluator for representative requests", () => {
    const bundle = makePolicyBundle(); // Immutable test revision
    const index = buildIndex(bundle.revision, bundle.rules);

    for (const facts of generateTrustedFacts(500)) {
      // Full scan is an oracle only when preserving policy semantics,
      // including targets, order, errors, and combining algorithm.
      const full = evaluateAllRules(bundle.rules, facts);
      const indexed = authorizeWithIndex(index, facts);

      expect(indexed).toEqual(full);
    }
  });

  it("does not skip a wildcard tenant-deny rule", () => {
    const bundle = makePolicyBundleWithGlobalTenantDeny();
    const index = buildIndex(bundle.revision, bundle.rules);
    const facts = makeCrossTenantReportExportRequest();

    expect(authorizeWithIndex(index, facts)).toBe("DENY");
  });

  it("fails safely when no rule grants an action", () => {
    const index = buildIndex("test-revision", []);
    const facts = makeReportReadRequest();

    // PDP returns NOT_APPLICABLE, and PEP must deny.
    expect(authorizeWithIndex(index, facts)).toBe("NOT_APPLICABLE");
    expect(pepMayProceed(authorizeWithIndex(index, facts))).toBe(false);
  });
});
~~~

The test above compares only the pedagogical `combineForDemo` algorithm. With real policy engines, tests must use an **independent reference evaluator**, preserve full policy hierarchies, and compare obligations as well. Generate edge-case inputs: missing attributes, wildcards, multiple roles, nested tenants, object ACLs, priority rules, concurrent permission updates, and stale caches.

### 11.4. Metamorphic tests

Easy-to-check properties:

- Adding an unrelated rule must not change the decision for the current request.
- Changing only the **candidate selection method** while holding policy revision and facts constant must preserve the outcome.
- Moving a resource to an unauthorized tenant must never flip `DENY` to `PERMIT` due to mis-scoped indexing.
- Modifying a wildcard `DENY` rule must impact all relevant actions as determined by the reference evaluator.
- Rolling back to a safe revision must eliminate any use of results computed under the faulty revision.

## 12. Common mistakes and fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Indexing only `PERMIT` rules | Drops deny-overrides, causing privilege escalation | Include all relevant rules, both `PERMIT` and `DENY` |
| Missing wildcard/global buckets | Drops account lock, tenant, and MFA guards | Add candidates for general targets |
| Using client-asserted tenant to pick policy | Wrong scope, potential cross-tenant bypass | Resolve actual tenant and membership server-side |
| Concluding `ALLOW` directly from index lookup | Confuses retrieval with authorization | Always run evaluator on current facts |
| Reordering rules under `first-applicable` | Changes permissions by lookup order | Preserve policy ordering |
| Caching index without revision | Mixes rules across versions | Immutable snapshots and atomic swaps |
| Forgetting invalidation on role/ACL changes | Stale permissions stay active | Version permission data and decision caches |
| Using lagging replica for sensitive revocations | Decisions based on stale data | Read sufficiently consistent source or block safely |
| Index failure returns `ALLOW` | Optimization becomes security bypass | Verified full-scan fallback or fail closed |
| Benchmarking lookup latency alone | Hides DB cost, index builds, memory, and decision bugs | Measure end-to-end, correctness, and operational cost |

## 13. Case study exercise

A platform has:

- 500 tenants with tens of thousands of policy rules, including a global `DENY` rule when an account is locked.
- A `PERMIT` rule for `report:export` when holding role `exporter`.
- A `DENY` rule for `report:export` if the user does not belong to the report's actual tenant.
- A `DENY` rule for export if recent MFA is missing or the report belongs to a restricted data category.
- Some roles and ACLs just changed while JWT sessions have not yet expired.

The engineering team builds an index keyed only by `action + role` and storing only `PERMIT` rules. Benchmarks show evaluated rules drop sharply, yet a user just removed from a tenant can still export using their old token.

Answer:

1. Which **candidate superset** condition does this index violate?
2. Which `DENY`/wildcard/tenant/ABAC rules were omitted?
3. Redesign the candidate selector by action, resource type, policy scope, and global rules. Which factors must be left to dynamic evaluator checks?
4. How must role, ACL, or membership changes be handled when the policy definition stays unchanged?
5. Propose a safe way to deploy a new revision across multiple PDP/PEPs and a rollback plan.
6. List at least six test cases proving zero bypasses before/after enabling the index.
7. Which metrics would you measure to prove the optimization is worthwhile without trading away accuracy?

**Reference check:** indexing only grants dropped restricting rules; keep both specific rules and global/wildcard guards, checking real tenant, MFA, and report status using trusted data. Role/ACL and membership changes require fresh data and separate invalidation rather than just rebuilding the bundle index. Run differential tests against a full-scan evaluator, test `DENY`s and failures, and measure p95/p99, candidate counts, memory, build/update cost, and propagation lag.

## 14. Key takeaways

**Policy indexing is an optimization for finding policies, not a new granting mechanism.** The candidate set must contain **every rule capable of affecting the decision**, including deny rules, wildcards, tenant-level policies, and mandatory guards.

To accelerate safely, separate **candidate retrieval** from **policy evaluation**, use trusted attribute sources, preserve combining algorithms and obligations, version snapshots, handle permission changes on time, measure end-to-end performance, and test that indexed results always match the reference evaluator. A single erroneous `ALLOW` from a skipped rule can never be justified by lower latency.
