# Contracts for Using Return Values and Closing Resources

A Java method can execute successfully and the program can still be wrong because **the caller ignores the return value**. For example, `String.trim()` does not modify the original string, but instead returns a new `String`; if the result is discarded, the intended normalization does not take place. Conversely, a method may return an `InputStream` or `Stream<Path>` that the caller must **close at the right time**. Without knowing which side owns the resource, a static analyzer struggles to distinguish a resource leak from a valid ownership handoff.

These are two key kinds of **API usage contracts** in the **Contracts and Annotations** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module. This lesson explains the meaning of **must-use return values**, **must-close resources**, **resource ownership**, how to express contracts via annotations/Javadoc, and how static analyzers reason across control flow, data flow, the heap, and interprocedural calls to detect defects. This knowledge also helps read warnings, identify false positives, and integrate checks into the IDE, build, and CI.

## Learning objectives

After completing this lesson, you will be able to:

1. Distinguish **return values that must be inspected/used** from **return values that can be intentionally ignored**.
2. Understand the role of annotations such as `@CheckReturnValue`, `@CanIgnoreReturnValue`, and `@MustBeClosed` in certain Java tool ecosystems; distinguish annotations from automatic language guarantees.
3. Write APIs that make clear **who owns** an `AutoCloseable` object and where the resource must be closed.
4. Analyze normal and exceptional paths of `try-with-resources`, `return`, `throw`, `catch`, and `finally`.
5. Use the state model `OPEN`, `CLOSED`, `TRANSFERRED`, `UNKNOWN` to explain leak and use-after-close warnings, including under aliasing.
6. Classify warnings caused by wrong contracts, missing method summaries, missing classpath, unrecognized annotations, or overly conservative analysis.

## 1. What is a contract, and how does it differ from Java types?

A **method contract** describes conditions and obligations between the **caller** and the **callee** (the invoked method):

- **Precondition**: what must the input data satisfy? For example, a parameter must not be null.
- **Postcondition**: if the method completes normally, what does it guarantee about the return value and state?
- **Side effects**: does the method write fields, mutate the heap, open/close resources, or emit events?
- **Caller obligation**: must the caller read/check the result, handle errors, or close a resource?
- **Ownership**: which party is permitted, obligated, or committed to manage a resource's lifecycle?

The signature `String normalize(String s)` only states that the method takes a string and returns a string; it **does not by itself state** that the result must be used. Likewise, `InputStream open(Path p)` only states the return type; it is insufficient to establish whether the caller or another framework is responsible for closing the stream.

### 1.1. Three layers of expressing contracts

| Layer | Example | Utility and limitations |
|---|---|---|
| **Java types / API** | `String`, `boolean`, `AutoCloseable`, `throws IOException` | Expresses type structure and certain checked exceptions; does not force callers to use returns, nor fully specify ownership |
| **Javadoc and conventions** | "Caller must close returned stream", "Do not ignore returned boolean" | Helps human readers; tools apply it only if specifically supported |
| **Annotations, rules, method summaries** | `@CheckReturnValue`, `@MustBeClosed`, "closes parameter" models | Gives static analyzers machine-readable data; effectiveness depends on tool, version, and configuration |

**Do not treat an annotation as an executable statement.** Many static checking annotations are only metadata in source or class files; the JVM does not automatically throw an exception if a caller discards a return value, and the annotation itself does not call `close()` for you. A tool or compiler plugin that **actually understands** that contract is required.

## 2. Why can ignoring a return value be a bug?

In Java, calling a value-returning method as an **expression statement** can be syntactically valid even when the value is discarded:

```java
String original = "  hello  ";
original.trim();              // New result is discarded.
System.out.println(original); // Still "  hello  ".
```

Closer to the intent is:

```java
String original = "  hello  ";
String normalized = original.trim();
System.out.println(normalized); // "hello"
```

`String` is immutable: `trim()` returns a string (sometimes the same object if no change is needed), rather than **modifying the contents** of the existing string. Discarding the result leaves the `original` variable unaffected by the intended normalization.

### 2.1. APIs with similar risks

| API or type | Key fact | Common mistake |
|---|---|---|
| `String.trim()`, `strip()`, `replace(...)` | Returns a string value; does not mutate the `String` object | `text.trim();` then using the old `text` |
| `BigDecimal.add(...)` | Returns another `BigDecimal`; receiver is immutable | `total.add(amount);` assuming `total` increased |
| `Optional.map(...)`, `filter(...)` | Returns an `Optional` representing the transformation | Calling while discarding result, continuing to use prior `Optional` |
| `Stream.filter(...)`, `map(...)` | Returns a new, typically lazy stream/pipeline | Never keeping/running a terminal operation and thinking data was processed |
| `CompletableFuture.thenApply(...)` | Returns a future representing the new processing stage | Dropping the handle may lose visibility into stage completion or errors |
| `boolean validate(...)` | Value may encode success/failure | Calling to "check" without using the result |

These examples do not mean **every result of every one of these APIs must be used in every situation**. For example, a `CompletableFuture` pipeline might be started for side effects while the caller intentionally does not keep the new stage; however, error observation and lifecycle policies must be clear. Static analysis relies on **the specific API's contract**, not merely the return type.

### 2.2. Cases where discarding the result can be valid

