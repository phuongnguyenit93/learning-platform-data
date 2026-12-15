# App Image Metadata: Name, Version, Vendor, and Icon

## 1. Why does an app image need metadata?

When packaging a Java application with **`jpackage`**, the application can be distributed as an **application image**: a directory/bundle containing a dedicated launcher, the application's JARs/modules, and the required Java runtime. An app image may run fine yet remain hard to identify if its name, version, publisher, or icon has not been configured.

Main current options:

| `jpackage` Option | Metadata | Example |
| --- | --- | --- |
| `--name` | Application name and usually the launcher/bundle name | `--name LessonDesk` |
| `--app-version` | Version of the application or package | `--app-version 2.4.1` |
| `--vendor` | Name of the organization/publisher | `--vendor "Example Learning"` |
| `--icon` | Path to a valid OS-specific icon | `--icon assets/lesson.ico` |
| `--description` | Short description, useful when inspecting app info | `--description "JPackage metadata sample"` |

Windows example (the full command will be explained in section 5):

```powershell
jpackage --type app-image --name LessonDesk --app-version 2.4.1 --vendor "Example Learning" --description "JPackage metadata sample" --icon assets\lesson.ico --input input --main-jar app-demo.jar --main-class AppMetadataDemo --dest dist --win-console
```

**Java 14 context:** `jpackage` appeared as an incubating tool in Java 14 (JEP 343), continued incubating in Java 15, and became an **official tool in Java 16** (JEP 392). This lesson uses only the **official `jpackage` in JDK 17+**, aligned with modern JDKs. Do not enable the `jdk.incubator.jpackage` incubator module or reuse obsolete experimental syntax.

`--type app-image` creates an **application image**, not a native installer. If you need a Windows `.msi`/`.exe` installer, Linux `.deb`/`.rpm`, or macOS `.pkg`/`.dmg`, you need a separate `jpackage` workflow on that exact OS.

## 2. Application name: `--name`

`--name` sets the packaged application name; if omitted, `jpackage` infers a name from the **main JAR or main module**, which may not be the desired product name.

Suppose:
- The main class is `AppMetadataDemo`.
- The JAR file is `app-demo.jar`.
- The user-facing product name is `LessonDesk`.

These three names **do not have to match**. With `--name LessonDesk`, the Windows app image may look like:

```text
dist/
└── LessonDesk/
    ├── LessonDesk.exe
    ├── app/
    └── runtime/
```

On Linux, the launcher is usually inside `dist/LessonDesk/bin/LessonDesk`; on macOS, the bundle is usually named `LessonDesk.app`. **Actual structure depends on the JDK and OS**; rely only on the generated launcher/bundle itself rather than treating internal `jpackage` files as a stable API.

Recommendations:
- Choose an identifier name that remains sufficiently stable across releases.
- Avoid characters that cause issues in file/path names on the target OS.
- Verify that the launcher and bundle directory carry the desired name.
- For installers/updaters, verify package names and identifiers per platform-specific rules.

The application name is **not** the Java `package` name, JPMS `module` name, JAR `Main-Class` name, or publisher name.

## 3. Version: `--app-version`

The `--app-version 2.4.1` parameter sets the version of the **application/distribution package**. According to current Oracle documentation, if omitted, the application defaults to version **`1.0`**.

The application version must be kept distinct from:
- The bundled Java runtime version (for example Java 17 or 21).
- The Java language/API level selected by `javac --release`.
- The `Implementation-Version` value in the JAR's `MANIFEST.MF`.
- Version constants declared by the application itself.

For example, you can **compile for Java 17**, run `jpackage` from a newer JDK, and build an app image with **`--app-version 2.4.1`**. Doing so does not turn the Java runtime into version 2.4.1.

### Notes on version formatting and updates

The version `2.4.1` is an example of common numeric components, tested on Windows. However, **native installers on each OS** may have their own rules for version formatting, comparison, and upgrades. Do not assume that every SemVer string with suffixes like `2.4.1-beta+5` is handled identically by Windows Installer, Debian/RPM, and macOS backends.

