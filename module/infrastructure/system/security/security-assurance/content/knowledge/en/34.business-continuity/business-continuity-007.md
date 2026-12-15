# Manual Fallback: Sustaining Manual Operations During System Disruptions

## 1. What Is Manual Fallback and What Problem Does It Solve?

**Manual fallback** is an approach to maintaining minimum business operations using **human-executed procedures with dedicated forms, control rules, and recording mechanisms**, when primary automated systems no longer deliver service at an acceptable level. It may employ paper, offline tooling, isolated simple systems, confirmation via standby communication channels, or approved manual operations in a restricted environment.

For example, when an order-processing platform goes down, the business may accept **fallback order requests** using controlled forms and confirm a "pending" status; once systems recover, staff verify authorization, check for duplicates, and reconcile before importing data. This differs sharply from arbitrarily opening direct database access, storing payment card numbers in spreadsheets, or skipping anti-fraud checks to "keep up speed."

Within the **Business continuity** chapter of the **SECURITY_SECURITY_ASSURANCE** module, manual fallback is part of **evidence-based business continuity capability**. This lesson does not merely say "do it manually when systems break"; it must answer:

1. Which business activities are **permitted** to switch to manual mode, and why?
2. What conditions activate, pause, and terminate fallback?
3. Do manual workflows preserve essential security, safety, quality, and compliance requirements?
4. How are records created manually controlled, and how is data **reconciled, restored, and synchronized**?
5. What evidence proves the option was tested, has an owner, stayed within limits, and closed properly?

**Manual fallback is not automatically the best option.** For services such as money transfers, medical decisions, industrial safety operations, or strictly regulated data processing, manual procedures unable to satisfy mandatory controls may be **prohibited**. In such cases, the right option is safely halting the sensitive function, communicating transparently, and recovering via approved paths.

## 2. Distinguishing Manual Fallback from Failover, Degraded Mode, and Manual Override

| Concept | Nature | Example | Assurance Note |
|---|---|---|---|
| **Automated failover** | Shift load to standby systems via technical mechanisms | Primary DB fails, standby takes over | Verify readiness, sync, permissions, and cutover outcomes |
| **Degraded mode** | System keeps running with reduced features or capacity | App allows lookups only, pauses updates | Control correctness of remaining open features |
| **Manual fallback** | Humans perform minimum business tasks via standby workflows | Staff record requests and issue reference IDs for later handling | Govern actions, accountability, records, checks, and reconciliation |
| **Manual override** | Humans override automated decisions or controls | Manager approves out-of-policy exception | Can weaken controls; not synonymous with valid fallback |
| **Disaster recovery (DR)** | Restore systems, data, infrastructure after incident | Restore from backup or switch to standby region | Manual fallback can run alongside DR, does not replace DR |

Two response tracks often run in parallel: **engineering teams restoring services** and **business teams sustaining minimum work**. Without a shared coordinator, organizations easily fall into updating data in two places simultaneously without a reconciliation path.

### Manual Fallback Is Not "Doing Everything by Hand"

Good fallbacks typically **narrow functionality**, e.g., accepting and acknowledging requests without promising payment settlement, warehouse dispatch, or account state changes. Bounding scope reduces human error, privilege abuse, fraud, and post-recovery reconciliation pain.

## 3. Starting from Business Impact Analysis (BIA)

**Business Impact Analysis** determines which activities truly must continue, outage impacts, minimum acceptable levels, and recovery timeframes. Do not adopt a manual workflow simply because a team *can* execute it; prove it supports business targets within accepted risk.

### Concepts to Distinguish

- **RTO (Recovery Time Objective):** target time to restore service capability as defined by the organization. A fallback helps sustain partial capability while waiting, yet does not prove the primary system met RTO.
- **RPO (Recovery Point Objective):** tolerable data loss usually expressed as a time window for protected system data. Manual forms do not guarantee RPO if records are lost or unimportable.
- **MTPD/MAO:** maximum tolerable disruption duration per applied BIA methodology. Never equate this with RTO.
- **Minimum Business Continuity Objective (MBCO):** minimum service level or capacity required under the continuity plan.
- **Recovery backlog:** accumulated records or transactions awaiting verification and re-entry after recovery.

Targets must be approved by business and risk owners. If fallback covers only 20% of needed capacity, it may suffice for a brief outage yet fail MBCO during an extended disruption.

### Hypothetical BIA Example

| Activity | Impact if Stopped | Minimum Target | Fallback Allowed? | Constraints |
|---|---|---|---|---|
| Customer support intake | Lost requests, slow resolution | Record and issue reference ID | **Yes** | Never record auth secrets; classify data |
| Order request intake | Delayed revenue and fulfillment | Capture request, do not confirm execution | **Conditional** | Restrict order types, deduplicate, confirm post-recovery |
| Final payment confirmation | Financial risk, fraud, disputes | Safely pause and notify | **No if mandatory controls missing** | Never record card data or treat manual slips as paid |
| Production IAM privilege changes | Privilege escalation risk | Emergency flow with two approvers | **Only per dedicated runbook** | Retain audit trail, verify identity, bound scope and duration |
| Updating sensitive lab test results | Safety and misrecorded records | Follow approved domain procedures | **Subject to law and SOPs** | Do not improvise alternative workflows |

*This table illustrates methodology; real decisions depend on business context, human safety, laws, contracts, and active controls.*

## 4. Defining Scope Permitted for Manual Handling

A fallback plan must specify **what is allowed**, **what is prohibited**, and **what requires extra approval**.

### Illustrative Functional Tiering

