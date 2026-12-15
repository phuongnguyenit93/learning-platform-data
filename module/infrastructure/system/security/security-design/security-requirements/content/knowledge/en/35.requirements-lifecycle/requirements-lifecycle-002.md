# Stakeholder Interviews

## 1. Interviewing to Clarify Security Needs

In the requirements lifecycle, **stakeholder interviews** are targeted discussions with people who use, operate, build, manage, or are affected by the system. The goal is to understand actual workflows, assets requiring protection, unauthorized behaviors, incident consequences, and constraints to incorporate into security requirements.

The outcome should not be merely a conversation transcript. The analysis team must form a traceability chain:

> Stakeholder input → objectives and risks → draft requirements → points needing confirmation → verification criteria.

For example, the statement "only accountants may export reports" is insufficient as an implementation requirement. It is necessary to know accountants from which unit, what types of data may be exported, who grants permission, how long the permission remains valid, whether the operation occurs via UI or API, and whether permissions must be re-checked when downloading an already-generated file.

Interviews are valuable when they uncover these ambiguities before they become assumptions in source code or configuration.

After this lesson, learners should be able to:

- Select interviewees based on knowledge, responsibility, and decision-making authority.
- Ask neutral questions about authentication, authorization, data, logging, and recovery.
- Distinguish current state, desires, assumptions, and confirmed decisions.
- Turn vague statements into measurable, verifiable security requirements.
- Maintain links among gathered information, risks, architecture, and test criteria.

The conversations, requirement IDs, and numerical thresholds in this lesson are **hypothetical examples for learning methodology**, not default policies for every organization.

## 2. Selecting Stakeholders by What They Know and What They Decide

A job title may provide vital information without carrying authority to decide the entire requirement. Operations staff know how long the system currently takes to recover; only the business owner can confirm the acceptable outage duration within their scope of responsibility.

A stakeholder map should be created before scheduling:

| Group or Role | Information to Elicit | Additional Items to Confirm |
| --- | --- | --- |
| Direct users | Workflows, frequent operations, exception handling | Whether current practices are permitted and still appropriate |
| Business owner | Objectives, loss severity, priorities, acceptable outage duration | Decision-making scope and final approver |
| Data owner | Data types, authorized users, purpose of use, data lifecycle | Basis for retention, sharing, and deletion |
| Development or architecture team | Call flows, enforcement points, dependencies, and technical limits | Which information is current state vs. proposed design |
| Operations team | Monitoring, operational privilege grants, backups, recovery, incident handling | Which capabilities have evidence vs. which are estimates |
| Security team | Threat scenarios, existing controls, risks, and baseline requirements | Which controls are mandatory vs. which need further assessment |
| Customer support team | Emergency cases, acting on behalf of users, data access requests | Support boundaries, approvals, and evidence to retain |
| Compliance obligation owner | Interpretation and scope of relevant obligations | Source, version, confirmer, and points awaiting clarification |

Not every role needs to be interviewed in every project. Ensure important questions have respondents with sufficient information and proper authority to answer.

One person may wear multiple hats. Even then, record in what capacity they are speaking: describing current practices, proposing a change, or approving a requirement.

### Avoid Meeting Only with Managers

Managers may describe the formal procedure, while frontline staff know the real practices: downloading files to personal laptops, sharing accounts due to missing permissions, handling requests via chat messages, or keeping copies to build monthly reports.

These discrepancies are inputs to analyze. Do not assume ongoing practices are approved practices; nor assign personal blame before understanding the conditions that led to those practices.

## 3. Preparing Interview Scope and Objectives

An effective interview needs questions to resolve, rather than just a topic named "security."

### 3.1. Defining a Specific Discussion Scope

Example:

> Clarify who can export payment records, how permissions are granted and revoked, what copies are created, what access evidence must be stored, and system behavior when a dependent component fails.

This scope helps select the right participants and keeps the discussion focused. If related authentication or recovery issues arise, note the connection and identify what needs follow-up questioning.

### 3.2. Preparing Permitted Background Information

Useful inputs include workflow diagrams, data diagrams, existing threat models, applicable requirements, and incidents described using data safe to share.

Do not ask stakeholders to send real passwords, tokens, secret keys, or live customer data just for illustration. Synthetic data, redacted screenshots, or observing an operation within authorized scope can be used instead.

