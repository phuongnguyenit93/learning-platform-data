# Packaging Icons and Resources with --icon and --resource-dir

**Module:** JAVA_VERSION_JAVA16  
**Chapter:** jpackage Basics  
**Applies to:** Java 16 and later; jpackage remains the standard Java application packaging tool in modern JDKs.

`jpackage` creates an application image or native installation package for a Java application. Beyond JARs and the runtime, a complete package typically needs platform-appropriate icons, display metadata, and custom resources for the installer. These two options serve different purposes:

- `--icon`: specifies the icon file for the application package.
- `--resource-dir`: specifies a directory containing custom packaging resources to override jpackage's default resources. Scope of use depends on the JDK; in Java 16 jpackage, this option is used when creating native application packages.

The key distinction is between **packager** resources and resources **read by the application at runtime**. `--resource-dir` is for jpackage resource overrides; images, configuration, or data that the program needs to read at runtime should be packaged inside the JAR or placed in the application's input directory. Some newer JDKs also provide `--app-content` to add extra content to the application payload; that option is not part of the Java 16 jpackage baseline.

## 1. jpackage and Two Output Types

`jpackage` was introduced in earlier releases and became a finalized tool in Java 16 via JEP 392. The tool supports creating:

| Output | Purpose |
| --- | --- |
| `app-image` | Application directory with required launcher and runtime, suitable for testing or folder-based distribution |
| `msi`, `exe` | Native Windows installers |
| `pkg`, `dmg` | macOS installers or distribution disk images |
| `deb`, `rpm` | Native Linux installation packages |

Native packages integrate better with the platform: launcher, icons, metadata, and OS-native install/uninstall mechanisms. `app-image` is useful for verifying contents before creating an installer.

`jpackage` builds packages for the platform it is running on. Build and test each format on the target operating system; do not treat `--type` as a cross-compilation mechanism for native installers across Windows, macOS, and Linux.

## 2. Specifying an Icon with --icon

The option takes the form:

```sh
jpackage --icon path/to/application-icon
```

The icon must match the target platform. Common formats:

| Platform | Common Format | Recommendation |
| --- | --- | --- |
| Windows | `.ico` | Include multiple sizes in the ICO file so it renders cleanly across different locations |
| macOS | `.icns` | Use an ICNS icon set with required sizes/scales |
| Linux | `.png` | Use a PNG at an appropriate resolution; check how the desktop environment renders the icon |

These are platform format conventions. Check the requirements of the exact JDK and operating system you are packaging for instead of renaming file extensions to fake another format.

Example on Linux:

```sh
jpackage --type app-image \
  --name AcmeDesk \
  --input build/libs \
  --main-jar acme-desk.jar \
  --main-class com.acme.desktop.Main \
  --icon packaging/icons/acme.png \
  --dest build/image
```

Windows example replacing the icon with an ICO file:

```powershell
jpackage --type app-image --name AcmeDesk --input build/libs --main-jar acme-desk.jar --main-class com.acme.desktop.Main --icon packaging/icons/acme.ico --dest build/image
```

macOS example using an ICNS file:

```sh
jpackage --type app-image \
  --name AcmeDesk \
  --input build/libs \
  --main-jar acme-desk.jar \
  --main-class com.acme.desktop.Main \
  --icon packaging/icons/acme.icns \
  --dest build/image
```

These examples assume `build/libs` contains the main JAR and required dependencies. Icon paths are resolved relative to the working directory where the command runs. For repeatable builds, use relative paths inside the repository or pass absolute paths resolved by the pipeline.

## 3. Where Are Icons Packaged and How Are They Verified?

`--icon` supplies the icon for the application package according to platform rules. The JDK may convert or place the resource into the corresponding application image/installer structure. Do not assume the source icon file is copied verbatim to an identical path on every OS.

After creating `app-image`:

1. Open the output directory and confirm the launcher was created.
2. Run the launcher on the target OS to check the icon in the application.
3. Check shortcuts/menu entries if the installer creates them.
4. Create a native installer and verify the icon in the installer UI, application list, and installed application.
5. Check common display sizes, light/dark themes, and high-DPI rendering if targeting desktop environments.

If the icon does not appear, inspect the actual file format, path, file contents, build options, and desktop environment icon cache. Renaming `.png` to `.ico` or `.icns` does not convert the file contents.

## 4. What Is --resource-dir Used For?

The option takes the form:

```sh
jpackage --resource-dir path/to/package-resources
```

This directory holds resource overrides recognized by jpackage when creating an application image or installer. Depending on the platform and package type, resources may be templates, metadata, or installer/launcher-specific assets. When a matching override file is present, jpackage uses the custom file instead of the default resource.

`--resource-dir` does not mean "copy every file in this directory into the application's working directory for Java code to read." An arbitrary file placed here does not automatically become a classpath resource or runtime data.

Distinguishing the options:

| Need | How to Provide |
| --- | --- |
| Application icon | `--icon` |
| Override templates or packaging resources supported by jpackage | `--resource-dir` |
| Put runtime files/directories into the application image on Java 16 | Place in the `--input` directory; all files inside are packaged |
| Put additional content into application payload on certain newer JDKs | `--app-content`, if `jpackage --help` of the active JDK supports this option |
| Supply main JAR and dependencies | `--input`, `--main-jar`, or corresponding module settings |
| Resources Java needs to read with `getResource()` | Package inside the application's JAR/modules |

## 5. Organizing Resources by Platform

Do not share one resource directory across all platforms if it contains OS-dependent templates or metadata. Organize repository sources by purpose:

```text
packaging/
  icons/
    acme.png
    acme.ico
    acme.icns
  jpackage/
    linux/
      (override resources supported by target JDK)
    windows/
      (override resources supported by target JDK)
    macos/
      (override resources supported by target JDK)
  app-content/
    (resources to place alongside application image)
```

When creating a native package on Linux, pass `packaging/jpackage/linux`; on Windows, pass `packaging/jpackage/windows`; on macOS, pass `packaging/jpackage/macos`. Each directory should contain only override files supported by the corresponding jpackage version and package type.

Do not invent filenames and expect jpackage to use them. Override resource names and formats depend on platform, package type, and JDK version. Use the `jpackage` documentation for your build JDK and its default resources as your reference; copy into the repository only the files you actually need to customize.

The JDK 16 jpackage guide gives several examples of resource overrides:

| Platform/Package Type | Example Resource | Purpose |
| --- | --- | --- |
| Linux | `<launcher-name>.png`, `<launcher-name>.desktop` | Launcher icon and desktop entry |
| Linux DEB | `control`, `preinst`, `prerm`, `postinst`, `postrm`, `copyright` | Package metadata and install/uninstall scripts |
| Linux RPM | `<package-name>.spec` | RPM build specification |
| macOS | `<launcher-name>.icns`, `Info.plist`, `Runtime-Info.plist` | Bundle icon and metadata |
| Windows | `<launcher-name>.ico`, `main.wxs`, `overrides.wxi` | Launcher icon and WiX templates |

These are examples from the JDK 16 guide, not an immutable list across all JDKs. Use `--verbose` to see the exact filenames expected by the current jpackage version. If a resource has its own command-line option such as `--icon`, prefer that option; in most cases, command-line values take precedence over an override file serving the same purpose.

## 6. Linux Packaging Example with Icon and Resource Override

Suppose the Linux pipeline has prepared:

- `build/libs/acme-desk.jar`: main application.
- `packaging/icons/acme.png`: Linux icon.
- `packaging/jpackage/linux/`: valid override resources for the Linux package type being built.

Create the application image first:

```sh
jpackage --type app-image \
  --name AcmeDesk \
  --input build/libs \
  --main-jar acme-desk.jar \
  --main-class com.acme.desktop.Main \
  --icon packaging/icons/acme.png \
  --dest build/image
```

After verifying the application image, create the DEB package:

```sh
jpackage --type deb \
  --name AcmeDesk \
  --input build/libs \
  --main-jar acme-desk.jar \
  --main-class com.acme.desktop.Main \
  --icon packaging/icons/acme.png \
  --resource-dir packaging/jpackage/linux \
  --dest build/packages
```

If the resource directory is empty or no overrides are needed, omit `--resource-dir`. There is no need to create a directory just to pass an empty path.

## 7. Windows and macOS Packaging Examples

Windows MSI:

```powershell
jpackage --type msi --name AcmeDesk --input build/libs --main-jar acme-desk.jar --main-class com.acme.desktop.Main --icon packaging/icons/acme.ico --resource-dir packaging/jpackage/windows --win-menu --win-shortcut --dest build/packages
```

macOS DMG:

```sh
jpackage --type dmg \
  --name AcmeDesk \
  --input build/libs \
  --main-jar acme-desk.jar \
  --main-class com.acme.desktop.Main \
  --icon packaging/icons/acme.icns \
  --resource-dir packaging/jpackage/macos \
  --dest build/packages
```

The `--win-menu` and `--win-shortcut` options are Windows-only. Do not include them in macOS or Linux build commands. Likewise, MSI resource overrides should not be used for DMG, DEB, or RPM.

The build machine must have the native packaging tools required by the platform. Check error messages and JDK documentation if WiX/Windows toolchains, Linux packaging tools, or macOS packaging/signing tools are missing.

## 8. Runtime Resources Should Use the Input Directory or JAR

Suppose the application needs a `templates` directory at runtime. Do not put this directory in `--resource-dir` expecting Java to find it automatically.

With Java 16 jpackage, place runtime files inside the input directory. Everything in that directory is added to the application image:

```text
build/package-input/
  acme-desk.jar
  templates/
    default.json
  config/
    defaults.properties
```

Example creating an application image:

```sh
jpackage --type app-image \
  --name AcmeDesk \
  --input build/package-input \
  --main-jar acme-desk.jar \
  --main-class com.acme.desktop.Main \
  --dest build/image
```

Or package immutable resources inside the JAR and read them via the class loader:

```java
try (var input = AcmeDesk.class.getResourceAsStream("/templates/default.json")) {
    if (input == null) {
        throw new IllegalStateException("Missing default template");
    }
    // Read template content.
}
```

