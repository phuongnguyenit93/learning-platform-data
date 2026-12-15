# Security Requirements from Business Risk

## Lesson Objectives

A security requirement is valuable when it protects a concrete business outcome and has a way to prove the system satisfies that requirement. The sentence “the system must be secure” tells developers neither what to build nor tells testers when they can conclude it passes.

In the Security Requirements Foundations chapter, this lesson presents how to translate **business risk** into **security requirements**. The end-to-end workflow is:

> Business outcome to protect → risk scenario → security objective → concrete requirement → architectural decision → test evidence → residual risk assessment.

After this lesson, you will be able to:

- Describe risk as an event and its consequence to business operations, rather than merely naming a vulnerability.
- Distinguish objectives, requirements, implementation controls, and acceptance criteria.
- Write requirements with scope, conditions, behavior, measurement thresholds, and owners.
- Link authentication, authorization, data, logging, and recovery requirements to corresponding risks.
- Maintain traceability from risk to testing across the development lifecycle.

All system names, identifiers, and numbers in this lesson are **illustrative assumptions**, not default thresholds for every product. Real teams must confirm them with process owners, data owners, and authorized risk-acceptance decision-makers.

## 1. Starting from What the Business Could Lose

### 1.1. What Is Business Risk in Security Engineering?

Business risk is the possibility that an unwanted event harms an organization’s objectives. In security design, that event can arise from attacks, privilege abuse, operational mistakes, or design flaws that compromise the confidentiality, integrity, or availability of information and services.

Not every business risk should be treated as a security problem. Falling market demand is a business risk, yet cannot be solved by API authorization. Conversely, an unauthorized person approving a warehouse dispatch order is a problem security requirements can directly address.

A useful description answers:

| Component | Question to answer | Example |
|---|---|---|
| Business objective | What outcome must the process achieve? | Ship goods only after valid approval |
| Asset or process | What needs protection? | Dispatch order, item quantities, approval history |
| Threat event | What unwanted thing could happen? | Order creator self-approves via API |
| Enabling condition | Why could the event occur? | Server checks only role, ignoring creator relationship |
| Business consequence | How is the business impacted? | Uncontrolled shipments, inventory loss, difficult accountability |
| Context | Where and under what conditions does the risk sit? | High-value orders on a multi-customer B2B ordering portal |

A concise phrasing is:

> Because of [condition], [actor or event] can act upon [asset/process], leading to [business consequence].

For example:

> Because the approval API does not check the order creator, a user holding both create and approve roles can self-approve high-value dispatch orders, resulting in goods shipped without independent control.

This description reveals a property to protect: independence of approval. It is more useful than “there is an access control risk” because it points to the concrete condition, behavior, and consequence to verify.

### 1.2. Distinguishing Threat, Weakness, and Risk

- **Threat:** a behavior or event that can cause harm, such as an employee abusing order-approval privileges.
- **Weakness:** a condition enabling that behavior to succeed, such as hiding a button in the UI while the API still accepts the request.
- **Risk:** the likelihood of the event occurring alongside its impact level on the business in a specific context.
- **Security control:** a way to prevent, detect, or reduce consequences, such as server-side permission checks and storing approval trails.

Threat modeling helps uncover paths of harmful behavior across UIs, APIs, background processes, and trust boundaries. Risk analysis helps determine which paths deserve priority and what protection level is appropriate. Both activities complement each other; the name of a threat alone is not enough to determine final requirements.

## 2. Separating Objectives, Requirements, Solutions, and Evidence

These four layers are often conflated, causing a list of technologies to be mistaken for a security specification.

| Layer | Role | Example |
|---|---|---|
| Security objective | States the outcome to protect | High-value dispatch orders must have independent control |
| Security requirement | States mandatory, verifiable conditions and behaviors | Server must deny approval if approver matches creator on orders subject to independent control |
| Design decision | Chooses how to implement the requirement | Approval service calls the policy evaluator and persists state within a data transaction |
| Acceptance criteria | Specifies pass or fail evidence | Calling the API directly with the creator’s identity must be denied and leave order state unchanged |

“Use JWT” does not prove a user has permission on a dispatch order. “Have MFA” does not prove the approver is independent from the creator. “Log thoroughly” does not tell which fields are required, who may view them, or which behavior must raise an alert.

Requirements should describe the property to achieve, leaving room for design choices. If the platform or policy already mandates a technical component, the requirement can state that component and the constraint source. What matters is explaining which risk or obligation it serves.

