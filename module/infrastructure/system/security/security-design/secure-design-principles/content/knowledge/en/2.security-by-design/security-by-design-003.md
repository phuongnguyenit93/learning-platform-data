# Setting Security Objectives for Each Component

## 1. Why Are Component-Level Security Objectives Needed?

In **Security by design**, security is a requirement incorporated into architectural decisions from the very beginning. However, saying "the system must be secure" is too general to guide how to design or test. A system consists of many components with different assets, permissions, entry points, and failure modes: user interfaces, API Gateway, identity services, business services, databases, queues, workers, and monitoring systems. Each component needs to know clearly **which safety conditions it is responsible for maintaining**.

A **security objective** is a statement of the protective outcome that must be achieved against an identified risk. A good objective specifies:

- **What to protect:** data, operations, secrets, availability, or traceability.
- **Against which scenario:** unauthorized access, data tampering, spoofing, abuse, service outage, leakage via logs, etc.
- **At which boundary:** before and after data or control flow passes through the component.
- **To what level and verified by what:** acceptance criteria, tests, operational observations.
- **Who is accountable:** the team owning the component, even when a safeguard is provided by a shared platform.

For example, "the API must be secure" does not define any behavior to test. A verifiable objective is: *Every request to read an order must be authorized on that specific order; a user belonging to tenant A cannot receive order data belonging to tenant B, even if they know the order identifier.* This objective leads directly to access control design and negative tests.

Three levels must be distinguished:

| Level | Question | Example |
| --- | --- | --- |
| **System security requirement** | What must the entire system guarantee? | No customer can read another customer's orders. |
| **Component security objective** | Which component must uphold which condition to satisfy the requirement? | Order API verifies tenant and permission on each individual order before returning data. |
| **Security control** | Which technical mechanism implements the objective? | Session authentication, queries constrained by `tenant_id`, policy checks, integration tests. |

One control can support multiple objectives; one critical objective often requires multiple independent controls. Having TLS does not mean having object-level authorization; having disk encryption does not prevent an authorized API from reading the wrong data.

## 2. Start with Assets and Trust Boundaries

Before assigning objectives, trace the path of data and identify **trust boundaries**: places where data or commands cross from a domain with one set of trust assumptions into another. A boundary may sit between the Internet and an API, between two microservices, between an application and a database, or between an internal worker and a third-party service. Internal traffic still needs verification; "being on the same network" is not enough for trust.

Simplified architectural example for a multi-tenant ordering service:

```mermaid
flowchart LR
    U["User / browser"]
    subgraph Edge["Internet boundary"]
        G["API Gateway"]
    end
    subgraph Internal["Internal service boundary"]
        I["Identity Service"]
        O["Order API"]
        D[("Orders DB")]
        Q[("Event Queue")]
        W["Payment Worker"]
        L[("Audit Logs")]
    end
    P["Payment partner"]

    U --> G
    G --> I
    G --> O
    O --> D
    O --> Q
    Q --> W
    W --> P
    I --> L
    O --> L
    W --> L
```

The diagram shows information exchange paths; it does **not** mean an arrow automatically grants trust. For example, the Gateway authenticating an identity still does not replace Order API deciding whether that person has permission to read a *specific order*; messages coming from a queue can still be delivered repeatedly or carry invalid data.

For each component, document at a minimum:

1. **Role and assets:** what data the component handles (public, internal, personal, sensitive), and which operations have financial or operational impact.
2. **Inputs and outputs:** APIs, webhooks, events, files, admin access, backups, and logs; which sources can be controlled by external actors.
3. **Identities and permissions:** users, service accounts, keys/secrets, access permissions to downstream resources.
4. **Trust assumptions and dependencies:** which identity provider, DNS, KMS, queue, partner, or policy system the component relies on.
5. **Consequential failure modes:** authentication service unavailability, misconfiguration, delayed data, duplicate messages, leaked keys, unauthorized queries to data stores.

**The more critical the asset and the greater the privilege, the stricter the protection requirements, defense depth, and verification evidence must be.** You do not need to apply an identical set of objectives to every component.

## 3. Turning Risks into Security Objectives

A practical approach goes from **asset → threat scenario → consequence → invariant that must hold → verification method**.

