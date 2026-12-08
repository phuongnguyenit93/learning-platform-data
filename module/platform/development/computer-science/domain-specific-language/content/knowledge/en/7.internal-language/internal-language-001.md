# Fluent API

## 1. Concept and Role in Internal DSLs

A **fluent API** is an interface design style that allows users to chain multiple method calls into an expression with a clear sequence. Each method typically returns the current object itself or a related next object so that the subsequent call continues on that result.

Example:

```java
String result = Stream.of("An", "Binh", "Chi")
    .filter(name -> name.length() > 2)
    .map(String::toUpperCase)
    .sorted()
    .findFirst()
    .orElse("UNKNOWN");
```

The snippet illustrates a sequence of operations: creating a stream, filtering, transforming, sorting, and then retrieving a result. The methods are named after actions so readers can follow the program's intent from left to right.

In **internal DSL** architecture, a fluent API is an important technique for making source code look like a small language tailored to a business domain. Instead of writing a long configuration with many disjointed function calls, users can compose operations in the natural order of the problem.

Example of a hypothetical API for describing a report:

```java
Report report = ReportBuilder.create()
    .title("Quarterly revenue")
    .section("Overview", "Revenue grew 12%")
    .includeChart("monthly-revenue")
    .build();
```

The calls above remain valid Java code. Java handles method call syntax; the library defines the meaning of `title`, `section`, `includeChart`, and `build`. This is the defining characteristic of an internal DSL: the host language provides the syntax, while the API provides specialized vocabulary and semantics.

## 2. Core Components of a Fluent API

### 2.1. Method Chaining

*Method chaining* is the mechanism commonly used to implement a fluent API. A method returns an object that allows calling the next method directly on that result.

Example using `StringBuilder` in Java:

```java
String message = new StringBuilder()
    .append("Hello")
    .append(", ")
    .append("DSL")
    .append("!")
    .toString();
```

`append` returns the same `StringBuilder`, so calls can be chained together. `toString` is the chain-terminating operation and returns a `String`, no longer returning the builder.

A simple chaining mechanism takes the form:

```java
public class MessageBuilder {
    private final StringBuilder value = new StringBuilder();

    public MessageBuilder text(String part) {
        value.append(part);
        return this;
    }

    public String build() {
        return value.toString();
    }
}
```

Usage:

```java
String message = new MessageBuilder()
    .text("Fluent")
    .text(" API")
    .text(" example")
    .build();
```

`return this` keeps the operation chain continuing on the same object. This is a common approach when a builder has mutable state.

### 2.2. Method Names Expressing Domain Language

A fluent API is valuable when method names describe domain concepts or actions. A chain of calls does not automatically become a fluent API just because it has many dots.

Compare two hypothetical expressions:

```java
// API skewed toward technical details
rule.setField("customer.tier");
rule.setOperator("EQUALS");
rule.setValue("GOLD");
rule.setAction("SET_DISCOUNT");
rule.setAmount(10);
```

```java
// API expressing domain concepts
rule.whenCustomerTierIs("GOLD")
    .applyDiscountPercent(10);
```

The second approach makes business intent clearer. Designers need to choose vocabulary that DSL users understand, keep naming consistent, and avoid mixing technical terminology with domain terminology unnecessarily.

### 2.3. Returned Objects

A method in a fluent API can return:

- **`this`:** continues operations on the same mutable object.
- **A new builder:** creates a new state while leaving the old object unchanged, commonly used in immutable designs.
- **Another specialized type:** transitions to the next stage of a workflow or opens a different group of operations.
- **A final result:** terminates the chain, such as `build()`, `execute()`, `send()`, or `toList()`.

Choosing the return type determines which operations the user can call next. Therefore, method signatures are part of language design, not merely an implementation detail.

## 3. Fluent APIs and Related Concepts

The terms below often appear together, yet they are not synonymous.

