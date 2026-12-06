# Managing Dependencies and Resource Parsing Order

When a mapper includes a fragment from another mapper or references a shared resultMap, setting the right `refid` solves only part of the problem. The resource containing the definition must also be loaded into the right configuration, identifiers must match, and required dependencies must be present when MyBatis finalizes the statements.

In the **Reusable SQL** chapter of MYBATIS, dependency management keeps fragment sharing clear when an application has multiple XMLs, multiple modules, or multiple `SqlSessionFactory` instances. MyBatis still lets you write SQL actively and map Java data; configuration loading is the step that connects those definitions into executable mappers.

This lesson uses three resources: one defining shared SQL/resultMaps, one product read mapper, and one report mapper. SQL examples suit PostgreSQL. Resource paths are presented as illustrative application structure, not instructions to read or create files outside the lesson.

## 1. What dependencies does a reference create?

Suppose:

```xml
<include refid="example.shared.ProductSql.visibleProductQuery"/>
```

The calling statement depends on a fragment with that full identifier. The fragment in turn may include other fragments.

A simple graph:

```text
ProductReadMapper.xml
    → ProductSql.visibleProductQuery
        → ProductSql.productColumns
        → ProductSql.visibleScope

ProductReportMapper.xml
    → ProductSql.visibleProductQuery
    → ProductSql.productViewMap
```

Arrows mean "requires this definition to build or use the configuration," not an extra SQL query running per row.

Different dependency types include:

| Reference | Dependency to examine |
|---|---|
| `include refid` | SQL fragment registered under the exact identifier |
| `resultMap="..."` | Target ResultMap exists in the configuration |
| `extends="..."` | Base ResultMap can be resolved |
| `association/collection select="..."` | Statement fetching the relationship exists and accepts the right parameters |
| `type`, `resultType`, `javaType` | Java class or type alias can be resolved |
| `typeHandler` | Handler can be instantiated and registered appropriately |
| `cache-ref` if used | Referenced cache namespace has a corresponding configuration |

Not every type is looked up at the same time. Therefore, distinguish configuration loading errors from errors that appear only when a statement or relationship is actually used.

## 2. Distinguishing resource paths, namespaces, and IDs

Example structure:

```text
src/main/resources/
    mybatis/shared/ProductSql.xml
    mybatis/product/ProductReadMapper.xml
    mybatis/report/ProductReportMapper.xml
```

You can declare:

```text
Shared namespace: example.shared.ProductSql
Fragment:         visibleProductQuery
Full name:        example.shared.ProductSql.visibleProductQuery
```

Three kinds of names have distinct roles:

| Kind | Example | Where is it used? |
|---|---|---|
| Classpath path | `mybatis/shared/ProductSql.xml` | Resource loading configuration |
| Namespace | `example.shared.ProductSql` | Definition registration space |
| Local ID | `visibleProductQuery` | Fragment name within the namespace |
| Full identifier | `example.shared.ProductSql.visibleProductQuery` | Referencing from another namespace |

`refid` is not a file path. Renaming a file does not automatically update the namespace, and renaming a namespace does not automatically update full refids written elsewhere.

With the illustrative resources structure, runtime paths normally omit the `src/main/resources/` prefix. That is the source directory for packaging, whereas MyBatis configuration must point to the resource on the application classpath.

## 3. Four steps to keep distinct

```text
Discover resources
    → open and parse XML
    → register definitions
    → resolve dependencies, finalize statements
```

A file existing in source does not prove it is inside the packaged artifact. A resource being in the JAR does not prove the application's mapper-loading pattern selected it.

Likewise, readable XML does not mean every reference has a matching definition in the same configuration. And a finalized configuration does not prove the SQL syntax is valid for the database or that all runtime parameters are passed properly.

| Step | Example failure |
|---|---|
| Discovery | Pattern omits the shared directory |
| XML parsing | Invalid XML or unresolvable class name |
| Registration | Duplicate identifier across resources |
| Resolution | Include or resultMap points to a non-existent name |
| Later execution | Wrong parameter name, SQL alias, or actual data type |

Diagnosis should identify which step is failing before reordering files.

## 4. MyBatis has a mechanism to handle some out-of-order dependencies

