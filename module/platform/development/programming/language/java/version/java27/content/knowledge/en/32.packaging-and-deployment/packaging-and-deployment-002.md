# Packaging Desktop Applications with jpackage in Java 27

A desktop Java application may run fine inside an IDE yet still be inconvenient to distribute to end users. Users typically expect a **launcher**, an icon, an uninstallable installer, and a **bundled Java runtime**, rather than having to install a JDK and run `java -jar`.

`jpackage` is the official tool in JDK 27 for creating an **application image** and **native installer** from either a non-modular (JAR/classpath) or modular (JPMS) application. The tool has been a stable feature since JDK 16 and does not require `--enable-preview`. This lesson belongs to the **Packaging and Deployment** chapter of the **JAVA_VERSION_JAVA27** module and focuses on current best practices.

> **`jpackage` does not compile Java code into native machine code.** The installer's launcher is an OS-native executable, while the Java application still runs on the JVM inside the bundled runtime.

## 1. JAR, Application Image, and Installer

| Artifact | Inside | Purpose |
| --- | --- | --- |
| **JAR** | Bytecode, resources, manifest; may require other dependency JARs | Run via the Java launcher in an environment with an existing runtime |
| **Application image** | Native launcher, application JAR/modules, Java runtime | Test the distribution bundle before creating an installer |
| **Installer** | OS-standard installation package built from the image | Install/uninstall experience, shortcuts, upgrade metadata |

```text
Source + dependencies
       |
  javac / Gradle / Maven
       |
   JAR or modules
       |
     jpackage
       |
  jlink auto-creates runtime
     OR --runtime-image
       |
  app-image (launcher + JVM + app)
       |
     smoke test
       |
  Windows / macOS / Linux installer
       |
  code signing, install/uninstall test, release
```

**Do not use `jpackage` to replace the source build step.** First, you must produce the JAR/modular JAR and gather all runtime dependencies.

### 1.1. Which Tool Does What?

| Tool | Primary Job | Does Not Automatically Do |
| --- | --- | --- |
| `javac` | Compiles source into class files | Does not create installers |
| `jar` | Creates JARs, `Main-Class` manifest | Does not bundle a runtime |
| `jdeps` | Analyzes class/module dependencies | Does not find all reflection or dynamically loaded providers |
| `jlink` | Creates a runtime image from a module graph | Does not create desktop installers |
| `jpackage` | Creates OS-specific image/launcher/installer | Does not cross-package across OSes |
| Gradle/Maven | Builds, tests, and stages dependencies | Does not replace smoke testing the actual package |

## 2. Platforms, Formats, and Required Tools

According to the **Oracle Java SE 27** documentation, `jpackage` must build native packages on the **platform where the package will run**.

| Build Machine | Installer `--type` | `--type app-image` | Additional Requirements |
| --- | --- | --- | --- |
| Windows | `exe`, `msi` | Directory containing `.exe` launcher | WiX Toolset 3.0 or later per Oracle guidelines |
| macOS | `dmg`, `pkg` | `.app` bundle | Xcode CLI tools for certain icon/signing tasks; valid certificate if signing |
| Linux | `deb`, `rpm` | Directory with launcher in `bin/` | `rpm-build` or `fakeroot` depending on distro/package type |

You **cannot** run `jpackage --type msi` on Linux and expect a valid MSI, nor package a Windows runtime inside a macOS app bundle. Distributing across multiple OSes and architectures (x64/ARM64) requires corresponding build runners.

Check the tools in use:

```text
java -version
javac -version
jar --version
jpackage --version
jpackage --help
```

`--help` lists options for the **current OS**. Running `java -version` in your shell does not necessarily reflect the JDK chosen by Gradle/Maven/CI for packaging; pin the packaging job's JDK and verify it separately.

## 3. DeskNotes Example: A Standalone Swing Application

We use **Swing** from Java 27's `java.desktop` module without external libraries. The application has a note text area and a Save button. Illustrative layout:

