# Checking for missing annotations after switching strategies

When switching Spring Modulith from the default `direct-sub-packages` detection strategy to `explicitly-annotated`, the way the framework identifies application modules changes. Previously, every direct sub-package of the package containing the Spring Boot application class could be treated as a module. After switching, only packages annotated with Spring Modulith's `@ApplicationModule` or jMolecules' `@Module` are selected as module roots.

This introduces an easy-to-miss risk: a business package whose annotation was forgotten can vanish from the application module list. Java classes in that package still exist and still compile; however, module boundaries, dependencies, and architectural rules tied to the module may no longer be enforced as the team expects.

Specifically, `ApplicationModules.verify()` checks the detected module model. It does not know the list of modules the team intends to have. Therefore, to detect missing annotations, you need to check both the **expected module list** and the **architectural rules of the detected modules**.

## 1. What changes when enabling `explicitly-annotated`?

Suppose the application class resides in `com.acme.shop` and the code structure is as follows:

```text
com.acme.shop
├── ShopApplication.java
├── business
│   ├── order
│   ├── inventory
│   └── customer
├── integration
│   ├── shipping
│   └── payment
└── support
    └── monitoring
```

With the default `direct-sub-packages` strategy, the direct sub-packages `business`, `integration`, and `support` are module roots. Packages such as `business.order`, `business.inventory`, or `integration.shipping` sit deeper and belong to their parent module under the default model.

When switching to `explicitly-annotated`, the framework only selects annotated packages. If the team annotates `business.order`, `business.inventory`, `integration.shipping`, and `integration.payment`, yet forgets `business.customer`, the module model will contain only those four annotated modules. `business.customer` is not automatically created as a module just because it sits in the package tree.

```text
Annotated package                     Result
business.order                       -> module detected
business.inventory                   -> module detected
business.customer                    -> missing marker, not a separate module
integration.shipping                 -> module detected
integration.payment                  -> module detected
```

An unannotated package is still a valid Java package. If it sits beneath a detected parent module, its types can fall under the parent module's scope. If there is no suitable parent module, those types may fall outside the application modules the team intends to govern. Therefore, do not equate "the package still compiles" with "the module is still detected."

## 2. Why doesn't `verify()` automatically catch every missing annotation?

`ApplicationModules.of(ShopApplication.class)` builds a model from the root package and the configured detection strategy. `verify()` then checks the modules present in the model: internal package access, allowed dependencies, dependency cycles, and related rules.

If the `business.customer` package is not annotated, the explicit strategy does not include it in the list of module roots. When the module does not exist in the model, `verify()` has no information indicating the team intended that package to be a separate module. It cannot infer business intent from package names alone.

For example, if the `order` module accidentally references a type in the unannotated `business.customer` package and that type does not belong to any detected module, the dependency might not be checked as a dependency between two application modules. A test that only calls `verify()` may still pass even though the `customer` module was missed.

Therefore, you must separate two questions:

- **Detection completeness:** Are all architecturally intended modules detected?
- **Architecture verification:** Do the detected modules adhere to dependency and encapsulation rules?

`verify()` answers the second question. A test comparing the expected module list against the actual modules answers the first question.

## 3. Annotating each package with `package-info.java`

With explicit detection, place `@ApplicationModule` in `package-info.java` for each package selected as a module root.

Example for `business.order`:

```java
@org.springframework.modulith.ApplicationModule
package com.acme.shop.business.order;
```

And for `business.customer`:

```java
@org.springframework.modulith.ApplicationModule
package com.acme.shop.business.customer;
```

If you want to declare metadata such as `displayName` or `allowedDependencies`, you can declare it with the annotation:

```java
@org.springframework.modulith.ApplicationModule(
    displayName = "Customer management",
    allowedDependencies = "shared :: identifiers"
)
package com.acme.shop.business.customer;
```

The marker must sit on the exact package intended to be a module. Placing the annotation on `com.acme.shop.business` does not automatically mark all sub-packages `order`, `inventory`, and `customer` as independent modules.

The explicit strategy is enabled in application configuration:

```yaml
spring:
  modulith:
    detection-strategy: explicitly-annotated
```

Or:

```properties
spring.modulith.detection-strategy=explicitly-annotated
```

Ensure this configuration is loaded in the environment used to build the module model, including architectural tests. If tests and runtime use different detection strategies, verification results may not reflect the application's actual structure.

