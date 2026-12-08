# Excluding Transitive Dependencies: Reasons and Risks

In Gradle, one dependency can pull in many other dependencies. Libraries added in this way are called **transitive dependencies**. They let an application use a library without having to declare every underlying component itself, yet sometimes a transitive dependency does not fit the application: it duplicates functionality from another library, causes a conflict, is unnecessary, or needs to be replaced by a controlled version.

Gradle allows excluding transitive dependencies using **exclude** rules. However, excluding a module from one dependency branch does not necessarily remove that module from the entire graph. If another branch still needs that module, it can continue to appear. Overly broad exclusions can also cause missing classes at compile time or runtime.

## 1. How Do Transitive Dependencies Form?

Suppose an application declares library A. Library A in turn needs library B to function. When Gradle resolves dependencies, B is added to the graph even though the application's build script does not declare B directly.

~~~text
Application
└── library A
    └── library B
~~~

In this example:

- **Application** declares A as a direct dependency.
- **Library A** declares B in its metadata.
- **Library B** is a transitive dependency of the application.

A library can have many transitive dependencies, and each of those dependencies can pull in other modules. Thus, a short declaration in a build script can produce a sizable graph.

Kotlin DSL example:

~~~kotlin
dependencies {
    implementation("com.example:library-a:1.0.0")
}
~~~

If **library-a**'s metadata declares a dependency on **org.example:library-b:2.0.0**, Gradle evaluates and resolves B when building the classpath for the corresponding configuration.

Transitive dependencies are normally necessary. Do not assume that any dependency absent from your build script directly can simply be removed. Before adding an exclude, determine which library declared that dependency and which components actually use it.

## 2. When Should You Exclude a Transitive Dependency?

Several reasons can be valid:

### Avoiding an Unwanted or Unnecessary Component

A library may declare extra adapters, integrations, or providers that the application does not use. Once you have confirmed that component is not needed on the application's execution paths, you can exclude it to trim the dependency graph.

### Avoiding Loading Multiple Implementations for the Same Functionality

For example, an application may use one logging backend while a library pulls in another backend. Multiple bindings or providers at the same time can cause warnings, unexpected backend selection, or unpredictable behavior. Once the application's standard backend is chosen, you can remove the incompatible adapter and declare the exact implementation needed.

### Replacing a Transitive Dependency with a Separately Managed Dependency

An older library may pull in a module that the application wants to replace with an approved version. In that case, the team can exclude the dependency from the branch introducing it and then declare the replacement dependency or add a constraint so Gradle picks the right version.

Remember that **exclude does not automatically add a replacement library**. If the application or library still needs that API, you must supply a compatible dependency by other means.

### Reducing Unnecessary Components in the Deployment Environment

Some dependencies may serve only integrations unused in the application, or contain components unnecessary in a specific deployment environment. Removing them can shrink classpath size or reduce the number of artifacts to distribute, though you must test execution paths, reflection, service providers, and runtime configuration.

### Resolving an Incompatible Dependency

A transitive dependency may conflict with the application's architecture or policy. Exclude can be part of the solution when the team has verified the module is unnecessary or a compatible replacement already exists.

If the problem is actually an unsuitable **version** of the module, consider constraints, platforms, or dependency management to select the right version. Excluding the entire module can strip away a needed API.

## 3. Excluding on a Specific Dependency

The common approach is adding an exclude rule directly inside the dependency declaration that pulls in the unwanted module.

Kotlin DSL example:

~~~kotlin
dependencies {
    implementation("com.example:library-a:1.0.0") {
        exclude(
            group = "org.example",
            module = "legacy-adapter"
        )
    }
}
~~~

Groovy DSL example:

~~~groovy
dependencies {
    implementation('com.example:library-a:1.0.0') {
        exclude group: 'org.example', module: 'legacy-adapter'
    }
}
~~~

This rule instructs Gradle to exclude module **org.example:legacy-adapter** from the dependency branch introduced by **library-a** in that configuration.

Two pieces of information identify the module:

- **group** is the module's group ID.
- **module** is the module or artifact name.

You do not need to specify a version in an exclude. The rule matches by group and module, so it excludes any version of that module on the targeted branch.

You can specify just one of the two properties if needed, but it is best to specify both group and module so the exclusion scope is more precise:

~~~kotlin
dependencies {
    implementation("com.example:library-a:1.0.0") {
        exclude(group = "org.example", module = "legacy-adapter")
    }
}
~~~

After adding an exclude, inspect the actual graph to confirm the module disappeared from the target configuration and the application still works.

## 4. Excluding Multiple Transitive Dependencies

One dependency can pull in multiple unwanted modules. You can add multiple exclude rules inside the same declaration:

~~~kotlin
dependencies {
    implementation("com.example:library-a:1.0.0") {
        exclude(group = "org.example", module = "legacy-adapter")
        exclude(group = "org.example", module = "old-logging")
    }
}
~~~

Groovy DSL:

~~~groovy
dependencies {
    implementation('com.example:library-a:1.0.0') {
        exclude group: 'org.example', module: 'legacy-adapter'
        exclude group: 'org.example', module: 'old-logging'
    }
}
~~~

Add only rules that have a clear reason. If you exclude multiple modules at once, when the build breaks it is harder to tell which module caused it. You can change one rule at a time, observe the graph, and run tests after each change.

## 5. Excluding at the Configuration Level

Gradle also allows placing an exclude rule on a configuration. In that case, the rule has broader scope and applies to dependencies belonging to that configuration.

Kotlin DSL example:

~~~kotlin
configurations.configureEach {
    exclude(
        group = "org.example",
        module = "legacy-adapter"
    )
}
~~~

Groovy DSL example:

~~~groovy
configurations.configureEach {
    exclude group: 'org.example', module: 'legacy-adapter'
}
~~~

This approach is useful when a team has a global policy and wants to eliminate a module across many dependencies in a configuration. However, it can affect other dependency branches that the build script author did not anticipate.

If only one specific library pulls in the unwanted module, start by excluding on that dependency. Use configuration-level excludes when you genuinely want to apply a broad rule to the corresponding configuration and have verified the impact.

Be clear about which configuration is affected. For instance, **compileClasspath**, **runtimeClasspath**, **testCompileClasspath**, and **testRuntimeClasspath** serve different purposes. A change can make a dependency vanish from one configuration while still appearing in another.

## 6. Why Does a Module Still Appear After Excluding on One Branch?

This is a key property of dependency graphs. An exclude on one dependency applies to the branch introduced by that dependency. If the module is still requested through another path, Gradle may keep the module in the graph.

Suppose the initial graph looks like this:

~~~text
Application
├── library A
│   └── logging-api
└── library B
    └── logging-api
~~~

The application adds an exclude on A:

~~~kotlin
dependencies {
    implementation("com.example:library-a:1.0.0") {
        exclude(group = "org.example", module = "logging-api")
    }

    implementation("com.example:library-b:1.0.0")
}
~~~

The branch from A no longer brings **logging-api** into the graph, yet the branch from B still requests this module:

~~~text
Application
├── library A
│   └── logging-api  [excluded on this path]
└── library B
    └── logging-api  [still requested]
~~~

Consequently, **logging-api** can still appear on the classpath.

If you genuinely want to remove the module from the configuration, identify all paths bringing the module into the graph and apply appropriate rules on those paths, or use a configuration-level exclude if policy requires removing it across the entire configuration. Before doing so, confirm no component still needs that module.

A dependency declared directly elsewhere is also not automatically removed by an exclude rule attached to a specific dependency. For instance, if the application declares **logging-api** itself as a direct dependency, an exclude inside **library-a** does not replace or cancel that direct declaration.

## 7. How Does Exclude Differ from Disabling All Transitive Dependencies?

There is another way to restrict transitive dependencies: setting **transitive = false** on a dependency. This differs from excluding a specific module.

Kotlin DSL:

~~~kotlin
dependencies {
    implementation("com.example:library-a:1.0.0") {
        isTransitive = false
    }
}
~~~

Groovy DSL:

~~~groovy
dependencies {
    implementation('com.example:library-a:1.0.0') {
        transitive = false
    }
}
~~~

Then Gradle does not bring **library-a**'s transitive dependencies into the graph through this dependency declaration.

Comparison:

| Method | Scope of Impact | When to Consider |
|---|---|---|
| **exclude(group, module)** | Removes the specified module from the dependency branch where the rule is applied | Only one or a few unnecessary transitive dependencies |
| **configuration exclude** | Removes the module from the scope of the configured configuration | When there is a broad policy for the configuration |
| **transitive = false** | Skips all transitive dependencies of that dependency | The team manually manages all required dependencies |

Do not use **transitive = false** just to handle one conflicting library if the library's remaining dependencies are still needed. That approach can leave many classes missing and produce hard-to-trace errors.

## 8. Exclude Is Not a Way to Upgrade a Dependency

Suppose **library-a** pulls in **org.example:shared:1.2.0**, yet the application wants to use **shared:1.5.0**.

A misleading approach is excluding **shared** from A's branch and assuming Gradle will automatically find a replacement. In fact, exclude only removes the module from that branch; it does not create a new dependency by itself.

If the application still needs the **shared** module, you can declare the dependency directly with the desired version:

~~~kotlin
dependencies {
    implementation("com.example:library-a:1.0.0") {
        exclude(group = "org.example", module = "shared")
    }

    implementation("org.example:shared:1.5.0")
}
~~~

