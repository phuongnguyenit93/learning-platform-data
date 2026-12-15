# Pre-change evidence: Evidence before changes to ensure safe deployment

An operations team prepares to update a production IAM policy. The pull request is approved, the CI pipeline is green, and the change ticket reads "checked." After deployment, the payment service can no longer write to its queue; the team wants to roll back, yet never saved the prior effective permissions configuration, nor do they know which new accounts appeared outside the reviewed list. The difficulty goes beyond fixing the bug: **there is no trustworthy evidence of the pre-change state for comparison, verification, and recovery**.

**Pre-change evidence** is the collection of data, verification results, decisions, and artifacts **gathered, verified, and preserved before a change executes on the target scope**. It answers: what state is the system currently in, what does the change intend to touch, what security requirements and risks apply, have readiness conditions been met, who approved it, and if deployment or rollback hits trouble, what baseline serves as the reference?

In the **Change assurance** chapter of the **SECURITY_SECURITY_ASSURANCE** module, pre-change evidence forms part of an evidence-backed assurance argument: **security objectives → change scope → baseline and risk assessment → tests/authorization → release gate → post-change measurement → findings/remediation**. These records support not only the Change Advisory Board (CAB) but also engineering, security review, audit, incident response, disaster recovery, and continuous assessment across development/operations.

After this lesson, learners can identify what evidence to collect prior to each change type, establish accurately scoped and timely baselines, distinguish design/testing/approval evidence, assess reliability and rollback readiness, organize an evidence manifest, set clear GO/NO-GO conditions, and handle evidence gaps responsibly.

## 1. How does pre-change evidence differ from a change ticket?

A **change ticket** is the administrative record of a request and its progress. **Pre-change evidence** comprises the factual records supporting the conclusion that the change **is sufficiently understood, meets deployment preconditions, and has verifiable outcomes**. Tickets often link to evidence yet never replace the evidence itself.

| Artifact | Answers the question | Example |
|---|---|---|
| **Change request** | What is changing, why, when, and who is accountable? | CR-1042: tighten IAM permissions for the payment service. |
| **Pre-change baseline** | Prior to deployment, what are the actual config and behavior? | Export of effective permissions, runtime rights, transaction success rate. |
| **Risk/impact assessment** | If the change goes wrong or is omitted, what could happen? | Lost queue write access, data leak, transaction outage, or log loss. |
| **Pre-change test evidence** | Under what conditions was the proposed change adequately tested? | Allow/deny tests, integration, backup/restore rehearsal, config policy gate. |
| **Approval evidence** | Who has authority to permit execution and under what conditions? | Electronic approval bound to exact revision, scope, change window. |
| **Change execution evidence** | Once started, which steps occurred? | Deployment logs, run ID, artifact digest. |
| **Post-change evidence** | Does the new state meet acceptance/security criteria? | New effective policy, post-deploy business and log checks. |
| **Rollback/failback evidence** | Was the recovery approach tested and verified? | Restore test, revert record, post-recovery data reconciliation. |

**Never use a post-change screenshot to assume the pre-change state.** Once the original baseline is missing, you cannot reliably infer prior state solely from current config. Similarly, an approved pipeline does not mean deployment risk is zero.

### 1.1. Timestamps to keep distinct

~~~text
T_identify     Identify need for change
T_assess       Analyze risk and scope
T_prepare      Collect baseline, test results, and approvals
T_freeze       Lock eligible revision of scope/plan/evidence
T_execute      Begin change in target environment
T_verify       Verify new state and business impact
T_close        Review, record conclusion, open findings if needed
~~~

Pre-change evidence is primarily produced **before T_execute**, though it may need refreshing right up to deployment if the system changes continuously. Any scope or risk-condition change post-approval requires **reassessment** rules; never reuse an old approval for an altered revision.

## 2. Pre-change evidence as an assurance argument

Consider the claim: "The access policy change can be deployed within acceptable risk and verified post-deployment."

An assurance case for this claim decomposes as:

~~~mermaid
flowchart TD
    O["Security objective: protect data and sustain service"] --> C["Claim: change is eligible for execution"]
    C --> S["Scope and dependencies locked"]
    C --> R["Risks/impacts and threats assessed"]
    C --> B["Trustworthy current-state baseline"]
    C --> T["Evidenced tests and rollback readiness"]
    C --> A["Authorized approval for exact revision"]
    S --> E["Evidence package: inventory, diagrams, diffs, tests, signatures"]
    R --> E
    B --> E
    T --> E
    A --> E
    E --> G{"Pre-change gate"}
    G -->|GO| X["Controlled deploy and post-change verification"]
    G -->|NO-GO / INCONCLUSIVE| Y["Close gaps, shrink scope, replan, or escalate"]
~~~

The argument's **warrant** must explain why the selected evidence sources **adequately cover critical impact paths**. For instance, staging tests help predict production only once differences in config, data, scale, and permissions are evaluated. If staging mocks IAM policies while production uses a different federation setup, a green test is insufficient.

### 2.1. Strong evidence does not mean a favorable outcome

A pre-change evidence bundle may be completely thorough yet prove a **NO-GO condition**: backup restore tests failed, rollback permissions do not exist, or a network bypass path exists. That remains valuable evidence because it prevents an uncontrolled change.

A nicely formatted dossier full of documents yet lacking provenance, scope, or acceptance criteria delivers no assurance. Distinguish **artifact existence** from **an artifact's ability to support a decision**.

## 3. Four objective groups to prove before changing

### 3.1. Scope accuracy

Which services, assets, accounts, data, dependencies, tenants, regions, and user groups does the change touch? Are standby environments, batch jobs, machine accounts, and third-party support paths omitted from the initial description?

### 3.2. Pre-change state and control effectiveness

Do we know the pre-deployment **effective state**, or only the intended config files? How effectively are IAM, encryption, logging, monitoring, backup, and policy enforcement currently operating, and are there open findings or exceptions?

### 3.3. Verified execution and recovery capability

Do the target artifact, change plan, pre-deployment tests, critical test cases, and rollback/runbook match the right revision, privileges, and environment? Is there a reliable baseline to reconcile against after the change?

### 3.4. Decision authority and accountability

Is the change approved commensurate with risk and by proper authority? Which evidence did the approval rely on, what window does it cover, and what conditions force a halt or reassessment?

