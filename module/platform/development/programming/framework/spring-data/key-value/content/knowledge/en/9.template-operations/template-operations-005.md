# Reading All Objects by Type with findAll

In the **SPRING_DATA_KEY_VALUE** module, `KeyValueTemplate` provides an API for operating directly on the key-value store, while repositories provide access per entity type. When you need to read all objects of a given type, you can use `findAll` on the template or the repository. This operation is useful for displaying lists, processing small batches, or inspecting data inside a keyspace.

`findAll` reads all objects of the specified type within the scope of the storage backend used by the template or repository. Results are typically returned as an `Iterable`, so the application should iterate sequentially and avoid assuming that the data has already been materialized into a `List` or ordered by business criteria.

## 1. What Data Does `findAll` Read?

Each entity in Spring Data KeyValue is mapped to a keyspace and has its own ID. When calling `findAll` with an entity type, Spring Data uses that type's metadata to determine the scope of data to read.

For example, an application stores customers and products in the same adapter:

```text
KeyValue store
├── keyspace "customers"
│   ├── "cus-1001" -> Customer
│   └── "cus-1002" -> Customer
└── keyspace "products"
    ├── "prd-001" -> Product
    └── "prd-002" -> Product
```

Calling `findAll(Customer.class)` reads the `Customer` objects in the corresponding keyspace. It does not mean reading every entity type in the adapter. To read products, pass `Product.class` or invoke the Product repository.

## 2. Reading All Objects with KeyValueTemplate

You can use `KeyValueTemplate` directly when a service needs template-level operations. Example configuring the template with the Map adapter:

```java
@Configuration
public class KeyValueConfiguration {

    @Bean
    KeyValueTemplate keyValueTemplate() {
        return new KeyValueTemplate(new MapKeyValueAdapter());
    }
}
```

Suppose the entity is declared with a keyspace and ID:

```java
@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String name;

    // Constructors, getters, and setters
}
```

A service can invoke `findAll` by type:

```java
@Service
public class CustomerCatalogService {

    private final KeyValueTemplate keyValueTemplate;

    public CustomerCatalogService(KeyValueTemplate keyValueTemplate) {
        this.keyValueTemplate = keyValueTemplate;
    }

    public Iterable<Customer> findAllCustomers() {
        return keyValueTemplate.findAll(Customer.class);
    }
}
```

The `Customer.class` argument supplies the target type so the mapping context resolves the entity metadata and keyspace. The template executes the read through the configured adapter. If the template uses the Map adapter, results are retrieved from the data currently stored in that adapter's Map.

## 3. Reading All Objects with a Repository

If the application already has a repository, you can use the `findAll()` method inherited from Spring Data repository interfaces:

```java
public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {
}
```

Service using the repository:

```java
@Service
public class CustomerService {

    private final CustomerRepository customerRepository;

    public CustomerService(CustomerRepository customerRepository) {
        this.customerRepository = customerRepository;
    }

    public Iterable<Customer> findAllCustomers() {
        return customerRepository.findAll();
    }
}
```

The two approaches serve similar purposes but sit at two different API layers:

| Call | Scope | When Suitable |
|---|---|---|
| `keyValueTemplate.findAll(Customer.class)` | Template and passed entity type | Services needing direct `KeyValueTemplate` operations |
| `customerRepository.findAll()` | Repository bound to the `Customer` type | Business code preferring entity-specific repositories |

When the application already organizes business logic around repositories, `findAll()` usually yields simpler calling code because the entity type is already declared in the repository definition.

## 4. Return Type and Iteration

`findAll` returns `Iterable<T>` in the `KeyValueTemplate` API and base repositories. `Iterable` lets callers traverse results without forcing the API to expose its internal collection structure.

```java
Iterable<Customer> customers =
        keyValueTemplate.findAll(Customer.class);

for (Customer customer : customers) {
    System.out.println(customer.getId() + " - " + customer.getName());
}
```

You can use `forEach` when you only need to process each element:

```java
customers.forEach(customer ->
        log.info("Customer {}", customer.getId())
);
```

Avoid forcing the result into a `List` unless indexed access or multiple passes are required. If an independent list is needed for in-memory sorting or pagination, copy the results explicitly:

```java
List<Customer> customerList = new ArrayList<>();
customers.forEach(customerList::add);

customerList.sort(Comparator.comparing(Customer::getName));
```

Copying allocates an additional collection and holds elements in memory. For large datasets, this increases memory overhead and processing time.

## 5. Handling Empty Data

If the keyspace has no matching records yet, `findAll` returns an empty `Iterable`. The application can iterate over the result without treating `null` as an absent result list.

```java
Iterable<Customer> customers =
        customerRepository.findAll();

if (!customers.iterator().hasNext()) {
    log.info("No customers have been stored yet");
}
```

If multiple iterations are needed, do not assume every `Iterable` is a safely repeatable collection or can produce multiple iterators over the same snapshot. You can convert to a `List` once if the dataset is small and the results need to be reused.

Do not use `null` to represent an empty result. Follow the API contract and check elements via the iterator or convert to a collection when specifically needed.

## 6. `findAll` and Keyspace Scope

`findAll(Customer.class)` reads according to `Customer`'s metadata, including the keyspace declared via `@KeySpace` or resolved by the default mapping strategy. Example:

```java
@KeySpace("customers")
public class Customer {
    @Id
    private String id;
    private String name;
}

@KeySpace("products")
public class Product {
    @Id
    private String id;
    private String name;
}
```

```java
Iterable<Customer> customers =
        keyValueTemplate.findAll(Customer.class);

Iterable<Product> products =
        keyValueTemplate.findAll(Product.class);
```

