# Modular Javadoc: Distinguishing the Documentation Tool from the Published API Contract (Java 9+)

## 1. Objective: Javadoc Is a Publishing Tool, While an API Contract Is a Usage Guarantee

In a modular Java application (`module-info.java`), a developer can run `javadoc` to generate HTML pages describing modules, packages, classes, interfaces, and methods. However, **a clean set of generated HTML pages does not prove on its own that the API is properly designed, exposed with the right scope, or preserves compatibility**.

Two concepts must be kept distinct:

- **The `javadoc` tool and standard doclet**: reads source code, Javadoc comments, module configuration, and options to generate documentation pages for the selected elements. It checks syntax and documentation links to a degree when doclint is enabled.
- **The published API contract**: the set of entry points and behaviors that library consumers can rely on. For a named module in JPMS, it is defined by the **module descriptor, Java-accessible elements, types/methods, and committed semantics**. Javadoc is a way to publish and explain that contract; the JDK, compiler, runtime, and tests enforce its verifiable aspects.

An API contract comprises **structure** (module/package names, types, constructor/method signatures, access modifiers, exported packages, module dependencies) and **semantics** (valid arguments, nullability, return values, side effects, exceptions, ordering, immutability, thread safety, preconditions/postconditions, compatibility commitments). Not all semantics can be checked automatically by the compiler, so Javadoc must be clear and paired with tests.

For example, a method may declare `String greet(String name)`, yet the signature alone cannot say whether `name==null` is allowed. If the documentation promises "null is not accepted," the implementation and tests must enforce it. Conversely, passing `javadoc --show-packages all` **does not turn an internal package into an accessible API**.

## 2. Three Layers to Separate

```text
Source & Contract                      Tool                 Output
───────────────────────                ───────────          ────────────
module-info.java ──┐
package-info.java ─┤
public/protected ──┼──> javadoc + doclet ──> HTML API docs
Javadoc comments ──┘   + options           module-summary,
                                           package-summary,
                                           class pages...
        |
        v
javac / JPMS checks module readability,
exports, visibility, type/signature rules
        |
        v
Consumer apps + integration / contract tests
verify behavior and compatibility
```

| Question to Determine | Authoritative Source | What `javadoc` Can Do | What `javadoc` Cannot Replace |
| --- | --- | --- | --- |
| Which modules exist and which packages are `exports` | `module-info.java` and the compiled module descriptor | Displays module names and relevant exports/packages/dependencies | Compiler and module runtime access rules |
| Which classes/methods are callable | `public`/`protected`/`private`, type kinds, module readability/exports | Displays elements chosen by visibility/scope filters | Verifying calls actually compile in consumer modules |
| Valid parameter conditions, side effects, guarantees | Contract specified by maintainers, Javadoc/API specs, and tests | Publishes descriptions such as `@param`, `@return`, `@throws`, `@apiNote` | Exercising edge cases and verifying domain logic |
| Whether docs built cleanly | `javadoc` and doclint/build output | Yes, catches several comment/reference issues | Proving binary or source compatibility |
| Supported API version | Release policy, artifacts, compatibility tests | Displays tags such as `@since` | Preventing breaking changes |
| Can external code reflect into a package? | `opens` / `open module` and access rules | Can display the configuration | Altering JPMS deep-reflection rules |

**Bottom line:** `exports`/`requires` and Java access control determine controlled accessibility; the HTML documentation tool only renders whichever slice of the API matches its filters. What Javadoc **displays** is not an access-control list independently enforced at runtime.

## 3. How a Named Module's API Contract Is Formed

### 3.1. Module Descriptor: The First Boundary

Since Java 9, the **Java Platform Module System (JPMS)** lets modules declare their boundaries in `module-info.java`. Example:

```java
module com.example.greetings {
    exports com.example.greetings.api;
}
```

This exports **package `com.example.greetings.api`** to modules allowed to read `com.example.greetings`. It does **not** export other packages such as `com.example.greetings.internal`. Even `public` classes inside an unexported package cannot be accessed directly in ordinary source code from **another named module**.

In a consuming module:

```java
module com.example.client {
    requires com.example.greetings;
}
```

