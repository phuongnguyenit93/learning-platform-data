# Raw Data Mutation vs. Structured Data Generation

## Objectives

Fuzzing tests program robustness by supplying diverse inputs and observing crashes, abnormal behavior, or property violations. There are two common ways to produce inputs. **Raw mutation** directly modifies bytes or characters of existing samples. **Structured generation** creates or modifies inputs based on a grammar, schema, AST, or data model understood by the program.

Both approaches have different strengths. Raw mutation is easy to start with, requires no full understanding of the format, and can produce many syntactically invalid cases to test parsers. However, many inputs may be rejected very early, before reaching deeper logic. Structured generation produces structure-preserving inputs that typically reach deeper into business processing, but requires an accurate model and may miss parser-layer bugs if it only generates valid data.

Within `VALIDATION_TESTING_TEST_DESIGN`, test designers must choose a data creation strategy based on objectives, system boundaries, and risk. This lesson distinguishes raw mutation, grammar/schema-aware generation, and structure-aware mutation; guides seed selection, mutator design, combining both approaches, building oracles, measuring coverage, reproducing defects, and applying them to JSON, CSV, APIs, and business data.

## 1. Fuzzing and the Two Input Creation Approaches

Fuzzing is an automated testing technique in which a harness supplies inputs to a program repeatedly and observes the outcomes. Each run can detect crashes, unhandled exceptions, timeouts, abnormal resource usage, assertion errors, or property violations.

A basic fuzzing loop consists of:

1. Select or generate an input.
2. Feed the input into the target via a harness.
3. Collect results, logs, coverage, and process state.
4. Detect failures or suspicious behavior.
5. Save the failure-inducing input and reproduction info.
6. Minimize the input for easier diagnosis.
7. Add confirmed cases to the regression corpus.

The key difference between the two methods lies in how inputs are created:

- Raw mutation alters data at the byte or character level without necessarily understanding structure.
- Structured generation constructs data from a structural model, or edits a node/field in a parsed structure.

### 1.1. Intuitive Example

Suppose a target receives a JSON document describing an order.

Initial seed:

```json
{
  "orderId": "ORD-001",
  "quantity": 2,
  "unitPrice": 15000,
  "currency": "VND"
}
```

Raw mutation might flip a bit, delete a bracket, insert random bytes, repeat a segment, or change a character inside a string. The result may no longer be valid JSON.

Structured generation might build a new object per schema or parse the seed into a tree and alter `quantity`, `unitPrice`, `currency`, or optional fields. The JSON can still be parsed, while the data may be valid or intentionally violate business rules.

The two inputs serve different purposes: a syntactically invalid input tests the parser; a structured input with `quantity = 0` tests validation or order logic.

## 2. Raw Data Mutation

Raw mutation operates directly on the input representation. The mutator does not need to fully understand the meaning of bytes, fields, or tokens. It typically takes a seed and produces variants by inserting, deleting, replacing, or combining data segments.

### 2.1. Common Mutation Operations

- **Bit flip:** flips one or a group of bits.
- **Byte overwrite:** replaces existing bytes with other bytes.
- **Byte insertion:** inserts a byte or byte sequence at a position.
- **Byte deletion:** deletes a segment.
- **Duplication:** repeats a byte or segment.
- **Block swap:** swaps the positions of two segments.
- **Truncation:** cuts the input at various lengths.
- **Splicing:** joins parts from two seeds.
- **Dictionary replacement:** replaces a segment with known tokens or keywords.
- **Arithmetic mutation:** increments/decrements a byte or word value by useful deltas.

These mutators operate at the representation level. They do not guarantee that the output still conforms to the grammar or schema.

### 2.2. Raw Mutation Example on JSON

From seed:

```json
{"quantity":2,"currency":"VND"}
```

Raw mutation might produce:

```text
{"quantity":2,"currency":"VND"
{"quantity":, "currency":"VND"}
{"quantity":999999999999999999999,"currency":"VND"}
<a byte sequence altered mid-token>
```

Some variants no longer have valid JSON syntax; some still parse but have unusual types or values. Raw mutation does not control the ratio between these groups unless additional strategies are applied.

