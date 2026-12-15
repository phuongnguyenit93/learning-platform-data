# Platform Information and Compatibility of JMOD Packages

JMOD is the JDK's module packaging format, designed for tools such as `jmod` and `jlink` to package, inspect, and link modules. Beyond bytecode and `module-info.class`, a JMOD can contain native libraries, native commands, configuration, headers, legal documents, and man pages. Consequently, platform metadata and hash relationships play an important role when bringing a JMOD into a runtime image.

When evaluating a JMOD package, distinguish three types of information:

- **Target platform (`--target-platform`)** indicates which platform the module was packaged for, such as `windows-amd64`.
- **Module version (`--module-version`)** records the module's version in its descriptor.
- **Dependent module hashes (`--hash-modules`)** bind the packaged module to other modules that depend on it.

These three types of metadata answer different questions. They do not replace API testing, bytecode compatibility checks, digital signatures, or release processes.

## 1. What Does a JMOD Store?

A JMOD stores `module-info.class` and the module's files in separate sections. `jmod list` displays entry paths prefixed with their section name.

| Section | Typical Contents | Packaging Option |
| --- | --- | --- |
| `classes/` | Compiled classes, Java resources, and `module-info.class` | `--class-path` |
| `bin/` | Native commands accompanying the module | `--cmds` |
| `conf/` | Editable configuration files | `--config` |
| `include/` | Headers used for native/JNI integration | `--header-files` |
| `legal/` | Licenses and legal notices | `--legal-notices` |
| `lib/` | Native libraries and runtime components | `--libs` |
| `man/` | Manual pages | `--man-pages` |

Not every JMOD contains all sections. For example, a JMOD for a pure Java library might contain only `classes/`; a JMOD for a JDK module may additionally contain `bin/`, `conf/`, `include/`, `legal/`, and `lib/`.

Inspect package contents:

```bash
jmod list path/to/module.jmod
```

Read the descriptor and metadata:

```bash
jmod describe path/to/module.jmod
```

Extract to inspect actual files:

```bash
jmod extract --dir extracted path/to/module.jmod
```

In the extracted directory, `classes/module-info.class` is the compiled descriptor. Use `jmod` to list, describe, and extract; do not rely on filenames to guess section contents.

## 2. `--target-platform` — Target Platform Metadata

`jmod create` supports `--target-platform` to label the platform the module targets:

```bash
jmod create \
    --class-path build/classes/com.example.nativeapi \
    --target-platform windows-amd64 \
    build/jmods/com.example.nativeapi.jmod
```

The value is a platform string, typically expressing the operating system and architecture. For example, a JDK JMOD on Windows may display:

```text
platform windows-amd64
```

A JMOD for a Linux platform might carry a label such as `linux-x64`. Obtain the value from the JDK used to link the image instead of guessing the name:

```powershell
jmod describe "$env:JAVA_HOME\jmods\java.base.jmod" | Select-String '^platform '
```

On Bash:

```bash
jmod describe "$JAVA_HOME/jmods/java.base.jmod" | grep '^platform '
```

### Why Does Target Platform Affect Compatibility?

A JMOD can contain native libraries, native commands, and components dependent on the OS ABI. When `jlink` resolves modules to create an image, target platform metadata must be compatible with the other platform modules.

For example, the current JDK has `java.base.jmod` labeled `windows-amd64`. If you add a JMOD with `platform linux-x64`, resolution may fail with an error similar to:

```text
Error: Module java.base has constraints on target platform (windows-amd64)
that conflict with other modules: linux-x64
```

This is a platform incompatibility error. Use a JMOD built for the same target platform as the JDK/platform JMODs used to create the image.

### Absence of `platform` Does Not Mean Portable

`--target-platform` is metadata that may not appear in a JMOD. If `jmod describe` does not print a `platform` line, it simply means the package does not declare that label. It does not prove that native libraries or commands inside can run on every operating system.

