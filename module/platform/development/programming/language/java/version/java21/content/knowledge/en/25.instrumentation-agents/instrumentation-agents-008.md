# Managing Agent Loading Permissions and Explicit Environment-Based Configuration

A Java agent can observe or modify bytecode within a JVM. Therefore, allowing a component to load an agent into a running process is a decision about integrity and process control, not just a way to turn on a profiler. In Java 21, HotSpot emits a warning when a Java agent or JVM TI agent is loaded dynamically. Administrators can explicitly allow it with `-XX:+EnableDynamicAgentLoading`, or block it with `-XX:-EnableDynamicAgentLoading`.

For agents required on every run, load them upfront using `-javaagent`, `-agentlib`, or `-agentpath`. For environments that do not need dynamic attach, set an explicit blocking policy. Only enable dynamic loading in controlled diagnostic or testing environments, and only permit trusted operators and trusted agent JARs.

## 1. Agent loading permission is a JVM-level decision

An agent runs inside the JVM process and can use the Instrumentation API or JVM Tool Interface (JVMTI) to instrument classes, alter method behavior, or assist diagnostic tools. An untrusted agent can deeply affect an application's data and behavior.

In Java 21, distinguish the two loading paths:

| Mechanism | Example | Timing | Controlled by `EnableDynamicAgentLoading`? |
|---|---|---|---|
| Startup loading | `-javaagent:agent.jar`, `-agentlib:agent`, `-agentpath:/path/agent` | At JVM startup | No; this is startup loading |
| Dynamic loading | Attach API, `jcmd`, or compatible tools requesting agent load into a running JVM | After JVM startup | Yes, on HotSpot |

`-XX:-EnableDynamicAgentLoading` only blocks dynamic agent loading. It does not block agents declared upfront using `-javaagent`, `-agentlib`, or `-agentpath`.

This is not a Java Security Manager confirmation prompt or a user dialog box. It is a policy set when launching the JVM. Operating system permissions on the target process and the trustworthiness of the agent JAR must still be controlled separately.

## 2. JEP 451 and behavior in Java 21

JEP 451 was introduced in JDK 21 to prepare for strengthening JVM integrity. When an agent is loaded dynamically into a running JVM, HotSpot prints a warning to standard error. Startup agents do not produce this warning.

Points to understand accurately:

- In JDK 21 HotSpot, dynamic agent loading remains permitted by default.
- `-XX:+EnableDynamicAgentLoading` signals intent to allow dynamic agent loading and suppresses the corresponding warning.
- `-XX:-EnableDynamicAgentLoading` blocks dynamic agent loading and can be used to test whether an application or library depends on that mechanism.
- The JDK 21 warning does not mean dynamic attach has been removed.
- JEP 451 outlines the direction of changing the default in a future JDK release; do not assume that change has already taken effect solely from the warning text.

JDK 27 Java Instrumentation documentation still describes the warning when an agent is loaded into a running JVM and notes the HotSpot option `-XX:+EnableDynamicAgentLoading`. Current HotSpot source code also still declares the flag's default value as `true`. Therefore, when upgrading JDKs, verify the behavior of the exact vendor and release implementation rather than treating future plans in the JEP as already enforced behavior.

## 3. Two HotSpot options to distinguish

### EnableDynamicAgentLoading

This is a narrowly scoped option controlling whether tools may load agents into a running JVM:

```bash
# Allow dynamic agent loading and indicate this is an intentional configuration
java -XX:+EnableDynamicAgentLoading -jar app.jar

# Block dynamic agent loading
java -XX:-EnableDynamicAgentLoading -jar app.jar
```

When this flag is disabled, tools can still use attach capabilities that do not require loading an agent, if permitted by the JVM and platform. However, operations to dynamically load a Java agent or JVM TI agent will be rejected.

### DisableAttachMechanism

This is a broader option that disables the attach mechanism allowing tools to connect to the JVM:

```bash
java -XX:+DisableAttachMechanism -jar app.jar
```

When enabled, tools based on the Attach Mechanism such as `jcmd` cannot attach to that process. This affects many diagnostic and serviceability operations, not just agent loading.

| Option | Purpose | Effect on startup `-javaagent` |
|---|---|---|
| `-XX:-EnableDynamicAgentLoading` | Blocks loading agents after the JVM is running | No effect |
| `-XX:+DisableAttachMechanism` | Disables the tool attach mechanism | No effect |

If you only want to block dynamic agents while still needing `jcmd` to inspect flags, thread dumps, or JVM info, start with `-XX:-EnableDynamicAgentLoading`. Only enable `DisableAttachMechanism` when the environment genuinely needs no attach tools and operational impact has been tested.

## 4. Recommended policies by environment

Do not apply the same dynamic agent policy across all environments. Determine which agents must run, who may load agents, and which operational tools need attach.

