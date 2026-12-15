# `appendToBootstrapClassLoaderSearch` and `appendToSystemClassLoaderSearch` in Java Instrumentation

When writing a Java Agent to observe or transform bytecode, the agent sometimes needs to load **helper classes** from a separate JAR via the **bootstrap class loader** or **system class loader**. `java.lang.instrument.Instrumentation` provides exactly two methods:

```java
void appendToBootstrapClassLoaderSearch(java.util.jar.JarFile jarfile);
void appendToSystemClassLoaderSearch(java.util.jar.JarFile jarfile);
```

Both **append a JAR to the search path of the specified class loader** — they do not "register a transformer", do not turn already-loaded classes into new classes, do not add the JAR to `module-path`, and do not modify `java.class.path`. The first targets the **bootstrap loader**, and the second targets the **system loader**. They should only introduce **essential instrumentation helper classes/resources** into the appropriate search scope: placing arbitrary application classes on the bootstrap loader can trigger class-loading conflicts and hard-to-diagnose `IllegalAccessError`s.

This lesson belongs to the **Instrumentation** topic of Java 6 in the curriculum, yet all solutions use **APIs and principles still valid in Java 17+ / Java SE 26**, without relying on `rt.jar`, `tools.jar`, `-Xbootclasspath/p`, or obsolete JDK packaging mechanisms. A runnable Java Agent experiment with **4 Java files and 3 JARs** uses `-javaagent` to receive `Instrumentation` in `premain`, invokes both methods, and verifies **loader identity, unnamed module, visibility, classpath property, and `NullPointerException`**. The experiment compiled with `javac --release 17 -encoding UTF-8` and ran cleanly on **Zulu OpenJDK 24.0.2, 23/23 checks PASS**.

## 1. Lesson objectives

After this lesson, you will be able to:

1. Explain the exact behavior of `appendToBootstrapClassLoaderSearch(JarFile)` and `appendToSystemClassLoaderSearch(JarFile)`.
2. Distinguish the **bootstrap**, **platform**, and **system/application class loaders** in modern Java.
3. Obtain `Instrumentation` via Java Agent `premain(String, Instrumentation)` without dynamic attach.
4. Package JARs cleanly by purpose: **bootstrap helper JAR**, **system helper JAR**, **agent JAR**, and main application.
5. Use `java.util.jar.JarFile` with real paths, handling `null` inputs and JAR errors.
6. Check `Class.getClassLoader() == null` to identify classes actually defined by the bootstrap loader.
7. Check `ClassLoader.getSystemClassLoader()` to identify classes defined by the system loader.
8. Understand `Class.getModule().isNamed() == false` for helper classes defined in the corresponding unnamed module.
9. Demonstrate that a JAR's classes are found even though it is **absent from `java.class.path`**.
10. Understand when `UnsupportedOperationException` can occur if a custom system class loader does not support appending.
11. Understand that appending a JAR **does not recover cached symbolic resolution failures** and does not force already-loaded classes to reload.
12. Grasp **parent delegation, class identity, package-private access, and module boundaries**.
13. Identify risks of package collisions, shadowing, class-loader constraints, and nondeterministic linkage.
14. Distinguish appending a search path from registering a `ClassFileTransformer` and calling `retransformClasses`.
15. Deploy Java Agents safely: minimal helper JARs, trust controls, unique packages, and deployment permissions.
16. Run the entire 23-assertion experiment and match verified stdout.
17. Read current Javadoc instead of legacy "stuff into `rt.jar`" tricks from older JVMs.

## 2. Java Agent and `Instrumentation` overview

`java.lang.instrument` is the standard module/package for agents that observe or transform class bytecodes. An Agent JAR is specified at JVM startup:

```bash
java -javaagent:search-agent.jar=OPTIONS -cp out/app SampleApp
```

The `-javaagent` command here is an **illustrative pattern**. You must build the JARs properly and replace `OPTIONS` with the directory path containing the two helper JARs; full run instructions are in Section 12.

The Agent JAR's main manifest must include:

```text
Manifest-Version: 1.0
Premain-Class: SearchAgent
```

The JVM invokes:

```java
public static void premain(String agentArgs, Instrumentation inst)
        throws Exception {
    // Configure instrumentation before main().
}
```

In Java 17+, `Instrumentation` is an **interface supplied to the agent by the JVM**. Never `new Instrumentation()` or implement it yourself to gain equivalent privileges. `premain` receives the instrumentation instance **before** the application runs `main`.

### 2.1. Appending helper JARs differs from transforming bytecode

| Action | API | Effect |
| --- | --- | --- |
| Let bootstrap loader find new helper classes | `appendToBootstrapClassLoaderSearch(JarFile)` | Extends bootstrap search path. |
| Let system loader find new helper classes | `appendToSystemClassLoaderSearch(JarFile)` | Extends system loader search path. |
| Observe/transform bytes on class load | `addTransformer(ClassFileTransformer)` | Registers transformer in instrumentation pipeline. |
| Re-run transformers on loaded classes | `retransformClasses(Class<?>...)` | Depends on JVM and agent capability; not search-path append. |
| Replace definition of loaded classes | `redefineClasses(ClassDefinition...)` | Depends on JVM/capability and redefine limits. |
| Expand JPMS module relationships | `redefineModule(...)` | Adds reads/exports/opens/services per contract. |

**Do not treat `appendToBootstrapClassLoaderSearch` as mandatory for every Agent.** For simple profilers/monitors, the agent and transformer may only need classes inside the agent JAR itself, which is already loaded by the system loader per package specification. Only append when helpers genuinely must be defined by the target loader.

### 2.2. Which loader loads the agent class?

Per the current package specification, classes in the agent JAR are **loaded by the system class loader**, into the **unnamed module of the system loader**. Having `Instrumentation` does not magically place `SearchAgent` on the bootstrap loader.

If you need a helper defined by bootstrap (for example, to support instrumenting core classes), place that helper in a **separate JAR** and append that JAR to the bootstrap search path, rather than putting all agent/app classes there.

## 3. Three class loader tiers in Java 17+

A simplified model commonly used for the built-in loaders:

```text
System / application class loader
  - App classes from class path
  - Agent class from -javaagent
  - JARs added via appendToSystemClassLoaderSearch
              |
         parent delegation
              v
Platform class loader
  - Platform modules per runtime
              |
         parent delegation
              v
Bootstrap class loader
  - java.base and bootstrap-defined classes
  - JARs added via appendToBootstrapClassLoaderSearch
```

This is a **conceptual diagram**. Which loader defines a particular class depends on the module graph and runtime; Java 9+ no longer uses a single `rt.jar` holding the entire JDK as older releases did. For a bootstrap-defined class:

```java
ClassLoader loader = someClass.getClassLoader();
// null indicates the bootstrap class loader.
```

`null` is the Java API representation for the bootstrap loader, not "a broken class" or "no loader". `ClassLoader.getSystemClassLoader()` returns the system loader, which is not necessarily `jdk.internal.loader.ClassLoaders$AppClassLoader` across every JVM or configuration.

### 3.1. Search path vs. where a class is defined

