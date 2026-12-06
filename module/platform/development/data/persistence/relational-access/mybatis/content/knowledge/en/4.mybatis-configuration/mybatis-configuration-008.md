# Defining Short Names for Java Types with typeAliases

## 1. What Problem Do Type Aliases Solve?

In the MYBATIS module, applications write SQL explicitly and declare how parameters and results map to Java objects. When multiple Mappers reference classes with long package names, XML quickly fills up with repeated strings like `example.shop.product.model.ProductView` in `resultType`, `parameterType`, or `resultMap`.

`typeAliases` lets you register a short name representing a Java type inside MyBatis configuration. For instance, `ProductView` can stand in for `example.shop.product.model.ProductView`. It is a tool for making configuration more readable and maintainable without altering mapping semantics or SQL.

This lesson belongs to the **Configuration** chapter and focuses on alias registration, effective scope, naming rules, and conflict handling. Mappers, result maps, TypeHandlers, and Spring Boot integration illustrate where aliases take effect.

After this lesson, you will be able to:

- Declare explicit aliases and use them in Mapper XML.
- Distinguish registration by class name, package scanning, and the `@Alias` annotation.
- Explain case-insensitivity rules and registry scope.
- Recognize built-in aliases for common Java types.
- Diagnose alias-not-found errors and duplicate registration conflicts.

## 2. From Short Name to Java Class

Without an alias:

```xml
<select id="findById"
        parameterType="long"
        resultType="example.shop.product.model.ProductView">
  SELECT id, name, unit_price
  FROM product
  WHERE id = #{id}
</select>
```

After registering alias `ProductView`, you can write:

```xml
<select id="findById" parameterType="long" resultType="ProductView">
  SELECT id, name, unit_price
  FROM product
  WHERE id = #{id}
</select>
```

Both declarations resolve to the same result class. In this example, `long` is also a built-in alias; differences between primitives and wrappers are explained later.

Conceptually:

```mermaid
flowchart LR
    A[String ProductView in Mapper XML] --> B[Configuration's TypeAliasRegistry]
    B --> C[Class ProductView]
    C --> D[Result mapping metadata]
    D --> E[Instantiate and populate objects when reading results]
```

When analyzing an attribute expecting a Java type, MyBatis can resolve the name via the alias registry. If the string is not a registered alias, the resolver can also try treating it as a fully qualified class name. Thus, using fully qualified class names remains a valid option.

An alias only helps MyBatis locate the right `Class`. It does not add missing constructors, setters, SQL columns, or TypeHandlers for arbitrary data types.

## 3. Which Names Do Aliases Not Replace?

| Component | Example | Is It a Type Alias? |
| --- | --- | --- |
| Result type | `resultType="ProductView"` | Can be an alias |
| Parameter type | `parameterType="ProductFilter"` | Can be an alias |
| Result map target type | `<resultMap type="ProductView">` | Can be an alias |
| Mapper namespace | `example.shop.product.ProductMapper` | Is a namespace; for Mapper interfaces, typically the fully qualified interface name |
| Statement ID | `findByFilter` | Is a statement ID within the namespace |
| Result map reference | `resultMap="productViewMap"` | Is a mapping ID, not a class alias |
| SQL parameter name | `#{minPrice}` | Is a path to a parameter value |
| Table/column names | `product`, `unit_price` | Are database SQL identifiers |

Valid example:

```xml
<mapper namespace="example.shop.product.ProductMapper">
  <resultMap id="productViewMap" type="ProductView">
    <id property="id" column="id"/>
    <result property="name" column="name"/>
    <result property="unitPrice" column="unit_price"/>
  </resultMap>

  <select id="findById" resultMap="productViewMap">
    SELECT id, name, unit_price
    FROM product
    WHERE id = #{id}
  </select>
</mapper>
```

Here, `ProductView` is a type alias, while `productViewMap` is a mapping ID. Changing `resultMap="productViewMap"` to `resultMap="ProductView"` does not mean "use the result class via alias"; MyBatis will look for a result map with that ID.

For a Mapper interface, do not replace the namespace with an alias for the interface. MyBatis does not expand a shortened namespace via the type registry in place of the fully qualified interface name.

