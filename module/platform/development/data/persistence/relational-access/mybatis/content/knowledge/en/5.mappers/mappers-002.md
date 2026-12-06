# XML Namespace and the Fully Qualified Name of a Mapper Interface

## Lesson Objectives

A Mapper method and an SQL statement in XML are linked by an identifier. If the identifier does not match, the application might still build a factory or obtain a Mapper proxy yet fail when calling the method. Understanding `namespace` helps you connect the Java contract to the SQL statement MyBatis needs to execute.

In the **Mapper** chapter of the **MYBATIS** module, this lesson explains the relationship between the XML namespace, the fully qualified name of the interface, the statement ID, and the resource on the classpath. This is the foundation for writing SQL proactively in Java, passing parameters, and mapping results consistently before expanding to `resultMap`, dynamic SQL, `TypeHandler`, transactions, caching, batching, and Spring Boot integration.

After this lesson, you will be able to:

- Write the correct namespace corresponding to a Mapper interface.
- Determine the full ID of a mapped statement.
- Distinguish XML file paths, interface names, method IDs, and parameter names.
- Choose an appropriate way to register resources or interfaces.
- Diagnose missing-statement errors, wrong namespaces, and unpackaged resources.
- Rename a package or method without leaving broken XML links behind.

## 1. Namespace Is the Identifier Scope of a Mapper XML

A Mapper XML has a root `<mapper>` element with a `namespace` attribute:

```xml
<mapper namespace="vn.example.catalog.ProductMapper">
    <select id="findById" resultType="vn.example.catalog.Product">
        SELECT id, name
        FROM product
        WHERE id = #{id}
    </select>
</mapper>
```

In this example, the full identifier of the statement is:

```text
vn.example.catalog.ProductMapper.findById
```

You can remember the formula:

```text
mapped statement ID = namespace + "." + statement id
```

`namespace` creates a naming scope so different Mappers can use the same method name without colliding on the full ID:

```text
vn.example.catalog.ProductMapper.findById
vn.example.customer.CustomerMapper.findById
```

These two statements are distinct even though both have the local ID `findById`. Conversely, two definitions that produce the same full ID will conflict rather than becoming two independent SQL statements.

Namespace is not simply a table name, DB schema, or Java package. In the Mapper interface model, it identifies the exact interface that the XML serves.

## 2. How Is the Fully Qualified Name of an Interface Formed?

Consider the interface:

```java
package vn.example.catalog;

import org.apache.ibatis.annotations.Param;

public interface ProductMapper {
    Product findById(@Param("id") long id);
}
```

The simple name is `ProductMapper`. The fully qualified name, commonly called FQCN, is:

```text
vn.example.catalog.ProductMapper
```

The corresponding namespace must use that exact fully qualified name:

```xml
<mapper namespace="vn.example.catalog.ProductMapper">
```

The following strings cannot substitute for the interface name in this binding approach:

```text
ProductMapper
vn.example.catalog
vn/example/catalog/ProductMapper.xml
product
productMapper
```

They are respectively a short class name, a package, a resource path, a table name, or a bean name. Those are different kinds of names.

When you need to verify the class name your program is actually using, you can inspect:

```java
System.out.println(ProductMapper.class.getName());
```

For the top-level interface in the example, the output is `vn.example.catalog.ProductMapper`. Do not shorten the namespace just because Java code already imported the interface or because the application uses a shorter bean name.

## 3. How Are Java Methods Connected to Statements?

For a standard Mapper method declared directly on the interface, you can visualize it as:

```mermaid
flowchart TD
    A[mapper.findById with id = 101] --> B[Mapper proxy]
    B --> C[Interface: vn.example.catalog.ProductMapper]
    C --> D[Method: findById]
    D --> E[Full statement identifier]
    E --> F[SqlSession locates mapped statement]
    F --> G[Bind id and execute SQL]
    G --> H[Map result back to Product]
```

Parts that must match:

| Component | Java or XML | Role |
| --- | --- | --- |
| Interface | `vn.example.catalog.ProductMapper` | Identifies the Mapper contract |
| Namespace | `vn.example.catalog.ProductMapper` | Binds the XML to that contract |
| Method name | `findById` | Name of the operation to look up |
| Statement ID | `findById` | Local ID within the namespace |
| Parameter name | `id` | Links with `#{id}` in SQL |
| Result type | `Product` | Result contract on the Java side |

