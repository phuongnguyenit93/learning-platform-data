# Attach Permissions, Agent Loading, and Policy Changes Across JDKs

## 1. Objectives and Scope

Attach allows an external tool to connect to a running JVM to perform diagnostic or administrative operations. Java agents and native JVMTI agents can observe, measure, or alter runtime behavior. These capabilities are valuable for profilers, APMs, debuggers, testing tools, and operations systems, yet they also create a critical privilege boundary.

This lesson answers:
- Within what scope do the Attach API and tools like `jcmd` operate?
- How does a Java agent differ from a native JVMTI agent?
- Should agents be loaded at JVM startup or attached to a running process?
- How has the JDK changed warnings and policies around dynamic agent loading?
- When should `DisableAttachMechanism` be used versus only restricting dynamic agents?
- How do differences in the module system, Security Manager, and OS/container permissions affect attach?
- How do you test compatibility and protect the JVM from unauthorized agents or attach clients?

The scope covers the JVM runtime and deployment workflow. Attach and agent loading must be treated as high-privilege capabilities because an agent executes inside the application process and can observe or affect data being processed.

## 2. Distinguishing Attach, Java Agents, and Native JVMTI Agents

These three concepts are related but not synonymous:

| Mechanism | Role | Examples |
|---|---|---|
| Attach | Connect to a running JVM to send diagnostic commands or request agent loading | `jcmd`, Attach API, profiler attach |
| Java instrumentation agent | Java code receiving an `Instrumentation` instance to observe or transform class bytecode | APM, coverage, tracing, mocking |
| Native JVMTI agent | Native library using the JVM Tool Interface to receive events and access serviceability capabilities | Native profiler, debugger, runtime tooling |

Attach is the control/connection channel. An agent is a component loaded into the JVM. An agent can be loaded at startup or loaded dynamically via attach if allowed by the runtime and policy.

Not every attach command loads an agent. `jcmd` can request a thread dump, inspect flags, or start JFR without loading a Java agent. Conversely, an agent launched with the JVM via `-javaagent` does not require a post-startup attach client.

## 3. The Attach API and Connection Lifecycle

The Attach API resides in the `jdk.attach` module in modular JDKs. The commonly used API is `com.sun.tools.attach.VirtualMachine`.

A high-level operation flow:

1. Identify the PID of the target JVM.
2. Call `VirtualMachine.attach(pid)`.
3. Send a diagnostic operation or agent load request.
4. Read the result/exception and log an audit record.
5. Call `detach()` in all cases to release the connection.

Illustrative example:

~~~java
import com.sun.tools.attach.VirtualMachine;

public final class AttachAgentExample {
    public static void main(String[] args) throws Exception {
        String pid = args[0];
        String agentPath = args[1];

        VirtualMachine vm = VirtualMachine.attach(pid);
        try {
            vm.loadAgent(agentPath, "mode=observe");
        } finally {
            vm.detach();
        }
    }
}
~~~

In modular applications, the `jdk.attach` module must be present and resolved. When compiling/running the tool on a full JDK, you may need:

~~~bash
javac --add-modules jdk.attach AttachAgentExample.java
java --add-modules jdk.attach AttachAgentExample <pid> /opt/agents/observe-agent.jar
~~~

Exact syntax depends on how the tool is packaged. Custom runtime images built with `jlink` may omit `jdk.attach` or diagnostic tools; verify the image's module list rather than assuming every JRE includes the Attach API.

## 4. Diagnostic Tools Using Attach

Several JDK tools use attach to communicate with a running JVM:

~~~bash
jcmd -l
jcmd <pid> help
jcmd <pid> VM.version
jcmd <pid> VM.flags
jcmd <pid> VM.command_line
jcmd <pid> Thread.print -l
~~~

You can request a JFR recording:

~~~bash
jcmd <pid> JFR.start name=incident settings=profile duration=60s filename=/secure/incident.jfr
~~~

These commands require a live JVM, the correct PID, and a functioning attach mechanism. Available diagnostic commands vary by JDK/vendor. Some commands carry heavy impact or produce sensitive artifacts; inspect `help` and operational permissions before running them.

Attach access can also expose command lines, system properties, thread names, stack traces, or runtime configurations. Do not place secrets in JVM properties merely because only operators can run `jcmd`.

## 5. Attach Is a Local Trust Boundary

Attach is typically a local mechanism, not automatically a remote management protocol like JMX. Nevertheless, local does not mean safe.

