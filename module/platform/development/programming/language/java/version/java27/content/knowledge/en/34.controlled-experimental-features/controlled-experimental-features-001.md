# Verifying the Actual Preview and Incubator List of Each Java 27 Build

When an article introduces a feature as "new in Java 27", you cannot immediately conclude that the feature is **already stable**, present in **every JDK 27 distribution**, or usable without configuration. In Java, a **preview** is a feature provided to gather feedback before deciding whether it becomes permanent; an **incubator** is an experimental API/module that may change or be removed in future releases. A **custom JDK runtime image** might not even contain an incubator module mentioned in the official Java 27 documentation.

This lesson belongs to the **Controlled Experimental Features** chapter of the **JAVA_VERSION_JAVA27 — Java 27 and Related Knowledge** module. The goal is to **verify the actual list on the exact build being compiled and run**, without treating experimental examples as advice for production deployment. The content prioritizes mechanisms still valid in Java 27, cross-referencing official JDK sources and repeatable verification commands, rather than relying on preview/incubator lists from older Java versions.

After this lesson, you will be able to:

- Distinguish between a **preview language feature**, **preview API**, **preview VM feature**, **incubating module**, and **final/stable API**.
- Understand the **Oracle JDK 27 GA baseline**: four preview features and one incubator; and know why this is not yet proof for your own runtime image.
- Inspect the **vendor, version, build, whether it is a full JDK or a stripped runtime image**, and which modules are actually packaged.
- Use `java --list-modules`, `java --describe-module`, `ModuleFinder.ofSystem()`, the preview API list, JLS/JVMS, and release notes to produce an audit inventory.
- Accurately distinguish `--enable-preview` from `--add-modules jdk.incubator.vector`, at both compile time and runtime.
- Build a CI workflow and risk acceptance decision process before depending on unstable features.

## 1. Why verify on each build?

For example, a development team reads an article about the **Vector API** and adds imports from `jdk.incubator.vector`. On a full JDK 27, that module may be present. However, the image used in production built with `jlink` might **not contain** this module. As a result, the source builds on a developer's machine but fails to run as expected on the deployment image.

Another case: code using a **preview language feature** compiles with JDK 27 and `--enable-preview`. Later, the pipeline switches to a different JDK release without re-checking the specification. The same syntax may have changed, become final, or been removed; a class file depending on preview features of **release 27** also cannot automatically run on every other release.

Therefore, three **separate** questions must be answered:

1. **What does the release specification say?** Which features does Java SE/JDK 27 define as preview or incubating?
2. **What is in the build/image on the machine?** What are the actual vendor, version, build number, module system image, and toolchain?
3. **What has the application used and enabled?** Do the source, bytecode, module dependencies, compiler/runtime flags, and build configuration match the two answers above?

```mermaid
flowchart TD
    A["Release spec / JEP / Preview List"] --> D["Cross-check evidence"]
    B["JDK vendor + version + build + system modules"] --> D
    C["Source + class files + compiler/runtime flags"] --> D
    D --> E{"Matches Java 27 and deployment image?"}
    E -->|Yes| F["Allow experiment under controlled policy"]
    E -->|No| G["BLOCK / fix configuration / remove dependency"]
    F --> H["Record owner, expiry, migration path"]
```

**There is no single standard Java command** that can automatically list all preview language features, preview APIs, and incubating modules across every vendor/build, along with a conclusion on which ones the application already uses. You must combine **specification documentation + binary image inventory + source/dependency analysis + test execution**.

## 2. Five concepts easily confused

| Category | Practical definition | How to detect | How to use |
|---|---|---|---|
| **Preview language feature** | Language syntax/rules specified and implemented, but not yet final | JLS preview specs, release JEPs, `javac` diagnostics | `--enable-preview` with the current source/release |
| **Preview API** | APIs in the `java.*`/`javax.*` ecosystem marked PREVIEW | Java SE 27 API **Preview List**, class/method Javadoc | Requires appropriate preview configuration and acceptance of change |
| **Preview VM feature** | JVM feature defined as preview by the JVMS | JVMS of the **exact release** | Depends on the corresponding preview policy |
| **Incubating module** | Experimental JDK module/API, outside Java SE stability guarantees | JEP, module-summary, `java --list-modules` | Module resolution, typically `--add-modules` |
| **Stable/final API** | API officially standardized in the release | Javadoc without PREVIEW/Incubating tags; release notes | Use under the normal API contract |

In particular, a **restricted method** (for example, certain FFM methods requiring `--enable-native-access`) is **not** synonymous with preview/incubator. An **experimental JVM flag** (a flag marked experimental with its own unlock policy) is also **not** a preview language/API JEP. Avoid summing distinct categories together to produce a misleading "total number of Java 27 experimental features".

### 2.1. Preview does not mean "buggy or unusable"

Under the JEP process, a preview feature is fully specified and implemented for that release, but **has no guarantee that the API/syntax will remain unchanged** in the next release. This differs from ad-hoc experiments lacking a specification. Its primary purpose is to let the community try it out and provide feedback.

### 2.2. An incubating module does not automatically become stable after multiple appearances

