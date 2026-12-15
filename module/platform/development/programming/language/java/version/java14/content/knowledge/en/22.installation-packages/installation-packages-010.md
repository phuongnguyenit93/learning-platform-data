# Rebuilding Installation Packages When Libraries or the Java Runtime Need Patches

## 1. The Problem: Updating Source Does Not Mean Client Machines Are Patched

A Java application packaged with **`jpackage`** normally carries **application code**, **dependency JARs**, a **native launcher**, and a **Java runtime image** inside the same application image. Native installers (`.msi`/`.exe`, `.deb`/`.rpm`, or `.pkg`/`.dmg`) can be built from this image for installation on the corresponding OS.

When a vulnerable library is fixed or the Java runtime receives a security update, **you cannot simply update `pom.xml`, `build.gradle`, or the JDK on a developer workstation and assume users are protected**. Client machines may still execute the old bytes inside the already-shipped package.

**Correct workflow:** identify required patches -> choose fixed artifact/JDK -> rebuild application and dependencies -> prepare clean staging -> recreate application image -> verify launcher + runtime + dependencies -> recreate installer -> test upgrade/rollback -> sign and release the new build.

This lesson belongs to the **Installation Packages** section of the Java 14 module. `jpackage` became an official tool in **JDK 16 (JEP 392)** and remains maintained in modern JDKs. Java examples use **Java 17+**, without preview/incubator features or legacy instructions. Version numbers in this lesson are **illustrative placeholders**; an actual security release must be verified against advisories and vendor builds.

### Learning Objectives

- Understand **why packages must be rebuilt** when dependencies or the bundled runtime change.
- Distinguish `app.jar`, dependency JARs, custom runtimes, application images, installers, and user data.
- Know how to rebuild with `javac`, `jar`, `jlink`, and `jpackage` in their proper roles.
- Verify **which libraries and JDK actually reside inside the new package**, not merely in the source repo.
- Understand versioning, Windows/Linux/macOS upgrade identities, signatures, SBOMs, and rollback.
- Run a Java 17+ example building **two app images** containing two different library versions.

## 2. Artifact Layers That Can Retain Old Components

~~~text
           Source code + build config
                     |
                     v
          Resolve dependency versions
                     |
                     v
          Build / Tests / Main JAR
                     |
                     v
          Clean staging --input folder
          (app.jar + library*.jar + files)
                     |
                 jpackage
                     |
       +-------------+--------------+
       |                            |
       v                            v
 JAR payload                 Java runtime image
 (app + libs)             (jlink or --runtime-image)
       |                            |
       +-------------+--------------+
                     |
                     v
              Application image
         (launcher + app + runtime)
                     |
                     v
           Native installer/package
                     |
                     v
          Install/upgrade on client machine
~~~

| Component | Where does it live? | What to do when patching? |
|---|---|---|
| Main JAR | App payload in `--input` | Rebuild if source/dependency interface changes; verify main class |
| Runtime dependency JAR | `--input` or inside a fat JAR | Pick fixed version, copy/rebuild, and verify no old version remains |
| Bundled Java runtime | Runtime inside the app image | Use a patched JDK to generate a new runtime or supply a new custom runtime |
| Native launcher | OS-specific binary created by `jpackage` | Build a fresh image and run smoke tests |
| Native installer | `msi/exe/deb/rpm/pkg/dmg` | Rebuild from verified image; manage version and upgrade identity |
| User data | Configs, databases, user profiles | Preserve across upgrades; store outside folders overwritten by installer |

**Core takeaway:** updating one upstream input **does not automatically alter released artifacts**. Any report claiming "patched" must state **which package**, **which version**, **which bytes were verified**, and **which devices received the update**.

## 3. When a Dependency/Library Needs a Patch

### 3.1. Identify the Exact Vulnerable Library and Fixed Version

When a vulnerability is discovered, cross-check trustworthy sources:

1. **Artifact name and coordinates** (Maven group/artifact/version if applicable).
2. Affected versions and **fixed version/build** per the security advisory.
3. Whether the vulnerability is reachable in how the application uses the library.
4. Whether the library is a **direct dependency**, **transitive dependency**, nested JAR inside a fat JAR, or manually copied into a folder.
5. Whether API/ABI changes require source updates, recompilation, or data migration.
6. Whether multiple versions of the same library exist on the classpath or inside the image.

Never substitute "higher version is always safer" for checking the advisory: a newer version might not contain the fix yet, or a supported branch might carry a dedicated backported patch.

