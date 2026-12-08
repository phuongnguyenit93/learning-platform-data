# Frequency, Core Count, CPI, and the Limits of Comparing CPUs

> **Chapter:** Computers and Execution  
> **Module:** COMPUTER_SCIENCE_FUNDAMENTALS — building computer science foundations through computational thinking, information representation, logic, algorithms, data structures, and complexity; connecting concepts to how programs run on operating systems, networks, databases, and real-world problems.

One computer advertises a **5 GHz** CPU with **16 cores**, while another has a **3 GHz** CPU with **8 cores**. Can we conclude the first machine is \((5/3)\times(16/8)\approx3.33\) times faster? **No.** Frequency tells you clock cycles per second in a given operating state, and core count tells you hardware capacity to execute multiple streams. They **do not by themselves tell you how much useful work each core completes per cycle**, whether the program can utilize multiple cores, or whether all cores actually sustain the advertised frequency throughout a measurement.

To reason more accurately, computer science and computer architecture use multiple metrics: **instruction count (IC)**, **cycles per instruction (CPI)**, **instructions per cycle (IPC)**, **physical core count**, **hardware thread count**, parallel efficiency, memory bandwidth and latency, and actual execution time. Even then, no single metric **is sufficient on its own** to rank CPUs for every problem.

This lesson centers on three sequential questions: **how much work does a CPU do per cycle?**, **how much of the work can run concurrently?**, and **how do we compare fairly on a specific workload?** Learners will build simple mathematical models, inspect each model's assumptions, analyze counterintuitive examples, and design verifiable measurements.

## 1. Learning objectives

After this lesson, learners will be able to:

1. Explain **clock frequency**, cycles, Hz/GHz units, and the limits of using GHz as a performance metric.
2. Apply the formula \(\displaystyle T_{\mathrm{CPU}}\approx IC\times CPI/f\) **within its valid assumption scope**, knowing each quantity and unit.
3. Distinguish **IC, CPI, IPC, clock cycles, elapsed time**, throughput, and response time.
4. Distinguish **physical cores**, **hardware threads**, **SMT/Hyper-Threading**, and software processes/threads.
5. Analyze effects of **parallelization**, Amdahl's Law, sequential fractions, overhead, resource contention, and load balance.
6. Explain the roles of **caches, RAM, branch prediction, pipelines, SIMD, IPC, turbo boost, and thermal throttling** in CPU comparisons.
7. Recognize the impact of **ISA, compiler, language, instruction counting rules, algorithms, and inputs** on IC/CPI and runtime.
8. Compute, check units for, and evaluate single-core, multi-core, and performance-per-watt examples.
9. Design benchmarks covering **latency, throughput, cold/warm states, tail latency, and energy**, avoiding mismatched comparisons.
10. Choose a CPU or optimization strategy tailored to the real workload rather than relying solely on GHz, core count, CPI, or a single synthetic score.

## 2. Clock frequency: cycles are not work

### 2.1. Hz is cycles per second

**Frequency** has unit **hertz (Hz)**, where \(1\ \mathrm{Hz}=1\) cycle/second. Common multiples:

\[
1\ \mathrm{MHz}=10^6\ \mathrm{Hz},\qquad
1\ \mathrm{GHz}=10^9\ \mathrm{Hz}.
\]

A clock domain running at **3 GHz** experiences roughly **3 billion cycles per second**, provided that frequency is sustained. Duration of one cycle:

\[
t_{\mathrm{cycle}}=\frac{1}{f}.
\]

For example, at \(f=3\times10^9\ \mathrm{cycles/s}\):

\[
t_{\mathrm{cycle}}=\frac{1}{3\times10^9}\ \mathrm{s}
\approx0.333\ \mathrm{ns}.
\]

This is the length of **one clock cycle**, **not the time to complete one machine instruction**. Some instructions need multiple cycles of latency, while the CPU can keep **multiple instructions in different pipeline stages** and retire more than one instruction per cycle on average.

### 2.2. One cycle can contain multiple activities

Modern CPUs typically have multiple stages: fetch, decode, register rename, resource allocation, execute, memory access, and retire/commit. These stages can **overlap** across multiple instructions.

~~~mermaid
flowchart LR
    A["Fetch"] --> B["Decode"]
    B --> C["Schedule / issue"]
    C --> D["Execute"]
    D --> E["Retire"]
~~~

This diagram only illustrates roles; not every CPU has the same stage count or microarchitectural order. A simple addition may execute with low latency inside a pipeline, yet when many independent additions are dispatched across multiple execution units, **throughput can exceed 1 addition per cycle**. Conversely, a cache miss can stall an instruction waiting on data for many cycles.

Thus it is incorrect to deduce: "a 3 GHz CPU = executes exactly 3 billion instructions per second". Converting cycles to work requires knowing **how many instructions complete per cycle**, and instructions themselves are not equivalent work units across architectures.

### 2.3. Different frequencies on the same CPU

In real operation, one encounters:

- **Base frequency:** an advertised reference clock under specified power/thermal and workload conditions from the manufacturer; not necessarily the clock all cores always run at.
- **Boost/turbo frequency:** a clock achievable under favorable conditions, typically dependent on active core count, temperature, and power limits.
- **Effective/observed frequency:** the clock inferred by software/counters over a **measurement window**, which can fluctuate with load.
- **Separate clock domains:** cores, memory, interconnects, or accelerators may operate in different clock domains.

Specific marketing terms vary by vendor and CPU generation; the GHz label on a box alone **does not tell you the frequency curve under your program's load**.

### 2.4. Frequency scaling and load levels

Many CPUs adjust frequency and voltage to balance performance, power, and heat (**DVFS — Dynamic Voltage and Frequency Scaling**). A CPU may boost briefly, then lower clocks once sustained load hits power or thermal limits.

Hypothetical example:

| State | Observed core frequency |
| --- | ---: |
| One thread running briefly under cool conditions | 4.8 GHz |
| Many cores running concurrently under sustained heavy load | 3.6 GHz |
| Device hot or power-limited | 2.5 GHz |

These numbers are **illustrative only**, not representative of any real product. They show why you cannot multiply **single-core boost frequency** by **total core count** and assume sustained chip-wide throughput.

### 2.5. Lower GHz can beat higher GHz

Suppose two cores execute **the same instruction count IC** for the same problem:

- Core A has \(f_A=4\ \mathrm{GHz}\), \(CPI_A=2\).
- Core B has \(f_B=3\ \mathrm{GHz}\), \(CPI_B=1\).

Using the model in the next section, average instruction processing rate:

\[
\frac{f_A}{CPI_A}=2\ \mathrm{Ginstr/s},
\qquad
\frac{f_B}{CPI_B}=3\ \mathrm{Ginstr/s}.
\]

Under those assumptions, **the 3 GHz Core B completes the same instructions faster**, because it takes fewer cycles per instruction. However, this comparison still assumes **IC and the meaning of each instruction are equivalent**. Across different ISAs or compilers, that assumption may fail.

## 3. The CPU time formula: IC × CPI ÷ frequency

### 3.1. Definitions of quantities

In a standard analytical model of a **workload running on one core**, define:

- \(IC\) (*Instruction Count*): total machine instructions completed under the defined counter, not source code line count.
- \(C\) (*Clock Cycles*): number of cycles in the relevant clock domain attributed to executing that work.
- \(CPI=C/IC\): average cycles per instruction.
- \(IPC=IC/C=1/CPI\): average instructions completed per cycle, using the exact same counting scope.
- \(f\): cycles per second, assumed **constant** or replaced by an effective frequency consistent with \(C\).
- \(T_{\mathrm{CPU}}\): CPU execution time of the modeled work.

For \(IC>0\):

\[
\boxed{
T_{\mathrm{CPU}}\approx
\frac{IC\times CPI}{f}
}
\]

If \(C=IC\times CPI\) and \(f=C/T\) are defined consistently over the same **interval and domain**, the mathematical relation \(T=C/f\) is direct. The \(\approx\) symbol emphasizes that applying it to a **real CPU and program** involves time-varying frequencies, domain-matched counters, idle/preemption handling, and differing definitions of CPU time.

### 3.2. Unit check

\[
\frac{
\text{instructions}\times
\left(\frac{\text{cycles}}{\text{instruction}}\right)
}{
\frac{\text{cycles}}{\text{second}}
}
=\text{seconds}.
\]

Unit checking avoids mistakes like multiplying \(IC\) by GHz instead of dividing, or plugging in \(3\) instead of \(3\times10^9\) when inputs are in Hz.

### 3.3. Time calculation example

Suppose a workload has:

\[
IC=6\times10^9\text{ instructions},
\quad CPI=1.5,
\quad f=3\times10^9\text{ cycles/s}.
\]

Cycle count:

\[
C=6\times10^9\times1.5=9\times10^9.
\]

Time:

\[
T_{\mathrm{CPU}}=\frac{9\times10^9}{3\times10^9}=3\text{ seconds}.
\]

This is a model exercise for the **measured compute portion**, not an assertion that a real run takes 3 seconds wall-clock when I/O, OS preemption, or multiple cores are involved.

### 3.4. Comparing time ratios

For two CPUs A and B running the same workload, the model gives:

\[
\frac{T_A}{T_B}
=
\frac{IC_A}{IC_B}
\times
\frac{CPI_A}{CPI_B}
\times
\frac{f_B}{f_A}.
\]

If instruction count is equal \(IC_A=IC_B\), the IC factor cancels. Yet across different compilers, ISAs, or algorithms, **do not cancel IC without evidence**. An architecture using fewer instructions is not guaranteed faster if each instruction costs more cycles or accesses memory differently.

### 3.5. Speedup ratio

Define speedup of B relative to A on the same task:

\[
S_{B/A}=\frac{T_A}{T_B}.
\]

If A takes 12 seconds and B takes 8 seconds, B achieves speedup \(12/8=1.5\times\), meaning runtime dropped by \(1-8/12=33.3\%\). Do not confuse "50% faster" in **speed** with "50% reduction in time"; both expressions require explicitly defining the measured quantity.

**Speedup ratios are meaningful only when completing the task under the same correctness criteria.** If B skips part of the data, uses lower precision, or computes wrong answers, lower runtime is not a valid performance improvement.

## 4. CPI and IPC: instruction throughput, not per-instruction latency

### 4.1. One instruction can take many cycles while IPC exceeds 1

Suppose a pipeline can issue multiple independent instructions per cycle. A multiplication has **3-cycle latency**, yet the execution unit can **accept a new multiplication every cycle**. With enough independent multiplications and no other bottlenecks, the CPU can retire an average of one multiplication per cycle once the pipeline fills.

Distinction:

- **Instruction latency:** time from starting an instruction until its result is ready per microarchitectural definition.
- **Execution-unit throughput:** operations that can start/finish on average over a cycle interval given sufficient independent work.
- **Program CPI:** total measured cycles divided by total instructions of the **entire instruction stream**.

One cannot take the latency of a single multiply instruction and call it the CPI of the entire application.

### 4.2. IPC can be greater than 1

If a thread retires on average **3 instructions per cycle** over a measured window, \(IPC=3\) and \(CPI=1/3\). This **does not mean any instruction runs in one-third of a physical clock cycle**. It reflects **overlapping and multi-issue capability** in a superscalar CPU.

IPC numbers are influenced by:

- Fetch/decode/dispatch/retire width.
- Number of execution units and dependencies between instructions.
- Cache hits/misses and memory latency.
- Branch prediction and misprediction recovery cost.
- Execution port, reorder buffer, register, and other resource limits.

