# `exports` and Accessing `public` Types from External Modules

In the Java Platform Module System (JPMS), the `public` keyword and the `exports` directive address two different layers of control. A class can be declared `public` and still be unusable by code in another module if the package containing that class has not been exported by its owning module.

For code in a consumer module to use a type belonging to a provider module, three conditions typically must be satisfied simultaneously:

1. The consumer module **reads** the provider module, typically via `requires`.
2. The provider module **exports the package** containing that type to the consumer module.
3. The type and members being used must satisfy Java's access rules—for example, the top-level type and the constructor/methods being used must be `public`.

A concise way to remember this: `requires` establishes a module readability relationship; `exports` exposes a package; modifiers such as `public` determine which types or members in that package can be accessed.

## 1. Declaring `exports` in `module-info.java`

A named module declares exposed packages in its module descriptor:

```java
module com.acme.billing {
    exports com.acme.billing.api;
}
```

The directive `exports com.acme.billing.api;` allows modules that read `com.acme.billing` to access public types in the `com.acme.billing.api` package, subject to Java access rules.

`exports` applies at the **package level**, not individually per class. An exported package may contain multiple public classes, interfaces, enums, records, or annotations; all of them belong to that package's public surface if they satisfy access requirements.

The consumer module declares its dependency:

```java
module com.acme.checkout {
    requires com.acme.billing;
}
```

Once `com.acme.checkout` reads `com.acme.billing`, its code can import and use public types from the exported package.

## 2. `public` Does Not Automatically Cross Module Boundaries

The `public` modifier only states that a type or member can be accessed according to Java access rules. It does not automatically include a package in the public API of a named module.

For example, suppose module `com.acme.billing` has two packages:

- `com.acme.billing.api`: contains types designed for consumer use.
- `com.acme.billing.internal`: contains internal implementation details.

If the module descriptor only contains:

```java
module com.acme.billing {
    exports com.acme.billing.api;
}
```

then `com.acme.billing.api.Invoice` can be used by consumers if the type and required members are public. Even though `com.acme.billing.internal.InternalTaxPolicy` is declared public, other modules still cannot import it because the `com.acme.billing.internal` package has not been exported.

Key distinctions to keep in mind:

- A public class in an unexported package remains hidden from code in other modules.
- Exporting a package does not turn package-private classes into public ones.
- `private` and package-private members remain directly inaccessible from other packages.
- `protected` members continue to follow Java's `protected` access rules, especially inheritance conditions; they do not become public members for arbitrary callers.
- Exporting a package does not automatically export its subpackages. `com.acme.billing.api.internal` is a separate package and must be declared in its own `exports` directive if you genuinely intend to expose it.

A module can still use its own unexported packages internally. This mechanism keeps implementation details inside the module without turning them into API for consumers.

## 3. Runnable Example with Two Named Modules

The following example has a provider module `com.acme.billing` and a consumer module `com.acme.checkout`. Only the `com.acme.billing.api` package is exported.

Directory structure:

```text
src/
├── com.acme.billing/
│   ├── module-info.java
│   └── com/acme/billing/
│       ├── api/Invoice.java
│       └── internal/InternalTaxPolicy.java
└── com.acme.checkout/
    ├── module-info.java
    └── com/acme/checkout/Main.java
```

**Provider module — `src/com.acme.billing/module-info.java`:**

```java
module com.acme.billing {
    exports com.acme.billing.api;
}
```

**Exposed public type — `src/com.acme.billing/com/acme/billing/api/Invoice.java`:**

```java
package com.acme.billing.api;

import java.math.BigDecimal;
import java.util.Objects;

public final class Invoice {
    private final String number;
    private final BigDecimal total;

    public Invoice(String number, BigDecimal total) {
        this.number = Objects.requireNonNull(number);
        this.total = Objects.requireNonNull(total);
    }

    public String number() {
        return number;
    }

    public BigDecimal total() {
        return total;
    }
}
```

**Unexported implementation type — `src/com.acme.billing/com/acme/billing/internal/InternalTaxPolicy.java`:**

```java
package com.acme.billing.internal;

public final class InternalTaxPolicy {
    public static String description() {
        return "internal";
    }
}
```

The `InternalTaxPolicy` class is intentionally declared public to demonstrate that the `public` modifier cannot substitute for `exports`. The `com.acme.billing.internal` package remains outside the module's API.

**Consumer module — `src/com.acme.checkout/module-info.java`:**

```java
module com.acme.checkout {
    requires com.acme.billing;
}
```

**Consumer program — `src/com.acme.checkout/com/acme/checkout/Main.java`:**

```java
package com.acme.checkout;

import com.acme.billing.api.Invoice;
import java.math.BigDecimal;

public final class Main {
    public static void main(String[] args) {
        Invoice invoice = new Invoice(
            "INV-2026-057",
            new BigDecimal("125.50")
        );

        System.out.println(
            invoice.number() + " | total=" + invoice.total()
        );
    }
}
```

From the root directory containing `src/`, use JDK 17 or later to compile and run:

**PowerShell:**

```powershell
New-Item -ItemType Directory -Force out | Out-Null
javac --module-source-path src -d out -m com.acme.billing,com.acme.checkout
java --module-path out -m com.acme.checkout/com.acme.checkout.Main
```

