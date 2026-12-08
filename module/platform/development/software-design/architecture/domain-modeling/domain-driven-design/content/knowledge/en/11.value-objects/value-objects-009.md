# Choosing Java Records or Regular Classes Based on Model Requirements

In Domain-Driven Design (DDD), choosing between a Java `record` and a regular class should start from the business meaning of the concept. The question is not merely which syntax is shorter, but whether the object must be compared by value or by identity, what invariants must be protected, whether state is allowed to change over its lifecycle, and what structural constraints persistence technology imposes.

**Java records** fit data with clear value semantics, typically immutable and defined by its components. **Regular classes** offer greater flexibility when the model requires identity, a lifecycle, controlled mutable state, inheritance, or compatibility with certain frameworks.

There is no rule stating that every Value Object must be a record or every Entity must be a class. A record is a useful language construct for representing data by value; a class can also represent a Value Object well if designed to be immutable with proper equality. Choose based on the contract the model needs to express.

## 1. Start from Model Semantics

### 1.1. Value Objects Are Identified by Value

A Value Object describes a business concept whose meaning is defined by its attributes, without needing a separate identity across a lifecycle.

Examples:

- **Money:** monetary amount and currency.
- **DateRange:** start date and end date.
- **Percentage:** a valid rate within business bounds.
- **EmailAddress:** a normalized and validated email address.
- **ShippingAddress:** a delivery address containing the components required for a shipment.

Two Value Objects are considered equal when they share the same value according to business rules. An address with the same street number, street, city, and postal code can be treated as the same value, even if constructed from two separate inputs.

Value Objects typically have the following characteristics:

- No independent identity to track.
- Equality based on meaningful components.
- Should be immutable after creation.
- Can be replaced by another instance carrying the same value.
- Protect the validity rules of the value itself.

### 1.2. Entities Are Identified by Identity

An Entity is an object with continuous identity over its lifecycle. Attributes may change, yet the object remains the same Entity.

Examples:

- **Order:** an order remains the same order when its status changes from Submitted to Confirmed.
- **Customer Account:** an account retains its identity when a name or phone number changes.
- **Shipment:** a shipment remains the same shipment as its transit status changes.

For Entities, two objects with identical current attributes can still be two distinct objects if their identities differ. Therefore, equality is typically based on a business identifier or an identity assigned within its lifecycle.

### 1.3. Decide the Model First, Choose Syntax Second

Answer these questions before choosing a record or a class:

- Does this concept have its own identity?
- If two instances have the same values, does the business treat them as the same?
- Is state allowed to change after creation?
- Must invariants be protected through behaviors throughout a lifecycle?
- Are the components immutable or do they need defensive copying?
- Is strict control over instantiation or mutation required?
- Are there compatibility requirements with an ORM, proxy, serializer, or specific framework?

If the answers indicate an immutable value defined by its components, a record is usually the natural choice. If the object has an identity and a mutable lifecycle, a class usually expresses the intent better.

## 2. What Do Java Records Provide?

Records were introduced as a special kind of class for declaring data groups with fixed components. Since Java 16, records have been a standard language feature.

Example:

~~~java
public record DateRange(
    LocalDate start,
    LocalDate end
) {
    public DateRange {
        Objects.requireNonNull(start, "start");
        Objects.requireNonNull(end, "end");

        if (end.isBefore(start)) {
            throw new IllegalArgumentException(
                "End date must not be before start date"
            );
        }
    }

    public boolean contains(LocalDate date) {
        return !date.isBefore(start) && !date.isAfter(end);
    }
}
~~~

This declaration creates a class with two components, a canonical constructor, accessors, `equals`, `hashCode`, and `toString`. The compact constructor allows validating or normalizing data before the components are assigned.

### 2.1. Characteristics of Records

