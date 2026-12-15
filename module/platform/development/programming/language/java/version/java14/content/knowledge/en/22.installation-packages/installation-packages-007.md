# Custom Resources for Installation Packages with jpackage (Java 16+)

## 1. Objectives and Context

When distributing a Java application to users, a native installation package needs more than a JAR and a JVM: icons, software name, license, data resources, file associations, installer screens, metadata, and sometimes scripts executed during install/uninstall. The **`jpackage`** tool can create an **application image** or OS-specific installation package while also offering ways to replace default packaging resources.

**This lesson focuses on custom resources for installation packages**, specifically `--resource-dir`: a directory holding **override files with names recognized by `jpackage`**. You must understand precisely when to use this directory, when to use command-line options like `--icon`, `--license-file`, `--file-associations`, `--app-content`, and when to edit native templates.

`jpackage` appeared in incubating form in Java 14 and became an **official tool in Java 16** (JEP 392). This lesson uses mechanisms **still applicable in Java 17, 21, 25, and modern JDKs**, without using the obsolete `jdk.incubator.jpackage` module.

### Distinguishing Packages and App Images

- **Application image (`--type app-image`):** directory containing launcher, JAR/modules, resources, and a Java runtime; this is **not yet** an MSI/EXE, DEB/RPM, or PKG/DMG installer.
- **Native installer (`--type msi/exe/deb/rpm/pkg/dmg`):** OS-format package with additional metadata, UI, permissions, and install/uninstall lifecycle.
- **Launcher:** the application executable inside the app image, not synonymous with the installer file itself.
- **Resource override:** a resource used by `jpackage` at **build time**, not necessarily present as a standalone file inside the installed app folder.

`jpackage` packages **for the current operating system** and does not automatically cross-package Windows MSI on Linux or macOS DMG on Windows. To test native installers, you need a runner and toolchain matching the OS.

## 2. Four Easily Confused Mechanisms: `--resource-dir`, `--icon`, `--input`, `--app-content`

| Need | Appropriate flag | Meaning |
| --- | --- | --- |
| Replace a template/script/background used by `jpackage` at build time | `--resource-dir DIR` | Looks up **predefined resource names** by OS and package type |
| Change icon, name, version, description, license | `--icon`, `--name`, `--app-version`, `--description`, `--license-file` | Standard command-line options; prefer these when sufficient |
| Include JARs, config files, and docs with the app | `--input DIR`, `--app-content FILE_OR_DIR` | Payload inside the application image |
| Register document types with the program | `--file-associations PROPERTIES` | Configures file types for the launcher to open |

**Examples:**
- `overrides/CustomPackDemo.ico` can be an **icon override** picked up via `--resource-dir`.
- `app-content/NOTICE.txt` is **application data**, so use `--app-content`.
- `LICENSE.txt` for the installer to display terms must be passed via `--license-file`.
- `main.wxs` to alter the Windows installer structure is a **WiX template**, used only when deep customization is truly needed.

**Do not drop an arbitrary file into `--resource-dir` expecting it to be copied into the application.** The tool only looks for defined resource names. For most simple customizations, official flags are clearer and more stable than editing templates.

## 3. How Does `--resource-dir` Work?

General syntax:

```text
jpackage ... --resource-dir path-to-resources
```

`...` is **shorthand notation**, not a standalone command. The argument is a **path to a directory**, absolute or relative to the working directory. `jpackage` searches for files whose **names match the launcher/package and the operating system doing the build**. When a recognized file is found, the tool uses the custom version instead of the corresponding default resource.

For example, on Windows, an app named `CustomPackDemo` might have:

```text
overrides/
  CustomPackDemo.ico
  main.wxs
  overrides.wxi
```

However, **all three files are not required**. If you only want to change the icon, a single valid `CustomPackDemo.ico` is enough. `main.wxs` and `overrides.wxi` should only be added when you genuinely need to modify the MSI/EXE and have tested the current JDK's templates.

