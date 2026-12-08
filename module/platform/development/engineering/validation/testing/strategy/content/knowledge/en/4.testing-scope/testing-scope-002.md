# Testing Scope: Drawing System Boundaries and Components Within Responsibility

## 1. Why Define System Boundaries?

Before selecting test types, writing scenarios, or estimating effort, the team needs to agree on **which system is being tested, which components are within the team's control, and which parts are external dependencies**. If boundaries are unclear, a team may miss a critical service, test a shared system by mistake, attribute defects to the wrong owner, or make quality claims beyond the evidence collected.

In VALIDATION_TESTING_STRATEGY, scoping is the step that turns product validation goals into an actionable model: the components to test, the interactions to validate, each party's responsibilities, the environments and data used, and known limitations. This forms the basis for selecting unit, integration, system, end-to-end, and acceptance testing based on risk.

A good system boundary answers the following questions:

- Through which interfaces do users or calling systems interact with the product?
- Which components directly enforce business rules and hold state?
- Which services, providers, or platforms lie outside the team's control?
- Who is responsible for the source code, configuration, data, operations, and contracts of each component?
- At which points can the team observe and collect evidence?
- Which parts are tested directly, simulated, validated only via contracts, or out of scope?

Scope is not a list of tools or a list of every service appearing in an architecture diagram. It is a justified statement of **the objects, interactions, and responsibilities that the testing strategy will validate**.

## 2. Concepts to Distinguish

| Concept | Meaning in scope design |
| --- | --- |
| Product or system to validate | The solution that users or other systems use to achieve a goal |
| System Under Test (SUT) | The part of the system selected as the target of a specific testing activity |
| System boundary | The dividing line between the SUT and users, dependent systems, infrastructure, or external organizations |
| Internal component | An interface, service, module, data store, or processor belonging to the product structure |
| External dependency | A service, platform, or data managed by another team or another provider |
| Testing scope | The components, behaviors, interactions, environments, and risks that a plan or strategy commits to validating |
| Out of scope | Content not directly validated in the test cycle, along with rationale and risk handling if applicable |
| Owner | The individual or team responsible for a component, contract, or operational decision |

The SUT can change depending on the test level. When testing a standalone service, that service is the SUT and a database or another API may be a dependency. When testing an entire product journey, multiple internal services together belong to the SUT. Therefore, you should not draw a single boundary and assume it applies to every test; state the boundary corresponding to the test objective and level.

### 2.1. Technical Boundaries and Responsibility Boundaries

Technical boundaries show where components communicate via APIs, events, network protocols, data queries, or user interfaces. Responsibility boundaries show who has the authority to change, deploy, configure, operate, and support that component.

These two boundaries often do not coincide. A service may be operated by another team yet still sit on the product's critical path. A cloud platform may be managed by the infrastructure department, while the product team is responsible for configuring resources and testing how the application uses them. Therefore, document both **interaction boundaries** and **owners and responsibilities**.

### 2.2. Testing Scope Does Not Equal Source Code Ownership

A provider-managed component can still directly affect product behavior. The team may need to validate how the application calls that service, handles responses, timeouts, authentication errors, and callbacks. However, the team cannot claim to have validated the provider's entire internal logic without corresponding access or evidence.

Similarly, a team-owned component can be tested across multiple levels. Owning the source code does not automatically mean every function of the component must be in every test suite. Scope should be decided based on objectives, risks, and the required level of evidence.

## 3. Process for Drawing System Boundaries

### 3.1. Start from Objectives and Journeys to Validate

Describe what users need to accomplish and the business outcomes the product must produce. A concrete objective helps identify the right participating components. For example, "users can book an appointment, pay, and receive a booking confirmation" is clearer than a vague requirement like "test the application."

For each journey, identify:

1. Who initiates the action: a user, a scheduled job, or another system?
2. Entry point of the action: web UI, mobile app, public API, or event?
3. Key business steps and states.
4. Data created, read, updated, or passed across the system.
5. Observable outcomes for the user or calling system.
6. Failure cases that can interrupt or corrupt the outcome.

Each key journey should have at least one verifiable expected outcome. This outcome guides the identification of components and integration points to include in scope.

### 3.2. Draw a Context Diagram Before Going into Detail

A context diagram places the product at the center and shows actors, external systems, and primary interaction flows. At this step, there is no need to describe every class, pod, or data table. The goal is to see which systems send data in, which systems receive data out, and which organizational boundaries matter.

The example below illustrates a booking platform. The "Booking Platform" box is the system being validated; the payment, notification, and identity systems are external dependencies. The diagram does not represent a specific implementation.