The two calls read two separate entity groups. The same adapter can hold multiple keyspaces; `findAll` does not merge different entity types into a single list.

If there are multiple `KeyValueTemplate` beans using separate adapters, each template only reads data from the adapter it references. Calling `findAll(Customer.class)` on two different templates does not imply reading the same dataset. When results are unexpected, check both the keyspace name and the template/repository's adapter.

## 7. `findAll` Is Not Equivalent to Filtered Querying

`findAll` fetches all objects of the requested type. It does not accept business criteria such as status, date range, or tenant. If only a subset of data is needed, use query APIs supported by the adapter, or filter at the application layer when the dataset is small and full scanning is acceptable.

Example filtering after reading:

```java
List<Customer> activeCustomers = new ArrayList<>();

for (Customer customer : customerRepository.findAll()) {
    if (customer.isActive()) {
        activeCustomers.add(customer);
    }
}
```

This approach is simple but scans all customers. When record counts grow large, evaluate query methods, `KeyValueQuery`, or adapter-specific query capabilities to push criteria down to the storage layer if supported.

For multi-tenant data, never rely on `findAll()` and return all results to the caller before checking permissions. Apply tenant scoping and access control checks at the service layer or use conditional queries supported by the backend. A keyspace is not an authorization mechanism.

## 8. Performance and Memory Cost

Reading all data generally scales in cost with the number of elements. With the Map adapter, this operation traverses the values in the entity's keyspace. Therefore, if a keyspace contains hundreds of thousands or millions of records, `findAll` can consume significant time and memory.

Points to consider:

1. **Record count:** estimate the maximum number of entities that may reside in the keyspace.
2. **Entity size:** objects with many fields, nested collections, or binary payloads increase overhead.
3. **Result consumption:** iterating element by element is usually cheaper than copying everything into a List.
4. **Call frequency:** avoid calling `findAll` repeatedly on every request if the data is large and rarely changes.
5. **Alternative queries:** if only a subset is needed, use queries or an appropriate backend instead of loading everything.

`Iterable` does not guarantee that data is streamed from the backend. With the Map adapter, objects already reside in process memory; returning an `Iterable` does not turn a Map into a truly paginated or streaming data store.

## 9. Consistency When Reading Concurrently with Writes

The default Map adapter uses a Map structure supporting concurrent access. That makes operations on the mapping structure safer when multiple threads access it simultaneously, but it does not guarantee `findAll` produces an atomic snapshot of the entire keyspace.

If another thread inserts, updates, or deletes records during iteration, the observed result set depends on the adapter and the underlying Map implementation. With `ConcurrentHashMap`, the iterator is weakly consistent: it may reflect some modifications occurring during traversal and does not represent an immutable point-in-time snapshot.

Therefore:

- Do not use `findAll` concurrently with writes to generate reports requiring an exact snapshot without a synchronization mechanism.
- Do not assume stable ordering or ordering by ID, creation time, or name.
- If consistent point-in-time data is required, design a locking/snapshotting mechanism or use a backend supporting transactions and appropriate snapshots.
- If the results only serve a routine display screen, explicitly decide whether data changing mid-read is acceptable.

## 10. When Should `findAll` Be Used?

`findAll` is suitable in these situations:

- The dataset is small and clearly bounded.
- Admin tools or demo screens need to display all records.
- Tests need to inspect the current contents of a keyspace.
- Small batch jobs need to iterate over all objects of one type.
- Temporary data in the Map adapter can be traversed in full without significant memory pressure.

Consider conditional queries, pagination, or another backend when:

- The keyspace grows large or unbounded.
- Only a subset of records is needed by status, tenant, or time.
- The application requires deterministic ordering, snapshots, or consistent pagination.
- Loading all data impacts response times or heap usage.
- Multiple instances need to query the same durable data store.

## 11. Combined Service Example

The following example reads all customers and maps them into DTOs to return to the API layer. Converting helps avoid exposing stored entities directly outside the service:

```java
public record CustomerView(String id, String name) {
}

@Service
public class CustomerQueryService {

    private final CustomerRepository customerRepository;

    public CustomerQueryService(CustomerRepository customerRepository) {
        this.customerRepository = customerRepository;
    }

    public List<CustomerView> findAllViews() {
        List<CustomerView> result = new ArrayList<>();

        for (Customer customer : customerRepository.findAll()) {
            result.add(new CustomerView(
                    customer.getId(),
                    customer.getName()
            ));
        }

        return result;
    }
}
```

The service above works well when the dataset is bounded. If the list is large, design a paginated API or conditional query rather than building a `List` containing every result on every request.

## 12. Checklist Before Calling findAll

| Question | What to Verify |
|---|---|
| Which entity type is being read? | Pass the right class to the template or invoke the right repository |
| Which keyspace is used? | Check `@KeySpace` and the mapping context |
| Which adapter does the template use? | Confirm the right data store is being read |
| How large can the result get? | Estimate entity count and size |
| Is sorting or filtering needed? | Use a query or explicit processing instead of assuming order |
| Are multiple passes needed? | Only materialize into a List when truly necessary |
| Are there concurrent writes? | Define consistency requirements during traversal |
| Is there tenant partitioning? | Apply permission checks and tenant filters before returning results |

`findAll` is the direct way to read all objects of an entity type in Spring Data KeyValue. Use it when the data scope is small and full traversal is appropriate; for large datasets or requirements involving filtering, pagination, and snapshots, choose a query API or backend capable of supporting them. Understanding entity type, keyspace, template, and adapter properly prevents reading the wrong data scope and keeps operation costs under control.
