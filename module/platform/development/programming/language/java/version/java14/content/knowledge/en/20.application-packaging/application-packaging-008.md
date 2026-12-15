# Planning Runtime and Application Version Updates When Packaging Java with jpackage

## 1. The Problem: Application and Java Runtime Have Separate Update Lifecycles

The **jpackage** tool creates an application image or native installer from a Java application. A self-contained package typically includes **a launcher, the application's JAR/modules, launcher configuration, and a bundled Java runtime**. Users do not have to install a separate JDK themselves, but in exchange **the application publisher is responsible for updating the embedded runtime as well**.

For example, a desktop release might consist of:

- **Application version:** `2.4.0`, declared in product code and in metadata via `jpackage --app-version 2.4.0`.
- **Runtime version:** `24.0.2`, matching the Windows environment using JDK 24.0.2 verified in this lesson.
- **Compile target:** `javac --release 17`; Java classfiles/APIs verified compatible with Java 17.
- **Artifact/platform:** Windows x64 image with a consistent package name and product identity across upgrades.

**Three versions are not one:** `--app-version` does not upgrade the runtime; swapping the runtime does not modify a hardcoded version string in code; `--release 17` does not force `jpackage` to embed Java 17. A class compiled for target 17 can run on a newer Java runtime when compatible, but testing is still required.

**Core principle:** with a runtime-bundled package, when a JDK patch is approved, **rebuild the runtime/application image and release a new package**, verify the native installer recognizes the update properly, sign the package, and test migration. Updating system-wide Java on a user's machine **does not patch the runtime directory already inside a `jpackage` bundle**.

### 1.1. Relating to Java 14 Without Using Outdated Practices

`jpackage` appeared **incubating in Java 14** (JEP 343), continued incubating in Java 15, and **became production-ready in Java 16** (JEP 392). The current module is **`jdk.jpackage`**, not `jdk.incubator.jpackage`.

This feature **remains in modern JDKs**. This lesson uses only `jpackage`, `jlink`, and stable Java APIs with Java 17+ examples, without incubating or preview flags. A real project should choose a JDK vendor/release with an active support and security-update policy rather than trying to keep a historical Java 14 runtime.

### 1.2. Learning Objectives

After this lesson, you will be able to design an upgrade process for packaged Java applications; distinguish application version, embedded runtime, compile target, and installer revision; use `--app-version`/`--runtime-image`; verify the runtime inside an image; choose update delivery mechanisms per OS; and manage signing, user data, migrations, rollbacks, and security testing.

## 2. Classifying Version Information

| Information | Example | Authoritative Source | When Does It Change? |
| --- | --- | --- | --- |
| Application | `2.4.0`, `2.4.1` | Release configuration, build metadata, `--app-version` | When shipping a new build, even a runtime-patch-only release |
| Embedded runtime | `24.0.2` | JDK build/vendor used to create the image; `runtime/release` | When upgrading JDK patch/feature releases on schedule |
| Compile target | `17` | `javac --release 17` or build configuration | When changing the API/language baseline |
| Native installer identity | Product/upgrade ID, bundle ID, package name | Per-platform configuration | Usually kept stable across updates of the same product |
| Native installer revision | Version/release metadata | Windows/macOS/Linux packaging | Per OS version-detection and comparison rules |
| Data schema | `5` → `6` | Stored by the app in user data | When changing data structures requiring migration |
| Build provenance | commit/build ID/hash | CI and artifact registry | For every generated/signed artifact |

**Do not mix version semantics.** A `MAJOR.MINOR.PATCH` string is a product convention, not logic automatically enforced by `jpackage`. Windows installers, macOS packages, and Debian/RPM have different version rules; check formatting limits on each OS. You can keep a human-readable product version alongside a separate native revision when required by an OS.

**Full Java version details matter more than the feature number.** `Runtime.version().feature()` only reports `24`, not the patch `24.0.2`, vendor, or build. Release manifests must record the **full runtime version, vendor, architecture**, and artifact digest to track down devices still running a vulnerable runtime.