## 4. Explicit Alias Declaration

Place `typeAliases` inside `mybatis-config.xml`:

```xml
<typeAliases>
  <typeAlias alias="ProductView"
             type="example.shop.product.model.ProductView"/>
  <typeAlias alias="ProductFilter"
             type="example.shop.product.query.ProductFilter"/>
</typeAliases>
```

This fits when there are few types or you want strict control over names exposed in XML. The short name can differ from the class name, for example:

```xml
<typeAlias alias="ProductCard"
           type="example.shop.product.model.ProductView"/>
```

XML then uses `ProductCard` to refer to `ProductView`. Only pick a different name when it clarifies role; overly generic names like `Data` obscure which type is actually referenced.

### Position in Overall Configuration

The relative order to preserve is:

```text
properties → settings → typeAliases → typeHandlers
→ extension factories → plugins → environments
→ databaseIdProvider → mappers
```

Unused sections may be omitted. When aliases are present, place them before sections that reference them in the document. Do not put `typeAliases` after `mappers` just because the XML tags remain balanced; MyBatis configuration structure enforces a specific ordering rule.

Use only one `typeAliases` container at the root level, with multiple declarations inside it.

## 5. Registering by Class and by Package

### 5.1. Omitting the alias Attribute, Keeping type

```xml
<typeAliases>
  <typeAlias type="example.shop.product.model.ProductView"/>
</typeAliases>
```

When registering a class this way, the default name is taken from the class's simple name unless the class carries `@Alias` to specify another name. For `ProductView` without the annotation, you can reference alias `ProductView`.

This differs from declaring both `alias` and `type` explicitly: when a concrete alias is provided in XML configuration, that specified name is used for that registration.

### 5.2. Package Scanning

```xml
<typeAliases>
  <package name="example.shop.product.model"/>
  <package name="example.shop.product.query"/>
</typeAliases>
```

MyBatis scans matching classes within the package scope to register short names. For regular top-level classes without `@Alias`, the alias is based on the simple class name.

This reduces configuration lines when there are many DTOs or data models. In return, you must manage name collisions as packages grow. For example, `sales.User` and `support.User` share the same simple name, so one registry cannot distinguish both under the alias `User`.

The default alias scanner skips types such as interfaces, anonymous classes, and member classes. Do not assume every nested type inside a class is registered just because the outer package is scanned. To reference a special type, verify actual registration or use an appropriate class name.

### 5.3. Scanning the Right Target

| Package Scan Location | Target |
| --- | --- |
| `typeAliases/package` | Registers short names for Java types |
| `typeHandlers/package` | Registers data conversion handlers |
| `mappers/package` | Registers Mapper interfaces |

Scanning `example.shop.product.model` under `typeAliases` does not create Mapper proxies. Scanning Mappers also does not automatically give every application DTO an alias.

## 6. The @Alias Annotation

```java
package example.shop.product.model;

import org.apache.ibatis.type.Alias;

@Alias("ProductCard")
public class ProductView {
    // Properties and accessors of the result object.
}
```

Once the class is registered by class or package scan, `ProductCard` is used instead of the default name derived from `ProductView`.

Crucially, **the annotation does not trigger registration on its own**. Simply adding `@Alias` to source code without registering the class or scanning its package will not make the class appear in MyBatis configuration.

The annotation is useful when:

- Classes with identical simple names need distinct aliases.
- You want to keep an alias stable while the Java class name may change.
- You accept coupling the model class to a MyBatis annotation.

Explicit XML declaration is useful when you want to keep DTOs independent of MyBatis or see the full alias set directly in configuration. Combining both for every class is unnecessary.

The class in this section is an annotated variant. When using it in an application, stay consistent on whether XML uses `ProductCard` or registers another explicit alias. Do not copy only the annotation while leaving references to the default name without checking the registry.

## 7. Naming Rules and Effective Scope

### 7.1. Case-Insensitivity for Aliases

The alias registry treats names case-insensitively. Once `ProductView` is registered, names like `productview` or `PRODUCTVIEW` resolve to the same alias.

This is not an excuse to mix casing arbitrarily. Stick to a consistent convention in XML, such as writing `ProductView` just like the Java class name.

