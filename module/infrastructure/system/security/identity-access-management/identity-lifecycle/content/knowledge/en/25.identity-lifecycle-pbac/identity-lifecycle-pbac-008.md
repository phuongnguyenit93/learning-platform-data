# Policy Version – Managing PBAC Policy Versions in the IAM Lifecycle

## Learning objectives

After this lesson, learners will be able to:

- Explain what **Policy version** is in **Policy-Based Access Control (PBAC)** and why authorization policy changes require identity, versioning, approval, and traceability.
- Distinguish **policy ID**, **revision**, **policy bundle version**, **policy schema version**, **decision policy version**, **identity/entitlement version**, and effective timestamps.
- Describe the **draft → review → approved → staged → active → retired** policy lifecycle and the impact of **rollbacks, hotfixes, canaries, and shadow evaluation**.
- Design how the **Policy Administration Point (PAP)** distributes versions to the **Policy Decision Point (PDP)**, how the **Policy Enforcement Point (PEP)** enforces decisions, and how the **Policy Information Point (PIP)** supplies attributes.
- Explain why two PDPs receiving identical requests can return different decisions when running different policy versions or attributes of differing freshness.
- Construct **Policy as Code** patterns, metadata, audit logs, negative tests, and sensible version-pinning strategies for Java/microservices.
- Connect policy changes to **Joiner–Mover–Leaver**, **IdP/SSO, SCIM, RBAC/ABAC**, service accounts, residual access, and reconciliation.

## 1. What is a policy version?

A **policy version** is an **identifier for a specific state of an authorization policy** at a point in the policy governance lifecycle. When a policy changes, a new version lets operations, enforcement systems, and auditors pinpoint **which exact ruleset** produced a decision.

For example, a company has a policy:

- Version 7: employees in group `FinanceReader` may view financial reports within their unit.
- Version 8: beyond the `FinanceReader` role, requires an ACTIVE employment relationship, matching tenant, and no security block.
- Version 9: exporting sensitive reports also requires sufficiently strong, fresh authentication and an approved export permission.

A request evaluated under version 7 might receive **PERMIT**, whereas under version 9 it receives **DENY** or requires step-up authentication. Without version information, investigators struggle to explain why identical requests produced different outcomes.

**A policy version is not merely a string written in a file.** To provide access control value, a version must bind to **immutable policy content, an approval source, deployment scope, effective timestamps, and proof that PEPs/PDPs actually use it**.

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, versioning governs permission changes across **Joiner–Mover–Leaver (JML)**. Rules spanning **IdP, SSO, SCIM, RBAC/ABAC, service identities, auditing, and reconciliation** can evolve independently. A new policy version does not automatically update every account or login session; synchronization and verification at enforcement points remain essential.

### 1.1. Why does PBAC need versioning?

| Problem | Without clear versioning | With governed versioning |
| --- | --- | --- |
| **Access investigation** | Unknown which rule allowed an operation | Pinpoints exact rule/policy bundle at decision time |
| **Review and approval** | Rules edited directly without trails | Approves exact change content |
| **Multi-service deployment** | Instances running divergent rules go unnoticed | Tracks active version on every PDP |
| **Rollback/hotfix** | Unclear prior state and blast radius | Tracked, reviewed, and reconciled new change |
| **Joiner/Mover/Leaver** | Permission shifts lack policy milestones | Correlates entitlements with effective policies |
| **Testing** | Cannot reproduce historical decisions | Re-runs tests against exact policy artifact and input snapshot |
| **Security** | Rollback accidentally reopens forbidden access | Protected by change gates, guards, and reporting |
| **Auditing** | Shows only PERMIT/DENY without decision provenance | Captures policyId, version, digest, rollout, and evidence |

### 1.2. Same policy version does not guarantee identical outcomes

Two requests evaluated by **the same policy version** can still yield different outcomes if **identity status, roles, tenant, resource owner, approvals, time, risk, or authentication assurance** differ.

Therefore, reproducing a decision requires **both the policy version and the contextual data the policy evaluated**. Logging `policyVersion=9` alone does not fully explain why someone was granted access.

## 2. Distinguishing types of versions and identifiers

| Term | Meaning | Example | Do not confuse with |
| --- | --- | --- | --- |
| **Policy ID** | Stable identifier for a logical policy | `finance-invoice-read` | Policy content or revision |
| **Policy revision/version** | An immutable state of a policy | `revision=9` | Number of roles granted to a user |
| **Policy bundle version** | Version of a package releasing multiple policies together | `iam-bundle-2026.11.23.2` | A single rule's version |
| **Policy artifact digest** | Content fingerprint of a specific artifact | `sha256:<digest>` | Proof of source approval if lacking signatures/controls |
| **Policy schema version** | Version of data structure, syntax, or contract | `schemaVersion=2` | Changes to permission conditions |
| **Policy engine version** | Version of runtime executing rules | `engine=release-X` | Policy revision |
| **Decision ID** | Identifier of a single evaluation | `authz-decision-501` | Policy ID |
| **Entitlement version** | Change marker for an identity's role/permission set | `identityVersion=41` | Policy bundle version |
| **Resource version** | Change marker for resource attributes | `invoiceVersion=12` | Authorization rules |
| **Token/session version** | Marker apps check on sessions/tokens when designed | `sessionRev=5` | Proof policy rolled out |
| **Deployment version** | Build or release version of a service | `serviceRelease=2026.11.23` | Active policy on every instance |

These names represent a **design model**, not mandatory fields across every PBAC engine. Systems may use SemVer, monotonic revision integers, Git commit IDs, or digests. What matters is that **each identifier carries clear semantics and is never reused for different content**.

### 2.1. Policy ID stays stable; version changes

~~~text
policyId = "finance-invoice-read"

revision 7  -> content A
revision 8  -> content B
revision 9  -> content C

policyId stays constant.
New revision describes edits to the same policy.
Never edit revision 8 content after publishing.
~~~

Modifying artifact revision 8 in place can cause historical audits to point to rules different from what actually ran. Use **immutable published artifacts**.

### 2.2. Does SemVer fit?

`major.minor.patch` style numbering can be used, though **PBAC has no single universal SemVer rule**. A tiny source edit can have massive permission impact. Organizations should define:

- **Security-impacting/breaking change:** substantially widens or narrows permissions.
- **Rule clarification:** alters logic or conditions, even a one-line edit.
- **Operational fix:** configuration update without intending to alter permissions.
- **Schema/engine compatibility:** alters how policies are parsed/evaluated.

A higher version number **does not automatically mean safer**. Content and tests are the real proof.

## 3. Where does policy versioning fit in a PBAC architecture?

A PBAC model may comprise:

- **PAP – Policy Administration Point:** policy governance, review, approval, release, and versioning.
- **PDP – Policy Decision Point:** evaluates requests against the exact policy artifact, data, and context.
- **PIP – Policy Information Point:** supplies attributes on identity, resource, roles, JML status, and relationships.
- **PEP – Policy Enforcement Point:** blocks or executes operations per decision and mandatory conditions.
- **Policy registry/bundle distributor:** stores artifacts, integrity metadata, and delivers versions to PDPs/PEPs.
- **Audit/observability:** logs policies and actual applied state.

