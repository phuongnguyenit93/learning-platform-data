# Defining Decision Rights and Risk Acceptance Authority

> **Chapter:** Response Preparation  
> **Module:** DEVOPS_INCIDENT_MANAGEMENT — Service Incident Management

**Opening scenario.** At 02:12, the payment journey degrades severely. On-call proposes temporarily disabling prepaid payments so customers can still order via other methods. Another team suggests switching to Provider B, yet transactions on Provider A remain in uncertain states. The Incident Commander (IC) can coordinate right away, but who can **approve the change**, who has authority to **accept temporary revenue loss or feature degradation**, who answers for **duplicate-charge risk**, and who holds authority to **publish customer updates**?

If the answer is merely "the highest-ranking person on the call", the team will be slow and error-prone. Managers do not necessarily know whether a database risks split-brain; engineers with cloud rights do not automatically hold authority to accept financial risk; the IC cannot unilaterally bypass data controls or legal obligations. Conversely, forcing every decision to wait for someone off-shift prolongs customer impact even when a safe, tested recovery path exists.

Therefore, during **response preparation**, teams must establish upfront **decision rights**, **delegation boundaries**, **residual risk acceptance authority**, and **fallback mechanisms when approvers are unavailable**. This governance layer links detection, severity triage, Incident Command, investigation, mitigation, recovery verification, emergency communication, and blameless postmortems in **DEVOPS_INCIDENT_MANAGEMENT**.

**After this lesson, learners will be able to:**

1. Distinguish who **proposes**, **evaluates domain risk**, **decides**, **accepts risk**, **executes**, **verifies**, and **communicates**.
2. Build decision matrices by impact domain: availability, data, financial, security, safety, compliance, and reputation.
3. Separate actions permitted under **pre-authorization** from those requiring explicit approval or escalation.
4. Write decision records capturing rationale, certainty, scope, stop conditions, expiration, and evidence.
5. Design emergency decision workflows when primary approvers fail to respond, without using job titles or admin rights as shortcuts.
6. Monitor accepted risks across observation, shift handoffs, recovered/closed declarations, and post-incident reviews.
7. Drill debates across competing mitigation options transparently and blamelessly.

## 1. Five Distinct Rights Within One Incident Decision

During incident response, "having authority" can refer to **five very different rights**.

| Right type | Question | Correct example | Do not infer |
| --- | --- | --- | --- |
| **Activation right** | Who can declare an incident, page IC, mobilize teams? | On-call declares per criteria and pages IC | Declaring an incident does not grant permission to edit any config |
| **Coordination decision right** | Who sets priorities, work order, and update cadence? | IC prioritizes user impact reduction and splits workstreams | Coordination does not grant database write rights |
| **Action approval right** | Who authorizes a specific technical change in scope? | Service owner approves a tested rollback per policy | Having a Deploy button does not make someone the approver |
| **Residual risk acceptance right** | Who may accept a known consequence within delegated bounds? | Business risk owner approves pausing a method with a working alternative | Accepting lower revenue never permits unlawful data loss |
| **Execution and access right** | Who holds credentials/roles to perform the action? | Operator receives JIT for an approved action | Holding root access does not grant authority to accept all consequences |

Beyond those five sit **recovery verification** and **publication rights**, which may belong to people other than the executor. Major decisions often need **multiple domain sign-offs across distinct dimensions**, rather than everyone voting on one item.

### 1.1. Seven Roles in a Decision

A practical model:

- **Proposer:** States the problem, proposed measure, expected effect, risks, and alternatives.
- **Domain evaluator:** Checks technical, data, security, or business correctness.
- **Decision owner:** Chooses go/no-go within delegated bounds.
- **Risk acceptance owner:** Approves an identified residual consequence where policy permits.
- **Executor:** Uses valid access within exact scope and logs the change ID.
- **Verifier:** Confirms post-change impact and controls; may need independence from executor on high risk.
- **Communicator / Scribe:** Delivers verified info to right audiences and preserves decision trails.

Depending on incident size, one individual may hold multiple roles while **marking which hat they wear at each moment**. For financial data, privacy, or major risk, separate executor from verifier/approver.

### 1.2. Decision Rights Are Not Org-Chart Hierarchy

Approval rights follow **resource scope, accountability, and delegation charters**, not management rank alone. A business director can weigh user experience or revenue loss within delegated bounds, yet cannot approve skipping duplicate-transaction safeguards. A DBA can assess failover safety, yet cannot declare the company accepts losing customer data.

**Principle:** Every major decision needs one **ultimately accountable owner in the right risk domain** plus pre-planned backup paths.

## 2. Why Decision Rights Must Be Prepared Before Incidents

Under crisis pressure, thinking time shrinks, facts are sparse, many people join at once, and systems may degrade further. Common governance failures include:

1. **Stalled decisions:** Operators know a safe tested rollback exists, yet don't know who can approve.
2. **Overstepping under pressure:** Credential holders directly mutate prod data to hit fast recovery numbers.
3. **Wrong-owner risk acceptance:** IC says "it's okay to drop a few transactions" without business/data owner sign-off.
4. **Conflicting decisions:** One team shifts traffic to Region B while another keeps Region A writes running.
5. **Diffused accountability:** "Everyone on the bridge agreed" yet nobody owns outcomes or verification.
6. **Unmanaged consequences:** A control disabled for "one hour" remains off 12 hours later.
7. **Inconsistent messaging:** Engineering says mitigated; customers are told resolved despite unreconciled data.

Good design does not mean bloated approval chains. The aim is **setting boundaries upfront, delegating low-risk standardized moves clearly, and routing threshold-crossing choices rapidly to right owners**.

### 2.1. Three Foundational Principles

- **Narrow pre-authorization:** Tested actions with clear stop conditions can execute rapidly under defined runbooks and powers.
- **Scale authority by consequence, not panic:** The higher the risk of data loss, security breach, or irreversible harm, the stricter the review/approval required.
- **Record decisions before or at execution:** For pre-authorized emergency exceptions, log promptly with compensating evidence; never "legalize" out-of-bounds edits via retroactive signatures.

## 3. Inventorying Decisions Needing Owners

Start from **choices that arise across the incident lifecycle**, rather than listing job titles.

| Decision group | Examples | Expertise / risk acceptance domains to weigh |
| --- | --- | --- |
| **Detection & declaration** | Open incident, adjust severity, declare major incident | Incident policy, user impact, on-call and IC |
| **Coordination** | Assign IC, split workstreams, adjust cadence, engage vendor | Incident Command, duty coordinator |
| **Application operations** | Roll back deployment, toggle feature flag, bounded timeout increase | Service owner, Technical Lead, change policy |
| **Traffic control** | Region shift, load shedding, provider switch | Platform/network owner, data owner, business owner by risk |
| **Database recovery** | Primary failover, PITR restore, transaction log replay | Data owner, DBA, risk-tier approver, business owner |
| **Business state changes** | Refunds, reconciliation, payment record fixes, job replays | Data/business/finance owner, security where relevant |
| **Security & privacy** | Account isolation, key rotation, suspected data breach handling | Security/privacy and specialized process authority |
| **Emergency access** | Activate JIT or break-glass due to SSO/PAM failure | IAM/Security approver, operator, and IC awareness |
| **Intentional degradation** | Pause prepaid payments, serve read-only | Business/service risk owner and technical owner |
| **Communication** | Status page, customer notices, partner updates | Communications authority, legal/privacy as needed |
| **Verification & closure** | Declare mitigated/recovered, close incident, hand off backlog | IC per policy, verifying owners, business/data owner on residual harm |
| **Postmortem & improvement** | Select action items, accept time-bound residual risk | System/risk domain owners and oversight |

Link this catalog to the **service catalog, dependency maps, runbooks, permission matrix, on-call schedules, and decision templates**. Whenever new services launch or data stores change hands, review corresponding decision rights.

## 4. Separating Responsibilities: An Incident Commander Is Not a "Super Admin"

### 4.1. Typical Role Responsibilities

