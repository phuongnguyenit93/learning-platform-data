# Refactoring a DTO Class into a Record and Verifying Existing API Contracts

## 1. Context and Practice Objectives

A DTO (Data Transfer Object) carries data between application layers or between an application and an API client. A typical DTO often has fields, constructors, getters, and setters. This approach is familiar, but it introduces boilerplate and allows object state to change after creation.

A Java record, finalized in Java 16 via JEP 395, is a kind of class intended for carrying data. The compiler automatically generates the canonical constructor, accessors for each component, `equals()`, `hashCode()`, and `toString()`. Records fit DTOs whose state is established at instantiation and does not need to be mutated afterward.

Refactoring a DTO class into a record can reduce boilerplate and clarify data contracts. However, this change affects how Java code constructs and reads objects, how libraries serialize data, how objects are compared, and compatibility with existing consumers.

This practice uses a customer DTO to walk through the workflow:

1. Audit the DTO class and all call sites.
2. Document the current Java and JSON contracts.
3. Design the record components and constructor.
4. Migrate mappers/controllers to record instantiation.
5. Verify immutability and value semantics.
6. Run contract tests to confirm the API preserves its published behavior.
7. Decide the release strategy if changes are breaking.

A record is a kind of class in Java, not an annotation or an external library.

## 2. Auditing the Current DTO Before Refactoring

Suppose the application has a mutable DTO:

~~~java
import java.util.List;

public class CustomerDto {
    private String id;
    private String displayName;
    private String email;
    private List<String> roles;

    public CustomerDto() {
    }

    public String getId() {
        return id;
    }

    public void setId(String id) {
        this.id = id;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }

    public List<String> getRoles() {
        return roles;
    }

    public void setRoles(List<String> roles) {
        this.roles = roles;
    }
}
~~~

A place creating the DTO might look like:

~~~java
CustomerDto dto = new CustomerDto();
dto.setId(customer.id());
dto.setDisplayName(customer.displayName());
dto.setEmail(customer.email());
dto.setRoles(customer.roles());
~~~

This style has several characteristics to note:

- The object is constructed before all data is available.
- Consumers can call setters in any order.
- The object can exist in a partially populated state between setter calls.
- `roles` may point to a list that another caller continues to mutate.
- If the class does not override `equals()` and `hashCode()`, two DTOs holding the same data are not considered equal by value.
- Constructors cannot guarantee that every instance satisfies data invariants.

Before making changes, locate every call to constructors, getters, setters, reflection, serializers, mappers, and tests. A DTO that appears to be used only in a controller might still be instantiated or read by a framework via JavaBeans conventions.

### Audit Table

| Area | Questions to Answer |
| --- | --- |
| Constructor | Do consumers rely on the no-arg constructor? |
| Getter | Do consumers call `getId()` or other accessors? |
| Setter | Does any code update the DTO after creation? |
| Reflection | Does any framework look up properties via JavaBeans conventions? |
| JSON | What are the current field names, data types, nullability, and formats? |
| Equality | Is the DTO used as a key in a Map/Set or compared in tests? |
| Collection | Who owns the lists/maps inside the DTO? |
| Validation | Where are data rules currently enforced? |

Do not start refactoring before answering these questions. They determine whether a record fits the DTO's current role.

## 3. Documenting the Current API Contract

Suppose the endpoint currently returns:

~~~json
{
  "id": "C-100",
  "displayName": "An Nguyen",
  "email": "an@example.test",
  "roles": ["USER", "REPORT_VIEWER"]
}
~~~

This is the contract clients may depend on. When refactoring, preserve published characteristics unless there is an explicit decision to change the API.

Document at minimum:

- JSON field names and data types.
- Which fields are required and which may be null.
- Which fields may be omitted from the response.
- Formatting rules for dates/times, numbers, enums, and identifiers.
- Nested structures and boundary values clients must handle.
- Behavior when input data is invalid.
- HTTP status codes, content types, and relevant headers.
- Java methods called directly by external consumers if the DTO is part of a library's public API.

