# Distinguishing Testing a Single Business Flow from Testing the Entire System

A buyer completing an order successfully is evidence that one important journey worked under the tested conditions. However, that does not yet prove the entire e-commerce system satisfies every requirement. The system also includes search, account management, inventory, refunds, authorization, error handling, performance, security, and many other flows. Conversely, a test focusing on a single business flow can still traverse multiple services and external systems if that journey requires them.

Therefore, it is necessary to distinguish **business flow testing** from **system testing**. The main difference lies in the testing objective and scope. Business flow testing focuses on one business objective and the sequence of actions needed to achieve that objective. System testing evaluates the integrated system as a complete product within a defined scope against multiple categories of requirements and risks.

Within the scope of `VALIDATION_TESTING_TEST_DESIGN`, distinguishing the two scopes helps the team turn requirements into test cases with clear inputs, expectations, and traceability. It also helps choose the right test level, data, environment, and coverage instead of assuming one successful journey represents the quality of the whole product.

## 1. What Is a Business Flow?

A *business flow* is a sequence of activities, decisions, and outcomes performed by one or more actors to achieve a business goal. A flow can span a single feature, multiple services, or multiple systems.

For example, an online ordering flow may consist of:

1. Buyer selects products.
2. System checks products and inventory.
3. Buyer confirms cart and shipping address.
4. System calculates taxes, fees, and total amount.
5. Buyer selects a payment method.
6. Payment gateway confirms the transaction.
7. System creates the order and confirms placement.
8. Warehouse service receives the fulfillment request.

The business goal of the flow is to create a valid order and confirm the outcome to the buyer. A test case for this flow must verify steps and rules affecting that goal, such as total amount, payment status, order status, and stock reservation.

A business flow typically has multiple branches:

- Main flow: all conditions are met and the user completes the goal.
- Alternative flow: the user selects another option or the system applies a different rule.
- Exception flow: insufficient inventory, payment declined, or dependent service unavailable.
- Recovery flow: the user retries, switches methods, or resumes after errors are handled.

Do not describe only UI steps. A business flow must specify the goal, actors, conditions, decision rules, outcomes, and related business effects.

## 2. What Is Business Flow Testing?

*Business flow testing* verifies that a specific sequence of activities meets defined business objectives and rules. Scope is usually bounded by a start point, end point, participating actors, and outcomes to observe.

For example, testing the ordering flow may start when the cart already has items and end when the order is created, payment is confirmed, and the result is returned. The test may traverse UI, APIs, order service, inventory service, and a simulated or real payment gateway depending on the objective.

A business flow can be tested at multiple levels:

- At the unit level, testing total-calculation logic or order-acceptance rules.
- At the API level, testing the operation sequence across relevant endpoints.
- At the integration level, testing exchanges among orders, inventory, and payment.
- At the end-to-end level, testing the buyer journey across the UI and required integrated components.

Thus, "business flow testing" describes the objective and journey-based scope; it does not by itself dictate a single test level or a single tool.

### Questions a flow test must answer

- Which actor is pursuing the goal?
- At what event or state does the flow begin?
- Which conditions and rules govern processing branches?
- Which steps must occur and in what order?
- When does the flow end and what is the business outcome?
- Which data must be created, updated, or preserved?
- If a step fails, does the flow stop, retry, undo, or continue per policy?
- Which external systems or components participate?

Without clear start and end points, the team may accidentally test too broadly or omit an important part of the journey.

## 3. What Is System Testing?

*System testing* evaluates the integrated system as a whole against system requirements and acceptance criteria within a defined scope. The objective is to verify that the product operates properly when components work together and satisfies relevant functional as well as non-functional requirements.

Depending on the product, system testing scope may include:

- Critical features and business flows.
- Integrations among services, databases, queues, and external systems.
- Authentication, authorization, session management, and data protection.
- Performance, load, scalability, and resource limits.
- Resilience when services fail, lose connectivity, or processes stop.
- Compatibility with supported browsers, devices, operating systems, or protocols.
- Usability and accessibility requirements if in scope.
- Logging, monitoring, auditing, backup, recovery, and operations.

