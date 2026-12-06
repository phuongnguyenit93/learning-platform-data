# Comparing Drill Results Against Tool, Permission, and Capability Gaps

Incident response drills only create value when an organization turns observations into concrete improvements. A tabletop may reveal participants do not know who has authority to declare an incident; a technical simulation may expose missing dashboard data, an on-call account lacking log read permissions, or responders lacking the skills to execute a failover. If a report merely states "drill succeeded" or lists vague issues, those gaps remain when real production incidents hit.

**Comparing drill results against gaps** is the process of measuring actual behaviors and evidence against pre-defined objectives, criteria, and required capabilities—then classifying root causes, evaluating risk, assigning owners and deadlines, and retesting fixes. Analysis must examine tooling, permissions, skills, staffing, processes, documentation, and environment fidelity together. A responder acting slowly may be unfamiliar with a tool, or blocked by a broken dashboard link, missing permissions, or an ambiguous runbook. Blaming individuals misses systemic causes.

In DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, drill outcomes provide evidence of an organization's ability to detect, coordinate, mitigate, and recover services. This stage is complete only when each gap carries a severity rating, accountable owner, remediation deadline, and verification evidence.

## 1. Purpose of post-drill comparison

Comparison must answer five questions:

1. Which objectives, scenarios, and scope did the drill test?
2. What did participants actually do, when, and with what outcome?
3. Which outcomes passed, failed, or lacked sufficient evidence to conclude?
4. Do gaps lie in tooling, permissions, skills, staffing, processes, documentation, or environment?
5. Who will fix each gap, at what priority, and what evidence proves closure?

The goal is never ranking individual participants. The goal is determining whether the operational system enables people to make the right moves safely and on time.

### Expected outputs

A thorough post-drill review yields:

- Record of drill scope, objectives, and pass criteria.
- Timeline of actual events, decisions, and actions.
- Expected-versus-actual matrix per objective.
- Gap register backed by evidence and cause categories.
- Risk ratings and readiness impact assessment.
- Corrective action plan with owners, deadlines, and acceptance criteria.
- Retest results or verification schedule.
- Summary of proven capabilities alongside untested limits.

## 2. Distinguishing drill formats and conclusion limits

Not every drill format proves the same things. Record the drill type before interpreting results.

| Drill format | What it tests well | Common limitations |
|---|---|---|
| Tabletop exercise | Roles, decisions, escalation, communication, coordination | Does not prove commands, permissions, or tools work |
| Walkthrough | Finding docs, explaining sequences and decision points | May not execute live operations |
| Functional simulation | Routing, paging, ticketing, bridges, dashboards, handoffs | Realism depends on simulation setup |
| Technical drill | Commands, permissions, failover, restore, traffic shifts, recovery | Represents only the tested environment and resources |
| Game day | End-to-end capability under controlled conditions | May omit certain failure modes or full production load |
| Live incident review | Real-world incident evidence | Conditions may not repeat cleanly; fewer controlled variables |

For example, a tabletop proves the IC knows whom to call and how to decide; it does not prove the IC's account can open the incident bridge. A technical drill proves failover runs in staging; it does not automatically prove every operator holds production execution rights.

Limit conclusions to what was actually exercised. If a permission or tool was never used during the drill, mark it "unverified," never "passed."

## 3. Defining objectives and criteria before the drill

Accurate comparison is impossible if initial goals are vague. Prior to the drill, define expected outcomes, initial conditions, roles, scope, safety limits, and required evidence.

Each objective should define:

- Trigger scenario and observable signal.
- Accountable role.
- Expected action or decision.
- Time limit or cadence if applicable.
- Target end state.
- Confirming evidence.
- Stop or escalation conditions.
- Out-of-scope exclusions.

"Team responds quickly" is unmeasurable. Better: "On-call acknowledges the alert, opens the matching runbook, classifies severity, pages the IC via escalation path, and logs owners in the incident record within the agreed SLA."

### Sourcing expected results

Expected results can derive from:

- Approved incident response policies.
- SLOs, service tiers, and recovery requirements.
- Runbooks and service ownership maps.
- On-call schedules and escalation policies.
- Access control matrices.
- Recovery objectives like RTO/RPO where applicable.
- Game-day safety criteria.
- Contractual or internal compliance requirements.

Never invent pass criteria after seeing drill results just to justify a pass. Missing initial criteria are themselves a drill design or governance gap.

