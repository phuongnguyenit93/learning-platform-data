# Side effects from mutating data, performing I/O, or throwing exceptions

A function may look like an `input → output` transformation yet actually **mutate external data**, **write files or make network calls**, **print logs**, **read the current time**, or **throw exceptions that interrupt control flow**. These behaviors affect the predictability, composability, and testability of a program. In functional programming, we do not pretend a system has no side effects; the key is to **identify, model, and place side effects at clear boundaries**.

Consider three Java functions that all return an after-tax amount. The first takes data and returns the result; the second computes while updating a global variable; the third reads the tax rate from a network service. They may all return the same right number in one run, yet their testability and ease of reasoning differ greatly.

This lesson belongs to the **Purity** chapter of the **FUNCTIONAL_PROGRAMMING** module. It connects pure functions, immutable data, higher-order functions, composition, lazy evaluation, and error modeling with the trade-offs of applying functional style in Java.

> **Illustrative environment:** Java 17 or later, to use `record` and `sealed interface` in several examples. `Function`, `Optional`, and Stream have been available since Java 8. Snippets with colliding declarations are treated as **independent** examples unless stated otherwise. Code marked «anti-pattern» is meant to illustrate a problem, not a recommended implementation.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain side effects from the standpoint of **observable behavior** and **referential transparency**.
2. Categorize side effects caused by **mutation**, **I/O**, **reading changing state**, **concurrency**, and **exceptions**.
3. Distinguish **encapsulated local mutation** from modifying caller data or shared state.
4. Detect **aliasing**, shallow immutability of records/collections, and leaking mutable references.
5. Design pure functions that take dependencies such as **clock, configuration, random seed, and tax rate** as parameters instead of reading hidden state.
6. Explain why calling I/O, logging, or emitting events inside `map`/`peek` is risky, especially with lazy Streams and parallel processing.
7. Analyze exceptions as **abnormal control flow** and distinguish programming bugs, validation, business failures, and infrastructure errors.
8. Choose between **exceptions**, **Optional**, and **Result/Either** by contract, rather than turning every failure into `empty`.
9. Separate a pure **functional core** from an **imperative shell** that handles I/O and resource lifecycles.
10. Write tests protecting output, input immutability, error policies, and effect execution counts.

## 2. A pure function is more than a function that does not print to the screen

In a pragmatic approach, a function is considered **pure** when:

- Its result depends solely on **inputs defined in its contract**, not on hidden changing state.
- It produces no **observable side effects** on the world outside the computation.
- Given the same inputs and conditions, calls can be reasoned about or substituted with **equivalent results** without altering meaningful program behavior.

~~~java
static long addTax(long amountCents, long taxCents) {
    return Math.addExact(amountCents, taxCents);
}

long finalAmount = addTax(10_000L, 1_000L); // 11000
~~~

For two valid values whose sum does not overflow, the function computes solely from its parameters and alters no external state.

Compare:

~~~java
static long totalTaxLogged;

static long addTaxWithState(long amountCents, long taxCents) {
    totalTaxLogged += taxCents;
    return amountCents + taxCents;
}
~~~

The second call **writes to a global variable**. Two calls with the same arguments may return the same amount, yet calling it **once vs. twice** leaves different values in `totalTaxLogged`.

### The return value is not the entire behavior

In side-effect analysis, **observable behavior** may include:

| Observable aspect | Example |
|---|---|
| Return value | `11_000L` |
| External state mutation | Incrementing a total-tax counter |
| Data mutated via alias | Modifying elements in a caller-passed list |
| I/O reads/writes | Writing a file, making an HTTP call, printing to console |
| Abnormal control flow | Throwing an exception caught by an upper layer |
| Timing and order of effects | Sending an email before or after committing to DB |

A function that returns the right value yet sends two emails instead of one is **not equivalent** to a version that sends none.

## 3. Referential transparency and substitution

**Referential transparency** is the ability to replace an expression with its equivalent value/result without changing observable behavior in the context considered.

With:

~~~java
static int square(int n) {
    return n * n;
}

int sum = square(4) + square(4);
~~~

We can reason:

\[
\operatorname{square}(4)+\operatorname{square}(4)=16+16=32.
\]

There is no need to know where or when the call runs, under Java integer semantics.

Yet with:

~~~java
static int nextId = 0;

static int nextId() {
    return ++nextId;
}

int sum = nextId() + nextId();
~~~

The two calls **are not equivalent** to taking one result and doubling it. Starting from `0`, the returned values are `1` and `2`, totaling `3`; reusing `1` twice gives only `2`. State changed between calls.

### Expression substitution must account for effects

A call can **return the exact same number** yet still cannot be freely omitted, duplicated, or reordered when it writes logs or performs I/O. Therefore, never define purity merely as «two calls return the same value».

**Remember:** the goal of functional style is to make core transformations easy to reason about from **input data and results**, while real-world effects sit at boundaries with their own contracts.

## 4. Categorizing side effects before modifying code

| Behavior category | Java example | What to clarify |
|---|---|---|
| **External state mutation** | `sharedCounter++`, `cache.put(...)` | Who owns the state, who observes it, how is it synchronized? |
| **Input mutation** | `list.sort(...)`, `map.put(...)` | Does the caller expect immutable input? |
| **Write I/O** | `Files.writeString`, HTTP POST | Failure, retry, idempotency, ownership |
| **Read I/O** | `Files.readString`, HTTP GET | Result depends on the outside world |
| **Reading mutable state** | `LocalDate.now()`, mutable config | Hidden dependency causing output changes |
| **Randomness** | `new Random().nextInt()` | Where is the seed/generator state? |
| **Exception** | `throw new ...` | What is the control path and error policy? |
| **Concurrency** | Writing a shared map from multiple threads | Races, result ordering, visibility |
| **Logging/metrics** | `System.out.println`, incrementing counters | Technical or business effect? |

Not all categories carry equal risk. Reading an **immutable configuration passed into the function** differs from reading a global variable changed at any moment. Nor are all exceptions caused by I/O: parse failures or invalid division can happen in code that touches no external resources.

## 5. Parameter mutation: an easily overlooked side effect

~~~java
import java.util.List;

static int sumAndSort(List<Integer> numbers) {
    numbers.sort(Integer::compareTo);
    return numbers.stream().mapToInt(Integer::intValue).sum();
}
~~~

The function above returns the right sum, yet **mutates the list itself** that was passed in:

~~~java
import java.util.ArrayList;

List<Integer> input = new ArrayList<>(List.of(4, 1, 3));
int result = sumAndSort(input);

System.out.println(result); // 8
System.out.println(input);  // [1, 3, 4] — input was mutated.
~~~

This is a side effect even though the function has no `static` variables. Another caller holding the same list also sees the new order.

### Removing unnecessary mutation

If only the sum is needed, sorting **is not a necessary step**:

~~~java
static long sum(List<Integer> numbers) {
    return numbers.stream()
        .mapToLong(Integer::longValue)
        .sum();
}
~~~

`sum` does not mutate the list. However, it yields a stable result only when **the source and elements are not mutated concurrently while reading**; a `List` parameter does not create a snapshot by itself.

If a sorted result is needed, produce new data:

~~~java
static List<Integer> sortedCopy(List<Integer> input) {
    return input.stream()
        .sorted()
        .toList(); // Java 16+, resulting list is unmodifiable.
}
~~~

**Principle:** return a new value and leave input data untouched when that is the function's contract.

## 6. Aliasing: two variables, one object