### 2.3. Advantages

- Easy to implement and usable for poorly understood formats.
- Does not require building a full grammar or schema.
- Produces many corrupted, truncated, badly encoded, and malformed-token cases.
- Suited for testing parsers, decoders, byte-processing libraries, and trust boundaries.
- Can uncover bugs from false assumptions about lengths, offsets, pointers, buffers, or limits.
- Easy to reuse seed corpora from existing files or messages.

### 2.4. Limitations

- Many variants are rejected by the parser at the very first step.
- Hard to reach deep logic that requires valid structure or multiple business conditions.
- Hard to control a specific field while keeping related fields consistent.
- Results are often hard to read and explain without minimization tools.
- Does not guarantee creating valid yet rare states.
- With a poor corpus, mutation may only create minor variations around a single input.

Raw mutation can still find deep bugs if the parser accepts flexible data, the format is simple, or seeds are already close to needed paths. The limitation is that the probability of hitting exact structural combinations can be low.

## 3. Structured Data Generation

Structured generation uses a model of the format or data domain to produce inputs. The model may be a grammar, schema, AST, protocol model, data model, or constraint-aware builders.

### 3.1. Model Sources

- **Grammar:** describes syntax and rules for forming tokens or structures.
- **Schema:** describes fields, types, required/optional flags, enums, bounds, and relationships.
- **AST:** parsed syntax tree allowing specific nodes to be altered.
- **Protocol model:** describes messages, exchange order, and session states.
- **Data model:** describes entities, relationships, invariants, and domain data.
- **Builder or factory:** constructs valid objects according to rules encapsulated in code.

### 3.2. Grammar-Based Generation

A grammar describes how to form syntactically valid inputs. Simple example:

```text
Order      ::= "{" OrderId "," Lines "," Currency "}"
OrderId    ::= String
Lines      ::= "[" Line ("," Line)* "]"
Line       ::= "{" Sku "," Quantity "," UnitPrice "}"
Quantity   ::= Integer
UnitPrice  ::= Number
Currency   ::= "VND" | "USD"
```

This grammar only illustrates structure; a real schema must specify escaping, types, and exact limits. A grammar can generate many different yet parseable strings.

### 3.3. Schema-Based Generation

Schemas typically supply types and limits. A generator can produce:

- Required fields with correctly typed values.
- Optional fields present or absent.
- Enum values.
- Numbers within valid ranges.
- Properly formatted strings.
- Arrays within size limits.
- Nested objects per schema.

A schema-aware generator can produce syntactically and structurally valid data. However, schemas do not necessarily encode every business rule. An order can be JSON-schema-valid yet business-invalid because the total does not match line items.

### 3.4. AST- or Data-Tree-Based Generation

With an AST, the program parses a seed into a tree, modifies a node or subtree, and serializes it back. For example, changing `quantity` from 2 to 0 while keeping brackets, commas, and other fields intact.

The advantage is that the mutator understands node positions and types, producing many syntax-preserving variants. It can also target specific nodes by type or depth.

### 3.5. Advantages

- Produces many inputs that parse successfully.
- Can control specific fields, types, relationships, and states.
- Reaches deeper into business logic downstream of the parser.
- Easy to tag data with scenarios or rules.
- Can produce valid data, near-valid data, or deliberate invariant violations.
- Data is usually easier to read and shrink than raw bytes.

### 3.6. Limitations

- Requires understanding and maintaining grammars, schemas, or data models.
- An incomplete model may miss real-world syntax or cases.
- The generator might filter out abnormal data before feeding it to the SUT.
- Complex constraints can slow the generator or restrict it to a narrow dataset.
- If generator and SUT share logic, the same bug may appear in both.
- Schema-valid data is not guaranteed to be business-valid or safe.

Structured generation should be reviewed as part of test design. Never assume generator-produced data is inherently correct.

## 4. Distinguishing Structured Generation and Structure-Aware Mutation

These two techniques are often grouped under structure-aware fuzzing, though they have different starting points.

