# Compliance does not replace threat modeling

## 1. What does passing compliance mean for security?

A system can have access policies, data encryption, logging, and backups, yet still let users alter a transaction's amount after it was approved. All those controls hold value; the flaw sits in a business behavior never fully specified and verified.

In security requirements engineering, answer two sets of questions simultaneously:

- **Compliance:** Which obligations and criteria apply? Has the system or organization satisfied them within the assessed scope? What evidence supports that conclusion?
- **Threat modeling:** Given this specific architecture, data, business flows, and actors, what could cause harm? Where might attackers cross trust boundaries or abuse features? What requirements are needed to prevent, detect, or recover?

Both question sets relate yet are not identical. Passing a compliance assessment does not prove all attack scenarios were identified. A strong threat model also does not prove the system implemented things right or fulfilled all applicable obligations.

The goal is turning both obligations and risks into concrete security requirements with owners, architectural links, and verification criteria. This avoids sweeping claims like "passed audit so zero risk remains."

After this lesson, learners can:

- Distinguish the conclusion scope of compliance assessments versus threat modeling.
- Recognize domain-specific risks that generic checklists leave unspecified.
- Turn abuse scenarios into authentication, authorization, data protection, logging, or recovery requirements.
- Link obligations, threats, controls, and evidence across the development life cycle.
- Address gaps without using risk acceptance to drop mandatory obligations unilaterally.

## 2. Three concepts to keep distinct

### 2.1. Compliance: satisfying applicable obligations and criteria

Compliance is fulfilling obligations or criteria determined applicable to an organization, system, or activity. Sources include regulations, contracts, internal policies, or frameworks the organization committed to follow.

Before concluding "compliant," know:

- Confirmed requirement source and interpretation.
- In-scope systems, data, processes, and parties.
- Assessed instant or timeframe.
- Criteria, methods, and evidence used.
- Exceptions, findings, and conclusion limits.

Do not equate an internal self-check table, an assessment, and a certification. Each carries distinct basis, scope, and value. When citing a result, state accurately what that result actually confirmed.

### 2.2. Threat modeling: analyzing how a system can be harmed

Threat modeling is a structured activity analyzing:

1. What the system must protect.
2. How the system operates.
3. Who or what can cause harmful outcomes.
4. Potential attack paths, fault conditions, and abuse behaviors.
5. Treatments, derived requirements, and residual risk.

Threat models must anchor to the concrete system. "Risk of unauthorized access" is only a generic phrase. "A tenant B manager can submit a tenant A ticket ID to the approval API because the service checks only the manager role" is a scenario driving requirement and test changes.

Models must also test assumptions: service identities can be abused, messages arrive late or duplicated, and legitimate users can execute harmful sequences.

### 2.3. Implementation verification: checking whether the system obeys requirements

A document claiming "all operations are authorized server-side" does not prove every endpoint enforces it.

Implementation verification uses fitting activities—testing, code review, config inspection, operational observation—to assess requirements. It requires inputs from both applicable obligations and threat modeling.

| Lens | Primary question | Typical output | Limitation to remember |
| --- | --- | --- | --- |
| Compliance | Are applicable obligations and criteria met? | Obligation registry, control mappings, findings, scoped conclusions | Does not auto-cover every attack path or future change |
| Threat modeling | How can this specific system be harmed? | Assets, data flows, trust boundaries, threat scenarios, treatments | Does not prove code and configs execute right |
| Implementation verification | Does actual behavior meet requirements? | Contextualized test, review, config, observation outputs | Conclusions depend on version, environment, scope, check quality |

## 3. Why a checklist alone is not enough

### 3.1. General controls must become business-specific

"Have authorization" leaves undefined:

- Which tickets may a manager approve?
- Are permissions bounded by tenant, unit, monetary limit, or ticket state?
- Can a ticket creator self-approve?
- How do user permissions behave when handed off to background jobs?
- Does an approval decision stay valid if amount or recipient changes?

Checklists can demand access control and audit it rigorously. Yet the product team must still translate that demand into rules matching the business they are building.

Do not assume every compliance framework ignores risk analysis. An applicable obligation might already mandate risk assessment or secure design. Threat modeling then fulfills or supports that obligation rather than sitting outside compliance.

