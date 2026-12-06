# Communicating Recovery and Ongoing Follow-Up Work

## Learning Objectives

After completing this lesson, learners will be able to:

1. Distinguish mitigation, partial recovery, service recovery, stable recovery, resolution, and incident closure.
2. Define criteria and evidence required before announcing a service or journey has recovered.
3. Publish accurate recovery scope by component, region, client, tenant, and user journey; avoid saying "everything is normal" when only a subset is verified.
4. State clearly what work continues after service restoration, such as backlog drain, transaction reconciliation, data repair, partner callbacks, security reviews, or follow-ups.
5. Assign owners, status, impact level, and ETAs or next updates for every open workstream.
6. Draft recovery notices tailored to status pages, Customer Support, Account Management, merchants, enterprise customers, and partners.
7. Handle transitional states, partial recovery, stability monitoring, recurrence, rollbacks, and reopening incidents.
8. Synchronize messages, macros, help articles, account updates, and audit trails; retire old guidance on time.
9. Answer questions about remaining data, transactions, or backlog without speculating beyond evidence and authority.
10. Evaluate recovery notice quality and improve recovery criteria, runbooks, ownership, and blameless postmortems.

This lesson belongs to the **External Communications** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. The module builds incident management capabilities from detection, severity classification, and Incident Command organization through investigation, mitigation, and recovery verification; alongside emergency communications, blameless postmortems, runbook improvements, and response drills. This lesson focuses on **accurate recovery communication and transparent management of work continuing after services resume**.

> **Principle:** Declare recovery strictly for verified scope meeting criteria. Open follow-up items require separate statuses, owners, and update schedules. "Service recovered" does not mean "every impact is resolved" or "the incident is closed."

Incident IDs, service names, metrics, timestamps, statuses, and organizations in this lesson are **hypothetical training examples**. Do not treat them as SLAs, policies, or direct operational rules. Real recovery criteria, disclosure authority, and notification obligations depend on organizational policy, contracts, and service owners.

---

## 1. Why Must Recovery Notices Cover Both What Is Done and What Remains Open?

When services return, users need to know whether they can resume work. Yet incidents often leave unfinished tasks: transactions needing reconciliation, webhook backlogs, data checks, a subset of still-degraded tenants, or ongoing security reviews.

Saying merely "service recovered" leads recipients to assume all transactions processed, all data is complete, and zero risk remains. Keeping everything labeled "still disrupted" causes users to believe core workflows remain unusable even after primary journeys work again.

Good recovery messaging answers two questions:

- **What recovered?** Which part, where, for whom, backed by what evidence, and as of when?
- **What continues?** Which work stays open, does it affect users, who owns it, and when is the next update?

### 1.1. Avoiding Two Misleading Extremes

**Overbroad declaration:**

> "Checkout has fully recovered."

While Web works, Mobile still fails and transaction reconciliation remains incomplete.

**Holding outage status too long:**

> "Checkout remains disrupted."

While Web meets recovery criteria and only one partner's callback backlog remains.

Both mislead recipients. Phrasing must match each component and audience.

### 1.2. Recovery Is a Scoped State

Large services span multiple components, regions, clients, and user journeys that rarely recover simultaneously. Notices should clarify:
- Recovered components or journeys.
- Segments still affected.
- Segments lacking enough data to confirm.
- Open follow-up workstreams.
- Actions users should take or avoid.

### 1.3. Recovery Notices Are Operational Decisions

Announcing recovery drives users back into transactions, halts workarounds, increases load, triggers retries, and closes backup workflows. Therefore, it demands technical/business verification and proper disclosure authority—not just a closing line on the status page.

## 2. Distinguishing Incident Lifecycle States

Teams often treat "mitigated," "recovered," "resolved," and "closed" as synonyms. They describe distinct realities.

| State | Meaning | What cannot yet be inferred |
| --- | --- | --- |
| **Mitigation active** | Impact-reducing measure executed | Does not prove service recovered. |
| **Partial recovery** | A subset of scope met recovery criteria | Does not mean whole service or all tenants recovered. |
| **Service recovery** | Scoped journeys/services met recovery criteria | Backlog, reconciliation, or follow-up may remain. |
| **Stable recovery** | Criteria held across defined monitoring window | Does not mean all action items finished. |
| **Resolved** | Incident no longer causes service impact per criteria/policy | Post-incident workstreams may remain tracked separately. |
| **Incident closed** | Closure workflow complete per policy | Postmortems/action items may continue outside incident record. |
| **Follow-up complete** | Specific post-incident work met closure criteria | Does not erase historical impact. |

Exact labels and state transitions follow incident policy. Never invent Resolved or Closed definitions ad hoc.

### 2.1. Mitigation Is Not Recovery

A traffic shift might cut error rates while user journeys still fail. You may announce the mitigation was deployed, without declaring service recovery.

### 2.2. Partial Recovery Is Not Full Recovery

Web Checkout APAC passing end-to-end while Mobile Checkout still fails warrants announcing Web recovery in verified scope while Mobile remains actively handled.

### 2.3. Service Recovery Is Not Incident Closure

Services can operate normally while:
- Transaction reconciliation continues.
- Callback backlogs drain.
- Individual customer cases need resolution.
- Security investigations proceed.
- Root cause analysis and postmortems remain unfinished.
- Preventive action items stay open.

