# Creating a Data Flow Diagram (DFD)

## Practice Objectives

After this hands-on practice, learners can:

- Define system scope, external entities, processes, data stores, and data flows.
- Draw Data Flow Diagrams (DFDs) at context and detail levels suited to a business workflow.
- Mark trust boundaries, entry points, exit points, sensitive data flows, and third-party dependencies.
- Describe each flow by source, destination, data type, protocol, authentication mechanism, purpose, and protection requirements.
- Use DFDs to identify attack paths, formulate control questions, and verify diagrams against source code, configurations, and system owners.
- Maintain versioned diagrams with designated owners and review schedules.

## 1. Practice Scenario

An enterprise operates an e-commerce platform. Customers visit the website to sign in, browse products, and place orders. The order service calls an external payment provider; order details are stored in a database; confirmation emails are sent via an email service. The security team needs to create a DFD to determine where sensitive data travels, where the system is reachable from the Internet, where trust boundaries lie, and which controls need verification.

The team's existing diagram contains only three boxes: "frontend," "backend," and "database." It omits user identities, card data, payment tokens, third-party services, administrative flows, and log storage locations. Consequently, reviewers cannot trace data paths or assess risks at each boundary.

This practice builds DFDs from overall scope down to the checkout flow, then uses the diagrams to generate a list of security questions and a verification plan.

## 2. What Is a Data Flow Diagram?

A Data Flow Diagram depicts where data originates, which processes handle it, where it is stored, and where it goes. DFDs focus on data flows and data-processing components within a defined scope. They help development, operations, and security teams align on how a system exchanges, transforms, stores, and protects information.

A basic DFD comprises four element types:

| Element | Meaning | Examples |
|---|---|---|
| External Entity | People, organizations, or systems outside the modeled scope that send or receive data | Customer, payment provider, email service, partner system |
| Process | Activities that receive, process, or transform data and produce outputs | Authenticate user, create order, calculate fee, process payment |
| Data Store | Places where data is stored and can be read or updated | Order database, customer profile store, audit logs |
| Data Flow | Data transmitted between entities, processes, or data stores | Login credentials, payment request, order status |

DFDs should name processes using verbs and objects, such as "Authenticate user" or "Create order." Flow names should specify the data clearly, such as "Login credentials" or "Payment result." Avoid vague labels like "data," "process," "API," or "request" without describing the specific data type.

DFDs do not replace deployment diagrams, network diagrams, sequence diagrams, or control flow charts. Deployment diagrams show where components run; sequence diagrams show time-ordered interactions; DFDs depict how data is exchanged and transformed. These diagrams can be cross-linked while preserving each diagram's distinct purpose.

## 3. Notation and Modeling Rules

Popular DFD notations such as Yourdon/DeMarco and Gane-Sarson use different shapes, yet all represent external entities, processes, data stores, and flows. Teams must pick one convention and apply it consistently across the diagram set.

In this practice, use the following convention:

- External Entity: rectangle, noun label.
- Process: circle or rounded rectangle, numbered ID and action name.
- Data Store: open-ended shape or parallel lines, `D` ID and name.
- Data Flow: arrow labeled with the transmitted data.
- Trust Boundary: zone or enclosing border showing where trust level, administrative authority, or protection policy changes.

Mermaid does not natively provide standard DFD shapes for every notation. Rectangles, rounded boxes, cylinders, and labeled arrows can approximate them; a legend must explain the chosen convention.

### 3.1. Flow Rules

1. Each arrow represents a single direction of data transmission. Separate requests and responses into two distinct flows.
2. Label arrows with data names, not merely protocols or technologies.
3. Read and write flows to data stores must clearly indicate whether data is read, created, updated, or deleted.
4. Every process needs logical inputs and outputs; avoid "black box" processes with unclear inputs or outputs.
5. Flows must connect to real components in scope; leave no dangling arrows lacking source or destination.
6. Do not merge data with differing classifications or protection requirements into one flow if merging obscures risk.
7. Do not use arrows solely to denote chronological order or function calls if no data is transmitted.