However, this works only when the new version is compatible with **library-a**. Inspect the API used by A and run tests. In many cases, no exclude is needed: simply declare a version constraint or use a platform so Gradle picks the compatible version.

Constraint example:

~~~kotlin
dependencies {
    implementation("com.example:library-a:1.0.0")

    constraints {
        implementation("org.example:shared:1.5.0") {
            because("Application needs the tested version of shared")
        }
    }
}
~~~

A constraint applies only when the **shared** module is already requested in the graph. It does not add the module to the graph itself. For stricter requirements, you can use **strictly** in a rich version constraint, while understanding that an unsatisfiable conflict can fail the build.

## 9. Risks When Excluding Transitive Dependencies

### Missing Classes at Compile Time

If application source code directly uses a class provided by an excluded module, the compiler may report errors such as:

~~~text
package org.example.api does not exist
cannot find symbol
~~~

The cause is that the class is no longer on the compile classpath. Identify which module supplies the class and decide whether to declare the dependency directly.

### Missing Classes at Runtime

Some dependencies are used only during execution. The application may compile successfully yet fail at runtime with errors:

~~~text
java.lang.NoClassDefFoundError
java.lang.ClassNotFoundException
~~~

This often occurs when a library loads classes only on a feature branch rarely exercised by ordinary tests, or uses reflection to load classes by name.

### Incompatibility at Link Time

Even after substituting another module, the API or ABI may be incompatible. Errors can surface as:

~~~text
java.lang.NoSuchMethodError
java.lang.AbstractMethodError
java.lang.NoSuchFieldError
~~~

These errors usually indicate bytecode was compiled against a different API than the one actually present at runtime. Substituting a dependency must be based on version compatibility, not merely on matching module names.

### Losing Service Providers or Integrations

A library may be discovered via the Java Service Provider Interface (SPI), metadata files inside a JAR, or framework configuration. Excluding the module providing the provider can cause features to stop working even if the application does not directly import classes from that module.

For example, a driver, logging backend, serializer, plugin, or provider may be discovered by a framework at runtime. Successful compilation tests are not enough to confirm those integrations still work.

### Exclusion Rule Bypassed by Another Dependency Path

If you exclude on only one dependency while the module is still requested through another branch, the module continues to appear. This misleads developers into thinking the dependency was removed when the actual classpath still contains it.

### Unintended Impact Outside the Intended Scope

Configuration-level excludes can affect many different libraries. A module unused by A yet needed by B or test runtime can be removed unintentionally.

### Hard to Maintain When Library Metadata Changes

Upgrading a library can alter the dependency graph. A previously appropriate exclude may become unnecessary, or conversely a new dependency may appear. Exclusion rules should be reviewed when upgrading parent libraries.

## 10. How to Investigate Dependencies Before Adding an Exclude

Do not start by adding multiple exclusion rules and trying to build. First identify the module, dependency paths, and affected configurations.

### Viewing the Dependency Tree

Use the **dependencies** task to view the full graph of a configuration:

~~~bash
./gradlew :app:dependencies --configuration runtimeClasspath
~~~

You can check the compile classpath:

~~~bash
./gradlew :app:dependencies --configuration compileClasspath
~~~

Or the test runtime classpath:

~~~bash
./gradlew :app:dependencies --configuration testRuntimeClasspath
~~~

If the project has only one project, you can omit the **:app** prefix.

In the dependency tree, locate the group and module to exclude. Determine which libraries bring that module into the graph, and check whether multiple dependency paths exist.

### Using dependencyInsight to Trace the Source

The **dependencyInsight** command focuses on a single module:

~~~bash
./gradlew :app:dependencyInsight --dependency logging-api --configuration runtimeClasspath
~~~

The output helps answer:

- Which dependencies request the module?
- How many paths lead to the module?
- Which version was selected?
- Do any constraints or conflict resolutions affect it?
- Does the module still appear in the configuration after applying the exclude?

If the module still appears, read the paths in the output to determine which dependency still brings it into the graph.

### Checking the Right Configuration

A module may be excluded from **runtimeClasspath** yet still appear in **testRuntimeClasspath**, or vice versa. Inspect the configuration corresponding to the error you are seeing.

For example:

- Import or compile errors usually relate to **compileClasspath**.
- Missing-class errors when the application runs usually relate to **runtimeClasspath**.
- Errors occurring only when running tests may relate to **testRuntimeClasspath**.

Do not conclude a dependency was completely removed based only on the output of a single configuration.

## 11. Safe Workflow When Adding an Exclude

An exclude change should have a reason, evidence, and corresponding tests.

**Step 1: Identify the module to exclude**

Record the group, module, and reason. Avoid relying solely on a JAR filename or a warning message without finding the dependency source.