`requires` establishes **readability** from the client to the dependency. Yet `requires` alone does not bypass `exports`. Referencing a public type in a dependency requires both readability and the appropriate package export.

Key current directives when defining API scope:

- `exports p;`: exports package `p` to modules that read the current module.
- `exports p to m;`: **qualified export**, granting access only to one or more named modules; not a general public API for all clients.
- `requires m;`: the current module needs to read module `m`.
- `requires transitive m;`: dependency API types may require forwarding readability to consumer modules. Use only when the API design requires it and after reviewing dependency boundaries.
- `opens p;`: permits **deep reflection** into the package under JPMS rules, e.g. for serialization/DI frameworks; **not equivalent to `exports`** for compile-time imports.
- `uses S;` / `provides S with Impl;`: service consumption/provision contracts via `ServiceLoader`; relevant to service APIs, yet they do not automatically export implementation packages.

### 3.2. Visibility Inside a Package Matters Too

For code in another module to call an ordinary type, check all of the following simultaneously:

1. Can the consuming module read the module containing the type? (Typically via `requires`.)
2. Is the package containing the type exported to the consuming module?
3. Do the type and member have appropriate Java access modifiers? (`public`, or `protected` in an inheritance context; constructors, nested types, and generic bounds must also be accessible.)
4. Does the API signature expose any type from an inaccessible module or package?

**`public` applies only at the Java type/member level**; under JPMS it does not break through module boundaries on its own. Naming a package `internal` is also merely a convention; actual access rights come from descriptors and access modifiers. Use both module structure and visibility intentionally.

### 3.3. Documentation and Bytecode Can Diverge

The API contract lives in code/bytecode and is described in documentation, so the two layers can **drift out of sync**:

- A comment says "parameter must not be null," yet the method performs no check.
- Javadoc says "returns an unmodifiable list," yet the method returns a mutable list directly.
- `@throws IOException` is documented, yet the method neither declares the checked exception nor ever throws it.
- A package is thoroughly documented yet lacks `exports`, so consumer modules cannot import it.
- A package is exported via `exports` yet lacks documentation, leaving the semantic contract ambiguous even though the API is accessible.

A sound workflow therefore **cross-checks source code, module descriptors, documentation, and tests**, rather than treating "javadoc build PASS" as sufficient proof.

## 4. Practical Role of the `javadoc` Tool

`javadoc` ships with the JDK. On modern modular sources, it reads `/** ... */` comments, analyzes declarations, and invokes the standard doclet to produce HTML documentation.

Commonly supported option groups include:

| Option | Purpose |
| --- | --- |
| `--module-source-path src` | Declares the module source tree |
| `--module com.example.greetings` | Selects modules to document |
| `--release 17` | Parses/compiles against the target API/language level when running on a newer JDK |
| `-d docs` | Output directory for HTML pages |
| `-encoding UTF-8` | Encoding of source files and comments |
| `-docencoding UTF-8` / `-charset UTF-8` | Encoding and charset metadata for generated docs |
| `-Xdoclint:all` | Enables doclint checks such as HTML, references, and comment rules |
| `--show-module-contents <value>` | Controls how much module declaration detail is displayed |
| `--show-packages <value>` | Filters which packages are shown |
| `--show-types <value>` / `--show-members <value>` | Adjusts visibility of emitted elements |

The `--show-*` options are **documentation presentation filters**. They do not rewrite `module-info.class`, do not alter `exports`, do not grant reflection rights, and do not change class/member access levels. Using `--show-packages all` for internal docs can be reasonable, provided internal docs are distributed separately so users do not mistake them for public API.

### Value and Limitations of DocLint

`-Xdoclint:all` catches issues like broken `{@link ...}` references, malformed HTML in comments, or missing documentation sections. Specific warnings/errors depend on the JDK, source code, and configuration. However, **doclint is not a static verifier of semantic contracts**. It cannot know whether a method is truly thread-safe, obeys latency bounds, or always returns what the comment promises.

Maintainers should monitor warnings in CI and pair them with unit, integration, and compatibility tests. If release policy requires zero warnings, configure the build to treat relevant warnings as errors per CI policy; do not assume every warning causes `javadoc` to exit non-zero by default.

