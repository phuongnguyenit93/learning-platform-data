# Transforming XML Reports with XSLT and Managing Stylesheet Resources

In many Java projects, test results, business data, or build reports are exported as XML. XML is convenient for exchanging data between tools, yet human readers typically need a different presentation format such as HTML, plain text, or a restructured XML document. XSLT (*Extensible Stylesheet Language Transformations*) defines rules for transforming an XML document into a desired output.

Apache Ant provides the `<xslt>` task to apply a stylesheet to a single XML file or a group of files. This task brings report generation into the buildfile: Ant selects source XML files, loads the stylesheet, passes parameters, invokes the XSLT processor, and writes results to the destination directory.

For a reliable configuration, three groups of resources must be managed clearly: input XML files, the main stylesheet along with included/imported stylesheets, and any libraries or resources required by the XSLT processor to execute.

## 1. XSLT and the Role of Stylesheets

XSLT is a language that describes how to transform an XML tree into another output. An XSLT stylesheet is typically an XML file with a root element `xsl:stylesheet` or `xsl:transform`, using the namespace `http://www.w3.org/1999/XSL/Transform`.

Example of a simple XML report:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<report>
    <title>Build summary</title>
    <result status="passed">Unit tests</result>
    <result status="failed">Integration tests</result>
</report>
```

A stylesheet can transform that document into HTML:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xsl:stylesheet
    version="1.0"
    xmlns:xsl="http://www.w3.org/1999/XSL/Transform">

    <xsl:output method="html" encoding="UTF-8" indent="yes" />

    <xsl:template match="/report">
        <html>
            <head>
                <title><xsl:value-of select="title" /></title>
            </head>
            <body>
                <h1><xsl:value-of select="title" /></h1>
                <ul>
                    <xsl:for-each select="result">
                        <li>
                            <strong><xsl:value-of select="@status" /></strong>
                            <xsl:text> - </xsl:text>
                            <xsl:value-of select="." />
                        </li>
                    </xsl:for-each>
                </ul>
            </body>
        </html>
    </xsl:template>

</xsl:stylesheet>
```

In the stylesheet:

- `xsl:output` specifies the output method and encoding.
- `xsl:template match="/report"` selects the root `<report>` element as the processing context.
- `xsl:value-of` retrieves the value of a node or XPath expression.
- `xsl:for-each` iterates over `<result>` elements.
- HTML elements are emitted as the output.

The stylesheet is an input resource to the XSLT processor, much like the source XML. Ant does not infer how to lay out a report on its own; the `<xslt>` task simply coordinates loading the XML, loading the stylesheet, and writing the output.

## 2. Running a Single Transformation with xslt

When transforming a single file, use the `in`, `out`, and `style` attributes:

```xml
<target name="report-html">
    <mkdir dir="build/reports" />

    <xslt
        in="build/results/report.xml"
        out="build/reports/report.html"
        style="src/xsl/report-to-html.xsl" />
</target>
```

Attribute meanings:

| Attribute | Role |
|---|---|
| `in` | Input XML file to transform |
| `out` | Output file path |
| `style` | XSLT stylesheet used for the transformation |

`style` can be an absolute path or a relative path resolved according to how Ant resolves project resources. In buildfiles, using paths relative to the project directory generally makes configuration more portable between developer machines and CI.

`in` and `out` suit a single specific document. When processing multiple XML files with the same stylesheet, use `basedir` and `destdir` to specify an input set.

## 3. Batch Transformation with basedir and destdir

The `<xslt>` task can scan a source directory and produce one output file per selected XML document:

```xml
<target name="all-reports">
    <xslt
        basedir="build/results"
        destdir="build/html-reports"
        style="src/xsl/report-to-html.xsl"
        includes="**/*.xml"
        excludes="**/raw/**"
        extension=".html" />
</target>
```

In this example:

- `basedir` is the root holding the source XML documents.
- `destdir` is the root holding the transformed documents.
- `style` is the stylesheet applied to each selected document.
- `includes` restricts inputs to XML files at any directory depth.
- `excludes` skips files under any `raw` branch.
- `extension` specifies the extension of output files.

Ant preserves the relative directory structure from `basedir` inside `destdir`. Example:

```text
build/results/
├── summary.xml
└── modules/
    ├── core.xml
    └── web.xml
```

With the `.html` extension, the corresponding output is:

```text
build/html-reports/
├── summary.html
└── modules/
    ├── core.html
    └── web.html
```

As a result, reports from multiple modules can be transformed using the same rules while retaining their hierarchical layout.

## 4. Selecting Input XMLs with include and exclude

When a source directory contains multiple types of XML files, restrict transformation precisely to the intended documents. Nested elements can be used instead of list attributes:

```xml
<xslt
    basedir="reports"
    destdir="build/site"
    style="src/xsl/report.xsl"
    extension=".html">

    <include name="**/summary.xml" />
    <include name="**/test-results.xml" />
    <exclude name="**/archive/**" />
</xslt>
```

The `*` pattern matches characters within a single path segment; `**` can span multiple directory levels. Patterns are evaluated relative to `basedir`.

Avoid scanning every XML file if the directory also holds configuration XMLs, metadata, or documents that do not match the stylesheet's expected input schema. A stylesheet may assume specific elements and attributes; feeding the wrong type of XML can produce empty output or trigger XPath errors.

If the input list is maintained in a separate file, you can use file-based include/exclude mechanisms supported by the task/`MatchingTask` in your Ant version. For small configurations, declaring patterns directly in the buildfile is usually easier to follow.

## 5. Passing Parameters into a Stylesheet

A single stylesheet can serve multiple environments or report variants. Instead of duplicating stylesheets, pass parameters from Ant using `<param>` elements.

Example stylesheet accepting `reportTitle` and `environment` parameters:

```xml
<xsl:stylesheet
    version="1.0"
    xmlns:xsl="http://www.w3.org/1999/XSL/Transform">

    <xsl:param name="reportTitle" select="'Build report'" />
    <xsl:param name="environment" select="'local'" />

    <xsl:template match="/report">
        <html>
            <head>
                <title><xsl:value-of select="$reportTitle" /></title>
            </head>
            <body>
                <h1><xsl:value-of select="$reportTitle" /></h1>
                <p>Environment: <xsl:value-of select="$environment" /></p>
                <p>Result: <xsl:value-of select="summary" /></p>
            </body>
        </html>
    </xsl:template>
</xsl:stylesheet>
```

The buildfile passes values:

```xml
<xslt
    in="build/results/report.xml"
    out="build/reports/report.html"
    style="src/xsl/report.xsl">

    <param name="reportTitle" expression="Nightly build" />
    <param name="environment" expression="staging" />
</xslt>
```

The `name` attribute must match the `xsl:param` name in the stylesheet. `expression` is the value Ant passes to the XSLT parameter; if the stylesheet expects a typed XPath expression, check the type conversion rules of your XSLT processor.

Values can be drawn from Ant properties:

```xml
<property name="report.environment" value="development" />

<xslt
    in="build/results/report.xml"
    out="build/reports/report.html"
    style="src/xsl/report.xsl">
    <param name="environment" expression="${report.environment}" />
</xslt>
```

Using properties, the same target can be invoked with different values from the command line:

```shell
ant -Dreport.environment=production report-html
```

## 6. Splitting Stylesheets into Reusable Resources

When reports have multiple presentation sections, the main stylesheet can become long and hard to maintain. XSLT supports `xsl:include` and `xsl:import` to split rules across multiple stylesheets.

Example resource layout:

```text
src/xsl/
├── report.xsl
├── common/
│   ├── layout.xsl
│   └── formatters.xsl
└── reports/
    ├── tests.xsl
    └── coverage.xsl
```

The main stylesheet can include shared templates:

```xml
<xsl:stylesheet
    version="1.0"
    xmlns:xsl="http://www.w3.org/1999/XSL/Transform">

    <xsl:include href="common/layout.xsl" />
    <xsl:include href="common/formatters.xsl" />
    <xsl:include href="reports/tests.xsl" />

    <xsl:template match="/report">
        <html>
            <body>
                <xsl:call-template name="page-header" />
                <xsl:apply-templates select="tests" />
            </body>
        </html>
    </xsl:template>
</xsl:stylesheet>
```

`xsl:include` brings declarations and templates from the referenced stylesheet into the main stylesheet. `xsl:import` also loads another stylesheet, but with different template precedence rules, allowing the current stylesheet to override imported rules. Choose `include` to split modules at the same precedence level; choose `import` when specializing a base stylesheet.

Relative `href` values are typically resolved against the URI of the stylesheet containing the declaration. Therefore, keep child stylesheets in a stable directory layout and do not move the main stylesheet alone without updating `href` paths.

## 7. Managing Stylesheet Paths and Lifecycle

Ant's `style` attribute identifies the main stylesheet. Stylesheets loaded via `include` or `import` are its dependent resources. When organizing directories, treat the entire stylesheet tree as a single unit:

```text
src/xsl/
├── report.xsl                 # main stylesheet
├── common/
│   ├── layout.xsl             # include
│   └── dates.xsl              # include
└── themes/
    ├── light.xsl              # import or include by design
    └── dark.xsl
```

Management guidelines:

- Keep the main stylesheet and child files in the same project repository.
- Use stable relative paths in `href`.
- Name stylesheets by responsibility, such as layout, formatting, test report, or coverage report.
- Never allow build outputs to overwrite the directory holding source stylesheets.
- Whenever an included/imported file changes, make sure the XSLT step reruns so outputs reflect the change.

Ant uses modification-timestamp checks to avoid re-transforming every file if outputs are already newer than inputs. Setting `force="true"` forces transformations to rerun even when outputs appear up to date. This is helpful when stylesheets or dependent resources change while source XML timestamps remain unchanged, or when you explicitly want to regenerate reports.

Example:

```xml
<xslt
    basedir="build/results"
    destdir="build/reports"
    style="src/xsl/report.xsl"
    extension=".html"
    force="true" />
```

When running batch transformations where the stylesheet might be modified during the same Ant run, the `reloadstylesheet` attribute instructs the task to reload the stylesheet for each transformation instead of reusing a compiled/cached stylesheet. This is rarely needed in normal builds; only enable it when the workflow actually modifies the stylesheet while processing multiple documents.

## 8. Distinguishing Stylesheets from the XSLT Processor Classpath

`style` points to the XSLT document to apply. The task's `classpath` supplies the Java classes of the XSLT processor or supporting components that Ant must load. These two concepts are distinct.

Ant uses the JAXP/TraX mechanism to interact with the XSLT processor. Implementations can be chosen via processor configuration or `TransformerFactory`, depending on your Ant version and installed processor.

Example declaring a dedicated classpath for the processor:

```xml
<path id="xslt.processor.classpath">
    <pathelement location="lib/xslt/processor.jar" />
    <pathelement location="lib/xslt/support.jar" />
</path>

<xslt
    in="build/results/report.xml"
    out="build/reports/report.html"
    style="src/xsl/report.xsl"
    classpathref="xslt.processor.classpath" />
```

If using a processor not bundled with the Ant runtime, you must supply the exact JAR and its dependencies. An XSLT 2.0 or 3.0 stylesheet also requires a processor supporting that version; you cannot assume every JAXP implementation supports the same feature set.

When you need to specify a particular `TransformerFactory` class, check the `factory` attribute and processor selection mechanism in the documentation for your Ant version. This configuration depends on the processor and classloader; test with a small stylesheet before applying it across all reports.

## 9. Choosing a Processor and XSLT Compatibility

The XSLT processor compiles the stylesheet and transforms XML. Language capabilities depend on the implementation:

| Component | Role |
|---|---|
| JAXP/TraX | Java API for creating transformers and running transformations |
| TransformerFactory | Factory providing a transformer implementation |
| Xalan or compatible implementation | Processes stylesheets within the XSLT scope supported by its version |
| Saxon | Popular processor when newer XSLT features are needed; feature scope depends on version/edition |

Ant can be configured to use a built-in processor or one supplied on the classpath. The `processor` and `factory` attributes on `<xslt>` operate according to the mechanics of your Ant version; valid processor names and loading conventions must match the actual library.

Before using features such as sequences, functions, or newer XPath/XSLT constructs, determine the XSLT version required by the stylesheet and the processor version present in the CI environment. If developer workstations have a newer Saxon while CI uses only the default XSLT 1.0 implementation, the same stylesheet may succeed locally and fail in CI.

## 10. Controlling Output with xsl:output

The output format is normally declared inside the stylesheet using `xsl:output`:

```xml
<xsl:output
    method="html"
    encoding="UTF-8"
    indent="yes" />
```

Common `method` values:

| Method | Purpose |
|---|---|
| `xml` | Produces an XML document |
| `html` | Produces HTML output according to serializer rules |
| `text` | Produces plain text without markup structure |

`encoding` sets the output encoding; `indent` requests indentation from the serializer if supported by the processor. For XML output, you can also declare `doctype-public`, `doctype-system`, or other output attributes as required by the format.

If a task must write different output formats per stylesheet, place the appropriate `xsl:output` in each stylesheet. Do not rely on the `.html` output filename extension to determine content format; the extension is just part of the filename, whereas serialization is controlled by the stylesheet and processor.

## 11. Organizing a Complete Report-Generation Target

A reporting target typically consists of these steps:

1. Run tests or generate input XML.
2. Create the output directory.
3. Select the main stylesheet.
4. Pass required parameters.
5. Run XSLT over the XML set.
6. Package or publish the generated HTML files if required by the workflow.

Example:

```xml
<project name="xml-reporting" default="report">

    <property name="results.dir" value="build/results" />
    <property name="reports.dir" value="build/site/reports" />
    <property name="report.environment" value="local" />

    <target name="prepare-report">
        <mkdir dir="${reports.dir}" />
    </target>

    <target name="report" depends="prepare-report">
        <xslt
            basedir="${results.dir}"
            destdir="${reports.dir}"
            style="src/xsl/report.xsl"
            extension=".html"
            includes="**/*.xml"
            excludes="**/raw/**"
            force="true">

            <param
                name="environment"
                expression="${report.environment}" />
            <param
                name="reportTitle"
                expression="Project build report" />
        </xslt>
    </target>

</project>
```

The environment can be selected when invoking Ant:

```shell
ant -Dreport.environment=ci report
```

This target assumes report XMLs already exist in `${results.dir}` and the stylesheet along with any included/imported files reside in `src/xsl`. If tests must run first, add the XML-producing target to `report`'s `depends`, or create a separate aggregate target to express the proper order.

## 12. Using Catalogs for External DTDs and Entities

An XML document may reference external DTDs or entities. If the processor must resolve those references, Ant supports XML catalogs in tasks integrated with `XMLCatalog`. A catalog maps a public ID or system ID to a known local resource, keeping the build from relying on fetching a remote address on every run.

Example catalog configuration in a buildfile (depending on the task and Ant version, placement of the catalog declaration may vary):

```xml
<xmlcatalog id="report.catalog">
    <dtd
        publicId="-//EXAMPLE//DTD Report 1.0//EN"
        location="src/dtd/report.dtd" />
</xmlcatalog>
```

If `<xslt>` in your Ant version supports nested `xmlcatalog`, you can reference that catalog inside the task. Check the documentation for your Ant version and XML parser because DTD/entity resolution depends on the active parser.

A catalog resolves DTDs and entities for XML documents. It does not replace `xsl:include` or `xsl:import`, which are XSLT mechanisms for loading child stylesheets.

## 13. Common Errors When Transforming with XSLT

| Symptom | Common Cause | Resolution |
|---|---|---|
| Ant cannot find stylesheet | Incorrect `style` path or resource not in the expected location | Check the path relative to the project base directory and the filename |
| Stylesheet fails to load included/imported files | Broken relative `href` or child stylesheets not kept in the same structure | Keep the stylesheet directory tree stable and verify paths relative to the stylesheet containing `href` |
| No reports generated for some XMLs | Include/exclude patterns skip files or wrong destination directory | Check `basedir`, `destdir`, and relative path patterns |
| Output has unexpected name or extension | Misconfigured `extension` or output mapper | Check output naming rules and configured extension |
| Stylesheet fails on a function or XSLT syntax | Active processor does not support the stylesheet's version or features | Select a compatible processor and declare the required classpath |
| XSLT parameters always receive defaults | `<param>` name mismatches `xsl:param` or expression is passed incorrectly | Compare parameter names and inspect how the processor evaluates `expression` |
| Stylesheet changes do not update output | Timestamp check skips newer targets or stylesheet is cached | Use `force` when rerun is needed; consider `reloadstylesheet` for caching cases |
| HTML has wrong encoding | `xsl:output` lacks the desired encoding declaration | Set `encoding="UTF-8"` and ensure inputs are read with the proper encoding |
| Some XMLs produce empty output | XML structure differs from XPath/templates assumed by the stylesheet | Inspect namespaces, element names, and XPath expressions in the stylesheet |
| Build cannot find custom processor | Missing JAR or dependency on Ant/XSLT task classpath | Check classpath, `TransformerFactory`, and processor version |

When debugging, inspect in order: whether input XML has the expected structure, whether Ant selects that file, whether the main stylesheet loads, whether includes/imports resolve, whether the processor supports the required features, and finally the output serialization rules.

## 14. Workflow for Managing Stylesheet Resources

When adopting XSLT in an Ant project, follow this sequence:

1. Identify input and output formats, such as report XML to HTML.
2. Create the main stylesheet and declare `xsl:output` matching the output format.
3. Extract shared templates into child stylesheets with `xsl:include` or `xsl:import` when needed.
4. Keep relative `href` paths stable and manage the entire stylesheet tree in the repository.
5. Use `in`/`out` for single files; use `basedir`/`destdir` and includes/excludes for batch processing.
6. Pass environment-specific data via `<param>` instead of maintaining near-duplicate stylesheets.
7. Choose an XSLT processor compatible with the stylesheet version and supply required JARs via classpath when using an external implementation.
8. Determine when `force` or `reloadstylesheet` is needed so outputs update when XSLT resources change.
9. Test the target on a small XML file first, verify the output, and integrate the transformation step into the main build graph.

The `<xslt>` task connects source XML with stylesheets and an XSLT processor to produce reports or new documents. When the main stylesheet, included/imported files, processor, and parameters are managed as structured build resources, report transformations remain consistent between developer machines and CI environments.
