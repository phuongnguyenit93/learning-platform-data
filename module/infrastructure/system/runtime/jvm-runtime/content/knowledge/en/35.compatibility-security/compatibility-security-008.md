# Limitations of Bytecode Verification and Class Loaders in Process Protection

Java has a verifier to check bytecode prior to execution and class loaders to control how classes are located, loaded, and identified. Both mechanisms are vital foundations of the JVM, yet they do not create a secure sandbox for untrusted code. The verifier validates bytecode structure and type safety under JVM rules; class loaders manage namespaces and class-loading boundaries. Neither inherently restricts reading files, opening sockets, spawning threads, consuming CPU/heap, invoking native code, or accessing shared process resources.

If a malicious plugin executes inside the same JVM as the host application, it typically runs under the same OS identity and shares most process resources. A separate class loader does not turn a plugin into a separate process. JPMS modules, package sealing, JAR signing, and bytecode verification likewise do not replace authorization or OS isolation.

This lesson clarifies the exact roles of the verifier, class loaders, and the module system; highlights ways untrusted code bypasses sandbox expectations; and outlines how to design proper boundaries for untrusted plugins using process isolation, container/OS controls, or VMs/microVMs paired with a least-privilege broker API.

## 1. Threat Model: What Are We Protecting?

Before choosing mechanisms, identify which code is trusted and which assets need protection.

Consider a platform allowing customers to install Java plugins for data transformation. Plugins may be developed by third parties, contain bugs, or be intentionally malicious. Assets to protect include:

- Secrets, credentials, tokens, and data belonging to other tenants.
- Configuration files, application data, and the host filesystem.
- Internal network connections, databases, metadata services, and control planes.
- CPU, heap, native memory, threads, file descriptors, and disk quotas.
- Availability of the host JVM and unrelated requests.
- Integrity of the classpath, module graph, and runtime configuration.

Distinguish three categories of code:

| Code Category | Trust Level | Typical Handling |
|---|---|---|
| Internal code reviewed and released with the app | Higher, still prone to bugs | Runs in main JVM; apply least privilege in app and OS. |
| Vetted partner plugins with separate lifecycles | Medium | Depending on requirements, may use separate process, dedicated OS privileges, and narrow APIs. |
| User/tenant-uploaded or potentially adversarial code | Low | Do not treat class loaders/modules as sandboxes; run in an independent process/OS/VM boundary. |

The threat model should assume a plugin may deliberately invoke any API permitted by the runtime, run infinite loops, allocate unbounded memory, spawn many threads, access files/networks within process privileges, trigger deadlocks, or crash the host JVM if native code is available. For adversarial plugins, the design must cap impact even if the plugin ignores every host convention.

## 2. What Does the Bytecode Verifier Actually Guarantee?

### 2.1 Verification's Place in the Class Lifecycle

A class file contains bytecode, a constant pool, method descriptors, field metadata, attributes, and other structures. When a class is loaded, the JVM performs loading, linking, and initialization. Linking encompasses verification, preparation, and resolution per JVM specification; exact timing of certain operations may be lazy.

The verifier checks whether a class file and its bytecode obey format, type, and control-flow rules so the JVM can execute safely within its virtual machine model. Checks rely on class file format, the type system, and stack map frames where applicable.

Verification checks include:

- Valid class file structure, constant pool, and descriptors.
- Types on the operand stack and in local variables matching bytecode instructions.
- Every control-flow branch arriving at valid stack/local states.
- Object/reference types used consistently with invocations, field accesses, and casts.
- Rules for uninitialized objects, constructors, and `<init>` calls.
- Stack map frames and verification type constraints per class file version.
- Certain access/linking and loader constraints enforced at corresponding stages.

For example, the verifier prevents bytecode from treating an integer as an arbitrary object reference, or jumping to an instruction offset with an incompatible operand stack shape. This preserves type-safe execution and keeps the JVM from handling arbitrary unverified bytecode states like an unchecked native CPU.

### 2.2 Verification Does Not Prove Business or Resource Safety

A program with completely valid bytecode can still:

