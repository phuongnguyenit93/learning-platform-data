# Generating Synthetic Data Instead of Relying on Copies of Real Data

**Chapter:** Test Data  
**Module:** VALIDATION_TESTING_FUNDAMENTALS

## Learning Objectives

After this lesson, learners can:

1. Explain the role of test data and the risks of copying real data into development or test environments.
2. Distinguish synthetic data, scenario-based mock data, masked data, pseudonymized data, and anonymized data.
3. Identify required data from business rules, states, relationships, permissions, and test case risks.
4. Create synthetic data with structure, consistency, and realism suited to test objectives.
5. Use fixtures, factories, builders, fixed seeds, and data generators to produce reproducible data.
6. Cover valid data, invalid data, boundary values, rare states, large volumes, and concurrency scenarios.
7. Manage data lifecycle, isolation, cleanup, and parallel execution without exposing real data.
8. Evaluate limitations of synthetic data and choose ways to supplement evidence when data close to real operations is needed.

## 1. Why Does Test Data Matter?

A test case can have clear execution steps yet still be unreliable if its input data is unsuitable. For instance, if you want to verify a customer receives a Gold-tier discount, yet the dataset contains only Standard-tier customers, the test cannot verify the target rule.

Data determines which branches execute, which states are created, which calculations run, and which results can be observed. A good dataset should:

- Match the structure and data types required by the system.
- Satisfy or intentionally violate the business rules under test.
- Maintain consistent relationships across entities.
- Be reproducible when re-running the test.
- Be isolated so one test does not alter another test's results.
- Have size and distribution suited to the objective.
- Avoid exposing personal information, secrets, or unnecessary business data.

Many teams copy real production data because it appears authentic and already exists. Doing so can bring along identifying details, transaction histories, tokens, private notes, and other sensitive data. It also tends to yield huge datasets that are hard to control, hard to reset, and lacking required boundary cases.

**Synthetic data** is data purposefully created for testing based on schemas, rules, distributions, or scenarios to evaluate, rather than taking raw records of real users. Synthetic data can be crafted manually for a specific scenario or generated automatically via factories, builders, generators, or dedicated tools.

The goal is not to make data look like a specific real customer. The goal is to create data sufficiently representative of the behavior under test while remaining safe, repeatable, and controllable.

## 2. Why Should You Not Rely on Copies of Real Data?

Copying real data into test environments can introduce several problems at once.

### 2.1. Privacy and Security Risks

A database copy may contain:

- Full names, addresses, emails, phone numbers.
- Account details, identity numbers, personal profiles.
- Purchase, payment, or activity histories.
- Conversation contents, support notes, and attachments.
- Tokens, cookies, API keys, or authentication data if export processes are poorly controlled.
- Internal information, contract pricing, or sensitive business data.

Hiding names or swapping emails does not necessarily eliminate identifiability. A combination of attributes such as date of birth, region, occupation, and transaction timestamp can still identify an individual. Real data may also surface in logs, screenshots, exported files, or CI artifacts.

### 2.2. Copies Often Fail to Represent Cases Needed for Testing

Production data reflects what happened historically, not necessarily everything tests require:

- No customer sitting right at a membership-tier threshold.
- No transactions in rare states.
- Missing `null`, empty, overlong, or out-of-range values.
- Missing special permission combinations.
- Inability to reproduce error states or timeouts deterministically.
- Data distributions unsuited for load scenarios.

Tests tied to a copy may pass today and fail tomorrow once data mutates.

### 2.3. Hard to Reproduce and Isolate

A real user might buy more items, change an address, or close an account. An order may transition states due to background jobs. When multiple tests share one record, outcomes depend on execution order and timing.

Resetting an entire large copy is also slow and can disrupt multiple teams. A test expecting a `PENDING` order may fail when a previous job moved that record to `PAID`.

### 2.4. Costly and Creates Operational Dependencies

Exporting, transferring, sanitizing, syncing, and refreshing production data demands procedures, permissions, time, and monitoring. A compact synthetic dataset managed as code or fixtures is usually easier to spin up and portable across environments.

### 2.5. Real Data Can Mask Defects

A system may already be tuned around or accidentally coupled to quirks of existing data. Running only against familiar data can miss defects involving:

- Unicode strings or special characters.
- `null` values, missing fields, or unusual formats.
- Long, duplicate, or out-of-order IDs.
- Dates in different timezones.
- Data whose relationships violate code assumptions.
- High volumes or skewed distributions.

Synthetic data lets you create these situations intentionally.

## 3. Distinguishing Data Types

Not all data lacking real names is synthetic data. Distinguish origin and transformation methods.

| Data Type | How It Is Formed | Strengths | Limitations |
|---|---|---|---|
| **Synthetic data** | Newly generated from rules, schemas, distributions, or scenarios | Intentional, reproducible, supports boundaries and faults | May lack representativeness if generation model is too simple |
| **Fixture / scenario data** | Small, predefined dataset for a test or test group | Readable, stable, explainable | Does not scale to all volumes or combinations |
| **Factory / builder data** | Constructs objects from overridable defaults | Reduces duplication, flexible, easy to create variants | Overly clever factories can obscure true state |
| **Masked data** | Replaces selected fields in source data | Can preserve partial structure or distribution | Cross-field relations may leak identity or turn inconsistent |
| **Pseudonymized data** | Replaces identifiers with codes while remaining linkable via table/key | Useful in controlled analytical workflows | Can still constitute personal data if linkable or re-identifiable |
| **Anonymized data** | Transformed so individuals are no longer identifiable per applicable standards | Reduces privacy risk | Hard to guarantee absolutely; combinations and external sources pose re-identification risk |
| **Production copy** | Exact or near-exact copy of operational data | Realistic structure and distribution | Privacy risks, hard to reset, carries sensitive data, hard to control |

### 3.1. Masking Does Not Equal Synthetic

For instance, replacing a real email with `user001@example.test` is masking one field. If the entire record, transaction history, address, notes, and cross-record links stay intact, the data still originates from a real person.

### 3.2. Pseudonymization Does Not Erase Identifiability

If a mapping table still connects pseudonymous codes to real customers, individuals can still be identified by anyone holding that table or via linked sources. Do not treat pseudonymized data as synthetic data.

### 3.3. Synthetic Data Also Needs Evaluation

Data generated by models trained on real data is not automatically safe. If a model memorizes or reproduces rare records, outputs can leak sensitive details. Synthetic data must be designed and evaluated to avoid duplicating raw examples, secrets, or identifying attributes.

## 4. Deriving Required Data from Test Cases

Do not generate data first and then look for tests to use it. Start from the behavior to verify.

### 4.1. From Objective to Data

For each test case, identify:

1. Which business entities participate?
2. Which fields influence the decision?
3. What is the initial state?
4. What are the relationships across entities?
5. Which values are valid, invalid, and at boundaries?
6. Are specific roles, permissions, or tenants involved?
7. Is historical data or prior state needed?
8. Are time, timezone, locale, or event ordering involved?
9. Should data be retained, altered, or cleaned up afterward?

### 4.2. Create Minimal Yet Sufficient Data

Example test calculating a Gold-member discount:

- One customer in Gold tier.
- One product with a defined price.
- One cart with a specific quantity.
- One active discount campaign.
- One known tax/fee configuration.

There is no need to generate thousands of customers when a test verifies a formula for one scenario. Minimal data keeps tests readable and failures easy to diagnose.

### 4.3. Separate Background Data from Test-Specific Data

- **Reference/seed data:** catalogs, roles, currencies, configurations, or status codes needed across many tests.
- **Test-specific data:** customers, orders, transactions, and records created to test a single scenario.

Background data should be stable, versioned, and seeded via controlled scripts. Test-specific data should be created in setup and cleaned up in teardown or tagged per test run.

## 5. Creating Structured and Consistent Synthetic Data

Data can be type-valid yet invalid in business terms. For example, an order references a non-existent customer; a payment uses a different currency than its order; or a `SHIPPED` order lacks a shipping address.

### 5.1. Respect Schemas and Data Constraints

Check:

- Data types, lengths, and formats.
- Required fields, nullability, and defaults.
- Unique constraints.
- Foreign keys and relationships.
- Enums or allowed value sets.
- Date rules and chronological order.
- Decimal precision and measurement units.

### 5.2. Respect Business Invariants

Examples:

- Contract end date is not before start date.
- Order total equals line items, fees, taxes, and discounts per rules.
- Inventory quantity is non-negative.
- A `REFUNDED` transaction links to a captured transaction.
- A user in Tenant A does not reference private data in Tenant B.
- An expired token cannot be used as an active token.