## 3. How Does jpackage Build the Runtime and Application Image?

### 3.1. Embedded Runtime

Without `--runtime-image`, `jpackage` uses `jlink` to create a runtime from the JDK/toolchain and module configuration. For either a class-path or modular Java application, the result is an image runnable via a native launcher.

Illustrative **Windows layout**:

```text
VersionedDesktop/
  VersionedDesktop.exe
  app/
    VersionedDesktop.cfg
    versioned.jar
  runtime/
    bin/
    conf/
    lib/
    release
    ...
```

Exact locations may differ by OS/JDK; several files are **implementation details**, not a stable public contract. macOS uses an application bundle; Linux has its own launcher and runtime layout.

Because an application image contains its **own** Java runtime, updating `java` on the system `PATH` will not alter the package's runtime. Conversely, changing the JDK on a CI runner can change the runtime **of newly built packages**, even if Java code and `--app-version` remain unchanged.

### 3.2. Custom Runtime Created with `jlink`

If you need control over modules or a specific Java build, create the runtime image first:

```powershell
jlink --add-modules java.base --strip-debug --no-man-pages --no-header-files --output custom-runtime
```

Then pass it to `jpackage` with `--runtime-image custom-runtime`. The snippet above is only enough for a **minimal console example** using base Java. Real applications may require `java.desktop`, `java.logging`, `java.net.http`, `java.sql`, `jdk.jfr`, cryptography/service providers, charsets, native libraries, JavaFX, or the app's own modules.

**Do not blindly strip modules** just to shrink the package; rarely executed code paths (TLS, fonts, locales, JNI, `ServiceLoader`, export features) must also be tested on the real runtime image.

### 3.3. Runtime Image Changes in Newer JDKs Require Regression Testing

According to **Oracle's JDK 26 Packaging Overview**, starting in **JDK 25 and later**, the runtime image auto-created by `jpackage` **no longer includes service bindings by default** as in some earlier releases. When an application relies on service provider modules, inspect the module set and consider `--jlink-options` with `--bind-services` following the active JDK version's documentation.

**This illustrates why "just upgrading the `jpackage` tool" is still a product change:** the JDK toolchain can alter the embedded runtime compared to prior releases. Tests must cover `ServiceLoader`, security providers, TLS, formatting/locales, and real functionality—not merely confirm the app starts.

### 3.4. An App Image Is Not Yet a Native Installer

`--type app-image` only creates a runnable directory/bundle suited for **smoke testing before creating MSI/EXE/PKG/DEB/RPM**. On Windows, packaging types are typically `exe` or `msi`; macOS uses `dmg` or `pkg`; Linux uses `deb` or `rpm`.

According to Oracle, **native packages must be built on the target OS itself**; there is no single `jpackage` command on Windows that produces Linux/macOS installers. Provision separate runners/CI and testing per **OS + CPU architecture**.

## 4. Executable Example: App Version Differs from Runtime Version

**File `VersionedDesktop.java` — Java 17+:**

```java
public class VersionedDesktop {
    public static void main(String[] args) {
        System.out.println("appRelease=2.4.0");
        System.out.println("runtimeFeature=" + Runtime.version().feature());
    }
}
```

PowerShell commands in the directory containing the file; requires a JDK with `javac`, `jar`, and `jpackage`:

```powershell
New-Item -ItemType Directory -Force -Path classes,input,dist | Out-Null
javac --release 17 -encoding UTF-8 -d classes VersionedDesktop.java
jar --create --file input/versioned.jar --main-class VersionedDesktop -C classes .
java -jar input/versioned.jar
```

**You must confirm `javac` and `jar` succeed** before packaging; an empty JAR or missing main class is not a valid test. Running `java -jar` at this stage uses Java on the build machine and does not yet verify which Java runtime gets embedded.

