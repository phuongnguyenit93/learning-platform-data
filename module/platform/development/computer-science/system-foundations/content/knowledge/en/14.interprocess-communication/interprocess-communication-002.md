# Pipes, Named Pipes, and Byte-Stream Data Transfer

## 1. What Problem Do Pipes Solve?

Processes frequently need to exchange data to coordinate work. One process may produce data while another processes it. For instance, a first program reads a file and filters matching lines; a second program counts or sorts the results. If the two programs had to write data to an intermediate file before the other could read it, the system would incur extra storage operations, file management, and temporary data cleanup.

A **pipe** is an interprocess communication (IPC) mechanism that allows one process to write data into one end and another process to read data from the other end. The operating system manages the pipe's buffer in the kernel and transfers bytes between the communication ends. The sending process does not need to know how the receiving process handles the data; it only needs to write to the write end through the interface provided by the OS.

In **Computer Science System Foundations**, pipes illustrate how the operating system provides IPC built on processes, file descriptors, memory buffers, scheduling, and synchronization. This topic also demonstrates why it is essential to understand data transfer semantics, open/close states, and behavior when sender and receiver speeds differ.

## 2. Anonymous Pipes and Named Pipes

Two common forms in Unix/POSIX systems are anonymous pipes and FIFOs, often called named pipes.

| Characteristic | Anonymous Pipe | Named Pipe / FIFO |
|---|---|---|
| Creation | Typically via the `pipe()` call | Creates a FIFO node in the filesystem via `mkfifo()` |
| Finding endpoints | Receives file descriptors from the pipe creation call, usually inherited across `fork()` | Processes open the same FIFO path |
| Process relationship | Typically used between parent–child processes or processes already sharing descriptors | Can be used between independent processes accessing the same path |
| Name in filesystem | No ordinary pathname | Has a pathname, access permissions, and FIFO node metadata |
| Is data persisted long-term? | No | No; the FIFO name persists, but transmitted bytes remain in the kernel buffer |

### 2.1. Anonymous Pipes

On Unix/POSIX, `pipe()` creates a pair of file descriptors: one read end and one write end. A program usually calls `fork()` afterward so the child process inherits the descriptors. Each process closes the end it does not use.

~~~mermaid
flowchart LR
    P["Parent process"] -->|"write(fd[1])"| B["Pipe buffer<br/>in kernel"]
    B -->|"read(fd[0])"| C["Child process"]
~~~

Anonymous pipes typically transfer data in one direction. If bidirectional communication between two processes is needed, two pipes can be created: one for each direction. Unused descriptors must be closed in both processes so the operating system can accurately detect when no writers or readers remain.

### 2.2. Named Pipes (FIFOs)

A FIFO is a special type of object in the filesystem. A program creates it using `mkfifo()` or the `mkfifo` shell command. Independent processes can open the same path to read and write.

~~~mermaid
flowchart LR
    A["Process A"] -->|"open and write"| F["FIFO path<br/>special node"]
    F --> K["Kernel buffer"]
    K -->|"read"| B["Process B"]
~~~

The FIFO name helps processes locate the same communication endpoint without sharing file descriptors from a parent process. However, a FIFO is not an ordinary storage file: written bytes enter a data stream to be received by a reading process. Once no process has the read or write end open, data is not retained like the contents of a text file.

A FIFO in the POSIX model is also a unidirectional stream. If bidirectional communication is required, two FIFOs with two paths can be used, or a socket can be chosen. On POSIX, opening a FIFO may block waiting for a process to open the opposite end. For example, opening a FIFO for reading in normal mode typically blocks until a writer opens it; opening for writing typically blocks until a reader opens it. Non-blocking mode and implementation details can alter this behavior. Therefore, programs must understand FIFO opening semantics and avoid unintended indefinite blocking.

Shell example:

~~~sh
mkfifo /tmp/demo.fifo
~~~

Open one terminal and run:

~~~sh
cat /tmp/demo.fifo
~~~

In another terminal, write data:

~~~sh
echo 'Xin chao tu FIFO' > /tmp/demo.fifo
~~~

When `echo` finishes and closes the write end, `cat` reads all remaining data in the buffer, receives EOF, and exits. The FIFO node can be removed once no longer needed:

~~~sh
rm /tmp/demo.fifo
~~~

