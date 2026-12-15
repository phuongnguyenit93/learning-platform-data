# What Is Threat Modeling?

## 1. Concept and Purpose

**Threat modeling** is the activity of **structuring the analysis of a system or process** to understand what needs to be protected, how the system operates, what adverse situations could cause harm, and what measures are needed to reduce risk. Teams typically describe the architecture, data flows, *trust boundaries*, attacker goals, assumed weaknesses, and business consequences.

For example, before building an order lookup API, the team asks: **"What prevents customer A from changing the ID in the URL to read customer B's order?"** This question can lead to requirements for per-order authorization checks, owner-scoped query design, and cross-account access testing.

Threat modeling can be performed **before writing code, during architectural changes, and while the system is operating**. As a result, teams catch flawed design assumptions early and choose the right checks to add.

In the **SECURITY_SECURITY_ASSURANCE** module, threat modeling is an important input to **continuous security assurance**: modeling results must be traceable from **risk → requirement → security control → testing/audit → evidence → finding and remediation**. A threat model does not by itself prove the system is secure; it provides a systematic way of reasoning to determine **what needs to be proven**.

### 1.1. Four Foundational Questions

A simple and useful approach is to ask four questions:

1. **What are we building or operating?** What are the assets, architecture, users, data flows, external systems, and trust boundaries?
2. **What can go wrong?** Who or what can impact the assets, through which paths, under what conditions, and with what consequences?
3. **What are we going to do about it?** How will we prevent, detect, contain, recover, or decide how to handle residual risk?
4. **Did we do a good enough job?** Do security controls have clear measurement criteria and verifiable evidence; is the threat model updated when changes occur?

The four questions form a continuous loop, not a form to fill out once and put away.

### 1.2. What Value Does Threat Modeling Create?

| Value | Mechanism | Observable Outcome |
| --- | --- | --- |
| Seeing risks at design time | Analyzing data flows, trust boundaries, and abuse scenarios | Security requirements are added before release |
| Focusing on business-relevant risks | Asking what can harm critical data and processes | Prioritizing controls instead of contextless vulnerability scanning |
| Improving cross-team alignment | Developers, architects, security, operations, and business owners view the same model | Assumptions and responsibilities are clearly documented |
| Improving test quality | Turning each scenario into a *security claim* and test cases | Access-denial tests, dependency failure testing |
| Supporting assurance and audit | Recording control design rationale and linking to evidence | Traceability across threats, requirements, controls, tests, and results |
| Maintaining effectiveness after changes | Re-evaluating when adding endpoints, roles, data, or providers | Identifying new threats and re-testing affected controls |

Threat modeling **does not guarantee finding every attack scenario** and does not replace control implementation, actual testing, vulnerability management, or incident response.

## 2. How Does Threat Modeling Differ from Related Activities?

These activities complement one another but answer different questions:

| Activity | Primary Question | Typical Output |
| --- | --- | --- |
| **Threat modeling** | For this system and these assets, what adverse scenarios can occur and what controls are needed? | Architecture diagrams, threat scenarios, assumptions, requirements, and mitigations |
| **Risk assessment** | How concerning is that scenario, and what are its likelihood and impact? | Risk level, confidence, treatment option, risk owner |
| **Vulnerability assessment** | Where do known or detectable weaknesses currently exist? | List of findings and inspection evidence |
| **Penetration testing** | Within the authorized scope and conditions, which attack paths can be exploited on the real system? | Test scenarios, result evidence, impact level, and recommendations |
| **Secure design/code review** | Does the design or implementation code meet security criteria? | Design/code observations, gaps, remediation suggestions |
| **Security assurance** | Are the stated security objectives met with sufficiently reliable evidence? | Security claims, evidence, scoped conclusions, and findings to address |

For example, a scanning tool may not recognize the business rule "A must not view B's data." Threat modeling helps **surface** this scenario; the team designs the **authorization control**; integration testing or pentesting **verifies** the behavior; risk assessment and security assurance **evaluate the risk level and evidence quality**.

Threat modeling can be performed without specialized tools. The outputs matter more than the software used to draw diagrams.

## 3. Components That Need to Be Modeled