Create the Windows `app-image` and run the packaged launcher:

```powershell
jpackage --type app-image --name VersionedDesktop --input input --main-jar versioned.jar --main-class VersionedDesktop --app-version 2.4.0 --win-console --dest dist
& ".\dist\VersionedDesktop\VersionedDesktop.exe"
```

**Verified stdout on Windows with JDK 24.0.2:**

```text
appRelease=2.4.0
runtimeFeature=24
```

`--win-console` is only for Windows console launchers, not a general flag for macOS/Linux. If the packaging JDK has a feature version other than 24, `runtimeFeature` will differ. This measures **the runtime running inside the package**, not a value copied by `jpackage` from `--app-version`.

Verify the full runtime right inside the image:

```powershell
Get-Content ".\dist\VersionedDesktop\runtime\release" | Select-String "^JAVA_VERSION="
```

**Result in the test environment:**

```text
JAVA_VERSION="24.0.2"
```

Real applications should also record vendor/build and package checksums in a CI manifest. Do not rely on `java -version` from `PATH` to determine which runtime users execute via the `app-image` launcher.

### 4.1. Testing `--runtime-image` and Bumping App Metadata

Once `input/versioned.jar` exists, you can create a simple runtime and repackage with different metadata:

```powershell
jlink --add-modules java.base --strip-debug --no-man-pages --no-header-files --output custom-runtime
New-Item -ItemType Directory -Force -Path dist-custom | Out-Null
jpackage --type app-image --name VersionedDesktop --input input --main-jar versioned.jar --main-class VersionedDesktop --app-version 2.4.1 --win-console --runtime-image custom-runtime --dest dist-custom
& ".\dist-custom\VersionedDesktop\VersionedDesktop.exe"
```

**Observed result on the same JDK 24.0.2:**

```text
appRelease=2.4.0
runtimeFeature=24
```

Why did `--app-version 2.4.1` still make Java print `2.4.0`? Because `appRelease` is **hardcoded in the compiled Java file**, while `2.4.1` is **app-image metadata**. `jpackage` **does not recompile the JAR or rewrite string literals in code**. The runtime remained `24.0.2` because `custom-runtime` was created with the same JDK. The test also observed version metadata `2.4.1` in the tool-generated launcher configuration, though that file's location/format is an **implementation detail** that can change across JDK versions.

**Lesson:** the release pipeline must use **a single authoritative app version source** to generate build metadata/UI/About info and pass to `jpackage --app-version`. It makes little sense for the UI to show `2.4.0` while the installer reports `2.4.1` unless those are intentionally distinct concepts.

### 4.2. Why Is This Demo Not a Complete Production Workflow?

Both images above are **local Windows tests**, not signed native installers or an update system. A production app must also build OS-specific installers, validate version semantics per installer policy, sign artifacts, test upgrades from older versions, preserve user data, and provide rollback/monitoring. A `java.base`-only runtime also cannot satisfy real apps needing desktop/TLS/JDBC/JavaFX/JFR.

## 5. Building an Update Policy for the Embedded Java Runtime

### 5.1. Tracking JDK Vendor Patches

The embedded runtime has its own lifecycle. You need to:

1. Choose a **supported JDK vendor and release line** matching product goals, licensing, and support duration.
2. Monitor update schedules and security advisories/CVEs; record exact feature/update/patch/build numbers, not just the major version.
3. Assess impact scope: which modules are actually inside the runtime image, which workloads can reach a vulnerability, severity, and temporary mitigations.
4. Download approved JDK builds from verified sources and validate checksums/signatures.
5. Rebuild the runtime (auto-generated by `jpackage` or explicitly via `jlink`), then rebuild the app-image/native installer.
6. Run regression tests, sign the new build, and ship through a controlled channel.
7. Track which devices received the new build, which still run a vulnerable runtime, and define policies for long-offline devices.

