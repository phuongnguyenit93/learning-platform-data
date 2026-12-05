# Handling Null IDs, Mismatched ID Types, and Entities Missing Identifiers

Spring Data KeyValue locates an object by its keyspace and ID. Therefore, save, read, update, or delete operations require a valid identifier matching the entity's metadata and the ID type declared by the repository. Three error-prone situations are a null ID, a passed ID whose type does not match the entity's identifier type, and an entity lacking an identifier property recognized by mapping.

It is important to distinguish a **null ID**, a **valid ID with no matching record**, a **mismatched ID type**, and an **entity missing ID metadata**. They do not share the same meaning or the same fix.

## 1. Where Does the ID Live in the KeyValue Model?

A record is located by the pair:

~~~text
(keyspace, id)
~~~

The keyspace identifies the data region; the ID identifies a record within that region. On an entity, Spring Data reads the ID from the property annotated with Spring Data's **@Id**. By mapping convention, a property named **id** can also be recognized as the ID when no explicit **@Id** property exists. When you want to use another name such as **productKey**, annotate it explicitly with **@Id**.

Example:

~~~java
package com.example.keyvalue.product;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;

    protected Product() {
    }

    public Product(String id, String name) {
        this.id = id;
        this.name = name;
    }

    public String getId() {
        return id;
    }

    public void setId(String id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }
}
~~~

The repository must declare an ID type matching the identifier property:

~~~java
package com.example.keyvalue.product;

import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String> {
}
~~~

Here, Product.id is a String, so the ID parameter of ProductRepository must also be String. The `products` keyspace and the `P-100` ID together form the product's address.

## 2. Distinguishing Four Common States

| State | Example | Meaning |
|---|---|---|
| Null ID | product.getId() == null | Entity does not have an identifier value yet; may need a generator or pre-assigned ID |
| Valid ID with no entry | ID P-404 has the right type but has not been stored | Valid lookup; result is Optional.empty() |
| Mismatched ID type | Entity uses String, caller passes 42L | Key value has a different type from the stored ID; adapter may fail to find or reject it |
| Missing ID property | Entity has neither @Id nor a property named id by convention | Mapping has no property to read or assign the entity's identifier |

Do not collapse all of the above into the same "not found" message. A null ID is invalid input for many operations; a correctly typed ID without an entry is a normal lookup result; and missing ID metadata is a model design issue.

## 3. Handling Entities with a Null ID

Spring Data KeyValue provides two insert overloads with different semantics:

~~~java
<T> T insert(T objectToInsert);
<T> T insert(Object id, T objectToInsert);
~~~

### Using insert(entity) to Generate an ID

KeyValueOperations.insert(entity) requires the entity to have an ID property. If the property does not yet have a value, KeyValueTemplate uses the configured IdentifierGenerator to generate an ID matching the property's type and assigns it back to the entity.

Example:

~~~java
Product draft = new Product(null, "Mechanical keyboard");

Product inserted = operations.insert(draft);

System.out.println(inserted.getId());
~~~

This example assumes `operations` is a KeyValueOperations configured with a generator capable of producing the ID type required by Product.id. Check the generator used in your application. If the ID type is not supported by the generator, configure a suitable IdentifierGenerator or assign the ID before inserting.

KeyValueTemplate has a constructor accepting an explicit generator:

~~~java
new KeyValueTemplate(adapter, mappingContext, identifierGenerator);
~~~

This lets the application swap the ID generation strategy instead of relying on a single assumption across all data types.

### Using insert(id, entity) When the Application Supplies the ID

If the ID comes from a business code, an upstream system, or a dedicated ID service, pass the ID explicitly:

~~~java
String id = "P-100";
Product product = new Product(id, "Mechanical keyboard");

Product inserted = operations.insert(id, product);
~~~

This overload requires both `id` and `objectToInsert` to be non-null. Place the exact same value in both the ID parameter and the entity's `@Id` property. If the two values differ, the record may be stored under the passed key while the object describes itself with another ID, causing subsequent reads or deletes using the entity's ID to be inconsistent.

