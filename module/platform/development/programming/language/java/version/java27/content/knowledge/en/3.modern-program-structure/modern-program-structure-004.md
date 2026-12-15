# Packages, Type Imports, and Naming Conventions

In Java, packages organize data types into structured namespaces; `import` lets source code refer to types or members by short names; naming conventions help projects avoid conflicts and keep code readable. These three concepts are related but serve distinct roles: packages determine where a type is declared, imports assist how names are written within a source file, and naming conventions help humans and tools recognize program structure.

This article follows the Java Language Specification (JLS) for Java SE 27. The examples use syntax that is already standard in Java 27; in particular, `import module` became an official feature in Java 25 and is no longer preview.

## 1. What Is a Package?

A package is a namespace used to group related classes, interfaces, enums, records, and top-level types. A type has a fully qualified name consisting of the package name and the type name, separated by a dot.

For example, the `Order` type in the `com.example.billing` package has the fully qualified name `com.example.billing.Order`. Another package can still declare an `Order` type; the two types do not collide because their fully qualified names differ.

Packages provide the following benefits:

- **Code organization:** group types by business domain or responsibility, such as `billing`, `customer`, `inventory`.
- **Avoiding name collisions:** two different packages can contain types with the same simple name such as `Order` or `Date`.
- **Access control:** members without an access modifier (package-private) can only be accessed from types in the same package, provided other access conditions are also met.
- **Creating API boundaries:** when using the Java Platform Module System, a module can export only the packages that form its public API.

A subpackage is an independent package. For example, `com.example.billing` and `com.example.billing.internal` have structurally related names, but have no access inheritance relationship. A package-private class in `com.example.billing` is not automatically accessible from `com.example.billing.internal`.

## 2. Declaring a Package in a Java File

In an ordinary compilation unit, the `package` declaration determines the package of the top-level types declared in that file. If present, the package declaration appears before `import` declarations and type declarations.

```java
package com.example.billing;

import java.math.BigDecimal;

public record Invoice(String number, BigDecimal total) {
}
```

In this example, the record's fully qualified name is `com.example.billing.Invoice`. `BigDecimal` is used via its simple name because it has been imported.

A project can organize its source directory following the familiar package structure:

```text
src/main/java/
└── com/
    └── example/
        └── billing/
            ├── Invoice.java
            ├── InvoiceService.java
            └── internal/
                └── InvoiceNumberGenerator.java
```

In file-system-based build tools and compilers, directory paths usually mirror package components: `com.example.billing` corresponds to `com/example/billing`. This is a widespread and easy-to-manage organization convention. From the language specification standpoint, the host system determines how compilation units are stored and mapped; a package is not a runtime directory-reading instruction.

If a source file does not declare a `package`, its declarations belong to the unnamed package. The unnamed package is convenient for small examples, experiments, or temporary programs. A program organized into multiple packages should use named packages; types in the unnamed package cannot be imported into a named package under standard type import rules.

### Packages and Access Privileges

```java
// File: com/example/billing/InvoiceRules.java
package com.example.billing;

final class InvoiceRules {
    static boolean isValid(String number) {
        return number != null && !number.isBlank();
    }
}
```

`InvoiceRules` has no `public` modifier, so it is a package-private type. Types in `com.example.billing` can access it if other rules are satisfied. A type in `com.example.billing.internal` cannot access `InvoiceRules` merely because its package shares the same prefix.

With a named module, `public` alone is not necessarily enough to allow another module to use a type. The package containing that type must be exported by the module. Example:

```java
// File: module-info.java
module com.example.billing {
    exports com.example.billing.api;
}
```

Only the `com.example.billing.api` package is exported in this declaration. Other packages in the module can still be used internally, but do not become generally accessible APIs for other modules. `exports` is a module-level rule; it does not replace class and member access modifiers.

## 3. Importing Types

An `import` declaration allows using the simple name of a class or interface from another package, or of a `static` member from another class/interface. Imports take effect only within the compilation unit containing them. Importing does not copy code, instantiate objects, or alter runtime dependencies.

Types in the same package can be referenced by their simple names without an import. `public` types in the `java.lang` package are also implicitly imported in an ordinary compilation unit, so you can normally write `String`, `Object`, `Math` without `import java.lang.*;`.

For compact compilation units (the compact source file syntax that became standard in Java 25), the implicit import rule is broader: JLS 27 treats the file as if `import module java.base;` were at the top. This special rule does not apply to regular ordinary compilation units.

