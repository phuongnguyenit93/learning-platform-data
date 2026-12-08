# Designing Data for Boundary, Error, and High-Volume Cases

## 1. Why Does Test Data Design Determine Verification Quality?

Test data determines which states a system is placed into and which behaviors a team can observe. A test suite with many steps that uses only simple, valid, small-scale data usually verifies only the favorable path. Critical bugs tend to surface at boundaries: values just below or above limits, missing fields, inconsistent data, special characters, abnormal states, concurrent requests, or data volumes far exceeding development scale.

Test data design should start from business rules, data structures, risks, and operational conditions. The team must identify which data represents normal behavior, which tests limits, which intentionally violates rules, and which helps evaluate performance, scalability, or endurance. Data must be reproducible, isolated, cleanable, and traceable to a test run.

Within **VALIDATION_TESTING_STRATEGY**, data for boundary, error, and high-volume cases uncovers issues that happy-path testing struggles to find: numeric overflows, rounding errors, data loss, inconsistent null handling, authorization bugs, duplicate transactions, deadlocks, performance degradation, or resource exhaustion. Good data design also makes test results more trustworthy because the team clearly understands the conditions that produced them.

A valuable dataset does not have to be large. A few values chosen right at boundaries can uncover bugs that thousands of normal records miss. Conversely, high-volume testing requires sufficiently diverse data with an appropriate distribution; duplicating a simple record millions of times may not represent real-world load and behavior.

## 2. Classifying Test Data by Purpose

Before creating data, define the purpose of each data group. A dataset may serve multiple objectives, but the conditions it supports must be clearly documented.

| Data type | Purpose | Example |
|---|---|---|
| Normal valid data | Verify core business flows | A user with a complete profile places an order for an in-stock product |
| Representative data | Simulate data close to real usage distributions | Customers by region, age group, order type, and transaction channel |
| Boundary data | Test limits and state transition points | String at exact length limit, amount equal to 0, end-of-month date |
| Invalid data | Confirm the system rejects or safely handles bad inputs | Malformed email, negative number in a non-negative field |
| Abnormal data | Test rare or inconsistent scenarios | Record missing a relationship, future timestamp, unexpected state |
| Dependency fault data | Test timeouts, retries, and error responses from external systems | Non-existent partner ID, duplicate webhook, dependent service returning 503 |
| Concurrency data | Test contention and parallel updates | Two requests simultaneously purchasing the last unit of stock |
| High-volume data | Evaluate performance, throughput, and resources | Millions of transactions across diverse customers, products, and statuses |
| Long-term / accumulated data | Test growth, storage, and time-range queries | Multi-year transaction history, accumulated logs or events |
| Recovery data | Verify backup, restore, migration, and reconciliation | Snapshot with relational data, partially updated records, and historical data |

Do not use a single dataset for all test types. Functional test data can be small and readable; performance data requires representative scale, distribution, and states; security data must cover sensitive cases while being safely generated or handled.

## 3. Analyzing Data Requirements Before Creation

### 3.1. Reading Domain Rules and Constraints

Identify data types, limits, mandatory rules, relationships, states, and transformation rules. For each field, answer:

- Is the field required? How are null, empty string, and omitted field interpreted differently?
- What are the valid types and formats?
- What are the allowed minimum/maximum values, lengths, or digit counts?
- Are there rules dependent on other fields?
- Are there uniqueness, ordering, timing, or state rules?
- How are values normalized, rounded, truncated, or converted?
- Are there security, privacy, or retention requirements?

For example, an amount field may be a decimal with two fractional digits, non-negative, and bounded by transaction type. Testing only a value like 100.00 will not catch bugs when the amount is 0, near the maximum limit, has excess decimal places, or is converted between major and minor currency units.

### 3.2. Identifying Data Relationships and Invariants

Many bugs only appear when data records relate to one another. Examples:

- An order must reference an existing customer.
- Order line items must belong to the right order.
- Inventory quantity must not become negative after confirming a transaction.
- Order total must equal the sum of line items, taxes, and fees per rules.
- Each transaction has a unique idempotency key within the specified scope.
- A processed event must not trigger side effects a second time.
- A terminal state cannot revert to a prior state if business rules forbid it.

Document these invariants as test conditions and data assertions. Generated data must adhere to relationships when used for valid scenarios; when intentionally breaking relationships to test errors, explicitly document the invalidity and expected outcome.

### 3.3. Determining Realistic Distributions and Behaviors

For load or high-volume testing, understand how real data is distributed. Consider:

- Record counts per customer, account, region, or transaction type.
- Skew level, e.g., a few customers generating a large share of transactions.
- Ratios of active, completed, cancelled, failed, and pending statuses.
- Ratio of recent data versus historical data.
- Frequency of duplicates, missing values, optional fields, and rare data.
- Time distribution, seasonality, peak hours, and accumulation duration.
- Payload sizes, text lengths, and array element counts.

There is no need to copy production data to achieve representativeness. You can use aggregated statistics, synthetic data, or policy-compliant processed data. The key is preserving distribution characteristics that affect queries, processing, and performance.

## 4. Designing Data for Boundary Cases

### 4.1. Equivalence Partitioning

Equivalence partitioning divides the input domain into groups the system is expected to process under the same rule. Rather than testing every value, select representatives from each valid and invalid group.

For example, an API accepting ages from 18 to 65:

| Partition | Data example | Expected result |
|---|---:|---|
| Valid, near lower bound | 18 | Accept |
| Valid, inside range | 35 | Accept |
| Valid, near upper bound | 65 | Accept |
| Invalid, below limit | 17 | Reject per contract |
| Invalid, above limit | 66 | Reject per contract |
| Invalid, wrong type | "eighteen" | Return data error |
| Invalid, missing / null | null or field omitted | Handle per required/optional rules |

Partitioning must be based on how the system handles inputs, not just data types. If users under 18 and users over 65 receive different messages or workflows, split them into separate partitions.

### 4.2. Boundary Value Analysis

Boundary value analysis focuses on points right next to limits because bugs frequently happen in comparisons, rounding, type conversions, and half-open conditions (inclusive on one side, exclusive on the other).

For a range of 18 to 65, consider at least 17, 18, 19, 64, 65, and 66. For a collection size limit of 1 to 100 items, test 0, 1, 2, 99, 100, and 101. For a string field capped at 255 characters, test 254, 255, and 256 characters; also consider Unicode characters because one visible character can occupy multiple bytes or multiple code points.

Common boundary types:

- Minimum/maximum numeric values, negative numbers, 0, and near-threshold values.
- String lengths, file sizes, payload sizes, and array element counts.
- Start/end of month, leap years, time transitions, and timezones.
- First/last page numbers, empty cursors, and page size limits.
- Retry counts, concurrent connection limits, and timeout deadlines.
- States before/after a transition or expiration point.

For ranges with multiple boundaries, select points representing each boundary. Do not test only min and max if intermediate business thresholds exist.

### 4.3. Testing Null, Missing Fields, and Empty Values

These three cases are often confused:

- **Missing field:** the request does not contain the property.
- **Null:** the property is present with a null value.
- **Empty:** the property is present with an empty string, empty array, or empty object.

The system may handle them differently. For example, a missing address field might retain the existing value in a PATCH request, null might clear the address, and an empty string might be rejected. Design separate data for each case and confirm the contract.

### 4.4. Arithmetic, Precision, and Numeric Overflow

For currency, rates, quantities, and cumulative calculations, test:

- Negative, zero, very small, and very large values.
- Numbers with many decimal places.
- Half-unit rounding rules and cumulative rounding errors.
- Conversions between integer, floating-point, and decimal types.
- Values exceeding data type or database column limits.
- Sums of multiple items that can exceed limits even when each individual item is valid.

