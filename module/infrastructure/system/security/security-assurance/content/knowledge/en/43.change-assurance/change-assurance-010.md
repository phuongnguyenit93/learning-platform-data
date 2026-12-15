# Rollback change: Verifiable change reversion to restore a safe state

## 1. Learning objectives

After this lesson, learners can:

- Explain **rollback change** within a **change assurance** program, distinguishing rollback, revert, rollforward, feature-flag disablement, failover, restore, and temporary mitigations.
- Identify **conditions requiring rollback**, grounded in security objectives, change risk, service degradation signals, monitoring evidence, and approved thresholds—not merely deployment error codes.
- Design a **rollback plan prior to deploying a change**, specifying triggers, target state, scope, owners, dependencies, execution timing, risks, and fallback if rollback fails.
- Assess **reversibility** across application changes, Infrastructure as Code, Kubernetes, database schemas/data, IAM, encryption keys, secrets, networking, logging, and integrated systems.
- Explain why **reverting to an older artifact does not restore prior data or prior security posture**, especially given one-way migrations, side effects, credential revocation, or security incidents.
- Design **GO/NO-GO** workflows, decision authority, ordered rollback, consistency verification, security gates, observability, and business acceptance.
- Build a **rollback assurance case** along the chain **claim → control → test → evidence → assessment**, separating rollback execution from evidence-backed rollback verification.
- Construct **runbooks, test matrices, YAML rollback records**, and evidence collection across preparation, execution, and post-review.
- Evaluate **case studies** involving rollouts that break tenant authorization or database schema compatibility, selecting safe options when rollback would reintroduce an old vulnerability.
- Measure rollback quality using proper metrics without letting "fast rollback" override confidentiality, integrity, and availability.

This lesson belongs to the **Change assurance** chapter of the `SECURITY_SECURITY_ASSURANCE` service. That service builds **evidence-based** evaluation proving systems satisfy security objectives—from risk analysis, requirements, and security controls to testing, audits, remediation, and continuous security assurance across development and operations.

Accordingly, this lesson is not about memorizing a single "undo" command. The goal is understanding **when reversion is permitted, what gets reverted, what must be proven restored, what risks remain**, and who owns the decision.

## 2. What is rollback change?

**Rollback change** is a controlled activity aimed at **reversing or disabling a deployed change** to bring the system to an **accepted target state** when that change causes or threatens consequences exceeding approved thresholds.

The target state need not be a **byte-for-byte copy of the pre-deployment system**. In distributed systems, rollback may require:
- Restoring the old application version while keeping valid data written during the new deployment.
- Returning network/IAM configs to an approved baseline while revoking potentially exposed credentials or sessions.
- Disabling a new feature via feature flag without altering the database schema.
- Stopping traffic to the new release while keeping new workloads running to preserve forensic evidence.
- Shifting to **another safe release** rather than returning to a version carrying a known vulnerability.

Example: release `checkout-api v4.2` breaks authorization on one access path. Ops considers reverting to `v4.1`. However, if `v4.1` contained a severe security flaw patched in `v4.2`, rolling back can **restore availability while degrading confidentiality**. Decisions must weigh **overall risk**, feature disablement, hotfix/rollforward, and emergency controls.

### 2.1. Rollback executed does not mean "safe"

Automation reporting rollback success proves only the **deployment action finished**. To establish change assurance, verify:

1. Was the approved **target state** reached across the exact assets?
2. Have operations with side effects been handled?
3. Is data consistent with accurate access permissions?
4. Are mandatory security controls operating?
5. Did minimum business functionality recover within thresholds?
6. Are monitoring, auditing, and alerting trustworthy?
7. Is any temporary risk accepted, and by whom?
8. Is evidence sufficient to **close the rollback incident/change record**?

**Rollback executed ≠ rollback verified ≠ risk resolved.**

## 3. Distinguishing post-change recovery strategies

| Strategy | What it does | When appropriate | Critical limitations |
|---|---|---|---|
| **Rollback** | Returns to an approved target state/version | Release causes regression, misconfiguration, or fails gates | State/data may not revert automatically |
| **Revert** | Creates a new change reversing prior commits/configs | Version-controlled Git/IaC, configs | Source revert does not prove runtime changed |
| **Rollforward** | Fixes faults via a subsequent release/hotfix | Old version is insecure or schema is no longer compatible | Requires testing and risk controls for the new change |
| **Feature disable / kill switch** | Disables a functional path via built-in mechanism | Isolated bug within toggleable feature | State writes, sessions, or external effects still persist |
| **Traffic shift** | Routes requests to another pool/region/release | Blue-green, canary, multi-region | Sessions, data consistency, routing, and capacity |
| **Failover** | Switches processing to a standby system | Primary unavailable, disaster, or outage | Switches service capacity; does not undo the change itself |
| **Restore** | Recovers data/artifacts from a verified backup | Data loss/corruption when matching backup exists | Risks losing interim transactions, keys, identities, lineage |
| **Containment** | Isolates security impact or shrinks exposure | Suspected compromise, exfiltration, or privilege abuse | Does not replace investigation, eradication, or recovery |
| **Compensating action** | Mitigates risk temporarily during fix/rollback | Cannot undo immediately while operations must continue | Requires approval, owner, expiry, and evidence |

A response plan can **combine strategies**: flip a feature flag off to block a risky path, shift traffic to a verified pool, then roll forward with an accepted patch. Never force every incident into a blind rollback to the previous release.

### 3.1. Rollback, rollback window, and backout plan

- **Rollback window:** timeframe within which safe reversal remains feasible under analyzed conditions.
- **Backout plan:** sequence, permissions, dependencies, and gates to return the system to target state.
- **Point of no safe return:** threshold past which direct reversal risks data loss, schema conflicts, lost keys, or unrecoverable side effects.
- **Forward recovery:** recovering via subsequent corrective actions once reversal is unsafe.

A change request reading "Rollback: deploy previous image" is inadequate when the release alters databases, IAM, or external messages.

## 4. Why is rollback a security assurance problem?

Change assurance must verify a change **does not break security objectives**, or if it does, that **impact can be bounded and safely recovered under control**.

### 4.1. CIA triad in rollback decisions

| Property | Questions before and after rollback |
|---|---|
| **Confidentiality** | Does the prior version reopen unauthorized reads, public access, key exposure, token reuse, or log leaks? |
| **Integrity** | Could data, transactions, configs, events, or audit trails be overwritten, lost, or reordered? |
| **Availability** | Does minimum business service run with sufficient capacity, ready dependencies, and within RTO? |

One rollback can **increase availability while lowering confidentiality**, or **cut latency while losing data**. Checking only a health endpoint never proves rollback satisfied security objectives.

### 4.2. Claim-based thinking

Sample claim:

> "When a change degrades a critical security control, the organization can restore an **approved target state** across relevant components and data, with controlled impact, within recovery time goals, and with confirming evidence."

This claim breaks down into:
- **G1:** plans and activation authority exist.
- **G2:** target state, dependencies, and data constraints are defined.
- **G3:** rollback executes accurately across full scope.
- **G4:** business/service behavior and security controls are verified.
- **G5:** residual findings, auditing/evidence, ownership assignments, and follow-up are completed.

A written runbook supports only **design readiness**; drills, observed states, approvals, and real incident records are required for **operating effectiveness**.

## 5. Changes that can and cannot roll back directly

Not every change is symmetric.

### 5.1. Reversibility classification

| Category | Examples | Risks when reversing |
|---|---|---|
| **Stateless application binary** | Stateless API container image | Old/new versions may still clash on schemas or APIs |
| **Runtime configuration** | Rate limits, routing, timeouts, feature flags | Configs interact across multiple components |
| **Declarative infrastructure** | IaC IAM, security groups, load balancers | Reversing plans can destroy needed resources or permissions |
| **Database schema** | Adding/renaming/dropping columns, indexes, constraints | Old binaries fail on new schemas or lose data |
| **Data migration** | Format transforms, bulk data edits | Cannot reconstruct old values after lossy one-way transforms |
| **Identity/credential** | Rotating secrets, revoking tokens, shifting trust | Must never restore exposed/revoked security credentials |
| **Cryptographic key** | Rotating KMS keys, key deletion policies | Wrong keys leave data undecryptable |
| **Event/transaction** | Emails sent, payments captured, events published | External side effects cannot be "undone" by image deploys |
| **Third-party integration** | API contracts, webhooks, vendor configs | Partners may have acted on new data or policies |
| **Security control update** | Patching flaws or locking dangerous rights | Reverting to prior state can reopen vulnerabilities |
| **Destructive operation** | Dropping tables, destroying resources, purging logs | Needs restore/reconciliation; rollback won't self-heal |

### 5.2. Pre-deployment reversibility tagging

