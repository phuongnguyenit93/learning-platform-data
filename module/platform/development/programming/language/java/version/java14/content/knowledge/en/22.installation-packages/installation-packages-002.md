# Creating an Installer Package from a Verified Application Image with jpackage

> **Context:** Java 14 -> *Installation Packages* -> **Creating a package from a verified app image**. `jpackage` was in an incubating state in JDK 14–15, but became an official tool starting in **JDK 16 (JEP 392)**. This lesson applies to **modern JDK 17+**, using still-supported `jpackage` APIs and commands. It focuses on the workflow **build image -> test-run and lock down image -> create installer from that exact image**, without using legacy incubator syntax.

## 1. Goals and Why Two Stages Are Needed

When packaging a Java application for distribution, these two tasks have **different** purposes:

1. **Create and verify the application image:** verify whether the launcher, JAR/modules, JVM configuration, resource files, native libraries, and bundled Java runtime work properly.
2. **Create a native installer from that application image:** place the confirmed application tree into an OS-specific installation format (MSI/EXE, DEB/RPM, DMG/PKG), then test installation, upgrade, and uninstallation.

`jpackage` provides **`--type app-image`** for stage 1 and **`--app-image <path>`** for stage 2. They are **not the same option**.

~~~text
Java code / JAR / modules
          |
          v
jpackage --type app-image
          |
          v
Application image (launcher + app + runtime)
          |
          +--> Run launcher, smoke tests, config, modules, permissions
          |
          +--> Controlled edits if needed
          |         |
          |         +--> re-run checks after edits
          v
VERIFIED image, frozen contents
          |
          v
jpackage --type <native-installer> --app-image <image> --name <name>
          |
          v
Installer (MSI/EXE, DEB/RPM, DMG/PKG)
          |
          v
Test install/run/upgrade/uninstall on target OS
~~~

**Key point:** regenerating the installer from a verified image prevents a pipeline from accidentally **rebuilding the application image from different input sources** during installer creation. However, **installer success** must still be verified separately; a working image does not automatically prove that install/uninstall workflows, shortcuts, permissions, or code signing work.

## 2. Distinguishing Three Easily Confused Options

| Option | Purpose | Which stage is it used in? |
| --- | --- | --- |
| `--type app-image` | Instructs `jpackage` to **create an application image tree** instead of an installer | Stage 1 |
| `--app-image <directory>` | Specifies an **existing application image** to create an installable package; on macOS also supports signing mode per docs | Stage 2 |
| `--runtime-image <directory>` | Supplies a **Java runtime image** created with `jlink` or a suitable tool | When creating the initial app-image, **never combined with `--app-image`** |

### 2.1. `--name` Is Required When Building a Package from an Image

According to Oracle JDK 25 guidance, when using `--app-image` to create an installer from an existing application image, **`--name`** must be passed.

For example, from an image named `ImageCheck` on Windows:

~~~powershell
jpackage --type msi --name ImageCheck --app-image .\build\images\ImageCheck --dest .\build\installers
~~~

The name `ImageCheck` should be chosen deliberately and remain consistent with the image, launcher, versioning, and upgrade policy. Do not assume `--app-image` eliminates the requirement to specify the application name.

### 2.2. Do Not Combine `--app-image` with `--runtime-image`

The two options are **mutually exclusive** per Oracle guidance:

~~~text
Error: Mutually exclusive options [--runtime-image] and [--app-image]
~~~

Because `--app-image` points to **the entire application already including a runtime**. If you want to change the runtime, **recreate the image in stage 1 with the new runtime**, re-run smoke tests, and only then use that image to build the installer. You cannot "inject" another runtime by adding `--runtime-image` to the stage 2 command.

### 2.3. Do Not Confuse with Direct Packaging from a JAR

~~~bash
# Go straight from JAR to installer, skipping the verified image step:
jpackage --type deb --name SampleApp --input build/input --main-jar sample.jar

# Use a previously built/tested application image:
jpackage --type deb --name SampleApp --app-image build/images/SampleApp
~~~

The two lines above are **syntax examples for Linux**, not standalone runnable commands without preparing `sample.jar`/image and native DEB tools. The first line lets `jpackage` create the image during packaging. The second **reuses an existing image**.

**Rule:** when using `--app-image`, do not continue assuming `--input`, `--main-jar`, `--main-class`, `--module`, or `--jlink-options` from the image-creation run will be re-executed. Launcher/runtime contents must be established and verified in **stage 1**. Avoid mixing the two packaging modes.