## 4. Maintaining the expected module list in tests

A direct way to catch packages missing an annotation is to declare the list of expected root packages in a test and compare it against the list detected by `ApplicationModules`.

```java
package com.acme.shop;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Set;
import java.util.stream.Collectors;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleDetectionTests {

    private static final Set<String> EXPECTED_MODULE_ROOTS = Set.of(
            "com.acme.shop.business.order",
            "com.acme.shop.business.inventory",
            "com.acme.shop.business.customer",
            "com.acme.shop.integration.shipping",
            "com.acme.shop.integration.payment"
    );

    @Test
    void detectsEveryExpectedModule() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        Set<String> detectedModuleRoots = modules.stream()
                .map(module -> module.getBasePackage().getName())
                .collect(Collectors.toSet());

        assertEquals(EXPECTED_MODULE_ROOTS, detectedModuleRoots,
                "Detected application module roots must match the expected set");
    }
}
```

If `@ApplicationModule` is forgotten on `business.customer`, the `detectedModuleRoots` set will miss `com.acme.shop.business.customer` and the test will fail. If a package that should not be a module is accidentally annotated, the set comparison also catches the extra element.

This example assumes the application uses a flat set of module roots like the declared list. If the project has nested modules, shared modules, or modules contributed from other packages, include those valid roots in the expected list or group expectations so the test reflects the actual model.

## 5. Checking a specific module by type or package

When you do not need to compare the entire list, you can check the module containing a representative type. For example, `CustomerManagement` is a type located directly in the root package of the `customer` module:

```java
package com.acme.shop;

import static org.junit.jupiter.api.Assertions.assertTrue;

import com.acme.shop.business.customer.CustomerManagement;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class CustomerModuleDetectionTests {

    @Test
    void customerPackageIsDetectedAsItsOwnModule() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        boolean detectedAsOwnModule = modules.getModuleByType(CustomerManagement.class)
                .map(module -> module.getBasePackage().getName()
                        .equals("com.acme.shop.business.customer"))
                .orElse(false);

        assertTrue(detectedAsOwnModule,
                "Customer package must be detected as an application module root");
    }
}
```

Comparing `getBasePackage().getName()` confirms the type belongs to the exact expected module root. This matters when nested modules exist: merely checking `getModuleByType(...).isPresent()` may not be enough, because the type could still belong to a parent module while the expected sub-module went undetected.

A similar approach is checking the package:

```java
boolean customerPackageDetected = modules.stream()
        .anyMatch(module -> module.getBasePackage().getName()
                .equals("com.acme.shop.business.customer"));
```

`getModuleForPackage()` is useful for asking which module a package belongs to. However, if the goal is to confirm that the package itself is a separate module root, compare the returned module's base package against the expected package rather than merely checking whether the `Optional` has a value.

## 6. Checking annotations and the module model are two different check layers

You can inspect package annotations directly using reflection:

```java
Package customerPackage = CustomerManagement.class.getPackage();

boolean hasModuleMarker = customerPackage.isAnnotationPresent(
        org.springframework.modulith.ApplicationModule.class);
```

However, a plain reflection check does not prove that Spring Modulith accepted that package under the active detection strategy. It only checks whether the annotation is present in runtime package metadata. Conversely, checking `ApplicationModules` confirms what the framework actually included in the module model.

Therefore, a root package list test is usually a stronger signal for the "no missing modules" requirement. If the team wants to diagnose a specific cause, you can add annotation checks or check `package-info.java` placement, but do not replace module model checks with reflection.

## 7. Combining completeness tests with `verify()`

After confirming all expected modules appear, run `verify()` to check dependencies and encapsulation:

```java
package com.acme.shop;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Set;
import java.util.stream.Collectors;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ApplicationArchitectureTests {

    private final ApplicationModules modules =
            ApplicationModules.of(ShopApplication.class);

    @Test
    void detectsExpectedModuleRoots() {
        Set<String> expected = Set.of(
                "com.acme.shop.business.order",
                "com.acme.shop.business.inventory",
                "com.acme.shop.business.customer",
                "com.acme.shop.integration.shipping",
                "com.acme.shop.integration.payment"
        );

        Set<String> detected = modules.stream()
                .map(module -> module.getBasePackage().getName())
                .collect(Collectors.toSet());

        assertEquals(expected, detected);
    }

    @Test
    void verifiesModuleDependenciesAndBoundaries() {
        modules.verify();
    }
}
```

