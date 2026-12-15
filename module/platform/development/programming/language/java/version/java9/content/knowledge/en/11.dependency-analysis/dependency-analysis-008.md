# Comparing Static Analysis Results with Runtime Testing

In a JPMS project, static analysis and runtime testing answer two distinct sets of questions. Static analysis tells you which dependencies bytecode and module descriptors declare or reference. Runtime testing tells you whether the JVM can resolve the module graph, discover providers, load classes, and execute the expected behavior under the deployment configuration.

Both results should be compared before release. A valid static dependency graph does not prove that every execution path works. Conversely, a passing test run does not prove that descriptors are lean, free of redundant dependencies, or free of references to JDK internal APIs.

In Java 9 and later, **jdeps** is the primary tool for analyzing bytecode and module descriptor dependencies. Java launcher flags—especially **--show-module-resolution**—along with integration tests help verify the actual graph and application behavior.

## 1. Distinguishing Static Analysis from Runtime Testing

### 1.1. Static Analysis

Static analysis inspects compiled artifacts and module information without executing business logic. For modular projects, it helps answer:

- Which packages or types do classes in a module reference?
- Which **requires** relationships does a module currently declare?
- Are any module dependencies missing within the artifacts and module path supplied to the analysis tool?
- Does a module descriptor declare unnecessary dependencies or unused qualified exports?
- Does a module reference JDK internal APIs?
- Can the module dependency list be reduced to support packaging a runtime image?

Static analysis is useful during code reviews, in CI, and when upgrading the JDK or libraries. It helps catch problems before running the application.

### 1.2. Runtime Testing

Runtime testing launches the JVM with the real deployment configuration or one closely matching it. It checks what happens when the JVM resolves modules, binds services, loads classes, and invokes code.

Runtime scenarios to pay attention to:

- Are the modules present on the module path and resolved properly?
- Are providers declared via **provides ... with ...** discovered?
- Do constructors or provider methods initialize cleanly?
- Do reflection, configuration, resources, and dynamically loaded classes work?
- Does the returned behavior match business requirements?
- Does the application work on the right JDK, module path, JVM options, and deployment environment?

A program that only runs on the classpath is not guaranteed to run properly on the module path. Run integration tests using the exact startup setup the application will use in deployment.

### 1.3. Why Must Both Be Used?

Static analysis can confirm that an application module only reads a required API module, yet it does not prove that all service providers are present. Runtime testing can confirm that a provider executes, yet it does not automatically reveal that a module descriptor declares a redundant dependency.

Read both results together to distinguish:

- Dependencies directly referenced in bytecode.
- Dependencies declared in the module descriptor.
- Providers discovered through service binding.
- Components appearing only on a runtime branch or loaded dynamically.

## 2. Using jdeps for Static Dependency Analysis

**jdeps** analyzes dependencies at the package, class, and module levels. For JPMS projects, place the modules to analyze on the module path and specify the root module.

### 2.1. Checking Module Descriptors with --check

~~~bash
jdeps --module-path mods --check com.example.app
~~~

The **--check** option analyzes the specified module's dependencies. Output may include the current module descriptor, a suggested descriptor based on detected dependencies, the dependency graph after removing implied readability edges, and unused qualified exports if any.

Compare the current descriptor with the suggested descriptor. If the tool flags an unnecessary **requires**, verify the architectural intent before removing it. A dependency might be kept intentionally to expose APIs to consumers or to express explicit module boundaries.

### 2.2. Listing Module Dependencies

~~~bash
jdeps --module-path mods --list-deps --module com.example.app
~~~

This command lists the module dependencies inferred by the tool within the analysis scope. You can use **--no-recursive** if you only want non-recursive dependencies for a specific target.

The result helps identify modules or libraries referenced by bytecode. It is not a complete list of every component that may be loaded across all runtime situations.

### 2.3. Printing Module Lists for Packaging

~~~bash
jdeps --module-path mods --print-module-deps --module com.example.app
~~~

**--print-module-deps** prints a comma-separated list of module dependencies. The result can be used as input when building a runtime image with **jlink**.

If the application uses `ServiceLoader` or plugins, inspect provider modules separately. A provider linked via service binding does not necessarily appear as a direct **requires** edge of the consuming module.

### 2.4. Finding Missing Dependencies

