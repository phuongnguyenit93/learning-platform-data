# Instrumentation — Declaring Java Agent Capabilities via JAR Manifest

## Objectives and scope

The Java Instrumentation API (`java.lang.instrument`) allows a Java agent to observe or transform bytecode at class-load time, or act on certain already-loaded classes when the JVM and agent are granted the appropriate capabilities. **Those capabilities are not inferred merely from having a `premain` or `agentmain` method**. A Java agent is typically distributed as an **agent JAR**, and the **main section** of `META-INF/MANIFEST.MF` declares the **entry point** along with **capability requests**.

This lesson focuses directly on the question: **How do you declare an agent via the manifest, what do the `Can-*` flags mean, how does the JVM launch each mode, and how do you verify actual capabilities?** The content targets Java 17+ and cross-references **Java SE/JDK 26** as currently maintained in official documentation.

After this lesson, you will be able to:
1. Distinguish `Premain-Class`, `Agent-Class`, and `Launcher-Agent-Class`. Choose the right one for `-javaagent`, post-startup agents, or executable JARs launched with `java -jar`.
2. Understand the three declarative permissions `Can-Redefine-Classes`, `Can-Retransform-Classes`, and `Can-Set-Native-Method-Prefix`, their `false` defaults, and JVM limits.
3. Know that `Can-*` is a **capability request**, not a promise that "every class can be modified"; you must query `Instrumentation` at runtime.
4. Read `Boot-Class-Path` in proper context and distinguish it from `Class-Path`/`Main-Class`/module path.
5. Write `public static void premain(String, Instrumentation)` and `public static void agentmain(String, Instrumentation)` accurately; understand how the JVM passes the raw agent options string.
6. Use `jar --create --manifest` to package JARs, and inspect all generated `.class` files, `jar --list`, and `JarFile.getManifest()`.
7. Verify with **Java 17+ running on OpenJDK 24**: no-agent baseline, minimal manifest, manifest enabling all three `Can-*` flags, `Launcher-Agent-Class`, and a negative test missing `Premain-Class`.
8. Know that an agent can register a retransformation-capable `ClassFileTransformer` if capabilities and the JVM permit; avoid reckless bytecode transformation in foundational examples.
9. Test `Agent-Class` using a **child JVM launched by yourself** with explicit `-XX:+EnableDynamicAgentLoading`, without covertly attaching to other applications.
10. Understand JEP 451 (JDK 21+) and dynamic agent loading warnings; prefer startup `-javaagent` for apps/tooling you own.
11. Diagnose "Failed to find Premain-Class", class not found, missing inner classes, incorrect flags, manifest line folding, policy-rejected dynamic attach, and module visibility.
12. Operate agents under the **least privilege** principle: grant only needed capabilities, verify JAR provenance, control bytecode mutation, and document config changes and rollback.

**Applicable Special Note:** Present only currently valid knowledge. The `Instrumentation`/`ClassFileTransformer` APIs, manifest agent attributes, `jar`/`JarFile`, and `jdk.attach` remain specified in JDK 26. Do not use `sun.misc.Unsafe`, `sun.instrument.*`, or instruct how to bypass privileges on a target process. Dynamic attach is a capability governed by JVM policy and process ownership; do not use it as a means to evade security restrictions.

## 1. The agent manifest is a contract between the agent JAR and the launcher

In a typical agent JAR:

```text
agent-capable.jar
├── META-INF/
│   └── MANIFEST.MF
├── AgentManifestDemo.class
├── AgentManifestDemo$1.class
└── AgentManifestApp.class
```

Manifest entries in the **main section**:

```text
Manifest-Version: 1.0
Premain-Class: AgentManifestDemo
Agent-Class: AgentManifestDemo
Can-Redefine-Classes: true
Can-Retransform-Classes: true
Can-Set-Native-Method-Prefix: true

```

This is a **test example** whose class names live in the **default package** so it can be copied easily into a small folder. In real applications, use a clearly namespaced package, such as `com.example.telemetry.Agent`, and put the **binary class name** `com.example.telemetry.Agent` in the manifest without a `.class` suffix or file path separators. If a nested class must be declared, use the standard Java binary name with `$`, not arbitrary source notation.

**Not** every attribute in a manifest is specific to Java agents. `Main-Class` is used for executable app JARs; `Class-Path` is used for the JAR dependency search path; the three `Can-*` headers are the optional capabilities of an Instrumentation agent.

### 1.1. Main section and syntax rules

Per the current JAR File Specification:
- The manifest file resides at `META-INF/MANIFEST.MF`.
- Headers have the form `Name: value`: a colon followed by **one space** before the value.
- `Manifest-Version: 1.0` is the standard opening header of a manifest.
- The main section ends with a **blank line**. Additional per-entry sections use `Name: ...` and are **not** used to declare `Premain-Class` for the entire JAR.
- No header line may exceed **72 UTF-8 bytes** (not 72 Unicode characters). Long values wrap onto continuation lines starting with a single space per the JAR continuation convention.
- Manifest attribute names are case-insensitive to the parser, but use canonical casing (`Premain-Class`, `Can-Retransform-Classes`, etc.) for readability in reviews.
- Do not repeat the same header within the same section.
- Line endings may be `LF` or `CRLF` per spec. Creating the archive with `jar` ensures normalized JAR/manifest formatting; if creating files manually, avoid unexpected BOMs/encodings and ensure trailing newlines.
- Never place secrets, API keys, or personal data in agent options or the manifest: anyone with read access to the JAR or command line can see them.

For Java code, the JAR filename does not determine the entry point. The JVM **reads the value inside the manifest**. You can have `my-agent.jar`, yet without `Premain-Class`, `-javaagent:my-agent.jar` will still be rejected.

## 2. Three agent entry points that must be clearly distinguished

| Manifest attribute | Launch mechanism | Java callback | Callback timing | Agent options |
| --- | --- | --- | --- | --- |
| `Premain-Class` | JVM option `-javaagent:path/to/agent.jar[=args]` | `premain(String, Instrumentation)` | Before application `main` | Verbatim string from `=args` |
| `Agent-Class` | Loading an agent into an **already-running** JVM, if implementation/policy allows | `agentmain(String, Instrumentation)` | After JVM startup, upon `loadAgent` | String supplied by attach caller |
| `Launcher-Agent-Class` | `java -jar app-bundled.jar` when the agent is packaged **inside the executable JAR** | `agentmain(String, Instrumentation)` | Before application `main` | **Empty string** |

**Important:** `Launcher-Agent-Class` invokes **`agentmain`**, yet it is executed by the launcher at startup, not via an Attach API load into a running JVM. It is a distinct mechanism from `Agent-Class` despite sharing the callback method name.

### 2.1. The `-javaagent` startup flow

```text
java -javaagent:agent-minimal.jar=profile=basic -cp out AgentManifestApp
          |
          v
JVM reads META-INF/MANIFEST.MF in agent-minimal.jar
          |
          v
Reads Premain-Class -> loads AgentManifestDemo
          |
          v
AgentManifestDemo.premain("profile=basic", inst)
          |
          v
AgentManifestApp.main(args)
```

`Agent-Class` (if also present in this JAR) **is ignored under `-javaagent`**. The JVM tries `premain(String, Instrumentation)` first; only if absent does it try `premain(String)`. Prefer the **two-parameter version with `Instrumentation`** to inspect and use capabilities.

If the agent class cannot be loaded, lacks a valid `premain`, or `premain` throws an unhandled exception, the JVM **aborts startup** and application `main` **is never called**. Startup errors must be treated as deployment failures, not masked by removing manifest checks.

### 2.2. The dynamic attach agent flow

