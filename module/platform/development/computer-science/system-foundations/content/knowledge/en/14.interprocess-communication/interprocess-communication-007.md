# Blocking, Nonblocking Communication, and Wake-Up Conditions

When two processes exchange data, send or receive operations may have to wait. A process reading an empty pipe, receiving a message from an empty queue, or calling `accept` when no connection has arrived may all need to wait for a condition to occur. How the operating system handles waiting time directly affects responsiveness, CPU utilization, and the number of connections a program can serve.

Two common modes are **blocking** and **nonblocking**. With blocking, a call may put the thread to sleep until the operation can make progress or another event terminates the call. With nonblocking, the call returns early if it cannot complete immediately, typically with `EAGAIN` or `EWOULDBLOCK`. The program must actively retry or wait for a readiness notification.

This lesson belongs to the **Interprocess Communication** chapter in the Computer Science System Foundations track. Learners will understand the conditions that cause an IPC operation to block, how the kernel wakes a waiting thread, how to use `O_NONBLOCK`, `poll`, `select`, and `epoll`, distinguish readiness from completion, and apply patterns for handling `EINTR`, `EAGAIN`, timeouts, and backpressure.

## 1. What Problem Do Blocking and Nonblocking Solve?

Suppose process A sends data to process B over a pipe. If B has not read yet and the pipe has no data, a `read` call in B must decide:

- Wait until data arrives or the pipe closes.
- Return immediately so B can do other work, and try reading again later.

That is the fundamental difference between blocking and nonblocking.

~~~mermaid
flowchart TD
    CALL["Process calls read()"] --> MODE{"I/O Mode"}
    MODE -->|"Blocking"| WAIT["Wait when no data is available"]
    WAIT --> READY["Data arrives / EOF / signal"]
    READY --> RETURN1["Call resumes and returns result"]
    MODE -->|"Nonblocking"| NOW{"Data available now?"}
    NOW -->|"Yes"| RETURN2["Return bytes read"]
    NOW -->|"No"| EAGAIN["Return -1, errno = EAGAIN"]
    EAGAIN --> WORK["Process does other work or waits for events"]
~~~

Blocking does not mean the entire computer freezes. The waiting thread can sleep so the scheduler can run other threads. Nor does nonblocking automatically make an operation finish faster; it only changes how the call reacts when the condition is not yet ready.

## 2. Threads Blocked in the Kernel

When a system call needs to wait, the kernel can place the thread onto a wait queue associated with a resource or event. The thread transitions to an interruptible sleep state; the scheduler picks another thread to run on the CPU.

A general sequence:

1. The thread calls `read`, `recv`, `accept`, or another potentially blocking operation.
2. The kernel checks the condition. If already ready, the operation proceeds.
3. If not ready and the call is in blocking mode, the kernel registers the thread on a wait queue.
4. The scheduler gives the CPU to another thread.
5. When the relevant event occurs, the kernel wakes one or more waiting threads.
6. The woken thread becomes runnable, gets scheduled onto a CPU, and rechecks the condition.

~~~mermaid
sequenceDiagram
    participant T as Reading thread
    participant K as Kernel
    participant S as Scheduler
    participant P as Writing process
    T->>K: read(pipe_fd)
    K->>K: Pipe has no data
    K->>S: Place T on wait queue
    S-->>T: Select another thread to run
    P->>K: write(pipe_fd, data)
    K->>K: Update pipe buffer
    K->>S: Wake T
    S-->>T: T becomes runnable
    T->>K: Resume read and receive data
~~~

A woken thread does not necessarily run immediately. It merely becomes runnable and must wait for the scheduler to grant CPU time. Another thread may consume the data first or the condition may change before this thread runs; therefore, after waking, the actual outcome of the operation must still be verified.

## 3. What Is a Wake-Up Condition?

A **wake-up condition** is a condition or event that enables the kernel to wake a waiting thread. The exact condition depends on the IPC mechanism and operation:

| Waiting Operation | Condition That Allows Progress |
|---|---|
| `read` on empty pipe/FIFO | Bytes written, all writers close causing EOF, or a signal arrives |
| `write` on full pipe | Reader drains data, freeing space in the buffer |
| `recv` on socket | Data arrives, peer closes/half-closes, error, or signal |
| `send` on socket | Send buffer gains free space, peer/network state changes, or error |
| `accept` on socket | New connection in listen queue or socket error |
| `mq_receive` | Message arrives in queue or queue closes/errors per API |
| Semaphore wait | Semaphore value is posted and can grant a token |
| Condition variable wait | Another thread signals; predicate must be rechecked |
| `waitpid` | Child changes state, exits, or is signaled per options |

