# Managing Resources Inside the Mapper and Differences from flatMap Substreams

When using Streams to read files, traverse directories, or query closeable data sources, resource lifecycles must be managed explicitly. A key difference between **mapMulti** and **flatMap** is: the mapMulti mapper receives a Consumer to emit elements, whereas the flatMap mapper returns a nested Stream. The Stream API automatically closes each nested Stream returned by flatMap after processing; with mapMulti, any resource opened inside the mapper must be closed by the mapper itself, typically with try-with-resources.

mapMulti was added in Java 16 and remains current Stream API. This lesson focuses on patterns that remain relevant on modern JDKs, especially when a mapper needs to read data from a resource, emit zero or many elements, and handle errors during traversal.

## 1. mapMulti and flatMap Differ in Their Mapper Contracts

Both express a one-element-to-zero-or-many-elements transformation. How the mapper produces elements differs:

| Aspect | mapMulti | flatMap |
|---|---|---|
| Mapper result | Calls Consumer 0 to many times | Returns a nested Stream |
| How elements are emitted | Imperative: call accept when an element is ready | Declarative: return a Stream describing elements |
| Closing nested Stream | No nested Stream returned by mapper for Stream API to auto-close | Stream API closes each nested Stream after processing |
| Resources opened in mapper | Mapper must close them itself | If the resource is represented by the returned Stream, flatMap manages closing the nested Stream |
| Fits best when | Generating a few elements directly via loops, conditions, or callback APIs | A nested Stream is already available, especially a resource-backed Stream |
| Short-circuiting | Mapper receives no cancellation signal to proactively stop an element-generation loop | Pipeline can propagate cancellation into nested Stream traversal |

Example of the general signature:

~~~java
stream.<R>mapMulti((element, downstream) -> {
    // downstream.accept(value);
});
~~~

Meanwhile:

~~~java
stream.flatMap(element -> {
    return anotherStream;
});
~~~

Do not choose mapMulti solely because it can avoid creating many small Streams. If data is already naturally represented as a Stream, flatMap is usually easier to read and has clearer nested-Stream closing rules. mapMulti is useful when the mapper emits elements directly with imperative logic.

## 2. Streams Do Not Close Automatically Just Because a Terminal Operation Ran

A Stream can implement AutoCloseable and register closing actions via onClose. However, calling a terminal operation such as forEach, count, toList, or collect does not automatically call close on the source Stream.

For example, Files.lines returns a Stream backed by a file handle:

~~~java
Stream<String> lines = Files.lines(path);
lines.forEach(System.out::println);
~~~

The code above traverses lines without closing the Stream. The file handle may remain open after the terminal operation. Try-with-resources is required:

~~~java
try (Stream<String> lines = Files.lines(path)) {
    lines.forEach(System.out::println);
}
~~~

This rule applies to Streams created from Files.lines, Files.list, Files.walk, and APIs returning Streams with attached resources. Pure Streams from collections or ranges usually have no OS resource to close.

## 3. Resources Opened Inside mapMulti Must Be Closed Inside the Mapper

Suppose each Path in the source represents a text file. The mapper reads each file and emits each line downstream:

~~~java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Stream;

public class ReadFilesWithMapMulti {
    public static List<String> readAllLines(List<Path> paths) {
        return paths.stream()
                .<String>mapMulti((path, emit) -> {
                    try (Stream<String> lines =
                                 Files.lines(path, StandardCharsets.UTF_8)) {
                        lines.forEach(emit);
                    } catch (IOException e) {
                        throw new UncheckedIOException(
                                "Cannot read file: " + path, e);
                    }
                })
                .toList();
    }
}
~~~

Lifecycle within each mapper invocation:

1. Receive a Path from the source Stream.
2. Open a Stream of lines using Files.lines.
3. Use forEach to send each line to the emit Consumer.
4. When traversal finishes or an exception occurs, try-with-resources calls close.
5. The mapper finishes and the pipeline moves on to the next source element.

The resource is closed before the mapper returns. No nested Stream is returned to mapMulti, so you cannot expect the Stream API to automatically close the Stream created by Files.lines.