A module can remain in incubator status across multiple releases. **The number of incubator rounds does not automatically create a stability guarantee.** Only when an official release announces that it is finalized or changes its status can you drop the corresponding verification process.

## 3. Reference baseline: Java 27 GA list

According to the **Oracle JDK 27 Release Notes (September 15, 2026)**, Java SE 27 documentation, and the corresponding JEPs, the Java 27 release has **four preview features** and **one incubator feature**:

| JEP ID | Feature name in Java 27 | Classification in Java 27 | Example API / identifier |
|---|---|---|---|
| **JEP 532** | Primitive Types in Patterns, `instanceof`, and `switch` (**fifth preview**) | **Preview language** | Primitive type patterns and extended `instanceof`/`switch` |
| **JEP 531** | Lazy Constants (**third preview**) | **Preview API** | `java.lang.LazyConstant`; `List.ofLazy`, `Map.ofLazy`, `Set.ofLazy` |
| **JEP 533** | Structured Concurrency (**seventh preview**) | **Preview API** | `java.util.concurrent.StructuredTaskScope` |
| **JEP 538** | PEM Encodings of Cryptographic Objects (**third preview**) | **Preview API** | `java.security.PEM`, `PEMEncoder`, `PEMDecoder`, `BinaryEncodable` |
| **JEP 537** | Vector API (**twelfth incubator**) | **Incubating module** | `jdk.incubator.vector` |

The ordinals "fifth", "third", "seventh", and "twelfth" are **preview/incubator round numbers**, not API version numbers or requirements to enable more flags.

**Java SE 27 defines no preview VM features** under JVMS §1.5.2. That does not mean HotSpot has no experimental VM options; it is simply the conclusion within the **JVM specification's preview feature classification**.

**Scope of the list:** the table is a **GA release inventory**, not an exhaustive listing of every preview method. The Preview API List contains multiple classes, interfaces, and methods marked PREVIEW across the three groups **Lazy Constants / Structured Concurrency / PEM Encodings**; the table does not claim each group has only a single API.

### 3.1. Examples not to mislabel as Java 27 preview

- **Virtual threads** became a final feature in Java 21.
- **Foreign Function & Memory API (FFM)** was finalized in Java 22, though certain native operations remain *restricted* and require separate permission.
- **`ScopedValue`** became a final API in Java 25.
- Do not take features that were in preview in **Java 23/24/25/26** and label them as preview in Java 27 by default.

These examples are solely to **distinguish current status**, not to reuse old preview implementations as guidance.

## 4. Priority order for evidence sources

To avoid mixing official GA releases, early-access builds, and custom builds:

1. **Java SE 27 Specification and JVMS/JLS:** determines preview language and preview VM features.
2. **Java SE 27 API Preview List:** pinpoints **which APIs still carry the PREVIEW label**.
3. **Oracle/OpenJDK JDK 27 release notes + release JEPs:** identifies feature names, statuses, JEP IDs, and incubator modules.
4. **Java SE 27 JDK API module summary:** e.g., `jdk.incubator.vector` marked as incubating.
5. **Execution results from the exact target JDK/image binary:** module names, vendor, runtime build, compile/run behavior.
6. **Application repository/build/deployment:** actual usage sites, dependencies, and compile/runtime flags.

Do not use an older article as the authoritative source for **current status**. Links to `download.java.net/java/early_access/...` may point to **EA documentation or separate Valhalla branches**, not the GA specification matching the running image. For Java 27 GA, prefer release documentation URLs such as `docs.oracle.com/en/java/javase/27/...` and the specific JDK build you have identified.

**Subtle point:** release documentation is the standard for **defined features**, while the runtime binary tells you **which modules are present and their concrete behavior**. A binary missing an incubator module does not change Java 27's JEP list; it tells you **that particular image does not package that module**.

## 5. Recording the identity of the verified build

Do not record a report with only a "Java 27" label. At a minimum, record:

| Field | Example / source |
|---|---|
| Java feature version | `27` |
| Vendor/distribution | Oracle/OpenJDK or the actual provider of the image |
| Full runtime version/build | `java --version` output, e.g., GA base build `27+35` |
| Compiler version | `javac --version` |
| Image type | Full JDK, JRE/runtime image, or custom `jlink` image |
| OS/architecture | e.g., Linux x86_64 or Windows ARM64 depending on environment |
| JDK binary source/digest | Artifact path and checksum from a trusted channel |
| Compile/run options | `--enable-preview` and `--add-modules` flags used |
| Verification timestamp | Inventory execution date, CI/build job, and environment |

The **Oracle JDK 27 GA release notes** describe the base GA build as **`27+35`**. This is a **reference example**, not an assertion that every JDK 27 in use has that exact full version; update releases, vendor builds, and custom images may carry different values.

### 5.1. OS-independent commands

In a shell pointing to the **exact target JDK 27**:

```bash
java --version
javac --version
java --list-modules
```

You must verify that the tools actually come from the **same installation**. A machine with multiple JDKs may have `java` on `PATH` pointing to a different installation than `javac`. If you know the path to the target JDK, invoke `$JAVA_HOME/bin/java` and `$JAVA_HOME/bin/javac` directly instead of unqualified command names on Linux/macOS.

PowerShell example on Windows, when `JAVA_HOME` points to the right JDK:

```powershell
& "$env:JAVA_HOME\bin\java.exe" --version
& "$env:JAVA_HOME\bin\javac.exe" --version
& "$env:JAVA_HOME\bin\java.exe" --list-modules
```

Conclusions about "having module X" are valid only for the binary/image executed in those commands, not for all other Java 27 images.

## 6. Listing incubator modules actually present in the runtime image

For a full Oracle JDK 27 GA installation, the announced incubator is:

```text
jdk.incubator.vector
```

In a POSIX shell:

```bash
java --list-modules | grep '^jdk\.incubator\.'
java --describe-module jdk.incubator.vector
```

In PowerShell:

```powershell
java --list-modules | Select-String '^jdk[.]incubator[.]'
java --describe-module jdk.incubator.vector
```

**Inspect both outputs:**

- If `--list-modules` includes `jdk.incubator.vector@...`, the module **is present in the system module image**.
- If `--describe-module jdk.incubator.vector` succeeds, you can inspect the module descriptor and its exported packages.
- If the command reports the module is not found, the **current runtime image** lacks the module; do not jump to the conclusion that all of Java 27 has removed the Vector API.
- Merely seeing the module in the list **does not mean the module is resolved in the boot layer of a specific application**.

**Do not use** `java --enable-preview` to "enable the Vector API": this incubator requires **module resolution**; the preview flag **does not replace** `--add-modules`.

### 6.1. Present in the image vs. already resolved

```mermaid
flowchart LR
    A["System module image"] --> B{"Has jdk.incubator.vector?"}
    B -->|No| C["Cannot resolve module; need appropriate image/JDK"]
    B -->|Yes| D{"Has the application resolved it?"}
    D -->|No| E["Need --add-modules or proper requires"]
    D -->|Yes| F["API accessible according to module readability"]
```

Classpath applications typically need `--add-modules jdk.incubator.vector` at both compile time and runtime. A **named module** application with `requires jdk.incubator.vector;` creates a dependency in the module graph; you still must ensure the module exists in the runtime image.

## 7. Java example using only stable APIs to inventory an image

The following program **uses no preview or incubator APIs**, so it can serve as a preflight check before enabling experiments.

Create `BuildInventory.java`:

```java
import java.lang.module.ModuleFinder;
import java.lang.module.ModuleReference;
import java.util.Comparator;

public class BuildInventory {
    public static void main(String[] args) {
        Runtime.Version version = Runtime.version();
        ModuleFinder image = ModuleFinder.ofSystem();

        System.out.println("Feature version: " + version.feature());
        System.out.println("Full runtime version: " + version);
        System.out.println("Vendor: " + System.getProperty("java.vendor"));
        System.out.println("VM: " + System.getProperty("java.vm.name"));
        System.out.println("Architecture: " + System.getProperty("os.arch"));
        System.out.println("Image has vector: "
                + image.find("jdk.incubator.vector").isPresent());
        System.out.println("Boot layer has vector: "
                + ModuleLayer.boot()
                        .findModule("jdk.incubator.vector")
                        .isPresent());

        System.out.println("All incubating module names in image:");
        image.findAll().stream()
                .map(ModuleReference::descriptor)
                .map(descriptor -> descriptor.name())
                .filter(name -> name.startsWith("jdk.incubator."))
                .sorted(Comparator.naturalOrder())
                .forEach(System.out::println);
    }
}
```

Run with JDK 27:

```bash
java BuildInventory.java
java --add-modules jdk.incubator.vector BuildInventory.java
```

**Condition:** the second command only runs if the image actually contains `jdk.incubator.vector`. With a full JDK 27 containing that module, the first command typically outputs `Image has vector: true` while `Boot layer has vector: false`; when `--add-modules` is added, the module is resolved and the second value can become `true`. Do not treat these booleans as constants across all images and launcher configurations.

This example intentionally avoids using `Class.forName("jdk.incubator.vector.IntVector")` as the sole check: class loading also depends on module resolution and classloaders. `ModuleFinder.ofSystem()` indicates whether **the module is in the image**, whereas `ModuleLayer.boot()` indicates whether **the module has been resolved in the current boot layer**.

## 8. Properly checking Java 27 preview APIs

The official API documentation provides this page:

```text
https://docs.oracle.com/en/java/javase/27/docs/api/preview-list.html
```

The **Preview List** groups elements labeled PREVIEW by feature. In Java 27 GA, the three API groups are:

| Preview API group | Representative elements | Notes |
|---|---|---|
| **Lazy Constants** | `LazyConstant`, `List.ofLazy`, `Map.ofLazy`, `Set.ofLazy` | JEP 531; third preview |
| **Structured Concurrency** | `StructuredTaskScope` and nested types, `StructureViolationException` | JEP 533; seventh preview |
| **PEM Encodings** | `PEM`, `PEMDecoder`, `PEMEncoder`, `BinaryEncodable`, some methods on `EncryptedPrivateKeyInfo` | JEP 538; third preview |

The list in the table **is not every method**. An already stable class may gain a **new preview method**; therefore, do not check only class names. For example, the `List.ofLazy`/`Map.ofLazy`/`Set.ofLazy` factories appear alongside collection methods that have been final for a long time.