One should not assume security requirements are solely non-functional requirements. Checking permissions, revoking sessions, and independent approval all specify functional behavior. Availability level or recovery time are quality attributes. A complete specification may need both.

## 3. End-to-End Example: B2B Dispatch Order Processing Portal

Suppose a system serves multiple customer companies. Each customer is a tenant; a tenant is the data and permission scope of one company. Users create dispatch orders, designated approvers approve them, and the warehouse receives orders for fulfillment.

Business assumptions approved by the process owner in this example:

1. Orders are priced in VND. Orders with a total value of **100 million VND or more** require an approver different from the creator.
2. The approver must have approval permission in the right tenant and the right warehouse for the order.
3. The approved order content must be what the warehouse receives to fulfill. If items, quantities, destination, or value change after approval, the previous approval becomes invalid.
4. Order data, unit prices, and destinations of one tenant must not be disclosed to another tenant.
5. Portal outages can slow warehouse operations; an agreed recovery target is needed.

Value thresholds and rules for who may approve are business decisions; the technical team must clarify them before implementation.

### 3.1. Formulating Concrete Risk Scenarios

| ID | Scenario | Consequence to limit | Risk owner in example |
|---|---|---|---|
| RISK-01 | Creator self-approves or modifies contents after the order was approved | Shipping without valid approval, loss, and disputes | Dispatch process owner |
| RISK-02 | User accesses orders or export files of another tenant | Exposure of business data and loss of customer trust | Customer data owner |
| RISK-03 | Order data or service cannot be recovered after an incident | Halted warehouse processing, lost or mis-reconciled transactions | Service operations owner |
| RISK-04 | Cannot determine who approved, modified, or rejected an order | Unable to investigate incidents or establish accountability | Dispatch process owner |

The risk owner is accountable for operational business consequences and treatment decisions within their authority. Implementers, operators, and testers have distinct responsibilities; developers should not be assumed authorized to accept all residual risks.

### 3.2. Prioritizing Without Creating False Precision

For each scenario, the team should record rationale along at least two dimensions:

- **Likelihood:** what access paths exist, what account types are required, what is the exposure surface, and what controls are active?
- **Impact:** what can be lost, which customer scope is impacted, how long is the process disrupted, and to what extent can it recover?

Qualitative scales such as low, medium, and high are meaningful only with shared definitions. Do not arbitrarily multiply 1–5 rankings and treat the product as exact probability or monetary loss. If the organization uses a risk matrix, document the scales, ranking rules, and assumptions still lacking evidence.

Also agree on **before which controls** and **after which controls** the assessment is made. A “high” label is hard to use if one person evaluates an unmitigated system while another assumes authorization checks and monitoring are already in place.

For instance, RISK-01 is prioritized early because an internal user could call the API directly and consequences involve physical inventory. Still, concluding high or low severity must rest on granted permissions, transaction volume, warehouse check mechanisms, and actual business impact.

## 4. Process for Translating Risk into Requirements

### Step 1: Identify Business Outcome and Scope

For RISK-01, the outcome to protect is: every order subject to independent control is fulfilled only after an authorized person has approved the exact contents.

Scope must be stated explicitly: order approval API, order edit flow, bulk import job, mobile app, and the handoff path to the warehouse system. A requirement mentioning only the web UI misses other paths with the same business impact.

### Step 2: Select Risk Treatment

Common choices include:

- **Avoid:** refrain from offering automated warehouse dispatch until approval can be controlled.
- **Mitigate:** add authorization, state controls, and tests for bypass paths.
- **Share or partially transfer:** use a provider or service agreement to share some consequences; the organization must still define remaining responsibilities.
- **Accept:** an authorized owner agrees to retain the risk under defined conditions and duration.

Not every risk needs a new security feature. Yet deciding not to build a control also requires justification, a decision-maker, and review conditions. Resource constraints do not automatically turn into valid risk acceptance.

### Step 3: State the Property That Must Hold True

A **security invariant** is a condition that must always hold true at defined decision points. For dispatch approval:

> No order of 100 million VND or more moves to fulfillment unless a valid approver differs from the creator and the approval matches the current version of the order.

Invariants help uncover gaps at boundaries between services. Checking when clicking approve is insufficient if a background job can send an edited order to the warehouse afterward.

### Step 4: Split Into Requirements with Clear Ownership