### Do Not Pass null to the Explicit-ID Overload

The following call is invalid:

~~~java
operations.insert(null, product);
~~~

The ID parameter of this overload must be non-null. If you want the framework to generate an ID into the entity's property, use `insert(product)` and ensure the entity has an ID property and a compatible generator.

## 4. Null IDs When Using Repository save

With SimpleKeyValueRepository, `save(entity)` asks `EntityInformation.isNew(entity)` to choose the operation. Under the default ID-based strategy, a null reference ID normally marks the entity as new; the repository delegates to `KeyValueOperations.insert(entity)`.

~~~java
Product draft = new Product(null, "Mechanical keyboard");
Product saved = productRepository.save(draft);
~~~

If a generator is configured and supports the ID type, a value is assigned to the identifier property during insert. If no suitable generator exists, the save operation can fail.

Do not conclude that every entity with a null ID always follows the same branch. `@Version` can participate in newness detection; an entity implementing `Persistable` can provide its own decision via `isNew()`. When using these mechanisms, verify the entity's actual strategy.

For primitive ID types such as `long`, Java has no `null` value. The default value `0` is generally treated by Spring Data as new under the default ID strategy. If you need to clearly represent an unassigned ID state, a wrapper type such as `Long` can express `null` directly.

## 5. Distinguishing a Null ID from a Non-Existent ID

Looking up by ID requires a non-null identifier value:

~~~java
Optional<Product> found =
        operations.findById("P-404", Product.class);
~~~

If `P-404` has the right type but has no entry in the `products` keyspace, the result is `Optional.empty()`. That is the normal outcome of a lookup.

Conversely:

~~~java
operations.findById(null, Product.class);
~~~

A null ID is not a valid lookup request. The API requires a non-null ID and typically throws `IllegalArgumentException` rather than returning `Optional.empty()`.

This distinction applies to other operations as well:

| Operation | Null Input | Valid ID with No Entry |
|---|---|---|
| findById(id, type) | Rejected | Returns Optional.empty() |
| delete(id, type) | Rejected | Returns null if not found |
| insert(id, entity) | Rejected | Can insert if ID does not exist yet |
| update(id, entity) | Rejected | Write behavior depends on adapter; Map adapter may create entry via put |

Therefore, validate for null at the application boundary before calling the API, then handle valid-but-missing IDs separately.

## 6. Mismatched ID Type Between Entity and Repository

The ID type declared in the repository generic must match the type of the identifier property in the entity.

~~~java
// Product has @Id String id
public interface ProductRepository
        extends KeyValueRepository<Product, String> {
}
~~~

The following declaration is mismatched:

~~~java
// Does not match Product.id of type String
public interface ProductRepository
        extends KeyValueRepository<Product, Long> {
}
~~~

Java does not automatically enforce that the repository's generic ID matches the `@Id` property type inside the entity. An inconsistent declaration may still pass some compilation checks, yet cause incorrect behavior when reading, writing, or deleting.

### Type Mismatch in Lookup Arguments

Suppose a product was stored with a String ID:

~~~java
operations.insert("42", new Product("42", "Keyboard"));
~~~

And then you call:

~~~java
Optional<Product> result =
        operations.findById(42L, Product.class);
~~~

`KeyValueOperations.findById` accepts an `Object` ID, so the call compiles. However, `42L` is a `Long`, while the stored key is the String `"42"`. With the Map adapter, these two keys are unequal under Map equality rules, so the lookup returns `Optional.empty()`.

With other adapters, the value might be converted according to custom rules or rejected. Do not rely on an adapter automatically converting `Long` to `String` or vice versa unless a corresponding converter has been configured and tested.

### Do Not Blindly Convert IDs with toString()

Do not work around type mismatches by calling `String.valueOf(id)` everywhere:

~~~java
// Do not use as a general ID conversion rule.
operations.findById(String.valueOf(id), Product.class);
~~~