| Environment | Recommended policy | Configuration example |
|---|---|---|
| Standard production | Block dynamic loading; required APM agents declared at startup | `-XX:-EnableDynamicAgentLoading -javaagent:/opt/agents/apm.jar` |
| Production with approved diagnostic procedure | Enable only in controlled instances or diagnostic windows | `-XX:+EnableDynamicAgentLoading` |
| Staging/performance testing | Enable if profilers or testing tools genuinely need attach; record tool and usage window | `-XX:+EnableDynamicAgentLoading` |
| Development | Prefer startup agents; enable dynamic loading when IDEs/profilers/test tools require it and developers understand the impact | Configure per IDE run configuration |
| Unit/integration testing | Prefer declaring agents in the test JVM; only enable dynamic loading if a test library does not yet support startup loading | `-javaagent:...` or opt-in flag for that specific test JVM |
| Minimal runtime image with no attach diagnostics needed | May disable Attach Mechanism after confirming `jcmd`/profilers are unneeded | `-XX:+DisableAttachMechanism` |

Example for production needing APM from the first request while disallowing libraries from self-attaching:

```bash
java \
  -XX:-EnableDynamicAgentLoading \
  -javaagent:/opt/agents/apm-agent.jar \
  -jar application.jar
```

Example of a staging instance authorized for profiler attach during testing:

```bash
java \
  -XX:+EnableDynamicAgentLoading \
  -jar application.jar
```

The `+` flag does not load an agent by itself and does not validate the agent JAR. It only allows the dynamic loading path on HotSpot and suppresses the corresponding warning.

## 5. Separate configuration for test JVMs and developer tools

Some testing libraries or bytecode tools may self-attach an agent to the test JVM. Thus, the fact that a production application does not use dynamic attach does not mean the test suite will produce no warnings.

The resolution order should be:

1. Identify which library or plugin requires an agent.
2. Check whether the tool supports loading the agent at startup via `-javaagent`.
3. If so, configure the agent in the exact forked test JVM or run configuration.
4. If moving to startup loading is not yet possible, enable `-XX:+EnableDynamicAgentLoading` only for the necessary test JVM.
5. Do not add the flag across the entire developer machine or production merely to silence a test warning.

Example launching a test JVM with an agent from the start:

```bash
java \
  -javaagent:/opt/test-tools/instrumentation-agent.jar \
  -jar test-runner.jar
```

If the build tool spawns a forked JVM, the JVM argument must be placed in the corresponding fork/test configuration. Setting a flag on the JVM running Maven or the Gradle daemon does not guarantee it is passed to the forked JVM executing tests.

## 6. Managing configuration by deployment

Place JVM options where the process launch is managed so they can be reviewed and audited alongside deployment configurations. Depending on the platform, you can use command lines, service definitions, or environment variables.

Example using `JAVA_TOOL_OPTIONS` in an isolated test environment:

```bash
export JAVA_TOOL_OPTIONS="-XX:+EnableDynamicAgentLoading"
java -jar test-runner.jar
```

PowerShell:

```powershell
$env:JAVA_TOOL_OPTIONS = "-XX:+EnableDynamicAgentLoading"
java -jar test-runner.jar
```

`JAVA_TOOL_OPTIONS` is read by the JVM at initialization, so it can affect multiple JVMs launched from the same environment. Set the variable only within the scope of the required job, container, or service; do not set it at a shared machine level if applications have differing policies.

In containers or Kubernetes, place options in the container's command/args or the exact workload's environment variables. Avoid baking a dynamic agent opt-in flag into a shared base image used by all applications if not every application requires that permission.

Configuration example clearly expressing intent:

```text
production:
  JAVA_TOOL_OPTIONS=-XX:-EnableDynamicAgentLoading

staging-profiler:
  JAVA_TOOL_OPTIONS=-XX:+EnableDynamicAgentLoading

test-job:
  JAVA_TOOL_OPTIONS=-javaagent:/opt/test-tools/agent.jar
```

This is an illustrative configuration layout; exact syntax for declaring variables in Helm, Kubernetes manifests, Docker Compose, or service managers depends on the deployment platform.

## 7. Detecting libraries using dynamic attach

Not every dynamic agent comes from an operator directly invoking `jcmd`. A library inside the application or test framework can self-attach to load an instrumentation agent.

JDK 21 provides the `jdk.instrument.traceUsage` system property to trace usage of the `java.lang.instrument` API:

```bash
java \
  -Djdk.instrument.traceUsage=true \
  -jar application.jar
```

This property can print messages and stack traces where the instrumentation API is used. Enable it temporarily in development/staging to identify the relevant library or code path; output can be verbose, so avoid leaving it enabled indefinitely in production without evaluating log overhead.

Once the self-attaching component is identified:

- Check the library's documentation and version.
- Prefer startup agent mode if the library supports it.
- Disable dynamic instrumentation features if the application does not need them.
- If still needed, document the reason and enable permission only for the corresponding JVM.

Do not use `-XX:+IgnoreUnrecognizedVMOptions` to mask policy errors or invalid flags. An option silently ignored by the JVM can cause the application to run with different permissions than operations intended.

## 8. Verifying the active configuration

### Pre-launch check

`PrintFlagsFinal` shows flag values for the invoked JVM:

```bash
java -XX:+PrintFlagsFinal -version 2>&1 | grep EnableDynamicAgentLoading
```

PowerShell:

```powershell
java -XX:+PrintFlagsFinal -version 2>&1 | Select-String EnableDynamicAgentLoading
```

Check with the exact executable and JDK vendor used in deployment. Values can be overridden by command-line arguments or environment variables.

### Inspecting a running process

If the Attach Mechanism remains enabled, you can inspect the process's command line and VM flags:

```bash
jcmd <pid> VM.command_line
jcmd <pid> VM.flags
```

`VM.command_line` helps inspect launch arguments; `VM.flags` shows current flag values. If `-XX:+DisableAttachMechanism` was used, `jcmd` cannot attach to that process. When auditing is needed in that scenario, record launch configurations in the deployment system or log `RuntimeMXBean.getInputArguments()` from the application.

### Testing the blocking policy

On a separate test JVM, run with:

```bash
java -XX:-EnableDynamicAgentLoading -jar application.jar
```

Then run tests or tools capable of dynamic attach. Any component that genuinely relies on dynamic loading must fail at the agent loading step; this uncovers hidden dependencies before applying the policy to production. Do not run this experiment on a production process serving live traffic.

## 9. Protecting agent JARs and attach permissions at the OS level

JVM flags do not replace operating system access controls. Anyone able to attach to a process can instruct the JVM to load code running inside that process. Therefore:

1. Run services under dedicated OS users; do not share privileged accounts with untrusted users or workloads.
2. Restrict read/write permissions on agent directories; only release pipelines should be allowed to replace agent JARs.
3. Verify release sources, checksums, and artifact signatures during deployment pipelines.
4. Never take an agent path or filename directly from external requests.
5. Restrict access to PIDs/process namespaces and container hosts.
6. Audit which agent is deployed, which version, in which process, and who approved it.
7. Only open dynamic loading for instances that need it and turn it back off when the diagnostic window ends if operational workflows permit.

Do not assume that signing a JAR causes the JVM to automatically verify its signature before loading. Verifying the origin and integrity of an agent must reside in the organization's release and operational processes.

## 10. Distinguishing dynamic loading permission from diagnostic tool access

`-XX:-EnableDynamicAgentLoading` and `-XX:+DisableAttachMechanism` have different impacts. Choosing the wrong flag can eliminate diagnostic capabilities during an incident.

| Scenario | `-XX:-EnableDynamicAgentLoading` | `-XX:+DisableAttachMechanism` |
|---|---|---|
| Loading `-javaagent` at startup | Still permitted | Still permitted |
| Loading an agent via Attach API | Blocked | Cannot attach |
| Using `jcmd` attach to inspect VM flags | Attach mechanism can still work | Blocked |
| Using a profiler requiring a dynamic agent | Fails if dynamic agent load is needed | Cannot attach |
| Environment requiring live diagnostics | Retains many agent-free diagnostic capabilities | Can significantly reduce diagnostic capabilities |

If policy requires that no tools be able to attach at all, `DisableAttachMechanism` may be appropriate. If you only want to prevent agent code from being dynamically loaded while still needing `jcmd`, `-XX:-EnableDynamicAgentLoading` is usually preferred.

## 11. Pre-deployment checklist

1. Inventory startup and dynamic agents used by the application, frameworks, profilers, and test tools.
2. Move permanently needed agents to startup loading if tools support it.
3. Choose environment-specific policies: block dynamic loading in standard production; opt in only in approved environments.
4. Confirm vendor/JDK version and `EnableDynamicAgentLoading` support on the actual runtime.
5. Check all configuration sources: command line, `JAVA_TOOL_OPTIONS`, service definitions, container args, and test JVMs.
6. Use `-Djdk.instrument.traceUsage=true` in test environments to find libraries self-using the Instrumentation API.
7. Run tests with `-XX:-EnableDynamicAgentLoading` to uncover dependencies on dynamic attach.
8. Only use `-XX:+DisableAttachMechanism` after evaluating the impact on `jcmd`, profilers, and operational tools.
9. Verify agent JARs, file permissions, service user, and process access permissions.
10. Document policy, approver, expiration, and revocation procedure for dynamic loading permission.

## Official References

- [Oracle JDK 21 Release Notes — Warning Printed When an Agent Is Loaded into a Running VM](https://www.oracle.com/java/technologies/javase/21-relnote-issues.html)
- [Java SE 21 API — Instrumentation package](https://docs.oracle.com/en/java/javase/21/docs/api/java.instrument/java/lang/instrument/package-summary.html)
- [Java SE 21 API — Attach API VirtualMachine](https://docs.oracle.com/en/java/javase/21/docs/api/jdk.attach/com/sun/tools/attach/VirtualMachine.html)
- [Oracle Java SE 27 API — Instrumentation package](https://docs.oracle.com/en/java/javase/27/docs/api/java.instrument/java/lang/instrument/package-summary.html)
- [OpenJDK JEP 451 — Prepare to Disallow the Dynamic Loading of Agents](https://openjdk.org/jeps/451)
- [OpenJDK HotSpot — EnableDynamicAgentLoading flag](https://github.com/openjdk/jdk/blob/master/src/hotspot/share/runtime/globals.hpp)
