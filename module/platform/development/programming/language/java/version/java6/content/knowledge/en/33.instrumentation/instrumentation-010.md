# Instrumentation — Explicit Agent Configuration Under Modern JDK Policy

## Objectives

A Java agent can observe or alter how the JVM loads and executes classes via **`java.lang.instrument`**; JVM TI agents can operate at the native level. Permission to load an agent requires a clear trust boundary: **who authorized it, where did the agent come from, when was it loaded, and was the target JVM configured to permit that action?**

This topic, **"Explicit Agent Configuration Under Modern JDK Policy"**, belongs to *Instrumentation*. It focuses on **JVM startup configuration, dynamic loading mechanisms, JEP 451 warnings, policy options, and deployment workflows** — not a detailed tutorial on bytecode editing.

After this lesson, you will be able to:
1. Distinguish **startup agents** (`-javaagent`/`-agentlib`) from **dynamic agents** loaded after startup into a running JVM.
2. Explain **integrity by default** and JEP 451: JDK 21 began emitting warnings on dynamic loading; blocking by default is planned for **a future JDK release**, not something to assume has already happened on every JDK 26 build.
3. Distinguish three key HotSpot options: `-XX:+EnableDynamicAgentLoading`, `-XX:-EnableDynamicAgentLoading`, and `-XX:+DisableAttachMechanism`.
4. Understand that enabling/disabling **dynamic agent loading** differs from being able to **attach** to the JVM for other tasks; a JVM may permit attach yet reject `loadAgent`.
5. Understand `Premain-Class` and `Agent-Class` in the JAR manifest, `premain`/`agentmain` entry points, and that `Can-*` flags do not substitute for dynamic loading authorization policy.
6. Place `-javaagent:path/to/agent.jar[=args]` in owner-managed startup commands, Docker/Kubernetes/CI/deployment configs; avoid covert self-attach to bypass deployment decisions.
7. Use `VirtualMachine.loadAgent` from module `jdk.attach` **only when authorized** and when the target process allows attach/agent policy.
8. Recognize warnings, `AgentLoadException`, and `AttachNotSupportedException`; diagnose failures layer by layer instead of disabling all safeguards.
9. Know that `-Djdk.instrument.traceUsage` helps trace `Instrumentation` API calls and `-Djdk.attach.allowAttachSelf` is a separate issue, not a universal authorization switch.
10. Run a **working Java 17+ example**: build an agent JAR, verify startup works while dynamic loading is off, and test four policies against **child JVMs spawned by the program**.
11. Understand differences between **HotSpot** policy, other implementations such as OpenJ9, and the Java SE contract; verify the exact version/vendor before making decisions.
12. Design rollouts, audits, rollbacks, security, and test suites so an instrumentation agent is never loaded unintentionally.

**Special Note:** Apply only currently valid knowledge, following the module's literal note: "Note: Take only knowledge still applicable today, not outdated or legacy knowledge." Grounded in **Java SE/JDK 26 official docs**, JEP 451, and current APIs; do not suggest `Thread.stop`, internal `sun.*` APIs, or OS privilege-bypass tricks. Experiments in this lesson ran on **Windows OpenJDK 24**, compiled with `javac --release 17`; never extrapolate one tested JVM's results to all JDKs/providers.

## 1. Problem: Who authorizes an agent to alter JVM behavior?

Instrumentation can modify the bytecode of loaded classes — even already-loaded ones when runtime conditions allow. An agent can be a valuable observability tool such as a profiler, coverage tracker, or tracer, yet it is also **code executing inside the target application's own process**, with sweeping impact.

There are two primary intake paths:

```text
[A] Startup: owner declares agent before JVM runs application
    Deployment config / command line
         |
         +-- java -javaagent:trusted-agent.jar=options -jar app.jar
         |
         +-- JVM reads Premain-Class -> premain(...)
         |
         +-- app main(...)

[B] Dynamic: JVM already running, tool requests injecting agent
    Serviceability/Attach API tool
         |
         +-- Permitted to connect to target JVM?
         |
         +-- Target JVM allows attach mechanism?
         |
         +-- Target JVM allows dynamic loading of agents?
         |
         +-- Agent JAR has valid Agent-Class, agentmain(...)?
         |
         +-- loadAgent(...) -> target JVM calls agentmain(...)
```

The core principle is that **the JVM/application owner should know and consent before an agent can alter running code**. A startup agent makes that consent explicit in deployment configuration. Dynamic loading remains available for legitimate administrative tooling, yet demands an explicit policy decision given its higher risk.

### 1.1. A startup agent is not "strictly sandboxed"

`-javaagent` also runs powerful code inside the application. Placing it in the startup command makes the process **transparent and controllable**; you still need JAR provenance verification, least privilege, compatibility testing, and auditing. Never treat any agent as safe merely because it was not loaded dynamically.

### 1.2. Agents are unlike ordinary logging libraries

A logging library is invoked by the application through an API. An agent receives `Instrumentation` and can register transformers, alter class-load behavior, or modify module relationships when permitted by the JVM. It should never be slipped in as a hidden dependency without a release process. Especially for agents editing class bytes, failures can occur during startup of the entire application.

## 2. JEP 451: warnings and moving toward integrity-by-default