A useful threat model must describe the **specific system**, not just a list of common attack types.

### 3.1. Assets and Security Objectives

An **asset** can be customer data, tokens, signing keys, transaction data, API availability, administrative privileges, or deployment pipeline integrity.

Ask: how sensitive is this data, who is permitted to use it, how could it be modified or lost, and what losses concern the business?

Map assets to security objectives:

- **Confidentiality:** prevent unauthorized access and disclosure.
- **Integrity:** prevent unauthorized modification, deletion, or forgery.
- **Availability:** maintain service and recovery capability.
- **Authenticity, traceability, and accountability:** know who performed an action and be able to verify it during investigations.
- **Privacy and applicable obligations:** process data with proper authorization, purpose, and scope.

### 3.2. Components in a Data Flow Diagram

A common representation is a **Data Flow Diagram (DFD)**:

| Component | Meaning | Example |
| --- | --- | --- |
| **External entity** | An actor or system outside the processing scope under review | Customer browser, partner system |
| **Process** | A component that processes data | Spring Boot API, billing service |
| **Data store** | A place where data is stored | Orders database, object storage |
| **Data flow** | Data and commands transmitted between components | HTTP request, event on a message queue |
| **Trust boundary** | Where trust assumptions or scope of control change | Internet → gateway; gateway → application; application → partner system |

**Trust boundary** is not synonymous with "having a firewall" or "the internal network is definitely safe." It is a boundary where the team must clarify: which identities and information remain trustworthy, where re-authentication or re-authorization is required, who controls the component on the other side, and what impact its failure or compromise would have.

Critical flows should state what data traverses them, which protocol is used, the sender/receiver, storage locations, and trust level. Do not assume a request becomes trustworthy simply because it passed through an API gateway.

### 3.3. Entry Points, Threats, and Assumptions

In addition to the DFD, identify:

- **Entry points:** public APIs, forms, webhooks, uploads, admin consoles, cron jobs, queues, CI/CD.
- **Threat sources/actors:** external users, insiders, providers, inadvertent errors, failures, and environmental events.
- **Threat events:** token spoofing, parameter tampering, sending overload requests, unauthorized data reading, supply chain compromise.
- **Preconditions and vulnerabilities:** conditions required for an event to cause harm; known or hypothesized weaknesses.
- **Existing controls:** authentication, authorization, encryption, network segmentation, input validation, rate limiting, logging, backup, and response.
- **Assumptions:** things the team currently believes without evidence, such as "every endpoint applies the same authorization middleware."

A good model **clearly distinguishes verified facts from assumptions**. If there is no data proving the gateway protects a new endpoint, record "to be verified" rather than treating it as an active control.

## 4. Step-by-Step Threat Modeling Process

### Step 1. Define Objectives, Scope, and Participants

Before drawing diagrams, agree on:

1. **Assessment target:** which service, feature, business flow, or architectural change?
2. **Scope boundaries:** environments, versions, integrations, and relevant data.
3. **Security objectives:** confidentiality, integrity, availability, and obligations to satisfy.
4. **Inputs:** architecture documents, business descriptions, API contracts, configurations, incident history, test/audit results if available.
5. **Roles:** who knows the business, who understands the technology, who facilitates threat analysis, and who decides on residual risk.
6. **Completion criteria:** minimum outputs and evidence for a modeling iteration to be considered sufficient to support decisions.

For example, asking to "threat model the entire enterprise in one meeting" is usually too broad. You can start with the flow **customer login → view order → payment**, then expand dependent components based on risk.

### Step 2. Draw the System Model and Confirm Reality

The diagram does not need to be pretty, but it must accurately reflect critical data paths and trust boundaries. Engineering and operations should confirm the current architecture, especially parts that differ from test environments or initial documentation.

Minimum outputs include: components, sensitive flows, entry points, stored data, propagated permissions/identities, and boundaries to check.

For example, do not just draw "user → API → database" when a token actually passes through a gateway, an identity provider, and an internal service permitted to call the API.

### Step 3. Identify Threats by Component and Boundary

Ask systematic questions, such as with **STRIDE** (see Section 5), *abuse/misuse cases*, attack trees, or an asset-based approach. Consider:

- Can a user impersonate another principal?
- Can data, parameters, events, or artifacts be modified without authorization?
- Do critical operations have sufficient logs for investigation?
- Can data be exposed in transit, at rest, or in responses?
- Can CPU, database connections, queues, or dependent services be exhausted?
- Can a low-privilege role gain admin privileges, bypass permission checks, or abuse service-to-service trust?
- Which objectives can inadvertent errors, failures, and misconfigurations affect?

**Do not stop at labels** such as "spoofing," "IDOR," or "DoS." Each item must have a scenario with clear inputs, harmful steps, preconditions, and consequences so it can be tested or evaluated.

### Step 4. Write Concrete Threat Scenarios

A reference structure:

> **[Threat source]** can perform **[action]** via **[entry point/flow]** if **[condition/weakness]**, causing **[asset]** to suffer **[consequence]**. The required control is **[measure]**; compliance is verified through **[evidence]**.

Example: "An authenticated user changes the order ID on the API. If the service only checks that the token is valid without verifying record-level authorization, this user can read other customers' information. Object-level authorization checks and integration tests using two separate accounts are required."

**Unknowns** must be recorded separately: "Not yet verified whether the API currently checks ownership," "Unknown whether the export endpoint shares the same authorization policy."

### Step 5. Prioritize by Risk and Propose Treatments

Not all threats have the same likelihood and impact. Evaluate context:

- **Likelihood:** does the access path exist, what privileges does the attacker need, are preconditions verified, and are existing controls working?
- **Impact:** data disclosed/modified/deleted, service disruption, customer impact, obligations, and business operations.
- **Confidence level:** is the assessment based on actual tests, running configurations, or unverified inference?
- **Residual risk:** after applying controls **that have been verified**, what likelihood and consequences remain?

Qualitative scales like Low/Medium/High can be used according to organizational criteria. **STRIDE is a method for finding threat categories, not a severity scale.** Do not infer "High" simply because a threat has a scary name, or "Low" because no attack logs have been seen.

Treatment options may include mitigating, avoiding, sharing/transferring part of the risk, or accepting risk per process. The authority to **accept residual risk** belongs to the risk owner or an authorized decision-maker; the threat modeler or control implementer does not automatically have this authority.

### Step 6. Turn Scenarios into Requirements, Controls, and Tests

This is the step that delivers high value for security assurance: for each significant threat, define a provable **security claim**.

| Threat Scenario | Security Requirement/Claim | Control | Evidence to Collect |
| --- | --- | --- | --- |
| A reads B's order by changing ID | Every order read must check object-level authorization | Authorization at business/data layer | Negative A/B tests, review of endpoints and queries |
| Token is forged or used for wrong target | Only valid tokens with matching issuer/audience and scope are accepted | Validation of token, issuer, audience, expiry, and permissions | Invalid-token tests, authentication configuration, security review |
| Unauthorized data modification in queue events | Senders and messages are authenticated; business data is validated | Service identity, authorization, integrity validation | Unauthorized publisher tests, processing logs, and review |
| Data export function exhausts resources | Appropriate limits and overload handling exist | Rate limits, quotas, timeouts, queues, and concurrency limits | Load/abuse tests, telemetry, and alerts |
| Admin actions are untraceable | Critical actions have an appropriate audit trail | Event logging, log access control, retention | Audit event testing and log access permission verification |
| Backup cannot be restored after an incident | Data and service meet approved recovery objectives | Backups and restore drills | Restore results within appropriate scope |

Verify both **design effectiveness** (whether the design addresses the risk) and **operating effectiveness** (whether the control is actually operating as designed in the real system). Threat modeling diagrams and meeting notes are evidence of **design analysis activity**, not evidence that all controls are running properly in production.

### Step 7. Record, Track, and Re-evaluate

Record the model and decisions so the next change can determine:

- System version, timestamp, scope, and participants.
- Threat scenario, ID, threat source, asset, and consequence.
- Assumptions, limitations, confidence, and unanswered questions.
- Priority, risk owner, control owner, and action owner.
- Requirements, controls, tests, results, and evidence storage location.
- Findings, remediation plan, retest results, and related decisions.
- Re-evaluation triggers: code/role changes, new APIs, dependency upgrades, environment changes, incidents, or audit findings.

