# Policy Versioning

## 1. Why Must Policies Evolve Under Control?

In multi-service systems, a **policy** is the set of rules governing whether an action is permitted, which protective conditions apply, or how a resource is handled. Policies may dictate invoice read access, session lifetimes, data access levels, network connectivity rules, or encryption requirements. Whether written as code, YAML, JSON, or admin configurations, a small policy edit can affect millions of decisions.

For example, an invoice management application has the rule:

> A user may read an invoice if they belong to the matching tenant and hold the **invoice:read** permission for that invoice.

An accidental policy edit replacing **AND** with **OR** lets users read another tenant's invoices if they satisfy either condition. The system may still return HTTP 200 with unchanged latency and steady CPU. This is a failure of **authorization decision integrity**, which does not necessarily manifest as an infrastructure error.

**Policy versioning** is the systematic management of rule versions, input schemas, evaluators, approval workflows, rollouts, and decision history. Its goal is knowing precisely **which rules are active, who changed them, why they changed, which systems run which version, and how to recover safely when issues arise**.

In the **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES** module, this topic connects to:

- **Least privilege:** policy changes must not silently widen permissions beyond approved need.
- **Fail-safe defaults:** missing, invalid, or untrusted policy versions must never default to an allow decision.
- **Defense in depth:** protect the entire lifecycle—authoring, testing, signing, distribution, and enforcement.
- **Fail-secure error handling:** when a policy cannot be verified or input attributes are missing, handling must enter a defined safe state.
- **Trust boundaries:** policies move across repositories, CI/CD, registries, and enforcement points; every boundary requires authenticity and authorization checks.
- **Attack surface reduction:** restrict who can edit policies, reduce distribution channels, and limit ungoverned exceptions.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish policy content versions, schemas, runtimes, and deployment configurations.
2. Design an **immutable policy artifact** with identifiers, checksums, provenance, and approval evidence.
3. Organize a workflow to propose, test, approve, release, and revoke policy changes.
4. Evaluate compatibility between policies and consuming services; handle missing versions fail-securely.
5. Implement controlled rollouts, canaries, shadow evaluations, rollbacks, and bounded emergency overrides.
6. Record the exact version behind each critical decision for investigation and auditing.

## 2. What Is a Policy Version a Version Of?

An **actual decision** rarely depends solely on a single policy file's contents. It typically also depends on data schemas, subject permissions, resource attributes, request context, and the evaluator version.

~~~text
Decision = Evaluate(
    policy artifact + policy engine,
    subject attributes + resource attributes + request context
)
~~~

For example, take the same rule "allow when belonging to the tenant":

- Input schema v1 places the field at `user.tenant`, while v2 uses `subject.tenant_id`.
- Engine v1 treats a missing field as an empty string, whereas engine v2 treats it as an error.
- Service A already runs the new policy, while Service B still caches the old policy.
- The entitlement store renamed `invoice:read` to `billing.invoice.read`.

Thus, recording only `policy_version=3` is insufficient for reproducibility. You must identify **each version layer** and their relationships.

| Layer | Meaning | Example | If Changed Without Control |
| --- | --- | --- | --- |
| Policy source revision | Rule content version in source control | Commit `f19c...` | Permissions granted or denied differently than before |
| Policy artifact digest | Byte-level fingerprint of the exact published bundle | `sha256:...` | Unclear whether runtime runs the approved artifact |
| Policy interface/schema | Input/output structure consumed by the policy | `schema_version: 2` | Missing fields, renamed keys, or type mismatches |
| Policy engine/runtime | Evaluator version and semantics | `engine: 1.8.2` | Same source interpreted differently |
| Policy bundle/release | Group of policies released atomically together | `release: 2026-12-03.2` | Dependent rules fall out of sync |
| Deployment assignment | Which environment/fleet runs which release | Production canary 5% | Canary and stable fleets evaluate differently |
| Attribute snapshot/version | State of identity, permission, and resource data | `entitlement_epoch: 42` | Cannot reconstruct the basis of a decision |

**A version is a label, not proof of trust.** An attacker can name a file `policy-v100-approved.json`. You must verify the publishing source, signing authority, checksum, or signature per your system's trust model.

### 2.1. Friendly Names vs. Immutable Identifiers

Distinguish between:

- **Logical ID:** stable policy name, e.g., `billing.invoice.read`.
- **Revision:** human-readable label, e.g., `2026.12.03-r2` or `v2.4.1`.
- **Content digest:** hash of the exact artifact bytes, differentiating two bundles that might share a label.
- **Release ID:** bundle of multiple policies and schemas tested together.
- **Channel:** `candidate`, `stable`, `canary`; a channel is a mutable pointer, whereas an artifact must be immutable.

For instance, `billing.invoice.read@2.4.1` is a convenient label, but the runtime should receive the exact signed/approved **artifact digest** and verify whether that digest is permitted in the current environment.

