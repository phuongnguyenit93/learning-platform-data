# Moving the Strategy to Production When Runtime Needs It

A custom `ApplicationModuleDetectionStrategy` only takes effect in environments where Spring Modulith can load that implementation. If the strategy resides solely in the test source set, architecture tests may pass while the deployed application still detects modules using the default configuration. When runtime needs the same module model for event handling, observability, or exposing architectural information, the strategy must be present on the runtime classpath of the deployed artifact.

This lesson focuses on packaging and registering a strategy so production uses the same module detection rules as development. The example uses the `com.acme.shop` application with the `orders`, `catalog`, and `customers` modules.

## 1. Distinguishing test strategies from production strategies

`ApplicationModuleDetectionStrategy` decides which packages beneath the application's root package are treated as module base packages. Spring Modulith uses that result to build the module model and verify relationships between them.

In some projects, the default convention—every direct subpackage is a module—does not fit the actual layout. For instance, an application might group business packages under `com.acme.shop.contexts`, or treat only a selected subset of packages as modules. In such cases, a custom strategy describes the application's specific detection convention.

Where you register it determines where it can be used:

| Implementation and configuration location | Environments that can load the strategy |
|---|---|
| `src/test/java` and `src/test/resources` | Test runtime only |
| `src/main/java` and `src/main/resources` | Application runtime and standard test runtime |
| A library on the runtime classpath packaging factory configuration | Applications depending on that library can load the strategy |

If production needs the strategy, both the implementation and registration file must be packaged inside an artifact or dependency actually present on the runtime classpath. Placing configuration in `src/test/resources` only enables test execution; that configuration does not go into a normal application JAR.

## 2. Writing a strategy for the application's package convention

Suppose the root package is `com.acme.shop` and only the three subpackages `orders`, `catalog`, and `customers` are modules. Packages such as `shared`, `configuration`, or other technical packages are not considered independent modules.

Create the implementation in the main source set:

```java
package com.acme.shop.architecture;

import java.util.Collection;
import java.util.Set;
import java.util.stream.Collectors;

import com.tngtech.archunit.core.domain.JavaPackage;
import org.springframework.modulith.core.ApplicationModuleDetectionStrategy;

public class BusinessPackageDetectionStrategy implements ApplicationModuleDetectionStrategy {

    private static final Set<String> MODULE_NAMES = Set.of(
            "orders",
            "catalog",
            "customers"
    );

    @Override
    public Collection<JavaPackage> getModuleBasePackages(JavaPackage basePackage) {
        String modulePrefix = basePackage.getName() + ".";

        return basePackage.getSubPackages().stream()
                .filter(candidate -> MODULE_NAMES.stream()
                        .anyMatch(name -> candidate.getName().equals(modulePrefix + name)))
                .collect(Collectors.toSet());
    }
}
```

The strategy receives the root package provided by Spring Modulith, then selects the exact packages whose names match the module list. Comparing fully qualified names with `modulePrefix` prevents accidentally picking a nested package like `com.acme.shop.orders.internal` as a standalone module.

This example intentionally uses a small allowlist to keep the rule easy to control. If your organization uses a package naming convention or multiple bounded contexts, replace the filtering step with the matching rule. Regardless of the approach, the strategy should produce deterministic output from package structure without depending on runtime state such as database records, environment variables, or network services.

`ApplicationModuleDetectionStrategy` is Spring Modulith's module detection mechanism. The strategy does not replace `@ApplicationModule`, `@NamedInterface`, or dependency rules. It determines the root packages recognized as modules; boundary and API declarations retain their own roles within that model.

## 3. Registering via `META-INF/spring.factories`

Spring Modulith loads custom strategies through the Spring factories mechanism. Create the following file in the main source set:

```text
src/main/resources/META-INF/spring.factories
```

Add the mapping between the interface and implementation:

```properties
org.springframework.modulith.core.ApplicationModuleDetectionStrategy=\
com.acme.shop.architecture.BusinessPackageDetectionStrategy
```

The left-hand side is the fully qualified name of the `ApplicationModuleDetectionStrategy` interface; the right-hand side is the application's implementation. When this file is on the runtime classpath, Spring Modulith can load the registered strategy when constructing `ApplicationModules`.

The implementation must be instantiable by the Spring factories mechanism. Therefore, keep the class `public`, non-abstract, and provide an accessible no-argument constructor. Do not assume the strategy is a Spring bean: do not rely on `@Autowired`, constructor injection, or `ApplicationContext` to obtain dependencies.

Do not register the same implementation in multiple places with conflicting rules. An application should have a single clear module detection strategy so results do not depend on classpath ordering or per-environment configuration.

## 4. Ensuring configuration enters the production artifact

Inspect the source layout before building:

```text
src
├── main
│   ├── java
│   │   └── com/acme/shop/architecture
│   │       └── BusinessPackageDetectionStrategy.java
│   └── resources
│       └── META-INF
│           └── spring.factories
└── test
    └── java
        └── com/acme/shop
            └── ModuleDetectionTests.java
```

In a Spring Boot executable JAR, application resources are typically placed under `BOOT-INF/classes/`. In a standard Java JAR, resources sit directly under `META-INF/`. After building, inspect the artifact to confirm `spring.factories` was packaged and its mapping points to the right implementation.

Example inspecting a JAR:

```bash
jar tf build/libs/shop-application.jar
```

In the output list, look for `META-INF/spring.factories` or `BOOT-INF/classes/META-INF/spring.factories`, depending on the JAR type. You can then inspect the file inside the JAR to verify the mapping contents. If the strategy comes from a separate library, inspect that library's JAR and verify the library is declared as a runtime dependency of the application.

Do not rely on passing tests to conclude that the production artifact contains the configuration. Test runtime usually sees resources from `src/test/resources`; that is why misplacing configuration in test resources can mask packaging bugs.

## 5. Verifying the module model with the same runtime classpath

Create an architecture test using the actual application class:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

import static org.assertj.core.api.Assertions.assertThat;

class ModuleDetectionTests {

    @Test
    void discoversTheExpectedBusinessModules() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        assertThat(modules.getModuleByName("orders")).isPresent();
        assertThat(modules.getModuleByName("catalog")).isPresent();
        assertThat(modules.getModuleByName("customers")).isPresent();

        modules.verify();
    }
}
```

The test confirms that the expected modules are detected and that architectural rules can be verified on the resulting model. Because the implementation and `spring.factories` reside in `src/main`, normal test runs use the same configuration packaged for the application.

For verification closer to production, run the application from the built artifact in a deployment test environment. Observe startup logs and runtime components that use the module model, and confirm modules are detected according to the package convention. Artifact inspection and runtime testing complement each other: one confirms the resource is packaged, while the other confirms the application actually loads and uses it.

## 6. Common mistakes when moving a strategy to production

| Symptom | Common cause | Resolution |
|---|---|---|
| Tests detect the right modules, but the deployed app gets different results | `spring.factories` is only in `src/test/resources` | Move the implementation and required configuration to the main source set |
| Implementation not found at startup | Wrong class name, wrong key, or resource missing from runtime classpath | Check the fully qualified class name and JAR contents |
| Strategy loads but does not detect expected modules | Package filtering rule does not match the actual root package | Check the application class's package and the returned subpackages |
| `internal` package is treated as a standalone module | Strategy selects all deeply nested packages | Return only convention-defined root packages, not internal subpackages |
| Different environments detect different sets of modules | Strategy depends on environment variables or runtime data | Use a stable rule governed by source code and packaged configuration |
| Application has competing strategies | Multiple dependencies register the same factory interface | Consolidate rules and keep one intentional strategy for the application |

If the strategy resides in a shared library, keep in mind that a dependency's factories configuration can be discovered alongside the application's configuration. Do not add a shared strategy purely for convenience if different applications need different detection rules. When a rule is specific to one application, keeping both the implementation and registration in that application keeps ownership clear.

## 7. Safe rollout workflow

When preparing to ship a custom strategy to production, proceed step by step:

1. Finalize the application root package and the list of packages treated as modules.
2. Write a deterministic strategy returning only the intended module base packages.
3. Place the implementation in the main source set and register it via `META-INF/spring.factories`.
4. Write tests verifying that key modules are detected, then call `verify()` to check boundaries.
5. Build the artifact and verify `spring.factories` appears in the JAR or runtime dependency.
6. Run the artifact in a deployment test environment to confirm runtime uses the right module model.
7. Promote the exact verified artifact across deployment environments to avoid drift between what was tested and what was released.

A module detection strategy is part of your architectural configuration. Changing this rule can change the set of modules, the verified dependency relationships, and how runtime components interpret application structure. Treat strategy changes like boundary changes: review, test, and package them with the application.

## 8. Self-check exercises

Given the `com.acme.shop` application, answer the following questions:

1. If `BusinessPackageDetectionStrategy` is only placed in `src/test/java`, can production load that implementation? Why?
2. If `spring.factories` resides in `src/test/resources`, why can tests still pass while the deployed artifact lacks the strategy?
3. Why should the strategy select `com.acme.shop.orders` instead of also selecting `com.acme.shop.orders.internal`?
4. If the strategy depends on an environment variable to decide which packages are modules, what can happen when running the same artifact in two different environments?
5. Beyond running `ApplicationModules.verify()`, what should you inspect in the JAR and during application startup to confirm the configuration reached production?

A strong answer should cover all three points: the implementation is on the runtime classpath, the factory mapping is packaged inside the artifact, and the model constructed at runtime contains the expected modules. Only when all three conditions are verified is a custom strategy truly ready for a production application.
