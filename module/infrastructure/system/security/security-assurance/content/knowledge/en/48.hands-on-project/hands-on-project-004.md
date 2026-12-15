# Building a Threat Model: Security Assurance Hands-on Project

## 1. Objectives and Deliverables

**Threat modeling** is a structured activity to identify what a system needs to protect, where threats can emerge, what the consequences are, and which safeguards need to be implemented or verified. In **Security Assurance**, a threat model is not just an architecture diagram: it is a **traceable input** for defining security requirements, selecting controls, planning tests, assessing residual risk, and providing evidence for releases/audits.

This hands-on exercise belongs to the **Hands-on Project** chapter of the `SECURITY_SECURITY_ASSURANCE` service. Learners will build a threat model for a fictional ordering application, then translate the analysis into a **risk register, remediation backlog, and evidence plan**. No real system access is needed; all accounts, data, APIs, and threats are illustrated within an authorized environment.

Upon completion, you should be able to:

1. Define scope, business objectives, critical assets, and architectural assumptions.
2. Draw a **Data Flow Diagram (DFD)** with actors, processes, data stores, data flows, and **trust boundaries**.
3. Use **STRIDE** to identify concrete threat scenarios at each flow/component.
4. Analyze preconditions, consequences, existing controls, gaps, and justify risk rankings.
5. Select risk treatments, assign owners, define security requirements, and specify verification methods.
6. Build a **threat → control → test → evidence matrix**, stating the limitations of each conclusion.
7. Propose how to update the threat model when architecture, data, risks, or deployment approaches change.

### 1.1. Minimum Output Set

| Deliverable | Content | Passing criteria |
| --- | --- | --- |
| `TM-SCOPE.md` | Scope, assets, assumptions, related systems, and out-of-scope items | Includes owner, assessment date, version, and exclusion rationale |
| `TM-DFD` | DFD with flow IDs and trust boundaries | Others can trace the path of sensitive data |
| `TM-THREATS` | Threat register with unique IDs per scenario | Each threat links to asset/flow, impact, and evidence to verify |
| `TM-RISKS` | Priority tiers, ranking rationale, residual risk | Does not treat risk score as an absolute conclusion |
| `TM-CONTROLS` | Control requirements, owners, treatment plan, and acceptance criteria | Distinguishes active controls from planned new controls |
| `TM-EVIDENCE` | Test cases, evidence sources, scope, and PASS/FAIL/UNKNOWN criteria | Does not close a threat merely on a verbal commitment |
| `TM-REVIEW` | Reviewer, decisions, findings, exceptions, and review triggers | Includes history and maintenance plan |

The filenames above are **suggested exercise outputs only**; you are not required to create actual files in the current project.

## 2. Project Context: OrderHub

Suppose an enterprise operates **OrderHub**, an ordering application for customers and support staff. Users log in, view carts, place orders, pay via an external provider, and track status. Support staff may only read the minimum information needed to handle requests. Exercise data is fictional.

### 2.1. Current Architecture

| Component | Role | Characteristics to analyze |
| --- | --- | --- |
| Web/mobile client | Displays account, cart, order history | Runs on devices outside server control |
| API Gateway | TLS termination, routing, rate limiting, and initial authentication | Internet → application system boundary |
| Identity Provider (IdP) | Login, token issuance, or session federation | Identity source and claims requiring verification |
| Order API | Manages cart, orders, and access permissions | Enforces object-level authorization, input validation |
| Order Database | Stores orders, customer IDs, statuses, and shipping addresses | Personal/business data requiring protection |
| Payment Provider | Processes payment transactions | Third party, separate organizational trust boundary |
| Payment Webhook Endpoint | Receives transaction status notifications | External inbound flow requiring source authentication |
| Message Queue | Publishes paid-order events | Decouples sync/async processing, replay potential |
| Notification Worker | Consumes queue and sends notification emails | Needs least-privilege data and secret access |
| Support Console | Support staff check order statuses | Privileged access, separation of duties |
| Central Logging/Monitoring | Collects security and operational events | Checks for no data leaks, coverage, and integrity |

### 2.2. In-Scope Functionality

Hands-on scope covers **login and identity resolution**, **placing/viewing orders**, **handling payment callbacks**, **publishing events via queue**, **notifications**, **support access**, and **recording audit events**. Examine configuration and controls at integration points, without deep-diving into the payment provider's internal security.

Out of scope for the first iteration: the provider's card fraud-detection algorithms, end-user device hardware security, carrier-scale DDoS defense, and physical data center procedures. **Exclusions must be recorded as assumptions and risks/dependencies**, not erased from team awareness.

### 2.3. Permitted Assumptions

- OrderHub supports multiple customers (tenants/users) and must prevent one customer from reading another customer's orders.
- The API uses HTTPS; all traffic to Order API passes through the gateway by design. **This assumption must be verified** in the actual network.
- Payment Provider sends callbacks through a public endpoint. The system must verify messages before altering order status.
- Support Console is for staff with appropriate roles; order-viewing actions must be audited.
- Tokens, secrets, and sensitive data must not be stored in exercise submissions or sample outputs.
- All test examples are **internal simulations or authorized environments**, never tested against real users or partners.

Unverified assumptions must carry an `assumption_id` and `verification_owner`. When an assumption proves false, the threat model may require substantial updates.

## 3. Preparing the Workshop

