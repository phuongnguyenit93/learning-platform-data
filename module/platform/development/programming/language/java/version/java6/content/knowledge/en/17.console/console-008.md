# IOException with Cause and Preserving Error Information in Java Console and I/O

When working with the console, configuration files, standard input, and data streams in Java, an I/O operation can fail at multiple layers: unable to open a file, device read error, decoding or write failure, connection loss, or failure to close a resource. Reporting a generic message like `"I/O failed"` while **losing the original exception** makes investigating failures very difficult.

`java.io.IOException` is a **checked exception** for I/O errors. Since Java 6, it supports **exception chaining** through two constructors: `IOException(String message, Throwable cause)` and `IOException(Throwable cause)`. Those APIs **remain current in Java 17+ and JDK 25/26**.

This lesson focuses on **preserving the cause (`cause`), context (`message`), stack trace, and suppressed exceptions** when propagating errors across application layers, with special attention to a quirk of `java.io.Console`: interactive reading methods like `readLine()` and `readPassword()` can throw **`IOError`** when a console operation fails; they do not simply declare `throws IOException` like many other stream APIs.

## 1. Learning Outcomes

After this lesson, you can:

1. Distinguish `IOException`, `EOFException`, `UncheckedIOException`, and `IOError` when interacting with I/O or the console.
2. Choose the right `new IOException(context, cause)` constructor and understand `getMessage()`, `getCause()`, `getStackTrace()`, and `getSuppressed()`.
3. Wrap errors at abstraction boundaries **without losing the cause**, never replacing a real exception with a message-only copy.
4. Use `try-with-resources` so resource-closing failures do not mask the initial read/write failure.
5. Handle `Console.readLine()==null` (EOF), `System.console()==null`, and `IOError` on distinct branches.
6. Produce useful error logs without exposing passwords, tokens, sensitive paths, or user data.
7. Compile and run a Java 17+ example that deterministically simulates errors without requiring a real interactive terminal.

## 2. IOException and Chained Exceptions

### 2.1. `IOException` is a checked exception

`IOException extends Exception`, not `RuntimeException`. Because it is a checked exception, code calling a method declared with `throws IOException` must **catch** it or **declare it further** in the current method's `throws` clause.

Example:

```java
// Illustrative Java code snippet, not a standalone program:
static String firstLine(Path path) throws IOException {
    try (BufferedReader reader =
            Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
        return reader.readLine();
    }
}
```

Relevant imports: `java.io.BufferedReader`, `java.io.IOException`, `java.nio.file.Files`, `java.nio.file.Path`, and `java.nio.charset.StandardCharsets`. `Files.newBufferedReader` can report `NoSuchFileException` (a subclass of `IOException`), `AccessDeniedException`, or other I/O errors depending on the situation.

Never catch `IOException` just to log a message and continue as if the read succeeded. Decide explicitly: **can it recover/retry**, **must it return an error to the caller**, or **should it wrap into a domain-layer error**.

### 2.2. What does `cause` represent?

An exception can occur **because of** another exception:

```text
IOException: Could not load console banner: missing.txt
    Caused by: NoSuchFileException: /some/path/missing.txt
```

This is a **diagram**, not a verbatim stack trace from a specific machine.

- The outer exception supplies **current-layer context**: unable to load the console banner.
- The inner exception supplies the **technical root cause**: file not found.
- `getCause()` returns the underlying Throwable attached as the direct cause, or `null` if none/unknown.
- A cause can itself have another cause, forming an **exception chain**.
- The outer exception's stack trace shows where the wrapper was created; the cause's stack trace preserves where the original failure occurred.

A descriptive message helps, yet **does not replace** the `cause` structure.

## 3. Four Constructors of IOException and How to Choose

| Constructor | When to Use | Key Point |
| --- | --- | --- |
| `new IOException()` | I/O error with no message or unknown cause; rarely helpful for diagnostics. | `getMessage()==null`, no default cause. |
| `new IOException("message")` | Directly detecting a new I/O error with no preceding Throwable. | Carries no prior cause if created inside a catch block. |
| `new IOException("message", cause)` | **Preferred choice** when translating a low-level error to a layer with clearer context. | Preserves `cause`; outer message is supplied separately. |
| `new IOException(cause)` | Wrapping a cause without adding a custom message. | Outer message defaults to `cause.toString()` if cause is non-null. |

