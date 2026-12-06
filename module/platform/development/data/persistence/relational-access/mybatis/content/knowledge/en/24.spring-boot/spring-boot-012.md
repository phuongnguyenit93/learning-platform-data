# Verifying XML Resources and Mapper Beans When Packaging an Application

A MyBatis application may run in an IDE yet fail when launched from a JAR. Common causes are resources omitted from the artifact, wrong classpath paths, mappers not scanned under runtime configuration, or mappers bound to a different factory.

Check three layers separately: XML files exist in the packaged artifact, MyBatis configuration has loaded the statements, and Spring has registered the mapper proxies properly. Only then use a real query to confirm the database path. Seeing XML files in source code or seeing a unit test pass is not enough to prove the deployable artifact contains all of these pieces.

## 1. Distinguish Errors Before Fixing

| Symptom | Layer to inspect first |
|---|---|
| Mapper bean not found for injection | Mapper scan and Spring configuration |
| Mapper bean exists, but `Invalid bound statement (not found)` | XML/annotation statement, namespace, ID, and factory |
| Configuration resource not found | Resource path and artifact contents |
| XML parse error at factory startup | XML contents, duplicate definitions, or wrong resource type |
| Table/column not found when calling mapper | SQL was invoked; check database, schema, and migrations |
| SQL runs, but data comes from the wrong source | Mapper linkage to factory/datasource |

A mapper bean can exist even when a method lacks a mapped statement. Conversely, XML can be loaded into MyBatis configuration while Spring has not created the mapper bean for services to inject.

```text
Source has XML
      |
      v
Build includes XML in artifact
      |
      v
Classloader/resource resolver locates XML
      |
      v
Factory parses XML and holds mapped statements
      |
      v
Mapper bean uses the right factory
      |
      v
Real query executes properly
```

Each arrow is a step that can fail and requires corresponding evidence.

## 2. Packaging-Friendly Resource Layout

A clear layout:

```text
src/main/java/
  com/example/shop/ShopApplication.java
  com/example/shop/persistence/mapper/CustomerMapper.java

src/main/resources/
  application.yml
  mybatis/mapper/CustomerMapper.xml
```

`application.yml`:

```yaml
mybatis:
  mapper-locations: classpath*:mybatis/mapper/**/*.xml
```

Application class:

```java
package com.example.shop;

import org.mybatis.spring.annotation.MapperScan;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
@MapperScan("com.example.shop.persistence.mapper")
public class ShopApplication {
    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

Mapper interface:

```java
package com.example.shop.persistence.mapper;

import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    String findDisplayNameById(@Param("id") long id);
}
```

Mapper XML:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.shop.persistence.mapper.CustomerMapper">
    <select id="findDisplayNameById"
            resultType="java.lang.String">
        SELECT display_name
        FROM customer_account
        WHERE id = #{id}
    </select>
</mapper>
```

`namespace` is the fully qualified interface name. The statement ID is the method name. The XML path does not have to match the package path once `mapper-locations` loads that resource properly.

`src/main/resources` is convenient because standard Java build tools automatically include resources placed there on the artifact's classpath.

## 3. Why Placing XML in src/main/java Often Causes Failures

Example:

```text
src/main/java/com/example/shop/persistence/mapper/CustomerMapper.java
src/main/java/com/example/shop/persistence/mapper/CustomerMapper.xml
```

Some IDE setups make XML appear on the classpath during development runs. However, `src/main/java` is primarily for Java compilation sources, and default builds do not necessarily copy XML files sitting there into the artifact.

There are two options:

- Move XML files to `src/main/resources` with an appropriate structure.
- Explicitly configure the build to copy the required XML resources.

Prefer a consistent resource convention. Do not add a broader classpath pattern to fix an unpackaged file: the resource resolver cannot find a resource absent from the runtime build.

### 3.1. If You Need a Parallel Package Structure

You can place:

```text
src/main/resources/com/example/shop/persistence/mapper/CustomerMapper.xml
```

This still places the XML at the exact package path on the classpath. MyBatis has a convention for locating XML matching the interface in some registration paths, or the application can load it explicitly with a matching pattern.

What must stay consistent is the actual path inside the artifact and the path expected by the loading mechanism, not whether the two files sit side by side in the source tree.

