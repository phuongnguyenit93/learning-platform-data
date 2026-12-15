# Module Descriptor in a Multi-Release JAR

A multi-release JAR (MR-JAR) can provide different content depending on the running Java version. Alongside classes and resources placed in `META-INF/versions/<N>/`, a JAR can contain a module descriptor at `META-INF/versions/9/module-info.class`. When the manifest enables `Multi-Release: true`, the JDK on the module path recognizes the version 9 descriptor and uses it to determine the module name, exported packages, and other JPMS directives.

This layout separates module metadata from the classes in the root directory. It is useful when a library needs to preserve a multi-release JAR structure while still publishing an explicit named module on modern JDKs.

## 1. What Is a Module Descriptor in an MR-JAR?

A module descriptor is the compiled `module-info.class` file produced from `module-info.java`. It declares the module name, dependencies, and access boundaries—such as `requires`, `exports`, `opens`, `uses`, and `provides`.

In an MR-JAR, the descriptor can be placed at:

```text
META-INF/versions/9/module-info.class
```

The JAR must declare the following attribute in the main attributes section of its manifest:

```text
Manifest-Version: 1.0
Multi-Release: true

```

With this layout, `module-info.class` is a versioned entry. It does not sit at the root of the JAR. When the JDK constructs a view of the MR-JAR for release 9 or later, the version 9 descriptor becomes visible and serves as the module metadata.

## 2. JAR Layout After Packaging

An MR-JAR that has only a versioned module descriptor can have a structure like this:

```text
mr-greeter.jar
├── META-INF/
│   ├── MANIFEST.MF
│   └── versions/
│       └── 9/
│           └── module-info.class
└── com/
    └── example/
        └── mr/
            └── Greeter.class
```

The manifest enables multi-release mode. The `Greeter.class` class sits at the root; the module descriptor sits inside version directory 9. The descriptor specifies the API packages the JAR exposes when used as a named module.

Do not confuse the two things: placing a file in `META-INF/versions/9/` only creates a versioned entry; the `Multi-Release: true` manifest attribute is what turns on multi-release interpretation of the JAR. Without this attribute, the runtime does not apply versioned entry selection as an MR-JAR.

## 3. Compiling the Module Descriptor for the Right Version

Example library exposing the `Greeter` API:

**`src-lib/com/example/mr/Greeter.java`**

```java
package com.example.mr;

public final class Greeter {
    private Greeter() {
    }

    public static String message() {
        return "Hello from the multi-release library";
    }
}
```

Module descriptor exporting the API package:

**`module-src/module-info.java`**

```java
module com.example.mr {
    exports com.example.mr;
}
```

Compile the library class and descriptor:

```powershell
New-Item -ItemType Directory -Force lib-base, lib-module, build | Out-Null
javac --release 17 -d lib-base src-lib/com/example/mr/Greeter.java
javac --release 9 -d lib-module module-src/module-info.java src-lib/com/example/mr/Greeter.java
```

`module-info.class` is compiled with `--release 9` because it will reside in version directory `9`. The descriptor compilation command also receives the source of the exported package so the compiler verifies that the package exists. The library classes at the root are compiled separately according to the baseline the project supports.

## 4. Creating the MR-JAR and Adding the Descriptor

Create a manifest with the `Multi-Release: true` attribute:

**`MANIFEST.MF`**

```text
Manifest-Version: 1.0
Multi-Release: true

```

Package the library class at the root and then add `module-info.class` separately under release 9:

```powershell
jar --create --file build/mr-greeter.jar --manifest MANIFEST.MF -C lib-base .
jar --update --file build/mr-greeter.jar --release 9 -C lib-module module-info.class
```

In the second command, `--release 9` causes the following file to be placed under `META-INF/versions/9/`. Add only `module-info.class` to this versioned area; do not re-add all the library classes if they already reside at the root and do not need a version-specific alternative implementation.

Inspect the archive contents:

```powershell
jar --list --file build/mr-greeter.jar
```

The output should contain these key entries:

```text
META-INF/MANIFEST.MF
com/example/mr/Greeter.class
META-INF/versions/9/module-info.class
```

Do not place `module-info.class` at the root if your goal is to put the descriptor in the versioned area. A module descriptor at the root and a descriptor in `META-INF/versions/9/` carry different packaging semantics.

## 5. Inspecting the Descriptor by Release

Because the JAR has no root module descriptor, specify the release when running `jar --describe-module`:

```powershell
jar --describe-module --file build/mr-greeter.jar --release 9
jar --describe-module --file build/mr-greeter.jar --release 17
```

On JDK 24, both commands in this example recognize module `com.example.mr` from the entry `META-INF/versions/9/module-info.class`:

```text
com.example.mr
exports com.example.mr
requires java.base mandated
```

