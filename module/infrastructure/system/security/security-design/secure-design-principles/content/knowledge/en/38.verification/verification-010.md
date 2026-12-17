# Measuring Security Control Coverage: Proving Security Controls Apply Across the Right Scope

## 1. The Problem: "Having Controls" Does Not Mean Every Attack Path Is Protected

A SaaS platform deploys authentication at the API gateway, authorization in the backend, and data encryption in the database. The design report checks three boxes: "Authentication: Yes," "Authorization: Yes," "Encryption: Yes." Yet a CSV export worker bypasses the gateway, a gRPC endpoint calls the repository directly, and data backups lack matching keys or access restrictions. The engineering team knows **controls exist**, yet does not know **what they cover and what remains missed**.

**Security control coverage** is the degree to which a control is designed, deployed, enforced, and verified across the **entire scope requiring protection**. Coverage helps answer:

1. Which set of assets, call paths, resources, versions, and environments **must** be controlled?
2. Within that set, which locations already have appropriate controls?
3. Do controls **actually enforce or detect** per the design contract, or merely exist on paper in config?
4. Is verification evidence still valid, and which cases remain missing?
5. Where does residual risk sit; when must releases be blocked or remediation prioritized?

Within the **Secure Design Principles** module, this lesson belongs to the **Verification** chapter. The goal is operationalizing **least privilege, secure defaults, defense in depth, fail-secure error handling, trust boundary identification, and attack surface reduction** via verifiable measurements before and after deployment.

### Learning Outcomes

After this lesson, learners can:

- Define the scope and denominator of a coverage measurement without missing hard-to-observe paths.
- Distinguish **control existence, applicability, deployment, enforcement, effectiveness**, and **evidence freshness**.
- Compute coverage metrics by count, risk, mandatory conditions, and groupings.
- Design control matrices, measurement pipelines, negative tests, and gap reports.
- Check for bypasses across APIs, background jobs, networks, databases, identities, secrets, and logs.
- Set quality gates so coverage grows meaningfully rather than becoming a "watermelon green" metric.

## 2. What Is a Security Control?

A security control is a technical mechanism, process, or organizational decision that prevents, detects, limits, or handles the consequences of a risk. Controls must tie to **protection objectives** and **operating conditions**.

Examples:

| Control | Objective | Intended Scope | Required Evidence |
| --- | --- | --- | --- |
| Object-level authorization | Block actors from accessing unowned resources | Every read/write path to sensitive resources | Negative test actor A → resource B and decision audits |
| Workload identity | Prevent services from spoofing other services | Protected service-to-service communication | Cert/identity policy + invalid peer test |
| DB least privilege | Bound blast radius if app is compromised | Production roles and tables/views | Effective grants + over-privileged query attempts |
| Encryption at rest | Reduce exposure risk from unauthorized storage access | Primary, replicas, objects, and relevant backups | Storage policies, key bindings, and runtime checks |
| Security audit | Trace sensitive operations | Actions required by policy to be recorded | Outcome-aligned events, delivery, and integrity tests |
| Dependency fail-secure | Never open privileges when dependencies are untrusted | Actions needing authz, IdP, KMS, or policy | Fault injection with timeouts/invalid responses |
| Restore gating | Prevent resurrecting wrong permissions/data post-recovery | Any restore path able to serve production | Restore drills + authz/privacy reconciliation |

A control can serve as:

- **Preventive:** blocks an action before harm occurs.
- **Detective:** records/detects actions or anomalous signals.
- **Corrective/recovery:** contains and restores state after an incident.
- **Compensating:** evaluated and approved alternative when the primary requirement cannot yet be met.

Controls from one category cannot arbitrarily substitute for another. For example, WAFs, logs, and alerting do not replace object-level authorization at the data read point.

## 3. Five Levels to Separate When Discussing Coverage

A single number can hide the gap between "installed," "enabled," "enforced," and "proven effective."

| Level | Question | Example |
| --- | --- | --- |
| **1. Inventory coverage** | Are all objects needing control known? | How many endpoints/workers/data stores are in inventory? |
| **2. Design coverage** | Does a policy/contract protect that object? | Does the export endpoint have a tenant-scoped permission rule? |
| **3. Deployment coverage** | Was the control deployed to the right environment? | Is the service using the middleware or proper DB role? |
| **4. Enforcement coverage** | Can execution paths genuinely not bypass the control? | Are unauthorized callers blocked via HTTP, queue, CLI, gRPC? |
| **5. Verified effectiveness** | Does still-valid evidence prove right behavior? | Did cross-tenant tests run with real principals, unexpired? |

**High coverage at level 2 does not mean high coverage at level 5.** An IAM rule written in a repo may not be deployed. Middleware may be wired at the gateway while another endpoint opens directly. Tests might run as admin and thus fail to prove application roles are restricted.

### Confidence Levels of Claims

Recommended status taxonomy:

~~~text
NOT_INVENTORIED
IN_SCOPE_UNDESIGNED
DESIGNED_NOT_DEPLOYED
DEPLOYED_NOT_VERIFIED
VERIFIED_PASS
VERIFIED_FAIL
EVIDENCE_STALE
APPROVED_EXCEPTION
NOT_APPLICABLE_WITH_RATIONALE
~~~

These statuses form a measurement model, not a mandatory standard across all tools. An **approved exception** still represents residual risk and never turns into `VERIFIED_PASS`.

## 4. Define the Denominator Before Computing Percentages

The biggest mistake happens **before calculating**: not knowing what belongs in the denominator.

For example, a report claims "96% of APIs have authorization," yet the measured set only includes REST endpoints registered in one gateway. The system also has GraphQL, gRPC, WebSockets, scheduled jobs, a legacy mobile API, export workers, and direct database access paths. The 96% figure holds for listed REST routes yet is false if used to claim **the entire system is covered**.

### Process for Defining the Denominator

1. Pick the **risk objective**: prevent cross-tenant reads, secret leaks, audit loss, or protect backups.
2. Identify **eligible objects** requiring the control: endpoints, resource-action pairs, workloads, datasets, storage, trust boundaries, or recovery routes.
3. State **system, environment, version, tenant class, and timestamp** of measurement.
4. Aggregate inventories from multiple sources: route registries, service catalogs, IaC, runtime discovery, DB metadata, logs, data lineage, and owners.
5. Justify **in-scope / out-of-scope** rules; every exclusion needs rationale, owner, and expiry.
6. Freeze an inventory/version snapshot for the period while monitoring drift as new assets appear.

**The denominator must never equal the count of installed controls.** Counting only where agents exist makes agentless assets vanish from reports.

### Different Denominator Examples

| Control | Appropriate Unit | Unit to Avoid |
| --- | --- | --- |
| Authorization | Actor/action/resource/entry-point needing permission decisions | Number of annotated controllers |
| Data encryption | Data stores/replicas/backups holding matching classified data | Number of TLS-enabled DB connections |
| Audit coverage | Policy-mandated event types and commit points | Total log lines |
| Secret rotation | Inventoried credentials/keys carrying rotation contracts | Number of secret manager instances |
| Network restrictions | Protected network flows or workload endpoints | Number of firewall rules |
| Restore security | Recovery paths × datasets × scenarios needing verification | Number of backup files created |

## 5. Measurement Units: Coverage Must Track Security Invariants

Not every control should be measured per endpoint. For sensitive use cases, **resource-action-entrypoint** is far more accurate.

Invoice export example:

~~~text
Resource: Invoice
Actions: read, update, export, delete
Entrypoints: REST, GraphQL, export worker, admin CLI
Tenancy: tenant-local, support cross-tenant with approval
Environments: staging, production, DR
~~~

Measuring only "has authenticated annotation" across four entrypoints may show high **login** coverage without measuring **invoice permissions**. Checks must cover actor/action/resource/tenant.

### Control Requirement Record

~~~yaml
requirement_id: SEC-AUTHZ-004
objective: "No cross-tenant invoice access"
control_type: preventive
applicability:
  resource_type: invoice
  actions: [read, update, export, delete]
  entrypoints: [rest, graphql, worker, admin-cli]
  environments: [production, dr]
evidence_required:
  - authenticated_principal
  - authorization_enforced_at_use_case
  - scoped_data_access
  - negative_cross_tenant_test
owner: "Billing Platform"
~~~

This is an illustrative template, not a standard tool format. Terms like environment and owner must be standardized organization-wide so two teams do not count differently.

## 6. Basic Coverage Formula and Interpretation Limits

Given an identified and evaluated requirement set $R$, let:

- **N**: total *in-scope* units requiring the security control.
- **P**: units with currently valid evidence that the control meets criteria.
- **F**: units failing or unverified.

When units carry equal weight:

\[
\operatorname{VerifiedCoverage} = \frac{P}{N}\times 100\%,\quad N>0
\]

Example: 120 resource-action-entrypoint combinations require object authorization; 96 have passing negative tests and evidence.

\[
\frac{96}{120}\times100\%=80\%
\]

**Accurate conclusion:** 80% of inventoried combinations within the selected scope have evidence meeting defined criteria.

**False conclusion:** "The system stops 80% of attacks" or "80% of data is safe." Coverage does not equal attack prevention probability, nor measure severity of the missing 24 combinations.

### Handling Empty Denominators

If $N = 0$ because no applicable objects exist, the outcome should be **N/A with rationale**. Never default to 100%, because nothing was verified. If $N = 0$ due to broken inventory or uncollected data, mark **UNKNOWN**, never N/A.

## 7. Multi-Tier Coverage Example: A Good Headline Number Can Hide Severe Risk

Suppose 120 action–resource combinations are inventoried:

| Group | Total Requirements | Verified Pass | Coverage |
| --- | ---: | ---: | ---: |
| Public reads without private data | 80 | 78 | 97.5% |
| Business reads/writes | 25 | 17 | 68% |
| Privileged exports and admin actions | 15 | 1 | 6.7% |
| **Total** | **120** | **96** | **80%** |

Total is 80%, yet privileged operations sit at 1/15. If KPIs watch only the aggregate, teams may add tests to two easy public endpoints to boost numbers instead of blocking unauthorized data exports.

### Mandatory Supplemental Metrics

- Coverage by **criticality** (critical/high/medium/low).
- Pass rate of **mandatory controls** on sensitive flows.
- Count of unverified or failed items at **high-severity points**.
- Coverage by **tenant**, environment, entrypoint, and data class.
- Lists of expired exceptions, stale evidence, and uninventoried assets.

**Never let one missing critical control hide behind thousands of passing public endpoints.**

## 8. Risk-Weighted Coverage: Weights Never Replace Hard Gates

When items carry different risk levels, pre-approved weights may be assigned—for instance critical = 5, high = 3, medium = 2, low = 1. These numbers **merely illustrate the method**, not a universal scale.

With weight $w$ for each requirement $i$:

\[
\operatorname{WeightedCoverage} =
\frac{\sum_{i=1}^{N} w_i \cdot p_i}{\sum_{i=1}^{N} w_i}\times100\%
\]

Where $p_i = 1$ with passing evidence, and $0$ if failed, unverified, or stale (under a conservative metric policy). Approved exceptions must be tracked **separately**, never setting $p_i = 1$ by default.

### Quantitative Example

| Risk Tier | Total | Passed | Weight | Earned / Max Points |
| --- | ---: | ---: | ---: | ---: |
| Critical | 10 | 8 | 5 | 40 / 50 |
| High | 20 | 18 | 3 | 54 / 60 |
| Medium | 30 | 27 | 2 | 54 / 60 |
| Low | 40 | 39 | 1 | 39 / 40 |
| **Total** | **100** | **92** | — | **187 / 210** |

Unweighted coverage is 92%. Risk-weighted coverage is 187/210 ≈ **89.05%**.

Yet **2 critical gaps** remain. If policy requires **zero unverified critical controls**, reaching 89.05% still does not authorize release.

### Limitations of Weighted Coverage

Weights are conventions and can be gamed. Some risks are non-linear: a single unauthenticated admin endpoint can define overall exposure and cannot be offset by other passes. Therefore:

1. Document classification rationale and approvers.
2. Publish critical failure lists alongside percentages.
3. Enforce **hard gates** for non-negotiable conditions.
4. Never adjust weights retroactively merely to hit KPIs.
5. Never treat risk weighting as attack probability.

## 9. Coverage of Preventive, Detective, and Recovery Controls

Different control families need distinct units and checks:

| Family | Coverage Question | Minimum Evidence |
| --- | --- | --- |
| **Preventive** | Are unauthorized actions blocked on every path? | Negative tests and real runtime permissions/configs |
| **Detective** | Do risky events emit accurate signals reaching responders? | End-to-end event → ingestion → rule → alert tests |
| **Corrective** | Can states be contained, revoked, or repaired post-detection? | Exercised actions with bounded rights and audits |
| **Recovery** | Can data and security invariants be restored within targets? | Restore drills, RTO/RPO, authorization/privacy gates |

Never equate **emitting logs** with **detecting attacks**. If events drop, carry wrong fields, or detection rules miss a dangerous scenario, detective controls are unproven.

Never equate **successful backup jobs** with recovery coverage; practice restoring and inspect restored data.

## 10. Scope and Trust Boundaries: Places Easily Overlooked

Coverage measurement must uncover paths where controls are never invoked.

~~~mermaid
flowchart TD
    Client["Browser / Mobile / Partner"] --> Gateway["API gateway"]
    Gateway --> Usecase["Application use case + authz"]
    Usecase --> DB[("Primary DB")]
    Worker["Message consumer"] --> DB
    CLI["Support/admin CLI"] --> DB
    Report["Scheduled export"] --> Warehouse[("Warehouse")]
    DB --> CDC["CDC/Event bus"] --> Warehouse
    DB --> Backup["Backup / DR"]
    Policy["Policy service"] --> Usecase
    Gateway -. "Subset of paths" .-> Usecase
~~~

The diagram shows the gateway is not the sole entry point. Reviewers must ask:

- Are all workers, CLIs, crons, gRPC, GraphQL, WebSockets, and internal APIs inside the denominator?
- Are direct queries to databases, search, object storage, and warehouses controlled per requirements?
- Does data in caches, CDNs, exports, replicas, and backups have different access controls from production?
- Are shared service accounts bypassing policies via privileged paths?
- Are old versions, DR, blue-green, staging, or tenant classes untested?
- Are endpoints invisible merely because they saw no recent runtime traffic?
- Did data flows expand when launching new features or vendor integrations?

**Zero observed traffic does not prove an endpoint is safe or absent.** Reconcile build/deploy and runtime discovery; rarely used paths remain viable intrusion routes.

## 11. Building an Actionable Control-to-Surface Matrix

A structured table links **control objective → protected surface → deployment state → tests → owner → remediation**.