The two constructors accepting `Throwable cause` were added in Java 6 and remain in modern JDKs. Standard example:

```java
try {
    readLowerLevel();
} catch (IOException cause) {
    throw new IOException(
            "Cannot load console configuration for current session",
            cause);
}
```

This is an **illustrative code snippet**, assuming `readLowerLevel()` exists. The outer message describes what was being attempted rather than merely repeating the lower layer's message. `IOException(String, Throwable)` **does not automatically append the cause's message to the outer message**; cause details stay in a separate field and can be printed by stack-trace loggers.

### Mistake That Drops the Cause

```java
// Avoid when wrapping a real IOException:
catch (IOException e) {
    throw new IOException("Cannot load input: " + e.getMessage());
}
```

Even though text from the original error is repeated, the new wrapper has `getCause()==null`, losing the original exception type, stack trace, and any attached suppressed exceptions.

Fix:

```java
catch (IOException e) {
    throw new IOException("Cannot load input", e);
}
```

When the caller already understands the original `IOException` and no extra context layer is needed, **`throw e;`** may be better than creating an unnecessary wrapper. Not every catch needs a wrap.

### When does `initCause` still fit?

`Throwable.initCause(Throwable)` exists to attach a cause to an exception created via a constructor **that did not initialize a cause**. For modern `IOException`, pass the cause directly to the constructor instead of calling `new IOException("...")` followed by `initCause` in a roundabout way. If the cause was already initialized by a `Throwable`-taking constructor or `initCause` was already called once, calling it again can throw `IllegalStateException`.

## 4. How Does Console Differ from Ordinary I/O APIs?

`System.console()` can return `null` if the JVM has no suitable console, common when running under an IDE, CI, background process, terminal-less container, or redirected streams. This is **not an `IOException`**: it is the **absence of a console**, requiring an alternative input path or configuration error.

Even when a console exists:

- `Console.readLine(...)` returns a `String`, or `null` when input reaches **EOF**.
- `Console.readPassword(...)` returns `char[]`, or `null` on EOF; clear the secret array after use.
- Per the Java Console API, I/O errors in console-reading methods can be reported via **`java.io.IOError`**, a subclass of `Error`.
- `Console.reader()` returns a `Reader`; `Reader` operations can report checked `IOException` per their API. Do not assume all Console methods throw the same exception type.
- `System.in` is a separate byte stream and can read from pipes/files without Console; input stream methods generally use checked `IOException`.
- EOF is an **end-of-input condition**, not automatically a system failure. Callers can handle EOF normally or convert it into a meaningful error if a line is mandatory.

### Distinguishing Three States

```text
System.console() == null
    -> No suitable interactive console: explicit config/usage/fallback

console != null && console.readLine(...) == null
    -> EOF: user closed input or input ended

console.readLine(...) throws IOError
    -> I/O error while using console: preserve cause, report failure
```

Do not write `System.console().readLine()` assuming a terminal always exists; nor should you use `Scanner(System.in)` to read passwords as an automatic security fallback.

### If Your Application API Declares `throws IOException`

At a **console adapter** boundary, an app sometimes translates `IOError` into checked `IOException` to unify its I/O error surface—this is a **design choice**, not automatic Console behavior:

```java
// Example method: requires importing java.io.Console, java.io.EOFException,
// java.io.IOError, and java.io.IOException.
static String requiredConsoleLine(Console console) throws IOException {
    if (console == null) {
        throw new IOException("Interactive console unavailable");
    }
    try {
        String value = console.readLine("Choice: ");
        if (value == null) {
            throw new EOFException("Console input ended");
        }
        return value;
    } catch (IOError error) {
        throw new IOException("Console I/O failed", error);
    }
}
```

