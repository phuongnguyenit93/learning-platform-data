# Organizing Tests by Product Capability and Component Boundary

A test suite needs to reflect two things: which capabilities the product provides to users, and through which components those capabilities are realized. Organizing tests by **product capability** helps the team see the scope of business behavior that needs protection. Organizing tests by **component boundary** helps identify where behavior is verified, which dependencies are required, which team owns the test, and where defects may reside.

These two perspectives complement each other. If tests are grouped solely by technical directory names, readers find it difficult to tell whether a critical business flow is adequately verified. If tests are grouped solely by user journey, the team finds it difficult to locate tests close to a specific component for fast execution when code changes. A good structure preserves the link between product capability, component, test case, execution run, and evidence.

## 1. Understanding the Two Organizational Axes

### Product Capability

A product capability describes a value or behavior that a user, customer, or integrated system can perform. For example, in an e-commerce platform:

- Manage accounts and access permissions.
- Search and view products.
- Create a shopping cart and place orders.
- Process payments and refunds.
- Track deliveries.
- Manage notifications and user preferences.

A capability may span multiple screens, APIs, services, and data stores. Therefore, this is the right perspective to answer: **what can users do, and which business rules must be protected?**

A capability should be described in terms of behavior or product-meaningful outcomes, not merely by screen names or class names. For instance, "complete payment" describes the capability better than "PaymentPage", because this behavior can be initiated from the web, a mobile app, or a partner API.

### Component Boundary

A component is a part of the architecture with a relatively clear responsibility and a defined interface or interaction boundary. Depending on the system, a component may be:

- A module or package within a monolithic application.
- A domain service or application service.
- An API service, worker, or microservice.
- An adapter connecting to an external provider.
- A UI component or shared library.
- A data store, event processor, or queue.

Boundaries may be defined by a public API, interface, event schema, contract, data ownership, or deployment responsibility. A source code directory is not necessarily a meaningful architectural boundary; it is necessary to examine how parts interact and change together.

The component perspective answers: **which part is responsible for the behavior, what does it communicate with, and where can it be tested independently?**

### Combining the Two Axes

For example, the "place and pay for an order" capability may involve the following components:

| Capability | Component | Role in flow | Testable boundary |
| --- | --- | --- | --- |
| Order and payment | Checkout UI | Collect information and display status | UI component and browser flow |
| Order and payment | Order service | Create orders and manage order state | API, domain rules, and persistence |
| Order and payment | Payment service | Create transactions and process payment results | API, domain rules, and event handler |
| Order and payment | Payment gateway adapter | Translate requests/responses with the provider | Adapter interface and contract |
| Order and payment | Inventory service | Reserve or update inventory | API or event contract |

A test verifying total amount calculation can reside near the domain logic of the Order service. A test verifying duplicate payment callbacks can reside at the API/event boundary of the Payment service. An end-to-end test verifying that a user places an order and receives a paid status belongs to the "order and payment" capability, even though it traverses multiple components.

## 2. Choosing the Primary Axis for the Test Suite Structure

There is no single directory tree that fits every architecture. Choose the primary axis based on how the team locates tests, how product responsibilities are divided, and the goal of each test suite.

**Capability as the primary axis** is suitable when the team usually starts from product behavior, needs to track business coverage, or when multiple components collaborate to complete a flow. Inside each capability, tests can be subdivided by component or test boundary.

**Component as the primary axis** is suitable when the system is a platform composed of many reusable components, ownership is divided by service/module, and most changes are verified at individual component boundaries. In this case, capability metadata must be attached to tests so that product coverage can still be queried.

For many products, a capability-first structure is an intuitive starting point because it lets readers start from the behavior to protect. Tests shared across multiple capabilities—such as authentication, authorization, API compatibility, or event schemas—can be managed in a shared/contracts area and linked to the relevant capabilities.

Example capability-first structure:

```text
tests/
  capabilities/
    account-access/
      identity-module/
        unit/
        component/
      user-api/
        contract/
        integration/
      journeys/
    order-payment/
      order-service/
        unit/
        component/
      payment-service/
        unit/
        component/
        contract/
      payment-gateway-adapter/
        contract/
        integration/
      journeys/
  shared/
    authorization/
    event-contracts/
    test-data/
  support/
    fixtures/
    factories/
    clients/
```

This is an illustrative example, not a mandatory rule for folder names. For a small monolith, a simpler structure can be used with components represented via tags or metadata. For a multi-repository system, each repository can keep tests close to the component's code, while a shared manifest or catalog maps tests back to capabilities.

Avoid storing the same test in multiple directories solely to serve two search methods. A test should have a single primary ownership location; other views are generated via tags, catalogs, reports, or automated indexes.

## 3. Decomposing Capabilities into Testable Behaviors and Rules

Before creating directories, understand the capability clearly enough to identify meaningful tests. It can be decomposed using the following questions:

1. Who or which system uses this capability?
2. What are the input conditions and preconditions?
3. What steps make up the main success flow?
4. Which business rules, limits, and state transitions need protection?
5. What are the error, rejection, timeout, retry, or duplicate event scenarios?
6. Which data, services, or providers does the capability depend on?
7. Which risks have high impact if the behavior is wrong?

For example, the "order and payment" capability can be broken down into the following behaviors:

| Behavior | Rule or risk | Representative test cases |
| --- | --- | --- |
| Create order | Order is only created when cart and address are valid | Valid cart, empty cart, discontinued product |
| Calculate total | Price, tax, fees, and discounts are applied accurately | Quantity boundaries, expired promo code, currency rounding |
| Initiate payment | Transaction matches the exact order and amount | Successful initiation, gateway decline, timeout |
| Process callback | State updates accurately and duplicate events are handled safely | Successful callback, failed callback, duplicate event ID, invalid signature |
| Refund | Refund amount and status comply with policy | Full refund, partial refund, duplicate request |

From this list of behaviors, the team maps to components and selects test levels. This approach reduces the risk of a component having many tests while critical product rules remain untested.

## 4. Mapping Capabilities to Components and Test Boundaries

Each behavior needs to be associated with the primary responsible component and the boundaries to verify. A simple matrix can be used:

| Product behavior | Owning component | Boundary | Appropriate test level |
| --- | --- | --- | --- |
| Calculate order total | Order domain | Function/domain object | Unit |
| Create order and check permissions | Order service | API and application service | Component/API |
| Record payment callback | Payment service | API/event handler and data store | Component/integration |
| Payment message compatibility | Payment service and gateway adapter | Event/API contract | Contract |
| Complete checkout from UI | Multiple components | User journey | End-to-end |

Test level describes scope and isolation, whereas capability/component describes content and responsibility. "Unit", "integration", or "end-to-end" should not be treated as capabilities. A capability typically requires multiple test levels to balance speed, accuracy, and defect detection ability.

Common levels:

- **Unit test:** verifies small logic within the boundary of a function, class, or domain object; external dependencies are usually replaced with test doubles.
- **Component test:** verifies a module/service through its public interface, potentially using a test database or broker depending on the goal.
- **Contract test:** verifies that two sides agree on schema, data types, protocol, and semantics of requests/responses or events.
- **Integration test:** verifies multiple real components or infrastructure working together, such as a service with a database, queue, or adapter.
- **End-to-end test:** verifies a user-meaningful journey across multiple real boundaries.

Prioritize verifying rules at the boundary closest to where the rule is owned. Use end-to-end tests to confirm that components collaborate across a few critical journeys, without repeating every data combination at this layer. The final allocation must be based on the system's risk and operational cost.

## 5. Naming, Identifying, and Tagging Tests with Metadata

Test names need to clearly state the verified behavior and critical conditions. Stable IDs help link test cases to requirements, defects, execution runs, and reports even when files or function names change.

A naming convention may include capability, component, test level, and scenario:

```text
<CAPABILITY>-<COMPONENT>-<LEVEL>-<SCENARIO>

Examples:
ORDER-PAYMENT-API-COMPONENT-DUPLICATE-CALLBACK
ORDER-DOMAIN-UNIT-ROUNDING-AT-UPPER-BOUNDARY
ACCOUNT-IDENTITY-CONTRACT-USER-CLAIM-SCHEMA
```

The convention above is only a suggestion. Keep IDs short, unique, and stable, and avoid embedding volatile information such as line numbers or employee names. The descriptive name of the test should state the specific behavior, such as `rejects_duplicate_payment_callback_without_second_charge`.

Metadata allows filtering tests across multiple dimensions without duplicating files. For example, a manifest may contain:

```yaml
id: ORDER-PAYMENT-COMPONENT-DUPLICATE-CALLBACK
capability: order-payment
component: payment-service
boundary: event-handler
level: component
owner: payments-team
priority: critical
tags:
  - regression
  - idempotency
dependencies:
  - payment-test-database
data_profile: isolated-order
timeout_seconds: 30
```

Fields should be standardized and maintained only when they provide usable value. For example, `owner` can be a team rather than an individual; `priority` should follow an agreed set of levels; `dependencies` must reflect real dependencies. Avoid attaching too many free-form tags that lead to multiple ways of writing the same meaning.

A test may belong to multiple capabilities if it protects a shared rule. In this case, designate a primary capability and declare secondary links in metadata or the catalog. Do not copy a test to place it in multiple locations.

## 6. Managing Shared Tests and Cross-Component Dependencies

Capabilities often share authentication, authorization, currency formatting, event envelopes, logging, or retry mechanisms. Tests for shared rules should have a clear ownership location, such as in a shared component or contract suite. Related capabilities reference those tests to report coverage.

Distinguish three types of sharing:

- **Tests shared for one component:** verify contracts or behaviors called by multiple capabilities. The component owns the tests and is responsible for changes.
- **Integration tests between components:** verify a specific relationship, such as Order service emitting an event and Inventory service receiving it. These can be placed in the capability's integration suite or an integration area declaring both owners.
- **Cross-cutting journey tests:** verify the outcome users receive when multiple components collaborate. The capability owns the journey and coordinates the necessary dependencies.

Do not create a "misc" or "common" directory to dump all hard-to-classify tests. When a test is reused, identify which rule is protected, which component owns it, and which team is responsible for maintenance.

Dependency graphs also need to be represented. If Checkout depends on Catalog, Pricing, Order, and Payment, changes in Pricing can affect multiple capabilities. A test catalog or dependency manifest can help identify affected suites. If impact scope cannot be determined reliably, widen the execution scope rather than skipping potentially affected tests.

## 7. Designing Fixtures and Data by Capability and Component

Data must match the product behavior and state owned by the component. Capability-aligned factories or fixtures help construct business-meaningful data, such as a cart with two items, an order pending payment, or an account with an admin role.

At the component level, fixtures should provide the minimal data needed to test the component's boundary. A test for Payment service should not need to set up the entire UI journey if the goal is solely callback handling. Conversely, end-to-end tests need consistent data across components so that realistic journeys can complete.

Key principles:

- Create separate data per test or worker so parallel runs do not overwrite each other.
- Use factories named after business meaning, such as `create_pending_order()`, rather than a generic fixture with many obscure parameters.
- Keep preconditions and input data explicit in the test; avoid hiding critical rules inside overly complex fixtures.
- Have a cleanup or reset mechanism and verify that cleanup completed when tests perform write operations.
- Use simulated data or sandboxes for external providers; document the limitations of simulated environments.
- Never store real secrets, real tokens, or real personal data in test fixtures and artifacts.

For example, a duplicate payment callback test should create an order and a deterministic event ID for that test. When the test reruns, generate a separate ID per attempt or query state by correlation ID so old data is not confused with new data.

## 8. Selecting and Executing Suites in CI/CD

A good structure helps the team select the right tests for each type of change. Execution schedules can be split by goal:

| Timing | Recommended scope | Goal |
| --- | --- | --- |
| During development or on pull request | Unit and component tests of changed components; related contracts | Fast feedback on component logic and interfaces |
| Before integration | Affected capability suites and dependent integration tests | Verify product behavior when components collaborate |
| Scheduled or nightly | Broad regression, multiple data variants, critical end-to-end flows | Detect cumulative defects and interaction changes |
| Before release | Release-risk test suite, smoke, and critical journeys | Confirm mandatory scope and release evidence |

This is a reference allocation. Projects must adjust based on runtime, change frequency, risk, and environment stability. Critical tests may need to run early across multiple pipelines; time-consuming tests can run on a schedule while still having a mechanism to detect when changes affect them.

Use metadata or manifests to build test sets rather than relying solely on folder name strings. For example, a pipeline may select:

```text
component = payment-service
AND level IN (unit, component, contract)
```

Or select all tests with `capability = order-payment` and `priority = critical`. Actual syntax depends on the framework; what matters is that filters are managed, reviewable, and output the concrete list of selected tests in the run logs.

When using test impact analysis, the system must map changed files or components to relevant capabilities and tests. Periodically run broad suites to verify that filters do not miss dependency relationships. If metadata or the dependency graph is incomplete, run an expanded fallback scope.

## 9. Collecting Evidence and Analyzing Failures by Suite Structure

Execution results must link to test ID, capability, component, build, environment, data, and run ID. This allows operators to inspect the same failure from either a product or component perspective.

For example, suppose a test in the "order and payment" capability fails at the event handler boundary of Payment service. The report should indicate:

- Capability: `order-payment`.
- Component: `payment-service`.
- Boundary: `event-handler`.
- Test ID and test level.
- Build/commit, environment, run ID, and attempt.
- Data or correlation ID used for reproduction.
- Expected result, actual result, logs, and relevant traces.

When analyzing failures, classify root causes based on evidence:

- **Product defect:** component logic or inter-component interaction violates a rule.
- **Test defect:** wrong test expectations, unsuitable fixture, or assertion not checking the right behavior.
- **Environment/dependency failure:** database, broker, gateway sandbox, or worker unavailable.
- **Flaky test:** identical conditions yield varying results due to timing, shared data, ordering, or unstable dependencies.

Do not infer the faulty component solely from the folder containing the test. A capability-level end-to-end test can fail due to any component in the flow. Use logs, traces, contracts, and boundary-level evidence to isolate the cause.

## 10. Maintaining the Suite as Product and Architecture Evolve

When a new capability emerges, add its behaviors, rules, related components, and test criteria. When a component is split, merged, or replaced, update metadata, the dependency graph, owners, and test execution locations. The suite structure must keep pace with the actual architecture; otherwise, test selection and report interpretation will grow increasingly inaccurate.

Flaky tests must be managed by capability and component so the team knows which journeys they impact and which boundaries they sit near. Retain attempt history, logs, traces, and environment details. Bounded retries can aid diagnosis, but original failure results must be preserved and the test tracked for repair. Never use retries to mask a persistent instability defect.

Periodic maintenance activities include:

- Reviewing tests no longer attached to any current capability or component.
- Removing duplicate tests after verifying coverage is protected elsewhere.
- Updating contracts and fixtures when schemas or APIs change.
- Tracking execution duration, flaky rate, skipped test rate, and maintenance cost.
- Assigning owners for suites, shared fixtures, and integration environments.
- Periodically validating CI filters and dependency mappings via broad regression runs.
- Retaining artifacts per policy so results remain traceable and reproducible.

## 11. Complete Example: Organizing a Suite for the Payment Capability

Suppose a product enables customers to place orders, pay via an external provider, and receive callbacks to update order status. The team starts from the `order-payment` capability, then identifies required components and tests.

