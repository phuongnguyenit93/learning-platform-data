# Tracing System Calls and Explaining a Read-Write Data Sequence

## 1. Lab Objectives

A program reading data from one file and writing it to another appears to perform just two simple operations. Underneath, however, the runtime and operating system may coordinate through many steps: opening files, creating or acquiring file descriptors, checking metadata, reading chunks of data, writing data, waiting on I/O, synchronizing data, and closing handles.

Tracing system calls lets us observe the boundary between the program and the kernel. From a trace, learners can answer:

- What did the program ask the operating system to do?
- Which files were opened and which file descriptors represent them?
- How many bytes did each read or write request, and how many bytes actually completed?
- Why might a read operation return fewer bytes than requested?
- When has EOF been reached?
- Why does a successful write not necessarily guarantee data is durable on the storage device?
- Why does one application-level read/write API call not necessarily correspond to exactly one system call?

This lab uses a file read/write sequence as a foundational example. The principles apply to the runtime of **programs and software in general**, independent of programming language. Specific system call names, tracing tools, and I/O details may vary across operating systems.

### Learning Outcomes

After this lesson, learners can:

1. Explain the user-space/kernel-space boundary and the role of system calls.
2. Read a trace of opening, reading, writing, and closing files.
3. Track relationships among processes, file descriptors, paths, and byte counts.
4. Distinguish short reads, EOF, partial writes, and I/O errors.
5. Explain buffering, the page cache, and the difference between write completion and durability.
6. Recognize alternative I/O paths such as memory mapping or fast-copy operations.
7. Separate syscall time from overall application processing time.
8. Complete a trace-reading exercise and verify results against output data.

## 2. What Is a System Call?

A system call is the interface a program uses to ask the kernel to perform a protected service, such as opening a file, reading data, writing data, creating a process, allocating a mapping, or communicating over a socket.

Programs typically execute in user mode. The kernel executes in kernel mode and controls resources that processes cannot arbitrarily manipulate directly. When a program needs a kernel service, it crosses a control-transfer mechanism defined by the operating system.

~~~text
Application / Runtime
        |
        | I/O API or library
        v
User-space library / runtime wrapper
        |
        | system call boundary
        v
Kernel
        |
        +---- filesystem / page cache
        |
        +---- device / storage driver
        |
        v
Storage device
~~~

This diagram illustrates only a conceptual path. Data may be served from cache, buffered across multiple layers, or traverse another I/O mechanism.

### 2.1. A System Call Is Not an Ordinary Function Call

An ordinary function call transfers control within the process and does not necessarily transition into the kernel. A system call requests the kernel to execute a protected operation, typically requiring an execution context transition across the user/kernel boundary.

### 2.2. High-Level APIs Can Wrap Multiple System Calls

An API such as reading a stream may check an internal buffer, issue a syscall when needed, update state, and return data to the caller. One high-level API call does not necessarily map one-to-one to a single syscall.

### 2.3. One Syscall Can Serve Multiple Application Operations

A runtime can batch many small writes into a buffer and issue one large write syscall. One read syscall can fetch enough bytes to satisfy multiple subsequent application-level reads.

### 2.4. Not All I/O Goes Through read/write

Memory mapping, asynchronous I/O, file-copy operations, direct I/O, or device APIs can produce different execution paths. Traces must capture all relevant operation types.

## 3. Distinguishing I/O APIs from System Calls

Common layers:

| Layer | Role | Conceptual examples |
| --- | --- | --- |
| Application API | Interface used by program logic | Read stream, write buffer, copy file |
| Runtime/library | Buffering, type conversion, state management | stdio, stream wrapper, I/O library |
| OS API | Operating system service interface | File API, handle API |
| System call | Entry point asking kernel to perform an operation | `open`, `read`, `write`, `close` |
| Kernel subsystem | Handles filesystem, caching, sockets, or devices | VFS, page cache, driver |
| Device | Performs physical or virtual I/O | SSD, disk, network adapter |

### 3.1. Why Do Call Counts Differ?

An application may call `write` 100 times with small buffers. The runtime may coalesce the data into 2 `write` syscalls. Conversely, one large application read API call may require multiple syscalls if data arrives piecemeal or an operation is interrupted.

### 3.2. Buffering Changes the Trace

Buffered I/O can defer syscalls until the buffer fills, a flush is requested, or the stream closes. Thus, the timestamp when a syscall appears can be later than the original API call.

### 3.3. High-Level APIs Can Issue Auxiliary Syscalls

Before reading a file, a library may inspect metadata, open the file, query status, or set up buffers. Traces may show auxiliary syscalls beyond `read`/`write`.

### 3.4. A Trace Is Evidence at One Layer

A system call trace shows observed kernel calls. It does not necessarily show all application function calls, logical request content, or physical operations on the device.

## 4. Common System Calls in a File I/O Sequence