| Function Tier | Activities | Example Conditions |
|---|---|---|
| **F0 – Safe stop** | Pause operations risking financial loss, data loss, or harm | Show status, send notices, log support tickets |
| **F1 – Capture as pending** | Accept request with ID, timestamp, owner, and pending state | Minimal form, data classification, capacity cap |
| **F2 – Controlled manual execution** | Verify and execute qualifying operations | Dual control if needed, monetary or volume caps |
| **F3 – Special exceptions** | Actions involving sensitive data/rights/operations | Requires separate risk acceptance and approval; may be banned |

Not every organization uses this F0–F3 naming; it is an **illustrative decision model**. The key point is that features opened in fallback must not silently bypass mandatory primary-system controls.

### Assessing Dependencies

Even a "manual" workflow can rely on email, IAM, networks, power, printers, VPNs, record vaults, or digital signing. BIAs and continuity plans must ask:

- If SSO/IdP fails, can authorized staff reach forms and backup channels?
- If the corporate network drops, are records stored securely and transferable?
- If customer verification fails, may staff still accept requests?
- If fraud, finance, or legal teams are unresponsive, which steps must pause?
- If an external vendor caused the outage, does the fallback depend on that same vendor?

**Common-mode failure** occurs when primary and fallback share a component that fails together. If both require login through a downed IdP, no real fallback exists.

## 5. Threat Model for Manual Fallback

Switching to manual work alters trust boundaries. Controls automatically enforced by applications—authentication, authorization, input validation, deduplication, logging, rate limits, encryption, fraud checks—may no longer execute identically.

| Security Goal | Threat in Fallback | Controls to Consider |
|---|---|---|
| **Confidentiality** | Forms with personal data left public or sent via personal apps | Data minimization, access control, approved secure channels and storage |
| **Integrity** | Records altered/deleted, wrong quantities or requesters re-entered | Unique reference numbers, append-only edits, dual checks |
| **Availability** | Request flood exceeds manual capacity causing uncontrolled backlog | Intake caps, prioritization, shift staffing, stop thresholds |
| **Authentication** | Impersonators posing as customers/staff requesting sensitive actions | Approved verification methods, independent channels where needed |
| **Authorization** | Staff performing operations above approved limits | Separation of duties, approval limits, role rosters |
| **Accountability** | Unknown who recorded, approved, or re-entered records | Ledger with owner, timestamps, source, and decision log |
| **Fraud resistance** | Duplicate processing, fake payments, urgent requests pressuring bypasses | Pending states, anti-duplication, maker-checker, reconciliation |
| **Recoverability** | Paper and automated data conflict | Freeze/cutoff workflows, reconciliation, idempotency, exception approvals |

**Never copy an automated process into a spreadsheet and assume equivalent security.** Where automated controls cannot run, enforce provable compensating controls or narrow features until risk is acceptable.

## 6. Roles and Responsibilities During Fallback

Plans need clear decision makers and owners for every record stream.

| Role | Core Responsibilities | Required Evidence |
|---|---|---|
| **Business Continuity Lead** | Assess MBCO, capacity, priorities, and business options | Activation/scope reduction decisions, timestamps, rationale |
| **Incident Commander** | Coordinate with IR and technical recovery | Incident ID, severity, SITREP, cross-team decisions |
| **Process Owner** | Define which steps run manually and quality criteria | Approved SOP, mandatory step checklist |
| **Fallback Operator** | Capture/execute permitted tasks | Actor trace, timestamps, record IDs, and states |
| **Checker / Approver** | Independently verify sensitive operations | Approval ID, privilege scope, verification outcomes |
| **Security / Privacy** | Assess data protection, identity, fraud, exceptions | Risk assessment, permissions, anomaly logs |
| **IT / DR Lead** | Restore systems, confirm readiness on return | Recovery tests, change/restore records |
| **Reconciliation Owner** | Match manual data against system truth, resolve conflicts | Reconciliation report, exception log |
| **Audit / Assurance Reviewer** | Verify evidence and baseline compliance | Control assessments and retest outcomes |

If small team sizes force one person into multiple roles, evaluate conflict of duties and establish compensating controls. Never claim **four-eyes principle** if the same person creates and approves a transaction.

### Delegation Rules

- **Do not broaden permissions by default** solely due to fallback activation.
- Limits and allowed operation types must be explicit and risk-owner approved.
- Temporary permissions must be time-bound, reviewed, and revoked at closure.
- Maintain alternate rosters and escalation paths ahead of time.
- Sensitive approvals require verifying approver identity, especially when primary comms are impacted.

## 7. Conditions for Activating, Not Activating, and Stopping Fallback

Fallback plans need **decision gates** rather than "someone notices slowness and starts doing it by hand."

### Illustrative Decision Matrix

| Situation | Recommended Action | Verification Condition |
|---|---|---|
| Brief outage still within tolerance | Monitor, prepare fallback | Align on service state and re-evaluation mark |
| Projected to miss MBCO/RTO if waiting continues | IC and BC Lead evaluate activation | Approval, staff readiness, forms, and controls available |
| Customer auth service unavailable | Open only functions not requiring sensitive auth | Block actions bypassing mandatory identity checks |
| Lacking secure record storage or independent checkers per policy | **Do not activate** F2; stay at F0/F1 if safe | Risk owner logs rationale and alternative |
| Automated and manual systems risk concurrent updates | Establish barriers against dual processing before activation | Freeze/scope, correlation IDs, ownership |
| Primary technically up yet data unverified | Keep bounded fallback or pause new intake | Readiness tests, reconciliation plan, go/no-go |
| Cannot assure record integrity or security | **Safe stop and escalate** | Incident/security assessment, evidence preservation |