```java
java.util.Set<String> names = new java.util.HashSet<>();

names.add("alpha");           // add returns boolean: whether newly added.
names.add("beta");            // Can be ignored if only ensuring presence.
```

`Set.add` has a `boolean` return type, yet many operations only care about **the side effect of adding the element**, not whether it already existed. A mechanical rule saying "every non-void method return must be used" would cause massive false positives.

Similarly, some APIs return the previous value for convenience while the caller only wants the collection mutation effect. Therefore, the **must-use-result** contract is a choice based on **API semantics**, and cannot be deduced solely from a non-`void` return type.

## 3. `@CheckReturnValue` and `@CanIgnoreReturnValue`

Some Java ecosystems, including **Error Prone**, use annotations to mark that callers should be checked when discarding a return value. The example below uses annotation names from `com.google.errorprone.annotations`; **these are not default Java SE annotations**, so compiling requires adding the corresponding dependency, and producing warnings requires enabling an analyzer/rule that recognizes them.

```java
import com.google.errorprone.annotations.CheckReturnValue;
import com.google.errorprone.annotations.CanIgnoreReturnValue;

final class Rules {
    private Rules() {}

    @CheckReturnValue
    static boolean isValid(String token) {
        return token != null && !token.isBlank();
    }

    @CanIgnoreReturnValue
    static boolean record(java.util.Set<String> seen, String token) {
        return seen.add(token);
    }

    static void demo(java.util.Set<String> seen, String token) {
        isValid(token);        // Should warn: validation result discarded.
        record(seen, token);  // Under this contract, side effect alone may suffice.
    }
}
```

### 3.1. Exact meaning

- `@CheckReturnValue`: the method (or applicable scope supported by the tool) has **a contract that ignoring the return may be a bug**, and the corresponding rule may warn at call sites.
- `@CanIgnoreReturnValue`: in ecosystems supporting it, the marked method **allows callers to ignore the return**; often useful when an API has a primary side effect and the return value only supplies supplementary info.
- Both are **contract annotations** and do not change how Java executes the method.
- Whether annotations sit on **methods, classes, or packages**, and how higher-level contracts are inherited or overridden, are **specific rules of the toolset and version**. Do not assume compatibility across all libraries just because annotation names match.

### 3.2. Fixing the call according to intent

If the boolean is a required check result, the caller must **use it to make a decision**:

```java
static void requireValid(String token) {
    if (!Rules.isValid(token)) {
        throw new IllegalArgumentException("Invalid token");
    }

    // Continue processing with data verified under isValid's contract.
}
```

Simply writing `boolean ignored = Rules.isValid(token);` to bypass the rule without using `ignored` **does not fix the design bug** if the result was meant to gate further processing.

If `isValid` returns optional informational data, **do not use `@CheckReturnValue`**; fix the contract or place `@CanIgnoreReturnValue` where the tool supports it and the API truly permits it. Do not add suppressions without establishing the caller's intent.

### 3.3. When the API is an immutable type

Example:

```java
static java.math.BigDecimal addFee(
        java.math.BigDecimal subtotal,
        java.math.BigDecimal fee) {

    subtotal.add(fee);           // Result of addition discarded.
    return subtotal;             // Returns the original amount.
}
```

Appropriate fix:

```java
static java.math.BigDecimal addFee(
        java.math.BigDecimal subtotal,
        java.math.BigDecimal fee) {

    return subtotal.add(fee);
}
```

With immutable APIs, **checking use of the return value** matters more than "was the method called?" An analyzer that understands immutability and library contracts can emit warnings even when code has no custom annotations.

## 4. Return-value usage contracts and logic/security bugs

A security check can be neutralized when **the caller does not use the result**:

```java
final class AccessRules {
    static boolean canViewDocument(String userRole) {
        return "READER".equals(userRole)
                || "ADMIN".equals(userRole);
    }

    static void unsafe(String role) {
        canViewDocument(role);  // Asked but did not check the result.
        displaySensitiveDocument();
    }

    static void safer(String role) {
        if (!canViewDocument(role)) {
            throw new SecurityException("Access denied");
        }
        displaySensitiveDocument();
    }

    static void displaySensitiveDocument() {
        // Action assumed to be protected by the rule above.
    }
}
```

In the example, `unsafe` **always** proceeds to call `displaySensitiveDocument()` when `canViewDocument` completes normally, whether it returns `true` or `false`.

Adding `@CheckReturnValue` to `canViewDocument` can help catch this misuse, yet **an annotation does not replace server-side authorization or prove every caller checked properly**. When security rules are critical, tests, access-control reviews, and conservative failure policies (*fail closed*) are needed.

### 4.1. Merely "using the result" is not enough semantically

```java
boolean allowed = AccessRules.canViewDocument(role);
auditLog(allowed);
AccessRules.displaySensitiveDocument();
```

The caller **read** the result, yet still failed to use it to block the sensitive operation. A rule checking only "was the result completely discarded?" might not warn. This is a limitation of **must-use-return analysis**: it checks a specific usage pattern, **not that the business contract was properly enforced**.

Stronger checks can include taint/policy analysis, threat-model-driven code review, or API designs returning a capability rather than a boolean that callers can forget to check.

## 5. Resource ownership is a separate contract