~~~java
import java.util.ArrayList;
import java.util.List;

List<String> first = new ArrayList<>(List.of("A", "B"));
List<String> second = first;

second.add("C");

System.out.println(first); // [A, B, C]
~~~

`first` and `second` are two **references** pointing to the same object. A function receiving `second` and modifying it changes what code holding `first` observes.

**Common trap:** neither assigning a parameter to a field nor returning the old object is **enough** to prove purity. A single method like `input.add(...)` or `input.get(0).setName(...)` can create an effect through aliasing.

### Understanding the ownership contract

Before designing a function, ask:

- Can the passed-in object be mutable?
- Does other code also hold that reference?
- Is the function allowed to mutate that object directly?
- Does the returned result contain references to internal mutable state?
- Are there concurrent readers or writers?

Turning these questions into explicit conventions helps prevent «accidental mutation».

## 7. Local mutation is not necessarily an observable side effect

Functional programming **does not require eliminating every mutable variable inside an implementation**. If a builder is owned solely by a single call, never escapes outside, and never mutates the input, local mutation can be an unobservable implementation detail:

~~~java
import java.util.ArrayList;
import java.util.List;

static List<String> normalizeNames(List<String> source) {
    List<String> builder = new ArrayList<>(source.size());

    for (String raw : source) {
        builder.add(raw.trim());
    }

    return List.copyOf(builder);
}
~~~

Suppose:

1. `source` does not change during the call.
2. `String` elements are non-null.
3. No external reference points to `builder`.
4. `List.copyOf` does not expose the mutable builder.

Then from the caller's perspective, the call is an **input → output transformation**. Even though `builder.add(...)` changes the state **of a local object**, no side effect is exposed externally.

### Encapsulated mutation vs. «disguised» mutation

If a function returns `builder` directly and the caller modifies it afterward, the result is not immutable:

~~~java
static List<Integer> mutableResult() {
    List<Integer> result = new ArrayList<>();
    result.add(1);
    return result; // Caller can mutate it.
}
~~~

This **does not by itself prove the function had a side effect** when called; it shows the result is **mutable**, requiring attention to sharing and subsequent usage contracts. Do not equate «a function allocates a new mutable object» with «a function mutates external state».

## 8. Records and shallow immutability do not make everything pure

~~~java
import java.util.ArrayList;
import java.util.List;

record UserProfile(String id, List<String> roles) {}

List<String> roles = new ArrayList<>(List.of("reader"));
UserProfile user = new UserProfile("U-1", roles);

roles.add("admin");
System.out.println(user.roles()); // [reader, admin]
~~~

The record's `roles` field cannot be reassigned via a setter, yet the referenced list remains mutable. A function reading `user.roles()` can yield different results over time if the list is modified elsewhere.

Defensive copying:

~~~java
import java.util.Objects;

record SafeUserProfile(String id, List<String> roles) {
    SafeUserProfile {
        Objects.requireNonNull(id, "id");
        roles = List.copyOf(
            Objects.requireNonNull(roles, "roles")
        );
    }
}
~~~

Because elements are immutable `String`s, `SafeUserProfile` has stable component values under ordinary access paths.

**Do not overgeneralize:** if the list contains `StringBuilder` or other mutable objects, `List.copyOf` creates only a **shallow structural snapshot**; users can still mutate **the internal state of elements**.

## 9. Arrays, copies, and leaking mutable state bugs

~~~java
import java.util.Arrays;

final class BytePacket {
    private final byte[] payload;

    BytePacket(byte[] source) {
        this.payload = Arrays.copyOf(source, source.length);
    }

    byte[] copyPayload() {
        return Arrays.copyOf(payload, payload.length);
    }
}
~~~

Both copies exist for a reason:

- **Copy on input:** caller mutating `source` after the constructor does not alter the packet.
- **Copy on output:** caller mutating the returned array does not alter the packet.

If the constructor retains a direct reference to `source` or the getter returns `payload` directly, the API fails to protect object stability.

Of course, copying carries memory and CPU costs. For very large data, an immutable abstraction or appropriate ownership/freeze protocol can be used, provided write access is genuinely revoked before sharing.

## 10. Reading hidden state: no writes can still be impure

~~~java
static int discountPercent = 10;

static long discounted(long cents) {
    return cents - cents * discountPercent / 100;
}
~~~

`discounted` modifies no state, yet reads `discountPercent` — a **hidden dependency** that can change between calls. With the same `cents`, results can differ.

Extracting the dependency:

~~~java
static long discounted(long cents, int percent) {
    if (cents < 0 || percent < 0 || percent > 100) {
        throw new IllegalArgumentException("invalid input");
    }
    long discount = Math.multiplyExact(cents, percent) / 100;
    return cents - discount;
}
~~~

The new version accepts `percent` as a parameter. It is **easier to reason about** when inputs do not overflow and the validation contract is explicit.

**Note:** integer multiplication can overflow; `Math.multiplyExact` proactively reports the error. The function is not yet a **total function** over all `(long, int)` pairs if only normal values are considered. Exceptions will be analyzed separately.

## 11. The clock is a changing dependency

~~~java
import java.time.LocalDate;

static boolean isPromotionDay() {
    return LocalDate.now().getDayOfMonth() == 1;
}
~~~

Two calls with no arguments can yield different results when the calendar flips to a new day. The function depends on system time and timezone, **impossible to deduce from `()` alone**.

A pure core:

~~~java
import java.time.LocalDate;

static boolean isPromotionDay(LocalDate date) {
    return date.getDayOfMonth() == 1;
}
~~~

Orchestration layer:

~~~java
import java.time.Clock;
import java.time.LocalDate;

static boolean promotionToday(Clock clock) {
    LocalDate today = LocalDate.now(clock);
    return isPromotionDay(today);
}
~~~

`Clock` allows tests to **control time** (e.g., `Clock.fixed`), yet calling `LocalDate.now(clock)` remains an **environment state read** under the clock's contract: if the clock is the system clock, it changes over time. The pure function here is `isPromotionDay(LocalDate)`.

## 12. Randomness: bringing number-generation state into the model

~~~java
static int randomTicket() {
    return new java.util.Random().nextInt(1_000);
}
~~~

The snippet above is not deterministic from its empty parameter list; each call constructs a generator with a seed not specified by the caller.

With an **explicit seed**, we can build a deterministic state transition step:

~~~java
record RandomStep(int value, long nextSeed) {}

static RandomStep nextTicket(long seed) {
    long next = seed * 6_364_136_223_846_793_005L
        + 1_442_695_040_888_963_407L;
    int ticket = (int) ((next >>> 33) % 1_000);
    return new RandomStep(ticket, next);
}
~~~

This is an **illustrative pseudo-random algorithm model**, **not a cryptographically secure RNG**, and should not be used for tokens, passwords, or security purposes.

~~~java
RandomStep first = nextTicket(123L);
RandomStep second = nextTicket(first.nextSeed());

// Same seed always produces same value and nextSeed.
assert nextTicket(123L).equals(first);
~~~

This function merely transforms `seed → (value,nextSeed)` without touching a global RNG. This is the functional programming idea of **passing state via values**. When security-grade random numbers are required, use an appropriate API like `SecureRandom` at the boundary instead of designing an algorithm yourself.

## 13. Pure functions and higher-order functions

Java allows passing a function as a parameter:

~~~java
import java.util.List;
import java.util.function.Function;

