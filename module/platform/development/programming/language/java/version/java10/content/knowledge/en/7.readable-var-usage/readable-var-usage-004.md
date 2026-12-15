# Breaking Down Nested Expressions into Intermediate Steps with `var`

*Java 10 Topic — Readable `var` usage. This content focuses on techniques for reading, understanding, maintaining, and testing Java code that remain valid on Java 17+ and modern versions.*

## 1. Objectives and Principles

When multiple method calls, filters, conditions, data lookups, and transformations are combined into one long expression, readers must keep a lot of state in mind to understand the outcome. **Breaking nested expressions into intermediate steps with clear names** lets each step answer a single question: where the data comes from, whether it has been checked, what condition is being filtered, and what the final result is.

Since Java 10, `var` makes it easier to declare **local variables** at those steps without repeating verbose generic types. Each variable's type is still **statically inferred at compile time** from its initializer expression: `var` is not dynamic typing, does not change variable types at runtime, and does not alter how Java evaluates expressions.

Illustrative example (assuming `repository`, `formatter`, and `request` are already declared objects in an actual program):

~~~java
// One expression nesting multiple responsibilities:
var output = formatter.format(repository.find(request.id())
        .stream().filter(item -> item.isActive()).toList());

// Split by meaning:
var requestId = request.id();
var foundItems = repository.find(requestId);
var activeItems = foundItems.stream()
        .filter(item -> item.isActive())
        .toList();
var output2 = formatter.format(activeItems);
~~~

The snippet above only **illustrates how to refactor**, not a standalone Java file. A complete runnable program is in Section 4. When the original code can produce `null`, side effects, single-use streams, or expensive computations, splitting must preserve semantics; this lesson explains those boundaries.

## 2. When Should an Expression Be Broken Down?

An expression starts getting hard to read when it mixes **multiple responsibilities**:

- Data retrieval: `ordersByCustomer.get(customerId)`.
- Missing-data handling: `getOrDefault(..., List.of())` or `null` checks.
- Filtering: `filter(task -> !task.done())`.
- Transformation: `map(Task::title)` or `mapToInt(Task::minutes)`.
- Aggregation: `sum()`, `count()`, or `toList()`.
- Presentation: `String.join(", ", titles)`.

Example one-line expression:

~~~java
var total = tasksByTeam.getOrDefault("backend", List.of())
        .stream().filter(task -> !task.done())
        .mapToInt(Task::minutes).sum();
~~~

This style is **correct** and sometimes quite readable. However, when you need to add data validation, trace bugs, set breakpoints, or reuse the filtered list, you can break it down:

~~~java
var team = "backend";                                      // String
var tasks = tasksByTeam.getOrDefault(team, List.of());     // List<Task>
var pending = tasks.stream().filter(task -> !task.done())
        .toList();                                          // List<Task>
var totalMinutes = pending.stream().mapToInt(Task::minutes)
        .sum();                                             // int
~~~

These four names communicate **semantics** at each step; `var` keeps the code from repeating `List<Task>`. This technique works best when intermediate data is worth understanding, validating, logging in a controlled way, or reusing more than once.

There is no rule saying "split whenever you see two dots." Choose boundaries based on **business meaning** and readability.

## 3. Step-by-Step Decomposition Method

### Step 1: Identify Inputs and Final Output

Before refactoring, write down what data the expression uses, what type the desired result has, and what can fail. For the team tasks example:

- Input: a map containing `List<Task>` by team name.
- Condition: include only incomplete `Task` items.
- Result: total minutes as `int`.
- Edge case: the team name does not exist.

Knowing this prevents accidentally altering logic while intending only to improve readability.

### Step 2: Choose Boundaries with Concrete Names

~~~java
var allTasks = tasksByTeam.getOrDefault(team, List.of());
var pendingTasks = allTasks.stream()
        .filter(task -> !task.done())
        .toList();
var estimatedMinutes = pendingTasks.stream()
        .mapToInt(Task::minutes)
        .sum();
~~~

`allTasks`, `pendingTasks`, and `estimatedMinutes` are easier to understand than `x`, `tmp`, `data2`. Intermediate variables should have a clear role; do not split every `get`, `size`, or addition into dozens of pointless variables.

### Step 3: Verify the Type Inferred by the Compiler

In the example above:

| Intermediate Variable | Likely Inferred Static Type | Meaning |
| --- | --- | --- |
| `team` | `String` | Lookup key |
| `tasksByTeam` | `Map<String, List<Task>>` in the full example | Lookup table |
| `allTasks` | `List<Task>` | Tasks for the team |
| `pendingTasks` | `List<Task>` | List of incomplete tasks |
| `estimatedMinutes` | `int` | Total estimated minutes |

