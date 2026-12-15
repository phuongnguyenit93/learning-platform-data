# The Multi-Release Manifest Attribute and `META-INF/versions`

## Objective

A Multi-Release JAR (MR-JAR) allows a library to distribute **a single JAR file** that contains different versions of classes or resources for different Java versions. The JVM selects content matching the running runtime version; older runtimes continue using the base content at the JAR root.

This mechanism is useful when a library needs to take advantage of new APIs in newer JDKs, optimize an implementation, or provide version-specific resources while maintaining a single artifact usable across multiple Java generations.

For the JVM to treat a JAR as multi-release, the manifest must contain the following attribute in the main section:

```text
Multi-Release: true
```

Alternative content is placed under `META-INF/versions/<N>/`, where `N` is an integer Java version number of 9 or higher. For example, `META-INF/versions/17/` holds content for Java 17 and later.

## 1. Structure of a Multi-Release JAR

Suppose a library has a class `com.example.mr.FeatureMessage` and a resource `com/example/mr/build-info.txt`. The JAR can be organized as follows:

```text
feature-mr.jar
├── META-INF/
│   ├── MANIFEST.MF
│   └── versions/
│       ├── 9/
│       │   └── com/example/mr/
│       │       ├── FeatureMessage.class
│       │       └── build-info.txt
│       ├── 17/
│       │   └── com/example/mr/
│       │       ├── FeatureMessage.class
│       │       └── build-info.txt
│       └── 21/
│           └── com/example/mr/
│               ├── FeatureMessage.class
│               └── build-info.txt
└── com/example/mr/
    ├── FeatureMessage.class
    └── build-info.txt
```

The root directory holds the **base version**. Subdirectories of `META-INF/versions` hold alternative entries with the same logical path as the base entries. For example:

| Logical content | Base version | Java 17 alternative |
|---|---|---|
| Class | `com/example/mr/FeatureMessage.class` | `META-INF/versions/17/com/example/mr/FeatureMessage.class` |
| Resource | `com/example/mr/build-info.txt` | `META-INF/versions/17/com/example/mr/build-info.txt` |

The portion after `<N>/` is the relative path inside the JAR. Do not repeat `META-INF/versions` in the logical path.

## 2. Role of the Multi-Release Attribute

The JVM applies version-selection rules only to JARs that have `Multi-Release: true` in the main section of the manifest. If the attribute is absent or not set to `true`, `META-INF/versions` directories are not used as alternative content; the application receives the base version at the JAR root.

Minimal manifest:

```text
Manifest-Version: 1.0
Multi-Release: true

```

This is a manifest attribute, not a separate configuration file. It must be in the main section, before any blank line separating named sections. When using `jar --release N`, the JDK `jar` tool can also set the multi-release attribute on the artifact; you should still inspect the final manifest.

## 3. Which Version Does the JVM Select?

When looking up a class or resource in an MR-JAR, the runtime selects the entry with the highest version **not exceeding the running Java version**. If no matching alternative entry exists, the runtime uses the base version.

Example for a JAR containing base, 9, 17, and 21 versions:

| Runtime | Selected content | Reason |
|---|---|---|
| Java 8 | Base version at the JAR root | Java 8 does not apply the multi-release mechanism |
| Java 11 | `META-INF/versions/9/` | 9 is the highest version not exceeding 11 |
| Java 17 | `META-INF/versions/17/` | Exact runtime match exists |
| Java 20 | `META-INF/versions/17/` | 21 exceeds the runtime and is not selected |
| Java 21 or 24 | `META-INF/versions/21/` | 21 is the highest version not exceeding the runtime |

If a resource is not present in the selected version directory, lookup continues through lower applicable versions and then to the base version. Therefore, you do not need to duplicate every resource in all version directories; only add entries that actually need to change.

This rule applies to both classes and resources. When code calls `FeatureMessage.class.getResourceAsStream("build-info.txt")`, the corresponding resource in the MR-JAR is also selected according to the runtime version.

## 4. Keeping the Base Compatible and Overriding Safely

A common design is:

- The base version is compiled at the lowest Java level the library needs to support.
- Alternatives in `META-INF/versions/9`, `/17`, `/21` are compiled with the corresponding `javac --release`.
- Alternative classes keep the same binary name and remain compatible with callers compiled against the base version.