### 3.1. Finding Meaningful Scenarios for a Component

During architecture review, STRIDE can be used so common threat categories are not missed:

| Threat Category | Prompting Question |
| --- | --- |
| **Spoofing** | Could the component mistakenly accept a forged user, service, or webhook identity? |
| **Tampering** | Who could modify orders, amounts, payment instructions, or events in transit? |
| **Repudiation** | Is there sufficient evidence to determine who performed a critical operation, when, and with what outcome? |
| **Information disclosure** | Could data leak via APIs, logs, caches, error messages, backups, or DB permissions? |
| **Denial of service** | Could abnormal traffic, failing dependencies, or queue backlogs halt critical functions? |
| **Elevation of privilege** | Could a low-privilege account/worker invoke admin actions or access another tenant's resources? |

STRIDE is only a prompting tool and does not replace domain understanding. For payments, you also need to consider **repeated calls causing double charging**, out-of-order events, unauthorized refund actions, or state desynchronization when external systems fail.

### 3.2. Expressing Objectives as Verifiable Invariants

A useful template:

> **[In context/path X]**, component **[name]** must **[protect asset/operation Y]** against **[risk Z]**, even under **[reasonable failure conditions]**. Success is confirmed by **[measurable criteria or tests]**.

Examples:

- **Data confidentiality:** "Order API must not return order details if the authenticated identity lacks permission for the corresponding object and tenant; cross-tenant access tests must always be denied."
- **Business integrity:** "Payment Worker must not create an additional charge transaction for the same business request when an event is redelivered; event replay tests must prove idempotency."
- **Secure by default:** "When access permissions cannot be verified due to a policy service failure, functions with sensitive side effects must deny processing and disclose no data."
- **Traceability:** "Every change to admin privileges must produce an audit record containing actor identity, target object, timestamp, action, and outcome; logs must not contain tokens or secrets."
- **Availability:** "If Order API must serve orders continuously, it must have an availability SLO and a tested recovery plan." Thresholds such as 99.9%/month, 4-hour RTO, or 15-minute RPO **are examples only**; they must be chosen based on business impact and feasibility.

Phrases like "completely secure," "fully encrypted," or "immune to all attacks" do not form useful acceptance criteria. A security objective should state observable behavior, without turning every implementation detail into an objective. For example, "no unauthorized access to orders" is an objective; "use library X version Y" is an implementation decision that must be evaluated and updated separately.

## 4. Mapping Objectives by Component

The table below is a **design example**, not a checklist to apply mechanically. Each row starts from the component's real responsibilities and can be split into multiple separate objectives during implementation.

| Component and Key Assets | Representative Security Objective | Suggested Evidence / Acceptance Criteria |
| --- | --- | --- |
| **Web/mobile client**: login session, displayed data | Sensitive data is not exposed via UI, browser storage, or user-supplied content; the client never makes final authorization decisions. | XSS tests and permission-based rendering tests; confirm server-side secrets are excluded from client bundles/logs. |
| **API Gateway**: Internet entry point | Only forward requests with valid identity to authenticated routes; rate-limit abuse on critical entry points; create no control-bypass routes. | Test missing/invalid tokens, unregistered routes, rate limits, and routing configs; confirm downstream policies still operate. |
| **Identity Service**: credentials, tokens | Reject spoofed identities or expired/wrong-audience tokens; issue privileges only after verification steps matching the risk level. | Test signatures, issuer, audience, expiration, role changes; review login and privileged operations. |
| **Order API**: orders and business operations | Every object access and state transition must be authenticated and authorized on the *specific resource*, including tenant boundaries. | Test cross-tenant read/update/delete, object ID tampering, privilege escalation, unauthorized state transitions. |
| **Orders DB**: primary data and backups | Only approved service identities hold least privileges; data and backups are protected at rest/in transit; recoverable after incidents. | Review DB permissions, encryption and key management, backup permissions; run restore tests and monitor anomalous access. |
| **Event Queue**: events and intermediate data | Only authorized publishers/consumers can access designated topics/queues; data is not misprocessed due to duplicate, malformed, or backlogged events. | Test ACLs, topic isolation, schema validation, replay, retries, dead-letter queues, and error handling. |
| **Payment Worker**: financially impactful commands | Only execute authorized business operations; prevent double charging; hold least privileges on payment systems and data stores. | Test idempotency, operation approval, spoofed/duplicate events, partner failures, and service account permissions. |
| **Audit/Monitoring**: trails and alerts | Sensitive actions are traceable without leaking tokens, passwords, or payment details; records resist unauthorized deletion/tampering. | Inspect log fields, read/write/delete permissions, retention periods, alert tests, and end-to-end transaction tracing. |
| **CI/CD and infra config**: artifacts, secrets, deploy rights | Only authorized pipelines and personnel can modify production workloads; secrets are never embedded in code or artifacts. | Review deploy permissions, IaC policy tests, secret/dependency scanning, artifact provenance verification, and rollback procedures. |

