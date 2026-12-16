# Using Coverage Feedback to Guide Discovery of New Inputs

Fuzzing generates many inputs to explore how a program processes data. With pure random data generation, most inputs may be rejected very early and never reach deep processing branches. Coverage-guided fuzzing solves this problem by observing which code executes after each run, then using that feedback to pick and mutate inputs likely to explore new behavior.

The core idea is that an input is retained when it expands execution coverage or triggers a notable finding. Those inputs become seeds for subsequent mutations. Over many iterations, the fuzzer can push deeper into parsers, decoders, validators, protocol handlers, and complex logic branches.

Coverage is a signal guiding search, not proof that the program is correct. An input may open a new branch without finding a bug; conversely, a severe bug can occur on a previously covered branch. Therefore, coverage feedback must be combined with oracles, runtime error checks, corpus management, reproducibility, and risk analysis.

This lesson explains how to read coverage feedback, choose new inputs, build and minimize a corpus, handle discovered defects, and maintain a measurable, reproducible, and traceable fuzzing loop.

## 1. What Is Coverage-Guided Fuzzing?

Coverage-guided fuzzing is a fuzzing style that uses information about program execution paths to steer input generation. Tools typically run the program on an input, collect a coverage trace, compare it with previously observed coverage, and decide whether to keep the input in the corpus.

A basic loop consists of:

1. Select an input from the existing corpus.
2. Mutate the input to create a new candidate.
3. Run the candidate through the target in a controlled environment.
4. Collect coverage and execution results.
5. Check whether the candidate yields new coverage or a notable finding.
6. Keep qualifying candidates as seeds for future rounds.
7. Record crashes, timeouts, or oracle violations for investigation.

A corpus is the collection of inputs retained for the tool to continue selecting and mutating. The initial corpus is commonly called the seed corpus. A new candidate does not always have to be kept; it is added only when it contributes valuable information per tool or campaign policy.

### 1.1. Why Coverage Feedback Helps Find Better Inputs

Suppose a JSON analyzer has branches for:

- Checking whether the input is empty.
- Parsing syntax.
- Checking the data type of field `name`.
- Checking field `age`.
- Processing array `courses`.
- Handling optional fields.
- Checking length limits.
- Handling invalid data.

A random string is usually rejected right at syntax parsing. It never reaches field validation or array processing branches.

If a valid seed passes the parser and reaches the `name` validation branch, the tool can mutate that seed to try:

- Removing field `name`.
- Changing `name` from a string to a number.
- Adding field `age`.
- Changing `age` to a boundary value.
- Replacing `courses` with an empty array.
- Adding an undefined field.

If a mutation opens a new branch, that candidate can be kept. Subsequent rounds continue exploring from it, progressively reaching deeper into data processing.

### 1.2. How Coverage-Guided Differs from Random Fuzzing

| Approach | How Next Inputs Are Chosen | Strengths | Limitations |
|---|---|---|---|
| Random fuzzing | Generates randomly from a chosen distribution or rule | Simple, easy to produce many variants | May repeat explored regions and struggle to pass input structure |
| Coverage-guided fuzzing | Prioritizes inputs producing new coverage or new signals | Uses execution feedback to steer search | Needs instrumentation or coverage collection; can be limited by harness and corpus |
| Mutation-based without coverage | Mutates seeds using predefined strategies | Preserves input structure from seeds | Cannot tell which mutations expand execution scope |
| Generation-based fuzzing | Generates data from a grammar or schema | Produces structured and valid inputs | Needs a data model; may miss unmodeled structures |

These approaches can be combined. For example, a campaign can use a grammar to generate valid JSON, mutations to introduce targeted flaws, and coverage feedback to retain valuable candidates.

## 2. How Is Coverage Collected?

To use coverage as feedback, the target must run in a configuration able to record executed code parts. Tools can insert instrumentation at compile time, use runtime instrumentation, or observe execution by other means.

Common coverage units:

| Signal | Meaning | Notes |
|---|---|---|
| Line coverage | Code lines executed | One line may hold multiple behaviors or conditions |
| Statement coverage | Statements executed | Does not prove all branches ran |
| Branch coverage | Outcomes of branching points | Usually more useful than line coverage for exploring conditions |
| Edge coverage | Transitions between executed basic blocks | Commonly used as the feedback signal in coverage-guided fuzzing |
| Path coverage | Sequences of execution paths | Path counts can explode, especially with loops |
| Hit count | How many times a point or edge executed | Tools may bucket counts rather than storing exact values |

