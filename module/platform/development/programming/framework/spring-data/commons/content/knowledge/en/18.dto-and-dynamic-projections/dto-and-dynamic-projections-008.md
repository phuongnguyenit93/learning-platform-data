# Separating Read Data from Write Inputs to Avoid Saving Incomplete Entities

A product list DTO holding only `id`, `name`, and `price` is a reasonable read result. However, if you use those three values to reconstruct an entity and call `save`, the application may send a state missing `sku`, `tenantId`, description, stock, or metadata down to the data store.

The mistake lies in treating data trimmed for reading as a complete state for writing. Dynamic projections make choosing result shapes more flexible, yet they do not provide partial-update semantics and do not restore unread properties.

In Spring Data Commons, projection contracts, write-command contracts, and repository contracts must be separated. How saving ultimately works depends on the module and store: JPA has a persistence context, merge, and dirty checking; other stores have their own update, replacement, or per-field operation mechanisms.

After this lesson, you will be able to:

- Explain why read projections and DTOs should not be used as full entities for saving.
- Design write-input types that express only the permitted action intent.
- Update an entity within a transaction while preserving properties outside the command's scope.
- Distinguish an unsupplied field, a field sent as null, and Java default values.
- Combine version checks, business rules, and auditing according to the store's mechanism.
- Verify the persisted state rather than checking only the returned DTO.

## 1. Three data types with distinct responsibilities

Suppose the product domain has the following properties:

| Property | Role |
|---|---|
| `id` | Identifier |
| `tenantId` | Data ownership scope |
| `sku` | Product code with its own rules |
| `name`, `price` | Catalog info editable by a use case |
| `description` | Optional content, potentially large |
| `stock` | Inventory count, modified by warehouse use cases |
| `active` | Lifecycle status per business workflow |
| `version` | Concurrency control if supported by store/mapping |
| Auditing metadata | Creation and modification info per configuration |

From the same domain, three data types can exist:

| Kind | Purpose | Should it hold every property? |
|---|---|---|
| Read DTO/projection | Return exactly the data needed for display or processing | Usually holds only a subset |
| Write command/DTO | Describe a valid user or system action | Holds only the inputs of that action |
| Persistent entity/document | Represent state per module mapping | Follows the store's persistence model and lifecycle |

For example, a command to edit name and price does not need to accept stock, tenant, or creation timestamp from the client. Those properties can remain on the entity and must be preserved per their respective rules.

Separating data types helps code readers see this boundary. However, different names alone are not enough: the service and mapper must still implement accurate update semantics.

## 2. Dynamic projections only select the read shape

### 2.1. Read DTOs using records

Examples using Java records:

```java
import java.math.BigDecimal;

public record ProductSummary(
    Long id,
    String name,
    BigDecimal price
) {}
```

A more detailed DTO:

```java
import java.math.BigDecimal;

public record ProductDetails(
    Long id,
    String sku,
    String name,
    BigDecimal price,
    String description,
    boolean active,
    Long version
) {}
```

Records are examples of class-based projections. Instantiating them from queries depends on the module, constructor, and supported mapping. Simply changing a return type will not make arbitrary queries map automatically.

### 2.2. Illustrative repository in Spring Data JPA

Suppose `Product` is a mapped JPA entity with the properties from the table above, and repository scanning is configured:

```java
import java.util.List;
import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;

public interface ProductRepository extends JpaRepository<Product, Long> {

    <T> List<T> findFirst50ByTenantIdOrderByIdAsc(
        String tenantId,
        Class<T> projectionType
    );

    <T> Optional<T> findProjectedByTenantIdAndId(
        String tenantId,
        Long id,
        Class<T> projectionType
    );

    Optional<Product> findByTenantIdAndId(
        String tenantId,
        Long id
    );
}
```

Using the read shapes:

```java
List<ProductSummary> rows = repository
    .findFirst50ByTenantIdOrderByIdAsc(
        tenantId,
        ProductSummary.class
    );

ProductDetails details = repository
    .findProjectedByTenantIdAndId(
        tenantId,
        productId,
        ProductDetails.class
    )
    .orElseThrow();
```

The `Class<T>` parameter lets callers select the projection type per the method contract. It does not mean "the returned object can be used as an input to save".