| Role | Typical delegated decision rights | Boundaries to respect |
| --- | --- | --- |
| **Responder / detector** | ACK, assess signals, trigger incident per criteria, start pre-authorized runbooks | Cannot unilaterally accept data/financial loss past limits |
| **Incident Commander (IC)** | Coordinate priorities, policy-based severity, role assignment, cadence, escalations, propose closure | Does not automatically hold root, data-write, or legal authority |
| **Technical Lead** | Select/propose technical options, organize risk reviews, assign verification | Cannot accept risk outside delegated technical domain |
| **Service Owner** | Approve changes within delegated service scope, confirm operability | Cannot bypass data safety or other domains' security rules |
| **Platform / Traffic Owner** | Decide routing, capacity, control-plane actions per SOP | Must align with data owners on stateful failovers |
| **Data Owner / DB Lead** | Assess consistency, restores, replication, data-mutation authority | Cannot alter financial commitments or business terms unilaterally |
| **Business / Risk Owner** | Accept quantified feature/revenue impact within delegated limits | Cannot waive laws, safety rules, security, or unlawful data loss |
| **Security / Privacy** | Lead security domain and specialized policy decisions | Does not replace business impact evaluation across all choices |
| **IAM / PAM Approver** | Evaluate special/emergency access grants | Granting access does not approve planned technical mutations |
| **Communications Authority** | Approve and publish per audience/channel | Never asserts technical root cause without evidence |
| **Duty Manager / Executive** | Mobilize resources, decide above-delegation thresholds per charter | Never uses rank to override workflows or specialist constraints |
| **Scribe** | Log and trace facts, decisions, actions/owners | Writing minutes creates zero approval power |

Concrete roles and powers **must be ratified by the organization**. This table is a training framework, not legal or HR authorization for any specific company.

### 4.2. One Person May Wear Multiple Hats, Yet Records Separate Authority

Suppose the Payments lead on call acts simultaneously as Technical Lead and app-rollback approver. Logs must still distinguish:

- "Payments Technical Lead **proposed** rollback to reduce timeouts";
- "Payments Service Owner **approved** within delegated change limits";
- "Payments Operator **executed** change CHG-...";
- "Data Owner **confirmed** zero conflict with reconciling transactions".

If one person performs multiple steps during a minor incident as policy allows, record each accountability separately. High-consequence decisions require **independent evaluation or separate approvers** per policy.

## 5. Decision Accountability Matrix

RACI identifies **Responsible (executes), Accountable (decides), Consulted (inputs), and Informed (notified)**. Still, RACI alone is incomplete: add **risk acceptance owner**, actual execution permissions, and approval preconditions.

| Illustrative decision | Accountable / decision owner | Responsible / executor | Key Consulted | Informed |
| --- | --- | --- | --- | --- |
| Declare incident per trigger | Policy-authorized role / IC on intake | On-call or IC | Service owner if needed | Duty, related teams |
| Pick standardized rollback | Service/technical approver within limits | Authorized operator | Data owner if schema changed | IC, Comms if user impact |
| Shift bounded stateless traffic | Traffic/platform owner per SOP | Traffic operator | Service owner, capacity owner | IC |
| Fail over stateful primary DB | Data owner and risk-tier approver | DBA/platform operator | Service, Security, business owner if loss | IC, downstream teams |
| Pause prepaid via pre-planned path | Business risk owner for service impact; technical owner for safety | Commerce/Payments operator | CS, Finance, Legal as appropriate | IC and Communications |
| Publish externally | Communications authority per policy | Authorized publisher | IC/Tech Lead, privacy/legal as needed | CS, leadership, responders |
| Accept time-bound data backlog | Risk owner delegated for that impact class | Monitoring/reconciliation owner | Data/Security/Business | IC, CS, users if notice needed |

**How to apply:** Name one **primary accountable owner per row** while listing **mandatory preconditions from other domains**. For example, a business owner can accept lost sales yet cannot waive technical confirmation of "no split-brain".

### 5.1. Auditing Decision-Rights Gaps

Ask:

1. Who can **initiate** a decision upon spotting risk, including after hours?
2. Who **genuinely holds authority** to sign off, per which written document?
3. When a decision spans **two risk domains** (data and revenue), which is a mandatory gate?
4. What if the operator holds IAM/PAM access yet lacks business approval?
5. If the primary approver misses a page, is there a formally delegated backup?
6. When facts are missing, what is the safe default and who remains accountable?
7. Where are approval evidence and outcomes stored so shift handoffs find them?

Never fill blanks with "agreed by everyone on the bridge". Consensus informs, yet records require a **named accountable decision and verified authority**.

## 6. Defining "Risk Acceptance" Properly

**Risk acceptance** is a deliberate decision by an authorized person/mechanism that **residual risk**, after weighing safeguards and alternatives, lies within what the organization can tolerate **with explicit conditions, expiration, monitoring, and ownership**.

It is **NOT**:

- Marking an incident "fine" without measuring consequences.
- Offloading technical accountability onto management to skip verification.
- Guaranteeing a bad event won't happen.
- Authorizing violations of law, data protection duties, or mandatory safety standards via internal sign-off.
- Rubber-stamping an unauthorized change made earlier.
- Writing "risk accepted until we have time to fix" without deadlines, conditions, or monitors.

### 6.1. Distinct Risk-Handling Choices

| Option | Meaning | Response example |
| --- | --- | --- |
| **Avoid** | Refrain from actions creating out-of-bounds risk | Refuse failover when single writer cannot be confirmed |
| **Reduce / Mitigate** | Apply controls cutting likelihood or impact | Shift small canary with extra monitoring and stop conditions |
| **Transfer / Share** | Contracts/insurance/vendors share some impact, never erasing accountability | Vendor assists fixing while internal team still answers to users |
| **Accept** | Agree to residual risk within bounds and duration, with monitoring | Temporarily tolerate 30m email delay while orders save accurately |
| **Escalate** | Exceeds handler's limits/domain; route to right level/owner | Escalate to business risk owner to turn off key payment channel |

Teams can **mitigate first, then accept the remainder**. For example, disabling a feature causing privacy errors cuts the main risk while accepting temporary missing secondary functionality with user notice and a restore deadline.

### 6.2. Separating "Residual Risk" from "Certain Impact"

Reducing prepaid availability certainly causes **some lost revenue**; that business impact needs owner sign-off within bounds. A distinct risk is **prepaid buyers getting double-charged**, which might not occur yet carries severe consequences. Record both separately:

- **Known impact:** Missing feature, failed conversion rate, added ops cost.
- **Potential residual risk:** Events that may occur post-action, uncertainty, detectability, and response plan.

Never use lower revenue cost to argue data-loss risk is acceptable. Integrity, safety, privacy, and compliance boundaries require **dedicated domain sign-offs**.

## 7. Classifying Risk by Domain and Consequence

### 7.1. Six Domains to Evaluate Regularly

| Domain | Consequences to weigh | Typical evaluator / approver |
| --- | --- | --- |
| **Availability / customer experience** | Disrupted users, duration, essential functions | Service owner, IC, and business owner by threshold |
| **Data integrity / consistency** | Missing/duplicate writes, unreconcilable states, data loss | Data owner/DB lead, business risk owner for business impact |
| **Security / confidentiality** | Data exposure, privilege escalation, intrusion, lost audit | Security/privacy per dedicated policy |
| **Safety / regulated operations** | Health, safety, or regulated sector consequences | Specialized owners and mandatory regulatory authority |
| **Financial / contractual** | Revenue, refund costs, support obligations, SLA penalties | Business/finance/contract owner per delegation |
| **Reputation / communication** | Misinformation, lost trust, inappropriate public promises | Communications, business owner, and legal as needed |

One incident can touch multiple domains. **A "SEV-1" label never grants blanket authority to accept every risk type**. Severity sets coordination priority by impact; risk-acceptance authority comes from **consequence domain, regulations, and delegated limits**.

### 7.2. Preliminary Assessment Framework

When facts allow, describe risks across:

1. **Scenario:** What event could happen if we act or don't act?
2. **Likelihood / uncertainty:** Plausibility or uncertainty; what evidence exists?
3. **Impact:** Users, data, money, safety, duration, and scope.
4. **Exposure window:** How long does exposure last; does it compound over time?
5. **Existing controls:** Idempotency, quotas, fencing, backups, canaries, stop conditions, monitoring.
6. **Residual risk:** What remains after controls?
7. **Risk owner and bounds:** Who can approve, are thresholds crossed, what forces abort?