- Read any file the process is allowed to read.
- Send requests to any host or network the process can reach.
- Call APIs that delete data or alter configuration if the code holds appropriate references/APIs.
- Run infinite loops or algorithms with extreme complexity.
- Allocate objects until the heap is exhausted.
- Spawn many threads or hold locks that stall other components.
- Write unbounded logs or fill disks writable by the process.
- Invoke native/JNI libraries if libraries and access exist.
- Trigger bugs in host libraries or the JVM.

The verifier checks whether bytecode obeys virtual machine rules; it does not analyze whether an algorithm terminates, accesses only authorized tenant data, respects quotas, or has permission to open a file.

### 2.3 Example: Valid Bytecode Causing Heap Exhaustion

The following code compiles into completely valid bytecode:

```java
import java.util.ArrayList;
import java.util.List;

public final class MemoryExhaustion {
    public static void main(String[] args) {
        List<byte[]> retained = new ArrayList<>();
        while (true) {
            retained.add(new byte[1024 * 1024]);
        }
    }
}
```

The verifier does not reject this program. Every allocation instruction and collection call is valid; the unbounded retention is the problem. At runtime, the process can hit `OutOfMemoryError` or be terminated by the OS/container OOM killer depending on memory limits.

### 2.4 Example: Valid Bytecode Accessing Files

```java
import java.nio.file.Files;
import java.nio.file.Path;

public final class ReadHostFile {
    public static void main(String[] args) throws Exception {
        byte[] data = Files.readAllBytes(Path.of("/etc/hostname"));
        System.out.println(new String(data));
    }
}
```

The verifier has no concept of whether `/etc/hostname` is a resource a plugin should read. The outcome depends on OS identity, filesystem permissions, mount namespaces, sandbox policies, and host-supplied APIs. If the plugin runs under the same user as the host, it normally inherits the host's read permissions.

### 2.5 `-Xverify:all` Is Not a Sandbox

In HotSpot, `-Xverify:all` requests verification of all classes instead of only the runtime's default scope. This is an option for bytecode verification and class-file diagnostics; it adds no authorization policy, quota, or process isolation.

Never use `-Xverify:all` as a defense against malicious plugins. A program with valid bytecode that abuses APIs passes verification and executes with process privileges.

## 3. Class Loaders: Namespaces and Identity, Not Security Boundaries

### 3.1 Class Identity Is Bound to the Defining Loader

In the JVM, a class's runtime identity is not solely its binary name. A class is identified by the pair:

```text
(binary class name, defining class loader)
```

Two classes named `com.example.Plugin` defined by two different class loaders are two distinct runtime types. This is useful for application servers, plugin frameworks, hot reload, and applications needing multiple versions of a library.

Class loaders also participate in defining runtime packages. Packages sharing a name but defined by separate loaders are not automatically the same runtime package for package-private access rules. This is a JVM namespace/access rule, not file or network authorization.

### 3.2 Parent Delegation

Standard class loaders query their parent before searching locally. Parent delegation ensures platform classes and shared APIs load consistently. Custom loaders can alter lookup order or use child-first loading for certain classes, affecting class resolution and identity only.

Conceptual diagram:

```mermaid
flowchart TD
    A[Application / System ClassLoader] --> B[Plugin ClassLoader A]
    A --> C[Plugin ClassLoader B]
    A --> D[Shared host API]
    B --> E[Plugin A classes]
    C --> F[Plugin B classes]
    B --> D
    C --> D
```

Each plugin can occupy its own class namespace, yet all remain inside the same OS process and generally share the heap, GC, process credentials, file descriptors, address space, and runtime services.

### 3.3 Class Loaders Do Not Restrict Code Privileges

A custom class loader controls which classes are found or defined. It does not automatically prevent loaded code from:

- Calling `Files`, `Socket`, `ProcessBuilder`, or other system APIs.
- Reading system properties or environment variables accessible to the process.
- Creating threads, executors, timers, or shutdown hooks.
- Accessing shared static services/APIs from parent loaders.
- Putting pressure on heap, metaspace, CPU, native memory, or GC.
- Calling JNI/native libraries if reachable.
- Calling `System.exit`/`Runtime.halt` and impacting the entire process, unless the host has another mechanism preventing it.

A class loader has no independent CPU counter, heap quota, thread quota, file quota, or network policy. If a plugin enters an infinite loop, host threads can suffer CPU starvation; if a plugin allocates unboundedly, the shared heap can still be exhausted.

### 3.4 `URLClassLoader.close()` Does Not Terminate a Plugin

