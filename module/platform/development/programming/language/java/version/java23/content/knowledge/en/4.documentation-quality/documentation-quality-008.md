# Verifying Generated Documentation in the Build Pipeline

> **Chapter:** Documentation Quality · **Module:** `JAVA_VERSION_JAVA23` · **Updated:** 2026-11-29.  
> **Goal:** turn Java API documentation into **a compiled, verified, and controlled release artifact**. Learners will set CI gates for `javadoc`, distinguish doc errors from source errors, apply **DocLint and `-Werror`**, check **HTML output, Java symbol links, URLs/fragments, accessibility, API coverage, and versioning**, and integrate into **Maven, Gradle, and release pipelines**. Markdown Javadoc with `///` was standardized in **Java 23 — JEP 467** and continues in **JDK 24–27**; examples use currently supported tooling rather than legacy Java 8 Javadoc configurations.

## 1. Documentation quality must be checked at the output

API documentation fails requirements if `javadoc` exits with code 0 while users:

- Cannot find a public **module/package/type** they need to look up.
- Click `[Type#method(int)]` and land on the **wrong overload**.
- See `[MyType]` rendered as plain text because the Markdown parser did not create a link.
- Open an external link pointing to the **wrong version** of the JDK or a dependency, or a 404 URL.
- Cannot run code examples, lack error/boundary explanations, or see snippets diverging from source.
- Cannot navigate via keyboard/screen reader due to unsuitable labels, headings, or HTML tables.
- Load doc pages from an old release without knowing which **API version** they are reading.

Hence both the **generation process** and the **generated artifact** must be verified:

```mermaid
flowchart LR
    A["Java source + /// and /** docs"] --> B["Compiler/dependency checks"]
    B --> C["javadoc + DocLint + Werror"]
    C --> D["Generated HTML + element-list"]
    D --> E["Local file, href, fragment checks"]
    E --> F["External link/version checks"]
    F --> G["Accessibility + example contract review"]
    G --> H["Versioned docs artifact + publication"]
```

### 1.1. Six quality gates that cannot substitute for one another

| Gate | Must answer | Primary check | Cannot prove alone |
| --- | --- | --- | --- |
| **G1 — Source & API surface** | Are Java declarations valid, and which APIs are exported? | `javac`/`javadoc` with exact modules/source sets | Whether descriptions are clear |
| **G2 — Comment semantics** | Are tags/references/embedded HTML valid? | `javadoc -Xdoclint:all -Werror` | Whether all external URLs are live |
| **G3 — Output completeness** | Do module/package/class/API index pages exist? | Check `index.html`, `element-list`, pages/coverage | Whether links inside pages work |
| **G4 — Navigation integrity** | Do local links and `#fragment`s point to valid files/anchors? | HTML/link checker verifying `href` + `id` | Whether business logic is explained accurately |
| **G5 — External coherence** | Are JDK/dependency docs version-matched and reachable? | `-link`/`-linkoffline` metadata, bounded URL checks | Whether remote sites stay up in the future |
| **G6 — Usability & release** | Are accessibility, examples, and versions clear? | Live page review, checks, publish digest/version | Whether API code runs properly without tests |

**Define "pass" with boundaries:** `javadoc -Werror` PASS means **no remaining warnings/errors detectable by the tool under that configuration**; it does not mean the entire docs are flawless. HTML analyzers can catch bugs DocLint misses, and humans must still evaluate business accuracy. <https://docs.oracle.com/en/java/javase/27/docs/specs/man/javadoc.html>

## 2. Java 23 is the documentation milestone, not a requirement to run runtime 23

Java 23 (JEP 467) supports Markdown documentation comments in this form:

```java
/// Represents an immutable filter over source data.
///
/// See [java.util.List], [java.util.Map.Entry], and
/// [java.base/java.lang.String#chars()].
///
/// @param <T> type of elements being filtered
public interface Filter<T> {
    /// Checks whether a value is accepted.
    ///
    /// @param value value to evaluate
    /// @return `true` if the filter accepts the value
    boolean test(T value);
}
```

- `///` is a **standardized feature** in JDK 23, requiring no `--enable-preview`.
- Multiple `///` lines must be **contiguous**, including blank lines inside the comment needing their own `///` line.
- Java symbol links like `[java.util.List]` are specially interpreted by the **standard doclet**; generic Markdown renderers will not necessarily understand them.
- `@param`, `@return`, `@throws`, `@see`, and `{@link ...}` remain supported Javadoc tags and do not disappear when writing `///`.
- Newer JDKs may emit HTML with altered layouts/anchors; **do not compare JDK 23 and JDK 27 HTML byte-for-byte and treat every diff as a regression**.
- For new systems in late 2026, choose a **vendor-maintained JDK**, such as JDK 25 LTS, as the toolchain; use Java 23 to mark when the feature debuted rather than clinging to an older non-LTS runtime.

**Distinguish:** JEP 467 (Javadoc Markdown **final in Java 23**) differs from **JEP 466 Class-File API Second Preview in Java 23**, later standardized by JEP 484 in Java 24. Do not enable preview just to write Markdown docs.

