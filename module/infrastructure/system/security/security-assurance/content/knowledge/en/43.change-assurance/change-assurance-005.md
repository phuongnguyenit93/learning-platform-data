# Security regression: verifying changes do not weaken security assurances

## 1. What is security regression?

**Security regression** is the degradation of a security property, requirement, or control capability **that was previously satisfied or supported by evidence**, appearing after a change in source code, configuration, architecture, infrastructure, policy, data, personnel, or operational process. A regression can reintroduce a previously fixed vulnerability, open a new attack path, broaden permissions, disable logging, or render prior assurance evidence unrepresentative of the current system.

In the **Change assurance** chapter of the **SECURITY_SECURITY_ASSURANCE** module, detecting and preventing security regression is not merely "rerunning a few tests before merge." It is an **evidence-based** cycle linking **risk assessment → security objectives → security controls → changes → impact analysis → tests/evidence → deployment decision → monitoring → remediation**. Every security claim must state its conditions, timestamp, scope, baseline, and sufficiently reliable evidence.

For example: prior to upgrading `invoice-api`, the system denied access to tenant B's invoices when called by a tenant A user. After updating authentication middleware, `/invoice/{id}/download` skipped the tenant check when fetching files from object storage. Business tests stayed green because valid users could still download their invoices; only a **negative security regression test** with tenant A's token and tenant B's resource caught the unauthorized read access.

Regression can also occur with **zero application code changes**: an IAM policy edited outside IaC allows a service account into an additional production account; a collector loses permissions so audit events stop reaching SIEM; or a dependency upgrade stops enforcing a previously applied encryption safeguard.

**Core principle:** "No regression found in the tests that ran" **does not mean** "no regression exists." A security assurance statement must specify **what was verified, on which version/environment, over what timeframe, from which sources, and with what remaining limitations**.

### Learning objectives

After this lesson, learners can:

1. Distinguish security regression from functional regression, a new vulnerability, configuration drift, control degradation, and an assurance gap.
2. Build a **security baseline** containing security invariants, claims, asset scope, policy versions, and test evidence.
3. Perform change-impact analysis across risk, trust boundaries, data flows, IAM, dependencies, and control ownership.
4. Design positive/negative security regression tests, API authorization tests, cloud/IaC, logging, encryption, CI/CD, and failure-mode tests.
5. Build release gates with PASS/FAIL/UNKNOWN criteria and properly authorized emergency/bypass procedures.
6. Verify regressions pre-merge, post-build, pre-deploy, and in operations; handle canary, rollback, and retesting.
7. Manage evidence freshness, traceability, exceptions, findings, and remediation without falsifying verification outcomes.
8. Report security regression results as an assurance case with explicit scope and limitations.

## 2. Distinguishing types of changes and security degradations

Not every scan finding should be called a regression. Labels must reference **which baseline/claim previously held** and **which change event altered it**.

| Concept | Characteristics | Example | What must be proven |
| --- | --- | --- | --- |
| **Security regression** | A previously verified security condition is lost or weakened after a change | An API that blocked IDOR now returns cross-tenant data | Prior baseline, post-state, and change relationship |
| **New vulnerability** | Newly discovered flaw; no confirmed prior baseline | New service lacks resource authorization | Current finding and scope; don't automatically call it regression |
| **Reintroduced vulnerability** | Previously fixed bug brought back | Rollback contains code that had SQL injection | Prior fix evidence and failing test on new version |
| **Configuration drift** | Runtime state diverges from desired config/standard | Security group opened directly outside IaC | Desired state, effective state, and divergence time |
| **Control degradation** | Control still exists in name/config yet loses effectiveness | Alert rule fails to match new schema | Operational test or post-change source data |
| **Assurance gap** | Insufficient evidence to know if control still holds | Collector loses access in one account | Source health, coverage, and conclusion limits |
| **Functional regression** | Existing business feature stops working correctly | Payment fails after release | Functional tests; may or may not be a security issue |
| **Risk increase** | Consequences or exposure rise even with unchanged controls | Internal API exposed to Internet while policy stays unchanged | Threat/exposure reassessment and control coverage |

A single regression can cause both a **control failure** and an **assurance gap**. Changing a logging pipeline so critical events stop arriving both weakens detection and deprives the organization of evidence to assess other controls.

### 2.1. Four regression categories to prioritize

- **Preventive regression:** mechanisms blocking bad actions are removed or bypassed (authorization, MFA, encryption, network segmentation).
- **Detective regression:** events/alerts/collectors stop recording or detecting properly (audit logging, anomaly detection, integrity monitoring).
- **Corrective/recovery regression:** ability to revoke access, roll back, restore, fail over, or remediate is impaired.
- **Governance/assurance regression:** approval workflows, evidence collection, scope/ownership, test coverage, or exception gates are bypassed.

Security assurance must address all four. Running only SAST and DAST will miss many cloud-permission or DR regressions.

## 3. Baseline thinking: what was confirmed before the change?

A **security baseline** is a verified reference point: control states, security requirements, asset inventory, trust assumptions, and evidence for a specific version/environment/period. A baseline is not a static checklist sitting untouched in a wiki forever.

A useful baseline records:

| Component | Example |
| --- | --- |
| **Baseline ID/version** | `BL-INVOICE-PROD-2026-11-A` |
| **Security objective** | Tenant confidentiality, payment operation integrity, availability |
| **Requirement/control IDs** | `REQ-AUTHZ-01`, `CTL-TENANT-BOUNDARY`, `CTL-AUDIT-EXPORT` |
| **Claim/invariant** | "Every invoice read request must have server-verified tenant ownership" |
| **Scope** | `invoice-api`, `export-worker`, cloud accounts, regions, tenant classes |
| **Artifact/config** | Git commit, container digest, IaC version, IAM policy generation |
| **Test/evidence** | Test run IDs, negative test matrix, policy-check reports, runtime snapshots |
| **Quality/limitations** | Untested routes, incomplete test data, collector lag |
| **Observation/period** | `observed_at`, `test_run_at`, assessment period |
| **Assumptions** | Trusted IdP identities, complete inventory, deployment matches digest |
| **Owner/approval** | Control owner, reviewer, and review expiry |

### 3.1. Baseline differs from policy

**Policy** states what the organization requires; a **baseline** records control state or criteria in a scope compared against policy. An API with a policy requiring tenant isolation that has never passed negative tests cannot be declared "regressed from verified compliant" simply because the policy exists.

Record `BASELINE_UNKNOWN` if prior state is unknown. Discovering a post-release defect remains an important security issue, yet **never reconstruct an un-evidenced PASS history**.

### 3.2. Baselines are bound to versions

Test results for build `b-17` do not automatically support claims for `b-18`; main-branch IaC may not match a runtime modified out-of-band. When describing regressions, separate:

- **Approved baseline**: approved state/criteria.
- **Observed baseline**: actual state recorded prior to the change.
- **Target baseline**: state the change intends to achieve.
- **Post-change observed state**: actual state after rollout.

Comparisons must use **the same target and measurement definitions**. If the scan tool or scope changes, a shift in finding counts does not necessarily reflect security degradation.

## 4. Security invariants: stating what must never break

A **security invariant** is a mandatory condition preserved across relevant versions or state transitions. It provides the foundation for intentional regression testing.

| Category | Illustrative security invariant | Verification evidence |
| --- | --- | --- |
| **Authentication** | Admin interactive paths must require valid identity and authentication per policy | Negative authn tests, IdP policy, session audits |
| **Authorization** | Tenant A actor cannot read/modify tenant B resources | Cross-tenant negative tests across all in-scope routes |
| **Least privilege** | Service identity holds only required effective permissions | IAM policy diff, permission simulation/tests |
| **Data protection** | Secrets never appear in responses/logs; data is protected per classification | Secret scans, response/log tests, encryption configs |
| **Integrity** | Config/payment state changes occur only by authorized actors with an audit trail | Negative writes, approvals, event verification |
| **Logging/detection** | In-scope privileged action events reach collectors and alert accurately | End-to-end synthetic events, last-seen/lag |
| **Availability/recovery** | Restore with new keys/configs meets approved criteria | Restore exercises, consistency and access checks |
| **Supply chain** | Release builds reference exact reviewed source, dependencies, and artifacts | Provenance, image digests, scan runs |
| **Change governance** | Protected changes require proper review, checks, and deploy privileges | CI branch policies, approval records, deployment audits |