### 3.2. Isolated controls may fail to protect the full flow

Suppose the ingress API checks tenant properly, yet the queue worker trusts a caller-supplied tenant field. API access control fails to ensure the worker processes data properly.

Similarly:

- Transit channels are encrypted, yet the app serves data to the wrong user.
- Admins use strong authentication, yet an employee account abuses a legitimate feature.
- Audit logs exist, yet omit the approved content version.
- Backups exist, yet recovery replays an already-completed business operation.

Threat modeling examines components and controls across behavioral chains, especially wherever data crosses trust boundaries.

### 3.3. Evidence is bound in time and architecture

A report can support conclusions on configs at inspection time or operations across an assessed period. Never auto-extend that conclusion to all versions, environments, or future times.

Adding a download path, worker, provider, or role shifts the attack surface. Assess change impact and identify which obligations, threat models, requirements, and evidence need updates.

### 3.4. Never infer "no threats" from "no bugs found"

Zero findings in one check may stem from:

- Harm scenarios sitting outside tested scope.
- Test suites running happy paths only.
- Sample data failing to create conditions needed to observe bugs.
- Observation methods missing the behavior.
- Wrong architectural assumptions never reviewed.

State these limitations clearly instead of overstating assurance beyond what checks justify.

## 4. Combining obligations, risks, and requirements

Structure specifications across three linked layers:

| Layer | Content | Example |
| --- | --- | --- |
| Applicable obligations and criteria | What must be met plus scope and applicability basis | Approval actions must be traceable per approved internal policy |
| System risk analysis | How assets or business goals can be compromised | User edits amount after manager approval |
| Technical and verification requirements | Concrete behavior meeting obligations and addressing risk | Approvals bind to content versions; editing key fields invalidates prior approval |

One requirement can serve many obligations or threats. Conversely, one threat can require many coordinated requirements.

For example, preventing duplicate refund execution may simultaneously require:

- Stable business identifiers.
- State-transition controls.
- Suitably durable processing-result storage.
- Coordination mechanisms with providers.
- Reconciliation when external outcomes are unclear.
- Recovery procedures not re-triggering completed operations.

Adding just "have idempotency" without defining scope, retention, and failure behavior still leaves gaps.

When an obligation is confirmed mandatory, teams cannot drop it unilaterally because they rated attack likelihood low. If an obligation or interpretation mismatches architecture, escalate to proper authority to confirm scope, implementation, or allowed exceptions.

## 5. Example: multi-tenant refund approval system

### 5.1. Hypothetical architecture

A platform serves multiple enterprises, each enterprise being a tenant:

1. Staff create refund requests.
2. Managers review and approve within assigned scope.
3. Approval service enqueues the job.
4. Worker sends execution requests to an external provider.
5. System receives result callbacks and updates status.
6. Data, decisions, and history are stored for operations and recovery.

The diagram shows main flows only:

```mermaid
flowchart LR
    subgraph Client["User-side zone"]
        E["Staff"]
        M["Manager"]
    end

    subgraph App["Application service zone"]
        API["API and permission check"]
        APPROVAL["Approval service"]
        Q["Queue"]
        W["Processing worker"]
        CB["Callback receiver"]
        DB[("Business data and state")]
    end

    P["External provider"]

    E --> API
    M --> API
    API --> APPROVAL
    APPROVAL --> DB
    APPROVAL --> Q
    Q --> W
    W --> P
    W --> DB
    P --> CB
    CB --> DB
```

The diagram omits full boundaries. Beyond browser–server and system–provider boundaries, inspect:

- Boundary between tenant A and tenant B.
- Boundary between creator and authorized approver.
- Boundary between user request and worker execution privileges.
- Boundary between inbound messages and trusted data.
- Boundary between backed-up state and real external state post-recovery.

Two services on one internal network still differ in privileges and trust. A tenant without dedicated infra still needs strict data and permission isolation.

### 5.2. Initial checklist

Suppose the team has evidence for these items:

| Checked item | Scoped result |
| --- | --- |
| Admin accounts use strong auth | Confirmed across sampled admin accounts |
| Staff and manager role model exists | Role config exists and basic cases tested |
| Stored data encrypted | Config confirmed for in-scope stores |
| Approval actions logged | Events observed in selected scenarios |
| Backups and restore tested | Data restored in one drill matching documented scope |

This is an illustrative list, not representative of all compliance assessments. Another assessment may require deeper scope.

These results hold value, yet by themselves neither answer whether approved tickets can be altered nor whether duplicate messages trigger double execution.

### 5.3. Scenarios clarified by threat modeling

| Threat ID | Actor and condition | Harmful action | Impact |
| --- | --- | --- | --- |
| T-01 | Valid tenant B manager knows tenant A ticket ID | Calls approval API with other tenant's ticket ID | Crosses tenant boundary |
| T-02 | Ticket creator also holds manager role | Self-approves where business forbids self-approval | Breaks separation of duties |
| T-03 | Creator can edit post-approval | Alters amount, currency, or recipient before worker reads | Executed content differs from approved content |
| T-04 | Message replayed or worker retries post-timeout | Same business op generates extra external request | Duplicate refund or inconsistent state |
| T-05 | Actor sends forged callback or replays old callback | Causes system to record false outcomes | Corrupted state and wrong follow-up decisions |
| T-06 | Log reader holds access beyond business need | Extracts sensitive data or integration secrets from logs | Info leak and raised abuse potential |
| T-07 | Restoring stale data while external side already executed | Worker resends op system thinks unexecuted | Duplicate effects post-recovery |

These scenarios cover both active attackers and fault conditions causing harm. Teams must decide which cases sit inside model scope versus related reliability analysis.

## 6. Turning threat scenarios into measurable requirements

Requirements below illustrate the hypothetical architecture. Real policies and criteria must be confirmed per concrete system.

### 6.1. SEC-APP-01: object and tenant permission checks

**Requirement:** Every ticket read, edit, and approval must be checked server-side against authenticated identity, permitted tenant, business permission, object relation, and current state. Caller-sent tenant fields must not grant access on their own.

**Verification:**

- Managers with right permissions approve in-scope tickets.
- Tenant B managers cannot read, edit, or approve tenant A tickets.
- Staff lacking approval rights are denied even via direct API calls.
- Upon denial, ticket state stays unchanged and responses leak no out-of-scope data.
- Alternate processing paths and background jobs apply relevant rules per specified model.

Checking a single `manager` role does not suffice to prove these conditions.

### 6.2. SEC-APP-02: blocking self-approval per business rules

**Requirement:** For ticket types forbidding self-approval, creators must not approve their own tickets, even if holding the manager role too. Enforce at approval state-transition points.

**Verification:** Create an account with both roles, create a ticket, and submit self-approval. System must deny, create no valid decision, and emit an appropriate denial event.

If delegation or exceptions exist, specify conditions, authorities, and logging clearly. Never assume all organizations share identical rules.

### 6.3. SEC-APP-03: binding approvals to executed content

**Requirement:** Approval decisions must bind to a specific version of critical fields, including tenant, amount, currency, and recipient. Modifying these fields creates a new unapproved version. Workers may execute only versions with valid, active approvals.

**Verification:**

1. Approve version V1 of a ticket.
2. Modify amount to create V2.
3. Confirm V2 lacks valid approval.
4. Trigger processing and inspect data sent to a simulated provider.
5. Test concurrent editing and execution too.

Outcomes must never execute V2 data under V1's approval. Systems also need clear rules on whether V1 cancels or remains executable when V2 forms.

The core point is binding decisions to consumed data. Setting just `approved = true` while reading mutable fields fails this requirement.

### 6.4. SEC-APP-04: handling duplicate messages and uncertain outcomes

**Requirement:** Each approved refund operation must carry a stable processing ID bound to tenant and business version. Within specified operational scope, duplicate messages or retries must not trigger extra external refund effects for the same op.

Must specify:

- How identical operations are recognized and deduplication retention durations.
- How concurrent execution by two workers is controlled.
- How provider deduplication features are used if present and their limits.
- How to handle requests sent when external execution outcome is unknown.
- How to reconcile before permitting retries from uncertain states.