| Concept | Meaning | Relationship to Fluent API |
|---|---|---|
| Method chaining | Connecting multiple method calls via return values | Commonly used technical mechanism |
| Fluent interface / fluent API | API design making call chains easy to read and expressive of intent | Design style |
| Builder pattern | Constructing a complex object through configuration steps and then finalizing | Often uses a fluent API to configure the builder |
| Internal DSL | Specialized language embedded within the syntax of a host language | Can use a fluent API as its expressive syntax |
| Lambda / closure DSL | Using function blocks to group operations or domain expressions | Can be combined with a fluent API |

For example, `StringBuilder.append(...).append(...)` uses method chaining and a fluent API, but is not necessarily a complete domain DSL. A builder that constructs queries or workflows with specialized vocabulary can become part of an internal DSL.

The Builder pattern focuses on creating an object. A fluent API is broader: it can be used to build configurations, queries, pipelines, transactions, test scenarios, or action sequences. A builder does not have to be fluent; likewise, a fluent API does not have to be a builder.

## 4. Fluent API Design Styles

### 4.1. Mutable API Returning `this`

This is the simplest approach. Each method mutates internal state and returns the same object.

```java
public final class ReportBuilder {
    private String title;
    private final List<String> sections = new ArrayList<>();
    private boolean includeSummary;

    public ReportBuilder title(String title) {
        this.title = Objects.requireNonNull(title);
        return this;
    }

    public ReportBuilder section(String heading, String body) {
        sections.add(heading + ": " + body);
        return this;
    }

    public ReportBuilder includeSummary() {
        includeSummary = true;
        return this;
    }

    public Report build() {
        if (title == null || title.isBlank()) {
            throw new IllegalStateException("Report title is required");
        }

        return new Report(title, List.copyOf(sections), includeSummary);
    }
}
```

An immutable `Report` type can be defined using a record:

```java
public record Report(
    String title,
    List<String> sections,
    boolean includeSummary
) {}
```

Usage:

```java
Report report = new ReportBuilder()
    .title("Quarterly revenue")
    .section("Overview", "Revenue grew 12%")
    .section("Expenses", "Operating costs remained stable")
    .includeSummary()
    .build();
```

The advantage is simplicity of understanding and implementation. However, because the builder is stateful, object lifecycle requires attention. A builder being configured should not be shared across multiple threads unless synchronization is designed in. After `build()`, the team must decide whether the builder is allowed to be mutated further to produce new results.

### 4.2. Immutable API

With an immutable API, each operation returns a new object containing the updated configuration. The original object is not modified.

```java
public record QueryOptions(
    String table,
    String condition,
    int limit
) {
    public QueryOptions where(String condition) {
        return new QueryOptions(table, condition, limit);
    }

    public QueryOptions limit(int value) {
        if (value <= 0) {
            throw new IllegalArgumentException("Limit must be positive");
        }
        return new QueryOptions(table, condition, value);
    }
}
```

The example above only illustrates the idea; in a complete API, a constructor or factory provides the initial `table` value, and update methods must preserve all other configuration fields.

An immutable API offers several benefits:

- Easy to reason about because calls do not mutate old objects.
- Lower risk when shared across multiple threads if all component state is also immutable.
- Intermediate configurations can be saved for comparison or reuse.
- Fits naturally with functional expressions and pipelines.

In return, creating many objects can increase allocation overhead, although the JVM often optimizes many cases. Performance should be measured rather than assuming immutability is always slow.

### 4.3. State Transitions via Return Types

A fluent API can return different types to represent the current stage. This approach prevents certain invalid operations at compile time.

For example, a request-building API that only allows sending after an address has been set:

```java
public interface RequestStart {
    RequestWithAddress to(URI address);
}

public interface RequestWithAddress {
    RequestWithAddress header(String name, String value);
    RequestReady timeout(Duration duration);
}

public interface RequestReady {
    RequestReady header(String name, String value);
    HttpRequest send();
}
```

This is an outline of a *staged builder*. In a real implementation, the interfaces must be backed by implementations and an entry factory. Return types restrict the set of methods callable at each stage. Users cannot call `send()` before obtaining a `RequestReady` instance.

Staged design is useful when operation order is a hard domain requirement, such as selecting an account before transferring money or declaring a source before creating a pipeline. It should not be applied to every API because too many intermediate types can make a library hard to learn and maintain.