A practice session can run with a small group combining architecture and risk expertise. Roles may be combined if conflicts of interest are controlled:

| Role | Contribution | Decisions/evidence |
| --- | --- | --- |
| Facilitator / Security Assurance | Guides STRIDE, maintains scope, records assumptions and findings | Workshop record and ranking methodology |
| Product/Business Owner | Identifies critical data, business impact, abuse scenarios | Business impact and criticality |
| Solution Architect | Explains components, data flows, trust boundaries | DFD and architectural assumptions |
| Dev/API Owner | Details authentication, authorization, validation, business logic | Control implementation and test plan |
| SRE/Platform | Details IAM, network, secrets, logging, deployment, backup | Runtime/configuration evidence |
| Risk Owner | Approves risk decisions within delegated authority | Residual risk decision |
| Independent reviewer when needed | Checks scope, rationale, evidence, and gaps | Review result and follow-up |

Inputs should include current architecture diagrams, API/actor lists, data classification, asset inventory, security requirements, relevant incidents/findings, and risk assessment policy. **You do not need a perfect architecture before the workshop**; missing data is an evidence gap to record, not a reason to invent system details.

### 3.1. Suggested Learning Time Allocation

| Phase | Content | Illustrative duration |
| --- | --- | --- |
| A | Align on scope, assets, assumptions | 20 minutes |
| B | Draw DFD and trust boundaries | 30 minutes |
| C | Brainstorm STRIDE, threat scenarios | 40 minutes |
| D | Assess risks and select controls | 35 minutes |
| E | Build evidence plan and report | 35 minutes |
| F | Peer review and handoff | 20 minutes |

Durations are examples for the lesson; in practice they depend on complexity and information availability. Prioritize **verifiable outcomes**, rather than forcing the team to hit a fixed threat quota.

## 4. Step A — Define Scope, Assets, and Impact

### 4.1. Inventory of Assets to Protect

| Asset ID | Asset | Critical security properties | Impact if control is lost |
| --- | --- | --- | --- |
| `AS-01` | User tokens/sessions | Confidentiality, integrity, expiry, and session binding | Account/access takeover |
| `AS-02` | Orders and shipping details | Confidentiality, integrity, user isolation | Data disclosure, unauthorized order modification |
| `AS-03` | Payment status decisions | Source authentication, integrity, anti-replay | False payment recognition, financial loss |
| `AS-04` | Provider integration secrets | Confidentiality, revocability, and rotation | Service impersonation or API abuse |
| `AS-05` | Support staff privileges | Least privilege, auditability, expiration | Access beyond operational purpose |
| `AS-06` | Queue events and processing state | Integrity, availability, idempotency | Wrong order emails, duplicate notifications, lost events |
| `AS-07` | Audit logs and security evidence | Completeness, integrity, confidentiality, retention | Loss of investigation and control-proof capability |
| `AS-08` | Order API availability | Availability, recoverability | Lost sales or order backlog |

This table does not replace data classification under actual policy. Learners must ask: is any new data being collected? Are card details stored? Even if the payment gateway offloads card entry to the provider, **never assume OrderHub holds zero sensitive payment data**; verify exactly what data is received, stored, and logged.

### 4.2. Writing Security Objectives

Examples:

- `OBJ-01`: users may only access and modify order data they are authorized for.
- `OBJ-02`: only valid payment messages bound to the matching transaction may update an order.
- `OBJ-03`: support privileges obey least privilege and have an audit trail.
- `OBJ-04`: transaction state is handled consistently even with duplicate callbacks or queue delays.
- `OBJ-05`: sensitive events are traceable without putting unnecessary secrets/PII into logs.

Objectives must become **verifiable requirements and claims** in subsequent steps, rather than stopping at slogans like "API must be secure".

## 5. Step B — Draw the Data Flow Diagram (DFD)

The DFD must show actors, processes, data stores, and data flows **with direction, name, and key content**. Use flow IDs so threats can point to exact points of origin.

```mermaid
flowchart LR
    subgraph TB0["TB-0: External user/device"]
        User["Customer"]
        Staff["Support staff"]
    end
    subgraph TB1["TB-1: Public/edge zone"]
        GW["API Gateway"]
        Hook["Payment Webhook Endpoint"]
    end
    subgraph TB2["TB-2: Application processing zone"]
        Order["Order API"]
        Queue["Message Queue"]
        Worker["Notification Worker"]
        Console["Support Console"]
    end
    subgraph TB3["TB-3: Storage and data"]
        DB[("Order Database")]
        Logs[("Central Audit Logs")]
    end
    subgraph TB4["TB-4: Third-party systems"]
        IDP["Identity Provider"]
        Pay["Payment Provider"]
    end
    User -->|"F-01: Login"| IDP
    User -->|"F-02: API token, view/place order"| GW
    GW -->|"F-03: Routed order request"| Order
    Order -->|"F-04: Query/update order"| DB
    Order -->|"F-05: Create payment request"| Pay
    Pay -->|"F-06: Status callback"| Hook
    Hook -->|"F-07: Verified payment"| Order
    Order -->|"F-08: Domain event"| Queue
    Queue -->|"F-09: Event to worker"| Worker
    Staff -->|"F-10: Support access"| Console
    Console -->|"F-11: Read order via API"| Order
    Order -->|"F-12: Security events"| Logs
    Hook -->|"F-13: Webhook audit"| Logs
    Console -->|"F-14: Access audit"| Logs
```

