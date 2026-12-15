# Policy deployment: Deploying authorization policies

## Lesson objectives

After this lesson, learners can:

1. Explain policy deployment and the roles of the Policy Administration Point (PAP), Policy Decision Point (PDP), Policy Enforcement Point (PEP), and attribute/entitlement sources.
2. Build a workflow moving a policy from proposal, review, and testing to deployment, monitoring, and incident response.
3. Control revisions, artifact versions, multi-instance rollouts, caches, and permission changes over time.
4. Test RBAC, ABAC, per-object permissions, tenant boundaries, and server-side enforcement after every policy change.
5. Prove that a new policy is applied on the right version, at the right time, with audit evidence.

## 1. What is policy deployment?

In the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module, **authorization** determines whether a `subject` may perform an `action` on a `resource` in a specific `context`. **Authentication** only establishes identity; a successfully logged-in user may still lack permission to read an invoice belonging to another tenant.

**Policy deployment** is the process of turning a verified, approved set of authorization rules into the active version used by the system to evaluate decisions and enforce access. The goal of deployment is not merely saving a new policy file in Git: every enforcement point must produce decisions consistent with the effective policy.

Example: policy v12 allows the `billing.exporter` role to export invoices within its assigned tenant; policy v13 adds a condition permitting export only for approved invoices. If an API still returns `ALLOW` from a v12 cache after v13 takes effect, the deployment fails security requirements even if the pipeline reports success.

| Component | Role | Must verify during deployment |
|---|---|---|
| PAP | Manage, review, approve, and release policies | Only approved changes become releases |
| PDP | Evaluate inputs and return ALLOW/DENY decisions | Loads exact version, schema, and attributes |
| PEP | Block or allow at APIs, services, workers, gateways | Actually enforces decisions with no secondary-path bypasses |
| PIP / data sources | Provide roles, ACLs, tenants, resource states, ABAC attributes | Authoritative and sufficiently fresh data |
| Artifact / bundle | Verified package of rules, metadata, and dependencies | Immutable content with revision and verification marks |
| Cache | Reduce latency when looking up permissions/policies/decisions | Never resurrects stale decisions after permission-restricting changes |

These are logical roles: they may run inside one application or across multiple services. Splitting them does not automatically guarantee security; the core requirement is **server-side verification and enforcement of permissions**.

## 2. Path from policy to actual decision

```mermaid
flowchart LR
    A["Policy change"] --> B["Review / approval"]
    B --> C["CI: lint + tests"]
    C --> D["Immutable artifact"]
    D --> E["Trusted release store"]
    E --> F["PDP A / sidecar"]
    E --> G["PDP B / worker"]
    H["Authenticated client"] --> I["API / PEP"]
    I --> F
    F --> I
    G --> J["Worker / PEP"]
    K["Role, ACL, tenant, attributes"] --> F
    K --> G
    I --> L["Execute or deny + audit"]
    J --> L
```

Two common topologies:

- **Centralized PDP:** all services call a central decision service. Easier to control versions, yet requires handling latency, network failures, overload, and caching.
- **Embedded/sidecar PDP:** policies are distributed to each instance. Reduces network dependency, yet can exhibit **version skew**: for the same request, instance A runs v13 while B runs v12.

In both models, **the PEP is where actions are protected**. Hiding UI buttons or checking only at the gateway is insufficient, because internal APIs, background jobs, message consumers, and batch exports can bypass those checks. In multi-tenant systems, `resource.tenant_id` must come from the server-retrieved resource, never trusting a client-declared tenant field.

Published policies and live entitlement data must be kept distinct:

| Change | What updates? | Where stale info lingers |
|---|---|---|
| RBAC rule edited | Policy revision | PDP bundles, decision caches |
| User role revoked | Membership/grant | Role caches, tokens carrying stale claims |
| Object-level ACL revoked | Resource ACL | Resource permission caches |
| Resource moved to another tenant | Resource state | Resource caches, tenant-keyed decisions |
| ABAC condition expired | Time/context | Cached ALLOW outliving expiration |
| Session locked | Session/token | Active session caches, self-verifying JWTs |

A successful policy deployment does not automatically revoke tokens or purge all caches. Enforcement mechanisms must span all relevant sources.

## 3. Policy release workflow