### Activation Conditions to Document in Runbooks

1. **Observable trigger:** incident severity, failed systems, business impact, or outage duration exceeding thresholds.
2. **Authorized roles:** who activates, alternates, and who holds stop authority.
3. **Scope:** customers, request types, shifts, regions, transaction limits.
4. **Safety preconditions:** standby supplies/systems, access controls, channels, forms, staffing, checkpoints.
5. **Duration and review triggers:** e.g., every shift or upon exceeding approved backlog thresholds.
6. **Return-to-primary criteria:** system stability, frozen/reconciled data, authorized sign-off.

**The objective** is not triggering fallback as fast as possible at any cost, but shifting to an **authorized, verifiable** workflow before business impact breaches tolerance.

## 8. Manual Fallback Lifecycle Diagram

```mermaid
flowchart TD
    A["Disruption indicator / incident"] --> B["Assess BIA, MBCO, and risk"]
    B --> C{"Safety preconditions met?"}
    C -->|No| D["Safe stop / narrow service / escalate"]
    C -->|Yes| E["Approve activation and scope"]
    E --> F["Prepare roster, forms, identity, and control ledger"]
    F --> G["Intake / minimal handling / independent check"]
    G --> H["Log in ledger, protect, and reconcile per shift"]
    H --> I{"Primary system ready?"}
    I -->|No| J{"Capacity / risk limits breached?"}
    J -->|Yes| D
    J -->|No| G
    I -->|Yes| K["Freeze intake, close ledger, and reconcile"]
    K --> L["Re-enter with deduplication and conflict handling"]
    L --> M{"Exit criteria met?"}
    M -->|No| N["Investigate, fix errors, retest"] --> L
    M -->|Yes| O["Approve fallback exit, retain evidence"]
    O --> P["Review, improve, and re-exercise"]
```

This diagram is a reference flow. Major incidents may involve multiple containment/recovery loops and distinct legal decisions; never oversimplify to "system online = done."

## 9. Step-by-Step Manual Operation Runbook

A **manual fallback runbook** must be concrete enough for a trained team to follow without inventing rules mid-incident.

### Step 0: Pre-Use Checks

- Confirm this is the approved **runbook version** for the right environment/service.
- Verify approvers, operators, checkers, and backup communication channels.
- Verify secure forms, storage locations, reference IDs, shift schedules, and capacity caps.
- Verify **prohibited** operations and escalation contacts.
- Confirm data recording limits; never collect extra data merely because automation is down.

### Step 1: Declaration and Activation

1. Link to the **incident ID** and time-zone-aware timestamp.
2. Record affected systems, functions, scope, impact, and uncertainties.
3. Authorized role approves the **fallback activation record**.
4. Notify execution teams, customers, or partners via approved channels as needed.
5. Lock the **start timestamp and operational boundary** to prevent duplicate processing across primary and fallback.

### Step 2: Request Intake

- Use controlled forms and assign a **unique record ID**.
- Record timestamp, actor, operation type, reference ID, and status.
- Capture only approved fields; authenticate requesters via available approved methods.
- If any mandatory field cannot be verified, set status **HOLD / NEEDS_VERIFICATION**—never mark executed.
- State clearly that "received" differs from "completed" so customers are not misled.

### Step 3: Verification and Execution

- Check eligibility, monetary/volume limits, and second approval where applicable.
- Mark decision: **ACCEPT / HOLD / REJECT**, rationale, and decision maker.
- Perform only actions specified in the runbook.
- Record verification evidence; if preconditions fail, stop—never enter dummy data to bypass checks.

### Step 4: Monitoring During Fallback

- Track pending counts, wait times, errors, reconcilability, security events, and staff fatigue.
- Record all edits as **append-only amendments**, never silently overwriting original records.
- Count/inventory ledgers/forms at shift end; lock or seal records per policy.
- Update SITREPs and risk owners if capacity breaches, sensitive data appears, or fraud is detected.

### Step 5: Handover and Closure

- Close manual intake at the approved cutoff mark.
- Finalize counts, versions, and full record inventory.
- Reconcile against primary system state before re-entry.
- Import records via processes enforcing deduplication, conflict resolution, and traceability.
- Approve return to automated service, revoke temporary permissions, apply retention, and conduct post-incident review.

## 10. Designing Secure Manual Forms and Ledgers

A **Ledger** is an event log or record list enabling per-request traceability; during fallback, the ledger often matters more than aggregate totals. Whether paper or offline spreadsheets, enforce rules for IDs, edit rights, timestamp formats, inventories, and handover.

### Minimum Fields

| Field | Meaning | Control |
|---|---|---|
| `fallback_session_id` | Groups records within one activation | Links incident and approval |
| `record_id` | Unique request identifier | Generated in controlled sequence to avoid duplicates and spot gaps |
| `received_at` | Time-zone-aware intake timestamp | Synced or time-source noted; no arbitrary edits |
| `request_ref` | Business reference code | Prefer IDs over copying personal data |
| `operation_type` | Permitted operation category | Pick from catalog; no free-form risky commands |
| `status` | PENDING, HOLD, APPROVED, REJECTED, IMPORTED | Governed state transitions with audit trail |
| `operator_id` | Intake staff member | Verified identity |
| `checker_id` | Independent reviewer if required | Must differ from operator where SoD applies |
| `decision_ref` | Decision/approval with rationale | Points to access-controlled store |
| `evidence_ref` | Supporting evidence location | Avoid copying secrets into forms |
| `reconciled_at` | Reconciliation timestamp | Updated only after outcome confirmation |

