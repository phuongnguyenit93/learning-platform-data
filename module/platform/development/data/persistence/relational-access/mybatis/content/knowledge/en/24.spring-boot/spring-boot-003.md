# Scanning Mappers with @Mapper and @MapperScan

In Spring Boot, mapper interfaces must be registered as beans so services can inject them and execute SQL via MyBatis. Two common approaches are marking each interface with `@Mapper` for the starter's default scanning mechanism to recognize, or using `@MapperScan` to declare the scan scope explicitly.

These two annotations handle finding and registering interfaces. They do not generate SQL from method names and do not replace loading mapper XML. Clearly distinguishing bean registration from mapped statement registration helps resolve "mapper not found" and "statement not found" errors properly.

## 1. A Mapper Interface Needs a Proxy

Example:

```java
public interface CustomerMapper {
    String findDisplayNameById(long id);
}
```

Because this is an interface, Spring cannot create a business object by invoking a constructor on it. MyBatis creates a proxy implementing the interface; MyBatis-Spring registers that proxy into the Spring context through infrastructure such as `MapperFactoryBean`.

```text
Scan mapper interface
        |
        v
Register factory bean for mapper
        |
        v
Proxy implementing CustomerMapper
        |
        v
SqlSessionTemplate -> SqlSessionFactory -> DataSource
```

`@Mapper` and `@MapperScan` are ways to configure inputs to this process. Ultimately, the service only needs to inject `CustomerMapper`.

## 2. Conditions for Spring Boot Scanning to Work

Examples in this lesson assume the application:

- Has a MyBatis Spring Boot starter compatible with the project's Spring Boot and Java versions.
- Has a suitable datasource to create the factory/session template.
- Places the application class in a clearly named package.
- Has mapper SQL via annotations or XML.

Illustrative datasource configuration:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/java_learning
    username: java_learning
    password: ${APP_DB_PASSWORD}
```

The matching JDBC driver and password environment variable are needed at runtime. Mapper scan configuration does not fix connection URLs or create schemas.

If the application actively declares a factory, scanner, or mapper factory bean, auto-configuration may yield to manual configuration according to the starter's conditions. Therefore, do not assume multiple scanning mechanisms simply stack unconditionally.

## 3. Approach One: Using @Mapper on Each Interface

Suppose the structure is:

```text
com.example.shop
  ShopApplication.java
  application/CustomerService.java
  persistence/mapper/CustomerMapper.java