All four objective groups must be met **together**. For instance, backups exist yet nobody tested restore; or tests passed yet production approval is missing. A single passing group cannot justify GO.

## 4. Classifying changes and selecting proportionate evidence

A text change with zero runtime impact should not demand the same dossier as rotating production encryption keys. Conversely, never slap a "standard change" label on something to skip scope and impact evaluation when broad permissions or sensitive data are involved.

| Change category | Examples | Essential evidence |
|---|---|---|
| **Pre-approved standard/repeatable change** | Deploying a signed image across a familiar scope via a stable pipeline. | Change model/version, periodic tests, artifact provenance, scope/drift checks, execution conditions. |
| **Normal change** | Modifying IAM role, firewall rule, storage policy, service version. | Inventory, risk assessment, diff, tests, approvals, rollback, and acceptance plan. |
| **Major / high-risk change** | Data region move, schema migration, IdP swap, critical key rotation. | Deep dependency/impact analysis, integrity baseline, DR/readiness, rehearsal, decision gates, multi-party owners. |
| **Emergency change** | Isolating a network zone under attack, revoking compromised keys. | Incident ID, emergency authority, minimal scope, pre-action baseline when feasible, recordings, retrospective review. |
| **Change with external obligations** | Changing data location, subprocessor, retention, or committed encryption. | Clauses/contracts, legal/privacy assessment, required approvals/notifications. |

These groups are guidance only. Actual rules must follow **risk policy, business impact, obligations, and change magnitude**, not merely ticket labels.

### 4.1. Minimum evidence sets vary

A minor feature flag might need only prior state, scope, tests, change privileges, and toggle-off capability. A database migration might need a data snapshot, backfill plan, reconciliation queries, validation, write pauses, RPO/RTO, and decisions for irreversible rollback scenarios.

**Evidence depth = sufficiency to support risk-informed decisions**, not maximizing file counts.

## 5. Scoping: Asset population and dependency mapping

Describing a change as "deploy to service A" is insufficient when A calls queue B, database C, authentication D, and is monitored by logging pipeline E. An IAM change for A can break B; a network gateway change can cut logs to E; a storage encryption change can prevent backup jobs from reading data.

### 5.1. Attributes needed

| Field | Question |
|---|---|
| **Change ID and revision** | Which exact version of the plan/code does the decision govern? |
| **Assets/resource IDs** | Is there a durable list of accounts, regions, clusters, hosts, namespaces, and resources? |
| **Business services** | Which services and business processes could be affected? |
| **Data scope** | Data types, sensitivity, volume, and related laws/clauses? |
| **Identity/network paths** | Human/machine identities, roles, trust boundaries, and access paths? |
| **Upstream/downstream** | Which components send/receive data or events? |
| **Recovery dependencies** | Are backups, KMS, IdP, DNS, control plane, and admin paths in the recovery chain? |
| **Owners/approvers** | Who owns the service, data, security controls, and change decision? |
| **Current exceptions/findings** | Are there active exceptions, accepted risks, or unresolved issues? |
| **Coverage limits** | Could inventory sources miss accounts, regions, or third-party components? |

### 5.2. Reconciling inventory sources

Cross-check CMDB/service catalogs against cloud APIs, IaC state, and runtime discovery as appropriate. If IaC manages only 80 of 100 resources, an IaC diff does not cover the 20 unmanaged resources. Explicitly record 80/100 reconciled and 20 needing handling, rather than claiming "the entire fleet was checked."

### 5.3. Blast radius

~~~mermaid
flowchart LR
    CH["Change: tighten IAM role"] --> API["Payment API service"]
    API --> Q["Payment queue"]
    API --> DB["Transaction DB"]
    API --> LOG["Audit logging pipeline"]
    API --> BACKUP["Backup/restore workflows"]
    ID["Service identity & secret"] --> API
    NET["Network/IAM trust boundary"] --> API
~~~

Impact paths go beyond directly edited services. When a service identity loses permissions, **backup jobs** or **log shipping** can break while API health checks stay green. Pre-change evidence must pinpoint **critical-path and control-path** features to design proper verification.

## 6. Collecting well-sourced current-state baselines

A **pre-change baseline** is an observed state with timestamp, scope, and collection method, used as a comparison point post-deploy or during investigations. A baseline need not be a "clean/safe" state; it may hold misconfigurations or open findings, which must be recorded.

### 6.1. Baseline layers

| Layer | Examples to capture | Purpose |
|---|---|---|
| **Configuration baseline** | Effective IAM policies, firewall routes, TLS settings, feature flags, IaC state. | Exact before/after configuration comparison, drift detection. |
| **Asset baseline** | Accounts, instances, services, deployment versions, image digests. | Know in-scope targets and prior versions for rollback. |
| **Security-control baseline** | MFA enforcement, audit log coverage, encryption state, segmentation, EDR health. | Distinguish pre-existing defects from change-induced regressions. |
| **Functional baseline** | API success rates, job queue status, latency, transaction invariants. | Establish pre-change operational boundaries. |
| **Data baseline** | Counts, checksums per suitable schema/operation, sequence IDs, replica lag, backup state. | Reconcile integrity before/after migration. |
| **Observability baseline** | Log source IDs, alert routes, synthetic test results, SIEM ingest latency. | Determine ability to detect post-change incidents. |
| **Dependency baseline** | Owners and health of IdP, KMS, DNS, secrets, upstream/downstream. | Reduce surprises at shared failure points. |
| **Risk baseline** | Findings, exceptions, accepted risks, and active threats. | Assess real risk delta without erasing history. |

### 6.2. Effective state matters more than "desired state"

A pull request modifying Terraform/IaC may show a clean diff while production has **manual changes** outside IaC. Comparing only two source files misses runtime discrepancies from desired state.

Reconcile:

~~~text
Declared desired state   <- repo/IaC revision
       |
       v
Observed effective state  <- cloud/API/runtime export
       |
       v
Planned target state      <- change diff + migration steps
       |
       v
Acceptance criteria       <- expected controls + business invariants
~~~

Pre-existing drift must be logged as a finding or precondition. Never silently adjust the baseline to report "no differences."

### 6.3. Baselines have a shelf life