In fuzzing, edge coverage or a form of feature coverage is often used because it can be represented compactly and helps recognize new execution paths. Tools may use a bitmap or similar structure to store observed features.

### 2.1. Edge Coverage

A program can be represented as basic blocks connected by edges. During execution, the program traverses a set of edges.

Example:

~~~text
             [Start]
                 |
           [Check empty]
             /       \
          empty      has data
            |            |
         [Reject]   [Parse JSON]
                         |
                   [Validate schema]
                     /          \
                  valid        invalid
                    |             |
                [Process]     [Reject]
~~~

One input traverses only from Start to Check empty and gets rejected. A valid input progresses through Parse JSON, Validate schema, and Process.

If a new candidate traverses an unseen edge, it can be considered to have coverage novelty. The tool can retain it for further mutation.

### 2.2. Hit-Count Buckets

Knowing only whether an edge executed or not is sometimes insufficient. How many times an edge runs can reveal loop behavior or iterative handling. Some tools group execution counts into buckets—for example: 1 time, 2 times, 3–4 times, 5–8 times, and higher.

If a new input changes a feature's bucket, the tool can treat that as a new signal even if the edge was seen before. This helps uncover cases where data forces more loop iterations or processes more items.

Do not interpret hit counts as exact execution counts if the tool only stores buckets. Read the tool's documentation to understand how features are encoded and compared.

### 2.3. Coverage Can Be Limited by Instrumentation

Feedback reflects only code within the measured scope. Reasons coverage may under-represent behavior include:

- Instrumenting only the harness without instrumenting the target library.
- A dependency compiled without coverage enabled.
- Code running in another process or service not collected.
- Branches optimized out or stripped from the build.
- The harness failing to invoke the feature under test.
- The target receiving only partial data preprocessed by a wrapper.

Before running a long campaign, verify that coverage changes when feeding seeds designed to hit different behaviors. If every seed yields the same signal, instrumentation or the harness may be misconfigured.

## 3. The Coverage Feedback Loop

A coverage-guided fuzzing campaign can be depicted as:

~~~text
        Seed corpus
             |
             v
     Select suitable seed
             |
             v
        Mutate input
             |
             v
         Run target
             |
             v
  Collect coverage + outcome
             |
        +----+-----+
        |          |
   Has novelty? Has failure?
        |          |
       Yes        Yes
        |          |
  Keep candidate  Save crash/
   in corpus    oracle violation
        |
        v
   Continue selecting
     and mutating
~~~

Keeping a candidate can be based on:

- New coverage edges or features.
- New hit-count buckets.
- New states in a stateful target.
- Unknown crashes or runtime errors.
- Invariant or metamorphic relation violations.
- Auxiliary tool-supported signals such as data comparisons or taint.

Not every tool uses all of these signals. Distinguish features used to steer the corpus from outcomes used to report defects.

### 3.1. Illustrative Pseudocode

~~~text
corpus = load_seed_inputs()
known_features = empty_set()

while budget_remaining:
    seed = choose_seed(corpus)
    candidate = mutate(seed)

    reset_target_if_needed()
    result = execute(candidate, timeout)

    features = collect_coverage(result)

    if features contain unseen_features:
        corpus.add(candidate)
        known_features.add(features)

    if result.crashed or result.timed_out:
        save_interesting_input(candidate, result)

    if oracle_violation(candidate, result):
        save_failure(candidate, result)
~~~

This is a conceptual model. Real tools may use more sophisticated seed scheduling, novelty scoring, corpus management, and failure storage. For example, they may keep only a minimal set of new features or maintain representative seeds for the same coverage region.

### 3.2. Why Retain Candidates Selectively?

Saving every input makes the corpus grow too fast. Many inputs traverse the exact same path without adding new information. An oversized corpus increases seed selection overhead, storage, synchronization, and minimization time.

Retaining candidates only on novelty focuses on inputs that expand observed scope. Still, a candidate yielding no new coverage may still be worth keeping if it reproduces a bug, exercises an additional oracle, or represents an important business case.

## 4. Preparing the Target and Harness

The target is the component under test. The harness invokes the target, prepares inputs, sets up the environment, and collects outcomes. Harness quality directly affects discovery power.

A good harness should:

- Call the right target API or function.
- Pass fuzzed data to the right entry point.
- Control state between runs.
- Avoid unstable external services unless they are the target.
- Enforce timeouts and resource limits.
- Distinguish expected input errors from abnormal crashes.
- Collect sufficient results for analysis.
- Never accidentally swallow exceptions or defects meant to be detected.

### 4.1. Overly Shallow Harnesses Stall Coverage Early

