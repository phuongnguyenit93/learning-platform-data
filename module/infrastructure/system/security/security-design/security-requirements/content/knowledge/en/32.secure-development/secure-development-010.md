# Penetration testing

## 1. Objectives and scope

Penetration testing is a testing activity with defined scope and authorization, in which testers actively evaluate whether a subject can bypass controls to produce unauthorized effects. This activity combines system understanding, attack hypotheses, controlled experimentation, and evidence analysis.

The value of a test engagement does not lie in the number of tools or payloads run. Results must show which requirements were verified, which paths can violate them, what impact occurs, and what evidence supports remediation or risk acceptance.

In the **Secure development** chapter, this lesson turns information security objectives and threat models into concrete, measurable, verifiable penetration testing requirements. Scope spans authentication, authorization, data, business state, logging, and recovery, linking findings to architecture and verification criteria across the development lifecycle.

After this lesson, learners will be able to:

- Define objectives, assumptions, assets, and limits of a testing engagement.
- Write rules of engagement clear enough for both testers and operations.
- Build scenarios from security invariants rather than relying solely on bug checklists.
- Collect minimal sufficient evidence to conclude without causing unnecessary impact.
- Document findings, trace root causes, retest, and report limitations.

System names, datasets, thresholds, and timelines in this lesson are learning examples. Adjust them to real risks, environments, and practical capabilities.

## 2. Distinguishing from related activities

### 2.1. Each activity answers a different question

| Activity | Primary question | Typical output |
| --- | --- | --- |
| Threat modeling | Which actors and paths could break security objectives? | Scenarios, boundaries, and requirements |
| Design review | Does architecture place enforcement points properly for requirements? | Gaps and decisions |
| Vulnerability scan or automated DAST | Which signals do tools detect on the reached surface? | Candidate findings and coverage limits |
| Penetration testing | Under defined conditions, can controls be bypassed and with what impact? | Verified findings, violation paths, and evidence |
| Objective-driven adversary simulation | How do defenses detect and respond to an action sequence? | Evidence on target-oriented defense |
| Recovery testing | After failures or incidents, does the system return to a safe state? | Drill results and runbook gaps |

Names may vary across organizations. What must align are objectives, methods, scope, and conclusion criteria. Never use an automated scan report to represent deep authorization and business-logic testing if those were not actually performed.

### 2.2. Starting information level does not solely determine quality

Testing may be organized with minimal information, partial information, or access to documentation and source code:

- Minimal information evaluates selected discovery paths from a specific starting position.
- Accounts and diagrams let effort focus on critical permission boundaries.
- Source code or configs help verify root causes and locate paths hard to reach externally.

Record explicitly what testers were told and granted. Read access to code does not authorize modifying production; login access to one account does not authorize attacking identity providers or third-party infrastructure.

### 2.3. Zero findings does not mean zero risk

Conclusions apply only to the tested scope, time, version, data, and methods. An engagement may miss unreachable flows, rare timing conditions, or disabled features.

Reports must disclose untested areas and reasons. Insufficient-evidence states must be distinguished from verified requirements.

## 3. From threat model to test objectives

### 3.1. Starting with assets and invariants

Suppose a multi-tenant purchasing platform allows creating orders, approving them, and dispatching approved orders to fulfillment systems. The test environment uses synthetic data and a simulated order-receiving service, creating zero real transactions.

Invariants to protect:

- Tenant A users cannot read or edit Tenant B orders.
- Creators cannot self-approve their own orders per project policy.
- Approvals must bind to exact order content and version.
- Editing material fields must invalidate prior approvals per rules.
- Duplicate messages or requests do not create extra dispatched orders beyond contract.
- Revoked permissions do not keep granting new operations past permitted windows.
- Audits provide traceability without containing secrets or excessive data.
- Dependency failures never fall back to disabling checks.

Invariants form the basis of test design. "Test the entire system" is insufficient to define execution or completion criteria.

### 3.2. Writing objectives as verifiable questions