### Precedence Order

According to current `jpackage` documentation, **in most cases command-line options override resources in `--resource-dir`**. For instance, if an icon file is already provided via `--icon`, do not also rely on a same-named icon in the resource directory without verifying the output.

**Recommendation:** prefer `--icon`, `--description`, `--app-version`, `--vendor`, or the appropriate standard option. Reserve `--resource-dir` for things standard options **cannot express**, such as a custom WiX template or a custom DMG background image.

### Template Overrides Cannot Be Arbitrarily Trimmed

When replacing a default template, the customized version **must retain all properties/elements required by the original template**. For WiX/DEB/RPM/PKG, stripping out unfamiliar elements can break the installer, upgrades, or uninstallation.

Good practice is to **copy the template from the build output of that exact JDK/toolchain and make minimal edits**, rather than writing a 3-line `main.wxs` expecting the setup to work.

## 4. Finding Valid Resource Names with `--verbose` and `--temp`

Two vital flags:

```text
--verbose   Prints detailed build logs, including resources being used
--temp DIR  Preserves intermediate files inside a new or empty directory
```

`--verbose` can print hints showing the **exact file name to place in `--resource-dir`**. `--temp` lets you inspect the templates, configs, and resources generated by the tool instead of guessing names.

A workflow:

1. Build the **default** version with `--verbose`, specifying a fresh `--temp` directory.
2. Read the log for default resources and override file names suggested by the JDK.
3. Inspect the templates retained in the temp directory when actual edits are necessary.
4. Copy valid resources to a dedicated directory, edit as required without dropping mandatory properties.
5. Rebuild with `--resource-dir` and `--verbose`.
6. Confirm the log reports **Using custom package resource** for the expected file.
7. Test the actual app image or installer, without stopping at build exit code 0.

**Distinguishing paths:**

- `--resource-dir` = **input** directory for resource overrides.
- `--temp` = directory for **intermediate** build outputs.
- `--dest` = destination for the **final artifact** (image or package).
- `--input` = payload directory containing JARs and app files.

Do not edit files directly inside `--temp` assuming the next build will pick them up. When you want to use an edited version, supply it via `--resource-dir`.

## 5. Runnable Hands-On Example: Custom Icon and Bundled Content on Windows

This example uses **`javac --release 17` and a modern JDK `jpackage`**, producing an **app image on Windows**. It actually exercises `--resource-dir`, the launcher, and `--app-content`. It **does not automatically create an MSI/EXE installer**, because those packages also require WiX.

### 5.1. Java Source

Create **`CustomPackDemo.java`**:

```java
public class CustomPackDemo {
    public static void main(String[] args) {
        System.out.println("launcher=CustomPackDemo");
        System.out.println(
                "args=" + java.util.Arrays.toString(args));
    }
}
```

The program uses `Arrays.toString(args)` to show the arguments that the packaged launcher actually passes to `main`.

### 5.2. Build the JAR and Create Resources

Run in **Windows PowerShell** inside a dedicated demo directory:

```powershell
New-Item -ItemType Directory -Force -Path input, classes, out, overrides, extra, temp | Out-Null
javac --release 17 -encoding UTF-8 -d classes CustomPackDemo.java
jar --create --file input\CustomPackDemo.jar --main-class CustomPackDemo -C classes .
Set-Content -Path extra\NOTICE.txt -Value "Additional application payload (not an installer template)."
```

Here `NOTICE.txt` is useful **payload** when the application is distributed, not an installer template. It is placed in `extra` to demonstrate `--app-content`.

To keep the example self-contained, create a **real ICO** from a Windows system icon using `System.Drawing` (do not just rename a PNG file to `.ico`):

```powershell
Add-Type -AssemblyName System.Drawing
$iconPath = Join-Path overrides "CustomPackDemo.ico"
$iconStream = [System.IO.File]::Create($iconPath)

try {
    [System.Drawing.SystemIcons]::Information.Save($iconStream)
} finally {
    $iconStream.Dispose()
}
```