Two distinct concepts:

- **Searching**: a loader is asked to locate bytes by binary name.
- **Defining**: which loader actually calls/is designated by the JVM to create the `Class` from bytes.

With `Class.forName("demo.instrument.bootstrap.BootHelper", true, null)`, the requested loader is bootstrap, and when found in the appended bootstrap JAR, the class's `getClassLoader()` is `null`.

With `Class.forName("demo.instrument.system.SystemHelper", true, ClassLoader.getSystemClassLoader())`, the system loader finds the appended JAR and defines the class, so `getClassLoader()` equals the system loader.

This matters because **class identity is not name alone**: the same binary name defined by two defining loaders produces **two incompatible types** (unless parent delegation causes them to share one definition). Package-private access, linking, and module readability also depend on defining loader and module.

### 3.2. Unnamed modules in the Java Platform Module System

A class outside any **named module** normally belongs to the **unnamed module of its defining loader**. In this lab:

- `BootHelper.getModule().isNamed() == false`.
- `SystemHelper.getModule().isNamed() == false`.
- Even though both are unnamed modules, **do not infer they belong to the same `Module` object**; each loader has its own unnamed module.
- Appending does not turn helpers into a named module and does not add the JAR to `--module-path`.
- If an agent/helper must access unexported/unopened packages of a **named module**, succeeding in class loading does not guarantee module access succeeds. Inspect `redefineModule` or opens/exports flags per policy and runtime.
- The Instrumentation package spec supports extending read edges when transforming classes, yet **must not be misread as "every module automatically opens to the agent"**.

## 4. `appendToBootstrapClassLoaderSearch(JarFile)`

Full signature:

```java
void appendToBootstrapClassLoaderSearch(JarFile jarfile)
```

Behavior per Oracle Java SE 26 Javadoc: when the bootstrap class loader fails to locate a class in earlier sources, entries inside the appended JAR are searched as well. It can be called multiple times to add multiple JARs; appended JARs are searched in **invocation order**.

Core example:

```java
try (JarFile jar = new JarFile(
        Path.of("/trusted/agent/bootstrap-support.jar").toFile())) {
    instrumentation.appendToBootstrapClassLoaderSearch(jar);
}
```

**Code snippet**, requiring a valid `instrumentation` and real path; not a standalone program. In production, ensure the JAR file remains present and intact for as long as the JVM may need to look up/load helper classes. Providers/JVMs may keep file handles open; account for JAR update/deletion differences between Windows and Linux.

### 4.1. When is a bootstrap helper needed?

Suppose a `ClassFileTransformer` instruments classes in `java.base`. Bytecode injected into a bootstrap-defined class can only link directly to helper classes that the bootstrap loader can resolve under classloading and module rules. A tiny helper in a bootstrap JAR satisfies that condition.

**Not every class in every platform module is guaranteed to be defined by the bootstrap loader.** Per the Java package spec, helpers defined via bootstrap append **must only reference classes defined by the bootstrap loader**. Never let a bootstrap helper depend directly on application code or libraries visible only to the system/application loader.

A clean design pattern:

```text
bootstrap-support.jar
  demo/instrument/bootstrap/BootHelper.class  (bootstrap-safe)
                       |
                       | only boot-visible dependencies
                       v
                  java.base

search-agent.jar
  SearchAgent.class
  transformer classes...
                       |
                       +-- system loader, manages config/IO
                       |
                       +-- appends bootstrap helper JAR when needed
```

Use **unique package names** for helpers like `demo.instrument.bootstrap`, avoiding application, JDK, or third-party library packages. Shadowing/collision risks can cause mysterious linkage failures.

### 4.2. The `IllegalAccessError` scenario warned about in Javadoc

Suppose a class `C` defined by loader `L` has a package-private accessor class `C$1`. If you accidentally include `C$1` in the bootstrap JAR, parent delegation may cause the bootstrap loader to define `C$1`. When `C` in loader `L` accesses a package-private member of `C$1`, the two classes belong to different **runtime packages** (due to different loaders), throwing `IllegalAccessError`.

This happens even when the textual package names match. **Both name and loader identity matter.** Safeguards:

- Never append entire application or library JARs to bootstrap.
- Keep the bootstrap JAR limited strictly to minimal instrumentation helpers.
- Use dedicated namespaces for the agent and helpers.
- Test the agent against the application's real JDK and class loader topology.
- Inspect `getClassLoader()` and `getModule()` on helpers during diagnostics.
- Do not rely on internal JDK APIs to circumvent classloader constraints.

### 4.3. `null` and exceptions

`appendToBootstrapClassLoaderSearch(null)` throws `NullPointerException` per API contract. The lab verifies `nullBootstrapJarRejected=PASS`. Errors opening the JAR (`IOException`) occur when constructing `JarFile`, before calling append.

Additionally, an app may hit `ClassNotFoundException` or `LinkageError` when trying to use a helper with the wrong class name/package or incompatible binary. Those runtime errors are not automatically "fixed" by blindly calling append again.

### 4.4. Warning about Class Data Sharing (CDS)

When appending to the bootstrap path on HotSpot, a stderr line like this may appear:

```text
OpenJDK 64-Bit Server VM warning: Sharing is only supported for boot loader classes because bootstrap classpath has been appended
```

That exact line appeared during our test run on **Zulu OpenJDK 24.0.2**. It is a **Class Data Sharing informational warning**, not a "failed to load bootstrap helper" error: all assertions right afterward still PASS. Exact wording and presence can vary across JDK distributions and flags, so **do not include stderr warnings in stable expected stdout**.

## 5. `appendToSystemClassLoaderSearch(JarFile)`

Signature:

```java
void appendToSystemClassLoaderSearch(JarFile jarfile)
```

This appends a JAR to the **system class loader**. When the system loader cannot find a class in its existing sources, it searches entries in the appended JARs. Like the bootstrap method, it may be called multiple times; **append order** determines search order across appended JARs.

Example:

```java
try (JarFile jar = new JarFile(
        Path.of("/trusted/agent/system-support.jar").toFile())) {
    instrumentation.appendToSystemClassLoaderSearch(jar);
}
```

Snippet only. Classes in this JAR are expected to be **defined by the system class loader** (when not already defined by a parent loader). This is not the same as editing the `java.class.path` system property.

### 5.1. When is a system helper appropriate?

An agent or application class defined by the system loader needs to call a helper without involving bootstrap. If the helper depends on classes visible only to the system loader, **never** append it to bootstrap.

Examples:

- Agent-side reporting/configuration utilities.
- Integration glue with an application-level observability library (when policy permits).
- Transformer support code inside the app/system namespace, provided no class identity conflict occurs.
- Controlled helper JARs versioned alongside the agent.

Do not append entire business libraries to the system loader when custom class loaders or plugin isolation require separate namespaces. Appending **does not eliminate custom child/isolated class loaders** or guarantee every loader can load every class.

### 5.2. Custom system class loaders may lack support

Oracle Java SE 26 specifies that a system loader must support a method:

```java
void appendToClassPathForInstrumentation(String jarFileName)
```

