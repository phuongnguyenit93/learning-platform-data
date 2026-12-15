# Creating Additional Launchers with --add-launcher and Properties Files

## 1. Why Does an Application Need Multiple Launchers?

A desktop application or internal utility may have multiple ways of starting up. For instance, the same program might run in user mode, admin mode, diagnostics mode, or open an interface dedicated to a specific workflow.

If each mode required a different launch command, users would have to memorize arguments or write scripts themselves. `jpackage` supports creating additional launchers inside the same application image via the `--add-launcher` option.

Each additional launcher can have:

- Its own launcher name.
- Its own main class or main module if the application needs one.
- Its own set of default arguments passed into the application.
- Its own JVM options.
- Its own version and icon.
- Console configuration on Windows.

The launchers share the same application image and bundled runtime. As a result, a single installation package can provide multiple entry points without packaging duplicate copies of the same runtime.

`jpackage` became a production-ready tool in JDK 16 via JEP 392. It remains the maintained Java application packaging tool in modern JDKs. This lesson focuses on launcher properties that remain supported, without relying on experimental syntax or outdated options.

Lesson goals:

- Understand the roles of the primary launcher and additional launchers.
- Create properties files for each launcher.
- Use `--add-launcher` multiple times in one packaging command.
- Distinguish application arguments from JVM options.
- Select a main JAR or main module for a launcher.
- Create launchers with different configurations that share the same runtime.
- Inspect the application image and debug launcher configurations.

## 2. Primary Launcher and Additional Launchers

When running `jpackage`, options on the command line define the application's primary launcher. The `--add-launcher` option creates an alternate launcher based on the primary launcher's configuration.

For example, an application has a primary launcher:

~~~text
AcmeDesk
~~~

and two additional launchers:

~~~text
AcmeDesk
AcmeDesk-Admin
AcmeDesk-Diagnostics
~~~

All three launchers reside in the same application image. An additional launcher can override certain settings of the primary launcher, such as default arguments or JVM options.

An additional launcher does not create an independent application with its own separate runtime. It is an alternate way to launch the packaged application.

Command structure:

~~~bash
jpackage [primary application options] \
    --add-launcher LauncherNameA=launcher-a.properties \
    --add-launcher LauncherNameB=launcher-b.properties
~~~

Each launcher needs its own properties file and its own `--add-launcher` flag. You can repeat this option to create multiple launchers in the same packaging run.

## 3. --add-launcher Syntax

Syntax:

~~~text
--add-launcher launcher-name=properties-file
~~~

Where:

| Component | Meaning |
| --- | --- |
| `launcher-name` | Name of the additional launcher to be created. |
| `properties-file` | Path to the properties file containing launcher configuration. |

The file path can be absolute or relative to the current working directory when running `jpackage`.

Example:

~~~bash
jpackage \
    --name AcmeDesk \
    --input input \
    --main-jar acme-desk.jar \
    --main-class com.acme.desktop.Main \
    --add-launcher Admin=launchers/admin.properties
~~~

The command above:

- Creates an application named `AcmeDesk`.
- Uses `acme-desk.jar` as the main JAR.
- Runs the `com.acme.desktop.Main` class.
- Creates an additional launcher named `Admin` using settings in `launchers/admin.properties`.

Launcher names containing spaces should be wrapped in double quotes on the command line. Use simple, recognizable names that do not collide with other launcher names.

## 4. Properties File Structure

A properties file is a list of key-value pairs, one property per line:

~~~properties
arguments=--mode admin --read-only
java-options=-Xms256m -Xmx1g
app-version=2.1.0
~~~

No section headers like INI files are needed. Key names and an equals sign separate the property name from its value.

Common launcher properties supported in modern JDKs include:

| Key | Meaning |
| --- | --- |
| `module` | Module containing the main class; can specify module name or module name with main class. |
| `main-jar` | JAR containing the launcher's main class. |
| `main-class` | Fully qualified name of the main class, used with main JAR. |
| `arguments` | Default arguments passed to the main class. |
| `java-options` | Options passed to the JVM when the launcher runs. |
| `app-version` | Application or launcher version. |
| `icon` | Icon used for the additional launcher. |
| `win-console` | On Windows, requests opening a console with the application when set to `true`. |

A launcher file must set at least one property. Values supplied in the file can supplement or override the corresponding options from the primary launcher command.

The set of available properties can depend on the JDK version and platform. When building production software, check `jpackage --help` and the documentation of the exact JDK used for packaging. This lesson only uses common launcher properties that remain supported.