The diagram above is a **logical DFD**: it does not claim that network segmentation, authentication, or encryption is actually implemented. Each trust boundary is drawn to remind us that data crosses zones with different operators, trust levels, or authentication mechanisms. A process inside an internal zone **must not be trusted by default**.

### 5.1. Detailed Flow List

| Flow | From → to | Key data | Trust assumptions to verify |
| --- | --- | --- | --- |
| `F-01` | Client → IdP | Credentials and identity assertion | Trusted IdP, appropriate MFA/session policy |
| `F-02` | Client → Gateway | Token, request ID, order ID | Token must be validated, input untrusted |
| `F-03` | Gateway → Order API | Principal claims, request context | Gateway cannot be bypassed; API does not trust forged headers |
| `F-04` | Order API → DB | User/tenant ID, order data | Service identity has least privilege, queries bind owner |
| `F-05` | Order API → Provider | Payment reference and signed/authenticated request | Partner endpoint and credentials verified |
| `F-06` | Provider → Webhook | Payment reference, status, timestamp, message ID | Callback untrusted until authentication and replay checks pass |
| `F-07` | Webhook → Order API | Authenticated payment event | Only valid events may trigger state changes |
| `F-08/F-09` | Order API → Queue → Worker | Order event, idempotency key | Producer/consumer permissions and message integrity |
| `F-10/F-11` | Staff → Console → Order API | Staff principal, lookup reason, order reference | API-side authorization and audit for privileged access |
| `F-12–F-14` | Application → Log store | Actor, action, outcome, trace ID | No secret leakage, synchronized time, and evidence preservation |

Add **protocols, transport encryption, authentication points, data retention, and error flows** if the exercise environment calls for them. Many diagrams only depict the "happy path"; threats often emerge in retries, timeouts, duplicate callbacks, revocation, or failure modes.

### 5.2. Hands-On Exercise with the DFD

Answer for yourself:

1. When a callback arrives from the Internet, which component authenticates the source and ensures the payload wasn't tampered with?
2. If Order API can be reached directly from another network bypassing the Gateway, is trusting authentication headers from the Gateway sufficient?
3. Where is order data stored and who has direct read access?
4. If the worker receives the same event twice, does the system send two emails or perform two unintended business actions?
5. Who can modify/delete audit logs, and are actions by admins themselves recorded?

**Output:** a reviewed DFD, list of uncertainties, owners, and evidence required to verify assumptions.

## 6. Step C — Identify Threats Using STRIDE

**STRIDE** suggests six threat categories. It helps workshops look beyond CVE-based vulnerabilities to examine identity, data flows, business logic, and availability.

| Letter | Category | Questions to ask at a flow/component |
| --- | --- | --- |
| **S — Spoofing** | Identity spoofing | How does the system know who the caller/callback/service actually is? |
| **T — Tampering** | Unauthorized data modification | Can requests, events, states, or stored data be altered undetected? |
| **R — Repudiation** | Repudiation of actions | Can we prove who did what, when, and with what outcome? |
| **I — Information disclosure** | Information leakage | Can sensitive data leak via APIs, logs, errors, support console, or storage? |
| **D — Denial of service** | Service disruption | Can any input/condition exhaust resources, saturate queues, or halt workflows? |
| **E — Elevation of privilege** | Privilege escalation | Can a user or service perform actions beyond its granted permissions? |

STRIDE is a **questioning framework**, not an automatic risk assessment. In practice, a threat may span multiple categories and require examining privacy, abuse/fraud, business logic, supply chain, and operational misuse.

### 6.1. Applying STRIDE to Specific DFD Elements

Instead of asking broadly "is the system easy to spoof?", examine **a specific point**:

- **F-02/F-03:** if the API trusts a user ID supplied by the client or unverified proxy headers, what happens?
- **F-04:** if the DB query checks only order ID without binding principal/tenant, who can read other orders?
- **F-06:** can an unauthenticated callback transition an order to `PAID`?
- **F-08/F-09:** if an event is sent multiple times or forged, does the worker misprocess it?
- **F-10/F-11:** can the support role view all data fields or grant itself higher privileges?
- **F-12–F-14:** do audit logs capture required events while avoiding tokens or customer data?

### 6.2. Verifiable Threat Description Template

Each threat should follow this structure:

> **If** actor X achieves condition Y at flow/component Z, **then** they can perform action A, **leading to** impact B on asset C; **current control** D does/does not prevent it, and **evidence** E is needed to verify.

Avoid statements like "API can be hacked" because actor, entry point, asset, consequence, and verification criteria are unclear. Also avoid assuming a flaw definitely exists before observation; a threat model captures **scenarios to evaluate**, and evidence determines whether a technical finding exists.

## 7. Illustrative Threat Register for OrderHub

The table below lists **threat candidates**, not confirmation that OrderHub actually has vulnerabilities.

