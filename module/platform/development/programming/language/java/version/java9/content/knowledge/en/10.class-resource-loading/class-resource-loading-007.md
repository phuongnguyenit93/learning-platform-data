# Resources in the Runtime Image and the jrt URI

## 1. The Runtime Image in JPMS

Since Java 9, the JDK uses a modular runtime image. Platform modules and their accompanying resources are organized inside the image rather than laid out under the single runtime library model of older JDKs.

The runtime image contains several kinds of content:

- Classes of platform modules, such as **java.base**.
- Module-bundled resources such as configuration files, metadata, properties, and data required by the runtime.
- JDK modules included in the distribution or a custom runtime image.
- Resources and classes retained when creating a stripped-down runtime image with **jlink**.

In modern JDKs, you should not look for platform classes by searching for an **rt.jar** file. The runtime image structure is accessed using tools and mechanisms designed for the module model.

Java provides a filesystem provider with the **jrt:** URI scheme to inspect the contents of the runtime image currently used by the JVM. The root URI of this filesystem is:

~~~text
jrt:/
~~~

The **jrt** filesystem provides a structured view of modules and resources in the runtime image. It is useful for developer tools, JDK inspection, environment diagnostics, and tasks that need to determine which resources are present in the runtime.

## 2. Path Structure in the jrt Filesystem

In the jrt filesystem, module contents are organized under the **/modules** directory. Each module has its own directory:

~~~text
/modules/<module-name>/<resource-path>
~~~

Examples:

~~~text
/modules/java.base/java/lang/Object.class
/modules/java.base/java/lang/String.class
~~~

The first path points to the bytecode of **java.lang.Object** in the **java.base** module. The second path points to the bytecode of **java.lang.String**.

A jrt path has three parts to recognize:

1. **jrt:/** is the root URI identifying the filesystem provider.
2. **modules/** is the directory containing content organized by module.
3. The remaining part is the module name and the relative path of the resource inside that module.

The module name is the JPMS name, such as **java.base**, **java.logging**, or **java.sql**. This name is neither a package name nor a JAR filename.

The JRT filesystem also provides a package-based view via the **/packages** structure. When locating a specific resource, paths under **/modules** are usually more direct and clearer because they explicitly indicate the module owning the content.

## 3. How the jrt URI Differs from file and jar URIs

URI schemes represent different kinds of resources:

| URI scheme | Used for |
|---|---|
| **file:** | Files or directories on the operating system's filesystem. |
| **jar:** | Contents inside a JAR, typically formatted as jar:file:/path/library.jar!/. |
| **jrt:** | Contents in the runtime image of the currently running JDK. |

For example, **jrt:/modules/java.base/java/lang/Object.class** represents a resource in the runtime image. It is neither an ordinary file path on disk nor an entry inside a JAR.