Never leave the status page stuck in outage just because a postmortem isn't written; nor close all workstreams simply because user journeys returned.

## 3. Defining Recovery Criteria Before Announcing

Never base recovery on one green dashboard or a deployer's word alone. Criteria must reflect real user usage.

### 3.1. Layers of Evidence

**Technical health**
- Error rate, latency, throughput, and saturation.
- Component and dependency health.
- Queue/backlog depth, retries, resource pressure.
- Deployment/rollback/failover state.

**User journey**
- Synthetic tests and end-to-end flows.
- Relevant clients, browsers, regions, and tenants.
- Journey completion rates.
- Real outcomes across representative user groups.

**Business correctness**
- Transaction and order states.
- Data accuracy.
- Settlement, reconciliation, and callback semantics.
- Business owner confirmation of required conditions.

**Operational stability**
- Service holds state across monitoring window.
- No critical alerts or regressions.
- On-call and support operating normally.
- Capacity sufficient for live traffic.

### 3.2. Recovery Criteria Must Be Concrete

Checkout might require:
- Scoped Web and Mobile end-to-end passing.
- Error rates/latency within service-policy bounds.
- Target regions/tenants verified appropriately.
- Unknown transactions flagged and routed to reconciliation.
- No duplicate-transaction spikes above policy limits.
- Payments owner confirming transaction handling.
- Policy-defined stability observation window met.

Never invent percentage thresholds, minute windows, or transaction bounds without service owner definition.

### 3.3. One Passing Test Is Not Enough

A passing synthetic proves one path, one test account, one region, at one moment. Check test coverage, inputs, limits, and untested journeys.

### 3.4. Record Who Confirmed Recovery

Every major criterion needs:
- Owner.
- Evidence source.
- Check timestamp.
- Scope.
- Result.
- Limitations.
- Confirming authority.

Comms builds messages from these confirmations—never translating raw dashboards into business conclusions itself.

## 4. Segmenting Recovery Scope

Clear updates specify exact bounds. Avoid blanket labels when segments sit in different states.

### 4.1. Scope Dimensions

- Service and component.
- Region/availability zone.
- Web, mobile, API, or integration.
- Tenant/customer segment.
- User journey and operation.
- Transaction or data object type.
- Impact start and end timestamps.
- Verified scope vs. unobserved scope.

### 4.2. Segmented Recovery Matrix

| Segment | Status | Evidence | Suitable message |
| --- | --- | --- | --- |
| Checkout Web APAC | Recovered | E2E and metrics meet criteria | Web Checkout recovered in tested scope. |
| Checkout Mobile APAC | Degraded | Synthetics still failing | Mobile remains under handling. |
| Partner Callback P1 | Backlog processing | Queue still draining | Callbacks continue processing; separate partner update. |
| Timed-out transactions | Reconciliation pending | Some outcomes unclear | Do not resubmit while state is undetermined. |
| EU tenant group | Not observed in current evidence | Insufficient coverage | Do not claim definitely unaffected. |

### 4.3. "No Impact Observed" Is Not "Unaffected"

When telemetry lacks coverage, tenant mappings are incomplete, or a region has no data, never claim that segment escaped impact. Say "not observed within current visibility" and note limits when readers need them.

### 4.4. Do Not Equate Component Health with Business Recovery

A healthy database does not guarantee order processing works. A live queue does not mean partners received callbacks. An API returning 200 might still leave business state pending. Tie recovery strictly to outcomes users rely on.

## 5. Ongoing Workstreams After Service Restoration

Post-recovery, multiple workstreams often continue. Categorize and assign owners rather than hiding everything under "still monitoring."

| Workstream | Example | What info is needed? |
| --- | --- | --- |
| **Backlog drain** | Queued callbacks or delayed jobs | Volume, drain rate, owner, ETA/checkpoint. |
| **Transaction reconciliation** | Timed-out transactions needing verification | Scope, lookup flow, user guidance, escalation. |
| **Data repair** | Missing or wrong records needing fixes | Data owner, approval, audit, validation. |
| **Partner follow-up** | Partners missing callbacks or needing replay | Partner scope, semantics, contacts, next update. |
| **Security investigation** | Investigating anomalous signals | Security owner, audience limits, notification policy. |
| **Customer case resolution** | Individual cases needing fixes | Support/Account owner, secure channel, expected follow-up. |
| **Root cause analysis** | Identifying causes and contributing factors | Incident/postmortem owner, timeline, review date. |
| **Preventive action** | Runbook, alert, capacity, or code updates | Action owner, due date, acceptance criteria. |

### 5.1. User-Impacting vs. Internal Follow-Ups

Separate:
- **Customer-impacting follow-up:** users still await transactions, data, callbacks, or support.
- **Operational follow-up:** postmortems, cleanup, alert tuning, code fixes, documentation.
- **Compliance/security follow-up:** dedicated procedures and disclosure authority.

Do not clutter the status page with every internal action item. When open work affects data or user actions, explain it clearly.

### 5.2. Every Workstream Needs Its Own Owner and Status

"Teams are monitoring" is not ownership. Every workstream needs at least:
- ID or reference.
- Target outcome.
- Scope.
- Owner and backup.
- Current state.
- Evidence.
- Dependencies/blockers.
- ETA or next checkpoint.
- Audiences needing updates.
- Closure criteria.