Exact names and signatures depend on the operating system. On Unix-like systems, a basic sequence may use:

| Operation | Purpose |
| --- | --- |
| `open`/`openat` | Open a file and obtain a file descriptor |
| `read` | Read up to the requested number of bytes |
| `write` | Write up to the requested number of bytes |
| `close` | Close a file descriptor |
| `fstat`/`stat` | Retrieve file metadata |
| `lseek` | Change the current read/write position |
| `pread`/`pwrite` | Read/write at an explicit offset without altering shared offset |
| `fsync`/`fdatasync` | Request data synchronization per OS semantics |
| `mmap`/`munmap` | Map or unmap a file in the address space |

On Windows, observation tools typically display operations such as `CreateFile`, `ReadFile`, `WriteFile`, and `CloseFile` at the API/file I/O layer; ETW can provide more detailed kernel events. Do not treat one tool's event names as equivalent syscall names across all platforms.

## 5. File Descriptors and Handles

When a process successfully opens a file, the OS returns an identifier for the process to use in subsequent operations.

On Unix-like systems, this identifier is typically a **file descriptor (FD)**, a non-negative integer in the process's descriptor table. On Windows, applications typically work with **handles**.

### 5.1. Descriptors Are Process-Scoped

FD 3 in one process is not necessarily FD 3 in another process. When a process terminates, its descriptors are reclaimed by the OS according to platform rules.

### 5.2. Descriptors Are Not Paths

Paths are used to locate the file object when opening. Once opened, `read`/`write` typically operate on the descriptor/handle. A file can be renamed or unlinked while an open descriptor still refers to the opened object according to filesystem semantics.

### 5.3. Descriptors Can Be Reused

After `close`, that FD number can be allocated to a subsequent `open`. When reading long traces, track the open-close lifecycle rather than assuming a given FD number always refers to the same file.

### 5.4. Standard Input/Output/Error

On Unix-like systems, FDs 0, 1, and 2 are conventionally used for standard input, standard output, and standard error. A newly opened file typically receives the next available FD, though you should never assume it is always 3.

### 5.5. File Descriptors and Open File Descriptions

On some Unix-like systems, a descriptor points to an open file description holding state such as file offset and file status flags. Duplicated or inherited descriptors can share some state. Hence, two FDs do not always maintain independent offsets.

## 6. Basic Read-Write Data Sequence

A simple file-copy program might execute:

1. Open the source file for reading.
2. Open or create the target file for writing.
3. Read a chunk of data into a buffer.
4. Write the bytes read to the target file.
5. Repeat until all data is consumed.
6. Close the descriptors.

~~~text
             open source
                  |
                  v
             open target
                  |
                  v
             read(source)
                  |
                  v
             write(target)
                  |
             more data?
              /       \
            yes        no
             |          |
             +-- read   v
                     close
~~~

### 6.1. Why Might Opening the Target File Use Truncate?

A copy program generally wants the target file to contain only the new content. On Unix-like systems, the `O_TRUNC` flag empties an existing file upon opening for write. Without truncating or replacing the file, trailing old data could remain when the new content is shorter.

### 6.2. Why Is a Buffer Needed?

A buffer is a temporary memory region holding data read from the source before writing to the target. Buffer size affects syscall count, memory usage, and performance.

### 6.3. Why Is a Loop Needed?

`read` can return fewer bytes than requested. `write` can also write only a partial chunk. The program must continue until all required data has been transferred or an error occurs.

### 6.4. Closing Both Descriptors

Upon completion or failure, the program must release descriptors according to ownership. If opening the target succeeded yet opening the source failed, the target descriptor must still be closed.

## 7. Example Trace: Open, Read, Write, and Close

Suppose the source file is 4,608 bytes and the program uses a 4,096-byte buffer. An illustrative Unix-like trace:

~~~text
openat(AT_FDCWD, "input.dat", O_RDONLY|O_CLOEXEC) = 3
openat(AT_FDCWD, "output.dat", O_WRONLY|O_CREAT|O_TRUNC|O_CLOEXEC, 0644) = 4
read(3, 4096) = 4096
write(4, 4096) = 4096
read(3, 4096) = 512
write(4, 512) = 512
read(3, 4096) = 0
close(3) = 0
close(4) = 0
~~~

This is a simplified trace for learning how to read traces; real tools may display buffer addresses, abbreviated payloads, flags, timestamps, PID/TID, and durations.

### 7.1. The Two Opens

The first open opens `input.dat` read-only and returns FD 3. The second creates or opens `output.dat` for writing, truncates old content, and returns FD 4.

### 7.2. The First Read

The program requests up to 4,096 bytes and receives all 4,096 bytes. This does not imply every `read` must return the full requested byte count.

### 7.3. The Second Read

The program requests 4,096 bytes yet receives only the remaining 512 bytes. This is a valid short read, not an error.

### 7.4. The Third Read