Inference comes from the method signatures on the right-hand side, such as `Map.getOrDefault`, `Stream.toList`, and `IntStream.sum`. `var` does not hide types from the compiler; it simply requires the reader to look at the right-hand expression to see that type.

If the type on the right-hand side is **hard to recognize or differs from intent**, writing an explicit type is the better choice:

~~~java
List<Task> pendingTasks = allTasks.stream()
        .filter(task -> !task.done())
        .toList();
~~~

### Step 4: Place Error Checks in the Right Spot

When a step can return `null`, check right at that step instead of continuing and getting an unclear `NullPointerException`:

~~~java
var tasks = tasksByTeam.get(team);  // Can be null
if (tasks == null) {
    throw new IllegalArgumentException("Unknown team: " + team);
}
var pending = tasks.stream().filter(task -> !task.done()).toList();
~~~

Note: checking and throwing `IllegalArgumentException` is an **intentional change in error-handling behavior** compared to a direct chain that throws `NullPointerException`. When refactoring where exact behavior must be preserved, you must decide on and test the corresponding error path. If the domain allows treating "missing team" as an empty collection, `getOrDefault(team, List.of())` is another option.

### Step 5: Compare Against the Old Behavior

After splitting, use the same test data to confirm values, ordering, and expected exceptions. If the original chain iterated only once while the split version materializes with `toList()`, also evaluate memory and latency impact (Section 5).

## 4. Complete Java 17+ Program: Before and After Decomposition

The following sample program models team tasks. It uses `record` and `Stream.toList()` (both available in Java 17); local-variable type inference `var` was introduced in Java 10. This structure allows learners today to compile with JDK 17+.

~~~java
// File: BreakDownVarDemo.java
import java.util.List;
import java.util.Map;

public class BreakDownVarDemo {
    record Task(String title, int minutes, boolean done) { }

    public static void main(String[] args) {
        var tasksByTeam = Map.of(
            "backend", List.of(
                new Task("Review", 30, false),
                new Task("Build", 45, true),
                new Task("Test", 20, false)),
            "frontend", List.of(new Task("Design", 15, false)));

        var team = "backend";
        var tasks = tasksByTeam.getOrDefault(team, List.of());
        var pending = tasks.stream()
                .filter(task -> !task.done())
                .toList();
        var titles = pending.stream()
                .map(Task::title)
                .toList();
        var totalMinutes = pending.stream()
                .mapToInt(Task::minutes)
                .sum();
        var summary = String.join(", ", titles);

        var inlineMinutes = tasksByTeam.getOrDefault(team, List.of())
                .stream()
                .filter(task -> !task.done())
                .mapToInt(Task::minutes)
                .sum();

        System.out.println("team = " + team);
        System.out.println("pending = " + summary);
        System.out.println("count = " + pending.size());
        System.out.println("minutes = " + totalMinutes);
        System.out.println("same as inline = " + (totalMinutes == inlineMinutes));

        var missing = tasksByTeam.getOrDefault("unknown", List.of());
        System.out.println("unknown = " + missing.size());
    }
}
~~~

Save in `BreakDownVarDemo.java`, open a terminal in the folder containing the file:

~~~bash
javac --release 17 BreakDownVarDemo.java
java BreakDownVarDemo
~~~

Stdout verified by compiling and running the program:

~~~text
team = backend
pending = Review, Test
count = 2
minutes = 50
same as inline = true
unknown = 0
~~~

**Why this example is instructive:**

1. `tasksByTeam` has type `Map<String, List<Task>>` because `Map.of` receives `List<Task>` values. `var` does not discard generic types.
2. `tasks` is `List<Task>` from `getOrDefault`; an absent team gets an empty list in this example.
3. `pending` is `List<Task>` after filtering via `filter` and collecting with `toList()`. Completed items are excluded.
4. `titles` is `List<String>` because `Task::title` returns `String`. `summary` is `String` from `String.join`.
5. `totalMinutes` is `int` because `mapToInt` creates an `IntStream` and `sum` returns `int`.
6. `inlineMinutes` recomputes the same expression in chained form; the result is 50, matching the split version. This comparison is **only for immutable sample data and side-effect-free operations**. Do not compute twice in production just to compare.
7. `pending` holds the two tasks "Review" and "Test" in source order; in this example the initial data is a `List`, so that order is preserved across ordered stream operations.