This rule applies to registered aliases. Fully qualified class names are resolved by the classloader under Java class-naming rules; do not infer that you can arbitrarily alter the casing of `example.shop.product.model.ProductView`.

### 7.2. One Name Cannot Represent Two Different Classes

Suppose you have:

```text
example.sales.User
example.support.User
```

If both are scanned with default alias `User`, MyBatis has no way to choose based on Mapper namespace. Registering an alias that already points to a different class normally triggers a conflict error.

You can assign explicit names:

```xml
<typeAliases>
  <typeAlias alias="SalesUser" type="example.sales.User"/>
  <typeAlias alias="SupportUser" type="example.support.User"/>
</typeAliases>
```

Or put distinct `@Alias` annotations on each class. Changing `User` to `USER` for the second class does not resolve the conflict because aliases are case-insensitive.

Re-registering the same name for the exact same class may be accepted; do not assume every duplicate declaration throws immediately. What to avoid is overlapping configuration sources mapping one name to different classes.

### 7.3. The Registry Belongs to Configuration

Aliases belong to a `Configuration`'s `TypeAliasRegistry`. Multiple Mappers in the same configuration share that registry; aliases are not isolated per Mapper namespace.

Two factories with independent `Configuration` objects can have different alias sets. Registering an alias in Factory A does not make it exist in Factory B. In multi-datasource applications, verify which factory each Mapper uses.

If an application intentionally shares one `Configuration` object across multiple factories, the registry is also tied to that shared object. Do not assume creating another factory copies the registry into an independent instance.

## 8. Common Built-In Aliases

MyBatis pre-registers many names for common Java types. Some examples:

| Alias | Java Type |
| --- | --- |
| `string` | `java.lang.String` |
| `int`, `integer` | `java.lang.Integer` |
| `_int`, `_integer` | `int` |
| `long` | `java.lang.Long` |
| `_long` | `long` |
| `boolean` | `java.lang.Boolean` |
| `_boolean` | `boolean` |
| `double` | `java.lang.Double` |
| `_double` | `double` |
| `bigdecimal`, `decimal` | `java.math.BigDecimal` |
| `date` | `java.util.Date` |
| `object` | `java.lang.Object` |
| `map` | `java.util.Map` |
| `hashmap` | `java.util.HashMap` |
| `list` | `java.util.List` |
| `arraylist` | `java.util.ArrayList` |
| `collection` | `java.util.Collection` |

An easy point of confusion is that `int` in MyBatis aliases points to wrapper `Integer`, whereas `_int` points to primitive `int`. The same applies to `long` and `_long`. This is an alias convention, not a Java variable-naming rule.

Do not define business aliases colliding with built-in names to redirect them to other classes. The registry does not treat that as an arbitrary override mechanism.

### resultType Is the Element Type, Not the Entire List

For a method returning `List<ProductView>`, XML typically writes:

```xml
<select id="findAll" resultType="ProductView">
  SELECT id, name, unit_price
  FROM product
</select>
```

Do not write `resultType="list"` simply because the Java method returns a list. MyBatis needs to know the type of the object built from each result row. The outer collection is handled by the session API or Mapper return type.

Aliases do not carry full Java generic syntax. Do not register or write `resultType="List<ProductView>"` expecting MyBatis to parse it as a Java signature.

For a nested collection inside a result map, `javaType` and `ofType` also serve distinct roles:

```xml
<collection property="items" javaType="arraylist" ofType="OrderItem">
  <!-- Map properties of each element. -->
</collection>
```

This is an illustrative snippet requiring a parent class with an `items` property and a corresponding `OrderItem` alias/class to run. `javaType` specifies the collection type, while `ofType` specifies the element type.

## 9. Complete Plain Java Example

This example searches products by minimum price, using aliases for both input and result objects. The application needs MyBatis, a PostgreSQL JDBC driver, and a matching database. SQL uses PostgreSQL's `LIMIT`; adjust the row-limiting clause if changing DBMS.

### 9.1. Illustrative Application Layout

```text
src/main/java/example/shop/
├── Bootstrap.java
└── product/
    ├── ProductMapper.java
    ├── model/ProductView.java
    └── query/ProductFilter.java

src/main/resources/
├── mybatis-config.xml
└── mapper/ProductMapper.xml
```

