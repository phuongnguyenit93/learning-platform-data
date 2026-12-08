# Assessing Confidentiality, Integrity, Availability, and Business Loss

## 1. Why Assess Both CIA and Business Loss?

An API can require login, run over HTTPS, and still cause severe incidents. An authenticated user might read someone else's profile; a syntactically valid request might alter an invoice value; an endpoint that returns no sensitive data might still exhaust resources and bring down the entire service.

Therefore, when designing API security, assess the impact of each threat scenario across:

- **Confidentiality:** data or information is disclosed only to authorized principals.
- **Integrity:** data, state, and processing outcomes are modified only in valid, authorized, and verifiable ways.
- **Availability:** the API and required dependencies can serve the right users within acceptable time and quality levels.
- **Business loss:** the real-world consequences to finances, operations, customers, legal obligations, reputation, and organizational goals.

CIA classifies which security property is affected. Business loss expresses what the organization actually suffers when that property is compromised. The two assessment layers complement each other. One incident can impact multiple CIA properties simultaneously and produce multiple types of business loss.

For example, a refund API could be called repeatedly. That corrupts balances or creates multiple refund transactions, impacting integrity. The organization may lose money, require manual reconciliation, handle complaints, and face contractual liability. If the endpoint is exploited at high volume, it can also degrade the availability of the payment service.

Within **SECURITY_API_SECURITY**, assessments must be tied to each endpoint, data object, and business flow. You cannot conclude an API is secure merely because the caller logged in or the connection is encrypted.

After this lesson, learners will be able to:

1. Distinguish confidentiality, integrity, and availability in an API context.
2. Translate a technical weakness into a concrete threat scenario and business consequence.
3. Assess impact by data, users, business state, and blast radius.
4. Estimate severity and prioritize remediation with clear justification.
5. Link assessment results to authentication, authorization, validation, resource limits, data protection, testing, and monitoring.

## 2. Unit of Assessment: Endpoint, Object, and Action

Assessing at the level of an API name or the whole system is usually too broad. Describe a specific operation using the following components:

| Component | Questions to Answer |
|---|---|
| Endpoint and method | Which API is called? GET, POST, PATCH, or DELETE? |
| Actor | Who is calling: customer, employee, admin, internal service, or partner? |
| Object | Which object is read or changed: profile, order, invoice, file, account, or transaction? |
| Action | Is the actor viewing, creating, updating, deleting, approving, exporting, or reverting something? |
| Scope | Which user, tenant, department, or organization does the object belong to? |
| State | What state is the object in and is the action valid in that state? |
| Context | Where does the request come from, under which session, with what limits and dependencies? |
| Outcome | What data, money, permissions, or operations change upon success or failure? |

For example, "Invoices API" is not detailed enough to assess. Split out at least these operations:

| Operation | Object | Properties to Watch |
|---|---|---|
| View invoice | Invoice of a customer or tenant | Confidentiality |
| Edit billing address | Invoice details | Integrity |
| Approve invoice | State and approval privileges | Integrity, business loss |
| Bulk export invoices | Large dataset | Confidentiality, availability |
| Regenerate invoice report | Compute jobs and storage system | Availability, integrity |
| Cancel or refund | Transaction and payment state | Integrity, business loss |

A single endpoint may require assessing multiple scenarios. Conversely, a single scenario may span multiple endpoints. For example, an attacker reads customer info via a search API, obtains an object ID, and then calls a file download API to retrieve private documents. Assessments must follow the entire action chain rather than viewing each request in isolation.

### 2.1. Identifying Assets and Owners

Assets are not just database tables. In an API, assets can include:

- Personal data, credentials, financial records, and private documents.
- Ownership rights, roles, access policies, and tenant configurations.
- Order, transaction, and invoice states, limits, and balances.
- Request processing capacity, queues, database connections, and dependent services.
- Audit logs, transaction evidence, and reconciliation data.
- The business processes the API automates.

For each asset, identify who owns it, who is permitted to use it, who can approve changes, and who is accountable when it is compromised. A user may be allowed to view their own profile without permission to view others' profiles in the same tenant. Support staff may be allowed to look up certain fields without permission to download full identifying records.

