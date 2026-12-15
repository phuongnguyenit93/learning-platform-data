# Java 7 — Logging and Rethrowing an Exception Without Losing the Cause

## 1. Goal: Observing the Error While Retaining Enough Information for Upper Layers to Handle

In Java, a method can catch an exception, add diagnostic details to a log (*logging*), and then **rethrow** it so the calling layer can decide how to handle it. For the topic of "Rethrowing exceptions," the most important requirement is: after logging, **do not reduce the original error to a bare text message**, and do not accidentally erase the stack trace, exception type, or *cause chain*.

There are two common approaches, both still appropriate on modern JDKs:

1. **Preserving the original exception:** `catch (...) { log(..., ex); throw ex; }`. The statement `throw ex;` rethrows **the exact `Throwable` object just caught**, keeping the exception type, any previously attached cause, the original stack trace, and the list of suppressed exceptions.
2. **Translating to an exception at a higher abstraction layer:** `throw new ConfigException("...", ex);`. This is a **new exception object** with a new contextual message, while `ex` is stored as `cause`. When printing a standard stack trace, Java can display the `Caused by` section as well.

A common mistake is copying only the message:

```java
catch (java.io.IOException ex) {
    // WRONG: loses the reference to the original IOException in the cause chain.
    throw new IllegalStateException("Load failed: " + ex.getMessage());
}
```

This illustrative snippet still **compiles**, but `IllegalStateException.getCause()` is `null`. The `getMessage()` text cannot replace the exception type, stack trace, or cause chain. The right way if you genuinely need to change the exception type:

```java
catch (java.io.IOException ex) {
    throw new IllegalStateException("Load failed", ex);
}
```

Here `IllegalStateException`'s `getCause()` points to the caught `IOException` itself. **No wrapping is needed if keeping the original exception already fits the method's contract**: in that case `throw ex;` is simpler and preserves the original most directly.

## 2. Three Concepts to Keep Separate: Message, Stack Trace, and Cause

| Component | Java API | What Does It Tell You? |
| --- | --- | --- |
| **Message** | `ex.getMessage()` | Description supplied by the exception creator; may be empty or `null`. |
| **Exception type** | `ex.getClass()` | Actual error classification, e.g., `FileNotFoundException` vs. `SQLException`. |
| **Stack trace** | `ex.getStackTrace()`, `ex.printStackTrace()` | Location and call chain recorded for the exception object; helps locate the origin. |
| **Cause** | `ex.getCause()` | Another `Throwable` marked as the cause of the current exception, if present. |
| **Suppressed exceptions** | `ex.getSuppressed()` | Auxiliary exceptions attached alongside, commonly arising when closing resources with try-with-resources. |

An exception object **is not required to have a cause**: a directly created `new IOException("disk failed")` normally has `getCause() == null`, yet it still holds useful type/message/stack trace data. Thus "without losing the cause" means **preserving the original error object when rethrowing**, or **linking it into the wrapping exception**; not every error inherently starts with a `cause` layer.

When wrapping:

```text
ConfigException: Cannot initialize application
  └── cause: FileNotFoundException: settings.json
                 └── original stack trace from file-loading operation
```

The new exception has its own stack trace at the wrapping site; the original exception keeps its stack trace and can be traversed via `getCause()`. If rethrowing the original exception itself, the same object travels up the stack and **no extra `cause` is automatically created**.

## 3. Approach 1 — Logging with `Throwable` Then `throw ex;`

With the standard `java.util.logging` API, use the overload taking **`Throwable`**:

```java
private static final java.util.logging.Logger LOG =
        java.util.logging.Logger.getLogger(ConfigService.class.getName());

static void loadConfiguration() throws java.io.IOException {
    try {
        readConfiguration();
    } catch (java.io.IOException ex) {
        LOG.log(java.util.logging.Level.WARNING,
                "Cannot load application configuration", ex);
        throw ex;
    }
}
```

