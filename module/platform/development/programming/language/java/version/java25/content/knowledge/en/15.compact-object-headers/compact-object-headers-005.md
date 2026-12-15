# Evaluating Compatibility of Agents, Diagnostic Tools, and Native Code

> **Chapter:** Compact Object Headers  
> **Module Scope:** `JAVA_VERSION_JAVA25` — explores Java 25 capabilities valuable in modern development, including HotSpot object layout changes, JVM observability tools, native code, and JDK upgrade testing strategies.  
> **Goal:** Evaluate Java agents, profilers, debuggers, heap analyzers, JVMTI/JNI agents, and native libraries when enabling Compact Object Headers; distinguish supported APIs from code depending on internal layouts; and build a test matrix across JDK 25 and JDK 27.  
> **Version Milestone:** Compact Object Headers is a product feature in JDK 25 (JEP 519), yet disabled by **default**; JDK 27 enables it by default (JEP 534). This lesson uses only currently applicable configurations and does not instruct using the legacy experimental flag from JDK 24.

Compact Object Headers change how HotSpot stores metadata at the start of every object. On 64-bit platforms, the header shrinks from 96 or 128 bits down to 64 bits. This can reduce heap footprint, raise object density, and improve locality. However, some agents, profilers, layout inspection tools, or native extensions built around assumptions of internal object structure may misread data when the layout changes.

The crucial distinction is that **standard Java APIs and bytecode do not change**. Code using `synchronized`, `Object.wait()`, `Object.notify()`, `System.identityHashCode()`, or standard JNI accessors per specification does not need to decode object headers itself. Risk concentrates in components that directly read the mark word, class pointer, object addresses, or internal HotSpot offsets.

## 1. What Do Compact Object Headers Change?

In traditional 64-bit HotSpot, an object header typically consists of:

- **Mark word:** metadata for lock state, identity hash code, object age, and related runtime state.
- **Class pointer:** a reference to class metadata (`Klass`) inside the JVM.
- **Array length:** for arrays, length is stored in addition within the header.

Compact Object Headers encode the compressed class pointer inside the same 64-bit word as the mark word, rather than keeping a separate word. As a result, the header can shrink from 12 bytes to 8 bytes in common compressed class pointer configurations; cases with larger traditional headers can drop from 16 bytes to 8 bytes.

```mermaid
flowchart TD
    subgraph Old["Traditional Header on 64-bit HotSpot"]
        A["Mark word<br/>64 bits"] --> B["Compressed class pointer<br/>32 bits"]
        B --> C["Object fields / array length"]
    end
    subgraph New["Compact Object Header"]
        D["Single 64-bit word<br/>Mark + encoded class pointer"] --> E["Object fields / array length"]
    end
```

Practical benefits depend on object counts and sizes:

- Applications holding millions of small objects such as graph nodes, map entries, DTOs, cache entries, or AST nodes can save significant heap space.
- Applications dominated by large primitive arrays, direct buffers, or a small number of large objects generally benefit less.
- Object size, alignment, and padding still depend on field layouts, compressed oops, arrays, and JVM options; do not treat 8 bytes saved per object as a formula for predicting total heap usage.

**Compact Object Headers is a HotSpot implementation change**, not a change to the Java language, class-file format, or standard APIs. Compatibility checks center on components relying on internal JVM layout.

## 2. Status by JDK: 25 Differs from 27

Do not infer JDK 27's default behavior from JDK 25:

| Version | Status | Configuration |
|---|---|---|
| JDK 24 | Initial experimental preview | Legacy enablement required `-XX:+UnlockExperimentalVMOptions`; not for current guidance |
| **JDK 25** | **Product feature, disabled by default** | Test enabling with `-XX:+UseCompactObjectHeaders`; `UnlockExperimentalVMOptions` not needed |
| JDK 26 | Still opt-in per launcher documentation | Enable with `-XX:+UseCompactObjectHeaders` when testing |
| **JDK 27** | **Enabled by default** under JEP 534 | Can be temporarily disabled with `-XX:-UseCompactObjectHeaders` to isolate regressions; opt-out flag slated for deprecation and future removal |

