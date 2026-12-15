# `requires transitive` When a Public API Exposes Types from Another Module

`requires transitive` is used when a module depends on another module and a type from the dependent module appears in its public API. As long as the application module declares `requires` on the API module, JPMS also allows the application to read the module containing the type publicly used by that API.

For example: `com.example.api` provides `CustomerService.findCustomer()` with return type `Customer` belonging to `com.example.model`. If the API only declares `requires com.example.model`, an application that only has `requires com.example.api` will not automatically read `com.example.model`. Using `requires transitive` cleanly resolves this dependency relationship.

## 1. Mechanism of Propagated Module Readability

Suppose there are three modules:

```text
com.example.app
    └── requires com.example.api
              └── requires transitive com.example.model
```

`com.example.api` reads `com.example.model` because it declares the dependency. The `transitive` keyword instructs JPMS to propagate that readability to modules that read `com.example.api`. Therefore, `com.example.app` reads both `com.example.api` and `com.example.model`, even though the application's descriptor only declares `requires com.example.api`.

This allows API consumers to compile code that references types returned, accepted, or inherited by the public API from the dependent module.

`requires transitive` only propagates **readability** in the module graph. It does not copy classes, does not bundle the dependency into the API JAR, and does not automatically export packages of the dependent module. The package containing the required type must still be appropriately exported by its owning module.

## 2. When Should You Use It?

Use `requires transitive` when the dependency is part of the API contract that consumers need to read. Common cases include:

- Return types or parameter types of `public` methods belonging to another module.
- Generic types in API signatures, such as `List<Customer>` or `Optional<Customer>`.
- Public classes that extend a class, implement an interface, or expose member types from another module.
- Public APIs that use annotations or other types that consumer code must reference directly.

Use regular `requires` when the dependency only serves the internal implementation. For example, if an API module uses a logging library inside method bodies without exposing logging types in the public API, it does not need to propagate that dependency to every consumer.

| Situation | Appropriate Declaration |
| --- | --- |
| A type from the dependency appears in the public API and consumers need to reference that type | `requires transitive` |
| The dependency is only used inside the implementation | `requires` |
| The dependency is optional at runtime but required at compile time | Consider `requires static`; combine with `transitive` only when the API contract truly needs to propagate readability |

Do not mark every dependency as `transitive`. Every such declaration expands the set of modules that API consumers can read, increases coupling between modules, and makes the dependency part of the public contract.

## 3. Syntax in `module-info.java`

Syntax:

```java
requires transitive module.name;
```

Example descriptor of a module providing an API:

```java
module com.example.api {
    requires transitive com.example.model;
    exports com.example.api;
}
```

`exports com.example.api` allows other modules to access public types in the API package. `requires transitive com.example.model` ensures that modules reading `com.example.api` also read `com.example.model`.

The two declarations have different roles:

- `requires transitive` controls readability relationships between modules.
- `exports` controls which packages are accessible from other modules.

If `com.example.model` does not export the package `com.example.model`, consumers still cannot access `Customer` solely through `requires transitive`. Both readability and package accessibility must be satisfied.

## 4. Runnable Example with Three Modules

We create a data module, an API module, and an application module. The API exposes a method returning `Customer`; the application only declares a dependency on the API yet can still use `Customer` thanks to `requires transitive`.

### Directory Structure

```text
src/
├── com.example.model/
│   ├── module-info.java
│   └── com/example/model/Customer.java
├── com.example.api/
│   ├── module-info.java
│   └── com/example/api/CustomerService.java
└── com.example.app/
    ├── module-info.java
    └── com/example/app/Main.java
```

### Module `com.example.model`

`src/com.example.model/module-info.java`:

```java
module com.example.model {
    exports com.example.model;
}
```

`src/com.example.model/com/example/model/Customer.java`:

```java
package com.example.model;

public final class Customer {
    private final String name;

    public Customer(String name) {
        this.name = name;
    }

    public String name() {
        return name;
    }
}
```

The package `com.example.model` is exported so modules reading `com.example.model` can use `Customer`.

### Module `com.example.api`

`src/com.example.api/module-info.java`:

```java
module com.example.api {
    requires transitive com.example.model;
    exports com.example.api;
}
```

`src/com.example.api/com/example/api/CustomerService.java`:

```java
package com.example.api;

import com.example.model.Customer;

public final class CustomerService {
    public Customer findCustomer() {
        return new Customer("Ada");
    }
}
```

The signature `public Customer findCustomer()` exposes the `Customer` type from module `com.example.model`. This is why the API needs `requires transitive`.