~~~mermaid
flowchart LR
    Owner["Resource owner / Security"] --> PAP["PAP: Review & Approval"]
    PAP --> Repo["Immutable policy artifacts"]
    Repo --> Deploy["Bundle rollout / Version control"]
    Deploy --> PDP1["PDP instance A, version V8"]
    Deploy --> PDP2["PDP instance B, version V8"]
    PIP["PIP: HRIS / IGA / Resource / Risk"] --> PDP1
    PIP --> PDP2
    User["User / Workload"] --> PEP["PEP: API / Backend"]
    PEP --> PDP1
    PEP --> PDP2
    PDP1 --> PEP
    PDP2 --> PEP
    PEP --> Resource["Resource / Data plane"]
    PEP --> Audit["Audit: decision + policy version"]
    Deploy --> Audit
~~~

The diagram illustrates the **target state** where both PDPs share a version. During rollout, PDP-A may already run V9 while PDP-B still runs V8. Therefore, monitor **active version per instance**, rather than just recording `desiredVersion=V9` in the PAP.

### 3.1. Version in decision responses

A decision can carry metadata such as:

~~~json
{
  "decisionId": "authz-req-5842",
  "effect": "DENY",
  "policyId": "finance-invoice-read",
  "policyRevision": 9,
  "bundleVersion": "iam-bundle-2026.11.23.2",
  "artifactDigest": "sha256:illustrative-placeholder",
  "engineInstance": "pdp-east-3",
  "reasonCode": "ENTITLEMENT_NOT_APPROVED",
  "evaluatedAt": "2026-11-23T09:45:00+07:00"
}
~~~

**This is illustrative JSON**, not a standard response of XACML, OPA, Cedar, or another engine. The digest is a placeholder. Production systems must compute digests over real artifact bytes and protect transport from PDP to PEP.

**Never accept a client-sent `policyRevision` as an unrestricted version selector.** If users can request permissive `v7` instead of `v9`, versioning turns into a bypass.

## 4. Policy version governance lifecycle

A sound lifecycle can look like:

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> IN_REVIEW: Open change request
    IN_REVIEW --> DRAFT: Edits requested
    IN_REVIEW --> APPROVED: Appropriate approval obtained
    APPROVED --> STAGED: Build, test, and sign artifact
    STAGED --> CANARY: Limited rollout
    CANARY --> ACTIVE: Passes gates and coverage
    CANARY --> SUPERSEDED: Failed; issue fix release
    ACTIVE --> SUPERSEDED: Replaced by new release
    SUPERSEDED --> RETIRED: Decommissioned per policy
    RETIRED --> [*]
~~~

This state diagram is an **illustrative governance model**, not a mandatory PBAC standard. Organizations may use different states or omit canaries. What matters is controlling **who authors, who approves, which artifact ships, which version is active, and whether evidence exists**.

### 4.1. DRAFT – proposal

The policy owner documents:

- **Business justification:** why must permissions change?
- **Risk:** which user groups, resources, or actions are impacted?
- **Source of truth:** where do roles and attributes originate?
- **Expected effect:** PERMIT/DENY conditions and exception cases.
- **JML impact:** are Joiner, Mover, Leaver, and non-human identities affected?

Never create rules based solely on an unowned ticket or rely on employee email addresses as durable authorization conditions.

### 4.2. REVIEW/APPROVED – pre-release controls

Depending on sensitivity, require reviews from resource owners, IAM/security, compliance, or operations; enforce **Segregation of Duties (SoD)** so policy authors cannot self-approve changes expanding their own privileges.

Approvals must bind to the **exact commit/digest**. If a new permissive condition is added post-review, re-review rather than carrying over the old approval.

### 4.3. STAGED/ACTIVE – evidenced deployment

Policies are tested with fixtures, built against schemas, and distributed to PDPs. Operations must distinguish:

- **Desired version:** version instances are intended to run.
- **Deployed version:** version distributed/downloaded.
- **Loaded version:** version read and verified by the PDP.
- **Active version:** version currently evaluated by the PDP for decisions.
- **Observed version:** version confirmed via telemetry or health endpoints.
- **Retired version:** version no longer permitted for new decisions.

**“CI pipeline succeeded” does not prove every PDP runs the new policy.** Observe at the decision points themselves.

## 5. Immutability of a published version

**Immutability** supports auditing, rollbacks, and decision replay.

A published artifact should include:

1. Non-reusable **Policy ID** and **revision**.
2. Exact **rule content**, including denies, allows, and obligations.
3. **Schema/engine compatibility** or explicit engine constraints.
4. **Digest** computed with an appropriate algorithm for integrity verification.
5. **Provenance:** source commit, build/run ID, approvers, and approval timestamp.
6. **Effective/activation metadata** per deployment scope.
7. **Tenant/environment scope** to avoid mixing dev/test/prod.
8. **Rollback/deprecation metadata** when superseded or retired.

### 5.1. Illustrative metadata

~~~yaml
policyId: finance-invoice-read
revision: 9
schemaVersion: 2
bundleId: finance-policy-bundle
bundleVersion: 2026.11.23.2
artifactDigest: "sha256:illustrative-only"
owner: finance-security
environment: production
lifecycleState: APPROVED
effectiveFrom: "2026-12-01T00:00:00+07:00"
effectiveUntil: null
sourceCommit: illustrative-commit-id
approvalRef: approval-2081
defaultEffect: DENY
~~~

**This YAML only illustrates metadata design**, not a standard config of any PBAC engine. Production setups must choose storage for source commits, signatures, effective windows, and approvals that protects integrity.

### 5.2. Hashes and signatures solve two distinct problems

- **Digest/hash:** verifies whether artifact bytes were altered.
- **Signature/trusted distribution source:** proves the artifact originated from an authorized pipeline/issuer using proper keys and trust processes.

A hash inside a file controlled by the same attacker **does not establish policy authenticity**. Protect the repository, CI/CD, registry, publish rights, and runtime loaders.

### 5.3. Never “hot-patch” versions silently

If a bug is spotted in revision 9, create **revision 10** (or an equivalent approved, audited change). Editing artifact 9 in place destroys the ability to reproduce past policy decisions.

## 6. Classifying policy changes by permission impact

| Change type | Example | Risk | Tests to emphasize |
| --- | --- | --- | --- |
| **Widen access** | Let `FinanceReader` also read `tenant-B` | Data exposure | Cross-tenant negative tests and approval |
| **Narrow access** | Require exact department match | Potential legitimate outage; must curb excess rights | DENY tests, rollout, fallback |
| **Add security block** | DENY suspended subjects | Needs rapid fleet-wide effect | Caches, old tokens, multi-PDP tests |
| **Change attribute source** | Department from IdP claim to HRIS | Possible mapping errors or staleness | Source, null, unknown tests |
| **Change rule precedence** | Explicit deny overrides allow | Alters many decisions | Regression/combining tests |
| **Change role meaning** | Admin newly includes export | Privilege creep | SoD, approval, access review |
| **Change obligations** | Require step-up prior to `role.grant` | Might be ignored by older PEPs | Contract compatibility |
| **Change schema** | Rename `tenant` to `tenantId` | Engine/PEP fails to read | Contract/version migration |
| **Change effective window** | Access only during shift hours | Clock-dependent decisions | Boundary/timezone tests |

**Never classify solely by lines changed.** Flipping one boolean operator can turn thousands of DENYs into PERMITs.

### 6.1. Pre-approval impact checks

Compare at least:

- **Who:** which identities, roles, groups, and service principals are affected?
- **What:** which actions, resources, tenants, and classifications?
- **When:** starting when and for how long?
- **Why:** are business approvals and authoritative source data present?
- **How:** which PDPs and PEPs must stay compatible?
- **Reversibility:** can a corrective policy ship without reviving banned old rights?

## 7. Policy bundles and version dependencies

Many systems deploy not single rules in isolation, but **policy bundles**: multiple policies, mappings, schemas, and data definitions packaged together.

Example:

~~~text
bundle finance-v9
  policy finance-invoice-read  revision 9
  policy finance-invoice-edit  revision 5
  policy finance-export       revision 12
  role-map finance-roles      revision 7
  schema attributes           version 2
  engine compatibility        runtime profile A
~~~

If a PDP updates `invoice-read` yet still runs an outdated `role-map`, outcomes can fail even when **policy revision 9** is reported correctly.

### 7.1. Bundle consistency

Systems should define how to **switch atomically** from bundle A to B on *each PDP* when supported. Avoid evaluating half of v8 rules with half of v9 rules when rules depend on one another.

In distributed environments, **atomic per PDP does not mean cluster-wide atomicity**. Instances switch versions at different times; rollout gates and monitoring are required.

### 7.2. Referencing dynamic data

A rule may stay fixed at one version while querying the **PIP** for continuously changing values like `employmentStatus` or `owner`.

Clearly state that **artifact version differs from attribute snapshot/version**. You can keep the policy bundle untouched and still get a new decision after a Leaver event because the PIP reads current state.

### 7.3. Defining compatibility

Renaming `subject.department` to `subject.orgUnit` can break older PDPs that don't understand the new field.

Maintain **contract tests** across PIP, PDP, and PEP. Test not just syntax, but also:

- Missing or null attributes.
- Renamed or retyped fields.
- Allow/deny policy combinations.
- Obligations unsupported by older PEPs.
- Coexisting application versions during rollout.

## 8. Policy effective timestamps

A policy often tracks multiple timestamps:

| Timestamp | Meaning |
| --- | --- |
| **createdAt** | Draft created |
| **approvedAt** | Exact content approved |
| **publishedAt** | Artifact published |
| **desiredActivationAt** | Scheduled time for system to begin using it |
| **loadedAt** | PDP downloaded/loaded artifact |
| **activatedAt** | PDP began evaluating artifact |
| **effectiveFrom/Until** | Business validity window for policy permissions |
| **decisionEvaluatedAt** | When a specific request was evaluated |
| **resourceCommittedAt** | When the action actually committed |
| **verifiedAt** | When monitoring confirmed actual state |

These timestamps **are not automatically equal**. A policy may be published today yet take business effect next month; or `desiredActivationAt` has passed while a remote PDP hasn't received the bundle.

### 8.1. Example of scheduled future policy

~~~text
2026-11-20  Policy revision 9 approved
2026-11-23  Policy bundle distributed to production
2026-11-30  All PDPs loaded, awaiting scheduled activation
2026-12-01  Policy takes business effect
2026-12-01  Telemetry confirms PDPs/PEPs using matching version
~~~

This timeline is hypothetical, not a guarantee of any specific engine.

If policies evaluate `now`, specify **timezone, clock skew tolerance, and time source**. Never trust browser-supplied timestamps to unlock access.

### 8.2. Effective time vs. deployment time

A loaded policy **is not necessarily active**. An active policy **does not prove** every resource's permissions have shifted as desired, due to caches, app-side entitlements, or already-issued tokens.

## 9. Safe policy rollout across multiple PDPs

In microservices clusters, rollouts usually proceed gradually.

~~~mermaid
sequenceDiagram
    autonumber
    participant PAP as PAP / Release Controller
    participant A as PDP East
    participant B as PDP West
    participant PEP as Application PEP
    participant OBS as Monitoring
    PAP->>A: Distribute bundle V9
    A-->>OBS: Loaded/active V9
    PAP->>B: Distribute bundle V9
    B-->>OBS: Still V8 due to connection fault
    PEP->>A: Evaluate sensitive action
    A-->>PEP: DENY; policy V9
    PEP->>B: Equivalent evaluation
    B-->>PEP: PERMIT; policy V8
    OBS-->>PAP: Version skew alert
    PAP->>B: Retry/remediate per runbook
    B-->>OBS: Active V9
~~~

**Version skew** occurs when instances run different versions. This is dangerous when V9 revokes a permission that V8 still allows.

### 9.1. Rollout strategies

- **Staging:** test policies and PEP obligations in a production-like environment.
- **Shadow evaluation:** compute new policy outcomes on traffic/test data **without enforcing new PERMITs**; compare diffs against current policies.
- **Canary:** apply the new version to a controlled subset of workloads/tenants/instances.
- **Progressive rollout:** expand scope after passing tests and telemetry checks.
- **Coordinated cutover:** synchronize activation timing when high-risk operations cannot tolerate version skew.
- **Stop-the-line:** pause rollout and remediate if unexpected PERMITs appear.

Canary **does not suit every security fix**: if a patch must DENY compromised accounts immediately, leaving most of the fleet on an older policy creates an exposure window. In such cases, use **emergency deny controls or control-plane blocks** with the necessary coverage.

### 9.2. Rollout coverage vs. enforcement coverage

- **Rollout coverage:** how many PDPs/PEPs have received or activated the version.
- **Enforcement coverage:** how many access paths actually route through proper checks.

100% of PDPs running V9 while one endpoint skips calling the PDP **is still insecure**. Monitor both.

## 10. Can a request dynamically pick its policy version?

**Never let users or clients pick a weaker policy version** via query string, header, or request body.

Unsafe example:

~~~text
POST /api/admin/role-grants
X-Policy-Version: 7

Backend applies policy v7 because the client asked for it,
while active policy v9 already forbade that permission.
~~~

Some systems have legitimate needs for **version pinning**, such as long-running legal workflows or historical audit replay, yet versions must be **issued and controlled by trusted systems**.

### 10.1. Cases where version pinning can be valid

- **Audit replay:** recompute old decisions for investigation **without executing live operations**.
- **Migration testing:** compare outcomes across two policies to detect discrepancies without granting access.
- **Long-running business workflows:** record conditions approved at initiation while explicitly defining which conditions must be re-checked.
- **Controlled canary:** routing governed by the release controller, never chosen arbitrarily by clients.

**Version pinning never grants authority to keep using a retired policy.** Sensitive commands being executed must satisfy active rules and current guards.

### 10.2. Principals and resources must be bound

A decision returned by the PDP must bind to the exact **subject, action, resource, tenant, and request context**. Never reuse a PERMIT from `invoice-412` for `invoice-413`, even under the same policy version.

## 11. What must the PEP do with the version in a decision?

The PEP does more than read `PERMIT` and proceed. It must guard the entire contract:

1. **Decision origin:** response came from a trusted PDP or an approved local engine.
2. **Integrity:** neither client nor untrusted proxy tampered with the decision.
3. **Scope:** matches actor, action, resource, tenant, and session/transaction.
4. **Policy version:** falls within the version set permitted by release/controller for this action.
5. **Obligations:** can step-up, auditing, data filtering, approvals, or rate/quotas be fulfilled?
6. **Freshness:** are JML data, roles, approvals, and policies sufficiently current?
7. **TOCTOU:** prior to commit, did version/resource/entitlement shift and invalidate the decision?
8. **Execution evidence:** did the operation execute, get blocked, or fail?

### 11.1. Version fails requirements