`read` returns 0, signaling EOF for a regular file: no more bytes remain at the current position. This is how the loop knows it has finished.

### 7.5. The Two Writes

The byte count returned by `write` equals the requested count in this example. A program must still inspect the return value rather than assuming every `write` completes the whole buffer.

### 7.6. The Two Closes

FD 3 and FD 4 are closed. Afterward, the program must no longer use these descriptors as if they still represented open files.

## 8. Reading the Return Value of read

`read` typically accepts a descriptor, buffer address, and maximum byte count to read. The return value indicates the actual bytes read or an error.

### 8.1. Positive Value

If `read` returns `N > 0`, `N` bytes were read into the buffer. `N` may be smaller than the requested count.

### 8.2. Zero Value

For regular files, `0` typically indicates EOF at the current position. For pipes or sockets, `0` typically indicates the peer closed the write side according to respective semantics. For special devices, consult the specific contract.

### 8.3. Error Value

Errors are typically represented by a special return value accompanied by an error code. On Unix-like systems, traces may display names such as `EINTR`, `EAGAIN`, or `EBADF`.

### 8.4. EINTR

A system call may be interrupted by a signal. Depending on the syscall and platform, the program may need to retry if no data was transferred. Do not loop endlessly on non-retryable errors.

### 8.5. EAGAIN/EWOULDBLOCK

On non-blocking descriptors, no data currently available is not necessarily a fatal error. The program can wait for a readiness event and retry.

### 8.6. A Short Read Is Not EOF

A `read` returning fewer bytes than requested can stem from currently available data, pipes/sockets, signals, non-blocking mode, or device semantics. Rely strictly on `0` to recognize EOF on regular files.

## 9. Reading the Return Value of write

`write` typically accepts a descriptor, buffer, and byte count to write. The return value indicates how many bytes were accepted by the operation.

### 9.1. Full Write

If `write` returns the exact requested count, all of those bytes have been accepted by the write operation under the OS contract.

### 9.2. Partial Write

If `write` returns `N` smaller than requested, the program must continue writing the remainder starting from the updated buffer offset. Never discard the remaining portion.

### 9.3. Write Errors

Errors can arise from full disks, quotas, permissions, faulty devices, closed pipes, or invalid descriptors. Traces typically show the error name or code.

### 9.4. Broken Pipe

Writing to a pipe/socket whose receiving end has closed can produce a broken pipe error or signal depending on platform. The program must handle it per contract.

### 9.5. Write Success Does Not Equal Data Durability

The kernel may accept data into the page cache or buffers and flush it to the device later. A successful `write` generally confirms only that the bytes were accepted, not that data rests durably on storage.

## 10. File Offset and Read-Write Ordering

For sequential `read`/`write` operations on an open file description, the OS typically maintains a current position (file offset).

### 10.1. Offset Advances by Processed Bytes

If `read` returns 512 bytes, the offset usually advances by 512 bytes. If `write` returns only 100 bytes, the remainder must be written from the appropriate position.

### 10.2. lseek

On Unix-like systems, `lseek` alters the file offset. Traces may show `lseek` when a program seeks, determines file size, or overwrites a region.

### 10.3. pread/pwrite

`pread`/`pwrite` take an explicit offset without modifying the shared file offset under Unix-like semantics. They are useful when multiple workers read/write different regions without contending on the offset.

### 10.4. O_APPEND

With `O_APPEND`, each `write` is positioned at the end of the file under OS semantics, avoiding certain races between checking end-of-file and writing. It does not automatically make a sequence of multiple syscalls an atomic transaction.

### 10.5. Concurrent Access

If multiple threads/processes read or write a file concurrently, clarify whether descriptors share an open file description, what locking or atomicity guarantees exist, and how data could interleave.

## 11. User-Space Buffering

A runtime or I/O library may hold a buffer in user space before calling into the kernel.

~~~text
Application write calls
       |  |  |  |
       v  v  v  v
User-space output buffer
          |
          | flush / buffer full / close
          v
       write syscall
          |
          v
     Kernel page cache
          |
          v
      Storage layer
~~~

### 11.1. Multiple API Writes Can Become One Syscall

If a caller writes many small chunks to a buffered stream, the runtime may accumulate them and issue a single `write` with a larger buffer.

### 11.2. One API Write May Not Trigger a Syscall Immediately

An API call may simply copy data into a user-space buffer and return. The `write` syscall happens only when the buffer fills, `flush` is called, or the stream closes.

### 11.3. Flushing User-Space Buffers

Flushing typically pushes data from the library's buffer down to the kernel via a syscall or OS API. Flushing does not necessarily mean the storage device has persisted the data durably.

### 11.4. Unbuffered or Direct I/O

Some APIs or modes reduce or bypass buffering at one layer. However, the kernel, controller, or device may still have its own caches. Read the exact semantics of the chosen mode.