**Preview API verification process:**

1. Open the **Preview List for Java SE 27** for the exact version, not the Java 25/26 or early-access page.
2. Select the feature/JEP group and open the documentation for the **specific type or method**.
3. Check the `PREVIEW` badge, usage conditions, and related elements.
4. Compare against application source/dependencies: is that API called directly, via generic signatures, annotation processing, or reflection?
5. Confirm that both compiler and runtime have preview configured if the software genuinely depends on a preview API.

**There is no guarantee that `java --list-modules` prints individual preview classes/methods.** A preview API can reside in a standard module such as `java.base`; the presence of the `java.base` module says nothing about the status of individual API elements.

## 9. Verifying preview language features in Java 27

The Java 27 GA language includes **JEP 532 — Primitive Types in Patterns, `instanceof`, and `switch` (fifth preview)**. To verify:

- Check the **Java SE 27 JLS** preview sections and JEP 532 specification changes.
- Review the Java 27 language guide on primitive type patterns and exact conversions.
- Compile a small example with the **exact target JDK 27**: without `--enable-preview`, the compiler must reject the preview feature usage.
- Record output and flags; do not rely on a preview build from an earlier release.

Small exploratory example, **not a production recommendation**:

```java
// PreviewProbe.java — for JDK 27 with preview enabled only.
public class PreviewProbe {
    public static void main(String[] args) {
        int small = 120;
        int large = 200;

        if (small instanceof byte b) {
            System.out.println("Fits in byte: " + b);
        }
        System.out.println("Large fits in byte: "
                + (large instanceof byte));
    }
}
```

Compile and run:

```bash
javac --enable-preview --release 27 -Xlint:preview PreviewProbe.java
java --enable-preview PreviewProbe
```

Expected output when JEP 532 syntax is supported:

```text
Fits in byte: 120
Large fits in byte: false
```

Checks:

- For `120`, converting from `int` to `byte` is exact in value, so the pattern matches.
- For `200`, the value cannot be represented by a signed `byte`; the check returns `false`.
- If `--enable-preview` is omitted at compile time, `javac` reports that preview features are used without being enabled.
- If the class file is marked as preview-dependent and the runtime does not enable preview, the JVM refuses to load the class under the release's runtime contract.

**Do not change the command to `javac --enable-preview --release 26` on JDK 27** and expect Java 26's preview to be enabled as before. Preview features are provided for the **current release**; you must verify that release and compiler match each other.

## 10. `--enable-preview` is not the same as `--add-modules`

| Property | `--enable-preview` | `--add-modules jdk.incubator.vector` |
|---|---|---|
| What does it enable? | Allows using preview features of the **current release** | Adds an incubator module to the **module graph** |
| When to use? | Preview language, preview API | Java 27 Vector API |
| Needed at compile time? | Yes, if source depends on preview | Yes, if classpath source imports the incubator package |
| Needed at runtime? | Yes, when running preview-dependent classes | Yes, if runtime needs to resolve the incubator module |
| Does it change the feature's stability status? | **No** | **No** |
| Does it create a missing module in a custom image? | No | **No** |

Do not put `--enable-preview` on every application just to "unlock all Java 27 features". Enable it only for **approved experiments**, with a controlled JDK version; if preview is not used, remove the flag to avoid creating silent dependencies.

**Note:** an application using both preview and incubator features simultaneously may need both sets of configuration. Each flag addresses **a separate mechanism**, and build/release policies must allow each mechanism transparently.

## 11. Vector API incubator example on the right JDK image

JDK 27 GA includes the **Vector API (JEP 537, twelfth incubator)** in module `jdk.incubator.vector`. This is an **incubating API**, not a stable Java SE API.

Create `VectorProbe.java`:

```java
import java.util.Arrays;
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorSpecies;

public class VectorProbe {
    public static void main(String[] args) {
        VectorSpecies<Integer> species = IntVector.SPECIES_PREFERRED;
        int[] values = new int[species.length()];
        Arrays.fill(values, 2);

        IntVector vector = IntVector.fromArray(species, values, 0);
        IntVector doubled = vector.mul(2);
        int[] result = new int[species.length()];
        doubled.intoArray(result, 0);

        System.out.println("Lanes: " + species.length());
        System.out.println("Result: " + Arrays.toString(result));
    }
}
```

On a **full JDK 27** containing the Vector module:

```bash
javac --add-modules jdk.incubator.vector VectorProbe.java
java --add-modules jdk.incubator.vector VectorProbe
```

Depending on the JDK/CPU, the number of **lanes** may vary. Every element of the result array is expected to be **4**. The commands may print a warning about using an **incubating module**; that is a signal to record in the audit log, not an error to hide by silencing all warnings.

If the runtime image lacks `jdk.incubator.vector`, adding `--add-modules` **does not download the module from the Internet**. You must replace the image or choose an alternative deployment option after verifying support scope.

### 11.1. Named modules must declare the dependency explicitly

Example `module-info.java` for an **experimental** project, not default production code:

```java
module sample.vector.experiment {
    requires jdk.incubator.vector;
}
```