- A record is **final** and cannot be subclassed by another class.
- Each component generates a `private final` field and an accessor sharing the component name.
- A record has a canonical constructor matching its component list.
- A record automatically generates `equals`, `hashCode`, and `toString` based on its components, unless explicitly overridden.
- A record can declare instance methods, static methods, static fields, and implement interfaces.
- A record cannot extend an arbitrary class because every record extends `java.lang.Record`.
- You cannot declare additional independent instance fields beyond the declared components.

These characteristics help records clearly express a data group with a fixed structure. Readers looking at the header immediately see which components define the object's value.

### 2.2. Constructors and Validation

Records support compact canonical constructors. Parameters share the same names as the components; once the constructor body finishes, Java assigns parameter values into their corresponding fields.

~~~java
public record Percentage(BigDecimal value) {
    public Percentage {
        Objects.requireNonNull(value, "value");

        if (value.compareTo(BigDecimal.ZERO) < 0
                || value.compareTo(BigDecimal.valueOf(100)) > 0) {
            throw new IllegalArgumentException(
                "Percentage must be between 0 and 100"
            );
        }
    }
}
~~~

If normalization is needed, you can reassign parameters inside the compact constructor before it completes. For example, an `EmailAddress` can trim whitespace and convert the domain portion to canonical form according to application policy.

Do not mechanically put every business rule into the constructor. The constructor should ensure the created value is valid; complex behaviors can be expressed with methods or an appropriate domain service.

### 2.3. Records Are Not Just DTOs

Records are frequently used for DTOs, requests, responses, or data transferred between layers. However, inside the domain model, a record can also be a true Value Object if it has a definition, validation, and behavior aligned with the ubiquitous language.

For example, `Money` is not just a number-and-currency pair for data transfer. It can protect rules for adding matching currencies, comparing, multiplying by quantities, and rounding under currency policies.

~~~java
public record Money(
    BigDecimal amount,
    Currency currency
) {
    public Money {
        Objects.requireNonNull(amount, "amount");
        Objects.requireNonNull(currency, "currency");
    }

    public Money add(Money other) {
        requireSameCurrency(other);
        return new Money(amount.add(other.amount), currency);
    }

    public Money subtract(Money other) {
        requireSameCurrency(other);
        return new Money(amount.subtract(other.amount), currency);
    }

    private void requireSameCurrency(Money other) {
        Objects.requireNonNull(other, "other");
        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException(
                "Cannot combine different currencies"
            );
        }
    }
}
~~~

This example only illustrates the same-currency rule. Real systems must also specify rounding, decimal places, currency conversion rules, and whether negative amounts are permitted. Those decisions belong to the context's business and currency policies.

## 3. What Do Regular Classes Provide?

Regular classes allow more flexible design around state, identity, constructors, visibility, inheritance, and how equality is implemented.

A class can represent:

- An Entity with identity and lifecycle.
- A Value Object with complex structure or controlled instantiation.
- A Domain Service or behavioral component.
- Adapters, repository implementations, and technical components.

### 3.1. Classes for Entities with Mutable State

~~~java
public final class Order {
    private final OrderId id;
    private OrderStatus status;
    private final List<OrderLine> lines;

    public Order(OrderId id, List<OrderLine> lines) {
        this.id = Objects.requireNonNull(id, "id");
        this.lines = new ArrayList<>(lines);
        if (this.lines.isEmpty()) {
            throw new IllegalArgumentException(
                "An order must contain at least one line"
            );
        }
        this.status = OrderStatus.DRAFT;
    }

    public void submit() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException(
                "Only a draft order can be submitted"
            );
        }
        status = OrderStatus.SUBMITTED;
    }

    public OrderId id() {
        return id;
    }

    public OrderStatus status() {
        return status;
    }
}
~~~

`Order` has `OrderId` as its identity. State changes via the `submit` behavior, where the object itself enforces state transition preconditions. This is a typical Entity model, so a class is usually more suitable than a record.

### 3.2. Classes Can Also Be Value Objects

Not every Value Object should be a record. An immutable class can be suitable when:

- You need to hide internal structure and allow creation only through a factory.
- Multiple conditions or complex normalization are required.
- Fine-grained control over equality is needed.
- You need to implement an interface or conform to an API/framework requiring a concrete class.
- There is internal structure you do not want exposed as public components.

Example:

~~~java
public final class EmailAddress {
    private final String value;

    private EmailAddress(String value) {
        this.value = value;
    }

    public static EmailAddress of(String input) {
        Objects.requireNonNull(input, "input");
        String normalized = input.trim();

        if (normalized.isEmpty() || !normalized.contains("@")) {
            throw new IllegalArgumentException(
                "Invalid email address"
            );
        }

        return new EmailAddress(normalized);
    }

    public String value() {
        return value;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof EmailAddress that)) return false;
        return value.equals(that.value);
    }

    @Override
    public int hashCode() {
        return value.hashCode();
    }
}
~~~

This class has a private constructor and a factory to control value creation. It has no independent identity; equality is based on the normalized email. This is still a Value Object even though it is implemented as a class.

The email format check in this example is purely a minimal illustration. Real domains must define normalization rules, case-sensitivity comparison, ownership verification, and provider-specific limits.

## 4. Comparing Records and Classes by Model Requirements

| Criterion | Java record | Regular class |
|---|---|---|
| Natural purpose | Data group with fixed components | Object with flexible structure and behavior |
| Default equality | By all components | By reference identity unless overridden |
| Business identity | Not a natural fit | Can be explicitly represented via an ID |
| Immutability | Component fields are `final`, yet only shallowly immutable | Can be immutable or mutable depending on design |
| Mutable state | Unsuited for mutable instance state | Supports controlled mutation |
| Constructors | Canonical or compact canonical | Customizable multiple constructors, factories, and visibility |
| Accessors | Generated matching component names | Custom getters or read APIs |
| Class inheritance | Cannot extend another class | Can extend if not `final` |
| Extra instance fields | Cannot have instance fields beyond components | Can have any number of fields |
| Custom equality | Can override, though component semantics must be considered | Fully determined by design |
| Fit for Value Objects | Very natural for immutable, clearly structured values | Suitable when structural or creation control is needed |
| Fit for Entities | Usually unsuitable | Usually the natural choice |
| ORM compatibility | Check ORM limitations; incompatible with many standard Entity requirements | Usually more flexible with ORMs |

Do not treat this table as rigid law. A record can implement interfaces and contain behavior; a class can be immutable with value-based equality. The deciding factor remains the semantics the model must protect.

## 5. Equality: The Most Important Difference

### 5.1. Records Compare by Component by Default

~~~java
var first = new DateRange(
    LocalDate.of(2026, 1, 1),
    LocalDate.of(2026, 1, 31)
);
var second = new DateRange(
    LocalDate.of(2026, 1, 1),
    LocalDate.of(2026, 1, 31)
);

System.out.println(first.equals(second)); // true
~~~

The two records differ in reference yet have equal components, so `equals` returns `true` under the automatically generated equality.

This behavior fits Value Objects: two values with identical start and end dates can be treated as the same time period.

### 5.2. Entity Classes Usually Compare by Identity

~~~java
public final class CustomerAccount {
    private final CustomerId id;
    private String displayName;

    public CustomerAccount(CustomerId id, String displayName) {
        this.id = Objects.requireNonNull(id);
        this.displayName = Objects.requireNonNull(displayName);
    }

    public void changeDisplayName(String newName) {
        this.displayName = Objects.requireNonNull(newName);
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof CustomerAccount that)) return false;
        return id.equals(that.id);
    }

    @Override
    public int hashCode() {
        return id.hashCode();
    }
}
~~~

Two accounts with the same display name but different IDs remain two distinct Entities. When the name changes, identity remains unchanged.

In systems where an Entity is not assigned an ID until persisted, design equality carefully. Do not use mutable attributes for `hashCode` if the object might live in a `HashSet` or serve as a `HashMap` key. A mutation changing `hashCode` can make the object unfindable in collections.

