# Reproducible Code Regeneration and Checking Contract Changes

## Learning Objectives

Within the **JAXB Code Generation** chapter of the **SPRING_WEB_SERVICES** module, this lesson addresses a recurring challenge in **contract-first** SOAP projects: given the same agreed **XSD/WSDL** bundle, how do all developers, CI pipelines, and release environments produce **equivalent, verifiable JAXB code**, while detecting XML contract changes that affect clients or endpoints?

After this lesson, you will be able to:

1. Distinguish the **contract source** (XSD/WSDL), **binding customizations** (XJB), **XJC-generated Java code**, **JAXB runtime**, and the actual contract transmitted over the SOAP wire.
2. Establish a reproducible XJC workflow by pinning the JDK, plugin versions, schema/binding inputs, XML catalogs, encoding, and output directories.
3. Configure a Maven example generating JAXB from XSD, explain when to use Gradle, and manage generated code in source control.
4. Detect **generation drift** (inconsistent generated code) and **contract drift** (XSD/WSDL changes) via output diffs, schema tests, marshalling/unmarshalling, and live SOAP tests.
5. Classify **compatible**, **conditional**, and **breaking** changes across Java APIs, XML payloads, SOAP Bodies, SOAP Headers, and WSDL bindings.
6. Troubleshoot common errors: `javax`/`jakarta` JAXB mismatches, wrong QName namespaces, stale generated classes, unstable schema imports, Java name collisions, and missing JAXB providers.
7. Design a review, versioning, compatibility-testing, and release process for enterprise systems using WS-Security, certificates, and SOAP Faults.

## 1. "Reproducible Generation" and "Non-Breaking Contract" Are Two Different Goals

JAXB (**Jakarta XML Binding**) converts **XML ⇄ Java objects**. In **contract-first** design, **XSD is the data definition source**, while XJC reads schemas and produces Java classes, `ObjectFactory`, `package-info.java`, and related JAXB annotations.

Suppose two developers use the exact same `orders-v1.xsd`:

- Machine A runs JDK 21, JAXB 4-era XJC, and a fixed package binding.
- Machine B runs an older `javax.xml.bind` XJC or a plugin with different naming rules.

Both can generate Java, yet **the Java code is incompatible**, potentially causing compile failures or wrong XML namespaces.

### 1.1. Three Types of Drift to Track

| Type | What Changed? | Symptoms |
| --- | --- | --- |
| **Input/contract drift** | XSD, WSDL, XJB, schema imports, security policies, or SOAP conventions | Element/type/QName, min/max, `SOAPAction`, faults, bindings, or namespaces change. |
| **Generation drift** | Java code generated from the **same** inputs differs due to compiler/plugin, JDK, locale, file order, timestamps, or flags | Two builds emit different Java files despite unchanged XSD/XJB. |
| **Runtime/behavior drift** | Java code and schemas appear unchanged, yet marshalling, validation, security, SOAP client, or endpoint behavior shifts | Wire XML changes, JAXB mapping shifts, SOAP Faults or WS-Security behavior diverge. |

**Reproducible code regeneration** ensures that given **identical inputs and a pinned environment/toolchain**, code generation yields consistent, comparable output. That is a prerequisite for effective reviews, yet it **does not prove** a contract change is compatible.

For example:

- XSD tightens `xs:maxLength` from 30 to 20; XJC still generates an identical `String` field. **Java code does not change**, yet a client sending 25 characters will now fail schema validation.
- XJB changes the Java package from `com.example.orders.v1` to `com.example.orders.generated.v1`; XML QNames remain intact, yet **the Java source API changes** and code importing the old package breaks.
- Changing a SOAP Body element's namespace breaks Spring-WS `@PayloadRoot` matching even if Java class names remain identical.

Therefore, inspect **generated code**, **XSD/WSDL semantics**, and **actual SOAP messages**.

## 2. Input Chain of the Contract-First Workflow

```mermaid
flowchart TD
    A["XSD: elements, types, constraints"] --> X[XJC / JAXB compiler]
    B["XJB: package names, customizations"] --> X
    C["Pinned XML catalog / imports"] --> X
    D["Plugin versions, JDK, compiler options"] --> X
    X --> E["Java generated sources"]
    E --> F["Java compile + JAXB runtime"]
    F --> G["Spring-WS SOAP endpoint / SOAP client"]
    A --> V["XSD validation + XML golden samples"]
    H["WSDL binding, portType, message, fault"] --> W["WSDL/contract compatibility tests"]
    E --> R["Source/API diff"]
    V --> R
    W --> R
    G --> R
    R --> I{Changes verified?}
    I -->|Yes| J[Review + release contract]
    I -->|No| K[Investigate drift and update]
```

In a **Spring Web Services** application:

- **XSD** defines valid XML for requests, responses, and fault details.
- **WSDL 1.1** connects `types → message → portType → binding → service`, defining SOAP operations, bindings, and endpoints.
- **XJC** generates Java from schemas and bindings; it does not replace checking `SOAPAction`, HTTP bindings, or WSDL policies.
- **JAXB runtime** marshals/unmarshals XML when configured on a SOAP client or Spring-WS endpoint.
- **Interceptors** check schemas, SOAP Headers, or WS-Security. JAXB successfully reading XML **does not mean** signatures, certificates, timestamps, authorization, or all XSD facets were verified.

Core takeaway: generated code is a **derived artifact** of the contract and generation settings; never treat generated Java classes as the sole source of the contract.

## 3. Project Structure for Stable Code Generation

Example Maven/Spring-WS layout:

```text
order-soap-service/
├── pom.xml
├── .mvn/
│   └── wrapper/                  # Organization-approved Maven Wrapper
├── mvnw
├── mvnw.cmd
├── src/
│   ├── main/
│   │   ├── xsd/
│   │   │   ├── orders-v1.xsd     # Versioned source XSD
│   │   │   └── common-v1.xsd     # When schema import/include uses local files
│   │   ├── xjb/
│   │   │   └── bindings.xjb      # Versioned JAXB binding rules
│   │   ├── catalog/
│   │   │   └── catalog.xml       # For offline import resolution
│   │   ├── resources/
│   │   │   ├── wsdl/orders.wsdl  # If publishing a static WSDL
│   │   │   └── application.yml
│   │   └── java/
│   │       └── com/example/orders/
│   │           ├── OrderApplication.java
│   │           └── OrderEndpoint.java
│   └── test/
│       ├── resources/contract/
│       │   ├── request-valid.xml
│       │   ├── request-invalid.xml
│       │   └── response-valid.xml
│       └── java/...
└── target/
    └── generated-sources/jaxb/   # Regenerated by XJC; never hand-edited
```