### 4.4. Fluent API Combined with Lambdas

Some languages that support lambdas, closures, or block syntax can produce more natural internal DSLs. The fluent API introduces a structure, while the lambda groups the operations inside it.

Illustrative Kotlin example:

```kotlin
workflow("nightly") {
    schedule("02:00")
    task("backup") {
        runCommand("backup-data")
        notify("operations")
    }
}
```

Block syntax in Kotlin is implemented using lambdas with receivers or function parameters depending on the API. It still follows Kotlin syntax, while the library defines the meaning of `workflow`, `schedule`, `task`, `runCommand`, and `notify`.

Combining a fluent API with lambdas often suits hierarchical structures such as workflows, forms, routes, test specifications, and build configurations.

## 5. Example: Building a Fluent API for Queries

Suppose we need an internal API to describe queries over `Person` objects. The goal is to let users read operations in order: selecting a source, filtering, sorting, and limiting results.

### 5.1. Desired Usage

```java
Query<Person> query = Query.from(Person.class)
    .where(person -> person.age() >= 18)
    .orderBy(Comparator.comparing(Person::lastName))
    .limit(20);
```

This is a hypothetical API example. `Query.from` creates the query; methods return the query configuration for chaining; `where` accepts a predicate; `orderBy` accepts a comparator; `limit` sets the cap.

### 5.2. Domain Data Type Design

```java
public record Person(
    String firstName,
    String lastName,
    int age
) {}
```

### 5.3. A Simplified Immutable Implementation

```java
public final class Query<T> {
    private final Class<T> type;
    private final List<Predicate<T>> filters;
    private final Comparator<T> comparator;
    private final int maxResults;

    private Query(
        Class<T> type,
        List<Predicate<T>> filters,
        Comparator<T> comparator,
        int maxResults
    ) {
        this.type = type;
        this.filters = List.copyOf(filters);
        this.comparator = comparator;
        this.maxResults = maxResults;
    }

    public static <T> Query<T> from(Class<T> type) {
        return new Query<>(type, List.of(), null, Integer.MAX_VALUE);
    }

    public Query<T> where(Predicate<T> condition) {
        List<Predicate<T>> next = new ArrayList<>(filters);
        next.add(Objects.requireNonNull(condition));

        return new Query<>(type, next, comparator, maxResults);
    }

    public Query<T> orderBy(Comparator<T> comparator) {
        return new Query<>(
            type, filters, Objects.requireNonNull(comparator), maxResults
        );
    }

    public Query<T> limit(int value) {
        if (value <= 0) {
            throw new IllegalArgumentException("Limit must be positive");
        }

        return new Query<>(type, filters, comparator, value);
    }

    public List<T> execute(Collection<T> source) {
        Stream<T> stream = source.stream();

        for (Predicate<T> filter : filters) {
            stream = stream.filter(filter);
        }

        if (comparator != null) {
            stream = stream.sorted(comparator);
        }

        return stream.limit(maxResults).toList();
    }
}
```

This implementation illustrates key design decisions:

- Configuration fields are `final`.
- The predicate list is copied when constructing the object.
- Each operation returns a new `Query`.
- `execute` is the terminal operation, returning data instead of continuing the query chain.
- `limit` validates input right at the API boundary.

The required imports in a Java file include `ArrayList`, `Collection`, `Comparator`, `List`, `Objects`, `Predicate`, and `Stream` from their respective Java packages. A production implementation may also need source type checks, multiple sort orders, null handling, pagination, projection, and execution optimization.

### 5.4. Using the API

```java
List<Person> adults = Query.from(Person.class)
    .where(person -> person.age() >= 18)
    .where(person -> person.lastName() != null)
    .orderBy(Comparator.comparing(Person::lastName))
    .limit(20)
    .execute(people);
```

Users focus on query conditions without needing to know how the predicate list is stored or how the stream is created. This is the goal of a good fluent API: hiding technical details while keeping expressions focused on domain intent.

## 6. Designing Call Chain Order and Semantics

### 6.1. Does Order Matter?

A fluent API may allow operations in any order or require a specific sequence.

