# Detecting Split Packages and Module Name Conflicts in JPMS

## Objective

When migrating a Java application to the Java Platform Module System (JPMS), libraries can bring duplicate packages or module names. An application may compile successfully yet still fail to initialize a module layer because of an invalid module structure. Another case is two JARs declaring the same module name, causing one version to be shadowed on the module path.

This guide helps you:

- Distinguish split packages from module name conflicts.
- Understand why two modules can compile separately yet cannot coexist in the same module layer.
- Detect duplicate module names, even when one JAR is an automatic module.
- Use modern JDK tools to inspect the module path and dependencies.
- Resolve conflicts at the dependency source or package boundary in a controlled manner.

## 1. Two Different Types of Conflicts

JPMS manages modules and packages as two separate naming levels. Therefore, it is necessary to distinguish:

| Issue | What Is Duplicated | Typical Consequence |
|---|---|---|
| Split package | A package name appears in multiple named modules resolved into the same module layer | The module layer cannot be validly initialized |
| Duplicate module name | Two or more entries on the module path declare the same module name | One module definition can be shadowed by an earlier definition on the module path |
| Duplicate class | The same fully qualified class name appears in multiple artifacts | Can cause compilation errors, class-loading issues, or classpath/module-path-dependent behavior |

The first two concepts are not the same:

- **Split package** concerns package names, such as **com.acme.shared**, appearing in both **com.acme.alpha** and **com.acme.beta**.
- **Duplicate module name** concerns module names, such as both JARs declaring **module com.acme.logging**.

A project can encounter both issues simultaneously. Package ownership and module identity must be checked independently.

## 2. What Is a Split Package?

A split package occurs when the same package name is contained in multiple named modules. For example:

~~~text
com.acme.alpha
└── package com.acme.shared
    └── Alpha.java

com.acme.beta
└── package com.acme.shared
    └── Beta.java
~~~

The two modules may contain different classes:

~~~java
// In module com.acme.alpha
package com.acme.shared;

public class Alpha {
    public static String name() {
        return "alpha";
    }
}
~~~

~~~java
// In module com.acme.beta
package com.acme.shared;

public class Beta {
    public static String name() {
        return "beta";
    }
}
~~~

Even though **Alpha** and **Beta** have different class names, both belong to the **com.acme.shared** package. If both modules are placed into the same module layer, that package is split across named modules and the configuration is invalid.

Split packages commonly arise when:

- Two libraries are developed independently but accidentally share a package namespace.
- A library is split into multiple JARs while those JARs still contain classes belonging to the same package.
- A dependency is forked or shaded while keeping its original package names.
- An application combines multiple versions or artifact variants of the same library.
- Migrating from the classpath to the module path exposes package boundaries that were previously unchecked by JPMS.

### Why can the classpath hide this problem?

On the classpath, multiple JARs can contribute classes belonging to the same package into the unnamed module. That arrangement can still run, provided no class conflicts or other class loader issues occur.

When moving JARs to become named modules or automatic modules on the module path, each module has its own package boundary. JPMS does not allow the same package to be split across multiple named modules within the same module layer.

Therefore, the fact that an application runs on the classpath does not prove its artifacts can be moved as-is onto the module path.

## 3. At What Stage Is a Split Package Detected?

An important point is that compilation and module resolution have different responsibilities.

Two modules sharing a package can compile successfully when compiling their sources. However, when the module resolver attempts to place both into the same module layer, the package ownership check detects the conflict.

Consequently:

- **javac** succeeding is not enough to prove the module path is valid.
- **java --validate-modules** can detect split packages before launching the application.
- When the launcher initializes the boot layer, a split package can cause startup to fail.

Error messages may vary by JDK version and how modules are supplied. Focus on the package name and modules cited in the message.

## 4. What Is a Module Name Conflict?

Every named module has an identifier name. For an explicit module, this name is declared in **module-info.java**:

~~~java
module com.acme.logging {
    exports com.acme.logging.api;
}
~~~

A modular JAR containing a compiled module descriptor carries the module name declared there. The JAR filename does not determine an explicit module's name.

For example, two files:

~~~text
libs/
├── logging-1.2.jar
└── logging-2.0.jar
~~~

may both declare:

~~~java
module com.acme.logging {
    exports com.acme.logging.api;
}
~~~

When both reside on the same module path, they create two definitions for the module name **com.acme.logging**.

The module path is not a mechanism for loading two versions of the same named module simultaneously in one module layer. When multiple definitions with the same name are found, the module finder may select the first definition encountered and report the subsequent definitions as **shadowed**.

This is a dependency conflict even though it does not necessarily cause **java --validate-modules** to return a non-zero exit code. The actual outcome can depend on the order of entries on the module path. If the first JAR is not the version the application expects, the program may run with a different API or implementation than intended.

