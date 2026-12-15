# Source Code, Packages, and Resources Inside a Module

In JPMS (Java Platform Module System), a module can contain multiple packages, Java classes, and accompanying resources such as configuration files, templates, or static data. A module is the unit of packaging and dependency control; a package is the unit of name organization and access scope in source code; resources are data packaged alongside the module. Understanding these three parts helps design clean public APIs, keep internal implementations encapsulated, and read resources reliably when the application runs from exploded modules or JARs.

## 1. Three Components Inside a Module

- **Java source code** consists of `.java` files declaring classes, interfaces, enums, records, and other types. Each file typically declares a package at the top.
- **Packages** group related types into a namespace. Packages help avoid name collisions, organize code, and apply package-level access control.
- **Resources** are non-Java files, such as `properties`, `json`, `xml`, HTML templates, or text data. Resources are stored by path inside the module and can be packaged into the build output or JAR.

Each named module has a module descriptor in `module-info.java`. This file declares the module name and required relationships such as `requires`, `exports`, `opens`, `uses`, or `provides`. It contains no business classes and has no `package` declaration like a regular Java file.

A module can contain multiple packages. Package names typically use a reverse-domain prefix, such as `com.example.greetings.api`, but package names and module names are two separate identifiers. Using the same prefix helps readers recognize packages belonging to the same module; JPMS does not require them to match.

## 2. Source Structure and the Location of module-info.java

With the source layout commonly used in Maven or Gradle, a module can be organized as follows:

```text
greetings/
└── src/
    └── main/
        ├── java/
        │   ├── module-info.java
        │   └── com/
        │       └── example/
        │           └── greetings/
        │               ├── api/
        │               │   ├── GreetingService.java
        │               │   └── GreetingServices.java
        │               ├── internal/
        │               │   └── DefaultGreetingService.java
        │               └── app/
        │                   └── Main.java
        └── resources/
            └── com/
                └── example/
                    └── greetings/
                        └── app/
                            └── banner.txt
```

In this layout:

- `module-info.java` sits at the root of the source root `src/main/java`, alongside the `com` package directory.
- Directory paths usually mirror package names. For example, `com/example/greetings/api/GreetingService.java` declares `package com.example.greetings.api;`.
- `api` contains types the module wants to provide to other modules.
- `internal` contains implementation details needed only within the module.
- `app` contains the entry point or orchestration part of the example.
- `src/main/resources` contains non-Java data. During a build, the build tool copies these files to the module's output while preserving relative paths.

Directory structure is a convention of build tools and project organization. What matters to JPMS is that Java files are compiled into a module with a valid descriptor and properly declared packages. Directory names do not automatically create packages; the `package` statement in source code determines a type's package name.

A named module must use named packages. Do not place module classes in the default package (unnamed package), because types in the default package do not fit a named module structure. Package names are case-sensitive; keep spelling consistent across declarations, imports, and resource paths.

## 3. Packages and Module API Boundaries

Packages and modules control two different layers of access:

1. Java access rules determine which code can use a type or member: `public`, `protected`, package-private, and `private`.
2. JPMS determines which packages of a module may be accessed from other modules via `exports` or opened for reflection via `opens`.

A `public` type does not automatically become an application-wide API. If the package containing that type is not exported by the module, other modules cannot use that type across the JPMS boundary. Conversely, code inside the same module can still use internal packages under normal Java access rules.

Example descriptor exporting only the API package:

```java
module com.example.greetings {
    exports com.example.greetings.api;
}
```

The declaration above allows other modules to read and use `public` types in `com.example.greetings.api`, provided the consuming module declares the appropriate dependency. The `com.example.greetings.internal` package is not exported, so the implementation inside it does not become part of the public API.

A consuming module can declare:

```java
module com.example.client {
    requires com.example.greetings;
}
```

Client code can then import `com.example.greetings.api.GreetingService` or `GreetingServices`. The client cannot import `com.example.greetings.internal.DefaultGreetingService` simply because the implementation class is declared `public`; the `internal` package has not been exported.

A qualified export can be used when only specific modules are allowed to use an API:

```java
module com.example.greetings {
    exports com.example.greetings.api to com.example.client;
}
```

The exported package is then restricted to the named module. Use this only when the list of consuming modules is an intentional part of the design.

Some principles for organizing packages:

- Export only packages that form the contract the module commits to support.
- Keep implementation classes, helpers, and internal details in unexported packages.
- Do not assume subpackages are automatically exported. `exports com.example.greetings.api;` does not export `com.example.greetings.api.internal`.
- Do not let multiple named modules own the same package name in the same module configuration. Split packages cause conflicts during module resolution and obscure package ownership boundaries.
- Organize packages around stable responsibilities and APIs; do not create packages just to subdivide directories formally.

## 4. Complete Example: API, Internal Implementation, and Resources

The following example creates a named module `com.example.greetings`. The module exports an API package, keeps the implementation class in an internal package, and reads a text file packaged with the module.

Required file structure:

```text
src/main/java/module-info.java
src/main/java/com/example/greetings/api/GreetingService.java
src/main/java/com/example/greetings/api/GreetingServices.java
src/main/java/com/example/greetings/internal/DefaultGreetingService.java
src/main/java/com/example/greetings/app/Main.java
src/main/resources/com/example/greetings/app/banner.txt
```

**Descriptor `module-info.java`:**

```java
module com.example.greetings {
    exports com.example.greetings.api;
}
```

**API contract `GreetingService.java`:**

```java
package com.example.greetings.api;

public interface GreetingService {
    String greet(String name);
}
```

**Public creation entry point `GreetingServices.java`:**

```java
package com.example.greetings.api;

import com.example.greetings.internal.DefaultGreetingService;

public final class GreetingServices {

    private GreetingServices() {
    }

    public static GreetingService create() {
        return new DefaultGreetingService();
    }
}
```

The factory resides in the API package and returns the interface. Consuming code only needs to know the `GreetingService` contract; it does not need to know the concrete implementation class.

**Internal implementation `DefaultGreetingService.java`:**

```java
package com.example.greetings.internal;

import com.example.greetings.api.GreetingService;

public final class DefaultGreetingService implements GreetingService {

    @Override
    public String greet(String name) {
        return "Hello, " + name + "!";
    }
}
```

The implementation class is declared `public` so it can be used from another package within the same module. The `internal` package is not exported, so other modules cannot depend directly on this class.

**Entry point and resource reading `Main.java`:**

```java
package com.example.greetings.app;

import com.example.greetings.api.GreetingService;
import com.example.greetings.api.GreetingServices;

import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;

public final class Main {

    private Main() {
    }

    public static void main(String[] args) throws IOException {
        GreetingService service = GreetingServices.create();
        System.out.println(service.greet("JPMS"));

        try (InputStream stream =
                     Main.class.getResourceAsStream("banner.txt")) {
            if (stream == null) {
                throw new IllegalStateException("Missing banner.txt");
            }

            String banner =
                    new String(stream.readAllBytes(), StandardCharsets.UTF_8);
            System.out.println(banner);
        }
    }
}
```

**Contents of `banner.txt`:**

```text
Resources are packaged with the module.
```

Because `banner.txt` lies on the same package path as `Main`, the call `Main.class.getResourceAsStream("banner.txt")` locates the file relative to the `com.example.greetings.app` package. The code is running inside the module itself, so it can read resources in that package.

You can compile and run the example using JDK 17 or later. The commands below use PowerShell and assume you are in the project directory:

```powershell
javac -d out src/main/java/module-info.java src/main/java/com/example/greetings/api/GreetingService.java src/main/java/com/example/greetings/api/GreetingServices.java src/main/java/com/example/greetings/internal/DefaultGreetingService.java src/main/java/com/example/greetings/app/Main.java
New-Item -ItemType Directory -Force out/com/example/greetings/app
Copy-Item src/main/resources/com/example/greetings/app/banner.txt out/com/example/greetings/app/banner.txt
java --module-path out -m com.example.greetings/com.example.greetings.app.Main
```

The `javac` command compiles the descriptor and classes into `out`. The compiler does not automatically copy `banner.txt`, so `Copy-Item` places the resource at the corresponding path in the module output. At runtime, `--module-path out` points to the module location and `-m` specifies the module and the class containing the `main` method.

Standard output:

```text
Hello, JPMS!
Resources are packaged with the module.
```

## 5. How Are Resources Stored and Accessed?

Resources are not classes and do not have `package` declarations. They are identified by relative path in the module output or inside a JAR. For example, the source file:

```text
src/main/resources/com/example/greetings/app/banner.txt
```

is placed in the output at:

```text
com/example/greetings/app/banner.txt
```

