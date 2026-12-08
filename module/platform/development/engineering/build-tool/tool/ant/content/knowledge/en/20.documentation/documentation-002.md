# Configuring Source, Classpath, Encoding, and Javadoc Links in Apache Ant

Apache Ant provides the `javadoc` task to generate API documentation from Javadoc comments in Java source code. A successful documentation build needs to locate the right source packages, resolve the data types referenced by the source, read `.java` files with the correct encoding, and create links to external APIs. If any of these parts is misconfigured, the documentation may miss packages, report missing classes, display Vietnamese characters improperly, or contain broken links.

Four configuration areas to distinguish are:

- `sourcepath`: where the Java source code to document resides.
- `classpath`: where the classes and libraries referenced by the source reside.
- `encoding`, `docencoding`, `charset`: how sources are read and how Javadoc HTML is written.
- `link` or `linkoffline`: links to API documentation generated elsewhere, such as the Java SE API.

The `javadoc` task only generates documentation; it does not compile sources into `.class` files. In a buildfile, `compile` is typically run first to produce class outputs and dependencies, followed by `javadoc` with the corresponding `sourcepath` and `classpath`.

## 1. Where Does Javadoc Get Its Information?

Javadoc reads Java sources and `/** ... */` comments attached to packages, classes, constructors, methods, or fields. It parses declarations and data types to generate HTML pages for the API.

Example:

```java
package com.example.inventory;

/**
 * Manages item quantities in the warehouse.
 *
 * <p>This class provides operations to read and update inventory levels.</p>
 *
 * @since 1.0
 */
public class InventoryService {

    /**
     * Calculates the total quantity after receiving additional stock.
     *
     * @param current current quantity
     * @param incoming incoming quantity
     * @return total quantity after receiving stock
     * @throws IllegalArgumentException if either quantity is negative
     */
    public int receive(int current, int incoming) {
        if (current < 0 || incoming < 0) {
            throw new IllegalArgumentException("Quantity must be non-negative");
        }
        return current + incoming;
    }
}
```

Javadoc takes descriptions from comments and structural information from source declarations. Tags such as `@param`, `@return`, `@throws`, `@since`, `@deprecated`, and inline tags like `{@link ...}` give the documentation clear semantics and navigation.

## 2. Selecting Sources with `sourcepath` and Packages

`sourcepath` specifies one or more root directories containing the Java package tree. If the package is `com.example.inventory`, the file typically resides under:

```text
src/main/java/
└── com/
    └── example/
        └── inventory/
            └── InventoryService.java
```

In Ant, you can declare `sourcepath` and the list of packages using the `packagenames` attribute:

```xml
<javadoc sourcepath="src/main/java"
         destdir="build/docs/api"
         packagenames="com.example.inventory,com.example.catalog"/>
```

- `sourcepath` is the root directory of the source tree.
- `packagenames` is a comma-separated list of packages to document.
- `destdir` is the directory that receives the generated HTML.

The package path must match the directory structure and the `package` declaration in the source. If the source resides at `src/main/java` but `sourcepath` points directly to `src/main/java/com/example`, Javadoc may fail to find packages by their expected full names.

### Specifying Packages or Source Files

There are two common ways to select inputs:

1. Use `sourcepath` together with `packagenames` when documenting one or more packages.
2. Use a `sourcefiles` list when explicitly specifying individual Java files.

Example selecting packages:

```xml
<javadoc sourcepath="${src.main.java}"
         destdir="${javadoc.dir}"
         packagenames="com.example.api,com.example.model"/>
```

Example selecting specific source files:

```xml
<javadoc destdir="${javadoc.dir}"
         sourcefiles="src/main/java/com/example/api/InventoryService.java,src/main/java/com/example/api/ProductService.java"/>
```

Avoid configuring both `packagenames` and `sourcefiles` unless you have a clear intention regarding documentation scope. For larger projects, selecting packages is usually easier to maintain because adding new classes to a package does not require editing a per-file list.

### Excluding Packages

You can exclude internal packages from public documentation using the `excludepackagenames` attribute:

```xml
<javadoc sourcepath="${src.main.java}"
         destdir="${javadoc.dir}"
         packagenames="com.example.*"
         excludepackagenames="com.example.internal,com.example.generated"/>
```

Ensure package patterns accurately cover the packages you intend to document. If the project requires fine-grained control over the directory tree, you can use a nested `packageset` with include/exclude rules instead of a broad list.

## 3. Distinguishing `sourcepath` and `classpath`

These two attributes are often confused, yet they serve distinct responsibilities:

| Attribute | Contents | Purpose |
|---|---|---|
| `sourcepath` | Root directories of `.java` files | Locates source packages and related sources |
| `classpath` | `.class` directories and JAR files | Resolves data types referenced by the source |
| `bootclasspath` | Platform library classes on older JDKs | Replaces platform classes in legacy Java environments; not a typical setting for modern JDKs |

Suppose a source file declares:

```java
import com.example.shared.Money;
import org.apache.commons.lang3.StringUtils;
```

Javadoc needs to locate `Money` and `StringUtils` to analyze the API and build type links. If `Money` has been compiled into `build/classes/main` and `StringUtils` is in the Commons Lang JAR, include both on the classpath.

```xml
<path id="api.classpath">
    <pathelement location="build/classes/main"/>
    <fileset dir="lib/main" includes="**/*.jar"/>
</path>

<javadoc sourcepath="src/main/java"
         destdir="build/docs/api"
         packagenames="com.example.api,com.example.model">
    <classpath refid="api.classpath"/>
</javadoc>
```

`sourcepath` still needs to point to the sources being documented; `classpath` does not replace `sourcepath`. Conversely, `sourcepath` does not automatically include external JARs imported by the source code.

### Reusing the Classpath from the Compile Step

To keep Javadoc from using a different dependency set than `javac`, declare a shared path:

```xml
<path id="main.compile.classpath">
    <fileset dir="lib/main" includes="**/*.jar"/>
</path>

<target name="compile">
    <mkdir dir="build/classes/main"/>
    <javac srcdir="src/main/java"
           destdir="build/classes/main"
           encoding="UTF-8"
           includeantruntime="false">
        <classpath refid="main.compile.classpath"/>
    </javac>
</target>

<target name="javadoc" depends="compile">
    <javadoc sourcepath="src/main/java"
             destdir="build/docs/api"
             packagenames="com.example.api,com.example.model">
        <classpath>
            <pathelement location="build/classes/main"/>
            <path refid="main.compile.classpath"/>
        </classpath>
    </javadoc>
</target>
```

Here, Javadoc sees both the compiled class outputs and the same external libraries used by compilation. If the source references another module provided as a JAR, that JAR must be on the classpath. If the project uses the Java Platform Module System's module path, review the corresponding Javadoc/JDK configuration rather than assuming the traditional classpath is always sufficient.

## 4. Configuring Encoding for Source and Output HTML

For projects containing Vietnamese comments, declare encoding explicitly. The `javadoc` task has three related attributes:

| Attribute | Effect |
|---|---|
| `encoding` | Charset used to read Java source files |
| `docencoding` | Charset used to write generated HTML files |
| `charset` | Charset declared in HTML metadata for browser decoding |

Example:

```xml
<javadoc sourcepath="src/main/java"
         destdir="build/docs/api"
         packagenames="com.example.api"
         encoding="UTF-8"
         docencoding="UTF-8"
         charset="UTF-8"/>
```

These three attributes handle different stages. If Java source files are saved in UTF-8, `encoding` must be UTF-8 for Javadoc to read comments accurately. `docencoding` controls the output HTML bytes. `charset` helps browsers interpret the HTML encoding correctly.

The `build.xml` buildfile itself should also be saved with the matching encoding and XML declaration:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="api-docs" default="javadoc">
    <property name="javadoc.title" value="Application API Documentation"/>
</project>
```

Do not change only `charset` to UTF-8 if the HTML bytes are still written with a different charset. Metadata and actual bytes must match.

### Vietnamese Diacritics in Javadoc Comments

Example comment:

```java
/**
 * Trả về thông tin khách hàng đã đăng ký.
 *
 * @param customerId mã khách hàng
 * @return thông tin khách hàng hoặc {@code null} nếu không tìm thấy
 */
Customer findCustomer(String customerId);
```

If the source is saved in UTF-8 and the task uses `encoding="UTF-8"`, characters such as `khách hàng`, `mã`, and `không tìm thấy` are read properly. When output uses UTF-8 and the HTML declares UTF-8, browsers render the content cleanly.

If Javadoc exhibits mojibake, inspect the source file bytes, `encoding`, `docencoding`, `charset`, and browser settings. Do not confuse terminal font issues with HTML encoding issues.

## 5. Linking to External Javadoc with `link`

A project's API often references types from the JDK or other libraries. To turn type names in the documentation into links to their corresponding Javadoc, use the nested `<link>` element.

Example linking to the Java SE 17 API:

```xml
<javadoc sourcepath="${src.main.java}"
         destdir="${javadoc.dir}"
         packagenames="com.example.api"
         encoding="UTF-8"
         docencoding="UTF-8"
         charset="UTF-8">
    <link href="https://docs.oracle.com/en/java/javase/17/docs/api/"/>
