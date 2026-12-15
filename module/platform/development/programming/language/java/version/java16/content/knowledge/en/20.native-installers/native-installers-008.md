# Metadata, Shortcuts, and OS Dependencies for Linux Packages

When packaging a Java application into DEB or RPM with **jpackage**, you must declare package metadata, how the application appears in the desktop menu, and the system libraries the application requires. This information helps package managers identify the package, display release information, verify dependencies, and help users find the launcher after installation.

Key Linux options include **--linux-package-name**, **--linux-deb-maintainer**, **--linux-menu-group**, **--linux-package-deps**, **--linux-rpm-license-type**, **--linux-app-release**, **--linux-app-category**, and **--linux-shortcut**. Some options apply only to DEB or RPM; do not mechanically apply identical values to both package families.

In the Java 16 module, jpackage is already a stable packaging tool and these Linux options remain useful in modern Java release workflows. This lesson focuses on metadata, desktop entries, shortcuts, OS dependencies, and inspecting package contents. Be careful to distinguish Linux package dependencies from Java dependencies bundled inside the JAR or runtime image.

## 1. What Role Does DEB and RPM Metadata Play?

Both DEB and RPM store metadata so the package management system understands what the application is, which version is being installed, who maintains the package, and which packages must be present prior to installation.

| Information | DEB | RPM | Purpose |
|---|---|---|---|
| Package name | Package | Name | Stable identifier for installing, upgrading, and removing the package. |
| Version | Version | Version | Release version of the application. |
| Package revision | Debian revision in Version | Release | Distinguishes rebuilds when the application version has not changed. |
| Maintainer | Maintainer | Vendor/packager info depending on metadata | Indicates who maintains or releases the package. |
| Dependency | Depends | Requires | Declares required packages or capabilities. |
| Category | Section | Group in spec | Metadata classifying the package within the ecosystem. |
| License | Copyright/license info in package | License | Describes the license of the packaged software. |

Metadata does not replace application contents. For example, **--linux-package-deps** neither bundles libraries into the JAR nor adds Java modules to the runtime. It declares requirements to the operating system's package manager.

## 2. Setting a Stable Package Name with --linux-package-name

**--name** is the application name used during packaging. **--linux-package-name** sets the Linux package name. The two names can match, though they are not required to be identical.

Example:

~~~bash
jpackage \
  --type deb \
  --name "Inventory Desk" \
  --linux-package-name inventory-desk \
  --app-version 1.4.0 \
  --input build/libs \
  --main-jar inventory-app.jar \
  --main-class com.example.inventory.Main \
  --dest dist
~~~

In the example:

- Inventory Desk is the displayed application name.
- inventory-desk is the package name used by package management tools.
- 1.4.0 is the application/package version.

Keep the package name stable across releases. Changing the package name between two versions can cause the system to treat them as different packages, breaking upgrades, dependencies, or deployment scripts.

Name packages following the target package system's conventions. For Debian, package names typically use lowercase letters, digits, plus signs, hyphens, and periods per Debian Policy. For RPM, verify naming conventions for the target distribution.

If **--linux-package-name** is omitted, jpackage defaults to the application name. When the display name contains spaces or characters incompatible with package naming rules, set an explicit package name.

## 3. Application Version and Package Revision

**--app-version** sets the application/package version. **--linux-app-release** sets the package revision:

- For RPM, the value is used for the Release field.
- For DEB, the value is used as the Debian revision in the Version field.

Example:

~~~bash
jpackage \
  --type deb \
  --name InventoryDesk \
  --linux-package-name inventory-desk \
  --app-version 1.4.0 \
  --linux-app-release 1 \
  --input build/libs \
  --main-jar inventory-app.jar \
  --main-class com.example.inventory.Main \
  --dest dist
~~~

The resulting DEB version may be represented as 1.4.0-1. If you need to repackage the same application version to fix metadata or packaging layout, increment the package revision per release policy.

Example release sequence:

| Application Version | Package Revision | Meaning |
|---|---:|---|
| 1.4.0 | 1 | First packaging build. |
| 1.4.0 | 2 | Repackaging of the same application version. |
| 1.5.0 | 1 | New application version. |

Do not use the package revision as a substitute for the application version. Keeping both concepts separate helps package managers compare versions properly and helps operators identify packaging revisions.

## 4. Declaring the Maintainer for DEB

