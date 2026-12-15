# Managing Process, FileChannel, and JDBC Resources

An integration task often has to invoke an external program, persist the output to a file, and record status in a database. These three parts have different lifecycles and failure modes: the OS process may time out, the file may be partially written or encounter storage errors, and the JDBC transaction may roll back or lose its connection right at commit time.

This lab builds a data export pipeline: **launching a producer with ProcessBuilder, capturing the output file, copying and verifying data with FileChannel, and then recording metadata into a database using a JDBC transaction**. The pipeline explicitly manages `PROCESSING`, `READY`, and `FAILED` states, using timeouts, output size caps, checksums, atomic moves, and a recovery workflow if the application stops mid-flight.

All core APIs are stable on JDK 26:

- `ProcessBuilder` and `Process` create and manage external processes. JDK 26 adds `Process.close()` via `AutoCloseable`.
- `FileChannel` provides positional reading/writing, data copying, and `force()`.
- JDBC `Connection`, `PreparedStatement`, and transactions manage database changes.
- JDBC 4.5 MR5 is the standard API in JDK 26; specific JSON/DECFLOAT features or SQL dialects still depend on the driver and database.

No standard JDBC transaction automatically spans a filesystem rename. Therefore, this lab designs state tracking and recovery to handle the window between file operations and database commit.

## 1. Pipeline Scenario and Contract

A system needs to run a data export tool on user demand. The producer tool writes binary data to stdout and diagnostic information to stderr. The Java application must:

1. Generate a unique job ID and record the job start in the database.
2. Launch the producer using a pre-configured, trusted executable and argument list.
3. Redirect stdout and stderr to staging files so full pipes never hang the process.
4. Enforce an execution deadline and output size limits.
5. Accept only a successful exit code.
6. Read the staging file through FileChannel, compute SHA-256, write to a temporary file, and call `force(true)`.
7. Rename the temporary file to the final artifact via an atomic move on the same filesystem.
8. Open a JDBC transaction, transition the job from `PROCESSING` to `READY`, and save the path, size, and checksum.
9. On error, record `FAILED` if the file has not yet been published; if the file was published but the commit outcome is uncertain, leave the job in `PROCESSING` for a reconciliation process to handle.

State model:

    NEW
     |
     | insert job row and commit
     v
    PROCESSING
     |
     | producer exits 0
     | copy + hash + force
     | atomic move
     v
    FILE_PUBLISHED
     |
     | JDBC update + commit
     v
    READY

    PROCESSING -- process/I/O failure before publish --> FAILED

`FILE_PUBLISHED` is an intermediate state in the application's control flow; the schema example below keeps the row in `PROCESSING` until the database confirms `READY`. That way, if the JVM stops after the atomic move but before commit, a recovery worker can identify incomplete jobs.

### Input/Output Contract

| Attribute | Rule |
|---|---|
| Job ID | UUID generated once per logical request; retries must look up the same ID |
| Command | List of executable and arguments from an allowlist configuration; never accept a raw shell string from a request |
| Working directory | Directory controlled by the application |
| stdout | Job-specific staging file |
| stderr | Separate log file with size cap and restricted permissions |
| Timeout | Use a monotonic clock to measure elapsed duration |
| Output limit | Caps data and log output; periodic polling checks are best-effort |
| Artifact | Final file appears only after copy, hash, force, and atomic move succeed |
| Database state | Transitions to `READY` only after the artifact is published |
| Retry | Do not blindly re-run the producer if an earlier job may have caused side effects |

The code snippets below belong to the same `ExportPipeline` class; assemble the methods and record into that class, then add environment-specific `DataSource`, command, and schema configuration. Main imports:

    import java.io.IOException;
    import java.nio.ByteBuffer;
    import java.nio.channels.ClosedByInterruptException;
    import java.nio.channels.FileChannel;
    import java.nio.file.*;
    import java.security.MessageDigest;
    import java.security.NoSuchAlgorithmException;
    import java.sql.*;
    import java.time.Duration;
    import java.util.HexFormat;
    import java.util.List;
    import java.util.UUID;
    import java.util.concurrent.TimeUnit;
    import java.util.concurrent.TimeoutException;
    import javax.sql.DataSource;

In a modular application, declare `requires java.sql;`. Compile the assembled class using JDK 26 and a compatible JDBC driver, e.g., `javac --release 26 -cp "lib/database-driver.jar" -d out src/ExportPipeline.java`. No preview flags are needed for the APIs in this lesson.

## 2. Creating the Job State Schema

An SQL schema example using common data types. DDL syntax and column length limits should be verified on the target database:

    CREATE TABLE artifact_job (
        job_id       VARCHAR(36) PRIMARY KEY,
        state        VARCHAR(16) NOT NULL,
        relative_path VARCHAR(512) NOT NULL,
        byte_count   BIGINT,
        sha256       CHAR(64),
        exit_code    INTEGER,
        error_code   VARCHAR(64),
        updated_at   TIMESTAMP NOT NULL
    );

Column meanings:

- `job_id`: idempotency key for the logical request.
- `state`: `PROCESSING`, `READY`, or `FAILED`.
- `relative_path`: relative path beneath the artifact root; avoid storing arbitrary paths from requests.
- `byte_count`: byte count of the published artifact.
- `sha256`: checksum for integrity verification.
- `exit_code`: producer exit code if the process terminated.
- `error_code`: short error code; never store secrets or sensitive content.
- `updated_at`: timestamp when the state was updated.

Place a primary key on `job_id` so the database prevents two requests from creating the same job. If an insert hits a duplicate key, the application must read the existing state and decide whether to return the result, wait for the running job, or recover the prior job. Do not automatically generate a new job ID to bypass duplicates, as that could run the producer twice.

## 3. Creating a Safe Staging Directory

Create an application-managed artifact root, for example:

    Path artifactRoot = Path.of("/var/lib/my-service/artifacts")
            .toAbsolutePath()
            .normalize();

Each job gets its own directory:

    Path jobDirectory = artifactRoot.resolve(jobId.toString())
            .normalize();

Before creating the directory, verify that the path remains inside the root:

    if (!jobDirectory.startsWith(artifactRoot)) {
        throw new SecurityException("Job path escapes artifact root");
    }

Use `Files.createDirectory(jobDirectory)` to require a fresh directory and detect existing IDs. Do not use an arbitrary user-supplied job ID as part of a path without normalizing and validating it. A simple approach is for the application to generate a UUID, persist it, and reuse that UUID on retries.

`normalize()` and `startsWith()` check path structure; they do not by themselves defeat all symbolic link attacks. The artifact root and subdirectories must be owned by the service account, preventing untrusted users from creating or swapping symlinks inside. If the job directory already exists, stop the creation flow and look up the existing job; do not delete or overwrite that directory.

Directory structure:

    artifacts/
      4c2d.../
        stdout.raw
        stderr.log
        artifact.part
        artifact.bin

- `stdout.raw`: data produced by the producer.
- `stderr.log`: producer diagnostic log.
- `artifact.part`: copy under verification.
- `artifact.bin`: published artifact.

Keep staging and final files on the same filesystem so an atomic move is possible. Do not place `artifact.part` on one volume and move it to another volume.

## 4. Recording PROCESSING State via JDBC Transaction

Open a connection, disable auto-commit, insert the job, and commit before launching the process. Do not hold a connection or transaction open for the entire duration of the producer run, as that ties up connection pool slots and may hold unnecessary locks.

    static void insertProcessing(
            DataSource dataSource,
            UUID jobId,
            String relativePath
    ) throws SQLException {

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);

            try (PreparedStatement statement = connection.prepareStatement("""
                    INSERT INTO artifact_job
                        (job_id, state, relative_path, updated_at)
                    VALUES (?, 'PROCESSING', ?, CURRENT_TIMESTAMP)
                    """)) {

                statement.setString(1, jobId.toString());
                statement.setString(2, relativePath);
                statement.executeUpdate();

                connection.commit();

            } catch (SQLException | RuntimeException | Error failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }

A new connection is normally in auto-commit mode. After calling `setAutoCommit(false)`, changes are persisted only on commit. If an error occurs before commit, roll back explicitly. JDBC specifies that the outcome of closing a connection with an active transaction is implementation-defined; do not rely on `close()` as a substitute for commit/rollback.

`PreparedStatement` uses parameter binding for the job ID and path. Never concatenate input data into SQL strings. Table and column names in the example are fixed; if dynamic identifiers are ever needed, validate against an allowlist and use the JDBC driver's appropriate quoting API.

## 5. Launching the Producer with ProcessBuilder

Build the command from a separate executable and individual arguments:

    List<String> command = List.of(
            "/opt/my-tools/exporter",
            "--format", "binary",
            "--scope", "daily"
    );

    ProcessBuilder builder = new ProcessBuilder(command);
    builder.directory(jobDirectory.toFile());
    builder.redirectOutput(stdoutFile.toFile());
    builder.redirectError(stderrFile.toFile());

Do not pass strings such as `"/bin/sh -c ..."` or `"cmd /c ..."` from requests. `ProcessBuilder` takes an executable and separate arguments; it does not parse shell syntax itself. If a tool genuinely requires a shell, the command must be statically configured by the application and every argument handled according to that shell's rules.

This example uses file redirection for both stdout and stderr. If you read only stdout while ignoring the stderr pipe, the producer may fill the stderr pipe and block while Java waits for stdout or process termination. Redirecting both streams avoids deadlocks caused by unconsumed pipes. Set appropriate permissions on log files because stderr may contain paths, business data, or sensitive details.

By default, the child's stdin is a pipe managed by Java. If the producer needs no input, close `process.getOutputStream()` immediately after `start()` to send EOF; if the producer needs input, write all data and then close the stream. Leaving stdin open can cause a tool reading until EOF to hang until the timeout expires.

Before starting, verify that the staging files do not yet exist or belong to the new job. `ProcessBuilder` file redirection creates or truncates the target file; never point it to a user-chosen path.

## 6. Timeout, Exit Code, and Output Limits

Do not use `Thread.sleep()` to measure timeouts. Use `System.nanoTime()` because it is a monotonic clock suited for measuring durations; `Instant.now()` can be adjusted by system clock changes.