| Vague objective | Verifiable objective |
| --- | --- |
| Test authorization | Verify Tenant A users cannot read, edit, approve, or download Tenant B order documents |
| Test workflow | Verify old-version approvals cannot authorize dispatching modified content |
| Test authentication | Evaluate missing, expired, wrong-context, and revoked credentials across in-scope operations |
| Test API security | Verify client fields cannot alter permissions, owners, or states outside contract |
| Test logging | Confirm critical actions generate audits and test credentials stay out of shared channels |
| Test recovery | Confirm retries or restores do not republish canceled or unauthorized effects |

Each objective ties to assets, subjects, initial conditions, expected outcomes, and impact bounds.

### 3.3. Defining actor assumptions

Testing vantage points may include:

- Unauthenticated user on reachable surfaces.
- Standard user within a tenant.
- User with creation permission lacking approval permission.
- User with approval permission within a defined scope.
- Integration identity with granted permission subset.
- Subject whose session or credential is revoked during a test scenario.

Scenarios assuming compromised credentials must specify which credentials and initial privileges. Never infer permission to test other assets merely because they appear reachable.

## 4. Scope, authorization, and rules of engagement

### 4.1. Scope must be concrete and owned

> **PT-SCOPE-01:** All testing must remain within defined assets, subjects, environments, time windows, and techniques. Newly discovered assets or out-of-scope paths must be logged to adjust scope before interacting further.

Plans must clarify:

- Domains, addresses, ports, apps, and APIs under test.
- Components used solely for login or normal business flows.
- Third-party systems and out-of-scope assets.
- Accounts, roles, tenants, and datasets to use.
- Permitted and excluded techniques.
- Time windows, contacts, and stop mechanisms.
- Caps on traffic, concurrency, objects, and data.
- Handling critical findings or unexpected real data.
- Data cleanup and post-test state confirmation.

Permission to test an app does not extend to email, payment, identity, or cloud providers. Likewise, a redirect to another host does not automatically make that host in scope.

### 4.2. Rules of engagement are an operational contract

Rules must be specific enough for testers to know what to do when surprises occur.

| Item | Example requirement |
| --- | --- |
| Impact limits | Use only synthetic orders; send zero real orders to partners |
| Data evidence | Use markers and test objects; do not bulk-download non-target data |
| Accounts | Use only issued accounts or those allowed to be created in scope |
| Out-of-band interactions | Callback only to controlled collectors |
| Load generation | Within budget only; resource-exhaustion tests excluded from standard scope |
| State mutations | Only on tagged test data; suitable recovery plan in place |
| Persistence | Do not plant long-lived backdoors or unauthorized extra accounts |
| Out-of-scope discoveries | Halt that branch, retain minimal evidence, and notify |
| Emergency contact | Designated recipient, channel, and target response time |
| Reporting | Read permissions, transmission method, retention, and secret handling |

If social engineering, password testing, or high-impact activities are distinct objectives, specify them explicitly. Never treat them as defaults of every pentest.

### 4.3. Stop conditions must be observable

Example stop conditions include:

- Interaction reaching out-of-scope assets.
- Unexpected real data appearing.
- Environment health metrics crossing thresholds.
- Business effects outside synthetic data.
- Responsible authority requests pause.
- Inability to confirm active identity or target environment.

> **PT-STOP-01:** Once a stop condition is confirmed, tools and testers must cease generating new interactions on that branch within the defined limit, notify stakeholders, and handle already-started tasks per plan.

For instance, a project might set a 30-second target to halt new requests. That does not mean queued jobs cancel or prior effects reverse in 30 seconds; define separate rules for those.

### 4.4. Controlling impact at the target application too

Network limits on the tester's machine do not prevent the target app from emailing or calling external systems upon receiving input.

Environments need mocked or sandboxed dependencies, egress restrictions, and background-task monitoring. The goal is proving a violation path via representative effects, not causing real damage to demonstrate an issue.

## 5. Preparing data, identities, and observability

### 5.1. Identity matrix

| Test account | Scope | Purpose |
| --- | --- | --- |
| A-requester | Create orders in Tenant A | Test object permissions and self-approval |
| A-approver | Approve per rules in Tenant A | Test approval constraints |
| A-reader | Read-only on an object subset | Test functional privilege escalation |
| B-requester | Create orders in Tenant B | Test tenant isolation |
| Revoked-user | Intentionally revoked permissions | Test credential and session lifecycles |
| Integration-test | Limited integration privileges | Test permissions and business messages |