Example CSV **header-only without customer data**:

```csv
fallback_session_id,record_id,received_at,request_ref,operation_type,status,operator_id,checker_id,decision_ref,evidence_ref,reconciled_at
```

CSV lacks native security controls: no audit trail, granular permissions, or tamper locks. If spreadsheets/CSVs are unavoidable, add encrypted storage, access controls, versioning/sealing, backups, and physical/digital inventory procedures. For sensitive records, paper forms require physical security—never leave them in public areas or photograph and send via personal messaging apps.

### Distinguishing Record ID from Idempotency Key

- **Record ID:** identifies an entry in the fallback ledger.
- **Idempotency key / business operation ID:** identifies *one logical business operation*, used during re-entry to prevent double execution.
- **External reference:** links to a request or transaction another party may already have processed.

These can differ. Two manual records with distinct record IDs can still represent **two entries for the same business request**; checking only unique record IDs fails to stop duplicate execution.

## 11. Security Controls That Must Not Be Bypassed Manually

### 11.1. Authentication and Authorization

If the identity provider goes down, never replace authentication with callers stating their names or sending credential photos. Use pre-approved fallback verification, limit permitted actions, and enforce independent confirmation for sensitive operations.

Never record plaintext passwords, OTPs, recovery codes, access tokens, or private keys in ledgers. Participant permissions should cover only their fallback role; any emergency grants must be time-bound and revoked at closure.

### 11.2. Separation of Duties and Action Limits

For fraud-prone or high-impact operations:

- Operator captures request; checker verifies eligibility and evidence.
- Authorized approvers sign off on above-threshold actions, never approving from spoofable casual messages.
- Reconciliation and final output release require independent checks where risk demands.
- Document staff substitutions rather than silently dropping SoD.

If required SoD cannot be maintained, the safe path is **capturing requests as pending only** or pausing operations rather than granting one person sweeping temporary authority.

### 11.3. Data Protection and Privacy

- Minimize data collected to the approved purpose.
- Restrict recipients and storage; use approved encrypted channels or secured physical vaults.
- Define retention and purge/shredding per requirements and audit rules.
- Keep original records only as needed for reconciliation; avoid uncontrolled copies.
- Treat lost or unauthorizedly viewed forms as security incidents.

**Never improvise offline workflows to store payment card data, authentication secrets, or strictly regulated domain data.** Where industry rules mandate dedicated handling paths, use approved solutions for that data class rather than ad-hoc Excel or paper workarounds.

### 11.4. Evidence Preservation

Manual records require origin, timestamps, actors, edit history, and handover checkpoints. For corrections, add amendments/annotations linked to originals with rationale and approver. A signature alone does not prove validity if the signer's identity or signed content is unverified.

## 12. Operating at Limited Capacity and Managing Backlog

Manual fallback is usually slower than automation. Therefore **business continuity capacity** must be measured under realistic load rather than subjective operator estimates.

Assume a drill yields these **hypothetical** figures:

- Primary system averages **240 requests/hour**.
- Tested manual workflow safely handles **35 requests/hour** with one operator-and-checker pair.
- BIA identifies essential workflows needing **30 requests/hour**; other requests can queue per policy.
- Expected fallback duration is **4 hours**.

If the team restricts intake to the 30 essential requests/hour, 35 requests/hour **can suffice under test conditions**, leaving just 5 requests/hour of buffer. Taking all 240 requests/hour grows backlog by roughly **205 requests/hour**, reaching **820 queued requests** after 4 hours assuming steady load and no extra capacity. Plans must manage this through intake caps, status messaging, and prioritization.

Conclusions must also factor in shift productivity, dual-check overhead, data-entry errors, fatigue, peak hours, network/channel limits, and post-incident **re-entry** time. Drill throughput does not automatically guarantee capacity in a prolonged outage.

### Backlog Management Rules

1. Prioritize by risk and impact, not because a customer complains loudest.
2. Log all rejected, queued, or rerouted requests per policy.
3. Never accept more volume than can be safely stored and reconciled.
4. Set escalation thresholds on pending counts, record age, and next-shift capacity.
5. Verify overdue requests are processed per commitments upon recovery.
6. Distinguish manual intake SLAs from transaction completion SLAs; never make false promises.

## 13. Synchronizing on Recovery: The Biggest Risk of Manual Fallback

**Reconciliation** is matching manually captured records/intents against authoritative system state to determine which operations already succeeded, which need re-entry, which are duplicates, and which require investigation.

Failures frequently happen when systems come "back up" without gating new traffic, causing **business split-brain**: automated systems and manual ledgers modify or process the same request during an overlap window.

### Ordered Reconciliation Steps

1. **Establish cutover marks:** confirm exact fallback window, clock assumptions, and active intake channels.
2. **Freeze and close ledger:** halt manual intake as appropriate; record total counts, sequence numbers, checksums/seals, or inventory logs.
3. **Snapshot primary system state:** capture reliable transaction state at evaluation time using approved read permissions.
4. **Map business IDs:** link record IDs to business operation IDs and external references.
5. **Classify:** absent in system, already processed, unknown state, duplicate, conflicting, or invalid record.
6. **Review decisions:** cases affecting money, permissions, or sensitive data go to checkers/owners.
7. **Import with idempotency:** use supported APIs/queues; avoid direct database writes that bypass business rules.
8. **Verify outcomes:** confirm final state in target system, not merely "request sent."
9. **Approve completion:** prove zero unresolved records remain without governed exceptions.
10. **Retain and purge temporary data:** follow retention, evidence preservation, and privacy rules; revoke standby permissions.

