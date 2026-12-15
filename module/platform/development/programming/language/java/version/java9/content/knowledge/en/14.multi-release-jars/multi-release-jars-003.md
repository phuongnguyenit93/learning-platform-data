# Runtime Version Class Selection Rules in Multi-Release JARs

A Multi-Release JAR (MR-JAR) allows a single JAR to contain multiple versions of the same class or resource to run on different Java versions. The runtime chooses the appropriate version based on the **feature version** of the running JVM itself. For example, if a JAR contains a base version, a Java 17 version, and a Java 21 version, JDK 24 selects the Java 21 version; JDK 17 selects the Java 17 version; runtimes without a matching alternative use the base version.

MR-JAR is a standard JDK feature since Java 9, useful when a library needs to preserve compatibility on an older baseline while leveraging APIs or optimizations on newer JDKs. A single JAR can serve multiple runtimes without changing the artifact name.

## 1. Structure of a Multi-Release JAR

An MR-JAR keeps baseline classes and resources in the JAR root directory. Alternative versions reside under `META-INF/versions/<N>/`, where `N` is a Java feature version of 9 or higher.

Example:

```text
version-choice.jar
├── META-INF/
│   ├── MANIFEST.MF
│   └── versions/
│       ├── 17/
│       │   └── com/acme/version/VersionChoice.class
│       └── 21/
│           └── com/acme/version/VersionChoice.class
└── com/
    └── acme/
        └── version/
            ├── Main.class
            └── VersionChoice.class
```

The logical path of the `VersionChoice.class` entries is identical. The copy in the root directory is the baseline; the copies in `versions/17` and `versions/21` override that class on matching runtimes.

Do not use version numbers such as `1.7`, `17.0.1`, or arbitrary directory names. The directory name must be an integer feature version, such as `9`, `11`, `17`, or `21`.

## 2. Enabling Multi-Release Mode in the Manifest

Merely having a `META-INF/versions` directory is not enough to create an MR-JAR. The manifest must declare the `Multi-Release: true` attribute in the main section:

```text
Manifest-Version: 1.0
Multi-Release: true

```

This attribute tells the runtime that the archive contains version-specific alternative entries. If it is missing or has any value other than `true`, paths under `META-INF/versions` are not used to override classes or resources at the root.

The manifest must end its main section with a blank line. Use the proper JAR manifest when packaging; verify again with `jar --list` and `jar --validate`.

## 3. Runtime Class Selection Rules

When a class loader needs to read a logical path in an MR-JAR with `Multi-Release: true` enabled, the runtime checks version directories in descending order:

1. Obtain the runtime's feature version; for example, JDK 24 has feature version `24`.
2. Look for the corresponding entry in `META-INF/versions/24/`, then step down through `META-INF/versions/9/`.
3. Select the first entry that exists—that is, the entry with the highest version not exceeding the runtime version.
4. If no matching versioned entry exists, use the entry in the JAR root directory.

Example with a JAR that only contains a base version, `versions/17`, and `versions/21`:

| Runtime | Selected entry | Reason |
|---|---|---|
| Java 8 | Base version | Runtimes prior to Java 9 do not apply the MR-JAR mechanism. |
| Java 9 | Base version | No versioned entry exists with a version less than or equal to 9. |
| Java 17 | `META-INF/versions/17/...` | Version 17 exists and no higher matching version exists. |
| Java 20 | `META-INF/versions/17/...` | Version 21 is higher than the runtime and is skipped. |
| Java 21 | `META-INF/versions/21/...` | Version 21 matches the runtime. |
| Java 24 | `META-INF/versions/21/...` | Version 21 is the highest version not exceeding 24. |

The runtime does not require directories for every Java version. Create alternatives only when you genuinely need a different implementation or want to use newer APIs.

## 4. Baseline and Alternative Versions

The baseline consists of the classes and resources in the root directory. It must run on the lowest Java version that the library commits to supporting. Every class referenced by the baseline must also be compatible with that version.

For example, a library supporting Java 9 and later can compile its baseline with `javac --release 9`. The alternative in `versions/17` can be compiled with `--release 17` and use APIs added in Java 17. The `versions/21` version can use Java 21 APIs.

```shell
javac --release 9  -d base-classes  base-src/com/acme/version/*.java
javac --release 17 -d v17-classes   v17-src/com/acme/version/VersionChoice.java
javac --release 21 -d v21-classes   v21-src/com/acme/version/VersionChoice.java
```

`--release N` constrains both the class-file target and the set of Java APIs the source is allowed to use. As a result, the baseline cannot accidentally call APIs that exist only on newer runtimes.

You do not have to create versions for Java 17 or 21 just because those versions exist. If the baseline already meets performance and behavioral requirements, newer runtimes can continue using the baseline.

## 5. API Consistency Across Versions

Alternative classes must keep the contract visible to consumers consistent across runtimes. In particular, do not design a versioned variant whose public API differs from the baseline such that consumers would need to compile against a different set of methods depending on the runtime.

The JAR tool provides `jar --validate` to verify that the APIs exported by an MR-JAR are consistent across releases. It also detects cases where a new public class appears only in a versioned directory without a corresponding entry in the baseline.