## 3. What Does an App-Image Contain and What Needs Verification?

An image created by `jpackage --type app-image` typically contains:

| Operating System | Example image path | Main components |
| --- | --- | --- |
| Windows | `build/images/ImageCheck/` | `ImageCheck.exe`, `app/`, `runtime/` |
| Linux | `build/images/ImageCheck/` | `bin/ImageCheck`, `lib/app/`, `lib/runtime/` |
| macOS | `build/images/ImageCheck.app/` | `Contents/MacOS/ImageCheck`, `Contents/app/`, `Contents/runtime/` |

Exact structure and internal file names may vary across JDK versions; do not manually edit tool-generated files without understanding the launcher/runtime contract.

Checks to complete **before calling `--app-image` in stage 2**:

1. **The launcher actually starts.** Run the executable inside the image, check the exit code and critical tasks; do not just check that the directory exists.
2. **The bundled runtime is appropriate.** Check Java modules, service providers, and TLS/JDBC/desktop modules if applicable; do not assume `javac --release 17` makes the image contain Java 17 if the builder is a newer JDK.
3. **Resources and dependencies are complete.** Default config files, localization, icons, licenses, JNI/native libraries, and files loaded via relative paths.
4. **No JDK installation required on user machines.** Test on a clean environment to confirm the launcher truly uses the bundled runtime; a developer machine with a JDK installed is not proof.
5. **OS/architecture matches.** A Windows image is not a Linux image; a macOS x64 image does not automatically run on every ARM64 machine.
6. **Security.** Do not embed tokens, API keys, passwords, or private signing keys in the image. Verify executable permissions and artifact integrity.
7. **Post-test changes.** If files are added, launcher config is modified, JVM options change, or the JAR/runtime is replaced, the "verified" status is no longer automatically valid; **re-run tests and freeze the new image**.

**Do not distribute an image solely because `jpackage` exited with code 0.** Run at least one representative smoke test, especially for applications with a GUI, JNI, or `ServiceLoader`.

## 4. Runnable Java 17+ Example to Create and Verify an Image

Create a small program to isolate toolchain errors from real application bugs. Save the file **`ImageCheck.java`**:

~~~java
public class ImageCheck {
    public static void main(String[] args) {
        System.out.println("VERIFIED_IMAGE_OK");
    }
}
~~~

Compile and package into a JAR with JDK 17+:

~~~bash
javac --release 17 ImageCheck.java
jar --create --file image-check.jar ImageCheck.class
java ImageCheck
~~~

**Output from running the Java program directly:**

~~~text
VERIFIED_IMAGE_OK
~~~

This is a complete Java program with no dependencies outside the JDK. When creating the `app-image` afterward, place the JAR in `--input` and specify `--main-class ImageCheck`; this JAR does not need `Main-Class` in its manifest because it is passed explicitly.

### 4.1. Windows PowerShell: Create and Verify the Image

Assuming you are in the directory containing `ImageCheck.java`:

~~~powershell
New-Item -ItemType Directory -Force -Path .\build\classes, .\build\input, .\build\images, .\build\installers | Out-Null

javac --release 17 -d .\build\classes .\ImageCheck.java
jar --create --file .\build\input\image-check.jar -C .\build\classes .

jpackage --type app-image --name ImageCheck --app-version 1.0 --input .\build\input --main-jar image-check.jar --main-class ImageCheck --dest .\build\images --win-console

Test-Path .\build\images\ImageCheck\ImageCheck.exe
Test-Path .\build\images\ImageCheck\runtime
& .\build\images\ImageCheck\ImageCheck.exe
$LASTEXITCODE
~~~

**Stdout from the Java launcher alone**:

~~~text
VERIFIED_IMAGE_OK
~~~

The `$LASTEXITCODE` value after running the launcher must be `0` when the program succeeds. `--win-console` allows console applications to print output to the console; it is not needed for every GUI application. `Test-Path` only confirms existence and **does not replace running the launcher**.

**Actual verification:** this program and equivalent commands were run on Windows with JDK 24; the app-image contained the launcher, configuration files, and runtime, and the launcher printed `VERIFIED_IMAGE_OK` with exit code `0`. That verifies the image stage, **not** the native installer yet.

### 4.2. Linux Bash: Create the Image and Run the Launcher

~~~bash
mkdir -p build/classes build/input build/images build/installers