The **jrt:/** URI does not point to an arbitrary runtime image on the machine. It represents the runtime image attached to the JDK/runtime running the current JVM. If you need to inspect a different runtime image, you can use the **jimage** tool on that image rather than assuming the current jrt filesystem will switch to another image.

It is necessary to distinguish URI from Path:

- **URI** identifies a resource by scheme and path.
- **FileSystem** provides access to resources under a scheme.
- **Path** is a path within a specific filesystem.
- **Files** performs metadata or content-reading operations on a Path.

Therefore, before calling operations such as **Files.exists** or **Files.newInputStream**, you need a Path belonging to the proper filesystem provider.

## 4. Accessing the jrt Filesystem with Java NIO

Java NIO provides APIs for working with filesystems. For jrt, obtain the existing filesystem via the root URI:

~~~java
URI jrtUri = URI.create("jrt:/");
FileSystem jrt = FileSystems.getFileSystem(jrtUri);
~~~

Then create a Path for the resource to inspect:

~~~java
Path objectClass = jrt.getPath(
    "/modules/java.base/java/lang/Object.class"
);
~~~

You can use **Files** to check existence, file type, or read content:

~~~java
boolean exists = Files.exists(objectClass);
boolean regularFile = Files.isRegularFile(objectClass);
~~~

Commonly used APIs:

| API | Purpose |
|---|---|
| **FileSystems.getFileSystem(URI)** | Gets the filesystem registered for a URI scheme. |
| **FileSystem.getPath(String)** | Creates a Path within that filesystem. |
| **Files.exists(Path)** | Checks whether a path exists. |
| **Files.isRegularFile(Path)** | Checks whether a path points to a regular file. |
| **Files.size(Path)** | Gets the file size in bytes. |
| **Files.newInputStream(Path)** | Opens a stream to read file contents. |
| **Files.list(Path)** | Lists direct entries in a directory. |
| **Path.toUri()** | Gets the URI corresponding to a Path. |

The filesystem returned by **FileSystems.getFileSystem** is a shared provider filesystem. Do not close this filesystem after each read. Only close filesystems created and owned by the program itself when a provider requires creating a separate instance.

## 5. Complete Example: Inspecting Object.class in the Runtime Image

The following program accesses the bytecode of **java.lang.Object** in the **java.base** module, verifies that the file exists, and reads the first four bytes of the class file.

File **JrtImageDemo.java**:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.net.URI;
import java.nio.file.FileSystem;
import java.nio.file.FileSystems;
import java.nio.file.Files;
import java.nio.file.Path;

public class JrtImageDemo {
    public static void main(String[] args) throws IOException {
        URI jrtUri = URI.create("jrt:/");
        FileSystem jrt = FileSystems.getFileSystem(jrtUri);

        Path objectClass = jrt.getPath(
            "/modules/java.base/java/lang/Object.class"
        );

        System.out.println("Path: " + objectClass);
        System.out.println(
            "Regular file: " + Files.isRegularFile(objectClass)
        );

        try (InputStream input = Files.newInputStream(objectClass)) {
            byte[] magic = input.readNBytes(4);

            if (magic.length != 4) {
                throw new IOException("Class file header is incomplete");
            }

            System.out.printf(
                "Class-file magic: %02X %02X %02X %02X%n",
                magic[0] & 0xFF,
                magic[1] & 0xFF,
                magic[2] & 0xFF,
                magic[3] & 0xFF
            );
        }
    }
}
~~~

Compile and run with JDK 17 or later:

~~~bash
javac --release 17 JrtImageDemo.java
java JrtImageDemo
~~~

Output:

~~~text
Path: /modules/java.base/java/lang/Object.class
Regular file: true
Class-file magic: CA FE BA BE
~~~

The four bytes **CA FE BA BE** are the magic number at the beginning of a Java class file. This output confirms the program read the bytecode from a resource inside the runtime image.

The example requires no custom JAR, no external libraries, and no hardcoded JDK installation path in source code. The **jrt:/** URI and filesystem provider identify the runtime image currently used by the JVM.

## 6. Listing Modules and Resources

You can list the modules present in the runtime image using the **/modules** directory. The following snippet continues using the jrt variable obtained in the filesystem access section:

~~~java
Path modules = jrt.getPath("/modules");

try (var entries = Files.list(modules)) {
    entries
        .filter(Files::isDirectory)
        .sorted()
        .forEach(System.out::println);
}
~~~

The resulting list depends on the JDK build and how the runtime image was constructed. A custom runtime image created with **jlink** may contain only the modules required by the application.

Similarly, you can list the contents of a package:

~~~java
Path javaLang = jrt.getPath("/modules/java.base/java/lang");

try (var entries = Files.list(javaLang)) {
    entries
        .filter(Files::isRegularFile)
        .sorted()
        .limit(10)
        .forEach(path -> System.out.println(path.getFileName()));
}
~~~

The snippet above lists only direct files in the package directory without recursively traversing subdirectories. The list of filenames varies across JDK versions, so do not treat a specific list as an application contract.

If you need to traverse deeper directory trees, you can use **Files.walk**. Limit the traversal depth or scope to avoid processing too many entries in a large runtime image.

## 7. Reading Resource Contents and Access Limits

The JRT filesystem supports reading resources via NIO APIs such as **Files.newInputStream**. The previous example reads a class file header without loading the entire content into memory.

When reading a resource, specify the correct module and relative path. Do not assume every module has the same package structure or the same resource files.

Key points to note:

- **The jrt filesystem is read-only.** You cannot modify, delete, or create files in the runtime image through this filesystem.
- **Not every JDK has the same set of modules.** A runtime image trimmed with jlink may lack the module or resource your program looks for.
- **Not every path exists.** Check with Files.exists or Files.isRegularFile before reading.
- **Do not read entire large files if you only need metadata.** Use Files.size or read partially via InputStream when appropriate.
- **Reading a class file does not mean the package is exported.** Reading bytecode from the runtime image does not alter JPMS readability, exports, or opens rules.
- **Do not depend on internal JDK classes.** Unexported packages are implementation details, not stable APIs for applications.