| Control ID | Surface | Required? | Runtime State | Evidence | Verdict |
| --- | --- | --- | --- | --- | --- |
| AUTHZ-01 | REST `/invoice/{id}` | Yes | Enforced | Cross-tenant E2E pass, build v42 | `VERIFIED_PASS` |
| AUTHZ-01 | GraphQL invoice query | Yes | Enforced | Mocked unit tests only | `DEPLOYED_NOT_VERIFIED` |
| AUTHZ-01 | Invoice export worker | Yes | Lacks policy | Cross-tenant fault test fails | `VERIFIED_FAIL` |
| AUTHZ-01 | Admin CLI | Yes | Untested | No evidence | `UNKNOWN` / missing tests |
| AUTHZ-01 | Public docs endpoint | No | Object policy inapplicable | Documented public scope | `N/A` with rationale |

In real tooling, add:

- Threat ID / business impact, risk rating, data classification.
- Service, environment, tenant class, region, route/operation identifier.
- Responsible owner, control owner, evidence owner, and due date.
- Policy version, image digest, deployment ID, or schema version.
- Timestamps: last tested, last deployed, last changed.
- Exceptions: approvals, scope, expiration, compensating controls.

Never mark `VERIFIED_PASS` from a manually edited spreadsheet lacking links to evidence, timestamps, and environments.

## 12. Building a Trustworthy Inventory: Combining Declarations and Observations

A complete asset list rarely lives in a single tool. Service catalogs miss scheduled jobs; API gateways miss CLI connections; backup catalogs may miss object versions or needed decryption keys.

### Sources to Reconcile

| Source | Reveals | Blind Spots to Address |
| --- | --- | --- |
| OpenAPI/GraphQL/gRPC schemas | Public API operations and contracts | Dynamic routes, hidden endpoints, non-API jobs |
| Source-code route discovery | Handlers, annotations, framework routes | Runtime routing / differing feature flags |
| Infrastructure as Code | Declared IAM, networks, storage, policies | Drift, manual edits, real deployment state |
| Runtime service discovery | Service instances, endpoints, workload identities | Uncalled or unobserved endpoints |
| Network flow logs | Actual service-to-service traffic | Does not prove all potential paths or contract content |
| Database grants/metadata | Actual roles, tables, views, and policies | Data copied to caches/warehouses/backups |
| Data catalogs/lineage | Data classes, owners, replica locations | Manual exports or un-onboarded sources |
| CI/CD deployment registry | Builds, images, environments, and versions | Out-of-band changes |
| Threat models/ADRs | Invariants and control requirements | Docs can grow stale |
| Backup catalogs/DR tests | Recovery points and standby sources | Unproven restore/reconciliation ability |

**Two-way reconciliation** is essential: declared yet absent at runtime may signal a failed deploy; present at runtime yet absent from inventory may signal shadow endpoints or unmanaged assets.

### Rules for Conflicts

When inventories disagree, never delete items from the denominator to boost percentages. Tag as **`discovered_unowned`**, **`orphan`**, **`runtime_only`**, or **`policy_unknown`** and assign an owner to verify.

A low-traffic yet high-privilege path still belongs in measurements even with zero sample requests in 30 days.

## 13. Design-Level Coverage: Which Policy Protects Which Asset?

Design coverage starts from the threat model:

1. Identify assets to protect and trust boundaries.
2. List dangerous actions and properties to preserve (confidentiality, integrity, availability).
3. Link threat scenarios to control objectives.
4. Map control objectives to enforcement points.
5. Check whether any path bypasses proposed enforcement points.
6. Define exceptions and how alternative control suitability will be measured.

### Authorization Example

**Threat:** a tenant A user edits `invoiceId` to download tenant B's invoice.

**Control objective:** no actor retrieves unauthorized invoice contents via any entrypoint.

**Enforcement point:** use case or unbypassable policy layer; repositories and databases continue scoping queries by tenant.

**Test objective:** every read/export/download path returns denied / leaks no content when actor/resource belong to different tenants; returns accurate data when permitted.

**Residual risk:** a privileged support CLI not yet covered, or search returning snippets before policy evaluation.

A thorough architecture review might record:

~~~text
Threat: T-017 Cross-tenant invoice disclosure
Control: AUTHZ-OBJ-001
Surfaces:
  - API REST GET invoice
  - GraphQL invoice lookup
  - Export worker
  - Search snippet
  - Attachment download
  - Support tool
Decision source:
  authenticated actor + resource ownership + policy version
Expected negative:
  actor tenant A -> invoice tenant B = DENIED
  no private data in body, headers, cache, logs, files
~~~

This is a verification design. Coverage cannot reach `VERIFIED_PASS` until these behaviors are verified on relevant versions/execution paths.

## 14. Deployment Coverage: Reconciling Desired State Against Runtime State

**Configuration coverage** can be measured by scanning IaC, IAM policies, runtime configs, and asset inventories. Yet the mere presence of configuration does not prove the control operates.

Examples:

- TLS is declared mandatory, yet a test endpoint still listens on HTTP.
- RLS is enabled in PostgreSQL, yet the app role holds `BYPASSRLS` or runs as table owner.
- KMS is configured for the primary DB, yet exports/backups/analytics hold plaintext copies.
- A network deny policy is written, yet another egress rule allows the connection.
- Alert rules live in the repo, yet pipelines never deployed them or routed them to an unstaffed team.
- Secret rotation is configured, yet workloads retain old credentials without reloading.

### Runtime Verification Questions

1. Which exact **build, version, policy, and role** is the asset running?
2. Is the control enabled for the **right tenant/region/route**?
3. Which exemptions, feature flags, legacy paths, or admin overrides are active?
4. Are there bypasses via proxies, service meshes, direct listeners, batch/workers, or databases?
5. Do effective principal permissions differ from intended configs?
6. Are un-migrated data chunks already reported compliant?

Distinguish clearly:

~~~text
Desired: all applications use DB role billing_read_scope.
Observed: 12/13 workloads use matching role.
Exception: export-worker-legacy uses role billing_admin.
Evidence: runtime IAM query + cross-tenant query probe.
Decision: deployment coverage incomplete; critical gap requiring fix.
~~~

**Runtime evidence** establishes state in the serving environment; an IaC scan on a development branch lacks equal evidentiary weight.

## 15. Verification via Positive and Negative Tests

Testing only happy paths is insufficient to measure security controls. Security controls must prove **unauthorized** actions are genuinely blocked.

### Three Test Categories

| Type | Goal | Example |
| --- | --- | --- |
| Positive | Legitimate actions still work | Tenant A views authorized invoice A |
| Negative | Invalid actions are denied | Tenant A cannot view invoice B |
| Fault/abuse | Controls hold under outages or abnormal inputs | Policy service timeout does not yield allow |

A solid security coverage assertion includes:

- **Preconditions:** principal, privileges, resources, and policy version properly seeded.
- **Execution channel:** real HTTP, queue, gRPC, CLI, export, or DB role exercised.
- **Action:** concrete request and data state.
- **Allowed outcomes:** expected permit/deny/unavailable; matching data/side effects.
- **Evidence:** test run ID, build version, environment, timestamp, and outcome.
- **Failure criteria:** unexpected logs, responses, side effects, or states.

### Examples of Key Negative Cases

