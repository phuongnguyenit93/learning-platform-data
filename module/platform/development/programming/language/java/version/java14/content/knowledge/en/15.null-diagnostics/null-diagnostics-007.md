# The Message Does Not Point Out Where `null` Originated — Limitations of Helpful NullPointerExceptions

## 1. Lesson Objectives

Since Java 14, **Helpful NullPointerExceptions** (JEP 358) enable the JVM to describe more specifically a `NullPointerException` (*NPE*) thrown **when the program attempts to use a `null` reference**. For example, instead of only knowing an NPE occurred on a line with multiple method calls, the JVM can identify the failing operation and which expression currently holds `null`:

```text
Cannot invoke "String.length()" because "profile.email" is null
```

However, there is a very important limitation:

> **A helpful NPE message describes `null` at the point where it was used improperly (*the dereference site*); it does not automatically trace data flow backward to find where `null` was created, assigned to a field, or returned from a database, cache, API, or an earlier conditional branch (*the origin site*).**

It might report *"the return value of Customer.address() is null"*, yet cannot conclude on its own why `Customer` holds a null address: whether a repository found no record, a mapper omitted a field, a constructor received null, a cache expired, or another condition occurred.

**After this lesson**, learners will be able to:
- Distinguish **where `null` originated**, **where `null` was stored/propagated**, and **where the NPE occurred**.
- Read both parts of a helpful NPE accurately: the failing operation and the null reference at the moment of failure.
- Recognize cases where the JVM does not produce a helpful description or the description is limited.
- Trace the real cause using stack traces, a debugger, API contracts, validation, safe logging, and tests.
- Apply practices that stop `null` from traveling past boundaries without relying solely on error messages.

**Currency:** JEP 358 debuted in Java 14; the feature remains present in modern JDKs. In **Java 14**, `-XX:+ShowCodeDetailsInExceptionMessages` was **not enabled by default**. Starting in **Java 15**, HotSpot enables it by default; on Java 17+, adding the flag is normally unnecessary. Below we use `javac --release 17` and `java` / `java -XX:+ShowCodeDetailsInExceptionMessages`.

## 2. Three Distinct Locations in Error Formation

Consider a data flow:

```text
readDatabase("C1") returns null
             │
             ▼
Customer is created with component address = null
             │
             ▼
customer.address() returns null
             │
             ▼
customer.address().city()  ← attempts to invoke method on null
             │
             ▼
NullPointerException on the line calling city()
```

There are three concepts here:

| Concept | Example | Does Helpful NPE Provide It Automatically? |
| --- | --- | --- |
| **Origin of `null`** | `readDatabase` finds no address and returns `null` | **Not guaranteed**; usually requires inspecting `readDatabase` logic or the data source |
| **Propagation site** | Constructor `Customer("C1", null)` stores the value; accessor `address()` returns it | May point out **the most recent call returning `null`**, but not the full history |
| **Dereference site** | `customer.address().city()` | **Yes**, when the JVM creates a helpful NPE and has sufficient internal info |

These are not three fields printed by the JVM. They are a mental model for accurate diagnosis: **JEP 358 primarily inspects the failing operation and reconstructs the expression on the current bytecode's operand stack**; it does not perform *whole-program data-flow tracing* across every method, thread, database, or request.

### A Message Naming a Method Still Does Not Identify the Root Origin

```text
Cannot invoke "Address.city()" because
the return value of "Customer.address()" is null
```

This only tells you **the result of calling `Customer.address()` was `null` at the moment `city()` was invoked**. You cannot conclude whether `Customer.address()` generated `null` or merely returned a field stored long ago; nor does it identify which upstream method put `null` into the field.

## 3. How Does the JVM Compute the Message?

In HotSpot's Helpful NPE implementation, when the JVM creates a `NullPointerException` due to an invalid operation on `null`, the detailed message is built from the method's bytecode at the failure location. It has two main parts:

1. **The operation that could not be performed**, such as `Cannot invoke "...city()"`, `Cannot read field "..."`, or `Cannot load from ... array`.
2. **The expression that was `null` at that exact moment**, such as `because "profile.email" is null` or `because the return value of "...address()" is null`.

Example:

```java
class Profile {
    String email; // If unassigned, a reference field defaults to null.
}

// Snippet inside a method:
Profile profile = new Profile();
profile.email.length(); // NPE: error at the length() call.
```

Modern JVM message with appropriate compilation metadata:

```text
Cannot invoke "String.length()" because "profile.email" is null
```

The message says **field `email` is null** and **`String.length()` cannot be invoked**. From this message alone, you do not know whether the field was never initialized, was set to null after object creation, or was assigned from missing data. In this specific example, reading the source tells us it was uninitialized; **that is inferred from reading the code**, not something the JVM determined from data history.

### A Stack Trace Is Also Not a History of Every Assignment

A stack trace normally contains the method, file, and line where the exception was thrown, along with the calls currently active on the call stack. It is **not a complete record of every step that assigned values to objects**. If a method returned null and exited before the current call threw an NPE, that method's frame will no longer be on the stack.

Therefore:
- **Top stack frame** is usually where to open the source code first.
- **Helpful message** helps pick the right null expression at that spot.
- **Root cause** requires tracing back how that expression was populated—through constructors, fields, method returns, mappers, data, conditional branches, or concurrent interactions.

## 4. Core Illustration: Two Different `null` Origins, One Identical Message

This is the clearest demonstration of JEP 358's limitation:

```java
record Address(String city) {}

static Address readCache(String id) {
    return null; // Simulates cache miss.
}

static Address readDatabase(String id) {
    return null; // Simulates database record not found.
}

static void sameFailureSite(boolean useCache) {
    Address chosen = useCache ? readCache("C1") : readDatabase("C1");
    chosen.city(); // The exact same dereference site.
}
```

This is a **snippet to place inside a class**; the standalone program in section 9 contains all corresponding declarations.

When calling `sameFailureSite(true)`, `null` comes from `readCache`; when calling `sameFailureSite(false)`, it comes from `readDatabase`. Yet both times the NPE occurs on **the same line**:

```java
chosen.city();
```

With the JDK and debug metadata used in the example, **both runs produce the exact same message**:

```text
Cannot invoke "NullOriginDemo$Address.city()" because "chosen" is null
```

Neither `readCache` nor `readDatabase` appears in the message; the JVM does not pick an "origin" from historical data flow. It only sees that at the call to `city()`, variable `chosen` holds a null reference.

**Practical consequence during incident investigation:** even when the message identifies the exact null variable, ask next: *"Where did this variable's value come from, and why did that path allow null?"* Fixing `chosen.city()` solely with a null check without understanding the source data can hide a business bug.

## 5. Calls Returning `null` in a Method Chain

A method call chain can let the JVM describe **the nearest link**:

```java
record Address(String city) {}
record Customer(String id, Address address) {}

// Snippet:
Customer customer =
        new Customer("C1", readDatabase("C1"));

customer.address().city(); // address() returns null, then city() is called.
```

Using the complete sample code, the message is:

```text
Cannot invoke "NullOriginDemo$Address.city()" because the return value of "NullOriginDemo$Customer.address()" is null
```

With `record Customer`, `address()` is an **accessor** returning the component field. The JVM can point out that the accessor's return value is null, but does not automatically report that `readDatabase("C1")` returned null and was passed to the constructor earlier.

Even when a message names the method invoked right before the failing operation, do not conflate them:

- **Method whose result is currently null:** `Customer.address()`.
- **Method that produced/introduced null into the data in the example:** `readDatabase("C1")`.
- **NPE location:** the `city()` call on the result of `address()`.

To catch this earlier, you can enforce invariants in the constructor or at the boundary receiving the result:

```java
record Customer(String id, Address address) {
    Customer {
        java.util.Objects.requireNonNull(id, "id");
        java.util.Objects.requireNonNull(address, "address");
    }
}
```

