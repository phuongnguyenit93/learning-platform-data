# Encapsulating File Operations, Environment Variables, and System Configuration

## Learning Objectives

In Java unit testing, a class may contain very simple business logic yet remain hard to test because it directly calls `Files.writeString(...)`, `System.getenv(...)`, or `System.getProperty(...)`. These APIs depend on the machine running the test, file permissions, working directory, CI setup, and process-wide shared state. If a test has to alter environment variables or write files to a fixed path on a real machine, failures no longer isolate the logic under test.

In the **External Dependencies** chapter of the test double and Mockito practice module, this lesson teaches you to:

- Recognize calls to the **filesystem**, **environment variables**, and **JVM system properties** as boundaries to control.
- Use **interfaces/ports** to separate business decisions from reading configuration and reading/writing files.
- Write **real adapters** using `java.nio.file.Files`, `System.getenv`, and `System.getProperty`, without calling them directly inside the SUT.
- Write JUnit 5 + Mockito unit tests with `@Mock`, `when(...)`, `verify(...)`, and `ArgumentCaptor` without writing real files.
- Use **stateful fakes** to test write-then-read file workflows without touching disk.
- Use `@TempDir` to test the **real NIO adapter** inside an isolated temporary directory.
- Prevent global configuration leaks across tests, distinguish unit test and integration test boundaries, and consider path safety.

## 1. Why Does Calling External APIs Directly Make Tests Unreliable?

Consider this seemingly reasonable code:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

final class DirectReportExporter {
    Path export(String reportId, String content) throws IOException {
        String outputDir = System.getenv("REPORT_OUTPUT_DIR");
        if (outputDir == null) {
            outputDir = System.getProperty("report.output.dir");
        }
        Path destination = Path.of(outputDir, reportId + ".txt");
        Files.writeString(destination, content, StandardCharsets.UTF_8);
        return destination;
    }
}
```

This example intentionally **lacks full validation/error handling** to highlight the design problems:

- Tests pass on machine A where `REPORT_OUTPUT_DIR` is set, and fail on machine B where constructing `Path` blows up.
- If the target directory does not exist or lacks write permissions, tests fail due to **infrastructure** rather than business decisions.
- If a test calls `System.setProperty` to supply configuration, it mutates **JVM global state**, potentially affecting other tests.
- If `reportId` contains `../` or path separators, the output path can escape the intended directory.
- To check what `content` was written where, the test must inspect real files or depend on filesystem details.

**The goal is not to mock `Path`, `Files`, or every JDK API.** We merely place a thin boundary around side effects, while configuration selection, `reportId` validation, and filename construction continue running for real inside the SUT.

## 2. Distinguishing the Three Dependency Sources

| Dependency Source | Common Java APIs | Risk in Unit Tests | Abstractable Boundary |
|---|---|---|---|
| Filesystem | `Files.readString`, `Files.writeString`, `Files.createDirectories` | I/O, permissions, leftover files, platform differences | `TextStore` |
| Process environment variables | `System.getenv("REPORT_OUTPUT_DIR")` | Differs across CI/machines; hard to reset cleanly from Java | `SettingsSource.environment(...)` |
| JVM system properties | `System.getProperty("report.output.dir")` | Global state; parallel tests can interfere with one another | `SettingsSource.property(...)` |

**Environment variables** and **system properties** are not the same. Environment variables are usually inherited by the process from the OS at launch; system properties are a key-value map inside the JVM, passed via `-D...` or changed via `System.setProperty`. Code may define a precedence order between the two sources, yet that must be an **explicit rule** protected by tests.

## 3. Designing Ports: The SUT Depends on Contracts, Not the System

Let us build a report export service with this contract:

1. `reportId` contains only ASCII letters, digits, `_`, or `-`; it must not contain `/`, `\\`, or directory traversal sequences.
2. Report content must not be `null`.
3. The output directory comes from the `REPORT_OUTPUT_DIR` environment variable if it has a non-blank value.
4. Otherwise, fall back to system property `report.output.dir`.
5. If neither is present, fail **before writing any file**.
6. Build `<directory>/<reportId>.txt`, pass the content to the file-writing port, and return the chosen path.

### 3.1. Two Thin Interfaces

```java
import java.io.IOException;
import java.nio.file.Path;
import java.util.Optional;

