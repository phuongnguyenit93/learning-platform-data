# Iterating Over ApplicationModule with Streams

When you need to inspect the structure of a modular monolith, you often want to list modules, look up a module by name, filter a group of modules, or generate a report on the architectural model. Spring Modulith represents that structure with `ApplicationModules` and individual `ApplicationModule` elements. You can iterate over the module set using the Java Stream API to perform these operations in a clear pipeline.

Within the scope of **SPRING_MODULITH_MODULE_MODEL**, `ApplicationModules` helps identify business boundaries, public APIs, and dependencies between packages in a Spring Boot application. Iterating over `ApplicationModule` via streams is a way to query the discovered model: you can select the exact modules to inspect, transform them into data for reporting, or find a module matching a condition. Streams do not verify the architecture on their own; when you need to validate dependency rules, you still must call `verify()` separately.

## 1. Distinguishing ApplicationModules and ApplicationModule

The two types serve different roles:

- `ApplicationModules` represents the model containing the application modules discovered by Spring Modulith in the application.
- `ApplicationModule` represents a specific module, such as `orders`, `inventory`, or `customers`.

You create the model from the Spring Boot application class:

```java
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
```

`ShopApplication` is the root application class in this example. Spring Modulith uses the application's package structure to discover modules according to conventions and declared metadata. Once you have `ApplicationModules`, you can iterate through its elements using `stream()`:

```java
import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

modules.stream()
    .forEach(module -> System.out.println(module.getName()));
```

Each element in the stream is an `ApplicationModule`. `getName()` returns the module name, which is convenient for display, filtering, or converting into simple data. For example, if the application has the `orders`, `inventory`, and `customers` modules, the pipeline above prints each module's name.

## 2. Understanding the Stream API Pipeline

A stream pipeline typically consists of three parts:

1. **Data source:** `modules.stream()` creates a stream from the discovered modules.
2. **Intermediate operations:** `filter`, `map`, `sorted`, and `distinct` transform or select elements. They return a new stream and are typically evaluated lazily.
3. **Terminal operation:** `forEach`, `collect`, `count`, `findFirst`, and `anyMatch` consume the stream and produce a result or perform a final action.

For example, extracting only module names and sorting them before printing:

```java
modules.stream()
    .map(ApplicationModule::getName)
    .sorted()
    .forEach(System.out::println);
```

`map` transforms each `ApplicationModule` into a name string. `sorted` sorts those strings. `forEach` is the terminal operation that triggers execution of the pipeline.

Intermediate operations do not traverse the data on their own when called. Therefore, the following snippet prints nothing until a terminal operation is invoked:

```java
var names = modules.stream()
    .map(ApplicationModule::getName)
    .sorted();

// The pipeline has not been consumed here yet.
names.forEach(System.out::println);
```

A stream can only be consumed once. After calling `forEach`, `collect`, or another terminal operation, that same stream cannot be reused. If you need to run another processing step, call `modules.stream()` to create a new stream.

## 3. Filtering Modules with filter

`filter` retains elements that satisfy a condition. For example, finding modules whose names start with `order`:

```java
modules.stream()
    .filter(module -> module.getName().startsWith("order"))
    .forEach(module -> System.out.println(module.getName()));
```

The condition inside `filter` receives an `ApplicationModule` and returns a `boolean`. You can chain multiple conditions:

```java
modules.stream()
    .filter(module -> module.getName().startsWith("order"))
    .filter(module -> !module.getName().endsWith("archive"))
    .map(ApplicationModule::getName)
    .forEach(System.out::println);
```

Two `filter` operations are applied sequentially. This style gives each condition a clear purpose. If the conditions are short and closely related, you can also combine them into a single predicate.

Filtering by name is suitable when you need to build a list based on naming conventions or select a known group. If module selection logic is based on business responsibilities, consider representing that responsibility using metadata or appropriate module structure instead of relying long-term on fragile naming rules.

## 4. Transforming Modules into Data with map

The rest of your program does not always need to keep full `ApplicationModule` objects. When producing reports, logs, or display lists, you often only need a few values such as module names.

```java
import java.util.List;
import java.util.stream.Collectors;

List<String> moduleNames = modules.stream()
    .map(ApplicationModule::getName)
    .sorted()
    .collect(Collectors.toList());
```

After the `collect` operation, `moduleNames` is a standalone list of names ready to be passed to a reporting layer or used in tests. `map` changes the stream's element type from `ApplicationModule` to `String`.

You can map each module to a custom formatted report line:

```java
List<String> reportLines = modules.stream()
    .sorted((left, right) -> left.getName().compareTo(right.getName()))
    .map(module -> "Module: " + module.getName())
    .collect(Collectors.toList());
```

In this example, sorting happens while elements are still `ApplicationModule` instances, and then `map` converts each module into a line of text. Sorting keeps the output deterministic, readable, and easy to compare across runs.

## 5. Searching and Checking Conditions