### 3.3. Recording Knowns and Unknowns Beforehand

| Information Type | Pre-Interview Example |
| --- | --- |
| Known, sourced | The export feature generates files via a background worker |
| Assumption to verify | Export permission is checked only when the user clicks the button |
| Business question | When a user's permission is revoked, may they still download an already-generated file? |
| Technical question | At what points does the worker check permissions? |
| Decision needed | Starting event and time limit for permission revocation |

Do not turn assumptions into assertions inside questions. Instead of asking "Since the worker doesn't check permissions, we need to add a check, right?", ask "Where does the worker currently get permission decisions from, and at what points does it re-check?".

### 3.4. Choosing Format and Duration

Individual interviews work well when needing to understand a single role's work or when power dynamics make participants hesitant to speak up. Joint sessions work well for reconciling information and resolving a decision prepared with sufficient data.

A 45-minute schedule can be structured as follows:

| Hypothetical Duration | Content |
| --- | --- |
| 5 minutes | Agree on goals, scope, and note-taking method |
| 10 minutes | Walk through a real work scenario |
| 15 minutes | Explore data, permissions, failure cases, and exceptions |
| 10 minutes | Clarify thresholds, responsibilities, and verification methods |
| 5 minutes | Read back conclusions, open questions, and next steps |

Durations are an illustrative structure. A complex flow may require multiple sessions with distinct goals.

## 4. Asking Neutral Questions and Moving from Work to Risk

A useful sequence is asking about the workflow first, then probing assets, permissions, unwanted situations, and evidence.

### 4.1. Opening with Concrete Scenarios

Open-ended questions help stakeholders describe things in their own understanding:

- "Can you walk through the most recent time you needed to export payment records?"
- "What steps does the data go through from request creation to recipient use?"
- "Who usually gets involved when a request has an issue?"
- "Which step causes delays or forces people to work outside the process?"

Then probe one scenario in detail rather than packing multiple assumptions into a single question.

Example:

> "The file finishes generating and then the requester transfers to another department. When they reopen the download link, what should the system do?"

This scenario uncovers permission lifecycles and data copies without requiring business stakeholders to know terms like cache, token, or queue upfront.

### 4.2. Asking About Both Allowed and Prohibited Actions

Asking only "who has access" is usually insufficient. Boundaries need clarification:

- Can someone with access for customer A process customer B's data?
- Can a requester self-approve their own permission grant?
- Can support agents see all data or only information needed for a specific request?
- Should a job already in the queue still execute after permission is revoked?
- When the system cannot determine current permissions, which operations remain allowed?

Answers must tie to a specific action and scope. "Admin can do everything" must be broken down into actual permissions, not treated as the end of analysis.

### 4.3. Drilling from Adjectives to Observable Conditions

| Stakeholder Says | Follow-up Question |
| --- | --- |
| "Must be secure" | Which data or operations need protection, against whom, and in which situations? |
| "Revoke immediately" | When does the clock start, what is the maximum delay, and which scopes must stop honoring the permission? |
| "Log everything" | Which events, which fields, who needs to query them, for how long, and which data must not be logged? |
| "Zero data loss" | Which transactions, which failure scenarios, and what is the acceptable data loss window? |
| "Recover quickly" | Which functions must resume, and what signal marks completion? |
| "Authorized people only" | Who grants authorization, within what scope, and when does it expire? |

Do not unilaterally translate "immediately" into a number of seconds or "everything" into logging entire payloads. If a threshold cannot be finalized yet, record the open question and the person needed to confirm it.

### 4.4. Avoiding Solution-Leading Questions

**Leading:**

> "We need MFA for every account to be more secure, right?"

**More neutral:**

> "Which operations cause major harm if performed by someone else under a user's identity? For those operations, what level of identity verification is currently needed and what constraints have been approved?"

Only after understanding goals and constraints should the team evaluate authentication options. If a mandatory MFA requirement already exists within scope, use the interview to clarify how it applies and its exceptions—do not put an already-confirmed obligation back up for a vote.

## 5. Covering All Security Requirement Domains

The table below can serve as a question framework, adjusted to the workflow under analysis.

