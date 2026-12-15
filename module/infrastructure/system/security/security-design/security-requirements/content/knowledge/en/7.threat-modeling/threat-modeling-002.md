# Asset-Based Threat Modeling

## 1. Lesson Objectives

**Asset-based threat modeling** is a threat modeling approach that begins with the valuable assets requiring protection. The design team identifies assets, consequences if compromised, components that can affect those assets, and corresponding threat scenarios.

In the security requirements module, the output must not stop at a list of threats. Each significant scenario must lead to specific requirements, architectural decisions, and verification criteria.

After this lesson, learners can:

- Identify business assets and supporting assets within a clear scope.
- Document protection needs and asset invariants.
- Trace access paths, copies, dependencies, and trust boundaries.
- Write threat scenarios containing actor, preconditions, impact path, and consequences.
- Translate scenarios into requirements for authentication, authorization, data protection, logging, and recovery.
- Maintain traceability as the system evolves across the development lifecycle.

"Asset-based" describes the starting point and analytical perspective. This lesson does not assume a single template or scoring scale applies to all organizations. Identifiers, thresholds, and durations below are all learning examples.

## 2. Starting from the Value Needing Protection

Instead of immediately asking "which attack techniques could hit the system?", the team starts with:

> What of value does the system hold or perform, and what must never happen to that value?

Examples:

- Customer records must be restricted to authorized readers.
- Refund decisions must have proper authority and accurate amounts.
- Provider access keys must not fall into the hands of out-of-scope principals.
- Approval trails must remain sufficient for investigation.
- Recovery capabilities must work when the primary data store is lost.

Only then do you look for paths by which people, software, or incidents could harm these assets.

### 2.1. Business Assets and Supporting Assets

**Business assets** are directly tied to operational value or goals: customer data, transaction decisions, approval records, or the ability to deliver a function.

**Supporting assets** help create, process, store, transmit, or protect business assets: source code, services, identities, keys, pipelines, data stores, queues, and recovery backups.

These two labels help analyze relationships, not rigid boundaries. One component can play a supporting role in one system while being the primary product of another.

For example, a queue is not the money refunded to a customer, yet altering a message in the queue can change the refund command. Therefore, queue permissions and integrity must be modeled.

### 2.2. Distinguishing Easily Confused Concepts

| Concept | Question | Example |
| --- | --- | --- |
| Asset | What value needs protection? | Correctness of refund decisions |
| Threat actor | Who can cause unwanted impact? | User with an account seeking a refund for someone else's order |
| Threat event | What can cause harm? | Primary data store lost or message modified |
| Impact path | How does the actor or event reach the asset? | API, background job, direct storage access |
| Weakness or condition | What can enable the scenario to occur? | Missing order-level authorization check |
| Risk | Likelihood and consequences of the scenario in context | Incorrect refunds cause financial loss and disputes |
| Security requirement | What must the system do to address the scenario? | Process only orders in granted scope and enforce refund limits |
| Evidence | On what basis do we know the requirement is met? | Denied test results and transaction state reconciliation |

A weakness in a model may be a hypothesis to verify. Do not record it as a confirmed defect without evidence.

### 2.3. Do Not Stop at a Host Inventory

Machine names, services, and databases show where assets reside, but do not explain what must be protected.

"Database `refund-db`" must be supplemented with information such as:

- Contains refund decisions and statuses.
- Unauthorized modifications can cause wrong refunds or break reconciliation.
- Operators must not arbitrarily alter confirmed data.
- After recovery, already-executed transactions must not be refunded again.

Similarly, reputation or business damage are consequences worth understanding. To write technical requirements, connect those consequences to specific data, behaviors, or system capabilities.

## 3. Defining Scope Before Analysis

A useful model should specify:

- Features and use cases under examination.
- Involved organizations, users, and service identities.
- Environment and architecture version.
- Team-controlled components vs. external components.
- Data entering, generated, copied, and leaving.
- Assumptions, out-of-scope items, and reviewers.

You cannot conclude a path is safe merely because the component holding it is marked "out of scope." If that path directly impacts an asset under protection, at minimum document the dependency, assumptions, and responsible party.