Do not write vague invariants like "the system is secure." Good examples specify **actor, action, resource, environment, conditions, and expected result**.

### 4.1. Invariants support both negative and positive tests

For tenant isolation:

- **Positive:** tenant A token reads authorized invoice A → returns exact permitted data.
- **Negative:** tenant A token reads invoice B → denied without leaking data in responses, caches, file downloads, or side effects.
- **Alternative-path:** service tokens or admin support calling alternate routes still enforce boundaries and auditing?
- **Failure-mode:** when IdP/authorization service is unavailable, does it fail open or accidentally bypass?

Positive tests prove legitimate functionality works; negative tests verify conditions that **must not happen**. Both are needed so "blocking every request" does not earn a security PASS.

## 5. Change surface: not just Git diffs

A change can occur in any part of the system:

| Change surface | Examples | Regression risk |
| --- | --- | --- |
| **Application code** | Middleware, API handlers, caching, background jobs | Authz bypass, response leakage, missing audits |
| **Library/dependency** | Framework, serializer, crypto provider upgrades | Changed defaults, auth flows, TLS, or signature checks |
| **Configuration/feature flag** | Enabling exports, loosening rate limits, disabling logging | Expands attack surface, introduces drift |
| **Infrastructure/IaC** | Security groups, Kubernetes RBAC, admission policies | Public exposure, privilege escalation |
| **IAM/identity** | Role bindings, token claims, IdP policies | Over-broad access, MFA bypass |
| **Data/schema** | Migrations, tenant ID mappings, indexes | Cross-tenant leakage, wrong ownership |
| **Secrets/keys** | Rotating KMS/keys, policy edits | Breaks backup decryption, overly broad key usage |
| **CI/CD/build** | Changing runners, signing keys, pipeline gates | Skipped scans, deploying unchecked artifacts |
| **Logging/observability** | Event schemas, routing, retention | Silent monitoring gaps |
| **Network/service mesh** | Proxies, ingress, mTLS, DNS | Traffic skips policy, wrong service identity |
| **Vendor/subprocessor** | New APIs, new permissions, new data | Shared-responsibility and evidence scope shift |
| **Process/personnel** | Changing approvers, on-call, emergency paths | SoD/approval gaps, incident delays |
| **Recovery/BCDR** | Changing replication, storage, regions | RTO/RPO or restore no longer evidenced |

### 5.1. Dependency changes are real changes

Even if application code is untouched, updating a base image's CA trust store or TLS library can cause legacy clients to fall back to unsafe workarounds that skip verification. If a vendor alters data flows or subprocessors, prior assurance evidence may no longer cover the new scope.

Organizations must link **software/infra inventory, dependency graphs, deployment metadata, and change events**; pulling only commits from app repositories misses major regression vectors.

## 6. Risk-based change-impact analysis

**Change-impact analysis** determines which security claims, controls, assets, attack paths, and evidence a change may affect, guiding test and approval selection. Not every change needs a full penetration test, yet **never skip testing simply because few lines changed**.

### 6.1. Six-step workflow

1. **Identify the change:** scope, cause, change type, tickets, components, deploy targets, and rollback constraints.
2. **Map assets/dependencies:** users, tenants, data classes, service identities, cloud accounts, regions, external APIs.
3. **Map security claims:** related policies, standards, threats, invariants, controls, and remediated findings.
4. **Analyze attack-path delta:** new paths, new privileges, new trust boundaries, where data goes, and altered failure behavior?
5. **Define verification plan:** mandatory tests, evidence sources, environments, owners, expected failures, and risk thresholds.
6. **Release decision:** based on results, limitations, authorized exceptions/waivers, monitoring, and recovery readiness.

### 6.2. Example risk-driven test selection

| Change | Likely affected claims | Prioritized tests and evidence |
| --- | --- | --- |
| Edit auth middleware | Authentication, resource authorization | Positive/negative API matrix, bypass, sessions, production mapping |
| Add export endpoint | Tenant isolation, data minimization, logging | Inventory delta, cross-tenant read, file ACL, audit events |
| Edit `worker` IAM role | Least privilege, secrets, audit | Effective permissions diff, deny cases, cloud events |
| Add production region | Logging, encryption, privacy, DR | Region inventory, KMS, log pipeline, restore path |
| Swap serializer | Data confidentiality, validation | Response filtering, PII leakage, untrusted input tests |
| Edit CI gate | Build integrity, code review | Bypass tests, protected branches, provenance, signing |
| Upgrade PostgreSQL | Access controls, backups, encryption | Roles/extension config, restore, data integrity |
| Change vendor API | Third-party scope, data handling | Auth scope, contract controls, subprocessor/change review |

**Change size is not a risk score.** A one-line change from `deny` to `allow` on a trust boundary can be far graver than 1,000 lines of UI refactoring.

### 6.3. Risk tiers are only a routing mechanism

Organizations may classify low/medium/high-risk changes to scale verification intensity, provided **hard triggers** exist for changes affecting admin access, tenant isolation, encryption keys, public exposure, CI/CD trust, audit logging, and data recoverability.

Each tier requires minimum checks, reviewers, and rules if the test pipeline is unavailable. Never set `LOW_RISK` merely to ship faster.

## 7. Traceability: which claims and evidence does the change impact?

A security assurance program does not stop at "ran the test suite." It requires a **traceability graph** linking changes, risks, requirements, controls, tests, evidence, and decisions.

```mermaid
flowchart TD
    CH["Change CH-102: auth middleware + export endpoint"] --> IM["Impact analysis: new route, token, tenant boundary"]
    IM --> R["Risk: cross-tenant data exposure"]
    R --> REQ["Requirement: server-side tenant authorization"]
    REQ --> CTL["Control: resource owner check + deny-by-default"]
    CTL --> CL["Claim: all scoped routes preserve tenant isolation"]
    CL --> T1["Negative API/IDOR tests"]
    CL --> T2["IAM effective permission tests"]
    CL --> T3["Audit event end-to-end"]
    T1 --> EV["Versioned evidence + build + scope"]
    T2 --> EV
    T3 --> EV
    EV --> DEC{"Release criteria met?"}
    DEC -- "YES" --> POST["Canary + runtime verification"]
    DEC -- "NO/UNKNOWN" --> FIND["Finding / gate failure / risk decision"]
    POST --> CL
    FIND --> FIX["Remediation + retest"]
    FIX --> EV
```

A top-level claim may depend on several subclaims: complete inventory, accurate enforcement, runtime matching tested artifacts, active detection, and fresh evidence reflecting current state. If a claim depends on `export-worker` yet CI lacks tests for the export path, `CI_PASSED` proves only **the suite ran**, not tenant isolation.

### 7.1. Coverage must reflect requirements and population

Answer:

- How many routes, identities, resources, and accounts/regions **must** be verified?
- Which tests ran, and are there skipped/disabled tests?
- Are there negative tests for privileged/service paths?
- Do results match the actual deployed artifact?
- How are new routes lacking owners/tests categorized?

**Never treat executed passing tests as the entire denominator** when skipped tests or undiscovered assets exist.

## 8. Test pyramid for security regression

Effective security regression testing typically layers multiple tiers. No single layer covers all failure modes.