try-with-resources also ensures close is called if file reading or the Consumer throws an unchecked exception. If both the try body and the close operation throw exceptions, Java preserves the primary exception and attaches the close exception as a suppressed exception.

## 4. Anti-Pattern: Opening a Stream Inside mapMulti and Forgetting to Close

The following code leaks resources:

~~~java
paths.stream()
        .<String>mapMulti((path, emit) -> {
            try {
                Files.lines(path, StandardCharsets.UTF_8)
                        .forEach(emit);
            } catch (IOException e) {
                throw new UncheckedIOException(e);
            }
        })
        .toList();
~~~

forEach only consumes elements; it does not close the Stream. The Stream created by Files.lines is neither returned from the mapper nor registered as a resource of the outer Stream. When processing many files, the number of open file handles can grow until the operating system refuses to open more files.

The fix is placing the Stream inside try-with-resources:

~~~java
paths.stream()
        .<String>mapMulti((path, emit) -> {
            try (Stream<String> lines =
                         Files.lines(path, StandardCharsets.UTF_8)) {
                lines.forEach(emit);
            } catch (IOException e) {
                throw new UncheckedIOException(e);
            }
        })
        .toList();
~~~

Do not expect closing the outer Stream to close inner Streams that the mapper created without returning. If the mapper owns the resource, the mapper must complete the responsibility of closing that resource.

## 5. Same Problem with flatMap: The Stream API Closes the Substream

If each file is already naturally represented by a Stream of lines, flatMap is usually more concise:

~~~java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Stream;

public class ReadFilesWithFlatMap {
    public static List<String> readAllLines(List<Path> paths) {
        return paths.stream()
                .flatMap(path -> {
                    try {
                        return Files.lines(path, StandardCharsets.UTF_8);
                    } catch (IOException e) {
                        throw new UncheckedIOException(
                                "Cannot read file: " + path, e);
                    }
                })
                .toList();
    }
}
~~~

By flatMap's contract, each Stream returned by the mapper is closed after its elements have been placed into the resulting Stream. Therefore, you do not need to write try-with-resources yourself around the nested Stream returned from the mapper.

This applies only to nested Streams returned by the mapper. If the outer Stream also owns a resource, such as one created by Files.list, the caller must still close the outer Stream:

~~~java
try (Stream<Path> paths = Files.list(directory)) {
    List<String> lines = paths
            .flatMap(path -> {
                try {
                    return Files.lines(path, StandardCharsets.UTF_8);
                } catch (IOException e) {
                    throw new UncheckedIOException(e);
                }
            })
            .toList();
}
~~~

In this example, flatMap closes each file's line Stream; the outer try-with-resources closes the Stream<Path> created by Files.list. The two resource levels have distinct owners.

## 6. Choosing mapMulti or flatMap When Handling Resources?

If the mapper produces a nested Stream from a resource, flatMap is usually the natural choice:

~~~java
Stream<Path> paths = ...;

Stream<String> lines = paths.flatMap(path -> {
    try {
        return Files.lines(path, StandardCharsets.UTF_8);
    } catch (IOException e) {
        throw new UncheckedIOException(e);
    }
});
~~~

If the mapper uses an imperative API and emits a few values directly, mapMulti fits:

~~~java
List<Integer> values = List.of(1, 2, 3, 4).stream()
        .<Integer>mapMulti((number, emit) -> {
            if (number % 2 == 0) {
                emit.accept(number);
                emit.accept(number * 10);
            }
        })
        .toList();
~~~

Resource example without creating a nested Stream: using BufferedReader to read and emit lines:

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

public class ReadWithBufferedReader {
    public static List<String> readSelectedLines(List<Path> paths) {
        return paths.stream()
                .<String>mapMulti((path, emit) -> {
                    try (BufferedReader reader = Files.newBufferedReader(
                            path, StandardCharsets.UTF_8)) {
                        String line;
                        while ((line = reader.readLine()) != null) {
                            if (!line.isBlank()) {
                                emit.accept(line);
                            }
                        }
                    } catch (IOException e) {
                        throw new UncheckedIOException(
                                "Cannot read file: " + path, e);
                    }
                })
                .toList();
    }
}
~~~

