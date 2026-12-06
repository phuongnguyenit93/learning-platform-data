# Calling selectList, selectMap, and Choosing Result Shapes

`SqlSession.selectList` returns a list of result objects. `SqlSession.selectMap` takes those objects and builds a map indexed by a chosen property, such as a product ID.

Choosing the right shape makes calling code easier to use, but you must clearly establish the expected result count, key uniqueness, and ordering requirements. A map cannot naturally represent multiple independent values for the same key, and `selectMap` is not SQL's `GROUP BY`.

## 1. List and Map answer different needs

Suppose a query returns three products:

| id | category_id | display_name | unit_price |
| --- | --- | --- | --- |
| 101 | 10 | Keyboard | 300000 |
| 102 | 10 | Mouse | 150000 |
| 103 | 10 | Headphones | 500000 |

`selectList` produces the shape:

```text
[
  ProductView(id=101, ...),
  ProductView(id=102, ...),
  ProductView(id=103, ...)
]
```

`selectMap` with `mapKey = "id"` produces the shape:

```text
{
  101 -> ProductView(id=101, ...),
  102 -> ProductView(id=102, ...),
  103 -> ProductView(id=103, ...)
}
```

The map value is the entire result object, not just the name or price. Choosing `mapKey` specifies the lookup key; it does not change the SQL projection into two key-and-value columns.

## 2. Model and result map used in the example

```java
package example.model;

import java.math.BigDecimal;

public class ProductView {
    private Long id;
    private Long categoryId;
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

    public Long getCategoryId() {
        return categoryId;
    }

    public void setCategoryId(Long categoryId) {
        this.categoryId = categoryId;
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

XML mapper registered in the MyBatis configuration:

```xml
<mapper namespace="example.persistence.ProductMapper">

  <resultMap id="productViewMap" type="example.model.ProductView">
    <id column="id" property="id"/>
    <result column="category_id" property="categoryId"/>
    <result column="display_name" property="displayName"/>
    <result column="unit_price" property="unitPrice"/>
  </resultMap>

  <select id="findByCategoryId" resultMap="productViewMap">
    SELECT id, category_id, display_name, unit_price
    FROM product
    WHERE category_id = #{categoryId}
    ORDER BY id
  </select>

</mapper>
```

The full statement identifier is:

```text
example.persistence.ProductMapper.findByCategoryId
```

This is the statement identifier in MyBatis, not an XML file path. The result map defines how a row is converted into `ProductView`; `selectList` or `selectMap` determines how the returned objects are organized for the caller.

## 3. Calling selectList

Once you have a `SqlSession`:

```java
String statementId = "example.persistence.ProductMapper.findByCategoryId";
java.util.Map<String, Object> parameters = java.util.Map.of("categoryId", 10L);

java.util.List<example.model.ProductView> products =
        session.selectList(statementId, parameters);
```

The example uses `Map.of`, available since Java 9. This map holds the input parameter `categoryId`; it is not the query's result map. If you need to pass a null value into the input map, use a structure that permits nulls such as `HashMap`, because `Map.of` does not accept null values.

Common overloads:

```java
session.selectList(statementId);
session.selectList(statementId, parameter);
session.selectList(statementId, parameter, rowBounds);
```

With standard flat mapping, each SQL row becomes a list element. If there are no matching rows, the standard result is an empty list.

With nested result maps containing collections, MyBatis can organize multiple joined rows into an object graph. In that case, the number of root elements in the list does not necessarily equal the physical row count of the `ResultSet`; you need to understand the result map structure in use.

## 4. List ordering comes from the query

`selectList` does not automatically add `ORDER BY`. If the API needs a deterministic order, SQL must declare the appropriate ordering.

In the example, `ORDER BY id` gives ID order. If sorting by price, you may need ID as a tie-breaker:

```sql
ORDER BY unit_price, id
```

Without a tie-breaker when multiple rows share the same price, the order among those rows may be unstable. This is especially important when paginating or when a UI requires repeatable ordering.

A List is suitable when the caller needs to iterate in order, keep every element, or handle multiple rows sharing a non-unique property.

## 5. Calling selectMap with a key property

Using the same statement and parameters from the previous section:

```java
java.util.Map<Long, example.model.ProductView> byId =
        session.selectMap(statementId, parameters, "id");

example.model.ProductView product = byId.get(102L);
```

Common overloads:

```java
session.selectMap(statementId, mapKey);
session.selectMap(statementId, parameter, mapKey);
session.selectMap(statementId, parameter, mapKey, rowBounds);
```

`mapKey = "id"` refers to the property on the result object. For `ProductView`, MyBatis takes the `id` value of each object to form the key.

Do not pass `"product.id"` just because the table has alias `product`, and do not pass `"category_id"` if the Java property is actually named `categoryId`.

```text
SQL column category_id
    -> resultMap maps to ProductView.categoryId
    -> selectMap uses mapKey = "categoryId" if you want that property as the key
