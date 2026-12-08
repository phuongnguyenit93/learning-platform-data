# Signals and Events: Notification Does Not Mean Data Storage

## 1. Signals and Events in Interprocess Communication

Processes and threads need to know when a condition has changed: a child process exited, a socket has data, a timer expired, a worker finished a task, or the application must stop. One notification mechanism is a **signal** or an **event notification**.

Signals and events typically only indicate that something needs attention. They do not necessarily carry the full data of the event, do not guarantee that every occurrence produces a distinct notification, and do not persist information for processing after a process restarts.

Four concepts must be distinguished:

- **State:** the current truth a program can query, such as the number of pending jobs or connection status.
- **Data:** the content to be processed, such as a packet payload or job record.
- **Notification:** a reminder that state may have changed or work needs checking.
- **Queue/storage:** where payloads or records are held for a consumer to retrieve later, under a specific lifecycle and durability policy.

A signal can notify that a child process has terminated; information about that child still must be retrieved using **`waitpid()`**. An event loop can wake up because a socket is readable; the actual data still must be read using **`recv()`** or an equivalent API. A condition variable can wake a consumer; the consumer still must check the shared predicate under a mutex.

Therefore, receiving a notification must never be treated as proof that data has been saved, processed, or cannot be lost.

## 2. The POSIX Signal Model

### 2.1. Signal Generation, Pending, and Delivery

A POSIX signal typically goes through these stages:

1. **Generation:** an event produces the signal, such as calling **`kill()`**, **`raise()`**, a hardware fault, or a child process state change.
2. **Pending:** the signal is waiting to be delivered, usually because it is blocked or the kernel has not delivered it yet.
3. **Delivery:** the signal is delivered to an appropriate process or thread.
4. **Disposition:** the process executes the registered action for that signal: run a handler, ignore it, or apply the default behavior.

The default action depends on the signal. Some signals terminate the process, some produce a core dump, and some stop or continue the process. An application can change the disposition for many signals using **`sigaction()`**.

Two special signals cannot be caught, ignored, or blocked:

- **`SIGKILL`:** instructs the kernel to terminate the process.
- **`SIGSTOP`:** instructs the kernel to stop the process.

### 2.2. Process-Directed and Thread-Directed Signals

In multithreaded programs, distinguish between:

- **Process-directed signal:** sent to the process, for example via **`kill(pid, sig)`**. If multiple threads do not block that signal, the kernel may choose an eligible thread to receive it.
- **Thread-directed signal:** sent to a specific thread, for example via **`pthread_kill()`** or a synchronous signal triggered by that thread's own operation.

Signal disposition is a process-wide attribute, whereas the signal mask is a per-thread attribute. Each thread can block or unblock different signals. New threads typically inherit the signal mask of the creating thread.

This matters when designing a multithreaded server: if you want one dedicated thread to receive signals using **`sigwaitinfo()`**, block the relevant signals before spawning other threads so they inherit the configured mask.

### 2.3. Signal Masks

The signal mask specifies which signals are currently blocked for the current thread. A blocked signal can still be generated and become pending; it is not delivered until unblocked or synchronously consumed via an appropriate API.

Common APIs:

- **`sigemptyset()`** and **`sigfillset()`**: initialize a signal set.
- **`sigaddset()`** and **`sigdelset()`**: add or remove a signal from a set.
- **`sigprocmask()`**: change the signal mask in single-threaded programs; in multithreaded programs, use **`pthread_sigmask()`**.
- **`sigpending()`**: query pending signals.
- **`sigaction()`**: configure disposition and handler.

Do not alter the signal mask casually around a code section without understanding when signals might arise during that window. Block/unblock operations must be coordinated with how signals are received and with application state.

## 3. Standard Signals and Real-Time Signals

### 3.1. Standard Signals Can Be Coalesced

