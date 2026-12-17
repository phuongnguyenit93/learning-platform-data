# Eager Binding, Lazy Binding, and First-Call Cost

When a program calls a function or accesses data residing in another component, the system must determine **which object and address that reference actually points to**. This work is called **symbol resolution**. Depending on design, the system may resolve references eagerly before the application starts serving, or defer some references until the first time they are used.

Two commonly discussed strategies are **eager/early binding** and **lazy binding**. They allocate cost to different moments: eager binding typically increases startup work; lazy binding can reduce initial work yet causes the first call to a function to incur additional overhead.

This lesson belongs to the **Loading and Linking** chapter of **RUNTIME_FUNDAMENTALS**. Runtime in this lesson refers to the runtime of programs and software in general, not tied exclusively to any single programming language. Examples involving GOT/PLT and the dynamic linker describe one common implementation in the ELF ecosystem; other platforms may use equivalent mechanisms with different names and details.

## 1. Why Must Symbols Be Resolved?

When assembling a program from multiple components, a piece of code may reference:

- A function located in another object file.
- Data provided by a library.
- A system function or platform API.
- A dynamically loaded plugin or module.
- A symbol provided by the host program or an extension component.

When compiling an individual component, the final address of the target object may not yet be known. A **symbol** is a logical name representing the function, variable, or object to link; **symbol resolution** is the process of finding the matching definition and determining the reference target.

For example, a service calls the function `write_record` in a storage library. When producing the service's object file, the compiler may record only that there is a reference to the symbol `write_record`. Afterward, the linker or dynamic linker must determine which definition satisfies that reference.

### Tasks Typically Involved in Resolution

1. Identify the symbol name to find and the reference type (function, data, weak/strong symbol, or specialized kind).
2. Determine the search scope: executable, dependent libraries, loaded modules, or link namespaces.
3. Apply rules for search order, visibility, symbol version, and ABI if supported by the platform.
4. Find a matching definition and determine the target address or access mechanism.
5. Update the reference site, relocation, or indirect table slot per format rules.

Symbol resolution is not just matching a name string. Two components may both declare the same name while differing in interface version, visibility, or linking rules; the system must select the right definition per contract.

## 2. Distinguishing Static Linking, Dynamic Linking, and Resolution Timing

**Static linking** and **dynamic linking** concern how components are combined into the program. **Eager binding and lazy binding** concern when certain references are resolved. These two axes are related, yet not synonymous.

| Organization | What Happens? | When Is Resolution Needed? |
| --- | --- | --- |
| Static linking | Linker combines required code/libraries into the output artifact | Most references are resolved at link time |
| Dynamic linking with eager binding | Libraries are loaded and required references are resolved before main application activity starts | Typically during loading/initialization |
| Dynamic linking with lazy binding | Certain function references are left behind stubs/indirect tables and resolved only on first call | On first use of each symbol |
| On-demand module/plugin loading | Host program requests loading a component when needed | Loads the module and resolves its references when requested; within the module, eager or lazy binding may still apply |

Static linking is not a form of lazy binding: it usually resolves references when building the artifact, before run time. Similarly, **loading a dynamic library does not automatically mean every symbol in the library is lazily bound**. The loader may load dependencies and resolve almost all references upfront, deferring only a subset of function references if that mode is supported and enabled.

## 3. Eager/Early Binding

With **eager binding**, the system resolves required references before the application begins normal request processing. In dynamic linking, the dynamic linker may look up symbols and populate target addresses in relocation sites or indirect tables during loading.

### High-Level Processing Flow

```mermaid
flowchart TD
    A["Application launch request"] --> B["Loader maps executable and libraries"]
    B --> C["Dynamic linker reads references / relocations"]
    C --> D["Look up symbols and select matching definitions"]
    D --> E["Write target addresses into link sites/tables"]
    E --> F{"All required references valid?"}
    F -->|Yes| G["Finish link initialization"]
    F -->|No| H["Report load / link error"]
    G --> I["Transfer control to application"]
```

### Characteristics

- Resolution cost is paid early, concentrated during startup or module loading.
- Missing-symbol or incompatibility errors can surface before the application accepts requests.
- Subsequent calls avoid the first-time symbol lookup step for already-resolved references.
- Startup time may increase when many libraries or relocations must be processed.
- References that are never used may still be resolved and consume startup effort.

**Eager binding does not mean all work is finished before the application runs.** Some modules may still be loaded later on demand; some symbols may only become known when plugins appear; data initialization or external service connections may still happen later.

## 4. Lazy Binding

With **lazy binding**, certain function references are not looked up and assigned target addresses during startup. Instead, calling code passes through a stub or indirection mechanism. On the first call, the resolver looks up the symbol, updates the link slot, and transfers control to the actual function.