```

However, choosing `categoryId` as the key can lose products because multiple products belong to the same category. A technically valid property name still needs to be valid regarding data uniqueness.

## 6. Duplicate keys are not automatically grouped into a list

If the three products in the example all have `categoryId = 10`, the call:

```java
java.util.Map<Long, example.model.ProductView> byCategory =
        session.selectMap(statementId, parameters, "categoryId");
```

does not produce:

```text
10 -> [Product 101, Product 102, Product 103]
```

A map has one value per key. In the standard collection behavior of `selectMap`, a later value placed under the same key overwrites the earlier value.

Thus, the map may end up with only one product for key `10`. Do not rely on "last row wins" as a way to pick the latest product if the query and contract have not clearly defined that.

If a join query produces multiple rows with the same product ID, `selectMap` also does not automatically turn those rows into a child collection. You need a result map describing the appropriate collection or an explicit grouping step from the list.

### When you want to group multiple values by key

When a list contains products from multiple categories, you can group in Java:

```java
java.util.Map<Long, java.util.List<example.model.ProductView>> byCategory =
        products.stream().collect(
                java.util.stream.Collectors.groupingBy(
                        example.model.ProductView::getCategoryId,
                        java.util.LinkedHashMap::new,
                        java.util.stream.Collectors.toList()));
```

This snippet assumes `categoryId` has a valid value and the list already has the desired order. It produces `Map<Long, List<ProductView>>`, a different contract from `Map<Long, ProductView>`.

With the statement filtering a single category in the earlier example, there is only one category key; if you want to group multiple categories, the input query must return the corresponding set of products.

## 7. Null keys and key types must be checked

A property used as a key should be non-null and unique according to the query contract.

If the projection omits the `id` column, the mapping is wrong, or `id` is actually missing, the object may lack a valid key. A map permitting null keys can accept and overwrite objects at the same null key instead of raising the error the business logic expects.

Do not treat `selectMap` returning a map as proof that keys are valid. If strict checking of null or duplicate keys is required, fetch a list and build the map explicitly with rejection rules:

```java
java.util.Map<Long, example.model.ProductView> checked =
        new java.util.LinkedHashMap<>();

for (example.model.ProductView item : products) {
    Long key = java.util.Objects.requireNonNull(
            item.getId(), "Product id is required for indexing");
    if (checked.putIfAbsent(key, item) != null) {
        throw new IllegalStateException("Duplicate product id: " + key);
    }
}
```

Generics at the call site must also match the actual type. `ProductView`'s `id` in this article is `Long`, so use `Map<Long, ProductView>` and `get(102L)`. `Integer.valueOf(102)` and `Long.valueOf(102)` are not the same key according to `equals`.

Declaring wrong generics does not convert the data types inside the map. Cross-check the key type from the model or actual `TypeHandler`.

## 8. selectMap does not promise map iteration order

SQL having `ORDER BY` does not mean the returned map has a corresponding iteration order. The default map implementation is not a guarantee of insertion order for the application's API; an object factory or custom configuration can also affect the map type.

If you need both query-order iteration and key lookup, the clear approach is to fetch a sorted list and build a `LinkedHashMap` as in the key-checking example above.

If you need key ordering, you can use a `TreeMap` with an appropriate key contract. Do not change structures just because a single run of `selectMap` happened to preserve SQL order.

Value objects in the map are not automatically copied into independent snapshots. MyBatis may reuse objects from the local cache; a list and a map built from the same data can reference the same mutable objects. If the caller needs an independent or immutable copy, design the corresponding transformation step.

## 9. Distinguish an index map from a single-row map

There are two different shapes:

| Shape | Meaning |
| --- | --- |
| `Map<Long, ProductView>` | Multiple objects indexed by ID |
| `Map<String, Object>` | A single row represented by column labels and values |

Extended XML example:

```xml
<select id="findProductRow" resultType="map">
  SELECT id, display_name, unit_price
  FROM product
  WHERE id = #{id}
</select>
```

Fetching a single row as a map:

```java
java.util.Map<String, Object> row = session.selectOne(
        "example.persistence.ProductMapper.findProductRow",
        java.util.Map.of("id", 102L));
```

The `row` map contains keys tied to column labels per JDBC results and mapping configuration. Check driver casing rules and actual value types if you depend on those keys.

This is not a `selectMap(..., "id")` call. `selectMap` can also index rows that were mapped to maps if given the proper property/key, but in that case the shape will be an outer map containing inner row maps.

Do not look only at the `Map` keyword in the Java type; determine whether each map layer represents a row, columns, or a multi-object index.

## 10. Using a mapper interface with @MapKey

If you want to expose a map contract through a mapper interface, you can use `@MapKey`:

```java
package example.persistence;

import example.model.ProductView;
import java.util.Map;
import org.apache.ibatis.annotations.MapKey;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Result;
import org.apache.ibatis.annotations.Results;
import org.apache.ibatis.annotations.Select;

