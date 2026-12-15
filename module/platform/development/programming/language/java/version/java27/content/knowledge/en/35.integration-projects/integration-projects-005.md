# Creating an Application Distribution with CI, a Runtime Image, and Operational Documentation

A Java application with valid source code that runs in an IDE is still not a **distribution** ready to hand over to operators. When deploying the application to a new machine, practical questions must be answered: which JDK is used, which artifact matches the operating system, how to start it, verify health, collect logs, manage configuration, apply security patches, roll back a faulty release, and verify that the artifact came from a trusted pipeline?

This lesson in the **Integration Projects** chapter, under the **Java 27 and Related Topics** module, walks through a complete pipeline from source code to distribution. The scope focuses on tools **currently supported by JDK 27**: `javac`, `jar`, `jdeps`, `jlink`, `jpackage`, JPMS, modern I/O APIs, and CI workflows. Java Web Start, pre-installed system `jre` assumptions, the Applet model, and obsolete release mechanisms are not used.

**Lifecycle note:** Java 27 is a feature release, **not an LTS**. When choosing Java 27 for deployment, operations teams need an upgrade schedule to the subsequent release, must track JDK vendor security advisories, and verify support policies. For products requiring a slower upgrade cadence, consider an appropriate LTS JDK; however, this entire lesson illustrates Java 27 as required by the module.

## 1. Deliverables to Produce

After this lesson, a real project can produce:

1. **Modular Java source code** with `module-info.java` and a stable entry point.
2. **Build artifact**: compiled modular JAR with versioning and checksums.
3. **Automated checks**: compilation, input/output checks, negative tests, and smoke tests against the runtime image.
4. **Custom runtime image** built with `jlink`, bundling only required modules instead of expecting users to install an external JDK.
5. **Application image** built with `jpackage`, bundling a launcher and runtime; extendable into OS-specific installers.
6. **CI pipeline** running on Linux, Windows, and macOS via a build matrix; releasing only after mandatory checks pass.
7. **Operational documentation (runbook)**: installation, execution, configuration, diagnostics, upgrades, rollbacks, and uninstallation.
8. **Release metadata**: version, JDK vendor/build, OS/architecture, hash, build provenance, and compatibility requirements.

### 1.1. End-to-End Flow

~~~mermaid
flowchart LR
    S[Java source + tests] --> C[Compile]
    C --> J[Modular JAR]
    J --> T[Automated checks]
    T --> L[jlink runtime image]
    L --> R[Runtime smoke test]
    R --> P[jpackage app image]
    P --> V[Packaged launcher smoke test]
    V --> A[Archive, hashes, release metadata]
    A --> O[Install, operate, monitor, rollback]
~~~

**Quality rule:** if the application image has never been executed on the target operating system, a successful `javac` run only proves compile-time correctness, not that the packaged release works.

## 2. Artifacts to Distinguish

| Component | Example | Structure / Purpose | Runs Directly on Every OS? |
|---|---|---|---|
| **Source** | `.java` and `module-info.java` | Used during development and testing | No, requires compiler/runtime |
| **Modular JAR** | `com.example.ship.jar` | Classes/resources + module descriptor | May require matching Java 27 and dependencies |
| **Custom runtime image** | `build/runtime/` | Runtime linked by `jlink` for one OS/CPU/JDK build | Not cross-platform |
| **Application image** | `ShipCli/` or `ShipCli.app/` | Launcher + runtime + payload | Specific to OS and architecture |
| **Native installer** | `.msi`, `.dmg`, `.deb`, ... | OS-native installation mechanism | Specific to host and packaging tools |
| **Release archive** | `.tar.gz`, `.zip` | Transport format for app image | Must preserve appropriate permissions/metadata |
| **Runbook** | `RUNBOOK.md` | Guidance for operations, incidents, and recovery | Logical steps, adapted per OS |
| **Manifest/hash** | `SHA256SUMS`, release metadata | Verify provenance/version/integrity | Must be trusted via the distribution channel |

A **runtime image** is not the same as a **native-image executable** from an AOT toolchain. `jlink` builds a Java runtime from the module graph; HotSpot, GC, class loading, and JVM features remain active in that runtime image.

## 3. Sample Project: ShipCli for Processing TSV Orders

We use a hypothetical command-line application named **ShipCli**. It reads a TSV file of item SKUs and quantities, sums them, writes a UTF-8 report, supports a self-check mode, and prints its version. TSV is chosen so the exercise focuses on the **release pipeline** rather than writing a full CSV parser.

### 3.1. Public Commands

~~~text
ShipCli --health
ShipCli --version
ShipCli --report <input.tsv> <output.txt>
~~~

Exit code convention:

| Code | Meaning |
|---|---|
| `0` | Success |
| `2` | Invalid syntax or input data |
| `3` | I/O error reading/writing data |

**Contract:** TSV input must have the exact header `sku<TAB>quantity`, a safe ASCII SKU, and a positive integer quantity on each row. This is not a full standard CSV protocol; if the business requires quoted fields, Unicode SKUs, or valid empty fields, define a dedicated parser/schema and tests.

### 3.2. Suggested Directory Tree

~~~text
ship-cli/
├── src/
│   ├── module-info.java
│   └── com/example/ship/Main.java
├── fixtures/
│   ├── valid.tsv
│   └── invalid.tsv
├── docs/
│   ├── RUNBOOK.md
│   └── RELEASE.md
├── .github/
│   └── workflows/
│       └── ci.yml
└── build/                 (generated during build; not committed)
    ├── classes/
    ├── mods/
    ├── checks/
    ├── runtime/
    ├── packages/
    └── dist/
~~~

The files in this tree serve as an **organizational template** for the practice project. In this lesson, the source code, workflow, and runbook are presented in full so you can create them in your own project. They are not automatically written out to another repository while authoring this Knowledge article.

## 4. `module-info.java` and Modular Project Choices

### 4.1. Module Descriptor

Contents of `src/module-info.java`:

~~~java
module com.example.ship {
    // The application uses only APIs from java.base.
    // No need to declare requires java.base as it is the default module.
}
~~~

An explicit named module helps:

- Control dependencies via `requires` as the project grows.
- Put the artifact into a module graph analyzable by `jdeps`.
- Use `jlink --add-modules com.example.ship` to bundle the application module with the runtime.
- Create a launcher by module/main-class name without relying on ad-hoc classpaths.

If a third-party library is only an **automatic module**, `jlink` may fail to link it into an image like an explicit module. In that case, resolve the module descriptor/provider, switch to modular dependencies, or choose another packaging strategy. Never sprinkle `--add-opens` everywhere just to mask broken module graphs.

### 4.2. No Module `opens` Needed for This CLI

`Main` does not need to export packages or use reflection frameworks. Thus, a minimal module descriptor suffices. When an application integrates a JSON mapping/DI framework requiring reflective access, `opens` should be evaluated **per package and actual framework module**.