```text
desktop-demo/
  src/com/example/desknote/DeskNotes.java
  build/
    classes/
    input/
    dist/
    installers/
```

### 3.1. Complete Source Code

Save at `src/com/example/desknote/DeskNotes.java`:

```java
package com.example.desknote;

import java.awt.BorderLayout;
import java.awt.Dimension;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import javax.swing.JButton;
import javax.swing.JFrame;
import javax.swing.JOptionPane;
import javax.swing.JScrollPane;
import javax.swing.JTextArea;
import javax.swing.SwingUtilities;
import javax.swing.WindowConstants;

public final class DeskNotes {
    private DeskNotes() {}

    public static void main(String[] args) {
        SwingUtilities.invokeLater(DeskNotes::showWindow);
    }

    private static void showWindow() {
        JFrame frame = new JFrame("DeskNotes");
        JTextArea editor = new JTextArea();
        editor.setLineWrap(true);
        editor.setWrapStyleWord(true);

        JScrollPane scroll = new JScrollPane(editor);
        scroll.setPreferredSize(new Dimension(480, 280));

        // Storage path is for demonstration only, not standard across all OSes.
        Path userData = Path.of(
                System.getProperty("user.home"), ".desknotes-demo");
        Path noteFile = userData.resolve("note.txt");

        JButton save = new JButton("Save Note");
        save.addActionListener(event -> {
            try {
                Files.createDirectories(userData);
                Files.writeString(
                    noteFile, editor.getText(), StandardCharsets.UTF_8);
                JOptionPane.showMessageDialog(frame, "Note saved");
            } catch (IOException ex) {
                JOptionPane.showMessageDialog(
                    frame, "Save error: " + ex.getMessage(),
                    "Error", JOptionPane.ERROR_MESSAGE);
            }
        });

        frame.add(scroll, BorderLayout.CENTER);
        frame.add(save, BorderLayout.SOUTH);
        frame.setDefaultCloseOperation(
                WindowConstants.EXIT_ON_CLOSE);
        frame.pack();
        frame.setLocationRelativeTo(null);
        frame.setVisible(true);
    }
}
```

**Significance:**

- `SwingUtilities.invokeLater` creates the UI on the Event Dispatch Thread.
- Data is stored under the user's home directory, **not written to the installation directory** such as `Program Files` or `/opt`, where the app may lack write permissions.
- `.desknotes-demo` is just a demo location; production apps should use the standard OS application data directory and include backup and permission policies.
- I/O runs on the UI thread to keep the example short. For slow tasks, offload to a background worker to avoid freezing the UI.

### 3.2. Compiling and Creating an Executable JAR

Example in a **Linux/macOS shell** inside `desktop-demo`:

```sh
mkdir -p build/classes build/input build/dist build/installers

javac --release 27 -d build/classes src/com/example/desknote/DeskNotes.java

jar --create --file build/input/DeskNotes.jar \
  --main-class com.example.desknote.DeskNotes -C build/classes .
```

On **Windows PowerShell**, you can use single-line commands without line-continuation characters:

```powershell
New-Item -ItemType Directory -Force build/classes,build/input,build/dist,build/installers | Out-Null
javac --release 27 -d build/classes src/com/example/desknote/DeskNotes.java
jar --create --file build/input/DeskNotes.jar --main-class com.example.desknote.DeskNotes -C build/classes .
```

Test the JAR before packaging:

```text
java -jar build/input/DeskNotes.jar
```

Run on a machine with a desktop GUI. If the source needs to support older Java versions, JDK 27's `javac` can use an appropriate `--release`, **however** the runtime bundled by `jpackage` is a separate matter. Do not confuse the target bytecode level with the JDK used for packaging.

## 4. First Step of jpackage: Creating an app-image

From the directory containing `build/input/DeskNotes.jar`, invoke **on the target OS**:

```text
jpackage --type app-image --name DeskNotes --app-version 1.0.0 --input build/input --main-jar DeskNotes.jar --main-class com.example.desknote.DeskNotes --dest build/dist
```

