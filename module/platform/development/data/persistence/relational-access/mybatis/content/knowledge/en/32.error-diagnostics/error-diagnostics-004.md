# Mapper XML Not Found in Packaged Resources

A Mapper that runs in the IDE yet fails when running the JAR usually indicates that XML resources took two different paths. The IDE may put a source folder directly on the classpath, whereas the build packages only directories declared as resources. MyBatis must read the Mapper XML via the application's classloader or resource-loading mechanism; seeing the file in the source tree does not prove the running application carries it.

This lesson guides diagnosing missing Mapper XML errors in Java applications using MyBatis, from source file location to actual resources inside the JAR. The goal is to pinpoint the step that drops or fails to load the file, fix the corresponding configuration, and re-verify the packaged artifact that will be deployed.

## 1. Understanding the Mapper XML loading chain

A Mapper XML file normally goes through the following chain:

```text
src/main/resources/mappers/OrderMapper.xml
                  |
                  | resource processing during build
                  v
target/classes/mappers/OrderMapper.xml          Maven
build/resources/main/mappers/OrderMapper.xml    Gradle
                  |
                  | packaging
                  v
mappers/OrderMapper.xml                        standard JAR
BOOT-INF/classes/mappers/OrderMapper.xml       Spring Boot executable JAR
                  |
                  | classloader + resource selection mechanism
                  v
MyBatis reads XML and registers mapped statements
                  |
                  v
Call OrderMapper.countByStatus(...)
```

The path inside a Spring Boot JAR has the `BOOT-INF/classes/` prefix, yet the resource path the application uses for lookup remains `mappers/OrderMapper.xml`. Spring Boot's loader maps contents at that location onto the application classpath when running the executable JAR properly.

There are four independent questions to answer:

1. Where does the source file live, and does it belong to the main source set's resources?
2. Does the file appear in the resource-processing output and the final artifact?
3. Does the runtime configuration select that file?
4. Does the MyBatis factory used by the Mapper register the statement being called?

Do not jump straight to modifying SQL or `resultMap` while the second question remains unanswered.

## 2. Reading error signs accurately

The messages below are directional clues, not sufficient evidence to conclude the exact same cause.

| Sign | What is known | What to check next |
| --- | --- | --- |
| `Could not find resource mappers/OrderMapper.xml` | A specific resource path was not found | Path, case sensitivity, artifact, classloader |
| `Failed to parse mapping resource` | Loading or parsing the resource failed | Read the deepest cause; could be bad XML, missing Java type, or missing internal resource |
| `Invalid bound statement (not found): com.example.order.OrderMapper.countByStatus` | The active Configuration lacks the called statement | Whether XML was loaded, `namespace`, `id`, and right `SqlSessionFactory` |
| Cannot create Mapper bean | No usable Mapper bean exists yet | Interface scanning, Spring configuration, and cause chain; do not assume missing XML |
| Runs in IDE, fails in JAR | Development environment and artifact differ | File list in JAR, build profiles, startup command, and runtime configuration |

`Invalid bound statement` is especially easy to misdiagnose. The XML may be present in the JAR yet declare the wrong `namespace`, wrong `id`, or be loaded into a different factory. Conversely, a Mapper interface can still be registered as a bean even when its SQL XML has not been loaded.

When reading logs, preserve the entire `Caused by` chain, resource name, and full statement name. An outer wrapper message often says only that bean initialization failed.

## 3. Using a minimal example to determine the expected path

Suppose the application has this structure:

```text
src/main/java/
└── com/example/order/
    └── OrderMapper.java

src/main/resources/
├── application.yml
└── mappers/
    └── OrderMapper.xml
```

Interface:

```java
package com.example.order;

import org.apache.ibatis.annotations.Param;

public interface OrderMapper {
    Long countByStatus(@Param("status") String status);
}
```

Mapper XML:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.order.OrderMapper">
  <select id="countByStatus" resultType="java.lang.Long">
    SELECT COUNT(*)
    FROM orders
    WHERE status = #{status}
  </select>