This icon is solely for **testing the override mechanism**. For production releases, use properly licensed artwork with appropriate sizes/resolutions matching your branding.

### 5.3. Create the App Image with Icon Override

```powershell
jpackage --type app-image --name CustomPackDemo --input input --main-jar CustomPackDemo.jar --main-class CustomPackDemo --resource-dir overrides --app-content extra --dest out --temp temp --verbose --win-console
```

Role of each part:

- `--type app-image` creates an **application directory**, not yet an MSI/EXE installer.
- `--name CustomPackDemo` sets the launcher name.
- `--input input` and `--main-jar CustomPackDemo.jar` include the JAR in the image.
- `--resource-dir overrides` enables picking up **`CustomPackDemo.ico`** matching the launcher name.
- `--app-content extra` places `NOTICE.txt` in the application payload.
- `--temp temp` retains intermediate resources for inspection.
- `--verbose` prints resource selection details.
- `--win-console` is a **Windows-only** option giving the CLI launcher a console.

Creates the image at `out\CustomPackDemo`. If an output directory with the same name already exists, use a fresh output path or deliberately clean the old build artifact before re-running. Do not treat `jpackage` as an in-place updater for an existing image.

### 5.4. Verify with the Real Launcher

```powershell
.\out\CustomPackDemo\CustomPackDemo.exe hello
```

**Verified standard output:**

```text
launcher=CustomPackDemo
args=[hello]
```

With `--verbose`, the actual test run on JDK 24 Windows displayed:

```text
Using custom package resource [icon] (loaded from CustomPackDemo.ico).
```

This is proof that **`jpackage` selected the custom icon**, not merely that we placed a file in a folder. The icon file kept in `--temp` matched the SHA-256 of the source icon, and `NOTICE.txt` was also present in the app image.

You can inspect them yourself:

```powershell
Get-ChildItem -Path out\CustomPackDemo -Recurse -File -Filter NOTICE.txt
Get-ChildItem -Path temp -Recurse -File -Filter CustomPackDemo.ico
```

**Verification scope:** The program above built the app image and ran the real launcher. It **does not prove MSI, EXE, DEB, RPM, DMG, or PKG templates were built**, because those require dedicated toolchains/configurations and testing on each matching OS.

## 6. Custom Resources on Windows MSI/EXE

Windows installers use a template/resource system tied to the **WiX Toolset**. With `--type msi` or `--type exe`, common resources in `--resource-dir` include:

| Resource name | Purpose |
| --- | --- |
| `main.wxs` | Main WiX source for creating the MSI |
| `overrides.wxi` | Variables/overrides for WiX files |
| `CustomPackDemo-post-image.wsf` | Hook run after building the app image, before MSI creation |
| `CustomPackDemo.ico` | Icon of the `CustomPackDemo` launcher |
| `CustomPackDemo.properties` | Launcher executable template properties |
| `InstallDirNotEmptyDlg.wxs` | UI template for install directory non-empty checks |
| `ShortcutPromptDlg.wxs` | UI template for shortcut selection |
| `CustomPackDemo-post-msi.wsf` | Hook run after building the MSI embedded in an EXE installer |
| `WinInstaller.properties` | EXE installer wrapper template |

**Not every resource is used in every build type.** Hooks like `-post-msi.wsf` apply only to their respective installer workflow; `CustomPackDemo.ico` works at the launcher/app-image level too.

### When to Choose Standard Flags Instead of WiX Templates?

If you only need application metadata or shortcuts:

```text
--name CustomPackDemo
--app-version 1.0
--vendor "Example Vendor"
--description "Demo Java application"
--icon path-to-icon.ico
--license-file LICENSE.txt
--win-menu
--win-shortcut
--win-dir-chooser
```

