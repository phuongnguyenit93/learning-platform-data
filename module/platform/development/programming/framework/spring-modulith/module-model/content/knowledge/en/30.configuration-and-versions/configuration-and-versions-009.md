# Do Not Infer APIs from Documentation of a Different Version

Spring Modulith documentation describes APIs, annotations, configuration properties, and behavior for a specific version. When reading documentation for a newer version than the one your project uses, you may see a class, method, annotation attribute, or property that does not yet exist in your actual dependencies. Conversely, older documentation may omit newly added APIs or still describe outdated configuration approaches.

Therefore, never assume an API appearing in the documentation you currently have open exists in your application. Determine the actual artifact version resolved by your build, open the reference docs/Javadoc/source corresponding to that version, inspect the dependency graph, and verify with the compiler or appropriate tests.

In SPRING_MODULITH_MODULE_MODEL, this principle is especially important when using `ApplicationModules`, `@ApplicationModule`, `@NamedInterface`, `allowedDependencies`, runtime verification, event publication, and optional integrations. Having the same package name or feature name between two versions does not guarantee identical API signatures, configuration, or semantics.

## 1. Why Can Documentation from Another Version Cause Errors?

A library evolves over time. Between two versions, maintainers may:

- Add classes, methods, annotation attributes, or enum values.
- Change method signatures, return types, constructors, or generic types.
- Move classes to different packages or artifacts.
- Rename configuration properties or change prefixes.
- Change default values, auto-configuration conditions, or runtime semantics.
- Deprecate APIs and later remove them in the next major version.
- Split an integration into an optional artifact.
- Change compatibility requirements with Spring Boot, Spring Framework, or Java.

For example, a docs page for a newer version may instruct you to use a new annotation attribute or property. If the project still resolves an older version, the code might fail to compile or the property might fail to bind and not produce the expected behavior.

Even more dangerous is that some configuration mistakes do not cause compile errors. Spring may silently ignore an unrecognized property, fall back to a default value, or skip activating an auto-configuration. The application still starts up, yet the desired behavior never takes effect.

## 2. Identify the Actual Version Before Reading APIs

The version written in a build file is not always the final version used. Dependencies can be managed by a BOM, dependency management, a version catalog, constraints, plugins, or transitive dependencies.

Before attempting to call an API, determine:

1. Which Spring Modulith version the build actually resolved.
2. Which Spring Modulith artifacts are on the compile classpath and runtime classpath.
3. Which BOM or dependency management controls those artifacts.
4. Whether any dependency overrides the version supplied by the BOM.
5. Whether the test runtime uses a different set of dependencies than the production runtime.

### Gradle

You can inspect the dependency graph of the compile classpath:

~~~bash
./gradlew dependencyInsight --dependency spring-modulith-core --configuration compileClasspath
~~~

And the runtime classpath:

~~~bash
./gradlew dependencyInsight --dependency spring-modulith-runtime --configuration runtimeClasspath
~~~

To view all Spring Modulith artifacts at once:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

Configuration names may differ in Android projects, multi-project builds, or custom Gradle setups. Choose the configuration actually used to compile or run the application.

### Maven

Inspect the dependency tree for artifacts in the Spring Modulith group:

~~~bash
mvn dependency:tree -Dincludes=org.springframework.modulith
~~~

Check both dependency management and the dependency tree. A version declared in a property or BOM does not guarantee the artifact resolved as expected if another dependency introduces an override or mediation.

## 3. Distinguishing BOM Version and Artifact Version

A BOM manages a compatible set of dependency versions. When a project imports the Spring Modulith BOM, artifacts in the library suite receive their versions from the BOM without declaring individual versions per dependency.

Gradle example:

~~~kotlin
dependencies {
    implementation(platform(
        "org.springframework.modulith:spring-modulith-bom:$springModulithVersion"
    ))
    implementation("org.springframework.modulith:spring-modulith-core")
}
~~~

Maven example:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.modulith</groupId>
            <artifactId>spring-modulith-bom</artifactId>
            <version>REPLACE_WITH_PROJECT_VERSION</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

