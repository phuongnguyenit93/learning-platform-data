# Registering Mappers with @MapperScan

`@MapperScan` instructs MyBatis-Spring to locate Mapper interfaces in the specified packages and register them as Spring beans. This allows services to inject Mappers without manually opening a `SqlSession` or writing implementation classes for the interfaces.

Mapper registration is separate from loading SQL. For a method to run, the application must simultaneously scan the right interfaces, bind the right `SqlSessionFactory` or `SqlSessionTemplate`, and load the corresponding MyBatis mapped statements.

## 1. The Outcome of Mapper Scanning

Suppose you have an interface:

```java
package example.persistence.mapper;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

public interface ProductMapper {
    @Select("SELECT id, name FROM product WHERE id = #{id}")
    ProductRow findById(@Param("id") long id);
}
```

A scan configuration:

```java
package example.config;

import org.mybatis.spring.annotation.MapperScan;
import org.springframework.context.annotation.Configuration;

@Configuration
@MapperScan("example.persistence.mapper")
public class MapperConfig {
}
```

MyBatis-Spring does not look for a hand-written `ProductMapperImpl` class. It registers a mechanism to create a Mapper proxy via `MapperFactoryBean`, then supplies that object to the Spring container.

```text
@MapperScan
    |
    +-- finds ProductMapper interface
    |
    +-- registers bean that creates the Mapper
    |
    +-- Mapper proxy uses SqlSessionTemplate
    |
    +-- service receives injected ProductMapper
```

This example assumes the application already has suitable MyBatis-Spring infrastructure, specifically an identifiable factory or template. Simply adding `@MapperScan` to an application that lacks a data source and factory is not enough to execute SQL.

## 2. The Configuration Must Be in the Spring Context

`@MapperScan` is typically placed on a `@Configuration` class or the startup class of a Spring Boot application. That class must be loaded by Spring via component scan, `@Import`, or an equivalent configuration mechanism.

```java
@Configuration
@MapperScan(basePackages = "example.persistence.mapper")
public class PersistenceMapperConfig {
}
```

If the Java file exists on disk but the configuration class lies outside the application's scan scope, the annotation does not take effect automatically. When a missing Mapper bean error occurs, also verify that the class carrying `@MapperScan` is actually registered.

The `value` attribute is shorthand for the package scope; writing `basePackages` is usually clearer when the configuration includes additional options.

## 3. Choosing Scan Packages Explicitly

### 3.1. A Dedicated Package for Mappers

```java
@MapperScan(basePackages = "example.persistence.mapper")
```

The simplest approach is to dedicate this package to Mapper interfaces. With the default scan behavior, not every interface needs `@Mapper`.

Do not scan an overly broad root package just to be sure nothing is missed. Without filters, non-Mapper interfaces within the scanned scope may also be treated as registration candidates, causing extra beans or confusing mapping errors.

### 3.2. Multiple Packages

```java
@MapperScan(basePackages = {
        "example.catalog.persistence.mapper",
        "example.order.persistence.mapper"
})
```

A package list makes it clear which data groups need registration. If they use different factories, do not lump them into a single undifferentiated scan; split the resource-binding configuration as shown in the multiple-data-source section below.

### 3.3. Using a Class or Interface to Specify the Package

```java
@Configuration
@MapperScan(basePackageClasses = ProductMapper.class)
public class MapperConfig {
}
```

`basePackageClasses` uses the package containing the specified type as the scan root. It does not mean only `ProductMapper` is registered.

This avoids hardcoding package names as strings, which helps with IDE refactoring. You can place a marker type inside the target package, while still ensuring non-Mapper interfaces are not accidentally registered.

## 4. Distinguishing @MapperScan, @Mapper, and Component Scan

| Component | Role |
|---|---|
| `@MapperScan` | Configures finding and registering a group of Mapper interfaces in Spring |
| `@Mapper` | Marks an interface as a Mapper; can be used by a compatible scanner as a filter |
| `@ComponentScan` | Scans regular Spring components; does not replace Mapper proxy creation |

In a manually configured Spring application, merely placing `@Mapper` on an interface does not mean regular Spring component scanning will automatically create a Mapper bean. You need MyBatis-Spring's mapper scanning or explicit registration mechanism.

With the MyBatis Spring Boot starter, auto-configuration can scan interfaces annotated with `@Mapper` within the appropriate scope. If you choose to declare `@MapperScan` explicitly, design the scan scope to cover the whole application rather than assuming automatic scanning will continue picking up any missing packages.

It is not mandatory to use both `@Mapper` and `@MapperScan` in a dedicated Mapper package. Pick one clear convention for the project:

- Scan a package containing only Mappers without requiring a marker on each interface.
- Scan a broader scope with a filter, registering only interfaces marked appropriately.

What must be avoided is each module using a different convention where nobody can tell which scanner registered which interface.