For example, a harness that only calls the parser and discards the result:

~~~python
def fuzz_one(data):
    try:
        parse_json(data)
    except ParseError:
        pass
~~~

If the parser succeeds but downstream business processing is never invoked, fuzzing only explores the parser. That works if the parser is the target, but is insufficient if you want to test the downstream data processor too.

A deeper harness might do:

~~~python
def fuzz_one(data):
    try:
        value = parse_json(data)
        validate_schema(value)
        normalize_record(value)
        process_record(value)
    except ExpectedInputError:
        return
~~~

Distinguish expected exceptions for invalid inputs from unexpected errors. Catching and ignoring all exceptions hides bugs fuzzing is meant to catch.

### 4.2. Resetting State Between Runs

If the target holds in-memory state, one run can affect the next. Examples:

- Caches still holding data from a prior candidate.
- Unreset counters or singletons.
- One request creating a record that the next request reads.
- Parsers holding buffers or protocol states.
- A prior error leaving the target in an abnormal state.

You can use a fresh process per run, reset functions, isolated fixtures, or snapshots. Reset strategies must match the goal: when fuzzing a stateful protocol, resetting after every single message destroys the behavior sequence under test.

### 4.3. Choosing Reasonable Target Boundaries

You can fuzz a function, parser, library, API, or service chain. Larger targets test more interactions but typically reduce execution speed and complicate defect analysis.

A commonly useful strategy:

- Fuzz small components to catch parser and data-handling bugs quickly.
- Fuzz integrations to check how components coordinate.
- Fuzz protocol or state flows when bugs depend on operation sequences.
- Use regression tests at the appropriate layer to lock in discovered bugs.

## 5. Building a High-Quality Seed Corpus

The seed corpus is the starting point for mutations. Seed quality determines which code regions the tool can reach.

Good seeds typically include:

- Minimal valid inputs.
- Valid inputs with many fields or nested structures.
- Distinct data classes.
- Varied boundary values and sizes.
- Optional fields present and absent.
- Data with Unicode or special characters.
- Intentionally invalid inputs.
- Historical bug reproducers.
- Varied protocol or state samples.

Do not rely on a single giant seed. One huge seed can be hard to mutate while preserving useful structure; multiple small, diverse seeds usually explore more branches.

### 5.1. Valid Seeds vs. Invalid Seeds

Valid seeds help the tool reach deep business logic. Invalid seeds test parsers, validation, and error handling.

Example for a JSON API:

| Seed | Content | Goal |
|---|---|---|
| S1 | Minimal valid object | Traverse basic success flow |
| S2 | Object with all optional fields | Traverse extended processing branches |
| S3 | Multi-element array | Explore loops and item handling |
| S4 | Field with wrong type | Test validation and schema errors |
| S5 | Truncated JSON | Test parser and error-input handling |
| S6 | Unicode strings and escape sequences | Test decoding and normalization |
| S7 | Values near length limits | Test boundaries and memory allocation |

Seeds should be small enough to read and reproduce easily. If a large seed holds many unrelated fields, consider shrinking it before adding to the corpus.

### 5.2. Sourcing Seeds from Multiple Origins

Collect seeds from:

- API specification examples.
- Existing test fixtures.
- Safe synthetic data.
- Standard protocol samples or reference files.
- Confirmed regression tests.
- Historical failure data sanitized and stripped of sensitive details.
- Appropriately licensed public datasets.

Do not put personal data, secrets, tokens, or sensitive production records into a corpus without proper approval and de-identification. Seeds must be shareable and reproducible within authorized bounds.

## 6. Input Mutation Techniques

Mutation creates new candidates from seeds. Choosing mutations depends on input format and discovery goals.

### 6.1. Byte- or Bit-Level Mutation

Common operations:

- Flip one or more bits.
- Replace bytes with other values.
- Delete bytes.
- Insert bytes.
- Duplicate a segment.
- Swap segments.
- Alter lengths.
- Insert values at start, middle, or end.

This helps binary parsers, decoders, and simple formats. However, it can break structure too early, causing most candidates to be rejected before reaching deep logic.

### 6.2. Value-Based Mutation

Some mutations target values commonly meaningful to programs:

- 0, 1, -1.
- Minimum or maximum integer for the type.
- Values immediately below, at, and immediately above thresholds.
- Empty strings, long strings, whitespace strings.
- Null, true, false.
- Repeated values.
- Values near size limits.
- Special bytes or strings used as markers.

These values can trigger boundary checks, overflows, null handling, or faulty comparisons.

### 6.3. Dictionary-Based Mutation