~~~bash
jdeps --module-path mods --missing-deps --module com.example.app
~~~

**--missing-deps** finds dependencies the tool cannot resolve within the analysis scope. When findings appear, check the module path, class path, and artifacts supplied to `jdeps`.

Do not treat warning-free output as proof that every dynamically loaded class exists. Class names constructed from strings, reflection, or plugins installed at runtime may not appear as ordinary bytecode references.

### 2.5. Checking References to JDK Internal APIs

~~~bash
jdeps --jdk-internals --module-path mods --module com.example.app
~~~

The **--jdk-internals** option helps locate references to JDK internal APIs within the analysis scope. These APIs are not public compatibility contracts. If any are reported, look for supported replacement APIs and re-test on the target JDK.

Do not treat `jdeps` results as a complete compatibility certification. It is a source of static evidence guiding investigation and dependency fixes.

## 3. Inspecting the Module Graph at JVM Startup

### 3.1. --show-module-resolution

You can instruct the launcher to display module resolution progress:

~~~bash
java --show-module-resolution --module-path mods -m com.example.app/com.example.app.Main
~~~

The output lets you observe root modules added to the runtime configuration, resolved **requires** relationships, provider modules linked through service binding, and platform modules bound into the module graph.

This output is runtime diagnostic information. It does not replace assertions or integration tests to verify business outcomes.

### 3.2. Service Binding Can Make the Runtime Graph Differ from the requires List

Suppose an application module declares:

~~~java
module com.example.app {
    requires com.example.spi;
    uses com.example.spi.Task;
}
~~~

A provider module declares:

~~~java
module com.example.provider {
    requires com.example.spi;
    provides com.example.spi.Task
        with com.example.provider.UppercaseTask;
}
~~~

The application only has **requires com.example.spi**. It does not need to declare **requires com.example.provider** to reference the implementation directly. Once the application module is resolved and declares **uses**, service binding can bring observable provider modules on the module path into the runtime configuration.

Consequently, **jdeps --list-deps** on the application module alone may list only **com.example.spi** and **java.base**, whereas **java --show-module-resolution** shows **com.example.provider** bound for the service.

This is a classic case where comparing static and runtime results prevents incorrect conclusions about the dependency graph.

## 4. Complete Example: jdeps and ServiceLoader

The example consists of three modules:

- **com.example.spi** defines the service interface.
- **com.example.app** consumes the service.
- **com.example.provider** provides the implementation.

The application only knows the **Task** interface. The implementation is discovered via `ServiceLoader`.

Directory structure:

~~~text
src/
├── com.example.spi/
│   ├── module-info.java
│   └── com/example/spi/Task.java
├── com.example.app/
│   ├── module-info.java
│   └── com/example/app/Main.java
└── com.example.provider/
    ├── module-info.java
    └── com/example/provider/UppercaseTask.java
~~~

### 4.1. Service API Module

File **src/com.example.spi/module-info.java**:

~~~java
module com.example.spi {
    exports com.example.spi;
}
~~~

File **src/com.example.spi/com/example/spi/Task.java**:

~~~java
package com.example.spi;

public interface Task {
    String execute(String input);
}
~~~

### 4.2. Application Module

File **src/com.example.app/module-info.java**:

~~~java
module com.example.app {
    requires com.example.spi;
    uses com.example.spi.Task;
}
~~~

File **src/com.example.app/com/example/app/Main.java**:

~~~java
package com.example.app;

import java.util.ServiceLoader;
import com.example.spi.Task;

public final class Main {
    public static void main(String[] args) {
        Task task = ServiceLoader.load(Task.class)
            .findFirst()
            .orElseThrow(() ->
                new IllegalStateException("No Task provider"));

        String result = task.execute("static and runtime");

        if (!"STATIC AND RUNTIME".equals(result)) {
            throw new AssertionError("Unexpected result: " + result);
        }

        System.out.println("provider-created-and-verified");
        System.out.println("result=" + result);
    }
}
~~~

**uses** declares the service the application module looks up via `ServiceLoader`. The result check in `Main` is a simple runtime assertion: the application verifies that the provider produced the expected behavior.

### 4.3. Provider Module

File **src/com.example.provider/module-info.java**:

~~~java
module com.example.provider {
    requires com.example.spi;

    provides com.example.spi.Task
        with com.example.provider.UppercaseTask;
}
~~~

