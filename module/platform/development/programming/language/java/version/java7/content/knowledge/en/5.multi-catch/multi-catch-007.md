# Java 7 — Multi-catch: Choosing Shared Handling, Separate Handling, or Exception Translation

## Learning objectives

Since Java 7, a `catch` clause can list **multiple exception types** separated by `|`, such as `catch (IOException | ParseException e)`. This **multi-catch** syntax remains supported on modern JDKs. It reduces code duplication when multiple error types **genuinely share the same handling policy**, without replacing careful thought about error semantics and method contracts.

This lesson addresses three common decisions in exception handling:

1. **Shared handling:** Two or more distinct exceptions require the same outcome, action, or policy, so combine them in a multi-catch.
2. **Separate handling:** Two exceptions lead to different business actions (for example, asking to fix data versus reporting that the data source is unavailable), so use separate `catch` blocks.
3. **Exception translation:** An API layer needs to hide low-level details and emit an exception meaningful to the caller; preserve the original cause via `cause`.

Additionally, you need to know when **not to handle here** and instead let the exception propagate (propagate/rethrow). That is a valid option, not a design failure.

After this lesson, you will be able to write and run the examples on **JDK 17+**, distinguish syntactic grouping from business decision-making, preserve error causes, and avoid common multi-catch mistakes. All of this knowledge remains applicable today.

## 1. Foundation: `catch` is only meaningful when tied to a policy

When an operation reading or converting data can throw `IOException` or `ParseException`, the developer must decide who is responsible for the error. Two caught exception types do not automatically imply they need the same response.

```java
try {
    process();
} catch (IOException | ParseException e) {
    // Valid only when both errors share the same handling policy.
}
```

This is an **illustrative snippet**, where `process()` is a hypothetical operation capable of throwing both exception types; it is not a standalone Java class. The `catch (A | B e)` syntax does just one thing: if a thrown exception **belongs to `A` or `B` (including their subclasses)** and reaches this `catch`, the same `catch` body handles it.

The most important part is **what the `catch` body does**:

- Is there enough information to recover or produce a final response?
- Is the error transient, a data error, a configuration error, or a programming bug? Do not infer policy solely from exception class names.
- Does the caller need to know the difference between the causes?
- Should the error be translated into a business/application-layer exception instead of throwing a low-level `IOException` across the entire architecture?
- If it cannot be handled here, is it better to keep the original exception and `throw e`?
- At which layer is an error already logged? Avoid logging redundantly at every layer.

**Core rule:** Choose the **handling policy first, and `catch` syntax second**. Multi-catch is a tool for expressing a decision; it does not make the decision for the programmer.

## 2. Quick decision matrix

| Situation | Choice | Why |
| --- | --- | --- |
| `IOException` and `ParseException` are both permitted to return the same `UNAVAILABLE` result at the current boundary | Multi-catch with one shared handling body | Reduces duplicate logic; intentionally does not distinguish the two errors at the boundary |
| Malformed input requires `FIX_INPUT`, transient source failure requires `RETRY_LATER` | Two separate `catch` blocks | Policies and recovery guidance differ |
| Data-access layer throws low-level exceptions, while public API promises `RequestLoadException` | Catch and **translate**, often using multi-catch | Preserves API abstraction; adds business context and retains `cause` |
| Current layer cannot handle properly, caller knows how to resolve `IOException`/`ParseException` | Rethrow/propagate, optionally using multi-catch for shared pre-throw action | Avoids pretending to handle or losing original details |
| One exception needs retry, the other must halt immediately; only logging is shared | Use separate `catch` blocks and call a shared logging helper | Does not force a shared policy just to avoid a few duplicate lines |
| All errors can be handled using a contract-defined fallback | Multi-catch **the specific identified types** | Avoids overly broad `catch (Exception)`/`Throwable` |
| Need special handling for one subtype of `IOException` | `catch` subtype first, `catch IOException` second | Multi-catch does not permit combining a subtype with its superclass |