## 4. Inspecting the Build's Resource Processing Step

### 4.1. Maven

With the standard layout, Maven processes `src/main/resources` per the project's resources configuration. If the project customized `<resources>`, verify it did not accidentally drop the default folder or exclude XML files.

If XML must be taken from `src/main/java`, declare an additional resource entry:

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
                <include>**/*.xml</include>
            </includes>
        </resource>
    </resources>
</build>
```

The example preserves the main resources directory. Do not add only the second resource entry and accidentally exclude `application.yml` and other resources the application needs.

After resource processing/compilation, inspect build directories like `target/classes` to confirm XML files were copied. This is intermediate evidence; you must still inspect the final JAR.

### 4.2. Gradle

With Gradle Groovy DSL, if XML must be copied from the Java tree, add it to `processResources`:

```groovy
tasks.named('processResources') {
    from('src/main/java') {
        include '**/*.xml'
    }
}
```

The `include` block here applies only to the additional source. Avoid putting an XML-only filter on all resources and losing YAML, properties, or other resources.

Check whether duplicate XMLs at the same path exist across both sources; duplicate resources can fail builds or produce unexpected contents depending on the project's duplicate strategy.

### 4.3. Watch Out for Resource Filtering

Mapper XMLs can contain `${...}` for MyBatis property substitution. If build-tool filtering or `expand` runs across all XMLs, placeholders may be altered at build time.

Know which layer owns each placeholder and apply filtering intentionally. For mapper XMLs that do not need build-time substitution, leaving contents untouched is usually easier to control.

## 5. Clean Build, Then Inspect the Right Artifact

Illustrative commands run in the corresponding project:

Maven:

```text
mvn clean package
```

Gradle, when using the Spring Boot plugin and wrapper:

```text
./gradlew clean bootJar
```

On Windows, use the `gradlew.bat` wrapper as configured by the project.

A clean build eliminates stale files lingering in output directories. A mapper XML copied manually earlier might make a development run succeed even though current build configuration no longer packages it into fresh artifacts.

If the output directory holds both a plain JAR and a Spring Boot executable JAR, inspect and deploy the right file. A file suffixed `plain` may not carry the same structure or launch behavior as the executable JAR.

Filenames below are illustrative; use your project's actual artifact name.

## 6. Inspecting JAR Contents with the jar Tool

Maven example:

```text
jar --list --file target/shop.jar
```

Gradle example:

```text
jar --list --file build/libs/shop.jar
```

In a standard Spring Boot executable JAR, application resources appear in entries like:

```text
BOOT-INF/classes/application.yml
BOOT-INF/classes/mybatis/mapper/CustomerMapper.xml
BOOT-INF/classes/com/example/shop/persistence/mapper/CustomerMapper.class
BOOT-INF/lib/...
```

In a plain JAR, resources can sit directly at the JAR's classpath root without the `BOOT-INF/classes` prefix.

Verify both mapper classes and matching XMLs when using XML. A present class with a missing XML will not be fixed by adding `@Mapper` to the interface.

### 6.1. Do Not Put BOOT-INF into mapper-locations

The runtime path remains:

```yaml
mybatis:
  mapper-locations: classpath*:mybatis/mapper/**/*.xml
```

Do not change it to:

```yaml
# Not how to express application classpath paths.
mybatis:
  mapper-locations: classpath*:BOOT-INF/classes/mybatis/mapper/**/*.xml