**Verification:** Use a simulated provider to inject duplicate messages, run concurrent workers, and trigger timeouts after external intake. Reconcile business-effect counts, outbound IDs, and stored system state.

If the provider lacks mechanisms needed to assure desired behavior, design must expose limits and reconciliation plans. Never claim "exactly once" external effects simply because a queue has a deduplication toggle.

### 6.5. SEC-INT-01: verifying and binding result notifications

**Requirement:** Callback receivers may update state only from notifications with source verified per chosen integration mechanism, intact content, and matching a tracked operation. Notifications with wrong operation, wrong tenant, mismatched critical fields, or invalid state transitions must be denied or routed to specified anomaly workflows.

Re-receiving an already-processed valid notification must behave safely without creating extra effects or regressing state.

**Verification:** Test valid notifications, tampered payloads, failed source checks, nonexistent op IDs, mismatched data, duplicates, and out-of-order arrivals. Inspect both responses and post-processing data state.

Source verification is only one condition. A genuine provider notification can still mismatch current state or concurrent updates.

### 6.6. SEC-AUD-01: logging decisions useful for traceability

**Requirement:** Ticket creation, critical field edits, approvals, denials, and result processing must emit audit events with fields linking actor or service identity, tenant, ticket, version, action, outcome, and correlation ID.

Also specify read rights, write/edit protections, retention durations, and prohibited data fields.

**Verification:**

- Run allowed flows and scenarios T-01, T-03, T-04, T-05.
- Reconcile events against exact ticket versions and business outcomes.
- Confirm no integration secrets or out-of-policy sensitive data are logged.
- Test audit store access across specified roles.
- Test detection or handling when audit ingestion fails.

A log reading "approve succeeded" lacking object and version fails to identify what was actually approved.

### 6.7. SEC-DATA-01: limiting data by purpose and identity

**Requirement:** Each API and background component may receive or access only data fields needed for its authorized function. Copies, logs, and backups must enter corresponding data-protection policy scope.

**Verification:** Check response schemas, worker privileges, and copy storage spots against modeled data flows. Attempt accessing sensitive fields using identities lacking business need.

Encryption remains important within applicable scope. However, it does not replace checking whether legitimate identities receive too much data.

### 6.8. SEC-REC-01: recovery without re-triggering completed effects

**Requirement:** Post-restore, operations possibly processed externally yet unconfirmed in restored state must be flagged and reconciled before allowing re-submission. Systems must not auto-retry based solely on stale "unprocessed" status.

**Verification:**

1. Take a backup before an operation.
2. Have the simulated provider record operation completion.
3. Restore the backup and run designed recovery procedures.
4. Confirm uncertain-outcome operations enter pending reconciliation.
5. Confirm zero duplicate effects upon resuming processing.
6. Cross-check reconciliation outputs against post-recovery data and audit.

If requirements specify recovery time targets or acceptable data loss, define measurement markers and verify those bounds too. Meeting time targets alone does not prove post-recovery business state correctness.

## 7. Keeping traceability across both requirement sources

Avoid creating two disconnected requirement lists for compliance and threat modeling. One requirement catalog can keep links to both sources.

The table below uses hypothetical internal obligations for illustration:

| Obligation source or goal | Related threats | Concrete requirements | Accountable architectural points | Primary verification |
| --- | --- | --- | --- | --- |
| Only authorized roles approve | T-01, T-02 | SEC-APP-01, SEC-APP-02 | API, state-transition service | Object, tenant permissions and self-approval |
| Execute approved content only | T-03 | SEC-APP-03 | Version store, approval service, worker | Post-approval edits and concurrency |
| Prevent duplicate business effects | T-04 | SEC-APP-04 | Worker, state store, integration | Replays, timeouts, worker races |
| Handle external results properly | T-05 | SEC-INT-01 | Callback receiver, state transitions | Spoofed source, tampered payload, duplicates, out-of-order |
| Decisions are traceable | T-01 to T-05 | SEC-AUD-01 | Event sources and audit store | Linking actor, ticket, version, outcome |
| Data limited to need | T-06 and over-privileged reads | SEC-DATA-01 | API, worker, logs, stores | Data schemas, service identities, copies |
| Recovery preserves business accuracy | T-07 | SEC-REC-01 | Recovery and reconciliation procedures | Restore drill with external state differing from backup |