## 5. Writing API Descriptions That Work as Contracts

### 5.1. Javadoc in the Right Places

- Place a `/** ... */` comment immediately before `module` in `module-info.java` to describe the module-level contract.
- Place package descriptions in `package-info.java` (when explaining package scope, shared invariants, namespaces, or data types).
- Place `/** ... */` comments on genuinely public interfaces, classes, methods, constructors, and fields, written from the **API consumer's** perspective.
- Document both success and failure cases; prose need not mechanically repeat the Java signature.

### 5.2. Standard Tags Still Used Today

| Tag / Syntax | What to Write | What Does Not Happen Automatically |
| --- | --- | --- |
| `@param name ...` | Meaning and constraints of a parameter or generic type parameter | Does not inject runtime validation into the implementation |
| `@return ...` | Meaning of return value, including null/empty/ordering if relevant | Does not make the returned value immutable |
| `@throws IllegalArgumentException ...` | When the API fails; applies to unchecked exceptions too | Does not throw the exception or add `throws` to the method |
| `{@link SomeType}` / `{@code text}` | Symbol links and inline code formatting inside descriptions | Does not guarantee external links or valid architecture |
| `@since 1.0` | First release version in which the API appeared | Does not enforce version support policies |
| `@apiNote ...` | Usage guidance/explanation aimed at callers | Does not replace normative specification text if phrasing is unclear |
| `@implSpec ...` | Requirements/guarantees for implementations, especially in extensible APIs | Not automatically checked by the compiler |
| `@implNote ...` | Notable details of the current implementation | Should not turn incidental details into permanent guarantees |
| `@deprecated ...` + `@Deprecated` | Migration guidance and marking APIs discouraged for new code | Does not remove the API or block all calls |
| `@hidden` | Omits an element from standard output when appropriate | Does not alter visibility or module exports |

**Be specific with wording.** "Takes a name string" is far less useful than "`name` must not be null or whitespace-only; violations throw `IllegalArgumentException`; returns a greeting with leading and trailing whitespace stripped." Concrete constraints yield clear test criteria and prevent callers from making faulty assumptions.

### 5.3. How Stable Should Published Descriptions Be?

Not every comment promises **a fixed internal implementation**. APIs normally commit to preconditions, observable effects, exceptions, and semantic stability; internal algorithms and data structures can evolve without breaking the contract. Avoid exposing internal class names or database/cache implementation details on API pages when callers do not need them.

When observable behavior changes, evaluate it as a potential breaking change even if the Java signature stays identical. Conversely, improving an algorithm or moving an internal implementation class to another package may remain compatible if public guarantees stay intact.

## 6. Complete Example: One Module Providing an API, One Module Consuming It

This example has two modules compiled on **JDK 17+** and usable on modern JDKs. The library module exposes **interface `GreetingService`** and **factory `Greetings`**, while hiding an implementation class inside an unexported package. The client module relies solely on the published API.

### 6.1. Source Layout

```text
javadoc-module-demo/
└── src/
    ├── com.example.greetings/
    │   ├── module-info.java
    │   └── com/example/greetings/
    │       ├── api/
    │       │   ├── GreetingService.java
    │       │   └── Greetings.java
    │       └── internal/
    │           └── DefaultGreetingService.java
    └── com.example.client/
        ├── module-info.java
        └── com/example/client/Main.java
```

### 6.2. Library Module — `src/com.example.greetings/module-info.java`

```java
/**
 * API chào hỏi dùng trong ví dụ JPMS.
 *
 * <p>Chỉ gói {@code com.example.greetings.api} được xuất cho ứng dụng khác.
 *
 * @since 1.0
 */
module com.example.greetings {
    exports com.example.greetings.api;
}
```

The comment on `module` appears in module documentation. `exports` is the **actual access boundary**; the Javadoc prose helps readers understand the design intent.

### 6.3. Exported Interface — `src/com.example.greetings/com/example/greetings/api/GreetingService.java`