Here mapMulti is useful because the mapper uses a loop to filter and emit values. BufferedReader is closed within the same mapper scope. Without extra imperative logic, Files.lines combined with flatMap usually expresses intent more clearly.

## 7. Impact of Short-Circuit Operations

Terminal or intermediate operations such as findFirst, anyMatch, and limit can finish traversal early. Understand which mapper can stop its internal work.

With flatMap, the nested Stream participates directly in the pipeline. When downstream short-circuits, traversal of the nested Stream can receive a stop signal and the nested Stream is closed under flatMap's contract.

~~~java
Optional<String> firstLine = paths.stream()
        .flatMap(path -> {
            try {
                return Files.lines(path, StandardCharsets.UTF_8);
            } catch (IOException e) {
                throw new UncheckedIOException(e);
            }
        })
        .filter(line -> line.contains("ERROR"))
        .findFirst();
~~~

With mapMulti, the mapper only receives a Consumer to emit elements; the Consumer provides no method to check whether downstream wants to stop. If the mapper itself calls fileLines.forEach(emit), the forEach loop can keep reading the entire current file even though downstream needs no more elements.

~~~java
List<String> firstTen = paths.stream()
        .<String>mapMulti((path, emit) -> {
            try (Stream<String> fileLines =
                         Files.lines(path, StandardCharsets.UTF_8)) {
                fileLines.forEach(emit);
            } catch (IOException e) {
                throw new UncheckedIOException(e);
            }
        })
        .limit(10)
        .toList();
~~~

In this case, limit bounds the number of elements kept in the result, but provides no signal for the mapper to stop reading the file mid-forEach. If you only want to read at most a certain number of lines per file, place the limit right on the inner Stream before emitting:

~~~java
paths.stream()
        .<String>mapMulti((path, emit) -> {
            try (Stream<String> fileLines =
                         Files.lines(path, StandardCharsets.UTF_8)) {
                fileLines.limit(10).forEach(emit);
            } catch (IOException e) {
                throw new UncheckedIOException(e);
            }
        })
        .toList();
~~~

If the goal is finding the first matching element across all files and you want the pipeline to propagate short-circuiting into each nested Stream, flatMap is usually more suitable. With mapMulti, you must design work bounds yourself right inside the mapper.

## 8. Exceptions When Opening, Reading, and Closing Resources

I/O APIs commonly throw checked IOException, whereas mappers of mapMulti and flatMap do not declare checked exceptions. A common approach is wrapping the error in UncheckedIOException:

~~~java
try (Stream<String> lines = Files.lines(path, StandardCharsets.UTF_8)) {
    lines.forEach(emit);
} catch (IOException e) {
    throw new UncheckedIOException("Read failed: " + path, e);
}
~~~

Distinguish error phases:

| Phase | Example | Handling |
|---|---|---|
| Opening resource | File missing, lacking read permission | Catch IOException and convert to UncheckedIOException or a domain error |
| Reading resource | Corrupted file, I/O interruption | Files.lines may throw UncheckedIOException during traversal; preserve cause for investigation |
| Emitting element | Consumer/downstream throws RuntimeException | try-with-resources still closes the resource; let the error propagate if there is no recovery policy |
| Closing resource | Close handler throws an error | Try-with-resources handles the primary exception and suppressed exceptions per Java rules |

Do not catch generic Exception and ignore it so the pipeline continues as if data were complete. If a faulty file is skipped, clearly record which file was skipped and ensure that policy is an explicit business requirement.

## 9. Managing Various Types of Resources Inside mapMulti

mapMulti does not apply only to files. A mapper can open other resources, provided the resource is closed before the mapper finishes.

| Resource | How to manage in mapper | Notes |
|---|---|---|
| Files.lines / Files.list / Files.walk | try-with-resources around the Stream | Terminal operations do not close Streams automatically |
| BufferedReader | try-with-resources around reader | Can use readLine to emit values one by one |
| DirectoryStream | try-with-resources around DirectoryStream | Iterator is traversed within the resource scope |
| ZipFile | try-with-resources around ZipFile | Close ZipFile after reading the required entries |
| JDBC Connection/Statement/ResultSet | try-with-resources in ownership order | Avoid keeping transactions/connections open during slow downstream processing |
| HTTP response/body stream | Close response or body stream per client API | Do not emit a stream outward and close the response before the client finishes reading |

