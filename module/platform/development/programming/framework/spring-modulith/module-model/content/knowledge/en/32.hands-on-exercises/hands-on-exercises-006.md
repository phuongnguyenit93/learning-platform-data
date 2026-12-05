# Enabling explicitly-annotated Detection

By default, Spring Modulith detects application modules by treating direct subpackages of the package containing the Spring Boot application class as modules. This convention works well when an application already has a clean package layout. In legacy systems, there may be many utility, adapter, or shared packages at the same level as business modules. If you want to explicitly choose which packages are application modules, use the explicitly-annotated strategy.

This strategy only recognizes packages annotated with Spring Modulith's @ApplicationModule or jMolecules's @Module. This hands-on exercise walks through enabling the strategy, annotating business modules, inspecting the discovered model, and handling unannotated packages.

## 1. Objectives and Expected Outcomes

After this exercise, you will be able to:

- Explain the difference between the default direct-subpackages strategy and explicitly-annotated.
- Enable the explicitly-annotated strategy via the spring.modulith.detection-strategy property.
- Annotate each application module's root package with @ApplicationModule.
- Confirm that unannotated packages are not mistakenly detected as modules.
- Use ApplicationModules to inspect the model and verify() to enforce boundaries.
- Recognize common mistakes such as missing package-info.java or properties not reaching the test JVM.

## 2. Preparing the Application Structure

Assume a Spring Boot application with root package com.example.shop and the following packages:

~~~text
com.example.shop
├── Application.java
├── orders
│   ├── OrderManagement.java
│   └── internal
│       └── OrderRepository.java
├── inventory
│   ├── StockAvailability.java
│   └── internal
│       └── StockRepository.java
├── shipping
│   └── ShippingService.java
└── shared
    └── DateTimeProvider.java
~~~

In this example, orders, inventory, and shipping are application modules. The shared package contains common utilities and is not yet designated as an independent business module.

With the default direct-subpackages strategy, Spring Modulith may treat orders, inventory, shipping, and shared alike as modules because they are all direct subpackages of com.example.shop.

When switching to explicitly-annotated, only annotated packages become application modules. Therefore, we will annotate the three business packages and leave shared unannotated.

## 3. Annotating Module Root Packages

In Java, the standard way to annotate a package is to create a package-info.java file directly inside that package.

Create src/main/java/com/example/shop/orders/package-info.java:

~~~java
@org.springframework.modulith.ApplicationModule
package com.example.shop.orders;
~~~

Create src/main/java/com/example/shop/inventory/package-info.java:

~~~java
@org.springframework.modulith.ApplicationModule
package com.example.shop.inventory;
~~~

Create src/main/java/com/example/shop/shipping/package-info.java:

~~~java
@org.springframework.modulith.ApplicationModule
package com.example.shop.shipping;
~~~

Do not add @ApplicationModule to the shared package in this exercise. That package is not an independent business module and should not be included in the detected module list.

If you want to specify a display name for the module in documentation, you can declare the displayName attribute:

~~~java
@org.springframework.modulith.ApplicationModule(
        displayName = "Order Management"
)
package com.example.shop.orders;
~~~

displayName only aids documentation and readability. It does not replace the module's identifier in allowedDependencies.

## 4. Enabling explicitly-annotated Detection

The strategy is selected using the property:

~~~properties
spring.modulith.detection-strategy=explicitly-annotated
~~~

Spring Modulith reads this property when constructing the application module model. For test commands running in a separate JVM, ensure the property is passed to the JVM executing the tests.

Example Maven Surefire configuration in pom.xml:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <configuration>
        <systemPropertyVariables>
            <spring.modulith.detection-strategy>
                explicitly-annotated
            </spring.modulith.detection-strategy>
        </systemPropertyVariables>
    </configuration>
</plugin>
~~~

With Gradle, configure the system property for test tasks:

~~~groovy
tasks.withType(Test).configureEach {
    systemProperty(
        "spring.modulith.detection-strategy",
        "explicitly-annotated"
    )
}
~~~

If you need to enable it when running the production application, pass the property to the JVM launching the app:

~~~bash
java -Dspring.modulith.detection-strategy=explicitly-annotated -jar application.jar
~~~

In deployment environments, you can pass the system property through container or service JVM configuration. Ensure the same strategy is used everywhere the module model is constructed: architecture tests, auto-generated documentation, and runtime features.

Do not merely add the property to one test file and assume every JVM picks it up. If your build tool forks a JVM to run tests, verify that the system property is forwarded to the test process.

## 5. Checking the Detected Module List

Create a test to print the module model:

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleDetectionTests {

    @Test
    void listsExplicitlyAnnotatedModules() {
        var modules = ApplicationModules.of(Application.class);

        System.out.println(modules);
    }
}
~~~

Run the test with the explicitly-annotated property configured. The expected result is a model with three modules:

- orders
- inventory
- shipping

The shared package does not appear as a standalone application module because it is not annotated.

To assert this directly, you can look up modules by name:

~~~java
package com.example.shop;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleDetectionAssertions {

    @Test
    void detectsOnlyAnnotatedPackages() {
        var modules = ApplicationModules.of(Application.class);

        assertThat(modules.getModuleByName("orders")).isPresent();
        assertThat(modules.getModuleByName("inventory")).isPresent();
        assertThat(modules.getModuleByName("shipping")).isPresent();
        assertThat(modules.getModuleByName("shared")).isEmpty();
    }
}
~~~

This assertion snippet uses AssertJ. If your test class does not yet have AssertJ on the test classpath, use the assertion library configured by your project or inspect the model via the modules output.

Note: a package not recognized as a module does not automatically become part of another module's internals. Types in packages not assigned to any application module may fall outside the module graph checked by Spring Modulith. Therefore, never remove an annotation from a business module just to make an architecture test stop reporting errors.