These three directions are **not mutually exclusive**. For instance, “exception translation” is an **action**, whereas “multi-catch” is a **way to group exception types that undergo the same action**. You can use `catch (IOException | ParseException e)` to throw the same business-level exception if the new contract permits.

In the example “I/O error needs retry”, that is a **convention of the simulated problem**. In production, not every `IOException` can be safely retried. A failed disk, missing permissions, or a transiently dropped connection have different remedies; retry only when error source, idempotency, and retry limits allow.

## 3. Option A — Shared handling via multi-catch

### 3.1. When is it right?

Suppose a health/status probe is allowed to return `UNAVAILABLE` if it **cannot read the source** or **cannot parse the record**. At this specific call site, the contract may intentionally merge both into a single unavailable status; other layers can still track root causes if needed.

If two separate `catch` blocks would both just `return "UNAVAILABLE";`, multi-catch expresses this concisely without duplication. However, if the UI must distinguish “fix data” from “try again”, that merged policy is inappropriate—use Option B.

### Complete program: `SharedPolicyDemo.java`

```java
import java.io.IOException;
import java.text.ParseException;

public final class SharedPolicyDemo {
    private static String execute(String scenario)
            throws IOException, ParseException {
        if ("io".equals(scenario)) {
            throw new IOException("source unavailable");
        }
        if ("parse".equals(scenario)) {
            throw new ParseException("invalid record", 0);
        }
        return "READY";
    }

    private static String handle(String scenario) {
        try {
            return execute(scenario);
        } catch (IOException | ParseException e) {
            return "UNAVAILABLE";
        }
    }

    public static void main(String[] args) {
        System.out.println("io=" + handle("io"));
        System.out.println("parse=" + handle("parse"));
        System.out.println("ok=" + handle("ok"));
    }
}
```

Run in the directory containing the file:

```bash
javac --release 17 -encoding UTF-8 SharedPolicyDemo.java
java SharedPolicyDemo
```

Exact output:

```text
io=UNAVAILABLE
parse=UNAVAILABLE
ok=READY
```

**Explanation:**

- `execute("io")` throws `IOException` and `execute("parse")` throws `ParseException`.
- `catch (IOException | ParseException e)` catches strictly one of those two exception types (or a subtype of one), not every error that exists in the program.
- `handle`'s policy returns the same `UNAVAILABLE` for both branches. There is no need to inspect the runtime error type to decide, because the policy is unified.
- The `ok` case takes `return "READY";` inside `try` without entering `catch`.
- The example deliberately simulates converting errors into a **return status**, fitting the hypothetical contract of a status probe. **Do not apply this indiscriminately** to operations that must report precise failures; if losing the cause hinders debugging, log at an appropriate boundary or translate the exception with `cause`.

### 3.2. How is multi-catch better than `catch (Exception e)`?

```java
catch (IOException | ParseException e) {
    // Only the two deliberately chosen exception groups.
}
```

differs from:

```java
catch (Exception e) {
    // Broader; can catch unexpected programming bugs as well.
}
```

Both snippets above are **illustrations placed after a `try`**, not complete programs. `catch (Exception e)` can also catch `NullPointerException`, `IllegalArgumentException`, and many other types that do not belong to the fallback policy. Widening the catch scope can **hide bugs**. Catch only the types the current layer knows how to handle properly.

## 4. Option B — Separate handling when error meanings differ

If the system distinguishes **temporarily unavailable source** from **malformed record**, the user or calling task may need two different actions:

- I/O source error under the illustrative contract: suggest `RETRY_LATER`.
- Format error: report `FIX_INPUT` to correct the data before retrying.
- Success: `ACCEPTED`.

Using two separate `catch` clauses lets the code express the difference directly. Do not merge them just because both are checked exceptions.

### Complete program: `DistinctPolicyDemo.java`

