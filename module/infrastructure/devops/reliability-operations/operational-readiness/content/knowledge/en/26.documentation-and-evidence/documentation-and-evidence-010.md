# Defining Expiration Dates and Refresh Conditions for Evidence

Operational evidence is not valid indefinitely. A restore test report can prove backups were restorable at test time, yet it does not prove the latest backup remains usable after changing encryption keys, storage, data volume, or procedures. An architecture diagram may be accurate at launch, yet become obsolete after adding a region, changing DNS, or transferring ownership. A vendor certification may remain within its calendar dates yet exclude the product, region, or subprocessor the service actually uses.

Therefore, documentation and evidence need an explicit lifecycle: generating source, scope, collection date, validity conditions, owner, next review date, expiration date if applicable, and early invalidation triggers. Refreshing evidence is not simply updating a date on a document or re-running one command. Owners must confirm content still reflects reality, verify related conditions, and store traceable results.

In the DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS module, evidence underpins decisions on whether a service is ready for production operation. Evidence groups cover ownership, SLIs/SLOs, capacity, alerting, runbooks, incident response, security, backup/restore, continuity, and vendor integrations. Operational Readiness Review (ORR) must assess whether evidence is fresh and properly scoped, know when refreshes are mandatory, who is accountable, and how to handle expired or invalidated evidence. A document with a recent edit date is not necessarily verified; older evidence can remain valid if its underlying validity conditions are proven intact.

## 1. Lifecycle of Operational Evidence

Evidence is verifiable information used to support a conclusion or decision. In readiness reviews, evidence may be test reports, dashboard snapshots, audit logs, runbook exercises, approval records, configuration exports, vendor assurance reports, or restore results.

### 1.1. Lifecycle Stages

~~~mermaid
flowchart LR
    A[Create / collect] --> B[Validate source and scope]
    B --> C[Record validity conditions]
    C --> D[Use in readiness decision]
    D --> E[Monitor change and expiry]
    E --> F{Still valid?}
    F -->|Yes| G[Review and retain]
    G --> E
    F -->|No / uncertain| H[Refresh or replace]
    H --> B
    F -->|Superseded| I[Archive with traceability]
~~~

The lifecycle does not end when ORR closes. Evidence requires continuous monitoring because systems, vendors, staffing, and operational assumptions evolve over time.

### 1.2. Evidence Must Bind to a Claim

A claim is a conclusion requiring support, for example:

- Database backups can restore within the committed RTO.
- Critical alerts reach the right on-call responder within target time.
- The service handles projected peak traffic without breaching SLOs.
- Rollback runbooks can be executed by on-call responders.
- Break-glass access works when primary SSO is unavailable.
- Vendors maintain security controls fitting the service's usage scope.

Every evidence record must specify which claim or requirement it supports. An artifact unlinked to a concrete decision makes it hard to tell when review or refresh is needed.

### 1.3. Distinguishing Documents, Records, and Evidence

- **Guidance documents:** describe how to act, such as runbooks or policies.
- **Records:** log an event or decision that occurred, such as change records or approvals.
- **Evidence:** data supporting a claim, which may be documents, records, test outputs, or a combination of sources.

The existence of a runbook does not prove the steps were tested. An approval record does not prove a technical control works. Combine appropriate evidence types for each claim.

## 2. Expiration Dates, Review Dates, and Validity Conditions

Not every piece of evidence carries a fixed expiration date. Distinguish issuer-defined expirations, internal review cycles, and events that invalidate evidence early.

### 2.1. Three Concepts to Keep Separate

| Concept | Meaning | Example |
|---|---|---|
| Expiry date | Date evidence or certificate expires per issuer or policy | Certificate expires on June 30 |
| Review due date | Date owner must re-examine the evidence | Runbook requires review after 6 months |
| Validity condition | Conditions evidence must continue satisfying to support the claim | Same artifact, config, region, and dependencies as at test time |

An expiry date does not replace a review date. A vendor report may not be expired on paper yet fail to cover the region currently used. Conversely, a diagram lacking an expiry date still requires review when topology changes.

### 2.2. Event-Driven Invalidation

Evidence can lose validity immediately upon an event, even when the review date sits in the future. Examples:

- Artifact, configuration, or infrastructure versions change.
- Database schema or data retention changes.
- DNS, identity, network, or certificate paths change.
- Vendors alter APIs, quotas, subprocessors, or regions.
- SLOs, RTOs, RPOs, or business requirements change.
- Incidents disprove earlier assumptions.
- Owners, on-call rotations, approval authorities, or operating procedures change.
- Test environments cease to represent production.

### 2.3. Evidence Without an Expiry Date