## 5. Filtering with annotationClass

If a package contains several kinds of interfaces, you can require scanning only interfaces carrying a specific annotation:

```java
import org.apache.ibatis.annotations.Mapper;
import org.mybatis.spring.annotation.MapperScan;
import org.springframework.context.annotation.Configuration;

@Configuration
@MapperScan(
        basePackages = "example.persistence",
        annotationClass = Mapper.class
)
public class MapperConfig {
}
```

Mappers to be registered must be annotated:

```java
@Mapper
public interface ProductMapper {
    ProductRow findById(@Param("id") long id);
}
```

In this configuration, an interface without `@Mapper` can be skipped even if it sits in the right package. This is an important difference from default scanning that requires no annotation.

You can also use a project-specific annotation:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.TYPE)
@Retention(RetentionPolicy.RUNTIME)
public @interface PersistenceMapper {
}
```

```java
@MapperScan(
        basePackages = "example.persistence",
        annotationClass = PersistenceMapper.class
)
```

Once a custom annotation is chosen, apply it consistently on the desired interfaces. The annotation does not generate SQL by itself; mapped statements must still be defined via XML or SQL annotations.

## 6. Filtering with markerInterface

Another option is to have Mappers extend a marker interface:

```java
public interface ApplicationMapper {
}
```

```java
public interface ProductMapper extends ApplicationMapper {
    ProductRow findById(@Param("id") long id);
}
```

```java
@MapperScan(
        basePackages = "example.persistence",
        markerInterface = ApplicationMapper.class
)
```

With this approach, inheritance helps the scanner recognize the Mapper group. The marker should stay simple and avoid accidentally pulling in methods that lack a SQL mapping strategy.

If multiple filter criteria are declared simultaneously, understand how the scanner combines filters rather than assuming it is an "must satisfy all" condition. For typical configurations, choosing a single clear identification convention is easier to verify.

There is no need to combine every scanning feature in a small project. A dedicated package is often enough; annotations or markers are helpful when module structure requires explicit classification.

## 7. Registering an Interface Does Not Mean Loading Mapper XML

Java Mapper example:

```java
package example.persistence.mapper;

import org.apache.ibatis.annotations.Param;

public interface ProductMapper {
    ProductRow findById(@Param("id") long id);
}
```

Corresponding Mapper XML:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
        PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
        "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.persistence.mapper.ProductMapper">

    <select id="findById" resultType="example.persistence.mapper.ProductRow">
        SELECT id, name
        FROM product
        WHERE id = #{id}
    </select>

</mapper>
```

All of the following conditions must be met:

- The namespace matches the fully qualified name of the Mapper interface.
- The statement ID matches the corresponding method, here `findById`.
- The XML is on the classpath and loaded by MyBatis.
- The `ProductRow` model has a structure compatible with the chosen mapping.

By convention, MyBatis can look for XML placed at the same classpath location and with the same name as the Mapper. If resources are organized separately under `mapper/`, `mapperLocations` or the corresponding starter setting must cover that location.

Example using the MyBatis Spring Boot starter configuration mechanism:

```yaml
mybatis:
  mapper-locations: classpath*:mapper/**/*.xml
```

`@MapperScan` takes Java package names, whereas `mapper-locations` takes resource location patterns. Do not put `classpath*:mapper/**/*.xml` into `basePackages` and do not put interface package names into resource properties as if the two concepts were identical.

If a method already provides SQL via `@Select`, do not simultaneously define an XML statement with the same ID under the same namespace without deliberate intent and proper configuration. Duplicate statement registration can cause startup failures.

## 8. Injecting and Using a Mapper

The service only needs to depend on the interface:

```java
package example.service;

import example.persistence.mapper.ProductMapper;
import example.persistence.mapper.ProductRow;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ProductService {
    private final ProductMapper productMapper;

    public ProductService(ProductMapper productMapper) {
        this.productMapper = productMapper;
    }

    @Transactional(readOnly = true)
    public ProductRow findProduct(long id) {
        return productMapper.findById(id);
    }
}
```

In the example, `ProductRow` can be a JavaBean with two properties `Long id` and `String name`. The service is managed by Spring, and the method must be called through the proxy for declarative transactions to take effect.

Do not write `new ProductMapper()` and do not open another `SqlSession` just to obtain the same Mapper again inside the service. The injected Mapper goes through MyBatis-Spring's session management mechanism.

`@MapperScan` also does not automatically make every service method transactional. Choose `@Transactional` boundaries according to business units, especially when multiple write operations must succeed or fail together.

## 9. Explicitly Selecting SqlSessionFactory or SqlSessionTemplate

If there is only one matching MyBatis setup, the scanner can usually link Mappers to the corresponding bean. When the configuration has multiple factories or templates, specify the target explicitly.

### 9.1. Binding by Factory

