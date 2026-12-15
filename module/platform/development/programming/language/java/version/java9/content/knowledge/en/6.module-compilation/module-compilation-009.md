# Using --patch-module in Appropriate Testing Scenarios

**--patch-module** is a Java Platform Module System (JPMS) option that lets you add classes or resources to an existing named module during compilation or program execution. In testing, this option is commonly used to inject test classes into the very module under test. As a result, tests can verify internal packages and package-private members without exposing implementation details solely for testing.

This feature was introduced with the module system in Java 9 and remains available in modern JDKs. The examples in this article use Java 17+ syntax. **--patch-module** is a tool for builds, testing, and certain controlled integration scenarios; it is not a normal mechanism for altering an application's module structure in production deployments.

## 1. The Challenge of Testing Named Modules

JPMS divides an application into named modules. A module declares its name, dependencies, and exported packages in **module-info.java**.

Example:

~~~java
module com.example.billing {
    exports com.example.billing.api;
}
~~~

The **com.example.billing.api** package is exported for other modules to use. The **com.example.billing.internal** package is not exported, so other modules cannot import types from this package as a regular API.

This encapsulation is good for production architecture, but raises a question during testing: how do you test internal rules without turning implementation packages into public APIs?

Suppose the module contains a package-private class:

~~~java
package com.example.billing.internal;

final class PricingPolicy {
    static int applyDiscount(int priceCents, int percent) {
        return priceCents - priceCents * percent / 100;
    }
}
~~~

If tests are compiled and run as part of the unnamed module on the classpath, they do not automatically become members of **com.example.billing**. They do not share package-level access and are constrained by module boundaries.

This can be solved by patching test classes into the target named module. The test classes are then loaded as part of the module under test and can access internal packages under standard Java access rules.

## 2. Syntax and How It Works

Basic syntax:

~~~text
--patch-module <module>=<path>
~~~

Where:

- **module** is the name of the named module to which classes or resources are added.
- **path** is a directory or JAR containing the classes/resources to inject into the module.
- Multiple paths can be specified; the separator depends on the operating system (**;** on Windows, **:** on Linux/macOS).

There are two common places where this option is used:

| Where Used | Purpose |
|---|---|
| **javac --patch-module** | Tells the compiler to treat the sources/classes being compiled as additions to the target module |
| **java --patch-module** | Tells the JVM to load additional classes/resources as part of the target module at runtime |

Example:

~~~bash
javac --module-path mods --patch-module com.example.billing=tests -d test-out tests/com/example/billing/internal/PricingPolicyTest.java
java --module-path mods --patch-module com.example.billing=test-out -m com.example.billing/com.example.billing.internal.PricingPolicyTest
~~~

In the compile command, the **tests** directory serves as the patch path so the compiler recognizes the tests as belonging to **com.example.billing**. In the run command, the **test-out** directory contains test bytecode and is patched into the same module.

**--patch-module** adds or replaces classes/resources according to the search order of the patch path. The patch path is searched before the original module's contents. Consequently, a class with the same name in the patch path can shadow a class of the same name inside the module. Avoid unintentional name collisions unless you intentionally test replacement implementations.

The original module descriptor still governs the module name, dependencies, **exports**, **opens**, **uses**, and **provides**. The patch path is not a place to replace **module-info.java** and does not create a new module.

## 3. Why Can Patched Tests Access Internal Packages?

When a test class is patched into **com.example.billing**, the JVM treats the test class as part of that named module. If the test and the class under test share the same package, Java's package-private access rules allow the test to invoke package-private members.

This is useful when:

- Testing internal algorithms without making implementation classes public.
- Testing classes in non-exported packages.
- Testing interactions between classes within the same module.
- Replacing a module class/resource with a controlled test implementation.
- Integrating a test framework that needs to run tests inside the target module.

**--patch-module** does not abolish all Java access rules. For instance, a class in a different package still cannot call a package-private method merely because it belongs to the same module. **private** members still obey class-level access control; if deep reflection is used, reflection and module access conditions still apply.

Also distinguish internal test access from external module access. Patching tests into the target module does not mean that package becomes exported to other modules.

## 4. Complete Example: Testing a Package-Private Class Without Exporting the Internal Package

This example creates a **com.example.app** module containing only an internal package. The **PricingPolicy** class is non-public and the **applyDiscount** method is package-private. The test is compiled and run as part of this module.

Directory structure:

~~~text
project/
  src/
    com.example.app/
      module-info.java
      com/example/app/internal/PricingPolicy.java
  tests/
    com/example/app/internal/PricingPolicyTest.java
  mods/
  test-out/
~~~

**File src/com.example.app/module-info.java:**

~~~java
module com.example.app {
}
~~~

The module exports no packages. This is intentional: the implementation is used only inside the module.

**File src/com.example.app/com/example/app/internal/PricingPolicy.java:**

~~~java
package com.example.app.internal;