## 4. Capturing factual evidence during drills

Evidence must let non-attendees understand what happened and why conclusions were drawn.

### Timeline

Record milestones such as:

- When initial injects or signals fired.
- When alerts arrived and were acknowledged.
- When the incident was declared.
- When the IC, technical lead, and SMEs joined.
- When scope and impact were established.
- When mitigations were selected and approved.
- When actions started and finished.
- When recovery was verified.
- When transitioning to monitoring and closing the drill.

Use one consistent timezone while keeping source timestamps if systems differ. Avoid reconstructing times from memory when logs or events hold exact records.

### Logging behaviors and decisions

For each critical step, note:

- Who acted or decided, by role.
- Which signals or docs they consulted.
- Actions executed and outcomes.
- Wait times or blockers encountered.
- Missing information.
- Whether assistance or workarounds were needed.
- Which decisions entered the incident record.
- Whether scope bounds or stop conditions were breached.

Write concrete observations. "Poor team coordination" is not evidence. "Support routed ticket to Platform queue at 10:12 with no receiver; at 10:27 IC reached primary on-call via an outdated contact sheet" is actionable evidence.

### Evidence sources

Usable sources include:

- Pager/notification delivery records.
- Ticket and incident timelines.
- Bridge attendance and decision logs.
- IAM or privileged access audit logs.
- Dashboards, alert histories, logs, and traces.
- Sanitized command outputs.
- Runbook revisions and opened links.
- Recordings or observer notes per policy.
- Synthetic transaction, restore verification, or failover outputs.

Collect only necessary data. Exclude credentials, tokens, and real customer data from drill reports.

## 5. Comparing expected vs. actual

Use a shared matrix to avoid subjective impressions.

| Element | Expected | Actual | Evidence | Conclusion |
|---|---|---|---|---|
| Detection | Alert reaches primary on-call on time | Alert delayed or never arrived | Pager events and timestamps | Pass / partial / fail / untested |
| Declaration | Designated role activates per policy | Responders waited on out-of-policy manager | Incident timeline | ... |
| Tooling | Bridge and dashboards open cleanly | Dashboard lacked permissions or data | Sanitized screenshots, access logs | ... |
| Permissions | Operator holds least-privilege rights for step | Permission denied during verification | IAM audits, role mappings | ... |
| Skills | Responder triages per runbook | Missed dependency saturation indicators | Observer notes, runbook step | ... |
| Recovery | Functional and SLI checks follow mitigation | Only checked process readiness | Synthetic checks and metrics | ... |

### Four conclusion states

- **Pass:** criteria met with sufficient evidence.
- **Partial pass:** partial outcome met, yet conditions or steps remained incomplete.
- **Fail:** actual missed expected or created unsafe behavior.
- **Unverified:** missing data, untested, or environment unable to prove.

Never fold "unverified" into "pass." Likewise, do not mark "fail" if the controller misfired an inject or test infrastructure broke out of scope—log the exercise blocker accurately.

## 6. Classifying gaps

A gap is a meaningful shortfall between required and demonstrated capability. Initial categorization points to the right owner and fix.

| Gap category | Indicators | Examples |
|---|---|---|
| Tooling | Tools missing, broken, hard to locate, or unintegrated | Pager fails to deliver, dashboards omit service, bridge inaccessible |
| Permissions | Roles, scopes, approvals, or credentials insufficient | On-call reads logs but cannot view deployment history |
| Skills/capability | Executors lack required knowledge or practice | Unable to distinguish dependency faults from app faults |
| Staffing/coverage | Missing people, missing backups, or overloaded responders | One SME handles multiple services simultaneously |
| Process/coordination | Ownership, decision rights, escalation, or handoffs unclear | Nobody designated IC off-hours |
| Information/docs | Runbooks, contacts, topology, or criteria incomplete | Runbook links to deprecated dashboards |
| Environment/fidelity | Test setup fails to mirror production conditions | Staging lacks equivalent IAM policies or dependencies |
| External dependency | Vendors or partner teams lack support paths | No emergency escalation channel with provider |

One gap can span multiple categories. An operator unable to fail over due to missing permissions may also face unclear approval rules in the process. Record both causes and split actions if owners differ.

## 7. Analyzing tooling gaps

Incident tooling spans paging, incident management, chat/bridges, observability, deployment, feature flags, backup/restore, access brokers, ticketing, and communication channels.

