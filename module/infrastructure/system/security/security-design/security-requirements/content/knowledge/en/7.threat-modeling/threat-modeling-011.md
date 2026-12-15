# Threat Model Review

## 1. Lesson Objectives and Scope

A **threat model review** is the activity of reviewing a threat model to determine whether it accurately reflects the examined system slice, considers key harm paths, and links them with appropriate treatments and evidence.

A neat diagram or a long list of threats is insufficient to conclude a model is useful. Reviewers must understand assumptions, data flows, privileges, and limits of conclusions.

In the **Threat modeling** chapter of the security requirements module, this activity connects:

- Protection goals with assets and business consequences.
- Architecture with threat sources, preconditions, and harm paths.
- Threats with concrete, measurable security requirements.
- Requirements with configurations, tests, and evidence.
- Residual risks with accountability and treatment decisions.

After this lesson, you can prepare a review package, lead structured reviews, document properly scoped findings, and define re-verification conditions. This lesson also clarifies why "threat model reviewed" does not equate to "the system is secure."

Roles, severity levels, and time thresholds in examples are **illustrative conventions** requiring organizational confirmation before adoption.

## 2. What to Review and How Far Conclusions Reach

### 2.1. Four Question Groups

One way to structure a review:

| Group | Core Question | Desired Output |
| --- | --- | --- |
| Right target | Does the model describe the exact system, version, and scope? | Clear scope, components, flows, and assumptions |
| Sufficient harm paths | Were key actors, assets, privileges, or flows missed? | Justified threat scenarios and documented gaps |
| Fit treatment | Do controls address the actual harm mechanism? | Clear requirements, enforcement points, and limits |
| Sufficient evidence | On what basis do we trust requirements are met? | Verification tests, evidence, and unverified portions |

This is a practical grouping used in this lesson, not a mandatory certification process.

### 2.2. Distinguishing Reviews from Other Activities

| Activity | Focus | Limits |
| --- | --- | --- |
| Threat model review | Fit and justified completeness of the model and threat treatments | Does not prove every control runs accurately |
| Code review | Design and behavior expressed in code | May miss live configs, data, and operational routes |
| Security testing | Behavior observed under test conditions | Does not automatically cover all paths or versions |
| Configuration review | State of deployed mechanisms | Insufficient to prove business logic or full coverage |
| Operational drills | Detection, response, recovery in scenarios | Conclusions must stay bound to tested conditions and incident types |
| Release decision | Whether deployment is allowed under defined conditions | Depends on project governance and authority |

These activities support each other. A review may request extra tests or configuration checks, yet must never record passing outcomes before that work runs.

### 2.3. Separating Three Conclusion Levels

1. **Design-grounded model:** paths and requirements are explained within scope.
2. **Evidence of control implementation:** relevant configurations or implementations exist.
3. **Verified behavior:** tests and drills show outcomes under explicitly stated conditions.

For example, a diagram node saying "check permissions" aids understanding design. It does not prove every endpoint invokes that check.

Review conclusions must state which level has been reached, which evidence was inspected, and what remains unverified.

## 3. When Should a Review Occur?

Reviews can happen at these milestones:

- When initial design is concrete enough to analyze.
- Before changes to identity, permissions, or sensitive data.
- When adding APIs, download paths, exports, workers, or integrations.
- When changing administrative domains, networks, storage, or providers.
- When changing backup and recovery plans.
- Before release milestones per project governance.
- After incidents or findings show the model missed a harm path.
- Periodically proportionate to rate of change and impact.

Do not wait until the system is finished to review. Early reviews uncover missing requirements before architecture hardens.

Conversely, review conclusions on an old design do not automatically cover a new data path. Define which changes invalidate conclusions and trigger re-review.

## 4. Preparing the Input Package

### 4.1. Required Information