### 2.2. Identifying Trust Boundaries

A trust boundary is where data or authority crosses from one control domain to another. Common boundaries in API architecture include:

- Internet to API Gateway or reverse proxy.
- API Gateway to business service.
- One service to another service.
- One tenant to another tenant.
- End user to operations staff.
- Internal system to third-party service.
- Customer-supplied input to database queries, URL builders, filesystems, or queues.

A request that has passed through the gateway can still be untrusted at the business layer. A valid token proves an identity or access grant within a certain scope; it does not automatically prove the caller has rights to a specific object, specific properties, or a specific business state transition.

## 3. Assessing Confidentiality

Confidentiality is breached when data is disclosed to unauthorized people or systems. In APIs, risks commonly lie in improperly scoped data, coarse-grained authorization, or returning more information than necessary.

### 3.1. Assessment Questions

For every endpoint that can read, search, download, or export data, ask:

1. What data is returned? Are there sensitive fields, PII, financial data, system secrets, or internal data?
2. Is the actor allowed to view this exact object? Is permission checked per object or only via a generic role?
3. Is the actor allowed to view every property of the object? Are any fields meant only for the owner, specialized teams, or internal services?
4. Can changing IDs, reference codes, filters, tenant IDs, or pagination parameters allow reading someone else's data?
5. Do search, statistics, export, or autocomplete endpoints leak data via aggregates, metadata, or suggestions?
6. Does the data appear in logs, error messages, URLs, caches, traces, or downloaded files?
7. Can a user combine multiple small responses to infer larger sensitive information?

### 3.2. Common Scenarios

**Out-of-scope object access (BOLA/IDOR).** A logged-in user calls `GET /orders/123`. The system verifies the token is valid but does not check whether order 123 belongs to the caller's user or tenant. The user changes the ID to 124 and reads another person's order.

**Excessive property exposure.** The API returns the entire user object, including internal fields like verification status, support notes, internal identifiers, or details unnecessary for the UI. The frontend hiding a field does not mean the API protected it.

**Unscoped search and export.** An API allows searching by email or downloading customer lists. Authorization checks only the function "allowed to search," not tenant, department, or record scope. A regular account can extract data across the entire organization.

**Leakage via errors and logs.** Error messages contain database queries, internal paths, tokens, or request data. Logs are shipped to a platform accessible to multiple teams, spreading sensitive data into another trust domain.

**SSRF leading to internal data access.** An API accepts a URL to fetch images or test webhooks. If the server sends requests to internal addresses without controlling destinations, attackers can use the server as a proxy to read metadata or internal resources. Confidentiality impact can exceed the data the original endpoint handled.

### 3.3. Assessing Leakage Scope

Do not simply write "data leak." Describe:

- Type and sensitivity of the data.
- Number of objects or subjects potentially affected.
- Scope of tenants, organizations, regions, or environments.
- Unauthorized recipients and their ability to retain, copy, or share the data.
- Whether the data can be used for account takeover, fraud, competitive harm, or deeper access.
- Duration of exposure and ability to determine which records were viewed.

An API exposing a single field can still be critical if that field is a recovery code, account number, or data enabling verification bypass. Conversely, a large record count does not automatically dictate high severity if the data is already public and creates no additional consequence. Assess sensitivity, combinability, and data usage together.

## 4. Assessing Integrity

Integrity is compromised when data or state is created, modified, deleted, ordered, or processed in unauthorized or rule-violating ways. For business APIs, impact often extends beyond the altered record because other systems may trust and continue acting on that result.

### 4.1. Assessment Questions

For endpoints that write data or trigger actions, ask:

1. Who is allowed to create, modify, delete, or approve the object?
2. Is permission checked for the exact object and exact action?
3. Can the caller supply sensitive fields such as `ownerId`, `tenantId`, `role`, `price`, `balance`, `status`, or `approvedBy`?
4. Are values validated against business rules and current state?
5. Can approval steps be skipped, states transitioned invalidly, or actions invoked out of order?
6. Can the request be replayed, sent concurrently, or processed multiple times?
7. Are there protections against lost updates, version conflicts, and missing audit records?
8. When a step fails, can the system recover or reconcile state?