In JDK 25, JEP 519 promotes `UseCompactObjectHeaders` to a product option and allows enabling it directly. Oracle release notes confirm JDK 25's default remains `false`. JDK 27 enables compact headers by default under JEP 534; the disable option remains for compatibility transitions, but long-term operational plans should not depend on it.

### Confirming the Actual Runtime

Do not rely solely on versions listed in build files. Inspect the exact JVM used by the service/agent:

On Linux/macOS:

```bash
java -XX:+PrintFlagsFinal -version 2>&1 | grep UseCompactObjectHeaders
```

On Windows PowerShell:

```powershell
java -XX:+PrintFlagsFinal -version 2>&1 |
    Select-String UseCompactObjectHeaders
```

JDK 25 defaults typically display `UseCompactObjectHeaders = false`; when explicitly enabled, the value is `true`. JDK 27 defaults to `true`.

If the application runs in a container, application server, or process manager, inspect that process's actual JVM; `java` on your terminal PATH might point to a different JDK.

### Legacy Flags No Longer Appropriate

- Do not add `-XX:+UnlockExperimentalVMOptions` just to enable Compact Object Headers on JDK 25+.
- Do not use `-XX:UseCompressedClassPointers` to try controlling layout: this option was deprecated in JDK 25 and is obsolete/removed in JDK 27.
- Do not treat `-XX:-UseCompactObjectHeaders` as a permanent fix. Identify and upgrade components that depend on internal layout.

## 3. Are Standard Java APIs Affected?

Programs using supported Java APIs continue operating according to API contracts. Example:

```java
public final class OrderLock {

    private final Object monitor = new Object();
    private int completed;

    public void completeOne() {
        synchronized (monitor) {
            completed++;
            monitor.notifyAll();
        }
    }

    public int completedCount() {
        synchronized (monitor) {
            return completed;
        }
    }

    public int identity() {
        return System.identityHashCode(this);
    }
}
```

Applications do not need to change how they use `synchronized`, `wait`, `notify`, `notifyAll`, or `System.identityHashCode`. The JVM preserves the semantics of these operations even when header representations of lock state and class metadata change.

What must be avoided is writing code that infers lock state by reading the mark word directly, or assuming a specific bit/offset always encodes monitor state. Those details belong to HotSpot's implementation.

### Source, Binary, and Runtime Behavior Compatibility

| Compatibility Aspect | Expectation |
|---|---|
| Source compatibility | Java sources need no edits merely for compact headers |
| Binary compatibility | Class files/bytecode format does not change for compact headers |
| Java API behavior | Standard APIs preserve specified semantics |
| Runtime internals | Header layout, mark word, and metadata storage change; internal-dependent code may break |
| Performance | Heap/throughput may improve or change by workload; measure in practice |

Therefore, an application compiling cleanly does not prove all agents/native extensions are compatible. Run runtime tests alongside all agents and native libraries loaded in production.

## 4. Classifying Agents by How They Interact with the JVM

Not all Java agents are affected equally. Classify them by **how the agent observes or modifies the application**:

| Agent Category | Mechanism | Risk from Compact Headers |
|---|---|---|
| Bytecode-transforming agent via `java.lang.instrument` | Reads/modifies class bytes, injects interceptors or advice | Usually low if operating strictly on bytecode/standard APIs |
| Byte Buddy/ASM method-instrumenting agent | Transforms bytecode and installs helpers | Usually low; verify helpers do not use Unsafe/raw object layouts |
| Standard JVMTI API agent | Receives events, queries classes/threads/objects via API | Usually low if strictly using specified APIs |
| Serviceability Agent (SA) / HotSpot internals agent | Reads VM structures, heap, mark word, `Klass` metadata | High; requires a version supporting the new layout |
| Agent/profiler using `Unsafe` to read headers by offset | Reads raw memory inside objects | Very high; old offset/bit assumptions can fail |
| Native agent casting object references to heap addresses | Accesses object memory directly | Unsafe and non-portable; must migrate to proper JNI/JVMTI APIs |