</mapper>
```

The expected statement is:

```text
com.example.order.OrderMapper.countByStatus
```

In a Spring Boot application using MyBatis Spring Boot Starter and a single datasource, you can declare explicitly:

```yaml
mybatis:
  mapper-locations: classpath*:/mappers/**/*.xml
```

And scan interfaces:

```java
package com.example;

import org.mybatis.spring.annotation.MapperScan;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
@MapperScan("com.example.order")
public class Application {
    public static void main(String[] args) {
        SpringApplication.run(Application.class, args);
    }
}
```

The two configurations have different responsibilities:

- `@MapperScan` locates interfaces to register Mapper beans.
- `mapper-locations` specifies XML resources to load SQL and mapping declarations.

MyBatis also has a mechanism to load an XML sharing the package path and name with the interface when registering a Mapper, such as `com/example/order/OrderMapper.xml`. That mechanism does not mean MyBatis automatically searches every XML in arbitrary directories. With a dedicated XML layout under `mappers/`, configure the loading location explicitly.

## 4. Inspecting the artifact before editing runtime configuration

### 4.1. Check the build tool's resource output

After running the project build process, inspect the corresponding file. Example in PowerShell:

```powershell
# Maven
Test-Path -LiteralPath '.\target\classes\mappers\OrderMapper.xml'

# Gradle
Test-Path -LiteralPath '.\build\resources\main\mappers\OrderMapper.xml'
```

With Maven, main resources are usually copied to `target/classes`. With the Gradle Java plugin, the default output for main resources is typically `build/resources/main`, while Java classes go to a different output directory. Do not conclude Gradle missed the XML just because it is not in `build/classes/java/main`.

If the project customizes build directories or configures custom source sets, check the corresponding output. In multi-module projects, check both the module owning the XML and the module building the actual runnable artifact.

### 4.2. List the contents of the JAR to be deployed

Use `jar` from the JDK to inspect the entry list; no need to extract everything:

```powershell
# Replace with the project's actual artifact name.
jar tf '.\target\app.jar' |
    Select-String -SimpleMatch 'mappers/OrderMapper.xml'