Do not rely on module path ordering to silently pick a version. Remove the redundant definition and keep a single intentional dependency version.

## 5. Where Do Module Names Come From?

There are three common cases:

### Explicit module

The module has **module-info.java**, for example:

~~~java
module com.acme.payment {
    exports com.acme.payment.api;
}
~~~

The module name is **com.acme.payment**. The JAR filename may differ, but the module descriptor determines the name when the JAR is processed on the module path.

### Automatic module

A JAR without a module descriptor placed on the module path can become an automatic module. Its name is determined in order:

1. The manifest attribute **Automatic-Module-Name**, if present.
2. Otherwise, the name is derived from the JAR filename according to Java's automatic module naming rules.

For example, two libraries can have different filenames yet both declare **Automatic-Module-Name: com.acme.common**. When both appear on the module path, they still collide on module name.

For libraries that do not yet have a module descriptor but need to maintain a stable module name for JPMS users, **Automatic-Module-Name** is the way to declare a compatible name in the manifest. When the library transitions to an explicit module, the name in **module-info.java** should continue using that same published name.

### Unnamed module

Code running from the classpath belongs to the unnamed module of the corresponding class loader. The unnamed module does not have an explicit name to compare like named modules. Split package rules among named modules must be distinguished from multiple JARs contributing packages on the classpath.

When checking for conflicts on the module path, identify which JARs are becoming explicit or automatic modules.

## 6. How to Detect Split Packages and Duplicate Module Names

### Step 1: Inspect the module path

Identify all directories and JARs passed via **--module-path** or **-p**. On Windows, the separator between path entries is a semicolon **;**; on Linux and macOS it is a colon **:**.

Example on Windows:

~~~powershell
java --validate-modules --module-path "mods;libs"
~~~

Example on Linux/macOS:

~~~bash
java --validate-modules --module-path "mods:libs"
~~~

The **--validate-modules** command instructs the runtime to validate the modules found on the module path and then exit. This is a useful diagnostic step before running the application.

### Step 2: Read the module descriptor of each JAR

Use:

~~~bash
jar --describe-module --file libs/example.jar
~~~

This command shows the module name, contained packages, dependencies, exported packages, and main class metadata if present.

Run this on JARs suspected of having duplicate names. If two artifacts share the same module name, determine which dependency the application actually uses.

### Step 3: Check module dependencies

Use **jdeps** to inspect dependencies and check the module descriptor:

~~~bash
jdeps --module-path mods --check com.acme.app
~~~

**jdeps --check** helps verify a module's dependency relationships and suggests a dependency graph. It assists in analyzing module descriptors; when you need to detect split packages on the module path, also use **java --validate-modules**.

### Step 4: Observe the resolution process

When running the application, you can ask the launcher to display module resolution:

~~~bash
java --show-module-resolution --module-path mods -m com.acme.app/com.acme.app.Main
~~~

This information helps determine which modules were found and from which locations they were resolved. Combine with **jar --describe-module** to trace back to the artifact providing the module.

## 7. Example: Two Modules Sharing the Same Package

Create the structure:

~~~text
src/
├── com.acme.alpha/
│   ├── module-info.java
│   └── com/acme/shared/Alpha.java
└── com.acme.beta/
    ├── module-info.java
    └── com/acme/shared/Beta.java
~~~

File **src/com.acme.alpha/module-info.java**:

~~~java
module com.acme.alpha {
    exports com.acme.shared;
}
~~~

File **src/com.acme.alpha/com/acme/shared/Alpha.java**:

~~~java
package com.acme.shared;

public class Alpha {
    public static String name() {
        return "alpha";
    }
}
~~~

File **src/com.acme.beta/module-info.java**:

~~~java
module com.acme.beta {
    exports com.acme.shared;
}
~~~

File **src/com.acme.beta/com/acme/shared/Beta.java**:

~~~java
package com.acme.shared;

public class Beta {
    public static String name() {
        return "beta";
    }
}
~~~

Compile both modules:

~~~bash
javac --release 17 -d out --module-source-path src -m com.acme.alpha,com.acme.beta
~~~

On JDK 24, this compilation step succeeds. Next, validate the module path:

~~~bash
java --validate-modules --module-path out
~~~

The diagnostic output includes a line:

~~~text
contains com.acme.shared conflicts with module com.acme.alpha
~~~

and the runtime reports module path validation failure. This example demonstrates that successful compilation does not guarantee modules can coexist in the same module layer.

### Fixing the split package

If the two packages genuinely represent two independent APIs, change the namespaces so each module owns its own package:

~~~text
com.acme.alpha
└── package com.acme.alpha.api