When the source states no expiration, never invent an expiry date as if imposed by the issuer. Instead, specify:

- Internal review cadence.
- Validity conditions.
- Refresh triggers.
- Confirming owner.
- Risk severity if evidence goes stale.

For example, an architecture diagram does not automatically expire after 90 days. It must be updated when dependencies, trust boundaries, data flows, or deployment topology change, and reviewed periodically to catch unreflected changes.

## 3. Minimum Metadata for an Evidence Record

Evidence needs enough metadata for others to verify source, scope, and freshness without guessing.

### 3.1. Recommended Fields

| Field | Purpose |
|---|---|
| Evidence ID | Stable identifier |
| Title/type | Name and evidence category |
| Related claim/control | Supported requirement or readiness claim |
| Service/scope | Service, environment, region, tenant, and resources |
| Source/issuer | System or organization generating the evidence |
| Owner | Person accountable for accuracy and reviews |
| Collected/issued date | Creation or issuance date |
| Valid from / valid until | Validity window if applicable |
| Review due date | Next scheduled review date |
| Validity conditions | Underlying versions, configs, topology, or baseline conditions |
| Trigger events | Changes forcing immediate evidence review |
| Method | Collection or testing method |
| Result/status | Outcome and current validity status |
| Limitations | Scope not proven by the evidence |
| Integrity/reference | Hash, URI, version, or record ID |
| Approval | Reviewer/approver and timestamp |
| Supersedes/superseded by | Links between old and new versions |

Not all evidence requires every field. However, owner, source, date, scope, claim, and validity conditions are core details for critical evidence.

### 3.2. Example Evidence Record

~~~yaml
evidence:
  id: EVD-BACKUP-RESTORE-014
  title: "Restore test for checkout database"
  type: recovery-test
  service: checkout
  scope:
    environment: dr-test
    region: region-b
    database_class: managed-postgresql
  supports:
    - "Database restore within 60-minute RTO"
    - "Data loss does not exceed 5-minute RPO"
  source:
    system: recovery-test-runner
    run_id: restore-2026-11-12-01
  owner: database-operations
  collected_at: "2026-11-12T09:00:00Z"
  review_due: "2027-02-12"
  validity_conditions:
    - "Database engine major version unchanged"
    - "Backup encryption key and restore permissions remain valid"
    - "Restore target has equivalent capacity"
  triggers:
    - "Backup policy or storage class changes"
    - "Encryption key rotation"
    - "Database version upgrade"
    - "Backup volume grows beyond test envelope"
  result:
    status: pass
    restore_duration_minutes: 42
    observed_data_loss_minutes: 2
  limitations:
    - "Multi-region dependency full restore not yet tested"
~~~

Values above illustrate structure only. Actual review dates and limits must match service policies, RTO/RPO, and workloads.

### 3.3. Never Store Secrets in Evidence

Evidence may contain sensitive details like tokens, account IDs, internal hostnames, customer data, or security configurations. You must:

- Scrub tokens, passwords, private keys, and session cookies.
- Use references to secret stores instead of copying secrets.
- Restrict personal data and business payloads.
- Enforce need-to-know access controls.
- Label classification and retention.
- Use hashes or immutable storage when integrity proof is needed.

Sanitizing data must not erase details required to evaluate the claim. When masking a field, retain enough metadata for reviewers to understand scope and test method.

## 4. Setting Review Cadences by Evidence Type

A single fixed cadence across all evidence is inappropriate. Certificates have exact expirations; restore tests depend on data and backup churn; runbooks depend on procedural change; vendor assurance depends on reporting cycles and scope.

### 4.1. Evidence Categories

| Evidence Group | Examples | Basis for Determining Review/Expiry |
|---|---|---|
| Certificate/credential | TLS certificates, signing certs, key metadata | Expiration dates, rotation schedules, revocations |
| Vendor assurance | SOC reports, ISO certs, penetration test summaries | Reporting period, scope, certification expiry |
| Technical tests | Load, failover, restore, security tests | System, workload, dependency, and test-envelope changes |
| Operational exercises | Game days, incident tabletops, access tests | Changes to owners, runbooks, tools, roles, and incident processes |
| Configuration evidence | IAM policies, firewall rules, DNS zones, alert configs | Drift, change events, and access/config reviews |
| Architecture/design | Dependency maps, data flows, topology | Changes to components, trust boundaries, regions, or integrations |
| Process/documentation | Runbooks, escalation matrices, continuity plans | Changes to procedures, owners, tools, and drill outcomes |
| Performance baselines | Capacity models, latency profiles, queue behavior | Traffic growth, data growth, tiers/quotas, and workload mixes |
| Approval/risk acceptance | Risk sign-offs, exceptions, waivers | Expiries, scope shifts, triggers, and authority delegations |