```java
import java.io.IOException;
import java.text.ParseException;

public final class DistinctPolicyDemo {
    private static String execute(String scenario)
            throws IOException, ParseException {
        if ("io".equals(scenario)) {
            throw new IOException("source unavailable");
        }
        if ("parse".equals(scenario)) {
            throw new ParseException("invalid record", 0);
        }
        return "ACCEPTED";
    }

    private static String handle(String scenario) {
        try {
            return execute(scenario);
        } catch (IOException e) {
            return "RETRY_LATER";
        } catch (ParseException e) {
            return "FIX_INPUT";
        }
    }

    public static void main(String[] args) {
        System.out.println("io=" + handle("io"));
        System.out.println("parse=" + handle("parse"));
        System.out.println("ok=" + handle("ok"));
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 DistinctPolicyDemo.java
java DistinctPolicyDemo
```

Output:

```text
io=RETRY_LATER
parse=FIX_INPUT
ok=ACCEPTED
```

**Explanation:** The same two exceptions as in `SharedPolicyDemo`, yet **different policies produce different outcomes**. `IOException` leads to a retry plan under the simulated contract; `ParseException` forces fixing the input. Two-`catch` syntax is not “outdated”—it remains the right choice when business meanings differ.

In real applications, do not treat `IOException` as synonymous with “flaky network”. You may need finer classification by **context**, subtype, error code, safe repeatability of the operation, and deadlines. If there is insufficient information to decide on a retry, it is better to **propagate** or use a specific domain error instead of returning a misleading label to the caller.

### 4.1. Two `catch` blocks can share a helper while keeping separate policies

```java
try {
    process();
} catch (IOException e) {
    recordFailure(e);
    scheduleRetry(e);
} catch (ParseException e) {
    recordFailure(e);
    rejectInput(e);
}
```

This snippet assumes **a context with existing helpers `process`, `recordFailure`, `scheduleRetry`, and `rejectInput`**, not a standalone runnable program. Both branches share the `recordFailure` operation yet have **different recovery policies**. Calling a shared helper is better than combining into one `catch` and writing an `if (e instanceof ...)` chain only to split the meanings back apart.

Helpers in real applications should use a consistent observability mechanism. Avoid logging the same stack trace in the repository, service, and API layers if an outer layer is already responsible for reporting.

### 4.2. Catch order when inheritance is involved

For different subtypes of the same exception family, the specific clause must precede the broader clause:

```java
try {
    readFile();
} catch (java.io.FileNotFoundException e) {
    // Policy for file-not-found cases.
} catch (IOException e) {
    // Policy for remaining I/O errors.
}
```

This is an illustrative snippet; `readFile()` must be defined in a concrete program. `FileNotFoundException` is a subtype of `IOException`. If `catch (IOException e)` is placed first, the trailing `FileNotFoundException` clause becomes unselectable and causes a compile error.

**Do not write** `catch (FileNotFoundException | IOException e)`. Multi-catch **does not allow alternatives with a subtype/supertype relationship**; `IOException` already includes `FileNotFoundException`. When a single shared policy is needed, `catch (IOException e)` suffices. When distinct policies are needed, use two `catch` clauses in proper order as shown above.

## 5. Option C — Exception translation to preserve API abstraction

In a layered architecture, an application layer may not want callers to know about `IOException` or `ParseException` from the data-loading layer. Callers only need to understand **unable to load request**.

In that case, instead of swallowing the error or leaking low-level details, you can translate it into `RequestLoadException`. The key is **preserving the cause** via the `super(message, cause)` constructor so diagnostics can still trace back to the original exception.

### Complete program: `TranslatePolicyDemo.java`