### 3.2. Update Dependencies and Rebuild

With Maven/Gradle, after updating the dependency version in build configs or lockfiles, run dependency inventory and tests.

Maven example:

~~~bash
mvn dependency:tree
mvn clean verify
~~~

Gradle Wrapper example on Linux/macOS:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew clean test jar
~~~

**These commands are illustrative** and assume the project has the corresponding plugins/tasks and dependency repository access. They do not automatically assemble the complete `--input` folder for `jpackage`; pipelines typically have a dedicated distribution/staging step.

**Do not inspect only `pom.xml` or `build.gradle`.** Check the **resolved `runtimeClasspath`**, SBOM, and the actual files inside the app image. A fat JAR or pre-copied dependency file might still hold the old version even after build config changes.

### 3.3. Use a Fresh Staging Folder for Every Release

Example:

~~~text
release-1.0.1/
├── stage/
│   ├── app.jar
│   ├── dependency-fixed.jar
│   └── assets/
└── out/
    └── PatchDemo/  (app image)
~~~

`stage` is the `--input` directory, while `out` is `--dest`. Never nest output inside input; never pass the whole project root as input, as that can pack source code, test data, caches, or secrets into the installer.

**Why clean staging?** If both `dependency-1.0.0.jar` and `dependency-1.0.1.jar` sit in the payload, the launcher might load the wrong one or hit classpath conflicts. The safe practice is to **build a clean staging folder with approved JARs**, never merely copying new files over old ones.

### 3.4. Why Not Patch JARs Directly Inside the Install Directory?

Manually swapping `library.jar` inside a deployed image does not guarantee:

- The launcher actually loads the replaced file.
- No older version remains inside a fat JAR, cache, or secondary directory.
- Signatures and hashes of the image/installer remain valid.
- The package manager will not restore the old file during a future repair/update.
- Clear rollback and tracking of the installed version.

For typical `jpackage` applications, **rebuilding the image/installer from clean staging** is the standard release path. Custom delta/hotpatch systems require explicit signing, verification, transactions, rollback, and support; `jpackage` alone does not provide in-place JAR patching.

## 4. When the Java Runtime Needs a Patch

### 4.1. Bundled Runtimes Do Not Auto-Update from the OS

A **self-contained application image** carries its own Java runtime. A user updating the JDK in `PATH` or `JAVA_HOME` does not switch the launcher to that JDK.

Per `jpackage` documentation:

- If `--runtime-image` is **omitted**, `jpackage` invokes **`jlink`** to build a runtime from the packaging JDK/configuration.
- If `--runtime-image <directory>` is passed, the tool **copies the specified runtime image** into the application image.
- A runtime image generated from an old JDK **stays old** even after the build environment installs a newer JDK, unless regenerated.

When a JDK security update arrives, pick a valid patched JDK, **rebuild the Java runtime image**, and rebuild the app image/installer. Never just edit the version line in a metadata file.

### 4.2. Distinguish Compiler Target from Runtime Version

~~~bash
javac --release 17 -d classes src/org/example/app/Main.java
~~~

`--release 17` controls compile-time syntax/APIs and **Java 17** bytecode target. It **does not force the runtime inside the app image to be Java 17**. If you run `jpackage` with another JDK, the runtime typically comes from the packaging JDK unless `--runtime-image` is specified.

In an actual test run, Java code was compiled with `--release 17`, yet the bundled runtime generated by **JDK 24.0.2** `jpackage` had metadata:

~~~text
JAVA_VERSION="24.0.2"
~~~

This is a **test-machine observation**, not a recommendation that JDK 24.0.2 is the latest patched or production release. In production, choose a vendor-supported JDK branch and build satisfying the advisory, then read the version **from the final image**.

### 4.3. Inspect the Bundled Runtime, Not the Host JDK

On Windows, the typical app image layout has `runtime/release`:

~~~powershell
Select-String -Path .\dist\PatchDemo\runtime\release -Pattern '^JAVA_VERSION='
~~~

On Linux, the app image layout may place the runtime under `lib/runtime/release`:

~~~bash
grep '^JAVA_VERSION=' dist/PatchDemo/lib/runtime/release
~~~

These paths are **examples**; verify your actual OS/JDK layout. `release` holds the runtime image version. To prove a patch is present, also verify the **vendor build/security advisory**, included modules, and functional tests—never infer all CVEs are fixed merely from the version string.

### 4.4. Custom Runtime Created with `jlink`