With standard signals, multiple occurrences of the same signal number while that signal is already pending are typically coalesced into a single pending state. For example, if **`SIGUSR1`** is blocked and sent 5 times before being unblocked, the program must not assume it will receive 5 separate deliveries.

This means standard signals work well for "something needs checking," but are unsuitable for accurately counting event occurrences.

A classic example is **`SIGCHLD`**: multiple child processes can terminate before the parent handles the signal. The parent should call **`waitpid()`** in a loop to reap all terminated children, rather than assuming one signal equals exactly one child.

### 3.2. Real-Time Signals Are Queued

POSIX real-time signals can queue multiple instances of the same signal, subject to system resource limits. They support attaching a small value via **`sigqueue()`** and follow standard priority/ordering rules.

However, real-time signals are still not a general-purpose message queue:

- The number of pending signals is bounded by system resources.
- **`sigqueue()`** can fail when the limit is exceeded.
- The attached payload is a **`sigval`** value, not an arbitrary buffer.
- There is no persistent storage across process exit or machine reboot.
- The consumer must still validate and process application state.

Real-time signals are appropriate only when event counts, small payloads, and queue-full policies are clearly bounded.

### 3.3. Comparison Table

| Characteristic | Standard Signal | Real-Time Signal |
|---|---|---|
| Multiple occurrences while pending | May be coalesced | Can queue multiple instances |
| Payload | Basic signal info | Can attach **`sigval`** via **`sigqueue()`** |
| Limits | Pending per signal rules | Subject to queue/resource limits |
| Ordering | Do not assume ordering across different standard signals | Follows POSIX priority and ordering rules |
| Durability | Not durable storage | Not durable storage |
| Purpose | Notify of an event requiring inspection | Notify multiple small instances within bounds |

## 4. Signal Handlers and Async-Signal-Safe Constraints

### 4.1. Handlers Can Interrupt a Thread at Any Point

A signal handler can execute asynchronously, interrupting a thread while it is inside a library function. If the handler invokes a function holding inconsistent internal state, it can cause deadlock or state corruption.

For instance, **`printf()`** might be holding an internal I/O library lock when a signal arrives. If the handler also calls **`printf()`**, the thread can self-deadlock or encounter unsafe behavior.

Inside a handler, perform only minimal operations and use only functions standardized as **async-signal-safe**. Tasks such as memory allocation, complex logging, acquiring mutexes, accessing containers, or calling general application APIs are generally unsafe.

### 4.2. Using `volatile sig_atomic_t` for Simple Flags

A common pattern is having the handler only set a **`volatile sig_atomic_t`** flag:

~~~c
#include <signal.h>

static volatile sig_atomic_t stop_requested = 0;

static void handle_signal(int signo) {
    (void)signo;
    stop_requested = 1;
}
~~~

The main thread checks the flag at a safe point and performs shutdown. **`volatile sig_atomic_t`** fits simple communication between a handler and the interrupted thread under the C signal model; it is not a general-purpose synchronization primitive across multiple threads and does not protect complex data structures.

In multithreaded programs, do not use this flag as arbitrary synchronization between a handler that might run on one worker and another thread reading the flag. If centralized signal handling is needed, block signals in all threads and use **`sigwaitinfo()`** or **`signalfd`**; if an event loop must be woken, a self-pipe with clear lifetime and descriptor synchronization rules can be used.

Handlers must not call **`malloc()`**, **`free()`**, **`printf()`**, **`pthread_mutex_lock()`**, or other non-async-signal-safe functions. Heavy business logic should also not run inside a handler.

### 4.3. Registering a Handler with `sigaction()`

**`sigaction()`** lets you specify a handler, additional mask, and behavior flags:

~~~c
#include <signal.h>
#include <string.h>

static volatile sig_atomic_t stop_requested = 0;

static void handle_signal(int signo) {
    (void)signo;
    stop_requested = 1;
}

