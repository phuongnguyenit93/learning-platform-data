# File Associations with --file-associations and Properties Files

Java applications can handle custom document types, such as project files, data records, or configuration documents. When users open a file from File Explorer, Finder, or a Linux file manager, the operating system can launch the registered application to process that file. **jpackage** supports declaring this association using the **--file-associations** option and one properties file per file type.

An association describes the file extension, MIME type, short description, and icon of a file type. jpackage puts that information into the package so the operating system registers the handler during installation. The application must still read the file path passed to the launcher and validate its contents before processing.

In the Java 16 module, jpackage is a stable packaging tool and **--file-associations** remains useful in modern Java release workflows. This lesson covers properties syntax, multiple file types, passing options to jpackage, handling arguments in Java, and testing on Windows, macOS, and Linux. Registering a handler does not mean the application is automatically set as the default app on every operating system.

## 1. What Is a File Association?

A file association is the relationship between a file type and an application capable of opening or processing that file type. Operating systems use information such as file extension and MIME type to locate a suitable application when a user opens a file.

For example, an inventory management application might handle:

| File Type | Extension | Example MIME Type | Purpose |
|---|---|---|---|
| Inventory document | inv | application/vnd.example.inventory | Primary inventory data. |
| Inventory exchange | invx | application/vnd.example.inventory-exchange | Data exchange file. |
| Inventory template | invtpl | application/vnd.example.inventory-template | Data template. |

When installing the application, jpackage can register these file types so the operating system knows the application can open them. When the user opens a file, the OS invokes the application's launcher and passes the file to open according to the platform's mechanism.

File associations can later be changed by the user. If multiple applications support the same file type, the operating system or desktop environment decides the default handler based on user settings.

## 2. Role of --file-associations

The **--file-associations** option accepts a path to a properties file describing a single association:

~~~bash
jpackage \
  --name InventoryDesk \
  --input build/input \
  --main-jar inventory-app.jar \
  --main-class com.example.inventory.Main \
  --file-associations packaging/inventory.properties \
  --dest dist
~~~

Key points to remember:

- Each properties file describes one association.
- Each association requires a separate **--file-associations** argument.
- The option can be specified multiple times in the same command.
- Associations are generated when packaging the installer and registered during installation.
- Properties file paths can be absolute or relative to the build command's current directory.

**--file-associations** is an application package option. It is not an option for creating a standalone application image. In a two-stage workflow, pass the file association files when building the installer from the application image.

## 3. Structure of the Properties File

Oracle defines four keys for a file association:

| Key | Required? | Meaning |
|---|---|---|
| mime-type | Optional if extension is provided | MIME type of the file type handled by the application. |
| extension | Optional if mime-type is provided | File extension, without a leading dot. |
| icon | No | Icon used for the file type. |
| description | No | Short description of the association. |

Each association must have at least one of **mime-type** or **extension**. In real applications, declare both when you know the exact MIME type and extension so the operating system has complete identification information.

Example `inventory.properties` file:

~~~properties
mime-type=application/vnd.example.inventory
extension=inv
description=Inventory Document
~~~

Rules to follow:

- The extension value is `inv`, not `.inv`.
- The MIME type should use `type/subtype` format per MIME conventions.
- The description should be short, clear, and consistent with the document type name.
- The icon must reside in the application's input directory at packaging time.
- If the icon is omitted, jpackage uses a default icon per platform behavior.

Do not include a leading dot in `extension` unless specifically required by a toolchain. Use a MIME type within your organization's namespace if it is a custom file format.

## 4. Creating an Association for a Custom Application File

Suppose the InventoryDesk application opens files with extension `inv`. Create `packaging/inventory.properties`:

~~~properties
mime-type=application/vnd.example.inventory
extension=inv
description=Inventory Document
icon=inventory-document.ico
~~~

The application's input directory must contain the JAR, dependencies, and icon:

~~~text
build/
  input/
    inventory-app.jar
    inventory-document.ico
    lib/
      dependency-a.jar
      dependency-b.jar
packaging/
  inventory.properties
~~~

Then package directly from the input directory:

~~~bash
jpackage \
  --type msi \
  --name InventoryDesk \
  --app-version 1.4.0 \
  --input build/input \
  --main-jar inventory-app.jar \
  --main-class com.example.inventory.Main \
  --file-associations packaging/inventory.properties \
  --dest dist
~~~

In this example, jpackage looks for the association icon inside `build/input` per the documentation. The MSI command runs only on Windows. On macOS or Linux, select the corresponding package type and build on the target platform itself.

## 5. Declaring Multiple File Types

If the application supports multiple file types, create one properties file per association. Example:

`inventory.properties`:

~~~properties
mime-type=application/vnd.example.inventory
extension=inv
description=Inventory Document
icon=inventory-document.ico
~~~

`inventory-exchange.properties`:

~~~properties
mime-type=application/vnd.example.inventory-exchange
extension=invx
description=Inventory Exchange File
icon=inventory-exchange.ico
~~~

`inventory-template.properties`:

~~~properties
mime-type=application/vnd.example.inventory-template
extension=invtpl
description=Inventory Template
icon=inventory-template.ico
~~~

Pass each association with a separate option invocation:

~~~bash
jpackage \
  --type msi \
  --name InventoryDesk \
  --app-version 1.4.0 \
  --input build/input \
  --main-jar inventory-app.jar \
  --main-class com.example.inventory.Main \
  --file-associations packaging/inventory.properties \
  --file-associations packaging/inventory-exchange.properties \
  --file-associations packaging/inventory-template.properties \
  --dest dist
~~~

Do not combine multiple extensions into one `extension` value using commas. Per jpackage guidance, each association has one properties file and one **--file-associations** occurrence. Separating them keeps each file type's description, MIME type, and icon clear.

## 6. When to Declare Only Extension vs. Both MIME Type

Extensions are the familiar identifier for users and file managers. MIME types describe content types under content identification systems.

| Situation | Appropriate Configuration |
|---|---|
| Internal format with only a custom extension | Declaring only extension is possible. |
| Format with a well-defined MIME type | Should declare MIME type. |
| Custom format with both extension and MIME type | Declare both. |
| File without extension recognized by MIME type | Declaring only MIME type is possible. |
| Multiple extensions representing distinct document types | Create a separate properties file per association. |

Do not invent a MIME type that collides with another common format. If the format is developed by your organization, use a vendor tree or dedicated namespace per MIME conventions and document the format.

## 7. File Type Icon and Description

The **icon** key specifies the icon representing the file type, while **description** is a short description the operating system or file manager can display.

Example:

~~~properties
mime-type=application/vnd.example.inventory
extension=inv
description=Inventory Document
icon=inventory-document.png
~~~

The example above uses PNG for Linux builds. For Windows builds, use an appropriate icon such as ICO; for macOS, use ICNS. The icon must reside inside the application's input directory when packaging. Do not use absolute paths pointing to a developer's machine, as other build machines or user machines will not have those paths.

Use dedicated icons for file types when the application handles multiple formats and users need to distinguish them quickly. If all file types share the application icon, you can omit the `icon` key and let the OS use the default icon.

Icon formats and display behavior vary across Windows, macOS, and Linux. Inspect icons in the installer on real platforms, including size, transparency, and post-install path.

## 8. How a Java Application Receives the File Path

When the operating system opens a file via an association, the launcher starts the application and passes the target file to the process. When launching passes command-line arguments, the application receives the paths in the `main` method's **args** array.

Java example:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

public final class InventoryApplication {
    private InventoryApplication() {
    }

    public static void main(String[] args) {
        if (args.length == 0) {
            startWithoutDocument();
            return;
        }

        for (String argument : args) {
            Path file = Path.of(argument);
            openDocument(file);
        }
    }

    private static void startWithoutDocument() {
        System.out.println("InventoryDesk is ready.");
    }

    private static void openDocument(Path file) {
        if (!Files.isRegularFile(file)) {
            System.err.println("File does not exist: " + file);
            return;
        }

        try {
            byte[] content = Files.readAllBytes(file);
            System.out.println("Opened " + file + ", bytes=" + content.length);
        } catch (IOException exception) {
            System.err.println("Cannot read file: " + file);
            exception.printStackTrace();
        }
    }
}
~~~

This example illustrates the file-receiving flow. Production applications must parse the format, enforce size limits, validate contents, handle encoding, and report friendly errors. Never trust a file solely because its extension or MIME type matches the association.

Paths may contain spaces or Unicode characters. The OS/launcher passes arguments according to platform mechanisms; do not split path strings manually on spaces. Treat each element of `args` as a complete argument.

## 9. Handling When the Application Is Already Running

If a user opens a file when the application is not running, the OS typically launches a new application instance with the file information. If the application is already running, behavior depends on the platform, launcher, and the application's single-instance architecture.

Some applications launch a second process; others forward the open-file request to the running window through a dedicated mechanism. Do not assume every operating system sends new files into the existing process's `args` array.

If the product requires a single window, design an inter-process forwarding mechanism—such as a local socket or named pipe—and test it separately on each OS. On macOS, check Launch Services behavior and open-document events for the way the application is packaged; do not test only the cold-start case.

