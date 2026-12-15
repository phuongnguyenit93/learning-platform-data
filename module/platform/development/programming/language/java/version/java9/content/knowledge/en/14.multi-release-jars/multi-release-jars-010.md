# Testing Each Target JDK and Detecting Behavioral Differences

## 1. Why Test on Each Target JDK?

An application can compile cleanly and still behave differently across JDK versions. Differences can come from compiled bytecode/APIs, how the runtime selects classes in a multi-release JAR, changes in platform libraries, or the execution environment such as operating system, locale, charset, and TLS providers.

With a multi-release JAR (MR-JAR), testing each JDK is even more critical: a single JAR file can contain multiple implementations of the same class. The JVM will pick the implementation matching the running runtime version. If you test only on the JDK used for building, you can miss code branches selected on the remaining JDKs.

Distinguish three versions:

| Version | Meaning | How to verify |
| --- | --- | --- |
| JDK used to build | The JDK running the compiler and packaging tools. | `javac -version`, `jar --version`. |
| Compile-time compatibility level | The Java language version, bytecode format, and platform APIs the source is allowed to use. | `javac --release N`. |
| JDK used at runtime | The JVM that actually loads the JAR and executes the application. | Run with each target JDK's `java` and record `java -version`. |

`--release` controls compilation output. It does not replace running tests on real runtime JDKs.

## 2. Which Implementation Does the Runtime Select in a Multi-Release JAR?

An MR-JAR is identified by the following attribute in the JAR manifest:

```text
Multi-Release: true
```

A JAR with a base implementation and a Java 17 implementation has a structure like:

```text
app.jar
├── META-INF/
│   ├── MANIFEST.MF
│   └── versions/
│       └── 17/
│           └── com/acme/RuntimeInfo.class
└── com/
    └── acme/
        ├── Main.class
        └── RuntimeInfo.class
```

- The class in the root directory is the base implementation, used when the runtime has no matching alternative version.
- The class in `META-INF/versions/17/` is the implementation for Java 17 and later.
- On a Java 17 runtime, the JVM selects the class in `versions/17`.
- On a Java 21 or 25 runtime, if the JAR has no higher version directory, the JVM still selects the class in `versions/17`.
- If the runtime is below 17, the JVM uses the class in the root directory.

When multiple version directories exist, the runtime selects the directory with the highest version number not exceeding the runtime's own feature version. For example, if a JAR has directories `9`, `17`, and `21`, JDK 17 chooses `17`, JDK 21 chooses `21`, and JDK 25 also chooses `21` if `25` does not exist.

The `Multi-Release: true` attribute is mandatory for the runtime to interpret entries in `META-INF/versions/` as alternative versions. If this attribute is missing, those entries are not used under MR-JAR rules.

Implementations across versions must preserve the API contract that the application and dependent libraries rely on. Internal algorithms may vary, yet the same public call should not carry unintended differences in meaning or error conditions unless explicitly specified.

## 3. Building a Small MR-JAR to Observe Differences

This example sets Java 11 as the baseline and adds an alternative implementation starting at Java 17. The `src/base` directory holds the base code; `src/v17` holds the replacement class with the same fully qualified name.

```text
src/
├── base/com/acme/
│   ├── Main.java
│   └── RuntimeInfo.java
└── v17/com/acme/
    └── RuntimeInfo.java
```

**Base implementation — `src/base/com/acme/RuntimeInfo.java`:**

```java
package com.acme;

public final class RuntimeInfo {
    private RuntimeInfo() {}

    public static String implementation() {
        return "base implementation";
    }
}
```

**Java 17 implementation — `src/v17/com/acme/RuntimeInfo.java`:**

```java
package com.acme;

public final class RuntimeInfo {
    private RuntimeInfo() {}

    public static String implementation() {
        return "Java 17+ implementation";
    }
}
```

**Shared caller — `src/base/com/acme/Main.java`:**

```java
package com.acme;

public final class Main {
    public static void main(String[] args) {
        System.out.println(RuntimeInfo.implementation());
    }
}
```

Compile both implementations using a JDK 17 or later compiler:

```powershell
New-Item -ItemType Directory -Force out/base | Out-Null
New-Item -ItemType Directory -Force out/v17/META-INF/versions/17 | Out-Null

javac --release 11 -d out/base src/base/com/acme/RuntimeInfo.java src/base/com/acme/Main.java
javac --release 17 -d out/v17/META-INF/versions/17 -cp out/base src/v17/com/acme/RuntimeInfo.java
```