```java
package com.example.greetings.api;

/**
 * Hợp đồng tạo câu chào.
 *
 * <p>Giá trị {@code null} hoặc tên chỉ chứa khoảng trắng không được chấp nhận.
 *
 * @since 1.0
 */
public interface GreetingService {
    /**
     * Tạo câu chào tiếng Việt.
     *
     * @param name tên người nhận; không được {@code null} hoặc chỉ chứa khoảng trắng
     * @return chuỗi có dạng {@code "Xin chào, <tên đã loại khoảng trắng hai đầu>!"}
     * @throws IllegalArgumentException nếu tên không hợp lệ
     */
    String greet(String name);
}
```

The signature declares a method accepting `String` and returning `String`. Input constraints and output formatting are specified in Javadoc; these are the **semantics clients rely on**, so implementations must match them. `@throws` documents an unchecked exception; the compiler does not require declaring it in a `throws` clause.

### 6.4. Exported Factory — `src/com.example.greetings/com/example/greetings/api/Greetings.java`

```java
package com.example.greetings.api;
import com.example.greetings.internal.DefaultGreetingService;

/**
 * Cung cấp điểm tạo dịch vụ chào hỏi.
 * @since 1.0
 */
public final class Greetings {
    private Greetings() {}

    /**
     * Tạo dịch vụ chào hỏi.
     * @return một phiên bản {@link GreetingService} sẵn sàng sử dụng
     */
    public static GreetingService create() {
        return new DefaultGreetingService();
    }
}
```

`Greetings.create()` returns the **API type `GreetingService`**, avoiding forcing clients to import the implementation class. The module itself can use its own internal package; omitting `exports` on that package restricts only external clients.

### 6.5. Internal Implementation — `src/com.example.greetings/com/example/greetings/internal/DefaultGreetingService.java`

```java
package com.example.greetings.internal;
import com.example.greetings.api.GreetingService;

/** Chi tiết triển khai, không phải API được export. */
public final class DefaultGreetingService implements GreetingService {
    @Override
    public String greet(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("name must not be blank");
        }
        return "Xin chào, " + name.strip() + "!";
    }
}
```

This class is declared `public` because the factory in package `api` needs to instantiate it; however, package `internal` **is not exported in the module descriptor**. Clients in another named module still cannot import `DefaultGreetingService` directly. This illustrates the crucial distinction between **`public` in source** and **API exposed via module exports**.

### 6.6. Client Module — `src/com.example.client/module-info.java`

```java
module com.example.client {
    requires com.example.greetings;
}
```

### 6.7. Client Code — `src/com.example.client/com/example/client/Main.java`

```java
package com.example.client;
import com.example.greetings.api.Greetings;

/** Khách hàng của API được export. */
public class Main {
    public static void main(String[] args) {
        System.out.println(Greetings.create().greet("  An  "));
    }
}
```

The client imports only types from the exported package. The implementation can change in future releases without forcing clients to depend on a specific internal class at compile time.

### 6.8. Compiling and Running

From the `javadoc-module-demo` directory:

```bash
javac --release 17 -encoding UTF-8 -d out --module-source-path src --module com.example.greetings,com.example.client
java --module-path out --module com.example.client/com.example.client.Main
```

Exact stdout of the program:

```text
Xin chào, An!
```

`--module-source-path src` tells `javac` where module-named source directories reside; `--module` chooses the modules to compile. `--release 17` targets Java 17 source/API rules even when compiling on a newer JDK. At runtime, `--module-path out` provides the compiled modules and `--module <module>/<main-class>` identifies the entry point.

**Internal-access test:** If you change the import in `Main.java` to `import com.example.greetings.internal.DefaultGreetingService;`, standard compilation of the client module fails because package `internal` is not exported. Generating Javadoc for that internal class using custom flags **does not change** this rule.

## 7. Generating Javadoc for Only the Library Module

From the same project directory, run:

```bash
javadoc --release 17 -encoding UTF-8 -docencoding UTF-8 -charset UTF-8 -Xdoclint:all -d docs --module-source-path src --module com.example.greetings
```

This command does not need `Main` to run or classes to be compiled first; `javadoc` parses the specified module's sources directly. Key output paths to observe:

```text
docs/
└── com.example.greetings/
    ├── module-summary.html
    └── com/example/greetings/api/
        ├── package-summary.html
        ├── GreetingService.html
        └── Greetings.html
```

These are the **main files in the doc tree**, not an exhaustive list of every file emitted by the standard doclet (index, script, and style files are also produced). With default settings for publishing public APIs, `DefaultGreetingService.html` in package `internal` **does not appear** because that package is not exported.

On JDK 24, the same sources from Section 6 were compiled with `--release 17`, the client ran successfully, and `module-summary.html`, `GreetingService.html`, and `Greetings.html` generated cleanly with `javadoc --release 17 -Xdoclint:all`. This reflects tests on the sample project; results for other libraries depend on their own sources and build configuration.

### Reading the Pages Accurately

- `module-summary.html`: module description, displayed dependencies/exports, and packages in scope.
- `package-summary.html`: types in the package published by the standard doclet.
- `GreetingService.html`: interface signature, `greet` method, and `@param`, `@return`, `@throws` descriptions.
- `Greetings.html`: factory `create` returning the API type.

**Do not over-infer:** HTML tells you **what was rendered during that specific build** given those sources and display options. To know whether a client can actually import and call an element, check `module-info.java`, access modifiers, and run `javac` on a consumer module.

## 8. How Module-Level, Package-Level, and Type-Level Javadoc Differ

### Module-Level — `module-info.java`

Summarizes module purpose, export scope, extension/service points, version/protocol expectations, and general usage notes. The module descriptor has formal meaning to `javac`/JPMS; the comment before it is prose for human readers.

If you edit only the module-level comment and re-run `javadoc`, `module-summary.html` text updates **without altering behavior or exports**. If you change `exports` in the descriptor and forget to update the docs, the real contract changes while documentation becomes inconsistent.

### Package-Level — `package-info.java`

You can create `src/com.example.greetings/com/example/greetings/api/package-info.java` to describe package-wide rules:

```java
/**
 * Giao diện và factory công khai cho dịch vụ chào hỏi.
 *
 * <p>Ứng dụng client chỉ nên phụ thuộc vào các type trong package này.
 *
 * @since 1.0
 */
package com.example.greetings.api;
```

This is an **optional illustrative file**; add it to the source tree in Section 6 before running `javadoc` if you want this text on the package page. `package-info.java` **does not perform `exports`**: a package is exposed only when the module descriptor exports it appropriately.

### Type/Method-Level — `GreetingService.java`

Use comments to define **observable behavior**, parameter types, and method bounds. In extensible or layered APIs, `@implSpec` and `@implNote` help separate implementation requirements from caller guarantees. Avoid documenting internal details as interface-wide commitments unless the design genuinely requires it.

When writing multi-level docs, avoid contradictions: if the module promises "only non-blank names are supported" while a method claims "null is accepted," callers will not know which rule applies. Ideally, general descriptions and specific contracts reinforce one another.

## 9. Display Settings Do Not Change the Public Contract

The standard doclet provides filters such as `--show-module-contents`, `--show-packages`, `--show-types`, and `--show-members`. These are useful for producing **two doc sets with distinct audiences**:

1. **API docs for library users:** publish the modules/packages/types/members meant for client consumption, typically exported packages and public/protected APIs. Keep this doc set aligned with exported packages and compatibility guarantees.
2. **Internal docs for library maintainers:** may display implementation details or unexported parts. Pass matching filters in an internal doc build and **clearly mark that it is not a public contract**.

Never treat a Javadoc "show all packages" flag as a substitute for `exports`, and never rely on `@hidden` to **protect** a class or method from callers. `@hidden` affects documentation output, not Java/JPMS accessibility. To isolate implementations, use unexported packages and strict access modifiers.

Similarly, `@deprecated` comments or `@Deprecated` annotations still allow API access and compilation while emitting context-dependent warnings. Presence or absence on an HTML page is neither a compatibility switch nor an automated access policy.

### Unintended API Exposure