public interface IndexedProductMapper {

    @Select("SELECT id, category_id, display_name, unit_price "
            + "FROM product WHERE category_id = #{categoryId} ORDER BY id")
    @Results({
        @Result(id = true, column = "id", property = "id"),
        @Result(column = "category_id", property = "categoryId"),
        @Result(column = "display_name", property = "displayName"),
        @Result(column = "unit_price", property = "unitPrice")
    })
    @MapKey("id")
    Map<Long, ProductView> findByCategoryId(
            @Param("categoryId") long categoryId);
}
```

`@MapKey("id")` explicitly states that the map should be built by the identifier property. Limitations regarding duplicate keys, null keys, and iteration order still apply just as when using `SqlSession.selectMap` directly.

A method returning `Map` without `@MapKey` does not automatically mean collecting multiple objects by key. In the standard mapper mechanism, it can be interpreted as fetching a single map-shaped result, with different row-count semantics. Therefore, this annotation is an important part of the index-map contract.

## 11. Quick comparison with selectOne

| Need | Typical suitable API | When there are no rows |
| --- | --- | --- |
| Fetch at most one object | `selectOne` | `null` |
| Iterate multiple objects | `selectList` | Empty list |
| Look up multiple objects by unique key | `selectMap` | Empty map |
| Group multiple objects by a property | `selectList` then group, or a suitable mapping design | Per chosen group structure |

`selectOne` does not automatically add a one-row limit. If the query returns multiple root results, MyBatis may throw `TooManyResultsException`.

`selectMap` also does not enforce uniqueness in SQL. It only organizes results by key and can hide duplicate data through overwriting if the caller chooses the wrong key.

## 12. RowBounds and pagination

You can pass `RowBounds`:

```java
org.apache.ibatis.session.RowBounds bounds =
        new org.apache.ibatis.session.RowBounds(0, 20);

java.util.List<example.model.ProductView> page =
        session.selectList(statementId, parameters, bounds);
```

Or:

```java
java.util.Map<Long, example.model.ProductView> pageById =
        session.selectMap(statementId, parameters, "id", bounds);
```

In MyBatis core, `RowBounds` does not automatically rewrite SQL into database-specific physical pagination syntax. Depending on the driver and execution path, it may still read/skip more rows than the number of elements the caller ultimately receives. A pagination plugin can alter this behavior if configured separately.

For large datasets, use SQL pagination or an appropriate query mechanism along with a deterministic `ORDER BY`. When using a map with duplicate keys, the number of keys received may also be smaller than the number of results fetched to build the map.

## 13. Memory and session lifecycle

`selectList` normally materializes the list before returning. `selectMap` is not a streaming API either: the standard mechanism fetches a list and collects the elements into a map, so it can simultaneously incur the cost of the list, the map, and the result objects.

Do not use `selectMap` to load an entire large table just because Java-layer map lookup is convenient. If you only need certain IDs, filter in SQL. If you need to process large volumes as a stream, consider `Cursor`, `ResultHandler`, or pagination with an appropriate resource lifecycle contract.

A handler that builds a map itself must still retain the values in the map if it needs to return the entire map; it does not eliminate the memory cost of holding the final result set.

With direct MyBatis, close the session after the unit of work:

```java
try (org.apache.ibatis.session.SqlSession session = factory.openSession()) {
    java.util.List<example.model.ProductView> products =
            session.selectList(statementId, parameters);
    // Use the data according to the chosen contract.
}
```

The flat examples in this article do not require keeping the session open to read already-loaded properties. If a result map uses lazy loading or objects still depend on resources, inspect that contract separately.

## 14. Recommended tests

| Case | What to verify |
| --- | --- |
| No rows | Empty list/map per API |
| Multiple valid rows | Correct list element count and field values |
| Map by unique ID | Key has right type; lookup returns the exact object |
| Map by duplicate property | Overwrite behavior is exposed or explicitly rejected |
| Missing key property | Not silently treated as a valid index |
| Ordering required | List per SQL or explicitly constructed order-preserving map |
| Mapper using `@MapKey` | Actually receives a multi-object map, not confused with a single-row map |
| Pagination | Results and read scope match the actual pagination mechanism |

In particular, include a case where two objects share the same key to verify that the application API does not accidentally drop data. A dataset with only unique keys will not detect choosing `categoryId` instead of `id`.

## 15. Choosing shape by usage contract

Use a list when you need to preserve every element and order; use an index map when there is a unique, non-null key and the caller needs key-based lookup. When one key has multiple values, choose a `Map<K, List<V>>` structure or a suitable relational model instead of expecting `selectMap` to group automatically.

Result shape is part of the data contract. Clearly defining key type, uniqueness, ordering, and result-set size keeps `selectList` and `selectMap` calls concise while preserving the information the application needs.