| Requirement Domain | Starting Question | Points to Clarify |
| --- | --- | --- |
| Authentication | How does the system know who the acting person or service is? | Identity lifecycle, shared accounts, sensitive operations, lost devices, account recovery |
| Authorization | Who can do what with whose data? | Customer scope, object-level permissions, approvals, revocation, background jobs, and support access |
| Data protection | Where is data created, transmitted, stored, and shared? | Classification, copies, test environments, temp areas, file exports, encryption, and key management |
| Logging | When there is suspicion, who needs to know what happened? | Events, identifiers, timestamps, outcomes, log protection, lookup, data to exclude from logs |
| Recovery | After an incident, which functions and state must be restored? | RTO, RPO, dependency order, keys, permissions, logs, post-recovery verification |
| Integrations and suppliers | How does another party receive data or act on the system's behalf? | Service identity, permission limits, dependency failures, responsibilities, and evidence |

For RTO, clarify the maximum time from the agreed incident start mark to when the function is confirmed recovered. For RPO, clarify the acceptable data loss level, usually expressed as a time interval, along with how actual data is reconciled.

Do not ask business stakeholders to pick cryptographic algorithms or design protocols. They need to help confirm assets, consequences, and constraints. The engineering team is responsible for proposing options to meet them and presenting impacts so authorized decision-makers can decide.

### Tying Questions to the Threat Model

For each critical action, ask:

1. Who has the motive or capability to execute it unintendedly or maliciously?
2. If an identity is compromised or permissions are misassigned, what happens?
3. At which steps can data be viewed, modified, exported, or deleted?
4. How can the event be detected and reconstructed?
5. How to recover without reintroducing revoked permissions or data marked for deletion?

Answers feed into risk analysis. Lack of evidence does not mean an event definitely happened; nor does having zero recorded incidents prove no risk exists.

## 6. Facilitating Interviews and Observing Work

The facilitator needs to enable stakeholders to describe things accurately while keeping session goals clear.

### Before Diving into Content

- State the purpose, scope, and how results will be used.
- Agree on note-taking, who may view the notes, and whether recording is allowed.
- Remind participants to use masked or synthetic examples.
- Make clear the conversation is to understand workflows and requirements, avoiding personal evaluation.

Do not record or feed conversation content into another tool without prior agreement on collection and usage.

### During the Discussion

Let the stakeholder walk through a complete flow before drilling into individual points. When hearing a broad conclusion, ask for concrete examples or how they know that conclusion.

Ask them to describe or demonstrate an operation with appropriate data:

> "At this step, can you point out which information tells you that you are working with the right customer?"

Observation checks the gap between what users think the system does and what the system actually exhibits. However, a single observation does not prove all cases behave identically.

If a participant shifts to proposing solutions, note it and return to the goal:

> "I've noted the suggestion to add an approval step. What consequence makes this step necessary, and which cases should it apply to?"

If an ongoing incident is discovered, route the information through the organization's appropriate incident process. A requirements elicitation session does not replace incident response.

### When a Dedicated Note-Taker Is Present

Assigning one facilitator and one note-taker helps reduce omissions. The note-taker should mark which statements are stakeholder quotes, which are team inferences, and which need further verification. Do not rewrite a participant's words into a stronger decision than what they actually said.

## 7. Recording Information with Clear Status and Sources

Notes should preserve the meaning and certainty level of the information.

| Record Type | Example | How to Use |
| --- | --- | --- |
| Current-state description | Staff report downloading files and forwarding them to managers | Inspect actual flows and resulting data copies |
| Business objective | Only members of the assigned group may export data | Input for clarifying permissions and scope |
| Recounted incident | Once someone who switched departments still downloaded old reports | Record source, timeframe, and request verification; not yet technical proof |
| Sourced constraint | An authorized person cites an approved policy | Confirm the policy's version and scope |
| Proposal | Terminate permissions within at most 10 minutes | Add to list for evaluation and confirmation |
| Assumption | Download links might be usable without re-checking permissions | Turn into a question or verification task |
| Confirmed decision | Authorized owner approves revocation threshold and scope | Update requirements and acceptance criteria per decision |

A minimal capture template might be:

```text
Record ID:
Interview session and date:
Informant, role:
Statement or observation:
Information type: current state / objective / assumption / proposal / decision
Related flow and data:
Stated risk or consequence:
Referenced documents or evidence:
Points needing clarification:
Person to confirm:
Due date:
Linked draft requirement:
Status:
```