### Module `com.example.app`

`src/com.example.app/module-info.java`:

```java
module com.example.app {
    requires com.example.api;
}
```

The application does not declare `requires com.example.model`.

`src/com.example.app/com/example/app/Main.java`:

```java
package com.example.app;

import com.example.api.CustomerService;
import com.example.model.Customer;

public class Main {
    public static void main(String[] args) {
        Customer customer = new CustomerService().findCustomer();
        System.out.println(customer.name());
    }
}
```

The application directly imports `Customer` and uses the result of `CustomerService`, even though the application's descriptor only requires `com.example.api`.

### Compile, Package, and Run

Run the commands from the root directory containing `src/` using JDK 9 or later:

```bash
mkdir out
javac --module-source-path src -d out -m com.example.model,com.example.api,com.example.app

mkdir jars
jar --create --file jars/com.example.model.jar -C out/com.example.model .
jar --create --file jars/com.example.api.jar -C out/com.example.api .
jar --create --file jars/com.example.app.jar -C out/com.example.app .

java --module-path jars --module com.example.app/com.example.app.Main
```

Output:

```text
Ada
```

The example uses module syntax available since Java 9 and only basic language features, so the sample source code can compile on JDK 9 or later.

## 5. Inspecting the Packaged Descriptor

After creating the JAR, use `jar --describe-module` to view the dependencies actually recorded in `module-info.class`:

```bash
jar --describe-module --file jars/com.example.api.jar
```

Typical output:

```text
com.example.api jar:file:///.../com.example.api.jar!/module-info.class
exports com.example.api
requires com.example.model transitive
requires java.base mandated
```

The JAR path on the first line varies by machine. The line `requires com.example.model transitive` confirms that the API JAR descriptor has recorded the `transitive` modifier. The line `requires java.base mandated` is the implicit dependency of every named module other than `java.base`.

Inspecting the JAR is especially useful when you need to confirm that a released artifact has the descriptor matching the source code. If you only look at `module-info.java` while running an old JAR, the actual behavior may differ.

## 6. What Happens If Only `requires` Is Used?

Try changing the descriptor of `com.example.api` to:

```java
module com.example.api {
    requires com.example.model;
    exports com.example.api;
}
```

When recompiling all three modules into a clean output directory, `com.example.app` no longer has readability to `com.example.model`. The compiler reports an error on the line `import com.example.model.Customer;`, with a message similar to:

```text
error: package com.example.model is not visible
(package com.example.model is declared in module com.example.model,
 but module com.example.app does not read it)
```

The reason is that `requires com.example.model` only creates a readability relationship from `com.example.api` to `com.example.model`. It does not propagate that readability to the application module. Changing it back to `requires transitive com.example.model` and recompiling restores the `Ada` output.

## 7. Points to Distinguish

**`requires transitive` does not replace `exports`.** An application may read a module and still not be able to access a package that the module does not export. With qualified exports, a package is only exported to the exact listed modules.

**`requires transitive` does not package or download dependencies in place of a build tool.** The required JARs must still be present on the module path at compile time and runtime. If `com.example.model.jar` is missing, propagating readability cannot conjure the missing module; the JVM still reports that the module cannot be found.

**Do not equate it with Maven or Gradle transitive dependencies.** Build tools manage artifacts and the classpath/module path; JPMS manages readability and package access in the module graph. The two configuration layers are related but do not replace each other.

**Do not use it just because the implementation calls a library.** Inspect the public API signatures first. If API consumers do not need to reference the dependency's types, regular `requires` keeps the module contract cleaner.

## 8. Decision Workflow

1. Identify which API packages are exported by the module being written.
2. Inspect public/protected signatures in types belonging to those packages: return types, parameters, generics, superclasses, interfaces, and annotations.
3. If those signatures expose types belonging to another module, verify that the module owning the type exports the corresponding package.
4. Declare `requires transitive` for the required dependency so API consumers can read that type.
5. Compile a consumer module that only `requires` the API module, then verify whether it can reference the dependency type.
6. Run `jar --describe-module --file ...` on the packaged JAR to confirm the released descriptor contains the `transitive` modifier.

## References

- [Java Language Specification — Dependences between Modules (JLS §7.7.1)](https://docs.oracle.com/javase/specs/jls/se17/html/jls-7.html#jls-7.7.1)
- [Java Platform Module System — ModuleDescriptor.Requires.Modifier](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/module/ModuleDescriptor.Requires.Modifier.html)
- [The `jar` Command — JDK Tools Reference](https://docs.oracle.com/en/java/javase/17/docs/specs/man/jar.html)