## 6. Verifying Boundaries After Detection

Once the module list is confirmed, add a structure verification test:

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesApplicationModuleStructure() {
        ApplicationModules.of(Application.class).verify();
    }
}
~~~

Suppose shipping depends on the inventory API. Place the contract in the root package or an exposed named interface. For example:

~~~java
@org.springframework.modulith.NamedInterface("api")
package com.example.shop.inventory.api;
~~~

Declare the allowed dependency on the root package of shipping:

~~~java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "inventory::api"
)
package com.example.shop.shipping;
~~~

If the shipping package already has @ApplicationModule to enable detection, merge the attributes into the same annotation instead of creating two package-info.java declarations:

~~~java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "inventory::api"
)
package com.example.shop.shipping;
~~~

Then re-run verify(). The explicitly-annotated strategy determines which packages are modules; named interface and allowedDependencies rules continue to govern how modules depend on one another.

## 7. Comparing with the Default Strategy

| Criterion | direct-subpackages | explicitly-annotated |
|---|---|---|
| Module selection | Every direct subpackage of the root package | Only packages annotated with @ApplicationModule or jMolecules @Module |
| Initial setup effort | Low, if package structure is already clean | Requires annotating each module |
| Sibling utility packages | Can be detected as modules | Ignored unless annotated |
| Module list control | Based on package structure | Explicit via annotations |
| Best suited for | Applications with consistent module package conventions | Legacy codebases or apps needing explicit module selection |

The explicitly-annotated strategy is especially useful when an application has many sibling packages, not all of which represent business modules. In return, the team must maintain the annotations when creating new modules.

## 8. Using jMolecules @Module When Already Adopted

In addition to @ApplicationModule, the explicitly-annotated strategy also recognizes packages annotated with jMolecules's @Module annotation.

Example package-info.java:

~~~java
@org.jmolecules.ddd.annotation.Module
package com.example.shop.orders;
~~~

Only use this approach when the project already includes the appropriate jMolecules dependency. If the project does not use jMolecules, Spring Modulith's @ApplicationModule is the direct choice and requires no extra annotation framework.

Do not annotate the same package with multiple module annotations just to experiment. Pick one consistent declaration style for the codebase and ensure new modules follow that convention.

## 9. Handling Nested Packages

The explicitly-annotated strategy is also helpful when a large module has parts that need to be managed as nested application modules.

For example:

~~~text
com.example.shop
└── inventory
    ├── package-info.java
    ├── StockManagement.java
    └── replenishment
        ├── package-info.java
        └── ReplenishmentService.java
~~~

If package com.example.shop.inventory.replenishment is annotated with @ApplicationModule, Spring Modulith can recognize it as a nested module of inventory in versions supporting nested application modules.

Only annotate a nested package when it has distinct responsibilities and boundaries that need enforcement. Ordinary internal, persistence, adapter, or implementation packages should remain part of the parent module and stay unannotated.

## 10. Common Issues

| Symptom | Possible cause | Resolution |
|---|---|---|
| Module orders not found | Missing package-info.java or unannotated package | Annotate the root package with @ApplicationModule |
| Package shared still appears | Property not applied or test JVM uses default strategy | Check system properties in the actual JVM running tests |
| No modules detected at all | No module packages annotated or wrong root package | Annotate business packages and verify Application.class |
| New module does not appear | Forgot annotation when creating new package | Add package-info.java with @ApplicationModule |
| verify() still reports invalid dependency | Detection works, but allowedDependencies or named interface is wrong | Check module identifier, named interface, and consumer configuration |
| Test and production detect differently | Environments use different properties or classpaths | Align detection strategy and annotations in production sources |

When troubleshooting, check in order: the Application root package, system properties in the JVM, module package-info.java files, and finally dependencies and named interfaces. This separates module detection issues from dependency rule violations.

## 11. Practice Completion Checklist

- [ ] Identify the correct root package containing Application.java.
- [ ] List the business packages that should become application modules.
- [ ] Create package-info.java and annotate each package with @ApplicationModule.
- [ ] Leave utility package shared unannotated if it is not an independent module.
- [ ] Pass spring.modulith.detection-strategy=explicitly-annotated to the test JVM.
- [ ] Print ApplicationModules and confirm the module list is accurate.
- [ ] Run ApplicationModules.of(Application.class).verify().
- [ ] Verify named interfaces and allowedDependencies on consumers.
- [ ] Align the detection strategy with runtime features if production uses them.
- [ ] Document the convention: every new module must be explicitly annotated.

## 12. Extension Exercises

1. Create an analytics package alongside orders and inventory without annotating it with @ApplicationModule.
2. Run tests with direct-subpackages and record the module list.
3. Enable explicitly-annotated, annotate orders, inventory, and shipping, then re-run tests.
4. Compare the module lists across both strategies and explain why analytics does not appear in the new model.
5. Annotate analytics with @ApplicationModule and confirm the module appears after re-running.
6. Create a nested package such as inventory.replenishment, annotate it, and observe the nested module model if your Spring Modulith version supports it.
7. Temporarily remove the annotation from one business module, confirm it disappears from the model, then restore the annotation.
8. Run verify() and explain the difference between an undetected module error and a wrong-API dependency error.

The final outcome should demonstrate that the list of application modules is controlled by annotations, utility packages are not mistakenly detected, and business modules are still verified by Spring Modulith according to the desired boundaries.

## References

- [Customizing Application Module Detection – Spring Modulith Reference](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith Configuration Properties](https://docs.spring.io/spring-modulith/reference/appendix.html)
- [ApplicationModule API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html)
- [ApplicationModuleDetectionStrategy API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleDetectionStrategy.html)
