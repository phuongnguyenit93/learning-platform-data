# Organizing Mapper XML in Packaged Resources

## Lesson Objectives

Mapper XML only takes effect when MyBatis can actually read it at runtime. Seeing a file open in an IDE window does not guarantee that the file is inside the JAR, nor that the active configuration points to the right path inside the artifact.

In the **Mapper** chapter of the **MYBATIS** module, this lesson guides organizing XML resources from source tree to packaged application. Proper setup enables Java applications to write SQL proactively and maintain consistent parameter and result mappings across environments. This is also the operational foundation for `resultMap`, dynamic SQL, `TypeHandler`, transactions, caching, batching, and Spring Boot integration.

After this lesson, you will be able to:

- Distinguish source paths, classpath resource paths, and locations inside a JAR.
- Choose a manageable way to organize Mapper XML files.
- Register resources properly in plain MyBatis or Spring integration mechanisms.
- Avoid missing XML, unintended content alteration, and resource conflicts during builds.
- Inspect the final artifact and diagnose "works in IDE only" issues.

## 1. Three Path Layers to Distinguish

Suppose the source tree contains:

```text
src/main/resources/mybatis/shop/catalog/ProductMapper.xml
```

The resource path for MyBatis to read from the classpath is:

```text
mybatis/shop/catalog/ProductMapper.xml
```

In a standard application JAR, the corresponding entry can be:

```text
mybatis/shop/catalog/ProductMapper.xml
```

`src/main/resources` is the source directory processed by the build tool. It does not become a required prefix in resource names when running the application.

| Path Type | Example | Used By |
| --- | --- | --- |
| Source | `src/main/resources/mybatis/shop/catalog/ProductMapper.xml` | Developers, IDEs, and build tools |
| Classpath resource | `mybatis/shop/catalog/ProductMapper.xml` | MyBatis or class loader at runtime |
| Standard JAR entry | `mybatis/shop/catalog/ProductMapper.xml` | Internal layout of standard library/app JARs |
| Entry in Spring Boot executable JAR | `BOOT-INF/classes/mybatis/shop/catalog/ProductMapper.xml` | Packaging layout specific to executable JARs |

In the Spring Boot case in the last row, the application still normally requests the resource using the classpath name `mybatis/shop/catalog/ProductMapper.xml`. Do not prepend `BOOT-INF/classes` to Mapper configuration just because you saw that prefix when inspecting the JAR.

## 2. Flow from Source to MyBatis

```mermaid
flowchart TD
    A[Mapper XML in source resources] --> B[Resource processing step]
    B --> C[Build output directory]
    C --> D[JAR or deployment artifact]
    D --> E[Runtime classpath and class loader]
    E --> F[Mapper loading configuration]
    F --> G[Mapped statements in Configuration]
    G --> H[Mapper calls execute SQL]
```

Failures can happen at any link:

- Source file placed outside the built resource directories.
- Build rules exclude XML or alter directory layout.
- The deployed artifact is not the artifact just inspected.
- A library containing Mappers is absent from the runtime classpath.
- Mapper loading configuration points to the wrong resource name.
- XML is read, yet namespace or ID does not match the interface.

Hence, "having an XML file" and "having statements in MyBatis" are two different things. The resource must pass through the entire chain before becoming a callable statement.

## 3. Two Common Ways to Organize Mapper XML

### 3.1. Dedicated Resource Directory

Example:

```text
src/main/java/
  vn/example/shop/catalog/Product.java
  vn/example/shop/catalog/ProductMapper.java

src/main/resources/
  mybatis-config.xml
  mybatis/shop/catalog/ProductMapper.xml
  mybatis/shop/inventory/StockMapper.xml
```

The advantage is centralizing SQL in a dedicated resource area, grouped by domain. This works well when registering individual resources or using Spring's path-pattern loader.

With plain MyBatis, declare explicit resource names:

```xml
<mappers>
    <mapper resource="mybatis/shop/catalog/ProductMapper.xml" />
    <mapper resource="mybatis/shop/inventory/StockMapper.xml" />
</mappers>
```

This is an example configuration assuming both resources exist. If the application only has `ProductMapper`, register only that resource; do not leave references to uncreated XML files.

### 3.2. Matching the Interface Package Path

Another layout:

```text
src/main/java/
  vn/example/shop/catalog/ProductMapper.java

src/main/resources/
  vn/example/shop/catalog/ProductMapper.xml
```

The interface has the fully qualified name:

```text
vn.example.shop.catalog.ProductMapper
```

The XML has the convention classpath name:

```text
vn/example/shop/catalog/ProductMapper.xml
```

When registering an interface, MyBatis has a mechanism to search for the matching XML at the path derived from the interface name. This is one reason this layout is convenient for class-based configuration or Mapper package scanning.

You do not need to place XML beside `.java` files inside `src/main/java` to achieve that relationship. Both files can live in separate source trees and land at aligned classpath locations after the build.

### 3.3. Choosing Based on Resource Loading Strategy

| Organization Style | Suitable Loading Approach | What Must Stay Aligned |
| --- | --- | --- |
| `mybatis/shop/...` | Explicit resource or integration resolver | Configuration matches resource path |
| Interface package path | Register interface with convention XML, or explicit resource | XML filename and package path match interface |

No single style is mandatory for every project. What matters is that the team understands the loading mechanism and avoids mixing conventions where some Mappers are only found by the IDE.

## 4. Example of a Cleanly Packaged Mapper

The main example in this lesson uses a dedicated resource path:

```text
mybatis/shop/catalog/ProductMapper.xml
```

### 4.1. Java Contract

```java
package vn.example.shop.catalog;

import org.apache.ibatis.annotations.Param;

public interface ProductMapper {
    Product findById(@Param("id") long id);
}
```

Result object:

```java
package vn.example.shop.catalog;

public class Product {
    private Long id;
    private String name;

    public Product() {
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }
}
```

### 4.2. XML Content

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="vn.example.shop.catalog.ProductMapper">
    <resultMap id="productResult" type="vn.example.shop.catalog.Product">
        <id property="id" column="id" />
        <result property="name" column="name" />
    </resultMap>

    <select id="findById" resultMap="productResult">
        SELECT id, name
        FROM product
        WHERE id = #{id}
    </select>
</mapper>
```

The namespace uses the fully qualified name of the interface, not the `mybatis/shop/catalog` path. The statement's full ID is:

```text
vn.example.shop.catalog.ProductMapper.findById
```

If you move the XML to a different folder, the namespace can stay the same. Only when renaming or moving the interface package must the namespace binding be updated accordingly.

### 4.3. Registering in Plain MyBatis

In `mybatis-config.xml` that already has data source and transaction configuration, add:

```xml
<mappers>
    <mapper resource="mybatis/shop/catalog/ProductMapper.xml" />
</mappers>
```

The builder reads the config file from the classpath:

```java
try (Reader reader = Resources.getResourceAsReader("mybatis-config.xml")) {
    SqlSessionFactory factory = new SqlSessionFactoryBuilder().build(reader);
    // Pass factory to the application lifecycle manager.
}
```

Types are imported from `java.io`, `org.apache.ibatis.io`, and `org.apache.ibatis.session`. The factory is normally created during bootstrap and reused; the reader can be closed once configuration has been read.

Do not write the resource as `src/main/resources/mybatis/shop/catalog/ProductMapper.xml`. That is a source location, not the resource name exposed by a standard artifact.

## 5. Plain MyBatis Does Not Understand Arbitrary Path Patterns

### 5.1. Resource Is a Specific Resource Name

In plain MyBatis XML configuration:

```xml
<mapper resource="mybatis/shop/catalog/ProductMapper.xml" />
```

The `resource` attribute is not a general wildcard-expansion mechanism like Spring's. Do not assume you can write:

```xml
<!-- Do not treat this as a valid plain MyBatis scanning pattern. -->
<mapper resource="classpath*:mybatis/**/*.xml" />
```

To load multiple XML files in plain MyBatis, list each resource or use an appropriate application-level registration mechanism. Do not take syntax from one framework and place it into an attribute of another framework that expects an exact resource name.

### 5.2. Package Scanning Does Not Replace Arbitrary XML Scanning

Registering:

```xml
<mappers>
    <package name="vn.example.shop.catalog" />