Platform metadata also does not describe every environmental constraint, such as libc version, specific ABI, CPU instruction set, or system libraries required by native code. Those requirements must still be identified and tested during the build/release process.

## 3. `--module-version` — Module Version

A JMOD can record a module version using `--module-version`:

```bash
jmod create \
    --class-path build/classes/com.example.lib \
    --module-version 1.2.0 \
    build/jmods/com.example.lib.jmod
```

When described, the name and version are displayed together:

```text
com.example.lib@1.2.0
exports com.example.lib
requires java.base mandated
```

This version is metadata in the module descriptor. It helps tools and operators identify the module version, but does not by itself prove that two versions are binary-compatible or API-compatible.

Do not confuse `--module-version` with:

- The running JDK/JVM version.
- The JMOD format version.
- The Java bytecode or API level targeted by the source code.
- The version of the native ABI or operating system.

If you need to compile for a specific Java level, use `javac --release` and test on the corresponding runtime. `--module-version` does not replace that compilation option.

## 4. `--hash-modules` — Binding Dependent Modules

A module can be packaged along with hashes of other modules that directly or indirectly depend on it. This helps the module resolver detect when a dependent module has been modified compared to the contents recorded when the hash was generated.

`jmod create` supports generating hashes directly during packaging:

```bash
jmod create \
    --class-path build/classes/com.example.lib \
    --module-path build/app-mods \
    --hash-modules 'com\.example\.app' \
    --module-version 1.2.0 \
    --target-platform windows-amd64 \
    build/jmods/com.example.lib.jmod
```

The regex after `--hash-modules` selects the names of dependent modules to be bound. In the example, the `com.example.lib` package stores the hash of `com.example.app` because the app depends on the lib.

If the JMOD has already been created, you can update the hashes with the `jmod hash` command:

```bash
jmod hash \
    --module-path build/app-mods \
    --hash-modules 'com\.example\.app' \
    build/jmods/com.example.lib.jmod
```

Add `--dry-run` to preview the expected hashes without writing changes:

```bash
jmod hash --dry-run \
    --module-path build/app-mods \
    --hash-modules 'com\.example\.app' \
    build/jmods/com.example.lib.jmod
```

When running `jmod describe`, stored hashes are displayed in the format:

```text
hashes com.example.app SHA-256 <module-hash>
```

The SHA-256 here is a module content hash used for the binding relationship between modules. It is not a publisher's digital signature and does not replace verifying checksums of files downloaded from a release source.

### When Does the Resolver Check the Hash?

When `jlink` resolves the module graph, it checks recorded hashes against the contents of the supplied dependent modules. If the JAR of `com.example.app` is modified after the hash was generated, image linking may fail with an error such as:

```text
Error: Hash of com.example.app (...) differs to expected hash (...)
recorded in com.example.lib
```

This is a consistency check on the module set. When legitimately updating the app, you need to regenerate the hash in the JMOD of the module that the app depends on, then retest the entire module graph.

## 5. Complete Example: JMOD with Version, Target Platform, and Module Hash

The example below has two modules:

- `com.example.lib` provides the `Api.message()` API and is packaged as a JMOD.
- `com.example.app` depends on the library and is packaged as a modular JAR.

The library JMOD records version `1.2.0`, target platform `windows-amd64`, and the hash of the app module.

### Directory Structure

```text
src/
├── com.example.lib/
│   ├── module-info.java
│   └── com/example/lib/Api.java
└── com.example.app/
    ├── module-info.java
    └── com/example/app/Main.java
```

`src/com.example.lib/module-info.java`:

```java
module com.example.lib {
    exports com.example.lib;
}
```

`src/com.example.lib/com/example/lib/Api.java`:

```java
package com.example.lib;

public final class Api {
    private Api() { }

    public static String message() {
        return "JMOD linked";
    }
}
```

`src/com.example.app/module-info.java`:

```java
module com.example.app {
    requires com.example.lib;
}
```

`src/com.example.app/com/example/app/Main.java`:

```java
package com.example.app;

import com.example.lib.Api;

public class Main {
    public static void main(String[] args) {
        System.out.println(Api.message());
    }
}
```

### Step 1 — Compile Both Modules

Run from the root directory containing `src/`:

```bash
mkdir -p build/mods build/app-mods build/lib-jmods
javac --release 17 --module-source-path src -d build/mods \
    -m com.example.lib,com.example.app
```

`--release 17` controls the Java API and target bytecode of the source code. It is independent of the `--module-version` metadata recorded in the JMOD.

### Step 2 — Package the App as a Modular JAR

```bash
jar --create \
    --file build/app-mods/com.example.app.jar \
    --main-class com.example.app.Main \
    -C build/mods/com.example.app .
```

The app JAR is an explicit named module because it contains `module-info.class`. It is also the input for the JMOD to record a hash for the dependent module.

### Step 3 — Create the Library JMOD

On Windows PowerShell, use the target platform obtained from the corresponding Windows JDK:

```powershell
jmod create `
    --class-path build/mods/com.example.lib `
    --module-path build/app-mods `
    --hash-modules 'com\.example\.app' `
    --module-version 1.2.0 `
    --target-platform windows-amd64 `
    build/lib-jmods/com.example.lib.jmod
```

On Linux/macOS, the equivalent command uses `\` for line continuation and replaces `windows-amd64` with the target JDK's target platform.

### Step 4 — Inspect Metadata and Contents

```bash
jmod describe build/lib-jmods/com.example.lib.jmod
jmod list build/lib-jmods/com.example.lib.jmod
```

The description output has a structure similar to:

```text
com.example.lib@1.2.0
exports com.example.lib
requires java.base mandated
platform windows-amd64
hashes com.example.app SHA-256 <module-hash>
```

`jmod list` for a pure Java library JMOD displays:

```text
classes/module-info.class
classes/com/example/lib/Api.class
```

### Step 5 — Link a Runtime Image Using the JMOD

Place JDK `jmods`, the app JAR, and the library JMOD on the same module path. On Linux/macOS:

```bash
jlink --module-path "$JAVA_HOME/jmods:build/app-mods:build/lib-jmods" \
    --add-modules com.example.app \
    --output build/runtime
```

On Windows PowerShell:

```powershell
$modulePath = "$env:JAVA_HOME\jmods;build/app-mods;build/lib-jmods"
jlink --module-path $modulePath `
    --add-modules com.example.app `
    --output build/runtime
```

`jlink` resolves `com.example.app`, reads the `com.example.lib` dependency from the JMOD, checks the target platform and hash, and creates the runtime image.

Run the application using the runtime in the image:

```bash
build/runtime/bin/java --module com.example.app/com.example.app.Main
```

Standard output result:

```text
JMOD linked
```

### Step 6 — Test a Hash Mismatch

After creating a JMOD with a hash, modify the bytecode of `com.example.app` while keeping the old JMOD. When re-running `jlink`, the resolver detects that the app hash no longer matches the hash stored in `com.example.lib` and refuses to link the image.

To update validly, regenerate the hash:

```bash
jmod hash --module-path build/app-mods \
    --hash-modules 'com\.example\.app' \
    build/lib-jmods/com.example.lib.jmod