```

Common valid outputs:

```text
mappers/OrderMapper.xml
```

or, for a Spring Boot executable JAR:

```text
BOOT-INF/classes/mappers/OrderMapper.xml
```

Read both the exit code and the output of `jar` if the command fails. Having no matching lines simply because the JAR path was mistyped is different from successfully listing an artifact that lacks the XML.

With Gradle, inspect the actual JAR in `build/libs`. A project may produce both a plain JAR and an executable JAR; deploying the wrong artifact can omit dependencies or alter startup behavior.

### 4.3. Distinguish application XML from XML inside a dependency

If the XML resides in a library module, the Spring Boot JAR may only show the corresponding dependency under `BOOT-INF/lib/`. `jar tf app.jar` lists entries of the outer JAR, not recursively every file inside nested JARs.

In that case, inspect the built or resolved library JAR directly to confirm it contains the XML, and then confirm the right library version appears in the application. Do not conclude the XML is missing just because its name does not show up when searching the outer JAR entry list.

If the XML exists in the library JAR yet the dependency is not included at runtime, fix the application module's dependencies. Specifically check for test-scoped dependencies, compile-only configurations, or exclusions dropping the library during packaging.

## 5. File missing from JAR: fix the build

### 5.1. Place XML under `src/main/resources`

The easiest layout to control is:

```text
src/main/resources/mappers/OrderMapper.xml
```

With standard Maven or Gradle Java setups, this main resource directory is processed and packaged into the artifact. You do not have to place XML beside Java files for MyBatis to use it.

A common mistake is placing XML at:

```text
src/main/java/com/example/order/OrderMapper.xml
```

The Java compiler processes `.java`; a directory holding Java source does not guarantee XML files next to it will be packaged. An IDE may hide this difference by copying resources itself or constructing its own classpath.

If moving the XML to `src/main/resources/com/example/order/OrderMapper.xml`, the classpath path remains `com/example/order/OrderMapper.xml`. The source folder name `src/main/resources` does not appear in the classpath path.

### 5.2. If keeping XML alongside Java source in Maven is required

You can declare an additional resource source while preserving the default resource source:

```xml
<build>
  <resources>
    <resource>
      <directory>src/main/resources</directory>
      <filtering>false</filtering>
    </resource>
    <resource>
      <directory>src/main/java</directory>
      <filtering>false</filtering>
      <includes>
        <include>**/*Mapper.xml</include>
      </includes>
    </resource>
  </resources>
</build>
```

The pattern above assumes all files to copy end with `Mapper.xml`. If the project follows a different convention, adjust the include pattern to match actual filenames. Keep relative paths within the source tree so XML stays at the expected package path.

If the project already has `<resources>`, merge the configurations instead of creating a competing block. Check `includes`, `excludes`, profiles, and plugin configurations that might override resource directories. An incomplete redeclaration of `<resources>` can drop `application.yml` or other active resources.

`filtering=false` keeps Mapper XML contents intact in the example. If the project requires resource filtering elsewhere, configure it separately per resource group. MyBatis's `${...}` syntax can conflict with certain variable-filtering settings; that is a content-transformation issue, distinct from the file not being packaged at all.

### 5.3. If keeping XML alongside Java source in Gradle is required

With Gradle Groovy DSL and the Java plugin, you can add sources to the resource-processing task:

```groovy
tasks.named('processResources') {
    from('src/main/java') {
        include '**/*Mapper.xml'
    }
}
```

This configuration adds XML copying while keeping existing `src/main/resources` processing. Adjust according to the convention plugins or source set configuration the project actually uses.

If an XML at the same relative path already exists in both sources, resolve the duplicate at the source and standardize on a single owner. Do not use blanket duplicate-ignoring options to mask packaging two different Mapper copies.

### 5.4. Check other causes of missing resources

- XML placed in `src/test/resources`, making it available only on the test classpath.
- File not yet committed to version control; present on a local machine but absent in CI.
- Build profile changing resource directories or include/exclude lists.
- Packaging filters, assembly configurations, shading, or resource exclusion rules dropping XML.
- Docker image or deployment package copying an old JAR, wrong module, or wrong artifact.

Inspect the artifact after the final packaging step. Having the XML appear in an intermediate directory is insufficient if a subsequent step transforms the artifact.

## 6. File present in JAR: fix the path and loading mechanism

### 6.1. Use classpath paths, not source-tree paths

For a file at `src/main/resources/mappers/OrderMapper.xml`, these declarations differ:

| Declaration | Meaning |
| --- | --- |
| `classpath:/mappers/OrderMapper.xml` | A single resource by classpath path resolved by Spring |
| `classpath*:/mappers/**/*.xml` | Uses Spring's resource matching across all matching classpath locations |
| `file:./mappers/OrderMapper.xml` | External file relative to the process working directory |
| `src/main/resources/mappers/OrderMapper.xml` | Source-tree path, not a standard packaged resource location |

For packaged resources, avoid depending on the working directory or source directory on a developer's machine. If the application intentionally uses external XML files, include them in the deployment package and configure the corresponding external path.

Do not add `BOOT-INF/classes` into `mapper-locations` to match the executable JAR entry listing. Configuration must describe classpath paths, not the physical ZIP structure.

### 6.2. Distinguish `classpath:` and `classpath*:`

In Spring's resource resolution, the `classpath*:` prefix is useful when Mapper XML files are distributed across multiple classpath roots, especially when multiple dependencies each have a `mappers` directory.

```yaml
mybatis:
  mapper-locations: classpath*:/mappers/**/*.xml
```

The fixed `mappers/` directory segment narrows the search scope. Avoid broadening to every XML across the entire classpath just to find one file; the application could pull in unintended Mappers or hit duplicate declarations.

Switching from `classpath:` to `classpath*:` cannot recover a file omitted from the artifact. Prove first that the file exists on the runtime classpath.

### 6.3. Check case sensitivity

These paths should not be treated as equivalent:

```text
mappers/OrderMapper.xml
mappers/ordermapper.xml
Mappers/OrderMapper.xml
```

Windows development machines can hide case mismatches when accessing files directly. JAR entries and resource lookups must use exact casing; Linux deployment environments commonly expose such mismatches.

If only the filename casing was changed, verify the change was actually recorded by version control and appears in the new artifact.

### 6.4. Do not apply Spring syntax to plain MyBatis

In a plain MyBatis application, XML can be registered in `mybatis-config.xml`:

```xml
<mappers>
  <mapper resource="mappers/OrderMapper.xml"/>