int main(void) {
    struct sigaction action;
    memset(&action, 0, sizeof action);

    action.sa_handler = handle_signal;
    sigemptyset(&action.sa_mask);
    action.sa_flags = 0;

    if (sigaction(SIGINT, &action, NULL) == -1) {
        return 1;
    }

    while (!stop_requested) {
        /* Main work; needs a wakeable waiting mechanism. */
    }

    /* Perform shutdown on the main thread. */
    return 0;
}
~~~

This example demonstrates registering a handler and is not a complete production wait loop. A tight polling loop wastes CPU; real applications should combine the flag with a wakeable wait mechanism, or consume signals synchronously via **`sigwaitinfo()`**/**`signalfd`**.

**`SA_RESTART`** can request automatic restart of certain system calls after a signal, though not all APIs are restarted and details depend on the call and OS. Programs must still handle **`EINTR`** when an API can return due to signal interruption.

### 4.4. Why Should Handlers Not Do the Main Work?

A handler should record the event and return control to normal execution. Operations like closing batches of connections, flushing files, logging, freeing objects, or locking multiple mutexes should happen in a controlled application context.

    Signal arrives
         |
         v
    Minimal handler
    (set flag / wake loop)
         |
         v
    Main loop observes notification
         |
         v
    Normal shutdown or event processing

This reduces the risk of calling unsafe functions inside handlers and supports orderly shutdown.

## 5. Receiving Signals Synchronously with `sigwaitinfo()`

### 5.1. Replacing Handlers with a Dedicated Signal Thread

An approach often easier to manage in multithreaded programs is blocking target signals in all threads, then spawning a thread dedicated to waiting for them with **`sigwait()`** or **`sigwaitinfo()`**.

That thread receives signals synchronously in normal control flow, so it can call ordinary application functions as long as synchronization and lifecycle rules are respected.

Pseudocode:

~~~c
sigset_t set;
sigemptyset(&set);
sigaddset(&set, SIGINT);
sigaddset(&set, SIGTERM);

/* Block before spawning workers so new threads inherit the signal mask. */
pthread_sigmask(SIG_BLOCK, &set, NULL);

/* Spawn the signal thread. */
for (;;) {
    siginfo_t info;
    int signo = sigwaitinfo(&set, &info);

    if (signo == SIGINT || signo == SIGTERM) {
        request_graceful_shutdown();
        break;
    }
}
~~~

This pseudocode focuses on sequencing; real programs must check return codes from **`pthread_sigmask()`** and **`sigwaitinfo()`**, manage the signal thread's lifecycle, and avoid spawning multiple threads waiting on the same signal unintentionally.

### 5.2. `sigwait()` and `sigwaitinfo()`

- **`sigwait()`** waits for a signal in a set and returns the signal number via an output parameter.
- **`sigwaitinfo()`** additionally returns details in **`siginfo_t`**, depending on the signal source.
- **`sigtimedwait()`** supports waiting with a timeout.

These APIs consume signals synchronously, preventing asynchronous handlers from interrupting library calls mid-execution. This is often a clean option for multithreaded servers handling **`SIGINT`**/**`SIGTERM`** in one central place.

### 5.3. Linux `signalfd`

Linux provides **`signalfd()`** to receive signals through a file descriptor monitorable with **`poll()`**, **`epoll()`**, or an event loop. The application blocks the target signals and reads signal records from the signalfd.

**`signalfd`** helps integrate signals into an event loop alongside sockets and timers. It is a Linux-specific API, not portable POSIX. The signal mask must still be configured properly across threads; if another thread leaves the signal unblocked, the signal may be delivered via normal disposition instead of going to the signalfd as intended.

## 6. Signals Only Notify; True State Lives Elsewhere

### 6.1. `SIGCHLD` Example

When a child process changes state, the parent may receive **`SIGCHLD`**. However, the signal does not contain the exit statuses of all children. The parent must call **`waitpid()`** to read statuses and reap kernel resources.

Handling pattern:

~~~c
#include <sys/types.h>
#include <sys/wait.h>
#include <signal.h>
#include <errno.h>

static volatile sig_atomic_t child_event = 0;

static void on_sigchld(int signo) {
    (void)signo;
    child_event = 1;
}

/* On the main thread, when child_event is observed: */
static void reap_children(void) {
    int status;

    for (;;) {
        pid_t result = waitpid(-1, &status, WNOHANG);

        if (result > 0) {
            /* Handle the exit status of the reaped child. */
            continue;
        }
        if (result == 0) {
            /* No more terminated children at this moment. */
            break;
        }
        if (result == -1 && errno == EINTR) {
            continue;
        }
        break;
    }
}
~~~