`--release N` controls both the bytecode level and the platform API set allowed during compilation. Using only `-source` or `-target` is not enough to prevent code from accidentally referencing APIs available only in newer JDKs.

Example base version for Java 8:

```java
package com.example.mr;

public final class FeatureMessage {
    private FeatureMessage() {}

    public static String message() {
        return "base implementation";
    }
}
```

Java 17 alternative with the same package, class name, and public signature:

```java
package com.example.mr;

public final class FeatureMessage {
    private FeatureMessage() {}

    public static String message() {
        return "version 17 implementation";
    }
}
```

Calling code is compiled against the base version. When running on Java 17+, the JVM selects the alternative class. Keeping the API compatible is critical: if the alternative removes a method or changes a signature that callers depend on, linkage errors such as `NoSuchMethodError` or `NoSuchFieldError` can occur.

## 5. Creating an MR-JAR with the JDK `jar` Tool

The complete example below creates a JAR with a Java 8 base version and alternatives for Java 9, 17, and 21. Each version provides the same API while returning a different message; the `build-info.txt` resource is also overridden per version.

Source structure:

```text
project/
├── src/
│   ├── base/com/example/mr/FeatureMessage.java
│   ├── base/com/example/mr/build-info.txt
│   ├── v9/com/example/mr/FeatureMessage.java
│   ├── v9/com/example/mr/build-info.txt
│   ├── v17/com/example/mr/FeatureMessage.java
│   ├── v17/com/example/mr/build-info.txt
│   ├── v21/com/example/mr/FeatureMessage.java
│   ├── v21/com/example/mr/build-info.txt
│   └── app/com/example/mr/Main.java
├── build/
└── manifest.mf
```

**Base version — `src/base/com/example/mr/FeatureMessage.java`**

```java
package com.example.mr;

public final class FeatureMessage {
    private FeatureMessage() {}

    public static String message() {
        return "base implementation";
    }
}
```

**Alternative version — e.g. `src/v17/com/example/mr/FeatureMessage.java`**

```java
package com.example.mr;

public final class FeatureMessage {
    private FeatureMessage() {}

    public static String message() {
        return "version 17 implementation";
    }
}
```

In the `v9` and `v21` source roots, keep the same package name, class name, and method signature, changing the return value to `version 9 implementation` and `version 21 implementation`, respectively.

The resource in each source root has corresponding content:

```text
base:  base resource
v9:    version 9 resource
v17:   version 17 resource
v21:   version 21 resource
```

**Test application — `src/app/com/example/mr/Main.java`**

```java
package com.example.mr;

import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.jar.JarFile;

public class Main {
    public static void main(String[] args) throws Exception {
        System.out.println(FeatureMessage.message());

        try (InputStream input =
                     FeatureMessage.class.getResourceAsStream("build-info.txt")) {
            if (input == null) {
                throw new IllegalStateException("build-info.txt not found");
            }
            String resource = new String(input.readAllBytes(), StandardCharsets.UTF_8);
            System.out.println("resource=" + resource);
        }

        if (args.length > 0) {
            try (JarFile jar = new JarFile(args[0])) {
                String multiRelease = jar.getManifest()
                        .getMainAttributes().getValue("Multi-Release");
                System.out.println("multiRelease=" + multiRelease);
            }
        }
    }
}
```

### Compiling on Windows PowerShell

Run from the `project` directory. Create the output directories:

```powershell
New-Item -ItemType Directory -Force build/base, build/v9, build/v17, build/v21, build/app
```

Compile the base version and each alternative:

```powershell
javac --release 8 -Xlint:-options -d build/base src/base/com/example/mr/FeatureMessage.java
javac --release 9 -d build/v9 src/v9/com/example/mr/FeatureMessage.java
javac --release 17 -d build/v17 src/v17/com/example/mr/FeatureMessage.java
javac --release 21 -d build/v21 src/v21/com/example/mr/FeatureMessage.java
```

`-Xlint:-options` merely suppresses the warning that `--release 8` is obsolete on newer compilers; it does not change the Java 8 compatibility level of the base bytecode.

Copy the resources into the matching package path of each output directory:

```powershell
Copy-Item src/base/com/example/mr/build-info.txt build/base/com/example/mr/
Copy-Item src/v9/com/example/mr/build-info.txt build/v9/com/example/mr/
Copy-Item src/v17/com/example/mr/build-info.txt build/v17/com/example/mr/
Copy-Item src/v21/com/example/mr/build-info.txt build/v21/com/example/mr/
```

Compile the test application against the base version:

```powershell
javac --release 17 -cp build/base -d build/app src/app/com/example/mr/Main.java
```

Create `manifest.mf` with the content:

```text
Manifest-Version: 1.0
Multi-Release: true

```

Package all versions into one JAR:

```powershell
jar --create --file build/feature-mr.jar --manifest manifest.mf -C build/base . --release 9 -C build/v9 . --release 17 -C build/v17 . --release 21 -C build/v21 .
```

`-C build/base .` places the base version at the JAR root. Each `--release N -C build/vN .` pair places the corresponding content under `META-INF/versions/N/`. Do not manually create a `META-INF/versions` directory and nest another `META-INF/versions` layer inside it; `jar --release` already creates the proper layout.

### Equivalent commands on Linux or macOS

Use `mkdir -p build/base build/v9 build/v17 build/v21 build/app` to create the directories. The `javac` and `jar` commands are identical to PowerShell. Resource copy commands:

```bash
cp src/base/com/example/mr/build-info.txt build/base/com/example/mr/
cp src/v9/com/example/mr/build-info.txt build/v9/com/example/mr/
cp src/v17/com/example/mr/build-info.txt build/v17/com/example/mr/
cp src/v21/com/example/mr/build-info.txt build/v21/com/example/mr/
```

## 6. Inspecting Structure and Manifest

List the JAR contents:

```powershell
jar --list --file build/feature-mr.jar
```

Verify the key entries:

```text
META-INF/MANIFEST.MF
com/example/mr/FeatureMessage.class
com/example/mr/build-info.txt
META-INF/versions/9/com/example/mr/FeatureMessage.class
META-INF/versions/17/com/example/mr/FeatureMessage.class
META-INF/versions/21/com/example/mr/FeatureMessage.class
META-INF/versions/21/com/example/mr/build-info.txt
```

Inspect the manifest using `jar` or `JarFile` and confirm `Multi-Release: true`. You can ask the `jar` tool to validate the consistency of the MR-JAR:

```powershell
jar --validate --file build/feature-mr.jar
```

On JDK 24.0.2, validation of the example JAR completes with exit code `0` and prints no errors.

For a JAR with a module descriptor, also inspect module information with `jar --describe-module --file <jar-file>`. Multi-release only governs version-based content selection; it does not replace properly designing the module descriptor, `requires`, `exports`, or `opens`.

## 7. Running and Observing Version Selection

Run the application on JDK 24.0.2. Windows uses `;` as the classpath separator:

```powershell
java -cp "build/app;build/feature-mr.jar" com.example.mr.Main build/feature-mr.jar
```

Stdout:

```text
version 21 implementation
resource=version 21 resource
multiRelease=true
```

JDK 24 selects version 21 because it is the highest version directory not exceeding the runtime.

On Linux or macOS, the classpath uses `:`:

```bash
java -cp "build/app:build/feature-mr.jar" com.example.mr.Main build/feature-mr.jar
```

### Testing different version levels

To test selection without installing multiple JDKs, you can use the system property `jdk.util.jar.version` as an override in a test environment:

```powershell
java '-Djdk.util.jar.version=17' -cp "build/app;build/feature-mr.jar" com.example.mr.Main
java '-Djdk.util.jar.version=8' -cp "build/app;build/feature-mr.jar" com.example.mr.Main
```

Observed output on JDK 24.0.2:

```text
jdk.util.jar.version=17:
version 17 implementation
resource=version 17 resource

jdk.util.jar.version=8:
base implementation
resource=base resource
```

This override is useful for testing JAR content selection. In normal deployment, let the runtime use its actual Java version; do not set this property as a substitute for testing on target JDKs.

## 8. Why Is the Manifest Required?

A JAR can contain `META-INF/versions/17/...` paths, yet if the manifest lacks `Multi-Release: true`, the JVM will not treat them as alternatives. The runtime continues using the classes and resources at the JAR root.

This was verified by creating a JAR with `META-INF/versions/9`, `/17`, and `/21` directories present but without the manifest attribute. Result on JDK 24.0.2:

```text
base implementation
resource=base resource
multiRelease=null
```

Therefore, when an application only runs the base version despite the JAR containing version directories, check the manifest before debugging code.

## 9. Resources Are Also Versioned

Multi-release is not only for `.class` files. Resources can be overridden under the same rules:

```text
com/example/mr/build-info.txt
META-INF/versions/17/com/example/mr/build-info.txt
```

When accessing a resource via standard APIs such as `Class.getResourceAsStream()` or `ClassLoader.getResourceAsStream()`, the runtime applies multi-release rules to the JAR. In this example, `FeatureMessage.class.getResourceAsStream("build-info.txt")` is used, so the resource is selected at the same version as the class.

If using low-level ZIP/JAR APIs to read physical entries, pay attention to the version mode of `JarFile`. Do not assume every ZIP-reading API automatically applies the same rules as the class loader.

## 10. Compatibility Rules When Designing

- **Keep the base version complete:** every class and resource needed by older runtimes must exist at the JAR root.
- **Keep API names and signatures stable:** alternative classes must be compatible with code compiled against the base version.
- **Compile with the right release:** use `javac --release N` for each source root so it does not accidentally reference APIs from a newer JDK.
- **Add alternatives only where beneficial:** there is no need to duplicate every class and resource in every version directory.
- **Use valid version numbers:** version directories must use integer numbers of 9 or higher, such as `9`, `17`, `21`; do not use `1.9`, `17-ea`, or `8`.
- **Inspect the final manifest:** `Multi-Release: true` must appear in the main section.
- **Inspect packaged contents:** use `jar --list` to verify paths inside `META-INF/versions/N` are correct and not nested with extra directories.
- **Test both fallback and overrides:** run the base version, at least one versioned runtime, and the newest expected runtime.
- **Sign after packaging:** if releasing a signed JAR, finish all modifications before signing; modifying the JAR after signing invalidates the signature.

## 11. Common Errors

- **Runtime always uses the base version:** check `Multi-Release: true`, the `META-INF/versions/N` location, and the path after `<N>/`.
- **Runtime picks the wrong version:** remember the JVM picks the highest version not exceeding the runtime; version directories higher than the runtime are ignored.
- **New class fails on older runtimes:** check that the base version has compatible bytecode/APIs and that a JDK-new-only class was not accidentally placed at the root.
- **`NoSuchMethodError` or `NoSuchFieldError`:** an alternative changed a signature that callers depend on; keep the binary API compatible.
- **Resource does not change:** place the resource at the same logical path under `META-INF/versions/N` and read it via standard resource APIs.
- **`jar --validate` reports errors:** check version directory names, entry layout, duplicate or invalid class versions, and the manifest.
- **JAR has version directories without the MR flag:** those entries are not treated as alternatives; inspect the manifest main section.
- **Wrong `--release` level used:** each source root must be compiled against the exact feature release that its version directory represents.
- **Modifying the artifact after signing:** regenerate the signature on the final JAR after all entries have been packaged.

## 12. Multi-Release JAR Release Checklist

- [ ] A base version exists at the JAR root for every class and resource needed to support older runtimes.
- [ ] The manifest main section contains `Multi-Release: true`.
- [ ] Each alternative resides under `META-INF/versions/N/` where `N` is an integer of 9 or higher.
- [ ] The path after `<N>/` matches the logical path of the base version.
- [ ] Each source root is compiled with the corresponding `javac --release N`.
- [ ] Alternative classes maintain binary API compatibility with the base version.
- [ ] Alternative resources reside at the exact package/resource path.
- [ ] `jar --list` shows the expected structure.
- [ ] `jar --validate` completes successfully.
- [ ] Runtime selection of the newest applicable version and fallback to the base version have been verified.
- [ ] If the JAR is signed, the signature was generated after finalizing all entries.

## References

1. [JEP 238: Multi-Release JAR Files](https://openjdk.org/jeps/238), goals, layout, and runtime-version entry selection rules.
2. [The jar Command — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jar.html), the `--release` option, creating, and validating JARs.
3. [The javac Command — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/javac.html), the `--release` option when compiling per Java version.
4. [Java API — JarFile](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/jar/JarFile.html), reading manifests and multi-release JAR versioning behavior.