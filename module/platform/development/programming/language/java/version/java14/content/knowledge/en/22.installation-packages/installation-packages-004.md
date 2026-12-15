# Associating File Types with an Application When Creating Java Installers with jpackage

## Lesson Objectives

A desktop application is often not opened solely from a menu or icon. Users also expect to **double-click a file type** — for example, documents with the `.jotdemo` extension — so the operating system launches an application capable of reading that file type. This mechanism is called a **file association**: linking a **file type** to an **application/launcher** at the operating system level.

With modern Java, the `jpackage` tool supports declaring file type associations using the **`--file-associations`** option when creating an **application installation package**. Key distinctions to keep in mind:

- **Packaging and registration:** `jpackage` can generate metadata that allows the installer to register your application as a handler for the file type.
- **Default application selection:** whether the operating system automatically uses your application on every double-click is not solely up to `jpackage`; other applications and user choices still take precedence.
- **Content handling:** successful registration does not turn an application into an automatic file reader. The Java application must accept the file path and process the data safely itself.

After this lesson, you will create a `.properties` file describing a file type, integrate it with `jpackage` for Windows/macOS/Linux, build a Java 17+ program that accepts a file path, run standalone tests, and verify actual post-install behavior.

**Currency:** `jpackage` has been an official release tool since Java 16 and is supported in Java 17 and modern releases. This guide uses **JDK 17 and later**, does not use legacy packaging tools from older JDKs, and requires no preview or incubator features.

## 1. What Is a File Association?

Suppose you are developing an application called **JotDemo**, used to open UTF-8 text documents with the **`.jotdemo`** extension.

Without a file association:

1. The user locates the file `sample.jotdemo`.
2. The operating system may not know which application handles it; the user must choose `Open with` or launch the application first and open the file through a separate feature.

With an association registered and the operating system selecting JotDemo as the handler:

1. The user opens `sample.jotdemo` in the file manager.
2. The operating system looks up applications registered or chosen as default for that file type.
3. The operating system launches the **JotDemo launcher** and passes information about the opened file according to the platform's mechanism.
4. The Java application receives the path/resource, validates and reads the data, and displays the content.

```text
User opens sample.jotdemo
                |
                v
OS identifies file type
  (extension / MIME / metadata)
                |
                v
Look up registered handler app
  + user's default choice
                |
                v
Launcher from JotDemo installer
                |
                v
main(String[] args)
  receives the passed file path
                |
                v
Validate, read, and process document
```

**Note:** File association is not magical content recognition. The operating system may rely on extension, MIME, or platform metadata; meanwhile, the application must verify that the file actually matches the expected format, permissions, and resource limits. Renaming `virus.bin` to `notes.jotdemo` does not automatically make its contents safe.

## 2. Four Components to Distinguish

| Component | What is it? | Who is responsible? |
| --- | --- | --- |
| **Extension** | File name suffix, e.g., `.jotdemo` | Format creator and operating system |
| **MIME type** | Data type label, e.g., `application/x-jotdemo` | Format specification and OS mechanism |
| **Association registration** | Metadata stating the application can handle the file type | Package/installer and operating system |
| **Application handler** | Code that receives the opened file and performs reading/display | Java code written by you |

Crucial takeaway: **`jpackage` only assists with application registration at the installer layer**; it does not write `main` logic for you, turn a JAR into a document parser, or claim authority to override the user's default application in every situation.

Moreover, one application can register multiple file types, and one file type can have multiple capable applications. When there is competition, the default selection mechanism or `Open with` dialog depends on the OS and user settings.

## 3. The Core Option: `--file-associations`

General syntax:

```bash
jpackage ... --file-associations path/to/type.properties
```

`--file-associations` takes a **path to a Java Properties file** containing `key=value` pairs describing **one file type association**. Current `jpackage` documentation allows these keys:

| Properties key | Role | Example |
| --- | --- | --- |
| `extension` | File extension the app handles | `jotdemo` |
| `mime-type` | Document MIME type | `application/x-jotdemo` |
| `description` | Short description for the association | `JotDemo text document` |
| `icon` | Icon for the file type | `document.ico` or OS-appropriate resource |