That is the **supporting hook signature on a custom system loader**, not a public method on `Instrumentation` or `ClassLoader` for applications to invoke directly. The method may be **non-public** per Javadoc; the JVM/instrumentation subsystem locates it per implementation rules.

If the loader configured via `-Djava.system.class.loader=...` lacks that mechanism, `appendToSystemClassLoaderSearch` can throw **`UnsupportedOperationException`**. Proper handling is to document the agent requirement / fail fast, inspect the runtime classloader, and update the custom loader to honor the contract; **never cast** the system loader to `URLClassLoader` and mutate its URL list via legacy recipes.

### 5.3. Does not change `java.class.path`

Javadoc explicitly states **`appendToSystemClassLoaderSearch` does not modify the `java.class.path` system property**. Thus:

```java
String before = System.getProperty("java.class.path");
instrumentation.appendToSystemClassLoaderSearch(jarFile);
String after = System.getProperty("java.class.path");
assert before.equals(after);
```

Snippet. The lab verifies `classPathPropertyUnchanged=PASS`, and `main` also checks that `java.class.path` **does not contain the names of either support JAR**. Even so, classes inside the support JARs still load cleanly.

Never treat an unchanged `java.class.path` as proof that append failed. Verify exact classloader identity and invoke the helper method instead.

## 6. Comparing the two append APIs

| Property | Bootstrap append | System append |
| --- | --- | --- |
| Method | `appendToBootstrapClassLoaderSearch` | `appendToSystemClassLoaderSearch` |
| Parameter | `JarFile` | `JarFile` |
| Loader extended | Bootstrap | System/application |
| How Agent receives `Instrumentation` | `premain`/`agentmain` | Same |
| Loader verification | `Class.getClassLoader() == null` | `Class.getClassLoader() == ClassLoader.getSystemClassLoader()` |
| Typical module of helper JAR classes | Bootstrap's unnamed module | System's unnamed module |
| Risk level | Very high if colliding with app/JDK packages | High if colliding with system/app packages |
| Permitted helper dependencies | Only classes resolvable by bootstrap | Classes per system loader delegation/JPMS rules |
| Effect on `java.class.path` | Not a property-editing mechanism | Javadoc explicitly says unchanged |
| Can call multiple times? | Yes, searched in append order | Yes, searched in append order |
| `null` argument | `NullPointerException` | `NullPointerException` |
| Custom loader support | JVM bootstrap implementation | May throw `UnsupportedOperationException` if custom system loader lacks support |
| Loads classes immediately? | No; extends search path only | No; extends search path only |
| Auto-retransforms loaded classes? | No | No |
| Turns JAR into named module? | No | No |

**Do not treat these two methods as interchangeable choices.** Pick the loader based on **where instrumentation helpers must be resolved**, runtime package/module constraints, and existing class sources.

## 7. Real runnable experiment structure

To verify this technique **without touching the main repository**, create a separate lab folder with this layout:

```text
instrument-append-lab/
  src/
    boot/
      demo/instrument/bootstrap/BootHelper.java
    system/
      demo/instrument/system/SystemHelper.java
    agent/
      SearchAgent.java
    app/
      SampleApp.java
  agent.mf
  out/
    boot/              (javac output)
    system/            (javac output)
    agent/             (javac output)
    app/               (javac output)
  bootstrap-support.jar
  system-support.jar
  search-agent.jar
```

**Notice the 3 JARs**:

1. **`bootstrap-support.jar`**: contains solely `demo.instrument.bootstrap.BootHelper`; references no application classes.
2. **`system-support.jar`**: contains solely `demo.instrument.system.SystemHelper`.
3. **`search-agent.jar`**: contains solely `SearchAgent` and manifest `Premain-Class: SearchAgent`; **contains neither helper**.
4. `SampleApp` resides solely in **`out/app`**, passed via `-cp` alone. Do not put the support JARs on the launch classpath.

If you accidentally place the helper JARs on initial `-cp`, the "class missing before append" check loses its meaning: the classes would already be on the search path, failing to prove append caused loading.

### 7.1. Minimal, easy-to-verify helpers

The helpers use only `String` from `java.base`, returning a distinguishing label. No logging frameworks, JSON libraries, Guice/Spring, JMX, reflective private access, or application code. This isolates **class loader search** from unrelated module/library errors.

## 8. Source file 1 — `BootHelper.java`

**Path:** `src/boot/demo/instrument/bootstrap/BootHelper.java`

```java
package demo.instrument.bootstrap;

public final class BootHelper {
    private BootHelper() { }

    public static String label() {
        return "BOOT_ONLY";
    }
}
```

`BootHelper` uses only APIs defined by the bootstrap loader; when loaded by bootstrap, `BootHelper.class.getClassLoader() == null`. Do not place this class inside the agent JAR or `system-support.jar`.

## 9. Source file 2 — `SystemHelper.java`

**Path:** `src/system/demo/instrument/system/SystemHelper.java`

```java
package demo.instrument.system;

public final class SystemHelper {
    private SystemHelper() { }

    public static String label() {
        return "SYSTEM_ONLY";
    }
}
```

`SystemHelper` is packaged separately. In the lab, after system append, `SystemHelper.class.getClassLoader()` is `ClassLoader.getSystemClassLoader()`. This is a dedicated example to verify loader identity, not encouragement to dump arbitrary tooling helpers into the system class loader.

## 10. Source file 3 — `SearchAgent.java`

**Path:** `src/agent/SearchAgent.java`

The agent runs in `premain` and receives **`Instrumentation` supplied by the JVM**. Sequence:

1. Verify `SearchAgent` was loaded by the system loader.
2. Prove `bootstrap-support.jar`/`system-support.jar` are absent from `java.class.path`.
3. Call `Class.forName(binaryName, false, requestedLoader)` before appending to verify helpers **are not yet found**. This is **reflective discovery**, distinct from creating a **failed symbolic reference**.
4. Open both `JarFile`s from real file paths and append them to the respective class loader search paths.
5. Load the bootstrap helper via `Class.forName(..., true, null)` and the system helper via the system class loader.
6. Verify class-loader identities, unnamed modules, invoking `label()` via reflection, parent delegation, and unchanged classpath property.
7. Verify `null` `JarFile` is rejected by both methods.
8. Print the **15/15** summary.