`URLClassLoader.close()` closes resources such as JAR/file handles opened by the loader. It does not stop threads spawned by the plugin, clear references to instances/classes, unregister listeners, or immediately unload classes.

For a class loader to be reclaimed, every strong reference to the loader, classes it defined, and objects referencing it must disappear. Even once unreachable, class unloading still depends on GC and runtime behavior. This is lifecycle/memory management, not containment.

### 3.5 Example: A Custom Loader Does Not Create a Sandbox

```java
import java.net.URL;
import java.net.URLClassLoader;

public final class PluginLoaderDemo {
    public static void main(String[] args) throws Exception {
        URL pluginJar = new URL("file:/opt/app/plugins/plugin.jar");
        try (URLClassLoader loader = new URLClassLoader(
                new URL[]{pluginJar}, ClassLoader.getSystemClassLoader())) {
            Class<?> plugin = loader.loadClass("com.example.PluginEntry");
            Object instance = plugin.getDeclaredConstructor().newInstance();
            plugin.getMethod("run").invoke(instance);
        }
    }
}
```

The loader lets the host load classes from the plugin JAR. If `PluginEntry.run()` calls `Files.readString`, opens a socket, or creates threads, those calls execute inside the host process under host privileges. `try-with-resources` closes the loader afterward, but cannot undo effects that already occurred.

## 4. Other Mechanisms That Also Do Not Create Sandboxes

### 4.1 JPMS: Encapsulation and Readability

The Java Platform Module System (JPMS) lets modules declare dependencies, exported packages, opened packages, and service usage. Strong encapsulation can prevent code in another module from accessing internal packages/members per module rules.

JPMS helps to:

- Reduce coupling and constrain public APIs.
- Prevent reflective access into unopened packages.
- Separate module graphs and manage versions/module layers.
- Control which packages are exported or opened.

Yet modules still execute inside the same process. A module permitted to call public JDK or host APIs can still read files, spawn threads, send network requests, or consume heap within process scope. The module system provides no separate OS user, address space, CPU quota, or memory cgroup.

`--add-opens` grants additional reflective access to specified modules and should not be added broadly just to make plugins run. However, even without `--add-opens`, JPMS does not turn modules into general-purpose sandboxes.

### 4.2 Package Sealing and JAR Signing

Package sealing prevents a package from spanning multiple code sources under certain class-loading conditions. JAR signing verifies content signed by a given key and detects tampering after signing.

These mechanisms address provenance, integrity, or namespaces. They do not prove signed code is benign and do not constrain runtime privileges. Malicious code can be signed by a compromised publisher; unsigned code can be benign yet still require vetting. Signatures do not replace authorization or isolation.

### 4.3 Reflection, `MethodHandles`, and Native Code

Reflection and `MethodHandles` are valid runtime mechanisms governed by Java/JPMS access rules. If a plugin holds a reference to a permitted API, it can invoke that API. If the host opens internal packages or supplies overly broad capabilities, plugins can leverage them.

JNI and native code can access memory and native APIs beneath the Java type system. A bug or malicious behavior in a native library can crash or corrupt the process. The bytecode verifier does not inspect native code called via JNI.

Low-level APIs like `Unsafe` or the Foreign Function & Memory API must also be evaluated against JDK version, module access, and code privileges. Do not build sandboxes assuming a static denylist of dangerous APIs will remain complete across future runtimes.

### 4.4 Security Manager and Changes Across JDK Lines

The Security Manager previously provided permission checks in some legacy Java applications, but was deprecated for removal under JEP 411 in JDK 17. JEP 486 permanently disabled the Security Manager starting in JDK 24. Do not design new architectures around re-enabling the Security Manager or relying on it as a future sandbox.

Legacy APIs may still exist for compatibility, yet permission enforcement is no longer a reliable boundary on modern JDKs. Consult migration guidance for your exact JDK and replace with process/OS isolation and narrow capability APIs.

## 5. Shared Process: Cross-Impact Vectors Between Plugin and Host

When untrusted code executes in the same JVM, many resources are shared or process-wide.