| Threat ID | STRIDE | Analysis point | Threat scenario and affected asset |
| --- | --- | --- | --- |
| `TH-01` | E / I | F-02/F-03/F-04 | User accesses another account's order if object authorization lacks binding (`AS-02`) |
| `TH-02` | S / T | F-06/F-07 | Forged or tampered callback causes false payment status update (`AS-03`) |
| `TH-03` | T / D | F-06/F-08 | Valid callback or event processed repeatedly, causing inconsistent business state/actions (`AS-03/06`) |
| `TH-04` | E / I | F-10/F-11 | Support staff view or modify beyond role scope and job need (`AS-02/05`) |
| `TH-05` | I | F-12–F-14 | Tokens, shipping data, or secrets written into logs (`AS-01/02/04/07`) |
| `TH-06` | D | F-02/F-08/F-09 | Abnormal traffic/queue backlog degrades availability or delays processing (`AS-06/08`) |
| `TH-07` | R / T | F-12–F-14 | Audit events missing, altered, or unattributable to actor and action (`AS-07`) |
| `TH-08` | S / E | F-03/F-05 | Service identity or token abused if permissions/secret controls are weak (`AS-01/04`) |
| `TH-09` | T / E | F-04 | Query or transaction lacks state/limit checks enabling unauthorized order state transitions (`AS-02/03`) |
| `TH-10` | I / T | F-09 | Worker uses unvalidated message data, potentially leaking data or misprocessing (`AS-02/06`) |

### 7.1. Distinguishing Threat, Vulnerability, and Finding

- **Threat scenario:** a possible situation (e.g., TH-01).
- **Vulnerability/weakness:** a specific flaw in source code, configuration, or design that makes the scenario feasible.
- **Finding:** an assessment outcome backed by evidence confirming a violation or control gap within scope.

Do not mark `TH-01=CONFIRMED` merely because the app has `/orders/{id}`. Server-side authorization and related access paths must be inspected. A threat assessed as "currently controlled" can still be retained for monitoring when architecture changes.

## 8. Step D — Risk Ranking and Prioritization

The goal of ranking is to choose **what to test or treat first**, not to fabricate an ostensibly exact number. Use your organization's approved risk methodology; the table below is an **illustrative classroom scale**.

### 8.1. Conventional Qualitative Scale

| Level | Likelihood / exploit conditions (L) | Impact (I) |
| --- | --- | --- |
| 1 — Low | Requires multiple unlikely conditions or entry point is heavily restricted | Limited impact, rapidly recoverable |
| 2 — Medium | Feasible under certain conditions and controls have limitations | Affects a group of users or an important function |
| 3 — High | Broad access, easily satisfied conditions, or controls lack proven effectiveness | Widespread sensitive data exposure, severe transaction errors, or major disruption |

For practice only, `priority_score = L × I` yielding values from 1 to 9:

| Illustrative score | Priority tier |
| --- | --- |
| 1–2 | Low |
| 3–4 | Medium |
| 6 | High |
| 9 | Critical |

There are no scores of 5, 7, or 8 in the product of two 1–3 scales; this table is **not** a general risk measurement standard. A product does not indicate actual probability or monetary loss. Where legal, safety, or special data impact criteria exist, an organization may mandate a **minimum priority** regardless of the product.

### 8.2. Initial Exercise Assessment Table

| Threat | L | I | Illustrative score | Rationale for verification |
| --- | ---: | ---: | ---: | --- |
| `TH-01` — Flawed object authorization | 3 | 3 | 9 / Critical | Public endpoint and multi-customer data; control requires verification |
| `TH-02` — Forged webhook | 2 | 3 | 6 / High | Third-party inbound flow affecting payment state |
| `TH-03` — Replay/duplicate event | 2 | 2 | 4 / Medium | Asynchronous retries exist; impact depends on idempotency and business logic |
| `TH-04` — Support overprivilege | 2 | 3 | 6 / High | Centralized data-viewing privileges carry high impact |
| `TH-05` — Data leakage via logs | 2 | 3 | 6 / High | Logs may be copied/retained long-term if data filtering is wrong |
| `TH-06` — Queue exhaustion | 2 | 2 | 4 / Medium | Availability depends on buffering, rate limits, and retries |
| `TH-07` — Loss of audit integrity | 2 | 2 | 4 / Medium | Detection/investigation capability degraded |
| `TH-08` — Service identity abuse | 2 | 3 | 6 / High | Service credentials/permissions can expand blast radius |
| `TH-09` — State transition flaw | 2 | 3 | 6 / High | Can cause business and reconciliation discrepancies |
| `TH-10` — Worker trusts invalid events | 2 | 2 | 4 / Medium | Need to verify schema validation, authorization, and message origin |

**These are assumptions for learning prioritization**, not an approved risk assessment. In a real project, every score must cite evidence, assumptions, trust boundaries, exploitability, and impact. For items lacking data, mark `UNCERTAIN` and request further checks rather than fabricating certainty.

### 8.3. Distinguishing Inherent and Residual Risk

- **Inherent risk** describes the scenario's danger before fully factoring in the effectiveness of controls under evaluation.
- **Current risk** must be based on deployed controls and operational evidence.
- **Residual risk** is the risk remaining after treatment; it may be an estimate before implementation or a verified result after implementation.

For example, `TH-02` may decrease if the endpoint verifies callback signatures and binds the message to the order/payment reference, yet **secret rotation, replay windows, duplicate delivery, and log-source failure** must still be considered. Do not lower risk merely because an architecture doc contains the words "signature verification".

## 9. Step E — Design Controls Corresponding to Threats

Each proposal must link to a specific threat and security objective; pick controls sufficient to reduce risk rather than just "adding a WAF" to every situation.