Do not assume the latest Java feature release is always the right choice: many products standardize on a vendor's long-term supported line, apply patch updates regularly, and schedule feature-release migrations in dedicated phases. When a version approaches end of maintenance, plan migration to a supported line.

### 5.2. Distinguishing Scheduled Updates from Hotfixes

- **Scheduled patches:** folded into the release train according to defined test and distribution windows.
- **Urgent security issues:** shorten the triage cycle, prepare signed builds and rollout/rollback plans, without skipping verification.
- **JDK feature release upgrades:** require deep testing of APIs, GC/JIT, TLS/providers, modules, native libraries, fonts/locales/timezones, and `ServiceLoader`.
- **Runtime-only releases:** even when Java code is unchanged, it is still a new artifact; typically bump the **package version/revision** so installers and support can distinguish it.

Do not force **one** fixed schedule onto every organization. Base it on vendor patch cadence, compliance/security requirements, offline devices, and operational rollout capacity.

### 5.3. Example Release Matrix

| Product Release | Bundled Runtime | Change Type | Required Testing |
| --- | --- | --- | --- |
| `2.4.0` | `24.0.2` (demo) | Baseline | Fresh install, runtime/version verification |
| `2.4.1` | Approved JDK update | Runtime-only / security patch | Full regression, installer upgrade, re-signing |
| `2.5.0` | Supported & tested JDK | Features + runtime | Migration, backend compatibility, rollback |

These rows are an **illustrative model**, not claiming these example numbers are current JDK releases or recommending Java 24 for long-term use. In real releases, record the full runtime build/vendor in the manifest.

## 6. Native Installers: Preserving Product Identity Across Upgrades

### 6.1. Windows: Version and Upgrade Identity

Modern `jpackage` supports `--app-version`, `--win-upgrade-uuid`, `--win-update-url`, and `--win-per-user-install`/`--install-dir`. When building an update:

- **Keep a stable upgrade identity** for the same product; `--win-upgrade-uuid` is the UUID linking upgrades together. Never generate a random new UUID on every CI build.
- **Increment the package version** following Windows Installer format and comparison rules. Verify in a real environment; `2.4.1` in an app-image does not prove native MSI handles every version format as desired.
- Keep install scope (per-user/per-machine), package name, vendor, shortcuts/services, and install paths consistent unless running a dedicated migration.
- Test behavior when the app is running, install permissions, locked files, low disk space, uninstall/replace, and failed updates.
- Sign the package and verify signatures on the final artifact.

**Important note:** `--win-update-url` is documented as a **URL where update information is available**, **not** an auto-updater that performs checking, downloading, verifying, installing, and rolling back.

**Illustrative** CI example, expecting `$appVersion` and `$stableUpgradeUuid` from established release configuration:

```powershell
jpackage --type msi --name VersionedDesktop --app-version $appVersion --win-upgrade-uuid $stableUpgradeUuid --input input --main-jar versioned.jar --main-class VersionedDesktop --dest installers
```

This command requires **a Windows runner, corresponding installer tools, and populated variables**. It cannot simply be copy-pasted and run without build setup. A UUID should be **generated once** when creating the product, stored in configuration management, and reused across consecutive updates.

### 6.2. macOS: Bundle Identifier, Signing, and Notarization

Keep `--mac-package-identifier` stable for the same application. Define version metadata, signing identity, entitlements, CPU architecture, and notarization/Gatekeeper requirements per distribution channel. `jpackage` offers `--mac-sign`, though signing rights and notarization depend on Apple tooling/accounts.

**Do not edit the runtime inside a signed bundle** and expect the signature to stay valid. Any content change requires re-signing/verifying and testing install/upgrade on real macOS.

### 6.3. Linux: Package Name, Release, and Repository

For `deb` and `rpm`, keep package identity stable (e.g., `--linux-package-name`), use versions/revisions conforming to package manager semantics, and test permissions/upgrade behavior. `--linux-app-release` sets the RPM release or Debian revision depending on format.

