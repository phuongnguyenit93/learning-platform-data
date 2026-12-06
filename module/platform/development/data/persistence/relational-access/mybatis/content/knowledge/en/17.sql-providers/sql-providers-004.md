# Linking SQL Provider Classes and Methods

For a mapper method to obtain SQL from a provider, MyBatis must determine two pieces of information: the class containing the SQL-providing logic and the specific method to invoke on that class. This link is declared using annotations such as `@SelectProvider`, `@InsertProvider`, `@UpdateProvider`, and `@DeleteProvider`.

The clearest way when starting out is to declare `type` and `method` explicitly. Return types and parameters remain on the mapper method; the provider only supplies the SQL statement.

## 1. Two ends of the link

```java
@SelectProvider(type = ProductSqlProvider.class, method = "selectById")
ProductView findById(@Param("id") long id);
```

This declaration means:

```text
ProductMapper.findById(...)
    -> ProductSqlProvider.selectById(...)
    -> SQL string
    -> MyBatis binds parameters and executes
```

The mapper method name is `findById`, while the provider method name is `selectById`. The two names do not need to match when `method` is specified explicitly.

| Component | Value in example | Meaning |
| --- | --- | --- |
| `type` | `ProductSqlProvider.class` | The class where MyBatis searches for the SQL-providing method |
| `method` | `"selectById"` | The Java method name inside the provider class |
| Mapper method | `findById` | The contract the application calls and the name used in the statement identifier |
| Mapper return type | `ProductView` | The data type expected after execution and mapping |

`method` is only the method name, not a namespaced statement identifier and not a fully qualified class name.

## 2. Full example with a static provider

### Result object

The example assumes the `product` table has columns `id`, `display_name`, `unit_price`:

```java
package example.model;

import java.math.BigDecimal;

public class ProductView {
    private Long id;
    private String displayName;
    private BigDecimal unitPrice;

    public ProductView() {
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public BigDecimal getUnitPrice() {
        return unitPrice;
    }

    public void setUnitPrice(BigDecimal unitPrice) {
        this.unitPrice = unitPrice;
    }
}
```

### Provider class

```java
package example.persistence;

public final class ProductSqlProvider {

    private ProductSqlProvider() {
    }

    public static String selectById() {
        return "SELECT id, "
                + "display_name AS displayName, "
                + "unit_price AS unitPrice "
                + "FROM product "
                + "WHERE id = #{id}";
    }
}
```

### Mapper

```java
package example.persistence;

import example.model.ProductView;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.SelectProvider;

public interface ProductMapper {

    @SelectProvider(type = ProductSqlProvider.class, method = "selectById")
    ProductView findById(@Param("id") long id);
}
```

The provider returns SQL with the placeholder `#{id}`. Even though `selectById()` takes no Java parameters, MyBatis still binds `id` from the mapper method after obtaining the SQL.

These are two separate phases: calling the provider to get the SQL, then resolving placeholders using the mapper's parameters. You do not need to pass every input value into the provider if the provider does not use them to choose SQL structure.

The example uses aliases to match JavaBean properties. There is no need to add `@Results` just to explain provider linking; in applications with custom mapping, `@Results` or `@ResultMap` can still be used alongside `@SelectProvider`.

## 3. Why is a static method a simple choice?

With a `public static` method, MyBatis can invoke the method without creating a provider instance to execute it. The example class has a private constructor because it does not need to be instantiated.

This condition applies to the explicit link to a static method above. If you later use a resolver mechanism that needs to instantiate a provider object, constructor requirements may differ; do not keep a private constructor solely because all SQL-providing methods are static.

Static does not mean having shared state. In a dynamic provider, variables like `StringBuilder` or condition lists should be local variables per call:

```java
public static String search(java.util.Map<String, Object> parameters) {
    StringBuilder sql = new StringBuilder("SELECT id FROM product");
    if (parameters.get("categoryId") != null) {
        sql.append(" WHERE category_id = #{categoryId}");
    }
    return sql.toString();
}
```