Beyond using return values, an API may return **resources that must be released**. Objects such as input/output streams, file channels, database connections, sockets, or certain stream types can hold OS resources, connections, or state outside the JVM.

In Java, `AutoCloseable` defines:

```java
public interface AutoCloseable {
    void close() throws Exception;
}
```

This is the conceptual signature of the standard interface; implementing classes may declare narrower exception types. `AutoCloseable` **does not itself state who is responsible for calling `close()`**. That information must come from the API contract.

### 5.1. Three common ownership roles

| Role | Rights / obligations | Example |
|---|---|---|
| **Owner** | Responsible for ending lifecycle or validly transferring ownership | Caller receives a new `InputStream` from a factory documented as owned |
| **Borrower** | Uses temporarily; normally must not close since it does not own it | Method reads from a stream managed by the caller |
| **Receiver of ownership transfer** | Receives responsibility from the previous owner under a transfer contract | Wrapper object owns the delegate and closes the delegate when the wrapper closes |

**"Holding a reference to a resource" does not mean "owning it."** A method might take an `InputStream` parameter to read a few bytes and return; closing the stream without agreement could break the caller's behavior.

### 5.2. Responsibility orientation table

| API | Sensible contract | Handling example |
|---|---|---|
| `openFile(path)` creates new stream, returns to caller | **Caller owns** the returned stream | Caller uses `try-with-resources` |
| `readHeader(InputStream in)` borrows stream | **Caller retains ownership** | Callee does not close it |
| `consumeAndClose(InputStream in)` takes ownership | **Callee is responsible for closing** | Clear contract via name, Javadoc/annotation |
| `wrap(InputStream in)` creates wrapper | Must specify whether wrapper owns delegate | Avoid closing delegate too early or double-closing |
| API returns framework-managed object | **Framework** may retain ownership | Do not close if contract says it is borrowed |

These rows are **design patterns**; actual contracts vary by API. One must not assume every method named `getConnection()` or `open()` transfers ownership under one universal rule.

## 6. `try-with-resources`: expressing resource lifecycles in Java

Java provides the `try-with-resources` statement to automatically invoke `close()` on resources declared in its header after the `try` block finishes, even when the body executes `return` or throws an exception.

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

final class ReaderExample {
    static int firstByte(Path file) throws IOException {
        try (InputStream in = Files.newInputStream(file)) {
            return in.read();
        }
    }
}
```

When `Files.newInputStream(file)` succeeds and creates an `InputStream`, the `try` header schedules closing `in` after the block. If `read()` throws `IOException`, Java still runs the close operation upon exiting `try`.

### 6.1. Key control-flow paths

```text
        [open: newInputStream(file)]
                     |
                 succeeded?
                  /      \
                yes      open error
                 |          |
            [try body]   [exception]
             /   |   \
          normal return throw
             \   |   /
               [close]
               /     \
          closed ok  close throws exception
               \     /
                [exit]
```

This diagram is simplified: the exact **exception thrown outward** depends on the `try` body and errors from `close()`. If **resource creation itself** throws an exception before returning a resource, that declaration is not yet registered for closing; resources declared **earlier in the same header** are still closed according to Java rules.

### 6.2. Multiple resources and closing order

```java
try (
    InputStream first = Files.newInputStream(firstPath);
    InputStream second = Files.newInputStream(secondPath)
) {
    // Use both streams.
}
```

If both are created successfully, resources are closed in **reverse order**: `second` first, then `first`. If creating `second` fails, the already created `first` is still closed.

If the `try` body throws an exception and `close()` also throws, Java keeps the exception from the `try` body as the primary exception and can attach the close exception as a **suppressed exception**. Therefore, when investigating failures, inspect `Throwable.getSuppressed()`, not only the main stack trace.

### 6.3. Difference from manual `try`/`finally`

```java
InputStream in = Files.newInputStream(file);
try {
    return in.read();
} finally {
    in.close();
}
```

This pattern can close the resource along many paths after `in` is created, yet care is needed regarding **exceptions from `close()`**, code before entering `try`, nested resources, and masking the original exception. `try-with-resources` is generally easier to verify because closing semantics are defined directly by Java.

**Not every object needs closing:** `String`, `BigDecimal`, or a regular `List` are not resources requiring `close()`. Conversely, an object may implement `AutoCloseable` while ownership belongs elsewhere; using `try-with-resources` on a borrowed reference can be wrong.

## 7. `@MustBeClosed` and "must close return value"

In some tools, the contract **"caller must close the returned resource"** can be written with an annotation. For instance, the annotation library used by Error Prone provides `@MustBeClosed`. This is **not a standard Java SE annotation**, and its effect depends on the configured rule/checker.

```java
import com.google.errorprone.annotations.MustBeClosed;

import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

final class OwnedStreamFactory {
    private OwnedStreamFactory() {}

    @MustBeClosed
    static InputStream open(Path path) throws IOException {
        return Files.newInputStream(path);
    }