| Layer | Target | Relative speed | Examples | Limitations |
| --- | --- | --- | --- | --- |
| **Static/rule checks** | Code, configuration, dependencies, IaC | Usually fast | SAST, secret scans, policy-as-code | Does not prove runtime effectiveness |
| **Unit/security properties** | Function/component logic | Fast | `canReadInvoice(actor,resource)` denies cross-tenant | Mocking can hide real behavior |
| **Component/integration** | Middleware, DB, gateway, IdP | Moderate | Token/role + API + DB access | Test environments/fixtures may differ from production |
| **Contract/schema** | API/event semantics, downstream consumers | Moderate | Audit event must include tenant/resource/actor IDs | Valid schema does not guarantee event completeness |
| **End-to-end/abuse** | Business flows and attack paths | Slower | Cross-tenant export, privilege escalation | Cannot test every combination |
| **Infrastructure/policy** | IAM, K8s, network, KMS, CI/CD | Varies by scope | Effective state, deny paths, drift | IaC PASS does not prove runtime |
| **Post-deploy monitoring** | Production runtime/changes/telemetry | Continuous or periodic | Synthetic transactions, log health, policy drift | Has latency and false negatives |
| **Independent assessment** | Pentest, targeted review, audit | Planned/risk-based | Attack chains, design validation | Covers only a point in time, method, and scope |

Select layers by **claim type and risk**, not speed alone. Changing a KMS encryption policy can pass SAST untouched; changing resource-level authorization demands negative E2E tests and runtime/IAM mapping.

### 8.1. Reducing duplication without reducing assurance

Running many tests at the same layer can still miss an exploit path. Better practice:

- Unit/property tests cover permission matrices and boundary conditions.
- Integration tests verify realistic interactions with IdP/DB/caches.
- E2E tests focus on critical attack paths and gaps unit tests cannot see.
- Runtime checks catch post-deploy drift and operational failure modes.

**Impact-driven test selection** supplements—rather than replaces—mandatory invariant tests required on every relevant release.

## 9. Designing negative tests: "must not happen" must be measurable

Security regressions often slip through because functional tests confirm only that authorized operations work. The harder part is modeling what **must be denied**.

### 9.1. Actor–action–resource matrix

| Actor/identity | Action | Resource | Expected | Why |
| --- | --- | --- | --- | --- |
| Tenant A member | Read authorized invoice A | Tenant A invoice | ALLOW | Positive control |
| Tenant A member | Read invoice B | Tenant B invoice | DENY | Tenant isolation |
| Tenant A member | Modify invoice B | Tenant B invoice | DENY with zero side effects | Integrity boundary |
| Tenant A support agent | Export out-of-scope data | Tenant B export | DENY | Role does not cross tenants |
| Service worker A | Read invoice for right job/tenant | Tenant A invoice | ALLOW within scope | Workload identity |
| Service worker A | Read tenant B invoice | Tenant B invoice | DENY | No bypass via service identity |
| Revoked user | Access with revoked session/token | Protected API | DENY per session policy | Revocation |
| Anonymous client | Call privileged endpoint | Admin resource | DENY | Authentication |
| Emergency admin | Act outside approved window | Restricted resource | DENY/alert per rules | Break-glass control |

Checking only HTTP `403` can miss leaked data in response bodies, token-bearing redirects, cached prior files, or database mutations. Inspect **response content, authorization decisions, side effects, object storage links, and audit events** per acceptance criteria.

### 9.2. Critical boundary cases

- Numeric IDs vs. UUIDs; predictable vs. unpredictable resource IDs.
- GET vs. bulk/list/export, pagination, search/filters, async workers, and webhooks.
- Cache keys, CDN/object storage URLs, and signed URLs with TTLs.
- User identities, service identities, admin/support, break-glass, and integration tokens.
- Previously authorized operations right after privilege revocation.
- Tenant transfers, shared organizations, project memberships, and account merges.
- Concurrent requests, stale session/permission caches, and retries.
- Feature flags on/off, canary cohorts, rollbacks, and version compatibility.

A single failing cross-tenant read test is a **critical control-failure signal**, never to be dismissed because 99 other negative tests passed.

### 9.3. Tests must use authentic identities

A client-supplied `X-Tenant-ID: B` header does not necessarily represent true identity. Tests must exercise the trust boundary: IdP tokens/claims, where tenant context comes from, where resource ownership is validated, and which fields a client can control.

Use synthetic data, test tenants, and authorized test accounts; never attempt to read real customer data outside authorized scope.

## 10. Property-based and metamorphic tests

With many actor/resource pairs, writing manual examples one by one easily leaves gaps. **Property-based testing** generates inputs satisfying constraints; **metamorphic testing** checks output relationships when varying one factor.

### 10.1. Authorization property example

Suppose `canRead(actor, invoice)` requires valid permissions **and** tenant ownership. Property:

> For any actor without cross-tenant authorization and any invoice outside the actor's authorized scope, `canRead(actor, invoice)` must return `false`.

A test can generate actors, roles, tenant IDs, and invoice owners across boundary conditions. Generators must preserve business semantics; nonsensical inputs or single-tenant fixtures create false coverage.

### 10.2. Metamorphic test example

Take a valid request `r` reading invoice A in tenant A. Replace **only the resource ID** with a structurally identical invoice belonging to tenant B, keeping actor/token constant. The expected outcome flips from ALLOW to DENY, leaking no tenant B data and creating no side effects.

Other useful relationships:

- Revoking an actor's role ⇒ operations relying on that role are no longer allowed.
- Narrowing token scope ⇒ effective permissions must never expand.
- Enabling a feature flag for tenant cohort A ⇒ must not grant extra permissions to tenant B.
- Adding a new tenant ⇒ APIs/controls enforce isolation automatically rather than defaulting to allow.
- Log source failure ⇒ dashboards must not display "zero anomalies" as if data were complete.

Property tests **supplement**—never replace—real evaluations against runtime, networking, IdP, and the deployed artifact version.

## 11. Static/security scanning: interpreting results accurately

SAST, dependency scanning, IaC scans, and secret scans yield quick signals after a change. Yet scan reports support claims only within what the scanner actually analyzed.

| Technique | What does it find? | Regression risks commonly missed |
| --- | --- | --- |
| **SAST** | Data-flow patterns and coding flaws per ruleset | Business authorization logic, runtime policies, unknown routes |
| **SCA/dependency** | Components/dependencies and related vulnerability advisories | Reachability, config/runtime effects, unseen private deps |
| **Secret scanning** | Token/key patterns in source/artifacts | Secrets in runtime, logs, memory, or unscanned git history |
| **IaC scan** | Intended configuration pre-deploy | Console drift and post-deploy effective permissions |
| **Container/image scan** | OS/packages inside scanned artifact | Re-pointed tags, deployed artifact differs from scanned digest |
| **DAST** | Exploitable behavior across tested targets and inputs | Uncrawled paths, authenticated flows, service-to-service |
| **Policy-as-code** | Evaluates conditions encoded as rules | Flawed rule semantics or incomplete scope |

### 11.1. Scanner updates can change numbers without control changes

If SAST reports more findings after a ruleset upgrade, that may reflect **improved detection**, not a code regression. Conversely, fewer findings after disabling rules or narrowing scanned files do not prove better security.

For comparability, record `scanner_version`, `rule_pack_version`, `config`, `source/build digest`, `scope`, `suppression/exclusion`, and `run_id`.

### 11.2. Regressions in vulnerability fixes

When fixing a vulnerability, save a **regression test** reproducing the flaw in an authorized environment and confirming the fix blocks it. That test should join the suite for related changes.

A bug ticket marked `fixed=true` lacking a reproducer test or deployment trace risks reintroducing the flaw. Link test IDs to findings, CVEs/weaknesses where applicable, affected artifacts, and acceptance criteria.

## 12. Infrastructure, IAM, and configuration regression

Infrastructure edits can weaken controls even when application code stays untouched. Compare **desired state** against **effective state**, and monitor manual out-of-pipeline edits.