If distributing via a repository, manage signed repositories, dependencies, pinning, staged deployment, and downgrade policies. Do not assume a package built on one distro is compatible across all distros.

### 6.4. OS and Architecture Build Matrix

| System | Common Distribution Formats | Required Runner/Tests |
| --- | --- | --- |
| Windows | `app-image`, `exe`, `msi` | Windows + native toolchain, test x64/ARM per product |
| macOS | app bundle, `dmg`, `pkg` | macOS + sign/notarize per policy |
| Linux | `app-image`, `deb`, `rpm` | Supported distro/architecture + native packaging tools |

`jpackage` **does not support cross-platform native packaging**. Build and test installers on target OSes, not on a single CI runner. Before building native packages, `--type app-image` can be used for smoke tests on each environment.

## 7. jpackage Does Not Provide a Complete Auto-Update System

Packaging and **update delivery** are two separate architectural layers. `jpackage` builds the application image/installer; the application/operations team must define **who checks for updates, where they download from, how they verify authenticity, when installation runs, and how rollback works**.

Options include:

1. **Manual update:** users actively download and install signed packages from a trusted source.
2. **MDM/enterprise deployment:** IT pushes artifacts via device management systems and monitors compliance.
3. **OS package manager:** using properly signed repos/metadata on Linux or corresponding native update systems.
4. **Custom updater:** a controlled process/tool that fetches a release manifest, verifies signatures and platform, downloads the artifact, closes the app, installs the package, and verifies success or rolls back.

If building a custom updater, protect against **downgrade/replay**, enforce size limits, verify manifest and artifact signatures, handle upgrade privileges, network drops, proxies, lock files, and reject mismatched architectures.

**Verifying only a SHA-256 hash downloaded from the same unauthenticated endpoint is insufficient.** An attacker can swap both the package and the hash string. Build a chain of trust from signing keys/trust anchors to the metadata and final package.

## 8. Safe Data Migration and Rollback

### 8.1. Separate User Data from the Installation Directory

The application image directory is operationally an **immutable deployment**: upgrades can replace old contents. Never store user settings, user data, databases, or persistent logs inside the JAR/runtime directories.

Use platform-appropriate data locations:

- Windows: suitable user-data under `AppData` or machine-managed locations with appropriate permissions.
- macOS: `Application Support` and corresponding user data areas.
- Linux: XDG conventions such as `XDG_DATA_HOME`, `XDG_CONFIG_HOME`, or a user-data directory per product policy.

User data varies in type and permissions; never assume uninstall always preserves it. Establish a **policy and tests** for uninstall/reinstall.

### 8.2. Maintain a Separate Data Schema Version

An app update may simultaneously upgrade Java and alter data schemas. You should:

- Store a **data schema version**, rather than inferring schema from the app version.
- Define upgrade paths from N-1, N-2, and older still-supported versions.
- Create backups/snapshots before irreversible migrations.
- Design transactional or idempotent/checkpointed migrations that handle unexpected shutdowns.
- Test with realistic data under real permissions, encryption keys, and disk space limits.
- Test **binary rollback and data restoration**; if a newer schema cannot be read by an older app, do not promise that merely downgrading the installer will fix it.

### 8.3. Compatibility Between Desktop Client and Server

If the app calls backend APIs, define the **supported client version range**, deprecation timelines, feature flags, forced-upgrade prompts, and protocol compatibility. A runtime patch does not change API contracts, but a new app release can alter auth, TLS behavior, or data formats, so end-to-end testing is still required.

Never treat a client-reported app version as proof of authentication or authorization.

## 9. Auditable CI/CD

### 9.1. Recommended Release Flow