Each changed component should be tagged:
- `REVERSIBLE_AUTOMATED`: verified with rapid rollback plans.
- `REVERSIBLE_WITH_PRECONDITIONS`: safe only if schemas, data, capacity, or access meet conditions.
- `COMPENSATING_ACTION_REQUIRED`: cannot directly undo; state must be fixed via compensating actions.
- `IRREVERSIBLE_OR_UNKNOWN`: requires risk review, backup/restore plans, and capped rollouts.

Never mark `REVERSIBLE` simply because a tool offers a "Rollback" button. **Reverting a manifest** does not **revert business side effects**.

## 6. Starting with baselines and target states

Executing rollback accurately requires knowing **where we are, what changed, and where we want to go**.

### 6.1. Baseline types

- **Business baseline:** critical customer journeys, SLAs/SLOs, and minimum service levels.
- **Security baseline:** IAM, networking, logging, encryption, secret, runtime hardening, and data protection controls.
- **Release baseline:** versions, image digests, SBOMs/attestations if used, artifact provenance.
- **Infrastructure baseline:** IaC revisions, state, asset inventories, cloud accounts/regions.
- **Data baseline:** schema versions, migration levels, transaction integrity, replication, and backups.
- **Risk baseline:** approved threat scenarios, exceptions, findings, and residual risks.
- **Observability baseline:** audit/source coverage, detectors, dashboards, canaries, data-quality thresholds.

### 6.2. Target state needs an ID and verification criteria

Example:

> "Move `checkout-api` from release `rel-2026-11-28-b` back to `rel-2026-11-28-a` across listed production clusters; maintain schema compatibility across both releases; cap traffic at approved limits; confirm zero cross-tenant access, zero loss of acknowledged transactions, and uninterrupted security audit logging."

This is a **described target state**, not yet proof of achievement. Multiple parallel target conditions may apply beyond a single commit SHA.

### 6.3. Rollback target must still be permissible

An older version may:
- Carry unpatched CVEs or severe authz bugs.
- Use ciphers/protocols prohibited by baseline.
- Depend on revoked keys/secrets.
- Be incompatible with current schemas or event formats.
- Be unsigned or have revoked provenance.
- Be end-of-life.
- Rely on a vendor API that already changed.

In those cases, direct rollback may be **NO-GO**, favoring fail-safe containment, feature kill switches, or approved safe rollforward.

## 7. Change impact analysis before writing a rollback plan

**Change impact analysis** maps directly modified components and cascading downstream dependencies.

### 7.1. Survey matrix

| Dimension | Questions to inspect |
|---|---|
| Application | Which services, endpoints, jobs, flags, and API contracts changed? |
| Data | What did schemas, migrations, caches, queues, replicas, and exports write? |
| Identity | Did roles, grants, tokens, trust policies, or federations change? |
| Network | Routes, firewalls, ingress/egress, DNS, and TLS termination? |
| Cryptography | KMS policies, encryption states, certificates, and key versions? |
| Observability | Did logging, alerts, collectors, dashboards, or detector rules change? |
| Deployment | GitOps/IaC controllers, artifacts, namespaces/regions, rollback history? |
| External systems | Vendor callbacks, payment events, webhooks, async consumers? |
| Security | Baselines, findings, exceptions, patched flaws, attacker capabilities? |
| Business | User journeys, revenue/transaction state, SLAs/SLOs, peak loads? |
| Recovery | Backups, restores, RTO/RPO, dependency ordering, failback? |
| Governance | Owners, approvals, change windows, notifications, audit requirements? |

### 7.2. Dependency graph

```mermaid
flowchart TD
    A["Release checkout-api v4.2"] --> B["Kubernetes Deployment"]
    A --> C["Database schema v7"]
    A --> D["Feature flag: new payment path"]
    A --> E["IAM service account scopes"]
    C --> F["Old and new app compatibility"]
    D --> G["External payment processor"]
    E --> H["KMS and audit permissions"]
    B --> I["Ingress / traffic router"]
    G --> J["Asynchronous settlement events"]
    I --> K["Customer transaction journey"]
    F --> K
    H --> K
    J --> K
```

Diagram is illustrative. Rolling back only the Deployment while ignoring schemas, feature flags, payment events, and IAM can yield a system that **starts up cleanly yet processes transactions wrongly**.

## 8. Rollback triggers: When to act?

Rollback conditions should be defined **before deployment**, complete with metrics, thresholds, scope, and owners.

### 8.1. Trigger categories

| Trigger category | Examples | Verification method |
|---|---|---|
| **Security regression** | Unauthorized cross-tenant access, disabled logs, broadened IAM | Negative tests, effective IAM, alert/incident confirmation |
| **Data integrity** | Wrong balances, duplicate processing, schema mismatch | Reconciliation, invariants, error traces |
| **Availability/SLO** | Post-rollout error rates/latency breach approved thresholds | SLIs/SLOs and canary cohorts |
| **Deployment health** | CrashLoops, readiness failures, bad image provenance | Observed runtime state, artifact checks |
| **External integration** | Broken payment/webhook contracts | End-to-end synthetic/live transaction checks |
| **Compliance/contract** | Mandatory controls left unmet | Requirement mapping and compliance review |
| **Insufficient evidence** | Telemetry loss blocks safety confirmation | Pipeline/source health; may halt rollout first |
| **Incident containment** | Change opened an active exploitation path | Incident command and security response |
| **Change window breach** | Exceeded allotted time without passing gates | Approved change window, risk decision |

### 8.2. Do not treat a single noisy alert as an unconditional auto-trigger

A lone alert may be a false positive. For non-urgent triggers, check **confidence**, correlation, and real impact. Conversely, **clear evidence of severe data exposure or privilege escalation** may demand immediate containment rather than waiting out a 15-minute rolling average.

Good triggers specify **confidence and urgency levels**:
- `AUTOMATED_ABORT`: clear technical threshold with low risk in halting rollout.
- `HUMAN_REVIEW_REQUIRED`: ambiguous signals or stateful system impact.
- `SECURITY_EMERGENCY`: suspected severe intrusion; execute incident runbook rather than blindly rolling back.
- `HOLD_DEPLOYMENT`: data-quality/telemetry gaps block outcome evaluation.

## 9. Stop/rollback/rollforward: Controlled decision gate

Not every trigger warrants rollback. A decision gate ensures rollback **does not make things worse**.

### 9.1. GO/NO-GO question set

1. What is the **actual impact** of the alert/issue, and is root cause sufficiently trusted?
2. If we keep the current change, what is the risk over the next minutes/hours?
3. Does the rollback target carry known vulnerabilities or missing security controls?
4. Is current schema/data compatible with the old artifact?
5. Have **irreversible** transactions, events, secrets, or keys occurred?
6. Can we **disable the feature**, throttle traffic, or isolate components immediately?
7. Who holds approval authority under normal change, emergency change, or incident response?
8. Are access, on-call staff, capacity, and evidence sources ready for post-rollback checks?
9. Would rollback breach RTO/RPO or business impact budgets?
10. If rollback fails, what is the fallback plan and who coordinates?
11. Must **legal/compliance/privacy** engage due to data exposure or contractual duties?
12. Is the decision recorded with rationale and timestamps?

### 9.2. Decision tree

```mermaid
flowchart TD
    A["Change regression or security trigger"] --> B["Contain immediate risk if needed"]
    B --> C["Verify impact, scope, data, and evidence"]
    C --> D{"Known safe rollback target?"}
    D -->|"No"| F["Stop rollout; consider feature disable / safe rollforward"]
    D -->|"Yes"| E{"Data/schema/keys/external effects reversible?"}
    E -->|"No or UNKNOWN"| F
    E -->|"Conditionally"| G["Approval + preflight gates"]
    G --> H{"Go rollback?"}
    H -->|"No"| F
    H -->|"Yes"| I["Execute scoped rollback plan"]
    I --> J["Validate business + security + data"]
    J --> K{"All mandatory gates PASS?"}
    K -->|"Yes"| L["Record verified outcome; monitor"]
    K -->|"No"| M["Contain; incident/DR escalation; recovery plan"]
    F --> M
```

**Never execute dangerous rollbacks blindly because of an "AUTO" label.** Restrict blast radius and automation strictly to changes proven reversible, observable, and protected by safety guardrails.

## 10. RACI, execution rights, and emergency approvals

Rollbacks frequently occur under degraded system conditions. Unclear decision ownership invites multiple teams acting concurrently, worsening the incident.

