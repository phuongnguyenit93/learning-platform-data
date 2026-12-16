# Distinguishing Random Test Generation, Fuzzing, and Property-Based Testing

## Learning Objectives

After this lesson, you will be able to distinguish random test generation, fuzzing, and Property-Based Testing (PBT); identify the goals, data selection strategies, and oracles of each approach; understand common fuzzing styles; choose suitable techniques for parsers, APIs, algorithms, and business rules; combine techniques without confusing input volume with evidence quality; and organize results so defects can be reproduced, investigated, and converted into regression tests.

## 1. Why Distinguish These Three Approaches?

In software testing, teams can generate large numbers of inputs programmatically instead of writing every example manually. Inputs can be chosen randomly, generated structurally, mutated from an existing dataset, or generated from a business model. These practices are often referred to collectively by the terms random testing, fuzzing, and property-based testing.

The three concepts overlap, but they are not synonymous:

- **Random test generation** describes how inputs are selected or generated using a random or pseudo-random mechanism.
- **Fuzzing** focuses on exploring how a program reacts to many inputs, especially unusual, malformed, boundary, or fault-triggering inputs. A fuzzer may use random data, mutated sample data, or coverage feedback to choose the next input.
- **Property-Based Testing (PBT)** describes specifying behavior via properties or invariants that must hold over an input domain. A framework generates many examples to check the property and usually supports shrinking counterexamples.

The key difference lies in the testing goal and the oracle. Random generation is a data-sampling technique; fuzzing is a strategy for exploring robustness and failure behavior; PBT is a way of specifying invariants that must be maintained. A PBT suite can use a random generator. A fuzzer can use random inputs or grammar-generated inputs. Therefore, a testing campaign can combine all three.

## 2. Random Test Generation

Random test generation creates inputs by sampling values from a distribution or selection rule. The simplest approach is to randomly choose each field, construct many datasets, and run the program with each dataset.

For example, a customer profile creation API might accept:
- A name of random length.
- An age within a chosen range.
- An email address from a character set.
- An account status selected from allowed values.
- A random order count.

Tests can run thousands of combinations to uncover defects not covered by a manual example suite.

### 2.1. Ways to Generate Random Data

- **Uniform random:** samples evenly within a domain, such as integers from 0 to 100.
- **Weighted random:** samples by weight, such as 80% valid data and 20% malformed data.
- **Boundary-biased random:** increases the probability of selecting values near limits such as 0, 1, maximum limits, and immediately outside limits.
- **Distribution-based:** samples according to a distribution close to real-world data, such as common payload sizes.
- **Combinatorial random:** selects combinations of multiple parameters, either by distribution or by combinatorial coverage algorithms.

The distribution determines which parts of the data domain are explored frequently. Sampling uniformly over a very wide domain may rarely produce critical values. For example, if a bug only occurs when an amount equals the exact threshold of 100,000, sampling randomly from 0 to one billion may almost never hit that exact value.

### 2.2. Strengths and Limitations

Random generation is easy to start with, can produce high data volume, and is useful when the input domain is wide. It can uncover combinations that test authors would not think of.

However, simple random generation has several limitations:
- Data may be invalid or lack business meaning.
- Critical values may be selected infrequently.
- Without a clear oracle, tests just run without knowing which outcomes are wrong.
- Defects are hard to reproduce if seeds and inputs are not saved.
- Many runs may repeat low-value regions of the input space.
- Increasing the number of tests does not guarantee higher behavioral coverage.

Good random tests need a defined data domain, distribution, expected result or oracle, reproducibility mechanism, and prioritization of high-risk areas.

## 3. What Is Fuzzing?

**Fuzzing** is a technique that automatically feeds a large volume of inputs into a program to find defects during parsing, processing, or execution. Fuzzing is especially useful for parsers, decoders, file-processing libraries, network protocols, APIs, compilers, and components that receive data from untrusted sources.

Fuzz inputs can be:
- Valid and close to real-world data.
- Partially valid.
- Malformed or missing fields.
- Very small or very large in size.
- Values right at boundaries.
- Deeply nested structures or unusual repetitions.
- Special bytes, characters, or encodings.
- Created by modifying a sample input.

Fuzzing commonly uncovers issues such as crashes, invalid memory accesses, parsing errors, broken assertions, non-terminating loops, excessive resource consumption, or inconsistent behavior. Depending on the oracle, fuzzing can also detect logic discrepancies and invariant violations.

### 3.1. A Basic Fuzzing Loop