static <A, B> List<B> mapped(
    List<A> values,
    Function<? super A, ? extends B> mapper
) {
    return values.stream().map(mapper).toList();
}
~~~

`mapped` can produce a pure result when:

- `values` is stable and not modified externally during processing.
- `mapper` is genuinely pure on its inputs.
- The output does not leak mutable state altering meaning later.

However, **the type `Function<A,B>` does not check purity**:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger visits = new AtomicInteger();

List<Integer> output = mapped(
    List.of(1, 2, 3),
    n -> {
        visits.incrementAndGet();
        return n * 2;
    }
);
~~~

The callback has a side effect, so calling the higher-order function mutates `visits`. Never infer that code using lambdas or `map` automatically means «functional» in the side-effect-free sense.

## 14. Writing to the console is I/O, even for a single line

~~~java
static int squareAndPrint(int n) {
    int answer = n * n;
    System.out.println("square=" + answer);
    return answer;
}
~~~

If `squareAndPrint(4)` is called twice instead of once, the console gets an extra line. Replacing the expression with `16` loses the print effect.

Design isolating the pure part:

~~~java
static int square(int n) {
    return n * n;
}

static void printResult(int result) {
    System.out.println("square=" + result);
}

int value = square(4);
printResult(value);
~~~

**This does not forbid `println`.** A CLI must print results to be useful. What should be avoided is forcing a pure computation function to carry printing behavior as an inseparable part of itself.

## 15. Writing files and calling the network are side effects with failure contracts

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static void exportAmount(Path target, long amountCents)
    throws IOException {
    Files.writeString(target, Long.toString(amountCents));
}
~~~

The outcome of this call may include:

- File contents modified.
- A nonexistent file created.
- Permission errors, disk full, or I/O errors.
- Another task observing the contents at a different time.

This is a necessary capability at the **system boundary**, not a pure function.

### Separating content preparation from writing

~~~java
static String serializeAmount(long cents) {
    return Long.toString(cents);
}

static void writeText(Path target, String content)
    throws IOException {
    Files.writeString(target, content);
}

String content = serializeAmount(12_500L);
writeText(Path.of("amount.txt"), content);
~~~

`serializeAmount` is easy to test by value; `writeText` needs integration tests against a controlled filesystem. The `IOException` at the boundary indicates **writing a file can fail** and should not be masked as a fake «success» default value.

## 16. Read I/O also breaks purity if data is not passed in

~~~java
static String readConfig(Path path) throws IOException {
    return Files.readString(path);
}
~~~

With the same `path`, file contents can change, and permission errors can also occur. Thus, `readConfig` is not solely an operation on the `Path` value.

To separate configuration parsing:

~~~java
record AppConfig(String mode, int retryLimit) {}

static AppConfig parseConfig(String content) {
    String[] parts = content.split(",", -1);
    if (parts.length != 2) {
        throw new IllegalArgumentException("expected mode,retryLimit");
    }
    return new AppConfig(
        parts[0].trim(),
        Integer.parseInt(parts[1].trim())
    );
}
~~~

The boundary layer **reads the string**; the core **interprets the string**, testable using generated input strings. Still, `parseConfig` can throw exceptions on invalid data; a clear validation contract is needed if you want to make it **total** over all strings.

## 17. Logging and metrics are still effects

~~~java
static long priceAfterDiscount(long cents, int percent) {
    System.out.println("calculate discount");
    return cents - cents * percent / 100;
}
~~~

A log line:

- May occur multiple times.
- May affect ordering under concurrent calls.
- May fail or incur I/O cost.
- May be skipped if inside a Stream callback that a terminal operation does not require.

Operationally, logs and metrics are often essential. Yet if tests or business logic **depend on an exact number of log entries**, extract an orchestration function managing those effect invocations.

### Separating diagnostic data from the write effect

~~~java
record PriceResult(long finalCents, String traceCode) {}

static PriceResult calculate(long cents, long discount) {
    return new PriceResult(
        Math.subtractExact(cents, discount),
        "DISCOUNT_APPLIED"
    );
}
~~~

The calculation function returns **explanatory data**; the outer layer decides **when** to log, which log level to pick, and how to handle an unavailable log sink. For complex multi-step workflows, a list of descriptive events to process can be returned, while avoiding confusing **intended commands** with **effects that actually occurred**.

## 18. Lazy Streams can skip callbacks with side effects

~~~java
import java.util.List;

List<Integer> numbers = List.of(1, 2, 3);

long count = numbers.stream()
    .map(n -> {
        System.out.println("visited " + n);
        return n * 2;
    })
    .count();

System.out.println(count); // 3
~~~

When the source has a known size, the Stream implementation can deduce the element count and **never invoke `map` at all**, because the output of `map` does not affect `count`.

This does not violate the Stream contract; it shows that transformation callbacks **are not the place to guarantee a mandatory business effect**.

### peek is not a notification mechanism

~~~java
// DO NOT DO THIS:
// orders.stream()
//     .peek(emailService::send)
//     .count();
~~~

If the task is to send an email for each order, build an explicit orchestration step with:

- A predetermined set of valid orders.
- Retry, idempotency, and failure policies.
- Send counts recorded at the boundary rather than guessed from a pipeline.

`peek` can be handy for debugging, yet **does not guarantee being invoked the expected number of times** in every pipeline.

## 19. Parallel Streams multiply shared-state risks

~~~java
import java.util.ArrayList;
import java.util.List;

List<Integer> output = new ArrayList<>();

List.of(1, 2, 3, 4).parallelStream()
    .map(n -> n * n)
    .forEach(output::add); // WRONG: sharing mutable ArrayList.
~~~

The snippet above can race when multiple threads call `ArrayList.add` simultaneously. Even if replaced with a collection having thread-safe operations, **insertion order** can still depend on scheduling.

Simpler:

~~~java
List<Integer> squares = List.of(1, 2, 3, 4)
    .parallelStream()
    .map(n -> n * n)
    .toList();

System.out.println(squares); // [1, 4, 9, 16]
~~~

A `List` source has an encounter order; `toList` preserves the corresponding output order. Yet **callback execution order** is not guaranteed to match list order. Pure mappers avoid depending on that schedule.

**Distinction:** pure functions facilitate parallelization, yet do not automatically make a pipeline faster. Task splitting, synchronization, allocation, ordering, and input size also matter.

## 20. External side effects cannot be «rolled back» by returning

~~~java
// Anti-pattern: decision and effects tightly coupled.
static void completeOrder(Order order) {
    paymentGateway.charge(order);
    emailGateway.sendConfirmation(order);
}
~~~

This is illustrative code assuming `Order`/`paymentGateway`/`emailGateway` exist. If charging succeeds yet sending the email fails:

- The function may throw an exception.
- That **does not mean** the payment was refunded.
- Retrying the entire function may **charge the customer a second time**.

With external effects, a contract is needed:

1. Which **at-most-once, at-least-once, or idempotency mechanism** is used?
2. Is there a real transaction spanning the steps, or are outbox/saga/compensation patterns needed?
3. If an error occurs midway, which state was already committed?
4. Does the error reported to the caller accurately reflect actual system state?

**Pure functions help isolate decision-making**, yet do not turn networks, databases, or payments into risk-free operations.

## 21. Throwing exceptions is a kind of control effect

~~~java
static int divide(int numerator, int denominator) {
    return numerator / denominator;
}
~~~

For `denominator == 0`, Java integer division throws `ArithmeticException`. Execution **does not return a normal `int`**, but transfers control to the nearest matching exception handler.