| Role | Responsibility |
|---|---|
| **Change owner** | Supplies goals, releases, diffs, rollback plans, scope |
| **Release/deployment operator** | Coordinates execution per approved runbook |
| **SRE/platform** | Evaluates availability, traffic, capacity, rollback runtime |
| **Application owner** | Evaluates business journeys, compatibility, and API behavior |
| **Data/DB owner** | Verifies migrations, backups, data integrity, and replay |
| **Security/control owner** | Evaluates security baselines, authz, IAM, crypto, logging |
| **Incident commander** | Coordinates and prioritizes containment if escalated to an incident |
| **Business risk owner** | Accepts residual risk within proper authority |
| **Compliance/legal/privacy** | Evaluates obligations triggered by data/regulatory impact |
| **Independent assurance reviewer** | Evaluates evidence and certifies rollback verified |
| **Approver / change authority** | Approves GO/NO-GO or emergency path per policy |

### 10.1. Preventing overlapping actions

Under pressure, well-meaning teams might simultaneously roll back images, revert IAM, and restore DBs. Uncoordinated edits cause **races, schema mismatches, duplicate processing, and evidence contamination**.

Enforce one command channel, timestamped timeline, **operation locks/coordination**, designated per-step actors, and a **single source of truth** for state.

### 10.2. Controlled break-glass

When urgent privileges are unavoidable:
- Confirm activation conditions and authorizing official.
- Bound scope and duration.
- Log actor, targets, actions, and audit trails.
- Revoke privileges or sessions upon completion.
- Perform retrospective review on out-of-band actions.

Never keep privileged admin accounts open indefinitely merely because a rollback once needed them.

## 11. Pre-change preparation: Rollback readiness

Effective rollbacks are prepared **before changes enter production**.

### 11.1. Mandatory checklist for high-risk changes

- [ ] Target release/config has provenance, version, digest, and passed security policy.
- [ ] Current release/config snapshot saved from verifiable sources.
- [ ] Data schema version and compatibility matrix verified.
- [ ] Backup/restore, key accessibility, data integrity, and recovery windows assessed.
- [ ] Dependencies mapped: upstream, downstream, queues, caches, vendors.
- [ ] Rollback triggers, SLIs/SLOs, and hard security gates approved.
- [ ] On-call staff, execution rights, comms, and owners confirmed available.
- [ ] Runbook rehearsed in a representative environment; risky steps peer-reviewed.
- [ ] Telemetry, auditing, canaries, and synthetic tests operational.
- [ ] Fallback exists if rollback stalls or times out.
- [ ] Change/incident/exception records and approval workflows ready.
- [ ] Risk of **reintroducing old vulnerabilities** assessed.

### 11.2. Checking rollback artifacts

Never rely on mutable tags like `latest` or `previous` to identify a safe version. Require **immutable digests**, source commits, provenance, and control test results. Rebuilding the same version number after dependencies shifted may **no longer produce the same artifact**.

### 11.3. Distinguishing rehearsals from production assurance

A staging rollback drill supports **readiness** yet does not guarantee production succeeds: production differs in data scale, traffic, IAM, networking, DNS, external payments, and keys. Document these gaps and execute approved production-safe checks.

## 12. Rollback in CI/CD and GitOps

Under GitOps, desired state lives in repositories while controllers continuously reconcile runtime. Manual runtime edits can **be overwritten by the controller**.

### 12.1. Principles for declarative deployments

1. Identify the exact repository/source and revision governing the deployment.
2. Specify the **desired rollback revision**, not just an image tag.
3. Use an audited change process to revert/update configuration at the approved source.
4. Verify the GitOps controller syncs the exact revision and **does not re-apply the broken change**.
5. Verify effective runtime state rather than stopping at Git merge.
6. Verify control tests/telemetry and business behavior.
7. Record before and after commits/revisions/digests.
8. If imperative emergency action was permitted, **reconcile the source of truth** afterward and complete post-review.

### 12.2. Why "git revert" is not enough

`git revert` creates a commit inverting source changes (as Git sees them). However:
- The pipeline might not have run or may fail.
- The artifact registry might lack the old image.
- The controller might fail to sync cleanly.
- Data migrations already executed and remain un-reverted.
- External secrets/keys did not change.
- Feature flags outside Git may stay enabled.
- External vendors already processed events or new API contracts.

Therefore:
**Source state → deployment state → runtime state → security/data/business validation** are distinct verification steps.

### 12.3. Minimum audit trail

Records should capture:
- `source_revision_before` and `source_revision_target`.
- `artifact_digest_before` and `artifact_digest_target`.
- `deployment_run_id`, `controller_sync_status`.
- `runtime_observed_revision`.
- `post_rollback_test_ids` and outcomes.
- `operator/approver` and timestamps.

## 13. Rolling back stateless apps and progressive deployments

For services **holding no persistent local state**, image rollback is simpler yet still requires compatibility checks.

### 13.1. Blue-green and canary

| Method | Risk mitigation | Typical rollback mechanism | What to verify |
|---|---|---|---|
| **Blue-green** | Two parallel release environments | Flip traffic back to old pool | Sessions, capacity, schemas, and routing |
| **Canary** | Small slice of traffic to new release | Stop ramp / route canary back to stable | Cohort/risk segmentation and telemetry |
| **Rolling update** | Gradual pod/instance replacement | Deploy prior revision per runbook | Mixed-version compatibility, readiness |
| **Feature flag** | Scopes functionality within same release | Toggle flag off by scope | Pre-disable side effects and flag propagation |
| **Shadow traffic** | Compares behavior without affecting main response | Stop shadow path | Zero unauthorized shadow writes/PII leaks |

### 13.2. Canary metrics must not mask security failures

A 1% canary might see zero rare business errors. Yet a **confirmed cross-tenant data leak** in canary cannot be dismissed because 99% of traffic looks fine. Enforce hard gates on:
- Authorization/identity.
- Sensitive data handling.
- Transaction/data invariants.
- Audit source coverage.
- Critical artifact provenance and vulnerability controls.

### 13.3. Sessions and sticky routing

When users hold session state or multi-request transactions, abruptly flipping traffic back to stable releases can break:
- Session token claim formats.
- Cache/schema/session serialization.
- Long-running requests.
- WebSockets, streaming consumers, queue workers.
- Distributed transactions and idempotency.

Use approved **drain/quiesce** procedures or compatible schemas/protocols. Never recklessly "kill all" inside critical transactional systems.

## 14. Kubernetes rollback: Exact revisions and desired state

Kubernetes tracks workload revisions natively, yet **undoing a Deployment does not automatically restore all resources and state**.

### 14.1. Components beyond the container image

- Deployments/ReplicaSets, StatefulSets, and Jobs/CronJobs.
- ConfigMaps, Secret references, admission policies.
- Services, Ingress/Gateways, DNS, and network policies.
- ServiceAccounts, RBAC, pod security settings, sidecars.
- PVCs/storage classes and volume snapshots.
- CRDs/controllers and conversion webhooks.
- HPAs, autoscaling, quotas, resource limits.
- Auditing, tracing, and log collectors.

### 14.2. Safe read-only commands for building evidence

Example reading status inside an authorized namespace:

```bash
# Inspect workload and revision; does not execute rollback.
kubectl get deployment checkout-api -n production -o wide
kubectl rollout history deployment/checkout-api -n production
kubectl get pods -n production -l app=checkout-api -o wide
kubectl get service checkout-api -n production
kubectl get networkpolicy -n production
```

These are **examples for authorized environments**; namespace and workload names are hypothetical. Returned YAML/JSON may expose sensitive configs—restrict distribution and never include raw secrets in reports.

### 14.3. When Deployment undo is insufficient

- Old image fails on the new schema.
- GitOps controller re-syncs the buggy revision.
- New admission policies reject the old image or config.
- CRD schemas upgraded; older controllers cannot parse new objects.
- Databases, queues, or vendor APIs already changed.
- StatefulSets carry un-reversible data/PVC state.
- Old image carries a severe security vulnerability.
- Pods report Ready yet business/security tests fail.

Runbooks must specify the **exact approved rollback mechanism**, rather than offering `kubectl rollout undo` as a universal answer.

### 14.4. Special care with controllers

A CronJob, Operator, or GitOps controller can recreate undesired state. Fix the **source of reconciliation**, not just a single Pod. Whenever rollback alters admission/RBAC, re-verify the **effective security posture** of stabilized workloads.

## 15. Infrastructure as Code and cloud configuration rollback

IaC preserves desired-state history, yet reverting changes can trigger **delete/recreate**, data loss, or severe drift.

### 15.1. Always inspect the plan before applying

Safe IaC rollback checks:
- Exact set of added/modified/destroyed resources.
- Any stateful resources: databases, buckets, keys, persistent volumes?
- Any rename/replace altering resource IDs, endpoints, or permissions?
- Any changes to network paths, WAFs, firewalls, access lists?
- Are state files and locks trustworthy, or does out-of-IaC drift exist?
- Do external policies or automation also manage the same resources?
- Do backups and restore capability exist if the plan includes destructive steps?
- Did the recent rollout spawn new resources/permissions?
- Could rollback reopen public exposure or privileged grants?

