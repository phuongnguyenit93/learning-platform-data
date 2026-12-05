# Discovering Modules with `ApplicationModules.of`

## Learning Objectives

After this lesson, you will be able to:

1. Use `ApplicationModules.of(...)` to create a model of application modules in a Spring Modulith application.
2. List detected modules, read their identifiers, display names, base packages, and direct dependencies.
3. Look up a module by **name**, **Java type**, or **package** to determine exactly which boundary a component belongs to.
4. Distinguish between **structural discovery** and **architectural boundary verification** using `verify()`.
5. Write JUnit tests to catch discrepancies in module structure early and integrate them into the CI quality gate.

This lesson belongs to the **ApplicationModules** section of the **SPRING_MODULITH_VERIFICATION_TESTING** track. In a system with multiple business areas, modeling and inspecting modules is the prerequisite for checking dependency rules before moving deeper into `@ApplicationModuleTest`, events, and integration testing.

## 1. What Does Module Discovery Mean?

Spring Modulith uses package organization and configuration metadata to identify an application's **application modules**. The `org.springframework.modulith.core.ApplicationModules` class provides a programmatic interface for exploring that structure.

```java
ApplicationModules modules = ApplicationModules.of(CampusApplication.class);
```

This call instructs Spring Modulith to analyze the Java types within the application's scope and build a model of modules and the relationships between them. It **does not start the Spring Boot application**, open a database connection, or publish events.

Three questions to answer during discovery:

| Question | Corresponding Operation |
| --- | --- |
| Which modules does the application have? | Iterate over `ApplicationModules` using `forEach` or `stream()` |
| Which module does a class or package belong to? | `getModuleByType(...)` and `getModuleForPackage(...)` |
| Which modules does a module depend on? | Obtain an `ApplicationModule`, then read `getDirectDependencies(modules)` |

The discovery result reflects **the compiled source structure on the classpath**. It does not guarantee that all architectural rules are satisfied: detecting violations requires a separate `verify()` step.

## 2. Running Example: Course Management Platform

Suppose a project has the root package `com.example.campus` and three business areas:

```text
src/main/java/com/example/campus/
├── CampusApplication.java
├── courses/
│   ├── CourseCatalog.java
│   └── internal/
│       ├── CourseService.java
│       └── CourseRepository.java
├── enrollment/
│   ├── EnrollmentManagement.java
│   └── internal/
│       └── EnrollmentService.java
└── notifications/
    ├── NotificationManagement.java
    └── internal/
        └── EmailNotificationService.java
```

`CampusApplication` resides in the root package:

```java
package com.example.campus;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class CampusApplication {

    public static void main(String[] args) {
        SpringApplication.run(CampusApplication.class, args);
    }
}
```

With the default module detection mechanism, the direct sub-packages `courses`, `enrollment`, and `notifications` are treated as three modules. The `courses.internal` package is internal to `courses`, not a sibling module.

```mermaid
flowchart TD
    R["com.example.campus<br/>CampusApplication"] --> C["courses"]
    R --> E["enrollment"]
    R --> N["notifications"]
    C --> CI["courses.internal"]
    E --> EI["enrollment.internal"]
    N --> NI["notifications.internal"]
```

Types placed directly in a module package such as `CourseCatalog` typically belong to the default public API; types in `internal` are implementation details. If you want to expose a sub-package to the public surface, the project must intentionally configure a *named interface*.

**Note:** Keep business areas in top-level packages following this structure. If you place all three under `com.example.campus.business`, the default detection mechanism may recognize `business` as one large module; if you choose an entry-point class nested deep inside `courses`, the discovery scope may be narrowed.

## 3. Creating the Model with `ApplicationModules.of(...)`

### Approach 1: Starting from the Application Class

This is the approach commonly used in architecture tests:

```java
package com.example.campus;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleDiscoveryTests {

    @Test
    void listModules() {
        ApplicationModules modules =
                ApplicationModules.of(CampusApplication.class);

        modules.forEach(System.out::println);
    }
}
```

Spring Modulith determines the starting point from `CampusApplication`'s package. When this class carries corresponding modulith configuration metadata, initializing with `Class` also allows the library to inspect that configuration.

