# Effects of Modifying Objects Returned from Local Cache

With `localCacheScope=SESSION`, MyBatis can return the exact same Java object previously returned by an earlier query in the same `SqlSession`. If the application mutates that object, the next query may receive the in-memory modified data even though the database has never been updated.

This phenomenon commonly occurs when code directly uses beans returned by a mapper to compute promotional prices, mask sensitive information, or adjust data for display. It affects single beans, lists, and nested objects alike. Understanding reference sharing helps keep SQL, Java state, and transaction boundaries consistent in a MyBatis application.

## 1. From SQL Result to Reused Object

The local cache belongs to the executor bound to a `SqlSession`. With the default `SESSION` scope, query results can be retained for subsequent matching calls in that session.

The cache key includes components such as the mapped statement ID, actual SQL, parameters, pagination information, and environment when configured. This means “same product” is not enough to guarantee reuse. You need the same query and matching key components.

Example with the same statement and parameters:

```java
Product first = mapper.findById(10L);
Product second = mapper.findById(10L);
```

If both calls run in the same session, use `localCacheScope=SESSION`, have no cache-clearing operation in between, and are not governed by another cache path, `first` and `second` can be two variables pointing to the same object.

```text
first --------------------+
                          |
                          v
                    Product in memory
                          ^
                          |
second -------------------+

The local cache holds a result containing a reference to this Product.
```

The local cache does not automatically create an independent copy each time it returns a result. Therefore:

```java
first.setName("Name used only for display");

System.out.println(second.getName());
// May print: Name used only for display
```

This is an effect of in-memory object sharing. It does not prove any write statement was executed.

## 2. Minimal Example Isolating the Local Cache

To avoid confusion with the second-level cache, the example uses statements with `useCache=false` and does not declare `<cache/>` on the mapper. The local scope is configured explicitly:

```xml
<settings>
    <setting name="localCacheScope" value="SESSION"/>
</settings>
```

### 2.1. Data Table

```sql
CREATE TABLE product (
    id BIGINT PRIMARY KEY,
    name VARCHAR(120) NOT NULL,
    price DECIMAL(12, 2) NOT NULL
);

INSERT INTO product(id, name, price)
VALUES (10, 'Ban phim', 350000.00);
```

### 2.2. Bean and Mapper

```java
package example.product;

import java.math.BigDecimal;

public class Product {
    private long id;
    private String name;
    private BigDecimal price;

    public long getId() {
        return id;
    }

    public void setId(long id) {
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

```java
package example.product;

import java.math.BigDecimal;
import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface ProductMapper {
    Product findById(@Param("id") long id);

    List<Product> findAll();

    int updatePrice(@Param("id") long id,
                    @Param("price") BigDecimal price);
}
```

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.product.ProductMapper">
    <resultMap id="productResult" type="example.product.Product">
        <id property="id" column="id"/>
        <result property="name" column="name"/>
        <result property="price" column="price"/>
    </resultMap>

    <select id="findById"
            resultMap="productResult"
            useCache="false">
        SELECT id, name, price
        FROM product
        WHERE id = #{id}
    </select>

    <select id="findAll"
            resultMap="productResult"
            useCache="false">
        SELECT id, name, price
        FROM product
        ORDER BY id
    </select>

    <update id="updatePrice">
        UPDATE product
        SET price = #{price}
        WHERE id = #{id}
    </update>
</mapper>
```

`useCache=false` controls the statement's second-level cache. It does not prevent MyBatis from using the local cache.

### 2.3. Modifying a Bean Then Reading Again

The following snippet assumes `sqlSessionFactory` has been created with the configuration and mapper above:

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);

    Product first = mapper.findById(10L);
    System.out.println(first.getPrice()); // 350000.00

    first.setPrice(new BigDecimal("299000.00"));

    Product second = mapper.findById(10L);

    System.out.println(first == second); // true in this setup.
    System.out.println(second.getPrice()); // 299000.00
}
```

In this example setup, only the first query needs to run SQL. The second call uses the local result containing the modified object.

The data in the table remains `350000.00` because `updatePrice` was never called. This can be verified with a direct JDBC query or a new `SqlSession` after the session above ends. Avoid having other transactions modify the same data during the test.

## 3. Modifying Objects Is Not Dirty Checking

MyBatis maps data and executes SQL specified by the application. It does not track every bean property by default to automatically generate write statements on commit.

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);
    Product product = mapper.findById(10L);

    product.setPrice(new BigDecimal("299000.00"));
    session.commit();
}
```