### Check questions

- Do alerts reach the right person on schedule with fallbacks?
- Can responders open dashboards, logs, traces, and service catalogs?
- Do dashboards filter cleanly by service, environment, region, and version?
- Can responders search by request ID, trace ID, incident ID, or correlation ID?
- Can incident bridges open and invite required responders?
- Do ticketing/incident tools track owners, severity, timelines, and decisions?
- Are deployment, rollback, failover, and restore tools available and working?
- Can post-action results be verified via independent telemetry?
- When a tool fails, do fallbacks and designated operators exist?

### Separating missing features from usability or access

If a tool lacks required capability, that is a tool capability gap. If the feature exists but responders cannot find or operate it, that may be a usability or training gap. If the tool works yet the user's account lacks rights, classify it as an access gap. Multiple gaps often coexist yet need different fixes.

### Assessing criticality

Not every tool gap warrants immediate replacement. Prioritize tools impacting detection, safe decisions, restoration, and verification. A cosmetic dashboard tweak is low priority; a SEV-1 pager lacking fallback is critical.

## 8. Analyzing permission gaps

Permissions must let assigned roles finish tasks safely. Too little access stalls response; excessive access widens blast radius and abuse risk.

### Step-by-step access inspection

For each step, record:

- Executing role.
- Target resource and environment.
- Required privilege: read, acknowledge, execute, approve, deploy, fail over, restore, or export.
- Current role/group assignments.
- Observed drill permission outcome.
- JIT or break-glass workflows.
- Approvers and audit requirements.
- Revocation or expiration mechanisms.

For example, an operator blocked from viewing deployment history and pod events has a read-permission gap—not justification to grant `cluster-admin`. Identify the exact minimal resource and action needed.

### Verification questions

- Are permissions granted pre-shift or obtainable in time?
- Do responders use individual identities rather than shared accounts?
- Do permissions diverge between staging and production?
- Do emergency permissions include owners, approvals, audits, and expiries?
- Are approvers reachable off-hours?
- Can tasks run safely without granting broader rights than necessary?
- Are temporary grants reviewed and revoked post-incident?

### Never fix gaps by granting broad admin access

When blocked, inspect policy and role design first. You may need a narrower permission, faster approval workflow, or dedicated operator role. Granting permanent admin rights just to speed up drills creates greater risk than the original gap.

## 9. Analyzing skill and domain capability gaps

Needed skills extend beyond running CLI commands. Incident response demands signal recognition, hypothesis building, deciding under uncertainty, coordination, and outcome verification.

### Typical capabilities required

- Triaging alerts and assessing impact.
- Reading metrics, logs, traces, and correlating signals.
- Understanding service architecture, dependencies, and failure modes.
- Following runbooks and spotting stop conditions.
- Executing mitigation, rollback, failover, or restore within authority.
- Checking data integrity and duplicate side effects.
- Coordinating incidents, logging decisions, and executing handoffs.
- Communicating clearly with support, business, and users.
- Recognizing security/privacy indicators and routing properly.
- Verifying recovery and monitoring post-mitigation.

### Distinguishing individual skill gaps from missing documentation

If several experienced responders stumble at the same step, the root cause likely lies in tooling, processes, or docs. If newer members struggle where trained peers succeed, onboarding or mentoring may help. Never declare a training gap before inspecting runbooks, permissions, and scenario clarity.

### Skill matrix

Use consistent proficiency tiers, e.g.:

| Level | Description |
|---|---|
| 0 – Untrained | Not yet introduced to task or lacks execution rights |
| 1 – Aware | Understands goals, recognizes signals, knows whom to engage |
| 2 – Guided | Executes via runbook with assistance |
| 3 – Independent | Executes accurately and verifies outcomes |
| 4 – Leads/coaches | Handles complex scenarios, coaches others, or commands roles |

Tie skill matrices to specific tasks rather than labeling individuals generically. Someone may independently run application rollbacks yet still require guidance on database failovers.

## 10. Analyzing staffing, coverage, and concurrency gaps

Single-incident drills easily mask staffing shortages. In production, multiple alerts fire concurrently, an SME may already be tied up in another incident, and shifts stretch across hours.

Check:

- Do primary and secondary on-call rotations work?
- Are backups available for IC, technical lead, and communications roles?
- Does one person carry too many services or approval duties?
- Can the team handle two independent incidents simultaneously?
- Is someone handling support/user updates while engineers investigate?
- Do prolonged shifts have relief and handoff plans?
- Do SMEs and vendors provide off-hours coverage?
- Can response continue if one key person is unreachable?

### Human single points of failure

If only one individual knows how to restore a database or access a legacy system, flag a bus-factor risk. Specify which skills, permissions, or knowledge concentrate in that person; actions can include cross-training, runbooks, backup access, and drills led by the secondary.

### Testing concurrent load

Inject two incidents of differing severity to observe prioritization and delegation—tabletops or simulations work without real faults. Watch whether responders preserve incident owners, user updates, and decision logs under split attention.

## 11. Analyzing process, ownership, and decision-authority gaps

Many drill failures stem from process ambiguity rather than technical errors. Participants stall waiting for approvals because nobody knows who authorizes rollbacks, declares SEV-1, or triggers failovers.

Check:

- Who declares and upgrades/downgrades severity?
- Who opens incident bridges and pages additional responders?
- Who approves high-blast-radius actions?
- Who decides to pause rollouts, shift traffic, or fail over?
- Who holds ownership across ticket transfers?
- Who publishes user communications?
- Who moves incidents to monitoring/resolved?
- Who tracks post-drill corrective actions?

### Decision latency

Measure elapsed time from having sufficient facts to making a decision. When slow, isolate why: missing data, unclear authority, unavailable approvers, or clunky tools.

Not every decision requires extra approval. Certain urgent actions can be pre-authorized in runbooks within strict guardrails. Clarify which steps are pre-authorized versus approval-gated.

## 12. Analyzing runbooks, contact maps, and operational info

Stale or unfindable information breaks workflows even when tools and responders are ready.

Check:

- Do runbooks match current services, versions, and environments?
- Do links to dashboards, alerts, and ticket templates work?
- Are contact trees and on-call schedules up to date?
- Are service ownership and dependency maps current?
- Are thresholds, commands, placeholders, and expected outputs clear?
- Do branches exist when tools or dependencies are down?
- Are recovery checks, RTO/RPO, and data reconciliation specified?
- Do docs separate known facts, hypotheses, and assumptions?

If responders open the wrong runbook because search returns stale copies, flag a documentation governance and discoverability gap. If runbooks omit escalation branches when primary on-call fails to respond, flag a process gap.

## 13. Analyzing environment and drill fidelity gaps

Simulated environments rarely mirror production completely. A successful staging drill may leave IAM, network segmentation, data scale, load, quotas, or live dependencies untested.

Document differences between the drill environment and production:

- IAM roles and approval paths.
- Network routes, firewalls, DNS, and certificates.
- Node counts, replicas, partitions, and capacity.
- Data volume, schema versions, and traffic profiles.
- Monitoring, alert routing, and retention.
- Vendor integrations and rate limits.
- Deployment/rollback mechanisms.
- Backup storage, restore targets, and encryption keys.
- Change-freeze or maintenance-window rules.

### Flagging evidence boundaries

If production permissions cannot be tested live, validate role mappings in staging and review policies—while explicitly noting production execution remains unverified. If vendors did not join, mark vendor escalation unexercised. Never extrapolate full readiness from a significantly simplified environment.

## 14. Separating systemic gaps from exercise design defects

Not every snag indicates weak service readiness. Sometimes the drill itself or an inject was flawed.

Examples:

- Alerts never fired because controllers forgot to enable test notifications.
- Participants could not open dashboards due to misconfigured test accounts outside their assigned roles.
- Scenarios injected contradictory facts impossible in real failure modes.
- Drills ended prior to recovery, leaving validation untested.
- Objectives demanded SLAs the organization never approved.
- Dependencies were simulated unrealistically.

Separate exercise defects from operational gaps. When a drill fails to create fair test conditions for an objective, mark it unverified and fix the exercise design. Never penalize operators or readiness ratings for flaws in drill setup.

## 15. Evaluating evidence quality

Each gap needs verifiable evidence. Conclusion confidence depends on source quality.

| Evidence strength | Characteristics | Example |
|---|---|---|
| Strong | Logs/audits/timestamps or direct measurements, reproducible | IAM audit shows `AccessDenied` during runbook step |
| Moderate | Detailed observer notes with timestamps and corroboration | Notes show IC spent 6 minutes hunting outdated contact lists |
| Weak | Post-drill recollections or broad impressions | "People seemed confused about roles" |
| Insufficient | Missing data or conflicting sources | Unknown whether alerts delivered or were missed |

