# Bounding Size, Depth, and Processing Time of a Test Input

Fuzzing and random data testing can uncover cases that fixed example tests rarely cover: very long strings, deeply nested structures, large collections, missing or malformed data, and unusual value combinations. However, a single test input can consume excessive memory, CPU, time, or auxiliary resources. Without bounds, one test can hang a process, exhaust CI environment resources, or cause an entire fuzzing campaign to stall on one oversized input.

Therefore, test design must establish a budget for each input: **maximum size, structural depth, processing time, and allowed resources**. Limits must reflect the product contract and testing objectives. Overly tight limits can hide bugs on large yet valid inputs; overly loose limits can make tests slow, unstable, or disruptive to the environment.

Within `VALIDATION_TESTING_TEST_DESIGN`, this lesson explains how to turn size, depth, and time requirements into traceable test conditions, test data, and expected results. Topics include choosing measurement units, designing boundary values, testing nested data, setting timeouts, controlling CPU/memory, allocating fuzzing campaign budgets, and distinguishing product bugs from test budget exhaustion.

## 1. Why Does a Test Input Need Bounds?

An input can be small in character count yet huge in structure or processing cost. Examples:

- A string millions of characters long can spike memory during parsing or copying.
- A JSON document with many nesting levels can blow up recursion depth.
- An array with huge element counts can linearly inflate runtime or output memory.
- A regular expression can experience exponential runtime on crafted strings.
- A small compressed file can decompress into huge data volumes.
- A graph containing cycles or many paths can make traversal revisit the same nodes repeatedly.
- A parser may spend excessive time on near-valid syntax before ending in complex error recovery.

Bounds ensure tests terminate, repeat reliably, and yield useful signals. They also represent non-functional requirements such as API payload limits, document depth, processing timeouts, or resource caps.

### Goals of Setting Bounds

1. **Protect the test environment:** prevent one input from exhausting memory, CPU, disk space, or connection pools.
2. **Verify contracts:** ensure the system accepts inputs within bounds and rejects or handles out-of-bounds inputs properly.
3. **Create reproducible tests:** identical data, configurations, and budgets must yield explainable results.
4. **Allocate time reasonably:** no single input monopolizes campaign runtime.
5. **Find defects efficiently:** focus on exploring diverse data classes and paths instead of just huge inputs.
6. **Assess resource-exhaustion resilience:** check whether the system rejects early, frees resources, and maintains safe state when limits are exceeded.

Bounds are not a way to make tests skip hard cases. They define the resource envelope an input may use and enable dedicated tests at boundaries, beyond boundaries, and under controlled resources.

## 2. Distinguishing Product Limits from Test Campaign Limits

These two limit types serve different purposes and should not be conflated.

**Product limits** are rules or contracts the system must enforce. For example, an API accepts payloads up to 1 MiB, documents have a max depth of 64 levels, or requests must finish within a published SLA.

**Test limits** are budgets imposed by the harness, test runner, or fuzzing campaign to protect the environment and control cost. For example, each fuzz target run gets at most 2 CPU seconds, or each property test caps collections at a fixed size.

| Aspect | Product Limit | Test Limit |
|---|---|---|
| Source | Requirements, API contracts, SLAs, business rules | Test plan, environment capacity, runner configuration |
| Subject | Behavior the software must guarantee | Cost of a test or campaign |
| Outcome when exceeded | Rejection, error response, contractual truncation, or controlled handling | Stop test, discard input from run, or flag harness timeout |
| Verification method | Assertions on SUT response, state, and resources | Runner outcome, runtime, memory, and stop reason |
| Modification | Requires approved requirement or contract change | Adjustable by test type and environment |

For instance, an API specifies a max payload of 2 MiB. Fuzz testing might set a max generated input size of 2.5 MiB to produce both valid and over-limit cases. If the harness allows only 512 KiB, the campaign cannot thoroughly test the 2 MiB boundary. Conversely, if the harness allows 100 MiB files while the API caps at 2 MiB, most budget may be wasted on out-of-contract data.

### Document Both Limit Sets Separately

In test cases, specify:

- The product limit under test.
- The generator's data-creation limit.
- The harness's execution limit.
- The campaign's overall limit.

When a test stops due to a harness timeout, do not automatically conclude the SUT violated its SLA. Determine which timeout expired and measure actual SUT time using the agreed clock, conditions, and environment.

## 3. Choosing Measurement Units for Input Size

"Size" has no single universal unit across data types. Choose the metric that reflects system cost or contractual limits.

| Input Type | Usable Units | Notes |
|---|---|---|
| Files or network payloads | Bytes | Clarify bytes before vs. after decompression, before vs. after encoding |
| Unicode strings | UTF-8 bytes, code points, or UTF-16 units | Visible character count does not necessarily equal byte count |
| JSON/XML | Bytes, token count, node count, attribute count | Same byte count can have very different node counts and parse costs |
| Collections | Element count | Individual element size also affects cost |
| Binary arrays | Bytes or elements | Account for copies and intermediate buffers |
| Graphs | Vertex count, edge count, depth, path count | Vertex count alone does not capture traversal complexity |
| Recursive structures | Depth and total node count | High depth and high width pose two distinct risks |
| Queries or expressions | Token count, length, operator count, branch count | Costs can grow non-linearly |

