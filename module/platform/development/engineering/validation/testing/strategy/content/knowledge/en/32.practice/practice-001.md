# Analyzing Context and Defining Quality Objectives for a Product

In the `VALIDATION_TESTING_STRATEGY` testing strategy, a test plan only has value when it protects the right things that matter to the product and its users. Before choosing test levels, tools, environments, or the number of test cases, the team needs to understand who the product is built for, what problem it solves, under what conditions it operates, what constraints it faces, and what will be considered satisfactory quality.

This practice guides how to **analyze context and define quality objectives for a product**. Learners will gather information from stakeholders, describe users and critical journeys, identify risks, examine environments and constraints, select important quality attributes, translate expectations into measurable objectives, and link each objective with test evidence. The output is a product context profile and a set of quality objectives that can serve as the foundation for a testing strategy.

This is a decision-oriented practice. Do not start by writing a large number of test cases. Start from the question: **what does the product need to do well, under what circumstances, for whom, and what evidence is sufficient to prove it?**

## 1. Learning Objectives and Deliverables to Complete

After this practice, learners can:

- Describe product context, business goals, and user groups.
- Identify critical business journeys and related systems.
- Gather and classify quality requirements and expectations from stakeholders.
- Identify risks by user, data, transaction, operation, and dependency.
- Analyze limitations in technology, environment, legal/compliance, time, and budget.
- Select quality attributes suited to the context instead of applying a generic list to every product.
- Write specific quality objectives with metrics, conditions, scope, and acceptance criteria.
- Identify evidence, testing methods, and owners for each objective.
- Present assumptions, information gaps, and decisions that need confirmation.

By the end of the lesson, at least the following deliverables must be produced:

| Deliverable | Content |
|---|---|
| Product context brief | Product, goals, users, scope, related systems, and operating conditions |
| Stakeholder and user map | Stakeholder groups, needs, influence levels, and responsibilities |
| Critical journey map | Key journeys, touchpoints, and consequences of failure |
| Constraint and assumption log | Constraints, assumptions, dependencies, and unclear information |
| Preliminary risk register | Risk scenarios, impact, likelihood, and existing controls |
| Quality objective set | Quality objectives with metrics and acceptance criteria |
| Evidence and test mapping | Evidence, testing methods, environments, and owners |
| Review decision | Agreed points, points needing confirmation, and residual risks |

## 2. Practice Context

This practice can be carried out with a real product your team is developing or by using the ongoing case study below. If using a real product, replace illustrative data with information approved for sharing; do not include secrets, personal data, or sensitive internal information in learning materials.

### Case study: online ordering platform

A retail business wants to develop an online ordering platform consisting of a website and a mobile application. Users can search for products, manage their cart, place orders, make payments, track deliveries, and request support. Operations staff manage the catalog, inventory, orders, and refunds through an internal interface.

Main components:

- Web frontend and mobile application.
- Identity service for login and authorization.
- Catalog/search service for products and search.
- Cart/order service for carts and orders.
- Payment adapter connecting to a payment provider.
- Inventory service for synchronizing stock.
- Notification service for sending emails or app notifications.
- Database, cache, and message broker.
- Operations dashboard and reporting system.

### Business context

- The product serves customers across multiple regions and experiences sharp traffic spikes during promotional campaigns.
- The business wants to increase order completion rates and reduce payment-related support requests.
- Customers expect to view accurate order statuses and receive timely notifications.
- Staff need to process, cancel, and refund orders without causing data discrepancies.
- Some functions depend on partner systems that have their own rate limits and availability schedules.

### Initial assumptions for practice

The following figures are for exercise purposes only and are not technical commitments for every product:

- The initial target is to support 20,000 daily active users.
- Peak traffic is expected to reach 4 times the average level during certain campaigns.
- The system needs to handle payment transactions and manage order data.
- The development team can deploy multiple times per month.
- Staging uses synthetic data and some partner sandboxes.
- The product has a responsive website and applications on two major mobile platforms.

When applying this to a real product, replace these assumptions with actual data or clearly mark them as unconfirmed. Never turn assumed figures into committed targets without approval from an authorized person.

## 3. Preparing the Context Analysis Session

An effective analysis session needs people who understand the business, technology, operations, and users. If QA guesses on its own, many important requirements will be missed.

### Participants

Depending on scale, you may invite:

- Product Owner or business owner: goals, scope, priorities, and success criteria.
- User representative or customer support: real needs, pain points, and expectations.
- Business analyst: processes, business rules, and exceptions.
- Engineering lead/architect: architecture, integrations, technical limits, and changeability.
- QA/Test lead: testing risks, evidence, coverage, and testability.
- Operations/SRE: operations, monitoring, availability, backup, and recovery.
- Security/Privacy: data, identity, access rights, and protection requirements.
- Data/Analytics: data sources, data quality, and metric definitions.
- Procurement/Legal/Compliance when the product has relevant contractual or regulatory obligations.