This constructor **prevents a valid `Customer` from ever being constructed with `address == null`**. It does not explain by itself why the database lacked an address, but it moves detection closer to where the data contract was violated.

If a **missing address is a valid scenario**, do not blindly force `requireNonNull`: represent *absence* intentionally (for example via a repository `Optional` result or an explicit business state).

## 6. Common `null` Sources That Helpful NPE Does Not Trace Automatically

| Real-World Source | When Does `null` Appear? | Where Might the NPE Appear? | Where to Investigate |
| --- | --- | --- | --- |
| Result not found | Repository/cache/API returns null | When calling a method on the result | Repository contract, ID, query, cache miss |
| Uninitialized field | Reference field defaults to null | When reading field then calling method | Constructor, dependency injection, object lifecycle |
| Mapper missing data | DTO/JSON/database lacks a property | After mapping or in service processing | Input validation, schema, versioning, and mapping |
| Conditional branch missed assignment | Execution path had no expected value | After exiting the branch | Control flow, default/fallback |
| Collection containing null | `List`/`Map` stores null elements or values depending on implementation | `forEach`/`map`/`get` returns null then method is called | Initial data, collection policy, element checks |
| Multi-threaded concurrency | Shared field mutates across time | When read in another thread | Synchronization design, consistency, event logs |
| Unboxing operation | Null `Integer` is converted to `int` | At the implicit `intValue()` call | Numeric value contract, where `Integer` is assigned |
| Library integration | Library returns null per contract or missing config | When client code calls next method | API docs, input, version, nullability handling |

This table does not say every one of these cases inevitably throws an NPE: **carrying `null` is valid in many Java contexts**. An NPE only occurs when an operation requires a real object, or code explicitly throws `NullPointerException`.

### Unboxing Case to Recognize

```java
Integer count = null;
// int value = count; // If executed: NPE because autounboxing calls intValue().
```

Helpful NPE may mention `Integer.intValue()` instead of the assignment to `int` in source code. That is because the compiler implements unboxing via a method call, **not because the JVM found where `count` was assigned null**.

## 7. When Is the Message Not Detailed or Missing?

### 7.1. NPE Thrown Explicitly by Code

```java
throw new NullPointerException("manual validation");
```

The string `"manual validation"` is a **developer-supplied message**, not JEP 358 reconstructing a dereference operation. Likewise:

```java
throw new NullPointerException();
```

Normally `getMessage()` of a manually created NPE **has no helpful description**. Do not conclude the JVM is broken just because an NPE lacks a `because ... is null` clause.

### 7.2. `Objects.requireNonNull` Has an Application-Decided Message

```java
Address address = java.util.Objects.requireNonNull(
        readCache("C1"), "address from cache");
```

If the value is null, `Objects.requireNonNull` throws an NPE with message `"address from cache"`. This is **intentional early detection**, stating **which contract was violated**, yet still cannot explain why the cache missed without inspecting cache behavior.

A good rule: the message should give **useful technical context without secrets** (such as property/condition names), rather than printing sensitive details or user data.

### 7.3. Enabling/Disabling the Feature on Supporting Java Versions

| Environment | Typical Status |
| --- | --- |
| Java 14 HotSpot | JEP 358 introduced, **disabled by default**; use `-XX:+ShowCodeDetailsInExceptionMessages` |
| Java 15+ HotSpot | **Enabled by default**; can be disabled with `-XX:-ShowCodeDetailsInExceptionMessages` |
| Java 17+ | Feature is stable, still governed by JVM configuration and available metadata |
| Explicitly thrown NPE, internal info unavailable | Does not necessarily have a helpful message |
| NPE after deserialization | JDK API notes that internal info to build helpful messages **is no longer present** |

Actual run commands:

```bash
java -XX:+ShowCodeDetailsInExceptionMessages -cp . NullOriginDemo
java -XX:-ShowCodeDetailsInExceptionMessages -cp . NullOriginDemo
```