```text
Commit/release tag + appVersion + supported JDK vendor/build
                          |
                          v
          Compile with explicit --release target
                          |
                          v
               Unit/integration/security tests
                          |
                          v
                JAR/modules + dependency SBOM
                          |
                          v
         jlink runtime or jpackage-created runtime
                          |
                          v
            jpackage --type app-image per OS/arch
                          |
                          v
             Run bundled launcher; verify runtime
                          |
                          v
                 Native installer packaging
                          |
                          v
              Sign/notarize + hash + provenance
                          |
                          v
            Fresh-install / upgrade / rollback QA
                          |
                          v
              Staged distribution and monitoring
```

### 9.2. Data to Record in the Release Manifest

- Display app version, native package version/revision, release channel, and release date.
- Commit hash, build ID, dependency lockfile/SBOM, and package checksum.
- JDK vendor/build, feature/update/patch, runtime image checksum/module list.
- OS + architecture + package format, signing identity, installer identity/upgrade UUID.
- Compile target (`--release`), launcher settings, and native dependencies.
- Data schema/migration version, compatibility/rollback notes.
- Patched advisories/CVEs, rollout status, and devices not yet updated.

The purpose is to answer: **which users have which app version containing which runtime and dependencies**. Checking `java -version` in their terminal is **not enough** to identify the embedded runtime of a self-contained application.

### 9.3. Key Test Matrix

| Test | What Must Be Confirmed |
| --- | --- |
| Fresh install of release N | Launcher runs properly, has bundled runtime, no system Java dependency |
| App built with `--release 17` on newer runtime | No class version/API/module/provider errors |
| N-1 → N | Installer recognizes the product; app/data/settings remain intact |
| N-2 → N if supported | Migration and upgrade path work |
| Patch-only runtime rebuild | TLS/crypto/locale/timezone/GC/GUI/JNI/service providers remain valid |
| App running during install | File locks handled, prompts to close app, valid transaction state |
| Insufficient permissions or disk space | Does not leave package/config in a broken state |
| Interrupted installation | Clear detection and recovery/rollback |
| Wrong OS/architecture | Rejects incompatible package instead of breaking running copy |
| Invalid signature/hash | Updater/installer rejects |
| Downgrade + schema migration | Data restored properly or unsafe downgrade prevented |
| Uninstall/reinstall | Data preserved or removed per policy |
| Base OS and toolchain changes | Native launcher, shortcuts, services, and signing still work |

**Mandatory smoke test is running the packaged executable**, not just `java -jar` on CI's JVM. For native GUI apps, test UI windows, resource paths, fonts/icons, and user data access permissions. For apps using `ServiceLoader`, test that providers are actually found inside the runtime image.

### 9.4. Regular Updates and Staged Rollouts

An operational plan can target internal/canary rings first, then a small user cohort, then everyone. Monitor crash rates, startup failures, install errors, outdated-runtime ratios, migration failures, and support tickets. When trouble appears, **halt the rollout**, preserve signed artifacts, and prepare data recovery steps.

Do not force every device to update simultaneously when offline machines or uninterrupted workflows exist; however, releases patching critical vulnerabilities need deadline policies and handling for non-compliant devices.

## 10. Common Mistakes and Fixes

### Mistake 1: Only Upgrading Java in the OS

A `jpackage` bundle's runtime is separate; upgrading the machine-wide JDK does not replace it. **Correct approach:** rebuild and distribute a new app-image/installer with the patched runtime.

### Mistake 2: Changing `--app-version` and Assuming the Java Runtime Changed

`--app-version` changes app/package metadata; it does not change the runtime or JAR. **Correct approach:** verify runtime image, app version, and classfile target independently.

### Mistake 3: Changing the Runtime Without Bumping the Package Version

The installer may reject or fail to distinguish the new release. **Correct approach:** increment the platform-appropriate package version/revision and test N-1 → N.

### Mistake 4: Generating a New Windows Upgrade UUID on Every Build

Failing to preserve upgrade identity can make the installer treat updates as separate products. **Correct approach:** generate once and store in release configuration.

### Mistake 5: Mistaking `--win-update-url` for an Auto-Updater