Threat modeling must be kept updated against the **actual system**, not just the initial architecture drawing.

## 5. STRIDE: A Prompting Tool for Finding Threats

**STRIDE** helps check six common security scenario categories. STRIDE questions can be applied to relevant components, data flows, or trust boundaries; not every item applies identically to every object.

| Category | Guiding Question | Example | What to Verify |
| --- | --- | --- | --- |
| **S — Spoofing** | Can an actor impersonate another user or service? | Using a forged token or stolen service identity | Authentication mechanisms, token validation, and service identity |
| **T — Tampering** | Can messages, data, or configuration be modified without authorization? | Changing price in request and server trusting it directly | Business data validation, integrity, and modification authorization |
| **R — Repudiation** | Can someone performing a critical action deny it due to lack of evidence? | Issuing a refund without an audit trail | Accurate event logging, timestamps, and log access controls |
| **I — Information disclosure** | Can sensitive data be exposed outside authorized boundaries? | Reading another account's order | Authorization, data in responses, and logs |
| **D — Denial of service** | Can resources or dependent services be exhausted? | Generating heavy reports causing DB overload | Quotas, rate limits, backpressure, timeouts, load testing |
| **E — Elevation of privilege** | Can an actor gain higher privileges than granted? | Regular user calling an admin API | Authorization checks by function, role, and resource |

### 5.1. STRIDE Is Not an Exhaustive Bug List

STRIDE helps the team ask questions, but there are still concerns that require complementary approaches, such as:

- **Data protection and privacy:** over-collection, processing purpose, retaining longer than necessary.
- **Supply chain:** modified artifacts, malicious dependencies, CI/CD pipeline permissions.
- **Business logic:** abusing refunds, reward points, duplicate actions, race conditions.
- **Human and environmental factors:** accidental deletion, misdirected data, power outages, natural disasters.
- **Resilience:** lack of recovery plans or dependence on a single service.

Use STRIDE as a **set of guiding questions**, then supplement based on asset types, operating model, and organizational obligations.

## 6. Other Threat Modeling Techniques

No single technique is optimal in every context.

| Technique | Approach | Best Suited When |
| --- | --- | --- |
| **DFD-based STRIDE** | Starting from components, data, and trust boundaries, ask across six threat categories | Applications, APIs, services, and architectures with many data flows |
| **Attack tree** | Starting from an adverse goal, decompose into steps/conditions to achieve it | Deep-diving into a goal like account takeover or fraud |
| **Misuse/abuse cases** | Writing scenarios opposite to normal user use cases | Applications with complex business rules |
| **PASTA** | Structured process-driven approach centered on business impact and risk | Projects needing tight linkage between threats and risk assessment |
| **LINDDUN** | Supports identifying privacy threats and data linkability | Products processing personal data, analytics pipelines, and data sharing |

You can combine them: use DFD/STRIDE for broad coverage, pick a high-impact scenario to build an attack tree, then use risk assessment to prioritize treatment. What matters is that **scope, assumptions, conclusions, and actions** are recorded clearly enough for re-verification.

## 7. End-to-End Example: Threat Modeling an Orders API Service Using Java/Spring Boot

Suppose an e-commerce platform has:

- A web application for customers.
- An API gateway receiving HTTP requests.
- An Orders API written in Java/Spring Boot.
- An Identity Provider (IdP) issuing login tokens.
- A database storing orders.
- A message queue publishing order status update events to a billing worker.

### 7.1. Model and Trust Boundaries

~~~mermaid
flowchart LR
    subgraph Z1["User / Internet Zone - Untrusted"]
        U["Customer Browser"]
    end
    subgraph Z2["Request Ingress and Authentication Zone"]
        G["API Gateway"]
        I["Identity Provider"]
    end
    subgraph Z3["Application Services Zone"]
        A["Orders API (Spring Boot)"]
        Q["Message Queue"]
        W["Billing Worker"]
    end
    subgraph Z4["Data Storage Zone"]
        DB[("Orders Database")]
    end

    U -->|"HTTPS: token, orderId"| G
    G -->|"Forward request + security context"| A
    G <-->|"Verify/look up identity as needed"| I
    A -->|"Authorized query"| DB
    A -->|"Order event"| Q
    Q -->|"Consume event"| W