```

Then re-run `jmod describe` and `jlink` to verify.

## 6. JMOD Is Only Used at Link Time

JMOD is not a standard modular JAR. Use `jmod` to package and inspect, then use `jlink` to link a runtime image.

Do not place a JMOD on the `java` command's runtime module path like a JAR. For example:

```bash
java --module-path build/lib-jmods/com.example.lib.jmod --list-modules
```

The runtime launcher rejects the JMOD with the error:

```text
java.lang.module.FindException:
JMOD format not supported at execution time
```

If you need to distribute a library for applications to run directly with `java --module-path`, use a modular JAR. JMOD is appropriate when you need to package additional native files, configuration, headers, or metadata for `jlink`.

## 7. JDK Version and Bytecode Compatibility

A JMOD carries the module descriptor and packaged class files. The following factors need to be considered separately:

| Factor | How to Check | Meaning |
| --- | --- | --- |
| Target platform | `jmod describe` and `jlink` | Whether the module has a target platform compatible with the platform JMODs |
| Module version | `jmod describe` | Identifies the module version; does not automatically guarantee API compatibility |
| Module hashes | `jmod describe`, `jmod hash`, `jlink` | Checks whether dependent modules still match the recorded contents |
| Java API/bytecode release | `javac --release`, testing on target runtime | Controls the Java API and bytecode level used by the source code |
| Native ABI/dependencies | Testing on target OS/CPU | Verifies that native libraries work in the actual deployment environment |

You should create JMODs using `jmod` and JDK `jmods` from the same toolchain intended to run `jlink`. Avoid mixing JMODs from multiple JDK releases, vendors, or target platforms without verification. When upgrading the JDK, rebuild or re-verify JMODs, hashes, and runtime images with the target toolchain.

`--target-platform` is only platform-identifying metadata; it does not check all OS native dependencies. `--module-version` is only version metadata; it does not replace semantic versioning, compatibility testing, or `javac --release`.

## 8. Common Errors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `JMOD format not supported at execution time` | Passing JMOD to `java`'s runtime module path | Use a modular JAR when running directly or use JMOD as input to `jlink` |
| `Module ... has constraints on target platform ... that conflict` | JMOD has a `--target-platform` different from the JDK/platform JMODs | Use the proper JMOD for the target OS/architecture and matching target JDK |
| `Two versions of module ... found` | Module path contains multiple JMODs/JARs with the same module name | Remove duplicates and keep only one version for resolution |
| `Hash of ... differs to expected hash` | Dependent module changed after the hash was generated | Verify the change, regenerate the hash with `jmod hash`, then re-run `jlink` |
| No `platform` line seen in `jmod describe` | JMOD does not declare target-platform | Check native sources and deployment requirements; do not assume the package is portable |
| Unexpected module version | Package was created without passing `--module-version` or wrong artifact was used | Inspect the exact file with `jmod describe` and repackage if needed |
| Missing native library at runtime | Library was not placed in the proper section or targets the wrong platform | Check `jmod list`, `--libs`, target platform, and native dependencies on the target machine |

## 9. Pre-Release Verification Workflow

1. Identify the target OS, architecture, and JDK release.
2. Use the target JDK to check the target platform in `java.base.jmod`.
3. Inspect the module descriptors and dependencies of input modules.
4. Create the JMOD with `--module-version`; add `--target-platform` when the package needs platform constraints.
5. Use `--hash-modules` or `jmod hash` if dependent modules need to be bound.
6. Run `jmod describe` to check version, platform, requires, and hashes.
7. Run `jmod list` to verify classes, native libraries, commands, config, and legal files are packaged.
8. Run `jlink` with the matching JDK `jmods` and module path to validate the entire graph.
9. Run the image on the target platform and test actual native/API behavior.
10. When changing a hashed module, update the hash and relink the image.

## Key Takeaways

- JMOD can contain more sections than class files; `jmod list` shows the actual contents.
- `--target-platform` labels the OS/architecture and helps `jlink` detect modules from mismatched platforms.
- The absence of a `platform` line does not prove a JMOD containing native code is portable.
- `--module-version` is module version metadata, not a guarantee of API/bytecode compatibility.
- `--hash-modules` stores hashes of dependent modules; the resolver can reject the graph when contents change.
- JMOD hashes are not digital signatures or download checksums.
- JMOD is for packaging/linking tools; use modular JARs for the runtime module path.
- Use `jmod` and `jlink` from a toolchain matching the JDK release and target platform of the image.

## References

- [The `jmod` Command — JDK 24 Tool Specification](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jmod.html)
- [The `jlink` Command — JDK 24 Tool Specification](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jlink.html)
- [Java Platform Module System — JEP 261](https://openjdk.org/jeps/261)