One risk may require multiple requirements. One requirement can also reduce multiple risks. Do not force a one-to-one relationship.

For example, valid approval requires simultaneously:

- Authenticating the current identity of the actor.
- Checking permissions by tenant, warehouse, and relationship to the order.
- Binding approval to the exact data version.
- Protecting state transition decisions against concurrent updates.
- Retaining trails for detection and investigation.

Splitting requirements lets testers pinpoint exactly which property failed. Still, keep a shared link to the invariant to avoid a state where every component “passes” while the end-to-end process still dispatches an invalid order.

### Step 5: Lock Thresholds, Exceptions, and Pass Criteria

Terms like “high value,” “fast,” “complete,” or “sufficient permission” must all be defined.

In this example, “high value” is 100 million VND or more, calculated server-side from valid order data. If the product supports multiple currencies, conversion rules and timing must be defined; without that decision, the requirement is not ready for multi-currency flows.

Exceptions must also be part of the specification. If the system supports emergency override privileges, specify who may activate them, under what circumstances, allowed actions, duration, logging, and post-audit. Do not implicitly assume administrators may bypass every rule.

### Step 6: Link to Design, Testing, and Re-assessment

Every requirement needs an intended enforcement location and acceptance evidence. Architectural changes can move where enforcement happens, yet must not eliminate the agreed protection outcome.

After implementation, re-assess risk based on actual evidence. Passing tests increases confidence for the tested scope; it does not prove the system has zero attack paths left.

## 5. Structure of a Verifiable Security Requirement

Basic sentence template:

> When [condition], [responsible component] must [mandatory behavior] for [target/scope], meeting [threshold or invariant]; if [safe condition] cannot be verified, the system must [defined error behavior].

A practical record can use this structure:

```text
ID: SEC-REQ-02
Title: Approver authorization and independence
Source: RISK-01; approval rules from the dispatch process owner
Scope: All paths transitioning an order to approved state
Condition: A user requests approval of an order awaiting approval
Mandatory behavior:
  - Authenticate the actor and verify permissions on the order’s tenant and warehouse.
  - For orders of 100 million VND or more, the approver must differ from the creator.
  - Do not trust client-asserted tenant, permissions, or creator values.
Behavior when denied:
  - Do not change state, do not send fulfillment commands to the warehouse.
  - Return error result per API contract; do not expose another tenant’s data.
Acceptance criteria: AT-02 and scenarios in the authorization matrix
Requirement owner: Dispatch process owner
Implementer: Dispatch order service team
Evidence: API test results and warehouse handoff integration test results
```

In this example, AT-02 is the illustrative acceptance scenario for SEC-REQ-02 in section 7. In real use, evidence IDs must point to concrete test cases or results in the team’s tracking system.

Records need not all have the same length. However, whenever a piece of information determines testability or handling responsibility, it must appear in the requirement or in a clearly linked document.

Avoid packing unrelated clauses into one long sentence. For instance, “must encrypt, authorize, back up, and have logs” holds multiple behaviors with different verification methods. Split them into separate requirement IDs and link them back to the same risk when appropriate.

## 6. Illustrative Requirement Set Linked to Risks

### 6.1. SEC-REQ-01 — Authentication Before Sensitive Operations

**Source:** RISK-01, RISK-04.

Every order approval request must be authenticated by the server and bound to an active user identity. Requests lacking valid credentials must be denied before altering order state.

Under the example’s assumptions, approving orders of 100 million VND or more requires MFA proof verified within **5 minutes** prior to approval time. MFA is multi-factor authentication. The server must verify MFA timestamp and outcome from a trusted authentication source; a client-sent flag such as `mfaPassed=true` is not evidence. That proof must be bound to the identity and session executing the operation.

The 5-minute threshold is an illustrative decision by the process owner weighing session hijack risk and operational impact. It is not an inherent property of MFA. The team must also pick MFA methods suited to the threat scenario; not all methods resist attacks equally.

**Acceptance:** missing or expired authentication blocks approval; MFA proof from another account or session is rejected; right at the time boundary, the system behaves per the specified proof-age rule. In this example, proof age must not exceed 5 minutes, future timestamps are invalid, and checks use synchronized server time.

### 6.2. SEC-REQ-02 — Object Permissions and Separation of Duties

**Source:** RISK-01, RISK-02.

Before approving, the server must verify the user has approval permission in the order’s tenant and warehouse. For orders of 100 million VND or more, the approver’s identity must differ from the creator’s. UI administration roles do not automatically grant exceptions to this rule.