A wake-up only indicates that the thread should continue checking. It does not guarantee data is still present or that the operation will succeed. With multiple waiting consumers, one consumer may drain all data before another runs.

## 4. Blocking I/O on Pipes

A pipe is a unidirectional byte channel commonly used between related processes or processes sharing file descriptors. Pipes have finite buffers.

For a pipe:

- `read` on an empty buffer with at least one open write end normally blocks until data arrives.
- `read` on an empty buffer when all write ends are closed returns `0`, indicating EOF.
- `write` on a full buffer can block until a reader consumes some data.
- `write` with no open read ends typically raises `SIGPIPE`; if the signal is ignored or handled, `write` fails with `EPIPE`.

~~~mermaid
flowchart LR
    WRITER["Process A: write()"] --> BUF["Finite pipe buffer"]
    BUF --> READER["Process B: read()"]
    FULL["Buffer full"] -.->|"writer must wait"| WRITER
    EMPTY["Buffer empty"] -.->|"reader must wait"| READER
~~~

EOF is not a special byte sitting inside the pipe. It is the status returned when the buffer is empty and no write file descriptors remain open. Thus, if a parent process forgets to close its copy of the write end after `fork`, the reader may wait forever because the kernel still sees an active writer.

## 5. Blocking Pipe Example

The following example creates a pipe and forks a child process that writes data after a delay; the parent reads. The parent's `read` call blocks if it runs before the child writes.

~~~c
#define _POSIX_C_SOURCE 200809L
#include <stdio.h>
#include <stdlib.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>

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
        close(fd[0]);
        sleep(1);
        const char message[] = "hello from child\n";
        if (write(fd[1], message, sizeof(message) - 1) == -1)
            perror("child write");
        close(fd[1]);
        _exit(0);
    }

    close(fd[1]);
    char buffer[128];
    ssize_t n = read(fd[0], buffer, sizeof(buffer));
    if (n == -1) {
        perror("parent read");
    } else if (n > 0) {
        if (write(STDOUT_FILENO, buffer, (size_t)n) == -1)
            perror("stdout write");
    }
    close(fd[0]);
    (void)waitpid(pid, NULL, 0);
    return 0;
}
~~~

Points to observe:

- The parent closes the write end of the pipe because the parent does not write.
- The child closes the read end because the child does not read.
- The parent can block in `read` until the child writes data.
- The child closes the write end after writing; once the buffer is empty and no writers remain, a subsequent `read` returns `0`.

A single-read example only illustrates blocking. Real programs need a loop to handle partial reads, multiple messages, and EOF.

## 6. Nonblocking Mode and `O_NONBLOCK`

For file descriptors that support nonblocking mode, the `O_NONBLOCK` flag can be enabled via `fcntl`:

~~~c
#include <fcntl.h>
#include <stdio.h>

int set_nonblocking(int fd) {
    int flags = fcntl(fd, F_GETFL);
    if (flags == -1)
        return -1;
    return fcntl(fd, F_SETFL, flags | O_NONBLOCK);
}
~~~

When an operation cannot progress immediately, the call usually returns `-1` and sets `errno` to `EAGAIN` or `EWOULDBLOCK`. On many systems the two macros have the same value, yet portable code should check both.

`O_NONBLOCK` is a file status flag attached to the open file description on Unix systems. Descriptors created via `dup` or inherited across `fork` may share this state if they reference the same open file description. Therefore, changing flags on one descriptor can affect another descriptor sharing that open state.

Not all file types exhibit identical nonblocking behavior. This flag is especially useful for pipes, FIFOs, sockets, and certain devices; for regular files, read/write operations may still block waiting on storage I/O even when `O_NONBLOCK` is set.

## 7. `EAGAIN` and `EWOULDBLOCK` Are Not Fatal Errors

With a nonblocking descriptor:

- `read`/`recv` may return `-1` with `errno = EAGAIN` or `EWOULDBLOCK` when no data is currently available.
- `write`/`send` may return `-1` with `EAGAIN`/`EWOULDBLOCK` when the send buffer or pipe buffer lacks space.
- `accept` may return `EAGAIN`/`EWOULDBLOCK` when no pending connections are waiting.
- `connect` on a nonblocking socket usually returns `EINPROGRESS` to indicate the connection is being established.

`EAGAIN` means the application should wait for the right condition and retry. Do not log it as a critical system failure every time `EAGAIN` appears in a normal event loop.

A common mistake is writing a loop like:

~~~c
for (;;) {
    ssize_t n = read(fd, buffer, sizeof(buffer));
    if (n == -1 && (errno == EAGAIN || errno == EWOULDBLOCK))
        continue; /* Busy loop: no event waiting */
}
~~~

This snippet can burn CPU continuously while no data is present. Nonblocking I/O must be paired with `poll`/`select`/`epoll`, timers, or another event source to avoid busy waiting.

## 8. Nonblocking Pipe Read

`O_NONBLOCK` can be enabled on the read end. When the pipe has no data yet still has a writer, `read` returns `EAGAIN` instead of sleeping:

~~~c
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <unistd.h>

int main(void) {
    int fd[2];
    if (pipe(fd) == -1) {
        perror("pipe");
        return 1;
    }

    int flags = fcntl(fd[0], F_GETFL);
    if (flags == -1 ||
        fcntl(fd[0], F_SETFL, flags | O_NONBLOCK) == -1) {
        perror("fcntl");
        close(fd[0]);
        close(fd[1]);
        return 1;
    }

    char buffer[64];
    ssize_t n = read(fd[0], buffer, sizeof(buffer));
    if (n == -1 && (errno == EAGAIN || errno == EWOULDBLOCK)) {
        puts("chua co du lieu; quay lai sau");
    } else if (n == 0) {
        puts("EOF: khong con writer");
    } else if (n > 0) {
        printf("da doc %zd byte\n", n);
    } else {
        perror("read");
    }

    close(fd[0]);
    close(fd[1]);
    return 0;
}
~~~

In this example, the write end is still open with no data yet, so `read` usually returns `EAGAIN`. If every write end were closed before `read`, the result would be `0` rather than `EAGAIN`. These two states differ: "no data yet, but more may arrive" versus "no write sources remain."

## 9. Partial Reads and Partial Writes

A `read` or `write` call does not necessarily process all requested bytes:

- `read` returns currently available bytes, which may be fewer than the buffer size.
- `write` may write a partial amount due to buffers, signals, or resource limits.
- Nonblocking mode makes partial I/O surface more noticeably when a buffer only has partial room.

The application must track offsets and continue with the remainder when appropriate. Never assume one `send` produces one intact message at the receiver on a TCP stream.

~~~c
#include <errno.h>
#include <stddef.h>
#include <unistd.h>

int write_all_blocking(int fd, const void *data, size_t length) {
    const char *p = data;
    size_t sent = 0;

    while (sent < length) {
        ssize_t n = write(fd, p + sent, length - sent);
        if (n < 0) {
            if (errno == EINTR)
                continue;
            return -1;
        }
        if (n == 0) {
            errno = EIO;
            return -1;
        }
        sent += (size_t)n;
    }
    return 0;
}
~~~

The function above is for blocking descriptors and retries when `write` is interrupted before writing any bytes. With nonblocking descriptors, upon receiving `EAGAIN`, the function must preserve the `sent` position and wait until the descriptor becomes writable before resuming; it cannot simply loop immediately.

## 10. `PIPE_BUF` and Write Atomicity on Pipes

Pipes are byte streams, yet POSIX guarantees atomicity for certain small writes:

- A `write` no larger than `PIPE_BUF` is protected against having its bytes interleaved with bytes from another writer.
- On a blocking pipe, a `write` within `PIPE_BUF` may wait until enough room exists to write atomically.
- On a nonblocking pipe, a `write` within `PIPE_BUF` typically writes the entire amount or returns `EAGAIN` if sufficient space is unavailable.
- Writes larger than `PIPE_BUF` may be split and interleaved with data from other writers, and may return partial writes in nonblocking mode.

`PIPE_BUF` is an atomicity threshold, not the total pipe buffer capacity. The pipe buffer capacity can be larger and is system-dependent.

## 11. Blocking and Nonblocking Sockets

For TCP sockets:

- `accept` on a blocking listening socket waits for a new connection.
- `recv`/`read` on a blocking socket waits for data when the receive buffer is empty and the connection has not ended.
- `send`/`write` may wait when the send buffer has no room; the call can also perform a partial write.
- When the peer closes its sending half, `recv` may return `0` after all received data has been read.

For nonblocking sockets:

- `accept` returns `EAGAIN`/`EWOULDBLOCK` if no connection is waiting.
- `recv` returns `EAGAIN`/`EWOULDBLOCK` if no data is ready.
- `send` may return `EAGAIN` or write partially if buffer space is insufficient.
- `connect` typically returns `EINPROGRESS`; the application monitors writable/error events and then checks `SO_ERROR` to determine the connection outcome.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server socket
    C->>S: SYN / incoming connection
    Note over S: Connection enters listen queue
    S->>S: accept() wakes up
    S-->>C: Connection accepted
    C->>S: Send data
    Note over S: recv() has data to read
