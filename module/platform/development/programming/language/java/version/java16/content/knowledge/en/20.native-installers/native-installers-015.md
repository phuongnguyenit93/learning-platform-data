# OS and Architecture Build Matrix for CI Pipelines

> **Module:** `JAVA_VERSION_JAVA16` · **Chapter:** Native Installers. `jpackage` became a production-ready packaging tool in Java 16, creating self-contained application images and native installers for Windows, macOS, and Linux. When releasing for multiple operating systems or CPU architectures, pipelines must build packages on the matching target environment. This lesson guides designing a build matrix by OS/architecture pair, separating application builds from packaging, selecting runners and toolchains, naming artifacts consistently, running smoke tests, and managing code signing in modern CI.

## Objectives

After this lesson, you will be able to:

- Explain why native installers must be built on the target platform.
- Distinguish OS, architecture, JDK distribution, and package format in a build matrix.
- Choose appropriate runners for Windows, macOS, Linux, x64, and ARM64.
- Use matrix `include` to build only supported combinations.
- Separate shared build/test jobs from platform-specific packaging jobs.
- Use `jpackage` to create application images and native installers.
- Verify that the bundled runtime matches the target architecture.
- Name artifacts, store checksums, and verify packages after creation.
- Securely organize signing, notarization, and release credentials.

## 1. Why Is a Build Matrix Needed?

Java applications can run across operating systems thanks to the JVM, yet native installers are bound to specific platforms. Windows users expect MSI or EXE; macOS users may receive DMG or PKG; Linux users typically receive DEB or RPM.