| Input | Minimum Content | Why Needed |
| --- | --- | --- |
| Scope and version | Features, environment, data, exclusions | Prevents conclusions exceeding inspected target |
| Use cases and business rules | Who can do what, on which resources, in which states | Separates valid behavior from out-of-scope behavior |
| Assets and classification | Data, identities, configs, logs, backups, owners | Establishes consequences and protection needs |
| DFD or equivalent | Components, stores, flows, trust boundaries | Locates entry, exit, and privilege-shift points |
| Threat list | Source, event, preconditions, asset, impact | Avoids bare lists of attack-technique names |
| Controls and requirements | IDs, scope, enforcement points, criteria | Evaluates fit and verifiability |
| Assumptions and dependencies | Identities, keys, time, shared services, operations | Identifies conditions that could break the model |
| Existing evidence | Configs, test results, drills, limits | Distinguishes design intent from verified status |
| Changes since last time | New flows, new rights, new data, fixed findings | Focuses effort where risk shifted |
| Open tasks and decisions | Owners, deadlines, exceptions, risk acceptances | Clarifies unresolved items |

Not every document needs to be lengthy. Provide enough information to answer core questions and connect items together.

### 4.2. Handling Missing Inputs

If permission sources or download routes lack descriptions, proceed with independent sections while recording gaps and follow-up actions.

Never force an entire review to "pass" just to wrap up a meeting. Also do not stall all analysis solely because a minor detail is unclear.

Missing inputs directly affecting conclusions must appear in the report. Example:

> Cannot conclude on end-to-end permission revocation because the export store's file-serving interface lacks documentation.

### 4.3. Protecting Review Artifacts

Threat models and findings can expose system structure, weaknesses, and privilege scopes. Restrict viewer access, keep version control, and omit live secrets from records.

Evidence should use synthetic data or sanitized references. Tokens, passwords, and private keys never need to appear in documentation to prove a design point.

## 5. Assigning Roles and Responsibilities

| Role | Key Contribution |
| --- | --- |
| Business or data owner | Confirms assets, consequences, and usage rules |
| Designers, developers | Explain flows, constraints, and control enforcement points |
| Operations, platform | Clarify configs, actual privileges, monitoring, and recovery |
| Testing | Proposes tests, data, and evidence |
| Security reviewer | Challenges assumptions, harm paths, and control adequacy |
| Risk treatment owner | Tracks actions and proposes decisions |
| Authorized decision maker | Accepts scope, risk, or conditions per project governance |

Each role need not map to a separate individual in every team. High-consequence areas still need appropriate independence per defined governance.

Reviewers do not become owners of every risk. Developers also do not automatically hold authority to accept every business consequence.

Every finding needs an assignee, verifier, and decision maker if residual risk remains.

## 6. Conducting a Structured Review

### 6.1. Confirm Scope First

State explicitly whether reviewing design or deployed environments, which version, and which changes.

Verify protection goals and rules. If "graders can view results" omits class, grading period, or assignment rules, clarify before concluding permission mechanisms suffice.

### 6.2. Trace Data Flows

Follow inputs through processing, storage, outputs, and support flows:

- Who supplies data and which fields can they alter?
- Where is identity verified?
- Which actions and resources bind to permissions?
- Which components can be called directly, bypassing prior tiers?
- Where else is data stored—caches, temp files, logs, or exports?
- Do undocumented paths exist in practice?
- When restoring data, what returns from the past?

DFDs are helpful inputs, yet arrow labels are not proof of controls. "Authenticated request" requires explaining the mechanism and trusted source.

### 6.3. Examine Actors and Preconditions

Look beyond unauthenticated outsiders. Consider users holding valid roles operating out of scope, hijacked sessions, service identities, operator mistakes, and failing dependencies.

For each scenario, ask what privileges the actor needs and which paths they can reach. Never assume every actor holds admin rights or every internal component is trustworthy.

### 6.4. Evaluate Treatments

Tie each measure to the harm mechanism:

- What does it prevent?
- Which scope does it limit?
- Which part does it detect or recover?
- What does its effectiveness depend on?
- Which behaviors remain feasible?