This snippet illustrates another provider method for a mapper with a parameter named `categoryId`. Do not place `StringBuilder` in a static variable and keep appending across requests, because conditions can leak between calls and threads.

## 4. When using instance methods

A provider can also use an instance method that MyBatis can invoke via its standard instantiation mechanism:

```java
package example.persistence;

public class ProductSqlProvider {

    public ProductSqlProvider() {
    }

    public String selectById() {
        return "SELECT id, "
                + "display_name AS displayName, "
                + "unit_price AS unitPrice "
                + "FROM product WHERE id = #{id}";
    }
}
```

This is an alternative implementation to the previous static class, not a second class with the same name to keep alongside it.

The provider needs a suitable way to be instantiated; a public no-argument constructor is a clear choice for the example. Do not assume MyBatis will look up a Spring bean of the same type and automatically inject services or dependencies into the provider.

Marking a class with `@Component` does not automatically change `type = ProductSqlProvider.class` to mean "get this bean from Spring" in the default provider mechanism. If a provider needs many business dependencies, revisit responsibility boundaries before trying to wire framework lifecycles into SQL generation.

## 5. A provider signature is not a copy of the mapper signature

Mapper example:

```java
@SelectProvider(type = ProductSqlProvider.class, method = "search")
java.util.List<ProductView> search(
        @Param("categoryId") Long categoryId,
        @Param("minPrice") java.math.BigDecimal minPrice);
```

The provider can accept the parameter map:

```java
public static String search(java.util.Map<String, Object> parameters) {
    StringBuilder sql = new StringBuilder();
    sql.append("SELECT id, display_name AS displayName, ");
    sql.append("unit_price AS unitPrice FROM product WHERE 1 = 1 ");

    if (parameters.get("categoryId") != null) {
        sql.append("AND category_id = #{categoryId} ");
    }
    if (parameters.get("minPrice") != null) {
        sql.append("AND unit_price >= #{minPrice} ");
    }

    sql.append("ORDER BY id");
    return sql.toString();
}
```

The names in three places must agree:

```text
@Param("minPrice")
    -> parameters.get("minPrice")
    -> #{minPrice}
```

The provider method needs a signature supported by MyBatis for the mapper parameter layout in use. Not every arbitrary combination of Java parameters is automatically injected by name or by type.

In particular, do not confuse the name in `method = "search"` with MyBatis picking an overload the way the Java compiler resolves a normal call. Provider linking uses MyBatis's own reflection rules; using unique method names avoids ambiguity.

## 6. Do not overload provider methods to distinguish statements

The following design easily causes linking errors:

```java
public static String selectById() {
    return "SELECT id FROM product WHERE id = #{id}";
}

public static String selectById(java.util.Map<String, Object> parameters) {
    return "SELECT id FROM product WHERE id = #{id}";
}
```

Both are public methods with the same name and both provide SQL. MyBatis may fail to uniquely identify the method matching `method = "selectById"`; it does not use Java overload resolution to infer from the mapper method as a direct call would.

Use distinct names by purpose:

```text
selectById
selectByCategory
selectForSearch
selectForExport
```

Similarly, avoid overloading multiple mapper methods with the same name expecting each overload to have an independent statement. Standard mapper statement identifiers are based on namespace and method name, not including the parameter type list.

One provider method can be referenced by multiple mapper methods if the SQL structure and parameter contract are truly compatible. Even then, each mapper method still has its own statement identifier; the provider name does not replace that identifier.

## 7. Distinguishing three kinds of names in the system

| Name kind | Example | Where used |
| --- | --- | --- |
| Provider class name | `example.persistence.ProductSqlProvider` | `type` takes the class literal |
| Provider method name | `selectById` | `method` takes the method name inside the provider class |
| Mapper statement identifier | `example.persistence.ProductMapper.findById` | Configuration, logging, and referencing the mapper statement |

Therefore, do not write:

```java
method = "example.persistence.ProductSqlProvider.selectById"
```

if the goal is to find a method named `selectById` in the class specified in `type`. MyBatis does not split such a fully qualified name into class and method for the regular `method` attribute.

If using `@ResultMap`, the result map identifier is yet another kind of name, for example `example.persistence.ProductMapper.productViewMap`. It defines how data is mapped, not which provider method is chosen.

## 8. type and the value shorthand

In modern MyBatis APIs that support this alias, `value` plays an equivalent role to `type`. You may see mappers written as:

```java
@SelectProvider(value = ProductSqlProvider.class, method = "selectById")
```

Writing with `type` makes the meaning of the provider class explicit and is used consistently throughout this lesson:

```java
@SelectProvider(type = ProductSqlProvider.class, method = "selectById")
```

Do not declare `type` and `value` as two different classes. They do not specify two fallback providers or a list of choices; they are ways of expressing the same provider class information in APIs that support it.

For a project using a specific MyBatis version, always check the actual API in the dependency before adopting a new syntax. There is no need to change a working explicit link just to use a shorter syntax.

## 9. Omitting method with ProviderMethodResolver

MyBatis has a resolver mechanism to choose the provider method when `method` is not explicitly declared. With the default `ProviderMethodResolver`, a common organization is to use a provider method with the same name as the mapper method.

Provider example:

```java
package example.persistence;

import org.apache.ibatis.builder.annotation.ProviderMethodResolver;

public class ConventionProductSqlProvider implements ProviderMethodResolver {

    public ConventionProductSqlProvider() {
    }

    public static String findById() {
        return "SELECT id, "
                + "display_name AS displayName, "
                + "unit_price AS unitPrice "
                + "FROM product WHERE id = #{id}";
    }
}
```

Corresponding mapper:

```java
@SelectProvider(type = ConventionProductSqlProvider.class)
ProductView findById(@Param("id") long id);
```

A class implementing `ProviderMethodResolver` uses the interface's default method-selection rule. Because the mapper calls `findById`, the resolver looks for a suitable SQL-providing method named `findById`.

The difference from the static example at the start of the lesson: MyBatis needs to instantiate a resolver object to perform the method-selection step, even though the final SQL-providing method is static. Therefore, this example provider has a public no-argument constructor.

Do not omit `method` and assume the mapper name is always used regardless of whether the provider class has a resolver. When method is unspecified, MyBatis's resolver rules and default conventions determine selection. For a link that needs to be easy to read and less implicit, declaring `method` explicitly remains a good choice.

If using resolver conventions, renaming a mapper method must be reviewed alongside the provider method name. The compiler may still accept the mapper after renaming, but the linking step will no longer find the SQL under the old convention.

## 10. ProviderContext is metadata provided by MyBatis

In providers that need to know the mapper context, MyBatis can supply `org.apache.ibatis.builder.annotation.ProviderContext`. The context provides information such as the mapper interface, mapper method, and configured database ID.

It serves to choose or build SQL based on metadata; it is not a business parameter that the caller must pass into the mapper method.

Example signature usable when context is needed:

```java
public static String selectById(
        org.apache.ibatis.builder.annotation.ProviderContext context) {
    return "SELECT id, display_name AS displayName, "
            + "unit_price AS unitPrice FROM product WHERE id = #{id}";
}
```

This example illustrates where MyBatis supplies the context; the SQL body does not yet use the metadata, so a simpler parameterless version can still be used. Only add context when there is a specific need, such as an SQL-generation rule depending on the mapper or resolved dialect.

Do not expect parameters of type `DataSource`, a service, or an arbitrary bean to also be injected automatically into a provider like `ProviderContext`.

## 11. Linking a provider does not change annotation semantics

The four annotations have the same class-and-method linking pattern:

```text
@SelectProvider   -> read SQL
@InsertProvider   -> insert SQL
@UpdateProvider   -> update SQL
@DeleteProvider   -> delete SQL
```