When you need to retrieve a single module that satisfies a condition, use `findFirst()`:

```java
import java.util.Optional;

Optional<ApplicationModule> orders = modules.stream()
    .filter(module -> module.getName().equals("orders"))
    .findFirst();

orders.ifPresent(module ->
    System.out.println("Found module: " + module.getName())
);
```

`findFirst()` returns `Optional<ApplicationModule>` because there may be no matching element. Use `ifPresent`, `orElse`, or `orElseThrow` to handle both present and absent cases. Avoid calling `get()` directly without checking the `Optional`.

If you only need to know whether at least one module satisfies a condition, use `anyMatch`:

```java
boolean hasOrdersModule = modules.stream()
    .anyMatch(module -> module.getName().equals("orders"));
```

Other matching and inspection operations can be used for corresponding scenarios:

| Operation | Meaning | Result |
|---|---|---|
| `anyMatch(predicate)` | Does at least one module satisfy the condition? | `boolean` |
| `allMatch(predicate)` | Do all modules satisfy the condition? | `boolean` |
| `noneMatch(predicate)` | Does no module satisfy the condition? | `boolean` |
| `findFirst()` | Retrieve the first element in encounter order | `Optional<ApplicationModule>` |
| `count()` | Count the number of modules | `long` |

Operations such as `anyMatch` and `findFirst` can short-circuit as soon as a result is determined. This is useful when you only need to answer a single question rather than materialize an entire list.

## 6. Aggregating Information and Generating Reports

Streams are also useful when aggregating information from the module model. For example, counting the number of discovered modules:

```java
long moduleCount = modules.stream().count();
System.out.println("Application modules: " + moduleCount);
```

Or generating a sorted list of names to display in an architectural report:

```java
List<String> moduleNames = modules.stream()
    .map(ApplicationModule::getName)
    .distinct()
    .sorted()
    .collect(Collectors.toList());

System.out.println("Discovered modules:");
moduleNames.forEach(name -> System.out.println("- " + name));
```

`distinct()` removes duplicates according to the `equals` and `hashCode` rules of the stream elements. For the module name example, this operation is not always necessary because module names are already distinct identifiers in the model; it illustrates how to deduplicate when a pipeline might produce repeated data.

If you need multiple metrics from the same model, consider building a report result object after performing the necessary aggregations. Avoid collecting all objects into multiple lists just to compute a simple value.

## 7. Complete Example in a Test

A test can use streams to confirm that the application has discovered the expected modules and to produce a deterministic list of names:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import java.util.stream.Collectors;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;

class ApplicationModuleStreamTests {

    @Test
    void listsDiscoveredModules() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        List<String> names = modules.stream()
            .map(ApplicationModule::getName)
            .sorted()
            .collect(Collectors.toList());

        assertThat(names).contains("orders", "inventory");
    }
}
```

The example assumes the application has `orders` and `inventory` modules. In a real project, replace `ShopApplication.class` with your root application class and replace the names in the assertion with your declared module names. This test checks discovery results and stream data transformation; it does not yet verify dependency rules between modules.

If you also want to verify the architectural structure, run the check separately:

```java
ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
modules.verify();
```

`verify()` checks the model against the architectural rules enforced by Spring Modulith. Stream iteration and architectural verification address two different needs: one helps query or present the model, while the other checks the validity of the structure.

## 8. Notes When Using Streams

- **Create a new stream for each traversal.** Do not store a consumed stream for reuse. Keep `ApplicationModules` as the source model and call `stream()` for each pipeline.
- **Prefer side-effect-free pipelines.** Use `map` for transformations and `filter` for selecting elements. Avoid mutating external state inside intermediate operations.
- **Do not use `peek` for business logic.** `peek` can be helpful when debugging a pipeline, but its execution depends on whether the pipeline is consumed and whether elements reach that stage.
- **Sort when deterministic output is required.** If you export reports, generate snapshots, or compare test results, use `sorted()` rather than relying on the default iteration order.
- **Choose the operation that matches the needed result.** Use `anyMatch` if you only need a true/false answer; use `findFirst` if you need one element; use `collect` if you genuinely need a list.
- **Avoid parallel streams for small models.** Iterating over module metadata is rarely CPU-bound. Parallel streams can make execution flow harder to follow without providing meaningful benefits.
- **Do not confuse querying the model with verifying the model.** Filtering a module or printing all names does not prove that dependencies are valid. Call `verify()` when the goal is checking architectural rules.

## Conclusion

`ApplicationModules.stream()` provides a natural way to iterate over the `ApplicationModule` instances discovered by Spring Modulith. By combining `filter`, `map`, `sorted`, `findFirst`, `anyMatch`, and `collect`, you can search for modules, build lists, evaluate conditions, and generate architectural reports using short, readable pipelines. Treat `ApplicationModules` as the source model, create a fresh stream for each processing pass, and use `verify()` separately when you need to safeguard the dependency rules of a modular monolith.