~~~

The zones in the diagram are **units for discussing trust boundaries**; they do not assert that the real infrastructure has that exact number of network layers or protection levels. The threat modeler must verify actual flows: where tokens are validated, whether the API re-authenticates, what identity internal services use, how the queue authorizes publishers/consumers, and which accounts have database privileges.

### 7.2. Assets, Entry Points, and Assumptions to Verify

| Object | Security Objective | Threat Modeling Question |
| --- | --- | --- |
| Tokens and login sessions | Only valid identities are authenticated | Do the gateway/API validate issuer, audience, expiry, and signature? |
| Order information | Only authorized principals read/modify | Is authorization checked per `orderId`, including export and batch paths? |
| Message queue | Only permitted services publish/consume events | Are there topic/queue permissions and event spoofing protections? |
| Orders Database | Protect confidentiality/integrity, limit privileges | Does the service account have least privilege, and are queries data-scoped? |
| Orders API and DB connections | Maintain availability | Are resource-intensive requests rate-limited or bounded? |
| Audit trail | Trace critical operations | Are sufficient details logged while avoiding exposure of tokens and sensitive data? |

**Common dangerous assumption:** "Already logged in through the gateway, so the API is allowed to access any order." Authentication only confirms who the principal is; it **does not automatically determine** their permissions on a specific record.

### 7.3. Formulating Verifiable Threat Scenarios

| ID | Scenario and Consequence | Expected Control | Verification Method |
| --- | --- | --- | --- |
| TM-01 | A changes `orderId` and reads B's information → data disclosure | Per-order authorization | A/B API testing; review of data access paths |
| TM-02 | Token with mismatched audience/issuer is still accepted → spoofed access | Full token validation, not trusting client-asserted headers | Tests with wrong issuer/audience tokens, security configuration review |
| TM-03 | Unauthorized service publishes forged event → corrupted payment state | Service identity, publish authorization, integrity and business state checks | Unauthorized publisher test, log and state machine inspection |
| TM-04 | Repeated report generation requests exhaust DB connections → ordering outage | Timeouts, rate limits, quotas, query/concurrency limits | Load/abuse testing and resource monitoring |
| TM-05 | Refund action is not recorded → difficult to investigate | Audit logging with log protection and retention policy | Audit event generation test, review of log edit/delete permissions |

The scenarios above are **hypotheses for designing checks**, not confirmed findings or incidents. Each item must have an assigned owner, risk level per organizational criteria, and evidence status.

### 7.4. Detailed Analysis of TM-01: Cross-Order Access

Illustrative request:

~~~http
GET /api/orders/841
Authorization: Bearer <customer-A-token>
~~~

Suppose order 841 belongs to customer B. If the Orders API only verifies that the token is valid and fetches the order by arbitrary ID, customer A can read B's order. This is an **information disclosure** threat scenario, commonly associated with **broken object-level authorization** if confirmed.

**Security claim to prove:** "Only the owner or a principal authorized by policy may read an order."

For example, at the service layer, scope the order query by customer ID **obtained from a trusted authentication context**, not from a client-supplied customer ID:

~~~java
@Service
public class OrderReadService {
    private final OrderRepository orderRepository;
    private final CurrentCustomer currentCustomer;

    public OrderReadService(OrderRepository orderRepository,
                            CurrentCustomer currentCustomer) {
        this.orderRepository = orderRepository;
        this.currentCustomer = currentCustomer;
    }

    @Transactional(readOnly = true)
    public OrderView findById(long orderId) {
        long customerId = currentCustomer.customerId();

        return orderRepository.findByIdAndCustomerId(orderId, customerId)
            .map(OrderView::from)
            .orElseThrow(() ->
                new ResponseStatusException(HttpStatus.NOT_FOUND));
    }
}
~~~

