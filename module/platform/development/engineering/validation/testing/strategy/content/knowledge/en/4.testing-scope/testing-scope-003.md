# Selecting Features, Business Flows, and Quality Attributes to Test

Testing scope defines what needs to be verified in a product, a feature, or a release. Selecting scope is not simply taking the full list of requirements and writing test cases for each item. The team needs to understand what tasks users perform, which features support those tasks, which data and components participate, and which quality attributes can affect the outcome.

A good scope focuses evidence on the most critical behaviors and risks. It indicates what will be tested, at what level, under what conditions, and what has not been tested in depth. Clear scope helps the team allocate resources sensibly, avoid missing connection points between features and business flows, and help decision-makers understand the limits of test results.

In a testing strategy, scope selection must combine three perspectives:

- **Features:** what capabilities the system provides and how each business rule operates.
- **Business flows:** how users or systems coordinate multiple features to accomplish a goal.
- **Quality attributes:** how well the system performs its work in terms of performance, security, reliability, usability, and other characteristics.

Testing individual features in isolation can miss defects when features are combined. Running only a few end-to-end flows may also fail to catch boundary values, specific rules, or error conditions. Verifying functional correctness alone is also insufficient if the product is slow, insecure, or difficult to recover. Therefore, the team must select and connect all three perspectives based on risk.

## 1. Understand the Product Before Selecting Scope

Before listing what to test, understand the product's purpose and usage context. A seemingly small UI feature may involve many services, datasets, or critical rules behind the scenes.

Starting questions include:

- Who uses the product and what goals do they want to accomplish?
- Which journeys have high usage frequency or major impact on users?
- Which business rules, states, and conditions determine the outcome?
- Between which components is data created, read, updated, deleted, or exchanged?
- Which external services, devices, platforms, or providers participate?
- If a behavior is wrong, who is affected and what is the consequence?
- What requirements must the product meet regarding performance, security, privacy, accessibility, or compliance?
- What changes appear in the release and what other areas could they affect?

Information sources can include requirements, acceptance criteria, business models, architecture diagrams, API contracts, UI designs, operational data, incident reports, and discussions with people who know the product. Do not rely solely on documentation if actual behavior has diverged; verify key assumptions with product and engineering owners.

### Building a Feature and Journey Map

You can start by listing user groups, goals, and key journeys. Then decompose each journey into business steps, supporting features, and related components.

Example for an e-commerce application:

| User goal | Business steps | Related features |
|---|---|---|
| Find and select products | Search, view details, select variants | Search, filtering, inventory lookup, catalog management |
| Place an order | Add to cart, apply promotions, enter address, confirm order | Cart, promotions, fee calculation, order management |
| Pay | Choose method, submit request, receive result | Payment gateway integration, transaction recording |
| Receive order | Track, confirm delivery, handle issues | Shipping, notifications, status updates |
| Return or refund | Create request, check conditions, process refund | Return policy, inventory, payment, accounting |

This map helps reveal relationships between features. For instance, changing how promotions are calculated can affect the cart, total amount, payment, invoices, and refunds. The team can use the map to scope testing around both changed features and affected journeys.

## 2. Selecting Features to Test

A feature describes a capability the system provides, such as account creation, search, fee calculation, authorization, report export, or refunds. When selecting features, consider user value, criticality of business rules, complexity, and the risk of incorrect behavior.

### Identifying Critical Features

A feature is typically worth prioritizing if it:

- Lies on a primary journey helping users achieve their goal.
- Handles money, access permissions, sensitive data, or data that is hard to recover.
- Enforces complex business rules or has many conditions.
- Is depended on by many users or many components.
- Was recently changed significantly or has a history of defects.
- Has severe impact if it stops working or returns wrong results.
- Is hard to detect or hard to fix when a defect occurs.

Infrequently used features can still carry high risk. For example, a permission administration feature may only be used by a few users, but granting wrong permissions could expose the entire system's data. Conversely, a frequently used feature whose errors only cause minor display discrepancies can be prioritized differently.

### Analyzing Rules and Cases of a Feature

After selecting a feature, identify the rules governing its behavior. Each rule may have:

- Input conditions and required data.
- Required roles or permissions.
- Pre-operation state.
- Success conditions and output results.
- Rejection or failure conditions.
- Limits, boundary values, and exception cases.
- Impact on data or other components.

For example, a coupon application feature may need to check that the code exists, is still valid, meets minimum order value, applies to eligible products, respects usage limits, and does not exceed maximum discount caps. Testing only the valid code case will not suffice to verify all rules.

Test design techniques can be used to choose representative cases:

- **Equivalence partitioning:** divide inputs into groups handled similarly, then pick representatives from each group.
- **Boundary value analysis:** test just below, at, and just above limits.
- **Decision tables:** list combinations of conditions and outcomes when multiple rules interact.
- **State transition testing:** test behavior when an object moves from one state to another.
- **Pairwise or combinatorial testing:** select configuration combinations likely to expose defects without testing every possible combination.
- **Property-based testing:** verify general invariants across diverse generated data.

Not every feature needs every technique. Choose techniques based on the number of conditions, complexity, and consequences of failure.

### Considering Both Normal and Abnormal Behavior

For each critical feature, consider the following scenario groups:

| Scenario group | What to verify |
|---|---|
| Normal flow | Valid inputs produce the right result and state is updated as expected |
| Invalid input | The system rejects bad data and provides appropriate feedback |
| Boundary values | Limits on quantity, length, time, size, or monetary amount are handled properly |
| Permissions and roles | Users can only perform authorized actions |
| Inappropriate state | Actions are rejected or handled cleanly when the object is in a disallowed state |
| Dependency failure | The system handles service, database, or network failures |
| Duplicate or concurrent submission | The system does not create duplicate data or conflicting states |
| Recoverability | Actions can be continued, retried, or rolled back according to rules after an error |

For instance, an order creation feature must check valid data, out-of-stock products, invalid addresses, cart changes during confirmation, duplicate requests, and failures when the payment service does not respond. These cases help evaluate behavior under realistic conditions.

## 3. Selecting Business Flows to Test

A business flow describes a coordinated sequence of activities to achieve a goal. A flow can span multiple screens, services, databases, users, or external systems. Defects often appear at handoff points: data is not passed correctly, state updates asynchronously out of sync, or one failing step causes subsequent steps to misbehave.

### Prioritizing by Goal and Consequence

A business flow should be prioritized when it:

- Represents a core user goal or business operation.
- Has high usage frequency or serves a large number of users.
- Involves transactions, critical data, access permissions, or legal obligations.
- Traverses multiple components or external dependencies.
- Has many branches, states, and error scenarios.
- Previously caused incidents or has broad-impact changes.
- Causes significant loss or is hard to recover if interrupted.

Do not select flows solely by how often users run them. An account recovery flow may happen rarely yet strongly affect accessibility. A refund flow may be low-frequency yet directly involve money and reconciliation.

### Checking Connection Points Between Steps

For each flow, identify:

1. Starting conditions and participating roles.
2. Data created or used at each step.
3. State before and after each operation.
4. Responsible components and communication between them.
5. Points that can fail, be duplicated, or arrive out of order.
6. How the system resumes, rolls back, or recovers.
7. Evidence confirming the entire goal has completed.

Pay special attention to consistency across steps. If an order is paid but its status remains pending payment, the system could cause duplicate transactions when the user retries. If a refund request was sent but the result was not recorded, support staff might process it again.

### Covering the Main Flow and Key Branches

There is no need to test every path combination in a long flow. Identify the main path and high-risk branches:

- Complete success branch.
- Branch rejected due to business conditions.
- Branch failing at an intermediate step.
- Branch where the user cancels or goes back.
- Branch where a dependency responds slowly or loses connection.
- Branch with duplicate submissions, concurrent processing, or delayed notifications.
- Branch recovering after an incident is resolved.

For example, in an ordering and payment flow, the main path is selecting products, confirming the cart, creating the order, completing payment, and receiving confirmation. Branches to watch can include declined payments, payment gateway timeouts, delayed responses, double-clicks by the user, inventory changes, or the system receiving the same payment notification multiple times.

### Example Order Flow Diagram

~~~mermaid
flowchart TD
    A[Start ordering] --> B[Check cart and inventory]
    B --> C{Valid data?}
    C -- No --> D[Notify and request adjustment]
    C -- Yes --> E[Create order in pending payment state]
    E --> F[Send payment request]
    F --> G{Payment result}
    G -- Success --> H[Record transaction and confirm order]
    G -- Declined --> I[Notify failure]
    G -- Unknown or timeout --> J[Reconcile transaction status]
    J --> H
    J --> I
    H --> K[Complete]
    I --> L[Allow retry according to rules]
~~~

The diagram only illustrates points to consider. Handling unknown payment outcomes must follow actual design, such as querying transaction status or reconciling via provider notifications. Do not assume an immediate retry of the payment request is safe, as it could create duplicate transactions.

## 4. Selecting Quality Attributes to Test

Quality attributes describe how well the system performs its features. A feature can return the right result and still fail user needs if responses are too slow, data is unprotected, or interruptions happen frequently.