**--linux-deb-maintainer** sets the maintainer field in DEB package metadata. The value is typically a contact email address for the team maintaining the package.

~~~bash
jpackage \
  --type deb \
  --name InventoryDesk \
  --linux-package-name inventory-desk \
  --linux-deb-maintainer packages@example.com \
  --app-version 1.4.0 \
  --input build/libs \
  --main-jar inventory-app.jar \
  --main-class com.example.inventory.Main \
  --dest dist
~~~

Use a real contact address that users or administrators can reach. Do not leave illustrative emails like packages@example.com in production release packages.

This option is specific to DEB. Do not use it to replace general vendor fields or the RPM license field.

## 5. Declaring the License for RPM

**--linux-rpm-license-type** sets the License field in RPM metadata. The value must accurately describe the license of the application and its bundled components.

Example:

~~~bash
jpackage \
  --type rpm \
  --name InventoryDesk \
  --linux-package-name inventory-desk \
  --linux-rpm-license-type "Apache-2.0" \
  --app-version 1.4.0 \
  --input build/libs \
  --main-jar inventory-app.jar \
  --main-class com.example.inventory.Main \
  --dest dist
~~~

Apache-2.0 is only an example. If the application uses another license, declare that exact license and audit the licenses of bundled libraries per distribution policy.

The License field is legal metadata. It does not automatically grant usage rights, does not replace license files, and does not prove all dependencies are compatible with the application's license.

## 6. Classifying Packages with --linux-app-category

**--linux-app-category** sets package classification metadata:

- For DEB, the value is written into the Section field of control metadata.
- For RPM, the value is used for the Group field in the spec.

Example with DEB:

~~~bash
jpackage \
  --type deb \
  --name InventoryDesk \
  --linux-package-name inventory-desk \
  --linux-app-category utils \
  --app-version 1.4.0 \
  --input build/libs \
  --main-jar inventory-app.jar \
  --main-class com.example.inventory.Main \
  --dest dist
~~~

utils is an example of a Debian Section. Choose a value matching the classification used by the target repository or distribution.

Do not confuse **--linux-app-category** with **--linux-menu-group**. Debian Section or RPM Group is package metadata; it is neither shortcut configuration nor dependency configuration. The RPM Group field is mainly descriptive and should not be used to control where an application appears in desktop menus.

## 7. Placing the Application in the Desktop Menu with --linux-menu-group

**--linux-menu-group** specifies the menu group where the application is placed in Linux desktop environments:

~~~bash
jpackage \
  --type deb \
  --name InventoryDesk \
  --linux-package-name inventory-desk \
  --linux-menu-group Utility \
  --app-version 1.4.0 \
  --input build/libs \
  --main-jar inventory-app.jar \
  --main-class com.example.inventory.Main \
  --dest dist
~~~

If no menu group is specified, jpackage may place the application into an Unknown group in the menu provided by the desktop environment/window manager. Choose a group appropriate to the application's function and inspect how the desktop environment displays it after installation.

Menu group is metadata for the desktop experience. It is not a package name, not a dependency, and does not replace **--linux-app-category**.

## 8. Creating Shortcuts with --linux-shortcut

**--linux-shortcut** requests jpackage to create an application shortcut on Linux:

~~~bash
jpackage \
  --type deb \
  --name InventoryDesk \
  --linux-package-name inventory-desk \
  --linux-shortcut \
  --app-version 1.4.0 \
  --input build/libs \
  --main-jar inventory-app.jar \
  --main-class com.example.inventory.Main \
  --dest dist
~~~

Shortcuts allow users to launch the application from the desktop interface instead of opening a terminal and running the launcher manually.

If a custom icon is supplied via **--icon**, jpackage on Linux automatically creates a shortcut; in that case **--linux-shortcut** does not need to be added. The icon must use a platform-supported format; for Linux resources, launcher icons are typically PNG.

Verify the shortcut after installation on the target desktop environment. Environments such as GNOME, KDE Plasma, or XFCE may present menus and shortcuts differently.

## 9. Customizing Desktop Entries and Icons with --resource-dir

Linux applications typically integrate into menus via `.desktop` files. jpackage provides **--resource-dir** to override default resources when launcher customization is needed.

Available Linux resources include:

| Resource File | Role |
|---|---|
| <launcher-name>.png | Launcher icon. |
| <launcher-name>.desktop | Desktop entry contents used when registering the application in menus. |