| Resource / Vector | Same-Process Risk |
|---|---|
| Java heap | Plugins can retain objects or allocate enough to trigger OOME for the host. |
| CPU | Infinite loops or heavy compute saturate cores and raise latency. |
| Threads/executors | Thread explosion, deadlocks, starvation, or retained TCCL/class loaders. |
| System properties/environment | Can expose configuration or alter shared library behavior. |
| Filesystem | Code can read/write any file permitted to the process's OS identity. |
| Network | Code can connect to any endpoint reachable by the process. |
| System streams/logging | Can flood logs, forge log lines, or fill disks/log pipelines. |
| Shutdown hooks/exit | Can terminate the process or delay shutdown. |
| Shared registries | Can alter host listeners, MBeans, drivers, caches, or callbacks if exposed. |
| JNI/native libraries | Can crash or corrupt process state. |

### 5.1 System-Wide Mutable State

Global state such as default locale, timezone, system properties, security providers, logging configuration, default uncaught exception handlers, system streams, and shutdown hooks affects many components. A plugin mutating global state can alter host behavior.

Do not pass plugins references to global administrative services. When configuration is needed, pass immutable objects containing only the data the plugin requires.

### 5.2 Thread Context Class Loader

Many frameworks use the thread context class loader (TCCL) to locate resources and service providers. A plugin can set TCCL on the current thread or spawn threads whose TCCL points to its loader. If those threads outlive the plugin lifecycle, they retain the old class loader and cause a class loader leak.

Within the same process, plugins can also spawn threads unmanaged by the host. If the host executes plugin code, it should use host-managed executors with strict concurrency limits and lifecycles; even then, shared executors do not form a security sandbox against adversarial code.

### 5.3 Shared Heap and GC

GC manages a single shared heap. A plugin generating long-lived objects increases pauses, grows the live set, and risks OOM for the host. No `ClassLoader` API imposes a per-loader heap quota. Tracking per-tenant allocations and retained heap helps observability, not prevention, if all code shares one process.

### 5.4 Process-Wide Termination

`System.exit` or `Runtime.halt` affects the entire JVM process. Blocking via wrappers or conventions is unreliable against adversarial code; calls can route through helpers, libraries, or native APIs. To guarantee a plugin cannot terminate the host, run the plugin in a separate process so the host survives worker termination.

## 6. Why Same-JVM Sandboxes Are Hard to Trust

An in-process sandbox must block every path to sensitive resources, including direct APIs, reflection, method handles, shared object references, threads, native code, runtime internals, and new APIs added in future JDKs. Denylists easily miss paths and drift across versions.

Core challenges:

1. **Broad API surface:** the JDK and dependencies expose thousands of APIs, many with OS side effects.
2. **Shared authority:** all code runs under the host's process identity and OS privileges.
3. **Shared failure domain:** OOME, deadlocks, native crashes, or process exits can bring down the host.
4. **Evolving reflection/encapsulation:** module boundaries constrain some access, not overall process policy.
5. **Native escapes:** JNI and native libraries bypass Java bytecode verification.
6. **Future compatibility:** new APIs can introduce capabilities; denylists require continual maintenance.
7. **Lack of resource isolation:** class loaders and modules enforce no CPU, memory, thread, file descriptor, or network quotas.

Therefore, class loader isolation is valuable for namespaces, dependency conflicts, and lifecycles. Do not use it as a boundary against malicious code.

## 7. Recommended Architecture: Running Plugins in Separate Processes

### 7.1 Host and Worker

The host receives requests, authenticates callers, checks quotas, and sends a bounded message to a worker process. The worker executes the plugin under a dedicated OS identity and resource budget, then returns a result over IPC. The host validates schemas and status before using the result.

```mermaid
flowchart LR
    U[Caller / Tenant] --> H[Host JVM]
    H -->|Validate input + authorize| B[Broker API]
    B -->|Bounded IPC request| W[Plugin worker process]
    W --> P[Untrusted plugin]
    P --> W
    W -->|Bounded result / error| B
    B -->|Validate response| H
    W --- S[OS sandbox / cgroup / filesystem / network policy]
```

The host keeps secrets and data-access authority. The worker receives only the data required for one task and may invoke only defined broker operations.

### 7.2 What Does a Process Boundary Provide?

A separate process provides its own address space and process lifecycle. The host can:

- Assign a dedicated OS user/group to the worker.
- Cap CPU, memory, PIDs/threads, and file descriptors.
- Enforce filesystem namespaces, mount allowlists, and read-only root filesystems.
- Block network egress or restrict to specific endpoints.
- Enforce syscall policies via seccomp and mandatory access control such as AppArmor/SELinux.
- Terminate/restart workers on timeouts, crashes, or quota breaches.
- Collect isolated logs, exit statuses, core dumps, and metrics.

A process boundary is stronger than a class loader because the OS enforces access rights. Still, two processes running as the same privileged user with shared filesystem/network access can interfere with one another. Explicit OS policies are essential.

### 7.3 Containers and Container Limitations

Containers provide isolation via namespaces, cgroups, capabilities, mounts, and runtime policies. Containers usually still share a kernel with the host. Misconfigurations—privileged containers, broad `hostPath` mounts, Docker sockets, host networking, extra capabilities, or running as root—can severely weaken the boundary.

For untrusted plugins:

- Run non-root with a dedicated UID/GID.
- Drop unnecessary Linux capabilities.
- Use a read-only root filesystem and minimal data mounts.
- Never mount host sockets, container runtime sockets, or unnecessary secrets.
- Apply CPU, memory, PID, and ephemeral-storage limits.
- Apply appropriate seccomp/AppArmor/SELinux policies.
- Use deny-by-default networking, opening only necessary egress.
- Patch kernels/container runtimes and monitor vulnerabilities.

Containers are a useful isolation layer, though not independent VMs. If code is highly adversarial or carries high blast radius, evaluate VMs/microVMs and dedicated sandbox runtimes.

### 7.4 VMs or microVMs

VMs/microVMs establish a hypervisor boundary and separate guest kernel, reducing direct kernel sharing between untrusted workloads and the host. They incur higher startup, memory, and operational costs than processes/containers, yet suit adversarial code or stricter isolation demands.

VMs are not automatically impervious either: keep hypervisors/guests patched, minimize virtual devices/emulation, lock down network/storage, manage images, and minimize attack surface. Choose isolation depth based on threat model and acceptable impact.

## 8. Broker APIs and Capability-Based Design

### 8.1 Never Pass Overly Broad Host Privileges

If a plugin needs to read a document, the host should pass validated content or expose `readDocument(documentId)` with tenant-scoped authorization. Do not pass arbitrary `Path` handles or broad filesystem access.

If a plugin needs to send notifications, the broker should expose `sendNotification(destination, payload)` with allowlists, quotas, and auditing. Do not supply raw sockets or shared credentials.

### 8.2 Designing Narrow APIs

A well-designed broker API has these traits:

- Each operation represents a single explicit capability.
- Authorization runs in the host on every request.
- Inputs/outputs have schemas, size limits, and versioning.
- Never accepts arbitrary shell commands, raw SQL, or unvalidated absolute paths unless strictly required.
- Enforces timeouts, cancellation, concurrency limits, and rate limits.
- Tags tenant/request identity and emits audit events.
- Never sends long-lived secrets to workers when operations can be proxied through the host.

### 8.3 IPC Example with `ProcessBuilder`

Example host launching a worker with a fixed executable and arguments:

```java
import java.io.IOException;
import java.nio.file.Path;
import java.util.List;

public final class WorkerLauncher {
    public Process startWorker(Path workerExecutable, Path workDirectory)
            throws IOException {
        return new ProcessBuilder(List.of(
                workerExecutable.toString(),
                "--protocol", "stdio-v1"))
                .directory(workDirectory.toFile())
                .redirectError(ProcessBuilder.Redirect.INHERIT)
                .start();
    }
}
```

This illustrates avoiding concatenating commands into a shell string. It is not a complete sandbox on its own: the worker still runs under the host's OS identity and privileges unless user, namespaces, cgroups, seccomp, filesystem, and network policies are configured externally. Never pass user input directly into executable paths or arguments.

### 8.4 Bounded IPC Protocols

Example JSON message:

```json
{
  "protocolVersion": 1,
  "requestId": "req-123",
  "operation": "transform",
  "tenantContext": "tenant-opaque-id",
  "payload": {
    "document": "..."
  }
}
```

Production protocols require worker identity authentication, frame/message size limits, in-flight request caps, timeouts, backpressure, schema validation, and malformed-input handling. When using stdio, separate stdout protocol streams from stderr diagnostics so logs do not corrupt framing. When using sockets, restrict socket permissions and authenticate peers.