Example with ZipFile:

~~~java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Path;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;
import java.util.stream.Stream;

public class ZipEntryNames {
    public static Stream<String> entryNames(Stream<Path> archives) {
        return archives.<String>mapMulti((archive, emit) -> {
            try (ZipFile zip = new ZipFile(archive.toFile())) {
                zip.stream()
                        .map(ZipEntry::getName)
                        .forEach(emit);
            } catch (IOException e) {
                throw new UncheckedIOException(
                        "Cannot open archive: " + archive, e);
            }
        });
    }
}
~~~

ZipFile and Stream<ZipEntry> are used within the try scope. Because zip.stream() depends on ZipFile, the entry Stream must be consumed before closing ZipFile. Do not return zip.stream() out of the mapper and close ZipFile immediately afterward.

## 10. Do Not Let the Consumer or Resources Escape the Mapper Scope

The Consumer provided by mapMulti should be used synchronously only within the current mapper invocation. Do not store the Consumer in a field, shared collection, or send it to another thread to call after the mapper has returned.

Do not write:

~~~java
stream.<Result>mapMulti((input, emit) -> {
    executor.submit(() -> emit.accept(loadLater(input)));
});
~~~

The mapper returns before the asynchronous task calls the Consumer. Using the Consumer outside the mapper scope is not valid API usage and can lead to undefined results. If asynchronous processing is needed, use appropriate concurrency APIs and then bring results into a Stream or collection with a clear lifecycle.

Similarly, do not open a resource inside the mapper and save its reference in an external variable to close after another terminal operation. Resources should have a single clear owner and closing scope.

## 11. Parallel Streams and Per-Invocation Private Resources

With parallel streams, the mapper may be invoked concurrently for multiple source elements. If each mapper invocation opens its own resource, keep that resource local to the invocation and close it immediately upon completion.

Do not share a single BufferedReader, ZipFile, JDBC ResultSet, or mutable resource across mapper invocations if the API does not support concurrent access. Also do not share a Consumer stored outside the mapper.

For example, when reading multiple files in parallel:

~~~java
List<String> lines = paths.parallelStream()
        .<String>mapMulti((path, emit) -> {
            try (Stream<String> fileLines =
                         Files.lines(path, StandardCharsets.UTF_8)) {
                fileLines.forEach(emit);
            } catch (IOException e) {
                throw new UncheckedIOException(e);
            }
        })
        .toList();
~~~

Each mapper invocation owns its own file Stream and closes it before finishing. However, parallel reading can increase the number of concurrently open file descriptors, I/O pressure, and memory usage. Switch to parallel only after measuring load and resource limits of the target environment.

## 12. Testing That Resources Were Closed

A practical test should verify both the results and the ability to delete the file after the pipeline finishes. On some operating systems, an open file cannot be deleted; thus testing file deletion is a useful signal for handle lifecycles.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Stream;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class MapMultiResourceTest {
    @TempDir
    Path tempDir;

    @Test
    void closesEachFileStreamAfterMapperFinishes() throws Exception {
        Path file = tempDir.resolve("input.txt");
        Files.writeString(file, "alpha\nbeta\n", StandardCharsets.UTF_8);

        List<String> values = Stream.of(file)
                .<String>mapMulti((path, emit) -> {
                    try (Stream<String> lines =
                                 Files.lines(path, StandardCharsets.UTF_8)) {
                        lines.forEach(emit);
                    } catch (java.io.IOException e) {
                        throw new java.io.UncheckedIOException(e);
                    }
                })
                .toList();

        assertEquals(List.of("alpha", "beta"), values);
        Files.delete(file);
    }
}
~~~

@TempDir creates a temporary directory for the test. The test reads the file using mapMulti, verifies the data, and deletes the file after the terminal operation. On operating systems that allow deleting an open file, successful deletion alone does not prove every handle was closed; combine this test with code-path review and exception tests.

