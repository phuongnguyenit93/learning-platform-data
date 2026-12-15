# Verifying New Library APIs with Invalid and Boundary Inputs

> **Lesson scope:** Java 14 → **Hands-On Practice** → **Verifying New Library APIs with Invalid and Boundary Inputs**. In Java 14, **JFR Event Streaming (JEP 349)** and **Non-Volatile Mapped Byte Buffers (JEP 352)** introduced APIs highly worthwhile to test thoroughly. This lesson uses **Java 17+** to run examples as a stable baseline: records were previewed in Java 14 and **standardized in Java 16**. The demonstrated APIs remain supported in modern JDK docs, with no preview or legacy flags.

## 1. What Must Be Proven When Testing an API

Calling an API with valid inputs and seeing no errors tests only the **happy path**. A rigorous test suite must also verify:

- **Valid data:** creating records, reading/writing mapped buffers, recording JFR events.
- **Invalid data:** `null`, empty/whitespace strings, negative numbers, excessive lengths, insufficient read/write permissions.
- **Boundary data:** minimum/maximum valid values, just outside bounds, empty buffers, final valid indices.
- **State:** starting a stream once succeeds; starting it again is rejected.
- **System capability:** a mapping mode may be syntactically valid yet unsupported by the OS or filesystem.
- **Asynchrony:** JFR events may flush after a delay rather than reaching callbacks instantaneously.
- **Cleanup:** files, channels, and recordings must be closed and removed cleanly.

Every test needs an **oracle**: you know beforehand what is valid, invalid, or **unavailable in the current environment**, before running the code. Seeing "some exception occurred" is not enough to call a negative test PASS.

### APIs used in this lesson

| API | Milestone | Purpose | Risks to test |
| --- | --- | --- | --- |
| `jdk.jfr.consumer.RecordingStream` | JDK 14, JEP 349 | Consume JFR events from the running JVM | Negative config values, repeated start, async |
| `jdk.nio.mapmode.ExtendedMapMode` | JDK 14, JEP 352 | `READ_WRITE_SYNC` for non-volatile mapped files | Unsupported platform/FS-DAX |
| `FileChannel.map`, `MappedByteBuffer` | Pre-existing NIO API, current | Map files and access memory byte regions | Offset/length, buffer bounds, read-only |
| `record` | Preview Java 14; **final Java 16** | Shallowly immutable request data model | Null, blank, numeric bounds, normalized equality |
| `jdk.jfr.Recording`, `RecordingFile` | Current JFR API | Record and read JFR files | Event payload/type; do not confuse with callbacks |

This is an exercise in **verifying libraries in modern Java applications**, not a claim that every API above originated strictly in Java 14.

## 2. Partitioning Test Data Classes

Suppose an application API accepts `Request(String code, int size)`. Rules:

- `code` must be non-`null` and have at least one character after `strip()`.
- `size` lies in the closed interval **[1, 4096]**.
- When valid, the constructor stores `code` with leading/trailing whitespace stripped.

| Input | Equivalence class | Expected outcome |
| --- | --- | --- |
| `("ABC",20)` | Normal valid input | Record created |
| `(" A ",1)` | Lower bound and normalization | `code="A", size=1` |
| `("A",4096)` | Valid upper bound | Record created |
| `("A",0)` | Just below lower bound | `IllegalArgumentException` |
| `("A",-1)` | Negative number | `IllegalArgumentException` |
| `("A",4097)` | Just above upper bound | `IllegalArgumentException` |
| `("A",Integer.MAX_VALUE)` | Extreme large value | `IllegalArgumentException` per domain rules |
| `(null,1)` | Null reference | `NullPointerException` |
| `("",1)` | Empty string | `IllegalArgumentException` |
| `(" \t ",1)` | Whitespace-only | `IllegalArgumentException` |

Values **bound - 1, bound, bound + 1** are especially effective at catching off-by-one bugs. Still, do not test boundaries alone: include mid-range values, Unicode inputs, and multi-attribute combinations as needed.

