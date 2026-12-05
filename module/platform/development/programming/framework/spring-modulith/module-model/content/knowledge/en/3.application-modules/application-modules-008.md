# Comparator for Sorting Types by Dependency Relationship

When analyzing a Spring Modulith application, listing classes alphabetically by name usually does not reveal the dependency structure between them. One class may use a class from another module, and that relationship forms a dependency graph. `ApplicationModules` provides `getComparator()` to obtain a comparator that sorts `JavaClass` instances according to the dependency relationships discovered by the module model.

This comparator is useful when generating architectural reports, presenting types in dependency order, or supporting source code analysis tools. You can pass it directly to the Java Stream API's `sorted(...)` instead of writing a package or class name comparison algorithm yourself.

## 1. Why Sort Types by Dependency?

Suppose a sales application has three modules:

```text
com.acme.shop
├── order
│   ├── OrderService.java
│   └── OrderRepository.java
├── inventory
│   ├── StockAvailability.java
│   └── StockRepository.java
└── customer
    └── CustomerProfile.java
```

Here, `OrderService` uses `StockAvailability` to check stock availability. The dependency model can be represented as follows:

```mermaid
flowchart LR
    order["order<br/>OrderService"] --> inventory["inventory<br/>StockAvailability"]
    customer["customer<br/>CustomerProfile"]
```

If you only sort types by name, the result reflects lexicographical order. It does not reflect the relationship between `OrderService` and `StockAvailability`. When you need to examine the dependency structure, use the comparator from `ApplicationModules` so the ordering is determined based on the architectural model.

## 2. Obtaining the Comparator from ApplicationModules

First, create the model from the Spring Boot application class:

```java
package com.acme.shop;

import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {
}
```

Then retrieve the comparator from `ApplicationModules`:

```java
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
var comparator = modules.getComparator();
```

`getComparator()` provides a `Comparator<JavaClass>`. This comparator uses dependency information in the `ApplicationModules` model to compare types. It can be passed to Java sorting APIs such as `Stream.sorted(Comparator)` or `List.sort(Comparator)`.

It is important that the comparator comes from the same model that discovered the application. That way, type ordering is evaluated in the context of the application modules and their dependency relationships.

## 3. Sorting Types Across the Entire Application

Each `ApplicationModule` exposes the set of types it contains. You can iterate over the modules, collect the `JavaClass` instances, and sort them using the model's comparator:

```java
import com.tngtech.archunit.core.domain.JavaClass;
import java.util.List;
import java.util.stream.Collectors;
import org.springframework.modulith.core.ApplicationModules;

class DependencyOrderedTypes {

    List<JavaClass> findTypesInDependencyOrder() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        return modules.stream()
                .flatMap(module -> module.getClasses().stream())
                .sorted(modules.getComparator())
                .collect(Collectors.toList());
    }
}
```

This snippet performs three steps:

1. `modules.stream()` iterates over the discovered application modules.
2. `module.getClasses().stream()` extracts the types belonging to each module and flattens them into a single stream.
3. `sorted(modules.getComparator())` sorts the types according to the dependency relationships in the model.

The result is a sorted list of `JavaClass` instances. You can iterate over the list to print their fully qualified names:

```java
findTypesInDependencyOrder().forEach(type ->
        System.out.println(type.getName())
);
```

`JavaClass` is the type model provided by ArchUnit, which Spring Modulith uses to analyze source code structure. It is not the JVM's `java.lang.Class` object.

## 4. Using the Comparator with an Existing List of Types

If you already have a list of `JavaClass` instances, you can sort that list directly:

```java
import com.tngtech.archunit.core.domain.JavaClass;
import java.util.ArrayList;
import java.util.List;
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

List<JavaClass> types = new ArrayList<>(
        modules.getModuleByName("order").getClasses().stream().toList()
);

types.sort(modules.getComparator());
```

In this example, the list only contains types from the `order` module. The comparator is still obtained from the application-wide model, because types in `order` can reference APIs of other modules. If you want to sort types belonging to multiple modules, combine the type sets before calling `sort` as shown in the previous section.