This differs from mutation and I/O:

- **Mutation:** changes observable state.
- **I/O:** interacts with the outside world.
- **Exception:** alters normal control flow, routing an outcome to a failure channel.

~~~java
try {
    int answer = divide(10, 0);
    System.out.println("answer=" + answer); // Not reached.
} catch (ArithmeticException problem) {
    System.out.println("Cannot divide by 0");
}
~~~

If a function is typed as `int -> int` yet can throw exceptions, the return type `int` **does not list all observable possibilities**. Consequently, many functional styles favor **total functions** or result types with explicit error branches.

### Are exceptions a «side effect» just like I/O?

Do not equate every aspect. `divide(10,0)` can **throw an exception deterministically**, without reading the clock or mutating state. Some definitions of purity treat deterministic exceptions as **observable error outcomes** in expression semantics; stricter definitions consider throwing an exception a **control effect** outside the return value.

In this lesson, to design composable APIs, we **clearly distinguish**:

1. **Having no side effects on state/I/O**.
2. **Whether failure behavior is deterministic and specified**.
3. **Whether the function is total on its published domain**.

A function without I/O can still be **partial**, meaning it does not return a normal value for some inputs. Recognizing this distinction is more accurate than saying «any `throw` is just like writing a file».

## 22. Purity, totality, and domains

A total function \(f:A\to B\) yields a result in \(B\) for **every** valid input in \(A\). A partial function may fail to return a normal result for some inputs.

Example of division over integers:

\[
\operatorname{divide}: \mathbb{Z}\times
(\mathbb{Z}\setminus\{0\}) \rightarrow \mathbb{Z}
\]

If the **contract domain** already requires a non-zero divisor, dividing by 0 is a precondition violation. If we want to accept **every** `int` pair without throwing, we need a result type representing failure:

~~~java
import java.util.OptionalInt;

static OptionalInt safeDivide(int numerator, int denominator) {
    if (denominator == 0) {
        return OptionalInt.empty();
    }
    if (numerator == Integer.MIN_VALUE && denominator == -1) {
        // In Java, int division here yields Integer.MIN_VALUE due to overflow.
        // This problem explicitly chooses to reject it.
        return OptionalInt.empty();
    }
    return OptionalInt.of(numerator / denominator);
}
~~~

The example explicitly chooses the contract **«accept only quotients representable without mathematical overflow»**. Java itself has concrete integer semantics for `Integer.MIN_VALUE / -1`; whether to reject or accept must be decided from requirements rather than assuming «Java always throws an error».

If callers only need to know **whether a quotient exists**, `OptionalInt` may suffice. Yet if they must distinguish **division by zero** from **domain overflow**, a labeled error type is more useful.

## 23. Even a deterministic exception has composition costs

Suppose a function parses an integer:

~~~java
static int parsePort(String input) {
    int port = Integer.parseInt(input);
    if (port < 1 || port > 65535) {
        throw new IllegalArgumentException("invalid port");
    }
    return port;
}
~~~

For the same `input`, the function returns the same port or throws the same kind of error. Yet in a multi-step pipeline:

~~~java
int port = parsePort(requestPort);
String target = "http://localhost:" + port;
startServer(target);
~~~

This code **illustrates orchestration flow**, with `requestPort` and `startServer` assumed to be provided by the application, not a standalone Java program. A single parse error causes subsequent steps **not to run**. Java handles that via the call stack, not through the normal return type of `parsePort`.

Design questions:

- Is invalid input an **expected user error** or a **programming precondition violation**?
- Do we need to display **all validation errors** in a form?
- Do we need to preserve the **failure reason** so the caller can decide whether to retry?
- Do we need to chain many steps without `try/catch` at every layer?

Exceptions are not inherently bad. The key is that **the error mechanism must match domain semantics and inter-layer contracts**.

## 24. Checked and unchecked exceptions in Java

Java distinguishes:

- **Checked exceptions** like `IOException`: methods usually must declare `throws` or catch them.
- **Unchecked exceptions** like `IllegalArgumentException`, `NumberFormatException`: the compiler does not require declaring them.
- Serious `Error` types and other JVM-level conditions, not normally used as business feedback channels.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static String load(Path path) throws IOException {
    return Files.readString(path);
}
~~~

One difficulty when using lambdas: `java.util.function.Function<T,R>` has an `apply` method that **does not declare checked exceptions**.

~~~java
import java.util.List;

// DOES NOT COMPILE as written because Files.readString throws IOException:
// List<String> contents = paths.stream()
//     .map(Files::readString)
//     .toList();
~~~

Reasonable options:

1. Perform I/O in the orchestration layer using a loop and handle errors per policy.
2. Define a **functional interface declaring `throws IOException`** if the abstraction must propagate checked errors.
3. Convert an expected failure into a **`Result` value** if that is the pipeline's protocol.
4. Use a specialized runtime exception **when the API contract explicitly chooses it**, rather than wrapping/silencing arbitrarily.

What NOT to do:

~~~java
// Anti-pattern:
// paths.stream().map(path -> {
//     try { return Files.readString(path); }
//     catch (IOException e) { return ""; }
// }).toList();
~~~

Returning an empty string when a file cannot be read **conflates a read error** with a genuinely empty file.

## 25. Practice: how exceptions, Optional, and Result differ

| Contract | Possible model | When is it suitable? |
|---|---|---|
| Value guaranteed present on valid input | `T` | Total computation function given preconditions |
| Value may **normally be absent** | `Optional<T>` | Finding an element in a collection |
| Operation fails with a **needed reason** | `Result<T,E>` / `Either<E,T>` | Validation, business rejection |
| Succeeds yet not found, or access failure | `Result<Optional<T>,E>` | Repository lookup with infrastructure errors |
| Programming bug or abnormal failure handled above | Contracted exception | Idiomatic Java APIs using exceptions |

Example where not finding a value is normal:

~~~java
import java.util.List;
import java.util.Optional;

static Optional<String> findFirstWithPrefix(
    List<String> source,
    String prefix
) {
    return source.stream()
        .filter(value -> value.startsWith(prefix))
        .findFirst();
}
~~~

Yet placing an order on a blocked account is not merely «a result was not found»: the caller may need **error code `ACCOUNT_BLOCKED`** to handle it properly.

**Goal:** do not let a single `Optional.empty()` stand in for dozens of non-equivalent failure reasons.

## 26. Result as a value representing success or error

Standard Java does not include a built-in general `Result<T,E>` in `java.util`; we can define a minimal one using Java 17 `sealed interface` and `record`.

~~~java
import java.util.Objects;
import java.util.function.Function;

sealed interface Result<T, E> permits Ok, Err {
    <R> R fold(
        Function<? super T, ? extends R> onSuccess,
        Function<? super E, ? extends R> onError
    );

    default <U> Result<U, E> map(
        Function<? super T, ? extends U> transform
    ) {
        return fold(
            value -> new Ok<U, E>(transform.apply(value)),
            error -> new Err<U, E>(error)
        );
    }

    default <U> Result<U, E> flatMap(
        Function<? super T, ? extends Result<U, E>> next
    ) {
        return fold(
            next::apply,
            error -> new Err<U, E>(error)
        );
    }
}

record Ok<T, E>(T value) implements Result<T, E> {
    Ok {
        Objects.requireNonNull(value, "value");
    }

    @Override
    public <R> R fold(
        Function<? super T, ? extends R> onSuccess,
        Function<? super E, ? extends R> onError
    ) {
        return onSuccess.apply(value);
    }
}