Some objectives **cut across multiple components**: protecting personal data, secret keys, monitoring, recovery, and configuration management. For each such objective, specify **who checks what at each point**. "Identity Service already authenticated" does not exempt Order API from authorizing; "the database is encrypted" does not exempt the application from minimizing returned data; "Gateway rate-limiting" does not exempt workers from preventing duplicate processing.

### 4.1. Detailed Example: Authorization on Order API

Suppose `GET /orders/{order_id}` accepts a guessable or leakable identifier. The risk is that user A queries an ID belonging to tenant B. Set the objective:

**OBJ-ORDER-01 — Prevent cross-tenant order access**

- **Component/owner:** Order API / Order team.
- **Asset/boundary:** order data; requests enter the business service from the Gateway and query the DB.
- **Invariant:** only an authenticated actor with permission for the object belonging to the appropriate tenant receives data; client-supplied `tenant_id` must never be used as the basis for granting access.
- **Safe failure response:** missing identity or insufficient permission must be denied; authorization check errors must never cause the API to return data by default.
- **Evidence:** integration test suite covering valid access, unauthenticated requests, same-tenant user lacking permission, cross-tenant access, recently revoked permissions, and policy system failures.

An illustrative processing flow in **pseudocode**:

```python
def read_order(request, order_id):
    actor = authenticate_and_verify(request)
    if actor is None:
        raise Unauthorized()

    # tenant_id must be taken from the verified identity context.
    order = orders.find_one(
        order_id=order_id,
        tenant_id=actor.active_tenant_id
    )
    if order is None:
        raise NotFound()

    decision = authorization_policy.can_read_order(actor, order)
    if decision is not True:  # covers DENY and error/indeterminate
        raise Forbidden()

    return serialize_only_allowed_fields(actor, order)
```

This illustrates the sequence **authenticate → scope data → object-level authorize → filter output fields**, not complete production-ready code. Beyond this API, all other access paths such as exports, batch jobs, GraphQL resolvers, or admin endpoints must also be reviewed; if one path bypasses checks, the objective still fails.

### 4.2. Detailed Example: Payment Worker and Asynchronous Failures

The worker reads `PaymentRequested` messages from a queue. In an *at-least-once* delivery model, the same message may appear multiple times when a consumer fails or times out. Simply "retrying on failure" can create two charge commands.

**OBJ-PAY-02 — Do not create duplicate financial side effects from repeated processing**

- Each payment intent has a stable **business operation ID**; the worker must not use a new message ID to treat it as a new transaction.
- The system persists idempotency state consistently and uses an appropriate idempotency key when supported by the provider; handle concurrency across multiple workers.
- When uncertain whether the partner processed the request, the worker must reconcile state before resending a command that risks creating a new side effect.
- Tests must cover duplicate deliveries, two workers processing concurrently, timeouts after the partner received the request, retries after restart, and unauthorized events.

This design ties **business integrity** to **defense in depth**: publisher/consumer permission checks, event source verification, schema validation, idempotency, and reconciliation all protect one objective against different failure modes. Never promise "exactly once" merely because the broker guarantees single delivery; external effects such as charging money must still be protected independently.

## 5. Practical Process for Setting and Prioritizing Objectives

### Step 1: Map Components and Responsibilities

