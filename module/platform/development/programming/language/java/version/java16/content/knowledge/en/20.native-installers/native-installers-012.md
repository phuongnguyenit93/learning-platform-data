# Handling Versions, Package Names, and Installer Format Constraints

When releasing a Java application with **jpackage**, the same release can be packaged as MSI/EXE on Windows, PKG/DMG on macOS, and DEB/RPM on Linux. Each operating system has its own rules for version numbers, application names, package names, and version comparison during upgrades.

Therefore, do not take an arbitrary SemVer string and pass it verbatim into every installer. Maintain a canonical release version for the application, then map it to valid values for each platform. At the same time, keep package identifiers stable so operating systems recognize new versions as upgrades to the installed application.

In the Java 16 module, **jpackage** is already a stable packaging tool and the options below remain useful in modern Java. This lesson covers **--app-version**, **--name**, **--linux-package-name**, **--linux-app-release**, **--mac-package-name**, **--mac-package-identifier**, and **--win-upgrade-uuid**, along with constraints of Windows Installer, macOS bundles, DEB, and RPM.

## 1. Distinguishing Name and Version Types

An application has multiple identifying values. They are not interchangeable:

| Value | Role | Example |
|---|---|---|
| Display name | Name visible to the user | Inventory Desk |
| Package name | Name used by package manager to install/upgrade/remove | inventory-desk |
| Application version | Product version managed by the development team | 2.4.1 |
| Package revision | Repackaging iteration of the same application version | 1 |
| Bundle identifier | macOS application identifier | com.example.inventory |
| Upgrade UUID | Identifies Windows MSI family across releases | A stable GUID |
| Build number | Identifier for a specific build | 57 |

Related jpackage options:

| Option | Meaning |
|---|---|
| **--name** | Application and/or package name. |
| **--app-version** | Application and/or package version. |
| **--linux-package-name** | Linux package name; defaults to the application name. |
| **--linux-app-release** | RPM Release field or DEB Debian revision. |
| **--mac-package-name** | Short application name displayed in the macOS menu bar. |
| **--mac-package-identifier** | macOS application bundle identifier. |
| **--win-upgrade-uuid** | UUID identifying MSI versions belonging to the same upgrade family. |

For example, Inventory Desk may use display name Inventory Desk, package name `inventory-desk`, version `2.4.1`, and bundle identifier `com.example.inventory`. When releasing `2.4.2`, keep package name and bundle identifier unchanged; increment only the version according to platform rules.

## 2. Designing a Canonical Version Source

Manage a canonical release version in the build process, for example:

~~~text
APP_VERSION=2.4.1
PACKAGE_REVISION=1
BUILD_NUMBER=57
~~~

The three values serve different purposes:

- `APP_VERSION` changes when the product has a new release.
- `PACKAGE_REVISION` changes when repackaging the same application version, such as fixing metadata, altering install scripts, or rebuilding the package.
- `BUILD_NUMBER` identifies a CI build run. Not every installer format has a dedicated field for this value.

Example mapping of a stable release:

| Platform | Version Value Used in Package |
|---|---|
| Windows MSI/EXE | 2.4.1 |
| macOS app bundle | 2.4.1 |
| Debian DEB | 2.4.1-1 |
| RPM | 2.4.1-1 |

Do not arbitrarily append the package revision to **--app-version**. On Linux, jpackage provides **--linux-app-release** to keep revision separate from application version. On Windows and macOS, version fields have their own limits and do not necessarily hold build numbers.

## 3. Using --app-version and --name

Basic example:

~~~bash
jpackage \
  --type app-image \
  --name InventoryDesk \
  --app-version 2.4.1 \
  --input build/input \
  --main-jar inventory-app.jar \
  --main-class com.example.inventory.Main \
  --dest build/app-image
~~~

Where:

- **--name** sets the application name used during packaging.
- **--app-version** sets the application/package version.
- **--dest** specifies the output directory.