JSON objects have no concept of Java constructors. Replacing a class with a record does not automatically guarantee the JSON contract stays intact. The outcome depends on the serializer, naming strategy configuration, annotations, and framework version in use.

### Creating a Contract Fixture

Save a representative sample JSON of the current response in test resources, for example `customer-response.json`. The fixture should include realistic data such as empty lists, optional fields, Unicode text, and boundary values.

Do not test only a simple object with plain ASCII strings. Edge cases often expose differences between classes and records.

## 4. Designing Record Components

A record declares its data through a component list:

~~~java
import java.util.List;

public record CustomerDto(
    String id,
    String displayName,
    String email,
    List<String> roles
) {
}
~~~

The compiler provides:

| Member | Generated Result |
| --- | --- |
| `CustomerDto(String, String, String, List<String>)` | Canonical constructor. |
| `id()` | Accessor for component `id`. |
| `displayName()` | Accessor for component `displayName`. |
| `email()` | Accessor for component `email`. |
| `roles()` | Accessor for component `roles`. |
| `equals()` | Component-based equality comparison. |
| `hashCode()` | Hash code computed from components. |
| `toString()` | Representation of the record and its components. |

The components form the record's state description. Corresponding fields are `private final`, and the record class is `final`. A record cannot declare additional independent instance fields beyond its components, though it can declare static fields, static methods, overloaded constructors, and instance methods.

A record can implement interfaces, but cannot extend an arbitrary class. Every record extends `java.lang.Record`.

Accessors are named after components, such as `id()`, rather than generating JavaBean getters like `getId()`. This is an important difference when replacing an existing DTO class.

## 5. Adding Validation to the Canonical Constructor

If the previous DTO class permitted incomplete states, the record should clearly specify which contract rules must be enforced at instantiation.

You can use a compact canonical constructor:

~~~java
import java.util.List;
import java.util.Objects;

public record CustomerDto(
    String id,
    String displayName,
    String email,
    List<String> roles
) {
    public CustomerDto {
        id = Objects.requireNonNull(id, "id").strip();
        displayName = Objects.requireNonNull(
            displayName, "displayName"
        ).strip();
        email = Objects.requireNonNull(email, "email").strip();
        roles = List.copyOf(
            Objects.requireNonNull(roles, "roles")
        );

        if (id.isBlank()) {
            throw new IllegalArgumentException("id must not be blank");
        }

        if (displayName.isBlank()) {
            throw new IllegalArgumentException(
                "displayName must not be blank"
            );
        }

        if (email.isBlank()) {
            throw new IllegalArgumentException("email must not be blank");
        }
    }
}
~~~

In a compact constructor, component parameters can be validated or normalized. After the constructor body finishes, the compiler assigns the final parameter values to the component fields.

For example, `strip()` normalizes leading and trailing whitespace. `List.copyOf()` creates an unmodifiable list and rejects null lists or null elements.

### Choosing Validation Based on the Contract

Do not automatically make every field required just because the record has a constructor. Base it on the API contract:

- If `email` may be null under the old contract, do not add `requireNonNull()` for that field.
- If `roles` may be absent, decide explicitly whether to convert it to an empty list or keep null.
- If an identifier has format rules, validate the published rules.
- If data normalization is needed, ensure normalization does not alter the meaning for clients.

Validation in the constructor protects every path that instantiates the record. Validation at the controller or request boundary is still needed to translate input errors into proper responses instead of letting internal exceptions become unhandled server errors.

## 6. Understanding Record Immutability Correctly

Records have `final` component fields, but that does not mean the entire object graph is automatically immutable.

Example:

~~~java
public record CustomerDto(String id, List<String> roles) {
}
~~~

The `roles` field is final, but the list it points to can be mutable. If the caller keeps a reference to the same list and mutates it after creating the DTO, the data observed through the record changes as well.

Use defensive copying:

~~~java
import java.util.List;
import java.util.Objects;