A dictionary is a set of tokens or values meaningful to a format or protocol, such as:

- JSON field names: `name`, `id`, `status`.
- Query language keywords.
- Protocol headers.
- Enum values.
- Delimiters.
- File magic bytes.
- Configuration format keywords.

Dictionaries help mutations produce inputs with a chance of passing parsers or validators. Source tokens from schemas, protocol docs, and accessible code; avoid putting secrets or production data into dictionaries.

### 6.4. Structure-Aware Mutation

For structured inputs like JSON, XML, protobuf, or query languages, structure-aware mutation can:

- Add or remove fields.
- Change a field's type.
- Add or remove array elements.
- Alter values while preserving schema.
- Nest objects deeper.
- Reorder fields if the format permits.
- Create missing or duplicate references.
- Intentionally corrupt part of the structure.

This keeps most of the input valid while probing deeper branches. Structural mutation can be combined with byte mutation to test parser fault tolerance.

### 6.5. Splicing – Combining Seeds

Splicing combines segments from two or more seeds to form a new candidate. For example, one seed has valid profile fields and another has a nested array; splicing them can form new structures.

Splicing is useful once the corpus holds diverse valid examples across branches. However, arbitrary splicing can yield invalid syntax. A parser or grammar can splice at token or node boundaries instead of arbitrary byte offsets.

## 7. Using Novelty to Decide Which Inputs to Keep

Novelty measures how new a candidate is relative to previously observed features. In coverage-guided fuzzing, novelty is typically evaluated by coverage features or hit-count buckets.

Example:

| Candidate | Observed Coverage | Illustrative Decision |
|---|---|---|
| C1 | Traverses only previously seen edges with old buckets | May skip adding to corpus |
| C2 | Traverses a new edge in optional-field handling | Keep as new seed |
| C3 | Traverses old edges but hits a new hit-count bucket | May keep if tool counts as novelty |
| C4 | Triggers a new crash | Save as failure for investigation |
| C5 | No new coverage, yet violates an invariant | Save as oracle failure finding |

These are conceptual examples. Exact policies depend on the tool and campaign goals.

### 7.1. Novelty Does Not Mean Superior in Every Respect

A candidate opening a new edge might merely hit minor error-handling code. Another candidate adding no new coverage might reveal a data bug or contract violation on a known branch.

Track separately:

- Coverage novelty.
- Crashes and runtime errors.
- Oracle or invariant violations.
- Execution time.
- Input size.
- Reproducibility.
- Risk level of triggered components.

### 7.2. Avoid Confusing New Coverage with Entirely New Paths

Edge coverage usually tracks edges or features, not full path sequences. Two inputs can have different execution paths while hitting the exact same observed edge set. Conversely, one minor edge difference may register as novelty even though most of the path is identical.

When reporting, use your tool's exact terminology: edge coverage, branch coverage, feature count, or path coverage. Do not call every new feature an entirely new path if the tool does not measure full paths.

## 8. Seed Scheduling and Execution Budget Allocation

When a corpus grows large, the tool must decide which seed to pick and which candidates get more mutation turns. This shapes exploration speed.

Factors commonly weighed:

- Seeds yielding many new features.
- Small, fast-running seeds.
- Seeds likely to unlock deep branches.
- Seeds not selected for some time.
- Seeds representing rare states or structures.
- Seeds with a history of uncovering bugs.
- Execution cost and timeout rates.

Some tools use a power schedule to assign more runs to seeds rated valuable. Seeds with new coverage or small size may be prioritized; slow or low-yield seeds may get fewer turns. Exact calculations depend on the tool.

### 8.1. Balancing Fast Seeds and Deep Seeds

Short seeds run fast and enable high mutation throughput. Large or complex seeds can unlock deep branches but reduce executions per second.

Prioritizing only fast seeds risks missing complex flows. Prioritizing only deep seeds may test too few candidates overall. Monitor both execution speed and coverage growth to evaluate balance.

### 8.2. Rare Seeds Can Still Matter

A seed hitting a rare state may not generate much new coverage in recent rounds yet still need to be kept. For instance, a protocol sample with a special handshake or a deeply nested file might be the sole entry point to a code region.

Do not delete seeds solely by size or usage frequency. Check which features or states they represent before discarding.

## 9. Corpus Minimization and Data Management

Corpus minimization reduces seed counts or sizes while preserving essential features. The goal is lowering runtime cost without losing exploratory power.

You can shrink a corpus by:

- Removing seeds redundant in feature coverage.
- Trimming inputs while keeping target features.
- Picking the smallest seed representing a feature.
- Removing unneeded fields or data segments.
- Keeping crash-inducing and regression seeds separately.

