# project, namespace, schema, and modelVersion in Maven POM

`pom.xml` is an XML file describing a Maven project: artifact identity, packaging type, parent–child relationships, dependencies, plugins, and build configurations. At the top of most POMs, we see a rather long declaration block:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example</groupId>
    <artifactId>my-app</artifactId>
    <version>1.0.0-SNAPSHOT</version>
</project>
```

Four core concepts to distinguish:

| Concept | In the Example | Role |
| --- | --- | --- |
| **`project`** | `<project>...</project>` tag | Root element enclosing all configuration of a Maven project |
| **XML namespace** | `xmlns="http://maven.apache.org/POM/4.0.0"` | Namespace to accurately identify which POM model the XML elements belong to |
| **XML Schema (XSD)** | `xsi:schemaLocation="... https://maven.apache.org/xsd/maven-4.0.0.xsd"` | Hint telling XML tools which schema file validates element/attribute structure |
| **`modelVersion`** | `<modelVersion>4.0.0</modelVersion>` | The **POM model** version that Maven needs to read and interpret |

These four components are related but **not synonymous**. In particular, `modelVersion` is not the version of Maven installed, not the version of the product being built, and not the version of a plugin.

## 1. `<project>`: The Root Element of a POM

A valid XML document has **a single root element**. For a Maven POM, that element is `<project>`; Maven configurations are placed inside it.

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
    <modelVersion>4.0.0</modelVersion>
    <groupId>vn.example</groupId>
    <artifactId>hello-maven</artifactId>
    <version>1.0.0</version>
</project>
```

This is a **minimal standalone POM** for a Maven 3 project following model 4.0.0. In the example:

- `groupId` identifies the group/organization, such as `vn.example`.
- `artifactId` identifies the artifact within the group, such as `hello-maven`.
- `version` is the version of the artifact being released or built.
- `modelVersion` tells Maven which POM data model to use.

The artifact coordinates are `vn.example:hello-maven:1.0.0`. Even though `groupId` looks like a Java domain and the namespace also contains a URL, **`groupId` is not an XML namespace**. When a POM has a `<parent>`, the child project's `groupId` or `version` can be inherited instead of declared directly; `artifactId` must still be defined for the project.

`<project>` differs from `<projects>` or `<dependency>`: you cannot replace the root tag with another name and expect Maven to understand it automatically. Contents like `<dependencies>`, `<build>`, or `<profiles>` must all be placed at valid positions inside `<project>`.

The `<?xml version="1.0" encoding="UTF-8"?>` snippet at the top of the file is the **XML declaration**, completely distinct from `<project><version>` and `modelVersion`. It only specifies the XML syntax version and document encoding; for UTF-8 XML, this declaration is usually kept for clarity, though not always mandatory.

## 2. XML Namespace: What Is `xmlns` For?

### 2.1. A Namespace Identifies Elements, Not a Dependency Download Address

The line:

```xml
xmlns="http://maven.apache.org/POM/4.0.0"
```

declares the **default XML namespace** on the `project` element and its unprefixed child elements. Thus, `<project>`, `<modelVersion>`, `<groupId>`, and `<dependencies>` are all interpreted as element names belonging to the namespace:

```text
http://maven.apache.org/POM/4.0.0
```

XML distinguishes elements by the pair **(namespace URI, local name)**. For example, `<modelVersion>` is recognized by the local name `modelVersion` within the POM namespace, not merely by the literal string `modelVersion`.

A Namespace URI is an **identifier**, not by default a URL that Maven must download over the network during a build. It is also **not** Maven Central, a repository URL, an application website, or the artifact's `groupId`. Use `http://maven.apache.org/POM/4.0.0` exactly as published by Maven; do not change it to `https://maven.apache.org/POM/4.0.0` simply because the XSD below has an HTTPS URL: the two URI strings are different.

### 2.2. `xmlns:xsi` Introduces the `xsi` Prefix

The line:

```xml
xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
```