~~~mermaid
flowchart LR
    U["User"] -->|"Search, book"| WEB["Web / Mobile"]
    WEB -->|"HTTPS / API"| SUT
    subgraph SUT["Booking Platform — SUT"]
        API["API / Backend"]
        BOOK["Appointment Service"]
        SLOT["Time Slot Service"]
        DB[("Booking Database")]
        API --> BOOK
        BOOK --> SLOT
        BOOK <--> DB
    end
    IDP["Identity Provider"] <-->|"OIDC / OAuth"| API
    PAY["Payment Gateway"] <-->|"API / callback"| BOOK
    MSG["Email / SMS Service"] <-->|"API / event"| BOOK
    OPS["Platform Operations Team"] -.->|"Infrastructure, monitoring"| SUT
~~~

When drawing an actual diagram, name items according to roles or component names agreed upon by the team. Each arrow should have a label describing the interaction type, such as HTTP API, event, data query, file, or manual action. If a flow crosses multiple teams, clearly mark the handoff points.

### 3.3. Decompose the System into Testable Components

After the context diagram, decompose the SUT into groups with distinct behaviors or contracts:

- **Interaction channels:** web, mobile, public API, admin interface.
- **Business components:** services or modules enforcing rules, checking conditions, and managing state transitions.
- **Data components:** databases, caches, file stores, search indexes, and data replication mechanisms.
- **Background processing:** workers, schedulers, queue consumers, and periodic jobs.
- **Integrations:** adapters, gateways, clients, and protocol converters connecting to other systems.
- **Runtime platform:** deployment configuration, networking, service identity, secrets, monitoring, and recovery mechanisms.

Decompose only to the level that helps assign responsibilities and design tests. There is no need to put every internal library or infrastructure detail into a product-level scope diagram if they do not change testing decisions.

~~~mermaid
flowchart TB
    subgraph SUT["SUT — Booking Platform"]
        CH["Web / Mobile / Public API"]
        subgraph APP["Application Layer"]
            AUTH["Session and Permission Handling"]
            BOOK["Booking Management"]
            SLOT["Time Slot Check"]
        end
        subgraph DATA["Data Layer"]
            DB[("Bookings and Customers")]
            CACHE[("Time Slot Cache")]
        end
        WORK["Workers and Schedulers"]
        CH --> AUTH
        AUTH --> BOOK
        BOOK --> SLOT
        BOOK <--> DB
        SLOT <--> CACHE
        WORK <--> DB
    end
    IDP["External Identity"] <-->|"Token / claim"| AUTH
    PAY["External Payment"] <-->|"Payment API / callback"| BOOK
    NOTIFY["External Notification"] <-->|"Message API"| WORK
~~~

### 3.4. Mark Trust and Data Boundaries

Trust boundaries typically appear when data moves from a user device to the backend, from the internal network to a provider, between tenants, or between test and production environments. At each boundary, identify:

- Who is allowed to send data and how is identity verified?
- Where is data validated, filtered, encrypted, or transformed?
- Does any personal data, payment information, or secret pass through?
- Which components are permitted to read or write the data?
- Could any logs or traces inadvertently contain sensitive data?

These questions help bring security and privacy controls into the appropriate scope. Testing should use synthetic or de-identified data, with the minimum necessary access permissions.

## 4. Classifying Components by Scope and Responsibility

Do not simply mark a component as "in" or "out" of scope. In practice, an external component may require contract testing, a shared platform may require configuration validation, and a legacy system may only be testable through supported interaction flows.

Four categories can be used:

| Classification | Meaning | Handling in strategy |
| --- | --- | --- |
| Directly in scope | The team owns or has sufficient control to test the component's behavior | Test logic, state, data, errors, and relevant quality attributes |
| In scope via interface | A component managed outside the team, but the SUT's interaction with it is critical | Test contracts, client configuration, timeouts, retries, error handling, and observable results |
| Simulated dependency | A dependency replaced by a stub, fake, or sandbox at certain test levels | Clearly state what is simulated, assumed behaviors, and risks needing validation in another environment |
| Out of scope for the cycle | Not validated in the current testing objective or schedule | State rationale, impact, risk owner, and alternative validation if needed |

"Out of scope" does not mean the component is unimportant. If an important dependency has not been tested, the report must clearly state evidence limits and residual risks so release decision-makers understand accurately.

### 4.1. Component and Responsibility Matrix

Each component should have a minimal record containing role, owning team, interaction boundary, verification approach, and evidence. Example:

| Component | Role | Assumed owner | Validation scope | Evidence |
| --- | --- | --- | --- | --- |
| Web / Mobile | Capture user actions and display status | User Channel Team | User flows, client-side validation, error display, and access permissions | UI results, screenshots, related requests/responses |
| API / Backend | Orchestrate business logic and provide contracts | Product Platform Team | Business rules, schemas, authentication, authorization, and error codes | API tests, logs, traces, and business state |
| Appointment Service | Create, reschedule, cancel, and transition booking states | Booking Team | Booking rules, time slot conflicts, consistency, and idempotency | Record state, events, and API results |
| Database | Store booking state | Data Team or Service Team | Constraints, migrations, transactions, and permission-based access | Authorized data checks, migration report |
| Payment Gateway | Process external transactions | Payment Provider | Service call contract, callbacks, timeouts, and status reconciliation | Sandbox results, sanitized callback logs |
| Notification Service | Send email or SMS | Notification Platform Team / Provider | Content, dispatch conditions, retries, and delivery failure handling | Events, delivery status, and correlation info |
| Deployment Platform | Provide runtime environment | Operations / Infrastructure Team | Configuration, permissions, connectivity, health checks, and observability | Deployment record, secret-masked configuration, metrics |

Team names in the table are examples only. When building an actual matrix, replace them with confirmed owners within your organization. If responsibility is shared, clearly separate who owns source code, who manages the environment, who owns data, and who handles incidents.

### 4.2. Defining Responsibilities at Integration Points

For each API or event, identify the contract provider and consumer:

- **Provider:** publishes schemas, field semantics, compatibility rules, error codes, and operational commitments.
- **Consumer:** sends contract-compliant data, validates responses, handles timeouts and errors, and ensures safe retries.
- **Business flow owner:** defines expected end-to-end outcomes and handling when one party is unavailable.
- **Operations team:** provides monitoring, alerting, access permissions, and incident response procedures within its scope of responsibility.

An integration point can have multiple owners. Record the person or team ultimately accountable for each decision so defects are not bounced back and forth between teams.

## 5. Turning Boundaries into a Test Plan

After classifying components, choose test levels based on behavior and risk. A component may appear at multiple levels, but each level needs its own objective and oracle.

| Level | Common boundary | Validation question |
| --- | --- | --- |
| Unit / Component | A function, module, or isolated service | Are internal rules and state correct for given inputs? |
| Contract | Boundary between provider and consumer | Do both parties share the same understanding of schemas, semantics, error codes, and versions? |
| Integration | A group of internal components or a dependency | Is data and state passed, stored, and processed properly between components? |
| System / End-to-end | The entire SUT across a business journey | Does the user achieve the expected outcome across the SUT's components? |
| Acceptance | Boundary between the product and user/business needs | Does the product meet acceptance criteria in a realistic usage context? |

Not every component needs its own end-to-end test. Place tests close to the boundary where the behavior can be validated most clearly. End-to-end testing should focus on high-value journeys and interactions that lower layers cannot fully prove.

### 5.1. Example: Booking Flow with Payment

Suppose a user selects a time slot, creates a booking, pays, and receives a notification. The system scope is the booking platform; the identity provider, payment gateway, and email/SMS service lie outside the product team's direct management.

A testing slice can be defined as follows:

| Situation | Directly involved components | Part within product team responsibility | Required evidence |
| --- | --- | --- | --- |
| Logged-in user books an available slot | Web, API, appointment service, database, identity | Validate token, permissions, slot availability rules, and booking status | UI/API results and booking status |
| Two users select the same time slot | API, appointment service, database | Enforce anti-double-booking rules and conflict handling | One successful result, the other rejected according to rules |
| Payment accepted | Appointment service, payment adapter, payment gateway | Send contract-compliant request, link transaction, and update status | Transaction reference ID, callback, and final status |
| Payment timeout | Payment adapter, appointment service | Maintain appropriate undetermined state, reconcile, and avoid duplicate transactions | Logs/traces by correlation ID and post-reconciliation status |
| Email provider temporarily fails | Worker, queue, notification adapter | Retry according to policy, log error, and preserve booking state | Event status, retry count, and final delivery result |

In this example, the product team does not validate the payment provider's internal algorithms or email infrastructure. The team validates how the product uses the contract, responds to outcomes, and preserves business state. If provider reliability must be verified, that is a separate activity using SLA data, operational reports, or provider-supplied evidence.

### 5.2. Placing Oracles on the Right Side of the Boundary

An assertion must check what the component is responsible for. For example, the consumer is responsible for sending the right request and handling the response; the consumer cannot prove the provider's internals recorded the transaction without a reliable response or reconciliation evidence.