Audit **every exported package**. An `api` package might accidentally gain a new `public` helper class; if callers can see and import it, it effectively becomes a new dependency surface. Before release, verify the public surface via source review, `module-info.java`, Javadoc output, and compilation tests.

Be especially careful when a public API signature exposes a type from an unexported package; such a signature may compile inside the module yet be awkward or unusable from clients. Returning exported interfaces/types such as `GreetingService` in our example minimizes coupling to internal implementations.

## 10. API Contracts Must Be Verified with Behavioral Tests and Compatibility Checks

### 10.1. Checking Documentation Differs from Checking Behavior

For `GreetingService.greet`, the documentation promises:

- `name` must not be `null` or blank.
- Valid names have leading and trailing whitespace stripped.
- The return value follows a fixed greeting format.
- Invalid names throw `IllegalArgumentException`.

`javadoc -Xdoclint:all` can verify that comments, links, and tags are well-formed, yet **cannot prove** the implementation satisfies all four promises. Write behavioral tests, for example:

```java
GreetingService service = Greetings.create();
assert "Xin chào, An!".equals(service.greet("  An  "));

try {
    service.greet("   ");
    throw new AssertionError("Expected IllegalArgumentException");
} catch (IllegalArgumentException expected) {
    // Matches the published contract.
}
```

This snippet is **illustrative**, placed inside a test class importing `com.example.greetings.api.GreetingService` and `Greetings`; Java `assert` statements run only when `-ea` is enabled. In real tests, use your test framework's assertions or throw `AssertionError` explicitly so checks always execute in CI.

### 10.2. Checking Client Compilation

A modular library truly serves clients only when clients **compile against the released artifact** without relying on internal types. Tests can create a sample `com.example.client` module as in Section 6, compile on the module path with `requires com.example.greetings`, invoke the public interface/factory, and execute it.

If `exports com.example.greetings.api;` is removed, clients can no longer import that package. Even if older Javadoc HTML remains online, **the real API contract has changed**. Static HTML pages neither update artifacts nor prevent compile failures.

### 10.3. Source, Binary, and Behavioral Compatibility

| Compatibility Kind | Example Potentially Breaking Change | How to Verify |
| --- | --- | --- |
| **Source** | Renaming a method, removing `exports`, changing parameter types, adding ambiguous overloads | Recompile client tests |
| **Binary** | Removing or changing the method descriptor called by existing client bytecode | Run old compiled client bytecode against the new library version; use API diff tools if needed |
| **Behavioral** | Keeping signature while changing return formatting, handling `null` differently, or throwing a different exception | Contract tests, regression/integration tests |
| **Module boundary** | Changing module name, restricting exports, changing service provider declarations | Compile/run client modules and test `ServiceLoader` where relevant |
| **Documentation** | Inaccurate preconditions, broken links, missing input/exception details | `javadoc -Xdoclint:all`, API doc reviews |

Cleanly generated docs do not mean a release is free of breaking changes. For externally published APIs, review **module descriptors, public signatures, documentation, and tests** together in the same change, and compare the public surface against prior releases before shipping.

## 11. Reliable Workflow for Publishing Module Documentation

1. **Identify API consumers:** which client apps, plugins, or modules will call this library? Choose stable module/package names and clear export boundaries.
2. **Design the actual contract:** define types/methods, parameter validation, return semantics, exceptions, and concurrency/cancellation/ownership rules where relevant.
3. **Enforce boundaries via JPMS:** declare `exports` strictly on API packages; keep implementations in unexported packages. Use `opens` only with clear intent if frameworks require reflection; avoid unnecessary widening.
4. **Write Javadoc comments:** module-level comments, package-level comments where helpful, and class/interface/method docs. Focus on what callers are allowed to rely on.
5. **Run `javac` and `javadoc`** targeting the supported release, e.g. `--release 17` and `-Xdoclint:all`. Inspect warnings, `module-summary.html`, and API pages.
6. **Compile an independent sample client:** import only public types via `requires`/`exports`; verify there is no accidental coupling to internal packages.
7. **Run behavioral tests:** validate documented constraints and failure modes, especially null/blank inputs, boundary values, and expected exceptions.
8. **Review compatibility:** compare signatures, exports, runtime behavior, and versioning policy against previously released versions; decide how contract changes are handled.
9. **Publish artifacts and HTML of the same version:** documentation must match the released source/artifact. Keep clear release notes for API changes, especially breaking ones.
10. **Maintain continuously:** update docs whenever the contract changes; never leave docs advertising removed features or outdated implementation details.

