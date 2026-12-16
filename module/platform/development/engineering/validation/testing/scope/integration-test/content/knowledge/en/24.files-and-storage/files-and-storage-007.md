# Managing Temporary Files Without Conflicts Across Runs

## 1. The Problem: One Temporary File Can Break an Entire Integration Test Suite

In a learning platform, a student-roster import API may receive a CSV file, save the upload to a temporary area, validate the data, write records to the database, and then delete the intermediate file. A test may pass when run in isolation but fail when two test classes, two Gradle processes, or two CI jobs share the path `/tmp/import.csv` or `build/tmp/upload.xlsx`.

Common failure modes:

- Test A overwrites Test B's fixture because both use the same filename.
- Test B cleans up a shared directory while Test A is still reading from it or processing asynchronously.
- A previous process was killed, leaving stale files behind; the next run mistakenly reads leftover output.
- A request successfully creates database records but file processing fails; a database rollback does not delete the file already written.
- A container cannot see a temporary path on the host, or reads a file from a bind mount belonging to another run.
- Windows throws `AccessDeniedException` during file cleanup because a reader stream, writer stream, or external process still holds a handle.

This lesson belongs to the **Files and Storage** chapter of the **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST** module. The scope is integration testing of real interactions across APIs, services, databases, messaging, and external dependencies using JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build a stable CI test suite. The specific goal of this lesson is that **each run and each test operates only on file resources it owns**, even under parallel execution or retries.

### Target Outcomes

After this lesson, you will be able to define temporary-directory ownership boundaries; allocate non-colliding file and directory names using atomic OS APIs; configure temporary storage roots for Spring; test uploads/downloads, cleanup, race conditions, and retries; handle host/container paths; and diagnose conflicts in CI.

## 2. Distinguishing Levels of Isolation

| Level | Example | When Needed |
| --- | --- | --- |
| **CI run / job / shard** | One workflow run, one matrix job | Jobs on the same runner or volume must not step on each other's data |
| **JVM / worker process** | Two Gradle test workers | Must not share another process's root or cleanup |
| **Test class / Spring context** | `UploadIntegrationIT` | An ApplicationContext has a storage root configuration that stays stable for its lifetime |
| **Test method** | `uploadCsv_success` | Fixtures and outputs of individual tests do not bleed into each other |
| **Request / operation** | Two uploads with the same `report.csv` | Each operation gets its own staging file or object key |
| **Container / external storage** | `/tmp` inside a container, MinIO bucket/prefix | Clarifies which namespace owns which resources and who cleans them up |

You cannot pick just one level and assume every other level is automatically safe. For example, two methods sharing the same Spring context and storage root still need **separate object keys**; two CI shards with the same class name still need **separate run namespaces**.

Ownership principles:

1. Create a dedicated root per run or test via an atomic operation, rather than relying solely on timestamps.
2. Keep all fixtures, staging files, and outputs inside the allocated root.
3. Treat business filenames as metadata; **never use a user-provided upload name directly as an internal filename**.
4. Tie cleanup responsibility to the root owner; a test must never delete a shared path managed by others.
5. Wait for all asynchronous processing to finish before cleaning up resources that the processing still needs.

Lifecycle diagram:

```mermaid
flowchart TD
    A["CI run / Test JVM"] --> B["OS-allocated dedicated root"]
    B --> C["Test A workspace"]
    B --> D["Test B workspace"]
    C --> E["Unique staging file"]
    E --> F["API/service processing and saving result"]
    F --> G["Assert results and side effects"]
    G --> H["Close streams, stop workers, cleanup A"]
    D --> I["Independent fixture and output"]
    I --> J["Cleanup B"]
    H --> K["Clean owner's root"]
    J --> K
```

## 3. Strategies for Creating Safe Paths

### 3.1. Do Not Use Fixed Names or Timestamps as Unique Keys

The following naming patterns easily cause collisions:

```text
/tmp/result.csv
build/test-upload/input.csv
/tmp/upload-20261212-113800.csv
shared-runner/artifacts/latest/report.json
```

Timestamps have finite resolution; two processes can generate the same name. `UUID.randomUUID()` is useful for correlation IDs or object keys, but for **allocating directories/files on a filesystem**, prefer `Files.createTempDirectory` and `Files.createTempFile`: these APIs create the actual resource with a unique name and fail explicitly on error, rather than computing a path string and hoping no one else is using it.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