The team needs to choose quality attributes based on product type, usage context, user expectations, architecture, and failure consequences. Not every attribute needs the same level of testing for every feature.

### Common Quality Attributes

| Attribute | Question to answer | Verification example |
|---|---|---|
| Performance | How fast does the system respond under expected load? | Measure response time, throughput, and resources |
| Scalability | Does the system handle increasing load while still meeting goals? | Gradually increase concurrent users or requests |
| Reliability | Does the system operate stably over expected duration and conditions? | Soak testing, error monitoring, and availability |
| Resilience / Recoverability | Can the system continue or recover after an incident? | Cut dependencies, restart, check data recovery |
| Security | Does the system prevent unauthorized access and actions? | Test authentication, authorization, inputs, and configuration |
| Privacy | Is personal data collected, used, and protected properly? | Check access controls, storage, and data display |
| Usability | Can users complete tasks understandably with minimal confusion? | Observe tasks, feedback, and user input errors |
| Accessibility | Can users with diverse needs use the product? | Check keyboard navigation, screen readers, contrast |
| Compatibility | Does the product work properly on supported platforms? | Test browsers, devices, OSes, and versions |
| Data integrity | Is data accurate and consistent across operations? | Check constraints, sync, transactions, and recovery |
| Maintainability | Can the system be changed and fixed without excessive risk? | Check structure, complexity, and testability |
| Observability | Can the team detect and investigate issues in operations? | Check logs, metrics, traces, and alerts |

Attributes can conflict. Increasing encryption or security checks can impact performance; saving detailed logs helps investigation but introduces privacy risks; cost optimization can reduce redundancy. The strategy should specify targets and acceptable thresholds so the team can evaluate these trade-offs.

### Turning Quality Attributes into Verifiable Criteria

Phrases like "fast," "secure," "stable," or "easy to use" are too vague to serve as test criteria. Turn them into observable or measurable conditions.

Examples:

- Instead of "the search page must be fast," specify target response time at an appropriate percentile, under a specific concurrency and dataset.
- Instead of "only authorized users can view orders," specify which roles can view whose orders and test direct API access as well.
- Instead of "the system must recover well," specify failure types, expected recovery time, and acceptable data loss.
- Instead of "the interface is easy to use," specify user tasks to complete, success criteria, and obstacles to observe.
- Instead of "data is always accurate," specify business invariants that must hold after operations, errors, and concurrent processing.

Criteria should state the object, conditions, measurement, and acceptance threshold. When a threshold cannot yet be determined, clearly record the assumption and who needs to agree on it rather than inventing arbitrary numbers.

## 5. Using Risk to Balance the Three Perspectives

The list of features, flows, and quality attributes can be very long. To choose a feasible scope, the team must assess the risk of each item and prioritize by the consequences if testing misses a defect.

A simple approach is to consider:

- **Impact:** if a defect occurs, how severe is the effect on users, data, money, security, or business operations?
- **Likelihood:** is the behavior complex, frequently changed, heavily dependent, or defect-prone?
- **Detectability:** if a defect appears, will the system or team notice quickly?
- **Recoverability:** can we roll back, restore data, or handle manually safely?
- **Exposure:** how many users, transactions, or components are affected?

A qualitative matrix can be used to start:

| Impact | Likelihood | Suggested priority |
|---|---|---|
| High | High | Very high |
| High | Low | High, especially if hard to detect or hard to recover |
| Medium | High | Medium to high depending on exposure |
| Low | Low | Low, can sample or test at a basic level |

This is a discussion aid, not an exact calculation. A rare risk that leaks data or loses money may still require deep testing. Also consider combined risk: multiple small bugs at different steps can produce a major consequence when the entire flow runs.

### Example Scope Prioritization Table

| Item | Type | Primary risk | Recommended check level |
|---|---|---|---|
| Calculate order total | Feature | Miscalculating money or misapplying promotions | Rule testing, boundary values, and regression |
| Ordering and payment | Business flow | Duplicate transactions, lost state, or inability to reconcile | Integration and end-to-end testing, including error and duplicate-submission branches |
| Order viewing permissions | Feature and security | Users viewing other users' data | Permission checks in UI and API, including unauthorized access |
| Product search | Feature and performance | Wrong results or slow response under rising load | Functional, data, and targeted load testing |
| Secondary icon display | UI | Minor, easily noticed discrepancy | UI checks on a few representative configurations |

The check levels in the table are illustrative only. The team must adjust based on actual data, product requirements, and quality commitments.

## 6. Scoping Within a Release