| Capability/behavior | Component and boundary | Primary tests | Key evidence |
| --- | --- | --- | --- |
| Calculate order total | Order domain / domain rule | Unit tests for price, tax, discount, and rounding | Input, expected total, and assertion |
| Create order | Order service / API | Component tests for permissions, data, and state | Request/response, order ID, and database state |
| Create transaction | Payment service / API | Component tests for amount, currency, and order link | Payment ID, order ID, and transaction state |
| Send gateway request | Gateway adapter / contract | Contract tests for schema and mapping | Normalized request/response |
| Receive callback | Payment service / event handler | Integration tests for success, failure, and duplicate callbacks | Event ID, logs, trace, and transaction count |
| Complete payment | Multiple components / user journey | End-to-end test for placing order and showing paid status | Run ID, order ID, payment ID, and state screenshot |

In a pull request modifying Payment service, the pipeline runs unit/component/contract tests for Payment service and related capability tests per dependency mapping. When modifying the order placement flow, the pipeline expands to Order service, Payment service, and the payment journey. Before release, the team runs a risk-based regression suite covering duplicate callbacks, gateway timeouts, and critical payment journeys.

If the duplicate callback test fails, the team can navigate from the `order-payment` capability report to the test ID, then inspect the `payment-service` component, `event-handler` boundary, correlation ID, and logs. If the failure occurs only in the integration environment, the team further inspects the broker, database, and gateway sandbox configuration. This structure supports both understanding product impact and technical fault isolation.

## 12. Common Organizational Pitfalls

| Poor organization | Resulting problem | Improvement |
| --- | --- | --- |
| Splitting only by test type like unit/integration/e2e | Hard to see which capabilities are protected | Attach capability and component metadata to each test |
| Splitting only by component | Hard to track a journey across multiple services | Create a capability catalog and link tests by behavior |
| Copying one test into multiple folders | Easy version drift and double counting in reports | Single ownership location, multiple indexes/tags |
| Putting all shared tests into a misc folder | Unclear owner and scope | Identify the shared component, contract, or primary capability |
| Using folder names as the sole CI filter | Folder restructuring unintentionally alters test execution scope | Use stable IDs and metadata, log selected test list |
| An end-to-end test checking too many detailed rules | Slow execution and hard to pinpoint failure cause | Verify rules near the owning component, keep E2E for critical journeys |
| Global fixtures shared across tests | Order-dependent failures and data contention | Use factories, namespaces, and independent cleanup |
| Failing to update suite when components split or merge | Tests in wrong places, stale owners and dependency mappings | Review metadata during architectural changes |

## 13. Process for Building or Restructuring a Test Suite

When establishing a new organization or improving an existing test suite, follow this sequence:

1. **Catalog capabilities:** gather product behaviors, key journeys, business rules, and risks.
2. **Catalog components:** identify responsibilities, interfaces, owned data, dependencies, and responsible teams.
3. **Create a mapping matrix:** link capabilities, behaviors, components, boundaries, and existing tests.
4. **Identify gaps and duplicates:** find untested behaviors, redundant tests, unclear purposes, or obsolete tests.
5. **Choose ownership structure:** select capability-first or component-first; define locations for contract, shared, and end-to-end tests.
6. **Standardize IDs and metadata:** define required capability, component, level, owner, priority, dependency, and tag fields.
7. **Update data and fixtures:** ensure tests are independent, parallel-safe, and have proper cleanup.
8. **Integrate with CI/CD:** create filters by change, capability, component, and risk level; save the actual list of executed tests.
9. **Evaluate post-rollout:** compare feedback time, coverage, flaky rate, and traceability before and after the change.

Useful metrics include the percentage of critical behaviors with linked tests, number of components with clear owners, runtime per suite, flaky rate, non-executed test rate, and mean time to isolate failures. Do not optimize a single metric in isolation: shortening pipeline runtime by dropping critical tests can increase product risk.

A well-organized test suite quickly answers three questions: **which capabilities is the product protecting, which components and boundaries does a change affect, and what evidence proves those behaviors were verified?** When capabilities, components, test IDs, metadata, and execution results are linked, the team can select the right tests, analyze failures, manage regression, and maintain a stable test suite in CI/CD.