Encryption does not fix broken authorization. Auditing does not block the first unauthorized access. Backups do not retract disclosed data. Reviews must surface these limits in treatment rationales.

### 6.5. Close with Concrete Actions and Bounds

Never end merely with "everyone agrees." Summarize:

- Reviewed scope and unreviewed portions.
- Findings, assumptions, and open questions.
- Required requirements or changes.
- Assignees and verification criteria.
- Residual risks and decision venues.
- Model version needing updates.

## 7. Topic-Based Review Question Set

| Topic | Questions to Ask | Warning Signs Needing Deeper Analysis |
| --- | --- | --- |
| Assets and data | Were credentials, personal data, configs, or copies missed? | Only primary databases listed |
| Identity | Who issues, verifies, and revokes; do intake points share semantics? | Only says "uses central login" |
| Authorization | Permissions by what resource, action, and timing? | Checks only generic role or UI only |
| Service identities | Can technical rights expand an initiator's request? | Worker holds broad rights without job scope |
| Async flows | What happens if permissions change while queued or running? | Checked only at job creation |
| Output data | Are there headers, previews, caches, exports, or direct download routes? | DFD ends at API without depicting file delivery |
| Audit | Which events log, where, for how long, and who can edit? | "Full logging" with no field list |
| Resource limits | Limits per request, user, job, and system-wide? | Caps only output size |
| Recovery | Do data, keys, and permissions return to accurate states? | Confirms only backup existence |
| Dependencies | Could one shared fault defeat both prevention and recovery? | Same identity can wipe live data and backups |
| Evidence | Do results match examined version, environment, and path? | Reuses old results for new flows |
| Residual risk | What can still cause harm and who decides? | Labeled only "low" without rationale or conditions |

This table aids questioning rather than replacing system-specific analysis. You do not need a finding for every row if clear answers and evidence exist.

### 7.1. Reviewing Risk Assessments

For each scenario, check:

- Are impacts tied to business and data classification?
- Does likelihood state reachability and existing controls?
- Is current state separated from expected post-fix state?
- Is one control double-counted for the same effect?
- Are low ratings backed by evidence or merely lack of knowledge?
- Do conclusions account for dependencies and combined risks?

When using ordinal scores, uphold definitions. Never interpret scores as real probabilities or risk-reduction percentages without proper models.

### 7.2. Reviewing Assumptions

An assumption should state:

- Concrete content.
- Why it matters.
- Evidence or verification method.
- Accountable owner.
- Impact if false.

For example, "worker reads only assigned data" requires explaining scoping and check mechanisms. Never accept it simply because the worker runs on an internal network.

## 8. Running Example: Reviewing a Report Export Change

### 8.1. Context

A learning platform includes grade-export functionality. A new design transitions from synchronous delivery to:

1. Job-creation API.
2. Queue.
3. File-generation worker.
4. Export storage repository.
5. Download interface.

Reports include academic grades and some learner identifiers. Staff may export data only within assigned scope.

All descriptions, IDs, and findings here are **hypothetical for learning purposes**, not real system review outputs.

Assumed input package:

- Old model showed only the API returning reports directly.
- New design adds queue, worker, and download path.
- Existing permission requirements focus mainly on job creation time.
- Job format does not fully specify initiator origin and scope.
- A logging note says "log entire requests for debugging."
- Recovery targets exist, yet post-recovery current-permission sources are unclear.

Thus, review must go beyond reading the old model. Compare against changes and identify parts needing re-modeling.

### 8.2. Diagram for Prompting Questions

