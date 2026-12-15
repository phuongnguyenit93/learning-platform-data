# Distinguishing a Null Object from Field Reads or Method Calls — NullPointerException Diagnostics

## Objectives

A `NullPointerException` (NPE) does not merely say "there is a `null` somewhere." To find the real bug, you need to determine **which target reference (*receiver*) is null** and **which instance field or instance method the JVM was trying to read or invoke** on that reference. This topic is especially important for multi-level expressions such as `user.profile.city` and `user.profile().city().length()`: a single line can contain multiple potential NPE sites.

After this lesson, you will be able to:

1. Distinguish a null receiver from a field **whose value is** null and a method **that returns** null.
2. Interpret message forms `Cannot read field ...` and `Cannot invoke ...` together with the `because ... is null` clause in Helpful NullPointerExceptions.
3. Pinpoint the failing step in multi-level access chains without blaming every error on the root object or final field.
4. Distinguish JVM-generated NPEs at dereference sites from NPEs explicitly thrown by code or via `Objects.requireNonNull`.
5. Use stack traces, intermediate value debugging, edge-case tests, and data contracts to fix the root cause rather than merely catching and ignoring errors.
6. Compile and run Java 17+ examples with stable stdout and observe detailed messages according to your actual environment.

**Version note:** The Helpful NPE mechanism (JEP 358) was introduced in Java 14, enabled by default in HotSpot starting in Java 15, and remains supported in modern Java. The examples here use **JDK 17 and later**, without deprecated APIs or preview features.

## 1. Null Is Not an Object

A reference-type variable can hold `null`:

```java
String name = null;
```

The snippet above is **valid** and does not throw an NPE by itself. Checking `name == null` is also valid, and passing a null value as an argument does not automatically create an NPE. An NPE occurs when the program performs an action that **requires an actual object**:

```java
String name = null;
int n = name.length(); // NullPointerException: invoking a method on null.
```

Common operations that can cause an NPE include calling an instance method, reading/writing an instance field, accessing an element or length of a null array, unboxing a null wrapper, and `throw`ing a null reference. This lesson focuses on the first two behaviors.

A principle to keep in mind: **reading a null value** is different from **trying to read a field or call a method on that null value itself**.

## 2. Reading a Field: The Receiver Differs from the Stored Value

Suppose we have the following classes (these are illustrative declarations without `main`):

```java
final class Profile {
    String city;
    Profile(String city) {
        this.city = city;
    }
}

final class User {
    Profile profile;
    User(Profile profile) {
        this.profile = profile;
    }
}
```

### Case A: Null receiver, field cannot be read yet

```java
User user = null;
Profile result = user.profile; // NPE.
```

Here `user` is the **receiver** of reading field `profile`. Because `user == null`, the JVM has no instance from which to read the field; the error occurs directly at `user.profile`. The Helpful NPE message may say `Cannot read field "profile" because ... is null`.

Do not interpret this as "`profile` has a null value": the program **never succeeded in reading the field**. The object holding the field is what is missing.

### Case B: Receiver exists, field holds null — reading is still valid

```java
User user = new User(null);
Profile result = user.profile; // Valid: result == null.
```

This time `user` is a real instance. The JVM reads field `profile` successfully; the returned value is `null`. **Reading a field whose value is null is not an NPE**, as long as the enclosing object is non-null.

However, if you write:

```java
User user = new User(null);
String city = user.profile.city; // NPE when reading city.
```

Java performs two steps:

1. Read `user.profile`: succeeds, yields `null`.
2. Attempt to read `city` from the result of step 1: fails because the **receiver of the second read** is null.

When a detailed message is present, the operation part can be `Cannot read field "city"` and the reason describes `user.profile` as null.

### Case C: Final field is null, but not dereferenced further

```java
User user = new User(new Profile(null));
String city = user.profile.city; // Valid: city == null.
```

Both `user` and `user.profile` are non-null, so reading `city` succeeds. The value of `city` is null. If you then write `city.length()`, **the `length()` call is what throws the NPE**, not the preceding field read.

## 3. Calling a Method: Null Receiver Differs from a Method Returning Null

Add the following instance method inside `User`:

```java
Profile profile() {
    return profile;
}
```

### Null receiver: the method never ran at all

```java
User user = null;
Profile result = user.profile(); // NPE.
```

The JVM tries to invoke instance method `profile()`, but receiver `user` is null. The method body **is never executed**; the message may start with `Cannot invoke "User.profile()"`.

### Method runs normally and returns null

```java
User user = new User(null);
Profile result = user.profile(); // Valid: result == null.
```

The getter ran and returned null according to the field value. **A method returning null does not automatically cause an NPE**.

If you continue:

```java
User user = new User(null);
String city = user.profile().city(); // NPE at the city() call.
```

The `user.profile()` step succeeds and returns null; the subsequent `.city()` step tries to invoke on null and fails. A Helpful NPE can explain that `Profile.city()` cannot be invoked because **the return value of `User.profile()` is null**.

### A null result at the end of a chain

```java
User user = new User(new Profile(null));
int n = user.profile().city().length(); // NPE at length().
```

Suppose `Profile` has an instance method `String city() { return city; }`. Then `profile()` returns a valid object, `city()` runs and returns null, and `length()` causes the NPE. The phrase `Cannot invoke "String.length()"` talks about **the blocked invocation**, not claiming that `city()` failed. That is why you must also read the `because ...` part.

## 4. How to Read a Helpful NPE Message?

A Helpful NPE can express two ideas:

```text
Cannot <action that could not be performed> because <expression yielding null> is null
```

- **Cannot read field:** the JVM tried to read an instance field, but the receiver was null.
- **Cannot invoke:** the JVM tried to call an instance method, but the receiver was null.
- **because ... is null:** describes the intermediate value or expression that fed null into the receiver, which may be a variable, field, or method return value.

| Illustrative Form | Operation Blocked | What to Investigate |
| --- | --- | --- |
| `Cannot read field "profile"` | Reading `.profile` | Is the object before `.profile` null? |
| `Cannot read field "city"` | Reading `.city` | Is the result before `.city` null? |
| `Cannot invoke "User.profile()"` | Calling `profile()` | Is the getter's receiver null? |
| `Cannot invoke "Profile.city()"` | Calling `city()` | Did the preceding getter return null? |
| `Cannot invoke "String.length()"` | Calling `length()` | Is the string from the field/getter null? |

**The messages in the table illustrate shapes, not exact text guaranteed across all JVMs.** The JVM relies on bytecode to reconstruct the path that produced the null receiver; it does not necessarily preserve the exact source expression syntax. Class names may be package-qualified, and variables may appear as symbols such as `<local1>` instead of original names.

This feature adds diagnostic information; it does not replace stack traces or actual value inspection. Even without a Helpful NPE message, the rules about `null` and how to fix the bug **remain unchanged**.

## 5. Runnable Example on Java 17+

Save the file verbatim as **`NullReceiverDiagnosticsDemo.java`**:

```java
import java.util.Objects;

public final class NullReceiverDiagnosticsDemo {
    private NullReceiverDiagnosticsDemo() {
    }

    static final class Profile {
        String city;

        Profile(String city) {
            this.city = city;
        }

        String city() {
            return city;
        }
    }

    static final class User {
        Profile profile;

        User(Profile profile) {
            this.profile = profile;
        }

        Profile profile() {
            return profile;
        }
    }

    @FunctionalInterface
    interface CheckedAction {
        void run();
    }

    static void expectNpe(String label, CheckedAction action) {
        try {
            action.run();
            throw new AssertionError("Expected NPE: " + label);
        } catch (NullPointerException expected) {
            System.out.println(label + " -> NPE");
        }
    }

    public static void main(String[] args) {
        User missingUser = null;
        User missingProfile = new User(null);
        User missingCity = new User(new Profile(null));
        User valid = new User(new Profile("Hue"));

        System.out.println("field value null = "
                + (missingProfile.profile == null));
        System.out.println("method return null = "
                + (missingProfile.profile() == null));
        System.out.println("inner field null = "
                + (missingCity.profile.city == null));

        expectNpe("read field on null user", () -> {
            Profile ignored = missingUser.profile;
        });

        expectNpe("invoke method on null user", () -> {
            Profile ignored = missingUser.profile();
        });

        expectNpe("read field on null profile", () -> {
            String ignored = missingProfile.profile.city;
        });

        expectNpe("invoke on null return value", () -> {
            String ignored = missingProfile.profile().city();
        });

        expectNpe("invoke on null city field", () -> {
            int ignored = missingCity.profile.city.length();
        });

        System.out.println("valid city = " + valid.profile().city());

        try {
            Objects.requireNonNull(missingProfile.profile,
                    "profile required");
            throw new AssertionError("Expected validation NPE");
        } catch (NullPointerException expected) {
            System.out.println("validation = "
                    + expected.getMessage());
        }
    }
}
```