Do not use binary floating-point numbers for monetary calculations when decimal precision is required. Test data should include cases exposing precision issues like `0.1 + 0.2`, many line items with fractional amounts, and values right at rounding thresholds.

### 4.5. Date, Time, and Timezones

Dates and times have many easily missed boundary cases:

- February 28/29 in leap and non-leap years.
- End of month, end of year, and year rollover.
- Timestamps immediately before, exactly at, and after expiration deadlines.
- Timestamps with timezones, without timezones, or with differing offsets.
- Daylight Saving Time transitions in applicable regions.
- Late-arriving events or timestamp order differing from processing order.
- Time spans crossing midnight or business-day boundaries.

Prefer controllable clocks or fixed time data rather than relying on the machine's real clock. When a system stores UTC and displays local time, test both directions.

### 4.6. Unicode, Formatting, and Special Characters

For text fields, test:

- Vietnamese diacritics, combining marks, and different Unicode normalization forms.
- Emojis or characters outside the Basic Multilingual Plane.
- Leading/trailing whitespace, tabs, newlines, and control characters.
- Long strings, whitespace-only strings, and empty strings.
- Delimiters, quotes, slashes, and escape characters.
- Content resembling HTML, SQL, or scripts.

The goal is to confirm safe processing and display, not to execute dangerous payloads. Use benign data to verify encoding, escaping, validation, and injection resistance; perform in-depth security testing under a dedicated process.

### 4.7. Field Combinations and Interactions

Two fields can be individually valid yet invalid together. For example, end date must follow start date; only enterprise accounts can use high limits; country and postal code must match; cancelled status must not have a delivery timestamp.

Decision tables can list critical combinations. When combinations are numerous, apply pairwise or combinatorial testing to reduce case counts while covering selected interactions. Combinations with severe consequences must be tested explicitly rather than dropped simply because pairwise did not pick them.

## 5. Designing Data for Error Scenarios and Invalid Inputs

### 5.1. Wrong Type or Malformed Input

Create data with incorrect types, bad formats, or unparseable values: numbers instead of strings, strings instead of numbers, invalid JSON, non-existent dates, unsupported enums, or malformed IDs. Confirm that the system rejects clearly, does not persist partial data, and does not expose stack traces or internal details.

### 5.2. Constraint and Relationship Violations

Test non-existent foreign keys, duplicate unique values, wrong ownership relationships, child records without parents, or invalid states. For example, send an order update request using another user's customer ID to verify both integrity and authorization.

### 5.3. Truncated or Corrupted Data

Simulate truncated payloads, corrupted files, invalid encoding, cut-off messages, or records with incomplete required fields. Confirm the system detects errors, does not record false success states, and continues processing other valid records if supported by design.

### 5.4. Inconsistent States

Create data reflecting scenarios such as:

- Cancelled order with a subsequent delivery event.
- Completed payment where the consumer has not received the webhook.
- Deleted record while cache still holds stale data.
- Two updates modifying the same data version concurrently.
- A message delivered repeatedly or out of order.
- A job stopped after writing partial data.

These cases must have clear expected behaviors: reject, ignore, reconcile, retry, route to a dead-letter queue, or require intervention. Do not create corrupt states merely to have "dirty" data without knowing how the system should handle them.

### 5.5. Dependency Failures and Network Conditions

For external services, fault data can include 4xx/5xx responses, timeouts, slow responses, incomplete payloads, invalid certificates, rate limits, or closed connections. Use controlled mocks, simulators, or fault injection to reproduce scenarios.

When testing retries, distinguish retryable errors from errors that should not be retried. For instance, transient timeouts may be retried with backoff; authentication or invalid data errors typically require fixing the request. For operations with side effects, test idempotency to prevent duplicate transactions.

### 5.6. Verifying That Error Data Is Handled Safely

Invalid data must not cause the system to:

- Expose sensitive information or internal details.
- Write partial data without a consistent state.
- Bypass authorization checks.
- Create duplicate transactions or side effects.
- Exhaust resources via oversized payloads or infinite retry loops.
- Corrupt other valid records when per-record processing is required.

Expected results must describe both external responses and verifiable internal data states.

## 6. Designing Data for High Volume

### 6.1. Distinguishing Load, Volume, and Accumulation Time

Large-scale tests can focus on different characteristics:

- **Load testing:** verifies behavior under expected or typical load.
- **Stress testing:** increases load beyond expected conditions to find degradation points or limits.
- **Spike testing:** creates sudden load surges to test responsiveness.
- **Soak/endurance testing:** sustains load over long durations to detect memory leaks, performance degradation, or resource accumulation.
- **Volume testing:** tests the system with large data volumes in databases, files, queues, or storage.
- **Scalability testing:** evaluates the ability to scale resources or instance counts as load increases.

A system may handle 1,000 requests per second smoothly on a small database yet degrade sharply once tables reach hundreds of millions of rows. Conversely, queries may be fast on large data, yet the service fails during spikes due to connection pool limits. Design data and load for the specific objective.

### 6.2. Defining Scale and Load Profiles

Before generating data, define:

- Total record counts and required storage capacity.
- Number of users, accounts, products, or entities.
- Relationship counts and record distribution per entity.
- Read/write/update/delete ratios.
- Concurrent request counts and request rates.
- Average, percentile, and maximum payload sizes.
- Run duration and cooldown intervals.
- Expected success, error, and retry rates.
- Hot/cold cache state and fresh/stale data state.

Build a workload profile grounded in metrics, aggregated logs, growth forecasts, or owner-confirmed assumptions. Using uniform load when production has certain accounts driving most transactions can miss hot partitions, lock contention, or skewed query behavior.

### 6.3. Creating Representative Data Distributions

A large dataset should include diverse record types and activity levels:

- Multiple entity groups and relationships of varying sizes.
- Some entities with long histories and others with few records.
- Active, completed, cancelled, archived, and failed states.
- Common values alongside a small proportion of rare values.
- Time distributions across hours, days, months, and seasons.
- Small, medium, and large payload sizes.
- Optional fields with missing rates matching realistic data.
- Certain frequently accessed keys to test hot spots.

Avoid simply cloning the same data row, because caches, indexes, and uniqueness constraints can cause completely different behavior from real data. Synthetic data should preserve diversity and consistent relationships.

### 6.4. Batch Data Generation

For millions of records, batch generation helps control memory and time. Scripts or data generators can:

1. Create parent entity catalogs.
2. Create child entities referencing valid parent keys.
3. Generate events or transactions following distributions.
4. Assign meaningful statuses and timestamps.
5. Load in defined batch sizes.
6. Verify counts, unique keys, and invariants after loading.
7. Save seeds/configs to reproduce the exact dataset.

Batch size should also be tuned. Batches that are too small increase overhead; batches that are too large can cause memory pressure, long transactions, or locks. No single batch size is optimal for every system.

### 6.5. Hot Data, Cold Data, and Caches

Performance testing must specify cache state. Running repeatedly against the same data may measure warm caches rather than first-access or infrequently accessed data. Distinguish:

- Warm/hot cache: frequently accessed keys whose data is already cached.
- Cold cache: uncached data or cache cleared in an authorized manner.
- Mixed cache: hot/cold access ratio close to expected behavior.

Never clear caches in shared or production environments without approval. Document cache state when comparing results.

### 6.6. Data and Concurrency Testing

To test contention, create multiple requests targeting both the same resource and different resources. Examples:

- Multiple buyers ordering a product with one unit left in stock.
- Two processes updating the same record simultaneously.
- Multiple workers pulling messages from a single queue.
- Multiple transactions updating a balance or credit limit simultaneously.
- Multiple consumers processing the same event ID.