[JEP 451 — Prepare to Disallow the Dynamic Loading of Agents](https://openjdk.org/jeps/451) introduced a warning whenever a Java/JVM TI agent is **dynamically loaded into a running JVM** starting in JDK 21. The warning prepares the ecosystem to control agent loading explicitly before a future JDK release switches to **disallowing dynamic agent loading by default**.

**Clearly distinguish three tiers of facts:**

| Item | Status / meaning |
| --- | --- |
| Since JDK 21 | Dynamic agent loading can emit a warning when not explicitly opted in |
| Current JDK 26 Java SE/Javadoc | Docs still describe dynamic agent loading, warnings, and HotSpot opt-in option |
| Does JDK 26 block all dynamic agents by default? | **Do not infer** from JEP 451; verify exact runtime/release notes |
| Future intent | Default may shift to disallow, requiring explicit owner opt-in |
| Startup `-javaagent` | **Not** dynamic agent loading; JEP 451 adds no such warning for startup agents |
| Attaching for other tasks | Not necessarily equated with dynamic `loadAgent` |

**Key point:** JEP 451 prepares a change to the **default**, not the complete removal of serviceability tools or the Attach API. JVM owners still have an intentional opt-in path on supporting JVMs. If a future JDK release changes policies, tests/rollouts should surface clear errors with an approved resolution path.

### 2.1. Typical warning output

JVM output under JEP 451 may look like:

```text
WARNING: A Java agent has been loaded dynamically
WARNING: If a serviceability tool is in use, please run with -XX:+EnableDynamicAgentLoading
WARNING: If a serviceability tool is not in use, please run with -Djdk.instrument.traceUsage
WARNING: Dynamic loading of agents will be disallowed by default in a future release
```

This is an **abbreviated illustration**, not exact full output on every runtime. Exact text, paths, and formatting depend on JDK/provider. Do not write unit tests matching the entire warning message verbatim. In the OpenJDK 24 fixture, we search only for the **substring `A Java agent has been loaded dynamically`**, rather than asserting every line identically.

### 2.2. A warning does not mean the load failed

In the JDK 24 fixture, when the target JVM omits both `-XX:+EnableDynamicAgentLoading` and `-XX:-EnableDynamicAgentLoading`:
- External attach succeeds.
- `VirtualMachine.loadAgent` succeeds.
- The target JVM prints the dynamic agent loading warning.
- `agentmain` runs and the application observes the property set by the agent.

Therefore, a **green test that emits a warning** should not be ignored forever; identify which dependency is dynamically attaching and consider moving to a startup agent or explicit policy.

### 2.3. Why is this policy necessary?

If a library can attach inside the same process and instrument the JVM unexpectedly, it violates what operators believed they deployed. Integrity-by-default ensures major changes like loading an agent require **intentional approval from whoever launches the JVM**. For legitimate monitoring and testing tools, switching to `-javaagent` upfront is far easier to explain, review, reproduce, and audit.

## 3. HotSpot policy — meaning of each JVM option

These are **HotSpot-specific implementation options**, not Java language syntax. For OpenJ9 or other JVMs, consult that provider's and version's docs. Never assume every JVM honors every `-XX` flag.

### 3.1. `-XX:+EnableDynamicAgentLoading`: explicit opt-in

```bash
java -XX:+EnableDynamicAgentLoading -jar app.jar
```

Example configuration for **a JVM you operate**, with `app.jar` being the real deployment JAR. It declares that **the JVM owner explicitly permits dynamic loading of agents** under HotSpot policy. Per JDK 21–26 HotSpot implementation notes, this option also **suppresses the JEP 451 warning** for dynamic agent loads.

However, it **does not**:
- Grant OS permissions to attach to another process.
- Re-enable the Attach API if the target used `-XX:+DisableAttachMechanism`.
- Add `Agent-Class` to a JAR lacking that header.
- Guarantee target classes are retransformable/redefinable.
- Authorize arbitrary external tools to administer the app.
- Authenticate the agent JAR source.
- Load an agent by itself — an attach caller still must call `loadAgent`.

Enable only for an approved use case with proper access controls.

### 3.2. `-XX:-EnableDynamicAgentLoading`: deny dynamic `loadAgent`

```bash
java -XX:-EnableDynamicAgentLoading -jar app.jar
```

Use this to **test compatibility with future policy** or harden workloads that do not require live agent injection. On HotSpot, it prevents loading new Java/JVM TI agents into a running JVM.

Easy pitfall: **it does not necessarily block Attach API connections**. A tool may still attach and perform permitted operations, yet calling `loadAgent` is rejected. In the fixture, parent `VirtualMachine.attach` succeeded while `loadAgent` threw **`AgentLoadException`** on OpenJDK 24.

Most importantly: **it does not block startup `-javaagent`**. Our real test ran the exact same JVM with both:

```bash
java -XX:-EnableDynamicAgentLoading \
  -javaagent:policy-agent.jar=mode=startup \
  -cp out PolicyTarget startup
```

The trailing `\` characters are **POSIX shell** syntax; on Windows PowerShell, use a **single command line** or PowerShell continuation syntax. The startup agent still ran `premain` before `main` even with dynamic loading off.

### 3.3. `-XX:+DisableAttachMechanism`: block the attach mechanism

```bash
java -XX:+DisableAttachMechanism -jar app.jar
```

This HotSpot option has a broader effect: **disabling the attach mechanism**. Empirical evidence: `VirtualMachine.attach` from an external process was rejected on OpenJDK 24 with `AttachNotSupportedException`. Without attach, reaching `loadAgent` via that handle is impossible.

**Operational note:** The attach mechanism powers many administrative/serviceability tools; disabling it can prevent **`jcmd`, `jstack`, or attach-based diagnostics** from working as usual. Obtain SRE/ops sign-off and prepare alternative diagnostics if production requires JVM inspection. Never apply this flag reflexively everywhere.

### 3.4. `-Djdk.attach.allowAttachSelf` is not a substitute policy

Some tooling attempts self-attach (a process attaching to **its own PID**). HotSpot has property `jdk.attach.allowAttachSelf` governing self-attach; however:
- It **does not** substitute for `-XX:+EnableDynamicAgentLoading` on a target.
- It **does not** override `-XX:+DisableAttachMechanism`.
- It **does not** grant OS/security rights or supply `Agent-Class`.
- It **does not** make an untrusted tool authorized.
- Its usage and default vary by implementation and version.

Do not recommend enabling self-attach merely to silence JEP 451 warnings. If building an application where the owner wants startup instrumentation, pass `-javaagent` explicitly.

### 3.5. `-Djdk.instrument.traceUsage` is diagnostics, not opt-in

```bash
java -Djdk.instrument.traceUsage -jar app.jar
```

This property traces `Instrumentation` API usages (per implementation/JEP 451) to help identify where instrumentation originates. It **does not** alter agent-loading policy. When enabled, output can be verbose and reveal stack/implementation details; use only in authorized environments and turn off afterward. Do not mistake `traceUsage` for protection when a dependency quietly loads an agent.

## 4. Policy matrix: attach and `loadAgent` are not the same operation

| Target JVM config | `VirtualMachine.attach` (JDK 24 fixture) | `loadAgent` | JEP 451 warning | `-javaagent` startup |
| --- | --- | --- | --- | --- |
| `-XX:+EnableDynamicAgentLoading` | Succeeds | Succeeds | No warning | Allowed |
| `-XX:-EnableDynamicAgentLoading` | Succeeds | **Denied** | No load-warning (agent not loaded) | **Allowed** |
| No dynamic flag on tested JDK 24 | Succeeds | Succeeds | **Warning printed** | Allowed |
| `-XX:+DisableAttachMechanism` | **Attach denied** | Never reached | No load-warning | Separate mechanism |
| Other JVM/vendor | Implementation-dependent | Policy-dependent | Version-dependent | Check runtime docs |

**Important scope note:** This table reflects **empirical results on OpenJDK 24 Windows**, not a claim about defaults across every JDK 26 build/vendor. In 2026, Oracle Java SE 26 Javadoc and JEP 451 still emphasize owner opt-in and warnings, so this guide avoids falsely claiming "JDK 26 always blocks attach".

### 4.1. Three independent check layers

```text
Attach tool executable present?
        |
        v
Attach provider + OS/container/user allow connection?
        |                  \
        | NO                -> Attach fails (e.g. AttachNotSupportedException)
        v
Target policy allows DYNAMIC AGENT LOADING?
        |                  \
        | NO                -> loadAgent fails (e.g. AgentLoadException)
        v
Agent JAR valid and has Agent-Class?
        |                  \
        | NO                -> Agent load / initialization fails
        v
agentmain(...) runs; verify result and observability
```

Failures at different layers do not share a single "fix-everything" flag. Never try to fix a missing `Agent-Class` by enabling `EnableDynamicAgentLoading`; never fix missing attach permissions by editing a manifest.

### 4.2. Agent capabilities are a fourth policy dimension

Even when `agentmain` runs, `Instrumentation.isRetransformClassesSupported()` may be `false` if the manifest lacks `Can-Retransform-Classes` or the JVM does not support it. Our test deliberately uses an agent requesting no `Can-*` flags, so **`retransform=false`** at startup.

| Mechanism | What it controls |
| --- | --- |
| `-XX:+/-EnableDynamicAgentLoading` | Whether the target JVM permits loading agents after startup |
| `-XX:+DisableAttachMechanism` | Whether external tools can attach to the target JVM |
| `Agent-Class` in manifest | Which agent class runs on dynamic load |
| `Premain-Class` in manifest | Which agent class runs on startup `-javaagent` |
| `Can-Retransform-Classes` | Agent **requests** retransformation capability |
| `Instrumentation.isRetransformClassesSupported()` | Whether runtime actually grants that capability to the agent |
| `Instrumentation.isModifiableClass(clazz)` | Whether a specific class can be modified under VM rules |
| OS/file/network/container permissions | Who may connect, read JARs, and launch JVMs |

Never collapse these layers into one boolean `agentEnabled`.

## 5. Manifest and entry points: explicit declaration on the artifact

The JVM reads `META-INF/MANIFEST.MF` from a Java agent JAR. For our test:

```text
Manifest-Version: 1.0
Premain-Class: AgentPolicyDemo
Agent-Class: AgentPolicyDemo

```

`Premain-Class` is used at startup with `-javaagent`, invoking `premain`. `Agent-Class` is used if the target loads the agent after startup, invoking `agentmain`. A JAR can declare **both**, yet each launch path **selects only its corresponding callback**.

### 5.1. Valid callbacks

```java
public static void premain(String agentArgs, Instrumentation instrumentation)
public static void agentmain(String agentArgs, Instrumentation instrumentation)
```

These two lines are **illustrative signatures**, not methods with bodies. The package specification also allows an overload without `Instrumentation`, though to use the API you choose the two-parameter version. Agent options arrive as **a single `String`**, not a pre-parsed Map.

If startup `Premain-Class` is absent or throws a fatal error, the JVM can abort before application `main`. For dynamic agents, errors report back to the attach caller and must not be treated as success merely because the target process kept running.

### 5.2. Request no unnecessary permissions

This lesson's agent only logs the callback and sets a system property. It **does not need**:
- `Can-Redefine-Classes`
- `Can-Retransform-Classes`
- `Can-Set-Native-Method-Prefix`

Omitted `Can-*` attributes default to `false`, directly practicing least privilege. If an instrumentation agent later needs to modify bytecode, grant the exact needed flag and inspect `Instrumentation` at runtime; dynamic loading opt-in never automatically grants `Can-*` flags.

### 5.3. Startup agent JAR as an observability dependency

A monitoring/profiling agent needs a version compatible with the JDK, application, and runtime. For startup:

```bash
java -javaagent:/opt/agents/trusted-telemetry.jar=env=prod -jar service.jar
```

That path is an **illustrative deployment path**, not this lesson's agent JAR filename. Use only owner- and security-reviewed agents. Quote paths containing spaces per shell/launcher rules; avoid placing secrets in `=options`.

## 6. Real runnable Java 17+ example — agent reporting its entry point

### 6.1. Create three files in a fresh test directory

```text
agent-policy-demo/
  AgentPolicyDemo.java
  AgentPolicyHarness.java
  agent.mf
  out/                 (generated)
  policy-agent.jar     (generated)
```

All files sit in a **test directory**, touching no application module/repo. The code ran on **Windows OpenJDK 24** compiled with `javac --release 17`. It uses no ASM/Byte Buddy/JNI and modifies no bytecode.

### 6.2. `AgentPolicyDemo.java` — one agent with both `premain` and `agentmain`

```java
import java.lang.instrument.Instrumentation;

public final class AgentPolicyDemo {
    private static void run(String entry, String args,
                            Instrumentation instrumentation) {
        if (instrumentation == null)
            throw new AssertionError("missing Instrumentation");

        System.setProperty("demo.policy.agent", entry);
        System.out.println("agent.entry=" + entry);
        System.out.println("agent.args=" + args);
        System.out.println("agent.retransform=" +
                instrumentation.isRetransformClassesSupported());
    }

    public static void premain(String args, Instrumentation instrumentation) {
        run("premain", args, instrumentation);
    }

    public static void agentmain(String args, Instrumentation instrumentation) {
        run("agentmain", args, instrumentation);
    }
}
```

This is a **complete source file**. The agent only:
- Confirms the JVM passed `Instrumentation`.
- Sets system property `demo.policy.agent` inside **the JVM where the callback runs** so the target app can observe it.
- Prints entry/callback, options, and runtime retransform capability.
- Registers no transformers, edits no bytecode, and requests no elevated permissions.
- Prints no passwords or sensitive info.

**`System.setProperty(...)` is strictly a test signal.** A production agent should not communicate via arbitrary global properties that could collide with the application.

### 6.3. `agent.mf`

```text
Manifest-Version: 1.0
Premain-Class: AgentPolicyDemo
Agent-Class: AgentPolicyDemo

```

Includes a **trailing blank line ending the main section**. `Can-Retransform-Classes` is omitted since the agent performs no retransformation. `Agent-Class` is present to test authorized dynamic loading in the child JVM.

### 6.4. Java 17+ build commands

```bash
mkdir out
javac --release 17 --add-modules jdk.attach -d out AgentPolicyDemo.java AgentPolicyHarness.java
jar --create --file policy-agent.jar --manifest agent.mf -C out AgentPolicyDemo.class
jar --list --file policy-agent.jar
```

`AgentPolicyHarness.java` is in Section 7 and must be saved before compiling. To test startup alone first, you can compile `AgentPolicyDemo.java` and `PolicyTarget` separately.

`--release 17` checks source compatibility with Java 17. `jdk.attach` is a **JDK-specific module**, not guaranteed in every trimmed runtime image. For named modules, add `requires jdk.attach` in the controller module and `requires java.instrument` in the agent module; this classpath example **needs no `module-info.java`**.

`jar --create --manifest` embeds the manifest inside the actual artifact; the JVM does not read the external `agent.mf` at runtime. `jar --list` should list `META-INF/MANIFEST.MF` and `AgentPolicyDemo.class`.

### 6.5. Baseline check: agent not enabled

```bash
java -cp out PolicyTarget startup
```

Exact stdout observed:

```text
target.agent=none
```

No agent callback ran; the property is unset.

### 6.6. Startup agent still works when dynamic loading is disabled

```bash
java -XX:-EnableDynamicAgentLoading -javaagent:policy-agent.jar=mode=startup -cp out PolicyTarget startup
```

Exact stdout on OpenJDK 24:

```text
agent.entry=premain
agent.args=mode=startup
agent.retransform=false
target.agent=premain
```

This is one of the lesson's key verifications: **denying dynamic `loadAgent` does not deny startup agents**. Startup `premain` ran before `PolicyTarget.main`, and the app observed the property set by the agent. No `Can-*` flags are needed for the agent to be invoked.

### 6.7. Why spawn child JVMs instead of self-attaching?

Testing policies by attaching to an owned, isolated process:
- Gives each test case its **own JVM startup flags**.
- Avoids needing self-attach enabled on the parent test process.
- Keeps business JVMs untouched.
- Makes JVM stderr warnings and app output easy to capture.
- Simplifies subprocess cleanup even on failure.
- Isolates every layer: external attach, dynamic agent load, callback, process shutdown.

Even so, this is a **capability and policy test suite**, not a technique for accessing other people's JVMs. The test harness attaches solely to child processes it launched and whose PIDs it owns.

## 7. Complete policy test harness `AgentPolicyHarness.java`

### 7.1. Scenarios executed

| Scenario label | Child JVM flag | Expected attach | Expected `loadAgent` | Expected warning |
| --- | --- | --- | --- | --- |
| `explicitOptIn` | `-XX:+EnableDynamicAgentLoading` | Yes | Yes | No |
| `explicitOptOut` | `-XX:-EnableDynamicAgentLoading` | Yes | **No** | No |
| `jdk24Default` | No dynamic policy flag passed | Yes on JDK 24 | Yes on JDK 24 | **Yes** |
| `attachMechanismOff` | `-XX:+DisableAttachMechanism` | **No** | No | No |

Each child JVM:
- Runs `PolicyTarget` with `wait` and two signal file paths inside the test folder.
- Creates `ready-<label>.txt` when ready.
- Parent waits until ready before calling `VirtualMachine.attach(child.pid())`.
- Parent writes `release-<label>.txt` so the child exits cleanly.
- Uses timeouts on `Process.waitFor`.
- Calls `destroyForcibly` in `finally` if still alive and cleans up signal files, leaving no stray JVMs.

**Never enumerate all machine PIDs or select an external process outside the test.**

### 7.2. Complete `AgentPolicyHarness.java` source

```java
import com.sun.tools.attach.VirtualMachine;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;

public final class AgentPolicyHarness {
    private static int passed = 0;

    private static void check(String name, boolean ok) {
        if (!ok) throw new AssertionError(name);
        passed++;
        System.out.println(name + "=true");
    }

    private static boolean await(Path ready) throws Exception {
        long deadline =
                System.nanoTime() + TimeUnit.SECONDS.toNanos(10);
        while (!Files.exists(ready)) {
            if (System.nanoTime() > deadline) return false;
            Thread.sleep(20);
        }
        return true;
    }

    private static String test(String label, String flag, String jar,
                               boolean shouldLoad, boolean expectedWarning,
                               boolean allowAttach) throws Exception {
        Path ready = Path.of("ready-" + label + ".txt");
        Path release = Path.of("release-" + label + ".txt");
        Files.deleteIfExists(ready);
        Files.deleteIfExists(release);

        Path java = Path.of(
                System.getProperty("java.home"), "bin", "java");
        List<String> command = new ArrayList<>();
        command.add(java.toString());
        if (flag != null) command.add(flag);
        command.add("-cp");
        command.add(System.getProperty("java.class.path"));
        command.add("PolicyTarget");
        command.add("wait");
        command.add(ready.toString());
        command.add(release.toString());

        Process child = new ProcessBuilder(command)
                .redirectErrorStream(true)
                .start();
        String result;

        try {
            check(label + ".ownedChild",
                    child.pid() != ProcessHandle.current().pid());
            check(label + ".childReady", await(ready));

            boolean attached = false;
            boolean loaded = false;
            String failure = "";
            try {
                VirtualMachine vm = VirtualMachine.attach(
                        Long.toString(child.pid()));
                attached = true;
                try {
                    vm.loadAgent(
                            Path.of(jar).toAbsolutePath().toString(),
                            "mode=" + label);
                    loaded = true;
                } finally {
                    vm.detach();
                }
            } catch (Exception expected) {
                failure = expected.getClass().getSimpleName();
            }

            check(label + ".attachAllowed",
                    attached == allowAttach);
            check(label + ".loadExpected",
                    loaded == shouldLoad);
            if (!shouldLoad) {
                check(label + ".deniedHasFailure",
                        !failure.isBlank());
            }

            Files.writeString(release, "done",
                    StandardCharsets.UTF_8);
            check(label + ".childExited",
                    child.waitFor(12, TimeUnit.SECONDS));
            check(label + ".childExitZero",
                    child.exitValue() == 0);

            result = new String(
                    child.getInputStream().readAllBytes(),
                    StandardCharsets.UTF_8)
                    .replace("\r\n", "\n");

            check(label + ".agentObservation",
                    result.contains("target.agent=" +
                            (shouldLoad ? "agentmain" : "none")
                            + "\n"));
            check(label + ".warningExpected",
                    result.contains(
                            "A Java agent has been loaded dynamically")
                            == expectedWarning);

            if (shouldLoad) {
                check(label + ".agentCallback",
                        result.contains(
                                "agent.entry=agentmain\n"));
                check(label + ".argsPassed",
                        result.contains(
                                "agent.args=mode=" + label + "\n"));
            } else {
                check(label + ".noAgentCallback",
                        !result.contains(
                                "agent.entry=agentmain\n"));
            }

            System.out.println("scenario." + label + ".failure=" +
                    (failure.isBlank() ? "none" : failure));
            System.out.println("scenario." + label + ".warning=" +
                    expectedWarning);
        } finally {
            child.destroyForcibly();
            child.waitFor(5, TimeUnit.SECONDS);
            Files.deleteIfExists(ready);
            Files.deleteIfExists(release);
        }
        return result;
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1)
            throw new IllegalArgumentException("agent jar");
        test("explicitOptIn",
                "-XX:+EnableDynamicAgentLoading",
                args[0], true, false, true);
        test("explicitOptOut",
                "-XX:-EnableDynamicAgentLoading",
                args[0], false, false, true);
        test("jdk24Default",
                null,
                args[0], true, true, true);
        test("attachMechanismOff",
                "-XX:+DisableAttachMechanism",
                args[0], false, false, false);
        System.out.println("checksPassed=" + passed);
    }
}