**Note:** method names, field names, and message phrasing format are JVM diagnostic details; they can differ by JDK, compiler, debug symbols, or bytecode generation. **Do not parse helpful NPE text to drive business logic**, and do not write brittle assertions against the full message text unless runtime/version are strictly pinned.

### 7.4. `-g` Helps Variable Names, Not Finding Where Null Originated

The compiler can store local variable names in the class file if compiled with `javac -g` or `-g:vars`. When local names are absent, the VM may use identifiers like `<local1>` or `<parameter1>` instead of human-readable names.

```bash
javac --release 17 -g NullOriginDemo.java
java -XX:+ShowCodeDetailsInExceptionMessages NullOriginDemo
```

In the verified example, the name `chosen` appeared thanks to compiling with debug info. Without metadata, how the JVM describes the variable can be more generic. However, **even with full variable names**, the system still does not automatically recover the `readCache` vs. `readDatabase` history of variable `chosen`.

Line/file info in stack traces also depends on debug metadata. This does not change the meaning: a stack trace is the call path when the error occurred, **not the complete event history**.

## 8. Guide to Reading the Message Properly

Common pattern:

```text
java.lang.NullPointerException:
  Cannot invoke "X.method()" because "something" is null
```

Read in order:

1. **`Cannot invoke "X.method()"`:** the action the JVM tried to perform and failed.
2. **`because "something" is null`:** the expression that was null right before the action.
3. **First frame in the stack trace belonging to relevant code:** find the file, method, and dereference line.
4. **Check the source of the expression:** where is the field initialized? Under what contract does the method return values? What data did the request or database return?
5. **Reproduce and test hypotheses:** which variable actually became null, which condition produced this value, and which invariant was violated?

Do not interpret `"because the return value of getAddress() is null"` as "`getAddress()` has a bug." `getAddress()` may be faithfully following its contract to return a null field; the **real bug** may be missing data, an unhandled condition, or a caller failing to perform a contractually expected null-check.

### "What You Know" vs. "What You Still Do Not Know"

| Helpful NPE Gives You | It Does Not Guarantee |
| --- | --- |
| The failing operation (invoke, read field, array access...) | Why the data is missing |
| The expression/intermediate value that was null at the running bytecode | Which method originally created or first assigned null |
| NPE location in the stack trace when stack info is available | Every assignment/event prior to the exception |
| Field/method names near the failing operation | Database, cache, or message broker execution paths |
| A clue to start debugging faster | Complete root-cause diagnosis or an automatic fix |

## 9. Standalone Java 17+ Program Compiled, Run, and Output Verified

Save as **`NullOriginDemo.java`**:

```java
import java.util.Objects;

public class NullOriginDemo {
    record Address(String city) {}
    record Customer(String id, Address address) {}

    static Address readCache(String id) {
        return null; // Simulates one source with no data.
    }

    static Address readDatabase(String id) {
        return null; // Simulates another source with no data.
    }

    static void sameFailureSite(boolean useCache) {
        Address chosen = useCache ? readCache("C1") : readDatabase("C1");
        chosen.city(); // One NPE site for two different sources.
    }

    static void chainedFailure() {
        Customer customer = new Customer("C1", readDatabase("C1"));
        customer.address().city();
    }

    static class Profile {
        String email;
    }

    static void defaultFieldFailure() {
        Profile profile = new Profile();
        profile.email.length();
    }

    static void validateEarly() {
        Address address = Objects.requireNonNull(
                readCache("C1"), "address from cache");
        System.out.println(address.city());
    }

    static void manualException() {
        throw new NullPointerException("manual validation");
    }

    static void report(String label, Runnable action) {
        try {
            action.run();
            System.out.println(label + ": no exception");
        } catch (NullPointerException ex) {
            System.out.println(label + ": " + ex.getMessage());
            System.out.println("atMethod="
                    + ex.getStackTrace()[0].getMethodName());
        }
    }

    public static void main(String[] args) {
        report("cache", () -> sameFailureSite(true));
        report("database", () -> sameFailureSite(false));
        report("chain", NullOriginDemo::chainedFailure);
        report("field", NullOriginDemo::defaultFieldFailure);
        report("boundary", NullOriginDemo::validateEarly);
        report("explicit", NullOriginDemo::manualException);
    }
}
```