javac --release 17 -d build/classes ImageCheck.java
jar --create --file build/input/image-check.jar -C build/classes .

jpackage --type app-image --name ImageCheck --app-version 1.0 \
  --input build/input --main-jar image-check.jar \
  --main-class ImageCheck --dest build/images

test -x build/images/ImageCheck/bin/ImageCheck
./build/images/ImageCheck/bin/ImageCheck
echo $?
~~~

If successful, the launcher prints `VERIFIED_IMAGE_OK` and `echo $?` returns `0`. This example requires **JDK, Linux, and appropriate system libraries**; Linux commands cannot be run directly in PowerShell.

### 4.3. macOS Terminal: Create `.app` and Run the Launcher

~~~bash
mkdir -p build/classes build/input build/images build/installers

javac --release 17 -d build/classes ImageCheck.java
jar --create --file build/input/image-check.jar -C build/classes .

jpackage --type app-image --name ImageCheck --app-version 1.0 \
  --input build/input --main-jar image-check.jar \
  --main-class ImageCheck --dest build/images

test -x build/images/ImageCheck.app/Contents/MacOS/ImageCheck
./build/images/ImageCheck.app/Contents/MacOS/ImageCheck
echo $?
~~~

The launcher from Terminal prints `VERIFIED_IMAGE_OK`; exit code is `0` on success. If the bundle needs signing/notarization or special app resources, test those requirements before actual release.

### Important Notes About the Sample Scripts

- Run **only the commands for the operating system you are using**.
- Use a **fresh output directory**. If `build/images/ImageCheck` or `ImageCheck.app` already exists, `jpackage` may refuse to recreate it; do not arbitrarily delete old artifacts.
- The JAR is pulled from `build/input` during image creation; **stage 2 does not need the JAR specified again**.
- `--app-version 1.0` is set when creating the image; verify versioning and upgrades per your release policy. Do not change the version on the installer without testing upgrade compatibility.
- Test real launch methods, not just `System.out.println`; the example is intentionally minimal to demonstrate the two-stage workflow.

## 5. Creating an Installer from the **Verified Image**

After **successfully running the launcher and locking down the image contents**, use **`--app-image`** along with `--type` for the proper native format. Only use installer tools for the **platform doing the build**.

### 5.1. Windows: EXE or MSI

On Windows, `--type msi` and `--type exe` require a **WiX Toolset** compatible with the builder JDK.

~~~powershell
# Check WiX CLI. WiX v3 typically has candle/light;
# WiX v4/v5 has the wix CLI.
Get-Command wix, candle, light -ErrorAction SilentlyContinue |
    Select-Object Name, Source

# Only run when WiX is available and the image is verified:
jpackage --type msi --name ImageCheck --app-image .\build\images\ImageCheck --dest .\build\installers --win-menu --win-shortcut --verbose

# An EXE installer can be built in a separate run:
# jpackage --type exe --name ImageCheck --app-image .\build\images\ImageCheck --dest .\build\installers --verbose
~~~

**Characteristics:** the installer uses the **entire pre-built image** and does not recompile Java classes. `--win-menu` and `--win-shortcut` are **installer** options that create Start Menu/shortcut entries; they do not replace testing the launcher in the image. `--verbose` helps analyze packaging errors.

**Actual test scenario:** on Windows JDK 24, the example image built and ran successfully, but `jpackage --type msi --app-image ...` **could not create an MSI** because **neither WiX v3 `candle.exe`/`light.exe` nor WiX v4/v5 `wix.exe` was found**. This is a missing native installer tool error, **not a Java code or app-image error**. Do not mark "installer build PASS" in that environment until a compatible WiX is installed/configured and runs successfully.

WiX compatibility depends on the JDK version: **JDK 24+** supports WiX 3/4/5; older JDK toolchains like 17/21 should not be assumed to work with WiX 5. Check the exact release notes for the JDK you are using. Do not distribute EXE/MSI without checking code signing and Windows trust policies if required by the product.

### 5.2. Linux: DEB or RPM

When running `jpackage` on Linux with `dpkg-deb`/`fakeroot` (DEB) or `rpmbuild` (RPM), you can use:

~~~bash
# On Debian/Ubuntu-compatible Linux:
command -v dpkg-deb
command -v fakeroot

jpackage --type deb --name ImageCheck \
  --app-image build/images/ImageCheck \
  --linux-package-name imagecheck \
  --dest build/installers --verbose