### 4.2. Review Cadences Are Internal Policy

Reference frequencies an organization can use to start policy design:

| Criticality | Reference Review | Examples |
|---|---|---|
| Critical, high churn | Monthly or upon every major change | Emergency access, critical alert routes, backup/restore |
| High | Quarterly or upon triggers | Production runbooks, vendor dependencies, capacity models |
| Medium | Semi-annually | Architecture overviews, operational procedures, support contacts |
| Low, low churn | Annually or upon change | Stable reference guides, low-impact instructions |

These are not universal mandates. Organizations must tune cadences to risk appetite, regulatory obligations, service tiers, rate of change, and issuer rules. If policy requires a shorter window, follow policy.

### 4.3. Deriving Cadence from Risk

Review intervals should shorten when:

- Evidence backs a critical control or readiness gate.
- The system changes frequently.
- Consequences of stale evidence are severe.
- Dependencies lie outside internal control.
- Automated drift detection is absent.
- Evidence has revealed discrepancies in the past.
- Remediation lead time is long.

A simple mental model:

~~~text
Review urgency increases with:
  criticality
  x change frequency
  x impact if stale
  x uncertainty
~~~

Never treat this formula as a formal risk-scoring calculation unless the organization approves quantitative methods. It simply frames the factors driving review frequency.

## 5. Defining Refresh Conditions by Evidence Type

Refresh conditions must be more specific than a calendar date. Each evidence type needs triggers tied to what it proves.

### 5.1. Architecture and Dependency Maps

Refresh when:

- Adding/removing services, databases, queues, or external integrations.
- Changing regions, availability zones, network paths, or trust boundaries.
- Changing data flows, data classification, or retention.
- Changing identity providers, DNS, KMS, or secrets paths.
- Changing owners or support boundaries.
- Incidents expose unmapped dependencies or failure modes.

Re-verify nodes, edges, directions, protocols, owners, failure domains, and common points of failure. Do not merely redraw boxes; confirm with component owners.

### 5.2. Runbooks and Operating Procedures

Refresh when:

- Commands/APIs change syntax or semantics.
- Resource names, namespaces, labels, endpoints, or permissions change.
- Recovery sequences or rollback strategies change.
- On-call responders, approvers, or escalation contacts change.
- Incidents or game days reveal unexecutable steps.
- Underlying tools or platform versions reach end of support.

Refresh evidence should include owner review and execution results for key actions. Bumping an "updated" date without checking content does not make a runbook current.

### 5.3. Backup and Restore Evidence

Refresh when:

- Backup policies, schedules, retention, or storage classes change.
- Data volume or growth rate exceeds the test envelope.
- Encryption keys, KMS policies, or restore identities change.
- Database engine, schema, or topology changes.
- Backup locations, regions, or replication paths change.
- Restore tests fail or miss RTO/RPO.
- Incidents reveal missing data or inaccessible backups.

Verify restores with representative volumes and dependencies. A successful backup job proves only that data was written per schedule; restore tests prove recoverability under tested conditions.

### 5.4. Capacity and Performance Evidence

Refresh when:

- Traffic forecasts, peaks, bursts, or tenant mixes change.
- Compute/database tiers, quotas, or autoscaling policies change.
- Payload sizes, data volumes, cardinality, or hot keys shift.
- Dependency or network latencies change.
- SLO/latency targets change.
- Production metrics diverge from models beyond tolerance.

Compare the current workload profile against the old test profile. Do not look only at aggregate RPS; inspect concurrency, read/write ratios, request mixes, queue age, connection pools, and peak duration.

### 5.5. Alerting and Observability Evidence

Refresh when:

- SLIs, SLOs, or alert thresholds change.
- Metric names, labels, sampling, or pipelines change.
- Alert routes, paging providers, or on-call rotations change.
- Dashboards or query backends upgrade versions.
- Incidents go undetected or alerts generate noise.
- Synthetic checks stop representing real user journeys.

Test end-to-end from signal emission to the intended recipient—not merely confirming an alert rule exists.

### 5.6. Identity, Security, and Access Evidence

Refresh when:

- IAM policies, roles, group mappings, or MFA settings change.
- Identity providers/federation or token TTLs change.
- Credentials, certificates, KMS keys, or secrets rotate.
- Security baselines, vulnerabilities, or threat models change.
- Break-glass paths or privileged access workflows change.
- Owners or authorized approvers change.

Verify both allowed permissions and denied permissions. A screenshot showing a successful login does not prove correct authorization or least privilege.

### 5.7. Vendor Assurance and Contracts