Not everyone needs to attend every session. Choose people suited to the decisions to be made and record who participated so you know which perspectives are missing.

### Documents to prepare

- Approved product brief, roadmap, or business goals.
- Existing user stories, use cases, process flows, and acceptance criteria.
- System architecture, integration diagrams, and data flows if available.
- Traffic metrics, incidents, support tickets, and user behavior data.
- SLOs/SLAs, partner contracts, and compliance requirements.
- Release plan, environments, tools, and resource constraints.
- Defect backlog, test reports, and lessons learned from previous releases.

If a document does not exist yet, record it as a gap. Do not stall the entire practice; proceed with marked assumptions and create questions that need verification.

### Working principles

1. Distinguish facts, opinions, assumptions, and decisions.
2. Ask "why" to understand the underlying need rather than writing down a proposed solution verbatim.
3. Clearly record the scope and applicable conditions of each statement.
4. Avoid words like "fast", "secure", "easy to use", or "stable" unless how they are measured is defined.
5. Do not commit to targets beyond your control or without evidence.
6. Record who needs to confirm and the due date for open questions.

## 4. Step 1 — Describe the Product and Business Goals

Before discussing tests, clarify what problem the product exists to solve and how success is measured.

### Discovery questions

- Which user groups is the product for?
- What is the current problem of the users or the business?
- What value does the product create, and how does it differ from the current approach?
- Which capabilities are mandatory in the first version?
- Which business metrics measure success?
- Are there fixed launch milestones, peak seasons, or contractual commitments?
- What would cause the business to stop or change the product direction?

### Writing a product statement

You can use the structure:

> [Product name] helps [user group] accomplish [need/task] by [core capability], in order to achieve [business or user outcome].

Example:

> The online ordering platform helps customers search for, purchase, and track products on web or mobile, in order to increase order completion rates and reduce manual processing effort for operations staff.

### Distinguishing outcome from output

- **Output:** what the team builds, such as a checkout page, payment API, or dashboard.
- **Outcome:** the result achieved, such as increased successful payment rates, accurately processed orders, or reduced support handling time.

Quality objectives must support outcomes. Having a checkout page does not prove checkout is easy to use; having a payment API does not prove transactions are processed accurately under timeout conditions.

### Short exercise

Write a product statement of no more than three sentences. Then list three key outcomes and a preliminary way to measure them. If an outcome lacks a baseline yet, record who will provide or collect the data.

## 5. Step 2 — Identify Stakeholders and User Groups

Quality is viewed differently from different roles. Customers care about completing transactions; operations staff care about accurate data and efficient workflows; security cares about access control and data protection; SRE cares about observability and recovery.

### Building a stakeholder map

| Stakeholder | Needs/expectations | Influence level | Questions to confirm |
|---|---|---|---|
| Customers | Easy search and purchase, accurate status | High | Which flows are most critical? What behaviors cause cart abandonment? |
| Operations staff | Accurate order and inventory management | High | How do exception and refund processes work? |
| Product/business | Increase conversion and revenue | High | What are the success metrics and acceptance thresholds? |
| Engineering | Maintainable and integratable system | High | What are the architecture, API, and dependency limits? |
| Operations/SRE | Observable and recoverable service | High | What are the existing SLOs, on-call setup, RTO/RPO, and runbooks? |
| Security/Privacy | Identity and data protection | High | Which data is sensitive? Which obligations are mandatory? |
| Payment/shipping partners | Integration per contract and quota | Medium to high | How do SLAs, timeouts, retries, and sandbox differ from production? |

Influence level is not just job title. A small user group that holds decision-making authority or bears severe consequences can have high influence.

### Distinguishing user segments

Do not lump all users into "customers." You can segment by:

- New users and returning users.
- Guest buyers and account holders.
- Accessibility users or users on low-spec devices.
- Operations staff, administrators, and support agents.
- Users across different regions, languages, or time zones.
- Automated integrations acting on behalf of users.

### Turning needs into quality questions

Examples:

- Customer: "I need to know if my payment succeeded." → transaction state must be consistent, observable, and never produce false confirmations.
- Staff: "I need to find orders quickly." → search must meet agreed response time and accuracy criteria.
- SRE: "I need to know which service is failing." → requires health signals, logs, traces, and alerts with owners.
- Security: "Only authorized people may view order details." → requires authentication, authorization, and unauthorized access checks.

## 6. Step 3 — Map Journeys and Identify Critical Flows

User journeys reveal sequential steps, dependencies, and points where a failure can destroy the value of the entire flow.

### Identifying critical journeys

For the ordering platform, journeys may include:

1. Discovery: open the app, search, filter, and view product details.
2. Selection: add to cart, change quantities, and apply promotions.
3. Checkout: enter address, choose shipping, and confirm order.
4. Payment: redirect to provider, receive result, and handle webhook.
5. Tracking: view order status and receive notifications.
6. After-sales: cancel, return/exchange, or request a refund.
7. Operations: staff look up orders, handle exceptions, and reconcile.

### Main flow diagram