JDK 24 indicates that the descriptor was read from the versioned path in the archive. If you run `jar --describe-module --file build/mr-greeter.jar` without `--release`, the tool may report `No root module descriptor, specify --release`, which matches a layout without a root descriptor.

Next, verify that the multi-release JAR is consistent:

```powershell
jar --validate --file build/mr-greeter.jar
```

`jar --validate` checks the archive contents and the consistency of exported APIs across releases. When the command exits successfully without printing errors, this check found no violations within its scope.

## 6. Using the MR-JAR as a Named Module

The consumer declares its dependency by name on the library's module descriptor:

**`app-src/com.example.consumer/module-info.java`**

```java
module com.example.consumer {
    requires com.example.mr;
}
```

**`app-src/com.example.consumer/com/example/consumer/Main.java`**

```java
package com.example.consumer;

import com.example.mr.Greeter;

public class Main {
    public static void main(String[] args) {
        System.out.println(Greeter.message());
    }
}
```

Compile the consumer on the module path:

```powershell
New-Item -ItemType Directory -Force app-out | Out-Null
javac --release 17 --module-path build/mr-greeter.jar --module-source-path app-src -d app-out -m com.example.consumer
```

Run the application:

```powershell
java --module-path "build/mr-greeter.jar;app-out" -m com.example.consumer/com.example.consumer.Main
```

STDOUT:

```text
Hello from the multi-release library
```

This example confirms that the JDK recognizes the versioned descriptor, the consumer reads module `com.example.mr`, the package is exported, and the class in the JAR loads successfully.

## 7. How Does the Runtime Select the Descriptor?

A multi-release JAR creates a view corresponding to the Java feature release in use. A matching versioned entry takes precedence over a root entry. In this example, a descriptor exists only at release 9, so when inspecting the release 9 or 17 view on JDK 24, the selected descriptor remains `META-INF/versions/9/module-info.class`.

The module descriptor determines the JPMS metadata of the module in the selected view: module name, dependencies, exported/opened packages, and service use/provision. Other versioned classes and resources are still selected via the same MR-JAR mechanism. The descriptor does not create class implementations; it only describes module boundaries and relationships.

When the application runs on the module path, the JDK uses the matching descriptor to resolve the module graph and enforce package readability/accessibility. When the JAR is placed on the classpath, the application runs in the unnamed module; the descriptor does not turn a classpath application into a named module.

## 8. Common Errors and Troubleshooting

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Consumer reports `module not found` | JAR is not on the module path, the name in `requires` is wrong, or the descriptor is not recognized. | Check the manifest, versioned path, and `jar --describe-module --release 9`. |
| `jar --describe-module` asks to specify a release | JAR has no root descriptor; the descriptor resides only in a versioned directory. | Pass `--release 9` or the target release to inspect. |
| JAR is treated as an automatic module | `Multi-Release: true` is missing/wrong in main attributes or the versioned descriptor is in the wrong location. | Check the manifest and confirm the `META-INF/versions/9/module-info.class` entry. |
| `package ... is not visible` | The descriptor does not export the package needed by the consumer. | Intentionally add `exports` to the module descriptor and rebuild. |
| `jar --validate` reports inconsistent API | Releases expose different exported APIs in a way the tool flags as inconsistent. | Check versioned classes, package exports, and descriptors; maintain a compatible API contract. |
| Descriptor fails to compile | Exported package is missing from source/module compilation or the descriptor was compiled for the wrong release. | Compile `module-info.java` together with the package sources and use `--release` matching the version directory. |

Do not fix errors by adding every package to `exports`. Expose only packages belonging to the supported API and inspect the descriptor after packaging.

## 9. Release Checklist

1. Place `Multi-Release: true` in the main attributes of the manifest.
2. Place the descriptor at `META-INF/versions/9/module-info.class` and compile it with `javac --release 9`.
3. Keep classes and resources at the root or versioned directories according to the library's baseline and actual requirements.
4. Use `jar --list` to verify the descriptor path; ensure no descriptor was accidentally added at the root.
5. Use `jar --describe-module --release 9` and target releases to confirm the module name, `exports`, and `requires`.
6. Run `jar --validate` to verify consistency of exported APIs.
7. Compile a named consumer with `--module-path` and run via the module path containing the MR-JAR.
8. Inspect the manifest and module descriptor of the final artifact itself in the release pipeline.

Placing the module descriptor in `META-INF/versions/9/` allows an MR-JAR to declare JPMS boundaries while keeping the descriptor as a versioned entry. The `Multi-Release: true` manifest attribute, compiling the descriptor for the proper release, and checking with `jar --describe-module` and `jar --validate` are essential conditions to verify before using the JAR as a named module.