# Isolating Time or I/O Dependencies for Testability

A service checks expired subscriptions, reads data from a file, and writes notifications to an outbox. At first glance the logic seems simple: get today's date, compare against the expiry date, and emit reminders for expired subscriptions. Yet in tests, the service reads the real system clock and hits the real filesystem. Results depend on the run date, timezone, file state, and machine permissions. Tests can pass today and fail tomorrow, or require setting up a whole environment just to test a date comparison.

In this practice lesson in the **Practice** chapter of **CODE_QUALITY_FUNDAMENTALS**, you will isolate time and I/O dependencies from business logic so tests run deterministically. This supports the module's goal: understanding the attributes that make source code **reliable, understandable, and changeable**.

You will start from Java code that calls `LocalDate.now()` and `Files` directly, then introduce small boundaries to swap out the clock, data source, and notification sink in unit tests. At the end, the filesystem adapters are still verified using integration tests in a temporary directory.

## Practice Objectives

After completing this lesson, you can:

1. Identify nondeterministic dependencies such as the system clock, filesystem, and network.
2. Explain why calling time or I/O APIs directly makes tests hard to reproduce.
3. Inject `Clock` to control dates and times in tests.
4. Separate repositories and notifiers into interfaces with narrow contracts.
5. Write unit tests with fakes to verify logic and side effects.
6. Write integration tests for file adapters using `@TempDir`.
7. Verify edge cases, I/O errors, timezones, and design boundaries.

## 1. Context and Exercise Contract

The application tracks subscriptions with three fields:

| Field | Meaning |
| --- | --- |
| `id` | Subscription identifier. |
| `email` | Recipient address for notifications. |
| `expiresOn` | Date the subscription expires. |

Business rules for this exercise:

- A subscription is expired if `expiresOn` is **strictly before today**.
- A subscription whose `expiresOn` equals today remains active for the full day.
- Subscriptions with future expiry dates are not reminded.
- Each expired subscription produces one notification line in the outbox.
- If reading the data source or writing to the outbox encounters an I/O error, the service propagates the error to the caller.

This is a simplified contract for practice. Real systems may require hourly rules, customer-specific timezones, grace periods, cancellation states, or advance reminder policies. Do not invent those rules unless requested.

Sample CSV data:

```csv
id,email,expiresOn
SUB-101,linh@example.test,2026-11-15
SUB-102,nam@example.test,2026-11-16
SUB-103,mai@example.test,2026-11-20
```

If the business date is 2026-11-16:

| Subscription | Expiry Date | Result |
| --- | --- | --- |
| `SUB-101` | 2026-11-15 | Send reminder. |
| `SUB-102` | 2026-11-16 | Do not remind. |
| `SUB-103` | 2026-11-20 | Do not remind. |

## 2. Identifying Dependencies in the Initial Code

Suppose the legacy service is written like this:

**`LegacyExpiryReminder.java`**

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.time.LocalDate;
import java.util.List;

final class LegacyExpiryReminder {
    int notifyExpired(Path inputFile, Path outboxFile)
            throws IOException {
        LocalDate today = LocalDate.now();
        List<String> lines = Files.readAllLines(
                inputFile, StandardCharsets.UTF_8);

        int notified = 0;
        for (int i = 1; i < lines.size(); i++) {
            String[] fields = lines.get(i).split(",", -1);
            String id = fields[0];
            String email = fields[1];
            LocalDate expiresOn = LocalDate.parse(fields[2]);

            if (expiresOn.isBefore(today)) {
                String message = id + "," + email + ",EXPIRED"
                        + System.lineSeparator();
                Files.writeString(
                        outboxFile,
                        message,
                        StandardCharsets.UTF_8,
                        StandardOpenOption.CREATE,
                        StandardOpenOption.APPEND);
                notified++;
            }
        }
        return notified;
    }
}
```

This snippet is kept intentionally simple to expose the coupling problems:

1. `LocalDate.now()` reads the system clock, preventing tests from controlling the date.
2. `Files.readAllLines()` accesses the real filesystem.
3. `Files.writeString()` mixes side effects directly inside the business loop.
4. Neither the subscription source nor notification sink can be swapped with a fake.
5. Malformed CSV input can throw cryptic exceptions.

This parser handles only simple CSV where fields never contain commas or newlines. Production CSV requires a compliant parser handling quoting, escaping, and encoding per contract.

### Questions Before Refactoring

- Which part is pure business logic testable on its own?
- Which parts are merely details of obtaining dates or reading/writing data?
- Which dates must tests control?
- How do we verify the service does not emit notifications for active subscriptions?
- If writing the second notification fails after the first already wrote, what state is the system left in?

## 3. Separating Pure Logic From Side Effects

A straightforward split of responsibilities:

```mermaid
flowchart LR
    A["Clock"] --> S["ExpiryReminderService"]
    R["SubscriptionRepository"] --> S
    S --> N["ExpiryNotifier"]
    R --> DB["CSV / database adapter"]
    N --> OUT["File / email / queue adapter"]