### Required Classification Table

| Reconciliation Status | Meaning | Appropriate Action |
|---|---|---|
| **UNSEEN** | No matching operation found in target system | May import after validation per policy |
| **ALREADY_PROCESSED** | Primary system already recorded the same operation | Do not re-execute; link outcome and close record |
| **UNCERTAIN_OUTCOME** | Evidence of prior submission or indeterminate state | **Stop automatic retries**; investigate and confirm first |
| **DUPLICATE_REQUEST** | Multiple records likely represent one business operation | Have checker designate canonical record, keep duplicate links |
| **CONFLICT** | Manual values/status diverge from system state | Escalate to process owner, record resolution decision |
| **REJECTED** | Record fails control criteria | Do not import; log reason and notify appropriately |
| **RECONCILED** | Outcome verified and completion evidence logged | Lock state, link system transaction ID |

**"Exactly-once" cannot be inferred merely from assigning unique IDs in a spreadsheet.** Network drops or API timeouts leave clients unsure whether a request ran. Combine target-supported idempotency, state lookup by business reference, uncertain-outcome rules, and independent reconciliation.

## 14. Example Safe Reconciliation and Replay Algorithm

This is **pseudocode** illustrating a system supporting lookup and idempotent submission APIs; not production-ready code.

```text
for each sealed_fallback_record in approved_ledger_order:
    assert record.belongs_to_approved_fallback_session
    assert record.passed_required_identity_and_approval_checks

    key = record.business_operation_id
    actual = target_system.lookup_by_business_operation_id(key)

    if actual is confirmed_completed:
        record.mark_reconciled(actual.id, "ALREADY_PROCESSED")
        continue

    if actual is ambiguous or target_system.lookup_failed:
        record.mark_hold("UNCERTAIN_OUTCOME")
        escalate_to_reconciliation_owner()
        continue

    if record.has_conflict_or_duplicate_with_other_records:
        record.mark_hold("CONFLICT")
        request_independent_review()
        continue

    result = target_system.submit_with_idempotency_key(
        key, validated_payload_from(record)
    )

    if result is confirmed_completed:
        record.mark_reconciled(result.id, "IMPORTED")
    else:
        record.mark_hold("UNCERTAIN_OUTCOME")
        escalate_to_reconciliation_owner()

independent_checker.review_counts_totals_exceptions()
authorized_owner.approve_fallback_closure()
```

Production implementations must also handle schemas, API permissions, rate limits, retry/backoff, dependent ordering, source signing/verification, and rollback. Never auto-replay everything when records lack verification or target state is unknown.

### Three-Way Reconciliation

For high-value operations, reconcile at least:

**(1) Manual ledger ↔ (2) Business system ↔ (3) Independent confirmation source**, such as payment processor settlements or physical inventory counts where relevant. Two non-independent sources repeating one error mask discrepancies more easily than three independent views.

## 15. Internal and External Communications During Fallback

Continuity incidents are not purely technical. Every group must know **which features stay open, which are paused, capacity limits, which confirmations may be issued, and next update times**.

### Communication Streams

| Audience | Core Content | Evidence |
|---|---|---|
| Operations staff | Runbook version, allowed functions, limits, owners, verification workflow | Received guidance, shifts, and acknowledgements |
| DR/IT teams | What remains processed, freeze marks, pending counts, dependencies | Incident logs, changes, checkpoints |
| Risk/Security/Privacy | Sensitive data, temporary access, exceptions, fraud exposure | Risk decisions, monitoring/findings |
| Leadership | MBCO, capacity, customer impact, blockers, decision options | SITREPs and decision logs |
| Customers/partners | Disrupted features, request status, actions required of them | Approved copy, publication timestamps |
| Legal/Compliance | Potential contractual/regulatory notification triggers | Assessment outputs, approvals, and notice records |

**Never message "transaction completed" upon merely capturing a form.** Messages must distinguish confirmed, pending, and unknown; preserve versions and approval trails. External legal and contractual notification deadlines must be determined by authorized roles based on real incident facts rather than guessing one generic limit.

If corporate email/chat is impacted, use authenticated, information-protected standby channels. Sensitive forms must never be shared over personal messaging apps just to reduce delay.

## 16. Designing Baselines and Assurance Criteria

To make manual fallback an assured capability, translate business and security requirements into **testable rules**.

| Rule ID | Requirement | Required Evidence | Expected Outcome |
|---|---|---|---|
| **MF-01** | Activate only with trigger and owner approval | Incident ID, activation decision, scope | No ad-hoc fallback sessions |
| **MF-02** | Execute only approved functions | Runbook version, operation types, operator logs | No out-of-scope operations |
| **MF-03** | Enforce role authorization and dual checks per risk | Operator/checker IDs, approval trail | Mandatory separation of duties met |
| **MF-04** | Records have auditable IDs, timestamps, and states | Ledger, amendments, inventory, retention | Every request reconstructible |
| **MF-05** | Data protected in storage, transit, and disposal | Access reviews, storage/location controls | No policy-violating sharing channels |
| **MF-06** | Backlog and capacity stay within approved bounds | Throughput, pending age, threshold alerts | Escalation on threshold breach |
| **MF-07** | On recovery, every record has an outcome or owned exception | Reconciliation report, import IDs, exception log | No lost or uncontrolled duplicate execution |
| **MF-08** | Fallback is exercised and improved | Test plans, pass/fail, findings, retests | Not merely paper documentation |
| **MF-09** | Temporary permissions and channels close post-event | Deactivation, access revocation, archive records | No lingering emergency privileges |