Do not blindly add `open module ...` or `--add-opens ALL-UNNAMED` to every product, as that weakens encapsulation for no benefit when unneeded.

## 5. Complete Java Source Code: `Main.java`

Save under `src/com/example/ship/Main.java`:

~~~java
package com.example.ship;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.PrintStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.regex.Pattern;

public final class Main {

    private static final String VERSION = "1.0.0";

    private static final Pattern SKU =
            Pattern.compile("[A-Za-z0-9._-]{1,64}");

    private Main() {}

    public static void main(String[] args) {
        int exitCode = run(args, System.out, System.err);

        if (exitCode != 0) {
            System.exit(exitCode);
        }
    }

    static int run(String[] args,
                   PrintStream out,
                   PrintStream err) {

        if (args.length == 1 && args[0].equals("--health")) {
            out.println("status=UP");
            return 0;
        }

        if (args.length == 1 && args[0].equals("--version")) {
            out.println("app=ShipCli");
            out.println("version=" + VERSION);
            out.println("java=" + Runtime.version().feature());
            return 0;
        }

        if (args.length != 3 || !args[0].equals("--report")) {
            err.println(
                    "Usage: --health | --version | --report "
                            + "<input.tsv> <output.txt>");
            return 2;
        }

        Path input = Path.of(args[1]).toAbsolutePath().normalize();
        Path output = Path.of(args[2]).toAbsolutePath().normalize();

        if (input.equals(output)) {
            err.println("Input and output must differ");
            return 2;
        }

        try {
            Summary summary = summarize(input);
            writeReport(output, summary);

            out.println("report=CREATED");
            out.println("records=" + summary.records());
            out.println("total_units=" + summary.totalUnits());

            return 0;
        } catch (IllegalArgumentException | ArithmeticException error) {
            err.println("Invalid data: " + error.getMessage());
            return 2;
        } catch (IOException error) {
            err.println("I/O failure: " + error.getMessage());
            return 3;
        }
    }

    private record Summary(int records, long totalUnits) {
        String toText() {
            return "records=" + records + "\n"
                    + "total_units=" + totalUnits + "\n";
        }
    }

    private static Summary summarize(Path input)
            throws IOException {

        try (BufferedReader reader =
                     Files.newBufferedReader(
                             input, StandardCharsets.UTF_8)) {

            String header = reader.readLine();
            if (!"sku\tquantity".equals(header)) {
                throw new IllegalArgumentException(
                        "Expected header: sku<TAB>quantity");
            }

            int records = 0;
            long totalUnits = 0L;
            String line;

            while ((line = reader.readLine()) != null) {
                int tab = line.indexOf('\t');

                if (tab <= 0 || tab != line.lastIndexOf('\t')) {
                    throw new IllegalArgumentException(
                            "Expected two TSV columns");
                }

                String sku = line.substring(0, tab);
                String rawQuantity = line.substring(tab + 1);

                if (!SKU.matcher(sku).matches()) {
                    throw new IllegalArgumentException(
                            "Invalid SKU: " + sku);
                }

                long quantity = Long.parseLong(rawQuantity);
                if (quantity <= 0) {
                    throw new IllegalArgumentException(
                            "Quantity must be positive");
                }

                records = Math.addExact(records, 1);
                totalUnits = Math.addExact(totalUnits, quantity);
            }

            if (records == 0) {
                throw new IllegalArgumentException(
                        "At least one record is required");
            }

            return new Summary(records, totalUnits);
        }
    }

    private static void writeReport(
            Path output, Summary summary) throws IOException {

        Path parent = output.getParent();
        if (parent == null || !Files.isDirectory(parent)) {
            throw new IOException("Output directory is missing");
        }

        // Temp file lives in the destination directory to support atomic rename.
        Path temporary =
                Files.createTempFile(parent, ".ship-", ".tmp");

        try {
            Files.writeString(
                    temporary,
                    summary.toText(),
                    StandardCharsets.UTF_8);

            Files.move(
                    temporary,
                    output,
                    StandardCopyOption.ATOMIC_MOVE,
                    StandardCopyOption.REPLACE_EXISTING);
        } finally {
            Files.deleteIfExists(temporary);
        }
    }
}
~~~

### 5.1. Key Design Decisions to Note

- **Explicit UTF-8:** avoids relying on the OS default charset.
- **Minimal TSV format:** two columns only, no quoted tabs; this parser only fits the defined contract.
- **Input validation:** SKUs have a well-defined character set, quantities are positive, and `Math.addExact` catches overflow instead of returning wrong totals.
- **Exit codes:** convenient for shells, monitoring, and automation.
- **Resource ownership:** `BufferedReader` is closed via `try`-with-resources.
- **Writing via temp file:** reduces partial-report risks. `ATOMIC_MOVE` works only when supported by the filesystem/OS; otherwise the method fails and cleans up the temp file, **without silently falling back to a non-atomic direct write**.
- **Existing report:** the example permits overwriting the target because the caller specifies the output; real products need explicit overwrite, locking, backup, and symlink-safety contracts.
- **No loading into a `List`:** processes line by line, suitable for larger files than the demo, though real business rules still need file-size/row-count limits.

### 5.2. Security Limits of the Example

This CLI is intended for files specified by **trusted operators**. Never expose it as an HTTP API accepting arbitrary paths and writing reports under service privileges, as that introduces path traversal, arbitrary overwrite, symlink attack, and file disclosure risks.

If outputs come from untrusted input, confine paths to an allowed data directory, verify permissions, handle symlinks/races, and prevent out-of-scope overwrites.

## 6. Defining Input/Output and Test Cases

File `fixtures/valid.tsv` has two columns separated by an **actual tab character**:

~~~text
sku	quantity
book-01	2
pen-02	5
~~~

Expected output `report.txt`:

~~~text
records=2
total_units=7
~~~

File `fixtures/invalid.tsv`:

~~~text
sku	quantity
book-01	-1
~~~

Expected: exit code `2` and no new report created.

### 6.1. Basic Test Cases

| Case | Input | Expected Outcome |
|---|---|---|
| Health | `--health` | `status=UP`, exit `0` |
| Version | `--version` | App version and JDK feature |
| Standard report | Valid TSV | `records=2`, `total_units=7` |
| Bad header | Not `sku<TAB>quantity` | Exit `2` |
| Negative/non-numeric quantity | `-1`, `abc` | Exit `2` |
| Extra TSV columns | Two tabs on one line | Exit `2` |
| No data rows | Header only | Exit `2` |
| Missing source | Non-existent path | Exit `3` |
| Missing output directory | Non-existent target directory | Exit `3` |
| Input equals output | Same normalized path | Exit `2` |
| Total exceeds `long` range | Very large quantities | Exit `2` |
| Filesystem lacks atomic move | Target does not support `ATOMIC_MOVE` | Exit `3`, report not finalized |