```text
Application JVM already running main
          |
          | Permissions + attach policy permit
          v
A serviceability tool / Attach API calls loadAgent(jar, options)
          |
          v
Target JVM reads Agent-Class from agent JAR
          |
          v
AgentManifestDemo.agentmain(options, inst)
          |
          v
Target JVM continues running application
```

`Premain-Class` **is ignored** during dynamic loading. Having `Agent-Class` does not mean attach is automatically enabled: implementation support, target JVM options, PID/OS/user permissions, container policy, and attach provider availability must all be satisfied. See Section 7 on JEP 451 and the subprocess test.

With dynamic loading, if the agent fails to start or `agentmain` throws an uncaught error, the running JVM usually **does not abort**, though the failure may be logged/reported to the attach caller; treat this as a serious operational error. Do not blindly retry reloading the agent in an infinite loop.

### 2.3. The `Launcher-Agent-Class` flow in an executable JAR

```text
java -jar app-bundled.jar
          |
          v
JVM reads Main-Class + Launcher-Agent-Class
          |
          v
AgentManifestDemo.agentmain("", inst)
          |
          v
AgentManifestApp.main(args)
```

`Launcher-Agent-Class` only applies when **the agent class is packaged inside an executable JAR** supporting `java -jar`. If bundled-agent startup fails, the JVM aborts before application `main`. `Launcher-Agent-Class` does not substitute for `Premain-Class` when someone passes `-javaagent:jar`.

In the example below, all required `.class` files are packaged in the executable JAR; forgetting the inner class generated by an anonymous transformer can cause `NoClassDefFoundError` right before `main`.

### 2.4. Can both `Premain-Class` and `Agent-Class` be present?

**Yes.** An agent JAR can declare both simultaneously:

```text
Premain-Class: AgentManifestDemo
Agent-Class: AgentManifestDemo
```

- `-javaagent`: selects only `Premain-Class` and `premain`.
- Dynamic load: selects only `Agent-Class` and `agentmain`.
- If you want the same Java class to handle both, that class must implement **both callbacks**.
- Declaring both does not cause the agent to "load twice automatically"; which callback runs depends on how loading occurs.
- If an application combines an external `-javaagent` and a bundled `Launcher-Agent-Class`, both callbacks can be invoked, so code should guard against registering transformers twice. That is an edge configuration, not the default happy path.

## 3. Three manifest capability flags: core focus of this lesson

The following three flags **live in the main manifest** of the agent JAR. They are boolean attributes read by the JVM when the agent starts.

| Manifest attribute | Requested purpose | Runtime check | Example API |
| --- | --- | --- | --- |
| `Can-Redefine-Classes: true` | Permits the agent to request redefinition of loaded classes | `inst.isRedefineClassesSupported()` | `redefineClasses(ClassDefinition...)` |
| `Can-Retransform-Classes: true` | Permits the agent to retransform loaded classes | `inst.isRetransformClassesSupported()` | `addTransformer(transformer, true)`, `retransformClasses(...)` |
| `Can-Set-Native-Method-Prefix: true` | Permits a mechanism to change prefix lookup for native method instrumentation | `inst.isNativeMethodPrefixSupported()` | `setNativeMethodPrefix(...)` |

**All three default to `false` if the attribute is absent.** The value `true` is matched case-insensitively; values other than `true` are treated as `false` per the package specification. Declaring `false` explicitly opts out of requesting that capability.

### 3.1. Two conditions for a capability

```text
Declared Can-Retransform-Classes: true
                    AND
JVM actually supports retransformation
                    |
                    v
inst.isRetransformClassesSupported() == true
                    |
                    v
Specific class must also be modifiable
                    |
                    v
Can attempt addTransformer(..., true) / retransformClasses(...)
                    |
                    v
Actual transform may still fail due to class format, security,
VM limits, or unsupported schema changes
```

**Declaring a flag does not invent new JVM capabilities.** For example, setting `Can-Redefine-Classes: true` when the VM does not support class redefinition still yields `isRedefineClassesSupported() == false`. Even when that method returns `true`, `inst.isModifiableClass(targetClass)` can still be `false` for a given class. `ClassDefinition` cannot arbitrarily alter class hierarchies or fields across VM implementations.

Do not take `isRetransformClassesSupported() == true` as proof that a transformer has successfully altered a class. You must handle `UnmodifiableClassException`, `UnsupportedOperationException`, and test actual behavior separately.

### 3.2. `Can-Redefine-Classes`

`Redefinition` installs new class bytes for already-loaded classes via `ClassDefinition`. Many JVMTI/JVM restrictions still apply; you cannot arbitrarily add/remove methods or fields or change superclasses/interfaces unless the VM supports it. Redefinition can affect behavior on **future method invocations**; active stack frames may keep running old bytecode.

If an agent only observes new class loads and never uses `redefineClasses`, do not request this permission. If genuinely needed, set in the manifest:

```text
Can-Redefine-Classes: true
```

At runtime, query `inst.isRedefineClassesSupported()` and then `inst.isModifiableClass(target)` for the specific target first. Never write an agent claiming "unrestricted hot swap" just because the flag is `true`.

### 3.3. `Can-Retransform-Classes`

`Retransformation` allows re-running the `ClassFileTransformer` pipeline on already-loaded classes. Manifest:

```text
Can-Retransform-Classes: true
```

JVM support is required. `inst.addTransformer(transformer, true)` registers a transformer eligible to be called during retransformation. If the capability is unavailable, the API can throw `UnsupportedOperationException`. Our runnable example checks actual behavior: it registers a **no-op `ClassFileTransformer`** with `true`, immediately removes it with `removeTransformer`, and verifies whether success matches `isRetransformClassesSupported()`.

Notes:
- `addTransformer(transformer)` is equivalent to `addTransformer(transformer, false)`; observing new class loading does not require requesting retransformation.
- `new ClassFileTransformer() {}` is the right choice for a no-op transformer in Java 17+ because the interface uses default methods, is **not a functional interface**, and cannot use a lambda.
- When a transformer returns `null`, the JVM understands **not to modify the class bytes**. This is a clean way to test capability registration without interfering with the application.
- Removing a transformer does not guarantee no concurrent callbacks are already running; production transformers must be thread-safe.
- `Can-Retransform-Classes: true` is not `Can-Redefine-Classes: true`; the two permissions are independent.

### 3.4. `Can-Set-Native-Method-Prefix`

This capability supports instrumenting native method resolution: it lets the agent ask the JVM to look up native methods using an alternate prefix in specialized scenarios. Manifest:

```text
Can-Set-Native-Method-Prefix: true
```

It **does not** change the JNI library search path, load native libraries, or bypass native-access security checks. Unless you implement a transformer and naming strategy specifically for this purpose, **do not declare `true`**. The example only reads `inst.isNativeMethodPrefixSupported()` without affecting native linking.

### 3.5. "Manifest says true" is not enough

A test script might read:

```java
String flag = jar.getManifest().getMainAttributes()
        .getValue("Can-Retransform-Classes");
```

If `flag.equals("true")`, that only proves the file **declared** it. It does not prove the target JVM actually supports it. You must compare **both layers of evidence**:

1. **Artifact-level:** `JarFile` reads the manifest attributes.
2. **Runtime-level:** `Instrumentation.isRetransformClassesSupported()` and a controlled test operation.

The runnable lab verifies both.

### 3.6. Should you always set all three flags to `true` "just in case"?

No. These are powerful instrumentation permissions affecting class bytecode and stability. Only enable capabilities serving an owner-approved use case with tests, logging/auditing, and rollback. For a simple agent observing startup class loading, `Premain-Class` alone may suffice. Do not enable all three flags as a "mandatory boilerplate template".