1. Choose a target, such as a payload parsing function.
2. Identify the input format and how to invoke the target.
3. Prepare an initial corpus if needed.
4. Generate or mutate an input.
5. Feed the input into the target inside a test environment.
6. Observe crashes, unexpected exceptions, sanitizers, timeouts, resource usage, or other oracles.
7. Save the failure-inducing input and execution metadata.
8. Minimize or simplify the input for investigation.
9. Fix the defect and add a regression test.
10. Continue fuzzing to find related issues.

Fuzzing often runs iteratively over long durations. A campaign needs resource limits, progress monitoring, corpus storage, and target isolation so that one faulty input does not affect other environments.

### 3.2. Fuzzing Is Not Just Sending Garbage Data

A common misconception is that fuzzing merely generates meaningless random strings and sends them to a program. Random data can certainly be useful, but many targets require structured inputs to reach deeper logic.

For example, if a parser requires a valid header before processing the body, random bytes may be rejected at the very first step. A structured or coverage-guided fuzzer can start from a valid file and mutate sizes, fields, lengths, ordering, and content to reach deeper paths.

Effective fuzzing typically combines:
- A corpus of valid examples and special cases.
- Structural or byte-level mutations.
- Coverage feedback or target-specific signals.
- Time, size, and resource limits.
- Oracles suited to the types of defects sought.

## 4. Common Fuzzing Styles

### 4.1. Dumb/Random Fuzzing

Dumb fuzzing generates random inputs without understanding the structure or content of the format. It may generate random bytes, random strings, or varying lengths.

This approach is easy to implement and can find bugs in parsers that accept highly arbitrary inputs. However, if the target requires complex structure, most inputs may be rejected early, leaving deep logic unexplored.

### 4.2. Mutation-Based Fuzzing

Mutation-based fuzzing starts from an input corpus and mutates its entries. Mutations may include:
- Flipping or replacing a byte or group of bytes.
- Inserting or deleting bytes.
- Repeating a segment.
- Altering length, offset, or checksum values.
- Replacing tokens or fields.
- Swapping component order when the format allows.
- Generating values near boundaries.

This approach retains part of the structure from the original input, enabling it to go deeper than pure random bytes.

### 4.3. Generation-Based or Grammar-Based Fuzzing

Generation-based fuzzing generates inputs from a format model or grammar. For example, a JSON grammar can produce objects, arrays, strings, numbers, and literals with valid structure. The fuzzer can then intentionally generate malformed variants.

This approach fits parsers, compilers, protocols, and structured file formats. It requires a grammar that is accurate and flexible enough to generate valid, unusual, and boundary inputs.

### 4.4. Coverage-Guided Fuzzing

Coverage-guided fuzzing uses feedback from the program—typically which branches or code regions were executed—to prioritize inputs likely to explore new paths. When an input triggers an unseen region of code, the fuzzer can keep it in the corpus and continue mutating it.

This focuses the fuzzing budget on inputs with exploratory value. However, increased coverage alone does not prove correct behavior. A fuzzer still needs an oracle to recognize failures and must check for logic risks that do not manifest as crashes.

### 4.5. Protocol/API Fuzzing

Protocol or API fuzzing feeds unusual data into requests, headers, parameters, message sequences, or payloads. Common targets include:
- Handling missing or repeated fields.
- Checking length and data type validation.
- Checking encoding and special characters.
- Checking message ordering.
- Checking timeouts, retries, and duplicate data.
- Checking size, count, and rate limits.
- Verifying that errors are returned safely and state is not corrupted.

Controlled test environments, synthetic/mock data, and load limits must be used. Do not run campaigns generating abnormal load against production services without an authorized process.

## 5. Property-Based Testing (PBT)

PBT starts by describing a property that must hold over an input domain. The framework generates many inputs from a strategy or generator and evaluates the property on each input.

Examples:
- For every list of numbers, sorting does not change the multiset of elements.
- For every valid string, parsing and then serializing must preserve the meaning of the data.
- For every valid amount, summing line items must match the invoice total according to rounding rules.
- For every rejected transaction, the balance does not change.
- For every request with the same idempotency key, resending does not create additional side effects.

PBT does not merely ask whether the program crashes. It verifies a defined relationship or invariant.

### 5.1. Components of a Property Test

A property test typically has:

- **Property:** the rule that must hold.
- **Input strategy/generator:** how data is generated and its domain.
- **Precondition/assumption:** conditions under which the property applies.
- **Oracle/assertion:** how pass or fail is determined.
- **Execution configuration:** example count, time limits, seed, and options.
- **Shrinking:** how to simplify a counterexample when the property fails.

Properties must be grounded in requirements, contracts, or invariants. If a property is wrong, PBT can report false positives or cause the team to "fix" correct behavior into wrong behavior.

### 5.2. Does PBT Use Randomness?

Many PBT frameworks use pseudo-random generators to explore diverse data. However, the essence of PBT is not randomness; it is checking a property over a described input domain.

Generators can prioritize boundary values, build grammar-driven structures, depend on prior fields, or use fixed examples. Frameworks typically provide a seed for reproduction. Therefore, PBT should not be defined simply as "random testing with assertions"; PBT requires systematically specified properties and well-defined input domains.

### 5.3. PBT and Shrinking

When a property fails, many PBT frameworks attempt to shrink the input to find a clearer counterexample. Shrinking is not a dedicated goal of every fuzzing and random testing approach, though fuzzing tools may also provide minimization or testcase reduction mechanisms.

For details on preserving failure predicates, reducing structured data, and distinguishing 1-minimal from global minimum, apply shrinking knowledge. In this lesson, the focus is on distinguishing the goals and usage of the three methods.

## 6. Direct Comparison of the Three Approaches

| Criterion | Random Test Generation | Fuzzing | Property-Based Testing |
|---|---|---|---|
| Focus | Sampling many inputs | Discovering defects when processing inputs | Checking properties over an input domain |
| Data generation | Random or chosen distribution | Random, mutation, grammar, corpus, coverage feedback | Strategies/generators by type and constraints |
| Inputs | May be valid or invalid depending on generator | Usually emphasizes unusual and diverse inputs; can also be valid | Usually describes the input domain where the property applies |
| Oracle | Must be designed separately | Crash, sanitizer, timeout, invariant, differential, or other oracles | Specified property/assertion |
| Feedback | Usually none if purely sampling | Can use coverage or target signals | Property result and counterexample data |
| Failure reduction | Not included by default | Some fuzzers include testcase minimization | Usually includes built-in shrinking |
| Strengths | Easy to start, produces many variants | Finds robustness defects and hard-to-reach paths | Verifies general rules and data relationships |
| Limitations | May miss rare regions, lacks built-in oracle | Coverage or crashes do not cover all logic defects | Wrong property/generator or missing domain weakens results |
| Typical outputs | Input set and run results | Corpus, crashes, sanitizer reports, testcases | Property pass/fail, counterexample, seed, and shrink result |

This table describes common tendencies. Practical tools may combine multiple characteristics, such as PBT with random generators and shrinking, or fuzzers using grammars and invariant-based oracles.

## 7. Same Target, Three Different Testing Approaches

Suppose there is a function that parses a string representing an order quantity. The contract states:
- Accept non-negative decimal integers.
- Reject empty strings, non-numeric characters, negative numbers, and out-of-range values.
- Must not crash or alter system state on invalid input.
- Maximum configured value is 10,000.

### 7.1. Random Test Generation

A simple generator picks strings of random length and characters from digits, letters, minus signs, and whitespace. The test runs a number of samples and records responses.

Example inputs might be:
- "0"
- "17"
- "-3"
- "12x"
- ""
- "10001"

If characters are generated uniformly, it may rarely produce valid multi-digit numbers or numbers right at the threshold. A deliberate distribution and expected results for each data class are needed.

### 7.2. Fuzzing

A fuzzer can start from valid strings like "0", "17", and "10000", then:
- Insert unusual characters.
- Delete characters.
- Repeat minus signs.
- Create very long strings.
- Change encoding.
- Insert null bytes.
- Mutate lengths or delimiters.

The oracle can check that the parser does not crash, does not hang, does not exceed resources, does not make invalid memory accesses, and returns errors per contract. If the parser returns a quantity, an additional invariant can be checked: the result must lie within the allowed domain.

### 7.3. Property-Based Testing

One property might be:

**For every integer n from 0 to 10,000, parse(format(n)) must return n.**

Another property:

**For every string outside the non-negative integer grammar or representing an out-of-range value, the parser must reject per contract and produce no side effects.**

Generators produce valid integers or strings from each invalid class. Assertions compare parse results against the expected value or specified error codes.

### 7.4. What Can Each Approach Catch?