~~~text
Customer
    |
    v
Search product --> Cart --> Checkout
                               |
                               v
                     Create pending-payment order
                               |
                               v
                        Payment Provider
                               |
                        Result / Webhook
                               |
                               v
                         Update order
                               |
                               v
                    Notify and track order
                               |
                               v
                    Delivery / After-sales
~~~

### Identifying critical failure points

For each step, ask:

- If this step fails, can the user continue?
- Can it be retried safely?
- Is there a risk of creating duplicate transactions or data?
- Can state become out of sync between two systems?
- Does the user know what happened?
- Can staff detect and resolve the exception?
- Is there a way to recover without losing data?

A bug in viewing a product image may degrade the experience; a bug in payment confirmation can cause duplicate charges or a customer paying without receiving an order. Because consequences differ, quality objectives and test priorities also differ.

### Marking critical flows

Mark critical journeys based on business value, frequency, impact of failure, obligations, and recoverability. Do not pick only the flows that are frequently demoed; ask about low-frequency flows with high consequences such as refunds, account deletion, or data recovery.

## 7. Step 4 — Analyze Systems, Data, and Dependencies

A product does not operate in isolation. A quality objective must consider components and dependencies that can affect the outcome.

### Creating a context diagram

Identify:

- Clients: web, mobile, devices, or API-calling systems.
- Backend services and responsibility boundaries.
- Databases, caches, queues, search engines, and storage.
- Identity provider, payment gateway, shipping provider, and external services.
- CI/CD, monitoring, logging, and operational tools.
- Data flows between components and where sensitive data is stored.

### Integration questions

- Which APIs are synchronous, and which are asynchronous?
- How are timeouts, retries, idempotency, and rate limits handled?
- Does the provider offer a sandbox? How does the sandbox differ from production?
- How does the system behave when a dependency is slow, failing, or unresponsive?
- Are there contract/schema versions and a change process?
- Who is responsible when an error occurs at the boundary between two systems?

### Data questions

- Which data is personal, financial, or sensitive?
- What is the source of truth for each attribute?
- Are there requirements for consistency, retention, deletion, or reconciliation?
- How are migrations and rollbacks performed?
- Do tests use synthetic, anonymized, or approved real data?
- Is there a risk of test data being shared across test runs?

### Example dependency map

| Component | Dependencies | Quality risks |
|---|---|---|
| Checkout | Catalog, inventory, shipping | Inconsistent price/stock/shipping cost |
| Order service | Database, payment adapter, broker | Lost or duplicate order state, out-of-order events |
| Payment adapter | Provider API/webhook | Timeouts, retries, delayed or duplicate callbacks |
| Notification | Email/push provider | Delayed or duplicate notifications |
| Admin portal | Identity, order API | Wrong staff permissions or mistaken actions |
| Reporting | Database replica/data pipeline | Delayed reports or mismatched figures |

## 8. Step 5 — Identify Constraints and Assumptions

Constraints define what is limited; assumptions are what the team temporarily treats as true to continue analysis. Both affect quality objectives.

### Constraint categories

| Category | Example questions |
|---|---|
| Time | Is there a fixed launch date? Are there peak seasons? |
| Budget | Are there limits on cloud, licenses, devices, or external services? |
| Technology | Which runtimes, databases, browsers, or platforms must be supported? |
| Organization | How many teams, time zones, on-call staff, and specialists exist? |
| Infrastructure | Is there a production-like staging environment? Can ephemeral environments be created? |
| Data | Can real data be used? Are there residency or retention requirements? |
| Legal/contractual | Are there data protection, accessibility, or SLA obligations? |
| Operations | Are RTO/RPO, maintenance windows, on-call, and rollback already in place? |

### Recording assumptions

Examples:

- "The provider sandbox behaves like production regarding webhook retries." This is an assumption to verify, not a fact.
- "Peak traffic is four times the average." Must be checked against analytics or forecasts.
- "Database migrations can be rolled back." Must be proven through design and rehearsal.
- "The app only supports the two latest browser versions." Must be confirmed and published by Product/Support.

### Managing open questions

Each question should include:

- What needs to be verified.
- Impact if the answer differs from the assumption.
- Person or group providing the information.
- Date when the answer is needed.
- How to proceed if it cannot be verified in time.

Do not hide gaps by picking an arbitrary default value. If peak traffic is unknown, the load objective should state "pending forecast confirmation" and include an action to collect the data.

## 9. Step 6 — Identify Context-Specific Risks

Risks help determine which quality attributes need priority and what level of evidence is required.

### Risk statement structure

You can use the template:

> Due to [condition/cause], there is a likelihood of [undesired event], leading to [consequence for users, data, service, or objectives].

Examples:

- Due to the payment provider potentially sending duplicate webhooks after a timeout, a transaction may be processed multiple times, leading to inconsistent payment or order status.
- Due to inventory being updated asynchronously, multiple customers may buy the same product when stock is low, leading to overselling and order cancellations.
- Due to the admin portal supporting multiple roles, permission checks may not be enforced completely, leading to staff accessing or modifying out-of-scope data.
- Due to staging using small datasets and low traffic, testing may fail to detect bottlenecks during promotional campaigns, leading to timeouts and reduced checkout rates.