```

`BOOT-INF/classes` is packaging structure handled by the launcher/classloader, not a resource package prefix for the application to add to classpath paths.

### 6.2. XML in Dependency Modules

If mappers reside in a library module, resources may sit inside a dependency JAR under `BOOT-INF/lib`. Listing entries of the outer JAR does not list all entries inside each nested JAR.

Confirm that the dependency is present in the runtime artifact, then inspect that library JAR's contents. A dependency scoped to `test` or excluded from packaging will not appear just because an IDE loaded its classes.

## 7. Distinguishing classpath:, classpath*:, and File Paths

| Form | Common purpose |
|---|---|
| `classpath:mybatis/mybatis-config.xml` | One specific config resource on the classpath |
| `classpath*:mybatis/mapper/**/*.xml` | Search matching mapper resources across multiple classpath locations |
| `file:...` | Resource outside the artifact on the filesystem |

`classpath*:` helps when resources come from multiple modules/JARs, yet it is not a universal fix. Wrong patterns, missing files, case mismatches, or unpackaged modules still fail.

Do not assume source paths like `src/main/resources/mybatis/mapper` exist at runtime in deployment. That folder may exist only on developer machines.

If intentionally using external XMLs, configuration must point to the exact external file/folder and deployment must provision it. In that case, checking the artifact alone is insufficient; verify external runtime resources too.

## 8. Checking Case Sensitivity and Resource Names

A difference such as:

```text
Pattern:  mybatis/mapper/**/*.xml
Artifact: MyBatis/Mapper/CustomerMapper.xml
```

may be masked by some operations on case-insensitive filesystems. JAR entries and resource lookups require exact names; Linux environments also tend to expose these mismatches more readily.

Similarly, check `.xml` extensions, folder names after refactoring, and namespace paths. Avoid treating "it runs on my personal machine" as sole proof that packaging paths are correct.

## 9. Verifying Mapper Scan in the Runtime Environment

Know which scanner creates mapper beans:

- Starter default scan by `@Mapper` and eligible scope.
- Explicit `@MapperScan`.
- Directly declared `MapperFactoryBean`.

If using `@MapperScan`, the package must exist in the artifact and the configuration class carrying the annotation must be loaded by Spring. Configuration sitting only in `src/test/java` will not be in the deployable build.

Profiles can also alter configuration loading. A mapper registered only in a dev profile will be missing in a deployment profile even when all XMLs are present.

With multiple factories, each mapper group must use the right template/factory and each factory must load its group's XML. This wiring mistake may surface only when a runtime profile adds another datasource or replaces default beans.

## 10. Checking Resources and Statements During Smoke Tests

You can add a startup check enabled specifically in verification environments:

```java
package com.example.shop.config;

import com.example.shop.persistence.mapper.CustomerMapper;
import org.apache.ibatis.session.SqlSessionFactory;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.Resource;

@Configuration
public class MyBatisPackagingVerificationConfig {
    private static final Logger LOGGER =
            LoggerFactory.getLogger(MyBatisPackagingVerificationConfig.class);