## 6. Deciding When to Transition Status to Resolved

`Resolved` sends a strong signal that users can resume normal operations. Base it strictly on policy and evidence.

### 6.1. Pre-Transition Questions

1. Do scoped user journeys meet recovery criteria?
2. Are still-failing segments stated separately or split by component?
3. Are there critical alerts or regressions?
4. Has the policy stability window elapsed?
5. Do transaction/data risks make user actions unsafe?
6. Must active workaround instructions be retired?
7. Does Support hold current macros and escalations?
8. Are there unfulfilled Account/partner follow-up commitments?
9. Do IC/service owners hold authority to transition status?
10. Should the incident remain in Monitoring instead of Resolved?

### 6.2. Monitoring Is a Transitional State

Post-mitigation or initial recovery, an observation period often follows where:
- Users can use the service again.
- Teams monitor metrics and user journeys.
- Some segments may stay degraded.
- On recurrence, incidents reopen or spawn linked incidents per policy.

Copy should state "service recovered in scope X and under monitoring" if that reflects reality.

### 6.3. Incident Closure and Follow-Up Closure Need Not Coincide

Incident records can close once service recovery and handoffs finish, while action items, customer cases, or reconciliation track in dedicated records with owners and due dates. Link them so accountability is never lost.

## 7. Workflow for Preparing Recovery Notifications

Recovery notices need a verification and alignment loop prior to release.

### 7.1. Eight-Step Workflow

1. **Collect:** pull latest SITREP, metrics, synthetics, transaction/data checks, and Support signals.
2. **Validate:** technical/business owners confirm scoped recovery criteria.
3. **Segment:** separate recovered, degraded, unknown, and follow-up tracks.
4. **Decide:** IC/service owners confirm state and transition authority.
5. **Draft:** Comms writes tailored updates and guidance per audience.
6. **Review/approve:** verify claims, ETAs, privacy, contracts, and customer actions.
7. **Publish/sync:** update status page, Support, Account, and partner/help channels.
8. **Verify/handoff:** confirm display, ACKs, owners, and schedules for remaining workstreams.

### 7.2. Flow Diagram

```mermaid
flowchart TD
    A["Collect current evidence"] --> B["Validate recovery criteria"]
    B --> C["Segment recovered / degraded / unknown"]
    C --> D["IC and service owner confirm state"]
    D --> E["Draft audience-specific recovery update"]
    E --> F["Review facts, scope, privacy, and guidance"]
    F --> G["Approve and publish"]
    G --> H["Verify status page, Support, and Account"]
    H --> I["Assign remaining workstreams"]
    I --> J["Track follow-up and next updates"]
```

### 7.3. Pre-Publish Freshness Check

If evidence aged, bridge conditions shifted, or a segment recurred, drafts break. Re-verify right before publishing:
- `as_of`
- Scope
- Recovery criteria
- State
- ETA/next update
- Workaround status
- Remaining workstreams
- Audience and approval

### 7.4. Do Not Wait for All Follow-Ups Before Announcing Service Recovery

Once service recovery is verified and remaining tasks can be described safely, timely recovery notices let users return to work. Separate follow-ups from service availability while maintaining owners and updates for affected groups.

## 8. Anatomy of a Good Recovery Notice

Clear copy states what recovered, appropriate verification context, what stays open, and what users should do.

### 8.1. Six Components

1. **What recovered:** which service/component/user journey.
2. **Scope and time:** region, client, tenant segment, and effective timestamp.
3. **Verification:** criteria or check types met at a publishable level.
4. **Remaining work:** backlog, reconciliation, partner follow-up, or still-affected segments.
5. **Customer guidance:** what to do, what to avoid, support channel.
6. **Next update:** next time/channel for open workstreams.

### 8.2. Template: Recovered with Ongoing Follow-Up

```text
[SERVICE RECOVERED — FOLLOW-UP CONTINUES]
Checkout Web in APAC has recovered within verified scope,
and end-to-end checks now meet service criteria.
Some transactions initiated during the disruption remain under
reconciliation; Checkout Mobile and Partner Callbacks are tracked
separately per previously announced status.
If your transaction is Pending or unclear, do not resubmit;
contact <secure-support-channel>.
We will provide progress updates on remaining work at <time/timezone>.
```

Use only once Web genuinely meets recovery criteria and open follow-ups are confirmed. Tailor segments to real state.

### 8.3. Template: Partial Recovery

```text
[PARTIAL RECOVERY]
Checkout Web in APAC has resumed operation within tested scope.
Checkout Mobile may still fail and teams continue handling it.
Some transactions with unclear outcomes remain under reconciliation.
Please do not resubmit Pending/Unknown transactions.
Next update: <time/timezone>.
```

### 8.4. Template: Resolved with Separate Follow-Up

```text
[INCIDENT RESOLVED — FOLLOW-UP OPEN]
The disruption affecting <service/journey> within <region/scope>
has met recovery criteria and transitioned to Resolved per workflow.
Certain post-incident activities, including <follow-up categories>,
remain tracked separately with dedicated owners and update channels.
If you have an unresolved individual case, please contact
<official support channel>.
```

Use only when incident policy permits Resolved with open follow-ups and wording never hides user impact.

