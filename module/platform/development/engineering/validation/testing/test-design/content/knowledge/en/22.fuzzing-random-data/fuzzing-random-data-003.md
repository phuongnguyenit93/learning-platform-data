# Designing Initial Corpora from Valid Data and Boundary Scenarios

Fuzzing uses diverse inputs to uncover defects that fixed test suites may miss. The quality of this process depends heavily on the **corpus**: the initial dataset that the tool uses directly or mutates to create further inputs. A corpus containing only random data often produces structurally invalid inputs that get rejected early. Conversely, a corpus containing only typical valid data may fail to hit limits, error-handling branches, or rare states.

An initial corpus should combine business-meaningful valid data with deliberately chosen boundary cases. Valid data helps the program reach deep processing flows; boundary data probes thresholds, size limits, nested structures, and error-prone conditions. Near-valid but malformed cases are also valuable, provided they are clearly categorized so expected results align.

In **VALIDATION_TESTING_TEST_DESIGN**, the goal is to turn requirements and business rules into test cases with inputs, expected results, and traceability. This article guides how to build an initial fuzzing corpus: selecting seeds, creating boundary variants, maintaining structural and semantic diversity, managing corpus quality, and ensuring every discovered defect is reproducible.

## 1. Corpus and Seeds in Fuzzing

A **corpus** is a stored and managed set of inputs serving a fuzzing campaign. Each entry is commonly called a **seed**. A tool can feed seeds directly into the program or use them as baselines for mutation, splicing, or generating new inputs.

A good seed is not merely a valid file. It should represent a structure, rule, or processing path the team wants to explore. For example, for an order creation API, seeds might represent a single-line order, a multi-line order, an order with a coupon, an order right at the free-shipping threshold, or an order with special delivery options.

| Term | Meaning | Role |
|---|---|---|
| Corpus | Set of seeds used in a campaign | Provides starting points and data for the tool to mutate |
| Seed | A specific input in the corpus | Triggers a given structure, branch, or behavior |
| Mutation | Operation altering a seed to create a new input | Explores variants without generating data from scratch |
| Crossover / splice | Combining parts of multiple seeds | Creates new structures or combinations when the format permits |
| Dictionary | Set of tokens, keywords, or special values aiding generation/mutation | Helps the tool create meaningful inputs for parsers or protocols |
| Corpus minimization | Reducing the corpus while retaining target coverage goals | Cuts runtime and removes redundant seeds |
| Regression corpus | Set of seeds saved from discovered defects | Prevents old bugs from reappearing |

Corpus, dictionary, and regression test datasets are related but not identical. A dictionary aids input creation; a corpus holds concrete inputs; a regression corpus preserves failure cases to rerun.

## 2. Defining Scope Before Selecting Seeds

Do not start by collecting huge numbers of files or generating random data immediately. First define which component fuzzing is testing and what steps inputs pass through.

Document:

- **Target:** the function, parser, API, decoder, file importer, or business flow being fuzzed.
- **Input contract:** schema, data types, formats, encoding, limits, and required fields.
- **Valid domain:** input domain supported by contract.
- **Business constraints:** relationships across fields, permissions, states, and business rules.
- **Observable result:** response, state, stored data, exception, crash, timeout, or side effects.
- **Test oracle:** pass/fail criteria such as no crash, proper rejection, maintained invariants, or rule-compliant results.
- **Execution constraints:** environment, runtime, resources, state reset, and how failure-inducing seeds are saved.

Clear scope prevents putting inputs into the corpus that cannot reach the target or have no way to be evaluated. For APIs, know whether fuzzing targets the HTTP layer, schema layer, or business logic. For parsers, know the format and grammar version. For stateful flows, seeds may require accompanying fixtures and prior event sequences.

## 3. Data Categories for an Initial Corpus

An initial corpus can be divided into groups to assess coverage and identify gaps easily.

| Seed Group | Content | Purpose |
|---|---|---|
| Valid baseline | Small, common valid inputs | Confirms basic processing path and serves as mutation baseline |
| Valid structural variants | Distinct valid structures, such as optional fields, lists, nested objects | Activates diverse parser and logic branches |
| Valid business variants | Valid combinations per business rules | Reaches deeper into real processing flows |
| Boundary-valid | Valid values at or near limits | Verifies correct handling at thresholds |
| Near-boundary invalid | Values just outside limits or violating a single rule | Tests validation and rejection handling |
| Malformed / truncated | Syntax errors, missing fields, truncated data, or broken encoding | Tests safe rejection and recovery |
| Historical / regression | Seeds from past defects or sanitized real data | Keeps prior failure behaviors in the test loop |