Isolate sessions, cookie jars, and tokens. Before critical scenarios, confirm exact active roles and tenants.

Over-privileged accounts destroy boundary evaluation. Testing solely as administrator does not prove standard users are properly restricted.

### 5.2. Synthetic data must carry sufficient semantics

Prepare orders across states: draft, pending approval, approved, canceled, and dispatched. Each object needs clear tenant, owner, and version.

Synthetic data must allow verifying outcomes, such as a distinct marker for Tenant B. Never use real personal data to prove cross-tenant access.

Tag items with engagement IDs to locate created data and support cleanup. Never run a broad "delete all" pattern that might hit out-of-scope objects.

### 5.3. Observing outcomes from multiple sources

Evidence can include:

- Filtered requests/responses.
- Object state via authorized inspection interfaces.
- Audits of permission decisions and state transitions.
- Messages, outbox rows, or calls to simulated dependencies.
- Filtered system logs and correlation IDs.
- Health metrics and stop signals.

One HTTP code cannot support every conclusion. APIs can return errors after mutating state or return success while downstream jobs reject later.

Read permissions for internal evidence must be granted separately. Never access out-of-scope databases or log systems uninvited merely to confirm a suspicion.

## 6. Executing by hypothesis and minimal impact

### 6.1. Formulate a hypothesis before each test branch

A hypothesis should state:

1. Which control may be missing or inconsistent.
2. Which subject could reach it.
3. Data and state conditions.
4. Interactions distinguishing compliant vs. flawed behavior.
5. Minimum evidence to capture.
6. Stop and cleanup conditions.

Example:

> Approval may bind only to order ID while order content stays editable. Using synthetic orders, test whether editing a material field after approval invalidates approval and blocks dispatch.

This hypothesis targets a business invariant directly without requiring harmful payloads.

### 6.2. Distinguishing signals from confirmation

Signals requiring analysis:

- Changing an object ID returns a different response.
- A field hidden in the UI is still accepted by the API.
- Editing data leaves approval status unchanged.
- Repeated requests return multiple successes.
- Audits fail to appear within the initial observation window.

Do not jump to conclusions from a signal alone. A differing response might be a not-found notice; two success responses might represent one idempotent effect.

Verify against synthetic data using proper oracles: durable state, object contents, or effect counts at simulated dependencies.

### 6.3. Prove sufficiently without unnecessary expansion

If one marker inside Tenant B's test document proves Tenant A can read unauthorized data, do not download all Tenant B documents.

If one action on a synthetic object confirms a reader role holds unauthorized write access, do not repeat across every record. Select variants to establish root-cause scope and fix criteria rather than inflating impact just to make reports dramatic.

For potentially disruptive or irreversible findings, stop at sufficiently strong evidence per agreed rules and document verification limits. Never cause major impact just to eliminate every shred of doubt.

## 7. Example: verifying approval and content binding

### 7.1. Architecture to protect

```mermaid
flowchart LR
    R["Tenant A requester"] --> A["API: auth and authz"]
    P["Tenant A approver"] --> A
    A --> O["Order with content revision"]
    A --> V["Approval bound to revision"]
    O --> C["Invariant check before dispatch"]
    V --> C
    C --> Q["Controlled outbox or queue"]
    Q --> W["Worker"]
    W --> S["Simulated order receiver"]
    A --> L["Filtered audit"]
    C --> L
    W --> L
```

Testing must locate what enforces the link between content, approval, and side effects. A lone `APPROVED` status column may fail if content keeps changing.

### 7.2. Learning scenario

In the test environment:

1. Create a synthetic order with a known content revision.
2. Another authorized person approves that exact revision.
3. Make a material edit within test scope.
4. Observe approval validity and dispatch decision.
5. Reconcile revision, content, and received counts at the simulated system.

Designs may lock editing post-approval or allow edits while requiring re-approval. What must be proven is that authorized effects always bind to approved content, without forcing every system to use identical UIs.

> **PT-VERSION-01:** Approvals hold validity only for the decided content or revision. Material content changes must not reuse old approvals to create new effects unless governed by explicitly defined exception rules.

