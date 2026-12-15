# JVM-Generated NPEs vs. Explicitly Created NPEs: Understanding Error Messages Properly in Java

## 1. Two Paths Leading to a `NullPointerException`

`java.lang.NullPointerException` (NPE) indicates that code used a `null` reference in an operation that does not accept `null`. Even though the exception type is the same, **the source of origin** significantly affects the contents of `getMessage()` and how you diagnose it:

1. **NPE directly created and thrown by the JVM:** typically occurs when bytecode executes an operation such as invoking a method, reading a field, or accessing an array through a `null` reference. With **Helpful NullPointerExceptions** (JEP 358), the JVM can analyze bytecode to describe *which operation failed* and *which expression had the value null*.
2. **NPE explicitly constructed/thrown by Java code:** for example `throw new NullPointerException("customer ID is required");`, or validating input with `Objects.requireNonNull(value, "value")`. In this case, **the message is determined by the exception construction call**, and is not rewritten by Helpful NPE into a null-expression description.

Both approaches can be appropriate: the JVM detects dereference errors at runtime; application code can proactively validate inputs right at API boundaries to fail earlier with clearer messages.

**Connection between Java 14 and today:** Helpful NullPointerExceptions appeared in **Java 14** via JEP 358; in Java 14 the detail option was not enabled by default. From **JDK 15** onward, `ShowCodeDetailsInExceptionMessages` is enabled by default on HotSpot, and modern JDKs generally include this mechanism. The examples use stable Java 17+ syntax with no preview or legacy features. Depending on the VM, configuration, and exception origin, an NPE can still have a `null` message.

## 2. When Does the JVM Create an NPE?

Example of a nested access path:

```java
class Address {
    String city;
}

class Customer {
    Address address;
}

// Inside a Java method:
Customer customer = new Customer();
int length = customer.address.city.length();
```

This snippet **intentionally triggers an exception at runtime**: `customer.address` defaults to `null`, so the virtual machine cannot read field `city` from that reference. The JVM directly creates and throws an NPE for the corresponding bytecode operation.

When Helpful NPE is enabled, an **illustrative** message might look like:

```text
Cannot read field "city" because "customer.address" is null
```

The first part, `Cannot read field "city"`, is the failing operation; the part after `because ... is null` indicates the expression path that produced the `null` reference. **Variable names in the message are not guaranteed to always match source code:** if the class file lacks local variable debug info, the JVM may use a placeholder such as `<local1>` or `<parameter1>`. Method signatures and formatting may vary by compiled code and VM.

Operations that commonly cause the JVM to create an NPE include:

| Operation on a `null` Value | Illustrative Example | What Fails |
| --- | --- | --- |
| Calling an instance method | `String s = null; s.length();` | Cannot invoke `String.length()` |
| Reading an instance field | `customer.address.city` when `address == null` | Cannot read field `city` |
| Assigning an instance field | `customer.address.city = "Hà Nội";` when `address == null` | Cannot write field `city` |
| Reading array length | `String[] items = null; int n = items.length;` | Cannot read array length |
| Reading/writing array elements | `items[0]` with `items == null` | Cannot access array |
| Auto-unboxing | `Integer n = null; int x = n;` | Cannot invoke unboxing method such as `intValue()` on `null` |
| `synchronized` on a `null` reference | `synchronized (lock) { ... }` with `lock == null` | Cannot acquire object monitor |
| Throwing a `null` exception reference | `throw (RuntimeException) null;` | No `Throwable` object to throw |

The examples in the table are **illustrative snippets for each case**, not a sequential runnable program. Not all cases always display the exact same message style: the exact details depend on bytecode and whether the VM can analyze the reference's origin.

**Important boundary:** An NPE directly created by the JVM differs from an NPE that a Java method explicitly creates with `new NullPointerException(...)`, even when both occur after passing a `null` reference into that method.

## 3. Explicitly Created NPEs with `throw new`

A programmer can check a condition and proactively throw an exception:

```java
static String requireId(String id) {
    if (id == null) {
        throw new NullPointerException("customer ID is required");
    }
    return id;
}
```

When `requireId(null)` is called, `getMessage()` has the **exact** value `"customer ID is required"`. This is the message passed to the exception constructor, not produced by Helpful NPE analyzing an expression chain at the failure site.

You can also create an NPE without a message:

```java
throw new NullPointerException();
```

Normally `getMessage() == null` in this case, even with `-XX:+ShowCodeDetailsInExceptionMessages` enabled. Helpful NPE **does not automatically append** an expression path to an NPE explicitly created and thrown like this.

Both cases can also be distinguished via the **stack trace**:

- Automatic JVM-generated NPEs usually have their top frame pointing to the line executing the failing bytecode operation.
- Explicitly constructed NPEs usually have their top frame at the `throw new ...` site (or inside the library method that explicitly constructed the exception).
- Frames carry method name, file, and line number if the corresponding metadata remains in the class file; use them alongside `getMessage()` for diagnosis instead of looking only at the exception type.

**Do not overuse NPEs:** By Java convention, `NullPointerException` is appropriate to signal that a required reference must not be `null`. If a string is non-null but malformed, an age is out of range, or a value is business-invalid, `IllegalArgumentException` or a defined domain error type may be more appropriate.

## 4. `Objects.requireNonNull`: Validating Inputs Right at the Boundary

`java.util.Objects.requireNonNull` is a standard Java SE utility widely used to assert that a reference must be non-`null`:

```java
import java.util.Objects;

static String normalizeName(String name) {
    return Objects.requireNonNull(name, "name").strip();
}
```

This snippet belongs inside a class; when `name == null`, the method throws an NPE with `getMessage()` equal to `"name"`. When the name is valid, `requireNonNull` returns **that same reference**, and `strip()` executes afterward.

There are three common overloads:

| Invocation | When Argument Is Non-`null` | When Argument Is `null` |
| --- | --- | --- |
| `Objects.requireNonNull(value)` | Returns `value` | Throws NPE, normally without a message |
| `Objects.requireNonNull(value, "field")` | Returns `value` | Throws NPE with message `"field"` |
| `Objects.requireNonNull(value, () -> "field must be present")` | Returns `value` | Throws NPE, message obtained lazily from `Supplier<String>` when needed |

The `Supplier<String>` overload is useful if building the message is relatively expensive and should be deferred to the failure branch. For simple messages like `"field"`, the `String` overload is usually clearer.

**Key nature to note:** `Objects.requireNonNull` checks `null` and throws the exception **from library code**. That NPE is not generated by the JVM detecting a field read/method call on `null` in the caller's expression, so you should not expect a Helpful NPE message like `Cannot invoke ... because ... is null`. To report a field name, pass that field name into `requireNonNull`.

A common pitfall is evaluating an expression **before** calling `requireNonNull`:

```java
// Can fail in the JVM before requireNonNull is called:
Objects.requireNonNull(customer.address, "customer.address");
```

If `customer == null` itself, reading `customer.address` can throw an automatic NPE before the string `"customer.address"` is ever used. To receive a clear message for each level:

```java
Objects.requireNonNull(customer, "customer");
Objects.requireNonNull(customer.address, "customer.address");
```

These lines illustrate code inside a method with a `customer` variable of the appropriate type. Distinguishing a **null parent object** from a **null child field** helps validate properly at system boundaries.

## 5. How Does Helpful NPE (JEP 358) Work?

In Java bytecode, operations like `getfield`, `invokevirtual`, `arraylength`, or array access instructions normally consume a previously computed reference. When that reference is `null`, the VM has enough information to know which bytecode instruction cannot proceed.

JEP 358 enables the VM to analyze the relevant instructions to assemble a two-part message:

1. **Consequence** — the operation that could not be performed, e.g. `Cannot invoke "String.length()"`.
2. **Reason** — the preceding expression that supplied the `null` reference, e.g. `because "user.name" is null` or `because the return value of "getName()" is null`.

Example:

```java
static int length(String text) {
    return text.length();
}
```

When calling `length(null)`, an automatic NPE can describe that `String.length()` could not be called because parameter `text` is `null`. This is a **diagnostic message about the operation near the failure site**, not necessarily identifying why the input became `null` earlier. Finding the root cause requires tracing data, related calls, and invariants.

### When Is a Detailed Description Missing?

Do not build application logic assuming `getMessage()` will always contain `"because ... is null"`:

- The VM option may be disabled, or a different VM/configuration may be running.
- The NPE was explicitly constructed/thrown by Java or library code rather than directly generated by the JVM during a bytecode operation.
- Local variable name info in the class file is incomplete, changing how names appear in the message.
- Certain special JVM contexts or generated code types do not provide enough detail for the message.
- The message is a diagnostic aid, not a stable API contract to parse with `split` or regular expressions.

**Recommendation:** Use exception type, failure location, input contracts, test data, and stack traces for analysis; treat Helpful NPE as an extra aid rather than a replacement for validation.

## 6. Complete Java 17+ Program Comparing Both Kinds of NPEs

Save the entire program below as **`Main.java`**. The program deliberately triggers each error and **catches each one separately** to print verification results and continue, preventing one error from stopping subsequent cases.

```java
import java.util.Objects;

public class Main {
    static class Address {
        String city;
        Address(String city) { this.city = city; }
    }
    static class Customer {
        Address address;
        Customer(Address address) { this.address = address; }
    }

    static int readCityLength(Customer customer) {
        return customer.address.city.length();
    }

    static String requireId(String id) {
        if (id == null) {
            throw new NullPointerException("customer ID is required");
        }
        return id;
    }

    static void throwWithoutMessage() {
        throw new NullPointerException();
    }

    static int unbox(Integer score) {
        return score;
    }

    public static void main(String[] args) {
        try {
            readCityLength(new Customer(null));
        } catch (NullPointerException ex) {
            System.out.println("JVM_TYPE=" + ex.getClass().getSimpleName());
            String message = ex.getMessage();
            System.out.println("JVM_HELPFUL=" +
                    (message != null && message.startsWith("Cannot read field \"city\"")
                            && message.contains("because")));
            System.out.println("JVM_TOP_FRAME=" +
                    ex.getStackTrace()[0].getMethodName());
        }

        try {
            requireId(null);
        } catch (NullPointerException ex) {
            System.out.println("EXPLICIT_MESSAGE=" + ex.getMessage());
        }

        try {
            throwWithoutMessage();
        } catch (NullPointerException ex) {
            System.out.println("EXPLICIT_EMPTY=" + (ex.getMessage() == null));
        }

        try {
            Objects.requireNonNull(null, "user.name");
        } catch (NullPointerException ex) {
            System.out.println("REQUIRE_MESSAGE=" + ex.getMessage());
        }

        try {
            Objects.requireNonNull(null);
        } catch (NullPointerException ex) {
            System.out.println("REQUIRE_NO_MESSAGE=" + (ex.getMessage() == null));
        }

        try {
            unbox(null);
        } catch (NullPointerException ex) {
            String message = ex.getMessage();
            System.out.println("UNBOX_HELPFUL=" +
                    (message != null && message.contains("intValue()")));
        }
    }
}
```

**Compile and run (JDK 17 or later):**

```bash
javac --release 17 -encoding UTF-8 Main.java
java -XX:+ShowCodeDetailsInExceptionMessages Main
```

The `-XX:+ShowCodeDetailsInExceptionMessages` option is written explicitly in the command so the message checks behave consistently on HotSpot in modern Java. In typical JDK 15+, this setting is already enabled by default, yet passing the flag makes test intent explicit. The program has been compiled with `--release 17` and executed successfully.

**Exact stdout of the program verified on a JVM supporting JEP 358:**