**--name** is not the package version. **--app-version** is also not the Linux package revision. Changing **--name** arbitrarily between versions can alter bundle, installer, or shortcut names and complicate upgrades. Keep the name stable for the same product unless executing a deliberate rebranding and package transition plan.

Output filenames may contain name, version, and architecture. Renaming an MSI/DEB/RPM file after creation does not alter metadata inside the package; package managers still identify it by the packaged fields.

## 4. Windows: MSI ProductVersion Has a Three-Field Limit

For MSI, Windows Installer uses the **ProductVersion** field to compare product versions. The standard format is:

~~~text
major.minor.build
~~~

Per-field limits:

| Field | Maximum Value |
|---|---:|
| Major | 0–255 |
| Minor | 0–255 |
| Build/update | 0–65,535 |

Windows Installer uses only the first three fields. If a fourth field is present, it is ignored during version comparison. jpackage on Windows also validates component count and MSI limits.

Therefore, use values such as:

~~~text
2.4.1
2.4.2
3.0.0
~~~

Do not use full SemVer strings with suffixes:

~~~text
2.4.1-rc.1
2.4.1+build.57
2.4.1.57
~~~

These strings are unsuitable directly as MSI ProductVersion. The fourth field does not distinguish builds in Windows Installer, while letters and plus signs do not fit the three-number format required by MSI.

Example creating an MSI:

~~~powershell
jpackage --type msi --name InventoryDesk --app-version 2.4.1 --win-upgrade-uuid 8A3B0C72-5F21-4E9D-9C16-2B7F4D0A6E31 --input build\input --main-jar inventory-app.jar --main-class com.example.inventory.Main --dest dist
~~~

EXEs created by jpackage are also built on Windows installer technology and require valid versions per that packaging workflow. Inspect ProductVersion in the embedded MSI inside the EXE installer if metadata verification is needed.

## 5. Windows: Version, ProductCode, and UpgradeCode

MSIs contain several distinct codes:

- **ProductVersion** represents the product version and participates in upgrade detection.
- **ProductCode** identifies a specific product in Windows Installer.
- **UpgradeCode** identifies a product family across multiple releases.

The **--win-upgrade-uuid** option sets UpgradeCode. Keep the same GUID for versions belonging to the same product:

~~~powershell
$upgradeUuid = "8A3B0C72-5F21-4E9D-9C16-2B7F4D0A6E31"
jpackage --type msi --name InventoryDesk --app-version 2.4.2 --win-upgrade-uuid $upgradeUuid --input build\input --main-jar inventory-app.jar --main-class com.example.inventory.Main --dest dist
~~~

Do not generate a new UpgradeCode on every CI run. If the GUID changes, the new MSI may not recognize the old MSI as belonging to the same family. ProductCode is managed separately under Windows Installer rules; never reuse UpgradeCode as ProductCode.

Incrementing a version does not automatically guarantee upgrades work. You must verify that the new MSI has a higher ProductVersion under the three-field rule, the same UpgradeCode, and the exact same installation context as the old version.

## 6. Windows: Keeping the Product Name Stable

On Windows, **--name** is the application/package name used by jpackage to create the installer and launcher. You should:

- Use a stable product name easily recognizable in Apps/Programs.
- Avoid embedding versions in **--name**, such as changing `InventoryDesk24` to `InventoryDesk25` every release if it is still the same product.
- Avoid putting build info or architecture into the display product name.
- Keep UpgradeCode stable across versions.
- If a separate beta/preview channel is needed, design a distinct product name and UpgradeCode to prevent preview MSIs from accidentally upgrading or removing stable builds.

Example:

~~~text
Product name: InventoryDesk
Version: 2.4.1
UpgradeCode: kept constant across 2.x releases
~~~

## 7. macOS: Bundle Name, Bundle Identifier, and Version

macOS app bundles store metadata in `Contents/Info.plist`. Important values:

| Info.plist Key | Meaning |
|---|---|
| CFBundleIdentifier | Application identifier, usually reverse-DNS. |
| CFBundleName | Short bundle name. |
| CFBundleShortVersionString | Release version displayed to users. |
| CFBundleVersion | Build version used to identify each build. |

jpackage provides:

- **--name** for application/bundle name.
- **--mac-package-name** for the application name shown in the menu bar.
- **--mac-package-identifier** for the bundle identifier.
- **--app-version** for application/package version.

Example:

~~~bash
jpackage \
  --type pkg \
  --name InventoryDesk \
  --app-version 2.4.1 \
  --mac-package-name Inventory \
  --mac-package-identifier com.example.inventory \
  --input build/libs \
  --main-jar inventory-app.jar \
  --main-class com.example.inventory.Main \
  --dest dist
~~~

Per the JDK 16 man page, **--mac-package-name** must be shorter than 16 characters to fit the menu bar and application info window. Pick a short, recognizable name like `Inventory`; keep the bundle identifier stable like `com.example.inventory`.

Do not embed versions in the bundle identifier. For instance, do not change `com.example.inventory.v2` for every 2.x release if it remains the same application; a new bundle identifier may cause macOS and distribution tools to treat it as a different application.

## 8. macOS: Version Limits in Info.plist

Apple specifies **CFBundleShortVersionString** as a release version made of three period-separated integers, for example:

~~~text
2.4.1
~~~

The value contains only digits and periods. Do not use suffixes like `-rc1`, `+build57`, or letters.

**CFBundleVersion** is the build version, consisting of one to three period-separated integers. Apple uses this value to identify individual builds; for Mac apps, the build version must be incremented before distributing a new build.

In default macOS app bundles created by JDK 16 jpackage, **--app-version** is written to `CFBundleShortVersionString` and used as `CFBundleVersion` if the value fits that key's syntax. Thus, the default configuration uses the same value for release version and build version. The JDK 16 jpackage CLI has no separate option like `--mac-build-version` to pass the two values independently.

Keep this in mind when submitting multiple builds of the same release to App Store Connect or using update systems that compare **CFBundleVersion**. Inspect `Info.plist` after creating the app image:

~~~bash
/usr/libexec/PlistBuddy -c 'Print :CFBundleShortVersionString' build/mac/InventoryDesk.app/Contents/Info.plist
/usr/libexec/PlistBuddy -c 'Print :CFBundleVersion' build/mac/InventoryDesk.app/Contents/Info.plist
~~~

If the release workflow requires a build number independent of the displayed version, design a bundle customization step prior to signing and notarization, or use a packaging workflow capable of managing both fields separately. Never edit `Info.plist` after signing because it invalidates the code signature.

## 9. Linux: Separating Package Name, Application Version, and Release

On Linux, jpackage provides separate values:

- **--name**: application name.
- **--linux-package-name**: package name used in DEB/RPM.
- **--app-version**: application/package version.
- **--linux-app-release**: package revision.

Example:

~~~bash
jpackage --type deb --name InventoryDesk --linux-package-name inventory-desk --app-version 2.4.1 --linux-app-release 1 --input build/input --main-jar inventory-app.jar --main-class com.example.inventory.Main --dest dist
~~~

The result has package name `inventory-desk`, application version `2.4.1`, and revision `1`. Keep **--linux-package-name** stable across releases so package managers recognize it as the same product.

The Linux package name differs from the display name. `Inventory Desk` fits user interfaces, while `inventory-desk` fits package managers.

## 10. DEB: Version Structure and Comparison Rules

Debian Policy specifies package versions in the form:

~~~text
[epoch:]upstream_version[-debian_revision]
~~~

Three components:

- **epoch**: optional integer used when upgrade ordering must be corrected due to versioning history changes.
- **upstream_version**: version of the upstream software.
- **debian_revision**: revision of the Debian package.