### 8.5 Timeouts and Worker Termination

A timeout on the host must lead to genuine cancellation. If a worker stops responding, the host terminates the process per policy and spawns a fresh worker. Do not merely stop awaiting a `Future` on the host while leaving the worker consuming CPU and memory.

Design shutdown with a brief grace period for cleanup, followed by forced termination if needed. Workers cannot block host termination via shutdown hooks or non-daemon threads because workers are independent processes.

## 9. Resource Isolation and Quotas

### 9.1 CPU

Cap CPU with cgroups/CPU quotas or appropriate schedulers. Bound per-request execution time on the host. CPU quotas prevent a single worker from monopolizing cores, though they can increase worker latency; measure and size quotas against SLAs.

### 9.2 Memory

Set worker memory limits and track `memory.current`/peak usage. Ensure a worker can be killed and restarted without placing the host in the same over-limit memory cgroup. For large payloads, use streaming/chunking rather than copying full payloads repeatedly.

### 9.3 PIDs/Threads and File Descriptors

Cap process/thread counts and file descriptors. Workers can spawn threads or open files/sockets continuously; quotas protect the node. Also cap concurrent workers launched by the host so aggregate budgets do not exceed node capacity.

### 9.4 Filesystem and Temporary Storage

Mount only needed inputs read-only; mount a dedicated output directory with quotas. Use bounded `tmpfs` or ephemeral volumes for temp files. Never let workers read `/proc`, host roots, container sockets, or credentials unnecessarily.

### 9.5 Network

Deny egress by default. If a plugin must call a service, use a broker or destination/port allowlists via network policies. Defend against SSRF by validating DNS resolution, IP ranges, redirects, and internal addresses; never rely on a naive hostname check that ignores redirects.

## 10. Example Untrusted Plugin Design

### 10.1 Insecure Model

```text
Host JVM
  ├── Application services and secrets
  ├── Shared heap / threads / GC
  └── CustomClassLoader(plugin.jar)
        └── UntrustedPlugin.run()
```

The plugin has its own class namespace, yet it can call exposed APIs, read files allowed to the process, spawn threads, exhaust the shared heap, and terminate the JVM. No independent resource quotas exist.

### 10.2 Bounded Model

```text
Host JVM (trusted)
  ├── Authentication / authorization
  ├── Secrets and business data
  ├── Broker API
  └── Bounded IPC
         |
         v
Worker process (untrusted)
  ├── Dedicated UID/GID
  ├── Read-only root + limited work dir
  ├── CPU / memory / PID quotas
  ├── Network deny-by-default
  ├── Seccomp + AppArmor/SELinux
  └── Plugin runtime
```

The host never shares raw secrets. The worker receives validated input and emits schema-checked output. The host validates output before committing data or calling downstream services.

### 10.3 Example Threat/Control Matrix

| Threat | Solved by Class Loader / Verifier? | Appropriate Control |
|---|---|---|
| Type-unsafe / stack-invalid bytecode | Yes, within verifier rules. | JVM verification and artifact checks. |
| Reading host files | No. | OS user, mount namespace, filesystem permissions, broker API. |
| Connecting to internal networks | No. | Network namespace/policy, egress allowlist, broker. |
| Infinite loop | No. | CPU quota, deadline, and process termination. |
| Unbounded memory allocation | No. | Memory cgroup/limit and worker process boundary. |
| Thread explosion | No. | PID quota, executor policy, process isolation. |
| Invoking native code | Not guaranteed. | Omit native libraries/capabilities; OS/VM sandbox. |
| Calling `System.exit` | No. | Separate process so exit affects only the worker. |
| Class name collisions | Namespace separation helps. | Class loader/module design. |
| Cross-module reflection | JPMS can restrict some access. | Minimal module exports/opens; OS boundary still needed. |

## 11. Additional Controls in the Host Application

Process isolation is the primary boundary for adversarial code; the host still requires input/output validation and operational controls.

### 11.1 Input and Output Validation

- Validate schemas, encodings, sizes, and element counts.
- Cap nesting depth and decompressed sizes to mitigate payload expansion attacks.
- Never trust plugin output solely because the worker exited with code `0`.
- Validate outputs before writing to databases or calling downstream services.
- Attach request IDs, tenant identities, and versions for traceability.

