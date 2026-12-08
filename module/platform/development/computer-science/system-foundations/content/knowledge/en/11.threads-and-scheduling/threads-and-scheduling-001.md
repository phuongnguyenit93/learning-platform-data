# What Is a Thread: Private Stack and Shared Address Space

A **thread** is a stream of execution inside a **process**. A process can have a single thread or multiple threads performing work concurrently. Threads within the same process share the virtual address space and many process resources, but each thread has its own CPU context and private stack.

These two characteristics explain why threads can exchange data quickly through memory, while also explaining why multithreaded programs need synchronization mechanisms. To understand how the operating system schedules threads, manages memory, and handles contention, we first need to distinguish the state belonging to each individual thread from the resources shared by the entire process.

## 1. Distinguishing Processes and Threads

A process is the execution environment managed by the operating system. It has a virtual address space, program code, data, dynamically allocated memory regions, and resources such as open files. A thread is an execution path inside that environment: it can execute program instructions, call functions, pause, and resume independently of other threads.

| Aspect | Process | Thread |
| --- | --- | --- |
| Role | Execution environment and resource owner | Unit of execution inside a process |
| Address space | Has its own virtual address space | Shares the process's address space |
| CPU context | Contains one or more execution threads | Has its own program counter and register set when managed by the OS as a thread |
| Stack | Each thread in the process has its own stack | Has a private stack to store function call state |
| Data exchange | Usually requires inter-process communication mechanisms | Can read and write shared memory directly |

Two ordinary processes are isolated by their separate virtual address spaces. One process cannot arbitrarily read another process's memory; to exchange data, they need mechanisms such as pipes, sockets, or explicitly configured shared memory.

Threads in the same process can access the shared memory regions owned by the process. Therefore, they typically exchange data more conveniently and avoid some inter-process communication overhead. In return, one thread writing data while another thread is reading or writing the same data can cause synchronization bugs.

## 2. Private State of Each Thread

To be able to pause and later resume at the exact right spot, each thread needs its own **execution context**. For an OS-scheduled thread, this context typically includes:

- **Program counter:** identifies the next instruction to execute.
- **CPU registers:** hold operands, intermediate results, pointers, and the thread's processing state.
- **Stack pointer:** points to the current position in the thread's stack.
- **Private stack:** stores information for function calls and automatic variables that require storage.
- **Thread state and management metadata:** such as ready, running, or waiting state; the exact representation depends on the operating system.

When a thread calls a function, the program must save information so it can return to the call site after the function finishes. That information, along with call-related data, is usually organized into a **stack frame**. A frame can contain the return address, parameters, local variables, and temporary data. The compiler may keep some variables in registers, eliminate unnecessary variables, or optimize the stack frame; therefore, you should not assume that every local variable in source code always corresponds to a memory slot on the stack.

Each thread has its own stack so that function calls in one thread do not overwrite the stack frames of another thread. For example, if two threads both run the `calculate` function, each function call has its own automatic variables and call state.

Thread stacks are typically separate virtual address ranges located within the same process address space. Whether the stack grows upward or downward in addresses depends on the architecture and system conventions; programs should not rely on a fixed growth direction.

## 3. Shared Address Space

The virtual address space describes the addresses that program code can use. The operating system and memory hardware map these address regions to physical memory or to contents loaded from files when needed.

Within the same process, threads typically see the same regions such as:

- **Program code and mapped libraries:** threads can execute the same machine instructions.
- **Global data and `static` variables:** a single storage location accessed by multiple threads.
- **Heap:** dynamically allocated region, often used to create objects that can be referenced by multiple threads.
- **Mapped memory regions:** for example, memory-mapped files or shared memory regions established by the process.

Each thread still uses its own private stack and has its own register state. In addition, some systems provide **thread-local storage**: a variable with a shared name in source code, where each thread has an independent storage instance.

The diagram below illustrates the conceptual relationship. Regions are drawn side by side for clarity and do not represent sizes, address ordering, or the specific layout of any particular operating system.

```mermaid
flowchart TB
    P[Process P<br/>Single virtual address space]
    P --> CODE[Program code and libraries<br/>Shared]
    P --> GLOBAL[Global and static data<br/>Shared]
    P --> HEAP[Heap and mapped memory<br/>Shared]
    P --> TA[Thread A]
    P --> TB[Thread B]
    TA --> CA[PC and registers A<br/>Private]
    TA --> SA[Stack A<br/>Private]
    TB --> CB[PC and registers B<br/>Private]
    TB --> SB[Stack B<br/>Private]
```

The key takeaway is that **sharing an address space does not mean sharing all state**. Two threads can read the same global variable, yet each thread still has its own execution position and private stack to track its own function calls.

## 4. Example: Two Threads, Two Stacks, and One Shared Variable

The C example below creates two POSIX threads. Each thread increments its own `local_count` variable and both increment the global `shared_counter` variable.

