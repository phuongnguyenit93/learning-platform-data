# Identifying Required Data, Dependencies, and Configuration

A test case can only run reliably when executors know what data to prepare, which components must be ready, and what state the environment configuration must be in. These three groups form the **execution conditions** of a test case. If reference data is missing, a dependent service is down, or a feature flag is set incorrectly, the test may fail before it even exercises the target behavior.

Within **VALIDATION_TESTING_TEST_DESIGN**, identifying data, dependencies, and configuration is the step that turns preconditions into concrete, reproducible specifications. Designers need to specify input and baseline data, relationships among records, initial state, required services, compatible versions, application settings, and how to prepare and restore state after execution. A good test case enables others to recreate the same conditions and interpret results without guessing the environment.

## 1. Three Components of Execution Conditions

| Component | Question to Answer | Example |
|---|---|---|
| Test data | Which data is needed and what state must it be in? | GOLD account, ACTIVE voucher, cart with product and defined stock |
| Dependency | Which external components or conditions must be ready? | Auth service, inventory, mock payment gateway, database |
| Configuration | With which parameters and modes must the system run? | Service URL, time zone, currency, feature flag, timeout limit |

These three components are related but distinct. A test account is data; the identity service authenticating that account is a dependency; the endpoint and authentication mode settings of that service are configuration. Writing only "needs a valid account" without specifying related services, permissions, and configuration still leaves executors unable to reproduce preconditions.

### 1.1. Linking to Test Case Preconditions

A precondition describes what must be true before executing test steps. Each precondition should be decomposed into verifiable data, dependencies, or configuration.

For example, the precondition "customer can apply a voucher" is too broad. It can be made concrete as:

- A test account exists with a stable identifier and GOLD tier.
- The account is logged in and holds permission to apply vouchers.
- A voucher exists in ACTIVE status, is unexpired, and has not been used by the account.
- The cart has an eligible merchandise subtotal of 700,000 VND.
- Catalog service and voucher service are ready.
- Test database and currency configuration are using VND.
- Test clock falls within the voucher's validity period.

These conditions can be checked prior to execution. If a condition fails, executors know to halt the test with an appropriate status, such as BLOCKED, rather than concluding a business behavior defect.

## 2. Identifying Test Data

Test data is not just values entered into a form or request. It also encompasses baseline data, reference data, transaction history, account permissions, and object states read by the system during processing.

### 2.1. Classifying Data to Prepare

| Data Group | Content | Example |
|---|---|---|
| Input data | Values sent directly in the action | Quantity, product ID, address |
| Baseline data (fixture) | Records that must exist prior to execution | Account, product, voucher, warehouse |
| Reference data | Data used to determine relationships or rules | Membership tier, price list, delivery zone |
| Historical data | Records influencing current behavior | Voucher redemptions, payment transactions, login history |
| State data | Initial status of objects | Order PENDING_PAYMENT, voucher ACTIVE |
| Control/oracle data | Values used to compare outcomes | Expected total, pre- and post-stock counts |
| Negative/error data | Values intentionally violating a condition | Quantity equals 0, non-existent product ID |

Specify which data is freshly created, which is shared, and which is supplied by dependent systems. For instance, when testing voucher application, do not prepare only the voucher code; also prepare an account of the right tier, empty usage history, eligible products, and the right selling price to satisfy the threshold.

### 2.2. Writing Data Specifications Instead of Just Values

Each critical piece of data should contain enough information for others to recreate it:

- Data name or ID.
- Data type and creation source.
- Value or value-generation rule.
- Initial state.
- Relationships with other records.
- Usage conditions and test scope.
- Ownership or account used for access.
- Validity window if applicable.
- Cleanup or restoration method after execution.

For example, "voucher VCH-TEST-01" is insufficient if executors do not know whether it is unexpired, what its usage limit is, and whether the account has already redeemed it. Describe data using an identifier and relevant attributes.