The `System.out::println` output typically displays information such as module identifiers, packages, exposed interfaces, and dependencies. **The `toString()` format is a library detail**; you should not write tests that assert against the full string output.

### Approach 2: Starting from a Package Name

When you do not want to reference the application class directly, you can use:

```java
ApplicationModules modules =
        ApplicationModules.of("com.example.campus");
```

The `of(String)` overload takes a package name to begin discovery. Both approaches may produce equivalent results under default configuration, but **you should not assume they are equivalent in every project**: passing the application class allows reading modulith configuration placed on that class.

**Practical recommendation:** Within the same architecture test suite, choose one consistent entry point and always inspect the actual module list before drawing conclusions.

## 4. Iterating Over the Module List and Reading Metadata

`ApplicationModules` implements `Iterable<ApplicationModule>` and provides a `stream()` method. A JUnit example to print core details:

```java
package com.example.campus;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleDiscoveryTests {

    @Test
    void printModuleInventory() {
        ApplicationModules modules =
                ApplicationModules.of(CampusApplication.class);

        modules.forEach(module -> {
            System.out.println("ID: " + module.getIdentifier());
            System.out.println("Display name: " + module.getDisplayName());
            System.out.println("Base package: " + module.getBasePackage());
            System.out.println("---");
        });
    }
}
```

In this example:

- `getIdentifier()`: the logical identifier of the module, used for lookups and inter-module relationships.
- `getDisplayName()`: the display name, which can be customized via module configuration.
- `getBasePackage()`: the base package owned by the module.

`getIdentifier()` has been available since **Spring Modulith 1.3**; if the project uses an older version, consult the version-specific API instead of copying the example verbatim. Do not use the display name in place of the identifier in lookup calls.

You can use `stream()` to obtain a list of identifiers that is more stable than the `toString()` string:

```java
import java.util.List;
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules =
        ApplicationModules.of(CampusApplication.class);

List<String> moduleIds = modules.stream()
        .map(module -> module.getIdentifier().toString())
        .sorted()
        .toList();

System.out.println(moduleIds);
```

For example, with the package tree under consideration, the expected list is `[courses, enrollment, notifications]` when the project has no custom detection or identifier overrides.

## 5. Looking Up a Specific Module

In a large project, simply printing all modules is not enough. Lookup APIs help trace a type or package back to the business boundary that contains it.

### Lookup by Logical Name

```java
ApplicationModules modules =
        ApplicationModules.of(CampusApplication.class);

var enrollment = modules.getModuleByName("enrollment")
        .orElseThrow(() ->
                new IllegalStateException("Module enrollment not found"));

System.out.println(enrollment.getBasePackage());
```

`getModuleByName(String)` returns `Optional<ApplicationModule>`. The name passed in must be the logical identifier recognized by Spring Modulith, which does not necessarily match `getDisplayName()`. Therefore, `orElseThrow` is useful for tests requiring that the module must exist.

### Lookup by Java Type

Suppose `CourseCatalog` is a public interface located directly in `com.example.campus.courses`:

```java
package com.example.campus.courses;

public interface CourseCatalog {
    boolean exists(String courseCode);
}
```

You can find the module that owns this interface:

```java
import com.example.campus.courses.CourseCatalog;

var owner = modules.getModuleByType(CourseCatalog.class)
        .orElseThrow();

System.out.println(owner.getIdentifier()); // courses
```

Lookup by type answers the question: "**Which module is Spring Modulith currently assigning this class/interface to?**". It is useful when refactoring code or investigating why a dependency is considered to cross a module boundary.

### Lookup by Package

```java
var owner = modules.getModuleForPackage(
        "com.example.campus.enrollment.internal"
).orElseThrow();

System.out.println(owner.getIdentifier()); // enrollment
```

The `enrollment.internal` package sits inside `enrollment`, so the expected result is the `enrollment` module, not a new `internal` module.