### 11.2 Idempotency and Side Effects

If a worker dies mid-execution, the host may not know whether a side effect completed. Design operations to be idempotent or use request state/commit protocols. Workers should not hold direct write access to business databases when the host can broker those writes.

### 11.3 Supply Chain and Artifact Integrity

Verify plugin provenance, versions, checksums, dependencies, and vulnerabilities. Digital signatures verify publisher/artifact integrity under a trust policy, but do not prove a plugin is benign. Build/review pipelines and runtime isolation solve different layers of the problem.

### 11.4 Observability

Log worker starts/stops, plugin versions, request IDs, durations, peak CPU/memory, exit statuses, timeouts, quota violations, and broker operations. Avoid logging sensitive payloads. Alert on worker restart rates, OOM kills, CPU throttling, and queue depth.

## 12. Testing Boundaries and Failure Containment

A sandbox is meaningful only when tests prove unauthorized resources are denied and the host survives worker failures.

| Test Case | Expected Outcome |
|---|---|
| Plugin reads a host secret file | Denied by OS permissions/mount policy; host never sends secrets over broker. |
| Plugin connects to non-allowlisted endpoint | Blocked by network policy. |
| Plugin triggers a CPU loop | Worker constrained by quota/deadline and terminated. |
| Plugin allocates unbounded memory | Worker hits memory limit; host stays healthy. |
| Plugin spawns unbounded threads/processes | PID limit blocks or worker is terminated. |
| Plugin calls `System.exit` | Only the worker process exits; host keeps running. |
| Plugin returns oversized/malformed message | Broker rejects, enforces size limits, and emits audit log. |
| Plugin hangs without replying | Timeout, cancellation, and process termination engage. |
| Worker crash / native crash | Host detects exit, isolates failure, and restarts worker cleanly. |
| Plugin attempts cross-tenant access | Broker authorization denies based on request identity. |

Run tests in staging with synthetic data and production-equivalent policies. Never use real production secrets to test unauthorized access paths.

## 13. Choosing Boundaries by Risk Level

| Risk Level | Example | Boundaries Typically Considered |
|---|---|---|
| Internal code, same release, reviewed | Team-owned extensions | Modules/packages/class loaders for code organization; main process if threat model permits. |
| Vetted partner plugins | Narrow-privilege integrations | Separate process with OS user, quotas, IPC, and egress policies. |
| Tenant-supplied code | Arbitrary scripts/plugins | Unprivileged worker process/container, filesystem/network allowlists, quotas, broker. |
| Adversarial or high-consequence code | Arbitrary external native/Java code | VM/microVM or dedicated sandbox, kernel/hypervisor defense-in-depth, narrow broker. |

No single setup suits every environment. Evaluate trust levels, asset value, exploitability, kernel/hypervisor threats, latency budgets, and operational maturity.

## 14. Common Design Mistakes

| Mistake | Why It Is Insufficient | Architectural Fix |
|---|---|---|
| Giving each plugin a `URLClassLoader` and treating it as a sandbox. | Loaders only separate namespaces, not process authority or resources. | Worker process/container/VM. |
| Relying on the bytecode verifier to stop malicious code. | Verifier checks structural/type validity, not authorization or resource quotas. | OS boundaries and broker APIs. |
| Relying solely on unexported JPMS modules. | Encapsulation does not block file/network/CPU/heap access available to the process. | Use modules for API design; process boundaries for containment. |
| Trusting signed JARs as safe. | Signatures tie artifacts to keys, not benign runtime behavior. | Supply-chain checks + isolation + least privilege. |
| Blocking a few classes like `System` or `Runtime`. | API denylists miss indirect/native paths and drift across JDKs. | Keep adversarial code out of the host process. |
| Passing plugins references to the full application context. | Grants broad capabilities and access to many services. | Narrow APIs, immutable inputs, and broker authorization. |
| Timing out a `Future` without killing the worker. | Code keeps running and consuming CPU/memory. | Deadlines + process termination + quotas. |
| Merely setting a low `-Xmx` for plugins. | The heap remains shared; no per-classloader heap quota exists. | Process/cgroup memory limits. |
| Privileged containers with broad host mounts. | Severely weakens the container boundary. | Non-root, drop capabilities, minimal mounts, seccomp/MAC. |
| Granting workers unrestricted network egress. | Allows reaching metadata/internal endpoints or exfiltrating data. | Deny-by-default, allowlists, and brokers. |