If no other code runs a write statement, this snippet does not change the price in the `product` table. `commit()` does not automatically turn bean mutations into an `UPDATE` statement.

To write data, you must execute a mapped statement:

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);

    mapper.updatePrice(10L, new BigDecimal("299000.00"));
    session.commit();
}
```

Also distinguish two types of rollback:

- Database transaction rollback undoes uncommitted SQL changes as supported by the database.
- Rollback does not undo setter calls that the application already invoked on Java objects held elsewhere.

Example:

```java
Product product;

try (SqlSession session = sqlSessionFactory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);
    product = mapper.findById(10L);
    product.setName("Temporary name in Java");

    session.rollback();
}

System.out.println(product.getName()); // Still Temporary name in Java.
```

The local cache is cleared during the rollback path, but the `product` reference still exists. Clearing a cache entry does not mean reverting objects held by other code.

## 4. Impact on Lists and Object Graphs

### 4.1. Modifying Elements Inside a List

```java
List<Product> products = mapper.findAll();
products.get(0).setName("Formatted name");

List<Product> again = mapper.findAll();
System.out.println(again.get(0).getName());
```

With the regular `List<Product>` return in this example setup, the local cache can reuse the result list and the beans inside it. Reading again can observe the formatted name.

Even if the application creates a new list, the elements can still be shared:

```java
List<Product> original = mapper.findAll();
List<Product> copiedList = new ArrayList<>(original);

copiedList.get(0).setName("Changed on shared element");

System.out.println(original.get(0).getName());
// Changed on shared element
```

`new ArrayList<>(original)` copies the list structure, not each `Product`.

### 4.2. Modifying List Structure

With a mapper returning a list used directly by MyBatis, sorting, adding, or removing elements can affect the reused result list:

```java
List<Product> products = mapper.findAll();
products.removeIf(p -> p.getPrice().signum() == 0);
products.sort(Comparator.comparing(Product::getName));

List<Product> again = mapper.findAll();
```

Do not assume `again` reflects the original row set and `ORDER BY` ordering. In this case, the local result may have been filtered and sorted in memory.

Collection class details also depend on return types, mapper conversion steps, or interceptors. Do not rely on assuming every collection type keeps the same reference. A safe design principle is to treat mapper results as data not to be arbitrarily mutated to serve another processing branch.

### 4.3. Nested Objects

Suppose `Order` has `Customer` and `List<OrderLine>`. The following changes can all affect consumers sharing the object graph:

```java
order.getCustomer().setEmail("***");
order.getLines().get(0).setQuantity(0);
order.getLines().clear();
```

Copying only `Order` while still assigning the same `customer` or `lines` is a shallow copy. It does not isolate the mutable objects inside.

When designing copies or DTOs, explicitly determine the depth of data that needs independence. Copying the entire graph is unnecessary if only a few fields need to be returned to the UI; a small output model is usually clearer.

## 5. Common Business Risks

### 5.1. Computing Display Price Alters Source Price

```java
Product product = mapper.findById(id);
product.setPrice(product.getPrice().multiply(new BigDecimal("0.90")));

Product usedForValidation = mapper.findById(id);
```

If both calls share the same session and cache key, the subsequent validation step can see the discounted price. If code applies the discount again, the discount can stack.

The proper fix is to keep the original price in the read object and produce the display price in a separate DTO, instead of overwriting the shared source data.

### 5.2. Masking Data Before Returning a Response

```java
Customer customer = mapper.findCustomer(id);
customer.setEmail(maskEmail(customer.getEmail()));
```

If within the same unit of work another branch sends notifications, logs business events, or checks permissions using that object, it may receive the masked email. A presentation change has leaked into business processing.

Instead, map to a response containing the masked email. The original data for business logic remains intact throughout the unit of work.

### 5.3. Creating a Temporary Value and Accidentally Persisting It

Mutating an object does not automatically write to the database, yet the mutated object can be passed into a later write statement:

```java
Product product = mapper.findById(id);
product.setPrice(displayPrice);