public record CustomerDto(String id, List<String> roles) {
    public CustomerDto {
        id = Objects.requireNonNull(id, "id");
        roles = List.copyOf(
            Objects.requireNonNull(roles, "roles")
        );
    }
}
~~~

`List.copyOf()` creates an unmodifiable list. It does not perform a deep copy of each element. If elements are mutable objects, the inner objects can still change.

For nested collections or mutable objects, explicitly decide ownership:

- Use immutable value objects for elements.
- Create defensive copies at each layer that needs protection.
- Do not place entities or mutable objects into a DTO if clients do not need mutation rights.
- Do not return mutable arrays without copying both on input and in the accessor.

### Testing Defensive Copies

~~~java
List<String> sourceRoles = new ArrayList<>(List.of("USER"));

CustomerDto dto = new CustomerDto("C-100", sourceRoles);
sourceRoles.add("ADMIN");

System.out.println(dto.roles()); // [USER]
~~~

Callers cannot add elements directly either:

~~~java
dto.roles().add("ADMIN"); // UnsupportedOperationException
~~~

This immutability makes DTOs safer to share across layers, reduces unexpected data mutations, and clarifies collection ownership.

## 7. Migrating Mappers and Consumers to the Record

Once the record exists, replace object construction with the canonical constructor:

~~~java
public final class CustomerMapper {
    private CustomerMapper() {
    }

    public static CustomerDto toDto(Customer customer) {
        return new CustomerDto(
            customer.id(),
            customer.displayName(),
            customer.email(),
            customer.roles()
        );
    }
}
~~~

Consumers read components through accessors:

~~~java
CustomerDto dto = CustomerMapper.toDto(customer);

String id = dto.id();
String name = dto.displayName();
List<String> roles = dto.roles();
~~~

If legacy code calls `getId()`, there are two options:

1. Update consumers to `id()` if this is an internal change and all consumers can be rebuilt.
2. Keep a `getId()` method as an additional method on the record if partial source/binary API compatibility needs to be maintained.

Example:

~~~java
public record CustomerDto(String id, String displayName) {
    public String getId() {
        return id;
    }

    public String getDisplayName() {
        return displayName;
    }
}
~~~

Records allow declaring additional instance methods. However, compatibility getters do not restore setters, no-arg constructors, or DTO mutability. If a serializer introspects both record accessors and JavaBean getters, verify it still produces a single JSON property as required by the contract.

Do not keep getters out of habit once all consumers have migrated to record accessors. Only maintain compatibility methods when consumers genuinely require them.

## 8. Reviewing Java API Changes

Converting a class to a record can affect Java consumers in several ways:

| Old Contract | After Converting to Record | Action Needed |
| --- | --- | --- |
| `new CustomerDto()` | No auto-generated no-arg constructor. | Switch to canonical constructor or factory. |
| `setId(...)` | Records have no component setters. | Create a new record with updated data. |
| `getId()` | Record generates `id()`. | Update callers or intentionally retain getter methods. |
| Extending the DTO class | Records are final and only extend `java.lang.Record`. | Use interfaces or composition if polymorphism is needed. |
| Default identity equality | Records have value-based `equals()`/`hashCode()`. | Review comparison logic and collections. |
| JavaBeans reflection | Frameworks may look for legacy getter/setter conventions. | Verify framework support for records. |

### Replacing Setters with New Record Creation

With a mutable class, code might write:

~~~java
dto.setDisplayName("An Nguyen");
~~~

With a record, construct a new instance:

~~~java
CustomerDto updated = new CustomerDto(
    dto.id(),
    "An Nguyen",
    dto.email(),
    dto.roles()
);
~~~

A helper method can be added if this operation is common:

~~~java
public CustomerDto withDisplayName(String newDisplayName) {
    return new CustomerDto(id, newDisplayName, email, roles);
}
~~~

A `withDisplayName()` method is not auto-generated by records. It is an application-defined method and must construct a new record.

### Checking equals and hashCode

