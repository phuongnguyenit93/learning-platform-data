# Rules for Classes, Resources, and META-INF Directories in Multi-Release JARs

A Multi-Release JAR (MR-JAR) allows a single JAR to provide different versions of classes or resources depending on the running Java version. The JAR keeps a base version in the root directory and can place alternative versions inside numbered directories under `META-INF/versions`.

Since Java 9, the JVM can select the version best matching the current runtime. For example, a Java 17 runtime prefers contents in `META-INF/versions/17`; if there is no version 17 entry for a given path, the runtime can use the nearest lower version that is not below 9. If no matching alternative exists, the runtime uses the content at the root directory.

MR-JARs are valuable when a library must support multiple Java versions while still taking advantage of newer APIs or implementation optimizations on newer runtimes. However, the rules governing classes, resources, and `META-INF` differ. In particular, `META-INF` contents cannot be arbitrarily versioned.

## 1. Structure of a Multi-Release JAR

An MR-JAR has the general layout:

~~~text
library.jar
├── META-INF/
│   └── MANIFEST.MF
├── com/example/library/
│   ├── Api.class
│   └── messages.properties
└── META-INF/
    └── versions/
        ├── 9/
        │   └── module-info.class
        └── 17/
            └── com/example/library/
                ├── Api.class
                └── messages.properties
~~~

Key parts:

- The root directory contains the base version of classes and resources.
- `META-INF/versions/9` contains entries that apply starting from Java 9.
- `META-INF/versions/17` contains entries that apply starting from Java 17.
- The manifest at `META-INF/MANIFEST.MF` must contain `Multi-Release: true` in its main section for the runtime to enable MR-JAR lookup.
- `module-info.class` has special rules and can be placed in `META-INF/versions/9` or a higher version directory.

A JAR that merely contains a `META-INF/versions` directory is not necessarily an MR-JAR. If the manifest does not declare `Multi-Release: true`, the runtime does not apply version selection rules to those entries.

### 1.1. How the runtime selects entries

For each class or resource path, the runtime chooses the entry with the highest version number not exceeding the runtime version.

For example, suppose a JAR has the following entries:

| Entry | Content |
|---|---|
| Root directory | Base version |
| `META-INF/versions/9` | Java 9 version |
| `META-INF/versions/17` | Java 17 version |
| `META-INF/versions/21` | Java 21 version |

Selection results:

| Runtime | Selected entry |
|---|---|
| Java 9 | Version in `versions/9` if present; otherwise base version |
| Java 11 | Version in `versions/9` if present; otherwise base version |
| Java 17 | Version in `versions/17` if present; otherwise `versions/9` or base version |
| Java 21 | Version in `versions/21` if present; otherwise the applicable lower version |

Version directories start at `9`. The runtime never uses an entry with a version higher than the running runtime. For instance, Java 17 will not select classes in `versions/21`.

Version selection happens per entry path. One class may be selected from `versions/17` while another resource has no alternative there and continues to be loaded from the root directory.

## 2. Rules for Classes

### 2.1. Place base classes at the root directory

Base classes must reside at normal package paths, for example:

~~~text
com/example/library/Api.class
~~~

This is the version used when the runtime has no matching alternative. Base classes must be compiled at the lowest Java level the library commits to supporting.

For example, if a library has a Java 9 baseline:

~~~bash
javac --release 9 -d base-out src-base/com/example/library/Api.java
~~~

The `--release` option constrains syntax, bytecode, and Java APIs to the target version. It prevents accidentally calling APIs available only in newer JDKs inside base classes.

### 2.2. Place alternative classes in version directories

To optimize an implementation for Java 17, place the class with the same fully qualified name and package path under:

~~~text
META-INF/versions/17/com/example/library/Api.class
~~~

Compile this version against Java 17 APIs:

~~~bash
javac --release 17 -d version-17-out src-17/com/example/library/Api.java
~~~

Java 17 and later runtimes can select this alternative. Java 9 through Java 16 runtimes continue using the base class or an entry in a lower version directory.