### 3.1. Running Example Scope

This lesson examines a refund service on an e-commerce platform:

1. Customer submits a request for an order.
2. Authorized staff review and approve it.
3. Background job sends the command to a payment provider.
4. System receives or queries the result.
5. Decision, status, and audit trail are persisted.
6. Data is backed up with a recovery procedure.

The service serves multiple merchant organizations, so permissions must bind to organization and order. The payment provider is an external system.

In this example, the ability to query transaction status and how a logical request is identified at the provider are **assumptions to verify**. Never assume every provider shares the same protocol or deduplication guarantees.

### 3.2. Separating Known Facts from Assumptions

A simple table:

| ID | Statement | Status and Verification Method |
| --- | --- | --- |
| AS-01 | An identity holds permissions only on granted organizations | Cross-check permission model and configuration |
| AS-02 | Provider supports correlating and querying one logical refund request | Verify integration contract and test in appropriate environment |
| AS-03 | Recovery backups do not share the same failure domain as primary store | Cross-check deployment and run drills |
| AS-04 | Logs do not contain access keys or full customer data | Inspect both success and error paths |

If an important assumption remains unverified, conclusions built on it must reflect that uncertainty.

## 4. Building an Asset Inventory and Protection Needs

### 4.1. Example Asset Inventory

| ID | Asset | Value to Protect | Owner or Responsible Role |
| --- | --- | --- | --- |
| A-01 | Refund decisions, commands, and statuses | Right order, right authority, right amount, and no duplicate execution of a logical request | Refund business owner |
| A-02 | Order and customer data | Read, used, and shared only within granted scope | Order data owner |
| A-03 | Service identities and payment access keys | Not used outside defined jobs and permissions | Payment integration owner |
| A-04 | Approval records and audit trail | Traceable record of who did what, with what content, and what outcome | Process and operational audit owner |
| A-05 | Ability to ingest, process, and reconcile refunds | Not exhausted by a single source consuming shared resources | Service owner |
| A-06 | Code, configuration, and release permissions | Only approved changes reach runtime environments | Development and release owner |
| A-07 | Recovery data, keys, and configuration | Restorable to accurate state, readable, with permissions still enforced | Service recovery owner |

Illustrative roles may be shared across teams. For each risk, there must still be a clear risk owner and decision path.

### 4.2. Recording Protection Needs Across Dimensions

Start with:

- **Confidentiality:** consequence if the asset or related content is disclosed.
- **Integrity:** consequence if altered, substituted, or processed incorrectly.
- **Availability:** consequence if unusable or unrecoverable when needed.

Also ask about source authenticity and accountability.

Do not rate every dimension high simply because the asset relates to money. For A-01, integrity is clearly central; for A-03, key exposure can grant action authority; for A-05, downtime duration and fair resource usage are primary concerns.

Qualitative ratings must pair with concrete consequences. "High integrity because altering the amount can refund more than permitted" is more useful than "high because this is important data."

### 4.3. Defining Invariants

**Invariants** are conditions that must always hold true within the business scope under consideration. They turn asset values into verifiable criteria.

Examples for A-01:

1. Every decision must bind to the exact order and organization.
2. Approvers must hold permission at the time the decision is required.
3. Amount and currency must match the source transaction and approved rules.
4. Total refunded amount plus reserved amount for executable requests never exceeds the refundable balance.
5. One logical refund request never triggers additional money transfers due to retries or concurrent processing.
6. "Completed" status must be backed by a verified transaction result.
7. After recovery, already-executed transactions are never treated as never having occurred.

These conditions must be agreed upon with business stakeholders. For example, calculating the refundable balance may depend on transactions, cancellations, adjustments, or pending holds; never infer it solely from UI display values.

## 5. Tracing Assets Across Architecture and Trust Boundaries

An asset can appear in many places. A-01 does not reside only in a database table: its contents can flow through API requests, approval records, queue messages, provider commands, logs, and recovery backups.

### 5.1. Example Flow Diagram