### Illustrative YAML Baseline Description

This is a **custom-defined inspection model**, not runnable configuration for cloud platforms, workflow engines, or payment systems.

```yaml
baseline:
  id: BCP-MANUAL-FALLBACK
  version: "1.0.0"
  state: approved
  scope:
    businessProcess: customer-order-intake
    environment: production
    fallbackLevel: F1
  owner: Business Continuity Lead
  approvedBy: Business Owner and Security
  sourceRevision: "<approved-revision>"

rules:
  - id: MF-01
    requirement: "Fallback activation requires recorded authorization"
    evidence:
      - incident-identifier
      - activation-approval
      - authorized-scope
    onMissingEvidence: UNKNOWN
    severity: high
  - id: MF-04
    requirement: "All requests have auditable immutable references"
    evidence:
      - sealed-ledger
      - amendments-register
      - custody-record
    onMissingEvidence: UNKNOWN
    severity: high
  - id: MF-07
    requirement: "All fallback records are reconciled or controlled exceptions"
    evidence:
      - reconciliation-summary
      - destination-outcomes
      - approved-exceptions
    onMissingEvidence: UNKNOWN
    severity: critical
```

Keys such as `onMissingEvidence` or `sealed-ledger` are illustrative conventions of a hypothetical evaluator; define real evaluators and collection mechanisms before using for compliance reporting.

## 17. Sample Activation, Decision, and Session Closure Record

The **hypothetical** record below shows how to preserve traceability without storing customer data or credentials:

```json
{
  "fallbackSessionId": "MF-DEMO-20261128-01",
  "incidentId": "INC-DEMO-043",
  "baselineId": "BCP-MANUAL-FALLBACK",
  "baselineVersion": "1.0.0",
  "process": "customer-order-intake",
  "activation": {
    "approvedAt": "2026-11-28T05:00:00Z",
    "approvedByRole": "business-continuity-lead",
    "level": "F1",
    "scope": "Capture requests only; no payment confirmation",
    "reason": "Primary order API unavailable"
  },
  "roles": {
    "processOwner": "Order Operations",
    "reconciliationOwner": "Finance Operations",
    "securityReviewer": "Security Assurance"
  },
  "evidenceRefs": [
    "evidence://mf-demo/activation-approval",
    "evidence://mf-demo/ledger-seal",
    "evidence://mf-demo/reconciliation-report"
  ],
  "closure": {
    "status": "PENDING_RECONCILIATION",
    "remainingRecords": 12,
    "lastReviewedAt": "2026-11-28T07:00:00Z"
  }
}
```

This is **learning data**, not a real fallback session. `closure.status = PENDING_RECONCILIATION` indicates **closure conditions are not yet met** even if the service has recovered. An assurance program must not mark this session PASS/closed while records lack outcomes or valid exceptions.

## 18. End-to-End Scenario: Ordering Service Outage

### Context

An e-commerce enterprise operates an ordering service using APIs, a warehouse, and a payment gateway. A cloud outage knocks out the order-creation API for several hours. The BIA requires **accepting requests from priority customers** without bypassing payment verification, inventory checks, or anti-duplication.

The approved fallback plan is **F1 – request capture only**: staff issue a reference ID, confirm intake, do not commit order completion, and never collect or store payment card data.

### Illustrative Timeline

| Mark (UTC, hypothetical) | Activity | Evidence |
|---|---|---|
| 08:00 | Incident declared and impact assessed | Incident ID, service health, BIA scope |
| 08:15 | Business Continuity Lead approves F1 with explicit capacity and limits | Activation record, approver, runbook version |
| 08:20 | Intake team mobilized; ledger numbered and securely stored | Staff roster, checklist, storage controls |
| 08:30–10:00 | Requests captured, IDs issued, pending status confirmed | Ledger records, operator IDs, timestamps |
| 09:20 | A customer resubmits via another channel | Potential duplicate flagged by business reference; checker handles |
| 10:15 | Order-creation API technically recovers | Restore report, smoke test, unreconciled data |
| 10:30 | Halt manual intake and close ledger | Seal/count record, custody handover |
| 10:45–11:30 | Reconcile requests into UNSEEN/ALREADY_PROCESSED/UNCERTAIN | Reconciliation report and decisions |
| 11:45 | Import valid requests using idempotency support | API outcome IDs, test verification |
| 12:00 | 2 records lack identity verification | HOLD, owner, SLA, status notification |
| 13:00 | Business owner approves return to normal; HOLD records continue under exception workflow | Closure decision, access revocation, follow-up |

### Key Assurance Decisions

**One:** at 10:15, API recovery **does not finish fallback**. Manual records must still be sealed and reconciled.

**Two:** a customer may submit the same request via multiple channels. Checking only unique record IDs could still create two orders. Rely on business identifiers and live state lookups.

**Three:** the two HOLD records must not be flipped to APPROVED just to hit 100% completion. Retain owners, deadlines, rationale, and subsequent resolution evidence.

**Four:** all external messaging must distinguish *"request received"* from *"order/payment confirmed."*

## 19. Second Scenario: Emergency Procedures When IdP Is Unavailable

Suppose production cloud works, yet the primary IdP goes down. Admin tasks needed for recovery cannot use SSO.

**Manual fallback here does not mean letting every admin use uncontrolled root accounts.** The organization must:

1. Pre-define **break-glass identities** and approved privilege scopes.
2. Protect credentials per policy; specify custodians, verification, issuance, recovery, and post-incident rotation.
3. Use an independent workflow to confirm emergency access approvals and time limits.
4. Log all actions from emergency identities to appropriate audit sinks; if auditing also fails, assess risk and restrict actions.
5. Upon IdP recovery, verify sessions/permissions, terminate emergency access, rotate credentials if needed, and conduct post-incident review.

