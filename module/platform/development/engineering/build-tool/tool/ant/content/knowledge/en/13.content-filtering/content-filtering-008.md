# Transforming and Validating XML with xslt, xmlvalidate, and XMLCatalog

Apache Ant can integrate XML processing into the build workflow through three complementary components:

- The `<xmlvalidate>` task checks whether XML documents are well-formed and valid according to configured rules.
- The `<xslt>` task applies an XSLT stylesheet to transform XML into HTML, another XML format, text, or another suitable output format.
- The `<xmlcatalog>` data type maps XML identifiers such as PUBLIC ID, SYSTEM ID, or URIs to local resources, helping parsers locate DTDs and entities without depending on external servers.

A typical pipeline validates XML first, then transforms it:

~~~text
Input XML + DTD/XSD + XML Catalog
                |
                v
           xmlvalidate
                |
        Valid?  |  Invalid
           |    +------> Stop build
           v
             xslt
                |
                v
        HTML / XML / other output
                |
                v
        Include in release artifact
~~~

Separating these steps into distinct targets lets the build fail early on invalid XML, reuse catalogs and stylesheets, and clarify the inputs and outputs of each stage.

## 1. Role of Each Component

| Component | Function | When to Use |
|---|---|---|
| `<xmlvalidate>` | Parses and validates XML using a configured parser | Check XML well-formedness, DTD, or schema validation before processing |
| `<xslt>` | Transforms XML according to an XSLT stylesheet | Generate HTML, documentation, intermediate XML, or release content |
| `<xmlcatalog>` | Maps PUBLIC/SYSTEM IDs or XML identifiers to resources | Use local DTDs/entities/schemas and control XML resource resolution |

XML Catalog neither validates documents nor transforms XML on its own. It supplies resources to parsers or tasks that use them. `xmlvalidate` performs validation; `xslt` performs transformation.

## 2. Validating XML with `<xmlvalidate>`

Before being processed, an XML document must at least be well-formed: having a single root element, matching opening/closing tags, quoted attributes, and adherence to XML syntax rules.

If the document declares a DTD or is configured with a schema, the parser can also check validity against those rules. Well-formed and valid are two distinct concepts:

- **Well-formed:** the document conforms to XML syntax.
- **Valid:** the document also conforms to the applied DTD or schema.

Example XML:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE product SYSTEM "product.dtd">
<product>
    <id>P-100</id>
    <name>Keyboard</name>
    <price currency="USD">49.90</price>
</product>
~~~

A simple target validating a single file:

~~~xml
<target name="validate-product">
    <xmlvalidate file="src/xml/product.xml"
                 failonerror="true"
                 warn="true"/>
</target>
~~~

Common attributes:

- `file`: specifies a single XML file to validate.
- `failonerror`: if set to `true`, validation errors cause the task to fail and can stop the build.
- `warn`: instructs the parser/task to report warnings if any occur.
- `lenient`: adjusts how the task handles certain errors in lenient mode; should not be enabled to mask XML errors in a release pipeline.
- `classname` and `classpath`/`classpathref`: allow selecting a parser implementation and supplying parser libraries when needed.

When checking multiple files, FileSet can be used to select input XML files:

~~~xml
<target name="validate-all-xml">
    <xmlvalidate failonerror="true" warn="true">
        <fileset dir="src/xml">
            <include name="**/*.xml"/>
            <exclude name="**/draft/**"/>
        </fileset>
    </xmlvalidate>
</target>
~~~

The pattern `**/*.xml` selects XML files at any directory depth under `src/xml`; the `draft` directory is excluded. Make sure the FileSet selects only files that the parser can validate under the same rule set. If some files use different DTDs or schemas, split them into multiple targets or FileSet groups with separate parser/catalog configurations.

### 2.1. Validating XML Against a DTD

A document can declare a DTD using a SYSTEM ID or PUBLIC ID. Example:

~~~xml
<?xml version="1.0"?>
<!DOCTYPE product SYSTEM "product.dtd">
<product>
    <id>P-100</id>
    <name>Keyboard</name>
</product>
~~~

If `product.dtd` resides in the repository, it can be supplied to the parser via a relative path or mapped through XMLCatalog. Catalog usage is covered in a later section; its advantage is that multiple XML files can reference the same DTD via a stable identifier.