This snippet illustrates only **one control option**; the types `OrderRepository`, `CurrentCustomer`, and `OrderView` must be defined in the project. `CurrentCustomer` must resolve the customer from a verified and validated authenticated identity. The application needs separate policies for delegated roles; returning 403 or 404 must be consistent with API policy and information-exposure minimization requirements.

**Minimum test matrix:**

| Case | Expected Outcome |
| --- | --- |
| A reads an order owned by A | Returns A's order data accurately |
| A reads B's order | Denied and does not return B's order data |
| Request with missing or invalid authentication | Denied |
| A is validly authorized by policy | Returns only data within the authorized scope |
| A's access has been revoked | Does not continue granting unauthorized access |
| Export/list/batch endpoints sharing the data | Each access path enforces appropriate authorization |
| Non-existent `orderId` | Does not disclose sensitive information |

A passing negative A/B test only proves **that scenario on the tested version, configuration, and environment**. One must not extrapolate that all endpoints or all authorization policies are correct. The assurance team must evaluate scope and unverified assumptions.

### 7.5. Example of Recording Threat Modeling Results

The following template is only an **illustrative record**, without an actual test run:

~~~yaml
model_id: "TM-ORDERS-DEMO-001"
service: "orders-api"
scope:
  component: "Orders API and Orders Database"
  flow: "Customer views order via HTTP"
  environment: "Pre-release design"
threat:
  id: "TM-01"
  category: "Information disclosure"
  scenario: "Customer A accesses customer B's orderId"
  asset: "Customer order data"
  assumption: "Need to verify object-level authorization"
security_claim: "Only authorized principals can view orders"
requirements:
  - "REQ-ORD-AUTHZ-01"
controls:
  - "CTRL-ORD-AUTHZ-01"
evidence_plan:
  - "Review authorization on order read flow"
  - "Integration test A reading B's order"
  - "Test on deployed build and configuration"
evidence_status: "UNVERIFIED"
risk_owner: "Orders Product Owner"
control_owner: "Orders API Owner"
action_owner: "Orders Development Team"
next_action: "Design review and run integration tests"
~~~

In a real project, the record must also include reviewers, timestamps, versions, architecture references, links to test results, risk assessment, and treatment decisions. The **UNVERIFIED** status accurately indicates that a verification plan is **not yet** outcome evidence.

## 8. How Does Threat Modeling Connect to Security Assurance?

Threat modeling can produce **inputs and evidence of design decisions**, but a continuous assurance program must go further.

~~~mermaid
flowchart TD
    A["Business objectives, assets, and architecture"] --> B["Threat modeling: assumptions and scenarios"]
    B --> C["Risk assessment and prioritization"]
    C --> D["Security requirements and security claims"]
    D --> E["Design and implement security controls"]
    E --> F["Testing, review, audit, operational evidence"]
    F --> G{"Does evidence satisfy the claim?"}
    G -- "Missing" --> H["Add checks, evaluate limitations"]
    H --> F
    G -- "Failed" --> I["Log finding, remediate, and retest"]
    I --> E
    G -- "Passed within scope" --> J["Assurance conclusion, evaluate residual risk"]
    J --> K["Monitor changes, re-evaluate threat model"]
    K --> B
~~~

### 8.1. Distinguishing Process Evidence from Control Evidence

| Artifact/Result | What Conclusion Can It Support? | What Does It Not Prove on Its Own? |
| --- | --- | --- |
| Approved DFD | Documented components, flows, and boundaries were reviewed | Production architecture matches the diagram exactly |
| Threat register with IDs and owners | Scenarios were identified and assigned | All threats have been blocked |
| Design review minutes | Decisions and assumptions were discussed | Code implemented every decision accurately |
| Pull requests and configurations | Control was implemented in a specific artifact/scope | Control operates across all environments |
| Integration/security tests | Tested scenarios produced specific outcomes | Untested scenarios are secure |
| Operational evidence/logs | Certain behaviors and control states during the observation window | Absence of alerts means absence of attacks |
| Independent audit | Assessor's conclusion within specific scope, criteria, and point in time | Entire system is permanently secure |

Teams must link each **security claim** to appropriate evidence, checking **relevance, coverage, freshness, and traceability**. Stale evidence or evidence from another environment is not valid by default for a new release.