interface SettingsSource {
    Optional<String> environment(String key);
    Optional<String> property(String key);
}

interface TextStore {
    String readUtf8(Path path) throws IOException;
    void writeUtf8(Path path, String text) throws IOException;
}
```

`SettingsSource` only returns configuration values; `TextStore` only performs I/O. Neither interface contains report naming rules. As a result, business logic can be tested with **mocks/fakes**, while the real adapters are tested separately.

### 3.2. Real Service with Constructor Injection

```java
import java.io.IOException;
import java.nio.file.Path;
import java.util.Objects;
import java.util.Optional;

final class ReportService {
    private final SettingsSource settings;
    private final TextStore files;

    ReportService(SettingsSource settings, TextStore files) {
        this.settings = Objects.requireNonNull(settings);
        this.files = Objects.requireNonNull(files);
    }

    Path export(String reportId, String content) throws IOException {
        if (content == null) {
            throw new IllegalArgumentException("Report content is required");
        }
        Path destination = destinationFor(reportId);
        files.writeUtf8(destination, content);
        return destination;
    }

    String preview(String reportId) throws IOException {
        return files.readUtf8(destinationFor(reportId));
    }

    private Path destinationFor(String reportId) {
        if (reportId == null || !reportId.matches("[A-Za-z0-9_-]+")) {
            throw new IllegalArgumentException("Invalid report ID");
        }

        Optional<String> envDir = settings.environment("REPORT_OUTPUT_DIR")
            .filter(value -> !value.isBlank());

        String root = envDir.or(
                () -> settings.property("report.output.dir")
                    .filter(value -> !value.isBlank()))
            .orElseThrow(
                () -> new IllegalStateException(
                    "Report output directory is missing"));

        return Path.of(root).resolve(reportId + ".txt").normalize();
    }
}
```

**Points to read carefully:**

- `ReportService` is the **real SUT**, not a Mockito mock.
- `Optional.or(() -> ...)` invokes the fallback supplier **only when the environment `Optional` is empty**. Therefore, the property is never queried when the environment variable is valid.
- `Path.of(...).resolve(...).normalize()` builds a path for the running Java platform. `normalize()` collapses `.`/`..` segments syntactically; it **does not** open files or check real symlinks.
- `reportId.matches(...)` strips path separators to reduce the risk of unintended filenames. In production, you must also consider the source and trustworthiness of the **configured directory itself**.
- If `files.writeUtf8(...)` throws `IOException`, the service **propagates the error** to the caller; it must never treat the export as successful.

```mermaid
flowchart LR
    T["JUnit 5 test"] --> S["Real ReportService"]
    S --> C["SettingsSource port"]
    S --> F["TextStore port"]
    C --> M["Mockito mock or Map fake"]
    F --> N["Mockito mock or in-memory fake"]
    F -. "Production wiring" .-> D["NioTextStore: Files API"]
    C -. "Production wiring" .-> E["JvmSettingsSource: System API"]
```

In service tests, we swap the **ports**. In the real application, wiring the adapters is strictly an application startup decision; no logic inside `ReportService` needs to change.

## 4. Real Adapter for Environment Variables and System Properties

A small adapter groups both JVM APIs in one place:

```java
import java.util.Optional;

final class JvmSettingsSource implements SettingsSource {
    @Override
    public Optional<String> environment(String key) {
        return Optional.ofNullable(System.getenv(key));
    }