**Illustrative** Bash example:

~~~bash
jlink --module-path "$JAVA_HOME/jmods" --add-modules java.base,java.logging --output runtime-patched
jpackage --type app-image --name Demo --input stage --main-jar app.jar --runtime-image runtime-patched --dest dist
~~~

The module list here is **not necessarily sufficient** for a real application. When patching the runtime, re-run `jlink` using the patched JDK and include `java.sql`, `java.desktop`, TLS/crypto providers, native libraries, or whatever modules the app genuinely needs. Never reuse an old `runtime-patched` directory just because its name says "patched."

**Important update in newer JDKs:** starting in **JDK 25**, `jpackage` no longer includes service bindings by default in auto-generated runtime images, unlike earlier JDKs. If your application depends on `ServiceLoader`/provider modules, inspect the module graph when upgrading JDKs. Only add `--jlink-options` and `--bind-services` per the target JDK's documentation when needed, rather than blindly copying old flags without testing.

### 4.5. Do Not Arbitrarily Bump Major Versions

Patches can come from a currently supported JDK branch without requiring a major upgrade. Choose per vendor support/security advisories and app policy. Upgrading major versions requires extra testing for module access, runtime behavior, compatibility, service providers, TLS, locale/timezone, and native integration. Equally, do not cling to an end-of-life runtime with no path to security patches.

## 5. Building a New App Image and a New Installer

### 5.1. New Image from Patched Staging

Windows PowerShell example:

~~~powershell
jpackage --type app-image --name PatchDemo --app-version 1.0.1 --input .\stage-patched --main-jar app.jar --main-class org.example.app.Main --dest .\dist --win-console
~~~

This command is an **example**: it assumes `stage-patched` contains the main JAR and fixed dependencies, and your chosen JDK's `jpackage` is available.

If supplying a pre-built runtime:

~~~powershell
jpackage --type app-image --name PatchDemo --app-version 1.0.1 --input .\stage-patched --main-jar app.jar --main-class org.example.app.Main --runtime-image .\runtime-patched --dest .\dist --win-console
~~~

Here `--runtime-image` is selected **when building the app image**. The runtime folder must be a valid image matching OS/architecture.

### 5.2. New Installer from the Verified App Image

After smoke-testing the new image, build the installer from it:

~~~powershell
jpackage --type msi --name PatchDemo --app-image .\dist\PatchDemo --dest .\installers
~~~

This is a **Windows example** not run in the lab; building an MSI requires compatible Windows installer tools, typically WiX. Linux uses `deb/rpm` and macOS uses `pkg/dmg` with their matching toolchains.

**Critical limitation:** Never pass `--app-image` and `--runtime-image` together when building an installer from an existing image. Oracle documentation explicitly states those two options conflict here. To patch the Java runtime, **build a new image with the new runtime first**, instead of trying to pass `--runtime-image` at the installer step.

### 5.3. Option Distinction Table

| Option | Points to | When used |
|---|---|---|
| `--input` | Folder containing JAR/resource payload | When building an image for a non-modular app |
| `--main-jar` | Main JAR relative to input | When building launcher classpath |
| `--main-class` | Fully qualified main class | When manifest lacks it or to specify explicitly |
| `--runtime-image` | Existing runtime image | When supplying a custom/patched runtime during image build |
| `--type app-image` | App image output type | When creating a new image |
| `--app-image` | Existing application image | When building an installer from that image |
| `--app-version` | Application/package version | When releasing a new version |
| `--dest` | Output folder | When writing image or installer |

**Do not confuse `--type app-image` with `--app-image`**: one selects the output type to generate, the other accepts an already-built image as input.

## 6. Versioning and Upgrade Identity by Operating System

Even a library patch that adds no features must carry a **new app/package version** so users and package managers distinguish the old build from the fixed one. For example:

~~~text
Application:    PatchDemo 1.0.0 -> PatchDemo 1.0.1
Library:        library 1.0.0 -> library 1.0.1
Java runtime:   verified separately by JDK vendor/build
~~~

These three versions are **not the same**. `--app-version 1.0.1` does not indicate the JDK version. The library numbers in the example do not claim an actual CVE patch.

### Windows

`jpackage` supports `--win-upgrade-uuid` for upgrade-linked packages. In a Windows pipeline, maintain a **stable upgrade UUID for the same product line**, increment `--app-version` properly, and test the upgrade path from the previously released installer. Never generate a new random UUID on every build expecting MSI/EXE to recognize it as an update to the same app.

