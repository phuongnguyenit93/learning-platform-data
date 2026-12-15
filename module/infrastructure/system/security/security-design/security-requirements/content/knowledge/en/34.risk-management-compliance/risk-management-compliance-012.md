# Compliance requirement

## 1. Compliance requirements in security design

A **compliance requirement** is a requirement traceable to a compliance obligation applicable to an organization, product, or specific processing scope. Obligation sources can be legal regulations, contract clauses, a standard set the organization committed to satisfy, or an authoritative internal policy.

In security requirements design, work does not stop at "the system must comply." The development team must determine:

- Which obligations apply and who confirmed their interpretation.
- Which assets, data, actors, environments, and processing flows sit in scope.
- What behavior the system and operational procedures must demonstrate.
- When behavior counts as passing or failing.
- What evidence proves the requirement was implemented and is maintained.

A good compliance requirement connects obligations to risks, architectural decisions, test criteria, and operational responsibilities. Putting a standard's name into a document does not create that connection.

This lesson focuses on technical specification methodology. Clauses, obligation source IDs, system names, and numeric thresholds in examples are **learning assumptions**, not legal interpretations or mandatory thresholds of any real standard.

### Distinguishing closely related concepts

| Concept | Question to answer | Example |
| --- | --- | --- |
| Compliance obligation | Why must it be met? | Contract requires controlling who may export data |
| Control objective | What protective outcome is required? | Only authorized users may export data for the right customer |
| Security requirement | What must the system do, where, and under what conditions? | Export API must verify permissions and customer scope server-side per request |
| Control | How is the requirement realized? | Authorization policy checker, decision logs, and approval workflow |
| Acceptance criteria | What do we observe to conclude passing? | A user authorized for customer A is denied when exporting B's data |
| Evidence | On what basis do we verify the conclusion? | Release-bound test results, deployed config, and event records |

One obligation can produce many requirements. One requirement can also serve multiple obligations and risks. Do not force this relationship into a one-to-one checkbox table.

## 2. Compliance and risk management complement each other

Risk-derived requirements often start from a scenario: an attacker steals a support staff login session and exports customer data. Compliance-derived requirements often start from an obligation: only approved users may export data and access evidence must be retained.

Both approaches can lead to the same control, yet decision grounds differ:

| Situation | Handling in specification |
| --- | --- |
| Applicable obligation confirmed | Record source, scope, and mandatory fulfillment criteria |
| Threat model shows risk higher than minimum controls | Add security requirements and record risk rationale |
| Unclear whether an obligation applies | Mark pending confirmation, assign owner and deadline |
| System fails an applicable obligation | Record gap, impact, and remediation plan; never auto-flip to met |
| Team wants to accept residual risk | Record decision per authority, while checking compliance obligation separately |

Internal risk-acceptance approval does not alter a contract clause or erase an external obligation. If planning an alternative measure, verify whether the obligation source permits that substitution and who holds authority to approve it.

Conversely, satisfying all listed obligations does not prove every threat is addressed. Threat models can uncover risks unmentioned in source texts.

## 3. Determining applicability before writing requirements

Compliance scope cannot be determined solely from technology names or server locations. Describe the system clearly enough for obligation-accountable roles to make grounded decisions.

### Required inputs

1. **Actors and duties:** service provider, customer, sub-processors, operators, and approvers.
2. **Data:** data types, processing purposes, sensitivity, and derived data from logging, backups, or reports.
3. **Data flows:** collection, transit, storage, access, export, sharing, backup, recovery, and deletion.
4. **Deployment scope:** production, test environments holding real data, support tools, and admin systems.
5. **Dependencies:** identity, storage, monitoring providers, and data-processing services.
6. **Timing:** effective dates of obligations, contract terms, retention periods, and mandatory processing deadlines.

Build an obligation registry with clear states:

| Field | Meaning |
| --- | --- |
| Obligation ID | Stable identifier linking requirements and evidence |
| Source and location | Which document, version, clause, or section |
| Applicability status | Applicable, justified not-applicable, or pending confirmation |
| Scope | Related services, data, actors, environments, and dependencies |
| Confirming role | Role responsible for confirming interpretation and applicability |
| Confirmation and review dates | Decision milestone and conditions requiring re-review |
| Open questions | Unresolved questions, owners, and due dates |