### 4.2. Common Scenarios

**Unauthorized object modification.** A user allowed to update their own profile can alter `ownerId` in the payload to transfer ownership or modify someone else's profile.

**Mass assignment.** The API maps payloads directly onto entities. Clients add `role`, `isAdmin`, `creditLimit`, or `status` even though the UI does not expose these fields. Without a server-side allowlist of updatable properties, callers can change privileged fields.

**Workflow bypass.** An order can only be refunded after payment and when not yet refunded. If an endpoint accepts `orderId` and `amount` without checking state, callers can refund ineligible orders or refund multiple times.

**Client-side price or quantity tampering.** The server trusts unit prices, totals, discounts, or quantities sent by the client. Attackers alter values in the request and create transactions with wrong amounts.

**Replay or concurrent processing.** A valid refund request is sent multiple times. Without idempotency keys, business locks, or atomic state checks, multiple transactions can be created.

**Tampering with reference data.** An API allows changing `accountId` or `beneficiaryId` without verifying the relationship among the source account, requester, and beneficiary. Transactions can be diverted to unintended recipients.

### 4.3. Assessing Business Correctness

Integrity is not just "whether database data was altered." You must also verify the validity of state transitions and outputs relied upon by downstream systems.

For example, an invoice record might be well-formed yet business-invalid: a canceled invoice still gets paid; a discount exceeding limits is still accepted; an employee self-approves a transaction they created. These are all integrity issues.

For each write operation, document:

- State before the action.
- Preconditions for the action to be permitted.
- Authorized actor or role.
- Fields permitted to change.
- State after the action.
- Side effects on balances, inventory, notifications, reports, and integrated systems.
- How errors are detected, prevented, or recovered when processing goes wrong.

## 5. Assessing Availability

Availability is affected when an API cannot serve valid requests within required time or quality bounds. It does not require crashing the server completely; rising latency, backed-up queues, a broken core feature, or a subset of customers unable to use the service can all be availability incidents.

### 5.1. Assessment Questions

1. How much CPU, memory, connections, I/O, bandwidth, or third-party cost does the endpoint consume?
2. Can a request demand unbounded page size, record counts, query depth, or processing time?
3. Are rate limits enforced by actor, token, IP, tenant, and operation type?
4. Can callers open many connections, send concurrent requests, or hold resources for long durations?
5. Does the endpoint call external services, fetch URLs, decompress files, or run expensive jobs?
6. Can one tenant consume most shared resources and degrade other tenants?
7. When dependencies slow down or fail, are timeouts, retries, and circuit breakers controlled?
8. Are maximum load, recovery times, and service-level objectives defined?

### 5.2. Common Scenarios

**Unrestricted resource consumption.** An API allows huge `pageSize`, arbitrary queries, or exporting millions of records in a single request. A few users can exhaust memory, CPU, or database connections.

**Missing rate limits.** Endpoints sending OTPs, sending emails, searching, or generating reports lack proper limits. Attackers can drive up costs, congest the service, or lock out the feature by exhausting vendor quotas.

**Overly heavy synchronous tasks.** HTTP requests hold connections open while the server downloads files, processes images, or calls multiple services. A small number of slow requests can tie up all workers and stall normal traffic.

**Retry storms.** A dependency slows down and multiple layers retry immediately. Request volume grows exponentially, slowing system recovery.

**Uncontrolled SSRF or outbound requests.** A URL-fetching endpoint permits unrestricted destinations. Attackers can make the server fire many requests at internal or external services, consuming connections and resources.

**Noisy neighbors across tenants.** One tenant runs heavy reports continuously and monopolizes shared queues. Other tenants suffer despite normal behavior.

### 5.3. Assessing by Function and Time

Availability must be tied to concrete operational requirements. Determine:

- Which functions are core and which can be deferred.
- Number of affected users, tenants, or transactions.
- Acceptable downtime or degradation duration.
- Seasonal peaks, traffic spikes, or business deadlines.
- Dependencies that form single points of failure.
- Whether the system can degrade gracefully, queue work, or fall back to manual processes.
- Recovery time and capacity to drain backlogs once service returns.