These two tests guard two different contracts:

- The first test ensures the module list has no missing or extra entries compared to the intended architecture.
- The second test checks whether the detected modules follow architectural rules.

Both should run in CI. If only `verify()` is run, a module missing its marker may produce no violations to report. If only the module list is compared, the test will not catch invalid dependencies between existing modules. Combining both provides more complete verification.

## 8. Diagnosing when a module does not appear

When a completeness test reports a missing root package, check in order:

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Package has code but is missing from the module model | Missing `@ApplicationModule` or `@Module` | Inspect `package-info.java` of the exact package |
| Annotation is in source, yet the module still does not appear | File declares the wrong package or was not compiled onto the test classpath | Check the package declaration and source set output |
| A parent module appears, yet the expected child module is missing | The sub-package has not been annotated as a nested module | Check the marker on the sub-package and the expected root set |
| Module appears in one environment but disappears in another | Different detection property or custom strategy | Check which configuration is loaded in test/runtime profiles |
| Unexpected module appears in the detected set | A package was redundantly annotated or a custom strategy selects too broadly | Inspect each module's base package and narrow markers/strategy |
| Module is detected, yet `verify()` fails | Dependency or package access violates rules | Read the violation and fix the corresponding API/dependency relationship |

When using explicit detection, do not rely solely on repository-wide string searches for annotations. A marker could sit in a parent or child package that was not intended. What needs confirmation is that the annotation sits on the exact root package and the module model returns that exact base package.

## 9. Step-by-step migration from default to explicit

A controlled migration workflow can proceed as follows:

1. **Record current modules:** build `ApplicationModules` with the default strategy and save the list of currently detected root packages.
2. **Choose target modules:** determine which packages truly represent capabilities to manage.
3. **Annotate thoroughly:** add `@ApplicationModule` to `package-info.java` of each target module; annotate nested modules if needed.
4. **Enable explicit strategy:** configure `spring.modulith.detection-strategy=explicitly-annotated` in the environments where it applies.
5. **Compare module roots:** run completeness tests to catch missing or extra modules.
6. **Verify dependencies:** run `ApplicationModules.verify()` and resolve violations.
7. **Add tests to CI:** keep both module list verification and architectural verification in the pipeline.

When migrating a large codebase, you can proceed by package group. However, each phase must have a clear list of expected modules. Avoid enabling the explicit strategy before the team inventories and annotates module packages, because forgotten packages can drop out of the module model without causing compilation errors.

## 10. Common misconceptions

| Statement | Accurate understanding |
| --- | --- |
| `verify()` reports every package missing `@ApplicationModule`. | `verify()` checks detected modules; it does not know the list of modules the team intends to have. |
| Unannotated packages are removed from the application. | The code still exists and compiles; the package is simply not selected as a module root under the explicit strategy. |
| Checking `getModuleByType(...).isPresent()` is enough. | The type could belong to a parent module; you need to confirm the base package matches the expected module root. |
| Seeing an annotation on a parent package means all sub-packages become modules. | A marker applies to its declared package; nested packages need their own annotations if they are meant to become nested modules. |
| Searching for the string `@ApplicationModule` is enough to verify. | You must confirm against the actual module model, because an annotation can be in the wrong package or missing from the test classpath. |
| Discovery tests and verification tests are the same thing. | Discovery completeness checks the module list; verification checks dependencies and boundaries of that model. |

## 11. Takeaways

After switching to `explicitly-annotated`, Spring Modulith only selects packages annotated with `@ApplicationModule` or jMolecules' `@Module`. A package missing its marker may stop being an independent module, even though the code still compiles. `ApplicationModules.verify()` does not automatically know which modules were omitted because it only checks the detected model.

Maintain an expected module root list and compare it against `modules.stream()` via `getBasePackage().getName()`. For a specific module, you can use `getModuleByType()` and confirm the exact base package. Then run `verify()` to check dependencies and encapsulation. Both test layers should coexist in CI to catch both missing modules and modules with broken boundaries.

## References

- [Spring Modulith Reference — Customizing Module Detection](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith API — `ApplicationModules`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
- [Spring Modulith API — `ApplicationModuleDetectionStrategy`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleDetectionStrategy.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