# On suitable Linux/RPM toolchain, run separately:
# jpackage --type rpm --name ImageCheck \
#   --app-image build/images/ImageCheck \
#   --linux-package-name imagecheck --dest build/installers
~~~

`--linux-package-name imagecheck` specifies the package name per Linux packaging conventions; `--name ImageCheck` still identifies the application per the image metadata. Only build formats supported by your distro and toolchain. DEB/RPM installers must be tested via the package manager on the target distro, since install paths, permissions, and runtime dependencies may differ from the build machine.

### 5.3. macOS: DMG or PKG

With the verified app-image `build/images/ImageCheck.app`:

~~~bash
# On macOS with appropriate packaging tools:
command -v hdiutil
command -v pkgbuild

jpackage --type dmg --name ImageCheck \
  --app-image build/images/ImageCheck.app \
  --dest build/installers --verbose

# Or create a PKG in a separate run:
# jpackage --type pkg --name ImageCheck \
#   --app-image build/images/ImageCheck.app \
#   --dest build/installers
~~~

Signing and notarization are **additional steps when required by the distribution channel**, and do not happen automatically just because you have a `.dmg` or `.pkg`. Oracle provides a special mode to **sign an app-image on macOS** with `jpackage --type app-image --app-image ... --mac-sign`; this is not an installer-creation command and has a very restricted set of allowed options. If you sign/modify an app-image, re-verify integrity and the launcher after the change.

### 5.4. No Cross-OS Building

| Machine running `jpackage` | Can create native formats | Cannot create directly with `jpackage` |
| --- | --- | --- |
| Windows | `exe`, `msi` | Linux DEB/RPM, macOS DMG/PKG |
| Linux | `deb`, `rpm` | Windows EXE/MSI, macOS DMG/PKG |
| macOS | `dmg`, `pkg` | Windows EXE/MSI, Linux DEB/RPM |

CI needs runners of the **matching OS** (and matching architecture) for each artifact. A Linux container on a Windows host is still a Linux environment for `jpackage` inside the container.

## 6. Ensuring the Installer Uses the **Exact** Verified Image

### 6.1. Identifying Release-Approved Artifacts

To avoid the "tested image A, packaged image B" scenario, each build should pin:

- **Application name / version / platform / architecture**.
- **Path to the verified image** and a **separate** installer output path.
- **Commit, JDK version, build job ID**, or suitable identifying label.
- **Checksum or manifest** of the artifact (if supply-chain control is needed) and launcher test results.
- List of intentional edits made to the image (resources, launcher config, runtime) and re-test results.

Do not modify image files **after freezing QA** and still call it a verified image. If configuration changes or signing alters the bytes, update the artifact identity and re-verify.

### 6.2. Difference Between Launcher Testing and Installer Testing

| Check type | Image stage | Installer stage |
| --- | --- | --- |
| Launcher file exists and starts | **Yes** | Yes, but re-verify after install |
| Bundled Java runtime has needed modules | **Yes** | Confirm unchanged/intact after packaging |
| Config files / JAR / resources | **Yes** | Confirm payload is installed properly |
| Installation via UI or package manager | No, because app-image is not an installer | **Yes** |
| Shortcut, file association, menu creation | Cannot conclude from launcher | **Yes** |
| Install permissions and runtime permissions | Only checks current image permissions | **Yes** on clean machine / standard user |
| Upgrade from previous version | Not verified by smoke test | **Yes** |
| Uninstallation and cleanup | Not part of app-image | **Yes** |
| Signing / notarization / trust | May be needed when signing image | Re-verify on the distributed artifact |

**Lesson:** `jpackage --app-image` wraps a prepared image into an installer, but **does not issue a "quality certificate" for the installer**. Image testing and installer testing are two distinct layers of evidence.

### 6.3. Scope of Image Reuse

When using `--app-image`, `jpackage` does not need to rebuild `--input` or re-run the program compiler. This is the core benefit once the image is well tested. However, the installer can still customize **metadata, install destination, menus, license, signing, and install scripts** via packaging options, making the installed result different from a simple image copy.

Do not treat `--app-image` as a digital signature seal, an immutable content lock, or automatic checksum verification. Those controls belong to the CI/release process.

## 7. Handling App-Image Changes Between the Two Stages

Oracle allows **modifying the application image** before building the installer. Legitimate reasons include:

- Adding supplementary resources or configuration with the application.
- Planned launcher configuration changes (only if you understand the corresponding format and version).
- Replacing or customizing the runtime so the application has sufficient modules/services.
- Rearranging certain payload files per deployment requirements.