```mermaid
flowchart LR
    U["User"]
    I["Identity service"]
    A["P1 Job-creation API"]
    Q[("Queue")]
    W["P2 Worker"]
    D[("D1 Grades and assignments")]
    S[("D2 Export store")]
    T["P3 Download interface"]
    L["Audit service"]

    U -->|"F01 Session and request scope"| A
    A -->|"F02 Verification request"| I
    I -->|"F03 Verification result"| A
    A -->|"F04 Permission query"| D
    D -->|"F05 Assignments"| A
    A -->|"F06 Job"| Q
    Q -->|"F07 Job and context"| W
    W -->|"F08 Report query"| D
    D -->|"F09 Report data"| W
    W -->|"F10 Export file"| S
    A -->|"F11 Job ID and download ref"| U
    U -->|"F12 Session and download request"| T
    T -->|"F13 File request"| S
    S -->|"F14 File content"| T
    T -->|"F15 Report"| U
    A -->|"F16 Job-creation audit"| L
    W -->|"F17 Processing audit"| L
    T -->|"F18 Download audit"| L
```

The diagram focuses on the export chain. Admin, retention, and recovery require additional description within respective review scopes.

Omitting a permission-check arrow from P3 in the diagram does not prove P3 skips runtime checks. It shows the model fails to explain that source and mechanism. Reviewers must ask, confirm, then update the model or log a finding.

F07 mentions "context" without saying who creates it, whether it can be tampered with, and how it is verified. That is critical when the worker holds broader technical read access than the initiator.

### 8.3. Walking Through Permission-Change Timings

Users can lose privileges:

- Before jobs enter the queue.
- While jobs sit queued.
- While workers read data and build reports.
- After files are stored yet prior to download.
- While holding stale sessions or download references.

Reviews must establish where permissions are checked and whether revocation deadlines hold at points actually serving data.

Saying "checked permissions at job-creation API" leaves subsequent stages unanswered.

### 8.4. Hypothetical Findings

| ID | Hypothetical Observation | Finding Type | Why It Matters |
| --- | --- | --- | --- |
| RV-01 | Old model lacks F06 through F15 | Model lags behind changes | May miss permissions, copies, and delivery paths |
| RV-02 | Requirements check permissions only at job creation | Missing timing specification | Revoked users may still receive reports if later points skip checks |
| RV-03 | Initiator origin and scope in F07 undefined | Unresolved design assumption | Worker might trust unverified data or broaden scope |
| RV-04 | Logging does not restrict collected fields | Missing audit data-protection requirement | Sessions, tokens, or contents could copy into logs |
| RV-05 | No plan to apply current permissions post-recovery | Design and verification gap | Old backups could revive revoked permissions |

This table does not assert leaks exist, workers trust forged data, or P3 skips checks. Those conclusions require implementation or test evidence.

RV-01 can close by updating the model, which does not close RV-02 and RV-03. Each finding carries its own cause and verification criteria.

## 9. Writing Actionable Findings

### 9.1. Structure of a Finding

| Field | Content |
| --- | --- |
| ID and title | Concrete issue, avoiding bare "insecure" |
| Scope | Component, flow, version, and environment |
| Observation | What was seen in docs, configs, or tests |
| Evidence | References, conditions, and bounds |
| Scenario and impact | What could happen and consequences |
| Unknowns | What cannot yet be confirmed |
| Requirement or change | Behavior needing assurance |
| Priority | Per project criteria, with rationale |
| Owner | Person or team resolving |
| Verification criteria | Evidence sufficient to conclude resolution |
| Status | New, in progress, awaiting verification, or closed with reason |

Distinguish "undocumented in design" from "confirmed missing in behavior." Both may connect yet require different evidence.

### 9.2. Example Finding RV-02

> **Observation:** export requirements specify checking permissions only at job creation. No rules exist for F07 and F12–F15 when permissions change afterward.
>
> **Risk:** a formerly authorized user could receive outputs post-revocation if the worker or download interface relies solely on stale decisions.
>
> **Limits:** no test results or configs yet prove actual runtime behavior.
>
> **Action required:** define permission sources, checkpoints, and end-to-end revocation bounds; add requirements and design for jobs and download routes.
>
> **Verification:** test revocations while queued, running, and post-generation; test stale sessions and download refs; check behavior at all delivery points.

This framing clarifies needed work without overclaiming.

### 9.3. Prioritizing Resolution