### Assessing likelihood and impact

Likelihood can be based on frequency, trigger conditions, exposure, and history. Impact can consider the number of users, transactions, data, downtime, cost, obligations, and reputation.

| Risk | Preliminary likelihood | Preliminary impact | Why it matters |
|---|---|---|---|
| Duplicate payment | Medium | Very high | Affects money and order state |
| Slow search under high load | High during campaigns | High | Causes users to abandon the purchase flow |
| Staff viewing orders outside their permissions | Low to medium | Very high | Involves data and privacy |
| Delayed email notification | Medium | Medium | Affects experience; status can still be viewed in the app |
| Delayed report updates | Medium | Low to medium | Affects operational decisions but does not directly block transactions |

This is an initial assessment for practice. For a real product, evidence and classification criteria agreed upon by the organization are required. Never conclude a risk is low just because no incident has happened yet.

### Prioritizing risks

Place risks with severe consequences, involving money/data/safety/compliance or critical flows, into the group requiring clear quality objectives and pre-release evidence. Lower risks may still require periodic testing or monitoring.

## 10. Step 7 — Select Appropriate Quality Attributes

There are many software quality classification models. A model such as ISO/IEC 25010 can serve as a reference for quality characteristics, but a team should not mark every characteristic as high priority for every product. Choose based on context, risks, and user expectations.

### Functional suitability

Does the product provide the required functions with accurate and complete results?

Example: orders are created properly; totals, taxes, discounts, and shipping fees are calculated accurately; refunds update status correctly.

### Performance efficiency

Are response time, throughput, and resource usage suitable for expected load?

Example: search and checkout meet target latency at peak load; queues do not grow uncontrollably.

### Compatibility

Does the product operate correctly when interacting with supported browsers, devices, runtimes, APIs, or other systems?

Example: the web app works on published browsers; the order service is compatible with agreed schemas and provider versions.

### Usability and accessibility

Can users complete tasks clearly, with few errors, and in alignment with accessibility needs?

Example: customers can recognize payment errors and know how to proceed; forms support keyboards and assistive technologies according to chosen criteria.

### Reliability

Does the product operate stably, tolerate faults, recover, and maintain integrity under expected conditions?

Example: retries do not create duplicate transactions; services recover after connection drops; backups can be restored within agreed limits.

### Security

Does the product appropriately protect confidentiality, integrity, authentication, authorization, and auditability?

Example: users cannot view other users' orders; expired tokens are rejected; secrets never appear in logs.

### Maintainability

Can the team understand, test, modify, and extend the product with reasonable risk?

Example: modules have clear boundaries; automated tests are reliable; schema changes have migrations and compatibility checks.

### Portability

Can the product be deployed or operated across supported environments with acceptable effort and risk?

Example: images can run on the target container environment; configuration is separated from artifacts; test environments can be provisioned from manifests.

### Operational readiness

This is an additional practical perspective that is often critical: can the team monitor, support, deploy, roll back, and recover the product?

Example: dashboards and alerts are tested; runbooks have owners; releases have artifact traceability; on-call staff know how to handle incidents.

## 11. Step 8 — Turn Expectations into Measurable Quality Objectives

Words like "fast", "stable", "secure", and "easy to use" are not enough to serve as test criteria. They must be turned into objectives with metrics, conditions, scope, and acceptance thresholds.

### Objective structure

A quality objective can include:

1. **Attribute:** the quality aspect to achieve.
2. **Target/scope:** service, flow, user group, or environment.
3. **Metric:** observable measurement or criterion.
4. **Conditions:** load, data, configuration, duration, and system state.
5. **Target level:** desired value or acceptance threshold.
6. **Evidence source:** test, metric, review, or rehearsal.
7. **Owner:** person who confirms and is accountable.

### Sentence template

> Under [conditions/scope], [target] must achieve [metric/behavior] at [threshold], verified by [method/evidence] before [milestone], confirmed by [owner].

### Conversion examples

| Vague expectation | Verifiable objective |
|---|---|
| Website must be fast | At a load of 500 concurrent checkout sessions over 15 minutes, the checkout API p95 response time does not exceed the agreed threshold and the error rate stays below target |
| Payments must be accurate | With the same idempotency key and same transaction, retries or duplicate webhooks do not create duplicate charges; final order and payment states reconcile cleanly |
| Data must be secure | Unauthorized users cannot read or modify another tenant's orders in the authorization test suite; denied access attempts are logged per policy |
| System must be stable | When a dependency times out, the service applies bounded retry/backoff, avoids infinite retry loops, and recovers per defined criteria |
| Easy to use | Representative participants complete the checkout task meeting agreed completion and interaction-error criteria in usability testing |
| Easy to operate | The on-call team can identify the running version, detect payment/order mismatches, and execute the runbook in a rehearsal drill |

