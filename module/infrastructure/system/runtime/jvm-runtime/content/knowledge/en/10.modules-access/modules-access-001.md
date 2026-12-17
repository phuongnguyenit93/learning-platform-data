# Module Runtime and Differences from Traditional Classpath

## 1. Why Does Java Need a Module System?

For many years, Java applications organized code using packages and distributed libraries as JARs. When running a program, the JVM received a list of directories and JARs via the **classpath**. This approach is simple and widely compatible, but as applications grow, it reveals several issues:

- **Hard-to-describe dependencies:** a JAR may require many other libraries, yet that information often lives in documentation, build scripts, or is inferred at runtime.
- **Overly broad access scope:** if a JAR is on the classpath, public classes inside it can generally be used by code elsewhere, including packages intended only as internal implementation details.
- **Package and version conflicts:** multiple JARs can contain classes belonging to the same package or multiple versions of the same library. The outcome depends on classpath order and how the class loader locates classes.
- **Lack of application-level boundaries:** packages control access at the package level, while a JAR is merely a packaging unit. There was no standard declaration to specify which packages form a library's public API and which must remain hidden.
- **Dependency errors often surface late:** some issues only appear when the JVM loads a class or when a specific execution branch runs.

The Java Platform Module System (JPMS), introduced in Java 9, adds an organizational and access-control layer at the **module** level. A module groups packages, declares dependencies, and explicitly publishes which packages other modules are allowed to use. The JVM still loads and executes bytecode as before; JPMS adds mechanisms to identify modules, resolve the dependency graph, and enforce access boundaries at both compile time and runtime.

In the **Modules and Access** chapter, three concepts must be distinguished:

- **Package** organizes namespaces and supports class-level access control.
- **JAR** is a packaging format for classes and resources.
- **Module** is a unit with an identity, package boundaries, dependency declarations, and an access policy.

A module can be packaged in a JAR, but a JAR by itself is not synonymous with a named module. A JAR can be an explicit module if it contains `module-info.class`, an automatic module when placed on the module path without a descriptor, or simply part of an unnamed module when placed on the classpath.

## 2. How Are Modules Identified and Executed?

A **named module** has a stable name and is declared in a `module-info.java` file. During compilation, the compiler generates `module-info.class` alongside the class bytecode. At runtime, the JVM reads the module descriptor to know which modules this module requires and which packages are exported externally.

Minimal structure:

```text
src/
└── com.acme.greetings/
    ├── module-info.java
    └── com/
        └── acme/
            └── greetings/
                └── Greeting.java
```

The `module-info.java` file resides at the root of the module's source tree, at the same level as the packages:

```java
module com.acme.greetings {
    exports com.acme.greetings;
}
```

API class:

```java
package com.acme.greetings;

public class Greeting {
    public String message() {
        return "Hello from a named module";
    }
}
```

The module name is `com.acme.greetings`; this name does not have to match the JAR filename. The package name is `com.acme.greetings`. The `exports` line allows code in other modules to access public types in that package, provided the calling module has readability permission to this module.

When launching a modular application, the JVM performs these high-level steps:

1. **Discover modules:** identify root modules and available modules on the module path or in the runtime image.
2. **Resolve dependencies:** read `requires` directives, build the set of required modules, and verify graph constraints.
3. **Create the module configuration:** determine which module can read which other module, and which packages are exported or opened.
4. **Load classes and execute:** class loaders load classes, the verifier checks bytecode, and the JVM executes as usual; JIT, GC, and other runtime components continue operating.

This is a high-level model. Class loading is still handled by class loaders; JPMS attaches module identities and access rules to the corresponding packages, classes, and class loaders.

## 3. Where Do Module Path and Classpath Differ?

Both classpath and module path help the runtime locate bytecode, but they express two different organizational models.

| Aspect | Traditional Classpath | Module Path |
|---|---|---|
| Runtime organizational unit | Classes placed in the unnamed module of the corresponding class loader | Named modules or automatic modules |
| Dependency declaration | Usually lives in build tools, manifests, or documentation | Declared using `requires` in the module descriptor |
| API publication | Primarily relies on `public`, packages, and conventions | Uses `exports` to publish packages |
| Deep reflection | Less restricted by module boundaries in the classpath model | Requires the package to be `opens` or granted corresponding open permission |
| Dependency resolution | Class loader searches classes along classpath; conflicts may depend on order | Module system resolves the module graph before the application runs |
| Duplicate packages across libraries | Can coexist on the classpath and cause unpredictable behavior | Named modules in the same module layer cannot share the same package |
| Legacy library compatibility | Natural model for legacy JARs | Can use automatic modules or place on classpath following a migration strategy |

### 3.1. Classpath: A Broad Access Space

Example of an application without a module descriptor:

```text
legacy-app/
├── app.jar
├── lib/
│   ├── commons-text.jar
│   └── json-library.jar
└── ...
```

Running the program:

```bash
java -cp "app.jar:lib/*" com.acme.app.Main
```

On Windows, the separator for classpath entries is a semicolon:

```powershell
java -cp "app.jar;lib/*" com.acme.app.Main
```

Classes on the classpath belong to the **unnamed module** of the class loader that defines them. An unnamed module has no declared name and no application-provided module descriptor. This model is convenient for legacy applications: adding a JAR to the classpath is usually enough for the JVM to find the classes.

However, the classpath does not explicitly express that library A depends on library B, or which packages of A are considered a stable API. If two JARs contain the same class name, the class loader may select the first class found in search order. If multiple JARs contain classes belonging to the same package, those classes can appear together in one package in the classpath model, making package provenance and consistency hard to control.

### 3.2. Module Path: A Declared Dependency Graph

Suppose there are two modules:

- `com.acme.greetings` provides a greeting API.
- `com.acme.app` uses that API.

Source code structure:

```text
src/
├── com.acme.greetings/
│   ├── module-info.java
│   └── com/acme/greetings/Greeting.java
└── com.acme.app/
    ├── module-info.java
    └── com/acme/app/Main.java
```

Library descriptor:

```java
module com.acme.greetings {
    exports com.acme.greetings;
}
```

Application descriptor:

```java
module com.acme.app {
    requires com.acme.greetings;
}
```

Application entry class:

```java
package com.acme.app;

import com.acme.greetings.Greeting;

public class Main {
    public static void main(String[] args) {
        System.out.println(new Greeting().message());
    }
}
```

Compile all modules into the `out` directory:

```bash
javac --module-source-path src -d out \
  -m com.acme.greetings,com.acme.app
```

On PowerShell, the command can be written on a single line:

```powershell
javac --module-source-path src -d out -m com.acme.greetings,com.acme.app
```

Run the application:

```bash
java --module-path out -m com.acme.app/com.acme.app.Main
```

The `-m module/main-class` syntax specifies the module containing the main class and the main class name. The module system reads the descriptor of `com.acme.app`, sees `requires com.acme.greetings`, and resolves the library module. If `requires` is omitted, code in the application has no declared module readability relationship, and compiling references to the library's API will fail.

## 4. Directives That Define Module Boundaries

A module descriptor does more than list libraries. It describes readability relationships, public packages, and reflection access capabilities.

### 4.1. `requires`: Declaring Dependencies

```java
module com.acme.order {
    requires com.acme.customer;
}
```

Module `com.acme.order` needs to read module `com.acme.customer`. The module system uses this relationship when building the module graph.

Two common variants:

- `requires transitive module.name;` indicates that this dependency is part of the API that the current module exposes onward to modules that depend on it. Modules that read the current module can also read the transitively declared module.
- `requires static module.name;` declares a dependency required at compile time that may not need to be present in the runtime configuration. If actual code needs that class at runtime, the missing module can still cause an error.

Do not add `requires` merely because a JAR is present in the library directory. Declare only the relationships the module genuinely needs, directly or via an API contract.

### 4.2. `exports`: Publishing Package-Level APIs

```java
module com.acme.customer {
    exports com.acme.customer.api;
}
```

The module publishes the `com.acme.customer.api` package. Public types in this package can be used by modules that read it. Unexported packages remain hidden from other named modules, even if they contain public classes.

Exports can be restricted to a target module:

```java
module com.acme.customer {
    exports com.acme.customer.spi to com.acme.order;
}
```

This is a **qualified export**. It is useful when publishing an SPI to specific integration modules.

### 4.3. `opens`: Allowing Deep Reflection

Frameworks such as dependency injection, serializers, or ORMs sometimes need to access non-public constructors, fields, or methods. `exports` does not automatically grant deep reflection permission to private members.

A package can be opened at runtime:

```java
module com.acme.customer {
    exports com.acme.customer.api;
    opens com.acme.customer.entity;
}
```

`opens` allows deep reflection into the opened package. The target modules receiving permission can be restricted:

```java
opens com.acme.customer.entity to com.acme.persistence;
```

An `open module` opens all packages for reflection at runtime, but it does not mean all packages are exported for direct compile-time reference by code in other modules.

### 4.4. `uses` and `provides`: The Service Mechanism

JPMS integrates with the Java Service Provider Interface (SPI). A consuming module declares the service it uses:

```java
module com.acme.app {
    requires com.acme.payment.api;
    uses com.acme.payment.api.PaymentProvider;
}
```

A module supplying an implementation declares the provider:

```java
module com.acme.payment.card {
    requires com.acme.payment.api;
    provides com.acme.payment.api.PaymentProvider
        with com.acme.payment.card.CardPaymentProvider;
}
```