A strategic scope can cover the entire product, but each release needs to select specific items to test. To do that, combine new changes with their impact on existing areas.

### Analyzing Changes and Ripple Effects

For each change, identify:

- Which features or rules are added, modified, or removed?
- Which APIs, data structures, events, or contracts change?
- Which business flows pass through that component?
- Which roles, permissions, configurations, and platforms are affected?
- Which existing tests need updating?
- Are there regression risks in areas not directly modified?

For example, changing the shipping fee calculation formula can affect the cart page, order total, payment, invoices, revenue reports, and refunds. Checking only the screen displaying the new fee will not catch discrepancies in downstream steps.

Dependency diagrams, code reference searches, API contracts, and discussions with component owners can help identify the impact scope. If the full impact is not yet known, record uncertain areas and increase targeted exploratory or regression testing.

### Distinguishing Tested Scope from Untested Parts

A scope description should state:

- Which features and journeys are in scope.
- Which quality attributes will be evaluated.
- Expected test levels and environments.
- Representative platforms, configurations, and data.
- Which parts are excluded from scope or tested only at a limited level.
- Rationale for exclusions and residual risks.
- Conditions that would require expanding scope.

Explicitly recording untested parts helps decision-makers understand evidence limits. Never imply that anything absent from a report has been tested and passed.

## 7. Linking Requirements, Risks, and Test Evidence

When scope spans many features and flows, the team needs traceability to know where each risk is tested and what gaps remain.

A simple traceability matrix can be created:

| Requirement or risk | Feature | Related flow | Quality attribute | Evidence |
|---|---|---|---|---|
| Total amount must be accurate | Pricing and promotions | Ordering, refund | Data integrity | Unit and integration tests |
| Users can only view their own orders | Authentication and authorization | Order lookup | Security, privacy | API tests and security tests |
| Payment does not create duplicate transactions | Submit and record payment | Ordering | Reliability, data integrity | Contract, integration, and duplicate-submission tests |
| Search meets expected load | Search and filtering | Product discovery | Performance, scalability | Functional and load tests |

The matrix does not have to be a massive document or a separate tool. It can be managed in a requirements tracker, test management tool, or team document. What matters is being able to answer:

- Which critical risks lack tests?
- Which requirements or flows are affected by a failing test?
- Which tests need to be re-run for this change?
- Which evidence supports completion or release decisions?

Avoid superficial linking. A requirement linked to many test cases may still lack coverage if those cases do not test the actual rules or risk conditions.

## 8. Choosing the Right Level of Testing

Not every item in scope needs testing at every level. Choose where the target defect type can be detected with reasonable speed and cost.

- **Unit testing** suits calculation rules, conditions, and isolatable logic.
- **Component testing** suits the behavior of one component with controlled dependencies.
- **Contract testing** suits communication structure and expectations between services.
- **Integration testing** suits data flows and coordination between real components.
- **System or end-to-end testing** suits cross-cutting journeys and overall behavior.
- **Acceptance testing** suits confirming the product meets business needs and conditions.
- **Specialized non-functional testing** suits performance, security, resilience, or accessibility goals.

For example, discount calculation rules should be tested thoroughly at the unit level with combinations of conditions. Integration between the cart and promotion service requires contract or integration tests. The complete ordering journey needs a few representative end-to-end tests. Performance testing should focus on hotspots like search or order confirmation rather than running heavy load against every feature.

A good strategy chooses the right level for each risk. Pushing all checks to the end-to-end layer slows feedback and makes defect isolation harder. Doing only unit tests risks missing integration, configuration, and user journey issues.

## 9. Considering Resources and Practical Constraints

Scope needs to control risk while remaining achievable within available time and resources. When everything cannot be tested, prioritize based on consequences and record limitations.

Factors to consider include:

- Time allocated for testing before the release milestone.
- Number and skills of team members.
- Readiness of environments and data.
- Execution time, stability, and maintenance cost of test suites.
- Readiness of dependent services or devices.
- Ability to reproduce incidents and collect evidence.
- Requirements for independent verification or specialized expertise.

Scope can be divided into priority tiers:

- **Mandatory:** critical risks, mandatory requirements, core flows, and release gates.
- **High priority:** areas with major changes, defect history, or significant user impact.
- **Next priority:** lower-risk features, less common configurations, or sampleable scenarios.
- **Monitored or controlled deferral:** areas not deeply tested, with rationale, residual risk, and a review plan.

This grouping should be agreed upon with product and release owners. Never quietly drop mandatory tests or lower verification standards just to meet a deadline.

## 10. End-to-End Example: Scoping an Appointment Booking Feature