Example function waiting for a process with a timeout and monitoring output sizes:

    static int waitForProducer(
            Process process,
            Path stdout,
            Path stderr,
            Duration timeout,
            long maxStdoutBytes,
            long maxStderrBytes
    ) throws IOException, InterruptedException, TimeoutException {

        long timeoutNanos = timeout.toNanos();
        long started = System.nanoTime();
        long pollNanos = TimeUnit.MILLISECONDS.toNanos(100);

        try {
            while (true) {
                long stdoutSize = Files.exists(stdout) ? Files.size(stdout) : 0;
                long stderrSize = Files.exists(stderr) ? Files.size(stderr) : 0;

                if (stdoutSize > maxStdoutBytes
                        || stderrSize > maxStderrBytes) {
                    stopProcess(process);
                    throw new IOException("Producer output limit exceeded");
                }

                long remaining = timeoutNanos
                        - (System.nanoTime() - started);

                if (remaining <= 0) {
                    stopProcess(process);
                    throw new TimeoutException("Producer timed out");
                }

                if (process.waitFor(
                        Math.min(remaining, pollNanos),
                        TimeUnit.NANOSECONDS
                )) {
                    break;
                }
            }

            long finalStdoutSize = Files.size(stdout);
            long finalStderrSize = Files.size(stderr);

            if (finalStdoutSize > maxStdoutBytes
                    || finalStderrSize > maxStderrBytes) {
                throw new IOException("Producer output limit exceeded");
            }

            return process.exitValue();

        } catch (InterruptedException interrupted) {
            terminateUninterruptibly(process);
            throw interrupted;

        } catch (IOException | TimeoutException | RuntimeException failure) {
            if (process.isAlive()) {
                try {
                    stopProcess(process);
                } catch (InterruptedException interrupted) {
                    terminateUninterruptibly(process);
                    interrupted.addSuppressed(failure);
                    throw interrupted;
                }
            }
            throw failure;
        }
    }

Two-phase process termination helper:

    static void stopProcess(Process process)
            throws InterruptedException {

        process.destroy();

        if (!process.waitFor(2, TimeUnit.SECONDS)) {
            process.destroyForcibly();
            process.waitFor();
        }
    }

`destroy()` requests that the process terminate; exact behavior depends on the OS and implementation. If the process does not exit within the grace period, `destroyForcibly()` requests forced termination. Afterward, you must still wait for the process to actually exit before reading the exit code or processing output files.

Checking file sizes every 100 ms is only a best-effort cap: the producer can write past the threshold between polls. If strict limits are required, add quotas at the filesystem/container/OS level or design byte-limited pipe pumps consuming stdout and stderr concurrently. Do not treat file-size polling as a hard quota mechanism.

If the producer spawns child processes or daemons, stopping the direct `Process` does not guarantee all descendants terminate. When a tool's contract permits spawning children, track the process tree and apply a dedicated termination policy; `ProcessHandle.descendants()` returns only a mutable snapshot.

The producer must also uphold a contract that once the main process exits, no child processes continue writing to `stdout.raw`. If a tool detaches background children, wait for the children to finish or use an OS supervisor/process group before treating the staging file as stable.

### Handling Interruption

If the thread waiting on the process is interrupted, terminate the process and wait for it to finish before propagating the interruption upward. Do not swallow `InterruptedException`.

    static void terminateUninterruptibly(Process process) {
        process.destroyForcibly();

        boolean interruptedAgain = false;

        while (process.isAlive()) {
            try {
                process.waitFor();
            } catch (InterruptedException ignored) {
                interruptedAgain = true;
                process.destroyForcibly();
            }
        }

        if (interruptedAgain) {
            Thread.currentThread().interrupt();
        }
    }

In orchestration code, when catching `InterruptedException`, you can temporarily clear the interrupt status via `Thread.interrupted()` to record a failed job status in the database, then restore the interrupt flag in `finally` before rethrowing. Only do this after the process has terminated and no further external waits remain.

## 7. Using Process.close() in JDK 26

Starting in JDK 26, `java.lang.Process` implements `Closeable` and `AutoCloseable`. It can be used with try-with-resources:

    Process process = builder.start();

    try (process) {
        int exitCode = waitForProducer(
                process,
                stdoutFile,
                stderrFile,
                Duration.ofMinutes(2),
                500L * 1024 * 1024,
                10L * 1024 * 1024
        );

        if (exitCode != 0) {
            throw new IOException(
                    "Producer exited with code " + exitCode
            );
        }
    }

`Process.close()` closes the reader/writer streams and waits for the process to terminate. If interrupted while waiting, `close` requests forced termination, continues waiting for the process to exit, and then restores the interrupt status. `close` is idempotent per the API.

In this example, stdout and stderr are redirected to files, so Java does not need to read pipes. If using pipes instead of redirection, consume all stream data before calling `close`. The API specifies that unread stream contents prior to EOF may be discarded on `close`. If you need the exit code, wait for the process to finish and obtain the exit code before closing.

Do not assume a process terminates automatically when no Java reference remains. Processes can continue running asynchronously; explicitly close them and verify their state.

## 8. Reading the Staging File and Copying with FileChannel