## 4. Other manifest attributes related to Java agents

### 4.1. `Boot-Class-Path`

`Boot-Class-Path` is an optional agent manifest attribute specifying a space-separated list of **helper JAR/directory paths** for the bootstrap class loader search path. Relative paths are resolved relative to the **agent JAR's location** using URI path syntax; invalid or nonexistent entries may be ignored. When an agent is loaded **after JVM startup**, entries that do not point to JAR files may be ignored per spec.

```text
Boot-Class-Path: lib/agent-bootstrap-helper.jar
```

Use it only if the agent truly requires bootstrap-visible supporting classes; classes loaded by the bootstrap loader must link only to classes available to the bootstrap loader. It is **not** equivalent to:
- `Class-Path`: library/application class path search.
- `--module-path`: module resolution in the Java module system.
- `--add-opens`: opening packages for deep reflection.
- `--add-exports`: adding module exports.
- `Premain-Class`: class name where the JVM invokes the agent callback.

Do not add helper JARs to `Boot-Class-Path` merely to silence a `ClassNotFoundException`; inspect actual classloader/module visibility and packaging first. If your helpers depend on application classes, bootstrap loading can break the model completely.

### 4.2. `Main-Class` does not enable an agent via `-javaagent`

`Main-Class` tells `java -jar` where the application `main` lives. It **does not** turn a JAR into a Java agent. For example:

```text
Manifest-Version: 1.0
Main-Class: AgentManifestApp

```

Such a JAR runs with `java -jar ...` if the class exists, yet `-javaagent:...` still requires `Premain-Class`. Likewise, `Agent-Class` alone does not make `-javaagent` work.

### 4.3. Agent options are not a manifest attribute

With the command:

```bash
java -javaagent:agent-capable.jar=profile=full -cp out AgentManifestApp
```

`profile=full` is passed **as a verbatim string** to `premain(String agentArgs, Instrumentation inst)`. The JVM does not parse it into a map or automatically read `agent.options` from the manifest. If options contain equals signs, commas, or spaces, the agent must implement its own parser and quoting rules. Avoid passing secrets in options because process command lines can be inspected by OS tooling.

### 4.4. Module boundaries and visibility

`java.lang.instrument` resides in the **`java.instrument` module**. If agent code is compiled as a custom named module, add `requires java.instrument;` in `module-info.java`. However, agent classes are usually loaded by the **system class loader** into the **unnamed module** from the agent JAR, so class loading and module visibility behave differently from putting everything on the module path.

An agent may need to access application classes in named modules; do not use `setAccessible(true)` to circumvent strong encapsulation. If opening/exporting is truly required, evaluate owner-authorized `--add-opens`/`--add-exports` flags or `Instrumentation.redefineModule` where appropriate; these are security-sensitive changes, and there is no magical `Can-Open-Everything` manifest flag.

### 4.5. Class-Path and generated inner classes

In the Java example below, `new ClassFileTransformer() {}` produces `AgentManifestDemo$1.class`. If you package the agent with only `AgentManifestDemo.class` and omit the generated file, you may hit `NoClassDefFoundError: AgentManifestDemo$1`. An actual test run caught this and used the corrected build command:

```bash
jar --create --file agent-minimal.jar --manifest minimal.mf -C out .
```

`-C out .` includes all required compiled classes from `out` into the JAR. In real projects, control artifact contents via your build tool, shade/relocate dependencies if needed, and inspect with `jar --list --file agent-minimal.jar` before deployment.

## 5. Complete Java 17+ example: one agent, two callbacks, testing three manifests

### 5.1. Directory layout

Create a **new** demo directory, separate from any real deployment JAR folder:

```text
agent-manifest-demo/
  AgentManifestDemo.java
  minimal.mf
  capable.mf
  launcher.mf
  agent-only.mf
  out/
  agent-minimal.jar       (generated by jar)
  agent-capable.jar       (generated by jar)
  app-bundled.jar         (generated by jar)
  agent-only.jar          (generated by jar)
```

Each manifest is a **separate file**. Do not paste all four manifests into a single `MANIFEST.MF`, and do not literally type comments like `(generated by jar)` into shell commands. The code below puts one public class `AgentManifestDemo` and one package-private class `AgentManifestApp` **in the same source file**, so `javac` produces multiple `.class` files.

### 5.2. Complete `AgentManifestDemo.java`

```java
import java.lang.instrument.ClassFileTransformer;
import java.lang.instrument.Instrumentation;

public final class AgentManifestDemo {
    private static void report(String entry, String args, Instrumentation inst) {
        boolean redefine = inst.isRedefineClassesSupported();
        boolean retransform = inst.isRetransformClassesSupported();
        boolean nativePrefix = inst.isNativeMethodPrefixSupported();

        ClassFileTransformer noOp = new ClassFileTransformer() {};
        boolean canRegisterRetransforming;
        try {
            inst.addTransformer(noOp, true);
            canRegisterRetransforming = inst.removeTransformer(noOp);
        } catch (UnsupportedOperationException expected) {
            canRegisterRetransforming = false;
        }
        if (canRegisterRetransforming != retransform) {
            throw new AssertionError("capability and transformer registration differ");
        }
        System.setProperty("demo.agent.entry", entry);
        System.out.println("agent.entry=" + entry);
        System.out.println("agent.args=" + (args == null ? "null" : args));
        System.out.println("agent.redefine=" + redefine);
        System.out.println("agent.retransform=" + retransform);
        System.out.println("agent.nativePrefix=" + nativePrefix);
        System.out.println("agent.retransformRegistration="
                + canRegisterRetransforming);
    }

    public static void premain(String args, Instrumentation inst) {
        report("premain", args, inst);
    }

    public static void agentmain(String args, Instrumentation inst) {
        report("agentmain", args, inst);
    }
}

class AgentManifestApp {
    public static void main(String[] args) {
        System.out.println("app.entry="
                + System.getProperty("demo.agent.entry", "none"));
    }
}
```

**This is a complete file compilable with Java 17.** Details:
- Both `premain` and `agentmain` are `public static` with exact signatures accepted by the package spec.
- The code does not alter bytecode; it only creates a no-op `ClassFileTransformer` to test registering with `canRetransform=true`.
- When the JVM/manifest does not support retransformation, `addTransformer(noOp, true)` throws `UnsupportedOperationException` and prints `false`.
- When supported, registration and removal succeed and print `true`. `removeTransformer` returns a boolean, which is cross-checked against the runtime capability.
- `System.setProperty` leaves a marker in the **current JVM** so the app's `main` proves the agent callback ran beforehand.
- `AgentManifestApp` does not require `Instrumentation`; when run without an agent, it prints `app.entry=none`.
- No JNI, ASM, Byte Buddy, external libraries, or Internet access required. This is a **manifest/capability** lab, not a bytecode rewriter.

### 5.3. Manifest A — minimal, requesting no special capabilities

File **`minimal.mf`**:

```text
Manifest-Version: 1.0
Premain-Class: AgentManifestDemo
Agent-Class: AgentManifestDemo

```

No `Can-*` flags are present. Expected result on the tested JDK: `isRedefineClassesSupported()`, `isRetransformClassesSupported()`, and `isNativeMethodPrefixSupported()` are all `false`.

**Despite having `Agent-Class`**, the `-javaagent` command invokes **`premain`**, not `agentmain`. Understand that this is JVM launcher behavior, not branching logic in code based on class name.

### 5.4. Manifest B — requesting all three capabilities to measure

File **`capable.mf`**:

```text
Manifest-Version: 1.0
Premain-Class: AgentManifestDemo
Agent-Class: AgentManifestDemo
Can-Redefine-Classes: true
Can-Retransform-Classes: true
Can-Set-Native-Method-Prefix: true

```

This configuration is **for test-fixture demonstration only** so all three flags are visible. In production, **do not enable all three flags simultaneously** if unnecessary. On the tested OpenJDK 24 runtime, all three runtime checks return `true` and registering a retransformation-capable no-op transformer succeeds. On another JVM, a capability might not be supported and must be handled properly.

### 5.5. Manifest C — agent packaged with an executable app JAR

File **`launcher.mf`**:

```text
Manifest-Version: 1.0
Main-Class: AgentManifestApp
Launcher-Agent-Class: AgentManifestDemo

```

A JVM supporting the bundled launcher invokes `AgentManifestDemo.agentmain("", inst)` **before** `AgentManifestApp.main`. Because this manifest omits `Can-*`, the corresponding runtime capability checks are `false`. **Do not** add `Agent-Class` to "enable" the bundled launcher; `Launcher-Agent-Class` itself is the meaningful attribute here.

### 5.6. Manifest D — negative test: only `Agent-Class`

File **`agent-only.mf`**:

```text
Manifest-Version: 1.0
Agent-Class: AgentManifestDemo

```

This JAR **cannot be used with `-javaagent`** because it lacks `Premain-Class`. It is suitable as an agent JAR for **dynamic loading** if the implementation allows. We will run a negative test proving `-javaagent:agent-only.jar` is rejected before `App.main`, and then use the same `agent-only.jar` for the attach test in Section 7.

### 5.7. Compiling and packaging all four JARs

In the directory containing `AgentManifestDemo.java` and the four `.mf` files, using JDK 17+:

```bash
mkdir out
javac --release 17 -d out AgentManifestDemo.java

jar --create --file agent-minimal.jar --manifest minimal.mf -C out .
jar --create --file agent-capable.jar --manifest capable.mf -C out .
jar --create --file app-bundled.jar --manifest launcher.mf -C out .
jar --create --file agent-only.jar --manifest agent-only.mf -C out .

jar --list --file agent-capable.jar
```

If `out` already exists, `mkdir out` may report that it exists without affecting compilation; running from a fresh test directory is cleanest. The `jar --create ... -C out .` commands were run on OpenJDK 24. The trailing dot selects **all compiled files in `out`**, including `AgentManifestDemo$1.class` generated by the anonymous class.

**Verify JAR contents:** `jar --list --file agent-capable.jar` should show `META-INF/MANIFEST.MF`, `AgentManifestDemo.class`, `AgentManifestDemo$1.class`, and `AgentManifestApp.class`. The `.mf` files outside the JAR are only inputs to `jar --manifest`; the manifest actually used at startup is **inside** the JAR.

### 5.8. Test 1: application without an agent

```bash
java -cp out AgentManifestApp
```

Actual stdout observed:

```text
app.entry=none
```

This is the baseline: an agent does not activate automatically simply because `AgentManifestDemo.class` is on the classpath.

### 5.9. Test 2: minimal startup agent

```bash
java -javaagent:agent-minimal.jar=profile=minimal -cp out AgentManifestApp
```

Exact stdout on OpenJDK 24:

```text
agent.entry=premain
agent.args=profile=minimal
agent.redefine=false
agent.retransform=false
agent.nativePrefix=false
agent.retransformRegistration=false
app.entry=premain
```

Observations:
- `premain` ran **before** application `main`.
- `agent.args` preserved the verbatim string `profile=minimal`.
- Because `Can-*` flags were omitted, all three capabilities are `false` on the test JVM.
- `addTransformer(noOp, true)` is disallowed in this configuration, so `agent.retransformRegistration=false`.
- `app.entry=premain` confirms the system property set by the agent is visible to the application.

### 5.10. Test 3: capability-requesting startup agent

```bash
java -javaagent:agent-capable.jar=profile=full -cp out AgentManifestApp
```

Exact stdout on OpenJDK 24:

```text
agent.entry=premain
agent.args=profile=full
agent.redefine=true
agent.retransform=true
agent.nativePrefix=true
agent.retransformRegistration=true
app.entry=premain
```

Key point: these are **capabilities confirmed by the tested JVM**, not merely `"true"` strings in the manifest. These permissions do not prove that any given app class will retransform successfully or that a transformer actually alters bytecode.

### 5.11. Test 4: bundled launcher

```bash
java -jar app-bundled.jar
```

Exact stdout on OpenJDK 24:

```text
agent.entry=agentmain
agent.args=
agent.redefine=false
agent.retransform=false
agent.nativePrefix=false
agent.retransformRegistration=false
app.entry=agentmain
```

`agent.args=` has nothing after `=` because **`Launcher-Agent-Class` passes an empty string**. The line `app.entry=agentmain` confirms `agentmain` ran before `main`. This is **not** `Agent-Class` dynamic attach: the JVM launcher read `Launcher-Agent-Class` from the executable JAR.

### 5.12. Test 5: missing `Premain-Class` must FAIL

```bash
java -javaagent:agent-only.jar -cp out AgentManifestApp
```

This is a **negative test**: the JVM must fail because the JAR only has `Agent-Class`. Do not run this in production or mistake it for a recommended command. Exact error wording may vary across JDKs/providers; our QA pass checked three invariants:

```text
negativeExitNonZero=True
negativeMentionsPremain=True
negativeAppNotLaunched=True
```

Those three lines were printed by a **PowerShell test wrapper** after capturing the failing JVM's stderr and exit code; they are **not raw output from the `java` command above**. JVM output may include diagnostic/error lines without needing to hardcode every character; what was verified is a non-zero exit code, an error mentioning `Premain-Class`, and that application `main` was not invoked.

### 5.13. Test 6: reading the manifest back from inside the JAR

You can use `java.util.jar.JarFile` to inspect the **actual packaged main attributes**. Additional file **`AuditManifest.java`**:

```java
import java.util.jar.JarFile;
import java.util.jar.Attributes;

public class AuditManifest {
    private static void report(String label, String file) throws Exception {
        try (JarFile jar = new JarFile(file)) {
            Attributes a = jar.getManifest().getMainAttributes();
            System.out.println(label + ".premain=" +
                    a.getValue("Premain-Class"));
            System.out.println(label + ".agent=" +
                    a.getValue("Agent-Class"));
            System.out.println(label + ".launcher=" +
                    a.getValue("Launcher-Agent-Class"));
            System.out.println(label + ".redefine=" +
                    a.getValue("Can-Redefine-Classes"));
            System.out.println(label + ".retransform=" +
                    a.getValue("Can-Retransform-Classes"));
            System.out.println(label + ".nativePrefix=" +
                    a.getValue("Can-Set-Native-Method-Prefix"));
        }
    }

    public static void main(String[] args) throws Exception {
        report("minimal", "agent-minimal.jar");
        report("capable", "agent-capable.jar");
        report("launcher", "app-bundled.jar");
        report("agentOnly", "agent-only.jar");
    }
}
```

Run:

```bash
javac --release 17 -d out AuditManifest.java
java -cp out AuditManifest
```

Exact verified stdout:

```text
minimal.premain=AgentManifestDemo
minimal.agent=AgentManifestDemo
minimal.launcher=null
minimal.redefine=null
minimal.retransform=null
minimal.nativePrefix=null
capable.premain=AgentManifestDemo
capable.agent=AgentManifestDemo
capable.launcher=null
capable.redefine=true
capable.retransform=true
capable.nativePrefix=true
launcher.premain=null
launcher.agent=null
launcher.launcher=AgentManifestDemo
launcher.redefine=null
launcher.retransform=null
launcher.nativePrefix=null
agentOnly.premain=null
agentOnly.agent=AgentManifestDemo
agentOnly.launcher=null
agentOnly.redefine=null
agentOnly.retransform=null
agentOnly.nativePrefix=null
```