### 3.2. Trust Boundary Rules

Trust boundaries mark where data crosses into a domain with a different security policy, administrative authority, or trust level. Examples:

- Internet and public service zone.
- Frontend zone and internal backend.
- Namespaces or workloads owned by different teams.
- Enterprise systems and third-party vendors.
- Application network and data network.
- Application processes and identity or secret management services.
- Production environments and development/testing systems.

Not every network connection introduces a new trust boundary. Boundaries must reflect actual changes in identity, privilege, controls, or governance responsibility. For each boundary, document authentication, encryption, filtering, input validation, logging, and control ownership.

## 4. DFD Levels

DFDs should begin at a high level and progressively decompose according to the questions to answer. Naming of "Level 0" and "Level 1" varies across conventions; this practice uses:

- **Context Diagram:** the entire system as a single process, showing external entities and data exchanged across the system boundary.
- **Level 1 DFD:** decomposes the system into primary processes and key data stores.
- **Level 2 DFD:** decomposes a critical process into granular steps to clarify sensitive flows or controls.

Avoid packing excessive detail into one diagram. Use context diagrams to align on scope; use Level 1 DFDs to understand data architecture; and drill into Level 2 only for high-risk functions or areas requiring deep testing.

When decomposing, preserve all incoming and outgoing flows at the parent process boundary. For instance, if the "Place Order" process receives an order request and returns an order result in the parent diagram, the child diagram must account for how those flows are handled. This is the principle of *balancing* across levels.

## 5. Step-by-Step DFD Creation Process

### Step 1 — Define Purpose and Scope

State why the DFD is needed: attack surface assessment, privacy review, control design, incident investigation, or test preparation. Select a specific system or business flow. Define start point, end point, environment, users, integrations, and in-scope data.

Example scope for this exercise: the order placement flow on the production website from customer request submission through order persistence and result notification. Internal processing inside the payment provider is out of scope, though data sent to and received from it must be depicted.

Explicitly document exclusions, such as warehouse logistics or accounting reconciliation. Never silently assume out-of-scope components carry zero risk; document external dependencies and owners.

### Step 2 — Identify External Entities

List users, organizations, and systems sending data to or receiving data from the scope. For each entity, record identity, purpose, connection method, and trust level.

In the e-commerce scenario:

- Customers submit login credentials and order requests.
- Payment provider receives payment requests and returns transaction statuses.
- Email service receives recipient addresses and notification content.
- Support staff may look up orders via an internal interface.
- Identity system may authenticate users or issue tokens.

A third-party SaaS or API remains an external entity if it lies outside the modeled administrative scope, even under a signed service contract.

### Step 3 — Identify Processes

Break the system into data-processing activities with clear responsibilities. Not every microservice requires its own process; split only when differences in data, privileges, boundaries, or purpose make separation valuable.

Examples:

- P1 — Authenticate user.
- P2 — Receive and validate order.
- P3 — Calculate total and create payment request.
- P4 — Process payment result.
- P5 — Store order and status.
- P6 — Send confirmation notification.
- P7 — Look up orders for support staff.

For each process, record owner, execution environment, runtime identity, inputs, outputs, transformed data, and dependencies. A process may run across multiple Pods or servers; DFDs express data-processing responsibilities, whereas deployment diagrams depict execution locations.

### Step 4 — Identify Data Stores

Record persistent or temporary storage locations of security significance. These may include relational databases, object storage, caches, message queues, logs, search indexes, backups, and secret managers.

For each store, record:

- Data types and sensitivity classification.
- Owner, location, data region, and environment.
- Encryption at rest, read/write permissions, and accessing identities.
- Retention period, backups, replication, and deletion procedures.
- Which processes can read or write.

Never put real secrets or personal data into diagrams. Use data-type labels such as "customer profile info," "payment token," or "audit log."

### Step 5 — Draw Data Flows

Trace a business journey end-to-end. For each arrow, record data name, direction, protocol or channel, authentication method, classification, and purpose. If a flow bundles data governed by different policies, split it into separate flows.