Records use value semantics: two records of the same type with equal components are considered equal.

~~~java
CustomerDto first = new CustomerDto(
    "C-100", "An Nguyen", "an@example.test", List.of("USER")
);

CustomerDto second = new CustomerDto(
    "C-100", "An Nguyen", "an@example.test", List.of("USER")
);

System.out.println(first.equals(second)); // true
~~~

If the old DTO class used identity equality, this behavior changes. Check places using the DTO in `HashMap`, `HashSet`, caches, or tests. Two objects previously treated as distinct may now become the same key by value.

`toString()` also changes to the record representation format. Do not rely on `toString()` as a stable log/API format, and avoid placing secrets or sensitive data in components because record-generated `toString()` may expose component values.

## 9. Verifying JSON Contracts and Serializers

A serializer must know how to read record components and invoke the canonical constructor during deserialization. This capability depends on the library, version, and actual configuration.

Jackson added record support starting in the 2.12 line. For current applications, use a actively maintained Jackson version and test with the exact mapper configuration running in production; do not cite the fact that an older version once supported records as a reason to keep an end-of-life dependency.

Before migrating a DTO:

1. Check the serializer version used by the application.
2. Confirm that version supports records on the target JDK.
3. Review the active naming strategy and annotations.
4. Test both serialization and deserialization.
5. Run tests using the exact production mapper configuration.

Do not assume every Java framework supports records the same way just because the compiler supports records.

### Preserving JSON Names When Component Names Differ from the Wire Contract

Suppose the legacy API uses the field `customer_id`, while Java code prefers the component `id`. With Jackson, you can declare the mapping on the record component:

~~~java
import com.fasterxml.jackson.annotation.JsonProperty;
import java.util.List;

public record CustomerDto(
    @JsonProperty("customer_id") String id,
    String displayName,
    String email,
    List<String> roles
) {
}
~~~

This is a Jackson-specific example. For other libraries, use their respective annotations or configurations. Do not add annotations from a serializer the application does not use.

### Round-Trip Testing

Example test with a Jackson `ObjectMapper` configured like the application:

~~~java
@Test
void jsonContractRemainsStable() throws Exception {
    CustomerDto dto = new CustomerDto(
        "C-100",
        "An Nguyen",
        "an@example.test",
        List.of("USER", "REPORT_VIEWER")
    );

    String serialized = objectMapper.writeValueAsString(dto);
    JsonNode json = objectMapper.readTree(serialized);

    assertEquals("C-100", json.get("id").asText());
    assertEquals("An Nguyen", json.get("displayName").asText());
    assertEquals("an@example.test", json.get("email").asText());
    assertEquals(2, json.get("roles").size());

    CustomerDto restored =
        objectMapper.readValue(serialized, CustomerDto.class);

    assertEquals(dto, restored);
}
~~~

Round-trip tests are useful but not sufficient. If clients rely on exact field names, JSON types, nullability, or omitted fields, assert those properties directly.

Do not only assert that the deserialized object equals the original object. A serializer might serialize and deserialize the same drift, causing round-trip tests to pass even though the wire contract changed.

## 10. Checking Nulls, Missing Fields, and Default Values

Mutable classes can often be instantiated with no arguments and have only a subset of fields set. Records typically require passing values for all components to the canonical constructor.

This makes data state explicit, but it can change how JSON with missing fields is deserialized.

For example, the API might receive:

~~~json
{
  "id": "C-100",
  "displayName": "An Nguyen"
}
~~~

While `email` and `roles` are missing. Determine what the current contract specifies:

- Missing fields are treated as null.
- Missing fields are replaced with default values.
- Missing fields are validation errors.
- A null field is distinct from an omitted field.

Do not automatically replace null with an empty list or empty string if clients distinguish between those two states.

If a component is a primitive such as `int` or `boolean`, the primitive's default value can lose the distinction between null and zero/false. If the contract requires an unspecified state, consider wrapper types or an appropriate representation.

