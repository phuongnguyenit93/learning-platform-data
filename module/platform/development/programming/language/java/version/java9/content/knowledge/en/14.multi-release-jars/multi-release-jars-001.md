# One JAR with Base Classes and Version-Specific Implementations

## Objective

A library may need to run on multiple Java releases while still taking advantage of APIs or optimizations specific to newer JDKs. Java supports this packaging model with **Multi-Release JAR (MR-JAR)**: a single JAR file containing base classes along with alternative versions placed in directories organized by runtime version.

At runtime, Java selects the class from the highest version directory that does not exceed the current runtime version. If no matching alternative exists, the runtime uses the base class at the JAR root. This allows developers to distribute a single artifact with multiple implementations.

This guide covers:

- The structure of a Multi-Release JAR.
- The role of the Multi-Release manifest attribute.
- How to compile base and version-specific classes with `javac --release`.
- How to package classes with `jar --release`.
- How the runtime selects the appropriate class.
- How to place a versioned module descriptor in a modular MR-JAR.
- How to validate API consistency and test consumers.

## 1. What Problem Does a Multi-Release JAR Solve?

Suppose a library provides an API:

~~~java
package com.acme.greeting.api;

public final class Greeting {
    public static String message() {
        return "Hello";
    }
}
~~~

Most runtimes can use a shared implementation. However, on newer JDKs, the library might want to use a newer API or an implementation optimized for that version.

If separate JAR files were published, users would have to pick the right artifact for their Java version. MR-JAR allows placing multiple implementations inside the same file:

~~~text
com.acme.greeting.jar
├── META-INF/
│   ├── MANIFEST.MF
│   └── versions/
│       ├── 17/
│       │   └── module-info.class
│       └── 21/
│           └── com/acme/greeting/api/Greeting.class
└── com/
    └── acme/
        └── greeting/
            └── api/
                └── Greeting.class
~~~

In this example:

- The class at the root is the base version, compiled for the minimum Java version supported by the library.
- `module-info.class` resides in the version 17 directory because it is the descriptor for Java 17 and later runtimes.
- The `Greeting` class in `versions/21` overrides the base class on Java 21 and later.

One JAR can have multiple version directories, such as 17, 21, and 25. There is no need to create a separate JAR file for each version.

## 2. Required Manifest Attribute: Multi-Release: true

A JAR is only processed by the runtime according to multi-release rules when its manifest contains the attribute:

~~~text
Manifest-Version: 1.0
Multi-Release: true
~~~

The value must be `true`. If this attribute is missing or has an incorrect value, files under `META-INF/versions` are not treated as runtime-versioned alternatives.

The manifest is located at `META-INF/MANIFEST.MF` at the JAR root. For example, create `MANIFEST.MF` using UTF-8 or ASCII:

~~~text
Manifest-Version: 1.0
Multi-Release: true
~~~

Use the `--manifest` option of `jar` to include the manifest in the archive. Do not place another manifest inside a `versions` directory to enable multi-release mode; this flag belongs to the root JAR manifest.

## 3. How Does the Runtime Select a Class?

For a class whose fully qualified name corresponds to the path:

~~~text
com/acme/greeting/api/Greeting.class
~~~

the runtime performs version selection as follows:

1. Determine the current Java runtime version.
2. Look for `META-INF/versions` directories whose version number does not exceed the runtime version.
3. Select the entry from the highest matching version number.
4. If no matching alternative is found, use the entry at the JAR root.

For example:

| Runtime | Selected version |
|---|---|
| Java 17 | Base class at the JAR root |
| Java 20 | Class in `versions/17` if present |
| Java 21 | Class in `versions/21` |
| Java 24 | Class in `versions/21` if `versions/24` or a higher matching directory does not exist |

The runtime never selects a version with a number higher than the runtime itself. A JDK 17 runtime cannot load a class file compiled for Java 21 simply because it sits in the same JAR.

Valid version directories start at `9`. Each directory uses the corresponding Java version number, such as `META-INF/versions/17/` or `META-INF/versions/21/`.

## 4. Keeping the API Consistent Across Versions

An alternative class can typically change its implementation, but it must preserve the API contract that consumers rely on.

Valid example:

- Both the base version and the Java 21 version expose `public static String message()`.
- The method bodies differ to leverage runtime-specific APIs or optimizations.
- Consumers still compile against the same class name, method, and data types.

Examples to avoid:

- The Java 21 version adds a public method that does not exist in the base version.
- The Java 21 version changes the return type or removes a public constructor.
- One version alters public signatures so that consumers only work on certain JDKs.

Consumers are compiled against a single API version. If the runtime loads an alternative with a different API, the program may encounter linkage errors such as `NoSuchMethodError` or other compatibility failures.

Use the following command to validate the JAR:

~~~bash
jar --validate --file com.acme.greeting.jar
~~~

`jar --validate` checks the multi-release structure and API consistency across versions. If a class in a version directory has an API that differs from an earlier version, the JAR tool may report an inconsistent entry and reject the archive.

Keep the API stable and change only the internal implementation. If you genuinely need a different API, release a new library version or module contract instead of creating a single MR-JAR whose public signatures depend on the runtime.

## 5. Compiling Base and Alternative Classes

Each part must be compiled with the appropriate release.

- Base classes use `javac --release` for the minimum supported version.
- Alternative classes use `javac --release` for the version represented by that directory.
- Do not compile a newer-version class with an older target and call new APIs via unnecessary reflection.

This guide uses Java 17 as the baseline and provides a different implementation starting from Java 21.

### Base class

File `base-src/com/acme/greeting/api/Greeting.java`:

~~~java
package com.acme.greeting.api;

public final class Greeting {
    public static String message() {
        return "Base implementation";
    }
}
~~~

Compile:

~~~bash
javac --release 17 -d base-out base-src/com/acme/greeting/api/Greeting.java
~~~

The class files in `base-out` are compatible with Java 17 and later runtimes.

### Class for Java 21 and later

File `v21-src/com/acme/greeting/api/Greeting.java`:

~~~java
package com.acme.greeting.api;

public final class Greeting {
    public static String message() {
        return "Java 21+ implementation";
    }
}
~~~

Compile:

~~~bash
javac --release 21 -d v21-out v21-src/com/acme/greeting/api/Greeting.java
~~~

This class has the same package, class name, and public method signature as the base class. Java 21 and later runtimes can select this version.

You can use a separate implementation to leverage new APIs, vectorization, I/O, or an algorithm suited for newer runtimes. The base code must still work independently on the minimum supported version.

## 6. Packaging with `jar --release`

The `jar` tool supports the `--release` option when creating or updating an MR-JAR. This option places the following files under:

~~~text
META-INF/versions/<VERSION>/
~~~

Example:

~~~bash
jar --create --file com.acme.greeting.jar \
    --manifest MANIFEST.MF \
    -C base-out . \
    --release 21 -C v21-out .
~~~

Result:

- The contents of `base-out` are placed at the JAR root.
- The contents of `v21-out` are placed under `META-INF/versions/21`.
- The root manifest marks the JAR as multi-release.

You can inspect it:

~~~bash
jar --list --file com.acme.greeting.jar
~~~

The key entries will look similar to:

~~~text
META-INF/MANIFEST.MF
com/acme/greeting/api/Greeting.class
META-INF/versions/21/com/acme/greeting/api/Greeting.class
~~~

If the JAR has multiple alternatives, repeat `--release` for each version:

~~~bash
jar --create --file com.acme.greeting.jar \
    --manifest MANIFEST.MF \
    -C base-out . \
    --release 17 -C v17-out . \
    --release 21 -C v21-out . \
    --release 25 -C v25-out .
~~~

In the command above, each `-C` specifies the source directory for the next group of files. `--release` directs the files following it into the corresponding version directory. Check the entry listing after packaging to ensure no files were placed in the wrong location.

## 7. Multi-Release JAR with a Module Descriptor

A modular MR-JAR can place its module descriptor inside a version directory. This is useful when the JAR needs to keep a structure compatible with older runtimes that do not understand module descriptors.

For example, if the descriptor applies starting from Java 17:

~~~text
META-INF/
├── MANIFEST.MF
└── versions/
    └── 17/
        └── module-info.class
~~~