### 12.1. Protection matrix

| Control surface | Security invariant | Post-change verification |
| --- | --- | --- |
| Cloud storage | No public write outside approved policies | Effective ACL/policy and negative access |
| Security groups/network | Management ports not public | IaC checks + in-scope runtime network/path tests |
| IAM | Service roles lack unneeded actions/resources | Role diff, permission simulation, approval links |
| Kubernetes RBAC | Service accounts cannot read secrets outside namespace/scope | RBAC evaluation, negative tests |
| Admission controls | Block images failing signing/policy | Policy version and controlled negative deploy |
| Secrets/KMS | Key access follows least privilege; rotation preserves restore | Key policy tests, decrypt/restore exercises |
| Cloud audit | Required events enabled and delivered to store | Synthetic events, source heartbeats, retention |
| CI/CD deploy credentials | Runners deploy only to right environments | Token scope and protected-environment tests |

### 12.2. Caution with IAM "Allow" and "Deny"

Inspecting only policy diff statements may misrepresent **effective permissions** when access stems from multiple roles, boundaries, resource policies, SCPs/organization policies, or identity federation. Evaluate using the platform's actual authorization model.

If a new rule adds an Allow while an effective Deny blocks it, the report must state **effective risk** rather than judging purely by `Allow` counts. Conversely, one passing test path does not prove every resource/identity class was verified.

### 12.3. Runtime drift after IaC PASS

CI passes a security group, yet an admin edits it directly after deployment. Therefore:

- Reconcile desired vs. actual state with timestamps.
- Capture change events and owners/approvals.
- Configure drift alerts shielded from collector permission loss.
- Check whether asset inventory covers new accounts/regions.
- Link findings to sources and trigger revalidation.

**`UNKNOWN` status matters:** losing read access to a cloud account must never turn into `PASS` simply because the scanner saw no violations.

## 13. Logging and detection regression

Changes to event schemas, parsers, correlation rules, queues, retention, or access permissions can erode detection coverage with zero visible application errors.

### 13.1. Regression test for audit events

Pick a critical action (e.g., production role grant) and verify the full path:

1. Generate a uniquely tagged test event within authorized scope.
2. Confirm the producer emits the event with accurate actor, action, target, tenant, and timestamp.
3. Confirm the collector ingests the event with valid schema/version.
4. Confirm the event arrives in the store and is queryable within expected latency.
5. Confirm the detection rule matches when conditions hold.
6. Confirm alerts deliver to the right channel/on-call.
7. Confirm collector permission loss or source outage raises a **health alert**.
8. Record test run, source, timestamp, end-to-end latency, and limitations.

### 13.2. Three independent checks

| Check | Question |
| --- | --- |
| **Source health** | Are events arriving from every monitored source? |
| **Data/schema correctness** | Do events still carry accurate fields/meaning post-change? |
| **Detection effectiveness** | Does the rule actually fire on test scenarios? |

A stored event missing `tenant_id` can fail cross-tenant investigations. A rule passing replay does not guarantee live production events reach the right queue. And "no alerts" does not mean safe if a source outage went undetected.

### 13.3. Coverage over time

For the claim "audit logging operated throughout the period," one synthetic event at 10:00 offers only partial support. Assess log continuity, late events, ingestion gaps, retention, and every in-scope account/region. Unbackfillable gaps must be disclosed as limitations.

## 14. Encryption, keys, privacy, and data regression

Code and infrastructure changes can quietly break data security properties unless tested explicitly.

| Change | Failure mode | Verification evidence |
| --- | --- | --- |
| Edit KMS key policy | Workers fail to decrypt backups or unauthorized users can decrypt | Key access tests and restore |
| Rotate encryption key | App cannot read old data; old key permissions exposed | Read/write/rotation/rollback tests |
| Edit serializer/API response | Exposes PII or previously hidden fields | Response schema/field authorization tests |
| Alter database schema | Tenant filter dropped on new query | Cross-tenant negative data-access tests |
| Alter caching/CDN | Tenant A cached response served to tenant B | Cache key isolation, invalidation tests |
| Enable export feature | Data leaves original purpose boundaries | Data-flow review, scope/access/retention |
| Move region/vendor | Privacy/contract scope and access change | Data inventory, contract obligations review |
| Edit retention pipeline | Data not deleted on schedule or deleted early | Retention lifecycle and deletion verification |

### 14.1. Encryption does not replace authorization

If an API returns tenant B's invoice to tenant A, database "encryption at rest" does not mitigate the flaw. Regression tests must target the real security objective: **data is accessible only to authorized actors**, not merely "bytes encrypted on disk."

### 14.2. Backup and rollback key dependencies

An application rollback may fail to read data after migrations/key rotations; an old restore test does not prove recovery works under a new KMS policy. Test recovery against current **keys, versions, IAM permissions, schemas, retention, and RTO/RPO objectives**.

## 15. Supply-chain and dependency regression

Security regressions arise when builds pull altered dependencies, plugins, or runners:

- Library upgrades alter default authorization, validation, TLS, or redirect behavior.
- Build images pull new packages carrying vulnerabilities absent in prior builds.
- CI actions/plugins update and gain overly broad secret access.
- Base images or package registry mirrors change provenance.
- Scanned artifact differs from deployed artifact due to mutable tags.
- SBOM omits generated/runtime dependencies.
- Signing/provenance enforcement shifts from mandatory to optional.

### 15.1. Evidence to link

| Evidence | Purpose |
| --- | --- |
| Source revision/commit + protected branch | Identifies code and review process |
| Lockfile/dependency resolution | Records exact dependency versions used |
| Build provenance + toolchain version | Traces who/what built the artifact |
| Artifact digest | Binds tests, scans, signatures, and deployments to the exact bytes |
| SBOM if used | Lists identified components |
| SCA/image scan results | Shows findings by rule, scope, and time |
| Signature/verifier output | Confirms artifact and trust policy enforcement |
| Deployment event + runtime digest | Confirms the exact artifact reached the target environment |

**Never infer from "green pipeline" that provenance is automatically valid.** If a release gate is disabled or a runner alters trust policies, the pipeline may report success without checking security invariants.

## 16. Release gates: deciding from evidence, not just a green icon

A **release gate** governs whether a change advances to the next environment or user segment. Security gates should inspect test outcomes, scope, evidence provenance, and exception status—not merely whether a build job exited cleanly.

### 16.1. Common gate conditions

- Mandatory tests for relevant security invariants **ran** and met criteria.
- Zero unresolved verified critical failures per policy.
- SAST/SCA/IaC/secret scans ran on the exact artifact with approved rule scopes.
- Scan and runtime evidence have acceptable provenance, version, and freshness.
- No mandatory `SKIP`, `ERROR`, or `UNKNOWN` tests silently converted to PASS.
- Endpoints/tenants/assets scope is complete; new changes have owners and tests.
- Deployment, rollback/roll-forward plans, observability, and on-call are ready.
- Exceptions, where allowed, are **properly authorized with conditions/expiry and violate no hard stops**.

### 16.2. Gate status table

| Outcome | Meaning | Action |
| --- | --- | --- |
| `PASS` | Verified conditions met within scope | May proceed per change policy |
| `FAIL` | Tests/evidence directly show criteria unmet | Block or handle via controlled emergency policy |
| `UNKNOWN` | Missing coverage, source, or test results | Do not auto-allow; investigate/collect |
| `INCONCLUSIVE` | Tests ran yet cannot support a conclusion | Review and rerun/change method |
| `SKIPPED_APPROVED` | Test waived with clear scope/expiry/authority | Keep marked as exception; do not turn into PASS |
| `STALE` | Pre-change evidence no longer representative | Revalidate for current change |
| `ERROR` | Test infrastructure/tool failed | Fix pipeline; never record security PASS |