**Note:** `--health` in the example only checks the CLI's entry point/ability to start, not whether a server system's database or external services are ready. When turning this into a live service, liveness and readiness must carry distinct semantics.

## 7. Compiling into a Modular JAR with JDK 27

The commands below illustrate Bash on Linux/macOS or Bash available on GitHub-hosted Windows runners. They assume you are at the **project root** and JDK 27 is on `PATH`.

~~~bash
java --version
javac --version

mkdir -p build/classes build/mods

javac --release 27 \
      -encoding UTF-8 \
      -Xlint:all \
      -d build/classes \
      src/module-info.java \
      src/com/example/ship/Main.java

jar --create \
    --file build/mods/com.example.ship.jar \
    --main-class com.example.ship.Main \
    -C build/classes .
~~~

`javac --release 27` requires a JDK compiler capable of Java 27 compilation and targets Java 27 source/class APIs. `--release 27` does not mean this JAR runs on Java 21 or bundles a JVM.

After creating the JAR, verify:

~~~bash
jar --describe-module \
    --file build/mods/com.example.ship.jar

java --module-path build/mods \
     --module com.example.ship/com.example.ship.Main \
     --health
~~~

Because `jar --main-class` records the module's main class, some commands can be shortened to `--module com.example.ship`; this lesson spells out `module/main-class` for clarity.

### 7.1. Do Not Hardcode a Developer Machine's `JAVA_HOME`

The pipeline must provision the required JDK and print `java --version` / `javac --version` to logs. On CI or multi-JDK developer machines, `JAVA_HOME` and `PATH` can point to different versions; verify before building to avoid mis-targeted artifacts.

### 7.2. Test Loadability Before Linking

A compiled modular JAR must run on a regular JDK before building a runtime image. On `FindException` or `NoClassDefFoundError`, diagnose the module graph and dependencies first; do not blame `jlink` when the base app itself cannot run yet.

## 8. Automating Smoke Tests Without External Test Libraries

In this integration example, black-box checks keep the project small and independent of build tools.

~~~bash
mkdir -p build/checks

java --module-path build/mods \
     --module com.example.ship/com.example.ship.Main \
     --health > build/checks/health.txt

grep -Fx 'status=UP' build/checks/health.txt

printf 'sku\tquantity\nbook-01\t2\npen-02\t5\n' \
    > build/checks/input.tsv

java --module-path build/mods \
     --module com.example.ship/com.example.ship.Main \
     --report \
     build/checks/input.tsv \
     build/checks/report.txt

grep -Fx 'records=2' build/checks/report.txt
grep -Fx 'total_units=7' build/checks/report.txt
~~~

To check error codes, the shell must **actually verify the exit status**:

~~~bash
printf 'sku\tquantity\nbad\t-1\n' \
    > build/checks/invalid.tsv

if java --module-path build/mods \
        --module com.example.ship/com.example.ship.Main \
        --report \
        build/checks/invalid.tsv \
        build/checks/invalid-report.txt; then
    echo "ERROR: invalid input unexpectedly succeeded"
    exit 1
fi

if test -e build/checks/invalid-report.txt; then
    echo "ERROR: invalid input created a report"
    exit 1
fi
~~~

The `if ...; then` check here only verifies **any nonzero exit code**. For production-quality CI, verify the **exact exit code 2**, diagnostic message, and that an existing output file remains untouched.

### 8.1. Real Testing Still Needs JUnit

Black-box smoke tests do not replace unit tests for parsing, overflow, symlink races, cancellation, or error paths. As the project grows, add **a current JUnit Jupiter release**, isolated integration tests, and boundary regression tests.

Avoid `Thread.sleep`, blind retries, or inflating timeouts to make flaky tests pass.

## 9. Inspecting the Module Graph with `jdeps`

`jdeps` analyzes dependencies from bytecode. For a modular JAR:

~~~bash
jdeps --module-path build/mods \
      --module com.example.ship \
      --list-deps
~~~

For this simple app, the main expected dependency is `java.base`. To obtain a module list for `jlink` in more complex classpath/dependency scenarios:

~~~bash
jdeps --print-module-deps \
      --module-path build/mods \
      build/mods/com.example.ship.jar
~~~

**Do not treat static analysis results as a complete guarantee of all runtime dependencies.** Reflection, `ServiceLoader`, JDBC drivers, locale data, TLS providers, agents, and dynamically loaded plugins can require modules that `jdeps` cannot see.

If the application uses dynamically discovered service providers, evaluate `jlink --bind-services` or explicitly list provider modules and **measure the image size** afterward. `--bind-services` can pull in unneeded modules, so do not enable it reflexively.

### 9.1. Inspecting Modules Inside the Runtime

After linking:

~~~bash
build/runtime/bin/java --list-modules
~~~

The module list proves the image contains those linked modules, **not** that every application branch executes cleanly. Run smoke/integration tests against the real runtime image.

## 10. Creating a Custom Runtime Image with `jlink`

From the built modular JAR:

~~~bash
jlink \
    --module-path build/mods \
    --add-modules com.example.ship \
    --launcher ship-cli=com.example.ship/com.example.ship.Main \
    --output build/runtime \
    --strip-debug \
    --no-header-files \
    --no-man-pages \
    --compress=zip-6
~~~

This command uses current `jlink` options supported in JDK 27. `--compress=zip-6` uses the modern syntax rather than the deprecated `--compress=1`/`2` values. These commands assume `build/runtime` **does not exist yet** or was properly cleaned by the pipeline beforehand; `jlink` will not arbitrarily overwrite an existing image.

### 10.1. What `jlink` Does

- Builds an image from `com.example.ship` and transitively required modules.
- Places JDK runtime components and the launcher under `build/runtime`.
- Strips debug metadata, header files, and man pages per the selected options.
- Builds an image solely for the **OS and CPU architecture of the JDK being run**; it does not cross-compile a Windows runtime on Linux.
- Does not automatically handle arbitrary data files, native libraries, licenses, configs, or service scripts.

### 10.2. Smoke Testing the New Launcher Directly

~~~bash
build/runtime/bin/ship-cli --health
build/runtime/bin/ship-cli --version

build/runtime/bin/ship-cli \
    --report build/checks/input.tsv \
    build/checks/linked-report.txt

grep -Fx 'total_units=7' build/checks/linked-report.txt
~~~

On Windows, the launcher carries a `.exe` suffix and paths can use slashes or backslashes depending on the shell. Do not declare success merely because `build/runtime/bin/java` exists; execute the **application's actual entry point**.

### 10.3. Why Not Distribute Just a JAR?

Distributing a JAR still makes sense when operations environments provide a centrally managed JDK/JRE. A custom runtime image fits when you want to:

- Avoid assuming end users installed the right Java version.
- Control the exact module set and bundled JDK build.
- Create an installation easy to copy and run.
- Reduce footprint compared to a full JDK in many cases.