    @Override
    public Optional<String> property(String key) {
        return Optional.ofNullable(System.getProperty(key));
    }
}
```

This adapter does not implement precedence logic; that lives in `ReportService`, so unit tests can test the precedence policy independently.

**Do not** reach for `Mockito.mockStatic(System.class)` as a first reflex to replace `System.getenv`. Mocking core JVM classes can be restricted or behave unpredictably; even when it works, tests remain tightly bound to how the SUT invokes global APIs directly. Injecting `SettingsSource` is usually simpler and clearer.

## 5. Real File Adapter: Java NIO, Zero Business Logic

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

final class NioTextStore implements TextStore {
    @Override
    public String readUtf8(Path path) throws IOException {
        return Files.readString(path, StandardCharsets.UTF_8);
    }

    @Override
    public void writeUtf8(Path path, String text) throws IOException {
        Path parent = path.getParent();
        if (parent != null) {
            Files.createDirectories(parent);
        }
        Files.writeString(path, text, StandardCharsets.UTF_8);
    }
}
```

In Java NIO, this `Files.writeString(path, text, charset)` overload creates the file if absent and overwrites existing contents by default; it **does not guarantee atomic writes or fsync**. If business rules require crash-safe non-partial updates, design temporary file writes, move/replace, and verify real filesystem guarantees.

`NioTextStore` never decides which directory to write to, never reads environment variables, and never constructs IDs. It strictly implements the I/O contract, keeping **unit tests free of I/O** while leaving a clean class to test with `@TempDir`.

## 6. Unit Tests with `@Mock`: Environment Variable Precedence