Commands to run on JDK 17 or later:

```bash
javac --release 17 NullReceiverDiagnosticsDemo.java
java NullReceiverDiagnosticsDemo
```

**Expected stdout**, independent of how the JVM formats detailed NPE content:

```text
field value null = true
method return null = true
inner field null = true
read field on null user -> NPE
invoke method on null user -> NPE
read field on null profile -> NPE
invoke on null return value -> NPE
invoke on null city field -> NPE
valid city = Hue
validation = profile required
```

**Explanation of cases:**

1. `missingUser` is null, so `missingUser.profile` fails when **reading a field** and `missingUser.profile()` fails when **calling an instance method**; the getter never runs in the second case.
2. `missingProfile` is a valid object, but its `profile` field is null. Reading the field or calling the getter on its own succeeds and returns null; **only the subsequent access** to `city` or `city()` triggers an NPE.
3. `missingCity.profile` is a valid object with a null `city` field. `missingCity.profile.city` reads null; the subsequent `.length()` fails.
4. `valid.profile().city()` returns `"Hue"` without an exception.
5. `Objects.requireNonNull(..., "profile required")` throws an NPE with a **message explicitly supplied by code**, distinct from the JVM explaining a null dereference.
6. `expectNpe` throws `AssertionError` if a branch expected to fail finishes normally; thus `-> NPE` is printed only when the expected exception type is caught.

The `ignored` variables only force Java to evaluate the expressions and trigger the error at the exact step; the compiler does not require using their values for the code to be valid.

## 6. Observing Details Without Relying on Exact Wording

The main program prints only the exception category so stdout stays stable. If you want to read the actual Helpful NPE, temporarily add the following inside `catch (NullPointerException expected)` in `expectNpe`:

```java
System.err.println(label + ": " + expected.getMessage());
expected.printStackTrace(System.err);
```

These are **two illustrative statements to place inside catch**, not a standalone program. `getMessage()` can explain the failing action and null source; `printStackTrace()` shows the file, method, and line that triggered the exception if the required metadata is present.

To improve local variable names in the message, compile with debug information:

```bash
javac --release 17 -g NullReceiverDiagnosticsDemo.java
java NullReceiverDiagnosticsDemo
```

Per the `javac` tool, `-g` records extra debug information, including local variable names. Without this info, the JVM sometimes only describes a slot like `<local1>`. In addition, `NullPointerException.getMessage()` **can be null** in cases where the JVM no longer has the necessary data (for example, a deserialized NPE).

**Do not write business tests that compare exact `getMessage().equals(...)`:** the message is a JVM/compiler/runtime-dependent detail, not an application contract. Instead, test **exception type, outcomes, and invariants**; use the detailed message for debugging.

### Current JVM Flag

On HotSpot supporting Helpful NPEs, there is an option:

```bash
java -XX:+ShowCodeDetailsInExceptionMessages NullReceiverDiagnosticsDemo
```

This option has been **enabled by default since Java 15** in HotSpot and continues in JDK 17. Therefore, you normally do not need to pass the flag when running programs on JDK 17+. If an environment disables it with `-XX:-ShowCodeDetailsInExceptionMessages`, you may not see detailed content, yet **the same null dereference still throws an NPE**.

Java 14 was the first release to introduce the feature, but the detail flag was **not enabled by default** at launch. This historical note helps explain why logs across environments may differ; the examples in this lesson use only current JDK 17+ invocations without requiring an older release.