    static int read(Path path) throws IOException {
        try (InputStream in = open(path)) {
            return in.read();
        }
    }
}
```

This example requires the annotation dependency and a supporting tool if you want **warnings generated**. The `@MustBeClosed` contract describes an obligation **to close the return value**. It differs from `@CheckReturnValue`:

- `@CheckReturnValue`: the result must **be used/not ignored** per the rule.
- `@MustBeClosed`: the **returned** resource must **be closed or validly transfer ownership** per the rule.
- A call can violate **both concepts**, yet merely using the return **does not prove** the resource is closed; storing it in a variable does not fulfill the obligation either.
- Other annotations or checkers may express ownership with different names such as `@Owning`, `@NotOwning`, must-call contracts, or method summaries. **Names, scope, and checking behavior are not uniform across ecosystems.**

### 7.1. Common misuse patterns

```java
static void wrong(Path path) throws IOException {
    OwnedStreamFactory.open(path); // Resource opened but never managed.
}

static int alsoWrong(Path path) throws IOException {
    InputStream in = OwnedStreamFactory.open(path);
    return in.read();              // No valid close/transfer.
}
```

These are two patterns risking a **resource leak**:

1. **Ignoring the return completely**: no handle kept to close.
2. **Using the return without closing**: reading data does not release the resource.

An accurate checker must check whether the resource is closed via `finally`, `try-with-resources`, an owning wrapper, or whether ownership is **handed off to the caller** via `return`. A tool that only syntactically checks "is `close()` present?" may falsely warn when ownership actually transferred.

### 7.2. Ownership transfer via return

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

final class TransferExample {
    static InputStream openOwned(Path path) throws IOException {
        // Javadoc contract: caller is responsible for closing returned stream.
        return Files.newInputStream(path);
    }

    static int use(Path path) throws IOException {
        try (InputStream in = openOwned(path)) {
            return in.read();
        }
    }
}
```

`openOwned` does not close the stream before returning because **it is transferring ownership**. If closed inside the factory:

```java
static InputStream brokenFactory(Path path) throws IOException {
    try (InputStream in = Files.newInputStream(path)) {
        return in; // Stream will be closed before caller uses it.
    }
}
```

then the caller receives a reference to an object on which `close()` has already been called. Behavior when using after close depends on the stream type, yet this factory violates the contract of returning an **open** resource.

**Valid handoff** and **leak** differ in responsibility after `return`: the analyzer must know whether the caller takes new ownership, rather than forcing every factory to close before exiting the method.

## 8. Close the right resource, not just one variable

Ownership typically attaches to **the actual object**, not rigidly to a variable name.

```java
static void closeThroughAlias(java.io.InputStream in)
        throws java.io.IOException {
    java.io.InputStream alias = in;
    alias.close();
}
```

`alias` and `in` point to the same resource if `in` is non-null. Calling `alias.close()` affects **the shared object**. However, this method should only be considered ownership-valid if **the caller transferred closing rights** to it. If `in` is a borrowed resource, calling `close()` can break the contract.

### 8.1. Resource state through aliases

```text
    variable a ───┐
                  ├──> Resource H1 [OPEN]
    variable b ───┘

    b.close();

    variable a ───┐
                  ├──> Resource H1 [CLOSED]
    variable b ───┘
```

A heap/alias analysis must connect `pointsTo(a)` and `pointsTo(b)` to H1. If it tracks only variable `b`, the analyzer may falsely report that H1 is still open when reading from `a`. Conversely, if it merges two distinct resources into the same abstract object, it may mistakenly conclude the second resource was already closed.

### 8.2. Wrappers closing delegates

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

static String firstLine(Path path) throws IOException {
    try (BufferedReader reader =
            Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
        return reader.readLine();
    }
}
```

`BufferedReader` is the resource managed in `try-with-resources`; `Files.newBufferedReader` creates and returns the reader object to the caller, and the reader is responsible for managing the underlying I/O resource under the API contract. With developer-written wrappers, one must verify explicitly **whether the wrapper's `close()` closes the delegate or not**.

Do not assume that because two classes hold references to a resource, calling `close()` on either closes the entire chain; inspect the **implementation/summary**.

### 8.3. Double close and use-after-close

`AutoCloseable.close()` does not require all implementations to be **idempotent**; many standard `Closeable` implementations are designed to tolerate repeated `close` calls, but this must not be generalized to all resource types.

`double close` and `use after close` warnings can matter greatly for transactions, sessions, locks, network connections, or strictly lifecycled resources. A checker must know **whether it is the same resource or two different resources** and **along which path `close` occurs** before concluding.

## 9. Contracts with borrowed and owned parameters

Suppose we write two stream-reading methods:

```java
import java.io.IOException;
import java.io.InputStream;

final class OwnershipApi {
    // Borrows stream. Caller retains closing responsibility.
    static int peekOne(InputStream borrowed) throws IOException {
        return borrowed.read();
    }