"Not applicable" needs rationale and a confirmer. "Pending confirmation" is open work, never a silent way to exclude an obligation from release scope.

If a contract says only "delete promptly," engineers must not pick a day count and treat it as an approved interpretation. You may propose a threshold for discussion, yet keep it proposed until confirmed.

## 4. Transformation chain from obligation to verification

A useful traceability chain includes:

```mermaid
flowchart TD
    A[Obligation source and version] --> B[Applicability and scope decision]
    B --> C[Control objective]
    C --> D[Identified security requirement]
    R[Risks and threat scenarios] --> D
    D --> E[Design and enforcement points]
    D --> F[Acceptance criteria]
    E --> G[Implementation and operations]
    F --> H[Testing and assessment]
    G --> H
    H --> I[Version- and environment-bound evidence]
    I --> J[Review changes and gaps]
    J --> B
```

Execute step by step:

1. Record obligation source and keep lookupable content or references.
2. Confirm interpretation and applicability scope.
3. Break broad obligations into protective outcomes to achieve.
4. Write unambiguous requirements with actors and verification conditions.
5. Identify architectural components accountable for enforcement.
6. Design checks for both allowed and prohibited cases.
7. Gather evidence suited to the requirement type.
8. Maintain links when obligation sources, architecture, or data scope change.

Do not jump straight from contract wording to a specific security product. For instance, buying an identity management system does not prove departing staff permissions revoke across all APIs and background jobs within required bounds.

## 5. Structure of a verifiable compliance requirement

A useful sentence template is:

> When **condition or event** occurs, **responsible component** must perform **observable behavior** on **in-scope target**, per **defined threshold or rule**; outcome verified by **concrete method and evidence**.

Requirement records should hold:

| Component | Specify concretely |
| --- | --- |
| ID and version | Requirement ID, content version, approval status |
| Source | Obligation ID, source location, source version, applicability decision |
| Related risks | Abuse scenarios or harm to reduce |
| Scope | Actors, data, services, APIs, admin UIs, environments |
| Required behavior | What the system or process must execute |
| Enforcement points | Where decisions are made and where decisions apply |
| Thresholds | Value, unit, measurement start, completion conditions |
| Failure cases | Behavior when dependencies fail, time out, or lack data |
| Acceptance criteria | Pass, fail conditions, and test data |
| Evidence | Artifact types, storage, access rights, validity window |
| Responsibilities | Implementer, verifier, operator, approver |
| Exceptions | Permitted basis, scope, authority, expiration date if any |

### Example fixing a vague requirement

**Too vague:**

> The system must revoke permissions quickly per compliance requirements.

**Verifiable:**

> From the instant the identity management service successfully receives a request to revoke a user's data-export permission in a customer tenant, within 15 minutes maximum, all in-scope enforcement points must deny subsequent exports using that revoked permission. Scope covers synchronous APIs, active sessions, and permission checks when background export jobs begin. Testing must measure from revocation request intake to authorization decision checks at enforcement points.

The 15-minute threshold here is hypothetical. In a real project, confirm whether it comes from an obligation or an internal design decision.

The requirement also needs a separate decision for a job already running before revocation: finish, cancel, or allow partial continuation. Leaving this blank creates two conflicting interpretations between developers and testers.

## 6. Running example: payroll management service

Suppose a multi-tenant SaaS payroll service serves multiple customers. Components include an admin portal, API, report-export worker, database, file store, identity system, log store, and backup system.

Hypothetical contract **C-DEMO-01, version 1** had interpretations confirmed by accountable parties as follows:

| Obligation ID | Confirmed hypothetical content |
| --- | --- |
| OBL-01, Sec. 4.1 | Human users accessing privileged functions must use multi-factor authentication |
| OBL-02, Sec. 4.2 | Payroll export permissions must be approved by someone other than the requester, scoped by customer, and revoked within 15 minutes max after valid revocation intake |
| OBL-03, Sec. 4.3 | Payroll data must be encrypted in transit and at rest, including backups, with keys managed per approved plan |
| OBL-04, Sec. 5.1 | Permission changes, data exports, and attempts thereof must be logged; logs retained at least 180 days from event time |
| OBL-05, Sec. 6.1 | Payroll data must be deleted within 30 days max after valid service termination intake, including in-scope copies; retention exceptions require rationale and approval per agreed process |
| OBL-06, Sec. 7.1 | Critical services must meet max RTO 4 hours and max RPO 15 minutes in agreed recovery scenario |