The class name and package must match the entry it replaces. Keep public/protected signatures stable across versions so consumers can compile once and run on multiple runtimes.

### 2.3. Keep APIs compatible across versions

An MR-JAR typically uses different classes to swap implementations, leverage new APIs, or improve performance. Consumers should still see the same public API.

For example, two versions can implement the same method:

~~~java
public static String selected() {
    return "base";
}
~~~

and:

~~~java
public static String selected() {
    return "java-17".strip();
}
~~~

The Java 17 version uses `String.strip()`, yet the class name, method name, return type, and access level remain compatible with the base version.

The JDK provides a command to check APIs across versions:

~~~bash
jar --validate --file library.jar
~~~

This command checks the consistency of exported APIs in an MR-JAR across release versions. If the public API changes inconsistently, inspect the warnings/errors and fix the class versions before publishing.

Validation does not replace runtime testing. It does not prove that every logic branch, resource, configuration, or dynamic dependency works properly.

### 2.4. Do not compile newer-version classes against the current JDK API arbitrarily

If a class in `versions/17` uses an API introduced only in Java 21, a Java 17 runtime can select that class and fail to find the method at runtime.

Compile strictly for the directory's version:

~~~bash
javac --release 17 -d version-17-out src-17/com/example/library/Api.java
javac --release 21 -d version-21-out src-21/com/example/library/Api.java
~~~

Every version directory must contain bytecode capable of running on the corresponding Java version or later. Do not place a class compiled with JDK 24 into `versions/17` if it uses APIs that exist only from Java 24 onward.

## 3. Rules for Resources

MR-JARs do not replace only classes. Resources can also have runtime-version-specific variants, provided the resource is outside the `META-INF` area excluded from versioning.

Example:

~~~text
com/example/library/messages.properties
META-INF/versions/17/com/example/library/messages.properties
~~~

On a matching runtime, the resource in `versions/17` replaces the base resource at the same path. If no corresponding entry exists in the target version directory, the runtime continues searching lower versions or the base version.

Versionable resources include:

- Properties files and `ResourceBundle` files.
- Templates, schemas, or configuration data whose content depends on the Java version.
- Resources read using `Class.getResource` or `ClassLoader.getResource`.
- Application metadata placed in ordinary packages, provided it does not belong to `META-INF` entries excluded from versioning.

There is no need to version resources simply because a library runs on multiple Java versions. Create alternatives only when the content genuinely differs by runtime.

### 3.1. Resource names and paths must match

If the base resource is:

~~~text
com/example/library/messages.properties
~~~

then the Java 17 alternative must be at:

~~~text
META-INF/versions/17/com/example/library/messages.properties
~~~

Do not give it a different name and expect the runtime to match it automatically. MR-JAR replaces entries by exact path; it does not search for similar resources or merge content from multiple files.

### 3.2. Resources in named modules are also subject to JPMS encapsulation

If an MR-JAR has a module descriptor and runs on the module path, resources inside a named module's packages are also subject to module encapsulation rules.

Exporting a package allows other modules to access public types under JPMS rules; it does not automatically open internal package resources to other modules. If a consumer module calls `Class.getResourceAsStream` directly on a class in a provider module and the resource sits in a package that is not opened, the call may return `null`.

There are two proper design options:

- Have code inside the module owning the resource read the resource itself and expose the data via a public API.
- If another module truly needs to read the resource directly, open the package to the necessary scope with `opens` or qualified `opens`.

Example of an API reading a resource within the owning module:

~~~java
public static String resourceValue() throws IOException {
    Properties properties = new Properties();

    try (InputStream input =
            VersionInfo.class.getResourceAsStream("messages.properties")) {
        if (input == null) {
            throw new IllegalStateException("Resource not found");
        }
        properties.load(input);
    }

    return properties.getProperty("message");
}
~~~

When `VersionInfo` is overridden per Java version, the new implementation can still read the resource at the same path in the corresponding version. Consumers only call the public method `resourceValue()`.

## 4. Special Rules for the `META-INF` Directory

This is the easiest part to misunderstand when building an MR-JAR.