| Technique | How Inputs Are Created | Example |
|---|---|---|
| Grammar-based generation | Generates fresh from a grammar | Creates a JSON document following production rules |
| Schema-based generation | Generates fresh from a schema | Creates an API object with types, required fields, and enums |
| AST-based mutation | Parses seed then modifies nodes | Changes `quantity` in AST from 2 to 0 |
| Model-based generation | Generates event sequences from a model | Generates create-order, pay, cancel sequences |
| Raw mutation | Modifies bytes/characters directly | Deletes a bracket or alters a byte in JSON |

Generating fresh from a grammar produces diverse structures. AST mutation usually preserves most of the seed's structure and alters one part. Both can produce valid or intentionally invalid inputs depending on the goal.

### 4.1. Structure-Aware Does Not Mean Valid-Only

A schema-based generator can create type-valid data that violates business rules. An AST mutator can change `quantity` to 0, drop a required field, or generate an unknown enum. What matters is documenting each generator's goal:

- Syntax-valid.
- Schema-valid.
- Business-valid.
- Near-valid: violating only one or a few selected rules.
- Malformed: intentionally violating syntax or encoding.

Do not merge these groups into a single overall "valid" ratio.

## 5. Comparing Raw Mutation and Structured Generation

| Criterion | Raw Mutation | Structured Generation / Mutation |
|---|---|---|
| Format knowledge | None or minimal | Requires grammar, schema, AST, or model |
| Syntax preservation | Not guaranteed | Can be guaranteed per model |
| Malformed data | Easy to produce | Requires configuration or dedicated mutators |
| Reaching deep business logic | Harder if parser is strict | Usually more effective |
| Controlling specific fields | Limited | Better |
| Initial setup cost | Low | Higher |
| Maintenance | Minimal modeling, though corpus may be hard to read | Must update model when schema changes |
| Reproducibility | Needs seed and mutation operations | Needs seed, model, strategy, and generator version |
| Best suited for | Parsers, decoders, byte formats, robustness | APIs, protocols, business objects, ASTs, and deep logic |

No single technique is best for every target. Choose based on where you are testing and what defect types you want to detect.

## 6. Choosing a Method by Testing Objective

### 6.1. When to Prioritize Raw Mutation

Raw mutation fits when:

- The target receives bytes or formats with complex/unknown grammars.
- You need to test how the parser handles truncated, corrupted, or badly encoded inputs.
- Risks lie in buffers, lengths, offsets, decoders, or invalid-token handling.
- No reliable schema exists yet.
- You need to find crashes or safety bugs at the input parsing boundary.

Examples: binary file parsers, image decoders, compression decoders, header parsers, or packet-reading libraries.

### 6.2. When to Prioritize Structured Generation

Structured generation fits when:

- The target needs structured data to reach deeper logic.
- Multiple fields have relationships or dependencies.
- A stable schema or grammar exists.
- You need to test combinations of states, permissions, configurations, or business conditions.
- Malformed inputs get rejected too early and yield shallow coverage.

Examples: order creation APIs, approval workflows, multi-step protocols, AST transformations, or configuration data.

### 6.3. When to Combine Both

Combine both when the target has both a parser and post-parser logic. Raw mutation finds bugs at the syntax and byte-handling layers; structured generation finds bugs at the schema and business layers.

Example for a JSON API:

1. Raw mutation tests the parser, decoder, body limits, and malformed JSON handling.
2. Structured generation creates schema-valid requests to test validation and business logic.
3. Structure-aware mutation alters one field or relationship to test near-valid branches.
4. Select end-to-end tests verify results across critical dependencies.

### 6.4. Quick Decision Matrix

| Question | Preferred Direction |
|---|---|
| Need crashes from corrupted bytes or syntax? | Raw mutation |
| Need to pass the parser to test business rules? | Structured generation |
| Need to test one specific field while keeping the rest intact? | AST/schema-aware mutation |
| Unknown format or missing schema? | Raw mutation and seed corpus |
| Multi-state protocol? | Model-based structured generation |
| Need to test both malformed inputs and deep logic? | Hybrid fuzzing |

## 7. Seed Corpus and Preparing Initial Inputs

A seed is an initial input used by the fuzzer to build variants or as a starting point for generation. Seed quality shapes which behavioral regions the fuzzer explores.

### 7.1. Seed Sources