This is an **illustrative snippet** in a class `ConfigService` with a `readConfiguration()` method that can throw `IOException`; it is not a standalone program. Choose the log level according to system policy; do not default every I/O exception to `SEVERE`.

The key is the call `LOG.log(Level.WARNING, message, ex)`: the third argument here has type `Throwable`. Per `Logger`'s contract, the exception is stored in the **`LogRecord.thrown`** field so handlers/formatters can process it specially (usually printing the stack trace), rather than merely turning it into a formatted parameter.

By contrast:

```java
LOG.warning("Load failed: " + ex.getMessage());
```

only passes message text to the log record; **the logger does not receive the `Throwable` object itself** in this call. The log line may lack the stack trace, original error type, and cause chain. When another logging framework is used in a project, pick the equivalent overload with a throwable parameter per that framework's contract.

**Why does `throw ex;` preserve information?**

- `ex` still points to the same exception thrown inside `try`.
- `throw ex;` calls no new constructor and loses no existing cause/suppressed exceptions.
- The original exception's stack trace stays attached to that object. Do not reflexively call `fillInStackTrace()` to "refresh" it: doing so alters the original location info and usually makes diagnosis harder.
- The `throws IOException` signature tells callers which checked error must be caught or further declared.

**Limitation to understand:** successful logging does not mean the error was handled or the system recovered; `throw ex;` continues transferring control via the exception. And rethrowing does not guarantee all log handlers succeeded in writing to disk: persisting logs is a separate responsibility of the logging infrastructure.

## 4. Approach 2 — Intentionally Changing Error Type, Passing Original Exception as `cause`

At the boundary between infrastructure and business layers, you may not want to expose `IOException` or `SQLException` in the application API. Create an error type with business meaning and **pass the cause to the constructor**.

```java
final class ConfigurationException extends Exception {
    ConfigurationException(String message, Throwable cause) {
        super(message, cause);
    }
}

static void initializeConfiguration() throws ConfigurationException {
    try {
        loadConfiguration();
    } catch (java.io.IOException ex) {
        throw new ConfigurationException("Cannot initialize configuration", ex);
    }
}
```

The declarations above are an **illustration to be placed in an appropriate class/file**; `loadConfiguration()` is an application-provided method. At the calling layer:

```java
try {
    initializeConfiguration();
} catch (ConfigurationException ex) {
    Throwable original = ex.getCause();
    // Here original references the preserved IOException.
}
```

Benefit: the business layer receives `ConfigurationException` at the right abstraction, while logs/debugging can still trace back via `getCause()` to the original infrastructure error.

**Wrapping is not right for every case.** If the method's contract already declares `throws IOException` and upper layers know how to handle it, keeping `throw ex;` avoids unnecessary error classes. When wrapping, ensure the new error makes sense at the current boundary and its message adds useful context; avoid nesting generic `RuntimeException` wrappers repeatedly.

### 4.1. Easy-to-Confuse Writing Styles

| Statement After Catching `ex` | Preserves Original Error? | Meaning |
| --- | --- | --- |
| `throw ex;` | **Yes, same object.** | Rethrows error intact, keeping existing type/stack/cause/suppressed. |
| `throw new ConfigurationException("Cannot load config", ex);` | **Yes, via `cause`.** | Changes abstraction with new context; retains original error in cause chain. |
| `throw new ConfigurationException(ex.getMessage(), ex);` | **Yes, via `cause`.** | Still retains original error, though the message often lacks new context. |
| `throw new ConfigurationException("Cannot load config", null);` | **No.** | Intentionally does not link original error, even if its message might be known. |
| `throw new IllegalStateException("Cannot load: " + ex.getMessage());` | **No.** | May print error-like text, but `getCause() == null`. |
| `return false;` / `return null;` without an established convention | **Does not propagate error.** | Swallows exception; caller may think the operation succeeded or fail to see why it failed. |