### 5.3. Create Related Data Around a Scenario

Instead of generating tables independently, build a semantically cohesive scenario:

~~~text
Scenario: paid order
  Customer:
    id: customer-test-001
    tier: GOLD
    active: true
  Product:
    id: product-test-001
    unit_price: 200000
    available_quantity: 5
  Order:
    id: order-test-001
    customer_id: customer-test-001
    status: PAID
    currency: VND
    quantity: 2
  Payment:
    id: payment-test-001
    order_id: order-test-001
    status: CAPTURED
    amount: 400000
    currency: VND
~~~

Values are illustrative only. When taxes, fees, or promotions apply, compute totals per confirmed rules. Scenarios make relationships across objects clear and prevent disconnected records.

### 5.4. Do Not Force All Tests onto One Giant Dataset

One dataset shared across every test quickly grows confusing and introduces hidden dependencies. Create small objective-driven scenarios, reuse builders or factories to cut duplication, and share only truly immutable baseline data.

## 6. Generating Data Covering Critical Cases

Good synthetic datasets are not limited to "clean" records. They must represent risk-bearing partitions, boundaries, and states.

### 6.1. Equivalence Partitioning

For a quantity field from 1 to 100:

| Partition | Example Value | Expected |
|---|---:|---|
| Below valid range | 0 | Reject |
| Inside valid range | 25 | Accept if stock suffices |
| Above valid range | 101 | Reject |
| Wrong type | `abc` | Validation error |
| Missing/null | `null` | Reject per contract |

Pick representatives from each partition to minimize test count while verifying the rule.

### 6.2. Boundary Values

For range 1 to 100, create 0, 1, 2, 99, 100, and 101. For effective dates, create instants just before, at, and after thresholds. For strings, test max lengths and Unicode characters. For currency, test smallest minor units and rounding rules.

### 6.3. States and State Transitions

Create data for:

- `DRAFT`, `PENDING`, `APPROVED`, `DECLINED`, `CANCELLED`.
- Expired and active states.
- Processed and unprocessed states.
- Held resources and released resources.
- Authorized and unauthorized states.
- Soft-deleted and active records.

Do not create each state only in isolation; create state-and-event pairs to verify both valid and invalid transitions.

### 6.4. Fault and Abnormal Data

Examples:

- Empty strings, whitespace, control characters.
- Combining Unicode, emojis, accented characters.
- Negative numbers, huge numbers, many decimal places.
- Invalid timestamps or differing timezones.
- Non-existent, duplicate, or malformed IDs.
- Payloads missing fields, with extra fields, or violating schemas.
- Empty files, oversized files, mismatched extensions and content.

Abnormal data must stay within safe bounds—never introduce genuinely malicious code or payloads harmful to shared environments.

### 6.5. Rare Data and Condition Combinations

Some defects appear only when conditions combine, such as:

- A Gold customer using a discount code on its exact expiration date.
- A multi-line order where one item goes out of stock during checkout.
- A locked account that still holds an active session.
- Duplicate callbacks arriving after an order was cancelled.
- Two buyers reserving the last item simultaneously.

You do not need every combination. Use decision tables, pairwise testing, or risk-based prioritization to pick a representative set.

## 7. Methods for Generating Synthetic Data

### 7.1. Fixed Fixtures

A fixture is a predetermined dataset suited for tests needing clarity and high repeatability.

Advantages:

- Easy to read and review.
- Stable outcomes.
- Well-suited for critical business tests.

Limitations:

- Repetitive and hard to scale to many records.
- Can miss variants if fixtures contain only happy paths.
- Static data requires updates whenever schemas change.

### 7.2. Factories and Builders

Factories create objects with valid defaults; builders let tests declare scenario-critical attributes.

Pseudocode example:

~~~typescript
const customer = customerFactory()
  .withTier("GOLD")
  .active()
  .build();

const order = orderBuilder()
  .forCustomer(customer)
  .withItem(product, 2)
  .withStatus("PENDING_PAYMENT")
  .build();
~~~

Defaults should produce a valid entity. Tests override only fields relevant to the objective. Avoid factories that silently spawn extra entities or hidden side effects obscured from the reader.

### 7.3. Rule-Based Generators