`--win-update-url` only supplies an informational update URL; **it does not become a complete download/verification/patching mechanism**. You need a dedicated update/deployment channel and rollback plan.

### Linux

For the package manager to recognize the new build as an upgrade of the same app, preserve a consistent **package identity**; as needed use `--linux-package-name`, `--app-version`, and `--linux-app-release` (release/revision in `rpm/deb`). Test upgrades on the target distro and maintain valid dependency metadata.

### macOS

For `.app`/`pkg`/`dmg`, maintain a consistent, valid **bundle/package identifier** (e.g., `--mac-package-identifier`), bump version properly, and **re-sign** after replacing JARs/runtime. If distribution requires Apple notarization, complete it per channel policy. A new `.dmg` with the same name does not automatically guarantee a clean upgrade over the old app.

### OS-Specific

`jpackage` generates native launchers/installers for the host OS running it. Do not package an `.exe` on Windows and copy it to Linux expecting it to run. Build and smoke-test independently on each supported OS/architecture.

## 7. Java 17+ Program Illustrating Library Replacement

The example below **does not simulate a real security vulnerability**. It replaces a small library keeping the same API while changing its version label, then **builds two different app images** to prove the new image carries the new library bytes.

### 7.1. Library `VersionInfo.java`

Save at `libsrc/org/example/lib/VersionInfo.java`:

~~~java
package org.example.lib;

public final class VersionInfo {
    private VersionInfo() {}

    public static String label() {
        return "1.0.0";
    }
}
~~~

The new version will return `"1.0.1"`. This is a simple implementation-only change; the `label()` API stays unchanged so the app JAR need not change in this demo. Real dependency updates may require recompiling the app and broader testing.

### 7.2. Application `Main.java`

Save at `appsrc/org/example/app/Main.java`:

~~~java
package org.example.app;

import org.example.lib.VersionInfo;

public class Main {
    public static void main(String[] args) {
        System.out.println("library=" + VersionInfo.label());
        System.out.println("launcher=ok");
    }
}
~~~

The main JAR contains `org.example.app.Main`, depending on `org.example.lib.VersionInfo`, so both `app.jar` and `library.jar` must be in staging.

### 7.3. Complete PowerShell Script (Windows)

The script uses isolated temp folders, creates two library builds, one main JAR, two app images, runs each image's launcher, compares JAR SHA-256 hashes, and reads `runtime/release`. Afterward, all temporary QA files are removed. **Requires `javac`, `jar`, `jpackage` in PATH and write permission in `$env:TEMP`.**

~~~powershell
$ErrorActionPreference = 'Stop'
$root = Join-Path $env:TEMP ('jpackage-patch-qa-' + [Guid]::NewGuid().ToString('N'))
$libSrc = Join-Path $root 'libsrc\org\example\lib'
$appSrc = Join-Path $root 'appsrc\org\example\app'
$appClasses = Join-Path $root 'appclasses'
$lib1Classes = Join-Path $root 'lib1classes'
$lib2Classes = Join-Path $root 'lib2classes'
$stage1 = Join-Path $root 'stage1'
$stage2 = Join-Path $root 'stage2'
$dest1 = Join-Path $root 'out1'
$dest2 = Join-Path $root 'out2'
New-Item -ItemType Directory -Path $libSrc,$appSrc,$appClasses,$lib1Classes,$lib2Classes,$stage1,$stage2,$dest1,$dest2 -Force | Out-Null

