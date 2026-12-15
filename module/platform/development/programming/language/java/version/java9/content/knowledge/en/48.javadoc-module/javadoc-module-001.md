# Documenting `module-info` and Exported Packages (Java 9+)

Since Java 9, the Java Platform Module System (JPMS) has allowed each **named module** to declare its dependencies and the part of its API that it exposes for external use. When releasing a library that includes `module-info.java`, Javadoc documentation must help users answer three questions: **what this module solves**, **which packages constitute the public API**, and **how the exported types/methods should be used**.

Two special files you need to master are **`module-info.java`** and **`package-info.java`**. The first describes the module and its `requires`/`exports`/`opens`/`uses`/`provides` declarations; the second contains the Javadoc for **a specific package**. Documentation for a class/interface/record is still written right next to the type and member declarations. All of these mechanisms are still supported by the JDK and remain the standard way to document the API of a named module.

**Learning outcomes:** you can write Javadoc for `module-info.java` and `package-info.java`, distinguish `exports` packages from internal packages, build a real Java 17+ module, run `javadoc` to emit only the public API, read the generated HTML pages, and avoid inadvertently promising support for non-API components in your documentation.

## 1. Boundaries Between Modules, Packages, and Public Types

Do not conflate these three concepts:

| Level | Where Declared/Documented | Purpose | Generated Javadoc Page |
| --- | --- | --- | --- |
| **Module** | `module-info.java` | States the role, high-level contract, dependencies, and exported packages | `<module-name>/module-summary.html` |
| **Package** | `package-info.java` | States the functionality, usage guidelines, and relationships among types in the package | `<module-name>/<package-path>/package-summary.html` |
| **Types and members** | `GreetingService.java` with `/** ... */` Javadoc | Describes how to call, parameters, return values, errors, and API guarantees | `<module-name>/<package-path>/GreetingService.html` |

For example, suppose module `com.example.greeting` has packages `com.example.greeting.api` and `com.example.greeting.internal`. If `module-info.java` contains:

```java
module com.example.greeting {
    exports com.example.greeting.api;
}
```

then other modules can read the **public** types in the `api` package. Conversely, a `public` class in the `internal` package **still does not become part of the named module's public API** when the package is not exported via `exports`. The `public` keyword is a type-level access rule; `exports` opens the package boundary at the module level. **Both** are required for an ordinary public type to be used directly by an external module.

A practical rule: write Javadoc for what **library consumers are actually allowed to depend on**. Content in internal packages may be commented for maintainers, but do not describe it as a stable API contract.

## 2. Writing the Description for `module-info.java`

The module's Javadoc description is placed **immediately before the `module` declaration**, using `/** ... */` comment syntax. This is the overview documentation, not an arbitrary comment inside the declaration block.

Example:

```java
/**
 * Cung cấp API tạo lời chào để ứng dụng khác sử dụng.
 *
 * <p>Chỉ các gói được khai báo {@code exports} mới thuộc API
 * công khai dành cho các mô-đun khác.
 *
 * @since 1.0
 */
module com.example.greeting {
    exports com.example.greeting.api;
}
```

Meaning:

- The first sentence **accurately summarizes the module's responsibility**; Javadoc uses the first sentence as the short description where appropriate.
- The rest explains the usage contract and the exposed scope. For a large library, this is the place to present module-wide principles, link to key packages, or provide a brief getting-started guide.
- `@since 1.0` is the **library API** version that introduced the functionality; there is no need to use the JDK version number unless that matches the library's release convention.
- `exports com.example.greeting.api;` is an **actual Java declaration enforced by the module system**; Javadoc cannot "open" a package on its own if the module has not exported it.
- `module-info.java` is a special Java file, typically placed at the source root of a named module. The exact directory layout depends on the build tool, but the module descriptor does not belong to a Java package.

What is worth writing in module-level Javadoc: the library's purpose, API entry points, main packages, assumptions/limitations that affect callers, compatibility rules, and valuable reference links. There is no need to verbatim copy the `exports`/`requires` list: Javadoc already renders the module declarations table and the compiler understands them as well.

**Distinguishing documentation from behavior:** editing the Javadoc description does not change runtime accessibility; changing `exports`/`requires` in the descriptor can alter the API and compatibility even if the Javadoc has not been updated yet.