### 5.3. Value Object Classes Must Define Equality Explicitly

Classes do not get value-based equality automatically. If using a class to represent a Value Object, override `equals` and `hashCode` based on all business-meaningful components.

Both methods must be consistent: if two objects are equal under `equals`, their `hashCode` must match. Do not include technical fields such as object creation timestamp or internal counters in equality if they do not affect value meaning.

### 5.4. Watch Out for BigDecimal and Special Types

`BigDecimal` has an `equals` rule that distinguishes scale: `10.0` and `10.00` are not equal under `equals`, even though `compareTo` considers them numerically equal.

If `Money` is a Value Object, the team must decide whether scale is meaningful. You can normalize decimals according to currency rules before storing them in the component, or define comparison logic appropriately. Do not accidentally let representation details dictate business equality.

Array components also require attention: default array equality is based on array identity rather than deep element-by-element comparison. If a record contains an array, consider converting to an immutable `List` or defining comparison and copying explicitly.

## 6. Immutability: Records Are Only Shallowly Immutable

Records have `final` components, yet that does not make every object referenced by a component immutable.

Unsafe example:

~~~java
public record OrderSnapshot(List<String> itemNames) {
}
~~~

Callers can still pass an `ArrayList` and modify the list after the record is created. The record holds a `final` reference to the list, while the list's contents still change.

Make a defensive copy instead:

~~~java
public record OrderSnapshot(List<String> itemNames) {
    public OrderSnapshot {
        itemNames = List.copyOf(itemNames);
    }
}
~~~

`List.copyOf` creates a list that cannot be modified via the returned reference. However, if elements inside are mutable objects, they can still be altered. Use immutable elements or deep-copy as required.

With classes, the same principles apply:

- Use `private final` fields for unchanging data.
- Never return internal mutable collections directly.
- Copy inputs when needed.
- Return immutable views or copies.
- Never let external objects mutate state without going through controlled behavior.

Immutability keeps Value Objects safe to share, easy to test, and free from worries about state changing after being used in calculations. Conversely, an Entity class can still mutate state because its lifecycle requires it.

## 7. When to Choose a Record for a Value Object?

A record is usually a good choice when the following hold:

- The concept has value semantics and needs no separate identity.
- The set of components is relatively stable and reasonable to expose publicly.
- Components can be made immutable or defensively copied.
- Component-based equality matches business semantics.
- Object creation can be validated in a canonical constructor or factory.
- There is no need to extend another class or hold mutable instance state.
- Frameworks and persistence mechanisms support records in the version in use.

Commonly suitable examples:

- Money.
- DateRange.
- Coordinates.
- Percentage.
- Quantity.
- ProductCode if equality is based on the normalized code.
- AddressSnapshot if the address is a locked-in value for a transaction.

Records can contain business methods. Do not turn them into passive data bags just because records are often called data carriers. If a Value Object has addition, interval checks, or normalization rules, place that behavior close to the data it protects.

## 8. When to Choose a Class?

A regular class is suitable when one or more of the following needs exist:

- The object has identity and lifecycle.
- State changes through business behaviors.
- Transitions or invariants must be protected across multiple stages.
- Private/protected constructors, factories, or multi-step initialization are needed.
- Read/write APIs must be controlled rather than exposing every component.
- Extending a base class or supporting framework proxies is needed.
- Internal instance fields not participating in equality are required.
- Equality must be implemented by identity or a special rule.

Classes also fit Value Objects when the structure is complex. For example, a `ShippingAddress` may be constructed via country-specific factories, require region code normalization, distinguish residential from commercial addresses, or need to hide certain fields from direct access.

Do not choose a class merely out of habit. If a simple record expresses the exact semantics and works with infrastructure, a record can make the model clearer and reduce boilerplate.

## 9. Compatibility with ORMs, Serialization, and Frameworks

A domain model may be persisted or exchanged using various technologies. These requirements must be considered without letting them automatically dictate business semantics.

