# Choosing Appropriate Factors, Values, and Abstraction Levels

A feature often accepts multiple parameters simultaneously. The outcome may depend on user role, account status, product type, region, payment method, configuration, or existing data. Testing each parameter in isolation risks missing defects that appear only when two or more factors combine. Testing every possible value quickly causes case counts to explode and become hard to maintain.

Combinatorial test design solves this problem by selecting a set of factors, defining representative values for each factor, and generating combinations with an explicit coverage target. Test suite quality depends on choosing the right **factors to test, meaningful values, and an appropriate abstraction level**. A combination-generation algorithm cannot fix an incomplete or flawed parameter model.

Within `VALIDATION_TESTING_TEST_DESIGN`, this selection must align with requirements, business rules, equivalence partitioning, boundary values, and risk. Each resulting combination must become a test case with clear data, expectations, and traceability links.

## 1. Distinguishing Factors, Values, and Combinations

In a combinatorial test model, the fundamental concepts are:

- **Factor:** an input variable or condition that can influence the behavior under test.
- **Value (*level*):** a specific choice or representative class that a factor can take.
- **Combination:** a tuple consisting of one selected value for each factor within a test case's scope.
- **Constraint:** a rule defining which combinations are valid, impossible, or unnecessary to execute.
- **Coverage criterion:** the level of interaction to verify, such as all values, all pairs, or all triples of values across factors.

For example, when testing a product search API, factors might include:

| Factor | Illustrative values |
|---|---|
| Language | Vietnamese, English |
| Sort order | Relevance, price ascending |
| Page size | 10 results, 50 results |

One combination is: Vietnamese + sort by relevance + 10 results. A concrete test case adds search keywords, background data, API call steps, and expected results.

Do not confuse factors with every field in a request. A field only needs to become a factor if it can alter the behavior under test or carries significant risk. Identifier fields used solely to look up records may serve as setup data rather than necessarily being a combinatorial dimension.

## 2. Selecting Factors by Behavior and Risk

The starting point is not listing all technical parameters. Read the requirements and ask which factors can change decisions, outputs, states, or business impact.

### Sources for Identifying Factors

- Functional requirements and acceptance criteria.
- Business rules and decision tables.
- API, UI, or integration message contracts.
- State and event models.
- Equivalence partitioning and boundary value analysis.
- Defect history, recent changes, and operational feedback.
- External dependencies, configurations, and access permissions.

For example, a shipping fee rule may depend on region, weight, delivery speed, membership tier, and payment method. These factors can alter the fee or request acceptance and therefore warrant consideration.

### Criteria for Keeping a Factor in the Model

A factor belongs in the model when it has at least one clear justification:

1. It alters a business outcome or decision branch.
2. It has dedicated rules, data domain, or boundary conditions.
3. It interacts with another factor according to requirements or architecture.
4. A defect in it has high impact, even if probability is low.
5. It changes frequently or has caused defects previously.
6. It is part of a contract the system must support.

There is no need to include a factor solely because it appears in the payload. If `request_id` is used only for tracing and does not affect logic, it can remain execution data. If `request_id` format has validation rules, then its format or value classes can become a separate factor.

### Ranking Factors by Risk

When there are too many factors, prioritize by:

- **Impact:** does a wrong outcome affect money, permissions, data, safety, or operations?
- **Likelihood:** does the factor have many values, many branches, or external dependencies?
- **Interaction:** is there reason to believe this factor combines with others to cause defects?
- **Detectability:** could a defect go unnoticed or only surface after several steps?
- **Volatility:** was the factor recently modified, reconfigured, or newly integrated?

A simple scoring scale can help order discussions, but scores do not replace professional judgment. Factors involving authorization, money, irreversible data, or resource limits usually merit deeper examination.

## 3. Selecting Values for Each Factor

Once factors are identified, representative values must be chosen. Values should not be picked arbitrarily or solely from convenient examples. Use equivalence partitioning and boundary value analysis to select groups with distinct behaviors.

### Using Equivalence Partitioning

If multiple values are processed under the same rule, group them into a class and pick a representative. For example, parcel weight might be divided into:

- Light valid class: greater than 0 and not exceeding 1 kg.
- Medium valid class: over 1 kg up to 5 kg.
- Heavy valid class: over 5 kg up to the allowed limit.
- Invalid class: 0, negative, or exceeding the limit.