### 9.1. Minimization Does Not Mean Deleting Every Large Seed

A large seed may be required to trigger a complex structure or state sequence. Before removing it, identify which features only that seed activates.

The main corpus and regression failure set can be managed separately:

- **Discovery corpus:** seeds serving mutation and coverage.
- **Regression corpus:** inputs reproducing confirmed defects.
- **Reference corpus:** sample inputs verifying standard behavior.

A seed may appear in multiple groups if it plays multiple roles. Never let minimization delete regression evidence.

### 9.2. Minimizing Inputs to Find Root Causes

When a crash is found, the input can be huge. Input minimization tries to strip unneeded parts while keeping the bug.

For example, a JSON payload with hundreds of fields causes a crash. You can iteratively drop fields, shorten arrays, shrink strings, and simplify numbers to find the smallest payload that still reproduces the bug.

A minimal input helps:

- Understand the failure condition.
- Build readable regression tests.
- Speed up reproduction.
- Reduce noise during debugging.
- Share evidence more easily.

Do not rely on a single minimization pass. Re-run the minimized input multiple times if the target has non-determinism or async behavior.

## 10. Combining Coverage Feedback with Oracles

Coverage-guided fuzzing answers "does this input expand execution scope?". An oracle answers "is this behavior correct?". These are two distinct questions.

Oracles to combine:

- Abnormal crashes.
- Sanitizers catching invalid memory access.
- Timeouts or resource consumption exceeding limits.
- Violated assertions or invariants.
- Unsatisfied metamorphic relations.
- Differential testing discrepancies across implementations.
- Schema or contract violations.
- Inconsistent data states.

### 10.1. Crashes and Runtime Errors

A crash is usually a key signal, yet you must distinguish:

- Crashes from program bugs.
- Controlled exits due to invalid input.
- Exceptions specified as normal error responses.
- Crashes in the harness or environment.
- Failures from resource exhaustion or timeouts.

Save the exit code, signal or exception, stack trace, input, configuration, and build version. A log reading "process exited" is insufficient for diagnosis.

### 10.2. Sanitizers

Sanitizers are tools that detect certain runtime errors during execution, such as:

- Out-of-bounds memory access.
- Use-after-free.
- Memory overflows or invalid accesses.
- Data races in suitable configurations.
- Undefined behavior under certain instrumentation modes.

Sanitizers usually slow execution and can alter timing characteristics. Record the build and sanitizer used during the campaign. Not every sanitizer catches every bug; zero warnings does not prove zero bugs.

### 10.3. Metamorphic and Differential Oracles

Coverage can find inputs reaching deep paths, after which you verify relationships between original and transformed inputs. For instance, a candidate opens a new image-processing branch; create a variant shifting brightness within a valid range and check whether labels maintain expected relationships.

Differential testing runs the same input through two implementations or versions and compares outputs per contract. Define which differences are defects and which are permitted by version or algorithm differences.

## 11. Practical Example: Fuzzing a JSON API

Suppose an API accepts course registration data:

~~~json
{
  "studentId": "STU-1001",
  "courseId": "COURSE-200",
  "email": "learner@example.test",
  "preferences": {
    "schedule": "evening",
    "notifications": true
  }
}
~~~

The target executes these steps:

1. Read JSON.
2. Validate schema.
3. Validate `studentId` and `courseId`.
4. Check permissions and student status.
5. Check remaining class capacity.
6. Create registration.
7. Emit confirmation event.

### 11.1. Initial Seed Corpus

Seeds can include:

| Seed | Variant | Branch to Reach |
|---|---|---|
| S1 | Minimal valid JSON | Basic parse and handling |
| S2 | Full `preferences` included | Nested object handling |
| S3 | `preferences` is null | Null handling or rejection branch |
| S4 | `studentId` missing | Required-field validation |
| S5 | `studentId` wrong type | Schema validation |
| S6 | `notifications` is false | Alternate Boolean branch |
| S7 | Long or Unicode email | Normalization and format checks |
| S8 | Truncated JSON | Parser error branch |

### 11.2. Mutation and Feedback

Starting from S1, the tool might produce:

- S1a: change `notifications` from true to false.
- S1b: remove `courseId`.
- S1c: change `preferences` into an array.
- S1d: add an unknown field.
- S1e: make `studentId` an empty string.
- S1f: add many elements to `preferences` or nested structures.

If S1a opens a new branch in notification handling, keep it in the corpus. If S1b merely hits a known error branch, skip adding it to the discovery corpus, though it can remain a schema test or regression check. If S1f triggers a crash or sanitizer report, save the candidate and start investigating.

