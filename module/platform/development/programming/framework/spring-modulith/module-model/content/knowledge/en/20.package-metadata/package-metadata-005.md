# How Package Metadata Differs from the Java Module System

Spring Modulith and the Java Platform Module System (JPMS) both help organize code into bounded parts, but they describe two different kinds of boundaries. Spring Modulith uses package-level metadata, typically declared in `package-info.java`, to model application modules inside a Spring Boot application. JPMS uses the `module-info.java` descriptor to define a Java module, the modules it requires, and the packages it exports or opens for reflection.

A project can use both mechanisms. JPMS manages readability and package access between Java modules; Spring Modulith describes and verifies business boundaries between application modules, which typically reside within the same application and the same Java module. Do not treat `@ApplicationModule` as an alternate syntax for `module-info.java`, or `@NamedInterface` as completely equivalent to `exports`.

Within **SPRING_MODULITH_MODULE_MODEL**, distinguishing the two mechanisms helps teams choose the right tool to define public APIs, control dependencies, and verify modular monolith architecture.

## 1. Two Mechanisms Solving Two Different Problems

Spring Modulith focuses on business module structure within a Spring application. JPMS focuses on Java platform module structure and JVM-level accessibility.

| Criterion | Spring Modulith package metadata | Java Platform Module System (JPMS) |
|---|---|---|
| Unit described | Application module in a Spring Boot application | Named Java module |
| Primary metadata file | `package-info.java` | `module-info.java` |
| Annotations/syntax | `@ApplicationModule`, `@NamedInterface` | `requires`, `exports`, `opens`, `uses`, `provides` |
| Scope | Base package and subpackages of a business module | All packages belonging to the Java module |
| Goal | Business boundaries, module APIs, and dependencies between application modules | Readability, package accessibility, and reflective access between Java modules |
| Verification method | `ApplicationModules.verify()` and architecture tests | Java compiler, module resolution, and JVM access rules |
| Creates separate JAR/module? | No | A Java module can be packaged as a modular JAR or run on the module path |

Spring Modulith can split an application into `orders`, `inventory`, and `customers` without creating three JARs or three processes. JPMS can define one Java module containing that entire application, and then govern which packages other Java modules can read.

## 2. `package-info.java` Stores Package-Level Metadata

In Java, `package-info.java` is the file dedicated to Javadoc and package annotations. During compilation, the compiler generates `package-info.class` to store package metadata. Spring Modulith uses package annotations to determine which package is an application module and which package is an exposed API.

For example, `orders/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::api"
)
package com.acme.shop.orders;
```

This file attaches metadata to the `com.acme.shop.orders` package. It declares that the `orders` module may only depend on the `api` named interface of the `inventory` module according to the stated rules.

A subpackage can be exposed via a named interface in `inventory/api/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("api")
package com.acme.shop.inventory.api;
```

Spring Modulith reads this metadata when building the `ApplicationModules` model. It does not change Java package names, create new Java modules, or package code into a separate artifact.

## 3. `module-info.java` Is the JPMS Descriptor

JPMS was introduced in Java 9. A Java module is described by `module-info.java` at the source/module root. The descriptor declares the module name, the modules it needs to read, and the packages that are exported or opened.

For example:

```java
module com.acme.shop {
    requires java.sql;

    exports com.acme.shop.orders.api;
    exports com.acme.shop.inventory.api;

    opens com.acme.shop.orders.persistence;
}
```

Meaning of the directives in the example:

- `requires java.sql` declares that this Java module needs to read the `java.sql` module.
- `exports com.acme.shop.orders.api` allows Java modules that read this module to access public types in the exported package.
- `opens com.acme.shop.orders.persistence` allows deep reflective access to that package under JPMS rules; it is not a compile-time API declaration equivalent to `exports`.

JPMS also has `uses` and `provides ... with ...` to describe consuming and providing services via Java Service Loader. This is a Java module-level mechanism, not how Spring Modulith application events or module dependencies are declared.

## 4. `@NamedInterface` Is Not the Same as `exports`

The two mechanisms look similar because both designate API packages, but their semantics differ.

`@NamedInterface("api")` tells Spring Modulith that the annotated package is a named interface of an application module. Consumers can reference it using a qualified dependency, such as `inventory::api`.

`exports` tells JPMS that a package is exported from a Java module so that other Java modules permitted to read that module can access public types in the package.