When an API lacks a `(String, Throwable)` constructor, check `(Throwable)` overloads or design exceptions with a cause-accepting constructor. `Throwable.initCause(...)` exists, yet for project-defined classes, **prefer passing cause directly at construction** for clear, consistent code. Never call `initCause` multiple times on the same object.

## 5. Runnable Java 17+ Example: Log Then Rethrow, Followed by Wrapping with Cause

The example below uses only built-in JDK APIs, requiring no external logging libraries. The custom handler exists solely for **deterministic stdout while learning**; in real applications, the logging system formats, filters, persists, and can print the full stack trace of `Throwable`.

Create the file **`RethrowLoggingDemo.java`**:

```java
import java.io.FileNotFoundException;
import java.io.IOException;
import java.util.logging.Handler;
import java.util.logging.Level;
import java.util.logging.LogRecord;
import java.util.logging.Logger;

public class RethrowLoggingDemo {
    private static final Logger LOG =
            Logger.getLogger(RethrowLoggingDemo.class.getName());

    static {
        LOG.setUseParentHandlers(false);
        LOG.setLevel(Level.ALL);

        Handler teachingHandler = new Handler() {
            @Override
            public void publish(LogRecord record) {
                if (!isLoggable(record)) {
                    return;
                }
                Throwable error = record.getThrown();
                System.out.println("LOG: " + record.getMessage()
                        + " | type=" + (error == null
                        ? "none" : error.getClass().getSimpleName()));
            }

            @Override public void flush() { }
            @Override public void close() { }
        };
        teachingHandler.setLevel(Level.ALL);
        LOG.addHandler(teachingHandler);
    }

    static class ConfigException extends Exception {
        ConfigException(String message, Throwable cause) {
            super(message, cause);
        }
    }

    static void readConfig() throws IOException {
        throw new FileNotFoundException("settings.json");
    }

    static void loadConfig() throws IOException {
        try {
            readConfig();
        } catch (IOException ex) {
            LOG.log(Level.WARNING, "Cannot read config", ex);
            throw ex;
        }
    }

    static void initialize() throws ConfigException {
        try {
            loadConfig();
        } catch (IOException ex) {
            throw new ConfigException("Initialization failed", ex);
        }
    }

    public static void main(String[] args) {
        try {
            initialize();
        } catch (ConfigException ex) {
            System.out.println("ERROR: " + ex.getMessage());
            Throwable cause = ex.getCause();
            System.out.println("CAUSE: "
                    + cause.getClass().getSimpleName()
                    + ": " + cause.getMessage());
        }
    }
}
```

Compile/run with JDK 17 or higher:

```bash
javac --release 17 RethrowLoggingDemo.java
java RethrowLoggingDemo
```

**Exact stdout:**

```text
LOG: Cannot read config | type=FileNotFoundException
ERROR: Initialization failed
CAUSE: FileNotFoundException: settings.json
```

Analysis:

1. `readConfig()` throws `FileNotFoundException`, a subclass of `IOException`. There is no real file I/O, so output is always reproducible.
2. `loadConfig()` catches via the parent type `IOException`. `LOG.log(..., ex)` passes **the error object itself** to the logger. The demo handler reads `record.getThrown()`, proving the original exception reference is present.
3. `throw ex;` forwards **the same `FileNotFoundException` object** up to `initialize()`. The actual runtime type is not changed to `IOException` just because the catch declared the parent type.
4. `initialize()` creates a new `ConfigException`, passing `ex` as cause. `ConfigException.getCause()` remains the original `FileNotFoundException`.
5. `main()` prints two layers of information. The `CAUSE` line proves the original error remains linked, even though the caller only catches `ConfigException`.

**Why doesn't the handler print the full stack trace?** That was chosen to keep the lesson's stdout short and stable. In production deployments, use standard handlers/formatters or an appropriate centralized logging system, recording full exceptions when needed. Do not copy the teaching handler configuration into real services just to suppress stack traces.

## 6. Connection to Java 7: Precise Rethrow and Checked Exception Types

