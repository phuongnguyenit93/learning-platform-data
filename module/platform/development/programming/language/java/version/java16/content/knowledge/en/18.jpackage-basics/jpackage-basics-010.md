# Setting --name, --app-version, --vendor, and --description

`jpackage` is a tool for packaging Java applications into an application image or native installation package. Starting in Java 16, this tool became a production-ready feature under JEP 392. The four options `--name`, `--app-version`, `--vendor`, and `--description` supply application identification metadata during packaging.

These values help users and software management tools recognize the product name, version, and publisher. They do not modify source code, the JAR manifest, or dependency versions. To keep release information consistent, manage the version in the build process and pass the same value to `jpackage`.

## 1. Application Metadata in jpackage

`jpackage` takes a built Java application along with required resources, then creates an application image with a bundled runtime or a platform-native installation package. Metadata is descriptive information about the application, such as product name, release version, publisher, and a short description.

| Option | Meaning | Default Value |
|---|---|---|
| `--name` or `-n` | Name of the application and/or package | Main JAR or module name if omitted |
| `--app-version` | Version of the application and/or package | `1.0` |
| `--vendor` | Vendor/publisher | None |
| `--description` | Application description | None |

These are generic options of `jpackage` in Java 16. How they are stored and displayed depends on the package type and platform. Not every application image presents metadata in the same way a native installer does.

## 2. Preparing Inputs

The examples in this lesson use a non-modular application:

```text
project/
  build/
    package-input/
      inventory-desktop.jar
      lib/
        database-driver.jar
```

The directory passed to `--input` contains the main JAR and libraries to be packaged. The `--main-jar` value is the JAR filename relative to the input directory. If the manifest does not declare a main class, also pass `--main-class`.

Check the active JDK's tool and options:

```bash
jpackage --version
jpackage --help
```

From Java 16 onward, the tool's module is `jdk.jpackage`. `jpackage` was an incubator tool in JDK 14 and 15; starting in JDK 16, it is a production-ready tool under JEP 392.

## 3. Setting --name

`--name` sets the name of the application and/or package. This name is typically used for the application image name, primary launcher, and generated package name.

```bash
jpackage --type app-image --input build/package-input --name "Inventory Desk" --main-jar inventory-desktop.jar --main-class vn.example.inventory.Main --dest build/package-output
```

If `--name` is omitted, `jpackage` uses the main JAR or module name as the default. An internal JAR filename does not necessarily match the product name users should see.

Choose a readable name that stays consistent across documentation, installers, and launchers. Avoid embedding the version in the name when the version is already managed via `--app-version`.

Some platforms have separate options for names in specific contexts. Linux has `--linux-package-name` to specify a different package name; macOS has `--mac-package-name` for the name shown in the menu bar. Those options serve specific purposes and do not replace the general role of `--name`.

## 4. Setting --app-version

`--app-version` specifies the application and/or package version:

```bash
jpackage --type app-image --input build/package-input --name "Inventory Desk" --app-version 2.4.1 --main-jar inventory-desktop.jar --main-class vn.example.inventory.Main --dest build/package-output
```

If this option is omitted, the default version is `1.0`. The version typically appears in the generated package filename, such as `Inventory Desk-2.4.1` before the extension depending on the installer type.

Use a consistent versioning convention, such as `2.4.1`, `2.5.0`, and `3.0.0`. This is a release convention chosen by the development team, not a mandatory syntax enforced by `jpackage`. Underlying native package formats and packaging tools may impose their own rules on the version field. Dot-separated numeric formats are usually the most compatible; test on the target platform if you need pre-release suffixes or complex metadata.

### --app-version Does Not Update Versions Inside the JAR

`--app-version` describes the version of the generated application/package. It does not modify:

- `Implementation-Version` in `MANIFEST.MF`.
- Artifact versions managed by Maven or Gradle.
- Dependency library versions.
- Constants or About dialogs written inside the application.

If the product displays a version in its UI, feed the same value from the build process to both the packaging metadata and the information used by the application. Avoid situations where the installer says 2.4.1 while the About screen shows 2.3.0.

## 5. Setting --vendor

`--vendor` records the vendor or publisher name of the application:

```bash
jpackage --type app-image --input build/package-input --name "Inventory Desk" --app-version 2.4.1 --vendor "Example Software Ltd." --main-jar inventory-desktop.jar --main-class vn.example.inventory.Main --dest build/package-output
```

There is no default vendor. If the package needs to identify the publisher, pass an explicit value.

The vendor name should stay consistent across releases, use the legal or brand name of the publisher, and avoid exposing confidential internal information.

`--vendor` is strictly text metadata supplied by the developer. It does not digitally sign the package, verify the organization, or automatically establish trusted publisher status on the operating system. If installer or bundle signing is required, configure a separate platform-specific signing process.