| Control | Negative Test | What to Observe |
| --- | --- | --- |
| Authentication | Token with wrong signature/issuer/audience/expiry | No session created or use case executed |
| Authorization | Actor A → resource B | Zero unauthorized data/side effects |
| DB least privilege | App role tries `ALTER`/`DROP` | Denied by DB |
| Secrets | Out-of-scope workload requests decrypt | KMS denies, zero plaintext emitted |
| Audit | Audit sink fails between commit and publish | Mandatory event not silently lost |
| Backup isolation | App credential tries deleting backups | Denied or strictly bounded |
| Data deletion | Restore snapshot predating deletion | Deleted data does not return to service |
| Dependency failure | Policy engine returns invalid data | Never treated as permit |

**A test written yet unrun, run in the wrong environment, or skipped never counts as passing evidence.**

## 16. Cross-Layer Testing Against Bypass Paths

Middleware validating REST cleanly while a consumer writes directly to the DB still leaves a vulnerability.

~~~mermaid
flowchart TD
    U["Principal A tenant A"] --> E1["REST"]
    U --> E2["GraphQL"]
    U --> E3["Export request"]
    E1 --> P["Policy enforcement"]
    E2 --> P
    E3 --> W["Async export worker"]
    W --> DB["Database"]
    P --> DB
    DB --> Out["Response / Export"]
    Check{"Do all paths check permissions?"} --> E1
    Check --> E2
    Check --> E3
~~~

E1 passing does not prove E3 passes. Cover **real entry paths** and **paths to resources**.

### Path-Based Verification Model

- Test paths from clients through API gateways.
- Test direct calls to services if network topology allows.
- Test internal calls using different workload identities.
- Test workers receiving forged or cross-tenant events.
- Verify admin/scheduled jobs lack privileges beyond their tasks.
- Test data exports, presigned URLs, caches, and search indexes.
- Test recovery/backup paths where high-privilege actors could read bulk data.

**Operational note:** run tests only in authorized environments/scopes using controlled test accounts and data. Fault injection in production requires canaries, stop conditions, and rollback plans.

## 17. Measurement Pipeline: From Asset Discovery to Evidence

Quarterly manual coverage audits go stale fast when teams deploy daily. A continuous measurement pipeline should:

~~~mermaid
flowchart TD
    A["Discovery: routes, services, IAM, data lineage"] --> B["Normalize inventory + ownership"]
    B --> C["Apply scope/criticality and control requirements"]
    C --> D["Collect desired/runtime config"]
    D --> E["Run security verification tests"]
    E --> F["Evaluate result + freshness + provenance"]
    F --> G["Control coverage ledger"]
    G --> H["Dashboards and risk exceptions"]
    G --> I{"Release quality gate"}
    I -->|"Pass"| J["Promote deployment"]
    I -->|"Fail/unknown critical"| K["Block or approved containment"]
    K --> L["Remediation + retest"]
    L --> E
~~~

**Essential properties:**

1. Discovery never relies solely on one agent-installed asset list.
2. Every asset has an owner, classification, and lifecycle state.
3. Control requirements are versioned and bound to threat/business impacts.
4. Evidence binds to actual deployed versions and environments.
5. Verification results separate pass, fail, skipped, stale, not applicable, and exceptions.
6. Metric computation checks inventory completeness.
7. Dashboards always show **concrete gap lists**, not just percentage charts.
8. Deployment gates never treat "no tests" as "tests passed."

### Machine-Readable Evidence

~~~json
{
  "requirement_id": "AUTHZ-OBJ-001",
  "surface_id": "billing.export-worker",
  "environment": "production-canary",
  "deployment_revision": "rev-2026-12-03-42",
  "control_version": "policy-17",
  "evidence_type": "cross_tenant_negative_test",
  "test_run_id": "run-8462",
  "tested_at": "2026-12-03T07:00:00Z",
  "result": "fail",
  "finding_ref": "SEC-104",
  "owner": "Billing Platform"
}
~~~

This example illustrates data shape only. IDs and dates are synthetic; declaring `result = pass` in JSON is insufficient without trustworthy test outputs or tamper-resistant evidence.

## 18. Measuring Confidence: Freshness and Evidence Provenance

A test passing six months ago may not prove today's deployment. A scan using mocks does not prove permissions on the real DB. Add **evidence confidence** to coverage.

### Quality Dimensions

| Dimension | Question |
| --- | --- |
| Provenance | Who/which tool produced the evidence? Is it verifiable? |
| Environment fidelity | Does it match target IAM, routing, policies, DB roles, and dependencies? |
| Build correspondence | Does evidence belong to the running artifact/commit/policy version? |
| Recency | Have changes invalidated old results? |
| Test depth | Only config checks, or unauthorized behavior and fault paths? |
| Coverage breadth | Enough endpoints, data classes, actions, and tenant profiles? |
| Independence | Does evidence come from an independent observer rather than the component under test? |

### Evidence Expiry

Avoid one generic TTL across all controls. Evidence expires when:

- Code or routes affecting the control change.
- IAM/RLS/network policies or feature flags update.
- New sensitive datasets, tenant classes, providers, or secret scopes are added.
- Schemas migrate with semantic changes.
- Runtime drifts from desired state.
- Periodic review windows tied to risk classification elapse.

Stale results must transition from `VERIFIED_PASS` to **`EVIDENCE_STALE`** or require retesting. Never keep dashboards permanently green based on historical passes.

## 19. Why Code Coverage Is Not Security-Control Coverage

**Line/branch coverage** shows what percentage of code executed during tests. It helps spot unrun paths yet does not directly measure:

- Whether required security conditions were checked.
- Whether tests asserted DENY for unauthorized actors.
- Endpoints bypassing the tested code entirely.
- IAM/network/DB policies in the deployed environment.
- Source data trustworthiness and dependency failure impacts.

A project hitting 95% line coverage can still lack cross-tenant tests, or call an authorization helper that always returns true.

### Using Code Coverage Properly

- Use it to spot unexercised error, retry, timeout, and fallback branches.
- Pair with **mutation tests** (flipping allow/deny conditions to see if tests catch them) and negative tests.
- Evaluate branch coverage on security-critical paths, not just repo totals.
- Require tests asserting **returned data, side effects, and audit outcomes**.
- Never equate "function was invoked" with "policy is right."

Control coverage is part of **verifying security properties**, irreplaceable by executed-line percentages.

## 20. Mutation, Fault Injection, and Measuring Test Sensitivity

Sometimes dashboards report 100% control coverage because tests are too weak: tests pass even if the implementation allows every request. Reviewers must verify **measurement quality**.

### Controlled Mutation Testing

In a test environment, deliberately flip:

- A deny condition to allow.
- A tenant check to a no-op.
- A TTL limit to unlimited.
- A valid-signature check to skipped.
- An exception handler to returning success.

If negative tests **do not fail** when those checks are removed, coverage evidence is weak.

### Fault Injection

Induce deliberate faults at:

- Policy services, IdPs, KMS, or trust anchors.
- Audit collectors and event queues.
- DB connections / replica lag.
- Stale caches or tenant mix-ups.
- Backup restores, deletion journals, replays.
- Secret rotations or credential expiries.

Verify **fail-secure behavior**, not merely fast responses. Never inject faults into production without authorized scope and stop conditions.

### Measuring Control Test Sensitivity

A supplemental metric:

~~~text
Injected security regressions: 20
Regressions correctly detected by tests: 18
Mutation detection ratio: 18/20 = 90%
~~~

This ratio applies only to the **chosen mutation set**, not the probability of catching all vulnerabilities. Mutations do not represent the entire threat landscape; review scenario relevance.

## 21. Measuring Detective-Control Coverage From Source to Action