com.acme.beta
└── package com.acme.beta.api
~~~

Update the module descriptors accordingly:

~~~java
module com.acme.alpha {
    exports com.acme.alpha.api;
}
~~~

~~~java
module com.acme.beta {
    exports com.acme.beta.api;
}
~~~

Then move the classes into the new packages and update imports/callers. When compiling and running **java --validate-modules --module-path out**, the module path no longer has a package conflict.

If the two groups of classes belong to the same API and must stay in the same package, consolidate them into a single module that owns that package. Do not create two named modules just to split the classes of one package into two parts.

## 8. Example: Two JARs Declaring the Same Module Name

Suppose there are two JARs in different locations:

~~~text
vendor-a/shared-one.jar
vendor-b/shared-two.jar
~~~

Both have module descriptors declaring:

~~~java
module com.acme.sharedmod {
    exports com.acme.sharedmod;
}
~~~

Inspect each JAR:

~~~bash
jar --describe-module --file vendor-a/shared-one.jar
jar --describe-module --file vendor-b/shared-two.jar
~~~

Then validate both together on the module path:

~~~bash
java --validate-modules --module-path "vendor-a;vendor-b"
~~~

On Unix-like systems, use a colon to separate paths. If two JARs share the same module name, the output may report that one JAR is **shadowed by** the other JAR.

Swapping the order of entries on the module path can change which artifact gets shadowed. That proves the search order affects which module definition is chosen. This is a sign that you need to fix the dependency graph rather than treating path-order behavior as a reliable version-selection mechanism.

## 9. Resolution Strategies by Root Cause

| Root Cause | Appropriate Resolution |
|---|---|
| Two modules own the same package | Redesign the namespaces or consolidate the package into a single module |
| Two versions of the same library are both on the module path | Choose one compatible version and exclude the redundant version from runtime dependencies |
| Transitive dependency pulls in a duplicate artifact | Use Gradle or Maven dependency insight/tree to find the dependency path, then exclude or align intentionally |
| Two different JARs share the same Automatic-Module-Name | Choose one artifact or ask the vendor to use a stable, unique module name |
| JAR lacks a module descriptor and its derived name collides | Prefer a library version with a module descriptor or a stable `Automatic-Module-Name` manifest entry |
| A library was forked while keeping original packages | Determine which package belongs to the common API; choose one variant or perform controlled relocation if compatibility permits |

### Caution with package relocation

Relocation (renaming package namespaces during packaging, typically via shading) can resolve package conflicts in certain cases. However, renaming a package changes the fully qualified names of classes. It can affect:

- Source code and binary consumers referencing the old package.
- Reflection, framework configurations, and class names stored in config files.
- Service provider metadata and accompanying resources.
- Serialized data or stored data containing class names.

Only relocate when you control the compatibility scope and have tested all affected code paths. For public libraries, selecting the right artifact/module variant or changing packages at the source is usually safer.

## 10. Verification Workflow in Real Projects

When an application encounters a module resolution error, follow these steps in order:

1. Record the exact module path generated by the launch command or build tool.
2. List the JARs and module directories actually present on the module path.
3. Use **jar --describe-module** to obtain the module names and packages of suspected artifacts.
4. Run **java --validate-modules --module-path ...** to detect split packages and module path issues.
5. Use **jdeps --check** to inspect module dependency descriptors.
6. Inspect the Gradle/Maven dependency tree to identify which artifact pulls the duplicate version into runtime.
7. Fix the dependency or package ownership at the source.
8. Re-run compilation, module validation, and the application on the supported baseline JDK.

Do not inspect only the main project's source code. Conflicts often originate from transitive dependencies or JARs packaged in another step of the pipeline.

## 11. Pre-Release Checklist for Modular Applications

- Every named module has a clear, unique identifier on the deployed module path.
- No two named modules share ownership of a package within a module layer.
- No stale artifact is shadowed by another version with the same module name.
- Automatic modules have stable names if used long-term.
- Transitive dependencies are verified from the actual runtime dependency graph.
- **java --validate-modules** runs cleanly on the deployed module set.
- **jar --describe-module** confirms the expected module names and packages of JARs.
- The application is test-run with the exact target module path and JDK.

## Conclusion

A split package is a package-level conflict: multiple named modules contain the same package within a module layer. A duplicate module name is a module-identity-level conflict: multiple artifacts declare the same name, causing one definition to be shadowed depending on module path order.

Use **java --validate-modules** to check the module path, **jar --describe-module** to confirm the module name/packages of each JAR, and **jdeps --check** to analyze dependencies. When conflicts are found, resolve package ownership or the dependency graph at the source. This approach keeps module layers cleanly structured and ensures modular applications run consistently on modern JDKs.