Never mutate the bytes of `2.4.1` after release. If even a single character must change, produce a new artifact with a new digest and release metadata; otherwise caches and audit logs become untrustworthy.

## 3. Designing a Verifiable Policy Artifact

A well-designed policy artifact contains rule contents plus the minimum metadata needed for evaluation, distribution, compatibility, and governance.

Illustrative YAML manifest (**conceptual example, not a standard format of any specific product**):

~~~yaml
policy_id: billing.invoice.read
revision: "2.4.1"
bundle_id: billing-authz-2026-12-03-r2
schema_version: 2
decision_contract_version: 1
engine:
  name: policy-evaluator
  supported_range: ">=1.8 <2.0"
security_defaults:
  missing_input: deny
  invalid_artifact: deny
  evaluator_error: deny
owner_team: identity-platform
review:
  change_request: "SEC-4281"
  security_approved: true
metadata:
  purpose: "Invoice read authorization"
  change_type: "permission-restricting"
  test_suite_ref: "billing-authz-tests/2026-12-03"
~~~

Fields like `security_approved: true` and `test_suite_ref` **do not prove by themselves** that approval or testing occurred. In real deployments, the pipeline must link them to identity systems, review history, test execution records, and release attestations from trusted sources.

A release bundle typically contains:

~~~text
policy-bundle/
  manifest.yaml          # logical ID, schema, engine, owner
  policies/              # rules packaged by purpose
  schema/                # input and decision-output contracts
  test-results/          # test execution and diff check evidence
  provenance/            # build origin and release attestation
  signatures/            # artifact-level signatures/verification proofs
~~~

**Note on checksums:** to verify the policy actually executed, hash the bytes of the **packaged payload** under an explicit canonicalization rule. Never hash only a manifest while letting the runtime fetch arbitrary rules from an unverified URL. Signatures must cover the exact packaged bytes and bound metadata.

### 3.1. Immutability and Provenance

Desired trust chain:

~~~text
Approved source change
         |
         v
Reproducible / traceable build
         |
         v
Immutable bundle + digest
         |
         v
Authorized signing / attestation
         |
         v
Registry with access control
         |
         v
Runtime verifies origin + digest + compatibility
         |
         v
Policy decision with policy digest in audit
~~~

Entities holding signing keys or release permissions must be distinct from those able to arbitrarily alter runtime contents. Do not allow every developer or application service to push production policies. Record who authored the change, who reviewed it, who approved it, which workflow published it, and who updated channel pointers.

### 3.2. Semantic Versioning and Its Limits

Semantic versioning can track change magnitude, provided **major/minor/patch** meanings are explicitly defined by the organization.

One possible convention:

| Change Category | Example | Assessment |
| --- | --- | --- |
| **Breaking input schema** | Removing `subject.tenant_id` or changing its type | Requires major schema bump and checking all consumers |
| **Permission-expanding change** | New role can read invoices beyond prior set | Mandatory security review, even for a "one-line" change |
| **Permission-restricting change** | Restricting read access to active tenants | Usually safer for confidentiality, may cause business disruption |
| **Semantically neutral fix** | Comments, formatting, verified performance tuning | Still builds a new artifact and runs regression tests |
| **Engine upgrade** | Replacing evaluator or expression library | Requires re-testing semantics even if policy source is unchanged |

**Never infer change severity from `patch` or `minor` labels.** A seemingly tiny boolean tweak can open the entire access scope. The review workflow should classify changes independently: `permission-expanding`, `permission-restricting`, `schema-breaking`, `operational-only`, `unknown`.

## 4. Defining Security Invariants Before Writing Policies

Without correctness criteria, a policy diff only shows which lines changed—not which permissions changed. Every policy needs one or more **invariants** specific enough to test.

Example for `billing.invoice.read`:

1. A subject in tenant A must never read tenant B's invoice merely by knowing its ID.
2. Only subjects with verified read permission at evaluation time may read.
3. Read permission does not imply permission to modify or export data.
4. Missing tenant, scope, or authentication status must yield **deny**.
5. Emergency support access, if permitted, must have dedicated scoping, expiry, and auditing.

Request and decision model:

~~~text
request:
  subject: {id, tenant_id, permissions, assurance}
  resource: {id, tenant_id, classification, state}
  action: "invoice.read"
  context: {environment, request_time, channel}

decision:
  effect: "allow" | "deny"
  reason_code: known_enum
  policy_id: stable_id
  policy_digest: immutable_digest
  evaluation_id: unique_ref
~~~

`subject` and `resource` values must come from appropriate sources: verified tokens/identities, tenant-checked data stores, or trusted attribute services. Never use client-asserted `subject.tenant_id` or `permissions` to grant access.

### 4.1. Evaluation Following Fail-Safe Defaults

TypeScript snippet modeling part of a policy; a complete system requires authentication, attribute retrieval, and execution-layer race protections:

~~~typescript
type Subject = {
  id: string;
  tenantId: string;
  permissions: ReadonlySet<string>;
};