Do not describe MyBatis as a strictly single-pass reader that rejects any reference located in a later resource.

During configuration building, MyBatis can hold aside certain incomplete components due to missing dependencies—such as a statement whose include fragment is not yet resolved or a resultMap missing a base definition. As more resources arrive and during configuration completion steps, these parts can be retried for resolution.

This allows many cross-reference cases to work even when a consuming resource is discovered before the providing resource.

However, that mechanism does not:

- Automatically scan the entire classpath to find an arbitrary unconfigured XML.
- Guess namespaces or fix misspelled refids.
- Share definitions between two independent `Configuration` instances.
- Make an invalid class name or type alias valid.
- Provide a stopping condition for an include cycle.

Do not rely on renaming a file to `00-Shared.xml` as the default fix for every reference error. First verify whether the definition is actually registered under the exact name.

## 5. Example data and result type

### 5.1. Schema

```sql
CREATE TABLE product (
    product_id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    product_name VARCHAR(150) NOT NULL,
    unit_price NUMERIC(15, 2) NOT NULL,
    deleted BOOLEAN NOT NULL DEFAULT FALSE
);

INSERT INTO product (
    product_id, tenant_id, product_name, unit_price, deleted
)
VALUES
    (101, 1, 'Sổ tay', 45000.00, FALSE),
    (102, 1, 'Bút máy', 120000.00, FALSE),
    (103, 1, 'Sản phẩm đã xóa', 80000.00, TRUE),
    (201, 2, 'Sản phẩm tenant khác', 60000.00, FALSE);
```

### 5.2. ProductView

```java
package example.products;

import java.math.BigDecimal;

public class ProductView {
    private Long id;
    private String name;
    private BigDecimal price;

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

    public BigDecimal getPrice() {
        return price;
    }

    public void setPrice(BigDecimal price) {
        this.price = price;
    }
}
```

The example uses fully qualified class names in XML so the contract does not depend on custom type aliases. If type aliases are used in an application, alias registration becomes part of the configuration that must be managed before resolving type names.

## 6. Resource providing shared SQL

Illustrative content of `mybatis/shared/ProductSql.xml`:

```xml
<mapper namespace="example.shared.ProductSql">
    <resultMap id="productViewMap"
               type="example.products.ProductView"
               autoMapping="false">
        <id property="id" column="product_id"/>
        <result property="name" column="product_name"/>
        <result property="price" column="unit_price"/>
    </resultMap>

    <sql id="productColumns">
        p.product_id AS product_id,
        p.product_name AS product_name,
        p.unit_price AS unit_price
    </sql>

    <sql id="visibleScope">
        p.tenant_id = #{tenantId}
        AND p.deleted = FALSE
    </sql>

    <sql id="visibleProductQuery">
        SELECT
        <include refid="example.shared.ProductSql.productColumns"/>
        FROM product p
        WHERE
        <include refid="example.shared.ProductSql.visibleScope"/>
    </sql>
</mapper>
```

Mapper XMLs can use standard XML/DOCTYPE declarations when placed in an application. The snippet above focuses on the definitions inside the mapper.

This shared namespace provides fragments and a resultMap. It does not require a Java interface of the same name if used as a pure XML configuration resource rather than a callable mapper interface.

All nested includes use full identifiers to keep reference targets clear when the outer fragment is used from another namespace.

The contract of `visibleProductQuery` includes:

- SQL uses alias `p`.
- Caller provides `tenantId`.
- Projection returns the three labels expected by `productViewMap`.
- Fragment already contains SELECT, FROM, and WHERE.
- Callers wanting to add filters must append conditions at the right position.

## 7. Two resources using shared definitions

### 7.1. Read-by-ID mapper

Interface:

```java
package example.products;

import org.apache.ibatis.annotations.Param;

public interface ProductReadMapper {
    ProductView findById(
        @Param("tenantId") Long tenantId,
        @Param("id") Long id
    );
}
```

Illustrative content of `mybatis/product/ProductReadMapper.xml`:

```xml
<mapper namespace="example.products.ProductReadMapper">
    <select id="findById"
            resultMap="example.shared.ProductSql.productViewMap">
        <include refid="example.shared.ProductSql.visibleProductQuery"/>
        AND p.product_id = #{id}
    </select>
</mapper>
```

