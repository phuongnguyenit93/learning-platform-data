# Saving by Projection with Neo4jTemplate.saveAs

This lesson belongs to the **Projection and DTO** chapter of the **SPRING_DATA_NEO4J** module. An entity in an application may contain many properties and relationships, while each update operation only needs to modify part of the graph. If you call a regular `save()` with the entire entity, Spring Data Neo4j processes all mapped properties and relationships on that entity. `Neo4jTemplate.saveAs()` lets you restrict the portion of the graph written using a projection.

In this case, the projection acts as a **write scope blueprint**. It specifies which properties and relationships are included in the save operation. This is useful when one use case updates only contact details, another use case updates the address, or when you want to control which part of the graph persistence touches. However, a projection does not automatically load missing data and does not replace transaction management, authorization checks, or input data validation.

## 1. How do save() and saveAs() differ?

`Neo4jTemplate.save(entity)` saves the entity together with related entities described in the graph mapping. `Neo4jTemplate.saveAs(entity, Projection.class)` saves the entity while considering only the properties and relationships declared in the projection.

| API | Write scope | Return type |
|---|---|---|
| `save(entity)` | Entity and relationship graph per full mapping | Saved entity |
| `saveAs(entity, Projection.class)` | Properties and relationships included in the projection | Saved projection |
| `saveAs(entity, includeProperty)` | Properties selected by the predicate | Saved entity as the domain type |
| `saveAllAs(entities, Projection.class)` | Projection applied to each entity in the collection | List of saved projections |

The `saveAs` API has two primary overloads:

```java
<T, R> R saveAs(T instance, Class<R> resultType);

<T> T saveAs(
    T instance,
    BiPredicate<PropertyPath, Neo4jPersistentProperty> includeProperty
);
```

The first overload uses a static projection type. The second overload uses a predicate to dynamically select properties by path. Both control the scope of the graph to write.

## 2. Example entities

Suppose an application manages customers. The `Customer` entity has contact details, an internal note, and a relationship to an address:

```java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node("Customer")
public class Customer {

    @Id
    private String id;

    private String name;

    private String email;

    private String internalNote;

    @Relationship(type = "LIVES_AT")
    private Address address;

    // constructors, getters and setters
}
```

`Address` node:

```java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Address")
public class Address {

    @Id
    private String id;

    private String street;

    private String city;

    private String postalCode;

    // constructors, getters and setters
}
```

An entity may hold more data than the scope needing updates. For example, an email update use case only needs `name` and `email`; it does not need to modify `internalNote`, the address, or the `LIVES_AT` relationship.

## 3. Declaring a projection as a write blueprint

Create an interface projection containing only the properties to save:

```java
public interface CustomerContactProjection {

    String getName();

    String getEmail();
}
```

Interface accessors must correspond to properties of the domain entity. In this example, `getName()` maps to `Customer.name` and `getEmail()` maps to `Customer.email`.

A projection is not a new entity and does not create a separate Neo4j label. It only describes the subset of data that the persistence operation will consider. Mapping annotations on the domain type such as `@Property` or `@Relationship` still provide the metadata for SDN to map properties accurately in the graph.

## 4. Saving an entity by projection with saveAs

Inject `Neo4jTemplate` and pass the domain object along with the projection type. In Spring Data Neo4j configuration, `Neo4jTemplate` implements `Neo4jOperations`; the service can inject `Neo4jTemplate` directly as shown or depend on the `Neo4jOperations` abstraction to reduce coupling to the implementation:

```java
import com.example.graph.domain.Customer;
import com.example.graph.projection.CustomerContactProjection;
import org.springframework.data.neo4j.core.Neo4jTemplate;
import org.springframework.stereotype.Service;

@Service
public class CustomerService {

    private final Neo4jTemplate neo4jTemplate;

    public CustomerService(Neo4jTemplate neo4jTemplate) {
        this.neo4jTemplate = neo4jTemplate;
    }

    public CustomerContactProjection saveContact(Customer customer) {
        return neo4jTemplate.saveAs(
            customer,
            CustomerContactProjection.class
        );
    }
}
```

When `saveContact(customer)` is called, SDN only considers `name` and `email` per `CustomerContactProjection`. Other properties such as `internalNote` and the `address` relationship fall outside the projection and are not part of the update scope for this call.

Suppose the database currently contains:

```text
(:Customer {
    id: 'cus-100',
    name: 'Lan',
    email: 'old@example.com',
    internalNote: 'VIP customer'
})-[:LIVES_AT]->(:Address {city: 'Da Nang'})
```

The application updates `customer.email` to `lan@example.com` and calls `saveAs`. The operation updates only the properties in the projection. `internalNote` and the `LIVES_AT` relationship are not included in this projection's write scope.

## 5. The return value is the projection

Unlike `save(entity)`, the `saveAs(entity, Projection.class)` overload returns the projection type `R`, not the original domain type `T`.