- When no console exists, the example chooses to create an `IOException` **without a cause**, because no underlying Throwable exists. Another product might prefer a configuration error or `IllegalStateException`.
- On EOF, it creates `EOFException` to express "a line was required". `EOFException extends IOException`, though EOF **should not always be treated as an error**.
- On `IOError`, the wrapper preserves **`IOError` as the cause**; `IOError.getCause()` may point to a lower-level I/O error such as `IOException`. **Do not unwrap the `IOError` layer and discard its context** without clear justification.
- `IOError extends Error`, so never catch broad `Error` or `Throwable` and pretend all failures are recoverable. Catch **`IOError` specifically** at a reporting boundary when app policy allows, or let it propagate to a top-level supervisor.
- This method snippet is not a standalone program; the full program in section 6 accurately simulates an `IOError -> IOException` chain without depending on a real console device.

### Passwords, Tokens, and Sensitive Data

With `Console.readPassword`, use `char[]` and `Arrays.fill(secret, '\0')` in `finally` after use. Never put secret contents into `IOException` messages, causes, suppressed exceptions, stack traces, or logs. Never auto-fall back to echoing `System.in` just because Console is absent. When no suitable secret channel exists, use a protected secret provider or **fail closed**.

## 5. What Does Preserving Error Information Include?

An exception carries multiple independent pieces of data:

| Information | API | Meaning |
| --- | --- | --- |
| Message | `getMessage()` | Human-readable context; may be null. |
| Direct cause | `getCause()` | Throwable that triggered the outer exception; may be null. |
| Stack trace | `getStackTrace()` | Frames when Throwable was created/filled; helps trace failure site. |
| Suppressed errors | `getSuppressed()` | Secondary errors suppressed so they don't hide the primary error, commonly from resource closing. |
| Specific exception type | `e.getClass()` or `instanceof` | Distinguishes `NoSuchFileException`, `AccessDeniedException`, `EOFException`, etc. |
| Application context | Message, operation ID, file/path, or domain fields | Identifies which operation failed; must guard against info leaks. |

`printStackTrace()` and logging frameworks print the cause chain and suppressed exceptions when **given the Throwable object directly**. Logging only `e.getMessage()` or `e.toString()` is usually insufficient for investigation.

**Distinction:** `cause` is the underlying error that triggered the outer error; `suppressed` is an auxiliary error demoted so it does not mask the primary error. Never make a `close()` failure the `cause` of a `read()` failure merely because it happened later.

## 6. Complete, Standalone Java 17+ Example with Verified Stdout

The following example simulates **three scenarios testable without a terminal**:

1. Reading a console banner from a nonexistent file: catches `NoSuchFileException` and wraps it into an `IOException` with a contextual message.
2. Read operation fails, then `close()` also fails: `try-with-resources` keeps the read error as primary and attaches the close error as `suppressed`.
3. Console throws `IOError`: simulates an `IOError` caused by an `IOException`, then wraps it at the console adapter with `IOException` to show both cause layers.

The program **does not call `Console.readLine()` in `main`**, because doing so would tie output to the runner's terminal. `readConsoleLine` is defined as an adapter for real use; the `IOError` simulation constructs it directly via the standard constructor.

### Create `IOExceptionCauseDemo.java`