This illustrates the child-reaping loop; a full implementation must coordinate the flag with a mechanism to wake the main loop. The **`waitpid()`** loop is essential because a single **`SIGCHLD`** can represent multiple children that exited while the signal was pending.

### 6.2. Timer Example

**`SIGALRM`** can signal timer expiration, but if the signal is blocked or the program is busy, multiple expirations should not be assumed to produce separate callbacks. With POSIX timers, **`timer_getoverrun()`** can query the overrun count in certain timer signal notification scenarios.

If exact tick counting or event-loop integration is needed, consider `timerfd` on Linux or platform-appropriate timer/event APIs. Regardless of the API, distinguish the expiration instant from whether the application has finished the corresponding work.

### 6.3. Payload-Free Signal Example

A process sends **`SIGUSR1`** to signal "new configuration available." The receiving process must not infer that the signal carries the configuration. It should read the configuration from a file, shared memory, or defined IPC channel, then verify version and integrity.

If multiple configuration updates occur before the receiver handles the signal, standard signals may coalesce. This is fine when the semantics are "read the latest version." If every individual update must be processed, each record must be stored in a queue or log.

## 7. Event Notification and Shared Predicates

### 7.1. Notifications Are Not Predicates

In concurrent programming, a **predicate** is the logical condition a consumer needs to check, such as **`queue_not_empty`**, **`shutdown_requested`**, or **`available_slots > 0`**.

A condition variable only lets a thread wait until the predicate might have changed. The condition variable itself does not store predicate state and does not count signals.

Correct pattern:

~~~c
pthread_mutex_lock(&shared->mutex);

while (!shared->queue_not_empty && !shared->shutdown) {
    pthread_cond_wait(&shared->not_empty, &shared->mutex);
}

/* Predicate has been verified while holding the mutex. */
if (shared->queue_not_empty) {
    consume_one_item(shared);
}

pthread_mutex_unlock(&shared->mutex);
~~~

The producer updates the predicate under the same mutex and calls **`pthread_cond_signal()`** or **`pthread_cond_broadcast()`**. The consumer checks inside a **`while`** loop because spurious wakeups can occur or another consumer may have taken the data before the woken thread resumes.

### 7.2. Lost Wakeups

If a consumer checks the predicate without holding the mutex, the producer could update state and emit the notification right between the check and when the consumer enters wait. The consumer then sleeps even though data is ready. This is a lost wakeup.

Mutexes and condition variables are designed to coordinate checking the predicate with entering the wait state. Conditions must be checked and updated under the same mutex; the notification is merely a cue for the waiter to recheck the condition.

### 7.3. `signal` and `broadcast`

- **`pthread_cond_signal()`** wakes one waiting thread.
- **`pthread_cond_broadcast()`** wakes all waiting threads.

Choose the API based on business conditions. If one new item only lets one consumer proceed, `signal` is usually appropriate. If shutdown or a state change affects every waiter, `broadcast` is generally necessary. After waking, each waiter must still check the predicate under the mutex.

## 8. Event and Counter Primitives

### 8.1. POSIX Semaphores

A semaphore stores a synchronization counter:

- **`sem_post()`** increments the counter and may wake a waiter.
- **`sem_wait()`** decrements the counter if greater than 0; if 0, the call blocks.
- **`sem_trywait()`** attempts to acquire a token without blocking.
- **`sem_timedwait()`** waits for a bounded duration.

Semaphores differ from condition variables in that tokens/counts are retained. If **`sem_post()`** happens before the consumer calls **`sem_wait()`**, the token remains available for the consumer to acquire later. However, a semaphore only stores a token count; it does not store payloads or individual job identifiers.

If each post represents a job, the payload must live in a queue or another data structure; the consumer uses the semaphore to know an item can be taken.

### 8.2. Linux `eventfd`

**`eventfd()`** creates a file descriptor backed by a 64-bit counter in the kernel. Processes or threads can write a 64-bit value to add to the counter and read to retrieve the accumulated value. The file descriptor can be monitored with **`poll()`** or **`epoll()`**.

Default behavior: one **`read()`** retrieves the current counter value and resets it to 0. With the **`EFD_SEMAPHORE`** flag, each **`read()`** returns 1 and decrements the counter by 1.

Conceptual example:

~~~c
#include <sys/eventfd.h>
#include <stdint.h>
#include <unistd.h>
#include <errno.h>

int notify_fd = eventfd(0, EFD_NONBLOCK | EFD_CLOEXEC);

uint64_t one = 1;
if (notify_fd != -1) {
    ssize_t n = write(notify_fd, &one, sizeof one);
    /* Handle EAGAIN and other errors per policy. */
}
~~~

**`eventfd`** is useful for waking an event loop or counting accumulated notifications. It holds no business payload and is not a durable log. If the counter reaches its limit, writes can block or return **`EAGAIN`** in non-blocking mode; applications must define how to handle this.

### 8.3. Windows Event Objects

Windows provides Event objects with two modes:

- **Auto-reset event:** one waiter is woken and the signaled state automatically resets.
- **Manual-reset event:** the state stays signaled until the application resets it; multiple waiters can be woken.

An Event object represents a signaled/not-signaled state, not a payload queue. Multiple **`SetEvent()`** calls while already signaled do not create multiple distinct records. If token counting is needed, a Windows semaphore fits better; if payloads are needed, use a queue or another IPC object.

### 8.4. Comparison Table of Notification Primitives

| Primitive | What Is Stored | Carries Business Payload? | If Emitted Before Consumer Waits |
|---|---|---|---|
| POSIX condition variable | Does not store notification count | No | Signal may have no effect; predicate must hold state |
| POSIX semaphore | Token counter | No | Token remains for consumer to take |
| Linux `eventfd` | 64-bit counter | Only counter value | Counter accumulates |
| Windows Event | Signaled state | No | Auto/manual reset preserves state per mode |
| Standard signal | Pending state per signal number | No | Multiple emissions may coalesce |
| Real-time signal | Bounded queue of signal instances | Small `sigval` | Pending instances are queued within limits |

None of the primitives in this table provides durable business storage across restarts. Counters or event states live only for the lifetime of the corresponding kernel object.

## 9. Readiness Notification in Network Programming

### 9.1. Readiness Is Not Data

APIs such as **`select()`**, **`poll()`**, **`epoll()`**, or **`kqueue`** notify that a descriptor can perform an I/O operation without blocking according to readiness conditions at the moment of reporting.

For example, a socket reported readable means reading can proceed without blocking in its current state; it does not mean a complete application packet is available. **`recv()`** may return fewer bytes than a protocol header or payload requires. The application must still handle partial reads, framing, EOF, and errors.

Similarly, writable usually only indicates the send buffer has some free space; it does not guarantee an entire large payload will be written in one call.

### 9.2. Level-Triggered and Edge-Triggered

- **Level-triggered:** as long as the readiness condition remains true, the system keeps reporting the event. For instance, if a socket still has unread data, poll continues reporting readable.
- **Edge-triggered:** notifications primarily tie to transitions into the ready state. With **`epoll`** edge-triggered mode, applications typically must use non-blocking I/O and read/write until **`EAGAIN`**; stopping early can leave remaining data without generating a new edge wakeup.