</mappers>
```

discovers Mapper interfaces via the package registration mechanism. When SQL lives in XML, that XML must be loaded by convention or another registration mechanism.

An XML file at `mybatis/shop/catalog/ProductMapper.xml` does not become co-located with interface `vn.example.shop.catalog.ProductMapper` just because both contain the word `catalog`.

### 5.3. Pick One Easy-to-Trace Registration Path

Do not register the same Mapper simultaneously via `resource`, `class`, package scan, and multiple scanners just to "be sure it loads." MyBatis tracks certain already-read resources, yet overlapping registration paths still obscure configuration and can cause duplicate statement definitions.

Maintain one primary configuration source for loading XML; add another path only with clear intent and after verifying how they interact.

## 6. How Resources Flow Through the Build Step

### 6.1. Standard Resources Directory

In typical Java layouts, `src/main/resources` is processed as main resources. Common output locations:

| Tool / Layout | Common Resource Output Location |
| --- | --- |
| Standard Maven | `target/classes/mybatis/shop/catalog/ProductMapper.xml` |
| Standard Gradle Java plugin | `build/resources/main/mybatis/shop/catalog/ProductMapper.xml` |

These are common default paths for those layouts, not a guarantee every project keeps defaults. When custom source sets, tasks, or packaging plugins exist, inspect the actual build configuration.

Java files are compiled to `.class`; XML files are copied as resources. An XML file is not automatically included in a JAR just because it sits next to a `.java` file compiled by the compiler.

### 6.2. Avoid Placing XML Outside Resource Roots Without Configuration

A common mistake is:

```text
src/main/java/vn/example/shop/catalog/ProductMapper.java
src/main/java/vn/example/shop/catalog/ProductMapper.xml
```

An IDE might support or be configured to copy XML from this location, while CI builds do not. As a result, the app runs in the IDE while the built artifact lacks the Mapper.

The straightforward fix is moving XML into `src/main/resources` at the desired path. If a project strictly requires another layout, configure a dedicated resource root with explicit include rules and verify the final artifact.

Do not arbitrarily mark all of Java source as resources, as that can pull undeployable files into the artifact. The goal is packaging the right XML, not copying all source contents.

### 6.3. Includes, Excludes, and Profiles Can Drop XML

Check for customizations such as:

- Including only `*.properties`, thereby skipping `*.xml`.
- Excluding an overly broad directory containing Mappers.
- Overriding the resource directory list and forgetting the default directory.
- A dev-only profile adding the XML directory.
- A packaging task taking compiled classes while omitting processed resources.
- Minimization or shading steps stripping needed resources.

When diagnosing, inspect both the resource-processing output and the final artifact. Finding XML in intermediate build output does not prove packaging or deployment preserved it.

## 7. Preserving Mapper Content Through Resource Processing

### 7.1. Resource Filtering Can Collide with MyBatis Syntax

A Mapper can contain:

```xml
FROM ${app.schema}.product
WHERE id = #{id}
```

`${app.schema}` may be designed for MyBatis to substitute from properties when loading configuration. A build tool's resource filter can also recognize the same `${...}` syntax.

If the build substitutes it first, the artifact may end up with a hardcoded schema the team never intended. For a `${sortColumn}` used in dynamic SQL, unintended text substitution can also make runtime behavior diverge from source.

Therefore, clarify **which layer is allowed to substitute each placeholder type**: the build tool, MyBatis, or a runtime configuration mechanism. Do not let multiple layers rewrite the same expression without a clear convention.

### 7.2. Example Maven Configuration Without Filtering

In a minimal build configuration aiming to keep resources untouched:

```xml
<build>
    <resources>
        <resource>
            <directory>src/main/resources</directory>
            <filtering>false</filtering>
        </resource>
    </resources>
