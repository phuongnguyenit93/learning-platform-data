# Post-change review: Evidence-based post-change evaluation in Security Assurance

## 1. What is a post-change review?

**Post-change review** (abbreviated **PCR** in this lesson) is a structured activity to verify whether **an actually deployed change achieved its objective, kept security controls in the expected state, introduced no unacceptable risks, and has sufficient evidence to support a post-review decision**.

A change may be an application update, IAM policy edit, Kubernetes configuration change, database upgrade, secret transfer, routing change, SIEM rule adjustment, or vendor change. That change may have passed approvals, pre-deployment tests, and received `SUCCESS` from CI/CD. However, those results prove only part of the **deployment process**—not yet that the post-change system **meets business and security objectives**.

In the **Change assurance** chapter of the **SECURITY_SECURITY_ASSURANCE** module, the goal is building evidence-backed capability to evaluate whether systems satisfy requirements and security controls—from risk analysis through testing, auditing, monitoring, and remediation. Post-change review connects **pre-change intent and approval** with **actual post-change state, behavior, and risk**.

### An opening scenario

A pull request is approved to reduce permissions of a CI/CD service principal. The pipeline reports successful deployment, and the policy is updated in the repository. Operations marks the change `DONE`.

However, upon post-review, the reviewer finds the service principal still holds dangerous privileges through **another role at runtime**; previously issued tokens/sessions may still work; and monitoring missed the new IAM change event. Thus, "deployment succeeded" **does not mean "least privilege control was restored."**

Post-change review must compare **expected versus observed**, test within the right scope, detect deviations, evaluate rollback/remediation decisions, and preserve an auditable evidence chain.

### Learning objectives

After this lesson, learners can:

1. Distinguish post-change review from post-deployment verification, change approval, post-implementation review, and incident postmortem.
2. Design verifiable **review criteria** before deployment.
3. Define review scope, timelines, baselines, owners, data sources, and post-change observation windows.
4. Inspect change impacts on **confidentiality, integrity, availability**, IAM, logging/detection, data protection, and recoverability.
5. Define **PASS, FAIL, UNKNOWN, exception** criteria and escalation/rollback workflows.
6. Collect evidence from repositories, CI/CD, cloud/Kubernetes, runtime states, tests, monitoring, and business acceptance.
7. Produce traceable post-change review records, findings, and remediation/retesting.
8. Use review outcomes to improve change controls and continuous security assurance.

## 2. Distinguishing activities in the change lifecycle

| Activity | Primary question | Output | Limitations |
| --- | --- | --- | --- |
| **Pre-change assessment** | What does the change intend, and what risks/dependencies exist? | Risk assessment, plan, test and rollback criteria | Does not yet show post-change production state |
| **Change authorization** | Who may execute, when, and under what conditions? | Approval and change window | Approval does not prove proper deployment |
| **Implementation/deployment** | Were the artifact, config, or commands applied? | Deployment logs, PR, IaC revision | Green pipeline does not guarantee effective runtime/security |
| **Post-deployment verification** | Did immediate post-deploy smoke/health checks pass? | Runtime readback, smoke tests | Can miss delayed faults, security issues, and business impacts |
| **Post-change review** | Did original objectives, controls, risks, and review-window outcomes pass? | Criteria-based verdict, evidence, findings, learning | Conclusion remains bounded to scope/time window |
| **Post-implementation review (PIR)** | Did the change deliver expected benefits/outcomes and execute well operationally? | Review of effectiveness, impact, cost, and lessons | Without security tests, a general PIR lacks sufficient assurance |
| **Incident postmortem** | Why did an incident happen and what must change to prevent recurrence? | Timeline, causal analysis, corrective actions | Not every change triggers an incident |
| **Continuous monitoring** | Do controls stay effective after review? | Drift, regressions, alerts, trends | Monitoring does not replace reviews with decisions and owners |

In many organizations, "post-change review" and "post-implementation review" may be used closely together. **In this lesson, PCR focuses on proving post-deployment outcomes and security assurance for a change**, which can serve as the specialized security portion of a PIR.

**Never rely on "zero incidents in 24 hours" as sole evidence**: incidents may simply not have triggered yet, detectors might have lost sources, or attack preconditions may not have arisen.

## 3. Which changes require post-change review?

Depth, timing, and reviewers should follow the change's **risk tier**. A typo fix in public documentation and a production IAM organization policy edit do not require the same test battery.

### Change categories

| Category | Examples | Appropriate review depth |
| --- | --- | --- |
| **Application release** | Authorization logic, APIs, libraries | Functional + abuse-case + security regression |
| **Identity and access** | IAM roles, SSO, federation, secrets | Effective permissions, unauthorized access negative tests |
| **Infrastructure/IaC** | Cloud networking, Kubernetes policies, storage | Drift, runtime config, network/data-plane verification |
| **Data/DB** | Schemas, migrations, retention, encryption | Integrity, compatibility, backup/restore readiness |
| **Logging/detection** | Parsers, source onboarding, alert routing | Source-to-sink canary, detection tests, missing-source |
| **Network and resilience** | DNS/LB, failover, DR architecture | Routing, traffic isolation, RTO/RPO/rollback |
| **Supply chain** | Base images, CI/CD runners, artifact registries | Version/digest/provenance, secret scopes, vulnerabilities |
| **Third-party integration** | OAuth apps, vendor APIs, subprocessors | Data flows, contracts/CUECs, permissions, monitoring |
| **Emergency change** | Hotfixes during incidents | Reconstruct approvals, deferred tests, retrospective review |

**Risk-based review** does not mean skipping review entirely for low-risk changes. Organizations can use automation and policy-based sampling. When changes touch **privileged access, sensitive data, shared controls, trust boundaries, or core business dependencies**, apply deep assurance and independent review.

## 4. Defining review scope and change boundary

A credible PCR clearly states **which change was assessed on which asset set**, rather than broadly claiming "release looks good."

### Mandatory scope dimensions

- **Change ID / version:** ticket, PR, build/run ID, release tag, commit hash, or digest.
- **Change intent:** problem solved, security requirement, or business outcome.
- **Environment:** staging, canary, production, DR, accounts/clusters/tenants.
- **Assets/identities:** systems, workloads, APIs, databases, service principals, policy bindings.
- **Data:** data types, purpose, storage/transfer mechanisms, affected subjects.
- **Dependencies:** IdP, KMS, storage, queues, DNS, vendors, audit pipelines.
- **Population:** counts of users, customers, regions, requests, and in-scope assets.
- **Time window:** deployment, immediate checks, stability observation, and review cutoff.
- **Controls in scope:** authorization, logging, encryption, recovery, config baselines, etc.
- **Exclusions/assumptions:** intentional bounds, insufficient access, or untestable areas.

### Two directions to examine

**From requested change:** did the exact planned artifacts, resources, and permissions change? **From actual impact:** which dependent systems or shared controls were affected that the original ticket failed to mention?

For instance, a PR modifying a SIEM parser can impact **multiple detection rules** sharing that parser. If PCR inspects only the rule mentioned in the request while ignoring other rules, it can miss serious regressions.

## 5. Defining review criteria before deployment

A common mistake is **waiting until after deployment to set success criteria**. Teams may then inadvertently pick favorable metrics and ignore failure conditions.

A PCR plan should define:

1. **Approved baseline:** requirement versions and control IDs.
2. **Target state:** expected technical state and scope.
3. **Business acceptance:** minimum required functions and service levels.
4. **Security acceptance:** relevant IAM, audit, crypto, network, integrity, privacy, and recovery gates.
5. **Observability:** metrics, logs, alert routes, and measurable evidence.
6. **Test plan:** positive, negative, boundary, failure-mode, regression, data validation.
7. **Thresholds:** pre-approved thresholds; alert noise, latency, error budgets per service.
8. **Time horizon:** immediate checks plus observation window for delayed symptoms.
9. **Decision logic:** when to accept, hold, remediate, roll back, or escalate to incident.
10. **Owners and authority:** implementer, reviewer, business owner, risk/change approver.

If criteria change mid-review, **version the update and approve the rationale**—never quietly lower thresholds to flip FAIL into PASS.

## 6. Turning objectives into review claims

Rather than asking "is the change OK?", state **falsifiable claims**.