Refresh when:

- New assurance reports publish or old report periods end.
- Certification scope changes or new exceptions appear.
- Vendors change products, regions, subprocessors, or data residency.
- SLAs, support tiers, quotas, or API contracts change.
- Vendors suffer major or recurring incidents.
- Contracts renew, terminate, or exit clauses change.

Check issue dates, reporting periods, product scopes, and exceptions. An unexpired certificate might exclude the exact tenant or service in use.

### 5.8. Ownership, Escalation, and Incident Exercises

Refresh when:

- Service owners, technical owners, or support teams change.
- On-call rotations, paging schedules, or contact paths change.
- Incident severity or escalation policies change.
- Teams change locations, timezones, or support models.
- Exercises show responders cannot find owners or lack permissions.

Verify contact paths with controlled tests, rather than reading names off a list.

## 6. Event Triggers and Scheduled Reviews

Scheduled reviews catch stale evidence on a calendar cadence. Event-driven reviews respond immediately when underlying conditions shift. Combine both.

### 6.1. Scheduled Reviews

Scheduled reviews fit when:

- Sources have fixed publication or expiration cycles.
- Evidence changes infrequently yet still needs periodic confirmation.
- Reliable drift-detection event streams do not exist.
- Policy mandates periodic reviews.

Examples: reviewing vendor assurance annually, architecture maps semi-annually, or contact lists quarterly. Cadences must derive from policy and service risk.

### 6.2. Event-Driven Reviews

Event triggers can arrive from:

- Change management or deployment pipelines.
- Infrastructure/config drift detection.
- Incidents, problem records, or postmortems.
- Vendor notices, status pages, or security advisories.
- Certificate/credential expiry monitors.
- SLO breaches or capacity thresholds.
- Access reviews or personnel changes.
- Backup/restore test failures.
- Risk acceptance expirations.

When a trigger fires, full retesting is not always immediately needed. First determine which evidence and claims are impacted, then pick the right refresh depth.

### 6.3. Trigger Matrix

| Trigger | Evidence to Review | Initial Action |
|---|---|---|
| Release/runtime upgrade | Compatibility, performance, security tests | Trace artifact and regression evidence |
| Infrastructure resize | Capacity, latency, backup/restore | Reconcile fingerprint and select load/restore tests |
| IAM/SSO change | Access reviews, break-glass, runbooks | Check AuthN/AuthZ and emergency access |
| DNS/network change | Dependency maps, failover tests | Verify resolution across failure domains |
| Vendor API/quota change | Integration tests, vendor risk, fallbacks | Contract/load test and update risk |
| Backup policy/key change | Backup/restore evidence | Run scoped restore test |
| Alert/on-call change | Paging evidence, escalation matrices | Test end-to-end notifications |
| Incident/postmortem | Runbooks, assumptions, control evidence | Assess findings and revalidation |
| Owner/team change | RACI, contacts, approval records | Confirm ownership and access |
| Evidence review due | Inventory-tracked evidence | Owner confirms validity or refreshes |

### 6.4. Avoiding Trigger Storms

A broad change can emit many events and flag hundreds of evidence items at once. Mitigate by:

- Grouping events by change ID or component.
- Deduplicating notifications.
- Prioritizing by criticality and dependencies.
- Focusing first on evidence backing readiness gates or critical controls.
- Assigning owners and deadlines proportional to risk.
- Tracking evidence awaiting review.

Never automatically mark all evidence invalid on arbitrary events. Events should trigger impact analysis, not replace engineering judgment.

## 7. Classifying Freshness and Validity Statuses

Evidence statuses must state clearly whether an artifact can support current decisions.

### 7.1. Proposed Statuses

| Status | Meaning | Action |
|---|---|---|
| Current | Within scope and validity conditions verified | Usable for claims |
| Due for review | Scheduled review reached; validity not yet reconfirmed | Assign owner review |
| Needs refresh | Changes require updating or partially re-running | Create refresh task and define scope |
| Stale | Too old or lacks basis to support current claims | Do not use as current evidence |
| Invalidated | Trigger broke underlying conditions | Re-evaluate claim and revalidate |
| Expired | Passed issuer or policy expiration | Replace or renew via valid process |
| Superseded | Replaced by a newer version | Retain old version for traceability |
| Inconclusive | Insufficient data to establish validity | Add evidence or log risk |
| Retired | Claim or control no longer applies | Record reason and replacement reference |

### 7.2. Stale vs. Expired

Evidence can turn stale before its expiry date if underlying conditions change. Conversely, evidence without an expiry date can stay current if the owner verifies validity conditions hold and review due dates have not passed.