~~~

Writable does not always mean `connect` succeeded. With a nonblocking `connect`, after `poll` reports writable or error, you must call `getsockopt(SOL_SOCKET, SO_ERROR)` to obtain the actual connection error.

## 12. Message Queues and Semaphores

POSIX message queues provide boundary-preserving messages, unlike the byte streams of pipes/sockets:

- `mq_receive` on an empty queue can block.
- `mq_send` on a full queue can block.
- When the queue is opened with `O_NONBLOCK`, operations that cannot proceed return `EAGAIN`.
- `mq_notify` can signal when a message arrives per the API's registration rules; registration and races must be managed carefully.

Semaphores use counters to coordinate access or resource availability:

- `sem_wait` decrements the value if positive.
- If the value is `0`, blocking `sem_wait` waits.
- `sem_post` increments the value and may wake a waiter.
- `sem_trywait` returns `EAGAIN` immediately if no token is available.
- `sem_wait` can be interrupted by a signal and return `EINTR`; the application must handle this per its retry or cancellation policy.

Semaphores do not carry payloads; they synchronize access rights. Data usually resides in shared memory or another storage area.

## 13. Shared Memory Does Not Provide Wait Conditions Automatically

Shared memory lets multiple processes access the same data region, yet ordinary load/store operations do not create a waiting or wake-up mechanism for other processes.

If a producer writes data into shared memory, the consumer needs a synchronization mechanism to know when data is ready:

- POSIX semaphores.
- Process-shared mutexes and condition variables.
- Futexes (a Linux-specific synchronization primitive).
- `eventfd` (Linux) or a descriptor used to signal an event loop.

~~~mermaid
flowchart LR
    P["Producer process"] --> SHM["Shared memory: payload"]
    P --> SIG["Semaphore / eventfd / condition"]
    SHM --> C["Consumer process"]
    SIG --> C
    C --> CHECK["Check predicate and read payload"]
~~~

The payload and the signal are two separate components. The signal notifies the consumer to inspect state; data must still be protected with proper synchronization rules and memory ordering.

## 14. Condition Variables and Predicates

A condition variable lets a thread sleep until a shared condition may have changed. The actual condition is typically expressed as a **predicate** over data protected by a mutex.

Example of a consumer waiting for a non-empty queue:

~~~c
pthread_mutex_lock(&mutex);
while (queue_is_empty()) {
    pthread_cond_wait(&not_empty, &mutex);
}
item = queue_pop();
pthread_mutex_unlock(&mutex);
~~~

Producer:

~~~c
pthread_mutex_lock(&mutex);
queue_push(item);
pthread_cond_signal(&not_empty);
pthread_mutex_unlock(&mutex);
~~~

`pthread_cond_wait` atomically releases the mutex and places the thread into wait state per the API contract; upon waking, it reacquires the mutex before returning. The thread must check the predicate in a `while` loop because:

- Spurious wakeups can happen.
- Another thread might take the item first.
- A signal is not saved like a token if no waiter was listening yet.
- The predicate can change before the waiter reacquires the mutex.

Do not use `if` instead of `while` when logic requires the predicate to hold after waking.

## 15. Lost Wakeups and How to Avoid Them

A lost wakeup happens when the consumer checks the condition, the producer changes the condition and emits a signal, and only then does the consumer start waiting. If checking and registering to wait are not coordinated properly, the signal can be missed and the consumer sleeps even though the condition is already true.

Safe pattern with a condition variable:

1. Consumer locks the mutex.
2. Consumer checks the predicate under the mutex.
3. If the predicate is false, consumer calls `pthread_cond_wait`; releasing the mutex and entering wait are atomic per contract.
4. Producer locks the same mutex, modifies the predicate, and calls signal/broadcast.
5. Consumer wakes up, reacquires the mutex, and rechecks the predicate.

~~~mermaid
sequenceDiagram
    participant C as Consumer
    participant M as Mutex + predicate
    participant P as Producer
    C->>M: lock and check queue empty
    C->>M: cond_wait: atomically unlock + wait
    P->>M: lock
    P->>M: push item to queue
    P->>M: signal and unlock
    M-->>C: wake consumer
    C->>M: relock and check predicate
    C->>M: pop item, unlock
~~~

Signals do not replace state data. The predicate is the source of truth; condition variables simply allow efficient waiting while the predicate is false.