### 15.2. Reverting desired state does not replace effective-state checks

Suppose a security group originally allowed egress to the entire Internet; the new change restricted egress yet broke app connectivity. Reverting to the old security group restores availability **by reopening exposure**. Safer recovery might be rolling forward with a narrow rule for the needed endpoint. Evaluate against **control objectives** rather than treating prior configs as safe by default.

### 15.3. Cloud IAM and policy versioning

Reverting an IAM policy in IaC may fail to revoke:
- Already issued session tokens.
- Active STS role assumptions per platform semantics.
- Third-party OAuth delegated permissions.
- Group memberships in external IdPs.
- Created keys or exposed secrets.
- Alternate trust paths.

Inspect effective access and token/session lifecycles before concluding a cloud access rollback restored baseline.

## 16. Database schemas: Rollback can break compatibility

Databases are where many rollbacks fail because older applications **cannot handle data written under new schemas**.

### 16.1. Example of an un-reversible migration

`v1` stores `customer_name` in one column; `v2` splits it into `given_name` and `family_name` and drops the old column. After hours of `v2` writes, reverting to app `v1` can:
- Crash because `customer_name` no longer exists.
- Fail to reconstruct multi-part names accurately.
- Encounter un-backfilled rows.
- Write incompatibly alongside remaining `v2` workers.

Redeploying the `v1` binary **cannot reverse data transformations**, especially lossy ones.

### 16.2. Expand–migrate–contract

A risk-reducing strategy:

1. **Expand:** add new schema structures compatibly alongside the old app.
2. **Deploy compatible app:** app reads/writes the transitional state under control.
3. **Migrate/backfill:** run checkpointed migration with integrity validation.
4. **Switch reads/writes:** shift processing past gates while preserving backward compatibility.
5. **Observe:** monitor errors, reconcile data, verify permissions and performance.
6. **Contract:** drop old schema only after the rollback window closes and zero consumers rely on it.

Still, expand–contract **does not automatically guarantee safety**: dual-writes can misorder, backfills can race, new constraints can corrupt rows, and keeping old columns can extend privacy exposure. Design review and testing remain essential.

### 16.3. Backward/forward compatibility matrix

| App | Old schema S1 | Transitional schema S1+S2 | New schema S2-only |
|---|---|---|---|
| `App v1` | Supported | Potentially supported if designed | Typically no, if old columns dropped |
| `App v2-compatible` | Code-dependent | Supported per tests | Potentially supported |
| `App v3` | Potentially no | Code-dependent | Supported per tests |

This matrix is **conceptual**, not a guarantee for any live application. Validate via integration tests across every version pair that could coexist during rollout/rollback.

### 16.4. Never blindly roll back schemas after new writes

Once data migrations run and live writes occur, **down migrations** can delete valid new records or break foreign keys. When rollback is unsafe, choose **rollforward/hotfix**, feature flags, or controlled restore paired with **transaction reconciliation** under approved decisions.

## 17. State and transactions: What app rollbacks cannot undo

A release may already have triggered external side effects:
- Dispatched payment requests.
- Sent emails/SMS.
- Issued invoices or transmitted data to partners.
- Published events to Kafka/queues.
- Adjusted entitlements, vouchers, loyalty balances.
- Updated caches/search indexes.
- Created objects in storage.
- Generated tokens or webhook subscriptions.

### 17.1. At-least-once delivery and idempotency

Messages can be processed both before and after rollback. Without idempotency/ordering strategies, the same order can be processed twice. Runbooks must track:
- Which event IDs were published/acknowledged.
- Where consumer offsets/checkpoints sit.
- Whether dual-writes or parallel processing occurred.
- Idempotency keys, deduplication windows, and retry semantics.
- Whether producers/consumers need safe pausing.
- Which transactions require reconciliation or compensating actions.

### 17.2. Sagas and compensating transactions

In payment systems, deploying an old binary cannot "roll back a commit" at an external financial institution. Business processes may require **compensation/refunds/reconciliation**. Compensation itself can:
- Incur fees, delays, or require human approval.
- Fail to undo every customer-facing impact.
- Append a new ledger transaction rather than erasing history.
- Carry audit/legal retention rules.

That is why **software rollback** differs fundamentally from **business-state recovery**.

### 17.3. Caches and background jobs

Caches may hold new-version serialized payloads that older versions misread. Flushing caches takes time and risks load spikes. In-flight background jobs may write data post-rollback; enforce fencing tokens, version checks, or clean draining rather than just killing processes.

## 18. Secrets, tokens, IAM, and encryption keys: Never revert to insecure state

Security-sensitive changes **must not or cannot revert as-is**.

### 18.1. Secret rotation

If a credential was suspected compromised and rotated, app rollback must never restore the compromised secret. Ensure:
- Rollback versions support the new secret or a safe compatibility mechanism.
- Use managed secret references/versions with scoped access.
- Confirm old tokens/sessions were revoked per platform semantics.
- Never log plaintext secrets during verification.
- Never re-open broad IAM grants simply because the old app version needed them.

### 18.2. KMS and encryption

Reverting an app release can cause:
- Old app unable to decrypt data encrypted with new keys/versions.
- Recovery region lacking permissions for the key.
- Re-encrypted data carrying incompatible metadata.
- Key policy rollback re-granting unauthorized permissions.
- Scheduled key destruction failing to cancel as assumed.

Maintain key inventories, encryption contexts, compatibility tests, and backup/restore readiness. **Never delete or disable keys** without verifying decryption of all retained data.

### 18.3. Identity federation and SSO

Reverting IdP/SSO policies can affect:
- Active sessions.
- Delayed group syncs.
- Mandatory MFA/conditional access.
- Break-glass paths.
- Service-to-service tokens.
- Third-party federated trusts.

Rolling back a faulty MFA rule that caused login failures should not automatically drop to a weaker policy. Consider **scoped workarounds, bounded emergency access, hotfixes, or alternative policies** with risk approval.

## 19. Logging, detection, and forensic evidence during rollback

Sometimes the change itself breaks **observability**. Rollback must protect evidence rather than turning a blind spot into a false PASS.

### 19.1. What to preserve

- Change requests, release IDs, config diffs, and approvals.
- Trigger timelines, alerts, incident records, data-source health.
- Audit events of rollback operators and automation.
- Immutable pre/post runtime evidence per access and retention policies.
- Logs supporting root-cause and containment investigations.
- Detector rules/source versions and event ingestion lag.
- End-to-end post-rollback verification results.

### 19.2. Telemetry health is a gate

If security logging was disabled, "zero alerts" post-rollback **does not prove the system is safe**. Emit controlled canary or test events, confirming delivery to protected sinks and working detectors/notifications within scope.

If logs were lost for an interval, rollback cannot regenerate history; record an **evidence gap** alongside dedicated investigation/risk decisions.

### 19.3. When an active attacker is suspected

If the change exposed an access path showing signs of abuse:
1. Trigger **incident response** per severity and scope.
2. Preserve forensic evidence before steps that could overwrite traces.
3. Execute containment **immediately** to cap damage.
4. Never merely roll back code while leaving compromised tokens, sessions, persistence, or exfiltrated data unaddressed.
5. Restore services onto a safe baseline and verify before reopening traffic.

**Rollback does not replace eradication, forensic investigation, or breach assessment.**

## 20. Rollback, backup/restore, and disaster recovery

Rollback and DR serve related yet distinct goals.

- **Rollback:** reverses change effects toward a verified target state.
- **Backup/restore:** recovers data from an appropriate copy/checkpoint.
- **DR/failover:** restores business capability after a major disruption per RTO/RPO.
- **Incident response:** containment, eradication, and recovery from security incidents.

A buggy release might resolve with a 10-minute app rollback **without database restore**. Conversely, migration data corruption may demand restore, reconciliation, and DR-scale business validation.

### 20.1. RTO/RPO in decision making

- **RTO:** target duration to restore a defined business service level.
- **RPO:** acceptable data loss measured by defined data recovery points.
- **Rollback time:** time from trigger/decision to verified target state, if defined by the program.

A 5-minute rollback that wipes 30 minutes of transactions may **breach RPO**. A fast DB restore while apps/KMS/audits remain down fails **business RTO**.

### 20.2. Never restore an entire database to an old snapshot lightly

Restoring a pre-rollout backup can **erase valid transactions** committed after the snapshot. Always:
- Identify safe restore points and acknowledged transactions.
- Check log-based recovery/PITR if supported.
- Reconcile with payments/queues/external systems.
- Verify integrity and guard against double-processing.
- Review confidentiality, IAM, keys, and audits post-restore.
- Obtain risk approval and follow notification procedures when data is impacted.

## 21. Pre-production and post-change rollback testing

Rollback capability must be **tested**, not merely written in a runbook.