For optional fields, you can use nullable components or a type that explicitly models absence. What matters is preserving the published semantics.

## 11. Checking Annotations and Validation Frameworks

Validation frameworks may inspect annotations placed on fields, getters, constructor parameters, or record components. A record component can propagate annotations to corresponding members depending on each annotation's `@Target` and Java's annotation propagation rules.

Example with Bean Validation:

~~~java
public record CreateCustomerRequest(
    @NotBlank String displayName,
    @Email String email
) {
}
~~~

This is an illustrative example. To work properly, the application must use a validation provider/framework version that supports record components and configure validation at the request boundary.

Verify:

- Annotations are placed where the framework actually inspects them.
- Constructor validation and Bean Validation do not conflict.
- Validation errors are translated into responses matching the existing contract.
- Optional fields are not unintentionally marked required.
- Nested objects and collections are validated according to proper cascade rules.

Do not treat annotations on record components as a guarantee that an older framework will recognize them automatically. Verify with integration tests using the exact dependency versions.

## 12. Determining Whether a Record Fits This DTO

Records are a good fit when:

- The DTO primarily carries data.
- Values are known at object creation time.
- Setters or lifecycle mutation are not needed.
- Value equality matches the data's semantics.
- Serializers, mappers, and validation frameworks support records.
- The API can accept the new constructor/accessors or an adapter layer preserves compatibility.

Keep a regular class when:

- Consumers require setters or mutable lifecycle state.
- A framework requires a no-arg constructor and JavaBean property mutation and does not yet support records.
- The DTO needs to extend a specific class.
- Equality must be identity-based or follow complex custom rules.
- The public API must maintain compatibility with legacy constructors and setters.
- Data has a multi-step initialization flow that a record constructor cannot express clearly.

Records are a strong choice for immutable DTOs, request/response models, and projections when frameworks support them. Do not convert every class named `Dto` into a record without evaluating its semantics.

In particular, DTOs used at API boundaries differ from entities managed by an ORM. Do not default to using records as JPA entities; follow the lifecycle, constructor, proxy, and mutability requirements of the persistence framework.

## 13. Checking Source Compatibility and Binary Compatibility

If a DTO is used only within a single application built together, updating all call sites and rebuilding usually catches most source compatibility issues.

If the DTO lives in a library or module consumed by independently compiled clients, evaluate the public API more carefully.

Potential compatibility-breaking changes:

- No-arg constructor is removed.
- Setters disappear.
- Getters change names to record accessors.
- The class becomes final.
- The superclass changes to `java.lang.Record`.
- Consumers rely on JavaBeans introspection.
- Reflection or serialization depends on the class shape.
- `equals()` and `hashCode()` switch from identity to value semantics.

Keeping getters can preserve some method signatures, but does not restore the entire contract of the old class. Do not claim binary compatibility solely because consumer code can still call one getter.

For public libraries, consider:

1. Creating a new record DTO with a clear name or package/version.
2. Keeping the old DTO class during a transition period.
3. Writing mappers between the old DTO and the new record.
4. Marking the old API deprecated per release policy if appropriate.
5. Removing the old DTO only in a major release with migration notices.

## 14. Integrated Practice from Mapper to Endpoint

Suppose the domain model provides data:

~~~java
import java.util.List;

public interface Customer {
    String id();
    String displayName();
    String email();
    List<String> roles();
}
~~~

Create the record DTO:

~~~java
import java.util.List;
import java.util.Objects;

public record CustomerDto(
    String id,
    String displayName,
    String email,
    List<String> roles
) {
    public CustomerDto {
        id = Objects.requireNonNull(id, "id").strip();
        displayName = Objects.requireNonNull(
            displayName, "displayName"
        ).strip();
        email = Objects.requireNonNull(email, "email").strip();
        roles = List.copyOf(
            Objects.requireNonNull(roles, "roles")
        );

        if (id.isBlank() || displayName.isBlank() || email.isBlank()) {
            throw new IllegalArgumentException(
                "Customer fields must not be blank"
            );
        }
    }
}
~~~