A representative value can be a point inside the class; boundary values are added if the objective requires verifying limits. Do not put hundreds of nearly identical values into the model if they produce no behavioral difference.

### Using Boundary Values

For a threshold (b), values just below, at, and just above the boundary are typically effective at exposing comparison defects:

\[
b-\delta,\quad b,\quad b+\delta
\]

Where `δ` is the smallest step appropriate for the data type and unit. If free shipping starts at 500,000 VND, you might choose 499,999, 500,000, and 500,001 VND. Choosing only a single midpoint value in the class can miss `<` vs `<=` defects.

### Selecting Meaningful Special Values

Depending on data type, consider:

- Empty values, missing fields, `null`, and defaults.
- Zero, negative, minimum, and maximum values.
- Strings with whitespace, uppercase/lowercase, special characters, or Unicode.
- Initial states, terminal states, and rare states.
- On/off configurations, lowest/highest permissions, and special roles.
- Values generated by external systems or normalized prior to processing.

Only include a value if it belongs to the accepted input domain or needs verification that the system rejects it. If a field cannot accept `null` per schema, testing `null` may belong in schema validation tests or another integration layer rather than every business combination.

## 4. Choosing an Appropriate Abstraction Level

Abstraction level determines the granularity at which factors and values are described. If too low, the model contains excessive technical values and combinations balloon. If too high, critical business differences get merged and defects may be masked.

### Business Level

Describe factors in terms users or business stakeholders care about, for example:

- Member / non-member.
- Supported / unsupported delivery region.
- Order below threshold / at threshold / above threshold.
- Active / locked account.

This level is easy to discuss with business stakeholders and fits when verifying business decisions.

### Data Level

Describe data classes or value ranges, for example:

- Weight from 0 to 1 kg, over 1 to 5 kg, over 5 kg.
- Empty string, well-formed string, malformed string.
- Date before deadline, on deadline, after deadline.

This level suits verifying validation, calculations, equivalence classes, and boundary values.

### Interface or Contract Level

Describe parameters in terms of requests, responses, configurations, or protocols, for example:

- `delivery_mode = STANDARD | EXPRESS`.
- `page_size = 10 | 50 | 100`.
- `Accept-Language` header with supported values.

This level fits API, integration, and contract verification testing.

### Implementation Level

Describe internal details such as feature flag names, cache types, retry strategies, or worker selection. Use this level only when the test objective is committed technical behavior or a specific technical risk.

Do not embed internal class, function, or database table names into business test cases if implementation changes do not alter the behavioral contract. Implementation-level tests are useful for component testing and diagnostics, but can make business tests brittle during refactoring.

### Choosing Abstraction Level by Test Question

| Question | Appropriate abstraction level |
|---|---|
| Does the policy apply to members? | Business |
| How does the fee change around weight thresholds? | Data and boundary values |
| Which enum values does the API accept? | Contract |
| Does the retry handler process the same message twice? | Implementation/integration |
| Can the user complete the ordering journey? | Business, possibly executed E2E |

A model can span multiple layers. For instance, the business factor `delivery_weight_class` maps to concrete values `0.99 kg`, `1.00 kg`, or `1.01 kg` in executable test cases.

## 5. Do Not Merge Values That Produce Different Outcomes

An overly broad class or value can hide significant differences. For example, merging all payment methods into a single `ONLINE` value may overlook that bank cards, e-wallets, and bank transfers have different processing states, confirmation times, and refund policies.

Split a factor when:

- Values produce different branches or business outcomes.
- There are separate guards or rules.
- Integration contracts differ.
- Failure on one value has distinct impact or recovery behavior.
- Values cannot be safely represented by the same test case.

Conversely, there is no need to split every technical variant if they go through the same contract and pose no differential risk within test scope. Grouping must be justified by behavior, not just similar naming.

### Examples of Splitting Values

| Overly broad model | More suitable model | Reason |
|---|---|---|
| Online payment | Card, e-wallet, bank transfer | Confirmation and refund flows may differ |
| Valid user | Active account, verified, authorized | Each condition can change the decision |
| Valid date | Before deadline, on deadline, after deadline | Time boundary needs verification |
| Product | In stock, low stock, out of stock, discontinued | Reservation and ordering impact differs |

If the goal is solely to verify a rule independent of payment method, one representative method may suffice. However, if the goal is the interaction between payment method and order status, split the values to test those differences.