This is a **list of options** (not a complete command). `--win-menu`/`--win-shortcut`/`--win-dir-chooser` are Windows-only. Only edit `main.wxs` when requirements genuinely exceed supported flags, and test install/uninstall/upgrade afterward.

### Conditional MSI Creation Example

Once the JAR is built and a valid product license exists:

```powershell
jpackage --type msi --name CustomPackDemo --input input --main-jar CustomPackDemo.jar --main-class CustomPackDemo --dest installers --resource-dir overrides --app-version 1.0 --license-file LICENSE.txt --win-menu --win-shortcut --verbose
```

**This is an illustrative command for a Windows machine with compatible WiX, not a tested MSI here.** This lesson's practice environment **lacked `wix`, `candle`, or `light` on `PATH`**; hence only the `--type app-image` build was executed successfully. If an MSI build fails because WiX cannot be found, that error **does not prove `--resource-dir` is wrong**.

To build a real installer, install and verify the toolchain required by the JDK, provide a real `LICENSE.txt`, build the package, and install/uninstall on a **test machine/VM**. Never test-install an MSI on a production machine just to check a template.

### WiX Templates Must Match the Exact Toolchain Version

Do not write a few lines of `main.wxs` or `overrides.wxi` assuming it suffices. A WiX file may contain many elements: directory trees, component IDs, UI, features, shortcuts, and install/upgrade conditions. Incomplete replacements can break MSI builds, installs, or uninstalls.

The right workflow is: run a default build with `--verbose`/`--temp`, extract the default files from **that exact JDK**, make minimal edits, rebuild with `--resource-dir`, test install/uninstall, and review whenever upgrading JDK/WiX.

## 7. Linux DEB and RPM: Metadata Templates and Lifecycle Scripts

Resource names depend on the operating system, and Linux splits into DEB/RPM. In the Java 25 `jpackage` manual:

| Scope | Example file name | Meaning |
| --- | --- | --- |
| Linux launcher | `CustomPackDemo.png` | Launcher PNG icon |
| Desktop integration | `CustomPackDemo.desktop` | Desktop entry for the launcher |
| DEB | `control` | Control metadata |
| DEB | `copyright` | Copyright file |
| DEB | `preinstall`, `postinstall` | Pre/post-install hooks |
| DEB | `prerm`, `postrm` | Pre/post-remove hooks |
| RPM | `package-name.spec` | RPM package spec, renamed to the actual package name |

**Pay special attention to file names:** Some Debian references or older `jpackage` guides use `preinst`, but the **Java 25 `jpackage` manual** lists **`preinstall`** as the override template filename. Resource-dir filenames must match what the running JDK expects; do not rename them to native script conventions if `jpackage` looks for a different name.

If you only need icons or shortcuts, consider `--icon`, `--linux-shortcut`, and `--linux-*` flags before modifying `.desktop` or `.spec` files.

**Install/uninstall scripts carry security consequences:** do not hardcode arbitrary root permissions, never delete user data recklessly, never embed passwords in scripts, and avoid uncontrolled network dependencies. Test on target distros across fresh install, upgrade, reinstall, and uninstall.

## 8. macOS PKG and DMG: Icons, Backgrounds, Plists, and Scripts

macOS distinguishes app bundles, PKG installers, and DMG images. Resources listed in the Java 25 `jpackage` manual:

| Scope | Example file name | Purpose |
| --- | --- | --- |
| Launcher | `CustomPackDemo.icns` | macOS launcher icon |
| App bundle | `Info.plist` | App metadata |
| Runtime | `Runtime-Info.plist` | Java runtime metadata |
| PKG/DMG | `CustomPackDemo-post-image.sh` | Script after creating app image |
| PKG | `preinstall`, `postinstall` | Installation hooks |
| PKG | `CustomPackDemo-background.png` | Light Mode background |
| PKG | `CustomPackDemo-background-darkAqua.png` | Dark Mode background |
| DMG | `CustomPackDemo-dmg-setup.scpt` | DMG setup script |
| DMG | `CustomPackDemo-background.tiff` | DMG background |
| DMG | `CustomPackDemo-volume.icns` | DMG volume icon |
| DMG | `CustomPackDemo-license.plist` | DMG license template |