### Never teach "zero is always invalid"

For `Request`, size `0` is invalid due to **application rules**. Yet `FileChannel.map(..., 0)` can be valid and produce a 0-byte buffer; `RecordingStream.setMaxSize(0)` means **unlimited storage size**. A test may judge validity only against **the contract of the specific method called**.

## 3. Negative Tests Must Identify the Exact Error Type

Common mistake:

~~~java
try {
    new Request("A", 0);
} catch (Exception ignored) {
    System.out.println("PASS");
}
~~~

This is an **non-standalone illustrative snippet**. It can print PASS if an **unrelated** exception is thrown, and fails to report failure if the call unexpectedly succeeds.

A sound test must:

1. Execute an action predicted to be rejected.
2. If **no exception** is thrown, throw `AssertionError`.
3. If an exception of a **different type** is thrown, fail and report the actual class.
4. Accept only the expected exception class (or contract-allowed subtype).
5. Avoid asserting exact message wording unless the message itself is part of the published API contract.

This lesson uses `expect(...)` to enforce this. All other invariant checks use `require(...)`, throwing `AssertionError` **without depending on the `-ea` JVM flag**. Java `assert` is disabled by default unless `java -ea` is passed.

## 4. Understanding Exact Boundaries Before Coding

### 4.1. Records: validation enforced by constructors

`record Request(String code, int size)` does not validate null/size automatically. Its compact canonical constructor writes:

- `Objects.requireNonNull(code)` checks for null.
- `strip()` removes leading and trailing characters classified by Java as whitespace.
- `code.isEmpty()` rejects strings that become empty after normalization.
- `size < 1 || size > 4096` rejects out-of-range sizes.

Because the record stores normalized component fields, `new Request(" X ", 1)` and `new Request("X", 1)` share equal equality and hash codes. That comes from the **constructor**, not automatically from every record.

### 4.2. `FileChannel` mapping: valid sizes and byte widths

Per current `FileChannel.map(MapMode, long, long)` Javadoc:

- `position` must be non-negative.
- `size` must be non-negative and at most `Integer.MAX_VALUE` for the overload returning `MappedByteBuffer`.
- `READ_ONLY` requires a readable channel; `READ_WRITE` requires **readable and writable**.
- Buffers from `READ_ONLY` cannot be written to.
- `size = 0` can return a mapped buffer with capacity 0.
- Behavior when mapping past EOF is **not specified portably**; avoid using it as a test oracle.

On a **16-byte** file, `getInt(index)` reads **4 bytes**. The last valid index is **12** because bytes 12, 13, 14, and 15 are needed. `getInt(13)` reaches past `limit = 16` and must throw `IndexOutOfBoundsException`. This is a decisive off-by-one test.

| Test | Outcome |
| --- | --- |
| `putInt(0,123)`, `putInt(12,456)` and read back | PASS |
| `map(...,-1,4)` | `IllegalArgumentException` |
| `map(...,0,-1)` | `IllegalArgumentException` |
| `map(...,0,(long)Integer.MAX_VALUE+1)` | `IllegalArgumentException` |
| `getInt(13)` on a buffer with limit 16 | `IndexOutOfBoundsException` |
| `map(READ_ONLY,16,0)` | `capacity=0` |
| `put(0,byte)` on read-only buffer | `ReadOnlyBufferException` |
| Map `READ_WRITE` on `READ`-only channel | `NonWritableChannelException` |

Notice the two permission layers: a **non-writable channel** differs from a **read-only buffer**. Though both fail, they throw distinct exception classes.

### 4.3. JFR `RecordingStream`: settings and lifecycle

`RecordingStream` (JDK 14+) provides:

- `setMaxAge(Duration)`: **negative `Duration`** is invalid → `IllegalArgumentException`.
- `setMaxSize(long)`: negative values are invalid → `IllegalArgumentException`; `0` means unlimited.
- `startAsync()`: starts asynchronously; **calling start a second time** while running → `IllegalStateException`.
- `onEvent(name, callback)`: receives events when data is processed.
- `close()`/try-with-resources: closes the stream when done.