### 2.2. Validating XML Schema (XSD)

DTD suits many older XML documents and basic structures. With XSD, the schema is usually referenced via the `xsi:schemaLocation` or `xsi:noNamespaceSchemaLocation` attribute:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<product xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:noNamespaceSchemaLocation="product.xsd">
    <id>P-100</id>
    <name>Keyboard</name>
    <price>49.90</price>
</product>
~~~

XSD validation depends on the parser and the features/properties it supports. With the Xerces parser, validation and XML Schema validation can be configured via SAX attributes:

~~~xml
<target name="validate-xsd">
    <xmlvalidate file="src/xml/product.xml"
                 failonerror="true"
                 warn="true">
        <attribute name="http://xml.org/sax/features/validation"
                   value="true"/>
        <attribute name="http://apache.org/xml/features/validation/schema"
                   value="true"/>
    </xmlvalidate>
</target>
~~~

The feature URIs above are specific to the widely used Xerces parser; other parsers may not support them or may use different mechanisms. If the parser does not recognize a feature, the task may report a configuration error. Choose a parser that supports XSD, specify the parser version clearly in the build environment, and verify validation results on CI. XMLCatalog can help parsers resolve external resources by supported identifiers, but the catalog itself does not enable schema validation.

## 3. Transforming XML with `<xslt>`

The `<xslt>` task uses an XSLT stylesheet to transform an input XML document into another output format. XSLT is commonly used to produce HTML, documentation, reports, normalized XML, or intermediate files for packaging steps.

A simple XSLT stylesheet:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xsl:stylesheet version="1.0"
    xmlns:xsl="http://www.w3.org/1999/XSL/Transform">

    <xsl:output method="html" encoding="UTF-8" indent="yes"/>

    <xsl:template match="/">
        <html>
            <head><title>Product</title></head>
            <body>
                <h1><xsl:value-of select="product/name"/></h1>
                <p>ID: <xsl:value-of select="product/id"/></p>
                <p>Price: <xsl:value-of select="product/price"/></p>
            </body>
        </html>
    </xsl:template>

</xsl:stylesheet>
~~~

Suppose the file is saved at `src/xsl/product-to-html.xsl`. An Ant task can transform a single XML file:

~~~xml
<target name="transform-product">
    <mkdir dir="build/html"/>
    <xslt in="src/xml/product.xml"
          out="build/html/product.html"
          style="src/xsl/product-to-html.xsl"/>
</target>
~~~

- `in`: input XML file in single-file mode.
- `out`: output file.
- `style`: XSLT stylesheet to apply.

Ant invokes the XSLT processor through the appropriate Java XML APIs. The concrete processor depends on the JAXP provider/processor and the build's classpath configuration. Consequently, the same stylesheet may behave differently with respect to features if local and CI environments use different processors or versions.

### 3.1. Transforming Multiple Files Across a Directory Tree

When multiple XML files share a single stylesheet, directory mode can be used:

~~~xml
<target name="transform-all">
    <xslt basedir="src/xml"
          destdir="build/html"
          includes="**/*.xml"
          excludes="**/draft/**"
          style="src/xsl/document-to-html.xsl"
          extension=".html"/>
</target>
~~~

In this mode:

- `basedir` is the directory containing source XML files.
- `destdir` is the directory receiving outputs.
- `includes` and `excludes` select the set of XML files to transform.
- `style` specifies the shared stylesheet.
- `extension` specifies the output file extension.

Ant preserves the relative directory structure when generating outputs. For example, `src/xml/api/guide.xml` can be transformed into `build/html/api/guide.html`. This is helpful when documentation spans multiple groups or folder packages.

When using `basedir` and `destdir`, be clear about the base directory and where the stylesheet is resolved from. To keep the build portable, declare `location` properties for source, output, and stylesheet paths, then reference those properties in targets.

~~~xml
<property name="xml.src.dir" location="src/xml"/>
<property name="html.dir" location="build/html"/>
<property name="xsl.file" location="src/xsl/document-to-html.xsl"/>

<target name="transform-docs">
    <mkdir dir="${html.dir}"/>
    <xslt basedir="${xml.src.dir}"
          destdir="${html.dir}"
          style="${xsl.file}"
          includes="**/*.xml"
          extension=".html"/>