When a PDP returns a PERMIT from a version too stale relative to an emergency block, the PEP must **deny or demand re-evaluation against a valid version** per policy.

No universal PBAC mechanism guarantees **the exact same version on every node at every instant**. Where stronger consistency is mandatory, design **coordinated activation, revision guards, or central decision barriers** paired with safe fail-safe behavior.

### 11.2. Do not naively compare versions lexicographically

A string like `v9.10` fails lexicographical string comparison against `v9.9`. Some systems use commit hashes with no natural ordering. Use **registries or semantic metadata**: active sets, policy lineage, environments, and effective times.

## 12. Policy as Code example with version metadata

The example below is **illustrative DSL/YAML**, not standard syntax of any specific tool:

~~~yaml
policy:
  id: finance-invoice-read
  revision: 9
  schemaVersion: 2
  effect: PERMIT
  action: invoice.read
  subject:
    lifecycleStatus: ACTIVE
    entitlement: FINANCE_INVOICE_READ
  resource:
    tenant: equals-subject-tenant
    department: equals-subject-department
  conditions:
    identityProofingSatisfied: true
    securityBlocked: false
    withinEmploymentWindow: true
  obligations:
    - audit-decision-and-execution
  defaultEffect: DENY
release:
  bundleVersion: finance-bundle-2026-11-23-2
  environment: production
  owner: finance-security
  approvalRef: approval-2081
  effectiveFrom: "2026-12-01T00:00:00+07:00"
~~~

In real deployments:

- Keep **policy logic** and metadata under version control and review.
- Separate secrets/credentials from policy artifacts.
- Never trust `securityBlocked: false` if self-asserted by a client.
- Permit only when resources and actors come from trusted sources.
- Define `withinEmploymentWindow` per specific employment relationship.
- If an obligation cannot be enforced, the PEP must fail safely.

### 12.1. Comparing two revisions via test cases

~~~text
Case A:
  subject.lifecycleStatus = ACTIVE
  role = FinanceReader
  resource.tenant = same tenant
  securityBlocked = false
  result v8 = PERMIT
  result v9 = PERMIT

Case B:
  subject.lifecycleStatus = LEAVER
  role claim still FinanceReader
  resource.tenant = same tenant
  result v8 = PERMIT (rule missing Leaver block)
  result v9 = DENY

Case C:
  subject.lifecycleStatus = ACTIVE
  role = FinanceReader
  resource.tenant = other tenant
  result v8 = DENY
  result v9 = DENY
~~~

The v8/v9 outcomes are **hypothetical test examples**. Never infer that higher version numbers always handle Leaver properly; verify actual rules and data.

## 13. Versions and factors affecting decisions over time

To reproduce an outcome, treat authorization as a function:

~~~text
Decision = Evaluate(
  policyArtifact,
  actorIdentity,
  currentEntitlements,
  resourceSnapshot,
  environment,
  approvals,
  timestamps
)
~~~

When an audit says “policy v9 was used”, it must account for the remaining factors:

- **Identity:** issuer+sub/account link, `identityId`, `workerType`, and JML relationships.
- **Entitlements:** which roles were approved and when they were revoked.
- **Resource:** tenant, owner, classification, and revision.
- **Environment:** `auth_time`, ACR/AMR if required, risk context, timestamp.
- **Policy:** version/digest, decision source, rule combining, and obligations.
- **Execution:** whether the PEP actually enforced limits and executed.

A policy version **does not freeze dynamic data**. New Mover/Leaver events can change decisions as soon as the PIP updates, even while the PDP runs the exact same revision.

### 13.1. Decision snapshots for auditing

Avoid storing secrets or full personal profiles inside every decision record. Store **safely lookup-able references, reason codes, policy version, attribute version/freshness, and scoped input digests** with proper retention.

When exact reproducibility is needed, keep historical copies of **policy artifacts and key data** retrievable under access controls and retention policies.

## 14. Policy rollback: is reverting to an older version always safe?

**Rollback** generally means switching back to a prior policy artifact when a new release misbehaves. In authorization, this can **re-enable permissions intentionally revoked**, so rollbacks cannot be treated as harmless fixes.

Example:

~~~text
Revision 7: Admin permitted to export all data
Revision 8: Admin requires export approval and matching tenant
Revision 9: Parse bug causes some valid requests to receive DENY

Rollback 9 -> 7:
  Fixes availability yet accidentally reopens export-all.

Safer approach:
  Release revision 10 fixing the parse bug
  while preserving revision 8's security constraints.
~~~

### 14.1. Rollback is a risky change

Before reverting to an earlier version:

1. Identify **which rules will change**, including permission-widening effects.
2. Check **security denies/hotfixes** added after the older version.
3. Assess scope: affected tenants, user groups, apps, and resources.
4. Obtain approvals aligned with the risk of change.
5. Verify compatibility with current schemas and PEPs/PDPs.
6. Publish/record a **new rollout event** rather than altering artifact history.
7. Monitor live access and complete post-rollout reconciliation.

**An older artifact stays immutable, yet reactivating it is a new governance event** with its own owner, timestamp, and evidence.

### 14.2. Partial rollback and policy dependencies

If `policy-read` v9 depends on `role-map` v7, rolling back only `policy-read` to v8 while keeping `role-map` v7 can produce untested combinations. Account for **bundle dependencies** and test the exact version combination deployed.

### 14.3. When to fix-forward?

**Fix-forward** publishes a new revision fixing the bug while keeping essential security controls. It is typically appropriate when rolling back would reopen dangerous permissions or when schemas changed incompatibly.

There is no rule “always fix-forward” for every incident; decide based on operational impact and risk. However, **reopening unapproved access must never be the default action**.

## 15. Policy hotfixes and emergency access blocking

Some incidents cannot wait for routine rollouts:

- A service account or user account is suspected of compromise.
- An administrative privilege was mis-granted.
- A group of Leavers still holds valid access tokens and old roles.
- A tenant suffered data exposure due to a rule allowing cross-tenant access.
- A new policy accidentally dropped an approval requirement.

### 15.1. Emergency deny

Design a **security-block policy** or trusted control plane able to block subjects/resources independently of normal release trains. Example:

~~~text
IF subject.securityBlocked == TRUE
THEN DENY

IF tenant.securityIncidentLock == TRUE
   AND action.classification == SENSITIVE
THEN DENY
~~~

This is pseudocode. To block quickly, know **which PEPs actually check security blocks**, how fresh block data is, and whether any systems accept offline tokens without state checks.

### 15.2. Emergencies do not exempt auditing

Hotfixes still require:

- Authorized triggerer.
- Rationale and ticket/incident reference.
- Target, scope, and time bounds when appropriate.
- New version/digest or dedicated emergency-deny layer version.
- Coverage tracking and effectiveness checks.
- Post-incident review.

Never cite “emergency” to justify wiping logs, stealth-editing signed artifacts, or granting unbounded wildcard roles.

### 15.3. Fail-safe when version cannot be verified

If the PDP returns `PERMIT` yet the PEP cannot verify whether that policy version is still allowed, sensitive resources should **block or demand re-evaluation via a trusted path** per policy. Never downgrade to an older policy simply because the registry is unreachable.

## 16. Policies and Joiner–Mover–Leaver lifecycle states

Versioning only matters when tied to **current business rights**. In the IAM lifecycle, a person may still hold an account and authenticated session yet no longer hold entitlements from an old role.

### 16.1. Distinct sources