Tenant, warehouse, value, and creator information must come from authoritative server-side data. Hiding buttons in the UI only aids user experience; it does not replace permission decisions on the state-transition path.

If data needed to evaluate permissions cannot be retrieved, the system must not transition the order to approved or dispatch fulfillment instructions to the warehouse. For this decision step, inability to verify permissions must result in denying the operation. Degraded behavior for other features must be specified separately by business impact.

**Acceptance:** test creator self-approving, user with role in wrong tenant, user with permission in wrong warehouse, user with revoked permission, and authorized user. Every denied case must be checked for both API response and absence of state transition or warehouse dispatch messages.

### 6.3. SEC-REQ-03 — Integrity of Approved Orders

**Source:** RISK-01.

Approval must bind to a specific version of the order. Changing items, quantities, destination, or value after approval must invalidate the prior approval and return the order to re-approval before fulfillment.

At the moment of committing transition to fulfillment, the system must verify that the version being dispatched is the validly approved version. Concurrent updates must not create a state where new content inherits approval from old content.

**Acceptance:** test post-approval edits and concurrent edits alongside approval/warehouse handoff. Passing requires preserving the invariant: no unapproved version is ever fulfilled, even when requests complete in different orders.

An architectural decision may use version checks, conditional updates, or appropriate transactions. The requirement does not assume merely adding a `version` field suffices; the entire state-transition path must actively verify and uphold that condition.

### 6.4. SEC-REQ-04 — Data Isolation Between Tenants

**Source:** RISK-02.

All paths that read, search, edit, export, and download order data must scope results to tenants the authenticated identity is authorized to access. This rule must apply across APIs, background file export jobs, caches, and result download paths.

Hard-to-guess identifiers do not replace permission checks. Similarly, filtering tenants in the UI does not protect the API if the server still fetches objects by order ID alone.

**Acceptance:** set up at least two tenants with distinct data and attempt to use tenant A’s identity to access tenant B’s objects across every listed path. Check response bodies, result counts, export files, and cache contents per specified scope. Responses must not disclose contents or confirm existence of another tenant’s objects; error codes must align with the agreed API contract.

### 6.5. SEC-REQ-05 — Trails for Investigation and Detection

**Source:** RISK-01, RISK-04.

The system must generate audit events for approval requests, allow or deny outcomes, post-approval content modifications, and warehouse order handoffs. Audit here refers to a trail for tracing and operational inspection. Events must include event ID, server timestamp, actor identity, tenant, order ID, action, outcome, reason code, and transaction/request correlation ID. Approval-related events must record order version and applied policy version.

Business users must not modify or delete audit events. Read and administrative permissions for the audit store must be granted separately, with administrative activity logged. Do not log passwords, session tokens, MFA secrets, or unnecessary full sensitive contents.

In this example, the risk owner agreed that approval must not complete without a successfully persisted durable event record alongside the business outcome. The team may choose synchronous recording or storing a durable outbox event for forwarding; it must prove there is no “approved yet trail completely lost” state. If only a log of an interrupted attempt exists, reconciliation must distinguish it from a committed approval.

To detect suspicious behavior, add for example an alerting requirement when an identity has at least **5 denied approval attempts within a 10-minute sliding window**. Alerts must reach the operations team’s queue within **2 minutes** of recording the threshold-crossing event. These values must be calibrated against actual traffic and processing capacity.

**Acceptance:** reconcile successful/failed operations against corresponding events; test disrupting the audit forwarding path; verify edit/delete permissions; test threshold boundaries and alert latency. Alert latency tests must state load conditions and measurement methods, not merely verify an alert appears.

### 6.6. SEC-REQ-06 — Process and Data Recoverability

**Source:** RISK-03.

Suppose the service owner agreed on an **RPO of at most 15 minutes** and an **RTO of at most 60 minutes** for a primary database loss scenario where the recovery environment and backups remain usable.

- **RPO — Recovery Point Objective:** maximum acceptable data loss, expressed as a time interval. In this scenario, restored data must not miss more than 15 minutes of committed updates prior to the incident timestamp.
- **RTO — Recovery Time Objective:** target time to restore the service to an agreed operating level. In this example, measured from outage start until a test user can create, approve, and validly hand off orders to the warehouse while integrity checks pass.