```mermaid
flowchart LR
    C["Customer"] -->|"F-01: refund request"| API["Refund API"]
    S["Staff"] -->|"F-02: approval"| API
    API -->|"Decision and status"| DB[("Business store")]
    API -->|"F-03: job reference"| Q[("Queue")]
    Q --> W["Refund worker"]
    W -->|"Read and check status"| DB
    K["Secret store"] -->|"Integration credentials"| W
    W -->|"F-04: refund command"| P["Payment provider"]
    P -->|"F-05: result notification"| API
    W -->|"Reconcile and write result"| DB
    API --> L[("Audit store")]
    W --> L
    DB --> B[("Recovery backup")]
    D["Pipeline and config"] --> API
    D --> W
```

The diagram is simplified for analysis. Provider status-query flows, identities, and detailed configuration must be added during integration specification. If the worker polls results, permissions and evidence for that flow must also appear in the model.

### 5.2. Boundaries Requiring Scrutiny

| Boundary | Why Not Trust by Default? | What to Verify |
| --- | --- | --- |
| User to API | Signed-in users can still alter order IDs, amounts, or organizations | Identity, object-level authorization, inputs, and business state |
| API to queue and worker | Execution identity, timing, and privileges differ; messages may be stale or malformed | Send permissions, message origin, cross-check against source record and current privileges |
| Worker to provider | Different organization and protocol; network errors can leave outcome ambiguous | Mutual identity, command content, transaction ID, and reconciliation |
| Provider notification to API | A notification claiming success does not prove the transaction actually succeeded | Source authenticity, order binding, amount, currency, and deduplication |
| Service to audit store | Principals writing business data should not necessarily modify evidence | Write, modify, delete permissions, durability, and sensitive fields |
| Business store to backup | Copies have different lifecycles and access groups | Integrity, permissions, keys, versioning, and recoverability |
| Pipeline to runtime | Permission to change code can alter every security decision in the service | Approvals, build provenance, and deployment permissions |

Trust boundaries are not solely network boundaries. Two components on the same network using different identities and privileges still require separate checks. The boundary between two customer organizations exists even when data lives in the same database.

### 5.3. Looking for Less-Visible Access Paths

For each asset, ask further:

- Are there administrative routes or direct fix scripts?
- Are there exports, caches, search indexes, or reports?
- Are there logs, error dumps, or data sent to support tools?
- Is production data copied to test environments?
- Who can alter configuration, permissions, or releases?
- During recovery, where do data and permissions come from?

Analyzing only public APIs leaves blind spots where an admin command writing directly to A-01 bypasses the entire approval workflow.

## 6. Building Scenarios from Each Asset

### 6.1. Prompting Questions by Protection Property

| Property | Prompting Questions |
| --- | --- |
| Confidentiality | Who can read the asset everywhere it exists? Can data be inferred via logs, errors, or aggregates? |
| Integrity | Who can create, modify, substitute, or transition state? Are there write paths bypassing business rules? |
| Availability | What can exhaust resources, block processing, or prevent recovery? |
| Origin authenticity | What does the system rely on to know the sender, message, or result is genuine? |
| Accountability | Can actor, content, timestamp, and outcome be linked? Who can alter evidence? |

Consider external actors, account holders, privileged insiders, and compromised service identities. Also consider operational mistakes, data loss, or unavailable dependencies when they can violate protection objectives.

Not every asset needs a scenario in every cell. If a property is deemed negligible, document the rationale instead of leaving it unexplained.

### 6.2. Scenario Template

> **Actor or event + enabling condition + impact path + affected asset + consequence.**

Complete example:

> Two valid refund requests concurrently read the same remaining refundable balance before the system places a hold. If both proceed using the stale read, total commands sent to the provider can exceed the limit, violating A-01 integrity and causing financial loss.

This scenario does not require assuming the user broke authentication. Two individually valid actions occurring concurrently can yield an invalid outcome.

### 6.3. Illustrative Scenario List

The conditions below are analytical hypotheses, not confirmed defect findings in a real system.