Do not use character count as the sole proxy for string size if the system enforces byte limits. For example, an ASCII character typically takes one UTF-8 byte, whereas non-ASCII characters can take multiple bytes. In Java, `String.length()` counts UTF-16 code units, not UTF-8 bytes or Unicode code points.

### Bytes, Characters, and Code Points in Java

```java
import java.nio.charset.StandardCharsets;

String value = "A\u00E9\uD83D\uDE80";

int utf16Units = value.length();
int codePoints = value.codePointCount(0, value.length());
int utf8Bytes = value.getBytes(StandardCharsets.UTF_8).length;
```

All three numbers can differ. If an API receives JSON over HTTP and enforces a byte limit, tests should measure size after encoding in the exact charset and at the layer specified by the contract.

### Size Before vs. After Decompression

For compressed files or encoded content, distinguish:

- Received data size.
- Decompressed or decoded size.
- Parsed element count.
- Temporary memory allocated during processing.

A small file can expand into vast amounts of data. If the product supports decompression, limiting only input file size is insufficient. Verify post-decompression limits, expansion ratios, or total generated bytes per system policy.

## 4. Designing Size Boundary Values

If a contract specifies maximum size `L`, critical cases include:

\[
L-1,\quad L,\quad L+1
\]

Depending on data type, also test 0, 1, empty sizes, and very small values. For a minimum limit `M`, test `M-1`, `M`, `M+1` when the data domain permits or rejection must be verified.

Example: an API accepting payloads up to 1,048,576 bytes:

| Test | Payload Size | Expectation |
|---|---:|---|
| SIZE-00 | 0 bytes | Handled per empty-payload contract |
| SIZE-01 | 1 byte | Accepted or rejected by schema, not by size limit |
| SIZE-BELOW | 1,048,575 bytes | Not rejected for exceeding size limit |
| SIZE-AT | 1,048,576 bytes | Processed properly right at limit |
| SIZE-OVER | 1,048,577 bytes | Rejected or handled per over-limit policy |

A right-sized payload with invalid syntax can still be rejected for format errors. When testing size limits, use valid content or hold other factors constant so rejection reasons remain clear.

### Do Not Test Total Bytes Alone

Two identically sized payloads can have vastly different structures. One holds a single long string; the other holds thousands of tiny nodes. If parsing cost depends on node count, testing total bytes alone is insufficient.

Design tests with similar total sizes yet different structural distributions:

- One very long field.
- Many short fields.
- Many elements in one array.
- Few elements, each deeply nested.
- Many nodes and many small attributes.

These tests identify which bounds genuinely protect processing paths and prevent missing high-cost input shapes.

## 5. Depth, Width, and Total Node Count

For structured data, total size and depth are not interchangeable.

- **Depth:** number of nesting levels from root to deepest node.
- **Width:** number of child nodes or elements at one level.
- **Total node count:** number of objects or elements across the whole structure.
- **Edge count:** number of links between nodes in a graph.
- **Path length:** number of steps in a path or reference chain.

For instance, an array of 10,000 primitive items has shallow depth but huge width. A 1,000-level nested object has small width but huge depth. A balanced tree may have modest depth yet huge total node count. These shapes exert different pressures on parsers, memory, recursion, and traversal algorithms.

### JSON Structure Example

```json
{
  "name": "root",
  "child": {
    "name": "level-2",
    "child": {
      "name": "level-3",
      "child": null
    }
  }
}
```

Depth can be counted by the number of objects from root to leaf, or by the number of edges between them. The two conventions differ by one. Specifications and tests must agree on the counting rule.

### Define How Depth Is Counted

Specify clearly:

1. Does the root node have depth 0 or 1?
2. Does an array count as a level, or only each element?
3. How are objects nested in arrays and arrays nested in objects counted?
4. Do references to the same node increase depth?
5. How are cycles in graphs detected and handled?

Without agreement, boundary tests right at the limit can yield conflicting conclusions across parsers, validators, and test reports.

## 6. Testing Depth Limits

Suppose the contract allows up to `D` nesting levels. Build structures of depth `D-1`, `D`, and `D+1`, while keeping width and total size small to isolate the variable under test.

| Test | Depth | Expectation |
|---|---:|---|
| DEPTH-BELOW | `D-1` | Accepted if other conditions are valid |
| DEPTH-AT | `D` | Accepted right at the limit |
| DEPTH-OVER | `D+1` | Rejected cleanly or handled per contract |

If the limit is 0 or 1, adjust values to avoid negative numbers or unrepresentable structures. Never assume all systems count the root node the same way.

### Creating Controlled Nested Structures

Java example building a singly linked object chain of known depth:

```java
final class Node {
    final Node child;

    Node(Node child) {
        this.child = child;
    }
}

static Node nestedNode(int levels) {
    Node node = null;
    for (int i = 0; i < levels; i++) {
        node = new Node(node);
    }
    return node;
}
```

This creates a node chain useful for testing traversal algorithms or serializers. Note that `levels` counts nodes, whereas depth under a root convention could be `levels` or `levels - 1`.

### High Depth Does Not Automatically Mean a Bug

