# Selecting Vendors, Detecting JDKs, and Configuring JDK Discovery Paths in Gradle

## 1. Objectives and Real-World Scenario

A Java development team might work on Windows machines with Microsoft OpenJDK 17, Linux machines with Eclipse Temurin 17, and CI runners with multiple JDKs (11, 17, 21). The same Gradle repository needs to answer very specific questions:

- **Which Java version does the project need to compile, test, and run?**
- **Is a specific JDK vendor required**, such as Eclipse Adoptium, Oracle, Amazon Corretto, Azul, Microsoft, or IBM/OpenJ9?
- **How does Gradle know where installed JDKs live** if they are outside standard locations?
- When a machine has multiple compatible JDKs, **which one does Gradle pick**?
- When no matching JDK is present, **can Gradle download one automatically**, and what configuration is required?
- Why do `java -version` or `JAVA_HOME` report Java 21 while `compileJava` still uses Java 17?

Gradle solves this with **Java toolchains**: the build script declares the toolchain **requirements**, while Gradle detects, selects, or provisions a JDK meeting those requirements. That way, nobody has to switch `JAVA_HOME` every time they switch projects.

~~~text
build.gradle: java.toolchain
   |  languageVersion = 17
   |  vendor = ADOPTIUM (if needed)
   v
Gradle Java Toolchain Service
   |--- local auto-detection: OS, JAVA_HOME, SDKMAN!, asdf...
   |--- custom locations: paths, fromEnv
   |--- provisioned JDKs in Gradle User Home
   |--- auto-download resolver (if configured)
   v
Matching Candidate JDKs
   |--- filter version / vendor / implementation
   |--- select by precedence
   v
JavaCompiler / JavaLauncher / JavadocTool
   |
   +--> compileJava / compileTestJava
   +--> test / run / JavaExec
   +--> javadoc
~~~

**Lesson goals:**
1. Distinguish **the JVM running the Gradle Daemon** from **the JDK toolchain selected to build/test/run**.
2. Write Gradle Groovy DSL to select `languageVersion`, `JvmVendorSpec`, and when needed `JvmImplementation`.
3. Understand **auto-detection**, `org.gradle.java.installations.paths`, `fromEnv`, `auto-detect`, and how to inspect them using the `javaToolchains` task.
4. Configure **auto-provisioning** using a toolchain resolver plugin in `settings.gradle`, and know when JDK downloading does not occur.
5. Use Java toolchains at both **project** and **task** levels, avoiding hard-coded `javac`/`java` paths.
6. Practice Java 17 with a complete build, observe reliable stdout, and troubleshoot common CI/IDE issues.

The primary examples use Gradle **Groovy DSL** (`build.gradle`/`settings.gradle`), the Gradle Wrapper, and JDK 17. On Linux/macOS run `./gradlew`; on Windows PowerShell run `.\gradlew.bat`. JDK paths shown in this guide are **examples** and must be replaced with actual locations before use.

## 2. Four Things Commonly Lumped Together as “Java Version”

| Component | What it is used for | Typically controlled by |
| --- | --- | --- |
| **Gradle client JVM** | Launches the Gradle Wrapper/client | Shell, `JAVA_HOME`, `java` executable |
| **Gradle Daemon JVM** | Runs Gradle logic, plugins, configuration, and task coordination | Daemon JVM criteria, `org.gradle.java.home`, launch environment per policy |
| **Project Java toolchain** | Provides compiler/launcher/javadoc tools for Java tasks | `java { toolchain { ... } }` |
| **Task-specific Java toolchain** | Runs `Test`, `JavaExec`, or compiles with a special JDK | `javaToolchains.launcherFor`/`compilerFor` on the task |

A completely valid real-world example:

~~~text
Gradle Daemon: JDK 21
Project Java toolchain: JDK 17
compileJava: javac 17
run: java 17
The application compiles and runs on Java 17.
~~~

This is a **configuration illustration**, not default Gradle output. A build can be orchestrated by a Daemon running Java 21 while a Java 17 toolchain still compiles and runs the source code at the requested level. The Gradle Daemon JVM **does not have to match** the toolchain JVM. Even so, the Java version used **to run Gradle** must be compatible with the **Gradle Wrapper version** you are using.

### 2.1. `JAVA_HOME` Is Not a “Select Toolchain 17” Command

The `JAVA_HOME` environment variable typically affects which Java starts Gradle, and Gradle can also detect it as a JDK location. However, once you declare:

~~~groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
~~~

Gradle searches for a **matching Java 17 toolchain** rather than blindly taking the JDK from `JAVA_HOME` if `JAVA_HOME` points to Java 21. If no Java 17 is present and no auto-provisioning is available, the build can fail even though `java -version` returns Java 21.

**Three commands that answer three different questions:**

~~~bash
java -version
./gradlew --version
./gradlew -q javaToolchains
~~~

- `java -version`: the `java` invoked by the current shell from `PATH` (which can differ from `JAVA_HOME/bin/java` if `PATH` is configured differently).
- `./gradlew --version`: Gradle information and the JVM executing Gradle, depending on the Gradle version/client/daemon configuration.
- `./gradlew -q javaToolchains`: the JVMs/JDKs Gradle **detects for consideration as toolchains**, along with version, vendor, path, and “Detected by”.

Do not expect all three commands to report the same JDK.

### 2.2. `org.gradle.java.home` Has a Different Role

In `gradle.properties`, you may see:

~~~properties
org.gradle.java.home=/opt/gradle-daemon-jdk
~~~

This property specifies the Java home for the **Gradle build/Daemon JVM** according to Gradle; it is not the right way to ask `compileJava` to use a JDK by version/vendor. It is also a machine-specific path: never commit a developer's real local value to the repository.

Gradle also supports **Daemon JVM criteria** to choose the JVM running Gradle by version/vendor. This is a separate mechanism from the **project Java toolchain**. For example, the official `updateDaemonJvm` command can set Daemon JVM criteria in supported Gradle versions. Do not confuse it with `java.toolchain.languageVersion`.

## 3. Selecting a Java Version with the Toolchain DSL

### 3.1. Minimal Configuration

**`build.gradle`:**

~~~groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
~~~

When tasks provided by the Java plugin need a compiler/launcher/javadoc tool, Gradle uses a toolchain satisfying **Java language version 17**. Selecting a toolchain does not mean Gradle automatically downloads the latest release from every vendor.

`JavaLanguageVersion.of(17)` specifies the **major Java version**; it does not pin a patch release like `17.0.x`, does not pin a vendor, and does not dictate which directory the JVM lives in.