## 7. JVM-Generated NPEs vs. Code-Thrown NPEs

Compare three standalone illustrative snippets:

```java
String name = null;
int size = name.length(); // JVM automatically throws NPE due to null receiver.
```

```java
String name = null;
if (name == null) {
    throw new NullPointerException("name is required");
}
```

```java
String name = null;
java.util.Objects.requireNonNull(name, "name is required");
```

Comparison table:

| Scenario | Error Source | Message |
| --- | --- | --- |
| `name.length()` with null `name` | JVM fails at `invoke` | May have Helpful NPE such as `Cannot invoke` |
| `user.profile` with null `user` | JVM fails at `getfield` | May have Helpful NPE such as `Cannot read field` |
| `throw new NullPointerException("...")` | Code explicitly throws | Message passed by code |
| `Objects.requireNonNull(x, "...")` | Explicit precondition check | Message per provided argument |

All four can throw the same `NullPointerException` type, but you should not assume an error from `requireNonNull` necessarily involves a field read or method invocation rejected by the JVM at that line.

Conversely, if code **does not** proactively check for null, Helpful NPEs help pinpoint where the dereference occurred; the long-term fix is usually **preventing unintended null values from reaching that site**.

## 8. Analyzing an Access Chain Link by Link

Example (illustrative code, assuming the corresponding class and instance fields exist):

```java
String city = order.customer.profile.address.city;
```

Split the logic across multiple lines:

```java
Customer customer = order.customer;
Profile profile = customer.profile;
Address address = profile.address;
String city = address.city;
```

- If `order == null`: NPE when reading `order.customer`.
- If `order != null` but `order.customer == null`: first read succeeds; NPE at `customer.profile`.
- If `profile == null`: NPE at `profile.address`.
- If `address == null`: NPE at `address.city`.
- If `address` is non-null but `address.city == null`: the final read **succeeds** and variable `city` receives null; an NPE may occur at a subsequent dereference like `city.length()`.

With a method chain:

```java
String upper = order.customer().city().toUpperCase();
```

Identify each receiver and return value before drawing conclusions. `customer()` might complete successfully and return null, blocking `city()`. `city()` might also execute successfully and return null, blocking `toUpperCase()`.

**Be even more careful:** if the **method body itself** throws an NPE (for example, when accessing an internal field), the stack trace may point to a line inside the method, not a null receiver at the caller. Do not treat every NPE on a line containing `method()` as calling a method on null.

## 9. Special Cases and Rules

### A null field does not fail when merely read

```java
User u = new User(null);
Profile p = u.profile; // Valid: p receives null.
```

### A null receiver fails when reading an instance field

```java
User u = null;
Profile p = u.profile; // NPE right at the field read.
```

### A getter returning null does not fail by itself

```java
User u = new User(null);
Profile p = u.profile(); // Valid: getter returns null.
```

### A null receiver makes an instance method call fail

```java
User u = null;
Profile p = u.profile(); // NPE: cannot invoke.
```

These four standalone snippets should not be pasted verbatim into a single scope with duplicate `u` variable declarations.

**Important exception when describing "calling on null":** `static field` and `static method` members do not depend on an instance, so accessing a static member through a null variable does not necessarily throw an NPE from that static access itself. However, this style is misleading and should be avoided. Prefer `ClassName.staticMember`. All null-receiver analysis in this lesson applies specifically to **instance fields and instance methods**.

Additionally, calling a constructor like `new User(null)` may be valid or rejected depending on the class's validation. A null argument itself is not a dereference.

## 10. Prevention Based on Data Contracts

### Required input: reject early

If `name` is a required parameter:

```java
static String normalizeName(String name) {
    java.util.Objects.requireNonNull(name, "name");
    return name.strip();
}
```

This is an **illustrative method** and must be placed inside a class to compile. Checking at the boundary fails earlier and produces a clearer message; do not wait for an NPE at a `length()` or `strip()` call far from the data source.

### Input allowed to be missing: handle intentionally

```java
static String cityOrUnknown(User user) {
    if (user == null || user.profile == null
            || user.profile.city == null) {
        return "UNKNOWN";
    }
    return user.profile.city;
}
```

