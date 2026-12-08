# Composing Multiple Value Objects and Controlling Mutable References

A business concept is often formed from several smaller values. A shipping destination may consist of a recipient, phone number, address lines, and a delivery time window. Money consists of a numeric amount and a currency unit. A time period consists of a start timestamp and an end timestamp. If the model represents all of these as disconnected strings and numbers, rules across the parts become scattered and data can fall into invalid states.

In Domain-Driven Design (DDD), **Value Objects** can be composed to form a larger value object. Composition allows the model to express a complete business concept using meaningful building blocks. However, combining objects together is not enough to guarantee immutability. If an inner component can still be mutated via an external reference, the composite value object can silently change its value after creation.

This article covers how to compose multiple value objects, control mutable references, avoid aliasing bugs, and protect immutability from the outside in. Examples use Java to illustrate constructors, records, collections, arrays, dates/times, equality, aggregates, and testing.

## 1. Composing Multiple Value Objects to Express a Concept

### 1.1. From Disconnected Values to a Meaningful Concept

Suppose an order has shipping details. An initial representation might consist of many fields:

```java
class Order {
    String recipientName;
    String phoneNumber;
    String addressLine1;
    String addressLine2;
    String ward;
    String city;
    String countryCode;
    Instant deliveryFrom;
    Instant deliveryUntil;
}
```

This forces `Order` to know the meaning and rules of every field. Validation of phone numbers, addresses, countries, and time windows can get duplicated in multiple places. Individual fields could also be updated independently, producing inconsistent states.

We can group values into small value objects:

- `Recipient`: recipient and contact details.
- `PostalAddress`: mailing address.
- `DeliveryWindow`: delivery time window.

Then compose them into `DeliveryDestination`:

```text
DeliveryDestination
  ├── Recipient
  │     ├── FullName
  │     └── PhoneNumber
  ├── PostalAddress
  │     ├── AddressLine
  │     ├── Ward
  │     ├── City
  │     └── CountryCode
  └── DeliveryWindow
        ├── StartsAt
        └── EndsAt
```

`DeliveryDestination` represents a complete concept that the business can treat as a single unit. `Order` can replace the entire delivery destination through a behavior like `changeDeliveryDestination(destination)` instead of letting callers mutate individual fields.

### 1.2. Composition Is Not Inheritance

Composing value objects (composition) expresses a "contains" or "is composed of" relationship. `DeliveryDestination` contains `Recipient`, `PostalAddress`, and `DeliveryWindow`. Each component retains its own name, rules, and meaning.

There is no need to build an inheritance hierarchy just to reuse attributes. For example, `ShippingAddress` and `BillingAddress` may both contain a `PostalAddress`, yet the two concepts still have distinct usage rules. They can be two separate value objects that both use the address component.

Composition works well when:

- A concept has clearly meaningful sub-parts.
- Sub-parts can be validated and tested independently.
- The composite concept needs to enforce additional cross-part rules.
- Sub-parts do not require independent identity and lifecycle like entities.

### 1.3. A Composite Value Object Is Still a Value Object

When a value object contains other value objects, it does not automatically become an entity or aggregate. It is still identified by the entirety of its constituent values, without a separate identity.

For example, two `DeliveryDestination` instances with the same recipient, address, and time window are considered equal according to the model's equality rules. If an address line changes, we create a new `DeliveryDestination` value. There is no need to mutate the old object in place.

A composite value object typically:

- Has no separate ID just to distinguish instances.
- Has no separate repository to persist and retrieve independently.
- Does not manage a long-lived lifecycle like an entity.
- Can be shared among multiple objects if the entire object graph is immutable.
- Is replaced with a new value when data changes.

If a component needs to be tracked independently, has its own mutable state, separate access permissions, or a lifecycle independent of the enclosing object, evaluate whether it is actually an entity.

## 2. Why Are Mutable References Dangerous?

### 2.1. Mutable References and Aliasing

One object can be referenced by multiple variables. If one variable mutates the object, every other holder sees that change too. This phenomenon is commonly called **aliasing** (multiple aliases pointing to the same object).