If qualifying JDK 17 installations exist from multiple vendors, Gradle applies the installation selection rules in section 7. To restrict the vendor, see section 4.

### 3.2. `--release` and Source/Target Compatibility Differ from Toolchains

A common requirement is **using JDK 17 to compile Java 11-compatible code**:

~~~groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 11
}
~~~

Meaning:
- Actual compiler: **`javac` from JDK 17**.
- `--release 11` instructs the compiler to restrict source language level, target bytecode, and public Java SE APIs to Java 11.
- It **does not mean** the `test` task will automatically run on Java 11. To test on Java 11, you need a separate launcher/toolchain on `Test`.
- Setting only `sourceCompatibility = JavaVersion.VERSION_11` or `targetCompatibility` is not as complete as `--release` in preventing usage of newer JDK APIs.

**Rule:** `languageVersion` selects **the tool used to compile**; `options.release` selects **the target Java API/bytecode level**. They answer two different questions.

### 3.3. Do Not Hard-Code `javac` Paths

**Avoid:**

~~~groovy
tasks.register('manualCompile', Exec) {
    commandLine '/Users/alice/.sdkman/candidates/java/17.0.0/bin/javac',
        '-d', 'build/classes', 'src/main/java/demo/Main.java'
}
~~~

This is a **portability anti-pattern**: a single user's path, hard-coded output path, missing proper file input/output tracking, and broken on Windows/CI.

**Prefer:** using the Java plugin + `java.toolchain` + the `JavaCompile` task. When a custom task genuinely needs a JVM, obtain `JavaCompiler`/`JavaLauncher` from the toolchain service as a Provider instead of manually concatenating `JAVA_HOME + '/bin/javac'`.

## 4. Selecting a Specific Vendor with `JvmVendorSpec`

### 4.1. Vendor Can Be Part of the Contract

A project might need:
- Temurin/Adoptium to standardize test environments across the organization.
- Oracle JDK when the product has specific support obligations.
- Amazon Corretto, Azul Zulu, or Microsoft OpenJDK per operational policy.
- IBM/OpenJ9 when testing a different JVM implementation.
- GraalVM for native-image-related build logic.

When there is a real requirement, declare the vendor:

~~~groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
        vendor = JvmVendorSpec.ADOPTIUM
    }
}
~~~

Gradle only selects a toolchain **matching both version 17 and vendor Adoptium**. If the local machine has Microsoft JDK 17 but not Temurin 17, Microsoft JDK will not be chosen as a “temporary substitute” because it **fails the vendor filter**. Gradle must then find/provision a matching Adoptium 17 or fail with no match.

### 4.2. Common Vendor Constants

| Constant | Typically recognized JVM distribution |
| --- | --- |
| `JvmVendorSpec.ADOPTIUM` | Eclipse Temurin / Eclipse Adoptium |
| `JvmVendorSpec.ADOPTOPENJDK` | Legacy AdoptOpenJDK |
| `JvmVendorSpec.AMAZON` | Amazon Corretto |
| `JvmVendorSpec.AZUL` | Azul Zulu |
| `JvmVendorSpec.BELLSOFT` | BellSoft Liberica |
| `JvmVendorSpec.GRAAL_VM` | GraalVM |
| `JvmVendorSpec.IBM` | IBM/Semeru per JVM metadata |
| `JvmVendorSpec.MICROSOFT` | Microsoft OpenJDK |
| `JvmVendorSpec.ORACLE` | Oracle JDK |
| `JvmVendorSpec.SAP` | SAPMachine |
| `JvmVendorSpec.JETBRAINS` | JetBrains Runtime, on supporting Gradle versions |
| `JvmVendorSpec.TENCENT` | Tencent Kona, on supporting Gradle versions |

These are **examples of constants supported in current Gradle**, not a claim that every older Gradle version recognizes all of them. Check the [`JvmVendorSpec` API](https://docs.gradle.org/current/javadoc/org/gradle/jvm/toolchain/JvmVendorSpec.html) if targeting a specific Gradle Wrapper.

**`ADOPTIUM` is not the same as `ADOPTOPENJDK`** in vendor recognition. When migrating older JDKs, inspect the `Vendor` field in the `javaToolchains` report instead of relying solely on a folder name containing `adopt`.

### 4.3. Vendors Not in the List: `matching(...)`

~~~groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
        vendor = JvmVendorSpec.matching('MyCustomJVM')
    }
}
~~~

`JvmVendorSpec.matching(String)` performs a **case-insensitive substring match** against `java.vendor` of the detected JVM. `'MyCustomJVM'` is a hypothetical string and will not match unless actual JDK metadata contains it.

For example, if vendor metadata actually contains `Microsoft`:

~~~groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
        vendor = JvmVendorSpec.matching('Microsoft')
    }
}
~~~

If a vendor is already recognized by an official Gradle constant (`MICROSOFT`), prefer the constant because it avoids depending on how a vendor formats its name across JDK releases.

**Syntax warning:** Use `JvmVendorSpec.matching('...')`, not `vendor = 'Microsoft'` as an arbitrary string when the property expects `JvmVendorSpec`.

### 4.4. When Should You Avoid Enforcing a Vendor?

For a pure Java application using standard Java 17 APIs, you usually only need:

~~~groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
~~~

This lets developer and CI machines use any compatible JDK 17, reducing setup friction. Pinning a vendor merely because “the team currently uses Temurin” when the product does not require Temurin unnecessarily rejects valid JDK 17 installations on other machines.

Add a vendor constraint only when there is a clear reason (vendor-specific behavior, licensing/approval, test matrix, native-image tools), and **document the reason** in the project's technical README.

## 5. Selecting a VM Implementation: HotSpot-Like, OpenJ9, and Native Image

Beyond vendor, Gradle supports distinguishing the **VM implementation** in `JavaToolchainSpec`.

### 5.1. `JvmImplementation`

~~~groovy
import org.gradle.jvm.toolchain.JvmImplementation

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
        implementation = JvmImplementation.J9
    }
}
~~~

The sample above requests a Java 17 **J9/OpenJ9 implementation**. If no suitable JDK is on the machine, Gradle will not silently switch to HotSpot just because both are Java 17.

Key values:
- `JvmImplementation.J9`: only OpenJ9/J9 JVMs.
- `JvmImplementation.VENDOR_SPECIFIC`: in the Gradle API, acts as **no implementation restriction**, rather than meaning “specifically choose HotSpot” or “choose a predefined vendor”.

**Do not confuse vendor and VM implementation:** a vendor can ship multiple runtime implementations; the JVM engine and the distributor are two distinct dimensions.