A matching namespace does not automatically guarantee everything else is right. Having the statement while parameter names do not match can still cause binding errors; executing valid SQL with a wrong mapping can still produce objects with missing data.

### 3.1. The ID Does Not Include the Method Signature

MyBatis does not use a string containing parameter types and return types to form statement IDs for standard Mapper methods. For example, two separate IDs are not auto-generated like this:

```text
ProductMapper.findById(long)
ProductMapper.findById(String)
```

Therefore, you should not design two different SQL statements relying only on same-name overloading:

```java
Product findById(long id);
Product findById(String externalId);
```

Both methods still resolve to the statement name `findById` in the corresponding namespace. If the query needs differ, give them distinct, meaningful names:

```java
Product findById(@Param("id") long id);
Product findByExternalId(@Param("externalId") String externalId);
```

Then declare two statements with different IDs. This also helps readers distinguish input semantics without inferring from overloads.

### 3.2. Do Not Prefix Another Package into the Local ID

Inside a Mapper XML, declare the local ID cleanly:

```xml
<select id="findById" resultType="vn.example.catalog.Product">
```

Do not try to target another namespace by writing an ID like `other.mapper.findById` inside the current XML. The root element's namespace is what defines the scope; improperly declared IDs may be rejected when parsing the Mapper.

## 4. Complete Example: Interface and Mapper XML

### 4.1. Practice Table

The example uses a minimal table and pre-assigned IDs:

```sql
CREATE TABLE product (
    id BIGINT PRIMARY KEY,
    name VARCHAR(200) NOT NULL
);

INSERT INTO product (id, name) VALUES (101, 'Keyboard');
```

These SQL statements are intended for an appropriately connected test DB. No key-generation mechanism is needed to observe the relationship between namespace and methods.

### 4.2. Result JavaBean

```java
package vn.example.catalog;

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

### 4.3. Interface with Two Methods

```java
package vn.example.catalog;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface ProductMapper {
    Product findById(@Param("id") long id);

    List<Product> findByName(@Param("name") String name);
}
```

### 4.4. Mapper XML Resource

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="vn.example.catalog.ProductMapper">
    <resultMap id="productResult" type="vn.example.catalog.Product">
        <id property="id" column="id" />
        <result property="name" column="name" />
    </resultMap>

    <select id="findById" resultMap="productResult">
        SELECT id, name
        FROM product
        WHERE id = #{id}
    </select>

    <select id="findByName" resultMap="productResult">
        SELECT id, name
        FROM product
        WHERE name = #{name}
        ORDER BY id
    </select>
</mapper>
```

Important identifiers after loading:

```text
Statement: vn.example.catalog.ProductMapper.findById
Statement: vn.example.catalog.ProductMapper.findByName
ResultMap: vn.example.catalog.ProductMapper.productResult
```

`productResult` is the ID of the result mapping; no Java method named `productResult` is required. Only statements invoked through corresponding Mapper methods need to match those operation names.

### 4.5. Invoking the Mapper via Session

Given a `SqlSessionFactory factory` already configured with a data source and loaded Mappers:

```java
try (SqlSession session = factory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);

    Product product = mapper.findById(101L);
    List<Product> products = mapper.findByName("Keyboard");

    if (product == null) {
        throw new IllegalStateException("Sample product not found");
    }
    System.out.println(product.getName());
    System.out.println(products.size());
}
```

The session types belong to `org.apache.ibatis.session`; `List` belongs to `java.util`. This call snippet only reads data and does not show data source bootstrapping or write operations.

A Mapper obtained from a normal session is tied to that session's lifecycle. Do not retain this proxy for calling after the session closes, and do not arbitrarily share the session across multiple threads.

## 5. XML Path and Namespace Are Two Distinct Pieces of Information

A common resource layout:

```text
src/main/java/
  vn/example/catalog/Product.java
  vn/example/catalog/ProductMapper.java

src/main/resources/
  vn/example/catalog/ProductMapper.xml
```

After packaging, the resource must exist on the classpath under the name:

```text
vn/example/catalog/ProductMapper.xml
```

Comparing the three notations:

| Value | Example | Where Is It Used? |
| --- | --- | --- |
| Interface FQCN | `vn.example.catalog.ProductMapper` | Namespace, class registration, Java references |
| Resource path | `vn/example/catalog/ProductMapper.xml` | `resource` attribute or resource-reading APIs |
| Full statement ID | `vn.example.catalog.ProductMapper.findById` | Lookup or invocation via statement ID APIs |