A link in a table is not proof a requirement is met. Track separate states such as:

- Requirement source identified.
- Specified and approved.
- Implemented.
- Verified on specific version and environment.
- Unmet, insufficient evidence, or managed exception.

That prevents mistaking "control exists in docs" for "control verified working."

If threat modeling uncovers a scenario lacking a matching current obligation, still create requirements from risk. Never drop scenarios merely because no checklist line matched.

Conversely, finding no obvious attack path is never grounds to drop a mandatory obligation automatically.

## 8. Applying across the development life cycle

### Step 1: Identify obligations and scope

Build a registry of applicable obligations and authoritative interpreters. State system scope, data, third parties, and relevant timeframes clearly.

Never assume a clause or certification covers an entire product automatically. When external dependencies sit outside an assessment's scope, preserve that boundary when using results.

### Step 2: Model flows and protection invariants

Describe assets, business actions, identities, data flows, and trust boundaries. For each critical flow, record what must always hold true.

Example invariants:

- Only authorized actors within approved scope approve.
- Executed content matches approved content.
- Retries never create extra business effects.
- Recovery never erases the ability to distinguish executed from unexecuted ops.

These invariants anchor goal discussions before picking tech.

### Step 3: Build harm scenarios and test assumptions

Examine at least architecture-relevant cases:

- Valid users abusing privileges or altering ID data.
- Requests crossing tenants or business states.
- Services holding broader privileges than initiators.
- Messages duplicated, altered, delayed, or reordered.
- External dependencies returning ambiguous results.
- Secrets or sensitive data entering logs, copies, or support tickets.
- Restores yielding states diverging from external systems.

Not every system needs the same list. Pick scenarios from real flows and record critical assumptions for later review.

### Step 4: Specify requirements and choose treatments

Each requirement clarifies targets, conditions, behavior, thresholds if any, and verification methods. Link to source obligations or threats, enforcement points, and owners.

Risk analysis guides prioritization and design choices. Mandatory obligations still require handling per applicable process; teams cannot treat them as optional.

When picking substitutes, check whether permitted and whether they protect the target objective. A "more secure" feature elsewhere rarely compensates for the exact gap under review.

### Step 5: Write acceptance criteria alongside design

For each requirement, define:

- Permitted cases and cases that must deny.
- Pre- and post-operation states.
- Behavior under changing data or concurrent requests.
- Behavior when dependencies fail, time out, or duplicate responses.
- Evidence to keep and test limitations.

Never wait until post-implementation to ask "how do we know this passed?" Unclear verification usually exposes ambiguity in requirements or design.

### Step 6: Verify and handle results

Run suitable verification, linking to version, config, and environment. Failed tests trigger findings and remediation; unrun tests stay unassessed.

If accepting risk, record authority, scope, rationale, duration, and review triggers. That decision never turns failed verification into passing.

### Step 7: Update on changes and operations

Example re-review triggers:

| Change or event | What to re-examine |
| --- | --- |
| Adding roles or delegation | Permission matrix, separation of duties, bypass paths |
| Adding tenants or changing tenant resolution | Data boundaries, IDs, object-level checks |
| Switching sync processing to queues | Worker privileges, message payloads, duplicates, reordering |
| Changing providers | Source checks, state contracts, deduplication, reconciliation |
| Changing backup or recovery flows | State correctness, data copies, post-restore handling |
| Incidents or new abuse techniques | Broken assumptions, missing requirements, detection capability |
| Changing applicable obligations | Scope, interpretation, controls, extra evidence needed |

Not every minor tweak requires rebuilding the whole model. Assess impact and update affected parts proportionally to risk.

## 9. Handling gaps and conflicts

### 9.1. Checklist passes yet threat scenario remains unaddressed

For example, role checks pass yet scenario T-03 allows amount edits post-approval.

Appropriate actions:

1. Keep role-check results within their accurate scope.
2. Log a separate finding on decisions unbound to content.
3. Link finding to new or refined requirements.
4. Identify impact, owner, interim measures, and fix priority.
5. Re-verify post-fix, including relevant concurrency cases.
6. Check whether this gap alters any stated compliance conclusion.