### 5.2. Combining Vendor and Implementation

~~~groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
        vendor = JvmVendorSpec.IBM
        implementation = JvmImplementation.J9
    }
}
~~~

This is an intersection: the JDK must satisfy **all** of Java 17, IBM vendor, and J9. This is an illustrative snippet requiring matching installations, not a configuration that runs on every machine.

### 5.3. GraalVM Native Image Capability

In modern Gradle versions supporting the capability, you can request:

~~~groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
        nativeImageCapable = true
    }
}
~~~

This restricts the toolchain to JDKs detected as having Native Image capability, which differs from merely selecting the GraalVM vendor. Do not apply this pattern to every Java 17 project; it requires an appropriate toolchain/Gradle version and tool support.

### 5.4. Toolchain Spec Validity Rules

A `JavaToolchainSpec` is considered valid if:
1. No properties are set (an empty specification, typically falling back to the JVM running Gradle).
2. **`languageVersion` is set**, after which vendor, implementation, and other supported criteria may be added.

**Invalid:**

~~~groovy
java {
    toolchain {
        vendor = JvmVendorSpec.ADOPTIUM
    }
}
~~~

In modern Gradle versions (since Gradle 8.0), setting only vendor/implementation **without** setting `languageVersion` is an invalid spec. Always specify the major version alongside the vendor in a filtered toolchain request.

## 6. Which JDKs Does Gradle Auto-Detect?

Through **auto-detection**, Gradle can probe common sources:

- OS-managed JDK/JRE directories on Linux, macOS, and Windows.
- `JAVA_HOME`.
- Tools such as **SDKMAN!**, **asdf-vm**, and **Jabba**.
- Maven Toolchains configuration.
- Java installations managed by IntelliJ IDEA.
- JDKs previously provisioned by Gradle in Gradle User Home.

Not every source exists on every OS or Gradle version. The actual list is **what Gradle detects** at build time, not whatever the shell lists via `PATH`.

**First diagnostic command:**

~~~bash
./gradlew -q javaToolchains
~~~

The report may display (this is an **illustration, not fixed stdout**):

~~~text
+ Eclipse Temurin JDK 17.0.x
    | Location:         /opt/jdks/temurin-17
    | Language Version: 17
    | Vendor:           Eclipse Adoptium
    | Is JDK:           true
    | Detected by:      Gradle property 'org.gradle.java.installations.paths'

+ Microsoft JDK 21.0.x
    | Location:         /opt/jdks/microsoft-21
    | Language Version: 21
    | Vendor:           Microsoft
    | Is JDK:           true
    | Detected by:      ...
~~~

The ellipsis here means **a machine-dependent field and not a literal to copy when testing**. The real report also includes architecture, auto-detection, and auto-download settings. For QA, inspect the output on your own machine rather than comparing verbatim against the illustrative table.

### 6.1. JDK and JRE Differ

- **JDK** contains the `javac` compiler and Java development tools.
- **JRE** mainly provides the runtime to execute Java; depending on distribution/version, it may lack `javac`.

Gradle can detect **both JREs and JDKs**. Compilation tasks require a proper compiler; Gradle normally **prefers a JDK over a JRE** among qualifying toolchain candidates.

The `Is JDK: true/false` field in `javaToolchains` is especially helpful if you see Java 17 present yet `compileJava` still cannot find a Java compiler.

### 6.2. A JDK Folder Exists, Yet Gradle Does Not Detect It

Possible reasons:
- The directory was moved/deleted.
- The path points to a **parent folder** holding multiple JDKs rather than directly to a JDK home.
- Wrong directory nesting (`bin/java` is not where Gradle expects it).
- Wrong path separator on Windows, or spaces/improper property escaping.
- The JDK is incompatible with the OS/CPU architecture.
- The Gradle Daemon still caches discovery state from before the configuration change.

Locations that do not exist or lack a valid `bin/java` executable may be **ignored with a warning**, rather than necessarily failing the build while reading `gradle.properties`. The failure usually surfaces later when **no candidates remain** to satisfy the request.

## 7. Precedence Order When Multiple Toolchains Match

Suppose three JDK 17 installations exist:
- Temurin 17.0.10 at `/opt/jdks/temurin-17`.
- Microsoft OpenJDK 17.0.12 at `/opt/jdks/microsoft-17`.
- Oracle JDK 17.0.9 at another location.

If the toolchain spec only asks for `languageVersion=17`, Gradle selects a candidate using **installation precedence**, rather than automatically picking “the newest JDK anywhere on the machine” by every metric.

Per current Gradle documentation, after **filtering valid candidates**, precedence is applied in order:

1. Prefer the installation **currently running Gradle** if it satisfies the spec.
2. Prefer a **JDK** over a JRE.
3. Prefer certain **vendors** according to Gradle's predefined order.
4. Prefer higher versions (major, minor/patch per metadata/toolchain listing).
5. Finally, use lexicographic path order for deterministic tie-breaking among equivalent candidates.

**Important:** Do not assume Gradle compares patch versions first. At the vendor-preference step, a JDK with an older patch may outrank another vendor with a newer patch. If vendor matters for business/compliance reasons, declare `vendor` explicitly; if patch/security level matters, use CI-managed JDK installations/verification instead of assuming `languageVersion=17` pins patches.

### 7.1. Do Custom Paths Outrank Auto-Detection?

**No.** Setting `org.gradle.java.installations.paths` **adds candidates**; it does not rank those paths above other candidates. While `auto-detect=true`, Gradle considers both auto-detected locations and your declared locations, and the winner is chosen by precedence.

To restrict the candidate set on CI, you can:
- Disable auto-detection.
- Configure explicit `paths`/`fromEnv` that actually exist.
- Disable auto-download if policy requires strict control.
- Keep only approved JDK versions/vendors on the runner.

Even with auto-detect disabled, still run `javaToolchains` to verify which installation sources Gradle actually uses.

### 7.2. Does Changing `JAVA_HOME` Immediately Switch the Toolchain?

Not necessarily. If your toolchain spec requests `vendor=ADOPTIUM` and Gradle already has Temurin 17, changing `JAVA_HOME` from JDK 21 to JDK 22 will **not change** the compiler toolchain. When toolchain/Daemon discovery information is cached after configuration or JDK installation changes, try:

~~~bash
./gradlew --stop
./gradlew -q javaToolchains
~~~

Use `--stop` deliberately when diagnosing. There is no need to stop the Daemon before every build in day-to-day work.

## 8. Adding JDK Discovery Locations via `gradle.properties`

When Gradle does not see an installed JDK, three Gradle properties are especially important.