class PolicyTarget {
    public static void main(String[] args) throws Exception {
        if (args.length == 1 && args[0].equals("startup")) {
            System.out.println("target.agent=" +
                    System.getProperty(
                            "demo.policy.agent", "none"));
            return;
        }
        if (args.length != 3 || !args[0].equals("wait"))
            throw new IllegalArgumentException(
                    "wait readyFile releaseFile");

        Path ready = Path.of(args[1]);
        Path release = Path.of(args[2]);
        Files.writeString(
                ready, "ready", StandardCharsets.UTF_8);
        long deadline =
                System.nanoTime() + TimeUnit.SECONDS.toNanos(20);
        while (!Files.exists(release)) {
            if (System.nanoTime() > deadline)
                throw new AssertionError("test timeout");
            Thread.sleep(25);
        }
        System.out.println("target.agent=" +
                System.getProperty(
                        "demo.policy.agent", "none"));
    }
}
```

The entire source compiles with Java 17. `PolicyTarget` is a **package-private top-level class** placed in `AgentPolicyHarness.java` for build convenience. `ProcessBuilder` takes an argument list rather than joining a shell string, avoiding quoting issues with paths containing spaces.

**Fixture limits:** The test targets HotSpot/OpenJDK on Windows JDK 24. Switching to OpenJ9, a future JDK, or a firewall/container/OS-restricted attach environment can alter expected booleans so tests legitimately fail. Never "fix" a test by enabling unwanted privileges in production. Update expectations when switching runtimes based on release docs and security policy.

### 7.3. Compile, build JAR, run baseline and matrix

Once `AgentPolicyDemo.java`, `AgentPolicyHarness.java`, and `agent.mf` are saved:

```bash
mkdir out
javac --release 17 --add-modules jdk.attach -d out \
  AgentPolicyDemo.java AgentPolicyHarness.java