Example flows in the checkout workflow:

| ID | Source | Destination | Data | Channel / Controls to Verify |
|---|---|---|---|---|
| F1 | Customer | P1 Authenticate | Email/username, password, or auth credentials | HTTPS; brute-force protection; do not log passwords |
| F2 | P1 | D1 User Profiles | User ID, password hash, or identity reference | Internal connection; least privilege; encrypted storage |
| F3 | Customer | P2 Receive Order | SKU, quantity, shipping address, order request | HTTPS; session auth; input validation and ownership checks |
| F4 | P2 | P3 Payment | Order ID, amount, currency, payment reference | Authenticated internal API; integrity check and price-tampering protection |
| F5 | P3 | Payment Provider | Payment token, amount, transaction reference | TLS; service authentication; data minimization |
| F6 | Payment Provider | P4 Process Result | Payment ID, status, signature or verification proof | Webhook/signature verification; replay protection; state check |
| F7 | P4 | P5 Store Order | Payment status, transaction ID, Order ID | Authenticated connection; state transition control |
| F8 | P5 | D2 Order Database | Order details, status, total amount, transaction reference | Restricted write permissions; encryption; audit logging |
| F9 | P5 | P6 Notifications | Order ID, email address, status, confirmation content | Internal queue; field scoping; deduplication |
| F10 | P6 | Email Service | Recipient, email template, minimal order data | API key/service identity; TLS; vendor logging controls |

Request and response flows must be described separately when data or controls differ. For example, a payment webhook flows from the provider into the system, distinct from outbound API requests to the provider.

### Step 6 — Mark Trust Boundaries

Draw borders or distinct zones for administrative domains. In this scenario, boundaries may include:

1. Internet and public service zone.
2. Enterprise-managed application zone.
3. Data zone holding profiles and orders.
4. Identity and secret management systems.
5. Payment provider and email service.
6. Administrative zone for employees.

Every boundary crossing must answer: how is the sender authenticated; how does the receiver validate data; is data encrypted; are privileges bounded; are replay or tampering prevented; and are events logged?

Do not mark a flow as "secure" merely because it uses HTTPS. TLS protects the transport channel, not business authorization, data validity, ultimate recipients, or whether the application logs sensitive payloads.

### Step 7 — Classify Data and Identify Controls

Assign classifications to data traversing each flow and residing in each store. Categories may include public, internal, confidential, personal data, financial data, or credentials. Use the organization's taxonomy if established.

For each data class, document required controls:

- User authentication and service identity.
- Authorization by function, object, field, and tenant.
- Encryption in transit and at rest.
- Format, range, integrity, and business-state validation.
- Data minimization, log masking, and retention limits.
- Replay prevention, idempotency, and webhook verification where appropriate.
- Traceable audit logging without exposing secrets or unnecessary data.
- Rate, size, volume, and processing cost limits.

### Step 8 — Check Balancing and Completeness

Reconcile inputs and outputs of every process. If a process receives order information, verify whether that data is stored, forwarded, discarded, or transformed. If a data store holds written records, locate both the writing process and reading process. If an external entity sends callbacks, model the callback flow and source verification.

Check additionally:

- Are there sensitive data flows lacking a clear destination or purpose?
- Does any process hold broader read permissions than required?
- Were temporary stores, caches, logs, backups, or queues omitted?
- Are administrative, support, export, import, webhook, or batch job paths included?
- Does data cross into external providers or other geographic regions?
- Are error, retry, dead-letter queue, or timeout flows captured?
- Are there direct access paths bypassing the API gateway or expected authentication layer?

### Step 9 — Verify the Diagram Against Reality

A DFD is a model requiring verification. Reconcile against architecture docs, API contracts, source code, gateway configs, network policies, IAM, database schemas, queue configs, and logs. Interview process and data-store owners to confirm actual runtime behavior.

Every component or flow should carry an evidence source and verification timestamp. If unverifiable, mark as "unconfirmed," assign an owner, and list missing data. Never assume a flow does not exist merely because old documentation omits it.