Generators produce diverse values obeying domains and constraints:

- Emails in test-reserved domains.
- Dates within a specified interval.
- Quantities in valid ranges.
- Names and Unicode strings from synthetic dictionaries.
- Parent–child relationships with consistent IDs.

Generators must validate outputs against schemas and invariants. A naive random generator does not guarantee valid data without enforcing constraints.

### 7.4. Property-Based Testing

Property-based testing generates many inputs to verify a general property rather than a single concrete example.

Example properties:

- Total amount is non-negative for every valid cart.
- Post-order quantity never violates stock rules.
- Reapplying the same idempotency key never creates an extra transaction.
- Normalized strings never lose valid characters.

When an input fails a test, frameworks can shrink the data to find the simplest failing case. Save both the seed and failing example to re-run.

### 7.5. Distribution-Based Data Generation

For performance or volume testing, data needs appropriate counts and distributions:

- Counts of customers, orders, and products.
- Order status ratios.
- Average and maximum line-item counts.
- Creation-date and history distributions.
- Duplicate rates or skew across tenants.

Do not generate identical records if real workloads have diversity. Base distributions on test goals and authorized aggregate statistics—no copying of personal records is needed.

### 7.6. Combining Multiple Methods

A typical test suite combines:

- Fixed fixtures for core scenarios.
- Factories/builders to create baseline data and linked entities.
- Generators to create variants and boundaries.
- Property-based tests to verify universal invariants.
- Large synthetic datasets to evaluate performance.

## 8. Achieving Realism Without Copying Real Users

Synthetic data should be close enough to real rules and structures to uncover defects. Yet "realistic" does not mean copying an actual person.

### 8.1. Use Test-Reserved Domains

- Emails use test-reserved domains like `example.test` per environment config.
- Phone numbers use test-designated ranges or unreachable mock numbers.
- Addresses are fictional and unlinked to real individuals.
- Accounts use test usernames and identifiers.
- Attachments hold synthetic content, never real records.

Where formats or checksums must be valid, generate structurally valid values that point to no real identity. Ensure the test environment blocks unintended outbound emails, SMS, or payments.

### 8.2. Preserve Meaningful Distributions and Correlations

For example, Gold customers usually have more orders than brand-new accounts. If a generator creates every Gold customer with zero orders, the data may satisfy the schema yet fail to reflect rules under test.

Preserve high-level correlations:

- New accounts have short histories.
- Completed orders have matching timestamps and payment references.
- Refund transactions link to capture transactions.
- Discontinued products do not receive new orders.

There is no need to copy exact values or event histories from a real customer. Generate relationships from business rules.

### 8.3. Controlled Synthetic Data for AI/ML

If data is generated by models or algorithms trained on real data:

- Evaluate memorization of rare records.
- Check whether outputs reconstruct identifiers or secrets.
- Never feed sensitive data into unapproved prompts or external services.
- Assess distribution bias and underrepresented groups.
- Document generation methodology and usage boundaries.

Synthetic does not automatically mean safe, representative, or unbiased.

## 9. Practical Example: Creating a Synthetic Dataset for Purchasing

### 9.1. Test Objectives

Verify ordering rules:

1. Active customers can order in-stock products.
2. Gold members receive policy discounts.
3. Orders move to `PAID` only when the sandbox gateway confirms.
4. Retries do not create duplicate charges.
5. Orders never oversell stock.

### 9.2. Scenario List

| Scenario | Customer | Product stock | Payment | Objective |
|---|---|---:|---|---|
| S1 | GOLD, active | 5 | APPROVED | Happy path and discount |
| S2 | STANDARD, active | 5 | APPROVED | No Gold discount applied |
| S3 | GOLD, active | 0 | Not called | Out of stock |
| S4 | GOLD, active | 5 | DECLINED | Payment declined |
| S5 | GOLD, active | 5 | Post-processing timeout | Reconciliation, no duplicate charge |
| S6 | GOLD, locked | 5 | Not called | Locked account prevented from ordering |

Scenarios use freshly generated IDs, names, emails, and transaction references for the test environment. No real customers or transactions need to be copied.

### 9.3. JSON Data Example