### 9.1. JPA and Entities

Traditional JPA entity requirements include a non-final class and a no-arg constructor with appropriate visibility; providers may also require proxy generation or specific field access. Records are `final` and not designed to act as mutable lifecycle JPA entities, so they are not a portable choice for standard JPA Entities.

For Value Objects, mapping records depends on the version of the JPA provider, Hibernate, or framework in use and the mapping type. Do not assume every version supports records as embeddables or components. Check documentation and test mapping with your specific version.

One way to keep the model clean is separating the domain model from the persistence model when ORM requirements conflict with domain design. Adapters or mappers translate between the two representations.

### 9.2. JSON and Serialization

Many modern JSON libraries support records, though exact capabilities depend on library version, configuration, and constructor requirements. Verify:

- Do serialized property names match the API contract?
- Can the constructor instantiate the object during deserialization?
- Does validation execute when incoming data arrives?
- Do new components or renames break older clients?
- Is a separate DTO needed to avoid exposing internal domain structure?

Records are convenient for fixed-structure requests/responses, yet you should not let an API contract automatically become your domain model merely because both share the same fields.

### 9.3. Framework Proxies and Dependency Injection

Some frameworks generate subclasses or proxies to add lazy loading, transactions, or interception. Because records are `final`, subclass-based mechanisms cannot be applied directly to records. Support depends on the specific framework and proxy mechanism.

If a framework requires proxies for an Entity, a non-final class is usually a better fit. If a Value Object does not need proxying, a record can be a good choice.

### 9.4. Do Not Let Frameworks Dictate the Entire Model

Prioritize domain semantics first. When a framework has limitations, you can:

- Use separate domain classes and persistence classes.
- Use mappers or adapters to convert.
- Configure mappings suited to the provider.
- Choose a simpler storage structure for Value Objects if it does not lose meaning.

Conversion overhead should be weighed. There is no need to split every class if the framework supports it directly without distorting the model.

## 10. Example Choices by Concept

| Concept | Semantics | Usually Suitable Choice | Reason |
|---|---|---|---|
| Money | Monetary value defined by amount and currency | Record | Component equality, immutable, can hold arithmetic |
| DateRange | Valid date range | Record | Two components define the entire value |
| Order | Order with ID, status, and lifecycle | Class | Stable identity, behaviors that mutate state |
| CustomerAccount | Account with ID and mutable details | Class | Identity equality, lifecycle-managing behaviors |
| EmailAddress | Normalized email value | Record or class | Record if simple; class if factory and representation hiding needed |
| ShippingAddress | Address locked in for a transaction | Record or class | Choose based on validation and mapping complexity |
| OrderSubmitted | Event that an order was submitted | Record usually suitable | Fixed event data, content equality if needed |
| PaymentAttempt | Payment attempt with its own ID and status | Class | Needs identity tracking and state transitions |

The choices in this table are starting points. For instance, `PaymentAttempt` might just be immutable data in another model, yet if the business must track lifecycle and independent attempts, an Entity class expresses it better.

## 11. Common Design Mistakes

### Using a Record for an Entity Just Because It Has Many Fields

An Entity having many attributes does not make it a Value Object. If it has an ID and mutable state, a record with equality across all components can cause two Entities with different identities to be considered equal or make state transitions awkward.

### Using Classes for Every Value Object While Forgetting Equality

Classes default to reference comparison. If two `Money` instances are constructed separately with the same value, they will not be equal unless `equals` and `hashCode` are overridden. This can cause comparisons and collections to violate business expectations.

### Assuming Records Are Automatically Deeply Immutable

`final` fields only fix references. Internal `List`, `Map`, array, or mutable objects can still be altered. Make defensive copies or use immutable components.

### Including Technical Components in Equality

If a Value Object has a field recording creation timestamp or input source that does not alter value meaning, putting it into a record component causes `equals` to treat identical business values as different. Separate value-defining data from technical metadata.

### Using Mutable Fields in equals/hashCode