```c
#include <pthread.h>
#include <stdio.h>

#define ITERATIONS 100000

static long shared_counter = 0;
static pthread_mutex_t counter_mutex = PTHREAD_MUTEX_INITIALIZER;

struct worker_arg {
    int id;
};

static void *worker(void *opaque) {
    struct worker_arg *arg = opaque;
    int local_count = 0;

    for (int i = 0; i < ITERATIONS; ++i) {
        ++local_count;

        pthread_mutex_lock(&counter_mutex);
        ++shared_counter;
        pthread_mutex_unlock(&counter_mutex);
    }

    printf("Thread %d: local_count = %d\n", arg->id, local_count);
    return NULL;
}

int main(void) {
    pthread_t threads[2];
    struct worker_arg args[2] = {{.id = 1}, {.id = 2}};
    int created = 0;

    for (int i = 0; i < 2; ++i) {
        if (pthread_create(&threads[i], NULL, worker, &args[i]) != 0) {
            fprintf(stderr, "Failed to create thread %d\n", i + 1);
            break;
        }
        ++created;
    }

    for (int i = 0; i < created; ++i) {
        pthread_join(threads[i], NULL);
    }

    if (created != 2) {
        return 1;
    }

    printf("shared_counter = %ld\n", shared_counter);
    return 0;
}
```

On a system supporting POSIX Threads, this can be compiled and run with:

```bash
cc -std=c11 -Wall -Wextra -pthread threads.c -o threads
./threads
```

The output may print the two `local_count` lines in different orders because the execution schedule is not fixed. Each line will have the value `100000`; after both threads finish, `shared_counter` will equal `200000`.

In this example:

- `local_count` is an automatic variable in `worker`. Each invocation of `worker` has its own stack frame, so the two threads do not increment the same `local_count` variable.
- `shared_counter` is a global variable. Both threads access the same location in the process's address space.
- `counter_mutex` is also shared state. The mutex ensures that only one thread at a time increments the shared variable inside the protected region.
- `args` is a local array in `main`. The program passes the address of each element to the corresponding thread and does not exit `main` until it has called `pthread_join` on all successfully created threads. Thus, the memory holding the arguments remains valid for the entire time the threads use it.

If you remove the mutex lock and unlock operations, the two threads can concurrently read and write `shared_counter` without synchronization. In C, such conflicting accesses create a **data race** and the program's behavior is undefined; the result may differ from `200000`. Being in shared memory does not automatically make an increment operation atomic.

## 5. Sharing Memory Requires Synchronization

When multiple threads read and write the same data, the program must define how they coordinate. Common mechanisms include:

- **Mutex:** protects a critical section so threads do not simultaneously perform updates that require mutual exclusion.
- **Atomic variables:** support read, write, or update operations that are atomic according to the language's memory model.
- **Condition variable:** allows a thread to wait until a condition involving shared data is satisfied.
- **Join or equivalent completion mechanism:** allows one thread to wait for another thread to finish before using its results or freeing data it needed.

Choose a mechanism based on the relationship between operations, not merely on whether a variable is declared global. A heap variable shared via a pointer needs synchronization just as much as a global variable. Conversely, an object read by multiple threads but modified by none may not need a lock, provided its lifetime and publication are properly managed.

The `volatile` keyword does not replace a mutex or atomics in multithreaded C/C++ programming. It does not guarantee atomic operations by itself and does not establish synchronization relationships between threads.

## 6. Common Misconceptions

**"Each thread has its own stack, so it cannot access another thread's data."** Incorrect. All stacks reside in the same process address space. If one thread holds a valid pointer to another thread's stack region, it can access that region by address. However, access still depends on memory protection permissions and, more importantly, the lifetime of the data. A private stack is not a security boundary between threads.

**"Local variables are always private."** An automatic variable in a single function invocation typically has storage private to that invocation. However, a local variable declared `static` has static storage duration for the lifetime of the program and is shared across function calls. A local variable can also hold a pointer to a shared heap object.

**"Passing a pointer transfers the data to the receiving thread's stack."** Incorrect. Passing a pointer only passes an address. The object the pointer refers to remains in its original memory location. Multiple threads can hold pointers to the same heap object, or a thread can receive a pointer to a variable on another thread's stack.

**"It is safe to return the address of a local variable for another thread to use."** Unsafe. When a function returns, the lifetime of automatic variables in that stack frame ends. The remaining pointer does not keep that memory valid. Use memory with a sufficiently long lifetime, such as a dynamically allocated object or a result buffer owned by the caller, while clearly defining which thread is responsible for freeing it.

**"Creating more threads does not use much memory because they share an address space."** Each thread still needs its own stack and management structures. If many threads are created, the total memory reserved for stacks can be significant. A stack that is too small can cause stack overflow; stacks that are too large or too many threads also increase resource consumption.

## 7. Connection to Operating System Scheduling

In a kernel-level thread model, the operating system can place individual threads on a ready queue and select threads to run on a CPU. When switching from one thread to another, the operating system saves the CPU context of the currently running thread and restores the context of the next thread. Because each thread has its own program counter, registers, and stack pointer, it can resume from its previous state.

Threads in the same process share an address space, so when switching between them, the operating system generally does not need to switch to a new process address space. Even so, context switching still incurs management overhead and can affect caches, memory, and performance. Moreover, multiple ready threads can only truly run simultaneously across multiple CPU cores; on a single core, they take turns using the CPU according to scheduling decisions.

Some runtime environments also provide user-level threads managed by the runtime and mapped onto one or more OS threads. The mapping affects which threads the OS schedules directly, yet the principles regarding shared data and synchronization still apply within the scope of threads that can access the same memory.

## Key Takeaways

- A process provides the environment and resources; a thread is an execution stream inside a process.
- Each thread has its own CPU context and private stack to track execution position, function calls, and local data.
- Threads in the same process share an address space, including program code, global data, the heap, and mapped memory regions.
- A private stack does not create memory isolation between threads. Pointers can allow one thread to access data owned by another thread, as long as the address and lifetime remain valid.
- Data that can be modified by multiple threads requires a clear synchronization rule to avoid data races and ordering bugs.
