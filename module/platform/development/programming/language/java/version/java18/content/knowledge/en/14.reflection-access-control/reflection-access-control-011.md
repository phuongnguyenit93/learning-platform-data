# `--add-opens` by Exact Module and Package for Well-Defined Integration Configurations

## 1. When Does a Reflection Integration Need `--add-opens`?

When a Java application uses reflection to read private fields, invoke non-public methods, or instantiate classes via access-restricted constructors, having a `Field`, `Method`, or `Constructor` object **does not mean** having permission to use that member. The Java Platform Module System (JPMS) governs accessibility across module boundaries.

On modern JDKs, if a library or framework needs *deep reflection* into a package of another **named module**, that package must be appropriately opened. There are two main approaches:

- When **you own the source module**, declare `opens` or `opens ... to ...` in `module-info.java` if the access is part of the integration design.
- When **configuring an integration at runtime** and you cannot yet modify the source module, pass the `--add-opens` launcher option for **the exact source module, exact package, and exact target module** needing reflection.

Do not pass broad opening options into every JVM merely to avoid a random error. Opening packages widens the access surface to internal implementation details and can create fragile dependencies when upgrading the JDK or frameworks.

This lesson belongs to the **Reflection Access Control** chapter, module **JAVA_VERSION_JAVA18**, focusing on verifying API contracts and reflection behavior on the running JDK. JDK 18 changed how Core Reflection is implemented through JEP 416, yet module rules regarding reflective access remain an essential contract on modern JDKs. This lesson uses only supported syntax and mechanisms, without relying on legacy obsolete access-opening options.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish `exports`, `opens`, `--add-exports`, and `--add-opens`.
2. Read the exact structure `--add-opens=<source-module>/<package>=<target-module>`.
3. Identify the source module/package and the module calling reflection from runtime metadata.
4. Distinguish `trySetAccessible()` returning `false` from `setAccessible(true)` throwing `InaccessibleObjectException`.
5. Run a two-named-module example before and after opening a single exact package.
6. Use `ALL-UNNAMED` only when the caller resides on the classpath, not in a named module.
7. Place the option on the **JVM actually running the integration or test code**, without confusing it with the compiler or build daemon.
8. Limit risk, write tests, and plan to remove the option once libraries offer suitable public APIs.

## 2. JPMS Access Map

Imagine module `com.example.model` contains an internal class and module `com.example.inspector` needs to use reflection.

| Configuration in Class-Containing Module | Normal External Access | Deep Reflection into Package's Private Members |
| --- | --- | --- |
| Neither `exports` nor `opens` | No direct access to the class from another module's source code | No, unless an appropriate opening configuration exists |
| `exports com.example.model.api;` | Clients reading the module can use public APIs in the exported package | Does not automatically grant access to private members |
| `opens com.example.model.internal;` | Does not turn the package into a public API directly importable at compile time | Can enable deep reflection from other modules |
| `opens com.example.model.internal to com.example.inspector;` | Does not export the package to all clients | Opened only to the stated named module |
| `--add-opens=com.example.model/com.example.model.internal=com.example.inspector` | Does not alter compile-time permissions in client source | Opens that package at runtime to the inspector module |

Key points:

- **Export** publishes normal access to eligible public types and public/protected members.
- **Open** allows deep reflective access to non-public members of the package when calling code uses APIs capable of disabling access checks.
- `--add-exports` is the option for adding package export permissions; it **does not substitute for** opening a package when a framework needs private fields.
- `--add-opens` opens a package at runtime; it does not turn private fields into public in Java source and does not automatically call `setAccessible(true)`.

A package can be both `exports`ed and `opens`ed if both public APIs and deep reflection are required. Conversely, opening a package **does not mean** every class in the package can be imported from Java source in another module.

### Why Not Use `--illegal-access`?

The encapsulation-relaxation mechanism via `--illegal-access` became an obsolete option starting in JDK 17 and is not a valid solution on current JDKs. Do not use `--illegal-access=permit` or `--illegal-access=warn` as troubleshooting advice. Instead, identify the specific integration need; if no alternative API exists, open only the exact required package with `--add-opens`.

## 3. Exact Syntax of `--add-opens`

Launcher syntax:

```text
--add-opens=<source-module>/<package>=<target-module>
```