| Option | Meaning |
| --- | --- |
| `--type app-image` | Creates an image, without creating an installer yet |
| `--name` | Application and launcher name |
| `--app-version` | Version stored in metadata |
| `--input` | Directory containing JARs and files to distribute |
| `--main-jar` | Primary JAR, relative to `--input` |
| `--main-class` | Main class; can be omitted if properly declared in the manifest |
| `--dest` | Destination directory for output |
| `--verbose` | Diagnostic mode for troubleshooting errors |

`--input` can sweep in **every file inside that directory**; do not copy cluttered build directories containing temporary files, credentials, or test-only dependencies into the input directory.

### 4.1. Typical Image Structure

**Windows:**

```text
build/dist/DeskNotes/
  DeskNotes.exe
  app/
    DeskNotes.jar
    DeskNotes.cfg
  runtime/
```

**Linux:**

```text
build/dist/DeskNotes/
  bin/DeskNotes
  lib/app/DeskNotes.jar
  lib/app/DeskNotes.cfg
  lib/runtime/
```

**macOS:**

```text
build/dist/DeskNotes.app/
  Contents/
    Info.plist
    MacOS/DeskNotes
    app/DeskNotes.jar
    app/DeskNotes.cfg
    runtime/
```

Internal image paths reflect common Oracle layouts. Config file details can vary across implementations and should not be hardcoded as an application API.

### 4.2. Smoke Testing Before Creating the Installer

- **Windows**: run `build\dist\DeskNotes\DeskNotes.exe`.
- **Linux**: run `build/dist/DeskNotes/bin/DeskNotes`.
- **macOS**: open `build/dist/DeskNotes.app` or the launcher inside the bundle.

Verify that the GUI window opens, the Save button works, the note file lands in user data, and the application launches **without needing a global JDK installed**. In headless Linux CI, an appropriate desktop/display environment is required to run Swing smoke tests.

## 5. Creating a Native Installer from a Tested Image

You can build a native installer from `--app-image`:

```text
# Run only on Windows with WiX
jpackage --type msi --name DeskNotes --app-image build/dist/DeskNotes --dest build/installers

# Run only on macOS
jpackage --type dmg --name DeskNotes --app-image build/dist/DeskNotes.app --dest build/installers

# Run only on Linux with DEB tooling
jpackage --type deb --name DeskNotes --app-image build/dist/DeskNotes --dest build/installers
```

These are **three independent options**. Windows also supports `exe`, macOS supports `pkg`, and RPM-based Linux supports `rpm`.

You can also create an installer directly from a JAR, for example **on Windows**:

```text
jpackage --type exe --name DeskNotes --app-version 1.0.0 --input build/input --main-jar DeskNotes.jar --main-class com.example.desknote.DeskNotes --dest build/installers --win-menu --win-shortcut
```

If `--type` is omitted, `jpackage` picks an OS-dependent default format—for example `exe` on Windows and `dmg` on macOS. **CI should always specify format, name, version, and output explicitly** to prevent environment drift.

An app-image can run directly, yet does not guarantee installer features like upgrades, shortcuts, install/uninstall, or code signing. Therefore, testing the image alone is **insufficient** to verify the installer succeeds.

## 6. Metadata, Icons, and Installation Options

Windows-specific example, assuming `branding/DeskNotes.ico` exists:

```text
jpackage --type msi --name DeskNotes --app-version 1.2.0 --vendor "Example Studio" --description "Note-taking application" --icon branding/DeskNotes.ico --input build/input --main-jar DeskNotes.jar --main-class com.example.desknote.DeskNotes --dest build/installers --win-menu --win-shortcut
```

Common icon formats:

| OS | Icon Format | Notes |
| --- | --- | --- |
| Windows | `.ico` | Supports multiple resolutions |
| macOS | `.icns` | Suitable for `.app` applications |
| Linux | `.png` | Desktop launcher/shortcut |

`--icon` does not automatically convert arbitrary SVGs into standard OS icons.