### 21.1. Sample test matrix

| Test ID | What to check | Expected | Evidence |
|---|---|---|---|
| `RB-01` | Rollback artifact exists and is valid | Accurate digest/provenance, passes policy | Registry/attestation/checks |
| `RB-02` | Binary/schema compatibility | Stable app safely reads/writes transitional schema | Integration tests, migration state |
| `RB-03` | Traffic rollback | Router shifts requests to stable pool within bounds | Routing state, synthetic transactions |
| `RB-04` | IAM/security baseline | Does not reopen broad rights or public paths | Effective access + negative tests |
| `RB-05` | Secret/KMS compatibility | App works with valid keys; never reuses compromised keys | Authorized decrypt/functional tests |
| `RB-06` | Data integrity | Zero lost/duplicated transactions per invariants | Reconciliation, checksums |
| `RB-07` | Async consumers | Queues/offsets and idempotency intact | Message IDs, consumer checkpoints |
| `RB-08` | Audit/telemetry | Events reach sink with complete source coverage | Canaries, pipeline health |
| `RB-09` | Business journey | Checkout/order/login succeed cleanly | Synthetic end-to-end tests |
| `RB-10` | Resilience/rollback-failure path | When rollback fails, system enters controlled state | Fail-safe drills and escalations |
| `RB-11` | Mixed-version operations | Blue/green, canary, and workers avoid conflicts | Compatibility and replay tests |
| `RB-12` | Time budget | Recovery and verification meet target window | Timestamped run logs |

### 21.2. Using approved test data and environments

Rollback DRILLS should avoid real customer data unless necessary, keeping scoped access, preflight/restore points, and tight blast radius. If live production testing is genuinely required, enforce **change windows, stakeholder sign-off, fallbacks, and formal risk approval**.

### 21.3. Limitations of "Rollback drill PASS"

A staging drill does not directly prove:
- Production capacity.
- Production key access.
- Real external transactions.
- Customer data retention behavior.
- Large database migration dynamics.
- Distinct cloud account policies and regions.

State these differences and supplemental scenarios explicitly; never let a small test imply all rollback paths are guaranteed.

## 22. Controlled rollback change workflow

Below is a conceptual runbook. Actual execution depends on the specific system and must follow an **approved playbook**.

### Step 1 — Triage trigger and protect immediately

Confirm the event, impact, and urgency. If data exposure or a security incident occurs, prioritize containment, evidence preservation, and incident command.

**Output:** trigger ID, severity, initial scope, and coordinator.

### Step 2 — Stop/hold rollout

Halt traffic ramping or further expansion to new assets. Ensure automation/controllers will not reapply the faulty release. Confirm state stops shifting unexpectedly.

**Output:** rollout stopped/contained with evidence.

### Step 3 — Snapshot current state and timeline

Capture artifact/config revisions, database schemas, IAM/network configs, feature flags, queue lag, traffic, security events, and data-source health. Collect needed evidence under proper authority prior to destructive steps.

**Output:** pre-rollback snapshot and scope inventory.

### Step 4 — Identify safe target and dependency gates

Cross-check target release/baseline, schema/key/API compatibility, data writes, side effects, security policies/vulnerabilities, capacity, and backups. If unmet, pivot to an approved alternative.

**Output:** GO/NO-GO and alternative plan.

### Step 5 — Approve and notify

Under matching emergency/change authority, log decision maker, timestamp, rationale, risk, scope, and contacts. Appoint a single coordinator when multiple systems interact.

**Output:** decision record, contact list, and operational ownership.

### Step 6 — Execute in safe sequence

May include:
- Disabling feature or throttling traffic per design.
- Safely quiescing/draining workloads.
- Reverting/redeploying desired state and approved artifacts.
- Preserving schema/data compatibility; managing irreversible migrations.
- Reconciling queues/sessions/external effects.
- Restoring IAM/security policies to exact baseline.
- Monitoring each step and halting if any gate fails.

**Output:** action log, observed changes, and blockers.

### Step 7 — Technical, security, and business verification

Run health checks, synthetic journeys, effective access checks, negative authorization tests, data reconciliation, audit canaries, latency/error checks, and rollback-specific assertions.

**Output:** PASS/FAIL/UNKNOWN per check, evidence references.

### Step 8 — Outcome decision

If all hard gates PASS: transition to `ROLLBACK_VERIFIED` within scope. If any remain FAIL/UNKNOWN: stay `RECOVERY_IN_PROGRESS` or `ESCALATED`, continuing containment/rollforward/DR with owners. Never declare done solely on a green pipeline.

**Output:** scoped assessment and remaining risks.

### Step 9 — Handoff and monitoring

Monitor canaries, telemetry, bounded change freezes, recurring alerts, job retries, token misuse, and data consistency. Define conditions for resuming deployments.

**Output:** monitoring plan, owner, timeframe, escalation.

### Step 10 — Post-change review and improvement

Determine root cause; update test suites, rollback plans, risk registers, policy-as-code, detections, and evidence handling. Review why triggers, decisions, or rollback succeeded or fell short.

**Output:** lessons learned, preventive actions, and retests.

## 23. Status milestones to prevent premature closure

| Status | Operational definition |
|---|---|
| `ROLLBACK_READY` | Plan/target/evidence/tests clear, not yet executed |
| `ROLLBACK_TRIGGERED` | Signal or decision initiated rollback |
| `ROLLOUT_HELD` | Stopped spreading the change further |
| `ASSESSING_REVERSIBILITY` | Checking compatibility and reversal risks |
| `ROLLBACK_APPROVED` | Issued GO with defined scope and authority |
| `EXECUTING` | Performing rollback steps |
| `EXECUTION_DONE` | Automation/deployment actions finished |
| `VALIDATING` | Checking business/data/security gates |
| `ROLLBACK_VERIFIED` | Mandatory criteria passed within scope/period |
| `VERIFICATION_FAILED` | Gate FAILED; recovery incomplete |
| `UNKNOWN / EVIDENCE_GAP` | Insufficient data sources to conclude |
| `ESCALATED_TO_INCIDENT_OR_DR` | Switched to incident/DR recovery workflow |
| `CANCELLED_WITH_RATIONALE` | Decided against rollback because an alternative was safer |
| `CLOSED_WITH_FOLLOWUPS` | Operational record closed, while follow-up risks/findings stay tracked separately |

Note: `EXECUTION_DONE` differs from `ROLLBACK_VERIFIED`. An administrative record may close while separate findings/risks stay open; preserve linkage so risks never vanish from reporting.

## 24. YAML rollback plan and record template

The YAML below is a **hypothetical data model**, not executable commands. URIs like `evidence://`, `release://`, and `policy://` are illustrative placeholders. `PENDING` status does not prove conditions are satisfied.

```yaml
rollback_id: ROLLBACK-2026-028
program: SECURITY_SECURITY_ASSURANCE
change_ref: CHG-2026-147
plan_version: "1.0"
scope:
  service_id: checkout-api
  environment: production
  clusters: [cluster-prod-a, cluster-prod-b]
  dependencies:
    - checkout-db
    - payment-gateway
    - cloud-kms
  owner: checkout-platform
release:
  current:
    release_ref: "release://checkout/v4.2"
    artifact_digest_ref: "registry://checkout/sha256-new"
  target:
    release_ref: "release://checkout/v4.1-safe"
    artifact_digest_ref: "registry://checkout/sha256-stable"
  rollback_target_security_review: PENDING
data:
  schema_current: "S1+S2"
  schema_target_compatibility: PENDING_VALIDATION
  irreversible_migrations_present: UNKNOWN
  backup_readiness: PENDING_VALIDATION
  transaction_reconciliation_owner: payment-platform
trigger:
  type: "Security authorization regression"
  incident_ref: INC-2026-081
  detected_at: "2026-11-28T09:00:00Z"
  evidence_refs: []
preflight:
  source_of_truth_checked: PENDING
  telemetry_healthy: PENDING
  target_not_vulnerable: PENDING
  identity_and_keys_safe: PENDING
  rollback_window_valid: PENDING
  external_effects_reviewed: PENDING
decision:
  status: NO_DECISION
  authority: change-emergency-approver
  decided_at: null
  rationale: null
execution:
  status: NOT_STARTED
  started_at: null
  ended_at: null
  change_run_ref: null
  operator: release-engineering
validation:
  tests:
    - id: RB-04
      assertion: "Effective authorization and IAM remain secure"
      expected: "No unauthorized cross-tenant read"
      observed: null
      status: NOT_TESTED
      evidence_refs: []
    - id: RB-06
      assertion: "Transactions and database remain consistent"
      expected: "No missing or duplicate acknowledged payment"
      observed: null
      status: NOT_TESTED
      evidence_refs: []
    - id: RB-08
      assertion: "Audit pipeline covers in-scope access actions"
      expected: "Approved audit canary reaches protected sink"
      observed: null
      status: NOT_TESTED
      evidence_refs: []
    - id: RB-09
      assertion: "Critical checkout journey works"
      expected: "Business acceptance gates pass"
      observed: null
      status: NOT_TESTED
      evidence_refs: []
  assessor: security-assurance
  assessment_status: UNKNOWN
  assessed_at: null
residual_risks: []
followup_findings: []
post_rollback:
  monitoring_window: "As defined in approved runbook"
  owner: checkout-sre
  release_resume_approval: PENDING
```