An association must have **at least one of the two keys `extension` or `mime-type`**. Both may be provided. `description` and `icon` are optional.

**Correct formatting:** For example, the extension is written as `extension=jotdemo` **without a leading dot** in the properties file. The actual file on the filesystem is `sample.jotdemo`. This is the format Oracle uses in official examples (`extension=js`, `extension=groovy`).

**Icon:** If `icon=...` is declared, the icon resource must reside inside the `--input` directory at packaging time per Oracle guidelines. Choose an icon format suited to the target platform. If you do not yet have a valid icon, **omit this key entirely** to use the default icon and avoid build failures from an invalid path.

**One association per properties file:** To add a second type, create another file and pass **another `--file-associations` flag**. Do not stuff multiple arbitrary file types into a single `extension` key expecting it to act like a list.

## 4. Complete Properties File Example

Create the project layout:

```text
jotdemo-project/
  src/
    lesson/
      assoc/
        JotDemo.java
  associations/
    jotdemo.properties
  classes/     (created by javac)
  input/       (contains jotdemo.jar)
  dist/        (contains installer package)
  sample.jotdemo
```

Contents of **`associations/jotdemo.properties`**:

```properties
extension=jotdemo
mime-type=application/x-jotdemo
description=JotDemo text document
```

Explanation:

- `jotdemo` is a custom extension for this example; avoid common types like `txt`, `pdf`, or `png` so you do not inadvertently compete for opening documents with existing software.
- `application/x-jotdemo` is an **example MIME name**, not a globally standardized registered MIME type. For a real product release, select a MIME identifier appropriate to the format and your organization's registration/namespace policy.
- `description` allows the operating system and packaging tools to show a friendly label.
- No `icon` is specified; the app uses default resources, avoiding the need to prepare per-OS image files.

You can store association properties **outside the `input` directory** and pass a **relative or absolute path** via `--file-associations`. `--input` holds the application payload; the properties file is configuration for the packaging tool.

If a real application also handles `.jotnote` with a different MIME type, create a separate `associations/jotnote.properties` file and pass the option a second time:

```bash
--file-associations associations/jotdemo.properties --file-associations associations/jotnote.properties
```

The snippet above is **an option fragment of a `jpackage` command**, not a standalone shell command. `jotnote.properties` must describe the second file type with its own keys and is not auto-generated by this snippet.

## 5. Two Stages: Building the App Package and Registering with the OS

This is the most common source of confusion.

### Stage A — Build Artifact

`jpackage` takes the compiled/JAR-packaged Java application and builds a Java runtime image and OS-appropriate launcher. You can use `--type app-image` to inspect a bundle **not yet installed on the system**.

### Stage B — Install / Register

When you create an **installation package** (`msi`/`exe` on Windows, `dmg`/`pkg` on macOS, `deb`/`rpm` on Linux) and the user installs/registers the application, the association metadata gets its chance to be recognized by the operating system. Oracle categorizes `--file-associations` under **options for creating the application package**, and the documentation describes creating associations **when the application is installed**.

Therefore:

- **`jpackage --type app-image` succeeding** does not mean `sample.jotdemo` will automatically open in JotDemo when double-clicked.
- **An installer building successfully** does not prove the app has been installed or has become the default app.
- You must **install the package on the target OS**, verify the handler is registered, and test `Open with` or double-clicking.
- If the OS prefers another application, the user may need to **select JotDemo as the default app** for that file type.

**Do not forcibly overwrite popular file associations** in an installer just to ensure your program becomes the default. A well-behaved installer respects user choices and OS policies.

## 6. Complete Java 17+ Code: Handler Receiving the Opened File

To verify the association, the program must **actually receive and read the file**. The example below has two modes:

- `--cli path`: runs a check from the terminal, printing deterministic results to stdout.
- `path`: path received when a user opens a file via association; displays a Swing dialog so it is visible even when the launcher has no console. In a headless environment, it prints to stdout instead of opening GUI dialogs.

The example reads the **first line of a UTF-8 file**, restricts the extension to `.jotdemo`, and caps file size at **64 KiB**. These checks highlight that file associations do not automatically validate content or access permissions.