This is a layout for a standalone practice app. `src/main/resources` does not appear in resource names at runtime.

### 9.2. Input Class

```java
package example.shop.product.query;

import java.math.BigDecimal;

public class ProductFilter {
    private BigDecimal minPrice;
    private int limit;

    public BigDecimal getMinPrice() {
        return minPrice;
    }

    public void setMinPrice(BigDecimal minPrice) {
        this.minPrice = minPrice;
    }

    public int getLimit() {
        return limit;
    }

    public void setLimit(int limit) {
        this.limit = limit;
    }
}
```

### 9.3. Result Class

```java
package example.shop.product.model;

import java.math.BigDecimal;

public class ProductView {
    private Long id;
    private String name;
    private BigDecimal unitPrice;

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

    public BigDecimal getUnitPrice() {
        return unitPrice;
    }

    public void setUnitPrice(BigDecimal unitPrice) {
        this.unitPrice = unitPrice;
    }
}
```

Neither class uses `@Alias`; short names are registered explicitly in XML below.

### 9.4. Central Configuration

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE configuration
  PUBLIC "-//mybatis.org//DTD Config 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-config.dtd">
<configuration>
  <properties>
    <property name="db.driver" value="org.postgresql.Driver"/>
  </properties>

  <typeAliases>
    <typeAlias alias="ProductView"
               type="example.shop.product.model.ProductView"/>
    <typeAlias alias="ProductFilter"
               type="example.shop.product.query.ProductFilter"/>
  </typeAliases>

  <environments default="local">
    <environment id="local">
      <transactionManager type="JDBC"/>
      <dataSource type="POOLED">
        <property name="driver" value="${db.driver}"/>
        <property name="url" value="${db.url}"/>
        <property name="username" value="${db.username}"/>
        <property name="password" value="${db.password}"/>
      </dataSource>
    </environment>
  </environments>

  <mappers>
    <mapper resource="mapper/ProductMapper.xml"/>
  </mappers>
</configuration>
```

URL, username, and password are passed via `Properties` when building the factory. Aliases are loaded before Mappers; configuration does not need `mapUnderscoreToCamelCase` because column mapping is written explicitly in the result map.

### 9.5. Mapper Interface

```java
package example.shop.product;

import java.util.List;
import example.shop.product.model.ProductView;
import example.shop.product.query.ProductFilter;

public interface ProductMapper {
    List<ProductView> findByFilter(ProductFilter filter);
}
```

The method takes one JavaBean without wrapping it in `@Param`, so XML accesses `minPrice` and `limit` directly. If changed to `@Param("filter")`, the parameter structure is wrapped under that name; expressions and parameter paths must change accordingly. Aliases do not adapt parameter paths automatically when a method signature changes.

### 9.6. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.shop.product.ProductMapper">
  <resultMap id="productViewMap" type="ProductView">
    <id property="id" column="id"/>
    <result property="name" column="name"/>
    <result property="unitPrice" column="unit_price"/>
  </resultMap>

  <select id="findByFilter"
          parameterType="ProductFilter"
          resultMap="productViewMap">
    SELECT id, name, unit_price
    FROM product
    <where>
      <if test="minPrice != null">
        unit_price &gt;= #{minPrice,jdbcType=DECIMAL}
      </if>
    </where>
    ORDER BY id
    LIMIT #{limit,jdbcType=INTEGER}
  </select>
</mapper>
```

Here `ProductFilter` and `ProductView` are aliases; `productViewMap` is a result map ID. Aliases shorten type names, while dynamic SQL still reads properties of the passed object.

`parameterType` can often be inferred or omitted in many cases, but is kept here to show alias placement. It does not cast arbitrary passed objects into `ProductFilter` and does not replace application input validation.

### 9.7. Bootstrap and Query Execution