| Claim ID | Assertion to prove | Required checks |
| --- | --- | --- |
| **PCR-01** | Deployed artifact matches approved version | Git/CI/CD provenance, runtime digest/revision |
| **PCR-02** | Actual scope does not exceed approved change scope | Inventory, IaC plan vs. runtime diff, change logs |
| **PCR-03** | Relevant security baselines are preserved or improved | Control readback, negative tests, config drift |
| **PCR-04** | Business-critical functionality operates properly | End-to-end workflows, business owner acceptance |
| **PCR-05** | No unauthorized access paths or privileges introduced | IAM effective permissions, network/API abuse tests |
| **PCR-06** | Logging, detection, and auditing remain effective | Source-to-sink canary, rule regressions, alert delivery |
| **PCR-07** | Data is not corrupted/duplicated/lost outside accepted thresholds | DB integrity, transaction reconciliation, queue offsets |
| **PCR-08** | Stability/performance within review window meets thresholds | Error/latency/availability metrics, baseline comparison |
| **PCR-09** | Recoverability and rollback still meet requirements | Restore/failover readiness, rollback validation |
| **PCR-10** | Deployment path and approvals are auditable | Decision/change records, raw evidence, timestamps |
| **PCR-11** | New findings are triaged/routed properly | Gap register, owners, risks, due/retest plans |
| **PCR-12** | Conclusion has explicit scope, limitations, and approver | Review verdict, evidence index, sign-off |

**Not every PCR requires all claims**. Select mandatory claims by risk and change type; document why omitted claims are N/A. An overly broad claim like "no security regressions" cannot be proven with a handful of smoke tests.

## 7. Establishing a comparison baseline before deployment

**Before-state evidence** grounds what actually changed. Without it, reviewers struggle to tell change impact apart from pre-existing issues.

### Recommended baseline captures

| Category | Pre-change data | Purpose |
| --- | --- | --- |
| Code/artifact | Approved commits, image digests, SBOM/provenance if available | Pinpoint deployed release and delta |
| Runtime config | IAM/RBAC, firewalls, cloud/K8s resource states | Compare actual drift |
| Topology | Services, regions, dependencies, data flows | Determine blast radius |
| Security controls | MFA, auditing, crypto, WAF, network policies | Catch weakened controls |
| Telemetry | Log source counts, health, routing, parser versions | Catch post-change visibility loss |
| Business metrics | Error rates, latency, throughput, transaction success | Compare behavior under equivalent conditions |
| Data | Schema revisions, watermarks, migration checkpoints | Verify integrity/rollback |
| Recovery | Restore points, backup health, rollback runbooks | Reduce risk when reverting changes |
| Risk/exception | Findings, known gaps, accepted risks | Separate legacy issues from new regressions |

**The baseline may already contain flaws.** PCR must separate "pre-existing" from "change-induced"; however, an already failing control must never be graded PASS simply because it is **no worse than before**. Raise a finding and handle it per baseline requirements.

## 8. Timeline for post-change evaluation

Reviews can span multiple verification rounds; not every risk manifests right at deployment completion.

| Milestone | Meaning | Evidence |
| --- | --- | --- |
| `T_approve` | Change approved | Authorization, scope, conditions |
| `T_start` | Change window starts | Change timeline |
| `T_deploy` | Artifact/config application begins | CI/CD events, IaC apply logs |
| `T_runtime` | Runtime revision appears accurately on target assets | Config readback, deployment state |
| `T_smoke` | Smoke and health tests finish | Test IDs and results |
| `T_security` | Security control/regression checks finish | IAM/crypto/logging/security tests |
| `T_business` | Business confirms functions and service levels | Acceptance record |
| `T_observe_end` | Approved observation window ends | SLO/error/alert/reconciliation reports |
| `T_review` | Reviewer issues evidence-backed verdict | Review report, findings, and sign-off |

### Designing observation windows

- **IAM changes:** part of the effect is immediate, yet active sessions/tokens or scheduled jobs may persist post-deploy.
- **Parser/detection changes:** run direct immediate tests and watch event cadence and missing-source alerts over an appropriate window.
- **Database migrations:** inspect transaction consistency and scheduled batch jobs post-change.
- **Backup/DR changes:** wait through a backup cycle or run an authorized restore test; "first night without errors" is not enough.
- **TLS/certificate changes:** test clients, trust chains, expiration, renewal, and handshakes across critical flows.

**Review completion time does not necessarily close all findings.** A review verdict can be FAIL/PENDING when long-term remediation is needed; track actions through retesting.

## 9. End-to-end post-change review workflow

```mermaid
flowchart TD
    A["Approved change plan + baseline + criteria"] --> B["Deploy within change window"]
    B --> C["Collect before/after state and provenance"]
    C --> D["Verify runtime revision + scope"]
    D --> E["Business + security + data + telemetry tests"]
    E --> F["Observe metrics and latent regressions"]
    F --> G{"Sufficient reliable evidence?"}
    G -->|No| H["UNKNOWN: collect evidence / escalate"]
    G -->|Yes| I{"Mandatory criteria met?"}
    I -->|Yes| J["VERIFIED: approval + monitoring follow-up"]
    I -->|No| K["FAIL: risk/impact analysis"]
    K --> L{"Rollback/containment safe?"}
    L -->|Yes| M["Execute per approved runbook + retest"]
    L -->|No| N["Mitigation/remediation + risk decision"]
    H --> O["Findings and supplemental verification plan"]
    N --> O
    M --> P["Reassess scope & controls"]
    O --> P
    P --> G
    J --> Q["Archive evidence + update change assurance baseline"]
```

### Step-by-step execution

1. **Link change ID to plan:** verify baseline version, purpose, risk assessment, approved window, and test criteria.
2. **Compare deployment to intent:** which commit/digest/version actually ran, which assets changed, and were there unplanned steps?
3. **Runtime readback:** retrieve real states of policies, workloads, databases, networking, and integrations in scope.
4. **Business and security testing:** run approved suites, capture negative/edge cases, data, and telemetry.
5. **Targeted observation:** measure metrics across the time window, seasonality, traffic levels, and change footprint.
6. **Classify deviations:** pre-existing, change-induced, unrelated, inconclusive, or needing investigation.
7. **Issue decision:** verified, hold/unknown, rollback, remediation, or emergency escalation.
8. **Archive records and follow up:** evidence, findings, owners, deadlines, retests, and new review triggers.

Every step must carry **asset IDs and timestamps**, rather than trusting aggregate dashboards that may omit assets.

## 10. Verifying exact artifacts and runtime state

A critical error is **evaluating the source repository rather than running state**.

### Minimum checks

- **Source revision:** PR/reviews, commits, release tags, signed artifacts where applicable.
- **Build identity:** pipeline runs, approved build provenance, dependencies/digests.
- **Deployment identity:** environments, namespaces/accounts, rollout percentages, change windows.
- **Runtime identity:** actual image digests, binary versions, policy revisions, config hashes, role bindings.
- **Drift/out-of-band changes:** who edited outside IaC/CI/CD; were post-deploy edits made?
- **Coverage:** targeted assets vs. actually updated assets.
- **Rollout consistency:** did every replica/worker/job pull the exact new version or do old copies remain?

### Kubernetes example: read-only observation in authorized environments

```bash
# Verify cluster context before reading state.
kubectl config current-context

# Inspect workload, replica, and image status in a specific namespace.
kubectl get deployments -n payments -o wide
kubectl get pods -n payments -o wide
kubectl get deployment payment-api -n payments -o yaml

# Observe Kubernetes rollout completion condition.
kubectl rollout status deployment/payment-api -n payments --timeout=30s

# Read related events to understand rollouts/restarts.
kubectl get events -n payments --sort-by=.metadata.creationTimestamp
```

These sample commands perform **observation/readback** yet may still require permissions and cost awareness; never copy raw YAML containing secrets or sensitive annotations into broadly shared reports. Passing `rollout status` does not verify IAM, data, crypto, business flows, or detectors.

With cloud IaC, **plan/apply success** is insufficient: cross-check cloud provider readbacks in the right accounts/regions, and verify effective policies and actual access paths.

## 11. Security baselines and post-change policy drift

A change can function cleanly yet introduce **configuration drift** away from security standards.