Example resource layout:

~~~text
packaging/
  InventoryDesk.png
  InventoryDesk.desktop
~~~

Pass the resource directory when creating the package:

~~~bash
jpackage \
  --type deb \
  --name InventoryDesk \
  --linux-package-name inventory-desk \
  --resource-dir packaging \
  --linux-menu-group Utility \
  --app-version 1.4.0 \
  --input build/libs \
  --main-jar inventory-app.jar \
  --main-class com.example.inventory.Main \
  --dest dist
~~~

Resource filenames must match the launcher name used by jpackage. If there are multiple launchers, verify the corresponding name for each launcher.

When providing a custom `.desktop` file, check at least the Name, Exec, Icon, Type, and Categories fields. Exec must point to the installed launcher; do not leave absolute paths from the build machine. Confirm the icon exists after installation and the menu entry launches the right application.

Do not edit `.desktop` files after the package is installed on a user's machine as a manual deployment step. Include resources in the build workflow so packages are reproducible and upgrade consistently.

## 10. Declaring OS Dependencies with --linux-package-deps

**--linux-package-deps** declares the operating system packages or capabilities the application requires. This metadata is placed into the dependency fields of DEB or RPM so the package manager verifies them at install time.

Example dependencies may include:

- System graphics libraries needed by a JavaFX or JNI application.
- Native libraries required by a Java dependency called via JNI/JNA.
- System tools or packages needed by the application to perform its functions.

This option does not bundle those dependencies into the JAR and does not automatically download them from the Internet. The package manager can only install or verify dependencies if the corresponding package/capability exists in configured repositories or package sources.

### Package Dependencies Differ from Java Dependencies

| Dependency Type | Examples | How to Manage |
|---|---|---|
| Java library | Logging framework or JDBC driver JAR | Include in --input or application dependency bundle. |
| Java module | java.sql, java.desktop | Select runtime modules via jlink or jpackage runtime options. |
| Java runtime | JVM, java.base, launcher runtime | Bundle runtime image with application or require external runtime by design. |
| OS library | GTK, OpenSSL, native libraries invoked by the app | Declare appropriate package dependencies via --linux-package-deps when managed by the package manager. |

If the application already bundles its own Java runtime, do not declare a system JDK/JRE dependency merely because the application is written in Java. Declare only the OS packages that are genuinely required.

### Syntax Depends on the Package Format

DEB and RPM use different dependency rules:

- DEB records dependencies in the Depends field of control metadata. Debian uses a list of packages and may include version constraints or alternatives.
- RPM records dependencies in the Requires field of spec/package metadata. RPM supports package names, capabilities, and version constraints using RPM syntax.

The value of **--linux-package-deps** is a string intended for the packaging backend. jpackage forwards this value to the corresponding packaging tool; do not assume one dependency string works unchanged for both DEB and RPM.

Version documentation note: the JDK 16 man page lists **--linux-package-deps** without showing a value placeholder. Current jpackage documentation explicitly shows the `package-dep-string` argument. When using JDK 16, verify the exact JDK's behavior and smoke-test the package; do not treat this option as a boolean flag simply because older help pages omitted the argument.

## 11. Example of Declaring Dependencies for DEB

For DEB, dependencies must use Debian package names and relationship syntax. Example:

~~~bash
jpackage \
  --type deb \
  --name InventoryDesk \
  --linux-package-name inventory-desk \
  --linux-deb-maintainer packages@example.com \
  --linux-app-category utils \
  --linux-menu-group Utility \
  --linux-package-deps "libc6 (>= 2.31), libx11-6" \
  --linux-shortcut \
  --app-version 1.4.0 \
  --linux-app-release 1 \
  --input build/libs \
  --main-jar inventory-app.jar \
  --main-class com.example.inventory.Main \
  --dest dist
~~~

This illustrates an application requiring glibc and X11. Replace package names, minimum versions, and dependencies according to the native libraries your application actually uses. Do not copy this list verbatim if the application does not require X11.

Inspect the package after creation:

~~~bash
dpkg-deb --field dist/inventory-desk_1.4.0-1_amd64.deb Package Version Section Maintainer Depends
dpkg-deb --contents dist/inventory-desk_1.4.0-1_amd64.deb
~~~