An IAM snapshot taken a week before deployment may go stale if new accounts were created during that week. For high-risk changes, enforce snapshot refresh rules or a **drift check immediately prior to execution**, with triggers if assets/permissions change post-approval.

No single industry-wide threshold says "baselines must be under N minutes old." Required freshness depends on rate of change, impact, and re-evaluation time.

## 7. Collecting evidence of security requirements and risk status

Pre-change evidence states not only **how the system currently looks**, but also **what states are permitted**.

### 7.1. Traceability from risk to change

A dossier should allow tracing back:

~~~text
Business/security objective
   -> Threat scenario / risk ID
   -> Requirement / control ID / policy version
   -> Current-state test & findings
   -> Change objective and proposed design
   -> Pre-change test evidence and risk treatment
   -> Approval and execution gates
   -> Planned post-change verification
~~~

For instance, tightening an IAM role requires knowing the least-privilege requirement and the application's valid actions. Simply cutting permission counts might "look safer" while still leaving one dangerous permission or breaking an essential business flow.

### 7.2. Sources to cross-check

- Control baselines and standard versions, and applicability within specific scope.
- Threat models/attack paths relevant to shifting trust boundaries.
- Open vulnerabilities and security findings, and risks that could rise post-change.
- Approved security exceptions and effective/expiration dates.
- Data classification, privacy/contractual duties governing retention, locality, and recipients.
- Business impact analysis, recovery objectives, or service criticality.
- Protective functions the change **must preserve**, such as logging and investigative capability.

A change can remediate one security finding while creating **another compliance deviation**; risk assessment must examine all relevant objectives, not just the finding that prompted the change.

## 8. Evidence for change design and architecture review

An approved design is an important input, yet must link to reviewed implementation and tests.

| Design area | Expected evidence | Challenges to raise |
|---|---|---|
| **Target architecture / data flow** | Trust-boundary diagram, owners, sources/destinations, data sensitivity. | Are there undocumented side channels or data flows? |
| **IAM and machine identities** | Role mappings, intended rights, access paths, and service-account dependencies. | Any wildcard rights, local admin bypasses, or unmanaged tokens? |
| **Network exposure** | Ingress/egress rules, routes, service mesh policies, DNS/endpoint mappings. | Does the new policy widen public exposure or block logs/backups? |
| **Data migration** | Schema diff, migrated data, backfill, consistency model, test scripts. | Risk of data loss, duplicates, unrecoverable rollback, or new read access? |
| **Encryption/keys/secrets** | KMS policy, key ownership, rotation, fallback, decryption dependencies. | Who can decrypt, and are old keys needed for restore? |
| **Resilience/DR** | Replication, backup/restore, failover, RTO/RPO, runbooks. | Does the change break recovery channels or create a shared failure point? |
| **Observability/IR** | Audit event mappings, alert routes, on-call, incident playbooks. | Post-change, do critical trails still reach SIEM? |
| **Supplier integration** | Vendors/subprocessors, API permissions, DPA, support paths. | Does data move to new entities or locations outside approved scope? |

### 8.1. Reviewing assumptions and negative scenarios

Do not check only the "happy path." For privilege changes, ask what happens when a secret expires, an API returns 403, backup needs an old permission, or an out-of-inventory principal attempts access. For network policies, verify sources that **must be blocked**, not only sources that must be allowed.

### 8.2. Distinguishing design approval from implementation evidence

Architecture review confirms the strategy is sound, not that the production artifact follows the design. The pre-change package should include **links to commits, image digests, IaC plans, config bundles, or release candidates** to pinpoint exactly what was reviewed. When revisions change, prior reviews/tests may lose validity.

## 9. CI/CD, IaC, and software supply-chain evidence

For systems with automated pipelines, pre-change evidence typically combines **source review → build/test → artifact provenance → planned deployment**.

~~~mermaid
flowchart LR
    SRC["Source revision + PR review"] --> BUILD["Build job / trusted workflow"]
    BUILD --> ART["Artifact digest / SBOM if applicable"]
    ART --> SCAN["Security tests + policy gates"]
    SCAN --> PLAN["Deployment/IaC plan + affected resources"]
    PLAN --> APPROVE["Change authorization bound to revision"]
    APPROVE --> RELEASE["Pre-deploy gate"]
    RELEASE --> VERIFY["Post-change evidence"]
~~~

### 9.1. What to preserve

| Evidence | Role |
|---|---|
| **Source revision/commit and PR** | Identifies intended code/config change and reviewers. |
| **Build run ID, environment, and workflow version** | Traces how the artifact was produced. |
| **Artifact digest / package/version** | Binds test results and deployment targets to one specific artifact. |
| **Dependencies/SBOM where applicable** | Supports component control and supply-chain vulnerability management. |
| **SAST/SCA/container/IaC scanning** | Detects a set of risks within tool coverage. |
| **Policy-as-code outputs** | Proves guardrails were evaluated on the plan/artifact. |
| **IaC plan or config diff** | Lists resources slated for creation/modification/deletion. |
| **Secrets checks** | Confirms artifacts/configs contain no unauthorized secrets and key distribution is appropriate. |
| **Signed approval / release authorization** | Identifies approver for exact version, scope, and deploy window. |

A **green pipeline** proves only that jobs ran per configured logic and returned expected results in that run. It does not automatically prove complete coverage, zero false negatives, or that deployed production code matches what was tested.

### 9.2. Binding all decisions to an immutable identifier

If tests run on commit A yet deployment pulls an image built from commit B, the evidence chain breaks. One governance pattern binds:

~~~text
change_id
  -> approved_source_revision
  -> build_run_id
  -> artifact_digest
  -> security_test_run_ids
  -> infrastructure_plan_id
  -> approval_decision_id
  -> deployment_target_scope
~~~

Depending on technology, use cryptographic digests, provenance attestations, signatures, and controlled artifact registries. Valid signatures show an artifact ties to a signing key per the trust model; **they do not prove an artifact is safe** if the pipeline, source, or key is compromised.

### 9.3. Preventing TOCTOU (time-of-check to time-of-use)

A plan may PASS at 10:00 while production drifts at 10:20 before execution at 10:30. This is the risk that **checked conditions are no longer true at the time of use**. Mitigate by refreshing plans, locking state appropriately, verifying expected versions, limiting concurrent changes, and re-reconciling resource populations prior to high-risk operations.