Backups must be protected against modification/deletion by normal application operational accounts. Restore permissions must be controlled and logged. If the business also needs resilience against a compromised backup admin account, further analysis and specification are required; do not assume the current requirement covers that scenario.

**Acceptance:** run a recovery drill in a representative environment, recording outage start time, restored data point, and time recovery criteria are met. Reconcile order states against the warehouse system or authoritative transaction logs to handle transactions already handed off to the warehouse that are missing from the restored backup.

Running backups every 15 minutes does not by itself prove a 15-minute RPO: backups can fail, be inconsistent, or fail to restore. Likewise, “server is back up” does not prove RTO is met if users cannot complete essential workflows. Drill cadence and incident scope must be agreed separately in the operations plan.

## 7. From Requirements to Repeatable Test Criteria

A good criterion describes initial data, action, expected outcome, and observable evidence. It must include valid cases, prohibited cases, and critical boundaries.

Example AT-02 for SEC-REQ-02:

```gherkin
Feature: Dispatch order approval requires independent control

  Scenario: Creator cannot self-approve an order meeting the threshold
    Given order L-001 belongs to tenant A and warehouse K1
      And server-calculated total value is 100000000 VND
      And user U1 is the order creator
      And U1 is authenticated and has approval permission in tenant A, warehouse K1
      And U1’s session MFA proof is valid
    When U1 calls the L-001 approval API directly
    Then the request is denied for violating independence
      And the order remains in pending-approval state
      And no order fulfillment message is emitted to the warehouse
      And an audit event records the denial outcome with the corresponding reason code
```

Additional scenarios must link to the right requirements:

| Scenario | Property to prove | Requirement |
|---|---|---|
| U2 differs from creator, has permission, right version, and valid MFA | Valid flow still works | SEC-REQ-01, 02, 03 |
| Creator self-approves an order of exactly 100 million VND | Threshold boundary is not missed | SEC-REQ-02 |
| Creator approves an order below threshold | Independence rule applies only at threshold; all other permission checks remain mandatory | SEC-REQ-02 |
| U2 has approval role but in another tenant or warehouse | Permissions bind to object and business scope | SEC-REQ-02, 04 |
| Client tampers with submitted total value field | Decisions rely on server-side data | SEC-REQ-02 |
| Edit and warehouse handoff requests run concurrently | Old approval is not used for new data | SEC-REQ-03 |
| Export job runs under a service account | Background jobs preserve tenant boundaries | SEC-REQ-04 |
| Audit forwarding path is disrupted | Required records still persist durably | SEC-REQ-05 |
| Backup restoration during drill | Data and process meet RPO/RTO per scenario | SEC-REQ-06 |

Testing only HTTP status codes is insufficient for operations with side effects. An API may return an error even though the transaction already altered state or emitted a message. Data state and related side effects must be checked at the boundaries required to be protected.

Do not use the count of passing tests as the sole security metric. One test targeting an important privilege-bypass path can supply more essential evidence than many tests repeating the valid flow.

## 8. Keeping Links Between Risk, Architecture, and Evidence

A minimal traceability matrix helps answer: where is this risk handled, and what evidence supports the conclusion?

| Risk | Protection objective | Requirements | Intended enforcement points | Evidence |
|---|---|---|---|---|
| RISK-01 | Fulfill only validly approved orders | SEC-REQ-01, 02, 03, 05 | Identity service, order service, warehouse handoff path, audit store | Authentication tests, permission matrix, concurrency tests, and event reconciliation |
| RISK-02 | Isolate customer data | SEC-REQ-02, 04 | APIs, data access layer, background jobs, caches, file downloads | Cross-tenant access tests across each path |
| RISK-03 | Recover operations within accepted limits | SEC-REQ-06 | Backups, recovery infrastructure, reconciliation procedure | Drill report and RPO/RTO measurements |
| RISK-04 | Trace actions and outcomes | SEC-REQ-01, 05 | Identity, event emission points, audit store | Transaction-to-trail reconciliation and audit permission checks |

These are intended enforcement points, not a mandatory detailed design. When architecture changes, the team must re-inspect every path capable of causing the same business consequence. For example, adding a bulk order import API can create a new execution path that must preserve authorization and approval rules.

Each link should include requirement version, owner, implementation status, and evidence location. A requirement being written, coded, and tested are three distinct statuses. Reporting “requirements exist” must not be interpreted as “risk has been reduced to an acceptable level.”

## 9. Residual Risk Assessment and Change Management