It is not necessary to use this exact template in every tool. What matters is not losing the source, scope, status, and handling responsibility.

If two people give conflicting information, keep both with their respective sources. Do not write a vague compromise sentence just to make the notes look unified.

## 8. Interview Example on Payment Record Export Permissions

Suppose a SaaS service has multiple customers. Finance staff request exports of payment records; a worker generates the file and provides a download link. The feature has an API, a UI, and an operational support channel.

The analysis team meets with finance users, the finance manager, support staff, and an operations representative. The following hypothetical dialogue illustrates how to probe deeper:

**Analyst:** "Can you describe your most recent record export?"

**Finance staff:** "I select the billing period and download the file to reconcile. Sometimes the file takes quite a while to generate, so I reopen the link later."

**Analyst:** "Between submitting the request and downloading, what might change about the requester's permissions?"

**Finance manager:** "That person could switch groups. We want them not to continue getting data once their permission has been revoked."

**Analyst:** "For already-generated files and running jobs, how should that expectation apply?"

**Finance manager:** "I want it to apply to both. A 10-minute limit from when the system accepts the revocation command is my proposal; the permission policy owner needs to confirm it."

**Operations rep:** "Currently some permission decisions are cached. I don't have measurements across every access point yet; we need to check the API, worker, and download path."

**Analyst:** "I'll record the 10-minute threshold as a proposal, and current revocation capability as unverified. Who confirms the scope and who collects the measurements?"

**Finance manager:** "The permission policy owner confirms the scope; the application and operations teams check the enforcement points."

**Support team:** "When customers hit errors, we need to inspect export requests to see where they're stuck."

**Analyst:** "To diagnose, does the team need to read record contents or only job status and error codes?"

**Support team:** "Mostly just status, timestamps, and error codes. Cases needing to view content require separate handling."

This exchange produces three distinct outputs: a permission revocation need, technical information needing verification, and an unspecified support exception. They should not be collapsed into "support can access all reports, and users are revoked after 10 minutes."

## 9. Converting Notes into Draft Requirements

After the interview, do not copy every spoken sentence straight into the backlog as a mandate. Information must be separated, understanding verified, and status established.

### 9.1. Building a Conversion Table

| Note from Example | Meaning to Analyze | Appropriate Output |
| --- | --- | --- |
| Users can download files long after the job completes | Permissions must be evaluated at data delivery time | Authorization requirement for download path and question on old links |
| Manager wants old permissions blocked even on running jobs | Revocation must cover multiple enforcement points | Draft requirement on revocation and export output handling |
| 10-minute threshold is only a proposal | No final decision yet on the time limit | Open item tied to the person with confirmation authority |
| Some permission decisions are cached | Potential delay in permission updates | Measurement task and cache-limit analysis |
| Support mostly needs only status and error codes | Possible to reduce business data exposure | Limited diagnostic permission option, needing separate confirmation |
| Cases needing content inspection lack a procedure | Exceptions can create overly broad access paths | Questions on approval, scope, duration, and audit |

### 9.2. Draft Authorization Requirement

**ID:** SEC-EXP-AUTHZ-01.  
**Status:** draft, awaiting confirmation of scope and permission rules.

> The system must provide payment records to a user only when a valid authorization decision permits that user to perform the corresponding operation on data belonging to the right customer. Checks must be enforced server-side on the export request API, at the point where the worker decides to deliver results, and on the file download path.

**Related risk:** obtaining another customer's data or taking a path that skips permission checks.

**Items to finalize:**

- Permission names and rules for determining the customer from a trusted context.
- How datasets and output files are bound to a customer.
- Behavior when a valid permission decision cannot be obtained.
- Which operational or integration access paths require corresponding requirements.

**Expected verification criteria:**

- Users with appropriate permissions can export data within scope.
- Users with permissions only for customer A cannot export or download B's files.
- Direct API calls, tampering with object IDs, or reusing links do not bypass permission checks.
- The worker does not deliver results for a request with an invalid permission scope.

This is not yet a fully approved requirement if open rules remain unlocked. Clear parts can be analyzed and technically prototyped, but do not mask missing parts with a "completed" label.