## 10. Pre-change test evidence: What was tested and what was not?

Test evidence must state **target, environment, method, data, results, and limitations**, not merely passing test counts.

### 10.1. Useful test categories

| Test | Claim it can support | Does not prove by itself |
|---|---|---|
| **Unit/security tests** | Code or policy logic satisfies specific cases. | Full production behavior or runtime configuration. |
| **Integration tests** | Mocked/provisioned dependencies interact properly. | That omitted dependencies are safe. |
| **Positive functional tests** | Valid business flows operate. | That unauthorized behavior is blocked. |
| **Negative security tests** | Certain invalid paths/conditions are denied. | That every bypass path was tried. |
| **Performance/load tests** | System handles load under test configuration. | That production scale shares the same limits if environments differ. |
| **Policy/IaC tests** | Plan/config satisfies rules in defined scope. | That runtime is deployed identically. |
| **Backup restore rehearsal** | Test data can be recovered under tested conditions. | That the latest production backup restores cleanly without data loss. |
| **Security monitoring test** | Test events traverse pipeline and alerts reach target. | That zero telemetry gaps exist outside tested sets. |

### 10.2. Recommended test metadata

- Test run ID, framework/tool version, commit/artifact digest.
- Environment and material differences from production.
- Input dataset, safe data classification, test accounts, and privileges.
- Preconditions, expected vs. actual outcomes, timestamps.
- PASS/FAIL/SKIP/INCONCLUSIVE cases, not only total passes.
- Negative samples, boundary conditions, and fault injection if approved.
- Mapping test case → requirement/control/threat scenario.
- Owner of discovered findings and remediation/retest status.
- Evidence of untested areas, exceptions, and risk decisions.

### 10.3. What if a test fails?

Never delete FAIL results from reports after patching one line of code. Create a **retest run** tied to the new version; a change baseline is ready only once mandatory gates pass or valid risk/exception handling exists under proper authority and obligations. Specifically, an exception for an incomplete security test never waives mandatory contractual release requirements.

## 11. Risk assessment for the change action itself

A change can reduce long-term security risk while introducing risk **during deployment**, requiring two assessment axes.

### 11.1. Two types of risk

| Axis | Examples | Question |
|---|---|---|
| **Risk of not changing** | Authorization flaw persists, key exposed, outdated baseline. | If left unchanged, which attack scenarios persist and for how long? |
| **Risk of changing** | Queue rights broken, decryption key lost, data loss, log delay, downtime. | If deployed wrongly, what are the business/security impacts and recoverability? |

Make balanced decisions based on risk and permissible conditions. Never delay containment of an active incident merely for incomplete normal-change paperwork; use the controlled emergency process.

### 11.2. Pre-change threat scenarios

A brief threat model can ask:

1. Does the change introduce new trust boundaries, endpoints, or privileges?
2. Does it expand retrievable data or storage locations?
3. Does it impair logging/detection or block response channels?
4. Does it create new secrets/credentials, alter rotation, or shift root trust?
5. Does it break backups, replication, failover, or integrity verification?
6. Does it rely on an un-evidenced vendor or configuration?
7. Could rollback reopen the vulnerability being fixed?
8. Under partial success, could the system enter an inconsistent permission state?

### 11.3. Pre-change risk register

Each risk scenario should record ID, asset, inherent/current risk, existing controls, planned mitigation, owner, acceptance threshold, stop trigger, and evidence. Do not write "Risk: Medium" without rationale. When scope changes significantly after review, update the assessment.

## 12. Rollback and recovery readiness must be evidenced beforehand

**Having a rollback paragraph in a runbook does not mean rollback is viable.** Changes to schemas, encryption, secrets, replication, and permissions can make rolling back data or configs more dangerous than keeping the new state.

### 12.1. Minimum questions

| Topic | Evidence to check |
|---|---|
| **Known-good version** | Are the old artifact/config/version accurately identified and still retrievable? |
| **Backup/recovery point** | Is an appropriate backup created, successful, and restorable under needed conditions? |
| **Key/credential dependency** | Are old keys and secure admin recovery paths still accessible? |
| **Data backward compatibility** | Does the new schema write data unreadable by the old version? |
| **Rollback steps and owners** | Are commands/sequences reviewed, with permissions, on-call staff, and approval checkpoints? |
| **Trigger and decision authority** | Which error budget, security signal, integrity mismatch, or downtime forces a stop? |
| **Maximum safe rollback window** | After what point have data or protocols shifted such that direct revert is unsafe? |
| **Recovery acceptance** | Who verifies data, functionality, and security controls post-rollback? |

### 12.2. A rollback can reopen a finding

If a change remediates public exposure, rolling back to the old image/config can restore the flaw. The plan must include **mitigations upon rollback** (e.g., gateway block, feature flag, or scope narrowing), rather than assuming operational recovery equals security recovery.

### 12.3. Drill results and limitations

A staging restore test supports recoverability within tested bounds. It does not replace evidence that the **latest backup** was taken, is decryptable, and matches production data. For high-risk data changes, examine transaction reconciliation, actual RPO/RTO, and responsibility for data written during transition.

## 13. Data baseline and transaction integrity prior to migration

For schema/data migrations, pre-change evidence must verify **no loss, no duplication, no broken relationships, and no data boundary violations**.

### 13.1. Useful facts to capture

- **Schema version** and tables/collections/constraints being altered.
- **Population/counts** grouped by business key, partition, or meaningful time period.
- **Reference integrity:** foreign keys, uniqueness, inter-record relationships.
- **Sequence/cursor/watermark** for CDC, queues, and batch processing.
- **Checksums/digests** over datasets with canonicalization documented where appropriate.
- **Replication lag** and consistency model at the pre-change mark.
- **Backup/snapshot ID**, encryption/key ID, and restore test evidence.
- **In-flight transactions** and pause/quiesce or reconciliation approach.
- **Privacy/data retention** for extra copies generated during migration.

### 13.2. Hashes/counts are not enough for all cases

Two tables with identical row counts can differ in content. Aggregate checksums may lose meaning if ordering, encoding, or data types change; document canonicalization algorithms and scope. With live transactions, pre/post figures are comparable only when **transaction cutoffs** or reconciliation methods for interim changes are defined.