```java
List<String> source = new ArrayList<>();
source.add("12 Nguyễn Huệ");

List<String> addressLines = source;
source.add("Tầng 3");

System.out.println(addressLines);
// [12 Nguyễn Huệ, Tầng 3]
```

If a value object keeps a direct reference to `source`, the caller can still alter the contents inside the value object without invoking any of its methods. This breaks immutability and makes business rules hard to enforce.

### 2.2. A Reference Can Let a Value Object Mutate from Outside

The following example looks reasonable yet is unsafe:

```java
public final class Address {
    private final List<String> lines;

    public Address(List<String> lines) {
        this.lines = lines;
    }

    public List<String> lines() {
        return lines;
    }
}
```

There are two flaws:

1. The constructor retains the exact reference passed in by the caller. The caller can modify the original list after creating `Address`.
2. The accessor returns the internal list directly. The caller can call `add`, `remove`, or `clear` to mutate `Address`.

The `final` keyword only prevents the `lines` variable from being reassigned to a different list. It does not make the `List` object pointed to by that variable immutable.

### 2.3. Shallow Immutability vs. Deep Immutability

**Shallow immutability** means outer references cannot be reassigned, yet the referenced objects themselves can still change.

**Deep immutability** means the entire object graph observable through the value object cannot be modified after creation. Child objects, collections, and elements within collections must also be immutable or protected.

Example:

```text
ImmutableAddress
  └── final List<MutableContact>
        ├── MutableContact
        └── MutableContact
```

The list may forbid adding or removing elements, yet each `MutableContact` can still be mutated. In that case, the composite object is not deeply immutable.

To protect a value object, control both directions: data entering the constructor and data leaving via accessors. Also inspect the mutability of every inner element.

## 3. Principles for Protecting References

### 3.1. Never Retain External Mutable References Directly

When receiving a mutable collection, make a safe copy or convert it into an immutable collection:

```java
public final class Address {
    private final List<String> lines;

    public Address(List<String> lines) {
        this.lines = List.copyOf(lines);
    }

    public List<String> lines() {
        return lines;
    }
}
```

`List.copyOf` creates a list that cannot be modified via the collection API and ensures subsequent changes to the source collection do not affect the resulting list. It also rejects `null` elements, which may align with a model requiring every address line to be valid.

For `Set` and `Map`, you can use `Set.copyOf` and `Map.copyOf`. If order preservation or a specific collection type is needed, copy first and then wrap with an appropriate read-only API.

### 3.2. Distinguish a Copy from a Read-Only View

`Collections.unmodifiableList(source)` only creates a view that prevents the caller from mutating through that view. If the caller still holds `source` and mutates it, the view reflects those changes.

```java
List<String> source = new ArrayList<>(List.of("A"));
List<String> view = Collections.unmodifiableList(source);

source.add("B");
System.out.println(view); // [A, B]
```

If you want an independent snapshot, copy first:

```java
List<String> snapshot = Collections.unmodifiableList(
    new ArrayList<>(source)
);
```

With immutable elements, `List.copyOf(source)` is usually more concise. What matters is understanding the difference between "the caller cannot mutate through this reference" and "the value cannot be changed by any other mutable reference".

### 3.3. Control Returned Data

If an accessor returns an internal mutable collection, callers can break immutability. There are two options:

- Return an immutable collection already safely created in the constructor.
- Return a defensive copy if the API needs to provide a modifiable copy without affecting the original object.

For value objects, returning an immutable collection is usually preferred because callers have no reason to mutate internal values directly. When a change is needed, callers construct a new value object.

### 3.4. Elements Inside Collections Must Also Be Safe

`List.copyOf` only protects the list structure. It does not automatically turn mutable elements into immutable ones.

```java
List<StringBuilder> builders = new ArrayList<>();
StringBuilder line = new StringBuilder("12 Nguyễn Huệ");
builders.add(line);

List<StringBuilder> copy = List.copyOf(builders);
line.append(", Quận 1");

System.out.println(copy.get(0));
// 12 Nguyễn Huệ, Quận 1
```