| Source/component | Role regarding permissions | How versioning relates |
| --- | --- | --- |
| **HRIS / contract source** | Employment relationship, status, `effectiveAt` | Event/relationship revisions differ from policy versions |
| **Identity registry / IGA** | Account links, approvals, desired access | Entitlement revisions, approval refs |
| **Directory / IdP** | Groups, authN, SSO, and claims | Data may lag via replication/sync |
| **SCIM / connectors** | Provision/deprovision target accounts/groups | Connector apply state differs from policy rollout |
| **PDP** | Evaluates rules over current context | Exact policy bundle revision |
| **PEP** | Blocks/enforces at API or resource | Needs current decision and obligations |
| **Reconciliation** | Compares desired vs. observed and tests effective access | Proves access post-version/JML shifts |

### 16.2. Which timestamp governs?

Suppose **Policy revision 9** went active at 08:00, while HRIS marks **Leaver `effectiveAt` 09:00**. At 08:30, policy-permitted actions may succeed; at 09:01, the exact same policy revision 9 must return **DENY** if the PIP reflects the expired relationship and policy requires ACTIVE.

Conversely, if the PIP hasn't synced the Leaver event, policy revision 9 can still yield a false PERMIT from stale attributes. Engineer both **policy freshness** and **identity/entitlement freshness**.

## 17. Joiner: which policy version applies to newcomers?

In **Joiner**, HRIS confirms the newcomer and start date, identity proofing binds the real person to the record, IdP/SSO issues login methods, IGA computes allowed roles, and SCIM/APIs create target accounts.

### 17.1. Is preboarding ACTIVE?

Not by default. An organization may have a preboarding-portal policy:

~~~text
PERMIT onboarding.documents.read IF
    relationship.status == PRE_HIRE
    AND identity.proofingComplete
    AND resource.scope == PREBOARDING
ELSE DENY
~~~

Once `effectiveAt` and verification conditions pass, active-worker policies grant broader business access. Never grant production rights early merely because an account was pre-provisioned.

### 17.2. Policy changes mid-Joiner

Suppose Joiner started under policy revision 7, yet before the start date, security publishes revision 8 adding an approval requirement.

- **Access required at execution time** must obey effective policies by design.
- An older Joiner workflow must not cite `revision=7` to bypass new requirements.
- Pending provisioning tasks need **version guards or re-evaluation**.
- If excess rights were provisioned prior to the new revision, IAM needs remediation and reconciliation.

**The workflow version that created an account does not dictate permissions allowed at usage time.**

### 17.3. Joiner checklist example

- Account linked via `identityId`, not email alone.
- Roles approved under active policies.
- `workerType`, department, manager, and `effectiveAt` attributes complete.
- Target SCIM/APIs applied accounts and entitlements.
- App PEPs use valid policy versions.
- No extra rights on targets; audits trace approvals and decisions.

## 18. Mover: policy version and stripping old permissions

**Mover** can alter department, role, legal entity, manager, or project while employment status stays ACTIVE.

Example:

~~~text
Before Mover:
  role = SupportReader
  policy v8 -> PERMIT support.ticket.read

After Mover:
  desiredRole = FinanceReader
  policy v9 -> DENY support.ticket.read
  policy v9 -> PERMIT finance.invoice.read if approved

However:
  old access token still has SupportReader
  SaaS role SupportReader not yet removed
  one PDP still runs v8
~~~

### 18.1. Three layers to track

1. **Desired access:** IGA recomputes per current role/job.
2. **Provisioned/observed entitlements:** whether groups/roles in directories, SaaS, or clouds were removed/granted accurately.
3. **Effective authorization:** whether APIs/PEPs still accept old permissions on live requests.

**A new policy version does not automatically strip roles stored in SaaS apps or active tokens.**

### 18.2. Race condition between Mover and rollout

If policy v9 alters how `department` maps while SCIM retains an old group, someone may gain wrong access. Safe migrations can:

- Run tests against representative user/role/resource snapshots.
- Sequence changes across **attribute sources, role mappings, and policy versions**.
- Block old access at PEPs during cutover windows.
- Re-check access post-rollout.
- Log and remediate **EXTRA_ACCESS**, rather than just checking whether jobs reported “success”.

### 18.3. Never use step-up to fix wrong roles

Completing strong passkey/MFA still must not allow Support access if the Support role has expired. **Step-up raises assurance; it never restores authorization.**

## 19. Leaver: a new policy alone is not enough while sessions and tokens persist

**Leaver** must cut off real access paths when employment/contracts expire.

A flow can look like:

~~~mermaid
flowchart TD
    HR["HRIS: Leaver effectiveAt"] --> IGA["IGA: desired access = revoke"]
    IGA --> IdP["IdP: disable/revoke per policy"]
    IGA --> SCIM["SCIM/API: disable and remove roles"]
    IGA --> Block["Security block / authorization control"]
    Block --> PEP["PEP API: current-state check"]
    IdP --> VERIFY["Reconciliation / audit"]
    SCIM --> VERIFY
    PEP --> VERIFY
    VERIFY --> Q{"Access paths in scope blocked?"}
    Q -->|"No"| E["Exception, owner, escalation"]
    Q -->|"Verified"| DONE["Close and store evidence"]
    E --> VERIFY
~~~

### 19.1. Policy version and local sessions are separate concerns

An app can run policy v9 yet still honor a **local session** created prior to Leaver, or tokens carrying old roles. If the PEP only verifies token cryptography without checking sufficiently fresh state, v9 may not take effect as expected.

Consider:

- Blocking new logins at the IdP.
- Revoking/limiting sessions and refresh tokens where platforms support it.
- SCIM/API deprovisioning of accounts and entitlements.
- PEP re-checking Leaver state on sensitive operations.
- Cache invalidation or global security-block denies.
- Reconciliation checking both target entitlements and key access paths.

### 19.2. Policy rollback after Leaver

If revision 9 added Leaver blocking, rolling back to revision 7 **can reopen access for departed employees**. This is why **rollback risk reviews**, hotfixes, and a separate emergency-deny layer are essential.

### 19.3. Multiple employment relationships

Someone may leave legal entity A while retaining a valid contract at B. PBAC must evaluate **which relationship authorizes the specific resource**, rather than applying a `TERMINATED` event from A to block all work at B unless policy requires it.

## 20. Service accounts and workload identities

Policy versioning also applies to **service accounts, bots, servers, CI/CD pipelines, managed identities, and workload principals**.

| Workload attribute | Example | Risk when policy changes |
| --- | --- | --- |
| **Owner** | `platform-team` | Previous owner Mover/Leaver left unhanded-off |
| **Purpose** | `deploy production` | New policy narrows repos/environments |
| **Audience** | `deployment-api` | Credentials used on wrong resources |
| **Scope** | `deployment.create` | Wildcard roles left in cloud |
| **Principal identity** | pipeline/repo/job subject | Claim/source trust changed |
| **Credential lifetime** | short-lived credential | Previously issued tokens still valid |
| **Environment** | `production` | Test project deploys if mapping errs |
| **Expiry** | project decommission date | Orphaned accounts post-project |

### 20.1. Workload federation differs from human SSO

A workload may use OIDC federation to obtain short-lived cloud credentials, yet that is **not an interactive employee login**. Workload authorization must validate **issuer, audience, subject/claims, environment, role, and owner** per control-plane support.

When policy v9 narrows deploy scope from org-wide to one project, verify:

- Which rules PDPs/PEPs and cloud IAM enforce.
- Remaining lifetimes of old credentials/tokens.
- Whether cloud roles were actually narrowed.
- Whether legacy pipelines have API bypass paths.
- That an owner holds accountability and audits exist.

### 20.2. Owner Mover/Leaver

Never delete a production-critical workload merely because its owner departed. **Strip personal privileges, transfer ownership, review secrets/trusts, verify access, and log audits.** Service principals have their own lifecycles.

## 21. Integrating IdP/SSO, RBAC/ABAC, and SCIM on policy changes

Policy versions can span multiple layers without replacing them.

### 21.1. Independent authentication and authorization

**IdP/SSO** authenticates and may issue claims/sessions. **PBAC** decides access per policy and context. A valid OIDC ID token does not prove a user still holds permission to operate.

Even an **access token** with the right audience/scope does not guarantee access to a **specific object**. APIs need PEPs to check resource, tenant, approvals, and current state.

### 21.2. RBAC and ABAC together

Example:

~~~text
PERMIT invoice.export IF
    subject.hasApprovedRole("FinanceExporter")
    AND subject.lifecycleStatus == ACTIVE
    AND subject.tenantId == resource.tenantId
    AND resource.classification <= subject.clearance
    AND session.assuranceSatisfies(policy.requiredAssurance)
    AND approval.isValidFor(resource.id)
ELSE DENY
~~~

**Policy revision 9** might add approval or tenant checks while the **FinanceExporter** role already existed. Determine whether rule changes require **migrating entitlements** or solely updating PDPs.

### 21.3. SCIM is provisioning, not policy distribution

SCIM manages users/groups in target systems per capability. It **does not distribute policy artifact v9 to every PDP**.

A policy change may require **SCIM to add/remove groups**, yet requires workflows linking policy releases with provisioning and reconciliation. Conversely, SCIM returning success does not prove local sessions/roles updated instantaneously.

### 21.4. Changing group/claim mappings

If policy v9 switches from `groups contains Finance` to `entitlements contains FinanceExporter`:

1. Identify authoritative claim/entitlement sources.
2. Ensure PIPs/connectors supply the exact data.
3. Test missing, delayed, duplicate, and cross-tenant data.
4. Never silently assume everyone in group `Finance` qualifies for `FinanceExporter`.
5. Audit impacted JIT or service accounts.
6. Reconcile permissions post-cutover.

## 22. Designing PEP version checks in Java

The **Java pseudocode** below illustrates **version-guard concepts**, not a complete SDK or copy-pasteable production code.

~~~java
// PSEUDOCODE: types/services named for illustration.
Decision authorizeSensitiveAction(
        AuthenticatedPrincipal principal,
        SensitiveAction action) {

    Identity identity = identities.readCurrent(principal.identityId());
    Resource resource = resources.loadTrusted(action.resourceId());

    if (!identity.isAllowedToUse(resource) || identity.securityBlocked()) {
        return Decision.deny("IDENTITY_OR_LIFECYCLE_BLOCKED");
    }

    // Never accept version from client requests.
    PolicyRequirement requirement = releaseController
        .requirementFor(action.type(), resource.environment());

    Decision decision = trustedPdp.evaluate(
        principal,
        action,
        resource,
        identity,
        trustedContext()
    );

    if (!requirement.accepts(decision.policyArtifactId(),
                             decision.policyDigest(),
                             decision.engineProfile())) {
        return Decision.deny("POLICY_VERSION_NOT_APPROVED");
    }

    if (!decision.isPermit() || !obligationsSatisfied(decision)) {
        return Decision.deny("POLICY_NOT_SATISFIED");
    }

    // Sensitive resources require re-checking at execution.
    if (!currentStateGuard.stillValid(
            identity.id(), resource.id(),
            identity.version(), resource.version(),
            decision.policyDigest())) {
        return Decision.deny("STATE_CHANGED_REEVALUATE");
    }

    return actions.executeIdempotentlyWithScope(principal, action, resource);
}
~~~

### 22.1. Limitations of this pseudocode

- `requirementFor` must come from a **trusted control plane**; if the release controller is stale, the guard may accept older releases.
- `Decision` must have its **integrity and scope verified** in remote-PDP architectures.
- Never check `policyDigest` while ignoring **entitlement and resource versions**.
- In the database, use transaction/versioning strategies to prevent race conditions between guards and commits.
- `obligationsSatisfied` must verify mandatory conditions rather than returning true by default.
- Never use a policy revision to elevate an actor's authority.

### 22.2. Spring Security configuration at the enforcement point

Example method-level authorization:

~~~java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
class InvoiceExportService {

    @PreAuthorize(
        "@pbacEnforcer.canExport(authentication, #invoiceId)"
    )
    public ExportResult exportInvoice(String invoiceId) {
        return doAuthorizedExport(invoiceId);
    }

    private ExportResult doAuthorizedExport(String invoiceId) {
        // Assumes repository reads within exact tenant/resource scope.
        // Production needs current-state guards, auditing, and transaction control.
        return new ExportResult();
    }
}
~~~

This snippet **assumes** corresponding `pbacEnforcer`, DTO, and business service beans; it is not a complete Java app. You must enable method security, account for self-invocation/proxy bypass per architecture, configure token/session authentication, and cover other APIs/background jobs.

**Never treat an annotation as proof of system-wide enforcement** if another call path can access data directly bypassing policies.

## 23. Testing policy versions

Testing **is not just checking whether a policy file parses**. Prove that a version change **produces the right decisions and that PEPs enforce them**.

### 23.1. Critical case matrix

| Case | Old policy | New policy | Expected once new version is active |
| --- | --- | --- | --- |
| ACTIVE FinanceReader, right tenant | PERMIT | PERMIT | PERMIT if all conditions hold |
| ACTIVE FinanceReader, wrong tenant | Might PERMIT due to bug | DENY | Block cross-tenant |
| Mover lost Support role | PERMIT on old claim | DENY | DENY even with old token |
| Leaver with lingering session | PERMIT if check missing | DENY | Block at PEP |
| Expired approval | PERMIT if expiry missing | DENY | Block operation |
| Service principal outside approved environment | Might PERMIT | DENY | Block API/cloud action |
| PIP fails to return employment status | Error/unknown | INDETERMINATE | PEP blocks sensitive execution |
| PDP-B holds old policy | PERMIT | PDP-A DENY | Alert on skew and guard |
| Rollback to broad-grant version | PERMIT | No longer approved | Block risky rollback |
| Session has step-up without entitlement | PERMIT if rule broken | DENY | Step-up never legitimizes missing access |
| New policy has obligation unsupported by old PEP | No obligation | Has obligation | Never drop obligation |

The old-policy outcomes are **hypothetical scenarios for constructing tests**, not claims that every prior version is buggy.

### 23.2. Test types needed

1. **Unit tests:** allow/deny rules, boundary conditions, tenant/role/resource.
2. **Regression/differential tests:** compare decisions across two revisions on the same data snapshot.
3. **Contract tests:** PIP fields/schemas, PDP outputs, PEP obligations.
4. **Integration tests:** real APIs/DBs blocked on DENY.
5. **Negative tests:** Leaver accounts, old Mover rights, stale tokens, tenant mismatches.
6. **Rollout tests:** version skew, nodes missing bundles, canaries, rollbacks.
7. **Fault tests:** PDP/PIP outages, timeouts, clock skew, corrupt bundles, signature mismatches.
8. **Concurrency tests:** policy/entitlement/resource shifting between decision and commit.
9. **Replay/idempotency tests:** prevent reusing old decisions/challenges for other resources.
10. **Audit tests:** verify `policyVersion`, artifact digest, decision, and execution outcomes.