Not every campaign needs every group in equal proportions. For parsers, structural and malformed inputs may dominate. For business logic, valid business variants and boundary-valid seeds are typically more important. For transaction APIs, state, history, and side effects must also be included.

## 4. Selecting Valid Baseline Data

Valid data helps the fuzzer pass syntax and schema checks to reach deeper logic. Valid seeds should be small, easy to understand, representative, and capable of triggering key behaviors.

### 4.1. Sourcing Seeds from Controlled Origins

Usable sources include:

- Example requests in API contracts or integration documentation.
- Fixtures already used in unit tests, integration tests, or acceptance tests.
- Synthetic data created by the team per business rules.
- Sample records stripped of sensitive data and approved for test environments.
- Confirmed cases from equivalence partitioning, decision tables, or state transitions.
- Minimal input outcomes generated from valid business flows.

Do not place production data containing personal information, authentication secrets, or sensitive data into a corpus without an approved process and sanitization. Whenever possible, prefer synthetic data that preserves the structures and characteristics under test.

### 4.2. Start with the Smallest Meaningful Seed

A minimal seed is usually more useful than a huge record packed with unrelated fields. For instance, for an order creation API, a basic seed only needs one test customer, one valid line item, a valid quantity, and a default shipping method.

Then add one meaningful structure at a time:

- No optional fields.
- Each key optional field individually.
- Single-element and multi-element lists.
- Nested objects.
- Different shipping or payment method types.
- Notes or metadata per contract.

Keeping seeds small helps mutation generate interpretable variants and speeds up defect minimization.

### 4.3. Represent Different Processing Paths

Do not select seeds by quantity alone. Choose seeds to trigger distinct branches or features. For an order API, seeds might represent:

| Seed | Characteristics | Path to Reach |
|---|---|---|
| `order-minimal.json` | Single line item, optional fields absent | Basic order creation flow |
| `order-multi-line.json` | Multiple SKUs and different quantities | Summing totals and iterating lists |
| `order-coupon.json` | Valid and eligible coupon | Checking promotion eligibility |
| `order-shipping-boundary.json` | Total exactly at free-shipping threshold | Boundary comparison branch |
| `order-member.json` | Member customer with benefits | Customer-type rules |
| `order-optional-fields.json` | Secondary address, notes, and extra options | Optional-field handling |

Names and contents are illustrative. Each real seed should have brief metadata explaining its purpose and related requirements.

## 5. Designing Deliberate Boundary Seeds

Boundary seeds focus the fuzzer on defect-prone regions: data type limits, lengths, element counts, structural depth, threshold values, and timing conditions. Boundaries should be chosen from contracts and risky implementations, not arbitrary numbers without basis.

### 5.1. Numeric Boundaries

For a valid domain from `min` to `max`, values to consider include:

- Minimum valid value.
- Maximum valid value.
- Adjacent values inside the domain.
- Values immediately below `min` and immediately above `max` if representable by the data type.
- 0, -1, negative numbers, or very large numbers when meaningful to the type.
- Fractional values, very small negatives, and rounding cases if supported.

Example for item quantity from 1 to 100:

| Value | Classification | Goal |
|---:|---|---|
| 0 | Out of domain, below min | Verify rejection of quantity 0 |
| 1 | Low valid boundary | Verify minimum quantity |
| 2 | Just inside domain | Verify adjacent value |
| 99 | Just below high boundary | Verify near-limit handling |
| 100 | High valid boundary | Verify maximum quantity |
| 101 | Out of domain, above max | Verify rejection over limit |

For bounded integer types, consider values near type min/max and overflow risks in addition, multiplication, or casting. Only use out-of-domain values when the target has a corresponding contract or validation layer; specify whether the expected result is safe rejection or rule-based handling.

### 5.2. String Length and Data Size Boundaries

If a string field has maximum length `L`, seeds should examine `L-1`, `L`, `L+1`, plus the empty string if permitted. For file data, consider the smallest size, near-configured limits, and over-limit cases in a controlled test environment.

Aspects to consider:

- Empty, whitespace-only, and long strings.
- ASCII characters, multi-byte Unicode, combining marks, and emojis if supported by the format.
- Control characters or invalid encoding characters.
- Delimiters, escape sequences, and terminating characters.
- Long repeated strings or low-entropy data.

Character length and byte length are not the same. If the contract caps by UTF-8 bytes, build seeds by bytes; if capped by Unicode characters, use corresponding counting. Expected results must match the contract definition.

### 5.3. Element Count and Structural Depth Boundaries

For arrays or lists, test 0 elements, 1 element, 2 elements, near-limit counts, and over-limit counts. For nested structures, test minimum depth, typical depth, near-limit depth, and over-limit depth.

Examples for JSON:

- Minimal object with only required fields.
- Empty array if permitted.
- Single-element array.
- Array with multiple items of varied types.
- Object nested at maximum supported depth.
- Missing required child object.
- Child object with extra fields or wrong types.
- Overly deep nesting to verify parser limits.

Very large or very deep seeds need resource and timeout limits to avoid destabilizing the fuzzing campaign.

### 5.4. Date-Time Boundaries and Chronological Ordering

For date-time values, choose cases around business milestones:

- Just before, right at, and just after deadlines.
- End of month, end of year, and leap days.
- Day transitions across midnight.
- Different timezones and offset transitions if supported by the environment.
- `startDate = endDate`, `startDate > endDate`, and zero-duration intervals.

Do not assume every system uses the same timezone or same boundary-inclusion rule. Record the clock source and comparison operators (`<`, `<=`, `>`, or `>=`) from requirements.

### 5.5. Enum, State, and Condition Combination Boundaries

Seeds should represent every valid enum value, unknown values, missing fields, and wrong types. For states, pick seeds for initial, final, and intermediate states; add event sequences leading to those states if needed.

With multiple dependent conditions, do not generate all raw combinations and treat them all as valid. Apply constraints to distinguish:

- Valid combinations used as positive seeds.
- Business-violating yet submittable combinations used as negative seeds.
- Combinations unrepresentable by schema excluded from standard input corpora, unless fuzzing a parser or raw format to test malformed payload handling.

## 6. Combining Valid Seeds with Near-Valid Seeds

An effective fuzzing corpus usually contains both valid data and intentionally invalid data. Valid data probes deeper processing; invalid data verifies validation, parsers, and recovery.

| Seed Type | Example | Expected Result |
|---|---|---|
| Valid | Schema-compliant JSON satisfying business rules | Processed per feature logic |
| Boundary-valid | Quantity right at min/max or string at max length | Accepted if boundary is specified as inclusive |
| Near-valid invalid | Missing one required field or exceeding limit by one | Rejected per contract, no crash |
| Structurally malformed | JSON with bracket errors, invalid encoding, or truncated file | Controlled error report, does not corrupt process |
| Business-invalid | Submittable combination that violates rules | Rejected with no unwanted side effects |

Do not mix results across groups when reporting. A properly rejected invalid seed is not a fuzzing bug; a crashing valid seed is a far more severe signal. Categorizing inputs and expected results helps teams prioritize defects properly.

## 7. Maintaining Corpus Diversity

A large corpus where many seeds are nearly identical wastes time without meaningfully expanding exploration. The goal is maintaining seeds that differ in structure, data, and behavior.

### 7.1. Structural Diversity

Keep seeds representing:

- Different schema branches.
- Present/absent optional fields.
- Different data types and nesting structures.
- Empty, single-element, and multi-element lists.
- Supported encodings or formats.
- Different states and event sequences.

### 7.2. Semantic Diversity

Two structurally identical seeds can still exercise different business rules. For example, two orders sharing a schema where one has a valid coupon and one has an expired coupon; one belongs to a member and one to a guest. Retain seeds when they represent distinct classes or branches.

### 7.3. Coverage and Behavioral Diversity

If a tool provides coverage feedback, retain seeds that create new execution paths or explore new states. However, coverage is not the sole criterion: a seed might not increase line coverage yet still represent a business rule, historical bug, or critical boundary value.

Metadata can be attached to each seed:

| Metadata | Meaning |
|---|---|
| `seed_id` | Stable identifier |
| `category` | valid, boundary, near-invalid, malformed, regression |
| `source` | Origin or reference fixture |
| `requirement_ids` | Requirements or rules represented |
| `boundary` | Relevant field and threshold |
| `format_version` | Schema or protocol version |
| `expected_class` | Accept, reject, controlled error, or invariant |
| `notes` | Rationale for keeping the seed and applicability limits |

## 8. Example Initial Corpus for an Order Creation API

Suppose an API accepts JSON with fields `customerType`, `items`, `shippingMethod`, and `couponCode`. Each line item's quantity is from 1 to 100. Members can apply coupons if eligible; express shipping is only supported in certain regions. The corpus can start with these seeds:

| Seed ID | Group | Key Content | Goal |
|---|---|---|---|
| ORD-01 | Valid baseline | Guest, one line item, standard shipping | Basic order creation path |
| ORD-02 | Valid structure | Member, multiple line items, no coupon | List iteration and member benefits |
| ORD-03 | Valid business | Member, valid eligible coupon | Discount application branch |
| ORD-04 | Boundary-valid | Quantity equals 1 | Low valid boundary |
| ORD-05 | Boundary-valid | Quantity equals 100 | High valid boundary |
| ORD-06 | Near-invalid | Quantity equals 0 | Rejection below min |
| ORD-07 | Near-invalid | Quantity equals 101 | Rejection above max |
| ORD-08 | Business-invalid | Guest sends member-only coupon | Business-rule validation |
| ORD-09 | Boundary-valid | Order total right at discount eligibility threshold | Comparison at boundary |
| ORD-10 | Malformed | JSON missing closing object brace | Syntax error handling |
| ORD-11 | Structural variant | Missing optional `couponCode` field | Defaults and missing-field handling |
| ORD-12 | Regression | Minimized seed from a previously found bug | Prevent defect recurrence |

These seeds are an illustrative skeleton. When applying, replace with the API's actual schema and thresholds. Every seed must have an appropriate expected result; for instance, ORD-08 must specify whether the API rejects the coupon or ignores it per contract, rather than guessing.

### 8.1. Minimal Valid Seed Example

```json
{
  "customerType": "GUEST",
  "items": [
    {
      "sku": "SKU-001",
      "quantity": 1
    }
  ],
  "shippingMethod": "STANDARD"
}
```

This seed can act as a starting point if fields and values match the real schema. Then create separate variants: add a line item, change customer type, change shipping method, or add a coupon. Each variant should hold other conditions steady if the goal is isolating one factor.

### 8.2. Boundary Seed Example

If `quantity` has domain 1 to 100, create variants `0`, `1`, `2`, `99`, `100`, and `101`. Here `1` and `100` are valid boundaries; `0` and `101` are immediately out of domain. `2` and `99` confirm behavior just inside the limits.

Do not pack all these values into a single request if the goal is determining the reaction to each boundary. Separate seeds so you know which field and value triggered an error.

## 9. Corpus Directory Structure and Metadata

A simple organization splits seeds by format and target group:

```text
corpus/
  valid/
    minimal.json
    multi-line.json
    coupon-eligible.json
  boundary/
    quantity-min.json
    quantity-max.json
    threshold-exact.json
  invalid/
    quantity-zero.json
    quantity-over-max.json
    missing-required-field.json
  malformed/
    truncated-json.json
    invalid-encoding.bin
  regression/
    issue-1042.json
  manifest.yml
```

The directory layout is illustrative; follow whatever corpus format the fuzzing tool requires. What matters is that each seed can be identified, classified, and traced to its source.

A manifest can record corpus version, schema, target, and checksums:

```yaml
corpus_id: ORDER_API_INITIAL_01
target: order-create-api
schema_version: 2
created_from:
  - approved_api_examples
  - synthetic_business_fixtures
seed_policy:
  valid_baselines: 3
  boundary_cases: 6
  near_invalid_cases: 3
  regression_cases: 1
seeds:
  - id: ORD-01
    path: valid/minimal.json
    category: valid
    expected_class: accept
    requirement_ids:
      - REQ-ORDER-001
  - id: ORD-05
    path: boundary/quantity-max.json
    category: boundary-valid
    expected_class: accept
    requirement_ids:
      - REQ-ORDER-014
```

Counts and IDs in the manifest are illustrative. When implemented, seed counts must reflect the real corpus, and checksums should be computed from actual content. Do not store sensitive information or access tokens in manifests.