When multiple target modules are permitted:

```text
--add-opens=<source-module>/<package>=<target-module-1>,<target-module-2>
```

| Component | Meaning | Example |
| --- | --- | --- |
| `source-module` | Module **owning the class/field/method** needing reflection | `com.example.model` |
| `package` | Package declaring the class needing deep reflection, written in full | `com.example.model.internal` |
| `target-module` | Module containing the code actually calling `trySetAccessible`/`setAccessible` or using private access | `com.example.inspector` |
| `ALL-UNNAMED` | Special target representing **all unnamed modules**, typically code on the classpath | `ALL-UNNAMED` |

Example:

```bash
java \
  --add-opens=com.example.model/com.example.model.internal=com.example.inspector \
  --module-path out \
  -m com.example.inspector/com.example.inspector.Main
```

You must distinguish **module** from **package**. `com.example.model` is the module name defined in `module-info.java`; `com.example.model.internal` is the package name containing the class. They may share a prefix, yet are not interchangeable values.

On the `java` command line, you can separate the option and value with a space or join them with `=`. The joined `--add-opens=...` form is usually easier to pass through scripts, Docker, and JVM configs.

**Important placement:** This is a JVM launcher option; place it **before** `-m`, `-jar`, or the main class name. If placed after the main class or JAR name, that string normally becomes an application argument rather than a JVM configuration flag.

## 4. Compilable Example: Two Named Modules

We create a model with a public API and an unexported implementation class. The inspector module knows only the public API yet wants to inspect a private field to illustrate why opening the package is necessary.

### 4.1. Directory Structure

```text
reflection-opens-demo/
└── src/
    ├── com.example.model/
    │   ├── module-info.java
    │   └── com/example/model/
    │       ├── api/
    │       │   ├── ConfigView.java
    │       │   └── ConfigFactory.java
    │       └── internal/
    │           └── InternalConfig.java
    └── com.example.inspector/
        ├── module-info.java
        └── com/example/inspector/
            └── Main.java
```

Directory names directly under `src` match the module names so `javac --module-source-path src` can compile multiple modules.

### 4.2. Data-Owning Module

File `src/com.example.model/module-info.java`:

```java
module com.example.model {
    exports com.example.model.api;
}
```

Package `api` is exported to clients. Package `internal` is neither exported nor yet opened.

File `src/com.example.model/com/example/model/api/ConfigView.java`:

```java
package com.example.model.api;

public interface ConfigView {
    String label();
}
```

File `src/com.example.model/com/example/model/api/ConfigFactory.java`:

```java
package com.example.model.api;

import com.example.model.internal.InternalConfig;

public final class ConfigFactory {
    private ConfigFactory() {
    }

    public static ConfigView create() {
        return new InternalConfig("D-42");
    }
}
```

File `src/com.example.model/com/example/model/internal/InternalConfig.java`:

```java
package com.example.model.internal;

import com.example.model.api.ConfigView;

public final class InternalConfig implements ConfigView {
    private final String diagnosticCode;

    public InternalConfig(String diagnosticCode) {
        this.diagnosticCode = diagnosticCode;
    }

    @Override
    public String label() {
        return "ready";
    }
}
```

`diagnosticCode` is dummy data to demonstrate access control, not a real credential. In real applications, using reflection to read private state requires a clear business justification and security policy.

### 4.3. Reflection-Calling Module

File `src/com.example.inspector/module-info.java`:

```java
module com.example.inspector {
    requires com.example.model;
}
```

File `src/com.example.inspector/com/example/inspector/Main.java`:

```java
package com.example.inspector;

import com.example.model.api.ConfigFactory;
import com.example.model.api.ConfigView;
import java.lang.reflect.Field;

public final class Main {
    public static void main(String[] args) throws ReflectiveOperationException {
        ConfigView config = ConfigFactory.create();
        System.out.println("public=" + config.label());

        Class<?> type = config.getClass();
        Field field = type.getDeclaredField("diagnosticCode");

        Module owner = type.getModule();
        Module caller = Main.class.getModule();
        String pkg = type.getPackageName();

        System.out.println("owner=" + owner.getName());
        System.out.println("package=" + pkg);
        System.out.println("caller=" + caller.getName());
        System.out.println("openToCaller=" + owner.isOpen(pkg, caller));
        System.out.println("canAccessBefore=" + field.canAccess(config));

        boolean enabled = field.trySetAccessible();
        System.out.println("trySetAccessible=" + enabled);

        if (enabled) {
            System.out.println("private=" + field.get(config));
        } else {
            System.out.println("private=<blocked>");
        }
    }
}
```