In a release workflow:
1. Choose a version consistent across artifacts, release notes, and package metadata.
2. Verify that the version is accepted by the packaging tool and target OS.
3. Test the **fresh install → upgrade → uninstall** path when building native installers.
4. When fixing security vulnerabilities or updating the bundled runtime, ship a new version instead of silently swapping old package contents without versioning.

If the application needs an "About" dialog displaying its version, generate the application configuration from the **same build source**; `--app-version` does not automatically create a Java variable for the app to read in `main`.

## 4. Vendor: `--vendor`

`--vendor "Example Learning"` sets the organization/publisher name in the packaging metadata. Oracle documentation does not mandate a default vendor name that applications should rely on.

Names containing spaces must be enclosed in double quotes so the shell parses them as **one argument**:

```powershell
--vendor "Example Learning"
```

This is an **illustrative CLI argument fragment**, not a standalone runnable command. In Bash, you should also quote strings containing spaces.

The vendor name may appear as the company/publisher name on supported platforms, though presentation varies by package type. It is **not equivalent to a digital signature**: anyone can enter any vendor string into metadata. For public releases, you still need to consider code signing certificates, artifact protection, and distribution security.

Do not confuse:
- `--vendor`: metadata label.
- `--copyright`: copyright notice (a different option).
- `--description`: application description.
- Code signing/notarization: a **separate** security process.

## 5. Icon: `--icon` and OS-specific formats

`--icon` takes the **path to the package/launcher icon file**. The path can be absolute or relative to the **current working directory** when running `jpackage`; it is not implicitly resolved relative to `--input`.

| Platform | Icon file to prepare | Example |
| --- | --- | --- |
| Windows | Valid `.ico` | `assets/lesson.ico` |
| Linux | Valid `.png` | `assets/lesson.png` |
| macOS | Valid `.icns` | `assets/lesson.icns` |

**Do not rename a `.png` to `.ico` and treat it as a valid format**. Files must be created with an exporter for the corresponding format, with appropriate dimensions and resolutions to render sharply across UI scales.

You can manage a shared design source and export the variants:

```text
assets/
├── lesson.ico
├── lesson.png
└── lesson.icns
```

If **`--icon` is not used**, `jpackage` applies a default icon. That is fine for testing, but unsuitable for products requiring brand identity.

### The launcher icon does not automatically change icons inside Java UI

`--icon` configures the **app image/launcher and package**. In Swing or JavaFX applications, window icons (`JFrame`/`Stage`) may still need to be set via UI APIs. File association icons are also a separate configuration topic.

If there are **multiple launchers**, `--add-launcher` can use separate properties files, which may include an `icon` field. Do not expect all launchers to use individual icons if you only pass one shared `--icon`.

### Distinguishing `--icon` from `--resource-dir`

`--icon` is the simple, official way to set the **main icon**. `--resource-dir` is for packaging resources/templates following OS-specific naming rules, including `<launcher-name>.ico` on Windows, `<launcher-name>.png` on Linux, and `<launcher-name>.icns` on macOS.

Only want to change the icon? **Use `--icon` first**. When you need deep customization of native installer resources or secondary launchers, read the `--resource-dir` rules for the specific JDK/OS. Values specified via command-line options generally take precedence over override resources when both apply.

## 6. Complete Java 17+ example: creating an app image with metadata

This section was verified in practice on **Windows with a JDK supporting Java 17**: creating the JAR, generating a demo `.ico` file, running `jpackage --type app-image`, and inspecting launcher metadata.

### 6.1. Create the program

Create the file **`src/AppMetadataDemo.java`**:

```java
public class AppMetadataDemo {
    public static void main(String[] args) {
        System.out.println("AppMetadataDemo=ready");
        System.out.println("arguments=" + args.length);
    }
}
```

This is a **complete Java program**, requiring no libraries outside the JDK.

### 6.2. Prepare directories and demo icon (Windows PowerShell)

In the project directory, open Windows PowerShell 5.1:

```powershell
New-Item -ItemType Directory -Force src,classes,input,assets,dist | Out-Null

Add-Type -AssemblyName System.Drawing

$iconFile = [System.IO.File]::Create(
    (Join-Path (Get-Location) "assets\lesson.ico")
)
try {
    [System.Drawing.SystemIcons]::Application.Save($iconFile)
}
finally {
    $iconFile.Dispose()
}
```

This PowerShell code generates an **illustrative** ICO file from a system icon via `System.Drawing`. It is suitable for learning packaging syntax on Windows, but is **not a production product icon for release**, and cannot be used to generate Linux/macOS icons. For real releases, use a properly designed brand icon exported in the right format.

Initial structure:

```text
project/
├── src/AppMetadataDemo.java
├── assets/lesson.ico
├── classes/
├── input/
└── dist/
```

### 6.3. Compile, create the JAR, and test run

```powershell
javac --release 17 -d classes src\AppMetadataDemo.java
jar --create --file input\app-demo.jar -C classes .
java -cp input\app-demo.jar AppMetadataDemo
```

Output of the `java` command:

```text
AppMetadataDemo=ready
arguments=0
```

`javac --release 17` ensures compilation against Java 17 API/language levels. `jar` packages the compiled class into `input/app-demo.jar`. `java -cp` confirms the JAR runs properly before creating the app image.

### 6.4. Run `jpackage` with all four metadata options

```powershell
jpackage --type app-image --name LessonDesk --app-version 2.4.1 --vendor "Example Learning" --description "JPackage metadata sample" --icon assets\lesson.ico --input input --main-jar app-demo.jar --main-class AppMetadataDemo --dest dist --win-console
```

This is a **single-line** command, avoiding line-continuation character differences between Bash and PowerShell.

| Command part | Meaning |
| --- | --- |
| `--type app-image` | Create an application image, not an installer |
| `--name LessonDesk` | Product and launcher name |
| `--app-version 2.4.1` | Application version |
| `--vendor "Example Learning"` | Publisher name |
| `--description ...` | Short description |
| `--icon assets\lesson.ico` | Windows icon, relative to the working directory |
| `--input input` | Directory containing input JARs |
| `--main-jar app-demo.jar` | JAR filename **relative to `--input`** |
| `--main-class AppMetadataDemo` | Class containing `main` |
| `--dest dist` | Output directory |
| `--win-console` | Create a console launcher for the CLI example (**Windows only**) |

**Do not mix up paths:** with `--input input`, write `--main-jar app-demo.jar`, not `--main-jar input\app-demo.jar`. Conversely, `--icon assets\lesson.ico` is resolved relative to the current directory, **not** relative to `input`.

Upon success, the Windows launcher is at:

```text
dist/LessonDesk/LessonDesk.exe
```

A Java runtime is bundled inside the app image. End users run that launcher and do not need to manually specify `java -cp`.

### 6.5. Run the packaged launcher

```powershell
.\dist\LessonDesk\LessonDesk.exe
```

**Verified stdout:**

```text
AppMetadataDemo=ready
arguments=0
```

The output matches running the JAR directly, proving the launcher locates the Java application and transfers control to `main`.

### 6.6. Inspect Windows executable metadata

```powershell
$info = (Get-Item .\dist\LessonDesk\LessonDesk.exe).VersionInfo

"ProductName=$($info.ProductName)"
"ProductVersion=$($info.ProductVersion)"
"CompanyName=$($info.CompanyName)"
"FileVersion=$($info.FileVersion)"
"Description=$($info.FileDescription)"
```

**Observed result on Windows:**

```text
ProductName=LessonDesk
ProductVersion=2.4.1
CompanyName=Example Learning
FileVersion=2.4.1
Description=JPackage metadata sample
```

Thus in this test, `--name`, `--app-version`, `--vendor`, and `--description` were reflected in the Windows launcher metadata. `--icon` was also accepted by the tool when creating the app image with a valid ICO file. To evaluate **icon rendering**, observe the launcher in Explorer/taskbar/shortcuts on real Windows; `VersionInfo` is not a way to inspect icon pixels.