## 10. Preparing a Corpus for Mutation-Based Fuzzing

In mutation-based fuzzing, the tool modifies seeds to generate new inputs. Initial seeds must be valid and diverse enough for mutations to have a chance of passing the parser and reaching deep branches.

Common mutations:

- Changing numeric values around thresholds.
- Replacing strings with empty strings, long strings, special characters, or Unicode.
- Deleting, adding, or duplicating fields.
- Changing data types, such as number to string or null.
- Changing array element counts.
- Swapping field or element order when the format permits.
- Corrupting part of the syntax or truncating data.
- Replacing tokens with dictionary values.

Mutations should have suitable probabilities and limits. If every mutation immediately breaks syntax, the fuzzer explores little logic behind the parser. Conversely, generating only valid variants may miss malformed-input handling. Campaigns can be split by goal: one prioritizing valid structure preservation, another focusing on parsers and validation.

### 10.1. Dictionary-Assisted Mutation

For formats with special tokens, a dictionary can hold:

- Valid field names and enums.
- Protocol keywords or format markers.
- Common boundary values like `0`, `-1`, empty string, or max values.
- Business tokens such as statuses, type codes, or units.
- Delimiters and escape sequences supported by the format.

A dictionary does not replace a corpus. Individual tokens help build new seeds, but lack the full structure and business relationships of a valid input.

## 11. Preparing a Corpus for Grammar-Aware or Model-Based Fuzzing

For JSON, XML, CSV, binary protocols, or grammar-defined languages, structure-aware fuzzing can keep most syntax valid while changing values and cross-field relationships.

To prepare:

1. Collect valid examples conforming to the supported schema or grammar.
2. Add seeds for structural branches: optional fields, arrays, nested objects, enums, and versions.
3. Document business constraints across fields.
4. Select structure-preserving mutations, such as swapping values or elements.
5. Create a separate group of malformed seeds to test parsers and validation.
6. Verify that post-mutation inputs are classified properly: valid, near-valid, or malformed.

If the tool uses a grammar or schema, match the target's exact version. A corpus built against an old schema may be rejected early or fail to trigger logic in a new version.

## 12. Filtering, Deduplicating, and Minimizing a Corpus

After many fuzzing rounds, a corpus can grow rapidly. Retain valuable seeds and trim redundancy without losing exploratory power.

### 12.1. Deduplication

Deduplicate by byte checksum to catch identical files. However, two byte-distinct seeds can still be structurally or behaviorally equivalent. Do not deduplicate solely by filename or file size.

### 12.2. Keeping Seeds with Unique Value

Prioritize keeping seeds that:

- Yield new coverage or new states.
- Trigger distinct validation or business-rule branches.
- Represent an important class or boundary.
- Reproduce defects or regressions.
- Have rare structures unrepresented by other seeds.

### 12.3. Corpus Minimization

Corpus minimization selects a smaller subset while retaining defined goals, such as structural coverage or known bugs. The process can:

1. Define the target metrics to preserve: coverage, branches, states, bugs, or requirement groups.
2. Measure each seed's contribution.
3. Try removing a seed and re-measuring.
4. Keep the seed if removing it loses a preserved target.
5. Re-verify the entire minimized corpus.

Do not delete a regression seed merely because it does not increase current coverage. That seed may guard an old bug or rare condition. Maintain a separate regression corpus with its own retention policy.

### 12.4. Minimizing Failure-Inducing Seeds

When fuzzing discovers a crash or invariant violation, save the original input first. Then minimize it to find the smallest case that still reproduces the failure. Keep both the original seed and minimized seed when needed to trace the finding's origin.

## 13. Evaluating Corpus Quality

Do not judge a corpus solely by seed count. A good corpus balances validity, diversity, reproducibility, and target relevance.

| Criterion | Evaluation Question |
|---|---|
| Validity | Are there valid seeds to go deep into logic? |
| Structural coverage | Are different fields, types, schema branches, and depths represented? |
| Business coverage | Are there seeds for key rules, actors, states, and combinations? |
| Boundary coverage | Are there values just below, right at, and just above thresholds? |
| Diversity | Do seeds differ in behavior or structure? |
| Early rejection rate | Are too many seeds rejected by parser/schema before reaching fuzzed logic? |
| Reproducibility | Does each seed have source, version, checksum, and expected class? |
| Minimizability | Are seeds simple enough to pinpoint root causes when failures occur? |
| Maintainability | Are there owners, manifests, and update rules? |

