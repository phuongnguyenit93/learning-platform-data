# Learning Roadmap for Secure Design Principles

## 1. Goal and Approach

**Secure design** is the practice of embedding security requirements into architectural decisions right from the start: who can access which resources, which trust boundaries data crosses, which components have authority to do what, and how the system responds when errors occur or attacks happen. It is not merely adding authentication, encryption, or vulnerability scanners at the end of a project.

In **Introduction to Secure Design**, this roadmap guides learners from viewing systems and risks to **applying the principles of least privilege, secure defaults, defense in depth, and fail-secure error handling**, while also **identifying trust boundaries, reducing attack surfaces, and evaluating architectural decisions before implementation**.

Upon completion, learners will be able to:

1. Identify protected assets, actors, data flows, and trust boundaries in a system diagram.
2. Interpret and apply secure design principles to concrete decisions rather than memorizing definitions.
3. Spot common dangerous designs: overly broad permissions, default-allow access, single layers of defense, insecure failure states, and Internet-exposed admin interfaces.
4. Propose risk-reduction options and define how to verify them through tests, configurations, or design evidence.
5. Write a concise Architecture Decision Record (ADR) detailing residual risks and pre-deployment conditions.

**Recommended background:** basic familiarity with HTTP/APIs, databases, user accounts, and how application components communicate. Prior security specialization is not required. For each stage, study the concepts, apply them to a sample system, and self-check via questions or failure scenarios.

## 2. Overview of the Roadmap

```mermaid
flowchart TD
    A[1. Identify assets and protection goals]
    B[2. Map data flows and trust boundaries]
    C[3. Secure defaults and least privilege]
    D[4. Defense in depth and separation of duties]
    E[5. Fail-secure error handling]
    F[6. Reduce attack surface]
    G[7. Evaluate architecture before implementation]
    H[8. Capstone practice]
    A --> B --> C --> D --> E --> F --> G --> H
    B -. Update when architecture changes .-> G
    G -. Uncover new risks .-> B
```

Stages are ordered by dependency: granting proper permissions requires knowing assets and boundaries; designing layered defenses requires knowing what each layer protects; approving an architecture requires evidence for each decision. In real projects, this is an **iterative loop**: every architectural change may require revisiting the threat model and authorization checks.

| Stage | Focus | Learning Artifact | Completion Signal |
| --- | --- | --- | --- |
| 1. Assets and goals | What needs protection, users, incident impact | Asset list and security requirements | Can explain consequences when an asset is leaked, modified, or unavailable |
| 2. Trust boundaries | Entry points, data flows, external actors | Annotated data flow diagram | Identifies where identity, permissions, and inputs must be checked |
| 3. Permissions and defaults | Least privilege, deny by default, per-operation checks | Permission matrix and default policy | Unauthorized access attempts are denied |
| 4. Defense layers | Defense in depth, isolation, separation of duties | Control-layer diagram | Failure of one layer does not mean loss of all protection |
| 5. Error states | Fail secure, error messages, and recovery | Failure table and expected behaviors | Errors never grant permissions, leak secrets, or skip checks |
| 6. Attack surface | Reduce unnecessary ports, APIs, permissions, data, features | Reviewed attack surface inventory | Every public access point has a justified purpose |
| 7. Architecture review | Trade-offs, residual risk, evidence | Architecture Decision Record (ADR) | Named owner and concrete acceptance criteria |
| 8. Capstone | Connecting all principles | Design proposal with test scenarios | Defends decisions against review questions |

## 3. Running Scenario: Order Management Service

Suppose a team builds an API allowing customers to view and place orders; support staff view partial information to resolve complaints; a payment provider sends events to a webhook. The system has a database storing orders, shipping addresses, and payment states.

**Assets:** personal information, order data, payment status, service credentials, and continuity of order processing. **Actors:** customers, support staff, operations admins, payment provider, and unauthorized callers. This is a hypothetical scenario for practicing reasoning; never implicitly treat providers or internal networks as unconditionally trusted.

```mermaid
flowchart LR
    KH[Customer] -->|HTTPS| API[Order API]
    NV[Support staff] -->|Internal UI| API
    TT[Payment provider] -->|HTTPS Webhook| API
    API -->|DB connection| DB[(Order database)]
    API -->|Verified events| Q[Processing queue]
```

Mark at least three trust boundaries: **user device → API**, **external payment system → webhook**, and **API → data store/queue**. A request arriving over HTTPS does not mean the caller has rights to view an order. A webhook arriving from the Internet does not mean the payment event is valid. A service on a private network still requires restricted permissions against the database.

We will revisit this same scenario at each stage to see how the principles fit together.

## 4. Stage 1 — Identifying Assets and Protection Goals