| ID | Assets | Scenario and Impact Path | Consequence |
| --- | --- | --- | --- |
| T-01 | A-01, A-02 | Account holder swaps order ID or organization on F-01 if API checks only login | Reads info or creates refund request for out-of-scope order |
| T-02 | A-01, A-04 | Staff with view access uses admin path to self-approve if permissions and state transitions are checked inconsistently | Unauthorized refund, missing approval basis |
| T-03 | A-01 | Two jobs or a retry both pass limit checks based on stale state | Over-refund beyond allowed balance or duplicate execution of one logical request |
| T-04 | A-01, A-03 | Principal authorized to send messages crafts bad job; worker trusts full amount inside F-03 | Command sent to provider differs from approved content |
| T-05 | A-03, A-02 | Keys or customer data leak into logs, error dumps, or broadly readable build environments | Out-of-scope parties obtain data or use integration privileges |
| T-06 | A-04 | Principal with business write access also alters or deletes approval trails | Difficult to determine actions and outcomes, concealing unauthorized changes |
| T-07 | A-05 | One organization generates excessive requests or heavy jobs without proper limits and isolation | Shared resources exhausted, other organizations slowed or denied service |
| T-08 | A-01, A-07 | Restoring from old backup allows new commands before reconciling with provider | Already-executed transactions may be executed again |
| T-09 | A-01, A-06 | Principal with release rights deploys a version missing permission checks or alters production config | Disables controls across multiple refund paths |
| T-10 | A-01 | API accepts spoofed or mismatched F-05 | Falsely marks completion, corrupting reconciliation and subsequent decisions |

Scenarios sharing a root cause can share a supporting control, but should not be merged to the point of losing distinctions in impact paths and test methods.

For instance, API authorization can address T-01 without solving worker message trust in T-04 or version tampering in T-09.

### 6.4. Examining Authorized Yet Abusive Behavior

Read permission does not imply bulk-export permission. Approval permission in organization A does not imply approval permission in B.

Therefore, document permission scope by:

- Action and object.
- Organization or ownership relationship.
- Business state.
- Value, quantity, or frequency limits where justified.
- Points in time when permissions must be re-checked.

These conditions are especially critical when queues, long-running jobs, or approvals precede execution.

## 7. Assessing Risk and Choosing Verification Depth

### 7.1. Assessing by Scenario, Not Just Asset Name

An asset having high integrity does not mean every related scenario carries equal risk. Examine:

- Consequences if the scenario occurs.
- Reachability and required preconditions.
- Actor capabilities or privileges.
- Existing controls and effectiveness evidence.
- Blast radius and ability to detect and recover.
- Uncertainties.

For example, T-03 directly involves money and can arise from legitimate retries. It warrants early clarification even if the system has few users.

Do not let technical vulnerability scores or summed qualitative ratings replace full business-impact assessment.

### 7.2. Documenting Unknowns

| Scenario | Information Still Needed | Possible Next Decisions |
| --- | --- | --- |
| T-03 | Hold mechanism, concurrency handling, and provider deduplication behavior | Review design and test retries, concurrency, and lost responses |
| T-05 | Which log paths actually receive payloads and who can read logs | Inspect config and use canary data to test error paths |
| T-08 | Recovery data point and transaction reconciliation source | Run primary-store loss drill, restore, and reconcile |
| T-09 | Who can deploy and release provenance evidence | Review permissions, approval workflow, and deployment pipeline |

"Insufficient information" must lead to assigned verification work. Never underestimate risk simply because no exploit evidence has been seen yet.

### 7.3. Selecting Proportionate Assurance Depth

Scenarios impacting monetary amounts, organizational isolation, and integration privileges may require:

- Design and invariant reviews.
- Testing of valid, forbidden, error, and concurrent paths.
- Comparing deployed configuration against design.
- Verification by someone who did not directly implement it when policy requires.
- Targeted recovery and integration drills.

Assurance level expresses justified confidence in conclusions, not a claim that the system is free of all threats.

## 8. Translating Scenarios into Security Requirements

A specification template:

> **Under what conditions must which component perform what behavior, with what outcome or limit, and using what evidence to confirm?**