Numeric thresholds must be confirmed with data, SLOs, business requirements, and infrastructure capacity. Do not copy a common value from the internet as a criterion for every system.

## 12. Selecting Quality Objectives by Priority

A product may have many quality attributes, but you cannot invest equally in all of them in every release.

### Ranking by context

You can use three tiers:

- **Critical:** if unmet, the product cannot be released or violates a mandatory requirement.
- **High:** significantly affects users, business, or operations; requires strong pre-release evidence.
- **Normal/Monitor:** needs tracking or improvement along the roadmap; may have a workaround and acceptable risk.

Priority levels must have criteria and a confirming owner. Do not let a "Normal" label hide security, data, or contractual risks.

### Attribute–context matrix

| Attribute | Actor/context | Illustrative priority | Rationale |
|---|---|---|---|
| Functional suitability | Pricing, order placement, payment, refund | Critical | Incorrect results can cause direct losses |
| Reliability | Webhooks, retries, state sync, recovery | Critical/High | Mismatched states and duplicate transactions are hard to remediate |
| Security | Login, authorization, order data | Critical | Data and access control risks |
| Performance | Search, checkout during campaigns | High | Affects conversion and serviceability |
| Compatibility | Browsers, mobile OS, and partner APIs | High | Diverse users and integrated systems |
| Usability/accessibility | Search, checkout form, error messages | High | Affects task completion and accessibility |
| Maintainability | Price, promotion, and integration changes | High/Normal | Impacts speed and risk of change |
| Operational readiness | Monitoring, rollback, runbook, traceability | High | Needed to detect and handle post-release incidents |

### Balancing across attributes

Objectives can conflict. For example:

- Encryption and security checks can increase latency.
- Caching improves performance but introduces consistency challenges.
- Retries improve success rates but can create extra load or duplicate transactions if not idempotent.
- Detailed logging aids investigation but can increase cost and data risk.
- Testing many browsers increases coverage but increases time and cost.

Record trade-offs and the authorized decision-maker. Never optimize one metric by silently degrading another important attribute.

## 13. Step 9 — Link Quality Objectives to Testing Methods

An objective only has value when there is an appropriate way to collect evidence. A single metric may require multiple methods: automated tests, manual checks, analysis, rehearsals, or operational data.

### Objective–evidence matrix

| Quality objective | Evidence/method | Appropriate test level |
|---|---|---|
| Pricing calculation accuracy | Boundary value unit tests, API tests, result reconciliation | Unit, component, API |
| No duplicate payment processing | Idempotency tests, duplicate webhooks, timeout/retry | Component, integration, contract |
| Correct authorization | Positive/negative authorization tests, security assessment | API, integration, security |
| Checkout load handling | Load/stress tests, latency/error/resource metrics | Performance/system |
| Browser/mobile compatibility | Browser/device matrix and exploratory tests | Compatibility/UI |
| Incident recovery | Fault injection, failover, backup/restore rehearsal | Resilience/operational |
| Operability | Alert tests, runbook exercise, release traceability check | Operational acceptance |
| Usability | Usability sessions, task completion, interaction errors, and feedback | User acceptance/exploratory |

### Choosing the right test level

Place checks at the lowest level possible that still proves the objective. Pricing rules should be thoroughly checked with unit tests; integration with the payment provider needs contract/integration tests; the checkout journey needs a few representative end-to-end tests. There is no need to test every combination through the UI if rules can be proven at lower layers and coordination confirmed at the integration layer.

### Defining test conditions

For each objective, record:

- Related build/artifact and version.
- Environment, configuration, and service dependencies.
- Input data and initial state.
- Load, concurrency, duration, and failure conditions.
- Tool/test suite and version.
- How results are collected and pass/fail criteria.
- Limitations or unverified aspects.

## 14. Step 10 — Define Baselines, SLIs/SLOs, and Acceptance Criteria

Not every quality objective requires an operational SLO, but for critical services, defining baselines and service indicators helps align expectations.

### Baseline

A baseline is the current value or reference data used for comparison. It can come from:

- The currently running version.
- A prototype or benchmark.
- Production data approved for use.
- A representative test environment.
- User evaluations or manual processes.

If no baseline exists yet, record how it will be collected, the timeline, and the owner. Never set a "50% improvement" goal without knowing the current value.

### SLIs and SLOs

- **SLI (Service Level Indicator):** a metric measuring service experience or behavior, such as request success rate, latency, or processing accuracy.
- **SLO (Service Level Objective):** an internal target for an SLI over a time window.
- **SLA (Service Level Agreement):** a contractual service commitment with customers or stakeholders.

Do not confuse internal SLOs with contractual SLAs. A testing objective can verify whether the system meets its expected SLO under defined load conditions, but short-term tests do not by themselves prove long-term SLO compliance in production.

### Writing acceptance criteria

Example for the checkout API:

- Scope: order creation and checkout confirmation endpoints.
- Conditions: 500 concurrent sessions, representative data, described performance environment.
- Metrics: p95 latency, error rate, throughput, and resource saturation.
- Criteria: meets thresholds agreed upon by Product/Engineering/SRE.
- Evidence: load test report, dashboard, and logs tied to the build.
- Limitations: peak load across a second region has not yet been tested.

Example for authorization:

- Scope: customers can only read orders belonging to their own account/tenant.
- Conditions: multiple users, multiple tenants, valid tokens, and expired tokens.
- Criteria: all cross-tenant access attempts are rejected and no data leaks in responses or logs.
- Evidence: negative API tests, security review, and audit logs.

## 15. Step 11 — Confirm Objectives with Stakeholders

QA should not unilaterally decide business objectives or risk thresholds. Objectives must be reviewed by people with appropriate knowledge and authority.

### Review questions

- Does the objective support a product outcome?
- Does the metric measure the right experience or risk to protect?
- Are the measurement conditions representative of real usage environments?
- Are thresholds grounded in baselines, forecasts, SLOs, or contracts?
- Can evidence be collected within the current time and budget?
- Who confirms the results and who is accountable if targets are missed?
- Are any important attributes missing?
- Are there trade-offs or residual risks that need recording?

### Recording decisions

For each objective, record its status:

- Proposed: newly suggested.
- Reviewed: examined by relevant groups.
- Approved: confirmed by an authorized person.
- Deferred: needs more data or further decision.
- Rejected: unsuitable, with rationale.

Do not treat a proposed objective as a mandatory release criterion until it is approved. If consensus is not reached, clearly record the disagreement and the person who must decide.

## 16. Step-by-Step Hands-On Exercises

This section can be run in a 2–4 hour workshop or split into multiple sessions. Duration depends on product complexity and data availability.

### Exercise A — Product context brief

**Task:** write a one-page product description.

1. State the problem the product solves.
2. Identify user groups and key stakeholders.
3. List 3–5 business/user outcomes.
4. Define the scope of the version or release being analyzed.
5. Record dependent systems and services.
6. Record key operating conditions.

**Completion criteria:** someone who did not attend the workshop can understand who the product is for, what it does, its scope, and how success is measured.

### Exercise B — Critical journey and risk discovery

**Task:** select at least three critical journeys, map their steps, and identify failure points.

For each journey, record:

- Trigger and actor.
- Main steps.
- Participating systems/dependencies.
- Expected result.
- Potential failure points.
- Consequences for users/business.
- Detection and recovery mechanisms.

**Completion criteria:** at least one clearly described risk for each critical journey, with associated evidence or questions to verify.

### Exercise C — Constraint and assumption log

**Task:** record at least five constraints or assumptions.

Categorize by time, budget, technology, data, security, infrastructure, vendor, and operations. Record the impact if an assumption is wrong, the confirming owner, and the due date.

**Completion criteria:** no critical assumption is presented as a confirmed fact.

### Exercise D — Selecting quality attributes

**Task:** select the 5–7 most important attributes for the release under analysis. You may use functional suitability, performance, compatibility, usability/accessibility, reliability, security, maintainability, portability, and operational readiness.

For each attribute, state:

- Why is it important in this context?
- Which risks does it reduce?
- Who cares and who confirms?
- What is the consequence if it is not met?

**Completion criteria:** each attribute has a rationale tied to users, outcomes, risks, or obligations; none are chosen merely because they appear on a template list.

### Exercise E — Writing measurable objectives

**Task:** write at least one quality objective for each prioritized attribute.

Each objective needs a target, metric/behavior, conditions, threshold, evidence, owner, and confirmation milestone. If no threshold exists yet, record the baseline to be collected and the approver.

**Completion criteria:** another person can design verification checks and determine pass/fail without guessing the meaning of terms.

### Exercise F — Building an evidence/test map

**Task:** map each objective to appropriate unit, component, API, integration, contract, end-to-end, performance, security, usability, or operational exercises.

Record environments, data, tools, versions, and limitations. Do not use a single test type for all objectives.

**Completion criteria:** every important objective has at least one evidence method; objectives without a verification method are marked as gaps to address.

## 17. Sample Solution for the E-Commerce Case Study

The following is an illustrative example showing how to connect context, risks, and quality objectives. Numeric thresholds are assumed values to illustrate structure; in real applications, they must be confirmed with Product, Engineering, SRE, and stakeholders.

### Sample product context brief

| Field | Sample content |
|---|---|
| Product | Web and mobile online ordering platform |
| Primary users | Shoppers, operations staff, administrators |
| Outcomes | Increase order completion rate, reduce erroneous transactions, and reduce manual support |
| Critical journeys | Product search, checkout, payment, order tracking, refund |
| Dependencies | Payment provider, inventory, shipping, identity, notification |
| Conditions | Promotional peaks, multiple browsers/mobile platforms, asynchronous webhooks |
| Constraints | Cloud budget, sandbox quota, release deadline, test data |
| Gaps | Peak load forecast and long-term webhook behavior unverified |