public final class TestWorkspace {
    private TestWorkspace() {}

    public static Path newRunRoot() throws IOException {
        // The OS chooses the temp location; the JDK creates a unique directory.
        return Files.createTempDirectory("integration-files-");
    }

    public static Path newOperationDir(Path ownedRoot) throws IOException {
        // Operations sharing a root still get separate directories.
        return Files.createTempDirectory(ownedRoot, "operation-");
    }

    public static Path newStagingFile(Path operationDir) throws IOException {
        return Files.createTempFile(operationDir, "upload-", ".part");
    }
}
```

`Files.createTempDirectory` returns an **already existing directory**. `Files.createTempFile` returns an **already existing file**, so subsequent writing code can open it with `WRITE`/`TRUNCATE_EXISTING` if needed. When you only want to create a final destination if it does not yet exist, use `StandardOpenOption.CREATE_NEW` so that name collisions fail explicitly.

### 3.2. Namespaces Aid Traceability, Uniqueness Ensures Safety

You can include a label like `run-<ci-job>-<shard>` to help find logs, while still keeping a uniquely generated portion. If using environment variables as prefixes, sanitize them to an allowed character set, limit their length, and strip path separators. Do not put secrets, personal data, or user-controlled filenames into namespaces.

A visual example:

```text
OS temp/
  integration-files-871235660821.../
    operation-290137.../
      upload-7742....part
      result.json
    operation-103558.../
      upload-6601....part
```

A common mistake is building `Path root = tempBase.resolve(runId)` and calling `Files.createDirectories(root)`. Two processes using the same `runId` would share ownership of that root. When you need to create a **new root**, use `createTempDirectory` or an atomic creation mechanism with collision checking.

## 4. JUnit 5: Dedicated Temporary Space per Test with @TempDir

JUnit Jupiter's `@TempDir` is a sensible default for tests whose filesystem lifecycle stays entirely within a single method.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class ImportWorkspaceTest {

    @Test
    void twoImportsWithSameOriginalFilenameDoNotConflict(
            @TempDir Path sandbox) throws Exception {

        Path first = Files.createTempDirectory(sandbox, "import-");
        Path second = Files.createTempDirectory(sandbox, "import-");

        // "students.csv" is the original uploaded filename,
        // but each import writes into its own workspace.
        Path firstFile = first.resolve("students.csv");
        Path secondFile = second.resolve("students.csv");

        Files.writeString(firstFile, "id,name\n1,An\n",
                StandardCharsets.UTF_8);
        Files.writeString(secondFile, "id,name\n2,Binh\n",
                StandardCharsets.UTF_8);

        assertNotEquals(firstFile, secondFile);
        assertEquals("id,name\n1,An\n",
                Files.readString(firstFile, StandardCharsets.UTF_8));
        assertEquals("id,name\n2,Binh\n",
                Files.readString(secondFile, StandardCharsets.UTF_8));
    }
}
```

In this example, JUnit allocates `sandbox` and manages cleanup after the test. Each `createTempDirectory` call allocates an additional independent workspace. This test illustrates the allocation rule; a real integration test must pass these paths into the **actual service/API** and assert outcomes through system behavior.

**Key points to remember about @TempDir:**

- A `@TempDir Path` method parameter gives each test its own temporary area and works well with parallel execution.
- `@TempDir` on an instance or static field has a different scope; do not assume a field is safely shared across every method or class.
- If a service runs asynchronously after the test method returns, JUnit may delete the directory while the service still needs it. Wait for processing to finish via a signal/timeout before exiting the test.
- When a Spring context needs to be configured with a path known **at the time the ApplicationContext is created**, use a different lifecycle pattern; a method-level `@TempDir` parameter is allocated too late to register static context properties.
- Do not turn `@TempDir` into a static cache shared across multiple test suites, as ownership and cleanup timing become ambiguous.

## 5. Spring TestContext: Tying the Storage Root to ApplicationContext Lifecycle

A Spring integration test typically injects services, controllers, repositories, and clients from an ApplicationContext. If a service reads `app.storage.root` when its bean is created, the path must be provisioned **before Spring initializes the bean**.

The example below assumes the application has a `LocalFileStore` bean receiving the `app.storage.root` property. Each test class creates its own root; `@DynamicPropertySource` supplies the path to Spring, and `@DirtiesContext` ensures the context bound to that path is not reused after the test class finishes.