    // Takes ownership of stream under this API's contract.
    static int consumeAndClose(InputStream owned) throws IOException {
        try (InputStream in = owned) {
            return in.read();
        }
    }
}
```

Both methods take `InputStream`, yet their contracts differ:

- `peekOne` only **borrows** it and must not close it unless the caller's contract allows.
- `consumeAndClose` **takes responsibility for closing**; it must handle normal and exceptional paths.

If a caller passes `System.in` to `consumeAndClose` without intending to transfer ownership, it can prematurely close standard input. If a caller invokes `peekOne` and forgets to close its own stream, the callee's not closing **is not the callee's bug**.

### 9.1. Timing of ownership handoff

An ownership-transfer contract typically needs to clarify:

1. **Who is responsible before the call?**
2. **When does ownership transfer?** Immediately upon call, or only after the callee accepts and completes?
3. **If the callee throws an exception, who closes it?**
4. **If the callee retains the reference for asynchronous processing, when is it closed?**

Without these points, a checker may emit false positives, or developers may double-close, close too early, or leak the resource when an exception occurs.

For example, if an API accepts a stream for asynchronous processing and the caller immediately exits a `try-with-resources` block, the background task may encounter a closed resource. **The call can return before the work using the resource finishes**; a checker seeing only the synchronous call does not automatically understand asynchronous lifecycle contracts.

## 10. Control flow, exceptions, and closing obligations

To prove a resource is closed along **all required exit paths**, the analyzer must build a CFG, including `return`, `throw`, `catch`, `finally`, and exception edges from calls.

### 10.1. Closing at the end of the method is insufficient

```java
static String unsafeRead(java.io.BufferedReader reader)
        throws java.io.IOException {
    String line = reader.readLine();
    reader.close();
    return line;
}
```

Suppose the caller **transferred ownership** to `unsafeRead`. If `readLine()` throws `IOException`, `reader.close()` **does not execute**. Thus the resource cannot be proved closed on all exit paths.

A better pattern:

```java
static String safeRead(java.io.BufferedReader owned)
        throws java.io.IOException {
    try (java.io.BufferedReader reader = owned) {
        return reader.readLine();
    }
}
```

Here, when the resource reference is valid and `try` is entered, `close()` is called on block exit according to `try-with-resources` rules, even if `readLine()` throws `IOException`.

### 10.2. A closing branch is insufficient to prove must-close

```java
static void conditionalClose(java.io.InputStream owned, boolean doClose)
        throws java.io.IOException {
    if (doClose) {
        owned.close();
    }
}
```

If the method owns `owned`, there is a `doClose == false` path where it returns **without closing**. Therefore `MAY_OPEN_AT_EXIT` holds; `MUST_CLOSED_AT_EXIT` cannot be proved.

From this code alone **one cannot conclude the OS resource definitely leaks forever**: it depends on ownership, the API, and external management. Yet if the contract says "callee always closes the transferred resource," this path violates the contract.

### 10.3. Exceptions from opening before obtaining a handle

```java
static int openAndRead(java.nio.file.Path path)
        throws java.io.IOException {
    try (java.io.InputStream in =
            java.nio.file.Files.newInputStream(path)) {
        return in.read();
    }
}
```

If `newInputStream` throws an exception before returning an `InputStream`, variable `in` has not received a resource, and there is no obligation to close **a resource not yet successfully created** in this header. If there are multiple resources in the header, those **already successfully created prior to it** must still be closed.

This underscores that a static analyzer must distinguish **the successful allocation path** from **throwing before returning the resource**; otherwise, it may report a false leak on a path where no resource existed to close.

## 11. Static analysis model: states and paths

Resource analysis is typically a form of **typestate/data-flow analysis**: each abstract resource has a state or set of states.

| Abstract state | Typical meaning | Example transition |
|---|---|---|
| `UNACQUIRED` | No resource successfully acquired on the path under consideration | Before `open()` completes |
| `OPEN` | Resource is open and still under contractual responsibility | After `open()` succeeds |
| `CLOSED` | `close()` has completed per the model | After `close()` succeeds |
| `TRANSFERRED` | Ownership has been validly handed off | Factory `return`s an owned resource or passes it to an ownership-taking API |
| `UNKNOWN` / `MAYBE_OPEN` | Analysis lacks evidence to pick a single state | Join of two branches or callee without summary |

This is an **illustrative model**, not a built-in enum of Java or all analyzers. In practice, one may need to separate **ownership** and **lifecycle state** into two distinct dimensions: for instance, a borrowed reference pointing to an open resource, or an owner pointing to a closed resource.

### 11.1. Resource-level transitions

```text
    [UNACQUIRED]
         |
         | open() succeeds
         v
       [OPEN] ------ close() succeeds -----> [CLOSED]
         |
         | valid ownership transfer
         v
    [TRANSFERRED]

open() throws before creating resource -> no new OPEN handle.
unknown callee / join paths            -> UNKNOWN or set of states.
```

In a conservative model, if `close()` can throw or only closes under certain conditions, the checker needs **the implementation's contract** before asserting the resource is definitely released. Many APIs can perform partial cleanup and throw; that may require an abstract state broader than `CLOSED`.

### 11.2. May and must at exit points

Suppose two paths reach the end of a method:

```text
              [resource OPEN]
                   /      \
                  /        \
             [close()]   [skip]
                  |        |
               CLOSED     OPEN
                  \        /
                   [join]
                   {CLOSED, OPEN}