If a class bases equality on mutable fields, the object can become unfindable in a `HashMap` or `HashSet` after mutation. Value Objects should be immutable; Entities should normally use stable identity.

### Using a Record as a DTO and Treating It as the Domain Model

An API request may contain client-supplied fields, optional fields, or protocol-oriented naming. The domain model may require validation, normalization, and different concepts. Translate requests into appropriate commands or Value Objects.

### Forcing an ORM to Use Records Without Checking Support

Mapping can fail due to constructors, proxies, lazy loading, or provider limitations. Check the exact version and choose suitable adapters/mappings before committing to records in the persistence model.

### Over-Complicating a Simple Value with a Class

If a value consists of only a few immutable components, clear validation, and value equality, a class with repetitive getters, constructors, and `equals`/`hashCode` can create boilerplate. Records express the intent more directly.

## 12. Decision Workflow: Record or Class

You can follow this sequence for each concept:

1. **Identify the concept kind:** Entity, Value Object, event, command, DTO, or technical component?
2. **Determine equality:** by identity, by value, or by special rules?
3. **Determine lifecycle:** does the object need to change state after creation?
4. **Determine invariants:** which parts must always be valid and where are they enforced?
5. **Determine instantiation:** is a public constructor appropriate or are factories/private constructors needed?
6. **Check structure:** are components stable and reasonable to expose publicly, or are inheritance or internal fields needed?
7. **Check infrastructure:** do ORM, serializer, proxies, and frameworks support that representation?
8. **Test with scenarios:** compare, persist, load, replace, and pass the object across boundaries.
9. **Document the rationale:** so readers understand why the model uses a record or class.

~~~mermaid
flowchart TD
    A["Identify business concept"] --> B{"Has separate identity and lifecycle?"}
    B -->|Yes| C["Prefer Entity class"]
    B -->|No| D{"Value-based equality?"}
    D -->|No / Special rules| E["Design class with appropriate equality"]
    D -->|Yes| F{"Immutable value, stable components?"}
    F -->|Yes| G{"Framework supports record?"}
    G -->|Yes| H["Prefer record"]
    G -->|No| I["Use class or separate persistence model"]
    F -->|No| J["Use class and control state"]
    C --> K["Verify invariants, equality, and mapping"]
    E --> K
    H --> K
    I --> K
    J --> K
~~~

The diagram is a thinking guide, not an automated rule engine. An immutable class can be a great Value Object; a record can implement interfaces and carry domain behavior. Prioritize semantics and verify practical compatibility.

## 13. Checklist Before Finalizing the Java Type

For a Value Object:

- Are the value definition and components clear?
- Does component-based equality match the business?
- Are values normalized before comparison?
- Are there mutable components needing defensive copying?
- Are validation and invariants checked at creation time?
- Should any business behavior live directly on the Value Object?
- Does a record expose internal structure that the context prefers to keep private?
- Do the framework and persistence provider support records in the version used?

For an Entity:

- Is identity stable and unique within the required scope?
- Is equality properly based on identity?
- Does state change through controlled behaviors?
- Are invariants protected throughout the lifecycle?
- Does ORM/proxy usage require a non-final class?
- Are mutable fields avoided in `hashCode`?

For every choice:

- Does the Java type express the ubiquitous language accurately?
- Can readers understand the object's meaning from its name and API?
- Are domain models separated from DTOs or persistence models when needed?
- Are there tests proving equality, validation, and mutation behave properly?

## 14. Conclusion

Java records are a natural fit for Value Objects with clear structure, immutability, and value-based equality. Regular classes suit Entities with identity and lifecycle, while remaining a solid choice for Value Objects needing factories, structural control, or special infrastructure compatibility.

Decide from business semantics first: what the object represents, how it is compared, how it can change, and which rules it must protect. Only then choose between a record or class, and verify equality, immutability, and mapping capabilities. When Java syntax reflects the model's contract accurately, code becomes easier to read, easier to test, and less prone to false assumptions about the business.