## 9. Categorizing Open Post-Recovery Work

Avoid vague lines like "some issues are still being handled." Name exact workstreams and tell readers what they need to know.

### 9.1. Backlog Drain

State:
- Queue/job type.
- Whether new operations are affected.
- Whether draining runs automatically or manually.
- Affected partners/customers.
- ETA or next checkpoint.
- Do-not-retry/replay guidance unless owner-approved.

Omit internal backlog counts unless helpful and non-sensitive.

### 9.2. Transaction Reconciliation

State:
- Time window or scope of transactions under check.
- Whether users must act.
- Where to look up status.
- When not to resubmit requests.
- Support/Payments owner.
- Progress update milestone.

Never declare all transactions succeeded or failed prior to results.

### 9.3. Data Repair

Clarify user data impacts while skipping unnecessary internals. Require data owner, approved method, validation, and audit. Never ask users to edit records themselves or post sensitive files publicly.

### 9.4. Partner Follow-Up

Partners may need:
- Which endpoints/services recovered.
- Remaining callback/event backlog.
- Replay/retry semantics.
- Ordering/idempotency rules.
- Partner-specific impact.
- Owner and next update.

Never tell partners integrations are normal until callbacks are verified.

### 9.5. Security/Compliance Follow-Up

Service availability may recover while Security/Privacy/Legal reviews continue. Availability updates never replace specialist notifications. Route via designated owners and workflows; never state security conclusions without authority.

### 9.6. Root Cause and Preventive Actions

RCA, postmortems, alert tuning, runbook updates, and code fixes often continue post-recovery. Mention only at appropriate levels so users never mistake ongoing engineering cleanup for an active outage.

## 10. ETAs, Next Updates, and Owners for Open Work

Remaining tasks carry separate timelines post-recovery. Never reuse service recovery ETAs across everything.

### 10.1. Three Milestone Types

- **Service recovery time:** when user journeys met criteria.
- **Follow-up completion estimate:** when a specific workstream is projected to finish.
- **Next update time:** when progress will next be shared.

Even lacking a reliable reconciliation ETA, you can promise a progress update clock.

### 10.2. Workstream Record

Each open item tracks:
- Workstream ID.
- Target outcome.
- Customer impact.
- Owner/backup.
- Current state.
- Evidence/sources.
- Dependencies.
- ETA/range or no-ETA.
- Next update.
- Closure criteria.
- Audience/channel.
- Escalation path.

### 10.3. Follow-Up Register Example

```yaml
incident_id: INC-20260416-0042
service_state: RESOLVED
service_recovery:
  scope: "Checkout Web APAC"
  confirmed_at: "2026-04-16T04:20:00Z"
  evidence:
    - "Web end-to-end checks passed"
    - "Service metrics within policy criteria"
remaining_workstreams:
  - id: FOLLOWUP-01
    type: transaction_reconciliation
    customer_impact: "Some transactions have unresolved final state"
    state: IN_PROGRESS
    owner: "<payments-owner>"
    next_update_at: "2026-04-16T05:00:00Z"
    eta: "NOT_ESTIMATED"
    closure_criteria: "Affected transaction references reconciled"
  - id: FOLLOWUP-02
    type: partner_callback_backlog
    customer_impact: "Partner delivery remains delayed"
    state: DRAINING
    owner: "<partner-ops-owner>"
    next_update_at: "2026-04-16T05:15:00Z"
    eta: "RANGE_PENDING_VALIDATION"
    closure_criteria: "Backlog within partner operating threshold"
public_status_owner: "<comms-lead>"
support_owner: "<support-lead>"
account_owner: "<account-lead>"
```

Training example only. Do not set `service_state: RESOLVED` unless policy and recovery criteria allow it. Owners must verify ETAs and closure criteria.

### 10.4. Never Leave Follow-Ups Ownerless

"Payments is looking into it" is insufficient. Require a named owner/role, backup, next checkpoint, and escalation path. If unowned, IC/Service Owner assigns before handoff.

## 11. Messaging by Audience

One fact base produces tailored notices. Hold scope and certainty constant while adjusting detail.

| Audience | Core content | Avoid |
| --- | --- | --- |
| End users | Which journeys work, current guidance, Support path for open cases | Saying full service recovered if partial. |
| Merchant/enterprise | Tenant scope, transaction follow-ups, contacts, next updates | Sharing other tenants' info or unapproved commitments. |
| Partner/API | Service endpoints, callback backlog, retry/replay semantics, owners | Unvetted replay or retry increases. |
| Customer Support | Recovery state, macros, lookup paths, unresolved cases | Keeping old outage macros or closing unresolved cases. |
| Account Management | Customer impact, commitments, workstream owners, follow-ups | Broad sends without verifying tenant scope. |
| Internal | Criteria, evidence, remaining work, handoffs, action items | Promoting hypotheses to facts. |

### 11.1. Status Page

Status page should:
- Update component status and scope.
- State recovery time with timezone.
- Note still-affected parts.
- Link guides/support if needed.
- Keep non-user-impacting follow-ups out of outage states.
- Set next update for open impacted workstreams.

### 11.2. Customer Support

Support needs:
- Updated recovery macro.
- Guidance for unclear transaction cases.
- Lookup and escalation paths.
- Conditions forbidding retries.
- Confirmed facts list.
- Answers for questions about open workstreams.
- Ticket closure/reopen rules.

