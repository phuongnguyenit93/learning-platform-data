# Checking Modules java.base and jdk.httpserver on a Full JDK or Custom Runtime Image

> **Chapter:** Scope and Foundations  
> **Module:** `JAVA_VERSION_JAVA18`  
> **Goal:** Understand the distinct roles of `java.base` and `jdk.httpserver`, check their presence on a full JDK and a custom runtime image, and create a minimal image with `jlink` to run Simple Web Server. The content focuses on modules and tools that continue to apply on modern JDKs.

## 1. Why Check Modules?

Since Java 9, the Java Platform Module System (JPMS) divides the platform into named modules. An application may run on a full JDK yet fail when deployed on a custom runtime image because the image only contains the linked modules.

The two modules in this lesson have very different roles:

- **`java.base`** contains foundational APIs such as `java.lang`, `java.util`, `java.io`, `java.net`, `java.nio`, `java.time`, `java.lang.reflect`, and `java.lang.invoke`. It is the base module that every other Java module depends on directly or indirectly.
- **`jdk.httpserver`** is a JDK-specific module providing the HTTP server API in `com.sun.net.httpserver`, the SPI for replacing its implementation, and the `jwebserver` tool. It is an optional module in a minimal runtime image.

For Java 18 topics, this split shows where examples run:

| Java 18 change | Related module / tool | Meaning when building a runtime image |
|---|---|---|
| JEP 400 — UTF-8 by Default | `java.base`, especially `java.nio.charset` | Base module is always present in a runtime image |
| JEP 408 — Simple Web Server | `jdk.httpserver`, `jwebserver`, `SimpleFileServer` | Must retain this module if the app needs the API or static server |
| JEP 413 — Javadoc snippets | `javadoc` tool / standard doclet in the JDK | Documentation generation usually runs from the build JDK, not a minimal runtime image's job |
| JEP 418 — Internet-Address Resolution SPI | `java.base`, `java.net.spi` | API resides in the base module |
| JEP 416 — Core reflection using MethodHandle | `java.base`, `java.lang.reflect`, and `java.lang.invoke` | API and core runtime implementation live in the base module |

**Do not conclude that all Java 18 features live in one new module.** JEP 408 added Simple Web Server to `jdk.httpserver`, which already existed since Java 9; APIs related to JEP 400, 416, and 418 belong to `java.base`. Both `java.base` and `jdk.httpserver` have module-level `Since: 9`, while individual packages and APIs inside have their own histories.

## 2. Understanding Both Modules Before Running Commands

### 2.1. `java.base`: The Mandatory Foundation

JDK API documentation defines `java.base` as the module defining the foundational APIs of Java SE. Commonly used packages include:

| Package | Role | Connection to Java 18 lessons |
|---|---|---|
| `java.lang` | Core language types, `String`, `Class`, `System`, `Runtime` | Used by every Java program |
| `java.util` | Collections, `ServiceLoader`, properties, utilities | Useful when inspecting providers or config |
| `java.io` | Streams and I/O | Reading/writing data |
| `java.net` and `java.net.spi` | Networking and related SPIs | `InetAddressResolverProvider` from JEP 418 |
| `java.nio`, `java.nio.charset`, `java.nio.file` | Buffers, charsets, filesystem | Default UTF-8 from JEP 400 |
| `java.lang.reflect` | Reflection | `Method`, `Field`, `Constructor` |
| `java.lang.invoke` | Method handles and dynamic invocation | `MethodHandle`, `MethodHandles` from JEP 416 |
| `java.time` | Dates, times, and durations | Modern date/time API |

Every module has an implicit (mandated) dependence on `java.base`; therefore ordinary applications do not need to add `requires java.base;` to `module-info.java`.

A valid Java runtime image always requires `java.base`. When building an image with `jlink`, this module is resolved as a foundational dependency. You cannot create a normal Java runtime that omits `java.base` to save space.