Java 7 improved exception analysis to be **more precise when rethrowing a catch variable** (commonly called *precise rethrow*). This still applies in Java 17+ compilers.

Look at an illustrative example:

```java
import java.io.IOException;
import java.sql.SQLException;

class PreciseRethrowDemo {
    static void process(boolean file) throws IOException, SQLException {
        if (file) {
            throw new IOException("disk");
        }
        throw new SQLException("database");
    }

    static void forward(boolean file) throws IOException, SQLException {
        try {
            process(file);
        } catch (Exception ex) {
            throw ex;
        }
    }
}
```

This is a complete class **without a `main` method**, used only to illustrate compilation. Even though `ex`'s declared type is `Exception`, `javac` can infer that inside the `try` block only checked `IOException` and `SQLException` are thrown, and therefore accepts the `throws IOException, SQLException` signature. The key condition is that the catch parameter is **`final` or effectively final**: here it is not reassigned.

If inside `catch` there were an assignment `ex = new Exception("replacement");` before `throw ex;`, the compiler would no longer apply precise rethrow to that variable in this way; the `throws IOException, SQLException` signature would no longer suffice in the example.

**Do not mistake precise rethrow for a stack-trace "recovery" operation.** It is **compile-time exception type analysis**, not a method that modifies a `Throwable` at runtime. Preserving the cause still relies on `throw ex;` or creating a wrapper with `cause`.

### 6.1. Multi-Catch and Implicit `final`

```java
try {
    process(true);
} catch (IOException | SQLException ex) {
    LOG.log(Level.WARNING, "Operation failed", ex);
    throw ex;
}
```

This is an **illustrative code snippet inside a method** with signature `throws IOException, SQLException` and appropriate `LOG` and `process`. In multi-catch, `ex` is **implicitly `final`**, so it cannot be reassigned. Neither `IOException` nor `SQLException` is a subclass of the other, so the combination is valid. If each error type requires a different policy, use separate `catch` blocks.

An **intentionally invalid example that does not compile**:

```java
catch (IOException | SQLException ex) {
    ex = new IOException("other"); // Error: ex is implicitly final.
    throw ex;
}
```

For checked errors, do not switch to catching a very broad `Exception` just to avoid `throws` declarations. Exception types, layer boundaries, and method call contracts should still be chosen by business meaning.

## 7. Log Once at the Layer with Appropriate Context: Avoid Duplicate Logs

Even though "log then rethrow" syntax is valid, if **every layer catches, logs the full stack trace, and rethrows**, a single incident can produce multiple nearly identical log entries. Example chain:

```text
Repository: log ERROR + throw SQLException
       ↓
Service: log ERROR + throw DomainException(cause=SQLException)
       ↓
Controller: log ERROR + return HTTP 500
```

Consequence: the same error is counted three times, inflating log volume and making incident tracking harder.

Practical rules:

- **Log and rethrow only when that layer has necessary diagnostic context**, such as a normalized operation name, non-sensitive task ID, or retry decision. If adding no information, letting the exception propagate and logging at an accountable boundary is usually clearer.
- **Centralize logging at handling boundaries** (e.g., request/worker/job handlers) where incidents are resolved and responses constructed. If already logged thoroughly lower down, upper layers should consider not re-logging the same stack trace.
- **If only translating error types**, you can usually wrap with cause and **skip logging locally**: `throw new DomainException("...", ex);`. The outer layer will log the full chain.
- **If retrying**, log level depends on the case: do not log every failed attempt at ERROR level and then add another ERROR on final failure by default; check the system's observability policy.
- **If handled and recovered** at the current layer (e.g., a valid fallback), log at an appropriate level and do not rethrow. Code must make clear the error was handled per contract, rather than faking success.

Example of controlled boundary logging:

```java
static void handleRequest() {
    try {
        serviceCall();
    } catch (ConfigurationException ex) {
        LOG.log(Level.SEVERE, "Request failed during initialization", ex);
        // Convert to appropriate HTTP result/error at this boundary.
    }
}
```