**Do not confuse `null` with `"false"` in artifact readback:** `JarFile.getManifest().getMainAttributes().getValue(key)` returns `null` **when the header is absent**. The JVM package specification defines an omitted `Can-*` capability request as **defaulting to `false`**. Those are two distinct representation layers.

## 6. Distinguishing "declared", "granted", and "successfully used"

A good verification suite does not stop at `jar --list`. Maintain a **capability matrix**:

| Test | In manifest | Java callback | Runtime value | Interpretation |
| --- | --- | --- | --- | --- |
| Baseline classpath | No agent JAR | Not called | No `Instrumentation` | Agent is not auto-loaded |
| `agent-minimal.jar` `-javaagent` | `Premain-Class`, `Agent-Class`; three `Can-*` omitted | `premain` | All three `false` on test JVM | Optional capabilities not requested |
| `agent-capable.jar` `-javaagent` | `Premain-Class` + three `Can-*` `true` | `premain` | All three `true` on OpenJDK 24 | JVM supports and grants them in scenario |
| `app-bundled.jar` `java -jar` | `Main-Class` + `Launcher-Agent-Class` | `agentmain` before `main` | All three `false` | Agent bundled in executable JAR |
| `agent-only.jar` with `-javaagent` | Has `Agent-Class`, missing `Premain-Class` | Not called | JVM aborts | Wrong entry-point manifest type |
| `agent-only.jar` dynamic attach | `Agent-Class` | `agentmain` in target JVM | Depends on target JVM policy | Use only when owner permits |

Even when a runtime capability returns `true`, perform these additional checks **before actually operating**:

```java
if (!inst.isRetransformClassesSupported()) {
    // Do not call retransformClasses or addTransformer(t, true).
}
if (inst.isRetransformClassesSupported()
        && inst.isModifiableClass(SomeClass.class)) {
    // Only when validly requested and transformation is tested,
    // consider retransformClasses(SomeClass.class).
}
```

This is an **illustrative snippet** showing guards, requiring a real `Instrumentation inst` and `SomeClass`; do not copy it verbatim as a runnable agent. Never call `retransformClasses` casually just to probe on a production application: it can re-trigger an entire chain of transformers and alter bytecode.

### 6.1. Understanding the risks of a no-op transformer accurately

The example uses an anonymous `new ClassFileTransformer() {}`. In Java 17+, both overloads of `transform` have default implementations, so the anonymous instance overrides neither method and effectively leaves bytes untouched. Once removed right after registration, the agent leaves no persistent transformer behind. The code proves capability, not an APM agent.

To write a real agent, you must handle class loaders/modules, concurrency, retransformation ordering, bytecode correctness, method semantics, verifier constraints, and cleanup. Never take a short instrumentation/transformer example and apply it straight to production class files.

### 6.2. Measure on the exact JVM provider and version

- Run `java -version` to verify the runtime.
- Test on the exact production vendor/JDK/configuration before concluding capability support.
- After changing JVM flags or security policies, re-run the matrix.
- Do not extrapolate `isNativeMethodPrefixSupported() == true` on HotSpot as a guarantee for every JVM implementation.
- Only `Premain-Class` is needed for a no-op startup agent; do not request `Can-*` if unused.
- `Can-Retransform-Classes: true` does not replace the JVM flag `-XX:+EnableDynamicAgentLoading`; they are **two independent mechanisms** (class instrumentation capability vs. attach policy).

## 7. Attach API solely to verify `Agent-Class` in a JVM you own

`Agent-Class` is not invoked by `-javaagent`, yet it can be invoked when **an authorized tool** loads a Java agent into a running JVM. OpenJDK/JDK includes `com.sun.tools.attach.VirtualMachine` (module **`jdk.attach`**) for supported attach scenarios. Using it against a **child JVM spawned by your own test harness** lets you test without touching other system processes.

### 7.1. JEP 451 and dynamic agent policies

JEP 451, introduced in JDK 21, emits warnings when a Java/JVM TI agent is loaded **dynamically** into a running JVM to prepare for an integrity-by-default policy in future JDK releases. On HotSpot, `-XX:+EnableDynamicAgentLoading` is an **explicit opt-in** to allow dynamic agent loading and suppress the corresponding warning.

Operational points:
- **Prefer `-javaagent` at JVM startup** whenever you control deployment; it is stable and transparent.
- If dynamic attach is needed as a serviceability action, it must have **JVM-owner authorization**, a permissive policy, and a trusted agent JAR.
- `Agent-Class` cannot "bypass" target JVM flags, permissions, container restrictions, or Attach API availability.
- A future JDK may block dynamic loading by default; do not hardcode assumptions that all JDKs 17–26 share the same default. Check the specific runtime rather than disabling safeguards.
- `-Djdk.instrument.traceUsage` is a diagnostic flag for tracing instrumentation API usages when needed, **not** a manifest capability and not a substitute for explicit attach authorization.
- `-XX:-EnableDynamicAgentLoading` can be used in controlled tests to verify an application does not rely on covert attach; do not apply it to production JVMs without an operational plan.

### 7.2. Self-testing external attach code — `AgentAttachHarness.java`

This extra file launches **a child JVM** with `-XX:+EnableDynamicAgentLoading`, invokes `VirtualMachine.loadAgent` using `agent-only.jar`, and cleans up after itself. It **does not perform self-attach** and does not target an out-of-scope application PID.

```java
import com.sun.tools.attach.VirtualMachine;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.concurrent.TimeUnit;

public final class AgentAttachHarness {
    private static void check(String name, boolean ok) {
        if (!ok) throw new AssertionError(name);
        System.out.println(name + "=true");
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 2)
            throw new IllegalArgumentException("agentJar signalFile");

        Path signal = Path.of(args[1]);
        Files.deleteIfExists(signal);
        Path java = Path.of(System.getProperty("java.home"), "bin", "java");
        Process child = new ProcessBuilder(
                java.toString(),
                "-XX:+EnableDynamicAgentLoading",
                "-cp", System.getProperty("java.class.path"),
                "AgentAttachTarget", signal.toString())
                .redirectErrorStream(true)
                .start();
        try {
            check("attachExternalProcess",
                    child.pid() != ProcessHandle.current().pid());
            VirtualMachine vm = VirtualMachine.attach(
                    Long.toString(child.pid()));
            try {
                vm.loadAgent(Path.of(args[0]).toAbsolutePath().toString(),
                        "profile=attached");
            } finally {
                vm.detach();
            }
            check("attachLoadAgentReturned", true);
            Files.writeString(signal, "release", StandardCharsets.UTF_8);
            check("attachChildExited",
                    child.waitFor(10, TimeUnit.SECONDS));
            check("attachChildSuccess", child.exitValue() == 0);
            String output = new String(
                    child.getInputStream().readAllBytes(),
                    StandardCharsets.UTF_8).replace("\r\n", "\n");
            check("attachAgentMainObserved",
                    output.contains("agent.entry=agentmain\n")
                    && output.contains("agent.args=profile=attached\n"));
            check("attachTargetSawAgent",
                    output.contains("target.agent=agentmain\n"));
            check("attachNoDynamicWarning",
                    !output.contains(
                       "WARNING: A Java agent has been loaded dynamically"));
        } finally {
            child.destroyForcibly();
            child.waitFor(5, TimeUnit.SECONDS);
            Files.deleteIfExists(signal);
        }
    }
}

class AgentAttachTarget {
    public static void main(String[] args) throws Exception {
        Path signal = Path.of(args[0]);
        long deadline =
                System.nanoTime() + TimeUnit.SECONDS.toNanos(20);
        while (!Files.exists(signal)) {
            if (System.nanoTime() > deadline)
                throw new AssertionError("signal timeout");
            Thread.sleep(25);
        }
        System.out.println("target.agent=" +
                System.getProperty("demo.agent.entry", "none"));
    }
}
```