```java
import java.io.BufferedReader;
import java.io.Closeable;
import java.io.Console;
import java.io.EOFException;
import java.io.IOError;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public final class IOExceptionCauseDemo {
    private static String readBanner(Path file) throws IOException {
        try (BufferedReader reader =
                     Files.newBufferedReader(file, StandardCharsets.UTF_8)) {
            return reader.readLine();
        } catch (IOException cause) {
            throw new IOException("Could not load console banner: "
                    + file.getFileName(), cause);
        }
    }

    private static final class FailingInput implements Closeable {
        void read() throws IOException {
            throw new IOException("input read failed");
        }
        @Override public void close() throws IOException {
            throw new IOException("input close failed");
        }
    }

    private static void readWithCleanup() throws IOException {
        try (FailingInput input = new FailingInput()) {
            input.read();
        } catch (IOException cause) {
            throw new IOException("Could not consume input", cause);
        }
    }

    // Adapter for real interactive use; the demo does not invoke it.
    private static String readConsoleLine(Console console) throws IOException {
        if (console == null) {
            throw new IOException("Interactive console unavailable");
        }
        try {
            String value = console.readLine("Choice: ");
            if (value == null) {
                throw new EOFException("Console input ended");
            }
            return value;
        } catch (IOError error) {
            throw new IOException("Console I/O failed", error);
        }
    }

    public static void main(String[] args) throws IOException {
        Path temp = Files.createTempDirectory("io-cause-example-");
        try {
            try {
                readBanner(temp.resolve("missing.txt"));
            } catch (IOException error) {
                System.out.println("context=" + error.getMessage());
                System.out.println("cause="
                        + error.getCause().getClass().getSimpleName());
            }
        } finally {
            Files.deleteIfExists(temp);
        }

        try {
            readWithCleanup();
        } catch (IOException error) {
            Throwable primary = error.getCause();
            System.out.println("readCause=" + primary.getMessage());
            System.out.println("suppressedOnCause="
                    + primary.getSuppressed().length);
            System.out.println("cleanup="
                    + primary.getSuppressed()[0].getMessage());
        }

        IOError consoleFailure =
                new IOError(new IOException("terminal disconnected"));
        IOException bridged = new IOException(
                "Console I/O failed", consoleFailure);
        System.out.println("bridgeCause="
                + bridged.getCause().getClass().getSimpleName());
        System.out.println("rootCause="
                + bridged.getCause().getCause().getClass().getSimpleName());
    }
}
```

### Compiling and Running

```bash
javac --release 17 -encoding UTF-8 IOExceptionCauseDemo.java
java IOExceptionCauseDemo
```

**Verified stdout on JDK 24 targeting Java 17:**

```text
context=Could not load console banner: missing.txt
cause=NoSuchFileException
readCause=input read failed
suppressedOnCause=1
cleanup=input close failed
bridgeCause=IOError
rootCause=IOException
```

No stack trace appears on stdout because `main` intentionally prints **stable fields** rather than calling `printStackTrace()`. When an application has a logger, pass the entire exception to the logger to capture the full trace in diagnostic logs.

### Step-by-Step Explanation

**Scenario 1 — With cause:**

- `Files.newBufferedReader(temp.resolve("missing.txt"), UTF_8)` fails because the file does not exist in the newly created temp directory.
- `readBanner` catches the exception (`NoSuchFileException` in testing) and creates `new IOException("Could not load console banner: missing.txt", cause)`.
- The outer message answers **what was being attempted**; the cause answers **why it failed**.
- `error.getCause().getClass().getSimpleName()` is `NoSuchFileException` in the test environment.
- The temp directory is cleaned up in `finally` afterward; actual paths differ across runs, so stdout prints only the final filename `missing.txt` for stability.

**Scenario 2 — With suppressed exception:**

- `FailingInput.read()` throws `IOException("input read failed")`.
- Upon exiting `try-with-resources`, `close()` also throws `IOException("input close failed")`.
- The read error remains the **primary exception**; the close error is attached to the primary via `getSuppressed()`.
- `readWithCleanup` wraps the primary inside `IOException("Could not consume input", cause)`.
- `getSuppressed()` on the **outer wrapper** may be empty; suppressed exceptions remain **on the original cause**, not automatically copied to the wrapper. Hence the program calls `error.getCause().getSuppressed()`.
- Never invert this order so a close failure hides the read failure, or log only the wrapper message and ignore suppressed errors.

**Scenario 3 — `IOError` with cause:**

- `new IOError(new IOException("terminal disconnected"))` simulates an I/O failure from the console API.
- `new IOException("Console I/O failed", consoleFailure)` creates a checked IOException at the adapter boundary.
- `bridged.getCause()` is `IOError`; `bridged.getCause().getCause()` is the `IOException` simulating the root error.
- This is a **simulation of a valid Throwable chain**, not a claim that every real `IOError` has the exact same cause type. Implementations may supply a different cause or null.
- Production logic must still decide whether to catch `IOError` at a boundary or let it propagate to a supervisor, since `IOError` is an `Error`.

## 7. Try-with-resources and Suppressed Exceptions

`try-with-resources` has been available since Java 7 and remains the default choice for closing application-owned `Closeable`/`AutoCloseable` resources. It preserves error details far better than unchecked `finally` closing.

### Correct Pattern

```java
// Illustrative code snippet:
try (BufferedReader reader =
        Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    return reader.readLine();
}
```