Attempting to write to the JRT filesystem will fail because the filesystem is read-only. Use supported APIs or configuration mechanisms to manage application data; do not modify the runtime image directly.

## 8. When to Use jrt vs. Module Resource APIs

The JRT filesystem is suitable for runtime image inspection tools, JDK analyzers, environment diagnostics, and tasks that need to determine the contents of a module in the current runtime.

In regular application code, if the goal is to read a resource provided by the application itself or a library, use Java's resource APIs:

~~~java
try (InputStream input =
         JrtImageDemo.class.getResourceAsStream("config.properties")) {
    if (input == null) {
        throw new IllegalStateException("Resource not found");
    }

    // Read resource content here.
}
~~~

The relative resource path in the example is resolved against the package of **JrtImageDemo**. You can use a path starting with `/` to resolve from the resource root per Class rules.

For resources belonging to another module, follow that module's APIs and encapsulation rules. **Class.getResourceAsStream**, **ClassLoader.getResourceAsStream**, and **Module.getResourceAsStream** serve application-level resource loading; the jrt filesystem serves runtime image inspection.

Do not replace application resource loading by concatenating internal paths under **/modules**. Doing so ties the application to the runtime image layout and the running modules.

## 9. Inspecting the Runtime Image with JDK Tools

Besides Java APIs, the JDK provides the **jimage** tool to inspect image files. This tool is useful when you need to view the contents of a specific runtime image, including an image other than the currently running runtime.

Example on a system with a JDK:

~~~bash
jimage list "$JAVA_HOME/lib/modules"
~~~

The command displays the modules and entries present in the runtime image at the provided path. On Windows, you can use the **%JAVA_HOME%** environment variable in Command Prompt or **$env:JAVA_HOME** in PowerShell to construct the corresponding path.

Distinguishing the two approaches:

- **jrt filesystem** lets Java programs access the current runtime image using URIs and Paths.
- **jimage** is a command-line tool for inspecting a specified image file.

When a resource does not appear through jrt, you can inspect the actual image with jimage to determine whether that module or resource was packaged.

## 10. Common Errors and Troubleshooting

| Symptom | Cause to check |
|---|---|
| FileSystemNotFoundException with jrt:/ | The current runtime or provider does not provide the corresponding filesystem. Verify you are running with an appropriate JDK/runtime and the provider is available. |
| NoSuchFileException | Wrong module name or wrong resource path; the module/resource might not have been included in a custom runtime image. |
| Files.exists returns false | The path does not exist in the running image. Check the module name, package path, and image contents. |
| Using file: to open a jrt path | jrt is not an operating system filesystem. Get the FileSystem from the jrt:/ URI and create Paths within that filesystem. |
| Cannot write to jrt | The JRT filesystem is read-only. Do not use Files.write or modify/delete operations on the runtime image. |
| Cannot find rt.jar | Modern runtime image layouts do not use rt.jar the way older JDKs did. Use the jrt filesystem or jimage to inspect. |
| Resource exists in full JDK but is missing in deployment | The runtime image may have been built with jlink, omitting unnecessary modules. Check the module set of the deployed image. |
| Can read the class file but cannot import the class | File-read capability does not grant API access. Check requires and exports under JPMS rules. |

## 11. Procedure for Checking a Resource in the Runtime Image

When verifying whether a class or resource is in the runtime image, you can follow this sequence:

1. Identify the running JVM and the runtime image it uses.
2. Identify the module owning the resource, such as **java.base**.
3. Create the root URI with **URI.create("jrt:/")**.
4. Obtain the filesystem with **FileSystems.getFileSystem**.
5. Build a Path following the structure **/modules/<module-name>/<resource-path>**.
6. Check using **Files.exists** or **Files.isRegularFile**.
7. Read metadata or content via NIO APIs if needed.
8. If the resource is absent, check the set of modules in the runtime image, especially when the image was built with jlink.

This procedure separates identifying the resource, identifying the owning module, and verifying actual contents. It also helps distinguish path errors from cases where the resource truly was not packaged.

## 12. Conclusion

The runtime image is how modern JDKs organize modules and resources needed for the Java runtime environment. The **jrt:/** URI provides the entry point to the filesystem representing the current runtime image, while the **/modules** directory lets you locate resources by module name.

Combining **FileSystems**, **Path**, and **Files**, programs can inspect or read resources in the runtime image without relying on legacy JAR layouts. Use jrt for diagnostics and runtime inspection; use Class or Module resource APIs for application resource-loading needs. Always verify module and resource presence, especially with trimmed runtime images created by jlink.