Arbitrary conversions can lose type information, create inconsistent keys, or collapse two distinct values into the same string. Standardize a single ID type across the entity, repository, service, and API.

## 7. Keeping the Passed ID and `@Id` Property Consistent

The `insert(id, entity)` and `update(id, entity)` overloads allow passing an explicit key. This is useful when the entity does not hold an ID or the ID is managed elsewhere. However, if the entity has an `@Id` property, ensure it matches the passed parameter.

Incorrect example:

~~~java
Product product = new Product("P-100", "Keyboard");

// Storage address is P-200, but entity declares ID as P-100.
operations.insert("P-200", product);
~~~

In this case, the adapter receives key `P-200`; the object carries `P-100`. Subsequent flows calling `findById(product.getId(), Product.class)` will not find the entry just saved.

Correct example:

~~~java
String id = "P-100";
Product product = new Product(id, "Keyboard");

operations.insert(id, product);
~~~

If the ID is produced by an external system, convert and validate it once at the integration boundary, then use the same type and value throughout the processing flow.

## 8. Entities Missing an Identifier Property

An entity may omit `@Id` and still have its ID recognized if it has a property conventionally named `id`. However, if the class has neither an `@Id` property nor a suitable `id` property, mapping has nowhere to read or assign the identifier.

Example of an entity without an ID:

~~~java
@KeySpace("imported-events")
public class ImportedEvent {

    private String payload;

    protected ImportedEvent() {
    }

    public ImportedEvent(String payload) {
        this.payload = payload;
    }

    public String getPayload() {
        return payload;
    }
}
~~~

The following call lacks sufficient metadata to generate an ID and assign it back to the entity:

~~~java
operations.insert(new ImportedEvent("event payload"));
~~~

`insert(entity)` requires the entity to have an ID property so the generator can assign the value. When no identifier property is found, the operation can fail with a metadata error or `IllegalArgumentException`, depending on where the error is detected in the version in use.

### Using Explicit IDs When the Entity Intentionally Holds No ID

If the ID is managed entirely outside the entity, `KeyValueTemplate` still offers overloads taking an explicit key:

~~~java
String eventKey = "source-a:evt-9001";
ImportedEvent event = new ImportedEvent("event payload");

operations.insert(eventKey, event);

Optional<ImportedEvent> loaded =
        operations.findById(eventKey, ImportedEvent.class);
~~~

Here, the keyspace is determined from domain type metadata, while the key is passed separately. This approach suits certain value-style data models, though the application must retain the external key to update, look up, or delete the record.

If you need to use a standard CRUD repository, include an ID property on the entity. `SimpleKeyValueRepository.save(entity)` must obtain the ID from `EntityInformation`; `delete(entity)` also requires the object's identifier. A repository declaring a generic ID while the entity lacks ID metadata is an inconsistent model.

## 9. Choosing Between the Two Ways to Declare an Identifier

### Using `@Id` with Any Property Name

This is the clearest choice when the domain name is not `id`:

~~~java
@KeySpace("products")
public class Product {

    @Id
    private String productKey;

    private String name;

    public String getProductKey() {
        return productKey;
    }
}
~~~

Corresponding repository:

~~~java
public interface ProductRepository
        extends KeyValueRepository<Product, String> {
}
~~~

### Using the `id` Property Convention

Spring Data mapping can recognize a property named `id` by convention:

~~~java
@KeySpace("products")
public class Product {

    private String id;

    private String name;

    public String getId() {
        return id;
    }
}
~~~

Even though the naming convention works, an explicit `@Id` lets readers immediately identify which property is the identifier, especially when the class has multiple similarly named fields such as `id`, `externalId`, or `productCode`.

## 10. Distinguishing Parameter Errors from Metadata Errors

ID errors can surface at different times:

| Timing | Issue | What to Investigate |
|---|---|---|
| Mapping/repository initialization | Entity lacks an ID property or has conflicting metadata | Check @Id, `id` property, and repository generic type |
| Entity insert | ID is null but generator cannot produce required type | Check IdentifierGenerator and property mutability/assignment |
| Insert/update with explicit ID | ID parameter is null | Validate parameter before calling template |
| Find/delete by ID | ID is null | Check request data and service parameters |
| Find by mismatched ID type | Key mismatch or adapter rejects conversion | Compare runtime type with @Id property type |
| Reading after insert | Passed ID parameter differs from actually stored ID | Check `(keyspace, id)` pair and entity field value |

Do not rely solely on the outermost exception class. `KeyValueTemplate` can use `PersistenceExceptionTranslator` to translate certain adapter runtime exceptions into Spring DAO exceptions. Inspect the root cause and stack trace to determine whether the error originates from validation, mapping, generator, or backend.

## 11. Example Service Centralizing ID Control

A service can consolidate ID assignment rules, null checks, and template calls:

~~~java
package com.example.keyvalue.product;

import java.util.Optional;

import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
public class ProductService {

    private final KeyValueOperations operations;

    public ProductService(KeyValueOperations operations) {
        this.operations = operations;
    }

    public Product createWithGeneratedId(String name) {
        Product draft = new Product(null, name);
        return operations.insert(draft);
    }

    public Product createWithAssignedId(String id, String name) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("Product ID must not be blank");
        }

        Product product = new Product(id, name);
        return operations.insert(id, product);
    }

    public Optional<Product> findById(String id) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("Product ID must not be blank");
        }

        return operations.findById(id, Product.class);
    }
}
~~~

The `createWithGeneratedId` method requires `Product` to have an ID property and a generator supporting that type. `createWithAssignedId` validates the ID first, then uses the same value in both the entity and the template parameter. `findById` separates invalid input from a valid ID that does not exist.

In real applications, `isBlank()` only applies to string IDs. If the ID is a UUID or numeric type, apply validation appropriate to that type instead of converting every ID into a string.

## 12. Testing ID Scenarios

Tests should cover both valid outcomes and input errors. The example below assumes `KeyValueOperations` is configured with the Map adapter and `Product` uses String IDs:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.keyvalue.core.KeyValueOperations;

@SpringBootTest
class ProductIdTest {

    @Autowired
    private KeyValueOperations operations;

    @BeforeEach
    void clearProducts() {
        operations.delete(Product.class);
    }

    @Test
    void findsProductWithIdOfTheDeclaredType() {
        operations.insert("P-100", new Product("P-100", "Keyboard"));

        assertThat(operations.findById("P-100", Product.class))
                .isPresent()
                .get()
                .extracting(Product::getName)
                .isEqualTo("Keyboard");
    }

    @Test
    void rejectsNullLookupId() {
        assertThatThrownBy(() ->
                operations.findById(null, Product.class))
                .isInstanceOf(IllegalArgumentException.class);
    }

    @Test
    void wrongRuntimeKeyTypeDoesNotMatchStringKeyInMapAdapter() {
        operations.insert("42", new Product("42", "Keyboard"));

        assertThat(operations.findById(42L, Product.class))
                .isEmpty();
    }
}
~~~

The `wrongRuntimeKeyTypeDoesNotMatchStringKeyInMapAdapter` test demonstrates Map adapter behavior: String key `"42"` differs from Long key `42L`. For other adapters, adjust assertions according to the conversion rules and exceptions documented by that adapter.

Additional test cases to include:

| Case | What to Verify |
|---|---|
| Null ID and valid generator | ID is generated and assigned to the entity |
| Null ID and unsupported generator type | Error is clearly reported without writing a bad entry |
| Insert with explicit ID | Passed ID matches the @Id property |
| Insert with null explicit ID | Rejected |
| Entity without ID property | insert(entity) cannot assign an ID automatically |
| Entity without ID using explicit ID | Template can read it back with the exact external key |
| Mismatched repository generic type | Misconfiguration is caught in mapping/repository tests |
| Correctly typed non-existent ID | Returns Optional.empty() |
| Duplicate ID in same keyspace | Duplicate behavior matches insert policy |
| Same ID in different keyspaces | Both records remain independent |