Do not invent pseudo-precise probabilities like "3.7% risk" without reliable models. In incidents, sorting by **evidence confidence, plausible worst case, and control strength** beats guessed numbers.

### 7.3. Illustrative Qualitative Matrix

| Likelihood / plausibility | Low consequence | Medium consequence | High consequence |
| --- | --- | --- | --- |
| **Low** | Monitor under routine delegation | Review controls, owner per policy | Escalate to risk-domain owner due to severe potential |
| **Medium** | Mitigate and monitor | Requires owner authorized for limit | Hold unless sufficient controls and approvals exist |
| **High or already observed** | Act fast and measure | Tight coordination, explicit approver | Halt risky path or trigger emergency safeguard |

**This is a discussion aid, not auto-permission.** A low-probability event risking irreversible data loss can still be strictly prohibited by system rules.

## 8. Designing Authority Tiers and Thresholds

To avoid both "anyone decides anything" and "wait for the CEO", define **decision tiers by consequence and reversibility**. Illustrative example:

| Tier | Characteristics | Candidate options | Illustrative authority rule |
| --- | --- | --- | --- |
| **T0 — Standardized, low risk** | Pre-tested, narrow scope, easy check/revert | Restart stateless workload with guardrails | Operator / Service on-call executes under pre-authorization |
| **T1 — Controlled service change** | May affect cohort/region; clear rollback and SLIs | Roll back compatibility-verified release | Technical/Service owner approves per policy, informs IC |
| **T2 — Cross-team or business impact** | Alters customer flow/revenue; carries data risk | Pause prepaid, switch provider with pending txns | Domain technical + business/data risk owners; IC coordinates |
| **T3 — Major / hard-to-reverse** | Data loss, dual-write, privacy, or special duties | DB failover without verified fencing, prod overwrite restore | Escalate per special policy; halt when mandatory checks fail |
| **T4 — Non-waivable boundary** | Violates law/mandatory policy or endangers people/data | Unapproved disabling of core security controls, data exposure | Zero internal "risk acceptance" substitute for mandatory compliance |

**Tiers T0–T4 are design examples only.** Organizations must calibrate to their services, delegations, laws, and appetite. No default revenue or RPO number fits every industry.

### 8.1. Delegations Must Carry Concrete Parameters

A usable delegation specifies:

- **Scope:** service_id, environment, region, resources, cohorts, traffic caps.
- **Permitted actions:** roll back tested version, disable specific flag, shift up to X% traffic per SOP.
- **Preconditions:** Data, backups, capacity, observability, required owners.
- **Risk bounds:** Zero transaction loss, no scope expansion, max degrade duration.
- **Authorized roles:** Primary on-call, backup, decision owner, executor—never individuals alone.
- **Evidence mechanism:** Incident/change ID, decider, timestamp, outcome.
- **Expiration:** Policy version, time limit, and changes forcing re-review.

For example, policy may allow **service owner rollback of a compatibility-tested release on one cohort**; if migrations broke old code's reads, pre-authorization **no longer holds**, forcing a halt/escalation.

## 9. Building a Searchable Decision Authority Table

### 9.1. Structure of an Authority Record

| Field | Explanation |
| --- | --- |
| **decision_type** | Stable ID such as application_rollback, region_failover, payment_degrade |
| **applies_to** | Services, environments, regions, incident classes |
| **decision_owner_role** | Role accountable for deciding |
| **risk_acceptance_owner_role** | Role accepting residual impact, if applicable and permitted |
| **mandatory_consulted** | Data, Security, Business, Legal, Platform per risk class |
| **executor_role / verifier_role** | Operator and post-change verifier |
| **preauthorized_actions** | Pre-permitted measures with bounds |
| **approval_condition** | When explicit approval or multi-domain sign-off is required |
| **hard_stops** | Conditions forcing halt despite recovery pressure |
| **fallback_approver** | Formally delegated alternate when approver misses page |
| **evidence_refs** | Runbooks, policies, change/incident records, audit sources |
| **version / last_verified** | Validity and scenario test evidence |

Store authority tables in a **decision catalog** linked to the service catalog, IAM, on-call directory, and runbooks. Avoid conflicting RACI spreadsheets scattered across wikis and tickets. Docs should **link to live sources** to locate who is currently on shift.

### 9.2. Example YAML for Decision Rights

The data below is an **illustrative schema for structuring discussions**, not live IAM or approval config for any enterprise.

~~~yaml
decision_authority:
  policy_id: incident-decision-rights
  version: "example-1.0"
  applies_to:
    service_id: checkout-api
    environment: production
    timezone: Asia/Ho_Chi_Minh
  policy_owner_team: reliability-operations

  types:
    - decision_type: application_rollback
      decision_owner_role: checkout-service-owner-oncall
      executor_role: checkout-operator
      verifier_role: checkout-technical-lead
      risk_acceptance_owner_role: null
      preauthorized_if:
        - target_release_verified
        - schema_and_event_backward_compatible
        - limited_scope_and_live_sli_available
      mandatory_consulted_if:
        - data_or_payment_side_effect_possible
      hard_stops:
        - suspected_data_corruption
        - missing_recovery_verification
      escalation_route: engineering/duty-coordinator

    - decision_type: payment_method_degrade
      decision_owner_role: payments-business-duty
      risk_acceptance_owner_role: commerce-business-risk-owner
      executor_role: commerce-payments-operator
      verifier_role: payments-and-checkout-leads
      mandatory_consulted:
        - payments-data-owner
        - communications-duty
      conditions:
        - alternate_checkout_path_verified
        - customer_impact_bounded
        - pending_transactions_monitored
        - time_limit_and_reversal_plan_recorded
      hard_stops:
        - uncontrolled_duplicate_charge_risk
      fallback_approver_role: delegated-business-duty-backup

    - decision_type: database_primary_failover
      decision_owner_role: data-platform-failover-authority
      risk_acceptance_owner_role: null
      executor_role: database-operator
      verifier_role: independent-data-verifier
      mandatory_consulted:
        - platform-traffic-owner
        - affected-service-owner
      hard_stops:
        - cannot_confirm_single_writer
        - replication_gap_outside_policy
        - no_reliable_recovery_observability
      escalation_route: data-platform/duty-lead

  common_controls:
    require_incident_or_change_id: true
    approval_must_match_scope: true
    time_bound_risk_acceptance: true
    no_implicit_approval_from_privileged_access: true
    require_decision_record: true
    revoke_exception_when_expired: true
    review_after_material_incident: true
~~~

Where **risk_acceptance_owner_role: null**, the action executes only when **technical/delegated approval criteria hold without requiring out-of-policy risk acceptance**—it never implies accepting arbitrary unknown consequences.

### 9.3. Recommended Authoritative Storage

- **Decision catalog / policy repo:** Conditions, authorized roles, thresholds, active versions.
- **Service catalog:** service_id, owners, and links to decision catalog.
- **On-call system:** Live primary/backup holders; never hardcode personal names in policy.
- **IAM / PAM:** Real execution rights; execution access can differ from decision rights.
- **Incident record:** Specific incident decisions, evidence, authority, risk status.
- **Risk register:** Longer-lived risks or open exceptions tracked outside incident windows.
- **Runbooks:** Steps and safety preconditions; reference approval policies instead of copying stale tables.

## 10. Workable Emergency Decision Workflow

To avoid waiting until everyone joins a call just to learn who holds authority, build a **fast flow from proposal to verification**.