- Examples in format documentation or API contracts.
- Sanitized sample requests/responses.
- Existing test fixtures.
- Small inputs crafted by testers.
- Confirmed historical failure-inducing files.
- Representative cases for states and business branches.
- Minimal seeds and near-limit seeds.

Do not place secrets, real tokens, or unnecessary personal data into the corpus. Use synthetic or de-identified data per policy.

### 7.2. Seeds Need Structural Diversity

For JSON, the corpus should include minimal objects, full objects, arrays, optional fields, Unicode strings, large numbers, and nested structures. For protocols, seeds should represent different messages and session states. For CSV, seeds should include quotes, delimiters, newlines, and varied headers.

A corpus with many nearly identical seeds may explore less than a smaller corpus covering diverse structures.

### 7.3. Minimal Seeds vs. Realistic Seeds

Minimal seeds are easy to mutate and diagnose. Realistic seeds hold multiple fields and relationships, helping traverse integration branches. Maintain both types.

### 7.4. Corpus Management

Each seed should have:

- Stable ID or name.
- Format and schema version.
- Source and testing goal.
- Data-class or scenario label.
- Notes on validity status.
- Defect history if the seed is a regression case.

Deduplicating seeds cuts run cost, but do not delete a seed just for byte similarity if metadata or testing goals differ.

## 8. Raw Mutator: Design and Control

A raw mutator should introduce diverse distortions instead of purely random byte changes. Mutation groups can be selected based on format and risk.

### 8.1. Length Modifications

- Truncating at the start, middle, or end.
- Inserting data before/after tokens or headers.
- Repeating segments to make larger inputs.
- Creating zero-length or near-limit lengths.
- Making declared lengths mismatch actual payload sizes.

This group is useful for parsers and buffer processors.

### 8.2. Byte-Value Modifications

- `0x00` and control bytes.
- Bytes near type boundaries or format-special values.
- High-bit bytes to test signed/unsigned handling and encoding.
- Altering bytes at offset or length positions.

Pick values based on how the target interprets data. You do not need to test every byte at every offset if the cost is prohibitive.

### 8.3. Token Replacement and Dictionaries

For text formats, a dictionary can contain field names, keywords, delimiters, escape symbols, enums, and common tokens. The mutator replaces or inserts these tokens at various positions.

Dictionaries help raw mutation produce more meaningful structures without guaranteeing grammar compliance. They raise the odds of hitting valid tokens without building a full generator.

### 8.4. Seed Splicing

Combining part of seed A with seed B can create new structures—for example, joining one request's header with another's body. The result may be syntactically invalid or form a rare combination.

Splicing works best when the corpus holds diverse seeds. For formats with checksums or length fields, raw splicing may cause instant rejection; pair it with a structure-aware length/checksum repair step.

### 8.5. Controlling Mutation Intensity

If each round changes too many bytes, inputs quickly turn into noise. If only a single bit changes, the fuzzer may explore too slowly. Tune operation count, block length, and probabilities using coverage feedback.

Record parent seeds and mutation sequences when exact reproduction is required.

## 9. Structured Generators and Structure-Aware Mutators

### 9.1. Grammar-Aware Generation

Generators select production rules to build valid strings. You can control:

- Nesting depth.
- Element counts.
- Token types.
- String lengths.
- Selection weights per grammar branch.
- Placement of optional rules.

Grammars should include branches for minimal, common, and near-limit structures. Picking only simple branches prevents reaching deep structures.

### 9.2. Schema-Aware Generation

Schema-aware generators build objects matching types and constraints. For example, a schema with `quantity` as integer 1 to 100, `currency` as an enum, and `items` as a bounded array.

To test validation, create distinct profiles:

- Schema-valid and business-valid.
- Schema-valid yet business-invalid.
- Missing one required field.
- One wrong type or enum.
- Exceeding one limit.
- Containing unknown fields.

Separating profiles distinguishes parsing errors, schema errors, and business errors.

### 9.3. AST Mutation

An AST mutator parses an input into a tree and chooses nodes to modify. Examples:

- Changing numeric literals.
- Replacing enums with other values.
- Adding or removing optional nodes.
- Reordering nodes when semantics allow.
- Increasing depth or element counts.
- Changing node types intentionally to produce invalid data.

After mutation, a serializer regenerates the input. Verify that the serializer does not silently normalize away details the test intends to preserve.

### 9.4. Business-Model Generation

For data with multiple relationships, generators must maintain invariants—for example, order total equals line sum; payment status matches order status; promo codes match eligibility rules.

To test an invariant, generate a valid object and alter one exact relationship to produce near-valid data. This tests violation detection without rendering the entire object nonsensical.

### 9.5. Risk of Over-Constraining the Model

If a grammar or schema filters out every abnormal value, the fuzzer may fail to test invalid-data rejection. If a generator always emits positive `quantity`, it will never catch a bug that allows `quantity = 0`.

Keep valid and invalid generators separate. Supplement with raw mutation or targeted mutators to test parsers and validation.

## 10. Combining Raw Mutation and Structured Generation

Hybrid fuzzing combines multiple input sources and transformation layers. The goal is testing both parser robustness and deep logic.

### 10.1. Illustrative Pipeline

```text
Seed corpus
   |
   +--> Raw mutation -----------------> malformed / unusual bytes
   |
   +--> Parse seed -> AST mutation ---> syntax-preserving variants
   |
   +--> Schema/grammar generation ----> structured inputs
   |
   +--> Business model generation ---> valid / near-valid scenarios
                    |
                    v
                 Harness
                    |
                    v
             Target + instrumentation
                    |
                    v
          Coverage / oracle / crash triage
                    |
                    v
             Minimized corpus
```

The diagram shows multiple input sources running through the same harness. In practice, each source can have its own profile and oracle.

### 10.2. Layering Objectives

A practical strategy may include:

1. Raw mutation for parsers and decoders.
2. Grammar/schema generation for parse-succeeding paths.
3. AST mutation for structured variants.
4. Business-aware generation for rules and states.
5. Near-valid generation for validation and invariants.
6. Regression corpus for confirmed defects.

You do not have to run every layer at the same volume or frequency. Prioritize by cost and risk.

### 10.3. Tuning via Feedback

Coverage-guided fuzzers keep new inputs that expand execution paths. With structured generation, prioritize grammar branches or field combinations leading to new code. With raw mutation, adjust seeds or mutation offsets based on coverage feedback.

Coverage feedback helps find new code paths, but does not prove requirement coverage or assertion quality. Measure and report them separately.

### 10.4. Preventing One Source from Crowding Out Another

If raw mutation produces millions of malformed inputs rejected immediately, structured generators may not get enough runtime. If structured generators emit only valid data, parser bugs may be missed. Set separate budgets or profiles and track the share of inputs reaching each layer.

## 11. Example 1: Fuzzing a JSON Parser

Suppose a target receives JSON via an API. There are three behavioral regions:

1. Reading bytes and decoding character encoding.
2. Parsing JSON syntax.
3. Validating schema and executing business logic.

### 11.1. Raw Mutation for the Parser

Seeds can be small JSON and nested JSON. Raw mutators produce:

- Inputs truncated before closing braces.
- Unclosed quotes.
- Invalid escape sequences.
- Corrupt encoding bytes.
- Very long numbers or unusual exponents.
- Consecutive commas or brackets.
- Whitespace or control characters in unusual positions.

Expected behavior at the parser layer is typically controlled rejection—no crashes, no hangs, and no resource consumption beyond set limits.

### 11.2. Structured Generation for the Schema

Generate parseable JSON with:

- Required fields.
- Optional fields present/absent.
- Valid and unknown enums.
- Boundary integers.
- Unicode strings.
- Empty, single-element, and max-size arrays.
- Nested objects.

Then check schema validation, business rules, responses, and side effects.

### 11.3. AST Mutation for Near-Valid Cases

Parse a valid request into an AST and change one field:

- `quantity: 2` to `quantity: 0`.
- `currency: "VND"` to `currency: "XYZ"`.
- Delete `orderId`.
- Change `unitPrice` from number to string.
- Preserve syntax while making order total mismatch line items.

Each variant needs a target failure label. For instance, when testing `quantity = 0`, keep other fields valid so assertions focus on the quantity rule.

