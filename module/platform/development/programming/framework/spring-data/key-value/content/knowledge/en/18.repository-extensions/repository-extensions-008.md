# Keeping Boundaries Between Business Logic, Repositories, and Adapter Details

In Spring Data KeyValue, a repository is the boundary through which the business layer works with collections of domain objects; the adapter is the infrastructure component that performs reads and writes against the store. A maintainable design keeps business rules inside entities or services, keeps data-access operations inside repositories, and keeps Map, Redis, or other backend details at the adapter layer.

When a basic repository is not enough, Spring Data allows extending the repository with a custom fragment. Fragments let you add specialized queries or storage operations without forcing services to know how the query engine or adapter executes them. Services continue calling an API in the domain language; the repository implementation coordinates with KeyValueOperations to work with the store.

## 1. Why Keep Boundaries Clear?

Consider a business requirement: create a new product, reject an already-used code, and provide a list of active products ordered by name.

If a controller or service manipulates the Map directly, business code must know the keyspace name, Map type, key generation, duplicate checks, and iteration strategy. When switching to another adapter, many places across the application must change.

If the service calls MapKeyValueAdapter directly, it couples to a concrete implementation. If the repository also holds rules like "a discontinued product cannot be reactivated," the repository mixes domain rules with persistence.

A clear layering can be illustrated as follows:

~~~text
HTTP / UI / message consumer
              |
              v
       ProductController
              |
              v
        ProductService
       /              \
      v                v
 Product entity    ProductRepository
                       |
                       v
             Custom repository fragment
                       |
                       v
               KeyValueOperations
                       |
                       v
                KeyValueAdapter
                       |
                       v
               Map / other backend
~~~

Each layer answers a distinct question:

| Layer | Question that layer resolves | Example |
|---|---|---|
| Entity / domain model | How is an object valid and how does it transition state? | Product.activate() |
| Service / use case | Which steps must be coordinated to complete the business task? | Find product, activate, save |
| Repository | Which collections of data does the application need to read or write? | add(), findActiveProducts() |
| Template / mapping | How are IDs, keyspaces, and queries translated into persistence operations? | KeyValueOperations |
| Adapter | How are operations executed on the specific backend? | MapKeyValueAdapter |

Not every project needs a separate interface for every layer. What matters is that dependencies point toward abstractions meaningful to the consuming layer, and backend decisions do not leak into business logic.

## 2. Entities Hold State and Object Invariants

An entity represents a domain object with identity. It can expose methods to protect valid state transitions. Rules that depend only on the object's own state generally belong on the entity.

For example, a product has an ID, name, and active status:

~~~java
package com.example.keyvalue.product;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
    private boolean active;

    protected Product() {
    }

    public Product(String id, String name) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("id must not be blank");
        }
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("name must not be blank");
        }

        this.id = id;
        this.name = name;
        this.active = false;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public boolean isActive() {
        return active;
    }

    public void activate() {
        this.active = true;
    }

    public void deactivate() {
        this.active = false;
    }
}
~~~

Here, the entity holds state and exposes behavior to change state. If activation rules are more complex—such as requiring the product to have a price or pass review—corresponding checks can live in the domain method or a domain policy.

The entity does not need to know whether data is stored in a Map or a remote backend. The @Id and @KeySpace annotations provide metadata for Spring Data mapping; they do not require the entity to depend on MapKeyValueAdapter.

## 3. Services Orchestrate Use Cases

A service executes a business action by coordinating entities, repositories, and other necessary components. A service should not fetch a Map directly, assemble keyspaces, or write queries in adapter-specific syntax.

For example, a service that creates and activates products:

~~~java
package com.example.keyvalue.product;

import java.util.List;

import org.springframework.dao.DuplicateKeyException;
import org.springframework.stereotype.Service;

@Service
public class ProductService {

    private final ProductRepository products;

    public ProductService(ProductRepository products) {
        this.products = products;
    }

    public Product create(String id, String name) {
        Product product = new Product(id, name);

        try {
            return products.add(product);
        } catch (DuplicateKeyException ex) {
            throw new ProductAlreadyExistsException(id, ex);
        }
    }