declares the `xsi` prefix used for attributes belonging to **XML Schema Instance**. This gives meaning to the `xsi:schemaLocation` syntax. It does not create another project, does not declare a plugin, and does not require Java code to use an `xsi` package.

The two namespaces have distinct roles:

- The default namespace `xmlns="http://maven.apache.org/POM/4.0.0"` applies to unprefixed POM element names.
- The namespace `xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"` binds to the prefix of the `xsi:schemaLocation` attribute.

If you write `xsi:schemaLocation` without declaring `xmlns:xsi`, a namespace-aware XML parser will encounter an **unbound prefix**. Missing or extra quotation marks when declaring `xmlns` can make the XML not well-formed.

### 2.3. Is the `pom:` Prefix Needed?

By XML namespace principles, an explicit prefix can be used like this:

```xml
<pom:project xmlns:pom="http://maven.apache.org/POM/4.0.0">
    <pom:modelVersion>4.0.0</pom:modelVersion>
    <pom:groupId>vn.example</pom:groupId>
    <pom:artifactId>hello-maven</pom:artifactId>
    <pom:version>1.0.0</pom:version>
</pom:project>
```

This example **illustrates the XML namespace mechanism**, not a recommended POM template for Maven. In practical Maven usage, prefer the standard **default namespace** syntax without prefixes per official documentation; support for prefixed forms depends on parsers/tooling and one should not assume every Maven utility handles them identically to a pure XML validator.

## 3. Schema (XSD): `xsi:schemaLocation` Links Namespace to Structural Rules

For POM model 4.0.0, the common declaration is:

```xml
xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                    https://maven.apache.org/xsd/maven-4.0.0.xsd"
```

This is **a single attribute value** consisting of whitespace-separated parts (line breaks are only for readability). A pair in `schemaLocation` has the structure:

```text
<namespace-URI> <XSD-URL-or-location>
```

Specifically:

1. `http://maven.apache.org/POM/4.0.0` is the namespace **described by the schema**.
2. `https://maven.apache.org/xsd/maven-4.0.0.xsd` is the location of the corresponding **XSD** document.

**Order matters.** The first field is not a link to the file; the second field is the schema resource address. When declaring multiple namespaces there can be multiple pairs, though a typical POM only needs one pair for the Maven namespace.

An XSD can describe which elements and attributes are valid, data types, nesting relationships, and certain structural constraints. IDEs/XML editors can use the XSD for autocomplete, attribute suggestions, or detecting structural errors. `schemaLocation` is a **hint for tools that perform schema validation**, not a guarantee that Maven will access the XSD URL on every build.

**Distinguish three validation levels:**

- **Well-formed XML:** matching opening/closing tags, single root, valid quotes, escaped special characters; a basic XML parser can check this.
- **XSD-valid:** the document conforms to the structure and types described by the XSD; only guaranteed if an XML validator actually performs schema validation.
- **Maven-valid/buildable:** Maven can interpret the POM, resolve parent, dependencies/plugins, and model/build rules; there are also conditions beyond XSD scope, such as coordinates, repositories, versions, and lifecycle.

Therefore, **having an XSD declaration does not guarantee a successful build**, and omitting `xsi:schemaLocation` does not necessarily cause Maven to reject a model-valid POM. Maven reads the POM model with its own tooling; do not infer that the XSD URL is a dependency downloaded from Maven Central. If an IDE shows "Cannot resolve schema", it may be a network/XML editor configuration issue while Maven can still build the model.

## 4. `<modelVersion>`: POM Model Version, Not the Maven Executable

The element:

```xml
<modelVersion>4.0.0</modelVersion>
```

specifies the **POM model** version. For typical Maven 3 POMs, the value is `4.0.0`. This value is not synonymous with:

- `mvn --version`: the version of the installed Maven program or running Wrapper (e.g., Maven 3.9.x).
- `<project><version>1.0.0</version>`: the application artifact version.
- `<plugin><version>...`: the version of a Maven plugin.
- `<?xml version="1.0"?>`: the XML standard version.