Paths use `/`, class names use `.`, and statement IDs append the operation name after the namespace. Do not swap these three strings.

### 5.1. XML Can Reside at a Different Path

If resources are registered explicitly, the XML can reside at:

```text
sql/catalog-product.xml
```

The internal namespace can still be:

```xml
<mapper namespace="vn.example.catalog.ProductMapper">
```

Moving the resource location does not force changing the interface name. However, the registration configuration must point to the new location and the resource must be packaged onto the runtime classpath.

### 5.2. Interface-Aligned Path Serves Convention-Based Loading

When registering an interface, MyBatis has a mechanism to look for a co-located Mapper XML by interface name, such as `vn/example/catalog/ProductMapper.xml`.

If you rely on that mechanism and move the XML to `sql/catalog-product.xml`, MyBatis will not search the entire classpath to figure out which file belongs to the interface. You must switch to explicit resource registration or configure an appropriate loading mechanism.

Matching the filename to the interface is a helpful convention for this loading mode; the namespace is the actual identifier binding inside the XML.

## 6. Registering a Mapper by Resource or Interface

### 6.1. Registering XML via resource

In a MyBatis configuration that already has an appropriate environment:

```xml
<mappers>
    <mapper resource="vn/example/catalog/ProductMapper.xml" />
</mappers>
```

MyBatis parses the XML and registers the statements. When the namespace matches a loadable Mapper interface, the XML loader can register the corresponding interface for use via `getMapper`.

The prerequisites remain an accurate namespace, the interface class present on the classpath, and valid XML content. An arbitrary namespace does not create a Java interface out of thin air.

### 6.2. Registering by class

Another option:

```xml
<mappers>
    <mapper class="vn.example.catalog.ProductMapper" />
</mappers>
```

This registers the interface, processes SQL annotations if present, and can look up the Mapper XML at the convention path. For XML-based examples, keep the resource at the convention location or load it via an appropriate configuration.

Registering an interface does not mean auto-generating SQL. If the interface has no SQL annotations and the corresponding XML is not loaded, calling a method can still fail with a missing mapped statement.

### 6.3. Package Scanning or Registering in Java

```xml
<mappers>
    <package name="vn.example.catalog" />
</mappers>
```

Or in Java configuration:

```java
configuration.addMapper(ProductMapper.class);
```

These approaches also require corresponding statements from annotations or XML. Scanning a package for interfaces and scanning XML resources in an arbitrary directory are two separate things.

The snippets above are registration options, not a requirement to declare all of them for the same Mapper. MyBatis tracks certain already-loaded resources, but you should not rely on that to justify overlapping configuration paths. Different resources defining the same statement can still cause ID conflicts.

## 7. Must Namespace Always Be an Interface Name?

Two usage styles must be distinguished.

### 7.1. Using a Mapper Interface

In the primary pattern of this lesson:

```java
ProductMapper mapper = session.getMapper(ProductMapper.class);
Product product = mapper.findById(101L);
```

The namespace must match the interface name so methods locate the right statement according to the Mapper contract.

### 7.2. Calling Statements Directly by ID

MyBatis also allows calling statements via the string API:

```java
Product product = session.selectOne(
    "vn.example.catalog.ProductMapper.findById",
    101L
);
```

With the single parameter in this example, the ID value is passed to a simple read statement. When multiple parameters exist, you must prepare a parameter structure matching the names accessed by SQL; there is no automatic `@Param` contract from an interface method that is not being called.

In the string-based invocation model, a namespace may exist without corresponding to a Java interface, such as a namespace grouping SQL statements for direct use. It still identifies statements, though it does not automatically support `getMapper` for an interface of a different name.

Therefore, saying "namespace must always be an interface name in every MyBatis XML" is too broad. The accurate rule for this lesson's goal is: **when using an interface as the contract to invoke Mapper XML, the namespace must match the fully qualified name of the corresponding interface**.

The string API is also not a workaround for a wrong namespace. If the application design chooses Mapper interfaces, fix the binding properly so you retain type checking and clear method contracts.

## 8. Referencing IDs Inside and Outside the Namespace

### 8.1. Local References

Within the same XML:

```xml
<resultMap id="productResult" type="vn.example.catalog.Product">
    <id property="id" column="id" />
    <result property="name" column="name" />
</resultMap>

<select id="findById" resultMap="productResult">
    SELECT id, name FROM product WHERE id = #{id}
</select>
```

`resultMap="productResult"` is resolved within the current namespace. You do not need to repeat the FQCN for local references.