### 2.2. `jdk.httpserver`: A JDK-Specific Module

`jdk.httpserver` provides:

- `com.sun.net.httpserver`: high-level HTTP server API featuring types like `HttpServer`, `HttpsServer`, `HttpHandler`, and `HttpExchange`.
- `com.sun.net.httpserver.spi`: SPI allowing replacement of the HTTP server implementation.
- `SimpleFileServer`: simple static HTTP server for testing, development, and debugging.
- The `jwebserver` tool: command-line entry point to launch Simple Web Server.

The JDK 27 API specification notes this module is **JDK-specific**, has `Since: 9`, and provides the `jwebserver` tool. JEP 408 introduced Simple Web Server in Java 18; therefore distinguish **module age** from **when a feature was added**.

A JDK-specific module does not mean an unusable internal API. `jdk.httpserver` has APIs published in JDK documentation, yet applications must ensure it is present in the runtime image and declare the module dependency appropriately.

### 2.3. `java.base` Does Not Replace `jdk.httpserver`

`java.base` contains general networking APIs such as `java.net`, `java.nio.channels`, and the address-resolution SPI. Those APIs do not automatically provide `HttpServer` or `SimpleFileServer`.

For example:

- Using `InetAddress.getByName` or `InetAddressResolverProvider`: belongs to `java.base`.
- Using `com.sun.net.httpserver.HttpServer` or `SimpleFileServer`: requires `jdk.httpserver`.
- Using `jwebserver`: requires module `jdk.httpserver` and the corresponding tool/entry point.

Consequently, an image containing only `java.base` can still run many Java applications, yet cannot run code referencing `com.sun.net.httpserver` if `jdk.httpserver` is absent.

## 3. Distinguishing a Full JDK From a Custom Runtime Image

### 3.1. Full JDK

A full JDK normally contains:

- Runtime launcher `java`.
- Compiler `javac`.
- Documentation tool `javadoc`.
- Image linker tool `jlink`.
- Platform modules in the JDK's module/JMOD directory, including `java.base` and `jdk.httpserver` in typical full JDK distributions.
- The `jwebserver` tool when packaged with the module/tool by the distributor.

You can check with:

~~~shell
java --version
java --list-modules
jwebserver --version
jlink --version
~~~

On Windows, the commands above typically correspond to `.exe` executables, though typing the suffix is unnecessary.

Do not merely check the `bin` directory and conclude a module is resolved. A JDK may contain a module while that module is not in the resolved graph of a given application. `java --list-modules` lists observable modules in the runtime image; `java --describe-module` prints a module's descriptor. To inspect the graph resolved at application startup, add `--show-module-resolution`.

### 3.2. Custom Runtime Image Created by `jlink`

`jlink` links a set of modules together with their transitive dependencies into a custom runtime image. The usual goal is reducing deployment footprint, keeping only the APIs and modules the application needs.

The image normally contains a `bin/java` launcher and its own runtime layout. It is **not a full JDK** just because it can execute Java programs.

A minimal image may lack:

- `javac` to compile source code.
- `javadoc` to generate docs.
- `jlink` to build further images.
- `jwebserver` as a standalone executable.
- Optional JDK modules not requested by the application.

This is not an error. If the application only needs to run and its required modules are included, a minimal runtime image is the intended result. If a compiler or other tools are needed in build environments, use a full JDK for builds; there is no need to pack every tool into a production runtime.

### 3.3. Relationship Between Selected Modules and Dependencies

`jlink --add-modules` specifies **root modules**. `jlink` resolves and adds required transitive dependencies automatically.

For instance, when selecting `jdk.httpserver`, `java.base` is included in the image because the HTTP server module depends on the Java base platform. You do not need to list every dependency manually.

~~~text
jlink --add-modules jdk.httpserver
                 |
                 v
       Root module: jdk.httpserver
                 |
                 v
       Resolve requires dependencies
                 |
                 v
       Runtime image with jdk.httpserver
       and dependencies, including java.base