    public Product activate(String id) {
        Product product = products.findById(id)
                .orElseThrow(() -> new ProductNotFoundException(id));

        product.activate();
        return products.save(product);
    }

    public List<Product> listActiveProducts() {
        return products.findActiveProducts();
    }
}
~~~

ProductAlreadyExistsException and ProductNotFoundException are application-defined business exceptions. The service translates persistence outcomes into outcomes meaningful to the use case: creating a product, reporting an ID conflict, or reporting a missing product.

In this example, the service knows the repository has add and findActiveProducts operations, without knowing whether add is implemented via KeyValueTemplate.insert or a backend command. That is a detail of the repository implementation.

When a rule requires coordinating multiple entities or multiple repositories, the service is usually where orchestration lives. When a rule checks only the internal state of a single entity, prefer placing the behavior on the entity so every caller respects the same invariant.

## 4. Repositories Are Abstractions in the Domain Language

A repository provides a collection-like interface for domain objects. With Spring Data KeyValue, a base repository can extend KeyValueRepository:

~~~java
package com.example.keyvalue.product;

import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String> {
}
~~~

KeyValueRepository provides CRUD operations, counting, existence checks, and read methods supporting sorting/paging per Spring Data's API. The first generic parameter is the entity type; the second is the ID type, which must match the @Id property.

Repository names should reflect the domain collection they manage. Services call products.findById(...) or products.findActiveProducts(), rather than asking to "get the Map named products and read key P-100."

A repository interface can combine:

- Common operations inherited from KeyValueRepository.
- Query methods derived from method names when appropriate.
- Custom repository fragments for specialized queries or operations.

There is no need to write a custom implementation just to wrap an existing CRUD method. Extend when the repository needs a meaningful query or operation not cleanly expressed by the existing API.

## 5. Extending a Repository with a Custom Fragment

Spring Data supports composition: a repository interface extends one or more fragment interfaces, and Spring composes the corresponding implementations into the repository proxy.

Create the fragment interface:

~~~java
package com.example.keyvalue.product;

import java.util.List;

public interface ProductRepositoryCustom {

    Product add(Product product);

    List<Product> findActiveProducts();
}
~~~

The main repository combines the fragment with KeyValueRepository:

~~~java
package com.example.keyvalue.product;

import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String>, ProductRepositoryCustom {
}
~~~

The fragment implementation can use KeyValueOperations:

~~~java
package com.example.keyvalue.product;

import java.util.ArrayList;
import java.util.List;

import org.springframework.data.domain.Sort;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;
import org.springframework.stereotype.Repository;

@Repository
public class ProductRepositoryCustomImpl
        implements ProductRepositoryCustom {

    private final KeyValueOperations operations;

    public ProductRepositoryCustomImpl(KeyValueOperations operations) {
        this.operations = operations;
    }

    @Override
    public Product add(Product product) {
        return operations.insert(product);
    }

    @Override
    public List<Product> findActiveProducts() {
        KeyValueQuery<String> query =
                new KeyValueQuery<>("active == true");

        query.setSort(Sort.by(
                Sort.Order.asc("name"),
                Sort.Order.asc("id")
        ));

        Iterable<Product> matches = operations.find(query, Product.class);
        List<Product> result = new ArrayList<>();
        matches.forEach(result::add);
        return result;
    }
}
~~~

This fragment implementation has two persistence responsibilities:

- add uses KeyValueOperations's insert, so an existing ID in the same keyspace can trigger DuplicateKeyException.
- findActiveProducts builds a KeyValueQuery, sorts by name then id, and converts the Iterable into a List to satisfy the fragment contract.

The default implementation name combines the fragment interface name with the Impl suffix. Thus, ProductRepositoryCustom is normally paired with ProductRepositoryCustomImpl. The implementation must lie within the package scope discovered by repository scanning; the suffix can be configured if the project uses another convention.

This is a custom fragment using Spring Data's modern composition mechanism. For legacy repositories using a single implementation class bound directly to the repository name, check the discovery conventions of your version and project configuration before applying.

## 6. Why Does the Implementation Use KeyValueOperations?

KeyValueOperations is the KeyValue operations abstraction implemented by KeyValueTemplate. It provides methods such as insert, update, findById, find, count, exists, delete, and domain-typed queries.