Output filenames may differ depending on architecture and jpackage naming rules. Use the exact package path generated in the `dist` directory.

## 12. Example of Declaring Dependencies for RPM

For RPM, use package names or capabilities provided by the target distribution's RPM system:

~~~bash
jpackage \
  --type rpm \
  --name InventoryDesk \
  --linux-package-name inventory-desk \
  --linux-rpm-license-type "Apache-2.0" \
  --linux-menu-group Utility \
  --linux-package-deps "gtk3 >= 3.24" \
  --linux-shortcut \
  --app-version 1.4.0 \
  --linux-app-release 1 \
  --input build/libs \
  --main-jar inventory-app.jar \
  --main-class com.example.inventory.Main \
  --dest dist
~~~

`gtk3 >= 3.24` is only an example of a dependency by name and capability on an RPM system. Package names may differ by distribution; check package metadata in the target repository before release.

Inspect RPM metadata:

~~~bash
rpm -qp --qf '%{NAME}\n%{VERSION}-%{RELEASE}\n%{LICENSE}\n%{REQUIRES}\n' dist/inventory-desk-1.4.0-1.x86_64.rpm
rpm -qpl dist/inventory-desk-1.4.0-1.x86_64.rpm
~~~

Paths and filenames are examples. Use the exact RPM file generated by the build command.

## 13. Avoiding Redundant or Misnamed Dependencies

Inaccurate dependencies can prevent users from installing the package even when the application could run, or let installation succeed while missing native libraries at startup.

Principles to follow:

- Declare only packages the application genuinely requires at runtime.
- Use package names for the right distribution family; Debian's `libgtk-3-0` does not necessarily share the same name on RPM.
- Choose minimum versions matching the API/ABI required by the application, not higher than the actual supported environment.
- Do not put Java or Maven/Gradle dependencies into Linux package dependency fields.
- Do not declare a system JDK/JRE if the runtime is already bundled with the application.
- Test on the lowest Linux baseline the product commits to supporting.
- Inspect dependencies written into metadata after building the package, not just the build command.

If the application supports multiple Linux families, maintain separate dependency configurations for DEB and RPM. A package name may exist on Debian but not on Fedora/RHEL, or may have a different name.

## 14. Verifying Shortcuts and Desktop Entries After Installation

Successful package creation does not prove menus and shortcuts render properly. Install the package on the target desktop environment and verify:

1. The application appears in the menu under the right group.
2. The shortcut opens the installed launcher and does not point to the build directory.
3. The icon renders at the right size and format.
4. The application name and description display properly.
5. The application launches from both the menu and the terminal.
6. Uninstalling the package removes the desktop entry/shortcut created by the package.

You can extract a DEB to inspect its contents:

~~~bash
mkdir -p inspect-deb
dpkg-deb --extract dist/inventory-desk_1.4.0-1_amd64.deb inspect-deb
find inspect-deb -name '*.desktop' -o -name '*.png'
~~~

For RPM, list installed files:

~~~bash
rpm -qpl dist/inventory-desk-1.4.0-1.x86_64.rpm
~~~

If using a custom `.desktop` file, open it inside the package and confirm Exec points to the installed launcher, Icon points to the packaged icon, and Categories match the desktop menu.

## 15. Testing Dependencies in a Clean Environment

Do not only run the package on the build machine that already has every library installed. Test in a VM or environment matching the target operating system:

1. Install the package on a clean system with configured repositories.
2. Confirm the package manager resolves declared dependencies.
3. Confirm no unnecessary dependencies are pulled in.
4. Launch the application and exercise features that use native libraries.
5. Test scenarios where a dependency is missing or below the required version.
6. Upgrade from a previous version and inspect the new metadata.
7. Uninstall and confirm the package manager cleans up program files/shortcuts properly.
8. Repeat for each supported distribution and architecture.

For DEB, you can use `apt install ./package.deb` in a test environment to verify dependencies. For RPM, use `dnf install ./package.rpm` on the corresponding RPM system. Do not rely on `dpkg -i` or `rpm -i` as sole proof of automatic dependency resolution; those commands handle dependencies differently from high-level package manager workflows.

## 16. Summary Table of Linux Options