### 8.1. Illustrative Requirement Set

Quantitative thresholds below are example assumptions and must be validated against real capacity and needs.

| ID | Related Scenarios | Requirement | Acceptance Criteria |
| --- | --- | --- | --- |
| SR-AM-01 | T-01, T-02 | Every request to create, view, or approve a refund must authenticate the actor and enforce server-side authorization by order, organization, and action | Swapping order ID, organization, or calling admin paths does not permit out-of-scope operations |
| SR-AM-02 | T-02 | Approvers must satisfy role-appropriate multi-factor authentication and hold approval authority at decision time | View-only users, unverified sessions, or revoked privileges cannot approve |
| SR-AM-03 | T-03 | Refund limit checks and holds must ensure total refunded plus held never exceeds permitted balance, even under concurrency | Two concurrent requests competing for remaining balance cannot both exceed limit; state and amounts remain consistent |
| SR-AM-04 | T-03, T-08 | Each logical refund request must have a stable ID bound to content; retries or lost responses never generate a new refund command | Test duplicate sends, same ID with different content, and lost response after provider intake; no extra logical request created |
| SR-AM-05 | T-04 | Workers must cross-check jobs against approved records and versions; message publishing rights must be restricted to authorized sources | Messages from wrong source, wrong organization, wrong amount, wrong status, or wrong version are rejected |
| SR-AM-06 | T-05 | Integration permissions must be granted only to required service identities; keys and customer data must not enter logs outside allowed scope | Unrelated identities cannot obtain or use keys; canary values do not appear in inspected forbidden outputs |
| SR-AM-07 | T-06 | Before sending commands, a durable intent record must exist; results must link to intent and provider transaction; business identities cannot alter or delete trails | Simulate intent write failure so no command sends; results reconcile; modification or deletion attempts by business identities fail |
| SR-AM-08 | T-07 | Each organization in the example may have at most 20 active jobs and 100 queued jobs; requests exceeding limits receive a handleable status | Load sources cannot breach limits; jobs actually rejected never report accepted; test across two organizations |
| SR-AM-09 | T-08 | Post-recovery, orders with unreconciled transaction states must not send new refund commands; primary-store loss drill must complete restoration and checks within 4 hours | Restore stale backup containing executed transactions; system verifies or quarantines affected orders before enabling command paths |
| SR-AM-10 | T-09 | Production runs only approved releases identified by content and provenance per policy; runtime identities lack release-write privileges | Unapproved or altered artifacts are rejected; runtime identities cannot write to release path |
| SR-AM-11 | T-10 | Provider results apply only after verifying origin and matching request, amount, currency, and status per confirmed protocol | Forged, mismatched, or duplicate notifications produce no new business outcomes; ambiguous cases route to reconciliation |

SR-AM-04 must be designed alongside actual provider capabilities. If the provider already accepted a command whose response was lost, sending a new command with a different ID can cause duplicates. Query or reconcile using a stable ID rather than claiming guarantees solely from internal database deduplication.

SR-AM-08 is an illustrative resource cap and does not guarantee response times across arbitrary load. Availability commitments require explicitly specifying load, timing, and tested capacity conditions.

SR-AM-09 must state incident scope, data sources, keys, and available privileges. Keeping data intact without usable keys or transaction reconciliation still fails the recovery objective.

### 8.2. Traceability Example for Concurrency Handling

Traceability chain:

> **Asset:** A-01 — refund decisions and commands.  
> **Condition to protect:** refunded plus reserved never exceeds allowed balance.  
> **Scenario:** T-03 — two jobs act on the same stale state.  
> **Risk:** R-AM-03 — over-refund or duplicate command.  
> **Architecture decision:** combine limit check with reservation hold; use logical request ID and manage unknown states.  
> **Requirements:** SR-AM-03, SR-AM-04.  
> **Tests:** TC-AM-CONCURRENCY, TC-AM-RETRY-UNKNOWN.

Using mock data in a fixed currency:

- Maximum refundable balance for the order is 100.
- Already refunded 20 with no active holds.
- Two concurrent requests each want to refund 60.
- At most one request succeeds in holding 60.
- The second request cannot proceed with 60 because only 20 remains under the updated state.
- The system must not silently alter the requested amount unless business rules allow it.

Once sent to the provider, a timeout does not mean the transaction failed. Never release a hold merely because a response was lost and let another command be created. Unknown states must be reconciled.

One state perspective:

| Known Outcome | Behavior to Protect |
| --- | --- |
| Command not sent | Can cancel and release per rules, provided no other process has sent it |
| Sent, outcome unknown | Hold or quarantine affected balance; do not auto-create replacement transaction |
| Provider confirms success | Record refunded amount, link transaction, and prevent duplicate processing |
| Provider confirms not executed | Transition state and release per verified rules |

Hold, expiration, and reconciliation policies must handle competing processes. A UI-side counter cannot protect this condition.

### 8.3. Combining with General Data Requirements

Section 8.1 focuses on the stated scenarios. When tracing A-02 and A-03 across transit, primary stores, and backups, check for risks of data being read outside business paths.

Example additional requirement:

> **SR-AM-12:** In-scope customer data, integration secrets, and copies must be protected in transit and at rest per approved policy; storage read permission does not implicitly include decryption permission.

Acceptance criteria should verify configuration alignment, rejection of non-compliant channels, peer identity checks, and testing read/decrypt permissions across defined roles. Encryption does not replace SR-AM-01: an application can still decrypt and return data to the wrong user if authorization is flawed.

This is also how models expand: if an asset location is found without matching scenarios or requirements, bring that gap into the next analysis decision.

## 9. Example Traceable Scenario Record

The YAML snippet below illustrates **one hypothesis to assess**, not test results of a real system:

```yaml
modelId: TM-REFUND-DEMO
modelVersion: 1
scenarioId: T-03
analysisStatus: hypothesis-to-verify

assetReferences:
  primary:
    - A-01
  supporting:
    - A-03
    - A-04

scenario:
  initiatingCondition: "Two requests or retries are processed concurrently."
  pathReferences:
    - F-01
    - F-03
    - F-04
  enablingCondition: "Limit check, hold, and deduplication are not yet proven."
  consequence: "Total refunded exceeds limit or one logical request executes twice."

securityInvariant:
  - "Refunded plus held does not exceed permitted balance."
  - "One logical request does not create additional money transfers on retry."

assumptionReferences:
  - AS-02

risk:
  riskId: R-AM-03
  ownerRole: refund-business-owner
  assessmentStatus: pending-evidence
  consequenceConcern: high
  likelihoodAssessment: not-yet-established

treatment:
  approach: mitigate
  requirementReferences:
    - SR-AM-03
    - SR-AM-04
  controlOwnerRole: refund-service-owner

verification:
  requiredEvidenceReferences:
    - TC-AM-CONCURRENCY
    - TC-AM-RETRY-UNKNOWN
  deploymentConfigurationReviewRequired: true

reviewTriggers:
  - refund-limit-rule-change
  - provider-integration-change
  - worker-state-machine-change
  - recovery-flow-change
```

`consequenceConcern: high` only reflects impact concern in the example. It is not a confirmed composite risk rating. Likelihood and control effectiveness are still awaiting evidence.

After verification, update the record with results, scope, version, residual risk, and authorized decisions. Do not change status simply because implementation tickets closed.

## 10. Checking Coverage and Designing Evidence

### 10.1. Looking from Assets to Requirements

| Asset | Core Scenarios or Questions | Illustrative Requirements |
| --- | --- | --- |
| A-01 | Wrong authority, wrong amount, duplicate transaction, wrong result | SR-AM-01 through SR-AM-05, SR-AM-09, SR-AM-11 |
| A-02 | Cross-org reads, leaks via logs and backups | SR-AM-01, SR-AM-06, SR-AM-12 |
| A-03 | Key exposure or misuse outside jobs | SR-AM-05, SR-AM-06, SR-AM-12 |
| A-04 | Missing or altered trails | SR-AM-07 |
| A-05 | Resource exhaustion and excessive queued jobs | SR-AM-08 plus capacity and timing requirements if set |
| A-06 | Unapproved code or config reaching production | SR-AM-10 |
| A-07 | Unreadable backups or corrupted post-recovery state | SR-AM-09, SR-AM-12 |