    @Bean
    @ConditionalOnProperty(
            name = "app.mybatis.verify-on-startup",
            havingValue = "true")
    public ApplicationRunner verifyMyBatisPackaging(
            ApplicationContext context,
            SqlSessionFactory sqlSessionFactory) {
        return args -> {
            Resource[] resources = context.getResources(
                    "classpath*:mybatis/mapper/**/*.xml");
            if (resources.length == 0) {
                throw new IllegalStateException("No runtime mapper XML found");
            }

            context.getBean(CustomerMapper.class);

            String statementId =
                    "com.example.shop.persistence.mapper.CustomerMapper"
                    + ".findDisplayNameById";

            if (!sqlSessionFactory.getConfiguration().hasStatement(statementId)) {
                throw new IllegalStateException("Missing statement: " + statementId);
            }

            LOGGER.info(
                    "Verified MyBatis: mapperXmlCount={}, statement={}",
                    resources.length,
                    statementId);
        };
    }
}
```

This example applies to an application with XML and one factory. With multiple factories, select each factory via qualifier and verify each group. For purely annotation-based mappers, do not enforce finding XML files.

These three checks confirm:

1. Runtime resource resolver finds XMLs matching the pattern.
2. Spring supplies the mapper bean.
3. The factory holds the required statement.

Finding at least one XML does not prove every required XML was found. For critical modules, verify the list of mandatory statements or a representative set of queries for the application's scope.

## 11. Running a Smoke Test from the Real JAR

Example:

```text
java -jar target/shop.jar --spring.profiles.active=smoke --app.mybatis.verify-on-startup=true
```

The smoke environment needs a test datasource and representative schema. If the web app keeps running after startup, the pipeline must wait for readiness/verification and terminate the test process per environment rules.

Do not merely launch via the IDE or a task using build-directory classpaths and conclude the JAR is fine. What needs checking is the launcher, classloader, packaged resources, and actual configuration of the deployable artifact itself.

A read-query smoke test on prepared data further verifies:

- SQL parses and executes properly.
- Database/schema is right.
- Driver and data types are compatible.
- Results map as expected.

Startup checks without a query only validate metadata. They do not catch a SQL query referencing a column missing from the schema.

## 12. Manual Factories and SpringBootVFS

The starter normally configures infrastructure so MyBatis works inside executable JAR structures. If creating factories manually, check settings that auto-configuration previously provided.

One detail related to class scanning for aliases/handlers in Spring Boot is `SpringBootVFS`:

```java
SqlSessionFactoryBean factoryBean = new SqlSessionFactoryBean();
factoryBean.setDataSource(dataSource);
factoryBean.setVfs(SpringBootVFS.class);
```

`SpringBootVFS` belongs to `org.mybatis.spring.boot.autoconfigure`. This snippet applies when manually creating a factory, not as an extra requirement for apps already using auto-configuration properly.

VFS does not replace packaging XML, does not fix `mapper-locations`, and does not register an omitted mapper bean. It addresses a different class of issues around resource/class scanning in packaged environments.

If an XML is simply missing, prove the file exists inside the artifact and the pattern matches it before altering unrelated VFS settings.

## 13. What Existing Tests Might Miss

| Test type | What it can confirm | What it does not confirm by default |
|---|---|---|
| Unit test with mocked mapper | Service logic with fake data | Mapper beans, XML, and artifact |
| Test invoking mapper in test JVM | SQL/mapping on test classpath | Final executable JAR structure |
| Spring context test | Beans and config in test env | Deployment profile/resources |
| JAR entry listing | Classes/XML exist in artifact | Resources loaded and statements runnable |
| Running artifact with real query | Representative runtime integration path | Every statement or all load conditions |

Resources in `src/test/resources` can make tests pass even when the deployable build lacks the matching resources. Likewise, test classpaths can include modules omitted from the runtime artifact.

Therefore, keep mapper tests for behavior while maintaining a small artifact/smoke check to confirm packaging. You do not need to duplicate the entire business test suite just to verify XML files exist.

## 14. Post-Packaging Troubleshooting Sequence

### Step 1: Confirm the exact file running

Check artifact, build version, and runtime profile. Avoid debugging new source code while the environment runs an old JAR or a plain JAR instead of the tested file.

### Step 2: Inspect artifact contents

Look for mapper classes, XMLs, and related config files. If missing, fix resources/dependencies/packaging before changing mapper scan.

### Step 3: Check resource resolution

Use the runtime pattern to list or verify matched resources. If the file is inside the JAR yet unresolved, check path, case sensitivity, prefix, and classloader/packaging format.

### Step 4: Check mapper beans

Confirm scanner config class is loaded, package is right, filters match, and no profile excludes it. Check for duplicate registration or missing factory/template infrastructure.

### Step 5: Check statements on the right factory

Check full `namespace.method` ID, verify XML parsed, and confirm the mapper links to that factory. Having the bean does not replace checking the statement.

### Step 6: Run a representative query

Once metadata is right, inspect the real datasource, schema, SQL, and mappings. Only from here conclude the fault lies in data or the database rather than packaging.

## 15. Fixes That Easily Create More Problems

- Widening `@MapperScan` to the entire application package to fix missing XML.
- Adding the same XML across multiple patterns or registration sources without checking duplicate loading.
- Enabling bean overriding to bypass scanner conflicts.
- Adding `BOOT-INF/classes` to configured classpath paths.
- Copying XML manually into output directories without fixing the build.
- Putting resources only in `src/test/resources` so tests pass.
- Letting every factory load every XML to mask mapper-to-datasource wiring errors.

A proper fix repairs the layer with proven failure. After fixing, run a clean build, inspect entries, and re-run the artifact to confirm the fix made it into deployment output.

## 16. Packaging Verification Completion Criteria

For an application using XML mappers, verify that required resources are inside the artifact or intentionally provisioned runtime sources; mapper proxies exist; statements are loaded into the right factory; and at least one representative query runs in a smoke environment against verifiable data.

This process cleanly separates resource errors, bean registration errors, mapping errors, and database errors. That way, an application running in the IDE is backed by evidence that the packaged artifact itself works properly in deployment.