Do not overload a single status field to represent expiry, review, and validity simultaneously. Where management tooling allows, track separately:

- Validity status.
- Review status.
- Expiry date.
- Next review date.
- Last verified date.

### 7.3. Handling Unknown-Status Evidence

If source, date, scope, or owner cannot be determined, mark `Needs review/Unknown` per convention. Never default to `Current`. For critical claims, locate an alternative source or run fresh verification.

## 8. Evidence Refresh Process

Refreshing must preserve links among old evidence, triggers, change scope, and new results.

### Step 1 — Receive Trigger or Reach Review Due Date

Record evidence ID, trigger source, timestamp, owner, and related claims.

### Step 2 — Inspect Source and Current Version

Verify origin, version, scope, expiry, review due date, and change history. Never overwrite old evidence.

### Step 3 — Evaluate Validity Conditions

Compare current artifacts, configs, environments, dependencies, data, owners, and policies against conditions at evidence creation.

### Step 4 — Determine Impact

Identify readiness claims, controls, runbooks, and risk register items relying on the evidence. Determine which portions remain valid.

### Step 5 — Select Refresh Method

Options include source re-confirmation, document review, targeted checks, full test reruns, exercises, or requesting new vendor reports.

### Step 6 — Define Acceptance Criteria

Specify PASS/FAIL conditions, scope, datasets, environment, reviewer, stop conditions, and required evidence.

### Step 7 — Collect New Evidence

Execute checks and store sanitized outputs, timestamps, actors, versions, sources, and limitations.

### Step 8 — Review and Approve

Appropriate owners and reviewers confirm results. For external assurance or risk acceptance, involve proper authority.

### Step 9 — Update Status and Version Links

Mark the old version `Superseded` or `Invalidated`, link to the new version, and preserve history.

### Step 10 — Update Readiness and Next Schedule

Sync claims, risks, ORR decisions, next review dates, and triggers. Assign owners for open actions.

## 9. Selecting Refresh Depth by Risk

Not every item reaching review needs rebuilding from scratch. Depending on the magnitude of change, choose between source review, condition verification, or fresh testing.

### 9.1. Refresh Levels

| Level | Approach | Examples |
|---|---|---|
| Level 0 — Confirm | Owner confirms source and validity conditions remain true | Contact lists or document references |
| Level 1 — Review | Reviewer checks content, scope, and change history | Architecture maps, vendor reports |
| Level 2 — Targeted check | Run a narrow check for one claim | DNS lookup, RBAC check, alert delivery |
| Level 3 — Re-test | Repeat representative functional or non-functional tests | Load, failover, restore, security tests |
| Level 4 — Exercise/review | Conduct drills or reopen readiness reviews | DR exercises, incident game days, ORR re-reviews |

Refresh depth must suffice to confirm the claim. A document review cannot replace a restore test when proving backups recover data.

### 9.2. Selection Factors

- Criticality of the claim/control.
- Consequences of inaccurate or stale evidence.
- Size and nature of the change.
- Volatility of dependencies.
- Quality and independence of the source.
- Availability of automated verification.
- Time required to remediate if defects surface.
- Time remaining before go-live or review gates.

### 9.3. When Refresh Cannot Complete on Time

If critical evidence cannot be refreshed before review:

- Document the reason and blocking dependencies.
- Assess the risk of continuing on stale evidence.
- Consider narrowing rollout, features, or tenants.
- Increase monitoring or apply verified compensating controls.
- Assign an owner, deadline, and authorized risk acceptor if policy allows.
- Set an exception expiry and reopening triggers.

Never unilaterally extend expiries or push out review dates just to dodge a finding. Extensions must follow governance and authority.

## 10. Checking Integrity and Provenance

Evidence is useful only if trustworthy in origin, protected against unapproved modification, and representative of its stated scope.

### 10.1. Provenance

Record:

- Issuing system or organization.
- Creating person or identity.
- Collection method.
- Timestamps, timezone, and data time window.
- Tool or test harness version.
- Resource and environment scope.
- Links to changes, test runs, or vendor reports.

### 10.2. Integrity

For critical evidence, use:

- Version control and protected branches.
- Immutable object storage or retention locks.
- Artifact hashes/checksums.
- Digital signatures or issuer validation.
- Audit trails in the evidence management system.
- Access controls and change history.

A hash proves content matches the stored digest; it does not prove the original content was accurate. Inspect both source and creation method.

### 10.3. Vendor Evidence

When receiving vendor reports, check:

- Issuer and authenticity.
- Reporting period and issue date.
- Product, region, tenant, or service scope.
- Subprocessors and exceptions.
- Control gaps and remediation statements.
- Certification expiry if any.
- Changes since the reporting period.