Edge-triggered mode can reduce notification counts but requires careful state handling. A readiness event is not a record for each packet or each send call.

### 9.3. One Event Can Represent Multiple Data Units

A single event-loop wakeup for a readable socket may read multiple packets or chunks. Conversely, one large packet may require multiple reads. Therefore, applications need a parsing loop driven by actual bytes received.

Do not count callback invocations to infer packet or message counts. Count messages only after the parser identifies protocol-level boundaries.

### 9.4. Timers and Completion Events

Completion-based APIs report that an I/O operation has finished; readiness-based APIs report that an operation can proceed. These are two different models.

With completion, the application still needs to inspect the result, completed byte count, and error status. A completion notification does not mean higher-level business work is finished—for example, that data has been committed to a database.

## 10. Integrating Signals with Event Loops: Self-Pipe and `signalfd`

### 10.1. Self-Pipe Technique

On POSIX, a classic technique creates a non-blocking pipe. The signal handler simply writes one byte to the pipe's write end; the event loop monitors the read end alongside other sockets. When the pipe becomes readable, the event loop knows a signal needs handling in normal execution context.

Illustrative example:

~~~c
#include <signal.h>
#include <unistd.h>
#include <errno.h>

static int signal_pipe_write_fd = -1;

static void on_sigint(int signo) {
    int saved_errno = errno;
    unsigned char byte = (unsigned char)signo;

    if (signal_pipe_write_fd != -1) {
        (void)write(signal_pipe_write_fd, &byte, 1);
    }

    errno = saved_errno;
}
~~~

The write end must be configured non-blocking before installing the handler. **`write()`** is async-signal-safe. If the pipe is full, **`write()`** may return **`EAGAIN`**; a full pipe is already readable, so the event loop already has a pending notification. The handler must stay minimal and perform no complex I/O.

The self-pipe only converts a signal into a wakeup marker. The byte in the pipe is not a full business payload; the event loop must still query the associated state or queue.

### 10.2. Linux `signalfd`

**`signalfd`** lets an event loop read signal records directly from a file descriptor. This avoids asynchronous handlers for blocked signals and integrates with **`epoll()`**.

Target signals must be blocked in all threads that could receive them and configured before spawning workers. If a signal is unblocked in another thread, it may be delivered to that thread via normal disposition instead.

### 10.3. Which Mechanism to Choose?

- Use a minimal handler when simple reaction and broad portability are needed.
- Use **`sigwaitinfo()`** when you want a dedicated thread to process signals synchronously.
- Use a self-pipe when waking an event loop portably on POSIX.
- Use **`signalfd`** if a Linux application wants signal integration via a file descriptor.
- Use `timerfd`/`eventfd` when pollable counters or timers are needed on Linux.

Do not choose solely by line count. Consider signal masks, portability, coalescing semantics, queuing capability, and error policies.

## 11. Notification, Queues, and Durable Storage

### 11.1. Three Layers to Distinguish

A design may have three layers:

    Durable log / database
       (records to retain)
                |
                v
       Work queue / shared state
       (pending payloads)
                |
                v
       Notification primitive
       (wakes consumer)

A notification may simply say "the queue might be non-empty." The payload still sits in the queue. When the consumer wakes, it drains the queue until empty or a batch limit is reached.

If only notifications are used without storing work state elsewhere, the consumer may not know what data to process. If notifications coalesce or are missed while no waiter is active, event information may be unrecoverable.

### 11.2. Coalescing Can Be Desirable

Some events only care about the latest state:

- Configuration changed.
- UI needs redrawing.
- Socket became readable.
- A child needs reaping.
- Worker needs to check shutdown flag.

In such cases, coalescing multiple notifications into one can be efficient. The consumer simply reads the latest state.