A high-clock core with low IPC on the target workload can lose to a lower-clock core with higher IPC.

### 4.3. Weighted average CPI by instruction class

In an ideal model with instruction classes i, having \(N_i\) instructions of class i and an assigned "cycle cost" \(c_i\) such that total cycles decompose additively:

\[
C=\sum_i N_i c_i,\qquad
IC=\sum_i N_i,
\]

then:

\[
CPI=\frac{\sum_i N_i c_i}{\sum_i N_i}.
\]

Setting \(w_i=N_i/IC\), we obtain \(CPI=\sum_i w_i c_i\). This is a **weighted average model**, helpful in introductory exercises when additive class costs are assumed.

On superscalar, out-of-order, memory-level-parallel, or SMT CPUs, many instructions **overlap**; assigning a fixed independent cycle count to each class and summing accurately is very difficult. Counters such as *stalls*, *uops*, and cache misses help **analyze causes**, yet not every stall event adds directly into wall-clock cycles.

### 4.4. Weighted average example

Suppose a simple machine executes 1,000 instructions:

| Instruction type | Count | Modeled cycles/instruction |
| --- | ---: | ---: |
| Arithmetic | 500 | 1 |
| Memory read/write | 300 | 2 |
| Branch | 200 | 3 |

Total modeled cycles \(=500\times1+300\times2+200\times3=1,700\). Hence:

\[
CPI=\frac{1700}{1000}=1.7,\qquad
IPC\approx0.588.
\]

This is a **hypothetical cost table**, not measured CPI of a modern CPU. If instructions overlap or stalls interact, real total cycles can **differ from the simple product sum**.

### 4.5. Lower CPI does not always mean a faster program

CPU A runs \(IC_A=10\) billion instructions, \(CPI_A=0.5\), \(f_A=2\) GHz:

\[
T_A=\frac{10\times10^9\times0.5}{2\times10^9}=2.5\ \mathrm{s}.
\]

CPU B runs \(IC_B=4\) billion instructions, \(CPI_B=1\), \(f_B=2\) GHz:

\[
T_B=\frac{4\times10^9\times1}{2\times10^9}=2\ \mathrm{s}.
\]

Even though B's CPI is **twice as high**, B finishes faster because it needs **fewer instructions**. This exercise is especially important when comparing compilers or ISAs: CPI measures **cycles per counted instruction**, not cycles per **business unit of work**.

### 4.6. IPC does not directly measure application efficiency either

A CPU can retire vast numbers of instructions doing **object management, bounds checking, scheduling, or data formatting**, yet process fewer orders per second than another CPU achieving the same outcome in fewer instructions. High IPC does not tell you which fraction is **useful work**.

Conversely, a SIMD instruction operating on many elements can do huge useful work with **low** instruction count, yielding a lower IPC than users might expect. When evaluating optimizations, always tie IPC/CPI to **runtime and correct problem outputs**.

## 5. Instruction count: the same problem can need different instruction counts

### 5.1. One source line is not one machine instruction

Python example:

~~~python
total = sum(values)
~~~

This statement does not correspond to a single CPU instruction. It calls a function executing an iteration loop that may comprise thousands or millions of machine instructions depending on data, runtime, and element types. Similarly, a C loop:

~~~c
int sum(const int *values, int n) {
    int total = 0;
    for (int i = 0; i < n; ++i) {
        total += values[i];
    }
    return total;
}
~~~

can be compiled into machine code using **many scalar instructions**, **SIMD vectors**, unrolled loops, or a combination depending on optimization targets. Never estimate \(IC\) simply by counting source lines or loop trip counts.

### 5.2. ISA and complexity per instruction

The **ISA (Instruction Set Architecture)** defines the instruction set and architectural rules of the CPU. Two ISAs can express the same high-level operation using **different counts and types of instructions**. Even within one ISA, compiler versions or optimization levels can change:

- Load/store instruction counts.
- Function call frequency and inlining.
- Branch counts and branch layout.
- SIMD instructions, vector widths, or FMA usage.
- Stack management, register spills, and runtime checks.

Therefore **low IC does not guarantee speed** if instructions have different latencies/throughputs, poor cache behavior, or lower clock speeds. **High IC does not guarantee slowness** if instructions are simple and execute efficiently in parallel.

### 5.3. Compilation and optimization levels

In an environment with corresponding C tools, documentation examples might look like:

~~~sh
cc -O0 -c sum.c -o sum_debug.o
cc -O2 -c sum.c -o sum_optimized.o
~~~

The two builds can emit different instruction counts for the same source. `-O0` and `-O2` are **common flags** in GCC/Clang and compatible toolchains; they are **not mandated by the C language standard**. These commands are illustrative only, not commands run inside this lesson.

To compare CPU A and CPU B, record **compiler, version, optimization flags, target ISA, and libraries**. If A runs an unoptimized build while B runs a vectorized build, differences reflect primarily the **toolchain**, not GHz or microarchitecture.

### 5.4. "Retired instructions" is a counter-defined metric

CPU performance counters can report **retired instructions** — instructions considered completed under the architectural/counter definition. Distinguish related concepts carefully:

| Concept | General meaning |
| --- | --- |
| Source statements | Statements in source language |
| Compiler IR operations | Operations in intermediate representation |
| Architectural instructions | Instructions per the ISA |
| Retired instructions | Instructions counted as completed under counter contract |
| Micro-operations (*uops*) | Internal microarchitectural CPU operations |
| Business operations | Queries, records, requests, or business outcomes |

One architectural instruction can decompose into one or multiple micro-operations; paths vary across CPUs, and counting tools **are not strictly identical**. Dividing `cycles` from one scope by `instructions` from an unmatched counter or scope produces an invalid CPI.

### 5.5. Language and runtime affect IC

Suppose two programs both sort one million numbers:

- Version A uses an optimized library written in native code.
- Version B loops manually in a dynamic language with heavy type/object checks.

B's IC and CPI can differ dramatically, yet the causes include **algorithm, libraries, data representation, and runtime**, not just the CPU. If you care about task completion time, **measure the real application**; if comparing microarchitectures, use tightly controlled workloads.

### 5.6. Same ISA and same IC are still not enough

Suppose one sequence has **independent** multiplications, while another has **serially dependent** multiplications:

~~~text
Independent:   a=a*x; b=b*y; c=c*z; d=d*w
Dependent:     a=a*x; a=a*y; a=a*z; a=a*w
~~~

The multiplication count can be identical, yet the second dependent chain restricts **instruction-level parallelism**, altering CPI/IPC. Identical instruction counts do not guarantee identical cycles, even on **the exact same CPU**.

### 5.7. A better unit of comparison: correct work completed

Depending on the goal, units can be:

- **Valid HTTP requests** handled per second.
- **Records** processed correctly under the same rules.
- **Frames** rendered at the same quality.
- Time to complete **one build** with identical source and config.
- Time to process **one batch** with identical inputs and outputs.

IC/CPI/IPC help **explain why** runtimes differ. They do not replace verifying **equivalent outputs** and measuring **task execution time**.

## 6. Cores, hardware threads, processes, and parallelism

### 6.1. What does a physical core do?

A **CPU core** contains components to execute instructions for one or more hardware threads depending on design. A multi-core CPU can process **multiple independent instruction streams** simultaneously, yet overall performance also depends on shared resources:

- Last-level cache (LLC) and RAM bandwidth.
- Memory controllers, interconnects, and on-chip links.
- Package-wide power and thermal limits.
- I/O bandwidth and external devices.
- Operating system scheduling.

Not all cores on the same CPU are **identical**: some designs combine high-performance cores and power-efficiency cores with different capabilities/clocks.

### 6.2. Hardware threads differ from software threads

A **software thread** is an execution unit managed by a program/OS. A **hardware thread** or *logical processor* is a hardware context schedulable by the OS. A physical core may support one or more hardware threads.

**SMT (Simultaneous Multithreading)** allows one core to execute work from multiple hardware threads to utilize idle resources when one thread stalls. A common brand name for an SMT technology on certain CPUs is *Hyper-Threading*, though exact mechanics and effectiveness depend on architecture.

Hypothetical example:

| CPU | Physical cores | Hardware threads reported to OS |
| --- | ---: | ---: |
| CPU X, 1 thread/core | 8 | 8 |
| CPU Y, 2-thread SMT/core | 8 | 16 |
| CPU Z, heterogeneous core groups | 12 | Depends on hardware threads per group |

**16 logical processors does not mean 16 independent physical cores.** Two hardware threads on the same core share execution units, caches, and bandwidth; they do not double every resource of the core.

### 6.3. A single-threaded program does not automatically use all cores

~~~python
def sum_values(values: list[int]) -> int:
    total = 0
    for x in values:
        total += x
    return total
~~~

The function above, called once in an ordinary execution thread, **does not split the loop across multiple cores** simply because the machine has 32 cores. Utilizing multiple cores requires creating multiple parallel-capable threads/processes/tasks and partitioning work, or using a library that parallelizes internally.

A sequential algorithm can run faster on **one strong, high-clock core** than on many slower unused cores. That is why **single-thread** and **multi-thread** benchmarks answer different questions.

### 6.4. Concurrency is not necessarily parallelism

**Concurrency** means multiple tasks have overlapping progress under system management, such as CPU time-slicing or interleaving while waiting on I/O. **Parallelism** means multiple pieces of work genuinely execute simultaneously on separate execution hardware.

An `async` program handling thousands of connections can achieve high concurrency on few cores by not blocking cores on I/O. Yet if it uses a single thread for pure CPU arithmetic, adding more cores **does not speed up that computation loop**.

### 6.5. More cores improve throughput more often than single-request latency

Suppose a service needs 100 ms of CPU time to process each request sequentially on one core:

- One core can handle about 10 requests/second ignoring other overhead.
- Eight cores can raise **concurrent** request capacity if 8 requests are independent and other resources suffice.
- Yet **one single-threaded request** still needs roughly 100 ms of CPU time unless parallelized internally.

This simple example distinguishes **throughput** from **latency**. Under heavy load, queueing can worsen latency; under light load, spare throughput does not make one request faster.

### 6.6. Cores can contend for resources

If every core runs a thread streaming huge data from RAM, total bandwidth **does not scale linearly with core count**. Once RAM/interconnect saturates, adding threads increases wait times and contention.

Similarly, two threads heavily using vector execution units on the same SMT core can contend fiercely, yielding little throughput gain, none, or even slowdowns due to overhead and scheduling. **SMT is an opportunity to utilize idle hardware**, not a fixed speedup factor.

### 6.7. Synchronization can limit multi-core scaling

If multiple threads must update a shared data structure protected by a mutex, only one thread can enter the critical section at a time. Adding workers increases **lock wait time**:

~~~text
Worker 1: compute ── lock ── compute
Worker 2: compute ── wait ── lock ── compute
Worker 3: compute ── wait ── wait ── lock
~~~

Critical-section length and contention dictate scalability. Moreover, if an algorithm uses a barrier each step, fast cores wait for the slowest core. Core count cannot simply be multiplied into speed **when dependencies, synchronization, or shared resources exist**.

### 6.8. CPU-bound and I/O-bound

A **CPU-bound** workload is typically limited by compute capacity, instruction throughput, or CPU cache/memory behavior. An **I/O-bound** workload waits on disk, network, or DB, where adding cores may barely cut latency if the bottleneck lies in external devices.

Even "CPU-bound" needs deeper analysis: a program may be **memory-bound**, meaning the CPU waits on RAM/cache data rather than lacking arithmetic units. CPU utilization near 100% **does not prove** execution units are working efficiently.

## 7. Amdahl's Law: adding cores does not erase the sequential part