Never assume a valid certification or report proves your organization's integration is tested. Separate evidence is needed for your own configuration, data flows, identity, and fallbacks.

## 11. Automating Expiry and Refresh Tracking

Managing evidence at scale requires structured inventory and reminder workflows. Automation helps surface gaps and coordinate work; owners remain accountable for confirming validity and refresh scope.

### 11.1. Useful Capabilities

- Storing metadata and evidence links.
- Calculating review/expiry dates per policy.
- Sending owner reminders ahead of due dates.
- Creating tasks when due or when trigger events fire.
- Flagging evidence `Needs review` when dependencies change.
- Tracking overdue items, unresponsive owners, and missing metadata.
- Alerting on expiring certificates/credentials.
- Linking evidence to claims, controls, and ORRs.
- Auditing status transitions.

### 11.2. Sample Reminder

~~~text
Evidence ID: EVD-ALERT-021
Claim: Critical alert reaches the assigned on-call
Owner: Operations Team
Review due: 2027-02-01
Trigger: On-call provider and escalation route changed
Required action: Run end-to-end notification test
Evidence required: Test timestamp, receiver acknowledgement, route version
Escalation: Service Owner if not completed by due date
~~~

### 11.3. Never Auto-Renew

Automation must never automatically flip Expired evidence back to Current just because an owner ignored reminders or a link still loads. Automation may safely:

- Compute due dates.
- Detect certificate expirations.
- Reconcile version/config drift.
- Generate reminders or tasks.
- Flag `Needs review` on defined triggers.

Confirming content, accepting risk, or extending exceptions requires authorized people and appropriate evidence.

### 11.4. Avoiding Alert Fatigue

Reminders should:

- Batch by owner/service and prioritize by criticality.
- Provide lead time commensurate with refresh effort.
- Escalate when overdue instead of spamming repetitive pings.
- Silence automatically once evidence is validly replaced.
- Avoid paging responders for routine administrative reviews.
- Surface overdue evidence backlogs on a dashboard.

## 12. Example: Refreshing Backup and Restore Evidence

A restore test met a 45-minute RTO on a 2 TB database. Three months later, data grew to 3.5 TB, storage class changed, and KMS keys rotated.

### 12.1. Old Evidence

- Test run with timestamp and database version.
- Restore duration 45 minutes.
- Observed data loss 3 minutes.
- Claim: restore within 60-minute RTO and 5-minute RPO.
- Validity condition: volume under 2.2 TB, same storage class, and same key access path.

### 12.2. Trigger

Volume exceeded the test envelope, and storage class plus encryption keys changed. Old evidence no longer supports the current claim.

### 12.3. Refresh Plan

1. Confirm latest backup and retention.
2. Check backup read permissions and KMS decrypt rights.
3. Provision a restore target with matching capacity.
4. Run restore with representative data.
5. Time backup download, decryption, restore, replay, and validation.
6. Check data consistency and actual RPO.
7. Save test run, resource fingerprint, key reference, and limitations.
8. Update claims, risk register, and next review date.

If restore duration exceeds 60 minutes, do not merely update the report to FAIL. Analyze bottlenecks, decide whether to optimize or adjust RTO/capacity, and make a governance-backed decision.

## 13. Example: Refreshing Alerting Evidence After On-Call Changes

A previous alert test proved pages reached primary on-call. The organization switched paging providers and adopted regional on-call rotations.

### 13.1. Old Conditions

- Old alert rules and routing versions.
- Primary on-call paged within 40 seconds.
- Acknowledgements logged in the legacy system.
- Escalation after 5 minutes.

### 13.2. Trigger

Paging provider, schedules, and escalation policies changed. Old evidence no longer proves the live alerting path.

### 13.3. Refresh

- Inspect alert rules and routing labels.
- Fire canary alerts with service/severity/region labels.
- Verify the active primary on-call receives them.
- Measure delivery and acknowledgement times.
- Test escalation when primary fails to acknowledge.
- Test secondary/backup contacts.
- Confirm audit records and silence policies.
- Update runbooks and evidence versions.

A confirmation that a test notification email left the server does not prove responders received, understood, and acknowledged the page.

## 14. Example: Refreshing Vendor Assurance

A service uses a SaaS provider to process data. The vendor periodically issues certifications and assurance reports.

### 14.1. Pre-Reuse Checks

- Does the report cover the exact legal entity and product in use?
- Does the reporting period cover the assessed timeframe?
- Are relevant regions and subprocessors in scope?
- Are there exceptions, qualifications, or control gaps?
- Has the vendor reported incidents or major changes since publication?
- Have data processing terms and retention changed?

### 14.2. When New Reports Are Delayed