## 15. Process for Migrating Plugins Out of the Same JVM to Worker Processes

1. **Inventory capabilities:** list files, networks, databases, secrets, threads, native libraries, and host APIs currently used by plugins.
2. **Define contracts:** specify input/output schemas, operations, error models, timeouts, and versioning.
3. **Separate secrets:** keep credentials in the host/broker; never pass long-lived secrets to workers.
4. **Separate lifecycles:** give workers startup, health checks, graceful shutdown, timeouts, and forced termination.
5. **Set OS identities:** dedicated UID/GID, non-root, minimal filesystem permissions.
6. **Set quotas:** CPU, memory, PIDs/threads, file descriptors, disk, and concurrency.
7. **Set network policies:** deny-by-default, allowing only essential endpoints or using a broker.
8. **Constrain IPC:** frame sizes, request rates, response sizes, timeouts, authentication, and backpressure.
9. **Protect the host:** validate outputs, enforce idempotency, audit, and apply circuit breakers.
10. **Test failure containment:** OOM, CPU loops, crashes, malformed responses, network denials, and host secret access.
11. **Controlled rollout:** canary workers, monitor latency/resources/restarts, and maintain rollback paths.
12. **Retire old paths:** remove in-process plugin loaders only after traffic has migrated and old lifecycles are verified cleared.

## 16. Key Takeaways

- The bytecode verifier ensures class files/bytecode obey JVM rules and type-safe execution; it does not prove business or resource safety.
- Valid bytecode can still read files, open sockets, spawn threads, allocate unboundedly, or call dangerous APIs available to the process.
- Class identity binds to binary name and defining class loader; loaders isolate namespaces and aid lifecycle/dependency management.
- Class loaders do not create separate processes, separate OS identities, heap quotas, CPU quotas, or network policies.
- `URLClassLoader.close()` closes loader-opened resources; it does not stop threads, clear all references, or force class unloading.
- JPMS aids encapsulation, readability, and module organization; module layers are not sandboxes.
- JAR signing verifies origin/integrity under key trust; it does not prove code is safe.
- JNI/native code is not checked by the bytecode verifier like Java bytecode and can impact the entire process.
- The Security Manager was deprecated for removal in JDK 17 under JEP 411 and permanently disabled in JDK 24 under JEP 486.
- Never run adversarial code inside the host JVM solely because you use verification, custom class loaders, package sealing, or JPMS.
- Use process/OS boundaries with dedicated users, filesystem/network policies, cgroup quotas, and seccomp/MAC; consider VMs/microVMs for high risk.
- Broker APIs should be narrow, authorize every request, bound inputs/outputs, enforce timeouts/quotas, and emit audits.
- Testing must prove workers are blocked from unauthorized access and contained on quota breaches, hangs, or crashes while the host stays healthy.

Use the verifier to ensure valid bytecode, class loaders to organize namespaces, and JPMS to manage encapsulation. Whenever untrusted code must run, move the boundary outside the host JVM: a worker process with minimal OS privileges, bounded resources, and a narrow broker API. For highly adversarial code, evaluate VMs/microVMs. This separation grounds containment in mechanisms the OS can enforce rather than expecting class loading to act as a sandbox.

## 17. References

- [The Java Virtual Machine Specification — Verification](https://docs.oracle.com/javase/specs/jvms/se21/html/jvms-4.html#jvms-4.10) — class file structure and bytecode verification.
- [The Java Virtual Machine Specification — Loading, Linking, and Initialization](https://docs.oracle.com/javase/specs/jvms/se21/html/jvms-5.html) — class loading, linking, initialization, and class identity.
- [JEP 411: Deprecate the Security Manager for Removal](https://openjdk.org/jeps/411) — deprecation process in JDK 17.
- [JEP 486: Permanently Disable the Security Manager](https://openjdk.org/jeps/486) — changes starting in JDK 24.
- [Java Platform Module System](https://openjdk.org/jeps/261) — module readability, exports, opens, and module layers.
- [Secure Coding Guidelines for Java SE](https://www.oracle.com/java/technologies/javase/seccodeguide.html) — secure Java coding guidance.