Data design must enable post-run invariant verification: non-negative stock, accurate balances, no duplicate records, each message processed per committed semantics, and no lost updates. Record seeds and concurrency setup so investigations can be repeated.

## 7. Test Data Generation Techniques

### 7.1. Static / Fixture Data

Static data suits unit, component, or cases requiring easily understood outcomes. Fixtures should be small, purposefully named, and versioned. Avoid oversized fixtures or execution-order dependencies.

The advantage is easy reproducibility and investigation. The limitation is potentially missing real-world diversity or distributions. Supplement with generated data for boundary and high-volume cases.

### 7.2. Rule-Based Synthetic Data

Synthetic data is generated per schemas, business rules, and defined distributions. Seeds allow reproducing the same dataset across runs. For example, creating customers, orders, and transactions with configured counts, statuses, and timestamps.

Advantages include full control, no need to copy real data, and easy creation of rare values. Limitations include data that may be too clean or miss real correlations if the generative model is simplistic. Validate synthetic data quality with domain experts.

### 7.3. Anonymized or Pseudonymized Data

When characteristics close to real data are needed, organizations may use anonymized or pseudonymized data under policy. Removing names does not automatically anonymize data; combinations of attributes can still identify an individual. Assess re-identification risk, enforce access controls, restrict usage purposes, and set retention periods.

Do not copy production data to test environments merely for representativeness. Proper approvals and safeguards are required, preferring synthetic data or risk-minimizing methods.

### 7.4. Property-Based Testing and Controlled Random Data

Property-based testing generates many inputs across the data domain and checks invariant properties instead of only a few fixed examples. For example, for order total calculation, properties might include non-negative totals, totals matching line-item sums after rounding rules, and line order invariance.

Random data must use seeds and support shrinking failing cases if the framework provides it. When a bug is found, save the specific input and seed to reproduce it. Do not use uncontrolled randomness in release-gate tests where results may become non-repeatable.

### 7.5. Data Mutation and Transformation

Variants can be created from a valid record by altering one or more attributes: dropping fields, changing types, increasing lengths, skewing relationships, changing states, or shifting timestamps. This helps quickly generate many intentional error cases.

Each mutation needs a clear objective and expected result. Avoid mutating randomly to the point where it is unclear which rule is violated or how the system should react.

### 7.6. Data Factories and Builders

Data factories or builders construct valid objects with defaults while allowing overrides for the fields under test. For example, a builder constructs a valid order first, and the test overrides only the quantity or status being tested. This reduces data duplication, though care is needed to avoid hiding too much logic inside helpers.

Factories should:

- Have valid, easy-to-understand defaults.
- Support creating intentional boundary data.
- Avoid non-deterministic IDs or timestamps when tests need reproducibility.
- Create consistent relationships across entities.
- Provide cleanup hooks or dedicated namespaces.
- Avoid depending on global state or test execution order.

## 8. Reproducibility, Isolation, and Data Cleanup

### 8.1. Seeds and Run Identifiers

When using generated data, store the seed or generation configuration. Each test run should have a unique identifier to avoid collisions during parallel execution. Managed namespaces, tenants, schemas, or ID prefixes can be used.

If a test fails with a specific seed, save the seed, generator version, and configuration. The seed alone may not suffice if generation algorithms or schemas change; also record the data generation code version.

### 8.2. State Isolation

Tests should not depend on execution order or state created by other tests. Transaction rollbacks, separate databases/schemas, separate containers, dedicated tenants, or controlled reset APIs can be used. For asynchronous systems, wait for message processing to finish and verify states before cleanup.

Do not delete shared data if you do not own it or do not know the impact. Cleanup must be scoped to a specific test run ID or namespace.

### 8.3. Idempotency of Preparation Steps

Data creation scripts should behave predictably when re-run. They may create new records with distinct IDs, upsert by deterministic keys, or halt if existing data is detected. Never let re-running a script silently duplicate data or alter fixtures currently used by another test.