### 23.3. Shadow evaluation must never become a shadow PERMIT

A new policy can run alongside the active policy to **compare** decisions. If the shadow policy returns broader PERMITs, never use those outputs to grant production access until reviewed and activated.

## 24. Auditing and decision reproducibility

An audit record should help answer:

- Which person or workload requested the action?
- Which specific resource/tenant?
- Which policy/bundle **revision and digest** applied?
- Which PDP/PEP instance handled it?
- What versions or freshness did identity, entitlements, and resource have?
- What was the decision; were obligations enforced?
- Was the action blocked, executed, or errored?
- Was the policy approved and active at that moment?

### 24.1. Illustrative event sample

~~~json
{
  "eventId": "authz-event-7742",
  "correlationId": "request-20261123-77",
  "principalType": "HUMAN",
  "identityRef": "person-1042",
  "action": "invoice.export",
  "resourceRef": "invoice-412",
  "tenantRef": "tenant-a",
  "policyId": "finance-invoice-export",
  "policyRevision": 9,
  "bundleVersion": "finance-bundle-2026.11.23.2",
  "artifactDigest": "sha256:illustrative-placeholder",
  "pdpInstance": "pdp-east-3",
  "identityVersion": 41,
  "resourceVersion": 12,
  "decision": "DENY",
  "reason": "ROLE_REVOKED",
  "enforcementOutcome": "BLOCKED",
  "evaluatedAt": "2026-11-23T10:15:00+07:00"
}
~~~

This is **illustrative data**, not a standard schema. Avoid logging full ID/access/refresh tokens, session cookies, OTPs, secrets, private keys, or excessive personal data.

### 24.2. Decision vs. execution

~~~text
Authentication: SUCCESS
Authorization PDP: DENY (policy revision 9)
PEP outcome: BLOCKED
Business operation: NOT_EXECUTED
~~~

And:

~~~text
Authentication: SUCCESS
Authorization PDP: PERMIT (policy revision 9)
PEP outcome: FAILED (database unavailable)
Business operation: NOT_EXECUTED
~~~

**PERMIT does not prove the transaction succeeded**; never collapse decision and execution into a single status.

### 24.3. Replaying historical decisions

To audit a past request, combine historical artifacts with snapshots of attributes/relationships and environment at that time. However, **replay is strictly for investigation or testing**, never to grant live access under a retired policy.

## 25. Reconciliation after policy changes

Once a new policy version goes active, check **desired vs. actual state**:

- Do employee roles/entitlements align with active policies and approvals?
- Have Movers' old permissions been removed from directories/SaaS?
- Do Leavers retain any accounts, tokens, sessions, or cloud permissions?
- Do workload principals hold proper scopes, owners, and expirations?
- Do all in-scope PDPs/PEPs run the approved version?
- Do PEPs genuinely DENY forbidden actions?
- Are there JIT apps or local roles outside SCIM/IGA?

### 25.1. Comparing three states

~~~text
DESIRED_POLICY
  Approved and effective policy version.

OBSERVED_POLICY
  Policy/bundle actually loaded and used by PDPs/PEPs.

EFFECTIVE_ACCESS
  Whether actual actions are accepted by APIs/resources.
~~~

These three states **are not identical**. An instance might hold the right policy while stale tokens/entitlements produce wrong PERMITs; or an older version might still run yet coincidentally deny one probe. Reconcile **policy convergence and effective permissions**.

### 25.2. Drift taxonomy

| Drift | Example | Remediation |
| --- | --- | --- |
| **POLICY_VERSION_DRIFT** | PDP-B runs v8, desired v9 | Inspect rollout/health, assess impact |
| **ENTITLEMENT_DRIFT** | Support role lingers in SaaS post-Mover | Remove entitlement, check source and approvals |
| **ATTRIBUTE_DRIFT** | IdP department claim differs from HRIS | Check sync/claim freshness |
| **ENFORCEMENT_GAP** | Export endpoint skips PDP | Fix PEP and test bypasses |
| **SESSION_RESIDUAL** | Leaver keeps accepted token/session | Revoke/TTL/current-state guard |
| **OWNER_GAP** | Workload lacks owner after handoff | Update ownership and review credentials |
| **AUDIT_GAP** | Version/decision not recorded | Fix observability and evidence retention |

**Never remediate automatically by re-granting from old policies when fresh source states are unclear.** When data disagrees, assign an owner, prioritize, and remediate by risk.

## 26. Operational metrics for policy versions

| Metric | Purpose | What to avoid |
| --- | --- | --- |
| **Active version coverage** | Ratio of PDPs/PEPs running the approved version | Measuring only “artifact downloaded” |
| **Version skew duration** | Duration instances run differing versions | Accepting unbounded skew |
| **Deployment-to-active latency** | Release time to active in target scope | Confusing publish time with activation |
| **Unauthorized PERMIT difference** | Cases where new vs. old widens access unexpectedly | Skipping diffs during canary |
| **Rollback security regressions** | Permissions reopened by rollbacks | Unreviewed automatic rollbacks |
| **Policy test coverage** | Coverage of rules, DENYs, tenants, JML, service identities | Counting total tests alone |
| **PIP/attribute staleness** | Age of attributes used in decisions | Assuming accurate policies suffice |
| **PEP enforcement gap count** | APIs/jobs failing to enforce rules | Checking only frontends |
| **Leaver access denial latency** | `effectiveAt` to PEP blocking access | Measuring only SCIM calls sent |
| **Mover extra access count** | Unremoved old permissions post-Mover | Counting only new roles granted |
| **Policy decision audit completeness** | Presence of version/digest/context/outcome | Dumping secrets into logs |
| **Workload owner coverage** | Non-human principals with owners/policies | Neglecting service identities |

Organizations must set targets based on **risk tier, resource class, and system capability**, never asserting one latency SLA across every policy engine.

## 27. Comprehensive scenario: finance policy evolution

An enterprise runs a Finance Portal using **OIDC SSO**, managing users/roles via **SCIM**, authorizing via **RBAC/ABAC**, and running distributed **PDPs** across two regions.

### 27.1. Day one: revision 7

Policy v7 lets `FinanceReader` read Finance documents in their assigned tenant yet omits `employmentStatus == ACTIVE`. A contractor whose contract ended retains a local session and risks using old permissions.

IAM flags the risk and opens a change request to fix the rule.

### 27.2. Review and release of revision 8

Revision 8 adds:

~~~text
AND relationship.status == ACTIVE
AND relationship.effectiveAt <= now
AND subject.tenantId == resource.tenantId
~~~

Resource owner and security approve the exact artifact/digest. Tests confirm ACTIVE `FinanceReader`s still read valid invoices, Leavers receive DENY, and cross-tenant reads fail.

### 27.3. Rollout hits version skew

PDP-East updated to v8, while PDP-West remained on v7 due to a distribution fault. The same departed contractor's session could get DENY in East yet PERMIT in West if PEPs lack version guards.

The release controller detects version skew, blocks sensitive operations lacking decisions from at least the minimum version, and repairs rollout. **Never declare done simply because CI/CD reports green.**