A reporting API may tolerate several minutes of delay, whereas a payment confirmation API needs fast, consistent responses. Do not apply the exact same availability target to every endpoint.

## 6. Business Loss — Translating Technical Impact into Business Consequences

CIA indicates which property is affected. Business loss answers: "If this scenario occurs, what do the organization, customers, or partners lose?"

One scenario can produce several consequences at once. For instance, tampering with a balance impacts integrity, creates financial loss, incurs reconciliation overhead, delays settlement, and erodes customer trust.

### 6.1. Loss Categories

| Loss Category | What to Consider | API Example |
|---|---|---|
| Direct financial | Lost funds, erroneous refunds, fraud, increased infrastructure or vendor fees | Refund API called repeatedly |
| Operational | Workflow disruption, backlogs, manual workarounds, lost productivity | Broken order creation API forces manual re-entry |
| Customer | Data loss, service outage, erroneous transactions, loss of account control | User views another customer's invoice |
| Legal and compliance | Breaches of data protection, retention, notification, or contractual duties | Unauthorized export of personal data |
| Reputation and brand | Loss of trust, complaints, negative press, or partner backlash | Financial information leaked |
| Partners and supply chain | SLA breaches, lost connectivity, disruption to integrated systems | Partner API overloaded, failing related transactions |
| Safety and human well-being | Wrong decisions harming individuals or physical property | API controlling physical devices or safety-critical processes |
| Strategic | Loss of competitive edge, leaked roadmaps, product disruption, lost deals | Internal API leaks pricing and contract data |

Not every system involves all loss categories. Select the categories genuinely relevant to the business, and consult business owners when consequence severity is unclear.

### 6.2. Questioning Along the Consequence Chain

A helpful method traces from the technical event to the final outcome:

1. **Event:** what could happen? For example, a Tenant A user reads Tenant B's invoice.
2. **Affected asset:** which data, funds, privileges, state, or processing capacity is impacted?
3. **Affected parties:** which customers, employees, partners, or organizations?
4. **Immediate consequence:** data disclosed, wrong transaction, degraded service, or halted workflow?
5. **Downstream consequence:** data used for fraud, reconciliation broken, breach notification triggered, or dependent systems acting on bad data?
6. **Recoverability:** can leaked data be recalled, transactions reversed, backups restored, or must notifications and compensation be issued?
7. **Evidence:** can the organization identify who accessed what, which records were affected, and when it occurred?

Distinguish reversible from irreversible consequences. Deleted records can be restored from backups, but unauthorized recipients cannot be guaranteed to delete downloaded copies. An internal transaction can be reversed, but customers acting on wrong notifications or partners acting on bad data are much harder to undo.

### 6.3. Do Not Assess Business Loss Purely in Dollars

Direct financial loss is easy to picture, but it does not fully represent severity. An incident with no immediate monetary theft can still carry legal penalties, privacy harm, or leave the organization unable to prove transaction accuracy.

Conversely, do not guess fine amounts, legal liabilities, or monetary damages without evidence. Document what is known, assumptions needing verification, and the authority who can confirm them. Where specific regulations or contracts apply, reference the exact applicable scope and active version.

## 7. Scoring Impact and Prioritizing Risk

Scoring helps technical and business teams align on a shared baseline. Scores do not replace scenario analysis and are not exact measurements.

### 7.1. Reference Impact Scale

A 1–5 scale can be used for each property and business loss category. Organizations should calibrate descriptions to their data, obligations, and risk appetite.

| Level | Reference Impact Description |
|---|---|
| 1 — Negligible | Very small scope; no sensitive data or critical transactions; resolved quickly through normal operations |
| 2 — Low | Limited impact on a few users or minor functions; straightforward recovery; low remediation cost |
| 3 — Moderate | Noticeable impact on a customer group, tenant, or workflow; requires coordinated investigation and remediation |
| 4 — High | Major or prolonged impact; can cause substantial financial loss, compliance breach, disruption of key functions, or formal incident response |
| 5 — Critical | Widespread impact or hard-to-reverse consequences; threatens core operations, vital rights, legal obligations, or human safety |