| Control ID | Related threats | Proposed requirement/control | What must be proven |
| --- | --- | --- | --- |
| `C-01` | TH-01, TH-04 | Server-side authorization per user/tenant and scope; enforced on every object operation | Two different users/tenants cannot access or modify each other's objects |
| `C-02` | TH-02 | Authenticate webhook origin and integrity, bind to transaction | Invalid callbacks do not alter state |
| `C-03` | TH-03, TH-09 | Idempotency and state-machine validation on payment updates | Duplicate/out-of-order events do not create erroneous transactions |
| `C-04` | TH-04, TH-08 | Least privilege, role separation, access reviews, and privileged access controls | Effective privileges do not exceed business need |
| `C-05` | TH-05 | Log redaction, event-field allowlisting, and sensitive-data checks | Secrets/tokens/PII are not logged outside policy |
| `C-06` | TH-06 | Rate limits, timeouts, queue bounds, retry backoff, backlog monitoring | System bounds the impact of abnormal traffic/queues |
| `C-07` | TH-07 | Security audit events, time sync, retention, log protection, and missing-source alerts | Key events are traceable and not silently lost |
| `C-08` | TH-08 | Secret management, workload identity, resource-scoped permissions, rotation | Credentials are unexposed and can be revoked/monitored |
| `C-09` | TH-09 | Transaction invariants and server-side business-state validation | Cannot transition into invalid states violating business rules |
| `C-10` | TH-10 | Schema validation, producer/consumer permissions, dead-letter error handling | Worker rejects invalid payloads and contains impact |

To avoid a "paper security checklist", each control must have an **owner, scope, implementation status, verification method, evidence, failure modes, and limitations**.

### 9.1. Preventive, Detective, and Recovery Controls

- **Preventive:** authorization, webhook authentication, least privilege, input/schema validation, inter-service mTLS where appropriate.
- **Detective:** audit logging, anomaly alerts, unusual IAM changes, queue backlog, and control health monitoring.
- **Corrective/recovery:** secret revocation, rollback/temporary blocking, safe replay, data recovery, incident handling, and remediation.

A detective control can reduce **exposure duration** when acted upon promptly, but does not block an attack by itself. Do not treat a working alert as proof that a business-logic flaw has been fixed.

### 9.2. Security Requirements in Testable Form

Examples:

- `SR-01`: every order-read request must verify the principal's access against `order.owner_id` or applicable policy; deny if unauthorized.
- `SR-02`: accept payment state changes only from authenticated callback sources, matching transaction, and valid state transition.
- `SR-03`: processing the same message/payment event multiple times must not produce invalid duplicate business changes.
- `SR-04`: staff see only fields required for their task; sensitive accesses are audited.
- `SR-05`: security logs contain no token values, secrets, or personal data beyond policy.
- `SR-06`: loss of log forwarding or consumer backlog exceeding threshold must emit an owned monitoring signal.

Testable requirements still require implementation details: defining "matching transaction", allowed states, staff scope, redaction policy, backlog thresholds, and response times. Do not hardcode one universal threshold for every business.

## 10. Step F — Turn the Threat Model into an Evidence Plan

Threat modeling is only part of assurance. Each treatment target needs **claim → test/observation → evidence**. The following matrix connects workshop outputs to release/operational decisions.

| Threat / control | Claim to prove | Valid verification activity | Evidence to retain |
| --- | --- | --- | --- |
| TH-01 / C-01 | Users only read/modify orders they have rights to | Cross-user/cross-tenant tests, negative API cases in test env | Test run, principal/scope, results, commit, and artifact digest |
| TH-02 / C-02 | Unauthenticated callbacks are rejected without DB changes | Mock provider with valid/invalid messages | Webhook validation report, sanitized logs, and order state |
| TH-03 / C-03 | Repeated callbacks/events cause no double effects | Idempotency, concurrency, and out-of-order tests | Test report, idempotency key behavior, before/after DB state |
| TH-04 / C-04 | Staff cannot exceed role scope | Access matrix test, IAM review, and audit events | Role grants, test results, and access review |
| TH-05 / C-05 | No secrets/tokens logged | Log schema check, integration test with synthetic data | Masked log samples, validation result |
| TH-06 / C-06 | Rate/queue controls meet requirements | Bounded load test in authorized environment | Performance report, alerts, SLOs, and test limits |
| TH-07 / C-07 | Critical audit events captured and protected | End-to-end event test, retention and delete-permission check | Source/collector health, event ID, policy, and audit logs |
| TH-08 / C-08 | Workloads hold only required permissions | IAM policy analysis and scoped effectiveness tests | IAM snapshot, review, secret rotation event |
| TH-09 / C-09 | Order state obeys state machine | Business invariant tests with synthetic data | Test matrix, DB transaction evidence |
| TH-10 / C-10 | Worker validates messages before processing | Schema/authorization negative tests | Consumer test report, DLQ/alert evidence |

**A passing test file does not automatically prove every runtime deployment passes.** Record commit, artifact digest, environment, dataset, timestamp, tool/version, and verifier. For continuously operating controls, add monitoring evidence and a review schedule.

### 10.1. Claim – Argument – Evidence Example

Example for TH-01:

- **Claim `CL-01`:** in release `R-1` of production Order API, order read/modify paths within defined scope enforce per-order access control.
- **Argument:** all handlers in scope pass through an authorization layer using trusted principal context and ownership/tenant policy; negative tests verify unauthorized cases are denied.
- **Evidence:** endpoint/handler inventory, code review, static/dynamic tests, pipeline reports tied to the artifact, runtime deployment digest, and authorization-failure monitoring logs.
- **Limitations:** uninventoried internal endpoints are not covered; client caches and support exports require additional assessment.
- **Decision:** if internal endpoint evidence is missing, mark `UNKNOWN/EVIDENCE_GAP`; do not claim the entire system passes completely.

This is an **assurance case**: the conclusion is only as strong as the chain of reasoning and evidence supporting it.

## 11. Defensive Testing Examples in Authorized Environments

There is no need to attack a live production system. You can simulate via unit/integration tests or mock services using synthetic data.

### 11.1. Cross-User Authorization

```gherkin
Feature: Object-level authorization for orders
  Scenario: A customer can view their own order
    Given customer A is authenticated
    And order OA belongs to customer A
    When customer A requests order OA
    Then the request succeeds

  Scenario: A customer cannot view another customer's order
    Given customer A is authenticated
    And order OB belongs to customer B
    When customer A requests order OB
    Then access is denied
    And no order data of customer B is returned
    And the security event is recorded without sensitive values
```

Acceptance criteria are not just HTTP status codes; verify **response body, side effects, cache, and audit evidence**. For multi-tenant APIs, also test principals in other tenants and support roles; use completely synthetic data.

### 11.2. Webhook Integrity and Idempotency

```gherkin
Feature: Validated payment status updates
  Scenario: A valid event is processed once
    Given a test order with status PENDING
    And a verified test webhook for its payment reference
    When the same event is delivered twice
    Then the order follows a valid state transition
    And no duplicate business effect occurs

  Scenario: An invalid webhook does not mutate an order
    Given a test order with status PENDING
    And a webhook that fails source or integrity validation
    When the webhook is received
    Then the event is rejected
    And the order remains unchanged
    And a sanitized security event is recorded
```

Do not include real signing secrets or real payment account details in reports. A `PASS` result proves only **the executed cases** on the recorded environment/version.

### 11.3. Log Data Minimization

Generate test events containing **synthetic values** marked for testing, then verify log output does not expose disallowed fields (tokens, secrets, shipping details outside policy). Results should record:

- Log schema with field allowlist and owner.
- Application/logging pipeline version.
- Which cases were tested and which were not.
- Masked samples and verification status from source to storage.
- How collector disconnection is detected.

## 12. Sample Threat Register for Handoff

The following YAML illustrates document content only and is not a mandatory schema:

```yaml
threat_id: TH-01
title: Cross-user order access
model_version: 1
risk_scenario:
  actor: unauthorized_customer
  entry_point: F-02
  trust_boundaries: [TB-0, TB-1, TB-2, TB-3]
  affected_assets: [AS-02]
  description: >
    An authenticated user may access an order owned by another user
    if object-level authorization is not consistently enforced.
assumptions:
  - Order API uses a trusted principal context.
  - All order endpoints are inventoried.
assessment:
  likelihood: 3
  impact: 3
  priority: CRITICAL
  confidence: NEEDS_VERIFICATION
controls:
  current: []
  planned: [C-01]
verification:
  test_ref: TEST-AUTH-01
  expected_evidence:
    - endpoint_inventory
    - authorization_test_report
    - deployment_artifact_digest
owner:
  technical: order-api-team
  risk: orderhub-risk-owner
status: ASSESSMENT_REQUIRED
residual_risk_status: UNASSESSED
next_review_trigger:
  - authorization_design_change
  - new_order_endpoint
```

Scores `likelihood=3` and `impact=3` here follow the classroom scale only and cannot be reused as real risk metrics. When adding evidence and confirming existing controls, **version the assessment results** rather than overwriting history.

### 12.1. Minimum Standard for a Threat Record

A threat record adequate for governance should contain:

1. `threat_id` and model version/scope.
2. Exact actor, entry point, flow, trust boundary, asset, and consequence.
3. Assumptions requiring verification and evidence gaps.
4. Assessment with methodology, rationale, and confidence level.
5. Current and planned controls with owners.
6. Test/evidence plan with clear acceptance criteria.
7. Treatment decision, residual risk, and authority if acceptance is needed.
8. Links to findings, remediation, release/change, and review triggers.

## 13. Backlog Prioritization and Work Assignment

To operationalize threat modeling, create an auditable backlog:

| Illustrative priority | Work item | Links | Definition of done |
| --- | --- | --- | --- |
| P0 | Verify object authorization across all in-scope order endpoints | TH-01, SR-01, C-01 | Complete endpoint inventory, negative tests pass, reviewer confirms |
| P0 | Verify webhook origin and state update | TH-02, SR-02, C-02 | Invalid callbacks rejected, payment binding valid, evidence stored |
| P1 | Check staff permissions and audit | TH-04, C-04, C-07 | Role matrix, access review, event tracing pass |
| P1 | Control secrets/service accounts | TH-08, C-08 | Secret lifecycle, least privilege, and revocation evidence |
| P1 | Check PII/tokens in logs | TH-05, C-05 | Redaction tests pass across required sources |
| P2 | Idempotency and state invariants | TH-03, TH-09, C-03, C-09 | Duplicate/out-of-order scenarios cause no errors |
| P2 | Queue resilience | TH-06, C-06 | SLO/rate/backlog tests pass within test scope |
| P2 | Consumer validation and DLQ | TH-10, C-10 | Invalid events handled safely with no side effects |