Here is a complete test using JUnit 5 and Mockito:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.io.IOException;
import java.nio.file.Path;
import java.util.Optional;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class ReportServiceTest {
    @Mock SettingsSource settings;
    @Mock TextStore files;

    private ReportService service;

    @BeforeEach
    void setUp() {
        service = new ReportService(settings, files);
    }

    @Test
    void prefersEnvironmentDirectoryWithoutReadingProperty()
            throws IOException {
        // Given
        when(settings.environment("REPORT_OUTPUT_DIR"))
            .thenReturn(Optional.of("sandbox/reports"));
        Path expected = Path.of(
            "sandbox", "reports", "RPT_42.txt"
        ).normalize();

        // When
        Path actual = service.export("RPT_42", "Doanh thu: 42");

        // Then
        assertEquals(expected, actual);
        verify(files).writeUtf8(expected, "Doanh thu: 42");
        verify(settings).environment("REPORT_OUTPUT_DIR");
        verify(settings, never()).property("report.output.dir");
    }
}
```

This test **creates no file** at `sandbox/reports/RPT_42.txt` on disk. `files` is a Mockito mock; `writeUtf8` is merely recorded for `verify`.

Notice the test does not stub `settings.property(...)` because the valid env path does not use that source. Pre-stubbing in `@BeforeEach` triggers `UnnecessaryStubbingException` under `STRICT_STUBS`; therefore, place stubbing in the exact tests that need it.

### Why Is `verify` Appropriate Here?

Selecting **the file path and content to write** is the observable contract at the `TextStore` boundary. `verify(files).writeUtf8(expected, "...")` tests exactly that. Conversely, tests need not verify that the service called internal filename-building helpers in a particular order.

## 7. Testing Fallbacks, Missing Configuration, and Invalid Input

The following tests can be added **inside the same `ReportServiceTest`** from Section 6. They reuse the existing `settings`, `files`, and `service` fields, so each snippet is a test method rather than a standalone Java class.

### 7.1. Missing Environment Variable: Fall Back to System Property

```java
@Test
void fallsBackToSystemProperty() throws IOException {
    when(settings.environment("REPORT_OUTPUT_DIR"))
        .thenReturn(Optional.empty());
    when(settings.property("report.output.dir"))
        .thenReturn(Optional.of("backup/reports"));

    Path result = service.export("MAY", "Bản nháp");

    Path expected = Path.of(
        "backup", "reports", "MAY.txt"
    ).normalize();
    assertEquals(expected, result);
    verify(files).writeUtf8(expected, "Bản nháp");
}
```

If the environment returns `Optional.of("   ")`, `filter(value -> !value.isBlank())` still discards it and falls back to the property. Add a test for that when policy treats whitespace-only strings as missing configuration.

### 7.2. Missing Configuration: Fail Before Writing

```java
@Test
void rejectsMissingOutputDirectoryWithoutWriting() {
    when(settings.environment("REPORT_OUTPUT_DIR"))
        .thenReturn(Optional.empty());
    when(settings.property("report.output.dir"))
        .thenReturn(Optional.empty());

    IllegalStateException error = assertThrows(
        IllegalStateException.class,
        () -> service.export("MAY", "Report")
    );

    assertEquals(
        "Report output directory is missing",
        error.getMessage()
    );
    verifyNoInteractions(files);
}
```

**Explanation:** the test requires the service not to call the file-writing port when no destination is known. `verifyNoInteractions(files)` expresses that intent better than checking only the exception.

### 7.3. Unsafe `reportId`: Stop Before Reading Configuration

```java
@Test
void rejectsPathTraversalStyleReportId() {
    assertThrows(
        IllegalArgumentException.class,
        () -> service.export("../secret", "Report")
    );
    verifyNoInteractions(settings, files);
}
```

This is an **explicit naming rule**, not a claim that the system is immune to every path traversal vector. When paths come from external inputs, you must also consider symbolic links, untrusted root directories, permissions, and time-of-check-to-time-of-use races.

### 7.4. `null` Content: Zero Side Effects

```java
@Test
void rejectsNullContentBeforeReadingSettings() {
    assertThrows(
        IllegalArgumentException.class,
        () -> service.export("MAY", null)
    );
    verifyNoInteractions(settings, files);
}
```

The strength of these tests is **requiring zero real environment state**. They inject the exact values needed via mocks and verify every business branch.

## 8. `ArgumentCaptor`: Inspecting Paths Built Inside the SUT

Sometimes a filename or path is built across several steps and we want to inspect the exact argument passed to the port. A captor fits data **newly constructed by the SUT**.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.io.IOException;
import java.nio.file.Path;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Captor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class ReportPathCaptorTest {
    @Mock SettingsSource settings;
    @Mock TextStore files;
    @Captor ArgumentCaptor<Path> targetCaptor;

    @Test
    void capturesFileDestination() throws IOException {
        when(settings.environment("REPORT_OUTPUT_DIR"))
            .thenReturn(Optional.of("reports"));

        ReportService service = new ReportService(settings, files);
        service.export("Q4_2026", "Tổng hợp");

        verify(files).writeUtf8(
            targetCaptor.capture(),
            eq("Tổng hợp")
        );

        assertEquals(
            Path.of("reports", "Q4_2026.txt"),
            targetCaptor.getValue()
        );
    }
}
```

`targetCaptor.capture()` is a Mockito argument matcher. When one argument in `verify` uses a matcher, the remaining arguments must also use matchers, such as `eq("Tổng hợp")`. When a clear `expected` path already exists, `verify(files).writeUtf8(expected, "Tổng hợp")` is even shorter; using a captor is not mandatory in every test.

**The captor sees only the parameter received by the mock.** It does not prove the file actually exists or that data was flushed to disk.

## 9. I/O Error Paths: Mock `IOException` Instead of Breaking Real File Permissions

