# Installation Directory, Shortcuts, and OS Integration with jpackage

## Objectives

`jpackage` packages a Java application and Java runtime into an **application image** or **native installation package**. When shipping an application, beyond getting the launcher to start, you need to understand the **installation location**, **install permissions**, **shortcuts/menus**, **icons**, **file associations**, and how the operating system manages upgrades and uninstallation.

After this lesson, you will be able to:

- Distinguish `--input`, `--dest`, `--install-dir`, and the files the installer actually writes to the user's machine.
- Choose the right Windows options: `--win-menu`, `--win-shortcut`, `--win-menu-group`, `--win-shortcut-prompt`, `--win-dir-chooser`, and `--win-per-user-install`.
- Understand Linux menus/desktop entries and `--linux-shortcut`/`--linux-menu-group`, as well as macOS's `.app` bundle model.
- Configure icons for the target OS; create file associations using `--file-associations` to open a custom file format.
- Know why an `app-image` is not equivalent to having **installed** the application and created shortcuts.
- Build a Java 17+ example, create a JAR, use `jpackage` to create an image on Windows, and **verify the launcher receives arguments**.
- Separate program files from user data; design tests for install, upgrade, uninstall, and security requirements.

**Versions:** `jpackage` was introduced as an incubator feature in Java 14 (JEP 343) and standardized as an official tool in **Java 16** ([JEP 392](https://openjdk.org/jeps/392)). This lesson uses **JDK 17 and later** syntax and options from Oracle JDK 25 documentation, without incubator APIs or obsolete preview flags. OS-specific commands run only on their respective platforms.

## 1. Distinguishing Input, Output, and Installation Location

Suppose you have compiled the application into `DeskNotes.jar`:

~~~text
project/
    DeskNotes.java
    input/
        DeskNotes.jar
    dist/
        ... artifacts jpackage will create ...
~~~

| Option | Function | Example |
|---|---|---|
| `--input` | Directory containing the **application files to package** | `--input input` |
| `--main-jar` | Main JAR, **relative path inside `--input`** | `--main-jar DeskNotes.jar` |
| `--dest` | Where **build outputs** (installer or app-image) are written | `--dest dist` |
| `--install-dir` | **Installation location** on the user's machine when running the native installer | `--install-dir DeskNotes` on Windows |
| `--temp` | Temporary directory during packaging | Not a user data directory |
| `--resource-dir` | Directory for custom build templates/icons/resources | Used when overriding packaging templates |

`--dest dist` does not mean the application will be installed into a `dist` folder on the user's machine. It is the **build machine's output directory**. `--install-dir` is an option **inside the installation package**, and its interpretation differs by OS.

**Input security:** `jpackage` can include all files inside `--input` in the application image. Do not put secrets, signing keys, build caches, sensitive test files, or configs containing passwords there.

### App-Image Is Not a Native Installer

~~~bash
# Create an application image without installing it into the OS:
jpackage --type app-image --name DeskNotes --input input --main-jar DeskNotes.jar --dest dist
~~~

The image contains a launcher, application files, and a Java runtime. You can **run the executable directly from the image**, but creating an image **does not automatically register the application in the Start Menu, Desktop, file associations, or package manager**.

On Windows, an installer command looks like:

~~~powershell
jpackage --type exe --name DeskNotes --input input --main-jar DeskNotes.jar --dest dist
~~~

The two commands serve different purposes. `--type exe` only runs on Windows and requires an appropriate toolchain, typically WiX. Linux uses `deb`/`rpm`; macOS uses `dmg`/`pkg`. `jpackage` **does not create native installers for another OS** from the same build machine.

**QA Rule:** Run the `app-image` launcher to verify startup; afterward, you must **install** the native package on a target machine/VM before concluding that shortcuts/menus/file associations work.

## 2. Installation Directories by OS

According to Oracle Packaging Tool documentation, typical defaults are:

| Operating System | Default install path | Meaning |
|---|---|---|
| Windows per-machine | `C:\Program Files\DeskNotes` | Machine-wide install; may require elevated privileges |
| Windows per-user | `C:\Users\username\AppData\Local\DeskNotes` | Per-account install with `--win-per-user-install` |
| Linux | `/opt/DeskNotes` | Typically in an area managed by the package manager/admin |
| macOS | `/Applications/DeskNotes`, with an `.app` bundle | Distributed according to macOS conventions |

`username` in the table is an illustrative path placeholder, not a real account. Actual locations can change based on installer choices, corporate policy, or deployment method.

### 2.1. `--install-dir`: Windows Differs from Linux/macOS

According to the current `jpackage` manual:

- **Windows:** `--install-dir` takes a **relative subpath** inside the installation area determined by the OS/mode; for example `DeskNotes` or `Vendor\DeskNotes`. Do **not** use an absolute path like `C:\...` as on Linux.
- **Linux/macOS:** `--install-dir` takes an **absolute path**, such as `/opt/desknotes` or `/Applications/DeskNotes`.

Windows PowerShell:

~~~powershell
jpackage --type exe --name DeskNotes --input input --main-jar DeskNotes.jar --install-dir DeskNotes --dest dist
~~~

Linux Bash:

~~~bash
jpackage --type deb --name DeskNotes --input input --main-jar DeskNotes.jar --install-dir /opt/desknotes --dest dist
~~~

macOS Bash:

~~~bash
jpackage --type pkg --name DeskNotes --input input --main-jar DeskNotes.jar --install-dir /Applications/DeskNotes --dest dist
~~~

**Do not run Linux/macOS commands on Windows or vice versa.** Package types, install locations, and native toolchains are platform-specific.

### 2.2. The Install Directory Is Not Where User Data Should Be Written

Do not write per-user database, log, or document files right next to the launcher. In many environments:

- `Program Files` on Windows has restricted write permissions.
- `/opt` on Linux is typically managed by root/the package manager.
- `/Applications` and `.app` contents on macOS belong to the installed program and may be replaced during upgrades.

Keep **program binaries/runtime** in the install directory, and **user data** in an OS/account-appropriate directory: Windows AppData, Linux XDG conventions, macOS Application Support. The application must handle permissions, backups, and migrations itself; `jpackage` does not manage business data automatically.

## 3. Windows: Start Menu, Desktop Shortcuts, and Install Scope

| Option | Function | Distinction |
|---|---|---|
| `--win-menu` | Requests adding a **Start Menu shortcut** | Does not automatically imply a Desktop shortcut |
| `--win-menu-group` | Groups the app in the Start Menu | Meaningful when paired with `--win-menu` |
| `--win-shortcut` | Requests adding a **Desktop shortcut** | Different from a Start Menu entry |
| `--win-shortcut-prompt` | Dialog allowing users to decide on requested shortcuts | Requires `--win-menu` and/or `--win-shortcut` |
| `--win-dir-chooser` | Dialog to choose the **installation directory** | Different from per-user install |
| `--win-per-user-install` | Installs for the current account instead of per-machine | Location and permissions change |
| `--win-console` | Creates a console launcher on Windows | Used for CLIs or apps needing a console |
| `--win-upgrade-uuid` | Identity for Windows installer upgrades | Keep stable within the same product |
| `--app-version` | Application/package version | Requires release lifecycle management |

### 3.1. Example: Windows Installer Creating Start Menu and Desktop Shortcuts

**One-line PowerShell** command:

~~~powershell
jpackage --type exe --name DeskNotes --app-version 1.0.0 --input input --main-jar DeskNotes.jar --dest dist --install-dir DeskNotes --win-menu --win-menu-group "Desk Tools" --win-shortcut --win-shortcut-prompt --win-dir-chooser
~~~

Breakdown:

1. `--type exe` requests a native EXE installer.
2. `--win-menu` requests a Start Menu entry; `--win-menu-group "Desk Tools"` sets the group name.
3. `--win-shortcut` requests a Desktop shortcut and does not substitute for `--win-menu`.
4. `--win-shortcut-prompt` adds shortcut selection to the setup flow.
5. `--win-dir-chooser` lets users pick the install location when the installer supports UI.
6. `--install-dir DeskNotes` specifies the Windows install subpath per tool rules.

**This is a documentation command template, not an installation-tested installer.** The Windows machine used to run the Java examples in this lesson lacked WiX; thus there is no test evidence for native `exe`/`msi`, Start Menu, or desktop shortcuts. The part actually compiled and run was the `app-image` in Section 7.

### 3.2. Start Menu, Desktop, and Launcher Are Three Different Things

- **Launcher:** the actual application executable, e.g., `DeskNotes.exe` in the install directory.
- **Start Menu entry:** shortcut in the Windows application menu; requested via `--win-menu`.
- **Desktop shortcut:** shortcut on the desktop; requested via `--win-shortcut`.

An application can launch from its install directory without shortcuts, or have a Start Menu entry without a Desktop shortcut. Do not misjudge package health by observing only one type of entry.

### 3.3. Per-User Install and Permissions

Example per-account install:

~~~powershell
jpackage --type exe --name DeskNotes --input input --main-jar DeskNotes.jar --dest dist --win-per-user-install --win-menu --win-shortcut
~~~

Per-user installs normally use `AppData\Local` rather than `Program Files`. This does not bypass security policies or override OS restrictions. `--win-dir-chooser` **only manages the path selection dialog** and does not replace `--win-per-user-install`.

### 3.4. Upgrades and Uninstallation

`--win-upgrade-uuid` is a component identifying an upgrade chain; if an application upgrades as the same product, **keep this identity stable** rather than generating a new UUID every release. `--app-version` represents the app/package version and does not replace upgrade testing.

When releasing, test sequentially: **install v1 -> open v1 -> upgrade to v2 -> open v2 -> uninstall**. Verify shortcuts do not point to an old launcher, file associations match policy, and user data is preserved or removed as designed.

## 4. Linux: Desktop Entries and Menu Groups

Linux packages are typically `deb` or `rpm`. Desktop integration uses `.desktop` entries and icons, though display behavior depends on the **desktop environment**. A headless Linux server without a GUI will not automatically have an application desktop or menu.

| Option | Function |
|---|---|
| `--linux-shortcut` | Requests creating a launcher/shortcut for a Linux GUI app |
| `--linux-menu-group` | Group in the application menu |
| `--linux-package-name` | Linux package name, which may differ from the app name |
| `--linux-app-category` | Package category/section metadata |
| `--linux-package-deps` | Dependencies/capabilities required by the package |
| `--icon` | Launcher icon, typically `.png` on Linux |
| `--install-dir` | Absolute install path on Linux |

Illustrative command on **Linux with DEB packaging tools**:

~~~bash
jpackage --type deb --name DeskNotes --linux-package-name desknotes --input input --main-jar DeskNotes.jar --install-dir /opt/desknotes --linux-shortcut --linux-menu-group Office --dest dist
~~~

Oracle notes that a **custom icon on Linux** can also cause a shortcut to be created even without `--linux-shortcut`. Whether the shortcut appears on the **desktop**, **app launcher**, or a specific menu depends on the distro, desktop environment, and policy.

**Verification:** Build on the target distro; inspect the package and `.desktop` file (especially `Exec`/`Icon`); install on a test desktop/VM; launch the app from the menu; remove via package manager and check that entries are cleaned up. Do not extrapolate GUI behavior from a headless Linux build.

## 5. macOS: `.app` Bundle, Finder, Dock, and Menu Bar

On macOS, applications are normally distributed as an **`.app` bundle** inside a `dmg` or `pkg`. Finder/Dock/Launchpad and the menu bar differ from Windows Start Menu/Desktop shortcuts.

| Option | Effect |
|---|---|
| `--mac-package-name` | Application display name in menu bar/Info; usually kept short |
| `--mac-package-identifier` | App identifier, typically reverse-domain format |
| `--mac-app-category` | Category metadata of the application bundle |
| `--icon` | App icon, typically `.icns` on macOS |
| `--mac-sign` | Requests code/package signing when a valid signing identity exists |
| `--install-dir` | Absolute install path, e.g., `/Applications/DeskNotes` |

Example command that runs only on macOS:

~~~bash
jpackage --type pkg --name DeskNotes --input input --main-jar DeskNotes.jar --mac-package-name DeskNotes --mac-package-identifier com.example.desknotes --install-dir /Applications/DeskNotes --dest dist
~~~

You can choose `--type dmg` instead of `pkg` for a different distribution style. With DMG, users can drag the `.app` into Applications; PKG is an OS-driven installer. `--mac-package-name` **does not create a Windows-like Desktop shortcut**; it sets a display name within the Mac environment.

To distribute outside the development machine, check **code signing, notarization, Gatekeeper, and entitlements** if required. An `.app` running on the build machine does not guarantee it will pass security checks when downloaded by users.

## 6. Icons, File Associations, and Additional Launchers

### 6.1. Proper Icon Formats

| OS | Common icon format | Context |
|---|---|---|
| Windows | `.ico` | Executable, Start Menu, Desktop |
| Linux | `.png` | `.desktop`, app menu |
| macOS | `.icns` | `.app`, Finder/Dock |

`--icon path` embeds the application icon into the package. Do not use a single icon file without checking platform format/size requirements. A **file-type** icon can differ from the **application** icon.

### 6.2. Associating the `.dnote` Extension with DeskNotes

To ask the operating system to open `.dnote` files with the application, create **`desknotes-association.properties`**:

~~~properties
extension=dnote
mime-type=application/x-desknotes
description=DeskNotes document
~~~

`extension` has no leading dot. The MIME type here is an **application-defined example**, not an assertion of a standards-registered MIME type.

Windows installer:

~~~powershell
jpackage --type exe --name DeskNotes --input input --main-jar DeskNotes.jar --file-associations desknotes-association.properties --win-menu --dest dist
~~~

According to JDK documentation, `--file-associations` can be used multiple times, each referencing one properties file describing one association; supported keys include `extension`, `mime-type`, `icon`, and `description`.

**Limitation:** an association does not force the OS to make DeskNotes the default application. Users may pick another app; the system may prompt for confirmation per policy. `jpackage` only declares the integration; the Java program still has to **receive the path, validate it, and open the file** safely.

### 6.3. Additional Launchers

`--add-launcher name=propertiesFile` lets you add another executable inside the same app image/package. An illustrative **`desknotes-cli.properties`** file:

~~~properties
main-jar=DeskNotes.jar
main-class=DeskNotes
arguments=--help
win-console=true
~~~

Windows command:

~~~powershell
jpackage --type exe --name DeskNotes --input input --main-jar DeskNotes.jar --add-launcher DeskNotesCLI=desknotes-cli.properties --dest dist
~~~

This is a **configuration illustration**, not a tested secondary launcher. The `DeskNotes` source in Section 7 only prints arguments and does not implement a help feature. Depending on the OS, the properties file can also declare `win-shortcut`, `win-menu`, or `linux-shortcut` for the extra launcher.

**Do not confuse `--launcher-as-service` with a shortcut.** A service is a background process integrated with the OS lifecycle mechanism, requiring separate account permissions, start/stop, logging, and uninstall management. A GUI app should not enable service mode just to get a desktop icon.

## 7. Runnable Java 17+ Example: JAR, App-Image, and File Paths

File **`DeskNotes.java`**:

~~~java
import java.nio.file.Path;

public final class DeskNotes {
    public static void main(String[] args) {
        System.out.println("app=DeskNotes");
        System.out.println("argCount=" + args.length);

        if (args.length > 0) {
            Path path = Path.of(args[0]);
            System.out.println("requestedFile=" + path.getFileName());
        }
    }
}
~~~

The example only **prints the file name** if the launcher receives an argument. It **does not read file contents** and does not register file associations itself. In a real program, `Path.of` can throw an exception on invalid input; validate file size, permissions, data type, and untrusted contents before parsing.

### 7.1. Build JAR and Run

Bash commands:

~~~bash
mkdir -p classes input images
javac --release 17 -encoding UTF-8 -d classes DeskNotes.java
jar --create --file input/DeskNotes.jar --main-class DeskNotes -C classes .
java -jar input/DeskNotes.jar
java -jar input/DeskNotes.jar sample.dnote
~~~

**Verified output, no arguments:**

~~~text
app=DeskNotes
argCount=0
~~~

**Verified output, with argument:**

~~~text
app=DeskNotes
argCount=1
requestedFile=sample.dnote
~~~

### 7.2. Create and Verify App-Image on Windows

In Windows PowerShell after building `input/DeskNotes.jar`, run:

~~~powershell
jpackage --type app-image --name DeskNotes --input input --main-jar DeskNotes.jar --dest images --win-console
~~~

Then test the launcher:

~~~powershell
& "./images/DeskNotes/DeskNotes.exe"
& "./images/DeskNotes/DeskNotes.exe" "sample.dnote"
~~~

**Actual results:** Both runs of the launcher inside the app-image produced stdout **matching the two `java -jar` runs above identically**. Code was compiled with `javac --release 17` and the image was built using **JDK 24.0.2 on Windows**.

**Verification limitation:** The test machine **did not have WiX installed**. Therefore, this lesson only claims to have created and run the **app-image**; it **does not claim to have created/installed a native EXE or MSI**, nor verified Start Menu, Desktop shortcuts, file associations, or uninstallation. The earlier installer commands are **templates from Oracle documentation** and must be re-tested when the proper OS and toolchain are present.

## 8. Post-Install Integration Checks

### QA/Release Workflow

1. **Build:** main JAR/dependencies/resources complete, no secrets inside `--input`.
2. **App-image:** build `--type app-image`, launch the packaged executable, and test arguments/resources.
3. **Installer:** use the native package for the exact OS on a machine/VM with a compatible toolchain.
4. **Installation directory:** verify install path, user permissions, and directory chooser behavior when enabled.
5. **Windows:** check launcher, Start Menu, and Desktop shortcut **independently**; test per-user/per-machine.
6. **Linux:** check `.desktop`, category/menu, icon, and `Exec` on a real desktop environment.
7. **macOS:** check `.app`, Finder/Dock, menu bar, signing/notarization/Gatekeeper.
8. **File associations:** double-click a sample file, confirm the right app receives the argument and opens the file safely.
9. **Upgrade:** install v1, upgrade to v2, verify old shortcuts/associations and data retention per policy.
10. **Uninstall:** remove via OS package manager/installer, verify leftover entries and data retention.
11. **Security:** user data resides in the data directory; do not write arbitrarily into `Program Files`/`/Applications`/`/opt`.
12. **Evidence:** capture/log install path, launcher name, version, OS, and post-install behavior; do not rely solely on `jpackage` exit code.

### Common Mistakes Table

| Misconception or error | Consequence | Fix |
|---|---|---|
| Treating `--dest` as the app install location | Confusing build path and install path | `--dest` for build output, `--install-dir` for user machine |
| App-image has a launcher but lacks Start Menu | Native installer has not been installed | Use `--type exe/msi` and test installation |
| Passing only `--win-shortcut` and expecting a menu entry | Desktop differs from Start Menu | Add `--win-menu` |
| Passing only `--win-menu-group` | Group does not create a menu shortcut by itself | Requires `--win-menu` |
| Thinking `--win-dir-chooser` means per-user install | Two options serve different functions | Use `--win-per-user-install` if needed |
| Using an arbitrary absolute path for `--install-dir` on Windows | Violates relative subpath contract | Use a subpath or chooser |
| Using a relative path for `--install-dir` on Linux/macOS | Violates absolute path requirement | Provide `/opt/...` or `/Applications/...` |
| Headless Linux shows no icon | No desktop environment | Test on a target GUI |
| Treating `--mac-package-name` as a desktop shortcut | Mac uses bundles/menus differently from Windows | Follow macOS conventions |
| Icon does not display | Wrong format, shortcut not created, cache | Check `.ico`, `.png`, `.icns` and OS |
| File association opens app but not the file | Logic to read the file argument not implemented | Validate `args[0]`, process path and data |
| Assuming every association automatically becomes default | OS and user control the default app | Test and respect user choice |
| Writing logs to the install directory | Permission errors or overwritten on update | Use a user data directory |
| Changing upgrade UUID on every build | Upgrade identity may break | Keep product identity stable |
| Testing only the launcher before packaging | Dependencies/runtime may be missing after build | Test both image launcher and installer |
| Claiming installer PASS just from creating `.exe` | OS integration/uninstall untested | Install on a clean VM/test machine |

## 9. Self-Check Exercises

**Question 1.** Are `--input input --dest dist --install-dir DeskNotes` three ways of writing the same directory?

**Answer:** No. `--input` is the source of packaged files; `--dest` is where build artifacts are written; `--install-dir` is where the application will be installed when running the native installer.

**Question 2.** `--type app-image` succeeds, but there is no Windows Desktop shortcut. Is that proof of a tool bug?

**Answer:** No. An app-image does not install or register shortcuts. You must build/install a native installer and request `--win-shortcut`.

**Question 3.** Want both Start Menu and Desktop shortcuts on Windows?

**Answer:** Use `--win-menu` and `--win-shortcut`; add `--win-menu-group`/`--win-shortcut-prompt` when needed.

**Question 4.** Are `--win-dir-chooser` and `--win-per-user-install` synonymous?

**Answer:** No. One option adds UI to pick a path; the other defines per-account installation scope.

**Question 5.** A Linux app has `--linux-shortcut`, runs on a headless Linux server without a GUI, and shows no icon—is it definitely broken?

**Answer:** No. Desktop shortcuts/menus depend on an actual GUI desktop environment.

**Question 6.** Does macOS `--mac-package-name` create a Windows-style desktop shortcut?

**Answer:** No. It adjusts the display name in the macOS environment; apps are managed via bundles/Launch Services.

**Question 7.** Double-clicking an associated `.dnote` file opens the application, but it doesn't read the contents. What is missing?

**Answer:** Application logic to receive and process the file path. An association does not parse files automatically.

**Question 8.** Why should user databases/logs not be stored inside the install directory?

**Answer:** Permissions may be insufficient, files can be replaced during upgrade/uninstall, and data from multiple accounts would mix. Separate data from app binaries.

## Official Documentation

- [Oracle JDK 25 — Manage Installation](https://docs.oracle.com/en/java/javase/25/jpackage/manage-installation.html): install directory, shortcuts, Start Menu, icons, and UI controls.
- [Oracle JDK 25 — Basic Packaging](https://docs.oracle.com/en/java/javase/25/jpackage/basic-packaging.html): default paths per OS.
- [Oracle JDK 25 — jpackage Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jpackage.html): complete options for Windows/Linux/macOS, `--install-dir`, `--file-associations`, `--add-launcher`.
- [Oracle JDK 25 — Packaging Overview](https://docs.oracle.com/en/java/javase/25/jpackage/packaging-overview.html): images, native installers, OS/toolchain requirements.
- [Oracle JDK 21 — Support Application Requirements](https://docs.oracle.com/en/java/javase/21/jpackage/support-application-features.html): file-association properties and extension/MIME.
- [Oracle JDK 25 — Override Resources](https://docs.oracle.com/en/java/javase/25/jpackage/override-jpackage-resources.html): icons and Linux `.desktop` templates.
- [Oracle JDK 17 — jpackage Command](https://docs.oracle.com/en/java/javase/17/docs/specs/man/jpackage.html): syntax since Java 17.
- [OpenJDK — JEP 392: Packaging Tool](https://openjdk.org/jeps/392): Java 16 standardization milestone.

**Remember:** `--input` is the **payload source directory**, `--dest` is where the **package file is written on the build machine**, and `--install-dir` is the **install directory on the user's machine**. Shortcuts/Start Menu, Linux desktop entries, macOS app bundles, and file associations all depend on the operating system. **Do not treat creating an app-image as proof of successful OS installation and integration**: always test a native installer on the target platform itself.