### 8.4. Cleanup and Leftover Data

After testing, clean up data, files, queue messages, accounts, and temporary resources per policy. If data must be retained for investigation, tag its status, restrict access, and enforce a retention limit. Leftover data can corrupt subsequent runs or inflate infrastructure costs.

### 8.5. Clocks and Time Data

For expiration, schedules, and time-based events, prefer mockable clocks or fixed timestamp data. Avoid relying on current wall time where tests only pass during specific time windows. Record timezone, format, and time source of the environment.

## 9. Data Protection and Compliance

Test data design must minimize exposure risks and impact on real users:

- Prefer synthetic or approved data.
- Never put passwords, tokens, signing keys, or secrets into fixtures or repositories.
- Mask or strip personal data from logs, screenshots, HAR files, and reports.
- Apply least privilege to test accounts.
- Separate test environments from production environments.
- Restrict outbound connections to real systems and prevent tests from creating out-of-scope real transactions.
- Define retention periods and data deletion workflows.
- Document data source, purpose, approvals, and safeguards if using processed production data.

A mock dataset can still contain sensitive information if derived from real data without removing identifiability. Evaluate data against organizational privacy and security policies rather than relying solely on a "test data" label.

## 10. Practical Examples

### Example A: Verifying Amount Limits and Rounding

An API accepts amounts from 0.01 to 1,000,000.00 in the published currency. The team creates data:

| Case | Illustrative value | Objective |
|---|---:|---|
| Below minimum | 0.00 | Confirm rejection |
| At minimum | 0.01 | Confirm acceptance |
| Just above minimum | 0.02 | Boundary check |
| Normal value | 125.50 | Verify calculation |
| Excess decimal places | 10.005 | Verify rounding/validation rules |
| At maximum | 1,000,000.00 | Confirm acceptance |
| Above maximum | 1,000,000.01 | Confirm rejection |
| Negative value | -1.00 | Confirm rejection |
| Exceeds storage type | Number with more digits than column allows | Confirm controlled error without storing corrupt data |

Beyond the response, the team reconciles the amount stored in the database, the amount sent to the provider, and the displayed amount. If systems use different units or rounding rules, verify conversions at every boundary.

### Example B: Verifying Date and Time Data

A promotion is active from 00:00 on the start date until before 00:00 on the end date in Vietnam time. The team creates timestamps right before, exactly at, and right after both milestones; end-of-month dates; February 29; corresponding UTC timestamps; and timestamps missing offsets.

Expected results must clearly state whether timestamps are evaluated in UTC or local time, and whether the end boundary is inclusive or exclusive. Use a fixed clock so results do not depend on actual execution time.

### Example C: High-Volume Data for Transaction History

A transaction history query service must support customers with anywhere from a few transactions to millions of transactions. The team generates synthetic data with:

- Many customers having varying transaction counts.
- A small group of customers with very large histories to test hot keys.
- Completed, pending, cancelled, and refunded statuses.
- Timestamps spanning multiple months/years.
- Diverse metadata sizes and transaction descriptions.
- Transactions distributed across peak hours and weekdays/weekends.

The team measures query latency percentiles, throughput, database resources, index sizes, and last-page generation time. Results are compared against agreed targets. Data is not merely cloned from one customer, as that fails to simulate real query distributions.

### Example D: Verifying Inventory Under Concurrent Buyers

Stock has one unit left. The team sends multiple concurrent order requests from distinct accounts, all purchasing the last unit. After execution, confirm only the policy-compliant number of orders are accepted, inventory is non-negative, and no accepted orders exceed available quantity.

Save seed, worker count, start timestamp, concurrency level, and individual request outcomes. If the system uses queues or locks, collect traces and logs to analyze processing order. Re-run in an isolated environment to avoid affecting other teams' data.

### Example E: Invalid Data During File Import

