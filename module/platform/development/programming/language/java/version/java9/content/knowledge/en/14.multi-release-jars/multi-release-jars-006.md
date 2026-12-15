# Packaging a Multi-Release JAR with the `jar --release` Option

## 1. Purpose and Principle

A Multi-Release JAR (MRJAR) allows a single JAR file to contain shared classes along with alternative class versions targeting different Java versions. This enables a library to keep a base implementation for its chosen minimum Java version while providing implementations that leverage newer APIs or capabilities on newer runtimes.

The `--release VERSION` option of the `jar` tool places all files specified after that option inside the directory:

```text
META-INF/versions/VERSION/
```

For example, `--release 21` places subsequent files under `META-INF/versions/21/`. When running an application on Java 9 or later, the JVM views the JAR according to the runtime version: it chooses the version in the highest version directory not exceeding the running Java version; if no matching version exists, it uses the file at the JAR root.

For example, with a JAR containing a base version and a Java 21 version:

- A Java 17 runtime uses the class at the JAR root.
- A Java 21 runtime uses the class in `META-INF/versions/21/`.
- A Java 25 runtime also uses the Java 21 version if the JAR has no Java 25 version.

This mechanism is useful when optimizing a library for newer runtimes while maintaining a compatible baseline. It does not automatically turn every JAR into an MRJAR: the manifest must contain the `Multi-Release: true` attribute. When creating a JAR with `jar --release`, the tool adds this attribute to the manifest automatically.

## 2. Distinguishing `jar --release` from `javac --release`

Both options share the same name, yet perform two different tasks:

| Option | Tool | Effect |
|---|---|---|
| `javac --release 17` | Compiler | Compiles source code against the Java language, Java APIs, and bytecode format of Java 17. |
| `jar --release 21` | Packaging tool | Places subsequent files under `META-INF/versions/21/` in the JAR. |

`jar --release` does not compile source code, does not alter bytecode, and does not guarantee that compiled classes are compatible with the directory's version. Compile each implementation with the appropriate `javac --release` before packaging.

MRJAR version directories start at Java 9. Therefore, the value passed to `jar --release` must be 9 or higher. The minimum Java version supported by an application still depends on the bytecode and APIs used by classes at the JAR root.

## 3. Preparing the Implementations

The example below uses Java 17 as the baseline and provides a separate implementation for Java 21. Both classes share the same fully qualified name `demo.RuntimeMessage` and public API; method bodies return different messages so it is easy to observe which version the runtime selected.

Directory layout:

```text
project/
├── src/
│   ├── base/
│   │   └── demo/
│   │       └── RuntimeMessage.java
│   └── java21/
│       └── demo/
│           └── RuntimeMessage.java
└── build/
```

**Base implementation — `src/base/demo/RuntimeMessage.java`:**

```java
package demo;

public final class RuntimeMessage {
    private RuntimeMessage() {
    }

    public static String message() {
        return "Base implementation (Java 17+)";
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
```

**Java 21 implementation — `src/java21/demo/RuntimeMessage.java`:**

```java
package demo;

public final class RuntimeMessage {
    private RuntimeMessage() {
    }

    public static String message() {
        return "Java 21 implementation";
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
```

Both versions must maintain the same class path inside the JAR: `demo/RuntimeMessage.class`. When placed into the MRJAR, the Java 21 version resides at `META-INF/versions/21/demo/RuntimeMessage.class`.

## 4. Compiling and Creating the Multi-Release JAR

Run the following commands in PowerShell from the `project` directory. Create the output directories, compile each implementation, and package them in the proper order:

```powershell
New-Item -ItemType Directory -Force -Path build/base, build/java21 | Out-Null

javac --release 17 -d build/base src/base/demo/RuntimeMessage.java
javac --release 21 -d build/java21 src/java21/demo/RuntimeMessage.java

jar --create --file build/runtime-message.jar -C build/base . --release 21 -C build/java21 .
```

Explanation of the JAR creation command:

1. `--create` requests creating a new archive.
2. `--file build/runtime-message.jar` specifies the output JAR name and path.
3. `-C build/base .` changes into `build/base` and adds its contents to the JAR root.
4. `--release 21` switches the packaging target of subsequent files to `META-INF/versions/21/`.
5. `-C build/java21 .` adds the Java 21 implementation into the corresponding version directory.

**Option order matters.** Add base classes before `--release 21`. If you place `--release 21` before the base classes, those files will also be placed inside the version directory and the JAR may lack a root implementation for older runtimes to use.

## 5. Inspecting Contents and Running

List the entries in the JAR:

```powershell
jar --list --file build/runtime-message.jar
```

Key paths in the output:

```text
demo/RuntimeMessage.class
META-INF/versions/21/demo/RuntimeMessage.class
META-INF/MANIFEST.MF
```

The manifest generated by the tool contains the main attribute:

```text
Multi-Release: true
```

This attribute tells the runtime to apply the MRJAR view. If you build the `META-INF/versions` structure manually using a ZIP tool or another packaging workflow, you must ensure the manifest contains `Multi-Release: true`; creating the directories alone is not enough.

Run the program:

```powershell
java -cp build/runtime-message.jar demo.RuntimeMessage
```

On Java 21 and later runtimes, the example output is:

```text
Java 21 implementation
```

On a Java 17 runtime, the class in version directory 21 is not selected, so the output is:

```text
Base implementation (Java 17+)
```

You can verify API consistency across versions with:

```powershell
jar --validate --file build/runtime-message.jar
```

The `--validate` option checks whether the APIs exported by the MRJAR are consistent across versions. The command succeeds with exit code 0; you must still run tests on the runtimes your library commits to supporting, because API validation does not prove that the implementations behave identically.

## 6. Design Rules and Common Errors

- **Keep the base implementation at the JAR root.** This serves as the fallback when the runtime has no matching version directory. The actual baseline must be determined by the bytecode version and APIs used by the base classes.
- **Preserve the class name and corresponding path.** Alternative classes must reside under the same relative path inside `META-INF/versions/VERSION/`; for example, `demo/RuntimeMessage.class` becomes `META-INF/versions/21/demo/RuntimeMessage.class`.
- **Compile against the proper target version.** Use `javac --release 17` for base classes and `javac --release 21` for the Java 21 implementation. Simply naming a directory `21` does not turn bytecode into Java 21 bytecode.
- **Maintain compatible APIs.** Alternative classes should generally keep the constructors, methods, and public types that callers compiled against. Divergent APIs can cause an application to work on one runtime yet fail linkage on another.
- **Inspect the manifest.** If `Multi-Release: true` is missing during manual packaging, the runtime will not treat versioned entries under MRJAR rules.
- **Do not misplace base files.** Every file specified after `--release VERSION` is placed in that version directory. Incorrect ordering can eliminate the root fallback.
- **Verify both structure and behavior.** Use `jar --list` to check paths, `jar --validate` to check API consistency, and run tests on every target Java version.

You do not need to create alternatives for every Java version. Add version directories only when an implementation genuinely requires separate APIs or behavior; versions without an alternative use the closest matching version or the base version at the JAR root.

## 7. When to Use

Use an MRJAR when a library must support multiple Java versions yet can benefit from newer APIs or implementations on newer runtimes. For instance, a class can use a base implementation on Java 17 and an optimized implementation on Java 21 and later in the same artifact.

If a product supports only one Java version or has no runtime-specific implementation differences, a plain JAR is simpler. MRJARs increase the number of variants to compile, test, and maintain; add version directories only where they deliver clear value.