Never assume old reports automatically extend coverage. Mark evidence status `Due for review` or `Expired` per policy, request suitable bridging information from the vendor, and evaluate residual risk. Continuing use requires an authorized decision with scope, guardrails, and expiry.

### 14.3. Bridging Evidence

Depending on requirements, options include:

- Vendor bridge letter/statement.
- Security advisories and remediation evidence.
- Updated subprocessor lists.
- Contractual attestations.
- Integration-specific control tests.
- Data flow/configuration reviews.

Bridging evidence supports only claims within its proven scope; never treat it as equivalent to a full report if content is missing.

## 15. Managing Overdue or Unrefreshable Evidence

Expired evidence must never be deleted or silently left marked Current. Assess impact and make explicit handling decisions.

### 15.1. Scenarios

| Situation | Action |
|---|---|
| Review due, conditions unchanged | Owner confirms and logs review evidence |
| Review due, minor changes | Impact analysis and targeted refresh |
| Evidence expired per issuer | Request updated report or alternative evidence |
| Trigger invalidated evidence | Mark invalidated and revalidate claim |
| No owner found | Escalate to Service Owner; assign new owner |
| Source no longer exists | Find alternative evidence; note limitations |
| Cannot refresh before go-live | Assess risk, narrow scope, or block per policy |
| Claim no longer applies | Retire evidence with rationale and links |

### 15.2. Preserve History

Retain:

- Old evidence and original metadata.
- Reason for expiration/invalidation.
- Discovery date.
- Person who updated status.
- Replacement evidence or alternative action.
- Decision and approver if an exception was granted.

History explains why a readiness decision at one point differed from a later decision.

### 15.3. Extending Exceptions

If policy permits extensions, record:

- Reason refresh could not complete.
- Risk statement and impact of non-current evidence.
- Guardrails or compensating controls.
- Approving authority.
- Scope and extension duration.
- Early termination triggers.
- Owner and deadline to finish refresh.

Never grant repeated extensions without investigating why refreshes keep slipping. Chronic delays signal missing ownership, unstable evidence sources, or unworkable processes.

## 16. Ownership and Review Responsibilities

Evidence needs an accountable person even when generated automatically or issued by vendors.

### 16.1. Roles

| Role | Responsibility |
|---|---|
| Evidence Owner | Confirms source, scope, validity, and refreshes |
| Service Owner | Ensures evidence backs service readiness claims |
| Control Owner | Maintains and verifies control effectiveness |
| Technical Owner | Confirms versions, configurations, and dependencies |
| Reviewer | Inspects completeness, freshness, and fit |
| Approver/Risk Authority | Approves exceptions or residual risk per policy |
| ORR Chair | Reviews evidence and overall readiness decisions |

Automation can produce reports yet cannot bear accountability for whether a report fits a claim. An owner must review results and handle exceptions.

### 16.2. Owner Handover

When an owner leaves or changes roles:

- Transfer ownership in the evidence inventory.
- Transfer open reminders and tasks.
- Verify access permissions to underlying sources.
- Review overdue items and active risk acceptances.
- Update contacts/escalation paths.
- Log both outgoing and incoming owners.

Unowned evidence is a governance gap. Never let shared folders turn into unowned dumping grounds.

## 17. Runbook for Handling Due Evidence

### Step 1 — Receive Notification

Receive reminder, expiry event, change event, or finding. Identify evidence ID and deadline.

### Step 2 — Verify Scope

Check claims, service, environment, region, vendor, and controls supported by the evidence.

### Step 3 — Check Validity Conditions

Compare current state against fingerprints, versions, policies, and assumptions captured at creation.

### Step 4 — Assign Status

Keep Current if justified; transition to Needs review, Stale, Invalidated, or Expired per criteria.

### Step 5 — Assess Impact

Identify affected readiness gates, risks, user impact, and interim actions if immediate refresh is blocked.

### Step 6 — Refresh

Review sources, run tests, conduct drills, or request fresh issuer evidence within scope.

### Step 7 — Review and Approve

Owner and reviewer confirm outcomes; exceptions require proper authority.

### Step 8 — Update Inventory

Link new evidence to the prior version, update status, next review date, and triggers.

### Step 9 — Close Task

Close only with verified evidence and reviewer confirmation—not merely because the owner replied to a reminder.

## 18. Integrating Freshness into Operational Readiness Review

ORR must check not only that dossiers are populated, but that they prove current state. Critical evidence requires owners, validity conditions, and refresh methods.

### 18.1. ORR Questions