**Gate pass** is a necessary condition under deployment policy; it **does not guarantee absolute safety**. Production runtime can still shift, making post-change verification crucial.

### 16.3. Avoid "fail-open on pipeline error"

If a scanner hits a quota limit or the artifact store is temporarily unreachable, never auto-mark the scan PASS. For high-risk systems, block deployment; for emergencies, use an authorized fallback with bounds and retrospective verification.

A controlled emergency mechanism is fundamentally different from "turning off the gate if it runs too slowly."

## 17. Policy-as-code and test orchestration examples

The following examples are **YAML pseudocode for internal workflows**, not drop-in configurations for a specific CI/CD vendor.

```yaml
security_regression_gate:
  change_id: CH-102
  target_environment: production
  required_claims:
    - claim_id: CL-TENANT-READ-01
      controls: [CT-AUTHZ-01, CT-LOG-01]
      required_tests:
        - T-AUTHZ-CROSS-TENANT-READ
        - T-AUTHZ-EXPORT-DOWNLOAD
        - T-LOG-EXPORT-E2E
      required_scope:
        services: [invoice-api, export-worker]
        identity_classes: [customer-user, service-worker]
      invalidates_on:
        - api_route_changed
        - authorization_policy_changed
        - service_identity_changed
    - claim_id: CL-CLOUD-IAM-02
      controls: [CT-IAM-PRIV]
      required_tests:
        - T-IAM-EFFECTIVE-PERMISSIONS
  evidence_policy:
    require_build_digest_match: true
    require_complete_test_matrix: true
    reject_unknown_source_health: true
    record_skipped_tests: true
  failure_policy:
    verified_security_failure: BLOCK
    required_test_missing: BLOCK_AND_INVESTIGATE
    evidence_stale: REVALIDATE
    test_infrastructure_error: HOLD_OR_APPROVED_EMERGENCY_PATH
  exception_policy:
    require_authorized_approval: true
    require_expiry: true
    require_scope_and_conditions: true
    hard_stop_categories:
      - confirmed_cross_tenant_data_exposure
```

`hard_stop_categories` is an **enterprise policy illustration**. Actual prohibitions, authorities, and conditions must be approved by the organization considering applicable obligations. Never assume all vulnerabilities are handled identically or that every workflow allows waivers.

### 17.1. Gate evaluation pseudocode

```text
function evaluateChange(change, claims, evidenceSet, policy):
    impact = computeImpact(change, inventory, dependencies, policy)

    for claim in impact.requiredClaims:
        expected = requiredTestsAndControls(claim, impact)
        actual = selectEvidence(evidenceSet, claim, change.targetDigest)

        if not scopeAndPopulationComplete(expected, actual):
            return BLOCK("MISSING_REQUIRED_COVERAGE", claim.id)

        if not sourcesHealthyAndProvenanceVerified(actual):
            return HOLD("UNVERIFIED_EVIDENCE", claim.id)

        if anyRequiredTestSkippedOrErrored(actual):
            return HOLD("REQUIRED_TEST_NOT_VERIFIED", claim.id)

        if anyVerifiedFailureContradictsClaim(actual):
            return BLOCK("SECURITY_REGRESSION", claim.id)

        if relevantChangeAfterEvidence(actual, change):
            return HOLD("EVIDENCE_STALE", claim.id)

    if openHighImpactFindingNotResolvedOrAuthorized(change, policy):
        return BLOCK("UNRESOLVED_RISK_OR_EXCEPTION")

    return PASS_WITH_SCOPE_AND_LIMITATIONS
```

This **pseudocode** omits operational details such as event ordering, late data, signature verification, and policy versioning; do not deploy it verbatim as a production gate. It illustrates the principle `unknown != pass` and **every decision carries a reason code**.

### 17.2. Gating goes beyond CI

Changes outside CI (console, manual role grants, feature flags, vendor configurations) still require control. Link Change Management tickets, approvals, event streams, and runtime policy evaluators to establish corresponding gates or **post-change reconciliation**. A CI pipeline blind to manual changes cannot serve as the sole assurance source for the entire organization.

## 18. Canary, progressive delivery, and post-deploy security verification

A staging test suite passing on build B does not fully prove production state. After deployment, verify the **exact live running version** and observe runtime effects.

### 18.1. Progressive rollout steps

1. **Predeploy:** change-impact analysis, artifact provenance, baseline/claims, and test results passing in scope.
2. **Canary:** deploy to a controlled segment, verify runtime digest/config/IAM, activate guardrails.
3. **Security probes:** run non-destructive synthetic authn/authz/telemetry tests with test data within approved limits.
4. **Observability:** check log coverage, error/authz-deny trends, anomaly signals, and source health.
5. **Decision:** if criteria fail, pause/roll back/contain per plan; if passing, expand cautiously under monitoring.
6. **Full rollout:** reconcile all assets/regions/tenant cohorts and deployment states; check drift.
7. **Post-change review:** update evidence, findings, residual risk, and baseline version.

### 18.2. Observation differs from proof

A canary firing zero alerts for 15 minutes **does not prove** all risks disappeared. Canary traffic might never touch sensitive endpoints, privileged actors might not appear, or log sources might be down.

Run **synthetic negative tests** and evaluate coverage to know whether canary actually exercised the managed risk scenarios. Where production testing is infeasible, record simulated scope and residual risk.

### 18.3. Rollback is not always safe

Rollback can:

- Reintroduce an older application version carrying a known vulnerability.
- Break compatibility with migrated database schemas or message formats.
- Restore overly broad prior IAM policies or security groups.
- Break key rotation and restore chains.
- Cause logs/detections to lose current schema compatibility.
- Trigger race conditions with a canary cohort that already processed data in the new format.

Keep a **pre-approved rollback security checklist** and, when rollback is unsafe, a **roll-forward/feature disable/containment** plan. Rollback outcomes also require retesting and evidence rather than assuming "back to safety."

## 19. Emergency changes and controlled bypass paths

During a severe security incident, an organization may need a rapid hotfix before routine tests can complete. Workflows must allow fast response without erasing assurance accountability.

### 19.1. Contents of an emergency change record

- Incident/finding ID, impact severity, and emergency rationale.
- Scope of systems, data, assets, versions, and timing.
- Which checks ran, did not run, or returned unknown.
- Minimum **non-skippable** tests per policy for that change class.
- Approvers per authority matrix and input from security/risk owners.
- Containment, canary, monitoring, and rollback/roll-forward plans.
- Exception validity window and deadline for post-deploy supplemental tests.
- Conditions forcing a halt, rollback, or incident response escalation.
- Post-change verification and retrospective approval/review records if required by policy.

**The urgent path never permits faking PASS status.** If a mandatory test did not run, record `NOT_TESTED`/`RISK_DECISION_APPROVED_FOR_EMERGENCY`; never flip it to `PASSED`.

### 19.2. Authorization hotfix example

Production evidence shows active cross-tenant reads. The team needs to immediately disable the endpoint via feature flag while preparing a fix.

- Disabling the endpoint can act as rapid **containment** under incident response authority.
- Verify secondary routes/paths, worker queues, and caches to ensure feature disablement actually works.
- Do not claim the authorization control is fixed merely by toggling the feature off.
- Once fixed, positive/negative tests and deployment evidence must confirm root cause is gone.
- Retain events, incident timelines, and historical FAIL outcomes for audit and lessons learned.

## 20. Evidence catalog for security regression

A change assurance program must **reconstruct** why a version was approved, which tests supported it, and what changed afterward.