### 3.1. Importing a Specific Type

```java
import java.time.LocalDate;
import java.util.List;

class Schedule {
    LocalDate startDate;
    List<String> participants;
}
```

This is a single-type import. Each declaration specifies a single class or interface by its fully qualified name. The imported type can be used by its simple name in the current file.

An import can also specify a member type (nested type), for example `import java.util.Map.Entry;`. A package is not a type, so `import java.util;` is not valid syntax for importing a package.

### 3.2. Importing a Package with `*`

```java
import java.time.*;

class Schedule {
    LocalDate startDate;
    LocalTime startTime;
}
```

This is a type-import-on-demand. The `*` makes accessible classes and interfaces declared directly in the package available on demand.

`import java.util.*;` does not import subpackages such as `java.util.concurrent` or `java.util.stream`. If you need the `Stream` type, you must import `java.util.stream.Stream` or use an appropriate import declaration for the module containing that package. The `*` does not mean recursively scanning the entire directory tree.

Package imports do not necessarily cause an error merely because another package also has a type with the same name. However, if the code uses a simple name that two import declarations could both provide, the name becomes ambiguous and must be resolved. When two single-type imports introduce the same simple name pointing to two different types, the compiler reports an error.

### 3.3. Static Import

Static import allows calling or referencing `static` members by their simple names. You can import a specific member:

```java
import static java.lang.Math.PI;
import static java.lang.Math.max;

class Circle {
    double circumference(double radius) {
        return 2 * PI * radius;
    }

    int larger(int first, int second) {
        return max(first, second);
    }
}
```

Or import on demand all accessible `static` members of a type:

```java
import static java.util.Objects.*;

class Customer {
    String name;

    void validate() {
        requireNonNull(name, "name must not be null");
    }
}
```

Static import can apply to `static` fields, methods, and member types. Using specific imports usually helps readers identify the origin of short names. Overusing `import static SomeType.*;` can make code harder to understand or introduce ambiguous names as a project grows.

### 3.4. Module Import in Java 27

Since Java 25, module import is an official feature under JEP 511. Syntax:

```java
import module java.base;

class CollectionExample {
    List<String> names = List.of("Ada", "Grace");
    Map<String, Integer> scores = Map.of("Java", 27);
}
```

The declaration `import module java.base;` brings into the simple-name scope of the compilation unit the accessible top-level classes and interfaces in packages exported by the `java.base` module. Because `java.util` belongs to `java.base`, the example can use `List` and `Map` without separate imports for each package.

Module import does not mean importing every type in every JDK module. It applies to `public` top-level types in packages that the specified module exports to the current module, along with packages exported by modules that the current module reads through that module. Non-`public` types, non-exported packages, or unread modules do not become available solely via this statement.

In a modular project, `requires` and `import module` solve two different tasks:

- `requires java.sql;` in `module-info.java` declares that the current module depends on and reads the `java.sql` module.
- `import module java.sql;` in a source file allows using simple names of types exported from that module.

Example:

```java
// File: module-info.java
module com.example.reporting {
    requires java.sql;
}
```

```java
// File: com/example/reporting/DatabaseReport.java
package com.example.reporting;

import module java.sql;

final class DatabaseReport {
    Connection connection;
}
```

Module import does not replace a `requires` declaration. The JLS also allows using module import in source files not belonging to a named module, provided the imported module is readable in that compilation context.

A module may export multiple packages containing types with the same simple name. In that case, module import can make a reference such as `Element` ambiguous. Use a single-type import or a fully qualified name to disambiguate the intended type. When wanting to import the entire Java SE API, the `java.se` module can be used in an environment where it is included in the module graph; with some classpath execution setups, the root module needs to be enabled with `--add-modules java.se`.

### 3.5. Scope and Name Resolution

An import applies only to the file containing it. For instance, `InvoiceService.java` importing `java.time.Instant` does not automatically allow `Invoice.java` in the same package to use the name `Instant`.

When two types share the same simple name, use the fully qualified name for at least one of them:

```java
class DateConverter {
    java.util.Date legacyDate;
    java.sql.Date databaseDate;
}
```

This example uses two different `Date` types without importing both under the same simple name. `java.sql.Date` remains a current Java SE API; a `javax` or `java.sql` prefix does not automatically indicate that an API is obsolete. Determine the status of the specific API itself rather than concluding solely from the package prefix.