If overriding `Info.plist` or entitlements, preserve all required system keys. A plist missing fields or malformed can prevent macOS from recognizing the app, block signing, or break execution.

**Do not confuse image files with extensions:** `.icns`, `.png`, and `.tiff` are distinct formats. Renaming a JPEG file to TIFF does not create a valid TIFF. Use proper image conversion tools and test both Light and Dark Mode when providing two backgrounds.

**Installer customization does not replace code signing/notarization.** For real macOS distribution, also verify Gatekeeper policy, bundle signing, package signatures, and permissions per distribution channel rules.

## 9. Licenses, File Associations, and Bundled Resources

### 9.1. `--license-file`

If the installer needs to display terms of use, `jpackage` supports:

```text
--license-file LICENSE.txt
```

This is an **installer-level** flag, not the same as placing an arbitrary `LICENSE.txt` inside `--resource-dir`. On Windows/macOS, it can drive UI requiring the user to accept terms per the installer mechanism. A license file **used only for installer UI display** is not necessarily copied into the installed app directory.

If users need to read the license after installation, include **that document in the payload** via `--input` or `--app-content`, and verify the file in the output. License text must be approved by the product owner; do not use a technical placeholder instead of a real legal agreement.

### 9.2. `--file-associations`

To ask the OS to associate a file type with the application, create **`associations.properties`**:

```properties
extension=ldemo
mime-type=application/x-launch-demo
description=Launch Demo document
```

Then add the option:

```text
--file-associations associations.properties
```

`jpackage` recognizes keys `extension`, `mime-type`, `icon`, and `description`. The example omits `icon` to avoid referencing a fake icon path. When an association icon is needed, specify a real file in the proper OS format and test compatibility.

Note: `--file-associations` is not a resource auto-discovered in `--resource-dir`. When testing a real installer, double-click a `.ldemo` document and verify input path handling, default app behavior, and clean uninstallation.

### 9.3. `--input` and `--app-content`

Runtime data such as config files, images, manuals, and sample data should be packaged as **payload**:

```text
input/
  CustomPackDemo.jar
  config/defaults.properties

extra/
  NOTICE.txt
```

`--input input` specifies the base payload; `--app-content extra` adds extra documents/directories to the application image. This is fundamentally different from resource overrides.

**Never package secrets**, tokens, or private data in these files. App images and installers can be extracted and inspected by recipients.

## 10. Complex Template Overrides: A Maintainable Workflow

Templates like `main.wxs`, `control`, `package-name.spec`, or `Info.plist` directly control installer behavior. When editing is needed:

1. **Confirm the requirement:** can no standard flag achieve it?
2. **Match platform/format and JDK:** never copy Windows templates to Linux.
3. **Build the default package** with the same JDK, capturing `--verbose` logs and files from `--temp`.
4. **Copy the full matching template**, never omitting parts you don't understand.
5. **Make minimal edits**, with clear diffs and comments explaining why.
6. **Name files accurately in `--resource-dir`:** launcher and package names must match.
7. **Build and check logs** to ensure the custom resource was loaded.
8. **Test outputs:** package metadata, image layout, icons, scripts, and file associations.
9. **Test real install/uninstall/upgrade** on a VM/sandbox, including when a previous version is installed.
10. **Review upon JDK/toolchain upgrades** because newer JDK templates may change schemas, variables, or build conditions.

Never edit temporary build files and ship them without source version control; untracked changes are hard to reproduce on future releases.

### `--temp` Is Not an Official Config Source