| Option | Metadata or Behavior | Scope |
|---|---|---|
| **--linux-package-name** | Package name | DEB and RPM |
| **--linux-deb-maintainer** | Maintainer email | DEB |
| **--linux-menu-group** | Desktop menu group | DEB and RPM |
| **--linux-package-deps** | Required OS packages/capabilities | DEB and RPM; backend-dependent string |
| **--linux-rpm-license-type** | License field in RPM | RPM |
| **--linux-app-release** | RPM Release or Debian revision | DEB and RPM |
| **--linux-app-category** | DEB Section or RPM Group metadata | DEB and RPM |
| **--linux-shortcut** | Create application shortcut | DEB and RPM |
| **--icon** | Application icon; custom Linux icon also creates shortcut | DEB and RPM |
| **--resource-dir** | Override `.desktop` and icon resources per launcher | Linux |

## 17. Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Package name unsuitable for repository | Used display name containing spaces or invalid characters | Set a stable package name with **--linux-package-name**. |
| Package fails to install due to dependencies | Wrong package name or overly strict version constraint | Check target repository and Depends/Requires metadata. |
| App installs but fails at runtime | Missing undeclared native library | Identify required system libraries and add proper DEB/RPM dependencies. |
| DEB works but RPM has wrong dependencies | Used the same package name string across both families | Maintain separate backend-specific dependencies. |
| App appears in Unknown menu group | Did not specify **--linux-menu-group** | Choose an appropriate menu group and verify on target desktop environment. |
| No desktop shortcut | Missing **--linux-shortcut** and no custom icon | Add **--linux-shortcut** or provide **--icon**. |
| Icon does not display | Wrong format, resource name, or path in desktop entry | Use a supported icon format, verify resources and `.desktop` file. |
| Package metadata does not reflect intended version | Confused **--app-version** with **--linux-app-release** | Set application version and package revision separately. |
| Wrong RPM license | Used illustrative value or mismatched license name | Declare actual license using **--linux-rpm-license-type**. |

## 18. Recommended DEB/RPM Release Workflow

1. Identify supported Linux distributions and CPU architectures.
2. Choose a stable package name for the product.
3. Determine application version and package revision.
4. Declare maintainer for DEB and license for RPM.
5. Select an appropriate menu group, icon, and shortcut behavior.
6. Analyze actual native dependencies; build separate lists for DEB and RPM.
7. Run jpackage on the appropriate Linux platform to build each package.
8. Inspect metadata with `dpkg-deb` or `rpm`.
9. Perform a test install on a clean system, confirming dependencies, menus, shortcuts, and launcher.
10. Store the package, checksums, JDK version, build configuration, and test results.

## 19. Applying This in Modern Java Workflows

- Use **--linux-package-name** for a stable package identifier, separated from the display name.
- Manage **--app-version** and **--linux-app-release** as two distinct version components.
- Use **--linux-deb-maintainer** for DEB and **--linux-rpm-license-type** for RPM.
- Use **--linux-menu-group** for desktop menu classification; use **--linux-shortcut** or a custom icon to create launch entries.
- Use **--linux-app-category** for Section/Group metadata when required by the target repository; do not use it in place of menu group.
- Declare only genuinely required OS dependencies via **--linux-package-deps**.
- Maintain separate dependency configurations for DEB and RPM because package names and syntax differ.
- Distinguish package dependencies from Java libraries, Java modules, and the runtime image.
- Inspect metadata, `.desktop`, icons, shortcuts, and dependencies on a clean Linux environment before release.

Linux metadata and dependencies govern how package managers identify, install, and manage the application; menu groups and shortcuts govern how users find the application on the desktop. Using the right options for DEB/RPM, declaring minimal native dependencies, and inspecting generated packages ensures reliable Java distribution across target Linux distributions.

## References

- [Oracle JDK 16 — The jpackage Command](https://docs.oracle.com/en/java/javase/16/docs/specs/man/jpackage.html)
- [Oracle JDK 16 — Packaging Overview](https://docs.oracle.com/en/java/javase/16/jpackage/packaging-overview.html)
- [Oracle JDK 24 — Manage the Installation of Your Application](https://docs.oracle.com/en/java/javase/24/jpackage/manage-installation.html)
- [Oracle JDK 26 — The jpackage Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jpackage.html)
- [Debian Policy Manual — Declaring Relationships Between Packages](https://www.debian.org/doc/debian-policy/ch-relationships.html)
- [OpenJDK — Correct documentation for --linux-package-deps](https://git.openjdk.org/jdk/pull/23638)
