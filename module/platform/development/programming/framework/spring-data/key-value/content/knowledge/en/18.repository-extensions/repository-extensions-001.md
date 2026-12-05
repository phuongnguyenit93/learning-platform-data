# Choosing Derived Methods, Template, or Custom Repository Code

Spring Data KeyValue allows data access through multiple levels of abstraction. **Derived methods** (derived queries) are suitable for simple, stable conditions that are supported by QueryCreator. **KeyValueTemplate** is suitable when you need to build flexible Query/Criteria objects or call KeyValue operations directly. **Custom repository fragments** are suitable when you want to encapsulate custom query logic behind a unified repository API.

Choosing the right approach keeps application code readable and testable. You do not need to cram every query into a long repository method; nor do you need to abandon repositories just because there is one dynamic condition. Base your choice on query complexity, adapter capabilities, and where that logic is reused.

## Objectives

After this lesson, you can:

- Distinguish between derived queries, KeyValueTemplate, and custom repository fragments.
- Choose a querying approach based on complexity and reusability.
- Declare derived repository methods for simple conditions.
- Use KeyValueOperations/KeyValueTemplate to build dynamic Query and Criteria objects.
- Integrate custom operations into a repository using a fragment.
- Avoid circular dependencies between a repository and a fragment implementation.
- Recognize when to extend QueryCreator or the adapter instead of filtering data manually.

## 1. Three Ways to Access and Extend

| Approach | Role | When to use |
|---|---|---|
| Derived query | Spring parses the method name and builds the query | Simple, stable conditions with supported keywords |
| KeyValueTemplate / KeyValueOperations | Call the KeyValue API and build Query/Criteria manually | Dynamic conditions, multi-step operations, or when direct control is needed |
| Custom repository fragment | Encapsulate custom queries behind the repository interface | Specialized logic that belongs in the repository contract and needs to be reused |

These approaches can coexist in a single repository. One repository can have a `findByStatus` method, inherit a fragment for advanced search, and use basic CRUD operations from `CrudRepository`.

## 2. When to Use Derived Queries?

Derived queries are a concise choice for queries with a clear structure. Spring parses the method name, resolves property paths, and translates predicates into queries via the configured QueryCreator.

Example entity:

~~~java
import java.math.BigDecimal;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
    private String category;
    private String status;
    private BigDecimal price;

    protected Product() {
    }

    public Product(
            String id,
            String name,
            String category,
            String status,
            BigDecimal price) {
        this.id = id;
        this.name = name;
        this.category = category;
        this.status = status;
        this.price = price;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public String getCategory() {
        return category;
    }

    public String getStatus() {
        return status;
    }

    public BigDecimal getPrice() {
        return price;
    }
}
~~~

Repository:

~~~java
import java.math.BigDecimal;
import java.util.List;

import org.springframework.data.repository.CrudRepository;

public interface ProductRepository
        extends CrudRepository<Product, String> {

    List<Product> findByStatus(String status);

    List<Product> findByCategoryAndStatus(
        String category,
        String status
    );

    List<Product> findByStatusAndPriceGreaterThanEqual(
        String status,
        BigDecimal minimumPrice
    );
}
~~~

These methods express conditions directly through their names:

- `findByStatus`: equality on the status property.
- `findByCategoryAndStatus`: both category and status must match.
- `findByStatusAndPriceGreaterThanEqual`: status matches and price is greater than or equal to the threshold.

### Advantages

- The interface clearly shows the queries the repository provides.
- No separate implementation class needs to be written.
- Easy to call from services and easy to mock in unit tests.
- Spring manages method-name parsing and query creation.

### When Not to Elongate Method Names?

If a method name has many AND/OR branches, multiple optional parameters, or complex business expressions, the method name becomes hard to read. In addition, query derivation keywords depend on the store's QueryCreator and QueryEngine. Spring Data's general keyword list does not guarantee that every adapter supports all of them.

With Map repositories, verify that the configured QueryCreator and QueryEngine can execute the generated query form. When a condition is not supported, consider using the Query API or extending deliberately.

## 3. When to Use KeyValueTemplate Directly?

KeyValueTemplate provides a lower-level API than repositories. Applications can inject the `KeyValueOperations` interface to avoid depending directly on the implementation class:

~~~java
import java.math.BigDecimal;
import java.util.List;

import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.query.Criteria;
import org.springframework.data.keyvalue.core.query.Query;
import org.springframework.stereotype.Service;

@Service
public class ProductLookupService {

    private final KeyValueOperations operations;

    public ProductLookupService(KeyValueOperations operations) {
        this.operations = operations;
    }

    public List<Product> findActiveProducts(BigDecimal minimumPrice) {
        Query query = new Query(
            Criteria.where("status").is("ACTIVE")
                .and("price").gte(minimumPrice)
        );

        return operations.find(query, Product.class);
    }
}
~~~

The template uses the metadata of `Product.class` to determine the keyspace, while Query/Criteria describe conditions on the entity's properties.

### Dynamic Queries by Filter

A good fit for Template is when filter parameters may or may not be present:

~~~java
public record ProductFilter(
    String category,
    BigDecimal minimumPrice
) {
}
~~~

The service can add conditions only when the user provides values:

~~~java
public List<Product> search(ProductFilter filter) {
    Criteria criteria = Criteria.where("status").is("ACTIVE");

    if (filter.category() != null && !filter.category().isBlank()) {
        criteria = criteria.and("category").is(filter.category());
    }

    if (filter.minimumPrice() != null) {
        criteria = criteria.and("price").gte(filter.minimumPrice());
    }

    return operations.find(new Query(criteria), Product.class);
}
~~~

If you use derived queries for every combination of optional filters, the number of methods can grow rapidly. With dynamic Criteria, the service only adds the conditions that are actually needed.

### When Is Template Suitable?

- Filters change depending on input.
- Query/Criteria must be constructed at runtime.
- Direct calls to `insert`, `update`, `delete`, `count`, or other KeyValue operations are needed.
- The logic is used in only one service and does not need to be exposed as a repository capability.
- Explicit control over how conditions are combined is required.

### Points to Consider

Using Template directly makes the service more aware of the storage API and query property names. If the same query is used in multiple services or is part of the ProductRepository contract, consider moving it into a custom repository fragment.

Template also does not automatically make queries faster. MapKeyValueAdapter may have to iterate through objects in memory to evaluate Criteria. With other adapters, the ability to push conditions down to the store depends on the implementation.

## 4. When to Create a Custom Repository Fragment?

Custom repository fragments allow you to add custom behavior to a repository while keeping the interface as the entry point. Fragments are useful when a query:

- Has many dynamic conditions or specialized business rules.
- Is used in multiple places and should have a unified API.
- Needs to coordinate multiple operations or call KeyValueOperations.
- Is not suitable to express via a method name.

The repository infrastructure must scan the package containing the repository. For a Map store, configuration typically starts with:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackages = "com.example.catalog")
public class MapRepositoryConfiguration {
}
~~~

Place the repository interface and fragment implementation within the package scope discovered by this configuration's conventions, or adjust the scan when the project uses a different package layout.

### Step 1: Declare the Fragment Interface

~~~java
import java.math.BigDecimal;
import java.util.List;

public interface ProductSearch {

    List<Product> searchActive(
        String category,
        BigDecimal minimumPrice
    );
}
~~~

The fragment interface describes the behavior that the repository wants to add.

### Step 2: Write the Implementation

By default convention, the implementation uses the fragment interface name with the `Impl` suffix:

~~~java
import java.math.BigDecimal;
import java.util.List;

import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.query.Criteria;
import org.springframework.data.keyvalue.core.query.Query;

public class ProductSearchImpl implements ProductSearch {

    private final KeyValueOperations operations;

    public ProductSearchImpl(KeyValueOperations operations) {
        this.operations = operations;
    }

    @Override
    public List<Product> searchActive(
            String category,
            BigDecimal minimumPrice) {

        Criteria criteria = Criteria.where("status").is("ACTIVE");

        if (category != null && !category.isBlank()) {
            criteria = criteria.and("category").is(category);
        }

        if (minimumPrice != null) {
            criteria = criteria.and("price").gte(minimumPrice);
        }

        return operations.find(new Query(criteria), Product.class);
    }
}
~~~