You do not need to place `module-info.class` at the JAR root when the descriptor is provided per version. Java 17 and later runtimes read the descriptor in the appropriate version directory when the manifest marks the JAR as multi-release.

If the descriptor needs to take effect starting from Java 9, place it in `META-INF/versions/9/` and compile the descriptor for release 9. If the library only supports Java 17 and later runtimes, you can place the descriptor in `versions/17` as shown below.

### Module descriptor

File `module-info.java`:

~~~java
module com.acme.greeting {
    exports com.acme.greeting.api;
}
~~~

Compile the descriptor for Java 17. Because the API packages are already compiled into `base-out`, use `--patch-module` so `javac` knows the module contents when checking `exports`:

~~~bash
javac --release 17 \
    --patch-module com.acme.greeting=base-out \
    -d v17-out module-info.java
~~~

After this step, `v17-out` contains `module-info.class`. Package the descriptor together with the base class and Java 21 implementation:

~~~bash
jar --create --file com.acme.greeting.jar \
    --manifest MANIFEST.MF \
    -C base-out . \
    --release 17 -C v17-out module-info.class \
    --release 21 -C v21-out com/acme/greeting/api/Greeting.class
~~~

The JAR structure looks like this:

~~~text
com.acme.greeting.jar
├── META-INF/MANIFEST.MF
├── com/acme/greeting/api/Greeting.class
└── META-INF/versions/
    ├── 17/module-info.class
    └── 21/com/acme/greeting/api/Greeting.class
~~~

From Java 17 onward, the JAR is recognized by the module name `com.acme.greeting`. A Java 17 runtime uses the base class; Java 21 and later use the alternative class in `versions/21`.

If you need the same module name on runtimes before the versioned descriptor is recognized, declare a stable automatic module name using `Automatic-Module-Name` in the manifest and keep that name identical to the name in `module-info.java`. Use this strategy only when the library genuinely supports those runtimes.

### Inspecting the versioned descriptor

Because the module descriptor is not at the JAR root, specify the version when inspecting it:

~~~bash
jar --describe-module --file com.acme.greeting.jar --release 17
~~~

The output should show the name `com.acme.greeting`, the exported package, and the `java.base` dependency. If you omit `--release`, the `jar` tool may report that there is no root module descriptor and ask you to specify a release.

## 8. Consumers Using the Same API on the Module Path

A consuming application only needs to know the module name and public API.

File `app-src/com.acme.app/module-info.java`:

~~~java
module com.acme.app {
    requires com.acme.greeting;
}
~~~

File `app-src/com.acme.app/com/acme/app/Main.java`:

~~~java
package com.acme.app;

import com.acme.greeting.api.Greeting;

public class Main {
    public static void main(String[] args) {
        System.out.println(Greeting.message());
    }
}
~~~

Compile the consumer using Java 17:

~~~bash
javac --release 17 \
    --module-path com.acme.greeting.jar \
    -d app-out \
    --module-source-path app-src \
    -m com.acme.app
~~~

Run using JDK 24:

~~~bash
java --module-path "com.acme.greeting.jar;app-out" \
    -m com.acme.app/com.acme.app.Main
~~~

Stdout:

~~~text
Java 21+ implementation
~~~

JDK 24 selects the class in `versions/21`. The consumer source code still calls the same `Greeting.message()` method without needing to know that the JAR contains multiple implementations.

If run on JDK 17, the runtime uses the base class at the JAR root and stdout will be:

~~~text
Base implementation
~~~

## 9. Verifying Runtime Version Selection

You can use the `JarFile` API to see which entry is selected for a specific Java version. The constructor taking `Runtime.Version` lets you inspect how `JarFile` views the archive for that runtime version.

Example `InspectJar.java`:

~~~java
import java.io.File;
import java.util.jar.JarEntry;
import java.util.jar.JarFile;
import java.util.zip.ZipFile;

public class InspectJar {
    public static void main(String[] args) throws Exception {
        Runtime.Version target = Runtime.Version.parse(args[1]);

        try (JarFile jar = new JarFile(
                new File(args[0]),
                true,
                ZipFile.OPEN_READ,
                target)) {

            JarEntry entry = jar.getJarEntry(
                    "com/acme/greeting/api/Greeting.class");

            System.out.println(entry.getRealName());
        }
    }
}
~~~