Do not assert that a callback has definitely executed after `Thread.sleep(250)`: JFR events use batching and flushing. The main program tests stream **lifecycle**; payload verification is performed separately using `Recording`/`RecordingFile`.

### 4.4. NVM: capability limits vs. bad-data errors

`ExtendedMapMode.READ_WRITE_SYNC` exists in the API since JDK 14 and requires environment support. On Linux, SYNC mapping involves `MAP_SYNC`/`MAP_SHARED_VALIDATE`, DAX-capable backing storage, and a supporting filesystem and file.

- `IllegalArgumentException` on a negative offset is a **PASS negative input test**.
- `UnsupportedOperationException` with `READ_WRITE_SYNC` typically means the **mode is unsupported by the implementation**.
- `IOException` indicates filesystem/OS/device/I/O inability to fulfill the request; inspect the cause.
- A successful SYNC map on one file proves only **that path supports it**, not all files or crash recovery.
- An ordinary NVMe SSD does not automatically provide **byte-addressable persistent memory**.

When `READ_WRITE_SYNC` is unsupported, never silently fall back to `MapMode.READ_WRITE` and report "NVM-SYNC PASS". If business logic allows fallback, explicitly document the changed durability semantics and re-test against that contract.

## 5. Standalone Runnable Java 17+ Program

This test suite integrates record validation, NIO boundary/permission checks, JFR settings/lifecycle, and custom event payloads. Test data resides strictly in **temporary files** created by the program itself.

**File: `ApiBoundaryChecks.java`**

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.MappedByteBuffer;
import java.nio.ReadOnlyBufferException;
import java.nio.channels.FileChannel;
import java.nio.channels.NonWritableChannelException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.time.Duration;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicInteger;
import jdk.jfr.Event;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;
import jdk.jfr.consumer.RecordingStream;
import jdk.nio.mapmode.ExtendedMapMode;

public class ApiBoundaryChecks {
    record Request(String code, int size) {
        Request {
            code = Objects.requireNonNull(code, "code").strip();
            if (code.isEmpty()) throw new IllegalArgumentException("blank code");
            if (size < 1 || size > 4096) throw new IllegalArgumentException("size");
        }
    }

    @Name("lab.ValidationEvent")
    static class ValidationEvent extends Event {
        int size;
    }

    @FunctionalInterface
    interface ThrowingAction { void run() throws Exception; }