### 8.1. `org.gradle.java.installations.paths`: Direct Path List

**`gradle.properties` on a Linux CI runner (example):**

~~~properties
org.gradle.java.installations.paths=/opt/jdks/temurin-17,/opt/jdks/temurin-21
~~~

Gradle treats both **JDK home directories** as candidates. The syntax is a **comma-separated list**, not a `:`/`;` PATH style. These folders must **actually exist** on the runner; the names are just examples.

**Windows example using forward slashes for readability:**

~~~properties
org.gradle.java.installations.paths=C:/Java/temurin-17,C:/Java/microsoft-21
~~~

Replace them with valid locations on the actual Windows machine. Do not use `C:/Java/temurin-17/bin` because Gradle needs the **installation root** containing `bin/`, not the folder containing the executable itself.

**Major caveat:** Gradle **does not recursively scan** every subfolder inside a path listed in `paths`. If `/opt/jdks` holds `jdk-17` and `jdk-21`, do not write only `/opt/jdks` expecting Gradle to traverse into the nested installations.

### 8.2. `org.gradle.java.installations.fromEnv`: Environment Variable Names

Suppose CI exports two variables:

~~~bash
export JDK17_HOME=/opt/jdks/temurin-17
export JDK21_HOME=/opt/jdks/temurin-21
~~~

**`gradle.properties`:**

~~~properties
org.gradle.java.installations.fromEnv=JDK17_HOME,JDK21_HOME
~~~

Behavior:
- The property holds **variable names**, not actual paths.
- Gradle reads the **value** of each variable and treats it as a candidate JDK installation path.
- If an environment variable is unset or points to a bad path, no valid candidate comes from that name.
- You can include `JAVA_HOME` in the list if desired, though Gradle auto-detection already inspects `JAVA_HOME`; `fromEnv` is useful for **dedicated** variables such as `JDK17_HOME` and `JDK21_HOME`.

**Windows PowerShell, current session:**

~~~powershell
$env:JDK17_HOME = 'C:\Java\temurin-17'
$env:JDK21_HOME = 'C:\Java\microsoft-21'
.\gradlew.bat -q javaToolchains
~~~

These variables must be set **before** starting Gradle so Gradle detects them. On CI, configure them in the runner/job environment rather than hard-coding developer paths in the repository.

### 8.3. `org.gradle.java.installations.auto-detect`

By default, Gradle **auto-detects** JDKs/JREs from supported sources:

~~~properties
org.gradle.java.installations.auto-detect=true
~~~

Disable it to restrict discovery:

~~~properties
org.gradle.java.installations.auto-detect=false
org.gradle.java.installations.fromEnv=JDK17_HOME
~~~

At this point, you are responsible for ensuring `JDK17_HOME` is valid or another provisioning source exists. **Disabling auto-detect does not force Gradle to pick an arbitrary directory**; it simply turns off the auto-scanned sources.

You can toggle it for a single invocation with a system property:

~~~bash
./gradlew -Dorg.gradle.java.installations.auto-detect=false -q javaToolchains
~~~

`-Dorg.gradle.java.installations.auto-detect=false` is a **Gradle system property**, not a `-P` project property and not a Java compiler option.

### 8.4. Combining `paths` and `fromEnv`

~~~properties
org.gradle.java.installations.auto-detect=false
org.gradle.java.installations.auto-download=false
org.gradle.java.installations.fromEnv=JDK17_HOME
org.gradle.java.installations.paths=/opt/approved-jdks/temurin-21
~~~

**This is an example policy for Linux CI and cannot be copied verbatim to other machines.** It means:
- Do not rely on automatic scanning of arbitrary JDKs in the environment.
- Do not auto-provision JDKs from the network.
- Add JDK 17 from the environment if set.
- Add JDK 21 from the approved path.
- If a build requests another missing vendor/version, fail instead of silently picking the wrong JDK.

**Do not commit single-machine paths to the repository.** If a build is shared across multiple developers, put local paths in each person's **Gradle User Home `gradle.properties`** or CI-specific environment; commit shared policy properties (such as enabling/disabling auto-download) only if the whole team agrees.

## 9. Auto-Provisioning: When a JDK Is Not Pre-Installed

Gradle can automatically download a matching JDK, but you must understand **two independent conditions**:

1. **Auto-download is enabled** (`org.gradle.java.installations.auto-download=true`; defaults to true in current documentation).
2. **A toolchain download repository/resolver is actually configured** so Gradle knows where to fetch JDKs from.

**Merely having `auto-download=true` does not mean Gradle has a built-in JDK download source in every Gradle version or build.** Without a resolver, Gradle may report “No locally installed toolchains match and toolchain download repositories have not been configured”.

### 9.1. Adding the Foojay Toolchain Resolver Convention

A common approach in modern Gradle versions is applying the following **settings plugin**:

**`settings.gradle`:**

~~~groovy
plugins {
    id 'org.gradle.toolchains.foojay-resolver-convention' version '1.0.0'
}

rootProject.name = 'toolchain-provisioning-demo'
~~~

The plugin is applied in **settings**, not `build.gradle`. Version `1.0.0` is the illustrative version shown in Gradle documentation; when using a specific Gradle Wrapper, verify plugin compatibility/version against official documentation.

Then `build.gradle` can declare:

~~~groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
        vendor = JvmVendorSpec.ADOPTIUM
    }
}
~~~

If the machine lacks a matching JDK 17, Gradle **can provision** a suitable distribution via the resolver, provided network access works, the download source supports the request, and policy allows it. Provisioned JDKs are installed under **Gradle User Home**, typically in `jdks/`, so subsequent builds can reuse them.

**There is no guarantee** every vendor/version/OS/architecture is downloadable: the resolver must support the exact request, the repository must be reachable, and downloading the artifact must be allowed.

### 9.2. Disabling Auto-Download

**`gradle.properties`:**

~~~properties
org.gradle.java.installations.auto-download=false
~~~

Or for a single run:

~~~bash
./gradlew -Dorg.gradle.java.installations.auto-download=false compileJava
~~~

Disabling provisioning is appropriate when:
- The CI image already provides JDKs from an approved list.
- Network access is disallowed during builds.
- The organization requires strict control over JDK licensing, integrity, and distribution sources.
- You want fail-fast behavior if the right JDK is not properly installed.

In that case, ensure a candidate JDK satisfying the spec exists. If you changed settings but the Daemon has not refreshed detection, stop the Daemon and re-run `javaToolchains`.

### 9.3. Custom Resolvers and Toolchain Repositories