| Option | Purpose |
| --- | --- |
| `--license-file` | License file for the installer per platform capabilities |
| `--install-dir` | Install location/subpath following OS semantics |
| `--win-menu`, `--win-shortcut` | Start Menu integration, desktop shortcut |
| `--win-per-user-install` | Per-user installation on Windows |
| `--win-dir-chooser` | Allows choosing install directory when supported by installer |
| `--linux-shortcut` | Creates a desktop shortcut on Linux |
| `--mac-package-identifier` | Bundle identity, e.g., `com.example.desknote` |
| `--mac-package-name` | Application name on macOS |
| `--app-version` | Application/package version |

Do not copy Windows-only options to Linux/macOS. When using a pre-built app-image, certain metadata and launcher options must be decided **at image creation time**, rather than altered arbitrarily at the installer stage.

### 6.1. File Associations

If the app opens `.dnote` files, create `file-association.properties`:

```properties
extension=dnote
mime-type=application/x-desknotes
description=DeskNotes Document
```

When creating the installer, add:

```text
--file-associations file-association.properties
```

Supported properties include `extension`, `mime-type`, `description`, and `icon`. File association only passes the file path to the launcher; the application must still handle the input in `main(String[] args)`, check access permissions, file size, and path traversal.

### 6.2. JVM Options and Additional Launchers

`--java-options` passes arguments to the JVM; `--arguments` passes arguments to the main class. Example:

```text
jpackage --type app-image --name DeskNotes --input build/input --main-jar DeskNotes.jar --main-class com.example.desknote.DeskNotes --java-options "-Ddesknotes.mode=desktop" --dest build/dist
```

To add a secondary launcher, create `diagnostics.properties`:

```properties
main-jar=DeskNotes.jar
main-class=com.example.desknote.DeskNotes
description=Diagnostic launcher
java-options=-Ddesknotes.diagnostic=true
```

Then pass:

```text
--add-launcher DeskNotesDiagnostics=diagnostics.properties
```

This is a configuration example: the DeskNotes code does not yet handle the diagnostic property. **Never store passwords, tokens, or API keys** in launcher configs, as those values can be read directly from the package.

## 7. jlink and the Bundled Runtime

If `--runtime-image` is omitted, `jpackage` invokes `jlink` to create the runtime. The default runtime usually omits **developer JDK** components such as certain commands, debug symbols, man pages, and header files.

### 7.1. Building a Custom Runtime for Swing

From JDK 27 running on the target OS:

```text
jlink --add-modules java.desktop --strip-debug --no-header-files --no-man-pages --output build/desknote-runtime
```

Then pass it:

```text
jpackage --type app-image --name DeskNotes --input build/input --main-jar DeskNotes.jar --main-class com.example.desknote.DeskNotes --runtime-image build/desknote-runtime --dest build/dist
```

The `java.desktop` module pulls in its dependent modules along the module graph. However, a **real application** may require dynamically loaded modules or providers; do not assume a minimal runtime containing only modules detected via static analysis is sufficient.

To analyze dependencies:

```text
jdeps --print-module-deps build/input/DeskNotes.jar
```

`jdeps` is not guaranteed to detect every module used via `ServiceLoader`, reflection, or native integration. Test the image across representative business flows before finalizing the runtime.

### 7.2. JDK 25+ Changes to Service Binding

In Java 27, `jpackage` **no longer includes service bindings automatically** in the runtime as of JDK 25+. If you genuinely need service provider modules, you can add `--bind-services` via `--jlink-options`:

```text
jpackage --type app-image --name DeskNotes --input build/input --main-jar DeskNotes.jar --main-class com.example.desknote.DeskNotes --jlink-options "--strip-native-commands --strip-debug --no-man-pages --no-header-files --bind-services" --dest build/dist
```

When specifying `--jlink-options` yourself, list **all strip options you still want applied**; do not assume the defaults are automatically appended. `--bind-services` can add provider modules and increase runtime size, so enable it only when needed.

