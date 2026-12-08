# Exception, Null, Resource, and Logging Conventions

One Java service returns `null` when a report is not found. Another service throws `IllegalStateException` in the same situation. When writing a file fails, a third class catches every exception, logs "an error occurred", and returns as if the job succeeded. Callers must memorize each class's convention, while operators cannot tell which log record reflects the root cause.

These choices are not merely coding preferences. They determine **how callers understand contracts, who is responsible for error recovery, whether resources are released, and whether the system captures enough evidence to investigate**.

In the **CODE_QUALITY_FUNDAMENTALS** module, we learn the properties that determine whether source code is **reliable, understandable, and changeable**. In the **Conventions and Consistency** chapter, this lesson shows how to align four sets of decisions that frequently appear at component boundaries: **exceptions, missing values, resource lifecycles, and logging**.

## Learning Objectives

After this lesson, you can:

- Distinguish **invalid input**, **contractual not-found cases**, **business rejections**, and **technical failures** to choose appropriate error reporting.
- Consistently define when Java APIs accept `null`, return `Optional` or empty collections, and when data must be rejected right at the boundary.
- Determine **who creates, owns, and closes** a resource; use `try-with-resources` without accidentally closing caller-owned resources.
- Log at the right level, at the right boundary, with sufficient context while neither leaking secrets nor duplicating the same error.
- Apply these conventions in a Java 17 example with JUnit 5 tests and identify trade-offs a team must agree on.

## 1. Conventions Are Part of the Contract

A method's contract is more than parameter types and return type. Callers need to know **what inputs are valid, what counts as a normal outcome, what counts as an error, which resources remain open after the call, and what is recorded on failure**.

Look at the same requirement "find a report by ID":

~~~java
Report findById(String id);                  // Can it return null?
Optional<Report> findById(String id);        // Is not-found a normal outcome?
Report requireById(String id);               // Does not-found throw an exception?
~~~

All three signatures can make sense in three different contexts. What causes trouble is **failing to publish the contract clearly** or switching handling randomly across similar components.

| Area to align | Caller's question | Consequence of ambiguity |
| --- | --- | --- |
| Exceptions and errors | Which errors can happen? Do I handle them or let them propagate? | Catching wrong error types, swallowing errors, returning false success |
| `null` and absence | Is `null` valid, data absent, or a programming error? | Unexpected `NullPointerException`, confusing "missing" with "failed" |
| Resources | Does the method close my stream/connection? | Leaks, using closed resources, lifecycle conflicts |
| Logging | Who logs errors, at what level, and does it expose sensitive data? | Duplicate logs, missing context, information leaks |

A team can have more than one rule across **different boundaries**. For instance, the HTTP layer maps exceptions to status codes, whereas the business layer might return a result type. Consistency does not mean **every method must use the exact same exception or return type**. It means choices have rationale, documentation, and consistent application within their respective scope.

## 2. Exception Conventions: Classify Before Catching

In Java, exceptions can be **checked exceptions** (such as `IOException`, usually declared or handled) or **unchecked exceptions** (such as `IllegalArgumentException`, `IllegalStateException`). This is a language mechanism, **not** a complete classification between user errors, business rejections, and system failures.

A classification for team discussion:

| Situation | Meaning | Potentially suitable representation |
| --- | --- | --- |
| Parameter violates local condition | Caller violated precondition | `IllegalArgumentException`; `NullPointerException` for required `null` parameters |
| Data not found in a search operation | Absence is an expected possibility | `Optional.empty()` |
| Missing data required by an operation | Operation cannot complete | Clearly named exception, e.g., `ReportNotFoundException`, or failure result type |
| Rejection by business policy | E.g., out of stock, order cannot be cancelled | Business result/rejection type or exception per contract |
| File read/write error, network failure | Infrastructure could not perform operation | `IOException` or application-layer exception preserving cause |
| Object state violates operation precondition | Operation invalid for current state | `IllegalStateException` when semantically accurate |
| Unexpected programming error | Broken invariant, wrong assumption | Let error surface and get fixed; do not turn into normal output |