## 16. Process-Shared Synchronization

Default mutexes and condition variables usually work only between threads in the same process. To synchronize across processes, synchronization objects must reside in shared memory and be configured as process-shared per the API.

With pthreads:

- Use `pthread_mutexattr_setpshared(..., PTHREAD_PROCESS_SHARED)` for mutexes shared across processes.
- Use `pthread_condattr_setpshared(..., PTHREAD_PROCESS_SHARED)` for condition variables shared across processes.
- Place the synchronization objects inside shared memory mapped by all participating processes.

Never place a process-shared mutex on a single process's private heap and expect another process to access the same object. Processes must see the exact same storage region and follow the same object lifecycle.

Robust mutexes are another option on supported systems: if the owner dies while holding the mutex, a waiter may receive `EOWNERDEAD`. After repairing the protected state, the waiter must call `pthread_mutex_consistent()` before unlocking to mark the mutex consistent again. If unlocked without restoring consistency, subsequent locks may receive `ENOTRECOVERABLE`. This is not the default for all mutexes and does not replace data-recovery design.

## 17. `select()`, `poll()`, and Readiness Notification

An event loop can manage many descriptors without dedicating a separate blocking thread to each connection. It registers descriptors to monitor and waits for the kernel to notify which descriptors can perform I/O without blocking.

Common APIs:

| API | Characteristics |
|---|---|
| `select` | Monitors read/write/exception sets; limited by `FD_SETSIZE` on many systems and requires rebuilding `fd_set` each call |
| `poll` | Uses an array of `pollfd`; lacks `select`'s fixed `fd_set` limit, though typically scans the descriptor list each call |
| `epoll` (Linux) | Kernel maintains an interest list and ready list; suits event loops with many descriptors |

Readiness is a notification that the corresponding operation can make progress without waiting based on observed state. It is not a promise that a single `read`/`write` will process all data or never return `EAGAIN`.

~~~mermaid
flowchart TD
    LOOP["Event loop"] --> WAIT["select / poll / epoll_wait"]
    WAIT --> READY["List of FDs with events"]
    READY --> HANDLE["Call accept / recv / send"]
    HANDLE --> UPDATE["Update connection state"]
    UPDATE --> LOOP
~~~

For sockets or pipes in an event loop, descriptors are usually set to nonblocking to handle races between receiving readiness and executing the syscall.

## 18. Level-Triggered and Edge-Triggered

`epoll` on Linux supports two main notification modes:

- **Level-triggered (LT):** if the descriptor still satisfies the readiness condition, the kernel continues reporting it on subsequent waits.
- **Edge-triggered (ET):** the kernel reports when readiness transitions according to edge rules. If the application only reads part of the data and goes back to wait, it may not get another edge because the descriptor remains ready.

With edge-triggered mode, the standard pattern is setting the FD nonblocking and reading/writing in a loop until receiving `EAGAIN`/`EWOULDBLOCK`. At that point, the application has drained all currently available data and can safely wait for the next edge.

~~~mermaid
flowchart LR
    DATA["Data arrives"] --> EDGE["EPOLLET fires edge"]
    EDGE --> READ["read() loop"]
    READ --> MORE{"More data from read?"}
    MORE -->|"Yes"| READ
    MORE -->|"EAGAIN"| WAIT["Return to epoll_wait"]
~~~

Level-triggered is easier to start with because ready descriptors continue to be reported. Edge-triggered can reduce notification overhead, yet demands careful state management. Both must handle errors, EOF, and partial I/O.

## 19. Readiness vs. Completion

Readiness notification and asynchronous I/O completion are two distinct models:

- **Readiness:** the kernel signals that an operation can proceed; the application still calls `read`/`recv`/`write`/`send` to perform I/O.
- **Completion:** the application submits an I/O request and later receives a notification when the request has finished or failed.

`select`, `poll`, and `epoll` are primarily readiness APIs. A completion API like `io_uring` uses its own submission/completion model on Linux. Do not mistake `epoll` reporting readable for data already copied into the application's buffer; the application still must call `recv`/`read`.

## 20. `accept` and `connect` in Nonblocking Mode

Nonblocking listening socket:

~~~c
int client_fd = accept(listen_fd, NULL, NULL);
if (client_fd == -1) {
    if (errno == EAGAIN || errno == EWOULDBLOCK) {
        /* No pending connection; return to event loop */
    } else if (errno == EINTR) {
        /* Retry or return to loop per policy */
    } else {
        perror("accept");
    }
}
~~~

Nonblocking `connect`:

~~~c
int rc = connect(fd, (struct sockaddr *)&addr, addrlen);
if (rc == -1 && errno == EINPROGRESS) {
    /* Monitor writable/error with poll or epoll */
    /* Once signaled, call getsockopt(SOL_SOCKET, SO_ERROR) */
}
~~~

When `poll` reports writable, the connection may have succeeded or failed. Check `SO_ERROR`:

~~~c
int error = 0;
socklen_t len = sizeof(error);
if (getsockopt(fd, SOL_SOCKET, SO_ERROR, &error, &len) == -1) {
    perror("getsockopt");
} else if (error != 0) {
    /* error is the connection error code */
}
~~~

Do not treat `EINPROGRESS` as a failed connection; it means the connection attempt is in progress and its outcome will be checked later.

## 21. `EINTR` and Signals

A blocking system call can be interrupted by a signal. If a syscall returns `-1` with `errno = EINTR`, the application must decide:

- Retry if the operation still needs to proceed.
- Handle the signal and then continue.
- Abort the operation if the signal requests cancellation or the deadline expired.

Certain system calls can be restarted automatically depending on the signal handler and `SA_RESTART` flag; do not assume all calls auto-restart.

If a syscall already transferred part of the data before being interrupted, it may return the byte count transferred instead of `-1`/`EINTR`. Therefore, inspect the return value first, and only check `errno` when the call reports an error.

With timeouts, compute a deadline using a monotonic clock and recalculate remaining time after `EINTR`. If every retry waits the full initial timeout again, total wait time can exceed the desired deadline.

## 22. Timeouts and Bounded Waiting

Indefinite blocking can leave a thread or request holding resources far too long if the peer never sends data. Timeouts bound wait durations:

- `poll` accepts a timeout in milliseconds.
- `select` accepts a timeout via `timeval` and may modify the timeout struct depending on the OS.
- `epoll_wait` accepts a timeout in milliseconds.
- `pthread_cond_timedwait` takes an absolute timeout relative to the configured clock.
- Sockets support `SO_RCVTIMEO`/`SO_SNDTIMEO` on supported systems; check platform documentation for exact semantics.

A timeout does not prove the peer is dead. It only says the condition did not occur within the wait window. The application must decide whether to retry, cancel the request, report an error, or keep state to resume later.

## 23. Backpressure and Write Conditions

Pipe and socket buffers have finite sizes. If a producer generates data faster than the consumer processes it, buffers fill up and the writer may block or receive `EAGAIN` in nonblocking mode. This is **backpressure**: the sender's speed is constrained by the receiver's capacity to accept data.

~~~mermaid
flowchart LR
    PRODUCER["Fast producer"] --> BUFFER["Finite buffer"]
    BUFFER --> CONSUMER["Slow consumer"]
    BUFFER --> FULL{"Buffer full?"}
    FULL -->|"Blocking"| PAUSE["Producer sleeps/waits"]
    FULL -->|"Nonblocking"| EAGAIN["Producer gets EAGAIN"]
    PAUSE --> CONSUMER
    EAGAIN --> RETRY["Wait for writable and retry"]
    RETRY --> CONSUMER
~~~

Do not drop data upon `EAGAIN` if the protocol requires reliability. Event loops typically retain unsent data in an application output queue and only register writable interest while that queue is non-empty. Once drained, disable writable interest so the event loop does not fire endlessly just because the socket is writable.

Backpressure needs memory bounds: if the application's output queue grows unboundedly, the system can run out of RAM even with nonblocking sockets.

## 24. Thundering Herd and Waking Multiple Waiters

If multiple threads wait on the same socket or resource, a single event can wake many threads even though only one thread can acquire the data. The remaining threads wake up, contend on locks, or call `read` only to get `EAGAIN`. This unnecessary wakeup storm is commonly called **thundering herd**.

Ways to reduce it:

- Have a single event loop/thread own a given set of descriptors.
- Use appropriate accept distribution mechanisms, such as `EPOLLEXCLUSIVE` on Linux when applicable.
- Prefer signaling one waiter instead of broadcasting if only one consumer needs to proceed.
- Partition workloads or listeners to reduce contention.
- Use queues and semaphores with clear ownership rules.

Broadcasting is not always wrong. When a state change satisfies the predicate for many waiters simultaneously, broadcasting may be necessary. Choose how many waiters to wake based on resource semantics.

## 25. Avoiding Deadlocks When Waiting on IPC

Blocking can cause deadlocks if processes wait on each other. For example, A writes into a full pipe waiting for B to read, while B waits for A to send a message on another pipe before reading the first pipe.