This is an example of version management structure; use the BOM version chosen by your project and confirm the artifact actually exists in that version.

Do not arbitrarily mix Spring Modulith artifacts from different releases. For instance, using `core` from one version while pulling `runtime` or an integration from another version can cause binary compatibility failures, missing classes, or incompatible auto-configuration.

If you need to override a single artifact, verify the reason and check the compatibility matrix. An override can break the synchronization guarantees provided by the BOM.

## 4. Do Not Confuse Spring Boot Versions with Spring Modulith Versions

Spring Boot, Spring Framework, Spring Modulith, and Java have independent release cycles. Their version numbers do not need to match.

| Component | Role |
|---|---|
| Java | Language version, bytecode, and runtime |
| Spring Boot | Bootstrap platform, auto-configuration, and dependency management |
| Spring Framework | Container, transactions, events, and foundational mechanisms |
| Spring Modulith | Application module model, verification, events, and documentation |
| Integration artifacts | Connect Spring Modulith to specific persistence or messaging systems |

Do not infer that a Spring Modulith version will work with every Spring Boot version just because both have similar major numbers. Check the compatibility information and dependency constraints for the selected release.

When upgrading Spring Boot or Spring Modulith, re-verify:

- Supported Java baseline.
- Spring Framework version managed by Boot.
- Spring Modulith version compatible with that platform.
- Integration artifact versions.
- Whether any transitive dependencies were unexpectedly upgraded or downgraded.

## 5. Use Documentation for the Exact Version

Documentation with `current` in the URL or no explicit version typically points to the latest release. Never use that page as sole proof that an API exists in an older project.

Documentation reading workflow:

1. Identify the resolved artifact version.
2. Open the reference documentation for that exact release.
3. Select the Javadoc for the exact artifact and version.
4. Read the release notes between the version in use and the version with the new example.
5. Check the migration guide if the API changed.
6. Inspect classes and methods inside the actual JAR whenever doubts remain.

If the documentation site has a version selector, pick the exact project version. If documentation for the exact version cannot be found, consult the Javadoc/source JAR published alongside the artifact or the corresponding source code tag. Explicitly note documentation gaps instead of assuming the `current` page applies to older versions.

### Preferred Sources

| Source | Used to verify what? |
|---|---|
| Build dependency resolution | Actual version and artifacts in use |
| Release-specific reference documentation | How features are used in that version |
| Artifact/version-specific Javadoc | Public classes, methods, annotation attributes, and signatures |
| Source JAR or source tag | Implementation, conditions, and semantics when Javadoc is insufficient |
| Release notes | New APIs, behavior changes, deprecations, and bug fixes |
| Migration guide | Steps to move between two version lines |
| Configuration metadata in the JAR | Recognized properties, data types, and default metadata |

A blog post, forum answer, or example from another repository can help point you in the right direction, but it must be verified against sources for the exact release.

## 6. Verify That Classes and Methods Actually Exist

A class name in documentation is not enough to conclude the class is on the classpath. Confirm:

- Has the artifact containing the class been declared and resolved?
- Is the class in that package in this exact version?
- Is the class part of the public API or merely an internal implementation?
- Is the needed constructor or method public with the corresponding signature?
- Is the API deprecated or replaced in that version?

You can inspect the contents of a JAR:

~~~bash
jar tf path/to/spring-modulith-core.jar
~~~

If you need to inspect compiled class signatures, use `javap`:

~~~bash
javap -classpath path/to/spring-modulith-core.jar \
  org.springframework.modulith.core.ApplicationModules
~~~

These commands only inspect the resolved artifact. They do not replace Javadoc or source when you need to understand contracts and semantics.

If the class is missing from the JAR, determine whether it belongs to a different artifact, was added in a newer release, or was relocated. Do not create substitute classes or guess imports.

## 7. Verify Annotation Attributes and Enum Values

Annotations are APIs that can change between versions. An example using a new attribute may not compile against an older version:

~~~java
@ApplicationModule(id = "inventory")
package com.example.shop.inventory;
~~~