## 5. Distinguishing arguments and java-options

The two properties most easily confused are `arguments` and `java-options`.

- `arguments` are application arguments passed into `main(String[] args)`.
- `java-options` are options configuring the JVM before the application starts running.

Example:

~~~properties
arguments=--mode admin --config conf/admin.properties
java-options=-Xms256m -Xmx1g -Dapp.profile=admin
~~~

In the Java application:

~~~java
public class Main {
    public static void main(String[] args) {
        for (String arg : args) {
            System.out.println(arg);
        }

        System.out.println(
            System.getProperty("app.profile")
        );
    }
}
~~~

Values in `arguments` appear in the `args` array. The `app.profile` property is read via `System.getProperty` because it was passed with `-D` in JVM options.

Do not place application business arguments in `java-options`. Conversely, do not place `-Xmx` or `-D...` in `arguments` expecting the JVM to process them.

### Default Arguments

`arguments` defines default arguments for the launcher when the user does not pass application arguments on the command line. If the user launches with custom arguments, the launcher uses the supplied arguments according to the launcher's contract.

This is useful when each launcher represents a default mode, while users or scripts can still pass arguments to control a specific run.

## 6. Creating a Launcher for Admin Mode

Suppose `AcmeDesk` supports user mode and admin mode. The primary launcher runs normal mode, and the additional launcher runs admin mode.

File `launchers/admin.properties`:

~~~properties
arguments=--mode admin --config conf/admin.properties
java-options=-Xms256m -Xmx1g -Dapp.profile=admin
app-version=2.1.0
~~~

Packaging command:

~~~bash
jpackage \
    --type app-image \
    --name AcmeDesk \
    --input input \
    --main-jar acme-desk.jar \
    --main-class com.acme.desktop.Main \
    --app-version 2.1.0 \
    --dest dist \
    --add-launcher Admin=launchers/admin.properties
~~~

The application image will have the primary launcher and the `Admin` launcher. The Admin launcher passes admin-mode arguments and its own JVM options.

In the application, you can parse the argument:

~~~java
public class Main {
    public static void main(String[] args) {
        String mode = "user";

        for (int i = 0; i < args.length - 1; i++) {
            if ("--mode".equals(args[i])) {
                mode = args[i + 1];
            }
        }

        System.out.println("Starting in mode: " + mode);
    }
}
~~~

This example only illustrates detecting the mode. Real applications must still verify user permissions before executing administrative features. A launcher name or `--mode admin` argument is not an authentication or security authorization mechanism.

## 7. Creating Multiple Launchers in One Packaging Run

You can create multiple launchers with different configurations.

File `launchers/admin.properties`:

~~~properties
arguments=--mode admin
java-options=-Xms256m -Xmx1g -Dapp.profile=admin
~~~

File `launchers/diagnostics.properties`:

~~~properties
arguments=--mode diagnostics --log-level debug
java-options=-Xms128m -Xmx768m -Dapp.profile=diagnostics
~~~

File `launchers/import.properties`:

~~~properties
arguments=--mode import --batch-size 500
java-options=-Xms512m -Xmx2g -Dapp.profile=import
~~~

Command:

~~~bash
jpackage \
    --type app-image \
    --name AcmeDesk \
    --input input \
    --main-jar acme-desk.jar \
    --main-class com.acme.desktop.Main \
    --dest dist \
    --add-launcher Admin=launchers/admin.properties \
    --add-launcher Diagnostics=launchers/diagnostics.properties \
    --add-launcher Import=launchers/import.properties
~~~

The result has four entry points:

| Launcher | Default Arguments | JVM Profile |
| --- | --- | --- |
| AcmeDesk | Per primary launcher config | Per primary launcher config |
| AcmeDesk-Admin | `--mode admin` | `admin` |
| AcmeDesk-Diagnostics | `--mode diagnostics --log-level debug` | `diagnostics` |
| AcmeDesk-Import | `--mode import --batch-size 500` | `import` |

Each launcher has its own properties file, keeping configuration readable and easy to track in source control.

## 8. Configuring a Modular Launcher

`jpackage` supports modular and non-modular applications. For modular applications, a launcher can use the `module` property.

Suppose the application has module `com.acme.desktop` and main class `com.acme.desktop.Main`.

Properties file:

~~~properties
module=com.acme.desktop/com.acme.desktop.Main
arguments=--mode admin
java-options=-Xmx1g -Dapp.profile=admin
~~~

Packaging command for a modular application:

~~~bash
jpackage \
    --type app-image \
    --name AcmeDesk \
    --module-path mods \
    --module com.acme.desktop/com.acme.desktop.Main \
    --dest dist \
    --add-launcher Admin=launchers/admin.properties
~~~

The `module` value can be just the module name if the main class is already specified in the module descriptor; if you need to specify the main class explicitly, use `module-name/main-class`.

For non-modular applications, use `main-jar` and `main-class`:

~~~properties
main-jar=acme-desk.jar
main-class=com.acme.desktop.Main
arguments=--mode admin
~~~

Do not configure both `module` and `main-jar` for the same launcher. Choose one launch model that fits the application.

## 9. Using Icons and Windows Console for Launchers

An additional launcher can use its own icon:

~~~properties
arguments=--mode admin
icon=icons/admin.ico
~~~

Icons help users distinguish entry points in a desktop environment. Icon formats and dimensions must match the packaging platform.

On Windows, the `win-console` property controls whether a console opens alongside the launcher:

~~~properties
arguments=--mode diagnostics
win-console=true
~~~

This is useful for diagnostic launchers or command-line tools that need to display output. For standard desktop launchers, leave the default behavior suited to the application.

`win-console` is a Windows platform property. Do not assume it has the same effect on Linux or macOS.

## 10. Handling Values with Spaces

The `arguments` value can contain multiple parameters. If a parameter contains spaces, wrap that individual parameter in double quotes.

Example:

~~~properties
arguments=--mode import --input "D:/Acme Data/Orders"
~~~

This way, the path with spaces is passed as a single argument. Without quotes, the path could be split into multiple arguments.

Similarly, `java-options` can contain multiple JVM options:

~~~properties
java-options=-Xms256m -Xmx1g -Dapp.name=AcmeDesk
~~~

If a JVM option value contains spaces, follow the quoting rules of launcher properties and the corresponding shell/platform. Test the generated launcher directly and inspect the values received inside the application.

Do not use shell escaping syntax to guess how the properties parser behaves. Properties files are read by `jpackage` and then the launcher interprets the argument list according to the tool's own rules.

## 11. Which Settings Does an Additional Launcher Override?

Options in a properties file are used to supplement or override the corresponding options on the command line that created the primary launcher.

For example, the primary launcher has:

~~~bash
jpackage \
    --name AcmeDesk \
    --input input \
    --main-jar acme-desk.jar \
    --main-class com.acme.desktop.Main \
    --arguments "--mode user" \
    --java-options "-Xmx512m"
~~~

The additional launcher has:

~~~properties
arguments=--mode admin
java-options=-Xmx1g -Dapp.profile=admin
~~~

When running the Admin launcher, its own settings apply to that launcher. The primary launcher retains its own settings.

Only list the properties that need to change in each file. Do not copy the entire primary configuration into every properties file when a launcher only differs in a few values; redundant configuration increases the risk of launchers drifting out of sync when the application is updated.

## 12. Inspecting the Application Image After Packaging

Create an application image before building an installer to test the launchers.

Example:

~~~bash
jpackage \
    --type app-image \
    --name AcmeDesk \
    --input input \
    --main-jar acme-desk.jar \
    --main-class com.acme.desktop.Main \
    --dest dist \
    --add-launcher Admin=launchers/admin.properties \
    --add-launcher Diagnostics=launchers/diagnostics.properties
~~~

After creation succeeds:

1. Inspect the application image directory.
2. Confirm the primary launcher exists.
3. Confirm the additional launchers are present.
4. Launch each launcher.
5. Verify the application receives the expected default arguments.
6. Verify JVM options via system properties or diagnostic logs.
7. Verify icons and console behavior on the corresponding platform.
8. Verify configuration resources referenced by launchers are packaged in the right locations.

The application image contains the launchers, runtime, and required application files. Specific directory structures depend on the operating system. Do not assume executable filenames or config file locations are identical across all platforms.

You can inspect the launcher configuration files generated by `jpackage` in the application image to verify default values were written. Afterward, still run the actual launchers because valid file contents alone do not guarantee the application parses arguments properly.

## 13. Creating an Installer After Testing Launchers

Once the application image is verified, you can create an installer for the target platform. You can ask `jpackage` to create an installer directly or use an existing application image as input.

Example creating an installer from an application image:

~~~bash
jpackage \
    --type msi \
    --name AcmeDesk \
    --app-image dist/AcmeDesk
~~~

`msi` is a Windows format. Linux and macOS have their own package formats. `jpackage` does not support cross-platform packaging: native packages must be created on the corresponding target platform.