```java
import java.io.IOException;
import java.text.ParseException;

public final class TranslatePolicyDemo {
    static final class RequestLoadException extends RuntimeException {
        RequestLoadException(String message, Throwable cause) {
            super(message, cause);
        }
    }

    private static String load(String scenario) {
        try {
            return readRaw(scenario);
        } catch (IOException | ParseException e) {
            throw new RequestLoadException("request load failed", e);
        }
    }

    private static String readRaw(String scenario)
            throws IOException, ParseException {
        if ("io".equals(scenario)) {
            throw new IOException("source unavailable");
        }
        if ("parse".equals(scenario)) {
            throw new ParseException("invalid record", 0);
        }
        return "READY";
    }

    public static void main(String[] args) {
        for (String scenario : new String[]{"ok", "io", "parse"}) {
            try {
                System.out.println(scenario + "=" + load(scenario));
            } catch (RequestLoadException e) {
                System.out.println(scenario + "=" + e.getMessage()
                        + "; cause=" + e.getCause().getClass().getSimpleName());
            }
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 TranslatePolicyDemo.java
java TranslatePolicyDemo
```

Output:

```text
ok=READY
io=request load failed; cause=IOException
parse=request load failed; cause=ParseException
```

**Role of the three layers:**

1. `readRaw` is the point capable of producing checked exceptions tied to low-level operations.
2. `load` maps both causes into a single **application-layer** exception. It still uses multi-catch because both lead to the same “unable to load request” policy.
3. The caller catches `RequestLoadException` and does not need `load` to declare `throws IOException, ParseException`, because in this example `RequestLoadException` is defined as a subclass of `RuntimeException`.
4. `e.getCause()` still reveals the original error; this differs from `new RequestLoadException("request load failed", null)` or creating a new exception while dropping the cause.

### 5.1. When to translate to checked versus unchecked?

There is no rule that “every low-level exception must become a runtime exception”. This is an **API contract decision**:

- **Checked domain exception:** appropriate if callers are designed to recognize it and have a mandatory recovery action to consider; the method signature declares `throws YourCheckedException`.
- **Unchecked domain exception:** can be appropriate when the caller has no way to recover at the call site and policy is typically handled at a request/job boundary. Still document the contract and avoid hiding unexpected errors.
- **Keep original type:** appropriate when the calling layer's interface intentionally exposes those technical details and the caller can genuinely handle them.
- **Convert to a regular result (`Result`/status/enum):** appropriate only if failure is an expected business state with a transparent representation. Never return a fake success automatically.

**Do not convert checked to unchecked solely “to make the code compile”.** Determine what the caller needs to know, which layer can handle it, and what the API requires.

### 5.2. Preserving context and avoiding loss of cause

A good translation carries a business-appropriate message, such as `"request load failed"`, and preserves the original `Throwable` in the cause. If you need to include a request ID or source name for traceability, put only **non-sensitive** details in the message/log. Avoid exposing internal data, secret paths, or inappropriate details in public responses.

Avoid **repeatedly translating across many layers** when it adds no semantic value—such as wrapping `AException` into `BException` and then `CException` without clear contract boundaries. If multiple layers all log and wrap, stack traces become hard to read and alerts multiply.

### 5.3. Translation differs from rethrow

```java
catch (IOException | ParseException e) {
    throw e; // Propagates the exact same original exception object.
}
```

versus:

```java
catch (IOException | ParseException e) {
    throw new RequestLoadException("request load failed", e);
    // Throws a new exception object, of a new type, with cause pointing to e.
}
```

These are **two illustrative alternative branches**; the second requires the `RequestLoadException` class as defined in the complete program. `throw e` preserves both the exception type and object, though callers must still handle checked exceptions per Java rules. `throw new ...` changes the exception type the caller sees, so it must be chosen deliberately.

## 6. Option D — Not handling here: controlled rethrow

An intermediate layer may need to perform a shared observation step (such as recording a metric) and then let the exception **reach a caller with sufficient context**. Java supports rethrowing without wrapping every time.

### Complete program: `RethrowPolicyDemo.java`