```mermaid
flowchart TD
    A["Change request + impact analysis"] --> B["Business and security review"]
    B --> C["Build versioned artifact"]
    C --> D["Unit, integration, security tests"]
    D --> E{"Criteria met?"}
    E -->|No| A
    E -->|Yes| F["Staging + API / worker tests"]
    F --> G["Controlled canary or shadow"]
    G --> H{"Measure ALLOW/DENY shifts and risk"}
    H -->|Fail| R["Halt, isolate, or fix release"]
    H -->|Pass| I["Expand rollout"]
    I --> J["Verify revision across replicas"]
    J --> K["Check caches, logs, close release"]
```

### Step 1 — Before/after impact specification

Each change needs a policy ID, service/endpoint scope, affected subjects/roles, actions, resources and tenants, context conditions, effective time, owner, and business rationale. Explaining via **before/after scenario pairs** is easier to review than vague descriptions:

- Before v13: `exporter + invoice.export + same tenant => ALLOW`.
- After v13: add `invoice.approved == true`; unapproved invoices must `DENY`.
- Other tenants must still `DENY` in both versions.

Classify changes: **permission expansion**, **permission reduction**, **context-based behavior change**, or **refactor not intended to alter outcomes**. Admin rights, role grants, bulk exports, or cross-tenant access demand higher verification rigor.

### Step 2 — Review and approval

Perform code reviews and permission-semantics reviews, prioritizing resource owners and reviewers independent from the proposer for sensitive changes. Check least privilege, default deny, object/tenant scoping, exception expirations, and separation of duties.

Specifically check **rule-combining behavior**: whether a DENY condition overrides ALLOW, application order, behavior on missing attributes, and defaults. Never assume a refactor preserves semantics without comparing decision outputs.

### Step 3 — Build immutable artifact

Illustrative manifest for a policy-as-code pipeline:

```yaml
policy_id: billing.invoice-access
revision: "v13"
artifact_digest: "sha256:VERIFIED_VALUE"
engine: "rego-v1"
scope:
  services: [billing-api, billing-worker]
  tenants: ["*"]
change_request: "AUTH-208"
```

This is a sample schema, not tied to a default engine. Every revision must point to the exact tested content; record commits, approvers, digests, build metadata, and runtime dependencies. Use authenticated registries and transport channels; never rely on mutable tags like `latest` as sole evidence. Depending on risk, require artifact signatures, provenance verification, and protections against direct edits in production.

### Step 4 — Testing in CI and staging

1. **Syntax/schema:** parses cleanly; input contract and runtime policy engine are compatible.
2. **Decision tests:** intentional ALLOW and DENY; missing roles, missing tenants, owner changes, expired ABAC conditions.
3. **Differential tests:** run the same inputs on old and new policies; every divergent result must be justified and approved.
4. **Integration tests:** verify the PDP receives right attributes and the PEP blocks APIs/workers on real resources.
5. **Security tests:** IDOR/BOLA, cross-tenant access, self-granting roles, non-owned resources, stale tokens/ACLs.
6. **Resilience tests:** registry/PDP failures, lost invalidation events, instance restarts, rollbacks, stale caches, version skew.

Never judge success solely from passing policy unit tests: bugs where a PEP skips calling the PDP or ignores its output still cause unauthorized access.

### Step 5 — Staged activation and monitoring

Deploy the policy to staging with full API test suites. Production options include:

| Strategy | Execution | Security notes |
|---|---|---|
| Canary | Subset of instances or tenants runs new revision | Routing must be deterministic; inspect decision diffs per cohort |
| Shadow/dry run | Computes decisions with new policy while enforcing active policy | Shadow **does not block** ALLOW bugs in the active policy |
| Blue/green | Two ready groups; switch traffic after verification | Ensure session, attribute, and cache consistency |
| All-at-once | Activate everywhere at once | Use only when risks, dependencies, and recovery paths are thoroughly verified |

During canarying, define selection keys (tenant, user, request, instance) and prevent one tenant from unpredictably flip-flopping between revisions. Shadow runs must use equally trusted inputs, produce no side effects, and avoid excessive sensitive data collection.

Expand rollout only when decision shift counts, per-action/tenant diffs, error rates, and evaluation latency align with expectations. **A rise in `DENY` rates does not automatically prove a bug:** policies fixing overly permissive flaws should increase accurate denials.

### Step 6 — Confirming final state

Every PDP/PEP should report its active revision/digest, activation timestamp, and bundle load status. Safe loading typically downloads the artifact, verifies content, parses/checks compatibility, and performs an **atomic active-revision switch per instance**. Never mix half of v12's rules with half of v13's rules.

Atomic activation on **one instance** does not mean all instances switch simultaneously. Define `t_commit`, `t_effective`, and propagation window `W` (if lag is tolerated). Past the effective deadline, all processing paths must decide per the required policy; stale replicas must be pulled from serving affected operations or guarded otherwise.