| Control | Potential deviation | Required PCR test |
| --- | --- | --- |
| IAM/RBAC | Expanded privileges, new role bindings, loosened federation trust | Effective permission readback, least-privilege review |
| Network | Public ingress or firewall egress widened | Network state diff, negative reachability tests |
| TLS/crypto | Wrong certificates, weak protocols, disabled encryption | Runtime TLS/encryption verification |
| Secrets | Tokens placed into environment variables/logs improperly | Secret reference review, log exposure checks |
| Audit | Logging disabled, retention or delivery altered | Source-to-sink canary, retrieval, config readback |
| Detection | Rules/parsers disabled or fail to match new events | Regression tests, alerts routed |
| Data protection | New data categories sent to unapproved vendors | Data-flow diff, DPA/Privacy review if needed |
| Build/supply chain | Artifact lacks approved digest/source | Provenance/SBOM/signature checks per policy |
| Backup/DR | Retention, key access, restore points impacted | Restore/read checks, DR dependency review |
| Workload/runtime | Security contexts or default privileges shifted | Container/host admission, privilege tests |

Never conclude **"no security regression"** from a configuration diff alone without running mandatory behavioral tests. Nor must every control be scanned exhaustively for every change; review depth should match **change impact analysis**.

## 12. Functional regression and security regression: equally critical

A security change may block unauthorized behavior yet also **block legitimate transactions**, causing an availability incident. Conversely, a performance optimization may keep the API fast yet **skip authorization**.

### Positive/negative test matrix

| Subject | Positive test | Negative/abuse-case test | What it proves |
| --- | --- | --- | --- |
| API authorization | Valid user reads resources in own tenant | Tenant A user cannot read/modify tenant B | Tenant and object isolation |
| IAM role change | CI/CD still executes approved deploy actions | Cannot create wildcard policies/credentials improperly | Least privilege without breaking valid flows |
| Kubernetes policy | Valid workloads pass admission | Unapproved privileged pods are rejected | Enforcement and scope |
| Network change | Service receives traffic from valid path | Management ports are not public | Controlled reachability |
| Logging/parser | Real events traverse collector/parser/sink | Schema mismatch/missing-source triggers alerts | Visibility without false green |
| Data migration | Valid transactions read/write properly | No orphans/duplicates or version mismatches | Integrity/compatibility |
| TLS/certificate | Authorized clients complete handshake | Untrusted certs/endpoints are rejected | Security and interoperability |

**Positive tests** verify allowed operations keep working; **negative tests** verify prohibited actions are genuinely blocked. Run both **safely and in authorized environments**, never using real customer data to simulate unauthorized access.

## 13. IAM, sessions, and privileged changes: what to verify afterward

For identity/permission changes, inspect beyond policy comparison to examine **effective permissions and previously issued sessions**.

### Checklist

1. Locate exact principal IDs, role IDs, groups, federation trusts, and service accounts.
2. Compare approved rights against **effective permissions**, including grants via multiple roles/groups.
3. Check whether new permissions exceed scope or create privilege escalation paths.
4. Check MFA/session policies on relevant authentication paths.
5. For token rotation/revocation, verify old sessions or credentials are invalidated as required rather than remaining active.
6. Verify legitimate automation and batch jobs with positive tests.
7. Test prohibited actions within authorized test accounts/environments.
8. Inspect the change audit trail: actor, time, approvals, and alert delivery.
9. Hunt for out-of-band grants or post-change drift.
10. Document limitations: API/control plane latency, token caches, incomplete read rights.

### Example

A PR tightens a role from `admin:*` down to three specific permissions. Post-deploy readback shows the new policy accurately applied, yet the principal remains a member of a group holding a broad role. PCR-01 on artifact deployment can PASS; **PCR-05 on least privilege FAILS**. Never conclude the "IAM change succeeded" for security objectives while effective permissions stay overly broad.

## 14. Logging, monitoring, and detection post-change

Changes easily disrupt monitoring in subtle ways: applications stay up, ingestion dashboards still show logs, yet **data for critical detection scenarios disappears**.

### Typical scenarios

- Event schemas rename fields; legacy parsers drop events or mis-map actor/resource.
- Collector upgrades lose a permission needed to read an audit source.
- Network policies block traffic to log sinks.
- Sampling/retention configs change unintentionally.
- A production namespace/account drops out of monitored inventory.
- Alert rules are disabled/suppressed or fail to route to on-call.
- Timestamps or timezones shift, distorting latency and correlation.

### Mandatory evidence when changes affect telemetry

| Layer | Test | Evidence |
| --- | --- | --- |
| Source | Required event classes are actually generated | Source event ID and timestamp |
| Transport | Events reach collector/queue | Delivery/ingest event ID |
| Parser/schema | Required fields extract accurately | Normalized record, parser version |
| Detection | Rules match valid cases without improper suppression | Analytic test ID and alert |
| Routing | Alerts reach right channel/responder | Receipt/ack/ticket ID |
| Missing-source | Source loss/lag/schema mismatch detected | Failure-mode test and monitoring alert |
| Retention/retrieval | Events remain queryable per policy | Retrieval query and evidence |
| Coverage | Asset/event lists reconcile against independent inventory | Reconciliation result |

**Zero post-change alerts** does not prove detectors are healthy. You may need to **generate an authorized canary event** to prove the full path, alongside negative tests to prevent false alerts on approved activities.

### A pitfall with metrics

Counter `events_ingested_total` may keep climbing simply because unrelated events keep arriving. That **does not prove** IAM trust update events still parse properly. Break metrics down by source, event type, schema version, parser outcome, and scenario.

## 15. Data migrations, schemas, and data integrity

Data-layer changes represent **persistent state changes** that code rollbacks often cannot undo.

### Critical risks

- Data loss/truncation from type conversions or nullable/required changes.
- Schema/app version incompatibility during blue-green deployments.
- Migrations missed on one shard/tenant/region.
- Duplicate or mis-targeted backfills; replayed messages causing double processing.
- Broken referential integrity.
- Altered read/write/retention/row-level security rights.
- New triggers, indexes, or jobs causing latency and locking.
- Backups/restores incompatible with the new schema version.
- Sensitive data spilled into logs/temporary tables or unauthorized test environments.

### Layered post-change checks

| Layer | Evidence | Limitations |
| --- | --- | --- |
| Schema | Migration revision, columns, constraints, indexes | Right schema does not guarantee right data |
| Data | Checksums where suitable, row counts, referential checks | Equal row counts can still hide corrupted values |
| Transactions | Commit watermarks, idempotency/deduplication | Replay/backfill can trigger side effects |
| Application | Read/write/API/worker tests | Sampled tests do not cover every case |
| Security | RBAC/RLS, encryption, secrets, audits | Altered DB grants can expose data |
| Recovery | Backup validity, restore compatibility, rollback strategy | Backup job success does not prove restore works |
| Observability | Slow queries, locks, errors, lag, queue backlogs | Must compare against baseline under equivalent load |

### Illustrative read-only SQL queries

Assuming a PostgreSQL database where the operator holds read-only permissions in an appropriate environment:

```sql
-- Observe DB version and business status distribution results.
SHOW server_version;

SELECT status, COUNT(*) AS count_by_status
FROM public.orders
GROUP BY status
ORDER BY status;

-- Check example records missing parent references per business rules.
SELECT COUNT(*) AS orphan_items
FROM public.order_items AS i
LEFT JOIN public.orders AS o ON o.id = i.order_id
WHERE o.id IS NULL;
```

This is a **hypothetical schema**. `COUNT(*)` queries can be resource-heavy on large tables and unsuitable for arbitrary production runs. Select safe observation methods, authorized sample data, and accuracy criteria confirmed by the data owner. Never mark PASS from three sample queries alone.

## 16. Availability, SLOs, and performance impact

A change can preserve security controls while causing **unexpected outages or performance degradation**; this is also a risk that must be assessed.

### Sound before/after comparison

- Compare canary against control cohorts if available, under matching workloads.
- Account for **traffic mix, peak hours, cache warm-up, and external events** before attributing cause.
- Track appropriate metrics: error rate, p95/p99 latency, saturation, queue delay, throughput, transaction success, availability.
- Check instrumentation coverage: were metrics renamed or dropped after the change?
- Evaluate against approved **SLOs/error budgets** and change-plan thresholds.
- Never rely purely on averages: a small customer cohort or region may suffer severely while global averages look healthy.
- When verifying resilience, assess runbook/rollback readiness and business impact.