~~~

If an application has its own module declaring `requires jdk.httpserver;`, choosing the application module as root causes the resolver to include the HTTP server module and its dependencies in the image. If code uses APIs via reflection or runtime configuration without an explicit `requires` edge, you may need to add the module explicitly as a root.

## 4. Checking on a Full JDK

### 4.1. List Observable Modules

On Linux/macOS:

~~~shell
java --list-modules | grep -E '^(java.base|jdk.httpserver)@'
~~~

On PowerShell:

~~~powershell
java --list-modules |
    Select-String '^(java\.base|jdk\.httpserver)@'
~~~

On a typical full JDK, output looks like:

~~~text
java.base@27
jdk.httpserver@27
~~~

The version number varies by installed JDK. Run the following to inspect the full list if needed:

~~~shell
java --list-modules
~~~

**How to interpret:**

- `java.base` present: runtime has the base module.
- `jdk.httpserver` present: the HTTP server module is in the current runtime's observable modules.
- `jdk.httpserver` missing: you may be running a custom runtime image or trimmed distribution; check the JDK home and full module list.

### 4.2. Describe Each Module

~~~shell
java --describe-module java.base
java --describe-module jdk.httpserver
~~~

The first command displays the base module, exported packages, and related services. The second displays the `com.sun.net.httpserver` package, SPI, and JDK HTTP server module metadata.

On Windows, to target a specific JDK:

~~~powershell
& (Join-Path $env:JAVA_HOME 'bin/java.exe') --describe-module java.base
& (Join-Path $env:JAVA_HOME 'bin/java.exe') --describe-module jdk.httpserver
~~~

On Linux/macOS:

~~~shell
"$JAVA_HOME/bin/java" --describe-module java.base
"$JAVA_HOME/bin/java" --describe-module jdk.httpserver
~~~

`--describe-module` inspects the module descriptor from the perspective of the invoked runtime; it does not prove the module is resolved into an application's module graph. If `PATH` picks the wrong executable, the output will not describe the JDK you intended to inspect.

To see the module graph of a modular application at startup:

~~~shell
java --show-module-resolution -m com.example.preview/com.example.preview.Main
~~~

Output lists resolved modules and dependency edges. Replace module/main class names with your actual application entry point.

### 4.3. Inspect Module Files in a Full JDK

A full JDK normally contains a `jmods` directory. You can inspect a module's descriptor:

~~~shell
jmod describe "$JAVA_HOME/jmods/jdk.httpserver.jmod"
jmod describe "$JAVA_HOME/jmods/java.base.jmod"
~~~

On PowerShell:

~~~powershell
jmod describe (Join-Path $env:JAVA_HOME 'jmods/jdk.httpserver.jmod')
jmod describe (Join-Path $env:JAVA_HOME 'jmods/java.base.jmod')
~~~

`jmod describe` reads metadata from a JMOD file. It helps check whether a module exists in the JDK used to build images; it does not prove a module was resolved into a running runtime image. To inspect an image, run `bin/java --list-modules` from that image itself.

A custom runtime image created by `jlink` typically does not contain a `jmods` directory like a full JDK. Do not treat the absence of JMOD files in an image as proof that modules were stripped from the runtime.

## 5. Checking `jwebserver` on a Full JDK

### 5.1. Check Command and Module

~~~shell
jwebserver --version
jwebserver --help
java --describe-module jdk.httpserver
~~~

`jwebserver` is a tool of module `jdk.httpserver`. Per the JDK 27 tool specification, it serves a static directory tree over HTTP/1.1, supporting `GET` and `HEAD`; it does not support HTTPS or HTTP/2.

By default the server binds loopback and port 8000. You can choose directory and address:

~~~shell
jwebserver -b 127.0.0.1 -p 8000 -d public
~~~

From another terminal:

~~~shell
curl -I http://127.0.0.1:8000/
~~~