| Data ID | Object | Required Attributes | Relationships / State |
|---|---|---|---|
| DATA-CUS-01 | Customer | customerId, GOLD tier, ACTIVE status | Has order creation permission |
| DATA-VCH-01 | Voucher | code, 10% off, max 100,000 VND | ACTIVE, unexpired, unused by DATA-CUS-01 |
| DATA-PROD-01 | Product | productId, price 700,000 VND | On sale, sufficient stock |
| DATA-CART-01 | Cart | customerId, productId, quantity = 1 | Belongs to DATA-CUS-01, merchandise total 700,000 VND |

IDs in this table are illustrative codes. In real projects, use data IDs lookable in a test data repository or setup script, and avoid placing real personal data into documentation.

### 2.3. Identifying Valid, Invalid, and Boundary Data

Data should reflect the test case's objective. For each field, identify relevant partitions and limits:

- Valid partitions and partition representatives.
- Invalid partitions: missing, null, wrong type, wrong format, or out-of-domain.
- Values just below, right at, and just above limits.
- Special values: Unicode, whitespace, delimiters, very large numbers, decimals.
- Interdependent data combinations.

Example for valid product quantity from 1 to 99:

| Case | Value | Objective |
|---|---:|---|
| Below lower bound | 0 | Verify rejection |
| Lower bound | 1 | Verify acceptance |
| Above lower bound | 2 | Verify valid partition |
| Below upper bound | 98 | Verify valid partition |
| Upper bound | 99 | Verify limit inclusivity |
| Above upper bound | 100 | Verify rejection |

If current stock is 5, the effective business limit for a single order may be lower than the field limit. Explicitly note whether the test verifies a format limit, a configuration limit, or a dynamic inventory limit.

### 2.4. Identifying Relationships Between Records

Many test cases depend on linked data. Creating an order may require a customer, address, product, price list, warehouse, and payment method. If any relationship is missing or points incorrectly, the test fails due to setup.

Data relationship example:

~~~mermaid
flowchart TD
    C["Customer DATA-CUS-01"] --> CART["Cart DATA-CART-01"]
    CART --> ITEM["Cart item"]
    ITEM --> P["Product DATA-PROD-01"]
    P --> INV["Inventory record"]
    C --> ADDR["Shipping address"]
    V["Voucher DATA-VCH-01"] --> CART
    CART --> ORDER["Order under test"]
~~~

Relationships to verify before execution include:

- Child records reference the right parent records.
- Foreign keys and identifiers exist.
- Data ownership matches the executing account.
- Statuses of related records are appropriate.
- Computed values are consistent, such as line-item totals matching price and quantity.
- Data is not modified by another test during execution.

### 2.5. Static, Dynamically Generated, and In-Test Created Data

There are three common preparation approaches:

- **Static data:** pre-created and kept stable across runs. Suitable for catalogs or rarely changing configuration.
- **Dynamically generated data:** created per run via factories, fixture builders, or scripts. Suitable for objects needing uniqueness or mutable state.
- **In-test created data:** produced by the execution steps themselves. For instance, a test creates an order and uses the returned orderId to verify querying or cancellation.

Static data is easy to reference but may be altered by other tests. Per-run generated data provides isolation yet requires ID management and cleanup. In-test created data mirrors real flows but must guard against duplicate creation on retries.

Choose a preparation approach based on test objective and data lifecycle. Never share a single-use voucher across concurrent tests if they modify redemption history.

## 3. Identifying Dependencies

A dependency is an external component, service, resource, or condition that a test needs to perform the target behavior. Dependencies may reside within the same application, in integrated systems, or in the operating environment.

### 3.1. Dependency Categories

| Category | Example | Questions to Determine |
|---|---|---|
| Internal services | Authentication, Order, Inventory | Which version must run? Which health check confirms readiness? |
| External systems | Payment gateway, SMS service, shipping provider | Use sandbox, stub, or live system? |
| Data infrastructure | Database, cache, message broker, object storage | Are schemas, topics, buckets, and access permissions ready? |
| Support tools | Test runner, browser, API client, test data builder | Which versions and configurations are compatible? |
| Environment resources | Network, certificates, DNS, service ports | Reachable from the test execution environment? |
| Organizational conditions | Accounts, roles, approvals, test permissions | Who grants access and is permission scope sufficient? |