Create the file **`src/lesson/assoc/JotDemo.java`**:

```java
package lesson.assoc;

import java.awt.GraphicsEnvironment;
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Locale;
import javax.swing.JOptionPane;

public final class JotDemo {
    private JotDemo() {
    }

    public static void main(String[] args) throws IOException {
        boolean cli = args.length == 2
                && "--cli".equals(args[0]);

        if ((!cli && args.length != 1)
                || (cli && args.length != 2)) {
            System.err.println(
                    "Usage: JotDemo [--cli] <document.jotdemo>");
            return;
        }

        Path file = Path.of(args[cli ? 1 : 0])
                .toAbsolutePath()
                .normalize();

        String name = file.getFileName().toString();
        if (!name.toLowerCase(Locale.ROOT)
                .endsWith(".jotdemo")) {
            throw new IllegalArgumentException(
                    "Expected a .jotdemo file: " + name);
        }

        if (!Files.isRegularFile(file)) {
            throw new IllegalArgumentException(
                    "Not a regular file: " + file);
        }

        if (Files.size(file) > 64 * 1024) {
            throw new IllegalArgumentException(
                    "File exceeds 64 KiB: " + name);
        }

        String first;
        try (BufferedReader reader =
                Files.newBufferedReader(
                        file, StandardCharsets.UTF_8)) {
            first = reader.readLine();
        }

        String summary = "file=" + name
                + "\nfirst="
                + (first == null ? "<empty>" : first);

        if (cli || GraphicsEnvironment.isHeadless()) {
            System.out.println(summary);
        } else {
            JOptionPane.showMessageDialog(
                    null,
                    summary,
                    "JotDemo",
                    JOptionPane.INFORMATION_MESSAGE);
        }
    }
}
```

### Code Breakdown

1. `args` holds **the arguments passed to the application**. In the file association launcher model, the OS/launcher typically passes the opened file path. This example supports one path per invocation; real apps need to handle multiple files/URIs if the platform requires it.
2. `--cli` is a **test mode defined by this example**, not a built-in `jpackage` parameter.
3. `Path.of(...)` converts the argument string into a `Path`. Using `toAbsolutePath().normalize()` produces a clean path representation, **not** permission validation or protection against all forms of path traversal.
4. The code validates the extension and file existence. A matching file name **does not prove valid content**; real applications need a parser and schema validation tailored to their format.
5. `Files.size(file)` avoids accidentally reading huge files in the demo. This is only a preliminary check; in untrusted environments, guard against race conditions and enforce limits while actually reading.
6. `BufferedReader` reads one line and closes the file via `try-with-resources` without loading the entire file into RAM.
7. CLI mode prints two deterministically testable lines; association-open mode shows a dialog because typical GUI launchers have no visible console.
8. `JOptionPane` belongs to the `java.desktop` module. If you build a minimal runtime with `jlink`, make sure the runtime image includes the modules your app needs. With default `jpackage`, test that the packaged app actually runs rather than guessing which modules were picked.

**Security note:** Since the file path comes from the OS or user, never invoke shell commands from the file name, never execute file contents as code, and never dump full sensitive data in debug logs. This demo shows only the file name and first line; real display behavior should match application policy.

## 7. Compiling and Testing the Application Before Packaging

From the project root, create output directories.

**Linux/macOS:**

```bash
mkdir -p classes input associations dist
```

**Windows PowerShell:**

```powershell
New-Item -ItemType Directory -Force -Path classes,input,associations,dist | Out-Null
```

Save the Java file and `associations/jotdemo.properties` exactly as above using an editor. Then compile:

```bash
javac --release 17 -encoding UTF-8 -d classes src/lesson/assoc/JotDemo.java
```

`--release 17` ensures the code and APIs are compiled for Java 17 compatibility. `-d classes` places `lesson/assoc/JotDemo.class` into the output directory according to its package.

Create the JAR with `Main-Class` in the manifest:

```bash
jar --create --file input/jotdemo.jar --main-class lesson.assoc.JotDemo -C classes .
```

Inspect the JAR:

```bash
jar --list --file input/jotdemo.jar
```

The listing will contain `lesson/assoc/JotDemo.class` along with the manifest and archive metadata; file order is not a fixed contract.

### Preparing a Sample File

**Linux/macOS:**

```bash
printf 'Hello from JotDemo\n' > sample.jotdemo
```

**Windows PowerShell:**

```powershell
Set-Content -Path sample.jotdemo -Value 'Hello from JotDemo' -Encoding ascii
```

`-Encoding ascii` is valid here because the demo content contains only ASCII characters, and ASCII is a valid subset of UTF-8. This avoids unexpected BOMs in some PowerShell versions. For real UTF-8 content (such as Vietnamese documents), create UTF-8 without BOM per format requirements rather than forcing ASCII.

Run the test:

```bash
java -jar input/jotdemo.jar --cli sample.jotdemo
```

**Exact expected stdout:**

```text
file=sample.jotdemo
first=Hello from JotDemo
```

This result is determined by the contents of the example's `sample.jotdemo` and does not depend on whether file associations are installed. If the command does not output these exact two lines, fix the **Java app/JAR/test file** before blaming `jpackage` or the operating system.

### Testing Additional Edge Cases

- `java -jar input/jotdemo.jar --cli missing.jotdemo`: must fail because it is not a regular file.
- `java -jar input/jotdemo.jar --cli sample.txt`: must fail on the extension check.
- An empty `.jotdemo` file: the program prints `first=<empty>`.
- A `.jotdemo` file larger than 64 KiB: the program throws `IllegalArgumentException`.
- File names with spaces like `"my notes.jotdemo"`: must be passed as **a properly quoted single argument** when run from a shell; file managers pass paths using their own platform mechanisms.
- If a user picks a non-UTF-8 file, reading may fail. Real apps should detect or handle encoding and report errors clearly instead of assuming all input is valid.

**Do not use CLI stdout as proof that OS file associations are registered.** It only tests the file-handling logic.

## 8. Creating an App-Image to Test the Launcher — Not Registered File Associations

Before building an installer, you can build an image to verify the program and its module dependencies:

```bash
jpackage --type app-image --name JotDemo --input input --main-jar jotdemo.jar --dest image-out
```

The `image-out` directory will hold the OS-appropriate bundle with a launcher, app files, and needed runtime. Use the generated launcher to verify the application runs on the bundled Java runtime.

For example, testing the launcher on Linux typically uses a path like:

```bash
./image-out/JotDemo/bin/JotDemo --cli sample.jotdemo
```

On macOS, the launcher usually sits inside `JotDemo.app/Contents/MacOS/`; on Windows, it is `JotDemo.exe` inside the image. Structure can vary by JDK version, so inspect the actual artifact rather than hardcoding paths in deployment scripts.

**Important:** At the `app-image` step, you are only verifying that **the launcher starts the program**. Do not claim double-clicking `sample.jotdemo` will automatically launch JotDemo before the installer is installed and the OS registers the association.

If `image-out` already exists from a previous build, use a fresh output directory or clean old contents **deliberately**; do not accidentally overwrite untested artifacts.

## 9. Creating an Installer with `--file-associations`

Once the app and properties file are ready, build the platform-specific installer. **Each machine only runs the command for its own OS.**

### Windows

```powershell
jpackage --type msi --name JotDemo --input input --main-jar jotdemo.jar --file-associations associations/jotdemo.properties --dest dist
```

Depending on the JDK version, Windows requires **WiX Toolset** and supported installer build tools. You can use `--type exe` instead of `--type msi` for the other installer format. `--file-associations` remains a **path to the properties file**, not an extension or class name.

`--win-console` is unnecessary for the GUI file-opening example since the app uses `JOptionPane`. If shipping a command-line tool that requires a console, Windows provides `--win-console` for the launcher; that option is **not** a prerequisite for file associations.

### macOS

```bash
jpackage --type dmg --name JotDemo --input input --main-jar jotdemo.jar --file-associations associations/jotdemo.properties --dest dist
```