Stop with `Ctrl+C`. Use a test directory containing no secrets or sensitive config files.

### 5.2. Launching via the Module Entry Point

Module documentation notes that `jdk.httpserver`'s entry point can also be launched via:

~~~shell
java -m jdk.httpserver
~~~

You can pass the same options:

~~~shell
java -m jdk.httpserver -b 127.0.0.1 -p 8000 -d public
~~~

This is especially useful in a custom runtime image: the image might lack a standalone `jwebserver` executable while containing the `java` launcher and the `jdk.httpserver` module. If a module defines a main entry point, `java -m` launches it directly.

**Do not confuse tool with API:** `jwebserver` is the quick way to serve static files; `com.sun.net.httpserver.SimpleFileServer` is the API to create and manage the server in code; `HttpServer`/`HttpsServer` are higher-level APIs for application handlers. Simple Web Server is still not a full production web server.

## 6. Building a Custom Runtime Image With Only HTTP Server and Dependencies

### 6.1. Test Image Just for Running Simple Web Server

Use `jlink` from a full JDK. In a working directory, run:

~~~shell
jlink --add-modules jdk.httpserver --output http-runtime
~~~

`jlink` places `jdk.httpserver` and its required transitive dependencies into the image. `java.base` is always resolved as the mandatory foundation.

Verify the generated image on Linux/macOS:

~~~shell
./http-runtime/bin/java --list-modules
./http-runtime/bin/java --describe-module java.base
./http-runtime/bin/java --describe-module jdk.httpserver
~~~

On Windows PowerShell:

~~~powershell
.\http-runtime\bin\java.exe --list-modules
.\http-runtime\bin\java.exe --describe-module java.base
.\http-runtime\bin\java.exe --describe-module jdk.httpserver
~~~

The output should contain both `java.base` and `jdk.httpserver`. The image may also include other dependencies pulled in by module resolution; do not expect strictly two modules. This list confirms modules are present in the image, while an application's actual graph depends on entry points and startup options.

### 6.2. Running the Server Inside the Image

If the image includes `jdk.httpserver`, try:

~~~shell
./http-runtime/bin/java -m jdk.httpserver -b 127.0.0.1 -p 8000 -d public
~~~

On Windows:

~~~powershell
.\http-runtime\bin\java.exe -m jdk.httpserver -b 127.0.0.1 -p 8000 -d public
~~~

If the server starts, open `http://127.0.0.1:8000/` or send a HEAD request. This test verifies both the module and entry point work inside the image.

The created image is for runtime execution; do not expect it to contain `javac`, `javadoc`, or `jlink`. Build images with a full JDK, then test the image via its own launcher.

### 6.3. Creating a Named Launcher (Optional)

If you want to invoke `jwebserver` by its own name inside the image, instruct `jlink` to create a launcher:

~~~shell
jlink --add-modules jdk.httpserver --launcher jwebserver=jdk.httpserver --output http-runtime
~~~

On Linux/macOS you can split across lines:

~~~shell
jlink --add-modules jdk.httpserver \
  --launcher jwebserver=jdk.httpserver \
  --output http-runtime
~~~

On PowerShell you can use the backtick line continuation; for example:

~~~powershell
jlink --add-modules jdk.httpserver `
      --launcher jwebserver=jdk.httpserver `
      --output http-runtime
~~~

The launcher created by `jlink` is named `jwebserver` and points to the module's main entry point. If a custom command name is unnecessary, `bin/java -m jdk.httpserver` suffices. Always inspect `http-runtime/bin` after linking instead of assuming all launcher files from a full JDK are copied intact.

## 7. Building an Image for a Modular Application Using `jdk.httpserver`

### 7.1. Declaring the Dependency in the Application Module

Example application module `com.example.preview` using `SimpleFileServer`:

~~~java
module com.example.preview {
    requires jdk.httpserver;
}
~~~

In the main class:

~~~java
package com.example.preview;

import com.sun.net.httpserver.SimpleFileServer;
import java.net.InetSocketAddress;
import java.nio.file.Path;

public final class Main {
    public static void main(String[] args) {
        Path root = Path.of(args.length == 0 ? "public" : args[0])
                .toAbsolutePath();

        var address = new InetSocketAddress("127.0.0.1", 8000);
        var server = SimpleFileServer.createFileServer(
                address, root, SimpleFileServer.OutputLevel.INFO);

        server.start();
    }
}
~~~

Here `requires jdk.httpserver;` is an explicit dependency. Module resolution locates `jdk.httpserver` and its dependencies. `java.base` remains implicitly required and does not need to be listed.

### 7.2. Compiling the Application Module

Assume source and output layout:

~~~text
src/
└── com.example.preview/
    ├── module-info.java
    └── com/example/preview/Main.java
mods/
~~~

Using a full JDK:

~~~shell
javac \
  -d mods/com.example.preview \
  src/com.example.preview/module-info.java \
  src/com.example.preview/com/example/preview/Main.java
~~~

`javac` uses the system modules of the running JDK to resolve `requires jdk.httpserver;`. If compilation cannot find the module, check whether the compiler belongs to a full JDK and whether that module exists in the JDK in use. On Windows PowerShell, the module path separator in the next `jlink` command differs from Linux/macOS.

### 7.3. Linking an Image Containing the Application

With the compiled module output in `mods`:

~~~shell
jlink --module-path "$JAVA_HOME/jmods:mods" \
  --add-modules com.example.preview \
  --launcher preview=com.example.preview/com.example.preview.Main \
  --output preview-image
~~~

On Windows, the separator between multiple module path elements is a semicolon:

~~~powershell
$modulePath = "$env:JAVA_HOME/jmods;mods"
jlink --module-path $modulePath --add-modules com.example.preview --launcher preview=com.example.preview/com.example.preview.Main --output preview-image
~~~

Because `com.example.preview` declares `requires jdk.httpserver;`, the HTTP server module is resolved into the image. `java.base` is also included as a mandatory dependency. You can add `jdk.httpserver` explicitly to `--add-modules` to signal it as an independent root module, though the dependency declared in the module descriptor is sufficient here.

Run the launcher:

~~~shell
./preview-image/bin/preview public
~~~

On Windows:

~~~powershell
.\preview-image\bin\preview.bat public
~~~

Then test with a browser or `curl -I`. For real applications, package assets, configure ports, and manage server lifecycle according to product requirements.

## 8. Using `jdeps` to Help Identify Required Modules

For larger applications, do not guess the module list. `jdeps` can analyze static dependencies and suggest platform modules needed by a JAR or module:

~~~shell
jdeps --print-module-deps --recursive app.jar
~~~

For modular applications or dependencies on the module path, specify the appropriate path:

~~~shell
jdeps --print-module-deps --recursive --module-path "mods:lib/*" app.jar
~~~

The output is a list of required modules according to static analysis. You can feed this list into `jlink --add-modules`, then add modules needed due to runtime config, service loading, or reflection.

**Limits of `jdeps`:** static bytecode analysis cannot always infer classes loaded by name from config, resources, reflection, JNI, or dynamically selected providers. If the application uses `ServiceLoader`, consider `jlink --bind-services` and verify needed providers exist in the image. Do not treat `jdeps` as absolute proof an image contains everything the application needs.

Safe workflow:

1. Run `jdeps` on actual artifacts and dependencies.
2. Inspect module descriptors (`module-info`) and any `uses`/`provides`.
3. Identify modules that must be added explicitly, such as `jdk.httpserver`.
4. Build the image with `jlink`.
5. Run `java --list-modules` from the image.
6. Run smoke/integration tests on that image itself.
7. When dependencies or JDK patches change, rebuild the image and re-run tests.