```java
import java.io.IOException;
import java.text.ParseException;

public final class RethrowPolicyDemo {
    private static void parse(String scenario)
            throws IOException, ParseException {
        try {
            if ("io".equals(scenario)) {
                throw new IOException("offline");
            }
            if ("parse".equals(scenario)) {
                throw new ParseException("bad request", 0);
            }
        } catch (IOException | ParseException e) {
            System.out.println("observed=" + e.getClass().getSimpleName());
            throw e;
        }
    }

    public static void main(String[] args) {
        for (String scenario : new String[]{"io", "parse", "ok"}) {
            try {
                parse(scenario);
                System.out.println(scenario + "=OK");
            } catch (IOException | ParseException e) {
                System.out.println(scenario + "=PROPAGATED");
            }
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 RethrowPolicyDemo.java
java RethrowPolicyDemo
```

Output:

```text
observed=IOException
io=PROPAGATED
observed=ParseException
parse=PROPAGATED
ok=OK
```

**Explanation:**

- `parse` observes the exception type without making it disappear; `throw e` passes the error to the caller.
- Caller `main` catches the same two exception types and can make its own decision.
- `parse`'s signature declares `throws IOException, ParseException`; that is part of the compile-time contract for checked exceptions.
- Multi-catch from Java 7 allows expressing a shared `catch` body. On rethrow, the compiler applies checked-exception analysis based on the types that can be thrown; the example compiled on JDK 17.
- Be cautious about logging before `throw e`: if the caller also logs the same stack trace, the system may log the failure twice. A metric free of sensitive data can be useful, yet a consistent observability convention is still needed.

**The “let the exception propagate directly” option is also valid:** If a method merely delegates and has nothing to do here, you can omit `try/catch` in the intermediate layer and declare/propagate exceptions per the proper contract. Do not add a `catch` just to `throw e` when it adds no value.

## 7. Multi-catch syntax rules to remember

### 7.1. Syntax and meaning of `|`

```java
catch (IOException | ParseException e) {
    // Shared handling.
}
```

This snippet is one `catch` for an enclosing `try`; **do not write** `catch (IOException e | ParseException e)` because only **one** variable name `e` follows the list of alternative types.

`IOException` and `ParseException` are two types with no direct inheritance relationship. Each type can have matching subtypes caught. Listing both types is an **OR rule when catching exceptions**, not a data type intersection or a bitwise operation on numeric values.

### 7.2. Do not combine two alternatives with an inheritance relationship

```java
// INTENTIONALLY WRONG: FileNotFoundException is a subclass of IOException.
catch (java.io.FileNotFoundException | IOException e) {
    System.out.println(e.getMessage());
}
```

This example is an **intentionally invalid fragment** and cannot compile. According to the Java Language Specification, if one type in the list is a subtype of another type also in the list, the multi-catch is rejected. Replace with `catch (IOException e)` if shared handling is desired, or write two separate `catch` clauses with the specific clause first if different policies are desired.

### 7.3. The multi-catch parameter is implicitly `final`

```java
// INTENTIONALLY WRONG: cannot reassign a multi-catch parameter.
catch (IOException | ParseException e) {
    e = new IOException("replacement");
}
```

This is an **intentionally invalid code fragment**. The variable `e` in a multi-catch is **treated as declared `final`**; the compiler forbids reassignment. This does not prevent calling `e.getMessage()`, `e.getCause()`, or `throw e`. Nor does it prevent creating a **new** exception via `new DomainException(..., e)` and throwing it, because that does not reassign `e`.

In a multi-catch, the usable static type of `e` is based on the appropriate common type of the alternatives. You cannot arbitrarily call a method present only on `IOException` and absent from the common type. If a branch's behavior genuinely requires a specific method, two `catch` blocks are usually clearer to express.

### 7.4. Checked exceptions are still checked

Multi-catch does not disable checked-exception rules:

- A method that can throw an uncaught checked exception must declare the corresponding `throws` or translate it into another appropriate exception type.
- `catch (IOException | ParseException e)` catches only the listed types or their subtypes; it does not automatically handle a different checked exception.
- `throw e` may require a `throws IOException, ParseException` contract on the enclosing method.
- Switching to `catch (Exception e)` to avoid thinking about exception types is poor practice; it can also accidentally catch unexpected runtime exceptions.