Minimum log retention scope is defined separately from payroll data: logs contain no payroll contents. The confirmed retention policy for this example requires deleting logs at 180 days unless a valid retention hold applies. Never automatically invoke log retention to keep all customer data intact.

These values apply to this example only. Adopting them for another system requires returning to source and applicability determination.

### 6.1. Privileged authentication: SEC-COMP-IAM-01

**Source:** OBL-01.

**Requirement:** Interactive human entry points to privileged functions must verify the authentication context meets approved multi-factor conditions. APIs must enforce this server-side; do not rely on UI button hiding or login redirects.

Scope includes the admin portal and APIs for corresponding admin operations. Emergency access paths must be inventoried and governed by separate approved requirements; a shared bypass account cannot quietly sit out of scope.

Machine identities and workers are not shoehorned into human MFA flows. They need separate authentication and authorization requirements while never offering human users an alternate route bypassing privileged controls.

**Acceptance criteria:**

- Valid auth context meeting multi-factor conditions and right permissions succeeds.
- Single-factor sessions deny despite the user holding an admin role.
- Direct API calls or alternate admin routes do not bypass conditions.
- Expired or unverifiable auth evidence does not count as met.

Evidence includes access-path matrix, policy config, and test results across corresponding routes.

### 6.2. Authorization and revocation: SEC-COMP-IAM-02

**Source:** OBL-02. **Related risks:** self-granted staff permissions, cross-customer access, and stale permissions operating post-revocation.

**Requirement:** Activate payroll export rights only after approval by someone other than the requester holding approval authority in the right customer. Every export request must check permissions server-side, including customer and dataset permissions.

Revocation measurement starts when the admin service successfully receives a valid request and returns a confirmation ID. The 15-minute bound applies to all listed enforcement points, including permission caches, active sessions, and workers pulling queued jobs.

To clarify running-job cases, the example adds an **internal design decision**: workers must re-check permissions before publishing result files; download links must also verify current permissions. Once past the revocation deadline, do not serve results to users who lost rights. This is a project-chosen implementation approach, not extra text added to OBL-02.

**Verification:** test self-approval, another customer's approver, reusing old sessions, and executing jobs queued before revocation. Bind results to revocation command time, confirmation ID, and authorization decisions at each enforcement point.

### 6.3. Data protection: SEC-COMP-DATA-01

**Source:** OBL-03.

**Requirement:** Payroll data transit flows and storage locations in scope must use encryption and key-management mechanisms per approved configuration, covering APIs, internal data-bearing links, databases, exports, temp storage, and backups.

Approval records must lock baseline version, permitted config list, key scope, key-usage permissions, and error handling. "Encrypt per latest standard" fails as test criteria because it names no stable config set.

In an actual project, without a concrete baseline, this remains an **incomplete prerequisite before requirement approval**, never marked verified merely for mentioning a baseline.

**Acceptance criteria:**

- Cataloged transit routes reject unprotected access or configs outside the approved baseline.
- Exports and backups are produced under confirmed encryption configs.
- Identities lacking key-usage permissions cannot read data via protected service flows.
- When key management is unavailable, processing halts or errors per design; never fall back to writing plaintext to finish transactions.

Evidence must combine config checks, behavioral tests, and key-usage permission reviews. Directly reading one file alone does not prove all copies are protected.

### 6.4. Logging and accountability: SEC-COMP-AUD-01

**Source:** OBL-04.

**Requirement:** Permission changes, data exports, and attempts thereof must emit events with at least event ID, timestamp, actor ID, customer ID, action type, target ID, and outcome. Correlation IDs link requests, background jobs, and execution results.

Payroll content, passwords, access tokens, and secret keys must never enter logs. Free-form fields must be controlled so they do not become unintended sensitive-data leaks.

Logs must be retained for 180 days from event time and protected from unauthorized edits or deletion. Application operations roles do not automatically get log-store deletion rights. Access or administration of the log store also needs controls and evidence.

The project adds two **internal operational thresholds** for the example:

- Events must reach the central store within 60 seconds max under defined operating conditions.
- A standard investigation query must return results within 10 minutes max across the full retained log span.