### 7.1. Model splitting runtime into serial and parallel parts

Suppose a program takes time \(T_1\) on one core. Within that time:

- Fraction \(s\) is **serial**, unable to speed up by adding workers in the model.
- Fraction \(1-s\) is **perfectly parallelizable** and divides evenly across p identical cores.
- Zero worker creation/synchronization overhead, zero contention, and unchanged algorithm.

Then:

\[
T_p=T_1\left(s+\frac{1-s}{p}\right).
\]

Speedup by **Amdahl's Law**:

\[
\boxed{S(p)=\frac{T_1}{T_p}
=\frac{1}{s+(1-s)/p}.}
\]

This is an **ideal upper bound** under stated assumptions; do not treat it as an exact runtime predictor for arbitrary multi-threaded programs.

### 7.2. Example with 20% serial fraction

Suppose \(s=0.2\), \(T_1=100\) seconds, and p = 4:

\[
T_4=100\left(0.2+\frac{0.8}{4}\right)
=40\text{ seconds}.
\]

Speedup is:

\[
S(4)=\frac{100}{40}=2.5.
\]

Even with **four cores**, the program runs only **2.5× faster** in the model. The 20-second serial portion stays unchanged, while the 80-second parallel portion ideally shrinks to 20 seconds.

### 7.3. Speedup ceiling as core count grows huge

As \(p\to\infty\):

\[
\lim_{p\to\infty}S(p)=\frac{1}{s}
\quad\text{if }s>0.
\]

If 10% of runtime is strictly serial, ideal speedup **never exceeds 10×** even when scaling from 1 to thousands of cores in a fixed-workload model.

| Serial fraction \(s\) | p = 2 | p = 4 | p = 8 | p = 32 | Ceiling \(1/s\) |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 50% | 1.33× | 1.60× | 1.78× | 1.94× | 2× |
| 20% | 1.67× | 2.50× | 3.33× | 4.44× | 5× |
| 10% | 1.82× | 3.08× | 4.71× | 7.80× | 10× |
| 5% | 1.90× | 3.48× | 5.93× | 12.55× | 20× |

Values are rounded to 2 decimal places and merely illustrate the formula. With overhead and contention, real speedup can be lower and even **drop** as more cores are added.

### 7.4. Parallel efficiency

**Parallel efficiency** with p workers:

\[
E(p)=\frac{S(p)}{p}.
\]

If speedup on eight cores is 5×, then:

\[
E(8)=\frac{5}{8}=62.5\%.
\]

In an ideal model with identical cores, this metric indicates **speedup achieved relative to linear p-fold scaling**. It does not equal **CPU utilization**, does not mean "37.5% of transistors are idle", and cannot be applied unchanged when cores have heterogeneous performance.

### 7.5. Amdahl for fixed workloads, Gustafson for scaled problem sizes

Amdahl holds the **base amount of work fixed**. In scientific computing or data analytics, having more CPUs often lets us **increase dataset size** within the same time budget, rather than just running the same dataset faster.

Another model called **Gustafson's Law** takes the serial fraction of total runtime on a p-processor system as \(\alpha\), yielding scaled-workload speedup:

\[
S_G(p)=p-\alpha(p-1).
\]

For example, \(\alpha=0.1\), p = 8 gives \(S_G(8)=8-0.1\times7=7.3\). This does not contradict Amdahl, because **what is held constant — workload size vs. parallel runtime — differs**.

Do not quote Gustafson's number to claim every workload with 10% serial code runs 7.3× faster on 8 cores. Always specify **how data scales**, how serial work grows with data, and overhead assumptions.

### 7.6. Overhead lowers real speedup

In practice one can model:

\[
T_p \approx
T_{\mathrm{serial}}
+\frac{T_{\mathrm{parallel}}}{p}
+T_{\mathrm{overhead}}(p).
\]

Where \(T_{\mathrm{overhead}}(p)\) can include:

- Creating/destroying threads or tasks.
- Copying/distributing data.
- Barrier synchronization, locks, atomic contention.
- Cache coherence, false sharing.
- Load imbalance, straggler worker.
- Remote NUMA accesses, memory and I/O contention.

For small datasets, overhead can **exceed the time saved** by parallelizing. A loop summing 100 numbers will not necessarily run faster when split across 32 workers.

### 7.7. Amdahl is not an excuse to ignore multi-core optimization

Amdahl's Law teaches us to **locate serial bottlenecks and overhead**, not to conclude "multi-core is useless". Ways to improve:

1. Find the source of serial time: I/O, locks, data structures, algorithms.
2. Shrink critical sections or design more independent data structures.
3. Use batches large enough to amortize coordination costs.
4. Balance task counts and sizes.
5. Measure scalability against worker count rather than just guessing from p.
6. Distinguish throughput across many independent requests from latency of one internally parallelized request.

Even a system where each individual request is completely sequential can still exploit many cores to serve **many concurrent requests**, provided no other bottleneck blocks it.

## 8. Heterogeneous cores, SMT, turbo, and power limits

### 8.1. Not all cores run at the same speed

Some CPUs combine **performance cores** and **efficiency cores**. Cores can differ in:

- Nominal clock and boost ceiling.
- Pipeline width, instruction throughput, and caches.
- Performance/power efficiency targets.
- SMT support and effectiveness.
- Sustained load capability.

On heterogeneous CPUs, "12 cores" does not mean total performance equals "12 times one core". One must know core types, **OS scheduler placement**, and which cores the workload runs on.

### 8.2. The scheduler can migrate threads between cores

The OS scheduler assigns software threads to available logical processors. A thread can move between fast and slow cores depending on policy, load, affinity, battery-saving goals, and system rules.

This introduces **variance** in benchmark data: two runs of identical code can traverse different cores, frequencies, and cache states. When analyzing, note **CPU model, OS, power plan, and affinity/pinning** if used, while avoiding claims that pinning is always better for real users.

### 8.3. SMT helps when resource gaps exist

Suppose one hardware thread frequently stalls on memory while execution units sit idle. Running a second hardware thread on the same core can **fill those gaps**, raising total throughput.

Yet if the first thread already saturates execution units, caches, and bandwidth, the second thread may **contend for resources**. Hence:

\[
\text{Throughput with SMT}\neq
\text{1-thread throughput}\times
\text{hardware thread count}
\]

by any fixed rule. Gains or losses depend on workload, microarchitecture, and measurement; benchmarks must check both **throughput** and **tail latency** for services.

### 8.4. Single-core turbo is not all-core turbo

A CPU can reach very high clocks when **few cores are active** and thermal/power headroom remains. When all cores run heavy loads together, the package may reduce clocks to stay within limits.

Hypothetical example:

- 1 active core: f = 5.0 GHz.
- 8 cores under heavy load: ~3.5 GHz each.
- 8 cores, sustained hot environment: ~3.0 GHz.

Multiplying **5.0 GHz × 8 cores** to predict sustained multi-core performance fails even within this model. Furthermore, CPI can change between load levels due to contention, so one cannot swap f while holding old CPI fixed.

### 8.5. Thermal throttling

When temperature or power thresholds are reached, the CPU may lower clocks or change execution policies to protect hardware and obey power budgets. Performance during the **first 30 seconds** can differ from performance after **30 minutes**.

Better cooling can sustain higher clocks longer under load, even with the same CPU model and advertised GHz. On laptops, battery vs. AC power and thermal design can alter outcomes markedly.

### 8.6. Power, energy, and performance per watt

**Power** is measured in watts:

\[
P=\frac{E}{t},
\]

where E is energy (joules) consumed over time t. With roughly constant power over the measurement interval:

\[
E\approx P\times T.
\]

Suppose two options finish the same task:

| Option | *Hypothetical* average CPU power | Time | Energy |
| --- | ---: | ---: | ---: |
| A | 100 W | 10 s | 1,000 J |
| B | 60 W | 12 s | 720 J |

A finishes faster yet **consumes more energy** in the example. If optimizing for battery life or electricity cost, B may fit better; if a sub-11-second deadline is strict, A meets it while B misses.

**Do not equate CPU power with whole-system power.** Display, RAM, SSD, network, fans, and other components also draw power; power measurement tools differ in sensor scope. Published TDP/TBP figures are not actual measured watts for every workload.

### 8.7. Dynamic power model and its limits

A common CMOS dynamic power model:

\[
P_{\mathrm{dynamic}}\propto
\alpha C V^2 f,
\]

where \(\alpha\) is switching activity factor, C is effective capacitance, V is voltage, and f is frequency. The model builds intuition: raising frequency often requires considering voltage, and power can grow **non-linearly**.

This is **not a total CPU power formula**: static/leakage power, multiple power rails, temperature, and clock/power gating also play roles. Thus "raising GHz by 20% makes programs 20% faster and only raises power by 20%" is an unfounded claim.

### 8.8. Core count and software needs

When choosing a CPU:

- Heavy single-threaded work plus light background tasks: prioritize **single-thread performance**, latency, and power headroom.
- Many independent parallel jobs: weigh **multi-core throughput**, sufficient RAM, and I/O.
- Memory-bound work: RAM/cache bandwidth may matter more than extra cores.
- Mobile laptops: sustained performance on battery and thermals can shape user experience.
- Multi-user servers: throughput, tail latency, perf/watt, and operating costs matter.

Do not declare extra cores "wasted" if workloads run many processes; neither buy the highest-core-count CPU while ignoring **sustained clocks, core types, and system resources**.

## 9. Memory, caches, and bandwidth: why CPI varies

### 9.1. A CPU can compute fast yet wait on data

A summation instruction must load elements from memory. If data sits in **L1 cache**, accesses are dramatically faster than fetching from DRAM. A program reading scattered data through pointer-heavy structures can be dominated by **cache misses** rather than lacking adders.

Conceptual diagram:

~~~mermaid
flowchart LR
    A["CPU core / registers"] --> B["L1 cache"]
    B --> C["L2 cache"]
    C --> D["L3 / LLC if present"]
    D --> E["DRAM"]
    E --> F["Storage / network when data is outside RAM"]
~~~

Not every system has exactly three cache levels; caches may be private or shared across cores. This is a **typical access hierarchy**, not a rigid path for every load.

### 9.2. Cache locality

**Spatial locality:** an access tends to lie near addresses accessed soon after. Scanning a contiguous array exploits spatial locality and cache lines well.

**Temporal locality:** recently used data is likely reused soon. A tight compute loop working repeatedly on a small cache-resident dataset benefits from temporal locality.

Two \(O(n)\) algorithms can differ hugely in speed because of layout:

~~~python
def sum_sequential(values: list[int]) -> int:
    return sum(values)
~~~

This example is simple yet note: standard Python lists store **object references**, not packed integer arrays like C's `int[]`. When optimizing large-scale numerical data, typed arrays/NumPy or native arrays have different layout and vectorization behavior.

### 9.3. Latency and bandwidth differ

**Memory latency:** time to complete a specific read request, typically measured in ns or cycles.

**Memory bandwidth:** data rate transferable per second when sufficient concurrent/streaming accesses exist, typically measured in GB/s.

A system with high bandwidth does not necessarily have low random-read latency. If a program continuously **chases pointers**, each load depending on the address returned by the previous load, few concurrent memory requests exist and it easily becomes **latency-bound**. When reading a large contiguous array with many independent requests, **bandwidth** dominates.

### 9.4. Memory bandwidth ceiling example

Suppose an algorithm must read at least **80 GB of data** sequentially from RAM and the system sustains **effective bandwidth** of 40 GB/s for that workload. Data transfer time alone has the lower bound:

\[
T_{\mathrm{memory}}\ge
\frac{80\ \mathrm{GB}}{40\ \mathrm{GB/s}}=2\ \mathrm{s}.
\]

This bound assumes the data truly traverses RAM and achieved bandwidth is 40 GB/s, excluding other costs. Adding 16 ultra-fast arithmetic cores cannot push **80 GB over a 40 GB/s link** under 2 seconds in the same model.

### 9.5. Memory-level parallelism

CPUs can keep **multiple cache misses in flight** while executing independent instructions. If the load permits, miss latencies can overlap, so total stall time does not necessarily equal:

\[
\text{cache miss count}\times
\text{latency of one miss}.
\]

Conversely, when loads depend serially on each other, concurrency is very low. That is why two programs with the **same cache miss rate** can exhibit very different CPIs.

### 9.6. Branch prediction and pipeline flushes

Branches such as `if`, `while`, or conditional jumps force the CPU to predict control flow to keep pipelines busy. A misprediction forces the CPU to flush speculative work and resume along the right path.

Predictable branches cost little; unpredictable branches raise CPI. Impact depends on pipeline depth, recovery speed, and overlap with other work.

Do not treat "every `if` costs exactly 15 cycles" as law. To optimize, measure **branch misses** and verify how much time that code actually takes.

### 9.7. Roofline model: arithmetic intensity and resource limits

In scientific computing, the **roofline model** connects:

- **Peak compute throughput** (e.g., FLOP/s).
- **Memory bandwidth** (bytes/s).
- **Arithmetic intensity** \(I\) (operations per byte transferred from the analyzed memory tier).

A simple throughput bound:

\[
P_{\mathrm{achievable}}\le
\min\left(
P_{\mathrm{peak}},
I\times B_{\mathrm{memory}}
\right).
\]

For instance, an algorithm with \(I=2\) FLOP/byte and effective bandwidth \(B=40\) GB/s has a memory ceiling around \(80\) GFLOP/s. If chip peak compute is \(400\) GFLOP/s, increasing arithmetic hardware **without raising intensity or bandwidth** cannot raise throughput proportionally.

This model requires **consistent definitions of FLOPs and transferred bytes**; SIMD/accelerator peak FLOP/s, operation type, precision mode, and cache level must be stated explicitly. Do not use a single advertised peak FLOP/s figure to estimate performance of branchy integer code.

### 9.8. Cache coherence and false sharing

When multiple cores read/write shared memory, the system enforces cache coherence rules per the memory model. A notable phenomenon:

**False sharing** happens when threads modify **logically distinct variables** sharing the same cache line, forcing cores to bounce line ownership back and forth or generate coherence traffic.

For example, two independent workers increment two counters placed side by side. Even without aliasing **the same variable**, the two counters can contend on **the same cache line**. Padding/alignment or separating data can improve speed, at the cost of extra memory and requiring measurement evidence.

**Language-level aliasing and cache-level false sharing are not the same phenomenon.** Both illustrate why counting cores or GHz alone cannot predict real performance.

### 9.9. NUMA and data placement

On multi-socket / multi-NUMA-node servers, accessing RAM **local to the running core** can differ in latency/bandwidth from accessing RAM on another node. Migrating threads across nodes or allocating data on unfavorable nodes can hurt speed.

Benchmarks must consider **affinity, memory placement, first-touch policy, and workload repeatability**, especially on multi-socket servers. A many-core CPU can offer massive aggregate throughput while a program hitting remote memory still suffers poor latency.

## 10. Properly understanding CPU time, wall-clock time, and counters

### 10.1. Wall-clock time is the user experience

**Elapsed time (wall-clock time)** is real-world time from when an operation starts until it finishes:

\[
T_{\mathrm{wall}}=
t_{\mathrm{end}}-t_{\mathrm{start}}.
\]

It includes disk, network, scheduling, lock wait times, and any pauses in the pipeline depending on measurement endpoints. If an HTTP request takes 500 ms to answer, users care about the **500 ms wall-clock**, not just consumed CPU cycles.

### 10.2. CPU time is time accounted to CPU execution

Many operating systems/tools report:

- **User CPU time:** CPU time spent executing user-mode code.
- **System CPU time:** CPU time spent in kernel mode on behalf of the measured process/operation per accounting policy.
- **Total process CPU time:** sum of CPU time billed across the process's threads.

A program with four CPU-bound threads genuinely running on four cores for **one wall-clock second** can accumulate **roughly four seconds of CPU time**. This **does not mean the clock is broken**; CPU time sums consumption across multiple logical processors.

Conversely, a process waiting 10 seconds on the network may consume tiny CPU time while wall-clock time is nearly 10 seconds.

### 10.3. CPU utilization is not IPC

A tool reporting **100% CPU utilization** can follow different conventions:

- 100% of **one logical processor**.
- 100% of **total system capacity**.
- 100% meaning **one thread scheduled continuously** under accounting rules.

Check the tool's definition. On a 16-logical-processor CPU, a process using 100% **of one core-equivalent** occupies roughly \(1/16\) of total logical processor time if normalized across the whole system.

Moreover, a thread continuously scheduled yet stalled on DRAM or pipeline hazards still shows **high utilization** in OS accounting while having low IPC. Never equate "100% CPU" with "execution units achieving peak throughput".

### 10.4. Clock cycles according to which counter?

Hardware counters can measure **core cycles**, **reference cycles**, **unhalted cycles**, **fixed-function counters**, or microarchitecture-specific events. Depending on the CPU:

- One counter ticks at the core's actual dynamic clock when eligible.
- Another counter ticks at a fixed reference clock independent of turbo.
- Some counters tick only while the processor is *unhalted*.
- Counters may apply to one thread, one core, or a wider domain.

Hence when dividing `cycles` by `instructions` to compute CPI, confirm **both counters belong to the exact same entity, interval, and counting policy**. Dividing socket-wide reference cycles by one process's instructions yields a meaningless CPI.

### 10.5. Why does \(T=IC\times CPI/f\) have limited scope?

On one core at fixed clock f and cycle count C for the task, \(T=C/f\) holds intuitively. On real systems:

1. **Frequency varies** over time due to DVFS/turbo.
2. Processes can be **preempted** or migrated across cores.
3. Multi-threaded processes sum **cycles from multiple cores**.
4. Workloads spend time **waiting on I/O or locks** without burning corresponding CPU cycles.
5. Core-cycle counters and clock domains may differ from displayed nominal frequency.

When f varies, a piecewise model over intervals i is:

\[
T\approx\sum_i\frac{C_i}{f_i},
\]

provided \(C_i\) and \(f_i\) are measured consistently over execution intervals of the **same thread/CPU domain**, excluding non-CPU wait time. Plugging an **advertised clock** in for every \(f_i\) can introduce large error.

### 10.6. Multi-core CPU time cannot be modeled by one simple process-wide CPI

Consider two independent threads:

- Thread A runs for one second on core 1.
- Thread B runs for one second on core 2.

Ideal parallel **wall-clock time** is roughly **1 second**, yet total CPU time is roughly **2 seconds**. Summing \(IC_A+IC_B\) and \(C_A+C_B\) and dividing by one f models **total core-time**, not **elapsed time**.

Predicting wall-clock time of a multi-threaded program requires understanding **parallel schedules, critical paths, synchronization, contention, and overhead**, not just total instruction count.

### 10.7. Standard metrics when reading a profiler

| Metric | General interpretation | Limitation |
| --- | --- | --- |
| Wall time | How long the caller waited | Includes I/O/scheduling, not just CPU |
| Process CPU time | Total CPU time accounted to process | Can exceed wall time with multiple threads |
| Cycles | Cycles per defined counter and scope | Depends on clock domain, state, and multiplexing |
| Instructions retired | Instructions completed per counter rule | Does not measure equal useful work across ISAs |
| CPI/IPC | Cycles/instructions or inverse | Easily distorted if counters mismatch scope |
| Cache misses | Miss events by tier/type | Cannot directly infer total stall ns |
| Branch misses | Mispredicted branch events | Only one contributor to cost |
| Context switches | Recorded task switches | Count alone omits per-switch cost |
| Page faults | Virtual memory system events | Types vary greatly in latency |
| LLC / DRAM bandwidth | Data traffic at respective memory tier | Must distinguish read/write and definition |

Metrics are useful only when the analyst can state **which counter, which scope, which time window, and whether normalization was applied**.

### 10.8. Counters can be multiplexed or biased

CPUs have a finite number of hardware counter registers. If a tool monitors more events than available hardware counters, it may **multiplex**: measuring subsets over different slices and scaling results.

Inspect **actual enabled time, scale factor, and confidence**. Sampling profilers can also introduce overhead, miss very short functions, or suffer bias aligned with interrupt rates. Tool accuracy never fixes flawed **workload specifications or experimental controls**.

## 11. Why GHz/cores/CPI are easily misread when comparing CPUs

### 11.1. Scenario A: one CPU-bound thread

Suppose an application runs on a single main thread, spawning no parallel workers for its heaviest work.

| Hypothetical CPU | Cores | Actual clock on used core | IPC on workload | Modeled instruction rate |
| --- | ---: | ---: | ---: | ---: |
| A | 16 | 3.0 GHz | 1.0 | 3.0 G instr/s |
| B | 8 | 4.0 GHz | 1.5 | 6.0 G instr/s |

If IC is equal, no other bottleneck intervenes, and IPC is measured consistently, B can run **twice as fast for that thread** despite having half the cores. Yet when running **many independent tasks**, A may achieve higher or lower aggregate throughput depending on all cores' sustained performance and shared resources.

### 11.2. Scenario B: sixteen independent jobs

Given sixteen independent CPU-bound tasks and enough capable cores, parallel execution cuts total batch completion time. Still, core count alone is insufficient: if sixteen threads saturate RAM or drop all-core turbo clocks, real speed can differ substantially.

In workloads where each job mostly waits on the network, a CPU with fewer cores can still multiplex **large amounts of concurrent I/O** without needing one core per job.

### 11.3. Scenario C: same cores, different data representations

Algorithm A uses a contiguous array; algorithm B uses a pointer-chasing linked list. Both have complexity \(O(n)\), yet A enjoys better spatial locality while B suffers latency on every dependent cache miss.

Thus two machines with different cache/memory subsystems can **swap rankings** depending on the algorithm, even with identical GHz and core counts.

### 11.4. Scenario D: SIMD changes work per instruction

Suppose CPU A processes one element per scalar instruction, while CPU B uses a vector instruction processing multiple elements. B may retire **fewer instructions** and achieve higher data throughput even if its architectural instruction IPC is lower. For the same numerical task, **elements/second** can be a truer metric than **instructions/second**.

Whether code vectorizes depends on **data types, alignment, loop dependencies, floating-point rules, compiler, and ISA support**. You cannot simply multiply nominal vector width straight into real speedup.

### 11.5. Scenario E: compiler and algorithm outweigh CPU

Linear search takes \(O(n)\), whereas binary search on sorted data takes \(O(\log n)\) comparisons. For large enough inputs and fitting problem conditions, switching algorithms beats upgrading CPUs.

However, binary search requires **sorted data**, and maintaining order has a cost; hash lookup has different trade-offs. Never call an algorithm faster while ignoring preconditions or setup work.

### 11.6. Scenario F: server with an external database

An API receives requests, queries a DB, waits on the network, serializes JSON, and responds. If 80% of wall time is **waiting on DB/network**, speeding up the remaining CPU portion infinitely yields maximum speedup per Amdahl:

\[
S_{\max}=\frac{1}{0.8}=1.25,
\]