File **src/com.example.provider/com/example/provider/UppercaseTask.java**:

~~~java
package com.example.provider;

import com.example.spi.Task;

public final class UppercaseTask implements Task {
    public UppercaseTask() {
        System.out.println("provider-constructor");
    }

    @Override
    public String execute(String input) {
        return input.toUpperCase(java.util.Locale.ROOT);
    }
}
~~~

The constructor logs a line to verify that the provider is actually instantiated. **Locale.ROOT** keeps uppercase conversion independent of the host machine's locale.

## 5. Compiling, Running Static Analysis, and Testing

Execute from the directory containing **src**.

### 5.1. Compiling All Three Modules

~~~bash
javac -d mods --module-source-path src -m com.example.spi,com.example.app,com.example.provider
~~~

This command checks syntax, types, and module relationships needed for compilation. Successful compilation does not verify that a provider will be found at runtime.

### 5.2. Analyzing the Application Module with jdeps

~~~bash
jdeps --module-path mods --check com.example.app
~~~

Partial output on JDK 24:

~~~text
[Module descriptor]
    requires com.example.spi;
    requires mandated java.base (@24.0.2);
[Suggested module descriptor for com.example.app]
    requires com.example.spi;
    requires mandated java.base;
[Transitive reduced graph for com.example.app]
    requires com.example.spi;
    requires mandated java.base;
~~~

Next, list dependencies:

~~~bash
jdeps --module-path mods --list-deps --module com.example.app
~~~

Output:

~~~text
   com.example.spi
   java.base
~~~

And the compact single-line list:

~~~bash
jdeps --module-path mods --print-module-deps --module com.example.app
~~~

Output:

~~~text
com.example.spi,java.base
~~~

**com.example.provider** does not appear in the application's static **requires** list. That matches the design: the application depends on the service API and finds implementations through service binding.

### 5.3. Running the Application and Viewing Module Resolution

~~~bash
java --show-module-resolution --module-path mods -m com.example.app/com.example.app.Main
~~~

In the module resolution log, pay attention to these meaningful lines:

~~~text
root com.example.app ...
com.example.app requires com.example.spi ...
com.example.app binds com.example.provider ...
com.example.provider requires com.example.spi ...
~~~

Artifact paths and other platform modules printed by the runtime vary by JDK and environment.

Program stdout:

~~~text
provider-constructor
provider-created-and-verified
result=STATIC AND RUNTIME
~~~

The output confirms the JVM found the provider, instantiated the implementation, and executed the expected behavior. The runtime graph contains the bound provider module even though the application module does not declare **requires com.example.provider**.

### 5.4. Testing the Missing Provider Scenario

To verify that tests can catch deployment mistakes, create a module path containing only **com.example.spi** and **com.example.app**, without the **com.example.provider** artifact, and re-run:

~~~bash
java --module-path mods-without-provider -m com.example.app/com.example.app.Main
~~~

The application stops at the **orElseThrow()** call with the error:

~~~text
Exception in thread "main" java.lang.IllegalStateException: No Task provider
~~~

This is a runtime failure that static analysis on the application and SPI modules alone cannot rule out. The application module can compile and `jdeps` can analyze it cleanly, yet the deployment configuration still lacks the required provider.

## 6. Comparing Static and Runtime Results

From the example above, we can build a comparison table:

| Aspect to verify | Static analysis | Runtime testing |
|---|---|---|
| App reads the service API | `jdeps` lists **com.example.spi** | JVM resolves **requires** |
| Provider appears in app's requires list | No; it is not a direct requires | Service binding can bind the provider |
| Provider artifact is available | Analyze module path/artifacts separately | `ServiceLoader` finds the provider |
| Provider constructor is valid | Does not execute constructors | Constructor runs successfully |
| Implementation behavior | Does not verify business output | Assertions verify output |
| Missing provider in deployment environment | May not be caught from app's static dependencies | Test fails with **No Task provider** |
| Module descriptor has redundant dependencies | `jdeps` can suggest a leaner descriptor | Runtime tests do not detect redundant dependencies on their own |

Do not demand that both tools print the exact same list. They observe different aspects of the system.

When results do not match expectations:

1. Determine whether a module dependency originates from **requires**, a bytecode reference, or service binding.
2. Inspect the actual module path and artifacts.
3. Read **--show-module-resolution** to identify which modules were resolved and bound.
4. Run tests with the exact launcher command and exact JDK.
5. Fix the descriptor or deployment configuration based on the verified root cause, then re-run both static analysis and tests.

## 7. Limitations to Keep in Mind

### 7.1. Static Analysis Does Not Execute Dynamic Code

The following cases may not appear as ordinary dependencies in bytecode:

- Class names constructed from strings and loaded via reflection.
- Providers or plugins installed after the build.
- A `ModuleLayer` created dynamically from a plugin directory.
- Classes loaded via custom class loaders.
- Resource names, configurations, or scripts determined at runtime.

For these cases, add runtime tests and inspect actual artifacts and configurations.

### 7.2. Runtime Testing Covers Only Executed Paths

A passing test confirms only the path exercised in the test environment. It does not prove that all providers, all configurations, or all conditional branches work.

Add tests for alternative providers, missing providers, misconfigurations, incomplete module paths, and critical business branches.

### 7.3. Do Not Confuse Service Binding with requires

**uses** and **provides** describe service relationships. They are not the same as a standard **requires** statement. Therefore, do not manually add direct **requires** to every plugin merely to make the `jdeps` list match the runtime graph, unless the application truly needs an API dependency on that module.

When creating a custom runtime image, verify that required providers are included in the image. The **--print-module-deps** list of the consuming module may not include every provider bound at runtime. You can specify providers as roots of the image or configure image creation to bind service providers, then test against the resulting image.

### 7.4. Distinguishing Resolution Errors from Execution Errors

Common errors:

- **FindException** or **ResolutionException**: artifact/module descriptor or dependency graph cannot be resolved.
- **LayerInstantiationException**: defining the layer failed.
- **ServiceConfigurationError**: service configuration/provider is invalid, or discovering/instantiating the provider failed.
- **ClassNotFoundException** or **NoClassDefFoundError**: required class was not found in the class-loading context.
- **IllegalAccessError**: code compiled, but runtime access permissions are not satisfied.
- **AssertionError** or business logic error: code executed, but the result does not match expectations.

Read the exception type and stack trace before editing a module descriptor. Not every runtime error is a **requires** error.

## 8. Applying This Workflow in CI

A module verification pipeline can follow this sequence:

1. **Compile:** compile modules using the module source path or configured build tool.
2. **Static dependency analysis:** run **jdeps --check**, **--list-deps**, **--missing-deps**, and **--jdk-internals** as appropriate.
3. **Review descriptor:** compare discovered dependencies against **requires**, **exports**, **uses**, and **provides**.
4. **Runtime resolution:** run the application with **--show-module-resolution** in a diagnostic step when needed.
5. **Integration test:** run on the real module path, verifying providers, reflection, resources, and business behavior.
6. **Packaging test:** if releasing a runtime image or plugin bundle, run tests on the exact packaged artifact.
7. **Regression test:** re-run after JDK upgrades, library updates, or module descriptor changes.

To keep results reproducible, record the JDK version, **javac**/**jdeps**/**java** commands, module path, artifact list, and test outputs. Do not rely solely on running tests inside an IDE if the product is deployed with a separate module path.

## 9. Acceptance Checklist

- [ ] Modules compile cleanly on the target JDK.
- [ ] **jdeps --check** has been reviewed and has no unexpected dependencies.
- [ ] **jdeps --list-deps** and **--print-module-deps** match the analysis goals.
- [ ] **--missing-deps** reports no missing dependencies within the inspected artifact scope.
- [ ] No unresolved references to JDK internal APIs remain.
- [ ] **uses** and **provides** declare the exact service type.
- [ ] Required providers are present on the module path or in the corresponding layer.
- [ ] Runtime module resolution shows required modules are resolved/bound.
- [ ] Integration tests invoke the provider and assert business results.
- [ ] Tested missing provider or incomplete runtime configuration scenarios.
- [ ] Runtime image/plugin bundle verified after packaging.
- [ ] Results re-verified after JDK, library, or module descriptor changes.

**Guiding principle:** use **jdeps** to understand static dependencies and module descriptor quality; use **--show-module-resolution** to observe the module graph at JVM startup; use integration tests to verify providers and real behavior. When these three sources of evidence are compared across the same artifacts and deployment configuration, the team can clearly separate static dependencies, service binding, and runtime-only failures.