If emergency access lacks sufficient evidence or privilege control, teams may need to **halt sensitive admin changes** and escalate to authorized leadership. Drill IdP outages ahead of time, avoiding relying on the downed IdP itself to unlock emergency credential vaults.

## 20. Exercising Manual Fallback: More Than Checking Forms

An unpracticed plan can fail when needed most. Combine **tabletop exercises** to test decisions and roles with **functional tests** exercising forms, ledgers, channels, handovers, and reconciliation.

### Suggested Test Matrix

| Test ID | Scenario | Outcome to Prove |
|---|---|---|
| MF-T01 | Primary system loses connectivity after hours | Responders reached, triggers assessed, approvals logged |
| MF-T02 | Primary approver absent | Authorized alternate steps in without bypassing rules |
| MF-T03 | Request contains unnecessary sensitive fields | Operator rejects/strips per policy, stores zero secrets |
| MF-T04 | Staff attempts F2 action in an F1-only session | Blocked by workflow, generates finding/decision |
| MF-T05 | Two forms hold the same business request | Duplicate detected before import |
| MF-T06 | API times out after submit, outcome unknown | No unconditional retry; HOLD and reconcile |
| MF-T07 | Primary recovers while staff still capture requests | Freeze mark and cutover aligned |
| MF-T08 | A ledger page is lost or altered | Inventory catches discrepancy, preserves, escalates |
| MF-T09 | Fallback extends past expected capacity | Backlog alert triggers scope reduction / shift change |
| MF-T10 | Login/primary comms channel also impacted | Backup channel used, identities verified |
| MF-T11 | Re-entry hits unverified permissions or mismatch | Exception managed, not force-written |
| MF-T12 | Session closure and record preservation | Reconciliation, access revocation, retention, closure sign-off |

### Exercise Organization Steps

1. **Define measurement targets:** activation time, MBCO under test conditions, records/minute, errors, reconciliation time, and test pass rate.
2. **Establish clear assumptions:** which sources are down, connectivity state, on-call staff, and synthetic data.
3. **Use safe environments or data:** never disrupt production or process real money for drills without proper governance.
4. **Execute every checkpoint:** activation, intake, dual control, ledger sealing, recovery, reconciliation, closure.
5. **Retain evidence:** test ID, participant roles, timestamps, synthetic records, approvals, and outcomes.
6. **Evaluate FAIL/UNKNOWN:** never mark "PASS" before final verification completes.
7. **Open remediation and retest:** update forms, contact rosters, access controls, or capacity; re-verify fixes before closing.

A tabletop proves participants understand **how to decide**, not the capacity to process 1,000 manual records or the safety of re-entry algorithms. Capabilities requiring functional outcomes must be tested directly.

## 21. Evidence and Determining Assurance Status

Evidence must connect **business objective → rule → observed behavior → assessment → remediation/retest**.

### Hypothetical Assessment Record Sample

```json
{
  "assessmentId": "ASSURANCE-MF-2026-11-28-01",
  "fallbackSessionId": "MF-DEMO-20261128-01",
  "ruleId": "MF-07",
  "baselineVersion": "1.0.0",
  "assetOrProcess": "customer-order-intake",
  "assessedAt": "2026-11-28T12:30:00Z",
  "result": "FAIL",
  "expected": "All manual records are reconciled or held as approved exceptions",
  "observed": "Two pending records have no documented owner or exception",
  "evidenceRefs": [
    "evidence://mf-demo/reconciliation-report",
    "evidence://mf-demo/exception-register"
  ],
  "findingId": "MF-FIND-017",
  "owner": "Order Operations",
  "retestRequired": true
}
```

*Values in this JSON are instructional examples, not real operational evidence.*

### Result Semantics

| Status | Application |
|---|---|
| **PASS** | Rule applies and test data is trustworthy enough to prove compliance |
| **FAIL** | Mandatory condition observed not met |
| **UNKNOWN** | Missing records, access, scope, or unverifiable |
| **EXCEPTION** | Approved variance with risk owner, scope, expiration, and compensating controls |
| **NOT_APPLICABLE** | Control does not apply within baseline-defined scope |

In the example above, two pending records **could be valid** if placed on HOLD with an owner, deadline, and approved exception workflow; without those elements, rule MF-07 cannot pass. Never convert FAIL to PASS merely because the main incident closed.

When collecting evidence, capture asset/process, baseline version, assessor, time-zone-aware timestamp, record provenance, tools/queries if any, raw evidence links, decisions, and access controls. Record counts, reconciliation totals, and exception counts need re-readable proof rather than rough estimates.

## 22. Metrics for Tracking Fallback Reliability

| Metric | Meaning | Interpretation Warning |
|---|---|---|
| **Time to activate safely** | Time from trigger to authorized fallback operation | Fast activation by skipping approvals is not a good result |
| **Minimum service capacity achieved** | Actual essential throughput vs. MBCO | Include verification and error-control overhead |
| **Backlog growth and age** | Queued count and record age by priority | Slow re-entry extends impact past system restore |
| **Error/exception rate** | Errors or HOLD records over total records | Analyze root causes rather than hiding mistakes |
| **Dual-control compliance** | Two-person operations backed by evidence of two distinct roles | Two signatures are untrusted without identity checks |
| **Ledger completeness** | Share of records with full ID, time, status, owner, and source | Never exclude lost records from denominator |
| **Reconciliation completion** | Records with valid outcomes or exceptions / total received | Separate HOLD and UNCERTAIN_OUTCOME |
| **Duplicate prevention** | Duplicate operations caught prior to execution | Low counts do not prove zero unseen duplicates |
| **Security/privacy incidents during fallback** | Losses, unauthorized sharing, or tampering tied to fallback | Low incident count may reflect missing monitoring |
| **Exercise coverage** | Tested, evidenced procedures/scenarios / total mandatory | Tabletops do not replace functional tests |
| **Time to close residual work** | From system recovery until remaining open records have decisions | Distinguish service recovery from business process recovery |