## 8. Modular Applications with JPMS

If the project uses `module-info.java`:

```java
module com.example.desknote {
    requires java.desktop;
}
```

With **modular JARs already built** in `build/mods`:

```text
jpackage --type app-image --name DeskNotes --module-path build/mods --module com.example.desknote/com.example.desknote.DeskNotes --dest build/dist
```

This command applies to modular artifacts; Section 3 created a non-modular JAR and therefore cannot use this directly. Main differences:

| Non-modular | Modular |
| --- | --- |
| `--input` and `--main-jar` | `--module-path` and `--module` |
| `--main-class` when needed | `--module moduleName[/mainClass]` |
| Class path | JPMS module graph |
| Default runtime for classpath app | Runtime based on module dependencies |

You cannot combine `--main-jar` with `--module`. Path entries in `--module-path` use the OS separator (`:` on Unix, `;` on Windows).

## 9. Runtime Dependencies and Resources

`jpackage` **does not download Gradle/Maven libraries** just because they are declared in build files. If the app uses external libraries, input staging must include all JARs and files required at runtime:

```text
build/input/
  DeskNotes.jar
  json-library.jar
  database-driver.jar
  icons/
    app.png
```

An IDE may run by automatically adding dependencies to the classpath, whereas an app-image missing a JAR throws `ClassNotFoundException` or `NoClassDefFoundError`. Use a build task to assemble a **clean distribution input with the exact runtime classpath**, avoiding test dependencies or secrets.

Do not rely on the current working directory `"."` when the app is launched from the Start Menu or a desktop icon. Load JAR-bundled assets via `getResourceAsStream`, and use the OS's **application data directory** for settings, caches, local databases, and logs.

## 10. JavaFX and Native Libraries

`jpackage` can also package JavaFX, but **JavaFX is not bundled with JDK 27**. JavaFX apps require JavaFX modules/JARs and **native libraries matching the OS and CPU**. Swing/AWT programs use `java.desktop` built into Java SE, yet must still be tested for display, fonts, and graphics on target machines.

| Application Type | Must Package/Verify |
| --- | --- |
| Swing/AWT | `java.desktop`, fonts, icons, graphics, desktop environment |
| JavaFX | JavaFX modules, dependencies, OS/architecture-specific native libraries |
| JNI/JNA | `.dll`, `.so`, `.dylib`, loadability, OS and architecture |
| Embedded browser/media | Runtime/native engine, codecs, GPU, and licensing |
| Custom fonts/assets | Resource files and usage licenses |

**Never** copy a Windows JavaFX library into a Linux app-image. Even with a valid classpath, the launcher can fail with `UnsatisfiedLinkError` or GUI initialization errors due to missing native libraries.

### 10.1. Testing a Minimal Runtime

When using `jdeps`/`jlink`:

1. Run the **launcher from the image** rather than only running the JAR on a full JDK.
2. Exercise less-common features as well: printing, exporting, TLS, fonts, locales, and opening files.
3. Check for exceptions related to missing modules/providers or native libraries.
4. Add modules or `--bind-services` when evidence shows they are needed.
5. Re-measure size and startup time; do not shrink the runtime to the point of breaking features.

## 11. Diagnosing Launchers and Startup Failures

If the app runs in the IDE but fails when clicking its icon, the cause may be the **entry point**, dependencies, working directory, custom runtime, native libraries, or OS security policies.

### 11.1. Running the Launcher in a Terminal

- Windows: run `DeskNotes.exe` in a terminal; for diagnostic builds, `--win-console` can open a console. This flag is **Windows-only**.
- Linux: run the launcher inside `bin` to observe stderr/logs.
- macOS: run the launcher inside `Contents/MacOS` or open the bundle, checking logs, Gatekeeper, and code signatures.

`--win-console` is not a cross-platform flag for macOS/Linux; nor should a diagnostic console pop up for end users in a standard GUI app.

### 11.2. Do Not Write Logs to the Installation Directory