### Step 10 — Version Control and Change Management

Record system name, scope, environment, author, reviewer, update date, version, data sources, and assumptions. Update the DFD when adding APIs, changing vendors, adding data stores, modifying identities, splitting services, changing storage regions, or exposing new workloads to the Internet.

Link diagrams to change tickets, threat models, security tests, and asset inventories. Stable IDs for processes, stores, and flows aid comparison across versions.

## 6. Context Diagram for the E-Commerce System

The diagram below treats the entire platform as a single process. It depicts external entities and data types crossing the system boundary.

```mermaid
flowchart LR
    C[Customer]
    E[Support Staff]
    P[Payment Provider]
    M[Email Service]
    SYS([E-Commerce Platform])

    C -->|Login credentials, order request| SYS
    SYS -->|Login result, order status| C
    E -->|Lookup request, support actions| SYS
    SYS -->|Permitted order info| E
    SYS -->|Payment request, payment token| P
    P -->|Payment status, webhook| SYS
    SYS -->|Recipient email and minimal content| M
    M -->|Email delivery status| SYS
```

At the context level, avoid drawing individual database tables or microservices. However, include all key entities and exchanged data types to establish the system boundary.

## 7. Level 1 DFD and Trust Boundaries

The Level 1 diagram decomposes the platform into processes and data stores. Boundaries are shown using labeled regions; in specialized DFD tools, draw explicit trust boundary borders and document policies at each crossing.

```mermaid
flowchart LR
    C[Customer]
    PAY[Payment Provider]
    MAIL[Email Service]

    subgraph APP[Trust boundary: enterprise application zone]
        P1([P1 Authenticate User])
        P2([P2 Receive Order])
        P3([P3 Create Payment Request])
        P4([P4 Process Payment Result])
        P5([P5 Store Order])
        P6([P6 Send Notification])
        D1[(D1 User Profiles)]
        D2[(D2 Order Database)]
        Q1[(D3 Notification Queue)]
    end

    C -->|Login credentials| P1
    P1 -->|Checked credentials| D1
    D1 -->|Verification details| P1
    P1 -->|Session or auth result| C
    C -->|Order request and details| P2
    P2 -->|Order ID, total amount, reference| P3
    P3 -->|Payment request, token| PAY
    PAY -->|Webhook and status| P4
    P4 -->|Verified result| P5
    P2 -->|Validated order details| P5
    P5 -->|Order and status| D2
    P5 -->|Order event| Q1
    Q1 -->|Minimal notification info| P6
    P6 -->|Recipient and email body| MAIL
```

The diagram above is an illustrative logical model. In real deployments, clearly specify which components run in public subnets, private subnets, clusters, managed services, or separate cloud accounts. Also add response flows to customers, support lookup flows, audit logs, secret managers, and error flows if within the assessment scope.

## 8. Level 2 Decomposition of the Payment Flow

Payments are sensitive due to money, transaction states, tokens, and external callbacks. A Level 2 DFD can focus on the following steps:

```mermaid
flowchart LR
    ORDER([P2 Validated Order])
    PROVIDER[Payment Provider]
    P31([P3.1 Validate Amount and Order])
    P32([P3.2 Create Payment Request])
    P33([P3.3 Verify Callback])
    P34([P3.4 Deduplicate Processing])
    P35([P3.5 Update Status])
    D2[(D2 Orders)]
    D4[(D4 Transaction Records and Idempotency Keys)]

    ORDER -->|Order ID, total amount, currency| P31
    D2 -->|Current amount and status| P31
    P31 -->|Valid payment data| P32
    P32 -->|Payment token, amount, reference| PROVIDER
    PROVIDER -->|Callback, status, signature| P33
    P33 -->|Valid callback event| P34
    P34 -->|Key and transaction lookup| D4
    D4 -->|Prior processing state| P34
    P34 -->|Accepted new event| P35
    P35 -->|Order status| D2
    P35 -->|Payment ID, processing result| D4
```

When reviewing this flow, ask:

- Is the amount sourced from server-side order data, or can the client supply its own value?
- Are payment tokens written to logs, analytics, or queues?
- By what signature, secret, or auth mechanism is the callback verified?
- How does the system validate timestamps, nonces, or idempotency keys against replay and duplicate processing?
- Does it verify the Payment ID belongs to the right Order ID and merchant account?
- Can order status be rolled back or overwritten by stale callbacks?
- On timeout or retry, could the system create duplicate transactions or falsely mark orders paid?
- How does reconciliation detect transactions that succeeded when callbacks were lost?

## 9. Using DFDs to Identify Risks and Attack Paths

Once the diagram is complete, review every process, data store, and flow. STRIDE can serve as a guiding framework alongside data classification and actual permissions.

| Risk Category | DFD-Based Questions | Example Controls |
|---|---|---|
| Spoofing | Who can impersonate customers, services, or vendors? Where is identity verified? | MFA, service identity, webhook signatures, mutual auth where appropriate |
| Tampering | Can data be altered in transit, in queues, or before DB writes? | TLS, signature/MAC checks, server-side validation, minimal write privileges |
| Repudiation | Is there proof of who performed an action and which process handled it? | Audit logs, correlation IDs, time synchronization, log integrity protection |
| Information Disclosure | Which logs, caches, emails, vendors, or stores handle sensitive data? | Data minimization, encryption, masking, authorization, retention |
| Denial of Service | Which flows can receive excessive traffic, huge payloads, or costly requests? | Rate limits, quotas, timeouts, queue limits, circuit breakers |
| Elevation of Privilege | Which processes hold broader permissions than needed? Which boundaries allow cross-tenant data access? | Least privilege, object/tenant authorization, workload and secret isolation |

DFDs also uncover issues beyond STRIDE:

- Flows collecting excessive data relative to purpose.
- Data copied to unowned stores or vendors.
- Internal APIs trusting client-controlled data.
- Webhooks or queues failing to verify senders.
- Caches failing to isolate tenants or authentication states.
- Export, backup, support, and analytics flows missing from the diagram.
- Intermediary services acting as confused deputies when exercising their own privileges on user requests.

## 10. DFD Verification Exercise

Using the e-commerce diagram, execute the following steps in an authorized environment or documentation:

1. Select an order request and trace it from entry point through processes, data stores, and external systems.
2. Check the API gateway or ingress to verify TLS termination, authentication, and rate limiting.
3. Inspect source code/API contracts to confirm request, response, and forwarded fields.
4. Check IAM/service account configs to determine identities used by processes to read or write data.
5. Inspect DB schemas, queues, and object storage to uncover data stores missing from the diagram.
6. Review sanitized logs to confirm actual flows, correlation IDs, and downstream recipients.
7. Verify payment callbacks authenticate sources, prevent replay, and bind correctly to orders.
8. Interview owners to confirm error flows, retries, batch jobs, customer support, and data deletion workflows.
9. Record discrepancies between the DFD and reality as findings or change requests with owners and deadlines.
10. Update the diagram, attach evidence, and request operations review.

Do not send forged requests or alter payment states in production without explicit testing authorization. For dynamic testing, use issued test accounts, transactions, and synthetic data.

## 11. Data Flow Description Template

Use the following template for each flow in a DFD:

| Field | Content to Fill |
|---|---|
| Flow ID / Name | Stable ID and data name |
| Source / Destination | Entities, processes, or data stores at both ends |
| Business Purpose | Why the data is transmitted |
| Data Fields | List of fields or data types; avoid real values |
| Classification | Public, internal, confidential, personal, financial, or internal taxonomy |
| Channel / Protocol | HTTPS, gRPC, message queue, file transfer, or other channel |
| Authentication / Authorization | Identity and permission mechanisms on sender/receiver sides |
| Data Protection | Encryption, signatures, validation, masking, retention |
| Boundaries Crossed | Trust boundaries and controls at each crossing |
| Evidence | API contract, config, code path, log, or owner confirmation |
| Owner | Parties responsible for source, destination, and flow |
| Status | Verified, needs verification, changed, or retired |