Not every dependency needs to be started directly. A unit test may replace dependencies with mocks; integration tests typically require real components or compatible containers; end-to-end tests require multiple components operating together. Designers must determine the necessary level of realism so outcomes remain meaningful.

### 3.2. Distinguishing Mandatory and Optional Dependencies

- **Mandatory:** without this component, the test cannot run or yield a conclusion. For instance, the identity service is required for authorization tests.
- **Optional:** needed only for one branch or one form of evidence. For example, an email service is only needed when the test verifies sending notifications.
- **Substitutable:** use a stub, mock, or simulator if the test objective is not verifying that service itself. For instance, use a mock payment gateway when testing only order creation logic.
- **Out of scope:** does not need to be started or checked for the current test case.

Explicitly record which dependencies are substituted and why. If a test mocks the payment service, it can verify the app sends the right amount and handles a simulated callback; it does not prove the real payment provider processed the transaction successfully.

### 3.3. Describing Dependencies by Contract

For each critical dependency, record:

- Component name and role in the flow.
- Compatible API version or contract.
- Endpoint, topic, queue, or resource used.
- How readiness is confirmed (health check or probe).
- Authentication mechanism and access permissions.
- Timeouts, retries, and rate limits.
- Related response data or events.
- How failures and recovery are simulated.
- Person or team responsible when the dependency is unavailable.

For instance, an order-creation test may depend on the Inventory API. It is necessary to know which sandbox the API uses, environment-specific endpoints, whether the service account has reservation permissions, and how response timeouts are handled. Writing simply "needs inventory service" is insufficient to recreate conditions.

### 3.4. Mapping Dependency Graphs and Setup Order

One test may depend on many components; one component may serve many tests. Visualizing relationships helps determine setup order and potential execution blockers.

~~~mermaid
flowchart TD
    ENV["Test environment ready"] --> DB["Database and schema"]
    ENV --> AUTH["Identity service"]
    ENV --> CATALOG["Catalog service"]
    DB --> FIX["Seed customer, product and stock"]
    AUTH --> TOKEN["Create authenticated session"]
    CATALOG --> CART["Build eligible cart"]
    FIX --> CART
    TOKEN --> ORDER["Execute create-order test"]
    CART --> ORDER
    ORDER --> BROKER["Message broker"]
    ORDER --> VERIFY["Verify order and reservation"]
    BROKER --> EVENT["Verify OrderCreated event"]
~~~

This diagram illustrates setup dependencies. Exact sequencing depends on project architecture. If one dependency goes down, it may block many downstream tests; early detection prevents logging dozens of tests as failed due to a single infrastructure root cause.

## 4. Identifying Required Configuration

Configuration consists of values governing how the application or environment behaves. The exact same dataset can yield different outcomes if time zones, currencies, feature flags, timeouts, or auth policies differ.

### 4.1. Common Configuration Categories

| Configuration Category | Example | Impact on Testing |
|---|---|---|
| Environment | local, test, staging, sandbox | Determines resources and services used |
| Endpoint | Base URL, database URL, broker address | Dictates where requests go and data is stored |
| Authentication | Client ID, role mapping, token issuer | Affects permissions and identity |
| Business settings | Order threshold, max discount, stock reservation duration | Alters rule outcomes |
| Time | Time zone, clock, timeout, schedule | Affects expiration and scheduled tasks |
| Formatting and locale | Locale, encoding, currency | Affects numbers, dates, and messages |
| Features | Feature flag, rollout percentage | Toggles processing branches on/off |
| Integration | Retry, circuit breaker, webhook secret | Affects behavior when dependencies fail |
| Resource limits | Rate limit, pool size, file size | Affects load and input limits |

The test case needs to record configurations that alter expected results. There is no need to list every application parameter if it has no bearing on the behavior under test.

### 4.2. Recording Configuration Values and Sources

Each relevant setting should have a name, expected value, provisioning source, and verification method. Example:

| Config ID | Configuration Name | Value for Test | Source / Verification Method |
|---|---|---|---|
| CFG-ENV-01 | Environment | test | Active environment variable or profile |
| CFG-CUR-01 | Currency | VND | Store configuration and API response |
| CFG-TZ-01 | Time zone | Asia/Ho_Chi_Minh | Service configuration and test clock |
| CFG-VCH-01 | Voucher minimum | 500,000 | Seeded business configuration |
| CFG-VCH-02 | Voucher discount | 10% | Voucher record |
| CFG-VCH-03 | Maximum discount | 100,000 | Voucher record |
| CFG-FLAG-01 | Voucher feature | Enabled | Feature flag in test environment |

These values are illustrative. In project documentation, use approved actual values and avoid copying secrets like passwords, private keys, or tokens into test cases. Instead, state the secret reference name or instructions to retrieve from a managed secret store.

### 4.3. Default vs. Overridden Configuration

Distinguish application defaults from settings overridden for an environment or test. For instance, default timeout may be 5 seconds, but CI overrides it to 10 seconds. If a test relies on wait duration, the effective final value must be known.

Common pitfalls:

- Local runs and CI use different profiles.
- Missing environment variables cause the application to silently fall back to defaults.
- A feature flag is enabled in staging but disabled in the test environment.
- Cached configuration keeps stale values in use.
- Configuration values change while test data is not updated accordingly.

Specify configuration precedence order if the app supports multiple layers: defaults, profile files, environment variables, secret store, and runtime arguments. Tests should verify effective configuration rather than merely checking whether a config file exists.

### 4.4. Controlling Time, Time Zones, and Locales

Time and locale settings frequently cause discrepancies across developer machines, CI, and deployed environments.

For time-dependent features, determine:

- Whether timestamps come from the server, database, or simulated clock.
- Which time zone is used to interpret timestamps.
- Precision down to day, second, or millisecond.
- Whether the clock can be frozen or shifted in tests.
- Whether scheduled tasks are triggered by a real scheduler or a test-control hook.

For formatting, specify locale, encoding, decimal separator, thousands separator, and date display rules. A monetary amount may be stored accurately yet rendered differently by locale; tests must separate business value from presentation.

## 5. Determining Realism Level of Environment and Dependencies

Not every test needs the entire live system. Dependency substitution must match the objective and test type.

| Test Type | Typical Dependencies | Evidence Objective |
|---|---|---|
| Unit test | Mocks, stubs, or fakes | Unit logic handles controlled dependency responses correctly |
| Component test | Real component with mocked dependencies | Behavior of a single component within defined boundaries |
| Integration test | One or more real services or compatible containers | Contracts, communication, and persistence across components |
| End-to-end test | System flow close to production operations | End-to-end behavior across UI and services |
| Contract test | Provider/consumer contracts and matching stubs | Both sides comply with published contract |
| Performance test | Target-like environment, data, and load | Throughput, latency, and limits under load |

Mocks keep tests fast and isolated, yet they only reflect behaviors programmed into the mock. If a mock always returns success, the test does not prove the system handles timeouts, auth failures, or schema changes from the real provider. Integration risks must be verified via appropriate contract or integration tests.

### 5.1. Explicitly Recording Substituted Dependencies

For example, a voucher-application test may use:

- Real test database to verify voucher and redemption history.
- Real catalog service or container to fetch product prices.
- Stub for email service since the test does not inspect email content.
- Simulated clock to test expiration boundaries.
- Fake payment provider if the test only needs order creation without testing real payment.

Every substitution needs a rationale and evidence boundary. If a test case requires verifying that an email was sent through a provider, an internal stub cannot be used to conclude the real provider received it.

### 5.2. Pre-Execution Readiness Checks

A readiness step can verify:

1. Application and mandatory dependencies are started.
2. Health endpoints or probes report ready status.
3. Database has the right schema version.
4. Required topics/queues and buckets exist.
5. Service accounts hold appropriate permissions.
6. Endpoints point to the right test environment.
7. Feature flags and business settings have expected values.
8. Clock and time zone match the scenario.
9. Test data setup is complete and readable back.

If readiness fails, dependent test cases should be marked BLOCKED or skipped per project convention. Avoid marking business behavior as FAIL before reaching the target verification step.

## 6. Designing Reproducible and Isolated Data

A good dataset must be stable enough to repeat while preventing tests from interfering with one another.

### 6.1. Isolating Data Between Tests