```java
import java.lang.instrument.Instrumentation;
import java.lang.reflect.Method;
import java.nio.file.Path;
import java.util.jar.JarFile;

public final class SearchAgent {
    private static int checks;

    private static void check(String name, boolean ok) {
        if (!ok) throw new AssertionError(name);
        checks++;
        System.out.println(name + "=PASS");
    }

    private static boolean missing(String binaryName, ClassLoader loader) {
        try {
            Class.forName(binaryName, false, loader);
            return false;
        } catch (ClassNotFoundException expected) {
            return true;
        }
    }

    private static String label(Class<?> type) throws Exception {
        Method m = type.getMethod("label");
        return (String) m.invoke(null);
    }

    public static void premain(String options, Instrumentation inst)
            throws Exception {
        check("premainInstrumentation", inst != null);
        check("agentSystemLoader", SearchAgent.class.getClassLoader()
                == ClassLoader.getSystemClassLoader());
        Path dir = Path.of(options);
        String before = System.getProperty("java.class.path");

        check("supportJarsNotOnClasspath",
                !before.contains("bootstrap-support.jar")
                && !before.contains("system-support.jar"));
        check("bootstrapMissingBeforeAppend", missing(
                "demo.instrument.bootstrap.BootHelper", null));
        check("systemMissingBeforeAppend", missing(
                "demo.instrument.system.SystemHelper",
                ClassLoader.getSystemClassLoader()));

        try (JarFile boot = new JarFile(
                dir.resolve("bootstrap-support.jar").toFile())) {
            inst.appendToBootstrapClassLoaderSearch(boot);
        }
        try (JarFile system = new JarFile(
                dir.resolve("system-support.jar").toFile())) {
            inst.appendToSystemClassLoaderSearch(system);
        }

        Class<?> bootClass = Class.forName(
                "demo.instrument.bootstrap.BootHelper", true, null);
        Class<?> systemClass = Class.forName(
                "demo.instrument.system.SystemHelper", true,
                ClassLoader.getSystemClassLoader());

        check("bootLoadedByBootstrap", bootClass.getClassLoader() == null);
        check("bootInUnnamedModule", !bootClass.getModule().isNamed());
        check("bootMethodInvoked", "BOOT_ONLY".equals(label(bootClass)));
        check("systemLoadedBySystem",
                systemClass.getClassLoader()
                        == ClassLoader.getSystemClassLoader());
        check("systemInUnnamedModule",
                !systemClass.getModule().isNamed());
        check("systemMethodInvoked",
                "SYSTEM_ONLY".equals(label(systemClass)));
        check("bootstrapVisibleViaSystemDelegation", Class.forName(
                "demo.instrument.bootstrap.BootHelper", true,
                ClassLoader.getSystemClassLoader()) == bootClass);
        check("classPathPropertyUnchanged",
                before.equals(System.getProperty("java.class.path")));

        boolean nullBootRejected = false;
        try {
            inst.appendToBootstrapClassLoaderSearch(null);
        } catch (NullPointerException expected) {
            nullBootRejected = true;
        }
        check("nullBootstrapJarRejected", nullBootRejected);

        boolean nullSystemRejected = false;
        try {
            inst.appendToSystemClassLoaderSearch(null);
        } catch (NullPointerException expected) {
            nullSystemRejected = true;
        }
        check("nullSystemJarRejected", nullSystemRejected);

        if (checks != 15) {
            throw new AssertionError("agent check count=" + checks);
        }
        System.out.println("agentChecks=15/15");
    }
}
```

**Why use reflective `Class.forName` before append?** Javadoc warns that once the JVM attempts to **resolve a symbolic reference** and fails, subsequent attempts to resolve that same reference may consistently receive the cached failure. The experiment intentionally probes via reflection, **creating no direct class references in the agent's bytecode** to either helper, avoiding cached symbolic resolution failure. Never run a `NoClassDefFoundError` test from a failed constant-pool reference expecting append to retroactively heal it.

**Important:** closing the `JarFile` via try-with-resources after registering the search location succeeded in the tested runtime; the JVM continues locating the helper JAR by path. Never delete or move support JARs right after appending in production while classes may still load: the search path must remain valid, and some JVMs/OSes hold file handles on JARs.

## 11. Source file 4 — `SampleApp.java`

**Path:** `src/app/SampleApp.java`

The application does not compile-link directly against either helper type; it looks them up via reflection after `premain` has appended the JARs. Eight dedicated assertions prove the main application sees both helpers via the expected loaders and that the classpath property was not modified.

```java
import java.lang.reflect.Method;

public final class SampleApp {
    private static int checks;

    private static void check(String name, boolean ok) {
        if (!ok) throw new AssertionError(name);
        checks++;
        System.out.println(name + "=PASS");
    }

    private static String label(Class<?> type) throws Exception {
        Method method = type.getMethod("label");
        return (String) method.invoke(null);
    }

    public static void main(String[] args) throws Exception {
        check("appSystemLoader", SampleApp.class.getClassLoader()
                == ClassLoader.getSystemClassLoader());

        Class<?> boot = Class.forName(
                "demo.instrument.bootstrap.BootHelper", true, null);
        Class<?> system = Class.forName(
                "demo.instrument.system.SystemHelper", true,
                ClassLoader.getSystemClassLoader());

        check("appSeesBootstrapHelper", boot.getClassLoader() == null);
        check("appSeesSystemHelper",
                system.getClassLoader()
                        == ClassLoader.getSystemClassLoader());
        check("appInvokesBootstrapHelper",
                "BOOT_ONLY".equals(label(boot)));
        check("appInvokesSystemHelper",
                "SYSTEM_ONLY".equals(label(system)));
        check("appBootstrapInUnnamedModule", !boot.getModule().isNamed());
        check("appSystemInUnnamedModule", !system.getModule().isNamed());

        String cp = System.getProperty("java.class.path");
        check("appClasspathHasNoSupportJars",
                !cp.contains("bootstrap-support.jar")
                && !cp.contains("system-support.jar"));

        if (checks != 8) {
            throw new AssertionError("app check count=" + checks);
        }
        System.out.println("appChecks=8/8");
        System.out.println("totalChecks=23/23");
    }
}
```

Here `SampleApp` uses only **standard Java reflection**, requiring no compile-time dependency on the support JARs. That is essential to verify the classes can be loaded **solely because of append**.

## 12. Manifest and compiling into 3 JARs

### 12.1. Manifest `agent.mf`

**Filename:** `agent.mf`

```text
Manifest-Version: 1.0
Premain-Class: SearchAgent

```

End the JAR manifest with **a blank line**. Use `jar --manifest agent.mf` so the JDK tool packages and normalizes the manifest. This lab **does not need** `Can-Redefine-Classes` or `Can-Retransform-Classes` because no classes are redefined or retransformed. Never declare unused permissions/capabilities just because the Agent mechanism supports them.

### 12.2. PowerShell commands on Windows

Open PowerShell **in `instrument-append-lab`** containing `src` and `agent.mf`. These commands are JDK 17+ compatible; the equivalent ran on OpenJDK 24 in the lab.

```powershell
New-Item -ItemType Directory -Force out/boot,out/system,out/agent,out/app | Out-Null

javac --release 17 -encoding UTF-8 -d out/boot src/boot/demo/instrument/bootstrap/BootHelper.java
javac --release 17 -encoding UTF-8 -d out/system src/system/demo/instrument/system/SystemHelper.java
javac --release 17 -encoding UTF-8 -d out/agent src/agent/SearchAgent.java
javac --release 17 -encoding UTF-8 -d out/app src/app/SampleApp.java

jar --create --file bootstrap-support.jar -C out/boot .
jar --create --file system-support.jar -C out/system .
jar --create --file search-agent.jar --manifest agent.mf -C out/agent .

$root = (Get-Location).Path
java "-javaagent:$root\search-agent.jar=$root" -cp out/app SampleApp
```

**Run from the exact lab directory** so relative paths resolve properly. `-javaagent:...=...` consists of:

- Before `=`: absolute path to `search-agent.jar`.
- After `=`: agent options, here the absolute directory path containing `bootstrap-support.jar` and `system-support.jar`.
- Quoting keeps paths with spaces as **one JVM argument**.
- `-cp out/app` includes only application output, with neither helper JAR.

You can use a temporary directory to avoid leaving personal/private build artifacts inside the repository. No credentials or tokens are used in this example.

### 12.3. Bash commands (Linux/macOS)

Equivalent commands for JDK 17+:

```bash
mkdir -p out/boot out/system out/agent out/app

javac --release 17 -encoding UTF-8 -d out/boot \
  src/boot/demo/instrument/bootstrap/BootHelper.java
javac --release 17 -encoding UTF-8 -d out/system \
  src/system/demo/instrument/system/SystemHelper.java
javac --release 17 -encoding UTF-8 -d out/agent \
  src/agent/SearchAgent.java
javac --release 17 -encoding UTF-8 -d out/app \
  src/app/SampleApp.java

jar --create --file bootstrap-support.jar -C out/boot .
jar --create --file system-support.jar -C out/system .
jar --create --file search-agent.jar --manifest agent.mf -C out/agent .

root="$(pwd)"
java "-javaagent:$root/search-agent.jar=$root" \
  -cp out/app SampleApp
```

**Bash commands follow common shell syntax**, while the `23/23` result below was verified on OpenJDK 24.0.2 with PowerShell/Windows and the exact same four Java sources. If your project path contains spaces, keep the quoting shown.

### 12.4. Inspecting JAR contents

Depending on your environment, you can run:

```bash
jar --list --file bootstrap-support.jar
jar --list --file system-support.jar
jar --list --file search-agent.jar
```

Expected contents:

- Bootstrap JAR: only the helper at `demo/instrument/bootstrap/BootHelper.class` and the default manifest.
- System JAR: only the helper at `demo/instrument/system/SystemHelper.class` and the default manifest.
- Agent JAR: only `SearchAgent.class` and the manifest containing `Premain-Class: SearchAgent`.
- Application `SampleApp.class` exists only in `out/app`.

Never package all of `out`/`src` or application classes into the bootstrap support JAR. **JAR packaging cleanliness** matters as much as code quality.

## 13. Verified stdout and results

The **Java command** at the end of Section 12 ran on Zulu OpenJDK 24.0.2 with classes compiled via `javac --release 17`. This is the **exact Java stdout**, excluding the HotSpot warning printed to stderr.

```text
premainInstrumentation=PASS
agentSystemLoader=PASS
supportJarsNotOnClasspath=PASS
bootstrapMissingBeforeAppend=PASS
systemMissingBeforeAppend=PASS
bootLoadedByBootstrap=PASS
bootInUnnamedModule=PASS
bootMethodInvoked=PASS
systemLoadedBySystem=PASS
systemInUnnamedModule=PASS
systemMethodInvoked=PASS
bootstrapVisibleViaSystemDelegation=PASS
classPathPropertyUnchanged=PASS
nullBootstrapJarRejected=PASS
nullSystemJarRejected=PASS
agentChecks=15/15
appSystemLoader=PASS
appSeesBootstrapHelper=PASS
appSeesSystemHelper=PASS
appInvokesBootstrapHelper=PASS
appInvokesSystemHelper=PASS
appBootstrapInUnnamedModule=PASS
appSystemInUnnamedModule=PASS
appClasspathHasNoSupportJars=PASS
appChecks=8/8
totalChecks=23/23
```

That is **15 Agent checks + 8 App checks = 23 checks PASS**; the three `agentChecks`/`appChecks`/`totalChecks` lines are summaries. On the tested runtime, HotSpot emitted a **stderr warning** about Class Data Sharing when the bootstrap classpath was appended, which is not part of the stdout lines above. Do not claim every JDK or vendor prints the exact same warning.

### 13.1. Agent results breakdown table

| Assertion | Evidence |
| --- | --- |
| `premainInstrumentation` | JVM passed `Instrumentation` to `premain`. |
| `agentSystemLoader` | `SearchAgent` was loaded by the system loader. |
| `supportJarsNotOnClasspath` | Neither support JAR is initially in `java.class.path`. |
| `bootstrapMissingBeforeAppend` | Bootstrap loader cannot find `BootHelper` before append. |
| `systemMissingBeforeAppend` | System loader cannot find `SystemHelper` before append. |
| `bootLoadedByBootstrap` | `BootHelper.getClassLoader() == null` after bootstrap append. |
| `bootInUnnamedModule` | `BootHelper` is not in a named module. |
| `bootMethodInvoked` | Bootstrap helper actually executes and returns `BOOT_ONLY`. |
| `systemLoadedBySystem` | System helper is defined by the system loader. |
| `systemInUnnamedModule` | `SystemHelper` is not in a named module. |
| `systemMethodInvoked` | System helper executes and returns `SYSTEM_ONLY`. |
| `bootstrapVisibleViaSystemDelegation` | System loader also resolves the bootstrap-defined class without creating a duplicate type. |
| `classPathPropertyUnchanged` | System property `java.class.path` is unchanged by the append APIs. |
| `nullBootstrapJarRejected` | `null` parameter throws `NullPointerException`. |
| `nullSystemJarRejected` | `null` parameter throws `NullPointerException`. |

### 13.2. App results breakdown table

| Assertion | Evidence |
| --- | --- |
| `appSystemLoader` | Application main class is defined by the system loader in the lab. |
| `appSeesBootstrapHelper` | App resolves the helper on bootstrap. |
| `appSeesSystemHelper` | App resolves the helper on system. |
| `appInvokesBootstrapHelper` | Reflective invocation of bootstrap helper succeeds. |
| `appInvokesSystemHelper` | Reflective invocation of system helper succeeds. |
| `appBootstrapInUnnamedModule` | Bootstrap helper class resides in an unnamed module. |
| `appSystemInUnnamedModule` | System helper class resides in an unnamed module. |
| `appClasspathHasNoSupportJars` | Support JARs remain absent from `java.class.path` even after loading. |

### 13.3. Takeaway from the results

If you only compare `System.getProperty("java.class.path")` before and after appending, you will **see no difference** and could falsely conclude the JAR was ignored. Combining **not found beforehand**, **found afterward**, **exact defining loader**, and **successful method invocation** proves the API works.

Success in this lab **does not generalize** to mean appending arbitrary application JARs to bootstrap is safe; our helpers were intentionally minimal, free of package collisions or dependencies on system-only classes.

## 14. The "failed symbolic reference" trap after append

The `Instrumentation` Javadoc warns about an easily misunderstood case: when the JVM attempts to resolve a **symbolic reference in the constant pool** and fails, subsequent attempts to resolve **that same reference** continue failing with the recorded error. Thus, if:

1. Class `C` is loaded with bytecode containing a direct reference to `Helper`.
2. `C` tries to use `Helper` before the JAR is present, triggering `NoClassDefFoundError`.
3. The agent appends the `Helper` JAR after that failure.
4. `C` tries to use **the same symbolic reference** again.

