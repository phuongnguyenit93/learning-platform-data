# Controlling External XML and Using Catalogs When Needed in Apache Ant

## 1. Why Does External XML Affect Build Security?

A project using **Apache Ant** often has many XML files: `build.xml`, test configurations, documentation sources, tool configs, and input data. Several Ant tasks and Java libraries process XML using parsers that support **DOCTYPE, DTDs, external entities, XML Schema, XInclude, or XSLT**. Without explicit limits, a parser may attempt to read a resource outside the main document:

- An Internet URL, making the build depend on network connectivity or an external server's contents.
- An internal address, causing the build to send requests to services an ordinary XML document should not access.
- A file on the CI machine, risking data exposure or reading contents outside the expected scope.
- A silently updated DTD/schema, producing different outputs across two builds from the same commit.
- Nested entity chains consuming excessive CPU and memory, causing denial of service on the parser.

The risk is commonly referred to as **XML External Entity (XXE)**, yet XML security also covers remote schema loading, `xsl:include`/`xsl:import`, the XSLT `document()` function, and parser resource limits. Not every external reference mechanism uses the same resolver.

This lesson explains how to classify XML sources, set appropriate access policies, use an **XML Catalog** to map an approved DTD to a local copy, and verify that CI/CD pipelines do not unexpectedly access the network or read prohibited resources.

**Guiding principle:** XML documents and build configurations must be handled according to **the trust level of the input**. Catalogs control where permitted resources are fetched from; catalogs are **not** a security mechanism replacing disabling dangerous parser features and isolating the build environment.

## 2. Distinguishing Project-Managed XML from Untrusted XML

A single configuration cannot fit every document. Classify inputs before choosing a parser and resource-loading policy.

| XML Type | Example | Recommended Policy |
| --- | --- | --- |
| Team-maintained Ant config | Reviewed `build.xml` in repository | Avoid unnecessary DOCTYPE and external references; run build scripts only from trusted sources. |
| Documentation XML needing fixed DTD | DocBook or internal docs declaring a DTD | Allow only the approved DTD version via a local catalog; block unexpected external access. |
| Input XML from users, PRs, or partners | Imported config files, externally submitted XML data | **Disallow DOCTYPE/external entities** by default; parse with safe settings and resource limits. |
| XML requiring XSD validation | `schemaLocation` pointing to XSD | Pin schemas and `include/import`s; set external access limits on the schema validator. |
| XSLT or XML for transformation | `style.xsl`, `input.xml` | Control XML source, stylesheet, `document()`, `xsl:import`, and extension functions. |

**Common pitfall:** if `build.xml` can be edited by an untrusted party, they can add `<exec>`, `<delete>`, or other tasks. An XML Catalog does not make an untrusted build script safe. Repository write permissions, reviews, and runner isolation are required; XML parser policies address only part of the attack surface.

### Example of an External XML Reference

The following document instructs a parser to look up a DTD at a URL:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE manual PUBLIC
    "-//EXAMPLE//DTD Manual 1.0//EN"
    "https://schemas.example.invalid/manual.dtd">
<manual>
    <title>Build Guide</title>
    <paragraph>Do not rely on the network during verification.</paragraph>
</manual>
```

In this example, `schemas.example.invalid` is an illustrative address; no real server contact is intended. When asked to validate, a parser may try fetching the DTD from that URL if no proper resolver/catalog or blocking control is present. That is an unidentified source for CI.

Another document pattern can declare an external entity:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE note [
    <!ENTITY external SYSTEM "file:///path/to/local-resource.txt">
]>
<note>&external;</note>
```

A parser permitting external general entities may try reading the content at that path. If the input is untrusted, a safe policy must **reject DOCTYPE/external entity declarations** rather than trying to guess a URL blocklist.

## 3. What Problem Does XML Catalog Solve?

An **XML Catalog** maps **external resource identifiers** to controlled locations, typically files stored inside the repository or a pinned dependency set. Instead of fetching a DTD over the Internet, a catalog-configured parser locates the local DTD copy.

Example:

```text
XML: manual.xml
  |
  +-- PUBLIC "-//EXAMPLE//DTD Manual 1.0//EN"
  |          SYSTEM "https://schemas.example.invalid/manual.dtd"
  |
  v
XML resolver + local catalog
  |
  +-- PUBLIC ID matches catalog entry?
             |
             +-- Yes --> schemas/manual.dtd (approved version)
             |
             +-- No  --> must apply rejection policy
                         or controlled error handling
```