A security event spans stages: emission, collection, storage, normalization, correlation, detection, alerting, and response.

~~~mermaid
flowchart LR
    A["Risk event occurs"] --> B["Instrumented event"]
    B --> C["Collector/queue"]
    C --> D["Search/SIEM"]
    D --> E["Detection rule"]
    E --> F["Alert routing"]
    F --> G["Responder/runbook"]
    G --> H["Mitigation + verification"]
~~~

If 98% of events reach the SIEM, you cannot yet claim 98% detection coverage. The most critical events might sit in the dropped 2%, or rules might miss the behavior.

### Separating Metric Layers

| Metric | Unit | What It Does Not Prove |
| --- | --- | --- |
| Instrumentation coverage | Action/event types emitting right events | Events reached SIEM |
| Ingestion coverage | Events reaching collector per contract | Detection rules exist |
| Detection-scenario coverage | Threat scenarios with rules and E2E tests | Zero false negatives outside scenarios |
| Alert-routing coverage | Scenarios routing alerts to right people/channels | Responders handled them successfully |
| Response-exercise coverage | Scenarios with drilled runbooks | Always detected rapidly in practice |

Example: 30 threat scenarios require detection; 24 pass E2E tests. **Detection-scenario coverage = 80%**, assuming the 30-scenario set is validated. Disclose which scenarios lack rules or tests, especially privileged actions.

### False Positives and False Negatives

Coverage alone does not measure detection quality. On labeled test datasets, precision and recall can be measured, yet results hold only for that **dataset/test scenario**. Monitor drift, false-alert rates, detection latency, and handling delays.

Never conclude from "no alerts" that "no violations occurred." Pipelines may drop events, rules may be off, or logs may miss behaviors.

## 22. Measuring Recovery-Control Coverage

For system recovery, the unit is not "successful backup jobs" but **recovery scenarios required and proven**.

### Sample Matrix

| Dataset × Incident | Recovery Path | Evidence | Verdict |
| --- | --- | --- | --- |
| Billing DB × instance loss | Replica failover | Drill passed, RTO/RPO within target | `VERIFIED_PASS` |
| Billing DB × region outage | PITR/DR region | Documented only, unrestored | `DEPLOYED_NOT_VERIFIED` |
| Billing DB × ransomware | Isolated clean restore | Clean point unverified | `VERIFIED_FAIL`/`UNKNOWN` |
| Customer PII × old snapshot | Restore + reapply deletion journal | Anti-resurrection test passed | `VERIFIED_PASS` |
| AuthZ state × old backup | Reapply revocations | Untested | `UNVERIFIED` |

### Recovery-Control Coverage Must Prove

- Backups are readable, with recoverable integrity and key material.
- Data and transactions stay consistent post-restore.
- Real RTO and RPO meet targets for defined functions.
- Revoked permissions never return, tenants stay isolated, deleted PII stays deleted.
- Unknown payment/queue states reconcile without duplication.
- Audits/monitoring in DR run before serving sensitive data.

Separate **recovery readiness**, **restore exercise coverage**, and **recovery security gate coverage** to avoid confusing "can restart" with "can restart **safely**."

## 23. Coverage of Privacy, Retention, and Data Lineage

When data copies into caches, search, analytics, and backups, privacy coverage must include those copies.

Customer deletion request example:

~~~text
Primary DB: delete handler verified
Search: deletion replay verified
Cache: invalidation verified
Warehouse: no tested deletion path
Backup restore: no resurrection test
Third-party processor: acknowledgement only
~~~

You cannot claim "100% data deletion coverage" just because the primary database delete succeeded.

### Appropriate Units

- Data category × storage/processor × purpose × deletion/retention duty.
- Control points: deletion, evaluated anonymization, conditional crypto-erasure, retention expiry, restore gating.
- Evidence: delete succeeded **and** reconciliation shows no unauthorized query/resurrection within required scope.
- Vendor evidence: separate request ACK from execution proof.

Valid exceptions like statutory invoice retention must be tracked separately with rationale and review schedules. Never turn exception-retained items into passes for deletion requirements or indefinite retention just to boost metrics.

## 24. Coverage of Secrets, Identity, and Least Privilege

An organization may deploy a secret manager while still storing credentials in code, pipeline logs, or unmanaged environment variables. "Having a secret manager" does not prove every secret sits inside protected boundaries.

### Suggested Measurement Groups

| Control Objective | In-Scope Unit | Tests / Evidence |
| --- | --- | --- |
| Secret inventory | Active credentials/keys and consuming workloads | Reconcile secret sources, owners, and runtime bindings |
| Least-privilege access | Principal × resource/action needing rights | Runtime IAM/DB grants and negative access tests |
| Rotation/revocation | Credentials/keys requiring rotation or revocation | Test rotation, old credential denial, workload state |
| Service authentication | Connections between trusted principals | Peer identity, audience, mTLS/TLS configs and tests |
| Key usage isolation | Key × tenant/data class/use case | KMS policies, encryption context, unauthorized decrypt tests |
| Emergency access | Break-glass routes and privileged roles | JIT approvals, TTL, audits, post-use reviews |

**Never use the count of low-privilege roles as the denominator** when needing to measure all actively used credentials. One uninventoried role or legacy host with a static key can create a breach even if all managed roles pass.

When measuring privileges, evaluate **effective permissions**: role inheritance, resource policies, trust relationships, wildcards, service account impersonation, and CI/CD grant paths. Reading one declared IAM policy file never proves effective permissions.

## 25. Coverage Across Attack Paths and Defense Chains

Individual controls can pass while the **end-to-end attack path** remains unblocked. Example:

~~~text
Attack path:
  Stolen worker credential
    -> internal export endpoint
    -> direct warehouse query
    -> customer PII download

Controls:
  - HTTPS gateway auth: PASS (not on this path)
  - User object authz: PASS (REST UI only)
  - Workload IAM scope: FAIL
  - Export approval/audit: UNKNOWN
  - Warehouse row policy: FAIL
~~~

An **attack-path coverage** metric helps evaluate high-risk scenarios:

\[
\operatorname{PathCoverage} =
\frac{\text{Attack paths in test set with proven blocking controls}}
{\text{Total modeled attack paths in set}}\times100\%
\]

However, **you cannot enumerate every real-world attack path**. This metric measures only modeled and tested paths and must not be presented as immunity to all exploits.

### What Must Be Proven?

1. Which boundaries can an attacker with reasonable capabilities traverse?
2. Which controls sit **directly on that path** and actually stop or detect in time?
3. If one layer is bypassed or fails, do remaining layers bound the blast radius?
4. Can changing routes, roles, or data sources sidestep every control?
5. What indirect privileges do users and service identities hold?

An attack path with **one critical control proven effective** can be marked blocked for that modeled scenario; clearly document assumptions, versions, remaining bypasses, and layer independence.

## 26. Exceptions and Compensating Controls Do Not Erase Vulnerabilities

Sometimes a legacy system cannot yet adopt a policy engine or storage-layer encryption. Organizations may approve **compensating controls**, such as isolating workloads, disabling exports, or restricting callable principals.

### Exception Record Contents

~~~yaml
exception_id: EXC-SEC-2026-014
control_requirement: AUTHZ-OBJ-001
affected_surfaces:
  - legacy-billing-export
reason: "Legacy worker cannot adopt policy API before migration"
risk_level: critical
compensating_controls:
  - "Disable external export endpoint"
  - "Isolate worker role to one tenant scope"
  - "Audit and monitor every privileged export"