</javadoc>
```

`href` is the root URL of the external Javadoc set. Javadoc reads the package list published by the external documentation (such as `element-list` on modern JDKs) to build links to the respective classes and packages.

Links only work properly when the URL points to the matching documentation version and the external documentation exposes compatible package list metadata. If the project compiles against Java 17, linking to the Java SE 17 API ensures readers see the exact API the source targets. If the source supports multiple JDK versions, choose the reference documentation according to the project's compatibility policy.

`link` generally requires network access to the URL when Javadoc generates docs in order to read the package list. Offline builds or restricted networks may cause this step to fail.

## 6. Offline Linking with `linkoffline`

When the build environment has no Internet access, you can use `linkoffline`. This provides the target documentation URL alongside the local path to the package list file Javadoc needs to construct links.

For example, suppose you have saved the Java SE 17 `element-list` file at `tools/javadoc/java-se-17/element-list`:

```xml
<javadoc sourcepath="${src.main.java}"
         destdir="${javadoc.dir}"
         packagenames="com.example.api"
         encoding="UTF-8"
         docencoding="UTF-8"
         charset="UTF-8">
    <linkoffline
        href="https://docs.oracle.com/en/java/javase/17/docs/api/"
        packagelistLoc="tools/javadoc/java-se-17/element-list"/>
</javadoc>
```

Here:

- `href` remains the URL that links inside the HTML will point to.
- `packagelistLoc` is the local path to the package list / element list file used to map package and class names.
- Javadoc does not need to fetch the package list over the network during documentation generation.

`linkoffline` does not download the entire external Javadoc locally. It only supplies the package list metadata to generate link URLs; readers still need access to the `href` URL when opening links. If external documentation must also be viewable offline, store the HTML Javadoc set separately and link to an appropriate internal location.

On older JDKs, the list may be named `package-list`; on newer JDKs, it is typically `element-list`. Use the file matching the target documentation set and Javadoc version in use.

## 7. Linking External Library Javadocs

Beyond the JDK, you can create links to Javadocs of libraries such as Apache Commons Lang or an internal library. Example:

```xml
<javadoc sourcepath="${src.main.java}"
         destdir="${javadoc.dir}"
         packagenames="com.example.api"
         encoding="UTF-8"
         docencoding="UTF-8"
         charset="UTF-8">
    <link href="https://docs.oracle.com/en/java/javase/17/docs/api/"/>
    <link href="https://commons.apache.org/proper/commons-lang/javadocs/api-3.14.0/"/>
</javadoc>
```

External Javadoc paths vary by library version. Link to the exact dependency version being used, or use a stable URL managed by the team. Linking to the wrong version can send readers to nonexistent APIs or signatures that differ from the code in use.

For internal libraries, teams can publish Javadocs to a shared documentation site and point `<link>` to that URL. If builds cannot reach that site during doc generation, save the appropriate package list and use `linkoffline`.

## 8. Organizing Documentation Content

In addition to sources, classpath, and links, the `javadoc` task controls API scope and information displayed on the pages:

```xml
<javadoc sourcepath="${src.main.java}"
         destdir="${javadoc.dir}"
         packagenames="com.example.api,com.example.model"
         access="protected"
         author="true"
         version="true"
         use="true"
         windowtitle="Inventory API"
         doctitle="Inventory Application API"
         encoding="UTF-8"
         docencoding="UTF-8"
         charset="UTF-8"
         failonerror="true"/>
```

- `access` determines the member visibility level included in the documentation, such as `public`, `protected`, `package`, or `private`.
- `author` and `version` allow `@author` and `@version` tags to appear in the documentation.
- `use` generates API usage cross-reference pages.
- `windowtitle` and `doctitle` set the window title and main title of the documentation set.
- `failonerror` instructs Ant to stop the build if Javadoc returns an error.

For public libraries, `access="protected"` is typically appropriate because it covers the public/protected API that consumers can call or subclass. If you want to document package/private members for internal purposes, consider a broader access level and avoid publishing internal documentation externally.

You can group packages on the overview page using the nested `group` element, making large documentation sets easier to navigate. Choose groups by functional domain, such as public API, model, and integration.

## 9. Checking Comment Quality with DocLint

Javadoc can check for certain errors in comments and tags. On JDKs supporting DocLint, enable checks with the `-Xdoclint:all` parameter:

```xml
<javadoc sourcepath="${src.main.java}"
         destdir="${javadoc.dir}"
         packagenames="com.example.api"
         encoding="UTF-8"
         docencoding="UTF-8"
         charset="UTF-8"
         failonerror="true"
         additionalparam="-Xdoclint:all"/>