The 60-second and 10-minute bounds serve operations; their source is an internal decision, not OBL-04.

For data exports, the example design requires durably writing the event before releasing results. Until assured, do not supply export outputs. Durable queues, retries, deduplication IDs, and backlog alerts must be specified so events are not lost when the central store pauses.

**Verification:** inject log-store failures, restart workers, replay jobs, attempt log deletion with ops roles, and scan sensitive fields using synthetic canary test data.

### 6.5. Deleting data and copies: SEC-COMP-DEL-01

**Source:** OBL-05.

**Requirement:** Within 30 days max from valid service-termination intake, in-scope payroll data must be deleted from active stores and agreed in-scope copies. Requirements must list storage locations, verification methods, and owners for each copy type.

Scope to examine includes databases, file stores, exports, temp areas, read replicas, search indexes, caches, and backups. Marking a row "deleted" while keeping content elsewhere fails this requirement.

If architecture retains backups past committed deadlines with no suitable deletion mechanism, that is a design gap. Never treat encrypted data as already deleted. If choosing cryptographic key destruction, write a separate spec and evidence for key scope, all key copies, and remaining recoverability; naming a measure never replaces proving results.

When a valid retention exception exists per obligation source, decisions must name basis, data, access scope, approver, and end conditions. Only the decided subset gets held under the exception.

Minimum logs in the example have a distinct confirmed purpose and retention schedule. Prove they exclude payroll data slated for deletion; never dump full payloads into logs and cite the 180-day schedule.

**Verification:** create synthetic data with markers, trigger deletion, check every storage spot, and check representative backups per design. For backup sets outliving deletion windows, restores must run in isolated zones re-applying deletion decisions before opening business access. This restore control supplements deletion; it does not replace completing deletion within 30 days.

### 6.6. Security-constrained recovery: SEC-COMP-BCP-01

**Source:** OBL-06.

**Requirement:** Under agreed recovery scenarios, the service must recover within max RTO 4 hours, with data loss not exceeding RPO 15 minutes. Recovery scope must cover dependencies needed for safe operation.

To keep measurements meaningful, the example agrees:

- RTO starts at simulated incident occurrence time.
- RTO ends when verification business transactions succeed and related auth, authz, encryption, and logging controls pass criteria.
- RPO is assessed by recovered data and transaction states relative to incident time, plus consistency checks.
- Booting servers or connecting to the database does not stop the RTO clock.

The project picks quarterly drills as an internal operational requirement. This cadence is a separate assumption, not inferred from RTO/RPO numbers in OBL-06.

**Verification:** restore from backups in an approved scenario, time it, reconcile transactions, and confirm users who lost permissions do not regain them simply because the system restored.

## 7. Traceability matrix to avoid omissions

For the example above, organize a slice of the matrix as follows:

| Obligation | Requirement | Primary enforcement points | Expected evidence | Verification lead |
| --- | --- | --- | --- | --- |
| OBL-01 | SEC-COMP-IAM-01 | Admin portal, API, auth-context checker | Access-route matrix, configs, condition-bypass tests | IAM and security testing teams |
| OBL-02 | SEC-COMP-IAM-02 | Permission service, API, worker, file download portal | Approval history, revocation measurements, cross-customer tests | Application team |
| OBL-03 | SEC-COMP-DATA-01 | Transit hops, data stores, temp areas, backup and key systems | Approved baseline, actual configs, key-failure test results | Platform team |
| OBL-04 | SEC-COMP-AUD-01 | Application, queue, log store | Sample events, outage tests, retention and access configs | Operations team |
| OBL-05 | SEC-COMP-DEL-01 | All stores and deletion, recovery workflows | Copy inventory, deletion reports, exception evidence | Data owner |
| OBL-06 | SEC-COMP-BCP-01 | Application and dependencies in recovery scope | Drill minutes, timestamps, data reconciliation results | Service operations team |

Matrices are traceability indexes. They do not replace spec details, test outputs, or approval decisions.

One gap indicator is an obligation linked to zero requirements. Another is a requirement ID lacking verification criteria or architectural enforcement points.

Check the reverse too: changing the export worker can impact authorization, audit, temp files, and data deletion simultaneously, even if labeled just an export feature tweak.