Strategies include:

- Creating dedicated data per test case.
- Using namespaces or run-scoped identifier prefixes.
- Running within a transaction and rolling back afterward if architecture permits.
- Provisioning separate databases/schemas per worker or pipeline.
- Resetting fixtures to initial state before each test.
- Using dedicated accounts or resources for parallel tests.

Never share a single-use voucher across multiple parallel tests. The first test may redeem it before the second runs, causing flaky failures in the second. If read-only fixtures must be shared, ensure no test modifies their state.

### 6.2. Uniqueness and Repeatability

Data needs unique identifiers to prevent collisions across multiple runs. IDs can be constructed from run ID, test ID, or a fixture builder. However, random data must have a seed or log for failure reproduction.

Example:

~~~text
runId = RUN-2026-12-10-001
testId = TC-ORD-01
customerId = TEST-RUN-20261210-001-CUS
orderReference = TEST-RUN-20261210-001-ORD
~~~

This is an illustrative convention. Avoid relying solely on timestamps if multiple tests launch concurrently within the same time unit. Using UUIDs or an ID allocator guaranteeing uniqueness is preferable when needed.

### 6.3. Setup, Teardown, and Recovery

Each test case should specify data to create beforehand and cleanup afterward:

- **Setup:** create fixtures, configure state, grant permissions, and verify relationships.
- **Execution:** perform actions and save generated IDs.
- **Verification:** read data back and verify outcomes.
- **Teardown:** delete test data, release resources, or restore state.
- **Recovery:** handle leftover data when a test aborts unexpectedly.

Immediate deletion is not always best. For tests needing evidence or defect investigation, data may be retained for a controlled window with clear tagging. A retention cleanup policy is needed to prevent environment bloat.

### 6.4. Sensitive Data and Representative Data

Prefer synthetic data or properly anonymized data. Never put passwords, tokens, payment card numbers, real home addresses, or secrets into Markdown, logs, or repositories. If a test needs a secret, record a reference name and how access is provisioned from a secret manager.

Synthetic data must still reflect important characteristics: lengths, distributions, Unicode characters, relationships, and scale. Overly simplistic data may miss encoding, normalization, or performance bugs.

## 7. End-to-End Example: Conditions for an Order Creation Test

Suppose test case TC-ORD-01 verifies successful order creation for an in-stock product. Expected outcomes are an order created in PENDING_PAYMENT state, exact quantity reserved, and one OrderCreated event emitted.

### 7.1. Required Data

| Data ID | Object | Value / State | Purpose |
|---|---|---|---|
| DATA-CUS-01 | Customer | ACTIVE, GOLD tier | Order creator |
| DATA-AUTH-01 | Session | Authenticated, has order permission | Ensures request carries valid identity |
| DATA-PROD-01 | Product | ACTIVE, price 700,000 VND | Product being ordered |
| DATA-INV-01 | Inventory | Available 10 units | Ensures sufficient stock |
| DATA-ADDR-01 | Address | Belongs to DATA-CUS-01, in supported zone | Shipping address |
| DATA-CART-01 | Cart | One line DATA-PROD-01, quantity = 1 | Test input data |

Data must maintain consistent relationships: cart belongs to the right customer, address belongs to the same customer, product is actively sold, and inventory links to the right warehouse serving the shipping address.

### 7.2. Dependencies That Must Be Ready

| Dependency | Role | How to Prepare / Verify |
|---|---|---|
| Identity service | Authenticate customer | Health check passes; issues test token with permissions |
| Catalog service | Read products and prices | Test endpoint ready; product DATA-PROD-01 queryable |
| Inventory service | Check and reserve stock | 10 units available; reservation API operational |
| Order service | Process order creation | Version under test deployed; health check passes |
| Database | Store order and reservation | Correct schema version, test account has permissions |
| Message broker | Route events | Topic/queue exists; consumer or event probe ready |

If the objective is only verifying Order service logic, some dependencies can be stubbed. If the objective is verifying end-to-end integration, use real components per chosen scope.

### 7.3. Required Configuration