Use JDK 17+ (e.g., compile with debug info so the name `chosen` appears):

```bash
javac --release 17 -g NullOriginDemo.java
java -XX:+ShowCodeDetailsInExceptionMessages NullOriginDemo
```

**Exact stdout** on the tested HotSpot/JDK:

```text
cache: Cannot invoke "NullOriginDemo$Address.city()" because "chosen" is null
atMethod=sameFailureSite
database: Cannot invoke "NullOriginDemo$Address.city()" because "chosen" is null
atMethod=sameFailureSite
chain: Cannot invoke "NullOriginDemo$Address.city()" because the return value of "NullOriginDemo$Customer.address()" is null
atMethod=chainedFailure
field: Cannot invoke "String.length()" because "profile.email" is null
atMethod=defaultFieldFailure
boundary: address from cache
atMethod=requireNonNull
explicit: manual validation
atMethod=manualException
```

### Explaining stdout

- **`cache` and `database`** take different origin branches yet produce **the exact same message and the same dereference method `sameFailureSite`**. This directly proves that helpful NPEs **do not trace back to where `null` originated**.
- **`chain`** reports that `Customer.address()` returned null, not that `readDatabase` returned null earlier.
- **`field`** points out `profile.email` is null, yet you have to inspect `Profile` yourself to notice it was never initialized.
- **`boundary`** was created by `Objects.requireNonNull` with an explicit message; the top method is `requireNonNull`, not the deeper cause of the cache miss.
- **`explicit`** is an NPE thrown by the programmer carrying its self-declared message.

### Disabling Helpful Messages to Observe the Difference

```bash
java -XX:-ShowCodeDetailsInExceptionMessages NullOriginDemo
```

Output with the flag disabled, using the same compiled class files:

```text
cache: null
atMethod=sameFailureSite
database: null
atMethod=sameFailureSite
chain: null
atMethod=chainedFailure
field: null
atMethod=defaultFieldFailure
boundary: address from cache
atMethod=requireNonNull
explicit: manual validation
atMethod=manualException
```

When the flag is off, the VM-generated NPEs in `sameFailureSite`, `chainedFailure`, and `defaultFieldFailure` no longer have descriptive messages. However, messages **supplied by the programmer** via `Objects.requireNonNull` and `new NullPointerException(String)` do not disappear because they are **not messages synthesized by JEP 358**.

**Practical note:** the specific stdout above was verified on the runtime/version used. On other JDKs/JVMs, internal message details may differ; **the two cases sharing one dereference site** still demonstrate the lack of variable assignment history.

## 10. Workflow to Find the True Origin of `null` in a Bug

Suppose you get an error at `chosen.city()`:

### Step 1 — Identify the *dereference site*

Read the failing operation `Cannot invoke "...city()"` and the null expression `chosen`. Open the first application-code frame in the stack trace; inspect the source around the throw point. Distinguish where the **NPE was thrown** from where **null entered the data**.

### Step 2 — Trace the expression's definition and assignments

In the example, `chosen` can receive the result of `readCache` or `readDatabase`. Check the `useCache` branch for that run, input conditions, ID values, and the contracts of both functions.

For a field, check constructors, setters (if any), dependency injection, mappers, default state, and update paths. For a method return value, open the implementation and examine `return null`, `map.get`, `find`, `catch` fallbacks, or branches.

### Step 3 — Use a debugger to pause **where the value is produced**

Set a breakpoint before the assignment or directly inside the source method, and inspect the return value and actual branch taken. If the bug is intermittent, use a conditional breakpoint for the relevant ID/request or boundary tracing (within performance and security constraints).

For instance, placing breakpoints in `readCache("C1")`/`readDatabase("C1")` quickly reveals which source path executed; a breakpoint only at `chosen.city()` shows `null` but **does not tell the past**.

### Step 4 — Log with context while protecting data