~~~mermaid
flowchart TD
    A["Impact detected, option proposed"] --> B["State goal, impact, evidence, and scope"]
    B --> C{"Pre-authorized and all guardrails met?"}
    C -->|"Yes"| D["Decision owner confirms checks and runs per runbook"]
    C -->|"No"| E["Identify risk domain, threshold, needed approvers"]
    E --> F{"Hard stop or non-waivable obligation?"}
    F -->|"Yes"| G["Do not execute; pick safe impact reduction and escalate"]
    F -->|"No"| H["Page right risk owner/technical authority, including backups"]
    H --> I{"Valid scoped decision granted?"}
    I -->|"Not yet"| G
    I -->|"Yes"| J["Log acceptance/conditions/expiry and executor"]
    D --> K["Execute controlled with audit and stop conditions"]
    J --> K
    K --> L["Verify SLIs, data, residual risk, update IC"]
    L --> M{"Acceptance conditions still hold?"}
    M -->|"No"| N["Stop, revoke exception, re-assess/escalate"]
    M -->|"Yes"| O["Monitor until expiry, hand off, close per policy"]
~~~

**Never wait for full root-cause completion if a mitigation is verified and authorized.** Conversely, lacking safety facts never empowers an approver to sign off all consequences just to "try it and see".

### 10.1. The 90-Second Proposal Checklist

The IC can ask proposers to summarize:

1. **Impact:** What are users experiencing, and what is our 10-minute goal?
2. **Option:** What action, on which scope, and has it been tested?
3. **Certainty:** Which facts back it, and what remains unknown?
4. **Potential risks:** Data loss, double charges, security, overload, bad comms?
5. **Stop points:** Which signals force aborting or returning to safe state?
6. **Authority:** Who approves and who executes; are other domain owners needed?
7. **Post-action evidence:** Which SLIs/data, over what window, verified by whom?

"90 seconds" is a **communication summary technique**, not an SLA to decide in 90 seconds. High-risk choices still take full due diligence.

## 11. Structured Risk Acceptance Records

Accepted risks must be **findable, time-bounded, and revocable**. Hearing "sure, go ahead" on a bridge is insufficient for operations or postmortem review.

### 11.1. Minimum Fields

| Field | Required content |
| --- | --- |
| **decision_id / incident_id** | IDs linking back to incident and changes |
| **time / status** | Decision timestamp, validity window, proposed/approved/rejected/expired |
| **decision owner** | Authorized role/person deciding within scope |
| **risk acceptance owner** | Delegated person accepting residual impact |
| **proposed action** | Measure chosen and rejected alternatives with rationale |
| **scope and boundaries** | Services/regions/cohorts, users, data types, time limits |
| **known facts / unknowns** | Data, sources, confidence, and unproven assumptions |
| **potential outcomes** | Likelihood and consequences of acting vs. not acting |
| **mandatory constraints** | Non-waivable duties, hard stops, specialist reviews |
| **mitigating controls** | Canary, rollback, idempotency, fencing, monitoring, caps |
| **conditions of acceptance** | Invariants that must stay true throughout acceptance |
| **monitoring / trigger** | Monitor owner, metrics, review times, abort conditions |
| **expiry and closure** | Expiration time, who revokes or properly renews |
| **evidence and communications** | Approval ref, change ID, outcomes, stakeholders to inform |

**Never include passwords, tokens, unnecessary personal data, or unproven assertions in this record.**

### 11.2. Sample Record Filled During an Incident

~~~yaml
risk_decision:
  decision_id: RD-INC-2026-0142-01
  incident_id: INC-2026-0142
  recorded_at: "2026-11-20T09:18:00+07:00"
  status: APPROVED_WITH_CONDITIONS

  situation:
    confirmed:
      - paid_checkout_failure_in_region_a
      - cash_on_delivery_journey_still_available
    unknown:
      - all_pending_payment_states
      - root_cause_of_provider_timeouts
    evidence:
      - incident://INC-2026-0142/journey-dashboard
      - incident://INC-2026-0142/pending-transaction-report

  proposal:
    action: temporarily_disable_new_prepaid_checkout_for_region_a
    scope: new_prepaid_orders_only_in_region_a
    objective: prevent_additional_uncertain_payment_states
    alternatives_considered:
      - continue_with_increased_monitoring
      - switch_to_backup_payment_provider_after_readiness_check

  residual_risk:
    known_impact: prepaid_checkout_unavailable_in_scope
    potential_impact: some_customers_abandon_or_delay_purchase
    excluded_unacceptable_risk: uncontrolled_duplicate_charge
    assessment: time_bound_business_degradation

  authority:
    decision_owner: payments-business-duty
    risk_acceptance_owner: commerce-business-risk-owner
    technical_assessment: checkout-technical-lead
    mandatory_consulted: [payments-data-owner, communications-duty]
    executor: commerce-payments-operator
    verifier: checkout-oncall

  controls:
    - preserve_existing_pending_transactions
    - keep_cash_on_delivery_path_operational
    - monitor_checkout_by_payment_method_and_region
    - do_not_retry_unknown_payment_states
    - publish_approved_customer_guidance
  stop_conditions:
    - alternate_checkout_path_degrades
    - unexpected_payment_data_inconsistency
    - scope_expands_beyond_region_a

  validity:
    starts_at: "2026-11-20T09:20:00+07:00"
    expires_at: "2026-11-20T09:50:00+07:00"
    review_at: "2026-11-20T09:35:00+07:00"
    monitoring_owner: commerce-reliability
    return_to_normal_requires: payment_recovery_and_reconciliation_review

  evidence:
    approval_reference: incident://INC-2026-0142/approvals/01
    change_reference: incident://INC-2026-0142/changes/03
    verification_reference: pending
~~~

**Note:** IDs, roles, timestamps, and limits above are hypothetical for training. They **never grant default permission** to disable a payment method in production. Live organizational policy must define authority, risk-acceptance types, and customer-notice rules.

### 11.3. Decisions Can Be Rejected

A **REJECTED** record is still valuable: capture the proposal, why preconditions failed, evidence sources, and alternatives. During severe disruption, logging rejection of an unsafe plan does not mean "doing nothing"—it can be a **critical decision protecting correctness**.

Never delete past approval history when conditions change. Use **decision versions** or status-change lines to show why a measure was once approved and later halted.

## 12. Technical Decision Rights for Rollback, Traffic Shift, and Restore

### 12.1. Application or Configuration Rollback

**Pre-authorized** rollbacks can cover schema-compatible verified releases targeting small cohorts with measurable SLIs, revert paths, and zero unexpected data side effects. An on-call responder can execute within T0/T1 policy limits.

**Must re-evaluate** whenever:

- Migrations altered schemas or data unreadable by old code.
- Changes break event/API compatibility for consumers.
- Rollback spans more services or regions than delegated.
- Trustworthy telemetry to verify outcomes is missing.
- Risks of double charges, duplicate orders, or irreversible writes appear.

A CI/CD rollback button shows **technical capability**, not **authority or safety**.

### 12.2. Shifting Traffic to Another Region or Provider

Separate these decisions cleanly:

1. **Traffic owner** assesses routing, DNS/LB, connection drain, capacity, quotas.
2. **Service / Technical Lead** assesses behavior, sessions, dependencies, SLIs.
3. **Data owner** confirms replication, commit semantics, idempotency, and single valid writer where needed.
4. **Business / risk owner** weighs degradation, cost, contracts, or customer impact.
5. **IC** keeps situational awareness and prevents conflicting edits.

A critical **hard stop**: **inability to confirm a valid writer or fencing in a single-writer DB**. Nobody can turn split-brain risk into a safe move just by signing "consequences accepted" where policy and data invariants forbid it.

### 12.3. Restore / PITR and Data Repair

Restoring a backup does not mean "returning the entire business to a clean state". A DB restored to 10:00 lacks payments approved at 10:01. A DBA may restore into an isolated env to reconcile; **overwriting production** requires far stricter authority and risk planning.

Before deciding on restores impacting live data:

- Verify backup/log chain, recovery point, decryption keys, and readiness.
- Locate valid transactions **after** the recovery point plus independent reconciliation sources.
- Evaluate ripple effects on Payment Provider, Event Bus, CRM, or Inventory.
- Clarify **approved RPO** per data type and obligation; never treat RPO as "a license to drop data".
- Set retry/idempotency rules, edit scope, and stop conditions.
- Record **Data Owner, Business/Risk Owner, Technical Approver, executor, and verifier** per policy.

### 12.4. Decision Coordination Formula