### 5.1. Example of a Real File-Storage Service

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

@Component
public class LocalFileStore {
    private final Path root;

    public LocalFileStore(@Value("${app.storage.root}") String root) throws IOException {
        this.root = Path.of(root).toAbsolutePath().normalize();
        Files.createDirectories(this.root);
    }

    public Path put(String objectId, byte[] bytes) throws IOException {
        // Accept only an object ID, never a client-supplied path.
        if (objectId == null || !objectId.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException("Invalid object ID");
        }

        Path destination = root.resolve(objectId + ".bin");
        Files.write(destination, bytes,
                StandardOpenOption.CREATE_NEW,
                StandardOpenOption.WRITE);
        return destination;
    }

    public byte[] get(String objectId) throws IOException {
        if (objectId == null || !objectId.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException("Invalid object ID");
        }
        return Files.readAllBytes(root.resolve(objectId + ".bin"));
    }
}
```

In a real application, the service needs additional size limits, access control, concurrency handling, symlink protection, and an existing-object conflict contract. The code above focuses on illustrating an injected path and `CREATE_NEW` so files are **never silently overwritten**.

### 5.2. Integration Test Injecting the Service via Spring

```java
import static org.junit.jupiter.api.Assertions.*;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.FileVisitResult;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.UUID;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