in a model splitting **80% unaffected by CPU speedup** and **20% sped up infinitely**. This applies Amdahl to an improved component; the "serial" part here means the **fraction of time unaffected by the considered optimization**, not a claim that the DB is single-threaded code.

This explains why upgrading the CPU may fail to reduce **API latency** if the bottleneck is queries or network.

### 11.7. Scenario G: same CPU name, different power conditions

A laptop can hit boost clocks during a brief measurement, then drop due to thermal or power limits. A desktop with large cooling can sustain entirely different clocks despite similar nominal GHz specs.

Comparing a **5-second run on battery** against a **30-minute run on AC power** is not a fair pure-CPU comparison unless that reflects the real target scenario.

### 11.8. Quick conclusion guide from specs

| Spec observation | What can be concluded? | What cannot yet be concluded? |
| --- | --- | --- |
| A has higher GHz than B | A has higher clock under stated condition | A solves the same problem faster |
| A has more physical cores | Potential to run more parallel streams | A is faster on a single thread |
| A has more logical processors | OS sees more hardware contexts to schedule | Execution resources scale 1:1 |
| A had lower CPI in one run | Fewer cycles per counted instruction in that run | IC is equal or runtime is lower |
| A has higher IPC | More retired instructions per cycle per matched counter | More business work completed |
| A has higher RAM bandwidth | Can transfer more bytes/s in measured scenario | Every access has lower latency |
| A has higher benchmark score | A scored better under that benchmark's formula/workload | A wins on every application |
| A has lower TDP | A published thermal/power design spec | A always uses fewer joules/job |

Valid conclusions require **identical outputs, identical measurement conditions, and identical workloads**.

## 12. Reproducible benchmarking methodology

### 12.1. Start with the product question

Before measuring, define what users need improved:

- **Single-thread latency:** time for one task to finish.
- **Throughput:** correct tasks completed per second.
- **Batch completion time:** time to process a whole dataset.
- **Tail latency:** P95/P99 under a specific load level.
- **Performance per watt / energy per job:** work per watt or joules per task.
- **Scalability:** speedup and parallel efficiency as workers/cores increase.

Each objective demands a different test setup. Synthetic benchmarks help only insofar as they **represent the needs** being evaluated.

### 12.2. Specify inputs and verify correctness

Ensure both machines:

1. Receive **the same inputs** or datasets generated from a published rule and explicit seed.
2. Execute **the same algorithm/semantics**, or document implementation differences.
3. Produce **correct outputs under the same criteria**.
4. Do not skip work just to cut time.
5. Share error-handling, missing-data, and numeric-precision policies.

If a compiler eliminates a calculation because its result is unused, the benchmark measures **doing nothing** rather than algorithm speed. If two programs differ in float precision or compression algorithms, state it upfront.

### 12.3. Fix and document the environment

A benchmark report should record:

~~~text
CPU model, stepping (if relevant), architecture, and core count
Physical cores and logical processors
RAM: capacity, channel layout, speed if known
OS, kernel/drivers, power profile
Compiler/runtime versions, build flags, target ISA
Ambient temperature or critical cooling conditions
Power source: battery/AC, power limits if known
Workers/threads, affinity/NUMA if applied
Workload: input sizes, data, reference output
Measurement window: cold start / warm-up / steady state
Statistics: run count, median, spread, P95/P99
Constraints: I/O, RAM, duration, uncontrolled factors
~~~

Not every small benchmark needs every detail of a research paper, yet **conditions capable of flipping conclusions** must be recorded for reproducibility.

### 12.4. Warm-up and cache state

An initial run may have to:

- Load executable and libraries.
- Initialize runtime/JIT, populate code caches.
- Read data from storage into page cache.
- Touch RAM pages for the first time.
- Establish DB/network connections.

Later runs can be faster thanks to warm caches, or slower if heat lowers CPU clocks. **Measure both cold and warm runs when both matter**, rather than discarding slow runs just to make numbers look pretty.

### 12.5. Iteration count and statistics

For short runs, OS scheduling and timer noise can be large. Measure **many runs**, reporting median and dispersion, plus P95/P99 when sample size suffices.

Never claim "better P99" from **five runs**. P99 requires ample samples and traffic-appropriate sampling, plus accounting for errors, timeouts, or interrupted runs.

### 12.6. Which timer should you use?

To measure **wall-clock elapsed time** in Python:

~~~python
from time import perf_counter


def measure_elapsed_seconds(operation) -> tuple[object, float]:
    start = perf_counter()
    result = operation()
    elapsed = perf_counter() - start
    return result, elapsed


result, seconds = measure_elapsed_seconds(lambda: sum(range(10_000)))
assert result == 49_995_000
print(f"Elapsed: {seconds:.6f} s")
~~~

This is **illustrative code**, not executed inside this lesson. `perf_counter` provides high-resolution elapsed timing per runtime, suitable for wall-clock elapsed time, yet includes Python, timer, OS, and background overhead.

To measure process **CPU time** in Python, refer to `time.process_time()`, which has a different scope from `perf_counter()`. Never cite CPU time deltas to claim users waited that exact number of seconds in I/O or multi-threaded programs.

### 12.7. Avoid overly short measurements

If a native function takes tens of nanoseconds, timing every call lets timer overhead dominate. Use a **large enough loop or benchmark harness** that prevents dead-code elimination and calibrates overhead.

In C/C++, looping over constants with unused results can be completely optimized away. Specialized benchmark libraries keep values **observable** so the compiler cannot delete the work, while avoiding I/O inside the timed loop.

### 12.8. Control noise sources

Variables to consider:

- Background processes, antivirus, updates, indexing.
- CPU thermal state and power management.
- NUMA, affinity, and cache warmth differences.
- GC/JIT and background runtime tasks.
- Busy disks, network jitter, DB caches.
- Memory pressure, page faults, paging.
- Input-dependent branching/data behavior.

Often not all noise can be eliminated; use **many samples, randomized trial ordering, and stated limitations**, rather than claiming sub-millisecond certainty.

### 12.9. Compare multiple CPUs via interleaved runs

If benchmarking spans long periods, ambient conditions can drift over time. Running all CPU A trials in the morning and all CPU B trials in the afternoon exposes results to load, thermal, or power drift.

When possible, run trials in interleaved batches, alternate order, or include control baselines to detect drift. Still, across two distinct physical machines, motherboards, RAM, cooling, and OS can differ; label that a **system comparison** if the CPU is not isolated.

### 12.10. Normalize units and analyze root causes

A good report might record:

~~~text
Workload: 5 million records, verified reference output
CPU A time: median X s; P95 Y s (N runs)
CPU B time: median Z s; P95 W s (N runs)
Speedup of B: X/Z (from medians as explicitly defined)
Throughput: records/s or requests/s
Observed effective clock and worker count:
Instructions, cycles, IPC (if counters trustworthy):
LLC misses, bandwidth, branch misses (if available):
Peak RAM and energy (if measured):
Conclusion: which workload won and stated limits:
~~~

The placeholders X/Y/Z/W are **measurement slots**, not pre-existing data. Never leap from a high-IPC chart to "this CPU is better at everything"; always link counters to **workload runtime and outputs**.

## 13. Practical formulas and a model calculator

### 13.1. Summary of mathematical relationships

| Relationship | Formula | Scope |
| --- | --- | --- |
| Single cycle duration | \(t_{\mathrm{cycle}}=1/f\) | Single clock domain with defined f |
| CPI | \(CPI=C/IC\) | Cycles and instructions counted consistently, \(IC>0\) |
| IPC | \(IPC=IC/C=1/CPI\) | Cycles and instructions in same scope, \(C>0\) |
| Modeled CPU execution time | \(T=IC\cdot CPI/f\) | Constant or matching effective f |
| Speedup of B over A | \(S=T_A/T_B\) | Both complete the same work |
| Parallel efficiency | \(E(p)=S(p)/p\) | p identical workers by definition |
| Amdahl | \(S(p)=1/(s+(1-s)/p)\) | Fixed workload, ideal parallelization |
| Gustafson | \(S_G(p)=p-\alpha(p-1)\) | Workload scaling with compute capacity |
| Average energy | \(E\approx P_{\mathrm{avg}}T\) | Average power measured over same boundary as T |
| Bandwidth bound | \(T_{\mathrm{transfer}}\ge D/B_{\mathrm{eff}}\) | D bytes actually crossing effective bandwidth B |

Do not cram everything into one equation. For example, in multi-threaded programs, **Amdahl models the parallel schedule** while \(IC\times CPI/f\) models single-core/scoped execution cost. Predicting the whole system requires connecting them with **explicit assumptions**, not plugging total multi-core IC in place of the critical path.

### 13.2. An illustrative CPU-independent calculator

~~~python
def cpu_seconds(
    instruction_count: float,
    cycles_per_instruction: float,
    frequency_hz: float,
) -> float:
    """Compute modeled CPU time under constant frequency.

    Does not predict wall time with I/O, preemption, or multi-core.
    """
    if instruction_count < 0:
        raise ValueError("IC cannot be negative")
    if cycles_per_instruction <= 0:
        raise ValueError("CPI must be positive")
    if frequency_hz <= 0:
        raise ValueError("Frequency must be positive")
    return instruction_count * cycles_per_instruction / frequency_hz


def amdahl_speedup(serial_fraction: float, workers: int) -> float:
    """Ideal upper bound when workload and serial fraction stay fixed."""
    if not (0 <= serial_fraction <= 1):
        raise ValueError("serial_fraction must lie in [0, 1]")
    if type(workers) is not int or workers < 1:
        raise ValueError("workers must be a positive integer")
    return 1.0 / (
        serial_fraction + (1 - serial_fraction) / workers
    )


assert cpu_seconds(6e9, 1.5, 3e9) == 3.0
assert abs(amdahl_speedup(0.2, 4) - 2.5) < 1e-12
assert amdahl_speedup(1.0, 100) == 1.0
~~~

This is **mathematical example code**, not hardware counter measurement or benchmarking. It assumes unit-valid inputs and does not handle floating-point `NaN`/`inf`; production code requires full input validation.

### 13.3. Sensitivity analysis when improving individual factors

In the model:

\[
T=\frac{IC\cdot CPI}{f},
\]

if \(IC\) stays fixed and CPI drops from 2 to 1.5, time decreases by:

\[
\frac{T_{\mathrm{new}}}{T_{\mathrm{old}}}
=\frac{1.5}{2}=0.75,
\]

meaning **25% lower time**, a speed increase of \(2/1.5\approx1.333\times\).

If f increases from 3 to 4 GHz with everything else held fixed:

\[
\frac{T_{\mathrm{new}}}{T_{\mathrm{old}}}
=\frac{3}{4}=0.75.
\]

Yet "everything else held fixed" is an **assumption that can fail**: raising clocks can trigger thermal/power limits, while CPI can shift as memory latency measured in cycles or IPC changes under load.

### 13.4. CPU-bound vs. bounded by an unimproved component

If a task spends fraction r of its time in an optimized part sped up s times while the rest stays unchanged, overall speedup follows an Amdahl form:

\[
S_{\mathrm{total}}=
\frac{1}{(1-r)+r/s}.
\]

For instance, CPU work takes 30% of wall time, a new CPU makes that part **2× faster**, and the 70% I/O stays fixed:

\[
S_{\mathrm{total}}=
\frac{1}{0.7+0.3/2}
=\frac{1}{0.85}\approx1.176.
\]

Time drops by roughly **15%**, not 50%. This formula is highly useful when deciding whether to invest in a faster CPU or optimize DB/network.

### 13.5. Total pipeline time