Do not paste raw customer data metrics into broadly accessible tickets just to prove integrity. Store raw sources under access controls and keep redacted/aggregated summaries with lineage.

## 14. Pre-change security baselines: IAM, network, secrets, and audit

Security layers must be measured prior to changing to catch regressions, with each layer requiring distinct evidence.

### 14.1. IAM and privileged access

- Export effective roles/policies and in-scope principals.
- Check service identities, break-glass, local admins, external federation, and vendor access.
- Reconcile access reviews, unexpired exceptions, and rollback permissions.
- Define a set of **allow tests and deny tests** to prove least privilege and functionality post-change.
- Never let "rollback readiness testing" leave behind unexpiring over-privileged admin accounts.

### 14.2. Network and trust boundaries

- Record routes, ingress/egress, firewall policies, security groups, DNS/service discovery, and network identities.
- Check public exposure and paths to logs, backups, KMS, IdP, and monitoring.
- Establish traffic/synthetic test baselines for paths that must stay open and paths that must stay blocked.
- When modifying segmentation, verify failover and emergency admin paths.

### 14.3. Secrets, encryption, and key management

- Identify key IDs/versions, owners, access policies, rotation plans, and decrypt/restore dependencies.
- Never export plaintext secrets or private keys into evidence; use metadata and safe tests.
- Check key rollover, revocation, fallback, re-encryption, and backup decryption before changing.
- Evidence that a "KMS key exists" does not prove all encrypted data is recoverable.

### 14.4. Logging, alerting, forensic readiness

- Lock down log sources, audit event types, retention, ingest paths, timestamps, and on-call routing.
- Execute safe synthetic events and verify arrival at destinations pre-change when needed.
- Document pre-existing logging gaps so they are not confused with regressions.
- If a change could impact SIEM, maintain an independent observation channel or an approved manual fallback.

## 15. Change windows, authority, and approval evidence

A thoroughly tested change deployed at the wrong time or under the wrong authority still poses risk.

### 15.1. Fields an approval should contain

| Attribute | Meaning |
|---|---|
| **Change ID/revision and scope** | Approval binds to exact proposal, artifact/plan, assets, and targets. |
| **Reviewer roles** | Security, service owner, data owner, change authority, legal/privacy as needed. |
| **Decision and timestamp** | APPROVED/CONDITIONAL/REJECTED with effective timestamp and decision maker. |
| **Mandatory conditions** | Required passing tests, backups, rollback owner, and active monitoring. |
| **Maintenance window** | Timing, timezone, blackout windows, and on-call staff. |
| **Risk/exception reference** | Accepted risks under what authority, expiry, and conditions. |
| **Communication plan** | Which users, support, vendors, incident/DR teams must be notified? |
| **Stop/rollback authority** | Who can halt or trigger rollback on signals. |
| **Reassessment trigger** | If scope, artifact digest, data classification, or risk changes, re-approve. |

**An approval signature is evidence of a decision**, not evidence that security tests passed. An unauthorized approval cannot be fixed by relabeling the change "standard" post-deployment.

### 15.2. Do not approve indeterminate filenames

Rather than "approve deployment latest-build," bind to commit/artifact digest, environment, manifest, plan hash/version, and test run IDs. When the pipeline builds a new artifact, gates must check whether prior approval still holds or supplemental review is needed.

## 16. Pre-deployment Go/No-Go gates

Organizations should define a risk-tiered gate table for consistent, defensible, auditable decisions.

| Gate | Conditions for GO | Conditions for NO-GO / investigation |
|---|---|---|
| **G1 — Scope** | Population and dependencies sufficiently trusted; change scope locked. | Critical assets unidentified or blast radius exceeds review. |
| **G2 — Risk** | Current risk assessment complete; high risks treated or validly decided. | New incident, changed exposure, or risk owner has not signed mandatory conditions. |
| **G3 — Target artifact** | Revision/build/plan aligns with tested and reviewed components. | Artifact digest mismatch or drift affecting conclusions. |
| **G4 — Tests** | Required positive/negative/security/functional tests pass in scope. | Bypass path or mandatory security gate FAILS; skipped tests unresolved. |
| **G5 — Recovery** | Backup/rollback/forward-fix meets requirements with execution privileges. | Lacks restore capability, required keys missing, revert plan loses data. |
| **G6 — Observability** | Logging/metrics/alerts and response channels adequate to detect post-change faults. | Change blinds critical audit sources without a safe fallback. |
| **G7 — Approvals** | Right person, right revision, right window, clear conditions. | Missing authority or unresolved external obligations. |
| **G8 — Execution readiness** | On-call staff, runbook, stop thresholds, and communications ready. | Missing stop-decision owner or unsuitable change window. |

### 16.1. GO, NO-GO, and INCONCLUSIVE are not the same axis

- **PASS:** reliable evidence shows the specific gate is met.
- **FAIL:** evidence shows the gate is not met.
- **INCONCLUSIVE:** insufficient evidence or undetermined scope to conclude.
- **NOT_APPLICABLE:** gate genuinely does not apply, with confirmed rationale.
- **GO/NO-GO:** authoritative decision grounded in gate outcomes, risks, and obligations.

If an important gate is **INCONCLUSIVE**, do not mark it PASS just because no errors were seen. Gather more evidence, narrow scope, delay, or use a valid exception mechanism where genuinely permitted; **approval never converts an unverified check into a pass**.

### 16.2. Never "fix" data by lowering thresholds

If baseline latency is 100 ms yet rollout is projected to push it to 400 ms, assess SLO and business impact. Do not lower acceptance thresholds after a test FAILS without formal review, decision, and version history.

## 17. Authenticity, integrity, and protection of pre-change evidence

Pre-change evidence frequently contains sensitive information: IAM configs, topologies, internal addresses, security logs, data inventories, and scan results. It must be both trustworthy and protected.

### 17.1. Minimum metadata

| Field | Purpose |
|---|---|
| **evidence_id / control_id / change_id** | Links source to claim and exact change revision. |
| **source system and source locator** | Proves origin of artifact, tenant, account, and resource ID. |
| **event_time and collected_at_utc** | Separates event occurrence from export time. |
| **collector identity and tool version** | Identifies who/what collected it and whether read rights covered scope. |
| **Query, filters, pagination, completeness** | Verifies data was not truncated or missing accounts. |
| **Raw/derived and lineage** | Distinguishes source vs. redacted/normalized copies and transformations. |
| **Artifact digest, object version** | Detects post-freeze tampering; supports integrity. |
| **classification and access policy** | Restricts viewers/editors, prevents secret exposure. |
| **retention/hold policy** | Preserves for audits, incidents, and applicable regulations. |
| **reviewer/verdict/limitations** | Assesses quality and what remains unproven. |