try {
    $libCode = @'
package org.example.lib;
public final class VersionInfo {
    private VersionInfo() {}
    public static String label() {
        return "1.0.0";
    }
}
'@
    $appCode = @'
package org.example.app;
import org.example.lib.VersionInfo;
public class Main {
    public static void main(String[] args) {
        System.out.println("library=" + VersionInfo.label());
        System.out.println("launcher=ok");
    }
}
'@
    $libFile = Join-Path $libSrc 'VersionInfo.java'
    $appFile = Join-Path $appSrc 'Main.java'
    $utf8 = New-Object Text.UTF8Encoding($false)
    [IO.File]::WriteAllText($libFile, $libCode, $utf8)
    [IO.File]::WriteAllText($appFile, $appCode, $utf8)

    & javac --release 17 -d $lib1Classes $libFile
    if ($LASTEXITCODE -ne 0) { throw 'library v1 compile failed' }
    & jar --create --file (Join-Path $stage1 'library.jar') -C $lib1Classes .
    if ($LASTEXITCODE -ne 0) { throw 'library v1 jar failed' }
    & javac --release 17 -cp (Join-Path $stage1 'library.jar') -d $appClasses $appFile
    if ($LASTEXITCODE -ne 0) { throw 'app compile failed' }
    & jar --create --file (Join-Path $stage1 'app.jar') --main-class org.example.app.Main -C $appClasses .
    if ($LASTEXITCODE -ne 0) { throw 'app jar failed' }
    & jpackage --type app-image --name PatchDemo --app-version 1.0.0 --input $stage1 --main-jar app.jar --main-class org.example.app.Main --dest $dest1 --win-console
    if ($LASTEXITCODE -ne 0) { throw 'image v1 build failed' }

    Write-Output 'BEFORE_PATCH'
    & (Join-Path $dest1 'PatchDemo\PatchDemo.exe')
    if ($LASTEXITCODE -ne 0) { throw 'image v1 launcher failed' }

    $libCode = $libCode.Replace('"1.0.0"','"1.0.1"')
    [IO.File]::WriteAllText($libFile, $libCode, $utf8)
    & javac --release 17 -d $lib2Classes $libFile
    if ($LASTEXITCODE -ne 0) { throw 'library v2 compile failed' }
    & jar --create --file (Join-Path $stage2 'library.jar') -C $lib2Classes .
    if ($LASTEXITCODE -ne 0) { throw 'library v2 jar failed' }
    Copy-Item -LiteralPath (Join-Path $stage1 'app.jar') -Destination (Join-Path $stage2 'app.jar')
    & jpackage --type app-image --name PatchDemo --app-version 1.0.1 --input $stage2 --main-jar app.jar --main-class org.example.app.Main --dest $dest2 --win-console
    if ($LASTEXITCODE -ne 0) { throw 'image v2 build failed' }

    Write-Output 'AFTER_PATCH'
    & (Join-Path $dest2 'PatchDemo\PatchDemo.exe')
    if ($LASTEXITCODE -ne 0) { throw 'image v2 launcher failed' }

    $oldHash = (Get-FileHash (Join-Path $stage1 'library.jar')).Hash
    $newHash = (Get-FileHash (Join-Path $stage2 'library.jar')).Hash
    Write-Output ('PATCHED_JAR_HASH_CHANGED=' + ($oldHash -ne $newHash))
    $releaseFile = Join-Path $dest2 'PatchDemo\runtime\release'
    if (Test-Path -LiteralPath $releaseFile) {
        $line = Get-Content -LiteralPath $releaseFile | Where-Object { $_ -match '^JAVA_VERSION=' } | Select-Object -First 1
        Write-Output ('BUNDLED_RUNTIME_RELEASE=' + $line)
    } else {
        Write-Output 'BUNDLED_RUNTIME_RELEASE=not-found'
    }
} finally {
    Remove-Item -LiteralPath $root -Recurse -Force -ErrorAction SilentlyContinue
}
~~~

Each command in this script runs on a single line, **without relying on PowerShell line continuation**. The compiler uses `--release 17`. `jpackage` creates a **Windows** image, not an MSI; the goal is to verify that the library was replaced cleanly upon rebuild.

### 7.4. Actual Tested Stdout Output

On a test machine using JDK 24.0.2 for `jpackage`:

~~~text
BEFORE_PATCH
library=1.0.0
launcher=ok
AFTER_PATCH
library=1.0.1
launcher=ok
PATCHED_JAR_HASH_CHANGED=True
BUNDLED_RUNTIME_RELEASE=JAVA_VERSION="24.0.2"
~~~

**Note:** The `BUNDLED_RUNTIME_RELEASE` line depends on the machine's JDK and image layout. Elsewhere, the version may differ or the script may print `not-found` if `release` sits in another path. The remaining lines confirm the two JARs and two launchers behave differently after swapping the library in the demo.

### 7.5. Breakdown of Each Piece of Evidence

1. `BEFORE_PATCH` and `library=1.0.0`: the first image genuinely loaded the original library.
2. `AFTER_PATCH` and `library=1.0.1`: the second image loaded the library rebuilt in clean staging.
3. `PATCHED_JAR_HASH_CHANGED=True`: the bytes of the two libraries differ. **Different hashes alone do not prove a CVE was fixed.**
4. `BUNDLED_RUNTIME_RELEASE=...`: reads metadata from the runtime **inside the new image**, not the host's `java -version`.
5. Both images used the same packaging JDK: the example proves **library patching**, without pretending to patch the JDK. To patch the JDK, select a new build and repeat the `jpackage/jlink` workflow.

