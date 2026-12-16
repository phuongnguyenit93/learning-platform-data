# Reading Lambda Stack Traces and Tracing Failing Transformations

In functional programming with Java, a pipeline can look very concise:

```java
List<Integer> values = rawValues.stream()
    .map(String::trim)
    .map(Integer::parseInt)
    .filter(n -> n > 0)
    .collect(Collectors.toList());
```

Yet when one element has the value `"N/A"`, the program can throw `NumberFormatException`. The stack trace then contains not only business code; it also includes frames such as `ReferencePipeline`, `Spliterators`, `ReduceOps`, or compiler-generated method names: `lambda$...`. Beginners easily blame the `collect(...)` line at the end, even though **the failing transformation is `Integer::parseInt` at an earlier stage**.

This lesson shows how to read that information as an execution map. We will focus on **correlating stack traces with the transformation chain**, rather than merely adding `try/catch` to make exceptions disappear. Thinking in terms of **pure functions, immutable data, composition, and controlled side effects** will help reproduce, decompose, and trace errors; at the same time, Java Stream, `Optional`, and `CompletableFuture` introduce nuances regarding laziness and asynchronous boundaries.

**Context:** the **Debugging and Readability** chapter, **FUNCTIONAL_PROGRAMMING** module. The main examples use Java 8 or later. The displayed stack traces are **illustrative shapes only**: actual method names, line numbers, internal classes, and module info depend on the JDK, compiler, library version, and runtime setup. Do not test logic by matching every line of a stack trace verbatim.

## Learning Objectives

After this lesson, the learner will be able to:

1. Identify **exception type, message, throw point, call stack, `Caused by`, and `Suppressed`**.
2. Explain `lambda$...` method names, method references, and internal Stream frames in a Java stack trace.
3. Distinguish the **line that triggers evaluation** at the terminal operation from the **stage that actually throws**.
4. Read a `filter → map → flatMap → collect` execution path in terms of data and identify the offending element.
5. Break a long pipeline down into **named and independently testable** transformations.
6. Design contextual errors that **preserve `cause`**, without turning every failure into `null` or `Optional.empty()`.
7. Understand the differences between errors in sequential Streams, parallel streams, and `CompletableFuture`.
8. Use logging, debuggers, and controlled callback wrappers without introducing side effects that alter business semantics.
9. Recognize the limits of `peek`, lazy evaluation, `findFirst`, `count`, short-circuiting, and repeated evaluation.
10. Distinguish element errors, input data errors, program bugs, and I/O boundary errors.
11. Build a deterministic bug reproduction workflow using tests, immutable data, and sufficient diagnostic info.
12. Apply a checklist to isolate bugs without leaking sensitive data or hiding root causes.

## 1. What Questions Does a Stack Trace Answer?

When an unhandled Java exception occurs, the runtime typically prints output like:

```text
Exception in thread "main" java.lang.NumberFormatException:
    For input string: "N/A"
    at java.base/java.lang.NumberFormatException.forInputString(...)
    at java.base/java.lang.Integer.parseInt(...)
    at com.example.ImportJob.lambda$parse$0(ImportJob.java:42)
    at java.base/java.util.stream.ReferencePipeline$3$1.accept(...)
    ...
    at com.example.ImportJob.parse(ImportJob.java:45)
    at com.example.ImportJob.main(ImportJob.java:18)
```

In this illustration, `...` represents omitted frames. A stack trace shows **which calls were active when the exception was created/thrown and which calls it passed through**, not necessarily the full **data history** that flowed through the pipeline.

Reading from top to bottom:

- `java.lang.NumberFormatException`: the actual failure type.
- `For input string: "N/A"`: the message helping identify the malformed input.
- `Integer.parseInt(...)`: the library operation that detected the string could not be parsed as a number.
- `ImportJob.lambda$parse$0(ImportJob.java:42)`: the application method/lambda passing data to the parser.
- `ReferencePipeline...accept(...)`: a Stream execution mechanism frame.
- `ImportJob.parse(ImportJob.java:45)`: the outer call site running the terminal operation.
- `main(...)`: the top-level entry point.

**Key takeaway:** a stack trace suggests the execution path and throw site. It **does not by itself prove where `"N/A"` originated**, does not guarantee the order in which all callbacks ran, and does not report which elements succeeded beforehand.

## 2. Four Questions to Answer Before Editing Code

For an error in a pipeline, ask four questions:

1. **What was thrown?** What is the exact exception type and `message`?
2. **Where was it thrown?** Which application code frame closest to the throw site points to which file and line?
3. **Which stage was running?** `map`, `filter`, `flatMap`, `sorted`, terminal operation, or async callback?
4. **What input value entered that stage?** Can it be reproduced with a minimal element or an immutable snapshot?

Workflow moving from technical trace to business data:

```mermaid
flowchart TD
    A["Exception / stack trace"] --> B["Error type and root cause"]
    B --> C["Application code frame and line number"]
    C --> D["Stage: map/filter/flatMap/collector"]
    D --> E["Value entering the stage"]
    E --> F["Pure test with minimal input"]
    F --> G["Fix rule or validation"]
    G --> H["Verify pipeline and boundary"]
```

Do not start by **deleting error messages**, adding `catch (Exception e) { return null; }`, or guessing that `parallelStream` is the root of all problems.

## 3. Distinguishing Exception Header, Stack Frame, and Cause

A stack trace typically has three layers of information:

| Component | Example | How to interpret |
| --- | --- | --- |
| Exception class | `NumberFormatException` | Kind of failure |
| Exception message | `For input string: "N/A"` | Fact supplied by the exception |
| Stack frame | `ImportJob.lambda$parse$0(ImportJob.java:42)` | Execution position on the call stack |
| Cause chain | `Caused by: ...` | Underlying wrapped exception |
| Suppressed | `Suppressed: IOException` | Secondary error accompanying the primary exception |
| Async wrapper | `CompletionException` | Wrapper for asynchronous failure |
| Native/runtime frame | `ReferencePipeline...accept` | Library execution mechanics |

A **stack frame** is read at the level:

```text
fully.qualified.ClassName.methodName(FileName.java:lineNumber)
```

In Java 9+, the prefix before the class sometimes includes a **module name**, such as `java.base/`. `lineNumber` requires line metadata in the class file and may show `Unknown Source` if metadata is absent.

**Reading tip:** distinguish **where the exception originated** from **where it surfaced and halted the program**. With lazy Streams, the two places are often on different lines of code.

## 4. What Is a `lambda$...` Name?

Since Java 8, the compiler may generate a helper method for a lambda body, named roughly like:

```text
OrderPipeline.lambda$process$0(OrderPipeline.java:37)
```

A lambda:

```java
orders.stream()
    .map(order -> normalize(order.code()))
    .collect(Collectors.toList());
```

may appear as a frame `lambda$process$0`. The name hints that the lambda resides inside a method like `process`; the numeric suffix is an **implementation detail** and is unstable when you add/remove lambdas or switch compilers.

**Do not infer that:**

- `$0` means the first element.
- `$1` means the second stage in the pipeline.
- Every lambda always has a fixed method name.
- Finding `$0` alone identifies the fault source.

Compiler-generated method names, lambda object organization, and runtime call sites can vary. **The line number in application code, source context, and exception type matter far more than the synthetic suffix.**

### Method references can display differently from explicit lambdas

Both forms:

```java
.map(Integer::parseInt)
```

and:

```java
.map(text -> Integer.parseInt(text))
```

have similar semantics for valid inputs, yet **the stack trace shape can differ**. A method reference may jump directly into library frame `Integer.parseInt` and Stream frames without a `lambda$...` frame in your source code. An explicit lambda often creates a convenient source line for setting breakpoints.

Do not replace every method reference with a lambda just to “prettify” traces. Name business steps properly and use deliberate instrumentation when needed.

## 5. What Do Internal Stream Frames Tell Us?

A sequential pipeline stack trace may contain:

```text
java.util.stream.ReferencePipeline$3$1.accept(...)
java.util.stream.ReferencePipeline$2$1.accept(...)
java.util.ArrayList$ArrayListSpliterator.forEachRemaining(...)
java.util.stream.AbstractPipeline.copyInto(...)
java.util.stream.AbstractPipeline.wrapAndCopyInto(...)
java.util.stream.ReduceOps$ReduceOp.evaluateSequential(...)
java.util.stream.AbstractPipeline.evaluate(...)
java.util.stream.ReferencePipeline.collect(...)
```