- Random generation might stumble upon an odd string the team hadn't thought of.
- Fuzzing can find parser bugs when handling odd bytes, very long strings, or unusual structures.
- PBT can verify a rule across many valid numbers, such as lossless round-tripping.

One bug can be found by multiple methods. What matters is keeping the failure-inducing input, understanding which oracle detected it, and turning it into an appropriate regression test.

## 8. Oracle: How Do We Know an Input Broke the System?

Without a proper oracle, a campaign can run millions of inputs without reaching reliable conclusions. An oracle is the mechanism that determines the correct result or detects signs of failure.

### 8.1. Oracles for Random Testing

You can use:
- Precomputed expected values.
- Output from a reference implementation.
- Domain rules.
- Post-operation invariants.
- Comparing results across runs or configurations.

Never record normal program termination as a pass if the contract requires a specific result.

### 8.2. Oracles for Fuzzing

Common oracles:
- **Crash oracle:** process terminates abnormally.
- **Sanitizer oracle:** tool detects invalid memory access, undefined behavior, or runtime errors.
- **Timeout/hang oracle:** target fails to finish within limits.
- **Resource oracle:** CPU, memory, or storage usage exceeds set thresholds.
- **Invariant oracle:** post-processing state violates rules.
- **Differential oracle:** two supposedly equivalent implementations return different results.
- **Protocol oracle:** response violates protocol compliance or contract error codes.

A crash is not the sole proof of a defect; it could stem from the harness or environment. Triage and reproduction are required.

### 8.3. Oracles for PBT

Oracles are typically properties, invariants, or relationships across multiple calls. Examples:
- Data immutability.
- Encode/decode round-trip.
- Commutativity or associativity when rules permit.
- Idempotency.
- Conservation of totals or quantities.
- Implementation results against a reference model.

Properties must check the right applicable domain. For example, monetary addition may not commute depending on string formatting or rounding rules; define the domain and precision before writing the property.

## 9. Designing High-Value Generators

A good generator does not just produce lots of data. It must steer the target into regions likely to expose defects and produce interpretable data.

### 9.1. Combining Valid and Invalid Data

For parsers or APIs, use a deliberate mix:
- Representative valid inputs.
- Near-valid inputs missing or corrupting one component.
- Clearly malformed inputs.
- Boundary values.
- Extremely small and extremely large sizes within test limits.
- Unicode, encoding, and special-byte data where relevant.

If all inputs fail at the first byte, the target may never reach deeper logic. If all inputs are valid, the team may miss error handling. Allocate data according to goals.

### 9.2. Prioritizing Boundary Values

Include in generators:
- 0, 1, and negative values if applicable.
- Minimum and maximum values.
- Just below, right at, and just above limits.
- Empty strings, single-character strings, and large sizes.
- Element counts of 0, 1, and many.
- Dates at month boundaries, leap years, or timezone transitions if relevant.

Pure randomness rarely hits rare boundary points. Make them weighted groups or fixed examples.

### 9.3. Generating Structured Data

For JSON, XML, SQL, protocols, or expressions, use grammar-aware generators. You can generate a valid structure first, then produce invalid variants by:
- Omitting required fields.
- Repeating fields.
- Changing data types.
- Changing order when order matters.
- Corrupting lengths.
- Changing delimiters or encoding.
- Creating deep nesting.

Structured generators help reach deeper processing logic. Save the grammar or generation rules so data can be reproduced.

### 9.4. Risk-Based Distribution

Do not split budget evenly across all data regions if risk varies. Increase weights for:
- Pricing, tax, and discount calculation rules.
- Access control and authorization.
- Identifier and reference fields.
- Parsers of external data.
- Retries, callbacks, and idempotency.
- Size or rate limits.
- Areas with a history of defects.

Document why the distribution was chosen and track which data regions have been explored.

## 10. Combining Random Testing, Fuzzing, and PBT in One Strategy

The three approaches can complement each other sequentially.

### Phase 1: Define Contracts and Risks

Identify inputs, outputs, states, invariants, limits, allowed errors, and disallowed errors. Select targets based on risk and exposure to external data.

### Phase 2: Build a Baseline Example Set

Prepare examples for:
- Standard valid flows.
- Rejection flows.
- Boundary values.
- Special formats.
- Historical failure-inducing data.
- Representative requirement-based cases.

These examples can serve as the seed corpus for fuzzing or fixed examples in PBT.

### Phase 3: Use PBT to Check Invariants

Write properties for rules that can be stated generally. Design generators around data domains and constraints. Save seeds and counterexamples, then turn confirmed counterexamples into regression tests.