| API | Input | Result |
| --- | --- | --- |
| `getModuleByName("courses")` | Logical identifier of the module | `Optional<ApplicationModule>` |
| `getModuleByType(CourseCatalog.class)` | Specific Java type | The module owning that type, if detected |
| `getModuleForPackage("com.example.campus.enrollment.internal")` | Package name | The module containing that package, if within model scope |
| `stream()` / `forEach(...)` | No lookup key needed | Iterate over all detected modules |

If a method returns `Optional.empty()`, do not immediately assume the source code does not exist. Check whether the class has been compiled, whether it is within the analyzed package scope, and whether module detection configuration excludes or alters boundaries.

## 6. Inspecting Dependencies Between Modules

Suppose `enrollment.internal.EnrollmentService` uses `courses.CourseCatalog`. Then code in the `enrollment` module has a **static dependency** on `courses`'s API.

```java
package com.example.campus.enrollment.internal;

import com.example.campus.courses.CourseCatalog;

class EnrollmentService {

    private final CourseCatalog courseCatalog;

    EnrollmentService(CourseCatalog courseCatalog) {
        this.courseCatalog = courseCatalog;
    }

    boolean canEnroll(String courseCode) {
        return courseCatalog.exists(courseCode);
    }
}
```

After `ApplicationModules.of(...)` analyzes the code, you can read the direct dependencies of `enrollment`:

```java
ApplicationModules modules =
        ApplicationModules.of(CampusApplication.class);

var enrollment = modules.getModuleByName("enrollment")
        .orElseThrow();

System.out.println(enrollment.getDirectDependencies(modules));
```

In Spring Modulith versions providing the `getDirectDependencies(...)` API, the result describes dependencies detected from `enrollment` to other modules, including `courses` if the reference above exists. You should not rely on the string formatting of the returned object for automated comparisons.

```mermaid
flowchart LR
    EN["enrollment"] -->|"uses CourseCatalog"| CO["courses"]
    NO["notifications"]
```

You should distinguish between:

- **Direct dependency:** code in module A references a type in module B.
- **Indirect (transitive) dependency:** A depends on B, and B depends on C, so there is a path A → B → C even though A does not necessarily reference C directly.
- **Runtime interaction:** two modules communicate via events or integration mechanisms at runtime. Observing static dependencies does not prove that runtime interaction flows work properly.

Each arrow in the dependency diagram helps evaluate the direction of business communication. When the `enrollment` module starts importing `courses.internal.CourseRepository`, the arrow still points to `courses`, but that relationship now enters an **internal part**, so it must be caught during the architectural verification step.

## 7. Turning Discovery Results into Repeatable Tests

Printing the module list supports manual inspection; a test with explicit assertions catches when refactoring accidentally alters the structure.

```java
package com.example.campus;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Set;
import java.util.stream.Collectors;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleInventoryTests {

    @Test
    void discoverExpectedModules() {
        ApplicationModules modules =
                ApplicationModules.of(CampusApplication.class);

        Set<String> moduleIds = modules.stream()
                .map(module -> module.getIdentifier().toString())
                .collect(Collectors.toSet());

        assertEquals(
                Set.of("courses", "enrollment", "notifications"),
                moduleIds
        );

        assertTrue(modules.getModuleByName("courses").isPresent());
    }
}
```

In this example, the test requires the application to currently have **exactly three modules**. That assertion is useful when module boundaries are a team-agreed architectural contract. If the project frequently adds new modules, you can assert only mandatory modules and check appropriate conditions to avoid overly brittle tests.

### Putting Boundary Checks into the Same Quality Gate

```java
package com.example.campus;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void moduleDependenciesMustBeValid() {
        ApplicationModules.of(CampusApplication.class).verify();
    }
}
```

`verify()` checks rules such as cyclic dependencies, access from one module to another module's internal types, and declared `allowedDependencies` constraints. If a violation is found, the test fails. This is the **verification** step, whereas `of(...)`, `stream()`, and the `getModule...` methods in earlier sections are primarily the **discovery** step.

`@SpringBootTest` is not required to run the structural test above. It does not replace `@ApplicationModuleTest` (module-scoped Spring context testing), event testing, database integration testing, or end-to-end testing.

For a project with JUnit and Spring Modulith test dependencies configured, CI can run:

```bash
./gradlew test
```

or with Maven:

```bash
./mvnw test
```