In exchange, the image must be built and updated per target, including **JDK security patches**. Bundling a runtime image means the release team owns delivering runtime patches to users.

## 11. `jpackage`: Building an Application Image with a Launcher

### 11.1. App Image vs. Native Installer

`jpackage --type app-image` creates an application directory containing a launcher and runtime/payload. It is **not** a `.deb`, `.msi`, or `.dmg` installer.

The native installer formats `jpackage` supports depend on the OS:

| Build OS | Common Formats |
|---|---|
| Windows | `exe`, `msi` |
| macOS | `dmg`, `pkg` |
| Linux | `deb`, `rpm` |
| All supported OSes | `app-image` |

Oracle explicitly documents: **jpackage does not support cross-platform packaging**. Build Windows packages on Windows, macOS on macOS, and Linux on Linux. Signing, notarization, and installer metadata also depend on platform toolchains and certificates.

### 11.2. Packaging from the Linked Runtime

~~~bash
mkdir -p build/packages

jpackage \
    --type app-image \
    --name ShipCli \
    --app-version 1.0.0 \
    --module com.example.ship/com.example.ship.Main \
    --runtime-image build/runtime \
    --dest build/packages
~~~

Here, the custom runtime `build/runtime` already contains the application module, so `jpackage` can use `--module` and `--runtime-image` without re-invoking `jlink`.

**Do not mix** `--main-jar` and `--module` at the same time: one launches classpath/non-modular apps, the other modular apps. Also do not confuse `--input` (payload files) with `--runtime-image` (the linked JVM runtime).

### 11.3. Expected Launcher Path Examples

~~~text
Linux:
  build/packages/ShipCli/bin/ShipCli

Windows:
  build/packages/ShipCli/ShipCli.exe

macOS:
  build/packages/ShipCli.app/Contents/MacOS/ShipCli
~~~

This is the common layout for a `jpackage` app image; verify the actual output of your JDK/OS. If a Windows app needs a proper console attached rather than running headless/GUI, evaluate `--win-console` for the launcher as needed. A macOS CLI tool may need a distribution form other than `.app` if users expect to invoke it in a terminal.

### 11.4. Letting `jpackage` Link the Runtime Automatically

If manual control over `jlink` is unnecessary, you can simplify:

~~~bash
jpackage \
    --type app-image \
    --name ShipCli \
    --app-version 1.0.0 \
    --module-path build/mods \
    --module com.example.ship/com.example.ship.Main \
    --dest build/packages
~~~

When `--runtime-image` is omitted, `jpackage` invokes `jlink` automatically using any configured `--jlink-options`.

**Pick one approach:** either (a) build the runtime yourself and pass it to `jpackage`, or (b) let `jpackage` create the runtime. Do not redundantly generate two runtimes in a single build just to say "both tools were used."

## 12. Verifying the Complete Distribution

### 12.1. Testing Differently from a Source Build

Once `jpackage` succeeds, smoke tests must invoke the **launcher from the app image**, not `java -cp` from the build JDK.

Linux example:

~~~bash
build/packages/ShipCli/bin/ShipCli --health
build/packages/ShipCli/bin/ShipCli --version

build/packages/ShipCli/bin/ShipCli \
    --report build/checks/input.tsv \
    build/checks/packaged-report.txt

grep -Fx 'total_units=7' \
    build/checks/packaged-report.txt
~~~

Windows and macOS use their respective launchers. GUI/installer builds should also have automated checks for post-install launch, permissions, and uninstallation.

### 12.2. Testing Failure Modes Too

Test key scenarios:

- Running from a working directory other than the installation directory.
- Running when `JAVA_HOME` does not point to JDK 27 (because the app image embeds its own runtime).
- Paths containing spaces and Unicode characters.
- Missing source file, non-writable output directory.
- User lacking write access to the installation directory.
- Pre-existing output file, with overwrite allowed or disallowed per contract.
- Application terminated mid-write of the report.
- Machine having two versions installed side by side, needing rollback.
- JDK/OS security policies, Gatekeeper/SmartScreen/signatures when distributing installers.

A single `--health` smoke test is a starting point, not sufficient to assert the whole package is production-ready.

## 13. CI Pipeline: Separating Verification and Packaging

### 13.1. Minimum Quality Gates

A reliable CI workflow should:

1. Check out source from a specific commit.
2. Install **JDK 27** from the chosen distribution and log its version.
3. Compile with appropriate warnings enabled.
4. Package the modular JAR.
5. Run valid-input and invalid-input tests.
6. Link the runtime image and run launcher tests.
7. Package the app image per host OS.
8. Smoke-test the packaged launcher.
9. Archive artifacts and record metadata/version/checksums.
10. Run publish/release steps only on protected branches/tags with proper approvals.

CI **does not equal CD**. Build artifacts from pull requests must never be automatically published to end users. Release permissions must be isolated from test execution of untrusted contributions.

### 13.2. Example GitHub Actions Workflow

Current GitHub documentation supports `actions/checkout@v7`, `actions/setup-java@v6`, and `actions/upload-artifact@v7` on compatible hosted runners. In enterprise environments, **pin immutable commit SHAs** per security policy rather than relying solely on floating major tags. The sample workflow below only builds and packages; it **does not publish releases**.

Save as `.github/workflows/ci.yml`:

~~~yaml
name: Java 27 build and package