Conversely, if each event is a distinct transaction such as a payment, order, or audit record, coalescing that drops counts or contents is unacceptable. Each event needs a record in a queue/log/database with a clear lifecycle.

### 11.3. Acknowledgment and Retries

If work completion must be guaranteed, the queue should retain messages until the consumer acknowledges according to system semantics. Under at-least-once delivery, messages can be redelivered; consumers need idempotency or deduplication.

Signals or event notifications do not automatically provide ACKs, retries, or redelivery. They can only wake workers to inspect a queue that implements its own delivery semantics.

### 11.4. Persistence Across Restarts

A pending signal, `eventfd` counter, condition variable notification, or Windows Event state is not persistent storage across reboots. If the machine shuts down or the process exits, notification state can vanish with the kernel object.

If processing must survive restarts, persist work to a durable queue, write-ahead log, or database before relying on notifications to wake consumers. After restart, consumers scan the persistent store and resume from committed state.

## 12. Race Conditions Between State and Notification

### 12.1. Update State First, Notify After

A producer–consumer flow can follow this sequence:

1. Producer locks mutex.
2. Producer writes payload and updates predicate **`queue_not_empty`**.
3. Producer emits notification or signals condition variable.
4. Producer unlocks mutex.
5. Consumer wakes, locks mutex, and checks predicate.
6. Consumer retrieves payload and updates queue state.

If the notification is emitted before the payload is ready, the consumer could wake and observe invalid state. Always publish consistent state before notifying.

### 12.2. Notifications Can Coalesce; State Must Hold Enough Information

If 10 jobs are added to a queue yet only one notification is observed, the consumer can still process all 10 jobs provided the queue holds all payloads and the consumer drains the queue per protocol.

A solid model is: notifications wake the consumer, while the queue/state dictates how much work exists. Do not assume one notification equals one item unless the primitive and protocol strictly guarantee it.

### 12.3. Shutdown and Waking Waiters

When stopping an application, merely setting **`shutdown = true`** is insufficient if workers are sleeping on condition variables, semaphores, or I/O waits. You must broadcast/post or invoke an appropriate wakeup mechanism so waiters get a chance to observe the new state.

A shutdown protocol should specify:

- Who is allowed to set shutdown state.
- How all waiting workers are woken.
- How workers finish in-flight work.
- How remaining queued payloads are handled.
- When descriptors are closed and queues released.
- Whether shutdown state must be persisted durably.

## 13. Security and Reliability of Signals/Events

Signals can be sent from other processes if OS permissions and policies permit. Receiving **`SIGUSR1`** or an event must not be treated as proof of a trusted sender.

Principles:

- Restrict permissions and identities of parties allowed to send signals or open event objects.
- Never use signal numbers to transmit sensitive data.
- Verify actual state before acting.
- Guard against repeated actions using a state machine or idempotency if notifications may repeat.
- Rate-limit notification handling to prevent CPU exhaustion.
- Never let signal handlers call non-async-signal-safe functions.
- Check errors from **`sigqueue()`**, **`write()`**, **`sem_post()`**, and equivalent APIs.
- Log processing status in a safe context, not via complex logging inside handlers.

Spurious or repeated notifications can cause denial of service if each wakeup triggers expensive work. Consumers should validate predicates, verify payloads at the data source, and apply rate limits.

## 14. Observability and Debugging

Useful metrics depend on the primitive:

| Category | Metrics | Questions to Answer |
|---|---|---|
| Signal | Signals received, pending, send errors | Are signals coalescing or hitting queue limits? |
| Queue | Queue depth, enqueue/dequeue rates | Where are payloads accumulating? |
| Event loop | Wakeup counts, event batches, handling time | Are there excessive wakeups or under-read data? |
| Semaphore/`eventfd` | Counter value, wait/post counts, `EAGAIN` | Is there token imbalance or abnormal counter growth? |
| Condition variable | Waiter count, wakeup count, predicate | Are there spurious wakeups, lost wakeups, or un-woken waiters? |
| Durability | Commit position, ACK, retry, replay | Can work recover after restart? |
| Latency | Time from enqueue to processing | Are consumers waking slowly or are queues congested? |