**Example:** the terminal runs Maven 3.9.x, and the POM specifies `<modelVersion>4.0.0</modelVersion>` and `<version>2.3.0-SNAPSHOT</version>`. Those are three different numbers: Maven runtime version, POM model, and artifact version. There is no need to make them equal.

### 4.1. Maven 4 and POM Model 4.1.0

Maven 4 documentation introduces POM model **`4.1.0`** along with its corresponding namespace and XSD:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.1.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.1.0
                             https://maven.apache.org/xsd/maven-4.1.0.xsd">
    <modelVersion>4.1.0</modelVersion>

    <groupId>vn.example</groupId>
    <artifactId>maven4-example</artifactId>
    <version>1.0.0</version>
</project>
```

This is an example of a **build POM for Maven 4 tooling supporting model 4.1.0**. Do not use it with Maven 3. Maven 4 still supports building `4.0.0` POMs; **there is no need to upgrade modelVersion just because you switched the Maven runtime to Maven 4**.

Model 4.1.0 supports new structures and features of Maven 4. To avoid breaking compatibility when publishing, Maven 4 has a mechanism to generate a `4.0.0` **consumer POM** from a `4.1.0` build POM when releasing artifacts, subject to conversion capabilities. Hence, you may see a `4.1.0` build POM in source code while the POM downloaded by users from a repository remains `4.0.0`.

Related values must be treated as **a consistent set**:

| Context | `xmlns` | `xsi:schemaLocation` (namespace, XSD file) | `modelVersion` |
| --- | --- | --- | --- |
| POM 4.0.0 for Maven 3 and Maven 4 | `http://maven.apache.org/POM/4.0.0` | `http://maven.apache.org/POM/4.0.0`, `https://maven.apache.org/xsd/maven-4.0.0.xsd` | `4.0.0` |
| Maven 4 Build POM using the new model | `http://maven.apache.org/POM/4.1.0` | `http://maven.apache.org/POM/4.1.0`, `https://maven.apache.org/xsd/maven-4.1.0.xsd` | `4.1.0` |

**Do not edit just one of the three values and assume migration succeeded.** Actual compatibility is determined by the Maven runtime and the POM models that runtime supports.

## 5. Complete Example: Line-by-Line Analysis of a POM 4.0.0 Header

A practice POM (filename `pom.xml`):

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">

    <modelVersion>4.0.0</modelVersion>
    <groupId>vn.example.training</groupId>
    <artifactId>pom-basics</artifactId>
    <version>1.2.0-SNAPSHOT</version>
    <packaging>jar</packaging>
    <name>POM Basics</name>
    <description>Root structure example of Maven POM</description>