A request may go through:

~~~text
Receive request
  → Parse input
  → Query DB
  → Calculate result
  → Serialize response
  → Send response
~~~

With **non-overlapping sequential** steps and ignoring other overhead:

\[
T_{\mathrm{request}}=
T_{\mathrm{receive}}
+T_{\mathrm{parse}}
+T_{\mathrm{DB}}
+T_{\mathrm{compute}}
+T_{\mathrm{serialize}}
+T_{\mathrm{send}}.
\]

Yet on asynchronous servers, steps can overlap across requests, batching/streaming, queueing, and multiple critical paths. Total CPU time across all requests **does not equal** total wall-clock latency by naive summation. The model is a starting point for decomposing bottlenecks, not a substitute for real-path tracing.

### 13.6. Compare ratios on the same workload, do not mix raw scores

Given three workloads W1/W2/W3 measured by time, compute individual speedups:

\[
S_i=\frac{T_{A,i}}{T_{B,i}}.
\]

To form an aggregate result, publish **weights and aggregation rules**. An arithmetic mean of speedup ratios can be skewed by large ratios or double-counted workloads. A common way to aggregate ratios is the **geometric mean**:

\[
G=\left(\prod_{i=1}^{n}S_i\right)^{1/n}.
\]

The geometric mean handles **multiplying ratios** cleanly in standardized benchmark suites, yet does not reflect **actual total user time** when workloads vary widely in frequency or duration. Real systems need weights matching **actual usage and objectives**.

## 14. Case study: an engineering team chooses a CPU for three workloads

### 14.1. Three hypothetical candidates

A team has three hypothetical configurations to evaluate. **All numbers below are fabricated for this lesson**, not describing commercial products:

| Config | Physical cores | Hypothetical sustained 1-thread clock | Hypothetical sustained all-core clock | Notes |
| --- | ---: | ---: | ---: | --- |
| A | 8 | 4.0 GHz | 3.4 GHz | Fast cores, fewer cores |
| B | 16 | 3.0 GHz | 2.7 GHz | More cores |
| C | 12 | 3.5 GHz | 3.0 GHz | Balanced, hypothetically higher RAM bandwidth |

Cores are assumed homogeneous **within each configuration**. Real hardware can have heterogeneous cores, SMT, or differing power caps; those require separate modeling.

### 14.2. Workload W1: single-threaded sequential compute

Suppose identical program / identical \(IC=8\) billion instructions, with hypothetical measured CPIs:

| Config | 1-core f | CPI | Modeled runtime |
| --- | ---: | ---: | ---: |
| A | 4.0 GHz | 1.25 | \(8\times1.25/4=2.50\) s |
| B | 3.0 GHz | 0.90 | \(8\times0.90/3=2.40\) s |
| C | 3.5 GHz | 1.00 | \(8\times1.00/3.5\approx2.29\) s |

In the W1 model, **C is fastest**, B second, A third. Looking only at GHz picks A, while looking only at core count picks B — both miss on **the stated W1 model runtime**.

This is not a claim about real-world CPUs; CPI on other workloads can shift and IC need not stay equal across toolchains.

### 14.3. Workload W2: many independent tasks

Suppose hundreds of independent jobs keep every core busy **without** saturating memory. A minimal throughput model for uniform cores:

\[
Q\propto
N_{\mathrm{cores}}\times
\frac{f_{\mathrm{all-core}}}{CPI_{\mathrm{all-core}}},
\]

assuming equal IC/job, one job per core, and no shared resource ceiling. Using **hypothetical** all-core CPIs A = 1.20, B = 1.10, C = 1.05:

| Config | Cores | All-core f | Hypothetical CPI | \(Nf/CPI\) (modeled G instr/s) |
| --- | ---: | ---: | ---: | ---: |
| A | 8 | 3.4 GHz | 1.20 | 22.67 |
| B | 16 | 2.7 GHz | 1.10 | 39.27 |
| C | 12 | 3.0 GHz | 1.05 | 34.29 |

In the **contention-free W2 model**, B has highest throughput. The last column is not "billion requests/second"; converting to requests/s requires **IC/request** and zero extra overhead. If jobs span multiple cores or share memory in ways changing CPI, this simple formula must be revised.

### 14.4. Workload W3: RAM-limited streaming

Suppose W3 reads **120 GB** across RAM with minimal arithmetic per byte. **Hypothetical effective** DRAM bandwidth:

| Config | Effective bandwidth | Lower bound for transferring 120 GB alone |
| --- | ---: | ---: |
| A | 30 GB/s | ≥ 4.0 s |
| B | 40 GB/s | ≥ 3.0 s |
| C | 60 GB/s | ≥ 2.0 s |

In W3, if RAM bandwidth is truly the bottleneck with no other differences, C has a major edge. Even though B has the most cores, adding cores does not turn 40 GB/s into 60 GB/s.

**Do not conclude the whole W3 program finishes in exactly 2 seconds on C.** This is only a **data-transfer bound** from effective bandwidth and bytes crossing RAM; compute, synchronization, formatting, and I/O remain.

### 14.5. Why do rankings flip across workloads?

W1 prioritizes **single-thread latency**, W2 prioritizes **multi-core throughput**, W3 prioritizes **memory bandwidth**. Each stresses a different bottleneck, so rankings change:

| Workload | Best-suited config *under hypothetical model* | Explaining metric |
| --- | --- | --- |
| W1: single-threaded | C | IC, CPI, single-core f |
| W2: many independent CPU jobs | B | Cores × full-load per-core rate |
| W3: memory-bound streaming | C | Effective DRAM bandwidth |

A team might choose B if 90% of time goes to W2 and slightly slower W1 is acceptable; choose C if W1/W3 matter most; or investigate **price, power, RAM, I/O, and operational constraints** further.

### 14.6. Adding P99, power, and cost requirements

For real production optimization, the decision table must also add:

- Does each job have a **deadline**?
- What are **electricity costs/power** and draw under real load?
- What is P99 request latency at the **target requests/second**?
- Do we need many workers for scalability or one fast core for the critical path?
- Does the system face RAM, memory-channel, storage, or NIC limits?
- Does the purchase/operating price difference justify switching CPUs?

Never rank CPUs merely by **multiplying GHz×cores** when those operational constraints govern user value.

### 14.7. A team decision checklist

For a defensible recommendation:

1. List **top workloads** from real usage/telemetry data.
2. Classify each as single-thread, parallel CPU-bound, memory-bound, or I/O-bound.
3. Verify **identical outputs** across all candidate machines.
4. Run **cold/warm**, latency, throughput vs. load, and RAM tests.
5. Use counters to explain bottlenecks rather than substituting counters for real runtime.
6. Measure/estimate **energy per job** if relevant.
7. Aggregate results using **workload weights** and price/deadline constraints.
8. Size the **entire pipeline**, not just the CPU.

## 15. Connecting to operating systems, networks, and databases

### 15.1. The OS scheduler changes observed performance

When a program has multiple threads, the OS decides which task runs on which core, when to preempt, and which cores are preferred. A task may migrate across cores, lose cache locality, or compete for CPU time with other processes.

Frequency/cores/CPI are essential numbers, yet **insufficient** to predict wall-clock latency on a busy multi-process machine. For multi-user services, **queue depth** and system load also matter.

### 15.2. Context switches and CPU contention

If 100 runnable software threads share eight hardware threads, the OS must time-slice them per policy. Spawning excessive threads can add **context-switching, cache-churn, and lock-contention** overhead without raising throughput.

Never multiply "100 threads × single-thread speed" to estimate throughput. Each thread shares finite hardware time, and many threads may block on I/O or mutexes rather than running.

### 15.3. Network latency and request handling

A networked request can traverse:

~~~mermaid
flowchart LR
    A["Client"] --> B["Network / TCP / TLS"]
    B --> C["Server parsing"]
    C --> D["Business logic CPU"]
    D --> E["Database/network I/O"]
    E --> F["Serialize + response"]
~~~

Even if a new CPU executes business logic twice as fast, total latency may shrink barely at all if most time goes to **network round-trips or DB waits**. Trace each step to see how long it takes and what lies on the critical path.

### 15.4. Databases: CPU is not the sole factor

SQL performance can depend on:

- **Query plan** and predicate selectivity.
- Available **indexes** and table scan methods.
- **Buffer cache** and storage accesses.
- **Locks, transaction isolation**, and concurrent contention.
- Number of **network round-trips** between app and DB.
- Row serialization/deserialization overhead.

More CPU cores can boost parallel query throughput if the DB is CPU-bound, yet if queries wait on I/O or a table lock, upgrading CPUs may not fix the bottleneck. An **appropriate index** or fewer round-trips can deliver a much bigger win.

### 15.5. Storage systems and page cache

A program reading a large file can:

- Run fast when data sits in the OS page cache.
- Run slow when waiting on SSD/HDD.
- Suffer paging if RAM runs short.

Two runs of the exact same code can differ sharply in wall time even though algorithmic instruction counts match. When comparing CPUs, control or report **I/O cache state**, rather than attributing every timing difference to GHz or CPI.

### 15.6. CPUs in virtual machines and containers

An application in a container or VM may see many logical processors yet be constrained by **CPU quotas, scheduling, vCPU allocation, or host sharing**. A vCPU does not necessarily map 1:1 to a dedicated physical core, and CPU quotas limit runnable time.

In cloud benchmarks:

- Inspect vCPU specs, limits, and oversubscription if disclosed.
- Monitor **steal time** or scheduler throttling when exposed.
- Record region/instance type and reproducible settings.
- Measure **real runtime on rented instances** instead of assuming vCPU specs equal dedicated physical cores at the same GHz.

A cloud "16 vCPU" instance does not guarantee parity with an on-premise 16-physical-core machine at the same clock speed.

### 15.7. GPUs and accelerators

A CPU with higher GHz/cores does not automatically speed up workloads running mostly on a **GPU, TPU, or accelerator**. In ML, graphics, or cryptography, heavy math is offloaded while the CPU handles orchestration, data preparation, and I/O.

A program can bottleneck on **CPU↔GPU data transfers**, batch sizes, or synchronization rather than raw CPU throughput. Measure the **whole pipeline** to see how much wall time the CPU occupies and whether it lies on the critical path.

### 15.8. Multi-tier services require end-to-end measurement

A system with frontend, API, workers, database, and queues typically exhibits latency like:

~~~text
Client → Network → Gateway → API → Queue → Worker → DB → Response
~~~

Each tier may run on different CPUs, and large portions of time may go to **queues, networks, or locks**. Summing server GHz across tiers reveals nothing about end-to-end latency.

When a service is slow, use telemetry/tracing first to identify **which stage dominates latency or throughput**, then examine CPU counters on that stage if needed.

## 16. Misconceptions to eliminate when reading CPU specs

### 16.1. Consolidated misconception table