Before using the `id` attribute, verify that the `ApplicationModule` annotation in your exact artifact actually has that attribute. Similarly, do not assume an enum value, annotation target, or default value from newer docs exists in the version you are using.

Check:

- Annotation name and import package.
- Whether the attribute exists.
- Whether the attribute type matches: `String`, enum, array, or class.
- What the default value is.
- Whether the annotation is allowed on packages, types, or methods.
- Whether the attribute's semantics changed between releases.

The compiler catches missing attributes or mismatched types. However, the compiler does not prove that default values and runtime semantics match expectations. Read the Javadoc/source for the exact version and write tests for required behavior.

## 8. Verify Configuration Properties

Configuration properties can change names, prefixes, data types, default values, or activation conditions. This is the API category most easily misused without triggering a compile error.

For example, newer docs might instruct:

~~~yaml
spring:
  modulith:
    runtime:
      verification-enabled: true
~~~

Never assume this property exists or takes effect in every Spring Modulith version. Verify:

1. Does this version support runtime verification?
2. Is the corresponding runtime artifact on the runtime classpath?
3. Do the property prefix and key match this version?
4. What are the default value and data type?
5. Is auto-configuration activated in the current environment?
6. Are there any other classpath, bean, or profile conditions?

### Sources for Checking Properties

- Release-specific reference documentation.
- Configuration metadata packaged in the JAR, typically `spring-configuration-metadata.json`.
- `@ConfigurationProperties` and auto-configuration classes in the version-matched source.
- Spring Boot's condition evaluation report when diagnostics are needed.

Do not treat a successful application startup as proof that a property was recognized. An unknown property can be silently ignored or fail to trigger the intended behavior. Check metadata and observable behavior.

## 9. Check Optional Artifacts and the Runtime Classpath

Spring Modulith provides separate artifacts for core, runtime, events, documentation, and various technology integrations. A class or feature may belong to a dedicated artifact rather than `core`.

Example scenarios:

- Code compiles because an integration artifact is on the test classpath, yet the production runtime lacks that artifact.
- Documentation for an integration assumes a JPA or broker adapter has been added, while the project only has `core`.
- An auto-configuration does not run because a conditional dependency is missing.
- A dependency is excluded or scoped such that classes do not appear at runtime.

Inspect `compileClasspath`, `runtimeClasspath`, `testRuntimeClasspath`, and dependency scopes. Do not add every artifact just to make a class importable; first identify the required feature and the official artifact that provides it.

## 10. Successful Compilation Is Not Enough to Confirm an API

The compiler verifies that source code binds against API signatures present on the compile classpath. It does not verify all runtime behavior.

An example can compile and still be wrong because:

- A property fails to bind.
- Auto-configuration is disabled by a classpath or bean condition.
- A listener runs in a different transaction phase than assumed.
- A default value differs from documentation of another version.
- A public API exists, yet its semantics changed.
- The compile classpath and runtime classpath are inconsistent.

Therefore, choose verification depth proportional to risk:

| Question | How to verify |
|---|---|
| Does the class/method exist? | Javadoc, JAR, `javap`, and compilation |
| Is the signature right? | Javadoc/JAR and compile probe |
| Is the property recognized? | Configuration metadata and binding/auto-configuration test |
| Is the behavior right? | Unit or integration test |
| Are runtime artifacts complete? | Runtime dependency graph and startup test |
| Is the API still supported? | Javadoc, deprecation notices, and release notes |

## 11. Use a Small Compile Probe to Confirm Assumptions

When unsure whether an API exists in the resolved version, create a small test or source probe inside the current project. For instance, to verify a method:

~~~java
import org.springframework.modulith.core.ApplicationModules;

class ApiAvailabilityProbe {

    void checksExpectedMethod(Class<?> applicationType) {
        ApplicationModules.of(applicationType).verify();
    }
}
~~~

This is merely an example of letting the compiler verify a method reference; replace it with the API you need to confirm. The compile probe should use the application's actual module, source set, and dependency configuration.

Do not spin up a sample project with the latest dependency version and conclude the API is present in your application. The probe must resolve the same BOM, dependency constraints, and artifacts as the real project.