Group according to project governance:

- Issues blocking compliance conclusions within affected scope.
- Issues needing further verification to gauge impact or feasibility.
- Documentation improvements making models clearer and maintainable.

Do not treat this grouping as a universal standard across all organizations. Release decisions and acceptance authority must follow established governance.

A documentation omission can mask major impact. Conversely, not every wording flaw equals an unauthorized access path.

## 10. Turning Findings into Verifiable Security Requirements

### 10.1. Criteria for a Good Requirement

Requirements should state:

- Data, functional, and environmental scope.
- Responsible actor or component.
- Mandatory or prohibited behavior.
- Observable conditions and outcomes.
- Thresholds for timing, size, or counts where relevant.
- Verification methods and evidence.
- Links to threats or findings.

Template:

> For [scope], [component] must [behavior] when [condition], achieving [outcome or threshold]. Verify by [tests] and store [evidence].

Reviewers need not dictate every implementation detail. Ensure objectives and pass criteria are clear enough to evaluate options.

### 10.2. REQ-TR-01 — Authentication and Revocation at All Data Delivery Points

P1 and P3 must verify identity, status, and credential usage purpose on every path not approved as public.

In the example, once a session is revoked at the authoritative source, all report delivery routes must stop accepting it within at most 5 minutes. Measure from that revocation timestamp to live enforcement at intake points.

- Related: RV-01, RV-02.
- Verification: invalid, expired, revoked sessions; stale sessions and download refs at P3.
- Passing result: zero endpoints serve data past the bound.
- Evidence: intake list, configuration, revocation timestamps, and test outcomes.

Individual token or cache lifetimes alone do not prove end-to-end bounds. Time between session hijack and detection also sits outside the 5-minute bound unless covered by separate requirements.

### 10.3. REQ-TR-02 — Preserving Accurate Permissions Across Jobs and Delivery

P1 must establish initiator from verified identity. Job scope must bind to permissions over allowed data and report fields from authoritative sources.

P2 must use service credentials solely within permitted scope, never expanding requests via technical privileges. P3 must verify recipient still holds permission for corresponding data before delivery, per defined revocation bounds.

- Related: RV-02, RV-03.
- Verification: tamper with initiator field, request unassigned data, alter permissions while queued/running and prior to download.
- Passing result: out-of-scope data, fields, or recipients receive nothing; valid jobs finish per policy.
- Evidence: job contract, permission source, test matrix, and output state.

If permissions change during file generation, define cancellation, discarding, or output restriction. Removing jobs solely from UI lists fails if download paths stay active.

### 10.4. REQ-TR-03 — Protecting Exports and Data Lifecycle

Files in D2 must reside in approved systems protected at rest and in transit per confirmed policy. Access must tie to appropriate identity and permissions; no public routes outside usage scope.

Retention, temp-file cleanup, caches, and expired files must follow data-purpose rules. Download references must never expose unnecessary tokens or secrets.

- Related: RV-01, RV-02.
- Verification: unauthorized direct access, using another user's reference, cache tests, and inspecting storage configs.
- Passing result: zero out-of-policy exports served; actual lifecycles match requirements.
- Evidence: storage inventory, active policies, and results.

Reviews must distinguish storage protection from business authorization. Enabling encryption does not stop unassigned staff from receiving reports.

### 10.5. REQ-TR-04 — Selective Auditing and Sufficient Evidence

F16, F17, and F18 must emit events containing reference identity, job or resource ID, action, timestamp, and outcome. Omit full tokens, passwords, and full report contents.

In the example, events reach the central store within at most 5 minutes. Audit edit and delete rights must be separated from routine application-ops identities per confirmed policy.

- Related: RV-04.
- Verification: valid, denied, and mid-flight error operations; use tagged synthetic canary data to hunt disallowed log contents.
- Test halting forwarders to confirm buffering, alerts, and behavior of affected operations per chosen requirements.
- Evidence: field lists, timing measurements, permission checks, and fault outcomes.