Attach capability depends on:
- OS user/group and process access permissions.
- PID namespace and process visibility.
- Filesystem/temp directory and socket creation permissions.
- Whether the attach mechanism is disabled.
- JDK vendor/version and implementation details.
- Container runtime, security profile, and host privileges.
- OS policies such as `ptrace` restrictions or process isolation.

On many Unix HotSpot builds, the attach listener uses a socket in the temporary directory named with the PID, commonly seen as `.java_pid<PID>`. Exact paths, handshakes, and permissions depend on OS and JDK. Do not rely on the socket name as an independent security control.

If one user can attach to another user's JVM, they may be able to read state or request loading code into that process. Run each service under a dedicated OS identity and restrict shell/exec access to hosts and containers.

## 6. Attach on Linux, Windows, and Containers

### 6.1. Linux

On Linux, verify the process owner and PID:

~~~bash
ps -o pid,ppid,user,group,args -p <pid>
ps -L -p <pid> -o pid,tid,user,stat,comm
~~~

Check process namespaces, temporary directories, and OS privilege limits. `ptrace` policies, user namespaces, mount namespaces, and container runtimes can all affect diagnostic tools.

Do not assume `root` or the same username is always sufficient in every container: PID namespaces, UID mappings, filesystems, and runtime security policies can still block attach.

### 6.2. Windows

On Windows, attach and process inspection are governed by user identity, process access rights, sessions, named pipe/IPC implementations, and endpoint security policies. Use matching JDK tools and appropriate service account permissions; do not grant permanent administrator rights merely so a dashboard can pull metrics.

### 6.3. Containers and Kubernetes

In containers, an attach tool typically needs to see the target PID within the same PID namespace and have the required IPC/process permissions. A tool on the host may see host PIDs while the container sees different PIDs.

`kubectl exec` permissions, debug containers, or shared process namespaces elevate runtime access. RBAC for exec/ephemeral containers, node access, and secret volumes belong to the same trust boundary.

Do not enable privileged containers or broadly share the host PID namespace just to make attach convenient. Design controlled diagnostic paths and test them on the exact target deployment runtime.

## 7. Java Instrumentation Agents

A Java agent uses `java.lang.instrument.Instrumentation` to inspect class information and, if supported and granted capability, transform bytecode.

Two primary entry points:
- `premain(String, Instrumentation)`: invoked when the agent is loaded at JVM startup.
- `agentmain(String, Instrumentation)`: invoked when the agent is dynamically attached to a running JVM.

The agent manifest may declare:

~~~text
Manifest-Version: 1.0
Premain-Class: com.example.TraceAgent
Agent-Class: com.example.TraceAgent
Can-Redefine-Classes: true
Can-Retransform-Classes: true
~~~

Simple entry point example:

~~~java
import java.lang.instrument.Instrumentation;

public final class TraceAgent {
    public static void premain(String args, Instrumentation inst) {
        System.out.println("Trace agent started at JVM startup");
    }

    public static void agentmain(String args, Instrumentation inst) {
        System.out.println("Trace agent attached dynamically");
    }
}
~~~

This illustrates lifecycle hooks only. Real-world agents should use safe logging, handle errors, bound overhead, and never log payloads or secrets.

### 7.1. Redefine and Retransform

Instrumentation can provide capabilities to:
- Register a `ClassFileTransformer`.
- Retransform already-loaded classes if supported by the JVM and agent.
- Redefine classes within Instrumentation API constraints.
- Query loaded classes and certain runtime metadata.

Standard redefinition does not permit arbitrary class schema changes such as adding or removing fields/methods or changing superclasses/interfaces. Exact limits must be verified against the Instrumentation specification and JVM implementation.

Capabilities like `Can-Redefine-Classes` and `Can-Retransform-Classes` must be declared properly in the manifest and supported by the runtime. Do not assume an agent holds every capability merely because it loaded.

## 8. Native JVMTI Agents

JVMTI is a native interface for tooling. Agents are typically loaded via:
- `-agentlib:<name>[=<options>]`
- `-agentpath:<absolute-path>[=<options>]`

At startup, a native agent can provide `Agent_OnLoad`. During dynamic attach, the runtime/tool can invoke `Agent_OnAttach` if supported by the agent and VM.

JVMTI can provide events and capabilities for threads, class loading, method entry/exit, heap, monitors, breakpoints, or bytecode instrumentation depending on granted capabilities.