Major findings must not rest solely on vague impressions. Attach logs, events, sanitized screenshots, or repeatable test outputs where feasible.

### Protecting evidence

- Record sources, timestamps, environments, and versions.
- Store artifact links in access-controlled repositories.
- Redact secrets and personal data.
- Never alter raw logs to polish reports.
- Separate facts, interpretations, and hypotheses.
- Note any data gaps or timestamp skews.

## 16. Root cause analysis of gaps

Do not stop at describing symptoms. Ask why the gap existed and why pre-drill reviews missed it.

A simple analytical chain:

1. **Observed:** what actually happened?
2. **Expected:** what should have happened?
3. **Immediate cause:** what directly blocked the outcome?
4. **Contributing conditions:** which tools, permissions, information, or coordination issues played a role?
5. **Systemic cause:** why did current design, reviews, or operations allow this gap?
6. **Detection opportunity:** why didn't earlier checks catch it?
7. **Corrective action:** what change prevents recurrence and how will we prove it?

Example: responder could not open dashboards. Immediate cause: `AccessDenied`. Deeper analysis reveals on-call roles derive from an old template, dashboard rights sit outside access reviews, and onboarding only checks pager logins. The fix is not "remind responders to log in early"—fix the role template, test access, and add dashboard checks to readiness checklists.

### Avoiding personal blame

Asking "who messed up?" hides systemic causes. Ask "what conditions made that choice seem reasonable at that moment?" If responders guessed because runbooks lacked decision branches, fix the runbook and review process.

## 17. Classifying gap severity and readiness impact

Not all gaps carry equal risk. Assess based on likelihood of response failure and severity of consequences.

| Severity | Meaning | Example |
|---|---|---|
| Critical | Risks severe incidents going undetected/uncontrolled, data loss, or dangerous actions | Zero off-hours SEV-1 coverage; critical backups fail to restore |
| High | Significantly slows response or blocks key capabilities | Primary/secondary paging broken; missing rights for approved mitigations |
| Medium | Causes delays, confusion, or workarounds while safe paths remain | Dashboard missing filters; handoff template omits a field |
| Low | Minor friction without blocking core goals | Inconsistent report labels or formatting |

### Risk dimensions to weigh

- Consequence severity if hit in production.
- Likelihood under normal operating conditions.
- Time to detect and time to remediate.
- Whether safe workarounds exist.
- Scope of services, tenants, regions, or data.
- Reliance on single individuals or vendors.
- Evidence quality and conclusion confidence.

Never let an overall average score mask a Critical gap. One unproven critical capability can block readiness even if everything else passes.

### Linking to go-live decisions

- Critical gaps typically block go-live or halt rollouts until verified fixes ship.
- High gaps require pre-go-live remediation or authorized risk acceptance with guardrails and deadlines.
- Medium/Low gaps can schedule post-go-live with owners, deadlines, and tracking.
- "Unverified" critical capabilities must be treated as active uncertainty—never auto-passed.

Final go-live decisions rest with organizational authorities. Drill reports provide evidence and recommendations without replacing formal risk-acceptance roles.

## 18. Prioritizing corrective actions

Strong actions fix root causes and are verifiable. "Improve training" or "update dashboards" are too vague without specifying targets, outcomes, and evidence.

Prioritize by:

- Consequence severity if the gap triggers.
- Likelihood and frequency of conditions.
- Whether the capability sits on the incident critical path.
- Availability of safe workarounds.
- Number of services or teams exposed.
- Time required to fix.
- Strength of supporting evidence.

### Typical remediation order

1. Eliminate safety risks and potential data loss or hazardous steps.
2. Restore detection, paging, ownership, and incident command.
3. Add least-privilege permissions and tools needed for mitigation/recovery.
4. Update runbooks, contact maps, and decision paths.
5. Deliver training, cross-training, and backup coverage.
6. Improve dashboards, automation, and usability.
7. Standardize reporting, docs, and low-impact polish.

Actual order depends on risk assessment; a skill gap in database restoration may outrank a minor dashboard flaw.

## 19. Maintaining a corrective action register

Every gap needs a tracked record from discovery to closure.