### 11.5. Traces Do Not Show Every API Call

If you trace only syscalls, writes satisfied entirely by user-space buffers will not show up. To observe API-level calls, use library/runtime instrumentation or an appropriate profiler.

## 12. Page Cache and the Meaning of Write Completion

Operating systems commonly use a page cache or similar buffering mechanism to accelerate file I/O.

### 12.1. Writes Can Update the Cache First

The kernel may copy data from the user buffer into the cache and mark pages dirty. Physical writes to the device may happen later.

### 12.2. Write Completion Is Not a Durability Guarantee

A successful `write` does not by itself guarantee data survives power loss or device failure. Actual guarantees depend on filesystem, mount options, storage stack, and synchronization APIs.

### 12.3. fsync

On Unix-like systems, `fsync` requests synchronization of a file's data and associated metadata according to the platform contract. It is typically used when an application requires an explicit durability guarantee.

### 12.4. fdatasync

`fdatasync` focuses on data and the metadata strictly needed to retrieve that data. Exact differences from `fsync` depend on the OS and filesystem.

### 12.5. Filenames and Directory Durability

If an application creates or renames a file and must guarantee the new filename survives a crash, syncing the file alone may be insufficient. On some Unix-like filesystems, the containing directory must also be synced after name changes.

### 12.6. Windows

Windows provides flush APIs such as `FlushFileBuffers` for cases requiring flushing buffers down to the device per contract. Do not directly extrapolate `fsync` semantics onto other APIs.

## 13. Alternative I/O Paths Beyond read/write

Not seeing `read`/`write` in a trace does not mean the program is not reading or writing data.

### 13.1. Memory Mapping

An application can `mmap` a file into its address space and access data as memory. Reads/writes can trigger page faults handled by the kernel; there need not be a `read`/`write` syscall for each data region.

### 13.2. copy_file_range or sendfile

Some systems support operations copying data between files or from a file to a socket without moving the entire payload through user-space buffers. Traces may reveal specialized copy syscalls.

### 13.3. Asynchronous I/O

An application can submit I/O requests and receive completion events later. Traces must track submissions, completions, and buffer states—not merely synchronous `read`/`write`.

### 13.4. io_uring and Similar Mechanisms

Some runtimes use submission/completion queues to reduce syscall overhead and support many asynchronous operations. Details depend on the kernel and libraries.

### 13.5. Direct I/O

Direct I/O can bypass or minimize the page cache on certain paths while imposing alignment requirements and special semantics. Do not assume direct I/O is always faster than buffered I/O.

### 13.6. Windows Overlapped I/O

Windows supports overlapped I/O and completion mechanisms. A `ReadFile`/`WriteFile` call may complete synchronously or asynchronously depending on handle setup and flags.

## 14. Syscall Timestamps and Durations

Traces often record timestamps or durations to aid analysis.

### 14.1. Entry Timestamps

A timestamp may mark when the syscall began or when the tracer observed the event. Read the tool documentation to know the exact semantics.

### 14.2. Duration

Duration usually measures how long the syscall took to return. This interval may include kernel waiting, scheduling, and I/O; it does not mean the entire time was physical device read/write time.

### 14.3. Fast Syscalls Do Not Mean Fast Overall Operations

An application may spend substantial time processing data, waiting on locks, or working in user-space buffers that syscall traces do not measure.

### 14.4. Slow Syscalls Are Not Always Slow Disks

A `read` may wait on page faults, filesystem locks, remote filesystems, devices, or scheduling. Combine traces with disk/network telemetry and stacks.

### 14.5. Use a Monotonic Clock for Durations

Duration measurements should rely on a monotonic clock if supported by the tool. Wall clocks can jump due to adjustments and are unsuitable for accurate elapsed durations.

## 15. Fields to Read in a Trace

A file I/O trace typically includes fields such as:

| Field | Question |
| --- | --- |
| Timestamp | When did the event happen? |
| PID/TID | Which process or thread performed it? |
| Operation | `open`, `read`, `write`, `close`, or another operation? |
| Path/FD/Handle | Which object was operated on? |
| Requested size | At most how many bytes did the caller ask for? |
| Returned value | How many bytes were processed, or what did the operation return? |
| Error | If it failed, which error was reported? |
| Duration | How long did the syscall take to return? |
| Flags/offset | In what mode or at what offset was the file opened/accessed? |

### 15.1. Matching open with read/write

Find the FD returned by `open` and follow that FD across subsequent `read`, `write`, and `close` lines. Remember an FD can be reused after `close`.

### 15.2. Identifying Paths

Some tracers print the path on `open` or offer flags to resolve FDs to paths. Without paths, track the full FD lifecycle.

### 15.3. Comparing Requested Size and Returned Bytes

Do not look only at requested bytes. Compare them against returned bytes to detect short reads, partial writes, or EOF.

### 15.4. Reading Errors in Context