Only after the producer exits with code 0 is the stdout file treated as valid input. Open the source file read-only and open `artifact.part` with `CREATE_NEW` to avoid overwriting any other file.

While copying, compute SHA-256 over the exact bytes written. `FileChannel.read()` and `write()` may transfer fewer bytes than requested by the buffer; always loop until the buffer is completely written.

    record FileMetadata(long byteCount, String sha256) {}

    static FileMetadata copyAndHash(
            Path source,
            Path target,
            long maxBytes
    ) throws IOException, NoSuchAlgorithmException {

        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        ByteBuffer buffer = ByteBuffer.allocateDirect(64 * 1024);
        long total = 0;

        try (FileChannel input = FileChannel.open(
                    source,
                    StandardOpenOption.READ
             );
             FileChannel output = FileChannel.open(
                    target,
                    StandardOpenOption.CREATE_NEW,
                    StandardOpenOption.WRITE
             )) {

            while (true) {
                buffer.clear();

                int count = input.read(buffer);
                if (count < 0) {
                    break;
                }
                if (count == 0) {
                    continue;
                }

                total += count;
                if (total > maxBytes) {
                    throw new IOException("Artifact exceeds size limit");
                }

                buffer.flip();

                // Digest receives a read-only view so the position of the
                // buffer used for file writes is not modified.
                digest.update(buffer.asReadOnlyBuffer());

                while (buffer.hasRemaining()) {
                    output.write(buffer);
                }
            }

            output.force(true);
        }

        return new FileMetadata(
                total,
                HexFormat.of().formatHex(digest.digest())
        );
    }

`force(true)` requests flushing both file contents and associated metadata to the storage device. The strongest guarantees documented in the API apply to files residing on local storage; network filesystems do not provide the same guarantee. `force()` also applies only to modifications made through that `FileChannel` or specified associated streams/RandomAccessFiles, not arbitrary external process writes or memory-mapped buffers.

In this pipeline, the producer wrote to `stdout.raw`; `FileChannel` copies those contents to `artifact.part` and forces the target file. This makes the Java-managed artifact file ready for verification and publishing. If power-loss durability is required, inspect filesystem/storage semantics and directory-entry synchronization after rename; Java does not provide a portable mechanism to fsync parent directories across all operating systems.

SHA-256 detects unintended modifications when re-verifying an artifact. If an attacker can alter both the file and the checksum row in the database, a hash does not prove origin; use an HMAC or digital signature with protected keys if the threat model requires authenticity.

## 9. Publishing the File via Atomic Move

Once copying succeeds, the checksum is computed, and `force(true)` completes, rename the temporary file to the official file:

    Path finalFile = jobDirectory.resolve("artifact.bin");

    Files.move(
            partFile,
            finalFile,
            StandardCopyOption.ATOMIC_MOVE
    );

Keep source and target in the same job directory to avoid crossing filesystems. If the filesystem does not support atomic moves, `Files.move` may throw `AtomicMoveNotSupportedException`. For pipelines requiring that partial files never be exposed, fail and enter recovery; do not silently fall back to a regular copy while claiming atomicity.

The final file path is unique per job ID. Do not use `REPLACE_EXISTING` unless there is an explicit overwrite policy. If the destination file already exists, investigate whether it came from a previous run, a duplicate job ID, or non-application data.

An atomic move guarantees atomicity of the rename operation within the filesystem's capabilities; it does not form a joint transaction with the database and does not by itself guarantee directory-entry durability across all power-loss scenarios.

## 10. Updating READY via JDBC Transaction

Only after the final file exists should the database be updated to `READY`. The metadata update transaction must verify that exactly one `PROCESSING` row transitions:

    static void markReady(
            DataSource dataSource,
            UUID jobId,
            FileMetadata metadata,
            int exitCode
    ) throws SQLException {

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);

            try (PreparedStatement statement = connection.prepareStatement("""
                    UPDATE artifact_job
                       SET state = 'READY',
                           byte_count = ?,
                           sha256 = ?,
                           exit_code = ?,
                           updated_at = CURRENT_TIMESTAMP
                     WHERE job_id = ?
                       AND state = 'PROCESSING'
                    """)) {

                statement.setLong(1, metadata.byteCount());
                statement.setString(2, metadata.sha256());
                statement.setInt(3, exitCode);
                statement.setString(4, jobId.toString());

                int updated = statement.executeUpdate();
                if (updated != 1) {
                    throw new SQLException(
                            "Expected one PROCESSING row, updated=" + updated
                    );
                }

                connection.commit();

            } catch (SQLException | RuntimeException | Error failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }

The `WHERE state = 'PROCESSING'` condition prevents overwriting a state already changed by another worker. If the update count is 0, re-read the job state and investigate a race or retry; never assume the database recorded `READY`.

Do not hold a JDBC connection open while the producer is running or while copying large files. Open connections only for short transactions: creating the `PROCESSING` row, transitioning to `READY`, or transitioning to `FAILED`. This reduces connection hold time and lock duration.

## 11. Marking FAILED and Handling Errors