A unit test can verify how the service reacts when the file-writing dependency fails, without making a real directory read-only:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.io.IOException;
import java.nio.file.Path;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class ReportServiceIOExceptionTest {
    @Mock SettingsSource settings;
    @Mock TextStore files;

    @Test
    void propagatesWriteFailure() throws IOException {
        when(settings.environment("REPORT_OUTPUT_DIR"))
            .thenReturn(Optional.of("out"));
        Path destination = Path.of("out", "R1.txt");
        doThrow(new IOException("disk unavailable"))
            .when(files).writeUtf8(eq(destination), eq("payload"));

        ReportService service = new ReportService(settings, files);
        IOException error = assertThrows(
            IOException.class,
            () -> service.export("R1", "payload")
        );

        assertEquals("disk unavailable", error.getMessage());
        verify(files).writeUtf8(destination, "payload");
    }
}
```

`TextStore.writeUtf8` is a `void` method, so `doThrow(...).when(files).writeUtf8(...)` fits. `IOException` is allowed because the interface declares `throws IOException`; never stub a checked exception incompatible with the method signature.

Here we verify the SUT's **error propagation policy**. Knowing how the NIO adapter behaves on a full disk, permission denial, or special filesystems requires testing against a real I/O environment.

## 10. Stateful Fakes: Testing Write-Then-Read Flows Without Disk

On a Mockito mock, `files.writeUtf8(...)` stores nothing by default. When you need to test a **write-then-read** sequence and observe contents, use an in-memory fake.

```java
import java.io.IOException;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.util.HashMap;
import java.util.Map;

final class InMemoryTextStore implements TextStore {
    private final Map<Path, String> contents = new HashMap<>();

    @Override
    public void writeUtf8(Path path, String text) {
        contents.put(path.normalize(), text);
    }

    @Override
    public String readUtf8(Path path) throws IOException {
        String value = contents.get(path.normalize());
        if (value == null) {
            throw new NoSuchFileException(path.toString());
        }
        return value;
    }

    int fileCount() {
        return contents.size();
    }
}
```

This fake simulates only **file contents and overwrite behavior** within a single process; it does not simulate permissions, encoding errors, directories, file locks, or crashes. For testing that the right data is written, it is simpler and easier to reason about than a real filesystem.

Add a fake for configuration:

```java
import java.util.Map;
import java.util.Optional;

final class MapSettingsSource implements SettingsSource {
    private final Map<String, String> env;
    private final Map<String, String> properties;

    MapSettingsSource(
            Map<String, String> env,
            Map<String, String> properties) {
        this.env = Map.copyOf(env);
        this.properties = Map.copyOf(properties);
    }

    @Override
    public Optional<String> environment(String key) {
        return Optional.ofNullable(env.get(key));
    }

    @Override
    public Optional<String> property(String key) {
        return Optional.ofNullable(properties.get(key));
    }
}
```

Unit test using both fakes:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.io.IOException;
import java.nio.file.Path;
import java.util.Map;
import org.junit.jupiter.api.Test;

class ReportServiceWithFakesTest {
    @Test
    void writesAndReadsSamePathWithoutRealFile() throws IOException {
        MapSettingsSource settings = new MapSettingsSource(
            Map.of("REPORT_OUTPUT_DIR", "virtual-reports"),
            Map.of("report.output.dir", "unused-fallback")
        );
        InMemoryTextStore files = new InMemoryTextStore();
        ReportService service = new ReportService(settings, files);

        Path first = service.export("MAY", "Lần đầu");
        assertEquals(
            Path.of("virtual-reports", "MAY.txt"),
            first
        );
        assertEquals("Lần đầu", service.preview("MAY"));

        Path second = service.export("MAY", "Đã cập nhật");
        assertEquals(first, second);
        assertEquals("Đã cập nhật", files.readUtf8(first));
        assertEquals(1, files.fileCount());
    }
}
```

This test protects the **overwrite by same report name** contract. The fake keeps state across both `export` calls, making `fileCount() == 1` meaningful. Conversely, if the business requirement were **do not overwrite**, both `NioTextStore` and the fake would need to adopt the new contract, such as using `CREATE_NEW`.

## 11. Testing the Real NIO Adapter with JUnit 5 `@TempDir`