approved_by: "Designated risk owner"
expires_at: "2027-01-15T00:00:00Z"
owner: "Billing Platform"
remediation: "Replace legacy worker with authorized use case"
status: "approved_active"
~~~

This illustrates governance mechanics, not an actual risk acceptance. An exception may be rejected if the risk owner lacks authority to approve that severity.

### Reporting Rules

- Under **strict verified coverage**, unmet in-scope requirements remain gaps even with exceptions.
- Separately report **approved exception counts, residual risk, and expired exceptions**.
- A compensating control suffices only if **threat models and tests verify equivalence within approved scope**, never simply by being called "compensating."
- No silent or indefinite exceptions.
- Assign owners, re-evaluation dates, and plans to retire temporary paths.

**Approved does not mean secure**; it is a risk-management decision with transparent bounds.

## 27. Enforcing Quality Gates in CI/CD

Dashboards provide visibility; **quality gates** stop changes from introducing unassessed vulnerabilities.

### Deployment Policy Example

~~~text
Gate A — Completeness:
  Inventory diff reconciled.
  No new high/critical surface lacks owner/control mapping.

Gate B — Mandatory behavior:
  All negative authorization tests in release scope = PASS.
  No fail-open on policy engine timeout.

Gate C — Effective config:
  Production-like runtime IAM, DB grants, and network controls = VERIFIED.

Gate D — Evidence:
  Evidence belongs to releasing revision or confirmed still valid.
  SKIPPED/UNKNOWN/STALE never count as VERIFIED_PASS.

Gate E — Residual risk:
  Critical failures = 0.
  High findings have remediation or authorized exceptions.

Gate F — Recovery:
  For changes affecting restore/backup/policies, relevant DR gates pass.
~~~

Avoid forcing non-sensitive public features to run expensive full DR suites on every commit. Use **impact analysis** to select required checks, paired with periodic full audits and runtime checks in production.

### Mandatory Blocking Conditions

- New sensitive read/export paths **lacking object authorization checks**.
- New app accounts granted unjustified wildcard admin permissions.
- A test proving tenant A can access tenant B resources.
- Fallback paths bypassing authentication or permitting when policies fail.
- Traffic-failover pipelines to DR lacking revocation/deletion checks where relevant.
- Mandatory privilege-grant audits that can be lost without handling mechanisms.

**Aggregate percentages must never override mandatory gates.**

## 28. Pseudocode Coverage Model With Input Validation

When building dashboards, distinguish duplicate requirements, unknowns, stale items, and exceptions. A minimal design:

~~~typescript
type CoverageState =
  | "VERIFIED_PASS"
  | "VERIFIED_FAIL"
  | "DEPLOYED_NOT_VERIFIED"
  | "EVIDENCE_STALE"
  | "APPROVED_EXCEPTION"
  | "UNKNOWN";

type Requirement = {
  id: string;
  inScope: boolean;
  risk: "critical" | "high" | "medium" | "low";
  state: CoverageState;
  evidenceRevision?: string;
  environment: string;
};

type CoverageSummary = {
  total: number;
  verified: number;
  gaps: number;
  percent: number | null;
  criticalGaps: string[];
};

function summarizeCoverage(
  requirements: Requirement[],
  expectedRevision: string
): CoverageSummary {
  // Inputs must already pass inventory reconciliation,
  // scope review, and source-level evidence validation.
  const seen = new Set<string>();
  const included: Requirement[] = [];

  for (const row of requirements) {
    if (!row.inScope) continue;
    // ID must uniquely identify requirement, surface, environment, and version
    // per inventory conventions; avoid ambiguous IDs.
    const key = row.id + "/" + row.environment;
    if (seen.has(key)) throw new Error("duplicate-requirement-key");
    seen.add(key);
    included.push(row);
  }

  const verified = included.filter(
    (row) =>
      row.state === "VERIFIED_PASS" &&
      row.evidenceRevision === expectedRevision
  );
  const passed = new Set(verified.map((row) => row.id + "/" + row.environment));
  const gaps = included.filter(
    (row) => !passed.has(row.id + "/" + row.environment)
  );

  return {
    total: included.length,
    verified: verified.length,
    gaps: gaps.length,
    percent:
      included.length === 0
        ? null // N/A/UNKNOWN must be decided at policy/inventory layer.
        : (verified.length / included.length) * 100,
    criticalGaps: gaps
      .filter((row) => row.risk === "critical")
      .map((row) => row.id)
  };
}
~~~

This is **counting-logic pseudocode**, not a production system. In practice:

- Evidence need not always match exact code revision: expiry policies may allow evidence to stay valid across unrelated changes, requiring an explicit **evidence validity evaluator**.
- IDs must be unique per **requirement × surface × context**, never merging multiple entrypoints into one row.
- N/A differs from UNKNOWN; never let a user arbitrarily flip `inScope = false` to shrink the denominator.
- Inputs need signatures/provenance, RBAC, and auditing to stop KPI tampering.
- Exceptions never add to `verified`; maintain a separate risk table.
- Calculation does not prove inventory completeness; pair with discovery reconciliation.

An exact percentage computed over **incomplete inputs** remains misleading.

## 29. What Should Dashboards Display?

A useful report for engineers, security, and approvers can include:

| Component | Example Metric | How Used |
| --- | --- | --- |
| Strict verified coverage | 92/100 requirements | Track overall progress on verified scope |
| Critical control gaps | 2 | Evaluate release blocks and fix priority |
| High-risk coverage | 18/20 | Track high-consequence tier |
| Unknown/unowned assets | 7 | Alert on incomplete inventory |
| Stale evidence | 11 | Trigger retests or change reviews |
| Runtime/config drift | 3 workloads | Reconcile desired vs. deployed |
| Expiring exceptions | 2 this period | Controlled renewal or remediation |
| Exercised detection scenarios | 24/30 | Spot behaviors lacking E2E tests |
| Validated restore paths | 4/7 | Prioritize DR drills for weak paths |
| Period trend | Ratio up while critical gaps flat | Avoid premature celebration on aggregate metrics |

Numbers in the table are illustrative and belong to no real system.

### Presenting Trends Honestly

Track **denominator, numerator, and scope classifications** side by side. Coverage can dip when discovery uncovers previously missed surfaces; that can reflect **better inventory quality**, not worsening security.

Example:

~~~text
Month 1:
  90/100 = 90% verified coverage
  Inventory: REST endpoints

Month 2:
  110/140 = 78.6% verified coverage
  Inventory: REST + GraphQL + export workers

Interpretation:
  Do not compare the two percentages as a pure downward trend
  because denominator/scope changed. Separate discovery effects
  from per-cohort remediation progress.
~~~

**Unknown assets cannot be represented as an exact percentage.** Measure consistency across multiple inventory sources, flag unknowns, and disclose discovery limits.

## 30. Applying Security Controls in a Multi-Tenant SaaS System

### Context

A document management SaaS has REST APIs, GraphQL, background exports, gRPC services, object storage, search indexes, an audit pipeline, and a database. Documents are public or confidential; each belongs to a tenant with its own sharing policies.

**Security goal:** zero cross-tenant access or unauthorized reading of confidential data, including through dependent paths.

### Building the Denominator

~~~text
Control requirement: DOC-AUTHZ-001
Units: (entrypoint, action, resource classification, tenancy profile)

REST:
  read confidential
  update confidential
  delete confidential
GraphQL:
  read confidential