~~~json
{
  "scenarioId": "ORDER-GOLD-APPROVED-001",
  "customer": {
    "id": "cust-test-001",
    "email": "gold-buyer-001@example.test",
    "tier": "GOLD",
    "status": "ACTIVE"
  },
  "product": {
    "id": "prod-test-001",
    "unitPrice": 200000,
    "currency": "VND",
    "availableQuantity": 5
  },
  "cart": {
    "items": [
      {
        "productId": "prod-test-001",
        "quantity": 2
      }
    ],
    "promotionCode": "GOLD-TEST-10"
  },
  "payment": {
    "provider": "SANDBOX",
    "result": "APPROVED",
    "idempotencyKey": "order-test-run-001"
  }
}
~~~

### 9.4. Pre-Execution Data Checks

Before executing, verify:

- Customer ID is unique within the test namespace.
- Email uses a test domain and does not send externally.
- Product exists with sufficient quantity.
- Promotion code is configured for the right tier and validity window.
- Currency and monetary units are consistent.
- Expected total is computed independently per approved rules.
- Idempotency key is unused by any other test.
- Gateway endpoint points to the sandbox.

### 9.5. Expected Results and Evidence

For S1:

- Order created with the right customer and product.
- Price, discount, and total match expectations.
- Sandbox gateway returns `APPROVED`.
- One payment transaction linked to the order.
- Order transitions to `PAID`.
- Stock decremented exactly once.
- Contract events and notifications emitted accurately.

For S5:

- Timeout response is not immediately treated as transaction failure.
- System queries by idempotency key or transaction reference.
- Exactly one successful charge exists.
- Order reaches the proper final state after reconciliation.

## 10. Reproducibility and Controlling Randomness

Random data helps expand coverage of variants, yet without seed control, failing tests can be hard to reproduce.

### 10.1. Fixed Seeds

A seed initializes a pseudo-random generator. Using the same seed and algorithm reproduces the same sequence under identical conditions.

~~~typescript
const seed = 481516;
const random = createSeededRandom(seed);
const customer = customerFactory({ random }).build();
const cart = cartFactory({ random, customer }).build();
~~~

When a test fails, record the seed, generator version, configuration, and scenario ID. Never log merely "random test failed."

### 10.2. Reproducibility Also Depends on Environment

The same seed does not guarantee identical outputs if:

- Generator library version changes.
- Random call order changes.
- Timezone or locale differs.
- System clock shifts.
- Background data or schemas differ.
- Parallel tests share a generator.

Therefore, save both the seed and relevant versions, configuration, and background data. For critical business tests, prefer fixtures or scenarios with fixed values.

### 10.3. Controlling Time

Avoid relying on current machine time for all tests. Use simulated clocks or fixed timestamps when testing:

- Token expiration.
- Promotion start/end dates.
- Billing cycles.
- Day transitions and timezones.
- Retention windows or SLAs.

If real scheduler behavior must be tested, keep dedicated tests with controlled clocks and environments.

## 11. Isolating Data Across Tests and Runs

### 11.1. Use Dedicated Namespaces

Tag identifiers by test run, such as:

- `run-20261214-order-001`
- Dedicated test tenants or accounts.
- Prefixes for object storage and queues.
- Tags on suite-created records.

IDs should be unique within the system and contain no real personal info.

### 11.2. Avoid Order Dependencies

Each test must prepare the data it needs. Never assume:

- A previous test created the customer.
- Another test left stock untouched.
- Background jobs have not processed events yet.
- The database remained clean since the last run.

If sharing baseline data, keep it immutable while tests run and isolate newly written data per test.

### 11.3. Parallel Execution

When multiple workers or test processes run concurrently:

- Use isolated IDs and namespaces.
- Avoid mutating the same record.
- Use transactions or isolated API setup where appropriate.
- Prevent Test A's cleanup from deleting Test B's data.
- Limit shared resources like accounts, mailboxes, and sandbox quotas.
- If testing race conditions, design dedicated contention tests with barriers and explicit expectations.

### 11.4. Cleaning Up Data

Cleanup should:

1. Capture evidence first.
2. Identify exact entities created by the test.
3. Clean up in dependency and foreign-key order.
4. Handle pending messages/jobs per procedure.
5. Log cleanup errors separately.
6. Never delete shared data or data outside the namespace.

Some side effects—like sandbox emails or audit events—cannot be deleted. Use dedicated sinks or mark test records rather than assuming everything rolls back.