### 4.1. Pure Java Instrumentation

An agent using only `ClassFileTransformer` to add logging or tracing to bytecode does not need to know which byte offset holds the object header. For example, an agent can inspect method names and rewrite class files before a class is defined. The JVM handles object layout afterward.

However, do not assume an agent is automatically safe just because it is written in Java. A Java agent may call `sun.misc.Unsafe`, use internal APIs, invoke native helpers, or bundle a heap-inspection library. Audit all dependencies of an agent, not just its implementation language.

### 4.2. Agents Using JVMTI

JVMTI provides contractual operations such as receiving events, querying classes, stacks, threads, object sizes, object monitor usage, or heap iteration. Proper API usage does not grant an agent permission to read the leading bytes of an object.

For instance, querying object size via JVMTI is a supported API; deducing header size by subtraction or raw memory reads is entirely different. Never replace supported APIs with layout assumptions.

### 4.3. Agents Relying on Serviceability Agent

SA/HSDB and certain diagnostic tools read HotSpot structures directly from processes or core dumps. They must understand the exact JDK build and corresponding layout. Running SA from a different JDK than the target JVM can produce wrong results or fail to start.

For SA, use the tool build matching the target runtime/core dump and check tool release notes. This is an implementation-level compatibility requirement, not a bug in standard Java applications.

## 5. Object Layout and Heap Analysis Tools

Analysis tools vary in their level of layout dependency:

| Tool / Analysis Method | Data Read | What to Verify |
|---|---|---|
| JOL (Java Object Layout) | Uses `Unsafe`, JVMTI, SA, and internal techniques to measure layout | Use a JOL release supporting the target JDK; compare output with compact headers on/off |
| HPROF heap dump analyzer | Reads class, object, field, and reference records in dumps | Update parser for dump/JDK version; never assume HPROF stores raw mark words |
| Core dump analyzer / SA | Reads HotSpot structures inside dumps | Must match JDK build, OS, and architecture |
| JFR/JMX/JVMTI profilers using standard APIs | Reads events, threads, classes, and objects via API | Verify tool version and event semantics; generally less layout-dependent |
| Native memory profiler | Tracks native/off-heap allocations | Compact headers do not directly alter native layouts, though agents may also hook heap/HotSpot |

### 5.1. Using JOL to Verify Layout

JOL is very helpful for observing actual object sizes, yet JOL itself relies on internal mechanisms such as `Unsafe`, JVMTI, and the Serviceability Agent. Thus, JOL is itself a tool whose compatibility must be checked.

Example using JOL samples or CLI for your JOL version:

```bash
java -jar jol-cli.jar internals java.lang.Object
java -jar jol-cli.jar internals java.util.HashMap
```

Run twice on the same JDK 25:

```bash
java -XX:-UseCompactObjectHeaders -jar jol-cli.jar internals java.lang.Object
java -XX:+UseCompactObjectHeaders -jar jol-cli.jar internals java.lang.Object
```

The expected result is a smaller header when compact headers are enabled. Exact output also depends on JOL version, VM, compressed oops, alignment, and the inspected class. If JOL fails to recognize the layout or prints warnings, upgrade JOL before concluding the JVM laid out objects incorrectly.

### 5.2. A Heap Dump Is Not a Raw Memory Dump

HPROF is a heap dump format describing classes, instances, fields, and references according to the dump specification. A compliant HPROF parser should not assume HotSpot object headers sit at the front of each record.

By contrast, a core dump or tool reading process memory must decode specific HotSpot structures. When a product loosely calls both file types a "heap dump," determine whether it actually reads HPROF or raw process memory.

## 6. JNI: Object References Are Opaque Handles

JNI is designed for native code to manipulate objects via `JNIEnv` functions. A `jobject` is a reference/handle under the JNI contract, not a guarantee that its value is the object's address on the Java heap.