// Many other processing steps...
mapper.updatePrice(product.getId(), product.getPrice());
```

At that point, the display price is actually passed into SQL. The cause is the application's data flow, not MyBatis automatic dirty checking.

Separating update commands from read beans helps code readers clearly see which fields are allowed to be written and where values come from.

## 6. Preferred Approach: Convert to a Dedicated Output Model

A simple approach is creating a DTO containing only the data to return. The example below uses `record`, suitable when the project uses a Java version supporting records:

```java
public record ProductView(
        long id,
        String name,
        BigDecimal originalPrice,
        BigDecimal displayPrice) {
}
```

```java
Product product = mapper.findById(id);
BigDecimal displayPrice = product.getPrice()
        .multiply(new BigDecimal("0.90"))
        .setScale(2, RoundingMode.HALF_UP);

ProductView view = new ProductView(
        product.getId(),
        product.getName(),
        product.getPrice(),
        displayPrice);
```

The code does not modify the source bean. `String` and `BigDecimal` are immutable types, so reusing those values in the DTO introduces no setter risk on the values themselves.

If a DTO contains collections or mutable beans, `record` does not automatically provide deep immutability. For example, a `List<OrderLine>` field can still hold `OrderLine` instances with setters. Map elements to an appropriate immutable type, and copy or protect the collection if needed.

`Collections.unmodifiableList(source)` only creates a view that forbids structural modification through that view. It does not copy the source and does not prevent mutating individual elements. `List.copyOf(source)` creates a structurally unmodifiable list yet still holds references to the elements. Neither replaces designing immutable elements.

For projects not yet using records, a DTO class with `final` fields, a constructor, and getters can be used. What matters is how mutable data is managed, not the declaration syntax.

## 7. When an Independently Mutable Bean Is Actually Needed

If business logic needs to edit a draft, create an explicit copy:

```java
static Product copyProduct(Product source) {
    Product copy = new Product();
    copy.setId(source.getId());
    copy.setName(source.getName());
    copy.setPrice(source.getPrice());
    return copy;
}
```

```java
Product loaded = mapper.findById(id);
Product draft = copyProduct(loaded);

draft.setPrice(new BigDecimal("299000.00"));
```

In this example, copying the fields suffices because `long`, `String`, and `BigDecimal` do not form a mutable nested bean graph. If `Date`, arrays, collections, or mutable child beans are added, re-evaluate how copying is done.

For lists:

```java
List<Product> loaded = mapper.findAll();
List<Product> drafts = loaded.stream()
        .map(MyService::copyProduct)
        .collect(Collectors.toCollection(ArrayList::new));

drafts.sort(Comparator.comparing(Product::getName));
drafts.get(0).setName("Draft name");
```

Here `MyService` is the class containing `copyProduct`. The new list has new beans, so structural changes or changes to the copied fields do not affect the source list in the example.

You do not need serialization to copy every object. Explicit mapping makes it visible which fields are carried over, which are recomputed, and where references are still shared.

## 8. Can Clearing Cache or Changing Scope Solve It?

### 8.1. `clearCache()` Refreshes Reads, Not Old Objects

```java
Product first = mapper.findById(10L);
first.setName("Temporary name");

session.clearCache();

Product fresh = mapper.findById(10L);
```

In this example isolated from the second-level cache, the read after `clearCache()` runs SQL and maps a new object. `first` retains the temporary name; `fresh` reflects the data read from the database under the current transaction.

Avoid scattering `clearCache()` throughout services to fix object sharing. Doing so obscures data ownership, increases SQL round trips, and may fail to resolve references already leaked elsewhere.

If the mapper has a second-level cache, `clearCache()` only clears the local cache. The next read can still come from the second-level cache. Therefore, it is not a guarantee that “re-reading definitely hits the database.”

### 8.2. `localCacheScope=STATEMENT`

```xml
<settings>
    <setting name="localCacheScope" value="STATEMENT"/>
</settings>
```

With this scope, independent statement calls do not reuse each other's local results as in `SESSION`. In the example without second-level cache, calling `findById` again queries again and creates a new result via normal mapping.

However:

- Variables already pointing to the same object still see changes to that object.
- Shallow copies still share elements or child beans.
- Second-level cache still needs separate evaluation if enabled.
- Query counts may increase, especially in flows with repeated mapper calls.

This is a cache scope choice to balance behavior and performance, not a substitute for designing purpose-built data models.

### 8.3. Writes, Commit, and Rollback

Write paths through the executor, `commit`, `rollback`, and closing the session typically cause the local cache to be cleared. Yet they do not revert or make immutable the beans already returned.

Do not call `commit()` just to get a fresh object: commit carries transactional semantics and may confirm other SQL changes. If you just need an independent draft, make a copy; if you need cache control, use cache mechanisms aligned with the transaction lifecycle.

## 9. When Using MyBatis with Spring

Mapper beans are usually long-lived, while the actual `SqlSession` is managed by MyBatis-Spring according to execution context and transaction. Two mapper calls within the same transaction can share a session, and thus can also encounter object sharing via the local cache.

```java
@Service
public class ProductService {
    private final ProductMapper productMapper;