Principles:

- Define send/receive ordering between processes.
- Properly close unused pipe ends.
- Avoid holding a mutex while waiting on another process that needs that same mutex.
- Use timeouts or cancellation protocols to break indefinite waits when appropriate.
- For bidirectional sockets, design clear framing and buffer bounds.
- Monitor queue depths and wait durations to spot stalls.

Nonblocking I/O does not eliminate logical deadlocks. An application might never block in a syscall yet still stall forever in its state machine because no event can advance progress.

## 26. Choosing Blocking vs. Nonblocking

| Scenario | Blocking Often Fits | Nonblocking / Event-Driven Often Fits |
|---|---|---|
| Simple program, few connections | Sequential code is easy to read | May add unnecessary complexity |
| One thread serving multiple sockets | One slow socket can stall all others | Event loop monitors many FDs |
| Pipe between two processes with simple protocol | Blocking `read`/`write` is easy to use | Useful when multiplexing multiple sources |
| Server with many concurrent connections | Thread-per-connection or bounded thread pool | Event loop reduces waiting threads |
| Shared memory producer/consumer | Semaphore/condition wait | Try-wait + event loop if needed |
| Processing with deadlines | Blocking with timeout | Nonblocking combined with timers/event loop |

Blocking can be a strong choice when connection counts are small, logic is straightforward, and thread pools are bounded. Nonblocking fits when one thread must manage many descriptors or stay responsive to other events while waiting. Both require careful design of timeouts, cancellation, and backpressure.

## 27. Simple `poll` Event Loop Pattern

The following example shows waiting on a pipe read end with `poll`. When the pipe has no data, `poll` sleeps rather than calling `read` in a tight loop:

~~~c
#define _POSIX_C_SOURCE 200809L
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <stdio.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>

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
        close(fd[0]);
        sleep(1);
        const char message[] = "poll woke up\n";
        if (write(fd[1], message, sizeof(message) - 1) == -1)
            perror("child write");
        close(fd[1]);
        _exit(0);
    }

    close(fd[1]);
    int flags = fcntl(fd[0], F_GETFL);
    if (flags == -1 ||
        fcntl(fd[0], F_SETFL, flags | O_NONBLOCK) == -1) {
        perror("fcntl");
        close(fd[0]);
        (void)waitpid(pid, NULL, 0);
        return 1;
    }

    struct pollfd pfd = {
        .fd = fd[0],
        .events = POLLIN
    };

    int rc;
    do {
        rc = poll(&pfd, 1, 5000);
    } while (rc == -1 && errno == EINTR);

    if (rc == -1) {
        perror("poll");
    } else if (rc == 0) {
        puts("timeout: chua co su kien");
    } else if (pfd.revents & (POLLIN | POLLHUP)) {
        char buffer[128];
        for (;;) {
            ssize_t n = read(fd[0], buffer, sizeof(buffer));
            if (n > 0) {
                if (write(STDOUT_FILENO, buffer, (size_t)n) == -1)
                    perror("stdout write");
                continue;
            }
            if (n == 0)
                break;
            if (errno == EINTR)
                continue;
            if (errno == EAGAIN || errno == EWOULDBLOCK)
                break;
            perror("read");
            break;
        }
    } else if (pfd.revents & (POLLERR | POLLHUP | POLLNVAL)) {
        puts("pipe co loi, hangup hoac FD khong hop le");
    }

    close(fd[0]);
    (void)waitpid(pid, NULL, 0);
    return 0;
}
~~~

The child process writes one message after one second and closes the write end. The parent waits with `poll` on the nonblocking read end, then drains until `EAGAIN` or EOF. `POLLHUP` may appear alongside `POLLIN` while buffered data still remains to be read before EOF. In real servers, `poll` typically monitors many FDs and loops over all `revents`.

## 28. Common Misconceptions