In Apache Ant, the **`<xmlcatalog>`** data type can be declared to assist entity/DTD resolution in compatible XML tasks. Some tasks, such as `<xmlvalidate>`, accept a nested catalog. Other tasks and XML processors inside programs launched by Ant might **not use this catalog**; check each task's actual support.

### A Catalog Does Not Mean “Internet Is Blocked”

A catalog only contains mappings for known identifiers. When no matching entry exists, an ordinary resolver may fall back to the parser's default mechanism, causing network or filesystem access. Therefore:

- Do not treat declaring `<xmlcatalog>` as proof that all external entities are disabled.
- Do not use a catalog to “allow all URLs and map only when convenient.”
- Do not allow silent fallbacks to fetch new DTDs/schemas from elsewhere in a build needing strict input control.
- Check other reference mechanisms separately, such as XSD imports and XSLT imports; a DTD mapping entry does not automatically block them.

A catalog makes sense when the project **genuinely needs** approved DTDs/schemas. If the XML needs no DOCTYPE, the simpler and safer choice is **not using DOCTYPE** and configuring the parser to reject it.

## 4. Sample Ant Project: Validating a DTD with a Local Catalog

Suppose documentation is managed in the repository and must validate against a specific DTD:

```text
ant-xml-safe/
├── build.xml
├── docs/
│   └── manual.xml
└── schemas/
    └── manual.dtd
```

### 4.1. Approved DTD File

Create `schemas/manual.dtd`:

```dtd
<!ELEMENT manual (title, paragraph+)>
<!ELEMENT title (#PCDATA)>
<!ELEMENT paragraph (#PCDATA)>
```

This is a simple DTD referencing no other resources. In practice, commit the exact approved DTD version into managed source control and record its checksum; never fetch newer copies and substitute them silently in the pipeline.

### 4.2. XML Using a Fixed PUBLIC Identifier

Create `docs/manual.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE manual PUBLIC
    "-//EXAMPLE//DTD Manual 1.0//EN"
    "https://schemas.example.invalid/manual.dtd">
<manual>
    <title>Ant Documentation</title>
    <paragraph>Validate using a locally stored DTD.</paragraph>
</manual>
```

The string in `PUBLIC` is the **public identifier** recognized by the catalog. The `SYSTEM` URL serves merely as a reference identifier in the example when the resolver applies the mapping; the document does not need to rely on a remote server to obtain the DTD.

### 4.3. Declaring the Catalog in `build.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="ant-xml-safe" default="validate-docs" basedir=".">

    <property name="docs.dir" location="docs"/>
    <property name="schemas.dir" location="schemas"/>

    <xmlcatalog id="approved.dtd.catalog">
        <dtd publicId="-//EXAMPLE//DTD Manual 1.0//EN"
             location="${schemas.dir}/manual.dtd"/>
    </xmlcatalog>

    <target name="validate-docs">
        <xmlvalidate file="${docs.dir}/manual.xml"
                     lenient="false"
                     failonerror="true">
            <xmlcatalog refid="approved.dtd.catalog"/>
        </xmlvalidate>
    </target>