An organization with an internal JDK repository can write a **toolchain resolver plugin** and configure its repository in **`settings.gradle`** via `toolchainManagement { jvm { javaRepositories { ... } } }`. Structural example:

~~~groovy
toolchainManagement {
    jvm {
        javaRepositories {
            repository('internal-jdks') {
                resolverClass = com.example.build.InternalJdkResolver
            }
        }
    }
}
~~~

**This is an architectural snippet, not standalone runnable code:** `com.example.build.InternalJdkResolver` is a **hypothetical class** that an internal plugin must supply and apply at the proper phase. `toolchainManagement` does not download anything without a real resolver implementation. Do not copy this snippet into a build assuming it is already configured.

Resolvers/repositories are consulted in configuration order when provisioning. Credentials, download source controls, and auditability should be managed as part of supply-chain policy.

### 9.4. Plugin Resolution Differs from Toolchain Resolution

To apply the Foojay settings plugin, Gradle must first fetch that plugin via **plugin resolution**. Only after the plugin is active does it support **toolchain downloads**.

~~~text
pluginManagement / plugins resolution
      -> fetch settings resolver plugin
      -> resolver configures toolchain repositories
      -> Gradle finds/provisions JDK
      -> JavaCompile/Test/Javadoc use JDK
~~~

If running in an internal network without access to the Plugin Portal, failures fetching the settings plugin can occur **before** JDK selection even begins. Fix the plugin repository/mirror first. Do not confuse Maven Central project dependency repositories with JDK download resolvers.

## 10. Which JDK Does Gradle Choose When a Vendor Is Requested?

Consider these installations on a hypothetical CI runner:

| Installation | Java | Vendor | Detected via |
| --- | --- | --- | --- |
| `/opt/jdks/temurin-17` | 17 | Eclipse Adoptium | `paths` |
| `/opt/jdks/microsoft-17` | 17 | Microsoft | OS scan |
| `/opt/jdks/temurin-21` | 21 | Eclipse Adoptium | env `JDK21_HOME` |
| `/opt/jdks/ibm-17-j9` | 17 | IBM, J9 | `paths` |

### Case A — Select Only Java 17

~~~groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
~~~

Candidates are the Java 17 installations capable of serving the task. Gradle selects by precedence, **not necessarily** the folder listed first in `paths`. Run `javaToolchains` and `compileJava --info` to verify the actual choice.

### Case B — Java 17 + Adoptium

~~~groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
        vendor = JvmVendorSpec.ADOPTIUM
    }
}
~~~

In this hypothetical set, only Temurin 17 satisfies both. Temurin 21 **cannot** substitute because the version does not match.

### Case C — Java 17 + IBM/J9

~~~groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
        vendor = JvmVendorSpec.IBM
        implementation = JvmImplementation.J9
    }
}
~~~

In this hypothetical set, `ibm-17-j9` is the matching candidate. If only IBM HotSpot-like 17 existed, it would not satisfy the J9 filter.

### Case D — No Matching Vendor

If the toolchain asks for Microsoft JDK 17 while CI only has Temurin 17 and auto-download is disabled, **the build will fail** with no matching toolchain. **Do not** silently drop the vendor rule if the vendor requirement is an important policy. Fix it by provisioning the right JDK or revising the policy with justification.

## 11. Complete Hands-On Exercise: Vendor-Unconstrained Java 17 Application

This exercise **works across many machines** as long as a valid Java 17 toolchain (pre-installed or provisioned by a resolver) and a compatible Gradle Wrapper are present. We intentionally omit a vendor constraint in the default runnable configuration so the lab does not fail on machines without Temurin.

### 11.1. Structure

~~~text
jdk-toolchain-lab/
├── settings.gradle
├── build.gradle
├── src/
│   └── main/java/demo/Main.java
├── gradlew
├── gradlew.bat
└── gradle/wrapper/
    ├── gradle-wrapper.jar
    └── gradle-wrapper.properties
~~~

If there is no Wrapper yet, use an installed Gradle once to run `gradle wrapper` and commit all Wrapper files. Before running, check whether the machine has JDK 17 in `./gradlew -q javaToolchains`; if not, see section 9 to configure a resolver or install JDK 17 manually.

### 11.2. `settings.gradle`

~~~groovy
rootProject.name = 'jdk-toolchain-lab'
~~~

### 11.3. Complete `build.gradle`

~~~groovy
plugins {
    id 'application'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

application {
    mainClass = 'demo.Main'
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
    options.release = 17
}
~~~

Why does this configuration make sense?
- The Application plugin also applies the Java plugin, creating the Java extension and the `compileJava`/`run` tasks.
- `languageVersion=17` requests a JDK/toolchain version 17 for compile/test/JavaExec tasks belonging to the Java model.
- Omitting a vendor allows Java 17 from any compatible vendor to be used.
- `options.release=17` explicitly sets the target Java SE API/bytecode level; it does not change which compiler is picked, but enforces the Java 17 compile contract.
- `UTF-8` keeps source encoding consistent.
- Neither `JAVA_HOME` nor `javac` paths are hard-coded in the script.

### 11.4. Complete Java 17 `src/main/java/demo/Main.java`

~~~java
package demo;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println("Gradle toolchain: OK");
        System.out.println("Java feature: " + Runtime.version().feature());
    }
}
~~~

`Runtime.version().feature()` has existed since Java 9 and returns the **major feature version of the JVM running the program**. Because the lab configures `run` to use the Java 17 toolchain, we expect 17.

### 11.5. Practice Commands

~~~bash
./gradlew -q javaToolchains
./gradlew compileJava --info
./gradlew run --quiet
~~~

**Stdout from the application itself under the Java 17 configuration (excluding Gradle logs):**

~~~text
Gradle toolchain: OK
Java feature: 17
~~~

This output relies on `run` using the Java 17 toolchain integrated by the Gradle Application/Java plugin. If a different Java feature is reported in practice, check for task-level `javaLauncher` overrides, customized Gradle/Java plugins, or an incorrect lab script. Do not use the shell's `java -version` as proof that Gradle `run` used that JVM.

### 11.6. Independent Verification with `javac`/`java`

To cross-check outside Gradle, use **the installed JDK 17 itself** and run from the project root:

~~~bash
javac --release 17 -encoding UTF-8 -d out src/main/java/demo/Main.java
java -cp out demo.Main
~~~

On a machine where both `javac` and `java` on `PATH` belong to JDK 17, stdout is still:

~~~text
Gradle toolchain: OK
Java feature: 17
~~~