```

At the join:

- `MAY_OPEN_AT_EXIT`: **true**, because of the skip path.
- `MUST_CLOSED_AT_EXIT`: **false**, because not every path closes it.
- If the policy is "resources owned by the method must be closed or transferred," this is a **potential contract violation**.

A may-alias/path-insensitive analyzer can introduce spurious combinations, creating false positives. An analyzer that drops exception edges can instead yield **false negatives**. Thus, evaluating warnings requires examining **feasible execution paths**, not just the final aggregated state.

### 11.3. Return values also require data-flow tracking

For `@CheckReturnValue`, the analyzer typically looks for calls whose result **is not used per rule criteria**. For `@MustBeClosed`, it must track the returned object through:

```text
resource = open()
    |
    +--> local variable
    |       |
    |       +--> try-with-resources / close
    |
    +--> return resource -> transfers ownership to caller
    |
    +--> wrapper/resource manager -> requires ownership summary
    |
    +--> discarded / lost handle -> leak risk
```

Storing into a variable, assigning to a field, or placing into a collection **does not by itself prove** valid ownership transfer: it depends on how the API holds the resource and who commits to closing it. Interprocedural rules must understand **aliasing, points-to, and side effects** to track the right object.

## 12. Source analysis, bytecode, and contracts at library boundaries

A tool can check must-use-result on the **AST** by seeing a standalone call expression and checking annotations. A bytecode analyzer needs to understand how the returned value is consumed.

| Analysis source | Typical signals inspected | Common limitations |
|---|---|---|
| **Source AST** | Discarded call expression, annotations on method/type, `try-with-resources` | Missing type resolution, generated code, rule doesn't recognize annotation |
| **JVM bytecode** | `invoke*` returning value, instructions like `pop` discarding result, exception tables, `close()` calls | Discarding result in bytecode does not automatically prove a bug; compiler optimizations or differing IR structure |
| **CFG/IR** | Normal/exception edges, def–use, return, join, loop | Dropped edges can hide resource leaks or NPEs |
| **Call graph / summary** | Callee returns resource / closes param, side effects, dynamic dispatch | Multiple callees, missing classpath, reflection, native code |
| **Heap/alias analysis** | Resource closed via another reference, wrapper, field | Strong/weak updates and approximate aliasing can cause false positives |

### 12.1. Bytecode perspective example

For a call returning an object whose result is unused:

```java
static void ignore(String s) {
    s.trim();
}
```

The bytecode of this instance call conceptually has `invokevirtual String.trim` returning a reference, after which the value may be removed from the operand stack (e.g., via `pop`). However:

1. **Not every popped result is a bug**, because Java permits validly ignoring many return values.
2. **API contracts/knowledge** are needed to know how `trim` should be used in context.
3. If the call causes side effects, discarding the return may be completely intentional.

For resources, a bytecode analyzer may see `close()` in synthetic `finally` blocks generated by the compiler for `try-with-resources`. Merely scanning for `close()` by method name on the same local variable is not enough: **reference identity** and exceptional paths must be connected.

### 12.2. Unrecognized annotations

Suppose library A uses an annotation named `@CheckReturnValue` in a different package than library B. A rule recognizing only B's **fully qualified name** will not automatically understand A's annotation unless explicitly supported.

Adding annotations to source code does not guarantee every IDE, compiler, analyzer, and CI setup checks them identically. Verify **the exact artifact containing the annotation**, that the rule is enabled, and that the calling code is within scan scope.

## 13. False positives and false negatives when tracking contracts

### 13.1. False positive: ownership transferred, yet tool does not know

```java
static java.io.InputStream open(java.nio.file.Path path)
        throws java.io.IOException {
    return java.nio.file.Files.newInputStream(path);
}
```

If the public contract states that **the caller owns the returned stream**, the factory does not need to close it before returning. A local checker that does not recognize ownership transfer may falsely report "resource not closed in method."

Ways to improve this include adding Javadoc, tool-recognized ownership annotations, method summaries, or changing the signature to make the resource manager explicit.

### 13.2. False positive: resource closed through an alias or wrapper

```java
static void closeViaOtherName(java.io.InputStream owned)
        throws java.io.IOException {
    java.io.InputStream alsoOwned = owned;
    alsoOwned.close();
}
```

If the callee receives ownership, the resource is closed via `alsoOwned`. A rule that does not track aliases may report `owned` as still open. **Prove** that both references point to the same resource before dismissing the warning, rather than suppressing by variable name.

### 13.3. False negative: tool drops exception edges

```java
static void badOnException(java.io.InputStream owned)
        throws java.io.IOException {
    int value = owned.read(); // Can throw IOException.
    if (value >= 0) {
        owned.close();
    }
}
```

If `read()` throws an exception or returns `-1`, execution can leave the method while the resource remains open. An analyzer inspecting only normal paths, or unaware of the ownership contract, may fail to warn.

### 13.4. Discarding a return is not always a valid warning

```java
static void addMember(java.util.Set<String> set) {
    set.add("member");
}
```

If the business requirement is only "the element must be in the set," ignoring the `boolean` from `add` can be reasonable. Applying `@CheckReturnValue` across an entire helper API without distinguishing side-effecting methods creates noise. Contracts should be placed **accurately**, and exceptions like `@CanIgnoreReturnValue` verified per tool.

### 13.5. Zero warnings does not mean the contract is satisfied

A tool may:

- Not have the return/ownership rule enabled.
- Not recognize the library's annotations.
- Analyze only a partial source set or incomplete classpath.
- Time out during path, heap, or interprocedural call-graph analysis.
- Lack summaries for wrappers, DI, or native calls.
- Have suppressions or baselines hiding findings.

**0 findings does not mean 0 risk**, especially if the analysis run skipped modules, timed out, or errored. Distinguish "no violations detected within the checked scope" from "contract fully proved."

## 14. Combined example: reading a file, transforming, and returning

Consider an API that reads the first line and normalizes it:

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public final class FirstLineService {
    private FirstLineService() {}

    public static String readNormalized(Path path) throws IOException {
        try (BufferedReader reader =
                Files.newBufferedReader(path, StandardCharsets.UTF_8)) {

            String line = reader.readLine();
            if (line == null) {
                return "";
            }
            return line.strip();
        }
    }
}
```