`--temp` holds only intermediate output. Never edit files inside it post-build expecting your distribution to update. Real custom files belong in a version-controlled source directory passed via `--resource-dir` on a fresh build.

### Organize Resources by OS

```text
packaging/
  windows/
    CustomPackDemo.ico
    overrides.wxi
  linux/
    CustomPackDemo.png
    CustomPackDemo.desktop
  macos/
    CustomPackDemo.icns
    CustomPackDemo-background.tiff
```

This layout is a **reference project organization**, not a mandatory set of files. Only include resources you actually need; do not create dummy `overrides.wxi` templates or placeholder images just to fill out the tree.

## 11. Security and Installer Testing

Resources like post-install scripts, WiX templates, shell scripts, plists, and backgrounds can be inspected by users and sometimes execute with elevated privileges during setup. Therefore:

- **Review scripts before release:** never use hooks to download/run untrusted code, disable OS protections, or modify out-of-scope system state.
- **Least privilege:** do not demand admin/root rights if the installer does not need them.
- **Never embed passwords/tokens** in `.wxs`, `.wxi`, `.properties`, scripts, or resource payloads.
- **Design idempotent scripts** where possible; reinstalls, upgrades, and rollbacks must handle pre-existing state.
- **Preserve user data** on uninstall unless product requirements explicitly state otherwise.
- **Sign and verify releases** per OS policy; icons, logos, and installer UI do not prove executables are safe.
- **Verify image copyrights** and license terms for brand assets.
- **Ensure file associations** do not hijack common extensions against user expectations.
- **Do not expose temporary build directories** containing sensitive data; `--temp` retains files post-build and needs lifecycle cleanup.

### Three QA Levels

| Level | Verification |
| --- | --- |
| **A. Syntax and inputs** | Valid source/JAR, proper icon format, exact resource-dir names, complete toolchain, license/association files exist |
| **B. Build output** | `jpackage` exit code 0, `--verbose` confirms override, artifact holds payload/metadata, and launcher runs |
| **C. Real installation** | Run installer on target OS, inspect dialogs/icon/license, shortcuts, file associations, upgrades, uninstallation, permissions, and data |

**Level B does not replace Level C.** An MSI can build cleanly yet have broken shortcuts; an app image can have a working launcher while an actual installer was never created.

### Typical Mistakes

| Mistake | Why it's wrong | Right approach |
| --- | --- | --- |
| Putting `NOTICE.txt` in `--resource-dir` expecting it in the app | Not a recognized resource override name | Use `--input`/`--app-content` |
| Naming `icon.ico` instead of `CustomPackDemo.ico` | Does not match launcher name | Use exact name or `--icon` |
| Renaming PNG extension to ICO without converting | Invalid icon format data | Generate a real ICO and test |
| Writing a few lines of `main.wxs` | Missing required WiX structure | Copy full template from the exact JDK |
| Using Java 14 incubator template guides on modern JDKs | Names/formats may be outdated | Use the manual and templates for the running JDK |
| Believing `--resource-dir` beats `--icon` | Direct flags typically take precedence | Check `--verbose` |
| Using `--temp` as custom input dir | It is an intermediate staging area, not override input | Use `--resource-dir` |
| Assuming an app image is a native installer | Lacks install/uninstall lifecycle | Build the corresponding package type |
| Building MSI without WiX | Missing toolchain dependency | Check environment before debugging resources |
| Assuming `--license-file` copies the license into the app | May only populate installer UI | Add to payload if needed post-install |
| Copying macOS templates to Linux | OS-specific resources differ | Separate directories per OS |
| Installer hooks modifying system state without tests | Can break installs/uninstalls or cause harm | Test in VM/sandbox and review |
| Checking only build logs without test-installing | Real behavior remains unknown | Test install/update/uninstall |

## 12. Implementation Checklist