Export worker:
  export confidential
gRPC:
  read confidential
Object storage:
  download confidential
Search:
  view confidential snippets
Admin CLI:
  privileged read (approved support process)

Total in this simplified example: 9 units
~~~

This is a **simplified illustration**. Real systems may need more units across tenant classes, resource states, policies, versions, regions, and environments.

### Evaluating Each Unit

| Surface | Unit | Evidence | State |
| --- | --- | --- | --- |
| REST | Read | E2E cross-tenant denied | `VERIFIED_PASS` |
| REST | Update | E2E cross-tenant denied | `VERIFIED_PASS` |
| REST | Delete | E2E cross-tenant denied | `VERIFIED_PASS` |
| GraphQL | Read | Unit mocks only | `DEPLOYED_NOT_VERIFIED` |
| Export worker | Export | Worker trusts tenant from event | `VERIFIED_FAIL` |
| gRPC | Read | Service principal + negative tests pass | `VERIFIED_PASS` |
| Object storage | Download | Pre-signed URL TTL checked, revocation untested | `DEPLOYED_NOT_VERIFIED` |
| Search | Snippet | Cross-tenant snippet test passes | `VERIFIED_PASS` |
| Admin CLI | Privileged read | Missing JIT/approval/tests | `UNKNOWN` |

Under **strict verified** rules, 5/9 units pass ≈ **55.56%**. Three unverified units and one failed unit stay out of the numerator.

### Remediation Priorities

1. **Export worker failure:** block unscoped export paths, verify event producers, add resource-level authorization, and constrain worker roles. Run cross-tenant negative tests with real consumers.
2. **Admin CLI unknown:** temporarily limit rights or block unreviewed privileged paths; add JIT/approvals/audits and tests.
3. **GraphQL:** run E2E tests against real resolvers; never substitute mocked unit tests for evidence.
4. **Object storage:** test URL leaks, TTL, scope, and revoked/deleted documents prior to URL expiry.

After fixes, verify coverage growth without arbitrarily shrinking the denominator. If new export endpoints surface, add them to inventory even if percentages dip.

## 31. Scenario A — 100% Encryption Config Yet Exposed Backups

**Context:** A team reports 100% of production databases have encryption at rest enabled. Yet a scheduled job dumps PII CSV files into object storage without classification or matching access controls.

**Measurement mistake:** the denominator counted only primary databases, while the control objective claimed protection across all sensitive data copies.

**Fix:**

- Identify datasets and all storage/copy locations via data lineage.
- Compute coverage by **data store × data class × environment**, covering replicas, applicable caches, exports, and backups.
- Verify key bindings, read/delete rights, and encryption at runtime, not just in IaC.
- Run negative tests with unauthorized principals.
- Disclose uninventoried data stores explicitly.

**Lesson:** you can accurately report "100% of primary DBs configure encryption at rest," yet must not relabel that as "100% of personal data is protected."

## 32. Scenario B — High Audit Coverage Yet Missed Incident

**Context:** 99% of endpoints write access logs. During an account takeover, thousands of records are exported without triggering alerts; logs lack data categories and real actor info, and detection rules monitor only failed logins.

**Measurement mistake:** counting endpoints calling a logger as having detective controls.

**Fix:**

1. Select threat scenarios: bulk exports, cross-tenant probes, privilege grants, token misuse.
2. Define mandatory event schemas and actions/outcomes at enforcement points.
3. Bind event provenance to trusted request/actor/resource/tenant, with redaction.
4. Measure the chain event → ingestion → detection → routing → response.
5. Run synthetic events / fault injection, measuring latency and false positives.
6. Separate instrumentation coverage from detection-scenario coverage.

**Lesson:** verbose logging does not equal strong detection. Detective control coverage requires end-to-end response evidence.

## 33. Scenario C — Restores Pass Yet Authorization and Privacy Fail

**Context:** DB restores meet RTO and API health checks go green. However, the snapshot predates an admin revocation and account-deletion requests. Once traffic resumes, the ex-admin regains access and deleted records reappear in search.

**Measurement mistake:** counting only restorable backups and restart time.

**Fix:**

- Measure recovery-control coverage by scenario × dataset × environment.
- Require trusted checkpoints, DR key recovery, and consistency checks.
- Reapply revocation/deletion decisions inside isolated restores.
- Test tenant authz, privacy, and data resurrection prior to opening traffic.
- Reconcile search, warehouses, queues, and external provider transactions.
- Record evidence and timestamps when recovery security gates pass, not merely when the DB comes online.

**Lesson:** recovery coverage must prove **secure recoverability**, not availability alone.

## 34. Anti-Patterns That Distort Security Coverage

| Anti-Pattern | Why Wrong | Fix |
| --- | --- | --- |
| Counting purchased security tools | Reveals neither scope nor effectiveness | Control objectives + target inventory |
| Counting only middleware-annotated endpoints | Misses workers, CLIs, databases, exports | Surface/entrypoint discovery |
| Relying on line coverage alone | Measures neither authz nor runtime IAM | Negative/fault tests, behavioral evidence |
| Treating N/A as pass | Hides unknown assets | Justified N/As; isolate unknowns |
| Treating exceptions as pass | Masks residual risk | Exception ledgers and strict coverage |
| Using IaC scans as runtime proof | Misses drift and bypasses | Runtime config/attestation + integration tests |
| Keeping stale evidence green | Fails to reflect new deployments | Evidence expiry and retest triggers |
| Omitting risk classification | Public endpoints skew totals | Critical/high breakdowns, hard gates |
| Denominator only includes agented assets | Agentless assets disappear from reports | Multi-source independent inventory |
| Testing valid flows without denials | Control might allow everything | Positive + negative + abuse tests |
| Treating log events as detection | Rules/alerts/on-call may be missing | End-to-end detection scenarios |
| Treating backup jobs as recovery proof | Leaves restores/authz unproven | Isolated restore drills + security gates |
| Counting timeout errors as permits | Fail-open on dependency death | Typed decisions, fail-secure tests |
| Adding easy tests to pad KPIs | Critical risks remain exposed | Risk-weighted reporting and blocking gates |
| Deleting newly discovered assets when KPI dips | Hides shadow routes or unowned systems | Cohort tracking and transparent discovery |
| Reporting percentages without gap lists | Unactionable | Findings, owners, deadlines, evidence, retests |
| Letting developers self-edit pass status | Can rubber-stamp bugs | Provenance, RBAC, and audit on evidence ledger |

## 35. Pre-Release Coverage Review Workflow

### Step 1 — Lock Objectives and Invariants

Select assets and risks: e.g., every read path to confidential invoices must authorize actor/action/resource/tenant; every privileged permission change must have durable audits.

### Step 2 — Confirm the Denominator

Gather surfaces from build/deployment/runtime, data lineage, and service owners. Confirm exclusions, unknowns, and all privileged paths.

### Step 3 — Build Mappings

Bind each requirement to control points, principals, policies, scopes, environments, and test owners. Note any compensating controls.

### Step 4 — Verify Enforcement

Compare desired vs. runtime configs; run negative, positive, fault, and bypass tests across appropriate scopes. Never conclude production privileges from mocked tests.

### Step 5 — Compute Multi-Dimensional Metrics

Publish strict verified coverage, risk-tiered coverage, critical gaps, stale evidence, unknown/unowned assets, exceptions, runtime drift, and recovery/detection scenarios.

### Step 6 — Decide