If `readLine()` throws and then `close()` also throws, the body's exception stays primary and the close error is **suppressed**. If the body succeeds and `close()` throws, the close error becomes the primary exception.

### Error-Losing Pattern

```java
// AVOID: close() in finally can overwrite an exception thrown in the body.
BufferedReader reader = Files.newBufferedReader(path, StandardCharsets.UTF_8);
try {
    return reader.readLine();
} finally {
    reader.close();
}
```

The snippet above can let `reader.close()` overwrite an exception from `reader.readLine()` when both fail. Using `try-with-resources` preserves primary and suppressed exceptions per standard semantics while handling cleanup on failure.

### Cause Is Not Suppressed

```text
IOException: Could not consume input             <- new wrapper
   Caused by: IOException: input read failed      <- primary from body
       Suppressed: IOException: input close failed <- close error
```

This is a **structural diagram**, not exact Java-printed stack trace text. The close error did **not** cause the read error; it is an independent failure during cleanup. Thus it belongs in `suppressed`, not `cause`.

`Throwable.getSuppressed()` returns a (possibly empty) array of suppressed errors. When wrapping the primary with a cause-accepting constructor, **the suppressed list stays on the primary**; to display everything, the logger must walk both the cause chain and suppressed exceptions at every level.

## 8. Propagating Errors Across Application Layers

### 8.1. File Access Layer

Where code knows **which file is being opened/read**, attach the filename and purpose:

```java
// Code snippet inside a method that has path:
try (var reader = Files.newBufferedReader(
        path, StandardCharsets.UTF_8)) {
    return reader.readLine();
} catch (IOException e) {
    throw new IOException("Failed to load console greeting text", e);
}
```

Never put absolute paths or sensitive data into messages that might reach untrusted users. Public messages can use a **request ID** or sanitized relative filename; authorized internal logs receive the technical details needed.

### 8.2. Service Layer

If a service represents a business step like "initialize CLI session", it can:

- Keep `IOException` if the service's public API intentionally exposes I/O failure types.
- Wrap into a domain exception with a cause-accepting constructor for clarity (e.g., `SessionSetupException`), **if the domain layer should not depend on I/O details**.
- Avoid stacking 3–4 wrappers in a row without adding new context; bloated chains make logs harder to read.
- Distinguish permanent errors (missing file, bad option) from retryable ones (transient disconnect). Never retry infinitely simply because the exception type is `IOException`.

Optional domain exception template:

```java
// Illustrative class snippet, not a standalone entrypoint:
final class ConsoleSetupException extends RuntimeException {
    ConsoleSetupException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

Choose checked vs. unchecked based on the layer's contract. Even when switching exception types, **keep the cause**.

### 8.3. CLI/GUI/API Layer

At the boundary:

- CLI: print a concise, actionable message to `System.err` and return an intentional exit code.
- GUI: display a helpful message allowing the user to retry or adjust settings; never paste raw stack traces into dialogs.
- HTTP API: map failures to appropriate status codes/bodies, without exposing server filesystem paths or stack traces in responses.
- Logging/monitoring: pass the **exception object** (not just the message string), along with operation IDs and redacted metadata.
- When truly unrecoverable, never swallow the exception and continue using missing data as if nothing went wrong.

Logging and rethrowing at **every layer** creates noisy duplicate logs. A common convention is: lower layers **propagate/wrap**, and the responsible boundary logs once.

## 9. UncheckedIOException and IOError: Both "I/O", Different Natures

| Type | Superclass | Checked? | How to Use |
| --- | --- | --- | --- |
| `IOException` | `Exception` | **Yes** | Traditional stream/file I/O APIs and boundaries declaring `throws IOException`. |
| `EOFException` | `IOException` | **Yes** | Expresses unexpected end-of-stream under a contract requiring more data; does not mean every EOF is an exception. |
| `UncheckedIOException` | `RuntimeException` | **No** | Wrapper with an `IOException` cause when APIs cannot cleanly declare checked exceptions, such as streams/lambdas. |
| `IOError` | `Error` | **No** | Serious I/O error, such as certain `Console` operations; not a subtype of `IOException`. |

`UncheckedIOException` has `(IOException cause)` and `(String message, IOException cause)` constructors; `getCause()` returns `IOException`. Do not pass non-`IOException` causes to this wrapper. It helps at boundaries requiring unchecked errors, though converting to unchecked **does not make failures safe to ignore**.

`IOError` takes `Throwable cause` in its constructor. It belongs to Java's `Error` branch; a `catch(IOException e)` **will not catch** `IOError`. Never write `catch(Throwable t)` everywhere turning every system error into `IOException`—some errors should halt the app or be handled by a supervisor layer.

Clear conversion example:

```java
// Code snippet: wrapping depends on your console adapter policy.
try {
    return console.readLine("Input: ");
} catch (IOError e) {
    throw new IOException("Console device read failed", e);
}
```

`console` is a `Console` already verified non-null. If `readLine` returns null (EOF), this snippet returns null normally; the caller handles it separately. If the underlying cause inside `IOError` has a different type, preserve the exception chain rather than casting recklessly.

## 10. Error-Handling Patterns to Avoid

| Wrong Pattern | Consequence | Alternative |
| --- | --- | --- |
| `throw new IOException(e.getMessage());` | Drops original cause, type, and stack trace. | `throw new IOException(context, e);` |
| `throw new IOException("I/O failed");` inside `catch` | Discards information about the actual exception. | Use a `cause`-taking constructor when translating errors. |
| `System.err.println(e.getMessage())` then continuing as success | Hides errors and can corrupt program state. | Rethrow/return failure or perform controlled recovery. |
| `throw new IOException("Error: " + e);` | Copies only `toString()` text. | Attach `e` as the cause. |
| `throw e;` at every layer when API needs fresh context | Caller cannot tell which business operation failed. | Wrap with genuine context at the appropriate boundary. |
| `catch(Exception e) { return ""; }` | Fakes success, erases failure evidence. | Return typed failure or provide conditional fallback. |
| `catch(IOException e)` to handle all `Console.readLine` errors | Misses `IOError` thrown by Console. | Distinguish `IOError`, EOF, and Console absence. |
| `catch(Throwable t)` then ignoring | Hides critical errors like `OutOfMemoryError`. | Catch specific types; let appropriate layers decide recovery. |
| Unguarded `finally { resource.close(); }` | Close failure can mask body failure. | `try-with-resources`. |
| Reading only `wrapper.getSuppressed()` | Misses suppressed errors attached to the **inner cause**. | Use a logger traversing the entire cause and suppressed tree. |
| `e.fillInStackTrace()` before rethrowing | Resets stack snapshot, erasing where the error started. | Rethrow the original or wrap with cause; don't alter trace lightly. |
| `new IOException(context, null)` when a real cause exists | Causing exception discarded. | Pass the real exception instead of null. |
| Logging raw paths/tokens/passwords in messages | Can leak secrets into logs, telemetry, or UI. | Redact, stratify diagnostics, and log correlation IDs. |
| Inferring retry policy from type name or message text | Easy to confuse missing file, permissions, and network issues. | Classify exceptions and business rules explicitly. |

## 11. Using Exception Chains in Logging and Monitoring

In practice, callers often need a short summary:

```text
Cannot start interactive session: configuration unavailable
```

Internal logging, however, should retain the full `Throwable`:

```java
// Illustrative code inside a catch(IOException e):
logger.error("Cannot start CLI session, operationId={}", operationId, e);
```

This uses **common SLF4J logger syntax**, which is **not in the Java standard library**, so the snippet **is not standalone without dependencies/logger and operationId variables**. The key principle is passing **`e` as a Throwable** to a logging API that supports it, rather than passing only `e.getMessage()`.

With only the JDK standard library, use `java.util.logging.Logger`:

```java
// Code snippet inside catch(IOException e), assuming Logger logger:
logger.log(java.util.logging.Level.SEVERE,
        "Cannot start CLI session", e);