on:
  push:
  pull_request:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7

      - uses: actions/setup-java@v6
        with:
          distribution: temurin
          java-version: '27'

      - name: Compile, package JAR and smoke tests
        shell: bash
        run: |
          set -euo pipefail
          java --version
          mkdir -p build/classes build/mods build/checks

          javac --release 27 -encoding UTF-8 -Xlint:all \
            -d build/classes \
            src/module-info.java \
            src/com/example/ship/Main.java

          jar --create \
            --file build/mods/com.example.ship.jar \
            --main-class com.example.ship.Main \
            -C build/classes .

          java --module-path build/mods \
            -m com.example.ship/com.example.ship.Main \
            --health | grep -Fx 'status=UP'

          printf 'sku\tquantity\nbook-01\t2\npen-02\t5\n' \
            > build/checks/input.tsv

          java --module-path build/mods \
            -m com.example.ship/com.example.ship.Main \
            --report \
            build/checks/input.tsv \
            build/checks/report.txt

          grep -Fx 'records=2' build/checks/report.txt
          grep -Fx 'total_units=7' build/checks/report.txt

          printf 'sku\tquantity\nbad\t-1\n' \
            > build/checks/invalid.tsv

          if java --module-path build/mods \
              -m com.example.ship/com.example.ship.Main \
              --report \
              build/checks/invalid.tsv \
              build/checks/invalid-report.txt; then
            echo "Expected invalid input failure"
            exit 1
          fi

          test ! -e build/checks/invalid-report.txt

  package:
    needs: verify
    strategy:
      fail-fast: false
      matrix:
        os: [ubuntu-latest, windows-latest, macos-latest]
    runs-on: ${{ matrix.os }}

    steps:
      - uses: actions/checkout@v7

      - uses: actions/setup-java@v6
        with:
          distribution: temurin
          java-version: '27'

      - name: Compile, link and package
        shell: bash
        run: |
          set -euo pipefail
          java --version
          mkdir -p build/classes build/mods build/packages build/dist

          javac --release 27 -encoding UTF-8 \
            -d build/classes \
            src/module-info.java \
            src/com/example/ship/Main.java

          jar --create \
            --file build/mods/com.example.ship.jar \
            --main-class com.example.ship.Main \
            -C build/classes .

          jlink \
            --module-path build/mods \
            --add-modules com.example.ship \
            --launcher ship-cli=com.example.ship/com.example.ship.Main \
            --output build/runtime \
            --strip-debug --no-header-files --no-man-pages \
            --compress=zip-6

          if [[ "$RUNNER_OS" == "Windows" ]]; then
            build/runtime/bin/ship-cli.exe --health |
              grep -Fx 'status=UP'
          else
            build/runtime/bin/ship-cli --health |
              grep -Fx 'status=UP'
          fi

          jpackage \
            --type app-image \
            --name ShipCli \
            --app-version 1.0.0 \
            --module com.example.ship/com.example.ship.Main \
            --runtime-image build/runtime \
            --dest build/packages

          case "$RUNNER_OS" in
            Windows)
              build/packages/ShipCli/ShipCli.exe --health |
                grep -Fx 'status=UP'
              pwsh -NoProfile -Command \
                "Compress-Archive -Path 'build/packages/ShipCli' -DestinationPath 'build/dist/ShipCli-windows.zip'"
              ;;
            macOS)
              build/packages/ShipCli.app/Contents/MacOS/ShipCli --health |
                grep -Fx 'status=UP'
              tar -czf build/dist/ShipCli-macos.tar.gz \
                -C build/packages ShipCli.app
              ;;
            Linux)
              build/packages/ShipCli/bin/ShipCli --health |
                grep -Fx 'status=UP'
              tar -czf build/dist/ShipCli-linux.tar.gz \
                -C build/packages ShipCli
              ;;
          esac

      - name: Upload packaged image
        uses: actions/upload-artifact@v7
        with:
          name: shipcli-${{ matrix.os }}
          path: build/dist/
          if-no-files-found: error
~~~

### 13.3. Limitations and Conditions of the Sample Workflow

- The workflow requires a **published JDK 27 distribution** for the runner's OS/architecture; if unavailable for a target, the job should fail clearly so the build team selects a supported distribution.
- Hosted runners require a runner version compatible with current Node.js actions, especially on self-hosted runners.
- `shell: bash` on Windows-hosted runners uses Git for Windows Bash, not PowerShell by default.
- The `jpackage` app image on macOS has a `.app` layout; end-user installers may require separate signing/notarization.
- `Compress-Archive` is a PowerShell cmdlet on Windows runners; Unix-like tarballs preserve launcher executable bits better than raw folder uploads.
- The app image has not been tested **post-installer execution** and is unsigned. Do not treat this pipeline's output as "ready for public distribution" if installers, code signing, or SBOMs are required.
- The sample CI recompiles on each OS to produce native artifacts; while Java bytecode is generally cross-platform, runtime images and native launchers are **not**.
- Rebuilding JARs on separate hosts can vary in metadata/timestamps. **Reproducible builds** require explicit controls on timestamps, input ordering, and toolchain pinning.

## 14. Why Must CI Package Separately on Each Operating System?

### 14.1. Never Use Linux `jpackage` to Build a Windows MSI

`jpackage` produces native host packages; cross-platform output is unsupported. `jlink` likewise creates runtime images matching the OS/architecture of the JDK executing it.

~~~mermaid
flowchart TD
    S[Source + pinned JDK requirements] --> L[Linux job]
    S --> W[Windows job]
    S --> M[macOS job]
    L --> LA[Linux runtime + app image]
    W --> WA[Windows runtime + app image]
    M --> MA[macOS runtime + .app]
~~~

If `linux-aarch64` must be supported alongside `linux-x86_64`, add runners/build environments for that architecture. **Do not label artifacts by OS alone** when the product supports multiple architectures.

### 14.2. When Is a Single Build Target Enough?

If a product deploys solely on Linux x86_64 inside a standardized container, a Windows/macOS matrix adds unnecessary cost. Choose the matrix based on your **supported platforms contract**, not the longest possible list of OSes.

Conversely, a desktop app shipped to users across multiple OSes must test packaging, permissions, UX, and install/uninstall on each platform.

## 15. Building Installers for Target Operating Systems

### 15.1. Standalone Examples Alongside `app-image`

On **Windows** with the required toolchain installed:

~~~bash
jpackage --type msi \
    --name ShipCli \
    --app-version 1.0.0 \
    --module-path build/mods \
    --module com.example.ship/com.example.ship.Main \
    --dest build/installers
~~~

On **macOS**:

~~~bash
jpackage --type dmg \
    --name ShipCli \
    --app-version 1.0.0 \
    --module-path build/mods \
    --module com.example.ship/com.example.ship.Main \
    --dest build/installers
~~~

On **Linux** with the matching `deb` tooling installed:

~~~bash
jpackage --type deb \
    --name ShipCli \
    --app-version 1.0.0 \
    --module-path build/mods \
    --module com.example.ship/com.example.ship.Main \
    --dest build/installers
~~~

The examples above let `jpackage` **link the runtime itself**. To build an installer from a pre-linked and smoke-tested runtime, pass `--runtime-image build/runtime`, `--module ...`, and appropriate installer options per target OS documentation.

Do not run a Windows MSI command on Linux and claim the tool is "incompatible with Java 27": the constraint is the host OS and native packaging prerequisites.

### 15.2. Signing and Notarization Are Separate Steps

Widely distributed macOS apps typically require code signing and notarization per Apple policies. Windows installers may require signing to establish trust and reduce SmartScreen warnings; Linux package repositories rely on repository signing and metadata verification.

**Never place private signing keys in source code or pull-request artifacts.** Release CI should use secret stores, protected environments, least privilege, and approvals. Never run signing steps with access to secrets on untrusted fork PRs.

## 16. Packaging Configuration, Data, and Native Dependencies

### 16.1. Separating Immutable App from Mutable Data

An installation should enforce a clear boundary:

~~~text
Application image (immutable per release):
  runtime/
  launcher/
  application modules/
  static resources/

Operator-owned data (never overwritten on upgrade):
  config/
  input/
  output/
  logs/
  state/
~~~

The sample app takes input/output paths as arguments and never writes data into the runtime directory. This supports clean upgrades and rollbacks because the app image can be replaced without touching business data.