```

The service orchestrates the rule. `Clock` supplies the current time. The repository reads data. The notifier performs the side effect. In unit tests, all three dependencies can be replaced by a fixed clock and fakes.

You do not need interfaces for every line of code. Introduce boundaries only where justified: time changes results; filesystem or network produces side effects; and tests need control over boundaries that may also have multiple implementations.

## 4. Step 1 — Isolate Time With `Clock`

Java provides `java.time.Clock` to inject a time source into code. Instead of calling `LocalDate.now()` directly:

```java
LocalDate today = LocalDate.now();
```

use:

```java
LocalDate today = LocalDate.now(clock);
```

`Clock` is a standard JDK abstraction. Production uses a system clock; tests use a fixed clock.

### Choose the Timezone Deliberately

`LocalDate.now(clock)` derives the date in the `Clock`'s timezone. Thus timezone is part of the time contract and must never silently depend on whichever host runs the process.

Example composition root for a system whose business date uses Vietnam time:

```java
import java.time.Clock;
import java.time.ZoneId;

Clock businessClock =
        Clock.system(ZoneId.of("Asia/Ho_Chi_Minh"));
```

If a system uses UTC or another timezone, configure it according to actual business rules. Do not pick the timezone based on server location when business dates are defined in the customer's region.

### Testing With a Fixed Clock

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

Clock fixedClock = Clock.fixed(
        Instant.parse("2026-11-16T00:00:00Z"),
        ZoneOffset.UTC);
```

Every call to `LocalDate.now(fixedClock)` returns `2026-11-16` in UTC. Tests never wait for real time to pass or alter the machine's clock.

**Note:** `Clock.fixed` freezes both the instant and the timezone. To test crossing midnight, construct distinct fixed clocks or use `Clock.offset` intentionally. Avoid `Thread.sleep()` to wait for date/time changes.

## 5. Step 2 — Define Data Types and I/O Ports

First model a subscription:

**`Subscription.java`**

```java
import java.time.LocalDate;
import java.util.Objects;

public record Subscription(
        String id,
        String email,
        LocalDate expiresOn) {

    public Subscription {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("ID is required");
        }
        if (email == null || email.isBlank()) {
            throw new IllegalArgumentException("Email is required");
        }
        Objects.requireNonNull(expiresOn, "expiresOn");
    }
}
```

Next declare the two interfaces:

**`SubscriptionRepository.java`**

```java
import java.io.IOException;
import java.util.List;

public interface SubscriptionRepository {
    List<Subscription> findAll() throws IOException;
}
```

**`ExpiryNotifier.java`**

```java
import java.io.IOException;

public interface ExpiryNotifier {
    void notifyExpired(Subscription subscription) throws IOException;
}
```

These two interfaces capture the application's contract:

- The repository returns the list of subscriptions; callers do not care whether data comes from CSV, DB, or an API.
- The notifier receives one subscription to remind; callers do not care whether it writes to a file, sends an email, or pushes to a queue.

`IOException` stays in the contract because the current adapters can experience I/O errors. Larger systems might define custom application exceptions, classify retryable versus non-retryable failures, or return structured error results. This exercise keeps standard exceptions to stay focused on dependency isolation.

## 6. Step 3 — Write the Testable Service

**`ExpiryReminderService.java`**