type Invoice = {
  id: string;
  tenantId: string;
  state: "active" | "archived";
};

type Decision = {
  effect: "allow" | "deny";
  reason: string;
};

function canReadInvoice(
  subject: Subject | null,
  invoice: Invoice | null
): Decision {
  if (!subject || !invoice) {
    return { effect: "deny", reason: "MISSING_TRUSTED_INPUT" };
  }

  if (!subject.tenantId || !invoice.tenantId) {
    return { effect: "deny", reason: "INVALID_TENANT_CONTEXT" };
  }

  if (subject.tenantId !== invoice.tenantId) {
    return { effect: "deny", reason: "CROSS_TENANT_ACCESS" };
  }

  if (!subject.permissions.has("invoice:read")) {
    return { effect: "deny", reason: "INSUFFICIENT_PRIVILEGE" };
  }

  if (invoice.state !== "active") {
    return { effect: "deny", reason: "INVALID_RESOURCE_STATE" };
  }

  return { effect: "allow", reason: "REQUIREMENTS_MET" };
}
~~~

This snippet demonstrates policy semantics, not how every system should be implemented. When versioning, verify the new version **does not inadvertently drop** invariant checks. A multi-layered rule is not automatically safe if exception branches allow bypasses.

## 5. Policy Change Workflow from Proposal to Approval

Policy-as-code brings rules into standard source-controlled change management: versioning, review, testing, artifact building, and pipeline deployment. Even if policies are edited via an admin UI, they still need immutable versions, change logs, and equivalent verification.

~~~text
Propose -> Classify impact -> Peer/Security review
   |                                  |
   v                                  v
Tests and semantic diff <---- Rework / reject
   |
   v
Build + sign + publish candidate
   |
   v
Shadow evaluation -> Canary -> Stable
   |
   v
Observe -> Accept or contain/rollback
~~~

A change request should document:

- **Problem statement:** business case, vulnerability, or operational need; never just "update rule."
- **Affected policies and scope:** IDs, actions, resource types, tenants, endpoints, environments, trusted inputs.
- **Permission delta:** which groups become **newly allowed**, which become **newly denied**, and how exceptions change.
- **Invariants and threat model:** which attacks must remain blocked after the change.
- **Compatibility:** schema versions, engines, consumers, attribute data, and caching implications.
- **Rollout path:** update ordering, canary stages, stop conditions, rollback, or fail-secure deny fallback.
- **Evidence:** test results, semantic diff output, reviewers, owner, and approvers.

### 5.1. Separation of Duties in the Change Workflow

| Role | Responsibility | Permissions to Restrict |
| --- | --- | --- |
| Policy author | Proposes changes and writes tests | Cannot publish directly to production |
| Domain owner | Confirms business requirements and intended permissions | Cannot bypass security checks |
| Security reviewer | Reviews trust boundaries and permission expansion | Should not be sole author and self-approver on sensitive changes |
| CI/CD identity | Builds, runs tests, packages artifacts | Release rights confined to controlled pipelines |
| Release controller | Assigns artifacts to environments/fleets | Cannot alter signed artifact bytes |
| Policy runtime | Reads only authorized bundles and evaluates requests | Cannot modify policy registry or grant release rights |

Depending on the organization, one person may hold multiple roles, yet changes widening permissions in sensitive systems should require independent review and traceable evidence.

### 5.2. Rules for Emergency Changes

Production incidents may require blocking access immediately—such as temporarily **denying** an abused endpoint. Emergency procedures may shorten wait times, yet still require:

1. Naming a responsible owner and specific protective goal.
2. Recording the reason, planned change, blast radius, and expiration.
3. Using an authenticated version-controlled channel; never manually editing an untracked file without provenance.
4. Running minimal core invariant checks and preparing recovery options.
5. Monitoring aftermath, conducting post-incident review, and retiring temporary exceptions on time.

**Break-glass** access must never become a long-term "allow all" mechanism. If emergency privilege is strictly necessary, it needs narrow scope, a distinct identity, automatic expiry, monitoring, auditing, and appropriate approval.

## 6. Distributing Policies Across Trust Boundaries

Policies typically flow from repository to CI/CD build, artifact registry, enforcement points, and node caches. This is the **security decision supply chain**: if an attacker tampers with a policy at any stage, they can flip `deny` to `allow` without exploiting the application itself.

~~~text
   [Git / change review]
             |
             v
      [Trusted builder]
       tests + digest
             |
             v
    [Signing / Release]
             |
             v
      [Artifact registry] -----> [Release controller]
             |                           |
             +---------------------------+
                         |
                 authenticated fetch
                         v
              [Policy decision point]
                verify before activate
                         |
                         v
              [Policy enforcement point]
                         |
                         v
                    Resource
~~~

Protective controls:

1. **Source and channel authentication:** runtimes fetch artifacts only from governed sources and channels.
2. **Signature/digest verification:** confirm received bytes match the released artifact; manage signing key trust, rotation, and revocation.
3. **Compatibility checks:** verify schema, engine, dependencies, and required features are supported.
4. **Scope checks:** ensure the policy applies to the right tenant/service/environment; prevent staging candidates from activating in production.
5. **Atomic activation:** finish downloading, verifying, and compiling before swapping active policies; never let the runtime see a half-loaded bundle.
6. **Auditing:** record received and activated versions/digests, publishing source, rejection reasons, and rollout status.
7. **Unauthorized downgrade prevention:** nodes must not accept an older version merely because a registry or endpoint serves it, unless the release controller authorized that version transition.

**TLS protects transport**, yet if the publisher is compromised or an attacker controls the registry, TLS alone is insufficient. Provenance attestations and trusted signing keys mitigate this risk; design for compromised-key detection and revoking flawed signed bundles.

### 6.1. Never Fetch "Latest" on the Decision Path

Individual requests should never query a registry for "what is the latest policy?" on the fly. Doing so leads to:

- consecutive requests running different rule sets without clear attribution;
- registry outages cascading into authorization failures;
- attackers forcing nodes onto older or mis-scoped versions;
- inability to reproduce decisions from audit records.

A more controllable model has the release controller pin an **immutable digest**, which the runtime verifies and **pins** per evaluation. Updates happen via explicit version transitions with logged activation timestamps.

## 7. Compatibility Across Schemas, Evaluators, and Policies

"Same policy name" does not guarantee compatibility. A new policy revision may require a new field, alter `role` semantics, or use an operator unsupported by older engines.

### 7.1. Compatibility Matrix

| Component State | Condition | Deployment Decision |
| --- | --- | --- |
| Old client/PEP, policy accepts both v1 and v2 schemas | Tested adapter present | Allow time-boxed transition and measure requests per schema |
| Old client/PEP, policy accepts only v2 schema | Incompatible | Do not release v2 policy to un-upgraded nodes |
| Old engine missing new operator | Cannot evaluate | Block activation or upgrade engines first |
| Attribute service does not yet supply required field | Missing input | Never default missing fields to permit; prepare data upstream first |
| One policy requires two new rules simultaneously | Interdependent bundle | Release atomically as a bundle or design temporary compatibility |
| Consumer uses long-lived cached entitlements | Permission data may be stale | Cap TTLs, enforce invalidation, and define consistency requirements |

### 7.2. Expand–Migrate–Contract

For multi-service schema changes:

1. **Expand:** add support for the new field in producers and engines while safely accepting legacy input within defined bounds.
2. **Migrate:** update each consumer to send and validate the new field; measure v1/v2 schema usage.
3. **Contract:** once no legacy consumers remain, drop compatibility adapters, update policies, and delete obsolete code paths.

For example, when renaming `tenant` to `tenant_id`, never write:

~~~text
tenant_value = input.tenant_id OR input.tenant OR "public"
~~~

A `"public"` fallback can break tenant isolation. A safer approach uses a tested adapter **converting fields from trusted sources**, rejecting conflicting values, and denying if no verifiable value exists.

### 7.3. When Can Multiple Versions Run Concurrently?

In distributed systems, rolling deployments naturally cause v1 and v2 to coexist. As an intentional state, this requires:

- Time-boxing the transition and tracking which hosts/tenants run which version.
- Upholding mandatory invariants on both versions, even as business logic evolves.
- Targeting policy distribution based on evaluator capabilities.
- Preventing weaker access paths from remaining open solely because old nodes are un-upgraded.
- Defining when **strict synchronization** is mandatory (e.g., emergency permission revocation).

**Allowing multiple versions does not mean allowing multiple security floors.** If v1 permits an action that v2 just revoked to contain an incident, keeping v1 running leaves the vulnerability open.

## 8. Controlled Policy Rollouts

Treat policy deployments as security behavior changes, even when no application code changes. The workflow must measure the **changed decision set** and **business impact**.

### 8.1. Shadow Evaluation

During shadow mode, the runtime evaluates the **candidate policy** on live inputs or representative test traffic, **without enforcing shadow outcomes**. The stable policy remains authoritative.

~~~text
             Request + trusted attributes
                         |
                 +-------+-------+
                 |               |
                 v               v
           Stable policy    Candidate policy
                 |               |
                 v               v
         Decision enforced  Shadow decision only
                 |               |
                 +-------+-------+
                         |
                  Compare outcomes
                         |
           Review newly-allowed / denied
~~~

Categorize comparison results:

| Stable | Candidate | Meaning |
| --- | --- | --- |
| deny | deny | Remains denied |
| allow | allow | Remains allowed |
| deny | allow | **Permission expansion**; every group must be justified |
| allow | deny | **Permission restriction**; check business impact |
| error | any | Schema/evaluator/telemetry issue; never assume success |