The `src/main/xsd`, `src/main/xjb`, and `src/test/resources/contract` directories are **version-controlled inputs**. `target/generated-sources/jaxb` is a **build output** and is normally ignored by Git. In Gradle projects, the equivalent output usually lives under `build/generated/...`.

Benefits of this structure:

1. Clearly separates **contract sources** from **compiler outputs**.
2. Deleting `target/` never destroys schemas or bindings.
3. CI can run from a clean checkout to verify builds do not rely on stale `.java` files from previous runs.
4. Separate output directories per schema set prevent one generation pass from wiping classes from another.
5. Schema/import paths and test fixtures resolve offline, reducing reliance on external websites.

**Never directly edit** Java files generated under `target/generated-sources`. To change package/class names, use **XJB**, make controlled **XSD** updates, or write separate business adapters/layers.

## 4. Sample Input: Order Contract XSD

Consider a contract with two global elements `SubmitOrderRequest` and `SubmitOrderResponse` in namespace `urn:example:orders:v1`. The standalone XSD below illustrates concrete constraints for writing tests:

**`src/main/xsd/orders-v1.xsd`**

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:tns="urn:example:orders:v1"
    targetNamespace="urn:example:orders:v1"
    elementFormDefault="qualified">

    <xs:simpleType name="OrderIdType">
        <xs:restriction base="xs:string">
            <xs:pattern value="ORD-[0-9]{6}"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:element name="SubmitOrderRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="tns:OrderIdType"/>
                <xs:element name="amount" type="xs:decimal"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="SubmitOrderResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="accepted" type="xs:boolean"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

</xs:schema>
```

A valid XML request per the XSD:

```xml
<ord:SubmitOrderRequest xmlns:ord="urn:example:orders:v1">
    <ord:orderId>ORD-000042</ord:orderId>
    <ord:amount>125.50</ord:amount>
</ord:SubmitOrderRequest>
```

If `orderId` changes to `ORD-42`, the XML remains **well-formed** yet becomes **XSD-invalid** because it fails the pattern. Crucially, JAXB maps `orderId` to `String` despite the XSD pattern; a Java setter accepting a string **does not guarantee** pattern compliance. Enforcing it requires **schema validation** or explicit business validation.

### 4.1. Why Use Global Elements?

At the SOAP Body level, Spring-WS normally routes endpoints by the **payload root QName** (e.g., `@PayloadRoot(namespace=..., localPart="SubmitOrderRequest")`). Global elements in XSD define the exact payload name and namespace.

In other contracts, XJC may generate a global element as a factory method returning `JAXBElement<T>` rather than an `@XmlRootElement` class. **Do not guess from the XSD filename**; after generation, inspect `ObjectFactory`, annotations, and generated return types to decide how to marshal/unmarshal.

## 5. XJB: Keeping Java Mapping Rules Stable

An **external binding file (`.xjb`)** adjusts Java mappings without altering the business schema. For example, the XSD keeps its fixed namespace while you pin a clean, stable Java package:

**`src/main/xjb/bindings.xjb`** for **Jakarta XML Binding 3/4** tools:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<jaxb:bindings
    xmlns:jaxb="https://jakarta.ee/xml/ns/jaxb"
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    version="3.0">

    <jaxb:bindings
        schemaLocation="../xsd/orders-v1.xsd"
        node="/xs:schema">

        <jaxb:schemaBindings>
            <jaxb:package name="com.example.orders.contract.v1"/>
        </jaxb:schemaBindings>
    </jaxb:bindings>

</jaxb:bindings>
```

In this example:

- `schemaLocation` is resolved **relative to the XJB file** and points to the versioned XSD.
- `node="/xs:schema"` selects the schema root to customize.
- `jaxb:package` pins the Java package for generated sources.
- The `https://jakarta.ee/xml/ns/jaxb` namespace differs from legacy `java.sun.com`/`javax` JAXB customization namespaces. Do not copy legacy XJB files into JAXB 4 without migrating and testing.

Pinning packages stabilizes Java code importing `com.example.orders.contract.v1.*`. However, **a Java package is not an XML namespace**. Changing the package can break the application's Java API while keeping XML `urn:example:orders:v1` unchanged.

**Use one authoritative source for package names.** Configuring a package inside XJB while also passing XJC `-p` or a plugin `<packageName>` flag causes one setting to override the other. Pick one convention and document it in the build.

## 6. Maven: Pinning XJC Tools and Regenerating in `generate-sources`

The example below targets a project with a compatible Spring Boot Maven parent/BOM and Java/Jakarta stack. It uses **MojoHaus JAXB-2 Maven Plugin 4.2.0** (`xjc` goal), which supports `sources`, `xjbSources`, `outputDirectory`, `encoding`, `noGeneratedHeaderComments`, and `clearOutputDir`.

**Configuration snippet for `<build><plugins>` in `pom.xml`:**

```xml
<plugin>
    <groupId>org.codehaus.mojo</groupId>
    <artifactId>jaxb2-maven-plugin</artifactId>
    <version>4.2.0</version>

    <executions>
        <execution>
            <id>generate-order-contract</id>
            <goals>
                <goal>xjc</goal>
            </goals>
        </execution>
    </executions>

    <configuration>
        <!-- Explicitly list source XSDs (avoid accidentally scanning extra files). -->
        <sources>
            <source>${project.basedir}/src/main/xsd/orders-v1.xsd</source>
        </sources>

        <!-- Versioned Java package rules. -->
        <xjbSources>
            <xjbSource>${project.basedir}/src/main/xjb/bindings.xjb</xjbSource>
        </xjbSources>

        <!-- Dedicated output directory for this schema set. -->
        <outputDirectory>${project.build.directory}/generated-sources/jaxb</outputDirectory>

        <!-- Minimize machine- and time-dependent differences. -->
        <encoding>UTF-8</encoding>
        <locale>en,US</locale>
        <noGeneratedHeaderComments>true</noGeneratedHeaderComments>
        <clearOutputDir>true</clearOutputDir>
        <failOnNoSchemas>true</failOnNoSchemas>
    </configuration>
</plugin>
```

**Why configure each option?**