When a custom fragment uses KeyValueOperations:

- The mapping context remains responsible for resolving IDs and keyspaces.
- Queries are expressed using Spring Data KeyValue's API.
- The repository implementation does not need to know MapKeyValueAdapter or nested Map structures.
- The adapter can be swapped with minimal impact on services and repository contracts, provided the new adapter supports the semantics the application uses.

A repository implementation should not access MapKeyValueAdapter directly just because the application currently uses a Map. Doing so turns a current configuration detail into a repository dependency.

Direct access to KeyValueAdapter should appear only in an infrastructure component that truly needs operations outside the KeyValueOperations API, and that component must be isolated behind an appropriate abstraction. Never let controllers or domain services take the adapter as a dependency.

## 7. Placing Rules in the Right Layer

A quick way to decide is to check what data or knowledge the rule needs:

| Rule or operation | Appropriate place | Reason |
|---|---|---|
| Product name must not be blank | Entity / value object | Invariant of domain data |
| Discontinued product cannot be activated | Entity or domain policy | State transition rule |
| Create product and write to store | Service + repository | Use case coordinating domain and persistence |
| Find product by ID | Repository | Data access by identifier |
| Find active products, sorted by name | Repository query/custom fragment | Query over a collection of data |
| Single request updates multiple entities | Service | Coordinates multiple objects and repositories |
| Choose physical collection/prefix | Adapter | Backend detail |
| Convert object to document or bytes | Converter/adapter | Storage and representation detail |
| Use backend-specific atomic command | Adapter-specific port in infrastructure | Capability absent from general abstraction |

There is no mechanical rule that every method containing the word "business" must live in a service. Look at where the data is owned and where enough information exists to guard invariants. An entity can protect its own state; a service coordinates multiple entities; a repository retrieves collections.

## 8. Do Not Let Adapter Details Leak Through the Repository Contract

A good repository contract returns entities, value objects, Optionals, or collections meaningful to the application. Avoid letting services depend on types that exist only because of the current backend:

- Map or ConcurrentHashMap.
- KeySpaceStore.
- Map.Entry or internal storage structures.
- Backend-specific cursors or connection handles.
- Physical collection, table, prefix, or namespace names.

Bad example:

~~~java
public interface ProductRepository {

    Map<Object, Object> getRawProductMap();
}
~~~

This method forces callers to understand the physical structure of the Map adapter. If the adapter is replaced with a remote store, the contract no longer fits.

Instead, expose domain-oriented operations:

~~~java
public interface ProductRepository {

    Optional<Product> findById(String id);

    List<Product> findActiveProducts();
}
~~~

The repository may use a Map, KeyValueTemplate, or another backend internally; callers receive only domain data.

## 9. When General Abstractions Are Insufficient for Atomic Operations

Some requirements cannot be fully expressed by the general repository/template API—for example, "write the product only if the ID does not yet exist, and both check and write must be atomic on the backend." An exists-then-insert sequence does not guarantee atomicity under concurrent requests.

If the backend provides a dedicated atomic primitive, do not inject MapKeyValueAdapter or a Redis client directly into ProductService. Define a port representing the capability the use case requires:

~~~java
package com.example.keyvalue.product;

public interface ProductAtomicWriter {

    boolean insertIfAbsent(Product product);
}
~~~

An infrastructure implementation can use the current backend's atomic command:

~~~java
import org.springframework.stereotype.Component;

@Component
public class BackendProductAtomicWriter implements ProductAtomicWriter {

    private final BackendClient client;

    public BackendProductAtomicWriter(BackendClient client) {
        this.client = client;
    }

    @Override
    public boolean insertIfAbsent(Product product) {
        // Convert Product to the backend format and invoke the atomic primitive.
        return client.putIfAbsent(
                "products",
                product.getId(),
                product
        );
    }
}
~~~

BackendClient and putIfAbsent in the example are hypothetical abstractions, not Spring Data KeyValue APIs. A real implementation must use a primitive guaranteed atomic by the backend and must define serialization, keyspace, and ID handling.