With named modules, `requires` creates an explicit dependency and module resolution handles it if the module is available. On the classpath, `--add-modules jdk.incubator.vector` is typically the direct way to add the module to the root modules. Do not use `--add-exports` or access `jdk.internal.*` as a substitute for a properly exported module.

## 12. What markers does a preview-dependent class file have?

According to **JVMS Java SE 27**, a class file depending on preview features of release `N` is marked with:

- **Major version:** the class file version corresponding to that release.
- **Minor version:** **65535**.

In Java 27, the class file major version is **71**. Therefore, a Java 27 preview-dependent class file has version **71.65535**.

After compiling `PreviewProbe.java` with JDK 27 and preview enabled:

```bash
javap -verbose PreviewProbe
```

In the header section of the output, inspect lines like:

```text
minor version: 65535
major version: 71
```

**Limitations of this check:**

- Apply this check only to **class files that actually depend on preview**. Enabling the preview flag does not mean every class regardless of content must have minor version 65535.
- A class file with minor 65535 **does not by itself tell you which JEP it used**. You must inspect source/dependencies and documentation.
- Do not infer that a **Java 26** preview class file can be loaded on Java 27 by enabling `--enable-preview`. The JVMS binds preview class files to their **corresponding release**; you must recompile and test under Java 27.
- `javap` only observes **generated bytecode**; it cannot replace checking release notes or the preview API list.

## 13. Verifying preview APIs with compiler and runtime

The **Structured Concurrency** feature illustrates the difference between "class exists" and "permitted for use":

- The class `java.util.concurrent.StructuredTaskScope` may appear in the JDK 27 Javadoc.
- It **carries the PREVIEW label**, because it belongs to JEP 533.
- Source importing and calling a preview API must be compiled in **preview mode** for release 27.
- The runtime requires preview mode when a preview-dependent class is loaded.

**Do not** test by merely calling `Class.forName("java.util.concurrent.StructuredTaskScope")` and concluding it is stable. The presence of a class with that name at runtime says nothing about its **stability contract** or future compatibility.

Similarly, `java.lang.LazyConstant` and the PEM APIs may reside in a standard module yet remain preview. **A standard package or module name is not enough** to confirm the status of individual methods.

For systems required to use only stable Java 27, the safe approach is **not importing, not calling via reflection, and not requiring preview to be enabled in production**. Write a separate spike/adapter if you need to evaluate the benefits of a preview feature.

## 14. JVMS: no preview VM features in Java 27

Section **JVMS §1.5.2 Current Preview VM Features** states that Java SE 27 **defines no preview VM features**.

The three statements below have different meanings:

1. "Java 27 has a preview language feature." → **True**: JEP 532.
2. "Java 27 has preview APIs." → **True**: JEP 531, 533, 538.
3. "Java 27 has a preview VM feature defined by JVMS §1.5.2." → **False**.

Do not place JVM flags such as `-XX:+UnlockExperimentalVMOptions` into the "preview VM features" section of Java 27. **Experimental VM options**, restricted native methods, and preview VM features are **independent classifications**.

## 15. JDK 27 GA, updates, early-access, and custom images

| Environment | How to verify | Properly scoped conclusion |
|---|---|---|
| **Full Oracle JDK 27 GA** | JDK 27 release notes + binary version + modules | Matches the release's 4 preview / 1 incubator baseline |
| **Vendor JDK 27 update** | Vendor/build info + corresponding release documentation | Cross-check against GA and vendor-published differences |
| **JDK 27 EA** | Version contains EA marker + docs for the exact **EA build** | Do not use an EA list to claim GA status |
| **Project Valhalla or separate experimental branch** | Repository/build ID and that branch's documentation | Not identical to Java SE 27 GA |
| **Custom image via `jlink`** | Run `image/bin/java --list-modules` inside the **exact image** | Only packaged modules are available |
| **Container runtime image** | Inspect the binary **inside the container**, not just the host JDK | Record image digest and deployment config |

For example, early-access documentation sources for Project Valhalla may mention **value classes** or other experimental preview features. **Do not add them to the GA table just because the URL version number also contains "27".** You must verify the distribution line, build, and officially integrated JEPs.

When building an app with a JDK from vendor A but running in an image from vendor B, you must record **both** inventory results. Differences in packaged modules, crypto providers, OS architecture, or flags can affect results even when both report feature version 27.

## 16. Producing an auditable inventory record

You should not merely report "preview enabled: yes/no". A record useful enough for CI/release review should include:

| Evidence group | Recorded fields |
|---|---|
| **Identity** | Java vendor, full version/build, OS/arch, image digest, and check date |
| **Compiler** | `javac --version`, build flags, `--release`, and preview warnings |
| **Runtime** | `java --version`, launch flags, module image, and module resolution |
| **Release manifest** | JEP 531/532/533/538 (preview), JEP 537 (incubator) per Java 27 GA |
| **Preview API** | Java 27 Preview List link, specific classes/methods used by the app |
| **Incubator** | Is `jdk.incubator.vector` in the image? resolved? where is the dependency? |
| **Bytecode** | Are there preview-dependent class files? If so, major/minor and specific artifacts |
| **Risk assessment** | Owner, use case, fallback, test plan, migration plan, experiment expiry |

Report template:

```text
Release target: Java SE 27
Compile JDK: <vendor>, <full-version>, <build-id>
Runtime JDK/image: <vendor>, <full-version>, <image-digest>
OS/arch: <os>, <arch>
Preview spec: JEP 532 / 531 / 533 / 538
Incubator spec: JEP 537, jdk.incubator.vector
Incubating modules found in image: <actual-list>
Vector module resolved at startup: <true/false>
Preview source/API used by app: <actual-inventory>
--enable-preview at compile/run: <actual-flags>
--add-modules at compile/run: <actual-flags>
Risk owner and expiry: <team/date>
Decision: APPROVE EXPERIMENT / BLOCK / REVISIT
```

Do not put the placeholder values above into records as real data. Results must be collected from the **same build pipeline and runtime image** used for release.

## 17. Verification workflow in CI

A quality pipeline can enforce these control gates:

```mermaid
flowchart TD
    A["CI selects Java 27 toolchain"] --> B["Record java/javac version + vendor"]
    B --> C["Check JDK/image module inventory"]
    C --> D["Cross-check GA JEP list + preview API list"]
    D --> E["Analyze source, dependencies, and compiler warnings"]
    E --> F{"Any preview/incubator dependency?"}
    F -->|No| G["Build under stable policy, no flags enabled"]
    F -->|Yes| H{"Experiment approval present?"}
    H -->|No| I["FAIL pipeline / require replacement"]
    H -->|Yes| J["Build experimental profile with explicit flags"]
    J --> K["Test on exact runtime image"]
    K --> L["Record inventory, fallback, expiry"]
```

**Example policy** (must be tailored to your organization):

- **Production branch:** disallow source depending on preview/incubator, do not enable `--enable-preview` or `--add-modules jdk.incubator.vector` unless a separately evaluated exception exists.
- **Experiment branch:** allow only the approved JEP, pin the full JDK build, enable flags explicitly at compile/run/test, collect warning outputs, and test on the matching image.
- When upgrading Java release/vendor: re-run the full inventory and evaluate **API signatures, module resolution, bytecode, JEP status, performance, and fallback**.

Merely seeing `--enable-preview` in Gradle/Maven **does not prove** the application actually uses preview features. Conversely, code invoking a preview API via reflection or a prebuilt dependency may not show up via source imports. Both **runtime linkage** and dynamic invocation paths must be evaluated.

## 18. Gradle and Maven: flags must span all phases

### 18.1. Gradle Kotlin DSL — intentional experimental configuration

An **illustrative** example for a Gradle project already configured with a JDK 27 toolchain:

```kotlin
tasks.withType<JavaCompile>().configureEach {
    options.compilerArgs.addAll(listOf("--enable-preview", "--release", "27"))
}

tasks.withType<Test>().configureEach {
    jvmArgs("--enable-preview")
    useJUnitPlatform()
}

tasks.named<JavaExec>("run") {
    jvmArgs("--enable-preview")
}
```

This is **not** a complete build script: you need the appropriate `java`/`application` plugins, repositories/dependencies, and a Gradle version supporting Java 27. If using `options.release.set(27)` in your main configuration, do not add a duplicate `--release 27` unnecessarily to `compilerArgs`.

**Do not copy this preview-enabling snippet into every project.** Place it only in an intentional experimental profile/branch. You must also pass corresponding flags to integration tests, packaging, and real runtime environments if they use preview-dependent class files.

### 18.2. Maven — distinguishing compiler and test runtime

Example of relevant configuration sections:

```xml
<properties>
    <maven.compiler.release>27</maven.compiler.release>
</properties>
<!-- Compiler plugin: --enable-preview -->
<!-- Surefire/Failsafe: JVM argLine containing --enable-preview -->
<!-- Production/test image launcher: java --enable-preview ... -->
```

The lines above are **configuration guidance**, not a complete POM. The Maven compiler plugin and test plugins have their own parameters; follow the exact plugin versions used by your project. Enabling the flag in the compiler does **not** automatically enable it for every test runner or production JVM.

**Vector incubator:** for classpath projects, add `--add-modules jdk.incubator.vector` to the right compiler/test/runtime profile; for named modules, declare the corresponding `requires`. Do not confuse this with preview.

## 19. Toolchain and version compatibility pitfalls

| Pitfall | Why it is wrong | How to detect / fix |
|---|---|---|
| "Having `java 27` guarantees `jdk.incubator.vector`" | Custom images can omit the module | `java --list-modules` on the exact image |
| "`java --list-modules` shows all preview APIs" | Preview methods can belong to `java.base` | API Preview List + source inspection |
| "Vector is preview so enable `--enable-preview`" | Vector is an **incubator module** | `--add-modules jdk.incubator.vector` |
| "`StructuredTaskScope` in Javadoc means it is stable" | The class carries the PREVIEW label | Check preview-list and JEP 533 |
| "`ScopedValue` is still preview in Java 27" | The API became final in Java 25 | Check current Javadoc, not old docs |
| "Just use `--enable-preview --release 26` on javac 27" | Preview applies only to the supported current release | Choose `--release 27` with JDK 27 |
| "Classfile 71.65535 runs on any Java release with preview" | Preview bytecode is tied to its release | Recompile for the exact target release |
| "A Valhalla 27-ea build is Java 27 GA" | Experimental branches can differ from GA | Check vendor/build and GA JEPs |
| "Build is green on host, so container is green too" | Runtime image may differ from toolchain | Test the exact container image |
| "`--add-modules` downloads missing modules" | The flag only requests resolving available modules | Replace runtime image or remove dependency |
| "`jdeps` lists every preview feature" | It does not determine individual preview method status | Check source/API list/compile/runtime |
| "Enabling preview only for the compiler is enough" | The JVM running preview classes still needs the flag | Pass the flag to test runners and runtime |
| "Only matching feature version 27 is needed" | Build/vendor/image and options may differ | Record full version and image digest |