An error might be a normal condition in non-blocking I/O or a retry branch. Inspect the operation, descriptor mode, and application handling.

### 15.5. Separating PID and TID

Multiple threads can perform I/O in the same process. Tracing strictly by PID alone can obscure which thread issued an operation or became blocked.

## 16. Lab: Tracing a File-Copy Sequence on Linux

This section provides a concrete example using Linux and GNU userland. The concepts remain language-independent; on other platforms, use equivalent tracing tools.

### 16.1. Preparation

Create a dedicated test directory and a small input file with known content. Record its file size. Use a fresh output name to avoid overwriting data you need to keep.

Example creating the file on Linux:

~~~sh
printf 'Runtime I/O exercise\nSecond line\n' > input.dat
wc -c input.dat
~~~

This creates a short text file and prints its byte count. The exact count depends on content and line endings.

### 16.2. Running the Copy Command Under Trace

With GNU `dd` and `strace`, you can try:

~~~sh
strace -f -ttT -yy -e trace=openat,read,write,close,fsync -o trace.log \
  dd if=input.dat of=output.dat bs=4096 status=none
~~~

Key options:

- `-f`: follow child processes if any.
- `-tt`: print detailed timestamps.
- `-T`: print syscall durations.
- `-yy`: attempt to print path info associated with descriptors on supported `strace` versions.
- `-e trace=...`: filter to operations of interest.
- `-o`: write trace output to a file.

Depending on tool versions and copy implementation, the trace may show extra auxiliary syscalls or use specialized copy operations. If expected `read`/`write` calls do not appear, widen the filter to observe metadata and fast-copy operations.

### 16.3. Verifying Output Contents

On Linux, compare the two files:

~~~sh
cmp input.dat output.dat
sha256sum input.dat output.dat
~~~

If `cmp` reports no differences and the hashes match, both files have identical contents under these checks. This verifies the outcome, though it does not replace reading the trace.

### 16.4. Recording Test Conditions

Record the OS/kernel, tool versions, file size, buffer size, exact command, timestamp, and any other processes that could affect results. Re-run with a larger file to observe multiple I/O cycles.

### 16.5. Permission Boundaries

Tracing your own processes is usually simpler than tracing another user's processes or system services. Attaching may require administrative privileges or specific policies. Use only necessary privileges and obey environment rules.

## 17. How to Read the Lab Trace

When opening `trace.log`, find the initial `open` lines and record the returned FDs.

### 17.1. Building a Descriptor Table

| FD | Path | Purpose | Time of close |
| ---: | --- | --- | --- |
| 3 | `input.dat` | Read source | At loop end |
| 4 | `output.dat` | Write target | After writing finishes |

Exact FD numbers may differ depending on descriptors opened beforehand.

### 17.2. Building a Read/Write Table

For each `read`, record requested bytes and returned bytes. For each `write`, record requested bytes and returned bytes. Accumulate actual bytes read and written.

| Step | Operation | FD | Requested | Returned | Interpretation |
| ---: | --- | ---: | ---: | ---: | --- |
| 1 | `read` | 3 | 4096 | 4096 | Full buffer received |
| 2 | `write` | 4 | 4096 | 4096 | Wrote full chunk read |
| 3 | `read` | 3 | 4096 | 512 | Valid short read |
| 4 | `write` | 4 | 512 | 512 | Wrote remaining bytes |
| 5 | `read` | 3 | 4096 | 0 | EOF |

This is illustrative data; actual traces depend on file size and tool behavior.

### 17.3. Reconciling Byte Totals

The sum of positive `read` bytes must equal the source data read in a simple copy example. Total successful `write` bytes must equal bytes needing to be written. If partial writes occur, sum actual bytes written and verify retries.

### 17.4. Verifying Ordering

Normally the output must be opened before writing. All writes to the target FD must occur after its successful open. `close` must occur after the last use of the descriptor.

### 17.5. Spotting Failures

If `open` fails, do not expect `read` to proceed on an uncreated FD. If `read` errors, check whether the program retries or exits cleanly. If `write` errors, the output may be incomplete.

## 18. Exercise: Analyzing a Sample Trace

Read the hypothetical trace below:

~~~text
10:00:00.001 openat("source.bin", O_RDONLY) = 5
10:00:00.002 openat("target.bin", O_WRONLY|O_CREAT|O_TRUNC) = 6
10:00:00.004 read(5, 2048) = 2048
10:00:00.005 write(6, 2048) = 2048
10:00:00.006 read(5, 2048) = 700
10:00:00.007 write(6, 700) = 300
10:00:00.008 write(6, 400) = 400
10:00:00.009 read(5, 2048) = 0
10:00:00.010 close(5) = 0
10:00:00.011 close(6) = 0
~~~

### Questions