`--release 11` restricts the base code to Java 11 APIs and class file format. `--release 17` allows the alternative implementation to use Java 17 APIs. The output path of the alternative class must sit under `META-INF/versions/17` in the final JAR.

Create the manifest and package:

```powershell
$manifest = "Manifest-Version: 1.0`r`nMulti-Release: true`r`n`r`n"
[System.IO.File]::WriteAllText('MANIFEST.MF', $manifest, [System.Text.UTF8Encoding]::new($false))

jar --create --file app.jar --manifest MANIFEST.MF -C out/base . -C out/v17 .
jar --list --file app.jar
```

The entry listing should contain both `com/acme/RuntimeInfo.class` and `META-INF/versions/17/com/acme/RuntimeInfo.class`. If the versioned entry is missing or the manifest lacks `Multi-Release: true`, the JAR will not behave as intended.

Running on JDK 11 prints:

```text
base implementation
```

Running the exact same `app.jar` on JDK 17 or later prints:

```text
Java 17+ implementation
```

The example intentionally keeps the `RuntimeInfo.implementation()` API identical in both versions. The `Main` class does not need to know which implementation is being selected.

## 4. Testing the Same Artifact on Each Runtime JDK

Do not simply switch `JAVA_HOME` and rebuild in every job. Build and package the artifact once using a JDK new enough for all source sets, then distribute that exact JAR file to jobs running on each target JDK. This verifies the same binary and avoids having each job accidentally produce a different artifact.

The PowerShell example below runs the same `app.jar` across the declared JDKs. Paths are illustrative; replace them with the actual JDK directories installed on your machine or runner:

```powershell
$jdkHomes = @{
    11 = 'C:\jdks\jdk-11'
    17 = 'C:\jdks\jdk-17'
    21 = 'C:\jdks\jdk-21'
    25 = 'C:\jdks\jdk-25'
}

foreach ($target in ($jdkHomes.Keys | Sort-Object)) {
    $java = Join-Path $jdkHomes[$target] 'bin\java.exe'
    if (-not (Test-Path $java)) {
        throw "Missing runtime for JDK $($target): $java"
    }

    $versionLine = & $java -version 2>&1 | Select-Object -First 1
    $featureLine = & $java -XshowSettings:properties -version 2>&1 |
        Select-String 'java.specification.version' | Select-Object -First 1
    $feature = [int](($featureLine.ToString() -split '=')[-1].Trim())
    if ($feature -ne [int]$target) {
        throw "Expected JDK $($target) but executable reports feature $feature"
    }

    $actual = (& $java -cp app.jar com.acme.Main) -join ''
    $expected = if ([int]$target -ge 17) {
        'Java 17+ implementation'
    } else {
        'base implementation'
    }

    if ($actual -ne $expected) {
        throw "JDK $($target) ($versionLine) expected '$expected' but got '$actual'"
    }
    Write-Output "PASS JDK $($target): $actual"
}
```

Include in the matrix only the JDKs your product commits to supporting. If the product supports multiple vendors or operating systems, expand the matrix to reflect actual deployment environments. A single run on JDK 25 does not prove the application works on JDK 21; every target runtime must be executed individually.

## 5. Integrating Testing into CI

For a project with a Java 11 baseline and a Java 17 alternative implementation, you can split the pipeline into two stages:

1. **Build job:** uses JDK 17 or newer to compile the source sets, build the MR-JAR, and upload the artifact.
2. **Runtime test jobs:** each job installs one supported JDK, downloads the exact artifact from the build job, and runs smoke tests along with contract/integration tests on that runtime.

Example GitHub Actions skeleton; `target/app.jar` is the artifact path produced by the project's build configuration:

```yaml
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'
      - run: ./mvnw -B package
      - uses: actions/upload-artifact@v4
        with:
          name: application-jar
          path: target/app.jar

  runtime-tests:
    needs: build
    runs-on: ubuntu-latest
    strategy:
      fail-fast: false
      matrix:
        java: ['11', '17', '21', '25']
    steps:
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: ${{ matrix.java }}
      - uses: actions/download-artifact@v4
        with:
          name: application-jar
          path: artifact
      - name: Run runtime contract tests
        env:
          TARGET_JDK: ${{ matrix.java }}
        run: ./scripts/test-runtime.sh artifact/app.jar
```