```

Never put sensitive data into a cause message thinking "we don't log causes so it's safe": another logger later might print the whole chain. Design from the start so exceptions carry context **without raw secrets**.

### Verifying Causes and Suppressed Exceptions in Tests

Unit tests can assert:

- Wrapper `getMessage()` names the right operation.
- `getCause()` is non-null and has the expected subtype.
- `getCause().getSuppressed()` contains the expected cleanup failure.
- No secret messages or sensitive input leak.
- Errors propagate (never silently turned into normal values).
- No dependence on OS-specific absolute paths or exact stack-trace line numbers.

For integration tests, pin the toolchain/JDK and filesystem fixtures if asserting exact subtypes. For example, `NoSuchFileException` is a standard `IOException` subtype, though you shouldn't assume every filesystem provider emits that exact subtype in every circumstance.

## 12. Correctness When Error Details Are Unavailable

`Throwable.getCause()` can return `null`: some exceptions originate at the source without an underlying causing exception. Never write `error.getCause().getMessage()` in a generic error formatter without checking for null.

The helper below is an **integratable code snippet** that produces a simple cause-chain summary:

```java
static void reportCauses(Throwable failure) {
    Throwable current = failure;
    int depth = 0;
    while (current != null && depth < 8) {
        System.err.println(current.getClass().getSimpleName()
                + ": " + current.getMessage());
        current = current.getCause();
        depth++;
    }
}
```

Bounding `depth` prevents infinite output on cyclic or malicious cause graphs. This helper only walks the cause chain—it **does not inspect `getSuppressed()`** and is not a full logger. For technical logs, prefer a logging framework or `Throwable.printStackTrace` on a controlled internal channel.

### When is there *no* underlying Throwable?

- `System.console()==null`: absence of an interactive device does not generate an OS-level I/O exception. Return a configuration error `IllegalStateException` or a dedicated error result.
- `readLine()==null`: EOF. If business rules require a line, you can create `EOFException("Required input ended")`, without fabricating a nonexistent cause.
- Malformed input value: typically a validation error, not an `IOException`; avoid using I/O exceptions for every invalid user entry.
- Missing config: may be a configuration error, whereas **an OS failure while reading the config file** warrants an `IOException`.

## 13. Case Study: CLI Reading a Config File Before Prompting Console

A CLI program may need to read `prompt.txt` to display instructions:

```text
CLI entrypoint
  |
  +-- load prompt.txt
  |      |
  |      +-- IOException: Cannot load prompt for session
  |             Caused by: NoSuchFileException
  |
  +-- System.console()
         |
         +-- null  -> no interactive capability (not an IOException from OS)
         +-- Console.readLine() == null -> EOF
         +-- Console.readLine() throws IOError -> console operation failure
         +-- valid String -> continue