## 3. Writing `package-info.java` for an API Package

The `package-info.java` file resides **in the same directory as the package's classes** and usually contains only the Javadoc comment followed by the `package ...;` declaration:

```java
/**
 * API công khai để tạo lời chào.
 *
 * <p>Bắt đầu với {@link com.example.greeting.api.GreetingService}.
 * Các lớp trong gói internal không thuộc API được xuất.
 *
 * @since 1.0
 */
package com.example.greeting.api;
```

This file describes **the entire package**, for example: which types serve as entry points, how to combine them, parameter conventions, thread-safety rules, exception handling, or environmental preconditions. It should not duplicate the Javadoc of individual methods.

Notes:

- The line `package com.example.greeting.api;` identifies the package being documented. The name must match the source directory and the classes in the same package.
- The `/** ... */` doc comment goes **immediately before the package declaration**. Regular `// ...` comments do not become the Javadoc package description.
- The `{@link com.example.greeting.api.GreetingService}` tag creates a link to the corresponding API element when Javadoc can resolve the reference. Use `{@code ...}` to display class names, method names, or code snippets as code without creating a link.
- Package-level annotations may be placed here, after the Javadoc and before `package`, if the API genuinely needs them; that is a Java language feature, not a reason to create an extra `PackageInfo` class.
- Place only one `package-info.java` file per package within a single source set that has a unified package declaration.

**Do not use `package-info` to "export" a package.** A thoroughly documented package remains an internal package if the module descriptor does not export it. Conversely, an exported package without `package-info.java` is still public API; it simply lacks the context that helps users use it properly.

## 4. Javadoc on Types and Methods: Contract Details

Once the module documentation points to the right package to start with and the package page points to the right types to use, the Javadoc on **types and methods** must answer callers' concrete questions.

Example of an exported type:

```java
package com.example.greeting.api;

import com.example.greeting.internal.GreetingFormatter;

/**
 * Tạo lời chào từ tên người nhận.
 *
 * @since 1.0
 */
public final class GreetingService {
    private GreetingService() { }

    /**
     * Tạo lời chào tiếng Việt.
     *
     * @param name tên người nhận, không được rỗng
     * @return lời chào đã chuẩn hóa
     * @throws IllegalArgumentException nếu {@code name} là null hoặc rỗng
     */
    public static String greet(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("name must not be blank");
        }
        return GreetingFormatter.format(name.trim());
    }
}
```

In a public API's documentation, accurately describe:

- `@param`: whether the parameter may be `null` or whitespace-only, and how it is normalized/transformed.
- `@return`: the return value and its meaning, including bounds of the returned data.
- `@throws`: error conditions that are meaningful to the caller.
- `@since`: the **library** version milestone where the API was introduced.
- `{@link ...}`: links to related types or methods in the same API when the reader needs further information.

If the API has immutability guarantees, thread safety, resource ownership, resource-closing requirements, blocking conditions, or service-provider interactions, document them on the appropriate class or method. Do not turn volatile internal details into API promises.

**Javadoc does not replace testing:** the `@throws` conditions or input constraints in comments must be consistent with the executable code. The `javadoc` tool can catch broken tags or links, but it cannot prove that every business claim in a comment holds true.

## 5. Complete Java 17+ Example: Two Modules, One Exported Package

The example below is completely self-contained and requires no external dependencies beyond the JDK. The library module `com.example.greeting` exports its API, while the application module `com.example.consumer` consumes it. A helper carries the `public` modifier but sits inside an unexported package to clearly demonstrate the difference between a **public class** and an **exported package**.

Directory structure to create in the working directory:

```text
javadoc-module-demo/
└── src/
    ├── com.example.greeting/
    │   ├── module-info.java
    │   └── com/example/greeting/
    │       ├── api/
    │       │   ├── package-info.java
    │       │   └── GreetingService.java
    │       └── internal/
    │           └── GreetingFormatter.java
    └── com.example.consumer/
        ├── module-info.java
        └── com/example/consumer/
            └── Main.java
```

### 5.1. Library Module

The file `src/com.example.greeting/module-info.java` contains the exact code from Section 2:

```java
/**
 * Cung cấp API tạo lời chào để ứng dụng khác sử dụng.
 *
 * <p>Chỉ các gói được khai báo {@code exports} mới thuộc API
 * công khai dành cho các mô-đun khác.
 *
 * @since 1.0
 */
module com.example.greeting {
    exports com.example.greeting.api;
}
```

File `src/com.example.greeting/com/example/greeting/api/package-info.java`:

```java
/**
 * API công khai để tạo lời chào.
 *
 * <p>Bắt đầu với {@link com.example.greeting.api.GreetingService}.
 * Các lớp trong gói internal không thuộc API được xuất.
 *
 * @since 1.0
 */
package com.example.greeting.api;
```

File `src/com.example.greeting/com/example/greeting/api/GreetingService.java`:

```java
package com.example.greeting.api;

import com.example.greeting.internal.GreetingFormatter;

/**
 * Tạo lời chào từ tên người nhận.
 *
 * @since 1.0
 */
public final class GreetingService {
    private GreetingService() { }

    /**
     * Tạo lời chào tiếng Việt.
     *
     * @param name tên người nhận, không được rỗng
     * @return lời chào đã chuẩn hóa
     * @throws IllegalArgumentException nếu {@code name} là null hoặc rỗng
     */
    public static String greet(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("name must not be blank");
        }
        return GreetingFormatter.format(name.trim());
    }
}
```

File `src/com.example.greeting/com/example/greeting/internal/GreetingFormatter.java`:

```java
package com.example.greeting.internal;

/** Chi tiết triển khai không được export ra ngoài mô-đun. */
public final class GreetingFormatter {
    private GreetingFormatter() { }

    /** Trả về lời chào đã ghép. */
    public static String format(String name) {
        return "Xin chào, " + name + "!";
    }
}
```

This is an implementation detail **used by its own module**. It is a `public` class for code-organization reasons in the example, but another module cannot `import com.example.greeting.internal.GreetingFormatter;` under JPMS rules because `com.example.greeting.internal` is not exported. When running Javadoc in public mode in the next section, this internal page also does not appear in the generated API output.

### 5.2. Consumer Module

File `src/com.example.consumer/module-info.java`:

```java
module com.example.consumer {
    requires com.example.greeting;
}
```

File `src/com.example.consumer/com/example/consumer/Main.java`:

```java
package com.example.consumer;

import com.example.greeting.api.GreetingService;

public class Main {
    public static void main(String[] args) {
        System.out.println(GreetingService.greet("Java"));
    }
}
```

The consumer module declares `requires com.example.greeting;` and uses a type in the exported package, so it compiles. If you change the import to the class in `internal`, compilation of the **consumer module** is rejected because the package is not exported, even though the internal class is declared `public`.

### 5.3. Compiling and Running

From the `javadoc-module-demo` directory (the directory containing `src`), run these exact two commands using JDK 17+:

```bash
javac -encoding UTF-8 -d out --module-source-path src --module com.example.greeting,com.example.consumer
java --module-path out --module com.example.consumer/com.example.consumer.Main
```

Exact stdout:

```text
Xin chào, Java!
```

Explanation:

- `--module-source-path src` tells the compiler how to locate sources by module-name directory under `src`.
- `--module com.example.greeting,com.example.consumer` specifies the two modules to compile; output is placed in `out`.
- `java --module-path out` lets the runtime find the compiled modules in `out`.
- `--module com.example.consumer/com.example.consumer.Main` selects the module and main class to execute.
- In code, classes in an internal package can still be called **within the same module**; it is the boundary between two modules that enforces the `exports` restriction.

## 6. Generating Public Javadoc for the Module

From the same directory containing `src`, run:

```bash
javadoc -quiet -Xdoclint:all -encoding UTF-8 -docencoding UTF-8 -charset UTF-8 -d docs --module-source-path src --module com.example.greeting --show-packages exported --show-types public --show-members public --show-module-contents api
```

This is a **complete single-line command** that works in both Unix shells and PowerShell when invoked from the project directory. It requires only a JDK with the `javadoc` tool. You do not need to run the application before generating docs, though the example compiled and ran it to verify the module relationship.