This snippet has two distinct contracts:

1. **Using the return value:** `line.strip()` returns the normalized string and **returns it outward**. Changing it to `line.strip(); return line;` would make the program return the unnormalized string.
2. **Closing the resource:** the `BufferedReader` created by `Files.newBufferedReader` is in `try-with-resources`, so it is closed on exit from `try` along both normal and appropriate exception paths.

### 14.1. Four common bugs when modifying the example

**Bug A — Discarding the transformation result**

```java
String line = reader.readLine();
if (line == null) return "";
line.strip();     // Result discarded.
return line;      // May still contain whitespace.
```

**Bug B — Not closing on all paths**

```java
BufferedReader reader = Files.newBufferedReader(path);
String line = reader.readLine(); // If this throws, close below won't run.
reader.close();
return line;
```

**Bug C — Closing before the caller uses it**

```java
static BufferedReader openBroken(Path path) throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(path)) {
        return reader; // Returns reference to reader closed upon exiting try.
    }
}
```

**Bug D — Closing a borrowed resource without a contract**

```java
static String readBorrowed(BufferedReader reader) throws IOException {
    try (BufferedReader same = reader) {
        return same.readLine();
    }
}
```

Snippet D **closes a reader passed in by the caller**; whether that is right or wrong depends on whether the caller transferred ownership. If the API says "borrowed," this violates the contract even though there is no leak. If the API says "takes ownership," `try-with-resources` is appropriate.

## 15. Organizing checks in the IDE, build, and CI

### 15.1. Appropriate checking layers

| Where it runs | What to verify | Benefit |
|---|---|---|
| **IDE inspection** | Does the plugin recognize current annotations, rules, and classpath? | Early feedback when dropping results or forgetting close |
| **Compiler plugin / build** | Task integrated into Gradle/Maven, rules enabled on right source sets | Ensures warnings surface during the build |
| **Bytecode analyzer** | Which `.class`/`.jar` artifacts are scanned; are dependencies and exception handlers included? | Analyzes compiled code and actual dependencies |
| **CI quality gate** | Scope, timeouts, analysis errors, report provenance, severity | Rejects empty results from incomplete scans |

Note that there is no rule saying "every Java static analyzer understands `@MustBeClosed`." Configuration depends on **tool/version**, annotation package, compiler setup, and enabling the relevant rules. Never assume merely importing an annotation will immediately make the pipeline catch all bugs.

### 15.2. A layered adoption workflow

1. **Identify critical APIs:** methods returning immutable values whose returns must be used; factories returning owned resources; APIs taking borrowed/owned parameters.
2. **Write clear contracts:** Javadoc, method names, and annotations matching the active analyzer.
3. **Design positive and negative tests:** a caller dropping `trim()`, a caller forgetting close, a caller using try-with-resources, a caller transferring ownership.
4. **Verify rule behavior:** does the tool warn on invalid cases and stay quiet on valid ones?
5. **Check scope:** analyze both callers and library/annotation metadata; confirm exact modules, source sets, classpath, and artifacts.
6. **Check exception paths:** test failing reads, and resources opened successfully before processing throws; distinguish from open failures.
7. **Set quality gates:** address findings per policy; scan timeouts/skips/errors are **INCOMPLETE**, not clean.
8. **Maintain justified suppressions:** suppress only with evidence of ownership or valid return usage; never use suppressions to hide design flaws.

### 15.3. Distinguishing syntactic warnings from semantic warnings

A **must-use-return** checker can often work at the expression/call-site level. In contrast, a **resource leak** checker typically needs a CFG, exceptional edges, interprocedural summaries, and alias analysis to prove closing obligations across paths.

Therefore, do not compare two rules simply by "how many lines of code they scan." Detecting leaks through wrappers, callbacks, or polymorphic methods is far harder than spotting a standalone `String.trim();` call.

## 16. Self-check exercises

### Exercise 1 — Discarding the result of an immutable API

```java
static java.math.BigDecimal total(
        java.math.BigDecimal a,
        java.math.BigDecimal b) {
    a.add(b);
    return a;
}
```

Why does the method not return the intended sum? Give the most concise fix.

### Exercise 2 — Using the return, yet using it wrongly

```java
boolean permitted = AccessRules.canViewDocument(role);
System.out.println(permitted);
AccessRules.displaySensitiveDocument();
```

Why is a "do not discard return" rule insufficient to prove safety? What must change?

### Exercise 3 — Annotations do not self-enforce

A method is annotated with `@CheckReturnValue`, yet the project runs no analyzer that understands it. Does the standard Java compiler force callers to handle the result? What must be added to the build to obtain checking?

### Exercise 4 — Distinguishing two contracts