The implementation receives `KeyValueOperations` via constructor injection. It does not need to create an adapter or template itself, since Spring already manages the storage beans.

### Step 3: Combine the Fragment with the Repository

~~~java
import java.math.BigDecimal;
import java.util.List;

import org.springframework.data.repository.CrudRepository;

public interface ProductRepository
        extends CrudRepository<Product, String>, ProductSearch {

    List<Product> findByStatus(String status);

    List<Product> findByCategoryAndStatus(
        String category,
        String status
    );

    List<Product> findByStatusAndPriceGreaterThanEqual(
        String status,
        BigDecimal minimumPrice
    );
}
~~~

The repository now has three kinds of capabilities:

- CRUD from `CrudRepository`.
- Derived queries from the `findBy...` methods.
- Dynamic querying from the `ProductSearch` fragment.

Spring Data composes the fragment implementation into the repository proxy when creating the repository bean.

### Implementation Discovery Conventions

By default convention, Spring looks for an implementation named after the fragment interface with the `Impl` suffix. For example:

- Fragment interface: `ProductSearch`.
- Implementation: `ProductSearchImpl`.

The implementation must reside in a package scope that the repository infrastructure can discover. If you change the suffix or scan configuration, check the custom implementation lookup rules for the version of Spring Data you are using.

Avoid generic implementation names like `ProductRepositoryImpl` when extending by fragments if the project uses fragment composition. Fragment-based naming separates individual extensions and makes composing multiple fragments clearer.

Spring Data also supports a single custom implementation for an entire repository under the older convention based on the repository interface name. With newer designs, separate fragments make it easier to compose multiple extensions and avoid a single large implementation class containing all behavior. If you need to change base behavior across many repositories at once, check the custom repository base class configuration options of the repository factory you are using.

## 5. Avoiding Circular Dependencies in Custom Fragments

A common mistake is injecting `ProductRepository` itself into `ProductSearchImpl`:

~~~java
// Do not do it this way.
public class ProductSearchImpl implements ProductSearch {

    private final ProductRepository repository;

    public ProductSearchImpl(ProductRepository repository) {
        this.repository = repository;
    }
}
~~~

The fragment implementation is a constituent part of ProductRepository. Injecting the repository back into its own fragment can create a circular dependency when Spring initializes the beans.

If a fragment needs data access, inject `KeyValueOperations` or an appropriate independent service. When you need to call shared behavior, extract that behavior into a separate bean so both the repository callers and the fragment can depend on that bean.

## 6. Comparing the Three Approaches

| Criterion | Derived query | Direct Template | Custom fragment |
|---|---|---|---|
| Where declared | Repository interface | Service or component | Fragment interface |
| Where logic lives | Spring generates from method name | Service builds Query/Criteria | Fragment implementation |
| Dynamic conditions | Limited when there are many combinations | Flexible | Flexible |
| Reusability | Via repository method | Depends on service organization | Via repository API |
| Coupling to KeyValue API | Low | Higher | High in implementation, low at caller |
| Best suited for | Simple queries | Local queries or direct operations | Specialized, reusable query logic |

### Quick Selection Rules

- Use a **derived query** when conditions are short, stable, and supported by QueryCreator.
- Use **Template directly** when a service needs to build dynamic queries or call KeyValue APIs without exposing them as repository methods.
- Use a **custom fragment** when complex logic needs to be attached to the repository interface and reused.
- If multiple repositories need the same base behavior, consider a custom repository base class; base class configuration depends on the repository infrastructure and store version.

## 7. When Should You Extend QueryCreator or the Adapter?

A custom fragment can organize application logic, but it does not automatically add native capabilities to the storage engine. If a query needs an operator that QueryEngine does not support, there are three directions:

1. **Use existing Query/Criteria:** if QueryEngine already supports the required condition, build the query directly via Template.
2. **Write logic in a custom fragment:** suitable for small datasets or business logic requiring multi-step coordination. Consider the implications of reading all data and filtering in Java.
3. **Extend QueryCreator/QueryEngine or the adapter:** suitable when a new operator is needed at the query layer or when you want to leverage native store capabilities.

Do not load the entire keyspace into Java just to simulate a query that can be executed more efficiently by the storage engine. With the Map adapter, scanning data may be acceptable in learning examples or small datasets; for larger datasets, memory and time costs must be measured.

