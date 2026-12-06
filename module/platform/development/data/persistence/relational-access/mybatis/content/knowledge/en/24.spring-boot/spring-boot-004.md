# Configuring XML Paths with mybatis.mapper-locations

`mybatis.mapper-locations` tells the MyBatis Spring Boot Starter which XML mapper resources to load when creating `SqlSessionFactory`. This property works with **resource paths**, not mapper interface package names and not XML `namespace` values.

Typical configuration:

```yaml
mybatis:
  mapper-locations: classpath*:mybatis/mapper/**/*.xml
```

For the configuration to work, XML files must be packaged properly onto the classpath, the path pattern must match them, and the actual factory must receive those resources. This lesson walks from a simple project layout to diagnosing cases that work in an IDE yet fail when packaged into a JAR.

## 1. From Source Directory to Classpath Path

Illustrative layout:

```text
src/
  main/
    java/
      com/example/catalog/
        CatalogApplication.java
        persistence/ProductMapper.java
        model/ProductRow.java
    resources/
      application.yml
      mybatis/
        mapper/
          ProductMapper.xml
          reporting/
            ProductReportMapper.xml
```

Under standard Java/Maven/Gradle build configurations, the contents of `src/main/resources` are placed into the resources output. The `src/main/resources` prefix is no longer part of the classpath resource name.

Therefore:

| File in source | Resource path to locate |
|---|---|
| `src/main/resources/mybatis/mapper/ProductMapper.xml` | `mybatis/mapper/ProductMapper.xml` |
| `src/main/resources/mybatis/mapper/reporting/ProductReportMapper.xml` | `mybatis/mapper/reporting/ProductReportMapper.xml` |

Do not configure using the source directory path:

```yaml
# Do not use source paths as classpath patterns.
mybatis:
  mapper-locations: classpath:src/main/resources/mybatis/mapper/*.xml
```

The right configuration for the layout above:

```yaml
mybatis:
  mapper-locations: classpath*:mybatis/mapper/**/*.xml
```

## 2. Mapper Scan and mapper-locations Are Two Separate Things

| Configuration | Purpose |
|---|---|
| `@MapperScan("com.example.catalog.persistence")` | Find mapper interfaces and register mapper beans in Spring |
| `mybatis.mapper-locations` | Find XML mappers to load statements, result maps, and related XML config into the factory |
| `namespace` in `<mapper>` | Identify a statement group; for mapper interfaces, usually the fully qualified interface name |
| `type-aliases-package` | Register aliases for Java types, not an XML loading path |

Application example:

```java
package com.example.catalog;

import org.mybatis.spring.annotation.MapperScan;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
@MapperScan("com.example.catalog.persistence")
public class CatalogApplication {
    public static void main(String[] args) {
        SpringApplication.run(CatalogApplication.class, args);
    }
}
```

A mapper interface may be injected successfully yet throw `Invalid bound statement` on its first call if the XML was not loaded or the namespace/ID does not match.

Conversely, loading XML into MyBatis configuration does not replace registering mapper beans in Spring. To inject an interface, you still need a scan path or appropriate mapper bean configuration.

## 3. Meaning of classpath and classpath*

Spring provides resource resolution using prefixes and path patterns.

### 3.1. `classpath:`

Example for a specific resource:

```yaml
mybatis:
  mapper-locations: classpath:mybatis/mapper/ProductMapper.xml
```

This prefix searches the classpath via the class loader mechanism. With wildcard patterns, resolution typically starts from one matching root resource. Do not rely on it to gather identically named folders spread across multiple different JARs.

### 3.2. `classpath*:`

Example:

```yaml
mybatis:
  mapper-locations: classpath*:mybatis/mapper/**/*.xml
```

The `classpath*:` prefix searches matching resources across multiple classpath locations, including dependency JARs if they contain resources at the corresponding path.

It is especially useful when a project has multiple modules packaging XML into separate JARs. However, a broader scope can also load XML not meant for the current factory if modules share overly generic naming layouts.

### 3.3. Prefer a Fixed Root Folder Before Wildcards

Instead of searching too broadly:

```text
classpath*:**/*.xml
```

narrow it down:

```text
classpath*:mybatis/mapper/**/*.xml
```

A specific root folder narrows the scope, avoids non-mapper XML files, and reduces reliance on root-level search limitations in certain packaging/class loader setups.

`classpath*:` does not mean scanning the entire disk. It still operates within locations exposed by the classpath and resource resolver.

## 4. Common Wildcard Patterns

| Pattern | Illustrative scope |
|---|---|
| `mybatis/mapper/ProductMapper.xml` | One specific resource |
| `mybatis/mapper/*.xml` | XML directly inside the mapper folder |
| `mybatis/mapper/**/*.xml` | XML in mapper and subdirectories |
| `mybatis/mapper/*Mapper.xml` | Files directly in the folder ending with `Mapper.xml` |

In Ant-style path patterns, `*` matches within a single path segment; `**` matches across zero or more directory levels.

Therefore, if using:

```yaml
mybatis:
  mapper-locations: classpath*:mybatis/mapper/*.xml
```

then XML under `mybatis/mapper/reporting/` is outside that scope. Switch to `**/*.xml` if recursive lookup is intended.

Use forward slashes `/` in resource paths even when developing on Windows. Do not put drive letters or backslashes `\` into classpath configuration just because the source files sit on Windows.

Also preserve exact case sensitivity. A name handled flexibly by a local filesystem may fail to match when the resource resides in a JAR with exact entry names.

## 5. Declaring Multiple Locations

Using a YAML list improves readability:

```yaml
mybatis:
  mapper-locations:
    - classpath*:mybatis/catalog/**/*.xml
    - classpath*:mybatis/inventory/**/*.xml
```

In a properties file, you can declare the list using appropriate binding syntax, for example:

```properties
mybatis.mapper-locations[0]=classpath*:mybatis/catalog/**/*.xml
mybatis.mapper-locations[1]=classpath*:mybatis/inventory/**/*.xml
```

Each entry is a resource expression. Do not write a Java package name there:

```text
com.example.catalog.persistence
```

unless it has been converted to an actual resource path with `/` segments and an XML suffix.

If a profile overrides the mapper locations list, check the effective configuration. Do not assume a profile's list appends to the base list as desired; list binding and property source precedence can cause one list to replace another.

## 6. Example of Matching XML, Mapper, and DTO

Mapper:

```java
package com.example.catalog.persistence;

import com.example.catalog.model.ProductRow;
import org.apache.ibatis.annotations.Param;

public interface ProductMapper {
    ProductRow findById(@Param("id") long id);
}
```

DTO:

```java
package com.example.catalog.model;

import java.math.BigDecimal;

public class ProductRow {
    private Long id;
    private String displayName;
    private BigDecimal price;

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }
    public String getDisplayName() { return displayName; }
    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }
    public BigDecimal getPrice() { return price; }
    public void setPrice(BigDecimal price) { this.price = price; }
}
```

File `src/main/resources/mybatis/mapper/ProductMapper.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.catalog.persistence.ProductMapper">

    <resultMap id="productRowMap"
               type="com.example.catalog.model.ProductRow">
        <id property="id" column="id"/>
        <result property="displayName" column="display_name"/>
        <result property="price" column="price"/>
    </resultMap>

    <select id="findById" resultMap="productRowMap">
        SELECT id, display_name, price
        FROM product
        WHERE id = #{id}
    </select>
</mapper>
```

`application.yml`:

```yaml
spring:
  datasource:
    url: ${DB_URL}
    username: ${DB_USERNAME}
    password: ${DB_PASSWORD}

mybatis:
  mapper-locations: classpath*:mybatis/mapper/**/*.xml
```

The application needs the starter, matching JDBC driver, and datasource environment variables provided. The example uses the fully qualified Java type name in XML so it does not depend on type alias configuration.

Four things must match:

1. The XML file is packaged at the configured resource path.
2. `namespace` matches the fully qualified name of `ProductMapper`.
3. ID `findById` matches the Java method.
4. `#{id}` matches `@Param("id")`.

`mapper-locations` only directly handles the first point. It does not automatically fix the other three.

## 7. Must the XML Filename Match the Interface Name?