### 17.2. Hashes do not prove source accuracy

A CSV missing an account before hashing still yields a valid digest for that incomplete file. Hashes detect content alterations from a **trusted digest point**, without confirming the API exported everything or that the source clock was accurate. Combine with inventory reconciliation, collector permissions, result counts, source authentication, and audit trails.

### 17.3. Evidence repositories

Apply **least privilege**, encryption, versioning/immutable retention where appropriate, access auditing, and separation of duties. Artifacts risking exposure of keys, personal data, or exploit details belong in restricted vaults; reports should reference internal IDs/URIs and redacted data whenever possible. Retain per policy, law/contracts, and purpose; do not hold secrets indefinitely just because an audit might arise.

### 17.4. Separating evidence from the system being changed

If IAM change logs/audits reside inside the exact account whose permissions are being edited, visibility can be lost. For critical changes, consider snapshotting configs/logs into an **independently permissioned vault** or separate location so a single incident cannot wipe both prior state and evidence.

## 18. Emergency changes: How much pre-change evidence is enough before acting?

While under active attack, waiting to assemble a standard dossier can worsen damage. **Emergency changes** require a pre-approved mechanism balancing containment speed against verifiability.

### 18.1. Steps to take when feasible and safe

1. Record incident ID, commander/authorized decision maker, and rationale for immediate change.
2. Identify assets, privileges, minimal scope, and risk of delay.
3. Capture critical configs/snapshots or evidence **if collection does not dangerously delay containment**.
4. Preserve logs and timestamps prior to revocation/deletion/isolation as safety permits.
5. Record decision, executed commands, executor, T0, and expected outcome.
6. Use an approved emergency runbook with stop/rollback and out-of-band monitoring if needed.
7. Verify containment effectiveness, not just command acceptance.
8. Post-review: honestly document missing pre-change evidence without fabricating uncreated snapshots, assess risk, and open corrective actions.

### 18.2. Warning against "perfect evidence collection"

If an access key is actively abused by an attacker, spending hours capturing every dashboard before revoking it escalates damage. Emergency procedures must define the **minimum viable set**, who decides the tradeoff, and what is mandatory post-review. Never keep an intrusion channel open for "pre-change evidence."

### 18.3. Never create fake retroactive approvals

When steps bypass standard sequence, record actual timestamps and reasons alongside post-review approvals/decisions per policy. Never backdate decisions or pretend every gate was checked pre-change. An honest record with **transparent evidence gaps** delivers greater assurance than a fabricated one.

## 19. YAML Pre-change evidence package template

This is an **illustrative learning template**, not a standard schema from any GRC, CI/CD, or framework. All names, IDs, dates, values, and results are hypothetical.

~~~yaml
pre_change_evidence:
  package_id: "CHANGE-EVIDENCE-EXAMPLE-004"
  version: "1.0"
  service: "payment-api"
  change_id: "CR-PAY-1042"
  change_revision: "rev-3"
  change_type: "normal-high-risk"
  environment: "production"
  collected_at_utc: "2026-11-28T06:30:00Z"
  expected_execution_window_utc:
    start: "2026-11-28T08:00:00Z"
    end: "2026-11-28T09:00:00Z"
  owner: "Payment Platform Owner"

scope:
  cloud_accounts: ["prod-account-a", "prod-account-b"]
  regions: ["region-a", "region-b"]
  workloads: ["payment-api", "payment-worker"]
  affected_identities: ["svc-payment-api", "svc-payment-worker"]
  population_source: "asset-inventory-snapshot-20261128"
  population_reconciled: true
  dependencies:
    - "payment-queue"
    - "transaction-database"
    - "central-audit-logging"
  excluded_scope:
    - "development environment"

intent:
  objective: "Replace wildcard write permissions with least-privilege policy"
  security_control_id: "IAM-LEAST-PRIV-EXAMPLE"
  risk_reference: "RISK-IAM-042"
  original_finding: "FINDING-IAM-042"
  target_artifact:
    source_revision: "commit-example-abc123"
    iac_plan_id: "iac-plan-example-031"
    artifact_digest_reference: "restricted/change-004/digests/target"
  accepted_business_invariants:
    - "Payment authorization and queue publishing remain operational"
    - "Unauthorized administrative actions are denied"
    - "Audit events continue reaching central logging"

current_state:
  baseline_time_utc: "2026-11-28T06:20:00Z"
  sources:
    - id: "E-CFG-01"
      kind: "effective-iam-policy-export"
      source: "cloud-iam-api"
      artifact: "restricted/change-004/baseline-iam"
      digest_reference: "restricted/change-004/digests/baseline-iam"
    - id: "E-INV-02"
      kind: "inventory-and-role-mapping"
      source: "asset-management-and-runtime"
      artifact: "restricted/change-004/asset-inventory"
    - id: "E-OPS-03"
      kind: "functional-health-baseline"
      source: "payment-service-metrics"
      artifact: "restricted/change-004/health-baseline"
    - id: "E-LOG-04"
      kind: "audit-ingestion-synthetic-check"
      source: "source-audit-and-siem"
      artifact: "restricted/change-004/audit-test"
  open_findings:
    - "FINDING-IAM-042"

pre_change_tests:
  - id: "T-ALLOW-01"
    purpose: "Allow legitimate queue writes"
    scope: "payment-api staging integration"
    result: "PASS"
    evidence: "restricted/change-004/allow-test"
  - id: "T-DENY-02"
    purpose: "Deny unrelated privileged actions"
    scope: "staging policy simulation"
    result: "PASS"
    evidence: "restricted/change-004/deny-test"
  - id: "T-DRIFT-03"
    purpose: "Detect runtime drift after evidence freeze"
    scope: "all production target identities"
    result: "PENDING"
    evidence: null
  - id: "T-RECOVERY-04"
    purpose: "Verify rollback credentials and prior policy availability"
    scope: "production recovery prerequisites"
    result: "INCONCLUSIVE"
    evidence: "restricted/change-004/rollback-review"

