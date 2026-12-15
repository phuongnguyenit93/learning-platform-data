# Modular Javadoc: Module Summary Pages and Dependency Relationships (Java 9+)

## 1. Why Does Javadoc Need a Page per Module?

Since Java 9, the **Java Platform Module System (JPMS)** has allowed an application or library to split its code into **named modules**. Each module declares its name, the modules it needs to read, the packages exposed externally, and its service relationships in `module-info.java`.

Before reading a specific class, library consumers often need answers to higher-level questions:

- What problem does this module solve?
- Which packages does it export and why?
- Which other modules are needed to use it?
- If one library exposes types from a second library in its API, can users read the second library through a transitive dependency?
- Which services does the module provide or consume via `ServiceLoader`?

The **module summary page** in Javadoc helps answer those questions. With the modern Standard Doclet, API documentation consists of an **Overview page for the entire documentation set** and an **individual page for each module**; from there, readers navigate to packages, classes/interfaces, and API members.

Navigation model:

```text
docs/index.html                ← documentation set overview page
  |
  +── tutorial.model/module-summary.html
  |       +── exported packages
  |       +── module-info.java description
  |
  +── tutorial.service/module-summary.html
  |       +── exported packages
  |       +── requires transitive tutorial.model
  |       +── module graph (if generated/shown by Javadoc)
  |
  +── tutorial.app/module-summary.html
          +── requires tutorial.service
          +── other sections depending on doc scope
```

Javadoc **does not modify module structure on its own**. It reads descriptors and source code to generate explanatory pages. Actual dependency edges and access rights are determined by JPMS, the Java compiler, and the Java runtime.

## 2. How Do an Overview Page and a Module Page Differ?

### Overview: Entry Point for the Entire Documentation Set

The root page is normally `index.html`. When the documentation includes multiple named modules, it lists the modules included in the Javadoc run along with their summary descriptions. This is where readers find the right library before diving into details.

A Javadoc bundle also includes a **Search** box, an **Index**, and links to **All Packages** and **All Classes and Interfaces**; exact UI details may vary across JDK versions and doclets.

### Module Summary: One Page per Module

For example: `tutorial.service/module-summary.html`. This page may contain:

| Section | What Readers Find |
|---|---|
| Module name | The JPMS identifier, e.g. `tutorial.service` |
| Description | Introduction and guidance taken from the Javadoc comment placed before the `module` declaration |
| Packages | Exported packages and other package groups according to documentation generation options |
| Modules | Dependencies declared with `requires`, including modifiers such as `transitive` or `static` when within display scope |
| Services | Services used (`uses`) or implemented (`provides ... with`) by the module |
| Module Graph | Visualizes module relationships when the doc set / Standard Doclet includes this graph section |
| API links | Navigation to package, type, and related linked module documentation |

**Important note:** A given table or section does not necessarily appear on every page. It depends on the contents of `module-info.java`, how many modules were included in the documentation build, `javadoc` options, and the doclet version. For example, a module that declares no services will not have a meaningful services list; an internal package may also be hidden in public API documentation by default.

In the JDK's own Javadoc, you can inspect real-world examples such as:

- [Java SE/JDK Overview Page](https://docs.oracle.com/en/java/javase/26/docs/api/)
- [`java.sql` Module Page](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/module-summary.html)
- [`jdk.javadoc` Module Page](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.javadoc/module-summary.html)

These examples showcase descriptions, packages, `requires` relationships, and service tables depending on the module.

## 3. Source of the Module Page: `module-info.java` and Javadoc Comments

A typical module has a `module-info.java` file at the root of the module's source tree. Example:

```java
/**
 * Mô-đun cung cấp dịch vụ chào hỏi.
 *
 * <p>API của mô-đun nhận đối tượng người học từ
 * {@code tutorial.model} và trả chuỗi lời chào.
 *
 * <p>Ứng dụng chỉ cần khai báo phụ thuộc vào mô-đun này
 * để sử dụng API dịch vụ và các kiểu mô hình được xuất.
 */
module tutorial.service {
    requires transitive tutorial.model;
    exports tutorial.service.api;
}
```

This is the **complete content of a `module-info.java` file**, assuming module `tutorial.model` exists and package `tutorial.service.api` has source files. The `/** ... */` Javadoc comment must appear **immediately before the `module` declaration** for its description to show up on the module summary page.

In the snippet above:

- The first line of the Javadoc comment is the short summary, useful for display in the module list.
- Subsequent paragraphs explain the purpose, usage scope, and relationships between modules—information that a dependency diagram alone cannot easily convey.
- `requires transitive tutorial.model;` declares a transitive dependency (explained in Section 4).
- `exports tutorial.service.api;` allows other modules to access `public` types in that package, provided the consuming module has the required readability relationship.

**Authoring tip:** Open the module comment with "what the module does and what API users receive," and only then explain usage and dependency constraints. Merely repeating `requires`/`exports` as a raw list does not help readers understand the design.

For individual packages, write separate comments in `package-info.java`; for classes/interfaces, write Javadoc on their declarations. The three documentation levels complement one another:

```text
module-info.java  → Module overview, API boundaries, and dependencies
package-info.java → Package purpose, conventions, and concepts
Class.java        → Contracts for classes, methods, constructors, and fields
```

## 4. Reading Dependency Relationships Accurately: `requires`, `transitive`, `static`, and `exports`

Relationships on the module page reflect JPMS **declarations and the readability graph**. You must distinguish between a module dependency and package accessibility.

| Declaration | Current Meaning | How to Read It in Docs |
|---|---|---|
| `requires B;` | Current module reads module `B` | Direct dependency |
| `requires transitive B;` | Current module reads `B`; modules that read it also read `B` transitively | Transitive dependency, typically needed when public API uses types from `B` |
| `requires static B;` | Requires `B` at compile time, though it may be absent at runtime unless resolved by another path | Compile-time / optional runtime dependency |
| `exports p;` | Exposes `public` types in package `p` to modules that read the current module | Public API boundary |
| `exports p to B;` | Exports package `p` only to the named module(s) | Qualified export, not a general public API |
| `opens p;` | Allows deep reflective access to package `p` under JPMS rules | For reflection; **does not replace `exports`** for compile-time type usage |
| `uses Service;` | Declares that the module consumes a service | Service dependency |
| `provides Service with Impl;` | Declares a service implementation | Service provider relationship |

In the table above, `B` and `p` are illustrative names, not special literals.

### How Does `requires` Differ from `exports`?

For code in module A to reference `public` type `tutorial.model.api.Person` from module B, all of the following are normally required **simultaneously**:

1. A **can read** B (directly or via `requires transitive`).
2. B **exports the package containing the type** to A.
3. The type and members used have suitable Java access levels (for example `public`).

Having a `requires` edge alone does not mean every package of the depended-upon library is accessible. Unexported packages remain encapsulated at the module level.

### `requires transitive` and Indirect Dependencies

Suppose:

```text
tutorial.app
     │ requires
     ▼
tutorial.service
     │ requires transitive
     ▼
tutorial.model
     └── exports tutorial.model.api
```

- `tutorial.service` directly reads `tutorial.model`.
- `tutorial.app` declares **only** `requires tutorial.service;`.
- Because `tutorial.service` uses `requires transitive tutorial.model;`, module `tutorial.app` can also **read** `tutorial.model`.
- Because `tutorial.model` exports `tutorial.model.api`, code in `tutorial.app` can use the `Person` type from that package without adding a `requires tutorial.model;` line.

The readability graph after applying transitivity has more edges than the direct `requires` declarations. The module page may display "Requires", "Indirect Exports", or a Module Graph differently; **each label must be interpreted in its JPMS context**, without inferring from a diagram that all packages of a dependency are exposed.

Aside from explicit declarations, every named module implicitly depends on `java.base` (normally `requires java.base;` need not be written). Such foundational details may appear differently across analysis tools or diagrams.

## 5. Compilable and Runnable Three-Module Java 17+ Example

This example creates three standalone modules to clearly illustrate both **Javadoc module summary pages** and **transitive dependencies at compile time**:

- `tutorial.model` defines a public data type.
- `tutorial.service` provides a function using that type in its public API.
- `tutorial.app` uses both APIs while declaring only `requires tutorial.service`.

### Directory Structure

Create the following layout; top-level module directory names must match the names in `module-info.java`:

```text
demo/
└── src/
    ├── tutorial.model/
    │   ├── module-info.java
    │   └── tutorial/model/api/Person.java
    ├── tutorial.service/
    │   ├── module-info.java
    │   └── tutorial/service/api/Greetings.java
    └── tutorial.app/
        ├── module-info.java
        └── tutorial/app/Main.java
```

### Module 1: `tutorial.model`

**`src/tutorial.model/module-info.java`**

```java
/**
 * Cung cấp các kiểu dữ liệu dùng chung cho ứng dụng minh họa.
 *
 * <p>Package công khai chứa bản ghi Person của người học.
 */
module tutorial.model {
    exports tutorial.model.api;
}
```

**`src/tutorial.model/tutorial/model/api/Person.java`**

```java
package tutorial.model.api;

/**
 * Thông tin tối thiểu của một người học.
 *
 * @param name tên hiển thị của người học
 */
public record Person(String name) {}
```

The `record` keyword is a standard Java language feature; to align with the example, use JDK 17 or later.

### Module 2: `tutorial.service`

**`src/tutorial.service/module-info.java`**

```java
/**
 * Cung cấp dịch vụ tạo lời chào cho người học.
 *
 * <p>API công khai sử dụng kiểu Person từ tutorial.model,
 * vì vậy quan hệ requires transitive cho phép module sử dụng
 * dịch vụ đồng thời tham chiếu kiểu Person.
 */
module tutorial.service {
    requires transitive tutorial.model;
    exports tutorial.service.api;
}
```

**`src/tutorial.service/tutorial/service/api/Greetings.java`**

```java
package tutorial.service.api;

import tutorial.model.api.Person;

/** Tạo lời chào đơn giản. */
public final class Greetings {

    private Greetings() {}

    /**
     * Trả lời chào cho một người học.
     *
     * @param person người nhận lời chào
     * @return lời chào theo tên người học
     */
    public static String hello(Person person) {
        return "Hello, " + person.name();
    }
}
```

Here `Person` appears in the **public signature of `hello(Person)`**. This makes `requires transitive tutorial.model` a natural API decision: code calling `tutorial.service` typically also needs access to the `Person` type.

### Module 3: `tutorial.app`

**`src/tutorial.app/module-info.java`**

```java
/**
 * Ứng dụng minh họa lời chào và cách đọc quan hệ module.
 */
module tutorial.app {
    requires tutorial.service;
}
```

**`src/tutorial.app/tutorial/app/Main.java`**

```java
package tutorial.app;

import tutorial.model.api.Person;
import tutorial.service.api.Greetings;

/** Điểm bắt đầu chương trình. */
public final class Main {

    private Main() {}

    public static void main(String[] args) {
        System.out.println(Greetings.hello(new Person("Lan")));
    }
}
```

**Key observation:** `Main` imports `Person` from `tutorial.model.api`, yet `tutorial.app`'s `module-info.java` **does not declare a direct `requires` on `tutorial.model`**. This is valid because of `requires transitive` in `tutorial.service` and `exports` in `tutorial.model`.

### Compiling and Running

Run from the `demo/` directory containing `src/` as laid out above:

```bash
javac --release 17 -encoding UTF-8 \
  --module-source-path src \
  -d out \
  --module tutorial.model,tutorial.service,tutorial.app

java --module-path out \
  --module tutorial.app/tutorial.app.Main
```

Trailing `\` characters are **line continuations for Bash on Linux/macOS**. On Windows PowerShell, run the equivalent **single-line** commands:

```powershell
javac --release 17 -encoding UTF-8 --module-source-path src -d out --module tutorial.model,tutorial.service,tutorial.app
java --module-path out --module tutorial.app/tutorial.app.Main
```

**Expected stdout, based on the example code:**

```text
Hello, Lan
```

The program uses no external libraries or network I/O; its output relies solely on the `Person` record and `Greetings.hello`. If `requires transitive` is removed from the service module, the application module can no longer read `tutorial.model` via that dependency edge, and the example will fail to compile while `Main` directly references `Person`.

## 6. Generating Javadoc and Inspecting Module Summary Pages

Still in `demo/`, run:

```bash
javadoc -encoding UTF-8 -d docs \
  --module-source-path src \
  --module tutorial.model,tutorial.service,tutorial.app \
  --show-module-contents all \
  --show-packages all
```

Windows PowerShell can use a **single line**:

```powershell
javadoc -encoding UTF-8 -d docs --module-source-path src --module tutorial.model,tutorial.service,tutorial.app --show-module-contents all --show-packages all
```

Meaning of the command:

- `--module-source-path src`: where to find the module source trees; in the example, each `tutorial.*` subdirectory contains a `module-info.java`.
- `--module ...`: names of the **three modules to document**. This is a comma-separated list, not file paths.
- `-d docs`: output directory for HTML.
- `-encoding UTF-8`: decodes Vietnamese Javadoc comments consistently.
- `--show-module-contents all`: requests full detail for module declarations.
- `--show-packages all`: includes unexported packages in the generated documentation scope, useful so you can also inspect package `tutorial.app` in the demo. For **public API documentation**, you should normally restrict packages to exported ones to avoid exposing internal structure.

Once complete, the notable pages include:

```text
docs/
├── index.html
├── tutorial.model/
│   └── module-summary.html
├── tutorial.service/
│   └── module-summary.html
└── tutorial.app/
    └── module-summary.html
```

These are **representative paths** produced by the Standard Doclet; in practice, CSS, JavaScript, index, package, class, and supporting files are also generated.

Open `docs/index.html` in a browser and select `tutorial.service`. On its summary page, read the description, package list, and `requires transitive tutorial.model` relationship. Then select `tutorial.model` to see package `tutorial.model.api` and type `Person`.

**You do not have to navigate from index:** once you know a module's name, you can open `docs/tutorial.service/module-summary.html` directly. Cross-linking is most complete when all referenced modules are included in the documented set or linked to an external documentation bundle.

### Why Doesn't `Main`'s Package Appear in the Default API?

`tutorial.app` **does not `exports tutorial.app;`**, because the application is not meant to expose a public API to other modules. Javadoc in public mode typically focuses on exported packages. Using `--show-packages all` in this example lets you observe internal packages while learning; it is not a suggestion to add `exports` just to make them show up on a documentation website.

## 7. Reading Which Module Depends on Which

With the three-module model, two views should be kept distinct:

**Direct declarations in `module-info.java`**

```text
tutorial.app     --requires----------> tutorial.service
tutorial.service --requires transitive--> tutorial.model
tutorial.model   --exports-----------> tutorial.model.api
```

The `exports` arrow is **not a module dependency**: it describes a package exposed by a module. Therefore, package export relationships should be drawn separately when illustrating architecture.

**Readability relationships inferred by JPMS**

```text
tutorial.app
    ├── reads tutorial.service (direct requires)
    └── reads tutorial.model   (transitively via tutorial.service)

tutorial.service
    └── reads tutorial.model   (direct requires transitive)
```

The two perspectives answer two different questions:

- *Which dependencies does a module's source declare?* → Inspect the `requires` lines in `module-info.java` and the requires table.
- *Which modules' APIs can the application reference?* → Inspect the **readability graph after transitivity**, and check package `exports`.

If the Javadoc page includes a **Module Graph**, use it for quick navigation, then check the "Modules" table and JPMS definitions to confirm the relationships. A diagram is not a runtime configuration table and does not prove that optional modules will be present in an actual run.

### Indirect Dependencies Do Not Mean "All Child Modules"

For example, suppose `tutorial.service` adds `requires java.logging;` without `transitive`: `tutorial.app` **does not automatically read `java.logging` just because it reads `tutorial.service`**. When a dependency's types do not appear in the public API, a plain `requires` is usually preferable.

With `requires static`, a module may need to be provided at compile time but is not guaranteed to be present at runtime. Do not see a dependency name in Javadoc and assume it is resolved in every execution environment.

## 8. `javadoc` Options Related to Module Graphs and Module Contents

| Current Option | When to Use | Misconception to Avoid |
|---|---|---|
| `--module m1,m2` | Select the named modules to document | Does not mean "scan the entire module path and document everything" |
| `--module-source-path path` | Supply source trees for one or more modules | Must match the directory/source layout |
| `--module-path path` | Locate compiled modules that documented sources depend on | Does not automatically turn every JAR on the path into module pages |
| `--expand-requires transitive` | Expand the **set of documented modules** along transitive dependencies | Does not alter `requires` directives in code |
| `--expand-requires all` | Expand the documented module set along all dependencies | Can pull in a very large set of modules, including JDK modules |
| `--show-module-contents api` | Describe module contents at the API level | May hide declaration details intended only for implementation |
| `--show-module-contents all` | Describe all module declarations in greater detail | Mode intended for internal docs / architectural inspection |
| `--show-packages exported` | Focus on exported packages | Does not list private/internal packages |
| `--show-packages all` | View unexported packages as well | Does not make those packages externally accessible |
| `-d directory` | Specify HTML output directory | Does not affect the dependency graph |
| `-encoding UTF-8` | Read Javadoc comments as UTF-8 | Different from `-docencoding`, which controls output encoding |
| `--release 17` | Analyze against a supported release's API and grammar | Does not change actual module system requirements |
| `-link URL` | Link to an accessible external API documentation set | Does not add the module to the build or runtime module graph |

**Important regarding `--expand-requires`:** this is a **documentation-scope filter**, distinct from the transitive readability logic of `requires transitive`. A module page can still list a module it depends on even if you do not generate full HTML pages for that dependency. If you want pages for a dependency inside the same bundle, add it to `--module` or expand deliberately where appropriate.

In multi-module Gradle/Maven projects, the build system typically supplies the source path and module path; inspect your project's Javadoc plugin configuration rather than mechanically applying demo commands to a source tree with a different layout.

## 9. Services and Non-`requires` Relationships

A module summary page may display a **Services** table when `module-info.java` declares:

```java
module tutorial.consumer {
    requires tutorial.spi;
    uses tutorial.spi.Codec;
}
```

This is an **illustrative snippet**, assuming module `tutorial.spi` exports a package containing interface `Codec`; it is not enough source to compile on its own. A provider might declare:

```java
module tutorial.codec.json {
    requires tutorial.spi;
    provides tutorial.spi.Codec
        with tutorial.codec.json.JsonCodec;
}
```

This is also an **illustrative snippet**; class `JsonCodec` must actually exist and satisfy the provider contract.

- `uses` declares that the module consumes a service.
- `provides ... with` declares that the module provides a service implementation.
- These details help explain the module ecosystem, though a service-provider relationship is **not the same as a standard `requires` edge**.
- Whether a provider module is resolved and its service is discovered at runtime depends on configuration, the module path, and how the program invokes `ServiceLoader`.

When writing module-level Javadoc, you can use `@uses` and `@provides` tags to add descriptions for the services table. To make usage clear on the summary page, explain what problem those services solve instead of merely repeating interface names.

## 10. Verifying Architecture Outside the Javadoc UI

Javadoc answers **how the API is described**. To inspect what a module actually declares and analyze compiled dependencies, use the tools included with modern JDKs:

### `java --describe-module`

After creating `out/` with the `javac` command in Section 5:

```bash
java --module-path out --describe-module tutorial.service
```

This command describes the compiled module, including its name and relevant directives. It helps compare what is recorded in `module-info.class` against the Javadoc drawn from `module-info.java`. Line ordering can vary by JDK version, so do not hardcode a fixed stdout expectation across all runtimes.

### `jdeps` for Dependency Analysis

`jdeps` inspects dependencies of compiled classes/JARs/modules. Example:

```bash
jdeps --module-path out --module tutorial.app --list-deps
```

This command analyzes dependencies from bytecode and module descriptors. It supports architectural verification and does not replace API-intent comments in Javadoc. For complex modules, also look into `jdeps --check` or graph export options in the current JDK documentation.

**Do not confuse these three concepts:**

1. Javadoc module summary: presentation of the public surface, module declarations, relationships, and author-written documentation.
2. Module descriptor: JPMS constraints encoded in `module-info.class`.
3. Runtime resolution: the set of modules actually selected/resolved at runtime, influenced by module path, root modules, `requires static`, and service binding.

Good documentation clarifies the design, but you still must compile, run, and verify the deployment environment's module path.

## 11. Common Mistakes When Writing or Reading Module Documentation

| Symptom | Cause | Fix |
|---|---|---|
| Running `javadoc` produces only class/package pages, with no module pages | Run in traditional package mode or did not select valid named module sources | Ensure `module-info.java`, `--module-source-path`, and `--module` are configured properly |
| Module page has little description, showing only tables | Missing Javadoc comment before `module` | Write a module description with `/** ... */` in `module-info.java` |
| Dependency module is named but has no detail page | Dependency is not part of the documented module set | Add to `--module`, expand scope, or link external docs |
| Package exists in source but is missing from API docs | Package is not exported and options include only exported packages | When internal docs need it, use `--show-packages all`; do not blindly add `exports` |
| Looking at the graph and assuming all dependency classes are accessible | Confusing `requires` with `exports` | Check both readability and exported packages |
| Writing `requires` instead of `requires transitive` in a library exposing another module's types | Clients lack indirect readability to types exposed in the API | Consider `requires transitive` for dependencies that truly belong to the public contract |
| Assuming `--expand-requires all` alters runtime | The option only changes which modules Javadoc emits | Verify runtime with `java`, the compiler, and module-path configuration |
| Including all internal packages in public API docs | Using `--show-packages all` without considering release scope | Separate internal docs from public API docs as appropriate |
| Comments mention a renamed module | Handwritten descriptions fell out of sync with `module-info.java` | When changing dependency structure, update comments and regenerate Javadoc |
| `java --module-path ...` example fails to run | Wrong path, missing module, or wrong module/main-class name | Check `out/`, module declarations, and the `java --module ...` command |
| Garbled Vietnamese diacritics | Source reading charset mismatch | Save sources in UTF-8 and pass `-encoding UTF-8` |
| Relying on Javadoc for exact Maven/Gradle dependency versions | Javadoc primarily describes module names and declarations, not build lockfiles/metadata | Cross-check build configuration, dependency trees, and used artifacts |

### Checklist Before Publishing Javadoc

1. **Module purpose clear in the first sentence:** readers scanning the Overview table know which module to pick.
2. **Module page explains scope of responsibility:** includes architectural context, usage, and boundaries.
3. **`requires` relationships are accurate:** use `requires transitive` only when intentionally exposing a dependency to API consumers.
4. **Exported packages are deliberate:** public API lives in packages with stable contracts.
5. **Comments and declarations stay consistent:** class, module, and package names, link tags, and service configurations still exist.
6. **Appropriate `javadoc` invocation:** distinguish public API docs from internal docs.
7. **Generated HTML inspected:** open at least index, module summary, packages, dependency links, and check Javadoc warnings.
8. **Examples compiled:** if Javadoc illustrates commands like this lesson does, compile and run on the target JDK to avoid module-name errors.

## 12. Knowledge Check

1. **How do `index.html` and `module-summary.html` differ?** `index.html` is the entry point of the documentation set; each `module-summary.html` describes a specific module along with its packages, dependencies, services, and module introduction.
2. **Where do you write the introduction that appears on the module page?** In a Javadoc comment placed immediately before the `module` declaration in `module-info.java`.
3. **If `app requires service` and `service requires transitive model`, can `app` read `model`?** Yes, under JPMS transitive readability rules.
4. **If `app` can read `model`, can it automatically use every class inside `model`?** No; the package containing the class must be exported appropriately and the class must have suitable access visibility.
5. **Does `--expand-requires all` modify `module-info.java`?** No. It expands the set of modules included in the documentation.
6. **Why does `--show-packages all` not turn an internal package into public API?** Because access rights are governed by JPMS via `exports`, not by HTML generation options.
7. **Which tool inspects compiled module declarations?** `java --describe-module`; when analyzing dependencies from bytecode/JARs, use `jdeps`.
8. **Why write explanatory comments instead of just generating a module graph?** A graph shows dependency edges, not design rationale, target API audience, or integration guidance.

## Applicable Official Documentation

- [The javadoc Command — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javadoc.html)
- [Javadoc Tool Guide — Java SE 25](https://docs.oracle.com/en/java/javase/25/javadoc/javadoc-tool.html)
- [JavaDoc Help: Overview / Module pages — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/help-doc.html)
- [Java SE 26 API Overview](https://docs.oracle.com/en/java/javase/26/docs/api/)
- [Module java.sql — module summary page example](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/module-summary.html)
- [java.lang.module: Module Resolution — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/module/package-summary.html)
- [The jdeps Command — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jdeps.html)