1. Which descriptors do the source and target files use?
2. How many bytes were read from the source file?
3. Why did the second `read` return 700 bytes instead of 2,048 bytes?
4. The second `write` returned only 300 bytes. What must the program do?
5. How many total bytes were successfully written?
6. What does `read` returning 0 signify in this example?
7. Does the trace prove the data is durable on the storage device?
8. Why can we not conclude from this trace that the program called only two I/O functions at the application level?

### Solution

1. `source.bin` uses FD 5; `target.bin` uses FD 6.
2. Total positive reads: 2,048 + 700 = 2,748 bytes.
3. `read` is allowed to return fewer bytes than requested. Only 700 bytes remained in the file at that read, or the operation delivered them in chunks.
4. Continue writing the remaining 400 bytes. The trace shows the next `write` wrote 400 bytes.
5. Total successful writes: 2,048 + 300 + 400 = 2,748 bytes.
6. For a regular file, `read` returning 0 signals EOF at the current position.
7. No. The trace shows only that `write` completed per the syscall contract; there is no `fsync` or corresponding durability evidence.
8. The runtime may buffer, split, coalesce multiple API calls, or make auxiliary calls. Traces display only observed system calls.

## 19. Exercise: Detecting Failures in an I/O Sequence

Consider the trace:

~~~text
openat("input.bin", O_RDONLY) = 3
openat("output.bin", O_WRONLY|O_CREAT|O_TRUNC) = 4
read(3, 1024) = 1024
write(4, 1024) = 1024
read(3, 1024) = 512
write(4, 512) = -1 ENOSPC
close(3) = 0
close(4) = 0
~~~

### Questions

1. Which operation failed?
2. What does `ENOSPC` usually indicate?
3. Can we conclude the output contains all of the source data?
4. Does a successful `close` turn the failed `write` into a success?
5. How should the application report job status?

### Solution

1. The `write` to FD 4 failed.
2. `ENOSPC` typically indicates insufficient storage space or related quota remaining to complete the operation.
3. No. Only the first 1,024 bytes were written successfully; the subsequent 512 bytes failed.
4. No. `close` releases the descriptor; it does not undo the prior write failure.
5. Report copy failure or incomplete output, log the error, and avoid publishing the target file as a complete copy.

### Extension Question

If a program writes directly to a target file that readers are actively reading, readers could see a half-written file. A safer design writes to a temporary file, verifies completion, syncs according to durability requirements, and renames to the target name. Atomicity and durability of that workflow still depend on the filesystem and directory synchronization.

## 20. Exercise: Distinguishing Buffering from Syscalls

Suppose an application calls the `write` API 100 times with 10 bytes each into a buffered stream. The trace shows only a single 1,000-byte `write` syscall upon flush.

### Questions

1. Were 99 API calls lost?
2. Why does only one syscall appear?
3. If the process crashes before flush, what might happen to the data?
4. If the flush succeeds, is the data guaranteed durable?

### Solution

1. No. The `write` API calls likely copied data into a user-space buffer.
2. The runtime batched the data and issued one large syscall when the buffer flushed.
3. Data still inside the user-space buffer may be lost upon abrupt process termination.
4. Not necessarily. Flushing a user-space buffer usually pushes data only down to the kernel; durability requires an appropriate sync mechanism such as `fsync` or an equivalent API.

## 21. Exercise: Reading Syscall Durations

Hypothetical trace:

~~~text
10:01:00.000 read(3, 4096) = 4096 <0.0002>
10:01:00.010 read(3, 4096) = 4096 <0.0850>
10:01:00.096 read(3, 4096) = 0 <0.0001>
~~~

### Questions

1. Which `read` took the longest?
2. Can we assert that the second read came from the physical device?
3. What causes could explain the long duration?
4. What additional data should be correlated to identify the bottleneck?

### Solution

1. The second `read` had a duration of about 85 ms.
2. No. It could have waited on a page fault, remote filesystem, lock, scheduler, or device I/O; a single trace alone cannot pinpoint the exact wait source.
3. Cache miss, storage latency, network filesystem, contention, scheduler delay, or other kernel layers.
4. Correlate disk/network metrics, filesystem context, process/thread states, stack samples, and related operations.

## 22. Tracing Tools Across Operating Systems

No single tool fits every platform. Select tools matching the layer to observe.

| Platform | Common tools | Data type |
| --- | --- | --- |
| Linux | `strace` | System calls, arguments, return values, durations |
| Linux | `perf`, tracepoints, eBPF tools | Kernel events, scheduling, I/O paths, and latency |
| Windows | Process Monitor | File/process/registry/network-related events at the tool's observation layer |
| Windows | ETW/WPR/WPA | Event tracing from kernel and system/application providers |
| macOS | Instruments, `fs_usage`, and system tracing tools | File activity, syscall/kernel activity depending on tool and permissions |

### 22.1. Linux strace

`strace` can trace syscalls of launched or attached processes. Filters limit output to `open`/`read`/`write`/`close` and related operations. Options and path display capabilities depend on version.