```

DocLint helps catch issues such as invalid HTML/Javadoc tags, missing content in checked locations, and broken references. Depending on the JDK, the check set and warning severity may vary. Do not disable all checks merely to pass the build; fix comments or configure check levels intentionally.

Tags should be used with proper semantics:

| Tag | Used For |
|---|---|
| `@param` | Describing a method/constructor parameter or type parameter |
| `@return` | Describing a method's return value |
| `@throws` / `@exception` | Describing exceptions that may be thrown |
| `@since` | Version in which the API was added |
| `@deprecated` | Obsolete API; should state an alternative |
| `{@link ...}` | Linking to another class, method, or member |
| `{@code ...}` | Displaying inline code without HTML interpretation |
| `{@literal ...}` | Displaying literal text without HTML interpretation |

Example:

```java
/**
 * Normalizes a product code into standard form.
 *
 * @param rawCode input code; must not be {@code null}
 * @return normalized code
 * @throws IllegalArgumentException if the code is empty
 * @see java.util.Locale
 * @since 2.0
 */
String normalize(String rawCode);
```

## 10. Complete Buildfile Example

Suppose the project has the following structure:

```text
project/
├── build.xml
├── src/main/java/
│   └── com/example/api/InventoryService.java
├── lib/main/
│   └── commons-lang3-3.14.0.jar
└── tools/javadoc/java-se-17/
    └── element-list
```

A buildfile that generates Javadoc for two packages, reads UTF-8 sources, resolves classes using the compile classpath, and links offline to the Java SE 17 API:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="inventory-api-docs" default="javadoc" basedir=".">

    <property name="src.main.java" location="src/main/java"/>
    <property name="build.dir" location="build"/>
    <property name="classes.dir" location="${build.dir}/classes/main"/>
    <property name="javadoc.dir" location="${build.dir}/docs/api"/>

    <path id="main.compile.classpath">
        <fileset dir="lib/main" includes="**/*.jar"/>
    </path>

    <target name="init">
        <mkdir dir="${classes.dir}"/>
        <mkdir dir="${javadoc.dir}"/>
    </target>

    <target name="compile" depends="init">
        <javac srcdir="${src.main.java}"
               destdir="${classes.dir}"
               encoding="UTF-8"
               includeantruntime="false">
            <classpath refid="main.compile.classpath"/>
        </javac>
    </target>

    <target name="javadoc" depends="compile">
        <javadoc sourcepath="${src.main.java}"
                 destdir="${javadoc.dir}"
                 packagenames="com.example.api,com.example.model"
                 access="protected"
                 encoding="UTF-8"
                 docencoding="UTF-8"
                 charset="UTF-8"
                 author="true"
                 version="true"
                 use="true"
                 windowtitle="Inventory API"
                 doctitle="Inventory Application API"
                 failonerror="true"
                 additionalparam="-Xdoclint:all">
            <classpath>
                <pathelement location="${classes.dir}"/>
                <path refid="main.compile.classpath"/>
            </classpath>
            <linkoffline
                href="https://docs.oracle.com/en/java/javase/17/docs/api/"
                packagelistLoc="tools/javadoc/java-se-17/element-list"/>
        </javadoc>
    </target>

</project>
```

In this example, the `compile` target ensures class outputs are available. The `javadoc` target uses `sourcepath` to locate source packages and `classpath` to resolve types referenced by the source. The three encoding attributes ensure Vietnamese comments are read and HTML is written in UTF-8. `linkoffline` uses the local `element-list` to generate links to Java SE 17 without needing to download the package list during the build.

Run:

```bash
ant javadoc
```

The documentation set is generated under `build/docs/api`. The entry page is typically `index.html`; open it in a browser to inspect packages, classes, Vietnamese content, and external links.

## 11. Generating Javadoc in CI and Offline Builds

To generate documentation reliably on developer machines and in CI:

- Keep the same `sourcepath` and package selection across all environments.
- Use a classpath shared with compilation to prevent missing data types.
- Declare `encoding`, `docencoding`, and `charset` explicitly.
- Pin external documentation URLs to the dependency or JDK version.
- Use `linkoffline` and store the corresponding package list if builds must run without Internet access.
- Save the Javadoc directory as a separate CI artifact; do not bundle API docs into the runtime JAR unless the project explicitly requires it.
- Enable DocLint or comment checks in the pipeline so documentation errors are caught early.
- Publish documentation only after the Javadoc task completes successfully.

`linkoffline` only makes the package-list resolution step network-independent. Hyperlinks in the generated HTML still point to the URL declared in `href`; readers still need network access or an internally hosted Javadoc copy to follow them.

## 12. Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Package not found | `sourcepath` points to the wrong root directory or package name is incorrect | Point to the source root and check `package` declarations |
| Javadoc reports imported class not found | Missing class output or JAR on the classpath | Add `build/classes` and corresponding dependencies to nested `classpath` |
| Documentation missing a new package | `packagenames` list is outdated or pattern does not match the package | Expand package selection or use `packageset` with appropriate includes |
| Corrupted Vietnamese diacritics in comments | `encoding` does not match source or HTML output/meta are inconsistent | Use UTF-8 consistently for source, `docencoding`, and `charset` |
| Links to JDK API not generated | Wrong URL, unreachable package list, or version mismatch | Check the URL and use `linkoffline` with the matching `element-list`/`package-list` |
| Offline build fails at the link step | `<link>` tries to fetch the package list from a URL | Save the package list locally and switch to `<linkoffline>` |
| Javadoc fails due to comments/tags | DocLint detected invalid HTML or tags | Fix comments and use tags with proper semantics |
| HTML pages show unlinked types | External Javadoc for dependency has not been declared via a link | Add `<link>` or `<linkoffline>` for the respective library |
| Javadoc includes unwanted internal APIs | `access` is too permissive or package selection includes internal packages | Restrict `access`, exclude internal packages, or use a specific package set |

When debugging, inspect in order: `sourcepath` and package selection; `classpath`; source encoding; HTML encoding; and finally external links and DocLint. This helps pinpoint the exact configuration layer causing the issue.

## 13. Buildfile Organization Rules

- Use `sourcepath` for Java source root directories and `packagenames`/`packageset` to choose API scope.
- Use `classpath` for compiled classes and libraries referenced by the source; do not use `classpath` in place of `sourcepath`.
- Reuse the same dependency path between `javac` and `javadoc` to avoid discrepancies in type resolution.
- Set `encoding`, `docencoding`, and `charset` explicitly, typically UTF-8 for modern projects.
- Link to Javadoc matching the exact JDK and dependency versions.
- Use `linkoffline` with local package lists when builds must remain network-independent.
- Keep API documentation in a dedicated output directory such as `build/docs/api`.
- Use `access` and package selection to avoid exposing internal APIs.
- Enable DocLint and `failonerror` per the project's CI policy.
- Write comments with appropriate descriptions, `@param`, `@return`, `@throws`, and `@since` tags.

## 14. Self-Check Exercises

**Exercise 1.** How do `sourcepath` and `classpath` differ?

**Answer:** `sourcepath` tells Javadoc where to find `.java` sources; `classpath` tells it where to find classes and JARs referenced by those sources.

**Exercise 2.** Which attributes should be configured to read Vietnamese comments in UTF-8 sources and produce UTF-8 HTML?

**Answer:** Use `encoding="UTF-8"`, `docencoding="UTF-8"`, and `charset="UTF-8"`.

**Exercise 3.** How do `link` and `linkoffline` differ?

**Answer:** `link` retrieves the package list from documentation at the URL; `linkoffline` takes the target URL and the local path to an already available package list / element list.

**Exercise 4.** If source code imports `org.apache.commons.lang3.StringUtils`, what must be done for Javadoc to resolve the type?

**Answer:** Include the corresponding Commons Lang JAR on the `javadoc` task's classpath.

**Exercise 5.** Why might Javadoc generate HTML successfully while hyperlinks to the Java API fail to work?

**Answer:** The link URL may have the wrong version, the package list may not match, or the target documentation may no longer be hosted at that URL. Check the URL and package list metadata.

## Conclusion

The `javadoc` task in Apache Ant generates API documentation from Java sources. `sourcepath` and package selection determine which sources are processed; `classpath` resolves classes and dependencies; `encoding`, `docencoding`, and `charset` preserve Vietnamese (and non-ASCII) content accurately; and `link` and `linkoffline` build links to external Javadocs. By sharing dependency paths with the compile step, pinning reference documentation versions, and configuring encoding explicitly, API documentation can be generated consistently on developer machines and in CI.