@SpringBootTest
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class LocalFileStoreIT {

    private static final Path ROOT = createOwnedRoot();

    @DynamicPropertySource
    static void storageProperties(DynamicPropertyRegistry registry) {
        registry.add("app.storage.root", () -> ROOT.toString());
    }

    @Autowired
    LocalFileStore store;

    @Test
    void persistsAndReadsBytesFromItsOwnRoot() throws IOException {
        String objectId = "upload_" + UUID.randomUUID().toString().replace("-", "");
        byte[] payload = "student_id,course_id\n42,7\n"
                .getBytes(StandardCharsets.UTF_8);

        Path saved = store.put(objectId, payload);

        assertTrue(saved.startsWith(ROOT));
        assertArrayEquals(payload, store.get(objectId));
        assertArrayEquals(payload, Files.readAllBytes(saved));
    }

    private static Path createOwnedRoot() {
        try {
            return Files.createTempDirectory("local-file-store-it-");
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    @AfterAll
    static void cleanup() throws IOException {
        // Delete only the ROOT created by this class;
        // ensure no background task is still using ROOT.
        Files.walkFileTree(ROOT, new SimpleFileVisitor<>() {
            @Override
            public FileVisitResult visitFile(Path file, BasicFileAttributes attrs)
                    throws IOException {
                Files.delete(file);
                return FileVisitResult.CONTINUE;
            }

            @Override
            public FileVisitResult postVisitDirectory(Path dir, IOException exc)
                    throws IOException {
                if (exc != null) {
                    throw exc;
                }
                Files.delete(dir);
                return FileVisitResult.CONTINUE;
            }
        });
    }
}
```

This example uses Spring Boot, JUnit Jupiter, and Java 17+. `LocalFileStore` is the application bean from Section 5.1. If there are multiple test methods in this class, methods sharing `ROOT` need unique object IDs, or else separate sub-workspaces with the namespace passed into the API/service. When a test genuinely needs a fresh root per method, consider creating a separate context per method or designing the service to accept a workspace/context per request; do not mutate global system properties between methods.

**Spring TestContext cache pitfall:** contexts may be cached and reused across classes when their configurations match. If a storage root is deleted while the old bean is still reused, the next class receives a path that no longer exists. `@DirtiesContext(AFTER_CLASS)` in the example forces context closure after the class; the cost is reinitializing the context. When an entire suite shares a long-lived context, tie root ownership to the **context lifecycle** and isolate by per-test key/prefix instead of deleting the root per class.

## 6. Staging File Lifecycle and Publishing Results

A freshly uploaded file is usually not the final output yet. A safe workflow is:

1. Allocate a unique staging file under the operation's workspace.
2. Write all data and close the output stream.
3. Validate checksum, size, format, and business rules.
4. If partially written data must never be visible, move the file to the destination name **on the same filesystem** using an atomic move (when supported by the filesystem).
5. Delete the staging file in `finally` even if validation or the move fails.

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

public Path receive(InputStream source, Path ownedOperationDir, String objectId)
        throws IOException {
    Path staging = Files.createTempFile(ownedOperationDir, "upload-", ".part");
    try {
        try (InputStream input = source;
             var output = Files.newOutputStream(staging)) {
            input.transferTo(output);
        }

        // objectId was validated against an allowlist before calling.
        Path result = ownedOperationDir.resolve(objectId + ".bin");

        // ATOMIC_MOVE is only guaranteed when supported by the provider on the same filesystem.
        // If the contract requires atomicity, tests must detect when it is unsupported.
        try {
            return Files.move(staging, result, StandardCopyOption.ATOMIC_MOVE);
        } catch (AtomicMoveNotSupportedException e) {
            throw new IOException("Atomic publish is required", e);
        }
    } finally {
        Files.deleteIfExists(staging);
    }
}
```

In practice, the contract must define what happens when the destination already exists. Do not assume `ATOMIC_MOVE` has identical overwrite behavior across all providers; if strict **create-if-absent** semantics are required, design an appropriate protocol/locking mechanism and test collisions explicitly. You must also enforce upload size limits to avoid filling the temporary disk.

For very large files, stream instead of reading the entire file into memory. For reliable cleanup on Windows, close streams/channels, external processes, and file handles before deleting.

## 7. Concurrent Upload Tests: Testing Real Collisions

Running tests in parallel is not enough to prove code does not overwrite files. Write a test that actively applies concurrent pressure to the relevant resource.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class ConcurrentTempFileIT {

    @Test
    void parallelAllocationsNeverReuseAFile(@TempDir Path root) throws Exception {
        var executor = Executors.newFixedThreadPool(8);
        try {
            List<Callable<Path>> jobs = new ArrayList<>();
            for (int i = 0; i < 64; i++) {
                jobs.add(() -> Files.createTempFile(root, "upload-", ".part"));
            }

            List<Future<Path>> results = executor.invokeAll(
                    jobs, 10, TimeUnit.SECONDS);

            var uniquePaths = new HashSet<Path>();
            for (Future<Path> result : results) {
                assertFalse(result.isCancelled(), "Creation timed out");
                Path path = result.get();
                assertTrue(Files.isRegularFile(path));
                assertTrue(uniquePaths.add(path), "Duplicate temp path");
            }
            assertEquals(64, uniquePaths.size());
        } finally {
            executor.shutdownNow();
        }
    }
}
```

This tests the filesystem allocation mechanism. For a real **application**, replace the file-creation task with 20–100 concurrent API/service requests that intentionally use the same `originalFilename` while each request gets its own correlation/object ID; verify that all returned contents match their requests, no data leaks across users, no files are lost, and nothing is overwritten. Wait for tasks to finish with a timeout before cleanup.

JUnit parallel execution can run multiple classes/methods concurrently; do not rely on test ordering or global mutable fields to claim isolation. If a test involves a race that requires real locking, that locking belongs in application code and should be tested according to business requirements.

## 8. Testcontainers: Distinguishing Host and Container Paths

The host and container have separate filesystem namespaces. `C:\temp\upload.csv` on a Windows host is not the same as `/tmp/upload.csv` inside a Linux container. If the Docker daemon runs on another machine or inside a VM, bind mounts may not expose host paths as expected.

| Provisioning Approach | Benefits | Limitations |
| --- | --- | --- |
| `copyFileToContainer` / `withCopyFileToContainer` | Copies fixtures into a specific container; avoids host mount dependencies | Copy is a snapshot; changes on the host do not automatically sync |
| Bind mount a **dedicated workspace** | Both sides see the data when supported by Docker | Depends on daemon/OS/permissions and path mapping; never mount a shared directory |
| Create files inside the container | Matches the runtime environment closely | Must manage cleanup inside the container; containers may be reused |
| Communicate via real APIs (HTTP/S3/FTP) | Tests the true application boundary | Requires external resource namespaces and a cleanup policy |

Example of copying a fixture into a container after it starts:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.nio.file.Files;
import java.nio.file.Path;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.utility.DockerImageName;
import org.testcontainers.utility.MountableFile;

class ContainerFileIT {

    @Test
    void copiesOwnedFixtureIntoItsOwnContainer(@TempDir Path root)
            throws Exception {
        Path input = root.resolve("payload.txt");
        Files.writeString(input, "integration-test");

        try (GenericContainer<?> container = new GenericContainer<>(
                DockerImageName.parse("alpine:3.20"))
                .withCommand("sleep", "120")) {

            container.start();
            container.copyFileToContainer(
                    MountableFile.forHostPath(input), "/tmp/payload.txt");

            var response = container.execInContainer(
                    "cat", "/tmp/payload.txt");

            assertEquals(0, response.getExitCode());
            assertEquals("integration-test", response.getStdout());
        }
    }
}
```

This demonstrates testing the boundary between the host and the container filesystem; closing the container in `try-with-resources` belongs to the test owner. When testing integration with S3-compatible storage (such as MinIO), fixtures live not under `@TempDir` on the host, but as object keys in a bucket/prefix. Allocate a unique prefix such as `it/<run>/<test>/<uuid>`, delete only prefixes owned by the test, and avoid running a `delete all` against a shared bucket.

**Note on Testcontainers reuse:** if containers are reused across runs, stopping a container no longer guarantees data removal. Per-run namespaces and precise cleanup are required; verify against a clean environment to catch dependencies on leftover data.

## 9. Fixtures, Outputs, and External Resources Must Be Isolated Together

A single test can use three kinds of resources simultaneously:

- **Input fixtures:** CSV, JSON, images, or archives used as input data.
- **Staging/output:** temporary files created by the application, exports, logs, reports.
- **Off-filesystem state:** database rows, queue messages, object storage keys, metadata records.

Giving files unique names is not enough if two tests still use the same database ID—the tests can still collide. Use a unique `operationId` to link DB records, object keys, message IDs, and logs; this is a correlation ID, not a user-supplied path name.

Example per-request layout:

```text
run root: /tmp/integration-files-<unique>
operation: /tmp/integration-files-<unique>/operation-<unique>
uploaded filename: students.csv       (metadata only)
stored file: operation-<unique>/payload-<unique>.part
database import_id: <uuid>
object storage key: it/<run>/<import-id>/result.json
```

Do not assume a `@Transactional` rollback will roll back the filesystem: file writes and database commits are independent mechanisms. If an integration test creates DB data and then fails before file cleanup, `@AfterEach` or `finally` must still clean up files belonging to the owner. If the workflow is asynchronous, wait for application transactions to commit and side effects to complete before verifying or cleaning up.

For HTTP upload tests, assert via API metadata/download endpoints and verify bytes/checksums after the operation completes; also assert that the staging area has no orphan files when required by the contract. Calling a parser directly with a byte array only tests the parser, not multipart handling, temporary file creation, permissions, or filesystem I/O.

## 10. Cleanup in the Right Order, Even on Failure

Cleanup is part of the oracle: a test must not pass while leaving thousands of files behind after every CI run.

Proper order:

1. Wait for consumers, background jobs, or export tasks to finish, or cancel them cleanly.
2. Close open streams, channels, ZIP archives, file locks, and processes holding files.
3. Assert final side effects; log errors and relative paths for diagnostics.
4. Clean up staging, output, and the root **allocated by the test itself**.
5. If cleanup fails, surface the error clearly to track down open file handles or permission issues rather than swallowing exceptions.

With `@TempDir`, JUnit handles most of the cleanup. For self-created class/context-scoped roots or external resources, use `@AfterAll`, lifecycle hooks, or `try/finally`. `Files.walkFileTree` does not follow symbolic links by default unless `FOLLOW_LINKS` is specified, which is appropriate when deleting a test-owned file tree. However, mistaking `ROOT` for a shared directory can destroy other data: **never** run recursive deletion on `java.io.tmpdir`, the entire CI runner workspace, or a bucket root.

If a CI job is hard-killed, cleanup hooks may not run. A secondary safeguard is an ephemeral runner/job workspace with a clear lifecycle, TTLs on namespaced artifacts/objects, or a cleanup job targeting **only expired runs**. Never set a TTL so short that it deletes data from tests still running.

### Must Test Failure Branches Too

Useful cleanup test cases:

- Upload exceeding size limit, malformed data, or checksum mismatch.
- Service throws an error mid-write or before renaming staging to destination.
- Database commit/rollback does not align with file existence timing.
- Operation times out or is canceled; verify whether background workers are still running.
- Two requests with the same original filename; one fails while the other remains intact.
- Retry with the same request ID: creates a new import, returns the old result, or reports conflict per contract.

For each case, specify **which files are allowed to remain** and **which files must be deleted**. Some workflows intentionally retain files for retries or error investigation; tests must enforce the defined retention policy instead of assuming every failure deletes immediately.

## 11. Do Not Let User Paths Break Workspace Boundaries

Test isolation also helps uncover security and correctness bugs:

- Uploaded filenames like `../../other-run/output.csv` or absolute paths must never determine the destination.
- `Path.normalize()` combined with `startsWith(root)` is a useful lexical check, but **insufficient** if an attacker can create symlinks inside the root. Enforce a no-symlink policy, control entry creation permissions, and use appropriate filesystem operations.
- Do not log full absolute paths if they contain sensitive details; log `runId`, `operationId`, and controlled relative paths.
- When the application receives a filename from HTTP multipart, store the original name (sanitized for display) as metadata; generate an independent internal object key on the server.
- Use `CREATE_NEW` or atomic allocation APIs to prevent check-then-act bugs (`exists()` then `write()`) under concurrency.
- Ensure retention policies and read/write permissions work on both Linux CI and Windows developer workstations.

Test negative cases: identical filenames, Unicode characters, very long names, path traversal, concurrent file creation, and denied directory permissions (where the test environment can control permissions). Do not create symlinks in shared or production directories for testing.

## 12. Test Design and Oracles

| Scenario | Setup | Action | Expected Verification |
| --- | --- | --- | --- |
| Two uploads with duplicate names | Two operation dirs, same `report.csv` | Send 2 requests | Independent contents/metadata; no overwrite |
| Two tests running in parallel | Dedicated namespaces allocated | Run concurrently | Neither reads nor cleans up the other's resources |
| Retry same request | Valid retry key information | Resend after timeout | Handled per idempotency or conflict contract |
| Previous process left files | Old root remains on runner | Start new run | Does not mistakenly read old files; separate new root |
| Malformed upload | Invalid fixture | API rejects | No leftover orphan staging outside policy |
| Write failure | Simulate stream error | Upload | Open resources closed; proper cleanup |
| File publication | Partially written file in staging | Complete move to target | Consumers only see complete files if required by contract |
| Application + database | Real DB and file storage | Import/export | Both file and DB row consistent after commit |
| Host → container | Fixture under dedicated root | Copy into container | Container reads exact bytes without relying on shared mount |
| Windows/CI cleanup | File opened then closed | Cleanup | No handles holding files; root cleaned up |

**Oracles must measure system outcomes**, such as downloaded bytes, committed records, file counts in the workspace, and generated paths. Checking only that two filenames contain UUIDs is not enough to prove the real service used the right namespace. For asynchronous processing, replace `Thread.sleep` with bounded-timeout polling (Awaitility, Future, latch, or job status API); assert only after a terminal state is reached.

## 13. Diagnosing Temporary-File CI Failures

| Symptom | Common Cause | How to Verify |
| --- | --- | --- |
| Passes alone, fails in suite | Shared filename/root, cross-cleanup | Log namespace/operation ID, compare paths |
| File has another test's content | Reused filename or object key | Check keys, roots, process counts |
| `FileAlreadyExistsException` | Fixed destination name or non-idempotent retry | Check `CREATE_NEW` and conflict contract |
| `NoSuchFileException` mid-test | Root deleted while worker still running | Check lifecycle, async completion, and `@AfterAll` |
| `AccessDeniedException` on delete | Unclosed Windows handle/stream/process | Inspect open resources and cleanup stack trace |
| Application reads from old run | Reused root, cached context | Print storage root at context startup |
| Docker cannot see host file | Wrong mount mapping or remote daemon | Inspect container paths; try copying fixture |
| Cleanup deletes data outside test | Incorrect root ownership | Inspect target path and recursive delete logic |
| CI out of temp disk space | File leaks, large logs/artifacts, missing upload limits | Measure disk usage per run, check teardown/TTL |
| Test times out waiting for file | Unfinished job, listener failure, or wrong query key | Check job state, correlation ID, exception logs |

To reproduce, run multiple iterations with CI-like concurrency and the same filesystem/platform if possible. Emit structured logs: test name, run namespace, operation ID, relative storage location, creation/deletion timestamps, cleanup result. Avoid relying on test ordering or adding sleeps to mask races.

## 14. Practical Exercise: Safe CSV Import Across Multiple Runs

**Context:** A `POST /imports` API receives a CSV, creates a job ID, writes the file to temporary storage, and returns status. A worker reads the file, updates PostgreSQL, and deletes the staging file after the job finishes.

**Implementation requirements:**

1. Allocate a separate root per Spring test context or CI run; inject it into the application via configuration properties instead of hardcoding `/tmp`.
2. Use a job ID/operation ID per request; create staging files using atomic APIs under the operation directory.
3. Create two fixtures with the same original filename `students.csv` but different contents; upload them concurrently through the real API.
4. Wait for both jobs to finish with a timeout; verify database records by job ID and confirm imported data is not mixed.
5. Test malformed CSVs and timeouts; verify staging cleanup or retention per policy.
6. Test retrying with the same idempotency key; verify no duplicate imports are created if the contract requires idempotency.
7. Run the test suite in CI with at least two workers/shards; verify each worker cleans up only its own data.
8. Inspect context caching, transaction commits, file handles, and leftover data when tests fail.

### Illustrative Given – When – Then

| Given | When | Then |
| --- | --- | --- |
| Two requests with the same original filename, different operation IDs | Upload concurrently | Each job processes its own exact bytes |
| An old root remains from a previous build | Start a new test | New root does not collide and does not read old files |
| File is partially written in staging | Consumer looks for final output | Partial output is not visible if the publish contract is atomic |
| Parser throws an error after staging creation | Job returns FAILED | Cleanup/retention matches policy; other jobs are unaffected |
| DB write succeeds but file cleanup fails | Finish job | Test detects file leak while still distinguishing DB state |
| Container started for test | Copy fixture via Testcontainers API | Reads exact data without relying on hardcoded host paths |

### Self-Check Questions

1. Why is appending a timestamp to a filename insufficient to avoid collisions?
2. How does `Files.createTempFile` differ from `root.resolve(UUID...)` in actual resource allocation?
3. Why can a method-level `@TempDir` not be passed directly as a property to an already initialized Spring bean?
4. How can Spring context caching cause the next test class to use a storage path that has already been deleted?
5. Why does a database rollback not equate to rolling back a file write?
6. When two consumers use the same filesystem path, who owns cleanup?
7. How do bind mounts and copying fixtures into a container differ?
8. What must be verified beyond checking that two paths have different names?
9. Why should you not delete the entire system temp directory when a test ends?
10. How can a request retry still cause duplicate files or DB rows even when the test uses a UUID for staging?

## 15. Pre-CI Checklist

- [ ] Each test/run has a root or namespace with a clear owner and lifecycle.
- [ ] Fixture/output names are allocated with race-safe APIs; not solely reliant on timestamps.
- [ ] Client-supplied filenames are never used as uncontrolled internal paths.
- [ ] Mechanisms exist to prevent accidental overwrites along with a contract for existing destinations.
- [ ] Spring beans receive the storage root via configuration at context startup time.
- [ ] Spring TestContext caching and root deletion lifecycles are compatible.
- [ ] Parallel test methods do not write to, touch, or clean up shared non-isolated resources.
- [ ] Host, container, and object storage resources have separate namespaces and cleanup.
- [ ] Streams, file handles, and background jobs close/finish before teardown.
- [ ] Tests verify bytes, DB side effects, file leaks, and retry/failure behavior.
- [ ] Cleanup deletes only test-owned directory trees; never shared directories.
- [ ] CI enforces disk limits, retention, and orphan-root cleanup after killed jobs.
- [ ] Logs include enough correlation IDs for diagnosis without exposing sensitive data.

## 16. Conclusion

Managing temporary files in integration tests starts with **resource ownership and lifecycle**, not merely adding a UUID to a filename. `@TempDir` isolates methods; `Files.createTempDirectory/createTempFile` allocate safely under concurrency; Spring `@DynamicPropertySource` binds roots to the ApplicationContext; and Testcontainers requires distinguishing host and container filesystems. When APIs, databases, and messaging participate in the flow, fixtures, temporary files, object keys, and DB records must share explicit correlation and be verified after transactions or background tasks complete.

A stable CI test suite must prove both sides: each run's results **are unaffected by any other run's data**, and that run's cleanup **never deletes anyone else's data**.