```

Application class:

```java
package com.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {
    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

Mapper:

```java
package com.example.shop.persistence.mapper;

import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

@Mapper
public interface CustomerMapper {
    @Select("SELECT display_name FROM customer_account WHERE id = #{id}")
    String findDisplayNameById(@Param("id") long id);
}
```

With the MyBatis starter's default scanning mechanism active, interfaces annotated with `@Mapper` within the application's auto-configuration package scope are discovered and registered. In the structure above, the mapper package sits under the package containing `ShopApplication`, matching the standard layout.

### 3.1. @Mapper Is a Marker, Not a Normal Component Annotation

`@Mapper` belongs to `org.apache.ibatis.annotations`. It expresses that the interface is a MyBatis mapper. In a Spring Boot context, the starter provides the mechanism that reads this marker to register the proxy.

Adding `@Mapper` without MyBatis-Spring or without an appropriate scanner/infrastructure does not make an interface a Spring bean. Likewise, adding `@Repository` or `@Component` to an interface does not automatically create a mapper proxy under the default mechanism.

### 3.2. Advantages and Limitations

This approach shows the mapper role directly on each interface and avoids adding unmarked interfaces to the default mapper list.

In return, each mapper must be marked and must reside within the appropriate scan scope. If a group of mappers lies outside the application package or the application has custom scanning rules, configure explicitly instead of just adding annotations and retrying.

## 4. Approach Two: Using @MapperScan

With `@MapperScan`, declare the mapper package directly:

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

Within this scan scope, mapper interfaces do not need `@Mapper` if the scanner is not configured with a filter requiring that annotation:

```java
package com.example.shop.persistence.mapper;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

public interface CustomerMapper {
    @Select("SELECT display_name FROM customer_account WHERE id = #{id}")
    String findDisplayNameById(@Param("id") long id);
}
```

This is an alternative to the previous example, not two identically named interfaces to keep side by side. You may retain `@Mapper` to express intent per project convention, though it is not an extra requirement for a scanner scanning all eligible interfaces in the package.

### 4.1. Keep the Scan Scope Narrow

By default without custom filters, `@MapperScan` looks for eligible interfaces in the specified package and its subpackages. It does not only look for interfaces containing `@Select` methods.

If scanned too broadly:

```java
@MapperScan("com.example.shop")
```

the scanner can encounter service interfaces, clients, or business contracts that are not mappers. A mistakenly created proxy bean might only fail with a missing statement error when a method is invoked.

Dedicate a package to mappers and scan that exact package:

```java
@MapperScan("com.example.shop.persistence.mapper")
```

Do not place the application in the default package or use an overly broad scope like all of `com` just "not to miss anything." The clearer the scope, the easier it is to avoid accidental registrations.

### 4.2. Can Be Placed on a Separate Configuration Class

```java
package com.example.shop.config;

import org.mybatis.spring.annotation.MapperScan;
import org.springframework.context.annotation.Configuration;

@Configuration
@MapperScan("com.example.shop.persistence.mapper")
public class MyBatisMapperConfig {
}
```

The configuration class must be loaded by Spring, such as being within the application's component scan or explicitly imported. An annotation on an unloaded class has no effect.

## 5. Comparing the Two Approaches

| Criterion | @Mapper with starter default scan | @MapperScan |
|---|---|---|
| Marking each interface | Required for default scanner recognition | Optional unless filtering by annotation |
| Scope | Follows auto-configuration package and starter conditions | Explicitly specified by scan configuration |
| Mappers outside application package | Needs scope/rule review | Can point directly to that package |
| Factory/template selection | Follows default infrastructure as applicable | Can link via ref |
| Restricting interface set | Via `@Mapper` marker under default mechanism | Via package and scanner filters |
| Usage in services | Inject mapper interface | Inject mapper interface |

For small applications with one datasource and mappers neatly under the application package, marking each interface is often easy to start with. When package control, multiple modules, or multiple factories are needed, `@MapperScan` makes configuration relationships clearer.

## 6. Scanning Packages Outside the Application Package

Example:

```text
com.example.web.ShopApplication
com.example.persistence.mapper.CustomerMapper
```

The mapper package does not sit under `com.example.web`. Simply adding `@Mapper` to the interface does not guarantee the default scanner reaches that sibling package.

You can configure:

```java
@SpringBootApplication
@MapperScan("com.example.persistence.mapper")
public class ShopApplication {
    // main(...)
}
```

Expanding `@SpringBootApplication(scanBasePackages=...)` to adjust component scan should not be treated as the default substitute for MyBatis mapper scan scope. If the goal is finding mappers, configure mapper scan directly so the intent is explicit.

For multiple packages:

```java
@MapperScan(basePackages = {
        "com.example.customer.persistence.mapper",
        "com.example.order.persistence.mapper"
})
```

These packages must actually be on the classpath at runtime. Scan annotations do not load a module missing from dependencies or the artifact.

## 7. Avoiding Package Strings with basePackageClasses

Instead of writing package names as strings, you can use a class as an anchor:

```java
@MapperScan(basePackageClasses = CustomerMapper.class)
```

The scanner uses the package containing the specified class/interface as the scope; it does not mean only `CustomerMapper` itself is registered.

Another option is creating a marker interface for the package location:

```java
package com.example.shop.persistence.mapper;

public interface MapperPackageMarker {
}
```

```java
@MapperScan(basePackageClasses = MapperPackageMarker.class)
```

Note that a marker interface inside an unfiltered scan scope can itself become a mapper candidate. Therefore, anchoring on an existing mapper is often simpler; if using a dedicated marker, organize its location and filters to match how your project's scanner works.

`basePackageClasses` makes package refactoring safer than string literals, though you still need to bound the scope and inspect registered interfaces.

## 8. Filtering by Annotation

If you want to scan a package but only pick up interfaces with `@Mapper`:

```java
@MapperScan(
        basePackages = "com.example.shared.persistence",
        annotationClass = Mapper.class)
```

Here `Mapper` is `org.apache.ibatis.annotations.Mapper`.

You can also use a project-specific annotation:

```java
package com.example.shared.persistence;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.TYPE)
@Retention(RetentionPolicy.RUNTIME)
public @interface SqlRepository {
}
```

```java
@SqlRepository
public interface CustomerMapper {
    // Methods with corresponding mapped statements.
}
```

```java
@MapperScan(
        basePackages = "com.example.shared.persistence",
        annotationClass = SqlRepository.class)
```

In this approach, the scanner is instructed to read the custom annotation. A custom annotation does not automatically become a bean registration mechanism without corresponding scan configuration.

Choosing explicit filters helps when a shared package contains many kinds of interfaces, though a dedicated mapper package is usually easier to maintain than a broad scope with many exclusions.

## 9. Filtering by Marker Interface

Another mechanism uses `markerInterface`:

```java
public interface SqlMapper {
}
```

```java
public interface CustomerMapper extends SqlMapper {
    // Mapper methods.
}
```

```java
@MapperScan(
        basePackages = "com.example.shop.persistence",
        markerInterface = SqlMapper.class)
```

Only use an empty marker interface or one intentionally designed for this role. Do not casually add business methods to the marker for every mapper to inherit, as MyBatis may need to treat those methods as part of the mapper contract.

If configuring multiple filters simultaneously, understand how the scanner combines them; do not assume they always express an "all must match" condition. When a single filter suffices, avoid unnecessary configuration.

## 10. Mapper Bean Registration Differs from XML Loading

Switching the example to SQL in XML, the interface can be:

```java
@Mapper
public interface CustomerMapper {
    String findDisplayNameById(@Param("id") long id);
}
```

Resource `src/main/resources/mybatis/mapper/CustomerMapper.xml`:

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

XML loading configuration for this layout:

```yaml
mybatis:
  mapper-locations: classpath*:mybatis/mapper/**/*.xml
```

If using an unfiltered `@MapperScan`, `@Mapper` on the interface above can be omitted.

Two processes to distinguish:

| Process | Result |
|---|---|
| Interface scanning | Proxy bean `CustomerMapper` exists in Spring |
| Mapper XML loading | Statement `namespace.id` exists in MyBatis configuration |

MyBatis also has a convention to look for XML along the same package path as the interface in some registration paths. However, do not assume the scanner automatically finds every XML in arbitrary folders. With a `mybatis/mapper` layout, configuring `mapper-locations` makes resource loading explicit.

Once SQL is placed in XML, do not keep a duplicate annotation definition for the same method just as a "fallback." Pick a clear owner for each statement to avoid duplicate definition errors or hard-to-trace behavior.

## 11. Injecting Mappers into Services

```java
package com.example.shop.application;

import com.example.shop.persistence.mapper.CustomerMapper;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CustomerService {
    private final CustomerMapper customerMapper;

    public CustomerService(CustomerMapper customerMapper) {
        this.customerMapper = customerMapper;
    }

    @Transactional(readOnly = true)
    public String loadDisplayName(long id) {
        return customerMapper.findDisplayNameById(id);
    }
}
```

Constructor injection makes dependencies explicit. The service does not need to call `SqlSessionFactory.openSession()` to obtain a mapper each time.

Mapper scanning does not automatically create business transaction boundaries across operations. If multiple mapper calls must commit or roll back together, the service must be configured with transactions matching the datasource/factory in use.

## 12. Multiple Factories Require Scanning by Group

If there are multiple `SqlSessionFactory` beans, do not let a scanner pick a bean arbitrarily. Bind each package to its factory or template:

```java
@Configuration
@MapperScans({
    @MapperScan(
            basePackages = "com.example.orders.mapper",
            sqlSessionTemplateRef = "ordersSqlSessionTemplate"),
    @MapperScan(
            basePackages = "com.example.reporting.mapper",
            sqlSessionTemplateRef = "reportingSqlSessionTemplate")
})
public class MapperGroupsConfig {
}
```

`MapperScans` and `MapperScan` belong to `org.mybatis.spring.annotation`. The example assumes the two templates have already been created with their corresponding factories/datasources.

`sqlSessionFactoryRef` can be used instead of `sqlSessionTemplateRef` when that is the chosen binding style:

```java
@MapperScan(
        basePackages = "com.example.orders.mapper",
        sqlSessionFactoryRef = "ordersSqlSessionFactory")
```

Having each factory load only its own group's XML helps catch cross-wiring early. Simply placing `@Primary` on one factory does not replace grouping mappers.

If multiple datasources cause auto-configuration to no longer resolve a single suitable candidate, configure the infrastructure beans explicitly. Scan annotations do not automatically construct an entire multi-datasource setup.

## 13. Avoiding Duplicate Scans and Bean Name Collisions

Configuration sources that can overlap:

- `@MapperScan` on the application class and another `@MapperScan` on a configuration class scanning the same package.
- A broad scanner covering a package already bound by a separate scanner to another factory.
- A mapper already registered via `MapperFactoryBean` while still inside a scan scope.
- A library module's configuration scanning a package overlapping the host application.

Keep one registration owner for each mapper group.

Two interfaces with the same simple name in different packages, such as `orders.mapper.CustomerMapper` and `reporting.mapper.CustomerMapper`, can also generate colliding default bean names. You can name interfaces to reflect their group, register explicitly with distinct bean names, or use a naming strategy supported by the project.

Do not enable bean overriding just to make the error disappear. Determine which factory the mapper ends up using and whether it points to the right data source.

## 14. Verifying That a Mapper Is Registered Properly

A test inside the Spring context can verify both the bean and the statement:

```java
@SpringBootTest
class MapperRegistrationTest {
    @Autowired
    private ApplicationContext applicationContext;

    @Autowired
    private SqlSessionFactory sqlSessionFactory;

    @Test
    void customerMapperIsRegisteredWithStatement() {
        assertNotNull(applicationContext.getBean(CustomerMapper.class));

        assertTrue(sqlSessionFactory.getConfiguration()
                .hasMapper(CustomerMapper.class));

        assertTrue(sqlSessionFactory.getConfiguration().hasStatement(
                "com.example.shop.persistence.mapper.CustomerMapper.findDisplayNameById"));
    }
}
```

The annotations and assertions use Spring Boot Test, Spring injection, and JUnit Jupiter. The test needs an appropriately configured datasource for the test environment.

These three checks have distinct meanings:

1. The bean exists in Spring.
2. The interface is in the factory's MyBatis registry.
3. The specific statement has been loaded.

Follow this with a real query test on prepared data to verify SQL, schema, and result mapping. With multiple factories, inject factories by qualifier and verify the mapper actually reads the right source rather than checking only a default factory.

If lazy initialization is enabled, context startup may not initialize every mapper. Tests retrieving beans and invoking required methods help uncover errors deferred until first use.

## 15. Distinguishing Common Errors

| Symptom | Cause categories to check |
|---|---|
| No `CustomerMapper` bean | Interface outside scan scope, missing filter marker, or config not loaded |
| Bean exists but `Invalid bound statement (not found)` | XML/annotation lacks statement, wrong namespace/ID, or mapper bound to wrong factory |
| No factory/template | Datasource or auto-configuration conditions not met |
| Multiple mapper beans of the same type | Duplicate registration or intentional multiple mappers missing qualifier |
| Bean name conflict | Two interfaces with same default name or overlapping scanners |
| Non-mapper interface gets proxied | `@MapperScan` scope too broad or missing filter |
| Works in IDE but fails in artifact | XML or mapper module not packaged properly |
| SQL runs but data comes from wrong source | Mapper linked to wrong factory/template |

An effective diagnostic sequence:

1. Identify which package the interface is in and which scanner owns it.
2. Check whether the scanner is active, what filters it uses, and which factory/template it targets.
3. Check whether XML or annotations provide the statement with the exact ID.
4. Check actual resources on the running build's classpath.
5. Execute a query with verifiable data to confirm the full integration path.

For auto-configuration issues, Spring Boot's condition evaluation report in debug mode helps show which configurations applied or backed off. Do not deduce behavior solely from an annotation appearing in source code.

## 16. Project Conventions to Adopt

Choose one primary registration approach per mapper group and keep dedicated packages for mappers. With default scanning, mark interfaces with `@Mapper` within the appropriate scope; with explicit scanning, declare intentional packages and filters, and link factories/templates when the application has multiple groups.

After beans are registered, still verify statements, schema, and transactions. Keeping these steps distinct makes adding new mappers or moving packages predictable and makes MyBatis errors in Spring Boot much easier to diagnose accurately.