## 10. Behavior by Operating System

| Operating System | Where Handlers Are Registered | What to Verify |
|---|---|---|
| Windows | File association/ProgID information registered in the system by the installer | Open with, Default apps, icons, and open command. Windows may prompt users to choose a default app. |
| macOS | Document type metadata in app bundle and Launch Services | Finder recognizing file type, Open With, Change All, and opening files while app is running. |
| Linux | Desktop entry and desktop environment MIME database | Menus, MIME type, `xdg-mime`, default application, and opening files from file managers. |

jpackage generates association metadata for the package; the operating system manages default application selection. Installers should not silently override a user's default choice. If the user has already chosen another application, the OS may continue prioritizing that choice.

## 11. Windows: Registering Extensions and Choosing Default Apps

On Windows, the installer can register extension handling capability and corresponding application metadata. However, modern Windows controls changing default applications according to user choice.

After installation:

1. Open Settings > Apps > Default apps.
2. Search for the extension to inspect, such as `.inv`.
3. Check which application is currently default.
4. If needed, the user selects InventoryDesk as the default application.
5. Try opening a file via double-click and via Open with.

Do not design installers assuming they can automatically claim default ownership for every extension. Respect user choices and verify the Open with workflow.

## 12. macOS: Document Types and Launch Services

On macOS, associations are represented via app bundle metadata and used by Launch Services to find applications capable of opening a document. After installing the app, Finder can display the application in Open With for declared file types.

Verify on macOS:

1. Install the application into the intended distribution location.
2. Open Finder and select a file with a registered extension.
3. Open Get Info to inspect file type and default application.
4. Use Open With to pick InventoryDesk if desired.
5. Use Change All if setting it as default for that file type.
6. Open a file both when the application is not running and when it is already running.

Do not edit `Info.plist` after signing the app bundle. If associations need updating, update the properties file and rebuild the package before signing/notarizing.

## 13. Linux: MIME Types and Desktop Entries

On Linux, desktop entries can declare the MIME types a launcher handles. jpackage combines file associations with the application's desktop metadata so desktop environments can locate the launcher.

After installation, check using commands:

~~~bash
xdg-mime query filetype sample.inv
xdg-mime query default application/vnd.example.inventory
~~~

The first command inspects the detected MIME type for the sample file. The second checks the default desktop entry for the MIME type if the desktop environment supports `xdg-mime`.

To set the default in a single user's test environment, you can use:

~~~bash
xdg-mime default inventorydesk.desktop application/vnd.example.inventory
~~~

The desktop entry name in the example must be the actual `.desktop` file installed by the package. This command alters the default choice in that user's environment; do not turn this into a mandatory root-level step inside the installer.

Test on GNOME, KDE Plasma, or supported desktop environments. How Open With, menus, and default handlers appear may differ.

## 14. File Associations with the Two-Stage app-image Workflow

If the build workflow separates into two stages:

1. Create the application image from JARs and runtime.
2. Create the installer from the application image.

Pass **--file-associations** at the installer creation stage:

Example `packaging/inventory-no-icon.properties` file:

~~~properties
mime-type=application/vnd.example.inventory
extension=inv
description=Inventory Document
~~~

~~~bash
jpackage \
  --type app-image \
  --name InventoryDesk \
  --input build/input \
  --main-jar inventory-app.jar \
  --main-class com.example.inventory.Main \
  --dest build/app-image

jpackage \
  --type deb \
  --name InventoryDesk \
  --app-version 1.4.0 \
  --app-image build/app-image/InventoryDesk \
  --file-associations packaging/inventory-no-icon.properties \
  --dest dist
~~~

In this two-stage example, the properties file omits `icon` to avoid depending on icon paths inside the input directory when passing only an application image. An application image by itself does not register associations with the operating system; registration occurs when the installer is installed. If custom association icons are needed in this workflow, verify how your active JDK resolves icons, ensure the icon exists in the input directory required by jpackage, and inspect the package contents before release.

## 15. Upgrades, Uninstallation, and Association Conflicts

File associations are package metadata. When releasing a new version, keep MIME types and extensions stable if the file format has not changed. If the format changes incompatibly, consider using a new versioned extension or MIME type to avoid opening files incorrectly.

Principles to follow:

- Do not register extensions the application does not genuinely support.
- Do not hijack popular MIME types of other applications just to appear in Open With.
- Keep association names and descriptions stable across releases.
- Verify whether upgrading the installer preserves handlers.
- Verify whether uninstalling removes metadata registered by the package.
- Do not delete or alter default choices for other applications.
- After changing an icon or description, install an upgrade and check the operating system's icon/MIME caches.