**This code is for JDKs that provide module `jdk.attach` and a target JVM permitting external attach.** A policy disallowing attach can legitimately cause the test to fail because the environment forbids it; do not treat that as a reason to disable security policies on someone else's machine. The child process is spawned by the harness itself and cleaned up even on error.

### 7.3. Commands to test dynamic attach

After building `agent-only.jar` and `out` in Section 5:

```bash
javac --release 17 --add-modules jdk.attach -d out AgentAttachHarness.java
java --add-modules jdk.attach -cp out AgentAttachHarness agent-only.jar attach-signal.txt
```

We actually ran this external attach test on OpenJDK 24, calling `VirtualMachine.attach` against the **child JVM's** PID, `loadAgent`, and `detach`, with explicit opt-in configured by the child process itself.

Exact stdout of the harness:

```text
attachExternalProcess=true
attachLoadAgentReturned=true
attachChildExited=true
attachChildSuccess=true
attachAgentMainObserved=true
attachTargetSawAgent=true
attachNoDynamicWarning=true
```

**7/7 assertions PASS.** The test normalizes `CRLF` to `LF` when comparing output because Windows line endings differ from Linux/macOS; this does not change agent behavior. The child JVM printed `agent.entry=agentmain` and `agent.args=profile=attached`, and the app then observed `target.agent=agentmain`.

### 7.4. All tests are real, yet each verifies something different

| Test | What it proves | What it does not prove |
| --- | --- | --- |
| `-javaagent:agent-minimal.jar` | `Premain-Class` is used; `Can-*` default to `false` | Whether dynamic attach is permitted |
| `-javaagent:agent-capable.jar` | `Can-*` `true` + HotSpot runtime support; no-op transformer registration succeeds | Whether any arbitrary class retransforms successfully |
| `java -jar app-bundled.jar` | `Launcher-Agent-Class` invokes `agentmain` before `main` | Whether a running target process accepts Attach API `loadAgent` |
| `VirtualMachine.loadAgent(agent-only.jar)` | `Agent-Class` actually triggers `agentmain` in an opted-in child JVM | Whether another agent is allowed to attach to a production JVM |
| Negative `-javaagent:agent-only.jar` | Missing `Premain-Class` prevents `-javaagent` startup | Whether `Agent-Class` is missing/wrong on the dynamic load path |

Do not use `Launcher-Agent-Class` to assume `Agent-Class` has been tested; this lesson verifies **two separate mechanisms**.

## 8. Verifying manifest and packaging before deployment

### 8.1. Inspect the artifact rather than trusting the source `.mf`

`jar --manifest capable.mf` reads the input file and builds the actual manifest inside the JAR. Before deploying:
1. Run `jar --list --file agent-capable.jar` to check for `META-INF/MANIFEST.MF`, agent classes, and required dependencies.
2. Use `JarFile.getManifest().getMainAttributes()` to read the actual packaged headers.
3. Verify `Premain-Class`, `Agent-Class`, or `Launcher-Agent-Class` matches the launch mode.
4. Verify `Can-*` values are `true`/`false`/missing as designed, with no typos.
5. Run real integration tests on the **exact JDK vendor/version**.
6. Verify the JAR comes from an approved build/source, with checksums and signatures per supply-chain policy. `jarsigner -verify`, when signed, is only part of technical verification and does not by itself prove the publisher is trustworthy.
7. Apply code review and security scanning to agent dependencies, because instrumentation executes inside the application's JVM.

### 8.2. Do not abuse `Boot-Class-Path`

`Boot-Class-Path` expands classloader search and strongly impacts runtime loading. Avoid putting entire application libraries on the bootstrap loader. When only a single agent class and no-op transformer are needed as in this lesson, **`Boot-Class-Path` is unnecessary**. For custom system class loaders, the package spec also specifies requirements around supporting `appendToClassPathForInstrumentation`; such configurations require dedicated testing.

### 8.3. Named module configuration

If you compile your project's agent/attach code inside named modules:
- Agent API: `requires java.instrument;`.
- Attach API controller: `requires jdk.attach;`.
- For the classpath demos above, `module-info.java` is unnecessary; the JDK provides those modules.
- `jdk.attach` is not part of a minimal Java SE runtime image for business apps. If using a `jlink` custom image, include the module and matching attach provider if needed.
- Do not assume `-cp` and `--module-path` are equivalent; the agent loader and the application module graph follow different rules.

### 8.4. When is a Java agent needed instead of a less privileged mechanism?

Instrumentation is a powerful tool: monitoring, profiling, code coverage, or bytecode weaving. Yet if you only need **business metrics**, **structured logging**, the **OpenTelemetry API**, or **JFR events** without modifying bytecode, consider standard APIs first. An agent introduces code and dependencies into the JVM and can impact startup, class loading, latency, stack traces, and security.

Using an agent merely to bypass encapsulation or patch a runtime without owner approval is discouraged. `Can-*` flags do not override governance principles.

## 9. Common errors and troubleshooting

| Error / symptom | Likely cause | Resolution |
| --- | --- | --- |
| `Failed to find Premain-Class manifest attribute` | JAR lacks `Premain-Class` under `-javaagent` | Add the proper header to the main manifest and rebuild |
| `ClassNotFoundException` at agent entry | Wrong binary class name or class missing from JAR | Check `jar --list` and package name |
| `NoClassDefFoundError: AgentManifestDemo$1` | Missing compiled anonymous class | Package all generated `.class` files with `-C out .` |
| JVM does not invoke `agentmain` with `-javaagent` | `-javaagent` prioritizes `Premain-Class` | Place entry code in `premain` or use the matching load mode |
| `java -jar` only invokes `main` | Missing `Launcher-Agent-Class` | Declare bundled launcher attribute if intended |
| `Launcher-Agent-Class` runs but `agent.args` is empty | Expected semantics of bundled launcher | Do not assume `-javaagent=options` are passed |
| `Premain-Class` is in source `.mf` yet JAR still fails | JAR not rebuilt or wrong artifact executed | Inspect the manifest **inside the JAR** |
| Manifest header appears after `Name: ...` | Placed in a per-entry section instead of main section | Move it to the main section |
| Manifest parsing error | Encoding/BOM, line length, spacing, duplicate header | Follow JAR Manifest Specification and use `jar --manifest` |
| `isRetransformClassesSupported()==false` | `Can-Retransform-Classes` missing/false or JVM unsupported | Read attributes + runtime capability |
| `addTransformer(t,true)` throws `UnsupportedOperationException` | Retransform not granted/supported | Call only when supported; do not force JVM |
| `isRedefineClassesSupported()==true` yet redefinition fails | Unmodifiable class or unsupported class-file change | Check `isModifiableClass` and JVMTI restrictions |
| `Can-Set-Native-Method-Prefix` `true` yet JNI still fails | Not a native library path setting | Check native bindings/loader separately |
| `VirtualMachine.attach` denied | Disallowed by OS/PID/provider/policy | Verify permissions and policy of **the target you own** |
| Dynamic agent load emits JDK 21+ warning | JEP 451 integrity-by-default warning | Prefer startup, or opt in intentionally when required |
| Dynamic agent fails to load when policy is off | JVM blocks dynamic loading | Do not bypass; the JVM owner decides |
| Agent class sees JDK classes but misses app module class | Module graph/classloader visibility | Analyze named/unnamed modules properly |
| App `main` runs before agent | Wrong launch flag order or agent not enabled | Place `-javaagent` in JVM startup options before main/`-jar` |
| App runs instrumentation twice | External + bundled config or duplicate agents | Guard idempotency; use one deployment path |
| Native method prefix present on one JVM but not another | Optional/provider-dependent capability | Probe at runtime |
| `ClassFileTransformer` lambda fails to compile | Not a functional interface in Java 17+ | Use `new ClassFileTransformer() {}` or an explicit subclass |
| Signed JAR fails after edits | Signature verification fails | Rebuild/re-sign through the release process |
| Startup agent throws and app won't start | Fatal `premain`/init error | Fix the agent; do not hide exceptions |
| `agentmain` throws yet app keeps running | Dynamic load failure has different semantics | Treat as a partial operational failure and audit |
| Collecting too many classes | Classloader/CPU/memory overhead | Bound diagnostics, sample, avoid hot paths |