The list cannot have elements added or removed, yet the element itself still mutates. This can be solved by:

- Preferring immutable elements like `String`, `BigDecimal`, `LocalDate`, enums, or immutable value objects.
- Converting mutable elements into immutable types upon receiving data.
- Performing a deep copy if retaining a mutable element structure is unavoidable.
- Never returning references to internal mutable objects.

## 4. Building Composite Value Objects in Java

### 4.1. Defining Component Value Objects

The following example models a delivery destination using small components. Records are used because they provide value-based equality and concise syntax; immutability still must be ensured for inner components.

```java
public record Recipient(String fullName, String phoneNumber) {
    public Recipient {
        if (fullName == null || fullName.isBlank()) {
            throw new IllegalArgumentException("Recipient name is required");
        }
        if (phoneNumber == null || phoneNumber.isBlank()) {
            throw new IllegalArgumentException("Phone number is required");
        }
    }
}
```

`String` is immutable, so there is no risk of callers mutating string contents after passing them in. If a dedicated `PhoneNumber` class is used, that class must also validate and be immutable.

### 4.2. A Value Object Containing a Collection

```java
public record PostalAddress(
    List<String> lines,
    String ward,
    String city,
    String countryCode
) {
    public PostalAddress {
        if (lines == null || lines.isEmpty()) {
            throw new IllegalArgumentException("Address lines are required");
        }

        lines = lines.stream()
            .map(line -> {
                if (line == null || line.isBlank()) {
                    throw new IllegalArgumentException("Address line is invalid");
                }
                return line.trim();
            })
            .toList();

        if (ward == null || ward.isBlank()) {
            throw new IllegalArgumentException("Ward is required");
        }
        if (city == null || city.isBlank()) {
            throw new IllegalArgumentException("City is required");
        }
        if (countryCode == null || countryCode.isBlank()) {
            throw new IllegalArgumentException("Country code is required");
        }
    }
}
```

`Stream.toList()` returns a list that cannot be modified via the collection API. Its elements are `String`s, which are immutable, so this list is safe to share. If older Java versions must be supported, `List.copyOf` can be used after normalizing the data.

### 4.3. A Value Object Representing a Time Window

```java
public record DeliveryWindow(Instant startsAt, Instant endsAt) {
    public DeliveryWindow {
        Objects.requireNonNull(startsAt, "startsAt is required");
        Objects.requireNonNull(endsAt, "endsAt is required");

        if (!startsAt.isBefore(endsAt)) {
            throw new IllegalArgumentException(
                "Delivery window must have a positive duration"
            );
        }
    }

    public boolean contains(Instant time) {
        return !time.isBefore(startsAt) && time.isBefore(endsAt);
    }
}
```

`Instant`, `LocalDate`, `LocalTime`, and `ZonedDateTime` in `java.time` are designed to be immutable. They are generally safer than legacy mutable date/time types such as `java.util.Date` and `Calendar` when held inside value objects.

### 4.4. Composing Components and Validating Composite Rules

```java
public record DeliveryDestination(
    Recipient recipient,
    PostalAddress address,
    DeliveryWindow window,
    String instructions
) {
    public DeliveryDestination {
        Objects.requireNonNull(recipient, "recipient is required");
        Objects.requireNonNull(address, "address is required");
        Objects.requireNonNull(window, "window is required");

        if (instructions != null && instructions.length() > 500) {
            throw new IllegalArgumentException("Instructions are too long");
        }
        if (instructions != null) {
            instructions = instructions.trim();
        }
    }
}
```

The composite value object verifies the presence of its components and rules pertaining to the delivery destination as a whole. Component-specific rules such as phone format belong to `Recipient`, and time range rules belong to `DeliveryWindow`.

Because all components in this example are immutable, `DeliveryDestination` can hold direct references to them. Sharing a `PostalAddress` instance across multiple `DeliveryDestination` instances is safe because nobody can mutate it in place.

### 4.5. Changing Values by Creating a New Instance