### 7.2. Minimum-price report mapper

Interface:

```java
package example.reports;

import example.products.ProductView;
import java.math.BigDecimal;
import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface ProductReportMapper {
    List<ProductView> findAtLeast(
        @Param("tenantId") Long tenantId,
        @Param("minPrice") BigDecimal minPrice
    );
}
```

Illustrative content of `mybatis/report/ProductReportMapper.xml`:

```xml
<mapper namespace="example.reports.ProductReportMapper">
    <select id="findAtLeast"
            resultMap="example.shared.ProductSql.productViewMap">
        <include refid="example.shared.ProductSql.visibleProductQuery"/>
        AND p.unit_price &gt;= #{minPrice}
        ORDER BY p.product_id
    </select>
</mapper>
```

The report mapper requires a non-NULL `minPrice` per the example's contract. That is runtime data; MyBatis does not need a concrete `minPrice` value when reading the XML resource.

Both mappers depend on `ProductSql`, while `ProductSql` does not include statements from either mapper back. This dependency direction makes the configuration group easier to analyze.

## 8. Registering all resources in plain MyBatis

In the `mappers` section of a valid MyBatis configuration, resources can be listed explicitly:

```xml
<mappers>
    <mapper resource="mybatis/shared/ProductSql.xml"/>
    <mapper resource="mybatis/product/ProductReadMapper.xml"/>
    <mapper resource="mybatis/report/ProductReportMapper.xml"/>
</mappers>
```

This is the resource configuration snippet, placed inside an application configuration that already has an appropriate environment and data source.

Putting providing resources before consuming resources makes the list easy to read and expresses dependency direction. However, that clarity should not be mistaken for a conclusion that MyBatis never supports the reverse order.

The fundamental requirement is that all needed definitions are loaded into the same `Configuration` and can resolve when statements are finalized.

### Do not register a resource by namespace

For example:

```xml
<mapper resource="example.shared.ProductSql"/>
```

does not automatically locate `ProductSql.xml` by namespace. `resource` is a classpath resource path. The namespace is only known once the corresponding XML is opened and parsed.

### Do not treat a source path as a classpath path

`src/main/resources/mybatis/shared/ProductSql.xml` shows the location in the source tree. After packaging, what needs to be located on the classpath is typically `mybatis/shared/ProductSql.xml` in this example.

An application that works from an IDE but fails in a JAR requires inspecting packaged resources and discovery, not just source filename ordering.

## 9. When integrating Spring Boot and MyBatis-Spring

In a configuration using MyBatis Spring Boot Starter, the application can select XML resources using an appropriate pattern, for example:

```yaml
mybatis:
  mapper-locations: classpath*:mybatis/**/*.xml
```

The illustrative pattern covers the `shared`, `product`, and `report` directories of the example. It must match the application's actual resource layout; do not treat a pattern copied from elsewhere as proof that every needed XML has been loaded.

Distinguish:

| Configuration | Scope of work |
|---|---|
| Scan mapper interfaces | Finds and registers Java interfaces to create mapper beans |
| Select mapper XMLs | Finds resources defining SQL/resultMaps |
| Choose SqlSessionFactory for mappers | Determines which Configuration and data source the mapper uses |

Some registration methods can automatically find XML matching an interface by convention, but do not rely on that to assume a shared resource in another directory was found.

If the application has multiple factories, you may need to specify which factory a mapper belongs to. Illustrative annotation for a configuration that already has bean `catalogSqlSessionFactory`:

```java
@org.mybatis.spring.annotation.MapperScan(
    basePackages = {"example.products", "example.reports"},
    sqlSessionFactoryRef = "catalogSqlSessionFactory"
)
```

XMLs for both consumers and providers must be supplied to that exact factory. Scanning interfaces in the right packages alone does not fix a factory missing fragments.

## 10. Each Configuration has its own definition set

Suppose the application has:

```text
catalogSqlSessionFactory
reportingSqlSessionFactory
```

If `ProductSql.xml` is loaded only into `catalogSqlSessionFactory`, a statement belonging to `reportingSqlSessionFactory` cannot automatically use that fragment by writing the full refid.