Example `scripts/test-runtime.sh` script for the MR-JAR above:

```bash
#!/usr/bin/env bash
set -euo pipefail

jar_path="${1:?Usage: test-runtime.sh path/to/app.jar}"
actual="$(java -cp "$jar_path" com.acme.Main)"

if [ "$TARGET_JDK" -ge 17 ]; then
  expected='Java 17+ implementation'
else
  expected='base implementation'
fi

if [ "$actual" != "$expected" ]; then
  printf 'Expected: %s\nActual: %s\n' "$expected" "$actual"
  exit 1
fi

printf 'PASS JDK %s: %s\n' "$TARGET_JDK" "$actual"
```

In real projects, this script should also invoke contract/integration test suites against the same artifact. If the project does not use Maven, replace the build command with the corresponding packaging task; the principle of keeping the artifact identical across jobs still applies.

If an implementation for Java 25 is compiled with `--release 25`, the build job must use JDK 25 or newer. Runtime test jobs still run on every supported JDK, including JDKs older than the one used for building.

## 6. Detecting Behavioral Differences Across JDKs

Testing should not merely confirm that the application starts. Define key contracts and run the same test suite on each runtime:

- **Implementation selection:** confirm the right base class or class in `META-INF/versions/N` is used on each JDK.
- **API contract:** return values, promised exceptions, null handling, data ordering, and boundary behavior must remain consistent with the application specification.
- **Serialization and data:** verify reading old data, writing new data, date/time formatting, and schema compatibility if the product includes these features.
- **Concurrency and performance:** test for race conditions, timeouts, deadlocks, and critical performance thresholds on deployment runtimes.
- **Platform integration:** if the application uses TLS, certificates, DNS, file systems, or native libraries, test these flows on actual JDKs and operating systems.

Every implementation does not have to produce identical internal strings. An MR-JAR can optimize algorithms per JDK. Compare results against the public contract while documenting which differences are intentional and which are regressions.

The environment can also cause results to diverge. Explicitly set charset, locale, and timezone when they are part of the test contract. For example, use `StandardCharsets.UTF_8` instead of the machine's default charset when reading/writing protocols or files with a defined encoding. Relying on the default timezone can cause the same instant to be formatted into different dates/times across runners.

For each test result, record at least the runtime version (`java -version`), vendor, operating system, artifact name, and artifact checksum. When one JDK fails, this information helps reproduce the exact environment and determine whether the issue lies in the runtime, the artifact, or the deployment configuration.

## 7. Inspecting an MR-JAR When Errors Occur

When a JDK picks the wrong implementation or behaves unexpectedly, inspect in this order:

1. **Manifest:** open `META-INF/MANIFEST.MF` in the JAR and confirm it contains `Multi-Release: true`.
2. **Entries:** run `jar --list --file app.jar`; confirm base classes and `META-INF/versions/N/` entries are packaged in the proper locations.
3. **Actual runtime:** record `java -version` and `java.specification.version` of the executable running the test; avoid confusing the build JDK with the runtime JDK.
4. **Selected version:** identify the highest version directory not exceeding the runtime's feature version. If no matching directory exists, the runtime uses the base class.
5. **Compilation level:** inspect `javac --release` commands for each source set and ensure versioned classes do not call APIs newer than their intended JDK level.
6. **Artifact:** confirm every job is running the exact same built JAR rather than accidentally picking up a `classes` directory or stale cached JAR.

If a failure occurs on only one JDK, preserve the artifact and logs of the failing job, then rerun that exact artifact in the matching environment. Do not rush to edit shared code before identifying which implementation the runtime loaded.

## 8. Release Checklist

- The baseline and list of supported runtime JDKs are clearly defined.
- Base code and each versioned source set are compiled with the appropriate `--release`.
- Manifest contains `Multi-Release: true`, and the JAR holds the right entries at the root and in `META-INF/versions/N/`.
- The exact same artifact is executed on each target JDK in CI.
- Implementation selection and contract/integration tests are verified on every runtime.
- Intentional behavioral differences are recorded as test expectations; regressions fail the pipeline.
- Logs record JDK version, vendor, operating system, and artifact checksum for reproducibility.

Testing each target JDK validates both sides of an MR-JAR: the compiler produced the proper class versions and the actual runtime selected the proper implementation. `--release` controls compile-time compatibility; only running the artifact on each supported JDK confirms runtime behavior at deployment.