Shadow evaluation **must produce zero side effects**: never write business records, dispatch commands, or execute real tasks. Shadow telemetry must respect collection limits, privacy, retention, and investigation access controls.

### 8.2. Canary Release

After passing shadow checks and required tests, roll out the candidate to a subset of hosts, pilot tenants, or selected flows.

A hypothetical progression:

~~~text
0% production (preflight)
       |
       v
5% canary -> check decisions and error budget
       |
       v
25% rollout -> verify safety criteria
       |
       v
100% stable -> post-deployment monitoring
~~~

Percentages are illustrative only; **never use probabilistic canaries for a vulnerability fix requiring immediate revocation** if remaining traffic stays exploitable. When immediate blocking is needed, deploy an appropriately scoped emergency deny guardrail at enforcement points, then synchronize the formal policy.

**Stop conditions** should include:

- Any request crossing a trust boundary receives a **policy-violating allow**.
- Volume of `deny -> allow` shifts outside approved change expectations.
- Significant spike in evaluator errors, missing inputs, or schema mismatches.
- Inability to verify provenance/digest on a subset of runtimes.
- Critical business flows unexpectedly denied beyond acceptable impact.
- Audit records missing policy digests or lacking sufficient context to explain decisions.

Never advance a rollout merely because HTTP 5xx rates look unchanged; a faulty policy can return **HTTP 200 with broken authorization**.

### 8.3. Tying Rollouts to Release Accountability

Each rollout needs a record containing `release_id`, `artifact_digest`, `owner`, `approved_by`, `start_time`, `target_population`, `current_stage`, `stop_conditions`, and `rollback_plan`. Only one orchestrator should alter release assignments, with every state transition audited.

## 9. Rollbacks, Revocations, and Limits of Reverting

A policy rollback switches runtimes from the active artifact to **another approved artifact**. It cannot un-leak exposed data, undo executed transactions, or purge permissions cached by external systems.

Distinguish three situations:

| Situation | Potentially Appropriate Action | What Must Be Checked |
| --- | --- | --- |
| Candidate over-denies legitimate traffic | Revert to prior version if still safe | Are permissions allowed by the old version still valid? |
| Candidate causes **unauthorized allow** | Block access path, enable deny guardrail, isolate and investigate | Does rollback cover all active paths/versions? |
| Old version contains a known vulnerability | Do not roll back to the exploitable version | Ship a patched release or emergency deny config |

### 9.1. A Safe Rollback Is a Deliberate New Release

Even when reverting to `v2.4.0` bytes, the rollback command needs a **distinct release event** capturing reason, scope, approver, and timestamp. Runtimes must verify this is an **authorized downgrade**, not a replayed stale registry response.

This matters especially for permissions and keys: once a privilege or compromised certificate has been revoked, unconditional rollback can reopen unauthorized access.

### 9.2. Caches and Revocation

A policy effective centrally may not immediately reach every node:

~~~text
Central policy v4  -- published at T0
    |       |       |
 Node A   Node B   Node C
   v4       v3       v3 (offline)
~~~

Explicitly define **maximum propagation lag**, cache TTLs, stale-use conditions, and consistency guarantees per decision class. For sensitive permissions, measures may include:

- A policy epoch/authorization version incremented on revocation and checked on the execution path.
- Short-lived caches or confirmed invalidation; monitoring nodes lagging behind current versions.
- Rejecting cached `allow` decisions that no longer satisfy validity constraints.
- Failing closed or blocking sensitive transactions when current policy validity cannot be confirmed.
- Checking permissions at execution time, not solely at initial token issuance.

**Stale-but-signed does not mean still permitted.** An artifact with a valid signature that has been superseded or revoked must be rejected per release/revocation state. Design how revocations reach partitioned nodes; if instant propagation is impossible, formally bound and manage the risk window or halt sensitive operations.

### 9.3. Do Not Confuse Rollback with Full Recovery

After rolling back:

1. Confirm every enforcement point runs an authorized version.
2. Inspect anomalous decisions made while the faulty version was active.
3. Revoke unintended sessions, tokens, or permissions where applicable and supported.
4. Preserve decision logs and evidence for investigation.
5. Check data integrity and remediate impacts under the incident process.
6. Close the incident only after recovery and impact-mitigation criteria are verified.

## 10. Testing Policies as Security Contracts

Unit tests on individual rules are necessary yet insufficient. Versioning pays off when each release carries **semantic evidence** of what changed.

### 10.1. Test Case Matrix

Example for `billing.invoice.read`:

| Case | Subject | Resource | Expected Result |
| --- | --- | --- | --- |
| Authorized user | Authenticated, matching tenant, holds `invoice:read` | Active invoice, same tenant | Allow |
| Missing permission | Matching tenant without scope | Active invoice | Deny |
| Cross-tenant | Read permission in tenant A | Tenant B invoice | Deny |
| Missing tenant | No trusted tenant context | Active invoice | Deny |
| Wrong input type | `permissions` is not a valid set | Active invoice | Deny / error mapped to deny |
| Archived invoice | Matching tenant and scope | Archived invoice | Deny under this sample policy |
| Engine failure | Fails to compile/evaluate | Any | Deny and emit operational alert |
| Stale permission cache | Recently revoked scope | Active invoice | Stop allowing within defined revocation bound |