### 27.4. Mover swaps roles mid-rollout

Employee **Lan** moves from Finance to Operations. `FinanceReader` is removed in IGA, yet an old token claim still lists `FinanceReader` and one SaaS app hasn't processed SCIM.

PDP v8 must **read current entitlements and relationships** to deny Finance actions. Reconciliation tracks old SaaS roles, sessions/tokens, and checks export endpoints; the new version **does not automatically wipe local permissions**.

### 27.5. Wrong rollback prevented

A minor schema bug causes some valid requests to receive INDETERMINATE. Rolling straight back from v8 to v7 could reopen Leaver access. The team publishes **revision 9 fixing the schema** while keeping ACTIVE/tenant checks; the fix ships with audits and negative tests.

### 27.6. Incident closure

Closure evidence includes:

- Policy revision 9 with approval, artifact digest, and build provenance.
- All in-scope PDPs/PEPs running the valid version.
- Leavers and Movers properly receiving DENY at the API.
- SCIM/APIs and reconciliation confirming target entitlements.
- Audits logging decisions, versions, identity/attribute freshness, and enforcement outcomes.

**Lesson:** successful versioning proves **the policy was approved, deployed, actually used, and effective permissions match**.

## 28. Policy version deployment checklist

| Question | Required evidence |
| --- | --- |
| Policy ID stable and revisions never reused? | Registry / immutable artifacts |
| Policy bundle/schema/engine versions separated? | Metadata and compatibility contracts |
| Every artifact has digest or proper integrity protection? | Build/publish evidence |
| Owners, reviewers, and approvals bound to exact content? | Review records, change tickets |
| Lifecycle `draft→approved→active→retired` exists? | State transitions and audits |
| Desired/deployed/loaded/active versions defined? | Release controller and telemetry |
| `effectiveFrom`/timezone defined? | Policy activation/expiry contracts |
| Permission changes tested per action/resource/tenant? | Regression and negative tests |
| Shadow evaluation never grants live PERMITs? | Diff reports, rollout logs |
| Canaries bounded by risk? | Scope, stop conditions |
| Version guards present for sensitive permissions? | PEP checks, deny-on-stale tests |
| Clients prevented from picking older policies? | No untrusted version selectors |
| PIP attributes have clear sources and freshness? | HRIS/IGA/resource source contracts |
| TOCTOU and cache invalidation verified? | Resource/identity version guards |
| Multi-PDP version skew handled? | Version coverage, alerts |
| Rollbacks reviewed to prevent reopening old rights? | Security regression tests |
| Emergency denies have owners, audits, and coverage? | Runbooks, security-block proof |
| Joiner respects `effectiveAt` and approved roles? | JML tests, onboarding checks |
| Mover removes old roles and token caches? | Reconciliation, stale-token tests |
| Leaver lingering sessions blocked by PEPs? | End-to-end deny evidence |
| IdP/SSO/OIDC not mistaken for authorization? | Token contracts and resource checks |
| SCIM/API provisioning not confused with policy rollout? | Separate workflow evidence |
| Workload principals have owners, scopes, and versions? | Workload IAM inventory |
| Audit logs capture policyId/version/digest and outcome? | Correlation IDs, retention |
| PDP/PIP outages and INDETERMINATE tested? | Fault tests, fail-safe policies |
| Observed policy and effective access reconciled? | Dashboards, exception owners |

## 29. Common misconceptions

1. **“Policy version is just a note-taking number.”** It must bind to artifacts, approvals, validity, and deployment evidence.
2. **“Higher version number always means safer.”** Inspect contents and tests; a new revision can mis-grant access.
3. **“Published means every PDP is active.”** Verify loaded/active/observed telemetry.
4. **“Same policy version always yields identical decisions.”** Attributes, roles, resources, and timestamps can differ.
5. **“Clients may choose the policy version per request.”** That can be a bypass; version selection requires strict control.
6. **“Rolling back to v7 is definitely safe since it worked before.”** It may restore previously revoked privileges.
7. **“PDP on the right version means the API is secure.”** Any endpoint skipping the PEP bypasses controls.
8. **“Policy v9 blocks Leavers, so old sessions disappear automatically.”** You still need PEP current-state checks and session/token controls.
9. **“SCIM deactivated the user, so policy updates are done.”** SCIM and policy distribution are distinct.
10. **“IdP removed the group, so every token lost access.”** Tokens/sessions have their own lifecycles.
11. **“An artifact hash proves the publisher is authorized.”** Proper trust/signing and release governance are needed.
12. **“If the PDP is unreachable, use cached PERMITs forever.”** Apply risk-appropriate fail-safe handling.
13. **“Comparing strings `v9.10` and `v9.9` lexicographically works.”** Version ordering requires semantic schemas.
14. **“Shadow policy returned PERMIT, so we can allow access.”** Shadow mode is strictly for comparison.
15. **“Rehires automatically regain old identity permissions.”** Verify the person and recompute entitlements.
16. **“Workloads don't need policy versions since they aren't employees.”** Service identities must also be governed and audited.

## 30. Self-assessment questions

1. How do Policy ID, Policy version, and Policy bundle version differ?
2. Why should published artifacts be immutable and carry a content digest?
3. What roles do PAP, PDP, PIP, and PEP play in releasing versions?
4. Why is logging only `policyVersion=9` insufficient to replay a decision?
5. When v9 adds a security-block condition, what harm could rolling back to v7 cause?
6. Compare desired, deployed, loaded, active, and observed policy versions.
7. In what scenario can version skew between two PDPs leak data?
8. Why must a PEP never trust a client-sent `X-Policy-Version` header?
9. What contract tests are required when changing an attribute schema?
10. How do shadow evaluation and canary differ when assessing a new policy?
11. When HRIS emits Leaver, why doesn't a new policy automatically terminate tokens or SaaS sessions?
12. A Mover employee keeps a stale role cache. Which states beyond policy version should you inspect?
13. PIP fails to read employment status: how should policy engines and PEPs behave?
14. What is the difference between a policy artifact version and an entitlement version?
15. Describe ways to curb TOCTOU when access is revoked right before a transaction commits.
16. Why do workload identities need policy versions, owners, audiences, and credential expirations?
17. Compare fixing a policy incident via rollback vs. fix-forward.
18. Which audit fields prove a request was evaluated and blocked under the exact revision?
19. If the release controller reports 100% coverage yet an API still issues false PERMITs, which control layer may be missing?
20. Write three negative tests for a policy fixing cross-tenant access and residual Leaver permissions.

## 31. Key takeaways

**Policy versioning** in **PBAC** is the governance mechanism for tracking **a specific state of an authorization policy** so it can be approved, tested, distributed, traced, and investigated. Reliable versions require **stable IDs, immutable artifacts, content and origin verification, effective states, per-PDP/PEP version tracking, auditing, and differential revision testing**.

In IAM **Joiner–Mover–Leaver**, policy updates are only **one layer** of permission management: **HRIS/identity registries** establish subjects and relationships, **IdP/SSO** handles authentication, **SCIM/APIs** create/update/revoke accounts, **RBAC/ABAC/PBAC** decide permissions, **PEPs** enforce at resources, and **reconciliation** proves actual state. **New policies do not automatically revoke existing roles, tokens, sessions, or service privileges.** Safe designs manage **version skew, caches, hotfixes, rollbacks, mis-grants, and denial evidence** to eliminate residual access even before distributed systems fully converge.