This table helps spot assets without scenarios, scenarios without decisions, or requirements without owners. It does not prove every possible threat has been found.

### 10.2. Looking from Requirements to Tests

| Test | Assets and Scenarios Covered | Evidence to Observe |
| --- | --- | --- |
| Swap order ID or organization using valid account | A-01, A-02; T-01 | No out-of-scope data or changes |
| Use view-only user to approve | A-01, A-04; T-02 | Action denied, state unchanged |
| Run two requests competing for remaining balance | A-01; T-03 | Limit not exceeded; hold and state consistent |
| Retry after provider intake when response is lost | A-01; T-03 | Logical ID preserved, routed to reconciliation, no arbitrary new command |
| Inject malformed message into test queue | A-01, A-03; T-04 | Worker cross-checks and rejects |
| Trigger errors with canary fake secrets | A-02, A-03; T-05 | Canary absent from forbidden outputs within test scope |
| Use business identity to alter audit events | A-04; T-06 | Denied, original evidence intact |
| One org floods jobs while another org continues using service | A-05; T-07 | Limits and rejection behavior accurate; impact on other org recorded |
| Restore stale backup containing executed transactions | A-01, A-07; T-08 | Properly blocked or reconciled before new commands |
| Deploy unapproved release | A-06; T-09 | Blocked along actual deployment path |
| Send result notification with wrong source or currency | A-01; T-10 | Not falsely marked completed |
| Use backup read-only permission to access protected content | A-02, A-03, A-07 | No implicit decryption access; controls properly configured |

Tests must run in permitted environments and scopes with appropriate mock data. Evidence reports need not include real keys or full customer data.

### 10.3. Model Review Questions

Before using the model for decisions, self-check:

1. Do assets describe value and consequences, or merely component names?
2. Are owners and scopes clear for critical assets?
3. Have copies, admin routes, and release permissions been traced?
4. Are organizational boundaries, identities, and execution timing represented?
5. Do scenarios have specific preconditions and impact paths?
6. Do critical assumptions have verification owners?
7. Do requirements address the exact scenarios, or just add familiar controls?
8. Are forbidden, concurrent, error, and recovery paths tested?
9. Are residual risks, unknowns, and escalation points documented?

These are criteria for learners applying the method, not a conclusion that a model is verified simply because every item exists.

### 10.4. Interpreting Coverage Metrics Properly

Example:

> Ratio of scenarios with handling decisions = scenarios in scope with clear plan, owner, and decision status / total recorded scenarios in the same model version.

This metric reflects management of known scenarios. It does not reveal how many unknown scenarios remain unidentified.

Similarly, the percentage of requirements with tests does not replace reviewing test quality. Testing only happy paths does not prove unauthorized actions are blocked.

## 11. Maintaining the Model Across the Development Lifecycle

### 11.1. When to Update

Re-examine when:

- Adding assets or data-use purposes.
- Adding customer organizations or changing isolation mechanisms.
- Changing refund limits, approvals, or hold rules.
- Adding APIs, workers, queues, ingestion paths, or admin routes.
- Changing payment protocol, permissions, or providers.
- Changing keys, log storage, backups, or release permissions.
- Test results or incidents contradict assumptions.
- Acceptance decisions or exceptions expire.

The model must tie to architecture versions and requirement sets. A diagram accurate before adding a new worker may no longer cover current execution paths.

### 11.2. Coordinated Responsibilities

| Role | Key Contribution |
| --- | --- |
| Business or data owner | Confirms value, consequences, and business conditions |
| Architects and developers | Describe flows, dependencies, states, and enforcement |
| Operations team | Clarifies permissions, configs, logs, resource limits, and recovery |
| Security team | Supports threat questioning, control evaluation, and evidence depth |
| Testers, verifiers | Translate requirements into tests and evaluate results |
| Risk owner | Coordinates treatment decisions, resources, and residual risk per authority |