Replace "log full requests" with purposeful event contracts. Inspect proxies, traces, and error reporters too—not only application logs.

### 10.6. REQ-TR-05 — Restoring Accurate Data and Permission States

Under the example's agreed primary-store loss scenario, the service must meet an RPO of at most 15 minutes and RTO of at most 60 minutes while enforcing current permissions before reopening data delivery paths.

RPO targets maximum pre-incident data loss. RTO here measures from incident declaration until valid functions operate with verified data and permissions.

Sources establishing valid accounts, assignments, sessions, and download references must be described. Never assume old backup permissions are valid unverified.

- Related: RV-05.
- Verification: take backup, revoke permissions, invalidate sessions, modify mock data, and restore from old backup.
- Passing result: revoked rights fail; data matches scope; timing and data loss stay within scenario targets.
- Evidence: permission-source design, key dependencies, drill logs, timestamps, and post-recovery permission matrices.

Without trustworthy state sources, adopt approved re-confirmation or restriction methods. Never broaden privileges just to meet recovery time targets.

## 11. Defining Required Evidence

### 11.1. Evidence Layers

| Layer | Example in Export Feature | What to Avoid |
| --- | --- | --- |
| Design | Updated DFD, initiator origin, permission checkpoints | Treating "checked" arrow labels as proof of execution |
| Implementation | Intake and processing points enforce needed mechanisms | Inspecting one route while missing alternate download paths |
| Configuration | Export store rights, worker identity, caches, lifetimes | Substituting planned config for running config |
| Behavior | Permission tests at creation, execution, and download | Testing only happy paths |
| Operations | Revocation, audit drops, recovery | Generalizing one drill to every disaster |

Evidence can support multiple findings, provided supported portions are explicit. One P3 test result does not verify F07 scope provenance.

### 11.2. Verification Matrix for Permission Changes

| Scenario | Points to Observe | Expected Result |
| --- | --- | --- |
| Unassigned user creates request | P1 and job data | Zero out-of-scope jobs created |
| User alters initiator field | P1, F06, and F07 | Principal spoofing prevented |
| Access lost while job queued | P2 and P3 | Zero data delivered outside active decisions |
| Access lost while worker runs | Generated file, status, and P3 | Output handled per policy; zero unauthorized delivery |
| Access lost after file exists | P3, old references, and caches | Revocation meets end-to-end limits |
| Authorized user downloads | P3 and returned content | Receives exact data without scope expansion |
| Restored from stale backup | Permission source, sessions, and P3 | Revoked privileges do not reactivate |

Tests must use synthetic data and permitted environments. Records preserve timestamps, versions, and conditions so others can interpret results.

### 11.3. Missing Evidence Must Be Explicitly Noted

A finding may be resolved regarding **design documentation**, while runtime behavior still awaits testing.

Example:

> RV-01 has an updated DFD covering worker, export store, and download interface. RV-02 awaits revocation verification on download paths; insufficient basis to conclude REQ-TR-01 is met in release environments.

Never merge both into "all passed." Preserve each requirement's acceptance conditions.

### 11.4. Handling Disagreements

If one side argues worker rights suffice while another worries initiator spoofing, separate:

- Confirmed observations.
- Divergent assumptions.
- Impact if assumptions fail.
- Tests or changes needed to resolve.

Never substitute voting for behavioral evidence. Also do not block logging open tasks while waiting for unanimous agreement on every detail.

## 12. Summarizing Review Results

### 12.1. What Should a Report Contain?

A concise yet complete report includes:

1. Review ID, version, and date.
2. Scope, environment, and changes.
3. Participants and roles.
4. Reviewed docs, configs, or results.
5. Key assumptions and exclusions.
6. Findings, tasks, owners, and verification conditions.
7. Requirements backed by evidence vs. lacking sufficient evidence.
8. Residual risks, exceptions, or decisions needing authorized resolution.
9. Properly scoped conclusion and re-review triggers.