```java
package example.shop;

import java.io.IOException;
import java.io.InputStream;
import java.math.BigDecimal;
import java.util.List;
import java.util.Properties;
import example.shop.product.ProductMapper;
import example.shop.product.model.ProductView;
import example.shop.product.query.ProductFilter;
import org.apache.ibatis.io.Resources;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;

public final class Bootstrap {
    private Bootstrap() {
    }

    public static SqlSessionFactory createFactory(Properties database)
            throws IOException {
        try (InputStream input = Resources.getResourceAsStream(
                "mybatis-config.xml")) {
            return new SqlSessionFactoryBuilder()
                    .build(input, "local", database);
        }
    }

    public static void main(String[] args) throws IOException {
        Properties database = new Properties();
        database.setProperty(
                "db.url", "jdbc:postgresql://localhost:5432/shop");
        database.setProperty("db.username", "shop_app");
        database.setProperty("db.password", "replace_with_local_password");

        SqlSessionFactory factory = createFactory(database);
        ProductFilter filter = new ProductFilter();
        filter.setMinPrice(new BigDecimal("100000.00"));
        filter.setLimit(20);

        try (SqlSession session = factory.openSession()) {
            List<ProductView> products = session.getMapper(ProductMapper.class)
                    .findByFilter(filter);
            for (ProductView product : products) {
                System.out.println(product.getName());
            }
        }
    }
}
```

The password is a placeholder; replace it with configuration for your practice environment. The service layer must validate that filter is non-null, limit is positive, and bounds are sensible before querying. Alias existence does not perform these business checks.

The factory is long-lived; the session is closed after work completes. For an application-created pool, also manage closing the pool on shutdown. That is independent of alias configuration.

Illustrative table:

```sql
CREATE TABLE product (
    id BIGINT PRIMARY KEY,
    name VARCHAR(200) NOT NULL,
    unit_price NUMERIC(18, 2) NOT NULL
);

INSERT INTO product (id, name, unit_price)
VALUES
    (1, 'Keyboard', 450000.00),
    (2, 'Notebook', 50000.00);
```

With the minimum price in the example, the query returns the keyboard product. If you rename the alias and update all usage sites properly, SQL and expected results remain unchanged.

## 10. Registering and Verifying via Java

### 10.1. Registering Before Loading Mappers

```java
org.apache.ibatis.session.Configuration configuration =
        new org.apache.ibatis.session.Configuration();

configuration.getTypeAliasRegistry().registerAlias(
        "ProductView", ProductView.class);
configuration.getTypeAliasRegistry().registerAlias(
        "ProductFilter", ProductFilter.class);
```

This example constructs metadata in Java without an environment for executing SQL. After registering aliases, the application loads the Mappers that need them per its configuration strategy.

Do not confuse creating this new `Configuration` with assuming it modifies a previously created factory. Each configuration object owns a separate registry unless the application deliberately shares that object.

### 10.2. Confirming Aliases on the Active Factory

```java
org.apache.ibatis.session.Configuration configuration =
        factory.getConfiguration();

Class<?> resolved = configuration.getTypeAliasRegistry()
        .resolveAlias("ProductView");

if (!ProductView.class.equals(resolved)) {
    throw new IllegalStateException("Alias does not point to expected type");
}
```

You can inspect entries via `getTypeAliases()` to observe the registry. Keys in that map may be stored in normalized lowercase form. Do not try mutating the returned map as a runtime alias-switching mechanism.

A successful alias check only confirms the name resolves to a class. It does not confirm Mappers are loaded, SQL is valid, or the database is reachable.

### 10.3. Do Not Change Aliases While Serving Requests

Aliases are typically resolved when MyBatis builds metadata. Once a result map or statement holds type information, modifying the registry does not rebuild that metadata automatically.

Complete registration before publishing the factory for multi-threaded use. If configuration must change, design a reload lifecycle and proper resource management; aliases are not a per-request or per-tenant type-switching mechanism.

## 11. Spring Boot Integration

When using an appropriate MyBatis starter, you can configure alias scanning via properties:

```properties
mybatis.type-aliases-package=example.shop.product.model,example.shop.product.query
mybatis.mapper-locations=classpath*:mapper/**/*.xml
```

This is configuration for the Spring Boot integration mechanism, not keys MyBatis core reads automatically from arbitrary files. The application still requires a DataSource and a Mapper interface registration mechanism.

For example, using `@MapperScan("example.shop.product")` on Spring configuration registers Mapper beans. That does not replace `type-aliases-package`:

- Alias scanning prepares type names for configuration.
- Mapper scanning prepares data-access contracts for injection into services.
- `mapper-locations` specifies where to load statement XML files.

If aliases are already managed in `mybatis-config.xml`, choose one clear configuration source rather than listing overlapping configurations across multiple places. With multiple manually configured factories, ensure each factory receives its required aliases/packages; do not assume a single shared property automatically applies to every manually built factory.

`@Alias` still requires the class to be registered or scanned into the specific configuration. Spring component scanning alone does not turn every `@Alias`-annotated class into an alias in every MyBatis factory.

## 12. Common Errors and Triage

| Symptom | Cause to Check | Resolution |
| --- | --- | --- |
| Cannot resolve `ProductView` | Alias not registered or active configuration differs from expected | Check the active factory's registry |
| Alias already exists pointing to another class | Two packages have classes with the same name, or alias collides with a built-in name | Use scoped names, `@Alias`, or fully qualified class names |
| `@Alias` present yet XML reports missing | Class was not scanned/registered | Add class or package registration |
| Changing casing still collides | Aliases are case-insensitive | Pick a genuinely different name |
| Fully qualified class name also fails | Wrong package, missing class/dependency, or bad packaging | Check classpath and actual class name |
| Alias resolves yet statement is missing | XML not loaded or namespace/ID mismatch | Check Mapper registration independently of aliases |
| Result map not found after using alias | Confusing `resultMap` attribute with `resultType` | Use the right result map ID or choose `resultType` |
| Result list maps incorrectly | Used `resultType="list"` instead of element type | Declare the object type for each row |
| Factory A works, Factory B fails | Alias registered only in one Configuration | Configure alias set properly for each factory |
| Runs in IDE but artifact fails with class error | Resource/class not packaged or missing dependency | Inspect packaged artifact contents and runtime classpath |

When reading exceptions, inspect the root cause as well. Alias-resolution failures can include classloading errors, not just typos in short names.

Temporarily using the fully qualified class name helps isolate issues: if the full name works while the alias does not, inspect alias registration. If both fail, inspect the classpath, class, and configuration context first.

## 13. Naming Conventions and Maintenance

Prefer role-descriptive names such as `ProductView`, `ProductFilter`, and `SalesCustomer` over `Data`, `Model`, or `Result` across many distinct classes. In multi-module systems, include business scope whenever simple-name collisions are possible.

Aliases can help keep XML stable when moving Java packages, because only the alias registration needs updating. However, that does not automatically update Mapper namespaces, XML paths, property names, or parameter structures. Refactoring still requires reviewing every changed contract.

You do not need an alias for every class just because the feature exists. For a rarely used type or one needing maximum clarity, the fully qualified class name can be easier to audit than an obscure alias.

Aliases are not a query optimization. They do not create indexes, change SQL, replace TypeHandlers for domain types, or control cache or batching. Their primary value is keeping metadata readable while pointing to the right Java types.

## 14. Self-Check Exercises

1. Apply the plain Java example in a test application. Verify that alias `ProductView` resolves to the right class before running a representative query.
2. Replace explicit declarations with package scanning for the example's two packages. Explain which aliases are formed and why the Mapper namespace does not need to change.
3. Add `@Alias("ProductCard")` to the result class, use class or package registration, and update XML accordingly. Distinguish how the annotation changes the default name versus registering an explicit alias in configuration.
4. Create two classes with the same simple name in two test packages. Observe the collision, then resolve it with two clearly scoped aliases; explain why changing casing alone is insufficient.
5. Intentionally write `resultMap="ProductView"` when only the alias exists and no result map has that name. Identify which registry or identifier is being looked up mistakenly.
6. Explain the difference between `int` and `_int`, and between `resultType="ProductView"` and `resultType="list"` when a Mapper returns `List<ProductView>`.
7. With two factories having independent Configurations, register an alias in only one and inspect both registries. Describe why the alias does not automatically carry over to the other factory.

Your solution is solid when you can point out where the short name is registered, which `Class` it points to, and whether the XML attribute in use expects a Java type or a different kind of identifier. Keeping those three clear makes writing Mappers, result maps, and application configuration far more consistent.