For each boundary, determine:

1. Data sent and contract version.
2. Expected outcome per the contract.
3. State observable by the caller.
4. Additional evidence needed from the provider or monitoring systems.
5. Conclusion limits when the system on the other side cannot be accessed.

This avoids over-claiming. For instance, a successful HTTP response only proves the request was accepted under the contract at that point; it does not necessarily prove an asynchronous task has completed.

## 6. Environment, Data, and Configuration Are Also in Scope

Testing boundaries do not cover application code alone. Environment and data can alter results, so define them clearly:

- **Environment:** local, integration, staging, sandbox, or production-like; note significant differences from production.
- **Configuration:** feature flags, endpoints, timeouts, retry policies, resource limits, and schema versions.
- **Identity and permissions:** test accounts, roles, service-to-service permissions, and how permissions are granted/revoked.
- **Data:** data generation sources, initial state, isolation, sensitive data, and cleanup methods.
- **Dependencies:** external service versions, sandbox or stub, availability status, and quota limits.
- **Observability:** logs, metrics, traces, correlation IDs, and access to evidence.

A test result is reproducible only if artifact, configuration, and data details are sufficiently clear. Do not put real secrets or tokens in documents, logs, or screenshots; record only configuration names or safe references.

## 7. Managing Scope Changes and Common Risks

Scope must be reviewed when architecture, requirements, contracts, or ownership change. A new service, a new event, or migrating data to another provider can create new testing boundaries even if the user interface does not change.

Common mistakes include:

| Scoping mistake | Consequence | Remedy |
| --- | --- | --- |
| Drawing only components written directly by the team | Missing dependencies with major behavioral impact | Add external systems and contracts along the business path |
| Lumping every component into one SUT | Hard to determine oracles, owners, and defect root causes | Split scope by test level and interaction boundary |
| Writing "out of scope" without rationale | Risks are hidden and no one takes ownership | Record impact, risk owner, and alternative evidence |
| Mistaking mocks for real integration | Passing results create false confidence | Clearly state simulated behavior and required follow-up tests |
| Not identifying contract owners | Integration defects bounce back and forth between teams | Assign provider, consumer, and business flow owners |
| Not updating diagrams when architecture changes | Test suites no longer reflect the product | Tie scope reviews to architecture change and release processes |
| Ignoring environment and data | Defects are hard to reproduce or results are unrepresentative | Version-control configuration, data, and execution conditions |

When a change occurs, assess impact along the chain: changed component → affected contracts → related business journeys → scenarios and data needing updates → evidence to collect. This traceability enables controlled scope adjustments rather than expanding the entire test suite after every minor change.

## 8. Test Scope Statement Template

A short, structured statement helps stakeholders align before execution. You can use the following template and fill in product details:

~~~text
Validation objective:
Business journey / capability:

SUT:
Components directly in scope:
API / event / data boundaries to validate:

External dependencies:
Dependency validation approach (contract / stub / sandbox / live):
Components out of scope:
Rationale and residual risks:

Component owner:
Contract owner:
Environment and data owner:

Environment and version:
Test data and cleanup approach:
Acceptance criteria / quality gate:
Evidence to retain:
Conditions for revisiting scope:
~~~

This statement should be agreed upon by the product owner, QA, architecture, development, and operations when they share responsibility for outcomes. If a component has no clear owner, record this as an accountability gap before relying on that component as a release condition.

## 9. Checklist Before Finalizing Boundaries

- [ ] User goals and business journeys to validate are concretely described.
- [ ] The SUT is defined for each test level.
- [ ] The context diagram includes actors, internal systems, external dependencies, and primary interaction flows.
- [ ] Internal components are decomposed enough to define responsibilities and oracles.
- [ ] Technical, trust, and organizational boundaries have been reviewed.
- [ ] Each component has an appropriate owner for source code, contracts, data, or operations.
- [ ] External dependencies have a clear validation approach and recorded evidence limits.
- [ ] Out-of-scope components have rationale, impact, and a risk owner.
- [ ] Environment, configuration, data, and test identities are defined.
- [ ] Scenarios are linked to components, integration points, and acceptance criteria.
- [ ] Mechanisms exist to collect logs, metrics, traces, and results to reproduce defects.
- [ ] Conditions exist to re-review scope when requirements or architecture change.

Once these steps are complete, the team can clearly explain which system is being validated, which interactions are tested, who is responsible for each boundary, and what remains as unproven risk. That is the foundation for a validation testing strategy with realistic, traceable scope that supports release decisions.