Assurance quality rises when metrics reflect **security, capacity, data, and recoverability**, rather than just reporting "% of transactions re-entered" without checking duplicates and consequences.

## 23. Common Mistakes

1. **Writing "can be handled manually" with no runbook:** operators improvise steps and permissions.
2. **Moving sensitive workflows onto paper forms:** loses authentication, fraud checks, or legal safeguards.
3. **Not distinguishing intake from completion:** customers think transactions already settled.
4. **Having all staff share one backup account:** destroys individual accountability.
5. **Sending spreadsheets with PII via personal chat:** triggers a secondary data-leak incident.
6. **Lacking business reference IDs:** unique record IDs alone fail to stop duplicate processing.
7. **Skipping cutoff freeze at cutover:** automation and humans process the same item twice.
8. **Unconditionally retrying on API timeout:** unclear whether the transaction already ran.
9. **Using RTO as a guarantee of zero data loss:** conflates recovery time with RPO and ledger quality.
10. **Never testing real capacity:** workflows handle 10 test forms yet collapse under hundreds.
11. **Assuming "system online" ends fallback:** forgets re-entry, exceptions, and permission revocation.
12. **Editing original records with no history:** hides who changed amounts, statuses, or request details.
13. **Ignoring shift handovers:** loses ownership, counts, and decision continuity.
14. **Accepting risk indefinitely:** manual mode drags on without reviews or expiration.
15. **Testing runbooks solely by reading them:** leaves channels, staffing, forms, idempotency, and reconciliation unverified.
16. **Marking missing-evidence records as PASS:** masks UNKNOWNs and weakens the assurance program.

## 24. Exercises and Self-Assessment Questions

1. A support service handles 25 manual requests/hour while BIA demands at least 60/hour. Propose scope, channel, or staffing adjustments; what tests confirm MBCO?
2. A workflow includes payment confirmation and automated fraud checks. When the gateway disconnects, choose F0, F1, or F2? State conditions preventing financial exposure.
3. Two employees log the same request into two separate spreadsheets. How do we detect and block duplicate execution on recovery?
4. A request sent to an API times out. Why must we not retry immediately? Propose handling steps for `UNCERTAIN_OUTCOME`.
5. Engineering restores the service at 10:00, yet 50 manual records lack owners. May the fallback session close, and what evidence is required?
6. A cloud/IdP provider goes down, and leadership wants root access granted to every SRE. Describe how to assess break-glass conditions, scopes, auditing, and revocation.
7. A staff member saves sensitive forms on a personal device to prevent data loss. Analyze risks, response actions, and alternative controls.
8. Create a stakeholder matrix and RACI for a logistics manual fallback covering operator, checker, process owner, IT/DR, security, customer support, and reconciliation owner.
9. Define positive, negative, duplicate, missing-record, and cutover tests for a manual intake ledger.
10. A drill processes 40 records: 35 reconciled, 5 missing owner info. Classify MF-07, pinpoint the gap, and define finding closure criteria.
11. BIA sets RPO shorter than ledger-counting intervals while paper forms risk misplacement. Explain why current fallback fails to prove RPO and propose improvements.
12. Design a decision log capturing activation time, approvals, scope, limit changes, inventory counts, return decisions, and sign-offs.
13. When a background workload may still run silently after declaring "system down," how do we verify zero split-brain between automated and manual paths?
14. Pick one rule from MF-01 to MF-09 and specify concrete evidence producing PASS, FAIL, UNKNOWN, or EXCEPTION.

**Evaluation criteria:** answers must trace **BIA/risk → permitted functions → activation criteria → accountability & security controls → per-record evidence → reconciliation → closure verification & improvement**. When evidence is absent, state conclusion limits explicitly rather than assuming safety.

## 25. References

- **ISO 22301 – Security and resilience — Business continuity management systems:** building and improving BCMS, including BIA, strategies, and exercises.
- **ISO/IEC 27031 – ICT readiness for business continuity:** relationship between ICT readiness and continuity needs, plus tech dependency recovery.
- **NIST SP 800-34 Rev. 1 – Contingency Planning Guide for Federal Information Systems:** BIA, contingency strategies, plans, training, exercises, and maintenance.
- **NIST SP 800-53**, especially families **CP** (Contingency Planning), **AC** (Access Control), **AU** (Audit and Accountability), **IA** (Identification and Authentication), **MP** (Media Protection), and **IR** (Incident Response): control objectives and evidence.
- **NIST Cybersecurity Framework 2.0:** integrating Govern, Protect, Detect, Respond, and Recover when switching to fallback.
- **Internal BIA docs, process SOPs, backup/restore, DR, data policies, industry regulations, and contracts:** authoritative sources for permitted manual scopes, thresholds, retention, and real notification duties.

**Manual fallback succeeds when an organization knows exactly what can continue, what must safely stop, and how to prove every decision.** It is truly complete only when manual records are protected, reconciled against authoritative systems, discrepancies have owners, and temporary controls are revoked—turning improvised coping into auditable, evidence-backed business continuity capability.