Choose the approach matching the data's lifecycle:

- Immutable resources tied to the application version: package inside the JAR/module.
- Files that need to live in the application image on Java 16: place in the `--input` directory.
- On newer JDKs that have `--app-content`, you can use that option for additional content; check `jpackage --help` on the exact JDK before using it.
- Templates serving installer/application image creation: use `--resource-dir` if it is a resource override type supported by jpackage.

## 9. Overriding Default Resources in a Controlled Way

When customizing resources:

1. Determine the exact package type and target platform.
2. Check the list of resource overrides supported by the target JDK version.
3. Use the matching default template as a base, preserving placeholders and structure required by jpackage.
4. Edit only what is necessary, such as metadata, templates, or installer resources.
5. Store customized versions in source control; never edit files directly inside the JDK installation directory.
6. Build a new native package and test the result in the target environment.
7. When upgrading the JDK, compare default templates again and verify that overrides remain compatible.

To see the exact default resource names chosen by the active JDK:

```sh
jpackage --type deb --input build/libs --main-jar acme-desk.jar \
  --main-class com.acme.desktop.Main --name AcmeDesk \
  --verbose --temp build/jpackage-temp
```

`--temp` must point to a new or empty directory. Combining `--verbose` with a preserved temporary directory lets you inspect the exact resources/templates the tool uses. Replace `deb` with a package type valid on your actual build platform.

Resource overrides are tied to jpackage implementation details. A template may change across JDKs or package types; do not treat internal override files as an immutable API unless documented as such.

## 10. Securing Installer Resources and Packaged Content

Some custom resources participate in installation or uninstallation. For instance, scripts or package metadata may be executed by the installer with system privileges. Therefore:

- Review all scripts and templates before adding them to `--resource-dir`.
- Do not download resource overrides from untrusted sources in a release pipeline.
- Do not place passwords, signing keys, or tokens inside the resource directory.
- Do not embed user data or secrets inside installer templates.
- Keep resource changes reviewable under version control.
- Build packages from a clean workspace or verified build artifacts to avoid pulling unintended files into the package.

`--resource-dir` is a packaging input. Treat it as part of your build configuration and control write access just like source code.

## 11. Common Errors

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Icon does not appear | Wrong platform format, wrong path, or invalid icon file | Verify the actual file, format, and re-run on the target OS |
| Installer uses default icon | Icon not passed in the package creation command or wrong resource override | Verify `--icon` in the right command and package type |
| Resource override is ignored | Wrong filename, wrong directory, or resource unsupported for the package/JDK | Check documented resource overrides for the exact JDK |
| Runtime file not found | Application file was placed in `--resource-dir` | Package inside JAR or place inside `--input` on Java 16 |
| Building on one OS fails to produce another OS's package | jpackage is not a cross-compiler for native installers | Run pipeline jobs on each target platform |
| Package changes after JDK upgrade | Template/resource override depends on jpackage version | Compare templates and retest package on the new JDK |

When diagnosing issues, record the full jpackage command, JDK version, OS, package type, and resource directory used. Only with this data can the packaging process be reproduced accurately.

## 12. Pre-Release Checklist

1. Is the icon in the true format required by the target platform?
2. Does the `--icon` path exist on the build machine and get included in the pipeline?
3. Was the icon verified in both the actual application image and installer?
4. Does the resource directory contain only overrides supported by the target JDK's jpackage?
5. Are resource overrides separated across Linux, Windows, and macOS?
6. Are runtime files packaged inside the JAR or `--input` directory?
7. Did you avoid using `--resource-dir` as a catch-all directory for application assets?
8. Were templates and installer scripts reviewed and committed to version control?
9. Are there no secrets or signing keys inside the resource directory?
10. Was the native package built on the exact target OS?
11. Were resource overrides re-verified after upgrading the JDK?
12. Are the build command, JDK version, and package type recorded for release reproducibility?

**Key Takeaway:** Use `--icon` to specify the application package icon in the platform's format. Use `--resource-dir` to supply resource overrides supported by jpackage; in Java 16 jpackage, this option is used when creating native application packages. Runtime resources belong in the JAR or `--input` directory; `--app-content` is only for newer JDKs that support it. Separate resources by OS/package type, re-verify when upgrading JDKs, and review all templates/scripts before releasing.

## Official Documentation

- [JEP 392 — Packaging Tool, delivered in Java 16](https://openjdk.org/jeps/392).
- [Java SE 16 `jpackage` Tool — options and package types](https://docs.oracle.com/en/java/javase/16/docs/specs/man/jpackage.html).
- [Java SE 16 Packaging Tool User's Guide — Override jpackage Resources](https://docs.oracle.com/en/java/javase/16/jpackage/override-jpackage-resources.html).
- [Java SE 26 `jpackage` Tool — `--icon`, `--resource-dir`, `--app-content`, and package types](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jpackage.html).
- [Java SE 26 `jpackage` Tool — examples and platform-specific options](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jpackage.html#examples).
- [Java SE 26 `java` Launcher — running applications and runtime images](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html).