For example, `where(...).limit(10)` and `limit(10).where(...)` may carry the same meaning if both merely configure a query and execute later. However, for APIs that operate directly on data, order can change the result.

The design team must decide:

- Does a method only record configuration or execute an action immediately?
- Are two operations commutative?
- Is calling the same method multiple times allowed?
- Does calling a method again replace the previous configuration or append to it?
- Does any operation terminate the chain or render the object unusable?

These rules should be expressed consistently in method names, return types, and documentation.

### 6.2. Configuration Methods and Terminal Methods

A fluent API typically has two groups of methods:

| Group | Examples | Role |
|---|---|---|
| Intermediate/configuration | `where`, `header`, `timeout`, `section` | Configures or further builds the expression |
| Terminal | `build`, `execute`, `send`, `toList` | Produces the result or executes the operation chain |

Naming is not a rigid rule, but distinguishing the two groups helps users know when a chain ends. A terminal method may return a business result, a completed object, or an asynchronous type such as `CompletableFuture<T>`.

### 6.3. Side Effects and Execution Timing

There are two common behavioral styles:

- **Declarative/lazy:** calls only construct a description of the work. Action happens when the terminal method is called.
- **Eager/imperative:** each call immediately performs part of the work and returns an object to continue.

For instance, Java Streams use intermediate operations like `filter` and `map` to build a pipeline; processing typically starts only when a terminal operation such as `toList` or `count` is invoked. Meanwhile, `StringBuilder.append` modifies its content as soon as it is called.

API documentation must state execution timing clearly, because it affects performance, error handling, transactions, logging, and object reuse.

## 7. Principles for Designing Clear and Safe Fluent APIs

### 7.1. Use Consistent Vocabulary

Method names should reflect domain terminology. If an API uses `customer`, `order`, and `discount`, avoid switching to technical names like `entity1`, `node`, or `payload` in equivalent places without good reason.

A method should express a clear action. Avoid overly generic names such as `set`, `do`, or `process` when `applyDiscount`, `scheduleAt`, or `assignOwner` can be used.

### 7.2. Keep Call Chains Readable

Do not force everything onto a single line. Breaking lines by operation makes it easier for readers to inspect, review, and debug.

```java
Report report = ReportBuilder.create()
    .title("Monthly operations")
    .section("Availability", "99.95%")
    .section("Incidents", "2")
    .includeSummary()
    .build();
```

An overly long chain may indicate the API is taking on too many responsibilities. It can be split into intermediate variables, helper methods, or clearly named sub-configurations.

### 7.3. Validate Input at the Right Time

If an invalid value can be detected immediately, the API should report the error in the method receiving that value rather than waiting until execution.

For example, `limit(0)` can be rejected immediately. However, some rules can only be checked once full context is available; in such cases, specify clearly whether the error occurs in `build`, `validate`, or `execute`.

### 7.4. Choose Mutable or Immutable Deliberately

| Criterion | Mutable Fluent API | Immutable Fluent API |
|---|---|---|
| How updates work | Mutates state and returns `this` | Creates a new object |
| Memory | May incur fewer allocations | May create many intermediate objects |
| Thread sharing | Requires synchronization and lifecycle control | Easier to share if all state is immutable |
| Reusing old configurations | Difficult once the object is mutated | Convenient because prior versions stay intact |
| Implementation | Simple for common builders | Requires copying state or persistent structures |
| Best suited for | Short-lived, single-owner configurations | Shared configuration values, functional expressions, queries |

There is no single right choice for every case. Decide based on lifecycle, shareability, and actual cost.

### 7.5. Restrict Invalid States

If an object requires several mandatory fields before use, check them in `build()` or represent stages via return types. Do not allow an under-configured object to enter runtime and cause cryptic errors.

### 7.6. Define Behavior for Repeated Calls

For example, calling `limit(10).limit(20)` twice could mean the final limit is 20, or the combined limit is the smaller of the two values. Either approach can make sense in different domains; the API must specify it explicitly.

Similarly, `header("Accept", "a").header("Accept", "b")` might replace, append, or reject duplicate headers. This behavior should not depend arbitrarily on implementation details.