If the system rejects over-limit data, the expected result is a controlled response, not an unhandled crash or `StackOverflowError`. If the product supports deep nesting, tests must verify completion within resource budgets and accurate data preservation.

## 7. Testing Width and Total Node Count

A shallow structure can still contain huge numbers of elements—for example, a JSON object with tens of thousands of properties or a huge array of small objects.

Suppose the API caps total items at `N`:

- `N-1`: just below limit.
- `N`: right at limit.
- `N+1`: over limit.

If the limit applies per collection rather than per document, test both distributions:

- One collection exceeding the limit.
- Multiple small collections whose sum exceeds the document-wide limit.

### Distinguishing Per-Node Limits from Whole-Structure Limits

For example, a system might allow up to 100 items per array but up to 1,000 nodes across the entire document. A document with 20 arrays of 60 items each complies with the per-array cap yet exceeds the global cap.

Tests must verify the exact scope where counters are tracked:

- Per collection.
- Per object.
- Per document.
- Per request or session.
- Across an entire campaign or tenant if limits are shared.

### Same Node Count, Different Shapes

To evaluate algorithms, construct at least two shapes with similar total node counts:

- A wide, shallow tree.
- A narrow, deep tree.

If costs or behaviors diverge sharply, limits on both total nodes and depth may be needed. Do not set a single generic limit and assume it protects every data shape.

## 8. Recursive Structures, Cycles, and Shared References

Not all linked data is a tree. A graph can contain:

- Multiple nodes referencing a single shared node.
- Direct or indirect cycles.
- Self-references, where a node points to itself.
- Long paths with small total node counts.
- Multiple paths to the same node.

If an algorithm assumes tree structure while the input is actually a graph, it may loop infinitely or process nodes repeatedly. Depth limits alone do not resolve cycles without a `visited` set or cycle-detection policy.

### Test Conditions for Graphs

1. Empty graph.
2. Single node with no edges.
3. Linear chain of nodes.
4. One root node with many children.
5. Two branches referencing the same node.
6. Cycle of two or more nodes.
7. Self-reference if the data type permits.
8. Graph with total node count right at and over the limit.

Expected results must state whether the system rejects cycles, skips already-visited nodes, preserves references, or applies another policy. Do not assume parsers or serializers handle arbitrary graphs automatically.

### Recursion and StackOverflowError

Recursive algorithms consume call stack proportional to depth. When input is too deep, errors can strike before limit checks execute if depth is checked too late. A test should verify that limits are checked early enough to return a controlled business error.

If the application intentionally supports deep structures, an iterative algorithm using an explicit stack/queue may be required instead of recursion. Tests should evaluate behavior and resources against requirements rather than prescribing implementation details.

## 9. Size and Depth Must Be Tested Together

An input can be both large and deep. Varying one metric at a time isolates causes; combining metrics tests interactions and global limits.

Example with two factors:

- Size: small, near limit, over limit.
- Depth: shallow, near limit, over limit.

You do not need to test every combination when many factors exist. You can pick:

- Separate tests for each limit to isolate causes.
- Tests with both large size and high depth within valid bounds.
- Tests exceeding one limit while others remain normal.
- Tests exceeding multiple limits simultaneously to check rejection priority and stability.

If the system enforces limits across multiple layers, expected results should clarify which error takes precedence. For instance, a payload exceeding both max bytes and max depth may be rejected at request-reading time before parsing begins, so a depth error cannot be expected.

### Two-Factor Test Matrix

| Size | Depth | Goal |
|---|---|---|
| Small | Shallow | Valid baseline |
| Near limit | Shallow | Verify byte/element limit |
| Small | Near limit | Verify depth limit |
| Near limit | Near limit | Verify interaction inside valid domain |
| Over size | Shallow | Rejection due to size |
| Small | Over depth | Rejection due to depth |
| Over both | Over both | Verify precedence and early rejection |

## 10. Time Limits for a Single Input

Processing time per input is crucial in fuzzing and random data testing. An input can make a parser, algorithm, or expression take huge time even when small in size.

Distinguish clearly:

- **Wall-clock time:** elapsed real time from start to finish, including I/O waits and scheduling.
- **CPU time:** actual CPU time spent executing.
- **Wait time:** time spent waiting on network, locks, queues, or other services.
- **Business deadline:** completion milestone defined by the product contract.
- **Test harness timeout:** threshold for the runner to abort or flag a long run.

A test timeout does not automatically prove the system missed its deadline. On an overloaded CI host, wall-clock time can spike while CPU time stays low. Conversely, a CPU-bound algorithm can time out without any I/O wait.

### Determining Time Budgets

Time budgets should be based on:

1. SLAs or latency requirements if defined.
2. Baseline duration of the operation on representative data.
3. Test environment variance.
4. Operation risk level.
5. Iteration counts in property tests or fuzzing campaigns.
6. Overall allowed duration of the CI job.

Do not set timeouts razor-close to average execution time. Define thresholds using agreed criteria with margin for environmental variance. For performance testing, design dedicated benchmarks, control host machines, and analyze latency distributions rather than relying on single timeouts.

### Testing Time at Boundaries

If a deadline is `T`, you can test:

- Completing clearly before `T`.
- Completing near `T` within acceptable measurement tolerance.
- Exceeding `T`.
- Making no progress and triggering timeout.
- Being canceled before the deadline.

Do not write tests requiring millisecond-exact precision if the environment cannot guarantee it. Instead, use mock clocks/schedulers or intervals with defined tolerances.

## 11. Timeouts, Cancellation, and Stopping Processes

Timeouts can be applied at multiple layers:

- Timeout of a single function call or operation.
- Timeout of a test case.
- Timeout of a test worker or forked JVM.
- Timeout of one fuzz input execution.
- Timeout of the entire fuzzing campaign.
- Timeout of the CI job.

These layers can nest. For example, a test case runs 500 inputs; each input gets a 100 ms timeout; the whole test gets 60 seconds. If one input hangs, the runner must stop or isolate that run without losing results collected so far.

### Timeouts Do Not Always Stop Work

Some timeout mechanisms merely stop waiting and report failure while the underlying thread or child process keeps running. If the task ignores interruption, tests can leave behind runaway processes consuming CPU or holding resources.

Harness design must determine:

- Can the task be aborted via cancellation tokens or interruption?
- If not safely cancelable, must each input run in a separate process?
- Upon timeout, is the process terminated and are resources reclaimed?
- Are temporary files and external state cleaned up?
- Is the timeout classified as a SUT bug, environment failure, or harness timeout?

### Test-Level Timeout Example

In JUnit, you can set a time limit on a test or execution block. However, exact timeout mechanics and thread handling depend on JUnit APIs and configuration. For tasks that may hang or ignore interruption, isolating via separate processes can be more reliable.

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.Timeout;

import java.util.concurrent.TimeUnit;

class ParserBudgetTest {

    @Test
    @Timeout(value = 2, unit = TimeUnit.SECONDS)
    void parserCompletesWithinTestBudget() {
        byte[] input = createBoundedInput();
        parse(input);
    }

    private byte[] createBoundedInput() {
        return new byte[] { '{', '}', '\n' };
    }

    private void parse(byte[] input) {
        // Call product parser and verify results per contract.
    }
}
```

Two seconds is purely illustrative, not a recommended SLA. Real tests must use representative input sizes, appropriate clocks, and suitable environments, and verify that timeouts actually halt work if required by the harness.

## 12. CPU, Memory, and Other Resource Budgets

Size, depth, and time correlate closely with resources. An input may stay under byte limits yet trigger massive allocations, object counts, comparisons, or recursive calls.

Budgets that may need monitoring:

- CPU time or processing step counts.
- Heap memory and peak allocation.
- Stack depth or stack usage.
- Temporary file sizes and created file counts.
- Socket, connection, or external-dependency request counts.
- Spawned threads, tasks, or coroutines.
- Database query counts and total query time.
- Total bytes read/written.

Not every test needs to measure everything. Monitor resources linked to relevant risks and contracts. For example, document parsers care about heap, depth, and CPU; archive processors care about decompressed bytes, entry counts, and time; APIs care about payloads, request rates, and connections.

### Measuring Resources Explainably

- Use isolated environments or container/worker resource caps.
- Record JVM version, heap limit, CPU count, and GC settings.
- Distinguish allocated heap, live heap, and peak memory when tools support it.
- Do not compare timings across differently spec'd machines without normalization.
- Avoid overly tight assertions on noisy measurements.
- Save logs or metrics when budgets are exceeded to identify which resource ran out.

### Containing the Impact of a Bad Input

For untrusted fuzzing, run workers inside environments with appropriate CPU, memory, time, network, and filesystem restrictions. If the target crashes or hangs, that worker can be terminated without crashing the entire campaign host.

## 13. Per-Run Budgets vs. Campaign-Wide Budgets

Individual inputs may fit within their own limits while the campaign as a whole blows its budget. Distinguish:

- **Per-input budget:** maximum budget for one input.
- **Per-test budget:** budget for one test case or property.
- **Worker budget:** budget for one fuzzing process.
- **Campaign budget:** total time or resources for the campaign.
- **CI job budget:** limit for the entire job or pipeline.

For example, a 10-minute campaign runs with 4 workers. Allowing up to 1 second per input does not mean each worker processes only 10 inputs. Harnesses usually need far shorter per-input timeouts to explore many cases, yet exact limits must come from baselines and test objectives.

### Budget Allocation

A plan might specify:

| Level | Example Budget | Purpose |
|---|---:|---|
| Single input | 100 ms CPU | Abort abnormally expensive inputs |
| Single test | 30 s wall-clock | Cap a property or test case |
| Single worker | 512 MiB memory | Isolate memory consumption |
| Single campaign | 10 minutes | Control exploration time |
| CI job | Per pipeline | Keep total feedback time within budget |

Numbers are illustrative. Measure baseline timings, data sizes, and environment costs to choose fitting bounds. Do not copy these numbers blindly into product defaults.

### Preventing One Input from Monopolizing Campaign Budget

If one input repeatedly runs near timeout, it throttles how many inputs get tested. Consider:

- Reducing maximum generator sizes in fast campaigns.
- Moving stress or performance tests to separate jobs.
- Using timeouts tuned by target type or input class.
- Stopping and saving counterexamples upon timeout.
- Partitioning workers so a slow target does not block the whole campaign.

Do not eliminate large data entirely. Dedicate a separate budget slice to controlled size-boundary and performance tests.

## 14. Generating Bounded Random Data

Generators must control size, depth, and data distribution. Generating fields independently at random can accidentally build huge object graphs or miss boundary values.

### Bounding Collection Sizes

When generating lists, cap both element count and per-element size. Total size approximates element count times average size, though object overhead, references, and copies add to actual footprint.

Pseudocode example:

```text
generator:
  item_count: 0..MAX_ITEMS
  item_size: 0..MAX_ITEM_BYTES
  total_encoded_bytes <= MAX_PAYLOAD_BYTES