Mapper:

~~~java
public final class CustomerMapper {
    private CustomerMapper() {
    }

    public static CustomerDto toDto(Customer customer) {
        return new CustomerDto(
            customer.id(),
            customer.displayName(),
            customer.email(),
            customer.roles()
        );
    }
}
~~~

Service:

~~~java
public final class CustomerService {
    private final CustomerRepository repository;

    public CustomerService(CustomerRepository repository) {
        this.repository = repository;
    }

    public CustomerDto findCustomer(String id) {
        Customer customer = repository.findById(id);
        return CustomerMapper.toDto(customer);
    }
}
~~~

Controller or HTTP adapter returning the DTO:

~~~java
public CustomerDto getCustomer(String id) {
    return customerService.findCustomer(id);
}
~~~

The controller snippet above is framework-agnostic for illustration. With a real HTTP framework, verify that the framework's serializer supports records and preserves the JSON contract.

### Testing Mapping

~~~java
@Test
void mapperCopiesDomainDataIntoRecord() {
    Customer customer = customerFixture();

    CustomerDto dto = CustomerMapper.toDto(customer);

    assertEquals(customer.id(), dto.id());
    assertEquals(customer.displayName(), dto.displayName());
    assertEquals(customer.email(), dto.email());
    assertEquals(customer.roles(), dto.roles());
}
~~~

Mapping tests help catch swapped components, omitted fields, or incorrect data normalization.

## 15. Required Test Suite After Refactoring

A complete DTO refactor should have multiple test layers:

| Test Type | What to Verify |
| --- | --- |
| Constructor test | Nullability, validation, normalization, and boundary rules. |
| Immutability test | Collections cannot be mutated via external references or accessors. |
| Value semantics test | `equals()` and `hashCode()` match the new contract. |
| Mapper test | Domain data maps accurately to record components. |
| JSON serialization test | Field names, types, nulls, and formats remain unchanged. |
| JSON deserialization test | Serializer invokes the constructor and produces valid objects. |
| HTTP contract test | Status, headers, content type, schema, and response body do not unexpectedly change. |
| Consumer test | Internal clients or libraries using the DTO still compile and pass. |

### Immutability Test

~~~java
@Test
void rolesAreDefensivelyCopied() {
    List<String> source = new ArrayList<>(List.of("USER"));

    CustomerDto dto = new CustomerDto(
        "C-100", "An Nguyen", "an@example.test", source
    );

    source.add("ADMIN");

    assertEquals(List.of("USER"), dto.roles());
    assertThrows(
        UnsupportedOperationException.class,
        () -> dto.roles().add("ADMIN")
    );
}
~~~

### Value Semantics Test

~~~java
@Test
void recordsUseComponentValueEquality() {
    CustomerDto first = new CustomerDto(
        "C-100", "An Nguyen", "an@example.test", List.of("USER")
    );
    CustomerDto second = new CustomerDto(
        "C-100", "An Nguyen", "an@example.test", List.of("USER")
    );

    assertEquals(first, second);
    assertEquals(first.hashCode(), second.hashCode());
}
~~~

If the new semantics conflict with existing consumers, that is a signal to keep a regular class or redesign rather than forcing a record into an unsuitable role.

## 16. Safe Refactoring Workflow

You can break DTO conversion into small, easily reviewable steps:

1. **Find usages:** locate constructors, getters, setters, reflection, serializers, mappers, and tests.
2. **Capture the current contract:** save JSON fixtures and inspect the public Java API.
3. **Choose components:** define names, order, types, nullability, and semantics for each component.
4. **Design the constructor:** add validation and defensive copies matching the contract.
5. **Update mappers:** replace piecemeal construction with the canonical constructor.
6. **Update internal consumers:** switch getters to accessors and eliminate setter usage.
7. **Verify frameworks:** confirm serializer, validation, mapper, and dependency injection support for records.
8. **Write regression/contract tests:** compare JSON and endpoint behavior before/after.
9. **Build all consumers:** surface source and binary compatibility issues across the product scope.
10. **Evaluate release impact:** if the DTO is public API, choose versioning or an adapter when breaking changes occur.
11. **Monitor post-release:** watch serialization logs, validation errors, and client integration failures.