</project>
```

Run from the project directory:

```bash
ant -f build.xml validate-docs
```

Role of each part:

1. `location` on properties resolves directories relative to `basedir`, keeping the catalog independent of the terminal's current working directory.
2. `<xmlcatalog id="...">` defines a reusable mapping set.
3. `<dtd publicId="..." location="..."/>` binds the **exact public identifier** to the project-managed local file.
4. `<xmlvalidate lenient="false">` requires validation against the DTD. `failonerror="true"` stops the build on validation errors.
5. `<xmlcatalog refid="..."/>` passes the catalog to `xmlvalidate` instead of letting it look up DTDs from uncontrolled sources.

With the example DTD, `<manual>` requires one `<title>` and at least one `<paragraph>`. Removing `<title>` causes DTD validation to fail. This is the difference between **well-formed XML** (valid XML syntax) and **valid XML** (conforming to the selected DTD/schema).

> **Security limit of this example:** this setup uses an internal DTD with approved XML. An unfamiliar `PUBLIC ID`, another external entity, or a parser not using the catalog can still reach default resolver behavior. To guarantee no access outside the permitted list, add parser and environment restrictions and prove their effect with CI tests.

### 4.4. When Does Mapping Fail to Apply?

Several common cases occur:

- The XML file lacks `PUBLIC` and declares only `SYSTEM`: the `<dtd publicId="...">` entry in the example will not match.
- The public identifier spelling changes: the catalog no longer maps to the requested resource.
- The DTD contains parameter entities or sub-DTDs referencing further resources: mapping one top-level DTD may not cover the entire dependency tree.
- A task uses its own parser/resolver and ignores the catalog we defined.
- The DTD file is missing on the CI runner or working-directory-relative paths are wrong.
- The local DTD's name, version, or checksum was altered without review.

For documents with multiple DTDs or `SYSTEM` identifiers, construct explicit mappings for **every required identifier** using catalog features supported by the actual tooling (such as the OASIS XML Catalog standard when a suitable resolver is present). Never assume a single `PUBLIC` mapping covers similarly named URLs.

## 5. Key Safety Decision: Reject DOCTYPE for Untrusted XML

If a pipeline receives externally submitted XML and only needs to read data, it typically **needs no DTD**. The right configuration rejects DOCTYPE and external entities completely.

A Java parser using JAXP can be configured to:

- Reject `DOCTYPE` declarations (e.g., feature `http://apache.org/xml/features/disallow-doctype-decl` on Xerces-supporting parsers).
- Disable external general entities and external parameter entities.
- Prevent loading external DTDs when non-validating.
- Disable XInclude if unneeded.
- Set entity processing and size/resource limits.
- Treat a parser **not supporting** required security flags as a configuration error, never silently ignoring it.

The feature names above are parser-dependent. There is no Ant-specific set of feature names guaranteed to work identically across every XML parser. Different JAXP parsers or Ant tasks may support different configuration mechanisms.

### Java Untrusted XML Checker Example

If existing tasks offer no way to assert that the parser enabled the right flags, a Java helper run in CI can enforce an explicit policy. Place at `ci/src/SecureXmlCheck.java`:

```java
import java.io.File;
import javax.xml.parsers.SAXParserFactory;
import org.xml.sax.helpers.DefaultHandler;

public final class SecureXmlCheck {
    private SecureXmlCheck() {}

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                "Usage: SecureXmlCheck XML_FILE");
        }

        SAXParserFactory factory = SAXParserFactory.newInstance();
        factory.setNamespaceAware(true);
        factory.setValidating(false);
        factory.setXIncludeAware(false);

        // A parser not supporting a required feature throws an exception:
        // build fails rather than skipping protective policy.
        factory.setFeature(
            "http://apache.org/xml/features/disallow-doctype-decl",
            true);
        factory.setFeature(
            "http://xml.org/sax/features/external-general-entities",
            false);
        factory.setFeature(
            "http://xml.org/sax/features/external-parameter-entities",
            false);
        factory.setFeature(
            "http://apache.org/xml/features/nonvalidating/load-external-dtd",
            false);

        factory.newSAXParser().parse(
            new File(args[0]), new DefaultHandler());

        System.out.println("XML input accepted");
    }
}
```

And integrate with Ant:

```xml
<property name="ci.classes.dir" location="build/ci-classes"/>

<target name="compile-xml-check">
    <mkdir dir="${ci.classes.dir}"/>
    <javac srcdir="ci/src"
           destdir="${ci.classes.dir}"
           includeantruntime="false"
           encoding="UTF-8"
           release="17"/>
</target>

<target name="check-untrusted-xml" depends="compile-xml-check">
    <fail unless="xml.input"
          message="Missing -Dxml.input=path-to-xml-file"/>

    <java classname="SecureXmlCheck"
          fork="true"
          failonerror="true">
        <classpath>
            <pathelement location="${ci.classes.dir}"/>
        </classpath>
        <arg file="${xml.input}"/>
    </java>
</target>
```

The example requires JDK 17+ and Ant supporting `<javac>`'s `release` attribute. Invoke:

```bash
ant check-untrusted-xml "-Dxml.input=docs/untrusted.xml"
```

If the file contains a DOCTYPE, a parser supporting the features above rejects it. If the factory does not support a required feature, the program halts with an exception and `failonerror="true"` fails the Ant target. This approach is **fail closed** for the declared policy.