### 9.1. "Capability true" does not mean every object can be retransformed

`isModifiableClass(Class<?>)` is a separate check. `redefineClasses`/`retransformClasses` also impose constraints on class-file changes and can fail. Never turn a `true` in a manifest into an advertisement that you "can hot reload any Java code" — that violates the contract.

### 9.2. Dynamic agent warnings are not manifest errors

A warning like `"A Java agent has been loaded dynamically"` comes from **JVM integrity policy/JEP 451**, not from a missing `Agent-Class`. If you own the target process, review the app architecture and prefer startup `-javaagent` when possible. If external serviceability attach is genuinely required, the owner must opt in with proper JVM flags. Never ask customers to disable security policies just to make a test pass.

### 9.3. Distinguishing class loaders and bootstrap search

`ClassNotFoundException` is not always a manifest bug. Agent classes are loaded by the system class loader/unnamed module per the current package specification; helper classes may require different visibility. Check packages, dependencies, the module graph, and JAR contents before reaching for `Boot-Class-Path`.

## 10. Security and stability principles for agents

1. **Agent JAR provenance must be trusted.** An agent can observe/modify bytecode and alter the behavior of the running JVM.
2. **Never automatically attach to processes you are not authorized to operate.** The Attach API is a controlled tool, not a permission bypass.
3. **Grant minimal `Can-*` flags.** If you only need startup load-time logging, do not enable redefine/retransform/native-prefix by default.
4. **Never log agent options containing secrets.** This example prints args only because the values are public test strings.
5. **Never install a JVM-wide transformer without filtering** by package/class name/method and bounding overhead.
6. **Avoid modifying internal JDK/third-party classes** without compatibility testing.
7. **Ensure transformers are idempotent** when multiple agents, multiple classloaders, or retransformations exist.
8. **Do not trust a JAR attribute just because the `.mf` text file looks right**: inspect the actual built artifact.
9. **Maintain a startup rollback** to remove the agent if it prevents the app from starting.
10. **Track JDK upgrades**: agent bytecode APIs, integrity policies, JVMTI capabilities, and app module encapsulation can evolve.
11. **Test on the exact JDK/vendor/OS/runtime flags** used in production; do not assume HotSpot QA equals every JVM.
12. **Control external attach** via OS permissions, JVM opt-in policy, and audit logs.
13. **Separate debugging/test agent JARs from production releases**; avoid distributing test-only manifests with all three `Can-*` set to `true`.
14. **Document entry points and module/boot-class-path requirements** if an agent ships alongside an app.
15. **Never use instrumentation to breach security boundaries**; every module opening/export requires review.

## 11. Agent manifest release checklist

- [ ] JAR contains `META-INF/MANIFEST.MF` at the standard path.
- [ ] `Manifest-Version: 1.0` in the main section, with valid encoding and line breaks.
- [ ] `Premain-Class` present if launched with `-javaagent`.
- [ ] `Agent-Class` present if dynamic attach is needed (and target policy allows).
- [ ] `Launcher-Agent-Class` and `Main-Class` present if bundled in an executable application JAR.
- [ ] Agent callback has a valid `public static` signature, matching `premain` or `agentmain`.
- [ ] Class name is a Java binary name and all generated `.class`/dependency files are inside the artifact.
- [ ] `Can-Redefine-Classes` enabled only if genuinely required.
- [ ] `Can-Retransform-Classes` enabled only if genuinely required.
- [ ] `Can-Set-Native-Method-Prefix` enabled only if genuinely required.
- [ ] Tested on a real JVM using `isRedefineClassesSupported`/`isRetransformClassesSupported`/`isNativeMethodPrefixSupported`.
- [ ] When operating on specific classes, `isModifiableClass` is checked and checked/runtime exceptions are handled properly.
- [ ] Used `JarFile` or `jar --list` to verify the manifest and classes **inside the JAR**, not just input files.
- [ ] `-javaagent` passed before application `main` / `-jar`.
- [ ] Behavior tested both without the agent and when startup agent fails.
- [ ] Checked against duplicate registration when deployed through multiple mechanisms.
- [ ] Bootstrap/module visibility opened only when justified and security-reviewed.
- [ ] If using the Attach API, explicit owner opt-in + provider + access controls are in place.
- [ ] No secrets recorded in manifest/command line/stdout.
- [ ] CI records runtime/version, manifest audit, and exact tests.
- [ ] Release signing/checksums and a rollback plan exist.

## 12. Practice exercises

**Exercise 1 — Minimal:** Build `agent-minimal.jar` with only `Premain-Class`. Verify `-javaagent` invokes `premain` and all three capability checks default to `false`.

**Exercise 2 — Selective permissions:** Keep `Can-Retransform-Classes: true` while removing the other two flags. Run on a supporting JVM and predict the three booleans before viewing stdout.

**Exercise 3 — Distinguishing redefine and retransform:** Switch from `Can-Retransform-Classes` to `Can-Redefine-Classes`. Is `addTransformer(noOp, true)` allowed? Why are the two flags independent?

**Exercise 4 — Native prefix:** Create a separate manifest with `Can-Set-Native-Method-Prefix: true`. Read the runtime capability without calling APIs that affect JNI. Why should it remain off if unused?

**Exercise 5 — Missing `Premain-Class`:** Run the negative test `-javaagent:agent-only.jar` in a test environment. Verify non-zero exit and that application `main` does not run.

**Exercise 6 — Wrong callback:** Point `Premain-Class` to a class without `premain`; observe the startup failure. Fix the method signature rather than disabling the agent to skip the test.

**Exercise 7 — Launcher:** Package the agent with `Launcher-Agent-Class` and `Main-Class`, and run `java -jar`. Why does the JVM call `agentmain` instead of `premain`? Why are args empty?

**Exercise 8 — Manifest inspection:** Use `JarFile.getManifest` to observe `null` when a `Can-*` header is omitted. Compare with the runtime `false` default.

**Exercise 9 — Generated inner classes:** Intentionally omit `AgentManifestDemo$1.class` in a test folder. Observe `NoClassDefFoundError`, then repackage completely with `-C out .`.

**Exercise 10 — Manifest line folding:** Create a header value longer than 72 UTF-8 bytes, normalize with `jar`, and inspect it. Do not attempt a "quick fix" by deleting Unicode characters from a class name.

**Exercise 11 — JDK capability differences:** Run the same capable JAR on two JDK vendors/release environments. Build a report based solely on runtime results, not the JAR filename.