**In production, do not copy `app.jar` verbatim by default** if the new library alters APIs/ABIs, behavior, or requires a fresh build. Always rebuild and test the full application, especially with transitive dependencies.

## 8. Verifying the Final Artifact

Checking code or dependency lockfiles alone is not enough. To confirm the installer actually contains the patch, use a verification matrix:

| Item | How to verify | What is insufficient |
|---|---|---|
| Dependency updated | SBOM, runtime classpath, JAR hash/version inside image | Looking only at version in `pom.xml` |
| Old JAR eliminated | Inspect staging + image, fat JARs, duplicate dependencies | Deleting only one visible JAR file |
| Runtime updated | `runtime/release`, vendor build ID, and advisory | Running `java -version` on the build host |
| App still runs | Smoke test launcher in app image | Seeing only `javac` PASS |
| Installer contains new image | Verify package payload/version/provenance | Simply having installer build succeed |
| Version / upgrade identity | `--app-version`, package name, OS-specific UUID/identifier | Renaming only the installer file |
| Signing and integrity | Verify signature, SHA-256, SBOM, attestation | Hashing only source code |
| Zero data loss on upgrade | Test over real prior production version with sample config/DB | Testing fresh install only |
| Rollback feasible | Test reverting to prior build with matching data and migrations | Keeping only the old installer binary |

### Comparing SHA-256 Before and After Packaging

Windows PowerShell:

~~~powershell
Get-FileHash -Algorithm SHA256 .\stage-patched\library.jar
Get-FileHash -Algorithm SHA256 .\dist\PatchDemo\app\library.jar
~~~

The image path above is a **typical Windows layout**; inspect your actual layout. If the JAR is copied unmodified, staged hash and in-image hash match. If the pipeline transforms artifacts post-build, verify against that transformation rather than guessing from file names.

An **SBOM (Software Bill of Materials)** should list bundled components, including direct/transitive Java libraries and runtime details. To confirm a CVE fix, cross-check advisories and scan the **final package**, rather than treating a changed hash as sole proof.

### Minimum Release Provenance

Record metadata:

- Source revision/commit and CI build ID.
- Application/package version.
- JDK vendor/version/build and OS/architecture used to generate the runtime.
- Dependency lockfile and SBOM with resolved real versions.
- SHA-256 of the released image/installer.
- Unit/integration/smoke/upgrade test results.
- Code signing/notarization status if applicable.
- Addressed advisory or issue, release notes, and rollback instructions.

**Do not expect every build from identical sources to share the same hash** without reproducible-build setup: timestamps and metadata inside JARs/installers can vary. Ensure **a chosen release artifact** has a deterministic hash tracked across distribution points.

## 9. Testing Upgrades and Rollback Before Rollout

A healthy app image does not prove existing installations can upgrade safely. Testing should cover:

1. **Fresh install:** new installer on a clean OS.
2. **Upgrade:** install an actual prior production version, add sample data, then install the new version.
3. **Preserve user data:** valuable configs, databases, and caches are not wiped accidentally.
4. **Launcher/shortcuts/services:** after upgrade, point to the new app and runtime.
5. **No old library left behind:** confirm no vulnerable JAR loads in the deployed payload.
6. **Real runtime:** read metadata inside the installed target, not only the build artifact.
7. **Failure paths:** full disk, low permissions, running application, failed package rollback.
8. **Migration:** if schema changed, explicitly address backward compatibility with prior version's data.
9. **Rollout monitoring:** adoption rate, crash/startup errors, support channels.

**Never assume downgrades are always safe.** Many installers forbid version downgrades, and data migrated to a new schema may be unreadable by the older app. A rollback plan must cover **both code and data**, while retaining verified older artifacts.

**Data storage location:** never store persistent user data inside `app`/`runtime` folders that the installer can overwrite. Use OS/user-profile app data paths or external databases with proper backups and migrations.

## 10. Common Mistakes and Fixes