The application must use a **user-writable log directory**, never assuming write permissions in `Program Files`, `/Applications`, or `/opt`. Rotate/bound log files and keep their contents free of secrets. For UI errors, show a concise message while writing stack traces with redaction if policy permits.

**Never** embed passwords, API keys, or signing credentials in `--java-options` or launcher configs; those values can be extracted from the package.

## 12. Code Signing and Trusted Distribution

### 12.1. macOS

On macOS, `jpackage` supports:

```text
--mac-sign
--mac-signing-key-user-name <signing-identity>
--mac-package-identifier com.example.desknote
```

A valid signing identity in the keychain and Xcode command-line tools are required as applicable. **Signing a package does not automatically notarize it.** A proper macOS distribution workflow typically involves:

```text
Build app-image
    -> Smoke test
    -> Sign with appropriate certificate
    -> Create DMG/PKG
    -> Notarize per Apple rules
    -> Verify signature / Gatekeeper / staple as needed
    -> Publish
```

Follow current Apple guidelines for `codesign`, `notarytool`, and `stapler`. Never store private keys or signing passwords in source repos, CI logs, or public artifacts.

### 12.2. Windows

`jpackage` creates `.exe`/`.msi`, but **does not use `--mac-sign`** for Windows signing. Use your publisher's code-signing certificate and an appropriate Windows tool such as `signtool`; verify publisher, signature, timestamp, and OS behavior.

### 12.3. Linux

For `.deb`/`.rpm`, verify package metadata, dependencies, file permissions, and repository/package-manager trust mechanisms. A successfully built package does not guarantee it is signed or trusted by the OS.

## 13. Updates, Versioning, and the Bundled Java Runtime

`--app-version` only sets version metadata; **it does not provide an auto-update system**. When releasing version `1.0.0` followed by `1.0.1`, maintain a consistent application identity.

| Platform | Must Keep Consistent |
| --- | --- |
| Windows | Package identity, name, and upgrade metadata; `--win-upgrade-uuid` per installer contract |
| macOS | `--mac-package-identifier`, signing identity, update policy |
| Linux | Package name, version/release, repository metadata |

If the identity changes unintentionally, the new version may be installed **side-by-side** as a separate application.

### 13.1. Users Upgrading Their Global JDK Do Not Patch the In-Image Runtime

An application image usually bundles **its own Java runtime**. Installing a newer Java patch on the user's machine **does not** replace that bundled runtime.

When the JDK receives a security patch:

1. Upgrade the JDK on the packaging runner and verify its version/build.
2. Rebuild the runtime image, app-image, and native installer.
3. Run regression tests, including features using dynamically loaded modules/providers.
4. Re-sign the artifacts, generate checksums, and publish the update.
5. Maintain rollback support and preserve user data per policy.

Do not assess application security solely from source code or `app-version`; the bundled runtime has its own patch lifecycle.

### 13.2. Separating User Data from Installation Files

| Category | Storage Location | On Update/Uninstall |
| --- | --- | --- |
| JARs, launcher, runtime | Installation directory | Installer has permission to replace |
| Notes, settings, local DB | User's application data directory | Preserved/migrated per migration policy |
| Logs, cache | Writable location with retention | Safely cleaned per policy |
| Credentials | OS-appropriate secret store | Never stored statically inside the installer |

Storing notes under `user.home` in the demo avoids accidentally writing to the installation directory, though production apps should select the OS-specific application-data path.

## 14. CI/CD Must Run Separately on Each Target Platform

The release pipeline can be broken down into steps:

```text
1. Checkout source, verify dependencies
2. Compile + unit/integration tests
3. Build JAR/modular distribution
4. Stage a clean --input directory
5. jpackage --type app-image on the target OS runner
6. Smoke test launcher/GUI/file I/O
7. Build native installer per OS
8. Sign/notarize/verify per platform
9. Install on a clean environment, test launch
10. Test upgrade and uninstall without losing user data
11. Generate checksums, SBOM/provenance
12. Publish via trusted channel with rollback support
```