**Exercise 12 — Authorized external attach:** Use `AgentAttachHarness` to attach to a child JVM you spawn. Then intentionally set a policy denying dynamic agents on the **child** and confirm the error is reported without circumventing the policy.

**Exercise 13 — Module graph:** Move agent code into package `demo.agent` and app code into a named module. Test agent class visibility and adjust module reads/opens only with owner approval.

**Exercise 14 — Release QA:** Write a CI job that builds the agent JAR, reads the actual manifest, runs minimal/capable/launcher/negative startup tests, and fails the build if output or exit status is wrong. Do not upload private configuration data.

## 13. Review questions

**1. What is the role of `Premain-Class`?** Specifies the Java agent class when using startup `-javaagent`.

**2. Does `Agent-Class` run automatically when the JVM sees the JAR on the classpath?** No.

**3. When is `Launcher-Agent-Class` used?** When an agent is packaged inside an executable JAR launched with `java -jar`.

**4. Does `Launcher-Agent-Class` call `premain` or `agentmain`?** `agentmain`.

**5. What are the agent args for `Launcher-Agent-Class`?** An empty string.

**6. Can one JAR contain both `Premain-Class` and `Agent-Class`?** Yes; how it is loaded determines which callback runs.

**7. What happens with `-javaagent` if `Premain-Class` is missing?** The JVM aborts startup.

**8. Can `Main-Class` substitute for `Premain-Class`?** No.

**9. What do the three `Can-*` attributes default to when omitted?** `false`.

**10. Does manifest `Can-Retransform-Classes: true` guarantee retransform will succeed?** No; the JVM and the specific class must also support it.

**11. Which Java API checks redefine permission?** `Instrumentation.isRedefineClassesSupported()`.

**12. Which Java API checks retransform permission?** `Instrumentation.isRetransformClassesSupported()`.

**13. Which Java API checks native method prefix support?** `Instrumentation.isNativeMethodPrefixSupported()`.

**14. Are redefine and retransform permissions the same?** No, they are two independent capabilities.

**15. Is `isModifiableClass` a manifest attribute?** No; it is a runtime API checking a specific class.

**16. What can `addTransformer(t, true)` throw when unsupported?** `UnsupportedOperationException`.

**17. Can you write a no-op `ClassFileTransformer` lambda in Java 17+?** No; it is not a functional interface — use an anonymous class or subclass.

**18. Does `Can-Redefine-Classes: YES` enable the capability?** No, per spec; anything other than `true` evaluates to `false`.

**19. Does a correct `.mf` file guarantee the actual JAR is correct?** No; you must rebuild and inspect the internal manifest.

**20. Why does the agent class need a generated `$1.class`?** An anonymous class compiles into its own separate class file.

**21. Does `Boot-Class-Path` replace `--module-path`?** No.

**22. Is `Agent-Class` enough to dynamically attach to any JVM?** No; it depends on implementation, attach policy, and permissions.

**23. What does JEP 451 warn about?** Dynamic loading of agents into running JVMs, preparing for an integrity-by-default policy.

**24. Given a choice, should you deploy an agent at startup or attach covertly?** Prefer owner-configured `-javaagent` startup.

**25. Does the JVM parse `=profile=full` into a map?** No, it is passed as a verbatim `String`.

**26. Can an agent JAR also contain the application `main`?** Yes, via `Main-Class` and `Launcher-Agent-Class` if the launcher supports it.

**27. Should every agent declare all three `Can-*` flags as `true`?** No, only the permissions actually needed.

**28. What does `JarFile.getManifest().getMainAttributes().getValue` return if a header is missing?** `null`.

**29. Does a dynamic attach test require permissions on the target process?** Yes, and the target JVM policy must allow it.

**30. Does testing all three booleans as `true` on OpenJDK 24 prove every JVM supports them?** No.

## 14. Current official references

- [Oracle Java SE 26 — java.lang.instrument package specification](https://docs.oracle.com/en/java/javase/26/docs/api/java.instrument/java/lang/instrument/package-summary.html): `Premain-Class`, `Agent-Class`, `Launcher-Agent-Class`, `Boot-Class-Path`, the three `Can-*` attributes, callbacks, and fail/abort semantics.
- [Oracle Java SE 26 — Instrumentation](https://docs.oracle.com/en/java/javase/26/docs/api/java.instrument/java/lang/instrument/Instrumentation.html): capability queries, `addTransformer`, `redefineClasses`, `retransformClasses`, `isModifiableClass`, module APIs.
- [Oracle Java SE 26 — ClassFileTransformer](https://docs.oracle.com/en/java/javase/26/docs/api/java.instrument/java/lang/instrument/ClassFileTransformer.html): transformer methods, default return/no modification, ordering.
- [Oracle Java SE 26 — ClassDefinition](https://docs.oracle.com/en/java/javase/26/docs/api/java.instrument/java/lang/instrument/ClassDefinition.html): class bytes during redefinition.
- [Oracle Java SE 26 — JAR File Specification](https://docs.oracle.com/en/java/javase/26/docs/specs/jar/jar.html): manifest grammar, 72-byte limit, `Main-Class`, and `Launcher-Agent-Class`.
- [Oracle Java SE 26 — jar tool](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jar.html): create, manifest option, list, archive content.
- [Oracle Java SE 26 — Attributes.Name](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/jar/Attributes.Name.html): manifest attribute names.
- [Oracle Java SE 26 — JarFile](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/jar/JarFile.html): reading artifact manifests.
- [Oracle Java SE 26 — VirtualMachine (Attach API)](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.attach/com/sun/tools/attach/VirtualMachine.html): `attach`, `loadAgent`, `detach`, and error cases.
- [Oracle Java SE 26 — java.instrument module](https://docs.oracle.com/en/java/javase/26/docs/api/java.instrument/module-summary.html): Instrumentation APIs.
- [Oracle Java SE 26 — jdk.attach module](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.attach/module-summary.html): attach implementations.
- [OpenJDK JEP 451 — Prepare to Disallow the Dynamic Loading of Agents](https://openjdk.org/jeps/451): warnings and integrity-by-default; startup agents distinguished from dynamic loading.
- [Oracle JDK 21 Release Notes — JEP 451](https://www.oracle.com/java/technologies/javase/21-relnote-issues.html): `EnableDynamicAgentLoading`, `jdk.instrument.traceUsage`.
- [Oracle Java SE 26 — JVM Tool Interface specification](https://docs.oracle.com/en/java/javase/26/docs/specs/jvmti.html): class redefinition/retransformation limitations and agent loading capabilities.

## 15. Summary

**Key takeaways on manifests:** `Premain-Class` is for `-javaagent` before `main`; `Agent-Class` is for **dynamic loading** into a running JVM; `Launcher-Agent-Class` is for a **bundled executable JAR**, invoking `agentmain` before application `main` with empty args. The three `Can-*` attributes are **optional capability requests defaulting to `false`**, not guarantees that the JVM and every class permit modification. `Instrumentation.isRedefineClassesSupported()`, `isRetransformClassesSupported()`, and `isNativeMethodPrefixSupported()` reflect actual runtime support in the launched configuration.

The Java 17+ examples in this lesson built real JARs with `jar --create --manifest` and ran **baseline + minimal startup + capable startup + bundled launcher + missing `Premain-Class` negative + manifest audit** on OpenJDK 24; in addition, a separate **dynamic-attach harness into a test-spawned child JVM** achieved **7/7 assertions PASS** with explicit owner opt-in. No real bytecode was altered and no production JVM was attached to. When deploying real agents, prefer transparently configured `-javaagent`, request only necessary permissions, verify the actual JAR artifact/manifest, and follow JVM security practices.