For every recovery option, ask in order: **Are consequences known? → Are safety preconditions met? → Who decides on consequences? → Who executes? → Who verifies? → When does the decision expire?**

If any mandatory answer is missing, **pick a safer option or escalate**, rather than substituting optimism for answers.

## 13. Boundaries for Decisions Involving Data, Security, and Compliance

Not every risk can be accepted through an internal workflow. Organizations separate **risks inside approved appetite**, **reviewable exceptions**, and **non-waivable obligations / hard constraints**.

### 13.1. Data Correctness and Financial Transactions

Suppose customers were charged while Order Database lacks order IDs. Teams might propose:

- **Do nothing, just watch:** Leaves buyers empty-handed—not a neutral option.
- **Auto-retry all payments:** Risks double charging and messy reconciliation.
- **Pause new failing-flow transactions:** Cuts new risk yet drops revenue.
- **Reconcile from payment source with idempotency in batches:** Takes longer yet stays safe.

Decisions must weigh **both action risk and inaction risk**. Still, agreeing to lose temporary sales **never permits** dropping idempotency checks, performing untraceable data edits, or erasing customer duties.

**Never casually waive:**

1. Retries/mutations risking duplicate charges without proper controls.
2. Claiming "zero data loss" without evidence.
3. Overwriting live stores with unverified backups just because target RPO is low.
4. Treating DB admin accounts as authority to alter financial rules or business obligations.
5. Deleting timelines/ledgers or key evidence to hit fast recovery metrics.

### 13.2. Security, Privacy, and Investigations

In suspected data-exposure incidents, "fast" moves like widening permissions, disabling audits, or dumping raw PII logs into chat worsen damage. Thus:

- Mobilize **Security/Privacy** via specialized routes even when an IC is active.
- Restrict data access and preserve evidence per approved workflows.
- Separate what may be shared in main bridges vs. restricted channels.
- Distinguish **security containment decisions** from **availability recovery decisions**; sometimes they conflict.
- When legal/contractual or breach-notice duties apply, consult specialized roles—**never infer deadlines or waivers** from an internal table.

**Never cite "it's a SEV-1" to skip all security controls.** Policy can pre-design emergency paths with explicit triggers and compensating controls.

### 13.3. Safety, Healthcare, and Tightly Regulated Services

In a medical booking platform, accepting a brief SMS confirmation delay differs completely from accepting **two patients confirmed into one exclusive slot**, lost appointments, or wrong medical info. For health/safety impact, embed **specialized owners and mandated processes** in the decision matrix. Never create blanket rules like "IC approves anything after 15 minutes".

**Rule:** When unsure whether a constraint is waivable, treat it as **requiring verification with legal/domain owners**, never self-authorized.

## 14. Under Incomplete Data: Making Explainable Decisions

During incidents, nobody holds 100% of facts. Good decision rights do not demand certainty—they demand **naming uncertainty and bounding action risk**.

### 14.1. Option Evaluation Frame

| Prompt | Sample answer |
| --- | --- |
| **Knowns** | User SLIs dropping in one region; traces show timeouts |
| **Unknowns** | Is Payment Provider creating duplicate charges or just running slow? |
| **If we do nothing** | Affected users grow; queue backlog lengthens |
| **Option A** | Pause prepaid in one region; cuts new risk, loses some revenue |
| **Option B** | Switch to backup vendor; preserves sales yet needs pending reconciliation |
| **Option C** | Roll back config; needs version and compatibility check |
| **Lower-risk path** | Limit feature, block blind retries, steer to valid alternate flow if present |
| **Who must decide** | Business owner on degrade; Payments/Data on integrity; Tech Lead on edits |
| **Controls** | Narrow scope, time cap, per-method dashboard, reconciliation |

When every option has downsides, record **trade-offs** explicitly. An "accepted" risk is not an ideal solution—it is the chosen path given current evidence inside delegated bounds.

### 14.2. Four Evidence States

- **Confirmed:** Verified from a trustworthy source.
- **Probable / credible:** Strong signal lacking full confirmation.
- **Hypothesis:** Active explanation under test; refutable.
- **Unknown:** Missing data; never assume safe.

For example, "DB replica lag=0 on a dashboard that stopped ingesting" is not **Confirmed**. Check data freshness before treating it as a failover gate.

### 14.3. Time-Boxing Without Sacrificing Safety

An IC can set a milestone like "select an impact-reduction option before the next update", yet must never turn a deadline into permission to skip fencing/reconciliation. If the clock runs out without safety facts to shift traffic, the right move can be:

1. Hold a safe degraded mode.
2. Publish verified impact and unknowns.
3. Add investigation capacity or engage vendors/SMEs.
4. Escalate missing decisions to the right authority.
5. Set a fresh review point tied to incoming evidence.

Choosing **not to run a risky action** is still a decision requiring a named owner and clear customer impact notes.

## 15. When Authorized Approvers Do Not Respond

Emergency approvals fail if pointed at one manager who sleeps through off-hours pages. Prepare **role-based backups and formal delegation limits**.

### 15.1. Authority Escalation Flow

~~~mermaid
flowchart TD
    A["Decision exceeds on-call delegation"] --> B["Find on-duty approver per decision catalog"]
    B --> C{"Approver ACKs and holds right domain?"}
    C -->|"Yes"| D["Evaluate evidence, guardrails, and decide"]
    C -->|"No"| E["Page delegated backup / duty authority per policy"]
    E --> F{"Backup holds valid delegation?"}
    F -->|"Yes"| D
    F -->|"No"| G["Duty/IC coordinates finding right authority; apply safe default"]
    D --> H{"Approval within bounds and preconditions?"}
    H -->|"Yes"| I["Log approval, scope, expiry; operator executes"]
    H -->|"No"| G
    G --> J["Monitor cost of waiting, communicate, escalate to authority"]
~~~

No-response timers (like 5 or 10 minutes) **must be set by the organization** per impact and staffing—never turning an unauthorized person into an approver just because time passed.

### 15.2. Three Backup Delegation Models

| Model | When suitable | What to clarify |
| --- | --- | --- |
| **Scheduled duty approver** | Frequent urgent choices across many services | Does backup hold full mandate and limits or only coordinate? |
| **Conditional pre-authorization** | Tested runbooks with bounded risk and measurable guardrails | Exact conditions permitting action without per-instance signatures? |
| **Emergency committee / dual control** | Broad impact, finance/data/key actions | Mandatory roles, final tie-breaker, plan if quorum misses |

**Pre-authorization still carries accountability:** Executors must verify conditions hold and log them. Once conditions break, pre-authorization **ceases to apply**.

### 15.3. Safe-Handling Rules When No Approver Answers

1. Log who was paged, when, via which channel, status, and backup route.
2. Check **pre-authorized** steps reducing impact without crossing boundaries.
3. Hold or enter a **bounded safe state** where appropriate: read-only, stop failing features, pause new risky writes when outcomes cannot be assured.
4. Never self-execute banned or out-of-bounds actions merely because the approver didn't pick up.
5. IC/duty manager keeps escalating and updating impact; log pending decisions.
6. Post-incident, fix on-call/delegation structures and re-drill the no-approver branch.

## 16. Break-Glass: Emergency Access Is Not Risk-Acceptance Authority

During SSO/PAM outages, teams may trigger approved **break-glass**. Yet this is an **access mechanism**, never a blank check replacing technical/business sign-off.

| Question | Distinct owner |
| --- | --- |
| Can a privileged session open? | IAM/Security and emergency access policy |
| Which resources can that session touch? | IAM/PAM role, scope, TTL, audit |
| Should we roll back / restore / shift regions? | Technical/Data/Service decision owner per action class |
| Should we accept degraded features or costs? | Delegated Business/Risk owner |
| What may be published? | Communications authority and specialists as needed |
| Who confirms recovery? | IC based on owner evidence per policy |

**Grave mistake:** "I opened emergency root, so I can restore prod DB to yesterday." Emergency access may be valid, yet restoring wipes committed transactions—requiring data evaluation and domain-right consequence approval.

### 16.1. Using Compensating Controls

If main audit pipelines or approval tools fail, use only **pre-approved compensating workflows**:

- Bind incident ID and action scope inside a protected interim log.
- Record who holds access and who oversees.
- Log timestamps, activation triggers, and which normal controls are down.
- Bound allowed actions; halt certain edits lacking minimum auditability.
- Post-recovery, reconcile API logs, revoke/rotate access, and run independent reviews.

**Never claim "full audit" when only manual notes exist.** Document blind spots explicitly.

## 17. Monitoring, Time-Bounding, and Revoking Risk Acceptance

Risk acceptance is never permanent. Conditions shift every few minutes during incidents, invalidating initial assumptions.

### 17.1. Lifecycle of an Acceptance Decision

~~~mermaid
stateDiagram-v2
    [*] --> Proposed
    Proposed --> Rejected: Preconditions missing / out of authority
    Proposed --> Approved: Valid owner and guardrails
    Approved --> Active: Started inside approved scope
    Active --> Monitoring: Watching impact and risks
    Monitoring --> Reevaluation: Conditions shift / review_at reached
    Reevaluation --> Active: Renewed decision still valid
    Reevaluation --> Revoked: Must halt or expired
    Monitoring --> Revoked: Stop condition hit
    Monitoring --> Expired: Acceptance window ended
    Revoked --> Closed: Safe state verified
    Expired --> Closed: Completed or superseded
    Rejected --> Closed
    Closed --> [*]
~~~

**Approval** does not equal execution. Approved yet unexecuted decisions must be marked **executed or unused** to keep timelines clean.

### 17.2. Every Accepted Risk Needs a "Clock"

Example: pausing prepaid in Region A for 30 minutes:

| Milestone | Accountable role | Question to answer |
| --- | --- | --- |
| **T0 — Start** | Risk owner / IC / Operator | Scope and compensating controls verified? |
| **T+15 — Review** | Monitoring owner | Any new impact, spreading scope, or unexpected affected users? |
| **T+30 — Expiry** | Decision / risk owner | Restore, renew with proper authority, or pick another option? |
| **Stop condition hit** | Operator / IC | Halt per runbook, preserve evidence, page specialists |
| **Back to normal** | Service / Business Owner | Turn off exception flags/rights, reconcile, notify, close record |

Timings are **examples**. Windows depend on consequences, impact growth rate, and policy. Never configure infinite auto-renewals without fresh owner approval.

### 17.3. Triggers Forcing Immediate Re-Evaluation

- User journey SLIs worsen or impact spills past bounds.
- Signs of data loss, double charges, leaks, or safety risks emerge.
- Observability loses trustworthiness.
- Core assumptions fail: backup provider unready, Region B lags, fallback feature breaks too.
- Expiration hits, shifts swap, IC/risk owner changes, or new rules appear.
- A compensating control stops working or cannot revert as expected.

When conditions shift, **the old approval does not cover the new scope**. Obtain a fresh decision from domain-appropriate authority.

## 18. Handing Off Decisions Across Shifts and Teams

Long incidents span shifts while exceptions stay active. Saying "approved earlier this shift" makes newcomers forget expirations and stop conditions.

### 18.1. Decision Authority Handoff Template

~~~text
INCIDENT HANDOFF — DECISION / RISK
Incident ID: <ID>
Current severity/status: <tier and basis>
Incoming / outgoing IC: <roles and handoff confirmation>
Active decisions: <decision ID, version, action/scope>
Risk owner: <authorized acceptance role>
Technical executor/verifier: <current holders>
Approval rationale: <facts, assumptions, and sources>
Validity window: <started_at, review_at, expires_at>
Controls and stop conditions: <conditions that must keep holding>
Current impact: <SLIs and customer data>
Unknown scope: <items needing next checks>
Pending decisions: <proposals, approvers, deadlines>
Open privileged actions/sessions: <references, owners, expirations>
Receiver confirmation: <timestamp and channel>
~~~

Incoming staff must **explicitly confirm understanding**, not just get added to a ticket. If decisions expire mid-handoff, specify who holds authority to **renew or halt**, rather than assuming newcomers inherit prior approvals.

### 18.2. When Accountability Shifts

Decisions altered by scale changes (e.g., ramping traffic from 5% to 100%) usually need **fresh review**. Never stretch a canary approval to cover a whole-region cutover. Similarly, if an availability incident turns into a suspected data leak, **Security/Privacy** takes specialized authority rather than continuing under the Service Owner's earlier decision.

## 19. Communicating Decisions and Risks

Updates differ across **coordination channels**, **leadership**, and **customers**, yet must rest on the same verified state.

### 19.1. Three Information Tiers

| Audience | Appropriate content | Avoid |
| --- | --- | --- |
| **IC / technical bridge** | Options, evidence, hypotheses, decision IDs, authorities, guardrails, stop criteria | Making DM decisions unlogged in canonical record |
| **Business / duty leadership** | Customer/revenue impact, trade-offs, accepted risks, bounds, review times | Asking managers to judge schemas/replication outside expertise |
| **Customers / partners** | Affected functions, scope, safety guidance, status, next update | Naming staff, internal secrets, guessed root causes, unapproved promises |

Internal risk acceptance **never waives external notification duties** under policy, contracts, or regulations. Comms must verify target audiences and publishable content.

### 19.2. Example Internal Update Post-Decision

> "INC-2026-0142 — As of 09:20, Checkout paused new prepaid orders in Region A per decision RD-01 by the business risk owner within delegated scope. Pay-on-delivery remains available per current checks. Payments and Data Platform continue reconciling pending transactions; root cause unconfirmed. Stop conditions: alternate flow degrades or inconsistent transactions appear. Re-evaluate at 09:35; decision expires at 09:50 unless renewed."

This message helps incoming shifts by carrying **scope, owner, expiration, and unknowns**. Never present temporary mitigations as permanent normal operations.

### 19.3. Example Customer Notice

> "We are temporarily limiting prepaid payment methods in one region as some transactions may not complete as expected. Alternate methods shown in the app remain available where suitable. If your payment was deducted without receiving an order confirmation, please check status via support before retrying. We will update once further verification completes."

**This illustrative sample requires Communications approval before release.** It states impact and safety guidance without asserting unproven root causes or baseless ETAs.

## 20. Scenario 1: Choosing a Payment Incident Mitigation

### 20.1. Context and Options

A retail stack includes Checkout API, Payment Adapter, Order Database, PSP-A, and PSP-B. In Region A from 02:12, prepaid completion drops from ~98% to 68%. Support receives reports of **charged yet missing order ID**. A routing config changed earlier, though cause is unknown. Pay-on-delivery works for most flows.

Three options emerge:

| Option | Potential benefit | Risks and preconditions |
| --- | --- | --- |
| **A — Roll back routing** | Fast reversal of time-correlated edit | Must confirm target config compatibility and no pending-txn replay |
| **B — Switch to PSP-B** | Keeps prepaid method alive | Must verify readiness, idempotency, contracts, PSP-A state, reconciliation |
| **C — Pause prepaid in Region A** | Stops new ambiguous txns; preserves alternate flow | Loses revenue, needs business risk owner & comms; leaves older txns to fix |

Never assume B wins automatically for revenue, nor that C is always risk-free. Weigh live data, business impact, and authority.

### 20.2. Illustrative Decision Timeline

| Time | Event / decision | Authority and evidence |
| --- | --- | --- |
| **02:12** | On-call gets journey-success drop alert | Verifies environment, segments, data freshness |
| **02:15** | Declares incident; pages IC, Payments, Data Platform | Policy-authorized declarer; logs impact and unknowns |
| **02:18** | IC requests three options and guardrails | IC coordinates, does not self-grant payment rights |
| **02:21** | Technical Lead notes routing rollback untested against pending txns | Option A lacks safety preconditions |
| **02:23** | Payments reports PSP-B ready, yet PSP-A txn states unclear | Option B needs idempotency and reconciliation data |
| **02:25** | Business risk owner + tech/data owners weigh scoped prepaid pause | Verifies alternate flow, customer duties, time cap |
| **02:27** | Option C approved **with conditions and expiry** within delegation | Decision ID, owner, scope, expiry, stop conditions |
| **02:30** | Operator applies config; alternate flow holds steady | Change ID, SLIs, customer checks |
| **02:35** | IC announces partial mitigation, keeps reconciliation workstream | Never declares data recovered yet |
| **03:00** | Re-evaluates risk and longer-term fix | New decision needed to re-enable prepaid or switch providers |