```text
JVM_TYPE=NullPointerException
JVM_HELPFUL=true
JVM_TOP_FRAME=readCityLength
EXPLICIT_MESSAGE=customer ID is required
EXPLICIT_EMPTY=true
REQUIRE_MESSAGE=user.name
REQUIRE_NO_MESSAGE=true
UNBOX_HELPFUL=true
```

### Analyzing Each Output

- **`JVM_TYPE=NullPointerException`:** reads `customer.address.city` in `readCityLength` when `address == null`. The NPE is automatically thrown at the field read for `city`.
- **`JVM_HELPFUL=true`:** the message starts with `Cannot read field "city"` and contains `because`. The program **does not compare the whole string verbatim**, because expression names may vary with debug options and bytecode.
- **`JVM_TOP_FRAME=readCityLength`:** the top frame of the stack trace is the method where the JVM detected the null access, not `main` where `Customer(null)` was created.
- **`EXPLICIT_MESSAGE=customer ID is required`:** code explicitly executed `throw new NullPointerException("...")`; the message comes from the provided string.
- **`EXPLICIT_EMPTY=true`:** `throw new NullPointerException()` passed no message; JEP 358 does not auto-generate a detailed message for this explicit exception.
- **`REQUIRE_MESSAGE=user.name`:** `Objects.requireNonNull(null, "user.name")` throws an NPE with an intentionally chosen message.
- **`REQUIRE_NO_MESSAGE=true`:** the `Objects.requireNonNull(null)` overload provides no explicit message.
- **`UNBOX_HELPFUL=true`:** assigning a null `Integer` to `int` causes bytecode to invoke an unboxing method such as `Integer.intValue()` on null; this is a JVM-generated NPE. Exact display details also depend on VM and flags.

**Do not confuse `getMessage()` differences with exception types:** all cases are `NullPointerException`, yet their origins and messages differ. The difference is explained by *where and how the exception was created*, not by NPE having separate subtypes for Helpful and Explicit.

## 7. JVM Options and Java 14 History

HotSpot option:

```bash
java -XX:+ShowCodeDetailsInExceptionMessages Main
```

Enables detailed information for VM-supported NPEs. To disable for comparative testing:

```bash
java -XX:-ShowCodeDetailsInExceptionMessages Main
```

With the flag turned off, `JVM_HELPFUL` and `UNBOX_HELPFUL` in `Main.java` above will likely print `false`, because the code checks `message != null`. Meanwhile, `EXPLICIT_MESSAGE` remains the developer-specified string and `REQUIRE_MESSAGE` remains `"user.name"` — the option does not rewrite messages of explicitly constructed NPEs.

**Version milestones to remember:**

| Version | Helpful NPE Status |
| --- | --- |
| Java 14 | JEP 358 introduced descriptive messages for JVM-generated NPEs; `ShowCodeDetailsInExceptionMessages` was normally **disabled by default** |
| Java 15 onward (common HotSpot/JDKs) | Detailed messages **enabled by default**, still configurable via JVM option |
| Java 17/21+ | Stable mechanism, useful for diagnostics; not a preview feature requiring `--enable-preview` |

In real deployments, inspect the actual JVM and JVM options in use instead of inferring everything from the `--release` level used at compile time. **`--release 17` determines target compilation APIs/semantics; the Helpful NPE flag is a runtime JVM behavior.**

### Security Note When Logging

Helpful NPEs can include field names, method names, data access paths, and internal application structure in messages. That is valuable for developers, yet may be inappropriate to return verbatim to users via HTTP, public UIs, or error responses.

- Log exceptions in an error-observability system with appropriate access controls.
- Do not return full stack traces or internal structure details to untrusted clients.
- Produce safe business error messages, optionally accompanied by an error code or correlation ID to cross-reference in backend logs.
- Do not put secrets or sensitive user data into explicit NPE messages.

A feature useful for debugging does not mean debug details should be made public.