...there is no guarantee `C` will recover; per JVMS, symbolic resolution failures may be cached. **Appending does not clear the resolution error cache.**

### 14.1. Why did the lab probe with reflective `Class.forName`?

The lab checks for the missing helper before append via:

```java
Class.forName(binaryName, false, loader);
```

Using a runtime string name follows **reflective discovery**, not a direct bytecode symbolic reference like `new BootHelper()` that suffers cached resolution failure. That cleanly demonstrates "missing before append, found after append" without triggering cached symbolic failure.

**Never use this example as a promise that every failed resolution prior to append can recover.** Once a linkage error occurs, inspect the classloader and resolution site; you may need a JVM restart or fixed startup ordering.

### 14.2. Already-loaded classes do not switch defining loaders

If `com.example.Foo` was already defined by a loader before append, appending another JAR containing `Foo.class` **does not migrate** the already-loaded class to the bootstrap/system loader, nor does it automatically "replace `Foo`'s implementation". To instrument already-loaded classes, look into `retransformClasses`/`redefineClasses` and their JVM capabilities separately; even then, retransformation cannot change a class's defining loader.

### 14.3. Multiple appended JARs and search order

Both methods can be called multiple times. If you append JAR `A` then `B`, Javadoc states they are **searched in invocation order** among appended JARs. Still, existing loader delegation rules and built-in sources govern resolution. Never rely on duplicate binary names across multiple JARs as a version-switching mechanism:

- An already-defined class is not redefined automatically.
- If the class exists in a parent loader, a child may receive the parent's version.
- Class identity depends on defining loader.
- Append order is only one part of overall loading resolution.
- Use unique packages/version-safe naming and stable classpath/module graphs.

## 15. Java modules and current constraints

Java 9+ uses the Java Platform Module System (JPMS); do not literally apply legacy Java 6 classpath/bootclasspath mental models.

### 15.1. Bootstrap does not mean "sees every module"

Oracle's package spec states a bootstrap helper may only **link to classes defined by the bootstrap loader**. Some platform modules may be loaded by the platform loader or absent from the resolved boot layer. Therefore a helper should:

- Depend minimally on `java.base`.
- Avoid importing app/plugin code.
- Avoid referencing unexported/unopened internal JDK packages.
- Not assume every JDK class has `getClassLoader() == null`.
- Use module options like `--add-modules` when modules outside the boot layer are genuinely needed, per Oracle docs.
- When instrumenting classes in named modules, distinguish module read edges, opens, and exports. `Instrumentation.redefineModule` provides a conditional API to add specific edges, not "open everything".

### 15.2. System append does not add to `--module-path`

For a JAR without a module descriptor defined by the system loader via append, its classes belong to the **system loader's unnamed module**. Naming a file `metrics-helper.jar` or placing it in a `modules` folder does not turn it into a named module. For modular applications:

- Inspect the actual module graph.
- Check package export/open restrictions if reflection is used.
- Never place arbitrary `module-info.class` files in a bootstrap JAR expecting the JVM to resolve modules dynamically.
- Never treat `appendToSystemClassLoaderSearch` as a replacement for `ModuleLayer`/JPMS APIs.

### 15.3. Custom loaders and plugin isolation

Many frameworks/servers use custom classloaders. `appendToSystemClassLoaderSearch` only extends **system loader search**; it does not alter the search path of every `URLClassLoader`, plugin loader, or isolated custom loader.

Classes defined by a plugin loader may or may not see helpers depending on delegation and policy. When incompatible:

- Identify `targetClass.getClassLoader()`.
- Trace the parent chain, loader constraints, and package access.
- Do not move helpers onto bootstrap just to "make them visible everywhere" if bootstrap dependencies are unsafe.
- Design small bridge/interfaces in a loader with proper visibility, keeping app-specific classes in the system/custom loader.
- Test on the actual framework/runtime, not just a sample CLI app.

## 16. `Boot-Class-Path` manifest and dynamic agents

In addition to `appendToBootstrapClassLoaderSearch`, the Java Agent specification describes the **`Boot-Class-Path`** manifest attribute to declare paths searched by bootstrap when the agent starts. It remains **documented in the current package spec**, unlike legacy `-Xbootclasspath/p` or modifying `rt.jar`.

Comparison:

| Mechanism | When used | Notes |
| --- | --- | --- |
| `Boot-Class-Path` in agent JAR manifest | Declares paths at/before agent startup. | Path syntax/relative resolution and late-load treatment per spec. |
| `appendToBootstrapClassLoaderSearch(JarFile)` | Agent has `Instrumentation` and appends at runtime. | Appends search path using an open `JarFile`. |
| `appendToSystemClassLoaderSearch(JarFile)` | Helper should be defined by system loader. | Do not substitute `Boot-Class-Path`. |
| `-javaagent:agent.jar` | Startup agent via `premain`. | Reproducible; independent of dynamic attach permissions. |
| `agentmain` agent on running JVM | When implementation supports attach/agent loading. | Governed by security policy, warnings/opt-in on modern HotSpot. |

The Java SE 26 package specification notes dynamic agent loading is **implementation-dependent**, and on HotSpot `-XX:+EnableDynamicAgentLoading` opts in to dynamic loading and suppresses the warning per docs. This lab uses **startup `-javaagent`**, avoiding dynamic attach restrictions and not enabling attach privileges automatically.

Never treat `-javaagent` as a harmless "debug-only feature": an agent can inspect/alter the runtime, so verify JAR trust and launcher privileges.

## 17. Security, packaging, and operations

### 17.1. Principle of appending only trusted JARs

Appended JARs expand what classes the JVM can resolve. If a JAR is swapped or tampered with, risks include arbitrary bytecode execution and class identity conflicts. Therefore:

- Use artifacts only from trusted builds/repositories.
- Enforce hashes/signatures/attestations and provenance where required.
- Restrict write permissions on support JAR directories in production.
- Never load JARs directly supplied by user requests.
- Never trigger append from an unauthenticated/unauthorized network API.
- Maintain a clear inventory and versioning policy for agents and helpers.
- Never log source credentials, tokens, or sensitive class data from transformers.
- Test rollback/agent disablement and startup behavior when a JAR is missing or corrupted.
- Minimize helper JAR size and dependency graphs to prevent package collisions.

### 17.2. Avoiding split packages

If both the application and a bootstrap JAR contain the same package, classes sharing a textual package name yet defined by different loaders form **distinct runtime packages**, causing `IllegalAccessError` or `ClassCastException`. In JPMS, split packages also conflict with named modules.

Use **distinct package prefixes** for bootstrap and system support components and never copy application bytecode into helper JARs. A tiny bridge with a public API is safer than pushing library dependencies onto bootstrap.

### 17.3. Managing `JarFile` and search-path lifetime

The lab opens `JarFile` inside try-with-resources. Implementations append the underlying path; **do not assume you can delete the JAR right after appending** while classes remain to be loaded. Keep the file intact until the agent/JVM no longer needs it, and plan deployment procedures around Windows file locks and Linux symlink/version rollovers.