Analysis:

- `ConfigFactory.create()` provides the object via the public `ConfigView` interface; the inspector does not import the internal class.
- `getDeclaredField("diagnosticCode")` retrieves metadata of the private member on the runtime class.
- `Field.canAccess(config)` asks whether the caller can use the field at that moment.
- `Field.trySetAccessible()` only returns `true` when the JVM can enable reflective access permission; if it fails because the package is unopened, it returns `false`.
- `field.get(config)` runs only after permission is obtained; casting to `InternalConfig` is unnecessary.

**Note:** `getDeclaredField` finding metadata does not mean `get` will be permitted. Member discovery and private member usage are two steps with separate rules.

### 4.4. Compiling the Modules

From the project directory, on Linux/macOS:

```bash
mkdir -p out
javac --release 18 --module-source-path src -d out \
  $(find src -name '*.java')
```

The example compile command keeps source/API at Java 18 to illustrate compatibility. Runtime package-opening rules still apply on current JDKs.

On PowerShell:

```powershell
New-Item -ItemType Directory -Force out | Out-Null
$sources = Get-ChildItem -Path src -Filter *.java -Recurse |
    ForEach-Object { $_.FullName }
javac --release 18 --module-source-path src -d out $sources
if ($LASTEXITCODE -ne 0) {
    throw "Compilation failed"
}
```

Example prerequisites: a modern JDK supporting `--release 18` and standing in the directory containing `src`. If your project sets a different minimum release, replace `18` with the actually supported release.

## 5. Running Without Opening Any Package, Then Opening Exactly One Package

### 5.1. Default Case: The Internal Package Remains Closed

On Bash or PowerShell:

```bash
java --module-path out \
  -m com.example.inspector/com.example.inspector.Main
```

Expected output (abbreviated):

```text
public=ready
owner=com.example.model
package=com.example.model.internal
caller=com.example.inspector
openToCaller=false
canAccessBefore=false
trySetAccessible=false
private=<blocked>
```

This is the **intended by-design** state: the inspector can call the public API yet has no deep reflection access into another module's `internal` package.

### 5.2. Opening the Exact Package to Named Module inspector

```bash
java --module-path out \
  --add-opens=com.example.model/com.example.model.internal=com.example.inspector \
  -m com.example.inspector/com.example.inspector.Main
```

Expected output:

```text
public=ready
owner=com.example.model
package=com.example.model.internal
caller=com.example.inspector
openToCaller=true
canAccessBefore=false
trySetAccessible=true
private=D-42
```

The option opens only `com.example.model.internal` of `com.example.model` to `com.example.inspector` for this JVM launch. It does not open all packages of the source module and does not open that package to any other module.

`canAccessBefore=false` remains true to reality: the private field has not become public on its own. When `trySetAccessible()` succeeds, the reflected `Field` is placed in a state that suppresses language access checks for corresponding usage.

To run on PowerShell, use a single line:

```powershell
java --module-path out --add-opens=com.example.model/com.example.model.internal=com.example.inspector -m com.example.inspector/com.example.inspector.Main
if ($LASTEXITCODE -ne 0) {
    throw "Run failed"
}
```

### 5.3. An Important Control Experiment

Try opening the **wrong package**:

```bash
java --module-path out \
  --add-opens=com.example.model/com.example.model.api=com.example.inspector \
  -m com.example.inspector/com.example.inspector.Main
```

Deep reflection into `InternalConfig` is still denied: the field resides in package `com.example.model.internal`, not `com.example.model.api`.

Or opening the **right package to the wrong target module** (the target module must exist and be resolved for the configuration to take effect):

```text
--add-opens=com.example.model/com.example.model.internal=com.example.some.other.module
```

Even if another module is granted opening, that does not automatically grant permission to `com.example.inspector`. This is why you must identify the exact module of the code actually calling `trySetAccessible`, rather than guessing from a framework name or application name.