### Phase 4: Fuzz Targets to Explore Robustness

Choose the harness, corpus, fuzzer type, and oracle. Fuzz parsers, decoders, or APIs in an isolated environment. Monitor coverage, crashes, sanitizers, timeouts, and resources.

### Phase 5: Random Testing to Supplement Unmodeled Areas

Use random generation for parameters or combinations not yet well modeled by current generators. Adjust distributions based on observed data and risk.

### Phase 6: Consolidate Results

Every defect needs:
- Failure-inducing input.
- Campaign type that found it.
- Failed oracle or assertion.
- Environment and version.
- Seed or corpus entry if applicable.
- Reproduction evidence.
- Regression test.
- Link to requirements or risks.

Do not add test counts across campaigns into a single combined coverage percentage. Report input counts, runtime, coverage metrics, checked properties, and confirmed defects separately.

## 11. Example: Organizing a Campaign for an Order Creation API

Suppose an order creation API accepts a list of items, quantities, a shipping address, and an idempotency key. Rules:
- Every item must exist and have a positive quantity.
- Total amount must match price and quantity per pricing rules.
- Requests missing required fields must be rejected.
- Resending the same request with the same key must not create an additional order.
- Validation errors must not reserve inventory.

Activities can be divided as follows:

| Goal | Technique | Data | Oracle |
|---|---|---|---|
| Verify quantities and totals | PBT | Item lists, quantities, and prices | Total amount and quantity invariants |
| Explore unusual payloads | Fuzzing | JSON mutations, missing/repeated fields, unusual lengths | Crash, timeout, schema, and state |
| Explore field combinations | Random testing | Delivery method, promo code, address, quantity | Expected response per decision table |
| Verify retries | PBT/stateful property | Same key, timeout, and resend | Only one order, one inventory reservation |
| Verify boundaries | Weighted random and PBT | Quantities 0, 1, at limit, and over limit | Error codes, totals, and state |

When a fuzzer finds a payload that creates two orders, save the payload, request sequence, and initial state. Create a regression test verifying that the same key creates only one order. PBT continues generating other retry sequences to find additional cases.

## 12. Fuzzing Harness and Property Test Examples

### 12.1. Fuzzing Harness for a Parser

A fuzzing harness needs to convert fuzzer input into data handled by the target. The Python example below uses Atheris for illustration. Suppose the application has a dedicated `InvalidInputError` exception for contractually invalid data; other unexpected errors should surface for the fuzzer to record.

~~~python
import atheris
import sys

def parse_payload(data: bytes):
    # Call the actual application parser here.
    ...

@atheris.instrument_func
def TestOneInput(data: bytes):
    try:
        parse_payload(data)
    except InvalidInputError:
        # Invalid data rejected per contract.
        return

atheris.Setup(sys.argv, TestOneInput)
atheris.Fuzz()
~~~

Do not catch all exceptions generically. Catching every error can mask parser bugs that need to be detected. Handle only input errors defined by the contract as normal rejections; other errors must be recorded and investigated.

In a real project, configure instrumentation, input size limits, timeouts, corpus, and artifact storage according to the chosen tool.

### 12.2. Property Test for Round-Trip

If the parser and serializer have a round-trip contract, a property can be specified:

~~~python
from hypothesis import given, strategies as st

@given(st.integers(min_value=0, max_value=10000))
def test_parse_format_round_trip(quantity):
    text = format_quantity(quantity)
    assert parse_quantity(text) == quantity
~~~

This property checks values generated by the strategy within the chosen domain. It does not automatically test all malformed strings; separate properties or tests are needed for invalid-data rejection.

### 12.3. Simple Random Test

A random test can pick many strings from an alphabet and run the parser:

~~~python
import random
import string

alphabet = string.digits + string.ascii_letters + "-_ "

for _ in range(1000):
    size = random.randint(0, 64)
    value = "".join(random.choice(alphabet) for _ in range(size))
    result = parse_quantity_safely(value)
    assert result.is_valid or result.error_code is not None
~~~

This snippet only illustrates sampling. In real tests, fix or save the seed, define detailed expected results, and ensure the safe parse function returns a result with a clear contract. The assertion in the example only checks result structure; it does not yet prove the parser classifies every string correctly.

## 13. Measuring and Reporting Results

Each technique requires metrics aligned with its goals.

### 13.1. Random Test Generation

