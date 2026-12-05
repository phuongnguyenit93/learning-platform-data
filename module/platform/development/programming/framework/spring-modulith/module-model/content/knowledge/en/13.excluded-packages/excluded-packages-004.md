# Matching Exact Packages vs. Matching Subpackages

When Spring Modulith inspects module structure, there are sometimes technical classes or packages that do not belong to the architectural scope the team wants to verify. For example, an application may contain shared database access code, auto-generated code, or an integration package outside the business modules. Spring Modulith allows passing a predicate to exclude those classes or packages from the verification process.

The key detail is that the package pattern syntax determines the exclusion scope. The pattern `com.acme.shop.db` targets the exact package; the pattern `com.acme.shop.db..` includes that package together with all subpackages. These two forms produce different scopes and should be chosen based on the actual structure.

## 1. Excluding with a Predicate When Creating ApplicationModules

The `ApplicationModules.of(…)` API accepts an ArchUnit predicate to identify classes to exclude from module verification. You can use `JavaClass.Predicates.resideInAPackage(…)` to select classes by package:

```java
package com.acme.shop;

import com.tngtech.archunit.core.domain.JavaClass;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesApplicationModules() {
        ApplicationModules.of(
                ShopApplication.class,
                JavaClass.Predicates.resideInAPackage("com.acme.shop.db")
        ).verify();
    }
}
```

In the example, the predicate selects Java classes belonging to the `com.acme.shop.db` package. Spring Modulith excludes classes matching the predicate from the inspection scope when building and verifying the module model. The remaining classes are still checked against the application's boundary rules. Because the predicate accepts `JavaClass`, it does not exclude non-Java resources such as SQL, XML, or YAML files from the JAR or the packaging process.

This predicate does not change package locations, does not move classes into another module, and does not define a new module. It only identifies the portion of source code that does not participate in the `ApplicationModules` inspection being created.

## 2. Matching an Exact Package

A pattern without `..` at the end matches only the stated package. For example:

```java
JavaClass.Predicates.resideInAPackage("com.acme.shop.db")
```

With the following structure:

```text
com.acme.shop
└── db
    ├── DatabaseHealthCheck.java
    ├── MigrationRunner.java
    └── migration
        └── MigrationSupport.java
```

The pattern `com.acme.shop.db` matches classes located directly in the `com.acme.shop.db` package, such as `DatabaseHealthCheck` and `MigrationRunner`. It does not automatically extend to the `com.acme.shop.db.migration` subpackage.

Use exact matching when you only want to ignore classes inside one specific package while keeping subpackages in the verification scope. This is the right choice if the parent package holds technical adapters while a subpackage contains classes belonging to business boundaries that must be checked.

## 3. Matching the Main Package and All Subpackages

Append `..` to the end of the pattern to include the specified package and all subpackages:

```java
JavaClass.Predicates.resideInAPackage("com.acme.shop.db..")
```

With the same structure above, this pattern matches:

- Classes directly in `com.acme.shop.db`.
- Classes in `com.acme.shop.db.migration`.
- Classes in more deeply nested packages, for example `com.acme.shop.db.migration.internal`.

Scope illustration:

```text
com.acme.shop
└── db                         <- matched
    ├── DatabaseHealthCheck    <- excluded
    ├── MigrationRunner        <- excluded
    └── migration              <- matched
        └── internal           <- matched
            └── SqlSupport     <- excluded
```

The difference lies in the two trailing dots. `com.acme.shop.db` targets only the main package; `com.acme.shop.db..` targets the main package along with its subpackages. If the goal is to exclude the entire technical code area under `db`, the second pattern expresses that scope accurately.

## 4. Matching a Package Name at Multiple Positions

ArchUnit package patterns also support `..` at the start and in the middle of a pattern. This is useful when a structure has multiple branches that share a conventionally named package, such as `generated`.

```java
JavaClass.Predicates.resideInAPackage("..generated..")
```

The pattern above matches packages that have a segment named `generated` at any position in the package path, together with packages beneath that segment. For example:

| Package | Matches `..generated..`? | Explanation |
|---|---|---|
| `com.acme.generated` | Yes | Contains the `generated` segment |
| `com.acme.generated.client` | Yes | `generated` precedes the `client` subpackage |
| `com.acme.shop.generated.dto` | Yes | `generated` appears between segments |
| `com.acme.shop.generator.dto` | No | `generator` is not `generated` |
| `com.acme.shop.dto` | No | No `generated` segment |

This pattern is well suited when multiple different modules or root packages contain auto-generated code. However, inspect the actual list of packages before using a broad pattern, because a segment named `generated` might appear in an area of code the team still wants to verify.

## 5. Combining Pattern Selection with Package Structure

Suppose the application has the structure:

```text
com.acme.shop
├── order
│   ├── OrderService.java
│   └── generated
│       └── OrderMapperImpl.java
├── inventory
│   └── InventoryService.java
├── db
│   ├── DatabaseHealthCheck.java
│   └── migration
│       └── MigrationRunner.java
└── reporting
    └── generated
        └── ReportMapperImpl.java
```

Patterns can be chosen according to the goal:

| Goal | Pattern | Selected scope |
|---|---|---|
| Ignore only classes located directly in the `db` package | `com.acme.shop.db` | The `com.acme.shop.db` package |
| Ignore all code under `db` | `com.acme.shop.db..` | `db` and all subpackages |
| Ignore auto-generated code across multiple modules | `..generated..` | Packages containing a `generated` segment and their subpackages |

Example testing the application with all code in `db` excluded from inspection:

```java
import com.tngtech.archunit.core.domain.JavaClass;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModulesIgnoringDatabaseInfrastructure() {
        ApplicationModules.of(
                ShopApplication.class,
                JavaClass.Predicates.resideInAPackage("com.acme.shop.db..")
        ).verify();
    }
}
```

If you need to exclude `generated` packages across multiple modules, replace the pattern with `..generated..`. Do not concatenate multiple packages into an arbitrary single string; the predicate must describe a valid ArchUnit matching condition.

## 6. Avoiding Overly Broad Exclusions

Exclusion helps focus verification on source code belonging to the module model, but it also puts matched classes outside the inspection scope. If a business class is accidentally excluded, dependency or boundary violations originating from that class may disappear from verification results.

Before adding an exclusion, verify:

1. Does that package or class genuinely lie outside the architectural scope to verify?
2. Should only the main package be excluded, or its subpackages as well?
3. Could the pattern match additional business packages in another branch?
4. When the package structure changes, will the exclusion still select the intended scope?

Do not use exclusions to hide an invalid dependency between two modules. If a business class accesses an internal package of another module, the API or dependency relationship needs to be fixed. Removing the offending class from inspection only strips the test of its ability to detect that issue.

## 7. Verifying the Matching Scope Again

When changing a package pattern, verify both the cases that should match and the cases that should not. A practical approach is to list representative classes for each package in the structure, then run the architecture test and inspect which violations are still reported.

For example, if you choose `com.acme.shop.db`, make sure classes in `com.acme.shop.db.migration` still participate in inspection. If you choose `com.acme.shop.db..`, make sure both the `db` package and its subpackages remain outside inspection. With `..generated..`, confirm that `generated` packages in multiple positions are selected while similarly named packages such as `generator` are still checked.

Matcher syntax can be tested independently with ArchUnit's `PackageMatcher` when you need to validate a complex rule. Even when testing the matcher separately, the final result still needs to be confirmed through the application's `ApplicationModules` test because that is where the exclusion predicate is actually applied.

## 8. Self-Check Exercise

Given the following packages:

```text
com.acme.shop.db
com.acme.shop.db.migration
com.acme.shop.order.generated
com.acme.shop.reporting.generated.dto
com.acme.shop.order.generator
```

Identify which packages are matched by each pattern:

1. `com.acme.shop.db`
2. `com.acme.shop.db..`
3. `..generated..`

Then choose the appropriate patterns if the requirement is to exclude all code under `db` and all packages named `generated` across modules, while keeping `generator` within the verification scope.

Once finished, you should be able to explain the difference between matching an exact package, matching a main package together with its subpackages, and matching a package name segment at multiple positions. Understanding pattern scope accurately keeps exclusions intentional and keeps Spring Modulith architectural verification trustworthy.