## 6. Distinguishing Independent Factors, Dependent Factors, and Constraints

Not every combination across values can occur. For instance, express delivery may not be supported in remote areas; premium membership tiers may apply only to verified accounts; an order status may appear only after a certain event.

Classify relationships among factors:

- **Independent:** each factor can take its selected values without restricting other factors.
- **Dependent:** the value of one factor alters the valid domain or interpretation of another factor.
- **Mutually exclusive:** certain values cannot coexist.
- **Activation condition:** a factor is meaningful only when another factor holds a specific value.
- **Derived value:** a value computed from other factors rather than an independent input.

For example, total fee may be computed from region, weight, and delivery speed. `shipping_fee` is a derived outcome and should not be treated as an independent input factor if the test verifies the fee formula. Putting both input factors and derived outcomes into the model as independent variables can generate contradictory combinations.

### Documenting Constraints Explicitly

Example for a delivery service:

- `EXPRESS` is supported only in `URBAN` regions.
- Weights over 5 kg do not support `EXPRESS`.
- Region `UNSUPPORTED` has no valid delivery mode.

This can be expressed with conditions:

```text
IF delivery_mode = EXPRESS THEN region = URBAN
IF delivery_mode = EXPRESS THEN weight_class != OVER_5KG
IF region = UNSUPPORTED THEN delivery_mode is not selectable
```

A combination violating a constraint is not a valid test case for the fee calculation flow. However, if the API can receive that combination directly, create a separate validation test proving the system rejects it properly. Distinguish "cannot be created in the UI" from "cannot be sent to the API."

### Constraints Must Not Be Used to Hide Bugs

Do not mark a combination as invalid simply because the current system fails to support it, if actual requirements state it must be supported. Constraints must originate from confirmed business rules, contracts, or limitations. If unclear, record an open question for decision rather than silently excluding the combination from scope.

## 7. Calculating Combination Counts and Understanding Combinatorial Explosion

If there are (k) factors and the (i)-th factor has (v_i) values, the full-factorial count before applying constraints is:

\[
N = \prod_{i=1}^{k} v_i
\]

For example, 5 factors with 3, 4, 2, 3, and 2 values respectively generate:

\[
3 \times 4 \times 2 \times 3 \times 2 = 144
\]

144 combinations may not seem huge, but adding more factors causes the count to climb rapidly. With 10 binary factors, there are already 1,024 full-factorial combinations.

Constraints can reduce valid combinations, though they can also complicate combination generation. Do not look only at the total count and decide to drop factors. Examine which factors genuinely influence behavior and what coverage level is required.

## 8. Choosing Combinatorial Coverage Levels

The coverage level should be chosen based on hypotheses about where defects may arise and the feature's risk level.

### All-Values Coverage

Ensures each selected value of every factor appears at least once. This level is useful to confirm every class is exercised, but does not ensure every pair of values is combined.

### Pairwise Coverage

Ensures that for every pair of factors, every valid pair of values between them appears at least once in the test suite. This technique rests on the observation that many interaction defects are triggered by one or two factors.

Example with three binary factors:

- Language: `VI`, `EN`.
- Sort: `RELEVANCE`, `PRICE`.
- Page size: `10`, `50`.

Full combinations equal (2^3 = 8). A 4-case set below covers every value pair across every pair of factors:

| Test | Language | Sort | Page size |
|---|---|---|---:|
| P-01 | VI | RELEVANCE | 10 |
| P-02 | VI | PRICE | 50 |
| P-03 | EN | RELEVANCE | 50 |
| P-04 | EN | PRICE | 10 |

This example illustrates pairwise coverage for three independent binary factors. It does not prove all three-way bugs are found. If a defect occurs only at `EN + PRICE + 50`, that combination is absent from the set above.

### t-Wise Coverage

t-wise coverage ensures every valid value combination of every group of (t) factors appears at least once.

- `t = 1`: all-values coverage.
- `t = 2`: pairwise coverage.
- `t = 3`: three-way (triples) coverage.
- `t = k`: equivalent to all-combinations coverage of `k` factors, if unconstrained.

Increasing `t` generally increases test count. Select `t` based on likely defect interaction depth, architecture, defect history, and business impact. Do not assume pairwise suffices for every feature.

### All-Combinations Coverage

Testing every valid combination is appropriate when:

- The number of factors and values is small.
- Every combination carries distinct business meaning.
- Failure impact is very high and complete evidence is needed.
- Requirements or regulations mandate exhaustive coverage.