The JNI specification states that the VM may relocate objects referenced by native code; native code must use accessor functions to work with objects. That is why JNI works across diverse internal object representations.

Safe example:

```c
JNIEXPORT jlong JNICALL
Java_com_acme_NativeBridge_readId(JNIEnv *env, jobject self) {
    jclass cls = (*env)->GetObjectClass(env, self);
    if (cls == NULL) {
        return 0;
    }

    jfieldID idField = (*env)->GetFieldID(env, cls, "id", "J");
    if (idField == NULL) {
        (*env)->DeleteLocalRef(env, cls);
        return 0; // A Java exception may be pending
    }

    jlong value = (*env)->GetLongField(env, self, idField);
    (*env)->DeleteLocalRef(env, cls);
    return value;
}
```

This code uses `GetObjectClass`, `GetFieldID`, and `GetLongField` to read fields by name/signature. It never needs to know which byte offset holds the field or object header.

### Anti-Pattern to Eliminate

```c
// Do not do this: jobject is not guaranteed to be a heap object address.
uintptr_t raw = (uintptr_t) obj;
uint64_t header = *(uint64_t *) raw;
```

The snippet above is wrong from its initial premise: `jobject` is an opaque reference; casting and dereferencing it is not a JNI-specified way to access Java objects. Compact Object Headers make such code even more brittle, though it was already non-portable across JVMs and GCs.

### JNI APIs That Remain Valid

- `GetObjectClass`, `IsInstanceOf`, `IsSameObject`.
- `GetFieldID`, `GetObjectField`, `GetLongField`, and corresponding accessors.
- `Get<Type>ArrayElements`, `GetPrimitiveArrayCritical` following proper release rules.
- `NewGlobalRef`, `DeleteGlobalRef`, `DeleteLocalRef`.
- `GetStringUTFChars` and `ReleaseStringUTFChars`.

These APIs operate through handles and function tables without requiring native code to decode mark words.

## 7. JVMTI: Use Capabilities and Object APIs Instead of Raw Layout

JVMTI agents can receive events, query classes/methods/threads, walk the heap, and perform monitor operations. Keep agents within APIs supported by the JVMTI specification.

| Need | API / Approach |
|---|---|
| Detect loaded classes | `ClassFileLoadHook`, `ClassPrepare` |
| Identify class and signature | `GetClassSignature`, `GetClassMethods` |
| Obtain object size | `GetObjectSize` |
| Inspect identity/hash | `GetObjectHashCode` |
| Walk the heap | `IterateThroughHeap`, `FollowReferences` |
| Inspect monitors | `GetObjectMonitorUsage` and corresponding monitor events/capabilities |

Do not infer that `GetObjectSize` guarantees a fixed header layout or lets an agent inspect individual header bits. The API returns information per the JVMTI contract; reading mark words or klass pointers accesses internal implementation details and must be treated as a separate dependency.

### Testing Native Agents

- Build using headers and `jvmti.h` from the target JDK.
- Run the agent with compact headers enabled and disabled on JDK 25.
- Test object iteration, tagging, heap walks, monitors, and class unloading.
- If the agent uses SA/HotSpot headers/internal symbols, verify the exact JDK builds it supports.
- Do not rely on clean compilation alone to conclude runtime layout compatibility.

## 8. Unsafe, Raw Offsets, and Internal HotSpot Structures

The highest risk typically appears in code that reads object headers directly:

- Reading the `mark word` at offset 0.
- Assuming the class pointer sits at a fixed offset after the mark word.
- Decoding lock bits using legacy layouts.
- Reading compressed class pointers with hard-coded bit masks.
- Computing object size by adding a hard-coded header size.
- Assuming `jobject` or heap references are raw pointers.

None of these assumptions belong to the Java Language Specification, JVMS, JNI, or JVMTI contracts.

### Do Not Confuse Field Offsets with Header Offsets