### 7.5. `catch` ordering still matters

The `catch` clauses of a `try` are evaluated in order. When there are subtype and supertype clauses, put the subtype first. For two unrelated exceptions like `IOException` and `ParseException`, choosing shared or separate handling is dictated by policy; do not invent an artificial ordering by “severity” of class names.

### 7.6. When to clean up resources

If an operation uses files, streams, or `AutoCloseable` resources, use **try-with-resources** to close them properly; do not treat multi-catch as a closing mechanism. Both features work well together:

```java
try (java.io.BufferedReader reader =
             java.nio.file.Files.newBufferedReader(path)) {
    // Read/parse data; may throw IOException or another exception.
} catch (IOException | ParseException e) {
    // Apply policy when these exceptions can genuinely occur.
}
```

This is an **illustration with undefined `path` variable and parsing operations**, not a standalone program. In a real program, `ParseException` must be throwable from the `try` block (or from a method it calls) for that checked type to be valid in `catch`. Try-with-resources handles resource lifecycle; multi-catch handles exception grouping. Do not use a manual `finally` block to close resources when try-with-resources expresses the requirement cleanly.

## 8. How to decide via a sequence of questions

When encountering multiple `catch` blocks with duplicate code, do not reach for `|` immediately. Answer in order:

**Question 1 — Does the current layer have enough context to decide?**

- **No:** let the exception propagate upward or add needed context with a domain exception carrying `cause`.
- **Yes:** determine the exact recovery action/outcome for each exception group.

**Question 2 — Do all exception types under consideration genuinely share the exact same action?**

- **Yes:** use multi-catch with a specific type list if the types have no subtype relationship with each other.
- **No:** use separate `catch` blocks; extract only auxiliary steps (logging/metrics) into a helper if useful.

**Question 3 — Should the caller know the low-level exception type?**

- **Yes, because the caller has defined handling logic:** preserve/rethrow those exceptions.
- **No, because the API contract describes business/application errors:** translate into an appropriately named exception and attach `cause`.

**Question 4 — Are you inadvertently masking errors?**

- Returning a fake success result after an exception can cause corrupt data to be ignored.
- Broadly catching `Exception` to avoid declaring types can lose signals of programming bugs.
- Logging and swallowing an error while the caller assumes success can corrupt transactions.

**Question 5 — What must be tested before accepting the design?**

- Response for every error type, not only the happy path.
- Exact exception type propagated or translated.
- `getCause()` pointing to the original error in translation cases.
- No duplicate catches or invalid hierarchy; checked types verified by the compiler.
- No unintended repeated retries or commits.

In summary:

| Practical decision | Selection signal |
| --- | --- |
| Shared | Same business intent, same action, same outcome |
| Distinct | Different recoverability, caller responsibility, message, or action |
| Translate | Convert from internal error model to calling layer's contract, preserving cause |
| Rethrow | Cannot handle here yet; preserve type/object and delegate to caller |

## 9. Mandatory test matrix and reference results

The four programs above use fixed inputs without requiring real files or network access. You can verify them with `javac --release 17` to ensure they do not rely on syntax newer than Java 17 compatibility.

| Program | Input/scenario | Expected | Meaning |
| --- | --- | --- | --- |
| `SharedPolicyDemo` | `io` | `UNAVAILABLE` | Shared handling of IOException |
| `SharedPolicyDemo` | `parse` | `UNAVAILABLE` | Shared handling of ParseException |
| `SharedPolicyDemo` | `ok` | `READY` | Does not enter catch on success |
| `DistinctPolicyDemo` | `io` | `RETRY_LATER` | Separate policy for source error |
| `DistinctPolicyDemo` | `parse` | `FIX_INPUT` | Separate policy for format error |
| `DistinctPolicyDemo` | `ok` | `ACCEPTED` | Does not conflate success and failure |
| `TranslatePolicyDemo` | `io` | `RequestLoadException` with cause `IOException` | Translates type and preserves original error |
| `TranslatePolicyDemo` | `parse` | `RequestLoadException` with cause `ParseException` | Translates type and preserves original error |
| `TranslatePolicyDemo` | `ok` | `READY` | Creates no exception on success |
| `RethrowPolicyDemo` | `io` and `parse` | Caller receives the same thrown error types | Preserves original exception for caller handling |
| `RethrowPolicyDemo` | `ok` | `OK` | Produces no false failure |