Recommended fields:

| Field | Meaning |
|---|---|
| Gap ID | Unique reference identifier |
| Exercise/scenario | Drill and branch where spotted |
| Expected/actual | Observed deviation |
| Evidence | Logs, audits, notes, or artifacts |
| Category | Tool, access, skill, staffing, process, information, environment, vendor |
| Severity | Critical/High/Medium/Low |
| Root cause | Immediate and systemic causes |
| Risk/impact | Consequence while unresolved |
| Action | Specific change required |
| Owner | Single accountable person/role |
| Due date | Target date and interim milestones |
| Dependency | Partner teams, vendors, or prerequisite changes |
| Acceptance criteria | Evidence proving completion |
| Retest plan | Verification scenario and verifier |
| Status | Open, in progress, blocked, ready for retest, verified, accepted risk |
| Risk approver | Authorizing role if risk accepted |

### Verifiable action example

- Vague: "Improve on-call permissions."
- Concrete: "IAM owner updates role `OnCall-OrderService` to grant read-only access to deployment history and pod events in designated namespaces; no write permissions. Acceptance: primary and secondary accounts verify access in staging, audits log exact principals/actions, and reviewer signs off on policy scope."

An action can span multiple subtasks while keeping one accountable owner and clear acceptance criteria.

## 20. Tracking owners, deadlines, and dependencies

Action registers work only when reviewed regularly. Each action needs an owner empowered to marshal resources and a risk-aligned deadline.

Operating rules:

- One accountable owner per action; contributors may assist.
- Deadlines align with go-live dates or risk acceptance expiries.
- Blocked actions state the blocker, dependency owner, and needed decision.
- Deadline changes require rationale and approval.
- Critical/High gaps stay on readiness reviews until closed or formally risk-accepted.
- Overdue actions escalate per governance rules.
- Closure evidence links directly to the Gap ID.
- Never close an action simply because a task ticket reads Done without checking acceptance criteria.

### Formal risk acceptance

Risk acceptance must record:

- Gap description and potential consequences.
- Reason remediation is deferred past go-live.
- Interim workarounds or guardrails.
- Affected service/tenant/region scope.
- Acceptance duration and review date.
- Authorized approver.
- Triggers forcing rollout stops or extra controls.

Accepting risk does not erase the gap. It documents accountable acceptance for a bounded window and scope.

## 21. Retesting after remediation

Actions close only when evidence confirms the cause is resolved and expected outcomes pass.

### Selecting retest depth

- **Targeted retest:** suits narrow, well-scoped fixes (role permissions or dashboard links).
- **Partial scenario rerun:** fits fixes touching one workflow segment (paging-to-incident handoff).
- **Full exercise rerun:** needed after major changes to decision paths, incident command, or interdependent capabilities.
- **Regression exercise:** verifies new fixes did not break previously passing capabilities.

When risk warrants, have someone independent of the fix owner run the retest using real roles, environments, and conditions.

### Acceptance criteria examples

For a paging gap:

- Alerts deliver to the scheduled primary.
- If primary misses acknowledgement within policy window, secondary is paged.
- Recipients open the matching incident record.
- Audits and timestamps match expectations.
- Zero misrouted alerts reach uninvolved staff.
- Test repeats with primary unavailable.

For a permission gap:

- Role grants exact required resources/actions.
- Authorized users execute required read-only steps.
- Out-of-scope mutations fail (`AccessDenied`).
- JIT/break-glass enforces expiry and audits.
- No excessive privileges introduced.

### Retest records

Document:

- New tool, role, runbook, or config versions.
- Executor and observer.
- Scenario and scope.
- Outcome per acceptance criterion.
- Evidence links.
- Remaining findings or regressions.
- Verdict: verified/partial/failed.

If retest fails, reopen the action or log a linked gap. Never mark verified simply because a change deployed.

## 22. Rating capabilities by level of proof

A useful readiness report distinguishes proven capabilities from unverified assumptions.

Capability maturity levels:

- **Not defined:** lacks requirements or owner.
- **Defined:** policy, process, or design documented.
- **Available:** tools, permissions, or staffing configured.
- **Exercised:** practiced in a controlled scenario.
- **Verified:** meets acceptance criteria with evidence.
- **Sustained:** retested repeatedly or proven across shifts/conditions.