- Which readiness claim relies on this evidence?
- When, by whom, and in which environment was it produced?
- Is there an issuer or policy expiry date?
- Which risks determined the next review date?
- Which conditions invalidate the evidence early?
- Are there change, incident, drift, or vendor triggers?
- Does the owner have access to sources to refresh it?
- Was evidence tested or verified in the current scope?
- If overdue, how are readiness decisions and risks handled?
- Are version histories and old/new evidence links preserved?

### 18.2. Evidence to Inspect

| Item | Evidence | Readiness Question |
|---|---|---|
| Evidence inventory | Catalog of IDs, types, claims, owners, scopes | Do we know which evidence supports readiness? |
| Validity metadata | Issued, expiry, review due, and validity conditions | Do we know under what conditions evidence holds? |
| Review policy | Cadences by criticality and risk | Do review frequencies match risk levels? |
| Event triggers | Change/drift/incident/vendor trigger mappings | Is evidence revisited when conditions change? |
| Provenance/integrity | Issuer, actor, timestamp, version, hash/audit | Can origin and integrity be verified? |
| Ownership | Owner, backup owner, reviewer, and escalation | Who is accountable for refreshing and approving? |
| Refresh workflow | Tasks, test results, reviews, and status histories | Is there an execution and recording process? |
| Expired/stale handling | Overdue reports, risk decisions, exceptions | Is non-current evidence handled transparently? |
| Supersession | Links between old and new versions | Is history kept for traceability? |
| Readiness linkage | Claims, controls, ORR decisions, and residual risks | Do readiness conclusions rest on current evidence? |

### 18.3. Readiness Checklist

- [ ] Each critical readiness claim has an evidence ID and owner.
- [ ] Evidence includes source, timestamp, scope, and method.
- [ ] Expiry dates are distinguished from review due dates.
- [ ] Validity conditions and event triggers are clearly recorded.
- [ ] Review cadences reflect criticality, churn, and stale impact.
- [ ] Both scheduled and event-driven reviews exist.
- [ ] Evidence statuses distinguish Current, Stale, Invalidated, Expired, and Superseded.
- [ ] Provenance and integrity match criticality level.
- [ ] Secrets and sensitive data are protected.
- [ ] Owners receive reminders and hold access to underlying sources.
- [ ] Refreshes have acceptance criteria and reviewers.
- [ ] Old evidence is retained and linked to newer versions.
- [ ] Overdue evidence has appropriate risk decisions, guardrails, or blockers.
- [ ] Exceptions have authority, rationale, scope, and expiry.
- [ ] ORR relies solely on current evidence or properly accepted residual risk.

If a critical readiness gate relies solely on expired, stale, or poorly scoped evidence, ORR must demand a refresh, supplemental evidence, or flag a blocker/risk per policy. Never treat a file sitting in a document store as proof a control still works.

## 19. Common Mistakes

- **Using one expiry date across all evidence:** certificates, restore tests, and architecture maps have different lifecycles. Set cadences by type and risk.
- **Checking only publication dates:** recent evidence can still carry the wrong scope. Verify product, region, artifact, and claim.
- **Checking only expiry dates:** triggers can make evidence stale much sooner. Monitor changes and incidents.
- **Bumping update dates without verifying:** creates a false appearance of currency. Record reviewed content and verification evidence.
- **Treating sent reminders as completed reviews:** reminders are only signals. Owners must confirm or produce refresh evidence.
- **Auto-renewing:** expiry dates shift while controls go unchecked. Only proper authority may grant exceptions.
- **No owner:** nobody acts when reviews come due. Assign both primary and backup owners.
- **Unlinked to claims:** unclear which decision the evidence supports. Bind to claims/controls/readiness gates.
- **Deleting old versions:** destroys history and prevents explaining earlier decisions. Version and mark superseded.
- **Substituting vendor certs for integration tests:** certifications do not test tenant configurations. Add integration-specific evidence.
- **Treating backup job success as restore proof:** fails to prove recoverability. Run representative restore tests.
- **Lacking event-driven refreshes:** major changes land while evidence stays "current" on paper. Wire triggers from changes, drift, and incidents.
- **Over-reviewing regardless of risk:** breeds alert fatigue and rubber-stamping. Prioritize critical, high-churn evidence.
- **Ignoring overdue evidence:** readiness decisions rest on stale data. Document risks, guardrails, and authority.
- **Closing tasks upon doc edits:** does not prove controls work. Require test or review evidence.

Defining expiration dates and refresh conditions keeps evidence anchored to the right system, scope, and point in time. When every evidence item carries an owner, claim, source, validity conditions, review cadence, and triggers, organizations spot stale evidence early, choose proportional refresh scopes, and retain decision histories. ORR can thus evaluate operability using current evidence rather than records that once held true in another environment or era.