## 6. Setting --description

`--description` sets a short description for the application:

```bash
jpackage --type app-image --input build/package-input --name "Inventory Desk" --app-version 2.4.1 --vendor "Example Software Ltd." --description "Desktop application for inventory management" --main-jar inventory-desktop.jar --main-class vn.example.inventory.Main --dest build/package-output
```

There is no default description. Values containing spaces must be quoted so the shell passes them as a single argument.

A good description should state the primary function, be concise, and be clear to the person installing it. Examples:

```text
Desktop application for inventory management
Tool for viewing and exporting operational reports
Client application for connecting to the company service
```

`--description` is package metadata. It does not generate a README, landing page, help docs, or About content inside the application. Those contents must be supplied as separate resources.

## 7. Combining All Four Options

Example packaging an application image for a non-modular application:

```bash
jpackage --type app-image --input build/package-input --name "Inventory Desk" --app-version 2.4.1 --vendor "Example Software Ltd." --description "Desktop application for inventory management" --main-jar inventory-desktop.jar --main-class vn.example.inventory.Main --dest build/package-output
```

This command reads the files in `build/package-input`, uses `inventory-desktop.jar` as the main JAR, runs `vn.example.inventory.Main`, sets the application name, version, vendor, and description, and writes the application image into `build/package-output`.

`--type app-image` creates an application image for testing or distribution as appropriate. It does not create a native installer such as MSI or DEB.

## 8. Creating a Native Installer with the Same Metadata

After verifying the application image, you can create an installation package on the target platform. Example on Windows:

```powershell
jpackage --type msi --input build/package-input --name "Inventory Desk" --app-version 2.4.1 --vendor "Example Software Ltd." --description "Desktop application for inventory management" --main-jar inventory-desktop.jar --main-class vn.example.inventory.Main --dest build/packages
```

On Linux, choose `deb` or `rpm` according to the distribution. On macOS, you can create `dmg` or `pkg` depending on distribution goals.

Native packages must be built on the corresponding platform. `jpackage` does not support cross-packaging to build a Windows installer from macOS or a Linux installer from Windows. The tool also needs platform-specific helper software; Java 16 requires WiX on Windows to create EXE/MSI installers.

Use identical metadata across builds of the same release so the product name, version, and vendor stay consistent. Metadata display interfaces across Windows Installer, Linux package managers, and macOS bundles may differ.

## 9. Where Is Metadata Used?

Sharing a general purpose across the four options does not mean they appear in the exact same place on every operating system.

| Metadata | Common Role |
|---|---|
| Name | Application image, launcher, and package name |
| App version | Application/package version and part of the package filename |
| Vendor | Publisher recorded in package metadata when supported by the format |
| Description | Package description when supported by the format |

Java 16 packaging documentation illustrates setting name, version, description, and vendor on Windows. When moving to Linux or macOS, inspect the generated package metadata and how the platform's software manager displays it.

Do not assume that a string passed successfully on the command line will certainly appear in every OS screen. Application images and native installers serve different purposes; package managers also have their own ways of representing metadata.

## 10. Distinguishing name from Platform-Specific Names

`--name` is the general application/package name. Some platforms offer additional options for identifiers or specialized display names:

| Platform | Option | Role |
|---|---|---|
| Linux | `--linux-package-name` | Linux package name |
| macOS | `--mac-package-name` | Application name displayed in the menu bar |
| macOS | `--mac-package-identifier` | Unique application identifier |

Example on macOS:

```bash
jpackage --type dmg --input build/package-input --name "Inventory Desk" --mac-package-name "Inventory" --mac-package-identifier "com.example.inventory" --app-version 2.4.1 --vendor "Example Software Ltd." --description "Desktop application for inventory management" --main-jar inventory-desktop.jar --main-class vn.example.inventory.Main --dest build/packages
```

`--mac-package-name` has length constraints and a specific display purpose per Java 16 documentation. `--mac-package-identifier` has its own character rules. Do not use platform-specific options on operating systems that do not support them.

## 11. Quoting and Special Characters in Metadata

Values containing spaces must be passed as a single argument:

```bash
jpackage --name "Inventory Desk" --vendor "Example Software Ltd." --description "Desktop application for inventory management" ...
```

In PowerShell, double quotes also group space-separated words into a single argument. For descriptions containing embedded double quotes, escape them according to the active shell's rules.

Bash example:

```bash
jpackage --description "Inventory manager for North warehouse" ...
```

PowerShell example:

```powershell
jpackage --description 'Inventory manager for "North" warehouse' ...
```

Unicode content such as Vietnamese can be passed in metadata, but you need to check the encoding of the terminal, build scripts, and package backend. If packages are built on multiple operating systems, verify that Vietnamese characters display properly in each format's metadata.