When scoring, document the rationale. For example, "4 — High because financial data across multiple tenants could leak and downloaded copies cannot be recalled" is far more valuable than simply writing "Impact = 4."

### 7.2. Assessing Dimensions Independently

Do not sum or average CIA scores to obscure a severe impact. If confidentiality is 5, integrity is 1, and availability is 1, a low average does not make a critical data leak safe.

Results can be recorded as a vector:

- Confidentiality: impact level and rationale.
- Integrity: impact level and rationale.
- Availability: impact level and rationale.
- Business loss: each relevant loss category, impact level, and rationale.
- Overall impact: overall level chosen per agreed precedence rules, usually accounting for the highest-severity dimension and combined effects.

Combined consequences can raise overall severity above any individual dimension. For instance, tampered data can simultaneously break reconciliation, cause financial loss, and propagate errors to multiple integrated systems.

### 7.3. Distinguishing Impact and Likelihood

**Impact** describes the consequence if the scenario occurs. **Likelihood** describes the probability of it occurring in the specific context. The two must not be conflated.

Likelihood can depend on:

- Endpoint reachability and authentication prerequisites.
- Ease of exploitation and required knowledge.
- Prevalence of the flaw in similar endpoints.
- Potential for automation, repetition, and scaling.
- Existing controls and how easily they can be bypassed.
- Signals from testing, logs, past incidents, and relevant threat intelligence.

A high-impact flaw still deserves priority even when likelihood is uncertain. When evidence is lacking, record "insufficient data" instead of inventing a precise probability.

If an organization uses a 1–5 scale for likelihood and impact, their product can assist initial triage:

Risk score = Likelihood × Impact

This score is only a sorting aid. Retain the scenario, scoring rationale, data confidence, and factors that could alter the outcome. Never use the product score to automatically downgrade scenarios with legal, safety, or irreversible consequences.

### 7.4. Inherent Risk and Residual Risk

- **Inherent risk** is the risk before accounting for specific controls.
- **Residual risk** is the risk remaining after evaluating the design, coverage, and actual effectiveness of controls.

Do not lower residual risk merely because design docs claim a control exists. Verify whether the control applies to the exact endpoint, exact object, and exact flow, and whether it can be bypassed. For example, gateway rate limiting does not guarantee an export endpoint is protected if the limit is IP-based and one token can call multiple paths.

## 8. End-to-End Example: Order Refund API

Suppose an e-commerce platform exposes `POST /v1/orders/{orderId}/refund`. Support agents can initiate refunds per policy; certain transactions require manager approval. The refund service calls an external payment gateway and updates order status.

### 8.1. Defining the Valid Business Flow

A valid flow might include:

1. Identify caller and role.
2. Verify caller belongs to the authorized department and scope to handle the order.
3. Read current order and payment transaction states.
4. Check refund eligibility, maximum amount, deadline, and reason.
5. Require approval if exceeding threshold.
6. Send request to payment gateway with a unique reference ID.
7. Update status based on confirmed outcome.
8. Record audit event and provide data for reconciliation.

This baseline helps uncover where steps can be bypassed or manipulated.

### 8.2. Scenarios by CIA and Business Loss

| Scenario | Impacted CIA | Potential Business Loss |
|---|---|---|
| Agent changes `orderId` and views out-of-scope order details | Confidentiality | Customer data exposure, complaints, data-handling obligations |
| Caller submits `amount` greater than eligible paid amount | Integrity | Erroneous refund, monetary loss, complex reconciliation and recovery |
| Caller submits `approvedBy` or `status` | Integrity | Approval bypass, broken internal controls, obscured accountability |
| Valid request replayed multiple times | Integrity, availability | Duplicate refunds, payment gateway load spikes, investigation cost |
| Endpoint lacks request limits and calls gateway synchronously | Availability | Service slowdown, quota exhaustion, disruption to other transactions |
| Logs store full payment details or personal data | Confidentiality | Expanded data breach scope, response cost, notification duties |

### 8.3. Controls to Evaluate

**Authentication:** accurately identify calling user or service. Avoid shared technical identities for all actions when individual accountability is needed.