### 24.1. Every "PASS" requires a trustworthy source

To mark `validation.status: PASS`, require:
- Test assertion and expected/observed outputs.
- Timestamp, environment, asset population, and release.
- Evidence source, tool/query version, integrity, and limitations.
- Approved reviewer or decision path.
- Zero contradicting FAIL/UNKNOWN hard gates.

Never invent evidence IDs or claim checks ran without real backing files/records.

### 24.2. Plan differs from execution record

A **rollback plan** can be approved pre-change; an **execution record** exists only after triggers fire and real actions occur. Keep two distinct versions/records or separate sections, never pre-filling "pass" defaults inside templates.

## 25. Evidence package for rollback assurance

A dossier should let reviewers **reconstruct the full story** of the change and decisions:

1. **Change identity:** request ID, risk tier, release versions, owners, timestamps.
2. **Initial baseline:** pre-rollout tests and approved states.
3. **Change diff:** code, IaC, IAM, DB, flags, network, and external dependencies.
4. **Trigger evidence:** metrics/alerts/incidents, timestamps, scope, data quality.
5. **Decision record:** choice of rollback vs. rollforward, rationale, authority.
6. **Preflight:** artifact provenance, schema compatibility, backups, keys, vulnerability checks.
7. **Execution log:** actor/automation, actions, timestamps, outputs, failures, retries.
8. **Post-state:** runtime configs, release digests, traffic routing, data schemas, and permissions.
9. **Tests:** business journeys, negative authz, data integrity, audits, recovery gates.
10. **Assessment:** PASS/FAIL/UNKNOWN, limitations, reviewer.
11. **Residual risk:** open incidents, findings, exceptions with owners.
12. **Post-rollback monitoring:** plans, follow-up observations, triggers.
13. **Lessons/revalidation:** updated runbooks/tests and re-verification before the next release.

### 25.1. Protecting evidence

Change logs can expose internal endpoints, cloud configs, principal IDs, customer transaction samples, or token metadata. Evidence must be:
- Access-controlled by role and need-to-know.
- Redacted of unnecessary secrets and PII.
- Preserved with timestamps, immutable records where needed, and proper retention.
- Referenced via IDs rather than pasting raw production data into slides.
- Preserved at source during incidents/forensic investigations.

### 25.2. Two commonly confused evidence types

- **Deployment success evidence:** shows the tool finished executing steps.
- **Risk/security recovery evidence:** proves the system satisfies evaluated objectives.

Having the first without the second leaves status as `PENDING_VALIDATION` or `UNKNOWN`.

## 26. Measuring rollback timing and metrics never to conflate

For meaningful reporting, define crisp timestamps:

- `t_trigger`: when rollback conditions are identified.
- `t_decision`: when strategy approval is granted.
- `t_start`: when rollback actions begin.
- `t_execution_end`: when tooling finishes executing steps.
- `t_verified`: when business/data/security gates pass approval.
- `t_service_restored`: when minimum business service meets criteria.
- `t_followup_closed`: when findings/long-term actions resolve.

### 26.1. Distinct measurements

| Metric | Formula using defined timestamps | Meaning |
|---|---|---|
| Decision latency | `t_decision - t_trigger` | Time to agree on strategy/authority |
| Execution duration | `t_execution_end - t_start` | Technical execution duration |
| Verification duration | `t_verified - t_execution_end` | Post-action verification duration |
| Time to verified rollback | `t_verified - t_trigger` | Time until rollback is proven safe/verified |
| Time to service restored | `t_service_restored - t_trigger` | Time to restore business functionality |
| Rollback drill success rate | Drills passing all gates / eligible drills | Do not count pipeline success alone |
| Reversion-induced incident rate | Rollbacks causing new incidents / eligible rollbacks | Tracks risk of rollback itself |
| Rollback readiness coverage | Changes with proper plans/drills / changes needing plans | Design readiness, not effectiveness |
| Data integrity failure rate | Rollbacks failing reconciliation / sufficiently checked rollbacks | Report UNKNOWN separately |
| Security control regression | Rollbacks failing security gates / checked rollbacks | Prevents restoring weak old versions |
| Unverified rollback aging | Time stuck at execution done without validation | Counters fake "green deployment" |

### 26.2. Numerical example

Suppose:
- Trigger at **10:00**.
- Decision at **10:04**.
- Rollback starts at **10:06**.
- Execution finishes at **10:13**.
- Minimum checkout journey restored at **10:16**.
- Security/data verification finishes at **10:24**.

Results:
- Decision latency: **4 minutes**.
- Execution duration: **7 minutes**.
- Verification duration: **11 minutes**.
- Time to service restored from trigger: **16 minutes**.
- Time to verified rollback from trigger: **24 minutes**.

Never report "7-minute rollback" and imply the service was fully safe in 7 minutes. Always state milestones and the **assurance window**.

### 26.3. Metrics require quality data

If `t_verified` does not yet exist, never substitute `t_execution_end`. Until rollback passes security gates, **time to verified rollback is undefined**, not 0. If an incident surfaces retrospectively, record timestamp revisions and apply restatement policies.

## 27. Example query controlling rollback status

Assume a governance system tracks these tables:

- `rollback_runs(rollback_id, change_id, status, started_at, execution_end_at, verified_at, environment)`.
- `rollback_gate_results(rollback_id, gate_id, mandatory, result, checked_at)`.

An **illustrative read-only PostgreSQL query** finding rollbacks that finished execution yet **lack mandatory results to be deemed verified**:

```sql
WITH required_gates AS (
    SELECT
        rollback_id,
        gate_id,
        result,
        ROW_NUMBER() OVER (
            PARTITION BY rollback_id, gate_id
            ORDER BY checked_at DESC
        ) AS rn
    FROM rollback_gate_results
    WHERE mandatory = TRUE
),
gate_summary AS (
    SELECT
        rollback_id,
        COUNT(*) AS gate_count,
        COUNT(*) FILTER (WHERE result = 'PASS') AS passed_count,
        COUNT(*) FILTER (
            WHERE result IS DISTINCT FROM 'PASS'
        ) AS unresolved_count
    FROM required_gates
    WHERE rn = 1
    GROUP BY rollback_id
)
SELECT
    r.rollback_id,
    r.change_id,
    r.status,
    r.execution_end_at,
    r.verified_at,
    COALESCE(g.gate_count, 0) AS recorded_mandatory_gates,
    COALESCE(g.unresolved_count, 0) AS recorded_unresolved_gates
FROM rollback_runs AS r
LEFT JOIN gate_summary AS g
  ON g.rollback_id = r.rollback_id
WHERE r.execution_end_at IS NOT NULL
  AND (
    r.verified_at IS NULL
    OR COALESCE(g.gate_count, 0) = 0
    OR COALESCE(g.unresolved_count, 0) > 0
  )
ORDER BY r.execution_end_at DESC;
```

### 27.1. Critical limitations

- The query sees only **registered gates**; it cannot spot mandatory gates omitted entirely without an expected-gates registry.
- Selecting latest tests via `checked_at` needs a `test_run_id` tie-breaker when timestamps collide or test results are versioned.
- `result = PASS` in DB does not prove valid evidence; inspect sources, scopes, reviewers, and versions.
- `verified_at` might be mistakenly populated with deployment timestamps; audit how this field is written.
- A rollback in `VERIFICATION_FAILED` may continue incident recovery per policy; queries do not grant status approvals.
- Does not replace comparing rollback targets against security baselines or analyzing data integrity.
- Never use query results to bypass approvals or directly edit production.

A complete program combines expected-gate registries, evidence QA, real-time data source health, scope inventories, and independent assessment.

## 28. Case study: Rolling back a release that broke tenant authorization

**Hypothetical context:** a SaaS platform deploys `orders-api v2.7`. The release adds cache optimization and alters cache key construction. The system uses shared Redis and a multi-tenant database; security policy requires **tenant A cannot read tenant B's data** via API, export, or cache.

### 28.1. Incident