When `new JarFile(path)` throws `IOException`, that is a file I/O/format failure, not an `Instrumentation` error. Distinguish JAR creation errors from `UnsupportedOperationException` thrown by a custom system loader.

### 17.4. Agent startup errors

An uncaught exception in `premain` can cause the JVM to abort **before `main` runs**, per the Java Agent specification. That is expected when an agent is mandatory, yet you need clear runbooks to prevent outages from a missing support JAR.

When an agent is optional observability:

- Define organizational fail-open vs. fail-closed policy.
- Log root causes without exposing secrets.
- Provide health checks and startup canaries.
- Maintain rollback to the previous agent version.
- Never catch-and-swallow errors while pretending the helper is ready.
- Never automatically fetch code from untrusted sources to "fix" a missing JAR.

## 18. Common errors and checks

| Symptom | Likely cause | Resolution |
| --- | --- | --- |
| `ClassNotFoundException` before append. | Helper not yet on search path. | Expected negative baseline in the lab. |
| `ClassNotFoundException` after append. | Wrong package/binary name, missing class in JAR, bad path, or different loader. | `jar --list`; check class name and loader. |
| `UnsupportedOperationException` on system append. | Custom system loader lacks append support. | Check `appendToClassPathForInstrumentation(String)` contract. |
| `NullPointerException` from append. | `null` `JarFile` argument. | Pass a valid `new JarFile(file)`. |
| `IOException` creating `JarFile`. | Missing/corrupted file, permissions, or lock. | Check deployment path and permissions. |
| `IllegalAccessError` after bootstrap append. | Runtime package/classloader collision; non-public cross-loader access. | Unique helper package; never append app classes. |
| `NoClassDefFoundError` persists after append. | Prior symbolic reference resolution already failed. | Fix startup ordering; do not expect retroactive healing. |
| `ClassCastException` for same class name. | Two class definitions across different loaders. | Inspect `getClassLoader()`; eliminate duplicate classes. |
| `NoSuchMethodError` / `LinkageError`. | Binary mismatch/version conflict in lookup order. | Pin versions; inspect actual defining loader. |
| `UnsupportedClassVersionError`. | Helper bytecode built for newer JDK than runtime. | Compile with `javac --release 17` or matching target JDK. |
| Agent does not run `premain`. | Missing `-javaagent` or wrong `Premain-Class` in manifest. | `jar --describe-module` does not replace manifest checks; use `jar --list` and inspect `META-INF/MANIFEST.MF`. |
| `Agent failed to load`. | Corrupt JAR, wrong method signature, exception in `premain`. | Check manifest and stack/agent logs. |
| `java.class.path` unchanged. | Documented behavior. | Check class visibility and defining loader. |
| CDS warning on bootstrap append. | HotSpot CDS restricts sharing when bootstrap path is extended. | Evaluate warning; do not treat as Java Agent test failure. |
| Helper ends up on system instead of bootstrap. | Wrong JAR packaging or preloaded via system. | Separate JARs; check `getClassLoader() == null`. |
| Boot helper needs system-only library. | Bootstrap cannot resolve the dependency. | Split bridge/helper; keep only boot-safe dependencies. |
| Agent works locally, fails in server container. | Different class loader/module/JDK/deployment layout. | Inspect runtime topology, policy, and paths. |
| Dynamic attach rejected. | Runtime policy / Java SE 26 HotSpot opt-in. | Use startup `-javaagent` or authorized attach flow. |

### 18.1. Ordered debugging checklist

1. Print Java runtime version and verify the exact JDK running.
2. Check agent manifest `Premain-Class` and exact `premain` signature.
3. Check absolute paths to Agent JAR and both support JARs.
4. Verify JAR entries with `jar --list --file ...`.
5. Confirm support JARs were not accidentally added to initial `-cp`.
6. Log loader identities of agent and helpers, not just class names.
7. Check `Module.isNamed`/`Module.getName` if JPMS is suspected.
8. Check `java.system.class.loader` if system append is unsupported.
9. Read `ClassNotFoundException`, `NoClassDefFoundError`, and `LinkageError` by phase.
10. Do not retry append endlessly; fix the root cause in search path/loader/dependencies.
11. Halt deployment if helper JAR provenance and hash are unverified.
12. Test agent startup in a canary JVM before real workloads.

## 19. QA checklist for the lab

- [ ] Directory layout has all 4 Java files and manifest?
- [ ] `SearchAgent` defines exact `premain(String, Instrumentation)`?
- [ ] `search-agent.jar` has `Premain-Class: SearchAgent`?
- [ ] Both support JARs exclude agent/main classes?
- [ ] `bootstrap-support.jar` holds only bootstrap-safe helpers?
- [ ] `system-support.jar` holds only system helpers?
- [ ] Compiling all 4 with `javac --release 17` PASSES?
- [ ] Only `out/app` is on `-cp`?
- [ ] Negative `Class.forName` before append yields CNFE?
- [ ] Bootstrap append yields `BootHelper.getClassLoader() == null`?
- [ ] System append defines `SystemHelper` via system loader?
- [ ] Both helpers belong to unnamed modules?
- [ ] Reflective method invocations from agent and app succeed?
- [ ] System delegation also resolves the bootstrap helper?
- [ ] `java.class.path` stays unchanged after append?
- [ ] `null` `JarFile` throws NPE on both APIs?
- [ ] Agent and app assertions total 15 + 8?
- [ ] Stderr CDS warning distinguished from stdout PASS?
- [ ] Tested on production-target JDK/provider/OS?
- [ ] Unique packages used with no duplicate binary names?
- [ ] Custom system loader checked if configured?
- [ ] Module access checked if app uses JPMS?
- [ ] Lifecycle/rollback policy defined for agent and helpers?
- [ ] No untrusted agent JARs used?
- [ ] No obsolete `rt.jar`/`tools.jar` mechanisms used?

## 20. Extended exercises

**A — Confirm negative baseline.** Run `java -cp out/app SampleApp` **without an agent**. The program cannot locate bootstrap/system helpers; explain why that is an expected failure rather than a classloader bug.

**B — Swap the two append calls.** Call system append before bootstrap append. Since the two JARs contain distinct classes, results stay identical; explain why that **does not** mean append order is irrelevant when duplicate names exist.

**C — Add a second bootstrap helper.** Build `bootstrap-extra.jar` with another class and call bootstrap append twice. Load both via `Class.forName(..., null)`.

**D — Add a second system helper.** Build `system-extra.jar` and call system append multiple times. Verify loader identities of the classes.

**E — Intentionally place `BootHelper` in the system JAR instead of the bootstrap JAR.** Predict why `Class.forName(binaryName, true, null)` fails even though the system loader can find the class.

**F — Intentionally place `SystemHelper` in the bootstrap JAR.** Verify it can be defined by the parent bootstrap loader rather than the system loader; explain how mispackaging alters class identity.

**G — Check named modules.** Create an app with `module-info.java` and record `getModule().isNamed()` for the main class and helper classes. Do not assume the module graph updates automatically on JAR append.

**H — Duplicate names.** Package the same binary name into two JARs (lab-only) and verify which loader defines the class. Explain shadowing risks; **never apply in production**.