The service can depend on ProductAtomicWriter when atomic insert is a use case requirement. The business layer sees only the "insert if absent" capability; it knows nothing of physical commands or client libraries. When switching backends, swap the port implementation while keeping the business contract stable.

Do not assume MapKeyValueAdapter provides an atomic insert-if-absent primitive by default merely because its default Map is ConcurrentHashMap. A check-and-write sequence spanning multiple calls can still encounter race conditions.

## 10. Distinguishing Custom Queries from Business Orchestration

Custom repository fragments fit queries that need to access data in a specific way. For example:

- Filtering active products.
- Sorting by multiple properties.
- Looking up data by a property path.
- Combining persistence-layer read/write operations into a clean repository API.

Services fit multi-step workflows:

~~~java
public Product publish(String id) {
    Product product = products.findById(id)
            .orElseThrow(() -> new ProductNotFoundException(id));

    product.activate();
    Product saved = products.save(product);

    auditService.recordPublished(saved.getId());
    notificationService.notifyPublished(saved);

    return saved;
}
~~~

This service snippet coordinates loading the product, transitioning its state, saving it, recording an audit entry, and sending notifications. The repository should not take responsibility for sending notifications or deciding publishing policy.

Conversely, if a custom query needs to fetch a set of records by condition, putting all query logic in the service couples the service to SpEL syntax, Sort, or query engine details. Encapsulate the query inside the repository.

## 11. Transaction Boundaries and Map Adapter Limitations

Services are usually where use case boundaries—and transaction boundaries if the storage system supports transactions—are defined. However, placing @Transactional on a service does not automatically create transactions for every KeyValue adapter.

MapKeyValueAdapter stores objects in process memory. It does not inherently provide durable transactions, multi-operation rollback, replication, or data recovery after JVM shutdown. If a use case requires atomicity across multiple operations, verify the capabilities of the configured adapter and transaction manager.

For example, the service calls:

~~~java
public void transferCategory(String sourceId, String targetId) {
    Product source = products.findById(sourceId).orElseThrow();
    Product target = products.findById(targetId).orElseThrow();

    source.deactivate();
    target.activate();

    products.save(source);
    products.save(target);
}
~~~

Two save calls do not become an atomic operation merely because they sit in the same service method. If the second write fails after the first succeeds, state may be only partially updated unless the adapter and transaction manager provide corresponding guarantees.

Layer boundaries help place transactions in the right spot, but they do not substitute for actual backend transaction capabilities.

## 12. Testing Each Boundary Independently

Separating layers makes testing easier because each test has a single focus:

| Test type | Primary component | What to verify |
|---|---|---|
| Entity unit test | Product | Invariants and state transitions |
| Service unit test | ProductService + fake/mock repository | Use case calls the right operations and handles outcomes |
| Repository integration test | ProductRepository + Map adapter | Queries, mapping, insert/update, and keyspaces work properly |
| Adapter contract test | Specific adapter | Put/get/delete/find/count contract is upheld |
| Application integration test | Spring context | Repository fragment is discovered and composed into the proxy |

### Entity Unit Test

~~~java
@Test
void activateChangesProductState() {
    Product product = new Product("P-100", "Keyboard");

    product.activate();

    assertThat(product.isActive()).isTrue();
}
~~~

This test does not need to start Spring or the Map adapter because it tests only entity behavior.

### Service Unit Test

~~~java
@Test
void activateLoadsChangesAndSavesProduct() {
    Product product = new Product("P-100", "Keyboard");
    when(products.findById("P-100")).thenReturn(Optional.of(product));
    when(products.save(product)).thenReturn(product);

    Product result = service.activate("P-100");

    assertThat(result.isActive()).isTrue();
    verify(products).save(product);
}
~~~

This test focuses on the use case. It does not need to know whether the repository implementation calls KeyValueTemplate or which adapter is used.

### Custom Fragment Integration Test

~~~java
@SpringBootTest
class ProductRepositoryIntegrationTest {

    @Autowired
    private ProductRepository products;

    @BeforeEach
    void clearStore() {
        products.deleteAll();
    }