List independently deployable or configurable components, data flows, critical assets, identities used, and owners. Include often-overlooked places: schedulers, admin dashboards, data migration jobs, object storage, webhooks, logs, backups, and deployment pipelines.

### Step 2: Identify Risks by Trust Boundary

For each entry point and privilege a component holds, ask: "If input is forged, a dependency fails, a message is replayed, or permissions are over-scoped, what consequences occur?" Prioritize by **impact × likelihood**, considering exposure, data sensitivity, and detection/recovery capability. Record key assumptions; do not assign the same priority to every risk.

### Step 3: Write Objectives as Behavioral Requirements

Each objective must have an **ID, asset, threat scenario, security invariant, and acceptance criteria**. Use phrasing like "must not," "only when," and "on failure must" for security conditions; add quantitative thresholds where appropriate. Split overly broad objectives into independently verifiable ones.

### Step 4: Map from Objectives to Controls

Select controls based on secure design principles:

| Principle | Impact on Setting and Implementing Objectives |
| --- | --- |
| **Least privilege** | Clearly define the valid resource set and operations for each identity, including machines and pipelines; avoid `*` permissions or shared accounts. |
| **Secure by default** | Un-granted permissions must default to deny; sensitive features, admin ports, and debug paths must be closed by default. |
| **Fail securely** | Authentication/authorization errors must not turn into permissions; still define reasonable error messages and recovery paths. |
| **Complete mediation** | Every access path to a resource must be controlled, including caches, exports, async consumers, and internal APIs. |
| **Defense in depth** | Maintain multiple complementary layers: Gateway mitigates abuse, API checks business permissions, DB restricts identities and data. |
| **Reduce attack surface** | Expose only truly needed endpoints, ports, operations, and permissions; remove legacy features and test configurations. |

Controls should match the threat level. For instance, requiring MFA for high-impact administrators may be more sensible than applying an overly heavy mechanism to all normal read paths. If two controls depend on the same misconfiguration, they may not provide independent defense.

### Step 5: Attach Verification, Owners, and Release Gates

From each objective, derive **positive** (authorized users can do their work) and **negative** (unauthorized users, malformed inputs, and failing dependencies cannot leak or alter data illicitly) acceptance criteria. Combine automated tests, threat model reviews, config/IaC checks, and real recovery tests.

Example triage for decision-making:

- **Release blocker:** objectives preventing cross-tenant data leakage, unauthorized privilege grants, or duplicate charging are unmet.
- **Time-bound remediation:** missing alerting for a moderate-impact event where compensating controls exist and the risk owner accepts it.
- **Tracked improvement:** increasing test coverage, tuning log retention periods, or running periodic recovery drills.

This triage is illustrative; an organization must apply its own risk acceptance standards and approval authorities. An unmet objective must be explicitly recorded as a **residual risk**, rather than assuming it is "secure" just because a control was deployed.

### Step 6: Revisit Objectives When Architecture Changes

Adding endpoints, changing service account permissions, merging/splitting microservices, switching vendors, adding tenants, altering retry logic, or opening admin ports can all introduce new trust boundaries. Update objectives and tests alongside design changes; re-evaluate after incidents or when operational telemetry shows old assumptions no longer hold.

## 6. Security Objective Template for Design Documents

Use a concise template sufficient for design, testing, and operations to share as a reference:

```text
ID / Priority:
Component / Owner:
Assets & data to protect:
Entry points / Trust boundaries:
Threat scenario and consequences:
Security objective (condition that must hold):
Assumptions and dependencies:
Proposed controls & additional defense layers:
Acceptance criteria / Negative tests:
Evidence (tests, configs, logs, drills):
Decision / Residual risk / Review date:
```

Abbreviated example filled in for an identity service:

| Field | Content |
| --- | --- |
| ID / Priority | `OBJ-ID-01` / High |
| Component | Identity Service / Identity team |
| Assets / Threat | User sessions and identities; forged, expired, or mis-targeted tokens |
| Objective | Reject tokens with invalid signatures, expired lifetimes, or mismatched expected `issuer`/`audience`; unauthorized accounts cannot change roles via client requests |
| Control | Token verifier pinned to expected algorithm/issuer/audience, session validation, and server-side authorization policies |
| Acceptance criteria | Test suite with valid tokens, tampered signatures, expired tokens, wrong issuer/audience, and unauthorized role updates all produce expected results |
| Evidence / Owner | Integration test report and per-release config review; Identity team signs off |