The application can discover implementations using `ServiceLoader`. This approach reduces direct coupling to concrete implementation classes and fits plugin or provider architectures.

## 5. How Does the Classpath Interact with the Module System?

JPMS was designed for gradual adoption across the Java ecosystem, so the classpath did not disappear.

### 5.1. Unnamed Module

When a JAR or class directory is placed on the classpath, its classes belong to the unnamed module of the corresponding class loader. An unnamed module does not require `module-info.java`, so legacy libraries continue running in the familiar way.

An unnamed module can read other modules in an appropriate configuration, but named modules do not automatically read unnamed modules. Therefore, a modular application cannot simply declare `requires` for a JAR that is only on the classpath. If that module is needed in the module graph, place it on the module path or redesign the deployment boundary.

### 5.2. Automatic Module

A JAR without `module-info.class`, when placed on the module path, can be treated as an **automatic module**. The module name can come from the `Automatic-Module-Name` attribute in the manifest; if absent, the runtime derives the name from the JAR filename according to module naming rules.

Automatic modules help legacy libraries participate in the module graph without modifying source code yet. However, this is a transitional step:

- It automatically exports its packages.
- It can read other modules more broadly than a cleanly designed named module.
- Names derived from JAR filenames can be unstable if artifact naming changes.

For long-lived maintained libraries, provide a stable module name and move toward an explicit module descriptor when appropriate.

### 5.3. Explicit Module

A JAR containing `module-info.class` is an explicit module. The module descriptor defines the module name, dependencies, exported packages, opened packages, and related services. This form most clearly expresses the library's design intent.

A JAR with `module-info.java` can still be used on the classpath in certain compatibility scenarios; when run on the classpath, the module descriptor does not establish named module boundaries the way it does when the JAR is placed on the module path.

## 6. Important Differences at Runtime

### 6.1. Dependency Resolution Before Execution

With the classpath, the JVM often detects certain missing pieces only when the needed class is loaded. With the module path, the module system resolves the module graph and checks configuration constraints at startup. Thus, missing required modules or invalid module graphs can be caught earlier.

That does not eliminate all runtime errors: a class can still be missing due to dynamic loading, a service provider might not be found, or code might access a class absent from the actual path. The module system helps describe and verify dependency structure more clearly, rather than proving overall program behavior is correct.

### 6.2. Strong Encapsulation at the Module Level

On the classpath, packages are generally treated as broadly accessible if classes and members satisfy Java access rules. With named modules, a package must be exported for other modules to use its regular API. Deep reflection is also governed by `opens`.

This boundary allows libraries to refactor internal packages without accidentally turning every public class into an officially supported API. It also exposes early any frameworks or applications relying on JDK internal APIs or unpublished packages.

### 6.3. A Module Is Not Synonymous with a Class Loader

A module does not necessarily have its own class loader. One class loader can define classes belonging to multiple modules, and a module can be associated with a class loader according to the module layer configuration. The JVM still uses class loader delegation and loading mechanisms; the module system adds package and access checks.

When investigating errors, distinguish:

- `ClassNotFoundException`: code explicitly requests loading a class, but the class is not found via the search mechanism.
- `NoClassDefFoundError`: the JVM needs to define a class but cannot complete it, possibly due to a missing definition or a prior initialization failure.
- `ModuleNotFoundException`: a required module is not found during module resolution.
- `IllegalAccessError` or reflective access errors: may relate to access boundaries, unexported/unopened packages, or binary compatibility changes.

The error name is only an initial clue; inspect the full stack trace, launch command, and actual module configuration.

## 7. Observing the Module Runtime in Practice

### 7.1. Viewing Resolved Modules

For a modular application, add the option:

```bash
java --show-module-resolution --module-path out \
  -m com.acme.app/com.acme.app.Main
```

This option prints information about the module resolution process. It is useful when an application has many modules or transitive dependencies and you need to know which modules are included in the configuration.

### 7.2. Listing Modules in the Runtime Image

```bash
java --list-modules
```

This command displays the modules in the runtime image currently in use. You can quickly filter by name:

```bash
java --list-modules | findstr java.base
```

On Linux or macOS, use `grep` instead of `findstr`.

### 7.3. Inspecting a JAR and Its Dependencies

The `jar` tool can inspect a module descriptor:

```bash
jar --describe-module --file library.jar
```

The `jdeps` tool analyzes dependencies at the package or module level:

```bash
jdeps --summary library.jar
jdeps --print-module-deps library.jar
```

When migrating a large application to JPMS, `jdeps` helps detect which packages or modules bytecode references. The output is static analysis data; cross-check it against dynamically loaded paths, reflection, and plugin configurations.