This option only points to an informational URL for updates. **Correct approach:** design a separate downloader, signature verifier, install runner, and rollback if needed.

### Mistake 6: Building Native Packages for All OSes from a Single Windows Runner

`jpackage` does not support cross-platform native packaging. **Correct approach:** use runners and integration tests matching each OS/architecture.

### Mistake 7: Leaving Only `java.base` in a Real App's Runtime

The image may start on simple paths and fail when invoking desktop/JDBC/TLS/locales. **Correct approach:** analyze and test modules/providers; never optimize size ahead of correctness.

### Mistake 8: Not Checking Module Service Bindings on JDK 25+

Auto-generated `jpackage` runtimes changed default service binding in newer JDKs. **Correct approach:** inspect providers and pass `--bind-services` per docs when the app requires them.

### Mistake 9: Confusing `--release 17` with a Java 17 Runtime

`--release` controls the compiler target; the launcher can run on a newer Java runtime. **Correct approach:** inspect the Java runtime version from the **packaged launcher/image**.

### Mistake 10: Hardcoding One Version in App Code and Passing Another to `jpackage`

The About screen can diverge from installer metadata, as seen in the `2.4.0` vs. `2.4.1` demo. **Correct approach:** derive versions from a single build source.

### Mistake 11: Storing Databases/Settings in the Install Directory

Installers may overwrite or delete them during upgrades. **Correct approach:** keep mutable user data outside the app image.

### Mistake 12: Rolling Back Only the Binary After a Schema Migration

Older apps may not read newer data formats. **Correct approach:** schema-versioned migrations and tested backup/restore.

### Mistake 13: Editing a Signed Bundle After Signing

Swapping the runtime or launcher post-signing invalidates signatures. **Correct approach:** finish building before signing the final artifact, verify, and ship.

### Mistake 14: Testing `java -jar` Without Testing the Packaged Launcher

A `jlink`-generated runtime can lack modules/service providers or differ from the JVM on `PATH`. **Correct approach:** smoke-test the actual image on its target OS.

### Mistake 15: Updating the Runtime While Forgetting Third-Party Libraries

Patching the JDK does not fix CVEs in dependencies or app-bundled native libs. **Correct approach:** SBOM, dependency scanning, and release security checks.

### Mistake 16: Updater Trusting Unauthenticated Hashes/Manifests

Attackers can replace both the package and the hash. **Correct approach:** sign metadata and artifacts, verify the trust chain, and block downgrades/replays.

### Mistake 17: Changing Product Identity or Install Scope Without Migration

The new version may install side-by-side, lose shortcuts, or miss user data. **Correct approach:** keep IDs stable and change only via a tested migration plan.

### Mistake 18: Having No Policy for Long-Offline Users

Devices at N-3 may not upgrade cleanly straight to N, leaving vulnerable runtimes active. **Correct approach:** monitor fleet versions and support clear upgrade paths, with security deadlines where appropriate.

## 11. Release Checklist and Exercises

**Pre-distribution checklist:**

- [ ] Approved JDK vendor/build still receives patches; CVEs/JDK advisories reviewed.
- [ ] App version, native package revision, full Java runtime version, and `--release` tracked separately.
- [ ] `jpackage` uses the current `jdk.jpackage` module; no old incubator flags enabled.
- [ ] App UI/About and `--app-version` come from the same release configuration.
- [ ] New runtime built; modules/providers/JNI tested.
- [ ] Native installer has stable identity, valid version, and matches target OS/arch.
- [ ] Packaged launcher executed; runtime `release` file verified.
- [ ] Signing/notarization, artifact hash, and provenance confirmed.
- [ ] Upgrade paths from still-supported versions tested.
- [ ] Data migration tested with backup and rollback paths.
- [ ] Installer/updater handles network loss, missing permissions, and running app instances.
- [ ] Staged rollout, monitoring, emergency stop, and hotfix plan in place.
- [ ] User files/data reside outside the install dir with a clear uninstall policy.
- [ ] All dependencies and runtime components in SBOM or release manifest reviewed.
- [ ] No sensitive information in update manifests or installation logs.