### A hypothetical example

Payment API defines post-change thresholds requiring canary error rates not to exceed baseline limits during observation. Aggregate system-wide metrics barely move, yet the 5% canary traffic sees a sharp error spike. **Never use aggregate metrics to mark PCR-08 PASS** when the plan requires canary-level evaluation.

## 17. Privacy, data flows, and third-party implications

Not every security change is purely technical configuration. A new feature can alter **data processing purposes, transfer flows, vendor permissions, or retention durations**.

For example, adding an AI subprocessor to a customer support app can affect:

1. Data categories transmitted to third parties.
2. DPA clauses and data-processing responsibilities.
3. Processing/storage regions and remote access.
4. OAuth/API permissions and new export paths.
5. Retention, deletion, training usage, and opt-out/disable options.
6. Privacy/security verification mechanisms per actual obligations.

PCR should compare **approved data flow** vs. **actual post-change data flow**, with owners and Legal/Privacy review when applicable. A provider holding a security certification does not automatically prove customer tenant configuration or new data usage is authorized.

**Never independently assert specific statutory applicability solely from server locations or customer addresses.** Determining legal applicability must rest on legal entities, activities, processing roles, scope, and effective statutes confirmed by Legal.

## 18. Supply-chain integrity and artifact provenance

PCR may need to verify the **actual source and contents of artifacts** post-change, especially in pipelines holding production deploy permissions.

### What to verify

- Does the running artifact match the approved **digest**?
- Did build pipelines/runners use proper identities and permissions?
- Were dependencies/base images altered outside change scope?
- Are attestations, signatures, and SBOM/provenance valid if required by policy?
- Did build/deploy secrets leak into logs or artifacts?
- Do runtime images and workload configs match security hardening?
- Did scanners scan the **exact deployed digest**, or only a mutable tag?
- Is there a rollback plan to a trusted artifact with compatible dependencies?

A `latest` tag is insufficient as a stable artifact identifier. If the reviewer checked a vulnerability report for an image different from what is running, PCR has not proven production state.

## 19. Rollback, roll-forward, and hard-to-reverse impacts

**Rollback** returns the system to a prior version/configuration within feasible limits. **Roll-forward** deploys a new fix to remediate the current state. Choosing between them depends on safety, integrity, data, and disruption levels.

| Decision | When appropriate | Watchouts |
| --- | --- | --- |
| **Rollback** | Effects are reversible and old version remains supported/safe | Sessions, DB schemas, event offsets, or secrets may not revert cleanly |
| **Roll-forward** | Old version has vulnerabilities or rollback causes data loss/incompatibility | Requires new change controls, testing, and risk review |
| **Containment** | Active danger requiring immediate exposure reduction | Does not replace fixing and retesting |
| **Feature disable/read-only** | Can restrict one feature to protect other business functions | Must check data/side effects and permissions |
| **Incident escalation** | Suspected compromise, data loss, or major impact | Preserve evidence, timeline, and response assignments |
| **Hold/observe** | Missing evidence with no immediate hazard; permitted by policy | Needs owner, deadline, monitoring, and escalation plan if risk rises |

### Rollback does not erase history

- Exposed tokens do not become secret again when code rolls back.
- Committed/updated transactions do not vanish automatically when swapping binaries.
- Temporarily opened network rules may have allowed access; inspect logs.
- Data already sent to vendors is not "recalled" merely by toggling a feature off.
- Database migrations may not be backward compatible.
- Unrecorded logs cannot be recovered simply by re-enabling collectors later.

After rollback, run **post-rollback verification** across business/security/data controls. A "rolled back" status **does not equal "safe."**

## 20. Reviewing emergency changes and deferred steps

An incident may demand an urgent hotfix, altering approval order or test scope under emergency change policy. Post-change PCR becomes even more critical.

### Mandatory post-emergency checks

1. Record **emergency rationale, incident ID, decision maker, and authorization** per permitted mechanism.
2. Reconstruct exact actions taken, including manual/out-of-band changes.
3. Identify **deferred controls/tests**, who owns completing them, and deadlines.
4. Compare runtime against baseline, rather than trusting ticket descriptions alone.
5. Inspect emergency permissions, break-glass credentials, firewall exceptions, and temporary monitoring.
6. Confirm availability, functional workflows, audit/security gates, and data integrity.
7. Monitor for delayed impacts and risks introduced during the outage.
8. Open findings/remediation for deviations and update incident learnings.
9. Revoke temporary permissions and configs once unnecessary, with factual evidence.
10. Document residual risk and report to appropriate authority.

**Emergency change does not mean "exempt from all controls."** It is an alternate authorized path that usually requires heightened post-review, never reduced traceability.

## 21. Root-cause analysis: did the change cause the fault or merely coincide?

When PCR uncovers an anomaly, reviewers must distinguish:

- **Change-induced regression:** evidence establishes causal link between change and fault.
- **Pre-existing defect:** control was already broken pre-change; PCR simply surfaced it.
- **Independent incident:** event unrelated directly to the change.
- **Interaction effect:** change triggered a latent bug or exposed an unknown dependency.
- **Indeterminate:** insufficient data to conclude.

### Investigation techniques

| Technique | How it helps | Limitations |
| --- | --- | --- |
| Timeline correlation | Aligns deployment events with fault onset | Correlation does not prove causation |
| Before/after diff | Pinpoints changed state | Baseline may be missing or flawed |
| Canary/control cohort | Compares impacted vs. unimpacted cohorts | Traffic/population differences add noise |
| Reproduction/test | Reproduces behavior safely in a lab | Test environments may be unrepresentative |
| Audit/change history | Finds out-of-band changes and actors | Logs may be incomplete/unreliable |
| Dependency analysis | Traces changes propagating through shared systems | Inventory may be incomplete |
| Root cause analysis | Separates immediate triggers from systemic causes | Avoid stopping at human error when process design is flawed |

**Blameless review** emphasizes systemic analysis, improvement, and transparent evidence; it never means waiving approvals, accountability, or privileged-operation controls.

## 22. Per-control review conclusions, not a single label

A PCR should record **per-control verdicts** alongside an **overall decision**. Never blend untested areas with passing ones.

### Per-check statuses

| Status | When used | Example |
| --- | --- | --- |
| **PASS** | Sufficient in-scope evidence proves criterion met | IAM effective permissions match approved role matrix |
| **FAIL** | Evidence shows mandatory criterion unmet | A production account lacks an audit source post-change |
| **UNKNOWN** | Check lacks data/permissions, untrusted sources, or incomplete coverage | Cannot query status of relevant subprocessor |
| **EXCEPTION** | Deviation validly accepted by risk owner within scope/expiry | Temporary restricted access path under approved plan |
| **NOT_APPLICABLE** | Rule inapplicable per scope and baseline with rationale | RTO test omitted for UI copy edit |

**EXCEPTION never turns FAIL into PASS.** A control can remain FAIL against requirements while a business decision permits conditional operation. UNKNOWN is likewise never PASS just because no alerts fired.

### Overall change-level verdicts

- **VERIFIED:** all mandatory conditions pass with proper evidence; limitations disclosed.
- **VERIFIED_WITH_NONBLOCKING_ACTIONS:** mandatory criteria pass, minor improvements assigned owners; never used to mask FAIL.
- **FAILED_REQUIRES_ACTION:** one or more mandatory criteria fail, requiring rollback, containment, remediation, or policy-compliant decision.
- **INCONCLUSIVE:** missing critical evidence; cannot conclude the change succeeded.
- **ROLLED_BACK_REVIEW_REQUIRED:** change was reverted/restricted yet post-state and historical impact must still be verified.
- **EMERGENCY_DEVIATION_UNDER_REVIEW:** deferred steps under review; must never report VERIFIED until conditions pass.

Organizations may name statuses differently, yet must **clearly define transitions, required evidence, and approval authority**.

## 23. Evidence packages for independent auditing

A post-change review must be more than an email saying "everything OK." It needs a **traceable evidence chain**.