If the producer times out, returns a non-zero exit code, exceeds output limits, or `FileChannel` copy fails before publishing, update the status to `FAILED`:

    static void markFailed(
            DataSource dataSource,
            UUID jobId,
            String errorCode
    ) throws SQLException {

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);

            try (PreparedStatement statement = connection.prepareStatement("""
                    UPDATE artifact_job
                       SET state = 'FAILED',
                           error_code = ?,
                           updated_at = CURRENT_TIMESTAMP
                     WHERE job_id = ?
                       AND state = 'PROCESSING'
                    """)) {

                statement.setString(1, errorCode);
                statement.setString(2, jobId.toString());
                int updated = statement.executeUpdate();
                if (updated != 1) {
                    throw new SQLException("Could not mark job FAILED");
                }
                connection.commit();

            } catch (SQLException | RuntimeException | Error failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }

Store short error codes such as `PROCESS_TIMEOUT`, `PROCESS_EXIT_NONZERO`, `OUTPUT_LIMIT`, or `FILE_COPY_FAILED`. Avoid writing full command lines, environments, passwords, tokens, or stderr into the status table. Log files can be protected separately under a retention policy.

If updating to `FAILED` also fails because the database is unavailable, the row may remain in `PROCESSING`. This is why reconciliation must handle stale rows; never assume a catch block can always persist an error status.

## 12. Integrating Orchestration

Application-level orchestration can be written as follows. `insertProcessing`, `waitForProducer`, `copyAndHash`, `markReady`, and `markFailed` are the helpers presented above:

    static ArtifactResult runExport(
            DataSource dataSource,
            Path artifactRoot,
            UUID jobId,
            List<String> command,
            Duration timeout,
            long maxOutputBytes,
            long maxErrorBytes
    ) throws Exception {

        if (timeout.isZero() || timeout.isNegative()) {
            throw new IllegalArgumentException("timeout must be positive");
        }
        // Validate conversion before starting a native process.
        timeout.toNanos();
        if (maxOutputBytes < 0 || maxErrorBytes < 0) {
            throw new IllegalArgumentException("Output limits must be non-negative");
        }

        Path root = artifactRoot.toAbsolutePath().normalize();
        Files.createDirectories(root);

        Path jobDirectory = root.resolve(jobId.toString()).normalize();
        if (!jobDirectory.startsWith(root)) {
            throw new SecurityException("Invalid job directory");
        }

        Files.createDirectory(jobDirectory);

        Path rawFile = jobDirectory.resolve("stdout.raw");
        Path errorFile = jobDirectory.resolve("stderr.log");
        Path partFile = jobDirectory.resolve("artifact.part");
        Path finalFile = jobDirectory.resolve("artifact.bin");

        String relativePath = jobId + "/artifact.bin";

    // Caller must look up jobId beforehand to handle retries/duplicates.
    // This method only illustrates the execution path for a new job.

        try {
            insertProcessing(dataSource, jobId, relativePath);
        } catch (SQLException databaseFailure) {
            try {
                Files.deleteIfExists(jobDirectory);
            } catch (IOException cleanupFailure) {
                databaseFailure.addSuppressed(cleanupFailure);
            }
            throw databaseFailure;
        }

        boolean published = false;

        try {
            ProcessBuilder builder = new ProcessBuilder(command)
                    .directory(jobDirectory.toFile())
                    .redirectOutput(rawFile.toFile())
                    .redirectError(errorFile.toFile());

            Process process = builder.start();

            int exitCode;
            try (process) {
                // The producer receives no stdin data in this scenario.
                process.getOutputStream().close();

                exitCode = waitForProducer(
                        process,
                        rawFile,
                        errorFile,
                        timeout,
                        maxOutputBytes,
                        maxErrorBytes
                );
            }

            if (exitCode != 0) {
                throw new IOException(
                        "Producer exited with code " + exitCode
                );
            }

            FileMetadata metadata = copyAndHash(
                    rawFile,
                    partFile,
                    maxOutputBytes
            );

            Files.move(
                    partFile,
                    finalFile,
                    StandardCopyOption.ATOMIC_MOVE
            );
            published = true;

            // If commit outcome is uncertain, leave the row PROCESSING so
            // recovery can verify the file and database state later.
            markReady(dataSource, jobId, metadata, exitCode);

            try {
                Files.deleteIfExists(rawFile);
            } catch (IOException cleanupFailure) {
                System.err.println(
                        "Staging cleanup deferred for job " + jobId
                );
            }

            return new ArtifactResult(
                    jobId,
                    relativePath,
                    metadata.byteCount(),
                    metadata.sha256()
            );

        } catch (InterruptedException interrupted) {
            // InterruptedException cleared the interrupt status. Record FAILED
            // best-effort, then restore the interrupt flag.
            Thread.interrupted();

            try {
                if (!published) {
                    markFailed(dataSource, jobId, "INTERRUPTED");
                }
            } catch (SQLException databaseFailure) {
                interrupted.addSuppressed(databaseFailure);
            } finally {
                Thread.currentThread().interrupt();
            }

            throw interrupted;

        } catch (ClosedByInterruptException interruptedIo) {
            // FileChannel is interruptible; the channel may now be closed. Clear flag
            // temporarily to record FAILED and clean up part, then restore interrupt status.
            Thread.interrupted();

            try {
                if (!published) {
                    markFailed(dataSource, jobId, "INTERRUPTED_IO");
                    Files.deleteIfExists(partFile);
                }
            } catch (Exception cleanupFailure) {
                interruptedIo.addSuppressed(cleanupFailure);
            } finally {
                Thread.currentThread().interrupt();
            }

            throw interruptedIo;

        } catch (Exception failure) {
            // Guard against the case where the filesystem completed the rename
            // but the call reported an uncertain error; keep job for reconciliation.
            if (!published) {
                try {
                    published = Files.exists(finalFile);
                } catch (SecurityException checkFailure) {
                    failure.addSuppressed(checkFailure);
                }
            }

            if (!published) {
                try {
                    markFailed(
                            dataSource,
                            jobId,
                            failure.getClass().getSimpleName()
                    );
                } catch (SQLException databaseFailure) {
                    failure.addSuppressed(databaseFailure);
                }

                try {
                    Files.deleteIfExists(partFile);
                } catch (IOException cleanupFailure) {
                    failure.addSuppressed(cleanupFailure);
                }
            }

            // If file was published but markReady failed, keep PROCESSING
            // status for reconciliation rather than marking FAILED.
            throw failure;
        }
    }

    record ArtifactResult(
            UUID jobId,
            String relativePath,
            long byteCount,
            String sha256
    ) {}