**Safe workflow:**

1. Build the initial image from pinned sources and JDK.
2. Make documented changes; avoid injecting secrets or temporary files.
3. Re-test the launcher **after changes**, especially features needing Java modules, reflection, `ServiceLoader`, or native libraries.
4. Freeze the artifact version; do not let the installer stage pick up a different image.
5. Run `jpackage --app-image ... --name ...` to create the native installer.
6. Test the installer and installed payload.

**Replacing the runtime:** avoid passing `--runtime-image` together with `--app-image` during the installer build — **it is forbidden**. If a custom runtime is needed, create it with `jlink`/a compatible JDK and pass `--runtime-image` when **creating the initial app-image**, then re-run checks. Starting with JDK 25+, the runtime auto-generated by `jpackage` has changes regarding service bindings; you must verify sufficient real providers on the image, not just look at a build-success message.

**Do not arbitrarily modify binary launchers**: internal binaries/metadata generated by the JDK can change; a "verified" image must be kept intact or re-tested after any change.

## 8. Troubleshooting: Broken Image or Missing Native Packager?

| Symptom | Stage / likelihood | Proper check |
| --- | --- | --- |
| `jpackage` not on PATH | JDK preflight | `java --version`, `javac --version`, `jpackage --version`, `JAVA_HOME` |
| `--type app-image` fails due to missing JAR/main class | Image stage | `--input`, `--main-jar`, `--main-class`, module paths |
| Image has launcher but launcher does not run | Image failed QA | Runtime/modules, config, OS/architecture, missing files |
| `--app-image` reports invalid path | Installer stage | Point to the **exact image directory**; macOS must point to the `.app` bundle |
| Adding `--runtime-image` with `--app-image` causes error | Invalid installer config | Do not combine the two options; rebuild image with the right runtime |
| `--name` omitted when using `--app-image` | Missing required parameter | Set `--name` to match the application name of the image |
| Windows MSI/EXE error "cannot find WiX tools" | Native installer toolchain | Install/configure WiX matching JDK version; image may already PASS |
| Linux DEB/RPM tools error | Native installer | Check `dpkg-deb`/`fakeroot`/`rpmbuild` per distro |
| macOS DMG/PKG/signing error | Native packager / signing | Check `hdiutil`/`pkgbuild`/`xcode-select`/certificate |
| MSI/PKG/DEB builds fine but installed app won't open | Post-install check | Test on clean machine, logs, runtime paths, permissions |
| Installer built from image modified after QA | "Verified" image is no longer valid | Re-run smoke tests, lock hash/version again |
| CI builds image on one OS, installer on another | Cross-packaging unsupported | Build image and installer on target OS |
| Built image with JDK 24 and `--release 17`, assumed runtime is JDK 17 | Confused compile target with bundled runtime | Inspect image's runtime and test compatibility |

Sensible isolation strategy: if the **launcher from the image runs** but `--type msi` fails due to missing WiX, fix the **WiX toolchain** first, not the Java code. If the **launcher does not run**, do not try building an installer to "fix" the problem; inspect the image first.

### Basic Diagnostic Commands

~~~bash
java --version
javac --version
jar --version
jlink --version
jpackage --version
jpackage --help

# Once native tools and the image exist, add --verbose to the
# installer-building jpackage command to get detailed logs.
~~~

These commands work in shells supporting basic JDK commands, though `--app-image` syntax and native tools still depend on the **running OS**.

## 9. CI/CD: Two Jobs or Two Stages with Clear Artifact Identity

For real applications, the pipeline can be split into stages:

**Stage A – Build and Verify Image**

- Select the builder JDK, build JAR/modules, and lock the version.
- Invoke `jpackage --type app-image`.
- Run launcher smoke tests, dependency checks, and bundled runtime verification.
- Save test results and artifact identity (hash/manifest + OS/architecture).
- Only on PASS advance the image to the installer stage.

**Stage B – Installer from Verified Image**

- Receive the **exact image locked by Stage A** on the **matching OS/architecture**.
- Verify native packager (WiX, DEB/RPM builder, macOS tools/signing).
- Invoke `jpackage --type <installer-type> --name <name> --app-image <verified-image> --dest <installer-output>`.
- Run install tests, launch installed app, upgrade/uninstall, and signing/notarization as needed.
- Release the artifact only when **both stages** meet requirements.

### Suggested Build Matrix