If your project uses a Java version prior to `Stream.toList()`, replace it with `collect(Collectors.toList())`. This only changes how the list is created; the comparator and dependency model remain unchanged.

## 5. What Does the Comparator Do and Not Do?

`Comparator` defines how to compare two elements so a sorting API can place them in an appropriate order. With the `ApplicationModules` comparator, the comparison basis is the dependency relationship between types in the module model.

| Component | Role |
|---|---|
| `ApplicationModules` | Discovers modules and builds the dependency model |
| `ApplicationModules.getComparator()` | Provides a comparison rule for `JavaClass` based on the dependency model |
| `Stream.sorted(...)` or `List.sort(...)` | Applies the comparator to produce an ordering |
| `ApplicationModules.verify()` | Checks architectural rules and violations |

The comparator only determines order when sorting. It does not modify code, does not create dependency relationships, does not alter modules, and does not validate that the architecture is valid on its own. Verification still must be performed with `verify()`.

For types with no direct or transitive dependency relationship, do not interpret their relative positions in the result as a business order. If a report needs a secondary criterion such as class name, apply a secondary tie-breaker rule after clearly defining the requirement and without losing the meaning of the architectural comparator.

## 6. Distinguishing Dependency Order from Lexicographical Order

The two sorting approaches answer two different questions:

```java
// Sort by the fully qualified name of the type.
types.sort((left, right) -> left.getName().compareTo(right.getName()));

// Sort by dependency relationships in the Spring Modulith model.
types.sort(modules.getComparator());
```

Sorting by name helps with searching or producing a deterministic lexicographical list. Sorting with the `ApplicationModules` comparator helps examine architectural relationships. Do not replace the dependency comparator with `compareTo()` on package names when the goal is representing dependency relationships.

If both criteria are needed, determine which criterion is primary. Any combined secondary comparator must be designed carefully so it does not conflict with the dependency order provided by the model.

## 7. Verifying the Model Before Using the Results

The comparator is only meaningful when `ApplicationModules` has discovered the intended application scope. Verify the model using `verify()` in an architecture test:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleStructure() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        modules.verify();
    }
}
```

When violations occur, inspect the source module, target module, and involved type. Check whether the referenced type belongs to the target module's public API and whether that dependency is permitted by architectural metadata.

Some notes for usage:

- Create the comparator from the same `ApplicationModules` instance used to retrieve the types.
- Only sort types belonging to the discovered model; types outside the application scope lack full context in this comparator.
- Use `JavaClass` when working with types in the ArchUnit model.
- Do not interpret the ordering between independent types as a dependency relationship.
- Use `verify()` to check architectural rules; sorting does not replace verification.

## 8. Practice Exercise

For the `com.acme.shop` application, suppose `order` depends on the `StockAvailability` API of `inventory`, and `customer` is independent of the other two modules.

1. Create `ApplicationModules` from `ShopApplication.class`.
2. Iterate through the modules and collect types using `module.getClasses()`.
3. Sort the list of types using `modules.getComparator()`.
4. Print the fully qualified names of the types in the resulting order.
5. Make a copy of the list and sort by fully qualified name using `JavaClass.getName()` to compare the two results.
6. Explain which information is conveyed by the dependency comparator and which information is conveyed only by lexicographical order.
7. Run `modules.verify()` to check the architectural rules of the model.

After the exercise, answer: why should the comparator come from `ApplicationModules`, and why does successfully sorting types not prove that all dependencies in the application are valid?

## 9. Takeaways

- `ApplicationModules.getComparator()` provides a comparator to sort `JavaClass` instances according to the module model's dependency relationships.
- You can collect types from `ApplicationModule.getClasses()` and use `Stream.sorted(...)` or `List.sort(...)`.
- `JavaClass` is an ArchUnit type model, not `java.lang.Class`.
- Dependency comparators and lexicographical sorting serve different purposes.
- The ordering between independent types should not be interpreted as a dependency relationship.
- The comparator only sorts; `ApplicationModules.verify()` performs the architectural rule checks.

When using the comparator provided by Spring Modulith, you can present types according to the dependency relationships discovered by the model, supporting reading, reporting, and modular monolith architecture analysis.
