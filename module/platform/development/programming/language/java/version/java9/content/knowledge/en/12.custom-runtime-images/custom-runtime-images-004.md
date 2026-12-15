# Limitations of Automatic Modules When Creating a Runtime Image with jlink

The Java Platform Module System (JPMS) allows JAR libraries without a module descriptor to be placed on the module path as **automatic modules**. This helps modularized applications use legacy libraries during a migration phase. However, automatic modules have an important limitation: **they cannot be included in a runtime image created by jlink**. This limitation still applies in modern JDKs.

In this lesson, "image" refers to a Java custom runtime image created with jlink, not a Docker image or container image.

## 1. Distinguishing Explicit Modules, Automatic Modules, and Unnamed Modules

An **explicit module** is a module whose descriptor is packaged in a **module-info.class** file. The descriptor explicitly declares dependencies via `requires`, publicly exposed packages via `exports`, reflection permissions via `opens`, and service contracts via `uses`/`provides`. This is the module form that jlink can analyze and link.

An **automatic module** appears when a JAR without `module-info.class` is placed on the **module path**. The module system synthesizes an implicit descriptor for that JAR:

- The module name is taken from the **Automatic-Module-Name** attribute in the manifest if present; otherwise, the name is derived from the JAR filename.
- The module automatically reads all other modules in the module configuration.
- All packages in the JAR are exported automatically.

Automatic modules allow unmodularized libraries to participate in the module graph when running an application. This implicit descriptor is not equivalent to a descriptor declared and maintained by the library author.

The **unnamed module** holds classes on the classpath. A JAR placed on the classpath belongs to the unnamed module; it does not become an automatic module simply because it lacks `module-info.class`. These two JAR placements have different semantics in JPMS.

## 2. Why Does jlink Not Link Automatic Modules?

jlink builds a runtime image from a resolved set of modules. At link time, the tool needs explicit module descriptors to determine exactly which modules are placed into the image and their dependency relationships.

Automatic modules do not meet this requirement. Therefore:

- An automatic module cannot be added directly to an image with jlink.
- If an explicit module has a `requires` pointing to an automatic module, that automatic module is part of the dependency graph to be resolved; jlink will refuse to link that graph.
- Placing the JAR on the module path or specifying the module name with `--add-modules` does not turn it into an explicit module.
- Declaring `Automatic-Module-Name` only stabilizes the derived module name. The JAR remains an automatic module if it still lacks `module-info.class`.

Distinguish between **runnability** and **linkability**. An application may run on a full JDK with an automatic module on the module path, yet still be unable to package that automatic module into a runtime image using jlink.

## 3. Example of an Automatic Module Library

Suppose the library `legacy-lib-1.0.jar` does not contain `module-info.class`, but its manifest contains:

~~~text
Manifest-Version: 1.0
Automatic-Module-Name: com.vendor.legacy
~~~

The application declares:

~~~java
module com.acme.app {
    requires com.vendor.legacy;
}
~~~

When both the application and the library are on the module path, the application can be launched on a full JDK:

~~~bash
java --module-path mods -m com.acme.app/com.acme.app.Main
~~~

The command above assumes the `mods` directory contains the application module and `legacy-lib-1.0.jar`. The module system recognizes the library as an automatic module named `com.vendor.legacy`.

If the same module path is used to create an image:

~~~bash
jlink --module-path "$JAVA_HOME/jmods:mods" --add-modules com.acme.app --output runtime-image
~~~

jlink cannot link the dependency graph because `com.vendor.legacy` is an automatic module. The exact error message may vary by JDK version, but the root cause remains that automatic modules are not supported in images.

## 4. Minimal Example Linkable by jlink

The following example uses a simple explicit module with no third-party dependencies. Commands are shown in Linux/macOS syntax.

Directory structure:

~~~text
demo/
├── src/
│   ├── module-info.java
│   └── com/
│       └── acme/
│           └── hello/
│               └── Main.java
~~~

Contents of `src/module-info.java`:

~~~java
module com.acme.hello {
}
~~~

Contents of `src/com/acme/hello/Main.java`:

~~~java
package com.acme.hello;

public class Main {
    public static void main(String[] args) {
        System.out.println("Hello from a linked runtime image.");
    }
}
~~~

Use JDK 17 or later to compile the module and create the image:

~~~bash
javac -d mods/com.acme.hello src/module-info.java src/com/acme/hello/Main.java
jlink --module-path "$JAVA_HOME/jmods:mods" --add-modules com.acme.hello --launcher hello=com.acme.hello/com.acme.hello.Main --output runtime-image
./runtime-image/bin/hello
~~~

Expected output on stdout:

~~~text
Hello from a linked runtime image.
~~~

This example succeeds because `com.acme.hello` has `module-info.class` and the dependency graph consists only of required explicit modules. On Windows, the separator for module path entries is a semicolon (`;`); on Linux and macOS, it is a colon (`:`). `JAVA_HOME` must point to the JDK used to run `javac` and `jlink`.

## 5. How to Handle Dependencies That Are Automatic Modules

### Prefer a Library Version with a Module Descriptor

Inspect the JAR with:

~~~bash
jar --describe-module --file legacy-lib-1.0.jar
~~~

If the output indicates the module is automatically derived, check whether a newer version of the library provides `module-info.class`. If so, use that version and re-verify the module name along with its `requires`/`exports` declarations.

### Add an Explicit Module Descriptor When Maintaining the Library

If the library does not yet have a modularized release, you can maintain a fork or repackaged build with an appropriate `module-info.class`. The `jdeps` tool can generate a draft descriptor:

~~~bash
jdeps --generate-module-info generated legacy-lib-1.0.jar
~~~

The output of `jdeps` is only a starting point. Manually review dependencies, package exports, `opens` for reflection, `uses`/`provides` for `ServiceLoader`, and dependencies accessed only via reflection or configuration. Static analysis cannot fully verify all runtime behavior on its own. After compiling and packaging the descriptor into the JAR, run `jar --describe-module` again to confirm the JAR is now an explicit module; then test the application and `jlink`.

### Keep the Library Outside the Runtime Image

If the library cannot be modularized yet, you can create an image containing only the required explicit JDK modules, and then distribute the application JAR and automatic libraries separately to be supplied at runtime. At launch time, place the necessary JARs on the module path or classpath according to how the application is designed.

This approach keeps the runtime image small, though the dependencies are not inside the image. The deployment system must manage the versions, locations, and availability of the external JARs. If the requirement is a self-contained image bundling both the application and its dependencies, replace or modularize the library before using jlink.

No jlink option can automatically convert an automatic module into an explicit module. Renaming the JAR, adding `Automatic-Module-Name`, or adding `--add-modules` will not resolve this limitation.

## 6. Pre-Image Verification Workflow

1. Determine whether each JAR is on the classpath or the module path. Only JARs on the module path are treated as automatic modules.
2. Inspect each library's descriptor using `jar --describe-module`.
3. Review the entire dependency graph, including transitive dependencies. An automatic module anywhere in the graph to be linked can cause jlink to fail.
4. Replace or modularize automatic dependencies if they must reside inside the image.
5. Run jlink in the build/CI pipeline, then launch the application using the `java` executable inside the newly created image to verify all required modules, resources, and services.

## Conclusion

Automatic modules are a useful compatibility mechanism for placing legacy JAR libraries onto the module path and running them alongside explicit modules. They are not a module form that can be linked into a runtime image. To create an image with jlink, every module in the dependency graph to be linked must have an explicit descriptor. If that condition cannot be met yet, keep the dependency outside the image or upgrade to a modularized version of the library.
