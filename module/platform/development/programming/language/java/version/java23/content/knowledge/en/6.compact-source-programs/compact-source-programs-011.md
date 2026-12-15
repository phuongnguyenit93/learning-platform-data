# Splitting Code Into Classes, Packages, and Modules as a Program Grows

Compact source files help start a Java program with only statements and methods, without declaring an enclosing class yourself. This style fits small examples or exercises focused on syntax. When a program needs to share data types, reuse business logic, or be developed by multiple contributors, code should be organized into classes, packages, and—when stronger encapsulation boundaries are needed—modules.

Regarding feature status, Java 23 introduced the third preview of implicit classes and instance `main` methods via JEP 477. The feature was finalized in Java 25 under the name Compact Source Files and Instance `main` Methods (JEP 512). Therefore, on JDK 25 and later you can use compact source files as a stable feature; the application organization guide below uses classes, packages, and the Java Platform Module System (JPMS) in their stable forms.

## From Compact Source File to Explicit Class

A compact source file can start very briefly:

```java
void main() {
    System.out.println("Hello, Java!");
}
```

The compiler generates an implicitly declared top-level class to contain members written directly in the file. This class belongs to the unnamed package and cannot be referenced by name from other source code. A compact source file also cannot declare its own package. Thus, it is a convenient starting point for a standalone program, yet not the right boundary for building a multi-component application.

When needing an entry point that can be called, tested, and extended alongside other classes, move to an explicit class:

```java
public class Main {
    public static void main(String[] args) {
        System.out.println("Hello, Java!");
    }
}
```

Class `Main` has a clear name, can be referenced from other classes, and can live inside a named package. This is a natural transition once a program is no longer a single-file example.

## Separating Responsibilities Into Classes

A class should represent a single concept or a clearly describable responsibility. For instance, a sales program can separate order data from order-creation logic:

```java
// Order.java
package com.example.sales.order;

public record Order(String id, long totalInCents) {
}
```

```java
// OrderService.java
package com.example.sales.order;

public final class OrderService {
    public Order create(String id, long totalInCents) {
        return new Order(id, totalInCents);
    }
}
```

```java
// Main.java
package com.example.sales;

import com.example.sales.order.Order;
import com.example.sales.order.OrderService;

public class Main {
    public static void main(String[] args) {
        var service = new OrderService();
        Order order = service.create("A-100", 259_000);
        System.out.println(order);
    }
}
```

The files are placed according to the matching package structure:

```text
src/
└── com/
    └── example/
        └── sales/
            ├── Main.java
            └── order/
                ├── Order.java
                └── OrderService.java
```

With this layout, the files can be compiled from the project root directory and class files placed into an output directory:

```bash
javac -d out \
  src/com/example/sales/Main.java \
  src/com/example/sales/order/Order.java \
  src/com/example/sales/order/OrderService.java

java -cp out com.example.sales.Main
```

Splitting into classes brings practical benefits:

- Each class has an understandable role, so changing one business rule has minimal impact on other parts.
- Multiple components can share the same data type or service through the class's API.
- Each class can be tested independently by passing required dependencies into constructors or methods.
- Modifiers such as `private`, `protected`, and `public` control which members are accessible.

Do not create a separate class for every few lines of statements. Extract only when a group of data and behavior has its own name, responsibility, or lifecycle; overly tiny classes without independent meaning can make code harder to trace.

## Using Packages to Create Namespaces and Access Boundaries

Packages group related classes and interfaces under a namespace. Two classes with the same simple name can coexist in different packages, such as `com.example.sales.Order` and `com.example.shipping.Order`. Packages also support encapsulation: members with no access modifier have package access, meaning only code within that exact package can access them.

Several useful conventions:

- Use lowercase names, typically based on the organization's reversed domain name, e.g. `com.example.sales`.
- Place the `package` declaration at the top of the source file and mirror package name segments in the directory layout.
- Group by business capability when classes serve the same feature, e.g. `com.example.sales.order` and `com.example.sales.invoice`.
- Keep externally used APIs separate from implementation details when access control is needed.

A subpackage is not an access extension of its parent package. For example, `com.example.sales` and `com.example.sales.order` are two distinct packages; package-access members in the first are not automatically accessible from the second.

You can organize by technical layers like `controller`, `service`, `repository`, though as an application grows, structuring by business capability often makes finding related pieces easier. Whichever you choose, keep tightly coupled classes close together and avoid creating packages merely to hold a couple of unrelated files.

## When Are Java Modules (JPMS) Needed?

Packages provide namespaces and group types. A Java module bundles one or more packages into a named unit, explicitly declares dependencies, and decides which packages are exposed to other modules. JPMS was introduced in Java 9 and remains the stable mechanism for enforcing dependency and encapsulation boundaries at application or library scale.

A named module is described by a `module-info.java` file. The two most important directives when starting are:

- `requires`: declares which modules the current module depends on.
- `exports`: exposes a package so other modules can use `public` and `protected` types inside that package.

For example, separating the order service into one module and the application running it into another:

```text
modules/
├── com.example.orders/
│   ├── module-info.java
│   └── com/example/orders/
│       ├── api/OrderService.java
│       └── internal/OrderRepository.java
└── com.example.app/
    ├── module-info.java
    └── com/example/app/Main.java
```

Module `com.example.orders` exports only the API package:

```java
// modules/com.example.orders/module-info.java
module com.example.orders {
    exports com.example.orders.api;
}
```

The API class can use the implementation class in the internal package of the same module:

```java
// OrderService.java
package com.example.orders.api;

import com.example.orders.internal.OrderRepository;

public final class OrderService {
    private final OrderRepository repository = new OrderRepository();

    public String findOrder(String id) {
        return repository.find(id);
    }
}
```

```java
// OrderRepository.java
package com.example.orders.internal;

public final class OrderRepository {
    public String find(String id) {
        return "Order " + id;
    }
}
```

The application module declares its dependency on the orders module:

```java
// modules/com.example.app/module-info.java
module com.example.app {
    requires com.example.orders;
}
```

```java
// Main.java
package com.example.app;

import com.example.orders.api.OrderService;

public class Main {
    public static void main(String[] args) {
        System.out.println(new OrderService().findOrder("A-100"));
    }
}
```

In this example, `com.example.app` can use `OrderService` because package `com.example.orders.api` is exported. Package `com.example.orders.internal` is not exported, so the application module cannot access it, even though class `OrderRepository` is declared `public`. Inside `com.example.orders`, classes can still use that internal package. This is module-level encapsulation; `public` alone does not bypass the `exports` directive.

The example can be compiled and run using the module path:

```bash
javac --module-source-path modules -d out \
  -m com.example.orders,com.example.app

java --module-path out \
  -m com.example.app/com.example.app.Main
```

Modules do not need to declare `requires java.base` because every ordinary Java module has an implicit dependency on this foundational module. Only add `requires` for modules that the code actually uses.

`exports` is for APIs that other modules are allowed to call. `opens` grants reflective access at runtime, usually needed only when frameworks or libraries must inspect members via reflection. Avoid opening an entire module or exporting internal packages unless the application has a specific need.

## Packages, Modules, and Build-Tool Modules

These three concepts solve problems at different levels:

| Construct | Role | Primary Mechanism |
| --- | --- | --- |
| Class | Models data and behavior, controls member access | `class`, `record`, `interface`, access modifiers |
| Package | Creates namespaces, groups related types, and defines package access | `package`, `import` |
| Java module (JPMS) | Bundles packages, declares dependencies, and controls inter-module APIs | `module-info.java`, `requires`, `exports`, `opens` |

A JPMS module can contain multiple packages. Conversely, a package is not a module. Furthermore, the word “module” in Maven or Gradle usually denotes a subproject of the build system; such a subproject does not automatically become a named JPMS module. Only when it has a module descriptor and is compiled/run under module rules is it a named Java module.

Small applications can still use packages and run on the classpath without `module-info.java`. When no module descriptor is declared, regular application code belongs to the unnamed module. This remains a valid way to run today; there is no need to add JPMS merely because file counts increase.

## Organization Roadmap as an Application Grows

You can progress step by step, driven by the actual needs of the codebase:

1. **A small program:** use a compact source file if the goal is testing an idea or learning syntax; keep the program standalone and simple.
2. **Beginning to have multiple responsibilities:** create explicit classes for the entry point, data, and business logic; split files when a type needs to be referenced or tested independently.
3. **Beginning to have multiple feature groups:** organize classes into packages by namespace and business capability; define APIs to expose publicly and keep implementation details appropriately scoped.
4. **Needing boundaries between large components:** group related packages into named modules, declare `requires`, and `exports` only APIs intended for external use.
5. **Verifying boundaries:** compile and run on the classpath or module path matching your chosen packaging; verify that consumer code depends only on exposed APIs.

Avoid creating a module per class or per package. A module makes sense when it bundles a cohesive set of packages with a relatively stable API and manageable dependencies as a unit. If JPMS encapsulation features are not yet required, packages with the classpath are usually sufficient.

## References

- [Compact Source Files and Instance main Methods — Java SE 25 Language Guide](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html): behavior of compact source files, implicitly declared classes, and unnamed package/module limitations.
- [JEP 512: Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512): finalized feature status in Java 25.
- [JEP 477: Implicitly Declared Classes and Instance Main Methods (Third Preview)](https://openjdk.org/jeps/477): preview status of the feature in Java 23.
- [Java Language Specification, Java SE 25 — Chapter 7: Packages and Modules](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html): language rules for packages and modules, including `requires`, `exports`, and `opens`.