When investigating "lost events," check three layers separately: was the event generated, was the notification delivered, and does the underlying data/state still exist? These three questions usually point to different root causes.

## 15. When to Use Signals, Events, Semaphores, or Message Queues?

| Need | Usually Suitable Mechanism | Reason |
|---|---|---|
| Request process termination | **`SIGTERM`** followed by orderly shutdown | Signal is a simple control notification |
| Detect child state change | **`SIGCHLD`** + **`waitpid()`** loop | Signal prompts parent to query kernel state |
| Count pending tokens/jobs | Semaphore or counter | Counter holds token count |
| Wake a Linux event loop | **`eventfd`**, **`signalfd`**, **`timerfd`** | File descriptors integrate with poll/epoll |
| Wait on a shared predicate | Mutex + condition variable | State is checked under a mutex |
| Transfer per-message payloads | Message queue or message-oriented socket | Preserves boundaries and content per message |
| Persist every transaction for recovery | Durable queue, log, or database | Retains payloads and state across restarts |
| Monitor socket readiness | **`poll`**, **`epoll`**, **`kqueue`**, IOCP | Reports I/O readiness; application reads/writes data |

No single primitive fits every scenario. Choose based on what must be stored: a status flag, a counter, a predicate, a payload, or a durable record.

## 16. Common Misconceptions

**"Each signal corresponds to one event."** Standard signals can coalesce while pending. If individual event counts matter, use an appropriate counter or queue.

**"Receiving `SIGCHLD` tells you which child exited."** The signal only indicates state may have changed; the parent needs **`waitpid()`** to query and reap each child.

**"Condition variables save notifications for future waiters."** No. A signal with no active waiter is not stored as a token; the predicate must retain state and be checked under a mutex.

**"Semaphores hold payloads."** Semaphores only hold a token counter. Payloads belong in a queue or another data structure.

**"A readable socket means a complete message arrived."** Readiness only indicates a read can proceed; stream protocols still require framing and partial-read handling.

**"One event-loop callback equals one packet."** One callback may read multiple packets or part of one packet. Count at the parser layer.

**"`eventfd` is a durable event log."** `eventfd` only holds a counter for the lifetime of the kernel object; it does not persist business records across restarts.

**"Handlers can call `printf` or lock a mutex."** Handlers run asynchronously and may only call async-signal-safe functions. Defer processing to normal execution flow.

**"If a notification is lost, the data is definitely lost."** If the payload was already stored in a queue or durable log, the consumer can recover by checking state and draining the queue. Notifications and payloads have different lifecycles.

## 17. Connections to Computer System Foundations

Signals and event notifications connect several topics:

- **Processes and threads:** signal masks, signal delivery, and thread scheduling determine which thread receives notifications.
- **Operating system:** the kernel manages pending signals, file descriptors, semaphores, event objects, and I/O state.
- **Synchronization:** mutexes, condition variables, semaphores, and atomic operations protect state and predicates.
- **Networking:** readiness notifications wake event loops; socket APIs retrieve actual payloads.
- **Memory:** notifications are typically separate from data storage; shared state requires clear memory ordering and lifetimes.
- **Distributed systems:** message queues, durable logs, ACKs, and retries are necessary when information must survive process or machine failures.
- **Observability:** correlation IDs, queue depth, event counters, and latency help distinguish notifications from actual work.

When designing a notification mechanism, ask: what condition does the notification represent, can it coalesce or repeat, where does the payload live, what state does the consumer query, what happens if the consumer is not yet waiting or is restarting, and must every event be recovered after failure? Answering these questions clearly helps pick the right primitive and avoid mistaking a wakeup for stored or processed data.