Some libraries need fast field access and query VM-provided offsets for fields. This differs fundamentally from hard-coding byte offsets inside the object header. Whenever possible, use higher-level APIs such as reflection or `VarHandle`; for native memory, use the Foreign Function & Memory API for explicitly allocated/managed native regions.

`sun.misc.Unsafe` memory-access methods carry warnings/deprecation toward removal; do not build new object-header readers atop this internal API. If a library uses `Unsafe`, check whether it uses `Unsafe` for field/object access or for reading raw headers. The two cases carry different risk profiles.

### Replacements by Purpose

| Legacy Goal | Replacement Approach |
|---|---|
| Read fields by name/type | Reflection or `VarHandle` |
| Access native memory | Foreign Function & Memory API with `MemorySegment` |
| Obtain object size | JVMTI `GetObjectSize` or updated layout tools |
| Track lock contention | JFR monitor events / appropriate JMX |
| Observe class loading | JFR, JVMTI, or `ClassLoadingMXBean` |
| Analyze raw heap/core dumps | SA/tools updated for target JDK |

There is no public API for Java applications to read arbitrary objects' mark words directly. If a capability works only by reading mark words, reconsider the architecture or accept an explicit HotSpot dependency with strict version gating.

## 9. Dynamic Classes and Plugin Frameworks

Compact Object Headers also require testing in applications that generate many classes at runtime:

- Plugin frameworks creating separate class loaders per plugin.
- Byte Buddy/CGLIB generating proxies or subclasses.
- ORMs generating proxy/lazy-loading classes.
- Script engines or runtime compilers defining new classes.
- Application servers isolating deployments via separate class loaders.
- Frameworks generating many hidden classes/lambda implementations.

Class loaders themselves do not break compact headers. Risk arises from custom-loaded code reading object internals, analysis tools failing to recognize the new layout, or hitting the distinct class count limit.

JDK 25 documents a limit of approximately **4 million distinct classes** when using Compact Object Headers. Applications generating classes dynamically at massive scale—especially plugin, hot-reload, or scripting environments—must evaluate this limit before enabling.

### Monitoring Class Loading

Java provides `ClassLoadingMXBean`:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.ClassLoadingMXBean;

public class ClassLoadingSnapshot {
    public static void main(String[] args) {
        ClassLoadingMXBean bean =
                ManagementFactory.getClassLoadingMXBean();

        System.out.println("currently loaded = "
                + bean.getLoadedClassCount());
        System.out.println("total loaded = "
                + bean.getTotalLoadedClassCount());
        System.out.println("unloaded = "
                + bean.getUnloadedClassCount());
    }
}
```

- `getLoadedClassCount()` is the number of classes currently loaded in the JVM.
- `getTotalLoadedClassCount()` is the total number of classes loaded since JVM startup, including unloaded classes.
- `getUnloadedClassCount()` is the number of unloaded classes.

These numbers help detect abnormal class generation, though they do not substitute for checking exact HotSpot implementation limits. If a system approaches millions of distinct classes, test on the target runtime and consult your vendor before enabling.

## 10. Compatibility Testing by Category

A single smoke test is insufficient to prove agent compatibility. Build a test matrix covering code paths touching objects, monitors, class loaders, native bridges, and profilers.

| Category | Test Case | What to Confirm |
|---|---|---|
| Java agent | Attach agent, transform classes, instrument methods | No linkage/verification errors, no header assumptions |
| Bytecode framework | Generate proxies, interceptors, subclasses | Proxies work, method dispatch is accurate |
| JVMTI | Heap walk, object tagging, object size, monitor usage | Valid API results and no crashes |
| JNI | Read fields, arrays, strings, global/local refs | No dereferencing `jobject` as a raw pointer |
| Native library | Invoke downcalls, hold object references, callbacks | No reliance on object addresses/offsets |
| Profiler | CPU/heap/allocation/lock profiling | Reasonable stack, class, allocation, and monitor data |
| JOL / layout tool | Inspect `Object`, arrays, DTOs, map entries | Tool recognizes the new header properly |
| Heap dump analyzer | Capture HPROF dump, open in parser | Classes/fields/references decoded accurately |
| SA / core dump | Attach or open dump with matching tool | Tool build matches the JVM dump |
| Synchronization | `synchronized`, wait/notify, identity hash | Application semantics unchanged |
| Class loader | Plugin load/unload, proxies, hot reload | No errors under concurrent loaders |

### Testing Both Modes on JDK 25

Because JDK 25 disables it by default, run the same test suite under both configurations:

```bash
# Baseline: compact headers disabled
java -XX:-UseCompactObjectHeaders -javaagent:agent.jar -jar app.jar