With jpackage:

| Debian Field | jpackage Option |
|---|---|
| upstream_version | **--app-version** |
| debian_revision | **--linux-app-release** |
| epoch | No dedicated option in the JDK 16 jpackage interface |

Example:

~~~bash
jpackage --type deb --name InventoryDesk --linux-package-name inventory-desk --app-version 2.4.1 --linux-app-release 1 --input build/input --main-jar inventory-app.jar --main-class com.example.inventory.Main --dest dist
~~~

The DEB version is represented as `2.4.1-1`.

When only repackaging the same application version, increment the revision:

| Release | Application Version | Debian Revision | Package Version |
|---|---|---|---|
| Initial | 2.4.1 | 1 | 2.4.1-1 |
| Packaging fix | 2.4.1 | 2 | 2.4.1-2 |
| New app release | 2.4.2 | 1 | 2.4.2-1 |

By Debian convention, the revision typically resets to 1 when the upstream version increases. Do not increment the revision instead of the application version when real software changes occur.

## 11. DEB: Valid Characters and Prereleases

Debian package names must use lowercase `a-z`, digits `0-9`, plus signs, hyphens, and periods; names are at least two characters long and start with an alphanumeric character.

In versions:

- `upstream_version` starts with a digit and may contain digits, letters, periods, plus signs, hyphens, and tildes. If `debian_revision` is absent, `upstream_version` must not contain hyphens.
- `debian_revision` may contain digits, letters, plus signs, periods, and tildes; do not use hyphens inside the revision.
- Debian uses a dedicated version comparison algorithm, not simple lexicographical string sorting.

The tilde character sorts before everything else, making it useful for prereleases:

~~~text
2.4.1~rc1-1
2.4.1~rc2-1
2.4.1-1
~~~

This ordering places RC builds before the stable `2.4.1` release. With jpackage, you can pass an appropriate upstream version and separate revision:

~~~bash
jpackage --type deb --name InventoryDesk --linux-package-name inventory-desk --app-version '2.4.1~rc1' --linux-app-release 1 --input build/input --main-jar inventory-app.jar --main-class com.example.inventory.Main --dest dist
~~~

Before release, inspect the actual `Version` via `dpkg-deb -f`. Do not manually embed epochs or revisions into a single **--app-version** string assuming jpackage will parse it as desired.

## 12. RPM: EVR Structure

RPM compares packages using **EVR**:

~~~text
[epoch:]version-release
~~~

Where:

- **Epoch** is the highest-priority integer; usually omitted and used only when upgrade ordering genuinely needs correcting.
- **Version** is the software version.
- **Release** distinguishes rebuilds of the same version.

With jpackage:

| RPM Field | jpackage Option |
|---|---|
| Version | **--app-version** |
| Release | **--linux-app-release** |
| Epoch | No dedicated option in the JDK 16 jpackage interface |

Example:

~~~bash
jpackage --type rpm --name InventoryDesk --linux-package-name inventory-desk --app-version 2.4.1 --linux-app-release 1 --input build/input --main-jar inventory-app.jar --main-class com.example.inventory.Main --dest dist
~~~

The package has Version `2.4.1` and Release `1`, typically displayed as `2.4.1-1`.

Common release rules:

1. Start Release at 1 for a new version.
2. Increment Release when repackaging the same Version.
3. Reset Release to 1 when the application Version increases.
4. Use Epoch only if versioning scheme changes prevent RPM from ordering new builds properly.

## 13. RPM: Valid Characters and Prereleases

RPM names must not contain spaces; hyphens are allowed in Name. For Version and Release, RPM uses ASCII alphanumeric characters and separators such as periods, underscores, plus signs, tildes, and carets. Do not use hyphens in Version or Release because RPM uses hyphens to separate filename and EVR components.

Example prerelease versions:

~~~text
2.4.1~rc1-1
2.4.1~rc2-1
2.4.1-1
~~~