At the point where data is fetched, log the `found/missing` status or business reason, request correlation ID, and source name, rather than only logging a late NPE. Avoid logging tokens, passwords, personal data, or full payloads in exceptions/logs. Do not return stack traces or internal messages to untrusted clients; messages can expose class/field/method names and reveal application structure.

### Step 5 — Define a clear nullability contract

Choose one of these approaches:
- If the value is **required to exist**, validate at the boundary with `Objects.requireNonNull(value, "address")` or contextual validation, and handle the error properly at the business layer.
- If the value **may legitimately be absent**, design the API to express absence, e.g. `Optional<Address> findAddress(String id)`; callers handle `empty` instead of calling methods on null.
- If there is a **valid default**, supply an intentional fallback, check its business impact, and do not swallow errors by default.

Example using `Optional` (illustrative snippet, not a blanket replacement for every field type):

```java
static java.util.Optional<Address> findAddress(String id) {
    return java.util.Optional.ofNullable(readDatabase(id));
}

static String cityOrUnknown(String id) {
    return findAddress(id)
            .map(Address::city)
            .orElse("UNKNOWN");
}
```

This snippet treats a missing address as a valid business possibility. In systems where a missing address is disallowed, **fail fast** instead of silently substituting `"UNKNOWN"` as dummy data. If `Address.city()` can also return null, define the contract for the `city` component as well.

### Step 6 — Write tests reproducing both the origin and the usage site

Test cases: cache hit/miss, repository record found/missing, null address in constructor, uninitialized field, method chains, and fallback branches. Assert **behavior and contracts**, not requiring assertions to match exact helpful NPE wording across JDKs.

The ultimate goal is fixing **the improper data-creation/propagation path** or **handling absence as specified**, not just tacking on a null-check at the end to prevent an NPE and ignore the cause.

## 11. Misconceptions to Avoid

### Misconception A — A message containing a variable name means the JVM knows where the variable was assigned null

False. The name `chosen` may appear simply thanks to debug information, while earlier assignments are not "logged as history" for automatic tracing. The cache/database branches in the demo prove two origins can produce the same message.

### Misconception B — A message naming a return value means that method definitely has a bug

Insufficient evidence. `Customer.address()` might simply return a field and obey its contract. The constructor receiving `null` or a data source returning `null` may be what needs fixing.

### Misconception C — The stack trace is the complete call history leading to null

No. A stack trace reflects the stack at the time of the exception, not a log of every completed call and every field/variable assignment. A method that returned null earlier may no longer be on the stack.

### Misconception D — JEP 358 automatically makes an application null-safe

No. `NullPointerException` still occurs when null is misused. The JEP only improves **diagnostics**; it does not add non-null types, auto-fill missing data, validate constructors, or prevent race conditions.

### Misconception E — Enabling the flag gives every `NullPointerException` a detailed message

No. Code-created/thrown NPEs, NPEs missing internal info, or deserialized NPEs do not necessarily have helpful descriptions. The flag only affects whether the JVM can synthesize diagnostic messages when supporting conditions hold.

### Misconception F — Using `Optional` everywhere is the only fix

No. `Optional` fits best in APIs expressing **potentially absent values**, especially return types. Do not wrap every field, parameter, and collection element in `Optional`. For required values, validation and explicit invariants are usually better; for complex business states, dedicated result types can also fit well.

### Misconception G — Reading the message and sending it straight to end users is harmless

No. Helpful NPEs can contain component, class, field, and internal call details. Log/trace with appropriate access control, while public UIs/APIs return safe error info sufficient for users without exposing implementation details.

## 12. Self-Check Exercises

**Question 1:** What does `Cannot invoke "String.length()" because "profile.email" is null` prove?

**Answer:** The JVM determined that calling `length()` failed because the expression `profile.email` was null at the point where the NPE was thrown. It **does not by itself prove** that email was never assigned, where it was set to null, or why data is missing.

**Question 2:** Can `Address chosen = readCache(id); chosen.city();` and `Address chosen = readDatabase(id); chosen.city();` produce the same helpful NPE?