Not every capability requires identical proof. Contact lists can be verified via test calls; data restores require technical drills; on-call sustainability requires reviewing rosters, backups, and concurrent drills.

Never equate "Defined" with "Verified." An existing document does not prove operators can execute it; a declared role does not prove permissions actually work.

## 23. Example: queue backlog drill exposing tool, permission, and skill gaps

An order-processing service uses an event queue. Drill scenario: consumer processing drops, oldest message age climbs, and a database dependency begins throttling. Objectives: detect, coordinate, mitigate, and verify recovery.

### Observed outcomes

- Alerts reached primary on-call, yet the dashboard link opened a generic overview lacking consumer-group filters.
- Secondary received the escalation page, yet lacked permission to view deployment history.
- Responders scaled consumer concurrency before checking DB connection pools, worsening throttling in the test environment.
- Support was unaware an incident was declared and kept opening separate tickets.
- An IC was assigned, yet nobody recorded a decision log.
- Once the dependency recovered, the team checked only consumer pod readiness—skipping queue age and business transactions.

### Gap matrix

| Gap | Category | Severity | Systemic cause |
|---|---|---|---|
| Dashboard lacks filters and alert link broken | Tool/information | Medium | Dashboard ownership/review excluded on-call workflows |
| Secondary lacks read permissions | Access | High | Role templates untested against real triage tasks |
| Scaled concurrency while dependency throttled | Skill/runbook | High | Runbooks lacked pre-checks; training lacked dependency saturation branches |
| Support failed to link tickets to incident | Process/tool | Medium | No incident notification/handoff contract |
| Missing decision log | Staffing/process | Medium | Scribe role unassigned in incident model |
| Checked only pod readiness | Verification skill/runbook | High | Recovery criteria not tied to SLIs and business checks |

### Remediation plan

1. Observability owner adds consumer-group filters and fixes alert links; acceptance requires primary/secondary opening the right dashboard from a test alert.
2. IAM owner adds least-privilege read access to deployment history and pod events; negative tests confirm zero write access.
3. Service owner updates runbooks with DB latency, connection pool, and saturation pre-checks plus concurrency-reduction/circuit-breaker branches.
4. Support lead adds ticket-linking procedures for active incidents and tests notifications.
5. Incident manager adds scribe assignment to role checklists and rehearses decision logging.
6. SRE adds recovery criteria covering processing rate, oldest age, error rates, and synthetic order flows.

### Retest and conclusion

A different on-call rotation reruns the scenario with the secondary acting as primary. They open the right dashboard, check dependencies before choosing mitigation, Support links tickets to the incident, the scribe logs decisions, and the team verifies both queue metrics and test transactions. Negative access tests confirm read-only boundaries.

Actions passing acceptance transition to verified. If an action fixed a dashboard yet skipped retesting from a live alert, it stays "ready for retest." The ORR summary lists proven capabilities, remaining gaps, and test-environment boundaries.

## 24. Drill outcome report

Reports should give service owners and ORR reviewers a clear readiness picture without wading through raw observer notes.

Recommended sections:

1. Executive outcome: passed/failed objectives and readiness impact.
2. Scope: scenario, service, environment, participants, drill type.
3. Expected outcomes: pre-defined criteria.
4. Actual timeline: events, decisions, actions.
5. Evidence: sources, links, timestamps, caveats.
6. Gap summary: categories, severities, root causes.
7. Corrective actions: owners, due dates, dependencies, acceptance.
8. Retest plan/status: verification method and current outcomes.
9. Readiness recommendation: go, conditional go, or no-go per policy.
10. Residual risks: open gaps, approvers, review dates.

### Never mask gaps behind average scores

Composite scores help track trends, yet must never hide an unmet critical capability. Explicitly highlight Critical/High gaps, unverified items, and risk acceptance conditions. If using scores, publish the formula and never substitute it for risk-based evaluation.

## 25. Feeding results into Operational Readiness Review

ORR uses drill evidence to judge whether operations teams can respond under realistic pressure. Reviewers check not only action lists, but evidence quality and retest validity.