## 8. Why Might Library NPEs Differ from Automatic NPEs?

Consider two ways of checking a parameter at the start of a method:

```java
import java.util.Objects;

static int autoLength(String value) {
    return value.length();
}

static int checkedLength(String value) {
    Objects.requireNonNull(value, "value must not be null");
    return value.length();
}
```

When called with `null`:

- `autoLength(null)`: invoking `length()` on null triggers a **direct JVM NPE**; if enabled, Helpful NPE can explain the method call and null reference.
- `checkedLength(null)`: `Objects.requireNonNull` rejects it before `length()` is called; the exception carries the string `"value must not be null"` we specified.
- With `checkedLength("Java")`: validation passes, and `length()` returns `4`.

These are **methods inside a class**; they do not run on their own without `main` or caller code. The example shows how a single `null` usage can yield different messages simply because of validation ordering.

Nor should you conclude that **every** exception thrown by a library has an explicit message. A library method might dereference null itself and let the JVM generate an NPE right inside library code; or the library might explicitly throw an NPE with no message. To know which, look at the **stack trace, source, or corresponding API contract**.

## 9. Diagnosing NPEs in an Application

Practical workflow:

1. **Read the top frame and relevant call path in the stack trace.** It tells you where the NPE was recorded, not necessarily where the null data was created.
2. **Read `getMessage()`, but do not parse it as a fixed format.** For JVM-generated NPEs, Helpful NPE usually points to the failing operation/null path; for explicit NPEs, the throwing code determines the message.
3. **Determine parameter contracts:** is the parameter allowed to be null? If not, add validation at the right boundary with `Objects.requireNonNull` and a clear message.
4. **Trace the data origin:** constructor, database read, API, map lookup, parser, or logic branch that produced null.
5. **Test missing-data cases properly:** test both invalid inputs and valid business flows. If missing data is a valid case, design the API to express it explicitly via an optional result, appropriate default, or dedicated result type instead of accidentally dereferencing.
6. **Fix the root cause, not the symptom:** avoid broadly catching NPEs to return `null` or empty strings and masking design flaws.

Example of an API expecting a required name:

```java
static String displayName(String name) {
    return java.util.Objects.requireNonNull(
            name, "name is required"
    ).strip();
}
```

This check alone cannot guarantee the string after `strip()` is non-empty. If the contract rejects blank strings, add domain validation and an appropriate exception:

```java
static String displayName(String name) {
    name = java.util.Objects.requireNonNull(name, "name is required").strip();
    if (name.isEmpty()) {
        throw new IllegalArgumentException("name must not be blank");
    }
    return name;
}
```

These two methods with the same signature are **two alternatives**, not placed together in the same class. The second example shows the difference between a **missing null reference** and a **value failing a business rule**.

## 10. What Should NPE Tests Assert?