**I — Classpath property.** Print `System.getProperty("java.class.path")` before/after system append and from `main`; how does this contrast with `Class.forName` behavior?

**J — Package-private access.** In a separate test, place two classes in the same package name under different classloaders and attempt to call a package-private member. Analyze the `IllegalAccessError` warned about in the Javadoc.

**K — Failed symbolic resolution.** Build a separate child-JVM test that makes a direct symbolic link to the helper before append, observe `NoClassDefFoundError`, and then try appending. Conclude on JVMS failure caching without modifying the main test JVM.

**L — Custom system class loader.** Read `ClassLoader.getSystemClassLoader` and the append Javadoc contract; explain why `URLClassLoader.addURL` reflection hacks are non-standard.

**M — `Boot-Class-Path`.** Compare an agent manifest using `Boot-Class-Path` with an agent calling `appendToBootstrapClassLoaderSearch`. Both remain documented in the Java spec, yet their setup timing and lifetime differ.

**N — Module boundaries.** Instrument a class in a named module with an unexported API; distinguish class visibility from Java module access and propose minimal `redefineModule` config (where permitted).

**O — Security review.** Build a supply-chain checklist for agent/helper JARs: provenance, version pinning, signatures/hashes, write permissions, and rollback.

**P — Production canary.** Design a startup smoke test verifying agent loader, helper loader, module access, and business readiness prior to rollout without treating `Class.forName` errors as automatic version-conflict healing.

## 21. Self-check questions and answers

**1. What does `appendToBootstrapClassLoaderSearch` do?** — Adds a JAR to the bootstrap class loader's search path.

**2. What does `appendToSystemClassLoaderSearch` do?** — Adds a JAR to the system class loader's search path.

**3. What parameter do both accept?** — `java.util.jar.JarFile`.

**4. Is a Java Agent required?** — Yes, you need an `Instrumentation` instance supplied by the JVM to an agent via `premain` or `agentmain` (when runtime permits); you cannot instantiate this interface yourself.

**5. Which method does `-javaagent` invoke?** — `premain` of the class specified by manifest `Premain-Class`.

**6. Is the agent class loaded by bootstrap?** — Per the package spec, agent JAR classes are loaded by the system loader.

**7. How is the bootstrap helper verified?** — `BootHelper.class.getClassLoader() == null`.

**8. How is the system helper verified?** — `SystemHelper.class.getClassLoader() == ClassLoader.getSystemClassLoader()`.

**9. Does an already-loaded class switch loaders just because of append?** — No.

**10. Does system append alter the `java.class.path` system property?** — No, as explicitly stated in the Javadoc.

**11. Does append replace `ClassFileTransformer`?** — No. Append extends class lookup; transformers inspect/modify bytecode.

**12. Does append turn a JAR into a named module?** — No.

**13. Can a bootstrap helper import arbitrary application classes?** — No; per package spec, it may only link against classes resolved by bootstrap.

**14. Why use unique package names?** — To avoid class shadowing and `IllegalAccessError` from runtime package/loader collisions.

**15. Do either methods accept a `null` `JarFile`?** — No, both throw `NullPointerException`.

**16. Does system append always work with a custom system loader?** — No; it can throw `UnsupportedOperationException` if the loader lacks the required support hook.

**17. Why do `Class.forName` before append and direct symbolic references differ?** — Symbolic resolution failures have caching semantics; reflective discovery in the lab does not test recovering failed direct linkage.

**18. Should an entire app JAR be appended to bootstrap?** — No; high risk of class/package collisions and linkage errors.

**19. Is the `Boot-Class-Path` manifest attribute still in the spec?** — Yes. Do not confuse it with editing `rt.jar`/legacy JDK internals.

**20. Why didn't the lab use dynamic attach?** — Startup `-javaagent` suffices to demonstrate both append APIs with less dependence on modern Java dynamic agent-loading policies.

**21. Does a HotSpot CDS warning mean bootstrap append failed?** — No; the lab still achieved 23/23 PASS.

**22. Are two unnamed modules necessarily the same module object?** — No; each unnamed module is tied to its defining classloader.

**23. Which Java version was used to compile?** — `--release 17`, Java 17+ compatible.

**24. Which Java runtime was tested?** — Zulu OpenJDK 24.0.2 on Windows.

**25. Were all 23 checks actually executed?** — Yes: **15 Agent PASS + 8 App PASS = 23 PASS**, output shown in Section 13.

## 22. Current official sources

- [Oracle Java SE 26 — Instrumentation](https://docs.oracle.com/en/java/javase/26/docs/api/java.instrument/java/lang/instrument/Instrumentation.html): both append methods, JAR search order, NPE/`UnsupportedOperationException`, symbolic resolution failure, `java.class.path`, redefine/retransform.
- [Oracle Java SE 26 — java.lang.instrument package](https://docs.oracle.com/en/java/javase/26/docs/api/java.instrument/java/lang/instrument/package-summary.html): `-javaagent`/`premain`/`agentmain`, agent manifest, `Boot-Class-Path`, module visibility, bootstrap-helper dependencies, dynamic attach policy.
- [Oracle Java SE 26 — JarFile](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/jar/JarFile.html): creating/reading JAR entries, file lifecycle.
- [Oracle Java SE 26 — ClassLoader](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ClassLoader.html): bootstrap/system/platform loaders, `getSystemClassLoader`, loader hierarchy.
- [Oracle Java SE 26 — Class](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Class.html): `Class.forName` and `getClassLoader`/`getModule`.
- [Oracle Java SE 26 — Module](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Module.html): named/unnamed modules and access rules.
- [Oracle Java SE 26 — Java Virtual Machine Specification, Resolution](https://docs.oracle.com/javase/specs/jvms/se26/html/jvms-5.html#jvms-5.4.3): symbolic reference resolution and cached failure semantics.
- [Oracle Java SE 26 — jar tool](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jar.html): creating/inspecting JARs and manifests.
- [Oracle Java SE 17 — Instrumentation](https://docs.oracle.com/en/java/javase/17/docs/api/java.instrument/java/lang/instrument/Instrumentation.html): Java 17 compatible API.
- [Oracle Java SE 17 — java.lang.instrument package](https://docs.oracle.com/en/java/javase/17/docs/api/java.instrument/java/lang/instrument/package-summary.html): agent startup API/manifest on Java 17.
- [OpenJDK JEP 451](https://openjdk.org/jeps/451): preparing restrictions on dynamic agent loading, contrasted with startup `-javaagent`.

**Remember:** `appendToBootstrapClassLoaderSearch` and `appendToSystemClassLoaderSearch` **only extend the search locations of the respective loaders**. They do not change the defining loader of already-loaded classes, trigger retransformation, or modify `java.class.path` or `module-path`. Append only **small, trusted, uniquely packaged instrumentation helper JARs** to the appropriate loader, verify loader identity with `getClassLoader()`, and account for symbolic-resolution failures, JPMS visibility, classloader collisions, and custom system-loader support. The lesson's 4-source/3-JAR experiment verified **23/23 PASS** at Java 17 source level on OpenJDK 24.
