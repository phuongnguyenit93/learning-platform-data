# Windows Console Launcher, Shortcuts, and Menus Using jpackage Options

When packaging a Java application for Windows with **jpackage**, you can configure how the launcher interacts with the console and how the installer creates user shortcuts. The primary options include **--win-console**, **--win-shortcut**, **--win-shortcut-prompt**, **--win-menu**, and **--win-menu-group**.

These options serve two different parts of the installation experience. **--win-console** determines the type of launcher generated so the application can interact with a console window. The shortcut and menu options control the shortcuts created during installation. Choosing the right options ensures CLI applications get a console for input/output, GUI applications avoid opening an unnecessary console window, and users can locate the application from the Desktop or Start Menu.

In the Java 16 module, **jpackage** is a finalized packaging tool and these Windows options remain useful in modern Java release workflows. This lesson focuses on launcher types, Desktop shortcuts, the Start Menu, menu groups, installation scope, and testing MSI/EXE installers after installation. No experimental or obsolete packaging techniques are used.

## 1. Distinguishing Launchers from Shortcuts

A launcher is the native executable that starts the Java application from the application image. A shortcut is a link pointing to the installed launcher.

| Component | Role | Related Options |
|---|---|---|
| Windows launcher | Starts the JVM and the application's main class | **--win-console** |
| Desktop shortcut | Creates a shortcut on the Desktop | **--win-shortcut** |
| Start Menu shortcut | Adds the application to the Start Menu | **--win-menu** |
| Start Menu group | Chooses the group folder containing the shortcut | **--win-menu-group** |
| Shortcut prompt dialog | Lets users decide whether to create shortcuts in the installer | **--win-shortcut-prompt** |

Creating a shortcut does not change the launcher type. For example, **--win-shortcut** does not give an application a console; it only creates a shortcut to the launcher. Likewise, **--win-console** does not automatically create a Desktop shortcut or Start Menu entry.

## 2. Choosing a Launcher With or Without a Console

### CLI Applications Needing a Console

For command-line applications that read keyboard input, print output to the console, or require terminal interaction, use **--win-console**:

~~~powershell
jpackage --type msi --name InventoryCLI --app-version 1.4.0 --input build\libs --main-jar inventory-cli.jar --main-class com.example.inventory.Main --win-console --dest dist
~~~

This option instructs jpackage to create a console launcher for the application. When the user launches it from a shortcut or File Explorer, the launcher can open a console window to display output and accept input.

Applications suitable for a console launcher typically have these characteristics:

- Use System.in to read commands or data.
- Use System.out/System.err to display results and error messages.
- Run CLI tasks that need to show progress or status to the user.
- Have interactive flows requiring the user to enter information in a console window.

### GUI Applications Not Needing a Console

For Swing, JavaFX, or desktop applications with their own graphical interface, usually omit **--win-console**:

~~~powershell
jpackage --type msi --name InventoryDesk --app-version 1.4.0 --input build\libs --main-jar inventory-desk.jar --main-class com.example.inventory.ui.Main --dest dist
~~~

A GUI launcher does not open an extra console window when the user starts the application. If the application needs diagnostic logging, use a logging framework and store logs in the appropriate user or system data area. Do not rely on users seeing System.out or System.err from a GUI application.

### Why Choosing the Wrong Launcher Causes Friction

- CLI without a console: users lack an appropriate window to enter commands or view interactive output; System.console() may return null when no console is attached to the process.
- GUI with an unnecessary console: each launch may pop up an extra console window, cluttering the experience.
- Creating only a shortcut: a shortcut still opens the existing launcher; it does not change how the launcher handles the console.

Select the launcher type according to how the application is designed to interact with users.

## 3. Creating a Desktop Shortcut with --win-shortcut

The **--win-shortcut** option instructs the installer to create a Desktop shortcut for the application:

~~~powershell
jpackage --type msi --name InventoryDesk --app-version 1.4.0 --input build\libs --main-jar inventory-desk.jar --main-class com.example.inventory.ui.Main --win-shortcut --dest dist
~~~

After installation, users can open the application from the Desktop without searching for the installation directory. The shortcut points to the launcher generated in the application image and installed with the application.

Notes:

- **--win-shortcut** requests creating a shortcut during package installation; it is not an option to change the installation location.
- The shortcut does not hold its own copy of the JAR or runtime; it points to the installed application's launcher.
- For per-user installations, the shortcut typically belongs to that user; for per-machine installations, shortcut scope depends on the installer mechanism and package configuration.
- After changing the application or launcher name, verify the shortcut name and target in the new installation.

## 4. Letting Users Choose Shortcuts with --win-shortcut-prompt

If you want the installer to ask users whether to create shortcuts, combine **--win-shortcut-prompt** with **--win-shortcut**:

~~~powershell
jpackage --type msi --name InventoryDesk --app-version 1.4.0 --input build\libs --main-jar inventory-desk.jar --main-class com.example.inventory.ui.Main --win-shortcut --win-shortcut-prompt --dest dist
~~~

**--win-shortcut-prompt** adds a dialog allowing users to choose whether to create the shortcuts provided by the installer. This is a good choice when you want to support shortcuts while still letting users decide whether to add an icon to their Desktop.

If you do not need to prompt, use only **--win-shortcut**. If you do not want the installer to request creating a Desktop shortcut, omit both options. Test the actual installer UI because the experience can depend on package type and JDK version.

## 5. Adding the Application to the Start Menu with --win-menu

The **--win-menu** option requests creating a Start Menu shortcut:

~~~powershell
jpackage --type msi --name InventoryDesk --app-version 1.4.0 --input build\libs --main-jar inventory-desk.jar --main-class com.example.inventory.ui.Main --win-menu --dest dist
~~~

After installation, users can find the application in the Start Menu. This is a familiar entry point on Windows, especially for regularly installed desktop applications.

**--win-menu** only requests creating a Start Menu shortcut. It does not create a Desktop shortcut; to have both, also specify **--win-shortcut**.

## 6. Organizing the Start Menu with --win-menu-group

When publishing multiple applications from the same vendor, you can place shortcuts into a Start Menu group:

~~~powershell
jpackage --type msi --name InventoryDesk --app-version 1.4.0 --input build\libs --main-jar inventory-desk.jar --main-class com.example.inventory.ui.Main --win-menu --win-menu-group "Example Tools" --dest dist
~~~

**--win-menu-group** sets the Start Menu group name into which the application's shortcut is placed. For example, the Example Tools group might contain InventoryDesk, ReportViewer, and other applications from the same product suite.

Keep the group name stable across releases to avoid creating multiple near-identical folders in the Start Menu. This option is meaningful when creating a Start Menu entry; combine it with **--win-menu** to request creating the entry.

## 7. Combining Menus and Shortcuts in One Installer

A typical desktop application can provide both Start Menu and Desktop shortcuts:

~~~powershell
jpackage --type msi --name InventoryDesk --app-version 1.4.0 --input build\libs --main-jar inventory-desk.jar --main-class com.example.inventory.ui.Main --win-menu --win-menu-group "Example Tools" --win-shortcut --win-shortcut-prompt --dest dist
~~~

Meaning of the options:

- **--win-menu**: requests creating a shortcut in the Start Menu.
- **--win-menu-group**: places the shortcut into the Example Tools group.
- **--win-shortcut**: requests creating a Desktop shortcut.
- **--win-shortcut-prompt**: lets users choose whether to create a Desktop shortcut during installation.

If the product should appear only in the Start Menu, omit **--win-shortcut** and **--win-shortcut-prompt**. If you only want a Desktop shortcut, omit **--win-menu** and **--win-menu-group**.

## 8. Configuring the Launcher at the Application Image Stage

**--win-console** is a launcher-creation option. When using the two-stage workflow, set this option when building the application image:

~~~powershell
jpackage --type app-image --name InventoryCLI --input build\libs --main-jar inventory-cli.jar --main-class com.example.inventory.Main --win-console --dest build\app-image
~~~

After testing the launcher in the image, create the MSI from that image:

~~~powershell
jpackage --type msi --name InventoryCLI --app-version 1.4.0 --app-image build\app-image\InventoryCLI --win-menu --win-menu-group "Example Tools" --win-shortcut --dest dist
~~~

In the second stage, **--app-image** already contains the launcher built in the first stage. Menu and shortcut options are applied when building the installer. Do not expect adding **--win-console** at the installer stage to alter an existing launcher; if you need to change console mode, rebuild the application image with the desired launcher configuration and re-package.

## 9. Creating Separate GUI and CLI Launchers for the Same Application

A product can provide both a desktop interface and a CLI tool. In that case, you can create a primary launcher and an additional launcher using **--add-launcher**. The additional launcher's properties file lets you set its own main class and Windows properties, including **win-console**.

Example properties file for the CLI launcher, saved at cli-launcher.properties:

~~~properties
main-class=com.example.inventory.cli.Main
win-console=true
~~~

Create an application image with the GUI primary launcher and the CLI additional launcher:

~~~powershell
jpackage --type app-image --name InventorySuite --input build\libs --main-jar inventory-suite.jar --main-class com.example.inventory.ui.Main --add-launcher InventoryCLI=cli-launcher.properties --dest build\app-image
~~~

The primary launcher InventorySuite does not use **--win-console**, making it suitable for a GUI. The InventoryCLI launcher has **win-console=true** in its properties file, so it is built as a console launcher.

After testing both launchers, you can build the installer:

~~~powershell
jpackage --type msi --name InventorySuite --app-version 1.4.0 --app-image build\app-image\InventorySuite --win-menu --win-menu-group "Example Tools" --win-shortcut --dest dist
~~~

Supported options and properties may vary across JDK majors. Check the list of keys for **--add-launcher** in **jpackage --help** for your exact JDK. With additional launchers, separately test shortcut/menu creation and launcher targets in the final installer.

## 10. Combining Per-User Installation Scope

The **--win-per-user-install** option instructs the installer to install the application for the current user:

~~~powershell
jpackage --type msi --name InventoryDesk --app-version 1.4.0 --input build\libs --main-jar inventory-desk.jar --main-class com.example.inventory.ui.Main --win-per-user-install --win-menu --win-menu-group "Example Tools" --win-shortcut --dest dist
~~~

Installation scope affects the program installation location and the scope of created shortcuts. Use per-user when the application is intended for the installing account and does not need machine-wide shared deployment. Use per-machine installation when IT needs to install the application for multiple accounts and has appropriate administrative rights.

Do not confuse **--win-per-user-install** with personal data storage. Configuration data and user files still belong in AppData or the appropriate per-account data area regardless of whether the application is installed per-user or machine-wide.

## 11. Choosing EXE or MSI

The launcher, menu, and shortcut options are Windows configurations of jpackage; the package type can be EXE or MSI if supported by the JDK and toolchain.

| Requirement | Format to Consider |
|---|---|
| Distributing for users to download and run the installer themselves | EXE |
| Deploying with Windows Installer or enterprise management tools | MSI |
| Creating an application image to test run first | app-image |

The **--win-console**, **--win-menu**, **--win-menu-group**, **--win-shortcut**, and **--win-shortcut-prompt** options do not replace choosing the package type. Check output types supported by your current JDK with **jpackage --help**.

## 12. Testing After Installation

After building the EXE or MSI, install it on a clean Windows machine or VM matching the intended installation scope. Verify:

1. The launcher runs the right application and main class.
2. CLI opens a console window and can accept input/display output when needed.
3. GUI opens the interface window without popping up an extra console.
4. Start Menu contains a shortcut when **--win-menu** is used.
5. The shortcut is inside the expected group when **--win-menu-group** is used.
6. Desktop shortcut is created when shortcut creation is enabled; if **--win-shortcut-prompt** is used, verify both user choices.
7. Shortcuts point to the correct launcher after installation or upgrade.
8. Per-user/per-machine scope and installation permissions match the design.
9. Upgrading from a previous version does not create duplicate shortcuts or leave unwanted old menu groups behind.
10. Uninstallation removes shortcuts and entries created by the package according to policy.

Test the case where the user chooses not to create a shortcut as well. Do not assume options work just because jpackage exits successfully; inspect shortcuts in the Windows Start Menu and Desktop after running the installer.

## 13. Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| CLI app lacks an interactive console | Application image was created without **--win-console** | Rebuild the launcher/application image with **--win-console**. |
| GUI app opens an extra console window | **--win-console** was enabled for a GUI launcher | Rebuild the GUI launcher without that option. |
| No Desktop shortcut | Missing **--win-shortcut** or user opted out in prompt | Check options and choices made in the installer. |
| App not visible in Start Menu | Missing **--win-menu** | Add **--win-menu** when creating the installer. |
| Shortcut in wrong group | Incorrect **--win-menu-group** name or menu group not requested | Check group name and combine with **--win-menu**. |
| Added **--win-console** when packaging from image but launcher didn't change | Launcher was already created in app-image | Rebuild app-image with the right launcher configuration. |
| Multiple shortcuts or hard-to-distinguish launcher names | Configured multiple launchers without checking each individually | Name launchers clearly and test each launcher's shortcuts. |

## 14. Applying This in Modern Java Release Workflows

- Choose **--win-console** for launchers needing console interaction; omit it for GUIs not needing a console.
- Use **--win-shortcut** when you want to provide a Desktop shortcut.
- Combine **--win-shortcut-prompt** when you want users to choose whether to create shortcuts.
- Use **--win-menu** to create a Start Menu entry and **--win-menu-group** to organize groups.
- When using **--app-image**, build the right launcher type at the application image stage; apply menu/shortcut options at the installer stage.
- Use **--win-per-user-install** when installing for the current account is needed; separate user data from the program directory.
- Test launchers, shortcuts, Start Menu, upgrades, and uninstallation on a clean Windows machine.
- Verify options with **jpackage --help** for the exact JDK and store packaging configuration in a controlled build workflow.

The Windows options of jpackage shape how users launch the application after installation. **--win-console** suits interactive CLI programs, while **--win-shortcut**, **--win-menu**, and **--win-menu-group** organize access points from the Desktop and Start Menu. Properly separating launcher configuration from installer configuration and testing on clean Windows machines keeps the installer experience consistent across releases.