### 11.3. Oracles to Verify

Beyond coverage, check:

- API does not crash on malformed data.
- Input errors return per contract.
- Valid registrations do not exceed capacity.
- Resending the same request with the same idempotency key does not create duplicate registrations if supported.
- No confirmation event is emitted when registration is rejected.
- Unrelated fields do not mutate business data outside rules.
- Sensitive information does not appear in error logs.

Fuzzing may uncover a candidate reaching a deep branch, yet coverage alone does not validate business outcomes. Oracles must check critical properties.

## 12. Fuzzing Structured Inputs and Grammars

Structured inputs are often rejected by the parser if mutations break syntax. To reach deeper, use grammar-based or structure-aware fuzzing.

A grammar describes components and composition rules. For example, JSON has objects, arrays, strings, numbers, Booleans, and null. A grammar for registration requests can describe required and optional fields.

Two strategies apply:

- **Grammar-aware generation:** builds inputs from the grammar to preserve valid structure.
- **Grammar-aware mutation:** modifies nodes in an existing structure, such as changing types, removing fields, or adding elements.

### 12.1. Preserving Structure to Reach Deeper

If the target is business logic downstream of the parser, keep more valid candidates to reach deep branches. If the target is the parser, include both syntax-invalid data and boundary structures.

A campaign can be divided into:

- Valid input set for testing deep logic.
- Near-valid input set for testing validation.
- Malformed input set for testing parser robustness.
- Large or deeply nested input set for testing resource limits.

### 12.2. Constraint-Aware Mutation

Some inputs must satisfy cross-field constraints—for example, `startDate` before `endDate`, `courseId` existing, or signatures matching payloads. Random mutations can break constraints and trigger early rejection.

Use custom mutators or generators to:

- Update dependent fields when one field changes.
- Generate reference IDs existing in fixtures.
- Produce valid date pairs.
- Recompute checksums or length fields.
- Keep test signatures or tokens valid when deeper paths are needed.

When testing constraint-violation rejections, break one condition at a time intentionally so you know which branch fired.

## 13. Fuzzing Protocols and State Sequences

For stateful protocols or APIs, a single input is often insufficient. Behavior depends on the message sequence or prior state.

Example registration session:

~~~text
CONNECT
AUTHENTICATE
SELECT_COURSE
CREATE_REGISTRATION
PAY
CONFIRM
~~~

Fuzzing can mutate:

- Message order.
- Omitting a message.
- Repeating a message.
- Sending messages in invalid states.
- Disconnecting between steps.
- Sending invalid data inside a message.
- Resuming a session after timeout.

### 13.1. Event-Sequence Seeds

A corpus can store whole event sequences instead of single payloads. Coverage feedback selects sequences that reach new states or transitions.

Define how sessions reset. If every run must start from a clean state, the harness creates a new session. If the goal is testing error recovery, preserve and restore state according to the scenario.

### 13.2. Avoid Confusing Environment Issues with Protocol Bugs

During protocol fuzzing, connections may close due to server limits, rate limits, or timeouts. Distinguish:

- Valid rejection responses.
- Policy-based connection closures.
- Parser or state-machine defects.
- Server crashes.
- Unresponsive environments.
- Exceeded resource limits.

Record session IDs, message sequences, timestamps, configurations, and correlated logs for reproduction.

## 14. Monitoring Campaign Progress

A fuzzing campaign must be monitored to see whether search is still advancing or has saturated.

Useful metrics:

- Executions per second.
- Total executions.
- Observed coverage features or edges.
- Coverage growth over time.
- Seed count in corpus.
- Corpus size.
- Unique crashes after deduplication.
- Timeouts and sanitizer errors.
- Retained candidates.
- Mean and high-percentile runtimes.
- CPU, memory, and storage utilization.

Do not look solely at total execution counts. A million runs may repeat already-known code; fewer runs that find deep branches or new bugs can be far more valuable.

### 14.1. Coverage Plateau

A coverage plateau is a period where coverage barely rises. This does not automatically mean the target is thoroughly tested.

Possible causes:

- Corpus lacks seeds unlocking new branches.
- Mutations break structure too early.
- Harness does not invoke deeper code.
- Hard-to-pass checks such as magic values, checksums, or tokens.
- Uninstrumented dependencies.
- Branches reachable only via state sequences.
- Seed selector heavily biased toward one input group.

### 14.2. How to Respond When Coverage Plateaus