**Residual risk** is the risk that remains after accounting for applied controls and their actual effectiveness.

In this example, the rule separating creator from approver makes self-approval harder, yet does not strictly prevent two people from colluding. MFA can reduce some account takeover paths, yet does not replace evaluating session, device, or user behavior trust. Auditing supports detection and investigation; it cannot by itself recall shipped goods.

A residual risk acceptance record should state:

- Which scenario remains and expected consequences.
- Which controls are in place, along with evidence and effectiveness limits.
- Who has authority to accept, and when the decision was made.
- Expiration date or events forcing re-evaluation.
- Next actions if assumptions cease to hold.

Changes such as adding integration channels, widening service account permissions, changing approval thresholds, onboarding new tenants, or changing warehouse procedures must trigger a review of related requirements. Reviews start from business consequences, then follow links down to enforcement points and tests.

If a temporary exception allows bypassing a requirement, do not let it sit indefinitely as an ownerless feature flag. Scope, rationale, owner, compensating control conditions, and expiration or review date are required.

## 10. Common Mistakes When Translating Business Risk into Requirements

| Phrasing or practice | Problem | How to improve |
|---|---|---|
| “The system must have good security” | Defines neither behavior nor evidence | State target, condition, behavior, and pass criteria |
| “Use JWT and encryption” | Technology list not tied to consequences to prevent | Start from protection outcome, then explain each component’s role |
| “Only authorized users may approve” | Leaves permissions by tenant, warehouse, creator, and state undefined | Build permission matrix and object-level rules |
| “Log every operation” | Unclear events, fields, access permissions, or error handling | Specify needed events, durability, authorization, and data limits |
| “Have backups, so recovery is met” | Unproven whether copies are usable and business operations resume | Verify via drills against agreed RPO/RTO and scenarios |
| Testing only the UI | APIs or background processes can bypass rules | Cover every path producing the same business impact |
| Checking only denial responses | May miss side effects that already occurred | Inspect data, messages, and related events |
| Marking risks closed upon writing requirements | Confuses specification with effective control | Track writing, implementation, verification, and residual risk acceptance separately |

## 11. Applied Exercise

A customer support portal lets staff export support ticket lists to files. Data from multiple companies is stored in a shared system. A staff account can pick a tenant in the UI, while the export job runs asynchronously under a service account.

Initial information:

- The business wants to prevent one customer from receiving another customer’s support tickets.
- Result files are downloaded via a system-provided link.
- The team currently checks permissions only when the user clicks the export button.

Perform these steps in order:

1. Write a risk scenario with condition, behavior, and business consequence.
2. Identify boundaries to inspect: upon job creation, when the job reads data, and upon file download.
3. Write at least three measurable requirements covering data scope, result download permission, and auditing.
4. Propose tests using two tenants, including a case where the user’s permission is revoked before downloading the file.
5. State one residual risk and who needs to decide how to handle it.

**Self-check hint:** background jobs must preserve authoritative permission context and not accept arbitrary tenant values from the client; files must contain only in-scope data; result access permission must be checked at points matching agreed policy. If policy requires revocation to take effect before download, verify both direct download mechanisms and any issued links. Checking permissions only at job creation will not suffice to prove that condition.

There is no need to immediately choose an identity product, token type, or storage platform. First specify the outcome to protect, determine permission decision timing, and define how to observe evidence. Once these are clear, architectural options have a basis for evaluation.

## 12. Checklist Before Handing Off Requirements

- [ ] Requirement has a clearly identified risk source, business objective, or constraint.
- [ ] Risk scenario states event, condition, asset, and consequence.
- [ ] Scope covers relevant UIs, APIs, jobs, and integrations.
- [ ] Principal, object, condition, and mandatory behavior are unambiguous.
- [ ] Quantitative thresholds have units, start/end measurement points, and confirmation owners.
- [ ] Behavior on denial, missing verification data, or dependency error is stated.
- [ ] Exceptions have scope, authority, duration, and tracking.
- [ ] Criteria exist for valid flows, prohibited flows, boundaries, and side effects.
- [ ] Every requirement links to intended enforcement points and acceptance evidence.
- [ ] Residual risk has an owner and re-evaluation conditions.

A good security requirement lets business owners see what is being protected, developers know what behavior to build, testers know what evidence to collect, and risk decision-makers understand remaining limits. That is the basis for embedding information security objectives into concrete decisions across design, development, and operations.