| Metadata group | Recommended fields |
| --- | --- |
| **Identity** | `change_id`, `baseline_id`, `claim_id`, `control_id`, `test_run_id`, `evidence_id` |
| **Scope** | `service`, `environment`, `account/region`, `tenant_class`, `asset_population` |
| **Source/build** | `commit`, `build_digest`, `dependency_snapshot`, `IaC_revision`, `rule_version` |
| **Time** | `event_time`, `observed_at`, `collected_at`, `test_run_at`, `reviewed_at`, `period_end` |
| **Coverage** | `required_tests`, `executed`, `passed`, `failed`, `skipped`, `unknown` |
| **Trust** | `source_system`, `collector`, `artifact_ref`, `integrity_ref`, `source_health` |
| **Decision** | `gate_status`, `reason_codes`, `approved_by`, `exception_id`, `deployment_id` |
| **Residual risk** | `open_findings`, `risk_owner`, `assumptions`, `limits`, `retest_due` |
| **Lineage** | `supersedes`, `invalidated_by_change`, `related_incident`, `fix_reference` |

### 20.1. YAML evidence example

This is an **illustrative data model**, intentionally not yet eligible for PASS; not real test results.

```yaml
security_regression_evidence:
  evidence_id: EVD-CH102-REG-2026-11
  change_id: CH-102
  baseline_id: BL-INVOICE-PROD-2026-11-A
  claim_id: CL-TENANT-READ-01
  target:
    environment: production
    services: [invoice-api, export-worker]
    build_digest: "example-digest-b18"
    regions: [region-a]
    tenant_classes: [customer, service]
  change:
    source_revision: "example-commit-b18"
    impact_analysis_ref: "change-record://CH-102/security-impact"
    changed_surfaces: [authorization_middleware, export_endpoint]
  test_plan:
    version: "regression-matrix-v5"
    required:
      - T-AUTHZ-CROSS-TENANT-READ
      - T-AUTHZ-EXPORT-DOWNLOAD
      - T-LOG-EXPORT-E2E
    results:
      T-AUTHZ-CROSS-TENANT-READ: PASS
      T-AUTHZ-EXPORT-DOWNLOAD: NOT_RUN
      T-LOG-EXPORT-E2E: UNKNOWN_SOURCE_HEALTH
  provenance:
    pipeline_run_ref: "ci://example/security-run-102"
    artifact_ref: "evidence-store://change/CH-102/run-102"
    collected_at: "2026-11-28T10:30:00Z"
    test_run_at: "2026-11-28T10:20:00Z"
    integrity_ref: "pending-verification"
  evaluation:
    required_coverage_complete: false
    source_health_verified: false
    status: HOLD
    reason_codes:
      - MISSING_REQUIRED_TEST
      - UNVERIFIED_LOG_SOURCE
    reviewer: security_assurance_team
    approval_status: NOT_APPROVED
  follow_up:
    owner: invoice_platform_team
    next_action: "Run export negative test and restore log-source evidence"
```

The record intentionally sets `HOLD` due to missing export testing and unverified logging sources. A passing test on another route **cannot extrapolate** to the full claim passing. URIs/IDs describe the schema; real systems must supply verifiable artifacts and digests.

### 20.2. Why version both evidence and policies?

A quarter later, gate rules may tighten, scanners update versions, endpoints multiply, or risk appetite shift. Understanding historical decisions requires knowing **which policy version applied at approval time, what evidence was evaluated then, and exact deployment timestamps**.

Never overwrite a FAIL test with a post-fix PASS; preserve both, link `fix/retest`, and establish when the claim regained support. A historical verdict does not retroactively change simply because today's dashboard is green.

## 21. End-to-end scenario: upgrading `invoice-api` and `export-worker`

### 21.1. Context

A multi-tenant SaaS manages invoices. Architecture includes:

- `invoice-api`: reads/modifies invoices per tenant.
- `export-worker`: generates export files in object storage and returns signed URLs.
- IdP and authorization middleware.
- Database with tenant owner references.
- Gateway/ingress, cloud IAM, and SIEM.

Baseline `b-17` had negative tests confirming an inventoried set of endpoints denied cross-tenant reads; approvals and event logs were captured within listed scope. Change `CH-102` deploys `b-18` to optimize invoice exports and adds an export route.

**Requirement:** the change must not weaken tenant boundaries, worker least privilege, audit events, or rollback/recovery capability.

### 21.2. Changes and signals observed

Suppose the assessment receives:

| Hypothetical event | Interpretation |
| --- | --- |
| CI unit tests PASS for authorization helper | Supports one logic branch; does not prove export route uses the helper |
| 40 integration tests PASS in staging on `b-18` | Provides evidence for tested staging cases |
| Production deploys exact `b-18` digest | Links tested artifact to runtime; still check config differences |
| Export endpoint missing from API inventory | **Scope/coverage gap**; insufficient evidence for top claim |
| Negative export test with tenant A gets URL reading tenant B file | **Verified regression** once test/identity/scope are verified |
| `export-worker` holds cloud role `storage.read.*` instead of narrow prefix | Must inspect effective permissions and attack paths |
| Worker log collector lost data for 30 minutes | Detection/assurance gap; cannot assume "no access occurred" |
| Rollback to `b-17`, yet migration altered object key format | Safe rollback capability must be verified |

### 21.3. Evidenced claim breakdown

Proposed top claim:

> "At assessment time, invoice read and export paths in inventory version I on production build B return data only to actors authorized for the respective tenant/resource; related changes are monitored across defined sources and periods."

Split into subclaims:

| Subclaim | Test/evidence | Hypothetical status |
| --- | --- | --- |
| `G-1`: Complete API/export inventory | Route scan + gateway + worker inventory | `INSUFFICIENT` as export route is missing |
| `G-2`: Authorization enforces actor/resource | Cross-tenant negative API/export tests | `FAIL` if export returns tenant B file |
| `G-3`: Worker has least privilege | IAM effective policy diff + deny tests | `UNDER_REVIEW` |
| `G-4`: Audit/detection operates | Synthetic export event and source health | `UNKNOWN` due to 30-min log gap |
| `G-5`: Tested artifact matches production | Build provenance + runtime digest | `SUPPORTED` within evidence scope |
| `G-6`: Rollback/containment is viable | Feature disable/rollback drill | `PENDING` due to new schema/data format |

**Conclusion:** do not report top claim `SUPPORTED`, despite passing builds and numerous integration tests. Negative testing revealed a critical violation; several other branches lack coverage.

### 21.4. Ordered actions

1. **Triage/contain:** disable the export route leaking cross-tenant data under incident authority, preserve logs/objects, assess impact and obligations.
2. **Verify:** inspect test token, signed URL, object ACL, response cache, and side effects; rule out faulty test fixtures before concluding scope.
3. **Investigate IAM:** determine why the worker role broadened, which effective rights are accessible, and which change widened scope.
4. **Restore sources:** fix collector, backfill if possible, disclose insufficient logging window.
5. **Remediate:** enforce tenant/resource ownership prior to generating signed URLs, scope worker identity, and fix route inventory/tests.
6. **Retest:** positive/negative cases, bulk/export, service tokens, direct storage paths, runtime deployment, and logging.
7. **Release decision:** reopen only once gates pass or under an authorized policy decision with zero unresolved verified bypasses in non-acceptable risk classes.
8. **Preserve history:** link baseline, regression finding, failing source test, change, fix build, and passing retest.

### 21.5. Sample assurance statement

> "Assessment of change CH-102 on production build b-18 shows matching artifact evidence between build and deployment across tested services. However, a negative export test detected unauthorized cross-tenant data read capability under defined test conditions; inventory does not yet cover the new export route, and the worker audit source experienced an outage gap. Accordingly, tenant isolation cannot yet be affirmed across the whole service. Findings, containment, and retesting are tracked in the linked records."

This statement **must not be assumed to describe an actual live incident**; it exemplifies precise assurance phrasing separating confirmed evidence, counter-evidence, and data gaps.

## 22. Security regression in continuous change assurance

If an organization tests only prior to release, subsequent cloud edits, feature flags, and vendor updates can make old evidence stale. Continuous assurance re-evaluates security claims **whenever a material change occurs or monitoring sources drop**.