A CSV import feature accepts customer lists. Create files with missing headers, blank lines, duplicate identifiers, malformed dates, Unicode characters, oversized fields, and valid rows interspersed with error rows. Confirm the system reports line-level errors, does not import corrupt data, and follows partial-processing or all-or-nothing file policies.

If partial import is allowed, clarify transaction rules: are valid rows saved or is the whole file rolled back. Verify error reports do not leak sensitive data and can link back to source lines.

## 11. Test Dataset Specification Template

The following template can describe a dataset before creation:

~~~yaml
dataset:
  id: DATA-ORDERS-BOUNDARY-01
  purpose: "Verify order quantity and total amount limits"
  owner: "Order service test owner"
  version: 1

source:
  type: synthetic
  generator: "order-data-generator"
  generator_version: "1.2.0"
  seed: 41027

scope:
  entities:
    - customer
    - product
    - order
    - order_item
  record_profile:
    customers: 100
    products: 40
    orders: 5000
    order_items: 18000

partitions:
  - name: "valid-normal"
    description: "Standard valid orders"
  - name: "boundary-min-max"
    description: "Quantities and totals at limits"
  - name: "invalid-reference"
    description: "Non-existent product or customer IDs"
  - name: "duplicate-and-concurrent"
    description: "Repeated requests and concurrent updates"

constraints:
  - "Every valid order_item references an existing order and product"
  - "Monetary data uses decimal per business rules"
  - "No real personal data is used"

cleanup:
  namespace: "test-run-specific"
  policy: "Delete upon completion; retain sanitized artifacts"
~~~

This template illustrates how to describe origin, generator version, seed, scale, partitions, and constraints. Actual datasets must add field definitions, distributions, relationships, expected results, and post-load verification steps.

## 12. Data Plan Template for High-Volume Testing

A volume/load test plan should specify the following parameters:

| Field | Content to specify |
|---|---|
| Objective | Evaluate volume, load, stress, spike, soak, or scalability |
| Environment | Version, configuration, topology, resources, and differences from production |
| Data scale | Record count, storage size, relationship counts, and accumulation span |
| Distribution | Counts by tenant, status, time, size, and access frequency |
| Load model | Requests/second, concurrency, read/write ratio, spikes, and duration |
| Cache state | Warm, cold, or mixed; preparation and verification method |
| Pass criteria | p95/p99, throughput, error rate, resources, data correctness |
| Evidence | Scripts, seeds, logs, metrics, traces, reconciliation results, and run timestamp |
| Safety | Load limits, accounts, network, data, and stop conditions |
| Cleanup | How to stop load, delete data, release resources, and retain artifacts |

Pass criteria must be agreed upon before running. For example, requiring p95 below a threshold is only meaningful when sample size, load profile, measurement duration, configuration, and error rate are known. Do not compare two runs if data, caches, or resources differ significantly without explanation.

## 13. Verifying Dataset Correctness

Before using data to draw conclusions about the product, verify that the data itself was generated properly:

- Total record counts and per-partition counts match configuration.
- Primary keys are unique and foreign keys are valid in partitions expected to be valid.
- Status ratios, missing values, and field sizes match the designed distribution.
- Timestamps, timezones, and event ordering follow rules.
- Error cases violate only the intended conditions.
- Data contains no out-of-scope secrets or personal information.
- Generator, seed, version, and configuration are saved for reproducibility.
- Post-load data is reconciled against source data or expected statistics.

A buggy generator can produce misleading test results. For instance, if a generator accidentally assigns all orders to one customer, queries and indexes will behave differently from reality; if foreign keys are broken, tests may fail due to setup data rather than product bugs.

Include independent sanity checks before running the main workload. For large datasets, use statistics, checksums, row counts, and selective sampling to verify quality without manually inspecting the entire set.

## 14. Reading Results and Investigating Data-Related Failures

When a test fails, before concluding the product has a bug, check:

1. Do input data match the configuration and seed?
2. Was initial state created and verified properly?
3. Did the test run use a dedicated namespace?
4. Did other tests or background processes modify the data?
5. Did the generator or migrations change between runs?
6. Are there differences in data types, collation, timezone, or database versions?
7. Does the bug reproduce when run on the same data in an isolated environment?

If a failure occurs only with one seed, save the seed and minimal reproducing data. If a failure occurs only at high volume, identify the trigger threshold, relevant distributions, resources, and accumulation duration. If a failure involves concurrency, save execution schedules or traces sufficient to analyze ordering.

Do not delete failed data before collecting necessary evidence. However, retention must follow security policies and storage limits; a sanitized minimal copy can be created for investigation.

## 15. Common Mistakes

- **Using only normal valid data:** misses boundaries, errors, and abnormal states.
- **Choosing arbitrary boundary values:** not grounded in actual requirement or storage type limits.
- **Confusing missing field with null or empty:** fails to test proper request semantics.
- **Testing only individual fields in isolation:** overlooks multi-field rules and constraints.
- **Cloning one record to build large datasets:** fails to simulate real distributions, relationships, and access patterns.
- **Not saving seed or generator version:** bugs cannot be reproduced once the generator changes.
- **Using production data arbitrarily:** creates privacy, security, and compliance risks.
- **Not isolating data between tests:** parallel runs cause conflicts or order-dependent results.
- **Not validating data after loading:** generator bugs are mistaken for product defects.
- **Measuring only average latency:** ignores tail latency, error rates, and resource usage.
- **Not specifying cache state:** performance results across runs cannot be compared.
- **Not cleaning up data and resources:** causes leaks, increases costs, and affects subsequent runs.
- **Retrying operations with side effects without checking idempotency:** can create duplicate transactions or records.
- **Not recording expected results for invalid data:** unclear whether the system should reject, skip, or partially process per requirements.

## 16. Test Data Design Checklist

### Before Creating Data

- [ ] Test objectives and risks to verify are clear.
- [ ] Business rules, data types, limits, and relationships have been identified.
- [ ] Valid, invalid, and abnormal partitions have been listed.
- [ ] Boundary values are selected on both sides of limits.
- [ ] Null, missing, empty, and wrong-type cases are distinguished.
- [ ] Critical field combinations and states have been considered.
- [ ] Scale, distribution, and load models are well-grounded.
- [ ] Data source, privacy, and safeguard measures are approved.

### When Creating and Preparing Data

- [ ] Data has managed seeds, generator versions, or fixtures.
- [ ] Valid data relationships and invariants are maintained.
- [ ] Error data violates only intended conditions.
- [ ] Large data has representative distributions and sizes.
- [ ] Test runs have namespaces or isolation mechanisms.
- [ ] Data creation scripts behave predictably when re-run.
- [ ] Secrets and personal data are protected.
- [ ] Post-load data is checked for counts, relationships, and statistics.

### During Execution and Completion

- [ ] Version, environment, configuration, seed, and cache state are recorded.
- [ ] Expected results and pass criteria are defined upfront.
- [ ] Results include correctness, errors, latency, and resources when applicable.
- [ ] Failures are linked to specific data and runs.
- [ ] Evidence is sanitized and stored in the proper location.
- [ ] Data, queues, files, and temporary resources are cleaned up per policy.
- [ ] Datasets retained for investigation have an owner and expiration date.

## Conclusion

Designing data for boundary, error, and high-volume cases must be grounded in business rules, risks, and operational characteristics. Equivalence partitioning paired with boundary value analysis helps select inputs likely to expose bugs; invalid data and abnormal states verify rejection, recovery, and invariant protection; high-volume data must reflect scale, distribution, concurrency levels, and accumulation duration. When data has clear provenance, seeds, versioning, isolation, quality checks, and cleanup, test results are easier to reproduce, easier to investigate, and far more valuable for quality decisions.