| Option | Practical Meaning |
| --- | --- |
| `-d docs` | Output directory for the generated HTML |
| `--module-source-path src` | Source root structure where each top-level directory is a named module |
| `--module com.example.greeting` | Emits Javadoc only for the **library module**, without generating documentation for the consumer |
| `--show-packages exported` | Selects exported packages; excludes internal packages from this API documentation |
| `--show-types public` | Selects public types within the selected packages |
| `--show-members public` | Selects public members; a library might also want `protected` when its public API is designed for inheritance |
| `--show-module-contents api` | Focuses the module page on API contents |
| `-Xdoclint:all` | Enables strict Javadoc checking to catch syntax, HTML, and reference issues |
| `-encoding`, `-docencoding`, `-charset UTF-8` | Reads sources and emits HTML using UTF-8, preserving Vietnamese diacritics properly |
| `-quiet` | Suppresses progress messages, making warnings and errors easier to spot |

The Javadoc tool **has been verified to run successfully with `-Xdoclint:all`** on the entire example above using JDK 24.

### 6.1. Inspecting the Output Pages

When the command succeeds, the key paths to inspect include:

```text
docs/
├── index.html
└── com.example.greeting/
    ├── module-summary.html
    └── com/example/greeting/api/
        ├── package-summary.html
        └── GreetingService.html
```

- `docs/com.example.greeting/module-summary.html`: contains the description from `module-info.java`'s comment and the list of exported packages/API.
- `docs/com.example.greeting/com/example/greeting/api/package-summary.html`: contains the description from `package-info.java` and the `GreetingService` type.
- `docs/com.example.greeting/com/example/greeting/api/GreetingService.html`: contains the type description and the `greet` method, `@param`, `@return`, and `@throws`.
- `docs/com.example.greeting/com/example/greeting/internal/GreetingFormatter.html`: **does not appear** in the API Javadoc generated with `--show-packages exported`.

This is the **result verified using the JDK 24 tool** with the given example structure. CSS/JS files, index files, and page layout also depend on the Javadoc version, so do not treat specific file counts or CSS structures as a stable contract.

### 6.2. What If You Intentionally Need Internal Documentation?

For documentation intended strictly for maintainers, you can use:

```bash
javadoc -quiet -Xdoclint:all -d docs-internal --module-source-path src --module com.example.greeting --show-packages all --show-types public --show-members public --show-module-contents all
```

This is an **internal documentation mode** to consider, not how you publish a public SDK for consumers. `--show-packages all` widens the package scope to be documented; `--show-module-contents all` requests more detailed module contents. These two options change the **set of generated Javadoc pages**; they **do not modify** the `module-info.java` descriptor and do not make internal packages importable from other modules.

If you use Gradle/Maven/an IDE to generate docs instead of invoking `javadoc` directly, map these options to your actual build configuration and verify that the source/module paths match how the project is organized. The `src/<module-name>/...` layout here is a standalone learning structure; not every project is required to use an identical directory layout.

## 7. Understanding Exported Boundaries in JPMS

### 7.1. `exports`, `exports ... to`, and `opens`

| Declaration | Primary Access Rule | Effect on Documentation |
| --- | --- | --- |
| `exports p.api;` | Modules that read this module can access public types in `p.api` according to Java rules | Package belongs to the publicly exported API |
| `exports p.spi to partner.module;` | Only the listed modules receive the qualified export | Contract intended for designated consumers, not a general API for every module |
| `opens p.model;` | Allows deep reflection into the package when runtime rules are met | Does not mean external code can compile against public types as with `exports` |
| Package exists without `exports`/`opens` | Package is encapsulated inside the module and not exposed via these directives | Does not become a public package by default merely by having Javadoc or a `public` class |

**Distinguishing from `requires`:** `requires other.module;` specifies which module the current module **depends on**, not which packages of the current module are exported. `requires transitive` makes other modules read the dependency transitively; use it only when public API signatures and module design genuinely require it, not merely to make another module show up in Javadoc.

**Distinguishing from `open module`:** this is an open mode for reflection and does not mean every package is automatically exported for compile-time type-access rules. A package name may contain `public` types yet still not belong to the compile-time API of external modules.

### 7.2. Javadoc for `uses`/`provides` Services