Therefore, multi-platform release pipelines usually have separate build/package steps on Windows, Linux, and macOS. Additional launchers are created inside the application image and travel with that platform's installation package.

## 14. Managing Properties Files in the Project

Store properties files alongside packaging configuration, for example:

~~~text
project/
├── input/
│   └── acme-desk.jar
├── launchers/
│   ├── admin.properties
│   ├── diagnostics.properties
│   └── import.properties
└── packaging/
    └── package-app.sh
~~~

Benefits:

- Launcher configurations are managed under version control.
- Changes to default arguments and JVM options can be reviewed.
- Application images can be regenerated consistently.
- Each launcher has a clear, dedicated purpose.
- Differences across release environments can be inspected.

Do not place passwords, tokens, or secrets in `arguments` or `java-options`. Those values can appear in packaging configuration files, scripts, or process information. Obtain secrets from an appropriate secret management mechanism at runtime.

## 15. Common Errors and How to Fix Them

1. **Forgetting to create the properties file:** the path in `--add-launcher` must point to an actual file.
2. **Using one properties file for multiple launchers with different settings:** create a separate file per launcher to avoid confusion.
3. **Confusing `arguments` with `java-options`:** arguments go to `main(String[] args)`; java-options configure the JVM.
4. **Setting main class without main JAR:** `main-class` is only used with `main-jar`; for modular apps, use `module`.
5. **Declaring both `module` and `main-jar`:** choose one launch model per launcher.
6. **Using the wrong module name:** check the actual module name and main class in the module descriptor.
7. **Forgetting to quote arguments with spaces:** a path with spaces can be split into multiple arguments.
8. **Unintentionally overriding primary launcher settings:** only include keys that need to change in the properties file.
9. **Creating an installer before testing launchers:** create `app-image` and verify each launcher before releasing.
10. **Expecting Windows options to work across all platforms:** `win-console` is for Windows only.
11. **Using one application image across all operating systems:** native packages must be built on the target platform.
12. **Putting secrets in properties files:** do not store credentials inside launcher configurations.
13. **Assuming an admin launcher grants administrative privileges:** actual permissions must be enforced at the application and operating system layers.
14. **Skipping checks after a JDK upgrade:** verify property keys remain supported via documentation and `jpackage --help` of the packaging JDK.

## 16. Practice Exercises

1. Create a primary launcher running the application in user mode.
2. Create `admin.properties` with default arguments `--mode admin`.
3. Create `diagnostics.properties` with `--mode diagnostics` and a JVM option enabling logging.
4. Pass `--add-launcher` twice in the same `jpackage` command.
5. Run each launcher and print `args` to verify default arguments.
6. Use `java-options` to set a system property and read it via `System.getProperty`.
7. Create a modular launcher using the `module` property.
8. Create a non-modular launcher using `main-jar` and `main-class`.
9. Add a custom icon for the Admin launcher and verify it on the corresponding desktop.
10. Create a Windows launcher with a console to observe diagnostic logs.
11. Test an argument containing a path with spaces and inspect the `args` array.
12. Create an application image, test all launchers, and only then build an installer.
13. Design three launchers for a data management application: User, Import, and Diagnostics; describe the default arguments and JVM options for each.
14. Explain why a launcher name or `--mode admin` argument does not replace user authorization checks.

## Key Takeaways

`--add-launcher name=properties-file` creates an additional launcher in `jpackage`'s application image. Each launcher needs its own properties file; properties in the file can supplement or override corresponding settings from the primary launcher. `arguments` passes default arguments to the application when the launcher runs without user arguments; `java-options` passes options to the JVM. Choose `main-jar` with `main-class` for non-modular applications or `module` for modular applications. Multiple launchers can be created in a single packaging run sharing the same runtime. Create an `app-image` first to test launchers, verify arguments and JVM options, and then build installers on the target platform. Launchers only provide entry points and runtime settings; they do not replace application authentication or authorization.

**Official References:**

- [JEP 392 – Packaging Tool](https://openjdk.org/jeps/392)
- [JDK 16 – The jpackage Command](https://docs.oracle.com/en/java/javase/16/docs/specs/man/jpackage.html)
- [JDK 16 – Packaging Tool User's Guide](https://docs.oracle.com/en/java/javase/16/jpackage/)
- [JDK 16 – Support Application Requirements](https://docs.oracle.com/en/java/javase/16/jpackage/support-application-features.html)
- [Current jpackage Command Reference](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jpackage.html)