Avoid copying the entire threat model into the report. Reference exact versions so readers do not apply conclusions to other models.

### 12.2. Usable Conclusion Statements

Depending on project governance, state:

| Illustrative Conclusion | Meaning |
| --- | --- |
| Reviewed within scope; evidence satisfies defined conditions | Explicitly states conditions, evidence, and residual risk |
| Reviewed; open items impact conclusion | Lists exact missing requirements, scope, and verifications |
| Partially reviewed | Insufficient inputs to conclude on key remaining areas |
| Significant model rework required before continuing review | Current model fails to explain system or changes |

These are not universal certification statuses. Projects may use different labels while keeping limits and coverage explicit.

### 12.3. Example Appropriate Conclusion

> Reviewed async export changes at the design level, covering job-creation API, worker, export store, and download interface. The model needs initiator provenance, permission checkpoints across privilege changes, and audit policies. No behavioral evidence yet proves end-to-end revocation bounds are met. Restoring current permissions remains an open design question. Requirements REQ-TR-01 through REQ-TR-05 and verification criteria track resolution.

This conclusion neither claims a live leak was found nor asserts all exploitable flaws are confirmed. It accurately states what was inspected and next steps.

### 12.4. Residual Risk and Exceptions

Some harm paths may persist after controls. Explicitly state:

- Which paths remain feasible.
- Consequences and conditions.
- Evidence and confidence level.
- Accountable owner and decision authority.
- Monitoring conditions and review expiration.

Accepting risk does not turn failing tests into passes. Time-bound exceptions, if permitted by governance, must link explicitly to requirements, scope, and conditions.

Reviewers supply assessments and evidence; they do not unilaterally waive conditions beyond their authority.

## 13. Tracking Resolution and Re-Reviewing

### 13.1. Verifying Against Each Finding's Criteria

A resolution loop:

1. Assigned team updates design, requirements, code, or config.
2. Records version and changed portions.
3. Supplies evidence per verification criteria.
4. Assigned reviewer checks exact scope.
5. Updates status, limits, and residual risk.

Never close findings merely because dev tasks finished. Also avoid repeating the entire review if a minor edit affects nothing else and leaves no open concerns.

Re-verification scope must follow changes and dependencies. If fixing a permission source alters both API and worker, inspect both rather than checking only the download path.

### 13.2. Example Closure Traceability

| Finding | Action | Verification Evidence | Bounds to Preserve in Conclusion |
| --- | --- | --- | --- |
| RV-01 | Update model and flow table | Versioned DFD covering new paths | Closes model gap; does not prove behavior |
| RV-02 | Specify and implement timed checks | Revocation matrix across queued, running, and download | Concludes only for tested points and conditions |
| RV-03 | Establish principal origin and job scope | Contracts, permission sources, spoofing and scope tests | Never treat broad service rights as universal user rights |
| RV-04 | Change logging policy | Field list, fault tests, inspect collection tiers | Do not check app logs alone |
| RV-05 | Complete permission recovery | State sources, drills, permission matrices | Never generalize one scenario to all disasters |

If evidence falls short, state exact reasons and missing work. Avoid vague statuses like "nearly done" or "mostly addressed."

### 13.3. When Must a Review Reopen?

- A new data-delivery path emerges.
- Service privileges or user groups expand.
- Data sensitivity or business impact shifts.
- Identity, caching, or revocation differs from design.
- Providers, admin domains, or shared dependencies change.
- Drift emerges between model and live config.
- Incidents, tests, or findings invalidate old assumptions.
- Exceptions or risk-acceptance terms expire.

Evidence may remain historically accurate yet fail to represent current state. No fixed calendar timer invalidates all evidence simultaneously; assess change types and conditions.

## 14. Evaluating Review Quality

Helpful indicators:

| Indicator | Value | What It Does Not Prove |
| --- | --- | --- |
| Flows link assets, privileges, and requirements within listed scope | Spots missing traceability | That every possible flow is known |
| Assumptions have verification owners and methods | Reduces forgotten unknowns | That assumptions are true |
| Findings carry closure criteria | Aids assignment and verification | That fixes are effective |
| Requirements have version-matched evidence | Gauges conclusion confidence | That zero harm paths remain |
| Model updates after significant changes | Reduces drift over time | That configs always match design |
| Recurring findings on new paths | Highlights shared mechanisms needing improvement | That simply running more reviews suffices |

Threat counts are not quality metrics. A long list of generic items can be less useful than a few scenarios tied accurately to requirements and evidence.

Never set "zero findings" targets that incentivize hiding issues or downgrading severity. The aim is justified conclusions and proper handling of critical work.

## 15. Common Mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Reviewing only presentation diagrams | Misses rules, assumptions, and real state | Trace data, privileges, controls, and evidence |
| Using old models for new flows | Omits downloads, workers, or copies | Compare changes before reviewing |
| Considering only outsiders | Misses privilege abuse and hijacked identities | Examine privilege tiers and internal actors |
| Turning every question into a confirmed flaw | Conclusions exceed evidence | Separate questions, design gaps, and live findings |
| Treating control names as solved issues | Unclear which paths controls address | Attach effects, enforcement points, and limits |
| Testing only valid cases | Unknown if unauthorized behaviors block | Test forbidden cases, stale sessions, and state shifts |
| Rating residual risk from plans | Understates current risk lacking effect | Separate current state from target plans |
| Merging doc closure with technical closure | Loses behavioral verification | Maintain each finding's own criteria |
| Finishing reviews without owners | Work stalls | Assign owner, deadline, and verifier |
| Treating consensus as evidence | Opinions replace test outcomes | State divergences and verification methods |
| Concluding "secure" unbounded | Others extrapolate across all versions and environments | State scope, conditions, and unreviewed parts |
| Placing real secrets in records | Creates extra exposure points | Use synthetic data and sanitized references |

## 16. Self-Practice Exercise

A document-management app transitions to worker-based exports. The review package provides:

- DFD shows only user, API, and database.
- Worker holds technical rights to read many team datasets.
- API checks permissions at job creation.
- Download path uses a reference valid for 30 minutes.
- Permission revocation requirement is 5 minutes.
- Error logs may collect entire requests.
- Backups exist without permission-recovery test results.

Perform the following:

1. Identify missing info needed to understand scope.
2. Sketch needed new flows and related boundaries.
3. Write at least three threat scenarios with preconditions and consequences.
4. Document three findings structured as observation, risk, limits, and actions.
5. Separate known facts from assumptions needing verification.
6. Write requirements for worker privileges, download-path revocation, and logging.
7. Build a verification matrix across job stages.
8. Write a review conclusion staying within evidence bounds.
9. State closure criteria for each finding.
10. State changes requiring re-opening the review.

One finding could be phrased as:

> Missing description of how the download path checks current permissions and interacts with the 5-minute revocation bound. A 30-minute reference raises questions about continued access, yet is insufficient to confirm actual privilege bypass. Define the check mechanism and test with revoked users across all download routes and caches.

Self-check:

- Am I reviewing the exact version and environment?
- Does the model reflect flows actually being built or used?
- Does every finding clearly separate observation and limits?
- Do any statements turn missing docs into proven bugs?
- Do controls address actual harm mechanisms?
- Do requirements have measurable outcomes and owners?
- Does evidence support conclusions, or remain planned work?
- Do residual risks have decision makers and review triggers?
- Do conclusions separate model fixes, control implementation, and behavioral verification?

## 17. Key Takeaways

Threat model reviews examine links across systems, assets, threats, controls, requirements, and evidence. They create value by surfacing assumptions, spotting missed paths, and generating verifiable work.

A sound conclusion states exact scope and evidence depth, separates missing documentation from confirmed flaws, and keeps resolution and risk decisions accountable. Reviews must tie to system changes and verification outcomes rather than becoming a rubber-stamp detached from engineering and operations.