- `09:00`: rollout begins at 10% traffic.
- `09:07`: synthetic testing across tenants A/B detects a cached response leaking wrong-tenant data in one case.
- `09:08`: deployment pipeline pauses, halting traffic ramp.
- `09:10`: security on-call reproduces a negative test; opens incident, assesses data exposure.
- `09:12`: team traces root cause to cache key `order_id` missing `tenant_id`.
- `09:14`: feature flag disables the new cache path for canary, confirming responses are blocked.
- `09:18`: evaluates rolling back to `v2.6`.
- `09:20`: confirms `v2.6` lacks related known flaws and matches current schema; new cache entries must be isolated/excluded from read paths per procedure.
- `09:25`: change authority approves bounded rollback after preflight.
- `09:32`: traffic routes back to stable release; new-version workloads stay retained with logs for incident handling.
- `09:39`: negative tests confirm in-scope REST paths show zero cross-tenant reads; data reconciliation and audit coverage keep running.
- `09:48`: reviewer confirms mandatory gates for restored traffic; investigation into potentially exposed data **remains open**.

This is a **hypothetical learning timeline**, not a real event or mandatory blueprint for every SaaS.

### 28.2. Why "roll back v2.6" is not enough

At least five issues remain:

1. **Cache state:** entries written by v2.7 may persist and be read incompatibly by v2.6.
2. **Security exposure:** if data was served to the wrong tenant, reverting code **does not un-leak already read data**.
3. **Background jobs:** export workers may still run v2.7.
4. **Identity:** token/tenant binding must be verified beyond just the cache fix.
5. **Scope:** public API tests omit admin/export routes and data copies.

Thus **security incident assessment** and **rollback verification** are linked streams never collapsed into one close button.

### 28.3. Post-rollback matrix

| Assertion | Test | Expected | Hypothetical status |
|---|---|---|---|
| REST reads do not leak cross-tenant | Negative tests A→B and B→A | Zero wrong-tenant data returned | PASS in tested set |
| Cache path avoids stale semantic entries | Verify versioned namespace and cache-invalidation procedure | Zero cross-tenant hits | PASS post-check |
| Export jobs preserve tenant isolation | Check worker versions and negative export tests | Zero cross-tenant exports | PENDING_VALIDATION |
| Production image matches approved build | Release digests and runtime inventory | Stable version across full scope | PASS |
| Auditing/monitoring operational | End-to-end canary event | Adequate source coverage | PASS for checked sources |
| Historical data impact | Incident investigation/data lineage | Scope and likelihood of exposure determined | UNKNOWN |
| Database consistency | Invariants and reconciliation | Zero valid data lost | PASS within tested transaction scope |

### 28.4. Scoped conclusion

An appropriate conclusion:

> "Within tested public REST read traffic, `orders-api` reverted to the target stable release, the new cache path is disabled, and negative tests no longer reproduce cross-tenant responses. However, export jobs await verification and potential pre-rollback data exposure remains under investigation. Accordingly, **partial scoped rollback verification** is confirmed, while **the incident cannot close nor can full tenant isolation be declared assured**."

Reviewers should apply `ROLLBACK_VERIFIED` strictly to the verified scope if policy allows scoped verification; top-level security assurance remains unmet while mandatory branches stay UNKNOWN.

## 29. Case study: Rolling back database migration and payment transactions

**Hypothetical context:** `checkout v3` adds column `settlement_state` and emits new events to a payment processor. Post-rollout, several orders receive wrong statuses, yet payment confirmations already reached external systems.

### 29.1. Options to compare

| Option | Benefits | Risks and conditions |
|---|---|---|
| Immediate app v2 rollback | Cuts buggy new logic | Does old app understand new schema/events? |
| Restore DB snapshot pre-release | Reverts DB to pre-change state | Loses transactions acknowledged post-snapshot |
| Disable new payment path | Rapidly isolates faulty logic | Must inspect queued events and interim writes |
| Rollforward hotfix | Preserves schemas/transaction history | Must verify exact fix without new regressions |
| Compensating transactions | Corrects business effects externally | Refunds/reconciliation carry fees, audits, permissions |
| Failover to DR | Restores service capacity | Replicas hold the exact same bad data; won't fix logic |

### 29.2. Context-appropriate decision

An organization may:
1. Hold rollout and safely disable the new payment path.
2. Pause new traffic if integrity cannot otherwise be protected.
3. Snapshot state and preserve evidence.
4. Reconcile payment IDs, idempotency keys, events, and DB commits.
5. Check whether app v2 remains compatible with `S1+S2` schema.
6. Choose hotfix/rollforward over snapshot restores that wipe transactions.
7. Inspect incomplete transactions and needed compensating actions.
8. Resume only after data/business/security gates PASS.

There is no "default right answer"; the aim is **avoiding lost data or double charges** while fixing new logic.

### 29.3. Lesson

Reverting a binary to v2 can be fast, whereas **restoring transaction integrity** can take hours and external coordination. Reports must separate execution time from time to verified data/business recovery.

## 30. When rollback reintroduces a security vulnerability

This is a pivotal scenario in **security change assurance**.

**Scenario:** `v5.3` patches a severe authorization flaw, yet rollout causes latency spikes and request timeouts. `v5.2` carries the authorization flaw and **cannot serve as a safe rollback target**.

### 30.1. Never use availability to override confidentiality

A decision driven solely by "latency spiked, so roll back" can reintroduce a known flaw into production. Instead:
- Pause rollout and assess fault severity.
- Throttle traffic or disable non-critical features if possible.
- Use canary/blue-green while keeping security controls intact.
- Produce a verified hotfix/rollforward.
- If an interim workaround is needed, apply compensating controls with scope/expiry/owner and risk approval **if permitted**.
- Monitor exploitation signals and security consequences throughout transition.

### 30.2. Principle against undoing essential protections

Never automatically restore:
- Vulnerable releases blocked by security policy.
- Suspected compromised credentials/tokens.
- Previously revoked public IAM/network access.
- Invalid encryption/key policies.
- Mandatory auditing mechanisms unsupported in the older release.
- Required data retention or privacy controls already applied.

Lacking a safe rollback, **never force rollback**; pivot to **incident containment, emergency rollforward, or approved alternative recovery** backed by evidence.

## 31. KPIs/KRIs and executive reporting on rollback quality

Governance reporting should convey **rollback readiness**, **actual impact**, **evidence sufficiency**, and **residual risk**.

### 31.1. Sample scorecard

| Domain | Metric or question | Interpretation |
|---|---|---|
| Readiness | % high-risk changes with rehearsed rollback plans | Scoped design readiness |
| Target safety | % rollback targets evaluated for security baseline/compatibility | Does not guarantee runtime outcome |
| Execution | Time to execution done | Not yet verified recovery |
| Verification | % rollbacks passing all hard gates | Measures evidence-backed outcomes |
| Data | Rollbacks requiring reconciliation or causing integrity issues | Surfaces stateful risks |
| Detection | % triggers detected and escalated on time | Requires complete source coverage |
| Unknowns | Rollbacks lacking telemetry or tests | Must never merge into PASS |
| Risk | Rollbacks reintroducing vulnerabilities/findings | Flags poor target selection |
| Repeat problems | Changes rolled back multiple times | Reflects pre-deployment release/testing quality |
| Recovery | Time to verified business restore and RTO/RPO alignment | Focuses on business impact |
| Governance | Emergency changes with proper approval/evidence/review | Protects auditability |
| Remediation | Post-rollback findings with owners and retests | Ensures continuous improvement |

### 31.2. Never optimize for "fastest rollback"

If a team rolls back an image in 2 minutes while skipping data reconciliation, keys, and authorization, speed metrics look stellar while risk climbs. Leadership needs visibility into:
- **N rollbacks and scope**.
- **Verified vs. execution-only vs. UNKNOWN**.
- **Data/security failure cases**.
- Rollback duration across **comparable system classes**.
- Root causes and post-incident actions.
- Open exceptions/risk approvals.

### 31.3. Hypothetical figures, not real conclusions

Suppose this period saw 12 rollbacks:
- 7 passed all business/data/security gates.
- 2 reached execution done only, awaiting revalidation.
- 2 hit data/compatibility FAIL and remain in recovery.
- 1 was canceled in favor of a safe rollforward.

Never report "11/12 rollbacks succeeded" by lumping 7 PASS + 2 unverified + 2 FAIL together. Clearer reporting: **7 verified, 2 pending, 2 failed/recovering, 1 safe alternative chosen**, with risk severity, owners, and deadlines per group. Numbers illustrate methodology only.

## 32. Practical exercise: Verifiable rollback change

**Scenario:** an enterprise deploys `checkout-api v4.2` to a 20% canary. The release modifies:
- Authorization middleware and group mappings.
- Database schema `S1→S1+S2`.
- Feature flag `payment_fast_path`.
- A service account IAM role.
- Event format sent to the payment gateway.
- Logging collector on one production cluster.

Within 15 minutes, error rates spike and a synthetic tenant-isolation negative test fails. The change owner proposes a Deployment rollback command. Initial evidence inventory:

| Code | Observation |
|---|---|
| A | Stable `v4.1` retains its artifact digest and pipeline record |
| B | `v4.1` had a broad read-permission finding with no evidence of a fix |
| C | Database already wrote rows into the new `settlement_state` column |
| D | 150 events already published to the payment processor |
| E | Feature flag has a kill switch tested in staging, untested in production |
| F | GitOps still points desired revision to `v4.2` |
| G | One production cluster stopped sending audits to the central sink |
| H | IAM team reverted the policy, yet old access tokens remain valid |
| I | Pre-release backup snapshot exists, yet subsequent transactions were acknowledged |
| J | Platform reports Deployment undo finishes in minutes |
| K | SRE tested the `v4.1` health endpoint, not the critical checkout journey |
| L | Emergency change authority is on-call; business owner demands zero lost transactions |

### 32.1. Tasks

1. Distinguish **trigger**, **symptom**, **confirmed impact**, **security incident**, and **scope/data gaps** across A–L.
2. List at least **8 preflight conditions** before deciding rollback/rollforward.
3. Explain why **never blindly roll back to v4.1** until B is resolved.
4. Compare **feature disable**, **traffic shift**, **app rollback**, **safe rollforward**, and **DB restore** across CIA, timing, compatibility, and risk.
5. For C and I, explain why auto down-migration or restoring the old snapshot is prohibited.
6. For D, design a reconciliation checklist: event IDs, payment IDs, idempotency keys, acknowledgment states, retries.
7. For E/F, explain how to prevent the source of truth from redeploying the faulty revision and how to verify runtime flag state.
8. For G, identify data-quality limitations and conditions to restore audit coverage.
9. For H, design checks for effective IAM, tokens/sessions, keys/secrets, and negative tests.
10. For K, propose at least **5 business/security gates** sufficient to authorize traffic resumption.
11. Draft a **GO/NO-GO decision record** with choice, rationale, authority, risk, scope, and timestamps.
12. Draft a YAML rollback plan with current/target releases, schema compatibility, dependencies, tests, evidence refs, and valid PENDING statuses.
13. Draw a sequence or dependency graph across API–DB–queue–gateway–IAM–logging to establish verification order.
14. Propose a **rollback failure path** when the older service version cannot decrypt data encrypted with a new key.
15. Given timeline trigger 10:00, decision 10:04, start 10:06, execution done 10:13, business restored 10:16, security/data verification 10:24, calculate the timing metrics from Section 26.
16. Write a 200–300 word assurance brief for CISO/CTO: **what was executed, what was proven, what remains unknown, risks to manage, and next decision**.

### 32.2. Self-assessment hints

- **B:** rollback target carries an unresolved flaw requiring a security gate; never pick it solely because an image exists.
- **C:** new schema/writes may clash with v4.1; inspect matrix and data invariants.
- **D:** external payment side effects do not reverse upon deploying an older version.
- **E/F:** kill switches and GitOps reconciliation aid containment yet require runtime evidence.
- **G:** missing telemetry leaves certain security assurance claims UNKNOWN.
- **H:** policy reversion does not immediately invalidate all old tokens; inspect platform semantics and effective lifetime.
- **I:** restoring a pre-release snapshot risks erasing acknowledged transactions.
- **J:** technical undo time is not time to verified rollback.
- **K:** health endpoints never replace checkout, authz, data integrity, audit, and KMS checks.
- **L:** business owner and security/change authority must coordinate within decision rights; neither unilaterally overrides hard gates.

A strong response **never selects rollback by reflex**, instead proving which recovery strategy satisfies security, integrity, and continuity objectives **under the scenario's constraints**, backed by evidence and clear ownership.

## 33. Common mistakes

1. **Rolling back the instant an alarm rings:** skips root-cause analysis, false-positive filtering, and reversal risks.
2. **Assuming the prior release is always safe:** older builds may carry CVEs/authorization flaws.
3. **Saving only mutable image tags:** rollback targets lack provenance or digests.
4. **Lacking a pre-change plan:** scrambling for schemas and backups only after failure strikes.
5. **Defining no rollback window:** pushing data migrations past the point of safe return.
6. **Skipping backward-compatibility checks:** old app crashes on new schema.
7. **Running arbitrary down migrations:** destroys valid newly written data.
8. **Restoring snapshots without reconciliation:** erases acknowledged transactions.
9. **Ignoring external side effects:** captured payments or dispatched events do not auto-recall.
10. **Skipping idempotency checks:** replays cause duplicate transaction processing.
11. **Uncoordinated multi-team actions:** concurrent DB, API, IAM, network rollbacks trigger races.
12. **Reverting only Git, ignoring runtime:** controller hasn't synced or cluster drifted.
13. **Running imperative undo under GitOps:** desired state re-deploys the broken release.
14. **Checking only Pod Ready:** user journeys and security controls can still FAIL.
15. **Ignoring effective IAM and sessions:** old permissions/tokens remain usable.
16. **Restoring compromised secrets:** reopens the intrusion path.
17. **Changing KMS policies without decrypt checks:** leaves data unrecoverable.
18. **Failing to preserve audit/forensic evidence:** obscures real impact.
19. **Skipping telemetry health checks:** "zero alerts" becomes false assurance.
20. **Conflating rollback with incident response:** attacker persistence remains active.
21. **Ignoring feature-flag propagation:** lingering instances keep running faulty logic.
22. **Overlooking caches and background jobs:** old/new states clash.
23. **Leaving blast radius unbounded:** automated rollbacks amplify impact.
24. **Lacking an alternative plan:** rollback stalls with zero fallback.
25. **Treating execution done as verified:** omits data/security/business gates.
26. **Failing to record approvals and rationale:** audits cannot verify authority.
27. **Hiding UNKNOWNs:** missing coverage gets counted as PASS.
28. **Closing incidents post-rollback:** prior exposure or impact still demands investigation.
29. **Measuring only command runtime:** ignores decision, verification, and true recovery.
30. **Failing to stratify rollbacks by risk:** averages stateless services together with database migrations.
31. **Skipping root-cause review:** identical faults recur in the next release.
32. **Skipping post-rollback monitoring:** regressions reappear as traffic rises.
33. **Overwriting revised evidence:** alters prior-period conclusions without an audit trail.
34. **Using one staging rehearsal to certify all production rollbacks safe:** scope does not match.
35. **Retiring compensating controls prematurely:** opens new risk paths.
36. **Setting zero-rollback KPIs:** pressures teams to avoid necessary rollbacks despite active risk.

## 34. Rollback decision and acceptance checklist

### 34.1. Before authorizing execution

- [ ] Change/incident ID, scope, owner, severity, and trigger are clear.
- [ ] Target state/release has version, digest, provenance, and security review.
- [ ] Does not reopen security flaws or revoked credentials/permissions.
- [ ] Schema/data compatibility and external side effects analyzed.
- [ ] Backups, reconciliation, or rollforward ready if irreversible.
- [ ] GitOps/IaC controllers and sources of truth coordinated.
- [ ] Safe compatibility plan exists for IAM/KMS/secrets/service accounts.
- [ ] Monitoring/audit canaries/negative tests ready.
- [ ] Stop conditions and fallbacks defined if rollback fails.
- [ ] Authorized official recorded decision and risk rationale.

### 34.2. After execution

- [ ] Runtime releases/configs match target across exact assets.
- [ ] Business journeys and availability gates pass within scope.
- [ ] Data integrity, queues, payments, and event states reconciled.
- [ ] Authorization/identity/crypto/network/security gates pass.
- [ ] Audit log sources and detectors have health/evidence.
- [ ] Remaining side effects have owners and compensation plans.
- [ ] All FAIL/UNKNOWN items raised as findings, never "closed green."
- [ ] Assessor/reviewer confirms evidence and conclusion limitations.
- [ ] Related risk/exception/incident records updated separately.
- [ ] Post-rollback monitoring, resume conditions, and revalidation assigned.

## 35. Summary

**Rollback change** is an essential safety capability during system changes: **reverting or transitioning to an accepted target state with controlled impact and confirming evidence**. Not every change can be undone; database writes, payment events, compromised credentials, IAM sessions, KMS keys, or exposed data can leave **side effects that redeploying an image cannot erase**.

In the `SECURITY_SECURITY_ASSURANCE` program, rollback evaluation follows the chain **business/security objectives → change risk → approved target state → reversible dependencies → decision gate → execution → data/security/business verification → evidence → residual risk and revalidation**. When a rollback target carries an old vulnerability, evaluate containment or safe rollforward rather than restoring a weak version. A system that **merely rolled back cleanly at the technical tooling level** cannot yet be declared safe; accurate conclusions state **what was verified, in what scope, at what timestamp, and which responsibilities remain incomplete**.