**Bash:**

```bash
mkdir -p out
javac --module-source-path src -d out -m com.acme.billing,com.acme.checkout
java --module-path out -m com.acme.checkout/com.acme.checkout.Main
```

Output:

```text
INV-2026-057 | total=125.50
```

This example demonstrates that the consumer can read `Invoice` because all three conditions hold: `com.acme.checkout` requires `com.acme.billing`; the `com.acme.billing.api` package is exported; and the class, constructor, and methods used are all public.

If you add the following import to `Main.java`:

```java
import com.acme.billing.internal.InternalTaxPolicy;
```

the compiler will reject it because the `com.acme.billing.internal` package is not exported by module `com.acme.billing`. The fact that `InternalTaxPolicy` has the `public` modifier does not change that result.

## 4. Qualified Exports — Exposing Only to Selected Modules

Not every package needs to be opened to all consumers. You can restrict the export scope using a list of module names:

```java
module com.acme.billing {
    exports com.acme.billing.api
        to com.acme.checkout, com.acme.reporting;
}
```

This is a **qualified export**:

- `com.acme.checkout` and `com.acme.reporting` can access public types in the specified package if they read `com.acme.billing`.
- Another module, even if it declares `requires com.acme.billing;`, still cannot access that package.
- Each module listed in the `to` clause must use the exact module name from its module descriptor.

Qualified exports are useful when an API serves only a known group of collaborating modules. For a library API intended for many independent consumers, an unqualified export is usually more appropriate.

## 5. Relationship Between `requires`, `exports`, and Module Resolution

These three concepts have distinct roles:

| Element | Role |
|---|---|
| `requires B;` | The current module reads module B and can use the packages that B permits access to. |
| `exports p;` | The module owning package p exposes that package to every module that reads it. |
| `exports p to C;` | Exposes package p only to the specified module C. |
| `public` | Allows access to a type or member under Java access rules, once module/package-level conditions are satisfied. |

At launch:

```bash
java --module-path out -m com.acme.checkout/com.acme.checkout.Main
```

`com.acme.checkout` is the root module selected to run. Module resolution finds required modules by following `requires` relationships; `com.acme.billing` is brought into the graph because checkout requires it.

The `exports` directive does not add a module to the graph on its own, nor does it replace `requires`. It only determines which packages can be accessed after a module readability relationship already exists.

A notable case is when module A's API exposes a type defined in module B—for example, a type from B appears as the return type or parameter of a public method. If consumers of A also need to read B in order to use that API, A can declare:

```java
module com.acme.billing {
    requires transitive com.acme.money;
    exports com.acme.billing.api;
}
```

`requires transitive` propagates readability of module B to modules that depend on A. It is a readability mechanism in the module graph, distinct from `exports`, which exposes a module's own packages.

## 6. Distinguishing `exports` from `opens`

Both directives deal with package boundaries, but they serve different purposes:

- `exports` exposes an API so that Java code in other modules can compile against and call accessible types and members.
- `opens` permits runtime reflective access to a package, including deep reflection when a framework needs to access non-public members.
- `exports` does not automatically allow frameworks to use reflection to access private fields or private constructors.
- `opens` does not make a package importable as a Java API at compile time.

Therefore, if the goal is for a consumer to write `import com.acme.billing.api.Invoice;`, export the package. If the goal is to allow a framework to read or modify private state via reflection, consider `opens` with the minimal required scope. Do not use `opens` as a substitute for `exports`.

## 7. Common Errors and How to Diagnose Them

**A class is public, but the consumer cannot import it**

Check whether the package declared in the Java file matches the package exported in `module-info.java`. Then check whether the consumer has `requires` with the exact name of the provider module.

**`requires` is declared, yet the package is still inaccessible**

`requires` only establishes readability. The package must still be exported to the consumer; if using a qualified export, the consumer's name must appear in the `to` list.

**Exported the parent package, but cannot use a subpackage**

Each package is a separate unit. Exporting `com.acme.billing.api` does not automatically export `com.acme.billing.api.internal`.

**Can import the class, but cannot call a constructor or method**

Check the modifiers of the members and the types appearing in the method signature. Exporting a package does not change class or member modifiers.

**A public API exposes an internal type**

Avoid having public methods in an exported package accept or return types from an unexported package if consumers need to interact with those types. Design public types and API signatures so consumers can use them without depending on hidden implementation details.

**Confusing qualified exports with `requires transitive`**

Qualified exports restrict which modules may access a package. `requires transitive` propagates readability of a dependency module to consumers. The two mechanisms solve different problems.

## 8. Checklist When Designing Module APIs

Before exposing a type to other modules, verify:

1. Which package does the needed type belong to, and has that package been exported?
2. Does the consumer `requires` the provider module?
3. If using a qualified export, is the consumer's name listed?
4. Are the type, constructors, methods, and types in the API signatures accessible under Java access rules?
5. Are internal packages and subpackages kept outside the API if consumers do not need them?
6. If the API exposes types from a dependency module, is `requires transitive` needed so consumers can read that module?
7. Is the actual requirement calling a public API or performing deep reflection? Choose `exports` or `opens` accordingly.

Treat exported packages as the module's public contract. Keeping implementation packages unexported lets the module retain the freedom to change internals without forcing consumers to depend on unstable details.