Native agents execute in-process and can crash the JVM on memory corruption, ABI mismatch, race conditions, or native bugs. Verify:
- Library architecture and ABI.
- JDK/JVMTI compatibility.
- Native dependencies and dynamic loader paths.
- Symbols and build IDs.
- Thread safety and pointer lifetimes.
- Event and callback overhead.

Native agents can deeply alter process state. Load only binaries with verified provenance and compatibility.

## 9. Startup Loading vs. Dynamic Loading

### 9.1. Startup Java Agents

Loading a Java agent at JVM startup:

~~~bash
java -javaagent:/opt/agents/trace-agent.jar=mode=observe -jar app.jar
~~~

The JVM invokes `premain` before calling the application's `main` per the agent startup sequence. This is typically easier to govern when an agent is a mandatory part of the deployment.

Advantages:
- Agent and version are explicitly declared in deployment manifests.
- Checksums and signatures can be verified before the process starts.
- No attach client needs post-startup privileges against the JVM.
- Dynamic loading policies can be tightened without breaking the agent.
- Easily reproducible between staging and production.

Risks still exist: startup agents can affect bytecode, startup time, memory, and performance. Test agents alongside the application build.

### 9.2. Startup Native Agents

Loading a native agent at startup:

~~~bash
java -agentlib:jdwp=transport=dt_socket,server=y,suspend=n,address=127.0.0.1:5005 -jar app.jar
~~~

Or:

~~~bash
java -agentpath:/opt/agents/libprofiler.so=mode=cpu -jar app.jar
~~~

JDWP is a debugger interface and must be strictly protected. Never bind debugger ports to public networks. Native agents must match the OS, architecture, and ABI.

### 9.3. Dynamic Java Agents

The Attach API can request loading an agent into a running JVM:

~~~java
vm.loadAgent("/opt/agents/trace-agent.jar", "mode=observe");
~~~

Dynamic loading is useful for profilers or temporary investigations, yet an agent added after startup can unexpectedly alter behavior. Record who initiated it, which agent, its checksum, timestamp, and options.

### 9.4. Dynamic Native Agents

The Attach API offers methods such as `loadAgentLibrary` or `loadAgentPath` depending on the JDK. Dynamically loaded native agents carry deep impact and crash risks similar to startup native agents.

Use only when strictly required and runtime/agent support is confirmed. Whenever possible, move permanent instrumentation into startup configuration.

## 10. JDK 21 and Dynamic Agent Loading Policy Changes

JEP 451 was implemented in JDK 21 to prepare for restricting dynamic agent loading. When an agent is dynamically loaded on JDK 21, the JVM emits a warning that a Java agent was loaded dynamically. The goal is to make clear that dynamic agent loading can alter a running application's behavior and requires governance.

Key points:
- JDK 21 still permits dynamic agent loading by default, while emitting a warning.
- On JDK 21, `-XX:+EnableDynamicAgentLoading` explicitly signals that the deployment accepts dynamic loading and suppresses the warning; it is not enabling a feature disabled by default in that release.
- In a later JDK release, if dynamic loading becomes disabled by default, this flag can serve as the explicit opt-in to re-enable it, depending on runtime policy.
- `-Djdk.instrument.traceUsage` can help trace Instrumentation API usage during investigations.
- JEP 451 prepares for dynamic loading to be disabled by default in a future JDK release.
- Startup agents via `-javaagent` or native startup agents are a separate mechanism; dynamic loading warnings do not mean startup agents are prohibited.

Actual policies depend on JDK major version, vendor, update release, and flags. Do not infer JDK 22/23/24/25 behavior solely from JDK 21. Check release notes and test on the exact intended production binary.

### 10.1. When to Use `EnableDynamicAgentLoading`?

Use an explicit opt-in when:
- A profiler/diagnostic workflow genuinely needs to load agents after startup.
- The tool is approved and pinned by version and checksum.
- Attach permissions are restricted to specific operators or service identities.
- Auditing, change records, and time limits are in place.
- Overhead has been measured and a rollback plan exists.

Do not add the flag just to silence warnings without first identifying which agent triggered the warning and why it needs dynamic loading.

### 10.2. Tracing the Agent Causing Warnings

Check:
- Which `-javaagent`, `-agentlib`, or `-agentpath` flags are on the startup command line?
- Which library calls the Attach API or self-attach?
- Do build/test tools attach an agent automatically?
- Which agent was loaded after startup, and by which process/user?
- Does a newer JFR/agent/monitoring product version require configuration updates?