This is an **illustrative code snippet**, not a standalone runnable program; `serviceCall()` and `ConfigurationException` must be application-defined. Main point: log with `Throwable` where the error is turned into a response, while lower layers can simply wrap/rethrow without duplicate logging.

## 8. What Should Be Logged to Trace the Root Cause?

A useful log entry normally includes:

1. **The failing action:** "Read config", "Fetch invoice", "Commit transaction", "Publish event".
2. **Safe correlation context:** request ID, correlation ID, internal task code, or disclosable component name.
3. **Original exception details:** the logger receives `Throwable`, so the logging system stores type, message, stack trace, cause, and suppressed exceptions.
4. **Log level by impact:** e.g., WARNING for recoverable/retriable conditions; SEVERE/ERROR for errors requiring intervention. Do not pick levels solely by exception class.
5. **Distinguishing expected failures from bugs:** exceptions like bad input, missing resource, or expected timeouts in some flows may need different logging than severe code bugs.

**Do not put secrets in logs:** avoid passwords, tokens, API keys, unnecessary personal data, sensitive file contents, or SQL containing secret parameters. Because exception messages sometimes include file paths/URLs/query details, add only controlled context and apply system-wide filtering/redaction. Never log full request bodies unconditionally.

In distributed systems, a correlation ID is often more useful than copying the same stack trace across every tier. Being able to answer "which incident belongs to which request" and "what is the root cause" is more valuable than sheer log line count.

## 9. Things That Lose or Distort the Cause

### 9.1. Logging Only the Message Instead of the Throwable

```java
catch (IOException ex) {
    LOG.warning("Read failed: " + ex.getMessage()); // Missing Throwable.
    throw ex;                                       // Rethrow still keeps original.
}
```

Note the distinction: **`throw ex;` here still preserves the exception**. What is incomplete is **the log record**, because the logger was not given the `Throwable` reference. Do not assume bad logging means bad rethrowing; they are two separate responsibilities.

### 9.2. Wrapping Without Cause

```java
catch (IOException ex) {
    // WRONG: anyone catching IllegalStateException cannot traverse back to IOException.
    throw new IllegalStateException("Cannot read configuration");
}
```

Right way:

```java
catch (IOException ex) {
    throw new IllegalStateException("Cannot read configuration", ex);
}
```

### 9.3. Throwing a New Exception with Only the Original Message

```java
catch (IOException ex) {
    // WRONG: keeps text but loses the original exception in the cause chain.
    throw new IOException(ex.getMessage());
}
```

If you need to keep the original type and details, use `throw ex;`. If you need new context in a new `IOException`, use `new IOException("Reading config failed", ex)`.

### 9.4. Logging and Swallowing the Error

```java
catch (IOException ex) {
    LOG.log(Level.WARNING, "Read failed", ex);
    return null; // Valid only if the API specifies null as a valid failure result.
}
```

This is an **illustrative snippet of a common design flaw**: without a clear contract, callers may treat `null` as a normal value or hit a `NullPointerException` elsewhere, far from the root cause. For real flows with fallback, express failure through an appropriate result type or business error.

### 9.5. Modifying the Stack Trace Unnecessarily

`Throwable.fillInStackTrace()` updates the object's stack trace, potentially losing where the error began. Do not call it just to "rethrow cleaner." Nor should you construct a new exception with the same message to refresh the stack trace, as that loses the origin unless cause is attached. `Throwable` objects also carry suppressed info; copying only the message loses that list too.

### 9.6. Masking the Initial Error with an Error in Logger or Cleanup

If complex code runs in the `catch` block before `throw ex;` and throws another exception, the new error can replace the error flow being handled. Prefer standard logging APIs, control side effects, and clean up resources via try-with-resources. Do not run unnecessary business operations inside `catch` merely to log.

## 10. `suppressed` Exceptions and Try-with-Resources