RPM treats tilde as indicating a version lower than the corresponding official release. With jpackage:

~~~bash
jpackage --type rpm --name InventoryDesk --linux-package-name inventory-desk --app-version '2.4.1~rc1' --linux-app-release 1 --input build/input --main-jar inventory-app.jar --main-class com.example.inventory.Main --dest dist
~~~

Do not use hyphens in **--app-version** values for RPM. If the release system requires an Epoch, use an RPM workflow capable of controlling the Epoch field rather than assuming jpackage has a corresponding option.

## 14. Version Comparison Is Not String Comparison

Package managers use dedicated algorithms to determine which package is newer. For example:

~~~text
2.10.0
2.9.0
~~~

Under numeric version comparison, `2.10.0` is newer than `2.9.0`, even though string sorting puts character `1` before `9`.

Debian compares by epoch, upstream version, and Debian revision. RPM compares by epoch, version, and release. Windows Installer compares the three `ProductVersion` fields. macOS uses bundle metadata and the active distribution/update policy.

Therefore:

- Do not use simple string comparison in release scripts.
- Verify using the platform's package manager or version comparison tools.
- Test upgrading from an older package to a newer package in a clean environment.
- Do not use the fourth MSI version field to distinguish builds.
- Do not use Linux package revisions in place of application versions.

## 15. Platform-Specific Naming and Identifiers

| Platform | Name/Identifier to Keep Stable | Version to Increment |
|---|---|---|
| Windows MSI/EXE | **--name**, **--win-upgrade-uuid** | **--app-version** per three-field ProductVersion |
| macOS PKG/DMG | **--name**, **--mac-package-identifier** | Valid **--app-version** for Info.plist |
| Debian DEB | **--linux-package-name** | **--app-version**; increment **--linux-app-release** on repackage |
| RPM | **--linux-package-name** | **--app-version**; increment **--linux-app-release** on repackage |

Notes:

- Windows: keep Upgrade UUID stable for the same product family; if splitting beta and stable into separate lines, use separate UUIDs.
- macOS: bundle identifier is the application identifier, not the PKG filename; keep it unchanged across updates.
- Debian/RPM: package name is the package manager's key; renaming the package can install a new package instead of upgrading the old one.
- Installer filenames serve only for distribution and archival; they do not replace internal metadata.

## 16. Example Mapping One Release to Four Packages

Assume canonical application version is `2.4.1`, package revision is `1`.

Windows MSI:

~~~powershell
jpackage --type msi --name InventoryDesk --app-version 2.4.1 --win-upgrade-uuid 8A3B0C72-5F21-4E9D-9C16-2B7F4D0A6E31 --input build\input --main-jar inventory-app.jar --main-class com.example.inventory.Main --dest dist
~~~

macOS PKG:

~~~bash
jpackage --type pkg --name InventoryDesk --app-version 2.4.1 --mac-package-name Inventory --mac-package-identifier com.example.inventory --input build/libs --main-jar inventory-app.jar --main-class com.example.inventory.Main --dest dist
~~~

Debian DEB:

~~~bash
jpackage --type deb --name InventoryDesk --linux-package-name inventory-desk --app-version 2.4.1 --linux-app-release 1 --input build/input --main-jar inventory-app.jar --main-class com.example.inventory.Main --dest dist
~~~

RPM:

~~~bash
jpackage --type rpm --name InventoryDesk --linux-package-name inventory-desk --app-version 2.4.1 --linux-app-release 1 --input build/input --main-jar inventory-app.jar --main-class com.example.inventory.Main --dest dist
~~~

Each command must run on the matching operating system and package toolchain. For example, Windows MSI is not built on a Linux runner; macOS PKG/DMG requires a macOS runner.

## 17. Inspecting Metadata After Package Creation

Do not look only at the output filename. Read the actual metadata inside the artifact.

### Windows MSI