**Function authorization:** only appropriate roles may initiate or approve refunds. Transaction creators may be barred from self-approving under separation of duties.

**Object authorization:** verify the order belongs to the right tenant, customer, or department scope the caller may handle. Never trust client-sent `orderId` simply because the token is valid.

**Property authorization:** clients must not supply `approvedBy`, `approvalStatus`, `refundStatus`, or system fields. The server derives these from authenticated identity and verified workflow state.

**Business validation:** refund amount must not exceed eligible paid balance; order must be in a valid state; refund reason and deadline must be checked on the server.

**Idempotency and concurrency:** use scoped, time-bounded idempotency keys; persist processing state; ensure one logical request never creates multiple refund transactions. State updates must be safe under concurrent requests.

**Resource protection:** limit request rate, payload size, and active job counts; set payment gateway timeouts; control retries; offload long tasks to queues when appropriate.

**Data protection:** return only required fields; omit payment details and secrets from logs; encrypt data in transit and at rest per system requirements.

**Testing and monitoring:** test cross-object access, property tampering, approval bypass, replay, concurrent requests, and load limits. Monitor unusual refund counts, error rates, latency, retries, and reconciliation discrepancies.

### 8.4. Sample Assessment Output

| Field | Illustrative Result |
|---|---|
| Asset | Refund funds, order status, customer info, and audit trail |
| Threat scenario | Agent replays refund request with the same `orderId` and `amount` |
| Assumed weakness | No idempotency; state checked before calling payment gateway without locking or atomic update |
| CIA | Integrity: High; Availability: Moderate |
| Business loss | Duplicate refunds, financial loss, manual reconciliation, customer complaints |
| Impact | 4 — High, if repeatable across multiple orders |
| Likelihood | Scored by reachability, automation potential, and test results; no guessing when data is missing |
| Existing controls | Authentication, support role, order state check |
| Control gap | Lacks replay protection and atomic processing guarantees |
| Required evidence | Transaction handler code, redacted logs, replay/concurrency tests, and reconciliation reports |
| Treatment | Add idempotency, state locking, and race condition tests; alert on duplicate transactions |

This is a hypothetical example illustrating the methodology. Actual scores and controls must be verified against the specific system's design, source code, configuration, and processes.

## 9. Linking Assessments to API Defense Layers

CIA and business loss results are only useful when translated into implementable and verifiable control requirements.

| Defense Layer | Design Question | Risks Mitigated |
|---|---|---|
| Authentication | Who is calling? Is identity verified and bound to a proper session or service? | Reduces unauthenticated access |
| Function-level authorization | Is the actor allowed to perform this type of action? | Reduces privileged function abuse |
| Object-level authorization | Does the actor have permission on the exact object and tenant? | Reduces BOLA/IDOR and out-of-scope reads/writes |
| Property-level authorization | Is the actor allowed to read or modify individual fields? | Reduces excessive data exposure and mass assignment |
| Workflow authorization | Is the action valid in the current state and sequence? | Reduces workflow bypass, improper approvals, and fraud |
| Input validation | Does data match types, ranges, formats, and business rules? | Reduces malformed data, injection, and business manipulation |
| SSRF protection | Which destinations can the server connect to? How are URLs, DNS, redirects, and IPs controlled? | Reduces internal resource access and outbound abuse |
| Resource protection | Which resources does the request consume and where are limits enforced? | Reduces resource exhaustion, cost spikes, and outages |
| Data protection | What data is returned, stored, transmitted, logged, and cached? | Reduces data leaks and incident blast radius |
| Testing | Do tests cover different actors, objects, tenants, and states? | Uncovers authorization and business logic flaws |
| Monitoring | Can anomalies be detected and events reconstructed? | Reduces detection, investigation, and recovery times |

### 9.1. Authentication Does Not Replace Authorization

Authentication answers "who is calling?". Authorization answers "what can this identity do, on which object, with which fields, under what conditions?". A valid token does not automatically grant permission to read all profiles or approve all transactions.

Authorization checks must run on the server for every request and bind to actual data. Do not rely on hidden UI buttons, client-sent `tenantId`, or gateway token verification to conclude an object belongs to the caller's scope.