    @Test
    void findsActiveProductsInNameOrder() {
        Product keyboard = new Product("P-2", "Keyboard");
        Product adapter = new Product("P-1", "Adapter");

        keyboard.activate();
        adapter.activate();

        products.add(keyboard);
        products.add(adapter);

        List<Product> result = products.findActiveProducts();

        assertThat(result)
                .extracting(Product::getId)
                .containsExactly("P-1", "P-2");
    }
}
~~~

This test verifies that Spring discovers the fragment implementation, executes the active == true query, and applies the Sort by name then id. It tests integration with the configured Map adapter; it does not prove that another backend shares the same performance or semantics.

If a repository fragment is not discovered, check the fragment interface's package, implementation name, repository scan base package, and configured implementation suffix. Do not work around it by moving query logic into the service; that is a repository infrastructure discovery issue.

## 13. Signs That Boundaries Are Breaking Down

### Service Depends Directly on MapKeyValueAdapter

The service knows about a concrete backend. Swapping adapters will force changes to use cases. Move the operation into a repository or a business-meaningful port.

### Service Assembles Keyspaces and IDs Manually

The service is taking over storage mapping. Let the repository/template determine keyspaces and IDs from entity metadata.

### Repository Executes Multi-Step Business Rules

The repository is taking over the service role. Move orchestration up into the service; keep the repository focused on querying and persistence.

### Repository Returns a Map or Backend Cursor

The contract is leaking storage details. Return entities, value objects, or result types meaningful to callers.

### Service Writes SpEL Directly for Each Use Case

The service knows about the query engine. Encapsulate the expression and Sort inside a domain-named repository method.

### Custom Fragment Merely Wraps Existing CRUD

The new implementation adds no meaningful behavior or abstraction. Use the API inherited from KeyValueRepository directly.

### Assuming All Adapters Share Identical Transactions and Durability

Abstractions standardize APIs, not all operational guarantees. Verify transaction, atomicity, durability, and consistency behavior for your specific backend.

## 14. Checklist When Extending a Repository

- [ ] Repository contract uses domain-meaningful names and types.
- [ ] Basic CRUD is inherited from KeyValueRepository when appropriate.
- [ ] Custom fragments add only genuinely needed queries or persistence operations.
- [ ] Fragment implementations are placed in the right package and follow discovery conventions.
- [ ] Repository implementations use KeyValueOperations rather than depending on MapKeyValueAdapter when no adapter-specific API is required.
- [ ] Entities protect invariants and internal state transitions.
- [ ] Services orchestrate use cases and handle persistence results.
- [ ] Keyspace, Map, prefix, collection, and cursor details do not leak into services.
- [ ] When a dedicated atomic primitive is required, an infrastructure port is isolated from domain/service layers.
- [ ] Transactions and durability are verified against the actual adapter.
- [ ] Unit tests exist for entities/services and integration tests exist for repository fragments.

## 15. Self-Check Exercises

1. Why should ProductService depend on ProductRepository instead of MapKeyValueAdapter?
2. Should the rule "product name must not be blank" be enforced in the entity, service, or repository? Why?
3. When should you create a custom repository fragment instead of writing the query in a service?
4. By what convention does Spring Data pair a fragment interface with its implementation?
5. Why is KeyValueOperations a better dependency than MapKeyValueAdapter in a custom repository implementation using general KeyValue APIs?
6. If the backend has an atomic insert-if-absent command that KeyValueOperations cannot express, how should the dependency be structured?
7. Why does @Transactional on a service not automatically guarantee rollback when using MapKeyValueAdapter?
8. Which test verifies that Spring discovers a repository fragment and composes it into the repository proxy?

**Hint:** For each action, trace dependencies from the service down to the repository and adapter. If the service has to know about Maps, keyspace names, SpEL, or backend clients, check whether that responsibility can move down behind a more suitable abstraction.

## References

- [Spring Data Commons – Custom Repository Implementations](https://docs.spring.io/spring-data/commons/reference/repositories/custom-implementations.html)
- [Spring Data KeyValue – KeyValueRepository API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/repository/KeyValueRepository.html)
- [Spring Data KeyValue – KeyValueOperations API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueOperations.html)
- [Spring Data KeyValue – Map Repositories](https://docs.spring.io/spring-data/keyvalue/reference/4.1/keyvalue/repository/map-repositories.html)
