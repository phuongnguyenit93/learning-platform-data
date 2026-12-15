# Validating Contents with `jar --validate`

## 1. Role of `jar --validate` in Multi-Release JARs

A Multi-Release JAR (abbreviated MR-JAR) allows a single JAR to contain alternative classes or resources for newer Java versions while keeping base contents to run on older versions.

An MR-JAR typically has the structure:

~~~text
library.jar
├── META-INF/
│   ├── MANIFEST.MF
│   └── versions/
│       ├── 11/
│       │   └── com/acme/RuntimeInfo.class
│       └── 17/
│           └── com/acme/RuntimeInfo.class
└── com/
    └── acme/
        └── RuntimeInfo.class
~~~

The classes in the root directory form the base version. The **META-INF/versions/11** and **META-INF/versions/17** directories hold alternative versions for Java 11 and Java 17.

The JAR manifest must declare:

~~~text
Manifest-Version: 1.0
Multi-Release: true
~~~

When running on Java 17, the runtime selects the highest matching entry not exceeding the runtime version—that is, the entry in **META-INF/versions/17** if present. When running on Java 11, the runtime selects the entry in **META-INF/versions/11**; if absent, it uses the entry in the root directory.

In a release pipeline, merely seeing entries inside the ZIP is not enough to conclude a JAR is valid. You must check structure, manifest, module descriptor if any, and runtime behavior on every JDK supported by the library.

The **--validate** option of the **jar** tool runs archive content checks according to the rules supported by the JDK version being used. This is a useful step in a JAR verification workflow, especially when packaging modular libraries or MR-JARs. The exact validation scope should be checked against the help output of the specific JDK; a passing validation result does not replace running tests on each target Java version.

## 2. Basic Syntax

Common syntax:

~~~bash
jar --validate --file library.jar
~~~

It can be written more concisely with equivalent options:

~~~bash
jar --validate -f library.jar
~~~

Where:

- **jar** is the JAR packaging and inspection tool bundled with the JDK.
- **--validate** requests validating the archive contents using the capabilities of the current tool.
- **--file** or **-f** specifies the JAR to inspect.

Before adding the command to CI, verify the tool version:

~~~bash
jar --version
jar --help
~~~

On Windows PowerShell, you can invoke the tool from a specified JDK:

~~~powershell
& "$env:JAVA_HOME\bin\jar.exe" --version
& "$env:JAVA_HOME\bin\jar.exe" --help
& "$env:JAVA_HOME\bin\jar.exe" --validate --file .\build\library.jar
~~~

Use the `jar` tool from the project's target JDK. If multiple JDKs are installed on the machine, the `jar` found on `PATH` may differ from the JDK on which the application will run.

## 3. What to Check in an MR-JAR

An MR-JAR must obey packaging rules so the runtime selects the intended class or resource version.

### 3.1. Manifest must enable Multi-Release