These results were verified using **`javac --release 17`**, `jar`, `jpackage`, and running the launcher. Do not treat Windows `VersionInfo` details as a universal macOS/Linux API.

## 7. Using metadata on Linux and macOS

Once `input/app-demo.jar` exists, prepare the OS-appropriate icon and run the corresponding command on the target OS itself.

Linux (with `assets/lesson.png` prepared):

```bash
jpackage --type app-image \
  --name LessonDesk \
  --app-version 2.4.1 \
  --vendor "Example Learning" \
  --description "JPackage metadata sample" \
  --icon assets/lesson.png \
  --input input \
  --main-jar app-demo.jar \
  --main-class AppMetadataDemo \
  --dest dist
```

The Linux launcher typically has the path:

```bash
./dist/LessonDesk/bin/LessonDesk
```

macOS (with `assets/lesson.icns` prepared):

```bash
jpackage --type app-image \
  --name LessonDesk \
  --app-version 2.4.1 \
  --vendor "Example Learning" \
  --description "JPackage metadata sample" \
  --icon assets/lesson.icns \
  --input input \
  --main-jar app-demo.jar \
  --main-class AppMetadataDemo \
  --dest dist
```

Example path to the app bundle executable:

```bash
./dist/LessonDesk.app/Contents/MacOS/LessonDesk
```

**The Linux/macOS variants are examples per Oracle documentation, not executed during the Windows verification run.** Depending on the JDK and OS, icon/metadata display and bundle structure details may differ and must be verified on the actual release environment.

In particular, `--win-console` is a **Windows-only** flag and must not be added to Linux/macOS commands.

## 8. App image metadata, JAR manifest, and digital signing are three different things

| Data type | Examples | Effect |
| --- | --- | --- |
| App image metadata | `--name`, `--app-version`, `--vendor`, `--icon` | Identifies launcher/bundle and distribution package |
| JAR manifest | `Main-Class`, `Implementation-Version` when defined by build | JAR-specific metadata and configuration |
| Runtime metadata | `java.version`, module set in runtime image | Java platform executing the application |
| Attestation/distribution | Code signing, notarization, installer signing | Verifies origin and integrity per OS rules |

`--app-version` **does not automatically generate** `Implementation-Version` inside the JAR. `--vendor` **does not digitally sign**. `--icon` **does not automatically change the icon of every JavaFX/Swing window**. `--name` **does not rename the Java class `AppMetadataDemo`**.

If an application has an "About" screen that needs to display the exact release version, design a **shared build version source** to generate both the app's version info and `--app-version`, rather than guessing from `java.version`.

## 9. QA practices for distribution

**For the app image:**

1. **Name:** do the directory, launcher, and product display match `--name`?
2. **Version:** does `--app-version` match the release? On Windows you can check `.VersionInfo`.
3. **Vendor:** is the name exact and quoted when containing spaces?
4. **Icon:** does the file exist, use the right format, look crisp, and avoid falling back to the default icon?
5. **Input:** are the JAR/modules and dependencies inside `--input` or the module path?
6. **Runtime:** does the launcher run without needing the build machine's JDK?
7. **Security:** is the artifact managed and put through an appropriate signing process before public release?

**For native installers (if created later):** verify package names, OS-specific version rules, installer vendor metadata, icons/shortcuts, write permissions, upgrades, and uninstallation. `jpackage` **does not support cross-platform packaging**: build on the target OS.

**Windows icon cache note:** Explorer sometimes shows an old icon after replacing resources. Check the output in a new build directory/name and refresh the display appropriately before concluding that icon packaging failed.

**When there are multiple launchers:** consider `--add-launcher` with separate properties files (which can specify `icon` for secondary launchers) rather than assuming a single main icon replaces all icons.