If combinations are too numerous, combine structured coverage with risk-based testing rather than claiming full coverage when only a subset was chosen.

### Risk-Based Testing and Mandatory Combinations

Even when using pairwise or t-wise, special combinations can be added:

- Boundary values occurring together.
- Combinations with financial or access-permission impact.
- Combinations that previously caused bugs.
- Combinations traversing multiple external systems.
- Combinations involving rare states or irreversible data.
- Combinations with complex interaction conditions.

A practical test suite usually consists of cases from the chosen coverage criterion plus mandatory risk-based cases. Document clearly which come from pairwise, which were added by risk, and which were excluded by constraints.

## 9. Selecting Factors and Values via a Shipping Fee Example

Suppose a shipping quote service has confirmed rules:

- Regions `URBAN` and `SUBURBAN` are supported; `UNSUPPORTED` is not deliverable.
- Weight is divided into `LIGHT` (up to 1 kg), `MEDIUM` (over 1 to 5 kg), and `HEAVY` (over 5 to 20 kg).
- `STANDARD` is supported for all weights in supported regions.
- `EXPRESS` is supported only in `URBAN` and for weights not exceeding 5 kg.
- `MEMBER` customers receive policy fee discounts; `REGULAR` customers receive no member discount.

These are hypothetical example rules. Actual rates, thresholds, and rounding rules must come from approved requirements.

### Selecting Factors

| Factor | Selected values | Why needed |
|---|---|---|
| Region | `URBAN`, `SUBURBAN`, `UNSUPPORTED` | Alters serviceability and fees |
| Weight class | `LIGHT`, `MEDIUM`, `HEAVY`, out-of-bounds | Alters fee tiers and express eligibility |
| Delivery speed | `STANDARD`, `EXPRESS` | Different support conditions and surcharges |
| Customer tier | `REGULAR`, `MEMBER` | May alter fee discounts |

Do not include `shipping_fee` as a factor because it is the outcome under verification. `order_id` is also not a business factor if used solely for tracing.

### Selecting Representative and Boundary Values

| Factor | Class / value | Suggested concrete data |
|---|---|---|
| Region | `URBAN` | Supported urban region code |
| Region | `SUBURBAN` | Supported suburban region code |
| Region | `UNSUPPORTED` | Unserviced region code |
| Weight | `LIGHT` | 0.5 kg; add 1.00 kg to test boundary |
| Weight | `MEDIUM` | 3 kg; add 1.01 kg and 5.00 kg around boundaries |
| Weight | `HEAVY` | 10 kg; add 5.01 kg and 20.00 kg |
| Weight | Out-of-bounds | 0 kg, negative, or over 20 kg per contract |
| Delivery speed | `STANDARD` | Enum value `STANDARD` |
| Delivery speed | `EXPRESS` | Enum value `EXPRESS` |
| Customer tier | `REGULAR` | Regular account |
| Customer tier | `MEMBER` | Active member account |

Class values are the abstraction level for the combinatorial model. Executable test data selects concrete numbers, accounts, and region codes. Separate tests may be needed for membership expiration dates or weight boundaries if they directly affect outcomes.

### Recording Constraints

```text
IF region = UNSUPPORTED THEN no delivery_mode is valid
IF delivery_mode = EXPRESS THEN region = URBAN
IF delivery_mode = EXPRESS THEN weight_class IN {LIGHT, MEDIUM}
IF weight > 20 kg THEN quote is rejected
```

Combinations violating constraints must be handled explicitly. If the API directly accepts `EXPRESS + SUBURBAN`, create a negative validation test. If the UI prevents selecting that combination, UI tests can confirm the option is disabled; these two tests verify different contracts.

### Selecting the Test Suite

First, create mandatory tests for critical rules:

| ID | Region | Weight | Delivery speed | Customer tier | Objective |
|---|---|---:|---|---|---|
| SHIP-01 | URBAN | 1.00 kg | STANDARD | REGULAR | Upper boundary of LIGHT class |
| SHIP-02 | URBAN | 1.01 kg | STANDARD | MEMBER | Lower boundary of MEDIUM class and member discount |
| SHIP-03 | URBAN | 5.00 kg | EXPRESS | REGULAR | Upper boundary of supported EXPRESS |
| SHIP-04 | URBAN | 5.01 kg | EXPRESS | MEMBER | Reject EXPRESS exceeding weight limit |
| SHIP-05 | SUBURBAN | 3.00 kg | EXPRESS | REGULAR | Reject EXPRESS in unsupported region |
| SHIP-06 | UNSUPPORTED | 0.50 kg | STANDARD | MEMBER | Reject unsupported region |
| SHIP-07 | URBAN | 10.00 kg | STANDARD | MEMBER | Verify HEAVY class and discount |