When a customer changes their address, do not mutate the `PostalAddress` currently in use. Create a new value and replace the entire `DeliveryDestination`:

```java
PostalAddress newAddress = new PostalAddress(
    List.of("25 Lê Lợi", "Tòa nhà B, căn 1204"),
    "Bến Nghé",
    "Thành phố Hồ Chí Minh",
    "VN"
);

DeliveryDestination newDestination = new DeliveryDestination(
    oldDestination.recipient(),
    newAddress,
    oldDestination.window(),
    oldDestination.instructions()
);

order.changeDeliveryDestination(newDestination);
```

`Order` is the entity or aggregate root owning the behavior to change delivery information. It can validate order status before accepting the change, record a reason, or emit a domain event. Value objects do not track change history themselves and do not need a separate ID.

## 5. Records Do Not Guarantee Deep Immutability

### 5.1. Records Only Make Outer Fields Final

A Java record generates `final` component fields and matching accessors. However, if a component is a `List`, `Map`, array, or mutable object, the record can still be modified indirectly.

```java
public record UnsafeTags(List<String> values) {
}

List<String> source = new ArrayList<>(List.of("fragile"));
UnsafeTags tags = new UnsafeTags(source);

source.add("urgent");
System.out.println(tags.values()); // [fragile, urgent]
```

To protect the record, copy and normalize the component in the compact constructor:

```java
public record Tags(List<String> values) {
    public Tags {
        values = List.copyOf(values);
    }
}
```

Because `String` is immutable and the list is unmodifiable, `Tags` can be shared safely.

### 5.2. Records Containing Mutable Objects

```java
public record Contact(String name, StringBuilder note) {
}
```

The `note` field is `final`, yet `StringBuilder` remains mutable. The caller can modify `note` after creating the record. Convert it to `String`, or use an immutable value object instead.

### 5.3. Records Containing Arrays Need Special Care

Java arrays are mutable and records do not automatically copy arrays. If storing `byte[]` is unavoidable, clone on input and on output:

```java
public final class DocumentFingerprint {
    private final byte[] bytes;

    public DocumentFingerprint(byte[] bytes) {
        this.bytes = Objects.requireNonNull(bytes).clone();
    }

    public byte[] bytes() {
        return bytes.clone();
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof DocumentFingerprint that
            && Arrays.equals(bytes, that.bytes);
    }

    @Override
    public int hashCode() {
        return Arrays.hashCode(bytes);
    }
}
```

Cloning protects data from mutation via external references. You must manually define `equals` and `hashCode` based on array contents, because Java's default array equality checks array identity rather than comparing bytes.

If using a record for an array, you still have to clone in the constructor, override the accessor, and define content-based equality/hashCode. Whenever possible, use immutable types or alternative value representations to avoid this complexity.

## 6. Handling Common Mutable Data Types

| Data Type | Risk | Recommended Protection |
|---|---|---|
| `List`, `Set`, `Map` | Caller adds, removes, or replaces elements | Copy via `List.copyOf`, `Set.copyOf`, `Map.copyOf`; elements must also be immutable |
| Arrays (`byte[]`, `char[]`) | Caller mutates individual elements directly | Clone on input and output; define content-based equality |
| `Date`, `Calendar` | API allows mutating time values | Convert to `Instant`, `LocalDate`, `LocalDateTime`, or appropriate `java.time` types |
| `StringBuilder`, `StringBuffer` | Contents can be appended or deleted | Convert to `String` at the boundary |
| Application-written objects | Has setters or mutable state | Use immutable value objects, snapshots, or deep copies |
| Collections of mutable objects | List structure is immutable yet elements still mutate | Convert elements to immutable types or perform controlled deep copies |

### 6.1. Converting Date to java.time Types

Do not hold `Date` directly inside a value object:

```java
public final class LegacyPeriod {
    private final Date start;

    public LegacyPeriod(Date start) {
        this.start = start;
    }

    public Date start() {
        return start;
    }
}
```

Callers can mutate both the input date and the returned value. Convert immediately at the boundary:

```java
public record EffectiveAt(Instant value) {
    public EffectiveAt {
        Objects.requireNonNull(value);
    }

    public static EffectiveAt fromLegacyDate(Date date) {
        return new EffectiveAt(date.toInstant());
    }
}
```

If interacting with legacy APIs is necessary, create a fresh `Date` each time data is exported:

```java
Date toLegacyDate(EffectiveAt effectiveAt) {
    return Date.from(effectiveAt.value());
}
```

Do not let mutable legacy library types reach deep into the domain model.

### 6.2. Copying Map and Set

For metadata or category codes, use immutable copies:

```java
public record ProductAttributes(Map<String, String> values) {
    public ProductAttributes {
        values = Map.copyOf(values);
    }
}

public record SupportedRegions(Set<String> codes) {
    public SupportedRegions {
        codes = Set.copyOf(codes);
    }
}
```

This example is safe because keys, values, and region codes are `String`s. If a map contains lists, arrays, or mutable objects, the nested values must also be protected.

## 7. Protecting Immutability Throughout the Object Graph

### 7.1. Deep Immutability Is a Property of the Entire Structure

Think of the object graph as a tree or reference graph. A value object is deeply immutable only if no access path lets a caller mutate any data it exposes.

```text
DeliveryDestination
  ├── Recipient (immutable)
  │     ├── String (immutable)
  │     └── String (immutable)
  ├── PostalAddress (immutable)
  │     ├── List (unmodifiable snapshot)
  │     │     └── String (immutable)
  │     ├── String (immutable)
  │     └── String (immutable)
  └── DeliveryWindow (immutable)
        ├── Instant (immutable)
        └── Instant (immutable)
```

If any branch contains a mutable object, address that branch before considering the whole structure immutable.

### 7.2. Deep Copy vs. Designing Immutable Elements

There are two main strategies:

- **Prefer immutable elements:** convert input data into `String`, `BigDecimal`, `Instant`, enums, or immutable value objects. Then use immutable collections. This is usually the easiest to understand and least costly.
- **Deep copy:** clone each child object when source types cannot be changed. Clearly define copy semantics, reference cycles, shared objects, and subtypes.

General-purpose deep copying can be very complex. Do not use serialization/deserialization as a default copy mechanism because it can lose type information, hurt performance, or introduce vulnerabilities with untrusted data. Explicit conversion into the needed immutable model is far better.

### 7.3. Avoid Storing Mutable Entities Inside Value Objects

Value objects should typically contain other value objects or immutable data. If a value object holds a direct reference to a mutable entity, the observable value can change as that entity evolves even though the value object itself did not change.

For example, an `ApprovalSummary` should not hold an entire `Employee` if it only needs to know who approved at decision time. Store `EmployeeId` and the locked-in display name, depending on historical requirements. If querying the employee's current status is needed, that is a separate concern and should cross an appropriate boundary.

When a value object needs to reference an entity, usually use an identity or a clearly defined immutable snapshot instead of holding a direct reference to a mutable object.

### 7.4. Sharing Immutable Instances Is Safe

You do not always need a new copy for every value object. If the object graph is truly immutable, multiple entities or aggregates can reference the same instance without interfering with one another.

For example, `Currency.VND`, `CountryCode.VN`, or an immutable `PostalAddress` can be shared. Sharing saves allocations and does not alter value object semantics—provided there are no hidden mutable references inside.

## 8. Equality and Hash Code of Composite Value Objects

### 8.1. Equality Across All Constituent Values

Two value objects are equal when their meaningful components are equal according to domain rules. With records, Java generates `equals` and `hashCode` based on the components.

```java
PostalAddress first = new PostalAddress(
    List.of("12 Nguyễn Huệ"), "Bến Nghé", "TP.HCM", "VN"
);

PostalAddress second = new PostalAddress(
    List.of("12 Nguyễn Huệ"), "Bến Nghé", "TP.HCM", "VN"
);

assert first.equals(second);
```

The two instances do not have to be the same object in memory. What matters is equivalent value.