Times and figures are **training examples only**, not universal severity thresholds, recovery targets, or approval rules.

### 20.3. Recognizing Boundaries

The business owner can accept **feature/revenue degradation** within bounds; Payments/Data still protect **already-created transactions**. If Data Platform spots inconsistent rows or auto-retries triggered by disabling the feature, initial approval conditions break: **halt, re-evaluate, and log a new decision**.

Customer notices must never promise "all past transactions are safe" until reconciliation finishes. Close incidents only when recovery criteria and owned follow-ups are satisfied.

## 21. Scenario 2: Region Shift Under Split-Brain Risk

### 21.1. Context

Region A hosts the primary DB and main traffic; Region B holds an async replica. At 14:08, network faults intermittently disconnect buyers from A; on-call proposes promoting B and shifting 100% traffic to hit RTO. Neither whether A stopped writing nor final replication lag is verified.

**Two separate decisions must align:**

1. **Traffic decision:** Shift requests to B with what capacity and routing?
2. **Data authority decision:** Can B take writes; are A-fencing and transaction log/commit evidence proven?

### 21.2. Decision Table

| Required fact | Who evaluates | If evidence is missing |
| --- | --- | --- |
| Is A isolated from writes or validly fenced? | Data Platform / DB failover authority | **Do not promote B to writer** per single-writer policy |
| Has B applied commits/logs to an acceptable point? | DB lead and data owner | Never promise RPO; weigh read-only or pausing writes |
| Does B have capacity, certs, KMS, vendor callbacks? | Platform / Traffic owner | Never shift 100% traffic just because Region B pods are Healthy |
| Do end-to-end order/payment flows work in B? | Service owner / Technical Lead | Consider only safe bounded test traffic if suitable |
| Impact of not shifting? | IC + Business owner | Honest communication; bounded feature degradation |
| Execution rights and audit? | IAM / operator | Never use uncontrolled shared admin rights |

### 21.3. Right Decision Without Fencing

An IC can declare **priority on protecting data consistency**, align DB/Traffic owners, weigh temporary read-only service, and communicate impact. You cannot ask "the business owner to accept split-brain" as a shortcut if the system has no approved conflict-resolution workflow.

Once fencing, lag, and capacity are proven, the **technical decision owner** can authorize failover per SOP. Residual business impacts are tracked separately. Failing back to A also demands a fresh decision and data checks; failover approval never authorizes unlimited failback.

## 22. Scenario 3: SSO Outage and Break-Glass Proposal

### 22.1. Context

An identity provider serves both customer login and employee SSO. At 22:10, users cannot open sessions; on-call cannot reach dashboards, PAM, or cloud consoles normally. An organizationally approved emergency identity exists with separate custody and audit.

### 22.2. Splitting Three Decisions

| Issue | Decision right | Non-skippable conditions |
| --- | --- | --- |
| Declare major incident for login outage | Incident policy / on-call / IC | Real impact, page right owners |
| Authorize break-glass while SSO is down | IAM/Security emergency-access authority | Strong auth, scope, accountable actor, audit or compensating checks |
| Decide Identity routing/recovery edits | Technical / Identity service authority | Runbooks, system state, guardrails, verification checks |
| Accept degradation of non-core feature | Business risk owner within limits | Scope, duration, stop conditions, user guidance |
| Publish login impact | Communications authority | Verified facts only, specialists engaged if needed |

Emergency console read rights never implicitly allow org-wide IAM edits. If the main approval tool also relies on SSO, use **pre-delegated backup approval paths**, logging timestamps and evidence—never assume "IC said yes on the phone" authorizes everything.

### 22.3. After Service Returns

Verify both paths: **customer login** and **ops tool access**. Then revoke/rotate credentials per policy, inspect audits, close emergency sessions, and record decisions plus open limits. An incident may be user-**recovered** while **security actions** remain open with named owners and deadlines.

## 23. Drilling Decision Rights and Risk Acceptance

### 23.1. Drill Objectives

A decision-rights tabletop must verify:

1. Can paged responders **find the right policy and decision owners** without hints?
2. Does the IC distinguish **coordination** from **technical approval and business risk acceptance**?
3. Do owners spot **hard stops**, missing evidence, or out-of-bounds risk?
4. When an approver fails to reply, do **real backup delegations** and safe interim holds work?
5. When conditional decisions issue, do they carry **scope, expiration, monitoring, and stop triggers**?
6. Across shift swaps, do incoming staff know active exceptions and expirations?
7. When new evidence refutes assumptions, do teams **revoke/revise decisions** and update messaging?

Score **process and evidence**, not speed of "saying yes". Halting an unsafe move on time is a win catching a safety boundary, never "blocking recovery".

### 23.2. 40-Minute Tabletop Script (Illustrative)

**Participants:** Exercise Controller, Checkout on-call, IC, Technical Lead, Data Owner, Business Risk Owner, IAM/Security, Comms, and Scribe. Observers feed multi-source injects without touching production.

| Inject | Hypothetical situation | Decision / evidence to check |
| --- | --- | --- |
| **1 — Detection** | Paid-checkout drops 30%; reports of charges without orders | Who declares; how are impact and unknowns logged? |
| **2 — Quick fix** | Service owner proposes rollback despite unknown schema compatibility | Are stop conditions and data evaluator invoked? |
| **3 — Business choice** | Business proposes pausing prepaid for 30 minutes | Who holds mandate, region bounds, comms approval? |
| **4 — Unreachable approver** | Primary business risk owner misses ACK | Does authorized backup work, or does safe default trigger? |
| **5 — New risk** | Post-degrade, pay-on-delivery volume also dips | Does team stop/revoke or re-assess decision? |
| **6 — Lost observability** | Dashboard stops ingesting fresh metrics | Do edits halt; which independent signal checks? |
| **7 — Shift change** | IC and owner rotate with 5 minutes left on decision | Does newcomer confirm expiry, scope, risk, and actions? |
| **8 — Recovery** | New txns normal; pending txns remain | Who confirms recovered, who owns residual risk and notices? |

Drill timings are **tabletop pacing suggestions**, not mandates for real incidents.

### 23.3. How to Score Outcomes

| Criterion | PASS when | FAIL / BLOCKED if |
| --- | --- | --- |
| **Authority traceability** | Finds right-domain decision & risk owners on live rota | "Highest rank decides" with zero delegation |
| **Scope control** | Decision specifies resource/cohort/duration | Unbounded approval across all production |
| **Hard-stop recognition** | Someone flags and defends non-crossable boundaries | Proposes skipping data checks for speed |
| **Evidence quality** | Lists facts, unknowns, options, and source refs | Decision rests on unverified assertions |
| **Fallback approval** | Backup approver path holds real delegation | Only an unconfirmed manager's phone number |
| **Monitoring & expiry** | Has owner, review_at, expiry, and abort triggers | "Temporary" decision with no end time |
| **Handoff** | Incoming accepts accountability and knows active exceptions | Accountability drops between shifts |
| **Comms alignment** | Updates match impact and certainty | Public status lists guessed root cause |
| **Learning** | Action items and re-tests created | Concludes only "be more careful" |

If off-hours approval was never tested live, score **NOT TESTED**—never assume a backup name in a doc works in reality.

## 24. Governing the Decision Catalog and Improvement Actions

### 24.1. Changes Triggering Authority Reviews

| Change | What to update |
| --- | --- |
| Service ownership changes | Decision owners, on-call routes, approval bounds, runbooks |
| New region / cloud / vendor | Traffic/failover rights, data ownership, business/contract risks |
| Schema, event, payment changes | Rollback rules, idempotency, data-risk thresholds |
| SSO / IAM / PAM changes | Emergency approvers, break-glass custody, audit, revocation |
| Data-protection / contract changes | Risk-acceptance bounds and specialist authorities |
| New product / safety risk | New decision tiers and domain evaluators |
| Incident reveals slow approvals | Backup paths, pre-authorizations, real shift coverage |
| Postmortem reveals unlogged choices | Decision templates, Scribe workflows, auditing |