Enforce hard gates per policy. For non-blocking gaps, record risk owners, deadlines, and fix-verification plans. Never let expired exceptions auto-renew.

### Step 7 — Monitor Post-Deployment

Track runtime drift, new surfaces, policy/identity edits, and detection canaries. When evidence invalidates, update status and retest. Never close findings before valid evidence exists on the target build.

## 36. Practical Exercise: Building a Coverage Program for a SaaS Platform

### Problem Statement

A financial management platform has:

- 60 REST operations, 10 GraphQL queries, and 10 gRPC methods.
- 12 background jobs, 4 of which export sensitive data.
- 5 data stores, 3 backup/recovery routes, and 2 payment providers.
- 1 policy engine, 1 audit pipeline, and 2 deployment regions.

The project team reports "95% security coverage" because 76/80 API operations declare authentication middleware. An inspection reveals:

- GraphQL has a resolver reading data without object ownership checks.
- An export job accepts tenant IDs from unverified messages.
- The application DB role can read other tenants' tables.
- Role-change audits can be lost when the collector is offline.
- DR restores have never tested reapplying revoked grants or deletions.
- Dashboards track staging only; production runtime IAM remains unverified.

### Questions

1. Why does 76/80 fail to prove coverage across the entire system?
2. For the objective **prevent cross-tenant data disclosure**, define the denominator and classification dimensions.
3. List at least eight control requirements / verification assertions across multiple layers.
4. Write five negative/fault tests specifying actor, action, resource, environment, and expected outcome.
5. Propose dashboard metrics and hard release gates.
6. Which evidence must come from production vs. DR drills?
7. Classify which gaps are critical, high, or need more info before scoring.
8. If discovery doubles the surface count, how should KPI trends be explained?

### Solution Guidance

**Question 1:** 76/80 measures only listed API operations carrying middleware; it proves neither object authorization, jobs, DB, DR, audits, nor effectiveness. gRPC and GraphQL paths need dedicated checks. A control's denominator must match its objective.

**Question 2:** define requirements by actor/action/resource classification/entrypoint/tenant profile/environment. Cover APIs, background jobs, exports, search, DB, admin tools, and object storage; identify applicable policies and independent access paths.

**Question 3:** example requirements:

- Authn token validation matching issuer/audience/expiry.
- Object-level authorization across REST, GraphQL, gRPC.
- Workers verify producer events and tenant scope.
- Scoped DB queries and least-privilege DB roles.
- Never return PII via search/cache without permission.
- Durable audit recording of privileged grant outcomes.
- Policy outages never fail open.
- DR never resurrects revoked roles or deleted data.
- KMS/secret boundaries cannot be bypassed on dependency failures.
- Payment timeouts never convert into payment confirmations.

**Question 4:** run cross-tenant GraphQL reads; spoof tenant in export messages; run cross-tenant queries via app DB role; fault collector during role grant commit; restore snapshot holding a revoked role. Each test must specify environment, expected deny/retain pending, evidence, and zero PII exposure.

**Question 5:** report strict coverage by criticality and call path; counts of critical fails, unknown assets, stale evidence, exceptions, runtime drift, detection scenarios, and DR validations. Gates block any over-privileged PII export path, any policy fail-open, and any high-risk restore path skipping authz/privacy gates.

**Question 6:** production runtime IAM/grants/route registrations, policy versions, effective credentials, and bounded canaries. DR needs empirical isolated restores, keys, data reconciliation, revocation/deletion reapplication, tenant isolation, and active auditing.

**Question 7:** cross-tenant leaks and role bypasses are typically severe findings; collector drops or DR gaps require impact and obligation assessment before ranking. Never rank severity solely by failing test counts; evaluate real data and attack paths.

**Question 8:** disclose pre/post-discovery cohorts; report newly discovered surfaces, how many already carry controls, and remediation backlogs. Never delete new surfaces to keep KPIs green.

### Passing Criteria

Solutions must define auditable denominators, distinguish **control configured** from **control verified**, supply evidence for unauthorized paths and dependency faults, isolate critical gaps from aggregate KPIs, and make safe release decisions with owners and closure criteria. Pretty percentages ignoring trust boundaries fail.

## 37. Security Control Coverage Verification Checklist

### A. Definition and Scope

- [ ] Security objectives, threat scenarios, and security invariants clearly described.
- [ ] Denominators defined around exact objects requiring controls.
- [ ] REST, GraphQL, gRPC, async workers, CLIs, admins, and direct data routes inventoried.
- [ ] Primary, caches, search, analytics, exports, backups, and DR evaluated.
- [ ] New/unowned/runtime-only assets brought into reconciliation.
- [ ] In-scope, N/A, and UNKNOWN kept strictly separate.
- [ ] Criticality, tenant scope, environment, data class, and control owners classified.

### B. Design and Execution

- [ ] Control objectives link to right enforcement points and boundaries.
- [ ] Least privilege and secure defaults verified in code, IAM, and databases.
- [ ] Fallback paths never convert authz/IdP/KMS errors into permits.
- [ ] Runtime policies/grants/credentials compared to IaC and tested with real privileges.
- [ ] Positive, negative, and fault tests carry results bound to deployed versions.
- [ ] Cross-tenant, object/field-level authz, and bypass paths tested.
- [ ] Code coverage used as supporting signal, never replacing behavioral evidence.
- [ ] Mutation/fault injection proves tests fail when controls are disabled.

### C. Evidence and Metrics

- [ ] Evidence includes provenance, timestamp, environment, artifact/policy version, and outcome.
- [ ] Evidence expires upon relevant changes with retest triggers.
- [ ] Skipped, stale, failed, and unknown never count as verified pass.
- [ ] KPIs state numerator, denominator, scope, timestamp, and counting method.
- [ ] Breakdowns exist by critical/high, entrypoint, data class, and environment.
- [ ] Weighted coverage never replaces hard gates or masks critical gaps.
- [ ] Exceptions record owners, approvals, compensating controls, expiries, and residual risks.
- [ ] Dashboards include actionable gap lists, not percentages alone.

### D. Detection, Recovery, and Lifecycle

- [ ] Detection coverage tests event → collector → rule → alert → response.
- [ ] Mandatory audits tested post-commit and when collectors fail.
- [ ] Backup/DR coverage rests on restore drills and security gates.
- [ ] Restores never resurrect revoked rights or deleted data.
- [ ] Privacy/retention coverage spans downstream copies and processors.
- [ ] CI/CD gates block unverified changes crossing trust boundaries.
- [ ] Runtime drift, discovery shifts, and pending gaps tracked post-release.
- [ ] Every finding has an owner, due date, plan, and retest/closure criteria.

## 38. Conclusion

**Measuring security control coverage** is not counting security tools, API annotations, or line-coverage percentages. It is determining **the extent to which assets, actions, and data paths requiring protection have matching controls proven to operate properly**.

Trustworthy measurement starts with an **auditable denominator**, binds controls to threats and invariants, separates design/deployment/enforcement/effectiveness, tests negative cases and bypass paths, tracks evidence freshness, and reports gaps by risk. Aggregate numbers must always accompany **critical failures, unknown assets, stale evidence, and exceptions**, never using averages to hide high-consequence flaws.

The best outcome is not a dashboard perpetually stuck at 100%, but a team that knows **what it protects, what remains unproven, where bypasses could sit, and what actions are required before release**. When coverage is measured continuously with least privilege, secure defaults, defense in depth, and fail-secure principles, architectures gain empirical verification instead of resting on design claims alone.