### 8.2. Normalizing Before Comparison

Some data needs normalization before constructing the value object. For example, country codes may be normalized to uppercase; strings may be trimmed; phone numbers may be normalized according to domain rules.

Do not arbitrarily normalize values whose formatting carries meaning. For instance, a recipient's name may need to preserve its original casing for display, while a currency code needs a canonical format for comparison.

### 8.3. Mind BigDecimal

`BigDecimal.equals` checks both numeric value and scale. Thus `new BigDecimal("10.0")` is not equal to `new BigDecimal("10.00")` under `equals`, even though `compareTo` returns `0`.

If the domain considers these two amounts the same value, normalize scale according to currency rules when creating `Money`, or define equality accordingly. Do not let monetary comparison rules depend on how the input happened to be formatted.

General example:

```java
public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount);
        Objects.requireNonNull(currency);

        amount = amount.setScale(
            currency.getDefaultFractionDigits(),
            RoundingMode.UNNECESSARY
        );
    }
}
```

This is an illustrative policy. Some businesses require different rounding rules, currencies with non-standard decimal places, or custom persistence rules. Have domain experts confirm scale and rounding mode.

### 8.4. Do Not Use Identity Equality for Value Objects

Do not compare value objects using `==` to test value equality. `==` tests whether two references point to the same object. Use `equals`, or domain-specific comparison methods when special rules apply.

## 9. Replacing Value Objects Inside an Entity or Aggregate

### 9.1. Replace the Whole Value Instead of Partial Mutation

An entity can change state, yet value objects are replaced with new instances. Example:

```java
public final class Order {
    private final OrderId id;
    private DeliveryDestination destination;
    private OrderStatus status;

    public void changeDeliveryDestination(DeliveryDestination newDestination) {
        Objects.requireNonNull(newDestination);
        if (!status.allowsDestinationChange()) {
            throw new IllegalStateException(
                "Destination cannot be changed in the current status"
            );
        }

        DeliveryDestination previous = this.destination;
        this.destination = newDestination;
        // May record DeliveryDestinationChanged if the business requires it.
    }
}
```

`Order` controls when the address may change. `DeliveryDestination` protects the validity of the value. These two responsibilities complement each other.

### 9.2. Aggregate Roots Protect Cross-Component Rules

If changing a value object affects aggregate invariants, the behavior must go through the aggregate root. For example, changing the address after an order is handed off to a carrier may require requesting an address correction from the carrier or being rejected.

Do not let callers retrieve `Order.destination().address()` and mutate an inner attribute. When value objects are immutable and accessors only return immutable objects, callers can only propose a new value for the aggregate to evaluate.

### 9.3. Domain Events Should Carry Immutable Snapshots

If emitting a `DeliveryDestinationChanged` event is required, its payload should contain the values needed at the time of change, or reference an immutable snapshot contract. Never hold a reference to a mutable object and let the payload mutate after the event has been recorded.

Events must reflect what actually happened. If the aggregate only records a change request while awaiting carrier confirmation, the proper event may be `DeliveryDestinationChangeRequested`, not `DeliveryDestinationChanged`.

## 10. Persistence and Serialization of Composite Value Objects

### 10.1. Data Mapping Must Not Break Immutability

When reading data from a database or JSON, reconstitute value objects via validating constructors or factories. Never instantiate an object in an invalid state and let callers patch fields piecemeal.

For example, JSON data can be mapped into `PostalAddress` by a mapper. The constructor validates address lines and normalizes values. If data is invalid, the mapper reports an input data error instead of letting a broken value object enter the domain.

### 10.2. ORMs May Require Adapters

Some ORMs require no-arg constructors, setters, or mutable collections. If that conflicts with immutable design, you can:

- Use a separate persistence model and map it to domain value objects.
- Use constructor mapping or embeddables supported by the ORM.
- Use converters to translate domain value types to storage types.
- Keep mutable collections strictly inside the persistence adapter, then produce an immutable snapshot when entering the domain.