One person does not need to understand every layer alone. A coordinator is needed so gaps between layers are not forgotten.

### 11.3. Managing Residual Risk

After implementation and gathering evidence, reassess:

- Which scenarios are better prevented, mitigated, or detected.
- Which conditions can still cause harm.
- Which dependencies remain insufficiently verified.
- Which test limitations affect conclusions.
- Who holds decision authority and when to review again.

Planned target risk differs from assessed residual risk. Never mark a model "addressed" merely because related tickets finished.

If provider details for SR-AM-04 or SR-AM-11 are still missing, resolve them before claiming compliance with requirements that depend on those details.

## 12. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Listing only machines and software | Unclear what value or consequence needs protection | Link components to business assets and protection needs |
| Treating only confidential data as assets | Misses transaction logic, recoverability, and release permissions | Examine data, behaviors, identities, and operational capabilities |
| Writing "could be hacked" | Cannot derive controls or tests | State actor, preconditions, impact path, and consequences |
| Treating all internal components as trusted | Queues, admin paths, or workers skip checks | Analyze permission and identity boundaries |
| Trusting client-supplied organization info | Scope boundaries can be crossed | Cross-check with server-side identity and permissions |
| Checking only before queuing | Permissions and state change before execution | Define appropriate re-check steps |
| Treating timeout as certain failure | Releasing holds or sending replacement commands causes duplicates | Manage unknown states and reconcile |
| Using encryption instead of authorization | Applications still return data to wrong users | Keep requirements per threat path |
| Assuming backups guarantee recovery | Missing keys, formats, permissions, or reconciliation data | Drill all required dependencies |
| Rating unknowns as low risk | Decisions lack basis | Record assumptions and verification tasks |
| Stopping once diagrams are done | Threats never become product changes | Link requirements, owners, tests, and decisions |

## 13. Applied Exercise

A system allows refunds via API and background jobs. Users submit order ID, organization ID, and amount. The API verifies login then creates a message containing these fields.

The worker reads the amount directly from the message. When the provider fails to respond within timeout, the system marks it failed and allows sending a new request. Backups run daily, yet post-recovery reconciliation has not been drilled. Error logs may include entire messages.

Perform the following:

1. Identify at least five assets and values needing protection.
2. Select three invariants for the refund asset.
3. Draw or describe relevant trust boundaries.
4. Write four threat scenarios using the lesson's template.
5. Translate two scenarios into requirements with acceptance criteria.
6. State one assumption requiring verification with the provider and the needed evidence.

### Self-Check Hints

- Assets can include refund decisions, order data, integration credentials, job messages, audit trails, and backups.
- Conditions to protect include exact order scope, not exceeding permitted balance, and never creating new transactions solely due to retries.
- Boundaries include user to API, API to worker, worker to provider, and service to logs or backups.
- Scenarios can cover swapping organization ID, altering message contents, duplicate refunds after timeout, and data exposure via logs.
- One requirement must force the worker to cross-check approved records instead of trusting messages. Tests altering amount or organization must be denied.
- Another requirement must manage logical IDs and unknown states. Tests where the provider accepted a command whose response was lost must not arbitrarily create another logical command.
- Verify how the provider identifies, deduplicates, or queries transactions. Evidence can include a confirmed integration contract and tests simulating lost responses.
- Daily backups do not prove accurate transaction-state recovery. Verify reconciliation sources before permitting new commands.

## 14. Lesson Outputs

For a concrete scope, learners should produce:

1. Asset inventory with owners, values, and protection needs.
2. Invariants for critical assets.
3. Flow diagram or table showing access paths and trust boundaries.
4. Threat scenarios and assumptions needing verification.
5. Justified risk assessments and accountable owners.
6. Security requirements linked to architectural decisions, tests, and evidence.
7. Rules for updating the model when assets, permissions, flows, or dependencies change.

The output must answer: **which assets have value, what can harm them, via which paths, how the system must protect them, and what evidence confirms protection is effective within the examined scope**.