## 5. Major Caveat: Splitting a `Stream` Is Not Always Free

### 5.1. A `Stream` Is Consumed by a Single Terminal Operation

~~~java
var stream = tasks.stream().filter(task -> !task.done());
var count = stream.count(); 
// var titles = stream.map(Task::title).toList(); // Runtime error: stream has already been operated upon
~~~

After `count()`, `stream` has been consumed; you cannot reuse the same stream object for another terminal operation. `var` does not change that lifecycle.

If you need multiple results from the same dataset, you can **materialize once**:

~~~java
var pending = tasks.stream()
        .filter(task -> !task.done())
        .toList();

var count = pending.size();
var titles = pending.stream().map(Task::title).toList();
var total = pending.stream().mapToInt(Task::minutes).sum();
~~~

Here each call to `pending.stream()` creates **a new stream** from the existing list. The data is filtered once and can be read again. However, creating the `pending` list allocates memory and generally traverses the entire source before subsequent steps.

### 5.2. Distinguish Lazy Pipelines from Materialization

~~~java
var filteredStream = tasks.stream()
        .filter(task -> !task.done());  // Terminal operation has not run yet
var minutes = filteredStream
        .mapToInt(Task::minutes)
        .sum();                         // Pipeline executes here
~~~

Intermediate operations like `filter` and `map` are essentially **lazy**; data is processed when a terminal operation runs. By contrast:

~~~java
var pending = tasks.stream()
        .filter(task -> !task.done())
        .toList(); // Terminal operation: traverses and builds a list
~~~

`toList()` (Java 16+) collects elements into an unmodifiable list. Do not call `pending.add(...)`; structural modification attempts throw `UnsupportedOperationException`. If you need a modifiable list, you can use `new ArrayList<>(pending)` and import `java.util.ArrayList`.

Splitting a stream into `var filteredStream = ...` merely creates **a name for a pipeline**, whereas splitting via `toList()` **turns the pipeline into stored data**. The two approaches serve different goals regarding readability, cost, and reusability.

### 5.3. Do Not Duplicate Expensive Computations When Splitting

Before:

~~~java
var formatted = format(calculate(load(requestId)));
~~~

Meaningful split:

~~~java
var loaded = load(requestId);
var calculated = calculate(loaded);
var formatted = format(calculated);
~~~

Calls to `load`, `calculate`, and `format` still occur once in the same order. This is pseudocode, assuming the three methods exist and the calls are not moved under different conditions.

Conversely, never create intermediate variables by calling `load(requestId)` again in multiple places: the result may differ if data changes, and it wastes resources or triggers side effects multiple times.

## 6. Breaking Down Nested Expressions with `null` Checks

### 6.1. Do Not Turn Missing Data Errors into Cryptic NPEs

The following direct expression is unsafe if the map lacks the key:

~~~java
// May throw NullPointerException when key is absent:
var count = tasksByTeam.get(team).stream().count();
~~~

Breaking it apart makes the check point clear:

~~~java
var tasks = tasksByTeam.get(team);
if (tasks == null) {
    throw new IllegalArgumentException("Unknown team: " + team);
}
var count = tasks.size();
~~~

Choosing to throw an exception or use a default is a business decision. For maps that allow `null` values, `getOrDefault` does not replace a `null` value if the key actually exists and maps to `null`. Do not treat every `Map.getOrDefault` as a complete null check.

### 6.2. Preserve Short-Circuit Checks

Example code with a null guard:

~~~java
if (user != null && user.active()) {
    process(user);
}
~~~

**Do not** extract `var active = user.active();` before the condition: if `user` is `null`, the refactored code will throw an exception immediately.

You can preserve the short-circuit expression as before:

~~~java
var active = user != null && user.active();
if (active) {
    process(user);
}
~~~

In real code where `user` might change between two reads or involve concurrency, check synchronization and state at the point of use. `var` provides no thread-safety guarantees.

### 6.3. Splitting `Optional` Chains When Each Step Has Meaning

The following snippet is an **illustrative excerpt inside a method** given a variable of type `Optional<Customer>` and accessors `Customer::profile`, `Profile::city`:

~~~java
var profile = customerOptional.map(Customer::profile);
var city = profile.map(Profile::city).orElse("unknown");
~~~

Meaning: the first step obtains the profile if a customer is present; the next step obtains the city if the profile exists, then supplies a default value. `var` preserves `Optional<Profile>` for `profile` and `String` for `city`.

If these two steps always belong together and remain clear, chaining them can be more concise:

~~~java
var city = customerOptional.map(Customer::profile)
        .map(Profile::city)
        .orElse("unknown");
~~~

Crucially, **never turn a potentially absent chain into direct dereferences that risk `NullPointerException`**.

## 7. `var` and Preserving Types of Intermediate Expressions

### 7.1. Inference from Method Signatures

~~~java
var pending = tasks.stream()
        .filter(task -> !task.done())
        .toList(); // List<Task>

var titles = pending.stream()
        .map(Task::title)
        .toList(); // List<String>

var minutes = pending.stream()
        .mapToInt(Task::minutes)
        .sum(); // int
~~~

`var` determines **each variable's type at its declaration**, not adjusting the type based on how you use it on later lines. `minutes` is primitive `int`; `titles` is `List<String>`.

### 7.2. Be Careful with Diamond `<>` When Splitting Steps

~~~java
var names = new ArrayList<>();     // ArrayList<Object> without a target type
names.add("Lan");
~~~

If the goal is a list of strings, write:

~~~java
var names = new ArrayList<String>();  // ArrayList<String>
~~~

or:

~~~java
List<String> names = new ArrayList<>();
~~~

This snippet requires importing `java.util.ArrayList` and `java.util.List` in a file. `var` provides no target type for an empty diamond `<>`; later `add("Lan")` calls **do not re-infer** the type argument as `String`.

### 7.3. `var` Does Not Make Types Dynamic

~~~java
var label = "backend"; // String
// label = 123;         // Compile-time error: int/Integer cannot be assigned to String
~~~

An intermediate variable does not change type because a different expression appears later. If the next step needs a type conversion, create a **new variable with an appropriate name** and a clear conversion expression.

### 7.4. When Explicit Types Are Needed

~~~java
var result = service.execute(input);
~~~

If readers do not know what `execute` returns and the result type matters for subsequent steps, the name `result` paired with `var` creates ambiguity. You can replace it with:

~~~java
List<Invoice> approvedInvoices = service.execute(input);
~~~

This is pseudocode assuming `service` and `Invoice` exist; it illustrates that **clear naming and typing matter more than forcing `var` everywhere**. In public APIs, method return types and fields must still be explicitly declared.

## 8. Splitting Steps for Observability and Testing

Setting a breakpoint at `pending` or `totalMinutes` lets you inspect intermediate data without stepping through a long chained statement in the debugger. In production, when logging is needed, log summary values such as element counts or computation time rather than entire objects that might contain sensitive data.

Unit tests can verify each key behavior: the filtered list keeps only incomplete tasks; the task count is right; total minutes are right; an absent team produces the expected default. However, do not couple tests to `var` names or local variable details; what matters is **functional behavior**.

Comparing before and after expressions is valid when data is **immutable**, computation is **deterministic**, and there are **no side effects**. If a method accesses the network, reads the clock, consumes queue events, or generates new IDs, calling the expression twice is not equivalent to reusing an intermediate result.

## 9. Rules to Keep Refactored Code Maintainable

| Do | Why |
| --- | --- |
| Name variables meaningfully (`allTasks`, `pendingTasks`, `estimatedMinutes`) | Intermediate steps document the data |
| Split at retrieval/filter/transform/aggregate boundaries | Each step has an easily verifiable responsibility |
| Use `var` when the type is obvious right at the initializer | Avoids repeating long generics while keeping static typing |
| Write explicit types when the initializer is ambiguous | Reduces guessing what `service.execute(...)` returns |
| Preserve call counts for functions with side effects | Prevents unintended behavioral changes |
| Check for null at data lookup sites | Fails clearly at the source with a clear handling strategy |
| Preserve short-circuiting and evaluation order | Avoids changing conditions and exceptions |
| Remember a `Stream` runs only one terminal operation per instance | Avoids reusing consumed streams |
| Distinguish lazy pipelines from `toList()` | Correctness, memory cost, and mutability differ |
| Do not split a short expression into too many variables | Avoids pointless code bloat |

Special note on evaluation order: Java evaluates operands according to language rules. A refactor is safe only if it preserves that order for calls with side effects or potential exceptions. Especially with `&&`, `||`, `?:`, and error-handling calls, never pull conditional expressions out to execute unconditionally.

## 10. Examples of When to Split vs. Not to Split

**Split** when three business layers are buried in a single call:

~~~java
var report = render(summarize(filterActive(loadItems(userId))));
~~~

If those methods are defined, you can write (pseudocode):