| Setting | Purpose in Reproducible Builds |
| --- | --- |
| `<version>4.2.0</version>` | Pins the exact **code generation plugin**; treat compiler upgrades as explicit build changes. |
| `<sources>` | Pins root XSDs so dropping new files into the folder does not silently add new entrypoints. |
| `<xjbSources>` | Ensures XJB is an official XJC input. |
| `<outputDirectory>` | Isolates generated code in a build folder separate from hand-written Java. |
| `<encoding>UTF-8</encoding>` | Prevents character-encoding differences across machines. |
| `<locale>en,US</locale>` | Prevents locale-dependent messages/comments; verify actual output. |
| `<noGeneratedHeaderComments>true</...>` | Strips timestamped header comments that create noisy diffs. |
| `<clearOutputDir>true</...>` | Deletes obsolete classes removed from updated XSDs. |
| `<failOnNoSchemas>true</...>` | Fails the build if XSDs are missing rather than silently emitting empty output. |

**Note:** `clearOutputDir=true` is safe only if the output directory **belongs exclusively to that execution**. If multiple executions write to the same folder, a later execution wipes the earlier one's classes. Isolate output folders or organize schema compilation accordingly.

The `xjc` goal binds to the `generate-sources` phase. The plugin registers the generated folder in Maven's compile source roots automatically, so never copy Java files from `target/` into `src/main/java`.