These names are illustrative only. JDK internals can change across versions; never **guess that `$3` is always `map`** or `$2` is always `filter` without checking the specific JDK source.

We can read **general roles**:

- `Spliterator`: mechanism for traversing/splitting the source.
- `Sink.accept`/`ReferencePipeline...accept`: an element being pushed through a stage.
- `AbstractPipeline`: pipeline construction/execution machinery.
- `ReduceOps`, `FindOps`, `ForEachOps`: respective terminal operation paths.
- `collect`, `reduce`, `findFirst`, `forEach`: where pipeline execution was requested.

**Practical habit:** when seeing many JDK frames, find the **application code frame closest to the throw site** and map it back to the stage. Do not waste time trying to fix `ReferencePipeline` just because it appears in the trace.

## 6. Lazy Evaluation: Stages Declared First, Run at Terminal

A Stream pipeline typically evaluates intermediate operations **lazily**:

```java
Stream<Integer> pipeline = raw.stream()
    .map(Integer::parseInt)
    .filter(n -> n > 0);

// Stream not consumed yet.
List<Integer> result = pipeline.collect(Collectors.toList());
```

Suppose `raw = ["10", "N/A", "30"]`. The exception typically surfaces when terminal `collect(...)` begins traversing, not on the line assigning `pipeline`.

Diagram:

```mermaid
sequenceDiagram
    participant App as Application
    participant Stream as Stream pipeline
    participant Mapper as Integer.parseInt
    App->>Stream: Build map/filter
    Note over Stream: Elements not traversed yet
    App->>Stream: collect(...)
    Stream->>Mapper: parseInt("10")
    Mapper-->>Stream: 10
    Stream->>Mapper: parseInt("N/A")
    Mapper--xStream: NumberFormatException
    Stream--xApp: Exception propagates to terminal
```

Thus, a trace containing both `lambda$...` and `collect(...)` **does not mean `collect` directly corrupted the value**. `collect` merely triggered the work that the mapper described.

### How this differs from eager calls

```java
List<Integer> parsed = new ArrayList<>();

for (String text : raw) {
    parsed.add(Integer.parseInt(text));
}
```

In an imperative loop, the error is thrown immediately on the corresponding iteration. Streams shift evaluation timing to the terminal, yet the failing parse is **the exact same computation**.

## 7. Terminal Operations Do Not Necessarily Visit Every Element

Having a terminal does not mean every callback runs once per element.

```java
List<String> raw = Arrays.asList("10", "N/A", "30");

Optional<Integer> first = raw.stream()
    .map(Integer::parseInt)
    .findFirst();
```

With an ordered List source and sequential pipeline, `findFirst()` can return `Optional.of(10)` **without evaluating `"N/A"`**. However:

```java
List<Integer> all = raw.stream()
    .map(Integer::parseInt)
    .collect(Collectors.toList());
```

needs results from the whole source and therefore encounters `"N/A"`.

This means:

- The same mapper may “succeed” with one terminal and fail with another.
- Reordering `limit`/`filter` stages can change which elements are evaluated.
- On a parallel stream, work may be scheduled for multiple elements; **do not rely on callback counts to record business effects**.
- `count()` can leverage source size characteristics to skip calling a mapper when its output is unnecessary; never use side effects in `map`/`peek` as mandatory counters.

**Read traces alongside the terminal and short-circuit conditions**; do not conclude “the mapper has no bugs” merely because one `findFirst()` succeeded.

## 8. Is the Fault in an Element or in the Formula?

With parsing:

```java
Integer.parseInt("12");  // Succeeds
Integer.parseInt("N/A"); // NumberFormatException
```

We must distinguish:

- **Invalid but expected data:** letters entered into a numeric-only field.
- **Transformation bug:** `substring` with wrong index, division by zero due to a broken formula.
- **Inter-stage contract mismatch:** earlier stage produces `null`, later stage invokes a method on `null`.
- **Environmental effect:** mapper calls DB/HTTP and gets a timeout or I/O exception.
- **Race condition:** callback reads a mutable object modified by another thread.

These categories require different remedies. Invalid data can be validated and returned as structured errors. Bugs must be fixed in the transformation. I/O must be handled at boundaries. Races require snapshots or proper synchronization.

**Do not turn every exception into `Optional.empty()`**: “no valid data” and “database is down” are not the same business outcome.

## 9. From Trace to the Offending Element

A long pipeline often loses sight of the input value:

```java
List<Long> totals = rows.stream()
    .map(String::trim)
    .map(String::toUpperCase)
    .map(CsvRow::parse)
    .map(Invoice::totalCents)
    .collect(Collectors.toList());
```

`CsvRow` and `Invoice` are hypothetical types. If the trace points to `NumberFormatException` inside `CsvRow.parse`, you still do not know which exact row failed without input context.

You can extract a function with context:

```java
static Invoice parseRow(String raw, int rowIndex) {
    try {
        return CsvRow.parse(raw.trim());
    } catch (NumberFormatException ex) {
        throw new IllegalArgumentException(
            "Invalid numeric field at row=" + rowIndex,
            ex
        );
    }
}
```

**Preserve `ex` as the cause** so callers can inspect `Caused by: NumberFormatException` and the original stack trace. The outer message adds **row position**, without printing potentially sensitive whole rows.

In systems receiving user data, logging `rowIndex`/record ID/field kind is usually safer and more useful than logging entire payloads.

## 10. Do Not Wrap Exceptions While Losing the Cause

Wrong:

```java
try {
    return parse(raw);
} catch (Exception ex) {
    throw new IllegalStateException("Import failed");
}
```

Because `ex` was dropped, callers only see the new wrapper and lose the `Caused by` trail back to the original exception.

Better:

```java
try {
    return parse(raw);
} catch (NumberFormatException ex) {
    throw new IllegalArgumentException(
        "Import failed at field=quantity",
        ex
    );
}
```

Things to consider:

1. Catch only error types **this boundary knows how to interpret**.
2. Add structured context to the message, such as stage, row ID, and field.
3. Preserve the original cause.
4. Avoid wrapping the same error at every layer with redundant messages.
5. Avoid logging the full stack trace and rethrowing at every layer: this creates duplicate logs.
6. Avoid catching `Throwable` or `Error` and “swallowing” serious infrastructure failures.

### What is a cause chain?

Example:

```text
java.lang.IllegalArgumentException:
    Import failed at field=quantity, row=18
    at app.ImportService.parseRow(ImportService.java:72)
    ...
Caused by: java.lang.NumberFormatException:
    For input string: "N/A"
    at java.lang.Integer.parseInt(Integer.java:...)
    at app.CsvRow.parse(CsvRow.java:35)
    ...
```

Read from outside in: the wrapper states **which business action failed**, while the cause states **the specific technical error**. `... 5 more` in Java traces means shared frames with the outer trace were abbreviated, **not that information was lost**.

## 11. Naming Stages to Make Stack Traces Readable

A short pipeline might initially be written:

```java
List<Order> result = raw.stream()
    .map(x -> parse(x))
    .map(x -> enrich(x))
    .filter(x -> allowed(x))
    .collect(Collectors.toList());
```

Yet if each lambda grows to dozens of lines, a trace on failure often gives only `lambda$...` and **the line inside the lambda**, leaving the reader to figure out which transformation it belongs to.

One way to organize it:

```java
List<Order> result = raw.stream()
    .map(OrderParser::parse)
    .map(OrderEnricher::enrich)
    .filter(OrderPolicy::allowed)
    .collect(Collectors.toList());
```

Here the classes/methods are hypothetical domain components. When an exception occurs in `OrderParser.parse`, the frame name communicates **the business stage** better than a huge anonymous lambda.

Method names do not always appear cleanly at every method reference call site; **the debugger and source code** still must be cross-checked. Even so, naming methods makes individual steps **directly testable** and clarifies contracts at the code level.

### When to keep an explicit lambda?

For simple expressions:

```java
.filter(n -> n > 0)
.map(n -> n * n)
```