You need not discard all old evidence. Correct interpretations whenever past conclusions overreached evidence scope.

### 9.2. Compliance and data-protection demands appear to clash

For example, one party demands full traceability while ops proposes logging entire request payloads.

First determine what info is genuinely needed to trace. Actor, action, target, version, and outcome often suffice without logging integration secrets or full sensitive payloads.

If conflicts remain, escalate to obligation leads and data owners to agree on fulfillment. Never drop logging unilaterally, nor assume "compliance" licenses collecting everything.

### 9.3. Provider holds certifications yet integration assumptions remain

A provider's assessment result aids vendor selection and dependency governance within confirmed scope. Yet engineering must still check:

- Does the integration use the exact in-scope features and configs?
- How are integration secrets protected and used?
- How are external notifications verified and mapped?
- Who owns timeouts or split states between both sides?
- Does the system handle limits of deduplication features?

Never stretch a third-party assessment into a guarantee for the whole integration.

## 10. Responsibilities must have owners

| Role or duty | Primary contribution |
| --- | --- |
| Business owner | Defines impact, approval rules, and business invariants |
| Obligation lead | Confirms sources, scope, and interpretation of applicable rules |
| Architecture and development | Documents live flows, picks enforcement points, implements behavior |
| Security analyst | Helps build threat scenarios, challenge assumptions, evaluate treatments |
| Testing | Designs checks for allowed, forbidden, race, and error behaviors |
| Operations | Verifies effective configs, logging, service permissions, and recovery |
| Risk decision-maker | Decides within authority, manages exceptions and deadlines |

One person can cover multiple duties on small teams. Avoid leaving requirements ownerless or leaving unclear who holds authority to accept unmet gaps.

Technical analyses must give decision-makers enough detail on impacts and limits. "Certified" or "security reviewed" never substitutes for a concrete scoped decision.

## 11. Common flawed inferences

| Inference | Gap | Fix |
| --- | --- | --- |
| Encrypted so data is safe | Valid identities can still get out-of-scope data | Verify permissions, usage purpose, and copies |
| Roles exist so privilege escalation impossible | Missing tenant, object, relationship, and state checks | Specify permissions across all needed conditions |
| Strong auth prevents user abuse | Users can still abuse valid privileges | Analyze business chains and decision rules |
| Logs exist so everything is traceable | Missing fields, sources, or log protection | Specify events and test reconciliation |
| Backups restore so recovery is safe | State may diverge externally or replay effects | Drill business accuracy and reconciliation |
| Not on checklist so needs no handling | Specific risks omitted from requirements | Derive requirements from threats and prioritize by risk |
| Low risk so skip obligation | Lacks authority to alter mandatory requirements | Re-confirm scope or permitted alternatives |
| Threat model done so system passes | Implementation and configs unverified | Link requirements to real evidence |
| Many passing controls mean low risk | Controls vary in impact and scope | Evaluate open attack paths and residual risk |

Never convert "9 of 10 items pass" into "90% secure." One gap on a critical flow can outweigh many passing items combined.

## 12. Specification review checklist

Before treating a security requirement set as ready for implementation and acceptance, verify:

- [ ] Applicable obligations have sources, scope, and confirmers.
- [ ] Assets, sensitive data, and business goals needing protection are described.
- [ ] Real flows include workers, third parties, logs, backups, and recovery where relevant.
- [ ] Tenant boundaries, identities, roles, and trust levels are defined.
- [ ] Critical assumptions are reviewable and verifiable.
- [ ] Abuse scenarios examine both valid users and service privileges.
- [ ] Risk-derived requirements remain even without matching checklist rows.
- [ ] Mandatory obligations are never dropped solely via internal risk ratings.
- [ ] Every requirement clearly states behavior, conditions, enforcement points, and acceptance criteria.
- [ ] Verification covers forbidden, duplicate, concurrent, and error cases per architecture.
- [ ] Conclusions state version, environment, timestamp, and evidence limits.
- [ ] Gaps carry owners, decisions, deadlines, and re-review conditions.
- [ ] Update triggers exist when architecture, obligations, or threat scenarios change.