### Preliminary risk register

| ID | Short risk statement | Impact | Control direction |
|---|---|---|---|
| R-01 | Duplicate webhooks may process payment multiple times | Wrong transactions, reconciliation, and support burden | Idempotency, duplicate tests, reconciliation |
| R-02 | Delayed inventory updates may cause overselling | Order cancellations, poor experience | Concurrency tests, reservation rules, monitoring |
| R-03 | Slow checkout during traffic spikes | Cart abandonment, lower conversion | Load tests, capacity planning, queue/latency alerts |
| R-04 | Incorrect admin permissions may expose data | Privacy violations | Authorization tests, security review, audit |
| R-05 | Provider outage may leave transactions in an unknown state | Hanging orders and manual handling | Timeout policy, status reconciliation, runbook |

### Sample quality objective set

| ID | Attribute | Illustrative objective | Evidence |
|---|---|---|---|
| Q-01 | Functional suitability | Checkout totals must match pricing, tax, discount, and shipping rules on a defined boundary dataset | Unit, API, integration tests |
| Q-02 | Reliability | Retries with the same idempotency key and duplicate webhooks do not create duplicate charges | Component, contract, integration tests |
| Q-03 | Performance | Checkout API achieves p95 below the approved threshold at representative load and defined duration | Load tests, metric reports |
| Q-04 | Security | Customers cannot read/modify orders belonging to another account; unauthorized access leaks no data | Authorization tests, security assessment |
| Q-05 | Compatibility | Critical journeys work on browsers and mobile OSes in the confirmed support matrix | Browser/device matrix |
| Q-06 | Usability/accessibility | Representative users complete checkout meeting agreed task success and accessibility criteria | Usability sessions, accessibility checks |
| Q-07 | Operational readiness | On-call staff detect payment/order mismatches and execute the runbook in a drill | Alert tests, runbook exercise |

### Notes on the objective set

- Q-01 and Q-02 protect transaction correctness, so they require evidence at lower and integration levels.
- Q-03 requires clear load conditions; you cannot conclude from a single short run or a single machine.
- Q-04 may be a mandatory condition; it should not be replaced by a few UI tests.
- Q-05 depends on the browser/OS matrix confirmed by Product.
- Q-06 requires representative users and measurable criteria, not just subjective team assessment.
- Q-07 verifies operational capability, not merely that the code has logging.

## 18. Worksheet Template for Real Products

You can copy the template below into a workshop document or requirements management system.

```text
PRODUCT CONTEXT
Product / Release:
Product statement:
Business outcomes:
Primary user segments:
Stakeholders:
Critical journeys:
In-scope capabilities:
Out-of-scope capabilities:
Systems / integrations:
Operating conditions:

CONSTRAINTS AND ASSUMPTIONS
Constraint / assumption:
Category:
Evidence / source:
Impact if incorrect:
Owner to confirm:
Due date:
Status:

RISK
Risk ID:
Condition / cause:
Potential event:
Impact:
Likelihood:
Existing controls:
Evidence / uncertainty:
Risk owner:

QUALITY OBJECTIVE
Objective ID:
Quality attribute:
Scope / user journey:
Why it matters:
Metric / observable behavior:
Condition / workload / data:
Target / acceptance threshold:
Baseline / source:
Verification method:
Environment / tool / version:
Evidence artifact:
Owner / approver:
Release gate or review date:
Known limitation / residual risk:
```

## 19. Reviewing the Quality of the Objective Set Itself

Before using the objective set as the basis for a test strategy, check its clarity and feasibility.

### SMART as a review check

You can use SMART to check if an objective is:

- **Specific:** clearly states the target and behavior to achieve.
- **Measurable:** has an observable metric or evidence.
- **Achievable:** attainable under defined conditions and resources.
- **Relevant:** tied to outcomes, stakeholders, or risks.
- **Time-bound:** has a completion milestone or review date.

SMART is a review tool, not a replacement for technical analysis. A measurable objective that is unimportant should still not receive high priority.

### Review questions

- Does any objective merely repeat a functional requirement without identifying the quality to protect?
- Were any attributes important to data, transactions, or operations missed?
- Does any objective use thresholds without a source or approver?
- Are test conditions representative of how the product is used?
- Can evidence be collected before the decision milestone?
- Can the objective be tested repeatedly with consistent results?
- Does any objective conflict with another?
- Are there gaps that must be accepted, mitigated, or block release?

### Spotting poor objectives

| Poor objective | Problem | How to improve |
|---|---|---|
| System must be fast | No endpoint, load, or threshold | Specify flow, workload, latency percentile, and conditions |
| Good security | Does not identify assets or threats | Specify data, actors, permissions, and access scenarios |
| Must have zero bugs | Unrealistic and unscoped | Specify defect classes, severity levels, and release criteria |
| Test all browsers | No support matrix or prioritization | Confirm supported browsers/devices and critical journeys |
| Has monitoring | Does not prove who receives and acts on alerts | Specify metrics, thresholds, routing, owners, and runbooks |
| Easy to maintain | No signals or review criteria | Choose appropriate indicators such as change failure, test reliability, module coupling, or fix time |