### 22.2. Linux perf and eBPF

These tools are valuable when analyzing scheduling, I/O latency, kernel stacks, or broad behavior with controlled overhead. They require understanding events, privileges, and kernel support.

### 22.3. Windows Process Monitor

Process Monitor filters by process, path, and operations like `CreateFile`, `ReadFile`, `WriteFile`, or `CloseFile`. This observes file activity at the tool's abstraction layer; do not call every displayed event a raw syscall.

### 22.4. Windows ETW

ETW collects events from kernel and other providers. Windows Performance Recorder/Analyzer aids analysis of file I/O, disk activity, and timing.

### 22.5. macOS

System tools can display file and kernel activity. Some tools require special privileges or are restricted by system protection mechanisms.

### 22.6. Reading at the Right Abstraction Layer

Before interpreting, confirm whether a tool logs system calls, OS APIs, filesystem events, device I/O, or application spans. Similar event names do not guarantee identical semantics.

## 23. Permissions, Overhead, and Sensitive Data

Tracing increases data volume and can affect program timing.

### 23.1. Permissions

Attaching to another process or collecting kernel events may require administrative privileges, capabilities, or policy exemptions. Do not attempt to bypass system protection mechanisms.

### 23.2. Overhead

Tracing every syscall with timestamps and arguments can alter latency, especially for workloads with many small syscalls. Start with a narrow filter and expand as needed.

### 23.3. Buffers and Payloads

Some tools can record buffer contents or sensitive data if enabled. Collect only the metadata necessary for the exercise by default.

### 23.4. Trace Files

Traces may contain usernames, paths, filenames, endpoints, and data structures. Store them in permission-controlled directories, set retention limits, and delete them when no longer needed.

### 23.5. Avoid Concluding from One Measurement

Tracing adds overhead and environments have noise. When benchmarking performance, compare runs with tracing enabled and disabled to gauge tool impact.

## 24. Cases Where Traces Differ from Sample Sequences

Real traces may have more or fewer lines than examples.

### 24.1. Metadata Calls

You may see `stat`, `fstat`, `newfstatat`, `access`, or similar operations checking files and metadata.

### 24.2. Auxiliary Descriptors

A process may open libraries, logs, configs, locales, or other runtime files before opening input files. Thus input/output FDs are not necessarily 3 and 4.

### 24.3. Chunked Reads/Writes

The runtime, kernel, or application logic may split operations based on buffer size, readiness, signals, or device limits.

### 24.4. Retries

Traces may repeat `read`/`write` after `EINTR`, `EAGAIN`, or transient errors. Inspect retry policies and ensure against infinite loops.

### 24.5. Memory Mapping

Seeing `mmap`/`munmap` and page-fault-related events instead of ordinary `read`/`write` may indicate a file is accessed via mapping.

### 24.6. Copy Offload

Seeing `copy_file_range`, `sendfile`, or equivalent operations can explain why paired `read`/`write` buffers are absent.

### 24.7. Asynchronous Completion

Submission and completion may be separated in time. Link them via operation IDs or request IDs when provided by the tool.

## 25. Checklist for Analyzing a Read-Write Sequence

When given a trace, check in order:

- Identify the process instance and thread performing the I/O.
- Find successful `open`/`create` calls and record FDs/handles.
- Match each FD/handle to its path and flags.
- Identify source file, target file, and access modes.
- Read requested bytes and returned bytes for each operation.
- Separate short reads from EOF.
- Check partial writes and confirm remaining bytes were written.
- Track file offsets, append mode, or explicit offsets if present.
- Spot errors and verify whether the application retries or cleans up properly.
- Look for `flush`, `fsync`, or durability operations if durable data is required.
- Identify `close` calls and verify descriptors are not used after close.
- Reconcile total bytes against target file size and contents.
- Check whether buffering, `mmap`, async I/O, or fast-copy paths altered the execution path.
- Read durations alongside scheduling and device metrics before concluding bottlenecks.

## 26. Lab Report Template

A brief report should include:

| Section | Content to record |
| --- | --- |
| Environment | OS/kernel, filesystem, tools and versions |
| Workload | Command run, input file, size, buffer size |
| Process | PID/instance, child processes if any |
| Open | Path, flags, returned FD/handle |
| Read | Call count, requested/returned bytes, EOF/errors |
| Write | Call count, requested/returned bytes, partial/errors |
| Timing | Notable durations and measurement method |
| Buffering | Presence of user-space buffering or async paths |
| Durability | Presence of flush/`fsync` or equivalent mechanism |
| Close | Whether descriptors/handles were closed |
| Verification | Comparison of size, content, or checksums |
| Conclusion | Sequence of operations and evidence limitations |

### 26.1. Conclusions Must Separate Facts and Inferences