Subsequent calls can pass through that same updated table slot directly to the target without repeating the full symbol lookup.

### High-Level Processing Flow

```mermaid
sequenceDiagram
    participant A as Application code
    participant P as Stub / PLT
    participant R as Resolver / dynamic linker
    participant G as Address table slot
    participant F as Library function
    A->>P: First function call
    P->>R: Target address missing, request resolution
    R->>R: Look up symbol and check linking rules
    R->>G: Write target function address
    R->>F: Transfer control
    F-->>A: Return result
    Note over A,G: Subsequent calls
    A->>P: Call same function
    P->>G: Read updated address
    G->>F: Jump directly to target via stub mechanism
    F-->>A: Return result
```

This is a conceptual model of a PLT/GOT-style lazy binding mechanism. Instruction sequences, address storage, and whether the resolver is invoked directly or through multiple stubs depend on the platform.

### Characteristics

- The application can start without resolving functions that have not been called.
- If a symbol is never used, the system can avoid resolution overhead for that symbol.
- The first call to each deferred symbol can be slower than subsequent calls.
- Symbol-not-found errors can appear late, at the exact moment an execution path first hits that symbol.
- The resolver and link table must handle concurrent first calls across multiple threads safely.

Lazy binding typically applies to function references in certain dynamic linking models. **Do not assume all data relocations or every symbol kind can be lazily bound.** Data requiring an address prior to use generally must be resolved according to format rules.

## 5. GOT/PLT Example: Why Does the First Call Have Extra Cost?

In the ELF ecosystem on many platforms, code within a module can call external functions through the **Procedure Linkage Table (PLT)** and **Global Offset Table (GOT)**:

- The PLT provides stubs for code calling functions outside the module.
- The GOT holds address slots used by stubs or PIC code.
- The dynamic linker/resolver identifies symbols and updates the relevant slots when needed.

A GOT slot dedicated to lazy calls may initially point toward the resolver path. After resolution, that slot is updated so subsequent calls go to the actual function. This defers symbol lookup without patching every call instruction scattered elsewhere.

### Before and After the First Call

```text
Before resolution:
  Calling code -> PLT stub -> resolver path
                                |
                                +-> look up symbol -> determine target address

After resolution:
  Calling code -> PLT stub -> updated GOT slot -> target function
```

In some implementations, the stub still adds an indirection step on subsequent calls. Thus, "already resolved" does not mean subsequent calls have the exact same cost as a direct internal call; it only skips the initial symbol lookup/resolver work.

Other formats may use import address tables, thunks, import stubs, or custom linking mechanisms. The names PLT/GOT are specific terminology, not a universal requirement of every runtime.

## 6. Components Making Up First-Call Cost

Not all first-call latency comes from symbol resolution. When a function is invoked for the first time, measured duration may include:

1. **Initial indirection path:** going through a stub or link table rather than a known target.
2. **Resolver activation:** transferring control into the dynamic linker or resolution component.
3. **Symbol lookup:** scanning symbol tables across the link scope and applying order, visibility, and versioning rules.
4. **Address calculation:** computing the target address based on loaded image, load base, and required relocations.
5. **Updating link state:** writing the address into the table slot or appropriate location; may require synchronization when multiple threads arrive simultaneously.
6. **Memory and cache overhead:** resolver code or tables may not yet be in CPU caches; page faults or extra memory accesses may occur.
7. **First-time function/component initialization:** the called function may initialize internal structures, caches, connections, or lazy data.
8. **Actual business work:** the function may perform heavy I/O or computation on its very first call.

Therefore, measuring "slow first call" **is not enough to prove lazy binding is the cause**. You must separate resolver time from library initialization, page loading, connection creation, or business logic.

### Distinguishing Cost Components

| Cost Component | When Can It Appear? | Necessarily Caused by Lazy Binding? |
| --- | --- | --- |
| Symbol lookup and resolver | First time touching a lazy symbol | Yes, this is the characteristic part |
| Loading dependent libraries | When the loader needs to map an image | No; typically occurs before or at module load |
| Library initialization | First time a library is loaded/initialized | No |
| Initializing internal objects or caches | First use of a component | No |
| Page fault / paging in from storage | When code or data pages are not yet resident | No |
| Network connections / file reads | When the function performs I/O | No |
| Cross-thread synchronization | When multiple threads contend on the resolver or resources | May be related, though not always |

## 7. Quantitative Example: Shifting Cost from Startup to First Call

Suppose an application depends on 100 function symbols from dynamic libraries:

- Total eager resolution time for all 100 symbols is **20 ms**.
- In practice, only 15 symbols are called during a run.
- Each lazy symbol takes an average of **0.2 ms** to resolve on first call (illustrative assumption).

With eager binding, the application pays around 20 ms during loading for that group of symbols, even for unused ones.

With lazy binding, if only 15 symbols are used, total illustrative lookup cost is:

\[
15 \times 0.2\ \text{ms} = 3\ \text{ms}.
\]

In this scenario, lazy binding saves roughly 17 ms of total resolution work compared to the assumed eager baseline. However, 3 ms is distributed across the first calls of those 15 symbols, potentially increasing latency on some initial requests. If all 100 symbols get called, total assumed lazy resolution cost is 20 ms, excluding stub path and synchronization overhead.

This **is not a universal benchmark**. Actual cost depends on symbol count, table size, lookup algorithm, number of libraries, caches, platform, thread count, and measurement methodology. If startup time matters little while latency on every initial request is critical, eager binding may be the better fit.

## 8. Impact on Startup, Latency, and Throughput

| Criterion | Eager Binding | Lazy Binding |
| --- | --- | --- |
| Startup time | May be higher due to processing many references before running | May be lower if many symbols go unused |
| First-call latency | Usually avoids lazy resolver overhead for resolved symbols | May increase on the first call of each symbol |
| Subsequent calls | No repeated first-time symbol lookup | Usually bypasses resolver once the link slot is updated |
| Missing-symbol detection | Usually early, during loading/linking | May be late, when the symbol is first called |
| Unused work | May still pay resolution cost | Can avoid resolution for unused symbols |
| Concurrency complexity | Fewer lazy resolver paths after startup | Must safely handle first-call updates and link state |

Neither option always wins. Systems prioritizing **fast startup** with many rarely used feature branches can benefit from lazy binding. Systems requiring **predictable latency** or wanting to catch linking errors before serving traffic can choose eager binding.

## 9. Multiple Threads Calling a Symbol for the First Time

In a multithreaded program, two or more threads may reach an unresolved symbol simultaneously. The system must ensure link state is never half-written or pointing to an invalid address.

An implementation may:

- Use synchronization so only one thread performs resolution while other threads wait for the result.
- Allow multiple threads to look up the symbol while ensuring atomic, consistent updates to the table slot.
- Use stubs or data structures with atomicity rules appropriate for the architecture.

Details depend on the dynamic linker and platform. When measuring latency, first-call behavior under concurrent load can differ significantly from single-threaded measurements due to synchronization or cache contention.

**Principle:** link updates must ensure every thread observes a valid target according to platform memory rules. Applications should not directly patch GOT/PLT or internal link tables without an explicit API contract.

## 10. Lazy Binding and Late-Appearing Errors

Lazy binding changes not only when costs are paid, but also when errors are detected.

### With Eager Binding

If a required symbol is missing or incompatible, the loader/dynamic linker can fail during startup or module loading. A supervisor sees the startup failure and can keep the application out of the READY state.

### With Lazy Binding

The application may start cleanly while a symbol remains unchecked. When a rarely used feature is invoked for the first time, the resolver finally discovers the missing symbol, wrong version, or missing definition. The failure happens mid-operation while serving users.

This can make errors harder to reproduce: common features work fine, while a seldom-used branch crashes when triggered by a user.

### Choosing by Criticality

- For symbols needed on every request or critical paths, eager binding catches errors before serving traffic.
- For optional modules or rarely used paths, lazy binding can lower initial load overhead if late error detection is acceptable and handled.
- A system can proactively **warm up** by invoking critical paths during startup, combining lazy mechanisms with earlier error detection. Warm-up must be designed to avoid unintended side effects.

## 11. Security and Linking Policies

Lazy binding typically requires updating address tables when first calls occur. If table slots remain writable at run time, the surface needing protection differs from a table resolved and locked read-only early on.

Some platforms support mechanisms such as **RELRO** in ELF to protect part or all relocation data after the dynamic linker finishes its work. Combining strict link-table locking policies with *eager binding* lets the system protect additional slots that would otherwise need to remain writable for lazy binding.

Some environments may:

- Disable lazy binding or force eager resolution via loader configuration.
- Restrict dynamic loading or loading untrusted modules.
- Enforce sandboxing and privilege restrictions on loaded images.
- Protect address tables after the relocation phase.

Specific mechanisms depend on format and OS. **Security posture cannot be inferred solely from using eager or lazy binding**: you also must examine library provenance, symbol controls, memory permissions, module loading policies, and other protections.

## 12. On-Demand Module Loading vs. Lazy Symbol Binding

Both mechanisms are often casually called "lazy loading," yet they defer different things:

| Mechanism | What Is Deferred? | Example |
| --- | --- | --- |
| **Lazy loading / demand loading** | Loading an entire module, library, or resource until needed | Loading a report-export plugin only when the user opens that feature |
| **Lazy symbol binding** | Resolving a symbol reference already within a dynamic linking model | Finding a library function address only when the stub is first called |

A program can use both: a plugin loads only when a feature opens; after the plugin loads, function symbols inside the plugin may still use either eager or lazy binding. Never assume the two always go together.

## 13. How to Observe and Measure Real Cost

To determine whether lazy binding truly affects an application, measure the exact phases:

1. **Measure startup separately:** from launch request until loader and application initialization finish.
2. **Measure readiness separately:** from start of initialization until the application can serve its declared workload.
3. **Measure first call per symbol or feature group:** record the first call and subsequent calls under comparable conditions.
4. **Separate resolver time from business work:** where possible, use tracing/profiling or minimal no-I/O test calls.
5. **Test under concurrent load:** inspect cases where multiple threads hit a symbol for the first time together.
6. **Compare binding modes:** run with eager and lazy configurations if supported by the platform, keeping versions, caches, and workload identical.
7. **Measure latency distributions:** examine p50, p95, p99, and outliers; averages can hide a few very slow first calls.

A useful measurement logs:

| Milestone | Duration to Record |
| --- | --- |
| Launch request → loader completion | Initial loading and linking overhead |
| Loader completion → READY | Runtime and application initialization, dependencies, warm-up |
| READY → first request completion | Actual serving latency |
| First symbol call → subsequent calls | Difference potentially linked to lazy binding and first-time init |
| Sustained load over time | Steady-state throughput, CPU, memory, and latency |

With ELF, platform loader, symbol, and relocation inspection tools can confirm when symbols are resolved. With other formats, use the corresponding tools. Do not guess merely from a "faster startup" log or a function-call microbenchmark that fails to isolate initialization costs.

## 14. End-to-End Example: Order-Processing Service with Optional Libraries

Suppose an order-processing service uses:

- A core library for storage and authentication.
- An email confirmation library.
- An end-of-day reporting library.

Every order request requires the core library, whereas confirmation emails may be queued for later processing; reporting runs only once per day.

**If everything is eagerly bound:** at startup, the system resolves symbols from all three libraries. This helps detect missing reporting functions before the application runs, yet makes startup pay the cost for a feature unused during most of the session.

**If functions are lazily bound:** the application can start without looking up reporting symbols. When reporting is invoked for the first time at day's end, the resolver performs lookup and updates the address table. If the reporting library is incompatible, the error surfaces only then.

**A controlled choice:** eagerly bind core references needed for order placement; allow lazy binding for certain optional features if platform policy permits; and run targeted checks or warm-up on critical functions before putting a release into production.

The decision hinges on **symbol criticality, usage probability, startup cost, first-call latency, and when errors must be caught**. Do not pick lazy just because it sounds "lazy," nor eager just to have everything ready; base it on the service contract and application measurements.

## 15. Self-Check

**Question 1.** Does dynamic linking mean all symbols are lazily bound?

**Answer:** No. The dynamic linker may eagerly resolve all required references or defer only a subset of function references depending on configuration and platform.

**Question 2.** Why can lazy binding make startup faster?

**Answer:** Symbols not used during a run may never need lookup and patching at launch, so part of the work is skipped or shifted to first call.

**Question 3.** Why can the first call be slower than subsequent calls?

**Answer:** The first call may trigger the resolver, look up the symbol, check linking rules, and update the address table slot. Afterward, the stub can use the updated address.

**Question 4.** If an application runs normally for hours and then fails the first time the reporting feature is called, could lazy binding be involved?

**Answer:** Possibly. Symbols of the reporting library may only be resolved when that feature is invoked. You should also check lazy loading, library initialization, and business logic errors to confirm the cause.

**Question 5.** Are lazy module loading and lazy symbol binding the same operation?

**Answer:** No. One defers loading a module/resource; the other defers resolving a symbol reference. They can be combined, yet have independent goals.

**Question 6.** Can we conclude lazy binding always makes total runtime faster?

**Answer:** No. It shifts cost to first calls, can save work if many symbols go unused, yet adds first-call latency and potential synchronization cost. The outcome depends on workload.

**Takeaway:** **Eager binding** pays symbol lookup costs during loading/initialization so subsequent calls are more predictable; **lazy binding** defers certain references until first use, lowering upfront work at the expense of higher first-call latency and late-appearing errors. To evaluate properly, separate loader, resolver, library initialization, and business-logic costs in the runtime of programs and software in general.