```java
import java.io.IOException;
import java.time.Clock;
import java.time.LocalDate;
import java.util.Objects;

public final class ExpiryReminderService {
    private final SubscriptionRepository repository;
    private final ExpiryNotifier notifier;
    private final Clock clock;

    public ExpiryReminderService(
            SubscriptionRepository repository,
            ExpiryNotifier notifier,
            Clock clock) {
        this.repository = Objects.requireNonNull(repository);
        this.notifier = Objects.requireNonNull(notifier);
        this.clock = Objects.requireNonNull(clock);
    }

    public int notifyExpiredSubscriptions() throws IOException {
        LocalDate today = LocalDate.now(clock);
        int notified = 0;

        for (Subscription subscription : repository.findAll()) {
            if (subscription.expiresOn().isBefore(today)) {
                notifier.notifyExpired(subscription);
                notified++;
            }
        }
        return notified;
    }
}
```

The service no longer knows about file paths or file-writing details. It only:

1. Gets today's date from the injected clock.
2. Reads subscriptions through the repository.
3. Evaluates `subscription.expiresOn().isBefore(today)`.
4. Calls the notifier for expired subscriptions.
5. Returns the count of notifications dispatched during execution.

`notified` increments only after `notifier.notifyExpired` returns. If the notifier throws `IOException` midway through the loop, the method fails with an exception while earlier notifications already emitted remain present. This is a **partial side effect** behavior you must understand. Production systems may require a transactional outbox, idempotency keys, retries, or delivery-state tracking to prevent duplicates.

## 7. Step 4 — Write Fakes for Unit Tests

A fake is a simple working implementation built to test calling code. Our fakes keep data in memory and record notified subscriptions.

**`InMemorySubscriptionRepository.java`**

```java
import java.util.List;

final class InMemorySubscriptionRepository
        implements SubscriptionRepository {
    private final List<Subscription> subscriptions;

    InMemorySubscriptionRepository(List<Subscription> subscriptions) {
        this.subscriptions = List.copyOf(subscriptions);
    }

    @Override
    public List<Subscription> findAll() {
        return subscriptions;
    }
}
```

**`RecordingExpiryNotifier.java`**

```java
import java.util.ArrayList;
import java.util.List;

final class RecordingExpiryNotifier implements ExpiryNotifier {
    private final List<Subscription> notified = new ArrayList<>();

    @Override
    public void notifyExpired(Subscription subscription) {
        notified.add(subscription);
    }

    List<Subscription> notified() {
        return List.copyOf(notified);
    }
}
```

Neither fake touches the filesystem or network. Tests can supply arbitrary data and assert exactly which subscriptions were selected.

### Unit Tests for the Date Condition

**`ExpiryReminderServiceTest.java`**

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.List;
import org.junit.jupiter.api.Test;

class ExpiryReminderServiceTest {
    private static Clock fixedClock() {
        return Clock.fixed(
                Instant.parse("2026-11-16T00:00:00Z"),
                ZoneOffset.UTC);
    }

    @Test
    void notifiesOnlySubscriptionsExpiredBeforeToday() throws Exception {
        List<Subscription> data = List.of(
                new Subscription(
                        "SUB-101", "linh@example.test",
                        LocalDate.of(2026, 11, 15)),
                new Subscription(
                        "SUB-102", "nam@example.test",
                        LocalDate.of(2026, 11, 16)),
                new Subscription(
                        "SUB-103", "mai@example.test",
                        LocalDate.of(2026, 11, 20)));

        var repository = new InMemorySubscriptionRepository(data);
        var notifier = new RecordingExpiryNotifier();
        var service = new ExpiryReminderService(
                repository, notifier, fixedClock());

        int count = service.notifyExpiredSubscriptions();

        assertEquals(1, count);
        assertEquals(List.of("SUB-101"),
                notifier.notified().stream()
                        .map(Subscription::id)
                        .toList());
    }

    @Test
    void doesNotNotifyWhenExpiryDateIsToday() throws Exception {
        var repository = new InMemorySubscriptionRepository(List.of(
                new Subscription(
                        "SUB-102", "nam@example.test",
                        LocalDate.of(2026, 11, 16))));
        var notifier = new RecordingExpiryNotifier();
        var service = new ExpiryReminderService(
                repository, notifier, fixedClock());

        assertEquals(0, service.notifyExpiredSubscriptions());
        assertTrue(notifier.notified().isEmpty());
    }