1. Check instrumentation and confirm the target is measured accurately.
2. Verify whether unreached branches are reachable through the harness.
3. Add valid seeds from schemas or existing tests.
4. Use dictionaries for meaningful tokens and values.
5. Use grammar-aware mutation to preserve structure.
6. Consider custom mutators for checksums, lengths, or cross-field constraints.
7. Check whether state sequences need fuzzing instead of single payloads.
8. Split the target into smaller harnesses if processing is masked by outer layers.
9. Review execution time, input sizes, and run scheduling.
10. Document unreached areas and reasons.

Do not extend runtime indefinitely without changing hypotheses or strategies once coverage plateaus.

## 15. Analyzing and Minimizing Discovered Defects

A campaign may find many crashes sharing the same root cause. Group and identify unique defects for triage priority.

### 15.1. Crash Grouping

You can use:

- Stack trace or failure location.
- Sanitizer category.
- Signal or exit code.
- Normalized call stack.
- Coverage trace around the failure.
- Target state at crash time.
- Minimized input.

Do not rely solely on error messages, since multiple causes can produce the same message or crash site.

### 15.2. Minimizing Inputs

Suggested workflow:

1. Save the original input along with its checksum.
2. Create a working copy to minimize.
3. Drop individual fields or data segments.
4. Reduce array element counts or string lengths.
5. Simplify values while keeping data types.
6. Re-run after each reduction.
7. Keep the change if the defect still reproduces.
8. Repeat until no further reduction is possible under the strategy.
9. Re-run the final input multiple times.
10. Save the minimal version as a regression seed.

A smaller input does not have to be the absolute theoretical minimum. The practical goal is being small enough, readable, and stably reproducible.

### 15.3. Distinguishing New Crashes from Known Crashes

Many inputs can lead to the same bug. Identify bugs by root cause or stack trace grouping rather than counting crash files. Link inputs reproducing the same bug to avoid duplicate reports without losing useful variants.

## 16. Reproducing and Converting Defects into Regression Tests

Fuzzing often produces hard-to-read or state-dependent inputs. Before fixing, reproduce independently.

Information to preserve:

- Original input and minimized input.
- Parent seed and mutation history if supported by the tool.
- Source or binary version.
- Build and sanitizer configuration.
- Command or recipe to run the harness.
- Environment and timeout limits.
- Stack traces or logs.
- Multi-run reproduction results.
- Related requirements or risks.

After the defect is confirmed and fixed:

1. Add the minimal input to the regression corpus.
2. Write specific assertions or defect checks where possible.
3. Run the regression test in the appropriate CI pipeline.
4. Re-run fuzzing to check nearby variants.
5. Record the fixed defect and the build containing the fix.
6. Retain regression seeds across corpus minimization cycles.

Do not simply delete crashes from the directory after fixing. Without retaining regression inputs, bugs can reappear undetected.

## 17. Resource Limits and Campaign Safety

Fuzzing can generate huge inputs rapidly and make the target consume heavy resources. Set limits so campaigns stay operational and results are not skewed.

Define:

- Timeout per run.
- Input size limit.
- Memory limit.
- Process or worker count limit.
- Corpus and crash artifact storage limit.
- Campaign duration limit.
- Target restart mechanism.
- Logging and data retention rules.
- Isolated environment if the target has external side effects.

For APIs with business side effects, use test environments and synthetic data. Do not fuzz production endpoints directly where requests could create transactions, send notifications, or alter live data without an approved control process.

### 17.1. Timeouts Must Be Interpreted Correctly

A slow input can result from:

- Infinite loops.
- High-complexity algorithms.
- Large yet valid inputs.
- Slow dependent services.
- Overloaded fuzzing hosts.
- Deadlocks or resource contention.

Re-run in a controlled environment and inspect CPU, memory, stacks, and thread states if available. Do not treat every timeout as the same defect.

## 18. Reporting Fuzzing Results

Reports should help others understand the tested scope, how search was guided, and what remains uncovered.

A report can include:

| Item | Content |
|---|---|
| Target | Fuzzed component, API, or parser |
| Harness | How inputs are fed and state is reset |
| Build | Version, compiler, instrumentation, and sanitizer |
| Seed corpus | Source, count, and size |
| Mutation strategy | Byte, dictionary, grammar, or custom mutator |
| Feedback | Edge, branch, or feature coverage |
| Duration | Time span and total executions |
| Coverage | Added features or coverage |
| Findings | Crashes, timeouts, sanitizers, and oracle violations |
| Regression | Inputs converted into regression tests |
| Limitations | Unreached areas, uninstrumented dependencies, or missing oracles |