### 11.4. Oracles

- Malformed parser input: controlled parse error; no crash or hang.
- Schema-invalid: contract schema error; business handler not invoked.
- Business-invalid: rule-based rejection; no order or transaction created.
- Business-valid: accurate result created and invariants preserved.

## 12. Example 2: CSV Parser and Data Import

CSV has many edge cases around delimiters, quotes, newlines, encoding, and column schemas.

### 12.1. Raw Mutation

Raw mutation can:

- Truncate mid-quoted field.
- Replace commas with other bytes.
- Delete closing quotes.
- Insert newlines mid-record.
- Change encoding or leading bytes.
- Repeat headers or drop partial lines.

The goal is verifying that the parser handles malformed files safely without corrupting import state.

### 12.2. Structured Generation

A CSV generator can build records matching column schemas, then serialize with quoting/escaping rules. Data includes:

- SKUs with leading zeros.
- Names containing commas or quotes.
- Cells containing newlines.
- Empty strings and nulls per convention.
- Locale-supported decimals.
- Dates in published formats.
- Row counts near limits.

### 12.3. Combining Both

First generate a schema-valid CSV. Then:

- AST/record-aware mutation alters one cell while preserving quotes and delimiters.
- Raw mutation corrupts bytes or truncates the file.
- Near-valid mutation produces a row with the right column count but a non-existent SKU or invalid quantity.

### 12.4. Properties and Evidence

For valid files, imported record counts and column values must follow the schema. For malformed files, the importer must report errors and handle already-read rows per transaction policy. Check written row counts, rejected row counts, error files, and post-failure data state.

## 13. Example 3: Fuzzing APIs and Protocols

APIs typically have multiple layers: transport, authentication, parsing, schema validation, authorization, and business logic. Fuzzing only the body misses risks in headers, tokens, session state, or message ordering.

### 13.1. Raw Mutation at the Request Layer

You can mutate:

- Body lengths.
- Duplicate or missing headers.
- Content-Type mismatching the body.
- Encoding or compression flags.
- Truncated or malformed tokens.
- Duplicate query parameters.
- Bytes inside frames or message lengths.

Run only in controlled test environments with mock data. Oracles must check allowed responses and ensure no unintended side effects.

### 13.2. Structured Generation from API Schemas

Generate requests from OpenAPI or internal schemas, then select:

- Common values.
- Numeric and string boundaries.
- Valid/invalid enums.
- Optional fields.
- Nested arrays and objects.
- Permission and state combinations.
- Cross-field relationships.

### 13.3. Protocol Sequence Generation

For multi-step protocols, generators should emit sequences following a state model—for example, open session, authenticate, send request, receive response, then close. Variants can send out-of-order messages, repeat messages, time out, or close connections mid-flow.

Raw mutation tests corrupted messages; model-based generation tests valid and invalid ordering.

### 13.4. Assertions for APIs

Do not assert status codes alone. Verify response schemas, business error codes, resource states, persisted data, emitted events, and absence of side effects when requests are rejected.

## 14. Harnesses and Execution Boundaries

The harness feeds inputs into the target and observes outcomes. A weak harness skews fuzzing results.

### 14.1. Minimal Harness Requirements

- Accept inputs in the target's exact format.
- Set a deterministic initial state.
- Invoke the target with suitable timeouts or resource limits.
- Collect results, exceptions, crashes, logs, and states.
- Distinguish target bugs from harness bugs.
- Clean up or reset after each run.
- Save inputs and reproduction info when issues are found.

### 14.2. Keep the Harness Simple and Trustworthy

Do not put heavy business logic into the harness. If the harness computes expected results or repairs data using the same logic as the SUT, it can mask bugs. Data creation, oracles, and adapters should have clean boundaries.

### 14.3. Isolate Each Run

Fuzzing can execute thousands or millions of runs. Data from one run must not alter the next run's outcome. Use isolated fixtures, state resets, temporary directories, or controlled test databases.

### 14.4. Resource Limits

Limit:

- Input size.
- Execution time.
- Memory.
- Step counts or nesting depth.
- Concurrent connections or requests.
- Output and log size.