```shell
jar --validate --file version-choice.jar
```

For a valid archive, the command exits successfully. Run this check on the built artifact before release. This check does not replace behavioral tests, binary compatibility tests, or testing on each target runtime.

Internal implementations may differ per version as long as the required API contract remains stable. If you need to add a new public API, design a clear compatibility strategy rather than merely adding a class to a versioned directory.

## 6. Creating a Multi-Release JAR with `jar`

The example below creates a library with a Java 9 baseline and two alternatives for Java 17 and Java 21.

Source structure:

```text
project/
├── manifest.mf
├── base-src/com/acme/version/
│   ├── Main.java
│   └── VersionChoice.java
├── v17-src/com/acme/version/VersionChoice.java
└── v21-src/com/acme/version/VersionChoice.java
```

**Manifest — `manifest.mf`:**

```text
Manifest-Version: 1.0
Multi-Release: true

```

**Baseline — `base-src/com/acme/version/VersionChoice.java`:**

```java
package com.acme.version;

public final class VersionChoice {
    private VersionChoice() {
    }

    public static String selected() {
        return "base implementation";
    }
}
```

**Entry point — `base-src/com/acme/version/Main.java`:**

```java
package com.acme.version;

public class Main {
    public static void main(String[] args) {
        System.out.println(VersionChoice.selected());
    }
}
```

**Java 17 version — `v17-src/com/acme/version/VersionChoice.java`:**

```java
package com.acme.version;

public final class VersionChoice {
    private VersionChoice() {
    }

    public static String selected() {
        String label = " Java 17+ implementation ";
        return label.strip();
    }
}
```

`String.strip()` has existed since Java 11, so this source is compiled with `--release 17` and is selected only by Java 17 and later runtimes.

**Java 21 version — `v21-src/com/acme/version/VersionChoice.java`:**

```java
package com.acme.version;

public final class VersionChoice {
    private VersionChoice() {
    }

    public static String selected() {
        return "Java 21+ implementation";
    }
}
```

### Compiling and packaging

Run these commands from the `project/` directory using JDK 17 or later:

```shell
javac --release 9  -d base-classes base-src/com/acme/version/*.java
javac --release 17 -d v17-classes v17-src/com/acme/version/VersionChoice.java
javac --release 21 -d v21-classes v21-src/com/acme/version/VersionChoice.java

jar --create --file version-choice.jar --manifest manifest.mf -C base-classes .
jar --update --file version-choice.jar --release 17 -C v17-classes .
jar --update --file version-choice.jar --release 21 -C v21-classes .
```

`--release 17` and `--release 21` in the `jar --update` commands place the following files into `META-INF/versions/17` and `META-INF/versions/21`. This is a `jar` tool option, distinct from `javac --release` used to compile sources.

### Inspecting archive contents

```shell
jar --list --file version-choice.jar
jar --validate --file version-choice.jar
```

The archive listing should show the baseline at `com/acme/version/VersionChoice.class` and the alternatives at `META-INF/versions/17/...` and `META-INF/versions/21/...`. `jar --validate` verifies API consistency across releases.

## 7. Running the Same JAR on Different Runtimes

Run the application on JDK 24:

```shell
java -cp version-choice.jar com.acme.version.Main
```

Stdout on JDK 24.0.2:

```text
Java 21+ implementation
```

JDK 24 selects version 21 because it is the highest version directory not exceeding feature version 24.

To test selection as runtime 17 on a newer JDK, you can use the testing property `jdk.util.jar.version`:

```shell
java -Djdk.util.jar.version=17 -cp version-choice.jar com.acme.version.Main
```

Stdout on JDK 24.0.2 with version override 17:

```text
Java 17+ implementation
```

This is a way to check entry selection on a newer JDK. Before releasing, still run tests on the actual JDKs your library commits to supporting, because the version override does not replace verifying the full runtime, verifier, and API availability of each JDK.

## 8. Inspecting the Selected Entry with `JarFile`

Distinguish the application's class loader from direct JAR-reading APIs. Older `JarFile` constructors, such as `new JarFile(file)`, use the base version to preserve traditional archive-reading behavior. Therefore, calling `getJarEntry()` on such an instance does not automatically return the entry for the current runtime.

To read the runtime-specific view, pass `JarFile.runtimeVersion()` to the constructor accepting `Runtime.Version`:

```java
import java.io.File;
import java.util.jar.JarEntry;
import java.util.jar.JarFile;

public class InspectMultiReleaseJar {
    public static void main(String[] args) throws Exception {
        File file = new File(args[0]);

        try (JarFile jar = new JarFile(
                file, true, JarFile.OPEN_READ, JarFile.runtimeVersion())) {
            JarEntry entry = jar.getJarEntry(
                    "com/acme/version/VersionChoice.class");

            System.out.println("runtime version: " + jar.getVersion());
            System.out.println("selected entry: " + entry.getRealName());
        }
    }
}
```

On JDK 24.0.2 with the example JAR, output:

```text
runtime version: 24
selected entry: META-INF/versions/21/com/acme/version/VersionChoice.class
```