</build>
```

This snippet illustrates disabling filtering for the entire resources directory. If the project needs filtering for other resource types, structure resource sets and include/exclude patterns so Mapper XML remains intact without breaking those other resources.

This is an illustrative snippet to apply where suitable, not an instruction to replace your existing build configuration with this minimal block.

### 7.3. With Gradle and Other Pipelines

When using resource processing steps like `processResources`, inspect any variable expansion, string replacement, or content filtering added. Do not apply an `expand` operation to every file if Mappers must keep `${...}` intact for runtime processing.

After building, compare XML content inside the artifact against source around placeholders, encoding, and special XML characters. Do not check only whether the filename exists.

Never inject deployment passwords into Mappers via filtering. Mappers should hold SQL structure, while connection details and secrets belong in the application's proper configuration mechanism.

## 8. Loading Resources When Integrating Spring Boot

### 8.1. Separate Interface Scanning from XML Loading

In an application integrating MyBatis with Spring Boot, two related tasks occur:

1. Registering Mapper interfaces so proxies can be injected into services.
2. Loading XML so statements exist in the corresponding factory configuration.

Successful interface scanning does not prove XML files in arbitrary directories were found. Conversely, existing XML resources do not automatically prove Mapper proxies use the right factory.

### 8.2. Example Path Pattern in the Integration Layer

When using the integration layer that provides the corresponding property, you can configure in properties format:

```properties
mybatis.mapper-locations=classpath*:/mybatis/shop/**/*.xml
```

This pattern belongs to Spring and MyBatis integration's resource resolver, unlike plain MyBatis's `resource` attribute.

`classpath*:` is used when matching resources across multiple classpath locations, including dependency JARs. `classpath:` and `classpath*:` are not freely interchangeable in every situation, especially with wildcards and multiple JARs.

Keeping a specific root directory such as `mybatis/shop/` limits the search scope and reduces the risk of loading unintended XML files not belonging to the application. Do not scan `**/*.xml` globally just to cover all Mappers.

### 8.3. When Creating Factories Manually

If an application configures factories manually or uses multiple data sources, do not assume an auto-configuration property controls manually created factories. Each factory must load the right XML set and attach the right Mappers.

An XML statement loaded into factory A does not help a Mapper proxy belonging to factory B locate its statement. When debugging, inspect both resource paths and the Mapper–factory–DataSource linkage.

## 9. Standard JARs, Executable JARs, and Dependency Libraries

### 9.1. Standard JAR

A library artifact might contain:

```text
vn/example/shop/catalog/ProductMapper.class
vn/example/shop/catalog/Product.class
mybatis/shop/catalog/ProductMapper.xml
```

If that library is on the runtime classpath, resources can be read using an appropriate class loader. Seeing the library at compile time is insufficient if dependency scope leaves it absent at runtime.

### 9.2. Spring Boot Executable JAR

The artifact might look like:

```text
BOOT-INF/classes/vn/example/shop/catalog/ProductMapper.class
BOOT-INF/classes/mybatis/shop/catalog/ProductMapper.xml
BOOT-INF/lib/catalog-library.jar
```

XML from a dependency library may live inside that library's own JAR under `BOOT-INF/lib`, not as a direct top-level entry in the outer artifact.

Hence, listing only outer entries and not seeing an XML file is not proof that a dependency Mapper is missing. Inspect the library containing the resource and how the runtime resolver reads it.

### 9.3. Do Not Assume Resources Are Files

Code like this may work only when resources sit on the filesystem:

```java
File file = new File("src/main/resources/mybatis/shop/catalog/ProductMapper.xml");
```

After packaging, XML can live inside a JAR or nested JAR structure. Use resource APIs such as `Resources.getResourceAsStream`, `getResourceAsReader`, or framework resolvers instead of requiring a physical file path.

Resource URLs also cannot always be converted directly into a `Path`. URL schemes and structures depend on packaging; reading as a stream is generally appropriate when the goal is loading XML content.

## 10. Avoiding Resource and Statement Conflicts

### 10.1. Two JARs Sharing a Resource Path

If multiple dependencies both contain:

```text
mybatis/ProductMapper.xml
```

loading a single resource by name can depend on class loader behavior and classpath order. With a multi-location resolver, both may be discovered and cause content or statement conflicts.

Reduce risk using a prefix expressing application/library and domain scope:

```text
mybatis/shop/catalog/ProductMapper.xml
mybatis/accounting/invoice/InvoiceMapper.xml
```

Distinct classpath paths still require non-colliding namespaces and full IDs. Two resources at different paths both defining `vn.example.shop.catalog.ProductMapper.findById` do not automatically become two selectable SQL variants.

### 10.2. Shading or Package Relocation Requires Checking XML

If packaging relocates Java class packages, namespace strings, type names inside `resultMap`, and fully qualified references inside XML must still match. Do not assume bytecode relocation tools rewrite every string inside resources according to MyBatis rules.

### 10.3. Test Resources Can Mask Main Bugs

For example, having the same resource name in both:

```text
src/main/resources/mybatis/shop/catalog/ProductMapper.xml
src/test/resources/mybatis/shop/catalog/ProductMapper.xml
```

Depending on the test runtime classpath, test resources may take precedence or introduce multiple candidates. Passing tests then does not guarantee the released XML works.

Place test fixtures under distinct paths unless overriding intentionally. When overriding intentionally, include an additional verification step against the main artifact and real runtime configuration.

## 11. Verifying Packaged Resources

### 11.1. Inspecting JAR Entries

You can use the JDK `jar` tool to list artifact contents after building:

```text
jar tf application.jar
```

This is an illustrative command; point it to the actual artifact in your practice project. Check XML paths per JAR layout, and inspect dependency libraries if Mappers reside in dependencies.

Do not treat seeing XML in source or stale build directories as proof for the deployed artifact. Artifact name, version, and contents must match the run under inspection.

### 11.2. Checking via Resource API at Runtime

A minimal check with MyBatis:

```java
String resource = "mybatis/shop/catalog/ProductMapper.xml";

try (InputStream input = Resources.getResourceAsStream(resource)) {
    if (input.read() == -1) {
        throw new IllegalStateException("Mapper XML is empty");
    }
}
```

Imports are `java.io.InputStream` and `org.apache.ibatis.io.Resources`; the enclosing method must handle `IOException`. If the resource cannot be opened, inspect classpath and artifact before investigating SQL.

This snippet only confirms a non-empty resource can be read. It does not confirm valid XML, registered statements, or correct SQL execution.

### 11.3. Detecting Duplicate Resource Names

You can use the application-appropriate class loader to list URLs matching a name:

```java
ClassLoader loader = Thread.currentThread().getContextClassLoader();
if (loader == null) {
    loader = ProductMapper.class.getClassLoader();
}

Enumeration<URL> locations = loader.getResources(
    "mybatis/shop/catalog/ProductMapper.xml"
);

while (locations.hasMoreElements()) {
    System.out.println(locations.nextElement());
}
```

This snippet uses `java.net.URL`, `java.util.Enumeration`, and handles `IOException` in the enclosing method. In runtimes with specialized class loaders, select the actual loader/resolver the application uses so diagnostic output is meaningful.

If multiple locations appear, identify which artifact each copy comes from. Do not fix it by relying on arbitrary classpath ordering for one copy to "win."

### 11.4. Checking Mapped Statements and Running a Query

After the factory is built:

```java
boolean registered = factory.getConfiguration().hasStatement(
    "vn.example.shop.catalog.ProductMapper.findById"
);
if (!registered) {
    throw new IllegalStateException("Statement findById is not registered");
}
```

Next, invoke the Mapper with sample data in a test DB and verify results. These checks form a chain of evidence:

```text
Entry exists in artifact
    → Runtime reads resource
    → MyBatis registers statement
    → Mapper executes SQL and receives expected data
```

Each step answers a different question. Merely checking that `factory != null` does not cover this entire chain.

## 12. Diagnosing "Runs in IDE, Fails in JAR"

| Symptom | Initial Check |
| --- | --- |
| XML not found on startup | Does the artifact contain the resource under the exact name? |
| Interface injected, calling method reports missing statement | Was XML loaded into the right factory, and do namespace/ID match? |
| Only CI loses XML | Resource directories, includes/excludes, profiles, and packaging task outputs |
| Only executable JAR fails | Does resource access require a physical `File`? |
| Wildcard configuration misses files | Which resolver is used, and do prefix and root directory match? |
| Duplicate statement definitions | Duplicate resources in dependencies or overlapping registration paths |
| Source is right, runtime runs different SQL | Stale artifact, filtering, or same-named resource picked from elsewhere |
| Tests pass, release artifact fails | Is XML in test resources masking main XML? |

Troubleshooting should proceed from artifact to runtime to MyBatis:

1. Identify the exact artifact and launch command being used.
2. Inspect XML entries, including relevant dependencies.
3. Check the classpath name requested by configuration.
4. Verify runtime can open the resource via the appropriate loader/resolver.
5. Verify the factory contains full statements.
6. Next, verify parameters, SQL, transactions, and result mapping.

Do not copy XML to an absolute path on the deployment machine to work around packaging errors when the application is designed around the classpath. Fix the pipeline that packages resources into the artifact and loads them.

## 13. Self-Check Exercises

### Exercise 1 — Convert Source Path to Classpath Path

An XML file sits at `src/main/resources/mybatis/shop/order/OrderMapper.xml`. For a standard JAR using conventional layout, what resource name should be registered?

**Answer guide:** `mybatis/shop/order/OrderMapper.xml`, excluding `src/main/resources`.

### Exercise 2 — Convention-Based Interface Loading

The interface is named `vn.example.shop.order.OrderMapper`. The team wants to register by class and rely on co-located XML. Where should the XML reside in the resources tree?

**Answer guide:** `src/main/resources/vn/example/shop/order/OrderMapper.xml`. If choosing another dedicated directory, configure an appropriate resource-loading mechanism instead of relying on co-location convention.

### Exercise 3 — Spot Framework Confusion

A plain MyBatis config uses `<mapper resource="classpath*:mybatis/**/*.xml" />` and fails to load Mappers. What is the main discrepancy?

**Answer guide:** placing Spring resolver syntax into a `resource` attribute that expects an exact resource name. List resources explicitly or use the integration environment's proper loader.

### Exercise 4 — Spot Filtering Error

Source contains `${app.schema}`, yet the XML inside the JAR contains `schema_build`. Will changing properties at startup reliably affect that expression?

**Answer guide:** no. The placeholder was already substituted before MyBatis read the XML. Inspect filtering policies and clarify which layer owns variable substitution.

### Exercise 5 — Distinguish Resource and Statement

Runtime can open the XML, yet `hasStatement` returns false for the target ID. What should be checked next?

**Answer guide:** whether configuration actually loaded the XML into that factory, whether namespace and ID match the interface/method, and whether the wrong factory or wrong copy of the resource is being inspected. Reading a file does not automatically register its contents into MyBatis.

## 14. Key Takeaways

Mapper XML must be organized as a runtime resource: with a stable path, packaged into the artifact by the build, read properly by the class loader or resolver, and loaded into the appropriate MyBatis configuration.

Verify continuously along **source → resources output → artifact → classpath → mapped statement → real query**. When this chain is clear, packaging or deployment changes become easier to diagnose, and Mapper SQL continues working consistently outside the IDE.