In real systems, `archived` invoices might be accessible under a separate permission; the table illustrates a **specific policy**, not a universal invoicing rule.

### 10.2. Property-Based Tests

Instead of testing only a handful of hardcoded user IDs, assert invariants across broad generated inputs:

~~~text
For every subject s and resource r:
    if s.tenant_id != r.tenant_id:
        evaluate(invoice.read, s, r).effect == deny

For every request x:
    if required_trusted_attribute_missing(x):
        evaluate(invoice.read, x).effect == deny

For every decision d:
    d.policy_digest exists
    d.effect is one of allow | deny
~~~

These properties represent **testing objectives**, assuming no specific policy language syntax. Alongside property-based tests, include **negative tests**, malformed types, safe input fuzzing, boundary tests, and testing across target engine versions.

### 10.3. Semantic Diff Instead of Text Diff Alone

A text diff might show:

~~~diff
- return subject.tenant_id == resource.tenant_id
-     && hasPermission(subject, "invoice:read");
+ return subject.tenant_id == resource.tenant_id
+     || hasPermission(subject, "invoice:read");
~~~

Two characters differ (`&&` vs `||`), yet permissions change drastically. A semantic diff should summarize **which inputs flipped from deny to allow** and **which flipped from allow to deny** over a representative corpus, cross-checked against mandatory invariants.

Do not rely solely on historical traffic logs: rare attack patterns may never have appeared in production. Supplement with matrix tests, property-based generation, and threat-modeled adversarial inputs.

### 10.4. Testing Compatibility and Delivery Mechanics

Do not test a policy only in-memory:

- Test artifact signing and verification identically to production runtimes.
- Compile across every supported engine version.
- Test v1/v2 schemas, missing/conflicting fields, and delayed attribute data.
- Test two node cohorts running two different releases concurrently during canarying.
- Simulate registry failures, partial downloads, bad signatures, and revoked artifacts.
- Simulate rollbacks when an older release is no longer permitted.
- Test cache expiration, policy refresh, offline nodes, and permission revocation events.

## 11. Observing Decisions and Tracing Versions

During an incident, a frequent question is: **"Why did the API allow this request at 10:15?"** You cannot answer if you only know the system "currently runs policy v4" at investigation time; the policy may have changed since the request ran.

For each critical decision, log at minimum:

| Group | Illustrative Fields | Purpose |
| --- | --- | --- |
| Decision ID | `decision_id`, `trace_id`, `timestamp` | Locate the exact evaluation |
| Policy | `policy_id`, `policy_digest`, `bundle_id` | Identify the exact bundle used |
| Execution | `engine_version`, `schema_version` | Reproduce evaluation semantics |
| Scope | `service`, `environment`, `boundary_id` | Identify the trust boundary |
| Outcome | `effect`, `reason_code`, `evaluation_status` | Understand why allow/deny/error occurred |
| Audit context | Protected references to subject/resource or appropriate snapshot | Support authorized forensics |
| Release | `deployment_id`, `rollout_stage` | Correlate with change timelines |

Minimal illustrative JSON record:

~~~json
{
  "decision_id": "dec-7d2f",
  "trace_id": "tr-85cf",
  "timestamp": "2026-12-03T10:15:24Z",
  "policy_id": "billing.invoice.read",
  "policy_digest": "sha256:EXAMPLE_REPLACE_WITH_REAL_DIGEST",
  "bundle_id": "billing-authz-2026-12-03-r2",
  "engine_version": "1.8.2",
  "schema_version": 2,
  "service": "invoice-api",
  "environment": "production",
  "boundary_id": "invoice-api-to-invoice-store",
  "effect": "deny",
  "reason_code": "CROSS_TENANT_ACCESS",
  "evaluation_status": "success",
  "rollout_stage": "canary"
}
~~~

IDs and digests are illustrative values. Never put tokens, emails, addresses, full request bodies, secrets, or sensitive attributes into default logs. Provide access-controlled forensic querying, clear retention, and attribute snapshot correlation when investigations require it.

### 11.1. Metrics to Catch Faulty Releases

- `allow`, `deny`, and `error` rates by policy ID and rollout stage.
- Counts of `deny -> allow` and `allow -> deny` comparing candidate against stable.
- Compile/verify failure rates and bundle fetch errors.
- Evaluator latency and timeout rates.
- Count of runtimes lacking the active policy; version distribution by environment.
- Policy cache age and usage of revoked artifacts.
- Rollback/override counts, exception lifespans, and affected request counts.

Never use `subject_id`, `resource_id`, tokens, or trace IDs as **metric labels**: they create high cardinality and risk leaking sensitive details. Detailed identifiers belong in access-controlled log stores with appropriate retention.