Do not suppress compiler/runtime warnings at all costs. Warnings about an incubating module or preview feature are **evidence to be recorded** during risk assessment.

## 20. What `jdeps`, `javap`, and `jlink` can — and cannot — prove

**`jdeps`** helps analyze **static** bytecode dependencies:

```bash
jdeps --list-deps my-application.jar
jdeps --print-module-deps my-application.jar
```

These commands require an actual JAR artifact; `my-application.jar` is just an example. If the artifact directly depends on an incubator module, the output can show the module name that must be resolved. However:

- Reflection, service loading, dynamic method handles, and indirectly loaded modules can make the output incomplete.
- `jdeps` is **not** an official tool for concluding whether a method is labeled PREVIEW or not.
- Do not treat `--print-module-deps` as a guarantee that all optional/dynamic paths have been inventoried.

**`javap -verbose`** inspects bytecode/classfile versions: useful for spotting minor 65535 on preview-dependent classes, though it does not identify the JEP by name.

**`jlink`** creates a runtime image with a selected set of modules. When verifying the application:

```bash
# If an image created by jlink already exists:
./image/bin/java --version
./image/bin/java --list-modules
```

If the image lacks `jdk.incubator.vector` while the artifact requires it, the pipeline **must fail at the runtime image test**. Do not substitute `java --list-modules` from the full development JDK for the result inside the deployment image.

## 21. Experimentation does not mean production approval

For features still in preview/incubator, **clear goals and boundaries** are needed:

| Decision | Requirement |
|---|---|
| **Internal experimentation** | Pin JDK 27 build, explicit flags, reproducible workload |
| **Performance evaluation** | Compare against a stable solution, measure throughput/latency/CPU/GC on real CPUs |
| **API ergonomics evaluation** | Write feedback with examples, noting friction or needed changes |
| **Use in public libraries** | Avoid leaking preview types through public signatures of stable releases |
| **Production use by exception** | Approval, owner, rollback/fallback, pinned build, monitoring release changes |
| **Java release upgrade** | Re-verify JEPs and APIs, run tests/migration, do not keep flags out of inertia |

For example, if a library uses `StructuredTaskScope` (preview) in its **public API**, library consumers may be forced to enable preview and lock onto a single JDK release. Consider hiding the experiment behind an adapter and keeping the public API stable using finalized types.

**Avoid publishing preview tutorial code as "the standard way with no flags needed".** If included in documentation, label it **EXPERIMENT**, specify the exact JDK/build and flags, and include a warning about cross-release changes.

## 22. Hands-on verification exercises

### Exercise 1 — Record the actual build

Run `java --version`, `javac --version`, and `java --list-modules` using your **exact JDK 27**. Save the vendor/full version, OS, architecture, and any module names starting with `jdk.incubator.`. If none appear, distinguish between "the image does not package it" and "Java 27 has no incubator".

### Exercise 2 — Compare release manifest with runtime image

Cross-reference JEP 531, 532, 533, 538, and 537 against the Oracle Java 27 release notes. Identify the preview language group, preview API group, and incubator. Why does the runtime's module list not automatically contain the names JEP 531 or 538?

### Exercise 3 — Compile preview language

Compile `PreviewProbe.java` **without** `--enable-preview`, then retry with `javac --enable-preview --release 27`. Record the differing diagnostics. If a preview-dependent class is generated, inspect major/minor with `javap -verbose`.

### Exercise 4 — Check the Vector API

Run `java --describe-module jdk.incubator.vector`. If the module exists, compile/run `VectorProbe.java` with `--add-modules jdk.incubator.vector`. If not, record the missing module instead of arbitrarily adding `--enable-preview`.

### Exercise 5 — Separate present from resolved

Run `BuildInventory.java` with and without `--add-modules jdk.incubator.vector`. Explain the meaning of `ModuleFinder.ofSystem()` and `ModuleLayer.boot()` across the two runs.

### Exercise 6 — Audit a library

A JAR compiled with JDK 27 has a class file with major 71 minor 65535, and `jdeps` reveals a dependency on `jdk.incubator.vector`. State the **two different mechanisms** that must be configured at runtime and the migration plan when the organization upgrades the JDK.

### Exercise 7 — Same 27, different build

CI compiles on full JDK 27, while production uses a `jlink` image containing only selected modules. Propose a check suite to avoid missing the incubator module and preview flags, while recording vendor/full build/digest.

## 23. Verification matrix before permitting experimentation