</project>
```

This is a structurally valid standalone POM, using the default `jar` packaging declared explicitly for learning clarity. It does not require Java source code just to validate the POM; whether `package` produces a JAR with actual content depends on sources and plugins executed during the build.

**Step-by-step explanation:**

1. `<?xml ... ?>`: XML 1.0, UTF-8 declaration.
2. `<project ...>`: opens the root descriptor.
3. `xmlns=.../POM/4.0.0`: sets the default namespace for POM elements.
4. `xmlns:xsi=...`: declares the `xsi` prefix for schema-related attributes.
5. `xsi:schemaLocation=...`: links the POM namespace to the XSD path; assists editors/validators.
6. `<modelVersion>4.0.0</modelVersion>`: specifies the POM model version.
7. `<groupId>`, `<artifactId>`, `<version>`: artifact coordinates independent of the model version.
8. `<packaging>jar</packaging>`: artifact type; `jar` is the default in many project POMs.
9. `<name>` and `<description>`: display metadata, does not affect artifact identity.
10. `</project>`: closes the root; a second XML root cannot be added afterward.

**Self-check commands** in the directory containing `pom.xml` with Maven/Wrapper available:

```bash
mvn --version
mvn -f pom.xml validate
mvn help:effective-pom -Doutput=effective-pom.xml
```

- The first command shows **Maven runtime and Java**, not `modelVersion`.
- `validate` instructs Maven to read the POM; success proves the structure and constraints checked by Maven at this step are valid. With the POM above, `validate` can run even without a `src` directory. If using Wrapper, replace `mvn` with `./mvnw` (Unix) or `.\mvnw.cmd` (PowerShell).
- `help:effective-pom` (requires Help Plugin and ability to download the plugin if not cached) creates `effective-pom.xml` to show the POM after inheritance and defaults; it does not modify the original. This is Maven-computed data, not a verbatim copy of the input XML.

On environments with the `xmllint` command, check XML syntax separately:

```bash
xmllint --noout pom.xml
```

If the command returns exit code `0`, the XML is **well-formed**; it does not prove the POM is valid for Maven. When running XSD validation, you must use an appropriate XSD validator and a trusted schema, while understanding that a POM passing XSD is not guaranteed to build successfully.

## 6. Does a Shortened POM Need Full Namespace and Schema Declarations?

In practice you may encounter shorter POMs:

```xml
<project>
    <modelVersion>4.0.0</modelVersion>
    <groupId>vn.example</groupId>
    <artifactId>simple</artifactId>
    <version>1.0.0</version>
</project>
```

Maven can read this minimal POM form in an appropriate environment; this example **lacks a default XML namespace and has no schemaLocation attached**, so IDEs/XML validators may not provide the same level of checking or XSD suggestions.

When authoring POMs for sharing, use the standard root structure from Maven documentation with `xmlns`, `xmlns:xsi`, and `xsi:schemaLocation` so readers and tools clearly recognize the model. However, do not claim a missing `schemaLocation` is the cause of every Maven error: check the actual error message.

### Namespaces in POM Differ from Namespaces in Other XML Files

Maven's `pom.xml` has namespace `.../POM/4.0.0`; whereas `settings.xml` is a different document type, with namespace `.../SETTINGS/...` and its own XSD. **Do not copy the settings namespace/schema into a POM** or use a plugin configuration's XSD for the POM root.

Similarly, namespaces declared in Java XML files (such as Spring XML) belong to different formats and do not replace the POM model. Names like `groupId`, Java packages, or `artifactId` do not automatically create or change XML namespaces.

## 7. Common Mistakes and How to Find the Cause

| Mistake | Symptom/Consequence | How to Fix |
| --- | --- | --- |
| Root changed to `<pom>` or `<dependencies>` | Maven does not recognize the descriptor root | Use `<project>` with valid POM structure |
| Typing `<modelversion>` instead of `<modelVersion>` | Maven reports missing/unrecognized modelVersion | XML is case-sensitive; use exact `modelVersion` |
| Changing `modelVersion` to a product version like `1.2.0` | Maven does not support that model | Use `4.0.0` for regular POMs or `4.1.0` with compatible Maven 4 |
| Changing only `xmlns` to `.../4.1.0` while keeping `modelVersion=4.0.0` | Namespace/schema/model mismatch; tools may report errors | Only migrate models intentionally and synchronize the full set of declarations |
| Changing `http` to `https` in the **namespace identifier** | Changes the XML identifying URI, even though the rest looks the same | Keep the exact namespace URI published by Maven |
| Missing `xmlns:xsi` but having `xsi:schemaLocation` | XML parser reports undeclared prefix `xsi` | Add the namespace declaration for `xsi` or remove that attribute |
| Writing `xsi:schemaLocation` with only one URL | Missing namespace–XSD pair for XML validators | Declare both fields in the proper order |
| Accidentally using Maven 4 XSD for a Maven 3 namespace | Schema validator/IDE may report invalid format | Match the correct XSD to the namespace/model |
| Extra or missing closing tag, wrong quotes, unescaped `&` | XML is not well-formed; Maven cannot parse it | Fix XML and check with editor or `xmllint` |
| Editing `<project><version>` to "upgrade modelVersion" | Only changes the artifact version | Identify which scope the `<version>` tag belongs to |

### Observable Error Examples

**Mistake 1 — misspelled tag name:**

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
    <modelversion>4.0.0</modelversion>
    <groupId>vn.example</groupId>
    <artifactId>demo</artifactId>
    <version>1.0.0</version>
</project>
```