### 9.2. Validation Must Include Business Rules

Schema validation is necessary but insufficient. Values can match types and still violate business rules. For example, `amount` is positive yet exceeds the paid amount; `status` is a valid enum yet cannot transition from the current state; a callback URL is well-formed yet points to an internal network.

Validate syntax, semantics, cross-field relationships, current state, and actor permissions. Critical values should be computed or verified on the server from trusted sources.

### 9.3. Preventing SSRF Along the Data Flow

If an API accepts URLs or data that can trigger outbound requests, clearly determine:

- Which component executes the request and with what network privileges.
- Which protocols and ports are allowed.
- Whether loopback, link-local, private, and metadata addresses are blocked.
- Whether DNS can change between validation and connection time.
- Whether redirects are followed; if so, whether each new destination is re-validated.
- Whether timeouts, response size, redirect count, and connection counts are bounded.
- Which internal networks the service can reach; whether egress policies restrict scope.

Checking a URL string once and trusting the result is insufficient if DNS or redirects can alter the real destination. Apply controls at both application and network layers as appropriate.

### 9.4. Preventing Resource Abuse

Do not set just a single generic request limit. Consider limits by:

- Identity, token, IP, tenant, and endpoint group.
- Body size, item counts, page size, and processing duration.
- Concurrent jobs, retry counts, and outbound connection counts.
- Operation cost, such as exports, complex searches, or notifications.
- Time-based quotas and cross-tenant fairness.

Rate limits need clear, observable responses suited to business characteristics. Too low a threshold can disrupt legitimate customers; too high a threshold may fail to protect expensive resources.

## 10. Testing and Collecting Evidence

Assessments based solely on design documents easily miss gaps between intent and implementation. Combine multiple evidence sources:

- API specifications and request/response schemas.
- Data flow diagrams, trust boundaries, and dependent service lists.
- Business rules, role matrices, and object permission matrices.
- Source code handling authorization, validation, and state transitions.
- Gateway, rate limit, timeout, retry, cache, and egress configurations.
- Security, integration, and load test results.
- Logs, metrics, audit events, alerts, and incident records.
- Interviews with business, operations, security, and legal owners when needed.

### 10.1. Minimum Test Matrix

For each endpoint, select representative cases:

| Test Dimension | Cases to Test |
|---|---|
| Identity | Missing token, expired token, wrong audience, locked account |
| Function | Role without permission calling the action |
| Object | Another user's ID, another tenant, deleted or non-existent object |
| Property | Sending extra sensitive fields, editing fields outside allowlist, reading unauthorized fields |
| Workflow | Invalid state transition, skipping approval, out-of-order steps |
| Input | Boundary values, missing fields, wrong types, large payloads, unusual URLs |
| Replay and concurrency | Resending same request, concurrent requests, timeout then retry |
| Availability | High rate, large page size, long jobs, slow or failing dependencies |
| Data leakage | Errors, logs, caches, exports, and responses containing out-of-scope data |

Run tests only in authorized environments and scopes. Use appropriate test data, record reproduction steps, and avoid creating real transactions or unintended production effects.

### 10.2. Evidence to Attach to Findings

Each finding should include:

- Endpoint, method, actor, and involved object.
- Request or reproduction steps with secrets and personal data removed.
- Actual outcome and expected outcome.
- Impacted assets and CIA properties.
- Justified business consequences or assumptions needing verification.
- Impact level, likelihood, confidence, and rationale.
- Existing controls, gaps, and remediation recommendations.
- Person or team accountable for accepting residual risk.

Do not include real tokens, passwords, secret keys, or personal data in reports unless strictly necessary. Use synthetic or redacted data for illustration.

## 11. Post-Deployment Monitoring

Controls can degrade as new endpoints are added, permissions shift, tenants grow, or external dependencies change. Monitor both technical and business signals.

**Confidentiality signals:**

- An actor reading unusually many objects or repeatedly hitting out-of-scope objects.
- Sudden spikes in exported record counts.
- Unusual cross-tenant access or sensitive-field access.
- Rising authorization errors or sequential ID probing.