| Evidence group | What to inspect | Review question |
|---|---|---|
| Exercise charter | Objectives, scenario, scope, constraints, pass criteria | Did the drill test critical capabilities? |
| Timeline/decision log | Timestamps, owners, decisions, handoffs, actions | Can the response be reconstructed? |
| Tool evidence | Pager, dashboards, bridges, tickets, recovery tools | Do tools work from an operator's view? |
| Access evidence | Roles, scopes, approvals, audits, expiries | Is least-privilege access ready on time? |
| Capability evidence | Skill matrices, training, cross-training, observer notes | Are enough trained responders and backups available? |
| Gap register | Categories, severities, root causes, evidence | Are gaps classified and risk-rated accurately? |
| Action plan | Owners, due dates, dependencies, acceptance criteria | Are accountability and closure clear? |
| Retest evidence | Scenarios, testers, versions, results, regression checks | Have fixes been proven to work? |
| Residual risks | Workarounds, scopes, approvers, expiries | Are open risks properly accepted? |
| Readiness decision | Go/no-go/conditional go and conditions | Does the decision reflect critical gaps and uncertainty? |

### Pre-go-live review questions

- Were drill objectives and pass criteria set beforehand and tied to major failure modes?
- Does the report distinguish tabletops, simulations, and technical drills?
- Were expected and actual outcomes compared using evidence?
- Were gaps categorized across tools, access, skills, staffing, processes, info, environments, and vendors?
- Did findings separate operational gaps from exercise design defects?
- Did analysis explore systemic causes instead of blaming individuals?
- Do Critical/High gaps have owners, deadlines, and acceptance criteria?
- Were access gaps fixed via least privilege with negative tests?
- Do skill gaps have hands-on practice, cross-training, or coverage plans?
- Were deployed actions retested by appropriate individuals?
- Are unverified items called out explicitly in the readiness report?
- Do risk acceptances carry approvers, scope, guardrails, and expiries?
- Does the ORR decision reflect open gaps and evidence limits?

## 26. Common mistakes

- **Writing only "drill succeeded":** fails to show which objectives passed or what evidence backed it.
- **Blaming individuals alone:** overlooks tools, permissions, processes, and docs that drove the mistake.
- **Equating tabletops with technical validation:** talking through steps does not prove permissions or commands execute.
- **Treating untested items as passed:** creates false readiness confidence.
- **Dumping all gaps into "training":** misses real systemic causes.
- **Granting admin access to bypass blockers:** widens blast radius without fixing role design.
- **Fixing dashboards without testing alert links:** responders may still miss the right view during an alert.
- **Closing actions on deployment:** shipping code does not guarantee acceptance criteria pass.
- **Missing owners or deadlines:** findings vanish after meetings end.
- **Relying only on overall scores:** high averages can conceal a critical gap.
- **Not retesting with different people:** hides single-person dependency.
- **Never testing concurrent load:** single-incident drills mask staffing shortages.
- **Omitting environment limits:** extrapolates conclusions beyond what was tested.
- **Indefinite risk acceptances:** temporary workarounds harden into permanent state.
- **Skipping regression checks:** fixing one gap can break another capability.

## 27. Pre-go-live drill gap-comparison checklist

1. Did the drill define clear objectives, scope, roles, baseline, and pass criteria?
2. Were drill format and evidence limitations documented?
3. Do timelines, decisions, actions, and handoffs include timestamps and owners?
4. Was expected-versus-actual mapped for every objective?
5. Do conclusions separate pass, partial pass, fail, and unverified?
6. Were gaps categorized across tools, access, skills, staffing, processes, info, environment, and vendors?
7. Were operational gaps separated from exercise design defects?
8. Does evidence include sources, versions, environments, and proper access controls?
9. Did root cause analysis examine systemic conditions and prior missed detection?
10. Do severities reflect impact, likelihood, workarounds, and critical capabilities?
11. Does each corrective action carry one owner, deadline, dependencies, and acceptance criteria?
12. Were permissions fixed under least privilege with audits, expiries, and negative tests?
13. Do skill gaps have practice, cross-training, and backup plans?
14. Were tools/runbooks/contact maps updated and tested from real operator workflows?
15. Do retests specify appropriate testers, scenarios, versions, and evidence?
16. Were regressions and dependent capabilities checked?
17. Do open gaps have risk approvers, guardrails, and expiries?
18. Does the ORR report state proven capabilities, unverified items, and a go/no-go recommendation?

Comparing drill results against tool, permission, and capability gaps turns raw observations into accountable, verifiable improvements. When expected and actual outcomes are backed by evidence, causes are properly classified, actions have owners, and retests confirm results, organizations gain a much firmer basis to evaluate incident readiness before putting services into production.