When packaged into a modular JAR, this path is preserved inside the JAR alongside the classes and `module-info.class`. Therefore, you should not rely on working-directory relative paths such as `new File("banner.txt")`: that approach depends on where the process is launched and can break when the application runs from a JAR.

Two common idioms with `Class`:

```java
// Relative path from the Main class's package.
Main.class.getResourceAsStream("banner.txt");

// Absolute path from the module's resource root.
Main.class.getResourceAsStream(
        "/com/example/greetings/app/banner.txt");
```

With `Class.getResourceAsStream`, a path without a leading `/` is resolved relative to the class's package; a path with a leading `/` is resolved from the resource root. Choose a clear convention and keep paths consistent with the resource layout.

When reading via an `InputStream`, you should:

- Check for a `null` result to detect a missing or inaccessible file.
- Use `try-with-resources` to close the stream.
- Specify a charset, usually `StandardCharsets.UTF_8`, when converting bytes to text.
- Do not assume the resource is a physical file that can be modified directly. When running from a JAR, the resource lives inside an archive; read it via resource APIs.

### Resource Access Across Module Boundaries

`exports` and `opens` serve different purposes:

- `exports` allows other modules to access `public` types in a package through ordinary Java code.
- `opens` allows deep reflective access at runtime to the opened package. This permission also relates to accessing non-class resources inside a package from another module.

Therefore, exporting a package does not mean opening that package for reflection or automatically making all resources inside accessible. If a framework or another module genuinely needs reflective access to a specific package, open the exact package to the exact module:

```java
module com.example.greetings {
    exports com.example.greetings.api;
    opens com.example.greetings.model to com.example.json;
}
```

The example above assumes the `com.example.greetings.model` package exists and the `com.example.json` module needs reflection access. Do not add `opens` merely because a package has `public` classes; only open when there is a specific runtime need. Opening an entire module reduces encapsulation and should be considered carefully.

## 6. Inspecting Module Contents After Building

After building or packaging, you can use JDK tools to inspect the artifact:

```powershell
jar --describe-module --file build/libs/greetings.jar
jar --list --file build/libs/greetings.jar
```

- `jar --describe-module` displays the descriptor recognized by the JDK from the artifact, including the module name and exported packages.
- `jar --list` lists the entries in the archive. You can use it to confirm that `module-info.class`, compiled classes, and expected resources are packaged.

The JAR name and path in the example depend on your project's build configuration. If your build tool produces a different output directory, substitute the actual artifact path.

## 7. Common Errors and Troubleshooting

| Symptom | Cause | Resolution |
|---|---|---|
| Another module cannot import a `public` class | The package containing the class is not `exports`ed | Export the API package in `module-info.java`, then verify the consuming module has `requires` |
| Client can access an interface but cannot use the implementation class | The implementation package is not exported | This is usually the intended result; the client uses the public interface/factory |
| Reflection is denied at runtime | The package is not opened to the module needing reflection | Use `opens package.name to consumer.module;` when truly needed |
| `getResourceAsStream` returns `null` | Wrong path, case mismatch, resource not copied, or package closed to external callers | Check entries in output/JAR, relative paths, and package `opens` permissions |
| Works in IDE but fails when running JAR | Resource is read using a filesystem path dependent on the working directory | Read via `Class.getResourceAsStream` or appropriate resource APIs |
| Compiler reports package does not exist in module | Inconsistent package declaration, source path, or descriptor | Check the `package` statement, source root location, and packages declared in the module |
| Two modules have a package conflict | The same package name is placed in multiple named modules | Choose one module to own the package and move related types to that module |

## 8. Design Checklist

Before finalizing a module, check:

- `module-info.java` is at the source root and declares the right module name.
- Every Java file declares an appropriate named package; no default package is used.
- API packages are exported intentionally; implementation packages are kept internal.
- Consuming modules declare `requires` for the modules they use.
- `opens` is used only for identified reflection or runtime resource access needs.
- Resources reside in the resources source set and are included in the artifact by the build tool.
- Resource-reading code uses module/JAR paths, checks for missing resources, and closes streams.
- The built artifact contains the descriptor, classes, and resources in the right locations.

A well-organized module has a small and stable API package, encapsulated implementation packages, and resources with clear paths read via appropriate APIs. That organization keeps inter-module contracts easy to understand and helps the application behave consistently whether run from a build directory or from a modular JAR.