### Negative verification with `javac`

The following three errors should be caught via **compile tests**, without waiting for runtime:

1. `catch (FileNotFoundException | IOException e)` — **FAIL** because the two alternatives have a subclass/superclass relationship.
2. Assigning `e = new IOException()` inside `catch (IOException | ParseException e)` — **FAIL** because `e` is an implicitly `final` parameter.
3. A method declaring `throws IOException` while an uncaught `ParseException` can escape — **FAIL** due to an incomplete checked-exception contract.

Intentionally invalid cases should be tested in **standalone files** compiled separately one by one. Compiler diagnostics vary by version; what to verify is that compilation exits with failure and for the expected reason. Do not put them in the same file as the runnable sample programs.

### Testing cause translation

With `TranslatePolicyDemo`, try changing:

```java
throw new RequestLoadException("request load failed", e);
```

to a version that drops the cause (if the constructor allows). Ask: can the caller still observe `IOException`/`ParseException` from `getCause()`? With the proper version above, yes; that is a crucial requirement for reliable translation. Never make that change in production code merely to “reduce error details”.

## 10. Important anti-patterns

### 10.1. Grouping “for brevity” despite different policies

```java
catch (IOException | ParseException e) {
    return "RETRY_LATER";
}
```

If a format parse error cannot fix itself upon retry, this policy can cause the system to retry pointlessly. It is valid only when **business requirements** allow grouping both under retry; it cannot be inferred from syntax.

### 10.2. Catching `Exception` and returning success

```java
catch (Exception e) {
    return "SUCCESS";
}
```

In a workflow with side effects, this corrupts state. Return a success result only when the business operation truly completed per contract, not to hide stack traces or make tests pass.

### 10.3. Translating an exception while dropping the cause

```java
// Loses the original cause if the constructor does not store cause.
throw new IllegalStateException("request load failed");
```

Placed inside `catch`, this line erases the causal link to the initial exception. When translating, prefer a constructor accepting `cause`:

```java
throw new IllegalStateException("request load failed", e);
```

These two lines are illustrative examples; the second must be in a scope where `e` is the actual cause.

### 10.4. Converting all checked exceptions into unchecked ones

Wrapping every `IOException`, `ParseException`, and other exception in a generic `RuntimeException` can lose recovery decisions that callers are supposed to handle. Translate only at meaningful boundaries, with clear exception types and contracts.

### 10.5. Catching overlapping subclass relationships

`catch (FileNotFoundException | IOException e)` is invalid. Do not solve it with `catch (Exception e)`. If they share a policy, use `catch (IOException e)`; if policies differ, split into two clauses with the subtype first.

### 10.6. Logging at every layer or swallowing errors completely

An exception traversing multiple layers can be logged 3–4 times for a single incident. Conversely, an empty `catch` leaves no trace and makes the system hard to diagnose. Choose the right places to handle, observe, and propagate according to the application architecture.

### 10.7. Uncontrolled retries

Returning `RETRY_LATER` or triggering a retry does not mean re-execution is safe. You must consider attempt limits, backoff, timeouts, and idempotency. Exception type supplies **part** of the information; it is not enough to replace decisions about side effects.

### 10.8. Using `instanceof` inside a multi-catch to rebuild branches

```java
catch (IOException | ParseException e) {
    if (e instanceof IOException) {
        // Specific handling for I/O.
    } else {
        // Specific handling for parsing.
    }
}
```

This illustrative snippet is not a syntax error, yet when the two actions genuinely differ and have no shared policy, **two separate `catch` blocks** are usually easier to read and maintain. If there is a shared step followed by complex distinct steps, consider a helper or refactoring at the responsibility layer instead of building a confusing `instanceof` tree.