| Mistake | Risk | Remediation |
|---|---|---|
| Updating dependency in source while shipping old installer | Clients stay vulnerable | Rebuild staging, image, and installer |
| Reusing staging with stale JARs | Classpath may load unpatched version | Clean staging and inspect runtime payload |
| Reusing a fat JAR containing vulnerable dependencies | Still holds old code despite external JAR | Rebuild fat JAR and scan final artifact |
| Updating build host JDK yet reusing old `--runtime-image` | Bundled Java runtime stays unpatched | Regenerate custom runtime with patched JDK |
| Relying on `javac --release 17` to determine runtime version | Confuses bytecode target with runtime | Read runtime metadata inside the image |
| Editing only `runtime/release` | Does not change Java runtime bytes | Rebuild using patched JDK |
| Combining `--app-image` and `--runtime-image` in installer build | Mutually exclusive options | Update runtime before building image |
| Bumping only `--app-version` | New metadata wrapping old payload | Verify JAR/runtime hashes and launcher |
| Forgetting to bump package version | Upgrade fails to recognize newer version | Use valid versioning and test installs |
| Changing Windows Upgrade UUID every build | Package may be treated as separate product | Use a stable UUID and test upgrades |
| Assuming `--win-update-url` auto-updates software | Clients never automatically pull patches | Build a real update channel |
| Building installer from pre-patch image | Installer still carries old runtime/libs | Verify image path and provenance |
| Testing only inside the IDE | Misses launcher/classpath/module bugs | Run the packaged image |
| Skipping re-signing after editing app image files | Signature becomes invalid | Sign complete artifact after rebuild |
| Shipping Windows image to Linux/macOS | Native launcher is incompatible | Package separately per OS/architecture |
| Skipping ABI checks after dependency update | `NoSuchMethodError`, runtime crashes | Recompile, test, and check compatibility |
| Storing database inside install folder | Data lost during upgrades | Separate user data and design migrations |
| Discarding rollback artifacts | Hard to recover from regressions | Retain prior build, backups, and restore steps |
| Treating changed hash as CVE-fix proof | Unsupported conclusion | Advisory + version/build + SBOM scan |
| Using an unsupported JDK | No new security patches available | Pick a vendor-supported branch per policy |

## 11. Recommended CI/CD Workflow

~~~text
Security advisory / Bug fix
             |
             v
Resolve patched dependency / JDK
             |
             v
Update lockfiles, dependency tree, SBOM
             |
             v
Build / Unit / Integration tests
             |
             v
Fresh staging with runtime dependencies
             |
             v
jpackage --type app-image
             |
             v
Verify embedded JARs and runtime/release
             |
             v
Run native launcher smoke tests
             |
             v
Build native installer for target OS
             |
             v
Upgrade tests and user data checks
             |
             v
Signing / notarization / SHA-256
             |
             v
Release notes, rollout, monitoring
             |
             v
Rollback if needed
~~~

### Minimum CI Controls

- **Pinned JDK toolchain** per selected build, avoiding silent drift between runs.
- **Pinned/inventoried dependency versions**, preventing unreviewed transitive pulls.
- **Fresh staging per release**, carrying nothing over from prior builds.
- **Artifact verification** on the actual output image/installer.
- **OS-specific runners** matching Windows/Linux/macOS targets.
- **Signing after finalizing the artifact**, avoiding post-sign modifications.
- **Rollout and rollback mechanisms**, never stopping at `jpackage exit 0`.

Watch out when upgrading JDKs: never rely solely on compile PASS; runtime/module-graph changes can affect `ServiceLoader`, TLS, JNI, locale, or native dependencies. Smoke-test the real launcher and critical features.

## 12. Patch Release Checklist

- [ ] Vulnerable library/JDK version and fixed version confirmed against advisory.
- [ ] All direct, transitive, shaded/nested dependencies checked.
- [ ] Clean build and staging with zero stale vulnerable JARs left behind.
- [ ] Runtime built from an updated JDK or regenerated custom runtime.
- [ ] `runtime/release` inside the image matches target vendor/build.
- [ ] Image retains all modules/providers/native capabilities needed by the app.
- [ ] App JAR, library JARs, and resources placed in proper paths/classpath.
- [ ] Package `--app-version` incremented validly.
- [ ] Windows Upgrade UUID / Linux package identity / macOS identifier preserved for upgrades.
- [ ] App image rebuilt and native launcher tested.
- [ ] Installer generated **from the new image**, not an old one.
- [ ] SBOM and final artifact SHA-256/provenance recorded.
- [ ] Installer signed and notarized if required.
- [ ] Fresh install, upgrade from prior build, and data retention tested.
- [ ] Rollback artifact and database/config migration plan ready.
- [ ] Release notes published and patch adoption monitored.

## 13. Self-Check