**Exercises:**

1. Explain the differences between `appVersion=2.4.0`, `runtimeVersion=24.0.2`, and `--release 17`.
2. Run `VersionedDesktop.java`, create an `app-image`, and verify `runtimeFeature` from the executable inside the image.
3. Pass `--app-version 2.4.1` while keeping the old JAR: why does the app still print `2.4.0`?
4. Describe the steps to take when your JDK vendor announces a security update affecting the embedded runtime.
5. Design a release manifest containing app version, JDK vendor/build, OS/arch, hash, and commit.
6. Why must Windows `--win-upgrade-uuid` remain stable across updates?
7. Distinguish `--win-update-url` from an updater that verifies signatures.
8. Describe how to create a runtime with `jlink` and check for missing modules.
9. Explain the service bindings change in `jpackage` runtimes for JDK 25+.
10. Create a test matrix for fresh install, N-1→N, downgrade/rollback, and uninstall.
11. When release N has migrated the database and the app rolls back to N-1, what must be handled?
12. Draft a staged rollout policy for a runtime-only release fixing a CVE.
13. For Windows/macOS/Linux, why are separate runners and signing checks needed?
14. If a device has a newer JDK on `PATH` while the `app-image` runs an older runtime, which source should you inspect first?
15. State the risk when an updater downloads a SHA-256 hash and an installer from the same unauthenticated source.

**Guided answers:** (1) three version axes; (2) run the packaged launcher; (3) `jpackage` does not modify the JAR; (4) select patched JDK, rebuild, test, sign, roll out; (5) traceable manifest; (6) stable product upgrade identity; (7) informational URL does not auto-install; (8) full modules/service providers; (9) check `--bind-services` per newer JDK; (10) OS-specific upgrade tests; (11) schema migration/restore; (12) canary + deadline + halt; (13) native packages are not cross-platform; (14) the runtime inside the image; (15) swapping both hash and installer is a supply-chain attack vector.

## 12. Applicable Official References

- **OpenJDK JEP 343 — Packaging Tool (Incubator), Java 14:** https://openjdk.org/jeps/343
- **OpenJDK JEP 392 — Packaging Tool, Java 16:** stabilization of `jdk.jpackage`: https://openjdk.org/jeps/392
- **Oracle Java 25 — jpackage Command Reference:** `--app-version`, `--runtime-image`, package formats, and Windows upgrade URL/UUID: https://docs.oracle.com/en/java/javase/25/docs/specs/man/jpackage.html
- **Oracle Java 26 — Packaging Overview:** target OS builds, embedded runtime, and JDK 25+ service bindings: https://docs.oracle.com/en/java/javase/26/jpackage/packaging-overview.html
- **Oracle Java 26 — Image and Runtime Modifications:** `jlink`, custom runtime images: https://docs.oracle.com/en/java/javase/26/jpackage/image-and-runtime-modifications.html
- **Oracle Java 26 — Manage the Installation:** install directory, shortcuts, license, console: https://docs.oracle.com/en/java/javase/26/jpackage/manage-installation.html
- **Oracle Java 26 — JDK Version-String Format:** runtime feature/update/patch: https://docs.oracle.com/en/java/javase/26/install/version-string-format.html
- **Oracle Java 27 — jpackage Command Reference:** continued API/option documentation on modern JDKs: https://docs.oracle.com/en/java/javase/27/docs/specs/man/jpackage.html

**Key takeaway:** With `jpackage`, **application version**, **embedded Java runtime**, and **compiler target** have independent lifecycles. Patching the runtime of a distributed package requires **rebuilding the runtime and installer**, aligning application/package metadata, preserving upgrade identity, signing/testing native installers, protecting user data, and shipping through a trustworthy update mechanism.