Limits must match the contract and goals. Too low a timeout creates false positives; too high a limit lets one input stall an entire campaign.

## 15. Oracles and Failure-Detection Signals

Fuzzing has no value if it generates data without defining what counts as wrong.

### 15.1. Crashes and Exceptions

Crashes, memory errors, or unhandled exceptions are clear signals. However, not every exception is a bug: malformed input may be rejected by a designed exception mapped to a proper response. Define error-handling boundaries per contract.

### 15.2. Timeouts and Resource Consumption

An input may make the parser run too long, recurse deeply, or use excessive memory. The harness must impose limits and record the input, duration, memory signals, and environment for analysis.

### 15.3. Assertions and Invariants

Properties to verify:

- Parser never crashes on any input within limits.
- Successful parse results conform to schema.
- Total amount equals sum of components.
- Resources stay within limits.
- Rejected requests do not alter state.
- An idempotency key does not trigger duplicate side effects.
- Round-trips preserve data per rules.

### 15.4. Differential Oracles

If two implementations or versions are expected to be equivalent, feed the same input to both and compare normalized results. Discrepancies must be investigated; do not assume the reference implementation is always right.

### 15.5. Metamorphic Oracles

When exact outputs are unknown, verify relationships across inputs or runs. For example, parse-serialize-parse must retain semantic structure; reordering JSON keys should not change results if order is insignificant.

### 15.6. Coverage Feedback

Coverage-guided fuzzing keeps inputs that expand execution paths. Coverage may measure edges, blocks, or other instrumentation depending on the tool. It aids code discovery, not replacing requirement coverage, assertion review, or risk assessment.

## 16. Deduplication and Corpus Optimization

A fuzzing campaign can produce huge volumes of inputs. Manage the corpus to keep useful inputs and reduce cost.

### 16.1. Corpus Minimization

Drop redundant seeds if they contribute no new structure or coverage. Retain seeds representing:

- New code branches.
- Distinct grammar structures.
- Key data classes.
- Boundary cases.
- Confirmed regression bugs.

Do not delete a regression seed simply because another seed yields the same coverage; they may represent distinct bugs or risks.

### 16.2. Input Minimization

When an input triggers a failure, a reducer shrinks its size while keeping the failure. Raw inputs can be trimmed by bytes or blocks. Structured inputs can reduce nodes, fields, elements, and values.

The reducer must preserve the failure condition. If a bug only triggers from three interacting fields, dropping one field may lose the bug.

### 16.3. Failure Deduplication

Many inputs can trigger the same crash or stack trace. Group failures by suitable signals such as stack traces, sanitizer reports, exception types, or code paths. Do not rely purely on identical messages when root causes may differ.

### 16.4. Storing Corpus Metadata

Record parent seed, mutator, seed/random state, model version, target build, and oracle outcome. Metadata enables reproduction and checks whether generator updates lost coverage of an important region.

## 17. Reproduction, Triage, and Defect Handling

Fuzzing involves randomness, yet every reported bug must be reproducible.

### 17.1. Information to Preserve

- Original failure-inducing input.
- Minimized input if available.
- Seed or random state.
- Fuzzer and mutator versions.
- Grammar/schema/model versions.
- SUT commit or build.
- Harness configuration and resource limits.
- Environment, dependencies, and initial state.
- Logs, stack traces, sanitizer output, or assertion failures.

### 17.2. Signal Classification

- **Confirmed defect:** reproducible and violates a requirement or property.
- **Harness issue:** bug lies in harness setup, reset, or oracle.
- **Expected rejection:** invalid input rejected per contract.
- **Flaky:** not stably reproducible; preserve data and investigate timing/state.
- **Resource limit hit:** exceeded configured limits; distinguish real bugs from overly tight test thresholds.
- **Needs clarification:** required behavior is unclear.

### 17.3. Turning Bugs into Regression Tests

After confirming a bug:

1. Preserve the minimal reproducing input.
2. Write a deterministic test or regression fuzz seed.
3. Link requirement, risk, or defect ID.
4. Specify concrete oracles.
5. Ensure the test runs stably in the right pipeline.
6. Keep the input in the corpus if it still contributes coverage.