**Warning:** Manual commands use `javac`/`java` from `PATH`, **not Gradle's toolchain**. If `PATH` points to JDK 21, running the app manually can print `Java feature: 21` even though Gradle builds cleanly for 17. To test accurately, invoke executables from the JDK 17 home or adjust the shell `PATH` for that session only.

## 12. Lab Extension: Selecting a Vendor and Comparing Results

When you know the machine has **Eclipse Temurin 17**, add the vendor to the `java.toolchain` block:

~~~groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
        vendor = JvmVendorSpec.ADOPTIUM
    }
}
~~~

Run:

~~~bash
./gradlew -q javaToolchains
./gradlew clean run --info
~~~

If Temurin 17 is detected, the app still prints **the same two lines as in section 11**. Vendor selection changes **the JDK used as the toolchain**, not the source code.

If CI has Microsoft OpenJDK 17 and no Temurin, this will fail. Try changing it to `JvmVendorSpec.MICROSOFT` **only if** the build is permitted to use that vendor and it is the right choice. Do not guess vendor strings; check the `Vendor` field in `javaToolchains`.

### 12.1. Using a Task-Level Toolchain Different from the Project Default

Suppose source code is compiled with Java 17, but you want to test a `JavaExec`/`Test` task on Java 21:

~~~groovy
tasks.withType(Test).configureEach {
    javaLauncher = javaToolchains.launcherFor {
        languageVersion = JavaLanguageVersion.of(21)
    }
}
~~~

This is a **snippet** to add to a project with Java/Test tasks and JDK 21 (or a resolver). It directs all `Test` tasks to run on Java 21, while project `compileJava` can still compile with JDK 17.

If only a single task needs Java 21:

~~~groovy
tasks.named('run', JavaExec) {
    javaLauncher = javaToolchains.launcherFor {
        languageVersion = JavaLanguageVersion.of(21)
    }
}
~~~

When applying the second snippet to the lab, `run` uses Java 21 and the second line from `Main` becomes:

~~~text
Java feature: 21
~~~

The first line stays `Gradle toolchain: OK`. **This is an intentional change** illustrating project toolchains vs. **task overrides**, not a Gradle bug.

### 12.2. When a Task Needs a Dedicated Compiler

~~~groovy
tasks.withType(JavaCompile).configureEach {
    javaCompiler = javaToolchains.compilerFor {
        languageVersion = JavaLanguageVersion.of(17)
        vendor = JvmVendorSpec.ADOPTIUM
    }
}
~~~

Use `javaToolchains.compilerFor` to supply a `Provider<JavaCompiler>`. For `Test` and `JavaExec`, use `javaToolchains.launcherFor` to supply a `Provider<JavaLauncher>`. For `Javadoc` tasks, Gradle supports `javaToolchains.javadocToolFor`.

**Do not** call `javaToolchains.compilerFor { ... }.get().executablePath` during configuration when you can assign the Provider directly to the task property; `.get()` can trigger toolchain detection/provisioning prematurely.

## 13. On CI: Strategies for Controlling Vendors and JDK Sources

### 13.1. CI Managing Approved JDKs Itself

A pipeline managing JDK 17 via an environment variable:

**Set in the CI job:**

~~~bash
export JDK17_HOME=/opt/approved-jdks/temurin-17
~~~

**`gradle.properties` for this environment:**

~~~properties
org.gradle.java.installations.auto-detect=false
org.gradle.java.installations.auto-download=false
org.gradle.java.installations.fromEnv=JDK17_HOME
~~~

**`build.gradle`:**

~~~groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
        vendor = JvmVendorSpec.ADOPTIUM
    }
}
~~~

If the JDK 17 from the env var does not match the version/vendor, the build must fail. This is **intentional fail-fast behavior**. There is no network provisioning because `auto-download=false`.

**Note:** This `gradle.properties` serves as a CI-specific policy. Committing it directly to a repository used on macOS/Windows can prevent developers without `JDK17_HOME` from building. Typically, shared configuration lives in Git while machine-specific env vars/JDK locations live in CI or each user's Gradle User Home.

### 13.2. CI Allowing Gradle to Provision Toolchains

**`settings.gradle`:**

~~~groovy
plugins {
    id 'org.gradle.toolchains.foojay-resolver-convention' version '1.0.0'
}
~~~

**`gradle.properties`:**

~~~properties
org.gradle.java.installations.auto-download=true
~~~

**`build.gradle`** can use:

~~~groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
        vendor = JvmVendorSpec.ADOPTIUM
    }
}
~~~

In this mode, if a compatible JDK is missing, Gradle **can** download a JDK through the configured resolver. CI needs network access, trust in the download source, and proper storage/caching policy. Control the plugin version/source and JDK environment rather than assuming auto-download alone guarantees full supply-chain verification.

### 13.3. Pipeline Verification Commands

Useful commands:

~~~bash
./gradlew --version
./gradlew -q javaToolchains
./gradlew compileJava --info
./gradlew test
~~~

`javaToolchains` describes **available candidates**, whereas `compileJava --info`/test outcomes show whether the **actual tasks** ran properly. Do not delete `~/.gradle/caches` to “force JDK selection” when diagnosing vendors: check the toolchain spec, available installations, and Daemon state first.

## 14. Common Misunderstandings

### 14.1. “I Set `JAVA_HOME=JDK21`, Why Is the Compiler JDK 17?”

Because the project sets `java.toolchain.languageVersion=17`. Gradle does not have to use the shell's JDK. This is the intended behavior.

### 14.2. “I Declared `paths`, Why Did Gradle Still Pick Another JDK?”

Because `paths` **adds discovery locations**; it does not grant special precedence. With `auto-detect` enabled, Gradle sees other candidates and applies precedence rules. To enforce a vendor/implementation, declare it on the toolchain spec; for strict CI source control, disable auto-detection and supply only approved candidates.

### 14.3. “I Installed JDK 17, Why Does Gradle Say No Matching Toolchains?”

Check:
- Does `javaToolchains` list JDK 17?
- Is it a JRE or a JDK?
- Does vendor metadata match the requested `JvmVendorSpec`?
- Did you also request `JvmImplementation.J9`/native-image?
- Which OS/architecture is Gradle running on?
- Does the path point to the actual JDK home rather than a parent folder?
- If you recently changed environment settings/`gradle.properties`, do you need `./gradlew --stop`?

### 14.4. “Auto-Download Is Enabled, Yet It Still Fails”

Common causes:
- No **toolchain download repository/resolver** is configured.
- The settings plugin could not be resolved from the plugin repository.
- Network/proxy/TLS/authentication is blocked.
- The resolver does not provide the requested vendor/version/OS/architecture.
- Insufficient write permissions or disk space in Gradle User Home.
- `org.gradle.java.installations.auto-download=false` is set by a higher-precedence Gradle property source.
- An offline CI policy disallows downloading JDKs.