| Check | PASS result | On FAIL |
|---|---|---|
| Compile JDK is 27 | `javac --version` matches | Select the right toolchain |
| Runtime JDK matches target | `java --version` and build/digest recorded | Fix image/deployment |
| JEP inventory matches release | 4 preview + 1 incubator for Java 27 GA | Check if EA/separate branch was used by mistake |
| Preview API List | APIs accurately marked | Do not guess status from class names |
| Incubator module presence | Required module is in the image | Replace image or remove dependency |
| Module resolution | Module name resolves properly | Add appropriate `requires`/`--add-modules` |
| Preview compile config | `--enable-preview` and `--release 27` if needed | Fail build and fix configuration |
| Preview runtime config | `java --enable-preview` if classes depend on it | Fail tests/startup |
| Bytecode release compatibility | Classfile matches exact release runtime | Recompile; do not edit minor manually |
| Exact image smoke test | Application starts and exercises needed paths | Do not release |
| Governance | Owner, fallback, expiry, and approval clear | Keep in sandbox |

A PASS record is valid only for the **exact artifact, build, and image** checked; when changing JDK version, container image, OS architecture, or module graph, affected checks must be re-run.

## 24. Summary checklist

1. Have you distinguished preview **language/API/VM** and **incubator module**, without merging them with restricted/native or experimental JVM flags?
2. Have you recorded vendor, full runtime version, build number, OS/arch, image digest, and check date?
3. Have you cross-referenced the **Java 27 GA** list: JEP 532, 531, 533, 538 (preview); JEP 537 (incubator)?
4. Have you confirmed **Java SE 27 has no preview VM features** under JVMS §1.5.2?
5. Have you opened the **Java 27 Preview List** and checked the actual **types/methods** used by the application?
6. Have you run `java --list-modules` and `--describe-module` on the **exact runtime image**?
7. Have you distinguished **module present in the image** from **module resolved**?
8. Are you using `--enable-preview` and `--release 27` **only when needed**?
9. Are you using `--add-modules jdk.incubator.vector` or `requires` when testing the Vector API, without misusing the preview flag?
10. Have you checked preview class files and execution capability on the **exact Java 27 release**?
11. Have you avoided assuming from Java 23/24/25/26 articles or JDK 27 EA/Valhalla builds that GA has the same feature list?
12. Have you tested on the **exact container/jlink image**, not just the development JDK?
13. Is there a policy preventing accidental inclusion of preview/incubator in stable production APIs?
14. Are owner, rollback mechanism, experiment expiry, and migration plan defined if a JEP changes or is removed?

**Conclusion:** "Java 27 has feature X" must be broken down into **"release Java 27 defines X", "this build/image actually contains X", and "the application has enabled, linked, and verified X"**. The Java 27 GA baseline consists of **four preview JEPs (531, 532, 533, 538)** and **one incubator JEP (537, module `jdk.incubator.vector`)**. Use JEPs/Preview List to know **specification status**, use JDK commands to know **actual image capabilities**, and keep preview/incubator features within a **controlled experimental workflow** until a confirmed stabilization decision is made.

## 25. Official references

- [Oracle — JDK 27 Release Notes, September 15, 2026](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): JEP list and GA status.
- [Oracle Java SE 27 — Significant Changes](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html): the four previews and incubator of the release.
- [Oracle Java SE 27 — Preview API List](https://docs.oracle.com/en/java/javase/27/docs/api/preview-list.html): exact classes, interfaces, and methods labeled PREVIEW.
- [Oracle — Java SE 27 Platform Specifications](https://docs.oracle.com/en/java/javase/27/docs/specs/index.html): JLS, JVMS, and Java API/JDK tool specifications.
- [Oracle Java SE 27 — Preview Language & VM Features](https://docs.oracle.com/en/java/javase/27/language/preview-language-vm-features.html): rules for `--enable-preview` at compile/run time.
- [Oracle Java SE 27 — Primitive Types in Patterns, instanceof and switch](https://docs.oracle.com/en/java/javase/27/language/primitive-types-patterns-instanceof-switch.html): JEP 532 (fifth preview).
- [Oracle Java SE 27 — JVMS §1.5 Preview Features](https://docs.oracle.com/en/java/javase/27/docs/specs/jvms/jvms-1.html#jvms-1.5): classification and preview classfiles; §1.5.2 notes no preview VM features.
- [Oracle Java SE 27 — jdk.incubator.vector module](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/module-summary.html): incubating module of the Vector API.
- [Oracle Java SE 27 — The javac Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html): `--enable-preview`, `--release`, `--add-modules`, and lint options.
- [Oracle Java SE 27 — The java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): `--enable-preview`, `--list-modules`, `--describe-module`.
- [OpenJDK — JEP 531: Lazy Constants](https://openjdk.org/jeps/531).
- [OpenJDK — JEP 532: Primitive Types in Patterns, instanceof, and switch](https://openjdk.org/jeps/532).
- [OpenJDK — JEP 533: Structured Concurrency](https://openjdk.org/jeps/533).
- [OpenJDK — JEP 537: Vector API](https://openjdk.org/jeps/537).
- [OpenJDK — JEP 538: PEM Encodings of Cryptographic Objects](https://openjdk.org/jeps/538).