## 4. Identifier Validity Rules

Package, class, interface, record, enum, method, field, and variable names are formed from identifiers according to the language rules. Java is case-sensitive, so `Order`, `order`, and `ORDER` are three distinct names.

According to the JLS:

- The first character of an identifier must be a Java letter.
- Subsequent characters may be Java letters or Java digits.
- Java letters include Unicode letters; thus the language allows identifiers using multiple scripts.
- An identifier must not match a reserved keyword, boolean literal (`true`, `false`), or the null literal (`null`).
- The `$` character is syntactically accepted but should be reserved for auto-generated code or special compatibility scenarios.
- The underscore `_` has been a standalone keyword since Java 9. Java currently allows `_` as the name of an unused local variable, lambda parameter, or `catch` parameter in specified unnamed-variable declaration contexts, but `_` cannot be used as a package name, class name, or general identifier.

Certain words such as `record`, `sealed`, `permits`, `var`, and `yield` are contextual keywords. They are interpreted as keywords in their respective syntactic contexts; specifically, the `TypeIdentifier` rule disallows using these words as class, interface, or type parameter names. When naming types, avoid keywords and contextual keywords to keep code readable and less context-dependent.

Example:

```java
class OrderItem {          // Valid
    private String itemId; // Valid
    private int quantity;  // Valid
}
```

```java
class record { } // Invalid: record is not a TypeIdentifier
class _ { }      // Invalid: _ is a keyword
```

Unicode in identifiers is valid per the specification, but for projects spanning multiple teams, operating systems, or tools, standardize on Latin ASCII characters for names to simplify searching, code review, and integration. That is a project convention, not a Java syntax limitation.

## 5. Naming Conventions for Packages, Types, and Members

The compiler checks whether an identifier is valid, while most of the naming rules below are conventions aimed at keeping code consistent. JLS §6.1 recommends these conventions for Java programs.

| Element | Common Convention | Example |
| --- | --- | --- |
| Package | Lowercase; for widely distributed libraries or apps, use reversed domain name as prefix | `com.example.billing`, `org.example.catalog` |
| Module | Unique name, typically matching the primary API package and using a reversed domain prefix | `com.example.billing` |
| Class | UpperCamelCase; noun or noun phrase describing responsibility | `InvoiceService`, `PaymentRequest` |
| Interface | UpperCamelCase; name describing role or capability | `PaymentGateway`, `Closeable` |
| Record | UpperCamelCase; noun describing data | `InvoiceLine`, `CustomerAddress` |
| Enum | UpperCamelCase; name describing a group of states or choices | `InvoiceStatus`, `PaymentMethod` |
| Annotation interface | UpperCamelCase; name describing metadata meaning | `Audited`, `Retryable` |
| Method | lowerCamelCase; usually a verb or verb phrase | `calculateTotal()`, `findById()` |
| Field, local variable, parameter | lowerCamelCase; meaningful noun or noun phrase | `createdAt`, `customerName` |
| Constant | UPPER_SNAKE_CASE for conventional class constants | `MAX_RETRY_COUNT`, `DEFAULT_TIMEOUT` |
| Enum constant | UPPER_SNAKE_CASE | `PENDING`, `PAID`, `CANCELLED` |
| Type parameter | Single uppercase letter when generic; use a meaningful symbol by role | `T`, `E`, `K`, `V` |

For externally published packages, the JLS suggests using the organization's domain name in reverse order to reduce collision risks. For example, an organization owning `example.com` can use the `com.example` prefix. The domain name is solely a basis for creating a unique namespace; it does not mean the package must be downloaded from a web server of the same name.

The first component of a package or module name must not be the identifier `java`; namespaces starting with `java` are reserved for the Java SE Platform. Do not create application packages or modules like `java.example`; use an organization namespace such as `com.example` or `org.example`.

Practical rules:

1. Choose package names by business domain or component boundary, not by individual names or development machines.
2. Keep package names lowercase to visually distinguish them from type names.
3. Use specific, meaningful class/interface names; avoid generic names like `Data`, `Manager`, `Helper` if they do not describe responsibility.
4. Name methods after actions; boolean-returning names can often begin with `is`, `has`, or `can`.
5. Use variable names that describe the value they hold; only use single-character names for loop counters or very short scopes where the meaning is clear.
6. Use UPPER_SNAKE_CASE only for conventional constants; not every `final` variable is a constant. A `final` reference can still point to a mutable object.
7. Use a consistent repository formatter and import ordering rules to sort imports; import order does not alter program semantics.