A high early rejection rate can signal room to improve the corpus, though it is not always bad: if the target is a parser or validator, rejecting malformed inputs is the behavior under test. Evaluate relative to campaign goals.

## 14. Feedback Loop from Fuzzing Results

An initial corpus is not static forever. After each round, fuzzing results can reveal new seeds, gaps, or unmodeled rules.

Update workflow:

1. Collect new seeds with notable coverage, states, or behaviors.
2. Classify seeds: valid, boundary, invalid, malformed, or regression.
3. Check whether a seed adds real value or duplicates the current corpus.
4. Record related requirements, schemas, or constraints.
5. If a seed exposes a bug, keep the original, minimize it, create a regression case, and link the defect.
6. Update the manifest and corpus version.
7. Run a smoke test on the updated corpus to confirm it does not break the harness or inflate runtime excessively.

When schemas or requirements change, review existing seeds. A previously valid seed may become invalid; a new limit may leave boundary values uncovered. Never silently modify old seeds without recording change history or provenance.

## 15. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using only random data | Many inputs rejected early, shallow logic coverage | Start from valid and diverse seeds |
| Using only one common valid seed | Fuzzer loops around a narrow structure | Add structural and business variants |
| Picking boundaries without contract basis | Creates tests with unclear expected results | Take min/max and comparison operators from requirements |
| Mixing valid and invalid without classification | Hard to judge whether rejections are right | Attach category and expected class to each seed |
| Increasing seed count indiscriminately | Large corpus with many redundant seeds | Assess coverage, diversity, and contribution |
| Dropping seeds just for small byte diffs | Loses cases representing distinct rules or bugs | Judge by structure, coverage, semantics, and regression value |
| Putting sensitive data in the corpus | Information leaks via artifacts and logs | Use synthetic or policy-compliant sanitized data |
| Not recording seed source and version | Hard to reproduce bugs after schema changes | Use manifests, checksums, and metadata |
| Deleting regression seeds during optimization | Old defects can reappear | Manage the regression corpus separately |
| Failing to update corpus when requirements change | Seeds no longer represent current domain | Review corpus alongside every schema and rule change |

## 16. Corpus Design Process and Checklist

1. **Define target and input contract:** schema, grammar, value domains, states, and oracle.
2. **Create minimal valid seeds:** use verified fixtures or synthetic data.
3. **Add structural variants:** optional fields, lists, nested objects, and enums.
4. **Add business variants:** actors, permissions, states, methods, and valid combinations.
5. **Design boundary seeds:** min/max, near-boundary, thresholds, lengths, counts, depths, and timestamps.
6. **Create near-valid and malformed seeds:** intentionally violate individual conditions to test rejection.
7. **Classify and tag metadata:** ID, source, requirement, expected class, version, and checksum.
8. **Evaluate diversity:** check whether seeds represent distinct structures and behaviors.
9. **Run fuzzing and gather feedback:** keep valuable seeds, save failures, and minimize failing cases.
10. **Maintain the corpus:** deduplicate selectively, preserve regression seeds, and update when schemas or requirements change.

Before starting a campaign, verify:

- Are there small valid seeds to reach deeper logic?
- Are there enough structural and semantic variants?
- Are boundary values grounded in real contracts and rules?
- Are boundary-valid, near-invalid, and malformed separated?
- Does each seed have a clear expected class and purpose?
- Are business constraints applied when building combinations?
- Are size, depth, time, and resource limits in place?
- Do seeds have provenance, versions, and checksums for reproducibility?
- Is there a way to minimize and save failure-inducing seeds?
- Is the regression corpus preserved during corpus optimization?

## 17. Conclusion

An initial corpus should be built from meaningful valid seeds, structural and business variants, and contract-selected boundary scenarios. Valid seeds help the fuzzer delve into logic; boundary and near-valid seeds test limits, validation, and error handling. Each group must be classified so fuzzing results can be interpreted accurately.

Prioritize quality and diversity over raw seed counts. Record metadata, provenance, and expected classes; maintain manifests; use feedback to retain valuable new seeds; and minimize and save failure-inducing cases. A well-designed and well-managed corpus establishes the foundation for targeted, reproducible fuzzing campaigns traceable to requirements.