The checker secures only the parse performed by the helper itself. If another target later re-opens the XML file using an unprotected parser, the risk remains. **Every consumer of untrusted data must be safely configured**; you cannot rely on a single “scan” and let another parser trust the file automatically.

### Distinguishing Unsupported Parser Features from Invalid XML Files

- Parser rejects a required feature: configuration/toolchain error; pick a supporting parser or parsing method.
- XML contains `DOCTYPE`: rejected properly per untrusted-input policy.
- Malformed XML: data syntax error; build stops as required.
- Well-formed XML without DOCTYPE: allowed past syntax check; domain content rules still require validation against schemas/data contracts where needed.

Rejecting DOCTYPE does not automatically make XML data safe for every downstream step (for instance, text content could carry payloads dangerous for SQL, shells, or HTML if misused by an application). Those belong to separate control layers.

## 6. Limiting External Access at the JAXP/JVM Level

The JDK provides **JAXP External Access Properties** that restrict which protocols parsers/transformers may use to fetch external resources:

| System Property | Typical Scope Affected | Empty Value `""` |
| --- | --- | --- |
| `javax.xml.accessExternalDTD` | External DTDs and external entities of compatible parsers | Disallows external access protocols via the constrained mechanism |
| `javax.xml.accessExternalSchema` | Additional schema resources fetched by schema validators | Disallows external access via the constrained mechanism |
| `javax.xml.accessExternalStylesheet` | Stylesheet imports/includes and external sources of compatible transformers | Disallows external access via the constrained mechanism |

In a workflow **requiring no external XML resources**, the Ant process JVM can set these properties to empty strings. Bash example:

```bash
export ANT_OPTS="-Djavax.xml.accessExternalDTD= -Djavax.xml.accessExternalSchema= -Djavax.xml.accessExternalStylesheet="
ant -f build.xml check-untrusted-xml "-Dxml.input=docs/untrusted.xml"
```

On PowerShell:

```powershell
$env:ANT_OPTS = '-Djavax.xml.accessExternalDTD= -Djavax.xml.accessExternalSchema= -Djavax.xml.accessExternalStylesheet='
ant -f build.xml check-untrusted-xml '-Dxml.input=docs/untrusted.xml'
```

`ANT_OPTS` is a variable the standard Ant launcher passes as JVM options; with custom Ant launchers or runners, verify the properties actually reach **the JVM parsing XML**. If a task spawns a child JVM via `<java fork="true">` or an external program via `<exec>`, the child JVM does not automatically inherit all system properties from the parent JVM. Pass properties explicitly, for example:

```xml
<java classname="SecureXmlCheck"
      fork="true"
      failonerror="true">
    <classpath>
        <pathelement location="${ci.classes.dir}"/>
    </classpath>
    <sysproperty key="javax.xml.accessExternalDTD" value=""/>
    <sysproperty key="javax.xml.accessExternalSchema" value=""/>
    <sysproperty key="javax.xml.accessExternalStylesheet" value=""/>
    <arg file="${xml.input}"/>
</java>
```

**Scope note:** external access properties depend on the JAXP parser/transformer and how resolvers are used. When an application supplies its own resolver returning resources, some default JAXP restrictions may not apply identically. Nor do these properties replace blocking DOCTYPE on untrusted inputs, bounding entity expansion, controlling XInclude, or CI sandboxing.

If a workflow **genuinely needs** local DTDs via catalog, the JAXP policy must align with the chosen resolver and parser. Setting every External Access Property to an empty string may block needed resources in some setups. Do not widen everything to `all` to fix errors; identify the exact needed resource, configure a bounded allow rule, and verify no unexpected external access occurs.

## 7. XSD, XSLT, and Other References: Catalogs Do Not Cover Them by Default

Beyond `<!DOCTYPE>`, XML can pull in additional resources through multiple mechanisms.

### 7.1. XSD: `schemaLocation`, `xs:include`, and `xs:import`

Example XML file specifying a schema at a URL:

```xml
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="https://schemas.example.invalid/config.xsd">
    <name>demo</name>
</config>
```

A validator configured to follow schema locations may try contacting the URL to fetch the XSD. Having a `schemaLocation` attribute does not guarantee every parser automatically fetches the XSD: validation settings, resolvers, and parser configuration decide.