record Err<T, E>(E error) implements Result<T, E> {
    Err {
        Objects.requireNonNull(error, "error");
    }

    @Override
    public <R> R fold(
        Function<? super T, ? extends R> onSuccess,
        Function<? super E, ? extends R> onError
    ) {
        return onError.apply(error);
    }
}
~~~

Here:

- `Ok(value)` is a successful result.
- `Err(error)` is a failed result carrying an **error payload**.
- `fold` collapses both possibilities into a common **strongly typed** result without casts in calling code.
- `map` transforms success while preserving error.
- `flatMap` chains multiple Result-returning computations without **creating nested Results**.

This is a minimal educational type. In production, consider the project's error libraries/formats, null handling, error classification, generic variance, and collecting **multiple validation errors**.

### Turning division into pure data

~~~java
enum DivideError {
    ZERO_DENOMINATOR,
    OVERFLOW
}

static Result<Integer, DivideError> divideExact(
    int numerator,
    int denominator
) {
    if (denominator == 0) {
        return new Err<>(DivideError.ZERO_DENOMINATOR);
    }
    if (numerator == Integer.MIN_VALUE && denominator == -1) {
        return new Err<>(DivideError.OVERFLOW);
    }
    return new Ok<>(numerator / denominator);
}
~~~

This function **returns a `Result` value for every `int` pair** in our model, throwing no exceptions for the two known error conditions. Expressing non-overflowing mathematical behavior is now represented as an explicit result branch.

## 27. Composing multiple fallible steps with flatMap

Suppose we must divide a number and then double the quotient:

~~~java
static Result<Integer, DivideError> halfThenDouble(int number) {
    return divideExact(number, 2)
        .map(value -> value * 2);
}
~~~

In this example `2` is non-zero and `number / 2` does not overflow; doubling in Java `int` also cannot overflow for a quotient divided by 2 under these semantics. Yet for other transformations, arithmetic bounds and corresponding error types must be checked.

If the next step **can also return a Result**, use `flatMap`:

~~~java
static Result<Integer, DivideError> chainDivision(
    int numerator,
    int firstDenominator,
    int secondDenominator
) {
    return divideExact(numerator, firstDenominator)
        .flatMap(first ->
            divideExact(first, secondDenominator)
        );
}
~~~

If the first division fails, the `flatMap` callback **does not run** and the error is preserved. If the first step succeeds, the next step runs. This is **short-circuiting on error values** instead of unwinding exceptions up the call stack.

**Limitation:** a `Result` chain like this typically **stops at the first error**. If all errors in a form must be displayed together, an error-accumulating `Validation` type may be needed instead of a `flatMap` chain.

## 28. Using exceptions for invariants and programming bugs

Do not absolutize «every method must return Result». When a data type requires an **unbreakable invariant**:

~~~java
record PositiveAmount(long cents) {
    PositiveAmount {
        if (cents <= 0) {
            throw new IllegalArgumentException(
                "amount must be positive"
            );
        }
    }
}
~~~

The constructor can proactively **reject invalid states** with an exception. If the API is designed to receive only valid inputs from internal code, this can be a clear choice.

Yet if user data is **frequently invalid**, a parse/validate step returning a **named error** can be better:

~~~java
enum AmountError { NOT_POSITIVE }

static Result<PositiveAmount, AmountError> parseAmount(long cents) {
    return cents > 0
        ? new Ok<>(new PositiveAmount(cents))
        : new Err<>(AmountError.NOT_POSITIVE);
}
~~~

Thanks to the preceding check, the `PositiveAmount` constructor is only called with valid data. Both error mechanisms can coexist at **different boundaries** without conflict.

### Error is not absence

An unfound ID during lookup can be `Optional.empty()`. Yet an invalid amount in a payment request should generally carry information like `NOT_POSITIVE` instead of merely `empty()`.

The rule here is **preserving the information the caller needs to make decisions**, not counting academic types.

## 29. Do not swallow exceptions with default values

~~~java
// Anti-pattern when reading configuration:
// try {
//     return Files.readString(path);
// } catch (Exception any) {
//     return "default,3";
// }
~~~

If a file does not exist or the user lacks read permission, **using a default** may or may not have a valid rationale. Yet an overly broad `catch(Exception)` can hide parse bugs, wrong paths, permission errors, and infrastructure failures.

A sound policy must:

1. Identify which error kinds **are permitted to fall back** (e.g., an absent optional config file).
2. Distinguish errors **that must not be ignored** (e.g., file exists yet is unreadable due to permissions).
3. Record/monitor errors appropriately in the effectful layer.
4. Return defaults only when fallback is a **specified branch**, not an arbitrary reaction to every exception.

For example, `Result<Config,ConfigError>` can model three branches—`OK`, `NOT_FOUND`, and `PERMISSION_DENIED`—only when the business domain actually needs them.

**Security warning:** Swallowing a permission error and falling back to default configuration can silently weaken system protections. Fallback policies must be grounded in real requirements.

## 30. Resource boundaries: acquire, use, release

Reading data from files, sockets, or databases is not a pure transformation. Beyond return values, they carry **resource lifecycles** that must be managed.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

static long countNonEmptyLines(Path file) throws IOException {
    try (Stream<String> lines = Files.lines(file)) {
        return lines
            .filter(line -> !line.isBlank())
            .count();
    }
}
~~~

`Files.lines` opens a readable source that must be closed. `try-with-resources` ensures `close` is called upon exiting scope, even when the terminal operation throws an exception.

**Do not confuse:** calling `count()` on a Stream **does not** replace `close()` on an I/O source. A lazy Stream pipeline can also hold resources open for a long time if created and left unconsumed or unclosed.

### Separating a pure parser from file reading

~~~java
static long countNonEmpty(List<String> lines) {
    return lines.stream()
        .filter(line -> !line.isBlank())
        .count();
}
~~~

This snippet uses `java.util.List` (add `import java.util.List;` when placing it in a separate file). If the caller supplies an immutable, null-free `List<String>`, we can test `countNonEmpty` without a file. The I/O portion must still be verified separately via integration tests.

## 31. Functional core and imperative shell

A pragmatic architecture:

~~~mermaid
flowchart TD
    A["HTTP/CLI/File/Database: effectful inputs"] --> B["Shell: read and transform"]
    B --> C["Pure core: decide on immutable values"]
    C --> D["Decision / Commands / Errors: data"]
    D --> E["Shell: execute I/O, transactions, logging"]
    E --> F["Operational outcome / response"]
~~~

**Functional core**:

- Receives deterministic value objects.
- Computes decisions based on parameters.
- Returns intended results/commands or labeled errors.
- Avoids DB writes, HTTP calls, time reads, and hidden mutable state.

**Imperative shell**:

- Reads requests, databases, clocks, RNGs.
- Manages transactions, I/O, resources, and exceptions.
- Supplies stable input data to the core.
- Executes commands under idempotency/retry policies.

This separation does not force every program into dozens of classes. For a small CLI tool, **one pure processing function and one I/O `main` function** can already markedly improve clarity.

## 32. Case study: deciding whether to send notifications

Suppose a system sends email notifications only for approved orders with a valid email address under a simple rule:

~~~java
import java.util.List;
import java.util.Objects;

record Order(String id, String email, boolean approved) {}

record EmailCommand(String orderId, String address, String subject) {}