## 13. Common Mistakes and Fixes

### Calling findById with null and expecting Optional.empty()

A null ID is an invalid argument. Validate before calling the repository or template. Use `Optional.empty()` solely to represent a valid ID with no matching record.

### Using insert(entity) for a class without an ID property

The generator needs to know the target property type to generate and assign an ID. Add `@Id` or an `id` property, or use the `insert(id, entity)` overload if keys are managed externally.

### Using a repository ID generic that mismatches the entity

Match the `@Id` property type with the second type parameter of `KeyValueRepository<T, ID>`. Do not assume Java compiling the interface means metadata is valid.

### Passing string IDs instead of numeric IDs or vice versa

The Map adapter distinguishes keys by runtime type and equality. Unify a single ID type across the API, entity, and repository; convert only at a boundary with explicit rules.

### Passing an external ID different from the entity's internal ID

Ensure the ID argument of `insert(id, entity)` or `update(id, entity)` equals the `@Id` property when the entity has one.

### Using primitive types when an unassigned ID must be represented

Primitives cannot be null. When you need to distinguish an unassigned ID from a valid value, consider a wrapper such as `Long` and understand the corresponding newness rules.

### Masking every ID error as "not found"

Do not convert `IllegalArgumentException`, mapping errors, or conversion errors into `Optional.empty()`. Keep input errors, metadata errors, and absent-record results separate so service/API handling remains accurate.

## 14. Checklist Before Saving or Looking Up

- [ ] The entity has an ID property recognized via `@Id` or the `id` convention.
- [ ] The ID property type matches the repository's generic ID type.
- [ ] If the ID is null, `insert` has a compatible generator or the application assigns an ID.
- [ ] If using `insert(id, entity)`, the ID is non-null and matches the identifier property.
- [ ] If using `findById` or `deleteById`, the argument is non-null and has the right type.
- [ ] Valid IDs with no record are distinguished from null IDs.
- [ ] If the entity lacks an ID property, explicit IDs are used only when the application manages keys externally.
- [ ] The adapter has been tested with the actual runtime ID type.
- [ ] Implicit ID conversion is not relied upon unless a converter is configured.
- [ ] Logs or traces include sufficient keyspace and ID details for diagnosis.

## 15. Self-Check Exercises

1. How does `insert(entity)` handle a null ID, and what metadata must the entity have?
2. Why does `insert(id, entity)` reject a null ID?
3. What is the difference between `findById(null, Product.class)` and `findById("P-404", Product.class)`?
4. Why is `KeyValueRepository<Product, Long>` inappropriate if `Product`'s `@Id` property is of type `String`?
5. With the Map adapter, can `"42"` and `42L` locate the same entry?
6. Can an entity without `@Id` use a standard CRUD repository? Which convention should be checked first?
7. When is the `insert(id, entity)` overload appropriate for an entity that does not store its ID internally?
8. Why must the ID parameter and the `@Id` property stay consistent?

**Hint:** For each call, note the Java type of the ID, its runtime value, the keyspace, and how the ID is obtained: from the entity, from a generator, or from an explicit parameter. Then determine whether it is an input error, a metadata error, or simply a missing-record case.

## References

- [Spring Data KeyValue – KeyValueTemplate API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/core/KeyValueTemplate.html)
- [Spring Data KeyValue – KeyValueOperations API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/core/KeyValueOperations.html)
- [Spring Data KeyValue – IdentifierGenerator API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/core/IdentifierGenerator.html)
- [Spring Data KeyValue – SimpleKeyValueRepository API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/repository/support/SimpleKeyValueRepository.html)
- [Spring Data Commons – PersistentEntity API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/mapping/PersistentEntity.html)
- [Spring Data KeyValue – Core Concepts](https://docs.spring.io/spring-data/keyvalue/reference/repositories/core-concepts.html)