A module that consumes or provides a service via `ServiceLoader` may include `uses ServiceType;` and `provides ServiceType with ImplType;` directives. Inside **the Javadoc comment of `module-info.java`**, these tags have also been supported since Java 9:

- `@uses fully.qualified.ServiceType description`: what service the module uses, what characteristics it requires, or its behavior when no provider is present.
- `@provides fully.qualified.ServiceType description`: which implementation the module provides and how users discover/obtain the provider.

These two tags serve to **document** the corresponding service declarations; they do not replace the `uses`/`provides` clauses in the module descriptor. Add them only when the module **actually** declares services; the greeting library example above does not use SPI, so it omits these tags.

For a public library API, readers need to know what is part of the module service contract and what is an implementation detail. You may document service lifecycle, resource-usage, or thread-safety requirements, but do not declare an internal implementation to be a public component unless that is an intentional part of the contract.

## 8. Writing Content at the Right Level

| Content | Where Should It Go? | Why? |
| --- | --- | --- |
| Module purpose and high-level guarantees | `module-info.java` | It is the entry point of module documentation |
| List of exported packages | `exports` declarations in `module-info.java` | Source of truth for both the module system and Javadoc |
| How types in a package work together, package use cases | `package-info.java` | Users read the package page to understand a group of APIs |
| Meaning of a class/interface, thread safety, and lifecycle | Comment immediately before the type declaration | Avoids placing guarantees far from the corresponding API |
| Parameter, result, and error contracts | Comment on the constructor/method | Ensures callers find it right at the call site they are inspecting |
| Describing module services that actually have `uses`/`provides` | Module comment with `@uses`/`@provides` | Associates the service accurately with the module |
| Long guides / supporting architecture docs | Supplementary docs linked from the module/package | Keeps Javadoc pages focused enough for reference lookup |

When using Javadoc syntax, keep the first sentence as a meaningful summary and prefer linking to elements that actually exist. For example, `{@link com.example.greeting.api.GreetingService}` creates a link to the class; `{@code exports}` formats code without asking the resolver to locate an element named "exports". When specifying library versions, use `@since` according to actual release history rather than writing an arbitrary number that does not match the codebase.

A polished Javadoc page with the **wrong API scope** can still be harmful: consumers may believe they are allowed to import internal packages or rely on unpromised implementation details. Checking `module-info.java`, the generated module/package pages, and compilation from a consumer module are three complementary checks.

## 9. Checking Documentation Quality at Release Time

A sound workflow for a library with a named module:

1. **Finalize the module API:** review `exports`, qualified exports, public types, and dependencies that genuinely appear in public signatures.
2. **Write module documentation:** purpose, API structure, and starting points. Write `package-info.java` in each package where users need usage context.
3. **Add details on types/methods:** input preconditions, return values, exceptions, and testable guarantees.
4. **Generate docs in API mode:** `--show-packages exported`, appropriate type/member visibility, and `--show-module-contents api`.
5. **Run DocLint:** enable `-Xdoclint:all`; fix unresolved links, misplaced tags, comments missing required information, or invalid HTML.
6. **Open the actual HTML:** inspect the generated module, package, and type pages, links, and hierarchies; verify that internal packages do not appear unexpectedly.
7. **Compile a consumer module:** verify that the public API is actually usable via `requires`/`exports`; add behavioral tests for the guarantees described in Javadoc.
8. **Maintain alongside library versions:** documentation should be built from the same revision/source as the released binary; update Javadoc and release notes whenever the public API changes.

Another quality option is generating internal docs for maintainers, but **accidentally publishing the internal build** can cause users to depend on unstable names. Use distinct artifact directories and distribute only the API build when publishing a public SDK.