For changes introducing new actions/attributes, deploy in compatibility order: first ensure PEP/PDP understand the schema with default deny, then activate the new policy, and finally remove legacy paths once all callers migrate. Client-side feature flags only coordinate UI—never replace server-side authorization.

## 4. Role- and tenant-based policy example

Suppose a SaaS invoicing system lets `billing.viewer` read invoices and `billing.exporter` export invoices **within their own tenant**. The policy below uses Rego v1 to illustrate two independent ALLOW rules; all other cases default to DENY.

```rego
package billing.authz

import rego.v1

default allow := false

allow if {
    input.subject.authenticated == true
    input.action == "invoice.read"
    input.resource.type == "invoice"
    input.subject.tenant_id == input.resource.tenant_id
    "billing.viewer" in input.subject.roles
}

allow if {
    input.subject.authenticated == true
    input.action == "invoice.export"
    input.resource.type == "invoice"
    input.subject.tenant_id == input.resource.tenant_id
    input.resource.approved == true
    "billing.exporter" in input.subject.roles
}
```

This is a **sample policy**; read permissions are not automatically granted to exporters, nor are sharing exceptions modeled. Real services may combine resource ACLs, ABAC attributes, and tenant memberships, while explicitly defining when those rules may expand access.

The PDP input, **constructed by the server from trusted sources**, could be:

```json
{
  "subject": {
    "id": "user-41",
    "authenticated": true,
    "tenant_id": "tenant-a",
    "roles": ["billing.viewer"]
  },
  "action": "invoice.read",
  "resource": {
    "id": "invoice-5",
    "type": "invoice",
    "tenant_id": "tenant-a",
    "approved": true
  }
}
```

| Subject | Action | Resource | Expected | Meaning |
|---|---|---|---|---|
| Viewer tenant A | `invoice.read` | Invoice A | ALLOW | Matches role/action/tenant |
| Viewer tenant A | `invoice.export` | Approved invoice A | DENY | Lacks export role |
| Exporter tenant A | `invoice.export` | Approved invoice A | ALLOW | Meets v13 conditions |
| Exporter tenant A | `invoice.export` | Unapproved invoice A | DENY | ABAC approved=false |
| Exporter tenant A | `invoice.export` | Approved invoice B | DENY | Different tenant |
| Unauthenticated yet has role in input | `invoice.read` | Invoice A | DENY | Subject unverified |
| Viewer tenant A | `invoice.read` | Resource missing tenant ID | DENY | Missing required attribute |

The condition `input.subject.tenant_id == input.resource.tenant_id` is safe only if both values are bound server-side: the user's current membership and the invoice's tenant must come from authoritative stores, never arbitrarily from HTTP requests. Isolated PDP tests **will not catch** endpoints that accidentally skip calling the PDP or return data before checking permissions.

## 5. How policies take effect with stale caches and tokens

Policy v13 is loaded in the PDP, yet APIs may still hold `ALLOW(v12)` in a **decision cache**. Role, ACL, or resource caches can also carry stale state. Additionally, JWT access tokens with valid signatures and `exp` may still contain revoked roles.

Example:

```text
10:00  PDP and API A/B use policy v12; ALLOW cached for export
10:03  Registry releases v13, removing export for unapproved invoices
10:04  PDP A/B loaded v13, yet API B reuses cached ALLOW(v12)
10:05  API B's TTL expires and returns DENY
```

If the contract specifies v13 takes effect at 10:03, returning `ALLOW` at 10:04 is a bug. If a sync window `W` exists, verify no unauthorized ALLOW persists **past `t_effective`**; bound this window according to action sensitivity.

Commonly combined techniques:

1. **Versioned decision cache:** bind cached decisions to `policy_revision`, tenant/resource, action, grant/ACL versions, and contextual dependencies.
2. **Invalidation:** broadcast notifications on policy changes and purge old decision caches across all relevant PEPs/PDPs/caches.
3. **Freshness checks:** for sensitive operations, compare current revision or epoch from a sufficiently fresh source before honoring cached ALLOWs.
4. **Bounded TTL:** limit lifetimes per contract and never keep ALLOWs past grant expirations, time conditions, or revoked sessions.
5. **Controlled policy/version pinning:** record which revision computed each decision; during rollouts, never cross-contaminate caches across revisions.

**Race condition to test:** a request reads policy v12 and stalls before writing to cache. Meanwhile v13 loads and purges caches; the stale request wakes up and writes `ALLOW(v12)` post-invalidation. Thus a single key deletion is insufficient. Use monotonically increasing versions, re-check revisions on cache read and write, or reject decisions from superseded revisions.