## 9. Understanding Service Binding and Module Resolution Properly

### 9.1. Module Dependencies and Service Providers Are Different Things

`requires` expresses a module depending on another module in the graph. `uses`/`provides` describes service relationships via `ServiceLoader`.

- `requires jdk.httpserver` states the application needs the HTTP server module.
- `uses com.sun.net.httpserver.spi.HttpServerProvider` states a module consumes a service provider.
- `provides ... with ...` declares a module supplies an implementation.
- `jlink --bind-services` asks the linker to include matching providers and their dependencies in the image.

Not every application needs `--bind-services`. If using only the default implementation already built into `jdk.httpserver`, check the module graph and test first. If the application depends on external providers, identify the provider module and use service binding or add the module explicitly as required.

### 9.2. Checking Available Providers

`jlink` supports:

~~~shell
jlink --suggest-providers com.sun.net.httpserver.spi.HttpServerProvider
~~~

This command shows provider modules visible on the module path. It does not install providers automatically and does not replace testing the actual runtime configuration.

When using a custom runtime image, document which service providers must be included, which modules supply them, and how the application discovers them. Avoid relying on providers that happen to be installed on a developer's machine without being packaged into the image.

## 10. Distinguishing Module Errors From Classpath, API, and Tool Errors

| Symptom | Possible problem layer | What to check |
|---|---|---|
| `Module jdk.httpserver not found` | Module missing from image or module path | `java --list-modules`, `--describe-module`, inspect JDK/JMODs |
| `package com.sun.net.httpserver is not visible` | Module not resolved or modular app did not declare dependency | Add `requires jdk.httpserver;` or proper module configuration |
| `ClassNotFoundException` | Wrong classpath/module path or dynamic class name | Check dependencies and class loaders |
| `NoClassDefFoundError` | Missing class at runtime linking/loading; module or dependency absent | Cross-check module graph and actual dependencies |
| `jwebserver: command not found` | Custom image lacks standalone executable or wrong `PATH` | Use `java -m jdk.httpserver` if the module is present |
| `java -m jdk.httpserver` reports module not found | Runtime image lacks the module | Rebuild image with `--add-modules jdk.httpserver` |
| `javac` missing from image | Runtime image does not bundle the compiler | Compile with a full JDK; do not expect a runtime image to act as a build JDK |
| Server runs yet is unreachable | Bind address, port, firewall, or wrong request | Check loopback, port, logs, and GET/HEAD |
| App runs on full JDK yet fails in image | Image missing module, resource, provider, or config | Run tests on the image, check module graph and service binding |

Distinguish `ClassNotFoundException` from `NoClassDefFoundError` in context: the first typically occurs when code explicitly loads a class by name via a class loader; the second typically occurs when the JVM needs a class during linking/initialization and cannot supply it. Do not fix either by blindly dumping every module into the image.

## 11. Operational Notes for Deploying Custom Runtime Images

### 11.1. Images Must Be Updated Alongside the JDK

`jlink` creates a runtime image at build time. When a distributor releases security patches or a new JDK update, existing images **do not update automatically**. The team is responsible for rebuilding images from the patched JDK, re-running tests, and redeploying.

This operational requirement matters more than merely shrinking image size. Record the JDK/vendor version used to link, the module list, and image checksums/artifacts in your pipeline.

### 11.2. Images Are Bound to the Target Platform

A runtime image contains launchers and native libraries matching a specific platform. Do not assume an image built on Windows can be copied as-is to Linux or macOS. Build and test images on the target OS/architecture, or use an official verified cross-targeting toolchain mechanism.

### 11.3. Do Not Strip Modules by Size Without Understanding Dependencies

Shrinking an image can be helpful, yet removing modules arbitrarily easily causes runtime-only failures. In particular:

- You cannot omit `java.base`.
- Keep `jdk.httpserver` if the app needs `com.sun.net.httpserver` or `jwebserver`.
- If using charsets outside the standard subset in `java.base`, check whether `jdk.charsets` is needed.
- If using providers, reflection, JNI, or dynamic config, verify dependencies static analysis cannot infer.
- Test the actual image, not only a full JDK.

### 11.4. Build Tools and Runtime Tools Can Differ

A sound pipeline can:

- Use a full JDK to run `javac`, `javadoc`, `jdeps`, and `jlink`.
- Build an image containing only needed modules such as `java.base`, `jdk.httpserver`, and application modules.
- Ship the runtime image with the application to target machines.
- Use a full JDK in development without installing a full JDK on runtime-only machines.

Do not use a minimal runtime image as a compilation or Javadoc-generation environment if the image lacks those tools.

## 12. Practice Exercises

### Exercise 1 — Check Both Modules on a Full JDK

Run `java --list-modules`, `java --describe-module java.base`, and `java --describe-module jdk.httpserver`. Run `jwebserver --version` to verify the tool.

**Passing criteria:** Identify `java.base` as the foundational module and `jdk.httpserver` as the JDK-specific module containing HTTP server APIs and Simple Web Server.

### Exercise 2 — Build an Image Containing Only HTTP Server

Run `jlink --add-modules jdk.httpserver --output http-runtime`. Run `http-runtime/bin/java --list-modules` and confirm both `java.base` and `jdk.httpserver` are present.

**Passing criteria:** Explain why `java.base` appears even though not explicitly listed, and why the image may lack `javac`/`javadoc`.

### Exercise 3 — Run Simple Web Server From the Runtime Image

Run `http-runtime/bin/java -m jdk.httpserver -b 127.0.0.1 -p 8000 -d public`, then send `curl -I`.

**Passing criteria:** The server runs via the module entry point even without a standalone `jwebserver` executable.

### Exercise 4 — Build an Application Module With a Dependency

Create `module-info.java` with `requires jdk.httpserver;`, use `SimpleFileServer`, and link an image using `jlink`.

**Passing criteria:** The application runs inside the image, the server module and its dependencies are resolved, and no full JDK is required on the target machine.

### Exercise 5 — Check the Limits of `jdeps`

Run `jdeps --print-module-deps` on an artifact. Add a class loaded by name from config or a service provider to discuss why static analysis alone can fall short.

**Passing criteria:** Know to add modules manually for dynamic dependencies and test on the final image.

## 13. Official Documentation

1. [Module java.base — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/module-summary.html): scope of foundational APIs and exported packages.
2. [Module jdk.httpserver — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/module-summary.html): HTTP server APIs, SPI, `SimpleFileServer`, and `jwebserver` tool.
3. [The jlink Command — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jlink.html): creating runtime images, root modules, dependency resolution, launchers, and service binding.
4. [The java Command — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): `--list-modules`, `--describe-module`, `--add-modules`, and module launcher.
5. [The jwebserver Command — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jwebserver.html): HTTP/1.1 limits, GET/HEAD, bind address, port, and running via module.
6. [JEP 408 — Simple Web Server](https://openjdk.org/jeps/408): goals and scope of the feature added in Java 18.
7. [Creating Runtime and Application Images with jlink — dev.java](https://dev.java/learn/organizing/jlink/): selecting modules and dependencies when building images.
8. [JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400): connection between default charset and foundational APIs.
9. [JEP 418 — Internet-Address Resolution SPI](https://openjdk.org/jeps/418): resolver API in the Java platform.
10. [JEP 416 — Reimplement Core Reflection with Method Handles](https://openjdk.org/jeps/416): reflection implementation change atop core APIs.

**Required outcome:** Be able to inspect `java.base` and `jdk.httpserver` on a full JDK, build a custom runtime image retaining the HTTP server module, confirm `java.base` is included, and launch `jwebserver` via its module entry point. Clearly understand that a full JDK serves builds and tools, whereas a custom runtime image contains only the modules and components selected for the application.