jar --create --file policy-agent.jar \
  --manifest agent.mf -C out AgentPolicyDemo.class

java -cp out PolicyTarget startup

java -XX:-EnableDynamicAgentLoading \
  -javaagent:policy-agent.jar=mode=startup \
  -cp out PolicyTarget startup

java --add-modules jdk.attach \
  -cp out AgentPolicyHarness policy-agent.jar
```

Trailing `\` line continuations follow POSIX syntax. On Windows PowerShell 5.1, put each command on **one line** without pasting `\`. QA ran the entire suite on Java 24 in Windows PowerShell using equivalent single-line commands.

**When running inside a workspace with real data**, do not reuse existing signal-file paths; the harness deletes `ready-*.txt`/`release-*.txt` in the working directory. Always run inside a **fresh, isolated test folder** containing no valuable files with matching names. That is why QA used a random directory under `TEMP` and cleaned it up afterward.

### 7.4. Actual stdout of 40 checks on OpenJDK 24

```text
explicitOptIn.ownedChild=true
explicitOptIn.childReady=true
explicitOptIn.attachAllowed=true
explicitOptIn.loadExpected=true
explicitOptIn.childExited=true
explicitOptIn.childExitZero=true
explicitOptIn.agentObservation=true
explicitOptIn.warningExpected=true
explicitOptIn.agentCallback=true
explicitOptIn.argsPassed=true
scenario.explicitOptIn.failure=none
scenario.explicitOptIn.warning=false
explicitOptOut.ownedChild=true
explicitOptOut.childReady=true
explicitOptOut.attachAllowed=true
explicitOptOut.loadExpected=true
explicitOptOut.deniedHasFailure=true
explicitOptOut.childExited=true
explicitOptOut.childExitZero=true
explicitOptOut.agentObservation=true
explicitOptOut.warningExpected=true
explicitOptOut.noAgentCallback=true
scenario.explicitOptOut.failure=AgentLoadException
scenario.explicitOptOut.warning=false
jdk24Default.ownedChild=true
jdk24Default.childReady=true
jdk24Default.attachAllowed=true
jdk24Default.loadExpected=true
jdk24Default.childExited=true
jdk24Default.childExitZero=true
jdk24Default.agentObservation=true
jdk24Default.warningExpected=true
jdk24Default.agentCallback=true
jdk24Default.argsPassed=true
scenario.jdk24Default.failure=none
scenario.jdk24Default.warning=true
attachMechanismOff.ownedChild=true
attachMechanismOff.childReady=true
attachMechanismOff.attachAllowed=true
attachMechanismOff.loadExpected=true
attachMechanismOff.deniedHasFailure=true
attachMechanismOff.childExited=true
attachMechanismOff.childExitZero=true
attachMechanismOff.agentObservation=true
attachMechanismOff.warningExpected=true
attachMechanismOff.noAgentCallback=true
scenario.attachMechanismOff.failure=AttachNotSupportedException
scenario.attachMechanismOff.warning=false
checksPassed=40
```

Lines like `*.attachAllowed=true` or `*.loadExpected=true` are **assertion outcomes** matching expectations, not the raw `attached` or `loaded` variables! For example, in `explicitOptOut`, `explicitOptOut.loadExpected=true` means the assertion `loaded == shouldLoad` PASSED with **`shouldLoad=false`**. Never misread it as "`loadAgent` succeeded" in the opt-out scenario.

**40/40 assertions PASS** — not a count of JDK scenarios. The script ran on OpenJDK 24 and exited with code 0. Four child JVMs were launched and cleaned up under test permissions. Exception class names `AgentLoadException` and `AttachNotSupportedException` reflect observations on this implementation; **not** every JVM is guaranteed to throw the exact same exception class under every policy.

### 7.5. What does each result tell us?

| Scenario | Output key | Interpretation |
| --- | --- | --- |
| `explicitOptIn` | `scenario.explicitOptIn.failure=none` | Attach + `loadAgent` succeeded |
| `explicitOptIn` | `scenario.explicitOptIn.warning=false` | Explicit opt-in suppresses JEP 451 warning |
| `explicitOptOut` | `scenario.explicitOptOut.failure=AgentLoadException` | Attach succeeded, yet JVM rejected `loadAgent` |
| `explicitOptOut` | `scenario.explicitOptOut.warning=false` | Agent not loaded, so no "agent loaded" warning |
| `jdk24Default` | `scenario.jdk24Default.failure=none` | JDK 24 default permits `loadAgent` |
| `jdk24Default` | `scenario.jdk24Default.warning=true` | JDK 24 default emits JEP 451 warning |
| `attachMechanismOff` | `scenario.attachMechanismOff.failure=AttachNotSupportedException` | Attach mechanism disabled; never reaches `loadAgent` |
| `all cases` | `*.agentObservation=true` | Target JVM confirms `agentmain` did/did not run as expected |
| `all cases` | `*.childExitZero=true` | Target JVM exited cleanly |
| `all cases` | `checksPassed=40` | All 40 assertion checks succeeded |

This is scoped evidence of **one runtime's policies**. On another JDK 26 build, do not force identical results to JDK 24; check target release notes and supported JVM flags.

## 8. Deploying agents in operational environments

### 8.1. Startup options must precede the application target

Do not place `-javaagent` inside **application arguments after the main class or JAR** expecting the JVM to parse it:

```bash
# WRONG: after the app target, this is just an application argument
java -jar service.jar -javaagent:trusted-agent.jar