Fix it by identifying **which condition is missing**, rather than deleting the vendor rule or changing `languageVersion` just to make the build pass.

### 14.5. “Java 17 Compiled Cleanly, but Running on a Java 11 Machine Throws `UnsupportedClassVersionError`”

A Java 17 toolchain emits Java 17 bytecode unless you constrain the target with `options.release`. If the product must run on Java 11:
- Compile with JDK 17 using `options.release=11`.
- Test on a **Java 11 launcher** (requires a Java 11 toolchain installed/provisioned).
- Verify library dependencies/bytecode and other API/runtime constraints.

Selecting a compiler toolchain does not automatically make all outputs run on older Java versions.

### 14.6. “I Want to Use Strictly JDK Patch 17.0.13”

`JavaLanguageVersion.of(17)` filters only by **major version**. `vendor` does not pin patches either. If policy requires an exact security patch/vendor binary:
- Use a CI image/runner providing the vetted JDK patch.
- Restrict the installation sources Gradle can pick from.
- Verify metadata/vendor/JDK binary fingerprints in your organization's build pipeline.
- Manage JDK updates and audits securely.

Do not try `JavaLanguageVersion.of(17.0.13)`: the API takes a Java **major language version**, not a patch string like that.

### 14.7. “Toolchain Version Differs from `sourceCompatibility`”

`sourceCompatibility`/`targetCompatibility` describe language/bytecode levels; the toolchain describes the actual JDK/compiler. To restrict Java SE APIs, `options.release` is stronger than `sourceCompatibility`/`targetCompatibility` alone. Avoid letting them conflict without clear explanation.

## 15. Quick Troubleshooting Table

| Symptom | Common error source | Right action |
| --- | --- | --- |
| `No matching toolchains found` | No JDK meets version/vendor/implementation | Check `javaToolchains`; install/provision the right JDK |
| `No locally installed toolchains match and toolchain download repositories have not been configured` | Missing download resolver | Configure a settings resolver plugin or install the JDK manually |
| `JAVA_HOME` is Java 21 but build demands 17 | Gradle toolchain spec is 17 | Install JDK 17; no need to force the Daemon onto Java 17 |
| JDK is installed but absent from `javaToolchains` | Wrong path, auto-detect disabled, unsupported installation | Fix `paths`/`fromEnv`; check `bin/java` |
| JDK 17 is present but no compiler available | Might be a JRE, not a JDK | Install a full JDK; check `Is JDK` |
| Temurin exists yet `ADOPTIUM` fails to match | Actual vendor metadata/version differs from assumption | Inspect real `Vendor` and Gradle version; verify matching |
| JDK in `paths` is not selected | Custom paths do not receive higher priority | Check precedence, vendor filter, running Gradle JVM |
| `fromEnv` does not work | Provided a path instead of **variable names**, or env not exported | Use `fromEnv=JDK17_HOME` and export the variable before running Gradle |
| `paths` points to a folder holding multiple JDKs | Gradle does not recurse into custom paths | List each JDK home individually |
| Edited `gradle.properties` yet old JDK persists | Stale Daemon cache/detection | `./gradlew --stop` then `javaToolchains` |
| `javaToolchains` only shows Java 21 | JDK 17 not installed/discovered | Install JDK 17 or configure a resolver |
| `java { toolchain... }` fails without Java plugin | Missing Java extension | Apply the Java/Application plugin first |
| `vendor` declared without `languageVersion` | Invalid toolchain spec | Add `languageVersion` |
| `java -version` differs from `run` | Shell JVM differs from Gradle launcher | Check `javaLauncher`/project toolchain |
| `compileJava` uses Java 17 while `Test` uses Java 21 | Task override or custom toolchain | Check `tasks.withType(Test)`/`javaLauncher` |
| IDE build differs from terminal | IDE Gradle JVM differs from `JAVA_HOME` or daemon config | Align Gradle JVM settings and toolchain discovery |
| JDK provisioning blocked | Network/plugin repository/license policy | Use an approved local JDK or permitted resolver |
| `UnsupportedClassVersionError` | Target bytecode is too new for the runtime | Use compatible `options.release`/test runtime |

### 15.1. Ordered Diagnostic Workflow

1. **Determine whether the error is the Gradle JVM or the toolchain**: `./gradlew --version` and build script requirements.
2. **Read the actual requirements**: `languageVersion`, `vendor`, `implementation`, and any task overrides.
3. **Inspect candidates**: `./gradlew -q javaToolchains` and the `Location`, `Vendor`, `Is JDK`, and `Detected by` columns.
4. **Check sources**: auto-detect, `paths`, `fromEnv`, valid JDK home, `PATH`/`JAVA_HOME`.
5. **Check provisioning**: `auto-download` and download resolver settings.
6. **Check tasks**: `compileJava --info`/`run --info`, and Java toolchain runtime output if needed.
7. **If the environment just changed**: intentionally stop the Daemon and re-run the report.
8. **If CI and local differ**: compare Gradle Wrapper version, Gradle JVM, toolchain list, vendor, OS/architecture, and environment sources.
9. **If high reproducibility is required**: control JDK distro/patch and the test matrix, not just the major version.
10. **Fix only the broken layer**: do not switch every task to `JAVA_HOME` or disable vendor policy before finding the root cause.

## 16. Exercises with Answers

### Exercise 1 — Vendor

A build requires `JavaLanguageVersion.of(17)` and `JvmVendorSpec.ADOPTIUM`. The machine only has Microsoft JDK 17. May Gradle select Microsoft JDK?

**Answer:** No. The version matches, but the vendor does not. Temurin/Adoptium 17, compatible provisioning, or an intentional policy change is required.

### Exercise 2 — `fromEnv`

Given `org.gradle.java.installations.fromEnv=JDK17_HOME,JDK21_HOME`. What are the two tokens after `=`?

**Answer:** **Environment variable names**, not paths. Gradle reads the values of those variables as candidate installation directories.

### Exercise 3 — Paths

`org.gradle.java.installations.paths=/opt/jdks`, which contains subdirectories `temurin-17` and `temurin-21`. Does Gradle recursively detect both JDKs?

**Answer:** No. For custom paths, list **each JDK home directly**, such as `/opt/jdks/temurin-17,/opt/jdks/temurin-21`.

### Exercise 4 — Which JDK Is Selected First?

`paths` contains Java 17, while `JAVA_HOME` also points to Java 17 from another vendor. Does `paths` always win?