The application should allow only the read types permitted by the use case. Do not treat a class name sent by a client as an authorization mechanism or an update contract.

### 2.3. Data absent from a DTO does not mean null in the store

`ProductSummary` has no `description`. Therefore, from an instance of this record, the application cannot tell whether the current description is null, an empty string, or long text.

Likewise, a DTO lacking `stock` does not mean inventory is 0. Lacking `active` does not mean the product should be deactivated.

It is missing information in a read shape, not an instruction to mutate data.

## 3. Why reconstructing an entity from a read DTO and saving can be dangerous

### 3.1. A classic anti-pattern

The following code illustrates this on an entity with setters:

```java
Product partial = new Product();
partial.setId(summary.id());
partial.setName(summary.name());
partial.setPrice(summary.price());

repository.save(partial);
```

The remaining properties receive the new object's default values or constructor-initialized values. They are not automatically loaded from the existing record.

If the infrastructure treats the object as the state of an existing entity, those missing values can participate in the update. If it treats it as a new entity, the operation may turn into an insert or fail on duplicate ID/constraints. Both diverge from the intent "update only name and price".

### 3.2. `save` is not a general patch contract

`CrudRepository.save` does not define a universal rule that null properties are ignored or unassigned properties stay untouched in the store.

| Mechanism | What to understand |
|---|---|
| JPA `persist` | Applies to entities recognized as new per repository/provider rules |
| JPA `merge` | Can copy state from a detached object onto a managed instance |
| Document save | Can write the document state per mapping, rather than only the fields the user meant to edit |
| Field-level update | Has its own field set, conditions, and update semantics |

Do not assume "having an id definitely updates only a few fields". New/existing detection can also involve version, `Persistable`, or module configuration.

In JPA, distinguish a lazy attribute that the provider knows is unfetched from a null attribute on a manually constructed entity. They are not the same state. You cannot recreate the ORM's management tracking merely by skipping a setter call.

### 3.3. Default values can look valid

A DTO or entity with primitive fields can hold `0` or `false` even when nothing was supplied. Such values are sometimes type-valid and pass null checks.

For instance, accidentally setting `stock = 0` is more dangerous than an obvious error from a missing price. Therefore, determine which properties the write command genuinely owns and do not copy values outside that scope.

### 3.4. Adding SQL optimization annotations alone does not restore lost information

A mechanism such as an ORM's dynamic update can alter which columns appear in SQL based on dirty state tracked by the provider. It does not know whether null on a manually constructed object meant "not read" or "not intended to edit".

If merging or a mapper has already turned a missing value into an actual change, SQL optimization will not fix the business intent. You must solve it at the input contract and update mechanism.

## 4. Designing a command for a specific write action

Suppose the use case only updates name and price. You can define:

```java
import java.math.BigDecimal;

public record ChangeProductInfo(
    String name,
    BigDecimal price,
    Long expectedVersion
) {
    public ChangeProductInfo {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("Product name is required");
        }
        if (price == null || price.signum() < 0) {
            throw new IllegalArgumentException("Price must be non-negative");
        }
        if (expectedVersion == null) {
            throw new IllegalArgumentException("Version is required");
        }
    }
}
```

This is a command for a single action, not a replacement state for the entire product. In a real system, you can use Bean Validation or a corresponding input validation mechanism while keeping domain rules in the appropriate place.

The command does not accept `tenantId`, `stock`, `active`, or auditing metadata merely because those properties exist on the entity. Identifiers and operation scope can be passed separately from the request path and an authorized context.

`expectedVersion` represents the version the sender based the edit on. It is not a directive to directly overwrite the entity's version with a client-supplied value.

### 4.1. Separating creation, updates, and state transitions

Commands can be distinct:

```text
CreateProduct
ChangeProductInfo
ChangeProductDescription
AdjustStock
ActivateProduct
```

Each command has its own required data, permissions, and rules. There is no need to create one giant command holding every field and then guess which fields matter per endpoint.

An API can use PUT or PATCH per its defined resource contract, yet you must not equate HTTP methods with `save`'s default behavior. The service still needs to translate inputs into explicit domain changes.

## 5. JPA example: loading the entity in a transaction and editing exact properties

### 5.1. Placing update rules in the domain

The following behavior belongs to the `Product` entity in the example:

```java
public void changeCatalogInfo(String newName, BigDecimal newPrice) {
    if (newName == null || newName.isBlank()) {
        throw new IllegalArgumentException("Product name is required");
    }
    if (newPrice == null || newPrice.signum() < 0) {
        throw new IllegalArgumentException("Price must be non-negative");
    }

    this.name = newName.strip();
    this.price = newPrice;
}
```

The entity has a version property managed by JPA, for example:

```java
@jakarta.persistence.Version
private Long version;
```

This is a JPA annotation. For other stores, use their corresponding versioning mechanism and annotation rather than mechanically copying JPA mappings.

### 5.2. Service managing the write boundary

```java
import java.util.Objects;
import org.springframework.dao.OptimisticLockingFailureException;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ProductCommandService {
    private final ProductRepository repository;

    public ProductCommandService(ProductRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public ProductDetails changeInfo(
            String tenantId,
            Long productId,
            ChangeProductInfo command) {

        Product product = repository
            .findByTenantIdAndId(tenantId, productId)
            .orElseThrow();

        if (!Objects.equals(
                product.getVersion(),
                command.expectedVersion())) {
            throw new OptimisticLockingFailureException(
                "Product has changed"
            );
        }

        product.changeCatalogInfo(command.name(), command.price());

        repository.flush();

        return new ProductDetails(
            product.getId(),
            product.getSku(),
            product.getName(),
            product.getPrice(),
            product.getDescription(),
            product.isActive(),
            product.getVersion()
        );
    }
}
```

The example assumes the service is called through a Spring proxy, a suitable JPA transaction manager is configured, and the entity provides the getters shown above. Mapping not-found or conflict errors to responses belongs to the API layer.

Properties outside the command are not reconstructed from a partial DTO. The entity is loaded inside the transaction, and only the name-and-price edit behavior is invoked.

### 5.3. Why doesn't the example call save?

In this JPA case, the entity is managed by the persistence context within the active transaction. Changes are tracked by the provider and synchronized on flush/commit; there is no need to construct another entity to save.

`flush()` in the example proactively synchronizes changes before building the result DTO, so errors and the updated version can be observed after provider synchronization. Flushing is not committing: the transaction can still roll back or fail at completion.

Not needing `save` here is a consequence of the managed JPA entity lifecycle. With repositories for other stores, `save` or an explicit update operation may be required; always follow the module's contract.

This approach also does not require eager-loading every relationship in the entire object graph. What matters is that the entity and needed state are properly managed rather than rebuilt from trimmed read data.

### 5.4. Two layers of version control

Comparing `expectedVersion` with the current version detects when the sender is editing from a stale read. Then JPA's `@Version` mechanism continues to guard against another transaction updating after the service's read.

Comparing version only in Java and then running an unconditional update in the store still leaves a race condition. Conversely, discarding the version the client originally read and overwriting after a fresh load can fail to notice that the client's intent rested on stale data.

Do not assign a client-sent version onto the entity to "make it match". Version is data used for condition checking, and version progression must follow the chosen mechanism.

## 6. Partial updates must preserve the meaning of "not supplied"

### 6.1. Three distinct states

For an optional field such as `description`, a patch contract may specify:

| Input | Meaning |
|---|---|
| `description` field absent | Keep the existing description |
| Field present with null value | Clear the description if business rules allow |
| Field present with string value | Replace the description with the validated string |

For a required field such as product name, a field supplied as null may have to be rejected. Do not apply a single "null always means keep existing" rule across every property and every action.

A read DTO missing a getter does not belong to any of the three states of a patch command. It merely represents a chosen read shape; that missing data must never be used to infer write intent.

### 6.2. An internal type to preserve presence information

You can use a type like the following to represent state after parsing the request:

```java
public record FieldChange<T>(boolean supplied, T value) {

    public FieldChange {
        if (!supplied && value != null) {
            throw new IllegalArgumentException(
                "An unsupplied field cannot carry a value"
            );
        }
    }

    public static <T> FieldChange<T> absent() {
        return new FieldChange<>(false, null);
    }

    public static <T> FieldChange<T> supplied(T value) {
        return new FieldChange<>(true, value);
    }
}
```

The three corresponding internal values are:

```java
FieldChange<String> keep = FieldChange.absent();
FieldChange<String> clear = FieldChange.supplied(null);
FieldChange<String> replace = FieldChange.supplied("New description");
```

This type does not automatically make JSON binding distinguish absent from null. The parsing/adapter layer needs to detect field presence, check data types, and construct the right state. The command also needs to ensure `FieldChange` objects themselves are never unexpectedly null.

In the service, after loading the entity and verifying version, you can apply:

```java
FieldChange<String> change = command.description();

if (change.supplied()) {
    product.changeDescription(change.value());
}
```

This is a snippet applying a patch; `command` is a dedicated command for description, and `changeDescription` is domain behavior enforcing rules on null, length, and content.

If the field is absent, do not invoke the description-changing behavior. If supplied as null, the domain decides whether clearing is permitted.

### 6.3. Why are simpler approaches often insufficient?

- A plain `String description` field can end up null both when omitted and when sent as null, depending on binding.
- `Optional<String>` in common usage does not directly provide all three states: present, clear, and replace.
- Ignoring all nulls in a mapper makes validly clearing an optional field difficult.
- Assigning all nulls onto the entity can accidentally wipe unsupplied data.
- Primitives such as `boolean` and `int` also have default values easily mistaken for real input.

Therefore, define a concrete patch contract and preserve that information across layers. Do not use a mapper to guess what the parsing layer already threw away.

## 7. Mappers only move data; they do not decide edit permissions

### 7.1. A mapper from a read DTO to an entity does not know missing state

A mapper can produce type-valid code that is still semantically wrong:

```text
ProductSummary
    → create new Product
    → assign id, name, price
    → other fields receive defaults
    → save
```

This remains the opening anti-pattern, whether the mapping is handwritten or generated by a library.

The mapper does not know that `stock` must stay untouched, `active` changes only via workflow, or `description` is missing because the screen did not display it. Those decisions belong to the write contract and domain.

### 7.2. Updating an existing object also requires an allowlist

Mapping onto an already-loaded entity can be part of a solution, yet you must specify the exact properties the command is permitted to modify.

For instance, a property-copying utility typically touches matching properties only. It does not delete properties wholly absent from the source, yet it can assign null to same-named properties or copy out-of-scope values if the DTO is overly broad.

For small use cases, calling explicit domain methods is usually easier to review:

```java
product.changeCatalogInfo(command.name(), command.price());
```

If using a mapper to update an existing object, explicitly configure the allowed field list, null policy, and ignored fields. Never let `id`, `tenantId`, creation metadata, or client-supplied version slip into a generic copy.

### 7.3. Collections and relationships need dedicated commands

A detail DTO might hold only a few elements of a relationship for display. Assigning that list back onto the entity can be interpreted as replacing the entire collection.

With mappings configured with cascade or orphan removal, replacing the collection can modify or delete elements absent from the DTO. Distinguish clearly:

```text
Add one element
Remove one element by identifier
Modify one element
Replace the entire set of elements
Leave the set of elements untouched
```

Do not use a trimmed read list as a command to replace an entire relationship. Even a full screen DTO may omit data that a write operation needs to check.

## 8. Applying patterns according to each store's capabilities

### 8.1. JPA: prefer managed entities for domain changes

The service example earlier relies on transactions, managed entities, and optimistic locking. The entity-loading query must have a contract matching the use case; do not reconstruct entities from projections.

There is no need to turn every lazy attribute into eager just to update name and price. Read the data required by business rules and let the provider manage the rest according to the mapping.

If using a direct update query or bulk update, that path may bypass domain method calls and entity callbacks. The persistence context can also retain stale state after an update executed outside the managed entity lifecycle.

Thus, direct update queries need their own way to preserve constraints, version, auditing, and context consistency; they are not automatic drop-in replacements for domain services.

### 8.2. Document stores: a correctly typed entity may still lack full data

A MongoDB query can select only a subset of fields and still map into the domain type. The returned object has the right class yet lacks the full state of the original document.

Calling `save` on such an object must not be implicitly assumed to patch only the read fields. The save mechanism can write the document according to the object's mapped state, losing or altering unfetched fields unexpectedly.

Two design options to consider are:

- Read state per an appropriate write contract, apply changes, and save with supported concurrency control.
- Use the store's per-field update operation, conditioned on identifier, scope, and version.

With the second approach, the logical intent might be:

```text
Condition:
  matching id
  matching tenantId
  version equals expectedVersion

Changes:
  set new name
  set new price
  increment version per policy
  update modification metadata per policy
```

In MongoDB, setting a field to null and removing a field from a document are two distinct operations. A "clear description" contract must decide whether to store null or unset the field, and read queries must handle it accordingly.

### 8.3. Relational stores with conditional updates

An illustrative SQL statement for a conditional update:

```sql
UPDATE product
SET name = :name,
    price = :price,
    version = version + 1
WHERE id = :id
  AND tenant_id = :tenantId
  AND version = :expectedVersion;
```

Other columns are outside this operation's assignment list. However, the service must still validate input data and business rules, and the database needs corresponding constraints where appropriate.

The affected row count must be checked. Zero matching rows can happen because the identifier, scope, or version is no longer valid; how errors are reported depends on the application contract.

This is a logical SQL example, not a general patch API in Spring Data Commons. With R2DBC or other modules, use supported queries, templates, or repository fragments. Do not assume JPA dirty checking applies to a plain object loaded by every store.

### 8.4. Per-field updates do not automatically enforce all invariants

If pricing rules depend on product status, an update conditioned solely on version does not replace checking that rule. Additional predicates, transactions, or store-supported atomic operations may be needed.

Similarly, changing stock needs dedicated mechanisms to prevent lost updates or negative inventory. That is why `AdjustStock` should be a rule-governed action rather than a field incidentally included in a name-editing command.

When choosing explicit updates to avoid loading lots of data, carry the necessary business conditions into that design. Do not drop validation checks just because the SQL or command is shorter.

## 9. Metadata, auditing, and concurrent updates

### 9.1. Separating system-managed metadata from user-supplied data

Creation info, creator, tenant, or identifier may not be editable in this use case. Modification metadata and version, however, may need to update when the change succeeds.

Therefore, the expectation after a name-and-price edit command is not "every other field stays strictly untouched":

| Property group | Example expectation |
|---|---|
| `name`, `price` | Receive valid new values |
| `sku`, `tenantId`, `stock`, `active`, `description` | Preserved per use-case contract |
| Creation metadata | Unchanged |
| Modification metadata | Updated per configuration/policy |
| `version` | Managed by the concurrency control mechanism |

Auditing does not restore business fields wiped by an incomplete write. It manages only configured metadata triggered by the corresponding lifecycle.

### 9.2. Dedicated update queries may require dedicated metadata handling

If an operation bypasses configured auditing callbacks or lifecycles, you must define how modification timestamp, modifier, and version are recorded inside that update path itself.

Do not assume every SQL statement, template update, or driver command triggers the same callbacks as saving an entity. Verify the actual behavior of the module and method in use.

### 9.3. Separating read/write types does not solve lost updates on its own

Two users can both read version `v`. The first updates successfully. The second still sends a shape-valid command, yet based on stale data.

Without proper version checking or concurrency predicates, the second user can still overwrite the first user's changes on the fields included in the command.

Do not retry a conflict by silently replacing `expectedVersion` with the new version and re-submitting the same intent. The user may need to reload or follow a domain-specific reconciliation flow.

## 10. UI flow using read DTOs while sending write commands

An edit flow might look like:

```text
Read ProductSummary for the list
    ↓ select product
Read ProductDetails or required edit data, including version
    ↓ user edits name and price
Create ChangeProductInfo(name, price, expectedVersion)
    ↓ service loads scoped entity and validates
Apply domain behavior inside the appropriate write mechanism
    ↓
Return ProductDetails or a new result DTO
```

There is no need to resend all previously read data. The client sends only the command's inputs along with concurrency-check info per the contract.

If editing directly from the list is allowed, include the needed version in the list DTO or add a step to fetch edit info. Adding version for concurrency control still does not turn the list DTO into an entity for saving.

If the UI does not show the description, it should not send null to overwrite description unless the user explicitly took a clear action per the contract. The distinction between "not on the form" and "wants to clear" must be preserved from UI to service.

An application can also express the version condition via an appropriate HTTP mechanism and translate it into the internal command. How the condition is transported does not eliminate the need to verify it at the write boundary.

## 11. Verifying against persisted state

### 11.1. Preparing test data that exposes dropped fields