## 12. Managing Data for Different Test Types

| Objective | Required Data Characteristics | Suitable Generation Approach |
|---|---|---|
| Functional | Valid, invalid, boundary values, and states | Fixtures, builders, generators |
| Integration | Consistent IDs and relations across components | Scenario factories, seeds, setup APIs |
| E2E | Accounts, business data, and sandbox dependencies | Journey-based fixtures, isolated namespaces |
| Security | Roles, permissions, tenants, tokens, and access states | Synthetic accounts per permission matrix |
| Performance | Volume, distributions, and correlations near target workload | Bulk generators, distribution-driven seeds |
| Recovery | Mid-flight states, duplicate events, timeouts, incomplete data | Fault scenarios, event fixtures, generators |
| Compatibility | Supported locales, encodings, timezones, devices, formats | Multilingual, date/time, and format datasets |
| Accessibility/usability | Representative content, roles, labels, states, and tasks | User-journey scenarios |

No single dataset fits every test type. Maintain compact datasets for functional tests, relational sets for integration, distributed datasets for performance, and role-based datasets for security.

## 13. When Might Data Close to Production Be Needed?

Some risks depend on operational scale, distribution, or quirks. Synthetic data may not yet model every correlation or skew in real data.

First, try:

- Generating synthetic distributions from authorized aggregate statistics.
- Creating rare relationships and states from rules.
- Generating large datasets with intentional scale and skew.
- Comparing behaviors and aggregate metrics against target thresholds.
- Using canaries, synthetic monitoring, or safe production experiments where appropriate.

If a project genuinely needs source data close to production, that requires a separate governance decision: approval workflows, privacy/security assessment, field minimization, verified masking/transformation, access control, retention limits, and re-identification reviews. Masking a couple of fields does not automatically make data safe.

Within the scope of this lesson, synthetic data is the default choice for designing test cases and populating environments. Any exception using source data must be reviewed and approved by authorized personnel under organizational policy.

## 14. Common Mistakes When Generating Synthetic Data

| Poor Practice | Consequence | Improvement |
|---|---|---|
| Generating random data without constraints | Records violate schemas or invariants | Generate per schema and domain rules |
| Using one fixture for every test | Missed branches and hidden coupling | Build objective-specific scenarios |
| Factories creating too many side effects | Hard to understand setup and clean up | Keep factories simple, declare relations explicitly |
| Not saving seeds | Failures cannot be reproduced | Save seed, generator version, and config |
| Generating only happy paths | Missed boundaries and error states | Add partitions, boundaries, and risk scenarios |
| Taking real data and renaming only names | Still re-identifiable or leaky | Generate fresh from rules; evaluate transformations |
| Data inconsistent across services | Tests fail in setup, not target behavior | Use scenario builders and verify relations |
| Sharing records across parallel tests | Races and flaky outcomes | Dedicated namespaces, IDs, and data |
| Overly broad cleanup | Deletes another test's data | Tag owner/run ID and clean within scope |
| Sending real email/SMS from mock data | Impacts external parties outside test scope | Use sinks, sandboxes, and block outbound by default |
| Large dataset with unrealistic distribution | Unrepresentative performance results | Model workload and distributions |
| Assuming synthetic is always safe | Can leak data if generator memorizes source | Audit sources, methods, and outputs |

## 15. Checklist for Creating and Using Test Data

### Before Creation

- [ ] Test objective and preconditions are clear.
- [ ] Schemas, relationships, and invariants are defined.
- [ ] Baseline data and test-specific data are distinguished.
- [ ] Valid, boundary, invalid, and rare-state values are identified.
- [ ] Fixture, factory, builder, or generator approach is chosen.
- [ ] No real personal data needs copying for the scenario.

### During Creation and Execution

- [ ] Data has unique IDs and consistent relationships.
- [ ] Emails, phone numbers, and addresses belong to test-reserved ranges.
- [ ] No real credentials, tokens, or secrets are included.
- [ ] Seeds and generator versions are recorded when randomness is used.
- [ ] Data is isolated across tests and test runs.
- [ ] Dependencies use sandboxes or safe sinks.
- [ ] Assertions verify both data and required behaviors.

### After Execution