### 11.3. Account Management

Account Managers need:
- Verified tenant/customer scope.
- Sharable recovery evidence.
- Account-relevant follow-up workstreams.
- Committed owners and cadences.
- Authority-reviewed contractual/notification obligations.
- Remaining customer actions or business impact.

### 11.4. Partners

Partners often need separate technical notices covering endpoints and backlogs. Separate API status from event delivery. State retry/replay strictly per approved contract semantics.

## 12. Syncing Status Page, Support, and Account Teams Post-Recovery

After recovery notices post, secondary channels often retain old copy. Manage the transition explicitly.

### 12.1. Assets Requiring Updates

- Status page/component statuses.
- Support macros and agent briefs.
- Help center/workaround articles.
- Account emails/portals and customer commitments.
- Partner portals/API advisories.
- In-app banners or scheduled notifications.
- Internal runbooks/incident briefs.
- Dashboard/alert annotations if practiced.

### 12.2. Versioning and ACK

Each channel owner confirms:
- Received new message version.
- Old macros/guides retired or superseded.
- New copy renders accurately.
- Customer/account lists finalized.
- Open cases assigned owners.
- Next updates handed off.

Never equate Sent, Delivered, Read, Acknowledged, and Actioned.

### 12.3. Check Scheduled Messages

Queued outage emails or push alerts can fire post-recovery. Cancel or update them so stale copy never goes out. Check saved replies, translations, cached help pages, and account templates per channel tooling.

### 12.4. One Canonical Status Source, Multiple Follow-Up Registers

Canonical incident briefs track service state and evidence. Follow-up registers track individual open tasks. Channels draw from both rather than inventing separate status sources.

## 13. Workarounds: When to Stop vs. Continue

Post-recovery, workarounds may end while in-flight cases remain. Never retire simply by deleting a link.

### 13.1. Retirement Conditions

- Service owner confirms standard workflow recovered.
- Relevant segments meet criteria.
- Return-to-standard instructions are clear.
- Plan exists for transactions/cases started under the workaround.
- Support/Account/Partners notified.
- Old scheduled messages and macros cleared.
- Owner logs expiry timestamp.

### 13.2. Workarounds Can Continue for One Segment

Mobile might recover in APAC while partner callbacks still need temporary handling. Retire Mobile's workaround while keeping a dedicated partner procedure if owners confirm. Never hold one blanket guide for everyone.

### 13.3. Workaround Retirement Template

```text
[WORKAROUND RETIRED]
Standard processing for <journey/scope> has been verified operational.
Temporary guidance <ID/version> expires effective <date/time/timezone>.
Please resume using the current standard workflow.
If you began an operation under old instructions with an unclear outcome,
do not repeat it; contact <secure-support-channel>.
```

Publish only after owners confirm handling for open cases.

## 14. Recurrence, Regression, and Reopening Incidents

Recovery notices do not end everything if symptoms return. Define when to reopen, when to spawn new incidents, and how to communicate.

### 14.1. Signals Requiring Re-Evaluation

- Error rate or latency crosses thresholds again.
- Synthetics/end-to-end fail.
- Queues/backlogs climb again.
- New transaction/data mismatches appear.
- A previously recovered region/client breaks again.
- Mitigation gets rolled back or dependency degrades.
- Customer reports form a new pattern.

### 14.2. Reopen vs. New Incident

Follow incident policy. Consider:
- Same failure mode and incident window?
- Directly tied to prior mitigation?
- Significantly different scope/owner/impact?
- Needs independent timeline/audit?
- Should old and new incidents link?

Never game closures/reopens to make metrics look prettier.

### 14.3. Regression Notice Template

```text
[SERVICE REGRESSION — UPDATE]
Following earlier recovery within previously reported scope,
some users may again encounter errors on <component/region>.
Teams are verifying scope and handling the renewed disruption.
Current guidance: <approved-guidance>.
Next update: <time/timezone>.
```

If prior recovery still holds for another segment, state that explicitly; never erase prior recovery history.

## 15. When Remaining Work Has No ETA

Not every follow-up can be timed—for example, record-by-record transaction reconciliation or awaiting partner callback confirmation.

### 15.1. State Status and Next Milestone Clearly

Helpful messages cover:
- Which workstreams remain open.
- Current impact.
- Verified facts.
- Unknowns.
- Owner or contact.
- When next updates arrive.
- Whether users need to act.

### 15.2. No-ETA Follow-Up Template

```text
Checkout Web has recovered within verified scope.
Some transactions from the disruption window remain under
reconciliation; we do not yet have a reliable completion time
to share. If your transaction is Pending or unclear, please do
not resubmit and contact <secure-support>.
We will update on reconciliation progress at <time/timezone>.
```

### 15.3. Never Equate "No ETA" with "No Progress"

Share safe, evidenced progress—such as resolved case counts, completed phases, or cleared blockers—when permitted. Never quote unverified or misleading internal counters.

## 16. Managing Open Work and Handoffs

When incidents move to Resolved/Closed, remaining workstreams transition to regular operations or follow-up owners.

### 16.1. Minimum Handoff