lambdas are usually clearer than a fleet of tiny helpers created solely to rename them. When logic involves validation, branching, exceptions, or external calls, **a named function with dedicated tests** is well worth it.

Avoid names like `step1`, `step2`, `transform2` when domain names such as `parseQuantity`, `normalizeSku`, `calculateTax` apply.

## 12. Reading Errors in `map`: Which Mapper Is the Culprit?

Example:

```java
List<String> values = Arrays.asList(
    "  3 ",
    "  8 ",
    " N/A "
);

List<Integer> doubled = values.stream()
    .map(String::trim)
    .map(Integer::parseInt)
    .map(n -> n * 2)
    .collect(Collectors.toList());
```

For `" N/A "`, the sequence is:

```text
raw = " N/A "
  -> trim            = "N/A"
  -> parseInt         = exception
  -> n * 2            never called for this element
  -> collect          driving the execution
```

Reading the trace should point to the **parse stage**, not the doubling stage. If the source line points to `map(Integer::parseInt)`, that is the right spot to check both the output of `trim` and the parser contract.

### Low-intrusion diagnostic step

Extract the parser into a function:

```java
static int parseQuantity(String raw) {
    try {
        return Integer.parseInt(raw);
    } catch (NumberFormatException ex) {
        throw new IllegalArgumentException(
            "quantity must be a valid integer",
            ex
        );
    }
}
```

Then:

```java
.map(MyParser::parseQuantity)
```

The parser function can be tested independently with `"3"`, `"N/A"`, `""`, `"2147483648"`, and other inputs. `MyParser` is a hypothetical class containing `parseQuantity`.

**There is no need to wrap every `map` in `try/catch` when errors are already clear.** The goal is providing context when errors cross a **meaningful boundary**, not turning stack traces into long wrapper chains.

## 13. Reading Errors in `filter`: Predicates Can Also Throw

A predicate does not necessarily return `true`/`false` normally:

```java
List<User> active = users.stream()
    .filter(user -> user.status().equals("ACTIVE"))
    .collect(Collectors.toList());
```

If `user.status()` returns `null`, calling `.equals` triggers `NullPointerException`.

Here `User` is a hypothetical type. The stack trace may point to the lambda body in `filter`, pass through internal `ReferencePipeline...accept` frames, and end at the terminal.

The fix **depends on the contract**:

```java
.filter(user -> "ACTIVE".equals(user.status()))
```

This turns `null` into `false`; reasonable if an empty status means “inactive”. However, if `null` is **corrupt data that must fail**, returning `false` hides the defect.

An error-preserving option:

```java
static boolean isActive(User user) {
    String status = Objects.requireNonNull(
        user.status(),
        "user.status must not be null"
    );
    return status.equals("ACTIVE");
}
```

**Do not merely flip `.equals` to dodge an NPE and call it done.** Deciding whether to **drop bad elements, return a validation error, or halt the pipeline** must come from business requirements.

## 14. `flatMap`: Traces Can Traverse Multiple Stream Layers

A `flatMap` typically takes one element and returns **a new Stream**:

```java
List<String> tokens = lines.stream()
    .flatMap(line -> Arrays.stream(line.split(",")))
    .map(String::trim)
    .collect(Collectors.toList());
```

When a callback inside the `flatMap` branch throws, the stack trace can show multiple Stream processing frames because the outer pipeline is traversing an inner sub-pipeline.

Sketch example:

```java
List<Long> amounts = documents.stream()
    .flatMap(document -> document.rows().stream())
    .map(row -> parseAmount(row.amountText()))
    .collect(Collectors.toList());
```

`Document`, `Row`, and `parseAmount` are hypothetical components. If `parseAmount` fails, determine:

- Which **Document** produced that Row?
- Which ID or position did **Row** have?
- Was `amountText()` normalized?
- Did the error happen during **expansion** or **number parsing**?

One solution is preserving context via intermediate data:

```java
final class LocatedRow {
    final String documentId;
    final int rowIndex;
    final String rawAmount;

    LocatedRow(
        String documentId,
        int rowIndex,
        String rawAmount
    ) {
        this.documentId = documentId;
        this.rowIndex = rowIndex;
        this.rawAmount = rawAmount;
    }
}
```

Then `flatMap` returns `Stream<LocatedRow>`, instead of discarding the source ID too early. A mapper can report `documentId` and `rowIndex` if parsing fails.

**Principle:** when splitting one element into many, retain **provenance** long enough to trace transformations that can fail.

## 15. Errors in `Optional.map` and `flatMap`

`Optional` is often used to handle potentially absent data:

```java
Optional<Integer> result = input
    .map(String::trim)
    .map(Integer::parseInt);
```

If `input = Optional.empty()`, the mappers do not run and `result` is empty. If `input = Optional.of("N/A")`, `parseInt` still throws `NumberFormatException`; `Optional.map` **does not catch exceptions automatically**.

Another pitfall:

```java
Optional<String> out = input.map(x -> null);
```

When `input` has a value, `Optional.map` treats a `null` return as `Optional.empty()`. If you need to distinguish **“mapper errored by returning null”** from **“absent data”**, a different API or explicit validation is more appropriate.

### `Optional.flatMap` requires the callback to return a non-null `Optional`

```java
Optional<String> out = input.flatMap(
    x -> null
);
```

When `input` has a value, a `flatMap` callback returning `null` triggers `NullPointerException`, instead of converting to `Optional.empty()` as `map` does.

This error lies in the **callback contract**: `flatMap` requires the mapper to return a non-null `Optional`.

### Errors from `orElseThrow`

```java
User user = users.findById(id)
    .orElseThrow(() ->
        new IllegalArgumentException("Unknown user: " + id)
    );
```

`User`, `users`, and `id` are hypothetical components. If an exception is thrown at `orElseThrow`, it does not mean an earlier mapper threw; it may be an **empty Optional state** intentionally converted into an exception.

Check whether absence is an **expected business outcome** or a symptom of upstream data/logic failure.

## 16. Collector Errors May Not Originate from Mappers

Not every error appearing at a terminal operation is caused by `map`.

For instance, `Collectors.toMap` without specifying duplicate-key handling:

```java
Map<String, User> byEmail = users.stream()
    .collect(Collectors.toMap(
        User::email,
        Function.identity()
    ));
```

If two `User`s share the same email, the Collector can throw `IllegalStateException` due to a **duplicate key**.

Abbreviated trace example:

```text
java.lang.IllegalStateException: Duplicate key ...
    at java.util.stream.Collectors...
    at java.util.stream.ReduceOps...
    at java.util.stream.ReferencePipeline.collect(...)
    at app.UserImport.load(UserImport.java:52)
```

Depending on JDK version, the duplicate-key message can differ; do not write code depending on exact message wording. **The failing stage here is the collector**, not a numeric parsing mapper.

Handling it:

```java
Map<String, User> byEmail = users.stream()
    .collect(Collectors.toMap(
        User::email,
        Function.identity(),
        (first, second) -> {
            throw new IllegalArgumentException(
                "Duplicate email in input"
            );
        }
    ));
```

This example **only adds a domain message**; it does not yet decide business semantics. If you want to **pick the latest record**, write a merge policy with clear rules and tie-breakers, rather than arbitrarily taking `first` or `second` when order is not guaranteed.

**The real question:** is a duplicate email a data error to report, or a case requiring record merging/selection?

## 17. Errors in `sorted`, Comparators, and Ordering Assumptions

A comparison can throw an exception:

```java
List<Order> sorted = orders.stream()
    .sorted(Comparator.comparing(Order::dueDate))
    .collect(Collectors.toList());
```

If `dueDate()` can return `null`, a comparator built with `comparing` can cause an NPE during comparison, depending on data and execution path.

If `null` is allowed and belongs at the end:

```java
Comparator<Order> byDueDate =
    Comparator.comparing(
        Order::dueDate,
        Comparator.nullsLast(Comparator.naturalOrder())
    );
```

Here `Order::dueDate` returns a type with a corresponding natural order, e.g., `LocalDate`.

Beyond exceptions, a comparator can **violate its contract** (non-transitive or inconsistent), causing unpredictable sort output or causing some implementations to throw:

```text
IllegalArgumentException:
Comparison method violates its general contract!
```

Do not rush to “fix” it by catching and ignoring the exception. Verify the mathematical properties:

```text
sgn(compare(a,b)) = -sgn(compare(b,a))
If a <= b and b <= c then a <= c
Equal values are handled consistently
```

This is an example of **law testing** in functional programming: extracting the comparator into a function testable on small datasets rather than relying on the whole pipeline to surface bugs.

## 18. Errors in `reduce` and Stateful Accumulators

A pipeline:

```java
int sum = numbers.stream()
    .reduce(0, Integer::sum);
```

is easy to reason about because addition has a valid identity on the numeric domain considered. However:

```java
int result = numbers.parallelStream()
    .reduce(0, (a, b) -> a - b);
```

uses subtraction, which is **non-associative**, and `0` is not a two-sided identity. Results can vary depending on splitting/combining, even **without throwing any exception**.

Another mistake is using `reduce` to mutate a shared list:

```java
List<Integer> accumulated = numbers.parallelStream()
    .reduce(
        new ArrayList<Integer>(),
        (acc, n) -> {
            acc.add(n);
            return acc;
        },
        (a, b) -> {
            a.addAll(b);
            return a;
        }
    );
```

This pattern violates reduction requirements when a mutable identity can be reused and mutated. It can cause corrupt data/races without necessarily producing a clear exception stack trace.

Replace with:

```java
List<Integer> accumulated = numbers.parallelStream()
    .collect(Collectors.toList());
```

**Not every bug in a pipeline produces a stack trace.** When output is silently wrong, testing `identity`, `associativity`, absence of shared mutable state, and output invariants is how you find the bug.

## 19. Parallel Streams: Traces May Appear on Worker Threads

With:

```java
List<Integer> parsed = raw.parallelStream()
    .map(Integer::parseInt)
    .collect(Collectors.toList());
```

when the mapper throws, the runtime may run the task on a pool thread; the actual trace can include `ForkJoinTask`, `ForkJoinPool`, and task-splitting frames, or the exception may be relayed to the terminal caller.

Illustrative shape:

```text
java.lang.NumberFormatException: ...
    at java.lang.Integer.parseInt(...)
    at app.ImportJob.lambda$parseParallel$0(...)
    at java.util.stream.ReferencePipeline...
    at java.util.concurrent.ForkJoinTask...
```

Depending on JDK and execution path, the exception may be **wrapped or presented differently**, and other subtasks may have already started when one fails.

**Do not infer that:**

- The last element logged is the element that failed.
- The first exception reaching the caller was the only error that occurred.
- No other callbacks executed yet.
- Worker log ordering can be reproduced.
- Switching to sequential is the final fix for a race condition.

### A narrowing technique

If you can reproduce with the same snapshot:

```java
List<Integer> sequential = raw.stream()
    .map(Integer::parseInt)
    .collect(Collectors.toList());
```

Switching to `stream()` can make traces and execution order **easier to follow**, yet if the bug **only manifests due to shared mutable state**, switching to sequential may make the race **temporarily vanish**. Keep parallel tests and fix the actual cause in the data or callbacks.

## 20. Logs and `peek`: For Observation, Not Business Control

A common investigative tactic:

```java
List<Integer> result = raw.stream()
    .peek(s -> logger.debug("raw={}", s))
    .map(Integer::parseInt)
    .collect(Collectors.toList());
```

`logger` is a hypothetical logging API. `peek` can help **temporarily observe** elements flowing through a stage, yet:

- Streams are **lazy**: without a terminal, `peek` is not required to run.
- Some pipelines/terminals can **skip stage traversal** if the result does not depend on it, such as counting a sized source.
- Parallel streams do not guarantee log ordering matches encounter order.
- If messages expose private data, instrumentation becomes a security issue.
- Logging itself can throw errors on certain paths or add heavy overhead.
- `peek` does not guarantee invoking the callback once per element across all pipeline transformations.

**Never use `peek` to write audits, send notifications, charge payments, or set up mandatory data.** Those actions need explicit orchestration at boundaries.

### Purposeful logging

If you need to log a parsing step, place it after validation or inside a wrapper with **structured context**:

```java
static int parseWithContext(
    String stage,
    String recordId,
    String text
) {
    try {
        return Integer.parseInt(text);
    } catch (NumberFormatException ex) {
        throw new IllegalArgumentException(
            "stage=" + stage + ", recordId=" + recordId,
            ex
        );
    }
}
```

Here `recordId` should be a stable, non-sensitive identifier, or transformed to prevent leaking confidential information.

**Instrumentation must not accidentally alter logic**: avoid mutating inputs, re-invoking a mapper just to “see its value”, or inspecting a side-effecting supplier in a way that increases execution count.

## 21. How to Preserve Provenance When Data Changes Type?

In a pipeline:

```text
String raw line
  -> Invoice
  -> Money
  -> Long total amount
```

Once it becomes `Long`, an error in a collector can be hard to trace back to **which raw line** produced that number.

One option is wrapping intermediate data with origin metadata:

```java
final class Located<T> {
    final String sourceId;
    final long lineNumber;
    final T value;

    Located(String sourceId, long lineNumber, T value) {
        this.sourceId = sourceId;
        this.lineNumber = lineNumber;
        this.value = value;
    }

    <R> Located<R> map(Function<? super T, ? extends R> f) {
        return new Located<>(
            sourceId,
            lineNumber,
            f.apply(value)
        );
    }
}
```

If `f` is pure and `value` is stable, `Located.map` carries origin info without logging at every stage:

```java
Located<String> raw = new Located<>("file-A", 18, "42");

Located<Integer> parsed = raw.map(Integer::parseInt);
```

If the mapper can throw, you need a **deliberate error-catching layer** to attach `sourceId`/`lineNumber` when wrapping the cause, or model failures as values.

### Trade-offs

- Metadata is retained longer, adding **memory and API overhead**.
- `sourceId` names can be sensitive; enforce an appropriate logging policy.
- `Located<T>` does not make an I/O-performing mapper pure.
- Do not build a complex wrapper if the system is simple and stack traces already suffice for diagnosis.

**Keep provenance when it aids tracing and contract enforcement**, not just to multiply wrapper classes.

## 22. Structured Data Errors Beat Swallowing Exceptions

If parse errors are **expected routinely** during imports, a fail-fast pipeline using `NumberFormatException` may not fit. Instead of swallowing errors:

```java
List<Integer> values = rows.stream()
    .map(row -> {
        try {
            return Integer.parseInt(row);
        } catch (NumberFormatException ex) {
            return null; // Hides reason and position.
        }
    })
    .collect(Collectors.toList());
```

we can return **a result type**:

```text
ParseResult<T> =
    Success(T)
  | Failure(code, sourceId, rowIndex)
```

Then:

```text
RawRow -> ParseResult<Invoice>
```

The application can choose:

- **Fail-fast:** stop on the first `Failure`.
- **Accumulate:** collect a list of errors so users can fix multiple rows at once.
- **Partial success:** apply valid results and report rejected rows explicitly.
- **Retry:** only for safely repeatable infrastructure effects, never for static data errors.

The policy choice must be explicit: `Optional.empty()` does not tell why something failed, whereas `Result<T,E>` retains business context when designed appropriately.

**Never lump system errors like DB timeouts into “invalid amount”.** Data errors and infrastructure errors require separate handling paths.

## 23. Stage Contracts Pinpoint Where Errors Must Be Handled

To keep pipelines easy to debug, document inputs and outputs explicitly:

| Stage | Type | Preconditions | Expected failures |
| --- | --- | --- | --- |
| `trim` | `String -> String` | Non-null input | Null input on contract violation |
| `parseQuantity` | `String -> Result<Int,ParseError>` | Normalized string | Invalid number or overflow |
| `validateQuantity` | `Int -> Result<PositiveInt,ValidationError>` | Integer obtained | Non-positive quantity |
| `price` | `(PositiveInt, Price) -> Quote` | Valid price | Overflow if unmodeled |
| `save` | `Quote -> Effect` | Valid quote | Timeout, DB error, conflict |

Writing stages as functions with **explicit contracts** helps distinguish:

- Input already corrupted by an earlier stage.
- A stage enforcing wrong preconditions.
- An unmodeled error policy.
- I/O mixed into pure calculation.

In particular, placing **validation before dangerous operations** is usually more effective than letting exceptions fire randomly and trying to decode stack traces later.