# RIGHT: pass the option to the JVM before -jar
java -javaagent:trusted-agent.jar -jar service.jar
```

`service.jar` and `trusted-agent.jar` are **illustrative names requiring real files**. The agent JAR must have a valid `Premain-Class`. `-javaagent` is parsed as a JVM option, so argument position matters.

### 8.2. Docker

For an image/app you own with an approved agent JAR copied into the image:

```dockerfile
FROM eclipse-temurin:25-jre
WORKDIR /app
COPY service.jar /app/service.jar
COPY approved-agent.jar /opt/agents/approved-agent.jar
ENTRYPOINT ["java","-XX:-EnableDynamicAgentLoading","-javaagent:/opt/agents/approved-agent.jar","-jar","/app/service.jar"]
```

This is an **illustrative Dockerfile snippet**, not QA-tested via a container build here. `FROM` uses a tag that can move in registries; in real deployments pin digests, scan vulnerabilities, and verify signatures on both image and agent. Use only artifacts you control and never inject agents casually into production services.

The intent is clear: **disable dynamic loading** while **allowing the approved startup agent**. The two choices do not conflict. If an app needs authorized live attach, policy differs and must be decided by the owner.

### 8.3. Kubernetes

In ops-managed container specs, JVM flags belong in `command`/`args` or an approved injection mechanism. Conceptual example:

```yaml
containers:
  - name: service
    image: registry.example/internal/service:approved
    command: ["java"]
    args:
      - "-XX:-EnableDynamicAgentLoading"
      - "-javaagent:/opt/agents/approved-agent.jar"
      - "-jar"
      - "/app/service.jar"