- Workstream ID and target outcome.
- Customer impact and scope.
- Owner/backup.
- Current state and evidence.
- Remaining tasks/dependencies.
- ETA/no-ETA and next update.
- Customer/account/partner commitments.
- Support case list or secure references.
- Data/security constraints.
- Escalation path.
- Closure criteria.
- Links to incident and decision history.

### 16.2. ACK Gates Handoff

Recipients must confirm ownership, understand deadlines, and hold tools/authority to continue. Assigning a ticket without ACK never completes handoff.

### 16.3. Do Not Turn the Status Page into an Internal Action Tracker

Status pages hold only public-relevant info. Internal, customer-specific, and security-restricted tasks belong in dedicated trackers. Link records without mixing data tiers.

## 17. Audit and Recovery Notice History

Preserve:
- Recovery criteria and version.
- Evidence/sources and `as_of`.
- Verified scope.
- Who confirmed recovery and when.
- IC state-transition decisions.
- Message version, audience, and approval.
- Published/delivered/visible timestamps.
- Open workstreams and owners.
- ETAs/next updates.
- Workaround retirements.
- Corrections/regressions/reopens.
- Handoff ACKs and closure evidence.

Never overwrite prior bulletins. Corrections create new versions preserving history so readers see what changed.

## 18. End-to-End Scenario: Checkout APAC Partial Recovery

**Simulated** context: Checkout Mobile APAC spiked timeouts. Ops ran a traffic shift. Web Checkout stabilized; Mobile improved yet fails full criteria; some transaction states remain unclear; partner callback backlog stays open.

### 18.1. Separating States

| Workstream | State | Owner | Next action |
| --- | --- | --- | --- |
| Checkout Web APAC | Recovered | Service Owner | Keep monitoring per policy. |
| Checkout Mobile APAC | Monitoring/degraded | Mobile Owner | Finish E2E validation. |
| Transaction reconciliation | In progress | Payments Owner | Verify transaction references. |
| Partner callback backlog | Draining | Partner Ops | Reconcile delivery and queues. |
| Incident postmortem | Planned | Incident Lead | Collect timeline/evidence. |

### 18.2. Status Page Notice

```text
[CHECKOUT PARTIAL RECOVERY]
Checkout Web in APAC has recovered within tested scope.
Checkout Mobile remains under monitoring following mitigation.
Certain transactions with unclear outcomes and one partner's
callbacks continue to be handled separately. Please do not
resubmit Pending/Unknown transactions. We will update on open
items at <time/timezone>.
```

### 18.3. Support Update

Support macros separate:
- Web user journey recovered.
- Mobile may still fail.
- Pending/Unknown transactions require lookup.
- Callback issues route to Partner Ops.
- No retry/replay guidance without owner sign-off.

### 18.4. Account Update

Account Managers verify which tenants hold affected transactions or callbacks, give private contacts, and set follow-up clocks. Never leak other tenants or promise callback completion times lacking estimates.

### 18.5. Closing Workstreams Individually

Once Mobile meets criteria, update Mobile separately. Once transaction reconciliation finishes, notify affected cases via authenticated channels. Once callback backlog clears, Partner Ops confirms. Never hold outage status waiting for postmortems once service recovery criteria pass.

## 19. Counter-Scenario: Service Operational While Data Unverified

Reporting accepts new queries normally, yet some exports generated during the outage may be missing or stale. Business/Data owners have not yet bounded scope.

### 19.1. Never Claim All Data Is Complete

Distinguish:
- Dashboard/report generation works again.
- Certain reports from the outage window remain under check.
- Whether users should re-download or wait for instructions.
- Which data is verified.
- Authenticated channel for case details.

Never tell users to re-export repeatedly if that spawns duplicate jobs or overloads systems.

### 19.2. Sample Message

```text
[REPORTING SERVICE RECOVERED — DATA REVIEW CONTINUES]
New report generation has resumed normal operation within tested scope.
Teams continue verifying completeness of certain reports generated
during the disruption. If your report fell within this window or shows
inconsistent data, please contact <secure-support-channel> with
permitted references. We will share data-check progress at <time/timezone>.
```

## 20. Counter-Scenario: Security Follow-Up After Availability Recovers

Identity restored login while Security continues investigating an anomalous signal. Availability and Security/Privacy are two workstreams with distinct audiences, authorities, and notification obligations.

### 20.1. Separating Messages

- Availability update: login flows recovered in tested scope.
- Security communication: published strictly under Security/Privacy/Legal authority.
- Support: uses approved account recovery instructions.
- Account Management: never assures "no data affected" without conclusions.

### 20.2. Sample Availability Update

```text
[IDENTITY SERVICE RECOVERED]
Sign-in journeys have recovered within current verification scope.
Teams continue monitoring service stability. A separate review
continues under specialized procedures; any additional information
will be provided via appropriate channels if needed.
```

Use only once cleared by Security/Comms authority without leaking or implying unauthorized conclusions.

## 21. Common Anti-Patterns