**Do not arbitrarily version the `META-INF` directory or its contents.** Entries such as the manifest, service configurations, and signature metadata are not replaced via normal versioned resource lookup.

For example, do not use:

~~~text
META-INF/versions/17/META-INF/services/com.example.spi.Plugin
META-INF/versions/17/META-INF/MANIFEST.MF
META-INF/versions/17/META-INF/EXAMPLE.SF
~~~

`META-INF` entries placed under `META-INF/versions/<N>/META-INF` are not used by the runtime as versioned replacements. Testing on JDK 24 shows that `ClassLoader` still reads the service descriptor file in `META-INF/services` at the root directory, ignoring the copy placed under `META-INF/versions/9/META-INF/services`.

### 4.1. Manifest must reside at the root

The manifest always resides at:

~~~text
META-INF/MANIFEST.MF
~~~

The main section of the manifest must contain:

~~~text
Manifest-Version: 1.0
Multi-Release: true
~~~

The `Multi-Release: true` attribute enables the MR-JAR mechanism. When creating a JAR with `jar --release`, modern `jar` tools add this attribute automatically. If packaging with a ZIP tool or another build tool, verify that the final manifest includes this attribute.

Do not place an alternative manifest inside `META-INF/versions/17`. The runtime reads the root manifest to determine whether the JAR is multi-release.

### 4.2. `META-INF/services` cannot be versioned

`ServiceLoader` reads service configuration files from:

~~~text
META-INF/services/com.example.spi.Plugin
~~~

This file must reside in the root `META-INF/services` directory. A copy under `META-INF/versions/17/META-INF/services` does not override the root file when `ServiceLoader` locates providers.

If a provider implementation needs to differ by Java version, keep the provider name in the root service descriptor and version the provider class in its normal package:

~~~text
META-INF/services/com.example.spi.Plugin
com.example.plugin.DefaultPlugin

META-INF/versions/17/com/example/plugin/DefaultPlugin.class
~~~

The service descriptor still points to the same class name. The runtime selects the appropriate implementation class under MR-JAR rules. If the list of providers genuinely must vary by runtime, design a provider-selection mechanism in code or application configuration rather than versioning `META-INF/services` files.

### 4.3. Signature metadata also stays at root `META-INF`

JAR signature files normally reside in `META-INF`, such as:

- `.SF` files.
- `.RSA`, `.DSA`, or `.EC` signature files.
- Files whose names start with `SIG-`.

Do not place alternative copies of these files under `META-INF/versions`. Signatures must correspond to the final archive contents. Complete all versioned entries before signing the JAR; modifying the archive after signing can invalidate the signature.

### 4.4. Exception: `module-info.class`

`module-info.class` is a special case that can be placed inside a version directory:

~~~text
META-INF/versions/9/module-info.class
~~~

This allows a JAR to have base classes compatible with the classpath while becoming a named module only when run on the module path of Java 9 or later.

For example:

- Java 9 and later runtimes/module systems can recognize the module descriptor in `versions/9`.
- When the JAR is placed on the classpath, the module descriptor does not create a named module boundary for that run.
- Classes and resources still follow the multi-release mechanism if the manifest enables `Multi-Release: true`.

You can inspect the descriptor at a specific version:

~~~bash
jar --describe-module --file library.jar --release 9
~~~

If the JAR only has a module descriptor in a version directory without a `module-info.class` at the root, `jar --describe-module` needs to know which release to inspect. For modular MR-JARs, keep the module name and module API consistent across the releases your project supports.

## 5. Complete Example: Modular MR-JAR with Java 17 Class and Resource

This example creates a library with:

- A base version compiled with Java 9.
- A module descriptor in `META-INF/versions/9`.
- An alternative class and resource in `META-INF/versions/17`.
- A consumer application that runs on both the classpath and the module path.

### 5.1. Source structure