| Config ID | Configuration | Expected Value |
|---|---|---|
| CFG-ENV-01 | Profile | test |
| CFG-CUR-01 | Currency | VND |
| CFG-TZ-01 | Time zone | Asia/Ho_Chi_Minh |
| CFG-ORD-01 | Order creation | Enabled |
| CFG-INV-01 | Inventory reservation | Enabled |
| CFG-ORD-02 | Initial order state | PENDING_PAYMENT |
| CFG-MSG-01 | Order event publishing | Enabled |
| CFG-HTTP-01 | Order API base URL | Test environment endpoint |

These values must be verified from effective configuration and observed behavior. Never put real tokens or passwords in tables; reference credentials provisioned via secure mechanisms.

### 7.4. Setup and Teardown

**Setup**

1. Verify test environment and health checks.
2. Create DATA-CUS-01 and grant ordering permission.
3. Create DATA-PROD-01 with defined price.
4. Set initial stock to 10.
5. Create DATA-ADDR-01 and DATA-CART-01.
6. Verify data relationships and read back baseline values.
7. Save initial stock snapshot for comparison.

**Execution and Verification**

1. Send create-order request with DATA-CUS-01's token.
2. Save orderId from response.
3. Read back order and verify status PENDING_PAYMENT, customer, line items, and total.
4. Read reservation and verify exactly one unit was reserved.
5. Read available inventory and verify value is 9 per the example's inventory model.
6. Inspect event log for one OrderCreated event linked to orderId.

**Teardown**

1. Cancel or delete order via test cleanup API.
2. Release reservation if cleanup does not handle it automatically.
3. Restore inventory to initial value.
4. Delete test cart, address, and account if created solely for this run.
5. Verify no temporary resources remain.
6. Save required logs and evidence before deleting data.

If the test fails mid-way, teardown must still run or a cleanup job must sweep leftover data. If data is retained for investigation, clearly label it with an expiration window.

## 8. Recording Data, Dependencies, and Configuration in a Test Case

Do not cram all setup details into one long description box. Use dedicated fields and reference fixtures or environment docs.

A practical test case structure includes:

| Field | Content |
|---|---|
| Test Case ID / Title | Identifier and brief objective |
| Requirement / Risk | Covered requirement and risk |
| Preconditions | State required prior to execution |
| Test Data | Data IDs, values, and required relationships |
| Dependencies | Services, systems, resources, and versions |
| Configuration | Profile, flags, endpoints, locale, time zone, and effective values |
| Setup Procedure | Preparation steps |
| Steps / Action | Actions to execute |
| Expected Result | Observable outcomes |
| Verification Source | API, database, event log, metric, or UI |
| Teardown / Recovery | Cleanup and restoration steps |
| Execution Notes | Run ID, environment, version, and evidence |

Condensed description example:

~~~text
TC-ORD-01 - Create order with one in-stock product

Preconditions:
- Customer DATA-CUS-01 ACTIVE, role CUSTOMER.
- Product DATA-PROD-01 ACTIVE, price 700000 VND.
- Inventory DATA-INV-01 available = 10.
- Address DATA-ADDR-01 belongs to customer DATA-CUS-01.

Dependencies:
- Identity, Catalog, Inventory, Order services.
- Test database and message broker ready.

Configuration:
- Profile = test.
- Currency = VND.
- Inventory reservation = enabled.
- Order event publishing = enabled.

Expected:
- Exactly one order created in PENDING_PAYMENT status.
- One unit of stock reserved.
- Exactly one OrderCreated event emitted linked to orderId.
~~~

This template can map into test management tool structures or automated test metadata. Crucially, references must point to resolvable data and configuration rather than unresolvable names.

## 9. Handling Unavailable Dependencies and Misconfiguration

When a test cannot run, determine whether the cause lies in setup, environment, or product.

| Situation | Symptom | Handling and Status |
|---|---|---|
| Test data not created | Fixture account or product not found | Rerun setup; mark BLOCKED if unable to proceed |
| Wrong data relationship | Cart belongs to another customer | Fix fixture; do not conclude a business defect |
| Dependency unavailable | Health check fails or times out before target step | Restore service or use approved substitute dependency |
| Endpoint points to wrong environment | Request hits unexpected sandbox or production | Halt test, fix configuration, and re-verify |
| Wrong feature flag | Target branch is not activated | Set flag properly and log effective value |
| Incompatible schema | Missing migration or mismatched API contract version | Sync versions before execution |
| Missing or expired secret | Dependency authentication fails | Provision test credential via secret manager |
| Wrong clock/time zone | Expiration test yields unstable outcomes | Sync or control clock per scenario |