Use `-Djdk.instrument.traceUsage` in appropriate environments to locate Instrumentation API call sites. This property assists investigation; it is not an authorization or complete auditing mechanism.

## 11. `DisableAttachMechanism` vs. Disabling Dynamic Agents

HotSpot provides the flag:

~~~bash
-XX:+DisableAttachMechanism
~~~

This flag disables the JVM's attach mechanism. Consequences include:
- `jcmd` and attach-based tools cannot connect.
- The Attach API cannot attach to the process via that mechanism.
- Dynamic Java/native agents via attach stop working.
- Workflows capturing thread dumps, JFR, or diagnostic commands via attach are impacted.

This is a broader measure than disabling dynamic agent loading. If the goal is only to control post-startup agent loading, use the dynamic loading policies supported by the JDK and preserve diagnostic attach where your threat model permits.

Before enabling `DisableAttachMechanism`:
1. List `jcmd`, profilers, APMs, JFR automation, and incident tools in use.
2. Identify alternatives such as startup/continuous JFR recordings or metrics exporters.
3. Verify whether any tool uses the Attach API implicitly.
4. Test in staging with the exact JDK and deployment image.
5. Document how to collect thread dumps, heap dumps, and diagnostics during incidents.
6. Roll out only once operators retain viable incident-support procedures.

Do not treat this flag as a substitute for OS account separation, container RBAC, or protecting dump files.

## 12. Self-Attach and Its Limitations

The Attach API normally prevents a JVM from attaching to itself by default. On HotSpot, it can be enabled via:

~~~bash
-Djdk.attach.allowAttachSelf=true
~~~

Some profilers or mocking frameworks use self-attach to load an agent into the current process. This can trigger dynamic loading warnings and depends on JDK policy.

Self-attach:
- Is not a protection mechanism against attach from other users.
- Does not replace process authorization.
- Can fail when the attach mechanism is disabled.
- Can fail on runtime images lacking the `jdk.attach` module.
- Must be tested against the target JDK and tool version.

Prefer configuring agents via `-javaagent` whenever possible. If a tool mandates self-attach, document the reason, version, and required flags in deployment/test configuration.

## 13. The Module System and Encapsulation Changes

Since JDK 9, the Java Platform Module System (JPMS) divides the runtime into modules. The Attach API resides in `jdk.attach`; the Instrumentation API resides in `java.instrument`. Custom runtime images may exclude unnecessary modules or tools.

Legacy agent libraries may access JDK internals via reflection or instrumentation. Encapsulation has tightened across releases; `--add-opens` can serve as a targeted compatibility workaround in some cases.

Example:

~~~bash
--add-opens java.base/java.lang=ALL-UNNAMED
~~~

Open only the specific package required for the target module. Avoid adding blanket `--add-opens` flags without knowing which library needs them and why.

Since JDK 17, `--illegal-access` no longer restores broad access as in earlier transition releases. Check warnings and upgrade agents/libraries to supported APIs. Test class transformation, reflection, the module path, and agent compatibility on every JDK upgrade.

## 14. Security Manager and Security Policy Changes Across JDKs

The Security Manager was Java's legacy sandboxing mechanism. Its policy changed across releases:
- JDK 17 deprecated the Security Manager for removal.
- JDK 18–23 continued the transition period; applications may still see warnings or restricted policies depending on the release.
- JDK 24 implemented JEP 486, permanently disabling the Security Manager. Applications can no longer rely on the Security Manager to sandbox code on this release.

If an application or agent depends on `Policy`, `Permission`, or `System.setSecurityManager`, inventory and redesign before upgrading. Do not assume legacy policy files continue protecting code.

Replacement control layers typically reside at:
- OS user/group and filesystem permissions.
- Container/VM isolation and namespaces.
- Network policies, firewalls, and service identities.
- Seccomp/AppArmor/SELinux or platform-equivalent controls.
- Secret managers, credential rotation, and least privilege.
- CPU, memory, PID, and file descriptor limits.

This change is distinct from dynamic agent loading. A JDK can alter Security Manager policy and agent loading policy at different milestones; manage each policy separately.

## 15. Compatibility Matrix Across JDKs

The table below provides historical/policy guidance and does not replace vendor release notes:

| JDK Milestone | Items to Check |
|---|---|
| JDK 8 | Attach API/agents predate the module system; inspect tools and legacy security behavior |
| JDK 9 | JPMS introduced; verify `jdk.attach`/`java.instrument` modules and module path |
| JDK 16–17 | Stronger encapsulation of JDK internals; JDK 17 deprecates Security Manager for removal |
| JDK 21 | JEP 451 warns on dynamic agent loading; verify opt-in flags and self-attach |
| JDK 24 | Security Manager permanently disabled per JEP 486 |
| Other JDK releases / vendor builds | Verify dynamic agent policies, flags, attach implementation, and tooling on the exact release |

For each JDK in your support matrix, record:
- Is the Attach API available?
- Which `jcmd` and diagnostic commands are supported?
- Do startup Java/native agents work?
- Is dynamic Java/native agent loading permitted by default?
- Are there warnings or opt-in flags?
- Is self-attach supported?
- Which tools does `DisableAttachMechanism` impact?
- Do agents use internal APIs or the Security Manager?
- Have JFR/Instrumentation/JVMTI capabilities changed?

## 16. Testing Agents and Attach Before Upgrading

### 16.1. Agent Inventory

Compile a list of:
- Name, vendor, version, and checksum.
- Java agent vs. native JVMTI agent.
- Startup vs. dynamic loading.
- `Premain-Class`/`Agent-Class` or native library path.
- Redefine/retransform capabilities.
- Supported JDK/OS/architecture combinations.
- Purpose, owner, and expiration date.
- Secrets/configuration read by the agent.
- CPU, memory, and startup overhead.

Look for agents injected indirectly by APMs, profilers, test frameworks, application servers, or observability sidecars.

### 16.2. Testing the Startup Path

Run the candidate with the exact `-javaagent`/`-agentlib`/`-agentpath` flags used in production. Verify:
- The agent loads exactly once.
- Startup does not fail due to manifests or native libraries.
- Bytecode transformers are compatible with the new JDK/framework.
- Application class loading and `main` startup succeed.
- No unexpected warnings or errors appear.
- CPU, heap, and startup time remain within budget.

### 16.3. Testing the Dynamic Path

If dynamic loading is required:
1. Run the candidate JVM with the defined policy.
2. Verify the attach client holds appropriate permissions.
3. Load the exact agent version and checksum.
4. Check release-specific warning/flag behavior.
5. Confirm `agentmain` or `Agent_OnAttach` executes.
6. Measure overhead and impact on in-flight requests.
7. Verify detach/cleanup and behavior after agent errors.
8. Test the case where dynamic loading is rejected.

If dynamic loading is not required, test that the deployment does not depend on it. Do not just turn off a flag and wait for production to reveal that a profiler or test harness self-attaches.

### 16.4. Testing Diagnostic Tools When Tightening Attach

If enabling `DisableAttachMechanism` or restricting attach:
- Check how `jcmd`/`jstack`/`jmap`/JFR workflows are affected.
- Verify monitoring agents still work if moved to startup.
- Confirm alternative evidence-collection paths work.
- Update runbooks and operator permissions.
- Document which tools are no longer usable.

## 17. Migrating Dynamic Agents to Startup Loading

A migration plan may include:

1. Identify libraries/frameworks using self-attach or calling the Attach API.
2. Locate releases that support startup agent loading.
3. Add the agent to dependency/artifact manifests and pin checksums.
4. Add `-javaagent` or native startup flags to deployment configs.
5. Run integration/load tests with the agent active.
6. Confirm unexpected dynamic load warnings disappear.
7. Remove self-attach workarounds or temporary flags.
8. Tighten dynamic loading if supported by policy and JDK.
9. Enable `DisableAttachMechanism` only if diagnostic attach is no longer needed.
10. Update runbooks, rollback procedures, and the support matrix.

Not every agent supports startup loading or preserves identical semantics when invoked from `premain` instead of `agentmain`. Review vendor documentation and test real functionality before switching.

## 18. Common Troubleshooting