Do not let ORM requirements force domain value objects to expose setters for every field. Nor do you need to split models purely out of dogma; choose just enough separation to protect rules and keep code readable.

### 10.3. Contracts Between Bounded Contexts

Two bounded contexts may both have an "address" concept with different rules. The delivery context may need courier directions and delivery time slots; the invoicing context may need a legal address and tax ID.

Do not build a global `Address` library and force every context to share the same model. Each context can define its own value object and translate via a Published Language or integration contract. Sharing the same word does not guarantee the same business meaning.

## 11. Testing Immutability and Composability

Testing value objects goes beyond checking whether the constructor creates an object. You must verify that data cannot be mutated via external references.

### 11.1. Verifying Constructor Does Not Retain Mutable References

```java
@Test
void addressDoesNotChangeWhenSourceListChanges() {
    List<String> source = new ArrayList<>(List.of("12 Nguyễn Huệ"));
    PostalAddress address = new PostalAddress(
        source, "Bến Nghé", "TP.HCM", "VN"
    );

    source.add("Tầng 3");

    assertEquals(List.of("12 Nguyễn Huệ"), address.lines());
}
```

### 11.2. Verifying Accessors Do Not Allow Mutating Collections

```java
@Test
void addressLinesAreUnmodifiable() {
    PostalAddress address = new PostalAddress(
        List.of("12 Nguyễn Huệ"), "Bến Nghé", "TP.HCM", "VN"
    );

    assertThrows(UnsupportedOperationException.class,
        () -> address.lines().add("Tầng 3"));
}
```

### 11.3. Verifying Nested Elements

If a collection contains mutable elements, write tests that mutate an element after creating the composite object. The expected outcome is that the value object remains unchanged, or the design must be revised to convert elements to immutable types.

### 11.4. Verifying Equality and Hash Code

```java
@Test
void equalAddressesHaveEqualHashCodes() {
    PostalAddress first = new PostalAddress(
        List.of("12 Nguyễn Huệ"), "Bến Nghé", "TP.HCM", "VN"
    );
    PostalAddress second = new PostalAddress(
        List.of("12 Nguyễn Huệ"), "Bến Nghé", "TP.HCM", "VN"
    );

    assertEquals(first, second);
    assertEquals(first.hashCode(), second.hashCode());
}
```

### 11.5. Verifying Composite Rules

Test cases where individual components are valid on their own yet the combination is invalid. For example, a `DeliveryWindow` with a start timestamp after its end timestamp must be rejected upon creation. If `DeliveryDestination` has rules depending on country and delivery method, test those rules where both values are owned.

## 12. Common Mistakes

**Assuming `final` means immutable.** `final` only locks the reference, not the object's state. Inspect the types held inside.

**Assuming records are automatically deeply immutable.** Records have `final` fields, yet components can be lists, maps, arrays, or mutable objects. Make defensive copies and check nested elements.

**Only wrapping collections in an unmodifiable view.** A view does not prevent the original source from mutating. Create an independent snapshot before publishing.

**Copying the collection while ignoring its elements.** The list structure may be immutable while objects inside remain mutable. Prefer immutable elements or intentional deep copies.

**Returning mutable references via accessors.** Callers can mutate internal state. Return immutable values or defensive copies.

**Using `Date` and `Calendar` in the domain model.** These types are mutable. Convert to `java.time` at integration boundaries.

**Over-composing tiny value objects.** Not every string needs its own class. Split only when a concept has distinct semantics, rules, or usage.

**Merging multiple contexts into one global value object.** `Address` for shipping and `Address` for invoicing can differ. Keep models aligned with their bounded context.

**Mutating value objects in place.** Replace with a new instance and let the entity/aggregate decide whether to accept the change.

**Confusing composite value objects with aggregates.** Value objects have no separate identity or repository. Aggregates are consistency boundaries with a root entity and update rules.

## 13. Process for Designing Composite Value Objects

You can apply the following workflow:

```mermaid
flowchart TD
    A[Identify business concept] --> B[Select constituent values]
    B --> C[Define small value objects and their rules]
    C --> D[Combine via composition]
    D --> E[Validate rules across multiple components]
    E --> F[Inventory all mutable references]
    F --> G[Convert to immutable or defensively copy]
    G --> H[Define value-based equality]
    H --> I[Test deep immutability and mapping]
    I --> J[Place composite in appropriate entity/aggregate]
```

At each step, ask:

1. Does the composite concept have its own business meaning?
2. Which components can be reused while keeping the same semantics?
3. Which rules belong to individual components and which only make sense when combined?
4. Do any references point to mutable objects?
5. Does the constructor retain an input reference directly?
6. Do accessors expose mutable state?
7. Do collections contain mutable elements?
8. Do equality and hash code accurately reflect value meaning?
9. When data changes, through which aggregate behavior is the value object replaced?
10. Do persistence and serialization reconstitute the object through valid creation paths?

## 14. Checklist and Self-Check Questions

Before considering a composite value object safe, verify:

- [ ] The composite concept has a clear business name and meaning.
- [ ] Components have sensible individual responsibilities and rules.
- [ ] Cross-component rules are checked in the composite value object or appropriate owner.
- [ ] Value objects are not confused with entities or aggregates.
- [ ] No mutable references from callers are retained unprotected.
- [ ] No internal mutable collections or objects are returned externally.
- [ ] Collections are copied, not merely wrapped in read-only views.
- [ ] Elements inside collections are also immutable or deep-copied.
- [ ] Arrays are cloned on input and output; equality compares contents.
- [ ] Dates and times use appropriate immutable types.
- [ ] Records are not mistaken for being deeply immutable.
- [ ] Equality and hash code reflect domain value, including normalization rules.
- [ ] Value object changes happen by creating new instances through entity/aggregate behavior.
- [ ] Mapping and serialization do not bypass validation.
- [ ] Tests cover aliasing, defensive copying, equality, and composite rules.

Self-check questions:

1. Why is `final List<String>` insufficient to make a value object immutable?
2. How does `Collections.unmodifiableList(source)` differ from `List.copyOf(source)`?
3. Why is `List.copyOf` insufficient when elements in the list are `StringBuilder`?
4. Through which paths can a record containing `Date` or `byte[]` be mutated?
5. When should multiple value objects be composed into a composite value object?
6. Why should you not hold a mutable entity directly inside a value object if you only need information at creation time?
7. When a shipping address changes, why create a new `DeliveryDestination` instead of mutating fields inside?
8. If two bounded contexts both have an address concept, why should they not necessarily share the same `Address` class?

**Suggested answers:**

- Question 1: `final` only prevents reassigning the reference; the list can still be mutated through that reference or another alias.
- Question 2: `unmodifiableList` creates a view preventing modification through the view yet still reflecting mutations to the source. `List.copyOf` creates a snapshot unaffected by subsequent changes to the source collection.
- Question 3: The list prevents structural modification, yet `StringBuilder` remains mutable; immutable elements or deep copying are required.
- Question 4: `Date` can be mutated via its time setters; arrays can have individual elements mutated. Convert types or clone both input and output.
- Question 5: When the composite concept has its own business meaning, rules, or usage and its sub-parts can be clearly represented through composition.
- Question 6: Entities can change state over time; the value object would observe unintended mutations. Use an ID or immutable snapshot depending on requirements.
- Question 7: Value objects are defined by value and should be immutable. Creating a new instance lets the aggregate validate rules and keeps change history clear.
- Question 8: Two contexts may use the same word while having different policies and data. Each context should keep a model aligned with its own language and translate across contracts when needed.

## Conclusion

Composing multiple value objects helps the model express complete business concepts and gather rules in the right place. Yet immutability is only guaranteed when the entire object graph is protected from modification through external references. Prefer immutable components, take snapshots of collections, clone arrays when needed, avoid retaining mutable objects, and replace values with new instances through entity or aggregate behaviors. When composition, equality, validation, and defensive copying are designed consistently, value objects can be shared safely and make the domain model easier to understand and test.