</target>
~~~

### 3.2. Passing Parameters to a Stylesheet

A stylesheet can declare parameters using `<xsl:param>`. Ant passes values via the nested `<param>` element:

In the stylesheet:

~~~xml
<xsl:param name="siteTitle" select="'Documentation'"/>
~~~

In the build file:

~~~xml
<xslt in="src/xml/index.xml"
      out="build/html/index.html"
      style="src/xsl/document-to-html.xsl">
    <param name="siteTitle" expression="Product Documentation"/>
</xslt>
~~~

`name` must match the parameter name in the stylesheet. `expression` is the value Ant passes to the XSLT parameter; it is not a shell expression. Ant properties can be used to supply the value:

~~~xml
<property name="site.title" value="Product Documentation"/>

<xslt in="src/xml/index.xml"
      out="build/html/index.html"
      style="src/xsl/document-to-html.xsl">
    <param name="siteTitle" expression="${site.title}"/>
</xslt>
~~~

As a result, the same stylesheet can be reused across multiple environments or documentation versions without editing the XSLT content.

### 3.3. Configuring Output Properties

Transformer output properties can be passed using nested `<outputproperty>`:

~~~xml
<xslt in="src/xml/index.xml"
      out="build/html/index.html"
      style="src/xsl/document-to-html.xsl">
    <outputproperty name="indent" value="yes"/>
    <outputproperty name="encoding" value="UTF-8"/>
</xslt>
~~~

Output properties must be supported by the processor. Some settings can also be declared directly via `<xsl:output>` in the stylesheet. For consistent results across environments, designate one place as the primary configuration source and verify the actual output.

## 4. What Is XMLCatalog?

XMLCatalog is an Ant data type used to map XML resource identifiers to another location, typically a local file. It is especially useful when XML uses a DTD or external entities identified by PUBLIC ID or SYSTEM ID.

If XML references a DTD by URL, the parser may attempt network access on every validation or transformation. That makes the build dependent on Internet connectivity, external servers, and service availability. XMLCatalog allows mapping that identifier to a file stored in the repository or a managed dependency directory.

Example catalog declaration:

~~~xml
<xmlcatalog id="project.catalog">
    <dtd publicId="-//ACME//DTD PRODUCT 1.0//EN"
         location="schema/product.dtd"/>
    <entity publicId="urn:acme:common-entities"
            location="schema/common.ent"/>
</xmlcatalog>
~~~

Where:

- `id` assigns a reference name to the catalog for reuse by other tasks.
- `<dtd>` maps a DTD's public identifier to a local file.
- `<entity>` maps an external entity to a local file.
- `location` is the path or resource location used during resolution.

The XML can declare the corresponding PUBLIC ID:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE product PUBLIC "-//ACME//DTD PRODUCT 1.0//EN"
                        "https://schemas.example.invalid/product.dtd">
<product>
    <id>P-100</id>
    <name>Keyboard</name>
</product>
~~~

When the parser requests the DTD, the catalog can map PUBLIC ID `-//ACME//DTD PRODUCT 1.0//EN` to `schema/product.dtd`. The build does not need to download the DTD from the URL inside the document.

### 4.1. Using a Catalog in `<xmlvalidate>`

A catalog can be nested inside the validation task:

~~~xml
<xmlcatalog id="project.catalog">
    <dtd publicId="-//ACME//DTD PRODUCT 1.0//EN"
         location="schema/product.dtd"/>
</xmlcatalog>

<target name="validate-xml">
    <xmlvalidate failonerror="true" warn="true">
        <fileset dir="src/xml">
            <include name="**/*.xml"/>
        </fileset>
        <xmlcatalog refid="project.catalog"/>
    </xmlvalidate>
</target>
~~~

The `<xmlvalidate>` task uses the catalog whenever the parser needs to resolve a DTD or entity. If no matching mapping exists, the parser may try handling the SYSTEM ID normally, depending on the parser and security configuration.

### 4.2. Using a Catalog in `<xslt>`

The XSLT task can also accept an XMLCatalog to resolve external XML resources while reading input or processing stylesheets:

~~~xml
<target name="transform-xml">
    <xslt in="src/xml/product.xml"
          out="build/html/product.html"
          style="src/xsl/product-to-html.xsl">
        <xmlcatalog refid="project.catalog"/>
    </xslt>
</target>
~~~

If the stylesheet or XML uses DTDs or entities, the catalog helps the processor locate resources using the provided mappings. Which URIs are handled by the resolver depends on the parser/transformer and how resources are referenced; inspect logs if a stylesheet import/include or an external resource fails to resolve as expected.

### 4.3. Catalogs Can Be Shared Across Multiple Tasks

Declaring a catalog at the project level with `id` lets validate and transform share a single mapping source:

~~~xml
<xmlcatalog id="project.catalog">
    <dtd publicId="-//ACME//DTD PRODUCT 1.0//EN"
         location="schema/product.dtd"/>
    <entity publicId="urn:acme:common-entities"
            location="schema/common.ent"/>
</xmlcatalog>

<target name="validate-xml">
    <xmlvalidate file="src/xml/product.xml" failonerror="true">
        <xmlcatalog refid="project.catalog"/>
    </xmlvalidate>
</target>

<target name="transform-xml" depends="validate-xml">
    <xslt in="src/xml/product.xml"
          out="build/html/product.html"
          style="src/xsl/product-to-html.xsl">
        <xmlcatalog refid="project.catalog"/>
    </xslt>
</target>
~~~

The same `project.catalog` reference is used in two places. When adding a new DTD or entity, only the shared catalog needs updating instead of repeating mappings in each task.

## 5. Combining Validate and Transform in One Pipeline

A build file can organize properties, catalogs, and targets by responsibility:

~~~xml
<project name="xml-pipeline" default="build-docs">

    <property name="xml.src.dir" location="src/xml"/>
    <property name="xsl.file" location="src/xsl/document-to-html.xsl"/>
    <property name="html.dir" location="build/html"/>

    <xmlcatalog id="project.catalog">
        <dtd publicId="-//ACME//DTD PRODUCT 1.0//EN"
             location="schema/product.dtd"/>
    </xmlcatalog>

    <target name="validate-xml">
        <xmlvalidate failonerror="true" warn="true">
            <fileset dir="${xml.src.dir}">
                <include name="**/*.xml"/>
                <exclude name="**/draft/**"/>
            </fileset>
            <xmlcatalog refid="project.catalog"/>
        </xmlvalidate>
    </target>

    <target name="transform-xml" depends="validate-xml">
        <mkdir dir="${html.dir}"/>
        <xslt basedir="${xml.src.dir}"
              destdir="${html.dir}"
              style="${xsl.file}"
              includes="**/*.xml"
              excludes="**/draft/**"
              extension=".html">
            <xmlcatalog refid="project.catalog"/>
            <param name="siteTitle" expression="Product Documentation"/>
        </xslt>
    </target>

    <target name="build-docs" depends="transform-xml"/>

</project>
~~~

When invoking `ant build-docs`, Ant runs `validate-xml` first and then `transform-xml`. If validation fails with `failonerror="true"`, the validation target fails and the pipeline does not proceed to transformation.

Both targets use the same include/exclude patterns to avoid validating one set of files while transforming another. If you need to transform files that do not require validation or validate under different schemas, define separate file sets and targets rather than unintentionally sharing a mismatched pattern.

## 6. Controlling the XSLT Processor and XML Parser

Ant invokes parsers and transformers through Java libraries. Results can depend on which provider is found on the classpath, the JDK version, and additional XML libraries.

Several points to note:

- `<xmlvalidate>` can use the JVM's default parser or a parser configured via `classname` and classpath.
- `<xslt>` uses JAXP to locate a transformer; the concrete processor depends on providers and task configuration.
- Some newer XSLT features are not supported by older processors.
- Parsers can differ in support for DTD, XSD, external entities, and security features.
- Local machines and CI should use the same JDK, parser, and XSLT provider versions when identical outputs are required.

When a project requires a specific processor, declare that library in the build environment and configure the task according to the manual for your Ant version. Avoid relying implicitly on whatever libraries happen to ship in the JDK or on a personal machine.

## 7. Common Errors and Troubleshooting