Sources: [JEP 467](https://openjdk.org/jeps/467), [JDK 27 Javadoc Guide](https://docs.oracle.com/en/java/javase/27/javadoc/using-markdown-documentation-comments.html).

## 3. Selecting the exact documentation scope to publish

By default, the standard doclet generates docs for selected **public/protected types and members**. Selecting packages/modules, visibility, and sources is a vital part of the quality gate.

### 3.1. Different scopes

| Scope | Examples | What to verify |
| --- | --- | --- |
| **Public library API** | Public classes/interfaces, protected members | Callable APIs have pages and accurate tags |
| **Internal service docs** | Public APIs in internal modules, select internal packages | Internal policy enforced; no leaked secrets/implementation |
| **Module docs** | `module-info.java` | Module summary, requires/exports explained |
| **Package docs** | `package-info.java` | Package summary, design/public contract described |
| **Record/enum docs** | Record components, enum constants, annotations | `@param`/`@return` and value descriptions accurate |
| **Deprecated API** | `@Deprecated`/`@deprecated` | Migration path, version, and impact stated |
| **Examples/snippets** | `{@snippet}`, `doc-files/*.md` | Code/paths/regions exist and match API version |

**`-public` excludes protected members**; the default `-protected` may fit frameworks designed for subclassing better. Never default to `-private` when publishing public docs: it can expose private implementation details, or even full source code if paired with `-linksource`.

### 3.2. What does completeness look like?

Do not merely count pages. Build an **API surface inventory** from source/binary/target release and compare it against what the doclet actually published:

- Number of public/protected modules, packages, and types.
- Public/protected constructors, methods, fields, and enum constants.
- Overloads having distinct anchors and signatures.
- Deprecation flags, `@since`, and corresponding replacement paths.
- Descriptions for packages/modules and exported APIs.
- Key APIs accompanied by examples and error semantics.

Red flag: source added 6 public types yet the docs artifact gained zero pages because the Javadoc task targeted the **wrong source set** or selected only one package. An error-free build can still ship **docs missing most of the API** if source/visibility arguments are wrong.

### 3.3. A sample module testable with `javadoc`

Standalone layout for JDK 23+:

```text
doc-quality-lab/
  src/
    com.example.docs/
      module-info.java
      com/example/docs/
        package-info.java
        Calculator.java
  docs/                   # created by javadoc
  out/                    # created by javac
```

File `module-info.java`:

```java
/// Module demonstrating Javadoc quality.
///
/// Public API resides in package [com.example.docs].
module com.example.docs {
    exports com.example.docs;
}
```

File `package-info.java`:

```java
/// Provides integer arithmetic functions with overflow checks.
///
/// The primary type is [Calculator]; operations use [java.lang.Math].
package com.example.docs;
```

File `Calculator.java`:

```java
package com.example.docs;

/// Provides integer addition with overflow checking.
///
/// The result of [#sumExact(int, int)] follows the rules of
/// [Math#addExact(int, int)].
///
/// @since 1.0
public final class Calculator {
    private Calculator() {}

    /// Adds two integers and throws an error on `int` overflow.
    ///
    /// @param left first operand
    /// @param right second operand
    /// @return sum of `left` and `right`
    /// @throws ArithmeticException if addition overflows
    public static int sumExact(int left, int right) {
        return Math.addExact(left, right);
    }
}
```

Every `[Type]`/`[Type#method]` in the example points to a **real symbol**, not a guessed HTML URL. This is **demo source for learners to create in a separate workspace**, not code executed within the scope of authoring this lesson.

### 3.4. Building against the right target JDK

When adopting Java 23 Markdown Javadoc in a new codebase:

- Use a **modern JDK supporting `///`** to run `javadoc`.
- Explicitly document the library's **source/minimum runtime** and configure `--release` when validating older Java SE APIs.
- Test library runtime on the target JVM, since **doc builds do not replace integration/compatibility tests**.
- When linking Java SE APIs for target JDK 23 instead of JDK 27 docs, check platform links and `--release`/`--source` options; do not hard-code JDK 27 links if the public API lacks those classes.

## 4. Starting with the `javac` and `javadoc` CLIs

### 4.1. Checking the environment

```bash
java -version
javac -version
javadoc --version
javadoc --help
```

The first three version outputs should be recorded as CI evidence. `JAVA_HOME` may point elsewhere than Gradle/Maven toolchains; inspect the **actual executable running**, not just environment variables. Minimal SDK/runtime images may omit `javadoc`: use a full JDK/toolchain in the build stage without needing doc tools in production runtime images.

### 4.2. Compiling the module, then generating checked HTML

From `doc-quality-lab`:

```bash
javac --module-source-path src -d out --module com.example.docs

javadoc \
  --module-source-path src \
  --module com.example.docs \
  -d docs \
  -encoding UTF-8 \
  -Xdoclint:all \
  -Werror \
  -notimestamp
```

Trailing `\` in the example is **POSIX shell line continuation**; Windows PowerShell requires a single line or PowerShell backticks. Never paste POSIX trailing `\` directly into PowerShell.

**Meaning of each option:**

| Option | Meaning |
| --- | --- |
| `--module-source-path src` | Tells Javadoc the module source layout |
| `--module com.example.docs` | Selects the API module to document |
| `-d docs` | Output directory for HTML |
| `-encoding UTF-8` | Reads Java sources and Unicode/Vietnamese comments properly |
| `-Xdoclint:all` | Enables all DocLint groups |
| `-Werror` | Fails on any warning; serves as a CI gate |
| `-notimestamp` | Omits tool-generated hidden timestamps in HTML, reducing diff noise |
| `-quiet` (optional) | Reduces progress logs while keeping warnings/errors |

**Expectation:** if all declarations/docs are valid, the tool produces `docs/index.html`, `docs/element-list`, module summary, package summary, and `Calculator.html`. However, **tools were not run** while writing this lesson since task scope is STEP 4 documentation; output must be verified directly when learners or CI apply it.

### 4.3. Running Javadoc at the right scope instead of picking a random file

Common mistake: checking only `Calculator.java` and assuming the whole module is well-documented. `javadoc` may generate pages only for the selected type, skipping omitted package/module docs. For multi-module projects, CI must select the **exact modules/packages to publish**, plus an aggregation job if the project spans multiple artifacts.

A compiler pass only validates Java syntax. `javadoc` can **fail independently** on a mismatched `@param`, `@return` on a `void` method, or an unresolved Java symbol link. Conversely, `javadoc` succeeding does not prove the app's `Math.addExact` logic has been tested.

## 5. Using DocLint and `-Werror` intentionally

JDK 27 `javadoc` supports **DocLint** to catch problems in **documentation comments**; per Oracle, DocLint is enabled by default for recommended checks, yet projects should **configure it explicitly** in CI builds.

```bash
# Strict gate:
javadoc -Xdoclint:all -Werror ...

# Justified and approved for a migrating project:
javadoc -Xdoclint:all,-missing -Werror ...

# DO NOT use to "fix" API reference bugs:
javadoc -Xdoclint:none ...
```

### 5.1. The five DocLint groups

| Group | Typical findings | Fix |
| --- | --- | --- |
| **`reference`** | `{@link MissingType}`, `[Type#missing()]`, `@see` pointing to missing elements | Check imports, method signatures, dependencies, module graph |
| **`missing`** | Missing required doc comments or `@param`/`@return` | Add meaningful descriptions, never empty boilerplate |
| **`syntax`** | Malformed inline/block tags, unescaped special chars | Fix Javadoc/Markdown/HTML syntax |
| **`html`** | Invalid HTML tag nesting/structure | Fix raw HTML in docs |
| **`accessibility`** | `img` without `alt`, tables without proper captions/headers | Add semantic text and accessibility metadata |

**Limitations:** DocLint **is not a full HTML conformance checker**; it locates source errors better than downstream HTML checkers, yet cannot tell whether external `href`s are live, cannot judge business accuracy of prose, and cannot replace UI/accessibility testing.

Source: [Oracle JDK 27 — javadoc DocLint](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javadoc.html).

### 5.2. When should selective warnings be permitted?

If a massive library cannot add every `@param` in one pass, teams can use a **time-bound two-step plan**:

1. Immediately block `reference`, `syntax`, `html`, and `accessibility`; track `missing` temporarily in an owned backlog.
2. Bring each package/module to target coverage and transition fully to **`-Xdoclint:all -Werror`**.

`-Xdoclint:all,-missing` is an intentional setting to **stop treating missing docs as a gate**, **not meaning docs are complete**. Record the exception in policy with a deadline and declining diagnostic counts. Never disable `reference` just for missing dependencies; fix classpath/module path or supply external metadata.

The JDK also supports `@SuppressWarnings("doclint:missing")` per declaration, though this is a **reviewed exception mechanism** and must not blanket entire packages/modules to hide huge backlogs.

### 5.3. `-Werror` and exit codes

`-Werror` instructs `javadoc` to **return an error on warnings**. In CI, **check the process exit code**, rather than merely scanning logs for `warning:`. Build wrappers/plugins can have settings causing tasks to **ignore failures**, so verify Maven/Gradle `failOnError` and `failOnWarnings` too.

**Never** run `javadoc ... || true`, `continue-on-error: true`, or warning-ignoring configs and claim the gate is active. A green pipeline where Javadoc was skipped is not a "docs PASS" either.

## 6. Negative tests: intentionally breaking docs in a copy

A gate is trustworthy only when proven to **actually block** the errors it targets.

**Test in a sandbox project or trial PR; never commit intentional bugs to production source.**

| Trial change | Example in `Calculator.java` | Gate expected to trigger |
| --- | --- | --- |
| Bad method link | `[Calculator#sumsExact(int, int)]` | DocLint `reference` |
| Wrong parameter name | `@param rigth ...` instead of `right` | DocLint `reference`/`missing` |
| Missing `@return` | Remove `@return` on `int` method | DocLint `missing` when enabled |
| Invalid HTML | Unclosed `<b>` in doc comment | DocLint `html/syntax` |
| Image missing `alt` | `<img src="x.png">` in docs | DocLint `accessibility` |
| Dangling `///` | Insert physical blank line detaching comment | Source lint + docs output check |
| 404 external URL | `[site](https://example.invalid/missing)` | **External link checker**, do not rely on DocLint |
| Missing local anchor | URL link to `#unknown` in HTML | **Output link/fragment checker** |
| Module/package omitted | Run Javadoc on one type only | **Artifact completeness gate**, not necessarily DocLint |

**A negative suite need not intentionally break every check on every PR.** Maintain a dedicated fixture project for tooling tests, running on JDK, plugin, or CI script updates to avoid runtime overhead and log noise.

### 6.1. Markdown trap: text that is not a link

In Markdown Javadoc `///`, `[List]` is normally turned into a Java element link by the standard doclet, yet if placed inside a **code span**:

```java
/// Literal `[List]` renders as code,
/// while [java.util.List] outside the code span is an API link.
```

DocLint may emit no error on `[List]` inside a code span because it is a **valid prose choice**, not a Java element reference. Inspect HTML output rather than checking exit codes alone.

**Markdown `///` is final in JDK 23+**, yet standalone browser/GitHub Markdown parsers **lack JavaDoc symbol extensions**. Never validate docs purely in an IDE Markdown preview as a substitute for `javadoc`.

## 7. Inspecting HTML artifacts after the build

### 7.1. Minimum file set

For the module example above, after `javadoc` runs, verify:

```text
docs/
  index.html
  element-list
  com.example.docs/
    module-summary.html
    com/example/docs/
      package-summary.html
      Calculator.html
  ... other assets/search index generated by standard doclet
```

Indexes, assets, and layouts may vary across JDK versions; **do not hard-code the full file list** across all JDKs. Still, for a public module, **module/package/type pages and `element-list` must be confirmed** against your specific toolchain's output.

**Quick POSIX shell check:**

```bash
test -s docs/index.html
test -s docs/element-list
test -s docs/com.example.docs/module-summary.html
test -s docs/com.example.docs/com/example/docs/package-summary.html
test -s docs/com.example.docs/com/example/docs/Calculator.html
```

These are **smoke checks**: they confirm files exist and are non-empty. They **do not verify hyperlinks, internal anchors, or HTML semantics**. CI should report clear errors and preserve artifacts on failure for debugging.

### 7.2. Verifying content, not just file existence

Questions to ask when inspecting `Calculator.html`:

- Are the class and `sumExact` descriptions clear to readers?
- Do `@param left` / `@param right` display accurately?
- Do `@return` and `@throws ArithmeticException` accurately state the contract and overflow condition?
- Does `[Math#addExact(int, int)]` link to the Java platform's `int, int` overload?
- Is there a dedicated anchor for `sumExact(int, int)` when linked from elsewhere?
- Can module/package pages navigate cleanly to `Calculator`?
- Is `@since 1.0` displayed according to publication settings?

**Do not use `grep -q "sumExact"` as proof a link works.** Plain text can appear while `href` points to the wrong fragment, or summary/detail blocks are missing. Use an HTML parser/link checker operating on **actual URIs in generated output**.

### 7.3. What a local link checker must do

For every internal link (not starting with HTTP/HTTPS):

1. Resolve `href` **relative to the HTML file containing the link**.
2. Strip/decode query/fragment properly per URI/HTML rules rather than naive string replacement.
3. For `href="Other.html#foo"`: ensure **`Other.html` exists** and contains a matching **`id="foo"`**.
4. For `href="#bar"`: ensure the current page contains fragment `bar`.
5. Check case sensitivity per **actual hosting environment**: a link can work on Windows yet 404 on Linux.
6. Prevent path traversal outside the docs root or pointing to missing artifacts; do not let link checkers read arbitrary files outside the repo.
7. Report broken targets as **source page → href → cause**, rather than printing only "error count=5".
8. Handle expected external URLs, `mailto:`, and `javascript:` per policy instead of treating every scheme as a filesystem path.

**Do not write naive regex HTML parsers** assuming every attribute uses `"`, no fragments are percent-encoded, and every link sits on one line. Use a maintained HTML parser/link checker with allowlists and path confinement.

### 7.4. `element-list` is part of the API docs artifact

`element-list` (or `package-list` in older non-modular docs) is metadata that **other projects' `javadoc` runs read to generate external links**. If a team copies only `*.html` to a website and omits `element-list`, downstream `-link` runs fail even though browsers view the HTML fine.

**Do not hand-edit this metadata.** Publish the **entire output directory** including legal/assets/search indexes per policy so downstream projects can link accurately to published modules/packages. For modular builds, verify `element-list` reflects exported modules/packages.

## 8. Cross-module and cross-library links: check both resolution and websites

A link in `///`:

```java
/// See [java.base/] and [java.util.List].
/// Other API: [com.example.commons.api.Parser].
```

may look valid in source yet involves **two distinct steps**:

- `javadoc` must know the **Java element** from sources/dependencies/module path and imports.
- The standard doclet must know the **HTML documentation target** for elements outside the current generation scope.

### 8.1. `-link` and `-linkoffline` still work

```bash
# Fetches docs metadata from external URL at build time:
javadoc -link https://docs.example.org/commons/api/ ...

# Uses cached element-list/package-list inside CI:
javadoc \
  -linkoffline https://docs.example.org/commons/api/ \
               ./cached-commons-docs \
  ...
```

`docs.example.org` is illustrative; replace with a real trusted published website. `-linkoffline` takes **two arguments**: the URL placed into HTML `href`s, and the local path to `element-list`/`package-list` for Javadoc to read. It **does not promise the remote HTTP URL will stay live** after publication.

**Never use `-link` as a workaround for missing dependencies:** `-link` does not add Java libraries to the module graph; proper `requires` and `--module-path`/classpath are still needed to resolve types.

### 8.2. Pin Java platform docs to the right target version

Current JDKs include **default platform links**; pass `--no-platform-links` to disable them if desired. When a library targets `--release 23`, verify output does not link to an API introduced only in JDK 27. Platform links and dependency doc versions should be **pinned**, never left pointing at an unversioned "latest" page.

An external link checker must handle:

- Permanent HTTP failures (404, 410) vs transient timeouts/429/5xx.
- Valid redirects (301/302) and HTTPS requirements.
- External `#fragment` anchors that `HEAD` requests alone may not verify.
- Rate limiting and caching to avoid flooding external sites.
- CI network access, DNS/proxies, and TLS certificates.
- Never letting untrusted PR code/comments turn the link checker into an **SSRF scanner** hitting internal metadata endpoints. Block private IP ranges, localhost, and internal redirects when scanning untrusted PR content.

**Gates can be split:** check local links **mandatorily on every PR**, and check external links **on schedule or pre-publish** with retry policies to reduce flakiness. If a mandatory/security public API link 404s, fix it before release rather than blaming "flaky networks".

## 9. Accessibility and reader experience

`DocLint accessibility` catches select markup errors inside doc comments (such as `img` missing `alt`, tables missing semantic structure), yet **cannot replace full-page testing**.

| Area | What to check | Example action |
| --- | --- | --- |
| **Headings** | Logical heading hierarchy per page; no confusing level skips | Inspect generated HTML outline |
| **Link text** | Descriptive destination text, avoid repeated "click here" | `[JCA Documentation][java.security.Security]` |
| **Images/diagrams** | Accurate `alt`; complex diagrams have text descriptions nearby | Review `img`/`figure` |
| **Tables** | Headers/`th`, captions where needed, info not conveyed by color alone | HTML accessibility checks |
| **Code** | Copyable code, snippets render cleanly | Test snippets and code blocks |
| **Keyboard** | Navigation/search work, visible focus | Browser/assistive tests |
| **Screen reader** | Link names, headings, code blocks understandable | Live testing with assistive tools |
| **Contrast** | Custom themes/styles maintain sufficient contrast | Accessibility audit |
| **Mobile** | API pages readable/searchable on small viewports | Responsive smoke test |

**Never claim a site meets "WCAG AA" merely because `-Xdoclint:accessibility` passed.** That requires a dedicated audit combining automated HTML checks and live browser/assistive-tech testing.

### 9.1. Content must also be reviewed as an API contract

For example, a method might throw `IllegalArgumentException` on invalid input. If Javadoc only says "Processes input", readers miss the precondition. Review against a contract checklist:

- **Behavior:** what does the method return, when do side effects happen, does call order matter?
- **Inputs:** nullability, range, encoding, timezone, empty cases.
- **Errors:** exceptions, retryability, timeouts, cancellation, resource cleanup.
- **Concurrency:** thread safety, synchronization, immutable/mutable, backpressure.
- **Security:** authorization, secrets, sensitive data, trust boundaries.
- **Compatibility:** `@since`, `@deprecated`, and version-accurate migration paths.
- **Examples:** snippets/CLI work on the **target JDK/API**, without changed previews.
- **Performance:** document latency/memory guarantees only with matching tests/contracts.

**Do not check only grammar/Markdown formatting.** A method doc with wrong `@throws` or missing thread-safety notes causes callers to misuse the API even when every link is green.

## 10. Checking `{@snippet}` and `doc-files/*.md`

Current JDKs support `{@snippet}` for presenting code examples. This beats copying a long block without checking compatibility:

```java
/// Usage example:
///
/// {@snippet :
///     int result = Calculator.sumExact(2, 3);
///     System.out.println(result);
/// }
```

**Do not confuse:** Javadoc rendering HTML from a snippet **does not prove the snippet runs as a complete program**. To verify logic, pull examples from **compilable/runnable test source files**, then display the exact section via snippet regions when appropriate. For external snippets, `--snippet-path` and packaging config must point to real files.

For **hybrid snippets** (both inline and external source), Javadoc checks content consistency and fails on drift. Still, plain external snippets can point to an existing file containing wrong business logic. Therefore include:

1. **Compile/unit test** the example sources pulled into docs.
2. **Javadoc parse/snippet gate** checking tags, paths, and regions.
3. **Output check** ensuring code displays intact with right indentation/escaping.
4. **Example review** checking API version, imports, exception handling, and credentials.

`doc-files/*.md` files are supplementary Markdown processed by the standard doclet, distinct from `///` comments inside `.java`. Check **every HTML page generated from `doc-files`**, not only class/module pages. Never publish raw Markdown files assuming the API website will render them the same way `javadoc` does.

Sources: [Oracle JDK 27 — Snippets](https://docs.oracle.com/en/java/javase/27/javadoc/using-snippets.html), [Oracle JDK 27 — Documentation Comment Specification](https://docs.oracle.com/en/java/javase/27/docs/specs/javadoc/doc-comment-spec.html).

## 11. Maven integration: making docs a lifecycle gate

**Maven does not automatically run Javadoc on every `mvn verify` merely because a POM mentions the plugin.** Bind a goal to a lifecycle phase or invoke a Javadoc goal explicitly in CI.

Per currently published **Apache Maven Javadoc Plugin 3.12.0** documentation:

- `<doclint>all</doclint>` selects DocLint groups (equivalent to `-Xdoclint:all`).
- `<failOnError>true</failOnError>` fails builds on tool errors; default is `true`.
- `<failOnWarnings>true</failOnWarnings>` fails builds on warnings; **default is `false`** and must be enabled intentionally.
- `javadoc` generates HTML; `jar` packages a Javadoc JAR; `aggregate` builds multi-module summary reports per configuration.
- `<reporting>` and `<build><plugins>` have different semantics; putting the plugin only in `<pluginManagement>` does not invoke the goal.

### 11.1. Sample `pom.xml` configuration for quality builds

The snippet below is the **`build` section of an existing Maven POM**, not a complete POM file. Goal `jar` is bound to `verify` to both generate HTML and package the Javadoc JAR:

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-javadoc-plugin</artifactId>
      <version>3.12.0</version>
      <configuration>
        <encoding>UTF-8</encoding>
        <doclint>all</doclint>
        <failOnError>true</failOnError>
        <failOnWarnings>true</failOnWarnings>
      </configuration>
      <executions>
        <execution>
          <id>verify-and-package-api-docs</id>
          <phase>verify</phase>
          <goals><goal>jar</goal></goals>
        </execution>
      </executions>
    </plugin>
  </plugins>
</build>
```

Run in CI:

```bash
./mvnw -B -ntp verify

# Or if not bound to lifecycle, invoke directly:
./mvnw -B -ntp \
  org.apache.maven.plugins:maven-javadoc-plugin:3.12.0:javadoc
```

**Verify effectiveness:** logs must prove the goal executed, `failOnWarnings` was active, and HTML/JAR artifacts exist in the goal's output directory. Do not guess every plugin version outputs to the exact same path; `target/site/apidocs`, `target/reports/apidocs`, or configured paths can differ. Identify the actual path from goal/logs and pass it to the link checker.

**Never** pass `-Dmaven.javadoc.skip=true`, `<skip>true</skip>`, inactive Maven profiles, or accidental `-DskipTests` in a job advertised as a full quality gate. When needing only docs validation, invoke `javadoc` instead of building a Javadoc JAR.

### 11.2. Multi-module: separating per-module checks from aggregate

In multi-module Maven repositories:

1. **Per-module Javadoc gates** pinpoint errors inside the exact module with broken sources/comments.
2. **Aggregate docs** verify navigation/cross-module references across the combined site users read.
3. Doc builds need accurate dependency graphs, compile phases, and sibling module artifacts.
4. `javadoc:aggregate` is a **report goal** in the plugin; `aggregate-jar` packages combined docs, without replacing all per-module jobs.
5. Modules lacking Java sources need an **explicitly recorded skip policy** rather than marking empty output as passed.

Sources: [Apache Maven Javadoc Plugin — Usage](https://maven.apache.org/plugins/maven-javadoc-plugin/usage.html), [`javadoc:javadoc` parameters](https://maven.apache.org/plugins/maven-javadoc-plugin/javadoc-mojo.html), [`javadoc:aggregate`](https://maven.apache.org/plugins/maven-javadoc-plugin/aggregate-mojo.html).

## 12. Gradle Kotlin DSL integration: wiring `javadoc` into `check`

In the current **Gradle Java plugin**, the `javadoc` task is created for the main Java source set. `Javadoc.isFailOnError` defaults to `true`, yet **does not block builds on warnings**. Pass `-Werror` and wire the task into the lifecycle CI invokes.

### 12.1. Sample `build.gradle.kts`

```kotlin
import org.gradle.api.tasks.javadoc.Javadoc
import org.gradle.external.javadoc.StandardJavadocDocletOptions

plugins {
    `java-library`
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(25))
    }
}

tasks.withType<Javadoc>().configureEach {
    isFailOnError = true

    val std = options as StandardJavadocDocletOptions
    std.encoding = "UTF-8"
    std.docEncoding = "UTF-8"
    std.charSet = "UTF-8"
    std.addBooleanOption("Xdoclint:all", true)
    std.addBooleanOption("Werror", true)
    std.addBooleanOption("notimestamp", true)
}

tasks.named("check") {
    dependsOn(tasks.named("javadoc"))
}
```

`java-library` is an identifier wrapped in **Kotlin DSL backticks**. Adjust task sources/module paths if a project lacks a standard Java source set, uses custom doclets, or has multiple modules. The JDK 25 LTS toolchain here is simply a supported late-2026 choice; it does not force production to run on 25 when `--release` compilation and compatibility tests are designed properly.

Run:

```bash
./gradlew --no-daemon clean check

# Or check docs alone:
./gradlew --no-daemon javadoc
```

Common output is `build/docs/javadoc`, though read the **actual output directory** if `destinationDirectory` is customized. Gradle's `check` task does not run `javadoc` automatically unless wired via `dependsOn` or invoked directly in CI.

### 12.2. Why use `addBooleanOption`?

`-Xdoclint:all` and `-Werror` are **valueless flags**. Gradle's `addBooleanOption("Xdoclint:all", true)` emits the proper flag, unlike passing an empty string to `addStringOption`. `isFailOnError=true` makes Gradle reflect command failure; `Werror` raises warning **severity** inside Javadoc itself.

Sources: [Gradle Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html), [Gradle Javadoc Task](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.javadoc.Javadoc.html), [Gradle addBooleanOption](https://docs.gradle.org/current/kotlin-dsl/gradle/org.gradle.external.javadoc/-core-javadoc-options/add-boolean-option.html).

## 13. Designing vendor-neutral CI pipelines

A pipeline needs **two separate verification tracks**: **code tests** and **documentation quality**. Both must pass before release:

```mermaid
flowchart TD
    A["Checkout exact commit"] --> B["Pin JDK + Maven/Gradle wrapper"]
    B --> C["Compile + unit/integration tests"]
    B --> D["Javadoc + DocLint + -Werror"]
    C --> E{"Code tests PASS?"}
    D --> F{"Doc generation PASS?"}
    E -- "No" --> X["Block release"]
    F -- "No" --> X
    F -- "Yes" --> G["HTML files, local href/fragment, API coverage"]
    G --> H["External links + accessibility + review"]
    H --> I{"Quality gates PASS?"}
    I -- "No" --> X
    E -- "Yes" --> I
    I -- "Yes" --> J["Package versioned docs artifact"]
    J --> K["Stage, smoke-check URLs, then publish"]
```

### 13.1. Sample CI shell job for the Gradle project in section 12

```bash
#!/usr/bin/env bash
set -euo pipefail

java -version
./gradlew --version

# check dependsOn javadoc per the sample config:
./gradlew --no-daemon --stacktrace clean check

# File existence checks — NOT YET full HTML QA:
test -s build/docs/javadoc/index.html
test -s build/docs/javadoc/element-list

# Real projects must add a maintained HTML link/fragment checker.
echo "Code tests and Javadoc command passed"
```

**Never** mistake `test -s` for a link checker: it checks only file presence and non-zero size. Local `href`/`id`, module/package navigation, external URLs, and accessibility are separate steps.

### 13.2. Platform-agnostic jobs for GitHub Actions/GitLab/Jenkins

| Job | Input | PASS condition |
| --- | --- | --- |
| **Build/test** | Commit SHA, JDK, lockfile | Tests/code quality pass |
| **Javadoc** | Source, module path, options | Exit 0, DocLint warnings per policy |
| **Artifact smoke** | Output docs tree | Main, module/package/type pages, `element-list` non-empty |
| **Local links** | HTML and target anchors | 0 broken local hrefs/fragments |
| **External links** | Docs URLs/metadata with pinned versions | Required URLs reachable per retry/policy |
| **Accessibility** | Generated HTML/representative pages | Automated checks + review completed |
| **Publish** | QA'd artifact and checksum | Right version, immutable, staging URLs PASS |

Code tests and Javadoc can run in parallel; promote only when **both succeed**. If a PR comes from a fork or untrusted contributor, isolate the link checker's network so Javadoc URLs cannot probe private IPs/metadata services, and withhold publish secrets from jobs running unreviewed content.

### 13.3. Multi-module and omitted docs

- Fast per-module jobs give quick PR feedback.
- Aggregate job before merge/release verifies cross-module navigation.
- Third-party docs use version-pinned metadata, never uncontrolled `latest`.
- Modules lacking Java sources require an explicit skip policy rather than emitting empty HTML as PASS.
- Retain inspected artifacts on failure so authors can view actual HTML/logs, bounded by retention and access rules.

## 14. Reproducibility: timestamps and toolchains are inputs

JDK 27 `javadoc` supports:

```bash
# Omit hidden timestamps on generated pages to reduce diffs:
javadoc -notimestamp ...

# Or set a deterministic timestamp using ISO 8601 syntax:
javadoc --date 2026-11-29T10:00:00+07:00 ...
```

**Do not combine `-notimestamp` and `--date`**. `--date` is an advanced option with valid-date constraints; if the goal is low-noise builds, `-notimestamp` is usually simpler to operate.

Other inputs that change output even when source is untouched:

- JDK/doclet version, locale/time zone, stylesheet/theme/`-windowtitle`.
- Module/source set selection, visibility filters, custom taglets.
- Dependency versions, platform links, and external `element-list` metadata.
- Annotation processor/generated source ordering.
- Build-injected version/hash/date in `-header` or `-bottom`.
- Snippet/source file changes, search indexes, and asset pipelines.

**Reproducibility** means pinning the inputs of **one build toolchain**, not demanding JDK 23 and JDK 27 HTML match **byte-for-byte**. Across JDK upgrades, review diffs by API semantics and navigation.

### 14.1. Storing a release-evidence manifest

```yaml
# Illustrative data, NOT Javadoc syntax:
docs:
  source_revision: "commit-sha"
  library_version: "2.3.0"
  jdk_vendor_build: "vendor / JDK 25.0.x"
  build_tool: "pinned Gradle/Maven wrapper"
  output_path: "build/docs/javadoc"
  source_encoding: "UTF-8"
  doclint: "all"
  fail_on_warnings: true
  external_metadata: "version-locked"
  artifact_checksum: "sha256 from verified archive"
  public_url: "/docs/api/2.3.0/"
```

Never place secrets/access tokens in generated HTML, build logs, or manifests.

## 15. Reconciling documentation with API contracts and release versions

A library can compile cleanly while its **user-facing API contract changed**: a method was dropped, a new overload appeared, exception contracts changed, or minimum JDK increased. The doc build must reflect those changes accurately.

| Java API change | Required signal in docs | Supporting gate |
| --- | --- | --- |
| Added public type | Type page and navigation/package index appear | API surface inventory |
| Added overload | Distinct method signature/anchor; links target right overload | Local fragment checker |
| Renamed method | Javadoc links updated, or old docs remain under old version | DocLint reference + compatibility review |
| Changed visibility/exports | Public docs hide internal/private types | `module-info` review + page inventory |
| New `@Deprecated` | `@deprecated` describes replacement and timeline | API review |
| Raised minimum JDK | `@since`/platform links match; examples use APIs present on that JDK | `--release` + runtime tests |
| Changed nullability/exceptions | `@param`/`@throws` match implementation | Unit/contract tests |
| Changed concurrency semantics | Docs reflect thread safety, blocking/cancellation | Integration tests |
| Changed serialization/protocol | Docs/`@since`/migration guide match version | Compatibility tests |

**Never substitute Javadoc for binary compatibility checking.** Issues like generics erasure, constant inlining, interface method resolution, module exports, and serialization formats can break without the doc gate noticing. Combine compiler/ABI checkers, unit/integration tests, and API review.

### 15.1. Publish by version, never overwrite old pages

Example:

```text
/docs/api/2.2.0/
/docs/api/2.3.0/
/docs/api/latest/      # alias to a single specific version only
```

Users on `2.2.0` must view the API actually present in their running version rather than being silently redirected to v2.3.0 and suggested non-existent methods.

**Release docs requirements:**

- Record source commit, library/artifact version, and JDK version.
- Pin external dependency URLs to matching versions rather than defaulting to `latest`.
- Keep old docs alive during their support window; use controlled redirects if URLs move.
- **Promote the exact CI-verified artifact intact** from staging to production rather than silently rebuilding with another toolchain.
- Maintain a **publish rollback** procedure for bad docs without rolling back the Java runtime merely to fix docs.

### 15.2. Distinguishing "structurally complete" from "behaviorally accurate"

Example:

```java
/// Looks up a value by key and waits up to a timeout.
///
/// @param key lookup key, must not be `null`
/// @param timeout wait limit, must be positive
/// @return value if found; `null` if absent
/// @throws IllegalArgumentException if timeout is invalid
public Value find(String key, Duration timeout);
```

`Value` and `Duration` are illustrative types. DocLint accepts all `@param`, `@return`, and `@throws` tags as valid text, **yet cannot prove** the implementation actually rejects `timeout <= 0`, returns `null` when absent, or honors the timeout under load. That requires **contract tests**.

**Principle:** DocLint checks **structural expression quality**, while tests/reviews verify **the truth of API promises**.

## 16. Troubleshooting documentation checks in builds

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `javadoc: error: cannot find symbol` | Wrong import, missing dependency, module graph, or method signature | Check source/package, `requires`, classpath |
| `@param` warning/error | Tag parameter name differs from declaration | Fix tag; do not disable `reference` |
| Flood of doc warnings | Public API lacks descriptions and tags | Prioritize public surface, time-bound `missing` policy |
| `mvn verify` green despite doc warnings | Maven `failOnWarnings` defaults to false | Enable `<failOnWarnings>true</failOnWarnings>` |
| `gradle check` green yet no docs generated | `javadoc` not in task graph | Add `check.dependsOn(javadoc)` or invoke task explicitly |
| Maven `verify` skips Javadoc | Plugin only under `reporting`/`pluginManagement` | Bind execution phase or call goal directly |
| `///` loses top section | Unprefixed physical blank line split comment | Keep comment lines contiguous |
| `[Type#method]` renders literally | Wrong Markdown syntax, import/scope, or inside code span | Check symbol, HTML output, and DocLint |
| Only one class HTML generated | Javadoc targeted a single source file instead of module/packages | Run with module/package scope |
| `-link` fails due to network | Unable to fetch `element-list` metadata | Use `-linkoffline` with version-pinned cache |
| Local link `#foo` missing target | Doclet changed anchor or hard-coded fragment | Use Java symbol link, run local checker |
| HTML differs on every build | Timestamp, JDK, locale, external metadata changed | `-notimestamp`, pin toolchain/options |
| Link checker chokes on encoded URIs | Regex parser or missing URI normalization | Use maintained HTML parser/URI logic |
| Browser displays garbled text | Source/output encoding mismatch | UTF-8, check HTTP charset when publishing |
| Docs page exposes private source | `-private` or `-linksource` enabled unreviewed | Restrict public surface and source linking |
| External URL 404s post-publish | Docs site moved path/version | Check URLs, pin versions, add redirects |
| Missing `element-list` | Copied individual HTML files, omitted metadata | Publish entire output directory |
| `{@snippet}` shows wrong code | Wrong region, source/path, or snippet drift | Test snippets and inspect HTML |
| Docs job skipped on PR | Broken pipeline branch condition/filter | Test negative fixtures and task graph |
| Link checker hits internal IP | PR-supplied URL unrestricted | Network isolation, allowlist, SSRF hardening |
| `@deprecated` lacks migration path | API content unreviewed | Add replacement API and timeline |
| Tool too old to parse `///` | Pre-JDK 23 Javadoc | Use supported JDK 23+ toolchain |

### 16.1. Do not fix failures by weakening the quality gate

Patterns that create false greens:

```text
-Xdoclint:none
continue-on-error: true
maven.javadoc.skip=true
maven.javadoc.failOnWarnings=false   # when policy requires warnings = errors
gradle javadoc.ignoreFailures=true   # not a recommended configuration
```

**Note:** `gradle javadoc.ignoreFailures=true` above only illustrates **a flawed mindset**, not a claim that the `Javadoc` task has an `ignoreFailures` property. In Gradle, use the real `isFailOnError` API and `-Werror` rather than guessing from other task types.

If forced to temporarily exclude `missing` in a legacy module, record **scope, reason, owner, and deadline**, and still require `reference/syntax/html/accessibility`. A pipeline that does not genuinely check docs must report **SKIPPED**, never PASS.

## 17. Case study: docs build succeeds yet links break after an API upgrade

Suppose hypothetical library `com.example.orders` changes:

```java
// Version 1:
public Result fetch(String id);

// Version 2:
public Result fetch(String id, Duration timeout);
```

An API consumer still comments:

```java
/// Calls [OrderClient#fetch(String)] to fetch data.
```

**Gate-by-gate analysis:**

1. **Library v2 compiler** may PASS because the new method is a valid Java declaration.
2. **Consumer v2 DocLint `reference`** may FAIL if `OrderClient#fetch(String)` no longer exists and the build uses the v2 dependency.
3. If the comment uses a **raw URL** pointing to `#fetch(java.lang.String)` in v1 docs, DocLint may miss it; **HTML link checkers or post-publish checks** catch the broken fragment.
4. If consumers still run v1 runtime/JARs, v1 docs must stay reachable rather than sending v1 users to v2 without warning.

**Controlled remediation:**

- Update JavaDoc target to `[OrderClient#fetch(String, Duration)]` with valid import/fully qualified type.
- Document `timeout` semantics in `@param`, `@throws`, `@since`, or migration notes.
- Run compiler, Javadoc, DocLint, local fragment checker, and API contract tests.
- Publish v2 docs at a versioned URL; retain v1 docs during the support window.
- If the breaking change was unapproved, fix the API design rather than only patching the doc link.

**Lesson:** never equate "Javadoc runs cleanly" with "API consumers can use the library safely." An HTML file can be syntactically spotless while wrong on compatibility/behavior.

## 18. Pre-PR-approval and pre-release checklist

### Before generating documentation

- [ ] Select JDK 23+ for `///` and use a vendor-updated release; no `--enable-preview` for JEP 467.
- [ ] Record JDK vendor/build, Gradle/Maven wrapper toolchain, dependency versions, and source commit.
- [ ] Configure exact public/protected API scope, module/package source paths, and target JDK release.
- [ ] Java source compiles and unit/integration/compatibility tests PASS.
- [ ] `module-info.java`/`package-info.java` have docs when public modules/packages need explanation.
- [ ] Public methods/types include `@param`, `@return`, `@throws`, `@since`, `@deprecated` where applicable, explaining behavior accurately.
- [ ] Markdown `///` lines are contiguous, symbol links match exact types/members/overloads, and clickable links stay outside code spans.
- [ ] Snippets and external `doc-files` are prepared alongside the matching source/release.

### During the `javadoc` step

- [ ] Run `-Xdoclint:all -Werror` or an owned, time-bound exception policy.
- [ ] In Maven, `failOnWarnings=true` is enabled when warnings are errors; goal actually executes in `verify` or CI.
- [ ] In Gradle, `javadoc` is wired into jobs/`check` and `addBooleanOption("Werror", true)` is active.
- [ ] CI checks exit status without `|| true` or ignored failures.
- [ ] UTF-8 encoding and output charset support Unicode/Vietnamese cleanly.
- [ ] `-private` and `-linksource` are not exposed without a security review.
- [ ] `-notimestamp` or a reproducibility strategy is applied consistently.
- [ ] HTML output includes `index.html`, `element-list`, and key API pages.

### After generating documentation

- [ ] Run a **local href + fragment checker** on actual generated HTML, not file-existence checks alone.
- [ ] Check cross-module links and versions in `element-list`/`package-list`.
- [ ] Check external links under retry/allowlist policies; separate transient remote errors from broken links.
- [ ] Accessibility checks cover labels/alt/headings/tables alongside reader-experience review.
- [ ] Cross-check API surface/`@since`/`@deprecated`/migration notes against the actual release.
- [ ] Code snippets are compiled/tested if promised runnable, not merely rendered.
- [ ] Documentation archive carries commit/version/JDK metadata and checksum, promoted intact on publish.
- [ ] Test a **negative fixture** to prove the pipeline genuinely FAILS on a broken JavaDoc reference.
- [ ] Never publish docs if a hard gate FAILS; any exception needs owner, rationale, and expiry.
- [ ] Keep older versioned docs and redirects while users still depend on them.
- [ ] Prevent public CI link checkers from reaching private IPs or holding unnecessary publish credentials.

## 19. Review questions

**1. Is `javac` PASS enough to publish API docs?** No. `@param`/symbol links/HTML pages may still be wrong; run Javadoc + artifact verification.

**2. Is Javadoc Markdown `///` in Java 23 a preview feature?** No. It is a standard feature under **JEP 467**, still supported in JDK 24–27.

**3. What two things do `-Xdoclint:all` and `-Werror` do?** The first enables check groups; the second converts warnings into errors, causing the command to fail.

**4. What are the five DocLint groups?** `accessibility`, `html`, `missing`, `reference`, and `syntax`.

**5. Why does DocLint PASS not prove every external URL is alive?** DocLint does not fetch and verify all remote pages; an external link checker is required.

**6. What must be checked besides `index.html`?** Module/package/type pages, `element-list`, local `href`s and fragments, external links, and accessibility.

**7. Does `failOnWarnings` in Maven Javadoc Plugin block warnings by default?** No, it defaults to `false`; set `true` per policy.

**8. Why does Gradle `check` sometimes not run Javadoc?** `javadoc` is a separate task that must be wired via dependency or invoked directly.

**9. Does `-linkoffline` guarantee external URLs exist?** No. It gives Javadoc local metadata and writes the URL into HTML; remote websites can still 404.

**10. Can `-notimestamp` and `--date` be used together on JDK 27?** No. Choose one.

**11. Why is `-linksource` risky for public docs?** It can expose private implementation/source details in the output.

**12. Does a properly rendered `{@snippet}` guarantee the Java code runs?** No. Compile/test snippet sources and verify against the contract.

**13. If a Javadoc link to `#method(...)` breaks after a Java version upgrade, how should it be fixed?** Prefer Java symbol references over hard-coded URL fragments, then test generated HTML.

**14. If doc generation PASSES yet a public package was omitted, is the result complete?** No. API coverage gates must detect missing module/package/type pages.

**15. Why avoid serving a single `latest` URL for every doc version?** Users of older library versions can be misled into APIs that do not exist in their runtime; maintain versioned docs.

## 20. Official and current references

1. [JEP 467 — Markdown Documentation Comments](https://openjdk.org/jeps/467): `///` final since Java 23.
2. [Oracle JDK 23 — Markdown in Documentation Comments](https://docs.oracle.com/en/java/javase/23/javadoc/using-markdown-documentation-comments.html): status at release 23.
3. [Oracle JDK 27 — Javadoc Guide](https://docs.oracle.com/en/java/javase/27/javadoc/index.html): standard doclet, CSS, snippets, Markdown.
4. [Oracle JDK 27 — The javadoc Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javadoc.html): `-Xdoclint`, `-Werror`, `-link`, `-linkoffline`, `-notimestamp`, `--date`, and visibility options.
5. [Oracle JDK 27 — Documentation Comment Specification](https://docs.oracle.com/en/java/javase/27/docs/specs/javadoc/doc-comment-spec.html): tags, symbol references, scope, snippets, and `doc-files/*.md`.
6. [Oracle JDK 27 — Markdown in Documentation Comments](https://docs.oracle.com/en/java/javase/27/javadoc/using-markdown-documentation-comments.html): link syntax and comment formatting.
7. [Oracle JDK 27 — Snippets in JavaDoc](https://docs.oracle.com/en/java/javase/27/javadoc/using-snippets.html): external snippets, regions, and source references.
8. [Oracle JDK 27 — The javac Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html): compiler options and doc-comment lint.
9. [Apache Maven Javadoc Plugin 3.12.0 — Usage](https://maven.apache.org/plugins/maven-javadoc-plugin/usage.html): build/report integration.
10. [Apache Maven Javadoc Plugin 3.12.0 — javadoc:javadoc](https://maven.apache.org/plugins/maven-javadoc-plugin/javadoc-mojo.html): `doclint`, `failOnError`, `failOnWarnings`, and output behavior.
11. [Apache Maven Javadoc Plugin — javadoc:jar](https://maven.apache.org/plugins/maven-javadoc-plugin/jar-mojo.html), [aggregate](https://maven.apache.org/plugins/maven-javadoc-plugin/aggregate-mojo.html): docs JAR and multimodule docs.
12. [Gradle — Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html): `javadoc` task.
13. [Gradle — Javadoc Task](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.javadoc.Javadoc.html): `failOnError`, toolchain, destination.
14. [Gradle — CoreJavadocOptions.addBooleanOption](https://docs.gradle.org/current/kotlin-dsl/gradle/org.gradle.external.javadoc/-core-javadoc-options/add-boolean-option.html): passing `-Xdoclint` and `-Werror` properly in Kotlin DSL.
15. [JEP 466 — Class-File API (Second Preview)](https://openjdk.org/jeps/466), [JEP 484 — Class-File API (Final)](https://openjdk.org/jeps/484): distinguishes final Java 23 Javadoc Markdown from contemporaneous preview bytecode APIs.

> **Remember:** API documentation is a **build artifact**. Verify it at **two layers**: `javadoc -Xdoclint:all -Werror` for comments/tags/references, and **generated HTML** for module/package/type pages, `element-list`, local `href`s/fragments, external URLs, accessibility, and API contract accuracy. Maven/Gradle must enforce real CI gates without ignoring warnings. Markdown Javadoc `///` was standardized in Java 23 (JEP 467) and remains supported on current JDKs; publish docs only when they **point to the right API, reflect actual behavior, and are verified by version**.