Open the MSI with Orca or an MSI database reader and inspect the Property table:

| Property | Value to Check |
|---|---|
| ProductName | Expected product name. |
| ProductVersion | Valid three-field version. |
| UpgradeCode | Stable GUID for the product family. |
| ProductCode | Product code for this specific package. |

If building an EXE, inspect the embedded MSI or corresponding installer metadata.

### macOS

Inspect `Info.plist`:

~~~bash
/usr/libexec/PlistBuddy -c 'Print :CFBundleIdentifier' InventoryDesk.app/Contents/Info.plist
/usr/libexec/PlistBuddy -c 'Print :CFBundleShortVersionString' InventoryDesk.app/Contents/Info.plist
/usr/libexec/PlistBuddy -c 'Print :CFBundleVersion' InventoryDesk.app/Contents/Info.plist
~~~

Verify `CFBundleIdentifier`, display version, and build version have values matching release policy.

### Debian DEB

~~~bash
dpkg-deb -f dist/inventory-desk_2.4.1-1_amd64.deb Package Version Architecture
~~~

### RPM

~~~bash
rpm -qp --qf '%{NAME}\n%{EPOCH}:%{VERSION}-%{RELEASE}\n%{ARCH}\n' dist/inventory-desk-2.4.1-1.x86_64.rpm
~~~

Filenames and architectures in the examples may differ by build environment. Use the exact actual artifact paths.

## 18. Upgrades and Package Renaming

Successful upgrades require preserving the identifiers used by package managers:

- Windows: preserve UpgradeCode and increment ProductVersion per MSI rules.
- macOS: preserve bundle identifier; increment version per bundle metadata and the active update system.
- Debian: preserve package name; the new package version must be considered greater by `dpkg`.
- RPM: preserve Name; the new EVR must be greater than the installed EVR.

Never rename a package just to reflect a version. For example, avoid creating `inventory-desk-2` merely because the app moves from 1.x to 2.x if it is still the same product. Changing the package name can cause package managers to install two packages side by side without upgrading the old one.

If a product name or package identity change is truly necessary, plan the transition:

1. Identify the old package and the new package.
2. Decide whether the new package replaces the old package or installs side by side.
3. Migrate user data and configuration if locations change.
4. Configure upgrade/obsoletes relationships supported by the package manager.
5. Test upgrading from all supported older versions.
6. Publish migration instructions if users need to take action.

## 19. Stable, Beta, and Prerelease Channels

Not all installer formats support the same version strings:

| Channel | Debian | RPM | Windows MSI | macOS Bundle |
|---|---|---|---|---|
| Stable | 2.4.1-1 | 2.4.1-1 | 2.4.1 | 2.4.1 |
| RC | 2.4.1~rc1-1 | 2.4.1~rc1-1 | Use numeric version by internal convention | Use numeric version by internal convention |
| Repackage same release | Increment Debian revision | Increment Release | Increment ProductVersion if a valid MSI update is needed | Increment build/version per distribution policy |

On Windows and macOS, do not append `-rc1` or `+build.57` to versions where platforms require numbers only. If beta needs to install side by side with stable, separate the product identifier or bundle identifier and UpgradeCode for the preview channel. This prevents beta builds from being treated as upgrades to stable or vice versa.

On Linux, tilde characters generally work well to sort prereleases before stable in Debian and RPM comparison algorithms. Always verify ordering using the target distribution's tools.