You can report:
- Number of samples generated and executed.
- Input distribution and valid data ratio.
- Selected data classes and boundary values.
- Seed and generator configuration.
- Number of confirmed failures.
- Unsampled regions.

### 13.2. Fuzzing

You can report:
- Fuzzing duration and execution speed.
- Number of inputs tried.
- Corpus size.
- Coverage or new paths/branches per tool.
- Number of crashes, timeouts, and sanitizer findings.
- Number of reproduced and triaged defects.
- Target, harness, fuzzer versions, and configuration.
- Artifacts and minimized testcases.

A coverage-guided fuzzer may report coverage using its own tool-specific metric. Specify whether it is edge, block, or branch coverage; do not compare numbers across different metrics or scopes.

### 13.3. Property-Based Testing

You can report:
- Number of properties and data domains.
- Number of executed examples.
- Number of property failures.
- Seed or reproduction info.
- Counterexamples and shrinking results.
- Constraints or assumptions that filtered candidates.
- Created regression tests.
- Parts of the domain not described by the generator.

Example count is not sole proof of test strength. A flawed property or biased generator can run many times while still missing critical defects.

## 14. Common Mistakes

- **Calling every test with randomness "fuzzing":** random generation may lack mutation, feedback, or robustness goals. Describe the actual strategy being used.
- **Calling PBT "simple random testing":** PBT requires clear properties and applicable domains. Start from grounded invariants or rules.
- **Fuzzing by only sending meaningless bytes:** targets may reject at the first step. Use corpus, grammar, or suitable mutations to go deeper.
- **Running many inputs with no oracle:** normal termination does not prove correct output. Define assertions, invariants, or crash oracles.
- **Catching all exceptions in the harness:** real bugs can be hidden. Catch only contractually permitted input rejections.
- **Generating only valid data:** misses parser and rejection checks. Add invalid data, near-valid data, and boundary values.
- **Generating only invalid data:** target may never reach business logic. Keep a valid portion in the corpus.
- **Using uniform distribution for every domain:** critical values can be rare. Prioritize boundaries and high-risk areas.
- **Not saving seeds or corpus:** defects become irreproducible. Save data, configuration, versions, and logs.
- **Believing high coverage means few bugs:** coverage shows which code executed, not that outputs are correct. Combine with oracles and requirement testing.
- **Using an overly broad property:** missing preconditions or inaccurate rules cause false failures. Verify the contract and applicable domain.
- **Not controlling state across runs:** stale data affects new tests. Reset fixtures and isolate resources.
- **Not turning crashes into regression tests:** bugs can reappear. Save minimal testcases and rerun them in the appropriate pipeline.
- **Judging a campaign solely by test count:** many inputs may be duplicates or low-value. Examine coverage, distribution, properties, defects, and remaining risks.

## 15. Technique Selection and Operations Checklist

Before starting:

- Target, input boundaries, and outputs are defined.
- Requirements, invariants, and data domains are documented.
- Oracles match the types of defects to detect.
- Valid data, invalid data, and boundary values are considered.
- Generators, grammars, or corpus are well grounded.
- Distributions and weights are chosen by risk.
- Execution environment can be reset and isolated.
- Time, size, CPU, and memory limits are set appropriately.

During execution:

- Tests actually execute and results are recorded.
- Seeds, corpus, configuration, and versions are saved.
- Crashes, timeouts, sanitizers, and assertion failures are triaged.
- Failure-inducing data is preserved.
- Environment failures are separated from product defects.
- Campaigns do not impact out-of-scope systems.

Upon completion:

- Failure-inducing inputs are reproducible.
- Failure predicates or oracles are clearly documented.
- Counterexamples are minimized when possible.
- Regression tests are created for confirmed defects.
- Properties or harnesses are retained in the test suite.
- Results are linked to requirements and risks.
- Untested scope and campaign limitations are reported.

## 16. Practical Principles

Distinguish your goal before choosing a tool. If you need quick sampling over a wide data domain, random test generation can be a starting point, but it must have a distribution and an oracle. If you need to explore how a parser, decoder, or API reacts to unusual inputs, use fuzzing with an appropriate harness, corpus, oracle, and resource limits. If you need to prove a rule across many inputs, clearly specify the property, data domain, and generator.

The three approaches can reinforce one another. Random generation helps produce variants; fuzzing focuses on exploring robustness and paths; PBT checks invariants across a data domain. By saving seeds, corpus, counterexamples, shrink results, and regression tests, teams turn automated runs into reproducible evidence traceable to requirements.