| Question | `@NamedInterface("api")` | `exports ...` |
|---|---|---|
| Which system does it belong to? | Spring Modulith | JPMS |
| Owning unit | Application module | Java module |
| How is it referenced? | `inventory::api` | Exported package name, along with Java module readability |
| Purpose | Defines the API surface of an application module | Allows other Java modules to access public types in the package |
| Checks business dependencies? | Can participate in `ApplicationModules.verify()` | Unaware of Spring Modulith business concepts |

If a project uses both mechanisms, a package may need both `@NamedInterface("api")` in `package-info.java` and `exports com.acme.shop.inventory.api` in `module-info.java`, depending on consumers and deployment setup. The Spring Modulith annotation does not automatically export a package for JPMS; the `exports` directive does not automatically create a named interface in the Spring Modulith model either.

## 5. Spring Modulith's `OPEN` Is Not the Same as JPMS's `opens`

This pair of terms is very easy to confuse:

| Concept | Meaning |
|---|---|
| `@ApplicationModule(type = OPEN)` | Relaxes architectural boundaries of the application module; types in the module are placed into the unnamed interface, except types explicitly assigned to a separate named interface; other modules can access internal types in the Spring Modulith model |
| `opens package.name` in `module-info.java` | Allows deep reflective access to a Java module's package under JPMS rules |

`OPEN` does not grant reflection permissions for frameworks on the module path. `opens` does not make a package a public Spring Modulith API and does not make `ApplicationModules.verify()` accept internal dependencies.

For example, if the `inventory` module is `CLOSED` while JPMS opens the persistence package for reflection:

```java
// module-info.java
module com.acme.shop {
    opens com.acme.shop.inventory.persistence;
}
```

Spring Modulith will still treat `inventory.persistence` as internal and reject another module directly referencing types there. The `opens` directive only satisfies framework or library reflective access needs in a JPMS context.

Conversely, marking an application module `OPEN` does not automatically export internal packages to another Java module. JPMS still requires the appropriate directives, and Java visibility rules remain in effect.

## 6. Both Mechanisms Can Coexist

A modular monolith application can use a single Java module while being split into multiple Spring Modulith application modules:

```text
Java module: com.acme.shop
│
├── Spring Modulith module: orders
│   ├── com.acme.shop.orders
│   └── com.acme.shop.orders.internal
│
├── Spring Modulith module: inventory
│   ├── com.acme.shop.inventory
│   ├── com.acme.shop.inventory.api
│   └── com.acme.shop.inventory.internal
│
└── Spring Modulith module: customers
    ├── com.acme.shop.customers
    └── com.acme.shop.customers.internal
```

In this organization:

- `module-info.java` manages readability/access of `com.acme.shop` with respect to other Java modules.
- `package-info.java` files manage metadata for `orders`, `inventory`, `customers`, and named interfaces.
- `ApplicationModules.verify()` checks dependencies between application modules within the application.
- The Java compiler and JVM still enforce JPMS if the application is compiled/run as a named module on the module path.

The two mechanisms complement each other. JPMS does not replace modeling business boundaries at the package level. Nor does Spring Modulith replace the Java module descriptor when a project needs platform-level control over readability, exports, or reflection.

## 7. JPMS Does Not Create Business Boundaries Within the Same Java Module

Suppose `orders` and `inventory` both live in the `com.acme.shop` Java module. Within the same Java module, code can reference public types in another package even if that package is not `exports`-ed outside the Java module. `exports` primarily controls access from other Java modules, not fine-grained access between packages inside the same Java module.

Therefore, if `orders` imports `com.acme.shop.inventory.internal.InventoryRepository`, JPMS may not prevent it when both packages belong to the same `com.acme.shop`. Spring Modulith can detect that dependency and reject it if `inventory` is `CLOSED`.

This is why Spring Modulith is useful in a modular monolith: it checks logical boundaries finer than the boundary of a Java module or a JAR.

## 8. Comparing Enforcement and When Violations Are Detected

The two mechanisms differ in both where and when checks occur:

| Scenario | JPMS | Spring Modulith |
|---|---|---|
| Consumer does not `requires` a needed Java module | Compiler/module resolution reports readability error | Does not apply JPMS `requires` rules |
| Consumer accesses an unexported package from another Java module | Compiler/runtime rejects per JPMS | May be irrelevant if the package is still a valid API at the application module level |
| Consumer in the same Java module accesses an internal package of another application module | JPMS typically does not block merely because the package is unexported | `verify()` can detect a violation if the target module is `CLOSED` |
| Consumer depends on a disallowed named interface | JPMS is unaware of Modulith's `allowedDependencies` | `verify()` checks application module rules |
| Framework needs deep reflection into a package on the module path | Requires appropriate `opens` | `@ApplicationModule(type = OPEN)` does not solve this |