This is well-formed XML, but `modelVersion` is not properly declared; Maven may report a model error or missing required field. XML is case-sensitive, so `modelversion` is not equivalent to `modelVersion`.

**Mistake 2 — undeclared prefix:**

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
</project>
```

Missing `xmlns:xsi`: a namespace-aware XML parser can report "unbound prefix". Add `xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"` directly on the root.

**Mistake 3 — confusing schema with repository:**

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://repo.maven.apache.org/maven2">
    <modelVersion>4.0.0</modelVersion>
    <groupId>vn.example</groupId>
    <artifactId>demo</artifactId>
    <version>1.0.0</version>
</project>
```

In XML syntax, the `schemaLocation` value is a URI pair; however, the second address here **is not an XSD file**, so schema validation tools may fail. Fix by using `https://maven.apache.org/xsd/maven-4.0.0.xsd`. The Maven Central repository is where artifacts/plugins are downloaded, not the default location for POM XSDs.

### Layered Diagnosis

When encountering errors at the top of a POM file, read Maven's message and proceed in order:

1. Check well-formed XML: tags, quotes, escapes, single root.
2. Check that `project`, `xmlns`, `xmlns:xsi`, `xsi:schemaLocation` match the expected model version pattern.
3. Check `modelVersion` and minimal coordinates (including parent inheritance when present).
4. Run `mvn -f pom.xml validate` to see specific model errors. When a parent is missing or a repository is unreachable, that error is **not necessarily caused by namespace/XSD**.
5. If the IDE reports an XSD error while Maven runs fine, check the IDE's XML validation feature, schema cache, and network. Do not change Maven version or delete your repository just because of an editor message.

Specific errors can differ depending on Maven version and plugins. For example, `Non-parseable POM` usually relates to XML syntax, `Unrecognised tag` can be due to an element in the wrong position/name, and `Non-resolvable parent POM` relates to finding the parent. Read the line/column position and exact log before drawing conclusions.

## 8. Self-Check Exercise

Given a POM with the declaration:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>vn.acme</groupId>
    <artifactId>catalog</artifactId>
    <version>2.4.0</version>
</project>
```

Answer: (a) what is the root; (b) which URI is the default namespace; (c) what is the second component in `schemaLocation` used for; (d) does `4.0.0` prove the machine is running Maven 4; (e) what is the artifact's version number?

**Answers:**

- (a) `project`.
- (b) `http://maven.apache.org/POM/4.0.0`.
- (c) The XSD path that XML validators/editors can use.
- (d) No. `4.0.0` is the POM model; to find the Maven runtime, run `mvn --version` (or Maven Wrapper).
- (e) `2.4.0`, coordinates `vn.acme:catalog:2.4.0`.

## Official References

- [Apache Maven — Introduction to the POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html)
- [Apache Maven — POM Reference 4.0.0](https://maven.apache.org/pom.html)
- [Apache Maven — Frequently Asked Technical Questions: XSD](https://maven.apache.org/general.html)
- [Apache Maven — What's new in Maven 4? Model version 4.1.0](https://maven.apache.org/whatsnewinmaven4.html)
- [Apache Maven — Starting with Maven 4](https://maven.apache.org/guides/mini/guide-migration-to-mvn4.html)
- [W3C — XML Namespaces](https://www.w3.org/TR/xml-names/)
- [W3C — XML Schema Instance Attributes](https://www.w3.org/TR/xmlschema-1/#xsi_schemaLocation)