**Answer:** Yes. If each source returns null and dereferences at the same method/bytecode, the JVM can report the same `"chosen" is null`. Tracing the origin requires checking the execution branch and cache/database contracts.

**Question 3:** Does `the return value of "Customer.address()" is null` confirm the database produced null?

**Answer:** No. It only confirms the accessor returned null at the usage site; you must inspect the constructor and upstream data to find where `null` entered `Customer`.

**Question 4:** Why is `Objects.requireNonNull(address, "address")` useful even though it does not reveal the deeper root cause?

**Answer:** It fails **early at the contract boundary**, providing a code-defined message. That narrows down the bug search scope, though by itself it does not trace why upstream returned null.

**Question 5:** Does `-g` let the JVM know which method first produced `null`?

**Answer:** No. `-g` stores extra debug metadata such as local variable names and source lines; it can make messages easier to read, not create data provenance history.

**Question 6:** From Java 15+, does HotSpot require enabling JEP 358 with a flag to see helpful NPEs?

**Answer:** Normally **no**: `ShowCodeDetailsInExceptionMessages` is already enabled by default. You can use `+` to enable explicitly or `-` to disable when diagnosing or comparing.

**Question 7:** Why might an NPE after deserialization no longer have a helpful message?

**Answer:** The JDK's `NullPointerException.getMessage()` specification states that extended descriptions are only available when internal information remains intact; that info is absent on a deserialized NPE.

**Question 8:** If `findAddress` is allowed to find no data, how should `findAddress(id).city()` be fixed?

**Answer:** Design a potentially absent result (`Optional`/status type) and handle absence per business rules, or check for null with clear handling. Do not substitute dummy data when it violates the contract.

## 13. Checklist for Handling NPE Bugs in Projects

- [ ] Identify the **dereference site** from the helpful message and top frame; do not assume it is the **null origin**.
- [ ] Separate three questions: where did `null` come from, where was it stored/passed through, and where was it misused?
- [ ] Cross-check data state at boundaries (repository/cache/API/mapper/constructor), including edge-case branches.
- [ ] Use a debugger/conditional breakpoint or logs with correlation IDs to trace the source; do not log secrets.
- [ ] Enable debug info such as `javac -g` when helpful, without expecting metadata to create data provenance.
- [ ] Distinguish JVM-generated NPEs from manually thrown NPEs and `Objects.requireNonNull`.
- [ ] Remember the flag is off by default in Java 14 and on by default in Java 15+ HotSpot; check the actual JVM config.
- [ ] Do not parse or depend on verbatim JVM messages in business logic or cross-version tests.
- [ ] For required data, validate early at boundaries; for validly absent data, represent absence explicitly.
- [ ] Test null cases from multiple origins rather than only at the NPE throw site.
- [ ] Do not expose stack traces or internal messages in public responses; control sensitive info.

## Applicable Official References

1. [OpenJDK — JEP 358: Helpful NullPointerExceptions](https://openjdk.org/jeps/358): diagnostic goal via bytecode at the JVM throw site, without providing full data provenance history.
2. [Oracle — The `java` Command, Java SE 17, `ShowCodeDetailsInExceptionMessages`](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html): enable/disable flag and how the JVM infers the null reference from bytecode; enabled by default on Java 17.
3. [Oracle — The `java` Command, Java SE 14](https://docs.oracle.com/en/java/javase/14/docs/specs/man/java.html): same flag, **disabled by default** in Java 14.
4. [Oracle — JDK 15 Release Notes](https://www.oracle.com/java/technologies/javase/15-relnote-issues.html): changing the default of `ShowCodeDetailsInExceptionMessages` to `true` from JDK 15.
5. [Oracle — NullPointerException API, Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/NullPointerException.html): `getMessage()` can provide a description when internal info is available; deserialized NPEs lack that info.
6. [Oracle — Objects API, Java SE 17, `Objects.requireNonNull`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Objects.html): validating required values at boundaries with intentional messages.