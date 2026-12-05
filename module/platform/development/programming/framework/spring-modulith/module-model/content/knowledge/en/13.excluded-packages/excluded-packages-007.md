# The Risk of Masking Violations with Overly Broad Exclusions

Spring Modulith allows excluding certain Java classes or packages from Application Module structure verification. This feature is useful when a portion of the codebase genuinely lies outside the architectural scope to verify. However, if you use an overly broad matcher, business classes or internal packages can also disappear from the analysis model. In that situation, **ApplicationModules.verify() may succeed because it no longer sees the offending code**, rather than because the dependency was actually fixed.

This lesson explains the exclusion mechanism, how to read package matcher syntax, the risks of excluding too much source code, and how to keep the exclusion scope small and verifiable.

## 1. How Does Exclusion Affect Inspection?

Normally, you build the model and verify module structure like this:

~~~java
ApplicationModules.of(ShopApplication.class).verify();
~~~

If you need to skip specific classes or packages, Spring Modulith lets you pass an additional predicate to an overload of **ApplicationModules.of(…)**:

~~~java
import com.tngtech.archunit.core.domain.JavaClass;
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(
    ShopApplication.class,
    JavaClass.Predicates.resideInAPackage("com.acme.shop.legacybridge")
);

modules.verify();
~~~

The second parameter is a **DescribedPredicate** on **JavaClass**. The predicate specifies the types or packages to skip in the verification model. Spring Modulith uses the filtered model to analyze modules and run verification.

Exclusion does not delete files, modify imports, alter the classpath, or change Spring Boot component scanning. It only affects what is included in the inspection created by that specific **ApplicationModules.of(…)** call.

Therefore, a test using exclusion is answering the question: "Does the remaining source code after applying the filter comply with module rules?" It no longer fully answers the question: "Does the entire application codebase comply with module rules?"

## 2. Understanding Package Matcher Syntax Accurately

Spring Modulith uses ArchUnit's package matcher. Several key patterns:

| Pattern | Matching scope |
|---|---|
| **com.acme.shop.legacybridge** | Only that exact package |
| **com.acme.shop.legacybridge..** | That package and all subpackages |
| **..legacybridge..** | The **legacybridge** segment at any position in the package name |
| **com.acme.shop..** | All packages under the application root |

For example, the package matcher:

~~~java
JavaClass.Predicates.resideInAPackage("com.acme.shop.legacybridge")
~~~

targets the exact package. If you need to skip subpackages such as **legacybridge.http** or **legacybridge.persistence** as well, use:

~~~java
JavaClass.Predicates.resideInAPackage("com.acme.shop.legacybridge..")
~~~

The trailing two dots represent zero or more subsequent package levels. Thus, this matcher covers the root **legacybridge** package and the subpackages beneath it.

The **..legacybridge..** pattern is considerably broader. It can match **com.acme.shop.legacybridge**, but it can also match **com.acme.shop.orders.legacybridge** or a **legacybridge** package in another branch. Use this pattern only when you truly want to exclude every package with that segment at any position.

## 3. Why Do Overly Broad Exclusions Mask Violations?

Spring Modulith analyzes types and the references between them to build the module model. When a predicate excludes a group of types from inspection, those types no longer participate fully in the verified model.

This can hide several kinds of violations:

- A module is importing a repository or entity belonging to an internal package of another module.
- A module has an outgoing dependency not listed in **allowedDependencies**.
- An edge in the dependency graph disappears because the class making the reference was excluded.
- A module retains only part of its types in the model, causing the dependency graph to no longer reflect the full real structure.

For example, suppose the application has the structure:

~~~text
com.acme.shop
├── orders
│   ├── OrderManagement.java
│   └── internal
│       └── OrderRepository.java
├── inventory
│   └── InventoryService.java
└── payments
    └── PaymentService.java
~~~

If **InventoryService** directly imports **orders.internal.OrderRepository**, that is a reference into an internal package of the **orders** module. However, if the test excludes all packages named **internal**, the relevant types may no longer be checked as before. A PASS result in that case does not prove that **inventory** has switched to using a public API.

The risk is even greater if the consumer's package is excluded. For example, excluding all of **inventory..** can make the very class making the unauthorized reference disappear. Verification cannot report a violation from a class that has been excluded from the model.

## 4. Examples of Broad Exclusions and Their Consequences

Suppose the team wants to temporarily skip a legacy adapter in the **orders** module. A dangerous way to write it is:

~~~java
ApplicationModules modules = ApplicationModules.of(
    ShopApplication.class,
    JavaClass.Predicates.resideInAPackage("..internal..")
);

modules.verify();
~~~

The **..internal..** matcher does not only skip the legacy adapter. It can exclude the internal packages of many modules:

~~~text
orders.internal
inventory.internal
payments.internal
customers.internal
~~~

This is usually where repositories, entities, adapters, and classes reside that module rules must protect from external access. Excluding all of those packages can erase evidence of unauthorized imports that verification needs to catch.

An even more dangerous matcher:

~~~java
JavaClass.Predicates.resideInAPackage("com.acme.shop..")
~~~

This pattern can exclude nearly all source code under the application root. The test then no longer checks the application's architecture in its intended sense.

## 5. Using a Narrow Exclusion for an Intentional Package

If a package genuinely needs to be skipped temporarily, specify that exact package by its full name:

~~~java
import com.tngtech.archunit.core.domain.JavaClass;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @org.junit.jupiter.api.Test
    void verifiesModulesIgnoringOnlyLegacyBridge() {
        ApplicationModules modules = ApplicationModules.of(
            ShopApplication.class,
            JavaClass.Predicates.resideInAPackage(
                "com.acme.shop.legacybridge.."
            )
        );

        modules.verify();
    }
}
~~~