Not every project needs to test all of these in a single cycle. System scope must be determined from requirements, architecture, risks, and release goals. "The entire system" does not mean running every data combination or every conceivable path; it means adequately evaluating the aspects committed within the product scope.

### The system under test has boundaries

A system may comprise multiple internal services and external dependencies. Before designing system tests, draw the boundaries:

- Which components belong to the product and must be tested as part of the system?
- Which external services are replaced by sandboxes, simulators, or stubs?
- Which interfaces are integration contracts?
- Which data is stored inside the system and which is owned externally?
- Which operational requirements fall under the product team's responsibility?

If an external payment gateway is used in the ordering flow, system testing can verify how the product calls the gateway, handles responses, and recovers when the gateway errors. That does not necessarily mean the team must test all internals of the payment gateway.

## 4. Core Differences Between Flow Testing and System Testing

| Aspect | Testing a single business flow | Testing the entire system |
|---|---|---|
| Objective | Verify one business goal or journey | Evaluate the integrated system against the system requirement set |
| Scope | One main flow and related branches | Multiple features, flows, integrations, and non-functional requirements |
| Start/end points | Typically defined by the business goal | May include multiple entry points, multiple states, and multiple check types |
| Focus | Correctness of step sequence, rules, and business outcomes | Overall correctness, component interactions, and quality attributes |
| Data | Data representative of the flow's goal and branches | Data for multiple features, states, load, and system-wide risks |
| Components | Only components required for the flow | Components inside system boundaries and selected interfaces |
| Outcome | Flow completes or handles exceptions properly | In-scope system requirements have pass/fail evidence |
| Coverage | Covers steps, branches, rules, and outcomes of the flow | Covers requirements, features, integrations, risks, and quality attributes |
| Execution time | May be short or long depending on flow and integration level | Typically broader; may span multiple test suites and environments |

The two scopes overlap. One key end-to-end flow can be part of system testing. However, one passing flow test does not prove all system requirements are met; conversely, a system test suite can include many small test cases without running every flow through the UI.

## 5. Distinguishing Business Flow, End-to-End, and System Testing

These terms are often used interchangeably, yet they are not completely synonymous.

- **Business flow testing:** focuses on one business journey or goal and its related branches.
- **End-to-end testing (E2E):** tests a journey or scenario from start point to final outcome across required layers or components. E2E typically emphasizes continuity across integration boundaries.
- **System testing:** evaluates the integrated system against the set of system requirements, which may include multiple E2E flows plus other functional and non-functional checks.
- **Integration testing:** focuses on communication and contracts between two or more components, such as the order service and inventory service.

An E2E test can be the way to execute a business flow. Yet a flow can also be tested at the API or service level without UI E2E. System testing may contain E2E tests, while its scope is broader than a single journey.

| Example | Appropriate term | Reason |
|---|---|---|
| Checking shipping fee calculation via one API | Functional/API test for a rule in the flow | Verifies only part of the behavior |
| Buyer orders from cart to confirmation across UI and services | Business flow testing; may be E2E | Pursues one goal across multiple steps |
| Checking order service sends the right message to inventory | Integration testing | Focuses on the contract between two components |
| Evaluating ordering, refunds, security, performance, and recovery | System testing | Covers multiple requirements and quality attributes |

When a team uses the phrase "full-system test", ask whether they mean one cross-cutting E2E journey or a system testing cycle covering the product's requirements.

## 6. Example: Ordering Flow and E-Commerce System Testing Scope

Suppose an e-commerce platform has components: buyer UI, account service, product catalog, cart, inventory, orders, payment, shipping, and notifications.

### Scope of one business flow: successful ordering