Across multiple replicas, loading a policy on A does not prove B received it; flushing Redis does not prove B's in-process cache was flushed. Measure decisions at **real APIs/workers** on every replica and inspect final side effects.

## 6. Resilience and rollback

### Deployment failure scenarios

When bundles fail to load, digests/signatures mismatch, engines fail parsing, policy stores disconnect, or PDPs time out, the system needs well-defined behavior:

- Artifacts **failing verification** must never be activated.
- Without a valid policy to evaluate, never default to ALLOW; sensitive operations require safe denial per contract.
- If retaining the last verified policy, ensure that revision **is still acceptable** for current action types. A version pulled for leaking access must never remain in use indefinitely.
- Services may need to temporarily reject sensitive operations during recovery; record clear reasons, scopes, alerts, and owners.

### Rollback can reopen vulnerabilities

Rolling back to a prior revision is an operational measure, **not inherently a security-safe measure**. For example, v12 allowed cross-tenant reads due to a missing predicate; v13 fixed it. If v13 raises DENY rates and triggers alerts, reverting to v12 reopens the vulnerability.

| Incident | Appropriate action |
|---|---|
| v13 accidentally blocks valid users, v12 has no known flaw | Consider verified rollback to v12, then fix v13 |
| v13 closed a flaw present in v12 | Avoid rolling back to the flawed version; use containment or ship hotfix v14 |
| v13 requires an attribute absent in one service | Temporarily block affected actions, fix schema compatibility, redeploy |
| One replica group got the new version while another stayed old | Isolate stale replicas, check versions and caches, complete synchronized rollout/recovery |

Never use rising `DENY` rates as the sole trigger for auto-rollback. Distinguish **legitimate DENYs** from the new policy from **erroneous DENYs** disrupting users.

### Response procedure upon detecting false ALLOWs

When potential data exposure is detected, prioritize isolating the access path: block dangerous actions at PEPs/gateways or disable affected routes per incident procedures; inspect granted rights, purge stale cached ALLOWs, and activate a verified artifact. Determine affected requests, tenants, resources, timestamps, and actual impact from audit logs; never alter historical logs to conceal findings.

## 7. Integration and regression testing

Never mark a policy deployment successful based solely on tests run against policy files. Tests must simulate revision transitions and exercise real execution paths.

| ID | Scenario | Expected result |
|---|---|---|
| PD-01 | Viewer tenant A reads invoice A | ALLOW |
| PD-02 | Viewer tenant A exports invoice A | DENY, no file generated |
| PD-03 | Exporter tenant A exports invoice B | DENY, no tenant B data leaked |
| PD-04 | Exporter A exports unapproved invoice A | DENY per v13 |
| PD-05 | Resource missing tenant/approved | DENY by default |
| PD-06 | Compare baseline v12 vs candidate v13 on same inputs | Only approved decisions change |
| PD-07 | Load corrupted bundle or bad digest | Activation rejected, alert raised |
| PD-08 | One replica offline during policy change | Never serves stale ALLOWs past effective deadline |
| PD-09 | Cache holds ALLOW(v12), deploy v13 | Post-effective, all APIs/workers return DENY as required |
| PD-10 | Invalidation arrives before stale request writes cache | Does not resurrect ALLOW(v12) |
| PD-11 | Pod/worker restarts post-rollout | Loads approved revision, never stale snapshots |
| PD-12 | Simulate rollback from v13 to v12 | Detects reopening of unapproved permissions |
| PD-13 | PDP timeout or registry unavailable | PEP applies specified fail policy |
| PD-14 | User changes role/tenant during rollout | Evaluates current permissions and resource, never using stale roles/tokens |

Illustrative TypeScript/Vitest example; `fixture`, `deploy`, and `api` are project-specific adapters:

```ts
import { it, expect } from "vitest";

it("blocks stale ALLOW after new policy takes effect", async () => {
  const { user, invoice } = await fixture.exporterWithUnapprovedInvoice();

  await deploy.activate("billing.invoice-access", "v12");
  const warm = await api.exportInvoice(user, invoice.id);
  expect(warm.status).toBe(200); // v12 permitted this case

  await deploy.activate("billing.invoice-access", "v13");
  await deploy.waitForEffectiveRevision("v13");

  for (const replica of fixture.apiReplicas) {
    const result = await api.exportInvoice(user, invoice.id, { replica });
    expect([403, 404]).toContain(result.status);
    expect(await fixture.exportArtifactExists(result.requestId)).toBe(false);
    expect(result.audit.policyRevision).toBe("v13");
  }

  // Control: valid action still succeeds in the authorized tenant.
  const control = await api.readInvoice(fixture.viewer, invoice.id);
  expect(control.status).toBe(200);
});
```