### 8.2. When Controls Fail to Mitigate a Threat

The handling process should include:

1. **Confirm** the discrepancy on the specific environment, version, and scenario.
2. **Assess impact, exposure, and risk**, coordinating with the risk owner and security.
3. **Assign an action owner** to remediate, selecting temporary mitigations when necessary.
4. **Retest** both the failed scenario and related access paths.
5. **Update the threat register, risk register, and evidence**, clearly recording authorized decisions.
6. **Add regression tests** to the change/CI process where appropriate.

**Closing a ticket does not mean it is remediated** if the fix has not been verified. Only the risk owner or an authorized authority may approve accepting residual risk; the threat modeler and control owner provide information to support the decision.

## 9. Who Should Participate in Threat Modeling?

Threat modeling is typically a **cross-functional workshop**, owned in content by the team that understands the system and guided by a security specialist. Not all stakeholders need to attend every meeting, but the right people are needed for key assumptions.

| Role | Contribution | Post-Workshop Responsibility |
| --- | --- | --- |
| **Architect / Tech Lead** | Describes architecture, boundaries, dependencies, and design decisions | Ensures the model reflects the technical structure |
| **Developer** | Explains execution flows, permission checks, error handling, and inputs | Implements controls, writes threat-driven tests |
| **Security Architect / Analyst** | Guides methodology, challenges assumptions, identifies attack paths | Reviews threat scenario quality and verification criteria |
| **SRE / Operations** | Provides runtime config, logging, monitoring, dependencies, and recovery | Verifies operational controls, monitors changes |
| **Product / Data Owner** | Explains business context, data types, consequences, and abuse behaviors | Guides requirements and business impact |
| **Risk Owner** | Determines acceptance threshold, treatment options, and authorized decisions | Tracks residual risk and treatment decisions |
| **Assurance Reviewer / Auditor** (when needed) | Questions adequacy, traceability, and independence of evidence | Assesses within assigned scope, maintains independence |

**The person who directly implements a control** can generate test evidence, but high-risk controls typically require cross-review or appropriate independent assessment. RACI and approval authority should be recorded based on actual organizational structure, not inferred from job titles.

## 10. When Must a Threat Model Be Updated?

A threat model is only valid for the **architecture and assumptions at the time it was created**. Events that should trigger a re-review include:

- Adding endpoints, data import/export features, business workflows, or new roles.
- Changing identity systems, authorization, secrets, keys, or trust boundaries.
- Adding providers, third-party services, message queues, or new network connections.
- Changing databases, storage mechanisms, personal data scope, cloud, or deployment regions.
- Significant changes in CI/CD, artifacts, dependencies, or operational privileges.
- Security findings, incidents, audits, or new threat intelligence showing previous assumptions no longer hold.
- Retest results proving a control does not operate as expected.
- Scheduled review dates based on agreed risk levels.

The model should be **versioned alongside the system/architecture**, with an owner, review date, and links to significant changes. CI/CD workflows can require model updates or additional tests when changes affect trust boundaries and critical controls.

## 11. A Concise Yet Useful Threat Modeling Session

For a small feature such as "read order details," a short workshop can follow this sequence:

1. **State objectives:** only authorized customers may read their orders; data and availability must be protected.
2. **Draw flows:** client → gateway → Orders API → Orders DB; add the IdP and actually invoked flows.
3. **Select boundaries:** where tokens are validated, where object-level permissions are decided, and where data is retrieved.
4. **Ask adverse questions:** can identity be spoofed, IDs tampered with, data leaked in logs, overload caused, or order state corrupted?
5. **Write threat scenarios:** following the pattern source → action → precondition → consequence.
6. **Assign priority and controls:** with an owner, security claim, and risk treatment path.
7. **Define evidence:** negative A/B tests, authorization handling review, gateway/API configuration, appropriate logging.
8. **Assign work:** implementer, due date, reviewer, and review triggers.

The output can be an updated diagram, a few quality threat scenarios, a decision list, and test cases added to the backlog. **Fewer verifiable items** are usually more useful than a long list lacking conditions and owners.