### 16.2. How Should Configuration Be Supplied?

The application can accept:

- CLI arguments per invocation.
- Environment variables for paths and non-sensitive feature switches.
- Config files owned by operators outside the app image.
- A secret manager for tokens/passwords, never storing secrets in JARs or runtime images.

Avoid dumping full environments or command lines that might contain secrets into logs. If required configuration is missing, fail fast with a message that **does not leak sensitive values**.

### 16.3. Native Libraries

If an application uses JNI/FFM, bundle binaries matching the OS/CPU/ABI and grant native access per runtime policies when using restricted operations. `jlink` does not turn `.so` into `.dll` or resolve OS loader dependencies automatically.

Distributions must verify native dependency integrity, licenses, and file permissions. Pure-Java apps like ShipCli avoid part of this complexity.

## 17. Release Metadata, Checksums, and Artifact Provenance

### 17.1. Minimum Information for a Release

A metadata record should capture:

~~~yaml
application: ShipCli
version: 1.0.0
javaFeature: 27
jdkVendor: "<distribution-name>"
jdkBuild: "<exact java --version output>"
os: "<linux|windows|macos>"
architecture: "<x86_64|aarch64|...>"
sourceCommit: "<git-sha>"
sourceTag: "<tag>"
artifactName: "<release-archive-filename>"
sha256: "<actual-calculated-hash>"
buildTimestampUtc: "<ISO-8601 timestamp>"
buildWorkflowRun: "<CI-run-id>"
~~~

This is a **proposed schema** for release metadata; placeholders should only be filled with actual values from the pipeline. Do not add extra fields to the Knowledge YAML assigned by Prime: this illustrative metadata belongs to a dedicated release system.

### 17.2. Checksums Do Not Equal Digital Signatures

- **SHA-256 hash**: detects whether an artifact has been altered compared to a known value.
- **Digital signature**: helps verify the artifact/metadata was issued by a trusted party (provided keys and chains of trust are protected).
- **Artifact attestation / provenance**: documents which source and workflow produced the artifact.
- **SBOM**: inventories dependency components to track licenses and vulnerabilities.

If an attacker can tamper with both the artifact and the `SHA256SUMS` file on an unprotected channel, a checksum alone cannot prevent tampering. Verify checksums over a trusted channel or verify signatures.

### 17.3. Computing Hashes by OS

Linux example:

~~~bash
sha256sum build/dist/ShipCli-linux.tar.gz
~~~

macOS:

~~~bash
shasum -a 256 build/dist/ShipCli-macos.tar.gz
~~~

Windows PowerShell:

~~~powershell
Get-FileHash build/dist/ShipCli-windows.zip -Algorithm SHA256
~~~

Never write a dummy hash string into a runbook and tell users to trust it. Real releases must record hashes computed by the pipeline for the **exact uploaded artifact** after archiving completes.

## 18. Writing Operational Documentation (`RUNBOOK.md`)

A distribution can pass CI cleanly yet remain hard to operate without instructions. A runbook should be easy to read during an incident, with **copy/pasteable commands once placeholders are filled** and OS-specific instructions.

### 18.1. Sample Runbook: Release Details

~~~markdown
# ShipCli — Runbook

## Version and Platform
- Application: ShipCli 1.0.0
- Java: Bundled runtime image from JDK 27
- OS/architecture: use the artifact matching the target host
- Input: UTF-8 TSV, header sku<TAB>quantity
- Output: UTF-8 TXT, two lines: records and total_units
- Data directory: operator-chosen directory outside the app image

## Prerequisites Before Installing
1. Verify host OS and architecture.
2. Verify archive checksum/signature against trusted release metadata.
3. Ensure execute permission on the launcher and read/write permissions on the data directory.
4. Place the app image where the application does not routinely overwrite it.

## Verification Run
- Linux: ./ShipCli/bin/ShipCli --health
- Windows: .\ShipCli\ShipCli.exe --health
- macOS: ./ShipCli.app/Contents/MacOS/ShipCli --health

Expected output: status=UP and exit code 0.
~~~

### 18.2. Sample Runbook: Generating a Report

~~~markdown
## Generating a Report
1. Prepare input.tsv at a readable path.
2. Pre-create the output directory (e.g., data/out/).
3. Run the OS-specific launcher with:
   --report <path-to-input.tsv> <path-to-output.txt>
4. Verify exit code, output file, and total units.

Exit codes:
- 0: success
- 2: invalid arguments or data
- 3: I/O error

Do not run the CLI with administrator privileges merely to write into the install directory.
Check data directory permissions first.
~~~

### 18.3. Sample Runbook: Updates and Rollbacks

~~~markdown
## Update
1. Download the new distribution from the official channel.
2. Verify signature/hash and platform.
3. Run smoke tests in staging.
4. Keep the previous release available for rollback.
5. Drain/stop in-flight work before swapping the launcher/image.
6. Install the new release into a separate versioned directory.
7. Verify --version, --health, and a sample report against a fixture.
8. Switch the alias/symlink or operational path to the new version.
9. Monitor error codes/logs/metrics for the defined observation window.

## Rollback
1. Stop accepting new work and drain active tasks safely.
2. Repoint the alias/path back to the still-supported previous version.
3. Verify app version and run smoke tests.
4. Verify data/output formats remain compatible.
5. Record the incident and open a root-cause investigation.
~~~

Never assume an application rollback automatically **rolls back data**. If a new release introduced schema changes or incompatible output formats, the rollback plan must address backward compatibility and data migration/recovery separately.

## 19. Startup, Shutdown, and Exit Code Procedures

### 19.1. Process Ownership

For a batch CLI, the runbook must define:

- Which user or scheduler owns the process.
- Where input arrives from and where output is stored.
- When a run is considered successful.
- Whether retries are safe/idempotent.
- How in-flight writes should be handled on SIGTERM or stop requests.

In ShipCli, writing output via a temp file and atomic move prevents some truncated-output cases, though it does not guarantee **end-to-end exactly-once processing**. Retrying a scheduled job multiple times may still overwrite the output file under the current contract.

### 19.2. Do Not Mistake a Trivial Health Check for Dependency Readiness

`--health` in ShipCli means "the entry point works." For services with databases, queues, or external APIs, distinguish:

- **Liveness:** whether the process should be restarted.
- **Readiness:** whether the process can accept new traffic.
- **Startup probe:** allows startup time without premature restart loops.
- **Business smoke:** whether a real or synthetic transaction can complete.

An API returning HTTP 200 on `/health` does not prove every dependency is ready or all features work.

## 20. Observability and Diagnostics When a Distribution Fails

### 20.1. Minimum Incident Information Set

An incident report can include:

~~~text
Application version:
Artifact checksum:
JDK vendor / exact runtime build:
OS / architecture:
Command + arguments (redact secrets):
Exit code:
Start timestamp UTC:
Last successful run:
Input schema version:
Error messages and stack traces:
Available disk space:
File permissions:
Relevant logs:
Rollback attempted?:
~~~