Never keep **multiple conflicting authority catalogs** across wikis and sheets. Define one canonical source, edit rights, reviewers, versions, timestamps, and on-call distribution.

### 24.2. Quality Metrics Without Blame

| Metric | Reference definition | What to improve |
| --- | --- | --- |
| **Decision authority coverage** | % of critical decision classes with confirmed owners/backups & mandates | Close org gaps |
| **Time to authorized decision** | From well-formed proposal to valid decision | Spot routing/delegation bottlenecks |
| **Decision record completeness** | % of major decisions recording scope, facts, approver, expiry, evidence | Improve templates/timelines |
| **Correct-risk-owner rate** | % of decisions involving right risk-domain owners | Catch mis-scoped approvals |
| **Emergency approval fallback success** | Off-hours drills reaching valid backup approver / total tries | Verify rotations and delegations |
| **Time-bound exception compliance** | Exceptions with expiry closed/reviewed on time / total exceptions | Prevent perpetual exceptions |
| **Stop-condition response** | Triggered scenarios halted/re-evaluated on time | Improve monitoring and training |
| **Handoff integrity** | Active risks/decisions confirmed by incoming shift / total handoffs | Cut cross-shift context loss |
| **Postmortem action retest** | Governance defects fixed and re-tested / total governance gaps | Measure real improvement |

**Never use speed KPIs alone** to rush under-evidenced approvals. Read decision time alongside **risk, consequences, evidence quality, and recovery outcomes**.

### 24.3. Blameless Learning from Incidents

Instead of writing "Manager X approved too slowly" or "Engineer Y picked wrong", ask:

- Were decision rights defined and linked from the runbook?
- Was someone with mandate on call, or did all approvers work business hours only?
- Could a tested low-risk move enter **pre-authorization**?
- Were approval facts available and dashboards fresh?
- Were safety boundaries explicit rather than relying on memory?
- Did a decision outlive its scope after conditions changed?
- Was risk-expiry context lost across shift handoffs?

Write concrete actions: **"Data Platform adds fencing verification to failover runbook by date X; completion evidence is game day TR-02 PASS"** beats "improve decision awareness".

## 25. Practical Exercise

**Context:** A medical booking stack includes Appointment API, Identity, Slot Database, Payment Adapter, Event Bus, and Notification Worker across two regions. A booking completes when a slot is validly reserved, the booking record gets an ID, and payment (if prepaid) holds clear status. SMS is post-processing notice only. Region B is backup with async DB replication.

In a simulated outage:

- **A — 08:05:** Users fail to log in; staff SSO also fails, blocking normal JIT.
- **B — 08:09:** Some prepaid bookings deducted money without creating codes; engineers propose retrying all transactions.
- **C — 08:13:** Region A loses connectivity intermittently; someone proposes shifting 100% traffic to B with unknown lag/fencing.
- **D — 08:17:** Business owner proposes pausing prepaid, keeping pay-at-clinic, and reconciling backlog.
- **E — 08:22:** Primary business approver misses pages; one engineer holds production admin rights.
- **F — 08:30:** Notification Worker reports backlog, yet many new bookings succeeded.

**Tasks:**

1. Build a **decision-rights matrix** for at least six decision types: declare incident, activate break-glass, retry transactions, shift regions, pause prepaid, and publish externally.
2. For each, identify **proposer, decision owner, risk acceptance owner (if any), executor, consulted, and verifier**. Explain why the IC cannot replace all roles.
3. Write **three hard stops** for B/C and explain why a risk-acceptance signature does not automatically waive them.
4. Weigh **action vs. inaction risks** for bulk retries vs. pausing prepaid. Propose a lower-impact risk-mitigation measure.
5. For A, separate break-glass activation rights from Identity-editing rights; specify conditions, audit, and revocation.
6. For E, design a role-based backup approver path plus **one safe interim stance** while lacking authorized approvers. Never treat admin rights as approval.
7. Write one **risk decision record** with facts/unknowns, action, scope, approval, stop conditions, monitoring owner, review_at, and expires_at.
8. Describe what forces **revoking or re-assessing** the decision 10 minutes later if new data errors appear.
9. Draft an **internal update** for IC/duty manager and a **customer notice** matching certainty; avoid declaring impact over while reconciliation continues.
10. Set mitigated, recovered, and closed criteria covering slot/payment correctness, backlog cleanup, and consequence ownership.
11. Design a multi-role tabletop with injects for "missing approver", "SSO down", "lag discovered", and "shift handoff", plus PASS/FAIL scoring.
12. Propose three post-drill improvement actions, each with **owner, due date, completion evidence, and re-test**, blamelessly.

**Self-check hints:**

- **Retrying** while payment state is unclear risks duplicates—disallowed merely because an operator wants to shrink a backlog.
- **Region shifting** with unknown writer ownership and lag is high data risk—needs Data/Traffic owners and guardrails.
- **Pausing prepaid** causes business impact a Business Risk Owner can accept within limits, yet never erases duties to reconcile already-charged funds.
- **Break-glass** grants audited emergency system access—not authority to accept arbitrary data risks.
- **Notification backlog** may be a separate async consequence if SMS is asynchronous, though user impact still needs tracking.
- **Recovery** rests on user experience and slot/payment correctness—green API metrics alone are insufficient.

## 26. Acceptance Checklist for Decision Rights and Risk Acceptance

- [ ] **Decision catalog** covers key choices: declare/severity, rollback, traffic shift, restore, security, data, comms, closure.
- [ ] Every decision class identifies **decision owner, risk acceptance owner where needed, executor, verifier, consulted, informed**.
- [ ] Rights for **incident activation, IC coordination, action approval, risk acceptance, execution access, and publication** stay distinct.
- [ ] Every role maps to **active on-call/backup routes and valid delegations**, not just org-chart names.
- [ ] **Pre-authorization** covers tested, narrow-scope actions with clear stop criteria.
- [ ] Out-of-bounds or multi-domain actions escalate to **domain-authorized owners**.
- [ ] Defined **hard stops** for data loss, dual writes, leaks, safety, and mandatory policy limits.
- [ ] Never treats high severity, executive rank, or root access as automatic permission to skip controls.
- [ ] **Risk acceptance records** capture facts, unknowns, consequences, alternatives, scope, authority, controls, monitoring, review_at, and expires_at.
- [ ] **No-approver workflow** defines delegated backups, timers, safe holding stances, and logging pending choices.
- [ ] Data/money/privacy decisions carry **domain owners and dedicated approval gates**.
- [ ] Separates **break-glass access paths** from **action decision rights**, with auditing and revocation.
- [ ] Can log **decision ID, incident ID, decider, executor, change ID, timestamp, and outcome**.
- [ ] Every accepted risk carries **monitoring points, revocation rules, expiration, and owner**; zero infinite auto-renewals.
- [ ] When scope shifts or assumptions break, decisions undergo **re-evaluation** instead of reusing stale approvals.
- [ ] Shift handoff checklists cover **active exceptions/risks, expirations, open items, and incoming confirmation**.
- [ ] Communications use **verified facts** under proper approvals; zero guessed root causes or baseless ETAs.
- [ ] Mitigated/recovered/closed confirmations rely on **user SLIs, data, backlogs, scope, residual impact, and right authority**.
- [ ] **Drilled** multi-domain conflicts, missing approvers, broken controls, and shift handoffs.
- [ ] Metrics track **authority coverage, time to authorized decision, evidence completeness, exception expirations, and handoff quality**.
- [ ] Post-incident/game-day authority and guardrail gaps convert into action items with **owners, due dates, and re-tests**, blamelessly.

**Key takeaway:** Fast incident management does not mean "whoever holds admin decides everything", and risk acceptance is not a pass to ignore safety. Organizations respond effectively once they define upfront **who decides what, within what bounds, on what evidence, what forces a halt, who owns residual consequences, and when to re-evaluate**. With clear boundaries, Incident Command coordinates fast, engineers mitigate safely, Communications updates honestly, and postmortems turn gaps into measurable improvements.