| Misconception | Why is it inaccurate? | Useful understanding |
| --- | --- | --- |
| "Higher GHz means faster at everything." | Work/cycle, IC, memory, and thermals vary. | Compare **time on identical workload**, check IPC/CPI and observed f. |
| "One clock cycle finishes exactly one instruction." | Pipelines overlap; superscalar CPUs retire multiple instructions/cycle. | IPC can be > 1 or < 1. |
| "5 GHz equals 5 billion instructions per second." | Hz counts cycles/s, not instruction throughput. | Modeled instructions/s requires \(f/CPI\). |
| "16-core CPU is twice as fast as 8-core CPU." | Serial work, contention, heterogeneous cores, and power apply. | Use Amdahl, measure scaling and all-core throughput. |
| "16 hardware threads equal 16 physical cores." | SMT shares core execution resources. | Record physical cores, logical processors, and SMT separately. |
| "A single-threaded program speeds up when cores double." | One thread cannot split itself across workers automatically. | Measure single-thread performance and parallelizability. |
| "Advertised boost clock is sustained all-core clock." | Boost depends on load type, heat, power, active cores. | Measure effective/sustained frequency on real workloads. |
| "CPI is per-instruction latency." | CPI is average cycles/instruction over the measured scope. | Distinguish latency, throughput, and IPC. |
| "Lower CPI means a faster CPU." | IC, f, and instruction meaning may differ. | Use \(T=IC\times CPI/f\) under valid conditions. |
| "High IPC always yields more requests/second." | Instructions may not do useful business work; I/O and algorithms differ. | Measure valid requests/s and use IPC for diagnosis. |
| "IC can be counted from source lines." | One source line can emit many or zero instructions. | Define IC via compiler/ISA/counters. |
| "Same source gives same IC on every CPU." | Compilers, ISAs, optimizations, libraries differ. | Inspect toolchain and instruction mix. |
| "One IPC figure compares directly across ISAs." | Instructions vary in expressiveness and counting rules. | Compare workload outcomes; use counters per platform. |
| "100% CPU utilization means execution units are at peak." | CPU may be stalled on memory or branches. | Use appropriate counters, profilers, and measurements. |
| "Process using 4 s CPU time took 4 s wall time." | Multiple threads running in parallel sum CPU time. | Distinguish CPU time from elapsed time. |
| "More threads always make programs faster." | Thread overhead, locks, and memory contention can grow. | Tune worker count to workload and measure. |
| "Async means running in parallel across cores." | Async may simply interleave I/O waits on one thread. | Concurrency differs from physical parallelism. |
| "CPU-bound always means arithmetic-bound." | Can be limited by cache misses / DRAM bandwidth. | Inspect memory-bound, compute-bound, and critical path. |
| "High bandwidth means low RAM read latency." | Bytes/s and ns/access are different quantities. | Separate sequential throughput from random-access latency. |
| "Total stall cycles = cache misses × one miss latency." | Misses overlap; events can double-count. | Use scope-matched models and counters. |
| "TDP on the box is exact runtime power draw." | TDP/TBP are design/thermal specs, not real load measurements. | Measure watts and joules/job when relevant. |
| "Amdahl says multi-core is useless." | It only bounds fixed-workload speedup under assumptions. | Cut serial work, contention, and serve independent requests concurrently. |
| "60% parallel efficiency means 60% CPU utilization." | \(E=S/p\) is not OS CPU utilization. | Keep metric definitions distinct. |
| "High synthetic benchmark score wins every task." | Suite weights/specs may not match your app. | Measure target workload or relevant suites. |
| "New machine benchmarks faster so CPU must be better." | RAM, SSD, cooling, OS, compiler also differ. | Distinguish **system** vs. **isolated CPU** benchmarks. |
| "Five runs suffice to conclude P99." | P99 needs large samples and proper collection. | Report N, distribution, and error/limits. |
| "Same GHz across two machines means equal CPU speed." | Microarchitecture, IPC, caches, memory, effective f differ. | Compare latency/throughput on the same workload. |
| "Same CPU model performs identically on laptop and server." | Cooling, firmware, power limits, RAM can differ. | Measure actual hardware under operating conditions. |
| "16 cloud vCPUs = 16 dedicated physical cores." | vCPUs may face quotas and host sharing. | Check instance specs/throttling and measure directly. |
| "Upgrading CPU makes slow DB queries twice as fast." | Query plans, locks, I/O, network may dominate. | Trace end-to-end and apply Amdahl. |

### 16.2. Five critical questions for any CPU claim

**Question 1 — "Fast" at what?** A main-thread-heavy game, multi-request server, multi-file build, and large table scan face different bottlenecks.

**Question 2 — Which GHz?** Base or single-core boost, sustained clock under what load, for how long, under what cooling?

**Question 3 — How many real cores and of what type?** Physical cores, SMT/logical threads, heterogeneous cores, and full-load power caps must be separated.

**Question 4 — Same problem and same output?** If compilers, inputs, record counts, or precision differ, simple attribution fails.

**Question 5 — Final measurements and spread provided?** Runtime, throughput, P95/P99, RAM, joules/job, and methodology reveal what goals a config meets.

### 16.3. How to phrase "CPU A is 30% faster" accurately

A rigorous statement should read:

> On benchmark W with data D, compiler/runtime R, and stated power condition P, CPU A finished in median \(T_A\) seconds versus \(T_B\) seconds on B. Measuring identical work, A's speed relative to B is \(T_B/T_A\times\); we do not extrapolate rankings to other workloads.

To express "30% lower runtime", compute:

\[
\text{Time reduction}=
\frac{T_B-T_A}{T_B}\times100\%.
\]

To say "30% higher throughput", cite **throughput** or \(T_B/T_A=1.30\) where work per operation matches without differing overlap/queueing. A **30% time reduction** corresponds to speedup \(1/0.7\approx1.429\times\), not 1.30×.

### 16.4. Do not count skipping work as CPU optimization

A workflow "optimized" by **skipping validation, not committing transactions, truncating precision, or returning stale data** may have shorter wall time yet no longer completes **the same correct work**.

Correctness testing is a prerequisite for any performance comparison. Benchmarks never compensate for a violated business postcondition.

## 17. Exercises with guided solutions and answers

### Exercise 1 — Converting GHz to cycle period

**Prompt:** A core runs at a constant 2.5 GHz. How many nanoseconds long is one cycle?

**Solution:**

\[
t=\frac{1}{2.5\times10^9}\ \mathrm{s}
=0.4\ \mathrm{ns}.
\]

**Explanation:** 2.5 GHz is 2.5 billion cycles/s, **not** 2.5 billion instructions/s. Cycle time alone does not tell you the latency of a RAM load or a division instruction.

### Exercise 2 — Computing CPU time from IC, CPI, f

**Prompt:** A program has \(IC=12\) billion instructions, \(CPI=1.25\), constant frequency 3 GHz. Compute modeled time.

**Answer:**

\[
C=12\times1.25=15\text{ billion cycles},
\qquad
T=\frac{15}{3}=5\ \mathrm{s}.
\]

If the program spends an extra 2 seconds waiting on a file without overlapping computation, modeled **wall-clock** time may be around **7 seconds**, not still 5 seconds.

### Exercise 3 — Computing CPI and IPC

**Prompt:** On one core, scope-matched counters record 9 billion retired instructions and 6 billion core cycles. Compute CPI and IPC.

**Answer:**

\[
CPI=\frac{6}{9}=\frac{2}{3}\approx0.667,
\qquad
IPC=\frac{9}{6}=1.5.
\]

IPC = 1.5 does not mean any instruction "runs in 0.667 physical cycles"; it is an **average throughput ratio** over the measured interval.

### Exercise 4 — Comparing two cores with equal instruction count

**Prompt:** A has 3.6 GHz and CPI 1.2; B has 3.0 GHz and CPI 0.8. Both run 6 billion instructions under the same definition. Which is faster and by what speedup?

**Solution:**

\[
T_A=\frac{6\times1.2}{3.6}=2\ \mathrm{s},
\quad
T_B=\frac{6\times0.8}{3}=1.6\ \mathrm{s}.
\]

B is faster with speedup \(T_A/T_B=2/1.6=1.25\times\), despite lower GHz. **Equal IC** is a problem assumption, not automatically true across real CPUs/ISAs.

### Exercise 5 — Lower CPI can still be slower

**Prompt:** A: IC = 10 billion, CPI = 0.5, f = 2 GHz. B: IC = 4 billion, CPI = 1, f = 2 GHz. Pick the faster machine.

**Answer:** \(T_A=2.5\) s; \(T_B=2\) s. **B is 1.25× faster** in the model, even though B's CPI is **higher**. Never evaluate CPUs by CPI alone while ignoring IC.

### Exercise 6 — Weighted average CPI

**Prompt:** On an ideal CPU using an additive cycle model:

| Class | Count | Cycles/instruction |
| --- | ---: | ---: |
| ALU | 400 | 1 |
| Memory | 400 | 3 |
| Branch | 200 | 2 |

Compute average CPI.

**Solution:** total cycles \(=400+1200+400=2000\), total instructions \(=1000\), so \(CPI=2000/1000=2\). **Do not use** additive per-instruction costs as an exact metric for an out-of-order CPU without proving overlap does not happen.

### Exercise 7 — Amdahl with eight cores

**Prompt:** 15% of time is serial, the rest parallelizes ideally. Speedup on 8 cores?

**Solution:**

\[
S(8)=\frac{1}{0.15+0.85/8}
=\frac{1}{0.25625}
\approx3.9024.
\]

With \(T_1=100\) seconds, \(T_8=25.625\) seconds in the model. Efficiency \(E=3.9024/8\approx48.78\%\). **Do not conclude 48.78% CPU utilization.**

### Exercise 8 — Parallelization ceiling

**Prompt:** Serial fraction occupies 4% of time. As cores approach infinity in Amdahl's model, what is maximum speedup?

**Answer:** \(1/0.04=25\times\). This bound holds even before counting synchronization, contention, and physical limits.

### Exercise 9 — Difference between CPU time and wall time

**Prompt:** Four CPU-bound threads on four cores run simultaneously for one real second, each occupying one core throughout that second. Predict process CPU time and wall time.

**Answer:** roughly **4 seconds total CPU time** and **1 second wall-clock**, assuming OS accounting sums CPU time across the four threads with negligible overhead. The two metrics measure **different things**.

### Exercise 10 — Rejecting naive thread-count inference

**Prompt:** CPU A has 8 physical cores and 16 hardware threads via SMT. CPU B has 12 physical cores, 1 hardware thread each. Is there enough data to declare A superior to B because 16 > 12?

**Answer:** No. SMT does not double core resources; A and B's cores can differ in IPC, frequency, caches, memory bandwidth, and power. Run **target benchmarks**: single-thread latency, multi-thread throughput, contention, and workload behavior.

### Exercise 11 — Bounded by RAM bandwidth

**Prompt:** A workload must stream 64 GB from DRAM in one thread; effective bandwidth is 32 GB/s. What is the ideal data-transfer lower bound?

**Solution:** \(T\ge64/32=2\) seconds. If the algorithm also performs substantial compute/synchronization, **total time can be longer**. If data actually fits in cache, revise the "read from DRAM" assumption before applying the bound.

### Exercise 12 — Better CPU improves only 30% of the path

**Prompt:** A request takes 100 ms; 30 ms is CPU compute, 70 ms is fixed I/O wait. A new CPU runs the 30 ms part 3× faster. What is the new latency?

**Solution:** \(T_{\mathrm{new}}=70+30/3=80\) ms. Overall speedup is \(100/80=1.25\times\), a **20%** time reduction, not 3×.

### Exercise 13 — All-core frequency drop

**Prompt:** An 8-core CPU reaches 4.8 GHz on one core, yet sustains only 3.2 GHz per core when all eight cores are loaded. Assume constant IPC and IC/job and no shared resource bottlenecks. What is the ratio of all-core instruction throughput to one core at 4.8 GHz?

**Solution:** modeled ratio:

\[
\frac{8\times3.2}{4.8}
=\frac{25.6}{4.8}
\approx5.33.
\]

Not 8×. In reality CPI/IPC may also change under contention, so even 5.33 is only a **model-assumption result**.

### Exercise 14 — Speedup vs. percent time reduction