### Keeping QueryCreator and QueryEngine Compatible

QueryCreator builds the query structure; QueryEngine evaluates that structure. If you replace QueryCreator to produce a new Predicate type that QueryEngine does not know how to interpret, the query will not run properly.

Similarly, a custom fragment using KeyValueOperations remains subject to the capabilities and limitations of the underlying adapter. Moving logic into a fragment does not turn an adapter into an indexed or transactional database.

## 8. Testing Layer by Layer

The three layers should be tested separately:

**Derived query:** create a repository context with the actual adapter, store sample data, and verify that derived methods return the expected results. Check keywords, data types, and edge cases.

**Direct Template:** test the Criteria built for each filter combination. Include cases with null filters, empty strings, boundary values, and no results.

**Custom fragment:** test the fragment implementation through the Spring-created repository to verify fragment composition and wiring. You can test the implementation in isolation if you only need to verify query-building logic.

Example of testing a fragment through the repository:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.math.BigDecimal;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class ProductSearchTests {

    @Autowired
    private ProductRepository products;

    @Test
    void searchActiveFiltersByCategoryAndMinimumPrice() {
        products.save(new Product(
            "P-01", "Keyboard Pro", "KEYBOARD",
            "ACTIVE", new BigDecimal("1200000")
        ));

        products.save(new Product(
            "P-02", "Keyboard Mini", "KEYBOARD",
            "ACTIVE", new BigDecimal("500000")
        ));

        products.save(new Product(
            "P-03", "Mouse Pro", "ACCESSORY",
            "ACTIVE", new BigDecimal("300000")
        ));

        List<Product> result = products.searchActive(
            "KEYBOARD",
            new BigDecimal("1000000")
        );

        assertEquals(1, result.size());
        assertEquals("P-01", result.get(0).getId());
    }
}
~~~

The example assumes the test has configured a Map repository and test data is isolated. With the Map adapter, clear the keyspace between tests or create separate application contexts/stores so tests do not depend on execution order.

## 9. Common Pitfalls

**Using derived queries for filters with too many combinations.** Method names become long and hard to understand. Move dynamic conditions to Template or a fragment.

**Using Template across multiple services with the same logic.** Conditions are duplicated and can diverge. Encapsulate them into a fragment or a shared service.

**Creating a fragment whose implementation is not discovered.** Check the suffix name, package scan, and repository configuration.

**Injecting a repository into its own fragment.** This can create a circular dependency. Inject KeyValueOperations or an independent collaborator.

**Assuming a fragment extends the adapter's capabilities.** A fragment only organizes logic; query operators must still be supported by QueryEngine.

**Filtering all data in Java without evaluating cost.** This may fit small Maps, but should not be used by default for large datasets.

**Ignoring version differences.** QueryCreator, QueryEngine, and Map repository configuration can differ between Spring Data versions. Check the API used by your project.

## 10. Self-Check

1. When is a derived query the best choice?
2. Why is KeyValueTemplate suitable for filters with many optional conditions?
3. How does a custom repository fragment add behavior to a repository?
4. For the fragment interface `ProductSearch`, what is the default implementation name?
5. Why should you not inject ProductRepository into ProductSearchImpl?
6. Can a custom fragment make QueryEngine support a new operator without extending the engine?
7. When should you extend QueryCreator or the adapter?
8. Why should you avoid reading the entire keyspace and filtering in Java for every query?

**Answer hints:** derived queries fit simple, supported conditions; Template builds dynamic Criteria; fragments compose an interface and implementation into the repository proxy; the default implementation is ProductSearchImpl; injecting the repository can create a circular dependency; fragments do not automatically extend the engine; extend when an operator is missing or you want native store capabilities; full-scan filtering incurs memory and time costs.

## Conclusion

Derived queries fit simple conditions, Template fits dynamic queries or direct KeyValue operations, and custom repository fragments encapsulate specialized logic as part of the repository API. Choose based on complexity and reuse needs, keep fragment implementations depending on KeyValueOperations rather than the repository itself, and remember that ultimate querying capabilities remain determined by QueryCreator, QueryEngine, and the adapter.