## 6. Distinguishing `trySetAccessible`, `setAccessible`, and `canAccess`

Three APIs answer different questions:

| API | Question | Notable Behavior |
| --- | --- | --- |
| `field.canAccess(receiver)` | Can the current caller use the field? | Returns `boolean`; requires a valid receiver for instance fields |
| `field.trySetAccessible()` | Can access-check suppression be enabled? | Returns `true` if enabled successfully, `false` if unpermitted |
| `field.setAccessible(true)` | Requests enabling access-check suppression | Can throw `InaccessibleObjectException` when unable to enable |

`trySetAccessible` is the convenient choice for integrations with a fallback mechanism:

```java
Field field = target.getClass().getDeclaredField("diagnosticCode");
if (field.trySetAccessible()) {
    Object value = field.get(target);
    // Only read the private field if access is valid and necessary.
} else {
    // Use public API, another adapter, or report unmet configuration.
}
```

If `setAccessible(true)` is used while the package is unopened, you may receive:

```text
java.lang.reflect.InaccessibleObjectException:
Unable to make field ... accessible:
module com.example.model does not "opens com.example.model.internal"
to module com.example.inspector
```

The illustrative message above expresses the cause; exact wording may vary across JDK versions and member kinds.

**Do not use `AccessibleObject.isAccessible()` for new code.** This API is deprecated because its name is misleading: it speaks about the suppression flag, not directly whether the caller can access the member. `canAccess(receiver)` reflects current member usage status; `trySetAccessible()` attempts to elevate accessibility under the module contract.

### Note About `final`

Opening a package does not mean permission to modify every `final` field. Per the `AccessibleObject` contract, `static final` fields, `final` fields in records, and `final` fields of hidden classes belong to the group that cannot be modified via `setAccessible`; enabling accessibility on them only allows reading if supported.

For other cases, modifying private/final state via reflection remains a fragile dependency on implementation details and can be further restricted by current JDK rules. This lesson's example **only reads** a private field, and using `--add-opens` to mutate object invariants is not recommended.

## 7. When You Own the Module: Prefer Purposeful Package Opening in `module-info.java`

If you own both the library and the integration code, configuring the source module with explicit declarations can be easier to manage than runtime flags. For example:

```java
module com.example.model {
    exports com.example.model.api;
    opens com.example.model.internal to com.example.inspector;
}
```

After recompiling both modules, running as in Section 5.1 **no longer needs** `--add-opens`; `trySetAccessible()` will succeed for the inspector because the declaration permits it.

Scope comparison:

| Opening Method | Scope | When Appropriate |
| --- | --- | --- |
| `opens p;` in `module-info.java` | Opens package `p` to every module at runtime | Integration framework needing many consumer modules and risks have been assessed |
| `opens p to m;` | Opens `p` only to named module `m` | Specifically identified integration interface |
| `--add-opens=s/p=m` | Opens package `p` of module `s` to `m` in the configured JVM | Runtime integration when source module cannot yet be edited |
| `--add-opens=s/p=ALL-UNNAMED` | Opens to all unnamed modules | Framework/caller resides on classpath |

Avoid declaring `open module com.example.model { ... }` just to serve one field: the `open module` keyword opens **all packages** of the module for deep reflection. For a clear requirement in one package, `opens ... to ...` or `--add-opens` has a smaller scope.

Important distinction: `opens` in `module-info.java` describes a module contract belonging to the product; `--add-opens` is a startup JVM configuration exception. When managing a large system, document the reason, target module, and expected timeline to remove the exception.

## 8. When the Caller Resides on the Classpath: `ALL-UNNAMED`

If the library performing reflection is loaded on the **classpath**, it usually belongs to an **unnamed module**, lacking a stable name to put on the right-hand side. When you genuinely need to open a package from a source named module to classpath callers:

```bash
java \
  --module-path lib-modules \
  --add-modules=com.example.model \
  --add-opens=com.example.model/com.example.model.internal=ALL-UNNAMED \
  --class-path app.jar \
  com.example.app.Main
```

This is a **configuration pattern**: `lib-modules` must contain module `com.example.model`, `app.jar` must contain the application on the classpath, and the source module must be resolved at startup. Use `--add-modules` when the source module must be resolved in a mixed module-path/classpath setup; do not add it mechanically if the module is already resolved through the graph.