```java
CustomerContactProjection saved = neo4jTemplate.saveAs(
    customer,
    CustomerContactProjection.class
);

String savedName = saved.getName();
String savedEmail = saved.getEmail();
```

The return value is suitable for flows that need only the selected subset of data. Do not treat it as a complete `Customer`. The projection may omit the ID, notes, or address relationship if those fields were not declared.

If you need to continue processing the full aggregate, reload the full entity via the repository or `Neo4jTemplate.findById(...)`. The API documentation warns that an instance returned from a projection save operation may not be fully hydrated; reusing that instance in a subsequent regular save operation can cause data loss.

## 6. Saving relationships when the projection declares an association

A projection can include relationships and nested projections for related nodes. For example, a use case needs to update the customer's name and the address city:

```java
public interface CustomerAddressProjection {

    String getName();

    AddressProjection getAddress();

    interface AddressProjection {
        String getCity();
    }
}
```

Save with the projection:

```java
CustomerAddressProjection saved = neo4jTemplate.saveAs(
    customer,
    CustomerAddressProjection.class
);
```

This projection includes the `name` property, the `address` association, and the `city` property of the address node. Because the `address` association is declared, it falls within the graph scope considered by the save operation. The `street` and `postalCode` properties of the address are not in the nested projection.

When you want to update properties of a related node, you must include the association itself in the projection. Declaring only root scalar fields does not cause SDN to update related nodes automatically. For relationships with their own properties, the `@RelationshipProperties` class is also treated as an entity in multi-level projections; describe both the properties on the relationship and the projection of `@TargetNode` when the use case needs to persist them.

## 7. Be careful when a projection includes a relationship collection

Suppose `Customer` has multiple delivery addresses:

```java
import java.util.List;

import org.springframework.data.neo4j.core.schema.Relationship;

@Relationship(type = "DELIVERS_TO")
private List<Address> deliveryAddresses;
```

The projection can declare:

```java
public interface CustomerDeliveryProjection {

    String getName();

    List<AddressProjection> getDeliveryAddresses();

    interface AddressProjection {
        String getCity();
    }
}
```

When `deliveryAddresses` is in the projection, the relationship collection belongs to the write scope. If the input entity holds only a subset of addresses because it was previously loaded via a filtered or paginated query, a projection save operation can lose relationships missing from that collection.

For example, the database has three addresses A, B, and C. The application loads only A and B, then passes the entity to `saveAs` with a projection containing `deliveryAddresses`. SDN receives only two elements from the object. If the projection is used to persist the entire association, the relationship to C may be removed according to the submitted collection state.

To avoid unintended data deletion, load at least all data belonging to the association being written. If you only want to update a single address, use an operation targeting that specific node/relationship or use a projection containing only the parts to write without pulling an incomplete collection into the save scope.

## 8. Using predicates to dynamically select properties

If the write scope changes based on runtime conditions, you can use the `saveAs` overload accepting `BiPredicate<PropertyPath, Neo4jPersistentProperty>`.

Example selecting two root-level properties:

```java
import java.util.Set;

import com.example.graph.domain.Customer;
import org.springframework.data.neo4j.core.Neo4jTemplate;

Set<String> includedPaths = Set.of("name", "email");

Customer saved = neo4jTemplate.saveAs(
    customer,
    (path, property) -> includedPaths.contains(path.toDotPath())
);
```

The predicate receives the property path and property metadata. `path.toDotPath()` lets you distinguish nested paths, such as `address.city`, rather than only comparing the trailing field name. The example above selects only `name` and `email` at the root.

If you want to update `address.city`, you must include the `address` association in the write scope and select the nested property by its corresponding path. The API documentation emphasizes that to write properties of an association, the predicate must also include that association property. Do not select only `address.city` while excluding `address` from scope.

Predicates are a way to build dynamic projections. Keep property selection rules explicit, test each path, and avoid writing overly broad conditions like "all non-null properties" unless you intend to update the entire graph.

## 9. Saving multiple entities with the same projection

When multiple entities need the same write mask, use `saveAllAs`:

```java
import java.util.List;

import com.example.graph.projection.CustomerContactProjection;

List<CustomerContactProjection> savedCustomers =
    neo4jTemplate.saveAllAs(
        customers,
        CustomerContactProjection.class
    );
```

The collection API has two similar forms:

```java
List<R> saveAllAs(Iterable<T> instances, Class<R> resultType);

List<T> saveAllAs(
    Iterable<T> instances,
    BiPredicate<PropertyPath, Neo4jPersistentProperty> includeProperty
);
```

`saveAllAs` applies the same projection or predicate to each entity. It does not by itself guarantee a single Cypher statement, a single network round trip, or an appropriately sized transaction. Evaluate batching and transaction sizing separately based on the graph volume being saved.

## 10. Distinguishing read projections from write projections

A projection can be used during reads to limit data returned to the application, and can also serve as a persistence blueprint. However, the two use cases have different goals:

| Aspect | Read projection | Write projection via saveAs |
|---|---|---|
| Goal | Load only data needed for display/processing | Write only selected properties and relationships |
| Input | Query and projection type | Domain object and projection type/predicate |
| Output | DTO or interface projection | Saved projection or entity depending on overload |
| Main risk | Missing data if the projection is treated as a full aggregate | Incomplete writes or deleted associations if input data is incomplete |
| Scope | Read | Persistence |

An interface projection is typically a read proxy and cannot be modified directly like a mutable DTO. If you need to modify data obtained from an interface projection, copy the needed values into a domain entity or mutable DTO, apply business logic, and then call `saveAs` with the appropriate write projection.

For example, the domain entity can provide a method accepting input data:

```java
public void updateContact(String name, String email) {
    this.name = name;
    this.email = email;
}
```

The service loads the entity, updates it through the domain method, and saves by projection:

```java
Customer customer = customerRepository.findById(customerId)
    .orElseThrow();

customer.updateContact(command.name(), command.email());

CustomerContactProjection saved = neo4jTemplate.saveAs(
    customer,
    CustomerContactProjection.class
);
```

## 11. Projections are not an authorization mechanism

A projection limits the properties and relationships processed by a persistence operation. It does not replace authentication, authorization, or data ownership checks.

For instance, omitting `internalNote` from a projection does not mean every user is allowed to update `name` or `email`. The service must still verify that the user has permission to modify the target customer, validate input data, and enforce business rules before calling `saveAs`.

Do not accept arbitrary projection names from the client and use reflection to select a write type. Let the server determine the projection according to the use case and verified permissions.

## 12. Common errors

| Error | Cause | Resolution |
|---|---|---|
| Property is not updated | Field is absent from the projection | Add the corresponding accessor to the write projection |
| Association is not persisted | Projection does not declare the association | Add the association property and nested projection |
| Unintended relationship loss | Written collection contains only partial data | Load the full association before saving or exclude the association from the projection |
| Wrong result type used | Expecting `saveAs(entity, Projection.class)` to return the original entity | Capture the return value as projection type `R` |
| Resaving returned object loses data | Returned projection is not fully hydrated | Reload the full entity before the next save operation |
| Predicate selects wrong nested field | Comparing only the trailing property name | Use full paths such as `path.toDotPath()` |
| Updating related node fails | Predicate selects child field while omitting parent association | Include the association in the predicate as well |
| Using projection as authorization | Confusing write mask with access control | Check permissions and validate commands in the service |

## 13. Testing saveAs

Use Neo4j Test Harness or Testcontainers to verify real outcomes in the graph. A test suite should verify:

1. `saveAs` with a scalar projection updates only the declared fields.
2. Properties outside the projection retain their existing values.
3. A projection with an association updates the related node and relationship properly.
4. Nested projections write only the properties declared at each level.
5. Dynamic predicates select the intended property paths and parent associations.
6. `saveAllAs` applies the same write mask across multiple entities.
7. Full association collections are persisted properly; filtered collections are not mistakenly treated as complete state.
8. Instances returned from `saveAs` are not reused as fully hydrated aggregates if the projection does not contain the entire needed graph.

After a write operation, read back with a full query or inspect via Cypher to confirm properties and relationships outside the projection remain intact. Tests should verify not only that the projection returns expected values, but also that portions of the graph outside the write scope remain unchanged.

## 14. Selection principles

- Use `saveAs(entity, Projection.class)` when a use case has a static, well-defined write scope.
- Use `saveAs(entity, predicate)` when properties must be selected by runtime conditions.
- Use `saveAllAs` when multiple entities share a write mask.
- Declare associations in the projection if you want to update related nodes/relationships.
- When an association is a collection, load all elements within the write scope to avoid unintentional relationship deletion.
- Treat the return value as a projection or entity per overload, not implicitly as a fully hydrated aggregate.
- Reload the entity before subsequent saves if working with the entire graph is needed.
- Maintain validation, authorization, and transactions in the service layer per business requirements.

`Neo4jTemplate.saveAs()` lets you restrict the written portion of the graph according to a static projection or dynamic predicate. By specifying the exact properties and associations to update, applications can perform write operations with clear boundaries. The key is understanding what the projection includes, whether association data has been completely loaded, and whether the returned result type has enough data for subsequent processing steps.

## References

- [Spring Data Neo4j 8.2.0 – Projections and persistence of projections](https://docs.spring.io/spring-data/neo4j/reference/8.2/projections/sdn-projections.html)
- [Spring Data Neo4j 8.2.0 – Neo4jTemplate API](https://docs.spring.io/spring-data/neo4j/reference/8.2/api/java/org/springframework/data/neo4j/core/Neo4jTemplate.html)
- [Spring Data Neo4j 8.2.0 – Neo4jOperations API](https://docs.spring.io/spring-data/neo4j/reference/8.2/api/java/org/springframework/data/neo4j/core/Neo4jOperations.html)