```java
@MapperScan(
        basePackages = "example.catalog.persistence.mapper",
        sqlSessionFactoryRef = "catalogSqlSessionFactory"
)
```

### 9.2. Binding by Template

```java
@MapperScan(
        basePackages = "example.catalog.persistence.mapper",
        sqlSessionTemplateRef = "catalogSqlSessionTemplate"
)
```

The `...Ref` values are **Spring bean names**, not class names or resource paths. The referenced bean must exist in the context.

The two snippets illustrate two ways of binding. Choose the one suited to your architecture instead of setting both attributes to mismatched beans and expecting the scanner to resolve it.

Binding by template is especially useful when the application has created a template with a specific Executor configuration. Scanning a Mapper does not automatically turn an ordinary template into a batch template.

## 10. Multiple DataSources: Separating Scan Scope and Transactions

Suppose an application has two groups:

| Mapper Group | Desired Factory | Corresponding Transaction Manager |
|---|---|---|
| `example.catalog.persistence.mapper` | `catalogSqlSessionFactory` | `catalogTransactionManager` |
| `example.order.persistence.mapper` | `orderSqlSessionFactory` | `orderTransactionManager` |

The scans can be organized as follows:

```java
import org.mybatis.spring.annotation.MapperScan;
import org.mybatis.spring.annotation.MapperScans;
import org.springframework.context.annotation.Configuration;

@Configuration
@MapperScans({
        @MapperScan(
                basePackages = "example.catalog.persistence.mapper",
                sqlSessionFactoryRef = "catalogSqlSessionFactory"
        ),
        @MapperScan(
                basePackages = "example.order.persistence.mapper",
                sqlSessionFactoryRef = "orderSqlSessionFactory"
        )
})
public class MultiDatabaseMapperConfig {
}
```

The example assumes the two factories have already been created with the right data sources. Services operating on business units of each source must select the matching transaction manager, for instance:

```java
@Transactional(transactionManager = "catalogTransactionManager")
public void renameProduct(long id, String name) {
    productMapper.rename(id, name);
}
```

Selecting the right factory for Mappers and selecting the right transaction manager for services are related tasks, but one does not replace the other. A Mapper scan annotation does not create atomic transactions across multiple databases.

Avoid overlapping scan scopes that cause the same interface to be registered multiple times or bound to unclear infrastructure.

## 11. Bean Names and the Risk of Duplicate Registration

Under the common default naming convention, `ProductMapper` gets a bean name like `productMapper`. If two packages both contain an interface with the same simple name, scanning both can cause a bean name conflict.

Organizational solutions include giving interfaces distinct names, separating contexts appropriately, or using a bean naming strategy via `nameGenerator` when the project requires it. Do not solve this by enabling bean overriding without knowing which Mapper is being replaced.

Another source of duplication is combining multiple ways of registering the same interface: package scanning, manual `MapperFactoryBean` declarations, and scan configurations in submodules. When encountering skipped-registration warnings or Mapper bean conflicts, determine which place owns registration.

## 12. Diagnosing by Failure Stage

| Symptom | Points to Check |
|---|---|
| Cannot inject Mapper bean | Is the configuration class loaded, is the package right, did a filter exclude the interface? |
| Multiple ambiguous beans | Duplicate scans, bean name collisions, or multiple configurations registering the same type |
| Missing factory/template or ambiguous bean selection | `sqlSessionFactoryRef`, `sqlSessionTemplateRef`, and actual beans in context |
| Injected successfully, but mapped statement not found | Namespace, statement ID, XML on classpath, and `mapperLocations` pattern |
| Mapper accesses the wrong database | Scan binding to factory/template and underlying data source |
| Write does not join the expected transaction | Transaction manager, data source, and proxy-based service invocation |
| Non-Mapper business interface gets registered | Scan scope too wide or missing appropriate filter |

Categorizing by stage helps avoid fixing the wrong layer. Missing bean errors typically belong to Spring registration; missing statement errors belong to SQL loading and identification; rollback failures require inspecting transaction and resource configuration.

## 13. A Brief Verification Routine

After configuring the scan, verify with a real Mapper and a small query:

1. Start the Spring context with the actual data configuration needed.
2. Constructor-inject the Mapper into a service or test component.
3. Call a method with a clear mapped statement and controlled test data.
4. Observe the query running against the right data source and mapping results properly.
5. If multiple factories exist, test a representative Mapper from each scan group.

Checking only that the context starts up is not enough to prove every XML file was found or every Mapper method has a statement. A real invocation verifies the entire chain of interface registration, factory selection, SQL loading, and result mapping.

A maintainable `@MapperScan` setup needs clear boundaries, a consistent convention for identifying Mappers, and explicit resource bindings when the architecture grows complex. With that in place, services depend only on interfaces, while MyBatis-Spring handles creating proxies and managing sessions behind the scenes.