~~~java
var items = loadItems(userId);
var activeItems = filterActive(items);
var summary = summarize(activeItems);
var report = render(summary);
~~~

Each variable represents a meaningful, inspectable state.

**No need to split just to use more `var`s:**

~~~java
var length = name.trim().length();
~~~

Writing `var trimmed = name.trim(); var length = trimmed.length();` is only better if `trimmed` is reused, needs separate inspection, or genuinely clarifies intent. Short, clear code can stay as is.

**When expressions are conditional:**

~~~java
var label = isAdmin ? "Admin" : "Member";
~~~

This is an easy-to-read ternary; extracting `isAdmin` or each branch into intermediate variables adds little value. If the branches involve expensive calls, do not pre-evaluate both branches because `?:` only evaluates the chosen branch.

## 11. Self-Check Exercises

### Question 1 — Choosing the Right Boundaries

Given the expression:

~~~java
var total = tasksByTeam.getOrDefault("backend", List.of())
        .stream().filter(task -> !task.done())
        .mapToInt(Task::minutes).sum();
~~~

Split it into three meaningfully named steps while still using `var`.

**Suggested Answer:**

~~~java
var allTasks = tasksByTeam.getOrDefault("backend", List.of());
var pendingTasks = allTasks.stream()
        .filter(task -> !task.done())
        .toList();
var total = pendingTasks.stream().mapToInt(Task::minutes).sum();
~~~

Double-check output counts and values; note that `toList()` allocates an extra list, so a single-use pipeline may be preferable if optimization is needed.

### Question 2 — Spotting the Stream Bug

~~~java
var filtered = tasks.stream().filter(task -> !task.done());
var count = filtered.count();
var names = filtered.map(Task::title).toList();
~~~

**Answer:** `filtered` has already been consumed by `count()`; calling another terminal operation on the same stream throws `IllegalStateException`. You can materialize it into `var pending = ...toList();` and create a new stream for each operation.

### Question 3 — Inferred Types

~~~java
var pending = tasks.stream().filter(task -> !task.done()).toList();
var titles = pending.stream().map(Task::title).toList();
var total = pending.stream().mapToInt(Task::minutes).sum();
~~~

**Answer:** `pending` is `List<Task>`, `titles` is `List<String>`, and `total` is `int`.

### Question 4 — Which Refactor Is Wrong?

~~~java
if (user != null && user.active()) {
    process(user);
}
~~~

Someone changes it to:

~~~java
var active = user.active();
if (user != null && active) {
    process(user);
}
~~~

**Answer:** Unsafe. `user.active()` is called before checking `user != null`, so it can throw `NullPointerException`. Keep short-circuiting with `var active = user != null && user.active();` or keep the original condition.

### Question 5 — Operating on the Intermediate List

~~~java
var pending = tasks.stream().filter(task -> !task.done()).toList();
pending.add(new Task("Extra", 5, false));
~~~

**Answer:** The code may compile if `Task` matches, but `toList()` returns an unmodifiable list, so `add` throws `UnsupportedOperationException`. If modification is needed, deliberately create a mutable list such as `new ArrayList<>(pending)`.

### Question 6 — When Not to Use `var`?

~~~java
var response = client.fetch(input);
~~~

**Answer:** If the signature of `fetch` is hard to determine and the response type matters for reading the code, use a meaningful name and/or an explicit type. `var` makes the most sense when type and meaning are clear from the initializer; it is not mandatory on every local variable.

## 12. Official Documentation Still Applicable

- [JEP 286 — Local-Variable Type Inference](https://openjdk.org/jeps/286): goals for introducing `var` in Java 10 and scope limits on local variable type inference.
- [dev.java — Using the Var Type Identifier](https://dev.java/learn/language-basics/using-var/): guide to using `var` meaningfully in modern Java.
- [Java Language Specification, `14.4 — Local Variable Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.4): positions and semantics of local variable declarations.
- [Java SE API — `Map.getOrDefault`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Map.html#getOrDefault(java.lang.Object,V)): lookup behavior and default values.
- [Java SE API — `Stream`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html): pipelines, intermediate/terminal operations, single-use streams, and `toList()`.
- [Java SE API — `List`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html): list behavior and factories.
- [Java Language Specification, `15.7 — Evaluation Order](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.7): evaluation order that must be preserved when refactoring.

**Key Takeaway:** Break nested expressions at **meaningful transformation boundaries**, choose names that describe the data, and use `var` when the type is clear from the right-hand side. With streams, nulls, short-circuit conditions, and side effects, check **semantics, execution order, and cost** so the more readable version still behaves correctly.