**Answer:** No. Both sources are treated as candidates, and Gradle applies precedence (current Daemon JVM, JDK vs. JRE, vendor, version, path) after filtering by the spec.

### Exercise 5 — Auto-Download

`auto-download=true`, there is no matching local JDK, and there is no toolchain resolver. Will Gradle definitely download a new JDK?

**Answer:** No. A **configured download repository/resolver** is required, not just enabling the flag.

### Exercise 6 — Gradle JVM vs. Toolchain

`JAVA_HOME` is Java 21; project `java.toolchain.languageVersion=17`. Can `compileJava` still use Java 17?

**Answer:** Yes, provided Gradle detects or provisions a matching Java 17. The Gradle Daemon JVM and the compiler toolchain are two separate layers.

### Exercise 7 — JRE vs. JDK

The `javaToolchains` report shows Java 17 with `Is JDK: false`. Is a `JavaCompile` task guaranteed to compile successfully?

**Answer:** No. `JavaCompile` needs a compiler; if it is only a JRE, `javac` may be absent. A proper JDK is required.

### Exercise 8 — Invalid Toolchain Spec

~~~groovy
java {
    toolchain {
        vendor = JvmVendorSpec.AMAZON
    }
}
~~~

**Answer:** Invalid in modern Gradle versions because only `vendor` is set without `languageVersion`. Add `languageVersion=JavaLanguageVersion.of(17)` or the actual required version.

### Exercise 9 — Runtime Different from Compiler

The project is Java 17, but `run` has `javaLauncher` overridden to Java 21. What does `Runtime.version().feature()` print?

**Answer:** `21`, because that is the JVM **executing the application**. Compiler and runtime do not have to match when explicitly overridden.

### Exercise 10 — `--release`

Using a JDK 17 compiler with `options.release=11`. Can source code call an API introduced in Java 17 that does not exist in Java 11?

**Answer:** The compiler will reject APIs absent from the Java 11 API surface, preventing successful compilation with APIs unsupported by a Java 11 runtime.

### Exercise 11 — Diagnostics

You just updated `JDK17_HOME`, yet `javaToolchains` still does not show the new location. What should you do before deleting caches?

**Answer:** Verify the variable is exported in the shell/CI, the path is a valid JDK home, and the `fromEnv` Gradle property is correct; if stale Daemon state is suspected, try `./gradlew --stop` and re-run the report.

### Exercise 12 — Hands-On Run

1. Create the project from section 11, run `javaToolchains`, and note which source detected JDK 17.
2. Run `./gradlew run --quiet` and check for `Gradle toolchain: OK` and `Java feature: 17`.
3. Add `vendor = JvmVendorSpec.ADOPTIUM` if Temurin 17 is on the machine, and run again.
4. Change `fromEnv` to an unset variable in a separate copy of the lab, disable auto-download, and observe Gradle reporting no matching toolchains (assuming no other valid source remains).
5. Restore the working configuration and re-run.
6. If JDK 21 is installed, try `tasks.named('run', JavaExec) { javaLauncher = javaToolchains.launcherFor { languageVersion = JavaLanguageVersion.of(21) } }` and explain how the output changes.

**Success criteria:** You can distinguish the Gradle JVM, Java toolchain, and task JVM; declare version/vendor/implementation; register local JDKs via `paths` or `fromEnv`; understand auto-provisioning conditions; and diagnose why Gradle did not pick the expected JDK.

## 17. Team Adoption Checklist

- [ ] Gradle Wrapper version supports the JDK used for the Gradle Daemon.
- [ ] Project toolchain explicitly declares `languageVersion`.
- [ ] Vendor is pinned only when required; avoid unnecessarily strict filters.
- [ ] Whenever vendor/implementation is set, `languageVersion` is also set.
- [ ] No absolute local JDK paths are placed in `build.gradle`.
- [ ] JDK locations are supplied via user/CI properties or env vars when needed.
- [ ] `paths` points directly to each JDK home, not a parent directory.
- [ ] `fromEnv` lists **variable names**, each holding a valid value.
- [ ] Nobody assumes custom paths outrank auto-detected sources.
- [ ] Auto-download has a real resolver plugin/repository and suitable egress policy.
- [ ] Do not rely on shell `java -version` to guess Gradle's compiler.
- [ ] Toolchains for `JavaCompile`, `Test`, `JavaExec`, and `Javadoc` are configured appropriately.
- [ ] `--release` is used whenever targeting a Java runtime older than the compiler toolchain.
- [ ] CI records the Gradle JVM, JDK candidates, and vendor/patch when reproducibility matters.
- [ ] IDE Gradle JVM setting is not confused with the project toolchain.
- [ ] Credentials/private keys are never stored in committed Gradle properties or build scripts.
- [ ] Testing covers the actual toolchain and runtime versions the product must support.

## 18. Official Gradle Documentation

- [Gradle — Toolchains for JVM Projects](https://docs.gradle.org/current/userguide/toolchains.html): toolchain version, vendor, implementation, auto-detection, custom locations, precedence, and provisioning.
- [Gradle — Build Environment Configuration](https://docs.gradle.org/current/userguide/build_environment.html): `org.gradle.java.home`, `org.gradle.java.installations.*`, Daemon JVM args, and property semantics.
- [Gradle — Toolchain Resolver Plugins](https://docs.gradle.org/current/userguide/toolchain_plugins.html): defining custom resolvers and toolchain download repositories.
- [Gradle — Java Toolchains API: `JvmVendorSpec`](https://docs.gradle.org/current/javadoc/org/gradle/jvm/toolchain/JvmVendorSpec.html): vendor constants and `matching`.
- [Gradle — JavaToolchainSpec API](https://docs.gradle.org/current/javadoc/org/gradle/jvm/toolchain/JavaToolchainSpec.html): `languageVersion`/`vendor`/`implementation`.
- [Gradle — Gradle Daemon](https://docs.gradle.org/current/userguide/gradle_daemon.html): the JVM running the Daemon and Daemon JVM criteria.
- [Gradle — Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html): Java tasks, the Java extension, and compiler/test/javadoc behavior.
- [Gradle — Application Plugin](https://docs.gradle.org/current/userguide/application_plugin.html): JavaExec `run` and application `mainClass`.
- [Gradle — Java Toolchain Service](https://docs.gradle.org/current/javadoc/org/gradle/jvm/toolchain/JavaToolchainService.html): `compilerFor`, `launcherFor`, and `javadocToolFor` providers.
- [Gradle — Task Configuration Avoidance](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html): lazy task registration/configuration instead of eager realization.