Before picking mechanisms, ask: **what can be leaked, altered without authorization, spoofed, or disrupted; and who is impacted?** Distinguish functional requirements ("customers view their own orders") from security invariants ("customers never view or modify another customer's order").

For the order service, we can build a table:

| Asset or Operation | Goal to Preserve | Impact if Violated |
| --- | --- | --- |
| Shipping address and phone number | Readable only by authorized parties | Personal data leakage |
| Order ownership | Cannot be altered without authorization | Unauthorized viewing or handling of orders |
| `paid` status | Updated only from verified sources per business rules | Shipping unpaid goods or corrupting payment records |
| Webhook verification key | Never exposed to clients or logs | Attackers forge payment confirmations |
| Order API | Resource limits and reasonable resilience | Service outage, duplicate or lost orders |

**Practice:** pick three assets; for each record the accountable owner, who needs access, abuse scenarios, and impact. Avoid vague answers like "must be secure": goals must be specific enough to verify.

**Passing criterion:** write at least two security invariants convertible into tests—for example, "users in tenant A cannot read orders in tenant B" and "unauthenticated webhook requests cannot transition an order to paid status."

## 5. Stage 2 — Identifying Trust Boundaries and Attack Paths

A **trust boundary** is where data or requests cross from a scope with one set of security assumptions to another. Boundaries can lie between browser and API, between services, or between application and database. At each boundary, clarify who is trusted, on what evidence, and for which scope of actions.

Practice workflow:

1. Draw actors, services, data stores, and flows; note protocols, purposes, and sensitive data traversing each link.
2. Circle where external data enters, where permissions are checked, where valuable state changes occur, and where credentials/privileges are forwarded between components.
3. Ask abuse questions at each point: what happens if identity is spoofed, resource IDs are swapped, events are replayed, payloads are oversized, or dependencies fail?
4. Map risks to one or more controls; specify how to verify each control.

For example, `GET /orders/123` accepts an ID from the user. Swapping `123` for another account's ID is a required test case; validating a token alone is insufficient. Webhooks can be replayed multiple times; checking signatures alone does not prevent duplicate processing. Order state requires verifying event authenticity, valid state transitions, and idempotency.

**Passing criterion:** every external or boundary-crossing data flow answers three questions: *how is the source verified, what is the source allowed to do, and where is data validated?*

## 6. Stage 3 — Secure Defaults and Least Privilege

These two principles are closely related yet solve two distinct problems:

- **Secure defaults / fail-safe defaults:** without an explicit allow rule, the system denies. New accounts lack admin rights; new APIs are not public automatically; new resources carry restricted access settings.
- **Least privilege:** every user, process, or service holds only the permissions needed to complete its task, scoped to the needed resources and duration. A read-only service needs no table-drop rights; support staff do not need to bulk-export all customer data.

Enforce **per-operation authorization checks** on the server side for every sensitive action. Authentication identifies the caller; authorization decides what that caller can do on a *specific resource*. Never treat hidden UI buttons as an authorization control.

Minimal permission matrix for the example:

| Actor | Read Order | Update Payment Status | Bulk Data Export |
| --- | --- | --- | --- |
| Customer | Only own orders | No | No |
| Support staff | Only assigned cases, permitted fields | No | No by default |
| Payment processor | Only valid updates after verifying events | Conditional | No |
| Operations admin | Per assigned duty and approved access | Not by default | Controlled process only |

The pseudocode below illustrates **deny first, allow when conditions hold**:

```python
def read_order(actor, order_id):
    order = repository.get(order_id)
    if order is None:
        return not_found()

    # Both tenant scope and order permission are checked on the server.
    if actor.tenant_id != order.tenant_id:
        return not_found()  # Applies policy avoiding resource-existence leakage.
    if not policy.can_read_order(actor, order):
        return forbidden()

    return public_order_fields(order)
```

This code **illustrates the principle**, not a complete application template: queries, identifiers, serialization, and returning 403/404 must follow a consistent security policy. For write operations, authorization and state-transition checks must also guard against race conditions when data changes concurrently; consider transactional execution or appropriate data constraints.

**Practice:** build a role–action–resource matrix; test both valid requests and ID-swapping, tenant-swapping, direct endpoint calls, or missing authorization info. List DB/service account grants and strip every privilege not serving the task.

**Passing criterion:** the system denies requests lacking an allow policy; every elevated permission has a clear justification, scope, and accountable owner.

## 7. Stage 4 — Defense in Depth and Separation of Duties

**Defense in depth** places multiple independent, complementary mechanisms around critical assets. Never rely entirely on a single layer such as a firewall, gateway, or UI. Layers must address distinct failure modes; repeating the exact same misconfiguration in three places does not provide three layers of defense.