    static void require(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    static void expect(String name, Class<? extends Throwable> type,
                       ThrowingAction action) {
        try {
            action.run();
            throw new AssertionError(name + " did not throw " + type.getSimpleName());
        } catch (AssertionError bad) {
            throw bad;
        } catch (Throwable actual) {
            if (!type.isInstance(actual)) {
                throw new AssertionError(name + ": got " + actual.getClass().getName(),
                        actual);
            }
            System.out.println(name + "=" + actual.getClass().getSimpleName());
        }
    }

    public static void main(String[] args) throws Exception {
        require(new Request(" X ", 1).equals(new Request("X", 1)),
                "normalization");
        require(new Request("max", 4096).size() == 4096,
                "maximum valid size");
        System.out.println("recordBoundaries=PASS");
        expect("nullCode", NullPointerException.class,
                () -> new Request(null, 1));
        expect("blankCode", IllegalArgumentException.class,
                () -> new Request(" \t ", 1));
        expect("zeroSize", IllegalArgumentException.class,
                () -> new Request("x", 0));
        expect("negativeSize", IllegalArgumentException.class,
                () -> new Request("x", -1));
        expect("aboveMax", IllegalArgumentException.class,
                () -> new Request("x", 4097));

        Path file = Files.createTempFile("api-boundary-", ".bin");
        try {
            Files.write(file, new byte[16]);
            try (FileChannel channel = FileChannel.open(file,
                    StandardOpenOption.READ, StandardOpenOption.WRITE)) {
                MappedByteBuffer mapped = channel.map(
                        FileChannel.MapMode.READ_WRITE, 0, 16);
                mapped.putInt(0, 123);
                mapped.putInt(12, 456);
                mapped.force(12, Integer.BYTES);
                require(mapped.getInt(0) == 123 && mapped.getInt(12) == 456,
                        "mapping valid endpoints");
                System.out.println("mappedEdges=PASS");
                expect("negativeMapOffset", IllegalArgumentException.class,
                        () -> channel.map(FileChannel.MapMode.READ_WRITE, -1, 4));
                expect("negativeMapLength", IllegalArgumentException.class,
                        () -> channel.map(FileChannel.MapMode.READ_WRITE, 0, -1));
                expect("tooLargeMap", IllegalArgumentException.class,
                        () -> channel.map(FileChannel.MapMode.READ_WRITE,
                                0, (long) Integer.MAX_VALUE + 1));
                expect("pastLastInt", IndexOutOfBoundsException.class,
                        () -> mapped.getInt(13));
                MappedByteBuffer empty = channel.map(
                        FileChannel.MapMode.READ_ONLY, 16, 0);
                require(empty.capacity() == 0, "zero-length mapping");
                System.out.println("emptyMapCapacity=" + empty.capacity());
            }
            try (FileChannel ro = FileChannel.open(file, StandardOpenOption.READ)) {
                MappedByteBuffer readOnly = ro.map(
                        FileChannel.MapMode.READ_ONLY, 0, 16);
                expect("modifyReadOnly", ReadOnlyBufferException.class,
                        () -> readOnly.put(0, (byte) 1));
                expect("mapWriteOnReadOnly", NonWritableChannelException.class,
                        () -> ro.map(FileChannel.MapMode.READ_WRITE, 0, 16));
            }

            // DAX/NVM probe: only result on current path, not portable PASS.
            try (FileChannel channel = FileChannel.open(file,
                    StandardOpenOption.READ, StandardOpenOption.WRITE)) {
                try {
                    MappedByteBuffer sync = channel.map(
                            ExtendedMapMode.READ_WRITE_SYNC, 0, 16);
                    sync.put(0, (byte) 5);
                    sync.force(0, 1);
                    System.out.println("nvmSyncMap=SUPPORTED");
                } catch (UnsupportedOperationException | IOException e) {
                    System.out.println("nvmSyncMap=UNAVAILABLE:" +
                            e.getClass().getSimpleName());
                }
            }
        } finally {
            try {
                Files.deleteIfExists(file);
            } catch (IOException ex) {
                file.toFile().deleteOnExit();
                System.err.println("tempFileDeferredCleanup=" +
                        ex.getClass().getSimpleName());
            }
        }

        try (RecordingStream stream = new RecordingStream()) {
            expect("negativeMaxAge", IllegalArgumentException.class,
                    () -> stream.setMaxAge(Duration.ofSeconds(-1)));
            expect("negativeMaxSize", IllegalArgumentException.class,
                    () -> stream.setMaxSize(-1));
            stream.setMaxAge(Duration.ofSeconds(5));
            stream.enable(ValidationEvent.class).withoutThreshold();
            AtomicInteger observed = new AtomicInteger();
            stream.onEvent("lab.ValidationEvent", e -> observed.incrementAndGet());
            stream.startAsync();
            expect("startTwice", IllegalStateException.class, stream::startAsync);
            ValidationEvent event = new ValidationEvent();
            event.size = 1;
            event.commit();
            Thread.sleep(250);
            System.out.println("jfrStreamLifecycle=PASS");
            // observed count not asserted: streaming is asynchronous.
        }

        Path jfr = Files.createTempFile("api-boundary-", ".jfr");
        try {
            try (Recording rec = new Recording()) {
                rec.enable(ValidationEvent.class).withoutThreshold();
                rec.start();
                ValidationEvent e = new ValidationEvent();
                e.size = 4096;
                e.commit();
                rec.stop();
                rec.dump(jfr);
            }
            long count = RecordingFile.readAllEvents(jfr).stream()
                    .filter(e -> e.getEventType().getName()
                            .equals("lab.ValidationEvent"))
                    .filter(e -> e.getInt("size") == 4096)
                    .count();
            require(count >= 1, "JFR event data must be present");
            System.out.println("jfrRecordingData=PASS");
        } finally {
            Files.deleteIfExists(jfr);
        }
        System.out.println("ALL_CHECKS_PASSED");
    }
}
~~~

### 5.1. How to run

~~~bash
javac --release 17 --add-modules jdk.nio.mapmode -encoding UTF-8 ApiBoundaryChecks.java
java --add-modules jdk.nio.mapmode ApiBoundaryChecks
~~~

`--add-modules jdk.nio.mapmode` is needed for classpath execution using `ExtendedMapMode` from the **JDK-specific** module. When building a custom runtime image, confirm both `jdk.jfr` and `jdk.nio.mapmode` are included. `--enable-preview` is not required.

### 5.2. Verified stdout on Windows/JDK 24

~~~text
recordBoundaries=PASS
nullCode=NullPointerException
blankCode=IllegalArgumentException
zeroSize=IllegalArgumentException
negativeSize=IllegalArgumentException
aboveMax=IllegalArgumentException
mappedEdges=PASS
negativeMapOffset=IllegalArgumentException
negativeMapLength=IllegalArgumentException
tooLargeMap=IllegalArgumentException
pastLastInt=IndexOutOfBoundsException
emptyMapCapacity=0
modifyReadOnly=ReadOnlyBufferException
mapWriteOnReadOnly=NonWritableChannelException
nvmSyncMap=UNAVAILABLE:UnsupportedOperationException
negativeMaxAge=IllegalArgumentException
negativeMaxSize=IllegalArgumentException
startTwice=IllegalStateException
jfrStreamLifecycle=PASS
jfrRecordingData=PASS
ALL_CHECKS_PASSED
~~~

In actual execution: **compile exit 0, run exit 0**, and all assertions passed. The `nvmSyncMap` line is **device/OS/filesystem-dependent**: elsewhere it may read `SUPPORTED`, `UNAVAILABLE:IOException`, or another diagnostic. Do not assert the entire stdout verbatim as a portable contract. Some OSes disallow deleting still-mapped files immediately, so stderr may print `tempFileDeferredCleanup`; the program registers `deleteOnExit()` to clean up on process exit.

## 6. Explaining the Results: Four Distinct Groups

### 6.1. Records and exception types

- `recordBoundaries=PASS`: lower bound 1 and upper bound 4096 succeed, normalization yields equal records.
- `nullCode=NullPointerException`: `Objects.requireNonNull` catches missing reference.
- `blankCode=IllegalArgumentException`: non-null string becomes empty after `strip`.
- `zeroSize`, `negativeSize`, `aboveMax`: all trigger `size < 1 || size > 4096`.

Using `record` does not automate validation; explicit rules in the compact constructor govern behavior. With Unicode inputs, note that `String.strip()` uses Java's definition of whitespace and does not remove every invisible control character.

### 6.2. Mapped files: enough bytes and enough permissions

- `mappedEdges=PASS`: tests reading and writing the first and last 4 bytes.
- `pastLastInt` throws `IndexOutOfBoundsException` at index 13 even though 13 < limit 16, because `getInt` reads through byte 16.
- `negativeMapOffset`, `negativeMapLength`, and `tooLargeMap` are rejected by preconditions.
- `emptyMapCapacity=0` shows zero-length mappings differ from negative errors.
- `modifyReadOnly` checks the **buffer's** read-only protection.
- `mapWriteOnReadOnly` checks the **channel's** write permission.

`MappedByteBuffer.force(12, 4)` flushes modifications per mapping semantics, not as an atomic transaction. Avoid truncating mapped regions and asserting a fixed OS-specific exception, as Javadoc notes platform-dependent/unspecified behavior.

### 6.3. JFR: configuration validation vs. callback delivery

`negativeMaxAge` and `negativeMaxSize` are stable negative tests per Javadoc. `startTwice` verifies lifecycle state.

However, `RecordingStream` is asynchronous; **do not** assert that a callback received an event right after `Thread.sleep(250)`. A JVM may flush slower while remaining compliant. Payload verification uses `Recording` + `RecordingFile` to confirm a `lab.ValidationEvent` with `size=4096`.

Never conclude "the streaming callback ran" just from `jfrRecordingData=PASS`: those are **two separate tests**. To test live callbacks reliably, use `CountDownLatch`, a timeout, callback error capture, and proper stream closing.

### 6.4. NVM: unavailability does not mean invalid data

`nvmSyncMap=UNAVAILABLE:UnsupportedOperationException` confirms that the test file's path **does not support** `READ_WRITE_SYNC`. The code accurately reports the capability probe rather than falsely claiming NVM worked.

When business requirements **mandate** SYNC mapping, this status must **fail the integration/release gate**. In a portable unit test suite, it is a documented capability status, not a failure of null/size/`FileChannel` tests.

On Linux, testing real NVM requires files placed on **DAX-capable storage** with DAX active on the filesystem/file. Because the example calls `Files.createTempFile(prefix, suffix)` in the default temporary directory, it **does not automatically test a dedicated PMEM mount**. For hardware tests, pass `Files.createTempFile(targetDirectory, ...)` targeting the actual deployment filesystem.

## 7. Testing Bad Data and API States During Library Development

When your team designs a new API, first list **states and preconditions**:

| Scope | Positive test | Negative test |
| --- | --- | --- |
| String values | Valid code after normalization | `null`, empty, whitespace-only |
| Numbers | 1, mid-range, 4096 | 0, negative, 4097, extreme values |
| Buffer indices | 0, index 12 for `getInt` | Index -1, index 13 at limit 16 |
| File mapping | `READ_WRITE` on READ+WRITE channel | `READ_WRITE` on READ-only channel |
| Buffer permission | Read `READ_ONLY` buffer | Write `READ_ONLY` buffer |
| JFR config | `setMaxAge(5s)`, `setMaxSize(0)` | Negative duration, negative size |
| JFR lifecycle | Start once, close properly | Start twice |
| JFR payload | Record event and read exact fields back | Wrong field/type; missing event |
| SYNC NVM | Map on genuinely supporting file/FS | Unsupported implementation, permission/I/O |

**The "catch any Exception" trap:** a negative test expecting `IllegalArgumentException` must never PASS when an unrelated `IOException` occurs. Tests must separate input violations, resource failures, and environment limitations.

**The "hardcode error message" trap:** Javadoc usually specifies the exception class, not exact punctuation in messages. Verbatim message comparisons cause false failures across JDK upgrades.

**The "console print only" trap:** `println` lines do not mark failures. Use `require`/JUnit assertions and non-zero exit codes whenever invariants fail.

**The "Java `assert` always runs" trap:** `assert` is normally off by default. The demo uses `require`, explicitly throwing `AssertionError` without needing `-ea`.

## 8. Extended Testing: Property-Based and Boundary Inputs

Useful invariants to check:

1. For every `size` in `[1, 4096]`, `Request("A", size)` succeeds and its accessor returns `size`.
2. For every `size <= 0` or `size > 4096`, the constructor rejects with the exact exception type.
3. For valid code pairs differing in outer whitespace, normalized records have consistent `equals` and `hashCode`.
4. For a mapped buffer of limit 16, `getInt(index)` succeeds for `0..12` and fails for `13..16`.
5. `RecordingStream.setMaxSize(0)` succeeds per its unlimited semantics.
6. On an already-started `RecordingStream`, a second `startAsync` call is rejected.
7. For recorded and read-back JFR events, payload field names, types, and values match.
8. For NVM capability probes, unsupported modes never silently fall back and report supported.

### Testing overflow without allocating gigantic files

`(long) Integer.MAX_VALUE + 1` tests the `FileChannel.map` overload returning `MappedByteBuffer`; this value violates the size contract and is rejected before allocating a huge mapping.

In custom APIs, avoid overflow in `offset + length`: after confirming non-negativity and `length <= capacity`, check `offset > capacity - length` instead of an addition that could overflow.

### Generating controlled input combinations

Additional cases include `Integer.MIN_VALUE`/`MAX_VALUE`, Unicode whitespace, empty files, index -1, size 0, directories vs. regular files, missing write permissions, already-closed channels, and callback timeouts. Not all OS-involved cases have portable exceptions. Base assertions **on the exact overload's Javadoc** and document limitations.

Never fuzz against production data files; use sandboxes, temp directories, timeouts, RAM limits, and teardown cleanup.

## 9. Classifying Results in CI/CD

| Case | Runner | What PASS means |
| --- | --- | --- |
| Record/exception/bounds | JDK 17+ | Return values and exceptions match contract |
| FileChannel/ByteBuffer | JDK + writable filesystem | Correct bytes, indices, and permissions |
| JFR lifecycle | Full JDK with `jdk.jfr` | Proper start/settings behavior |
| JFR payload | Full JDK with JFR | Read-back file has expected event and fields |
| SYNC capability probe | JDK with `jdk.nio.mapmode` | Accurately reports SUPPORTED/UNAVAILABLE |
| NVM business integration | Host with real FS-DAX + PMEM | SUPPORTED is mandatory |
| Crash durability | Dedicated testbed | Data recovers properly per protocol |

**Do not collapse everything into one PASS.** Printing `ALL_CHECKS_PASSED` means all **suite assertions** passed; it **does not** certify SYNC mapping works. If the product requires NVM, a **separate release gate** must reject `UNAVAILABLE`.

Record `caseName`, `expectedClass`, `actualClass`, `jdkVersion`, `OS`, `filesystem`, `moduleFlags`, `elapsedTime`, `cleanupStatus`, and status `PASS/FAIL/UNAVAILABLE/SKIPPED/BLOCKED`. For callback tests, also log event settings, timeouts, observed counts, and callback errors. Endless retries do not fix an asynchronous oracle missing proper synchronization.

### Avoiding operational risks in tests

- Use temporary files and `try-with-resources`; never truncate or overwrite real files.
- Never log credentials, tokens, or sensitive data into JFR recordings.
- Never run stress or power-fail tests on production hosts.
- When mapped files remain alive and cannot delete immediately, log deferred cleanup.
- Never leave JFR streams running unboundedly or storing unlimited recordings.
- Never pass unauthorized `--add-modules` or JVM flags in restricted environments.
- When upgrading JDKs, re-run the entire negative/boundary suite; do not assume hardware probe results stay identical.

## 10. Common Pitfalls to Avoid

| Misconception | Reality |
| --- | --- |
| "The API exists in the JDK, so the machine supports SYNC NVM." | Module presence does not guarantee OS/device/filesystem support. |
| "Zero is invalid in every method." | Depends on contract; `setMaxSize(0)` is valid. |
| "Any exception means the negative test passed." | Only the predetermined exception class/cause counts. |
| "No exception means success." | Also assert return values, side effects, and state. |
| "`getInt(13)` fits in 16 bytes." | `getInt` reads four bytes; the last valid start is 12. |
| "READ-only channel equals READ-only buffer." | Two distinct objects and exception classes. |
| "Mapping past EOF grows files identically on all OSes." | Javadoc makes no portable guarantee. |
| "Right after JFR commit, the callback has already received it." | Batching occurs; tests need synchronization. |
| "JFR recording file presence proves the stream callback ran." | Those are two distinct tests. |
| "SYNC unavailable means all Java APIs are broken." | It may simply mean no DAX/PMEM hardware/FS exists. |
| "`MapMode.READ_WRITE` fallback equals SYNC." | Persistence semantics differ. |
| "Records were final in Java 14." | Java 14 was preview; finalization was Java 16. |
| "`force()` creates an atomic transaction." | Flushing differs from crash consistency. |
| "Java `assert` is always enabled by default." | Requires `-ea`, or use `require`/JUnit. |

## 11. QA Checklist and Exercises

**Checklist:**

- [ ] Use only APIs valid in modern JDKs; track exact preview/final milestones.
- [ ] Define clear contracts and **test oracles** for every input.
- [ ] Cover happy paths, null, blank, min/max, just-outside bounds, negatives, zero, and overflow where relevant.
- [ ] Negative tests assert **exact exception classes** without masking unrelated errors.
- [ ] Test both `FileChannel` and mapped buffer permissions.
- [ ] Avoid relying on unspecified behavior like mapping past EOF.
- [ ] Verify JFR settings/lifecycle and payloads; avoid asserting callback timing via short sleeps.
- [ ] Distinguish **capability unavailable** from **test failure**.
- [ ] If business logic mandates NVM, run integration tests on real FS-DAX.
- [ ] Close resources and clean up test files cleanly.
- [ ] CI logs JDK/version/OS/module flags, exit codes, and failure causes.
- [ ] Never run against real data or induce power failures on production.

**Exercises:**

1. Add `new Request("", 1)` and `new Request(null, 1)`; explain the different exceptions.
2. Add tests for `size=2` and `size=4095`, then `size=Integer.MAX_VALUE`.
3. Use `new Request(" A ", 1)` and `new Request("A", 1)` as `HashMap` keys; verify equality and hash codes.
4. Test `mapped.getInt(12)` and `getInt(13)`, explaining the 4-byte off-by-one boundary.
5. Test `map(READ_ONLY, 16, 0)` and explain why zero length is valid.
6. Test `READ_WRITE` on a read-only channel; distinguish it from `put` on a read-only mapped buffer.
7. Test `setMaxSize(0)` and `setMaxSize(-1)` against the Javadoc.
8. Write a JFR callback test using `CountDownLatch` and timeout instead of sleep.
9. Record two custom events `size=1` and `size=4096` into a recording, read them back, and verify payloads.
10. On Linux with FS-DAX, point `Files.createTempFile` at an approved DAX directory and test SYNC mapping.
11. Split the suite into portable tests and hardware-dependent tests; define release gates preventing false passes.
12. Write a report schema `case,input,expected,actual,JDK,OS,capability,cleanup` for your team.

## 12. Current Official Documentation

- [OpenJDK JEP 349 – JFR Event Streaming](https://openjdk.org/jeps/349): streaming API since JDK 14.
- [Oracle Java SE 25 – RecordingStream](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingStream.html): `setMaxAge`, `setMaxSize`, `startAsync`.
- [Oracle Java SE 25 – RecordingFile](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html): verifying payloads from recordings.
- [OpenJDK JEP 352 – Non-Volatile Mapped Byte Buffers](https://openjdk.org/jeps/352): SYNC modes in Java 14.
- [Oracle Java SE 25 – ExtendedMapMode](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.nio.mapmode/jdk/nio/mapmode/ExtendedMapMode.html): `READ_WRITE_SYNC` and unsupported behavior.
- [Oracle Java SE 25 – FileChannel](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/FileChannel.html): preconditions of `map`.
- [Oracle Java SE 25 – ByteBuffer](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/ByteBuffer.html): absolute indexed `getInt`.
- [OpenJDK JEP 395 – Records](https://openjdk.org/jeps/395): records finalized in Java 16.
- [Oracle Java SE 25 – Record Classes](https://docs.oracle.com/en/java/javase/25/language/records.html): canonical constructors.
- [Oracle Java downloads](https://www.oracle.com/java/technologies/downloads/): **JDK 27** is the latest feature release as of November 2026 while **JDK 25** is the LTS release; the lesson's APIs use a Java 17 baseline and remain documented in Java 25.

**Conclusion:** When verifying library APIs, **valid inputs, invalid inputs, boundary values, illegal states, and OS limits** all matter. Tests need tight oracles to avoid false passes, without forcing hardware capabilities like NVM/OS support or asynchronous JFR callback timing into brittle fixed assertions.