Then generate an additional pairwise or t-wise suite for the remaining valid combinations if risk objectives require it. Do not label the seven rows above as pairwise without proving all value pairs appear. These are mandatory rule- and boundary-driven cases.

## 10. When to Use a Decision Table Instead of Parameter Combinations?

Combinatorial testing and decision tables are related but do not replace each other.

- **Decision tables** fit when you need to express exact business conditions and actions, especially when priority order or condition combinations determine the outcome.
- **Combinatorial testing** fits when there are many factors and you need to pick a data set with a defined interaction coverage level.

If there are only three boolean conditions and every combination changes the action, a decision table may be the clearest model. If there are many parameters such as browser, locale, role, page size, and configuration, pairwise can reduce case count while still covering pairwise interactions.

A practical workflow uses a decision table to define the rules, then a combinatorial model to select representative data for multi-valued factors. When constraints or impossible combinations exist, the decision table helps explain why they are excluded.

## 11. Controlling Abstraction Level and Factor Count

### Not Too Granular

If every raw value becomes a separate level, combination counts grow rapidly. For example, `country_code` has hundreds of values, yet the business only has three policies: standard support, restricted support, and unsupported. Use three business classes for the combinatorial model, then add dedicated tests for special countries with distinct rules.

### Not Too Broad

If all countries are merged into `SUPPORTED`, differences in taxes, currencies, data controls, or carriers may be missed. The abstraction level must preserve every difference that affects behavior or risk.

### Splitting Large Models into Targeted Models

You do not have to combine every parameter of the entire system into one table. Create smaller models:

- Fee calculation model: region, weight, delivery speed, customer tier.
- Payment model: method, transaction status, currency, amount.
- Authorization model: role, account status, resource ownership.

Then select a few integration tests to verify interactions across models. This keeps objectives clear and reduces irrelevant combinations.

### Distinguishing Input Parameters from Background State

A factor can be data sent in a request, or it can be background state requiring setup—such as an active account or available inventory. Both can affect the result. Document how to create or configure them; never assume every factor can be passed directly in the API.

## 12. Generating and Reviewing Combinations

After selecting factors, values, constraints, and coverage level, you can use a covering array generator tool or build a table manually for small models.

Workflow:

1. Enter the list of factors and their values.
2. Declare constraints among factors.
3. Choose a coverage level such as pairwise or 3-wise.
4. Generate valid combinations.
5. Verify each value appears as required.
6. Verify each pair or triple is covered per the chosen criterion.
7. Add boundary tests and risk-based tests.
8. Map each combination to executable data and expected results.

Never trust tool output without reviewing it. Misconfiguration or missing constraints can produce a compact-looking suite that misses important interactions.

### Post-Generation Checks

- Do all mandatory values appear?
- Are all valid pairs or triples covered?
- Are constraints applied properly?
- Are there duplicate combinations adding no coverage?
- Are there test cases whose data cannot be prepared or that lack an oracle?
- Were high-risk combinations accidentally dropped by constraints or optimization?
- Do boundary tests, repeated events, or special states need to be added?

## 13. Turning Combinations into Concrete Test Cases

A combination only specifies factor values. To become a test case, add preconditions, actions, results, and evidence.

Example combination:

```text
region = URBAN
weight_class = MEDIUM
delivery_mode = STANDARD
customer_tier = MEMBER
```

The concrete test case needs to add:

- An active member customer ID.
- An address in a supported urban area.
- A parcel with concrete weight, e.g., 3 kg.
- A fee schedule configuration with an identified version.
- The quote request action.
- Expected results for serviceability, base fee, discount, and total fee.
- Oracle source as the approved fee calculation rule or baseline data set.

Do not simply write "correct result" or "quote succeeds." Expected results must have comparable values or conditions. If fees vary by configuration, specify the version or fixture used as the baseline.

### Factor Model Template