### 9.3. Draft Revocation Requirement

**ID:** SEC-EXP-REV-01.  
**Status:** draft; 10-minute threshold and handling of running jobs await confirmation.

> Within at most 10 minutes after the system successfully receives a valid permission revocation command and returns a confirmation ID, enforcement points in scope must stop allowing delivery of payment records based on the revoked permission.

In this draft, the proposed scope covers the API, active sessions, permission decision caches, the worker, and the file download path. The proposed option for running jobs is to re-check before delivering results and not publish results to a subject who has lost permission.

Identify who has authority to confirm the approach. Do not turn "I want it to apply to both" into a final technical decision without cross-checking feasibility and responsibility.

The command acceptance mark must have an observable signal, such as a confirmation ID and timestamp from the receiving service. When an admin opens the screen or starts filling out the form is not the same measurement point.

If the threshold changes after impact review, update the requirement, decision, test suite, and communications to relevant teams.

### 9.4. Draft Logging Requirement

**ID:** SEC-EXP-AUD-01.  
**Status:** draft, still missing retention decisions and behavior when logging fails.

> Export requests, denial decisions, and file delivery outcomes must generate events sufficient to link subject, customer, dataset, timestamp, action, outcome, and processing flow correlation ID. Logs must not contain payment record contents or secret authentication credentials.

Proposed fields support investigation and diagnostics. Confirm investigative needs, log viewing permissions, log protection, retention duration, and searchability.

Do not invent "retain 90 days" or "log full requests" just because participants asked for "logs." Those are new decisions requiring basis and a confirmer.

### 9.5. Separating Recovery Requirements from Technical Estimates

Suppose a business stakeholder asks for recovery within 2 hours, while operations estimates the current setup takes around 6 hours.

| Statement | True Role of the Information |
| --- | --- |
| "The business can tolerate at most a 2-hour outage" | Need and impact requiring confirmation by an authorized owner |
| "Currently recovery might take around 6 hours" | Capacity estimate needing measurement or a drill for evidence |
| "We should buy more infrastructure" | One option, not yet a business requirement |
| "Which level do we choose for release?" | Decision requiring comparison of need, risk, resources, and authority |

Interviews must clarify functions needing recovery, timelines, dependencies, and how safe system operation is confirmed. Do not treat server boot time as the entire service recovery time.

## 10. Eliciting Verification Methods During the Interview

Asking stakeholders "how will you know the system meets this?" often reveals missing conditions.

Example:

> "Once permission is revoked, which scenario would you test to trust that the user can no longer obtain the data?"

Users may think of clicking the export button again; operations thinks of cache; developers think of background jobs. Combining perspectives produces more complete test coverage.

For the draft revocation requirement, one might propose:

| Scenario | Outcome to Confirm | Expected Evidence |
| --- | --- | --- |
| New export request after revocation limit | Denied if relying on lost permission | Revocation command ID, timestamp, and permission decision |
| Session created prior to revocation | Does not retain permissions beyond agreed limit | Result of calling API with old session |
| Worker picked up job but has not delivered result | Behaves per decision on running jobs | Worker processing timestamps and file publication status |
| Download link created prior to revocation | Does not serve data after permission becomes invalid | Download result and related events |
| One node still caches old permission | Does not exceed approved revocation limit | Results across each group of enforcement points |
| Permission decision service fails | Executes specified failure behavior | Dependency fault test result and decision logs |

In interviews, the goal is confirming observable expectations and scope. Engineering and QA will design how to create test data, control clocks, simulate faults, and collect artifacts.

Not every claim can be proven by a single test:

- Permissions granted after approval require checking history and approver identity.
- Data retained or deleted on schedule requires inspecting configuration, enforcement mechanisms, and operational evidence.
- Service recoverability requires scenario drills, timing measurements, and data reconciliation.
- Controls partially operated by a supplier require evidence matching the specific service and responsibility.

"The team says it's already there" is an input to look for evidence, not finished evidence itself.

## 11. Managing Open Questions and Tracking Confirmation

An unanswered question does not make an interview a failure. The problem is forgetting it or letting implementers decide on their own without recording it.

Example tracking list after an interview:

| ID | Question or Action Item | Owner | Completion Condition |
| --- | --- | --- | --- |
| OPEN-01 | Is the 10-minute threshold approved and to which points does it apply? | Permission policy owner | Before approving SEC-EXP-REV-01 |
| OPEN-02 | Where do the API, worker, and download path currently check permissions? | Application team | Before locking enforcement design |
| OPEN-03 | What is the actual revocation delay for cached permissions and old sessions? | Application and operations teams | Measurements available to evaluate options |
| OPEN-04 | What diagnostic permissions does support need, and when must content be viewed? | Data owner and support team | Confirmed scope and exception procedure |
| OPEN-05 | How long must logs be retained and who can access them? | Data owner and compliance obligation role | Before approving logging requirement |
| OPEN-06 | When the permission service does not respond, what must export operations do? | Business owner with security and architecture | Failure behavior decision and test criteria |

In practice, assign specific people and specific deadlines, rather than leaving responsibility vaguely with a whole department.

Statuses such as newly logged, verifying, awaiting decision, decided, or closed can be used. A question is closed only when there is an answer, a source, and necessary updates; sending a reminder email is not completion.

If pilot implementation must proceed before all decisions are locked, clearly distinguish pilot scope, active assumptions, and conditions to go live. Do not use pilot test results as proof that an authorized person approved the requirement.

## 12. Handling Differences and Conflicts Among Stakeholders

Parties may hold equally reasonable goals that yield conflicting requirements:

- Support wants fast resolution.
- Data owners want to minimize who can view records.
- Operations wants simple procedures during incidents.
- Security wants restricted, accountable permissions.

Do not resolve conflicts by picking the loudest voice or putting every control to a vote.

### 12.1. Separating Factual Disagreements from Goal Conflicts

If one side says "the link always checks permissions" and another says "anyone with the link can download," inspect the technical behavior.

If one side wants "support always sees content" while another wants "only per-case viewing," that is a decision about need, permission scope, and risk. Adding another test will not settle that disagreement.

### 12.2. Presenting Options with Clear Impacts

For the support example, options may include:

| Proposed Option | Benefits to Evaluate | Risks or Costs to Evaluate |
| --- | --- | --- |
| Provide only status, error codes, and masked data | Reduces need to view business data | Some cases require an extra handling step |
| Grant content-view permission per approved support ticket | Limits permission by purpose and case | Requires granting, expiration, and audit mechanisms |
| Data owner directly provides selected information | Support receives only what is needed | May increase handling time |

These are options to consider, not a conclusion that one option is always sufficient. An authorized person must choose, specifying scope, acceptance criteria, and residual risk.

### 12.3. Recording Grounded Decisions

Decision records should state the issue, options, impacts, constraint sources, decision-maker, and conditions for review.

When a confirmed obligation exists, do not treat internal risk acceptance as a way to alter that obligation. If it is unknown whether an obligation allows an option, route it for verification with the appropriate role.

Priority order must be grounded in impact, risk, dependencies, and applicable commitments. A "security" label does not automatically give every requirement the same priority; saying "we can do it later" is also insufficient to demote a mandatory requirement.

## 13. Confirming Shared Understanding with Stakeholders

Before ending the interview or during a brief follow-up review, the analyst should read back conclusions in testable language.

Example:

> "My understanding is that users who lost permissions must not continue obtaining records, including via already-generated files. The 10-minute limit is currently a proposal and not yet confirmed by the policy owner. The application team will inspect enforcement points; draft requirements are not yet marked approved."

This recap preserves both content and status.

Then confirm scenario by scenario:

- A user with A's permission tries to download B's file.
- A user's permission is revoked while the worker is running.
- Support has only a request ID and needs to diagnose a failure.
- The permission service or log store does not respond.
- The system just restored from an old backup.

Avoid asking merely "does everyone agree?" and treating silence as proof of approval. Identify who confirms which content, how, and what conditions remain unmet.

Distinguish two activities:

| Activity | Purpose |
| --- | --- |
| Confirming accurate capture | Participants confirm the notes accurately reflect what they provided |
| Approving requirements | Authorized persons accept the behavior, scope, thresholds, and responsibilities in the requirement |

A user confirming meeting notes does not mean they have authority to approve data retention periods or accept risk for the entire service.

## 14. Maintaining Traceability Through the Requirements Lifecycle

Interview outputs must flow into requirements management, design, and verification.