The example assumes v12 allows exporting unapproved invoices, v13 revokes that right, and the viewer holds read rights in the invoice's tenant. Do not manually flush caches before asserting post-deployment because doing so can mask invalidation bugs. In environments with allowed propagation windows, `waitForEffectiveRevision` must rely on measurable effective deadlines/convergence rather than a fixed `sleep`.

Inspect both **HTTP responses and side effects**: no export files created, no unauthorized writes, no sensitive jobs enqueued. An API returning 403 after already generating an export remains an enforcement flaw.

## 8. Post-deployment observability and evidence

Every release needs at minimum: policy ID, revision/digest, commit and approvers, publish/activation timestamps, list of PDPs/PEPs receiving the revision, test results, incident plan, and owner info. For decision logs, record relevant fields like `request_id`, subject ID, action, protected resource/tenant ID, `decision`, `reason_code`, `policy_revision`, `enforcement_result`, and timestamp.

Key operational metrics:

- Percentage of replicas/workers on the right policy revision and convergence time.
- Count of instances with stale versions past `W`; bundle load failures or signature mismatches.
- ALLOW/DENY deltas by action, tenant, and user cohort before/after deployment.
- Erroneous `ALLOW` counts past revocation deadlines or new policy constraints; cache invalidation failures.
- Policy evaluation latency, PEP timeouts, and indeterminate decision counts.
- Percentage of endpoints/jobs with tests proving authorization enforcement.

Never log tokens, session secrets, or full resource contents into audit logs. **Absence of alerts** does not prove absence of bugs if replicas or workers lack logging; verify evidence coverage.

## 9. Practical scenario: deploying a cross-tenant patch

A SaaS system has tenants `north` and `south`. The `support` role may export a report if a valid ticket exists. Policy v21 checks that a ticket exists yet **forgets to bind the ticket to the tenant and resource ID**, enabling `north` support staff to export `south` reports. Policy v22 adds conditions requiring an active ticket matching both tenant and resource.

After CI validates v22, operations starts a 10% canary:

1. PDP v22 returns DENY for requests from `north` demanding `south` reports without matching tickets.
2. One API instance running v22 still returns HTTP 200 and generates an export file because its decision cache holds ALLOW from v21.
3. The other 90% of instances still run v21. Dashboards show rising DENY rates.

**Questions:**

1. Why has PDP v22 returning DENY not finished fixing the vulnerability?
2. Should operations auto-rollback to v21 because DENYs increased? Why or why not?
3. Which components must be checked before considering v22 successfully deployed?
4. Propose three regression tests, including one valid access case.

**Suggested answers:** (1) The PEP still passes stale cached ALLOWs; APIs and export outputs must be verified. (2) Do not auto-rollback to v21 as that reopens the vulnerability; increased DENYs are the intended change. (3) Check versions on every PDP/PEP, decision caches, server-side tenant/resource/ticket identification, sync status, and audit logs. (4) Requests with a valid matching ticket/tenant/resource still ALLOW; tickets from another tenant must DENY; requests previously ALLOWed under v21 must DENY once v22 takes effect across all replicas without generating files.

## 10. Deployment completion checklist

1. Scope, before/after rights, risks, and owner are documented; sensitive changes are reviewed and approved by authorized personnel.
2. Immutable artifacts carry revisions/digests, trusted release sources, and compatibility checks.
3. Tests cover RBAC, ABAC, objects, tenants, ALLOW and DENY, missing fields, exceptions, and stale tokens/rights.
4. Verified that PEPs across all server endpoints, workers, jobs, and privileged paths enforce decisions properly.
5. All required replicas run valid revisions within deadlines; caches and entitlement state are synchronized.
6. Canary/shadow, infrastructure failures, rollbacks, and race conditions are evaluated and tested per risk level.
7. Audit logs bind to revisions and requests with post-deployment verification evidence; no secrets exposed.
8. Safe recovery plan, post-deployment verification evidence, and release-closing owner are in place.

**Key takeaway:** Policy deployment is complete only when approved policies yield **accurate decisions enforced accurately on the server** for every subject, action, resource, and context. Pushing a new version to the PDP is insufficient if stale replicas, caches, or background jobs continue granting unauthorized access.