static List<EmailCommand> planNotifications(
    List<Order> orders
) {
    Objects.requireNonNull(orders, "orders");

    return orders.stream()
        .filter(Order::approved)
        .filter(order ->
            order.email() != null
                && order.email().contains("@")
        )
        .map(order ->
            new EmailCommand(
                order.id(),
                order.email(),
                "Order approved"
            )
        )
        .toList();
}
~~~

This function **does not send emails**; it only creates **data describing commands**. The `contains("@")` filter illustrates a simple rule, **not full production email validation**.

~~~java
List<Order> orders = List.of(
    new Order("O-1", "a@example.com", true),
    new Order("O-2", "b@example.com", false),
    new Order("O-3", null, true)
);

List<EmailCommand> commands = planNotifications(orders);

System.out.println(commands.size()); // 1
System.out.println(commands.get(0).orderId()); // O-1
~~~

Given a stable list and records, the decision is deterministic from inputs. If the sending policy changes, the core function can be updated and tested **without an SMTP server**.

### The shell executes real effects

~~~java
interface EmailGateway {
    void send(EmailCommand command) throws Exception;
}

static void dispatchEmails(
    List<EmailCommand> commands,
    EmailGateway gateway
) throws Exception {
    for (EmailCommand command : commands) {
        gateway.send(command);
    }
}
~~~

This is a **technically simplified version**, excluding retry policies, partial failures, or idempotency. It clarifies where I/O happens. In real systems, avoid generic `throws Exception` in public APIs; use exception types or result types **appropriate to the delivery protocol**.

## 33. Core tests and shell tests must differ

For `planNotifications`, we check the **planned command list**:

~~~java
static void verifyNotificationPlan() {
    List<Order> orders = List.of(
        new Order("O-1", "a@example.com", true),
        new Order("O-2", "b@example.com", false)
    );

    List<EmailCommand> commands = planNotifications(orders);

    assert commands.size() == 1;
    assert commands.get(0).orderId().equals("O-1");
    assert commands.get(0).address().equals("a@example.com");
    assert orders.size() == 2; // Core does not remove/mutate input list.
}
~~~

For `dispatchEmails`, we can use a **fake gateway** recording dispatched commands without calling a real service:

~~~java
import java.util.ArrayList;
import java.util.List;

List<EmailCommand> observed = new ArrayList<>();
List<EmailCommand> commands = planNotifications(
    List.of(new Order("O-1", "a@example.com", true))
);
EmailGateway fake = command -> {
    observed.add(command);
};

dispatchEmails(commands, fake);

assert observed.equals(commands);
~~~

In this example, `observed` is **test-internal** state used to verify effects emitted by the shell. That does not mean production code should share mutable lists like this.

Additional checks for the shell:

- If the gateway errors on the second email, how does the function handle it?
- Is the first email resent on retry?
- Is there an idempotency-key policy by `orderId`?
- On task cancellation, how are already-sent emails recorded?

**Testing pure functions** mainly compares values; **testing the shell** must observe and verify effects against the contract.

## 34. Exceptions in streams and already-occurred side effects

~~~java
List<Integer> values = List.of(10, 0, 5);

// Anti-pattern if relying on logs as a mandatory action:
// values.stream()
//     .map(n -> {
//         auditService.record(n);
//         return 100 / n; // Throws ArithmeticException when n == 0.
//     })
//     .toList();
~~~

If an element throws an exception, **effects on earlier elements may have already happened**. Streams do not automatically roll back databases, emails, or logs.

With parallel Streams, branches can overlap; when an exception is observed, there is **no guarantee** other callbacks have not already started. Therefore, never treat an exception inside a lambda as a rollback/cancellation protocol for all other effects.

A safer approach is **turning validation into data first**, inspecting the result, and **only then executing effects** in the shell per policy:

~~~java
record ValidationError(int index, String reason) {}

static List<ValidationError> validateDivisors(List<Integer> values) {
    List<ValidationError> errors = new java.util.ArrayList<>();
    for (int i = 0; i < values.size(); i++) {
        if (values.get(i) == 0) {
            errors.add(new ValidationError(i, "divisor is zero"));
        }
    }
    return List.copyOf(errors);
}
~~~

Here `errors` is **internal** mutation, performs no I/O, and does not mutate `values`. The function can be input-pure if the list is stable, null-free, and the contract is defined.

**Note:** pre-validation only reduces certain errors; external effects can still fail at any moment, so the shell must have a handling policy.

## 35. Retries, CAS, and callbacks that can re-execute

A common mistake is putting I/O inside an atomic update callback:

~~~java
import java.util.concurrent.atomic.AtomicReference;

AtomicReference<Integer> balance = new AtomicReference<>(100);

balance.updateAndGet(current ->
    current + 10
);
~~~

The callback above merely computes `current + 10`, with no external side effects; if CAS fails under contention, Java can **re-invoke the callback** without causing extra external business actions.

However:

~~~java
// DO NOT DO THIS:
// balance.updateAndGet(current -> {
//     paymentGateway.charge(10); // May be re-invoked on CAS retry.
//     return current + 10;
// });
~~~

**Re-running pure computations** is generally safe; re-running **payments** may not be. The same applies to any framework with retries, speculative execution, or partitioning/merging mechanisms.

**Principle:** callbacks that may be retried, skipped, or scheduled unpredictably must be scrutinized carefully before containing non-idempotent side effects.

## 36. Memoization and caching: an intentional implementation exception

A common optimization is caching function results:

~~~java
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

final class SquaresCache {
    private final Map<Integer, Integer> cache =
        new ConcurrentHashMap<>();

    int square(int value) {
        return cache.computeIfAbsent(
            value,
            key -> key * key
        );
    }
}
~~~

`square` **mutates an internal cache**, so under a strict execution-state view, the implementation has a caching effect. However, if:

- The internal calculation function has deterministic outputs.
- The cache never leaks externally or alters result meaning.
- No business errors or effects are introduced by caching.
- Callers observe only computed values, not timing or memory.

then **return values** can correspond to a pure mathematical function. This is the idea of **hiding implementation effects** beneath an abstraction.

Risks to verify:

- Unbounded caches cause memory retention.
- Caching functions that depend on clocks or mutable config yields stale data.
- `computeIfAbsent` has API-specific constraints on callbacks, reentrancy, and concurrent computation.
- Placing logging or I/O in the mapping function complicates reasoning about effect counts.

**Never claim every cache is «pure».** Distinguish API-observed values from internal state, resource cost, and concurrency behavior.

## 37. Mapping side effects before refactoring

When encountering a large function doing everything, classify **every observable action**, not just `println` calls:

~~~text
handleOrder(request)
  ├─ read system time                 [READ ENVIRONMENT]
  ├─ read customer info from DB       [READ I/O]
  ├─ compute limit & check rules      [PURE CANDIDATE]
  ├─ update order state in cache      [SHARED MUTATION]
  ├─ write result to DB               [WRITE I/O]
  ├─ send confirmation email          [EXTERNAL EFFECT]
  ├─ record metrics                   [OBSERVABILITY EFFECT]
  └─ may throw timeout                [FAILURE PATH]
~~~

An effect inventory should answer:

| Question | Example answer |
|---|---|
| Does the effect run **before or after** the decision? | Write DB after validation |
| Which operations **can fail**? | DB read, sending email |
| Which operations can be **retried**? | Sending email per retry policy |
| Which operations need **idempotency**? | Charging by order ID |
| Which state is **shared**? | Cross-request cache |
| Does any data need a **snapshot**? | Tax rate at decision time |
| Do exceptions preserve **cause**? | Timeout vs. not found |
| Which resources need **closing**? | File streams, JDBC connections |