### 11.2. Risk-Based Alerting

| Signal | Initial Triage | First Response Step |
| --- | --- | --- |
| Confirmed cross-tenant `allow` | Potentially severe security incident | Block/restrict access path, preserve evidence, investigate |
| Bundle fails signature verification | Supply chain / policy integrity risk | Reject activation; investigate registry and release pipeline |
| Runtimes miss revocation deadline | Risk of stale privilege persistence | Identify affected nodes, apply guardrails and consistency mechanisms |
| Candidate causes unexpected `deny` surge | Possible availability/business impact | Halt rollout, inspect semantic diff and business rules |
| Audit lacks digest despite normal API responses | Forensic visibility gap | Fix instrumentation and assess blind-spot scope |

Specific P0/P1/P2 severity levels must reflect the organization's **impact, blast radius, and incident classification policy**. Never assess severity from an isolated chart without context, or downgrade severity simply because HTTP 5xx did not rise.

## 12. End-to-End Scenario: Enforcing Tenant-Scoped Invoice Reads

### 12.1. Context

A multi-tenant SaaS platform currently uses:

~~~text
Policy v1:
ALLOW if subject has invoice:read
DENY otherwise
~~~

This design omits checking **subject.tenant_id == resource.tenant_id**. Security decides to ship policy v2 enforcing tenant boundaries. The architecture includes an API Gateway, Invoice Service, a policy decision point (PDP), and a multi-tenant data store.

### 12.2. Change Analysis

| Step | Question | Expected Outcome |
| --- | --- | --- |
| Identify invariant | Can a user with `invoice:read` in tenant A read tenant B's invoice? | No |
| Contract | Does the PDP receive tenant from trusted sources? | Yes, verified from principal and resource store |
| Semantic diff | Which inputs change from v1 allow to v2 deny? | Primarily cross-tenant or missing-context requests |
| Runtime compatibility | Do nodes understand the new schema? | Proven via tests and deployment telemetry |
| Business impact | How does customer support perform legitimate cross-tenant access? | Dedicated scoped, audited support role—no generic bypass |
| Rollout | Can v1 nodes continue permitting cross-tenant reads? | No, when active risk is present |
| Audit | Does every decision record a policy digest? | Yes, sufficient for post-deploy reconciliation |

### 12.3. Risk Mitigation Plan

1. **Immediate protection:** if evidence shows v1 is being exploited, block cross-tenant access at the enforcement point or central guardrail; do not wait through a prolonged canary.
2. **Standardize inputs:** derive subject/tenant from verified auth context; load invoice tenant from an authorized data store; deny on missing or conflicting values.
3. **Author v2:** require tenant match **AND** `invoice:read` permission; default to deny on missing input or evaluator errors.
4. **Run invariant tests:** valid access, missing permission, cross-tenant attempts, mismatched objects, old schemas, and multiple engine versions.
5. **Package and sign:** v2 bundle with digest, reviews, changelog, and release record.
6. **Deploy per safety requirements:** if immediate revocation is required, ensure every enforcement point has a guardrail or shut down weak paths; then roll through nodes safely.
7. **Verify:** inspect version distribution, confirm zero cross-tenant allows, and check for unintended broad denials.
8. **Post-check:** audit historical v1 requests, preserve evidence, address any exposed data, and close legacy compatibility paths.

### 12.4. A Difficult Rollback Scenario

After deploying v2, certain support accounts lose access to invoices they need to troubleshoot. Rolling back entirely to v1 would reopen the cross-tenant vulnerability. The right approach is **designing dedicated support permissions**: bound to a support ticket, staff identity, specific tenant scope, expiration, and audit logging; then release policy v3 after testing.

This illustrates why **restoring availability must not break security invariants**. The target of a rollback is not always a lower version number; sometimes a forward fix or temporary functional restriction is required.

## 13. Common Design Mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Editing `stable` in-place without a new artifact | Non-reproducible audits, inconsistent caches | Immutable artifacts, release IDs, and digests |
| Using a `latest` label at decision time | Identical requests may run different policies | Pin verified artifact per evaluation |
| Assuming SemVer `patch` is safe | A boolean tweak can dramatically widen access | Review semantic diffs and invariants |
| Not versioning schemas or engines | Runtimes misinterpret inputs or rules | Compatibility contracts and cross-version tests |
| Treating missing input as a default tenant | Can cross permission boundaries | Deny, classify errors, and alert |
| Falling back to `allow all` when registry fails | Loss of control during outages | Fail closed on sensitive actions; separate availability plan |
| Monitoring only CPU/HTTP 5xx in canary | Unauthorized allows go undetected | Track decision outcomes and semantic diffs |
| Signing manifest while fetching rules unverified | Post-release payload tampering | Verify full payload and bound metadata |
| Auto-rolling back to any prior version | Reopens patched vulnerabilities | Enforce allowlist of valid versions and revocation epochs |
| Long-lived `allow` caches without invalidation | Revoked privileges remain effective | TTL/epoch policies and bounded revocation lag |
| Auditing only `policy=v2` | Cannot identify exact bytes executed | Log digest, engine, and schema versions |
| Leaving emergency overrides active indefinitely | Bypasses become permanent behavior | Narrow scope, TTLs, owners, reviews, and audits |