### 14.1. Test Matrix

| CI Runner | Output | What to Verify |
| --- | --- | --- |
| Target Windows x64/ARM64 | `.exe`/`.msi` | WiX, shortcuts, install/uninstall, code signing |
| macOS Intel/Apple silicon | `.app`/`.dmg`/`.pkg` | Bundle ID, signature, Gatekeeper, notarization |
| Debian/Ubuntu Linux | `.deb` | GUI, dependencies, permissions, package manager |
| RPM-based Linux | `.rpm` | Metadata, launcher, package manager |

Testing Java Swing on a **headless** Linux runner may fail even when the installer is valid; use a GUI runner or an appropriate display-test environment. Never use test results from one OS to claim the remaining distributions also work.

### 14.2. Information to Record in the Release Manifest

```text
Source commit / release tag
Build tool, plugin versions
Packaging runner JDK major/vendor/update version
Source target Java release and bundled runtime version
OS/CPU architecture
Dependency versions and checksums
jpackage options, icons, resource files
Package name, app version, bundle ID
Signing identity metadata (never store private keys)
SHA-256 of artifacts, SBOM, and test results
```

Do not run signing steps with secrets on untrusted pull requests, and do not blindly sign artifacts downloaded from unverified sources.

## 15. Common Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `jpackage: command not found` | Selected JDK lacks the tool | Use JDK 27 and check `jpackage --version` |
| MSI/EXE creation fails | Missing or wrong WiX | Prepare compatible WiX on Windows |
| Running `--type dmg` on Linux | Cross-platform packaging unsupported | Use a macOS runner |
| App-image opens then exits | Wrong main class, missing JAR, exception | Run launcher in terminal, collect logs |
| `ClassNotFoundException` | Missing library in staging | Include exact runtime dependencies in `--input` |
| JavaFX `NoClassDefFoundError` | Missing JavaFX/native components | Package full dependencies per OS/arch |
| `Module not found` | Module path/runtime image missing module | Use `jdeps`, check `--module-path`/`--add-modules` |
| Missing service provider | Runtime lacks service bindings since JDK 25+ | Check `ServiceLoader` and `--bind-services` if needed |
| Runs in IDE but launcher fails | Wrong CWD/resource path | Use resource APIs and user-data directory |
| Cannot save settings | Writing to install directory | Move data to a user-writable location |
| Custom runtime fails on Java 27 classes | Runtime built from incompatible JDK | Build runtime from a sufficiently new JDK |
| macOS warns about app | Signing/notarization/Gatekeeper | Check certificate and Apple workflow |
| Windows publisher warning | Installer lacks trusted signature | Code sign and verify per Windows rules |
| Update installs a second app | Identity/package metadata changed | Keep bundle/package ID stable |
| Missing desktop shortcut | Missing option | `--win-shortcut` or `--linux-shortcut` |
| Installer too large | Too many modules/JARs/assets | Trim runtime only after it runs correctly |
| Image runs, installer fails to install | Permissions or package-builder issue | Test real installer on a clean OS |
| CI GUI test fails | Runner lacks a display | Separate logic tests from GUI smoke tests |

## 16. Misconceptions to Avoid

**“`jpackage` creates a native executable that doesn’t need a JVM.”** False: the native launcher uses the bundled JVM to execute Java bytecode.

**“An installer built on one OS runs on all OSes.”** False: installers and runtimes are tied to the platform, and often to the CPU architecture as well.

**“The smallest `jlink` runtime is always best.”** False: omitting one module or provider can silently break a less-frequently used feature.

**“If the app-image runs, the installer is guaranteed to succeed.”** False: permissions, shortcuts, upgrades, uninstalls, metadata, and signing still matter.

**“`jpackage` is an auto-updater.”** False: version metadata is not an update delivery and installation mechanism.

## 17. Hands-On Exercises

### Exercise A — Create a Java 27 app-image