`--type dmg` creates a macOS distribution disk image. Users still must install/register the app per OS mechanisms and may need to select JotDemo in `Open With`. For broad distribution, code signing and notarization are separate steps, not fulfilled merely by `--file-associations`.

### Linux (Debian/Ubuntu)

```bash
jpackage --type deb --name JotDemo --input input --main-jar jotdemo.jar --file-associations associations/jotdemo.properties --dest dist
```

On an appropriate RPM distro, choose `--type rpm` instead of `deb`. OS packagers have their own dependencies: for example, Oracle notes Debian/Ubuntu may need `fakeroot`; RPM requires RPM build tools.

On Linux, associations usually interact with the desktop environment's MIME/desktop entry system. **Do not conclude every distro, desktop environment, or user session will automatically make JotDemo the default** simply because the package built and installed.

### What Actually Happens at Build Time?

1. `--input input` provides the compiled payload (`jotdemo.jar`).
2. `--main-jar jotdemo.jar` names the application JAR containing manifest `Main-Class`.
3. `--file-associations associations/jotdemo.properties` adds handler descriptors for the file type.
4. `--type ...` chooses the OS-appropriate installer format.
5. `--dest dist` sets where the installer output is placed, **not** the directory of user files to open.

For a second file association, add another `--file-associations` option pointing to **another properties file**, per Oracle rules. Do not use `--arguments sample.jotdemo` to simulate file associations: `--arguments` sets **default arguments when no arguments are supplied** and does not register a file type with the OS.

## 10. Post-Install Testing: Three Distinct QA Layers

To conclude that "file associations work," test in order.

### Layer 1 — Java Handler

`java -jar input/jotdemo.jar --cli sample.jotdemo` must return:

```text
file=sample.jotdemo
first=Hello from JotDemo
```

If it fails, investigate path/encoding handling code. This is not yet an installer test.

### Layer 2 — Launcher / Application Image

Run the launcher from the app image with `--cli sample.jotdemo`. If it fails to start, check the bundled runtime, modules, dependencies, and main class configuration. A working launcher **does not** prove the association is registered.

### Layer 3 — Installer and OS Registration

Install the package on a matching test machine or VM, then test:

1. Open the file manager and select `sample.jotdemo`.
2. Check whether JotDemo **appears in the `Open with` list**.
3. Pick JotDemo as the handler (or default, if desired) when the OS permits.
4. Open `sample.jotdemo` via user action; the app should display the `JotDemo` dialog showing `file=...` and `first=...`.
5. Rename or create a file with spaces in its path, e.g., `my notes.jotdemo`, and verify the app still receives **one valid path**.
6. Test uninstallation; verify the OS updates association/handler state properly without leaving a dangling launcher pointing to a removed target.

**Do not treat "an icon appeared" as complete proof.** Icons, registry/MIME metadata, default selection, and the application actually reading the file are distinct layers.

### Inspection Touchpoints by OS

| OS | Typical places to check | Notes |
| --- | --- | --- |
| Windows | `Open with`, Settings -> Apps -> Default apps | Registering a handler does not always change a user's existing default app |
| macOS | Finder -> Get Info -> Open with | May require choosing the handler and `Change All` per user decision |
| Linux | File manager, MIME applications/default apps | Desktop-dependent; `xdg-mime` can query mappings if available |

Optional example on a Linux desktop with XDG utilities:

```bash
xdg-mime query filetype sample.jotdemo
xdg-mime query default application/x-jotdemo
```

Output depends on the system and MIME setup; there is no fixed stdout for these two commands. `xdg-mime` is not a Java/JDK requirement, and `default` results can differ across users or desktop environments.

## 11. Association Conflict Scenarios

### One Extension Registered by Multiple Apps

Many programs handle `.txt`, `.json`, `.csv`, or `.md`. Installing JotDemo does not mean it should become the default for such common extensions. The OS may retain the current choice, show `Open with`, or let the user change defaults.

**Recommendation:** For new formats, use a dedicated extension. For existing formats, provide opening support via menus/`Open with` without forcing default changes against user intent.

### MIME Type Mismatches Extension

If `mime-type` indicates one format while `extension` represents another, desktops may behave unexpectedly. Keep format documentation, metadata, and actual supported contents aligned; test on the target OS.