Compile the helper:

~~~bash
javac --release 17 InspectJar.java
~~~

Check the JAR view for Java 17:

~~~bash
java InspectJar com.acme.greeting.jar 17
~~~

Output:

~~~text
com/acme/greeting/api/Greeting.class
~~~

Check for Java 24:

~~~bash
java InspectJar com.acme.greeting.jar 24
~~~

Output:

~~~text
META-INF/versions/21/com/acme/greeting/api/Greeting.class
~~~

The output shows that Java 17 uses the base class, while Java 24 selects the Java 21 alternative. This is a way to verify entry selection without needing to install multiple JDKs to run the same test.

## 10. Checking the JAR Before Release

You should check at least four aspects.

### Checking the manifest

~~~bash
jar --extract --file com.acme.greeting.jar META-INF/MANIFEST.MF
~~~

Open the manifest and confirm it contains:

~~~text
Multi-Release: true
~~~

### Checking the entry structure

~~~bash
jar --list --file com.acme.greeting.jar
~~~

Confirm that base classes are at the root and alternative classes are in the correct version directories.

### Checking API consistency across versions

~~~bash
jar --validate --file com.acme.greeting.jar
~~~

Ensure the public API of alternative classes is consistent. Run this check in your pipeline before releasing the artifact.

### Checking the module descriptor

~~~bash
jar --describe-module --file com.acme.greeting.jar --release 17
~~~

Confirm the correct module name, `exports`, and `requires`. Then compile and run a modular consumer against the packaged JAR itself, not just against the class file directories produced during the build.

## 11. Common Errors

| Symptom | Cause | Resolution |
|---|---|---|
| Runtime always uses the base class | Manifest lacks `Multi-Release: true` or the entry is at the wrong path | Check the manifest and `jar --list` |
| Runtime throws `UnsupportedClassVersionError` | A newer-version class is loaded on an older runtime or placed at the JAR root by mistake | Place the class in the proper `META-INF/versions/N` directory |
| Java 21 does not pick the Java 21 version | Directory is not named `versions/21` or the JAR is not marked multi-release | Check the structure and manifest |
| Consumer encounters `NoSuchMethodError` | Alternative class API differs from the base class | Keep public signatures consistent and run `jar --validate` |
| JAR is not recognized as modular | `module-info.class` is misplaced or the release descriptor is not selected | Check the manifest and use `jar --describe-module --release N` |
| Unexpected module name | Name in `module-info` or `Automatic-Module-Name` is inconsistent | Keep the module name stable and verify the descriptor |
| New feature fails on older runtimes | New code accidentally ended up in the base class or a dependency is incompatible | Move the new implementation into the proper version directory and keep the base implementation compatible |

A dangerous mistake is testing the JAR only on the latest JDK. Doing so can miss bugs in the base class. Test at minimum the baseline runtime and the latest runtime that the library claims to support.

## 12. Design and Release Principles

- Clearly choose the minimum Java version your library supports.
- Compile base classes with `javac --release` matching the baseline.
- Compile each alternative implementation with the release represented by its directory.
- Always include `Multi-Release: true` in the root manifest.
- Keep packages, class names, and public APIs compatible across versions.
- Place `module-info.class` in the version directory appropriate for the runtime that should recognize the descriptor.
- Use `jar --validate` and `jar --describe-module` in your pipeline.
- Test consumers on the baseline and on runtimes with newer implementations.
- Do not let classes compiled for a newer JDK appear at the JAR root if the baseline runtime does not support that class file version.
- Document the Java versions on which the artifact has been tested.

## Conclusion

A Multi-Release JAR allows a single JAR file to contain base classes alongside implementations dedicated to newer Java versions. The manifest attribute `Multi-Release: true` enables the selection mechanism; `META-INF/versions/N` holds the alternatives; the runtime selects the highest version that does not exceed the running Java version.

For modular MR-JARs, the module descriptor can also be placed in a version directory so compatible runtimes recognize the module. Keep the API consistent, compile each part with `--release`, validate with `jar --validate`, and run consumers on target runtimes. This enables a single artifact to maintain a shared API contract while leveraging implementations tailored to each Java generation.