**Step 2: Find the dependency paths**

Run **dependencies** and **dependencyInsight** on the affected configuration. Identify which dependencies bring the module into the graph and how many paths exist.

**Step 3: Determine whether the module is genuinely unnecessary**

Check whether parent libraries use the module's API. Consider reflection, SPI, providers, plugins, drivers, and runtime configuration. If the module is needed, pick a compatible version or replace the parent library rather than deleting blindly.

**Step 4: Choose the narrowest exclude scope**

Prefer excluding on a specific dependency. Use a configuration-level exclude only when you need to remove the module across the entire configuration and have verified the impact scope.

**Step 5: Verify the graph after changes**

Re-run:

~~~bash
./gradlew :app:dependencies --configuration runtimeClasspath
~~~

And:

~~~bash
./gradlew :app:dependencyInsight --dependency logging-api --configuration runtimeClasspath
~~~

Confirm whether the module still appears through any other branch.

**Step 6: Run relevant tests**

Run compilation, unit tests, integration tests, and tests that start the application or invoke features tied to the excluded library. If the application has service providers or runtime plugins, verify those execution paths.

**Step 7: Document the reason**

You can place an explanation directly in the build script or in change notes so maintainers understand why the exclude exists. If the reason becomes obsolete after upgrading the parent library, consider removing the old rule.

## 12. Complete Example

Suppose an application uses **report-client**, which pulls in a legacy adapter that the application does not use. After checking metadata and confirming the adapter is not needed for the features in use, the team decides to exclude that module.

Kotlin DSL:

~~~kotlin
dependencies {
    implementation("com.example:report-client:2.1.0") {
        exclude(
            group = "com.example.integration",
            module = "legacy-adapter"
        )
    }
}
~~~

Before the change, hypothetical dependency tree:

~~~text
runtimeClasspath
└── com.example:report-client:2.1.0
    ├── com.example:report-core:2.1.0
    └── com.example.integration:legacy-adapter:1.0.0
~~~

After the change, that branch no longer contains the adapter:

~~~text
runtimeClasspath
└── com.example:report-client:2.1.0
    └── com.example:report-core:2.1.0
~~~

However, if another library also depends on **legacy-adapter**, the module may still appear:

~~~text
runtimeClasspath
├── com.example:report-client:2.1.0
│   └── legacy-adapter  [excluded on this path]
└── com.example:other-client:1.0.0
    └── legacy-adapter  [still requested]
~~~

In that case, determine whether **other-client** actually needs the adapter. If it does, do not exclude the module from the entire configuration just to achieve a shorter dependency tree. You can upgrade or reconfigure that library, pick a different version, or accept the module as a shared dependency.

The diagrams above are illustrative examples. The actual dependency tree must be obtained from Gradle commands on the working project.

## 13. Common Misconceptions

| Misconception | Reality |
|---|---|
| Excluding once deletes the module from the whole project | Excluding on a specific dependency is scoped to that branch; other paths can still bring the module into the graph |
| A module not imported directly can safely be deleted | Frameworks, reflection, SPI, or parent libraries may need the module at runtime |
| Exclude is a way to replace an old version with a new version | Exclude only removes the module on that branch; to change versions use an appropriate dependency, constraint, or platform |
| A successful compile proves the exclude is safe | Failures may appear only at runtime or in an under-tested feature |
| Configuration exclude is always safer | Broad rules can affect other dependencies in the configuration |
| Disabling transitive dependencies is the same as excluding one module | **transitive = false** removes all transitive dependencies of that dependency |
| A shorter dependency tree means a better application | A smaller graph means nothing if features break or runtime fails |

## 14. Key Principles to Remember

- Transitive dependencies are brought into the graph through the metadata of libraries the application uses.
- Use **exclude(group, module)** when you have verified a specific module is unnecessary on a dependency branch.
- An exclude on one dependency does not guarantee the module disappears from all other branches.
- Configuration-level excludes have broad scope and must be used intentionally.
- **transitive = false** disables all transitive dependencies of a dependency; use it only when the team manually manages all needed libraries.
- Exclude does not automatically supply a replacement dependency and is not a version upgrade tool.
- Missing dependencies can cause compile errors, class-loading errors, linkage errors, or lost providers at runtime.
- Use **dependencies** and **dependencyInsight** to trace a module before and after changes.
- Inspect the appropriate compile, runtime, and test configurations; run integration tests as well when dependencies involve frameworks or providers.
- Document the reason and revisit excludes when upgrading parent libraries.

Excluding transitive dependencies is a useful graph-management tool when used with evidence. Identifying the right module, understanding dependency paths, and verifying runtime behavior help prevent situations where the build succeeds yet the application lacks functionality upon deployment.