## 11. Practice exercises

**Exercise 1 — Choose shared or distinct.** A configuration loader encounters `IOException` when the file is unavailable or `ParseException` when the file format is invalid. The caller can fix the config file, but cannot fix the connection to storage. Should a shared `RETRY_LATER` code be returned? Explain the condition for using multi-catch.

**Exercise 2 — Adjust policy.** Using `SharedPolicyDemo` as a base, create a version that returns `RETRY_LATER` for `IOException` and `FIX_INPUT` for `ParseException`. Compare stdout with `DistinctPolicyDemo` and explain why a single shared `catch` is not used.

**Exercise 3 — Exception translation.** Extend `TranslatePolicyDemo` so the domain message includes a safe operation name such as `"load request"`. Test that `getCause()` still returns the exact original exception type. Why should technical messages not be returned directly to end users?

**Exercise 4 — Rethrow.** In `RethrowPolicyDemo`, remove the entire `catch` at the `parse` layer so statements inside the method throw errors directly under the `throws` declaration. Observe how output changes on the `observed=...` lines while the caller still receives the errors. When is a log-only `catch` unnecessary?

**Exercise 5 — Subclass.** Design the policy “file does not exist: report `CREATE_FILE`; other I/O errors: report `CHECK_SOURCE`”. Write two `catch` clauses in proper order. Explain why `FileNotFoundException | IOException` is prohibited in a single multi-catch.

**Exercise 6 — Diagnostics.** Write short answers for three compile errors: subclass relationship, implicitly final catch parameter, and missing checked exception in `throws`. Distinguish compiler errors from business logic errors in `SharedPolicyDemo`/`DistinctPolicyDemo`.

### Code review checklist

- [ ] Clearly identify who is responsible for handling each error type; do not group solely to shorten code.
- [ ] If using multi-catch, alternatives are independent with respect to subtype/supertype relationships.
- [ ] A shared handler exists only when **the policies for the error types are identical**.
- [ ] If policies differ, use separate `catch` blocks and place subtype before supertype when needed.
- [ ] If translating exceptions, the new exception type is meaningful at the API layer and **preserves cause**.
- [ ] Do not turn checked exceptions into unchecked ones merely to silence compile errors.
- [ ] If unable to handle here, propagate/rethrow; do not fabricate a fake success result.
- [ ] Avoid catching too broadly, empty catches, duplicate logging, or blind retries.
- [ ] Include tests for every error type and success case; checked types verified by `javac`.
- [ ] Manage I/O resources separately using an appropriate resource-closing mechanism.

## Official documentation that still applies

- [Java Language Specification 17 — §14.20: `try`, `catch`, and multi-catch](https://docs.oracle.com/javase/specs/jls/se17/html/jls-14.html#jls-14.20): type alternatives, subtype relationships, implicitly `final` catch parameter, catch ordering.
- [Java Language Specification 17 — Chapter 11: Exceptions](https://docs.oracle.com/javase/specs/jls/se17/html/jls-11.html): checked exceptions, analysis of throwable and catchable exceptions.
- [Dev.java — Catching and Handling Exceptions](https://dev.java/learn/catching-and-handling-exceptions/): modern Java guide on exception handling patterns, multi-catch, propagation.
- [Oracle — Catching Multiple Exception Types and Rethrowing Exceptions](https://docs.oracle.com/javase/8/docs/technotes/guides/language/catch-multiple.html): original Java 7 feature documentation describing multi-catch and precise rethrow; these rules remain maintained by current Java specifications.

**Conclusion:** `catch (A | B e)` is a good choice when **A and B genuinely share the same policy**; if consequences differ, keep separate `catch`es; if the caller should only see a higher-abstraction error, **translate with cause**; if the current layer cannot decide yet, **rethrow/propagate**. Base the decision on contract and recoverability, not merely on shortening code.