## 20. Common Mistakes When Analyzing Context

**Starting with tools or test cases.** Teams pick Selenium, JMeter, or a framework before understanding the problem to solve. Identify outcomes, risks, and evidence first, then select tools.

**Asking only the Product Owner.** Product provides business goals but may not know operational, data, or security limits. Invite the appropriate specialist roles.

**Treating assumptions as facts.** Unverified traffic forecasts or sandbox behaviors can invalidate objectives. Record sources and confirming owners.

**Marking all quality attributes as high.** This strips objectives of prioritization and fails to reflect context. Select based on impact, risk, and obligations.

**Using common thresholds without justification.** A p95 latency suitable for one app may not fit another. Use baselines, forecasts, SLOs, and stakeholder agreements.

**Evaluating only from the end user's perspective.** Operations staff, integrated systems, and support teams also have quality needs. Look at the full lifecycle.

**Ignoring external dependencies.** Sandboxes may differ from production and providers may enforce request limits. Clearly state boundaries and uncontrollable parts.

**Confusing having tests with having evidence.** A test without proper assertions or run against the wrong artifact does not prove the objective. Link results to conditions and versions.

**Not assigning owners.** An objective without a confirming owner is hard to finalize or maintain. Assign owners for metrics, tests, and decisions.

**Failing to update when context changes.** Scale, users, integrations, and obligations can shift. Review objectives after incidents, architecture changes, or market expansion.

## 21. Practice Completion Checklist

### Product context

- [ ] Product statement and outcomes are clearly described.
- [ ] Release scope and core capabilities are defined.
- [ ] Stakeholders and user segments are mapped.
- [ ] Critical journeys and failure points are described.
- [ ] Systems, data, and dependencies are identified.

### Constraints and risks

- [ ] Time, budget, technology, data, and operational constraints are recorded.
- [ ] Assumptions and open questions are flagged.
- [ ] Risk statements contain condition, event, and consequence.
- [ ] Likelihood/impact have justification and owners.
- [ ] Mandatory obligations are separated from discretionary choices.

### Quality objectives

- [ ] Quality attributes are selected based on context.
- [ ] Each objective has scope, metric/behavior, and conditions.
- [ ] Thresholds have baselines or confirming sources.
- [ ] Objectives have evidence, owners, and deadlines.
- [ ] Trade-offs and limitations are recorded.

### Evidence and review

- [ ] Each important objective is mapped to appropriate test methods.
- [ ] Test levels and environments are chosen with rationale.
- [ ] Builds/versions, data, and configurations are traceable.
- [ ] Authorized stakeholders have reviewed the objectives.
- [ ] Gaps and residual risks have clear handling plans or decisions.

## 22. Self-Check Scenarios

**Scenario 1:** The Product Owner requests "checkout must be really fast" without numbers. The team needs to ask about users, load, journeys, baselines, and business expectations; then define endpoints, percentiles, workloads, environments, and approved thresholds.

**Scenario 2:** An application has few users but stores sensitive records. Performance should not be prioritized over security just because traffic is low. The impact of unauthorized access can be huge; appropriate security objectives and evidence are required.

**Scenario 3:** Payment sandbox passes all tests, but the provider does not guarantee production-equivalent behavior. The report must note limitations, add permitted contract/production-like verification, and monitor the dependency; do not conclude the integration is completely safe.

**Scenario 4:** The team has an objective of "no critical defects" without defining critical. Severity criteria, release scope, detection sources, and gate conditions must be agreed upon with stakeholders.

**Scenario 5:** Performance tests meet thresholds, but the environment only uses one instance while production runs across multiple regions. Clarify which component the objective tests, add topology/failover checks, or clearly state evidence limitations.

**Scenario 6:** A quality objective has no owner and no data source. It is not ready to serve as an acceptance criterion. Identify who provides the baseline, who approves thresholds, and who verifies results.

**Scenario 7:** After expanding to a new market, the product needs additional locales, time zones, and payment methods. The context has changed; update stakeholders, journeys, the risk register, and quality objectives rather than keeping the previous release's objective set.

When finishing this practice, ask yourself: **do the quality objectives stem from real context, are they expressed specifically enough to measure, do they have suitable evidence, and are they confirmed by accountable people?** If not, record the gaps and next actions instead of treating the objectives as complete.

## Conclusion

Analyzing context and defining quality objectives is the foundation of an appropriate testing strategy. Teams must understand the product, users, outcomes, journeys, dependent systems, constraints, and risks before choosing quality attributes. Then, translate expectations into objectives with scope, metrics, conditions, thresholds, evidence, owners, and timelines; confirm with stakeholders and link to testing methods. When assumptions and limitations are clearly documented, the testing strategy focuses on what matters to the product and provides evidence usable for release, operational, and improvement decisions.