In CI, store generated docs as temporary build artifacts for inspection before publishing. Publish only after compilation, Javadoc, tests, and review pass. There is no need to invoke "generate docs" inside a runtime service: `javadoc` is a build-time tool and plays no part in serving application calls like `greet(...)`.

## 12. Common Misconceptions

| Misconception | Why It Is Wrong | Right Practice |
| --- | --- | --- |
| "If Javadoc HTML exists, the API is public and usable" | Filters can include internal elements in HTML while JPMS/access rules still block clients | Check `exports`, visibility, and client compilation |
| "Adding `@hidden` locks down an internal class" | The tag affects only documentation rendering | Keep the package unexported and set proper access modifiers |
| "A `public` class is always accessible from any module" | Requires module readability and package export | Check `module-info.java` in both provider and consumer |
| "`opens` is equivalent to `exports`" | `opens` allows deep reflection, not normal compile-time Java imports | Choose the directive matching the intent |
| "Adding `@throws` makes the method throw the exception" | Comments are not Java statements or runtime validation | Implement the check in code and prove it with tests |
| "Doclint passing means all API semantics are correct" | Doclint validates doc structure, not behavioral contracts | Run contract and behavioral tests |
| "Editing a comment cannot affect the contract" | Descriptions can express semantic promises callers depend on | Review doc changes as contract changes when normative |
| "Javadoc showing internal classes is a JPMS bug" | Documentation visibility and runtime access serve different purposes | Produce separate internal docs with appropriate filters |
| "Changing a private implementation is always a breaking change" | If the public surface and behavior remain intact, clients are unaffected | Test source, binary, and behavioral compatibility, not just internal class names |
| "Keeping method signatures guarantees backward compatibility" | Behavior, module exports, or dependency semantics may still break | Check source, binary, behavior, and module boundaries |
| "Adding `requires` grants access to every package of the dependency" | Packages must also be exported and types/members accessible | Verify all three layers: readability, exports, visibility |
| "Module-level docs replace `package-info` and method docs" | Each level answers different questions | Document from module overview down to member-level contracts |

## 13. Self-Check Questions

1. Can a `public` class in package `com.example.greetings.internal` be imported by a client named module? **No**, because the package is not exported to the client; `public` alone cannot cross a JPMS boundary.
2. Does re-running `javadoc` with filters that show extra packages change the compiled module binary? **No**; it only changes which HTML pages are generated.
3. Does adding `@throws IllegalArgumentException` without editing the implementation guarantee that the exception will be thrown? **No**, code and tests are required.
4. If a client compiles and runs cleanly yet `javadoc` reports a broken `{@link ...}`, what should you do? **Fix the documentation**; passing client compilation does not justify shipping broken docs when pipeline quality checks apply.
5. What happens if `exports p;` is changed to `exports p to trusted.client;`? Other modules lose access to the package; this is a potentially breaking compatibility change for external clients.
6. Why does `Greetings.create()` return `GreetingService` instead of `DefaultGreetingService`? So the public contract depends on an exported type while keeping the implementation decoupled.

## 14. Applicable Official References

- Oracle Java SE 25: [The `javadoc` Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javadoc.html) — modular documentation generation and standard doclet options.
- Oracle Java SE 25: [Specification of Javadoc Documentation Comments](https://docs.oracle.com/en/java/javase/25/docs/specs/javadoc/doc-comment-spec.html) — comment syntax, block/inline tags, documentation semantics.
- Oracle Java SE 25: [The `javac` Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html) — compiling modules, `--release`, `--module-source-path`.
- Oracle Java SE 25: [`java.lang.Module`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Module.html) — module readability and runtime module aspects.
- OpenJDK: [JEP 261 — Module System](https://openjdk.org/jeps/261) — JPMS design introduced in Java 9 and still in effect.