### Recommended dossier contents

1. **Change request**: purpose, scope, business justification, risks, and baseline.
2. **Authorizations**: approver roles/identities, timestamps, conditions, urgent paths where applicable.
3. **Before-state**: inventory, configs, metrics, artifact revisions, security posture.
4. **Implementation record**: PRs, builds, release artifacts, rollouts, approvals, manual steps.
5. **After-state**: runtime configs/digests/policies, updated assets, and gaps.
6. **Functional verification**: positive/regression tests, business transaction outcomes.
7. **Security verification**: negative/abuse-case tests, IAM/crypto/logging/policy controls.
8. **Telemetry validation**: sources, pipelines, alert routing, observation-window monitoring.
9. **Data/recovery assurance**: reconciliation, data integrity, backup/restore/rollback where relevant.
10. **Findings**: deviations, impacts, owners, deadlines, mitigations, retests.
11. **Review decision**: verdict, limitations, uncertainties, business/security acceptance, timestamps.
12. **Follow-up**: monitoring, incident lessons, control/test plan updates, closure evidence.

### Provenance requirements

Evidence must capture **source system, timezone-aware timestamp, environment, asset IDs, collector/test versions, tester, outcome, and evidence reference**. Across multiple stores, index consistently by change ID.

**Hashes/checksums** support integrity; they do not prove original logs are accurate if sources failed or had gaps. Never embed raw tokens, credentials, customer data, or unnecessary exploit details in broadly shared reports.

## 24. RACI and post-change review approval authority

| Role | Primary responsibility | Evidence |
| --- | --- | --- |
| **Change owner** | Coordinates goals, scope, plan, readiness, and follow-up | Change record, milestones |
| **Implementer / Platform** | Deployment, runtime readback, rollback | Change/CI/CD/runbook logs |
| **Control owner** | Defines mandatory security criteria | Control baseline, acceptance matrix |
| **Security Assurance** | Independent assessment or method/evidence inspection per risk | Control verdicts, limitations |
| **Application QA** | Regression, API/data/functional tests | Test reports |
| **Data owner/DBA** | Data integrity, schema, consistency, and recovery evidence | Migration/reconciliation |
| **SRE/Operations** | Monitoring, SLOs, incident readiness, observation window | Metrics, alerts, observation reports |
| **Business owner** | Confirms business outcomes, service levels, and impact | Business acceptance |
| **Risk owner** | Decides residual risk/exceptions within authority | Risk decisions, expiry |
| **Legal/Privacy/Compliance** | Reviews obligations/contracts and data impacts when needed | Obligation reviews |
| **Incident commander** | Decides containment/rollback during emergencies per workflow | Incident timeline, approvals |

### Examples of separation of duties

- Implementers **own operational execution** yet should not self-approve high-risk controls lacking independent review.
- Security Assurance **verifies evidence and control objectives**, without replacing the business owner's functional sign-off.
- Risk owners **approve risk acceptance**, yet that decision never flips a FAIL control to PASS or waives statutory obligations.
- Change managers can confirm procedural compliance, while control owners remain accountable for security outcomes.

## 25. Raising findings and linking to remediation

A failing post-change review must generate **verifiable remediation work** instead of vague "monitor further" notes.

| Field | Content |
| --- | --- |
| `findingId` | Persistent ID across retest cycles |
| `changeId` | Change that surfaced or caused the issue |
| `controlId` / `baselineVersion` | Condition to satisfy |
| `expected` / `observed` | Clear discrepancy and observation source |
| `scope` | Assets, data, users, environments |
| `risk` | Impact, likelihood/exposure, owner |
| `causalAssessment` | Change-induced/pre-existing/unknown |
| `containment` | Immediate exposure-reduction action |
| `remediationPlan` | Root cause, fix, milestones, rollback |
| `acceptanceCriteria` | Retest criteria not altered arbitrarily |
| `evidenceRefs` | Raw records + test IDs |
| `status` | OPEN, IN_PROGRESS, PENDING_RETEST, VERIFIED, etc. |
| `dueAt` | Deadline per policy/risk; escalation |
| `closureApproval` | Authority closing the finding once evidence suffices |

**Never close a finding just because the fix PR merged.** Run proper retesting: verify runtime, control behavior, scope coverage, and recurrence monitoring. PCR is an input to the remediation lifecycle, not its end.

## 26. Change review in multi-asset and multi-version environments

Canary/blue-green/rolling releases often leave **multiple versions running concurrently**. PCR must preserve population denominators.

For example, out of 100 targeted pods, 95 run the new digest and 5 still run the old digest. **Rollout coverage = 95/100 = 95%** within test scope; if criteria require all pods, **PCR-01 cannot PASS full scope** even if canary succeeded.

Similarly:

- A cloud org has 8 production accounts, yet IAM policy updated on only 7.
- A multi-tenant SaaS has different feature flags enabled per customer.
- A database migration ran on 4 of 5 shards.
- A SIEM parser upgraded on only one data pipeline.
- A network policy applies only to namespaces carrying a new label.

**Never exclude un-updated assets from the denominator** just to report 100%. If a rolling rollout has not reached planned completion, mark review in progress; once past the acceptance gate, evaluate deviations strictly against criteria.

## 27. YAML template: post-change review plan

The schema below is a **hypothetical organization's learning convention**, not a configuration standard defined by NIST, ISO, or Kubernetes.

```yaml
postChangeReviewPlan:
  id: PCR-PLAN-PAYMENTS-01
  version: "1.0.0"
  changeId: CHG-2026-1128-07
  service: payment-api
  environment: production
  changeType: iam-and-application-release
  baseline:
    securityPolicyVersion: "sec-baseline-v5"
    architectureRevision: "arch-rev-31"
    assetInventoryRevision: "inventory-r42"
  ownership:
    changeOwner: Platform Engineering
    securityAssessor: Security Assurance
    businessAcceptor: Payment Operations
    riskOwner: Business Security Risk
  scope:
    environments: [production]
    components: [payment-api, payment-worker, cloud-iam]
    cloudAccounts: [prod-a, prod-b, prod-c]
  expectedOutcome:
    business: "payment and status query remain available"
    security: "privileges reduced; audit and detection continue working"
  mandatoryChecks:
    - id: PCR-01
      name: approved-artifact-and-runtime-version
      requiredEvidence: [commit-and-build, runtime-digest, asset-coverage]
    - id: PCR-03
      name: security-baseline-and-policy-drift
      requiredEvidence: [iam-readback, negative-access-test, config-diff]
    - id: PCR-04
      name: business-critical-functions
      requiredEvidence: [payment-flow-test, business-acceptance]
    - id: PCR-06
      name: audit-and-detection-pipeline
      requiredEvidence: [source-to-sink-canary, alert-receipt]
    - id: PCR-08
      name: post-change-stability
      requiredEvidence: [error-latency-by-cohort, observation-window]
  observation:
    startEvent: deployment-complete
    endCondition: "approved-window-and-late-jobs-reviewed"
    thresholdsRef: "evidence://pcr-plan/performance-thresholds"
  onMissingMandatoryEvidence: INCONCLUSIVE
  onMandatoryFailure: FAILED_REQUIRES_ACTION
  rollbackPlanRef: "evidence://pcr-plan/approved-rollback"
  closureRequiresSecurityReview: true
```

**Merely saving YAML does not mean the review happened.** Every check needs an evaluator, evidence collection method, scope, access permissions, and approved thresholds. Values like `prod-a` and `evidence://` are illustrative placeholders.

## 28. JSON example: review results containing both PASS and FAIL

The following simulates an IAM and app change that deployed cleanly yet broke auditing in one account.