Do not put newlines or multi-paragraph text into the description without checking how the package backend handles it. A short single-line description is easier to manage.

## 12. Centralizing Metadata Management in the Build Process

Do not copy name, version, vendor, and description arbitrarily across multiple release commands. Manage them from a single configuration source in the project or pipeline.

Conceptual example of a release config file:

```text
APP_NAME=Inventory Desk
APP_VERSION=2.4.1
APP_VENDOR=Example Software Ltd.
APP_DESCRIPTION=Desktop application for inventory management
```

The pipeline can read these values and pass them into `jpackage`. Implementation details depend on the build tool and CI in use.

Benefits:

- Windows, Linux, and macOS builds use the exact same version.
- Vendor and product name do not diverge across installers.
- Metadata changes can be reviewed in source control history.
- The release process is easily reproducible.
- Reduces manual typing errors across commands.

Do not store signing secrets, passwords, or private keys in metadata files. The options in this lesson are strictly for descriptive package information.

## 13. Verifying Metadata After Packaging

After running `jpackage`, verify the generated artifact and its metadata according to the target format.

Verification workflow:

1. Confirm the application image or installer appears in the `--dest` directory.
2. Check the directory, launcher, or package filename against `--name` and `--app-version`.
3. Use OS tools to inspect package metadata if supported by the format.
4. Check whether vendor and description are recorded accurately.
5. Test-install the package in a clean environment of the target platform.
6. Launch the application and verify the displayed name, functionality, and bundled runtime.
7. Archive the artifact and build command so the release can be reproduced.

For an application image, verify the directory layout, launcher, configuration file, and runtime. For a native installer, inspect metadata using the corresponding OS tool or package manager.

The output filename alone is not enough to prove all metadata was recorded accurately. Vendor and description must be verified inside the package metadata if required for release.

## 14. Common Errors

**Omitting `--name` and being surprised when the product name is the JAR name.** If omitted, jpackage uses the main JAR or module name. Set the product name explicitly.

**Embedding the version in `--name`.** This causes the launcher and application image names to change with every release. Manage the version with `--app-version`.

**Assuming `--app-version` updates the JAR manifest.** The option only sets the version for the generated application/package. Updating metadata inside the JAR must be done during the application build step.

**Omitting vendor and description while expecting the OS to infer them.** These two options have no defaults. Supply them if the package needs to display that information.

**Treating vendor as a digital signature.** Vendor is plain-text metadata. To authenticate the publisher and protect package integrity, a separate signing process is required.

**Using `--name` to replace every platform-specific name.** Linux and macOS have dedicated options for package name, menu bar name, or application identifier.

**Not quoting values with spaces.** The shell may split a single metadata field into multiple arguments. Wrap strings with appropriate quotes.

**Assuming metadata displays identically on app-image and installer.** An application image is not a native installer. Verify artifacts and package metadata per specific format.

**Using one build machine to package for all operating systems.** jpackage must run on the target platform and may require platform-specific packaging tools.

**Not checking the version against the package backend.** A version valid under project conventions may not be valid for every native package format. Use a compatible format and test on the target platform.

## 15. Summary

- `jpackage` became a production-ready tool in Java 16 under JEP 392.
- `--name` sets the application and/or package name; defaults to the main JAR or module name.
- `--app-version` sets the application/package version; defaults to `1.0`.
- `--vendor` identifies the publisher and has no default.
- `--description` describes the application and has no default.
- Values containing spaces must be quoted according to the shell.
- `--app-version` does not modify the manifest or dependency versions.
- `--vendor` does not replace package signing or publisher verification.
- Metadata is represented differently depending on application image, installer, and OS.
- `--linux-package-name`, `--mac-package-name`, and `--mac-package-identifier` have platform-specific roles.
- Native installers must be built on the target platform and require corresponding helper tools.
- Inspect metadata in the actual artifact after packaging.

When managing these four metadata options consistently, the development team can produce clearly identifiable application images and installers, track versions cleanly, and provide reliable release information to users. Treat these values as part of the release process and verify them on the native packages that users will install.

## References

- [JEP 392 – Packaging Tool](https://openjdk.org/jeps/392) — promoted jpackage to a production-ready tool in Java 16.
- [The jpackage Command – Java SE 16](https://docs.oracle.com/en/java/javase/16/docs/specs/man/jpackage.html) — name, app-version, vendor, description options and tool syntax.
- [Packaging Tool User's Guide – Java SE 16](https://docs.oracle.com/en/java/javase/16/jpackage/) — preparing applications, application images, and native packages.
- [Basic Packaging – Java SE 24](https://docs.oracle.com/en/java/javase/24/jpackage/basic-packaging.html) — metadata examples and default behavior in modern documentation.