1. **Thinking blocking freezes the whole system:** only the waiting thread sleeps; the scheduler can run other threads.
2. **Thinking nonblocking automatically makes I/O asynchronous:** it only returns early when not ready; the application still has to retry or wait for events.
3. **Thinking `EAGAIN` is a fatal error:** in nonblocking mode, this is normally an expected state.
4. **Busy looping upon `EAGAIN`:** retrying immediately without waiting for events can pin CPU usage at 100%.
5. **Thinking readiness equals completion:** readable/writable only reports that an operation can proceed; `read`/`write` still must be called.
6. **Thinking one `read` gets a full message:** pipes and TCP are byte streams; `read` may return partial data.
7. **Thinking EOF is a special byte:** EOF is the `read` result when the buffer is empty and no writers remain.
8. **Forgetting to close the write end after `fork`:** the reader may never observe EOF.
9. **Thinking a condition signal is stored like a semaphore token:** a signal can have no effect if no waiter is present; the predicate holds the actual state to check.
10. **Using `if` instead of `while` with condition variables:** spurious wakeups or another waiter may falsify the predicate again.
11. **Thinking every syscall auto-restarts after a signal:** behavior depends on the syscall, signal handler, and `SA_RESTART`.
12. **Thinking `poll` writable means `connect` succeeded:** you must inspect `SO_ERROR` after a nonblocking `connect`.
13. **Thinking `O_NONBLOCK` affects each integer FD independently:** open file status flags can be shared across `dup`/`fork`.
14. **Thinking nonblocking eliminates deadlocks:** deadlocks can live in protocols and state machines, not just inside syscalls.

## 29. Practice Exercises

Perform in a Linux environment:

Save the C example in Section 5 as `blocking_pipe.c` and the example in Section 27 as `poll_pipe.c` in a lab directory before running the following commands.

~~~bash
gcc -std=c11 -Wall -Wextra -O2 blocking_pipe.c -o blocking_pipe
./blocking_pipe

gcc -std=c11 -Wall -Wextra -O2 poll_pipe.c -o poll_pipe
./poll_pipe

mkfifo /tmp/ipc-demo.fifo
# Terminal 1: run reader and let it wait
cat /tmp/ipc-demo.fifo
# Terminal 2: run writer in another shell
printf 'hello from fifo\n' > /tmp/ipc-demo.fifo
# After both commands finish
rm /tmp/ipc-demo.fifo
~~~

To test the FIFO, run `cat` in the first terminal and `printf` in the second; `cat` will wait until a writer opens the FIFO and sends data. Run the commands in the right order: create the FIFO first, open `cat` in the first terminal, write from the second terminal, and delete the FIFO after both commands exit. Do not use a FIFO path already used by another application.

1. Run the blocking pipe example and observe how long the parent waits before the child writes.
2. Switch the read end to `O_NONBLOCK`; read before the writer writes and observe `EAGAIN`.
3. Close the write end in all processes and read the empty pipe; confirm `read` returns `0`.
4. Create a FIFO with `mkfifo`; run one reader process and one writer process in two terminals.
5. Use `poll` to wait for the FIFO to become readable; compare with a nonblocking `read` loop without `poll`.
6. Write a TCP server using nonblocking `accept`; when `accept` returns `EAGAIN`, return to the event loop.
7. For a nonblocking `connect`, wait for writable and then check `SO_ERROR`.
8. Build a producer/consumer using shared memory and a process-shared semaphore or condition variable.
9. Add a timeout to a wait operation and record actual elapsed time when interrupted by `EINTR`.
10. Create a scenario where an output queue grows with a slow consumer; bound the queue and apply backpressure.

### Analysis Questions

1. Why can `read` on an empty pipe block while `read` on a pipe with no writers left returns `0`?
2. Why is nonblocking not synonymous with asynchronous I/O?
3. When should you use `poll`/`epoll` instead of looping on `read`?
4. Why must an edge-triggered event loop read until `EAGAIN`?
5. Why must a condition variable share a mutex with its predicate?
6. Is a newly woken thread guaranteed to obtain data? Why or why not?
7. When should you signal one waiter versus broadcast?
8. Why can `connect` return `EINPROGRESS` and yet fail later when the socket reports writable?

## 30. Key Takeaways

Blocking lets a call wait for a progress condition; the kernel can place the thread on a wait queue so the scheduler can run other work. Nonblocking returns early when an operation is not ready, typically via `EAGAIN`/`EWOULDBLOCK`. Wake-up conditions depend on the resource: incoming data, free buffer space, new connections, peer closure, semaphore posts, or predicate changes on a condition variable.

Nonblocking I/O must be combined with readiness notifications such as `select`, `poll`, or `epoll` to avoid busy waiting. Readiness differs from completion; applications must still invoke `read`/`write` and handle partial I/O, EOF, `EINTR`, `EAGAIN`, timeouts, and errors. With condition variables, always check predicates in a `while` loop and pair predicates with a mutex to prevent lost wakeups. Shared memory requires its own synchronization primitives; shared memory regions themselves do not wake waiting processes.

**Choose blocking or nonblocking based on connection counts, threading model, and responsiveness requirements; then clearly define wait conditions, wake-up mechanisms, timeouts, and backpressure so every process has a path to make progress both during normal operation and when errors occur.**