### 7.3. Chained gaps can create greater impact than isolated signals

Suppose testing observes simultaneously:

- The order retains approved status after a material edit.
- Approval is not reconciled against the current revision.
- The worker dispatches new content to the simulated receiver.

That proves an approval-integrity violation path within test data scope. Never split it into minor notes losing sight of combined impact.

Conversely, if you only saw the UI state stay unchanged without proving dispatch accepts new content, record clearly what is known and what remains to verify. Never infer the entire chain succeeded.

### 7.4. Fix requirements must protect invariants

Illustrative defensive logic:

```text
beforeDispatch(order, currentApproval):
    requireOrderBelongsToAuthorizedScope(order)
    requireAllowedWorkflowState(order)
    requireApprovalIsValidForCurrentContent(currentApproval, order)
    requireSeparationOfDutiesRulesStillHold(currentApproval, order)
    commitDispatchIntentWithConcurrencyProtection(order)
```

Pseudocode does not confer atomicity. Designs must define how content is prevented from changing between check and dispatch-intent commit, plus handling of retries and stale messages.

Retesting should cover content edits, duplicate dispatches, concurrent cancellations, and worker reruns rather than merely checking if the UI hid an edit button.

## 8. Key testing dimensions beyond the example

### 8.1. Authentication and permission lifecycles

Evaluate missing, expired, wrong-audience, or revoked credentials against real mechanisms. Do not test only the login form.

Example:

> **PT-REVOKE-01:** Within defined new operations, permission revocation must take effect within at most 60 seconds from confirmation by the authoritative source. Sessions, caches, and integration paths must obey that limit.

Handling open sessions, queued jobs, or in-flight effects needs separate rules. Never assume already-downloaded data can be recalled or completed calls undone.

### 8.2. Object and functional authorization

Test both axes:

- Subject authorized for action type yet wrong object or tenant.
- Subject able to read object yet unauthorized to execute action.

Read, edit, download, status, rerun, and cancel endpoints may all require checks. Unguessable IDs do not replace authorization.

Attributes like tenant, creator, approver, or state never become facts merely because clients send them.

### 8.3. Inputs, communications, and configuration

Depending on risk, inspect input handlers, file uploads, URLs, browser rendering, proxies, and administrative surfaces.

Methods must stay bounded to expected evidence and environment:

- Synthetic data to test query semantics.
- Harmless markers and test browsers for rendering contexts.
- Controlled collectors for out-of-band interactions.
- Bounded test file sizes and contents.
- Admin access probes from authorized vantage points.

A missing header or input quirk is a fact needing context. Findings must explain impact and conditions rather than pasting tool messages.

### 8.4. Asynchrony, duplication, and concurrency

Examine duplicate requests, delayed messages, worker retries, and concurrent state transitions.

> **PT-STATE-01:** Approved duplicate or concurrent tests must create zero effects exceeding business rules. Conclusions must reconcile durable state and simulated dependencies rather than counting success responses.

Bounded concurrency testing does not prove every race condition is gone. It yields evidence for tested scenarios and flags whether deeper consistency reviews are needed.

Under async handling, define observation windows and completion states. Seeing no immediate effect does not prove no effect occurs later.

### 8.5. Logging and operational response

Testing can verify:

- Permission decisions and state transitions have proper audits.
- Key events link to identities and objects.
- Secrets or sensitive data do not enter shared logs.
- Alerts reach right recipients within defined deadlines.
- Runbooks identify relevant workloads, credentials, and data.

Finding vulnerabilities and evaluating detection capability are distinct goals. If alert evaluation is in scope, specify conditions, channels, and timelines; never declare detection poor when that objective was never designed.

Never disable audits or weaken protective policies just to cut noise. If test environments need custom settings, record consequences for conclusions.

## 9. Evidence, reporting, and finding management

### 9.1. Collecting minimal sufficient evidence

> **PT-EVID-01:** Evidence must suffice to reproduce or verify findings on authorized targets without expanding access to out-of-scope credentials, data, or systems.

Records should include:

- Finding ID and related requirements.
- Build, configuration, environment, and timestamp.
- Starting position, logical identity, role, and tenant.
- Data conditions and required steps.
- Filtered requests/responses or evidence references.
- Expected vs. observed outcomes.
- Confirmed impact and parts that remain hypotheses.
- Design or implementation root cause if grounded.
- Priority, owner, and retest criteria.

Screenshots, logs, traces, and reproduction requests may contain tokens or sensitive data. Classify, restrict read access, and sanitize before sharing.

Never attach live valid credentials so others can "test quickly." Use placeholders and controlled identity provisioning for reproduction.

### 9.2. Writing findings by scenario and impact

Illustrative example:

> **F-PT-03 — Old approval can still authorize dispatching modified order content.** With synthetic orders in Tenant A, the requester edits material fields after the approver approved a prior revision. The system still lets the worker send new content to the simulated dependency without a matching approval. The test path shows the content-binding approval invariant is unenforced at effect publication.

Evidence must reconcile before/after revisions, approval records, and outbound calls to the simulated system. A UI status screenshot alone cannot confirm full impact.

Remediation proposals should name the invariant and enforcement point: bind approvals to content, invalidate upon edit, and guard against races before dispatch. "Strengthen input validation" misidentifies the root cause.

### 9.3. Severity and confidence are distinct attributes

Severity evaluates impact, reachability, data scope, initial privileges, and recoverability. Confidence evaluates evidence quality.

An unverified high-potential signal requires priority clarification rather than turning into a confirmed incident. A confirmed narrow-scope finding likewise should not be inflated just for emphasis.

When using technical scoring scales, add business context. Never use one score in place of explaining who can do what and which assets are affected.

### 9.4. Distinguishing test outcomes

Useful statuses include:

- Confirmed finding.
- Signal needing verification.
- Not reproducible under current conditions.
- False positive with explanatory evidence.
- Scenario passed criteria within tested scope.
- Untested or restricted.
- Halted due to operational conditions.

Not reproducible does not mean false positive. Sessions, data, revisions, timing, or paths may differ.

A finding closed via risk acceptance must also not be reported as "fixed." Keep technical status separate from governance decisions.

### 9.5. Reports must serve multiple readers

Executive sections highlight key impacts, scope, limits, and needed decisions. Technical sections retain evidence, conditions, and verification criteria.

Inventories of tested operations and boundaries clarify coverage. Request counts or engagement days do not measure assurance.

Credentials, sample data, or sensitive details must be shared under defined permissions and retention. Report repositories must not become new leak sources.

## 10. Requirement traceability, remediation, and retesting

### 10.1. Reference matrix

| Requirement ID | Risk | Control or test point | Typical acceptance criteria |
| --- | --- | --- | --- |
| PT-SCOPE-01 | Exceeding testing authority | Plan and target controls | New assets or out-of-scope redirects are not auto-tested |
| PT-STOP-01 | Out-of-budget impact | Runners, orchestrators, and monitors | Stop trigger halts new probes on schedule; running tasks handled per plan |
| PT-TENANT-01 | Cross-tenant access | APIs, files, and object states | Tenant A account cannot read or edit Tenant B test data |
| PT-ROLE-01 | Functional escalation or self-approval | Permission matrix and workflow | Requesters or readers cannot perform forbidden actions |
| PT-VERSION-01 | Unbound approval content | State transitions and dispatch point | New content cannot reuse old approvals against rules |
| PT-STATE-01 | Duplicate effects and races | APIs, queues, workers, and simulated deps | Effects never exceed invariants in defined scenarios |
| PT-REVOKE-01 | Privileges linger past limit | Sessions, caches, and authz points | New actions denied past chosen revocation window |
| PT-OBS-01 | Missing audits or data leaks | Logs, audits, and alerts | Events traceable; canary secrets absent outside policy |
| PT-EVID-01 | Evidence increases risk | Report store and sharing flow | Reproduction requests omit live credentials; scoped read rights |
| PT-RETEST-01 | Closing under-fixed findings | Retest process | Original scenario and related variants pass on target build |
| PT-RESTORE-01 | Test data/tasks keep causing effects | Cleanup and recovery runbook | Data, accounts, and jobs handled per plan without missed external effects |

Additional IDs need full specs with owners, deadlines, evidence, and scope. Tables do not replace detailed behavioral specs.