- [ ] Correct package type chosen: app image, MSI, EXE, DEB, RPM, PKG, or DMG?
- [ ] Built on the right OS and current JDK without `jdk.incubator.jpackage`?
- [ ] Distinguished **template overrides** from **application payload**?
- [ ] Preferred official options for simple icons/licenses/metadata?
- [ ] Files inside `--resource-dir` have exact names recognized by `jpackage`?
- [ ] Resources are in real formats: ICO/PNG/ICNS/TIFF/WiX/plist/script?
- [ ] Override templates retain all mandatory JDK/toolchain elements?
- [ ] `--verbose` confirms custom resources were loaded?
- [ ] `--temp` properly created and covered by cleanup policy?
- [ ] App image contains JAR, runtime, and payload in the right locations?
- [ ] Launcher actually runs and receives arguments properly?
- [ ] Native installer toolchain installed prior to package tests?
- [ ] License, shortcuts, file associations, and scripts tested on target OS?
- [ ] No secrets or user data embedded in the package?
- [ ] CI build is reproducible and re-tested on every JDK upgrade?
- [ ] Package signatures/distribution verified per OS policy?

## 13. Self-Check Questions

**1. Why is `--resource-dir` the wrong choice for bundling an arbitrary user manual file?**

Because it only supplies resources that `jpackage` looks up by **special predefined names**. Files needed after installation should be passed via `--input` or `--app-content`.

**2. If you only want to change the launcher icon, do you need to rewrite `main.wxs`?**

No. Use `--icon` or an appropriately named icon file inside `--resource-dir`; editing the WiX template is unnecessary.

**3. How do `--verbose` and `--temp` differ?**

`--verbose` shows which resources the build selected; `--temp` preserves intermediate files for inspection. The two flags serve different purposes.

**4. Does a Windows app image containing an `.exe` file mean you already have an MSI installer?**

No. The `.exe` inside an app image is the **launcher**. MSI/EXE installers must be built with the corresponding package type and toolchain.

**5. Why should you not create a minimal few-line `main.wxs`?**

Because an override file must preserve the elements and properties that the default template and WiX require to produce a valid installer.

**6. On Linux DEB, where should you check the exact resource name for a pre-install script?**

From `jpackage --verbose` and the **manual of the exact JDK in use**. JDK 25 lists `preinstall` for the resource override; do not guess from old docs.

**7. Do `--license-file` and `--app-content` do the same job?**

No. `--license-file` supplies the license for the installer UI mechanism. `--app-content` places files into the application payload; use both if you want terms shown during setup and readable after installation.

**8. A resource override is logged as loaded; is the package ready to ship?**

Not yet. You must test the real installer, install/upgrade/uninstall lifecycle, security, permissions, and signing on the target platform.

## 14. Current Official Documentation

- [Oracle Java 25 — Override jpackage Resources](https://docs.oracle.com/en/java/javase/25/jpackage/override-jpackage-resources.html): `--resource-dir` mechanism, priority, and reading `--verbose`/`--temp`.
- [Oracle Java 25 — The jpackage Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jpackage.html): current flags and resource names for Windows/Linux/macOS.
- [Oracle Java 25 — Packaging Overview](https://docs.oracle.com/en/java/javase/25/jpackage/packaging-overview.html): purpose of application images and native installers.
- [Oracle Java 25 — Manage the Installation](https://docs.oracle.com/en/java/javase/25/jpackage/manage-installation.html): license, install directory, and installer options.
- [Dev.java — jpackage](https://dev.java/learn/jvm/tool/jpackage/): official hands-on Java documentation.
- [OpenJDK JEP 392 — Packaging Tool](https://openjdk.org/jeps/392): `jpackage` official since Java 16.

**Remember:** `--resource-dir` is solely for **overriding resources/templates recognized by `jpackage`**; `--input`/`--app-content` are for **application files**; `--icon`, `--license-file`, and `--file-associations` are **dedicated options** to prefer whenever sufficient. Always verify resource names via `--verbose`, start from templates of the exact JDK, and test installers on the target operating system.