To inspect a specific release, pass `Runtime.Version.parse("17")` instead of `JarFile.runtimeVersion()`. To read the baseline, pass `JarFile.baseVersion()`. `JarEntry.getRealName()` reports the actual physical entry path that was selected.

Do not confuse `JarFile` with `ZipFile`: `JarFile` has multi-release-aware APIs and can return a versioned view; `ZipFile` is a raw ZIP reader and does not automatically apply MR-JAR logical entry selection rules.

## 9. Analyzing the Right Version with `jdeps`

`jdeps` has a `--multi-release N` option to analyze the class variant corresponding to a target release. This matters when the 17 and 21 versions have different dependencies.

```shell
jdeps --multi-release 17 -verbose:class version-choice.jar
jdeps --multi-release 21 -verbose:class version-choice.jar
```

`--multi-release 17` tells `jdeps` to analyze the release 17 view; `--multi-release 21` analyzes the release 21 view. This is a version selection for static analysis and does not alter the running runtime.

Do not analyze an MR-JAR using a single default release and conclude that every version of a class has the same dependencies. Analyze all releases that the project actually supports.

## 10. Rules Applying to Classpath and Module Path

An MR-JAR can be used whether the JAR is on the classpath or on the module path. The runtime applies versioned entry selection within the archive when loading classes and resources. Where the JAR is placed still determines how the module system views dependencies; an MR-JAR does not automatically turn a JAR without a module descriptor into an explicit named module.

If the same class exists in multiple JARs on the classpath, classpath order still determines which archive is searched first. Version selection applies only inside the chosen JAR; MR-JAR does not change precedence between JARs.

## 11. Common Errors

| Symptom | Cause | Resolution |
|---|---|---|
| Runtime always uses the baseline. | Manifest lacks `Multi-Release: true`, manifest is in the wrong location, or version directory names are invalid. | Check the manifest and `jar --list --file`. |
| JDK 24 does not pick version 21. | Entry is not under `META-INF/versions/21/`, or the JAR is not marked multi-release. | Check the exact archive path and manifest. |
| JDK 17 tries to use a Java 21 class. | Version structure is misconfigured or raw entries are being read instead of an MR-aware view. | Check class loader / `JarFile` API usage and version directories. |
| Newer runtime still uses version 17. | No higher matching version directory exists, or the newer version was not packaged into the JAR. | Check `jar --list` and rebuild the artifact. |
| `NoSuchMethodError` or `LinkageError` on a runtime. | Versioned class has an API or bytecode incompatible with consumers or that runtime's dependencies. | Keep the API stable, compile with the proper `--release`, and test on target runtimes. |
| `jar --validate` reports inconsistent API. | A versioned class alters the public API or adds a public class absent from the baseline. | Align the API contract across releases and revalidate. |
| `JarFile` reads the base version while the class loader uses the newer one. | Using an older `JarFile` constructor, which opens the base version. | Use the constructor taking `JarFile.runtimeVersion()` when a runtime view is needed. |
| `jdeps` reports dependencies different from the running application. | Analyzing the wrong release or only a single variant. | Use `jdeps --multi-release N` for each target release. |

The runtime selects the appropriate versioned entry before defining the class. If the selected version fails verification, lacks dependencies, or is incompatible, the JVM does not automatically fall back to a lower version or the baseline. You must fix the artifact and retest.

## 12. MR-JAR Release Process

1. Determine the lowest Java baseline that needs to be supported.
2. Compile baseline sources with `javac --release <baseline>`.
3. Create versioned implementations only for releases that genuinely need optimizations or new APIs.
4. Compile each variant with its corresponding `javac --release <N>`.
5. Create a manifest with `Multi-Release: true` and package variants under `META-INF/versions/<N>/`.
6. Run `jar --list` to verify layout and `jar --validate` to check API consistency.
7. Run the application on each supported JDK; `jdk.util.jar.version` can be used for quick selection checks during development.
8. Run `jdeps --multi-release N` for each supported release and handle differing dependencies.
9. Verify checksums, final artifact contents, and run integration tests before release.

## 13. Checklist

- Manifest has `Multi-Release: true` in the main section.
- Baseline resides at normal class/resource paths inside the JAR.
- Each alternative resides directly under `META-INF/versions/<N>/` with `N` as a feature version of 9 or higher.
- Runtime selects the highest version not exceeding the current feature version; otherwise it uses the baseline.
- Baseline sources use only APIs available in the baseline release.
- Each variant is compiled with the appropriate `javac --release`.
- Public APIs across releases are consistent and `jar --validate` succeeds.
- Tested on target runtimes and each variant analyzed with `jdeps --multi-release N`.
- When reading directly with `JarFile`, explicitly select `runtimeVersion()`, a specific version, or `baseVersion()`.

## References

- [JEP 238 — Multi-Release JAR Files](https://openjdk.org/jeps/238)
- [Java API — `JarFile` (Java SE 24)](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/jar/JarFile.html)
- [Java API — `Runtime.Version` (Java SE 24)](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/Runtime.Version.html)
- [The `jar` Command — JDK 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jar.html)
- [The `jdeps` Command — JDK 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jdeps.html)