This is an integration skeleton illustrating ordering and failure boundaries; add constructors/DataSource configuration, database-specific schema, logging, metrics, and retry policies for a real system. If an error occurs after the atomic move but before `READY` commits, the final file still exists and the row may remain `PROCESSING`. Do not delete that file inside the catch block, because the database commit might actually have succeeded while the client lost its connection before receiving confirmation.

### Note on Interruption During Process Wait

If `waitForProducer` is interrupted, it must stop the process before throwing `InterruptedException`. In real deployments, wrap waiting in a catch block calling `terminateUninterruptibly(process)` as shown earlier. Do not rely on `Process.close()` as the sole mechanism stopping the process if orchestration needs to record `FAILED` before exiting.

## 13. Why Aren't Files and the Database in the Same Transaction?

The filesystem and the JDBC database are two independent resource managers. A `Files.move(..., ATOMIC_MOVE)` call does not participate in a JDBC transaction. Regardless of the order in which you update the database and rename the file, there is always a window where a failure can happen:

| Failure point | File | Database | Recovery action |
|---|---|---|---|
| Before process finishes | Only staging stdout | PROCESSING | Stop process, mark FAILED or retry per idempotency |
| After process, before copy | Complete stdout.raw | PROCESSING | Verify exit code, then proceed to copy or re-run per policy |
| During copy | Incomplete artifact.part | PROCESSING | Delete partial part file, re-copy from raw |
| After force, before move | Complete artifact.part | PROCESSING | Verify checksum, then publish or re-copy |
| After atomic move, before DB commit | artifact.bin exists | PROCESSING | Reconciliation inspects file, recomputes hash, updates to READY |
| After DB commit, before client receives response | artifact.bin exists | READY | Client queries by job ID instead of creating a new job |
| File lost/corrupted after READY | Missing or checksum mismatch | READY | Mark CORRUPT/REPAIR; do not serve file as valid |

Do not claim end-to-end atomicity for the pipeline. This design is a durable stateful workflow with recovery capabilities. If distributed transactions between a database and storage are required, you need an appropriate transaction coordinator/protocol or storage architecture; a standalone JDBC commit cannot achieve that.

## 14. Reconciliation and Idempotency

A periodic worker scans for jobs stuck in `PROCESSING` past their expiration window. Before changing state, verify that no worker or process still owns the job. Use a lease/heartbeat in the database to prevent two workers from recovering the same job.

In production, extend the schema with `owner_id`, `lease_until`, `process_pid`, and process start time. A lease tells other workers when they may take over recovery; PID alone is only diagnostic data because operating systems reuse PIDs. To determine whether a process is still alive after an owner JVM crashes, cross-check start time and executable details from `ProcessHandle.Info`, or rely on an OS supervisor, container, or job object. Never infer ownership from PID alone.

Suggested recovery rules:

1. **PROCESSING, no final file, process dead:** inspect `stdout.raw` and exit metadata; resume copying if data is trustworthy, or re-run the producer if the command is idempotent.
2. **PROCESSING, `artifact.bin` present:** recompute size and SHA-256; if policy passes, transition to `READY` in a transaction; otherwise quarantine the file and flag for repair.
3. **READY, file present:** verify size/checksum per audit policy.
4. **READY, file missing or checksum mismatch:** do not serve the file; transition to `CORRUPT`/`REPAIR` through a controlled workflow.
5. **File present without a row:** treat as an orphan; quarantine or delete after a grace period and verification that no job is mid-commit.
6. **FAILED with `.part` file:** remove temporary files per retention policy; retain error logs for the investigation window.

Idempotency must be defined by business semantics. If the producer merely exports data from a read-only source, it can be re-run against the same snapshot/version. If the producer submits a payment, sends an email, or mutates another system, re-running can trigger duplicate side effects. Carry an idempotency key end-to-end, or separate artifact generation from non-idempotent side effects.