```

This is a **snippet**, not a complete runnable Deployment YAML. It assumes the image already contains the JARs at those paths. Never assume an environment variable like `JAVA_TOOL_OPTIONS` is hidden; command lines and JVM logs can expose flags and agent options. Pass secret agent configs via approved secret mechanisms rather than directly in process arguments.

### 8.4. CI and unit/integration tests

Mocking, profiling, or code-coverage frameworks may use instrumentation under the hood. When JDK 21+ emits a dynamic load warning:
1. Identify the exact dependency/agent; check logs and `-Djdk.instrument.traceUsage` if allowed.
2. Check whether the library/testing tool version already supports explicit startup `-javaagent`.
3. Pass `-javaagent` to the forked test JVM configuration where genuinely needed rather than letting a library self-attach covertly.
4. Run the test suite under `-XX:-EnableDynamicAgentLoading` to uncover hidden dependencies.
5. Never blindly add `-XX:+EnableDynamicAgentLoading` just to "make warnings disappear" without evaluating purpose and trust.
6. Maintain a JDK test matrix (e.g., supported LTS + upcoming target JDK) recording exact runtimes and vendors.

If your test runner forks JVMs, configure options on the **forked test JVM**, not necessarily the orchestrating Maven/Gradle daemon. Inspect the process tree/actual Java command so you do not configure the wrong JVM.

### 8.5. APM/observability agent rollout

An APM agent can inject tracing into network clients or database drivers. Before rollout:
- Verify artifact integrity (checksum/signature/release provenance).
- Review JDK/GC/library version compatibility and startup-time overhead.
- Configure `-javaagent` explicitly under process-owner control.
- Add `Can-*` capabilities only if actually required by the agent vendor.
- Test stack traces, latency, exceptions, and collected telemetry.
- Audit which payloads might contain secrets/PII.
- Preserve a rollback path: removing the startup JAR/flag via a deployment revision.
- Never hide agent injection as an undocumented config "side effect".

## 9. Do not mix up `Agent-Class`, `Launcher-Agent-Class`, and JVM policy

There are three current ways to launch a Java agent:

| Mechanism | Manifest attribute | Callback | Depends on `EnableDynamicAgentLoading`? |
| --- | --- | --- | --- |
| `java -javaagent:agent.jar ...` | `Premain-Class` | `premain` before app `main` | **No**, because it is startup |
| `VirtualMachine.loadAgent(agent.jar)` on running JVM | `Agent-Class` | `agentmain` after startup | **Yes**, under HotSpot target policy |
| `java -jar app-with-agent.jar` | `Launcher-Agent-Class`, plus `Main-Class` | `agentmain` before app `main` | **Startup bundled** mechanism, not external dynamic attach |

**Even though the callback is `agentmain`**, the bundled launcher is not dynamic attach: `Launcher-Agent-Class` is invoked by the launcher at startup. The timing and launch mechanism govern the JEP 451 policy path.

### 9.1. An agent JAR's capabilities cannot be inferred from its filename

A file named `observability.jar` might contain `Premain-Class`, `Agent-Class`, or both. If `-javaagent` reports missing `Premain-Class`, rebuild or select the right artifact rather than toggling `EnableDynamicAgentLoading`. If `loadAgent` reports missing `Agent-Class`, passing `-javaagent` to a running JVM will not help — JVM startup options are chosen at launch.

### 9.2. Java agents and native JVM TI agents

JEP 451 warns on both **Java** and **JVM TI** agents loaded dynamically. A JVM TI agent can use `-agentlib`/`-agentpath` at startup or provider-supported native load operations. Never treat `-javaagent` as the sole form of agent, or assume dynamic policy flags apply only to Java bytecode JARs. The Java examples in this lesson test a **Java agent JAR**, not native libraries/JNI; do not extrapolate output onto native agents.

## 10. Scope of serviceability tools

### 10.1. The Attach API is broader than `loadAgent`

Module `jdk.attach` provides `com.sun.tools.attach.VirtualMachine`. Beyond `loadAgent`, a VM implementation may support reading system properties, starting management agents, or other serviceability tasks. Thus:

`-XX:-EnableDynamicAgentLoading` **is not equivalent to** `-XX:+DisableAttachMechanism`.

In the opt-out fixture, the harness itself:
- Connected to the child (`VirtualMachine.attach` did not throw).
- Was denied `vm.loadAgent(...)`.
- Called `vm.detach()` after failure in `finally`.

That distinction is critical when reading error logs. A tool logging `"Attached to JVM"` does not mean agent code ran.

### 10.2. Disabling attach impacts other operational tools

Using `-XX:+DisableAttachMechanism` can prevent commands like `jcmd <pid> ...` or `jstack <pid>` from working because they rely on the Attach mechanism. Never enable this flag when applications need on-demand heap/thread dumps or diagnostics without an approved alternative in place — such as pre-configured JFR, JVM logs, access-controlled monitoring endpoints, or startup diagnostics depending on requirements and JVM vendor.

### 10.3. Remote JMX is not dynamic agent loading

A remote JMX connection and a Java agent are distinct concepts. JMX has its own authentication, network, and TLS policies, whereas an Instrumentation agent runs code **inside the target JVM**. Never treat JMX access as permission to call `loadAgent`, and never use the Attach API to spin up unauthenticated remote JMX.

## 11. Modern JDK policies: avoiding dependence on defaults

### 11.1. Test both "explicitly allowed" and "explicitly denied"

A practical CI check suite:
- **Opt-in scenario:** target JVM runs `-XX:+EnableDynamicAgentLoading`, attach tool is authorized, approved Java agent loads cleanly.
- **Opt-out scenario:** target JVM runs `-XX:-EnableDynamicAgentLoading`, tool attaches yet `loadAgent` is rejected.
- **Startup scenario:** target JVM runs `-XX:-EnableDynamicAgentLoading` with `-javaagent`; `premain` still succeeds.
- **Attach-off scenario:** target uses `-XX:+DisableAttachMechanism`; external attach is rejected.

**Do not depend on defaults**, because defaults are precisely what can change across releases. The fixture includes `jdk24Default` solely to illustrate JDK 24 behavior, while deployment decisions should rely on explicit flags.

### 11.2. Distinguishing the Java SE contract from HotSpot implementation notes

The Java SE `java.lang.instrument` specification defines callback and manifest semantics. It allows implementations to either provide or omit late agent loading into running JVMs. HotSpot provides `-XX:+EnableDynamicAgentLoading` as an implementation-specific flag to opt in and suppress warnings. OpenJ9 documents a similarly named flag, yet defaults and provider behaviors must be checked per exact version. Never treat `-XX` options as Java SE standards.

### 11.3. JDK 24 default is an observation, not a permanent rule

On tested OpenJDK 24 Windows, omitting `EnableDynamicAgentLoading` still allowed dynamic loading **with a warning**. Oracle JDK 26 package docs still describe warnings and opt-in. Yet if a future JDK changes the default, that does not invalidate this lesson — we explicitly separate version-specific runtime defaults from the future-proof principle: **explicit owner decision**.

### 11.4. Maintain an agent configuration inventory

Before upgrading a JDK:
1. List all approved startup agent flags in deployment manifests.
2. Identify tools capable of post-startup attach (profilers, test mocks, on-demand instrumentation).
3. Audit for libraries performing covert self-attach.
4. Document each target JVM's policy allowing or denying dynamic loading.
5. Record runtime build/vendor/JDK module requirements, not just major version.
6. Build a test matrix covering startup, opt-in, opt-out, and attach-off.
7. Establish change approval, artifact provenance, migration, and rollback steps.

## 12. Real-world errors and reading them accurately

| Symptom | Cause layer | Handling |
| --- | --- | --- |
| `WARNING: A Java agent has been loaded dynamically` | JEP 451 default warning | Identify agent + owner; move to startup or approved opt-in |
| `AgentLoadException` under `-XX:-EnableDynamicAgentLoading` | JVM denied dynamic agent loading | Do not bypass policy; owner decides whether opt-in is warranted |
| `AttachNotSupportedException` under `-XX:+DisableAttachMechanism` | Mechanism disabled prior to `loadAgent` | Review target JVM config and operational requirements |
| Attach succeeds yet app unchanged | `loadAgent` failed or agent callback never ran | Inspect event/callback logs + target state, not just "attached" |
| `-javaagent` runs despite dynamic off | Not an error | Startup agents follow a separate mechanism |
| Agent JAR missing `Premain-Class` | Wrong manifest for startup | Use an artifact with a valid `Premain-Class` |
| Agent JAR missing `Agent-Class` | Wrong manifest for dynamic path | Use authorized dynamic load only with valid `Agent-Class` |
| Agent class not found | Packaging/classloader issue | `jar --list`, binary names, dependencies |
| `agentmain` throws exception | Initialization error inside target | Trace failure, roll back; do not equate running process with success |
| Agent registers transformer yet cannot retransform | `Can-Retransform-Classes` absent, VM unsupported, or class unmodifiable | Probe capability and per-class restrictions |
| `java.lang.instrument` missing from runtime image | Missing `java.instrument` module | Check `jlink` image/module graph |
| `com.sun.tools.attach` not found | Missing `jdk.attach` or JRE-like image | Use a JDK containing the module or drop attach dependency from app |
| Self-attach rejected | HotSpot self-attach policy differs from external attach | Prefer startup; never assume self-attach is allowed |
| App works yet tests emit dynamic warning | Test dependency attaching dynamically | Identify framework; configure forked JVM explicitly |
| Warning disappears after adding `+` flag | Warning suppressed by opt-in | **Does not mean artifact passed security review** |
| `jcmd` cannot connect to JVM | Attach mechanism may be disabled | Check JVM flags and OS/container permissions |
| `-XX` flag errors on another JVM vendor | Implementation-specific flag | Check provider docs and supported versions |
| CLI test differs from CI | Different target JVM/options | Print sanitized JVM startup config and Java version |
| Exception class name differs from JDK 24 | Different provider/version | Assert error *category*, not exact full messages |
| Thread/process leaked after attach test | Child not cleaned up | Timeouts, `destroyForcibly`/`waitFor`, `finally`, temp-dir cleanup |

### 12.1. Never "fix" a security warning by adding permissive flags blindly

For example, seeing a warning and adding both:

```text
-XX:+EnableDynamicAgentLoading
-Djdk.attach.allowAttachSelf=true
```

to every JVM without evaluation is **not** a safe default configuration. If you just need a coverage or tracing agent, moving to a managed `-javaagent` solves the root cause. If an authorized on-demand profiler is genuinely needed, the JVM owner must approve the opt-in and specific access privileges.

### 12.2. Symptom: "app fails to start with the agent"

When `premain` fails, JVM startup can abort. Check artifact version/signature, classpath, module graph, agent options, and JDK compatibility. `-XX:+EnableDynamicAgentLoading` cannot fix a `premain` startup failure. Roll back by removing the agent startup flag through your release process; never let the service silently swallow exceptions if telemetry/agent presence is mandatory.

### 12.3. Never treat stderr output as the sole proof

Some providers suppress warnings on opt-in, while the absence of a warning **never proves no agent was loaded**. Better evidence comes from audited deployment configs, manifest inventories, controlled startup logs, agent health metrics, and instrumentation probes. Conversely, a JEP 451 warning only signals a dynamic load path, not by itself that an agent is malicious.

## 13. Role-based safe configuration workflow

### 13.1. Developer

- Define the agent use case: tracing, profiling, mocking, coverage, performance diagnostics.
- Pick the right startup/dynamic mechanism and artifact.
- Measure overhead and confirm Java class/module compatibility.
- Never write libraries that covertly self-attach when a valid startup config exists.
- Never put secrets in `agentArgs` or system properties.

### 13.2. SRE / platform owner

- Standardize JVM flags with a clear documentation and approval workflow.
- Default workloads not needing live loading to `-XX:-EnableDynamicAgentLoading` where appropriate.
- Enable `-XX:+DisableAttachMechanism` only after assessing serviceability tool impact.
- Maintain incident JVM diagnostic plans that honor security policy.
- Audit startup agent images, mounted JARs, checksums, and permissions.
- Preserve rollout rollback if an agent causes startup crashes or performance regressions.

### 13.3. Security reviewer

- Review artifact provenance/supply chain and capability requests.
- Audit who has permission to swap agent JARs or edit JVM process flags.
- Evaluate whether dynamic attach is truly necessary, who is authorized, and whether audit logs exist.
- Check data exposure: stack traces, HTTP headers, tokens, PII captured from instrumented methods.
- Review native agents as well as Java agent JARs.
- Never treat a warning-suppression flag as a security certification.

### 13.4. QA / CI owner

- Test startup `-javaagent` in production-compatible runtimes.
- Run opt-out tests to catch hidden dynamic instrumentation.
- Test opt-in solely against authorized target processes like this lesson's harness.
- Test failure modes and expected exit statuses.
- Track version changes/release notes instead of hardcoding defaults.
- Clean up child processes/test artifacts so tests do not pollute developer machines.

## 14. Checklist for modern JDK adoption

- [ ] Identify the exact version/vendor of the **target JVM**, not just your terminal's current Java CLI.
- [ ] Know whether the agent is a Java Instrumentation JAR or native JVM TI library.
- [ ] Have owner approval for the artifact and runtime invocation.
- [ ] For startup agents, set `Premain-Class` and `-javaagent` in JVM options before app `main`.
- [ ] If using a bundled launcher, recognize `Launcher-Agent-Class` as a distinct startup mechanism.
- [ ] If dynamic attach is required, provide valid `Agent-Class` and `agentmain`.
- [ ] Use explicit `-XX:+EnableDynamicAgentLoading` **only when the owner chooses to permit it**.
- [ ] Use `-XX:-EnableDynamicAgentLoading` on workloads not needing live agent injection where appropriate.
- [ ] Never confuse `-XX:-EnableDynamicAgentLoading` with `-XX:+DisableAttachMechanism`.
- [ ] Assess `DisableAttachMechanism` impact on operational tooling.
- [ ] Never use `jdk.attach.allowAttachSelf` as a policy-bypass shortcut.
- [ ] Never treat `jdk.instrument.traceUsage` as a permission switch.
- [ ] For `Can-*` flags, request only genuinely needed capabilities.
- [ ] For specific classes, check `isModifiableClass`/VM limits prior to retransform.
- [ ] Maintain artifact integrity verification and a rollback plan.
- [ ] Record agent/version/options in deployment inventory (with secrets sanitized).
- [ ] Never enable dynamic agents inside someone else's app merely to run tests.
- [ ] Test on target JDK/provider/runtime flags.
- [ ] Verify warning behavior and attach/agent failures by category.
- [ ] Use access-controlled JFR/logging/metrics for operational visibility.
- [ ] Include a CI run with `-XX:-EnableDynamicAgentLoading` to avoid relying on future defaults.

## 15. Practice exercises

**Exercise 1 — Startup policy:** Combine `-XX:-EnableDynamicAgentLoading` with `-javaagent:policy-agent.jar`. Why does `premain` still run? Verify `target.agent=premain`.

**Exercise 2 — Verify opt-in policy:** Set the child JVM to `-XX:+EnableDynamicAgentLoading`. Have the authorized parent call `loadAgent` and confirm no JEP 451 warning appears.

**Exercise 3 — Opt-out:** Switch to `-XX:-EnableDynamicAgentLoading`. Distinguish `VirtualMachine.attach` succeeding from `loadAgent` being rejected.

**Exercise 4 — Disable attach:** Pass `-XX:+DisableAttachMechanism` to a separate child JVM. Why does execution never reach `loadAgent`?

**Exercise 5 — Default warning:** Run the child JVM on JDK 24 with no dynamic flag. Confirm the JEP 451 warning, then test another JDK to observe version-specific behavior without hardcoding.

**Exercise 6 — Manifest capability:** Add `Can-Retransform-Classes: true` to the agent manifest in the test directory. Check `isRetransformClassesSupported` at runtime and explain why it still does not imply every class is modifiable.

**Exercise 7 — Missing `Agent-Class`:** Build a JAR with only `Premain-Class` and run an authorized dynamic `loadAgent` against a child; inspect the error and manifest cause.

**Exercise 8 — Trace usage:** Run a test JVM with `-Djdk.instrument.traceUsage`; inspect the output and disable the property after debugging. Never log secrets.

**Exercise 9 — Shell quoting:** Configure an agent JAR path containing spaces in the test folder and compare Windows PowerShell vs. POSIX shell quoting without putting secrets in options.

**Exercise 10 — CI:** Write a test that builds `policy-agent.jar` and runs baseline/startup/opt-in/opt-out/attach-off. Ensure child JVM timeouts and `finally` cleanup.

**Exercise 11 — Production readiness:** Draft a review checklist for an APM agent requiring startup `-javaagent`; choose least-privilege `Can-*` flags and deployment rollback.

**Exercise 12 — Mocking tool:** Find a library performing hidden dynamic attach in a test suite. Evaluate switching to an explicit startup agent on the forked test JVM.

**Exercise 13 — Serviceability tradeoff:** Assess `jcmd`/`jstack` needs before enabling `DisableAttachMechanism`. Design approved alternatives for capturing thread dumps/JFR.

**Exercise 14 — Provider comparison:** Compare HotSpot and OpenJ9 docs for dynamic agent loading flags. Do not apply one provider's defaults to another.

## 16. Review questions

**1. How does a startup agent differ from a dynamic agent?** Startup is declared to the JVM before app `main`; dynamic loading injects an agent after startup into a running JVM.

**2. Which JDK introduced JEP 451?** JDK 21.

**3. Does JEP 451 require all JDK 26 builds to disable agents by default?** No; verify exact status for the target version/provider.

**4. What does `-XX:+EnableDynamicAgentLoading` mean?** HotSpot owner opt-in allowing dynamic agent loading and suppressing the corresponding JEP 451 warning.

**5. Does `-XX:-EnableDynamicAgentLoading` block startup `-javaagent`?** No, they are separate paths.

**6. Can attach succeed yet `loadAgent` be rejected?** Yes, demonstrated under explicit opt-out.

**7. What does `-XX:+DisableAttachMechanism` do?** Disables HotSpot's attach mechanism, which can impact serviceability tooling.

**8. Are `AgentLoadException` and `AttachNotSupportedException` the same error?** No; they occur at different layers.

**9. Does `-Djdk.attach.allowAttachSelf` grant agent-loading permission?** No.

**10. Does `-Djdk.instrument.traceUsage` enable loading policy?** No, it traces `Instrumentation` API usages.

**11. Which manifest attribute does a startup agent need?** `Premain-Class`.

**12. Which attribute does a dynamic Java agent need?** `Agent-Class`.

**13. Which attribute does a bundled JAR agent use?** `Launcher-Agent-Class`, alongside app `Main-Class`.

**14. Which method does `Launcher-Agent-Class` call?** `agentmain` before `main`, yet via a startup path.

**15. Does `Can-Retransform-Classes: true` enable dynamic agent loading?** No.

**16. Does `isRetransformClassesSupported() == true` guarantee every class can be retransformed?** No.

**17. Should agent options contain passwords?** No, command lines and logs can expose them.

**18. If JDK 24 allows dynamic loading by default, will future JDKs always do so?** No.

**19. Does "no warning" mean no agent was loaded?** No; opt-in suppresses the warning.

**20. In this lesson, which child process was attached to?** A child JVM deliberately spawned by the harness.

**21. Who should decide whether dynamic attach is enabled in production?** The JVM owner/operator under security policy.

**22. Should you disable the attach mechanism without consulting SRE?** No, you risk losing diagnostic tooling.

**23. How can you reduce reliance on hidden self-attach?** Use transparent startup `-javaagent` for approved agents.

**24. Does Java SE require every JVM to support the Attach API?** No, `jdk.attach` is JDK/provider-specific.

**25. Which module contains `java.lang.instrument`?** `java.instrument`.

**26. Which module contains `com.sun.tools.attach.VirtualMachine`?** `jdk.attach`.

**27. If a warning appears during tests even though tests pass, what should you do?** Identify the source of dynamic instrumentation and move to an owner-approved deployment path.

**28. Do 40/40 passing checks guarantee production safety?** No, they only verify the policy fixture on OpenJDK 24.

## 17. Current official references

- [Oracle Java SE 26 — java.lang.instrument package specification](https://docs.oracle.com/en/java/javase/26/docs/api/java.instrument/java/lang/instrument/package-summary.html): agent lifecycle, startup/late loading, warnings, manifest attributes, HotSpot option note.
- [Oracle Java SE 26 — Instrumentation](https://docs.oracle.com/en/java/javase/26/docs/api/java.instrument/java/lang/instrument/Instrumentation.html): runtime support, transformers, redefine/retransform/modifiability.
- [Oracle Java SE 26 — VirtualMachine (Attach API)](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.attach/com/sun/tools/attach/VirtualMachine.html): `attach`, `loadAgent`, `detach`, and error types.
- [Oracle Java SE 26 — AgentLoadException](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.attach/com/sun/tools/attach/AgentLoadException.html): failure to load agent.
- [Oracle Java SE 26 — AttachNotSupportedException](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.attach/com/sun/tools/attach/AttachNotSupportedException.html): attach unsupported error.
- [Oracle Java SE 26 — jdk.attach module](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.attach/module-summary.html): Attach API platform/JDK module.
- [Oracle Java SE 26 — java.instrument module](https://docs.oracle.com/en/java/javase/26/docs/api/java.instrument/module-summary.html): Java agent instrumentation module.
- [Oracle Java SE 26 — JAR manifest specification](https://docs.oracle.com/en/java/javase/26/docs/specs/jar/jar.html): main attributes, manifest sections.
- [Oracle Java SE 26 — jar command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jar.html): packaging and manifests.
- [OpenJDK JEP 451](https://openjdk.org/jeps/451): integrity-by-default and dynamic agent loading warnings.
- [Oracle JDK 21 Release Notes — JEP 451 behavior](https://www.oracle.com/java/technologies/javase/21-relnote-issues.html): `-XX:+/-EnableDynamicAgentLoading`, `-Djdk.instrument.traceUsage`, historical defaults.
- [Inside Java — Evolving Integrity by Default](https://inside.java/2025/01/03/evolving-default-integrity/): why transparent startup agents are preferred.
- [OpenJ9 — EnableDynamicAgentLoading option](https://eclipse.dev/openj9/docs/xxenabledynamicagentloading/): provider-specific policy comparison.

## Conclusion

In modern JDKs, **correct policy** matters more than whether `loadAgent` happens to be callable. When an application owner **intends to use an approved agent**, `-javaagent` at startup expresses that choice clearly. When **on-demand dynamic loading** is genuinely required, the **target JVM's owner** must opt in, and the system must have attach permissions, a valid `Agent-Class` manifest, plus logging, auditing, and rollback. `-XX:-EnableDynamicAgentLoading` rejects dynamic loading yet **does not block startup `-javaagent`**; `-XX:+DisableAttachMechanism` blocks the attach layer itself and affects broader serviceability tooling. **Never confuse the three `Can-*` manifest attributes of an agent with the target JVM's dynamic loading permissions.**

The complete Java 17+ suite in this lesson executed **40/40 checks PASS** on OpenJDK 24 Windows, proving all four behaviors: explicit opt-in succeeds without warnings; opt-out permits attach yet rejects `loadAgent`; JDK 24 default succeeds with a warning; and attach mechanism off fails at attach. Startup `premain` still runs while dynamic loading is disabled. These observations are scoped to the tested runtime — prefer explicit configuration rather than relying on defaults that may shift in future JDKs.