The provider method name does not determine the operation type. A method named `updateProduct` referenced by `@SelectProvider` does not cause MyBatis to switch the annotation to `@UpdateProvider`.

Keep three parts in sync: the annotation type, the SQL actually returned, and the mapper method's return type. For write operations, also consider generated-key configuration if any and the active transaction.

A provider does not open its own transaction. Using a provider or static SQL must still follow the `SqlSession` or Spring integration boundaries configured by the application.

## 12. Registering and using the mapper

With direct MyBatis, register `ProductMapper` on `Configuration`:

```java
configuration.addMapper(ProductMapper.class);
```

Do not register `ProductSqlProvider` with `addMapper`. A provider is a class referenced by an annotation, not an application mapper interface.

Once you have a factory:

```java
try (org.apache.ibatis.session.SqlSession session = factory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);
    ProductView product = mapper.findById(42L);

    if (product != null) {
        System.out.println(product.getDisplayName());
    }
}
```

In Spring Boot configured with MyBatis, mappers are registered via scanning or appropriate annotations and injected as usual. The provider's package does not need to be scanned as a separate mapper; what matters is that the provider class is referenced properly and present on the classpath.

## 13. Checking the link stage by stage

| Stage | What is checked or where errors can occur |
| --- | --- |
| Java compilation | Whether the class used in the class literal exists and is accessible |
| Mapper registration, statement building | Whether the annotation points to an identifiable provider method |
| Calling provider | Whether parameter signatures and instantiation requirements are met |
| SQL generation and binding | Whether SQL has placeholders matching mapper parameters |
| JDBC execution | Whether SQL is valid for the real schema and dialect |
| Result mapping | Whether data types and structure match the return type |

The compiler checks `ProductSqlProvider.class`, but `method = "selectById"` is a string. If you rename the provider method without updating the annotation, Java may still compile. The error only surfaces when MyBatis parses or uses the link.

Not every provider error is an SQL error. If the method has not been found yet, there is no reason to change aliases or indexes. If the link is right but SQL fails to bind, compare parameter names instead of renaming the provider method.

## 14. Typical errors

| Symptom | Cause to check |
| --- | --- |
| Provider method not found | Wrong `method` name or method is not public |
| Multiple candidate methods | Multiple public SQL-providing methods overloaded with the same name |
| Cannot instantiate provider/resolver | Constructor does not satisfy the instantiation method in use |
| Method renamed but annotation has old name | String link was not updated |
| Resolver cannot find method by convention | Mapper and provider names no longer match or method is unsuitable |
| Parameter binding error | Placeholder or map key does not match `@Param` |
| SQL runs but DTO fields are null | Projection and result mapping do not match |

An SQL-providing method should return `String`, a form satisfying the text SQL contract supported by MyBatis. Do not declare a provider returning `ProductView` thinking it is a mapper implementation; the result object is only created after SQL executes.

If a provider has complex logic, you can call that method directly to check the SQL string. However, such a test does not prove the annotation points to the right method or that MyBatis passes the right inputs.

## 15. Testing the real link

A useful test suite should have two layers of evidence:

1. Test the provider with necessary inputs, confirming SQL and placeholders are right.
2. Test the real mapper, confirming MyBatis locates the right provider, binds parameters, and returns the right data.

For the `findById` example, prepare a product with a known ID, call the mapper, and check each value `id`, `displayName`, and `unitPrice`. Also test a non-existent ID to confirm an absent result per the method contract.

If using `ProviderMethodResolver`, include a test that initializes the mapper or calls the real mapper after name changes. A unit test calling `ConventionProductSqlProvider.findById()` directly can still pass even when the mapper method has been renamed and the convention-based link is broken.

Treat the provider class name, method name, and parameter names as parts of one contract. Explicit linking makes it quick to see where SQL comes from; convention-based linking reduces boilerplate declarations but requires naming discipline and matching tests. When both ends align, the mapper can keep a concise API while SQL generation logic stays organized in its own class.