# Candidate: compact headers enabled
java -XX:+UseCompactObjectHeaders -javaagent:agent.jar -jar app.jar
```

Keep JDK build, OS/CPU, agent version, workload, and other JVM options constant. Compare results, crash logs, native exceptions, class loading, heap size, and latency.

### Testing JDK 27 Defaults

JDK 27 enables compact headers by default. Run the application under normal production settings and verify the flag:

```bash
java -XX:+PrintFlagsFinal -version 2>&1 | grep UseCompactObjectHeaders
```

If isolating a regression, you can test:

```bash
java -XX:-UseCompactObjectHeaders -javaagent:agent.jar -jar app.jar
```

If an error appears only when headers are enabled, collect a minimal reproduction and logs to send to the agent/tool vendor. Use the disabled mode as a diagnostic check; your long-term plan should upgrade agents/tools to support the new default.

## 11. Measure Performance Impact, Not Only Compatibility

Compact headers can reduce heap footprint, though gains vary by workload. Measure before and after on the same artifact, dataset, and runtime.

### Metrics to Compare

| Metric | Reason |
|---|---|
| Live heap after GC | Inspect footprint of surviving objects |
| Heap occupancy / peak heap | Evaluate memory pressure under real load |
| Allocation rate | Inspect object and byte allocation rates |
| GC frequency / pauses | Inspect indirect collector effects |
| Throughput | Verify processing capacity |
| p50/p95/p99 latency | Detect tail-latency regressions |
| CPU utilization | Compact headers can alter locality and cache behavior |
| Agent/profiler overhead | Ensure observability tools do not skew benchmarks |

### Sample Measurement Matrix

The numbers below are a **table template**, not real benchmark results:

| Configuration | Live Heap | p95 Latency | Throughput | Agent Result |
|---|---:|---:|---:|---|
| JDK 25, headers off | 1.8 GB | 45 ms | 8,000 req/s | Pass |
| JDK 25, headers on | 1.65 GB | 43 ms | 8,150 req/s | Pass |
| JDK 25, headers on + old agent | 1.65 GB | Crash | — | Fail |
| JDK 25, headers on + updated agent | 1.65 GB | 44 ms | 8,100 req/s | Pass |

Do not project a fixed percentage heap reduction. Overall savings depend on the header share of the heap; many small objects generally benefit more than large objects.

## 12. Class Data Sharing and Custom Runtime Images

JDK 25 provides additional CDS archives for Compact Object Headers configurations, including archives matching enabled compact headers. This matters if your organization builds custom runtime images with `jlink` or manages custom CDS archives.

When building a custom runtime image with `jlink` and using Compact Object Headers on JDK 25, follow the exact JDK's release notes to generate the matching CDS archive after creating the image. Do not copy archives from another runtime or a different header configuration without verification.

For JDK 27, Oracle ships JDK image CDS archives configured for compact headers enabled by default; alternative archives for the disabled mode are also documented in the release notes. If an application uses custom CDS, verify archive configuration, runtime image, and compact-headers flags together.

## 13. Common Errors During Upgrades

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Agent crashes immediately when enabling compact headers | Reads mark word/class pointer using legacy layout | Upgrade agent or remove raw header reading code |
| Profiler reports abnormal object sizes | Assumes fixed header size | Update profiler/JOL and re-measure on target runtime |
| Native library segmentation fault | Casts `jobject` to raw object address or reads internal offsets | Switch to JNI/JVMTI accessors |
| SA fails to open core dump | Tool version mismatches HotSpot layout/build | Use SA from the same JDK build or a version supporting target JDK |
| Proxy/plugin fails intermittently | Custom class loader or class generation paired with internal agent | Test loader/proxy separately, update tools, and check class counts |
| JDK 25 does not enable headers despite other flags | JVM received different config; flag not passed to process | Check `PrintFlagsFinal` on actual PID/runtime |
| JDK 27 alters memory footprint | Compact headers enabled by default | Benchmark, inspect agents, and update capacity planning |
| `UseCompressedClassPointers` emits warning on JDK 27 | Option is obsolete/removed | Remove old flag from scripts/containers/JVM options |
| JDK 27 runs fine with headers off but fails when on | Internal component lacks compatibility | Isolate offending agent/tool/native library and upgrade |
| Heap does not shrink noticeably | Workload has few small objects or mostly arrays/off-heap | Inspect heap histogram/allocation profile; do not expect fixed savings |

## 14. Migration Plan for Systems with Agents and Native Extensions

### Before Upgrading

1. Inventory all loaded Java agents, JVMTI agents, profilers, debuggers, heap analyzers, and native libraries.
2. Document vendor, version, JDK support matrix, and how each agent reads object/class data.
3. Search code for `sun.misc.Unsafe`, HotSpot internal APIs, Serviceability Agent, or raw pointer arithmetic.
4. Check whether the application uses custom class loaders/plugins/hot reload or generates large numbers of classes.
5. Run a JDK 25 baseline with compact headers disabled and record results.

### During Testing

1. Enable `-XX:+UseCompactObjectHeaders` on JDK 25.
2. Run all integration, native, and agent test suites.
3. Use JOL or a compatible layout tool to verify headers.
4. Benchmark heap, GC, throughput, and latency.
5. Exercise edge paths: plugin load/unload, dynamic proxies, class redefinition, JNI callbacks, and object monitor contention.
6. Capture logs/crash dumps if regressions occur and identify the component holding raw layout assumptions.

### When Moving to JDK 27

1. Treat compact headers as the default mode.
2. Update agents/profilers/native libraries before broad rollout.
3. Remove `UseCompressedClassPointers` from JVM options.
4. Temporarily disable compact headers only to isolate incidents if needed.
5. Do not keep the rollback flag as a permanent solution, since the opt-out option is scheduled for deprecation/removal.
6. Monitor memory, GC, CPU, and latency after rollout.

## 15. Practice Exercises

**Scenario:** a Java service uses an APM agent, a JNI image-processing library, a plugin loader, and JOL in staging.

### Exercise A — Classify Agents

1. List all agents and classify them under Java Instrumentation, JVMTI, SA/HotSpot internals, or native code.
2. Identify which components only transform bytecode and which read object headers.
3. Check version support for JDK 25/27.
4. Document the specific API or internal mechanism each agent uses.

### Exercise B — Compare Layouts

1. Run JOL on JDK 25 with headers disabled.
2. Enable `-XX:+UseCompactObjectHeaders` and re-run.
3. Compare `java.lang.Object`, arrays, and a multi-field DTO.
4. Explain why per-object savings do not equal total heap reduction.

### Exercise C — JNI Compatibility

1. Write a native method using `GetObjectClass` and `GetLongField` to read a field.
2. Run with compact headers on and off.
3. Build an anti-pattern casting `jobject` to a pointer in an isolated lab (never ship to production).
4. Explain why a JNI handle is not a raw heap address and why reading headers directly is invalid.

### Exercise D — Agent Regression

1. Run the service without agents, with the APM agent, and with a profiler.
2. Repeat each configuration with headers on/off on JDK 25.
3. Record startup, error rate, p95 latency, heap, and CPU.
4. If only the older agent fails, upgrade the agent and re-run.
5. On JDK 27, verify the default mode and test the rollback flag for isolation.

### Exercise E — Plugins / Class Generation

1. Build a plugin loader or proxy workload where loaded class counts grow over time.
2. Record `ClassLoadingMXBean` and class loader statistics.
3. Check whether the system approaches the documented class limit.
4. Evaluate class unloading capability and hot-reload impact.

**Completion Criteria:** learners distinguish standard APIs from HotSpot internals, explain why JNI/JVMTI accessors are safer than raw pointers, produce a compatibility matrix for agents/tools/native code, and verify default differences between JDK 25 and JDK 27.

## 16. Review Checklist Before Enabling Compact Object Headers

- [ ] Confirmed JDK vendor, build, OS, and 64-bit architecture.
- [ ] Correctly distinguished defaults: JDK 25 off, JDK 27 on.
- [ ] Audited all Java agents and compatible versions.
- [ ] Audited JVMTI agents and native libraries.
- [ ] Confirmed no code casts `jobject` to a raw object address.
- [ ] Confirmed no code reads mark words/class pointers at hard-coded offsets.
- [ ] Confirmed profiler, JOL, heap analyzer, and SA support target JDK.
- [ ] Tested plugins/custom class loaders and generated classes.
- [ ] Monitored loaded class limits if the application dynamically generates classes.
- [ ] Tested `synchronized`, wait/notify, and identity hash behavior.
- [ ] Verified CDS archives/runtime images match compact headers configuration.
- [ ] Measured live heap, GC, throughput, p95/p99, and CPU.
- [ ] Removed `UseCompressedClassPointers` from JVM options when upgrading to JDK 27.
- [ ] If temporarily disabling compact headers for isolation, established a plan to update agents/tools and re-enable.

## 17. Official References

1. [JEP 519 — Compact Object Headers](https://openjdk.org/jeps/519): promotes Compact Object Headers from experimental to a product feature in JDK 25.
2. [JEP 450 — Compact Object Headers (Experimental)](https://openjdk.org/jeps/450): initial design and object-header compaction mechanism.
3. [Java SE 25 — Compact Object Headers](https://docs.oracle.com/en/java/javase/25/gctuning/other-considerations.html): 96/128-bit down to 64-bit header size and 4-million-class limit.
4. [Java SE 25 — Consolidated Release Notes](https://www.oracle.com/java/technologies/javase/25all-relnotes.html): `UseCompactObjectHeaders` is a product option and disabled by default in JDK 25.
5. [Java SE 25 — The `java` Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): describes flags to enable/disable compact headers.
6. [JEP 534 — Compact Object Headers by Default](https://openjdk.org/jeps/534): enables compact headers by default in JDK 27.
7. [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): compact headers enabled by default; `UseCompressedClassPointers` becomes obsolete/removed.
8. [Java SE 25 — JNI Design Overview](https://docs.oracle.com/en/java/javase/25/docs/specs/jni/design.html): object references, local/global handles, and principles for native code operating via JNI functions.
9. [Java SE 25 — JNI Types and Data Structures](https://docs.oracle.com/en/java/javase/25/docs/specs/jni/types.html): `jobject`, `jclass`, `jarray` types, and reference structures.
10. [Java SE 25 — JVMTI Specification](https://docs.oracle.com/en/java/javase/25/docs/specs/jvmti.html): capabilities and APIs for agents to observe the JVM under contract.
11. [OpenJDK JOL](https://github.com/openjdk/jol): object-layout inspection tool; project docs describe its use of `Unsafe`, JVMTI, and the Serviceability Agent.

**Key Takeaway:** Compact Object Headers do not alter Java APIs or bytecode, yet they change HotSpot's internal layout. Java agents that only transform bytecode and native code using JNI accessors typically have low layout dependency; profilers, SA, heap tools, and extensions reading raw mark words/class pointers must be updated. JDK 25 is opt-in and JDK 27 enables it by default, so test agents/tools/native libraries in both modes and use the rollback flag only to isolate regressions.