The full name only resolves identifiers within a configuration's scope; it does not transfer definitions across factories.

| Scenario | What to ensure |
|---|---|
| One factory, multiple mapper XMLs | All related resources are loaded into the shared configuration |
| Two factories both need fragments | Each configuration is supplied the definitions it needs |
| Two factories use different DTOs | Each configuration's mapping matches its Java types and SQL |
| Mapper bean wired to the wrong factory | Fix the mapper/factory binding, not just the refid name |

Sharing a data source does not automatically mean two `Configuration` instances share a fragment registry. Conversely, copying the same fragment into two configurations must be intentional so they do not drift apart over time.

## 11. Parsing order is not just XML line order

Within a mapper, MyBatis processes configuration definition groups rather than simply treating every element like sequential commands in a SQL script.

Placing `resultMap` and `sql` before the statements that use them is a convention that helps readers understand the file. It should not become the sole way of reasoning about which references are already present.

Across multiple resources, discovery order from a pattern can depend on environment, classpath, or packaging. Do not rely on a local machine happening to list `Shared` before `Report` as proof that dependency configuration is properly managed.

A clean design usually has:

- An explainable list or scope of loaded resources.
- Full namespace identifiers for cross-mapper sharing.
- Simple dependency direction.
- A verification step confirming needed statements finalize after loading resources.

If changing file order makes an error vanish, that is diagnostic information to analyze, not proof that the filename was the root cause.

## 12. Deferred references have limits and errors surface at different times

You can distinguish the following groups:

| Dependency | When to observe |
|---|---|
| Include and resultMap needed to build a statement | When building or finalizing mapped statements; incomplete items may be retried |
| Base ResultMap via `extends` | When building mapping configuration and resolving missing parts |
| Invalid class name, type alias, or handler | May fail immediately when that definition is processed |
| Parameter name in `#{...}` or OGNL | May only fail on a corresponding runtime call |
| Statement fetching relationships via nested select | Must be checked when that relationship is resolved or loaded; do not assume all errors were caught at XML parse time |
| SQL aliases, column names, and dialect syntax | When SQL is processed by the database |

Therefore, "the application managed to create the factory" is not the sole criterion proving every mapper flow is valid. A rarely called mapper or an unaccessed lazy relationship can defer an error until later.

Conversely, a missing-definition error surfacing during finalization does not prove you must force the provider ahead of the consumer by filename. Check whether the provider was loaded, the name is exact, and the configuration scope matches.

## 13. Validating required statements after building configuration

A configuration-validation step can request critical mapped statements to ensure they exist in the built factory:

```java
org.apache.ibatis.session.Configuration configuration =
    sqlSessionFactory.getConfiguration();

configuration.getMappedStatement(
    "example.products.ProductReadMapper.findById"
);
configuration.getMappedStatement(
    "example.reports.ProductReportMapper.findAtLeast"
);
```

Looking up a mapped statement through MyBatis's normal mechanism can trigger completion steps for pending configuration parts. It helps surface certain dependency errors before the first business request uses that statement.

This snippet does not execute two product SELECTs. It checks the required configuration definitions.

The limits of this step should also be clear:

- It does not prove every dynamic expression receives valid inputs.
- It does not validate full SQL syntax against the running database.
- It does not prove a JOIN or filter is business-accurate.
- It does not replace exercising needed relationship branches in an integration flow.

An eager initialization mechanism in a framework can support the goal of catching misconfigurations before serving requests. Determine what the specific framework and version in use actually check rather than assuming all Spring Boot applications validate all dependencies the same way.

## 14. Avoiding duplicate resources and duplicate identifiers

MyBatis tracks loaded resources in supported registration flows. That does not mean every duplicate listing or duplicate XML copy on the classpath merges as intended.

Situations to watch for:

- A mapper XML packaged into two different versions across modules/JARs.
- A broad pattern picking up old resources that are no longer valid.
- A statement unintentionally declared via both annotations and XML with the same identifier.
- Two files using the same namespace and ID for definitions meant to be distinct.
- A resource accessed via inconsistent registration paths.

A full identifier such as:

```text
example.products.ProductReadMapper.findById
```

needs a single clear meaning in the configuration under consideration. Do not resolve duplicate errors by randomly renaming IDs without updating references and interface methods.