```mermaid
flowchart TD
    A["Buyer has a cart"] --> B["Confirm address and items"]
    B --> C["Check stock and calculate total"]
    C --> D{"Data and stock valid?"}
    D -- "No" --> E["Notify and prompt adjustment"]
    D -- "Yes" --> F["Initiate payment"]
    F --> G{"Payment succeeded?"}
    G -- "No" --> H["Display failure result / allow retry"]
    G -- "Yes" --> I["Create and confirm order"]
    I --> J["Order awaiting next processing"]
```

A test case for the success flow may verify:

1. Buyer has a valid cart and an accepted shipping address.
2. Inventory is sufficient for the line items.
3. Total is computed accurately per prices, discounts, taxes, and fees.
4. Payment is confirmed for the right order, amount, and currency.
5. Order is created exactly once with status per contract.
6. Inventory or reserved quantity is updated properly.
7. Buyer receives confirmation containing matching order ID and total.

Branches requiring separate tests or data variants: out of stock, invalid coupon, declined payment, gateway timeout, buyer retry, and late-arriving payment events. If the test goal is purely total calculation, there is no need to traverse the entire UI and shipping service.

### Scope of full system testing

To evaluate the e-commerce system, more requirement groups than the ordering flow must be examined:

| Scope group | Example checks | Related to ordering flow? |
|---|---|---|
| Accounts and auth | Login, logout, account lock, session expiration | Yes, plus many independent behaviors |
| Catalog and search | Filtering, pagination, displayed pricing, discontinued items | Can precede adding to cart |
| Cart | Add/remove, quantity updates, cross-session persistence | Yes |
| Ordering and payment | Pricing, order creation, payment, retry, and reconciliation | Core example flow |
| Inventory and shipping | Reservation, release, delivery, failed delivery | Part of post-order journey |
| Refunds and cancellation | State-based cancellation, partial/full refund | Separate business flows |
| Authorization and security | Users cannot access others' orders; data protection | Cross-cutting across features |
| Performance and load | Search, concurrent ordering, peak hours | Can run across multiple flows or APIs |
| Resilience and reliability | Payment or inventory service disconnects; error recovery | Covers flow error branches and broader system checks |
| Compatibility and usability | Browsers, devices, navigation, messages, and accessibility | Can impact multiple journeys |
| Operations and observability | Logs, audits, metrics, alerts, backup/restore | Cannot be inferred from one success flow alone |

The successful ordering flow is an important part of system testing, yet it does not cover all the groups above. System testing requires a requirements and risk matrix to prove the scope has been evaluated.

## 7. Defining Boundaries for a Flow Test

A good flow test must clearly define start point, end point, and participating components. A boundary table can be used:

| Component | In scope? | How tested |
|---|---|---|
| Cart | Yes | Input data and pre-checkout total |
| Order service | Yes | Order-creation API and persisted status |
| Inventory service | Yes | Stock reservation and post-processing counts |
| Payment gateway | Yes, but external system | Sandbox or simulator with deterministic responses |
| Shipping service | Only verify creation command if flow ends at order confirmation | Stub or inspect emitted message |
| Revenue reporting | No | Belongs to separate reporting feature scope |

Out-of-scope does not mean external components are ignored completely. If an external component affects outcomes, decide whether to use a sandbox, simulator, stub, or separate integration checks. Explicitly state what was substituted so there is no misunderstanding that the test verified the entire external system.

### Start point and end point

For example, the ordering flow may start when the buyer already has a cart and end when the order is created successfully. Then product search and login can be preconditions. If the requirement is testing a new user's journey from homepage to ordering, the start point must expand to include login or registration and search.

There is no single default boundary. Choose boundaries matching the testing question and state which prior steps are assumed already completed.

## 8. Designing Tests for One Business Flow

A flow must be broken down into verifiable test conditions. Do not write only a single giant scenario for the whole journey.

### Covering path types