### 18.1. Separating Coverage from Quality

Reports should list separately:

- Coverage reached under a specific metric.
- Rate of coverage growth.
- Number of confirmed unique defects.
- Number of untriaged candidates.
- Proportion of crashes minimized and reproduced.
- Remaining risks.

Rising coverage does not automatically mean more defects or better quality. Flat coverage likewise does not prove zero remaining bugs.

## 19. Workflow for Implementing Coverage-Guided Fuzzing

Follow this workflow:

1. **Select target:** define component, inputs, and test boundaries.
2. **Build harness:** invoke target cleanly, control state, and separate expected input errors.
3. **Enable instrumentation:** verify coverage reflects target code.
4. **Build seed corpus:** include valid, invalid, boundary, and regression data.
5. **Choose mutations:** byte, value, dictionary, grammar, or custom mutators.
6. **Define feedback:** pick edge, branch, or feature coverage matching the tool.
7. **Combine oracles:** crashes, sanitizers, invariants, schemas, metamorphic, or differential.
8. **Set limits:** timeouts, input size, memory, processes, and duration.
9. **Run campaign:** track executions, coverage, corpus, and failures.
10. **Analyze novelty:** keep scope-expanding candidates per policy.
11. **Address plateaus:** tune seeds, harness, grammar, or strategy.
12. **Group and minimize bugs:** find root causes and small reproducers.
13. **Create regression tests:** lock confirmed defects into the suite.
14. **Report:** document scope, results, limits, and remaining risks.

### 19.1. Pre-Start Checklist

- Are target and harness clearly defined?
- Does coverage instrumentation measure the right target code?
- Are both valid and invalid seeds present?
- Are seeds diverse in structure and values?
- Does mutation strategy fit the format?
- Are oracles in place to catch crashes or wrong behavior?
- Is state reset properly?
- Are timeouts and resource limits set?
- Can identical inputs be reproduced on identical builds?
- Are crashes and corpora stored reliably?
- Is test data safe and free of secrets?

### 19.2. End-of-Campaign Checklist

- Have coverage and feature counts been recorded with the tool's definition?
- Is it known which code regions remained unreached?
- Have crashes been grouped and minimized?
- Have timeouts been classified by root cause?
- Do confirmed defects have regression seeds?
- Has the corpus been backed up and versioned?
- Have harness and oracle assumptions been documented?
- Are remaining risks and next steps clear?

## 20. Common Mistakes

**Generating random data without feedback:** Tools repeat inputs rejected early. Use coverage or appropriate signals to prioritize scope-expanding candidates.

**Believing high coverage proves correctness:** Coverage only reflects execution. Combine with oracles and assertions to verify behavior.

**Instrumenting the wrong scope:** Wrapper coverage does not represent the library or service under test. Verify instrumentation on the actual target.

**Harness swallowing all exceptions:** Unexpected errors can be treated as invalid input. Separate expected rejections from reportable defects.

**Using only invalid seeds:** Parsers may reject early and never reach deep logic. Add valid and near-valid seeds.

**Using only valid seeds:** Parsers and error handling may go untested. Add intentionally malformed inputs.

**Mutations breaking structure too early:** Candidates get rejected before target branches. Use dictionaries, grammars, or structure-aware mutation.

**Keeping every candidate:** Corpus bloats and degrades seed selection efficiency. Use novelty filtering and controlled minimization.

**Deleting large seeds without checking features:** May lose the sole entry point into a branch. Evaluate coverage contribution before removal.

**Not controlling state:** One run corrupts the next, hurting reproducibility. Reset state or manage stateful sequences appropriately.

**Ignoring timeouts and sanitizers:** Hunting crashes alone misses resource or memory bugs. Configure suitable oracles.

**Not minimizing failing inputs:** Large payloads complicate investigation and regression creation. Minimize and reproduce independently.

**Not keeping defects as regressions:** Fixed bugs can return. Store minimal inputs and rerun them in CI.

**Omitting campaign limitations:** Coverage plateaus or uninstrumented dependencies can be mistaken for full testing. Report unreached scope.

## Conclusion

Coverage-guided fuzzing uses execution feedback to steer generation and selection of new inputs. Designers must instrument the right target, build reliable harnesses, prepare diverse seeds, choose suitable mutations, and keep candidates offering novelty or valuable findings. Corpora must be managed and minimized systematically; crashes and timeouts must be reproduced, analyzed, and converted into regression tests. When coverage is paired with oracles, sanitizers, invariants, and limitation reporting, fuzzing becomes a directed, measurable, and traceable testing activity rather than simply blasting random data.