| Symptom | Possible Cause | How to Check or Resolve |
|---|---|---|
| XML is not well-formed | Missing root element, mismatched tags, unescaped special characters | Read the line/column reported by the parser; fix XML syntax |
| XML invalid against DTD | Missing required element/attribute or wrong order | Check the DTD and XML content |
| DTD not found | SYSTEM/PUBLIC ID not mapped or incorrect path | Check XMLCatalog and `location` |
| Build tries to access Internet for DTD | Catalog lacks a matching mapping or resolver is not attached to the task | Add a catalog entry with the exact identifier; inspect parser logs |
| XSD is not validated | Parser schema validation is not enabled or feature is unsupported | Configure an XSD-capable parser and check the provider |
| `xslt` cannot find stylesheet | Wrong `style` path or working/base directory | Print path properties and verify the file exists |
| Output is not generated | Wrong `destdir`, write permissions, or transformer error | Create the destination directory, check permissions, and inspect logs |
| XSLT parameter has no effect | `<param>` name does not match `<xsl:param>` | Check spelling and passed value type |
| Passes locally but fails on CI | Different JDK, parser, or XSLT provider | Log environment versions and pin dependencies |
| Stylesheet import/include fails to resolve | URI in stylesheet mismatches base URI or resolver | Check URIs and resolution support of the processor/catalog |

## 8. Security Considerations When Processing XML

XML can reference external entities or DTDs. A parser configured to allow fetching external resources may access local files or network services unexpectedly during a build. In pipelines processing XML from untrusted sources, configure the parser to restrict external entities and external DTDs according to security policy.

XMLCatalog redirects known identifiers to local resources, but it does not automatically make all XML safe. Nor does it replace XXE (XML External Entity) parser hardening, input source validation, or stylesheet inspection. Permit only required DTDs/entities; do not widen external resource access without clear justification.

For internal documents, keeping DTDs/XSDs and stylesheets in the repository or managed dependencies makes builds more reliable. If input documents come from users or external systems, restrict the kinds of resources the parser is permitted to resolve and validate input content before entering the pipeline.

## 9. Directory Organization for an XML Project

A simple structure can look like this:

~~~text
project/
├── build.xml
├── src/
│   └── xml/
│       ├── product.xml
│       └── catalog.xml
├── schema/
│   ├── product.dtd
│   └── common.ent
├── xsl/
│   └── product-to-html.xsl
└── build/
    └── html/
~~~

- `src/xml`: input XML documents.
- `schema`: local DTDs, XSDs, or entities.
- `xsl`: XSLT stylesheets.
- `build/html`: transformation outputs, typically reproducible artifacts that can be deleted on clean.

Paths should be declared with `location` properties to make base directory changes easier and avoid repeating literals across targets. Do not write transformation outputs into the source directory, as subsequent runs could accidentally process outputs as inputs.

## 10. Debugging Workflow

When validation or transformation fails, isolate diagnostics layer by layer:

1. Confirm input XML files exist and the FileSet selects the right files.
2. Run the `validate-xml` target on its own to catch syntax, DTD, or schema errors.
3. Verify PUBLIC ID/SYSTEM ID values in XML and their corresponding catalog mappings.
4. Confirm the parser supports DTD/XSD and the configured features.
5. Run the `transform-xml` target on its own with one simple XML file and stylesheet.
6. Check XSLT parameters, output properties, import/include URIs, and destination directories.
7. Compare JDK, parser, and XSLT provider versions between local and CI environments.

Verbose logging can be enabled when running Ant:

~~~bash
ant -verbose validate-xml
ant -debug transform-xml
~~~

Detailed logs reveal which tasks ran, which files were selected, and where parser/transformer errors occurred. For large XML sets, test on a single representative file before running across the full directory tree.

## Conclusion

`<xmlvalidate>` checks XML prior to processing; `<xslt>` transforms XML with stylesheets; `<xmlcatalog>` provides identifier mappings to DTDs, entities, or appropriate XML resources. Combining them in a `validate -> transform` pipeline stops the build when input data is invalid, reuses schemas and catalogs, and yields consistent outputs. Manage parsers and XSLT providers explicitly, use local catalogs to eliminate network dependencies, and configure XML security appropriately for the trust level of your input data.