~~~text
project/
├── base-src/
│   └── com.example.mr/
│       ├── module-info.java
│       └── com/example/mr/
│           ├── VersionInfo.java
│           └── message.properties
├── v17-src/
│   └── com/example/mr/
│       ├── VersionInfo.java
│       └── message.properties
├── app-src/
│   └── com.example.app/
│       ├── module-info.java
│       └── com/example/app/
│           └── Main.java
├── base-out/
├── v17-out/
├── app-out/
├── mr.jar
└── app.jar
~~~

### 5.2. Module descriptor and base class

File `base-src/com.example.mr/module-info.java`:

~~~java
module com.example.mr {
    exports com.example.mr;
}
~~~

File `base-src/com.example.mr/com/example/mr/VersionInfo.java`:

~~~java
package com.example.mr;

import java.io.InputStream;
import java.util.Properties;

public final class VersionInfo {
    private VersionInfo() {
    }

    public static String selected() {
        return "base";
    }

    public static String resourceValue() throws Exception {
        Properties properties = new Properties();

        try (InputStream input =
                VersionInfo.class.getResourceAsStream("message.properties")) {
            if (input == null) {
                throw new IllegalStateException("missing message.properties");
            }
            properties.load(input);
        }

        return properties.getProperty("value");
    }
}
~~~

File `base-src/com.example.mr/com/example/mr/message.properties`:

~~~properties
value=base-resource
~~~

### 5.3. Alternative class and resource for Java 17

File `v17-src/com/example/mr/VersionInfo.java`:

~~~java
package com.example.mr;

import java.io.InputStream;
import java.util.Properties;

public final class VersionInfo {
    private VersionInfo() {
    }

    public static String selected() {
        return "java-17".strip();
    }

    public static String resourceValue() throws Exception {
        Properties properties = new Properties();

        try (InputStream input =
                VersionInfo.class.getResourceAsStream("message.properties")) {
            if (input == null) {
                throw new IllegalStateException("missing message.properties");
            }
            properties.load(input);
        }

        return properties.getProperty("value");
    }
}
~~~

File `v17-src/com/example/mr/message.properties`:

~~~properties
value=java-17-resource
~~~

Both versions of `VersionInfo` have the same public API. The Java 17 version uses `String.strip()`, while the base version does not require that API. The `message.properties` resource also has the same path, while its content varies by version.

### 5.4. Compiling the base and Java 17 versions

From the `project` directory, create the output directories:

~~~bash
mkdir -p base-out v17-out app-out
~~~

Compile the base module with Java 9:

~~~bash
javac --release 9 -d base-out --module-source-path base-src -m com.example.mr
~~~

Copy the resource into the module output:

~~~bash
cp base-src/com.example.mr/com/example/mr/message.properties \
   base-out/com.example.mr/com/example/mr/
~~~

On Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force base-out, v17-out, app-out | Out-Null
javac --release 9 -d base-out --module-source-path base-src -m com.example.mr
Copy-Item -Path base-src/com.example.mr/com/example/mr/message.properties -Destination base-out/com.example.mr/com/example/mr/
~~~

Compile the Java 17 alternative:

~~~bash
javac --release 17 -d v17-out v17-src/com/example/mr/VersionInfo.java
cp v17-src/com/example/mr/message.properties v17-out/com/example/mr/
~~~

On Windows PowerShell:

~~~powershell
javac --release 17 -d v17-out v17-src/com/example/mr/VersionInfo.java
Copy-Item -Path v17-src/com/example/mr/message.properties -Destination v17-out/com/example/mr/
~~~

### 5.5. Creating the MR-JAR

Create the JAR with three groups of entries:

1. Base version at the root.
2. `module-info.class` in `versions/9`.
3. Java 17 class and resource in `versions/17`.

Command:

~~~bash
jar --create --file mr.jar \
    -C base-out/com.example.mr com \
    --release 9 -C base-out/com.example.mr module-info.class \
    --release 17 -C v17-out com
~~~

On Windows PowerShell, you can run the same command on one line:

~~~powershell
jar --create --file mr.jar -C base-out/com.example.mr com --release 9 -C base-out/com.example.mr module-info.class --release 17 -C v17-out com
~~~