`ALL-UNNAMED` opens the package to **all unnamed modules**, not just one JAR. It is broader than targeting a specific named module. If the tool can run as a named module, consider switching to that configuration to narrow the opening scope.

### How to Confirm the Caller Is Actually Unnamed

In integration code:

```java
Module caller = IntegrationAdapter.class.getModule();
System.out.println("isNamed=" + caller.isNamed());
System.out.println("name=" + caller.getName());
```

If `isNamed=false`, then `getName()` returns `null` and the caller belongs to an unnamed module. If `isNamed=true`, use **the actual module name** on the right-hand side of `--add-opens`; using `ALL-UNNAMED` will not satisfy a named caller's request.

Do not confuse `--add-modules=ALL-MODULE-PATH` with `ALL-UNNAMED`. The two strings are different concepts: one denotes the set of resolved modules, the other denotes target unnamed modules for opening operations.

## 9. Identifying the Exact Error Source from Metadata and Stack Traces

When an error occurs, **do not guess** flags from dependency names. Retrieve metadata for the class declaring the member and the module actually invoking reflection:

```java
Class<?> declaringType = field.getDeclaringClass();
Module source = declaringType.getModule();
Module caller = IntegrationAdapter.class.getModule();
String packageName = declaringType.getPackageName();

System.out.println("sourceModule=" + source.getName());
System.out.println("sourcePackage=" + packageName);
System.out.println("callerModule=" + caller.getName());
System.out.println("callerNamed=" + caller.isNamed());
System.out.println("openToCaller=" + source.isOpen(packageName, caller));
```

This example assumes the snippet sits inside `IntegrationAdapter`, which is the exact class performing reflection; replace the class name with the actual caller class. For inherited fields, use `field.getDeclaringClass()`, not just `object.getClass()`, because a member can be declared in a superclass in another package/module.

From the `sourceModule` and `sourcePackage` results, you can construct an option restricted to the caller:

```text
--add-opens=<sourceModule>/<sourcePackage>=<callerModule>
```

If the caller is unnamed, replace the right-hand side with `ALL-UNNAMED`. If the source is an unnamed module, it already has reflective access openness; do not invent a fake module name to build `--add-opens`.

### Quick Diagnostic Workflow

1. Locate the class, field, method, or constructor being denied.
2. Confirm it is a **deep reflection** need rather than a missing public API.
3. Identify the source named module via `getDeclaringClass().getModule().getName()`.
4. Identify the source package via `getDeclaringClass().getPackageName()`.
5. Identify the module of **the code invoking reflection**, which may differ from the main application module.
6. Check `isOpen(package, callerModule)`; if false, consider an API solution or opening the exact package.
7. Place `--add-opens` on the JVM actually running the code, then restart the process.
8. Re-run tests; remove experimental flags that are no longer needed.

### Inspecting Module Descriptions on the Module Path

Example with compiled classes:

```bash
java --module-path out --describe-module com.example.model
```

The command lets you inspect the published module information. Combine it with runtime logs like `getModule()` to find the exact package and caller; module description output cannot replace checking reflective access on a specific member.

## 10. Placing Flags on the Right JVM of Test Runners and Applications

A common mistake: adding `--add-opens` where only the **compiler** or **build daemon** JVM runs, while reflection actually happens inside the **test JVM** or another application process.

### 10.1. Running Directly with `java`

```bash
java \
  --add-opens=com.example.model/com.example.model.internal=com.example.inspector \
  --module-path out \
  -m com.example.inspector/com.example.inspector.Main
```

For service deployments, provide the same option to the service start command, container entrypoint, or launcher configuration used by the application. Never place it after the main class.

### 10.2. Maven Surefire or Failsafe

If tests genuinely run in a JVM where source module `com.example.model` is loaded **as a named module**, while the code invoking reflection in the test runner is on the classpath, the Surefire/Failsafe forked JVM configuration may need:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <configuration>
        <argLine>
            --add-opens=com.example.model/com.example.model.internal=ALL-UNNAMED
        </argLine>
    </configuration>