1. Compile `DeskNotes.java` with `javac --release 27`.
2. Create a JAR with `Main-Class`; test with `java -jar`.
3. Create `jpackage --type app-image` on your OS.
4. Run the native launcher, verify the UI and Save button.
5. Verify the note is written to user data, not the installation directory.
6. On an appropriate test machine, verify the launcher does not require global Java on `PATH`.

### Exercise B — Compare Runtimes

Create two images:

- Image A: `jpackage` creates the runtime automatically.
- Image B: manually create the runtime with `jlink --add-modules java.desktop` and pass `--runtime-image`.

Compare size, included modules, startup, Unicode rendering, fonts, and file saving. Explain why a smaller image does not automatically prove it is safer or more accurate.

### Exercise C — Test Install/Uninstall and Upgrade

On the target OS, build installer `1.0.0` and then `1.0.1`. Install on a clean machine/VM, launch, save a note, upgrade, and verify user data remains intact. Uninstall and verify shortcuts and installer artifacts are handled per policy.

### Exercise D — Analyze Launcher Failures

A JAR runs in the IDE, yet the app-image does not open a window. Propose five causes across these categories: main class, dependency JARs, module/runtime, working directory, native library, headless display, or OS permissions. For each category, state a verification command or action.

## 18. Pre-Release Checklist for Java 27 Desktop Apps

1. **Choose the right target OS/CPU**; do not assume `jpackage` cross-packages.
2. **Pin an appropriately patched JDK 27** and verify the `jpackage` version.
3. **Build and test the JAR first** before invoking `jpackage`.
4. **Use a clean staging input directory**, without temp files or secrets.
5. **Distinguish non-modular from modular**: `--main-jar` vs `--module`.
6. **Build the app-image and smoke test the launcher** with a GUI.
7. **Verify the runtime**: complete modules, providers, and native libraries.
8. **Remember the JDK 25 service-binding change** when designing custom runtimes.
9. **Never write user data into the install directory**.
10. **Verify icons/metadata/shortcuts/file associations**.
11. **Keep package identity and versioning consistent** for upgrades.
12. **Sign and verify per OS**; notarize on macOS when required.
13. **Test install, update, and uninstall** on a clean machine while preserving user data.
14. **Update the bundled runtime** when the JDK receives security patches.
15. **Store checksums, SBOM, and provenance** per process.
16. **Protect signing secrets** and verify artifact sources.
17. **Have a rollback plan** if a release fails.
18. **Avoid unnecessary legacy or preview flags**.
19. **Do not treat a green build as a successful release** without testing the real installer.

## Official References

- [Oracle Java SE 27 — The jpackage Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jpackage.html) — current options, image/installer, launchers, and platforms.
- [Oracle Java SE 27 — Packaging Overview](https://docs.oracle.com/en/java/javase/27/jpackage/packaging-overview.html) — OS requirements, image layout, runtime, and service bindings.
- [Oracle Java SE 27 — Basic Packaging](https://docs.oracle.com/en/java/javase/27/jpackage/basic-packaging.html) — modular/non-modular packaging and defaults.
- [Oracle Java SE 27 — Manage the Installation](https://docs.oracle.com/en/java/javase/27/jpackage/manage-installation.html) — licenses, shortcuts, install paths, menus.
- [Oracle Java SE 27 — jlink](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jlink.html) — custom runtime images and module graphs.
- [Oracle Java SE 27 — jdeps](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeps.html) — analyzing module dependencies.
- [Oracle Java SE 27 — jar](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jar.html) — creating executable JARs.
- [Oracle Java SE 27 — javac](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html) — compiling Java and `--release`.
- [Oracle Java SE 27 — java.desktop](https://docs.oracle.com/en/java/javase/27/docs/api/java.desktop/module-summary.html) — Swing/AWT.
- [OpenJDK JEP 392 — Packaging Tool](https://openjdk.org/jeps/392) — `jpackage` standardized since JDK 16.
- [dev.java — jpackage](https://dev.java/learn/jvm/tool/jpackage/) — usage guide and options.