For the order-reading flow, example layers include:

1. **At ingress:** TLS, request size and rate limits, routing only to permitted endpoints.
2. **At the API:** caller authentication and resource-bound authorization checks right at the business operation.
3. **At data:** least-privilege service accounts, proper data partitioning, queries avoiding excessive sensitive fields.
4. **In operations:** controlled access logs, anomaly alerts, permission revocation, and incident response procedures.

**Separation of duties** reduces damage when one person or component is abused. For example, the webhook receiver only verifies events and forwards valid ones to the processor; it does not need full order-management privileges. Someone permitted to change production configs does not necessarily need plaintext access to secret keys.

A challenge scenario: *If the gateway is accidentally misconfigured and forwards all requests to the API, could a customer read someone else's order?* If the API still checks per-order permissions and the DB limits access, the blast radius of a single misconfiguration stays contained.

**Passing criterion:** name at least two truly independent control layers for every critical asset and explain the residual risk if one layer fails.

## 8. Stage 5 — Fail-Secure Error Handling and Abnormal States

**Fail secure (fail closed)** means when evidence to grant permission is missing or security conditions cannot be verified, the system never opens permissions or accepts risky operations. Distinguish rejecting risky actions from halting the whole service: the goal is maintaining a safe state while enabling controlled recovery.

| Scenario | Insecure Behavior | Safer Approach |
| --- | --- | --- |
| Authorization service unresponsive | Skip check and allow | Deny sensitive operation, return appropriate error, emit ops alert |
| Payment webhook signature unverified | Set `paid` to avoid losing orders | Do not alter state; log safely and reprocess if valid |
| System delivers duplicate event | Credit funds or ship goods multiple times | Idempotent handling via event ID and business constraints |
| Database error | Return SQL queries, tokens, or stack traces to client | Minimal error message; store needed diagnostics in controlled logs |
| Expired session or missing rights | Fall back to higher default privileges | Require re-authentication or deny |

Failure tests should answer: which **security invariants** does the system uphold during timeouts, restarts, disconnects, or unexpected inputs? For example, an unverified payment must never automatically become "paid" when a queue pauses temporarily. Logs aid investigation but must not store tokens, passwords, raw payment details, or unnecessary personal data.

**Passing criterion:** a table of at least five failure scenarios with expected state, observability, and recovery mechanism; zero cases bypassing authorization checks on dependency error.

## 9. Stage 6 — Minimizing the Attack Surface

**Attack surface** is the set of points where an actor can interact with the system in potentially risky ways: network ports, APIs, admin interfaces, file uploads, webhooks, accounts, dependencies, configurations, and data paths. Attack surface reduction means **removing or restricting unnecessary capabilities**, not merely hiding them.

Inventory from an attacker's viewpoint:

| Exposure Point | Review Question | Example Decision |
| --- | --- | --- |
| Public endpoints | Must it be public? Which HTTP methods are needed? | Disable experimental APIs; open only required routes |
| Admin interface | Who can reach this interface? | Move into controlled access zone and require distinct privileges |
| Service accounts | Can privileges pivot to other systems? | Use dedicated accounts, scoped permissions, and credential lifecycle management |
| Background ports and services | Are unused default components running? | Disable unused services, ports, and protocols |
| Returned data | Does the API return extra sensitive fields? | Return only business-needed fields, constrain queries |
| Content upload features | Are type, size, and storage location checked? | Restrict formats and process content in an appropriately isolated zone |

Do not equate "internal use only" with "needs no controls." An endpoint unlinked in the UI yet directly callable still belongs to the attack surface. Surface reduction must be verified against deployment configs, route lists, and tests from appropriate network/user perspectives.

**Passing criterion:** an inventory of entry points, owners, purpose, allowed callers, and keep/narrow/remove decisions; proof that removed points are no longer reachable.

## 10. Stage 7 — Evaluating Architectural Decisions Before Implementation

No single principle guarantees a secure system. Architectural evaluation must examine **links among assets, threats, decisions, controls, operational cost, and residual risk**. Good proposals are clear enough for another person to verify, rather than simply saying "use layered security."

Before approval, run a review with these questions:

1. Are any critical assets, data paths, or trust boundaries missing from the diagram?
2. What are the default permissions of users, APIs, services, and databases? Who can elevate rights, and via which process?
3. If one defensive layer fails, which layer still protects the asset?
4. If a dependency fails, does the remaining state preserve security invariants?
5. Can any endpoints, permissions, data fields, or integrations be removed?
6. How will the solution be verified across testing, configuration, operational observability, and incident response?
7. Which risks remain unmitigated, what is their severity, and who owns accepting or remediating them?

### Architecture Decision Record (ADR) Template

