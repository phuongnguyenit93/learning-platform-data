# Checking Package Changes When Upgrading Versions

## Why Check Packages Before Upgrading?

When upgrading Spring Modulith, source code may fail to compile because a class, annotation, or package has been renamed or removed. Other changes do not break imports yet still affect generated documentation, dependency configuration, or runtime behavior.

Three types of changes need to be distinguished:

- **Packages and Java APIs:** package names, classes, annotations, or methods imported and invoked by source code.
- **Artifacts and dependencies:** Maven/Gradle library names, compile/runtime/test scopes, and modules that were split or merged.
- **Default behavior:** how diagrams are generated, canvas content, event publication lifecycles, or Spring Boot and Spring Framework requirements.

A safe version upgrade must check all three categories. Merely fixing imports until the compiler stops complaining is not enough to confirm the application still preserves its intended architectural behavior.

## Identify the Exact Source and Target Versions

Before editing code, record:

- The current Spring Modulith version and the target version to upgrade to.
- The Spring Boot and Spring Framework versions supported by both Modulith lines.
- The Spring Modulith starters and artifacts currently declared directly.
- Which APIs are used in production code, tests, and documentation generation workflows.

Spring Modulith has multiple release lines corresponding to different Spring Boot generations. For example, Spring Modulith 2.0 raised its baseline to Spring Boot 4 and Spring Framework 7; thus upgrading from 1.x to 2.x may also require upgrading the Spring platform itself. Cross-reference the compatibility matrix and release notes of the exact target version before changing dependencies.

Do not rely on an old compatibility table for the latest version. Patch and new releases can add platform support or change accompanying dependencies.

## Recognizing Package Renames from Moduliths to Spring Modulith

A major change in the project's history was transitioning from the Moduliths library to Spring Modulith. Package names and several APIs were renamed to reflect the Spring Modulith namespace.

The table below summarizes the mappings published in the official migration documentation:

| Old Moduliths API | New Spring Modulith API |
|---|---|
| org.moduliths.model.Modules | org.springframework.modulith.core.ApplicationModules |
| org.moduliths.model.ModuleDetectionStrategy | org.springframework.modulith.core.ApplicationModuleDetectionStrategy |
| org.moduliths.test.ModuleTest | org.springframework.modulith.test.ApplicationModuleTest |
| org.moduliths.docs.Documenter.Options | org.springframework.modulith.docs.Documenter.DiagramOptions |

For example, older code might initialize the module model like this:

~~~java
import org.moduliths.model.Modules;

class ModularityTests {

    void verifyModules() {
        Modules.of(Application.class).verify();
    }
}
~~~

After migrating to Spring Modulith, use the new API:

~~~java
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    void verifyModules() {
        ApplicationModules.of(Application.class).verify();
    }
}
~~~

Class names changed along with the packages. Therefore, you cannot simply replace the `org.moduliths` prefix with `org.springframework.modulith` and keep the old class names.

Similarly, the old module detection strategy:

~~~java
import org.moduliths.model.ModuleDetectionStrategy;
~~~

moved to the new API:

~~~java
import org.springframework.modulith.core.ApplicationModuleDetectionStrategy;
~~~

For module tests, the old `ModuleTest` annotation was replaced by `ApplicationModuleTest` in the `org.springframework.modulith.test` package. Check the annotation attributes and bootstrap modes in the target version's Javadoc instead of assuming all old configuration styles have identical names or semantics.

## Updating the Documenter API and Documentation Output

`Documenter` also had API renames. The old diagram options type:

~~~java
org.moduliths.docs.Documenter.Options
~~~

was renamed to:

~~~java
org.springframework.modulith.docs.Documenter.DiagramOptions
~~~

Example illustrating configuring UML diagram style in the new API:

~~~java
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;
import org.springframework.modulith.docs.Documenter.DiagramOptions;
import org.springframework.modulith.docs.Documenter.DiagramOptions.DiagramStyle;

var modules = ApplicationModules.of(Application.class);

var options = DiagramOptions.defaults()
    .withStyle(DiagramStyle.UML);

new Documenter(modules).writeDocumentation(
    options,
    Documenter.CanvasOptions.defaults()
);
~~~

Check constructors and factory methods against the Javadoc of the version in use, as options construction details can vary across release lines. In the current API, `Documenter.Options` still exists for configuring the output folder; the diagram options type passed to `writeDocumentation()` is `Documenter.DiagramOptions`. Therefore, do not confuse this new `Options` type with the identically named type in the old Moduliths API.

Beyond imports, generated documentation also had default changes:

- The migration docs note that component diagrams switched to C4 by default. Check the defaults of your exact target version; if you need to keep UML diagrams, configure `DiagramOptions.withStyle(DiagramStyle.UML)`.
- Application Module Canvases hide non-exposed types by default. If internal docs need to display internal module types, configure `CanvasOptions` to call `revealInternals()`.
- The output directory changed from `moduliths-docs` to `spring-modulith-docs` inside the build directory, such as `target` in Maven.

These changes can cause documentation pipelines or links on onboarding pages to no longer find files at the old paths. After upgrading, verify the paths and actual content of the generated diagrams.

## Checking Changes Across Spring Modulith Release Lines

Once source code already uses the `org.springframework.modulith` namespace, do not assume every upgrade from 1.x to 2.x requires rewriting all packages. Distinguish migrating from legacy Moduliths from migrating between Spring Modulith versions.

Notable changes across release lines:

| Release line | Changes to review |
|---|---|
| Spring Modulith 2.0 | Baseline moved to Spring Boot 4 and Spring Framework 7; the previously deprecated `@ApplicationEventListener` annotation was removed |
| Spring Modulith 2.1 | Observability infrastructure cleanly separated into API and Core; direct dependencies and customizers need review |
| Spring Modulith 2.2 | Added support for declaring allowed dependencies on a module's entire exposed surface via `module :: **`; added programmatic `NamedInterface` registration for types |

These changes are not all of the same kind. Platform baseline and annotation changes affect compilation/runtime; splitting observability affects artifacts and the classpath; and the allowed dependencies change expands API capabilities.

### From Spring Modulith 1.x to 2.0

Spring Modulith 2.0 requires Spring Boot 4 and Spring Framework 7. Besides checking dependency compatibility, review APIs deprecated in the 1.x line.

One example is `@ApplicationEventListener`, which was removed in 2.0. Locate all usages of this annotation and migrate them to a supported listener mechanism matching the required semantics. For standard module integration, `@ApplicationModuleListener` is typically the option to consider; if different event handling is required, choose the appropriate Spring annotation and re-verify execution timing, transactions, and asynchronicity.

The 2.0 line also changed the Event Publication Registry lifecycle. If the application uses JDBC, JPA, MongoDB, or Neo4j to store publications, read the migration notes for the corresponding store and inspect the current schema. Do not assume upgrading the library alone automatically converts every old schema or publication state.

### From Spring Modulith 2.0 to 2.1

Observability infrastructure was refined and separated into API and Core. For direct dependency configurations, inspect the artifacts:

- `spring-modulith-observability-api` provides customization APIs and typically belongs on the compile classpath when application code implements customizers.
- `spring-modulith-observability-core` provides the runtime implementation and typically belongs on the runtime classpath.

If the application uses the Insight starter, required dependencies are typically pulled in by the starter. If declaring individual artifacts, cross-reference the dependency tree and the target version's guide. Do not keep an old dependency merely because the artifact name remains in the build file; confirm that artifact still provides the classes the application imports.

## Process for Locating Changed Packages and APIs

Before making edits, find all references to legacy namespaces, old classes, and deprecated annotations in production code, tests, and documentation configuration.

Example using ripgrep:

~~~bash
rg -n "org\.moduliths|ModuleDetectionStrategy|ModuleTest|Documenter\.Options|ApplicationEventListener" src
~~~

If the project uses multiple source sets or submodules, expand the search scope to all corresponding source and test directories. Do not search only Java files; check Kotlin, build configurations, doc generation scripts, and onboarding examples if maintained in the same repository.

Build a migration table before editing:

| Area | Old API | New API | Action needed |
|---|---|---|---|
| Architecture tests | Modules | ApplicationModules | Update imports and calls |
| Module detection | ModuleDetectionStrategy | ApplicationModuleDetectionStrategy | Update `implements` and method signature |
| Module tests | ModuleTest | ApplicationModuleTest | Update annotation and verify bootstrap mode |
| Doc generation | Documenter.Options | Documenter.DiagramOptions | Update options type and style |
| Event listeners | ApplicationEventListener | Supported listener API | Review transactions and timing |
| Observability | Old artifact | observability-api / observability-core | Adjust compile/runtime dependencies |

Never perform a repository-wide string replace without inspecting context. A class with the same name could belong to a different package or be an application type rather than a Spring Modulith API.

## Upgrading Dependencies as One Unified Version Set

Spring Modulith provides a BOM to manage artifact versions within the same release line. When upgrading, update the BOM or dependency management once, then verify that all Spring Modulith starters and artifacts share the same compatible version.