## 10. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Omitting `--name` | Name inferred from JAR/module does not match product | Set product name explicitly |
| Treating `--app-version` as runtime version | Confuses JDK and app release | Distinguish `java.version` from app version |
| Using arbitrary suffixes in version across all OSes | Native backend may reject it | Test version format on target OS |
| Writing `--vendor Example Learning` unquoted | Shell splits arguments | Use `--vendor "Example Learning"` |
| Assuming vendor metadata is a digital signature | Publisher cannot be verified | Use real signing/distribution mechanisms |
| Using Windows ICO on Linux/macOS | Wrong platform icon format | Export OS-appropriate PNG/ICNS |
| Renaming PNG to ICO | Icon remains invalid | Perform real format conversion |
| Assuming `--icon` resolves from `--input` | Icon file not found | Use path relative to working directory |
| Adding `--win-console` to Linux command | Invalid platform option | Use that flag only on Windows |
| Using `--main-jar input/app-demo.jar` with `--input input` | Main JAR path can fail | `--main-jar app-demo.jar` |
| Checking `jpackage` output without running launcher | Startup/module/resource errors go undetected | Run the actual app image |
| Treating `app-image` as a native installer | Lacks install/uninstall flow | Build a separate installer if needed |
| Assuming `--icon` automatically changes JavaFX/Swing stage icon | UI icon does not match expectation | Set via framework API |
| Building with a new JDK and forgetting to update bundled runtime | App still ships old runtime if not rebuilt | Repackage and distribute updated release |

## 11. Exercises with answers

**Q1.** What are the four most important options for this topic?  
**Answer:** `--name`, `--app-version`, `--vendor`, and `--icon`.

**Q2.** If `--app-version` is not set, what is the default according to Oracle?  
**Answer:** `1.0`. For real releases, set the version explicitly.

**Q3.** Does `--app-version 2.4.1` make `java.version` equal to `2.4.1`?  
**Answer:** No. Those are two different version layers.

**Q4.** Which icon format does Windows use? What do Linux and macOS use?  
**Answer:** Windows `.ico`, Linux `.png`, macOS `.icns`.

**Q5.** Where is `--icon assets/lesson.ico` resolved from?  
**Answer:** From the shell's current working directory (if a relative path), not automatically from `--input`.

**Q6.** If `--input input` and the JAR is at `input/app-demo.jar`, what should `--main-jar` be set to?  
**Answer:** `app-demo.jar`.

**Q7.** Can `--vendor` be used instead of code signing?  
**Answer:** No; vendor is just an informational string and does not verify the author.

**Q8.** How was the Windows launcher's version/vendor checked in the demo?  
**Answer:** Using `(Get-Item .\dist\LessonDesk\LessonDesk.exe).VersionInfo` and checking `ProductVersion`, `CompanyName`, etc.

**Q9.** Does `--type app-image` create an `msi` installer?  
**Answer:** No; it creates an application image. Creating an installer requires the appropriate `--type` and matching native environment.

## 12. Summary and official references

**Right mindset:** metadata describes the **packaged product**, not mandatory fields inside Java classes. When releasing, define a **product name**, an **upgradeable version**, an **accurate vendor**, and an **OS-appropriate icon**; pass them explicitly to `jpackage`, build the app image, and run the real launcher before delivering to users.

`jpackage` has been official since Java 16 and remains supported in Java 17+; do not use Java 14 incubator instructions for new projects.

Official sources:

- [Oracle Java SE 25 — Basic Packaging](https://docs.oracle.com/en/java/javase/25/jpackage/basic-packaging.html): meaning and defaults of name, version, vendor, icon.
- [Oracle Java SE 25 — The jpackage Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jpackage.html): current `--name`, `--app-version`, `--vendor`, `--icon` options.
- [Oracle Java SE 21 — Override jpackage Resources](https://docs.oracle.com/en/java/javase/21/jpackage/override-jpackage-resources.html): OS-specific icon resources and `--resource-dir`.
- [Oracle Java SE 21 — Packaging Overview](https://docs.oracle.com/en/java/javase/21/jpackage/packaging-overview.html): `app-image` and platform limitations.
- [Oracle JDK 16 Release Notes](https://www.oracle.com/java/technologies/javase/16-relnote-issues.html): standardization of `jpackage` from Java 14 to Java 16.