Never record passwords, tokens, PII, or unnecessary internal data in issue trackers.

### 20.2. JDK Runtime Image Diagnostic Tools

When an image is built with `jlink`, developer tools like `jcmd`, `jfr`, or `jstack` **may be omitted from the image** depending on selected modules/flags. Do not tell operators to run `jcmd` inside a minimal image assuming it is present.

Operators can use a separate JDK 27 on a diagnostic host where attaching is possible, or intentionally bundle required diagnostic tools into the image. In container environments, process attach restrictions and permissions may still block diagnostics.

### 20.3. Structured Logging Over Sprawling Stack Traces

The ShipCli demo uses stdout/stderr. In real applications:

- Log events with UTC timestamps, severity levels, error codes, and correlation/run IDs.
- Distinguish user errors (bad arguments) from system errors (disk full, permissions).
- Restrict sensitive data in logs.
- Define log aggregation destinations and retention periods.
- Avoid log spam inside loops processing millions of rows.

For file-open failures, printing only "I/O failure" is rarely enough; logs can include a policy-redacted path and exception cause on operator diagnostic channels.

## 21. Runtime Patch Management and the Java 27 Lifecycle

### 21.1. Runtime Images Must Be Rebuilt When Updating the JDK

When bundling the runtime with the app, updating `JAVA_HOME` on a user machine is not enough. An old runtime image still contains binaries and libraries from the old JDK build.

Process when a security patch arrives:

1. Update the JDK vendor/build used in CI.
2. Rebuild the modular JAR if appropriate and generate a new runtime image.
3. Rebuild app images/installers for each target.
4. Run smoke, regression, and security tests.
5. Generate fresh checksums/metadata and release per policy.
6. Verify users or operations systems received the updated image.

### 21.2. Java 27 Is Not an LTS

When selecting Java 27 for production, plan ahead for upgrading to the next feature release or matching support policies. Do not lock a JDK 27 runtime image into a package assuming it will receive long-term patches like an LTS release.

Every release should specify the **exact JDK build** and next patch-review date. This is especially important because the application embeds TLS/crypto/runtime libraries shipped with the JDK.

## 22. Reproducible Builds and Supply-Chain Security

### 22.1. Factors That Make Artifacts Differ Across Two Builds

Even with identical source, JAR/runtime image bytes can differ due to:

- Timestamps and entry metadata inside ZIP/JAR files.
- Resource and dependency ordering.
- Compiler flags and JDK vendor/build.
- OS/architecture of the runtime image.
- Native packaging metadata and generated installer IDs.
- Downloaded inputs and unpinned actions/tools.

Thus, **a differing hash does not automatically prove source tampering**. Achieving reproducible builds requires controlling inputs and metadata per your build tool.

### 22.2. Pinning Dependencies and CI Permissions

- Pin library versions and lock/checksum dependencies.
- On GitHub Actions, pin commit SHAs where policy requires to prevent tag drift.
- Use `permissions: contents: read` for ordinary build/test jobs.
- Isolate release/publish permissions from PR builds.
- Never publish artifacts from fork PRs using write-scoped tokens.
- Ensure self-hosted runners do not share workspaces/secrets between trusted and untrusted code.
- Evaluate SBOMs, provenance/attestation, and signatures per deployment policy.

### 22.3. Application Privileges on Target Machines

Never run the application as root/Administrator unless required. Place data in a separate data directory, restrict write access to the app image, protect binary directories, and prevent attackers from swapping executables/libraries before loading.

## 23. Staged Release Design

### 23.1. Build and Upload Only

Initially, run CI for every pull request and branch while **producing only test artifacts**. Do not sign or publish to public package repositories.

### 23.2. Release Candidate

When tagging a release candidate:

- Build from a fixed commit/tag.
- Verify the exact JDK vendor/version.
- Run integration tests per target OS.
- Compute hashes and distribute test builds to a staging/pilot group.
- Record version, changelog, and known issues.

### 23.3. Official Release

Release only after organizational approvals/quality gates pass. Publish the exact tested artifact—never silently rebuild with a different toolchain right before publishing without retesting.

### 23.4. Post-Release

Monitor error rates, startup failures, reports, installer failures, and client update adoption. When faults arise, execute the rollback procedure and keep prior artifacts available within security policy limits.

## 24. Extension Exercises Beyond the Simple CLI

To evolve the exercise from a demo into an integrated product:

1. **JUnit tests:** extract parser/formatter into standalone classes, adding parameterized tests, property-based inputs, and file-size bounds.
2. **Configuration:** schema-validated config files, with secrets pulled from a secret manager.
3. **Observability:** structured logging, metrics, and correlation IDs.
4. **Persistence:** use a JDBC DataSource with explicit transaction ownership if a DB is added, avoiding holding connections open across long loops.
5. **REST API:** if HTTP is needed, adopt a modern server framework with properly packaged module graphs/dependencies.
6. **Scheduling:** invoke via an OS scheduler/service manager instead of writing an infinite loop inside the CLI.
7. **Delivery:** build native installers and sign them per platform.
8. **SBOM:** generate a component inventory and scan for CVEs in CI.
9. **Upgrade:** migrate data and configs via versioned migrations with rollback rules.
10. **Multi-architecture:** add ARM64 runners/build targets and audit native dependencies.
11. **Performance:** measure startup/memory/CPU of custom images vs. full JDKs; do not assume a smaller image is always faster.
12. **Reliability:** add fault-injection tests for disk-full, permission errors, unavailable dependencies, and termination signals.