Since Java 7, try-with-resources closes resources with a clear lifecycle. If **the `try` body** and **`close()`** both throw exceptions, the error from `close()` is normally attached to the primary error as a **suppressed exception**, accessible via `getSuppressed()`.

```java
try (java.io.BufferedReader reader =
             java.nio.file.Files.newBufferedReader(path)) {
    process(reader);
} catch (java.io.IOException ex) {
    LOG.log(java.util.logging.Level.WARNING, "File processing failed", ex);
    throw ex;
}
```

This is an **illustrative snippet inside a method** with appropriate `path`, `process(...)`, `LOG`, and `throws IOException`. `throw ex;` does not discard suppressed exceptions, since it preserves the original object. If wrapping via `new FileProcessingException("...", ex)`, the original error's suppressed exceptions remain on the cause, accessible via `getCause().getSuppressed()`.

**Do not construct a new exception holding only `getMessage()`**, because that loses both original details and accompanying suppressed exceptions. Likewise, do not use `getSuppressed()` as a substitute for `getCause()`: cause and suppressed serve two different relationships.

## 11. Testing Exception Preservation and Cause Behavior

Do not test only text messages; verify **type, object identity, cause chain**, and appropriate execution paths.

### 11.1. Verifying Same Object on Rethrow

```java
java.io.IOException original = new java.io.IOException("disk unavailable");
try {
    try {
        throw original;
    } catch (java.io.IOException ex) {
        throw ex;
    }
} catch (java.io.IOException caught) {
    System.out.println(caught == original); // true
}
```

This snippet is placed inside a method, not a standalone runnable program. The `true` output shows `throw ex;` does not create a new exception.

### 11.2. Verifying Cause When Wrapping

```java
java.io.IOException original = new java.io.IOException("disk unavailable");
IllegalStateException wrapped =
        new IllegalStateException("Cannot start", original);

System.out.println(wrapped.getCause() == original); // true
System.out.println(wrapped.getCause().getMessage()); // disk unavailable
```

This snippet is also code placed inside a method. Integration tests can verify that log events receive the right `Throwable` using an in-memory handler/appender, while confirming upper layers receive the expected exception type. Avoid writing tests matching an entire stack trace as one long string: line numbers and frame names can vary across compilers/JDKs.

### 11.3. With a Logging Framework

In unit tests, rather than relying on console output or log files, attach a test handler/appender to verify:

- the message has the expected context and log level;
- the throwable field passed into the log event is the caught error itself;
- the method continues throwing the right exception or a wrapper with the right cause;
- the number of events does not unexpectedly multiply across layers.

For methods with `throws IOException`, tests must also account for callers handling or further throwing the checked exception per contract.

## 12. Practical Workflow in Projects

When you need to "log and rethrow without losing the cause," proceed step by step:

1. **Identify the error-responsible layer:** does the current layer only know low-level I/O details, or should it translate into a useful business error?
2. **Decide whether logging is needed at this layer:** if adding no context, let the error propagate and log at the responsible boundary to avoid duplicates.
3. **If logging, pass `Throwable`:** `LOG.log(Level.WARNING, "context", ex)` instead of concatenating only `ex.getMessage()`.
4. **If keeping the error type:** `throw ex;` and declare/adjust `throws` appropriately.
5. **If changing the error type:** create a wrapper with a new message and cause: `new DomainException("context", ex)`.
6. **Do not alter the original `Throwable` object:** avoid `fillInStackTrace()`, do not create new errors without cause, and do not swallow errors with uncontracted returns.
7. **Test exception paths:** confirm type, cause, suppressed if relevant, and caller response.
8. **Ensure logs are useful without leaking sensitive data:** add appropriate correlation IDs, avoid multi-layer duplicate logs, and exclude secrets from context.
9. **Distinguish Java 7 syntax from modern deployment choices:** rethrow/precise rethrow and try-with-resources remain useful, while programs should compile/run on the JDK supported in the project's environment.