    @Test
    void doesNotNotifyFutureSubscriptions() throws Exception {
        var repository = new InMemorySubscriptionRepository(List.of(
                new Subscription(
                        "SUB-103", "mai@example.test",
                        LocalDate.of(2026, 11, 20))));
        var notifier = new RecordingExpiryNotifier();
        var service = new ExpiryReminderService(
                repository, notifier, fixedClock());

        assertEquals(0, service.notifyExpiredSubscriptions());
        assertTrue(notifier.notified().isEmpty());
    }
}
```

These tests verify three cases: expiry before today triggers notification, expiry equal to today does not, and future expiry does not. Expected values come from the exercise contract rather than being recomputed with the service's logic.

### Testing Repository Read Failures

The service must preserve explicit error behavior. We can use a lambda since `SubscriptionRepository` is a single-method interface:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.io.IOException;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class ExpiryReminderFailureTest {
    @Test
    void repositoryFailureIsPropagatedBeforeAnyNotification()
            throws Exception {
        SubscriptionRepository brokenRepository = () -> {
            throw new IOException("Cannot read subscriptions");
        };
        RecordingExpiryNotifier notifier =
                new RecordingExpiryNotifier();
        Clock clock = Clock.fixed(
                Instant.parse("2026-11-16T00:00:00Z"),
                ZoneOffset.UTC);

        var service = new ExpiryReminderService(
                brokenRepository, notifier, clock);

        assertThrows(IOException.class,
                service::notifyExpiredSubscriptions);
        assertTrue(notifier.notified().isEmpty());
    }
}
```

Because the repository reads the full list before returning, a read failure occurs before the loop starts and sends zero notifications. If the repository streamed rows incrementally, that guarantee would differ; define failure contracts to match the actual implementation.

## 8. Step 5 — Move Filesystem Logic Into Dedicated Adapters

Service unit tests need no real files. Still, we must verify the CSV and outbox adapters so they read and write the right formats.

### CSV Reading Adapter

**`CsvSubscriptionRepository.java`**

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.LocalDate;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class CsvSubscriptionRepository
        implements SubscriptionRepository {
    private final Path inputFile;

    public CsvSubscriptionRepository(Path inputFile) {
        this.inputFile = Objects.requireNonNull(inputFile);
    }

    @Override
    public List<Subscription> findAll() throws IOException {
        List<String> lines = Files.readAllLines(
                inputFile, StandardCharsets.UTF_8);
        if (lines.isEmpty()) {
            return List.of();
        }

        List<Subscription> result = new ArrayList<>();
        for (int index = 1; index < lines.size(); index++) {
            String line = lines.get(index);
            if (line.isBlank()) {
                continue;
            }

            String[] fields = line.split(",", -1);
            if (fields.length != 3) {
                throw new IOException(
                        "Invalid CSV row at line " + (index + 1));
            }

            try {
                result.add(new Subscription(
                        fields[0],
                        fields[1],
                        LocalDate.parse(fields[2])));
            } catch (IllegalArgumentException exception) {
                throw new IOException(
                        "Invalid subscription at line " + (index + 1),
                        exception);
            }
        }
        return List.copyOf(result);
    }
}
```

The adapter owns `Path`, UTF-8 encoding, date parsing, and line-numbered error messages. The service stays unaware of how CSV is serialized.

This remains a simplified CSV parser: `split(",")` does not handle commas inside quoted fields, escaped quotes, or embedded newlines. If real data needs those features, adopt a proper CSV library and test the adapter against the committed format.

### Outbox File-Writing Adapter

**`FileExpiryNotifier.java`**

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Objects;

public final class FileExpiryNotifier implements ExpiryNotifier {
    private final Path outboxFile;

    public FileExpiryNotifier(Path outboxFile) {
        this.outboxFile = Objects.requireNonNull(outboxFile);
    }

    @Override
    public void notifyExpired(Subscription subscription)
            throws IOException {
        String line = subscription.id() + ","
                + subscription.email() + ",EXPIRED"
                + System.lineSeparator();

        Files.writeString(
                outboxFile,
                line,
                StandardCharsets.UTF_8,
                StandardOpenOption.CREATE,
                StandardOpenOption.APPEND);
    }
}
```

This is an illustrative adapter. Appending to a file does not provide exactly-once guarantees across process crashes, parallel runs, or retries. For a production notification outbox, design idempotency IDs, synchronized writes, locking/transactions, and an appropriate delivery worker.

## 9. Step 6 — Integration Tests With a Temporary Directory