### 11.1. Checklist for Completing a Threat Modeling Iteration

- [ ] System scope, environment, version, and security objectives are described.
- [ ] Critical assets, sensitive data, and access roles are identified.
- [ ] Data flow diagram and primary trust boundaries are confirmed by stakeholders.
- [ ] Entry points, dependencies, providers, and administrative flows are reviewed.
- [ ] Threat scenarios clearly state source, action, condition, asset, and consequence.
- [ ] Scenarios have IDs, owners, and links to risks/requirements where appropriate.
- [ ] Unverified assumptions and coverage limitations are clearly documented.
- [ ] Each prioritized threat has a treatment option and control, or a rationale for not addressing it.
- [ ] Critical security claims have test/review/monitoring plans.
- [ ] Findings have action owners, due dates, retest criteria, and escalation paths.
- [ ] Residual risk acceptance decisions (if any) are made by the appropriate authority.
- [ ] The model has a maintainer and change-driven update triggers.

The checklist helps keep the team structured; it **is not a certificate** that the system is immune to all threats.

## 12. Common Misconceptions

### 12.1. "Threat modeling is listing every way a hacker could attack"

It is impossible to guarantee every attack path is predicted. Threat modeling needs **scenarios tied to real assets and design**, prioritized by risk and translated into verifiable actions.

### 12.2. "Only the security team can do threat modeling"

Security teams specialize in attack techniques, while developers and operations know architectural assumptions, processing flows, and real-world deployments. Without business or system understanding, a threat model easily becomes a generic list.

### 12.3. "Finishing the diagram means finishing security"

Diagrams help ask questions; controls must be implemented, tested, and monitored. Threat modeling is an **input to security assurance**, not a substitute for operating effectiveness evidence.

### 12.4. "Having a WAF, HTTPS, or JWT already solves the threat"

A control only addresses a specific set of conditions. A valid JWT does not automatically prove the user has permission on an order; HTTPS does not replace input validation; a WAF does not fix business logic flaws.

### 12.5. "STRIDE category determines severity"

STRIDE categorizes questions to identify threats; it **does not evaluate likelihood and impact**. Risk levels require context on assets, weaknesses, exploitation conditions, controls, and evidence.

### 12.6. "Running threat modeling once at design time is enough"

Endpoints, permissions, dependencies, and threats change with every release. Old models may no longer match production; updates are needed based on risk triggers.

### 12.7. "No bad evidence means the control passed"

Not seeing incidents or errors in logs does not prove adequate prevention. Without tests/assessments matching the scenario, record **unverified**, rather than assuming low residual risk.

## 13. Self-Check Questions

1. What questions does threat modeling answer that vulnerability scanning alone typically cannot?
2. In the Orders API diagram, which trust boundaries need to be reviewed? Why do requests passing through the gateway still require authorization checks at the application layer?
3. Distinguish **threat event**, **vulnerability**, **risk**, and **incident** in the example of accessing another person's order.
4. What does STRIDE help teams find? Can the letter "I" alone be used to conclude a "High" risk?
5. Write a threat scenario about message queue abuse, including source, condition, action, consequence, and control to verify.
6. Why is passing an A/B authorization test on one endpoint insufficient to prove all order data access paths are secure?
7. A team has a DFD and threat register, but no test results. At what level can they state a security assurance conclusion?
8. When adding a data export API, which parts of the threat model and evidence must be updated?
9. Who has authority to accept residual risk, and what are the roles of the control owner, developer, and reviewer?
10. Should a quality threat model be measured by the number of threats recorded or by its ability to produce requirements, controls, evidence, and sound decisions? Explain.

## 14. Key Takeaways

**Threat modeling** is a way of **viewing a system through the lens of what can go wrong**: understanding architecture and assets, identifying harmful scenarios, proposing controls, and verifying according to risk level. The greatest value comes from turning **"What can go wrong?"** into **"What requirement must be met, which control enforces it, what evidence proves it, and who is accountable?"**. In a **continuous security assurance** program, threat models are updated alongside development and operations, helping surface flawed assumptions early and providing traceability from design through testing, audit, remediation, and risk decisions.