If failure occurs prior to executing the target action, do not assign FAIL to the business test. Record BLOCKED or setup failure per project convention, along with the specific dependency/configuration and evidence.

## 10. Version Management and Reproducibility

Test results can only be compared when knowing which versions of the app, schema, dependent services, and data were tested. For every significant run, record:

- Application commit, build number, or image tag.
- API version and database schema version.
- Versions of dependencies or container images.
- Test data seed/version.
- Profile and relevant effective settings.
- Feature flags.
- Run ID, timestamp, time zone, and runner.
- Health check results and necessary logs.

Never log full secret settings. Log secret reference names, secret versions, or non-sensitive fingerprints to identify which configuration was used without exposing values.

If a test fails only in CI, these records help pinpoint differences between CI and local: service versions, locale, time zone, seed data, parallel worker counts, or environment variable values.

## 11. Common Mistakes

| Common Mistake | Consequence | How to Improve |
|---|---|---|
| Recording only inputs while omitting baseline data | Test relies on records existing unexpectedly | List fixtures, relationships, and initial state |
| Sharing mutable data | Concurrent tests interfere with each other | Isolate data or use read-only fixtures |
| Recording only dependency names | Endpoint, version, and readiness state unknown | Describe contracts and readiness checks |
| Using mocks yet concluding real integration works | Evidence exceeds test scope | Explicitly state substituted dependencies and conclusion limits |
| Omitting effective configuration | Local and CI exhibit differing behaviors | Record profile, feature flags, time zone, and relevant values |
| Using uncontrolled production data | Privacy risks and irreproducibility | Use synthetic or anonymized data |
| Missing teardown | Leftover data and resources pollute later tests | Specify cleanup, recovery, and evidence retention policy |
| Setup error marked as test fail | Misleading quality root-cause reports | Separate BLOCKED/setup failure from product failure |
| Not recording environment versions | Cannot reproduce bugs after upgrades | Save run ID, build, schema, and dependency versions |

## 12. Pre-Execution Review Checklist

**Data**
- Are inputs, fixtures, reference data, history, and initial state listed?
- Do records have valid relationships and belong to the right accounts?
- Does data represent valid partitions, invalid partitions, and boundary values under test?
- Can data be recreated, isolated, and cleaned up?
- Is sensitive data replaced by synthetic data or proper safeguards?

**Dependencies**
- Are mandatory, optional, and substitutable dependencies listed?
- Are versions, endpoints, access permissions, and contracts clear?
- Can health checks or readiness probes confirm readiness?
- Are mocks/stubs appropriate for the objective with evidence limits stated?
- Is there a way to simulate dependency failures and recovery?

**Configuration**
- Do profiles and endpoints point to the right environment?
- Are feature flags, business limits, and effective settings accurate?
- Are time zone, locale, currency, and clock appropriate?
- Are timeouts, retries, and rate limits defined where relevant?
- Are secrets referenced safely without appearing in documentation or logs?

**Reproducibility and Verification**
- Are setup, verification, teardown, and recovery clear?
- Can setup failure be distinguished from product failure?
- Are Run ID, build, schema, and dependency versions saved?
- Are evidence sources defined for data, state, and side effects?

## 13. Conclusion

Identifying data, dependencies, and configuration equips a test case with complete execution conditions for reproducibility. Data describes inputs, fixtures, relationships, and initial state. Dependencies specify required services, infrastructure, and resources. Configuration governs the environment, business parameters, timing, permissions, and behavioral modes.

When this information is documented alongside setup, teardown, versions, and verification sources, executors can establish accurate conditions, separate environment failures from product defects, and repeat reliable results. This forms the foundation for well-structured test cases supporting both manual and automated testing while preserving traceability from requirements to execution evidence.