</plugin>
```

**Important condition:** this example is only valid when the source module is actually loaded under the name `com.example.model` and the caller belongs to an unnamed module. If tests are also a named module, replace `ALL-UNNAMED` with the test/adapter module name. If the source module itself is placed on the classpath, the named-module opening flag above may be unnecessary or misconfigured.

Do not use flags merely to hide dependency resolution errors or broken test setups. When a plugin forks a separate JVM, the child process's JVM command line is where `argLine` must be configured; JVM arguments for running Maven itself do not automatically propagate to every forked JVM.

### 10.3. Gradle Test Task

With Gradle, you can configure the test task's JVM:

```kotlin
tasks.test {
    jvmArgs(
        "--add-opens=com.example.model/com.example.model.internal=ALL-UNNAMED"
    )
}
```

The named/unnamed conditions match Maven: verify the test's module-path/classpath layout before picking the target. If the caller class is in named module `com.example.inspector`, open to `com.example.inspector`.

Scope this policy to the specific task rather than attaching a global module-opening list to every test or application. Document inline which library needs deep reflection and why.

### 10.4. CI, Containers, and Multiple Processes

Each JVM is a separate process with its own configuration. A single job can involve a Gradle daemon JVM, test JVM, application JVM, migration JVM, and code-generation tool JVM. Only the process performing reflective access needs the flag. If CI runs multiple JDKs/versions, verify on each target JVM.

Avoid using global environment variables to inject `--add-opens` into **every** Java process. When launcher environment options are unavoidable, scope them per job/process and add a check so flags do not leak to unrelated programs.

## 11. Do Not Confuse `--add-opens` with Other Error Types

| Symptom | Common Cause | How to Check |
| --- | --- | --- |
| `trySetAccessible()` returns `false` for a private field in another named module | Package not yet opened to caller | Identify source module/package/caller, then consider `opens` or `--add-opens` |
| `setAccessible(true)` throws `InaccessibleObjectException` | Unable to disable access checks per module | Read the `does not "opens"` message, check scope needing opening |
| `Field.get` throws `IllegalAccessException` | Lacks permission to use the member | Check access level, `canAccess`, and `trySetAccessible` state |
| `NoSuchFieldException` or `NoSuchMethodException` | Member name or signature does not match | Check class, method signature, inherited/declared members |
| `IllegalArgumentException` on `Field.get` | Wrong receiver or incompatible argument | Check instance type; do not add `--add-opens` by default |
| Compile error importing an unexported package | Missing compile-time access, not deep reflection | Use public API; evaluate `exports` or `--add-exports` if genuinely needed |
| Added `--add-opens` yet still fails | Wrong source module, package, caller, flag placement, or executing JVM | Log metadata and check the actual process launch command |
| Warning that target module does not exist | Target module not resolved or wrong name | Check module path, module graph, and exact name |
| Error accessing internal JDK class after JDK upgrade | Strong encapsulation and dependence on unpublished APIs | Prefer supported APIs; only open specific packages for verified integrations |

Note: `--add-opens` does not fix missing dependencies, wrong class names, wrong method descriptors, business logic exceptions, or restrictions specifically designed by frameworks. It only alters part of package-opening permissions in JPMS.

## 12. Risks, Alternatives, and Operational Principles

### 12.1. Respect API Boundaries

Prefer public APIs or valid extension mechanisms over deep reflection. If a framework needs private data, consider:

- Public interfaces, accessors, or DTOs designed for integration needs.
- SPIs or service providers published by the library.
- Serialization/ORM extensions supported by the library author.
- `opens ... to <framework-module>` in modules you own, instead of global flags.

Do not force a framework to access private fields simply to avoid designing a formal API. Private members carry no strong compatibility commitment like public APIs; they can change name, type, or meaning across versions.

### 12.2. Use the Smallest Scope

A configuration decision can be recorded as:

| Question to Document | Example |
| --- | --- |
| Why is deep reflection needed? | Inspector module reads one field for integration checks |
| Source module? | `com.example.model` |
| Package needing opening? | `com.example.model.internal` |
| Caller named or unnamed? | Named module `com.example.inspector` |
| Minimal configuration? | `--add-opens=com.example.model/com.example.model.internal=com.example.inspector` |
| Removal plan? | Replace with public diagnostic API in the next release |

If the caller is a clear named module, do not substitute `ALL-UNNAMED` for convenience. Do not grab a list of `java.base` or `jdk.*` packages off the internet and apply them wholesale to every JVM.

### 12.3. Opening a Package Does Not Guarantee Mutating Private Final State

Enabling `setAccessible` only relates to reflective access rights. It does not remove language/JVM-specific restrictions on `final` members, records, or other APIs with invariants. An application reading private state still needs to consider stability; mutating private state is especially prone to broken invariants and hard-to-diagnose bugs.

### 12.4. Proper Connection to Java 18 and JEP 416

JEP 416 placed Core Reflection on top of Method Handles in Java 18. That is an implementation change, not a directive opening all packages. Integrations relying on unpublished internal reflection details can break when upgrading JDKs; the long-term solution is using supported APIs and official JPMS contracts rather than trying to fall back to a legacy implementation.

Similarly, `MethodHandles.privateLookupIn` must obey module rules and appropriate package openness. Switching reflection APIs does not automatically bypass strong encapsulation.

## 13. Verification Checklist and Exercises

Before putting `--add-opens` into staging/production:

- [ ] Proved the exact `trySetAccessible=false` or `InaccessibleObjectException` error is caused by JPMS.
- [ ] Identified the class **declaring** the accessed member.
- [ ] Recorded the exact source named module name and source package.
- [ ] Identified the module **actually calling** deep reflection; not guessed from the application name.
- [ ] Checked whether a public API or qualified `opens` is a viable alternative.
- [ ] Chose a specific target named module or `ALL-UNNAMED` matching how the caller is loaded.
- [ ] Placed the flag on the **executing JVM**, not confused with build/compile JVMs.
- [ ] Ran control comparisons without the flag and with the flag.
- [ ] Verified side effects, exceptions, and access behavior on supported JDKs.
- [ ] Documented the reason, configuration owner, and conditions under which the flag can be removed.

### Practice Exercises

1. Run the two-module example in Section 4 without adding any flags; record `openToCaller` and `trySetAccessible`.
2. Add the exact single `--add-opens` flag; observe the changed values and that the private field can be read.
3. Change the package in the flag to `com.example.model.api`; explain why `InternalConfig` is still inaccessible.
4. Remove the flag and add `opens com.example.model.internal to com.example.inspector;` to the source module; re-run.
5. Replace the target with `ALL-UNNAMED` while still running the inspector as a named module; predict the output.
6. Try calling `field.setAccessible(true)` instead of `trySetAccessible()` before opening the package and inspect the exception.
7. Place the flag **after** the main module/class name and observe the difference compared to before `-m`.
8. Add a new field, inspect `getDeclaringClass()`, and explain why the package of the member's declaring class must be used.
9. Design a public API to replace the need to read `diagnosticCode`; evaluate when the flag can be deleted.

## 14. Official References

- [The java Command — JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): syntax for `--add-opens`, `--add-exports`, module path, and module launcher.
- [Migrating from JDK 8 to Later JDK Releases — JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html): strong encapsulation and using `--add-opens` on current JDKs.
- [AccessibleObject — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/AccessibleObject.html): `trySetAccessible`, `setAccessible`, `canAccess`, package-opening cases, and `final` field limits.
- [InaccessibleObjectException — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/InaccessibleObjectException.html): exception when access checks cannot be disabled.
- [Module — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Module.html): `getName`, `isNamed`, `isOpen`, and openness rules.
- [JLS 25, Section 7.7 — Module Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html): semantics of `exports`/`opens` and qualified opens.
- [JEP 403 — Strongly Encapsulate JDK Internals](https://openjdk.org/jeps/403): foundation of strong encapsulation and why legacy relaxation solutions are not reused.
- [JEP 416 — Reimplement Core Reflection with Method Handles](https://openjdk.org/jeps/416): Core Reflection implementation change from Java 18, not an access-permission change.

**Remember:** `--add-opens` has the form `--add-opens=<module owning class>/<class package>=<module performing reflection>`. Use it only when an integration need is clearly established; for named callers open to the exact module name, while `ALL-UNNAMED` is strictly for classpath callers. Use `getDeclaringClass()`, `getModule()`, `getPackageName()`, and `trySetAccessible()` to verify before and after configuration. Prefer public APIs or qualified `opens` when you control the design, and do not open unrelated packages wholesale.