For example: "The trace recorded `read` on FD 3 returning 512 bytes" is a fact. "Only 512 bytes remained in the file" is a reasonable inference once offset and file type are verified. "The physical disk took 85 ms to read" requires additional evidence beyond syscall duration.

### 26.2. State Observation Limitations

Specify syscall filters, sampling, permissions, tools, and uncollected operations. Absence of an event in a trace does not prove the operation did not occur if the filter excluded it.

## 27. Common Mistakes

**Mistake 1 — "One API read equals one read syscall."**  
The runtime may buffer, coalesce, or split operations.

**Mistake 2 — "read returning fewer bytes than requested means an error."**  
Short reads can be completely valid; continue reading per contract.

**Mistake 3 — "read returning 0 means the file is empty."**  
In a read sequence, it typically indicates EOF at the current offset; parts of the file may already have been read earlier.

**Mistake 4 — "write succeeded means data is on disk."**  
Data may merely reside in kernel caches/buffers. Durability requires an appropriate sync mechanism.

**Mistake 5 — "No read/write seen means no file I/O occurred."**  
The application may use `mmap`, copy offload, asynchronous I/O, or other APIs.

**Mistake 6 — "FD 3 is always the input file."**  
FDs are assigned from the process's descriptor table and can vary across runs.

**Mistake 7 — "Successful close proves all data is durable."**  
`close` releases the descriptor; durability is a separate contract.

**Mistake 8 — "read duration equals device read time."**  
Syscall duration may include various kernel waits and scheduling delays.

**Mistake 9 — "A trace with no errors means the application succeeded."**  
Failures can happen in user space, dependencies, or operations excluded by filters.

**Mistake 10 — "Full tracing never affects performance."**  
Instrumentation can introduce overhead and alter timing.

## 28. Knowledge Self-Check

### Scenario A: read Returns 300 Bytes

A program requests 4,096 bytes yet `read` returns 300. Should the loop terminate immediately?

**Hint:** No. If positive, process the 300 bytes and continue reading; treat only `0` as EOF on regular files.

### Scenario B: write Returns Less Than Requested

`write` requests 1,000 bytes yet returns only 600. What remains to be done?

**Hint:** Write the remaining 400 bytes, handle any errors, and advance the buffer offset properly.

### Scenario C: No read Syscalls Observed

An application reads a file yet the trace shows only `mmap`. Is the trace broken?

**Hint:** Not necessarily. The application may map the file into its address space and read via memory; page faults handle loading pages.

### Scenario D: write Returned Success Before Power Loss

Can we conclude the data definitely exists after rebooting?

**Hint:** No. You must understand the durability contract and use an appropriate synchronization mechanism.

### Scenario E: read Takes 100 ms

Can we conclude the storage device took 100 ms to read?

**Hint:** No. Syscall duration may include page faults, network filesystems, locks, or scheduling delays.

### Scenario F: 50 API Writes Yet Only 2 Syscalls

What could explain this?

**Hint:** User-space buffering coalesced multiple writes before flushing down to the kernel.

### Scenario G: close After write Error

The file descriptor closed successfully after `write` reported `ENOSPC`. Is the output file complete?

**Hint:** No. `close` does not turn a failed write into a success; the output must be reported as incomplete.

### Scenario H: FD Reused

The trace closes FD 4 and then opens another file which also receives FD 4. Are they the same file?

**Hint:** No. Descriptors are reused; track each open-close interval separately.

## 29. Core Takeaways

**System call traces reveal how a program asks the kernel to perform I/O; accurately explaining a read-write sequence requires tracking descriptors, byte counts, return statuses, buffering, and durability.**

- System calls form the kernel-service request boundary; high-level APIs and syscalls do not map one-to-one.
- `open`/`openat` creates a descriptor/handle; `read` and `write` operate via that identifier; `close` ends descriptor usage.
- FDs belong to a process's descriptor table, can be reused, and are not filenames.
- `read` returns actual bytes read; short reads are valid, `0` generally means EOF on regular files, and errors must be handled per contract.
- `write` can be partial; the program must write the remaining bytes or report failure.
- File offset, append mode, and explicit offsets govern where data is read/written.
- User-space buffering can batch many API calls into few syscalls; flushing user buffers does not guarantee durability.
- The page cache may hold data before storage persists it durably; `fsync` or equivalent APIs are used when durability is required by contract.
- `mmap`, asynchronous I/O, and copy offload can create I/O paths that do not appear as simple `read`/`write` pairs.
- Syscall duration alone does not prove device time; correlate scheduling, filesystem, and device telemetry.
- Traces require appropriate filters, valid permissions, and protection of sensitive data.
- Verify byte totals and output contents to link trace evidence with actual results.

When you can explain each `open`, `read`, `write`, and `close`, trace how data moved through each step, and state the trace's limitations, you have mastered observing an I/O sequence at the OS boundary. This is a foundational skill for understanding the runtime of programs and software in general, independent of programming language.