Never use mocks to prove an adapter reads and writes real files properly. A dedicated adapter test can use a JUnit-managed temporary directory:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class NioTextStoreTest {
    @TempDir Path tempDir;

    @Test
    void writesAndReadsUtf8InIsolatedDirectory() throws IOException {
        NioTextStore store = new NioTextStore();
        Path destination = tempDir.resolve(
            Path.of("nested", "monthly.txt")
        );

        store.writeUtf8(destination, "Báo cáo tháng Năm");

        assertTrue(Files.exists(destination));
        assertEquals(
            "Báo cáo tháng Năm",
            Files.readString(destination, StandardCharsets.UTF_8)
        );
        assertEquals(
            "Báo cáo tháng Năm",
            store.readUtf8(destination)
        );

        // Overwrite rule of the adapter.
        store.writeUtf8(destination, "Nội dung mới");
        assertEquals("Nội dung mới", store.readUtf8(destination));
    }
}
```

`@TempDir` supplies a temporary directory managed by the JUnit lifecycle. Tests need no hardcoded paths like `C:\\temp` or `/tmp/my-app`, and need not assume the project directory is writable. When using `@TempDir`, JUnit handles cleanup according to the annotation/version's cleanup policy.

**Scope of evidence:** this test proves the adapter works with NIO on the test filesystem; it does not prove a production container volume is writable, has enough disk space, or offers the same atomic-move guarantees.

### When to Use Mocks, Fakes, or `@TempDir`?

| Goal | Good Choice | Evidence Obtained |
|---|---|---|
| Service picks directory in priority order | Mockito `@Mock SettingsSource` | Env > property rule |
| Service calls write with right path/content | `@Mock TextStore`, `verify` or `ArgumentCaptor` | Interaction at boundary |
| Write then read multiple times, inspect state | `InMemoryTextStore` fake | In-memory behavior across calls |
| `Files.writeString` writes UTF-8 and creates directories | Real adapter + `@TempDir` | Real I/O inside test sandbox |
| Production permissions/volumes/containers | Integration/system tests in target environment | Real behavior of deployment infrastructure |

## 12. Do Not Mutate Global Environment Variables or JVM Properties Just to Run Unit Tests

### 12.1. Avoid Manipulating Environment Variables Directly

Java provides no standard, simple, reliable API to mutate the map returned by `System.getenv()` process-wide. Reflection hacks or replacing internal JVM maps depend on Java version, module access flags, and test runner setups; they can break in CI.

Instead:

```java
SettingsSource settings = new MapSettingsSource(
    Map.of("REPORT_OUTPUT_DIR", "virtual-reports"),
    Map.of()
);
```

Here configuration inputs are **passed directly into the test double**. No OS or process environment tampering required.

### 12.2. `System.setProperty` Can Pollute Other Tests

System properties are shared state inside the JVM. Example:

```java
System.setProperty("report.output.dir", "tmp-for-one-test");
```

If not restored, later tests receive stale configuration. Even restoring in `finally` **does not guarantee complete isolation** under parallel tests, because another thread may read the temporary value while it is modified.

When you genuinely need to test `JvmSettingsSource` reading a system property, `try/finally` reduces leakage in sequential tests:

```java
String key = "report.output.dir";
String previous = System.getProperty(key);
try {
    System.setProperty(key, "sandbox");
    assertEquals(
        Optional.of("sandbox"),
        new JvmSettingsSource().property(key)
    );
} finally {
    if (previous == null) {
        System.clearProperty(key);
    } else {
        System.setProperty(key, previous);
    }
}
```

This snippet illustrates cleanup inside a test method with appropriate imports/fixtures; it is **not** advice to mutate properties in every unit test. Under parallel execution, isolate environment-testing suites or run such tests sequentially per policy, rather than trying to fix it with `reset(mock)`.

### 12.3. Config from Spring, Docker, or CI Still Needs Testing at Another Layer

If the application uses Spring `@ConfigurationProperties`, Docker secrets, or Kubernetes environment variables, unit tests with `MapSettingsSource` **do not prove real config was bound/injected**. Test adapters or configuration wiring using integration tests in an appropriate environment. Separating the two types of evidence prevents tests from becoming both slow and tied to external state.

## 13. Safety and Durability Limits to Understand

Encapsulating I/O does not automatically make an application safe or durable. Several issues lie outside the scope of these unit tests:

| Concern | What Unit Tests with Mocks/Fakes Protect | Additional Verification or Design Needed |
|---|---|---|
| Path traversal | Validation of `reportId` and paths passed to the port | Trusted root, symlinks, canonical paths, permissions |
| File locked by another process | How SUT reacts to stubbed `IOException` | OS/filesystem integration tests |
| Disk full or permission denied | SUT error-handling policy | Adapter behavior in restricted environments |
| Partial write on crash | Not proven by mocking `Files.writeString` | Atomic replace, fsync, and durability |
| Concurrent writes to same filename | Sequential fakes are insufficient | Locking, unique naming, or atomic semantics |
| Misconfigured deployment settings | SUT fallback branches | Profile, env, secret, and real wiring tests |
| Data loss when using a fake | Fakes store only in memory | Real persistence and backup/recovery |

An example of **path traversal risk**: without `reportId` validation, a string like `"../another-file"` can make `resolve` step outside the root directory after `normalize`. Calling `normalize()` **does not automatically block** that path. Validation defines valid report identifiers; for untrusted inputs or file paths, add root-containment checks and symlink/TOCTOU handling suited to your threat model.

If the configured output directory itself comes from an untrusted source, a valid `reportId` still does not guarantee an authorized target. Never use Mockito tests as proof that file permissions, sandboxing, or production container security policies are enforced.

## 14. Common Mistakes When Using Mockito at External Boundaries

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Unit test passes only on a laptop | SUT reads real `System.getenv` or uses hardcoded paths | Inject `SettingsSource` and mock/fake config |
| Test fails due to missing write permissions | Logic test writes real files to a fixed path | Mock `TextStore` in unit tests; use `@TempDir` for adapter |
| Mock unexpectedly returns `null` for `Optional` | Misconfigured stubbing or wrong framework assumption | Stub `Optional.empty()`/`Optional.of(...)` explicitly |
| `UnnecessaryStubbingException` | Stubbed both env and property even though env was valid | Stub only the source used by each test |
| `InvalidUseOfMatchersException` | Mixed `capture()` or `any()` with literals in the same `verify` | Use `eq(...)` for the remaining arguments |
| `verify(files).writeUtf8(...)` passes yet file does not exist | `files` is a mock and performs no I/O | Test `NioTextStore` separately with `@TempDir` |
| Test hits config left over from an earlier test | `System.setProperty` without cleanup | Prefer injection; when required, clean up and isolate |
| Test passes with `../secret` filename | Missing ID validation or overly broad matcher | Test path traversal; assert chosen path and zero writes |
| Fake and adapter differ on overwrites | Fake does not match the defined `TextStore` contract | Cross-check rules; keep fakes minimal and clear |

## 15. Exercise: Detecting Weak Tests with Mutation

Try temporarily changing `ReportService`, running the corresponding tests, and **restoring the right code**:

**Mutation A — invert configuration precedence:**

```diff
- Optional<String> envDir = settings.environment("REPORT_OUTPUT_DIR")
-     .filter(value -> !value.isBlank());
+ Optional<String> envDir = settings.property("report.output.dir")
+     .filter(value -> !value.isBlank());
```

`prefersEnvironmentDirectoryWithoutReadingProperty` must fail because the wrong config source is read or the wrong path is chosen.

**Mutation B — forget filename validation:**

```diff
- if (reportId == null || !reportId.matches("[A-Za-z0-9_-]+")) {
-     throw new IllegalArgumentException("Invalid report ID");
- }
```

`rejectsPathTraversalStyleReportId` must FAIL because `"../secret"` is no longer rejected before calling dependencies.

**Mutation C — omit the write call:**

```diff
- files.writeUtf8(destination, content);
  return destination;