`jpackage` takes a Java application and a runtime image to build a self-contained application image, which can then produce an OS-native package. The tool invokes `jlink` to create a runtime if you do not supply an existing runtime image. `jpackage` was standardized as a production-ready tool in Java 16 via JEP 392. [JEP 392 — Packaging Tool](https://openjdk.org/jeps/392)

A build matrix describes multiple CI configurations to run. Each configuration typically specifies:

- **OS:** Windows, macOS, or Linux.
- **Architecture:** x64 or ARM64.
- **Runner:** job execution machine with matching OS and CPU.
- **JDK:** distribution, version, and architecture of the JDK used for building/packaging.
- **Package format:** MSI, EXE, DMG, PKG, DEB, or RPM.
- **Toolchain:** system tools required for the package format.
- **Artifact identity:** filenames or artifacts accurately reflecting the target.

Do not mechanically generate a full Cartesian product of combinations. A runner might not exist for a given combination, a JDK vendor might not provide builds for that architecture, or a package format might require tools available only on certain operating systems. The matrix should explicitly list genuinely supported targets.

## 2. jpackage and the Build-on-Target-Platform Principle

The `jpackage` documentation specifies that each package format must be built on the platform where that package runs; the tool does not support cross-platform packaging. To release for multiple platforms, `jpackage` must run on each corresponding platform. [Packaging Overview — Java SE 26](https://docs.oracle.com/en/java/javase/26/jpackage/packaging-overview.html) · [The jpackage Command — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jpackage.html)

| Target | Common Package Formats | Packaging Environment |
|---|---|---|
| Windows x64 | `msi`, `exe` | Windows x64 |
| macOS Intel x64 | `dmg`, `pkg` | macOS Intel |
| macOS Apple Silicon ARM64 | `dmg`, `pkg` | macOS ARM64 |
| Linux x64 | `deb`, `rpm` | Linux x64 |
| Linux ARM64 | `deb`, `rpm` | Linux ARM64 |

For the bundled runtime, use a JDK and toolchain matching the target architecture. This ensures the runtime image, native launcher, and package are built and smoke-tested on the same architecture. Cross-compiling or producing runtimes for another architecture is a separate toolchain problem; never assume renaming an artifact or setting `arch=arm64` on an x64 runner yields an ARM64 package.

### 2.1. Distinguishing JAR Building from Native Packaging

A pipeline typically has two types of work:

1. **Application build:** compile, test, and produce JAR/module artifacts. This can run once on a shared build runner if outputs are OS/architecture-independent.
2. **Native packaging:** take the application artifact, run `jpackage` on a matching runner, and build the runtime and installer for that specific target.

If the application includes native libraries, JNI, JavaFX native components, or OS/architecture-specific binary dependencies, the initial build step may also require a matrix. In that case, packaging inputs must contain the right native dependencies for each target.

Do not put everything into a single Linux job expecting it to produce MSI, DMG, and DEB. Building a JAR on Linux can be shared; native packaging requires target runners.

## 3. Selecting Runners and Architectures

A runner is the machine executing a CI job. In GitHub Actions, `runs-on` picks the runner label. GitHub maintains runner images across multiple OSes and architectures; label lists evolve over time, so consult runner documentation before locking down a matrix. [GitHub-hosted runners reference](https://docs.github.com/en/actions/reference/runners/github-hosted-runners)

Examples of hosted runner labels documented by GitHub at the time of writing:

| Platform | Architecture | Example Runner Label |
|---|---|---|
| Ubuntu 24.04 | x64 | `ubuntu-24.04` |
| Ubuntu 24.04 | ARM64 | `ubuntu-24.04-arm` |
| Windows Server 2025 | x64 | `windows-2025` |
| Windows 11 ARM | ARM64 | `windows-11-arm` |
| macOS 15 | Intel x64 | `macos-15-intel` |
| macOS 15 | Apple Silicon ARM64 | `macos-15` |

Labels and preview/availability status depend on repository type, region, and service policies. Windows ARM runners in particular may carry preview status or specific provisioning terms. Only add a target to a release matrix after verifying runner availability, JDK distribution, native dependency architecture, and package installation.

### 3.1. Using Self-Hosted Runners When Hosted Runners Fall Short

Self-hosted runners can be used when needing:

- A specific Linux distribution to build RPMs.
- A CPU architecture lacking suitable hosted runners.
- Internally managed signing toolchains or hardware devices.
- Integration test environments tied to internal systems.

Assign meaningful labels to runners, such as `linux`, `x64`, `rpm`, `release`. In workflows, require all needed labels so jobs run exclusively on the right runner type. Never use an arbitrary shared self-hosted runner for release packaging if untrusted pull request jobs can execute on it.

### 3.2. Verifying the Actual Architecture

Do not rely solely on matrix names. Inside jobs, log the running OS, architecture, and JDK:

```bash
uname -s
uname -m
java -version
jpackage --version
```

On Windows, use PowerShell to inspect the environment:

```powershell
$env:PROCESSOR_ARCHITECTURE
java -version
jpackage --version
```

Save this information in build logs or artifact metadata. When a failure occurs only on ARM64, runner/JDK telemetry helps distinguish application bugs from packaging toolchain issues.

## 4. Selecting Package Formats and Toolchains by OS

`jpackage` supports the following native package types:

| OS | `--type` | Toolchain Notes |
|---|---|---|
| Windows | `msi`, `exe` | Requires WiX Toolset as specified by the active JDK |
| macOS | `dmg`, `pkg` | Xcode command line tools needed for operations like signing or DMG customization |
| Linux | `deb` | On Ubuntu, requires `fakeroot` per packaging docs |
| Linux | `rpm` | Requires RPM build tools such as `rpm-build`; pick a runner/distribution with suitable toolchain |

Verify supported formats and prerequisites for the chosen JDK. Oracle documentation details Windows WiX, Linux `fakeroot`/`rpm-build`, and Xcode command line tools for relevant macOS operations. [Packaging Overview — Java SE 26](https://docs.oracle.com/en/java/javase/26/jpackage/packaging-overview.html)

### 4.1. Linux: DEB and RPM Do Not Have to Share One Runner

An Ubuntu runner is a natural choice for creating DEBs. For RPMs, pick a Linux runner with proper RPM tools—usually a runner based on RHEL/Fedora-family distributions or a self-hosted image preinstalled with `rpm-build`.

A workflow can use the same matrix job for two distinct Linux targets:

- Linux x64 + Ubuntu runner + `deb`.
- Linux x64 + dedicated RPM runner + `rpm`.

If supporting multiple distributions, test the installer on target distributions and supported versions. A DEB file that builds cleanly does not prove it installs on every Debian-based distribution.

### 4.2. Windows: Preparing WiX

To produce `msi` or `exe`, the runner must have a WiX Toolset compatible with the active JDK's `jpackage`, and required executables must be on `PATH`. If a job reports WiX is missing, inspect the toolchain before changing the `jpackage` command.

Do not blindly install the latest toolchain in every release job. Pin tested versions and record them in workflow images or provisioning scripts so builds stay reproducible.

### 4.3. macOS: Building, Signing, and Notarization

You can create application images or packages on macOS runners. When releasing to external users, distribution workflows usually also require code signing, package signing, and notarization depending on distribution channel/macOS security policy.

Signing requires certificates, private keys, and credentials. Expose secrets only to trusted release jobs, such as workflows running on protected branches or release tags after approval. Never put certificates or private keys in repositories, logs, intermediate artifacts, or jobs executing untrusted pull request code.

## 5. Designing a Matrix with `include`

For targets that do not form a full Cartesian product, use `matrix.include` to declare each valid configuration:

```yaml
jobs:
  package:
    strategy:
      fail-fast: false
      max-parallel: 4
      matrix:
        include:
          - os: linux
            arch: x64
            runner: ubuntu-24.04
            package_type: deb

          - os: linux
            arch: arm64
            runner: ubuntu-24.04-arm
            package_type: deb

          - os: macos
            arch: x64
            runner: macos-15-intel
            package_type: dmg

          - os: macos
            arch: arm64
            runner: macos-15
            package_type: dmg

          - os: windows
            arch: x64
            runner: windows-2025
            package_type: msi

    runs-on: ${{ matrix.runner }}
```

Each object in `include` is a complete target. Do not add Windows ARM64 just because Linux ARM64 has a runner; add it only after verifying JDK, native dependencies, and `jpackage` on that target.

`fail-fast: false` lets remaining targets finish when one target fails. `max-parallel` caps concurrent jobs, helping control costs, runner quotas, and signing service load.

### 5.1. When to Use Matrix Axes vs. `include`

Use axes when all values combine cleanly. For instance, if pure Java tests run identically across every OS and JDK version, you can use:

```yaml
strategy:
  matrix:
    os: [ubuntu-24.04, windows-2025, macos-15]
    java: ['21', '25']
```

Use `include` when pairing OS, architecture, runner, and package format into specific tuples. For native packaging, `include` is usually easier to control because not all OSes share the same package types or architectures.

## 6. Separating Shared Build/Test from the Packaging Matrix

A pipeline should build the application artifact once, test it, and then pass the artifact to each packaging job. This ensures every package is built from the exact same JAR and avoids each runner inadvertently producing different binaries.

The example below uses Maven and GitHub Actions. Replace JAR name, main class, version, and action versions for your project.

```yaml
name: native-installers

on:
  push:
    branches: [main]
  pull_request:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  build:
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '25'
          cache: maven

      - name: Build and test
        run: mvn --batch-mode clean verify

      - name: Prepare packaging input
        run: |
          mkdir -p staging
          cp target/acme-desk.jar staging/app.jar

      - name: Upload application input
        uses: actions/upload-artifact@v4
        with:
          name: app-input
          path: staging/
          if-no-files-found: error
          retention-days: 3

  package:
    needs: build
    strategy:
      fail-fast: false
      max-parallel: 4
      matrix:
        include:
          - os: linux
            arch: x64
            runner: ubuntu-24.04
            type: deb
          - os: linux
            arch: arm64
            runner: ubuntu-24.04-arm
            type: deb
          - os: macos
            arch: x64
            runner: macos-15-intel
            type: dmg
          - os: macos
            arch: arm64
            runner: macos-15
            type: dmg
          - os: windows
            arch: x64
            runner: windows-2025
            type: msi

    runs-on: ${{ matrix.runner }}
    steps:
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '25'

      - uses: actions/download-artifact@v4
        with:
          name: app-input
          path: staging

      - name: Verify packaging tools
        shell: bash
        run: |
          java -version
          jpackage --version
          mkdir -p dist

      - name: Build application image
        shell: bash
        run: |
          jpackage --type app-image \
            --name AcmeDesk \
            --app-version 1.4.0 \
            --vendor "Example Company" \
            --input staging \
            --main-jar app.jar \
            --main-class com.example.Main \
            --dest app-image

      - name: Smoke test application image
        shell: bash
        run: |
          case "${{ matrix.os }}" in
            linux)
              ./app-image/AcmeDesk/bin/AcmeDesk --self-test
              ;;
            macos)
              ./app-image/AcmeDesk.app/Contents/MacOS/AcmeDesk --self-test
              ;;
            windows)
              ./app-image/AcmeDesk/AcmeDesk.exe --self-test
              ;;
          esac

      - name: Build native installer
        shell: bash
        run: |
          jpackage --type "${{ matrix.type }}" \
            --name AcmeDesk \
            --app-version 1.4.0 \
            --vendor "Example Company" \
            --input staging \
            --main-jar app.jar \
            --main-class com.example.Main \
            --dest dist

      - name: Upload native installer
        uses: actions/upload-artifact@v4
        with:
          name: AcmeDesk-${{ matrix.os }}-${{ matrix.arch }}-${{ matrix.type }}
          path: dist/*
          if-no-files-found: error
          retention-days: 14
```

This is a skeleton to adapt for your runner images, toolchains, output paths, and application needs. Specifically:

- Windows runners must have compatible WiX; Linux runners must have DEB/RPM prerequisites.
- `--self-test` is an illustrative application interface. Implement a fast-exiting self-test mode or substitute a matching smoke test command.
- If the application requires resources outside the JAR, place them in `staging` and verify they get packaged.
- Even if `main-class` is in the manifest, declaring it explicitly in the pipeline keeps configuration readable and reproducible.
- Pin actions by commit SHA in protected release pipelines if required by your organization's supply-chain policy; major tags are used in the example for readability.

### 6.1. Why Packaging Jobs Need Their Own JDK Setup

Each matrix job usually runs on a fresh runner without sharing a filesystem with the build job. Thus, packaging jobs must set up their own JDK to access `jpackage` and `jlink`. JAR artifacts pass through CI artifact storage rather than relying on the build job's `target` directory.

Keep JDK vendor/version aligned across targets so runtime images and packaging behavior remain predictable. If bytecode compatibility with older Java is desired, configure compiler `--release` separately; do not confuse the compiler target with the runtime version packaged by `jpackage`. An app compiled with `--release 16` but packaged with JDK 25 will bundle a JDK 25 runtime if `jpackage` builds the runtime from that JDK.

## 7. Using `app-image` as a Pre-Installer Test Step

`--type app-image` creates the application structure with launcher and runtime without creating the final installer. This is a good artifact for fast verification on the exact target OS/architecture before running the installer packaging step. Oracle documentation also recommends application images for verifying applications prior to building installable packages. [Packaging Overview — Java SE 26](https://docs.oracle.com/en/java/javase/26/jpackage/packaging-overview.html)

Smoke tests should verify:

- Launcher executes on the target runner.
- Bundled runtime can start the application.
- Modules/JARs and resources are included in the image.
- JVM options and application arguments pass properly.
- The application can perform a simple operation and exit.
- Launching does not require `JAVA_HOME` or a globally installed JDK on the runner.

Do not check only that the package file exists. A successfully built MSI or DMG can still have misconfigured launcher paths, missing resources, or an incompatible runtime.

### 7.1. Testing the Actual Installer

Smoke testing the application image does not prove the installer installs properly. On each OS, include a test installation step in a clean environment:

- Windows: install MSI/EXE, verify shortcuts/uninstall, and run the installed launcher.
- macOS: mount DMG or install PKG, inspect app bundle, signatures, and launchability.
- Linux: install DEB/RPM in a suitable VM or container, checking dependencies, launcher, and uninstallation.

Installing packages may require system privileges. Use ephemeral VMs/containers or dedicated test runners to avoid mutating reusable build runners.

## 8. Artifact Naming and Metadata

When a matrix runs in parallel, artifact names must distinguish OS, architecture, format, and version. A readable pattern:

```text
AcmeDesk-1.4.0-windows-x64-msi
AcmeDesk-1.4.0-macos-arm64-dmg
AcmeDesk-1.4.0-macos-x64-dmg
AcmeDesk-1.4.0-linux-x64-deb
AcmeDesk-1.4.0-linux-arm64-deb
```

Do not name every output `installer.zip` or `app.zip` and upload under the same name. Depending on the CI provider, colliding artifact names may overwrite, merge, or fail.

Each artifact should be accompanied by traceable metadata:

- Application version and commit SHA.
- OS, architecture, and package format.
- JDK vendor/version/architecture.
- `jpackage` and native toolchain versions.
- Build timestamp and workflow run ID.
- SHA-256 checksum.
- Smoke test and signing status.

Example checksum generation on Linux/macOS:

```bash
sha256sum dist/*
```

On Windows, PowerShell can be used:

```powershell
Get-FileHash .\dist\* -Algorithm SHA256
```

Store checksums next to artifacts or in a release manifest. Checksums detect file modifications during storage/distribution; they do not by themselves authenticate publisher identity. To prove origin, combine signing and provenance per organizational policy.

## 9. Managing Signing and Notarization in CI

Native installers may need code signing so users can verify the publisher and reduce security warnings. Exact steps differ by platform:

| OS | Typical Requirements | Secrets/Credentials |
|---|---|---|
| Windows | Sign executables and installers | Code-signing certificate, private key, or signing service token |
| macOS | Code signing, package signing, and notarization depending on distribution channel | Developer ID certificate, keychain credentials, App Store Connect API key |
| Linux | Sign repository/package metadata depending on distribution method | GPG/private signing key or signing service |

Never store private keys in source repositories. Use CI secret stores or signing services; restrict secret access to protected release workflows. Pull requests from forks must never receive release credentials.

Pipelines should be separated into:

1. Pull request: build, test, `app-image` smoke test, no signing.
2. Merge to protected branch: build unsigned test packages or sign with a test certificate.
3. Protected release tag: build release packages, sign, notarize if needed, verify signatures, and upload final artifacts.

Signing typically alters artifact bytes; therefore, release checksums must be computed after the final signing/notarization step. Retain both signing logs and verification results.

## 10. Build Matrix for Additional Package Formats

One OS can produce multiple formats. For example, Linux has DEB and RPM; Windows has MSI and EXE; macOS has DMG and PKG. Do not assume all formats share the same toolchain.

You can extend the matrix with a `type` field:

```yaml
matrix:
  include:
    - os: linux
      arch: x64
      runner: ubuntu-24.04
      type: deb

    - os: linux
      arch: x64
      runner: rocky-linux-x64
      type: rpm

    - os: windows
      arch: x64
      runner: windows-2025
      type: msi

    - os: windows
      arch: x64
      runner: windows-2025
      type: exe

    - os: macos
      arch: arm64
      runner: macos-15
      type: dmg

    - os: macos
      arch: arm64
      runner: macos-15
      type: pkg
```

`rocky-linux-x64` in the example is a self-managed runner name, not a default GitHub-hosted label. Replace it with the label of a self-hosted runner having `rpm-build` and a matching-architecture JDK.

If one runner builds two formats, you can use two matrix entries or one job running `jpackage` twice. Two independent entries make error inspection and isolated retries easier; one job can save JDK/toolchain setup time. Choose based on toolchain reuse and release artifact isolation needs.

## 11. Optimizing Build Time, Caching, and Reproducibility

Build matrices can consume significant runner minutes. Optimize by separating expensive work:

- Build/test the JAR only once if output is portable.
- Cache Maven/Gradle dependencies keyed by lockfiles or dependency configs.
- Pass built artifacts instead of checking out and rebuilding in every job.
- Run the full packaging matrix only on protected branches or release tags if pull requests do not need every installer.
- Use `max-parallel` to avoid overloading runners or signing services.
- Keep toolchain versions pinned and recorded in metadata.
- Use `fail-fast: false` to get reports from all targets when diagnosing matrix issues.

Do not cache native installer outputs unconditionally. Cache keys must include OS, architecture, JDK version, package type, and all factors affecting output. Otherwise, an artifact built for Linux x64 could accidentally be served for ARM64 or another package format.

For critical releases, prefer clean, reproducible runners. Dependency caches speed up builds; never reuse installation directories, signing files, or stale outputs of uncertain origin.

## 12. Verifying Runtime Compatibility

`jpackage` can generate a runtime image using `jlink` from the active JDK. The runtime image contains modules needed by the application and its dependencies. For modular apps, the runtime is built from the main module and its dependency closure; for classpath apps, runtime module selection differs. [Packaging Overview — Java SE 26](https://docs.oracle.com/en/java/javase/26/jpackage/packaging-overview.html)

Questions to verify for every target:

- Does the JDK distribution provide builds for this OS/architecture?
- Does the runtime image match the architecture of the runner and user machines?
- Are native libraries in the right format and architecture?
- Do any JDK modules need adding to the runtime image?
- Does the app use reflection/service loading needing extra configuration?
- Does the runtime support the declared minimum operating system?

If the application uses `ServiceLoader` or service binding, verify `jlink`/`jpackage` behavior on the active JDK and configure binding per that version's documentation. Do not copy configurations from an older JDK without verifying on the current JDK.

### 12.1. Java 16 Is a Feature Milestone, Not the Default Runtime Choice

`jpackage` became a production-ready tool in Java 16, but Java 16 was a non-LTS release and has reached end of regular support. For current production pipelines, use a vendor-supported JDK, typically an LTS release suited to the application. If bytecode compatibility is needed, configure compiler release separately; do not force the bundled runtime to be Java 16 simply because you are studying a feature introduced in Java 16.

Check JDK vendor and target OS support policies before every release cycle. Successfully generating an installer does not prove the bundled runtime still receives security updates.

## 13. Common Mistakes When Building a Matrix

| Mistake | Consequence | Resolution |
|---|---|---|
| Generating all OS × architecture combinations | Matrix produces targets without runners/JDKs | Declare each pair explicitly with `include` |
| Running all `jpackage` steps on Linux | Cannot produce native Windows/macOS installers | Package on each target's runner |
| Renaming artifact to ARM64 only | Bundled runtime may still be x64 | Use runner and JDK of the matching architecture |
| Building JAR separately in each job | Packages may come from different sources/builds | Build once and pass artifact |
| Missing native prerequisites | `jpackage` fails when creating package | Check WiX, `fakeroot`, `rpm-build`, Xcode tools |
| Checking only that installer file exists | Package may install yet launcher fails | Smoke test `app-image` and run install tests |
| Sharing artifact names | Matrix outputs collide or overwrite | Include OS/arch/type/version in names |
| Passing signing secrets to PR jobs | Credentials exposed via untrusted code | Sign only in protected release workflows |
| Not recording JDK/toolchain | Hard to reproduce target-specific bugs | Save version and runner metadata |
| Using JDK 16 as default production runtime | Runtime no longer receives regular security patches | Pick a supported JDK |

## 14. Pre-Release Checklist for Multi-Platform Installers

Before creating a release:

1. Identified the exact list of OSes and architectures users require?
2. Does every target have an actually suitable runner?
3. Does the JDK distribution support that OS/architecture?
4. Does `jpackage` run on the corresponding target platform?
5. Are package format prerequisites at the right versions?
6. Was the app built/tested once and the artifact passed cleanly?
7. Does the application image run on the target runner?
8. Was the installer test-installed in a clean environment?
9. Does the bundled runtime have the right architecture and required modules?
10. Do artifact names include OS, architecture, format, and version?
11. Were checksums generated after the final signing step?
12. Are signing/notarization secrets restricted to protected release jobs?
13. Were runner/JDK/toolchain versions recorded?
14. Is there a plan to retire unsupported artifacts or runners?

## 15. Practice Exercises

**Exercise 1 — Minimal Matrix:** Create a matrix covering Windows x64, macOS ARM64, and Linux x64. Assign distinct runner labels, package formats, and artifact names to each target.

**Exercise 2 — Include and Exclude:** Create a matrix with OS and JDK version. Add `exclude` for unsupported combinations, then rewrite using `include` to retain only genuinely released targets.

**Exercise 3 — Separating Build/Package:** Create a single Maven build job, upload the JAR, and then create three independent packaging jobs. Verify all packages receive the same commit and identical JAR checksum.

**Exercise 4 — Smoke Test:** Create an `app-image` for each OS/architecture and run a fast-exiting `--self-test` command. Only then create the installer.

**Exercise 5 — Release Signing:** Design a workflow that runs signing only on protected release tags. Generate checksums after signing and store JDK/runner metadata alongside artifacts.

---

## References

- [JEP 392 — Packaging Tool](https://openjdk.org/jeps/392): `jpackage` became a production-ready tool in Java 16.
- [Packaging Overview — Java SE 16](https://docs.oracle.com/en/java/javase/16/jpackage/packaging-overview.html): prerequisites and target-platform build rules.
- [The jpackage Command — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jpackage.html): package types, runtime images, and current options.
- [Packaging Overview — Java SE 26](https://docs.oracle.com/en/java/javase/26/jpackage/packaging-overview.html): application images, native packages, and platform toolchains.
- [GitHub-hosted runners reference](https://docs.github.com/en/actions/reference/runners/github-hosted-runners): runner labels, operating systems, and architectures.
- [GitHub Actions workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax): matrix `include`, `exclude`, `fail-fast`, and `max-parallel`.
- [Choosing the runner for a job](https://docs.github.com/en/actions/how-tos/write-workflows/choose-where-workflows-run/choose-the-runner-for-a-job): selecting hosted/self-hosted runners and architectures.

---

**Key Takeaway:** A native installer build matrix must reflect genuinely supported targets, not every imaginable OS/CPU combination. Build the application once if the artifact is portable, then run `jpackage` on runners with matching OS and architecture, smoke-test the application image, build the installer, sign in protected release jobs, and store artifacts with clear traceable metadata.