`jar --release` places the following entries into `META-INF/versions/<N>`. When creating an archive this way, `jar` automatically adds `Multi-Release: true` to the manifest.

Check the entry list:

~~~bash
jar --list --file mr.jar
~~~

The key entries must look like:

~~~text
META-INF/MANIFEST.MF
com/example/mr/VersionInfo.class
com/example/mr/message.properties
META-INF/versions/9/module-info.class
META-INF/versions/17/com/example/mr/VersionInfo.class
META-INF/versions/17/com/example/mr/message.properties
~~~

Inspect the manifest:

~~~bash
jar --extract --file mr.jar META-INF/MANIFEST.MF
~~~

Open `META-INF/MANIFEST.MF` and confirm it contains `Multi-Release: true`.

Inspect the module descriptor:

~~~bash
jar --describe-module --file mr.jar --release 9
~~~

Check API consistency:

~~~bash
jar --validate --file mr.jar
~~~

A successful validation command typically prints nothing and returns exit code `0`.

### 5.6. Creating the consumer application

File `app-src/com.example.app/module-info.java`:

~~~java
module com.example.app {
    requires com.example.mr;
}
~~~

File `app-src/com.example.app/com/example/app/Main.java`:

~~~java
package com.example.app;

import com.example.mr.VersionInfo;

public class Main {
    public static void main(String[] args) throws Exception {
        System.out.println(VersionInfo.selected());
        System.out.println(VersionInfo.resourceValue());
    }
}
~~~

Compile the consumer with the MR-JAR on the module path:

~~~bash
javac --release 9 -d app-out --module-source-path app-src \
      --module-path mr.jar -m com.example.app
~~~

Package the application:

~~~bash
jar --create --file app.jar -C app-out/com.example.app .
~~~

### 5.7. Running on the module path and classpath

On Windows PowerShell, run on the module path:

~~~powershell
java --module-path "mr.jar;app.jar" -m com.example.app/com.example.app.Main
~~~

On Linux or macOS, use a colon:

~~~bash
java --module-path "mr.jar:app.jar" -m com.example.app/com.example.app.Main
~~~

Output on OpenJDK 24.0.2:

~~~text
java-17
java-17-resource
~~~

You can run the same two JARs on the classpath:

~~~powershell
java -cp "app.jar;mr.jar" com.example.app.Main
~~~

On Linux or macOS:

~~~bash
java -cp "app.jar:mr.jar" com.example.app.Main
~~~

Output on OpenJDK 24.0.2 is also:

~~~text
java-17
java-17-resource
~~~

These results show:

- Both the classpath and the module path apply class/resource selection per `Multi-Release: true`.
- On the module path, the module descriptor in `versions/9` is recognized and the consumer reads module `com.example.mr`.
- On the classpath, the module descriptor does not create a named module for that run.
- Runtime 24 selects the class and resource in `versions/17`.
- When running on Java 9 through Java 16, the base version is used for both entries because the JAR has no alternatives for those releases.

## 6. Rules When Using `ServiceLoader` and Resources in `META-INF`

If a library uses `ServiceLoader`, the service descriptor must be in `META-INF/services` at the root. Do not place another copy inside `META-INF/versions/<N>/META-INF/services`.

Example:

~~~text
META-INF/services/com.example.spi.Plugin
com.example.plugin.DefaultPlugin
~~~

The provider class can have different implementations per version:

~~~text
com/example/plugin/DefaultPlugin.class
META-INF/versions/17/com/example/plugin/DefaultPlugin.class
~~~

When `ServiceLoader` reads the root descriptor, it looks up the provider class by the declared name. The class loader can select the `DefaultPlugin` version appropriate for the runtime under MR-JAR rules.

This lets you vary the implementation without changing the service descriptor. If you need to vary the set of providers by version, consider having a single provider delegate selection or using application-level configuration.

Other application resources such as properties files placed in normal packages can still be versioned. Simply avoid placing them inside `META-INF` areas excluded from versioned lookup.

## 7. Common Errors