### 7.4. Diagnosing Reflection Errors

Suppose a legacy framework needs deep access to `java.lang` or an application entity package. If the package has not been opened, the framework may encounter `InaccessibleObjectException`.

You can temporarily open a package to a target module via a JVM option:

```bash
java --add-opens com.acme.customer/com.acme.customer.entity=com.acme.persistence \
  --module-path mods -m com.acme.app/com.acme.app.Main
```

Or open a JDK module package to code on the classpath in compatibility scenarios:

```bash
java --add-opens java.base/java.lang=ALL-UNNAMED -cp "app.jar:lib/*" com.acme.Main
```

Options such as `--add-opens`, `--add-exports`, and `--add-reads` are compatibility or diagnostic tools. They should be narrowly scoped, clearly documented, and removed once libraries support JPMS. Do not use them to mask an improperly designed module boundary.

## 8. When to Use Classpath vs. Module Path

The classpath remains suitable for small applications, simple tools, legacy environments, or library ecosystems not yet ready for JPMS. It requires minimal configuration and preserves compatibility with many older tools.

The module path is especially useful when:

- A system has many internal modules and needs to express dependencies explicitly.
- A library needs to distinguish supported APIs from internal implementation packages.
- An application needs to detect dependency errors and package conflicts early.
- Frameworks need controlled integration via services or reflection.
- The development team wants to build a lean runtime image using tools like `jlink`, based on the required set of modules.

Migration should proceed incrementally. You can start by inspecting libraries with `jdeps`, establishing stable module names, creating descriptors for internal modules, and then moving suitable libraries onto the module path. Automatic modules are a useful bridge, but watch out for broad package exports and implicit dependencies.

Do not view JPMS as an execution speedup mechanism. Its primary benefits lie in structure, dependency verification, encapsulation, and access management. Actual performance still depends on bytecode, JIT, GC, I/O, algorithms, and how the application uses resources.

## 9. Common Migration Errors

| Symptom | Common Cause | Where to Check |
|---|---|---|
| `module not found` | Required module is missing from the module path or module name is incorrect | Check `--module-path`, names in descriptors, and `--show-module-resolution` output |
| `package ... is not visible` | Consuming module does not read the providing module or package is not exported | Check `requires` and `exports` |
| `module does not read` | Missing readability relationship between two modules | Review module descriptors; add `requires` only when the dependency is intentional |
| `does not export` | Package exists, but the module does not publish it to the calling module | Determine whether the package is API; avoid exporting internal packages arbitrarily |
| `InaccessibleObjectException` | Framework uses deep reflection on an unopened package | Update the framework or open the specific package to the specific module |
| `FindException` or duplicate package error | Two named modules in the same configuration have conflicting packages, or the module graph is invalid | Use `jar --describe-module`, `jdeps`, and inspect the module path |
| App runs on classpath but fails on module path | Legacy JAR relies on unexported packages, deep reflection, or classpath assumptions | Identify dependencies, automatic module names, `exports`, `opens`, and service providers |

## 10. Process for Migrating an Application from Classpath to Module Path

A practical workflow can follow these steps:

1. **Record the current configuration:** capture the launch command, classpath, JDK version, and list of JARs.
2. **Analyze dependencies:** use `jdeps` to inspect referenced packages/modules; also check classes loaded via reflection or configured class names.
3. **Define boundaries:** group packages into modules by responsibility, separating public APIs from internal packages.
4. **Create module descriptors:** declare `requires`, `exports`, `opens`, `uses`, and `provides` according to actual needs.
5. **Move libraries onto the module path:** prefer explicit modules; use automatic modules for libraries without descriptors and record their module names.
6. **Compile and test-run:** use `--module-source-path`, `--module-path`, `-m`, and `--show-module-resolution`.
7. **Handle compatibility:** add `--add-exports` or `--add-opens` only when evidenced as necessary, restrict recipient modules, and plan to remove those options.
8. **Verify actual behavior:** run integration tests, startup flows, plugin loading, serialization, dependency injection, and reflection-based features.
9. **Standardize deployment:** stabilize module names, eliminate redundant dependencies, and consider creating a minimal runtime image with `jlink`.

## 11. Conclusion

The classpath is a straightforward class lookup mechanism and still plays an important role in the Java ecosystem. JPMS adds a module model with identity, a dependency graph, and controlled access boundaries. The core difference is that the module path tells the runtime which modules a unit of code depends on and which packages it publishes, whereas the classpath mainly places JARs into the class search space.

When reading startup logs or investigating runtime errors, check the class search path, module path, module descriptors, `requires` relationships, `exports`, and `opens` packages together. This perspective helps distinguish missing-class errors from missing-module or access-permission errors, while laying a foundation for more structured Java runtime management.