Suppose an application allows customers to book service appointments. Customers select a service, location, staff member, and time slot; the system checks availability, reserves the slot, and sends a confirmation.

The team can analyze it as follows:

### Features to Test

- Search services and locations.
- Display available time slots.
- Check booking eligibility conditions.
- Create, edit, and cancel appointments.
- Send confirmation or change notifications.
- Manage customer and staff permissions.

For each feature, test valid data, invalid data, time limits, appointment states, and operation permissions.

### Business Flows to Test

- Successful booking from searching services to receiving confirmation.
- Two customers selecting the same time slot simultaneously.
- Customer modifying or canceling an appointment per policy.
- Staff modifying an appointment and customer receiving notification.
- Notification service temporarily unavailable.
- Booking creation request submitted twice or response delayed.

Concurrent and duplicate-submission flows need attention because they can double-book the same resource.

### Quality Attributes to Test

| Attribute | Concern | Verification direction |
|---|---|---|
| Data integrity | No two valid bookings occupy the same resource and time slot | Concurrency, constraint, and transaction tests |
| Performance | Availability search responds acceptably when many users access it | Load testing with representative data and access patterns |
| Security | Customers cannot view or edit other people's bookings | Authentication and authorization tests at API level |
| Reliability | Created bookings are not lost when the notification service fails | Dependency failure and retry mechanism tests |
| Usability | Users clearly understand time zones, duration, and booking status | Journey review and UI content evaluation |
| Accessibility | Selecting services and slots works via keyboard and assistive technology | Accessibility testing |

### Risk-Based Prioritization

The highest risk may be double-booking, as it directly impacts customers and service operations. Therefore, the team needs to thoroughly test reservation rules, concurrency handling, duplicate submissions, and recovery. Search performance is also critical if traffic is high. Minor presentation details with low impact can be checked on a representative basis.

This example shows that scope must stem from business goals and consequences, then select corresponding features, flows, and quality attributes. A test suite that only confirms the booking creation screen displays successfully will not prove the system prevents double-booking or behaves properly when the notification service fails.

## 11. Common Mistakes When Selecting Scope

- **Relying solely on a feature list:** overlooking interactions between features and connection points in flows.
- **Testing only happy paths:** failing to consider rejections, cancellations, duplicate submissions, dependency errors, and recovery.
- **Ignoring quality attributes:** functionally correct systems can still fail user needs if slow, insecure, or hard to use.
- **Prioritizing purely by usage frequency:** rarely used features with severe consequences still require testing.
- **Testing too broadly without focus:** spending effort on low-value cases while high risks go unaddressed.
- **Skipping change impact analysis:** testing only the modified part while ignoring dependent flows and components.
- **Using vague criteria:** requirements like "fast" or "stable" cannot be verified without conditions and thresholds.
- **Not documenting exclusions:** decision-makers may assume everything was tested.
- **Confusing coverage with quality:** having test cases for every requirement does not mean those cases are deep enough or valuable.
- **Not updating scope:** risks, architecture, and product behavior change while test suites still follow old assumptions.

When a gap is found, find the root cause before adding dozens of test cases. The issue may lie in unclear requirements, unaligned business rules, poor testability in architecture, missing data, or undefined quality criteria.

## 12. Test Scope Description Template

A scope description can use the following concise structure:

| Item | Content to record |
|---|---|
| Product or release | Product area, version, and changes being evaluated |
| Objective | Users or business outcomes to protect |
| Features in scope | Features, rules, and states to test |
| Business flows | Main journeys and high-risk branches |
| Quality attributes | Evaluated attributes and measurable criteria |
| Prioritized risks | Consequence, likelihood, detectability, and recoverability |
| Test levels | Unit, component, contract, integration, system, or acceptance |
| Environment and data | Configurations, platforms, and representative data |
| Out of scope | Parts not deeply tested, rationale, and residual risks |
| Completion criteria | Required evidence and who accepts residual risks |

This template can be adapted to project scale. For small changes, a short note in the ticket or pull request may suffice. For high-risk systems, scope must be documented in detail and agreed upon by stakeholders.

## Conclusion

Selecting testing scope requires the team to understand features, business journeys, and quality attributes in one unified picture. Features state what the system must do; business flows show how multiple features coordinate to produce an outcome; quality attributes state how performant, safe, reliable, and usable that outcome must be.

By prioritizing according to risk, analyzing change impact, and linking requirements to test evidence, the team can focus on what matters most while remaining transparent about limits. Scope must be revisited whenever the product, architecture, users, or operating conditions change so testing continues to protect the right product goals.