| Symptom | Cause | Resolution |
|---|---|---|
| Runtime always uses the base version | Manifest lacks `Multi-Release: true` or entries are at the wrong path | Check the manifest and `META-INF/versions/<N>` |
| Java 17 does not use the class in `versions/17` | Filename/package mismatch or invalid version directory | Check entry paths and release numbers |
| Java 17 selects a class compiled against APIs that are too new | Class was compiled with a JDK newer than the directory's release | Compile with `javac --release` for the exact version |
| Base class runs, but versioned class throws `NoSuchMethodError` | Public API across versions is incompatible or a dependency mismatches | Keep API signatures consistent and run `jar --validate` |
| Resource still loads the base version | Versioned resource does not share the same path as the base version | Place it at the same path under `META-INF/versions/<N>` |
| `ServiceLoader` ignores versioned service descriptor | `META-INF/services` cannot be versioned | Keep the service descriptor at root; version the provider class if needed |
| Resource in a named module returns `null` | Package containing the resource is not opened to the calling module | Read the resource via the owning module's API or use scoped `opens` |
| `jar --describe-module` reports no root descriptor | Module descriptor exists only in `versions/<N>` | Use `jar --describe-module --release <N>` |
| `jar --validate` reports inconsistent API | Public/protected APIs across release variants are out of sync | Fix the class versions and revalidate |
| Modifying the JAR after signing breaks signature verification | Archive contents changed after the signature was created | Finalize the archive before signing |

## 8. Pre-Release MR-JAR Verification Workflow

1. Identify the Java baseline and additional runtimes to support.
2. Place base classes/resources at the root directory.
3. Create alternatives only when a release genuinely needs a separate implementation or resource.
4. Compile each variant with `javac --release` matching its version directory number.
5. Verify that classes have the same fully qualified names and resources have the same paths as the base entries.
6. Ensure the root manifest contains `Multi-Release: true`.
7. Check `META-INF`: manifest, services, and signature metadata remain at the root; only `module-info.class` uses the versioned exception.
8. Run `jar --list` to verify archive structure.
9. Run `jar --describe-module --release N` if the module descriptor resides in a version directory.
10. Run `jar --validate` to check APIs across releases.
11. Test on the lowest and highest runtimes that the library supports.
12. Test both the classpath and the module path if the JAR must support both deployment modes.
13. Test resources, `ServiceLoader`, reflection, and dynamic dependencies on actual runtime images.
14. Sign the JAR only after all entries and checks are complete.

## 9. Checklist

- [ ] Root manifest contains `Multi-Release: true`.
- [ ] Base classes reside at normal package paths.
- [ ] Versioned classes reside under `META-INF/versions/<N>` with `N` >= 9.
- [ ] Versioned classes are compiled with `javac --release` matching the release.
- [ ] Public/protected APIs are consistent across versions.
- [ ] Versioned resources share the exact path of the base resource.
- [ ] Resources accessed within named modules obey JPMS encapsulation rules.
- [ ] `META-INF/services` remains at the root.
- [ ] Manifest and signature metadata are not versioned.
- [ ] `module-info.class` uses versioned placement only under the special rule when needed.
- [ ] `jar --describe-module` shows the expected descriptor.
- [ ] `jar --validate` succeeds.
- [ ] The JAR runs properly on all supported runtimes.
- [ ] The JAR is signed after finalizing its final contents.

## 10. References

- [JAR File Specification — Multi-Release JAR Files](https://docs.oracle.com/en/java/javase/26/docs/specs/jar/jar.html#multi-release-jar-files): manifest rules, versioned entries, and runtime selection behavior.
- [Java SE 26 — jar command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jar.html): creating, updating, validating, and describing JARs; `--release` and `--validate` options.
- [Java SE 26 API — JarFile](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/jar/JarFile.html): reading JARs and accessing the runtime view of an archive.
- [JEP 238 — Multi-Release JAR Files](https://openjdk.org/jeps/238): design goals and Multi-Release JAR mechanism.
- [Java SE 26 API — Module](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Module.html): resource access and encapsulation rules in named modules.