A factory is annotated `@MustBeClosed` and returns an `InputStream`. The caller stores it in `in` and calls `in.read()`, without closing. Does **having used the return value** satisfy the resource contract? Why?

### Exercise 5 — Exception paths

```java
static void copyOne(java.io.InputStream in)
        throws java.io.IOException {
    int b = in.read();
    if (b >= 0) {
        in.close();
    }
}
```

Assume the callee takes ownership. Name at least two paths where the resource is not guaranteed to be closed. Write the fix using `try-with-resources`.

### Exercise 6 — Ownership handoff

A factory opens a stream and returns it to the caller for the caller to close. Why must a checker not report a leak solely because the factory does not call `close()` before `return`? If the factory wraps the returned stream in `try-with-resources`, what happens?

### Exercise 7 — Aliasing

```java
java.io.InputStream a = openOwned();
java.io.InputStream b = a;
b.close();
```

Assume `openOwned()` returns a non-null stream and `close()` completes. To infer that the resource is closed, what information does the analyzer need? Can it conclude that variable `a` automatically becomes null?

### Exercise 8 — Borrowed or owned?

A method receives an `InputStream` managed by the caller to read 1 byte. It closes the stream before returning. Is that necessarily good code because it avoided a leak? Which contract must be checked?

### Exercise 9 — False positive

A checker reports a resource leak inside a factory method returning an owned `InputStream` to its caller, while the caller uses `try-with-resources`. Suggest two possible reasons the warning appeared and how to verify.

### Exercise 10 — CI check

A `@MustBeClosed` rule times out on one method; the rest of the report shows no findings. Can the entire resource analysis be marked "clean"? What status should be recorded?

### Suggested answers

- **Exercise 1:** `BigDecimal` is immutable; `add` returns a result object without mutating `a`. Fix to `return a.add(b);`.
- **Exercise 2:** Printing/logging the boolean only "uses" the value syntactically; the sensitive action still runs even when denied. Use the result to gate execution: `if (!permitted) throw new SecurityException(...);` before performing the action.
- **Exercise 3:** No. This annotation is not a mandatory constraint of the Java SE compiler. You need the annotation dependency and a compatible compiler plugin/IDE analyzer/CI rule configuration.
- **Exercise 4:** No. Using the handle to read does not mean closing it or validly transferring ownership. It needs `try-with-resources`, closing per contract, or a proved ownership transfer.
- **Exercise 5:** When `read()` throws `IOException`, execution never reaches `close()`; when `read()` returns `-1`, the close branch is skipped. If taking ownership, use `try (InputStream owned = in) { int b = owned.read(); ... }`.
- **Exercise 6:** Returning is how **ownership is transferred** by contract, not a leak in the factory. If `try-with-resources` wraps the returned resource, Java closes the resource upon exiting `try`, so the caller receives a reference to an already-closed object.
- **Exercise 7:** Points-to/alias info is needed to know `a` and `b` point to the same resource, along with the control path of `close()` and a post-close state model. `a` still holds the old reference; it does not automatically become null.
- **Exercise 8:** No. If the stream is borrowed, closing it in the callee violates ownership; the owner must decide the lifecycle unless an ownership transfer was agreed upon.
- **Exercise 9:** The tool lacks a summary for ownership transfer at `return` or cannot see the caller/`try-with-resources` across the method boundary. Check the factory contract, call graph, annotation-supporting rules, and caller usage paths.
- **Exercise 10:** No. Mark the timed-out unit/rule as **INCOMPLETE/UNKNOWN**, preserve all discovered findings, and never turn an incomplete empty report into PASS.

## 17. API design and analysis checklist

Before finalizing a Java API with return values or resources:

- [ ] Determined whether the return value **must be checked**, **merely needs to be used**, or **can be ignored**.
- [ ] For immutable APIs, callers use the returned result object rather than assuming the receiver mutated.
- [ ] `@CheckReturnValue` and `@CanIgnoreReturnValue` (if used) are applied per **true semantics**, not to game the checker.
- [ ] For `AutoCloseable`, the contract explicitly specifies **owner**, **borrower**, **handoff timing**, and exception responsibility.
- [ ] Caller-owned resources are closed with `try-with-resources` or an equally reliable mechanism.
- [ ] Factories returning owned resources do not close them **before the caller receives them**.
- [ ] Considered `return`, `throw`, `finally`, multiple resources, aliases, wrappers, async, and dynamic dispatch.
- [ ] Active analyzer actually understands the annotations/summaries; dependencies, source sets, bytecode, JDK version, and rules are verified.
- [ ] False-positive warnings have proof of **ownership/aliasing/paths** prior to suppression.
- [ ] Timeouts, skipped files, failed analyses, or empty reports are never treated as proof of clean code.

**Key takeaway:** **"Using the return value"** and **"closing the returned resource"** are two distinct obligations. `@CheckReturnValue` reminds callers not to ignore return values; `@MustBeClosed` and ownership models help track resource lifecycles, yet annotations take effect only when tools **understand and enforce the checks**. In Java, closing resources properly requires checking **who owns the object**, **which control paths can exit**, and **which references point to the same resource**. Writing clear contracts, using `try-with-resources` appropriately, and verifying full analyzer execution reduce both real bugs and false alarms in the IDE, build, and CI.