**Question 1.** You updated the JDK on a user's Windows machine, yet the app runs via an app image containing a bundled runtime. Is the bundled runtime patched automatically?  
**Answer:** No. Self-contained launchers normally use their bundled runtime. You must rebuild the runtime/app image/installer with the patched JDK and distribute it to clients.

**Question 2.** Does `--app-version 1.0.1` mean the Java runtime is Java 1.0.1?  
**Answer:** No. That is the application/package version. Dependency versions and the bundled Java runtime version are separate properties to verify independently.

**Question 3.** Does `javac --release 17` force `jpackage` to bundle a Java 17 runtime?  
**Answer:** No. `--release` picks bytecode/API target, while the runtime comes from the packaging JDK or `--runtime-image`.

**Question 4.** Why create fresh staging after updating a dependency?  
**Answer:** To prevent an old JAR from sitting beside the patched JAR, getting accidentally packaged into the image, or loading onto the classpath unexpectedly.

**Question 5.** To swap the Java runtime in an installer built from an existing app image, can you pass `--app-image old-image --runtime-image new-runtime` together?  
**Answer:** No. Build a **new app image** containing the new runtime first, then build the installer from that image.

**Question 6.** In the demo, the app JAR did not change, yet the v2 launcher printed `library=1.0.1`. Why?  
**Answer:** The library API stayed the same, while the library in `stage2/library.jar` held the new implementation. Image v2 carried the new library bytes. For real libraries with API/ABI changes, rebuild and retest the app.

**Question 7.** Does a new hash differing from the old hash prove a CVE is fixed?  
**Answer:** No. It only proves the binary bytes differ. Verify the fixed version against the advisory and scan the final artifact.

**Question 8.** Why should `--win-upgrade-uuid` not change on every Windows release?  
**Answer:** A stable UUID lets the system recognize packages as the same upgrade line. Changing it arbitrarily may prevent the installer from replacing the prior build; always test real upgrades.

**Question 9.** Why should user data not sit inside the app image directory?  
**Answer:** Installers can replace the install directory during upgrades. User data belongs in a separate location with backup and migration policies.

**Question 10.** After a minor/patch JDK update, is running only unit tests enough?  
**Answer:** No. Verify the actual runtime image, service/module providers, launcher, and platform-specific install/upgrade behavior.

**Question 11.** If the app image was built with a patched JDK, yet the installer passed `--app-image` pointing to an old image, is the release patched?  
**Answer:** You cannot conclude that. The installer may still carry the old runtime/JARs; the pipeline must verify provenance and final payload.

**Question 12.** Why test rollback when a release is strictly a security patch?  
**Answer:** Patches can still introduce regressions or incompatible migrations. Rollback planning must cover both installer behavior and modified data.

## 14. Official References

- [Oracle Java SE 25 — jpackage Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jpackage.html): `--app-version`, `--runtime-image`, `--app-image`, `--win-upgrade-uuid`, `--linux-app-release`.
- [Oracle Java SE 25 — Packaging Overview](https://docs.oracle.com/en/java/javase/25/jpackage/packaging-overview.html): Java runtime in app images and service binding changes starting in JDK 25.
- [Oracle Java SE 25 — Image and Runtime Modifications](https://docs.oracle.com/en/java/javase/25/jpackage/image-and-runtime-modifications.html): creating runtimes with `jlink`, building installers from app images, and conflicting option pairs.
- [Oracle Java SE 25 — Basic Packaging](https://docs.oracle.com/en/java/javase/25/jpackage/basic-packaging.html): app version, OS-specific outputs, and bundled runtime.
- [Oracle Java SE 25 — Manage the Installation](https://docs.oracle.com/en/java/javase/25/jpackage/manage-installation.html): install choices and installer options.
- [Oracle Java SE 26 — Packaging Tool User's Guide](https://docs.oracle.com/en/java/javase/26/jpackage/index.html): reference documentation for the tool on newer JDKs.
- [OpenJDK JEP 392 — Packaging Tool](https://openjdk.org/jeps/392): `jpackage` official since JDK 16.
- [Oracle Java SE 17 — jlink](https://docs.oracle.com/en/java/javase/17/docs/specs/man/jlink.html): creating a runtime image with an explicit module list.

**Remember:** **A patch is only delivered when the updated dependency or Java runtime has been packaged inside a new application image and installer that actually reach user machines.** Use clean staging, a supported updated JDK, verify JARs/runtime inside the image, manage versions/upgrade identities, sign, and test fresh install, upgrade, and rollback before releasing.