For variants using `databaseId`, also check definitions matching the active `databaseId`. A loaded file does not automatically guarantee all variants inside are registered identically.

## 15. Dependency cycles and reorganization

An include cycle:

```text
ProductColumns → ReportColumns → ProductColumns
```

does not create a recursive query with a termination condition. It is a configuration expansion loop and must be eliminated.

Similarly, resultMap A extends B and B extends A does not form a normally resolvable inheritance base.

You can reorganize along this direction:

```text
Small, stable shared components
    ↑
Feature mappers
    ↑
Report mappers or projections that consume them
```

Here arrows point from consumer to provider. Shared providers should contain definitions with stable contracts, not include business-specific consumer statements back.

Not every bidirectional data relationship is a resource cycle to eliminate. A nested result describing object relationships and an include cycle are two different mechanisms. Classify accurately before restructuring.

## 16. Dependency troubleshooting workflow

### Identify the missing full identifier

From the error message, extract the name such as:

```text
example.shared.ProductSql.visibleProductQuery
```

Compare against the actual namespace and ID in the intended providing resource. Distinguish a wrong fragment name from a wrong XML load path.

### Identify which factory is in use

Which bean does the failing mapper belong to, which `SqlSessionFactory` is it wired to, and which resources are supplied to that `Configuration`? Do not inspect only one general config file when the application has multiple factories.

### Check whether the resource is found and packaged

Inspect mapper-locations scope or resource lists. A change moving XML into a new directory can drop the provider out of the pattern even though the refid remains right.

### Read deeper down the dependency chain

An outer fragment may exist while a nested include inside it is missing or points to the wrong namespace. Full names at each edge help identify targets without guessing from filenames.

### Check types, configuration variables, and duplicate definitions

If the true error is a type alias, a property used during include expansion, or a duplicate key, changing XML order may not fix it. Fix the right configuration layer.

### Distinguish runtime errors

If the statement finalized yet fails at call time reporting missing `tenantId`, that is a parameter contract issue. If the database reports alias `p` does not exist, that is final SQL. Both differ from a fragment-not-found error.

## 17. Calling two mappers using the same provider

The snippet below assumes the resources are registered in a single factory:

```java
try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession()) {
    example.products.ProductReadMapper products =
        session.getMapper(example.products.ProductReadMapper.class);
    example.reports.ProductReportMapper reports =
        session.getMapper(example.reports.ProductReportMapper.class);

    example.products.ProductView selected = products.findById(1L, 101L);
    java.util.List<example.products.ProductView> expensive =
        reports.findAtLeast(1L, new java.math.BigDecimal("50000.00"));

    if (selected == null) {
        throw new IllegalStateException("Không tìm thấy sản phẩm mẫu");
    }

    System.out.println(selected.getName());
    for (example.products.ProductView product : expensive) {
        System.out.println(product.getId());
    }
}
```

With the sample data, the minimum-price report for tenant 1 includes only product 102. The shared definition enforces the non-deleted and tenant conditions for both mappers.

The two calls execute two statements. Includes inside each statement do not create additional separate queries merely because they come from another XML resource.

## 18. Practice exercises

Using the illustrative structure:

1. Draw the graph from both consumers to the outer fragment, inner fragments, and shared resultMap.
2. Identify classpath path, namespace, and full ID of each definition; distinguish them in loading configuration and refids.
3. Load all three resources into one factory and require the needed mapped statements to resolve.
4. In a separate practice configuration, remove the provider from the resource list; explain why the retry resolution mechanism cannot automatically locate an unloaded file.
5. Swap consumer/provider order in the practice list and observe finalization without drawing conclusions solely from filenames.
6. Design two factories, indicating which definitions each `Configuration` must contain before its corresponding mappers can be used.
7. Classify three hypothetical errors: wrong refid, missing `tenantId` parameter, and wrong SQL alias; determine the diagnostic phase for each.
8. Reorganize an include cycle into base fragments that do not depend back on consumers.

Good parsing-order management begins with clear loaded resource sets, identifiers, and `Configuration` scope. Deferred resolution supports many out-of-order references, while an intentional dependency graph keeps the application from relying on accidental file discovery order to work properly.