Deleting the FIFO path removes the object's name from the filesystem. Already-open descriptors can continue referencing the object until closed, but other processes cannot use the deleted path to open a new session. A FIFO is not a data file storing all transmitted bytes.

## 3. Pipes Transfer a Byte Stream, Not Messages

The most important property of a pipe is that it provides a **byte stream**. The writer sends a sequence of bytes; the reader receives those bytes in order. A pipe does not automatically preserve boundaries between separate `write()` calls.

Suppose the sender executes:

~~~c
write(fd, "HELLO", 5);
write(fd, "WORLD", 5);
~~~

The receiver might call `read()` once and receive all 10 bytes `HELLOWORLD`, or receive 5 bytes and then 5 bytes on the next read, or receive smaller chunks depending on buffer state and scheduling. There is no guarantee that one `write()` corresponds to exactly one `read()`.

Likewise, if the sender performs a single 10-byte write, the receiver will not necessarily receive all 10 bytes in one read. `read()` typically returns the bytes currently available, up to the buffer size requested by the caller. Programs must inspect the return value and continue reading if more data is required.

| Operation | Meaning | Key Notes |
|---|---|---|
| `write(fd, buf, n)` | Sends up to `n` bytes into the pipe | May write fewer bytes than requested; must handle partial writes |
| `read(fd, buf, n)` | Receives up to `n` bytes from the pipe | May return fewer than `n` bytes; does not preserve message boundaries |
| `read()` returns `0` | Encountered EOF | Occurs when no open write ends remain and all buffered data has been read |
| `write()` with no readers left | Cannot continue sending data | On POSIX, typically raises `SIGPIPE`; if ignored or handled, returns `EPIPE` |

## 4. Defining Message Boundaries Manually

Because pipes only transfer bytes, the application must define how to split the stream into messages when data is structured. This is called **framing**.

Common approaches:

1. **Delimiter:** each message ends with a newline character or a special byte sequence. Suitable for text data, though an escaping rule is needed if the data itself can contain the delimiter.
2. **Length prefix:** send a fixed-size or explicitly encoded length field, followed by that exact number of payload bytes. The receiver reads the full length field and then reads the full payload.
3. **Fixed-size records:** every message always has the same byte count, convenient when data structures have a fixed layout.
4. **Structured protocol:** use a header containing version, message type, length, and required validation fields.

For example, with a length prefix, the stream might look like:

~~~text
[4-byte length][N payload bytes][4-byte length][N payload bytes]...
~~~

The receiver must handle cases where the header or payload is split across multiple `read()` calls. Never assume a single read will capture an entire message. When transferring text, also avoid relying on a C string terminator (`NUL`) unless specified by the protocol; pipes can carry arbitrary binary bytes.

## 5. Buffering, Blocking, and Backpressure

Pipes have a finite buffer managed by the kernel. When the writer sends data faster than the reader processes it, bytes accumulate in the buffer. When the buffer is full:

- In normal blocking mode, `write()` may wait until the reader drains some data.
- In non-blocking mode, the operation may fail temporarily with `EAGAIN` or `EWOULDBLOCK` depending on the system.
- The application must decide whether to wait, retry later, throttle sending, or cancel the work.

The phenomenon where a slow receiver forces the sender to slow down is called **backpressure**. This is a useful mechanism to bound pending data and prevent uncontrolled memory growth. However, if a program lacks proper timeouts, error handling, and process lifecycle design, it may hang or hold resources for too long.

Pipe buffer size is finite and depends on the operating system and configuration. Applications should not assume a fixed capacity. Design data streams to handle blocking or partial writes.

## 6. EOF, Closing Pipe Ends, and Descriptor Lifecycles

EOF (End Of File) on a pipe does not mean a special byte was sent in the stream. It is the state reported by the kernel to the reader when **all file descriptors holding the write end have been closed** and all remaining buffered data has been read.

This yields a crucial practical rule: every process must close the pipe ends it does not use. If a parent process retains a duplicate of the write end even though it no longer writes, the reading child process may never receive EOF. It continues waiting because the kernel still sees an open write end.

Similarly, when all read ends are closed, the writer has no remaining recipient. On POSIX, a write operation typically triggers `SIGPIPE`; the default action for this signal terminates the process. If the program handles or ignores `SIGPIPE`, `write()` can return `-1` and set `errno` to `EPIPE`.

For an anonymous pipe after `fork()`, audit descriptors in both parent and child:

- A write-only process closes the read end.
- A read-only process closes the write end.
- When finished writing, the writer closes its descriptor to signal end-of-stream.
- When `read()` returns `0`, the reader knows no further data will arrive from any writer.

## 7. Atomicity and `PIPE_BUF`

Multiple processes can write to the same pipe concurrently. If writes interleave, data risks getting scrambled. POSIX defines the constant `PIPE_BUF` to specify the size limit up to which a single write is guaranteed to be atomic relative to other writers on the same pipe.

Under POSIX, a `write()` call no larger than `PIPE_BUF` is guaranteed not to have its bytes interleaved with writes from another writer. If a write exceeds that limit, its data may be split and interleaved with data from other writers. The exact value of `PIPE_BUF` is system-dependent; programs should use the corresponding macro rather than hardcoding a number.

**Write atomicity does not create message boundaries for reads.** Even when a writer sends a small message in a single `write()` call, a reader may still receive part of a message or multiple messages in a single `read()`. If the application needs complete messages, framing and read-until-complete logic are still required.

Do not confuse `PIPE_BUF` with pipe buffer capacity. These are two distinct concepts: buffer capacity determines how much data can wait in the kernel; `PIPE_BUF` specifies the atomicity guarantee of a single write in a POSIX environment.

## 8. Anonymous Pipe Example Between Parent and Child Processes

The following example demonstrates a parent process sending a byte sequence to a child process over a pipe on a Unix/POSIX system. The program closes unused ends, handles partial writes, and reads until EOF.

~~~c
#include <errno.h>
#include <stdio.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>

static int write_all(int fd, const char *buf, size_t len) {
    size_t sent = 0;

    while (sent < len) {
        ssize_t n = write(fd, buf + sent, len - sent);

        if (n > 0) {
            sent += (size_t)n;
        } else if (n < 0 && errno == EINTR) {
            continue;
        } else {
            return -1;
        }
    }

    return 0;
}

int main(void) {
    int fd[2];

    if (pipe(fd) == -1) {
        perror("pipe");
        return 1;
    }

    pid_t pid = fork();

    if (pid == -1) {
        perror("fork");
        close(fd[0]);
        close(fd[1]);
        return 1;
    }

    if (pid == 0) {
        /* Child process only reads. */
        close(fd[1]);

        char buf[128];
        ssize_t n;
        int failed = 0;

        while (1) {
            n = read(fd[0], buf, sizeof(buf));

            if (n > 0) {
                if (write_all(STDOUT_FILENO, buf, (size_t)n) == -1) {
                    perror("write stdout");
                    failed = 1;
                    break;
                }
            } else if (n == 0) {
                break; /* EOF */
            } else if (errno == EINTR) {
                continue;
            } else {
                perror("read");
                failed = 1;
                break;
            }
        }

        close(fd[0]);
        _exit(failed ? 1 : 0);
    }

    /* Parent process only writes. */
    close(fd[0]);

    const char message[] = "Du lieu di qua pipe.";
    int failed = write_all(fd[1], message, sizeof(message) - 1) == -1;

    if (failed) {
        perror("write pipe");
    }

    /* Close write end so child can observe EOF. */
    close(fd[1]);

    int status;
    if (waitpid(pid, &status, 0) == -1) {
        perror("waitpid");
        return 1;
    }

    if (failed || !WIFEXITED(status) || WEXITSTATUS(status) != 0) {
        return 1;
    }

    return 0;
}
~~~

Compile and run in a POSIX environment with a C compiler:

~~~sh
cc -Wall -Wextra -O2 pipe_demo.c -o pipe_demo
./pipe_demo
~~~

Expected output:

~~~text
Du lieu di qua pipe.
~~~

Key points to note:

- `pipe(fd)` creates `fd[0]` as the read end and `fd[1]` as the write end.
- After `fork()`, both parent and child hold copies of both descriptors.
- The child closes the write end; the parent closes the read end to avoid accidentally keeping an endpoint open.
- The parent writes data and then closes the write end.
- The child reads until `read()` returns `0`, which is EOF.
- `waitpid()` allows the parent to reap the child's exit status, avoiding leaving a terminated child unreaped.

This is a unidirectional example. If the child needs to send a reply back to the parent, create a second pipe in the opposite direction and apply the same descriptor-closing rules.

## 9. Pipelines in the Shell

The shell uses pipes to connect the standard output of one command to the standard input of the next. For example:

~~~sh
cat access.log | grep " 500 " | wc -l
~~~

Data flow across the processes:

~~~mermaid
flowchart LR
    A["cat access.log<br/>stdout"] -->|"pipe"| B["grep 500<br/>stdin / stdout"]
    B -->|"pipe"| C["wc -l<br/>stdin"]
    C --> D["Error line count"]
~~~

`cat` reads the file and writes bytes to `stdout`. The shell connects `cat`'s `stdout` to `grep`'s `stdin`, and then connects `grep`'s `stdout` to `wc`'s `stdin`. The processes can run concurrently: `grep` reads while `cat` is still writing, rather than waiting for `cat` to finish creating an intermediate file.

Simple pipelines can mislead learners into thinking commands send individual lines as messages. In reality, pipes still only transfer bytes. Commands like `grep` implement their own line-detection logic based on newline characters.

## 10. How Do Pipes Differ from Sockets and Regular Files?

| Mechanism | Purpose and Access Method | Key Characteristics |
|---|---|---|
| Regular file | Stores data on a filesystem for later reading/writing | Named, persistent contents per storage mechanism; typically supports seeking |
| Anonymous pipe | Transfers data between processes sharing descriptors | Unidirectional byte stream in typical POSIX usage; kernel-buffered |
| FIFO / named pipe | Transfers data between processes opening the same path | Named in the filesystem, but contents are not persisted like a regular file |
| Socket | Communication between processes on the same machine or over a network | Can support bidirectional communication, addressing, and multiple protocol types |

Pipes fit local data streams with a producer–consumer relationship. Sockets are better suited when flexible bidirectional communication, endpoint addressing, or network transport is needed. Some operating systems have distinct named pipe variants. For example, Windows named pipes can support byte mode or message mode and bidirectional modes; those details are not identical to POSIX FIFOs.

## 11. Common Mistakes When Programming with Pipes

1. **Forgetting to close unused ends:** the reader never receives EOF because a process still holds the write end open.
2. **Assuming one read fetches all data:** `read()` may return fewer bytes than requested; a loop is needed to read completely according to the protocol.
3. **Assuming one write always sends everything:** `write()` may perform a partial write; partial writes and `EINTR` must be handled.
4. **Failing to define framing:** the receiver cannot tell where one message ends and the next begins.
5. **Ignoring backpressure:** the sender produces data faster than the receiver, causing blocking or unbounded application-layer queues.
6. **Not handling closed readers:** the writer may receive `SIGPIPE` or an `EPIPE` error.
7. **Confusing FIFOs with storage files:** creating a FIFO does not mean written data is retained to be read after all endpoints close.
8. **Using multiple readers as if it were broadcast:** multiple processes reading from the same pipe compete for bytes; each byte is consumed by one reader, not automatically duplicated to all readers.

When data must be broadcast to multiple recipients, choose an appropriate broadcast or publish–subscribe mechanism, or explicitly build a distribution layer that copies the data.

## 12. When Should You Use a Pipe?

Pipes are a suitable choice when:

- One process produces data and another process consumes that data as a stream.
- Two processes on the same machine need to communicate via a simple OS mechanism.
- You want to compose multiple small programs into a pipeline.
- Random access to previously transmitted data is unnecessary.
- Stream closing, framing, and error handling can be clearly defined.

If data must be persisted for later access, queried by offset, or shared across runs, files or databases are more appropriate. If network communication, routing, or multiple protocol types are required, sockets are usually better suited. The choice depends on process relationships, data shapes, and reliability requirements.

## 13. Key Takeaways

- A pipe is an IPC mechanism allowing one process to write bytes and another to read bytes through a kernel-managed buffer.
- Anonymous pipes are typically used between processes sharing descriptors; FIFOs have a pathname so independent processes can open the same interface.
- A FIFO has a name in the filesystem, but bytes passing through it are not stored like ordinary file contents.
- Pipes provide a byte stream and do not preserve boundaries between `write()` calls; applications must define framing themselves.
- Finite buffers create backpressure; writers can block when readers are slow.
- EOF occurs only after all write ends close and all remaining data is read; closing descriptors properly is essential.
- `PIPE_BUF` specifies the atomicity guarantee for small writes under POSIX, not a guarantee that each read corresponds to one message.
- Choose between pipes, FIFOs, sockets, and files based on data transfer, persistence, bidirectional communication, and process scope requirements.