### Do Not Use Exceptions as the "Normal" Path When a Clearer Contract Exists

For example, a repository can use:

~~~java
public interface ReportRepository {
    Optional<Report> findById(String reportId);
}
~~~

For a **find** method, having no report is a natural result. Conversely, an operation to **export a requested report** may treat "does not exist" as a failure and translate it into `ReportNotFoundException`. These are two distinct contracts, not a contradiction.

If a system has multiple business rejection reasons that callers must handle, a `Success`/`Rejected(reason)` result type can be clearer than exceptions for every reason. Yet do not build a complex result-type hierarchy just to replace a simple error that already has a stable convention.

### Catch Only Where You Can Handle

A `catch` block should have a clear purpose: **recover**, **translate to the boundary's contract**, **perform controlled cleanup**, or **add context without losing the cause**.

Avoid writing:

~~~java
try {
    exportReport();
} catch (Exception ignored) {
    // Pretend the job completed.
}
~~~

This snippet can turn data-read errors, file-write failures, and programming bugs into a false success path, leaving data missing while the system stays silent.

When translating an infrastructure exception to a service exception, preserve **cause**:

~~~java
public final class ReportExportException extends RuntimeException {
    public ReportExportException(String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

~~~java
try {
    writeReportFile();
} catch (IOException ex) {
    throw new ReportExportException("Report export failed", ex);
}
~~~

These two snippets illustrate a **translation pattern**, not standalone functions from the later example. Wrapping `IOException` only makes sense if the new boundary has a consistent contract using `ReportExportException`. If the calling layer can handle `IOException`, you can declare `throws IOException` and let it propagate; mechanical wrapping only obscures error distinctions.

**Do not catch `Throwable` or `Error` as a routine business-handling mechanism.** For `InterruptedException`, never accidentally swallow the interrupt signal: if converting to an unchecked exception where appropriate, restore the flag via `Thread.currentThread().interrupt()` beforehand.

## 3. `null`: "Absent" or "Invalid"?

A `null` value can carry multiple interpretations: caller omitted it, result does not exist yet, not applicable, or an unreported error. **One value carrying multiple meanings** forces readers to guess.

For a new Java API, consider these conventions:

1. **Required parameters:** reject `null` at the boundary, typically with `Objects.requireNonNull`.
2. **Searches that may find nothing:** return `Optional<T>` when absence is a natural part of the contract.
3. **Collections with zero elements:** typically return an empty collection, not `null`.
4. **External input data:** distinguish *field omitted*, *field set to `null`*, and *empty field* per the JSON/API contract without collapsing the three states.
5. **Legacy APIs already allowing `null`:** respect existing compatibility or migrate on a plan; do not "clean up" abruptly without checking impact.

Example:

~~~java
import java.util.List;
import java.util.Objects;
import java.util.Optional;

public final class CustomerDirectory {
    private final CustomerRepository repository;

    public CustomerDirectory(CustomerRepository repository) {
        this.repository = Objects.requireNonNull(repository, "repository");
    }

    public Optional<Customer> find(String customerId) {
        if (customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException(
                "customerId must not be blank"
            );
        }
        return repository.findById(customerId);
    }

    public List<Customer> findActiveCustomers() {
        return List.copyOf(repository.findActive());
    }
}
~~~

This snippet **illustrates the convention**: types `CustomerRepository` and `Customer` require project definitions. `find` rejects invalid IDs, while `Optional.empty()` can mean a syntactically valid ID that was not found. `findActiveCustomers` returns an empty list when no active customers exist, and `List.copyOf` rejects `null` elements while producing an unmodifiable result.

### Use `Optional` in the Right Context

`Optional<T>` fits when **a return value can contractually be absent**:

~~~java
Optional<Report> report = repository.findById("R-42");
report.ifPresent(this::displayReport);
~~~

However, `Optional` is not a default replacement for every parameter, field, or collection. A required field should be declared and validated as required; a collection with no items should be an empty list when rules specify so.

Do not write the following when "not found" and "database down" must be distinguished:

~~~java
try {
    return repository.findById(reportId);
} catch (Exception ex) {
    return Optional.empty(); // Wrong: turns an outage into "absent".
}
~~~

Technical failures must follow the error contract rather than silently becoming "not found". Likewise, never use `null` as a substitute for properly handling real failures.

### Nullable Annotations Help, Yet Do Not Replace Runtime Checks

Depending on the project, annotations such as `@Nullable` and `@NonNull` can help IDEs or static analyzers catch misuse. However, they belong to different libraries and conventions, so standardize on **one supported annotation set** and how tooling interprets it. Annotations do not automatically enforce runtime checks on every call. At boundaries receiving HTTP or untrusted input, real runtime validation remains essential.

## 4. Resources: Who Creates, Who Closes?

Resources such as file streams, network connections, readers/writers, transactions, and executors have **lifecycles**, not just data values. Opening without closing can exhaust file descriptors, hold connections too long, or fail to flush output to disk.

A vital convention:

**The component that creates a resource is normally responsible for releasing it, unless the contract explicitly transfers ownership.**

| Situation | Who normally closes it? | What to publish |
| --- | --- | --- |
| Method calls `Files.newBufferedWriter(...)` itself | The method itself | Close/flush upon completion, even on error |
| Method receives an `OutputStream` passed by caller | Usually the caller | Is the callee allowed to close the stream? |
| Repository returns a `Stream<T>` tied to a DB connection | Depends on repository contract | Does the stream keep the connection open and who closes it? |
| Connection pool created at application startup | Application lifecycle manager | When the pool closes and who shares it |
| A transaction serving one business operation | Transaction boundary | Commit, rollback, and resource-closing conditions |

What to avoid is **closing a resource the caller still needs**, or returning an open resource without stating who must close it.

### Use `try-with-resources` for Resources You Own

~~~java
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

void writeLines(Path target, List<String> lines) throws IOException {
    try (BufferedWriter writer = Files.newBufferedWriter(
            target, StandardCharsets.UTF_8)) {
        for (String line : lines) {
            writer.write(line);
            writer.newLine();
        }
    }
}
~~~

`BufferedWriter` implements `AutoCloseable`. Java calls `close()` upon exiting the block, even if `write` throws; closing also flushes the buffer per the writer's contract. Yet **closing a resource can itself fail** and the file may already be partially written. `try-with-resources` guarantees the language-level close step—not that the entire file export is an atomic transaction.

If both the block body and `close()` throw exceptions, Java keeps the primary error in the thrown exception and attaches close-time errors as **suppressed exceptions**. When investigating tricky failures, `getSuppressed()` can provide vital clues; do not replace the entire exception with a generic message that erases traces.

### Do Not Arbitrarily Close Resources Received From Callers

~~~java
void writeMessage(OutputStream destination, String message)
        throws IOException {
    destination.write(message.getBytes(StandardCharsets.UTF_8));
    // Do not close destination: caller still owns the stream.
}
~~~

If a method wants to take ownership and close `destination`, the contract must state so explicitly. Wrapping a caller-owned `OutputStream` in a `BufferedWriter` inside `try-with-resources` will **close the underlying stream too** when the wrapper closes, unless handled via a dedicated ownership design. Decide upfront rather than guessing.

## 5. Logging: Record Useful Events, Not Everything

Logging serves **diagnostics, observability, and operations**. It does not replace return values or error handling. A helpful log line tells **what happened, where, and under what conditions to investigate**, without introducing security risks.

Suggested log-level conventions (adaptable per system):

| Level / kind | When appropriate | Examples |
| --- | --- | --- |
| DEBUG / FINE | Technical detail for investigation, toggleable | Branch decisions, wait durations, non-sensitive metrics |
| INFO | Notable normal operational events | Export job finished, major state transitions |
| WARN / WARNING | Handled anomalies worth noting | Policy rejection, multiple retries (volume-dependent) |
| ERROR / SEVERE | Critical operation failed, needs attention or alerting | Unable to write file, lost required dependency connection |
| Audit record | Events needing traceability, access control, separate retention | Who approved a sensitive action, access decisions |

Level names depend on the framework: `java.util.logging` uses `FINE`, `INFO`, `WARNING`, `SEVERE`; SLF4J commonly uses `DEBUG`, `INFO`, `WARN`, `ERROR`. Not every project needs the same library, yet **semantics and collection must be consistent within the project**.

### Log Where Responsibility for Handling Lives

Suppose a repository throws `IOException`, a service catches and logs a stack trace then rethrows, a controller logs the stack trace again, and the HTTP layer logs the error too. **A single failure can appear as three or four "errors"** in logs, making it hard for on-call operators to count real incidents.

A useful principle: **lower components provide meaningful exceptions with full causes; the boundary responsible for handling or reporting logs with appropriate operational context**. If an intermediate layer logs to add genuinely necessary context, align on avoiding duplicate stack traces across layers.

Do not log every input error as a severe system failure. A non-existent report ID may just be a normal business outcome; logging `SEVERE` on every such request creates alert noise. Conversely, repeated file-write failures are worth tracking.

### Useful Context vs. Data Not to Log

An operational log entry is typically helpful when it carries **event code, correlation/trace ID, operation name, timestamp, environment/version, and error category** as needed for investigation.

Avoid placing directly into logs:

- Passwords, access tokens, API keys, auth cookies, or connection strings containing secrets.
- Report contents, personal data, or payment details unnecessary for logging purposes.
- Full request bodies or headers simply because an error occurred.
- Untrusted strings used to format log lines without sanitization, allowing fake lines or fake fields.

**Stack traces can also contain file paths, arguments, or messages from external systems.** Decisions to log full exceptions must accompany log access controls, redaction, and retention limits.

When auditing sensitive actions is required, use an audit mechanism built specifically for traceability and tamper resistance; standard application logs do not inherently satisfy audit requirements.

## 6. End-to-End Example: Exporting a Report to a File

Suppose an application exports a text report with a **hypothetical contract**:

- `reportId` is required, neither `null` nor blank.
- Look up the report in the repository; having no report is a possible outcome of lookup.
- When asked to **export** a non-existent report, reject with a clearly named exception.
- Errors opening, writing, or closing the file surface to callers as `IOException`.
- When the service creates a writer, it must close that writer even on error.
- The service does not log every time it throws; the application boundary handles logging and response mapping.

The snippets below use **Java 17+**. In a real project, `public` types belong in matching Java files. The example focuses purely on the lesson's four conventions; the output path is assumed to be **chosen by a trusted component**, not taken directly from external user input.

### 6.1. Report Value and Repository

~~~java
import java.util.List;
import java.util.Objects;

public record Report(List<String> lines) {
    public Report {
        lines = List.copyOf(Objects.requireNonNull(lines, "lines"));
    }
}
~~~

`Report` holds lines of text. `List.copyOf` produces a list unmodifiable via the API and rejects `null` elements. Since elements are `String` (immutable), callers cannot mutate line contents via a shared reference. If a real problem had complex mutable line structures, consider defensive copying or dedicated value types.

~~~java
import java.util.Optional;

public interface ReportRepository {
    Optional<Report> findById(String reportId);
}
~~~

The repository returns `Optional.empty()` for expected **not-found** cases. Connection or query failures must follow the adapter's error contract; never turn all failures into `Optional.empty()`.

### 6.2. Meaningful Exception

~~~java
public final class ReportNotFoundException extends RuntimeException {
    public ReportNotFoundException() {
        super("Requested report does not exist");
    }
}
~~~

In this example, the report ID is omitted from the error message to avoid accidentally leaking a sensitive identifier into uncontrolled log layers. If a project needs the ID for investigation, manage it under data policy and log context rather than putting raw inputs into every exception by default.

### 6.3. Service Managing Resources and Errors

~~~java
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Objects;

public final class ReportExportService {
    private final ReportRepository repository;

    public ReportExportService(ReportRepository repository) {
        this.repository = Objects.requireNonNull(repository, "repository");
    }

    public void exportToFile(String reportId, Path destination)
            throws IOException {
        if (reportId == null || reportId.isBlank()) {
            throw new IllegalArgumentException("reportId must not be blank");
        }
        Objects.requireNonNull(destination, "destination");

        Report report = repository.findById(reportId)
            .orElseThrow(ReportNotFoundException::new);

        try (BufferedWriter writer = Files.newBufferedWriter(
                destination, StandardCharsets.UTF_8)) {
            for (String line : report.lines()) {
                writer.write(line);
                writer.newLine();
            }
        }
    }
}
~~~

Decisions directly readable from the code:

1. **Preconditions:** blank IDs are rejected before querying the repository; `null` paths are rejected before creating a writer.
2. **Absence:** the repository may return `Optional.empty()`, while the export operation translates it into `ReportNotFoundException` because it cannot complete.
3. **I/O:** the method declares `throws IOException`, never turning write failures into false success.
4. **Ownership:** the method creates the writer and closes it via `try-with-resources`.
5. **Logging:** the service avoids logging the same exception across layers; the request/job handler adds context and logs per operational convention.

**Limitations of the example:** `Files.newBufferedWriter` with default options can create a new file or overwrite an existing file's content. If a mid-write failure occurs, the target file may hold partial data. If file export must be **atomic**, design an extra step to write a temp file, sync data if needed, move the file as supported by the filesystem, and handle recovery. Never mistake `try-with-resources` for a filesystem transaction guarantee.

Client-supplied paths can also create out-of-scope access risks. The example assumes `destination` was selected by a trusted layer; real systems must verify write permissions, allowed storage directories, and overwrite policies.

## 7. Testing the Contract With JUnit 5

A test suite should verify **valid input, invalid input, missing data, and I/O failure**. JUnit Jupiter example using `@TempDir` so each test gets an isolated directory:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class ReportExportServiceTest {
    @TempDir
    Path tempDir;

    private ReportRepository repository() {
        return id -> "R-1".equals(id)
            ? Optional.of(new Report(List.of("Report", "Total: 200")))
            : Optional.empty();
    }

    @Test
    void exportsReportWhenPresent() throws IOException {
        ReportExportService service =
            new ReportExportService(repository());
        Path file = tempDir.resolve("report.txt");

        service.exportToFile("R-1", file);

        assertEquals(
            List.of("Report", "Total: 200"),
            Files.readAllLines(file)
        );
    }

    @Test
    void missingReportDoesNotCreateOutputFile() {
        ReportExportService service =
            new ReportExportService(repository());
        Path file = tempDir.resolve("missing.txt");

        assertThrows(
            ReportNotFoundException.class,
            () -> service.exportToFile("R-404", file)
        );
        assertFalse(Files.exists(file));
    }

    @Test
    void rejectsInvalidArguments() {
        ReportExportService service =
            new ReportExportService(repository());
        Path file = tempDir.resolve("report.txt");

        assertThrows(
            IllegalArgumentException.class,
            () -> service.exportToFile(" ", file)
        );
        assertThrows(
            NullPointerException.class,
            () -> service.exportToFile("R-1", null)
        );
    }

    @Test
    void propagatesFileSystemFailure() {
        ReportExportService service =
            new ReportExportService(repository());
        Path file = tempDir.resolve("absent-parent").resolve("report.txt");

        assertThrows(
            IOException.class,
            () -> service.exportToFile("R-1", file)
        );
    }
}
~~~

Expected values come from **the described contract**, not by recomputing with the export method's own algorithm. `@TempDir` reduces the risk of tests sharing one fixed file. The test intentionally picks a path with a missing parent directory to verify `IOException` propagation; that is a specific case and does not prove every write error is covered.

Tests do not call `close()` manually: verifying `try-with-resources` is part of code review, while integration tests can check filesystem failure and partial-write behavior. For database connections or other infrastructure resources, run tests at their respective boundaries; fake repositories do not prove real adapters close connections properly.

## 8. Moving Logging to the Handling Boundary Without Losing Errors

Suppose a job acts as an operational boundary receiving a `traceId` generated by a trusted source. The job handler can pick log levels and propagate failures per application policy.

~~~java
import java.io.IOException;
import java.nio.file.Path;
import java.util.logging.Level;
import java.util.logging.Logger;

public final class ExportJobHandler {
    private static final Logger LOG =
        Logger.getLogger(ExportJobHandler.class.getName());

    private final ReportExportService exportService;

    public ExportJobHandler(ReportExportService exportService) {
        this.exportService = java.util.Objects.requireNonNull(exportService);
    }

    public void run(String reportId, Path destination, String traceId)
            throws IOException {
        try {
            exportService.exportToFile(reportId, destination);
            LOG.log(Level.INFO, "export_completed traceId={0}", traceId);
        } catch (ReportNotFoundException ex) {
            LOG.log(Level.INFO, "export_not_found traceId={0}", traceId);
            throw ex;
        } catch (IOException ex) {
            LOG.log(
                Level.SEVERE,
                "export_io_failed traceId=" + traceId,
                ex
            );
            throw ex;
        }
    }
}
~~~

Here, the handler writes one log record per meaningful outcome while the service avoids duplicate logging. If the handler rethrows up to a scheduler/controller that also has a stack-trace logging rule, the team must decide **where the final error-logging point is**. This snippet assumes `traceId` is already normalized and safe to log; real systems must never trust values containing control characters or arbitrary user content.

Likewise, passing `ex` to `LOG.log` can cause messages, causes, and stack traces to be logged. Evaluate log security policies and whether adapter exceptions carry sensitive data before applying directly in production.

### Logging Is Not Error Handling

A `SEVERE` log record does not recover a failed operation, roll back data, retry, or notify users cleanly. Those behaviors must be defined **separately**.

For retryable jobs, the handler or scheduler must know which errors are safe to retry, whether duplicate/overwritten files are possible, and how to detect completion. Without idempotency or state checks, retries after a single failure can repeat side effects multiple times. Good logging conventions aid investigation yet do not replace safe retry design.

## 9. Conventions Must Align With One Another

The four topics cannot be separated:

~~~text
          Inputs & state
                  |
        null / Optional / validate
                  |
           Business operation
                  |
          +-------+--------+
          |                |
       Success          Failure
          |                |
    Close resources   Preserve cause
          |                |
          +-------+--------+
                  |
          Handling boundary
         log / error response
~~~

Inconsistent designs often exhibit combinations like:

- Returning `null` on database timeout -> callers assume "no data".
- Logging an error yet returning success -> monitoring records failure while the API reports success.
- Catching an exception and returning early without closing streams -> resources leak right when the system is failing.
- Closing a caller-owned stream -> a "helpful" step breaks downstream processing.
- Throwing exceptions without cause while logging at every layer -> loses root evidence while creating duplicate logs.

Quality comes from **input, error, resource, and observability contracts pointing to the same meaning**. When maintainers see `Optional.empty()`, they should know it means missing data per contract; when they see `IOException`, they should know I/O failed; when they see `export_io_failed` in logs, they should trace one genuine failed run.

## 10. Choosing Conventions by Boundary

Some decisions should be recorded briefly by the team, not necessarily as lengthy manuals:

| Boundary | Candidate convention | What to re-check on change |
| --- | --- | --- |
| Public Java API | Required `null` rejected; absence via `Optional` when fitting | Existing caller compatibility |
| Domain/service | Business outcomes distinct from infrastructure failures | Redefining states, errors, and retry rules |
| Repository | "Not found" distinct from "cannot read data" | Does the real adapter preserve that distinction? |
| I/O adapter | Resources created at adapter and closed in scope | Streaming, pooling, transactions |
| HTTP/controller | Exceptions mapped to stable error codes and public payloads | Avoid info leaks; keep error API stable |
| Job/scheduler | Which errors retry vs. stop/alert | Idempotency, partial writes, retry limits |
| Logging/observability | Event codes, trace ID, log levels, redaction rules | Sensitive data, retention, duplicate alerts |

**Do not change conventions just to make code "prettier"** if doing so breaks client contracts. Changing an API from returning `null` to `Optional<T>` changes its signature; changing from `false` to throwing an exception changes behavior; closing an `OutputStream` that used to stay open changes resource lifecycles. Review compatibility, update docs, and run regression tests.

## 11. Code Review Checklist

1. **Inputs:** is `null` accepted? Do blank strings, empty lists, and missing objects mean different things?
2. **Results:** does `Optional.empty()` represent missing data or hide a real failure? Is an empty collection appropriate?
3. **Exceptions:** are invalid inputs, business rejections, and infrastructure failures distinguished? Are exceptions caught too broadly or swallowed?
4. **Failure causes:** when wrapping exceptions, are `cause` and necessary diagnostics intact? Are thread interrupts handled properly?
5. **Ownership:** who opens and closes streams/connections/executors? Are caller-owned resources closed by mistake?
6. **Failure paths:** on mid-operation failure, are resources closed? Are there partial files/transactions/data to recover?
7. **Logging:** is the right layer logging? Are logs duplicated or are rejections logged as severe errors?
8. **Log security:** are tokens, personal data, file contents, sensitive paths, or untrusted inputs present?
9. **Consistency:** do comparable services describe errors, absence, and lifecycles the same way? If not, is a reason documented?
10. **Verification:** are there tests for missing values, invalid arguments, normal outcomes, and appropriate resource failures? Are real adapters integration-tested when needed?

Good conventions help readers predict **what happens without opening every file across every layer**. This is a major payoff of consistency in multi-developer projects.

## 12. Practice Exercise

Consider a method reading the first line of a text file:

~~~java
String readFirstLine(Path path) {
    try {
        BufferedReader reader = Files.newBufferedReader(path);
        return reader.readLine();
    } catch (Exception ex) {
        System.out.println("FAILED: " + ex.getMessage());
        return null;
    }
}
~~~

Suppose the desired contract is:

- `path` must not be `null`.
- **An empty file** is a normal result represented as "no first line".
- **Failing to open or read the file** is an I/O error reported to the caller.
- The method owns the reader it creates and must close it.
- This utility method does not dictate the application's logging policy.

**Question A.** Name at least four convention flaws in the current snippet.

**Question B.** Redesign the signature to distinguish "empty file" from "I/O failure" without returning `null`.

**Question C.** Where should logging happen if this function is called from an HTTP endpoint? Why?

### Suggested Answers

**A.** Reader is never closed; `catch (Exception)` is overly broad; `null` ambiguously means both "empty file" and "error"; `System.out.println` lacks context and security controls; `path == null` falls into the generic error path; callers cannot tell when to retry.

**B.** You can use:

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Objects;
import java.util.Optional;

public static Optional<String> readFirstLine(Path path) throws IOException {
    Objects.requireNonNull(path, "path");

    try (BufferedReader reader =
            Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
        return Optional.ofNullable(reader.readLine());
    }
}
~~~

`BufferedReader.readLine()` returns `null` at end-of-file without reading any line; converting the result to `Optional.empty()` clearly describes an empty file. Open/read/close errors surface via `IOException`, while `try-with-resources` handles closing the reader. For a file whose first line is blank, the method returns `Optional.of("")`—**different** from a file with zero lines. That distinction is useful if the contract cares about line content.

**C.** The utility class lets `IOException` propagate untouched. The HTTP handler or designated application exception handler should map the error to an appropriate response and log with trace ID/error code after redacting sensitive data. If the utility, service, and handler all log the same stack trace, one failure can be counted as multiple incidents.

## Key Takeaways

**Exception, null, resource, and logging conventions** enable components to communicate through predictable contracts. Exceptions explain why an operation could not finish; `Optional` or empty collections describe absence when normal; resource ownership determines who closes and recovers; logging provides investigation evidence at the right boundary.

No single choice fits every project. What matters is **distinguishing situations accurately**, publishing **contracts aligned with responsibilities**, enforcing them **consistently**, and testing failure paths. When these conventions reinforce one another, code becomes easier to read, less prone to misuse, and easier to change without forcing callers to guess.