In the example, only the **com.acme.shop.legacybridge** branch and its subpackages are excluded. Business modules such as **orders**, **inventory**, and **payments** remain in the verification model.

Use this scope only if **legacybridge** genuinely lies outside the module boundaries to protect and skipping it has been intentionally accepted. If the package contains business logic or is a module that other modules depend on, redesign the boundaries or API instead of excluding it from inspection.

## 6. Distinguishing Exclusion from Other Configuration Mechanisms

Exclusion is often confused with module detection, Named Interfaces, or allowed dependencies. These mechanisms serve different purposes:

| Mechanism | What does it change? | Question to answer |
|---|---|---|
| Exclusion in **ApplicationModules.of(…)** | Which types/packages are included in inspection | Is there any source code genuinely outside the verification scope? |
| **ApplicationModuleDetectionStrategy** | Which packages are selected as module base packages | Which packages are an Application Module? |
| **@NamedInterface** | Which subpackages are exposed as additional APIs | Which contracts are other modules allowed to use? |
| **allowedDependencies** | Which modules/interfaces a consuming module may depend on | Whom is the consumer allowed to depend on? |
| **Type.OPEN** | Exposure level of a module's internal types | Is it necessary to relax boundaries for a legacy module? |

If a technical package is mistakenly detected as a module, review the package layout or detection strategy. If a consumer needs to use a contract, expose an API or Named Interface. If a dependency is not permitted, fix the dependency direction or add an intentional allowlist entry. Exclusion should not be used as a substitute for those design decisions.

## 7. Verifying That Key Types Remain in the Model

One safeguard is to write assertions for business types that must always be verified. For example:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import com.acme.shop.inventory.InventoryService;
import com.acme.shop.orders.internal.Order;
import com.acme.shop.orders.internal.OrderRepository;
import com.tngtech.archunit.core.domain.JavaClass;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void keepsBusinessTypesInsideTheInspection() {
        ApplicationModules modules = ApplicationModules.of(
            ShopApplication.class,
            JavaClass.Predicates.resideInAPackage(
                "com.acme.shop.legacybridge.."
            )
        );

        assertThat(modules.contains(InventoryService.class)).isTrue();
        assertThat(modules.contains(Order.class)).isTrue();
        assertThat(modules.contains(OrderRepository.class)).isTrue();

        modules.verify();
    }
}
~~~

These assertions confirm that critical types remain in the model. If a matcher change accidentally expands the exclusion scope to **orders** or **inventory**, the test will fail before a verification result is misread as a PASS.

In a real test, pick a few representative types for each important module and the internal packages that the architecture must protect. You do not need to list every class, but there should be enough checkpoints to detect if the filter accidentally excluded a module.

## 8. Naming and Documenting the Rationale for Exclusion

A valid exclusion still needs an explanation. Clearly document:

- Which packages or class groups are excluded.
- Why they do not belong to the architectural scope being verified.
- Who owns that source code.
- Whether the exclusion is a long-term exception or a transitional measure.
- What conditions allow removing the exclusion in the future.

For example, an adapter package being migrated from a legacy application can be temporarily skipped in an architecture test. Once the adapter is moved into its owning module or replaced by a public API, remove the predicate and let verification inspect that source code again.

Do not set an overly broad matcher simply because a test is failing. Before adding an exclusion, read the reported types and dependencies to identify the actual violation, then choose the corresponding fix.

## 9. Process When Verification Reports a Violation

When **ApplicationModules.verify()** fails, follow this order:

1. Read the full package and type names stated in the violation message.
2. Identify the module owning the referenced type and the module making the reference.
3. Check whether the type belongs to an exposed API package or Named Interface.
4. Check whether the consuming module declares appropriate **allowedDependencies**.
5. If the type genuinely lies outside the architectural model, identify one specific package to exclude and document the reason clearly.
6. After adding the exclusion, verify that critical business types still remain in the model.
7. Re-run verification and review the matcher to ensure no other module was accidentally excluded.

If the error comes from importing into an internal package, the sustainable solution is usually moving the consumer to a public API. If the error comes from a disallowed dependency, review the contracts and dependency list. Only omit from inspection when the type genuinely lies outside the architectural scope to protect.

## 10. Checklist for a Safe Exclusion

- [ ] The predicate targets a specific package or class by full name.
- [ ] Global wildcards such as **..internal..** or **..common..** are not used unless the scope to exclude has been proven.
- [ ] Business modules or consumers that could create violations are not excluded.
- [ ] Important types are still verified via **modules.contains(…)**.
- [ ] The rationale and owner of the exclusion are documented.
- [ ] A plan exists to review and remove the exclusion if it is a transitional exception.
- [ ] Verification still runs over the majority of the module model the team wants to protect.

A good exclusion has a small scope, a clear rationale, and can be removed. An overly broad exclusion reduces the value of verification because it can eliminate the very classes and dependencies the architecture needs to observe. Keep the inspection model as close to the real source code as possible so verification results accurately reflect module boundary quality.

## References

- [Spring Modulith Reference — Fundamentals, Excluding Packages](https://docs.spring.io/spring-modulith/reference/fundamentals.html): how to pass a predicate to **ApplicationModules.of(…)** and package scope examples.
- [Spring Modulith Javadoc — ApplicationModules](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html): the **of(Class, DescribedPredicate)** overload and inspection model.
- [ArchUnit — PackageMatcher](https://github.com/TNG/ArchUnit/blob/main/archunit/src/main/java/com/tngtech/archunit/core/domain/PackageMatcher.java): syntax for **\***, **..**, and how package matching works.