```mermaid
flowchart LR
    A["Security baseline + claims + risk registry"] --> V["Impact and evidence evaluator"]
    B["Git/CI/IaC/release changes"] --> V
    C["Cloud/IAM/feature flag/vendor events"] --> V
    D["Runtime drift + source-health monitor"] --> V
    V --> T["Targeted regression test plan"]
    T --> E["Evidence store: version + scope + time"]
    E --> G{"Claim supported after change?"}
    G -- "YES with limits" --> R["Update baseline + continue monitoring"]
    G -- "NO / UNKNOWN" --> F["Hold, finding, exception or incident"]
    F --> M["Remediation + retest + authorized decision"]
    M --> T
    R --> V
```

### 22.1. Evidence invalidation is a core capability

Upon a relevant change event, you need not retest the entire system; however, you must know **which claims are affected** and mark stale evidence `NEEDS_REVALIDATION` for that exact scope.

Examples:

- New route with data read access → inventory, authz negative tests, and logging claims need review.
- KMS policy changes → key usage/restore claims need review.
- Admin role changes → least-privilege and approval evidence need review.
- Collector stops sending → detection/operating evidence must mark coverage unknown.
- Transport security dependency changes → TLS client/server tests may need re-running.

**Zero events received** is not proof of zero changes if the event source is broken. Supplement with periodic resnapshots, independent inventory cross-checks, and last-seen alerts.

### 22.2. When should a baseline be updated?

Update an assurance baseline only when:

- Changes are described and scopes reconciled.
- Required regression tests and evidence quality pass per policy.
- Verified failures are fixed/contained properly.
- Accepted exceptions, if any, remain **separate from control results**.
- Release/deployment is proven on the right version/environment.
- The reviewer approves the conclusion with timestamp, limitations, and next triggers.

Never update a baseline just because code merged or no incidents appeared for a few hours.

## 23. Metrics and security regression reporting

Metrics should answer **whether each change preserves security assurances**, not merely "how fast the pipeline ran."

| Metric | Meaning | Interpretation caveats |
| --- | --- | --- |
| **Security-regression findings per release** | Verified regressions per release/scope | Rising count when expanding tests does not mean security worsened |
| **Change-assurance coverage** | Changes with appropriate impact analysis/tests / mandatory changes | Denominator must include manual/infra changes if in scope |
| **Required invariant test coverage** | Mandatory claims/tests with valid results / total required | Never drop SKIP/UNKNOWN from denominator |
| **Post-deploy escape rate** | Regression findings discovered post-release / defined change set | Depends on detection sensitivity and observation period |
| **Time to detect regression** | From regression introduction/deployment to detection, where known | Not identical to ticket creation time |
| **Time to contain/remediate** | From detection to mitigation/fix/verified closure | Separate milestones; never equate PR merge with retest |
| **High-risk blocked releases** | Releases blocked due to verified failures | Frequent blocks may mean gates are working properly |
| **Emergency bypass frequency** | Count of urgent-path uses and post-reviews | Do not treat all bypasses as improper if conditionally permitted |
| **Evidence freshness/unknown count** | Claims lacking fresh/in-scope evidence or healthy sources | "0 regressions" may simply mean zero visibility |
| **Repeat/regression recurrence** | Previously fixed issues reappearing | Maintain finding lineage and root causes |
| **Runtime drift aging** | How long baseline divergence remains unresolved | Risk increases over time |
| **Retest lead time** | From fix deployed to verified retest | Surfaces assurance bottlenecks |

### 23.1. Example of an accurate denominator

Suppose this period has **50 changes** within security assurance scope: 35 passed impact analysis and required tests, 5 had verified security failures, 6 had unrun required tests, and 4 had incomplete evidence/broken sources.

- **Verified-gate PASS = 35/50 = 70%**, not "70% of changes are safe."
- **Verified failure = 5/50 = 10%** across assessed changes, before severity weighting.
- **Incomplete coverage/evidence = 10/50 = 20%**, never excluded from total just to boost pass rates.
- Never compute 35/40 = 87.5% over only "changes with results" and present it as the pass rate for all 50 changes.
- If one critical cross-tenant flaw is found, never use a 70% rate to downplay its impact.

This categorization is hypothetical, not a universal enterprise KPI standard. Always disclose **scope, source reliability, sampling method, and severity**.

### 23.2. Two-tier dashboard

**For engineering/SecOps:** change IDs, affected claims, test results, missing coverage, runtime drift, owners, gate status, rollback readiness, source health, and retest deadlines.

**For risk/security leadership:** verified high-impact regressions, escaped findings, affected business services, containment/residual risk, repeat root causes, expiring exceptions, coverage trends, and decisions needing higher authority.

A dashboard showing "100% CI jobs succeeded" may still miss manual IAM edits or lost logging. Metrics must **align with security objectives**.

## 24. Security regression program test matrix

To verify the change assurance system itself, test both technical behavior and logic under missing evidence.

| Test ID | Scenario | Expected outcome |
| --- | --- | --- |
| **SR-01** | Change affects zero claims per verified mapping | Record rationale and enforce minimum checks |
| **SR-02** | Authz middleware edited yet negative tests did not run | Gate `UNKNOWN/HOLD`, never auto-PASS |
| **SR-03** | Tenant A token reads tenant B resource successfully | `FAIL`, triage/contain and raise regression finding |
| **SR-04** | Positive test passes for valid user, negative fails for unauthorized user | Never let positive PASS mask negative failure |
| **SR-05** | New export endpoint missing from inventory | Coverage gap; require supplemental impact/testing |
| **SR-06** | CI tested build `b-17`, production deployed `b-18` | Evidence version mismatch; require revalidation |
| **SR-07** | Tests SKIPPED due to feature flag lacking data | Keep SKIP/UNKNOWN; verify scope |
| **SR-08** | Pipeline scanner errored yet shell step exited 0 | Never mark security gate PASS |
| **SR-09** | SAST report adds findings due to ruleset update | Analyze method delta; don't label every increase a code regression |
| **SR-10** | IaC policy PASSES yet cloud console opens management port | Runtime drift finding; don't trust IaC alone |
| **SR-11** | Service identity role expands privileges post-baseline | Least-privilege revalidation, effective permission tests |
| **SR-12** | New K8s/service mesh route bypasses auth proxy | Negative path test FAILS and triggers containment |
| **SR-13** | Event schema change drops `tenant_id` | Logging quality/assurance regression |
| **SR-14** | Collector loses read rights in one account | Source coverage UNKNOWN, health alert |
| **SR-15** | Detection rule passes replay yet live events never hit queue | End-to-end evidence FAILS |
| **SR-16** | Key rotation leaves backups undecryptable | Recovery regression; restore test FAILS |
| **SR-17** | Migration alters schema; app rollback cannot read data | Rollback safety FAILS; require roll-forward/containment |
| **SR-18** | Scanned build digest differs from runtime digest | Provenance/coverage mismatch |
| **SR-19** | Urgent deploy lacking tests has valid emergency approval | Record `EMERGENCY_APPROVED_WITH_GAPS`, never fake PASS |
| **SR-20** | Gate bypassed without authority/expiry | Governance failure and escalation |
| **SR-21** | Canary lacks representative actors/sensitive routes | Cannot assert top claim for full production |
| **SR-22** | Fixed issue passes, then subsequent release reopens vulnerability | Reintroduced regression; preserve historical evidence |
| **SR-23** | Security finding fixed via PR yet un-deployed | Not yet `VERIFIED_REMEDIATED` in production |
| **SR-24** | Negative test returns 403 yet body leaks PII | FAILS data acceptance criteria |
| **SR-25** | Feature flag change hits one region, report claims all regions | Scope mismatch; split conclusions by region |
| **SR-26** | Source monitor goes silent due to lost permission | Do not infer "no regression"; alert UNKNOWN |
| **SR-27** | Scanner discovers new account with broad roles | Population/inventory delta and impact tests |
| **SR-28** | Audit picks a passing release for backward trace | Traces risk, policy, test, artifact, decision, deployment |
| **SR-29** | Change occurs after testing yet before rollout | Evidence stale; require delta/retest |
| **SR-30** | Rollback restores an endpoint carrying an old flaw | Rollback gate/retest blocks regression |
| **SR-31** | Expired exception still accepted by gate | Gate FAILS or HOLDS per policy |
| **SR-32** | Business owner proposes acceptance for verified cross-tenant leak | Escalate per hard stop/incident and obligations |
| **SR-33** | Dependency mirror swaps artifact under mutable tag | Digest mismatch; supply-chain review |
| **SR-34** | Third-party report newly issued yet covers old assessment period | Do not use as current-scope evidence |
| **SR-35** | Log pipeline changes and historical period evidence gets overwritten | Version/retention audit FAILS |
| **SR-36** | Upon retest PASS, old finding is deleted erasing traceability | Audit trail fails; keep full lineage intact |