## 25. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Shipping only a JAR and expecting users to find a JDK | Version mismatches and support burden | Document runtime requirements or bundle an image |
| Treating `jlink` as a native compiler | Misunderstands output format | `jlink` produces a custom Java runtime |
| Thinking Linux `jpackage` builds Windows installers | No cross-platform support | Use a per-OS build matrix |
| Relying on unlinkable automatic modules | `jlink` fails on module graph | Audit explicit modules / packaging strategy |
| Running smoke tests only with `java -cp` | Misses launcher/image bugs | Test `build/runtime/bin/...` and the app image |
| Assuming `app-image` equals a signed installer | Missing install flow/signature/notarization | Build installers and verify signing separately |
| Storing mutable data inside the app image | Upgrades overwrite or wipe data | Separate data/config/logs from installation |
| Embedding secrets in JARs/static release configs | Leaked secrets hard to revoke | Use a secret manager and least privilege |
| Treating `jdeps` output as full runtime module proof | Misses reflection/service providers | Run integration tests and controlled `jlink --bind-services` |
| Not pinning the JDK build | Artifact/behavior drift | Record exact vendor/build and verify on release |
| Uploading raw executable folders without mode bits | Linux/macOS launchers lose execute bit | Use permission-preserving tar/packages or installers |
| Checking only that an archive file exists | Artifact may fail to execute | Test the launcher and verify hashes/checksums |
| Using checksums from non-final files | Hash mismatch | Hash **after** building the final archive |
| Using floating CI action tags without risk review | Supply-chain drift | Pin immutable SHAs per security policy |
| Exposing CI secrets on untrusted PRs | Credential leak | Separate release pipelines, least privilege |
| Building a runtime image once and never updating | Misses JDK security patches | Rebuild whenever the JDK updates |
| Testing only Linux while claiming 3-OS support | Packages fail on other platforms | Match smoke/integration matrix to contract |
| Lacking a rollback runbook | Slow recovery on bad releases | Versioned installs, clear rollback steps |
| Relying on demo `--health` for DB readiness | False healthy reports | Design separate liveness/readiness/business checks |
| Treating the demo TSV parser as full CSV | Breaks on quoted fields/Unicode | Use a business-appropriate parser and schema |
| Not restricting file/output permissions | Risk of unintended overwrites | Allowlist directories, enforce OS permissions |
| Claiming Maven/Gradle/JUnit already ran | Inaccurate test reporting | Distinguish sample commands, real tests, and downstream QA |

## 26. Pre-Release Handoff Checklist

- [ ] Are module descriptor, main class, and app version consistent?
- [ ] Is the JDK 27 vendor/build recorded rather than picked arbitrarily?
- [ ] Built into a modular JAR with valid `jar --describe-module` output?
- [ ] Does `jdeps` show no unexpected dependencies and a complete module graph?
- [ ] Do valid/invalid/exit-code tests all pass?
- [ ] Was the `jlink` runtime built for the exact target OS/CPU?
- [ ] Did the runtime launcher pass smoke tests?
- [ ] Was the `jpackage` app image built on the right host?
- [ ] Was the launcher **inside the app image** executed?
- [ ] Does the artifact preserve required permissions across archive/upload/download?
- [ ] Was the hash computed on the **final artifact** and published on a trusted channel?
- [ ] Are source commit, version, JDK build, and CI run ID in release metadata?
- [ ] Are signing/notarization/attestation configured per target?
- [ ] Are third-party dependency licenses/SBOM/CVE checks complete?
- [ ] Are passwords/tokens/secrets absent from images and logs?
- [ ] Are configs and data located outside the installation directory?
- [ ] Does the runbook cover install, run, status, logs, errors, backup, update, and rollback?
- [ ] Does production avoid `root`/Admin unless strictly needed?
- [ ] Is there a plan to patch the runtime image when JDK security updates ship?
- [ ] Are release approval and rollback ownership clearly assigned?
- [ ] Were real post-install tests executed on supported platforms?
- [ ] Are startup/footprint claims backed by measurements rather than assumptions?

## 27. Self-Check Questions

1. How do a modular JAR, custom runtime image, and app image differ?
2. Why does `jlink` not produce a JVM-free native executable?
3. How does `module-info.java` help application distribution?
4. Why can an automatic module be unsuitable when linking with `jlink`?
5. Does `jdeps --print-module-deps` guarantee every runtime dependency is packaged?
6. What does `--launcher ship-cli=com.example.ship/com.example.ship.Main` generate?
7. When should you pass `jpackage --runtime-image` instead of letting `jpackage` invoke `jlink`?
8. How does `jpackage --type app-image` differ from `--type msi` or `--type dmg`?
9. Why is an OS/architecture matrix needed instead of copying one runtime image across OSes?
10. Why must CI run the packaged launcher rather than only `java --module-path`?
11. What does the demo CLI's `--health` verify, and what does it **not** verify?
12. Is `ATOMIC_MOVE` guaranteed to work on every filesystem?
13. If the output directory lacks write permission, which exit code is defined?
14. Why should config/data/logs be separated from the app image?
15. Why can uploading raw folders in CI strip executable mode bits?
16. Why does a SHA-256 checksum not replace a digital signature?
17. What details must release metadata capture for reproducibility and rollback?
18. Is Java 27 an LTS or a feature release? How does that affect the upgrade schedule?
19. Why must the runtime image be rebuilt when a JDK security patch is released?
20. How does CI differ from CD? Why should PR workflows lack release-signing permissions?
21. If an app uses reflection or ServiceLoader, why might `jdeps` miss modules?
22. Can you release a Linux installer built from a Windows runner using `jpackage`?
23. When moving from pure Java to JNI/FFM, what extra checks are required?
24. What details does an incident-response runbook require?
25. When rolling back an app, why can you not assume data/schemas roll back automatically?
26. Which real metrics prove a custom runtime image provides benefits?

## 28. Official and Current References

- [Java SE 27 — jlink Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jlink.html): `--module-path`, `--add-modules`, `--launcher`, `--compress=zip-6`, `--bind-services`, and custom runtime images.
- [Java SE 27 — jpackage Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jpackage.html): app image, host-specific installers, `--runtime-image`, `--module`, `--module-path`, and launcher options.
- [Java SE 27 — jdeps Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeps.html): `--list-deps`, `--print-module-deps`, and dependency analysis.
- [Java SE 27 — javac Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html): `--release`, `-encoding`, and compiler diagnostics.
- [Java SE 27 — jar Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jar.html): modular JARs, `--main-class`, and `--describe-module`.
- [Java SE 27 — java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): `--module-path`, `--module`, runtime options, and module resolution.
- [Java SE 27 API — Module](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Module.html): runtime module identity and JPMS.
- [Java SE 27 API — Files](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/Files.html): UTF-8 I/O, temporary files, atomic moves, and filesystem exceptions.
- [Java SE 27 API — Path](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/Path.html): filesystem paths and normalization.
- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html): release milestones, updates, and LTS vs. feature release distinctions.
- [GitHub — actions/setup-java](https://github.com/actions/setup-java): JDK distribution/version setup in CI; e.g., `actions/setup-java@v6`.
- [GitHub — actions/checkout](https://github.com/actions/checkout): checking out source into workflows.
- [GitHub — actions/upload-artifact](https://github.com/actions/upload-artifact): archiving build outputs; e.g., `actions/upload-artifact@v7`.
- [GitHub Docs — Workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax): matrix, runners, permissions, shells, and workflow conditions.
- [GitHub Docs — Artifact attestations](https://docs.github.com/en/actions/how-tos/secure-your-work/security-harden-deployments/use-artifact-attestations): provenance for pipeline-built artifacts.
- [OpenSSF — SLSA](https://slsa.dev/): framework for evaluating build-process integrity and provenance.

**Knowledge-authoring step boundary:** the example in this article provides a design and command set for learners to implement in a practice project. No actual code files, CI workflows, or installers were created outside the two assigned Knowledge article paths; building, running tests, verifying installers, and the subsequent specialist QA pass belong to later stages of the module workflow.