    public ProductService(ProductMapper productMapper) {
        this.productMapper = productMapper;
    }

    @Transactional(readOnly = true)
    public ProductView preview(long id) {
        Product product = productMapper.findById(id);
        BigDecimal displayPrice = product.getPrice()
                .multiply(new BigDecimal("0.90"))
                .setScale(2, RoundingMode.HALF_UP);

        return new ProductView(
                product.getId(),
                product.getName(),
                product.getPrice(),
                displayPrice);
    }
}
```

Creating the DTO right in the service limits where the mapper object is used and avoids mutating it for display purposes.

`@Transactional(readOnly = true)` does not lock JavaBean setters. Code can still mutate the bean in memory. This flag also does not turn MyBatis into an automatic object-change tracker.

When a mapper is called outside a transaction, individual calls generally do not share a session. The fact that the symptom does not appear on one screen does not prove the whole system is free of risk; different transaction boundaries can yield different behavior.

Do not share a manually opened `SqlSession` across multiple threads. `SqlSessionTemplate` is designed to manage session access in Spring integration, yet that does not make result beans with setters safe for concurrent mutation.

## 10. Verifying with Integration Tests

A useful test should observe three things simultaneously: Java references, SQL execution counts, and actual database values. Checking only the value returned by the second mapper call makes it easy to confuse in-memory state with persisted state.

The following JUnit 5 example uses the mapper and configuration without second-level cache above. Data is prepared with `id=10`, price `350000.00`, and no other process updating it:

```java
@Test
void changingReturnedBeanDoesNotUpdateDatabase() {
    try (SqlSession session = sqlSessionFactory.openSession()) {
        ProductMapper mapper = session.getMapper(ProductMapper.class);

        Product first = mapper.findById(10L);
        first.setPrice(new BigDecimal("299000.00"));

        Product again = mapper.findById(10L);

        assertSame(first, again);
        assertEquals(
                0,
                new BigDecimal("299000.00").compareTo(again.getPrice()));
    }

    try (SqlSession verification = sqlSessionFactory.openSession()) {
        Product reloaded = verification.getMapper(ProductMapper.class)
                .findById(10L);

        assertEquals(
                0,
                new BigDecimal("350000.00").compareTo(reloaded.getPrice()));
    }
}
```

JUnit imports use `org.junit.jupiter.api.Test` and assertions in `org.junit.jupiter.api.Assertions`. Comparing `BigDecimal` with `compareTo` focuses on numeric value, avoiding dependence on the decimal scale returned by the driver.

Additional scenarios can be added based on application risks:

| Scenario | What to Verify |
|---|---|
| Mutate bean then call same statement again | Same reference and in-memory data changed under `SESSION` scope |
| Mutate bean then read with a new session | Database retains old value if no write SQL ran |
| Mutate bean then call `commit()` without writing | No automatic `UPDATE` is generated |
| Rollback after mutating bean | SQL data is unchanged; bean still held by code keeps modified value |
| Copy only list with `new ArrayList<>(source)` | Element beans are still shared |
| Map to an independent DTO | Transforming display data does not alter source bean |
| Switch to `STATEMENT`, bypass second-level cache | Two independent calls do not reuse local result |
| Write statement between two reads | Local cache is cleared and result is reloaded per configuration |

When measuring SQL, count actual operations via JDBC or inspect appropriate logs. Avoid inferring a cache hit merely because the second call runs fast.

## 11. Daily Coding Rules to Apply

- Treat mapper results as source data for the unit of work; create a DTO or draft when transformations are needed.
- Separate read data, display data, and update parameters when they serve different purposes.
- For collections, clearly distinguish copying the list from copying each element.
- For object graphs, check child beans and mutable fields before claiming a copy is independent.
- Use `clearCache()` or `STATEMENT` to address specific cache-scope needs while checking impacts on SQL and second-level cache.
- Keep sessions and transactions appropriately scoped; do not prolong them just to increase cache reuse.

The core takeaway is that a change to a Java object, a cleared cache entry, and a committed SQL statement are three distinct events. When code clearly reflects that distinction, leveraging the local cache produces fewer surprises and read/write behavior is easier to verify.