### 10.2. Fix root causes instead of blocking symptoms alone

An authorization bug can span multiple endpoints sharing one service. A workflow flaw can span APIs, retry jobs, and support tools.

Remediation teams must locate shared root causes and blast radius. Blocking one request pattern at a proxy reduces one access vector yet does not prove business layers preserve invariants.

Recommendations should distinguish:

- Temporary impact-limiting mitigations.
- Root-cause changes.
- Actions for already-affected data, credentials, or side effects.
- Regressions to maintain.

### 10.3. Retest criteria

> **PT-RETEST-01:** Findings are confirmed remediated only when the violating scenario no longer succeeds on the defined build and configuration, related paths are verified across root-cause scope, and legitimate behavior keeps working.

For the approval example, check:

- Material content edits after approval.
- Self-approval or wrong roles.
- Replaying old messages.
- Editing or canceling concurrently with dispatch.
- Valid create, approve, and dispatch flow.

If differing environments or missing data block reproduction, state limits clearly. Never cite "endpoint stopped returning old response" as proof of fix if the change came from an expired session.

### 10.4. Release decisions and residual risks

Decisions weigh findings, untested areas, confidence, mitigations, and project policy—not merely new finding counts.

Risk acceptance requires scenario, assets, rationale, authority, scope, expiration, and monitoring plan. Testers hold no automatic authority to accept risks simply by authoring reports.

Legacy findings are not automatically exempted. If they still violate release conditions, remediate or issue an explicit risk decision.

## 11. Embedding penetration testing in the development lifecycle

### 11.1. Preparation from requirements and design phases

Identify invariants and scenarios needing verification prior to implementation. Design synthetic data generation, tenant separation, state observability, and audit correlation.

If requirements cannot be verified via interfaces, pick alternate evidence from reviews, configs, or drills. Do not force a pentest to answer every question about keys, backups, or build provenance.

### 11.2. Once integrated builds exist

Testing needs builds stable enough to traverse key flows. Accounts, fixtures, mocked dependencies, and stop mechanisms must be ready.

Sensitive changes can receive focused testing. Scope covers impacted assumptions and related paths, not merely the new endpoint.

Artifact, config, and policy identifiers tie findings to real software. Testing an old build does not prove a new build passes.

### 11.3. Post-fix and in operations

Preserve discovered scenarios as regressions at appropriate layers. Repeating every manual test on every commit is unnecessary, yet never let same-cause defects return unchecked.

Re-evaluate testing when changing permission models, approval flows, tenants, identity sources, proxies, APIs, dependencies, or recovery processes. Real incidents can also shift hypotheses and objectives.

If part of testing touches serving environments, enforce dedicated scope and controls. Permission to test in isolation never carries over to production.

### 11.4. Measuring effectiveness by risk reduction

Useful metrics include:

- Rate of critical risk scenarios with evidenced results.
- Unverified boundaries or operations remaining.
- Verification, remediation, and retest times by impact tier.
- Rate of root causes fixed across related paths.
- Expired exceptions.
- Recurring defects sharing root causes.
- Traceability among requirements, findings, and regressions.

Never use "zero findings" or "as many findings as possible" as sole targets. Both incentivize dishonest reporting or unnecessary impact.

## 12. Applied exercise

A multi-tenant platform lets users create delivery-change requests, approve them, and send them to partners. The dev team ran scanners and wants a pre-release penetration test.

Develop:

1. Assets, subjects, and at least six security invariants.
2. Test objectives alongside initial privilege assumptions.
3. Scope, exclusions, rules of engagement, and stop conditions.
4. Identity matrix across two tenants plus synthetic data across states.
5. Six hypotheses, including cross-tenant access, self-approval, post-approval edits, and duplicate messages.
6. Minimum evidence confirming each hypothesis without creating real effects.
7. One sample finding with conditions, impact, root cause, and closure criteria.
8. Traceability matrix from requirements to enforcement points and retesting.
9. Data cleanup, active-task handling, and recovery verification plan.

The plan must explain who is allowed to test what, what evidence confirms a violation path, and what bounds conclusions. When answers link risks, architecture, and measurable behavior, penetration testing becomes a verifiable part of security requirements across the development lifecycle.