Spring Modulith is typically used as an architecture check in tests or build verification. It does not replace JPMS compiler enforcement. Conversely, JPMS does not understand `ApplicationModule`, `NamedInterface`, `allowedDependencies`, or event dependencies between application modules.

## 9. Example of a Module Using Both Types of Metadata

An application module base package can declare Spring Modulith metadata in `package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "customers::api"
)
package com.acme.shop.orders;
```

`customers` API package:

```java
@org.springframework.modulith.NamedInterface("api")
package com.acme.shop.customers.api;
```

The Java module descriptor can export API packages that other Java modules need to access:

```java
module com.acme.shop {
    exports com.acme.shop.customers.api;
    exports com.acme.shop.orders.api;
}
```

In this example, `allowedDependencies` controls the dependency between the `orders` application module and the `customers::api` named interface. `exports` controls which packages are accessible to other Java modules. Both declarations may be needed if consumers exist at both levels, but they do not stay in sync automatically.

If all application modules reside in the same Java module and there are no external Java module consumers, exporting packages solely so internal packages can call each other is usually unnecessary. Spring Modulith can still check boundaries between internal application modules.

## 10. How to Verify Spring Modulith and JPMS

For Spring Modulith, build the model from the application class and verify dependencies:

```java
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules.of(ShopApplication.class).verify();
```

For JPMS, inspect `module-info.java` and compile/run the application on the module path. You can use Java tools like `jdeps` to analyze module/package-level dependencies and inspect the descriptor packaged in the modular JAR.

A verification workflow for a project using both mechanisms might include:

1. Run compilation or tests on the module path to confirm `requires`, `exports`, and `opens` are appropriate.
2. Run `ApplicationModules.verify()` to confirm application module boundaries and `allowedDependencies`.
3. Verify that API packages are exposed appropriately at both layers if consumers need them.
4. Test Spring reflection, configuration binding, and bean creation if the application runs on the JPMS module path.
5. Review `package-info.java` and `module-info.java` changes together when moving packages or changing APIs.

A successful compilation should not be treated as proof that Spring Modulith boundaries are valid. Likewise, a passing `ApplicationModules.verify()` run should not be treated as proof that JPMS readability or reflective access is configured properly.

## 11. Common Misconceptions

- **“`package-info.java` is a Java module descriptor.”** Incorrect. It is a package-level metadata/Javadoc file; the JPMS descriptor is `module-info.java`.
- **“`@ApplicationModule` creates a Java module.”** It marks an application module in the Spring Modulith model, not a module-info or modular JAR.
- **“`@NamedInterface` is equivalent to `exports`.”** One identifies an application module's API; the other exports a package from a Java module.
- **“`type = OPEN` is equivalent to `opens`.”** `OPEN` relaxes Spring Modulith architectural boundaries; `opens` allows reflective access under JPMS.
- **“If JPMS splits modules, Spring Modulith is unnecessary.”** If multiple application modules live inside one Java module, JPMS does not govern internal dependencies between them the way Spring Modulith does.
- **“Spring Modulith replaces `requires`.”** Spring Modulith does not manage readability between Java modules.
- **“Exporting a package is enough for a dependency to be allowed.”** A package exported in JPMS can still violate Spring Modulith's `allowedDependencies` or module boundaries.
- **“An application must choose only one of the two.”** Both mechanisms can coexist as long as build/runtime and metadata are configured properly for each layer.

## Conclusion

Spring Modulith package metadata and JPMS Java module descriptors serve two different boundary levels. `package-info.java` with `@ApplicationModule` and `@NamedInterface` describes application modules, APIs, and dependencies within a Spring Boot application. `module-info.java` with `requires`, `exports`, and `opens` describes readability, package access, and reflective access between Java modules. Both mechanisms can coexist: JPMS guards boundaries at the Java module level, while Spring Modulith checks finer-grained business boundaries inside the application. Use the right mechanism for each goal and verify both if the project uses them together.

## References

- [Spring Modulith — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — ApplicationModule annotation API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html)
- [Spring Modulith — NamedInterface annotation API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/NamedInterface.html)
- [Oracle Java — The Java Module System](https://docs.oracle.com/javase/9/docs/api/java/lang/module/package-summary.html)
- [Oracle Java — Module Declaration](https://docs.oracle.com/javase/specs/jls/se21/html/jls-7.html#jls-7.7)
- [Oracle Java — Module System](https://dev.java/learn/modules/)