A loaded XSD can also contain `<xs:include>` or `<xs:import>` pointing to further XSDs. For stable builds, control **the entire schema tree**, not just the initial file. In Java, provide local schemas and use `LSResourceResolver` or schema-capable catalog tools, while configuring external access policies on the validator. Do not assume the `<dtd publicId=...>` entry from section 4 resolves XSD namespaces/URIs automatically.

### 7.2. XSLT: Stylesheets Are Also Inputs That Must Be Trusted

An XSLT stylesheet can use:

```xml
<xsl:include href="common.xsl"/>
<xsl:import href="base.xsl"/>
```

or call `document()` to load other XML files. These resources may be handled by the XSLT engine's resolver or URI resolver, not necessarily through a DTD resolver. Some XSLT engines also support extension functions; for untrusted stylesheets, restrict code execution capabilities according to the specific engine.

When using Ant's `<xslt>` task:

- Use only reviewed stylesheets with pinned versions.
- Keep `include/import` files in repository-managed locations.
- Use catalogs/resolvers if the task and selected engine support the right reference types.
- Control `javax.xml.accessExternalStylesheet` and corresponding transformer limits.
- Never allow externally submitted stylesheets to run with broad access to the runner's filesystem/network.

### 7.3. XInclude and URIs in Application Data

XInclude can replace part of a document with content from another URL/file if parser support is enabled. Disabling external DTDs alone **does not mean** XInclude is disabled.

Additionally, an XML attribute like `<download url="https://..."/>` is just a data string until **application logic** decides to fetch it. XML Catalog does not intercept `<get>`, `<exec>`, HTTP clients, or a program's custom download mechanisms. Enforce controls in the exact component performing I/O.

## 8. Ant Trust Boundaries: Build Scripts, Tasks, and Plugins

Apache Ant can be extended via `<taskdef>`, `<typedef>`, Antlib, and external Java programs. Each component can pick its own XML parser. Therefore:

1. **Never run `build.xml` from an untrusted PR with deployment credentials or sensitive access.** Ant tasks can execute programs, access files, and reach the network beyond XML parsing.
2. **Pin Ant/JDK/plugin versions when reproducible builds are required.** Parser/JAXP updates can alter external resource access behavior.
3. **Inspect how each task handles XML.** `<xmlvalidate>` supports `<xmlcatalog>`, whereas a third-party task reading XML directly may ignore Ant's catalog.
4. **Grant privileges by necessity.** A runner validating documentation needs no production secrets, write access outside the workspace, or unrestricted internal network access.
5. **Bound time and memory** of untrusted XML parsing steps. Disabling external entities does not address oversized XML or expensive processing.
6. **Treat catalogs and DTDs/schemas as build dependencies.** They deserve versioning, review, checksums, and update policies just like other critical build files.

### Network Access: Per-Job Appropriate Policies

A CI job may need Internet access to fetch JDK, Ant, or Java libraries, yet the **XML verification step** can run in a networkless stage once dependencies are prepared. This provides a clear test that validation no longer depends on unexpected external resources.

If network access cannot be disabled for the whole job, consider splitting phases: fetch pinned dependencies in a controlled stage, then validate inside an egress-restricted environment. Never rely merely on URLs happening to respond quickly during development.

## 9. Designing a Safe XML Validation Flow in CI

A well-designed pipeline separates two policies clearly:

- **Trusted inputs needing a DTD:** use `<xmlcatalog>` mapping local DTDs/versions; control resolver fallbacks and forbid unexpected network access.
- **Untrusted inputs:** disable DOCTYPE/external entities/XInclude and bound resources; no DTD/catalog needed unless a defined functional requirement exists.

Diagram:

```text
Checkout approved commit
          |
          v
Check XML/DTD/schema file set + tool versions
          |
          v
     Classify XML
      /           \
     /             \
Trusted,         Untrusted,
needs DTD        needs no DOCTYPE
   |                  |
   v                  v
Local catalog       Safe parser:
+ policy parser      reject DOCTYPE
   |                 disable external entities
   |                 disable XInclude
   |                  |
   +--------+---------+
            |
            v
    Test with network blocked
            |
      +-----+-----+
      |           |
    PASS        FAIL
      |           |
      v           v
Continue     Diagnose reference,
build        fail or fix input
```

### Example Target Chain for DTD-Validated Docs

In the section 4 project, you can add a mandatory target:

```xml
<target name="verify-documentation" depends="validate-docs">
    <echo message="XML documentation passed validation with local DTD."/>
</target>
```

Then have CI invoke:

```bash
ant -noinput -f build.xml verify-documentation
```

`-noinput` prevents tasks from prompting interactively in CI. However, target success **only shows validation reported no error**; it does not by itself prove zero network access. Test inside a network-restricted environment and with unknown identifiers to confirm the resolver does not fall back unexpectedly.

### Three Tests to Include in CI Verification

**Case A — permitted identifier:** `manual.xml` declares the right `PUBLIC ID`. The local DTD file exists, the parser receives the catalog, and validation succeeds even without network access.

**Case B — unpermitted identifier:** substitute a `PUBLIC ID`/`SYSTEM ID` absent from the catalog in a separate fixture. Under a **fail closed** policy, validation must stop cleanly; it must not automatically download an unapproved DTD. Never use URLs pointing to real internal services for testing.

**Case C — external entity on untrusted XML:** use a fixture with `DOCTYPE`/`ENTITY` and verify the safe helper from section 5 rejects it. For a parser lacking required features, the job must fail rather than silently pass.

Document expected CI results clearly: **A passes; B and C are rejected**. These tests represent behaviors required when integrating the solution, not things a catalog configuration guarantees automatically.

## 10. Troubleshooting: Distinguishing Missing Catalogs from Unsafe Parsers

| Symptom | Possible Cause | Inspection Steps |
| --- | --- | --- |
| Build hangs while validating XML | Parser reaching unresponsive URL; possibly expanding large entities | Check resolver logs, timeouts, and network; search for `DOCTYPE`/schema imports. |
| Same commit fails only on offline CI | DTD/schema not stored locally or catalog not applied | Check IDs in XML, catalog paths, runner file set. |
| Validation says DTD not found despite catalog declaration | `PUBLIC ID` mismatch, task ignores catalog, or wrong local path | Compare exact identifiers; use `location` anchored to `basedir`. |
| Untrusted XML still reads external entities | Parser allows external entities or helper only checked a different parse pass | Configure the parser **actually consuming the XML** and fail when flags are unsupported. |
| Parser reports `disallow-doctype-decl` unsupported | XML provider lacks Xerces feature support | Pick a supporting parser or equivalent safeguard; never drop the flag and pass by default. |
| Opens local DTD yet still hits another URL afterward | DTD has external parameter entities or downstream schema/XSLT references | Audit entire dependency tree and block fallbacks. |
| Build fails after setting `accessExternalDTD=""` | Parser needs an external DTD or resolver works unexpectedly | Trace resolution flow; permit only needed resources, avoid enabling `all`. |
| Unusual XML causes high CPU/RAM usage | Entity expansion, recursion, or oversized document | Reject DOCTYPE on untrusted inputs; bound memory/time and input size. |
| No network warning yet non-reproducible output | Local DTD/schema altered, toolchain changed, or dynamic resources | Pin/checksum all inputs and compare outputs. |
| PR build script runs arbitrary commands | Editor of `build.xml` controls Ant tasks | Isolate PR jobs; withhold secrets, internal network, or deploy privileges from unapproved scripts. |

### Do Not Fix Errors by Unconditionally Widening Permissions

“Quick fixes” such as re-enabling all external entities, setting `accessExternalDTD=all`, turning off `failonerror`, or skipping validation turn jobs green while neutralizing security policy. Instead, identify **exactly which resource is needed**, store the pinned version locally, configure the resolver accurately, and keep failing when unlisted references appear.

## 11. Change Control Policy for Catalogs and DTDs

A catalog can mask a DTD content change if the filename stays unchanged. Good governance records:

| Component | Information to Manage |
| --- | --- |
| `docs/manual.xml` | Referenced PUBLIC/SYSTEM identifiers; document version |
| `schemas/manual.dtd` | Origin, version, SHA-256, and reviewer |
| `build.xml` | Catalog mapping entries, parser task, and `failonerror` |
| Toolchain | Relevant JDK/Ant and XML plugins/parsers |
| CI policy | Network status, JAXP EAP values, and runner privileges |
| Validation result | Commit, target, tool versions, document set, and PASS/FAIL outcome |

Example text manifest:

```text
Catalog rule:
  publicId  = -//EXAMPLE//DTD Manual 1.0//EN
  localFile = schemas/manual.dtd
  checksum  = <approved-64-hex-sha256>

CI policy:
  trusted-xml-dtd-validation = offline, local catalog only
  untrusted-xml              = reject DOCTYPE and external resources
  failed-resolution          = fail build
```

`<approved-64-hex-sha256>` is a placeholder, not a real checksum. Never compute an “authoritative” checksum from a DTD newly downloaded from an untrusted URL and treat it as verified. Compare against an approved copy verified via review/checksum/signature per project rules.

When upgrading a DTD or schema:

1. Select the exact version and verify its provider.
2. Place the controlled file into the repository or content-locked internal artifact source.
3. Update the catalog and checksum; avoid using `latest` URLs as execution sources.
4. Run validation against expected data and disallowed fixtures.
5. Review impacts on parsing and build artifacts; record the change.

## 12. Exercises: Setting Up a Catalog and Testing Rejection Policies

### Exercise A — Validate a Local DTD

Create the three files `schemas/manual.dtd`, `docs/manual.xml`, and `build.xml` from section 4. Run target `validate-docs`. Then re-run in an environment with networking disabled or egress to the illustrative DTD source blocked. The goal is proving **no external DTD download is needed** in the permitted setup.

### Exercise B — Test an Invalid File

Keep the DTD unchanged and modify the XML to:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE manual PUBLIC
    "-//EXAMPLE//DTD Manual 1.0//EN"
    "https://schemas.example.invalid/manual.dtd">
<manual>
    <paragraph>Missing title so it does not conform to DTD.</paragraph>
</manual>
```

Observe the `xmlvalidate` target failing because the structure does not satisfy `(title, paragraph+)`. This test confirms **validation is active**, not merely that the XML file is readable.

### Exercise C — Reference Absent from Catalog

Create a separate fixture changing `PUBLIC ID` to `-//EXAMPLE//DTD Unknown 9.9//EN`. Run in an egress-disallowed environment. Observe the resolution error; ensure the pipeline does not succeed by fetching an unfamiliar URL or skipping the check.

### Exercise D — External XML Containing DOCTYPE

Create `docs/untrusted.xml` with a simple DOCTYPE declaration:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE note [
    <!ELEMENT note (#PCDATA)>
]>
<note>Untrusted input</note>
```

Run `ant check-untrusted-xml -Dxml.input=docs/untrusted.xml` using the helper from section 5. Although the inline DTD is benign, the helper's policy **forbids all DOCTYPEs**, so the job must halt. This avoids policies that block only certain URLs while leaving external entity declarations open.

### Exercise E — Two Policies in the Same Repository

Place `manual.xml` in the **trusted documentation** group with a catalog and `untrusted.xml` in the **external input** group without a DTD. Separate targets and execution permissions accordingly. Never allow an external file to choose the “trusted” validation target to bypass the DOCTYPE rejection policy.

## 13. Self-Check Questions

1. What is the difference between referencing a DTD by `PUBLIC ID` and the parser actually fetching the `SYSTEM URL`?
2. If a catalog has one valid mapping entry, why can an unknown entity or schema still trigger external access?
3. When user-submitted XML needs no DTD, should you enable a catalog or configure the parser to reject DOCTYPE?
4. If `xmlvalidate` sets `failonerror="true"`, does that by itself prove the build accesses no Internet resources?
5. Why does `javax.xml.accessExternalDTD` not solve all `xsl:include`, `document()`, or task-issued HTTP calls?
6. When a Java helper lacks support for an important security SAX feature, should it continue parsing or fail the build?
7. Why can an externally controlled `build.xml` file not be considered safe solely because an XML Catalog is present?
8. What items must be pinned so the same commit never unexpectedly uses different DTDs/schemas on two runners?

## 14. Summary

In Ant, controlling external XML means **explicitly specifying which resources parsers may read** and enforcing those rules across tasks, the JVM, and CI runners. For untrusted XML, prefer rejecting DOCTYPE/external entities and limiting resources. For documents genuinely requiring a DTD, use `<xmlcatalog>` to map known identifiers to local copies, manage versions/checksums, and **disallow unlisted fallbacks**. Every configuration should be tested in a network-restricted environment, because a declared catalog or a passing validation run does not automatically prove every external access path is controlled.