Continuous fuzzing does not replace named, targeted regression tests for known defects.

## 18. Strategy Selection Examples by Target

| Target | Raw Mutation Useful For | Structured Generation Useful For | Recommended Combination |
|---|---|---|---|
| JSON parser | Corrupted bytes, truncation, invalid escapes | Nested objects, enums, fields, boundary values | Raw + AST/schema |
| CSV importer | Broken quotes, delimiters, encoding, newlines | Schema-aligned records, data types, relationships | Raw + record-aware generator |
| Binary decoder | Bad lengths, offsets, bytes, headers | Valid frame and field structures | Raw + grammar/structure-aware mutator |
| REST API | Bad headers/bodies, malformed token formats | Request schemas, permissions, business rules | Raw at transport + structured body |
| Multi-step protocol | Corrupted frames, truncated messages | State sequences and events | Raw messages + model-based sequences |
| Data converter | Encoding, truncation, abnormal bytes | Typed data, round-trips, projections | Structured generator + raw mutation |
| Config processor | Malformed files | Flag combinations and cross-field dependencies | Grammar/schema + near-valid mutation |

## 19. Fuzzing Campaign Design Workflow

1. **Identify target:** parser, API, protocol, converter, or business component.
2. **Identify risks:** crashes, data loss, state corruption, resource exhaustion, or business violations.
3. **Understand inputs:** formats, grammars, schemas, limits, and dependencies.
4. **Choose creation methods:** raw mutation, structured generation, structure-aware mutation, or hybrid.
5. **Prepare seeds:** small, diverse, realistic, boundary, and regression cases.
6. **Design mutators/generators:** include malformed, syntax-valid, schema-valid, and near-valid profiles.
7. **Build harness:** setup, reset, timeouts, resource limits, and evidence capture.
8. **Define oracles:** crashes, assertions, invariants, differential, or metamorphic.
9. **Select feedback:** coverage, grammar branches, scenarios, or risk labels.
10. **Run campaign:** allocate budgets by layer and monitor input rates reaching target logic.
11. **Triage:** reproduce, minimize, classify, and confirm root causes.
12. **Regress:** save deterministic tests and valuable corpus seeds.
13. **Maintain:** update schemas, grammars, models, and seeds as the product evolves.

## 20. Pre-Lock Checklist for Fuzzing Strategy

- [ ] Target and test boundaries are defined.
- [ ] Input format is understood to the necessary level.
- [ ] Raw mutation is used when testing bytes, parsers, or malformed inputs.
- [ ] Structured generation is used when reaching deep into schemas, ASTs, or business logic.
- [ ] Grammar-based generation, schema-based generation, AST mutation, and raw mutation are clearly distinguished.
- [ ] Valid, schema-invalid, business-invalid, near-valid, and malformed inputs are classified separately.
- [ ] Seed corpus is diverse, compact, and free of unnecessary sensitive data.
- [ ] Mutators vary lengths, tokens, blocks, or fields based on risk.
- [ ] Generators maintain required relationships or intentionally violate a labeled invariant.
- [ ] Hybrid strategy is in place if the target has multiple processing layers.
- [ ] Harness includes reset, timeout, resource limits, and separates harness bugs from target bugs.
- [ ] Oracles verify crashes, assertions, invariants, or meaningful relationships.
- [ ] Coverage feedback is not treated as requirement coverage.
- [ ] Corpus and failing inputs have metadata for reproduction.
- [ ] Failure-inducing inputs are minimized while preserving the failure condition.
- [ ] Confirmed defects are converted into regression tests.
- [ ] Reports distinguish confirmed defects, expected rejections, flaky issues, harness issues, and needs clarification.
- [ ] Grammars/schemas/models are versioned and reviewed when requirements change.

Raw mutation and structured generation address different parts of the input space. Raw mutation expands discovery at the byte and syntax levels, proving especially valuable for parsers and decoders. Structured generation builds structured data to probe schemas, states, and business rules. When combined with clear goals, diverse seeds, reliable harnesses, and strong oracles, fuzzing verifies both tolerance for corrupted data and correctness when handling valid and near-valid data.