JUnit 5 provides `@TempDir` to create isolated directories per test. Each test uses separate input and outbox files, avoiding dependencies on host data.

**`FileAdaptersIntegrationTest.java`**

```java
import static org.junit.jupiter.api.Assertions.*;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class FileAdaptersIntegrationTest {
    @TempDir
    Path tempDir;

    @Test
    void readsCsvAndAppendsOnlyExpiredSubscriptions()
            throws Exception {
        Path input = tempDir.resolve("subscriptions.csv");
        Path outbox = tempDir.resolve("outbox.txt");

        Files.writeString(
                input,
                """
                id,email,expiresOn
                SUB-101,linh@example.test,2026-11-15
                SUB-102,nam@example.test,2026-11-16
                SUB-103,mai@example.test,2026-11-20
                """,
                StandardCharsets.UTF_8);

        Clock clock = Clock.fixed(
                Instant.parse("2026-11-16T00:00:00Z"),
                ZoneOffset.UTC);
        var repository = new CsvSubscriptionRepository(input);
        var notifier = new FileExpiryNotifier(outbox);
        var service = new ExpiryReminderService(
                repository, notifier, clock);

        assertEquals(1, service.notifyExpiredSubscriptions());

        String output = Files.readString(
                outbox, StandardCharsets.UTF_8);
        assertEquals(
                "SUB-101,linh@example.test,EXPIRED"
                        + System.lineSeparator(),
                output);
    }

    @Test
    void invalidCsvRowReportsItsLineNumber() throws Exception {
        Path input = tempDir.resolve("invalid.csv");
        Files.writeString(
                input,
                "id,email,expiresOn\n"
                        + "SUB-101,linh@example.test,not-a-date\n",
                StandardCharsets.UTF_8);

        var repository = new CsvSubscriptionRepository(input);

        java.io.IOException exception = assertThrows(
                java.io.IOException.class,
                repository::findAll);
        assertTrue(exception.getMessage().contains("line 2"));
    }
}
```

This integration test touches the real filesystem, yet **only inside a JUnit-managed temporary directory**. It verifies CSV reading and outbox appending. Unit tests remain where most logic is tested because they run fast with minimal dependencies.

### Running Tests in a Project

If a project configures Gradle with JUnit Jupiter, the typical command is:

```shell
./gradlew test
```

This assumes a project with a `test` task and matching JUnit 5 dependencies. This exercise does not modify build files; if your project uses Maven or a different test setup, run the corresponding command and dependencies.

## 10. Step-by-Step Practice Tasks

Complete each task in order. Avoid copying the full solution immediately; try doing it yourself first and compare against the examples above.

### Task A — Find Nondeterministic Sources

Read `LegacyExpiryReminder` and list:

- Where system time is read.
- Where files are read.
- Where files are written.
- Which business rules are mixed with I/O.
- Which conditions are hard to test reliably.

**Expected deliverable:** a list of at least three external dependencies and a description of the expiry rule.

### Task B — Inject `Clock`

1. Add a `Clock` field to the service.
2. Receive the clock through the constructor.
3. Replace `LocalDate.now()` with `LocalDate.now(clock)`.
4. Select an explicit timezone at the composition root.
5. Write tests for yesterday, today, and tomorrow.

**Expected deliverable:** tests independent of the real date with zero `sleep` calls.

### Task C — Extract Repository and Notifier

1. Create `SubscriptionRepository`.
2. Create `ExpiryNotifier`.
3. Move the selection decision into the service.
4. Write in-memory fakes.
5. Verify the service knows nothing about `Path`, `Files`, or CSV format.

**Expected deliverable:** unit tests requiring neither files nor network calls.

### Task D — Implement Real Adapters

1. Create `CsvSubscriptionRepository`.
2. Create `FileExpiryNotifier`.
3. Specify UTF-8 explicitly.
4. Handle malformed rows with line-numbered errors.
5. Write integration tests using `@TempDir`.

**Expected deliverable:** adapters verified independently without touching production files.

### Task E — Check Failure Modes and Limits

Answer and write tests where appropriate:

- What happens if the input file does not exist?
- What happens if the file has only a header row?
- What happens if an expiry date fails to parse?
- What does the service report if the notifier fails after writing one notification?
- If the job runs twice, can it emit duplicates?
- If two instances run concurrently, can the outbox receive duplicate lines?
- How do results change when the business date differs from the UTC date?