</mappers>
```

This is an exact classpath resource path. Do not replace it with:

```xml
<!-- Not valid pattern syntax for MyBatis's resource attribute. -->
<mapper resource="classpath*:/mappers/**/*.xml"/>
```

`classpath*:` and `**` patterns in Spring examples are processed by Spring's resource mechanism. MyBatis's `resource` attribute does not provide that mechanism on its own.

If the application builds `SqlSessionFactory` in plain Java, check which `mybatis-config.xml` is actually passed to `SqlSessionFactoryBuilder`. Editing an unused configuration file will not change the outcome.

## 7. Spring Boot: check which factory actually receives the XML

Configuration in `application.yml` takes effect only when the component creating the factory reads and uses it. An application constructing `SqlSessionFactory` manually may have replaced the Starter's normal auto-configuration path.

Example of manual configuration with MyBatis Spring:

```java
SqlSessionFactoryBean factoryBean = new SqlSessionFactoryBean();
factoryBean.setDataSource(dataSource);
factoryBean.setMapperLocations(
    new PathMatchingResourcePatternResolver()
        .getResources("classpath*:/mappers/**/*.xml")
);
SqlSessionFactory sqlSessionFactory = factoryBean.getObject();
```

The types above are `org.mybatis.spring.SqlSessionFactoryBean` and `org.springframework.core.io.support.PathMatchingResourcePatternResolver`. The snippet illustrates the resource attachment point; in real configuration, beans and transaction components must be registered according to the application structure.

Do not create an extra factory just to fix XML lookup when the Starter has already configured the active factory. Determine first whether the application uses auto-configuration or manual configuration.

With multiple datasources, verify all three:

- Each factory is assigned the right set of XML files.
- Each interface group's `@MapperScan` points to the matching `sqlSessionFactoryRef` or session template.
- The statement to be called exists in the `Configuration` of the exact factory the Mapper uses.

An XML loaded successfully into factory A does not help a Mapper bound to factory B find its SQL.

Also check active profiles and configuration values overridden by environment variables, command-line arguments, or external config files. Valid content in source `application.yml` does not prove the runtime value is the same.

## 8. Verifying at three levels

### 8.1. Resource level: can the classloader read the file?

A temporary check in application context can use:

```java
String resourceName = "mappers/OrderMapper.xml";
ClassLoader loader = OrderMapper.class.getClassLoader();
java.net.URL location = loader.getResource(resourceName);

if (location == null) {
    throw new IllegalStateException("Missing resource: " + resourceName);
}
```

With `ClassLoader.getResource`, use a path without a leading `/`. This check answers whether the Mapper's classloader sees the resource; it does not prove MyBatis parsed or registered the XML.

Do not convert the returned URL into a `java.io.File` assuming every resource is a physical file. Inside a JAR, resources generally must be read via URL, stream, or Spring's resource abstraction.

### 8.2. Configuration level: is the statement registered?

In a Spring Boot integration test using JUnit 5, you can check:

```java
@SpringBootTest
class MapperPackagingTest {
    @Autowired
    private SqlSessionFactory sqlSessionFactory;