Never use file timestamps or file existence alone as proof that a job completed. Database state, checksums, and lease/ownership must all participate in the decision.

## 15. JDBC Lifecycle Management and Resource Closing Order

JDBC resources such as `Connection`, `PreparedStatement`, and `ResultSet` should all be closed with try-with-resources. Close in reverse order of opening: `ResultSet`, `Statement`, and then `Connection`.

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement =
                 connection.prepareStatement("SELECT state FROM artifact_job WHERE job_id = ?")) {

        statement.setString(1, jobId.toString());

        try (ResultSet resultSet = statement.executeQuery()) {
            if (resultSet.next()) {
                String state = resultSet.getString("state");
            }
        }
    }

For write transactions:

- Disable auto-commit before executing the group of statements.
- Commit only when every operation in the transaction succeeds.
- Roll back on failure.
- Close statements/result sets before the connection.
- Never leave a transaction open while a process runs or a large file is copied.
- Do not assume a connection pool automatically rolls back transactions in every situation if the application violates the contract.

JDBC 4.5 MR5 in JDK 26 adds `AutoCloseable` to `Array`, `Blob`, `Clob`, `NClob`, and `SQLXML`. If the pipeline stores LOBs, close them using try-with-resources and check whether the driver ties locators to the transaction/connection. Both driver and database must support the specific data types.

## 16. Resource Limits and Security

An export pipeline can exhaust disk space, connection pools, process slots, or log storage. Constrain each resource type:

| Resource | Safeguard |
|---|---|
| Process | Timeout, concurrent process cap, and termination when limits are exceeded |
| stdout artifact | Byte cap, filesystem quota, and retention |
| stderr log | Byte cap, file permissions, and deletion policy |
| FileChannel | Explicit closing; avoid holding channels/locks across transactions |
| Database | Pool size, acquisition timeout, query timeout, and short transactions |
| Disk | Free-space checks; clean up staging/orphans by age and state |
| Retry | Bounded retry count, backoff, and idempotency key |
| Command | Executable allowlist, separate arguments, minimal environment |
| Path | Fixed root, job UUID, normalization, and `startsWith(root)` check |

Never log passwords, access tokens, private keys, or full environments. Never build commands from a user-supplied string passed to a shell. If the process requires credentials, pass them via a secret manager or secure environment credential mechanism; avoid putting secrets on the command line where process inspection can observe them.

Set job directory permissions so only the required service account can read them. When serving artifacts, enforce user authorization at the database/application layer; an unguessable UUID is not an access control mechanism.

## 17. Integration Testing and Fault Injection

Run tests against a staging database and isolated filesystem:

| Test | How to trigger | Expected result |
|---|---|---|
| Success | Producer exits 0 and writes valid file | Artifact file has checksum; DB `READY` |
| Non-zero exit code | Producer returns error code | DB `FAILED`; no `READY` artifact |
| Timeout | Producer runs past deadline | Process terminated; DB `FAILED` |
| Oversized stdout | Producer writes beyond max bytes | Process stopped; job `FAILED`; not published |
| Oversized stderr | Producer spams logs | Process stopped; logs do not fill disk unboundedly |
| Copy failure | Disk full or permission denied | Not `READY`; part file cleaned up/reconciled |
| Unsupported atomic move | Use filesystem lacking `ATOMIC_MOVE` | No silent fallback; job stays recoverable |
| DB insert failure | Stop database before creating `PROCESSING` | Producer is not launched |
| DB commit `READY` failure | Drop DB after file is published | File retained; `PROCESSING` row picked up by reconciliation |
| Process interruption | Interrupt worker while waiting | Process stopped, status recorded best-effort |
| Duplicate job ID | Submit same idempotency key twice | Producer not run twice; existing job status returned |
| Corrupt artifact | Flip one byte after publish | Checksum mismatch; file not served as valid |
| Crash recovery | Kill JVM at each state boundary | Recovery classifies staging, final file, and DB row properly |

Do not test only the happy path. Failures after the atomic move and during commit are where orphaned files or inconsistent status rows most readily appear.

## 18. Observability and Operations

Log with job ID to correlate events across processes, files, and the database. Useful fields:

- Job ID and state transitions.
- Process PID, allowlisted executable name, and exit code.
- Execution duration, timeout, and stdout/stderr byte counts.
- Artifact relative path, byte count, and SHA-256.
- Timings for copy, force, atomic move, and JDBC commit.
- SQLState/vendor code on JDBC failures.
- Retry counts and reconciliation outcomes.

Do not log sensitive artifact data or stdout contents merely for debugging convenience. Track aggregate metrics:

- Counts of `PROCESSING`/`READY`/`FAILED` jobs and overdue `PROCESSING` jobs.
- Concurrent processes, timeouts, and non-zero exit codes.
- Total staging/final bytes, free disk space, and orphan counts.
- JDBC connection wait time, transaction duration, rollbacks, and commit failures.
- Checksum mismatches and reconciliation success/failure counts.

If `PROCESSING` jobs keep climbing, the producer may be hanging, process cleanup may be failing, database commits may not be completing, or the reconciliation worker may not be running. Do not simply raise timeouts before identifying the root cause.