**Expected deliverable:** a clear distinction between errors handled by the service, errors propagated by adapters, and risks needing operational design.

## 11. Behavior Verification Table

With a fixed clock at `2026-11-16` UTC:

| Input / Scenario | Expected Outcome | Evidence |
| --- | --- | --- |
| Expired `2026-11-15` | Reminded | Unit test. |
| Expires `2026-11-16` | Not reminded | Boundary test. |
| Expires `2026-11-17` | Not reminded | Unit test. |
| Empty list | Returns `0`, writes nothing | Unit test. |
| Repository throws `IOException` | Error propagated, nothing sent | Failure test. |
| Outbox unwritable | Error propagated | Adapter/integration test. |
| Malformed CSV | Reports error with line number | Repository test. |
| Service runs twice | Under current design, may write duplicates | Idempotency test/assessment. |

The last two rows show that **isolating dependencies does not automatically solve all problems**. It makes behavior testable so the team can uncover and design around remaining issues.

## 12. Common Design Mistakes When Isolating Dependencies

### Calling `LocalDate.now()` in Multiple Places

If each class reads the clock independently, an operation spanning midnight can use two different dates. Capture the timestamp from a single injected clock and pass it consistently through the use case.

### Using System Clocks in Tests

Tests calling `Clock.systemDefaultZone()` still depend on the host machine. Unit tests need `Clock.fixed` or a controllable clock. Only production uses the system clock via the composition root.

### Using `Thread.sleep()` to Wait for Time

Sleeping slows tests down and cannot guarantee exact timing under schedulers, timezones, or machine load. Use a fixed clock and test logic directly.

### Mocking Everything

Mocking `LocalDate`, `Files`, individual helpers, and small objects couples tests tightly to implementation details. `Clock` is a built-in abstraction; repository and notifier are meaningful I/O boundaries. Introduce seams only where side effects need control.

### Pointless Interfaces

Creating `IStringFormatter`, `IListFactory`, or interfaces for pure functions that never vary just clutters code. Extract dependencies that are nondeterministic, perform I/O, or must be substituted in tests.

### Letting `Path` Leak Into Domain Services

If a business service accepts `Path`, it still knows about the filesystem. Keep `Path` in the adapter; domain/application services accept domain types and port contracts.

### Swallowing I/O Errors

Never catch `IOException` and return an empty list or pretend notifications succeeded. Doing so disguises operational failures as normal outcomes. If retries or fallbacks are needed, define and test them explicitly.

### Assuming File Writes Are Exactly-Once

Appending to a file does not guarantee each notification appears only once. A process can crash after writing before updating state, and a rerun will append again. Production requires idempotency or a stateful outbox.

### Forgetting Charsets and Timezones

Default charsets and timezones vary across local machines, CI, and production. Specify UTF-8 and timezones explicitly per contract.

## 13. Extension: Isolating Network I/O With the Same Principle

If the service must call HTTP to check subscription status, keep HTTP client setup out of date logic. Define a semantic port:

```java
interface SubscriptionStatusProvider {
    SubscriptionStatus findStatus(String subscriptionId);
}
```

The service uses `SubscriptionStatusProvider`; the HTTP adapter handles:

- URLs, headers, and authentication.
- Timeouts, retries, and HTTP status mapping.
- Response parsing and invalid schema handling.
- Appropriate logging/metrics without leaking secrets.

Unit tests use a fake provider to test business decisions; the adapter uses contract/integration tests against a stub server or suitable test environment. Avoid mocking low-level HTTP clients inside every business test when you only need to verify service decisions.

### Timeouts and Retries Are Also Part of the Contract

Extracting an interface does not automatically decide:

- How long is the timeout?
- Which failures are retryable?
- Can retries cause duplicate notifications or transactions?
- What are the retry limits and backoff?
- Does the caller receive an exception, an error result, or a pending state?

These decisions must be specified and tested in the appropriate adapter or use case. A fake that always succeeds cannot prove an HTTP adapter handles timeouts properly.

## 14. Evaluating Results After Refactoring

Before considering the exercise complete, compare:

| Criterion | Before Refactor | After Refactor |
| --- | --- | --- |
| Time control | Calls `LocalDate.now()` directly. | Receives `Clock` via constructor. |
| Unit tests | Needs real files and system date. | Uses fixed clock and fakes. |
| Data reading | Service knows `Path` and CSV. | Repository adapter owns filesystem/CSV. |
| Sending notifications | Service calls `Files.writeString`. | Notifier adapter owns side effect. |
| Adapter tests | Hard to separate logic from I/O. | `@TempDir` verifies real adapters. |
| Error handling | Exceptions mixed into business loop. | I/O contract explicitly declares `IOException`. |
| Remaining risks | Nondeterministic date, tight I/O coupling. | Still needs idempotency, partial side-effect handling, and full CSV parsing. |

A good refactor does not eliminate all risk. It makes **boundaries, assumptions, and behavior visible and verifiable**.

## 15. Exercise Completion Criteria

Check yourself against these criteria:

- [ ] No direct `LocalDate.now()` calls inside the business service.
- [ ] Service receives `Clock` via constructor and timezone is configured deliberately.
- [ ] Service does not directly use `Path`, `Files`, or CSV formatting.
- [ ] Repository and notifier have small, clearly defined interfaces/contracts.
- [ ] Unit tests use a fixed clock and fakes, independent of machine date.
- [ ] Tests cover before, on, and after expiry date.
- [ ] Tests cover invalid inputs and repository errors per contract.
- [ ] File adapters are tested with `@TempDir`.
- [ ] Encoding and error handling are explicitly specified.
- [ ] Partial side effects and duplicate-send risks are identified.
- [ ] No `Thread.sleep()` or static clock mocking used to control dates.
- [ ] Every abstraction introduced serves a clear testing or architectural boundary.

## 16. Self-Check Questions

**Question 1.** Why does calling `LocalDate.now()` directly inside a service make unit tests unstable?

*Hint:* Results depend on the machine's real date and timezone, which can change across runs or across midnight. Injecting `Clock` lets tests freeze the instant.

**Question 2.** What does `Clock.fixed` solve, and what does it not solve?

*Hint:* It controls the time source in tests; it does not verify that production timezone configuration is right or that real host clocks are accurate.

**Question 3.** Why shouldn't `ExpiryReminderService` accept a `Path`?

*Hint:* `Path` is a filesystem detail. The service needs a list of subscriptions and a way to notify; repository and notifier adapters handle I/O.

**Question 4.** Do unit tests with a fake notifier prove the outbox writes valid UTF-8?

*Hint:* No. Fakes only verify the service invokes the notifier; integration tests on `FileExpiryNotifier` against a temporary filesystem are required.

**Question 5.** If the notifier writes one message and throws an error on the next, what can happen?

*Hint:* Partial side effects already occurred even though the service failed. Understand partial completion and consider idempotency, delivery-state tracking, or a transactional outbox.

**Question 6.** Why is `Thread.sleep()` a poor way to test expiry logic?

*Hint:* Tests become slow, depend on OS scheduling, and can still cross boundaries unpredictably. Fixed clocks deliver deterministic results immediately.

**Question 7.** Should we create an interface for every method to make testing easier?

*Hint:* No. Create seams at boundaries with nondeterministic dependencies or side effects; pure logic can usually be tested directly.

**Question 8.** If business dates follow the customer's timezone, is injecting `Clock.systemUTC()` sufficient?

*Hint:* Not necessarily. The contract must define which timezone determines the date; per-tenant or per-customer clocks/zones and tests spanning midnight may be required.

## Key Takeaways

- **Time and I/O are nondeterministic dependencies** whenever a service reads the system clock or calls infrastructure directly.
- **Injecting `Clock`** controls timestamps and timezones in tests; use fixed clocks instead of `sleep`.
- **Extracting repositories/notifiers into narrow ports** lets unit tests focus on business rules while adapters are tested separately.
- **Fakes and integration tests serve distinct roles:** fakes verify service decisions; `@TempDir` verifies real filesystem adapters.
- **Never hide I/O errors or assume exactly-once file writes.** Partial side effects, retries, and idempotency need their own contracts.
- **Introduce abstractions purposefully.** The aim is making logic verifiable and changeable, not multiplying interfaces.

**Question to ask whenever a test is hard to reproduce:** "Which uncontrolled time source, environment factor, or side effect does this outcome depend on, and can I isolate that dependency behind a narrow boundary for independent testing?"