Maven example:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.modulith</groupId>
            <artifactId>spring-modulith-bom</artifactId>
            <version>${spring-modulith.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

Gradle example:

~~~groovy
dependencies {
    implementation platform(
        "org.springframework.modulith:spring-modulith-bom:${springModulithVersion}"
    )

    implementation "org.springframework.modulith:spring-modulith-starter-core"
    testImplementation "org.springframework.modulith:spring-modulith-starter-test"
}
~~~

This is a configuration template; use the version property and starters that match your project's actual needs. Do not pin an individual version per artifact when the BOM already manages them, unless there is a clear compatibility reason.

After changing dependencies, inspect the dependency tree to catch mixed version trains, obsolete unused artifacts, and removed transitive dependencies. Artifact names and Java package names do not always have a one-to-one mapping; changing an artifact does not mean the packages of all classes inside that artifact changed.

## Verifying Behavior After Updating Imports

Once the compiler recognizes the new APIs, check behaviors that may have changed:

**Module model:** `ApplicationModules.of(Application.class)` still detects the right modules, named interfaces, and dependencies.

**Architecture verification:** `ApplicationModules.verify()` still runs and does not miss previously caught violations.

**Module tests:** `@ApplicationModuleTest` still initializes the right module scope and selected dependencies.

**Documentation:** `Documenter` generates diagrams and canvases at the new path; styles and internals display as required.

**Events:** Listeners still run at the expected time and within the right transaction; the Event Publication Registry persists and completes publications per the new version's semantics.

**Observability:** Metrics, spans, and customizers still load when the runtime starts up.

A structural test can continue using:

~~~java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleStructureAfterUpgrade() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

This test confirms the current module model satisfies architectural rules. It does not replace verifying transactions, event publications, schemas, or documentation content.

## Version Upgrade Checklist

Before finishing a Spring Modulith upgrade, verify:

1. Identified source version, target version, and corresponding Spring Boot/Framework baseline.
2. Read the migration appendix, release notes, and Javadoc of the target version.
3. Located all legacy imports, annotations, and API calls across production and test sources.
4. Updated class and package names according to official mappings, without blind string replacement.
5. Reviewed deprecated or removed APIs, especially listeners and test annotations.
6. Updated BOM, starters, and artifacts in their proper compile/runtime/test scopes.
7. Checked `Documenter` changes, output directories, and `CanvasOptions`.
8. Reviewed event publication schemas and semantics if the application uses a persistent registry.
9. Inspected the dependency tree to avoid mixing release trains.
10. Ran structural verification and relevant integration tests as part of the project's upgrade process.

## Applied Exercise

An application still uses the legacy Moduliths library. Architecture tests import `org.moduliths.model.Modules`, integration tests use `org.moduliths.test.ModuleTest`, and documentation tests use `Documenter.Options`. The team wants to migrate to Spring Modulith while keeping UML diagrams in onboarding documentation.

Create a plan:

1. Cross-reference the target Spring Modulith version against the current Spring Boot and Spring Framework versions.
2. Migrate `Modules` to `ApplicationModules` and `ModuleTest` to `ApplicationModuleTest`.
3. Migrate `ModuleDetectionStrategy` to `ApplicationModuleDetectionStrategy` if the application has custom detection.
4. Migrate `Documenter.Options` to `Documenter.DiagramOptions`.
5. Configure `DiagramStyle.UML` if you need to retain the old diagram style.
6. Check `CanvasOptions` if the team needs to display internal types.
7. Update links to the `spring-modulith-docs` directory.
8. Run module structure verification and inspect generated documentation afterward.

Expected outcome: source code uses the proper Spring Modulith namespaces and classes; generated docs preserve UML styling and appropriate canvas content; pipelines no longer depend on old output paths or legacy annotations.

## Completion Criteria

You have mastered this topic when you can distinguish package changes from artifact and default behavior changes, look up official mappings from Moduliths to Spring Modulith, update imports and annotations to the right APIs, verify Spring Boot/Framework baselines, and validate both the module model and documentation after a version upgrade.

References:

- [Spring Modulith — Appendix: Migrating from Moduliths](https://docs.spring.io/spring-modulith/reference/appendix.html)
- [Spring Modulith 2.0 GA release notes](https://spring.io/blog/2025/11/21/spring-modulith-2-0-ga-1-4-5-and-1-3-11-released/)
- [Spring Modulith 2.1 GA release notes](https://spring.io/blog/2026/06/11/spring-modulith-2-1-ga-2-0-7-and-1-4-12-released/)
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html)
- [Spring Modulith — API documentation](https://docs.spring.io/spring-modulith/docs/current/api/)