- **Main path:** common, high-value journey.
- **Alternative paths:** other valid choices such as different payment methods or addresses.
- **Rejection paths:** unmet conditions where the system rejects properly.
- **Error paths:** timeouts, dropped connections, or contract-violating responses from dependencies.
- **Recovery paths:** retries, resumption, or reconciliation after errors.
- **Cancellation paths:** user or system stops the flow in a permitted state.

### Isolating rules inside the flow

If the goal is testing discount codes, keep other conditions valid so outcomes reflect the discount rule cleanly. If the goal is testing out-of-stock handling, prepare insufficient stock and keep payment data unstarted. This isolation helps identify root causes when a test fails.

### Example test cases for the ordering flow

| ID | Condition / variant | Expected result |
|---|---|---|
| FLOW-01 | Valid cart, sufficient stock, payment succeeds | Create one order; amount and status match; stock held properly |
| FLOW-02 | One item lacks stock before confirmation | Do not create confirmed order; messages and cart reflect rules |
| FLOW-03 | Discount code fails minimum threshold | Code rejected; total is not wrongly discounted |
| FLOW-04 | Payment gateway declines transaction | Order not marked paid; buyer receives appropriate outcome |
| FLOW-05 | Payment gateway times out after sending request | No duplicate transaction on retry; pending/reconciliation state per contract |
| FLOW-06 | Payment-succeeded message delivered twice | Record only one logical payment and one corresponding order |
| FLOW-07 | Buyer cancels before submitting payment | No paid order arises; resources handled properly |

Specific outcomes such as error codes, intermediate order statuses, and timeout limits must come from requirements or integration contracts. The table is an illustrative structure for selecting test conditions.

## 9. Designing Tests for the Entire System

System testing must start from the requirement set and product boundaries, then build a coverage plan. Do not treat the list of business flows as the sole checklist, because some system requirements do not attach to one specific journey.

### Requirement groups to consider

1. **Functional:** capabilities and rules the product must provide.
2. **Interfaces and integrations:** API contracts, messages, data, and component interactions.
3. **Data:** integrity, consistency, storage, retrieval, access control, and migration if in scope.
4. **Security:** authentication, authorization, data protection, session management, and access control.
5. **Performance:** response times, throughput, concurrent load, resources, and limits.
6. **Reliability and recovery:** timeouts, retries, dependency errors, restarts, and recovery.
7. **Compatibility:** supported environments, devices, browsers, protocols, or versions.
8. **Usability and accessibility:** UI behavior, messages, navigation, and assistive technology support.
9. **Operations:** logs, metrics, audits, alerts, configuration, backup, and restore.

Not every group applies to every system. Reference actual requirements and exclude non-applicable groups with clear justification.

### System coverage matrix

| Requirement / group | Risk | Test condition | Test level | Evidence |
|---|---|---|---|---|
| Create valid orders per rules | High | Valid ordering flow and rejection branches | API, integration, selective E2E | Order, payment, inventory |
| Prevent accessing others' orders | High | User A reads/updates B's order | API and UI | Rejection response, audit |
| Handle concurrent ordering load | High | Multiple requests contending for last item | Load and integration tests | Order counts, stock, errors, and latency |
| Handle payment gateway disconnect | High | Timeouts, retries, and recovery | Integration/system | States, transactions, and logs |
| Meet search response-time SLA | Medium/High | Typical queries and target load | System performance | Latency percentiles, throughput |
| Recover data after incident | Per requirement | Backup/restore and data reconciliation | Recovery testing | Recovery report and integrity check |

The matrix surfaces requirements lacking tests or tested only indirectly. Each requirement needs an outcome verification source and an appropriate test level.

## 10. The Same Rule Can Be Tested at Multiple Levels

One business rule can be verified by different test cases at different levels. For instance, the rule "do not allow ordering when stock is insufficient" can be tested as follows:

| Level | Objective | Scope and data |
|---|---|---|
| Unit | Stock-sufficiency logic | Call stock-check function with requested and available quantities |
| API/service | Request-rejection contract | Send order creation request with insufficient stock data |
| Integration | Order and inventory coordination | Verify order service reads/reserves stock properly and handles responses |
| Business flow | Buyer goes through checkout when item is out of stock | Check messaging, cart, and absence of unauthorized order |
| System | Behavior when many users buy the last item simultaneously | Check concurrency, consistency, and performance on integrated system |

Tests do not fully replace one another. Unit tests are fast and isolate logic; integration tests check contracts; business flows verify user goals; system tests check the system under broader conditions. Level selection depends on the test question and risk.

### Avoid repeating the entire check at every level

If a rule is thoroughly tested at the unit level, it is unnecessary to repeat every data combination through the UI. Keep selected key E2E cases to confirm components collaborate properly, while checking detailed data combinations at the API or service level.

However, do not push every check down to unit tests. Defects in contracts, serialization, gateway authorization, transactions, message delivery, or UI navigation must be tested at levels where they can be observed.

## 11. Data and Environments for Both Scopes

### Data for flow testing

Data is typically chosen to reproduce one goal and related branches. Examples:

- Buyer account with ordering permission.
- Cart with specific items and quantities.
- Sufficient or insufficient stock per test condition.
- Discount code with specific status and validity period.
- Simulated payment transaction with deterministic outcome.

Tests should create isolated data or use managed fixtures to avoid depending on a leftover order from a prior run. Record data IDs, initial state, and cleanup procedures.

### Data for system testing

System testing may need a broader dataset to cover multiple roles, states, transaction histories, volumes, and configurations. Data should represent:

- Multiple roles and access permissions.
- Multiple product types, states, and data relationships.
- Boundary data, large data, and error cases.
- Dataset sizes adequate for load and performance.
- Recovery or reconciliation data when testing backup/restore.

Do not use production data containing sensitive information without authorization and proper safeguards. Prefer synthetic, anonymized, or controlled generated data.

### Environment and external dependencies

A flow test may use a simulator to generate payment success or failure outcomes. System testing must determine when a simulator suffices to test contracts and when a sandbox or real integration environment is needed to evaluate real interactions.

Record configurations affecting outcomes: service versions, feature flags, time zones, locales, load limits, retry settings, sandbox endpoints, and seed data. If environments differ significantly, test results cannot be compared without noting differences.

## 12. Defining Expected Results and Oracles

Expected results for a business flow must capture both the final outcome and critical invariants along the way. For instance, a successful order does not just need an order ID to appear; it must also have matching amount, payment status, and item quantities.

Expected results for system tests must tie to each system requirement. For performance, the oracle may be an SLA or percentile threshold; for security, access policies; for recovery, approved RPO/RTO or data-integrity criteria.

### Avoid UI-only oracles

An "Order placed successfully" message does not prove the order was persisted, payment was confirmed, and stock was updated. Likewise, an error page does not prove no partial transaction occurred.

Choose appropriate observation points:

- UI to confirm information visible to users.
- APIs or authoritative data sources to confirm business state.
- Event logs or message probes to confirm asynchronous communication.
- Transaction or inventory records to confirm resource impacts.
- Metrics and logs to confirm performance, errors, and operability.

You do not need to check every point in every test case. Select only evidence required to prove the objective and risky invariants.

## 13. Choosing Coverage by Objective and Risk

### For a business flow

Prioritize:

- High-value main paths.
- Decision branches that change outcomes.
- Boundary conditions affecting acceptance or rejection.
- Pre-/post-states and critical side effects.
- Failures at integration points and recovery paths.
- Situations users are likely to encounter or that carry severe impact.

You do not need to test every field value through an E2E flow. Use equivalence partitioning, boundary values, and decision tables at the API or service level to cover data more broadly.

### For the entire system

Prioritize by risk of requirements and components:

- Impact if the feature or quality attribute fails.
- Likelihood based on complexity, change churn, and incident history.
- Detectability before impacting users.
- Dependency depth and blast radius across components.
- Compliance, security, data, or operational requirements where applicable.