    @Test
    void registersOrderStatement() {
        String statement =
            "com.example.order.OrderMapper.countByStatus";

        assertTrue(
            sqlSessionFactory.getConfiguration().hasStatement(statement),
            "Mapped statement is missing: " + statement
        );
    }
}
```

Key imports:

```java
import org.apache.ibatis.session.SqlSessionFactory;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import static org.junit.jupiter.api.Assertions.assertTrue;
```

This example assumes a single factory and a test environment configured with the required datasource. With multiple factories, inject the specific factory using the appropriate qualifier. If the test fails during context startup, read the startup cause before analyzing the assertion.

Checking `hasStatement` is useful because it proves statement registration without running a query. However, it does not prove the SQL is database-compatible, result mappings are right, or transactions work properly.

### 8.3. Deployment level: running the actual artifact

A test running on the test classpath may see resources that the production JAR lacks. Therefore, complete verification against the final artifact:

1. Use the project's clean build workflow to prevent stale outputs from masking misconfiguration.
2. List the final JAR and confirm the XML is at the expected location.
3. For a Spring Boot executable JAR, run it via its supported packaging mechanism, typically `java -jar app.jar`.
4. Start with profiles and configuration equivalent to the target environment.
5. Run a safe read flow through the target Mapper against a test database.

Do not run an executable JAR as an ordinary classpath JAR and assume Java classes and nested dependencies will appear automatically. The launcher mechanism controls how components nested inside the JAR are placed onto the runtime classpath.

When deploying via containers, verify the built JAR was placed into the image and the running image is the freshly built one. Checking a file on a developer machine does not verify the contents of the serving container.

## 9. Branching diagnostic workflow

```text
Mapper fails at startup or on method call
                  |
                  v
Is the XML in the runtime artifact/dependency?
        | No                            | Yes
        v                               v
Check resource directory,        Does the classloader see the XML?
include/exclude, module,                | No                | Yes
deployment artifact                     v                   v
                                  Path, casing,       Is the XML loaded into
                                  dependency, launcher  the active factory?
                                                            | No           | Yes
                                                            v              v
                                                     mapper-locations,  Check namespace,
                                                     manual config,     id, and factory
                                                     runtime profile    bound to Mapper
```

After each change, re-verify the exact branch you modified. For example, if you updated Maven to copy XML, the first piece of evidence needed is seeing the entry in the new JAR. Only adjust `mapper-locations` if the XML is already present yet the loader still fails to select the right file.

Do not treat this error by scattering annotations, renaming methods, or enabling lazy loading before locating where the file is lost. Such changes may alter the error symptom without fixing the packaging and resource-loading chain.

## 10. Real-world scenarios

### Scenario A: works in IDE, Maven JAR lacks XML

**Situation:** `OrderMapper.xml` sits in `src/main/java/com/example/order`; the artifact contains only `OrderMapper.class`.

**Cause:** the XML file is not part of the packaged Maven resources. The IDE constructs a runtime classpath different from the build output.

**Fix:** move the XML into `src/main/resources` at the appropriate path, or declare an additional resource source if the project requires keeping XML alongside Java.

**Evidence of fix:** XML appears in `target/classes`, in the final JAR, and the statement appears in the factory when running the new artifact.

### Scenario B: XML is in JAR but pattern does not match

**Situation:** the JAR contains `BOOT-INF/classes/mappers/order/OrderMapper.xml`, while configuration uses `classpath:/mapper/*.xml`.

**Cause:** wrong directory name and failure to match the file's subdirectory structure.

**Fix:** configure a matching pattern, such as `classpath*:/mappers/**/*.xml`, after confirming this is the Mapper area to load.

**Evidence of fix:** resource resolution selects the XML and the factory registers `com.example.order.OrderMapper.countByStatus`.

### Scenario C: XML is loaded yet still throws `Invalid bound statement`

**Situation:** XML uses `namespace="com.example.orders.OrderMapper"`, while the interface is `com.example.order.OrderMapper`.

**Cause:** the statement was declared under a different name than the Mapper method being called.

**Fix:** align `namespace` with the interface's fully qualified name and `id` with the method name. If names already match, check which factory the Mapper is bound to.

**Evidence of fix:** `hasStatement` returns true for the fully qualified statement name in the factory actually used.

## 11. Completion criteria

A missing Mapper XML error is considered resolved when all evidence appropriate to the application is established:

- The source file belongs to the main resource pipeline of the owning module.
- The runtime artifact or dependency contains the XML with the exact path and casing.
- The startup mechanism places that artifact onto the classpath properly.
- The effective runtime configuration selects the resource.
- The factory bound to the Mapper registers the exact `namespace.id`.
- Flows using the Mapper execute against a test database from the newly packaged build.

This verification order keeps the fix tied to the cause: first prove the file travels with the application, then prove MyBatis loaded and uses that file's SQL declarations.