## 20. Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| jpackage rejects Windows version | Version has letters, plus sign, over three fields, or exceeds MSI limits | Use three numeric fields `major.minor.build` and verify field limits. |
| MSI ignores fourth build number | Windows Installer ignores the fourth version field | Do not use a fourth field to identify updates. |
| New MSI installs side by side with old | UpgradeCode changed or ProductVersion not seen as newer | Keep Upgrade UUID and verify ProductVersion. |
| macOS rejects version | Version contains letters or more than three parts | Use period-separated numeric version. |
| App Store Connect rejects new build | `CFBundleVersion` not incremented or metadata mismatches | Check `Info.plist` and build number policy before signing/uploading. |
| DEB not treated as newer | Debian revision or upstream version not increased per `dpkg` rules | Check Version with `dpkg-deb -f` and compare per Debian Policy. |
| RPM fails to upgrade | Version/Release not increased per EVR or invalid characters used | Inspect NEVRA and compare with RPM tooling. |
| DEB/RPM installs as a different package | **--linux-package-name** changed | Keep package name stable or design an intentional migration. |
| Prerelease unintentionally seen as newer than stable | Used suffix incompatible with package manager algorithm | Use tilde on Debian/RPM and test ordering. |
| macOS menu name truncated or warning | **--mac-package-name** too long | Use a short name within JDK 16 jpackage limits. |
| Installer file renamed but package metadata still old | Confused filename with package name | Inspect internal metadata with Orca, `dpkg-deb`, or `rpm`. |

## 21. Recommended Release Workflow

1. Pick a stable product name and dedicated Linux package name.
2. Pick a stable bundle identifier for macOS.
3. Generate a fixed Upgrade UUID for the Windows MSI family.
4. Maintain one canonical application version and a separate package revision.
5. Map the version according to each platform's constraints.
6. Build packages with jpackage on runners matching each OS.
7. Read internal metadata in MSI, app bundle, DEB, and RPM.
8. Compare the new package version against the currently released version.
9. Install the old version and upgrade to the new version on a clean machine.
10. Sign, verify, and publish tested artifacts.

Keep version and package name configuration in pipelines as controlled variables. Do not assemble version strings differently in individual CI jobs; use one mapping function with explicit rules and verify outputs via package metadata.

## 22. Applying This in Modern Java Workflows

- Use **--app-version** for application version and manage package revision separately.
- Keep **--name** stable for the same product.
- On Windows, follow the three-field ProductVersion and MSI limits; keep **--win-upgrade-uuid** stable.
- On macOS, keep **--mac-package-identifier** stable; use valid numeric versions for `Info.plist` and check both `CFBundleShortVersionString` and `CFBundleVersion`.
- On Linux, keep **--linux-package-name** stable and use **--linux-app-release** to manage DEB/RPM revisions.
- Never use hyphens in RPM Version/Release; use RPM-appropriate prerelease rules.
- For Debian, follow `[epoch:]upstream_version[-debian_revision]` and `dpkg`'s comparison algorithm.
- Separate beta channels from stable if Windows/macOS version constraints cannot express prerelease suffixes.
- Inspect package metadata and test real upgrades before release.

Versions and package names determine how operating systems identify, compare, and upgrade applications. Using a single canonical version source, mapping cleanly within each installer format's limits, and keeping package identities stable enable reliable Java application upgrades across Windows, macOS, and Linux.

## References

- [Oracle JDK 16 — The jpackage Command](https://docs.oracle.com/en/java/javase/16/docs/specs/man/jpackage.html)
- [Oracle JDK 26 — The jpackage Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jpackage.html)
- [Microsoft Learn — ProductVersion property](https://learn.microsoft.com/en-us/windows/win32/msi/productversion)
- [Debian Policy — Control Files and Their Fields](https://www.debian.org/doc/debian-policy/ch-controlfields)
- [Debian Policy — Version field](https://www.debian.org/doc/debian-policy/ch-controlfields.html#version)
- [RPM — Version System](https://rpm.org/docs/6.0.x/man/rpm-version.7)
- [RPM — Spec File Format](https://rpm.org/docs/latest/manual/spec.html)
- [Apple — CFBundleShortVersionString](https://developer.apple.com/documentation/bundleresources/information-property-list/cfbundleshortversionstring)
- [Apple — CFBundleVersion](https://developer.apple.com/documentation/bundleresources/information-property-list/cfbundleversion)