```

Enforcing total encoded bytes may require a generator aware of remaining budget. Generating first and filtering oversized payloads later discards too many samples and ruins efficiency.

### Bounding Recursive Structure Depth

When generating trees or nested objects, pass `remainingDepth` into child generators. At 0, generate only leaf nodes or childless values.

```java
Node generateNode(int remainingDepth) {
    if (remainingDepth <= 0) {
        return new Node(null);
    }
    return new Node(generateNode(remainingDepth - 1));
}
```

This shows a single-branch tree. For branching trees, also cap total nodes or children per node; capping depth alone still permits exponential node growth.

### Intentional Data Distribution

A useful campaign generates across multiple categories:

- Small, common data.
- Empty or minimal data.
- Near-limit data.
- Large yet valid data.
- Over-limit data.
- Deep, wide, or oddly shaped data.
- Malformed and truncated data.

If every run creates tiny data, boundary bugs stay hidden. If every run creates maximal data, campaigns run slowly and miss other input classes.

## 15. Designing Corpora and Seeds for Fuzzing

A corpus is the set of initial or retained inputs that fuzzing mutates to explore further. A good corpus starts the campaign with meaningful structural diversity.

### Selecting Corpora by Size and Structure

Include:

- A few smallest valid inputs.
- Inputs representing each structural form.
- Inputs near depth limits.
- Inputs near element-count limits.
- Inputs with Unicode strings and varied bytes if relevant.
- Malformed inputs exercising error-handling paths.
- Previously discovered counterexamples approved as regression seeds.

Do not populate a corpus exclusively with large files. Structurally diverse corpora generally outperform collections of nearly identical big files.

### Seeds and Reproducibility

Save seeds or replay recipes matching the tool used. Alongside seeds, record:

- Target version and source revision.
- Fuzzing engine version and configuration.
- Size, depth, timeout, and resource limits.
- Counterexample input or artifact path.
- Environment info and stop reason.

A seed reproduces runs only when the generator, version, configuration, and execution flow match closely enough. Whenever possible, save the exact failing input bytes for deterministic regression tests.

### Avoiding Accidental Budget Overruns from the Corpus

Audit input corpora before running:

- Byte size per file.
- Total corpus storage.
- Depth and node counts if safe parsers exist.
- Data formats and types.
- Duplicates or near-duplicates adding no discovery value.

If a corpus includes files exceeding normal test budgets, separate them into a dedicated stress suite rather than letting normal campaigns time out repeatedly.

## 16. Testing Parsers and Decoders

Parsers and decoders regularly handle untrusted data, so bounds must be enforced before and during parsing.

Key metrics:

- Input byte count.
- Generated token or element count.
- Nesting depth.
- String and field-name lengths.
- Reference or link counts.
- Post-decompression/decoding data size.
- Accumulated syntax error count before aborting.
- CPU time and peak memory.

### Input Types to Test

1. Empty file.
2. Whitespace-only file.
3. Minimal single token or node.
4. Small valid document.
5. Valid document near byte limit.
6. Valid document near depth limit.
7. Shallow document with many nodes.
8. Deep yet narrow document.
9. Document exceeding a limit.
10. Document truncated at start, middle, or end.
11. Invalid encoding or malformed byte sequence.
12. Compressed data whose decompressed size exceeds limits.

### Expected Results for Over-Limit Parsers

When inputs exceed bounds, verify:

- Deterministic error returned per contract.
- No crashes, hangs, or resource exhaustion.
- No partial state left affecting subsequent requests.
- Buffers, streams, and temporary files released.
- Entire oversized or sensitive payloads not dumped to logs.
- No wasteful parsing continuing after the limit breach is already known.

If the parser supports partial parsing, expected results must state what data is accepted and how the remainder is reported. Do not assume full rejection if the contract specifies streaming or partial results.

## 17. Testing Expressions and High-Growth-Cost Algorithms

Even a small input can trigger huge runtimes if the algorithm has high complexity or pathological worst cases.

Watch out for:

- Regular expressions with repeating patterns causing heavy backtracking.
- Matching or search algorithms with many duplicate items.
- Parsers with ambiguous grammars or heavy backtracking branches.
- Graph algorithms exploring exponentially many paths.
- Expression or query evaluators with deeply nested operators.

You do not need to predict exact complexity for every input to design tests. Compare runtime and resources as sizes scale across chosen levels, while setting upper limits.

### Checking Cost Growth Trends

For input size `n`, measure points `n`, `2n`, and `4n` in a controlled environment. The goal is spotting abnormal scaling trends, not proving Big-O from a few runs.

If runtime climbs sharply:

1. Save the slow input.
2. Minimize the input if tools support it.
3. Inspect which path or handler consumes the time.
4. Determine whether it falls inside valid domain or outside contract.
5. Compare against performance requirements and resource limits.

### Do Not Confuse Stress Testing with Regular Fuzzing

Fuzzing prioritizes volume and diversity of inputs to find bugs. Stress/performance testing intentionally applies heavy data, load, and controlled measurements to assess capacity. Both can share generators, yet budgets, environments, and pass/fail criteria should stay separate.

## 18. Controlling Time and Resources in Property-Based Testing

Property tests can generate hundreds or thousands of inputs per property. If each case builds big object graphs or calls external systems, total runtime spikes.

Recommended practices:

- Cap collection sizes and object graph depth per goal.
- Separate fast generators from stress generators.
- Use mock clocks or schedulers when verifying deadlines.
- Set test timeouts with real task cancellation.
- Cap retry counts inside tests to prevent unbounded loops.
- Save seeds and counterexamples.
- Run resource-heavy tests in separate groups or isolated workers.
- Monitor how many samples get filtered out or hit generator bounds.

### Testing Multiple Budget Tiers

Organize by tier:

| Test Group | Data Size | Time/Resource Budget | Goal |
|---|---|---|---|
| Fast property | Small to medium | Low budget | Run frequently in CI |
| Boundary property | Near product limits | Medium budget | Test boundaries and over-limit rejection |
| Fuzzing campaign | Diverse distribution, capped | Explicit campaign budget | Explore paths and counterexamples |
| Stress/performance | Planned large sizes | Isolated environment | Measure capacity and resource trends |
| Regression corpus | Known failing inputs | Stable runtime | Guard fixed defects |

Do not share one generator config across all tiers. A fast suite can keep inputs small, while dedicated campaigns spend larger budgets probing near product limits.

## 19. Classifying Results: SUT Bug, Timeout, or Test Limit?

When an input fails a test, classify the cause accurately.

| Observation | Initial Interpretation | Evidence to Collect |
|---|---|---|
| SUT returns size-limit error per contract | Possibly expected behavior | Error code, message, and post-processing state |
| SUT crashes or runs out of memory on valid in-bounds input | Likely product defect | Heap/stack, input, logs, and environment |
| Input exceeds generator budget before reaching SUT | Test harness discarded input | Size, generator config, and discard reason |
| Test runner hits timeout | Test or SUT timeout needing investigation | Wall time, CPU time, thread dump, input, and timeout layer |
| Worker killed by memory limit | Worker budget exceeded or SUT abnormal allocation | Peak memory, exit code, container limit, and input |
| External service responds slowly | Likely environment/dependency issue | Trace, wait duration, and dependency state |
| Input parsed partially | Valid or invalid depending on contract | Offset, bytes read, state, and partial-result rules |

Do not automatically label every timeout a SUT performance bug. Check the test harness, host machine, external dependencies, and which clock was measured.

### Reporting an Over-Budget Counterexample

A useful report records:

- Test or fuzz target.
- Input or seed and reproduction steps.
- Byte size, depth, node count, or element count.
- Wall-clock and CPU times if available.
- Memory/stack usage and applied limits.
- Which timeout or resource limit layer fired.
- Observed SUT behavior.
- Contractual expectation.
- Initial conclusion and next verification steps.

## 20. Complete Design Example: JSON Document Parser

Suppose a service accepts JSON documents. Illustrative hypothetical rules:

- Max payload 1 MiB in UTF-8 bytes.
- Max nesting depth 32, counting root as level 1.
- Max total nodes 20,000.
- Parser must return a result or controlled error within 500 ms in a standardized test environment for functional-suite inputs.
- When exceeding limits, it must not terminate abnormally or hold resources indefinitely.

These values are examples only. Real systems must take limits from approved contracts and SLAs.

### Defining Factors and Test Domains

| Factor | Representative Domain/Values | Limit |
|---|---|---|
| Payload bytes | 0, 1, below limit, at limit, over limit | 1 MiB |
| Depth | 1, 2, below limit, at limit, over limit | 32 levels |
| Node count | Few, near limit, at limit, over limit | 20,000 nodes |
| Structure | Long strings, wide arrays, deep objects, mixed | Per JSON domain |
| Time | Completed, near timeout, timeout | 500 ms in example environment |

### Test Cases

| ID | Data | Expectation |
|---|---|---|
| JSON-EMPTY | Empty payload | Syntax error per contract; no crash |
| JSON-SMALL | Small valid object | Parses successfully with accurate data |
| JSON-BYTE-BELOW | Valid, 1 byte under limit | Parses if other limits satisfied |
| JSON-BYTE-AT | Valid, exactly 1 MiB | Parses if other limits satisfied |
| JSON-BYTE-OVER | Syntactically valid yet > 1 MiB | Rejected for size before or during parse per contract |
| JSON-DEPTH-AT | Depth exactly 32 | Parses successfully |
| JSON-DEPTH-OVER | Depth 33 | Controlled rejection; no `StackOverflowError` |
| JSON-NODES-AT | Exactly 20,000 nodes | Parses if other limits satisfied |
| JSON-NODES-OVER | 20,001 nodes | Controlled rejection |
| JSON-WIDE | Shallow array with many nodes | Verify node count and runtime |
| JSON-DEEP | Deeply nested object with few nodes | Verify depth independently of node count |
| JSON-UNICODE | Unicode strings with multi-byte UTF-8 | Measure bytes in exact charset |
| JSON-TIME | Valid high-cost input within limits | Completes within defined threshold |
| JSON-MALFORMED | Truncated or invalid syntax near limits | Controlled error and resource cleanup |

### Oracles and Evidence

- Verify byte count using the exact encoding defined by the contract.
- Use generators creating structures with controlled depth and node counts.
- Verify the parser stays within published limits.
- Check error types and service state after rejection.
- Record processing time, comparing against SLAs only on standardized environments.
- Run over-limit inputs in isolated workers to protect the rest of the test suite.

## 21. Java Example: Generating Bounded Inputs and Measuring Size

A good generator avoids creating uncontrolled structures. The simple example below builds an ASCII payload of exact byte length; for Unicode, count bytes after encoding.

```java
import java.nio.charset.StandardCharsets;