If a project uses JUnit Jupiter, appropriate checks include:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class NullChecksTest {
    @Test
    void explicitlyRejectedNullHasMessage() {
        NullPointerException ex = assertThrows(
                NullPointerException.class,
                () -> java.util.Objects.requireNonNull(null, "customer")
        );
        assertEquals("customer", ex.getMessage());
    }

    @Test
    void validInputIsAccepted() {
        String value = java.util.Objects.requireNonNull("Java", "value");
        assertEquals("Java", value);
    }
}
```

This is a **test class** depending on JUnit Jupiter configured in the project, not a standalone Java SE program runnable with `javac` alone. When testing the contract of `Objects.requireNonNull`, asserting the explicit message makes sense because you control that message.

Conversely, **do not assert the full verbatim JVM Helpful NPE message** in ordinary unit tests. Detailed text can depend on compiler, debug info, VM, or options. If the test's goal is verifying proper null handling, assert the exception type or API behavior; if the goal is specifically testing the JVM feature, the runtime configuration and environment must be tightly controlled.

### Short Checklist

| Test Case | What to Verify |
| --- | --- |
| Required argument is `null` | Explicitly rejected with the exception type per API contract |
| Valid argument | Accepted, result and normalized value are correct |
| `throw new NullPointerException("...")` | Explicit message matches the created string |
| `throw new NullPointerException()` | Do not expect Helpful NPE to auto-generate a message |
| `Objects.requireNonNull(null, "x")` | NPE has message `"x"` |
| `null` dereference with Helpful NPE enabled | Details assist diagnostics; do not depend on exact wording |
| Errors logged/sent externally | Does not expose stack traces or sensitive details to clients |

## 11. Common Misconceptions

| Wrong Assumption | What Is True |
| --- | --- |
| "Every NPE on Java 17 has a `Cannot ... because ...` message" | Only eligible NPEs directly created by the JVM can get Helpful NPE; explicit NPEs use their own message or `null` |
| "`throw new NullPointerException()` gets an automatic message when the flag is on" | No; messages are not synthesized from bytecode for manually created/thrown NPEs |
| "`Objects.requireNonNull` and `someObject.method()` on null give the same message" | `requireNonNull` performs an explicit check; dereference can produce a Helpful NPE |
| "Having a detailed message tells you immediately why the data was null" | It only points out the failing operation/null expression path near the error, not the upstream root cause |
| "Enabling Helpful NPE prevents null errors" | It is only a diagnostic improvement, not automatic NPE prevention |
| "Java 14 always enables Helpful NPE by default" | Java 14 introduced the feature disabled by default; Java 15+ enabled it by default on HotSpot |
| "You can rely on `getMessage()` contents as a stable API protocol" | Do not parse exact VM messages; use contracts, exception types, and logging |
| "Every null case should throw an NPE" | Missing required references can use NPE; malformed/invalid domain values should follow the appropriate contract |
| "If you have a stack trace, you can send it verbatim to clients" | Technical info can reveal internals; separate public errors from secure logs |

## 12. Self-Check

**Question 1:** Why can these two snippets both receive `null` yet differ in `getMessage()`?

```java
String text = null;
// text.length(); // JVM directly detects null dereference.
// throw new NullPointerException("text required"); // Code constructs the exception.
```

**Answer:** `text.length()` lets the JVM create an NPE for invoking on null, so it can have a Helpful NPE; `throw new` creates an explicit exception whose `getMessage()` equals `"text required"`. Both lines are commented out to avoid halting an example program.

**Question 2:** What does `Objects.requireNonNull(null, "email")` return?

**Answer:** It returns no value; it throws `NullPointerException` with message `"email"`.

**Question 3:** Does using `-XX:-ShowCodeDetailsInExceptionMessages` cause `new NullPointerException("explicit")` to lose its message?

**Answer:** No. The option controls JVM-generated Helpful NPE content and does not strip messages supplied to an exception's constructor.

**Question 4:** Why is an NPE with `Cannot invoke ... because ... is null` not enough on its own to fix a bug thoroughly?

**Answer:** It usually indicates which expression was null at the failing operation, but does not explain which code branch, service, database, or input contract caused the data to be null. You need to investigate the origin and write appropriate tests.

**Key takeaway:** Distinguishing **where the exception is created** is the key: JVM-created NPEs can leverage Helpful NPE bytecode analysis for rich contextual messages, while explicitly thrown NPEs or `Objects.requireNonNull` use code-chosen messages. In modern Java, use Helpful NPEs to debug, use validation to express data contracts, and never turn JVM diagnostic text into a required API.

### Official Documentation

- [JEP 358 — Helpful NullPointerExceptions](https://openjdk.org/jeps/358).
- [JDK 15 Release Notes — Enable ShowCodeDetailsInExceptionMessages by default](https://www.oracle.com/java/technologies/javase/15-relnote-issues.html).
- [Java SE API — NullPointerException](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/NullPointerException.html).
- [Java SE API — Objects.requireNonNull](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Objects.html#requireNonNull(T,java.lang.String)).