If two applications register the same extension, the OS may list both in Open With. The default application still depends on system policy and user preference.

## 16. Protecting the Application When Opening External Files

Extensions and MIME types are only identification hints, not proof of safe contents. A file ending in `.inv` can still contain corrupted, forged, or malicious content.

When opening files:

1. Normalize and validate paths.
2. Verify the file exists and is a regular file if required by business logic.
3. Enforce input size limits before reading the entire file.
4. Parse according to the format grammar; reject invalid structures.
5. Never execute embedded content or scripts solely because the file came via an association.
6. Do not overwrite the original file without explicit user action.
7. Report errors with helpful details while avoiding logging sensitive data.

For large files, use streaming APIs instead of `Files.readAllBytes`. For compressed or complex structured formats, enforce resource limits to prevent decompression bombs or excessive memory consumption.

## 17. Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| jpackage fails to create association | Properties file lacks both mime-type and extension | Add at least one of the two keys. |
| File type icon missing | Icon not in input directory or wrong filename | Place icon in the input directory and inspect package. |
| Only extension works on one OS | MIME type undeclared or desktop database not updated | Declare an appropriate MIME type and test on target OS. |
| Multiple file types open with wrong config | Improperly combined extensions into one properties file | Create one properties file per association and repeat `--file-associations`. |
| App launches without opening document | Main class ignores `args` | Parse each argument as a file path and handle it. |
| File path with spaces gets split | Application splits command-line string manually | Use each element of `args`; do not split on spaces. |
| Double-click still opens another app | User already picked another default handler | Check Default apps/Open With and let user select the app. |
| Opening a second file does not show in running window | App lacks single-instance/open-file forwarding mechanism | Design IPC or platform event handling and test separately. |
| Association disappears after upgrade/uninstall | Broken package metadata or installer lifecycle | Inspect association in new package and state after install/uninstall. |

## 18. File Association Testing Workflow

Before release, perform these steps on each operating system:

1. Create one properties file for each supported file type.
2. Confirm each association has an extension or MIME type.
3. Confirm icons are present in the input directory.
4. Build the installer using the exact JDK and target platform.
5. Install the application on a clean machine.
6. Confirm the operating system recognizes the extension/MIME type and lists the application.
7. Open files via double-click, Open With, and the launcher.
8. Verify paths received in `args` and confirm contents open properly.
9. Test paths containing spaces, Unicode characters, missing files, and malformed files.
10. Open another file while the application is already running to verify single-instance behavior.
11. Upgrade from a previous version and confirm the association still works.
12. Uninstall and verify handlers/metadata are cleaned up properly.

Do not test only on the build machine. Default apps and MIME databases may have been modified by other applications or user configuration; use a clean VM or a fresh test account.

## 19. Applying This in Modern Java Workflows

- Use **--file-associations** to declare file types the application genuinely supports.
- Create one separate properties file per association and pass the option multiple times.
- Declare at least `mime-type` or `extension`; declare both when accurate details are available.
- Place icons in the input directory and use resource paths independent of the build machine.
- Parse file paths from `args` and support spaces, Unicode, and multiple files.
- Validate files by actual contents; never trust extensions or MIME types as a security boundary.
- Distinguish registering a handler from setting the default application.
- Test behavior on Windows, macOS, and Linux, both when the app is closed and when already running.
- Verify associations after upgrades and uninstallation.

**--file-associations** allows a package to declare the document types an application can process. Properties files hold extension, MIME type, description, and icon metadata; operating systems use that metadata to locate the appropriate launcher. The application must receive and validate file paths, while default handler selection remains under operating system and user control.

## References

- [Oracle JDK 16 — Support Application Requirements: Set File Associations](https://docs.oracle.com/en/java/javase/16/jpackage/support-application-features.html)
- [Oracle JDK 16 — The jpackage Command](https://docs.oracle.com/en/java/javase/16/docs/specs/man/jpackage.html)
- [Oracle JDK 26 — The jpackage Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jpackage.html)
- [freedesktop.org — Shared MIME-info Database Specification](https://specifications.freedesktop.org/shared-mime-info/latest/)
- [freedesktop.org — Desktop Entry Specification](https://specifications.freedesktop.org/desktop-entry/latest/)
- [freedesktop.org — MIME Applications Specification](https://specifications.freedesktop.org/mime-apps/latest/)
- [Microsoft Support — Change Default Apps in Windows](https://support.microsoft.com/en-us/windows/apps/change-default-apps-in-windows)
- [Apple — CFBundleDocumentTypes](https://developer.apple.com/documentation/bundleresources/information-property-list/cfbundledocumenttypes)