Only with this map can pure transformations be separated cleanly from side-effect protocols without accidentally altering business behavior.

## 38. Process for refactoring an effectful function into a pure core

Look at a function that both reads state and decides:

~~~java
// Anti-pattern of hidden dependencies and effects:
// static void process() {
//     Order order = database.readOrder();
//     if (LocalDate.now().getDayOfMonth() == 1) {
//         order.setDiscount(10);
//     }
//     database.save(order);
// }
~~~

A refactoring workflow may consist of:

1. **Identify logic inputs:** order state, date, promotion policy.
2. **Capture dependencies in the shell:** read DB and clock once per contract.
3. **Represent inputs as stable values:** records or immutable snapshots.
4. **Extract the decision function:** accept values, return a new version or intended commands.
5. **Define error types:** missing data, validation, business, infrastructure.
6. **Execute effects in the shell:** save to DB, publish events, log after appropriate steps.
7. **Define order and retries:** especially with multiple external effects.
8. **Test the core with synthetic inputs**; test the shell with fakes and integration tests.

### A simple core version

~~~java
import java.time.LocalDate;

record OrderState(String id, long cents) {}

record OrderPolicy(int firstDayDiscountPercent) {
    OrderPolicy {
        if (firstDayDiscountPercent < 0
                || firstDayDiscountPercent > 100) {
            throw new IllegalArgumentException("invalid discount");
        }
    }
}

static long discountCents(
    long cents,
    LocalDate date,
    OrderPolicy policy
) {
    if (cents < 0) {
        throw new IllegalArgumentException("negative amount");
    }
    int percent = date.getDayOfMonth() == 1
        ? policy.firstDayDiscountPercent()
        : 0;
    return Math.multiplyExact(cents, percent) / 100;
}

static OrderState applyDiscount(
    OrderState order,
    LocalDate date,
    OrderPolicy policy
) {
    long discount = discountCents(order.cents(), date, policy);
    return new OrderState(
        order.id(),
        Math.subtractExact(order.cents(), discount)
    );
}
~~~

There is no database, clock, or global state inside `applyDiscount`. **The arithmetic domain and validation** still must be defined: multiplication can overflow; if the system must handle all `long` values without throwing, `BigInteger`/`BigDecimal` or `Result` can be used.

For the same valid inputs and defined arithmetic environment, the decision function produces the same `OrderState`.

## 39. Testing side effects must also check what did NOT happen

For cores claimed to be pure, tests should not examine only the return value:

~~~java
import java.util.ArrayList;
import java.util.List;

static void verifySortedCopy() {
    List<Integer> original = new ArrayList<>(List.of(3, 1, 2));
    List<Integer> before = new ArrayList<>(original);

    List<Integer> sorted = original.stream()
        .sorted()
        .toList();

    assert sorted.equals(List.of(1, 2, 3));
    assert original.equals(before); // Input was not mutated.
}
~~~

For a **command-emitting shell**, also verify **commands that must NOT be sent**:

~~~java
static void verifyNoEmailForUnapproved() {
    List<Order> source = List.of(
        new Order("O-2", "b@example.com", false)
    );

    List<EmailCommand> planned = planNotifications(source);

    assert planned.isEmpty();
}
~~~

If tests check only successful-send cases, a bug sending emails for **unapproved orders** might go unnoticed.

### Property-based testing for pure cores

For `discountCents` over the non-overflowing domain:

\[
0 \leq discount(cents, date, policy) \leq cents
\]

for `cents >= 0` and `0 <= percent <= 100`.

Generators should produce first-of-month/end-of-month dates, `percent=0`, `percent=100`, zero amounts, and cases safely near overflow limits. If testing the **entire `long` range**, add an overflow contract or switch numeric types.

Checking **that inputs are not mutated** can also become a property for appropriate immutable structures or snapshots.

## 40. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| «No println means the function is pure» | It can still mutate inputs, read global state, or call DB |
| «A function returning the same value twice is pure» | It can still send emails or increment a counter on each call |
| «All mutation violates functional programming» | **Encapsulated local** mutation can be unobservable |
| «Record means deeply immutable object» | Lists/arrays/elements inside can still be mutable |
| «Not mutating state guarantees purity» | Reading clock, random, files, or global config is also a hidden dependency |
| «Lambdas and Streams are all pure» | Callbacks can perform I/O, mutate aliases, or throw |
| «map will call every callback exactly once» | Lazy pipelines and terminal optimizations can skip callbacks |
| «parallelStream automatically synchronizes ArrayList» | Sharing mutable results causes data races |
| «Exceptions are identical to writing files» | Exceptions are control effects; deterministic error cases exist |
| «Throwing an exception proves non-determinism» | Exceptions can be deterministic error results |
| «If it throws, everything must be rewritten to Result» | Pick the model by contract and architectural layer |
| «Optional.empty means every kind of error» | Optional only represents absence of a value |
| «Catching Exception and returning a default is stable» | It can mask timeouts, permissions, bugs, and lose meaning |
| «Result.flatMap collects all errors» | It usually stops at the first error; accumulation needs a different design |
| «In-memory transactions roll back external I/O» | Payments, emails, and I/O require separate mechanisms |
| «Retrying callbacks with side effects is safe» | Can cause duplicate sends/writes when callbacks re-run |
| «Caching makes a function absolutely pure» | Caches hold state and have retention and concurrency contracts |
| «Pure means runs faster» | Purity helps reasoning and optimization, without guaranteeing speed |

## 41. Applied exercises

**Exercise 1 — Identifying side effects.** Function `f(x)` returns `2*x` and increments `static calls`. Is it pure, even though `f(10)` always returns `20`? Explain using substitution.

**Exercise 2 — Input mutation.** Given `List<Integer> input`, a function calls `input.sort(...)` and returns the sum. What is the side effect? Write a version that only computes the sum without mutating input.

**Exercise 3 — Aliasing.** `first` and `second` point to the same `ArrayList`. Why does `second.add("X")` alter what is observed via `first`?

**Exercise 4 — Local mutation.** A function allocates a new `ArrayList`, appends elements, and returns `List.copyOf(builder)`. Under what conditions is the call treated as a pure transformation?

**Exercise 5 — Shallow immutability.** Does `record Profile(List<StringBuilder> names)` make code completely safe against mutation? Which layers need protection?

**Exercise 6 — Hidden dependency.** Function `discount(price)` reads a global variable `discountPercent`. Refactor the signature for easier reasoning and testing.

**Exercise 7 — Clock.** Why does `LocalDate.now()` differ from `isPromotionDay(LocalDate date)` in expression substitutability? How does `Clock.fixed` assist testing?

**Exercise 8 — Randomness.** For a function generating random tickets, distinguish `new Random().nextInt()` from a function taking a seed and returning `(ticket,nextSeed)`.

**Exercise 9 — Console.** Why can `squareAndPrint(4)` not be freely replaced with `16` if console behavior is part of the contract? Split into two functions.

**Exercise 10 — Read/Write I/O.** How do writing and reading a file affect purity through two different mechanisms? Why does reading a path depend on more than the path string?

**Exercise 11 — Logging.** Should business audits be recorded in `Stream.peek` followed by `count()`? State the risks.

**Exercise 12 — Parallel Stream.** Why is `parallelStream().forEach(result::add)` unsafe with `ArrayList`? Replace it with a way returning a list in encounter order.