## 24. `CompletableFuture`: Stack Traces Have Two Timelines

With a sequential Stream, a terminal operation typically triggers evaluation on the calling thread. With `CompletableFuture`, a step can be **registered on thread A** yet **executed on thread B** later.

```java
CompletableFuture<Integer> future =
    CompletableFuture.supplyAsync(() ->
        Integer.parseInt("N/A")
    );
```

When creating `future`, the lambda is supplied for an asynchronous task. Failure happens **when the worker runs the supplier**, not necessarily on the registration line.

At the consumption point:

```java
int value = future.join();
```

`join()` throws **`CompletionException`** for asynchronous exceptional completion (and can exhibit specific exceptional behaviors like cancellation). `get()` has a different contract: it throws **`ExecutionException`** for task failures and also declares checked `InterruptedException`.

```java
try {
    future.join();
} catch (CompletionException ex) {
    Throwable root = ex.getCause();
    // root is typically NumberFormatException in this example.
}
```

Illustrative stack trace:

```text
java.util.concurrent.CompletionException:
    java.lang.NumberFormatException: For input string: "N/A"
    at java.util.concurrent.CompletableFuture...
    at app.AsyncImport.run(AsyncImport.java:49)
Caused by: java.lang.NumberFormatException:
    For input string: "N/A"
    at java.lang.Integer.parseInt(...)
    at app.AsyncImport.lambda$run$0(AsyncImport.java:25)
    at java.util.concurrent.CompletableFuture$AsyncSupply.run(...)
    ...
```

**Diagnostic point:** `join()` is **where the caller observes the error**; `lambda$run$0` and `Integer.parseInt` inside the cause are **where the computation actually failed**.

Do not assume `CompletionException` always has exactly one layer of cause or that every `CompletionException` should simply be unwrapped; libraries and your own code can wrap failures across multiple layers.

## 25. `thenApply`, `thenCompose`, `handle`, and Where Failures Originate

An asynchronous chain:

```java
CompletableFuture<RawOrder> source = gateway.load(orderId);

CompletableFuture<Long> result = source
    .thenApply(OrderParser::parse)
    .thenApply(PricingRules::totalCents);
```

`RawOrder`, `OrderParser`, `PricingRules`, and `gateway` are hypothetical components.

Distinguish three situations:

1. `gateway.load(...)` fails: the two `thenApply` stages **do not run normally**, and the resulting chain can complete exceptionally.
2. `OrderParser.parse` throws: the downstream pricing step does not run normally.
3. `PricingRules.totalCents` throws: source and parser may have succeeded, and the failure originated in pricing.

**Inspect `Caused by` and the business method site** rather than blaming `join()` at the end.

### `thenCompose` chains another asynchronous task

```java
CompletableFuture<Quote> issued = gateway.load(orderId)
    .thenCompose(order -> quoteGateway.issue(order));
```

With a callback returning `CompletableFuture<Quote>`, `thenCompose` flattens the nested Future. If `quoteGateway.issue(...)` fails, the stack trace may show frames at the gateway and a `CompletionException` chain at `join`/`get`; there is no guarantee of one continuous call stack across all async boundaries.

### `handle` can hide errors if used carelessly

```java
CompletableFuture<Integer> result = future.handle(
    (value, error) -> error == null ? value : 0
);
```

Returning `0` for every exception **turns errors into normal data**. That might be an intentional fallback, or it might conceal serious bugs like missing data or DB timeouts.

When designing recovery, distinguish **which error types are recoverable**, why, and where failures are recorded. Never treat every `CompletionException` as “data not found”.

## 26. Debugging Async: Carrying Context Across Scheduling Boundaries

In synchronous pipelines, the call stack usually connects caller to mapper. With callbacks running later on an executor, **the registration call stack may have already unwound**; exceptions inside callbacks may lack frames from the registration site.

One approach is carrying **context data**:

```java
final class ImportContext {
    final String requestId;
    final String stage;

    ImportContext(String requestId, String stage) {
        this.requestId = requestId;
        this.stage = stage;
    }
}
```

When creating the task:

```java
ImportContext ctx =
    new ImportContext("request-123", "parseQuantity");

CompletableFuture<Integer> future =
    CompletableFuture.supplyAsync(() -> {
        try {
            return Integer.parseInt(rawQuantity);
        } catch (NumberFormatException ex) {
            throw new IllegalArgumentException(
                "requestId=" + ctx.requestId
                    + ", stage=" + ctx.stage,
                ex
            );
        }
    });
```

`rawQuantity` is the string received at the boundary; include only **ID and stage name** in the message, not full user info.

When the error reaches the caller:

```java
try {
    future.join();
} catch (CompletionException ex) {
    Throwable cause = ex.getCause();
    // Record error type, request ID, and processing step
    // at an appropriate logging point.
}
```

### Correlation IDs do not replace stack traces

Correlation IDs help **link events/logs across threads or services**. Stack traces help find **the exception throw path**. Both are needed when incidents cross multiple asynchronous boundaries.

If the system uses thread-based logging context, note that **thread pools reuse threads**: never assume thread-local context propagates automatically to other callbacks. Propagate and restore context deliberately or use a suitable context propagation API.

## 27. `Suppressed`: Secondary Errors When Closing Resources

Java provides `Throwable.getSuppressed()` to retain secondary exceptions, commonly encountered in `try-with-resources`.

Example:

```java
try (BufferedReader reader =
         Files.newBufferedReader(path)) {

    String first = reader.readLine();
    throw new IllegalStateException("Invalid input");
}
```

`path` is a prepared `Path`. If processing throws `IllegalStateException` and closing the reader also throws `IOException`, Java generally keeps the processing exception as the **primary exception**, while the resource-closing failure becomes **suppressed**.

Illustrative shape:

```text
java.lang.IllegalStateException: Invalid input
    at app.ReadJob.process(ReadJob.java:...)
    ...
    Suppressed: java.io.IOException: Close failed
        at app.Resource.close(Resource.java:...)
        ...
```

When investigating:

- Read the **primary exception** to see what caused the task to fail.
- Read **suppressed** to spot additional cleanup failures.
- Do not ignore resource-closing failures in systems requiring reliability.
- Do not confuse `Suppressed:` with `Caused by:`; one is a **secondary failure**, the other is a **cause chain**.

Not every resource throws on `close`, and the `BufferedReader` snippet above illustrates a situation where a suppressed exception can arise rather than asserting it always occurs.

## 28. Checked Exceptions in Lambdas: Do Not Lose Information

`java.util.function.Function<T,R>` declares:

```java
R apply(T value);
```

so it has no `throws IOException`. Therefore, a lambda inside `Stream.map` cannot directly propagate a checked exception like `IOException` to the caller without handling or properly wrapping it.

Example:

```java
List<String> texts = paths.stream()
    .map(path -> Files.readString(path))
    .collect(Collectors.toList());
```

`Files.readString` was added in Java 11 and declares checked `IOException`; the snippet above **will not compile** without handling. On Java 8, you can use `Files.readAllBytes(path)` or `Files.readAllLines(path)` and must likewise handle `IOException`.

An illustrative Java 8 wrapping option preserving cause:

```java
static List<String> readLines(Path path) {
    try {
        return Files.readAllLines(
            path,
            StandardCharsets.UTF_8
        );
    } catch (IOException ex) {
        throw new UncheckedIOException(
            "Cannot read file at configured input path",
            ex
        );
    }
}
```

`UncheckedIOException` preserves `IOException` as its cause so the stack trace keeps the original error info. Yet **turning checked into unchecked does not make I/O pure**; it only changes how the error is represented and propagated.

### Choose architecture by goal

If a pipeline processes many paths and needs to report **all failing files**, produce a `Result<Lines,ReadError>` per path and collect failures into a list.

If filesystem reading is a major effectful boundary, it is often clearer to **read at the adapter/application layer** and pass immutable snapshots to pure transformations.

**Never write `catch (IOException ex) { return Collections.emptyList(); }`** unless “a broken file must be treated like an empty file” is genuinely an approved business policy.

## 29. Complete Java 8 Program: Finding the Failing Record and Stage

The following program demonstrates the full set of techniques:

- Stages with **clear names**.
- Inputs and results as field-level immutable value objects.
- A **fail-fast** run preserving cause and attaching `rowId`/`stage`.
- An **error-accumulating** run returning result values rather than swallowing exceptions.
- Zero database, logger, or external library dependencies.

Save as `DebugLambdaPipelineDemo.java` and compile with JDK 8+:

```text
javac DebugLambdaPipelineDemo.java
java DebugLambdaPipelineDemo
```

```java
import java.util.Arrays;
import java.util.List;
import java.util.Objects;
import java.util.stream.Collectors;

public final class DebugLambdaPipelineDemo {

    // Input value object carrying an ID for tracing.
    static final class InputRow {
        final String rowId;
        final String quantityText;

        InputRow(String rowId, String quantityText) {
            this.rowId = Objects.requireNonNull(rowId);
            this.quantityText =
                Objects.requireNonNull(quantityText);
        }
    }

    // Output holding only validated data.
    static final class ParsedRow {
        final String rowId;
        final int quantity;

        ParsedRow(String rowId, int quantity) {
            this.rowId = rowId;
            this.quantity = quantity;
        }
    }

    static final class StageFailure
        extends RuntimeException {

        final String stage;
        final String rowId;

        StageFailure(
            String stage,
            String rowId,
            Throwable cause
        ) {
            super(
                "stage=" + stage + ", rowId=" + rowId,
                cause
            );
            this.stage = stage;
            this.rowId = rowId;
        }
    }

    // Minimal result type for a failable pipeline.
    static final class ParseOutcome {
        final String rowId;
        final Integer quantity;
        final String errorCode;

        private ParseOutcome(
            String rowId,
            Integer quantity,
            String errorCode
        ) {
            this.rowId = rowId;
            this.quantity = quantity;
            this.errorCode = errorCode;
        }

        static ParseOutcome success(
            String rowId,
            int quantity
        ) {
            return new ParseOutcome(
                rowId, quantity, null
            );
        }

        static ParseOutcome rejected(
            String rowId,
            String errorCode
        ) {
            return new ParseOutcome(
                rowId, null, errorCode
            );
        }

        boolean isSuccess() {
            return errorCode == null;
        }
    }

    static InputRow normalize(InputRow raw) {
        return new InputRow(
            raw.rowId,
            raw.quantityText.trim()
        );
    }

    // Pure on valid inputs, though it throws
    // on data that cannot be parsed as a number.
    static ParsedRow parseOrThrow(InputRow row) {
        try {
            return new ParsedRow(
                row.rowId,
                Integer.parseInt(row.quantityText)
            );
        } catch (NumberFormatException ex) {
            throw new StageFailure(
                "parseQuantity",
                row.rowId,
                ex
            );
        }
    }

    static boolean isPositive(ParsedRow row) {
        return row.quantity > 0;
    }

    static ParseOutcome parseSafely(InputRow original) {
        InputRow row = normalize(original);

        final int n;
        try {
            n = Integer.parseInt(row.quantityText);
        } catch (NumberFormatException ex) {
            return ParseOutcome.rejected(
                row.rowId, "INVALID_INTEGER"
            );
        }

        if (n <= 0) {
            return ParseOutcome.rejected(
                row.rowId, "NON_POSITIVE"
            );
        }

        return ParseOutcome.success(row.rowId, n);
    }

    // Named stages; the terminal triggers execution.
    static List<ParsedRow> failFast(
        List<InputRow> input
    ) {
        return input.stream()
            .map(DebugLambdaPipelineDemo::normalize)
            .map(DebugLambdaPipelineDemo::parseOrThrow)
            .filter(DebugLambdaPipelineDemo::isPositive)
            .collect(Collectors.toList());
    }

    static List<ParseOutcome> allResults(
        List<InputRow> input
    ) {
        return input.stream()
            .map(DebugLambdaPipelineDemo::parseSafely)
            .collect(Collectors.toList());
    }

    public static void main(String[] args) {
        List<InputRow> rows = Arrays.asList(
            new InputRow("A", " 4 "),
            new InputRow("B", "N/A"),
            new InputRow("C", " 0 ")
        );

        try {
            failFast(rows);
        } catch (StageFailure ex) {
            System.out.println(
                "FAIL " + ex.getMessage()
            );
            System.out.println(
                "CAUSE "
                    + ex.getCause()
                        .getClass()
                        .getSimpleName()
            );
        }

        for (ParseOutcome item : allResults(rows)) {
            if (item.isSuccess()) {
                System.out.println(
                    "SUCCESS " + item.rowId
                        + "=" + item.quantity
                );
            } else {
                System.out.println(
                    "REJECT " + item.rowId
                        + "=" + item.errorCode
                );
            }
        }
    }
}
```

Expected output:

```text
FAIL stage=parseQuantity, rowId=B
CAUSE NumberFormatException
SUCCESS A=4
REJECT B=INVALID_INTEGER
REJECT C=NON_POSITIVE
```

### What does the program demonstrate?

1. `failFast` throws `StageFailure` at the **parse stage**, even though the error only surfaces when terminal `collect` runs.
2. `StageFailure` **preserves `NumberFormatException`** as its cause while attaching `rowId=B`.
3. `allResults` returns a **descriptive error value** rather than turning `"N/A"` into a mysterious `null`.
4. `isPositive` is a small, easily testable decision function; yet when you need to explain why a record was rejected, do not silently use `filter` if users need the **`NON_POSITIVE` error code**.
5. Both pipelines run over the same **unmutated** `InputRow` list whose elements hold immutable `String`s, making bugs reproducible on stable inputs.
6. The program never prints raw payloads; it uses `rowId` and error codes for diagnosis.

**Limitations:** this is an educational Java 8 illustration lacking a full CSV parser, I/O, structured logging, message localization, input-attack hardening, or transactional import handling. Those responsibilities belong to concrete boundaries and business rules.

## 30. Debugger: Where Breakpoints Are Useful

When source code and reproduction are available, a debugger can cut localization time significantly.

### Strategy A — Breakpoint at the application code frame

Read the stack trace:

```text
at app.OrderPipeline.lambda$load$2(OrderPipeline.java:83)
```

Open `OrderPipeline.java:83`, set a breakpoint or exception breakpoint, and inspect:

- What ID does the current `row` have?
- Which field is `null` or malformed?
- What values entered and exited the previous stage?
- Is the callback reading mutable variables or a clock?

Do not rely on `$2` to assume the third stage; check the **source at line 83**.

### Strategy B — Exception breakpoints

In an IDE, configuring execution to pause whenever a specific exception type is thrown—such as `NumberFormatException` or `NullPointerException`—can show **the very first throw site** before errors get wrapped.

However, note that:

- Many libraries throw and **catch exceptions legitimately in normal control flow**, causing frequent debugger pauses.
- Catching all `Throwable`s makes debugging very noisy.
- Async callbacks may run on different threads; inspect the right thread/executor and context.
- Sources with personal data should not be dumped wholesale to the console while debugging.

### Strategy C — Isolate pure stages for direct testing

Instead of running HTTP → DB → Stream → API end-to-end, write a test:

```java
InputRow bad = new InputRow("B", "N/A");

try {
    parseOrThrow(normalize(bad));
    throw new AssertionError("Expected StageFailure");
} catch (StageFailure ex) {
    if (!"parseQuantity".equals(ex.stage)) {
        throw new AssertionError("Wrong stage");
    }
    if (!"B".equals(ex.rowId)) {
        throw new AssertionError("Wrong row");
    }
    if (!(ex.getCause() instanceof NumberFormatException)) {
        throw new AssertionError("Cause was lost");
    }
}
```

This snippet assumes placement inside `DebugLambdaPipelineDemo` to access nested types/methods; if placed in another test class, use appropriate class qualifiers or visibility.

Isolating pure stages ensures **bugs do not require a network or database to reproduce**. Integration tests are still required for data reading and the full workflow.

## 31. Reproducing Bugs with Immutable Data and Pure Computation

In a service backed by DB/HTTP, a bug can be hard to repeat because prices, permissions, clocks, or external data have changed. Functional thinking offers an approach:

```text
Data from environment
    -> snapshot at boundary
    -> apply pure transformations
    -> observe value or error
```

To reproduce:

1. Record **reference IDs** and enough state to reconstruct the input, per data-protection policies.
2. Pin mutable dependencies: time, config, rule version, locale, timezone.
3. Narrow down to a test for the **smallest failing stage**.
4. Using the same snapshot, compare old and new results.
5. Check boundary cases and similar failure cases, not just one record.
6. Only afterward re-verify orchestration, database, and APIs.

Example:

```java
static boolean expired(
    Instant deadline,
    Instant now
) {
    return !now.isBefore(deadline);
}
```

Instead of calling `Instant.now()` inside the predicate, pass time in as data. When testing boundaries, you do not have to wait for real wall-clock time.

### Pinning the environment also matters

A parser may depend on `Locale.getDefault()` or the system timezone. Two machines can parse/format differently on the exact same text input. For domain code requiring determinism, **pass `Locale`, `ZoneId`, and rounding policies explicitly** or use contract-fixed conventions.

**Purity does not turn buggy logic into right logic**, but it makes bugs **replayable on identical data**, shrinking the search space.

## 32. When the Result Is Wrong Without a Stack Trace

A pipeline can complete normally yet return the wrong result:

```java
List<Integer> result = values.stream()
    .filter(n -> n >= 0)
    .map(n -> n * 2)
    .collect(Collectors.toList());
```

If the requirement asks only for **positive numbers**, `n >= 0` is a logic bug, yet Java throws no exception.

Ways to detect it:

- Write **reference examples** mapping input → expected output, including `-1`, `0`, `1`.
- State **invariants**: “every output must correspond to a positive input”.
- Extract `isPositive(int n)` into a named, tested predicate.
- Cross-check two equivalent formulations using a **pure function** when laws permit.
- Use property-based testing to explore edge cases.
- For collectors/reductions, check identity, associativity, and absence of shared state.

### A mutation bug where stack traces stay silent

```java
List<Integer> shared = new ArrayList<>();

values.parallelStream()
    .forEach(shared::add);
```

`ArrayList` is not designed for unsynchronized concurrent adds. Elements can go missing or corrupt results **without necessarily throwing an exception**.

Replace with:

```java
List<Integer> collected = values.parallelStream()
    .collect(Collectors.toList());
```

Use a contract-compliant Collector instead of updating a shared list manually. When there is no trace, **property testing and understanding parallel semantics** matter far more than adding `try/catch`.

## 33. Reading Stack Traces in Production Systems

A stack trace is rarely **all the evidence** needed. In real environments, combine:

| Information source | Question it answers |
| --- | --- |
| Exception class + message | What kind of error occurred? |
| Application frames | Which method/stage threw? |
| `Caused by` | Technical or business origin? |
| `Suppressed` | Were there secondary resource-cleanup failures? |
| Request/correlation ID | Which request across threads/services failed? |
| Record ID/line number | Which pipeline element triggered the failure? |
| Code/config version | Is the failure linked to a recent deployment? |
| Sanitized input snapshot | Can it be reproduced? |
| Metrics/trace timing | Were there timeouts, GC pauses, contention, or latency spikes? |
| Unit/integration tests | Is the bug in calculation or environment interaction? |

**Security note:** log only necessary, permitted fields. Never dump passwords, tokens, payment details, or full user profiles for “quick debugging”. An import failure may need `rowId`, field name, and error code—not raw record contents.

### When should a stack trace be logged?

At a boundary responsible for error handling—such as an HTTP exception handler or job scheduler—usually log **one full error entry with cause and correlation ID**. Lower layers may add context via structured exceptions/messages, while avoiding logging the same exception as a brand-new failure at every layer when merely rethrowing.

If encountering `OutOfMemoryError` or other severe errors, do not treat them like ordinary validation errors and carry on as if nothing happened. Proper operational and failure handling is required.

### Difference between debugging and operations

In local tests, `printStackTrace()` may suffice. In production, prefer a logging framework/observability system with retention and data-filtering policies. You do not need extra frameworks just to understand **reading stack traces**; integrate with whatever your system uses.

## 34. Ten Steps to Trace a Failing Transformation

A repeatable workflow:

1. **Read the outer exception and the full `Caused by` chain**; do not stop at `CompletionException` or outer wrappers.
2. **Locate the application frame nearest the throw point**, noting file and line number.
3. **Identify the pipeline and terminal operation** driving evaluation.
4. **Map the frame to its stage**: `map`, `filter`, `flatMap`, `sorted`, collector, or async callback.
5. **Inspect the stage's input/output contract**: nullable? numeric format? positive? timezone?
6. **Identify the element or request** via row ID, correlation ID, or source line—not thread log order.
7. **Reproduce in a small unit test** with fixed snapshot/clock/config.
8. **Fix the root cause**: validation, parser, comparator, collector merge, data race, or I/O boundary.
9. **Preserve cause and diagnostic context** when wrapping exceptions; never swallow errors as `null`.
10. **Retest the entire path** including terminals, empty branches, bad elements, parallel/async behavior if used, and integration boundaries.

```mermaid
flowchart TD
    A["Have stack trace"] --> B["Read exception/cause/suppressed"]
    B --> C["Application frame + line number"]
    C --> D{"Async or parallel?"}
    D -->|Yes| E["Correlate ID and input"]
    D -->|No| F["Map stage and terminal"]
    E --> F
    F --> G["Reproduce with minimal input"]
    G --> H{"Data error or code bug?"}
    H -->|Data| I["Appropriate Validation/Result"]
    H -->|Bug| J["Fix function/contract/sync"]
    I --> K["Tests + integration"]
    J --> K
```

**Do not identify the culprit by counting `lambda$...` numbers in the trace.** Combine stack frame info with **source code, data, and pipeline semantics**.

## 35. Worked Exercises

### Exercise 1. Find the stage throwing `NumberFormatException`

Given:

```java
List<Integer> result = Arrays.asList("1", "N/A").stream()
    .map(String::trim)
    .map(Integer::parseInt)
    .map(n -> n * 10)
    .collect(Collectors.toList());
```

**Question:** which transformation fails and when does it run?

**Answer:** `Integer::parseInt` receives `"N/A"` and throws `NumberFormatException`. The intermediate pipeline is built first, and when `collect(...)` is invoked it traverses elements and triggers the mapper. `n -> n * 10` never executes for `"N/A"`.

### Exercise 2. Does `lambda$process$1` mean the second element?

**Answer:** No. That is a compiler-generated method name for a lambda body; the suffix does not denote element position. Use the source line and pipeline context to locate the stage.

### Exercise 3. Why does the trace show `ReferencePipeline...accept`?

**Answer:** That is an internal JDK frame as an element flows through a Stream stage. It is rarely where the broken business rule lives. Find the application frame and the throwing method.

### Exercise 4. Is terminal `collect` necessarily at fault?

A stack trace starts in `Integer.parseInt` and ends at `ReferencePipeline.collect`.

**Answer:** Not by default. `collect` triggered evaluation; the specific failure occurred in parsing. However, a collector **can also throw on its own**, such as on duplicate keys, so inspect both the exception and the matching frames.

### Exercise 5. `findFirst()` succeeds, `collect()` fails

Source `["7", "bad", "9"]`, mapper `Integer::parseInt`.

**Answer:** On a sequential Stream, `findFirst()` can take `"7"` and stop before `"bad"`, whereas `collect(toList())` requires all elements and hits the failure. Never conclude a parser works for all inputs just from `findFirst()`.

### Exercise 6. `filter` fails on `null`

```java
.filter(u -> u.status().equals("ACTIVE"))
```

If `status()` returns `null`, which exception can occur?

**Answer:** `NullPointerException`. Use `"ACTIVE".equals(u.status())` if null means inactive; if null is corrupt data that must be reported, use explicit validation and return a meaningful error.

### Exercise 7. Does `Optional.map` catch exceptions?

```java
Optional.of("bad").map(Integer::parseInt);
```

**Answer:** No. For a present Optional, the mapper executes and `NumberFormatException` propagates. `Optional` is not a `Try` that catches exceptions automatically.

### Exercise 8. What if `Optional.flatMap` returns `null`?

```java
Optional.of("x").flatMap(x -> null);
```

**Answer:** `NullPointerException`, because `flatMap`'s callback must return a non-null `Optional`. Do not confuse this with `Optional.map`, where a mapper returning `null` yields `Optional.empty()`.