### Application Ignores Arguments

If Java's `main(String[] args)` ignores all arguments, even when the OS successfully launches the executable, the user will not see their file open. File association only **declares handling capability**; it does not magically create document-opening code.

### Paths with Spaces and Unicode Characters

Do not split paths with `split(" ")` or interpolate them unescaped into shell commands. The OS/launcher passes arguments using its own mechanism; the app should call `Path.of(args[index])` on the exact **single argument** received. Test names with spaces and Unicode on the real OS.

### Double-Click Differs from Running in Terminal

A Java console app printing to `System.out` might not have a console window when opened via a file manager. That is why the example uses a **Swing dialog** in file-open mode. Real applications typically open a GUI window, document view, or editor instead of only logging to stdout.

### Associations Are Not Digital Signatures

Having a file association does not prove the installer is signed, the input file is trustworthy, or the app has permissions to open every file. Those are independent concerns.

## 12. Common Mistakes When Using jpackage

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Writing `--file-associations jotdemo` | Tool expects a **properties file path** | Use `associations/jotdemo.properties` |
| Writing `extension=.jotdemo` | Differs from official syntax, may not be handled by OS as expected | Write `extension=jotdemo` |
| Omitting both `mime-type` and `extension` | Association lacks required identification info | Provide at least one key, ideally clearly |
| Pointing `icon` to a nonexistent file | Build may fail or icon is wrong | Omit icon or prepare valid resource |
| Putting multiple types in one properties file without rules | May fail to create desired associations | One properties file per type, repeat option |
| Using only `--type app-image` | No installer step to register with OS | Build/install native package and test |
| Building installer without installing it | Does not prove registry/MIME updated | Install on an appropriate test machine |
| Expecting installer to always seize default | OS/user policy may keep another app | Respect defaults, test `Open with` |
| Not handling `args` in Java `main` | App launches but does not read the file | Accept path, validate, open file |
| Reading arbitrary files unchecked | Risks of huge files, wrong encoding, malicious content | Validation, size limits, permissions |
| Packaging for another OS in the same `jpackage` call | Tool does not support cross-platform packaging directly | Build on the target OS |
| Forgetting `java.desktop` in a custom runtime | Swing GUI may fail to run | Ensure runtime includes needed modules |
| Installing multiple versions with the same identifier | Can conflict handlers and upgrades | Manage versions, package IDs, and uninstall |
| Testing immediately after changing defaults without checking OS state | Changes might not be applied or caches need refresh | Verify mapping and reopen a test file |

Additionally, `jpackage` packages JARs and runtimes, **it does not compile unbuilt Java code**. You must run `javac`/your build tool first to produce a valid JAR. File associations also neither require nor imply AOT compilation to machine code.

## 13. Security, Privacy, and UX

### Open Only Formats the App Understands

Extensions and MIME types do not replace content validation. The example limits to `.jotdemo` and 64 KiB. Real applications should check magic bytes/schemas where applicable, encoding, permissions, symbolic links, and malformed inputs per an appropriate threat model.

### Never Pass Paths as Shell Commands

If opening files via `ProcessBuilder`, pass every parameter as a separate argument element and never concatenate paths into an arbitrary shell command string. In this lesson, the app reads directly via `java.nio.file.Files`, avoiding any shell.

### Do Not Overwrite Default Choices

Even when an installer can propose an association, changing the default app disrupts user workflows. Accurately declare the file types your software handles and let users opt in via UI/OS settings.

### Test on Target Versions and Architectures

Windows MSI/EXE, macOS DMG/PKG, and Linux DEB/RPM register applications differently. Select the right OS/architecture, signing/notarization policies, dependencies, and install permissions. Do not assume file associations work on all three OSes just because they worked on one.

### Uninstallation and Upgrades

Uninstalling an application can leave file type associations or default handlers needing OS updates. Test fresh installs, upgrades, uninstallation, side-by-side installs, and name/identifier conflicts to avoid orphaned entries or broken launchers.

## 14. Layered QA Verification Table