No commands need to be executed when merely reading this lesson; they are instructions for learners to practice in a configured project environment.

## 8. Diagnosing Unexpected Discovery Results

| Symptom | Common Cause | How to Check |
| --- | --- | --- |
| Missing `notifications` module | Package is outside the analyzed scope or organized at the wrong level | Check the root package, the location of the class passed to `of(...)`, and detection configuration |
| Only one `business` module exists | `courses`, `enrollment`, `notifications` are nested under `business` | Check how top-level packages map to modules |
| `getModuleByName("Courses")` returns empty | Wrong identifier used or confused with display name | Print `getIdentifier()` to determine the actual logical name |
| Cannot find the module for a class | Type is outside the scan area, not on the classpath, or excluded | Verify package path and class import scope |
| Inventory test suddenly fails after refactoring | A package was moved to another level, creating/removing a module | Reprint the ID list and inspect package tree changes |
| Inventory is correct, but `verify()` fails | Modules exist with expected names but have invalid dependencies | Inspect dependency relationships and imports targeting `internal` |
| `verify()` passes, but event handling still fails | Static architecture checks do not verify runtime behavior | Add `@ApplicationModuleTest` and appropriate integration tests |

**Best practice:** Separate the model printing/discovery step from assertions and `verify()` when diagnosing issues. Only include module name assertions in CI if the module structure is an intentional architectural requirement; otherwise, prioritize checking constraints with business meaning.

## 9. Hands-On Exercise

**Context:** You are introducing an architectural quality gate to the course management application. The team wants to ensure `courses`, `enrollment`, and `notifications` are recognized properly and reduce the risk of accidentally accessing internal parts.

**Tasks:**

1. Create the three module packages matching the directory tree in section 2, each containing at least one Java type.
2. Write `ModuleDiscoveryTests` using `ApplicationModules.of(CampusApplication.class)`; print each module's ID, display name, and base package.
3. Look up `courses` with `getModuleByName` and `CourseCatalog.class` with `getModuleByType`; confirm both point to the same module.
4. Look up `com.example.campus.enrollment.internal` with `getModuleForPackage`; explain why the result is not a separate module.
5. Add a reference from `EnrollmentService` to `CourseCatalog`, and inspect the dependency using `getDirectDependencies(modules)`.
6. Write a `verify()` test. On a practice branch, try replacing the reference with a type in `courses.internal`, read the violation, and then fix it using the public API.
7. Add the test to the project's test command and observe the build status when a violation exists.

**Completion Criteria:**

- Be able to explain both ways of initializing `ApplicationModules.of(Class)` and `ApplicationModules.of(String)`.
- Be able to find the module owning a specific type or package.
- Distinguish between module identifier, display name, base package, and direct dependencies.
- Know that an **inventory test** checks discovery results, while an **architecture test** with `verify()` checks architectural constraints.

## 10. Self-Check Questions

1. Why should you not choose a class in `courses.internal` as the default input for `ApplicationModules.of(...)` when you want to discover the entire application?
2. When `getModuleByType(CourseCatalog.class)` returns `courses`, does that confirm `enrollment` is allowed to access every type in `courses.internal`? Why or why not?
3. How does the difference between the display name from `getDisplayName()` and the logical identifier from `getIdentifier()` affect `getModuleByName(...)`?
4. Is a test that only calls `modules.forEach(System.out::println)` guaranteed to fail when a cyclic dependency appears?
5. Why does architectural verification with `verify()` still need to be complemented by `@ApplicationModuleTest` and database/event tests as the system grows?

## Summary

`ApplicationModules.of(...)` is the starting point for **discovering** the module map that Spring Modulith recognizes from source code. Use `forEach` or `stream()` to build an inventory; use `getModuleByName`, `getModuleByType`, and `getModuleForPackage` to find where each component belongs; use `getDirectDependencies(modules)` to inspect direct relationships. Once you confirm that the discovered model matches the design, call `verify()` in JUnit/CI to prevent invalid dependencies and architectural boundary regressions.

### References

- [Spring Modulith — ApplicationModules API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
- [Spring Modulith — ApplicationModule API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModule.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