Abbreviated record example:

| Flow ID | F6 — Payment callback |
|---|---|
| Source / Destination | Payment Provider → P4 Process Payment Result |
| Purpose | Update transaction outcome for an order |
| Data | Payment ID, Order reference, status, timestamp, signature |
| Classification | Internal / financial |
| Channel | HTTPS webhook |
| Authentication | Signature verification per vendor docs; merchant/account check |
| Protection | Replay protection, idempotency, order binding check, redacted logs |
| Boundary | External provider → enterprise application zone |
| Evidence | Webhook configuration, signature verification code, test logs |
| Owner | Payments team and platform team |
| Status | Needs verification in test environment |

## 12. DFD Quality Criteria

A DFD is suitable for security review when it meets these criteria:

- Scope, assumptions, out-of-scope systems, and environment are clearly documented.
- All key external entities, primary processes, data stores, and inbound/outbound flows are present.
- Every flow has a clear direction, data label, and purpose.
- Trust boundaries are marked alongside corresponding controls.
- Sensitive data, identities, secrets, logs, backups, and third-party integrations are accounted for.
- Child-level diagrams balance with parent-level inputs and outputs.
- No process or data store lacks an owner.
- Critical flows carry evidence and verification dates.
- The diagram is reviewed by relevant technical and data/business owners.
- Versioning, update dates, and re-review triggers are documented.

## 13. Common Mistakes

**Drawing the diagram as a server list.** A DFD must show which processes data traverses and where it is stored. IP addresses or hostnames are merely supplementary attributes.

**Lumping everything into one "backend" box.** This hides differences in privileges, data, and trust boundaries. Decompose processes with distinct responsibilities or trust levels.

**Labeling arrows "API" without specifying data.** Reviewers cannot tell whether credentials, personal data, or business states are transmitted. Name flows after the data.

**Omitting response, callback, and error flows.** External systems send webhooks; queues retry; services have dead-letter queues; these flows can also be spoofed or abused.

**Marking trust boundaries without documenting controls.** Borders are only meaningful when defining who authenticates, how data is protected, and which permissions are checked.

**Putting real values into diagrams.** Diagrams may be shared broadly. Record data types only—never real passwords, tokens, keys, card numbers, or personal data.

**Treating DFDs as one-off artifacts.** When APIs, vendors, schemas, privileges, or data stores change, stale DFDs cause flawed decisions. Tie updates to change management.

## 14. Practice Completion Checklist

- [ ] Document purpose, scope, environment, and assumptions.
- [ ] List external entities and owners.
- [ ] Define processes using clear action-oriented names.
- [ ] List data stores, data types, and access permissions.
- [ ] Draw inbound, outbound, request, response, callback, and critical error flows.
- [ ] Record data type, purpose, protocol, authentication, and classification per flow.
- [ ] Mark trust boundaries and controls at each boundary.
- [ ] Decompose high-risk processes and balance flows across levels.
- [ ] Apply STRIDE and data/privilege questions to identify risks.
- [ ] Reconcile diagram against code, API contracts, configs, logs, and owners.
- [ ] Document gaps, assumptions, owners, evidence, and deadlines.
- [ ] Review, version, and set next update triggers.

## 15. Self-Check

1. What are the four basic elements of a DFD? What question does each element answer?
2. Why should requests and responses usually be modeled as two separate flows?
3. When should a Level 2 DFD be created instead of adding every detail to Level 1?
4. What controls does an HTTPS flow crossing a trust boundary still require beyond encryption?
5. How do you verify that a DFD accurately reflects the running system?
6. Why must callbacks, retries, queues, and error flows be modeled in a payment flow?

## Conclusion

DFDs turn data architecture into a reviewable model: where data originates, who processes it, where it is stored, and which boundaries it crosses. An effective diagram requires clear scope, owned components, data-labeled flows, controlled boundaries, and verification evidence. Kept current alongside system changes, DFDs become the foundation for identifying attack paths, prioritizing testing, and reducing the attack surface.