**Prompt:** Machine A takes 20 seconds, machine B takes 14 seconds for the same task. Compute B's speedup and percent time reduction.

**Answer:** speedup \(20/14\approx1.4286\times\); time reduction \((20-14)/20=30\%\). Saying "B is 42.86% faster in processing speed" differs from "30% less time"; always clarify the denominator and metric.

### Exercise 15 — Energy and deadlines

**Prompt:** A draws 90 W average CPU power for 8 seconds; B draws 60 W for 10 seconds for the same work. Deadline is 9 seconds. Compute energy and choose an option.

**Solution:** \(E_A=90\times8=720\) J; \(E_B=60\times10=600\) J. B saves **120 J** in modeled CPU energy yet **misses the 9-second deadline**; A meets it. Without a deadline, B may fit when energy is prioritized. These are hypothetical CPU powers, not whole-system measurements.

### Exercise 16 — Auditing an unfair benchmark comparison

**Prompt:** Person A times a Python program reading 5 GB from SSD and aggregating from process launch. Person B times a C++ program summing an array **already loaded in RAM**. B concludes "B's CPU has lower CPI so it's faster".

**Hint:** No valid conclusion can be drawn. The two runs differ in **I/O, data, runtime, algorithm, startup, and measurement scope**. First ensure identical outputs and identical processing paths; then use scope-matched cycles/instructions counters to analyze CPI. CPI cannot be inferred from wall-clock times across unmatched scopes.

### Exercise 17 — Multi-core benchmark with Amdahl and overhead

**Prompt:** A job takes 80 seconds on one core: 20 seconds serial and 60 seconds ideally parallel. On four cores, the system incurs 5 seconds of overhead. Compute runtime and speedup.

**Solution:**

\[
T_4=20+\frac{60}{4}+5=40\text{ s}.
\]

\[
S(4)=\frac{80}{40}=2.
\]

Without overhead, \(T_4=35\) s and speedup is ~2.286. The example shows adding cores **does not erase coordination costs** and real results can worsen further under contention.

### Exercise 18 — Designing a meaningful benchmark plan

**Prompt:** A company has two candidate CPUs for an API service spending 80% of service time waiting on DB and 20% on CPU work. Propose a measurement setup and minimal metrics.

**Hint:** Measure **end-to-end latency** and throughput at identical loads, with identical DB/data if possible; trace spans into CPU compute, DB wait, and network. Collect enough samples for median/P95/P99 plus errors/timeouts. Also record CPU cycles, retired instructions, and IPC on the CPU-heavy section **if counters are reliable**; document power/thermal settings, worker count, RAM, and CPU/container limits. To evaluate upgrading the CPU, use Amdahl to predict the **improvement ceiling** and compare against optimizing the DB.

### Exercise 19 — Composite scores and workload weights

**Prompt:** CPU A runs workload W1 twice as fast as B, yet runs W2 at only 0.5× B's speed. If 90% of app requests are W2, can we conclude A is better because \((2+0.5)/2=1.25\)?

**Answer:** No. An unweighted average of ratios ignores **request distribution and latency weights**, plus W1/W2 may differ in duration. Compute **total time or throughput under actual traffic shares**, factoring in queueing, concurrency, and SLOs. A composite without stated weights is insufficient for selecting a CPU.

### Exercise 20 — Finding bottlenecks from profiler output

**Prompt:** A program shows high CPU utilization, low IPC, and very high LLC misses; adding workers fails to raise throughput. What should be investigated first?

**Hint:** Check **RAM bandwidth, random/pointer-chasing accesses, cache locality, NUMA, memory contention**, and data layout. Profile memory, measure bandwidth, and test a contiguous-data baseline. Yet low IPC + high LLC misses **is not conclusive proof** of being memory-bound: confirm the link between misses, stalls, and wall time, while also checking branches, locks, and other I/O.

## 18. Summary: from CPU specs to application performance

### 18.1. Principles to remember

**One — GHz is not instructions/s.** Frequency gives cycles/second. Completed instructions depend on IPC/CPI, pipeline organization, and execution limits.

**Two — CPI is a ratio over a specific scope.** \(\displaystyle CPI=C/IC\), \(\displaystyle IPC=1/CPI\) when counters match. Low CPI **is insufficient** to predict runtime when IC and f can differ.

**Three — The CPU time formula carries assumptions.** \(\displaystyle T=IC\times CPI/f\) ensures sound units and decomposes single-thread/core cost when f is steady or properly averaged. For multi-threaded wall time and I/O, add scheduling, waiting, critical path, and parallel fractions.

**Four — Physical cores differ from hardware threads.** SMT can boost throughput on certain workloads yet does not double all execution units. More cores do not speed up sequential code.

**Five — Amdahl's Law caps speedup.** Whatever fraction of time is unaffected by an optimization becomes the performance ceiling. Adding cores must accompany analyzing serial work, synchronization, and contention.

**Six — Memory is often the bottleneck.** Cache locality, RAM latency/bandwidth, memory-level parallelism, NUMA, and cache coherence can slow down a high-GHz/many-core CPU on specific workloads.

**Seven — Operating frequency varies.** Turbo, power, thermals, active core count, and power policies dictate real f; single-core peak boost does not equal all-core sustained frequency.

**Eight — Workload and correctness are the final benchmark standard.** Algorithms, compilers, ISAs, runtimes, and inputs shape IC/CPI and results. Time **the same correct work**, then use counters to explain why.

### 18.2. Choosing metrics by objective

| What do you want to know? | Preferred metric/measurement | Do not substitute with |
| --- | --- | --- |
| Does a sequential function finish faster? | Wall/CPU time of same function, IC/CPI/f as needed | Advertised core count |
| Does a server handle more requests? | Throughput at equal load and SLA, worker count, P95/P99 | GHz×cores |
| Is an algorithm memory-bottlenecked? | Cache misses/stalls, bandwidth, latency, profiler, layout tests | CPU utilization alone |
| Will upgrading CPU help an API? | Trace CPU/DB/network shares, Amdahl, end-to-end latency | Synthetic CPU benchmark |
| Does a multi-core system scale well? | Speedup \(S(p)\), efficiency \(E(p)\), overhead, contention | Thread count alone |
| Is a CPU good for battery devices? | Joules/job, watts under real load, deadlines, thermals | GHz or TDP alone |
| Does a new compiler optimize better? | Same I/O, runtime, IC/CPI, memory footprint | Fewer machine-code lines alone |
| Is a multi-user workload stable? | P50/P95/P99, errors, queueing, load level, thermals | Low-load median |
| Which of two different ISAs fits better? | Correct work/s, latency, energy | Unnormalized CPI alone |

### 18.3. Self-check questions

**1. Why isn't a 5 GHz CPU automatically faster than a 3 GHz CPU?**  
Work per cycle, IC, CPI/IPC, and memory/power limits can differ. GHz does not measure business output directly.

**2. In \(T=IC\times CPI/f\), what does IC measure?**  
Machine instructions per the chosen counting rule within the measured scope, not source lines or request counts.

**3. Does IPC = 2 mean each instruction has 0.5-cycle latency?**  
No. It means an average of two instructions completed per cycle in the counter scope; multiple instructions overlap in pipelines.

**4. Does 20% lower CPI guarantee 20% lower runtime?**  
Not if IC, f, or external components change. Only with IC/f constant in an applicable CPU-time model is CPU time proportional to CPI.

**5. Are 32 logical processors always twice as fast as 16 physical cores?**  
No. Logical processors may be SMT hardware threads sharing core resources; physical cores may also be heterogeneous.

**6. What is the serial fraction in Amdahl's Law?**  
The portion of time that **cannot be divided evenly for speedup across p workers** in the fixed-workload model; or the portion unaffected by the optimization under study in extended usage.

**7. Does Amdahl's formula yield infinite speedup when s = 0?**  
In the ideal model, \(S(p)=p\) when s = 0, growing with p; yet physical resources and overhead keep real p finite and usually diminish efficiency.

**8. Does 80 GB/s memory bandwidth mean an 8-byte read takes 0.1 ns?**  
No. Bandwidth is bytes/second under suitable transfers, while single-access latency is a distinct quantity governed by cache/RAM tiers and address dependencies.

**9. Why doesn't Amdahl contradict Gustafson?**  
The two models hold different things fixed: base work volume versus scaled problem size per parallel budget/time.

**10. Why can total process CPU time exceed wall-clock time?**  
Because multiple threads can run simultaneously on separate cores and CPU time sums across threads.

**11. Are base clock and boost clock enough to predict sustained performance?**  
No. You must know workload, active cores, thermal/power limits, and actual sustained clocks during measurement.

**12. Why is a single-score benchmark insufficient to pick a CPU?**  
Composite scores use specific formulas/weights that may not reflect your workload, deadlines, RAM, I/O, or energy requirements.

**13. Can cache misses raise CPI without changing IC?**  
Yes. The same instruction sequence can stall longer waiting on data when cache misses increase, raising cycles; still verify counters and runtime/compiler behavior.

**14. Can adding workers reduce throughput?**  
Yes. Overhead, contention, cache thrashing, memory bandwidth saturation, and synchronization can outweigh parallel gains.

**15. Can an API spending 80% of time waiting on the DB cut latency by 50% solely by speeding up CPU work?**  
Not under unchanged DB wait: even if CPU time drops to 0, latency remains at least ~80% of original, a maximum 20% reduction.

**16. When should you measure joules/job instead of only wall time?**  
When battery life, electricity draw, thermals, or operating cost matter significantly, alongside meeting deadlines and correctness.

### 18.4. Checklist before claiming CPU A is faster than CPU B

1. **Define a meaningful workload** for users with identical inputs.
2. **Verify identical outputs** and equal quality/precision.
3. **Record toolchain**, target ISA, runtime/compiler versions, and optimization flags.
4. **Record hardware config** including physical cores, SMT, RAM, storage, and relevant cooling.
5. **Record OS environment**, power mode, thermal limits, battery/AC, VM/container if any.
6. **Define measurement boundaries**: build, startup, cold, warm, CPU time, wall time.
7. **Run repeated trials**, reporting medians/dispersion and percentiles where sample size suffices.
8. **Measure single-thread and multi-thread** separately when both matter.
9. **Track actual f, cycles, retired instructions, IPC/CPI** only with consistent counters.
10. **Check memory/I/O/locks/GC** before attributing differences to CPU cores.
11. **Compute speedup with the right denominator**, distinguishing time reduction from throughput gain.
12. **State limits and applicability**: strictly the tested workload, inputs, and conditions.

### 18.5. Conclusion

**Frequency**, **core count**, and **CPI** measure three important yet distinct facets of CPU execution. Frequency indicates **cycles per second**; CPI indicates **average cycles per counted instruction** in a measurement scope; core count indicates **capacity to distribute parallel execution streams**. None of the three alone answers **how fast a program will finish correct work**.

A sound comparison connects \(\displaystyle T\approx IC\cdot CPI/f\) to how a program **is compiled, scheduled, parallelized, and accesses data**. Across many cores, **Amdahl's** serial fraction, synchronization costs, and memory bandwidth can cap speedup. Over sustained runs, thermals and power dictate real clocks; in serving requests, databases, I/O, and queueing can govern latency more than CPU compute.

Best practice is to **measure useful work with verified outputs**, collecting wall time, throughput, latency percentiles, and energy as needed, then using IC/CPI/IPC, cache counters, and profilers to find **root causes**. That mindset connects **CPU architecture** directly to **algorithm design, data structures, complexity, program correctness, memory management, OS scheduling, networking, and databases** — enabling evidence-based hardware choices instead of judging by GHz or core count alone.