## 10. Common Mistakes and How to Fix Them

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Placing Javadoc after `module ... {` or before an `exports` directive instead of before `module` | Does not become the module's main description | Place `/** ... */` immediately before the `module` declaration |
| Having `package-info.java` but forgetting `exports` | Package remains inaccessible from consumer modules | Review the descriptor; export only packages designed as API |
| Assuming a `public` class in an internal package is automatically importable | Compilation fails in external modules | Check both the type's modifier and the package's `exports` |
| Thinking `opens p;` is equivalent to `exports p;` | Misunderstands reflection vs. compile-time accessibility | Use `exports` for public API; `opens` serves scoped reflection |
| Using `// ...` comments instead of `/** ... */` Javadoc | Does not generate the expected description | Use documentation comments in the proper places |
| Placing the package description on an arbitrary class | Package page lacks a description, content is in the wrong place | Use `package-info.java` |
| Creating a `PackageInfo` class to document a package | Not standard package Javadoc syntax | Write `package-info.java` with the `package` declaration |
| Using `{@link ...}` to a type outside the module or in an undocumented package | Link cannot be resolved or creates hard-to-follow docs | Check links with DocLint and the generated Javadoc scope |
| Using `-private` / `--show-packages all` when publishing a public SDK | Can inadvertently expose internal APIs | Choose `--show-packages exported` and appropriate visibility |
| Assuming `--show-packages all` causes a package to be exported | Confuses a documentation tool with Java access control | Edit `module-info.java` if you genuinely need to open an API |
| Forgetting `-encoding UTF-8` with Vietnamese comments | Can cause character corruption depending on environment | Standardize UTF-8 for both source and output |
| Writing `@since 9` merely because JPMS is a Java 9 feature | Inaccurate library release history | Set `@since` to the actual product version |
| Ignoring DocLint warnings because pages still generate | Broken links, contracts, and documentation structure | Address meaningful warnings and inspect the generated HTML |
| Assuming Javadoc proves the API behaves correctly | Comments can diverge from code | Combine with unit tests and consumer compilation |

## 11. Self-Check Questions

**Question 1.** A named module has `public class InternalFormatter`, but its package does not appear in `exports`. Can an external module import it directly?  
**Answer:** Not under normal JPMS access rules. The `public` modifier does not cross the `exports` boundary.

**Question 2.** To generate an overview description page for an entire named module, where must the comment be placed?  
**Answer:** In `module-info.java`, using `/** ... */` immediately before the `module ... { }` declaration.

**Question 3.** To describe the group of types in an API package and link from the package page to the main class, which file do you use?  
**Answer:** `package-info.java` with `package ...;` and the corresponding `{@link ...}` tag.

**Question 4.** Does `--show-packages all` automatically allow importing internal packages?  
**Answer:** No. It only changes the scope of the generated documentation; actual access rights come from the module descriptor and Java language rules.

**Question 5.** Why should you also compile a consumer module?  
**Answer:** To verify `requires`/`exports` and external API usability, which inspecting Javadoc HTML alone cannot guarantee.

**Question 6.** At what level are `@uses` and `@provides` used?  
**Answer:** They document services in the module comment alongside the corresponding `uses`/`provides` directives; they do not replace the directives themselves.

**Question 7.** If you want to document an API designed for inheritance, should you always pass `--show-members public`?  
**Answer:** Not necessarily. `protected` members can be part of a public class's extension contract; choose `protected` visibility when they belong to an API designed for subclasses. The example only has public methods, so it uses `public` to keep the scope clear.

## Official References and Tools Still Applicable

- [JDK 27 — The javadoc Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javadoc.html): `--module-source-path`, `--module`, `--show-packages`, `--show-types`, `--show-members`, and documentation generation options.
- [JDK 26 — Documentation Comment Specification for the Standard Doclet](https://docs.oracle.com/en/java/javase/26/docs/specs/javadoc/doc-comment-spec.html): `/** ... */` syntax, `@since`, `@param`, `@uses`, `@provides`, `{@link ...}`.
- [JDK 26 — The javac Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html): module source layout and compiling with `--module-source-path`.
- [JDK 26 — Java Language Specification, Chapter 7: Packages and Modules](https://docs.oracle.com/javase/specs/jls/se26/html/jls-7.html): semantics of `requires`, `exports`, `opens`, `uses`, and `provides`.
- [JDK 25 — jdk.javadoc.doclet API](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.javadoc/jdk/javadoc/doclet/package-summary.html): principles behind API documentation scope options.

**Key takeaway:** `module-info.java` describes and declares the **module boundary**, `package-info.java` explains the **packages users are allowed to use**, and type/method Javadoc explains **detailed usage**. Accurate public documentation must reflect `exports` faithfully and be verified against both the generated HTML and consumer-module compilation.