static byte[] asciiPayload(int byteCount) {
    if (byteCount < 0) {
        throw new IllegalArgumentException("byteCount must be non-negative");
    }

    byte[] bytes = new byte[byteCount];
    for (int i = 0; i < bytes.length; i++) {
        bytes[i] = 'a';
    }
    return bytes;
}

static int utf8Size(String value) {
    return value.getBytes(StandardCharsets.UTF_8).length;
}
```

For JSON payloads, you cannot repeat arbitrary characters while keeping syntax valid. Build structures from domain objects or generators, serialize with the real serializer, and adjust element counts or field lengths to reach target sizes. Verify byte length after serialization, since braces, field names, and delimiters consume space too.

### Building Structures by Depth and Node Count

When testing depth, generators must track current level or remaining depth. When testing total nodes, maintain a shared node budget counter. If both limits apply, stop creating children when either budget runs out.

```text
generate(nodeBudget, remainingDepth):
  if nodeBudget == 0:
      return leaf

  if remainingDepth == 0:
      return leaf

  choose childCount within remaining node budget
  generate each child with reduced budget and depth
```

This pseudocode needs a strategy to split `nodeBudget` across branches so total nodes never exceed the cap. Never pass the entire remaining budget unmodified to every child, or total node counts can explode exponentially.

## 22. Testing Streaming and Incrementally Read Inputs

Not every system buffers the full payload into memory before processing. Streaming parsers, uploads, and consumers read chunk by chunk.

Metrics to consider:

- Size of each chunk.
- Total bytes read.
- Chunk count.
- Empty chunks or final chunk.
- Data split mid-token or mid-multi-byte character.
- Data arrival rate and wait times between chunks.
- Behavior when total bytes exceed limits mid-stream.

### Test Conditions for Streaming

1. Single chunk holding an entire small payload.
2. Multiple small chunks assembled into a valid payload.
3. Chunk ending right at a token boundary.
4. Chunk ending inside a multi-byte UTF-8 sequence.
5. Total bytes right at limit.
6. Total bytes exceeding limit on the final chunk.
7. Producer stops sending before payload finishes.
8. Producer sends slower than timeout or deadline.
9. Consumer canceled mid-read.

Expected results must verify read data, stream state, errors, resource cleanup, and ability to handle the next request. Never check only the exception while ignoring unclosed sockets, file descriptors, or buffers.

## 23. Environment-Dependent Time and Data

Timing tests can turn flaky if affected by CPU load, GC, I/O, or thread scheduling. To reduce noise:

- Separate timeout logic tests from performance benchmarks.
- Use mock clocks for deadline rules where possible.
- Use mock schedulers to test backoff or retries.
- Run benchmarks on standardized environments.
- Warm up the JVM for sustained performance measurements.
- Repeat runs and examine distributions instead of single samples.
- Record host, JVM, heap, and worker configuration.
- Avoid tight absolute wall-clock assertions in functional tests.

If the goal is verifying that the system halts past a deadline, use simulated time for logic verification and a wider-tolerance integration test for real wiring.

## 24. Protective Bounds Must Not Mask Product Bugs

A defect can go undetected if the generator or harness drops inputs before the SUT sees them. For example, the product accepts 1 MiB payloads while the generator caps at 64 KiB; tests never exercise real limits.

Review questions:

- Do generators emit data near actual product limits?
- Are harness timeouts shorter than SLAs, blocking requirement verification?
- Are pre-SUT discarded inputs logged or wrongly counted as passes?
- Do fuzzing configs skip large inputs without a dedicated campaign?
- Are there standalone tests for over-limit inputs and proper rejections?
- Are there tests for large yet valid data?

When a generator skips an input for exceeding test budgets, that is not a SUT pass. Reports should cleanly separate `discarded`, `skipped`, `timed out`, `crashed`, `rejected by product`, and `passed` under clear definitions.

## 25. Common Mistakes

- **Bounding byte count only:** misses deep nesting, high node counts, and expensive algorithms.
- **Bounding depth only:** shallow structures can still hold millions of items.
- **Inconsistent depth counting:** boundary tests conflict across components.
- **Confusing characters with bytes:** Unicode makes encoded size differ from character count.
- **Ignoring post-decompression size:** small payloads expand into massive data.
- **Using test timeouts as product SLAs:** the two limits serve distinct goals and scopes.
- **Timeouts that stop waiting without stopping work:** workers keep burning resources.
- **Testing only small inputs:** misses behavior at and beyond limits.
- **Testing only huge inputs:** misses empty, minimal, and small-yet-deep classes.
- **Generating overly wide data then filtering most out:** slashes valid sample yield and campaign efficiency.
- **Ignoring total node counts in branching trees:** depth is bounded while nodes explode.
- **Failing to detect cycles in graphs:** traversals can loop forever.
- **Mixing fuzzing with stress testing:** blurs defect discovery and capacity measurement.
- **Not saving seeds and failing inputs:** counterexamples become irreproducible.
- **Treating discarded inputs as passes:** skews coverage and pass metrics.
- **Not gathering evidence on timeouts or OOMs:** obscures whether SUT, harness, or environment failed.

## 26. Process for Designing Bounds on Test Inputs

1. **Read source requirements.** Identify product limits, SLAs, payload contracts, and resource constraints.
2. **Identify data types.** Files, strings, JSON/XML, collections, graphs, streams, expressions, or commands.
3. **Choose measurement units.** Bytes, code points, tokens, nodes, depth, edges, item counts, or time.
4. **Define counting scopes.** Per element, per collection, per document, per request, or campaign-wide.
5. **Define counting rules.** Root depth, encoded bytes, shared references, and decompressed size.
6. **Set boundary values.** Minimums, 0, 1, `L-1`, `L`, `L+1`, and representative points.
7. **Create varied structural shapes.** Wide/shallow, narrow/deep, node-heavy, cyclic, or mixed data.
8. **Set time and resource budgets.** Per-input, per-test, worker, campaign, and CI job.
9. **Design stopping mechanisms.** Timeouts, cancellation, process isolation, cleanup, and reporting.
10. **Build bounded generators/corpora.** Generate valid, over-limit, and malformed data with useful distributions.
11. **Define oracles.** Responses, states, resources, times, and cleanup behavior.
12. **Classify results.** Pass, reject by contract, discarded, timeout, crash, resource exhaustion, or environment failure.
13. **Save evidence and reproducibility.** Seeds, inputs, configs, logs, and versions.
14. **Review bounds.** Whenever contracts, environments, parsers, or data structures change.

### Bounds Specification Template

| Field | Content to Record |
|---|---|
| Requirement ID | Source requirement or SLA ID |
| Input type | Type of input under test |
| Size unit | Bytes, code points, tokens, nodes, elements... |
| Product limit | Contractual limit |
| Test generator limit | Cap on generated data |
| Depth definition | How nesting levels are counted |
| Width/node limit | Element, node, or edge cap |
| Time budget | CPU/wall-clock/deadline and scope |
| Resource budget | Heap, stack, disk, threads, network... |
| Overflow behavior | Reject, abort, partial result, or other policy |
| Cleanup behavior | How resources are freed on error/timeout |
| Evidence | Input, seed, metrics, logs, and outcome |

### Bounds Test Case Template

| Field | Content to Record |
|---|---|
| Test ID | Unique test identifier |
| Requirement/Limit ID | Limit under verification |
| Input shape | Wide, deep, large, malformed, or mixed |
| Size/depth | Concrete values and units |
| Seed/input artifact | How to reproduce the data |
| Preconditions | Configuration and environment state |
| Execution budget | Test timeout and resource caps |
| Expected result | Accept, reject, or complete within budget |
| Cleanup expectation | Buffers, streams, files, threads, and state released |
| Evidence | Time, memory, error, response, and logs |

## 27. Pre-Run Checklist for Fuzzing or Random Data Testing

- Product limits are identified from authoritative requirements or contracts.
- Product limits are separated from generator, harness, and campaign limits.
- Size units match real-world data.
- Bytes, characters, code points, and decompressed sizes are distinguished where needed.
- Counting rules for depth, width, and total node count are defined.
- Tests exist for 0, 1, below limit, at limit, and over limit.
- Both wide/shallow and narrow/deep shapes exist for nested data.
- Cycles, shared references, and recursion are accounted for.
- Timeouts have clear scopes and actually halt running tasks.
- CPU, memory, stack, disk, and external dependencies are bounded as needed.
- Separate budgets exist for single input, single test, worker, and entire campaign.
- Generators produce boundary data without discarding most samples.
- Corpora are diverse and have seeds or artifacts for reproduction.
- Timeouts, crashes, rejections, and discards are classified separately.
- Cleanup and post-rejection/post-timeout state are verified.
- Reports carry sufficient data to attribute failures to SUT, harness, or environment.

Bounding size, depth, and time is part of test design, not merely run configuration. By defining the right units, counting scopes, boundary values, and resource budgets, teams can explore large or unusual inputs while keeping campaigns stable. More importantly, every outcome can be interpreted against the contract: valid inputs must be handled cleanly within bounds, over-limit inputs must be handled safely, and harness or environment failures must be cleanly separated from product defects.