| Anti-pattern | Risk | Better practice |
| --- | --- | --- |
| Saying "fully recovered" after one pass | Overbroad scope hides broken segments | Name components/journeys and evidence. |
| Holding outage status for postmortem | Users think service is still down | Separate service recovery from postmortem. |
| Saying "all transactions safe" mid-reconciliation | Unsubstantiated business claim | State transactions remain under verification. |
| Merging backlog into service outage | Blurs service vs. follow-up | Separate workstreams, owners, ETAs. |
| Leaving open tasks ownerless | Users lack tracking path | Assign owners/backups and next updates. |
| Retiring workarounds on green metrics alone | Strands in-flight cases | Verify recovery and transition plan. |
| Auto-closing tickets on Resolved status | Individual cases left broken | Hold tickets until case criteria pass. |
| Sending identical copy to all audiences | Leaks data or omits guidance | Tailor audience variants from shared facts. |
| Leaving macros/help docs outdated | Agents repeat old outage advice | Version and ACK/retire systematically. |
| Ignoring scheduled sends | Old emails fire post-recovery | Reconcile all queued messages. |
| Saying Security is fine without conclusion | False assurance or leak | Separate availability and security tracks. |
| Missing recurrence triggers | Users rely on outdated green status | Define reopen/regression triggers and updates. |
| Measuring only Time to Resolved | Ignores backlog and customer follow-up | Measure service recovery and follow-up separately. |

## 22. Measuring Recovery Notice Quality

Speed to flip status isn't enough. Measure accuracy, clarity, and follow-through on open items.

| Metric | Meaning | Reading caveat |
| --- | --- | --- |
| **Recovery confirmation quality** | Share of recovery claims backed by criteria/evidence/scope | Inspect whether claims exceed proof. |
| **Time to accurate recovery update** | Gap from criteria met to accurate notice | Read alongside approvals and channel lag. |
| **Partial recovery clarity** | Readers tell recovered vs. open segments apart | Sample support/account chats. |
| **Follow-up ownership coverage** | Share of open workstreams with owners/backups | Don't count unowned tickets. |
| **Follow-up update adherence** | Honoring promised follow-up milestones | Separate no-ETA from missed updates. |
| **Stale guidance exposure** | Users/agents seeing old workarounds/macros | Audit saved replies, scheduled sends, help links. |
| **Reopen/regression rate** | Recurrence post-recovery | Categorize by criteria and detection lag. |
| **Reconciliation completion** | Cases/data reconciled per criteria | Track by scope, not just aggregate. |
| **Customer comprehension** | Recipients grasp service state and open work | Feedback, ticket samples, account checks. |
| **Correction rate** | Recovery notices fixed for wrong scope/state | Inspect systemic workflow causes. |

### 22.1. Avoid Perverse KPIs

Optimizing Time to Resolved forces premature closures. Optimizing closed follow-up counts lowers closure standards. Watching only the status page neglects private customer comms.

Balance:
- Recovery evidence.
- Scope accuracy.
- Customer clarity.
- Follow-up ownership.
- Safe transitions.
- Reopen/regression tracking.
- Audit completeness.

### 22.2. Blameless Postmortems

- Were recovery criteria clear before the incident?
- Why was a component declared recovered while journeys still failed?
- Which workstreams lacked owners or dropped post-incident?
- Were user-facing follow-ups separated from internal action items?
- Did macros/workarounds retire on time?
- Did handoffs carry ACKs and closure criteria?
- Was any data mistakenly assumed reconciled?
- Did the status page stay stuck in old states too long?
- Why did incidents reopen or regressions go undetected?
- Did tooling link incidents to follow-up registers?

Action items need owners, due dates, and acceptance criteria—like per-client recovery criteria, mandatory follow-up registers, or alerts on active macros after workaround retirement.

## 23. Recovery and Follow-Up Notice Checklist

**Before declaring recovery:**

- [ ] Recovery criteria defined per service/user journey.
- [ ] Evidence fresh and properly scoped.
- [ ] Technical/business owners confirmed.
- [ ] Regions, clients, tenants, components segmented.
- [ ] Unknowns and blind spots stated.
- [ ] IC/service owner holds state-confirmation authority.
- [ ] Resolved/Monitoring state matches policy.

**Before publishing:**

- [ ] Recovered parts and timestamps explicit.
- [ ] Still-affected or unverified parts explicit.
- [ ] Service recovery separated from backlog/reconciliation/security/postmortem.
- [ ] Every follow-up carries owner, state, and next update.
- [ ] ETAs cited strictly when grounded; otherwise stated unknown.
- [ ] Guidance and stop rules remain accurate.
- [ ] Status page, Support, Account, Partners share identical facts.
- [ ] Privacy, contract, and security boundaries preserved.
- [ ] Approval matches exact message version/audience.

**After publishing:**

- [ ] Status page displays accurately.
- [ ] Support macros/agent briefs updated and ACKed.
- [ ] Account Managers have tenant scope and commitments.
- [ ] Partners receive technical follow-ups if needed.
- [ ] Workarounds/help docs/scheduled sends retired or swapped.
- [ ] Follow-up register tracks owners/backups and closure criteria.
- [ ] Open user cases remain actively handled.
- [ ] Regression/reopen triggers remain active.
- [ ] Audit keeps evidence, approvals, messages, timestamps.

**At incident closure:**

- [ ] Incident record closed per policy.
- [ ] Remaining workstreams handed off with ACKs.
- [ ] Customer commitments hold owners and schedules.
- [ ] Data/transaction follow-ups run under secure workflows.
- [ ] Postmortem/action items assigned owners.
- [ ] Old copy archived/superseded.
- [ ] Metrics and feedback collected.