final class PricingPolicy {
    static int applyDiscount(int priceCents, int percent) {
        if (priceCents < 0 || percent < 0 || percent > 100) {
            throw new IllegalArgumentException("Invalid discount input");
        }
        return priceCents - priceCents * percent / 100;
    }
}
~~~

Both the class and the method are non-public. They do not form an API for other modules.

**File tests/com/example/app/internal/PricingPolicyTest.java:**

~~~java
package com.example.app.internal;

public class PricingPolicyTest {
    public static void main(String[] args) {
        int discounted = PricingPolicy.applyDiscount(10000, 15);
        if (discounted != 8500) {
            throw new AssertionError("Expected 8500, got " + discounted);
        }
        System.out.println("Discounted price: " + discounted);
    }
}
~~~

The test resides in the same package as the class under test. When the test is patched into **com.example.app**, it can invoke the package-private **applyDiscount** method.

Compile the production module first:

~~~bash
javac --release 17 -d mods/com.example.app src/com.example.app/module-info.java src/com.example.app/com/example/app/internal/PricingPolicy.java
~~~

Compile the test and declare the patch path at compile time:

~~~bash
javac --release 17 --module-path mods --patch-module com.example.app=tests -d test-out tests/com/example/app/internal/PricingPolicyTest.java
~~~

Run the test and patch the test bytecode directory into the module:

~~~bash
java --module-path mods --patch-module com.example.app=test-out -m com.example.app/com.example.app.internal.PricingPolicyTest
~~~

Expected output:

~~~text
Discounted price: 8500
~~~

The test successfully invoked the package-private method without declaring **exports com.example.app.internal**. The internal package remains unexposed to other modules.

If **--patch-module** is omitted at either compile time or runtime, the test is no longer treated as a member of the target module. Depending on source layout and module path, the compiler or JVM may report that the package is not exported, the package does not belong to the module, or the test class cannot be found.

## 5. Using patch-module to Replace Classes/Resources in Tests

In addition to adding test classes into a module, the patch path can contain a class that replaces a same-named class inside the module. The JVM searches for classes in the patch path before the original module's contents.

A typical scenario is integration testing with a substitute implementation:

~~~text
mods/
  com.example.billing/
    com/example/billing/internal/RemoteGateway.class
test-patch/
  com/example/billing/internal/RemoteGateway.class
~~~

When running:

~~~bash
java --module-path mods --patch-module com.example.billing=test-patch -m com.example.billing/com.example.billing.api.Main
~~~

The JVM loads **RemoteGateway.class** from **test-patch** before the same-named class in the original module. Tests can use a fake gateway or test implementation to verify the rest of the module without calling external services.

Replacing classes by name must be managed carefully:

- The replacement class must be compatible with the types and signatures expected by calling code.
- The patch path must preserve the exact package and class name.
- Tests should verify both the patched scenario and execution against the original module.
- Never allow test patch paths to leak into production artifacts or launch commands.
- Do not use fake implementations to mask real integration bugs; integration tests against real dependencies are still needed in appropriate environments.

If you only need to swap a dependency in tests, dependency injection or interfaces can be a more maintainable solution. Patching a module is useful when module boundaries or legacy class structures make standard substitution impractical.

## 6. Distinguishing --patch-module from Other Module Options

JPMS options often appear together, but solve different problems.

| Option | Effect | When to Consider |
|---|---|---|
| **--patch-module** | Adds or replaces classes/resources in a module | Injecting tests into a target module or performing controlled implementation/resource replacement |
| **--add-reads** | Adds a module read edge at runtime/compile time per tool | A module needs to read another module not declared in its descriptor |
| **--add-exports** | Exports a package to a target module | Needing access to public types in an unexported package |
| **--add-opens** | Opens a package for deep reflection | A framework needs reflection access to non-public fields/constructors/methods |
| **--module-path** | Specifies where to find named modules | Configuring the module path at compile time or runtime |

Do not pick **--add-exports** or **--add-opens** merely because a test cannot access a package-private class. If the goal is to place tests inside the module itself to test internal packages, **--patch-module** expresses that intent more accurately.

Conversely, if tests run in a separate module and need to inspect a package via reflection, patching tests into the target module may not be the desired architecture. In that case, consider **opens** or **--add-opens** for the appropriate receiving module. If you need to compile against and import public APIs, use **exports** or **--add-exports**.

## 7. Limitations and Risks

**--patch-module** is a powerful tool because it alters the set of classes/resources a module sees during a run. Misuse can cause test results to diverge from the production application.

Limitations to keep in mind:

1. **Does not modify the module descriptor:** the patch path does not change **module-info.class**, the module name, dependencies, or module directives.
2. **Does not automatically grant deep reflection:** patching a class into a module does not make private members public. Reflection rules still apply.
3. **Does not replace the module path:** the patch path supplements an existing module; it does not replace resolving the target module.
4. **Can shadow original classes:** a same-named class in the patch path takes precedence. A replacement with mismatched signatures can cause linkage errors or altered behavior.
5. **Not suitable for arbitrary production configuration:** runtime patching can cause an artifact to execute differently from how it was built and make bugs hard to reproduce.
6. **Be cautious with JDK packages:** patching platform modules like **java.base** should be reserved for JDK development or specially controlled experiments. Regular applications should use supported APIs.
7. **Do not confuse module access with Java language access:** being in the same module does not mean every class can access another class's private members.
8. **Build tools must pass options to the right processes:** test runners may fork separate JVMs. Patch options must be configured for both the compiler and the test JVM as needed.

## 8. Integrating with Build and Test Frameworks

In Maven or Gradle projects, do not manually assemble shell commands for every build. Configure the test framework or plugin to:

- Compile production modules into a separate output directory.
- Compile test sources with **--patch-module** pointing to the module under test.
- Run the test JVM with **--patch-module** pointing to the test classes directory.
- Keep module path and patch path consistent between compile time and runtime.
- Enable this configuration only within test tasks/profiles.
- Inspect the final command passed by the plugin to **javac** and the JVM, especially when the test runner forks a process.

Some test frameworks or build plugins provide dedicated support for module path and patch-module handling. Exact configuration depends on the Maven/Gradle version, compiler plugin, test runner, and module layout. Consult the documentation for the exact plugin version used in your project; do not copy configuration from a different plugin version without verifying it.

If the project uses JUnit, test classes can be patched into the module and discovered by the JUnit engine according to test runner configuration. Patching a module does not launch JUnit on its own and does not replace JUnit dependencies; it only determines which module the test classes belong to when compiled and loaded.

## 9. Practical Decision Workflow

Before adding **--patch-module**, answer these questions in order:

1. Does the test need to verify public behavior or package-private details?
2. Does the internal package truly need direct testing, or is testing through the public API sufficient?
3. Should tests be members of the target named module or run as a separate module?
4. If tests need package-private access, can tests be placed in the same package and patched into the module?
5. Does the test need to replace a specific class/resource to stub a dependency?
6. Is the patch configuration scoped strictly to test tasks so it cannot leak into production launch commands?
7. Have both the original class/resource path and the patched path been tested?
8. After upgrading the JDK or build plugins, are the compile command and test JVM command still accurate?

Prefer testing via public APIs so tests remain less coupled to implementation details. Use **--patch-module** when you need to test module internals and have a clear reason to place tests inside the same module. If used regularly, document the target module, patch path, purpose, and configuration location so maintainers understand why the option exists.

## 10. Common Errors

| Symptom | Cause | Resolution |
|---|---|---|
| Compiler reports package is not exported | Tests are being compiled as an external module rather than part of the target module | Use **javac --patch-module** with the exact module name and patch path |
| Runtime cannot find the test class | Patched only at compile time or patched the wrong bytecode directory at runtime | Pass **--patch-module** to the JVM pointing to the test output |
| Test cannot call package-private method | Test is not in the same package or not patched into the right module | Verify the declared package and the module name in the option |
| Original class is still loaded | Wrong patch path directory structure, wrong module, or missing class with the right name | Check package paths, class name, and patch path |
| Runtime **NoSuchMethodError** or **LinkageError** | Replacement class is incompatible with signatures expected by the module | Align APIs/signatures or patch only the exact resource needing replacement |
| Tests pass, but production also uses the fake | Patch option leaked into production run configuration | Scope patching to test tasks/profiles and inspect the production JVM command |
| Patched, yet still cannot read private fields | Patch module does not bypass private/reflection access rules | Use appropriate APIs or open the package in a controlled manner if deep reflection is truly needed |
| Using **--patch-module** instead of **--add-opens** | Confusing adding classes to a module with granting reflection access to another module | Choose the option based on intent: patching classes/resources vs. opening a package |

## 11. Pre-Use Checklist

- [ ] The target module is a resolved named module.
- [ ] The patch path contains the exact classes/resources to add or replace.
- [ ] Test sources are compiled with **javac --patch-module** when belonging to the same module.
- [ ] Test bytecode is patched into the target module at runtime.
- [ ] Package-private tests reside in the matching package.
- [ ] Do not assume **--patch-module** opens private members or exports packages.
- [ ] Do not patch the module descriptor or rely on patching to change dependencies.
- [ ] Patching is applied only to the necessary test/build tasks.
- [ ] Tests run against both the original module and the patch path as intended.
- [ ] Build logs or command lines allow tracing the option and patch path.

## 12. References

- [Java SE 25 — javac command: --patch-module](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html)
- [Java SE 25 — java command: --patch-module](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html)
- [JEP 261 — Module System](https://openjdk.org/jeps/261)
- [Java Language Specification — Module Declarations](https://docs.oracle.com/javase/specs/jls/se17/html/jls-7.html#jls-7.7)
- [Java SE API — Module](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Module.html)