```json
{
  "postChangeReviewId": "PCR-2026-1128-07",
  "changeId": "CHG-2026-1128-07",
  "service": "payment-api",
  "environment": "production",
  "releaseDigest": "sha256:illustrative-digest-not-real",
  "reviewedBaseline": "sec-baseline-v5",
  "approvedAt": "2026-11-28T08:30:00Z",
  "deployedAt": "2026-11-28T09:00:00Z",
  "runtimeVerifiedAt": "2026-11-28T09:15:00Z",
  "securityChecksAt": "2026-11-28T09:30:00Z",
  "observedUntil": "2026-11-28T11:30:00Z",
  "scope": {
    "cloudAccountsExpected": 3,
    "cloudAccountsWithRequiredAudit": 2
  },
  "controlResults": {
    "PCR-01": "PASS",
    "PCR-02": "PASS",
    "PCR-03": "PASS",
    "PCR-04": "PASS",
    "PCR-05": "PASS",
    "PCR-06": "FAIL",
    "PCR-08": "PASS",
    "PCR-10": "PASS"
  },
  "observations": {
    "deployment": "correct digest on all expected application instances",
    "business": "approved payment test cases passed",
    "security": "prod-c source event did not reach the audit sink"
  },
  "decision": {
    "verdict": "FAILED_REQUIRES_ACTION",
    "findingId": "PCR-FIND-034",
    "response": "approved-risk-based-containment-and-retest",
    "reviewer": "Security Assurance",
    "businessAccepted": true
  },
  "evidenceRefs": [
    "evidence://pcr-07/deployment",
    "evidence://pcr-07/runtime",
    "evidence://pcr-07/iam-negative-test",
    "evidence://pcr-07/audit-canary",
    "evidence://pcr-07/business-test"
  ],
  "followUp": {
    "owner": "Cloud Platform",
    "retestRequired": true,
    "closureStatus": "OPEN"
  }
}
```

**All data is hypothetical**. `cloudAccountsWithRequiredAudit = 2` out of 3 defined accounts shows the mandatory audit check FAILS. Any decision to continue conditional operation requires separate approval, yet **never flips PCR-06 to PASS**.

A real production review must retain **asset IDs, control test IDs, event timestamps, release provenance, and limitations** for reproducibility; summary JSON alone is insufficient.

## 29. Reporting SQL: changes lacking valid reviews

Assume an organization maintains two tables `changes` and `post_change_reviews` with a custom data model. This is **illustrative SQL**, not directly executable on any specific product.

```sql
-- List deployed production changes lacking a valid
-- VERIFIED review for the current revision.
SELECT
    c.change_id,
    c.service_id,
    c.environment,
    c.risk_tier,
    c.deployed_at,
    c.review_due_at,
    r.review_id,
    r.verdict,
    r.reviewed_at
FROM changes AS c
LEFT JOIN post_change_reviews AS r
  ON r.change_id = c.change_id
 AND r.release_revision = c.release_revision
 AND r.is_current = TRUE
WHERE c.environment = 'production'
  AND c.deployment_status = 'DEPLOYED'
  AND (
       r.review_id IS NULL
       OR r.verdict NOT IN (
         'VERIFIED',
         'VERIFIED_WITH_NONBLOCKING_ACTIONS'
       )
  )
ORDER BY c.review_due_at ASC, c.risk_tier;
```

This query does not verify review quality; it surfaces **records needing attention**. If a change rolled back, verdicts and versions must accurately capture historical outcomes. If `r.is_current` is faulty or `change_id` collides by org convention, reporting will skew as well.

### Finding reviews with mandatory control FAIL/UNKNOWN

```sql
SELECT
    r.review_id,
    r.change_id,
    x.control_id,
    x.result,
    x.evidence_ref
FROM post_change_reviews AS r
JOIN post_change_control_results AS x
  ON x.review_id = r.review_id
WHERE x.is_mandatory = TRUE
  AND x.result IN ('FAIL', 'UNKNOWN')
ORDER BY r.reviewed_at DESC, r.change_id;
```

Tables and fields like `post_change_control_results`, `is_mandatory`, and `evidence_ref` are **hypothetical models**; organizations must version mandatory rules by change type and actual baselines.

## 30. Pseudocode: supporting post-change review automation

Systems can automatically collect states and trigger tests, yet **must never auto-accept risk or draw conclusions broader than evidence supports**.

```text
function run_post_change_review(change_id):
    change = get_authorized_change(change_id)
    plan = get_approved_review_plan(change)

    if change is missing or plan is missing:
        return INCONCLUSIVE_WITH_ESCALATION

    actual_scope = reconcile_authoritative_inventory(
        plan.expected_assets,
        runtime_resources_for(change)
    )

    evidence = collect_approved_evidence(
        change_id,
        plan.baseline_version,
        actual_scope
    )

    results = {}
    for check in plan.mandatory_checks:
        if not evidence.sufficient_for(check, actual_scope):
            results[check.id] = UNKNOWN
        else:
            results[check.id] = execute_safe_check(
                check, actual_scope, evidence
            )

    record_review_evidence_and_versions(results, evidence)

    if any(results[x] == FAIL for x in plan.mandatory_checks):
        open_or_update_findings(change, results)
        request_authorized_containment_or_rollback_decision()
        return FAILED_REQUIRES_ACTION

    if any(results[x] == UNKNOWN for x in plan.mandatory_checks):
        request_missing_evidence()
        return INCONCLUSIVE

    if not plan.observation_window_is_complete:
        schedule_follow_up_observation()
        return INCONCLUSIVE

    require_independent_review_if_policy_says_so()
    require_business_security_acceptance()
    return VERIFIED_ONLY_AFTER_AUTHORIZED_DECISION
```

### Guardrails

- Automation must protect secrets and sensitive data; collect only minimum needed data.
- Lacking permission to query an asset ⇒ **UNKNOWN**, never "asset does not exist."
- Never flip verdicts to PASS when tests are skipped/canceled or infrastructure errors occur.
- Always bind outcomes to the **exact release revision and environment**.
- Never execute automated rollbacks or destructive migrations outside tested/approved runbooks.
- Never ignore confirmed findings just because the team decided to ship.
- When late events arrive, update evidence/versions and revisit prior decisions if warranted.

## 31. Case study A: IAM policy changed yet effective permissions remain overly broad

### Context

A platform team tightens the CI/CD service principal's IAM policy to satisfy least privilege. Change CHG-A is approved, pipeline succeeds, PR merges, and Terraform/config automation reports completion. The change owner prepares to close the record.

### Review plan and observations

| Component | Expectation | Observation |
| --- | --- | --- |
| Artifact | Approved policy revision and release | Accurate |
| Runtime | New role policy applied | Accurate |
| Effective permission | No out-of-scope admin rights remain | **Wrong:** principal still belongs to a broad-privilege group |
| Functional | Pipeline deploys valid workloads | Passes |
| Negative test | Principal cannot edit organization policies | **FAIL** |
| Audit | Privileged operations logged | Logs present |
| Scope | All principals sharing the IaC module reviewed | Another principal remains unchecked |

**Conclusion:** PCR-01 PASSES for deployment, PCR-05 FAILS on least privilege, and scope stays UNKNOWN for the unchecked principal. **Overall change is NOT VERIFIED**.

### Actions

1. Trace grant sources across roles, groups, and federation paths.
2. Update the approved permission model and strip unneeded grants.
3. Evaluate existing sessions/tokens; revoke per policy if needed.
4. Retest positive deployments and negative privileged actions.
5. Check all other principals sharing the IaC template.
6. Add policy-as-code and recurring access reviews to prevent recurrence.
7. Archive evidence and reviewer sign-off prior to closure.

**Lesson:** a change can deploy flawlessly yet fail its security control objective.

## 32. Case study B: SIEM parser update drops a detection class

### Context

On Nov 28, a collector is upgraded. Ingestion rates and dashboards look normal. Post-change review runs a canary suite covering routine IAM events and **IAM trust policy updates**.

Outcomes:

- Login and role creation events continue ingesting/parsing.
- Raw logs for trust policy updates exist at the source.
- Normalized events lack the `targetRole` field under the new schema.
- Detection analytics querying `targetRole` fail to generate alerts.
- Monitoring tracks only total log volume, missing parser field mismatches.

### Review matrix

| Claim | Verdict | Rationale |
| --- | --- | --- |
| Correct collector version | PASS | Runtime revision matches |
| Logging ingestion | PARTIAL within event scope | Data arrives yet semantic fields missing |
| Detection regression | FAIL | Mandatory scenario produces zero alerts |
| Monitoring completeness | FAIL/UNKNOWN per criteria | Schema break went unobserved |
| Business availability | May PASS | Service stays up yet does not offset missing detection |
| Overall mandatory security acceptance | FAILED_REQUIRES_ACTION | Cannot infer health from volume metrics |