A rarely used feature that can cause data loss or unauthorized access may still carry high risk. Do not prioritize solely by user interaction frequency.

### Priority examples

| Item | Failure impact | Suggested priority | Reason |
|---|---|---|---|
| Payment recorded twice | Financial loss and reconciliation errors | High | Severe impact, possible during retries |
| User reads another user's order | Data leak | High | Security risk |
| Wrong secondary label on rarely used page | Limited UX impact | Lower | Minor impact if it does not skew decisions |
| Unable to restore data after incident | Data loss and outage | High | Severe impact even if rare |

Final priorities must be based on the team's risk assessment and agreed release criteria.

## 14. Planning Combined Business Flow and System Testing

The two scopes should be connected via a traceability matrix. Business flows give a user-goal perspective; system tests give a product-requirement and attribute perspective.

A plan can follow this sequence:

1. List functional, non-functional, integration, and operational requirements.
2. Identify key actors and business goals.
3. Map main flows, alternative branches, exceptions, and recovery.
4. Define boundaries of each flow and participating components.
5. Link every flow step and outcome to source requirements.
6. Identify system requirements not represented by any flow.
7. Choose test levels per goal: unit, API, integration, E2E, or system.
8. Prioritize by risk and select representative data.
9. Define oracles, environments, dependencies, and evidence.
10. Review coverage and gaps before execution.

### Matrix connecting flows to system requirements

| Requirement | Related flow | Additional system checks | Level / evidence |
|---|---|---|---|
| Create valid orders | Ordering | Check persisted data and cross-service state | API/E2E; order ID, status, transaction |
| Never oversell inventory | Ordering, cancellation | Concurrent ordering and error recovery | Integration/system; stock and order counts |
| Accurate refunds | Cancellation/refund | Duplicate events, reconciliation, and refund permissions | API/integration; transactions and audit |
| No unauthorized access | Login, view order | Cross-account access attempts across APIs | Security/system; responses and audit |
| Meet search SLA | Product search | Concurrent load and large datasets | Performance/system; latency and throughput |
| Recover after failure | Multiple affected flows | Restarts, retries, and data reconciliation | Recovery/system; recovery report |

The matrix shows that one requirement can span multiple flows and one flow can support multiple requirements. Requirements with no associated flow still need dedicated test conditions.

## 15. When to Test an Isolated Flow vs. Broader System Testing?

Choose isolated flow testing when the question focuses on one specific business goal—such as "can a buyer complete payment via e-wallet?" or "can an admin approve a valid request?". Isolated flows work well for investigating defects, validating changes to one journey, or checking business branches.

Expand to system testing when evaluating multiple requirements and components together, when changes touch shared parts of the product, when preparing a release, or when facing security, performance, recovery, and compatibility risks that one flow cannot represent.

Signals indicating scope should expand:

- Shared changes affecting multiple features or services.
- A defect capable of propagating across flows or user groups.
- Non-functional requirements needing measurement on the integrated system.
- Interactions among multiple roles, states, or configurations requiring verification.
- An external dependency or infrastructure component capable of causing wide outages.
- Release requiring evidence across the entire committed product scope.

Conversely, when a defect sits in one small rule, start with focused testing at the appropriate level for fast diagnosis; then rerun affected flows and system tests based on impact analysis.

## 16. Common Mistakes

- **Treating one passing flow as proof the whole system passes.** A flow covers only executed steps, branches, and conditions.
- **Treating system testing as running one huge E2E scenario.** System testing also needs many other requirements and quality attributes.
- **Omitting flow start/end points.** Tests may skip preconditions or accidentally expand beyond their goal.
- **Checking only the UI.** May miss persisted states, transactions, resources, and messages.
- **Stubbing all external systems while still claiming real integration was tested.** Explicitly record which dependencies were simulated.
- **Repeating every data combination at the E2E level.** Makes suites slow, hard to maintain, and redundant with lower levels.
- **Ignoring non-functional requirements.** Functional flows passing does not prove performance, security, or recovery pass.
- **Not testing error and recovery branches.** The system may work when every service is healthy yet fail on timeouts or retries.
- **Lacking a traceability matrix.** Hard to see which requirements lack tests or which test cases lack clear objectives.
- **Using unstable data or environments.** Results become flaky and non-reproducible.
- **Skipping post-change impact analysis.** May under-run affected flows or requirements.