### 7.7. Avoid Overusing Method Overloading

Overloading can make an API convenient, but too many variants easily cause ambiguity, especially with `null`, lambdas, and generics. Provide only overloads with clear meaning; use specialized types or distinct method names when behavior differs significantly.

## 8. Fluent APIs Across Programming Ecosystems

### 8.1. Java

Java has many APIs that use the fluent style:

- `StringBuilder.append(...)` concatenates content.
- Java Streams chain data-processing operations.
- `HttpRequest.newBuilder(...)` configures HTTP requests.
- Several testing and mocking libraries provide call chains to describe expectations.

Example with HTTP requests in Java:

```java
HttpRequest request = HttpRequest.newBuilder()
    .uri(URI.create("https://example.com/api/items"))
    .timeout(Duration.ofSeconds(5))
    .header("Accept", "application/json")
    .GET()
    .build();
```

The builder collects options and `build()` produces the completed request.

### 8.2. Kotlin

Kotlin supports lambdas with receivers and extension functions, enabling internal DSLs with concise syntax. A configuration can be written using blocks instead of chaining every method on one line.

```kotlin
val config = server {
    port = 8080
    routing {
        get("/health") {
            respond("OK")
        }
    }
}
```

This is illustrative Kotlin DSL-style syntax. The functions `server`, `routing`, `get`, and `respond` must be defined by the library.

### 8.3. JavaScript and TypeScript

JavaScript/TypeScript commonly uses chaining for builders, queries, tests, and promises. Example:

```typescript
const result = await fetch("/api/users")
  .then(response => response.json())
  .then(users => users.filter(user => user.active))
  .then(activeUsers => activeUsers.length);
```

The Promise chain represents asynchronous processing steps. TypeScript can also use generics and type inference to preserve types across each step.

### 8.4. Ruby and Languages with Expressive Syntax

Some languages allow internal DSLs that resemble natural language through blocks, closures, keyword arguments, or flexible syntax. However, a fluent API must still obey the parser rules and semantics of the host language.

## 9. Benefits and Limitations

### 9.1. Benefits

- **Clear expression of intent:** method names and operation order can describe a business workflow.
- **Less boilerplate:** users do not need to create and configure many temporary variables for each step.
- **Autocompletion support:** IDEs can suggest next operations based on return types.
- **Improved consistency:** the API constrains how expressions are written, preventing each caller from building configurations differently.
- **Compile-time checks:** generics, overloads, and return types help catch certain invalid usages.
- **Well suited for internal DSLs:** enables specialized syntax without building a separate parser.

### 9.2. Limitations

- **Constrained by host language syntax:** a fluent API cannot invent entirely new keywords or grammars.
- **Long chains can be hard to read:** many consecutive methods can obscure logic or make errors hard to pinpoint.
- **Complex return types:** staged builders, nested generics, or excessive overloads make an API hard to learn.
- **Hard-to-spot side effects:** users may not know whether a call merely configures or already executes an action.
- **Mutable state is error-prone:** sharing a builder, calling out of order, or reusing after building can lead to unexpected results.
- **Design and maintenance cost:** public APIs require consistency, backward compatibility, and thorough documentation.
- **Does not replace domain validation:** a readable call chain can still produce an invalid configuration if validation is missing.

## 10. Fluent APIs and Testability

Fluent APIs should be tested at both the behavioral level and the usability level.

### 10.1. Testing Business Results

Verify that the call chain produces the expected configuration or result:

```java
@Test
void queryFiltersAdultsAndLimitsResults() {
    List<Person> people = List.of(
        new Person("An", "Nguyen", 17),
        new Person("Binh", "Tran", 25),
        new Person("Chi", "Le", 30)
    );

    List<Person> result = Query.from(Person.class)
        .where(person -> person.age() >= 18)
        .orderBy(Comparator.comparing(Person::lastName))
        .limit(1)
        .execute(people);

    assertEquals(1, result.size());
    assertEquals("Le", result.get(0).lastName());
}
```

### 10.2. Testing Invalid Input

Verify boundaries and states:

```java
@Test
void limitMustBePositive() {
    assertThrows(
        IllegalArgumentException.class,
        () -> Query.from(Person.class).limit(0)
    );
}
```

### 10.3. Testing Immutability

For immutable APIs, confirm that a new operation does not alter the old configuration. For mutable APIs, confirm that the builder cannot be misused after completion or when shared.

### 10.4. Testing Usability

Examples in documentation should be compiled or executed in tests. This helps catch cases where the API changed but the README or tutorial was not updated. Compile-time tests can be used to verify that valid chains compile and invalid states are rejected when designing a staged builder.

## 11. Common Design Mistakes

1. **Returning the wrong object:** configuration methods return `void` or a type that does not allow the next operation, breaking the chain.
2. **Methods lacking semantic clarity:** the API supports chaining, yet users still have to read the implementation to understand what it means.
3. **Mixing configuration and execution:** a method named something like `withHeader` unexpectedly sends the request immediately.
4. **Unspecified ordering rules:** calls depend on order, yet the API neither expresses nor enforces it.
5. **Allowing repeated builds with unclear behavior:** the builder can be modified after producing a result, leaving users unsure whether the result changes.
6. **Missing input validation:** bad values only cause errors deep inside runtime.
7. **Creating too many intermediate types:** the API becomes hard to read and type error messages become cryptic.
8. **Forcing fluent APIs onto every construct:** some conditional logic or complex branching is easier to express using ordinary statements.
9. **Neglecting documentation and examples:** users do not know which call sequences are valid, which methods terminate the chain, or whether state can be reused.

## 12. When Should You Use a Fluent API?

A fluent API fits well when operations form an ordered sequence, method names clearly reflect intent, and return types can guide users to the next step.

Consider using it when:

- Building an internal DSL for queries, configurations, workflows, business rules, or tests.
- There are many optional steps but an intuitive configuration sequence.
- You want to leverage the host language's type checking and IDE support.
- Primary users are programmers or people familiar with the host language.
- Operations can be represented as short, consistent methods.

Consider alternative expressions when:

- The problem involves complex conditional branching or loops.
- Call chains would become overly long and hard to follow.
- Operation order is unclear or involves many side effects.
- Users need a language with syntax independent of the host language.
- Configurations must be stored and edited by non-programmers; in that case, an external DSL or declarative format may be more suitable.

A fluent API can be combined with builders, lambdas, and domain data types. Selecting the technique should be based on how users think about the domain and how well the API controls state.

## 13. Process for Designing a Fluent API

You can follow this process:

1. **Identify the users:** who will call the API, what terminology do they understand, and what task do they need to accomplish?
2. **Model the domain:** identify nouns, actions, conditions, states, and business constraints.
3. **Write usage examples first:** sketch the desired call chains before implementing classes and methods.
4. **Define stages:** distinguish configuration operations, state-transition operations, and terminal operations.
5. **Choose a state model:** mutable or immutable; return `this`, a new object, or a specialized type.
6. **Design validation:** decide which errors are caught immediately and which belong in `build`, `validate`, or `execute`.
7. **Define repetition and ordering rules:** specify behavior when a method is called multiple times or out of sequence.
8. **Integrate with IDEs:** leverage type inference, completion, documentation, and diagnostics of the host language.
9. **Write tests and examples:** verify results, errors, state handling, and compilability of usage patterns.
10. **Evaluate with users:** test against real business scenarios, then refine API names and structure.

A good API does not need long chains. The goal is to narrow the gap between business intent and source code while keeping behavior predictable.

## 14. Conclusion

A fluent API is an API design style that uses chained method calls to express a clear sequence of operations. Method chaining is the common implementation mechanism; the Builder pattern, lambdas, and staged return types can extend that expressiveness.

In internal DSLs, fluent APIs help create vocabulary close to the business domain while still leveraging the parser, type system, IDE, and tooling of the host language. To make the API genuinely useful, choose clear method names, specify ordering and execution timing, control state, validate input, and provide tests alongside documentation. When designed deliberately, a fluent API makes code readable, discoverable, and easy to use without having to build a complete external language.