| Field | Content |
|---|---|
| Factor ID / name | Identifier and meaning of the factor |
| Requirement source | Rule or contract making the factor meaningful |
| Values / levels | Representative classes or values |
| Selection method | Equivalence partition, boundary, state, or risk |
| Abstraction level | Business, data, contract, or implementation |
| Constraints | Dependencies, exclusions, or activation conditions |
| Risk | Impact if the interaction is mishandled |
| Oracle | Source determining the expected result |

### Combination Test Case Template

| Field | Content |
|---|---|
| Test case ID | Unique ID of the executable case |
| Combination ID | Combination ID generated from the model |
| Factor values | Concrete value of each factor |
| Preconditions | Background state and data |
| Environment/configuration | Version, locale, feature flag, or relevant configuration |
| Actions | Steps or request to execute |
| Expected result | Response, state, data, and side effects |
| Coverage tag | All-values, pairwise, t-wise, boundary, or risk-based |
| Traceability | Requirements, rules, and oracle source |
| Evidence | Request, response, logs, transaction ID, and post-processing data |

## 14. Common Mistakes

- **Choosing factors from field lists instead of behavior.** The model grows large without increasing meaningful coverage.
- **Omitting background state factors.** Outcomes may depend on account, inventory, or prior history even if not in the request.
- **Picking values randomly.** May miss equivalence classes, boundary values, or key business branches.
- **Merging values with differing behaviors.** An overly broad level hides defects specific to individual methods or states.
- **Splitting too granularly.** Making every raw value a level inflates combinations unnecessarily.
- **Omitting constraints.** Tools produce impossible combinations or omit valid ones.
- **Using constraints to filter out bugs needing testing.** Combinations invalid in business rules may still require API validation tests.
- **Treating pairwise as exhaustive coverage.** Three-way or multi-way interaction defects may go undetected.
- **Generating combinations without defining expected results.** Tests cannot conclude pass or fail.
- **Failing to add boundary values.** A pairwise suite does not inherently test around numeric or time thresholds.
- **Making derived outputs into independent factors.** Can generate contradictory combinations between inputs and outputs.
- **Not saving coverage criteria and traceability sources.** Makes it hard to justify suite selection and assess gaps.

## 15. Process for Selecting Factors, Values, and Abstraction Levels

1. **Define the test objective.** State the rules, features, or risks to verify.
2. **Collect candidate factors.** Gather from requirements, decision tables, state models, contracts, and defect history.
3. **Evaluate impact and interaction.** Keep factors that can alter behavior or risk.
4. **Select the abstraction level.** Describe at business, data, contract, or implementation level per the test question.
5. **Partition values.** Use equivalence classes, boundary values, states, and special values.
6. **Separate values with different behaviors.** Do not merge methods, states, or domains with distinct outcomes.
7. **Define relationships and constraints.** Document dependencies, exclusions, derived values, and impossible combinations.
8. **Estimate combination counts.** Calculate full factorial and valid counts after constraints.
9. **Choose coverage criteria.** All-values, pairwise, t-wise, exhaustive, or risk-based hybrid.
10. **Generate and review combinations.** Check values, pairs/triples, constraints, and risk combinations.
11. **Create concrete test cases.** Add preconditions, data, actions, oracle, expected result, and evidence.
12. **Establish traceability and maintain.** Link factors/combinations to requirements and update when rules change.

## 16. Pre-Execution Self-Review

Before finalizing a combinatorial test suite, confirm:

- The test objective and target behavior to uncover are clear.
- Every factor is justified by requirements, rules, interactions, or risk.
- Representative values are based on equivalence classes, boundaries, or meaningful states.
- The abstraction level preserves vital business distinctions without adding excessive detail.
- Independent factors, dependent factors, and derived values are distinguished.
- Valid constraints have confirmation sources and do not accidentally exclude scenarios needing verification.
- Coverage criteria are explicitly stated; pairwise is not called full coverage.
- The generated suite genuinely meets the coverage criterion and includes necessary risk cases.
- Every combination can be prepared, executed, and has a clear expected result.
- Test cases have IDs, coverage tags, oracles, evidence, and traceability links.
- When adding or modifying factors, the team can assess the impact across the entire suite.

Choosing factors, values, and abstraction levels is the most critical design decision in combinatorial testing. When the model accurately reflects rules and risks, teams can reduce test counts while still checking meaningful interactions. When the model is flawed, even a compact or tool-generated suite can create a false sense of coverage while missing critical behavior.