A tracking table may include a `Status` column (Draft / Accepted / Verified / Risk accepted), but **Verified** should only be used when evidence satisfies the criteria. If a control is shared, specify the control provider and who verifies its effectiveness.

## 7. Common Mistakes When Setting Security Objectives

**Mistaking technology for an objective.** "Use HTTPS, JWT, and WAF" describes tools, not which asset is protected against which risk. State the objective first (e.g., prevent identity spoofing, block unauthorized reads), then select technologies and tests that satisfy it.

**Checking only at the perimeter.** If the Gateway authenticates but Order API blindly trusts `user_id` or `tenant_id` from the request, object access can still be violated. Each component must verify the conditions under its responsibility at the point of use.

**Not defining failure handling.** If the authorization provider times out and the API treats it as allow, the security objective fails. For sensitive operations, define a fail-secure path and design retries/observability so failures are not masked.

**Forgetting supporting systems.** Backups, logs, CI/CD, queues, and workers can carry data or privileges equivalent to primary services. They need their own objectives proportional to exposure and consequences.

**Having no negative tests.** A test asserting "user A successfully views A's order" does not prove A cannot view B's order. Always test unauthorized access, invalid data, forged inputs, and dependency failures.

**Not assigning owners or updating.** An objective table without owners and evidence quickly becomes stale. Objectives must track changes in permissions, data flows, and deployment methods.

## 8. Practice Exercise

An online learning platform has three components: `Course API` returns course content, `Enrollment Service` manages enrollment permissions, and `Video CDN` distributes content. Someone who has not purchased a course can learn a video URL from someone who has.

**Requirements:** For *each* component, identify one asset, one threat scenario, one security objective, and at least two tests (one valid, one unauthorized). Clarify trust boundaries from the browser to the CDN and how to handle the case where Enrollment Service is temporarily unresponsive.

**Suggested solution:**

| Component | Objective to Achieve | Core Tests |
| --- | --- | --- |
| Course API | Only return restricted metadata/content when the user holds permission for the course; never trust client-submitted course codes or "purchased" flags. | Enrolled users can read; un-enrolled users are denied on protected endpoints. |
| Enrollment Service | Only valid, server-verified enrollment states grant access; lookup errors never turn into granted permissions. | Valid enrollment states are recognized; spoofed requests or verification errors do not grant access. |
| Video CDN / URL-issuing service | Knowing the raw URL is insufficient to access protected videos; issuance permissions and access lifetimes must be appropriately restricted. | Valid signed URLs/tokens play; expired, invalidly keyed, or unauthorized URLs are denied. |

One solution may use short-lived signed tokens/URLs and enforce authorization at issuance time; lifetimes, revocation capability, and sharing mitigation must be chosen based on actual risk. The CDN should not be assumed to understand application enrollment permissions on its own. This exercise shows how a system-level requirement ("only authorized users can watch videos") must be decomposed into concrete responsibilities across multiple components and tested across the **entire data path**.

## 9. Checklist Before Locking the Design

- [ ] Each component and critical supporting flow has a clear owner, assets, and entry points.
- [ ] Trust boundaries, identities, and privileges are marked on the data flow diagram.
- [ ] Key objectives have IDs, threat scenarios, security invariants, and risk-based priorities.
- [ ] Each objective maps to concrete controls, enforcement points, and defense-in-depth layers.
- [ ] Deny-by-default rules, error handling, permission revocation, and sensitive data/secrets have been considered.
- [ ] Acceptance criteria exist along with positive, negative, dependency-failure, and replay/anomaly tests as appropriate.
- [ ] Evidence, sign-off owners, completion status, and a method to record residual risks are defined.
- [ ] Architecture changes or new releases have checkpoints to review objectives.

**Expected outcome of this step** is a clear traceability map: *system security requirement → accountable component → security objective → control → test/evidence*. With it, the development team can debate architectural decisions in terms of concrete protective conditions, uncover responsibility gaps between services, and know precisely what "done" means before implementation.