```text
Title: ADR-SEC-01 — Order Access Control
Status: Proposed / Accepted / Needs Revision
Context: GET /orders/{id} API serves multiple customers/tenants.
Assets & Boundaries: Order details; external client to API/DB.
Threat: Caller swaps order ID to view another person's order.
Decision: Authenticate + check tenant/ownership per request in the API;
          least-privilege DB account; return only required fields.
Trade-off: Adds authorization query overhead and policy maintenance.
Residual Risk: Bugs in policy or permission mapping; requires regression tests.
Evidence: Cross-tenant tests, missing-permission tests, DB grant audit.
Owner: API owner and architecture approver.
Deployment Gate: Permission tests and reviews pass requirements.
```

**Passing criterion:** every significant risk has a documented mitigation or risk-acceptance decision; every decision has at least one verification method, and acceptance gates are published before implementation.

## 11. Stage 8 — Capstone Practice Exercise

**Prompt:** The team adds features for "support staff looking up orders by ID" and "receiving payment confirmation webhooks." The initial design lets support staff read all orders, lets the webhook directly update the `paid` column, and returns database error details to the client. Fix this design before deploying to production.

Work through sequentially:

1. **Define invariants:** customers see only their own orders; support staff see only assigned cases and needed fields; orders are marked paid only upon verified events; errors never violate these rules.
2. **Draw diagrams:** customers, support staff, API, payment system, DB, and queue; mark boundaries plus authorization check, webhook verification, and state-update points.
3. **Set defaults:** support routes deny by default if permissions are missing; webhook-processing account has appropriate scoped rights; admin endpoints are not casually public.
4. **Design layers:** API access checks, restricted DB privileges, event verification and state-transition rules in the processor, audit logging.
5. **Design error handling:** bad signature → do not set `paid`; duplicate webhook → no duplicate side effects; authorization outage → deny sensitive actions; DB error → leak no internal details.
6. **Eliminate redundant entry points:** remove debug routes, trim returned fields, and close unused privileges.
7. **Write an ADR:** document choices, residual risks, and pre-deployment evidence.

To self-verify, write at least six scenarios: (a) customer A accesses B's order; (b) support staff accesses an unassigned order; (c) unprivileged request; (d) webhook with invalid signature; (e) replayed payment event; (f) authorization/DB unavailable. For each scenario note **input → triggered control → expected outcome → verification trace**. Add one valid-allow scenario to confirm policy does not block legitimate functionality.

A strong submission contains **diagrams, an asset table, a permission table, an error table, an attack surface inventory, an ADR, and test scenarios**. This is evidence that the learner can apply principles to design, not proof that a system is completely invulnerable.

## 12. Suggested Pace and Self-Assessment

This can be split into four sessions depending on learner background:

| Session | Study and Practice | Verifiable Output |
| --- | --- | --- |
| 1 | Stages 1–2: assets, data, threats, and boundaries | Annotated diagram + two security invariants |
| 2 | Stages 3–4: permissions, defaults, defense in depth | Permission matrix + defense layers for two flows |
| 3 | Stages 5–6: errors, safe states, attack surface | Error handling table + reviewed entry-point inventory |
| 4 | Stages 7–8: architecture review and capstone | ADR + positive/negative test scenarios |

Assess yourself across three levels: **awareness** (can explain principles), **application** (spots flaws in scenarios and proposes fixes), and **verification** (proves via models, tests, or configs that changes meet goals). Anyone completing the roadmap should reach the *verification* level on at least one sensitive business flow.

Mistakes to avoid when self-assessing:

- **"Logged in" does not equal "permitted to access every resource."** Object- and action-level permission checks remain necessary.
- **"Having a firewall" does not equal "defense in depth."** Consider what happens if the firewall/gateway is misconfigured.
- **"Let errors pass so the system keeps running" can break security invariants.** Sensitive functions must stop in a safe state.
- **"API not shown in the UI" does not mean the API cannot be called.** Entry points must be genuinely removed, restricted, or protected.
- **"Apply as many controls as possible" is not the sole criterion.** Controls must fit the risk, be operable, and have verification evidence.

### Review Questions

1. Why does successful authentication not prevent a user from swapping an ID to view another person's resource?
2. If the authorization mechanism times out, which option preserves a safe state and how must the team design recovery?
3. Which two measures still protect order data when gateway configuration fails? Are they truly independent?
4. How do you prove a debug endpoint has been removed from the attack surface after deployment?
5. What information must an ADR contain so architects, developers, and operations can verify it together before release?

**End of roadmap:** learners can take a new diagram or feature, pinpoint trust boundaries and risks, select suitable design principles, write decisions with explicit trade-offs, and propose acceptance evidence. This mindset continues to apply whenever new users, data flows, integrations, or permissions appear.