```

When logged, a useful entry looks like:

```text
operation=load-console-prompt
status=failed
errorType=IOException
causeType=NoSuchFileException
userMessage=Cannot start interactive session
```

This is a **logging model**, not mandatory Java output. With structured logging, you can add operation IDs, request IDs, and redacted metadata, while avoiding printing passwords, absolute paths, or raw sensitive input.

At the entrypoint, the CLI should exit with a non-zero exit code and a helpful message for operators. Avoid showing raw stack traces to end users when paths/configs could reveal sensitive details.

## 14. Checklist for Preserving I/O Error Details

1. Identify the **actual origin** of the error: stream/file, Console, EOF, or missing Console.
2. Pick the right exception type rather than throwing `IOException` for all user errors.
3. If catching a real Throwable, pass it as the **cause** when wrapping: `new IOException(context, e)`.
4. Context messages should describe the operation, not merely echo the lower-level message.
5. If the caller already understands the I/O error and needs no added context, consider `throw e;` over redundant wrapping.
6. Use `try-with-resources` for application-owned resources to preserve **primary + suppressed** on cleanup failures.
7. When logging, attach the Throwable object preserving causes/suppressed, not just a string.
8. For Console, check `System.console() != null`, `readLine()/readPassword() != null`, and the `IOError` path.
9. Never log passwords/tokens; `readPassword` uses `char[]` and clears the array when done.
10. Never discard `InterruptedException`/interrupt flags via careless catch-and-wrap; if an I/O layer has interruption semantics, preserve a proper cancellation policy.
11. Never use broad `catch(Throwable)` and blindly continue execution.
12. Separate technical details for internal logs from safe user-facing messages.
13. Test wrapper causes, suppressed exceptions, EOF, missing console, and CLI exit codes.
14. Keep tests independent of OS-specific stack-trace lines or absolute paths; assert semantic fields.

## 15. Practice Exercises

**Exercise A — Print the cause chain.** Modify the program to print `bridged.getCause().getCause().getMessage()`. Predict the output from the constructor creating `IOException("terminal disconnected")`. Then replace it with a Throwable having no message and handle null safely.

**Exercise B — Compare constructors.** Inside a `catch(IOException e)`, create two exceptions: `new IOException("read failed")` and `new IOException("read failed", e)`. Inspect `getCause()` for each; explain why one loses information.

**Exercise C — Resource closing failure.** In `FailingInput`, remove the exception in `read()` while keeping the throw in `close()`. After running, identify the primary exception and the suppressed count. Why does it differ from when both body and close fail?

**Exercise D — Console boundary design.** Write tests for `requiredConsoleLine` through an injectable abstraction or adapter, without relying on the test environment's `System.console()`. Distinguish missing console, console EOF, and I/O errors.

**Exercise E — Safe logging.** Build a function mapping an `IOException` to a public message, operation ID, and internal log entry. Verify secrets/tokens never appear in anything printed or logged.

## 16. Knowledge Check Questions

**Question 1.** Does `throw new IOException(e.getMessage())` preserve the original exception?

**Answer:** No. It only copies text, leaving `getCause() == null` and losing the original type, stack trace, and suppressed exceptions. Use `new IOException(context, e)` when wrapping.

**Question 2.** When `IOException(String, Throwable)` has a cause, does the outer message automatically append the cause's message?

**Answer:** No. The outer message stores the exact string passed in; the cause is stored separately and visible via `getCause()` or a logger printing the full chain.

**Question 3.** If the try body throws IOException and close also throws IOException, which error does `try-with-resources` prioritize?

**Answer:** The body's error stays **primary**; the close error becomes **suppressed** on the primary. If the primary is later wrapped, the suppressed error remains on the inner cause.

**Question 4.** Does `Console.readLine()` always throw checked `IOException` on I/O failure?

**Answer:** No. The Console API specifies throwing `IOError`, a subclass of `Error`. Catching only `IOException` will miss it; design boundary adapters and policies appropriately.

**Question 5.** Do `System.console()==null` or `Console.readLine()==null` inherently have a cause to wrap?

**Answer:** No. The first is missing interactive capability and the second is EOF. You can raise a contract error if input is mandatory, but never fabricate an underlying Throwable.

**Question 6.** Why might `getSuppressed()` on an outer wrapper be empty even though a close error occurred?

**Answer:** The close error was suppressed **on the primary**, which then became the wrapper's cause. Inspect `wrapper.getCause().getSuppressed()` or use a logger supporting the full error tree.

**Question 7.** When should you use `UncheckedIOException` instead of `IOException`?

**Answer:** When a boundary cannot or should not declare checked exceptions, yet still needs to preserve a real `IOException` as the cause. Never switch to unchecked just to avoid handling errors.

## 17. Applicable Official Java Documentation

- [IOException — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/IOException.html): `(String, Throwable)` and `(Throwable)` constructors available since Java 6.
- [Throwable — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Throwable.html): cause chain, `getCause`, `getSuppressed`, `getStackTrace`, and `initCause`.
- [Console — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/Console.html): `readLine`, `readPassword`, EOF, and `IOError`.
- [IOError — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/IOError.html): serious I/O error extending `Error` with a cause constructor.
- [UncheckedIOException — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/UncheckedIOException.html): unchecked wrapper for an `IOException` cause.
- [Files — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html): reading data from files and errors that may occur.
- [Java Language Specification — try-with-resources](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.20.3): try-with-resources structure and suppressed exception semantics.

**Takeaway:** `IOException` can carry a **contextual message** and a **cause holding the original technical details**. Use `new IOException(message, cause)` when translating errors, `try-with-resources` to retain primary/suppressed errors, and log the full Throwable at protected boundaries. Specifically for `Console`, distinguish **missing Console**, **EOF**, and **`IOError`**; never discard causes or swallow system errors just to keep a program "running".