### Remediation

Fix parser mapping, update schema contract tests, re-run events from source to sink through rules and alert routes; audit every analytic using the impacted field. Check whether **raw events still within retention can be replayed** across the blind spot, and disclose gaps if historical logs are gone.

**Lesson:** "no incidents" or a "green ingestion dashboard" never proves security regressions were ruled out.

## 33. Case study C: Database migration has valid schema yet flawed business logic

### Context

Order service modifies data types and normalizes an order-status table. Migration scripts succeed and service endpoints return 200, yet batch jobs run only overnight.

Post-review uncovers:

- A subset of historical records mis-mapped due to a legacy enum conversion bug.
- Row counts did not drop; before/after row-count checks stayed identical.
- An event queue replayed, double-processing several transactions.
- Application rollback cannot fix migrated data automatically.

### Why PCR cannot close immediately?

**PCR-07 on data FAILS** because business invariants and idempotency broke, even though schema and code versions match.

### Controlled action plan

1. Pause or throttle related jobs per approved runbook, preserving data and event logs for investigation.
2. Assess transaction impacts and authoritative sources for reconciliation.
3. Determine a controlled data **forward-fix** or snapshot restore per BIA/RPO if appropriate.
4. Verify corrected data against business rules, tenant scope, versions, and idempotency.
5. Verify audit/security controls and data access rights.
6. Retest the batch window and end-to-end transactions.
7. Document historical side effects and customer coordination needs if any.

**Lesson:** post-change review for migrations must target **data integrity and activity outside the smoke-test window**, not just whether the database came up.

## 34. Case study D: Emergency hotfix leaves temporary network rule open

An incident breaks a service, and ops opens a temporary network rule to restore internal connectivity. Emergency change rules permit action after incident authority approval within a narrow scope.

### Post-review uncovers

- Service recovered; business tests PASS.
- Actual rule opened a wider CIDR than stated in the approved runbook.
- After the incident, the rule was never revoked.
- No test confirmed management ports remained blocked from unintended sources.
- The change ticket omits why manual deviation occurred or an end time.

### Conclusion

The change **restored availability**, yet security PCR FAILS because network exposure exceeded approved scope. Fix the rule safely, inspect logs, run negative reachability tests, assess historical exposure, and add guardrails/expiries for temporary changes.

Do not reflexively "roll back all networking" if it risks severing essential management connectivity; execute the **approved containment/rollback runbook** and monitor impact.

## 35. Test plan for the post-change review program

A PCR program does not only test an application; it must test the **process's own ability** to catch regressions and missing evidence.

| Test ID | Scenario | Expected outcome |
| --- | --- | --- |
| **PCR-T01** | Deployed matching commit yet runtime runs a different image | Block PCR-01 from PASS |
| **PCR-T02** | 1/10 accounts missed in rollout despite CI/CD success | Scope gap detected and assessed |
| **PCR-T03** | IAM policy tightened yet inherited role remains broad | Negative/effective-permission test FAILS |
| **PCR-T04** | New API logic drops tenant isolation check | Authorization negative test FAILS |
| **PCR-T05** | SIEM parser receives logs yet drops critical field | Semantic detection regression FAILS |
| **PCR-T06** | Collector drops one source during change | Missing-source/coverage alert and UNKNOWN/FAIL |
| **PCR-T07** | DB migration preserves row counts yet corrupts enums | Business integrity test catches it |
| **PCR-T08** | Scheduled job runs only after 24 hours | Observation plan keeps follow-up; does not close early |
| **PCR-T09** | Canary errors spike while global average stays normal | Cohort-level review detects it |
| **PCR-T10** | Change rolls back yet old tokens remain active | Post-rollback security check does not PASS |
| **PCR-T11** | Emergency hotfix lacks post-review of deferred controls | PCR opened with clear owner and deadline |
| **PCR-T12** | Security control was pre-existing FAIL | Not called a new regression yet still opens finding |
| **PCR-T13** | Vendor changes data processing region post-release | Data-flow/Legal/Privacy review triggered |
| **PCR-T14** | Approval missing or outside change window | PCR-10 finding, policy escalation |
| **PCR-T15** | Reviewer lacks permissions to read logs | Mark UNKNOWN; do not infer from zero alerts |
| **PCR-T16** | Mandatory PCR FAILS yet business owner wants to keep release | Separate risk decision; never flip verdict to PASS |
| **PCR-T17** | Fix merged yet un-retested | Finding stays OPEN/PENDING |
| **PCR-T18** | Change touches multiple concurrently running versions | Review across full version/population scope |
| **PCR-T19** | Evidence link expires after review period | Retrieval test catches it; preserve per policy |
| **PCR-T20** | Fixed control drifts back out of compliance the next day | Monitoring triggers reopen or reassessment |

### How to run workflow tests

1. Build **test fixtures** with approved plans, baselines, synthetic asset inventories, and non-sensitive data.
2. Simulate PASS, FAIL, UNKNOWN, and out-of-scope authorization scenarios.
3. Verify rules selecting mandatory tests by change type/risk tier.
4. Run boundary/regression tests on versions, populations, and time windows.
5. Verify reviewer decisions, escalations, safe rollback routing, and evidence indexing.
6. Ensure no branch lets **UNKNOWN or EXCEPTION collapse into PASS**.
7. Raise a process finding if automation misses a change or mis-assigns status.
8. Fix rules, version them, and retest.

Process testing does not prove a live production system is secure; it proves the **PCR tool/process** detects conditions and drives decisions per policy.

## 36. Metrics for evidence-based change assurance

| Metric | Definition | Pitfalls to avoid |
| --- | --- | --- |
| **Eligible change review coverage** | PCR-eligible changes with valid reviews / total PCR-eligible changes | Do not exclude emergency/out-of-band changes from denominator |
| **Mandatory security verification coverage** | Mandatory control checks with sufficient evidence / total change–control pairs | Having evidence differs from PASS |
| **Verified review rate** | PCRs VERIFIED across full criteria / completed PCRs | Never merge exceptions and UNKNOWNs |
| **Post-change regression rate** | Changes causing evidenced regressions / relevant change set | Account for detection sensitivity and sampling |
| **Change-related incident rate** | Incidents linked to changes / change scope | Not every incident near a change timestamp is caused by it |
| **Rollback rate** | Rolled-back changes / deployed changes | Rollback is not inherently bad; sometimes it is the safest call |
| **Time to detect regression** | From change-induced fault to detection, when measurable | Start timestamp may be uncertain |
| **Time to verify remediation** | From finding to passing retest and reviewer approval | Differs from "time to merge fix" |
| **Evidence completeness** | PCRs with complete source/version/scope/time/test/decision | Does not prove all controls are effective |
| **Control coverage drift** | New asset/control pairs lacking verification | Denominator must come from inventory |
| **Emergency retrospective completion** | Emergency changes completing PCR on time | Do not check merely whether tickets closed |
| **Observed security exceptions** | PCRs carrying active deviations/risk acceptances | Display expiry and owner |
| **Evidence freshness** | Age and representativeness after relevant changes | Fresh test in the wrong environment remains weak |
| **Post-review recurrence** | Regressions recurring after verified closure | Requires monitoring with sufficient sources |

### Ratio example

Suppose **40 changes** require PCR in the period: 25 VERIFIED, 5 VERIFIED_WITH_NONBLOCKING_ACTIONS (all mandatory tests pass), 4 FAILED_REQUIRES_ACTION, 3 INCONCLUSIVE, and 3 unreviewed.

If **review completion with valid decision** is defined as 25 + 5 + 4 + 3 = **37/40 = 92.5%**, **verified outcome** is still only 25 + 5 = **30/40 = 75%** over PCR-eligible changes. **The three INCONCLUSIVE reviews must never count as verified**. High review completion does not mean 92.5% of changes are safe.

Stratify metrics by change risk tier: one Critical FAILED change warrants more attention than many Low VERIFIED changes.

## 37. Common anti-patterns