## 14. Pre-Release Verification Process

### 14.1. Technical Checklist

- [ ] Every policy has a logical ID, owner, purpose, and mapped actions/resources.
- [ ] Invariants for authorization, tenants, and trust boundaries are expressed as tests.
- [ ] Permission-expanding/restricting impacts are analyzed independently of version numbers.
- [ ] Schema and engine versions are compatible with all target consumers.
- [ ] Artifacts are immutable; digests and origins are verified at runtime.
- [ ] Independent review exists for sensitive permission changes; approval and build logs are recorded.
- [ ] Negative, boundary, missing/malformed input, evaluator failure, and compatibility tests exist.
- [ ] `deny -> allow` and `allow -> deny` reports and impact assessments are complete.
- [ ] Canary/shadow strategies do not prolong known vulnerabilities.
- [ ] Handling for lagging nodes, caches, revocations, and network partitions is defined.
- [ ] Rollback/roll-forward plans have explicit safety conditions.
- [ ] Decision audits include policy digest, engine/schema versions, and correlation IDs.
- [ ] Alerts include owners, runbooks, and rollout stop conditions.
- [ ] Logs, traces, and test fixtures minimize sensitive data while preserving forensic utility.

### 14.2. Definition of Done

A policy change should only be considered **safely deployed** when:

1. All enforcement points in scope run the approved artifact or another version **still permitted** under the transition plan.
2. No known paths bypass mandatory invariants.
3. New decisions trace back to exact digests and engine/schema versions.
4. Business and security impacts sit within agreed thresholds.
5. Temporary exceptions, guardrails, and legacy versions have explicit owners and expiration dates.

## 15. Practice Exercises

### Exercise A — Designing a Versioned Artifact

A team manages the `document.export` policy. Currently, `policy.json` lives in a shared bucket; each node fetches `/policy/latest` on startup. Some nodes retain stale copies for days.

Design:

1. Logical ID, revision, digest, schema version, and engine compatibility.
2. Artifact registry and origin verification mechanism.
3. Release controller for canary/stable channels.
4. Detection of stale nodes and handling of sensitive operations.
5. Audit fields needed to reproduce allow/deny reasoning.

**Passing criteria:** no in-place byte edits under the same revision, no uncontrolled `latest` fetches on the decision path, and explicit rejection of badly signed or revoked artifacts.

### Exercise B — Analyzing a Semantic Diff

Given two hypothetical rules:

~~~text
v1:
ALLOW if owner == subject
     AND tenant_of_document == tenant_of_subject

v2:
ALLOW if owner == subject
     OR subject_has_role("reviewer")
~~~

Tabulate the outcomes for: same-tenant owner, cross-tenant owner, same-tenant reviewer, and cross-tenant reviewer. Identify inputs flipping from **deny -> allow**, which invariant broke, and how to rewrite the rule to support reviewers while preserving tenant isolation.

*Hint:* enforce the tenant condition outside the role branch:

~~~text
ALLOW if same_tenant
     AND (is_owner OR has_approved_reviewer_scope)
DENY otherwise
~~~

### Exercise C — Rollback Scenario

Production released v3 to reject expired tokens. Post-deploy, a legacy app breaks because it fails to refresh tokens properly. v2 still accepted expired tokens in certain cases.

Answer:

- Should you roll back to v2 immediately to restore functionality? Why or why not?
- How could you block expired tokens at the gateway while temporarily remediating the refresh service?
- How do you confirm every enforcement point runs the safe rule?
- What information must be recorded in release and incident records?
- Under what conditions may temporary guardrails be removed without reopening the vulnerability?

### Exercise D — Write a Transition Policy

A system needs to rename `subject.tenant` (v1) to `subject.tenant_id` (v2) while also upgrading the engine. Propose a compatibility table across app, schema, and engine; rules for handling missing or conflicting inputs; rollout order; tests; and when to retire the v1 adapter.

**Self-check hint:** never set a default tenant value to allow; adapters must only read attributes from verified sources; engines lacking features must refuse activation; logs must record the actual version executed.

## 16. Summary

Policy versioning lets a system **change rules while still knowing precisely which behavior was approved and is currently active**. Achieving that requires coordinating immutable artifacts, schema and engine compatibility, invariant testing, permission reviews, trusted signing/distribution, observable rollouts, revocation, and safe rollback.

A policy change is genuinely safe only when three questions have concrete answers: **Which version made the decision? Why does the decision differ from before? If that version is wrong, how will the system block impact and recover while preserving trust boundaries?**