Configuration reference: [MojoHaus JAXB-2 Maven Plugin 4.2.0 — xjc goal](https://www.mojohaus.org/jaxb2-maven-plugin/xjc-mojo.html). The pinned version here is an **example**, not a mandate that every project use this exact plugin; verify Java/JAXB runtime compatibility whenever switching versions.

### 6.1. XJC Plugin and JAXB Runtime Are Separate Components

The codegen plugin runs **at build time**. The JAXB runtime runs **when the application processes XML**. Each follows its own version management rules:

- The Maven plugin is pinned under `<build><plugins>`.
- The `jakarta.xml.bind` API and JAXB provider/runtime enter application dependencies via the Spring Boot BOM/branch or explicit configuration.
- Do not assume "plugin 4.2.0" implies "JAXB API 4.2.0"; version numbers belong to independent projects.
- For Jakarta-era Spring Boot 3+/4 and Spring-WS, ensure generated classes import `jakarta.xml.bind.annotation.*`, with zero `javax.xml.bind.annotation.*` imports.

If compilation succeeds yet runtime fails reporting no `JAXBContext` provider, inspect the **runtime classpath**; never fix it by piling multiple JAXB API/provider versions onto the classpath.

### 6.2. Commands to Verify Code Generation

From the project directory, assuming the Maven Wrapper is present:

```bash
# Check the actual JDK running Maven
./mvnw -version

# Clear previous build output and run XJC
./mvnw -B -ntp clean generate-sources

# Compile and run tests
./mvnw -B -ntp test

# Inspect why the runtime selects a specific JAXB version
./mvnw dependency:tree "-Dincludes=jakarta.xml.bind:*,org.glassfish.jaxb:*"
```

On Windows PowerShell, use `.\mvnw.cmd` instead of `./mvnw`. Never treat an output folder **already existing from an earlier build** as proof XJC ran cleanly: always run **clean generation from a fresh checkout** at least in CI.

## 7. Gradle: Enforcing the Same Input Guarantees

If the project uses Gradle, apply the same principles:

- Pin the **Gradle Wrapper** version, Gradle JVM, and **Java toolchain**.
- Pick an XJC plugin or `JavaExec` task with an explicit compiler version.
- Pin schemas, bindings, XML catalogs, encoding, and output directories.
- Wire the `generateJaxb` task into `compileJava` so generated code exists before compilation.
- Clear stale output before regenerating; prevent other tasks from writing to the same directory.
- Declare task inputs/outputs accurately so Gradle detects changes and caches only verified deterministic outputs.
- Run a CI job regenerating from scratch in a pinned environment, checking outputs and contract tests.

**Illustrative Gradle task skeleton** (configure the exact XJC classpath, plugin/version, and XJB locations before running):

```groovy
// Pseudocode illustrating Gradle task responsibilities.
tasks.register('generateJaxb') {
    inputs.files(fileTree('src/main/xsd'))
    inputs.files(fileTree('src/main/xjb'))
    outputs.dir(layout.buildDirectory.dir('generated/sources/jaxb'))

    doLast {
        // Invoke pinned XJC version with fixed args:
        // -encoding UTF-8 -no-header -b bindings.xjb orders-v1.xsd
        // Output to build/generated/sources/jaxb.
        // Real execution must configure JavaExec and the XJC classpath.
    }
}
tasks.named('compileJava') {
    dependsOn tasks.named('generateJaxb')
}
```

**Do not treat this skeleton as a complete build script:** `doLast` currently contains only comments and generates no Java. Its purpose is to show task dependencies. In real projects, use a version-pinned XJC plugin or `JavaExec` and register the output directory in the Java source set.

When enabling the Gradle build cache, remember that a **cache hit does not prove** new output was regenerated from the current XSD if task inputs are incomplete. At least one CI job should run **clean generation bypassing the cache** when contracts or tools change.

## 8. Factors Causing Differences Between Generation Runs

| Factor | Symptom of Drift | Control |
| --- | --- | --- |
| **XJC/plugin version** | Method names, annotations, comments, code order, or Java imports shift. | Pin codegen plugins and dependencies; review every upgrade. |
| **JDK** | Compiler/plugin behavior, encoding, or available APIs differ. | Use fixed toolchains/CI images and document major/patch policies. |
| **Locale/encoding** | Generated comments and Java source text differ. | Pin UTF-8 and locale; inspect generated output. |
| **Timestamps in comments** | Java files differ over time with zero semantic change. | Disable timestamped header comments and arbitrary generated-at headers. |
| **Network schema imports** | Remote XSD changes or network becomes unreachable. | Vendor/pin schemas locally with offline XML catalogs and checksums. |
| **XSD selection/order** | Extra files scanned, name collisions, or overwritten classes. | Specify root schemas and import/binding lists explicitly. |
| **XJB customizations** | Packages, classes, property names, or adapters change. | Commit XJB and review XJB edits as Java API changes. |
| **Stale files in output** | Classes removed from XSD remain on disk after regeneration. | Clean execution-specific output directories and run clean CI builds. |
| **Machine absolute paths** | Comments/metadata embed host-specific paths. | Use relative paths and avoid flags embedding local paths. |
| **XJC extension plugins** | Builders, `equals`/`hashCode`, inheritance, or extra annotations differ. | Pin versions and flags of every XJC extension and test the API. |
| **Newline policy** | Linux LF vs. Windows CRLF creates irrelevant diffs. | Standardize repo text encoding/line endings and diff appropriately. |
| **Unlocked dependency resolution** | A transitive dependency upgrades silently without build-file edits. | Use BOMs, lock/version policies, and inspect resolved dependency trees. |

**Reproducibility does not automatically mean byte-for-byte reproducible JARs.** This lesson focuses primarily on **generated Java sources**. Achieving fully reproducible JARs/WARs also requires pinning packaging plugins, archive timestamps, resource filtering, build metadata, and all dependencies.

### 8.1. XSD Imports and XML Catalogs

Suppose a schema declares an import:

```xml
<xs:import
    namespace="urn:example:common:v1"
    schemaLocation="https://schemas.example.com/common/v1/common-v1.xsd"/>
```

If the compiler downloads that URL on every build, builds depend on network availability and risk silent remote content changes. For critical enterprise contracts, store the **approved XSD snapshot** in project sources or a pinned dependency artifact and configure an **XML catalog** mapping the URI to that local copy.

An OASIS-standard XML catalog looks like:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<catalog
    xmlns="urn:oasis:names:tc:entity:xmlns:xml:catalog"
    prefer="system">
    <uri
        name="https://schemas.example.com/common/v1/common-v1.xsd"
        uri="../xsd/common-v1.xsd"/>
</catalog>
```

If this file sits at `src/main/catalog/catalog.xml`, `../xsd/common-v1.xsd` illustrates local resolution. With the MojoHaus plugin, add:

```xml
<catalog>${project.basedir}/src/main/catalog/catalog.xml</catalog>
```

inside `<configuration>`. Test catalog paths and resolver rules against your real schemas. Never view catalogs as merely a performance optimization: they prevent **unexpected remote contract drift** and mitigate unvetted external downloads during builds.

### 8.2. Never Arbitrarily Enable External Entities

XJC and JAXB process XML, introducing DTD and **XXE** risks when handling untrusted schemas or bindings. Never set `externalEntityProcessing=true` or allow arbitrary URLs just to "make the build pass." Fix imports, XML catalogs, and trusted schema access first. Runtime XML parsers and WSDL/XSD validators must likewise follow system security policies.

## 9. Proving Reproducibility: Clean Generation and Comparison

Two common strategies exist.

### 9.1. Do Not Commit Generated JAXB Code (Common Recommendation)

**Commit** XSD, WSDL, XJB, catalogs, plugin/build configs, wrappers, test fixtures, and contract decisions. **Do not commit** `target/generated-sources/jaxb`; CI generates Java cleanly on every build.

Pros:

- Avoids massive generated Java files cluttering PRs.
- Keeps a single authoritative contract source.
- Forces builds to regenerate cleanly rather than relying on stale classes.

Cons:

- No direct `git diff` of generated sources inside PRs.
- Requires a **CI job** snapshotting and diffing outputs to verify file-level determinism.
- Comparing Java APIs between baseline and PR requires generating both versions or running an API diff report.

**Linux CI example** verifying two generation passes yield identical output with pinned toolchains:

```bash
# Run in a clean contract checkout with Maven Wrapper.
./mvnw -B -ntp clean generate-sources

# Snapshot the first generation into a temporary job directory.
mkdir -p build-check/first
cp -R target/generated-sources/jaxb/. build-check/first/

# Regenerate from scratch.
./mvnw -B -ntp clean generate-sources

# Exits non-zero on any file or directory difference.
diff -ru build-check/first target/generated-sources/jaxb

# Run existing contract and integration tests.
./mvnw -B -ntp test
```

`build-check/` is a temporary working directory that should be gitignored or placed in CI scratch space. The commands above were **not executed during the writing of this lesson**; production CI needs proper JDK, Maven Wrapper, cache, and cleanup configuration.

When two runs match, you prove **repeatability within that CI environment**. To prove determinism across Windows/Linux, JDK patch levels, or separate CI images, run the **same inputs across those environments and compare**. Determinism does not automatically generalize across operating systems.

### 9.2. Committing Generated Java Sources in Special Cases

Some teams publish a **client SDK** or supply Java sources to environments unable to run XJC. In those cases, commit generated sources in a **clearly governed directory** such as `src/generated/java` and configure the build to compile it.

In CI:

1. Regenerate all sources into the **exact committed directory**, or into a temp directory and sync cleanly.
2. Diff against committed files—never look only at schema diffs.
3. Fail CI on any drift so PRs update generated code alongside XSD/XJB.
4. Prohibit hand-editing generated code; all edits must originate in contract sources or bindings.

Example check once a project script **has regenerated directly into `src/generated/java`**:

```bash
git diff --exit-code -- src/generated/java
```

**Never run that command on `target/generated-sources/jaxb` when it is `.gitignore`d and untracked.** For untracked files, `git diff --exit-code` exits zero even when code changed. Use output snapshot diffs or store generated sources in a tracked directory per your chosen strategy.

### 9.3. Checking Changes Between Two Commits

Compare **contract inputs** first:

```bash
# BASE is the base branch commit clearly identified by CI.
git diff --name-status BASE..HEAD -- \
  src/main/xsd src/main/xjb src/main/catalog src/main/resources/wsdl
```

Then regenerate JAXB from **BASE** and **HEAD** using the same toolchain to compare the generated API. Remember: an XSD edit that leaves generated Java **unchanged** can still be a contract change, while a generated Java change does not necessarily alter wire XML.

## 10. Checking Contract Changes: Do Not Stop at Java File Diffs

A trustworthy pipeline verifies at least **four layers**.

| Layer | Check | Question Answered |
| --- | --- | --- |
| **Contract source** | Git diff of XSD/XJB/WSDL and imports, schema parsing/validation | Did element names, namespaces, constraints, WSDL operations, or faults change? |
| **Generated Java code** | Regenerate, diff classes/annotations/methods, Java compile or API checker | Will Java clients or endpoints need code edits? |
| **XML wire format** | Marshal/unmarshal, XSD validation, golden XML, QName assertions | Will partners still accept request/response XML? |
| **SOAP integration** | Spring-WS endpoint/client, WSDL, `SOAPAction`, headers, security, SOAP Faults | Can a real client call the service and receive expected behavior? |

### 10.1. XSD Comparison Is Mandatory

**XJC does not encode every constraint into the Java API.** For example:

```xml
<!-- Baseline: max 40 characters -->
<xs:maxLength value="40"/>

<!-- Proposed: max 20 characters -->
<xs:maxLength value="20"/>
```

The Java getter remains `String getCustomerName()` in both versions. A test inspecting only `.java` files misses that legacy clients sending 30 characters are now **invalid**.

Likewise, changing:

```xml
<xs:element name="quantity" type="xs:int"/>
```

to:

```xml
<xs:element name="quantity" type="xs:long"/>
```

changes the Java property from `int`/`Integer` to `long`/`Long` and expands the wire value range. This alters **both the Java API and the data contract**, and older clients may fail on values exceeding `xs:int`.

### 10.2. Classifying Impact by Direction of Communication

| XSD/WSDL Change | Potential Impact | How to Test |
| --- | --- | --- |
| Add **optional** element `minOccurs="0"` to request | New server accepts old requests; old server may reject new requests with unknown elements if strictly validated. | Test **old client → new server** and **new client → old server**. |
| Add optional element to response | Old client validating against old XSD may reject responses with unknown elements. | Test **new server → old client** and schema validation. |
| Change element from optional to required | Old requests/responses omitting the element fail validation. | Golden messages omitting the element, tested on both sides. |
| Increase `maxLength` or `maxOccurs` | Permits larger payloads, yet old clients/gateways may reject oversized values/counts. | Old client schema validation and message size limits. |
| Decrease `maxLength`, `maxOccurs`, or narrow enum | Previously valid data gets rejected; usually a **breaking change**. | Test boundary values from the prior version. |
| Change `xs:int` → `xs:long` | Value range widens, yet generated Java API may change and old clients may fail on large values. | Java API diff, schema, and golden cases. |
| Change `xs:sequence` or element order | Payloads in old element order fail validation. | Test recorded XML from partner clients. |
| Change `targetNamespace` or root element name | Alters SOAP payload QName; breaks endpoint routing. | Check `@PayloadRoot`, WSDL, and live SOAP clients. |
| Rename operation, `soapAction`, or WSDL binding | XJC running on XSD alone **cannot detect this**. | WSDL diff, `SOAPAction`, and integration tests. |
| Change Java package in XJB | Can break Java APIs while XML QNames remain unchanged. | Generated source/API diff and client compilation. |
| Add mandatory SOAP Header/WS-Security | Old clients omit or fail to sign the header properly. | Security policy tests, SOAP Faults, and compatibility tests. |
| Change fault detail element/namespace | Clients misparse business SOAP Faults. | Test wire fault format and WSDL fault definitions. |

**Never slap on a blanket "backward compatible" label** based solely on change category. Identify *who sends*, *who receives*, *which schema validates*, and whether gateways/WS-Security sit in between.

### 10.3. XSD API Diff ≠ SOAP Contract Diff

If XJC reads only `orders-v1.xsd`, changing `soap:address` or `soapAction` in the WSDL **leaves JAXB classes unchanged**. Yet clients will still hit the wrong URL or be rejected by the binding.

For **contract-first** Spring-WS, version and diff at minimum:

- `*.xsd`, `*.xjb`, XML catalogs, and imported XSDs.
- `*.wsdl` if hand-maintained, including `types/message/portType/binding/service`.
- Security policies and SOAP Header rules (`mustUnderstand`, `actor/role`), signatures, and certificates when applicable.
- Non-XSD/WSDL constraints: message size limits, timeouts, TLS/mTLS, payload bounds, and SOAP Fault conventions.

## 11. Testing XML Before and After Code Regeneration

### 11.1. Golden XML Fixtures

Define a shared dataset agreed upon by all stakeholders. For `orders-v1.xsd`:

**`src/test/resources/contract/request-valid.xml`**

```xml
<ord:SubmitOrderRequest xmlns:ord="urn:example:orders:v1">
    <ord:orderId>ORD-000042</ord:orderId>
    <ord:amount>125.50</ord:amount>
</ord:SubmitOrderRequest>
```

**`src/test/resources/contract/request-invalid.xml`**

```xml
<ord:SubmitOrderRequest xmlns:ord="urn:example:orders:v1">
    <ord:orderId>ORD-42</ord:orderId>
    <ord:amount>125.50</ord:amount>
</ord:SubmitOrderRequest>
```

Include golden cases for optional elements, `xsi:nil`, namespaces, Unicode, decimals, timestamps, empty/max lists, and SOAP Faults. Never treat two XML documents differing only in prefixes or whitespace as different contracts if their **QNames and semantic values** match.

### 11.2. Validating Schemas with Standalone Tools

In environments with `xmllint`:

```bash
xmllint --noout --schema src/main/xsd/orders-v1.xsd \
  src/test/resources/contract/request-valid.xml

# Expected schema failure because orderId violates pattern:
xmllint --noout --schema src/main/xsd/orders-v1.xsd \
  src/test/resources/contract/request-invalid.xml
```

This tests the **XML payload**, not the entire SOAP Envelope. For full SOAP Envelopes, extract the payload or use a SOAP-aware validator at the appropriate layer.

### 11.3. Testing Marshalling/Unmarshalling Against the XSD

Assume XJC generated `SubmitOrderRequest` (from the global element with an anonymous complex type in the example) with proper JAXB root mapping. A JUnit test can verify round-tripping:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.io.File;
import java.io.StringReader;
import java.io.StringWriter;
import java.math.BigDecimal;
import jakarta.xml.bind.JAXBContext;
import jakarta.xml.bind.Marshaller;
import jakarta.xml.bind.Unmarshaller;
import javax.xml.XMLConstants;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import org.junit.jupiter.api.Test;
import com.example.orders.contract.v1.SubmitOrderRequest;

class JaxbContractTest {

    @Test
    void marshalAndUnmarshalWithSchema() throws Exception {
        Schema schema = SchemaFactory
                .newInstance(XMLConstants.W3C_XML_SCHEMA_NS_URI)
                .newSchema(new File("src/main/xsd/orders-v1.xsd"));

        SubmitOrderRequest request = new SubmitOrderRequest();
        request.setOrderId("ORD-000042");
        request.setAmount(new BigDecimal("125.50"));

        JAXBContext context = JAXBContext.newInstance(
                SubmitOrderRequest.class);

        Marshaller marshaller = context.createMarshaller();
        marshaller.setSchema(schema);

        StringWriter xml = new StringWriter();
        marshaller.marshal(request, xml);

        Unmarshaller unmarshaller = context.createUnmarshaller();
        unmarshaller.setSchema(schema);

        SubmitOrderRequest parsed = (SubmitOrderRequest)
                unmarshaller.unmarshal(new StringReader(xml.toString()));

        assertEquals("ORD-000042", parsed.getOrderId());
        assertEquals(new BigDecimal("125.50"), parsed.getAmount());
    }
}
```

**Conditions for running this example:**

- Generated classes and a Jakarta-compatible JAXB runtime are on the test classpath.
- XJC generated `SubmitOrderRequest` as a valid root JAXB element; if XJC emitted `JAXBElement<T>` via `ObjectFactory`, call the factory and unwrap accordingly.
- `orders-v1.xsd` exists at the test path; in multi-module projects, use a classpath resource or explicitly configured path.
- `SchemaFactory` loads a **trusted** schema and is secured if external imports exist. Never pass untrusted XSDs that trigger arbitrary resource fetching.

The key step is calling **`setSchema(schema)`** on the marshaller/unmarshaller to **enforce validation**. Simply constructing `JAXBContext` and succeeding at unmarshalling does not enforce `xs:pattern`/`maxLength` facets.

### 11.4. Negative Tests and QName Mapping Checks

Add tests verifying:

- `ORD-000042` succeeds; `ORD-42` is rejected by schema validation.
- A request missing `orderId` fails XSD validation.
- A request with a namespace other than `urn:example:orders:v1` is not matched as the same payload QName.
- Marshalled XML has global root `SubmitOrderRequest` in the right namespace—do not merely assert the Java class is named `SubmitOrderRequest`.
- If `xsi:nil` and `minOccurs=0` exist, test **absent**, **empty**, and **nil** distinctly against the XSD.
- For `xs:decimal`, validate data and business rules using `BigDecimal`; do not rely solely on decimal string comparison in XML.

## 12. Verifying the SOAP Contract Through Spring Web Services

Generated JAXB classes are only one layer of integration. Example endpoint:

```java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

import com.example.orders.contract.v1.SubmitOrderRequest;
import com.example.orders.contract.v1.SubmitOrderResponse;

@Endpoint
public class OrderEndpoint {
    private static final String NS = "urn:example:orders:v1";

    @PayloadRoot(namespace = NS, localPart = "SubmitOrderRequest")
    @ResponsePayload
    public SubmitOrderResponse submit(
            @RequestPayload SubmitOrderRequest request) {

        // Invoke business logic, authorization, and idempotency at proper layers.
        SubmitOrderResponse response = new SubmitOrderResponse();
        response.setAccepted(true);
        return response;
    }
}
```

This example assumes JAXB adapters/marshallers and Spring-WS endpoint wiring are already configured; it is **not a runnable standalone Spring Boot project on its own**.

Verify in practice:

1. **WSDL/XSD:** Which contract, namespace, and schema did the client generate requests from?
2. **SOAP Body QName:** Does `@PayloadRoot` match `{urn:example:orders:v1}SubmitOrderRequest`?
3. **JAXB:** Do request/response classes match the right package, annotations, and schema?
4. **Validation:** When strict contracts apply, enable payload XSD validation; JAXB does not replace all schema rules.
5. **SOAP Faults:** Do invalid requests, business errors, or missing mandatory SOAP Headers return the right version/binding Faults and details?
6. **WS-Security:** Are tokens, signatures, timestamps, certificates, and signed parts verified per policy?
7. **SOAP client:** Test over HTTP/TLS, including `SOAPAction` (for SOAP 1.1) and actual client interceptors/configs.

### 12.1. Why Not Test Only the Java Method?

A unit test invoking `new OrderEndpoint().submit(request)` directly skips:

- XML parsing and namespace verification.
- JAXB marshalling/unmarshalling against the XSD.
- SOAP Envelope/Header/Body, `mustUnderstand`, and `actor/role`.
- HTTP `Content-Type`, `SOAPAction`, and endpoint routing.
- XML security interceptors, WS-Security, certificates, and timestamps.
- SOAP Faults, fault details, and actual wire messages crossing clients/gateways.

Therefore, write **contract-level/integration tests** using Spring-WS test support, real SOAP clients, or partner tools. "Reproducible code regeneration" is complete only when both **generated sources** and **wire behavior** are verified—not merely when sources compile.

## 13. Controlling Compatibility When Contracts Change

Suppose a partner proposes adding an optional `customerReference` field at the end of `SubmitOrderRequest`:

```xml
<xs:element name="customerReference"
            type="xs:string"
            minOccurs="0"/>
```

Execute a **controlled change**:

1. **Confirm requirements:** Who sends the new field? Can older clients or servers encounter new messages? Are length/pattern facets needed?
2. **Edit source XSD:** Keep the namespace intact and place it correctly in `xs:sequence`. Follow the schema's versioning policy if defined.
3. **Regenerate JAXB:** Use the **same pinned compiler/toolchain**, never editing Java classes by hand. Inspect new getters/setters.
4. **Diff Java API:** Do new getters/setters affect SDK source/binary compatibility?
5. **Compare schemas:** Will older clients accept requests/responses with the new element? If new clients omit it, older servers can usually still handle old-style requests.
6. **Verify XSD and golden XML:** Test both old requests (without the field) and new requests (with the field).
7. **Verify SOAP runtime:** Confirm Spring-WS `@PayloadRoot`, published WSDL `types`, and SOAP client compatibility.
8. **Review and release:** Document the change, directional impact, rollout plan, and fallback if client and server do not upgrade simultaneously.

**An "optional" label does not guarantee bidirectional backward compatibility.** A newer server usually accepts older requests omitting the field, yet an older server validating against the old XSD can reject newer requests containing an unfamiliar element.

### 13.1. When Does a Schema Change Require a New Version?

Consider bumping the **namespace/WSDL/endpoint version** when:

- Renaming a SOAP Body global element or its namespace.
- Removing or altering required elements such that old clients become invalid.
- Narrowing types, value ranges, enumerations, or element cardinalities.
- Changing SOAP bindings, `SOAPAction`, fault details, or security policies in ways older clients cannot support.
- Making changes that cannot roll out safely with compatibility shims or transition windows.

Not every edit requires a new namespace, yet you must follow a **consistent versioning policy** and conformance suite. Some teams deploy a new endpoint for v2; others run two XSDs/portTypes side by side during migration.

## 14. Managing Generated Code in Multi-Module Architectures

In large systems, schemas may be split across modules:

```text
common-contract/
  common-v1.xsd
  -> com.example.common.contract.v1.*

order-contract/
  orders-v1.xsd (imports common-v1.xsd)
  -> com.example.orders.contract.v1.*

order-service/
  Spring-WS @Endpoint, JAXB runtime, WS-Security

order-client/
  WebServiceTemplate or other SOAP client
```

If both `common-contract` and `order-contract` regenerate **the same global types** into different packages, duplicate models or marshalling/serialization mismatches arise. Establish clearly:

- Which module **owns** each schema/package.
- Which module is allowed to generate Java classes from which schema.
- Whether to use **JAXB episode files** so downstream XJC binds against upstream generated classes.
- How dependencies and episode files are versioned alongside the contract.
- How XSD imports resolve via internal artifacts or offline catalogs.

**Episode files** let XJC reuse mappings from schemas already compiled in an upstream module, avoiding redundant regeneration. However, episode files are also version-pinned inputs that must be tested; an episode from an older schema can cause newly generated code to reference mismatched classes.

For smaller systems, avoid multi-module episode setups unless truly necessary. A simpler layout with one root XSD and one XJC execution is far easier to reproduce and review.

## 15. Securing the Code Generation Supply Chain

XJC typically runs in CI with access to source code, dependency caches, and sometimes build environment variables. Reproducibility therefore ties into security:

- Accept XSD/XJB/WSDL only from approved sources. They are **tool inputs**, not inert text regardless of content.
- Block or govern external XML imports via XML catalogs and allowlists, avoiding arbitrary network fetches.
- Never enable external entity resolution indiscriminately; configure parser limits per tool guidelines.
- Pin plugin versions, XJC extensions, and dependency repositories; avoid floating version ranges or snapshot plugins in release builds.
- Never log repository passwords, tokens, private keys, or keystores while debugging generation.
- Run CI with least privilege and verify source artifacts pulled from dependency repositories.
- Test generated code and contracts before releasing artifacts to SOAP clients.

These measures **do not replace** WS-Security on SOAP messages. They protect the **build pipeline**; WS-Security, TLS, and certificates protect **runtime communication**.

## 16. Troubleshooting Common Errors During JAXB Regeneration

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `No schemas found` or 0 classes generated | Wrong `sources`, missing file, or exclude pattern. | Verify exact XSD paths and enable `failOnNoSchemas`. |
| `Unable to parse input schema` | Malformed/invalid XSD, missing import, or wrong namespace. | Validate XSD standalone; check catalog, QNames, and `schemaLocation`. |
| `Cannot resolve the name ... to a(n) 'type definition'` | Missing import or wrong namespace prefix on type. | Check `xs:import`/`xs:include` and global type QNames. |
| `Two declarations cause a collision in the ObjectFactory` | XSD or binding creates duplicate Java identifiers. | Inspect schema/package/bindings; do not blindly enable auto-name-resolution and skip review. |
| Generated Java still uses `javax.xml.bind` | Legacy XJC or XJB version. | Choose a Jakarta-compatible generator, update XJB, and clean-regenerate. |
| Compile fails finding `jakarta.xml.bind` | Missing matching JAXB API on compile classpath or wrong BOM. | Check dependency management and generated imports. |
| `JAXBException: Implementation of Jakarta XML Binding-API has not been found` | API present without runtime provider. | Ensure JAXB runtime implementation is on the runtime classpath. |
| `unexpected element (uri:..., local:...)` | Wrong payload QName, stale generated class, root mapping, or package namespace. | Compare actual XML with XSD/WSDL; inspect `@XmlRootElement`/`ObjectFactory`. |
| Deleted element's old class lingers | Output directory was not cleaned, or multiple executions overlap. | Clean generation and isolate output directories. |
| Source diff shows timestamps despite unchanged schema | XJC emitted generated-at headers. | Enable `noGeneratedHeaderComments`, pin toolchain, and recheck. |
| Package changes on another machine | XJB omitted from task, `packageName` overridden, or plugin version differs. | Version XJB and compare effective CLI arguments. |
| CI stays green despite contract-breaking XSD change | Tests check only compilation/generated sources without schema/compatibility checks. | Add XSD validation, golden XML, legacy client tests, and WSDL checks. |
| SOAP endpoint misses `@PayloadRoot` | XML namespace or local name shifted after regeneration. | Compare payload QName and endpoint annotation. |
| SOAP client hits `SOAPAction`/Fault errors | WSDL binding/fault changed without XJC from XSD detecting it. | Diff WSDL and test live SOAP requests/Faults over HTTP. |

**Systematic debugging:** confirm the XSD/XJB/WSDL commit and toolchain first, check input/import paths, clean-regenerate, diff outputs, and only then examine runtime JAXB/SOAP logs. Never hand-edit generated Java to mask the root cause.

## 17. Recommended CI Workflow for Contract Changes

A pull request modifying XSDs or codegen config should pass these gates:

```mermaid
flowchart TD
    P[PR changes XSD / XJB / WSDL] --> V[Schema parsing and validation]
    V --> X[Clean JAXB generation with pinned toolchain]
    X --> D[Compare generated sources/API vs. baseline]
    D --> R[Marshal/unmarshal + golden XML + negative tests]
    R --> W[Spring-WS SOAP request/response/Fault tests]
    W --> S[WS-Security / TLS / interop tests where applicable]
    S --> C{Contract change reviewed?}
    C -->|Not yet| H[Finalize compatibility notes / versioning]
    H --> C
    C -->|Approved| M[Merge and release per process]
```

CI diagnostic outcomes:

- **Non-reproducible generation:** bug in plugin, toolchain, inputs, config, or timestamps; resolve before evaluating compatibility.
- **XSD changed, generated Java unchanged:** still requires XSD and data validation review; never label "no contract change."
- **Generated Java changed, XSD unchanged:** check XJB, plugin, JDK, or dependencies for breaking Java API changes.
- **Both schema and Java changed:** verify directional client/server compatibility, SOAP wire format, and rollout plan.
- **WSDL or security policy changed:** add SOAP operation/binding/header/fault tests even when JAXB is unchanged.

Include a concise PR summary covering: **changed inputs**, **impacted Java APIs**, **XML/WSDL wire changes**, **affected clients**, **tests executed**, and **versioning decision**.

## 18. Practice Exercises and Answers

### Exercise 1 — Distinguishing Two Kinds of Drift

Two XJC runs on the **exact same commit** produce `ObjectFactory.java` files differing only in a generation date/time comment. What kind of drift is this? Should you edit the XSD?

**Answer:** This is **generation drift** caused by timestamped output, not an XSD semantic change. Pin compiler settings, enable timestamp-suppression options such as `noGeneratedHeaderComments`, and clean-regenerate. Do not alter the XSD contract just to silence diff noise.

### Exercise 2 — XSD Changed While Java Stayed Identical

Changing `<xs:maxLength value="40"/>` to `<xs:maxLength value="20"/>` on an `xs:string` field leaves the generated property as `String`. Is it safe to merge because "the code didn't change"?

**Answer:** No. The contract **narrowed** allowed values; legacy clients sending 21–40 character strings will fail XSD validation. Evaluate breaking impacts, update golden cases, and apply versioning policies.

### Exercise 3 — XJB Changing the Java API

A teammate changes `jaxb:package` from `com.example.orders.contract.v1` to `com.example.orders.model.v1` while keeping `targetNamespace` and the XSD intact. What is the main impact?

**Answer:** Generated Java packages and imports change, breaking source/binary compatibility for consuming Java modules. The XML namespace does not change automatically with the Java package. Recompile clients, test wire payloads, and review it as a Java API change.

### Exercise 4 — Build Cache Masking Stale Generated Code

CI runs a Gradle `generateJaxb` task that forgot to declare `bindings.xjb` as an input; editing XJB causes CI to reuse cached output. Why?

**Answer:** Task input declarations are incomplete. The build cache treats the build as up-to-date even though Java mappings should change. Declare all inputs (XSD, XJB, catalogs, toolchain/options) and run controlled clean regeneration checks.

### Exercise 5 — Is an Optional Schema Element Always Safe?

A new server adds optional request element `customerReference minOccurs="0"`. Old clients omit it, while new clients send it. Is this fully bidirectional-compatible?

**Answer:** No. The new server normally accepts old requests omitting the field; however, **an older server validating against the old XSD** can reject new requests carrying an unfamiliar element. Test both directions and plan the rollout.

### Exercise 6 — Generated Code Is Right, Yet the SOAP Client Fails

XJC generates `SubmitOrderRequest` accurately from XSD, yet the client sends an outdated `SOAPAction` and hits routing errors after a WSDL update. Why did checking generated code miss this?

**Answer:** `SOAPAction` belongs to **WSDL binding/transport**, not the XSD data model. XJC running on XSD cannot detect `SOAPAction` changes. Diff the WSDL, send live SOAP requests, and test Spring-WS/gateway routing.

### Exercise 7 — Generated Class Lacks `@XmlRootElement`

A client instantiates a generated type and calls `marshaller.marshal(instance, writer)`, failing because the type is not known as a root element. Should you manually add the annotation to generated code?

**Answer:** No. Check whether the schema uses a global element with a named type and whether `ObjectFactory` provides a `JAXBElement<T>` factory method. Marshal the wrapper from `ObjectFactory` or adjust the schema/binding cleanly; never hand-edit generated output.

### Exercise 8 — Importing Schemas from the Internet

Yesterday's build passed; today the exact same commit fails because `common-v1.xsd` on the Internet changed its URL path. How do you prevent this?

**Answer:** Store the approved schema version in source control or a versioned artifact, configure an offline XML catalog, and pin dependencies/checksums. Builds must never rely on downloading mutable remote content.

## 19. Checklist Before Accepting a Contract Change

- [ ] XSD, WSDL, XJB, XML catalogs, and imported schemas all have explicit sources and versions.
- [ ] JDK, Maven/Gradle Wrapper, XJC plugins, and XJC extensions are pinned or governed by explicit version policies.
- [ ] Generated sources go into a dedicated directory; XJC-generated code is never edited directly.
- [ ] Clean generation removes stale classes; no two executions overwrite each other's outputs.
- [ ] Encoding, locale, timestamp headers, and line endings are controlled for reliable output diffs.
- [ ] Regenerating identical inputs in standard CI yields deterministic output or documented differences.
- [ ] Java compilation and JAXB runtime belong to the same `jakarta.xml.bind`/`javax.xml.bind` generation.
- [ ] Schema validation is enabled in tests and/or runtime when mandated by the contract, rather than relying on unmarshalling alone.
- [ ] XSD/WSDL diffs are reviewed **separately** from generated Java diffs.
- [ ] Boundary shifts, `minOccurs/maxOccurs`, enumerations, namespaces, and element ordering were checked.
- [ ] Old/new golden XML, negative tests, SOAP request/response, and Fault tests exist.
- [ ] Backward/forward compatibility was evaluated by **communication direction** and legacy client/server validation behavior.
- [ ] If WS-Security is used: headers, signed parts, certificates, timestamps, verification failures, and XML security were tested.
- [ ] PR documents contract impact, generated API impact, and versioning/rollout strategy.
- [ ] Release happens only after conformance tests and contract reviews pass.

## 20. References

Resources to cross-check configurations and concepts when implementing real projects:

1. [MojoHaus JAXB-2 Maven Plugin — XJC goal](https://www.mojohaus.org/jaxb2-maven-plugin/xjc-mojo.html) — parameters `sources`, `xjbSources`, `clearOutputDir`, `noGeneratedHeaderComments`, `catalog`.
2. [MojoHaus JAXB-2 Maven Plugin — Basic XJC Examples](https://www.mojohaus.org/jaxb2-maven-plugin/Documentation/v2.3.1/example_xjc_basic.html) — schema, binding, and output examples; verify version compatibility when consulting older doc paths.
3. [Jakarta XML Binding 4.0 Specification](https://jakarta.ee/specifications/xml-binding/4.0/) — defines XML and Java mapping rules.
4. [Jakarta XML Binding API — XmlSchema](https://jakarta.ee/specifications/xml-binding/4.0/apidocs/jakarta.xml.bind/jakarta/xml/bind/annotation/xmlschema) — mapping Java packages to XML namespaces.
5. [Spring Web Services Reference](https://docs.spring.io/spring-ws/reference/) — `WebServiceTemplate`, SOAP endpoints, payload mapping, interceptors, and WS-Security.
6. [Spring Boot Reference — Web Services](https://docs.spring.io/spring-boot/reference/io/webservices.html) — starters and WSDL/XSD publication on your Boot branch.
7. [W3C XML Schema Part 1](https://www.w3.org/TR/xmlschema-1/) and [W3C XML Schema Part 2](https://www.w3.org/TR/xmlschema-2/) — schema structure and datatype facets.

Documentation and XJC versions in this lesson were verified as of **2026-11-27**. When your project uses a different version, verify Java, Jakarta, and plugin parameter support against your chosen version.

## Key Takeaways

**Reproducible JAXB regeneration** begins by managing **XSD/XJB/imports** as contract sources, pinning tool and JDK versions, generating into a dedicated build folder, cleaning outputs, and diffing results from identical inputs.

**Checking contract changes** requires far more than diffing generated Java: inspect **XSD/WSDL**, validate XML schemas, compare Java APIs, run marshal/unmarshal checks, and test live SOAP behavior with **Spring Web Services**, including payload QNames, SOAP Faults, interceptors, and WS-Security policies where applicable. Only when both **deterministic builds** and **compatible wire communication** are proven is a JAXB update safe for enterprise integration.