P0/P1/P2 ordering is illustrative. If the provider/architecture already has solid controls and evidence, priority may drop; if there is an active incident or more sensitive data than assumed, priority may rise.

**Do not consider a threat model complete while the backlog remains unresolved.** The model may be approved as *assessed* while remediation stays open; release decisions must separately evaluate residual risk and conditions for each threat.

## 14. Residual Risk and Exception Decisions

Even after verifying controls, risks may still remain:

- Valid callbacks when the provider suffers an outage.
- Certain legacy endpoints unable to migrate immediately to the new authorization design.
- Detective controls relying on telemetry that could drop.
- Support staff holding necessary privileges to work, yet carrying insider misuse risk.
- Queue systems still risking notification loss during a broad outage.

The risk owner must assess **residual risk** based on available evidence. Options are further reduction, avoidance, sharing part of the impact, or conditional acceptance per policy.

If a temporary exception is granted for an endpoint, minimum requirements include:

- Exact `threat_id`, asset/scope, deviated requirement, and rationale.
- Compensating controls and how their effectiveness is monitored.
- Approving authority, start/end timestamps, and review schedule.
- Root remediation owner, milestones, and deadline.
- Triggers for revocation or reassessment upon signs of exploitation, scope change, or control failure.

**Exception approval does not prove the threat is gone or the control passes.**

## 15. Threat Model Review and Acceptance Criteria

A threat model should not be signed off as "passed" just because it has a DFD and many threats. Reviewers must evaluate **reasoning quality and traceability**.

### 15.1. Review Checklist

- [ ] Objectives, system scope, data, environments, and version are explicitly stated.
- [ ] DFD reflects current architecture and is reviewed by someone knowledgeable about the system.
- [ ] Flows carrying sensitive data, admin access, external providers, and async processing are numbered.
- [ ] Trust boundaries are clearly marked; the assumption "internal = trusted" has been challenged.
- [ ] STRIDE is applied to key flows/components, considering business logic and privacy.
- [ ] Each threat has actor/condition/consequence/asset, not just generic labels.
- [ ] Risk assessment includes methodology, rationale, uncertainty, and accountable owners.
- [ ] Controls are mapped to threats with actual implementation status.
- [ ] Evidence plan has test cases, sources, scope, artifact/version, and PASS/FAIL/UNKNOWN criteria.
- [ ] Residual risk is assessed separately without treating partial mitigation as a root fix.
- [ ] Changes, findings, exceptions, owners, and due dates are linked.
- [ ] Review triggers and update processes when the system changes are defined.

### 15.2. Situations Requiring Scoped Conclusions

- **No reliable asset inventory:** cannot claim "analyzed the entire system".
- **Internal entry paths unverified:** cannot assert all requests go through the gateway.
- **Only ran a test suite in staging:** cannot automatically extrapolate results to all production configurations.
- **No data on provider internals:** record assumptions/third-party dependencies and request appropriate assurance.
- **Tests lost logs or collector lost permissions:** attach `EVIDENCE_GAP` rather than PASS.

The workshop goal is not to guarantee **every conceivable threat** was thought of; it is to demonstrate systematic analysis, transparent limitations, risk tracking, and updates when new evidence arrives.

## 16. Maintaining the Threat Model in the Development Lifecycle

A threat model is a **living document**. The following changes should trigger a review:

| Trigger | Model sections to review |
| --- | --- |
| Adding APIs or sensitive data | Assets, flows, authorization requirements, and retention |
| Adding payment providers/partners | Trust boundaries, webhooks/authentication, contracts, and incident coordination |
| Changing IdP or token model | Principal trust, authentication, token validation, and revocation |
| Changing queue/worker or retry logic | Idempotency, message integrity, availability, DLQ |
| Changing staff roles or broadening privileges | Least privilege, insider threat, access review, and audit |
| Changing network routes or gateway | Trust assumptions, public exposure, bypass paths |
| Major release/architecture launch | DFD, controls, evidence, risk scores, and regression tests |
| New incident or relevant CVE | Threat scenarios, likelihood, exploit conditions, and treatment plan |
| Compensating control loses effectiveness | Residual risk, exceptions, and urgent actions |
| Actual data differs from assumptions | Assumptions, model scope, and conclusion confidence |

Model versions should tie to **source/architecture versions and assessment milestones**, preserving history. Do not delete old threats just because a new release fixed them; transition them to `REMEDIATED_VERIFIED` with evidence and recheck when triggers occur.

### 16.1. Integrating the Model with CI/CD and Release Assurance

Parts that can be automated:

- Checking that new services have a `threat_model_ref` and owner.
- Prompting reviews when pull requests alter routes, permissions, external dependencies, or major deployment architecture.
- Linking security requirements to test pipelines, scans, and artifact digests.
- Blocking releases per policy when critical findings lack an appropriate risk decision.
- Collecting deployment evidence and monitoring drift/security-control health post-release.

Automation only helps **catch events and verify explicit properties**. Identifying new threats from business logic still requires people who understand the system and risks.

## 17. Hands-On Assignments for Learners

### 17.1. Mandatory Tasks

Independently create version 1 of the threat model for OrderHub **without merely copying the example tables**:

1. Write the scope and add at least **three assumptions needing verification**.
2. Draw your own DFD, including at least one error/retry flow and one support privilege flow.
3. Apply STRIDE across key flows; select **at least six distinct scenarios** with explained impacts.
4. Rank risks and justify the **top three highest-priority threats**.
5. Propose controls with owners, then write **at least four verifiable claims**.
6. Design tests/evidence for those claims; state the environment and PASS/FAIL/UNKNOWN criteria.
7. Open a remediation/validation backlog for controls lacking evidence.
8. Prepare a report for the risk owner containing **residual risk, gaps, and recommended decisions**.

### 17.2. Extension Scenario A — Adding Order Export Functionality

The Product Owner proposes letting support staff download a CSV file listing orders to handle complaints. Update the threat model:

- Which assets increase in sensitivity? Where else does data appear (downloads, browser cache, email, temporary storage)?
- Which boundaries are crossed and who can access the data?
- Which STRIDE and privacy-abuse threats emerge?
- How should export scope, purpose, masking, lifetime, and audit be controlled?
- What evidence proves the support role cannot export outside scope?

### 17.3. Extension Scenario B — Duplicate Payment Callbacks

The provider notes callbacks may be resent on timeouts. Specify:

- What is the threat scenario if OrderHub processes duplicates?
- What conditions distinguish a valid retried callback from a forged callback?
- Where are idempotency keys, uniqueness constraints, or state-transition guards needed?
- What test proves side effects do not duplicate under retries/concurrency?
- What residual risk remains if a component fails after updating the DB but before publishing the queue event?

### 17.4. Hands-On Grading Rubric

| Criterion | Suggested weight | Indicators of strong work |
| --- | ---: | --- |
| Scope/assets/assumptions | 15% | Clear, owned, does not hide unknowns |
| DFD/trust boundaries | 20% | Accurate flows, bidirectional data coverage, and numbered |
| Threat scenarios | 20% | Concrete, includes actor, conditions, and impact |
| Risk prioritization | 15% | Includes rationale, does not pretend exact quantification |
| Controls and test/evidence | 20% | Clear traceability, testable, states conclusion limits |
| Review/residual risk/handoff | 10% | Includes owners, findings, exceptions, and maintenance plan |

Weights are for learning only, not enterprise security risk assessment thresholds.

## 18. Common Mistakes in Threat Modeling

**1. Listing only attack types.** "SQL injection, XSS, DDoS…" is not an adequate threat model; you need assets, flows, conditions, consequences, and existing controls.

**2. Drawing diagrams without trust boundaries.** The team misses borders between client, edge, service, storage, and third parties, overlooking authentication assumptions.

**3. Trusting all internal components.** Backends, queues, and service identities can still be misconfigured or abused. Authentication, authorization, and audit are needed at enforcement points.

**4. Modeling only the happy path.** Retries, timeouts, duplicate callbacks, error flows, and admin actions can create severe risks.

**5. Using STRIDE as a checklist tally.** Hitting all six letters does not guarantee coverage of business logic, supply chain, privacy, or failure modes.

**6. Scoring without justification.** Unsubstantiated High/Critical ratings cause backlog misprioritization or dismissal.

**7. Writing wishful controls and treating them as active.** "Has MFA, has logging" must be proven for a specific scope and point in time.

**8. Ignoring residual risk.** A WAF or alert may only reduce one attack path; the root risk still requires treatment or authorized governance.

**9. Skipping evidence.** A threat marked "mitigated" without tests and deployment refs lacks sufficient assurance.

**10. Not updating when architecture changes.** A prior release's threat model cannot automatically cover newly added APIs, data, or providers.

## 19. Self-Check Questions and Final Handoff

Before submitting your report, try answering:

- Which points in the DFD process sensitive data, and who can cross those trust boundaries?
- Are there scenarios where a **legitimate principal** can still perform unauthorized actions?
- Does every high-priority threat have a **control, owner, test, and evidence reference**?
- Which evidence only proves **design** rather than **implementation** or **operation**?
- Can you pinpoint which threats are resolved, which are merely mitigated, which require risk acceptance, and which remain `UNKNOWN`?
- If a new release alters endpoints or configurations, who gets notified to review the model?
- Can a reviewer who did not attend the workshop reconstruct risk decisions from the documentation?

### 19.1. Sample Assurance Conclusion for Submission

> Threat model version **TM-OrderHub-v1** was developed for flows F-01 through F-14 and assets AS-01 through AS-08 based on architectural assumptions as of the assessment date. The team identified threat candidates TH-01 through TH-10, ranked risks to prioritize verification, and mapped proposed controls/test evidence. **It cannot yet be concluded that all risks are addressed** while unverified controls, unconfirmed assumptions, or undecided findings remain; those items are tracked in the backlog with owners and deadlines. This conclusion is valid within the published scope and version and requires review when architecture or risk conditions change.

Final reports must include evidence links and actual obtained results; this sample paragraph does not substitute for technical, risk-owner, or independent-reviewer sign-off.

---

**Remember:** A useful threat model is not a list of worries, but a **structured model of the system, assets, trust boundaries, threat scenarios, risk levels, security controls, and verification evidence**. In Security Assurance, the greatest value of this exercise is turning workshop reasoning into owned actions, clear completion criteria, and ongoing residual-risk tracking throughout development and operations.