| Symptom | Possible Cause | Investigation Path |
|---|---|---|
| `jcmd` does not see the PID | Different user/namespace, JVM not attachable, wrong PID | Check process owner, namespace, and JDK tools |
| Attach API reports unable to attach | Attach mechanism disabled or IPC/permission error | Check `DisableAttachMechanism`, temp dir, and OS policy |
| Self-attach rejected | `allowAttachSelf` not enabled or JDK/tool policy | Verify need and separate test configuration |
| Dynamic agent warning | Agent loaded post-startup on a warning-emitting JDK | Identify caller and move to startup if appropriate |
| Dynamic agent rejected | Policy/release disallows it or opt-in missing | Check JDK release, `EnableDynamicAgentLoading`, and agent docs |
| Agent loads but does not instrument classes | Transformer registration/capability/already-loaded classes | Check manifest, retransformation, and class loaders |
| `NoClassDefFoundError` with Attach API | Runtime image missing `jdk.attach` or module unresolved | Inspect `jlink` modules and toolchain |
| Native agent crash | ABI, symbols, pointer lifetime, or race | Use core dumps, exact symbols, and sanitizers |
| Agent fails after JDK upgrade | Internal API/JPMS/bytecode behavior changed | Upgrade agent, check targeted `--add-opens` |
| SecurityManager dependency stops running | Newer JDK disables Security Manager | Redesign isolation at OS/container layer |

Do not use `-XX:+DisableAttachMechanism` as a fix for `jcmd` errors when tools need attach. That flag disables the very mechanism those tools rely on.

## 19. Permission Model and Safe Operational Workflow

Design access according to risk:
- Build/release pipelines are permitted to place verified agents into startup config.
- Runtime service accounts have read-only access only to required agents/configs.
- Monitoring accounts have access only to required metrics.
- Operators receive incident-scoped, time-bound diagnostic permissions.
- Security/platform teams govern policies, images, networks, and auditing.
- Untrusted users are never allowed to supply agent paths or options to run inside the JVM.

Agents execute with process privileges. If the process can read secrets, database credentials, or customer data, an agent can access that data within runtime/OS limits. Never treat a Java agent as a harmless plugin.

Record agent identity, version, hash, source, load time, initiator, options, and approval. Never log secrets in agent options or command lines. Remove the agent or restart per runbook if an agent behaves unexpectedly.

## 20. Checklist Before Changing JDK or Attach Policy

- [ ] Inventory all Java agents and native JVMTI agents.
- [ ] Determine startup loading vs. dynamic loading.
- [ ] Record version, checksum, vendor, owner, and purpose.
- [ ] Verify `jdk.attach`/`java.instrument` modules exist in the runtime image.
- [ ] Test Attach API, `jcmd`, and diagnostic commands on each JDK.
- [ ] Check JEP 451 behavior and dynamic agent policy on the target JDK.
- [ ] Determine whether `EnableDynamicAgentLoading` is required.
- [ ] Locate self-attach usage and verify `jdk.attach.allowAttachSelf`.
- [ ] Assess whether `DisableAttachMechanism` breaks runbooks.
- [ ] Check JPMS, internal APIs, and targeted `--add-opens`.
- [ ] Check Security Manager dependencies when upgrading across JDK 17/24.
- [ ] Verify native agent ABI, architecture, and symbols.
- [ ] Measure startup, CPU, memory, latency, and agent overhead.
- [ ] Test dynamic loading rejection when required by policy.
- [ ] Enforce OS/container/RBAC restrictions and audit attach access.
- [ ] Prepare rollback and alternative diagnostic paths.

## 21. Key Takeaways

Attach allows external tools to connect to a running JVM; Java instrumentation agents and native JVMTI agents are code loaded into the process. Attach can serve `jcmd`/JFR/thread diagnostics without necessarily loading an agent. Agents can be loaded at startup or dynamically via the Attach API, but both paths require provenance and permission controls.

Starting in JDK 21, JEP 451 warns on dynamic agent loading and prepares to change defaults in future releases. On JDK 21, `EnableDynamicAgentLoading` indicates the deployment accepts dynamic loading and suppresses the warning; in later releases, this flag can act as an opt-in to re-enable it if the default switches to disabled. Always verify the exact JDK/vendor rather than generalizing from a single major version. `DisableAttachMechanism` disables attach more broadly and can break diagnostic workflows. Self-attach is a special case, not a security boundary.

JPMS since JDK 9 affects `jdk.attach`/`java.instrument` modules; JDK 17 deprecated the Security Manager for removal and JDK 24 permanently disables it under JEP 486. These are distinct policy changes that must be tracked in the compatibility matrix.

Prefer startup agents with pinned versions and checksums when instrumentation is a permanent requirement. Allow dynamic loading only with clear need, approval, auditing, and least privilege. Run tests on the exact JDK, OS, container image, and agent version; verify both allowed and rejected cases before rollout.