1. **Closing reviews on green CI/CD:** proves tool execution, not runtime security.
2. **Omitting before-state:** makes isolating regressions and blast radius difficult.
3. **Defining PASS post-test:** cherry-picks easy metrics or drops mandatory criteria.
4. **Checking one asset and generalizing to production:** lacks independent inventory/denominator.
5. **Testing only happy paths:** skips negative authorization tests and failure modes.
6. **Treating zero incidents as safe:** telemetry may be dead or attackers haven't struck yet.
7. **Watching only log volume:** parser semantics/detection rules may be broken.
8. **Ignoring stale sessions and tokens:** IAM changes have not fully taken effect.
9. **Ignoring permission inheritance:** tightening one role leaves broad effective privileges.
10. **Counting only DB rows:** data can be wrong, duplicated, or broken relationally.
11. **Ending reviews too early:** batch jobs, rotations, retention, or drift emerge later.
12. **Comparing metrics across unequal load/seasonality:** misattributes causality.
13. **Assuming rollback clears all risk:** data, rights, secrets, and history do not revert automatically.
14. **Skipping retests post-rollback:** old versions may be incompatible or insecure.
15. **Ignoring IaC/runtime drift:** repo and production diverge.
16. **Not tracking out-of-band/manual changes:** urgent actions go unrecorded.
17. **Treating exceptions like control PASS:** confuses risk acceptance with security assurance.
18. **Automation flipping UNKNOWN to PASS:** missing permissions/sources are blind spots.
19. **Ignoring shared dependencies:** parsers, KMS, DNS, or IdP affect multiple services.
20. **Replacing tenant evidence with vendor attestations:** a good provider does not prove customer config is right.
21. **Dropping evidence provenance:** screenshots lacking asset/time/version are hard to audit.
22. **Lacking independent authoritative reviewers:** implementers self-certify Critical controls.
23. **Conflating pre-existing and change-induced:** misdirects RCA or overlooks legacy findings.
24. **Counting "review done" KPI as compliance:** masks FAIL/INCONCLUSIVE outcomes.
25. **Failing to track remediation/retesting:** post-change reviews become toothless paperwork.
26. **Using one test suite for all changes:** misses IAM, data, crypto, and DR specifics.
27. **Ignoring privacy/data-flow impacts:** new features ship data outside approved bounds.
28. **Failing to bound claim confidence:** staging tests do not automatically prove production.
29. **Ignoring artifact integrity:** mutable tags shift or builds mismatch releases.
30. **Failing to feed findings into control improvements:** identical mistakes repeat across changes.

## 38. Practical exercises and self-assessment questions

1. Write a one-sentence definition of post-change review and contrast it with post-deployment smoke testing.
2. A deploy reports SUCCESS, yet one replica runs the wrong image digest. Write PCR-01 expected, observed, verdict, and evidence.
3. An IAM policy is tightened, yet the principal retains inherited permissions. Design positive and negative tests.
4. Explain why a dashboard reading `0 alerts` post-deploy does not prove detection still works.
5. A collector upgrades versions; log volume stays steady yet IAM trust rules stop alerting. Build source-to-sink and parser regression tests.
6. A product adds an OAuth integration with a new vendor. How must scope, data flows, privacy, token scopes, and contracts be checked?
7. A DB migration keeps 10 million rows before and after. How could it still FAIL integrity? Propose three business invariants.
8. Changing DNS/load balancers leaves long-lived clients pinned to old endpoints. Which evidence must PCR capture?
9. An emergency change uses a break-glass identity and leaves it active. Write a finding plus remediation/retest.
10. Business metrics PASS yet an audit source in one production account drops. What is the overall verdict when auditing is mandatory?
11. A change rolls back, yet legacy session tokens remain valid. Distinguish historical vs. current risk.
12. Out of 100 pods, 95 run the new digest and 5 run the old one; compute rollout coverage and evaluate against a 100% target.
13. A PCR has three mandatory controls PASS, one FAIL, and one UNKNOWN. Can it receive VERIFIED_WITH_NONBLOCKING_ACTIONS?
14. Design a RACI covering change owner, implementer, security assessor, data owner, business owner, and risk owner.
15. A change raises p99 latency in the 5% canary while app-wide metrics stay green. Analyze how to verify.
16. Draft a YAML review plan for a Kubernetes admission policy change plus three negative tests.
17. Draft a JSON PCR result showing artifact PASS, IAM PASS, logging FAIL, business PASS, with a linked finding.
18. A change lacks a pre-deploy baseline config. What verdict applies, and what supplemental sources can help?
19. Define `T_deploy`, `T_security`, `T_business`, and `T_observe_end` for a batch-oriented service.
20. Propose conditions ensuring review closes only after scheduled batch jobs run.
21. A vendor swaps subprocessors after feature launch. Distinguish contract obligations, security controls, and Legal/Privacy assessment.
22. A PR edits a SIEM parser affecting 50 analytics. How do you scope look-across checks and regressions?
23. Design a safe rollback plan for a service with a non-backward-compatible database schema migration.
24. A team keeps only dashboard screenshots. Design an evidence index enabling auditors to trace to raw events.
25. PCR uncovers a vulnerability that predated deployment. Must a finding be raised, and how should `causalAssessment` be marked?
26. Why does `time to close ticket` not represent `time to verify remediation`?
27. Write SQL to surface deployed production changes lacking a VERIFIED PCR under a hypothetical data model.
28. A production reviewer lacks read access to SIEM in a second region. Why is the status UNKNOWN rather than NOT_APPLICABLE?
29. Design automation tests preventing exceptions/UNKNOWN from flipping to PASS.
30. In the IAM case study, propose CI/CD checks preventing the same failure from recurring.
31. In the DB migration case study, explain why application rollback does not automatically restore transaction integrity.
32. Given 40 changes: 25 VERIFIED, 5 VERIFIED_WITH_NONBLOCKING_ACTIONS, 4 FAILED, 3 INCONCLUSIVE, 3 unreviewed. Compute review completion and verified outcome per the lesson's definitions.
33. Propose how to measure event-time vs. ingest-time and uncertainty when attributing missing telemetry to a change.
34. Write a decision log for an incident-linked change specifying containment approver and retest timing.
35. Design a PCR for changing backup keys, covering restore checks and primary-region unavailability.

**Criteria for a strong response:** connects **security objective / approved change → baseline and scope → before-state → exact artifact deployment → actual runtime state → positive/negative/integration/telemetry/data tests → observation window → scoped verdict → remediation/rollback and retest → evidence/monitoring**. Never substitute a green build or an incident-free interval for actual operational evidence.

## 39. References

- **NIST SP 800-53**: reference families **CM** (Configuration Management), **CA** (Assessment, Authorization, and Monitoring), **SI** (System and Information Integrity), **AC** (Access Control), **AU** (Audit and Accountability), **CP** (Contingency Planning), **IR** (Incident Response), **SA** (System and Services Acquisition).
- **NIST SP 800-128 – Guide for Security-Focused Configuration Management of Information Systems**: principles for configuration change management and security impact assessment.
- **NIST SP 800-137 – Information Security Continuous Monitoring**: linking post-review to ongoing monitoring and control evaluation over time.
- **NIST Cybersecurity Framework (CSF) 2.0**: governing risk and security outcomes across Govern, Identify, Protect, Detect, Respond, and Recover.
- **ISO/IEC 27001 and ISO/IEC 27002**: reference ISMS, change controls, and assessment within organizational scope.
- **ITIL Change Enablement / Post-Implementation Review**: change governance and post-deployment effectiveness review concepts; reconcile with how the organization defines PCR/PIR.
- **OWASP ASVS / SAMM**: security requirements and verification capabilities for application changes.
- **SLSA and software supply-chain integrity guidance**: provenance attestation and artifact integrity verification in CI/CD as applicable.
- **Internal documentation**: security control catalog, risk appetite, BIA, change authorization, rollback runbooks, incident processes, asset inventory, and evidence retention policies.
- **Actual evidence**: code reviews, pipeline/release IDs, cloud/Kubernetes states, IAM readbacks, SIEM event chains, database reconciliations, and business acceptances.

**Post-change review compares what a change promised against verifiable truth after deployment.** Valuable security assurance tells **what changed, where, what it impacted, which criteria were tested, whether evidence is complete, and who is accountable when outcomes fall short**. When outcomes fail or remain unclear, PCR must drive containment, rollback, remediation, and retesting; only then does change governance genuinely sustain continuous security.