### Common Misconceptions

**"Logging `ex.getMessage()` logs enough error info."** No: logging APIs will not automatically have the `Throwable` object, type, and cause if you pass only a message.

**"`throw ex;` loses the stack trace so you must always wrap."** No: `throw ex;` keeps the same object and existing stack trace. Wrap only when needing to change abstraction or add context in a new exception.

**"If `Caused by` is present, everything is already handled."** No: the cause chain aids diagnosis; recovery, rollback, response, and retry logic are separate decisions.

**"Passing `ex.getMessage()` to the wrapper's constructor preserves the cause."** No: you must pass `ex` to a constructor taking `Throwable`, or use a corresponding valid cause-setting mechanism.

**"Log and rethrow at every layer is always best."** No: multiple events for the same incident create alert noise and cost overhead. Log where context exists or at the final handling boundary, following common policy.

**"`catch (Exception ex) { throw ex; }` always forces a broad `throws Exception`."** Not always: given *effectively final* conditions and appropriate exception analysis, Java 7+ provides precise rethrow for the checked exceptions that can actually arise.

**"A suppressed exception is a cause."** No: suppressed and cause serve different purposes; keeping the object or wrapping with cause prevents losing either form of information.

## 13. Self-Check Questions

**1.** When catching `IOException ex`, which statement keeps the original error object itself? — `throw ex;`. With proper logging, `LOG.log(Level.WARNING, "context", ex); throw ex;`.

**2.** Does `throw new IllegalStateException(ex.getMessage())` let upper layers retrieve the old `IOException` via `getCause()`? — **No**; `new IllegalStateException("context", ex)` is required.

**3.** Does logging via `LOG.warning(ex.getMessage())` cause `throw ex;` to lose its stack trace? — **No**. The rethrow still preserves the exception, but the log record produced that way lacks the `Throwable` reference.

**4.** Why not log full ERROR entries in repository, service, and controller for a single failure? — Because it easily duplicates the same incident and creates noise; pick the layer with context or the handling boundary.

**5.** Can `ConfigException.getCause() == originalIOException` hold even if the caller only sees `ConfigException`? — **Yes**, if the wrapper's constructor was called with `originalIOException` as cause.

**6.** Why can `catch (Exception ex) { throw ex; }` declare only `throws IOException, SQLException` in a Java 7+ example? — Because the compiler accurately infers the checked exceptions that `try` can throw when the catch variable is final/effectively final.

**7.** If a resource's `close()` throws an error after the `try` body already threw an error, does saving only the message preserve enough diagnostics? — **No**. You must keep the object or wrap with cause to retain suppressed exceptions as well.

**8.** When logging a payment-related error, should you include full card/credential details in the context? — **No**. Include only safe reference IDs and permitted data, applying redaction.

## Still-Applicable Official Documentation

- [Java Language Specification 17, §11.2.2 — Exception Analysis of Statements](https://docs.oracle.com/javase/specs/jls/se17/html/jls-11.html#jls-11.2.2): precise rethrow conditions with final/effectively final catch variables.
- [Java Language Specification 17, §14.20 — The `try` statement](https://docs.oracle.com/javase/specs/jls/se17/html/jls-14.html#jls-14.20): try/catch, multi-catch, try-with-resources.
- [Java SE 17 API — Logger](https://docs.oracle.com/en/java/javase/17/docs/api/java.logging/java/util/logging/Logger.html): `log(Level, String, Throwable)` overload and `LogRecord.thrown`.
- [Java SE 17 API — Throwable](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Throwable.html): `getCause()`, `getStackTrace()`, `getSuppressed()`, and `fillInStackTrace()`.

**Key takeaway:** **Log sufficient context and pass `Throwable`; `throw ex;` to keep the error type; `throw new MeaningfulException("context", ex);` to change the error type; avoid duplicate multi-layer logging.** That way errors remain traceable back to their origin while the program maintains a clear exception contract.