This snippet assumes the classes from the example above. Only use a default value like `UNKNOWN` when the contract truly allows missing data. If `city` is required, silently substituting a default can mask upstream bugs.

### `Optional` in Appropriate APIs

If a method **may legitimately find no result** by design, consider returning `Optional<Profile>` and letting the caller handle absence via `map`/`orElse` or appropriate operations. There is no need to replace every field and parameter with `Optional`. Specify clearly whether a method may return null and stay consistent across execution paths.

### Reducing Long Dereference Chains in Business Flows

Splitting `user.profile().city()` into intermediate variables does not fix null by itself, but makes debugging and validation easier to read. Place null checks **where data is received or objects are constructed** if it is an invariant; only check at the point of use when the business domain itself permits absence there.

## 11. Practical Debugging Workflow

1. **Get the stack trace** and identify the failing Java file, method, and line.
2. **Read the action** in the message if present: `Cannot read field` or `Cannot invoke`? Even without a detailed message, you can still break down the source expression.
3. **Identify the receiver of the failing step**, rather than just looking for any field matching a word in the message.
4. **Trace back the null source**: passed argument, uninitialized field, getter returning null, missing query result, race condition, or logic path not handling absent data.
5. **Distinguish implicit vs. explicit NPEs**: `Objects.requireNonNull` already raised a precondition error; do not try to read it as a bytecode message for a method invocation.
6. **Split complex chains** into intermediate variables when needed, or use a debugger to inspect each step.
7. **Check JVM version and flags** if one environment shows Helpful NPEs and another does not; `javac -g` can increase variable name visibility.
8. **Write regression tests** for null root variable, null intermediate field, method returning null, null final data, and full-data paths.
9. **Do not log sensitive information** when printing whole objects or arguments, even when debugging needs detail; prefer field paths and non-secret info.
10. **Fix the upstream cause** instead of broadly `catch (NullPointerException)` and ignoring it. An NPE signals a broken contract or unhandled absence case.

## 12. Practice Exercise

Create a three-level model `Order`, `Customer`, `Address`; `Address` has `String city`. Provide both field access and getters.

**Part A:**

- `Order order = null`, try reading `order.customer`.
- `order` non-null but `customer` null, try reading `order.customer` then `order.customer.address`.
- `Customer` non-null but `address` null, try reading `customer.address` then `customer.address.city`.
- `Address` non-null but `city` null, try reading `address.city` then `city.length()`.
- `customer()` returns null, then try `order.customer().address()`.

For each case, note **what the null receiver is, whether the blocked operation is a field read or a method call, and which prior step returned null normally**.

**Part B:** Write `String requireCity(Order order)`: use `Objects.requireNonNull` to reject required values at each level with distinct messages, returning the string only when complete. Also write `String cityOrUnknown(Order order)` if the business contract allows missing city.

**Part C:** Run with `javac --release 17 -g` and without `-g`, temporarily printing `getMessage()` and `printStackTrace()`. Observe variable name information (if available) but **do not** assert against fixed messages; use exception type and behavior as your primary tests.

**Success criteria:** Demonstrate the difference between "**receiving null**" and "**using null as a receiver**", accurately analyze each link in an expression chain, and place null checks where they match the data contract.

## References

- [OpenJDK JEP 358 — Helpful NullPointerExceptions](https://openjdk.org/jeps/358): design of the feature introduced in Java 14.
- [Oracle Java SE 17 — NullPointerException](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/NullPointerException.html): cases throwing NPE and limitations of `getMessage()`.
- [Oracle Java SE 17 — java command](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html): `-XX:+ShowCodeDetailsInExceptionMessages` option.
- [Oracle Java SE 26 — javac command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html): `-g`, `-g:vars` options.
- [Oracle JDK 15 Release Notes](https://www.oracle.com/java/technologies/javase/15-relnote-issues.html): when Helpful NPEs became enabled by default.

**Key takeaway:** A field containing `null` can still be read successfully, and a method can return `null` without causing an NPE. An NPE appears when Java tries to **read an instance field or invoke an instance method on a null receiver**. Helpful NPEs state clearly which operation failed; you still need to examine the flow that produced null to fix the bug at its root.