A fixture should have clearly recognizable values for fields outside the command's scope:

```text
sku          = SKU-ALPHA
name         = Old name
price        = a valid old price
description  = non-empty description
stock        = 37
active       = true
tenantId     = tenant-a
version      = read version
```

After updating name and price, inspect the stored record re-read via an appropriate context/lookup:

- The new name and price were persisted.
- SKU, description, stock, status, and tenant match the contract.
- No unintended new record was created.
- Creation metadata remains intact; modification metadata and version follow the chosen mechanism.

Checking only the returned DTO is insufficient. The DTO can hold the expected name and price in memory while other fields in the store were wiped or the transaction has not succeeded.

### 11.2. Scenarios to guard against

| Scenario | Expected outcome to verify |
|---|---|
| Valid name and price update | Only command scope and managed metadata change |
| Description omitted in patch | Description stays intact |
| Null sent to clear description | Cleared per store and domain null/absent conventions |
| Null sent for required name | Rejected without writing invalid state |
| Stale version | Conflict reported per contract |
| Invalid tenant or scope | No update outside permitted scope |
| Read DTO lacks stock | Stock is not inferred as 0 |
| Partial relationship projection | Does not replace the entire collection |
| Explicit update bypassing auditing callbacks | Metadata still managed by dedicated design |
| Re-reading after transaction completes | Persisted state matches advertised result |

For concurrency testing, create two reads with the same version, let one update first, and confirm the second is handled as designed. If not all writers honor the version policy, identify that limitation in the system.

### 11.3. Inspecting write statements as supporting evidence

Actual SQL or commands help identify whether an operation is an insert, replacement, or per-field update, and whether version/scope predicates are included.

However, do not conclude from SQL with just a few columns that data is definitely correct. Verify values, affected row counts, and re-read persisted state afterward.

Likewise, a provider might emit SQL updating many columns while preserving every value of the managed entity. The number of columns in SQL and the correctness of write semantics are two aspects that must be evaluated separately.

## 12. Practice exercises

### Exercise 1: Stock wiped from a list screen

A DTO contains only id, name, and price. A mapper creates a new entity with `stock = 0`, and the repository saves it. Why is adding `stock` to the read DTO not a thorough fix?

**Solution hint:** The read contract may still omit other fields and data may already be stale. You need a dedicated command for the edit action, loading appropriate state or doing a properly conditioned per-field update, rather than reconstructing an entity from a read view.

### Exercise 2: Ignoring all nulls

A mapper is configured not to copy nulls to prevent data loss. A user wants to clear the description with null, yet the operation has no effect. What is missing from the design?

**Solution hint:** You need to distinguish absent from intentionally supplied null. An ignore-null policy only protects certain cases and cannot express full patch semantics.

### Exercise 3: Checking version only in Java

A service compares version and then runs an update without a version predicate while another transaction also writes. What gap remains?

**Solution hint:** There is a time window between read/compare and write. You need store-level concurrency control such as optimistic locking or a conditional update suited to the module.

### Exercise 4: Entity mapped from a field-projected document

A query selects only id and name yet returns the `ProductDocument` type. Can it be treated as full state because the class matches?

**Solution hint:** No. The Java type does not prove every field was loaded. Saving a partial document can write incomplete state. You need a write-appropriate load contract or an explicit per-field update operation.

### Exercise 5: Direct update and auditing

A team switches from mutating an entity to a direct update query to write only two columns. Afterward, the modification timestamp stops updating. What must be checked?

**Solution hint:** The update path may bypass previous auditing callbacks. You must establish metadata, version, and business-rule handling on the new write path, and verify state after saving.

## 13. Key takeaways

- Read DTOs and projections are data selected for viewing, not complete state for calling `save`.
- Dynamic projections alter the read shape without creating patch semantics or edit permissions.
- Write commands should describe the action and the fields allowed to change.
- In JPA, updating a managed entity inside a transaction preserves fields outside the command's scope without reconstructing incomplete entities.
- For other stores, use their proper save or conditional-update mechanisms; do not rely on a universal Commons null rule.
- Absent, null, and default values must be distinguished according to the input contract.
- Version, auditing, relationships, and invariants must be handled on every corresponding write path.
- Verify using persisted state and concurrency behavior, not only the returned DTO.