### 8.2. Referencing from Another Namespace

When intentionally using a mapping from another namespace, use the full identifier:

```xml
<select id="findAll"
        resultMap="vn.example.catalog.ProductMapper.productResult">
    SELECT id, name FROM product ORDER BY id
</select>
```

This snippet is a separate example placed in a different Mapper XML. The referenced result map must actually be loaded into the same configuration and match the query's result structure.

SQL fragments can be referenced similarly via `<include refid="...">`; cache relationships via `cache-ref` also use the target namespace. That makes the namespace part of configuration links, not just a decorative header line in the XML.

When renaming a namespace, review all such fully qualified references. Renaming an interface and namespace while forgetting a `resultMap`, `include`, or `cache-ref` in another Mapper can still cause errors.

### 8.3. A Namespace Does Not Mean Only One File

Organizationally, multiple XML resources can be loaded contributing different IDs into the same namespace. However, individual full IDs must not collide, and shared components such as cache settings must be configured consistently.

For learning projects or typical Mappers, pairing one interface with one main XML makes tracking easier. This is an organizational convention and should not be turned into a claim that MyBatis always forces a namespace to span only one file.

## 9. Interface Inheritance and Special Methods

### 9.1. Do Not Infer by Filename When Inheritance Is Used

A Mapper interface can inherit methods from a parent interface. Statement lookup also inspects declaration relationships and involved interfaces, so every case cannot be described simply as "take the declaring class name and append the ID."

Conceptual example:

```java
public interface ReadMapper<T> {
    T findById(long id);
}

public interface ProductMapper extends ReadMapper<Product> {
}
```

With such a generic design, you must determine which namespace actually contains the SQL for each concrete type, what the result type is, and how statements are resolved. Do not assume that merely having a parent interface makes MyBatis generate queries for the `product` table.

When starting out with Mapper design, business methods declared explicitly on concrete interfaces are easier to learn and diagnose. If using inheritance, test each inherited method on the concrete Mapper rather than only verifying that the interface is registered.

### 9.2. Not Every Method Needs a Select of the Same Name

A `default` method on an interface can contain Java logic calling other Mapper methods. Methods from `Object` are also not treated as ordinary data queries.

Thus, the name-matching rule in this lesson applies to operations mapped to a mapped statement. Do not create an SQL statement named `toString` just because the proxy can receive that call.

## 10. Spring: Bean Names and Namespaces Do Not Replace Each Other

When integrating Spring, applications typically scan Mappers and inject proxies into services. A bean name might be `productMapper`, while the XML namespace remains the fully qualified interface name:

```text
Bean name might be: productMapper
Interface:          vn.example.catalog.ProductMapper
XML Namespace:      vn.example.catalog.ProductMapper
```

Renaming the bean is not how you fix an XML namespace. Similarly, marker annotations or Mapper scanning configuration will not automatically fix an XML resource with an incorrect namespace.

In plain MyBatis, no Spring annotation is needed just to call `configuration.addMapper(ProductMapper.class)` or register Mappers via XML. When using Spring, interface scanning and XML resource loading must still be properly coordinated.

If the application has multiple `SqlSessionFactory` instances, check which factory the proxy is bound to. A statement existing in factory A will not help a proxy backed by factory B locate its SQL.

## 11. Diagnosing Namespace and Statement Errors

### 11.1. Distinguishing Error Stages

| Stage | Example Mismatch | Possible Outcome |
| --- | --- | --- |
| Reading configuration | Wrong XML path or missing resource | Resource loading failure |
| Parsing XML | Invalid namespace or mismatch with expected namespace | Mapper build failure |
| Registering interface | Interface missing from registry | Cannot retrieve Mapper via `getMapper` |
| Resolving statement | Namespace or ID does not match method | Bound statement not found error |
| Parameter binding | `@Param("id")` but SQL uses another name | Parameter lookup or property access error |
| Execution and mapping | Invalid SQL, invalid result map | DB error or incorrect result |

Not every wrong namespace waits until method invocation to report an error. If XML is loaded with an expected interface namespace, mismatches may surface during bootstrap. With other loading paths, symptoms may appear at registration or statement lookup time.

### 11.2. Checking by Full Identifier

In a diagnostic step on an initialized configuration:

```java
Configuration configuration = factory.getConfiguration();

boolean mapperRegistered = configuration.hasMapper(ProductMapper.class);
boolean statementRegistered = configuration.hasStatement(
    "vn.example.catalog.ProductMapper.findById"
);

System.out.println("Mapper registered: " + mapperRegistered);
System.out.println("Statement registered: " + statementRegistered);
```

The configuration types belong to `org.apache.ibatis.session`. Checking a statement may trigger MyBatis to complete pending configuration items, so configuration reference errors can also surface at this step.

The two results must be distinguished. Having the interface does not prove every method has a statement. Having a statement under a string namespace also does not prove the desired interface proxy is registered.

Prefer full IDs when diagnosing. Short IDs like `findById` are insufficient to distinguish operations when multiple Mappers share the same name; internal short-name mappings are not a contract to rely on for organizing an application.

### 11.3. Practical Inspection Checklist

1. Obtain the fully qualified name of the exact interface the service is calling.
2. Compare the XML namespace, including uppercase/lowercase sensitivity.
3. Compare the method name with the statement ID.
4. Check how the Mapper is registered and the actual resource location on the classpath.
5. Verify the exact factory used by the proxy/session.
6. Once the statement is found, check parameters, SQL, and result mapping next.

Do not alter a JOIN or replace a TypeHandler just because you see a statement-not-found error. Identifier-binding issues must be resolved before analyzing SQL execution behavior.

## 12. Safely Changing Packages or Renaming a Mapper

Suppose an interface is moved from:

```text
vn.example.catalog.ProductMapper
```

to:

```text
vn.example.inventory.ProductMapper
```

Items to update in practice:

| Component | Change to Review |
| --- | --- |
| Package declaration and Java imports | Use the new interface name |
| XML namespace | Match the new fully qualified name |
| XML path | Move if relying on interface convention loading |
| Resource/class/package registration | Point to the new resource or scan scope |
| Full ID references | Update related result maps, includes, cache-refs, or statement ID APIs |
| Multi-factory Spring configuration | Ensure the Mapper stays attached to the right factory |
| Tests | Methods can be invoked with sample data and expected results |

Renaming `findById` to `findProductById` also requires updating the corresponding statement ID and any direct full-ID invocations. Java refactoring tools do not always update every string inside XML or configuration files.

Meaningful testing means opening a session or integration context, invoking each representative operation, and verifying results. Compiling Java or merely checking that XML is well-formed does not guarantee the two-way binding remains intact.

## 13. Self-Check Exercises

### Exercise 1 — Write the Full ID

The interface is `vn.example.order.OrderMapper`, and the XML contains `<select id="findOpenOrders">`. Write the namespace and the full statement identifier.

**Answer guide:** the namespace is `vn.example.order.OrderMapper`; the statement ID is `vn.example.order.OrderMapper.findOpenOrders`.

### Exercise 2 — Spot Path Confusion

An XML file resides at `sql/orders.xml`, is registered by resource, and internally uses the namespace `vn.example.order.OrderMapper`. Is it mandatory to change the namespace to `sql.orders`?

**Answer guide:** no. Resource paths and namespaces serve different roles. Registering the correct resource and keeping the namespace aligned with the interface is a valid design.

### Exercise 3 — Distinguish Interface and Statement

`getMapper(ProductMapper.class)` succeeds, but `findByName` reports statement not found. List what should be checked first.

**Answer guide:** the `findByName` ID, the XML namespace, whether the resource was loaded into the right factory, and whether SQL annotations/XML for that method actually exist. Obtaining a proxy does not prove all statements are registered.

### Exercise 4 — Handle Overloads

An interface has two methods `find(long id)` and `find(String name)`. The team wants to declare two `<select id="find">` elements in the same namespace. What design is clearer?

**Answer guide:** use names like `findById` and `findByName`, with two distinct statement IDs. Java signatures do not append overload discriminators to standard SQL IDs.

### Exercise 5 — Review Refactoring

After changing an interface's package, the application keeps the old namespace while updating Java imports. Why can Java compile while the application still fails?

**Answer guide:** the compiler validates Java references, whereas the namespace string and SQL registration are processed when MyBatis builds or uses the configuration. XML links, resources, and related ID references must be updated.

## 14. Key Takeaways

In the Mapper interface model, the XML namespace must match the fully qualified name of the interface. The local statement ID combines with the namespace to form the identifier MyBatis looks up when handling method calls.

Distinguish **class name, resource path, statement ID, and parameter name**. When all four are wired accurately within the same configuration, you have a clear foundation to continue writing SQL, mapping results, and managing Mapper data access behavior.