```mermaid
flowchart TD
    A[Interview session and sourced notes] --> B[Objectives and risks]
    A --> C[Open questions and owners]
    C --> D[Confirmed decisions]
    B --> E[Draft requirements with IDs]
    D --> E
    E --> F[Approved requirements]
    F --> G[Design and enforcement points]
    F --> H[Acceptance criteria]
    G --> I[Implementation]
    H --> J[Verification and evidence]
    I --> J
    J --> K[Change tracking and operations]
    K --> C
```

A traceability slice for the example:

| Capture | Risk or Objective | Requirement | Design to Link | Verification |
| --- | --- | --- | --- | --- |
| INT-01: user reopens link after file generation | Do not serve data when permission is invalid | SEC-EXP-AUTHZ-01 | Permission check point on download path | Test old links and cross-customer access |
| INT-02: revocation must affect running jobs | Avoid preserving old permissions via worker | SEC-EXP-REV-01 | Permission updates, cache handling, and result publishing | Measure latency and test job states |
| INT-03: support mainly needs status and error codes | Reduce data access beyond diagnostic need | Support permission requirement awaiting confirmation | Diagnostic UI, permitted display fields | Test support permission scope |
| INT-04: export actions must be traceable | Identify subject and outcome | SEC-EXP-AUD-01 | Event emission, flow correlation, and log store | Verify events and prohibited log data |

When a new export path is discovered, it is not necessarily required to re-interview everyone from scratch. Analyze which assumptions, decisions, and requirements are impacted, then confer with relevant roles.

For example, adding file delivery via an integration channel may alter recipients, permission check points, data copies, and file-delivery evidence. Conclusions for the old download path do not automatically cover the new channel.

Notes may contain sensitive information about processes or weaknesses. Restrict viewer access, redact unnecessary data, and move into requirement documents only the information needed for implementation, rather than distributing entire raw transcripts.

## 15. Common Interview Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Interviewing only managers | Misses real operations and exceptions | Include direct users and operations staff |
| Immediately asking which product or tech to use | Produces solutions before understanding goals | Ask about work, assets, consequences, and constraints first |
| Asking multiple points in one question | Unclear which part the stakeholder answered | Split questions and follow one scenario |
| Recording "fast", "sufficient", "secure" as criteria | Implementers and testers interpret differently | Ask for thresholds, measurement marks, scope, and observable signals |
| Treating current state as an approved requirement | Legitimizes practices that may be unsuitable | Record information type and check rationale |
| Treating technical estimates as proven capability | Sets commitments lacking evidence | Attach measurement or drill tasks |
| Asking only about happy paths | Misses errors, revocation, and out-of-scope access | Ask about denied paths, exceptions, and dependency failures |
| Staying silent on conflicting inputs | Contradictory requirements enter implementation | Keep each statement's source and assign verification |
| Locking numbers yourself to make docs look complete | Adds unauthorized decisions | Keep draft status and open questions |
| Collecting real data unnecessarily | Expands information exposure scope | Use synthetic data, redact info, and restrict records |
| Sending notes and treating it as approval | Loses confirmation accountability | Explicitly record who must confirm or approve which part |
| Not connecting results to backlog and tests | Discussions yield no verifiable changes | Create IDs, link requirements, owners, and acceptance criteria |

## 16. Completion Conditions for an Interview Round

An interview round may conclude even with open questions remaining, provided results are recorded properly and follow-up work has clear ownership.

Before closing a working round, check:

- It is known who information came from, in which role, and for which workflow.
- Assets, objectives, prohibited behaviors, and key consequences are recorded.
- Failure scenarios, out-of-scope access, and relevant exceptions were asked about.
- Current state, assumptions, proposals, and decisions are distinguished.
- Thresholds are clarified or the person needed to confirm missing parts is recorded.
- Draft requirements and expected verification approaches exist for sufficiently clear content.
- Owners, timelines, and closure conditions are assigned for open questions.
- Shared understanding was confirmed with participants, distinguishing note confirmation from requirement approval.
- Results are linked to the next step of the requirements lifecycle.

Interview quality shows in its ability to reduce assumptions and clarify decisions. An answer of "unknown, needs confirmation by this person" with a clear source and owner is more useful than a seemingly complete requirement invented from guesswork.