Once a resource is explicitly loaded via `mapper-locations`, binding statements to a mapper relies primarily on namespace and ID. Filenames help with organization, but they do not replace the namespace.

For example, a file named `product-queries.xml` can still declare namespace `com.example.catalog.persistence.ProductMapper` if loaded properly and statements do not collide.

MyBatis also has a convention to look for XML on the same classpath path as the mapper interface in some mapper registration paths. That explains why some projects run without declaring `mapper-locations` for a particular XML.

However, do not rely on that convention expecting it to find every XML in an arbitrary folder like `mybatis/mapper/`. With a dedicated resource structure, explicit path configuration makes packaging and verification predictable.

## 8. XML Placed in src/main/java May Not Be Packaged

A common mistake is placing XML next to the interface in sources:

```text
src/main/java/com/example/catalog/persistence/ProductMapper.xml
```

In standard Java build configurations, `src/main/java` is for Java sources; not every XML file placed there is automatically copied as a resource.

If the IDE has its own copy behavior, the application might run in the IDE while the CI-built JAR lacks the XML. In that case, tweaking the `mapper-locations` pattern will not produce a resource missing from the artifact.

The simple solution is moving XML files to `src/main/resources`, keeping the matching package structure if desired. If the project intentionally keeps XML in the Java source tree, configure resource inclusion in the build tool and inspect the actual packaged output.

Do not add `src/main/java` to the classpath path to mask the symptom; the resource path inside the JAR must still be clearly defined.

## 9. Inspecting Build Output and JARs

With Maven, resources typically appear in output under `target/classes`. With Gradle Java, resource output usually resides under the corresponding build directory before packaging. Custom configuration can change these paths.

What to check is the actual resource name, such as:

```text
mybatis/mapper/ProductMapper.xml
```

In a Spring Boot executable JAR, application resources typically sit under the archive's classes area, while dependencies may sit inside nested library JARs. Configuration still uses logical classpath paths; do not add internal packaging prefixes into `mapper-locations`.

Example inspection command on PowerShell, replacing the artifact name with the actual JAR:

```powershell
jar tf target/mybatis-demo.jar |
    Select-String 'mybatis/mapper/.*\.xml'
```

If the XML is missing from the target deployable artifact, fix the resource packaging step. If the XML is present, verify the exact path and case sensitivity against the pattern.

An important check is running the packaged artifact itself, not only the classpath built by the IDE. The two environments can include different resources.

## 10. Multiple Modules and Multiple JARs

Suppose two modules package:

```text
catalog-data.jar:
  mybatis/catalog/ProductMapper.xml

inventory-data.jar:
  mybatis/inventory/StockMapper.xml
```

The application can use:

```yaml
mybatis:
  mapper-locations:
    - classpath*:mybatis/catalog/**/*.xml
    - classpath*:mybatis/inventory/**/*.xml
```

Both JARs must actually be present on the runtime classpath, not merely test or IDE dependencies.

Avoid loading two different definitions of the same statement. For example, the same namespace and `id="findById"` appearing in both an application XML and a dependency JAR XML. MyBatis can fail with a duplicate mapped statement error when two distinct resources define the same key.

Overlapping patterns can match the same resource multiple times; MyBatis has some tracking for already-loaded resources, but do not rely on that as an organizational strategy. Two different files sharing the same namespace/ID remain a conflict to resolve.

Scoping patterns by module avoids accidentally loading example XMLs, legacy resources, or mappers belonging to another datasource.

## 11. When Declaring SqlSessionFactory Manually

`mybatis.mapper-locations` takes effect when applied by the factory creation infrastructure. If the application creates `SqlSessionFactory` manually, starter auto-configuration may back off; a manually created bean does not automatically receive all properties merely because they exist in YAML.

Example of explicitly passing the property to the factory:

```java
@org.springframework.context.annotation.Configuration
@org.springframework.boot.context.properties.EnableConfigurationProperties(
    org.mybatis.spring.boot.autoconfigure.MybatisProperties.class
)
public class CustomFactoryConfig {

    @org.springframework.context.annotation.Bean
    public org.apache.ibatis.session.SqlSessionFactory sqlSessionFactory(
            javax.sql.DataSource dataSource,
            org.mybatis.spring.boot.autoconfigure.MybatisProperties properties)
            throws Exception {
        org.mybatis.spring.SqlSessionFactoryBean bean =
            new org.mybatis.spring.SqlSessionFactoryBean();
        bean.setDataSource(dataSource);
        bean.setMapperLocations(properties.resolveMapperLocations());
        return bean.getObject();
    }
}
```

This example only illustrates passing mapper locations. It does not reproduce the starter's full auto-configuration logic such as configuration settings, plugins, TypeHandlers, or other customizations. Only create the factory manually when genuinely needed, and apply all configuration parts the application uses.

With multiple factories/datasources, each factory needs its own set of XMLs, and mapper scans must reference the right factory/template. Do not define one broad global pattern and assume every factory splits XMLs by datasource automatically.

## 12. Distinguishing Finding Resources from Loading Statements Successfully

The process has three levels:

```text
Resource resolver finds XML
    -> MyBatis parses XML and references
    -> Configuration contains the mapped statement to call
```

You can inspect resources with a resolver in a diagnostic test:

```java
var resolver = new org.springframework.core.io.support
    .PathMatchingResourcePatternResolver();

org.springframework.core.io.Resource[] resources = resolver.getResources(
    "classpath*:mybatis/mapper/**/*.xml"
);

for (org.springframework.core.io.Resource resource : resources) {
    System.out.println(resource.getDescription());
}
```

This snippet shows what the pattern finds on the test classpath, though it does not yet prove the actual factory used that exact pattern.

After Spring initializes the factory, you can check the statement:

```java
boolean registered = sqlSessionFactory.getConfiguration().hasStatement(
    "com.example.catalog.persistence.ProductMapper.findById"
);
```

An integration test can assert this value and inject `ProductMapper`. Then run a query against a fixture to verify SQL, binding, and result mapping.

Do not check only that the XML count is greater than 0: a pattern might match another file while missing the mapper you actually need.

## 13. Diagnosing by Symptom

| Symptom | What to check |
|---|---|
| App starts, but mapper call reports missing statement | Pattern fails to match XML, factory did not apply property, or wrong namespace/ID |
| Cannot inject mapper bean | Mapper scan/bean registration; this is not solely a mapper locations issue |
| XML in subfolder is not loaded | Using `*.xml` instead of an appropriate recursive pattern |
| Works in IDE but fails in JAR | Resource not packaged, different classpath, or case mismatch |
| Dependency module has XML but app does not see it | Dependency missing at runtime, pattern mismatch, or needs `classpath*:` |
| Duplicate mapped statement error | Two resources define same namespace and ID, or stale XML left in artifact |
| XML or result map parse error | Resource was found, but contents, Java types, or references are invalid |
| Changing YAML does not change behavior | Another profile overrides, wrong property nesting, or manual factory |

Not every configuration mismatch fails immediately at startup. Some only surface when calling a method whose statement was not loaded. Therefore, checking the target statement and executing a real query are necessary steps.

If a DTD-related error occurs, inspect the mapper declaration and specific parser message. Do not strip XML declarations en masse just to turn one resource error into a different error.

## 14. File Paths Outside the Classpath

The resource resolver can support other prefixes like `file:` for filesystem resources. Use this only when loading XML outside the artifact is an intentional deployment requirement.

A relative path like `file:./...` depends on the process working directory. That can differ across IDEs, Windows services, containers, and CI. In addition, external XMLs must be versioned and kept in sync with the application's mapper interfaces.

For ordinary applications, packaging mapper XML inside resources makes deployments far more reproducible. Do not switch to an absolute file path on a developer machine to hide a packaging issue.

## 15. Maintainable Configuration Practices

Choose a dedicated resource folder for MyBatis, use a pattern just broad enough, and keep namespaces/IDs consistent with interfaces. With multiple modules or datasources, partition resources clearly and verify each factory.

A mapper locations configuration is truly correct when the XML is inside the artifact, the resource resolver matches the right files, and the factory registers the statements mappers need to invoke. All three must hold; seeing a valid-looking YAML line alone is not enough to conclude XML loading works.