## 8. Designing verification matched to each requirement

Not every requirement is proven by one automated unit test. Pick methods matching the claim to confirm.

| Claim type | Suitable method | Limitations to record |
| --- | --- | --- |
| API denies insufficient permissions | Integration and security tests at enforcement points | Passing on one route does not prove other routes pass |
| Self-approval blocked | Workflow tests and separation-of-duties rule checks | Check data edits via admin tools too |
| Logs retained full 180 days | Config checks, delete permissions, expiration mechanics, operational history | Accelerated simulation tests logic only, not real operating history |
| All data copies deleted | Data inventory, deletion tests, per-replication-mechanism checks | One query finding zero rows does not prove all copies vanished |
| Service meets RTO and RPO | Timed recovery drills and transaction reconciliation | One drill supports conclusions only for executed scope and scenario |
| Only approved users hold special privileges | Actual permission checks, approval logs, list reconciliation | Clean procedure docs do not prove the procedure ran |

### Acceptance scenario set for revocation requirements

For SEC-COMP-IAM-02, include at least:

1. Revoke permission and retry action with a new request.
2. Keep a session logged in before revocation and retry.
3. Test on every node holding a permission cache.
4. Test a job sitting queued from before revocation.
5. Test downloading an already-generated file using an unexpired link.
6. Test while the authorization decision service fails.
7. Restore from backup and reconcile against current permission decisions.

Agree on clock synchronization and measurement error bounds. If two components' logs drift, subtracting timestamps can falsely evaluate the 15-minute limit.

For dependency failures, define behavior upfront. An unverifiable cached value must never default to indefinite permission. Design must state old-decision validity limits and how revocation deadlines still hold.

## 9. Evidence must prove the exact claim

A useful evidence package usually answers:

- Which requirement and version is being proven?
- Which source code, build, config, environment, and data scope were tested?
- Who executed, when, and by what method?
- What were actual outcomes, errors, or limitations?
- Where are artifacts stored and who may read or edit them?
- Which changes require re-evaluating this evidence?

For example, a `PASS` without a build ID cannot tell whether the deployed build matches the tested build. A screenshot showing a toggle enabled does not prove that config applies across every environment and resource.

Protect evidence as an asset: minimize sensitive data, control access, and govern edits. Never paste live tokens, secret keys, or full payroll data into test reports just as evidence.

Evidence retention needs its own basis. The 180-day log retention in the example does not automatically govern retention of test reports, approvals, or drill minutes.

### Evaluating provider evidence

Vendor docs or reports can support assessing part of a control. Verify:

- Do the service, features, and timeframe in the report match actual usage scope?
- Which duties belong to the provider versus the consuming customer?
- Do the system's config, permissions, and integration fulfill remaining duties?
- Does evidence stay valid after architecture or service-tier changes?

A provider holding a certification does not prove the application configured permissions properly, deleted data on time, or recovered keys.

## 10. Handling conflicts, gaps, and exceptions

Requirements can conflict in scope or execution. For example: retain access trails while deleting payroll data; provide emergency support while controlling privileged access.

Structured resolution steps:

1. Record both requirements and their sources.
2. Compare data scope, actors, purposes, and timelines.
3. Determine whether conflict lies in obligations, interpretation, or current architecture.
4. Escalate options to roles accountable for confirming obligations and design.
5. Update decisions, requirements, test criteria, and traceability matrices.
6. Keep status unmet until a valid resolution exists.

In the log vs. deletion example, the confirmed resolution is logs holding minimal investigable fields under a separate retention schedule. If the app currently logs entire payroll records, fix logging design; never merely rename data to claim conflict solved.

An exception record, when permitted by obligation source and authority, needs at least:

| Field | Purpose |
| --- | --- |
| Unmet requirement and scope | Avoids blanket system-wide exceptions |
| Basis permitting exception consideration | Confirms valid handling grounds |
| Risk and impact | Clarifies harm while unmet |
| Interim measures | Cuts risk with concrete verifiable mechanisms |
| Authorizing approver | Ensures accountable decision |
| End date or invalidation conditions | Prevents unreviewed indefinite exceptions |
| Remediation plan and closure evidence | Defines when the gap closes |

Never use exceptions to flip failed tests into `PASS`. Technical outcomes and authorization to continue within bounded scope are two separate records.