After confirming the API compiles, write behavior tests if the feature has critical semantics. Especially for events, transactions, runtime verification, and auto-configuration, successful compilation is not enough.

## 12. Read Release Notes and Migration Guides Before Upgrading

When an API in newer docs is absent in your current version, there are two paths:

- Use the equivalent API supported in the currently running version.
- Plan an upgrade to the version that provides that API.

Do not write your own imitation of a new API without evaluating semantic differences.

Before upgrading:

1. Read the release notes for every milestone from the current version to the target version.
2. Look for breaking changes, deprecations, and behavior changes.
3. Read the migration guide and compatibility requirements.
4. Confirm the Spring Boot, Spring Framework, and Java baselines.
5. Update the BOM and related artifacts together.
6. Inspect the dependency graph after resolution.
7. Compile and run architecture, context, and integration tests.
8. Evaluate environment configuration and changed properties.
9. Deploy to staging and observe behavior before production.

Do not skip intermediate release notes when upgrading across multiple major/minor releases. A change introduced in an intermediate version can affect how you upgrade to the target version.

## 13. Distinguish Public, Internal, and Deprecated APIs

Not every importable class is a suitable contract for an application to depend on long-term.

| Status | How to understand |
|---|---|
| Documented public API | Safe to use according to the contract of that exact version |
| Public but discouraged | Check stability notes and support scope |
| Internal implementation | Should not be depended on directly even if accessible |
| Deprecated API | May still exist, but carries warnings or a replacement path |
| Removed API | Unavailable in the current artifact |
| API from an integration artifact | Available only when the corresponding artifact is on the classpath |

In Spring Modulith, distinguish APIs meant for building the module model from internal implementation classes. Do not rely on a package starting with `spring.modulith` or a class having `public` visibility to conclude every member is a stable contract. Check Javadoc, API status annotations if present, deprecations, and source for the exact release.

## 14. Common Examples of Unsafe Inference

| Inference | Why it is unsafe | How to verify |
|---|---|---|
| The `current` docs have a method, so older versions have it too | The method may have been added recently | Version-matched Javadoc and JAR |
| An annotation in an example has a new attribute, so the project can use it | The attribute may not exist yet | Inspect the annotation type in the resolved artifact |
| A property from a new page will work in an older version | The property may not bind or may have a different prefix | Release-matched configuration metadata and auto-configuration |
| Having the `core` artifact means all integrations are included | Integrations may live in separate artifacts | Dependency graph and artifact documentation |
| The BOM version equals every declared artifact's resolved version | Overrides or mediation may alter it | Dependency insight/tree |
| Tests compile, so production will run | Runtime classpath may be missing an artifact | Check `runtimeClasspath` and startup tests |
| A `public` class is a supported API | It may be internal or deprecated | Javadoc, source, and API status |
| A blog example works with any Spring Boot version | Compatibility matrix may differ | Check Boot/Framework/Java requirements |

## 15. API Verification Workflow Before Writing Code

Whenever planning to use an API, follow these steps:

1. **State the assumption explicitly.** Identify the class, method, annotation attribute, or property you intend to use.
2. **Identify the resolved version.** Read the dependency graph instead of only looking at a version variable.
3. **Identify the owning artifact.** Core, runtime, or integration.
4. **Open release-matched sources.** Corresponding reference docs, Javadoc, or source JAR.
5. **Verify the signature.** Package, visibility, parameters, return type, enum values, and defaults.
6. **Verify semantics.** Transactions, auto-configuration, default behavior, and classpath conditions.
7. **Compile probe.** Use the real project classpath to verify the API links cleanly.
8. **Behavior test.** Write unit/context/integration tests commensurate with risk.
9. **Record the version.** In technical notes or PRs, state the verified artifact version.
10. **Re-review on upgrades.** Repeat the process whenever the BOM or artifact versions change.

If an assumption has not been verified, mark it as unconfirmed rather than presenting it as an API guaranteed to exist.

## 16. Example Workflow for Investigating a Missing Method

Suppose code uses a method copied from newer documentation, and the compiler reports the method cannot be found:

~~~text
Cannot resolve method 'someMethod(...)'
~~~

Do not immediately rename the method or bump a single artifact. Check:

1. What version does dependency insight/tree show as resolved?
2. Are multiple Spring Modulith versions present in the graph?
3. Does the class containing the method belong to a declared artifact?
4. Does the Javadoc for that exact version contain the method?
5. Does the method have a different name, different overload, or appear only in a newer release?
6. Is there a migration note explaining how to replace the old API?

If the method only exists in a newer release, use an API supported in the current version or plan a coordinated BOM upgrade. Never copy internal library implementations into the application just to avoid upgrading.

## 17. Example Workflow for Investigating an Ineffective Property

Suppose an application declares a property from newer documentation, yet runtime behavior does not change. Workflow:

1. Verify the runtime artifact is on `runtimeClasspath`.
2. Verify the version of that artifact.
3. Search for the property in the artifact's configuration metadata.
4. Check prefix, key, type, and default value.
5. Check whether auto-configuration conditions are satisfied.
6. Check profiles and property sources that might override the value.
7. Write a context test or observe startup behavior to confirm the feature is actually enabled.

Do not treat valid YAML or successful startup as proof that the property took effect. A YAML parser only validates syntax; it does not confirm Spring Modulith binds that property.

## 18. State Versions Explicitly in Examples and Internal Documentation

When writing guides for a team, avoid presenting snippets without version context if APIs differ across releases.

A good example should state:

- Tested Spring Modulith version or version range.
- Required artifacts.
- Spring Boot/Java baseline if there are compatibility requirements.
- Default property values and activation conditions.
- Alternative APIs if the guide still supports older versions.

Example wording:

~~~text
This example has been verified with Spring Modulith <version>
and artifact <artifact-name>. If the project uses a different version,
check the corresponding Javadoc and configuration metadata.
~~~

Avoid placeholders in final project documentation if readers need a concrete version to copy. Replace placeholders with the tested version or explicitly state that the example is illustrative.

## 19. Checklist Before Using a Spring Modulith API

- [ ] Identified the actual resolved Spring Modulith version.
- [ ] Confirmed the BOM and sibling artifacts are managed consistently.
- [ ] Checked `compileClasspath`, `runtimeClasspath`, and `testRuntimeClasspath`.
- [ ] Identified the artifact containing the required class or feature.
- [ ] Consulted release-matched reference documentation.
- [ ] Cross-referenced Javadoc/source for the exact artifact and version.
- [ ] Checked method signatures, annotation attributes, enums, and constructors.
- [ ] Checked deprecations, removals, and migration notes.
- [ ] Checked configuration properties in metadata and auto-configuration.
- [ ] Did not assume new properties work in older versions.
- [ ] Ran a compile probe against the actual dependency graph.
- [ ] Wrote tests for behaviors, transactions, and runtime conditions requiring verification.
- [ ] Recorded the verified version in documentation or pull requests.
- [ ] Repeated verification after changing the BOM or upgrading dependencies.

## 20. Conclusion

Not inferring APIs from documentation of a different version is a crucial discipline when working with Spring Modulith. The `current` docs can describe classes, methods, annotation attributes, or configuration properties that do not exist in your project's version. An example compiling in another project does not prove the API is present in your current application's dependency graph.

Start from the actually resolved artifact version, identify the exact artifact providing the feature, cross-reference release-matched reference docs/Javadoc/source and release notes, and confirm with a compile probe and appropriate runtime tests. Pay particular attention to configuration properties, as unrecognized properties often cause no compile errors. Synchronized BOM management, understanding compile vs. runtime classpath differences, and recording verified versions help avoid depending on nonexistent APIs or unsupported behavior.

## References

- [Spring Modulith — Reference Documentation](https://docs.spring.io/spring-modulith/reference/)
- [Spring Modulith — API Documentation](https://docs.spring.io/spring-modulith/docs/current/api/)
- [Spring Modulith — Release Notes](https://github.com/spring-projects/spring-modulith/releases)
- [Gradle — Viewing and debugging dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html)
- [Maven — Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