**Exercise 13 — Exceptions.** Compare `divide(10,2)` and `divide(10,0)`. Why does one fail to return a normal `int`? Is this the same as an I/O side effect?

**Exercise 14 — Total function.** Write the signature of `safeDivide` accepting every `int` pair and returning a clear error when the denominator is 0; add a policy for `Integer.MIN_VALUE / -1`.

**Exercise 15 — Checked exceptions.** Why does `paths.stream().map(Files::readString)` fail to compile with standard `Function<Path,String>`? State two ways to handle it.

**Exercise 16 — Optional vs. Result.** Classify three cases: no avatar image; blocked account; database timeout. When do you use `Optional`, and when do you need a named error?

**Exercise 17 — Result.flatMap.** If a division returns `Err(ZERO_DENOMINATOR)`, does the next function in `flatMap` execute? What happens to the error?

**Exercise 18 — Resources.** Why is `Files.lines(path).count()` insufficient to ensure the file is closed properly? Write an appropriate lifecycle-management wrapper.

**Exercise 19 — Functional core.** In a workflow sending email after order approval, which part should be pure functions and which part the shell? How do you test without sending real emails?

**Exercise 20 — Partial failure.** Payment succeeds yet sending email fails. Why does throwing an exception from the function fail to refund the payment? Name compensating mechanisms.

**Exercise 21 — CAS retry.** Why is placing `gateway.charge()` inside `AtomicReference.updateAndGet(...)` dangerous when multiple threads update concurrently?

**Exercise 22 — Caching.** Why can caching a pure function's results preserve observed values while still requiring attention to memory, mapping-function side effects, and concurrency?

**Exercise 23 — Validation.** A form has three invalid fields and must display all three errors. Why is a standard `Result.flatMap` chain insufficient to collect all messages?

**Exercise 24 — Synthesis.** For an order-handling function that reads DB, calculates discount, sends HTTP, and writes logs, build a classification table for each step and a refactoring plan.

### Suggested answers

1. Not pure under the full observation contract: call count modifies `calls`. Replacing two calls with constant `20` loses the increments.
2. Reordering the caller's list is a side effect. Use `input.stream().mapToLong(Integer::longValue).sum()` to compute without mutating the source, assuming stable inputs.
3. Both variables are aliases to the same object; `add` mutates contents readable through both references.
4. The builder must be newly created and never escape; input must be stable and callbacks pure; output must protect necessary state, with no I/O or mutable global state.
5. No. The record field is final yet the list/`StringBuilder` is mutable. Snapshot the list and convert each element to `String` or an immutable value object.
6. `discount(price, discountPercent)` with explicit validation, or accept an immutable `DiscountPolicy`.
7. `now()` reads the clock/timezone, depending on the environment; a function taking `LocalDate` decides from inputs. `Clock.fixed` controls the clock in shell/tests without turning system-clock reads into a pure core.
8. A generator without an explicit seed depends on internal/clock state; a function taking a seed and returning the next seed makes state transitions explicit in the return type and replayable.
9. Replacing with `16` drops console output. Separate `square(4)` for computation and `printResult(16)` at the boundary.
10. Writing alters the environment; reading depends on environment state and can fail. A fixed `Path` does not guarantee immutable file contents.
11. No. `peek` can be skipped or invoked an unexpected number of times due to laziness/short-circuiting/optimizations; auditing must be an explicit step with its own contract.
12. Multiple threads calling `add` on `ArrayList` cause races. Use `parallelStream().map(f).toList()` with pure callbacks.
13. Dividing by 0 throws `ArithmeticException`, diverting control flow instead of returning an `int`. This is an error/control effect, not I/O or state mutation by itself.
14. `Result<Integer,DivideError> divideExact(int a,int b)` with `ZERO_DENOMINATOR` and optionally `OVERFLOW` for `MIN_VALUE/-1` per desired contract.
15. `Function.apply` does not declare checked `IOException`. Handle I/O in the shell or use a custom functional interface with `throws` / typed-error `Result`.
16. Missing avatar can be `Optional.empty()`. Blocked account needs a named business error; timeout needs an exception or infrastructure error `Result` so callers know.
17. The next step is not called. `flatMap` preserves `Err(ZERO_DENOMINATOR)` per the defined `Result` type.
18. Terminal operations do not close I/O sources. Use `try (Stream<String> lines = Files.lines(path)) { ... }`.
19. Core returns `List<EmailCommand>` from immutable order state. Shell calls the real gateway and manages retries/errors. Test core with values and shell with a recording fake.
20. Exceptions do not undo committed external side effects. Use a transaction where a single boundary allows, or outbox/saga/compensation and idempotency across multiple systems.
21. CAS callbacks can re-execute under contention; payments could be sent multiple times even though only one RAM update succeeds.
22. Caching leaves mathematical outputs unchanged when keys/values are stable, yet consumes memory and has concurrency/eviction, retry/reentrancy, and callback-purity requirements to check.
23. Standard `flatMap` halts on the first error and does not combine three independent errors; use `Validation` or an error-accumulating algorithm.
24. DB reads/HTTP/logging are effects; discount calculation can be a pure core once dependencies become parameters. Separate reading, command calculation, and execution; define error policies, ordering, and corresponding tests.

## 42. Checklist for evaluating side effects in a Java function

1. **Inputs:** Does the function mutate parameters or objects reachable from parameters?
2. **Aliases:** Does external code still hold a mutable reference?
3. **Local state:** Is mutation confined to a local builder or does it escape?
4. **Output:** Does it return an internal mutable object reused on subsequent calls?
5. **Immutability:** Are records, lists, arrays, and nested elements protected at the right depth?
6. **Dependencies:** Does it read mutable `static` fields, changing config, or environment state?
7. **Clock/random:** Can time or seed be moved into pure parameters?
8. **I/O:** Does it read/write files, HTTP, databases, console, or logs?
9. **Effect boundaries:** Can pure data/decisions be separated from effect execution?
10. **Lazy/Stream:** Are side-effecting callbacks assumed to execute a fixed number of times?
11. **Parallel:** Is there shared state, data races, or unguaranteed effect ordering?
12. **Exceptions:** Are deterministic errors, precondition violations, business errors, and infrastructure failures distinguished?
13. **Totality:** On which domain must the function be total, and does the return type describe failures?
14. **Optional/Result:** Is information lost by turning every error into `Optional.empty()` or a default?
15. **Checked exceptions:** Is checked I/O forced into `Function` without designing an error channel?
16. **Resources:** Do files/Streams/connections have clear owners and `close` handling?
17. **Retries:** Can a callback re-run and repeat effects? Is idempotency present where needed?
18. **Transactions:** If an effect fails partway through, how are prior changes handled?
19. **Testing:** Are return values, input non-mutation, and effects occurring/not occurring all tested?
20. **Design:** Which parts genuinely need effects, and which only need to compute and return data?

**Summary:** In Java, side effects are not merely «printing to the screen». They also appear through mutating caller data, aliasing shared state, I/O, logging, hidden dependencies such as clock/randomness, and exception control flow. **Pure functions** make computations easier to substitute, compose, test, and parallelize safely; yet **a pure core does not eliminate the need for I/O, resource management, and real-world errors**. Keep **local mutation encapsulated**, pass dependencies as input data, represent failure reasons when callers need them, and place unavoidable effects inside an **imperative shell with clear contracts**. In doing so, functional style does not deny a world with side effects—it helps control that world in a way we can reason about.