## 11. Maintaining requirements across the development life cycle

Compliance requirements must move alongside product and operational changes.

| Stage | Actions needed | Reviewable outputs |
| --- | --- | --- |
| Scoping | Confirm obligations, data, and duties | Obligation registry and applicability decisions |
| Requirements analysis | Write behaviors, thresholds, measurements, acceptance criteria | Identified requirement records |
| Design | Identify enforcement points and duty splits | Data-flow diagrams, architectural decisions |
| Development | Link changes to requirements | Related source code, configs, tests |
| Pre-release | Verify criteria, evidence, and gaps | Release evidence package |
| Operation | Monitor control effectiveness, errors, config changes | Metrics, alerts, operational history |
| Change or decommissioning | Re-analyze impact, permissions, and data | Updated requirements, deletion or handoff reports |

Review triggers include contract changes, data types, customers, providers, processing regions, data export flows, backup methods, or authentication methods.

For example, adding email report delivery creates a new copy and distribution channel. Before release, review recipient permissions, data protection, logging, retention, and deletion workflows. Test results from old file-download flows do not automatically cover email flows.

Separate these states:

- Requirement confirmed.
- Measure implemented.
- Verification passed for a specific version and scope.
- Control operating per observational evidence.
- Compliance conclusion approved by accountable role.

Do not lump everything under a single "compliant" label without specifying time and basis.

## 12. Common specification mistakes

| Phrasing or practice | Why insufficient | Improvement |
| --- | --- | --- |
| "Fully comply with relevant regulations" | Lacks obligation list, scope, and checks | Build obligation registry linked to concrete requirements |
| "Use compliant security tech" | Specifies neither behavior nor approved baseline | State protection outcome and versioned config |
| Put standard name only in tickets | Unclear which parts apply and who owns them | Record source section, applicability decision, acceptance criteria |
| "Has logging" | Unclear what, when, how long, and failure modes | Specify events, fields, retention, rights, dependency errors |
| "Delete data in 30 days" ignoring backups | Risks missing data-holding stores | List copies, deletion mechanisms, and verification |
| Test authorized users succeeding only | Unproven enforcement of prohibitions | Add privilege escalation, cross-customer, stale-session tests |
| Mark met from provider certifications | Unchecked app scope and consumer duties | Reconcile provided controls against app-owned duties |
| Reuse old evidence after major changes | Evidence may no longer support current claims | Re-assess per changes and gather fresh evidence |
| Use risk acceptance instead of confirming obligations | Two decisions with distinct bases and authority | Track fulfillment status and risk treatment separately |

## 13. Practice: translating an obligation yourself

Examine this hypothetical statement:

> Only authorized staff may access payroll records; all access must be accountable.

Before writing solutions, identify missing questions:

1. Which groups count as "staff," including provider personnel?
2. Who holds authority to authorize; are permissions scoped by customer and duration?
3. Does "access" include single-record reads, search, exports, background jobs, and support?
4. Must both successful accesses and denied attempts be logged?
5. Which fields must logs hold, retained how long, and readable by whom?
6. When permission checkers or log stores fail, how must operations behave?
7. Who confirms these points and which record stores decisions?

Once answers are confirmed, split into requirements for granting, enforcing, and revoking permissions; and requirements for emitting events, protecting logs, and retention. For each requirement, define at least one allowed-behavior check, one prohibited-behavior check where relevant, and artifacts kept as evidence.

Without confirmed retention durations, logging requirements are unready to lock retention criteria. You can finalize clear parts while keeping that open point tracked for resolution.

## 14. Specification completion criteria

A compliance requirement set is ready for implementation and verification when:

- Every applicable obligation has source, version, scope, and confirmer.
- Every requirement has an ID, observable behavior, and source links.
- Every key threshold has units, measurement points, and clear rationale.
- Architecture names enforcement points across APIs, workers, admin tools, and in-scope dependencies.
- Acceptance criteria cover errors, bypass paths, data copies, and post-recovery states where relevant.
- Expected evidence is defined with producer, storage, and refresh triggers.
- Open questions, gaps, and exceptions carry true statuses rather than hiding behind a generic done label.

A good requirement tells builders what to construct, testers how to call pass or fail, operators what to maintain, and compliance owners which obligation source supports the conclusion.