## 17. Test Design Processes for Flows and the Whole System

### Process for one business flow

1. Define business goal and actors.
2. Lock start point, end point, and preconditions.
3. List steps, decisions, states, and participating components.
4. Identify main, alternative, rejection, error, and recovery paths.
5. Choose test conditions by rules, data classes, boundaries, and risks.
6. Record concrete data, execution steps, and expected results.
7. Choose observation points and oracles for state, money, resources, and messages.
8. Select appropriate execution level and control external dependencies.
9. Link test cases to requirements and save evidence.

### Process for system testing

1. Define system boundaries, components, and external dependencies.
2. Gather functional, non-functional, integration, and operational requirements.
3. List core business flows and link them to requirements.
4. Identify requirements not represented by flows.
5. Assess risks and set coverage targets.
6. Select test levels, environments, data, and observation tools.
7. Design test cases for flows, components, integrations, and quality attributes.
8. Define pass criteria, stop conditions, and release evidence.
9. Execute tests, analyze failures, and assess blast radius.
10. Update traceability and rerun appropriate tests after changes.

### Template for documenting a flow test

| Field | Content to record |
|---|---|
| Flow ID / name | Code and business goal |
| Actors | Users, admins, or services |
| Start point | Entry state/event |
| End point | Defined business outcome |
| Preconditions | Data, permissions, configuration, and state |
| Steps / branches | Main, alternative, error, and recovery paths |
| Participating components | Internal components and external systems |
| Expected results | States, data, responses, and side effects |
| Oracles / evidence | Verification sources and data to save |
| Related test cases | IDs of concrete cases |

### Template for documenting system testing scope

| Field | Content to record |
|---|---|
| System / release scope | Product, version, and release scope |
| Boundaries | In-system components and external dependencies |
| Requirements | Functional, integration, data, security, performance, recovery... |
| Related flows | Flow IDs representing business behaviors |
| Risks | Impact, likelihood, and detectability |
| Test levels | Unit, API, integration, E2E, system, or specialized checks |
| Environment / data | Config, fixtures, load, and test data |
| Acceptance criteria | Oracles, SLAs, invariants, and pass thresholds |
| Evidence | Reports, logs, metrics, states, and test links |
| Gaps / assumptions | Untested scope, simulated dependencies, and open decisions |

## 18. Pre-Execution Self-Review

Before running flow tests, confirm:

- Business goal, actors, start point, and end point are clear.
- Preconditions and data are reproducible.
- Main path, alternative branches, rejections, errors, and critical recoveries are considered.
- In-scope and out-of-scope components are explicitly documented.
- Expected results cover required business states and side effects.
- Oracles and authoritative observation points are defined.
- Test cases link to requirements and evidence.

Before concluding system testing is complete, confirm:

- Evaluated system boundaries and version are clear.
- In-scope functional, integration, and non-functional requirements have test conditions or exclusion reasons.
- Key business flows have been tested at appropriate levels.
- Requirements not directly tied to a flow have dedicated tests.
- High risks have strong evidence not resting solely on one happy flow.
- Environments, data, and external dependencies are documented.
- Pass criteria, open defects, and testing limitations are transparently reported.
- Traceability matrix reflects requirements, test cases, and execution results.

Business flow testing answers whether a specific goal can be achieved across chosen steps and branches. System testing answers whether the integrated product satisfies the requirement set and risks within the release scope. Combining both perspectives with clear boundaries, a traceability matrix, and appropriate test-level selection gives the team trustworthy evidence while keeping execution and maintenance costs under control.
