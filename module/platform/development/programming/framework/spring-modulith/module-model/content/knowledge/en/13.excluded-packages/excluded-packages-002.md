# `ApplicationModules.of()` with a Predicate to Ignore Types

`ApplicationModules.of()` has an overload that accepts an additional predicate to ignore Java types or packages when Spring Modulith analyzes the module structure. This predicate belongs to ArchUnit and has the type `DescribedPredicate<? super JavaClass>`. When the predicate matches a type, that type is excluded from the architectural inspection being created.

This feature is useful when an application has legacy compatibility classes, auto-generated code, or technical packages that fall outside the architecture you want to verify. For example, you can ignore a legacy adapter class or the entire `com.acme.shop.legacy` package when calling `ApplicationModules.of(ShopApplication.class, ignored)`.

After this lesson, you can:

- Use the `ApplicationModules.of(Class, DescribedPredicate)` overload to ignore types.
- Distinguish a predicate that selects types to ignore from a predicate that selects types to inspect.
- Ignore a specific type, a package, or a combination of multiple type groups.
- Choose the right package pattern when subpackages need to be included.
- Understand the limits of exclusion and avoid hiding real architectural violations.

## 1. The Overload Accepting a Predicate

`ApplicationModules` provides an overload that accepts the application class and a predicate:

```java
ApplicationModules.of(
        ShopApplication.class,
        JavaClass.Predicates.resideInAPackage("com.acme.shop.legacy")
).verify();
```

The first parameter is the application class used as the starting point for module discovery. The second parameter describes the `JavaClass` instances to ignore during analysis. The predicate type is ArchUnit's `DescribedPredicate<? super JavaClass>`, not `java.util.function.Predicate<Class<?>>`.

What matters is the direction of the predicate: **the predicate returns `true` for types to ignore**. For example, `resideInAPackage("com.acme.shop.legacy")` matches types belonging to that package, so those types are excluded from inspection.

```mermaid
flowchart TD
    classes["Imported Java types"] --> predicate{"Does ignored predicate match type?"}
    predicate -->|"true"| skip["Skip type from inspection"]
    predicate -->|"false"| inspect["Keep type in module model"]
    inspect --> verify["ApplicationModules.verify()"]
```

## 2. Ignoring a Specific Type

Suppose the application has a `LegacyAuditAdapter` class kept for compatibility with a legacy system. This class does not belong to the scope of module rules that the team wants to verify in the current test.

```java
package com.acme.shop.audit;

public class LegacyAuditAdapter {

    public void publish(String message) {
        // Integrate with the legacy audit system
    }
}
```

You can create the predicate using `JavaClass.Predicates.type(...)`:

```java
import com.acme.shop.ShopApplication;
import com.acme.shop.audit.LegacyAuditAdapter;
import com.tngtech.archunit.core.domain.JavaClass;
import org.springframework.modulith.core.ApplicationModules;

var ignored = JavaClass.Predicates.type(LegacyAuditAdapter.class);

var modules = ApplicationModules.of(ShopApplication.class, ignored);
modules.verify();
```

The `type(LegacyAuditAdapter.class)` predicate matches the specified type. Other types continue to be included in the analysis as normal.

If you need to ignore classes sharing the same simple name, ArchUnit also provides `JavaClass.Predicates.simpleName("LegacyAuditAdapter")`. However, this can match multiple classes across different packages. When you can reference the specific class, using `type(Class<?>)` expresses intent more clearly.

## 3. Ignoring an Entire Package

When multiple classes in a package are all outside the scope to verify, use `resideInAPackage`:

```java
var ignored = JavaClass.Predicates.resideInAPackage("com.acme.shop.legacy");

ApplicationModules.of(ShopApplication.class, ignored).verify();
```

ArchUnit uses package identifiers with syntax close to AspectJ. The following expressions have different scopes:

| Package identifier | Matching scope |
|---|---|
| `com.acme.shop.legacy` | Types directly in the `com.acme.shop.legacy` package |
| `com.acme.shop.legacy..` | Types in the `legacy` package and all subpackages |
| `..legacy..` | Types in any package containing a `legacy` segment anywhere in the package tree |

For example, if the package tree is:

```text
com.acme.shop
└── legacy
    ├── LegacyAdapter.java
    ├── persistence
    │   └── LegacyRecord.java
    └── migration
        └── ImportJob.java
```

The predicate `resideInAPackage("com.acme.shop.legacy")` only matches types directly in the `legacy` package. If you want to ignore `persistence` and `migration` as well, use:

```java
JavaClass.Predicates.resideInAPackage("com.acme.shop.legacy..");
```

Do not forget the trailing `..` in the expression when the goal is to include subpackages. Otherwise, classes in subpackages can still participate in inspection.

## 4. Combining Multiple Ignore Conditions

ArchUnit allows combining `DescribedPredicate` instances with `or()` and `and()`. For example, ignore a specific adapter class along with an entire package containing auto-generated code:

```java
import com.acme.shop.ShopApplication;
import com.acme.shop.audit.LegacyAuditAdapter;
import com.tngtech.archunit.core.domain.JavaClass;
import org.springframework.modulith.core.ApplicationModules;

var ignored = JavaClass.Predicates.type(LegacyAuditAdapter.class)
        .or(JavaClass.Predicates.resideInAPackage("com.acme.shop.generated.."));

ApplicationModules.of(ShopApplication.class, ignored).verify();
```

Here, a type is ignored if it is `LegacyAuditAdapter` **or** resides in the `com.acme.shop.generated` package or any of its subpackages.

If you want to ignore a group of types by name, you can use built-in predicates:

```java
var ignored = JavaClass.Predicates.simpleNameEndingWith("Generated")
        .or(JavaClass.Predicates.resideInAPackage("com.acme.shop.legacy.."));
```

Predicates are combined according to standard Boolean logic. `or()` fits when any single condition is enough to ignore the type; `and()` only matches when all conditions are true. Write expressions so that readers can understand the exact group of types excluded from inspection.

## 5. Using the Predicate in Architecture Tests

In a real project, group the exclusion logic into a clearly named variable and pass it when building the model:

```java
import com.acme.shop.ShopApplication;
import com.tngtech.archunit.core.domain.JavaClass;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModulesIgnoringLegacyIntegration() {
        var ignored = JavaClass.Predicates.resideInAPackage(
                "com.acme.shop.legacy.."
        );

        var modules = ApplicationModules.of(ShopApplication.class, ignored);

        modules.verify();
    }
}
```

When the test fails, violation messages focus on the types remaining after the predicate is applied. This can help separate new architectural issues from a legacy code area not yet brought into verification scope.

If the application has multiple architecture tests, you can reuse a shared predicate so the tests have the same inspection scope. Name and document the predicate after its specific business or technical reason, such as `ignoredLegacyIntegrationTypes`, rather than a generic name like `ignoreEverything`.

## 6. Exclusion Does Not Modify the Application

The predicate passed to `ApplicationModules.of()` only adjusts the architectural analysis created by that call. It does not:

- Delete classes from source code or bytecode.
- Prevent Spring Boot component scanning or bean creation.
- Change Java access modifiers or importability.
- Create a new module boundary or move a package into another module.
- Automatically apply to other `ApplicationModules.of()` calls.

For example, if `LegacyAuditAdapter` is still scanned by Spring Boot and registered as a bean, it continues to operate at runtime. The predicate only causes Spring Modulith to skip that type in the architectural model created by that overload call.

This also means exclusions can mask violations if used too broadly. If you ignore an entire business package just because of a dependency error, the test may pass while module boundaries remain broken. Only exclude types or packages that genuinely lie outside the architectural scope being verified, and document the reason clearly.

## 7. Common Mistakes

| Symptom | Cause | Solution |
|---|---|---|
| Subpackages still appear in violations | Used only `com.acme.shop.legacy`, which does not match subpackages | Use `com.acme.shop.legacy..` |
| Multiple unintended classes are ignored | Used `simpleName("Adapter")` or an overly broad name pattern | Prefer `type(SomeClass.class)` or a specific package identifier |
| Predicate does not compile | Passed `java.util.function.Predicate<Class<?>>` instead of ArchUnit's `DescribedPredicate<JavaClass>` | Use `JavaClass.Predicates` or construct an appropriate `DescribedPredicate` |
| Ignored class still appears as a bean in the Spring context | Confused Modulith exclusion with component scanning | Remember that the predicate only affects module inspection |
| Tests miss architectural errors | Exclusion covers a business package that should be verified | Narrow the predicate and review the scope of ignored types |
| Ignored in one test, still analyzed in another | Each `ApplicationModules.of()` call builds a model with its own predicate | Reuse the predicate in tests that need the same scope |

## 8. Key Takeaways

The `ApplicationModules.of(ShopApplication.class, ignored)` overload accepts an ArchUnit `DescribedPredicate<? super JavaClass>`. Whichever type or package the predicate matches is excluded from that inspection. Use `JavaClass.Predicates.type(...)` for a specific type, `resideInAPackage("...")` for a package, and append `..` to the package identifier to include subpackages. Combine conditions with `or()` or `and()` when needed. Exclusion only affects the architectural model created by that call; it does not alter application code, beans, or runtime boundaries.

## References

- [Spring Modulith Fundamentals – Excluding Packages](https://docs.spring.io/spring-modulith/reference/fundamentals.html#modules.excluding-packages)
- [ApplicationModules API – overload `of(Class, DescribedPredicate)`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
- [ArchUnit JavaClass.Predicates API](https://javadoc.io/doc/com.tngtech.archunit/archunit/latest/com/tngtech/archunit/core/domain/JavaClass.Predicates.html)
- [ArchUnit User Guide – Predicates](https://www.archunit.org/userguide/html/000_Index.html)