Do not delete the old DTO class until all consumers have been migrated or a compatible adapter is in place.

## 17. Common Pitfalls and Fixes

1. **Converting a class to a record just by deleting getters/setters:** check constructors, accessors, reflection, and serializers.
2. **Keeping mutable lists inside a record:** apply appropriate defensive copies such as `List.copyOf()`.
3. **Assuming records are deeply immutable:** components can reference mutable objects; inspect the full object graph.
4. **Turning null into an empty collection:** only do so if the API contract specifies it.
5. **Forgetting JavaBeans getters:** a record accessor is `id()`, not automatically `getId()`.
6. **Assuming every serializer supports records:** verify the actual version and framework configuration.
7. **Testing only JSON round-trips:** independently assert field names, data types, nullability, and schema.
8. **Overlooking value equality:** check caches, Maps, Sets, and DTO comparison logic.
9. **Using records for objects needing setters/lifecycle mutation:** keep a class if semantics require mutable state.
10. **Assuming keeping getters is enough for compatibility:** constructors, setters, superclass, finality, and reflection contracts can still change.
11. **Putting secrets in record components:** auto-generated `toString()` may print component values; avoid storing secrets or control logging.
12. **Not rebuilding consumers:** compile and test all modules using the DTO within controllable scope.
13. **Renaming components while forgetting JSON mapping:** preserve wire names via configuration/annotations and contract tests.
14. **Changing a public DTO without versioning:** use adapters or release breaking changes per API policy.

## 18. Practice Exercises

1. Create a DTO class with a no-arg constructor, getters, and setters for `id`, `name`, and `email`.
2. Document the constructor, getters, setters, and JSON contract currently used by consumers.
3. Convert the DTO into a `CustomerDto` record with a canonical constructor.
4. Add validation for identifier and display name following agreed rules.
5. Use `List.copyOf()` to protect the collection component.
6. Migrate the mapper from setter-based construction to the canonical constructor.
7. Update consumers from `getId()` to `id()`.
8. Add compatibility getters and check whether the serializer produces duplicate JSON fields.
9. Write tests for null, blank strings, null list, and list containing null.
10. Write a test proving that modifying the source list does not mutate the record.
11. Write JSON contract tests for field names, types, nullability, and round-trip behavior.
12. Test `equals()`/`hashCode()` in `HashSet` and `HashMap`.
13. Try using the record with the project's existing serializer and record the supported version.
14. Assess whether the DTO is public API; if so, design an adapter or new version.
15. Write a refactoring report listing changed Java APIs, preserved JSON contracts, and executed tests.

## Key Takeaways

Records fit DTOs that carry data whose state is established at instantiation. Java automatically generates the canonical constructor, component-named accessors, `equals()`, `hashCode()`, and `toString()`. When refactoring, inspect both the Java API and the wire contract: no-arg constructors, setters, JavaBeans getters, JSON names, nullability, serializer support, and equality semantics can all change. Component fields are final, but the object graph is not automatically immutable; use defensive copies for mutable collections and clarify ownership. Test constructors, mappers, JSON serialization/deserialization, HTTP contracts, and consumers before releasing. For public APIs with breaking changes, consider adapters or new versions instead of silently replacing a class with a record.

**Official References:**

- [JEP 395 – Records](https://openjdk.org/jeps/395)
- [Java Language Specification – Record Classes](https://docs.oracle.com/javase/specs/jls/se16/html/jls-8.html#jls-8.10)
- [Java API – java.lang.Record](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/lang/Record.html)
- [Java API – List.copyOf](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection))
- [Jackson – Java 16 Record Support](https://github.com/FasterXML/jackson-databind/issues/2709)