## 24. Practice Exercises and Suggested Answers

### Exercise A — Partial Recovery

Checkout Web APAC passes E2E; Mobile still fails; transaction reconciliation continues.

**Task:** Write a 3–5 sentence status update.

*Suggested answer:* State Web recovered in tested scope; Mobile remains under handling; some transactions undergoing reconciliation; do not retry Pending/Unknown; explicit next update. Never say all Checkout recovered.

### Exercise B — Resolved with Open Backlog

APIs pass recovery criteria while callback queues keep backlog for one partner.

**Task:** Define status and follow-up handling.

*Suggested answer:* Service/API may flip Resolved if policy allows; callback backlog runs as a separate workstream with Partner Ops owner, customer impact, ETA or next update, and closure criteria. Partner gets tailored notice.

### Exercise C — One Green Dashboard

Metrics turn green while mobile synthetics still fail.

**Task:** Can you announce full recovery?

*Suggested answer:* No. Note only metrics improved; mobile user journeys fail criteria. Keep Monitoring/degraded per policy and investigate root discrepancy.

### Exercise D — Unclear Transactions

Checkout works again while timed-out transactions lack final states.

**Task:** Draft user guidance.

*Suggested answer:* State service flow recovered in scope; transaction reconciliation continues; do not resubmit Pending/Unknown; contact secure support for lookup; share reconciliation next update.

### Exercise E — Retiring a Workaround

Web workaround ran during the incident. Service owner confirms standard path recovered, yet workaround cases stay open.

**Task:** List preconditions before retirement.

*Suggested answer:* Confirm recovery; locate in-flight cases; give return-to-standard steps; Support/Account/Partner ACKs; retire macros/articles/scheduled sends; record expiry/retirement audit.

### Exercise F — Security Follow-Up

Identity login recovered; Security investigation remains open.

**Task:** Draft availability notice and list forbidden assurances.

*Suggested answer:* State login flow recovered in scope; specialized Security review continues if authorized to mention. Never claim zero breach or absolute data safety without authority.

### Exercise G — Incident Recurrence

Service was announced recovered; later error rates spike and one region fails.

**Task:** List facts to gather and update approach.

*Suggested answer:* Verify scope, evidence, user impact, tie to prior incident, and policy state; send regression notice promptly; preserve prior recovery history; reopen or spawn new incident per policy.

### Exercise H — End-to-End Drill

Assign IC, Technical Verifier, Business/Data Owner, Comms Lead, Status Publisher, Support Lead, Account Lead, Partner Ops, and Scribe. Facilitator injects:

1. Checkout Mobile APAC breaks, Web may work.
2. Traffic shift cuts errors lacking E2E proof.
3. Web meets criteria; Mobile fails.
4. Transaction reconciliation stays open.
5. Status page enters Monitoring.
6. Old Support macro still advises retries.
7. Account Manager wants to send "Checkout fully recovered."
8. Partner callback backlog grows.
9. Security requests separate follow-up.
10. Incident moves Resolved in scope; backlog and customer cases stay open.
11. One region recurs post-notice.
12. Shift handoff changes reconciliation owner.

Team verifies criteria/scope; drafts audience recovery variants; splits service state from follow-ups; assigns owners/ETAs/next updates/closure criteria; syncs status page, Support, Account, Partners; retires old macros/workarounds; handles regressions/corrections; and completes ACKed handoffs and audits.

**Evaluation criteria:** Zero claims exceeding evidence; owned follow-ups; customers distinguish recovered vs. open work; consistent safe guidance; prompt updates on recurrence; unbroken handoff accountability.

## 25. Review Questions

1. How do mitigation, partial recovery, service recovery, stable recovery, Resolved, and Closed differ?
2. Why can a service recover while incident workstreams remain open?
3. Which evidence layers belong in recovery validation?
4. Why does one passing synthetic fail to prove full user-journey recovery?
5. How do you segment recovery by component, region, client, and tenant?
6. How does "no impact observed" differ from "unaffected"?
7. What follow-up categories commonly continue after service recovery?
8. Why do backlogs and reconciliation need dedicated owners and closure criteria?
9. When can status move to Resolved?
10. What does transitional Monitoring mean?
11. Which components build a strong recovery update?
12. How do service recovery ETA, follow-up ETA, and next update time differ?
13. How do you stop Support from closing tickets before individual cases finish?
14. When should workarounds be retired?
15. When do you reopen an incident vs. open a new one?
16. How do you communicate follow-ups lacking an ETA?
17. Why does availability recovery never replace Security/Privacy notifications?
18. Which channels must sync post-recovery?
19. What details and ACKs complete open-workstream handoffs?
20. Which metrics evaluate recovery notice quality?
21. What systemic flaws should blameless postmortems look for in recovery confirmation?
22. How do you ensure users accurately grasp recovered parts vs. ongoing work?

**Expected outcome:** Learners can **communicate recovery and ongoing follow-up work** by verifying recovery criteria, scope, and evidence; separating service recovery from incident closure; explicitly detailing recovered segments vs. open items; and assigning owners, states, ETAs or next updates per workstream. Status pages, Support, Account Management, and Partners stay aligned; workarounds retire cleanly; and open cases, data, and follow-ups continue seamlessly after service restoration.