## 19. Practice Workflow

1. Create the `artifact_job` table in a staging database.
2. Create an artifact root with restricted access permissions.
3. Choose a test producer with deterministic output and controllable exit codes.
4. Generate a job UUID and commit the `PROCESSING` row via JDBC.
5. Launch the producer with `ProcessBuilder` and redirect stdout/stderr into the job directory.
6. Enforce timeout, output limits, and exit code checking.
7. Read `stdout.raw` with `FileChannel`, compute SHA-256, and write `artifact.part`.
8. Call `force(true)`, close the channel, and atomically move to `artifact.bin`.
9. Open a short JDBC transaction, update to `READY`, and commit.
10. Verify the file, size, checksum, and database row.
11. Test error exit codes, timeouts, oversized output, disk errors, and DB commit failures.
12. Implement reconciliation for overdue `PROCESSING` jobs and orphan files.
13. Test shutdown while a process is running and while a JDBC transaction is open.
14. Re-run on the exact JDK/vendor, filesystem, and JDBC driver of the deployment environment.

## 20. Pre-Production Checklist

- [ ] Commands are constructed from an allowlist of executables/arguments, never concatenated into shell strings from input.
- [ ] Processes have timeouts, output caps, and clear termination policies.
- [ ] stdout/stderr are redirected or consumed concurrently to prevent pipe deadlocks.
- [ ] Process exit is awaited and exit code checked before accepting output.
- [ ] `Process.close()` is used on JDK 26 after required data has been read.
- [ ] Staging/final files stay under an application-managed root.
- [ ] `FileChannel` handles partial reads/writes and is closed explicitly.
- [ ] SHA-256 is computed over the actual bytes written.
- [ ] `force(true)` is used appropriately; local vs. network filesystem limitations are understood.
- [ ] Atomic move is verified on the target filesystem; no silent fallback if atomicity is required.
- [ ] JDBC transactions commit/roll back explicitly; connections are not held during long-running process/file I/O.
- [ ] `READY` is committed only after the artifact has been published.
- [ ] Failures after publish and before commit are handled via reconciliation rather than blindly deleting files.
- [ ] Job IDs have a unique constraint and retries follow an idempotency policy.
- [ ] Cleanup policies exist for `.part`, `stdout.raw`, `stderr.log`, and orphans.
- [ ] Tests cover interruption, timeouts, duplicate requests, DB outages, and crash recovery.

## 21. API Status and JDK Compatibility

| API/feature | Status | Notes |
|---|---|---|
| ProcessBuilder / Process.waitFor / destroy | Stable | Used to create, wait for, and terminate processes |
| Process.close() | Stable, Since 26 | Closes streams and waits for process exit |
| FileChannel / force / transferTo | Stable | Available from earlier JDKs; semantics depend on filesystem/storage |
| JDBC Connection / transaction / PreparedStatement | Stable | Transaction and driver semantics require testing |
| JDBC 4.5 MR5 | Standard API in JDK 26 | Optional features still depend on driver/database |
| try-with-resources / AutoCloseable | Stable | Closes resources in reverse order |
| Virtual threads | Stable since JDK 21 | Usable for I/O orchestration; still bound process/DB/disk separately |

No preview flags are needed for this lesson's examples. When upgrading to JDK 27, re-verify JDBC drivers, providers, and runtime support against the vendor's official compatibility matrix; do not use internal APIs or preview dependencies for resource management.

## Official Documentation

- [Java SE 26 API — Process](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Process.html): `Process.close()`, streams, `waitFor`, `exitValue`, and process termination; `close` added in JDK 26.
- [Java SE 26 API — ProcessBuilder](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ProcessBuilder.html): command, working directory, environment, and stdout/stderr redirection.
- [Java SE 26 API — ProcessHandle](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ProcessHandle.html): PID, children, descendants, and process tree inspection.
- [Java SE 26 API — FileChannel](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/FileChannel.html): positional I/O, transfers, `force`, file locks, and channel semantics.
- [Java SE 26 API — Files](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html): directory creation, move, atomic move, and file operations.
- [Java SE 26 API — Connection](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/Connection.html): auto-commit, commit, rollback, and close.
- [Java SE 26 API — PreparedStatement](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/PreparedStatement.html): parameter binding and parameterized statement execution.
- [Java SE 26 API — DataSource](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/javax/sql/DataSource.html): acquiring connections from a data source.
- [Java SE 26 API — java.sql package](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/package-summary.html): JDBC 4.5 MR5 and standard updates in JDK 26.
- [Java SE 26 API — AutoCloseable](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/AutoCloseable.html): `close` contract and try-with-resources.
- [Oracle — JDK 26 Release Notes](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html): `Process` `AutoCloseable` and JDBC 4.5 updates.
- [Java SE 26 API — MessageDigest](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/MessageDigest.html): computing SHA-256 digests for integrity verification.

This lab uses `Process` to control external programs, `FileChannel` to produce checksummed and forced artifacts, and JDBC to persist transactional state. The design does not assume the filesystem and database commit simultaneously; the `PROCESSING` state paired with reconciliation recovers from timeouts, I/O failures, or mid-step crashes.