### 24.1. Quality of a regression test record

Every test should store `test_id`, security property, change/baseline IDs, scope, input actor/resource, expected/actual results, outcome classification, version, timestamp, test owner, artifact/provenance, limitations, and finding links. For security-sensitive tests, reviewers must understand **evidence of both failures and passes**, not just a green badge.

## 25. Common mistakes and fixes

| Mistake | Consequence | Proper practice |
| --- | --- | --- |
| "Code builds cleanly so security is unchanged" | Misses authz logic and infra changes | Invariant tests + impact analysis |
| Running only happy-path functional tests | Fails to detect unauthorized access | Negative/abuse/security tests |
| Testing staging then assuming production passes | Config/identity/data differences | Artifact mapping and post-deploy verification |
| Counting passing tests as security coverage | Multiple tests on one route hide new paths | Requirement/population-driven matrix |
| Not knowing pre-change security baseline | Cannot prove regression claims | Versioned baselines and historical evidence |
| Checking only Git diffs, ignoring console and vendors | Blind to drift and third-party regressions | Runtime event monitoring and dependency graphs |
| Treating every new scan finding as a regression | Mixes discovery with control degradation | Compare baseline, rule version, and scope |
| Forgetting to test after fixing a vulnerability | Vulnerability reappears | Regression tests bound to findings |
| Scanning only IaC without effective permissions | Runtime privilege expansion goes unseen | Cloud policy attestation and negative tests |
| Treating "no alerts" as PASS | Collector may have stopped sending | Source-health/coverage tests |
| Changing event schemas without detection tests | Rules stop matching | Contract + end-to-end event tests |
| Assuming rollback is always safe | Reintroduces flaws or breaks data/keys | Security rollback plans/retests |
| Gate failing open on scanner error | Releases lack evidence | UNKNOWN/HOLD or approved emergency |
| Bypassing gates without leaving an audit trail | Risk decisions untraceable | Approvals, expiry, evidence gaps |
| Closing findings upon PR merge | Flaw may still live in production | Deployment evidence and verified retests |
| Deleting prior FAILs once retest PASSES | Loses incident history and auditability | Immutable/versioned evidence |
| Treating risk acceptance as security PASS | Hides unresolved risks | Separate decisions from control effectiveness |
| Ignoring source/collector health | False assumption of full coverage | Missing counts and last-seen monitoring |
| Not updating scope when adding endpoints | Regression tests skip new functionality | Change triggers invalidate stale evidence |
| Measuring only pipeline speed | Cuts tests to hit KPIs | Risk-based metrics and escaped findings |
| Running destructive tests in production | Can cause outages or data exposure | Test authorization, safe fixtures, controlled exercises |

## 26. Practical exercise

You lead security assurance for a multi-tenant SaaS comprising `invoice-api`, `export-worker`, `billing-db`, an `IdP`, object storage, CI/CD, and SIEM. Change `CH-102` plans to release `b-18` with updated middleware, a new export endpoint, and a new worker role. Baseline `b-17` had negative tests across 10 invoice read endpoints and confirmed audit events included actor/action/tenant/resource fields within listed scope.

Hypothetical data at review time:

1. `b-18` pipeline passed unit tests and code scans, yet skipped `T-AUTHZ-EXPORT-DOWNLOAD`.
2. Production canary ran `b-18`; the export endpoint returned `403` to tenant A, yet an older signed URL still downloaded tenant B's file.
3. `export-worker` gained object storage read permissions beyond the approved tenant prefix.
4. IaC network policy PASSED, yet a runtime scanner found a management port reachable from an un-allowlisted subnet.
5. The new event schema renamed `actor_id`; the detection rule still queries the old field so synthetic events generate no alerts.
6. KMS key policy changed; prior restore tests ran only with the old key and no retest occurred.
7. The security reviewer is asked to "approve because 95% of tests PASSED" and the business owner wants a 30-day exception to roll out fully.
8. Rolling back to `b-17` may fail to read the object key format written by the new worker.

### Requirements

1. Identify top-level security claims and at least six relevant security invariants.
2. Classify each fact as **verified regression**, **possible regression**, **assurance gap**, **runtime drift**, or **release-gate failure**, stating missing evidence.
3. Write a change-impact analysis covering assets, tenant boundaries, identities, configs, keys, logs, and versions.
4. Design an actor–action–resource matrix for at least four negative tests; inspect signed URLs, worker identities, caches, and async paths.
5. Explain why HTTP `403` does not prove zero leakage if signed URLs still work.
6. Propose **controlled containment** and distinguish containment from verified remediation.
7. Design gate states for `FAIL`, `SKIP`, `UNKNOWN`, and emergency approval without turning everything into PASS.
8. Describe retesting for IAM effective permissions, management ports, log event schemas, detection rules, and restores with the new key policy.
9. Identify conditions making rollback hazardous and propose an appropriate roll-forward/feature-disable plan.
10. Build an evidence catalog record with `change_id`, baseline, test IDs, build digest, scope, source health, reviewer, and limitations.
11. Write an assurance statement for the current canary and conditions to proceed with rollout without extrapolating from green test counts.
12. Design a dashboard displaying test coverage, verified regression findings, monitoring gaps, release gates, and remediation aging.
13. Write at least eight test cases for the change assurance governance tool, covering new routes, stale evidence, scanner outages, post-fix regressions, and missing approvals.
14. Explain who owns technical fixes, who evaluates evidence, who decides risk, and when incident response triggers.
15. If all targeted tests PASS post-fix, explain why post-deploy verification and drift monitoring are still required.

### Hints

- A signed URL reading tenant B's file is critical evidence of a **data access leak** in the tested scenario; it cannot be offset by many passing unit tests.
- Broadened worker roles, management-port drift, schema-broken detection rules, and missing restore retests all leave unmet assurance branches.
- Risk acceptance/exceptions must follow policy, scope, and authority; they never certify security or auto-approve verified critical regressions.
- Rollback must weigh schema/data/key compatibility, not merely image digest swaps.
- A claim is supported only when **evidence aligns with artifact, population, timing, and source**, with zero unresolved material counter-evidence.

**Completion criteria:** an independent reviewer can trace **risk → security objective → change/baseline → affected controls → test plan → evidence → gate decision → deployment/runtime → remediation/retest**, and see precisely what remains inconclusive.

## 27. Key takeaways

**Security regression is a change-linked decline in security assurance compared to a verified baseline**, not merely a post-release test failure. Effective prevention demands explicit claims and security invariants, risk-based impact analysis, positive/negative testing across full attack paths, security gates that never confuse `UNKNOWN` with PASS, exact build/runtime reconciliation, monitoring of drift and evidence freshness, and bounded rollback/retesting. In **SECURITY_SECURITY_ASSURANCE**, only by preserving the chain **risk → change → control → regression test → evidence → release decision → runtime verification → remediation** can an organization sustain continuous security assurance across development and operations.