**Integrity signals:**

- Failed update rates, version conflicts, or invalid state transitions.
- Duplicate transactions, unusual amounts, or reconciliation mismatches.
- Changes to permissions, owners, tenants, or privileged attributes.
- Sensitive actions lacking audit events or missing approvers.

**Availability signals:**

- p95/p99 latency, error rates, concurrent requests, and queue depth.
- CPU, memory, connection pools, I/O, and bandwidth.
- Retries, timeouts, circuit breakers, and dependency errors.
- Quota consumption or billable dependency costs.
- Load skew across tenants.

**Business loss signals:**

- Rates of refunds, cancellations, complaints, or manual interventions.
- Number of affected customers or partners.
- Financial discrepancies and reconciliation delays.
- SLA incidents, outage duration, and recovery time.
- Volume of data requiring scoping, revocation, or breach notification.

Design logs and metrics intentionally. Capture enough detail to investigate without logging secrets or full sensitive payloads. Use correlation IDs to link steps in a flow, while controlling access, retention, and integrity of audit logs.

## 12. Common Assessment Mistakes

1. **Assessing only at the system level.** Concluding "the system has authentication" does not prove each endpoint checks the right object and action.
2. **Recording CIA without consequences.** A label like "confidentiality: high" does not explain what data leaked, who is affected, and what the organization must do.
3. **Collapsing all impacts into an average score.** Averaging can hide one dimension with catastrophic consequences.
4. **Treating all data as equally sensitive.** Public emails, recovery codes, and payment info carry different impact levels.
5. **Trusting the client or gateway.** Client-sent tenant IDs, owner IDs, monetary values, and states must be verified on the server.
6. **Checking permissions only at the function level.** Having API call permission does not grant access to every object or property.
7. **Ignoring endpoint chains.** Several seemingly low-risk endpoints can combine into a full exploit chain.
8. **Equating availability with server uptime.** A responding service that is too slow to complete transactions still fails business requirements.
9. **Scoring likelihood by gut feeling.** Scores must rest on reachability, exploitability, testing, and observed data.
10. **Assuming controls on paper are effective.** Verify controls actually apply to the exact endpoint and detect bypasses.
11. **Ignoring recoverability.** Backups do not undo downloaded data leaks, externally executed transactions, or lost trust.
12. **Failing to update assessments.** Changes to APIs, schemas, roles, tenants, dependencies, or workflows alter impact and likelihood.

## 13. Endpoint Assessment Checklist

Before concluding an assessment, confirm the following are answered or explicitly marked unknown:

- [ ] Endpoint, method, actor, object, action, tenant, and business state are identified.
- [ ] Asset owners and relevant sensitive data are identified.
- [ ] Relevant confidentiality, integrity, and availability scenarios are documented.
- [ ] Function-level, object-level, and property-level authorization are verified.
- [ ] Business rules, state transitions, replay, and concurrency are verified.
- [ ] Input validation, SSRF, resource limits, and external dependencies are reviewed.
- [ ] Technical impacts are translated into concrete business consequences.
- [ ] Impact, likelihood, confidence, and scoring rationale are recorded.
- [ ] Inherent risk and residual risk are distinguished.
- [ ] Control effectiveness is verified by tests or implementation evidence.
- [ ] Logs, metrics, audit events, and monitoring signals are defined.
- [ ] Remediation owner and residual risk acceptance criteria are documented.

## 14. Conclusion

Assessing confidentiality, integrity, availability, and business loss bridges technical weakness lists and real-world API consequences. Confidentiality focuses on who can know the data; integrity focuses on who can change data and state; availability focuses on sustaining service delivery; business loss describes actual harm to the organization and stakeholders.

A high-quality assessment always ties to a concrete endpoint, object, actor, and business flow. It states the scenario, blast radius, scoring rationale, existing controls, gaps, and evidence needed. From there, engineering teams can design proper authorization, validate data and state server-side, limit resources, protect data, test abnormal paths, and monitor meaningful signals.

The ultimate goal is not producing a neat risk number. The goal is understanding what can happen, who will be affected, what the organization could lose, and which controls reduce risk to an acceptable level.