The **Multi-Release: true** attribute in the manifest marks a JAR as multi-release. Without this attribute, entries under **META-INF/versions/** are not processed as MR-JAR alternatives.

Check entries with:

~~~bash
jar --list --file library.jar
~~~

You can extract the manifest to inspect its contents:

~~~bash
jar --extract --file library.jar META-INF/MANIFEST.MF
~~~

Then open **META-INF/MANIFEST.MF** and confirm it contains the line:

~~~text
Multi-Release: true
~~~

If you modify the manifest, repackage the JAR and rerun all checks. Never patch a released JAR directly and skip testing the final artifact.

### 3.2. Version directories must have valid version numbers

Versioned entries reside under:

~~~text
META-INF/versions/<N>/
~~~

where **N** is the Java version at which the entry takes effect. The MR-JAR mechanism starts at Java 9, so version directories must follow MR-JAR versioning rules.

For example:

- **META-INF/versions/9/** for Java 9 and later.
- **META-INF/versions/11/** for Java 11 and later.
- **META-INF/versions/17/** for Java 17 and later.

Do not place alternative entries arbitrarily under directories that violate versioning rules. Check the actual paths with **jar --list --file**.

### 3.3. Alternative entries must be compatible with the base version

An alternative class must preserve the binary name and role matching the base class. If a newer Java version alters public signatures or behavior in ways consumers do not expect, the application might compile yet fail when executed on another version.

When designing an MR-JAR:

- Keep public APIs stable across versions if the library requires source and binary compatibility.
- Override implementations only when there is a clear technical reason.
- Keep required resources and configurations in their proper locations.
- Never assume every entry in a version directory is selected on every JDK.
- Test on each Java version declared as supported.

### 3.4. If the JAR is a modular JAR

A JAR containing **module-info.class** is an explicit modular JAR. When combined with a multi-release layout, pay attention to the placement and consistency of the module descriptor as well as the packaged packages.

**jar --validate** can perform validity and consistency checks for modular JARs supported by the tool version. Read the tool's output and also inspect the module descriptor with:

~~~bash
jar --describe-module --file library.jar
~~~

Do not treat the ability to open a JAR as a ZIP file as proof that its module descriptor or package boundaries are properly designed.

## 4. Using `jar --validate` in Verification Workflows

A practical workflow should verify the artifact after packaging completes:

1. Build the JAR from compiled outputs.
2. Inspect the entry list with **jar --list**.
3. Confirm the manifest contains **Multi-Release: true** if it is an MR-JAR.
4. Run **jar --validate** to execute the archive checks provided by the current JDK.
5. If the JAR has a module descriptor, inspect the module name and descriptor with **jar --describe-module**.
6. Run tests on each target JDK to confirm the runtime selects the right implementation.
7. Verify the signature if the artifact is digitally signed.

Validation command:

~~~bash
jar --validate --file build/library.jar
~~~

Do not rely on fixed stdout text because messages can vary across JDKs. In automated scripts, check the process exit code and save both stdout and stderr for troubleshooting.

Shell example:

~~~bash
if jar --validate --file build/library.jar; then
    echo "JAR validation passed"
else
    echo "JAR validation failed" >&2
    exit 1
fi
~~~

PowerShell example:

~~~powershell
& "$env:JAVA_HOME\bin\jar.exe" --validate --file ".\build\library.jar"

if ($LASTEXITCODE -ne 0) {
    throw "JAR validation failed"
}
~~~

In PowerShell, **$LASTEXITCODE** holds the exit code of the most recent native program. Check it immediately after the `jar` command so another command does not overwrite it.

## 5. Complete Example: Creating and Validating an MR-JAR

The following example builds a library with a base implementation and a Java 17 implementation. A consumer program receives the implementation matching the running JDK.

Project structure:

~~~text
project/
├── MANIFEST.MF
├── src/
│   ├── base/
│   │   └── com/acme/RuntimeInfo.java
│   ├── java17/
│   │   └── com/acme/RuntimeInfo.java
│   └── app/
│       └── com/acme/Main.java
└── build/
~~~

### 5.1. Writing the base implementation

File **src/base/com/acme/RuntimeInfo.java**:

~~~java
package com.acme;

public final class RuntimeInfo {
    private RuntimeInfo() {
    }

    public static String message() {
        return "Base implementation";
    }
}
~~~

This implementation is packaged at the JAR root. It acts as the fallback for JDKs without a matching alternative entry.

### 5.2. Writing the Java 17 implementation

File **src/java17/com/acme/RuntimeInfo.java**:

~~~java
package com.acme;

public final class RuntimeInfo {
    private RuntimeInfo() {
    }

    public static String message() {
        return "Java 17 implementation";
    }
}
~~~

The package name, class name, and public method signature match the base version. When running on Java 17 and later, the runtime can select the alternative entry in version directory 17.

### 5.3. Creating the manifest

File **MANIFEST.MF**:

~~~text
Manifest-Version: 1.0
Multi-Release: true
~~~

The manifest must end its main attributes with a blank line; save the file with a trailing newline so the `jar` tool parses the manifest format correctly.

### 5.4. Compiling both versions

From the **project** directory, using JDK 17 or later:

~~~bash
mkdir -p build/base build/versions/17 build/app
javac --release 11 -d build/base src/base/com/acme/RuntimeInfo.java
javac --release 17 -d build/versions/17 src/java17/com/acme/RuntimeInfo.java
~~~

The first command compiles the base implementation compatible with Java 11. The second compiles the alternative implementation for Java 17.

On Windows PowerShell, you can create the directories with:

~~~powershell
New-Item -ItemType Directory -Force build/base, build/versions/17, build/app
~~~

Then run the same two `javac` commands inside the project directory.

### 5.5. Packaging the Multi-Release JAR

~~~bash
jar --create --file build/runtime-info.jar --manifest MANIFEST.MF -C build/base . --release 17 -C build/versions/17 .
~~~

The **-C build/base .** portion adds the base implementation to the JAR root. The **--release 17 -C build/versions/17 .** portion adds the alternative implementation to **META-INF/versions/17/**.

Inspect the structure:

~~~bash
jar --list --file build/runtime-info.jar
~~~

The listing should include entries matching:

~~~text
META-INF/MANIFEST.MF
com/acme/RuntimeInfo.class
META-INF/versions/17/com/acme/RuntimeInfo.class
~~~

### 5.6. Running validation and checking the manifest

~~~bash
jar --validate --file build/runtime-info.jar
jar --extract --file build/runtime-info.jar META-INF/MANIFEST.MF
~~~

Open the extracted manifest and confirm **Multi-Release: true**. If validation reports errors, resolve them before releasing the artifact. Exact messages and validation scope depend on the JDK version running the tool.

### 5.7. Creating a consumer to verify version selection

File **src/app/com/acme/Main.java**:

~~~java
package com.acme;

public class Main {
    public static void main(String[] args) {
        System.out.println(RuntimeInfo.message());
    }
}
~~~

Compile the consumer targeting Java 11 compatibility:

~~~bash
javac --release 11 -cp build/runtime-info.jar -d build/app src/app/com/acme/Main.java
~~~

Run on JDK 17:

~~~bash
java -cp "build/runtime-info.jar:build/app" com.acme.Main
~~~

Output on Linux or macOS:

~~~text
Java 17 implementation
~~~

On Windows, the classpath separator is a semicolon:

~~~powershell
& "$env:JAVA_HOME\bin\java.exe" -cp "build\runtime-info.jar;build\app" com.acme.Main
~~~

If the same artifact is run on JDK 11, the runtime selects the base implementation and the output is:

~~~text
Base implementation
~~~

This example shows that validation is just one step in the pipeline. Testing on each target JDK is what confirms which implementation the runtime actually selects.

## 6. Distinguishing JAR Inspection Tools

Each tool checks a different aspect:

| Tool | Purpose |
|---|---|
| **jar --validate** | Runs the content and consistency checks supported by the current `jar` tool. |
| **jar --list --file** | Lists entries in the archive to check structure and version directories. |
| **jar --describe-module --file** | Displays the module name and module descriptor details if the JAR has module metadata. |
| **jarsigner -verify** | Verifies the JAR's digital signature according to its configuration and associated certificates. |
| **jdeps** | Analyzes class or JAR dependencies. |
| **java / java -cp / java --module-path** | Runs the application or module to verify actual runtime behavior. |

A passing validation command does not prove that digital signatures are valid, dependencies are complete, all classes can load, or every implementation runs properly across all JDKs. Choose tools based on the questions you need answered and combine verification steps when releasing libraries.

## 7. Testing MR-JARs Across Multiple Java Versions

For libraries supporting multiple JDKs, test the minimum version and every LTS version that the project claims to support.

Example test matrix:

| Running JDK | Expected implementation in example | Result to confirm |
|---|---|---|
| Java 11 | Version at the root directory | Prints `Base implementation`. |
| Java 17 | Version in `META-INF/versions/17` | Prints `Java 17 implementation`. |
| Java 21 | Version in `META-INF/versions/17` | Prints `Java 17 implementation` if no version 21 entry exists. |

For newer JDKs, the runtime selects the highest version entry not exceeding the runtime version. If the JAR adds a version 21 directory, Java 21 will select that version.

Tests should cover:

- Confirming the manifest enables multi-release.
- Confirming base entries remain present.
- Confirming versioned entries sit in the proper directories.
- Confirming public APIs across alternatives are compatible.
- Running the consumer on every supported JDK.
- Testing resources, reflection, serialization, and service loading if the library uses those features.

Do not run only on the newest JDK and conclude the JAR is compatible with older JDKs.

## 8. Common Errors and Troubleshooting

| Symptom | Causes to check |
|---|---|
| `jar` reports `unrecognized option --validate` | The `jar` executable is not from the expected JDK or the tool version does not support the option. Check `jar --version` and `jar --help`. |
| `META-INF/versions` entries exist in the JAR, yet the runtime does not pick them | Manifest lacks `Multi-Release: true` or entry paths violate the rules. |
| Older JDK fails to run the JAR | Classes at the root directory were compiled with too new a target. Compile the base version with `--release` matching the lowest supported JDK. |
| Newer JDK still runs the base version | Alternative entry has the wrong path name, invalid version, or manifest does not enable multi-release. |
| Consumer hits `NoSuchMethodError` on one JDK | API between base and alternative versions is incompatible. Compare public signatures and run binary compatibility checks. |
| Validation passes, yet the application still fails | Validation does not execute the full application. Check dependencies, module path/classpath, and run integration tests on the target JDK. |
| Manifest is not recognized | Manifest is in the wrong location, malformed, or missing `Multi-Release`. Inspect with `jar --extract`. |
| CI runs a different JDK than the development machine | `PATH` or `JAVA_HOME` differs. Invoke `java` and `jar` from the exact JDK pinned in the pipeline. |
| Digital signature becomes invalid after editing the JAR | Changing archive contents breaks the existing signature. Repackage and re-sign following the release process. |

## 9. Integrating Validation into CI

A straightforward pipeline can perform these steps:

1. Compile the base version with **--release** of the lowest supported JDK.
2. Compile each alternative implementation with its corresponding release.
3. Build the JAR with the **Multi-Release: true** manifest attribute.
4. List entries and confirm the **META-INF/versions** layout.
5. Run **jar --validate** using the pinned JDK.
6. Inspect the module descriptor if the artifact is a modular JAR.
7. Run tests across the supported JDK matrix.
8. Sign the artifact after finishing all content modifications.
9. Archive the artifact and validation logs alongside JDK version details.

Bash script example:

~~~bash
set -euo pipefail

JAR_FILE="build/runtime-info.jar"

jar --list --file "$JAR_FILE"
jar --validate --file "$JAR_FILE"

java -version
java -cp "$JAR_FILE:build/app" com.acme.Main
~~~

In real CI setups, run a dedicated test step for each JDK in the matrix. If validation or tests fail, the pipeline must halt before publishing the artifact.

## 10. Pre-Release Checklist

- [ ] JAR has a manifest with **Multi-Release: true**.
- [ ] Base implementation exists in the root directory.
- [ ] Alternative entries reside properly under **META-INF/versions/<N>/**.
- [ ] Base version is compiled compatibly with the lowest supported JDK.
- [ ] Alternative implementations preserve API compatibility per library guarantees.
- [ ] **jar --validate --file** has been run with the pipeline's exact JDK.
- [ ] Entry list and manifest of the final artifact have been inspected.
- [ ] Module descriptor has been checked if the JAR is a modular JAR.
- [ ] Tests have been executed on each JDK declared as supported.
- [ ] Digital signature has been verified after packaging completed.
- [ ] JDK version and verification logs have been saved for reproducibility.

## 11. Conclusion

**jar --validate** is a step that checks JAR contents according to the rules supported by the current `jar` tool version. When working with MR-JARs, run it after packaging while also checking the manifest, **META-INF/versions** layout, module descriptor if present, and actual execution results on each target JDK.

A passing validation result is a good signal of archive consistency within the tool's scope. For safe releases, still verify implementation selection, API compatibility, dependencies, and signatures using the corresponding tools and tests.