rollback_readiness:
  known_good_policy_version: "iam-policy-before-1042"
  backup_reference: "restricted/change-004/known-good-policy"
  rollback_approved: false
  restoration_test: "INCONCLUSIVE"
  rollback_authority: "Change Commander"
  stop_conditions:
    - "payment queue publishing fails above approved threshold"
    - "central security logs stop arriving"
    - "unexpected privilege escalation path is detected"

authorization:
  risk_assessment_reference: "RISK-IAM-042"
  security_review: "PASS_FOR_CURRENT_DESIGN"
  service_owner_approval: "PENDING_RECOVERY_EVIDENCE"
  change_authority: "PENDING"
  revision_binding_verified: true
  external_requirement_review: "NOT_APPLICABLE_WITH_DOCUMENTED_REASON"

assurance:
  scope_baseline: "PASS"
  pre_change_test_coverage: "INCONCLUSIVE"
  recovery_readiness: "INCONCLUSIVE"
  change_authorization: "INCONCLUSIVE"
  decision: "NO_GO"
  rationale: >
    Runtime drift check, rollback capability and required approvals
    have not been verified at the planned decision gate.
  next_actions:
    - "Complete runtime drift validation"
    - "Verify rollback permissions and restore method"
    - "Obtain approval for the exact reviewed revision"

governance:
  evidence_classification: "CONFIDENTIAL"
  evidence_store: "restricted-security-assurance"
  retain_previous_versions: true
  post_change_verification_plan: "restricted/change-004/post-change-tests"
  reviewed_by: "Independent Security Assurance Reviewer"
~~~

### 19.1. Why is the decision NO-GO?

Several staging tests passed, yet **runtime drift**, **rollback readiness**, and **approval** remain unproven. With gates defined as mandatory, GO cannot be declared just because CI jobs are green or the new IAM policy looks sensible. The template intentionally demonstrates a NO-GO decision to show an evidence package adds value even when a change **is not yet allowed to deploy**.

### 19.2. Maintaining internal consistency of the package

All artifacts and tests must bind to the reviewed **change revision/target artifact**. If a test ran on a different revision, mark it non-representative or require retesting. Never enter a `PASS` in YAML lacking an evidence source and scope; values in the example are simulated, not real evidence.

### 19.3. Which parts are pre-change vs. post-change?

Fields `post_change_verification_plan` and `stop_conditions` belong to **pre-change planning**. Future execution outcomes must be written into **post-change evidence** or change execution logs, never pre-filled as PASS during preparation.

## 20. Practical scenario: Firewall and IAM change before release

An order service is modifying network policies and service-account IAM to route processing through a new queue. The PR is approved and the IaC plan shows edits to two security groups only. The team lead wants to deploy tonight due to a release deadline.

When the security reviewer inspects:

- Architecture docs describe only region A, whereas standby workloads in region B share the same service identity.
- The repo plan misses a firewall rule manually updated in production the day before.
- Negative tests blocking out-of-scope subnets passed on staging, yet staging omits the vendor support path.
- Payment business tests succeeded; nightly invoice export batch jobs were not tested.
- The new queue service sends logs to a different destination; no synthetic event proves logs reach SIEM.
- The IAM snapshot was taken a week ago and omits a newly created service account.
- The rollback plan requires restoring the old IAM policy, yet today's on-call lacks permissions to do so.
- CAB approved plan revision 1; the repo is now at revision 3 with no re-approval confirmation.

### 20.1. Questions

1. Is there sufficient basis for GO on this change?
2. Which evidence layers are missing or no longer representative?
3. Where are supplemental tests and baselines needed?
4. If deployed and then forced to roll back, what security risks emerge?
5. If the service owner wants to accept risk to meet the release deadline, who has authority and which limits remain mandatory?

### 20.2. Resolution guide

**Step 1 — Verify scope.** Include both regions A/B, standby workers, queue, invoice export, vendor support path, and service accounts. Update dependency maps and inventories from runtime sources, not IaC state alone.

**Step 2 — Refresh effective baseline.** The IaC diff misses manual firewall edits; export actual configuration prior to deployment, reconcile drift, and check differences against the target plan. The week-old IAM snapshot omits new identities—refresh it and evaluate effective rights.

**Step 3 — Expand security/business tests.** Test allow and deny paths for both the new policy and authorized vendor support paths; verify invoice export, queue auth, consumer permissions, audit events end-to-end to SIEM, and rollback conditions. Staging tests must explicitly note differences from production.

**Step 4 — Verify recovery permissions.** On-call lacks revert permissions, so rollback readiness fails. Identify authorized on-call staff, JIT processes if any, safe rollback points, and pre-change tests. Rolling back the old version may also reopen wildcard permissions; plan mitigations if triggered.

**Step 5 — Verify approvals.** CAB approval on revision 1 does not auto-cover revision 3. Compare scope/diff, require re-review per risk/change policy, and retain approver, timestamp, and condition evidence.

**Step 6 — Gate decision.** With missing scope, drift, log verification, rollback rights, and revision approval, a **NO-GO on mandatory gates** is well-founded. Even if valid risk/exception mechanisms cover certain gaps, keep test outcomes separate from decisions; statutory/contractual or safety gates that cannot be self-waived must be handled separately.

**Step 7 — Lock versions and deploy with observation.** Once all preconditions pass, tie source revision, artifact/plan digest, baseline timestamp, approvals, and post-change scripts to the same change ID; run a final pre-execution drift check per risk level. Post-change, verify security/functional invariants and audit paths on live scope, alerting and rolling back per approved thresholds.

### 20.3. Illustrative decision table

| Gate | Available evidence | Conclusion |
|---|---|---|
| **Scope completeness** | Missing region B and vendor path. | **FAIL/INCONCLUSIVE per coverage criteria**. |
| **Current-state baseline** | Manual firewall drift and stale IAM inventory. | **INCONCLUSIVE** for latest state. |
| **Pre-change tests** | Staging PASS yet missing batch/export and logging. | **INCONCLUSIVE** for full scope. |
| **Observability** | New log source to SIEM untested. | **INCONCLUSIVE**. |
| **Rollback readiness** | On-call lacks revert permissions. | **FAIL** if policy requires ready rollback rights. |
| **Approval revision** | CAB approved revision 1, target is revision 3. | **FAIL** unless covered by an equivalent change-approval rule. |
| **GO decision** | Multiple critical gates unmet. | **NO-GO** for the planned deployment. |