```

The `verify` test in Section 6 or the fake test in Section 10 must FAIL. This proves the tests guard the **data-writing contract**, rather than merely checking that the method returns the right `Path`.

## 16. Checklist Before Finalizing Unit Tests

1. **Identify boundaries:** what is a business decision, and what is file/JVM/global-state manipulation?
2. **Keep interfaces small:** `SettingsSource` and `TextStore` contain only operations the SUT truly needs.
3. **Instantiate the real SUT:** never mock `ReportService` when testing directory selection and naming logic.
4. **Use mocks for outcomes and interactions:** stub `Optional` explicitly; verify path/content at the port.
5. **Use fakes when stateful sequences are needed:** write then read, overwrite, file counting.
6. **Test exceptions and negative paths:** missing config, invalid ID, I/O failure must not report success.
7. **Do not mutate global env/properties arbitrarily** just to get unit tests running.
8. **Test the adapter separately with `@TempDir`** to verify real I/O in an isolated directory.
9. **Do not over-claim:** mocks do not prove permissions, symlink safety, atomicity, crash recovery, or real deployment config.
10. **Verify only what belongs to the contract** so tests remain resilient under internal refactoring.

## 17. Knowledge Self-Check

**Question 1.** If `ReportService` calls `System.getenv("REPORT_OUTPUT_DIR")` directly, why might a test pass on one machine and fail on another?

**Answer:** Because environment variables are process/OS state. The test depends on external configuration rather than test-controlled inputs. Inject a `SettingsSource` to test precedence logic reliably.

**Question 2.** When `files` is a Mockito mock, what does `verify(files).writeUtf8(path, "data")` passing prove?

**Answer:** That the SUT called the mock with matching path/content. It does not prove the file exists or that disk I/O succeeded.

**Question 3.** Which tool should test that real `NioTextStore` creates directories and writes UTF-8 content?

**Answer:** JUnit 5 `@TempDir` combined with the real `NioTextStore`; assert contents via `Files.readString` or `store.readUtf8`.

**Question 4.** Why avoid stubbing both env and property in `@BeforeEach` when every test uses a valid env?

**Answer:** Because the fallback branch goes unused; `STRICT_STUBS` can report `UnnecessaryStubbingException`. Stub only the data each individual test needs.

**Question 5.** A test needs to verify that multiple exports with the same ID overwrite contents and leave only one file. Which test double should you use?

**Answer:** A stateful `InMemoryTextStore` fits for observing state across calls. You should still test the real adapter separately if overwrite behavior is an important I/O contract.

**Question 6.** Does `Path.normalize()` by itself protect against all path traversal and symbolic link attacks?

**Answer:** No. It only normalizes path segments syntactically; it does not check permissions, symlink targets, canonical paths, or trusted root directories.

**Question 7.** Why is restoring a system property in `try/finally` still insufficient for independent parallel tests?

**Answer:** While the property is temporarily changed, other test threads can read the temporary value. Prefer injecting configuration via dependencies or isolating tests of JVM global state.

### Remember

- Encapsulate **filesystems, environment variables, and system properties** behind small ports/adapters so unit tests do not depend on the host machine.
- `ReportService` is the **real SUT**; `SettingsSource` and `TextStore` are boundaries suited for mocks or fakes.
- Mockito verifies **arguments and invocations** via `when`, `verify`, and `ArgumentCaptor`; it does not write real files.
- **Stateful fakes** help with write–read/overwrite flows; **`@TempDir`** tests the real NIO adapter.
- Avoid mutating global `System.getenv`/`System.setProperty` in unit tests; prefer explicitly injected configuration.
- Unit tests do not replace tests for file permissions, symlinks, atomicity, crash recovery, or real deployment configuration.
- Verify **contracted outputs and side effects**, without coupling tests to every internal call in the system.