You can additionally test the case where the Consumer throws an exception to verify try-with-resources still closes the file:

~~~java
assertThrows(IllegalStateException.class, () ->
        Stream.of(file)
                .<String>mapMulti((path, emit) -> {
                    try (Stream<String> lines =
                                 Files.lines(path, StandardCharsets.UTF_8)) {
                        lines.forEach(line -> {
                            emit.accept(line);
                            throw new IllegalStateException("stop");
                        });
                    } catch (java.io.IOException e) {
                        throw new java.io.UncheckedIOException(e);
                    }
                })
                .toList());

Files.delete(file);
~~~

This test snippet illustrates that an exception thrown during element emission still goes through the try-with-resources block. In real tests, separate setup and assertions so failure messages are easy to read.

## 13. Checklist When Reviewing a Mapper That Uses Resources

- [ ] Which resources are opened inside the mapper?
- [ ] Who owns the resource and where is close called?
- [ ] Is the resource closed on successful reading, I/O errors, and when the Consumer throws an exception?
- [ ] Is the outer Stream a resource-based stream such as Files.list, and who closes it?
- [ ] Is any Stream/Iterator/reader depending on a closed resource returned outside the mapper?
- [ ] Does the mapper retain the Consumer after returning or use it on another thread?
- [ ] Does the pipeline short-circuit; could the mapper read too much data before stopping?
- [ ] Could parallel execution open too many file handles or unsafely share resources?
- [ ] Are checked IOExceptions converted to runtime errors while preserving the cause?
- [ ] Are there tests for cleanup on both success and exception paths?

## 14. Choosing an Implementation by Scenario

| Scenario | Approach to consider | Reason |
|---|---|---|
| Each input maps to a resource Stream like Files.lines | flatMap | Stream API closes each nested Stream after processing |
| Each input uses a loop to filter and emit a few values | mapMulti | Mapper directly controls the number of emitted elements |
| Each input opens a BufferedReader and emits filtered lines | mapMulti + try-with-resources | No need to create a nested Stream; resource closes inside mapper |
| Need deep short-circuiting into child sources | flatMap | Cancellation can be propagated through nested Streams |
| Need to open resources yet process asynchronously | Design a separate concurrency pipeline | mapMulti's Consumer must not be retained to call after mapper |
| Outer resource is Files.list or Files.walk | try-with-resources around the outer Stream | Terminal operations do not close the outer source automatically |

There is no rule that mapMulti is always faster than flatMap. If the mapper must create a nested Stream from a resource, flatMap usually expresses ownership more clearly. If the mapper needs imperative expansion, mapMulti can avoid creating a small Stream per input. Benchmark with realistic data and runtime before optimizing.

## 15. Key Takeaways

- mapMulti emits elements via a Consumer; it does not return a nested Stream.
- Resources opened inside a mapMulti mapper must be closed explicitly, typically with try-with-resources.
- Terminal operations do not automatically close resource-based Streams.
- flatMap automatically closes each nested Stream returned by the mapper after processing.
- Outer Streams such as Files.list still need to be closed by the caller.
- If a mapper uses forEach to read an entire resource, an outer limit provides no signal for the mapper to stop early mid-loop.
- mapMulti's Consumer must be used only within the mapper scope; do not store it or send it to another thread.
- With parallel streams, each invocation must own its own resource and account for file handle/I/O limits.
- When a mapper returns a resource Stream, flatMap is usually the clearer choice; when a mapper emits values imperatively, mapMulti fits better.

Proper resource management is the responsibility of the code that opens the resource. When using mapMulti, close resources before the mapper returns; when using flatMap, leverage the Stream API's substream-closing rules while still closing the source Stream at the outer level. This clear ownership separation avoids file-handle leaks and makes cleanup behavior easy to test on modern JDKs.

## References

- [Java 25 Stream API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html) — contracts for mapMulti, flatMap, and intermediate operations.
- [Java 25 Files API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Files.html) — lifecycle of Streams returned by lines, list, and walk.
- [Java 25 Stream package summary](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/package-summary.html) — lazy evaluation, pipelines, and short-circuit operations.