## 6. Comprehensive Example

The example below combines packages, type imports, static import, records, and naming conventions:

```java
package com.example.billing;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;

import static java.util.Objects.requireNonNull;

public record Invoice(
        String number,
        BigDecimal total,
        Instant createdAt,
        List<String> itemIds) {

    public Invoice {
        requireNonNull(number, "number");
        requireNonNull(total, "total");
        requireNonNull(createdAt, "createdAt");
        itemIds = List.copyOf(requireNonNull(itemIds, "itemIds"));
    }
}
```

This structure can be read as follows:

- `com.example.billing` is the package of the `Invoice` record.
- `BigDecimal`, `Instant`, and `List` are imported via single-type imports.
- `requireNonNull` is a static method imported from `java.util.Objects`.
- `Invoice` uses UpperCamelCase; the components `number`, `total`, `createdAt`, `itemIds` use lowerCamelCase.
- `List.copyOf` creates an unmodifiable list from the input, avoiding holding onto a mutable list passed in by the caller.

If another file in the same package needs to use `Invoice`, it can reference `Invoice` without importing it. If a file belongs to a different package, the `Invoice` type must be validly accessible (here the record is `public`) and either imported or referenced by its fully qualified name. If the `com.example.billing` package resides in a named module and is used by another module, the owning module must also export that package.

## 7. Common Mistakes and Resolutions

| Situation | Cause | Resolution |
| --- | --- | --- |
| Writing `import java.util;` | Type imports must specify a type or use `.*` for import-on-demand | Use `import java.util.List;` or `import java.util.*;` |
| Thinking `import java.util.*;` includes `java.util.stream` | Package imports do not recurse into subpackages | Import `java.util.stream.Stream` or use an appropriate module import |
| File A imports a type, yet File B in the same package still does not recognize the short name | Imports are scoped only to the compilation unit containing them | Add the needed import to File B or use the fully qualified name |
| Importing two types with the same simple name | Two names cannot be distinguished through the same simple name | Import only one type and use the fully qualified name for the other |
| A class in a subpackage cannot access a package-private member | A subpackage is an independent package | Move the type into the same package, intentionally adjust the API, or redesign boundaries |
| Using `import module` but compiler reports module is not readable | Module import does not create a dependency in the module graph | Declare an appropriate `requires` in `module-info.java` or configure module path/module graph |
| A type is imported yet still reported as inaccessible | Imports do not bypass access modifiers or `exports` boundaries | Check `public`, package exports, and module readability |
| Using `_` as an ordinary variable name | `_` is a keyword reserved for unnamed variable declarations in permitted contexts | Choose a meaningful name such as `unusedValue`, or use `_` in a valid unnamed variable context |

## 8. Checklist for Creating Packages and Imports

- Choose packages by business domain or component, using a unique namespace for widely distributed libraries.
- Place consistent package declarations in all files belonging to the same package.
- Use named packages for structured application code; reserve the unnamed package for small experiments.
- Choose single-type imports when wanting to make dependencies explicit; use wildcard or module imports when the scope is well understood and aligns with project conventions.
- Remember that package wildcards do not import subpackages and imports are not shared across files.
- Check access modifiers and `exports` when a type is used from another package or module.
- Use valid identifiers and adhere to consistent conventions for packages, types, methods, fields, constants, and type parameters.
- Use fully qualified names when needing to eliminate ambiguity between types sharing a name.

## Official References

- [Java Language Specification, Java SE 27 — Chapter 3: Lexical Structure](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-3.html) — identifiers, Unicode, reserved keywords, and contextual keywords.
- [Java Language Specification, Java SE 27 — Chapter 6: Names](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-6.html) — fully qualified names, scope, and naming conventions for packages, modules, classes, methods, fields, and type parameters.
- [Java Language Specification, Java SE 27 — Chapter 7: Packages and Modules](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-7.html) — package declarations, unnamed package, import declarations, module imports, and module exports.
- [Java Language Changes for Java SE 27](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html) — status of language features by release.
- [JEP 511: Module Import Declarations](https://openjdk.org/jeps/511) — design and official status of module imports since Java 25.