| Job | Verified image | Installer from image |
| --- | --- | --- |
| Windows x64 | Windows app-image / EXE launcher | MSI and/or EXE with WiX |
| Linux x64 | Linux app-image / launcher | DEB with fakeroot/dpkg-deb or RPM with rpmbuild |
| macOS ARM64 | macOS `.app` / launcher | DMG and/or PKG; signing/notarization if required |

Do not copy a Windows image to Linux expecting Linux `jpackage` to "repackage" it into a DEB. The image and runtime contain OS-specific native binaries.

## 10. QA Checklist Before Signing Off an Installer

- [ ] `jpackage` belongs to the selected current JDK version and supports `--app-image`.
- [ ] The app-image was built with `--type app-image` on the package's **exact OS/architecture**.
- [ ] Application name/version and payload files are clearly defined.
- [ ] Launcher in the image runs successfully; exit code, features, resources, and runtime have been tested.
- [ ] If the image was modified/re-signed, QA was re-run on the **current artifact**.
- [ ] `--app-image` points to the **exact verified image**, not an installer output or standalone runtime.
- [ ] The installer command includes a valid native `--type` and `--name`.
- [ ] `--runtime-image` is **not** passed together with `--app-image`.
- [ ] Native tools are ready: WiX (Windows), DEB/RPM tools (Linux), macOS packagers; signing prerequisites if used.
- [ ] Installer output goes to a **separate directory** and does not accidentally alter the input image.
- [ ] Built installer is tested for installation, launching from the install path, user permissions, shortcuts, and resources.
- [ ] Upgrade/uninstall scenarios, package metadata, and versioning are tested.
- [ ] CI records JDK/tool version logs, checksums, OS/architecture, and exit codes without leaking secrets.
- [ ] Release is marked PASS only when **both image QA and installer QA** PASS.

## 11. Practice Exercises

1. Create `ImageCheck.java` and the app-image as in Section 4. Run the launcher to get `VERIFIED_IMAGE_OK`. Record the image path along with version/JDK/OS.
2. Read the two options `--type app-image` and `--app-image` in `jpackage --help`, and explain why they belong to two different stages.
3. On Windows, suppose the app-image PASSES but `--type msi` reports missing WiX. Identify the step to fix and explain why you should **not** modify the JAR.
4. On Linux, from the same verified image, construct two commands to create `--type deb` and `--type rpm`; check the corresponding tool prerequisites before running.
5. On macOS, use a smoke-tested `.app` to create a `.dmg`; state the conditions for package signing/notarization in a real release.
6. Try adding `--runtime-image` to a command that already has `--app-image` and read the error. Explain the proper way to choose a custom runtime at the image stage.
7. Build an image for version `1.0`, verify the launcher, then modify a configuration file. Why does this image **require re-QA** before building the installer?
8. Design a two-stage CI workflow that preserves image checksum/identity, enforces no rebuild when creating the native installer, and defines release criteria.
9. Contrast testing the launcher from an image versus testing after installation: permissions, shortcuts, signing, upgrade, and uninstall.
10. Explain why `javac --release 17` used alongside JDK 24 `jpackage` does not automatically turn the bundled runtime into Java 17.

## 12. Official Documentation

- [Oracle JDK 25 – Image and Runtime Modifications](https://docs.oracle.com/en/java/javase/25/jpackage/image-and-runtime-modifications.html): two-step workflow `--type app-image` -> `--app-image`, `--name` requirement, conflict with `--runtime-image`.
- [Oracle JDK 25 – jpackage command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jpackage.html): syntax for all options, installer types, and `--app-image`.
- [Oracle JDK 25 – Packaging Overview](https://docs.oracle.com/en/java/javase/25/jpackage/packaging-overview.html): generated image structure, per-OS prerequisites, and runtime.
- [Oracle JDK 24 – Image and Runtime Modifications](https://docs.oracle.com/en/java/javase/24/jpackage/image-and-runtime-modifications.html): confirms the workflow remains present in JDK 24.
- [OpenJDK JEP 392 – Packaging Tool](https://openjdk.org/jeps/392): `jpackage` became an official tool in JDK 16.

**Remember:** `--type app-image` creates a **testable application**; `--app-image` consumes **that exact QA-passed application image** to create an installer. Use `--name`, choose `--type` for the target OS, never combine `--runtime-image` on the installer pass, and **test installation** separately after packaging. A working image is a good prerequisite for packaging, **not final proof that the installer meets release quality**.