### Exercise 9. When can a collector throw?

```java
Collectors.toMap(User::email, Function.identity())
```

**Answer:** On duplicate email keys when no merge function is supplied, the collector can throw `IllegalStateException`. The domain contract must decide whether duplicates are errors or should be merged/selected.

### Exercise 10. Why is wrapping without preserving cause harmful?

```java
catch (NumberFormatException ex) {
    throw new IllegalStateException("Import failed");
}
```

**Answer:** You lose the original `NumberFormatException` and the stack trace at the parse site. Use a constructor accepting a cause: `new IllegalStateException("Import failed", ex)` and add safe context such as stage/row ID.

### Exercise 11. `join()` throws `CompletionException`: where is the bug?

```java
CompletableFuture<Integer> future =
    CompletableFuture.supplyAsync(() ->
        Integer.parseInt("N/A")
    );

future.join();
```

**Answer:** The caller observes `CompletionException` at `join`, yet the cause is `NumberFormatException` thrown inside the async supplier. Inspect `getCause()` and the frames in the executing callback.

### Exercise 12. Do `get()` and `join()` use the same wrapper exception?

**Answer:** Not quite. `get()` typically throws `ExecutionException` for task failure and declares `InterruptedException`; `join()` typically throws `CompletionException` for exceptional completion. Special cases like cancellation also exist. Always inspect the cause to find the root error.

### Exercise 13. How do `Caused by` and `Suppressed` differ?

**Answer:** `Caused by` represents the underlying cause of a wrapped exception; `Suppressed` holds secondary errors, commonly occurring when resource cleanup in `try-with-resources` fails alongside a primary exception.

### Exercise 14. Is `peek` guaranteed to run on every element?

**Answer:** No. Streams are lazy, support short-circuiting, and allow optimizations depending on terminal/source. `peek` is useful for temporary debugging, not for mandatory audits or business side effects.

### Exercise 15. What does the last logged line in `parallelStream` mean?

A parallel pipeline logs record `"R9"` last and then throws.

**Answer:** You cannot conclude `"R9"` was the failing record solely from **inter-thread log order**. You need an ID inside the exception, a data snapshot, and the source line of the throwing callback.

### Exercise 16. Why do pure functions help debugging?

**Answer:** A pure function with immutable inputs can be re-run on the same data without a database or system clock; tests easily isolate whether the fault is in the rule or in data loading. Pure functions can still contain logic bugs, of course.

### Exercise 17. Does switching parallel to sequential fix a race?

**Answer:** No. It may hide the race in current tests without fixing the shared mutable state. Fix the accumulator design, use a contract-compliant collector, or synchronize per contract.

### Exercise 18. Should full input rows be logged on parse errors?

**Answer:** Not by default. Data may contain sensitive info. Prefer record IDs, field names, error types, and correlation IDs per observability policy; log payloads only when permitted and properly safeguarded.

### Exercise 19. When should structured errors be used instead of exceptions?

An import batch has 100 rows and users need to see **every bad row** to fix them in one pass.

**Answer:** Return `ParseResult<T>`/`Validation<T>` with error codes and locations per row, then aggregate. Fail-fast exceptions fit better when processing must halt immediately or on unexpected program errors. Choose according to product requirements.

### Exercise 20. Can a reduction return the wrong value without throwing?

```java
numbers.parallelStream()
    .reduce(0, (a, b) -> a - b);
```

**Answer:** Yes. Subtraction is non-associative, so grouping changes the result. This is an **algebraic semantics bug** with no stack trace; check the accumulator's laws.

### Exercise 21. `flatMap` losing row provenance

A document expands into rows that get parsed, yet the exception says only `"invalid quantity"`.

**Answer:** Carry `documentId` and `rowIndex` in an intermediate value object or attach context during parsing so the source row is identifiable. When logging, avoid printing entire documents containing sensitive data.

### Exercise 22. `sorted` fails due to null due dates

```java
.sorted(Comparator.comparing(Order::dueDate))
```

**Answer:** If null is valid, use `Comparator.nullsFirst/nullsLast` per policy. If null violates an invariant, validation should report the data source clearly before sorting.

### Exercise 23. Original exception present, async registration frame missing

A Future callback runs on another executor and fails; the trace lacks the original HTTP controller line.

**Answer:** Do not assume the trace is broken. Worker call stacks do not necessarily include where callbacks were registered. Use correlation IDs, context propagation, and linked traces/logs across steps.

### Exercise 24. Buggy `map` on a custom container type

A custom `Box<T>` type's `map(f)` sometimes calls the mapper twice, causing emails to be sent twice when callbacks do I/O. Can `try/catch` alone fix this?

**Answer:** No. That is an **execution contract and side-effect issue**. Test mapper invocation counts, fix `map`'s implementation against its laws, and separate I/O from pure transformations where appropriate.

## 36. Checklist for Debugging Lambdas and Pipelines

1. **Have you read the full exception class and message?**
2. **Have you followed `Caused by` to the root cause?**
3. **Are there noteworthy `Suppressed` exceptions?** Resource cleanup errors?
4. **Where is the first application code frame nearest the throw site?**
5. **Which method and source line does `lambda$...` belong to?**
6. **Are you confusing synthetic `$0` names with data indices or stage order?**
7. **Which pipeline is running?** What `map`, `filter`, `flatMap`, `sorted`, collectors exist?
8. **Which terminal operation triggered evaluation?** `collect`, `findFirst`, `count`, `forEach`?
9. **Could short-circuiting or optimizations prevent some callbacks from running?**
10. **Did a stage throw, or did the collector fail?**
11. **Could stage inputs be `null`, malformed numbers, missing values, or outliers?**
12. **Are row IDs, document IDs, or source positions preserved?**
13. **Did `flatMap` discard provenance too early?**
14. **Are there domain-named methods for setting breakpoints and unit testing?**
15. **Can the issue be reproduced with a small immutable snapshot?**
16. **Have clock, locale, timezone, config, and DB snapshots been checked?**
17. **Did exception wrapping drop the cause?**
18. **Is the same error logged multiple times across layers?**
19. **Is `peek` or a log callback used as a mandatory business action?**
20. **Are sensitive data or entire payloads logged unnecessarily?**
21. **Is there a dependency on concurrency or parallel scheduling?**
22. **Is there a data race from a shared mutable accumulator?**
23. **Did an async boundary split the call stack?**
24. **With `CompletableFuture`, have you checked `CompletionException`/`ExecutionException` and causes?**
25. **For I/O, are checked exceptions wrapped with context preserved?**
26. **Is the failure expected data error or a bug/infrastructure error?** Is `Optional.empty()` swallowing exceptions wrongly?
27. **Do comparators, merge functions, and reducers obey their laws?**
28. **If no exception was thrown, have output invariants been checked?**
29. **Are empty branches, error elements, boundaries, and composition paths tested?**
30. **Did you re-verify end-to-end after fixing the smallest stage?**

## 37. Summary: From Call Stack to Specific Transformation

To read lambda stack traces effectively, keep three distinct layers in mind:

**Layer 1 — Execution trace:** exception class, message, `Caused by`, `Suppressed`, stack frames, and source lines. Names like `lambda$...`, `ReferencePipeline...`, or `ForkJoinTask...` are clues to how Java is executing, not descriptions of the faulty business rule itself.

**Layer 2 — Pipeline semantics:** which stages were **described**, which terminal **triggered evaluation**, whether short-circuiting or async execution applies, and what data flows through `map`, `filter`, `flatMap`, and collectors. A `collect` line in a trace does not automatically mean the collector is the culprit.

**Layer 3 — Data contracts and side effects:** whether inputs are valid, whether objects are mutated, whether clock/DB dependencies exist, whether record IDs are preserved, and whether structured errors should be returned instead of throwing exceptions.

**Conclusion:** Functional programming thinking enables systematic debugging: **break each transformation into a small, named function with explicit inputs/outputs, testable over stable data**. That turns a long Stream or lambda stack trace into a trail pointing to **the exact stage, the exact element, and the exact cause**, rather than an unreadable wall of JDK frames. At I/O or asynchronous boundaries, attach context, preserve causes, manage resources, and control side effects. Stack traces locate where failure surfaced; **clear data models and meaningful transformations produce lasting fixes**.