Never frame "the security reviewer blocked the release" as an assurance failure. **Catching missing evidence before an incident is a valuable result**.

## 21. Common mistakes when gathering Pre-change evidence

| Mistake | Consequence | Fix |
|---|---|---|
| Keeping only the change ticket without a baseline. | Cannot compare before/after states. | Collect sourced effective config, asset, metric, and event snapshots. |
| Treating IaC files as production state. | Misses manual drift and out-of-IaC resources. | Reconcile declared vs. observed state. |
| Taking baseline too early without refreshing. | New assets/permissions go unreviewed. | Enforce risk-based freshness/TOCTOU gates. |
| Counting passing tests instead of coverage. | Tests skip critical paths while dashboard reads PASS. | Map tests to requirements, assets, and negative paths. |
| Testing only happy path, skipping denied rights. | Can inadvertently broaden access. | Negative security tests and bypass checks. |
| Omitting standby regions and batch jobs from scope. | Regressions surface only on failover or end-of-day. | Full multi-environment/time-horizon dependency graphs and inventories. |
| Having backups without testing restore. | No basis to assert recoverability. | Restore rehearsals, key access, data validation. |
| Assuming rollback always reverses migrations. | Risk of data loss or reopening flaws. | Rollback feasibility, backward compatibility, forward-fix. |
| Not binding approvals to artifact revisions. | Deploying something other than what was approved. | Commit/digest/plan IDs, pre-execution integrity checks. |
| Skipping logging/alert checks because API stays green. | Security regressions go undetected. | Synthetic events and telemetry readiness. |
| Using staging PASS for production without noting deltas. | Coverage/load/IdP differ. | Document environment deltas, add targeted tests. |
| Weighing only risk of not changing, ignoring risk of changing. | Fix causes data loss, downtime, or new privileges. | Dual-risk assessment and stop conditions. |
| Recording PASS when evidence is missing. | False assurance and flawed approvals. | Appropriate INCONCLUSIVE/NO-GO; supplement sources. |
| Copying secrets into evidence packages. | Credential and sensitive data leakage. | Use metadata, redaction, vaults, RBAC. |
| Hashing and declaring data collection complete. | Incomplete files still have valid hashes. | Population reconciliation, query metadata, source trust. |
| Moving due dates/conditions after FAIL to force GO. | Compromises audit history integrity. | Versioned gates, risk sign-offs, and decision trails. |
| Using emergency procedures to shortcut normal releases. | Loses accountability and creates permanent bypasses. | Clear emergency triggers, post-review, and permission revocation. |
| Not saving pre-change state when post-change fails. | Cannot distinguish regressions from legacy faults. | Independent evidence vault, retention, and lineage. |

## 22. Pre-change evidence package acceptance checklist

Before a reviewer signs off on a release gate, check:

1. **Change identity:** Are Change ID, revision, artifact digest, plan, and target environment clearly bound?
2. **Security objective:** Which requirements/controls and risk objectives does the change link to?
3. **Scope:** Have assets, accounts, regions, identities, data, workloads, and dependencies been actually reconciled?
4. **Effective baseline:** Do runtime configs/behaviors exist, not just desired state in repos?
5. **Freshness:** Do baselines, inventories, and tests remain representative at deploy time? Is there a drift/TOCTOU check?
6. **Existing issues:** Have open findings, exceptions, incidents, and risk acceptances been reviewed?
7. **Threat modeling:** Were modified attack paths or trust boundaries analyzed?
8. **Architecture:** Were data flows, privileges, logs, backups, KMS, IdP, DNS, and vendor dependencies reviewed?
9. **Tests:** Are positive/negative security, functional, integration, and failure-case tests proportionate?
10. **Test provenance:** Are test runs, source revisions, tool versions, environment deltas, and limitations saved?
11. **Supply chain:** Do builds/artifacts/plans match tested revisions with integrity controls?
12. **Data safety:** Are schema/data baselines, backups, and reconciliation methods ready for data changes?
13. **Recovery:** Are rollback/forward-fix viability, on-call permissions, and stop triggers verified?
14. **Observability:** Are logging, metrics, synthetic events, on-call, and triage ready post-change?
15. **Approvals:** Right people, risk tier, external obligations, expiry, and exact change revision?
16. **Gate outcomes:** Are PASS/FAIL/INCONCLUSIVE/N/A per criterion evaluated without hiding gaps?
17. **Decision:** Is GO/NO-GO issued by proper authority based on clear evidence and conditions?
18. **Protection:** Does evidence include sources, timestamps, scopes, access controls, versioning/integrity, and retention?
19. **Emergency path:** If urgent, are incident ID, authority, minimal scope, feasible evidence, and retrospective review present?
20. **Post-change verification plan:** Are test cases, success thresholds, baseline comparators, and acceptance timing defined?
21. **Continuous assurance:** Are regressions, findings, rollbacks, drift, and results tracked to improve future changes?

### Self-assessment question

A production database encryption key rotation has an approved change ticket, the new key is created in KMS, and staging data-read tests with the new key pass. There is no restore test from production backups, the list of consumers using the old key is incomplete, and ops plans to delete the old key right after deployment.

**Can pre-change readiness be concluded as PASS?**

**Hint:** **Insufficient evidence for GO**. It is unknown whether backups/consumers can decrypt data using the old key post-rotation; deleting the key could cause loss of data access and recoverability. Inventory data/consumer/key dependencies, define old-key retention per policy, run appropriate backup/restore rehearsals, verify KMS permissions, prepare rollback/forward-fix scenarios, observability, and acceptance criteria for integrity/availability. Separate staging PASS from production readiness, which remains **INCONCLUSIVE/NO-GO** on critical gates.

**Pre-change evidence proves its worth by clarifying actual pre-change state, evidencing scope and readiness conditions, binding tests and approvals to exact revisions, safeguarding recoverability, and supplying a trustworthy baseline for post-deployment verification. An organization cannot guarantee every change succeeds, yet it can guarantee GO or NO-GO decisions rest on transparent, verifiable, and accountable grounds.**