| Layer | Check | Valid result |
| --- | --- | --- |
| Java source | `javac --release 17` | Class files generated, zero compile errors |
| JAR | `java -jar ... --cli sample.jotdemo` | Exact two stdout lines |
| Properties | Contains `extension=jotdemo` and suitable MIME | Valid file, read by `jpackage` |
| App image | Launcher runs with argument | Runtime and JAR have needed dependencies |
| Native installer | `jpackage --type ... --file-associations ...` | Builds cleanly on target OS |
| OS registry/MIME/Launch Services | JotDemo appears as handler for `.jotdemo` | Handler registered, not necessarily default |
| User opens file | Open file with JotDemo from file manager | Dialog displays correct filename/first line |
| File path with spaces | `my notes.jotdemo` | Not split into multiple arguments |
| Invalid path | Nonexistent / non-regular file | App reports error properly |
| Invalid data | Wrong extension, oversized file, bad encoding | Does not process blindly |
| Uninstall | Remove JotDemo | OS updates handler/default state cleanly |

Do not mark **QA PASS for associations** solely because `jpackage` returned exit code 0. Only conclude after **installing** and verifying file-opening behavior on the target operating system.

## 15. Practice Exercises

### Exercise A — Create Your First Association

Create `jotdemo.properties` with `extension`, `mime-type`, and `description` as shown. Compile `JotDemo.java`, create the JAR, and run the CLI test on a small file. Explain why a passing CLI test does not mean the association exists yet.

### Exercise B — Package and Install

Build an installer for your operating system. Install the package, check JotDemo in `Open with`, then try opening `sample.jotdemo`. Document the OS actions taken; if setting a default is needed, do so using official OS UI.

### Exercise C — Two File Types

Create a second properties file for `.jotnote`, repeating `--file-associations` in the `jpackage` command. Open both types after installation. Update the Java handler to permit both extensions **deliberately**, rather than changing only properties and expecting the code to adapt automatically.

### Exercise D — Test Difficult Cases

Test a file named `my notes.jotdemo`, a name with Unicode characters, an empty file, a nonexistent file, a file over 64 KiB, and a file with invalid encoding. Note which layer detects each error: OS association, arguments passed to the launcher, or Java code.

### Exercise E — Respecting the Default App

Suppose a machine has two apps installed that can open `.jotdemo`. Confirm JotDemo can still be chosen via `Open with` even while the other app is default; do not alter defaults without user consent.

### Exercise F — Preparing for Real Release

Write a checklist covering code signing/notarization, install permissions, testing on a clean VM, OS/CPU compatibility, upgrades, and uninstallation. Explain why a file association **is neither a security mechanism nor a file parser**.

**Pass criteria:** The learner can name the four properties keys, create and use `--file-associations` accurately, distinguish build/install/default-app stages, and demonstrate the Java app receiving, validating, and handling a **real user-opened file** on the target OS.

## Official References

- [Oracle Java SE 26 — Support Application Requirements, Set File Associations](https://docs.oracle.com/en/java/javase/26/jpackage/support-application-features.html): guidance on `extension`, `mime-type`, `description`, `icon`, and one-association-per-properties-file rule.
- [Oracle Java SE 26 — jpackage command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jpackage.html): `--file-associations` under options for creating the application package, installer formats, and platform limits.
- [Oracle Java SE 17 — jpackage command](https://docs.oracle.com/en/java/javase/17/docs/specs/man/jpackage.html): API/tool usage on JDK 17+.
- [Oracle Java SE 26 — Packaging Overview](https://docs.oracle.com/en/java/javase/26/jpackage/packaging-overview.html): application images, installers, and prerequisites per OS.
- [Oracle Java SE 17 — java launcher](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html): how arguments are passed to a Java main class and JAR execution.
- [OpenJDK JEP 392 — Packaging Tool](https://openjdk.org/jeps/392): standardization of `jpackage` in JDK 16.

**Remember:** **`--file-associations` describes file-opening capability for the installer to register with the OS.** It does not replace Java file-reading logic, guarantee the app becomes default, or activate itself when only building an `app-image`. Only after installing, picking the appropriate handler, and opening a real file can you confirm the association works.