- [ ] Evidence is saved prior to cleanup.
- [ ] Cleanup affects only test-created data.
- [ ] Cleanup failures are logged separately.
- [ ] Baseline datasets are versioned and reproducible.
- [ ] Representativeness limitations are documented in reports.

## 16. Practice Exercises

### Exercise 1 — Design Data for Membership Tier Rules

**Scenario:** Silver members get 5% off, Gold members get 10% off; a minimum order of 200,000 VND is required to apply the code. Create synthetic scenarios to test these rules.

**Suggested Answer:**

- Silver with 200,000 total: verify 5% discount.
- Gold with 200,000 total: verify 10% discount.
- Gold with 199,999 total: verify ineligibility.
- Standard with 200,000 total: verify no member discount.
- Gold with expired code: verify code rejection.
- Gold with exhausted code quota: verify usage limit.

Each scenario uses unique customer IDs, order IDs, and test codes; expected results are computed independently from approved rules.

### Exercise 2 — Distinguish Synthetic and Masked Data

**Scenario:** A team exports the real database, replaces names and emails with fake strings, yet leaves addresses, order histories, and support notes intact.

Is this synthetic data? State the risks and improvements.

**Suggested Answer:**

This is primarily partially masked data, not true synthetic data. Remaining fields and attribute combinations can still identify users or disclose sensitive details. Generate fresh customers, orders, addresses, and support notes from schemas/rules; if distributions are needed, use authorized aggregate statistics and review re-identification risks.

### Exercise 3 — Reproduce a Failure from Random Data

**Scenario:** A property-based test fails on a random cart, yet the next run does not reproduce it.

List what information to save and how to reproduce it.

**Suggested Answer:**

- Seed and generator/framework version.
- Scenario ID and shrunk failing input.
- Build/commit, config, locale, timezone, and clock.
- Operation or event ordering if concurrency applies.
- Logs/traces and expected result.
- Create a fixed fixture from the failing input to reproduce deterministically; retain the property test to keep exploring.

### Exercise 4 — Create Data for Concurrency Testing

**Scenario:** Stock has one unit left. Two buyers simultaneously submit requests to reserve the item.

Describe the data to create, execution approach, and invariants to verify.

**Suggested Answer:**

- Two independent synthetic customers, two separate carts, one product with `stock = 1`.
- Use a barrier so both requests start nearly simultaneously.
- Record request IDs, order IDs, reservation IDs, and timestamps.
- Invariants: at most one reservation succeeds; no negative inventory; the other order receives an out-of-stock outcome or appropriate state; do not charge the unallocated buyer per rules.

## 17. Self-Check Questions

**Question 1.** What is synthetic data?  
**Answer:** Data newly generated from schemas, rules, distributions, or scenarios for testing, without copying raw records of real users.

**Question 2.** Does swapping names and emails in a database copy turn it into synthetic data?  
**Answer:** No. That is masking selected fields; remaining attributes and links still trace back to real people and create identification risk.

**Question 3.** Why must data preserve business relationships and invariants?  
**Answer:** So tests run on valid or intentionally designed fault states, avoiding failures caused by inconsistent setup.

**Question 4.** What is the purpose of a seed?  
**Answer:** It allows regenerating the same pseudo-random data sequence under identical conditions; generator version and config must also be saved.

**Question 5.** When should you use fixtures vs. generators?  
**Answer:** Fixtures suit critical scenarios needing clarity and stability; generators suit creating many variants, boundary data, or constraint-obeying large volumes.

**Question 6.** Is synthetic data always safe?  
**Answer:** No. Sources and generation methods must be reviewed; models trained on real data can memorize or leak sensitive details.

**Question 7.** Why are separate namespaces needed when running in parallel?  
**Answer:** So tests do not overwrite, delete, or mutate one another's data, preserving stability and reproducibility.

## Key Takeaways

Test data dictates which branches run and what evidence can be gathered. Generate synthetic data from schemas, business rules, and test objectives; preserve appropriate relationships, invariants, distributions, and states. Use fixtures for critical scenarios, factories/builders for related objects, generators and property-based testing for variants, and seeds for reproducibility.

Never equate masking or pseudonymization with synthetic data, and never assume synthetic data is automatically safe. Isolate data by test run, use test endpoints/sinks, save evidence before cleanup, and document representativeness limitations. Good data keeps tests safe, repeatable, diagnosable, and proactive in covering scenarios that production copies might miss.
