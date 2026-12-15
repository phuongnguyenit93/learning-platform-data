# Enable-Native-Access in Manifest and Applicability Limits When Running JARs

> **Updated 29/11/2026.** Since **JDK 24**, [JEP 472 — Prepare to Restrict the Use of JNI](https://openjdk.org/jeps/472) unifies the *native access* policy between JNI and the restricted operations (*restricted methods*) of the Foreign Function & Memory API (FFM). In **JDK 25 LTS and JDK 27**, the Java launcher continues to support **`Enable-Native-Access: ALL-UNNAMED`** in the **main section** of an **executable JAR** manifest, **but only when the JAR is run with `java -jar`**. This is not a preview API and does not require `--enable-preview`. The current default for ungranted native access is **`warn`**, while a future JDK release is expected to default to **`deny`**; test with `--illegal-native-access=deny` starting now. Do not use legacy warning-enabling flags or restriction bypasses as primary guidance.

## 1. Problem statement: why does a running JAR emit a native access warning?

A Java library may need to interact with C/C++ code or off-JVM memory via:

- **JNI** (*Java Native Interface*): loading libraries via `System.loadLibrary`, `System.load`, their corresponding `Runtime` APIs, or linking methods declared `native`.
- **FFM API**, standardized in Java 22 ([JEP 454](https://openjdk.org/jeps/454)): creating downcalls/upcalls, loading native libraries via `SymbolLookup.libraryLookup`, or using certain `MemorySegment` operations marked restricted.
- **Transitive dependencies**: database drivers, multimedia frameworks, machine learning, compression, cryptography providers, or hardware devices may invoke JNI/FFM underneath even if the application writes no `native` code itself.

Because the JVM **cannot guarantee the safety** of arbitrary native ABIs, pointers, memory layouts, and external library functions, the application must **intentionally grant permission** to the code that genuinely needs native access. Without a grant, HotSpot currently **warns** by default; with `--illegal-native-access=deny`, the JVM **rejects the operation** and throws `IllegalCallerException`.

Common scenario: developers package an application into `app.jar` launched via `java -jar app.jar` and want operators **not to have to append** `--enable-native-access=ALL-UNNAMED` to every command. The manifest attribute can accomplish that, **but its applicability scope is very different** from declaring arbitrary module names.

### Learning objectives

After this lesson, you will be able to:

1. Understand the meaning of `Enable-Native-Access: ALL-UNNAMED` in **`META-INF/MANIFEST.MF`**.
2. Package an **executable JAR** with that attribute and verify permission using `Module.isNativeAccessEnabled()`.
3. Distinguish the results when running **`java -jar`**, **`java -cp`**, and **`java --module-path ... --module ...`**.
4. Know the restriction that **only `ALL-UNNAMED` can be used** in the manifest; named modules must be granted permission through other mechanisms.
5. Check **`--illegal-native-access=warn/deny`** to prepare for the future integrity-by-default policy.
6. Understand the risk scope of granting permission to **the entire classpath**, how to package, operate, test, and when to migrate to **named modules**.

## 2. Three concepts to distinguish

### 2.1. What permission is native access?

**Native access** is the ability to perform operations that the JVM cannot prove safe, such as:

- Loading/linking a JNI library, binding Java code to a `native` implementation.
- Calling a **restricted FFM method** such as `MemorySegment.reinterpret(long)`, `Linker.downcallHandle(...)`, `Linker.upcallStub(...)`, or `SymbolLookup.libraryLookup(...)`.
- Allowing the caller module to operate across the native boundary per JVM policy.

**Not every command touching off-heap data is restricted.** For example, `Arena.ofConfined()` and checked layout segment allocation do not automatically require native-access permission. Conversely, `Linker.nativeLinker()` **alone is not a restricted method** on JDK 25/27; calling only it to test native access can produce a **false-negative/invalid** test because it does not cross a controlled operation. The example in section 5 intentionally uses **`MemorySegment.reinterpret(...)`** to test a real restricted method.

Native access permission **does not** mean the application can modify the Java runtime unrestrictedly or bypass other security checks. It is solely **an acknowledgment of risk** for operations capable of breaking memory safety; native code can still cause JVM crashes, memory corruption, or data leaks if misused.

### 2.2. Which module "owns" the calling code?

Java distinguishes:

| Code category | Typical placement | Class's module | Permission to enable |
|---|---|---|---|
| **Classpath code** | `-cp libs/*:out` or `java -jar app.jar` | **Unnamed module** of the class loader | `ALL-UNNAMED` |
| **Explicit named module** | Modular JAR on `--module-path`, launched with `-m` | E.g., `com.example.nativebridge` | Module name **`com.example.nativebridge`** |
| **Automatic module** | Non-modular JAR placed on the module path | Module name from `Automatic-Module-Name` or filename | Actual **automatic module name**, not `ALL-UNNAMED` |
| **OS native library** | `.so` / `.dll` / `.dylib` | Not a Java module | Loaded/called through an appropriately granted **Java caller module**; still requires the library to exist and match the ABI |

A JAR containing `module-info.class` **placed on the classpath** still places its classes in the **unnamed module**. Conversely, a **plain JAR** placed on the module path can become an **automatic named module**. Therefore, **do not** infer native access permissions merely from a `.jar` extension or the presence of a descriptor: inspect **how the application is launched**.

### 2.3. What is a manifest?

A JAR is a ZIP archive containing bytecode, resources, and optionally `META-INF/MANIFEST.MF`. A manifest consists of a **main section** holding `Name: Value` pairs, plus individual per-entry sections.

**Example manifest for an executable JAR:**

```text
Manifest-Version: 1.0
Main-Class: NativeManifestProbe
Enable-Native-Access: ALL-UNNAMED

```

**All three lines have distinct roles:**

- `Manifest-Version: 1.0`: declares the manifest format.
- `Main-Class: NativeManifestProbe`: defines the class with `main` for `java -jar` to launch.
- `Enable-Native-Access: ALL-UNNAMED`: instructs the launcher to grant native access to **all unnamed modules**.

The trailing blank line terminates the **main section**; manifests use UTF-8 lines per the JAR specification. Place the attribute in the **main section**, not under a `Name: some/file.class` entry, and not in an arbitrary application config file expecting the launcher to read it.

## 3. Exact contract of `Enable-Native-Access`

According to the [Oracle JAR File Specification, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/jar/jar.html) and [JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/jar/jar.html):

> This attribute grants native access to **all code on the classpath**, including code in the executable JAR; **the only supported value is `ALL-UNNAMED`**.

More importantly, this manifest attribute belongs to the **Java launcher's executable JAR options**, honored only when running **`java -jar x.jar`**. It is a deployment convenience, **not** a way for a library to grant itself permissions in every environment.

| How it is run | Does the launcher apply the manifest attribute of `app.jar`? | Scope when applied |
|---|---|---|
| `java -jar app.jar` | **Yes**, if it is an executable JAR and main attributes are valid. | All **unnamed modules / classpath code** in that JVM process. |
| `java --illegal-native-access=deny -jar app.jar` | **Yes**. | Unnamed modules are granted; `deny` still applies to other ungranted modules. |
| `java -cp app.jar MainClass` | **No**, even if the JAR has `Main-Class` and `Enable-Native-Access`. | If needed, specify `--enable-native-access=ALL-UNNAMED` on the launcher. |
| `java --class-path app.jar MainClass` | **No**. | Same as `-cp`. |
| `java -p mods -m com.example.app/com.example.Main` | **No**. | Use `--enable-native-access=com.example.app` or the exact **module calling** restricted APIs. |
| JAR only as a **dependency** on the classpath | **No**, even if the dependency's manifest includes the attribute. | Controlled by the **launcher/executable JAR** or deployer options. |
| JAR has `module-info.class` yet runs with `java -jar app.jar` | **Yes**, because `-jar` places the app on the classpath. | `ALL-UNNAMED`, **does not** automatically translate to the descriptor's module name. |

### Value limitation: module names cannot be written in the manifest

**Valid:**

```text
Enable-Native-Access: ALL-UNNAMED
```

**Invalid in an executable JAR manifest:**

```text
Enable-Native-Access: com.example.nativebridge
Enable-Native-Access: ALL-UNNAMED,com.example.nativebridge
Enable-Native-Access: true
```

The lines above are **separate invalid examples**, not a usable manifest. In current JDKs, when an **executable JAR** has an unsupported value, the launcher **rejects** it rather than treating it as a valid module name list. **Do not** assume comma-separated command-line syntax works in a manifest.

### Manifest is not an escalation mechanism for named modules

To grant permissions selectively to **named modules**, use:

```bash
java --enable-native-access=com.example.nativebridge \
     --module-path mods \
     --module com.example.app/com.example.Main
```

If **two named modules** genuinely need native access:

```bash
java --enable-native-access=com.example.bridge1,com.example.bridge2 \
     --module-path mods \
     --module com.example.app/com.example.Main
```

This flag must be passed in **JVM launcher options, before `--module`**; there is no equivalent declaration inside a JAR manifest's `Enable-Native-Access`. Only pick modules **directly calling restricted methods/JNI bindings**, not blindly the main application module. On the module path, automatic modules can also be granted using their **resolved module name**.

## 4. What test proves the permission actually works?

Merely printing `System.getProperty("java.version")` or calling `Linker.nativeLinker()` and concluding the manifest granted permission is **insufficient**: those operations do not exercise an actual restricted method.

The example below uses **`MemorySegment.reinterpret(long)`**, a **restricted FFM method** documented clearly in JDK 25/27 Javadoc. We only **reinterpret the exact existing size** of a memory region allocated by the program itself; we **do not** expand its size or read out of bounds. This is a learning scenario to observe the access control check; for normal memory handling, prefer `asSlice` or bounds-checked APIs over `reinterpret` unless native pointer semantics are required.

### 4.1. Create the complete Java file

Create **`NativeManifestProbe.java`** in a lab directory:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public final class NativeManifestProbe {
    public static void main(String[] args) {
        Module caller = NativeManifestProbe.class.getModule();

        System.out.println("Module type: "
                + (caller.isNamed() ? caller.getName() : "ALL-UNNAMED"));
        System.out.println("Native access enabled: "
                + caller.isNativeAccessEnabled());

        try (Arena arena = Arena.ofConfined()) {
            // Allocate exactly enough for one long, with proper alignment.
            MemorySegment original = arena.allocate(ValueLayout.JAVA_LONG);
            original.set(ValueLayout.JAVA_LONG, 0, 42L);

            // This is a restricted method. Does not expand the real size.
            MemorySegment view = original.reinterpret(original.byteSize());
            System.out.println("Value: "
                    + view.get(ValueLayout.JAVA_LONG, 0));
        }
    }
}
```

Key takeaways:

- `NativeManifestProbe.class.getModule()` identifies the **actual module containing the caller class**.
- `Module.isNativeAccessEnabled()` reports whether the current module has been granted native access; this is an **observation**, not a self-grant.
- `Arena.ofConfined()` and `arena.allocate(...)` allocate managed memory; they are **not the permission check** here.
- `original.reinterpret(original.byteSize())` **is the check**: if the module lacks native access and the JVM runs in `deny` mode, this throws `IllegalCallerException`.
- `view.get(...)` reads at offset 0 while preserving size; expected value is **42**. Even though the example respects bounds, **`reinterpret` remains a restricted API** and should not be used casually in production.

**No `.dll`, `.so`, or `.dylib` library needs to be loaded** in this experiment; hence errors are not confounded by `java.library.path`, machine architecture, or external library ABIs. The goal is to **verify native access policy**, not to teach how to write JNI or call C functions.

### 4.2. Compile on JDK 25 LTS or later

**Bash (Linux/macOS):**

```bash
java -version
javac -version
mkdir -p out
javac --release 25 -d out NativeManifestProbe.java
```

**PowerShell (Windows):**

```powershell
java -version
javac -version
New-Item -ItemType Directory -Force out | Out-Null
javac --release 25 -d out NativeManifestProbe.java
```

`--release 25` requires **JDK 25 or newer** and compiles bytecode/APIs targeting Java 25. Earlier FFM (`javax`/incubator) packages were preview in older releases, whereas **`java.lang.foreign` has been standard since Java 22** and works normally in JDK 25/27; **do not enable `--enable-preview`** for this example.

If a production app targets JDK 24, you can build with `--release 24` using an appropriate JDK, but you must test on an **actual Java 24 runtime**. Do not take Java 25 class files onto a Java 24 runtime and assume a manifest attribute makes incompatible bytecode run.

## 5. Create two executable JARs: with and without the native access manifest

### 5.1. First JAR: `plain.jar` without permission

Create the JAR with an automatic `Main-Class` using `jar --main-class`:

```bash
jar --create --file plain.jar \
    --main-class NativeManifestProbe \
    -C out .
```

PowerShell:

```powershell
jar --create --file plain.jar --main-class NativeManifestProbe -C out .
```

This JAR **can be launched via `java -jar plain.jar`**, but its manifest **does not contain `Enable-Native-Access`**. It serves as the control group showing what happens when native access is blocked.

### 5.2. Second JAR: `native-enabled.jar` with a valid manifest

Create the UTF-8 text file **`native-access.mf`** (the trailing **blank line** is intentional):

```text
Manifest-Version: 1.0
Main-Class: NativeManifestProbe
Enable-Native-Access: ALL-UNNAMED

```

Then package it:

```bash
jar --create --file native-enabled.jar \
    --manifest native-access.mf \
    -C out .
```

PowerShell:

```powershell
jar --create --file native-enabled.jar --manifest native-access.mf -C out .
```

`jar` generates `META-INF/MANIFEST.MF` inside the archive. For the test to be meaningful, ensure **`Main-Class` and `Enable-Native-Access` appear in the main section** of the **final JAR that users actually run**, not merely in a template manifest ignored by the packaging step.

**Especially with build tools:** a *shade*, *fat jar*, *boot jar*, repackaging, or JAR-signing step can **regenerate the manifest**. Inspect the **final artifact**. Do not edit a signed JAR's manifest after signing and expect the signature to remain valid; if packaging changes, re-sign and re-verify in your release pipeline.

### 5.3. Test `java -jar` and compare results

Proactively pass `--illegal-native-access=deny` so the test **fails immediately** instead of relying on default warnings:

```bash
# Without attribute: blocked at the restricted method.
java --illegal-native-access=deny -jar plain.jar

# With attribute in executable JAR manifest: succeeds.
java --illegal-native-access=deny -jar native-enabled.jar
```

PowerShell uses the **exact same `java` commands**.

For `plain.jar`, expected initial output:

```text
Module type: ALL-UNNAMED
Native access enabled: false
```

Then the JVM throws **`IllegalCallerException`** when executing `reinterpret` (message/stack trace may vary by JDK). Do not misdiagnose this as a GC error, missing C library, or compiler bug.

For `native-enabled.jar`:

```text
Module type: ALL-UNNAMED
Native access enabled: true
Value: 42
```

**Key point:** **the manifest can grant permission even when the operator passes `--illegal-native-access=deny`**. `deny` does not forbid **already granted** modules; it forbids **unauthorized native access**. A future policy changing the default to deny will not force Java code changes if application packaging and permissions are configured accurately.

### 5.4. Test `java -cp`: same JAR, yet the manifest has no effect

Keep the exact same `native-enabled.jar` with its attribute, and **change only how it is launched**:

```bash
java --illegal-native-access=deny \
     -cp native-enabled.jar NativeManifestProbe
```

Output:

```text
Module type: ALL-UNNAMED
Native access enabled: false
```

Then the JVM throws `IllegalCallerException` at `reinterpret`. The reason is **not** a missing attribute in the JAR: this is a `-cp` launch, **not `java -jar`**; the executable JAR native-access attribute **is not applied by the launcher**.

To run via the classpath, you must pass the flag explicitly:

```bash
java --illegal-native-access=deny \
     --enable-native-access=ALL-UNNAMED \
     -cp native-enabled.jar NativeManifestProbe
```

Now `Native access enabled: true` and `Value: 42`. This test cleanly demonstrates the difference between **"JAR contains metadata"** and **"launcher reads metadata based on launch mode."**

### 5.5. Summary table of test results

| Artifact / invocation | `isNativeAccessEnabled()` | Restricted `reinterpret` under `deny` |
|---|---|---|
| `java --illegal-native-access=deny -jar plain.jar` | `false` | **Blocked: `IllegalCallerException`** |
| `java --illegal-native-access=deny -jar native-enabled.jar` | `true` | **Succeeds: `Value: 42`** |
| `java --illegal-native-access=deny -cp native-enabled.jar NativeManifestProbe` | `false` | **Blocked** |
| `java --illegal-native-access=deny --enable-native-access=ALL-UNNAMED -cp native-enabled.jar NativeManifestProbe` | `true` | **Succeeds** |
| `java -jar plain.jar` on JDK 25/27 default `warn` | `false` | **Usually runs, but with a warning** |
| `java -jar native-enabled.jar` on JDK 25/27 default `warn` | `true` | **Succeeds, no warning since permission is granted** |

Illustrative results apply to **JDK 25/27** with runtimes/providers obeying the restricted FFM method contract; in the future when the default switches to deny, the second-to-last row **will no longer work under default settings**. That is precisely why `deny` should be tested in CI now.

## 6. Dependency libraries: only the executable JAR's manifest takes effect

Suppose an application has this layout:

```text
app.jar                       # executable JAR with Main-Class
libs/
  database-native-driver.jar  # library calling JNI/FFM
  logging.jar
  helpers.jar
```

If `database-native-driver.jar` contains:

```text
Enable-Native-Access: ALL-UNNAMED
```

**loading this library as a dependency does not cause the launcher to grant permission automatically**. The JAR specification explicitly states this attribute is honored only on the **executable JAR launched with `-jar`**, not on every JAR present on the classpath.

Two valid deployment choices:

1. **Classpath application:** the application builder places `Enable-Native-Access: ALL-UNNAMED` in the **manifest of the final `app.jar`** if granting the entire classpath is acceptable.
2. **Launcher-controlled:** the deployer keeps the manifest ungranted and passes `--enable-native-access=ALL-UNNAMED` in the startup command/JVM options when needed; this is especially clear when the app runs via `-cp`, scripts, a service manager, or container entrypoints.

A dependency **cannot** elevate its own privileges simply by adding that manifest header to its own library JAR. In the spirit of **integrity by default**, opening the native boundary must be decided by the **application developer/deployer**, not silently enabled by a library author for every consumer.

### `-jar` does not automatically turn sibling JARs into dependencies

When running:

```bash
java -jar app.jar
```

the launcher relies on **`Class-Path` in the manifest** or a supported packaging/loader mechanism to locate external libraries. Merely placing `libs/*.jar` next to `app.jar` does not guarantee code is loaded. Moreover, `-jar` ignores the **user classpath** from `-cp` per launcher rules, so:

```bash
java -cp "libs/*" -jar app.jar
```

is **not** a reliable way to append JARs when running `-jar`. Use the manifest `Class-Path`, an executable fat JAR, or a tested classloading mechanism. Native access permission and **locating/loading dependencies** are **two independent problems**.

### The "merged manifest from dependency" trap

When using **Maven Shade**, **Gradle Shadow**, **Spring Boot repackage/bootJar**, or another bundling tool:

- Only the **final** JAR's `META-INF/MANIFEST.MF` matters for `java -jar`.
- Manifests **inside nested JARs** or separate dependencies **do not grant permissions**.
- If a build step overwrites the manifest, **re-configure it on the final artifact** rather than only on the source JAR.
- Verify the **actual launch mode** of the entrypoint: `java -jar` differs from `java -cp ... Main` or `java --module ...`.
- If using signed JARs, modifying metadata after signing invalidates the signature; sequence packaging, signing, and verification properly.

**Inspect the artifact**, not just build config files: inspect `META-INF/MANIFEST.MF` inside the final JAR using ZIP/JAR tools in a temp directory and verify the main section. `jar --list --file app.jar` confirms the manifest exists, **but does not display attribute values**; extract or read the manifest entry itself to inspect its contents.

## 7. Practical packaging with Maven/Gradle

### 7.1. Maven Jar Plugin — application configuration

For an application without a module descriptor and with `com.example.Main` as its entrypoint, an example configuration:

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-jar-plugin</artifactId>
      <configuration>
        <archive>
          <manifest>
            <mainClass>com.example.Main</mainClass>
          </manifest>
          <manifestEntries>
            <Enable-Native-Access>ALL-UNNAMED</Enable-Native-Access>
          </manifestEntries>
        </archive>
      </configuration>
    </plugin>
  </plugins>
</build>
```

The snippet above only illustrates **manifest configuration**, not a complete Maven `pom.xml` or dependencies. If the app uses **Shade/Repackage**, the final packaging plugin may overwrite the manifest; configure the attribute on the **exact plugin producing the executable artifact** and inspect the final `target/...jar`.

### 7.2. Gradle — manifest of the executable JAR task

**Gradle Groovy DSL** example:

```groovy
tasks.named('jar') {
    manifest {
        attributes(
            'Main-Class': 'com.example.Main',
            'Enable-Native-Access': 'ALL-UNNAMED'
        )
    }
}
```

If the application uses `bootJar` or `shadowJar`, **do not** assume the `jar` task config above applies to the final artifact. Configure the manifest on the **actual task used to package and ship**.

### 7.3. Granting via startup script/container

If you prefer not to bake permissions into the JAR by default, keep a normal manifest and declare flags explicitly in the entrypoint:

```bash
java --enable-native-access=ALL-UNNAMED \
     --illegal-native-access=deny \
     -jar app.jar
```

Note that JVM flags must appear **before `-jar`**; tokens appearing **after `app.jar`** are application arguments, no longer VM options.

**Alternative deployment options:** `JDK_JAVA_OPTIONS`, a Java argument file (`java @options.txt ...`), or `jlink --add-options` when building a custom runtime image can pass permissions through launcher config. None of these make a dependency's manifest take effect, and they must be managed as **deployment-level permission configuration**.

Setting `--enable-native-access` in `JDK_JAVA_OPTIONS` affects **every Java launcher invocation inheriting that environment variable**, so avoid setting it machine-wide if only one app needs native access. On CI machines running many test suites, prefer scoping env/arguments to the specific process.

## 8. Named modules: selective granting instead of ALL-UNNAMED

Because `ALL-UNNAMED` covers **every class on the classpath**, that grant scope may be too broad. For applications with dedicated native libraries, a better choice is **moving the library onto the module path** and allowing **only the named module needing permission**.

Suppose:

```text
mods/
  com.example.app.jar
  com.example.nativebridge.jar
  com.example.api.jar
```

`com.example.app` calls services/objects in `com.example.nativebridge`; the **bridge module** is the one calling `Linker.downcallHandle(...)` or declaring `native`. Then:

```bash
java --illegal-native-access=deny \
     --enable-native-access=com.example.nativebridge \
     --module-path mods \
     --module com.example.app/com.example.Main
```

**Do not grant `com.example.app` by default** merely because it contains `main`. Permission is checked against the **module owning the code performing the restricted operation**. Likewise, if both bridge and app execute restricted native operations, grant **both required modules**, without opening the entire app unnecessarily.

### Do automatic modules work?

A **non-modular JAR** placed on the module path is treated by Java as an **automatic module**. Once that module has a name such as `com.vendor.nativebridge` (from `Automatic-Module-Name` or the archive filename), you can run:

```bash
java --enable-native-access=com.vendor.nativebridge \
     --illegal-native-access=deny \
     --module-path mods \
     --module com.example.app/com.example.Main
```

**Condition:** `com.vendor.nativebridge` must be the **actual** module name in the resolved module graph; verify with `jar --describe-module --file vendor-native.jar` or `java --module-path mods --list-modules` once resolved. Do not confuse an **automatic module** with an **unnamed module**.

For stability across dependency updates, prefer libraries with **`module-info.class`** or at least a managed **`Automatic-Module-Name`**; do not rely on filename-derived module names if artifacts might be renamed on upgrade.

### Invalid approach: using the manifest to enable a named module

```text
# INVALID in an executable JAR:
Enable-Native-Access: com.example.nativebridge
```

The manifest does not allow selecting named modules. If you want fine-grained grants, pass **`--enable-native-access=com.example.nativebridge`** via the **JVM command, argument file, runtime image config, or equivalent module permission mechanism**.

If code creates a dynamic module layer itself, `ModuleLayer.Controller.enableNativeAccess(module)` can support specialized scenarios, though **the method itself is restricted** and requires the caller to already have native access. Do not use it as a way to grant unbounded permissions to arbitrary plugins.

## 9. `--illegal-native-access`: preparing before the default switches to deny

Since JDK 24, Oracle/OpenJDK provides a flag choosing **how unauthorized native access is handled**. On JDK 25/27, three modes exist:

| Mode | Behavior for **modules not granted native access** | When to use |
|---|---|---|
| `--illegal-native-access=allow` | Allows the operation and **prints no native-access policy warning**. | Only **temporarily in compatibility environments**; do not mask technical debt long-term. |
| `--illegal-native-access=warn` | Allows the operation but warns **on the first unauthorized native access in each module**. This is the **default in JDK 24–27**. | Monitor and discover dependencies using JNI/FFM; **does not mean permission is granted**. |
| `--illegal-native-access=deny` | **Throws `IllegalCallerException`** on unauthorized native access. | **Recommended for CI/integration tests now**, to be ready when a future JDK defaults to deny. |

`--illegal-native-access` is a **transitional option**; Oracle JDK 27 notes it will be **removed in a future release**, with the default shifting from warn to deny. Do not design long-term systems around `allow`/`warn` as an authorization mechanism; to comply properly, use `--enable-native-access` or a **valid manifest under the right launch mode**.

### Warnings are not compile errors

In `warn` mode, you may see messages such as:

```text
WARNING: A restricted method in java.lang.foreign.MemorySegment has been called
WARNING: java.lang.foreign.MemorySegment::reinterpret has been called by NativeManifestProbe in an unnamed module
WARNING: Use --enable-native-access=ALL-UNNAMED to avoid a warning
WARNING: Restricted methods will be blocked in a future release unless native access is enabled
```

**This illustrates the content, not a promise of identical wording across all JDKs.** Warnings go to **standard error** and may appear before/after stdout lines depending on buffering; do not rely on line ordering to prove anything. Per JEP 472, warnings in `warn` mode are capped per module, not necessarily emitted for **every** restricted method call.

### Do not confuse mode with actual permission

| Setting | `Module.isNativeAccessEnabled()` in ungranted module | Restricted call |
|---|---|---|
| Only `--illegal-native-access=allow` | `false` | Runs **due to permissive policy** |
| Only `--illegal-native-access=warn` | `false` | Runs with **warning** |
| `--illegal-native-access=deny` | `false` | **`IllegalCallerException`** |
| `--enable-native-access=ALL-UNNAMED` for classpath | `true` | Permitted, even under `deny` |
| `Enable-Native-Access: ALL-UNNAMED` via `java -jar` | `true` for unnamed modules | Permitted, even under `deny` |

**Conceptual precedence:** `--enable-native-access` and a valid manifest **grant permission**; `--illegal-native-access` only dictates what happens **when permission is absent**. You do not need to combine `allow` with the manifest for it to work.

### Is JNI handled the same way as FFM?

**Yes in terms of permission model**, though check points differ:

- **JNI:** calling `System.loadLibrary`/`System.load` or `Runtime.loadLibrary`/`Runtime.load` requires permission; **binding a native method declared in a module** is also restricted.
- **FFM:** methods **marked restricted** follow the same policy, such as `SymbolLookup.libraryLookup(...)`, `MemorySegment.reinterpret(...)`, and `Linker.downcallHandle(...)`.
- Calling a **normal** Java method that internally uses JNI can trigger checks against the **library's module**; the outermost caller module is not always the one needing permission.

**Practical example:** `com.example.app` calls `com.example.nativebridge.NativeClient.process()`; `NativeClient` calls `System.loadLibrary(...)` or declares `native long compute(...)`. In that case, enable native access for **`com.example.nativebridge`**, not just `com.example.app`. This explains why an app that enabled access on its main module still receives warnings from a dependency module.

## 10. Finding code needing native access: `jnativescan` and JFR

Do not resolve warnings by enabling `ALL-UNNAMED` globally before knowing which library actually needs permission. Starting in JDK 24, **`jnativescan`** **statically analyzes** JARs for restricted calls and native method declarations.

### 10.1. Scanning the example in this lesson

```bash
jnativescan --class-path native-enabled.jar
```

Output lists JARs/classes/methods referencing restricted APIs, including:

```text
NativeManifestProbe::main(String[])void references restricted methods:
    java.lang.foreign.MemorySegment::reinterpret(long)MemorySegment
```

This is a **condensed excerpt for readability**, not necessarily identical to every JDK's tree formatting. To list **only the modules needing native access**:

```bash
jnativescan --class-path native-enabled.jar --print-native-access
```

Expected output:

```text
ALL-UNNAMED
```

Code in the JAR is scanned as classpath code, hence `ALL-UNNAMED`; it **does not** indicate whether a manifest exists or applies, only **which modules contain potentially native-using code**.

### 10.2. When the app uses the module path

```bash
jnativescan --module-path mods \
            --add-modules com.example.app \
            --print-native-access
```

`--add-modules` selects roots to scan, distinct from `--module-path` where modules reside. The tool inspects statically reachable dependencies and service providers per its rules. Use the reported module names to craft a **more precise** `--enable-native-access=name1,name2`.

**Limitations:** static scans **cannot guarantee detection of all behavior** arising via reflection, dynamic class loading, runtime-generated code, JNI invoked from native callbacks, or late-loaded plugins. Always combine with **runtime testing under `deny`**, rarely used business paths, and actual shipped libraries.

### 10.3. JFR: library loads and runtime causes

JDK Flight Recorder provides **`jdk.NativeLibraryLoad`** and **`jdk.NativeLibraryUnload`** events to observe certain native library load/unload operations. JFR can be used in permitted environments to identify dependencies and load timing:

```bash
java -XX:StartFlightRecording=filename=native.jfr,settings=default,dumponexit=true \
     -jar app.jar

jfr print --events jdk.NativeLibraryLoad,jdk.NativeLibraryUnload native.jfr
```

Some events do not appear if the operation never occurred or the recording profile disables them. **Because `NativeManifestProbe` only uses FFM's restricted `reinterpret` without loading an external library**, JFR `NativeLibraryLoad` will not necessarily record an event from the program. And JFR does not replace `jnativescan`/`deny` for checking all restricted calls.

**Data sensitivity:** logs/JFR files can contain library paths, process args, stack traces, and internal metadata. Collect according to access and retention policies; do not upload production dumps publicly just to ask why a warning appeared.

## 11. Things the manifest does **not** do for the application

**`Enable-Native-Access: ALL-UNNAMED` is a permission declaration, not a library bundling tool.**

| Misconception | Reality | What must still be done |
|---|---|---|
| "The manifest automatically bundles `libfoo.so` or `foo.dll` into the JAR." | **No.** It does not package native binaries. | Distribute the right native library per OS/CPU, verify architecture and licensing. |
| "Once granted, `System.loadLibrary("foo")` always succeeds." | **No.** `UnsatisfiedLinkError` can still occur from missing libraries, wrong ABI/arch, or missing dependencies. | Configure library search paths/symbol resolution per design and platform. |
| "The manifest grants Java code on the module path." | **No.** It only grants `ALL-UNNAMED` when run via `java -jar`. | Named modules must be listed by name in `--enable-native-access`. |
| "A library JAR on the classpath enables permission via its own manifest." | **No.** Only the **executable JAR** launcher honors this attribute in `-jar` mode. | Configure the final JAR or application-controlled JVM launcher. |
| "`--add-opens` is equivalent to `--enable-native-access`." | **No.** `--add-opens` handles reflective access to packages, not JNI/FFM restricted methods. | Grant native access separately and keep reflection restricted separately. |
| "`--enable-preview` removes native warnings." | **No.** Preview is a separate language/API mechanism; native access is not a preview permission. | Use `--enable-native-access` with the right scope. |
| "Native access certifies C/C++ code is safe." | **No.** Wrong ABIs, use-after-free, buffer overflows, and races can still crash the process. | Review, fuzz/test native interfaces, validate inputs, and use proper diagnostics. |
| "`--illegal-native-access=allow` is the root-cause fix." | **No.** It merely hides/downgrades handling of ungranted behavior. | Identify modules needing permission and configure grants deliberately. |

### Risks of `ALL-UNNAMED`

Because **all code on the classpath** belongs to one or more unnamed modules, an executable JAR with:

```text
Enable-Native-Access: ALL-UNNAMED
```

can allow **even third-party plugins/dependencies** in the same JVM to perform restricted native operations, not just the library you intended. That is an **integrity trade-off**. The manifest is convenient when the app consciously accepts this scope; for tighter scoping, **modularize the native library** and use named-module permissions.

**Do not make `ALL-UNNAMED` the default instruction for all Java apps.** Only add the attribute when there is a confirmed real need, the libraries are trusted, and the deployer understands the grant scope.

## 12. Diagnosing common errors

| Symptom | Cause to investigate | Verification and fix |
|---|---|---|
| `java -jar native-enabled.jar` runs, yet `java -cp native-enabled.jar NativeManifestProbe` fails with `IllegalCallerException`. | `-cp` **does not apply** `-jar` manifest launcher attributes. | Use `-jar` or pass `--enable-native-access=ALL-UNNAMED` on the JVM launcher. |
| `java -jar app.jar` warns even though library `native-lib.jar`'s manifest enables native access. | A **dependency's** manifest is not used to grant permissions. | Put the attribute in the manifest of the **final executable `app.jar`** or configure the command line. |
| `--illegal-native-access=deny` throws despite granting `com.example.app`. | The restricted operation is actually called in **another module** (e.g., `com.example.nativebridge`). | Check the warning/caller module, `jnativescan`, and `Module.getName()`; grant the right module. |
| `nativeAccessEnabled=false` for a JAR containing `Enable-Native-Access`. | Launched via `-cp`/`-m`; attribute is not in the main manifest or repackaging overwrote it. | Check launch mode; open the **final artifact's** manifest and inspect the main section. |
| Launcher rejects `Enable-Native-Access: com.example.foo`. | Manifest value **may only be `ALL-UNNAMED`**. | Pass `--enable-native-access=com.example.foo` on the command line for named modules. |
| `UnsatisfiedLinkError: no xyz in java.library.path` even with native access enabled. | Native library not found or binary/dependencies wrong for platform. | Check `.so`/`.dll`/`.dylib` distribution, paths, architecture, and system libraries. |
| `IllegalCallerException` occurs when calling FFM `MemorySegment.reinterpret`, yet `Arena.allocate` works. | These are **two APIs with different restriction levels**. | Do not treat off-heap allocation success as proof that native access is enabled. |
| JAR builds cleanly, yet `java -jar` reports no main manifest attribute. | Missing `Main-Class`, or JAR was built as a plain library. | Add `Main-Class` properly to the main manifest and verify class name/bytecode path. |
| Build tool reports manifest is correct, yet JAR in `dist/` lacks the attribute. | Artifact passed through **shade, shadow, bootJar, or repackage** overwriting the manifest. | Configure the plugin producing the final file; inspect the actual deployed file. |
| Multiple similar warnings on JDK 24/25/27. | One or more modules call restricted operations without grants. | Run `jnativescan`, enable `deny` in tests; do not downgrade to `allow` by default. |
| JAR runs on JDK 27 but fails on JDK 21. | Likely bytecode/API/FFM version mismatch, not manifest native access. | Check `java -version` and `--release` target; fix compatibility separately. |

### Easy confusion between classpath and module path

A pure Java library named `native-driver-1.0.jar` can be:

1. On the **classpath**: its classes live in an unnamed module → if granted, `ALL-UNNAMED` permits it.
2. On the **module path**: if resolved as an automatic module, it has its **own module name** → an executable JAR's manifest run with `-jar` does not grant native access to that named module.
3. Packaged inside a **custom runtime image**: module names, launcher options, and classloading depend on how the image was created.

Thus **a packaging change alone** can alter **permission scope**, even with identical library bytecode. Whenever switching from `-jar` to `-m`, from a plain JAR to a modular JAR, or changing framework launchers, re-run native access tests.

### Verifying conditions systematically

```text
Restricted JNI/FFM operation blocked?
       │
       ├── No → does code really use a restricted operation?
       │           ├── No → no native-access permission needed
       │           └── Yes → check warn/allow mode and caller module
       │
       └── Yes
            │
            ├── Caller in unnamed module?
            │       ├── Running java -jar executable JAR?
            │       │      ├── Yes → final manifest: ALL-UNNAMED?
            │       │      └── No  → flag --enable-native-access=ALL-UNNAMED
            │       └── Check dependencies/class loaders and launch mode
            │
            └── Caller in named module?
                    └── Grant using exact module name
                         via --enable-native-access=module.name
```

## 13. Production deployment: manifest or launcher options?

| Criterion | Executable JAR manifest | `--enable-native-access` in launcher | Named-module permission |
|---|---|---|---|
| Simplicity for `java -jar` users | **Very convenient** | Requires adding option to command/script | Requires packaging module path |
| Running `java -cp` | **No effect** | **Works** | Depends on module usage |
| Running `java -m` | **No effect** | **Works** if required modules are listed | **Works**, controlled per module |
| Permission scope | **All unnamed modules** | Can choose `ALL-UNNAMED` or module names | **Individual selected named modules** |
| Portability across startup methods | Depends on **`-jar`** | Explicit via entrypoint config | Depends on stable module graph |
| Can be rewritten by build tools | **Yes**, when repackaging JARs | Independent of manifest | Independent of manifest |
| Suitable for libraries shared by many apps | **Should not rely on it** | **Application owner** decides | Usually better controlled |
| Reviewing permissions in CI | Check final manifest + run `-jar` under `deny` | Review startup config + run under `deny` | Scan module names + run under `deny` |

**How to choose:**

- If the app is **an executable JAR using the classpath**, all dependencies are trusted, and native access is genuinely required, manifest `Enable-Native-Access: ALL-UNNAMED` is a **valid, easy-to-operate** option.
- If operators use **scripts, `-cp`, container launchers, test runners, service managers, or automation** with varied launch methods, explicit JVM flags are **more predictable** than a manifest.
- If only specific libraries need native access, or you want **least privilege**, move native libraries onto **named modules/automatic modules** with controlled names and grant selectively.
- If the product **uses neither JNI nor restricted FFM**, **do not** add any native-access enablement "just in case."

### Native access is not a per-feature security filter

The JVM grants permission **per module**, not per JNI method, per native library, or per domain name. Adding `Enable-Native-Access: ALL-UNNAMED` to a JAR means **all unnamed code** in the process can perform restricted operations, with no way to allow only one specific `System.loadLibrary("foo")`.

In environments with untrusted plugins, code running in the same JVM after `ALL-UNNAMED` is granted can invoke native interop to the extent allowed. You must still enforce **dependency provenance, plugin loading controls, signing, supply chain security, OS/container sandboxing, and process permissions**; Java native permissions do not replace those defenses.

## 14. CI checklist and upgrade workflow from Java 24

### 14.1. Recommended technical steps

- [ ] **Pin JDK version/vendor** in the pipeline: run `java -version` and `javac -version`, ensuring the JDK supports the APIs the app requires.
- [ ] **Scan dependencies**: `jnativescan --class-path ...` or `jnativescan --module-path ... --add-modules ...`; record caller modules needing native access.
- [ ] **Identify actual launch mode** in production: `-jar`, `-cp`, named module, custom runtime, container entrypoint, or framework launcher.
- [ ] **Choose appropriate scope**: manifest only for `-jar` classpath, or startup flags for named modules/`ALL-UNNAMED` based on least-privilege review.
- [ ] **Verify manifest after packaging**: exact `Main-Class`, `Enable-Native-Access: ALL-UNNAMED` in main section; no unsupported values and not overwritten by shade/repackage.
- [ ] **Create a control test**: running `plain.jar` with `--illegal-native-access=deny` must **fail** at the restricted call, not from unrelated errors.
- [ ] **Verify release artifact**: running the manifest-enabled executable JAR under `deny` must **pass**, with no unauthorized native access warnings.
- [ ] **Test `-cp`**: the same JAR run via classpath must not receive manifest permission; if production uses `-cp`, explicit flags are required.
- [ ] **Verify named modules**: identify modules **actually declaring native methods/calling restricted APIs**, granting only those modules.
- [ ] **Run integration tests** with real OS/CPU/container native libraries, exercising infrequently used business flows rather than startup smoke tests alone.
- [ ] **Future-proof** with `--illegal-native-access=deny` on supported JDKs, not relying on default `warn` lasting forever.
- [ ] **Monitor production**: native library errors, crash logs, error rates, system metrics; protect logs/JFR per data policy.

### 14.2. Errors in other categories not solved by native access

If `Enable-Native-Access` is enabled yet failures persist:

- **`UnsupportedClassVersionError`** → target bytecode is newer than the runtime.
- **`ClassNotFoundException` / `NoClassDefFoundError`** → classpath/module path/class loader issue.
- **`UnsatisfiedLinkError`** → missing or mismatched JNI symbol or native library.
- **`InaccessibleObjectException`** → module encapsulation/reflection (`--add-opens` in some cases), **not** native access permission.
- **`WrongMethodTypeException`**, native crash, or memory corruption when using FFM → wrong signature/layout/ABI; enabling permission **does not fix** a broken contract.

Accurate classification avoids "fixing" bugs by widening permissions overly broadly. In production, changing a JVM flag should undergo security review and have a rollback procedure.

### 14.3. Connection to Java 24 and newer JDKs

| Version / feature | Current status | Relevance to this lesson |
|---|---|---|
| **JEP 472** — governing JNI via native-access policy | **Final in JDK 24**, still applies in JDK 25/27. | Warnings/deny states and permission grants are real operational requirements. |
| **FFM API** (`java.lang.foreign`) | **Standard since JDK 22** via JEP 454. | Restricted methods are part of the standard API, no preview needed; native permission required only for restricted calls. |
| **`Enable-Native-Access: ALL-UNNAMED` manifest** | Still supported by the **JDK 25/27 JAR specification**. | Only for **`java -jar` executable JARs**, cannot select named modules. |
| **`--illegal-native-access=warn`** | Default in **JDK 24–27**, but a transitional state. | **Do not** design long-term systems around "warns and keeps running." |
| **`--illegal-native-access=deny`** | Available for testing today, expected to become default in a future JDK. | Use in CI to confirm applications/manifests actually grant the needed permissions. |
| **Scoped Values, Stream Gatherers, Class-File API, AOT, ML-KEM** | Have their own final/preview milestones. | Do not alter manifest native access limits; evaluate each feature independently. |

Thus, **no legacy JVM flags or Java 24 preview flags are required** to declare this manifest header. This lesson does not teach `--illegal-native-access=allow` as a "new solution"; instead it teaches **scoped grants, `deny`-mode testing, and readiness for future JVM integrity protections**.

## 15. Self-check exercises and discussion questions

### Exercise 1 — Proving the `-jar` boundary

Build two artifacts from `NativeManifestProbe.java`:

1. `plain.jar` with `Main-Class` but without `Enable-Native-Access`.
2. `native-enabled.jar` with both `Main-Class` and `Enable-Native-Access: ALL-UNNAMED`.

Run each artifact with `--illegal-native-access=deny` using `-jar`; record `isNativeAccessEnabled()`, exit code, and whether the restricted call succeeds. Then run `native-enabled.jar` using `-cp`, without changing bytecode.

**Question:** Why does the last run throw `IllegalCallerException` even though the JAR still contains the metadata? Which launcher limitation does this demonstrate?

### Exercise 2 — Identifying valid manifest values

Among the following lines, which one is accepted as a **main attribute** of an executable JAR?

```text
A. Enable-Native-Access: ALL-UNNAMED
B. Enable-Native-Access: com.example.native
C. Enable-Native-Access: ALL-UNNAMED,com.example.native
D. Enable-Native-Access: true
```

**Answer:** **A**. To grant permission to `com.example.native`, pass **`--enable-native-access=com.example.native`** to the JVM launcher; do not put module names in the manifest.

### Exercise 3 — Finding the true caller module

An application has two modules:

```text
com.example.app
  └── calls com.vendor.nativebridge.Client.run()
         └── calls System.loadLibrary("vendor")
```

With `--illegal-native-access=deny`, the application throws `IllegalCallerException` even when run as:

```bash
java --enable-native-access=com.example.app \
     --illegal-native-access=deny \
     -p mods -m com.example.app/com.example.Main
```

**Question:** which module should you inspect first and why? **Hint:** Module **`com.vendor.nativebridge`** executes the restricted operation, not the high-level service module calling it. Change `--enable-native-access` to the exact name of the module containing the native boundary and retry.

### Exercise 4 — Distinguishing permission scopes

Evaluate three decisions from a **least privilege** perspective:

- Adding `Enable-Native-Access: ALL-UNNAMED` to a JAR running alongside multiple third-party plugins.
- Adding `--enable-native-access=ALL-UNNAMED` to `JDK_JAVA_OPTIONS` across all processes on a build machine.
- Moving only the native bridge library onto the module path and granting `--enable-native-access=com.vendor.nativebridge` specifically for the app needing it.

**Hint:** the third option generally has a narrower, clearer scope; the first two can be acceptable when explicitly evaluated, but easily grant **broader permissions than needed**.

### Exercise 5 — Upgrading from JDK 24 to JDK 27

An executable JAR uses JNI, currently runs on JDK 24, and logs warnings. On JDK 27, the team wants to eliminate warnings and prepare for when the JVM defaults to `deny`.

Plan the sequence: run `jnativescan` → identify launch mode → configure permissions → package final JAR → test `--illegal-native-access=deny` → exercise real JNI paths → verify OS/native binary compatibility. **Do not** switch to `allow` and declare migration complete.

### Knowledge check questions

1. Does `Enable-Native-Access` in a manifest apply when running `java -jar` or `java -cp`? Why?
2. Why is `com.example.app` valid with `--enable-native-access` on the command line yet **invalid** in a manifest?
3. If a JAR contains `module-info.class` and is run with `java -jar`, what kind of module does the main class belong to?
4. Does a plain JAR placed on the module path still belong to `ALL-UNNAMED`? Why or why not?
5. Do `--illegal-native-access=warn` and `--enable-native-access=ALL-UNNAMED` mean the same thing?
6. When `--illegal-native-access=deny` causes `IllegalCallerException`, is switching to `allow` a sustainable long-term fix?
7. Why is `Linker.nativeLinker()` alone insufficient as a native access permission probe on JDK 25/27, whereas `MemorySegment.reinterpret(...)` works?
8. If `System.loadLibrary("foo")` still throws `UnsatisfiedLinkError` after enabling native access, list at least three non-permission causes.
9. If a dependency library's manifest includes `Enable-Native-Access`, why should the application not assume permission is automatically granted at runtime?
10. Why does `jnativescan` only detect **potential** native code usage and need to be paired with runtime tests?
11. With `-jar`, should `--illegal-native-access=deny` be placed before or after `app.jar`? Why?
12. Why should the manifest of the final artifact from `bootJar`, `shade`, or `shadowJar` be re-verified even if the `jar` task config was correct?

## 16. Official sources and verification references

- [OpenJDK — JEP 472: Prepare to Restrict the Use of JNI](https://openjdk.org/jeps/472): native access policy since **Java 24**, unified JNI/FFM, manifest `Enable-Native-Access: ALL-UNNAMED`, value restrictions, and warn → deny roadmap.
- [Oracle — JAR File Specification, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/jar/jar.html): `Main-Class`, main attributes, `Enable-Native-Access`, and the `java -jar`-only rule.
- [Oracle — JAR File Specification, JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/jar/jar.html): confirms the **`ALL-UNNAMED`** limit and launcher scope of the attribute still apply.
- [Oracle — Restricted Methods, JDK 27](https://docs.oracle.com/en/java/javase/27/core/restricted-methods.html): restricted FFM methods, enabling access, named/unnamed modules, and `--illegal-native-access`.
- [Oracle — `java` Command, JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): syntax for `--enable-native-access`, `--illegal-native-access`, `--module-path`, `-jar`, and `-cp`.
- [Oracle — `java` Command, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): verifies identical behavior in JDK 25 LTS.
- [Oracle — Migrating from JDK 8 to Later Releases, JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html): native access restrictions, JNI, warnings, and preparing to switch to `deny`.
- [Oracle — `Module.isNativeAccessEnabled()`, JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Module.html): inspecting a module's native permission state.
- [Oracle — `MemorySegment.reinterpret(long)`, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/foreign/MemorySegment.html): restricted method used in the example; risks of changing bounds arbitrarily.
- [Oracle — `Linker`, JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/Linker.html): distinguishes unrestricted `nativeLinker` from restricted `downcallHandle`/`upcallStub`.
- [Oracle — `jnativescan`, JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jnativescan.html): scanning JARs, `--class-path`, `--module-path`, and `--print-native-access`.
- [OpenJDK — JEP 454: Foreign Function & Memory API](https://openjdk.org/jeps/454): FFM API standard since Java 22, not a preview feature in JDK 24/25/27.
- [Oracle — `jar` Command, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jar.html): `--create`, `--main-class`, and `--manifest` options to build executable JARs.
- [Oracle — `jlink` Command, JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jlink.html): `--add-options` used when building custom runtime images with appropriate launcher options.

**Key takeaway:** `Enable-Native-Access: ALL-UNNAMED` in the **main manifest** is honored by the **Java launcher** only when running **`java -jar executable.jar`**; it grants permission to **all code on the classpath**, does not grant named modules, does not activate dependency manifests, and does not bundle native libraries. On JDK 25/27, use **`--illegal-native-access=deny` to test** compatibility with future JVM protections. When narrowing grants is needed, pass `--enable-native-access=module.name` for the exact named module calling JNI/restricted FFM APIs, instead of opening `ALL-UNNAMED` by default for every application.
