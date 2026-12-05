# Key–Value Pair Structure and Key-Based Lookup

Spring Data KeyValue provides a storage model in which a **key** identifies a **value**. Applications use the key to retrieve a stored object without needing to know the physical location of the data. This model fits data with explicit identifiers, such as customer profiles by code, configurations by name, or products by SKU.

In Spring Data KeyValue, the key is typically derived from an entity's identifier field, while the logical container for data is called a *keyspace*. **KeyValueTemplate** and repositories hide most interactions with the adapter, allowing application code to work with Java entities instead of managing storage structures manually.

## Objectives

After this lesson, you can:

- Distinguish between keyspace, key, and value in a key–value record.
- Explain why the address of a record is determined by both the keyspace and the key.
- Declare an entity identifier with **@Id** and specify a keyspace with **@KeySpace**.
- Look up an entity by key using **KeyValueTemplate** or a repository.
- Recognize when key-based lookup is appropriate and the limitations of this storage style.

## 1. What Does a Key–Value Record Consist Of?

A basic record has the form:

~~~text
key -> value
~~~

- **Key:** the identifier value used to locate the record. For example: **CUS-1042**, **SKU-RED-01**, or **setting:timezone**.
- **Value:** the data associated with the key. The value can be a domain object such as **Customer**, **Product**, or another data structure supported by the adapter.
- **Keyspace:** a logical namespace grouping keys of the same data type. For example: **customers**, **products**, and **settings**.

You can think of a keyspace as a container or a logical table. Within each keyspace, a key identifies a value:

| Keyspace | Key | Illustrative value |
|---|---|---|
| **customers** | **CUS-1042** | **Customer(id=CUS-1042, name="An")** |
| **customers** | **CUS-1043** | **Customer(id=CUS-1043, name="Binh")** |
| **products** | **CUS-1042** | **Product(id=CUS-1042, name="Keyboard")** |

The last two records have the same key string but reside in two different keyspaces. Therefore, the full address of a record is the pair:

\[
\text{Record address} = (\text{keyspace}, \text{key})
\]

The key **CUS-1042** in **customers** does not collide in address with the key **CUS-1042** in **products**.

### Keyspaces Help Separate Data

The keyspace tells the adapter which data region to search. If an application stores multiple entity types, each type can have its own keyspace. This reduces key collisions across data types and clarifies the scope of a read, write, or delete operation.

Keyspace names should be stable and meaningful. Renaming a keyspace can prevent existing data from being found via the new metadata unless the application performs a corresponding data migration step.

## 2. Mapping a Java Entity to Key and Value

Spring Data KeyValue uses entity metadata to determine the keyspace and identifier field. Two common annotations are:

- **@Id** from **org.springframework.data.annotation.Id**: marks the property that serves as the entity's key.
- **@KeySpace** from **org.springframework.data.keyvalue.annotation.KeySpace**: specifies the keyspace to which the entity belongs.

Example of a product entity:

~~~java
import java.math.BigDecimal;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
    private BigDecimal price;

    protected Product() {
        // For object mapping.
    }

    public Product(String id, String name, BigDecimal price) {
        this.id = id;
        this.name = name;
        this.price = price;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public BigDecimal getPrice() {
        return price;
    }
}
~~~

With the object:

~~~java
Product product =
    new Product("SKU-RED-01", "Mechanical keyboard", new BigDecimal("1250000"));
~~~

the metadata indicates:

| Component | Value |
|---|---|
| Entity type | **Product** |
| Keyspace | **products** |
| Key from **@Id** | **SKU-RED-01** |
| Value | The **Product** object along with its properties |

The adapter receives the keyspace, key, and value to perform storage operations. The application does not need to manually concatenate **products:SKU-RED-01** into a physical key; representing the concrete address is the adapter's responsibility.

### Choosing a Good Identifier

A good key typically has the following characteristics:

1. **Unique within the keyspace:** two different entities in the same keyspace must not share a key if they need to be stored as two separate records.
2. **Stable:** the key should not change over the entity's lifecycle. If the business requires changing a display code, consider using a stable ID as **@Id** and storing the display code as another property.
3. **Determinable at lookup time:** the caller must know the key or have a way to obtain the key before invoking a read operation.
4. **Clear normalization rules:** if the key originates from user input, standardize how uppercase, lowercase, whitespace, and special characters are handled. Do not rely on the implicit behavior of individual adapters.

Avoid using a username or an editable attribute as the ID if the business allows changing that attribute frequently.

## 3. Direct Lookup with KeyValueTemplate

**KeyValueTemplate** implements the **KeyValueOperations** abstraction. The template accepts an entity, extracts keyspace and ID information from metadata, and delegates the operation to **KeyValueAdapter**.

With a Map-based adapter, you can create a template as follows:

~~~java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.map.MapKeyValueAdapter;

KeyValueOperations operations =
    new KeyValueTemplate(new MapKeyValueAdapter());
~~~

Example of saving and reading back a product:

~~~java
Product product =
    new Product("SKU-RED-01", "Mechanical keyboard", new BigDecimal("1250000"));

// Save the entity; keyspace and key are inferred from Product metadata.
operations.insert(product);

// Look up by key and entity type.
Product found = operations.findById("SKU-RED-01", Product.class);

if (found != null) {
    System.out.println(found.getName());
}
~~~

In the **findById** call, there are two important pieces of information:

- **SKU-RED-01** is the key to look up.
- **Product.class** specifies the entity type to map and provides metadata to determine the **products** keyspace.

Conceptually, the read operation follows this flow:

~~~mermaid
flowchart TD
    A["findById(key, Product.class)"] --> B["Read Product metadata"]
    B --> C["Determine keyspace: products"]
    B --> D["Receive key: SKU-RED-01"]
    C --> E["KeyValueTemplate calls adapter"]
    D --> E
    E --> F["Find value at (products, SKU-RED-01)"]
    F --> G["Map value to Product"]
    G --> H["Return entity to application"]
~~~

If there is no matching record, the result of a template read operation may be **null**. Therefore, check the result before accessing properties. With repositories following the Spring Data contract, **findById** returns **Optional<T>**, so absence is handled differently.

### Why Pass the Entity Type?

Passing only the key is not enough in a store with multiple keyspaces. The entity type provides metadata so the template knows which scope to search and how to map the value back to a Java object. For example, the same key **CUS-1042** may appear in both **customers** and **products**; the entity type distinguishes those two data regions.

## 4. Lookup Using a Repository

If the application has configured repository infrastructure for the adapter in use, you can operate through a repository. Repositories provide the familiar Spring Data API and keep data-access logic outside the service.

Example:

~~~java
import java.util.Optional;

import org.springframework.data.repository.CrudRepository;

public interface ProductRepository
        extends CrudRepository<Product, String> {
}
~~~

A service can perform lookups as follows:

~~~java
import java.util.Optional;

public class ProductService {

    private final ProductRepository products;

    public ProductService(ProductRepository products) {
        this.products = products;
    }

    public Optional<Product> findProduct(String productId) {
        return products.findById(productId);
    }
}
~~~

The repository uses the ID type **String**, matching the type of the **Product.id** property. The **CrudRepository.findById** contract returns **Optional<Product>**:

~~~java
products.findById("SKU-RED-01")
    .ifPresent(product ->
        System.out.println(product.getName())
    );
~~~

The repository must be registered with the appropriate repository configuration for the KeyValue store or specific adapter. Once wiring is complete, business code only needs to depend on the repository interface.

## 5. Key-Based Lookup vs. Property-Based Search

Key-based lookup is suitable when the record's identifier is already known. For example:

~~~java
operations.findById("SKU-RED-01", Product.class);
~~~

If only the product name is known, such as **Mechanical keyboard**, that is a condition on the value rather than the key. The application needs to use a query mechanism supported by the adapter, or design a dedicated index/key for that lookup requirement.

| Requirement | Operation type | Example |
|---|---|---|
| Product ID is known | Direct key-based lookup | **findById("SKU-RED-01", Product.class)** |
| Product name is known | Property-based query | Find **Product.name = "Mechanical keyboard"** |
| Retrieve products in a keyspace | Read entity collection by type | **findAllOf(Product.class)** if supported by the API/store in use |
| Customer ID is known | Lookup in customer keyspace | **findById("CUS-1042", Customer.class)** |

Direct key-based lookup typically has a short execution path because the adapter can locate the value using the **(keyspace, key)** address. Property-based queries may have to scan or use a separate indexing mechanism. Specific performance depends on the adapter and how it implements queries.

Do not call **findById** with a name or descriptive code if that property is not **@Id**. Spring Data treats the passed value as a key; it does not automatically interpret it as a search condition across all entity properties.

## 6. Common Pitfalls

**Using duplicate IDs in the same keyspace.** If two products share the ID **SKU-RED-01**, they point to the same logical address. Ensure your ID generation rules do not produce collisions.

**Assuming IDs are unique across the entire store.** In a keyspace-based model, IDs are scoped to a keyspace. Different entity types can have the same ID string without necessarily conflicting.

**Looking up with the wrong entity type.** Calling **findById(id, Customer.class)** when the record belongs to the product keyspace causes the template to search in **Customer** metadata. Pass the correct entity type.

**Changing the ID after saving.** The ID determines the record's address. When the ID changes, a read with the new ID may fail to find data stored under the old ID. Treat the ID as immutable; if an identifier must change, execute an intentional process to create a new record and handle the old one.

**Confusing the key with the entire value.** The key only locates the record. Attributes such as name, price, or status remain data inside the value and require property-based queries if you want to search by them.

**Assuming Map has database-level durability.** The Map adapter stores data in process memory. Data may be lost when the application stops or restarts, and it does not automatically provide backup, synchronization, or data sharing across multiple instances. It is a useful choice for practice, testing, or transient data; durability requirements call for an adapter and storage backend that meet those requirements.

## 7. Self-Check

1. An **Order** entity has **@KeySpace("orders")** and **@Id = "ORD-200"**. What is the logical address of the entity?
2. Can a **Customer** and a **Product** be stored with the same ID **100**? What condition determines whether that conflicts?
3. Why is calling **findById("Mechanical keyboard", Product.class)** not equivalent to finding a product by name?
4. When using **KeyValueTemplate**, what information does the passed entity type help determine?
5. What happens to data in the Map adapter when the application process terminates?

**Answer hints:** the address consists of the keyspace and key; IDs can repeat across different keyspaces; **findById** looks up by the mapped ID; the entity type provides metadata on keyspace and mapping; the Map adapter keeps data in process memory so data does not automatically persist across restarts.

## Conclusion

Spring Data KeyValue's key–value structure rests on three components: the keyspace identifies the data region, the key identifies a record within that region, and the value holds the stored entity. **@KeySpace** together with **@Id** provides metadata for mapping; **KeyValueTemplate.findById** and repository **findById** enable identifier-based lookup. When designing entities, choose stable IDs, ensure uniqueness within each keyspace, and clearly distinguish key-based lookup from property-based queries.
