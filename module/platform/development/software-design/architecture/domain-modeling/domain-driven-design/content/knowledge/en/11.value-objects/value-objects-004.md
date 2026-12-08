# Value-Based Equality and Implementing equals and hashCode

In Domain-Driven Design (DDD), a Value Object is identified by the values that compose it rather than by a separate identity. Two objects representing the same business value are considered equal, even if they were created at different times and reside in different memory locations.

In Java, this behavior is expressed primarily through two methods: `equals()` and `hashCode()`. If implemented incorrectly, a Value Object can behave inconsistently when compared, looked up in a `HashSet`, used as a `HashMap` key, or processed in deduplication algorithms.

This lesson explains the meaning of value-based equality, the contract of `equals()` and `hashCode()`, how to implement them for Value Objects, common pitfalls with `BigDecimal` and Java records, and how to test them to ensure the model preserves business semantics.

## 1. Value-Based Equality in DDD

### 1.1. Two Value Objects Are Equal When They Represent the Same Value

Suppose a sales system creates two `Money` objects:

- The first object represents 150,000 VND.
- The second object also represents 150,000 VND.

If the currency and amount have the same business meaning, these two objects are equal even though they were created by two separate `new` statements.

~~~java
Money first = new Money(
    new BigDecimal("150000"),
    Currency.getInstance("VND")
);

Money second = new Money(
    new BigDecimal("150000"),
    Currency.getInstance("VND")
);
~~~

According to Value Object semantics:

~~~java
first.equals(second); // true
~~~

This differs from reference comparison:

~~~java
first == second; // false
~~~

The `==` operator on two reference-type variables checks whether they point to the same object. The `equals()` method checks equality as defined by the object's type.

### 1.2. Comparing Entity and Value Object

Entities are identified by a stable identity. Two Entities with identical attributes can still be two distinct objects.

Value Objects are identified by value. If all meaningful attributes constituting the value are equivalent, the two objects are considered equal.

| Criterion | Entity | Value Object |
|---|---|---|
| Identification | Separate identity | Constituent values |
| Equality | Usually based on identity | Based on value |
| Mutation | Can change state over its lifecycle | Usually immutable |
| Examples | Customer, Order, Account | Money, Address, Quantity, DateRange |
| Two objects with identical attributes | Can still be different if IDs differ | Usually equal if values are equivalent |

For example, two customers with the same name and address are not necessarily the same customer. They may be two different people. However, two `Money` instances with the same amount and currency can be treated as the same value.

### 1.3. Identifying Attributes That Participate in Equality

Not every field must automatically be included in `equals()` and `hashCode()`. Only the attributes that constitute the meaning of the Value Object should participate.

For example, `Money` may consist of:

- amount: monetary amount.
- currency: currency type.

If two `Money` instances have the same `amount` but different `currency`, they are not equal.

~~~text
Money(100, USD) is not equal to Money(100, VND)
Money(100, USD) is equal to Money(100.00, USD)
~~~

The second line is true only if the business considers decimal scale irrelevant to equality. If scale or precision carries its own business meaning, the definition must differ. Designers must confirm the semantics before writing code.

Attributes such as object creation timestamp, read count, cache counter, or logging metadata are usually not part of the value. Do not include them in equality if they do not change business meaning.

## 2. The Role of equals() and hashCode() in Java

### 2.1. equals() Determines Whether Two Objects Are Equal

Every Java class inherits `equals()` from `Object`. The default implementation of `Object.equals()` checks identity: two references must point to the same object.

Value Objects must override `equals()` to compare value components.

~~~java
Money first = new Money(
    new BigDecimal("100"),
    Currency.getInstance("USD")
);

Money second = new Money(
    new BigDecimal("100"),
    Currency.getInstance("USD")
);

System.out.println(first.equals(second)); // true if Money defines value-based equality
~~~

Without overriding `equals()`, two separately created objects will not be considered equal even with identical contents.

### 2.2. hashCode() Provides a Hash Code for Data Structures

`hashCode()` returns an integer used by hash-based data structures, such as:

- HashSet.
- HashMap.
- LinkedHashSet.
- LinkedHashMap.
- Some caching or indexing libraries.

A hash is not a unique identifier. Two distinct objects can have the same `hashCode()`. This is a collision, and collections still call `equals()` to determine whether elements are truly equal.

Example:

In this snippet, `first` and `second` are the two variables created in the previous example.

~~~java
Set<Money> prices = new HashSet<>();

prices.add(first);
prices.add(second);

System.out.println(prices.size()); // 1 if first and second are equal
~~~

`HashSet` uses `hashCode()` to locate the appropriate storage bucket, then uses `equals()` to check whether the element already exists.

### 2.3. The Mandatory Contract Between equals() and hashCode()

Java specifies an important relationship:

**If two objects are equal according to equals(), they must have the same hashCode().**

~~~text
a.equals(b) == true
        |
        v
a.hashCode() == b.hashCode()
~~~

The converse is not required. Two objects with the same `hashCode()` are not necessarily equal.

~~~text
a.hashCode() == b.hashCode()
        |
        v
a.equals(b) can be true or false
~~~

If `equals()` considers two objects equal while their `hashCode()` differs, `HashSet` may store both and `HashMap` may fail to find an equivalent key. That breaks collection semantics.

### 2.4. Properties of the equals() Contract

A correct `equals()` implementation must satisfy the following properties:

| Property | Meaning | Example |
|---|---|---|
| Reflexive | An object must equal itself | `a.equals(a)` is true |
| Symmetric | If `a` equals `b`, `b` must equal `a` | `a.equals(b)` and `b.equals(a)` are both true |
| Transitive | If `a` equals `b` and `b` equals `c`, `a` must equal `c` | Three equivalent `Money` values must be consistent |
| Consistent | While equality data is unchanged, repeated calls return the same result | Calling `equals` repeatedly for the same pair returns the same result |
| Non-null | A non-null object must not equal null | `a.equals(null)` is false |

In addition, `hashCode()` must return the same result across invocations while information used in equality does not change. Equal objects must have the same `hashCode()`.

## 3. Designing Equality Before Writing Code

### 3.1. Determine Value Semantics

First, answer:

- What business value does this object represent?
- Which attributes make up the value?
- Are any attributes purely technical or for display?
- Does data need normalization before comparison?
- Can two syntactically different representations represent the same value?

For example, an address may contain a street name, city, postal code, and country. Should uppercase and lowercase be treated as equivalent? Should leading and trailing whitespace be trimmed? This depends on business rules and source data.

Do not normalize data arbitrarily just to make `equals()` easy to implement. Incorrect normalization can lose information or merge two values that the business distinguishes.

### 3.2. Separate Value from Metadata

Suppose a `Money` has an additional `createdAt` field to track creation time. If `createdAt` does not alter the monetary value, it should not participate in `equals()` and `hashCode()`.

Conversely, `currency` is an essential part of `Money`. If `currency` is omitted from equality, 100 USD could be treated as equal to 100 VND, which is wrong from a business perspective.

### 3.3. Equality Should Match Conceptual Type

`Money(100, USD)` should not be considered equal to `BigDecimal(100)` merely because the amount matches. A monetary value includes both the currency unit and business rules.

Similarly, `Quantity(5, BOX)` is not necessarily equal to `Quantity(5, PIECE)`. The two values share the same number but differ in unit of measure.

### 3.4. Value Objects Should Be Immutable

If an attribute participating in equality changes after the object is added to a `HashSet` or used as a `HashMap` key, `hashCode()` may change. The collection may no longer find the object at its previous bucket.

Therefore, Value Objects should:

- Use `final` fields.
- Provide no setters.
- Never expose modifiable collections.
- Copy mutable data on input and output.
- Only provide behaviors that produce a new Value Object when the value changes.

Immutability keeps equality and hashCode stable throughout the object's lifetime.

## 4. Implementing equals() and hashCode() for Value Objects

### 4.1. Immutable Money Example

Suppose the business specifies that decimal scale does not change monetary value. Then 10.0 USD and 10.00 USD are considered equal.

We can normalize `BigDecimal` in the constructor using `stripTrailingZeros()`, then use `equals()` and `hashCode()` on the normalized value.

The Java examples in this article omit standard imports such as `java.math.BigDecimal`, `java.util.Objects`, `java.util.Currency`, and collection types to focus on the model. Test snippets use JUnit 5 syntax.

~~~java
public final class Money {

    private final BigDecimal amount;
    private final Currency currency;

    public Money(BigDecimal amount, Currency currency) {
        this.amount = Objects.requireNonNull(amount)
            .stripTrailingZeros();

        this.currency = Objects.requireNonNull(currency);
    }

    public BigDecimal amount() {
        return amount;
    }

    public Currency currency() {
        return currency;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) {
            return true;
        }

        if (!(other instanceof Money money)) {
            return false;
        }

        return amount.equals(money.amount)
            && currency.equals(money.currency);
    }

    @Override
    public int hashCode() {
        return Objects.hash(amount, currency);
    }
}
~~~

The `Money` class is `final`, so no subclass can alter comparison behavior. The constructor normalizes `amount` before storing it. Therefore:

~~~java
Money a = new Money(
    new BigDecimal("10.0"),
    Currency.getInstance("USD")
);

Money b = new Money(
    new BigDecimal("10.00"),
    Currency.getInstance("USD")
);

System.out.println(a.equals(b)); // true
System.out.println(a.hashCode() == b.hashCode()); // true
~~~

If the business considers scale part of the value, do not use `stripTrailingZeros()`. Preserve the original scale and use appropriate semantics.

### 4.2. Why Use Objects.requireNonNull()

A Value Object usually makes no sense if a required component is missing. `Money` cannot have a null `amount` or `currency`.

Checking for null right in the constructor ensures the object can never be created in a state missing required components. `equals()` and `hashCode()` therefore do not need to handle these invalid states everywhere.

If an attribute is genuinely optional in the business domain, model that explicitly and use `Objects.equals()` or appropriate logic to handle null comparisons.

### 4.3. Why Use Objects.hash()

`Objects.hash(amount, currency)` generates a hash based on the components. This approach is concise and readable, suitable for many Value Objects.

You can compute the hash manually to avoid varargs array allocation:

~~~java
@Override
public int hashCode() {
    int result = amount.hashCode();
    result = 31 * result + currency.hashCode();
    return result;
}
~~~

Both approaches are valid as long as they use the exact same equality components and preserve the contract. Do not optimize prematurely with an obscure hashing algorithm. Only consider doing so when profiling shows `hashCode()` is an actual hotspot.

### 4.4. Using Objects.equals() When Optional Fields Exist

If a Value Object has nullable fields, you can use:

~~~java
@Override
public boolean equals(Object other) {
    if (this == other) {
        return true;
    }

    if (!(other instanceof DeliveryWindow window)) {
        return false;
    }

    return Objects.equals(start, window.start)
        && Objects.equals(end, window.end)
        && Objects.equals(timeZone, window.timeZone);
}
~~~

`Objects.equals(a, b)` returns `true` if both are null or if `a.equals(b)` returns `true`. It prevents `NullPointerException` when comparing optional components.

However, if `start` or `end` is required, validate it in the constructor. Do not use null as a way to avoid defining the domain model properly.

## 5. BigDecimal Pitfall: equals() vs. compareTo()

### 5.1. BigDecimal Distinguishes Scale in equals()

`BigDecimal` has two comparison concepts that are easy to confuse:

~~~java
BigDecimal x = new BigDecimal("10.0");
BigDecimal y = new BigDecimal("10.00");

System.out.println(x.equals(y));    // false
System.out.println(x.compareTo(y)); // 0
~~~

`equals()` examines both value and scale. `compareTo()` compares numeric value and returns 0 when two numbers have equal value even if their scales differ.

Therefore, if a Value Object uses `BigDecimal` directly in `equals()`, the result may not match business semantics.

### 5.2. Three Common Handling Approaches

| Approach | When Suitable | Notes |
|---|---|---|
| Normalize with `stripTrailingZeros()` | Scale has no meaning for equality | Must standardize storage and display conventions |
| Use `compareTo()` in `equals()` and normalize in `hashCode()` | Want to preserve original representation while comparing numerically | Must ensure hash uses the same semantics |
| Preserve original scale | Scale is part of the business value | `10.0` and `10.00` are treated as different |

The first approach is usually simplest when the model wants to canonicalize values at creation time.

### 5.3. If Using compareTo(), hashCode() Must Match

A common incorrect implementation:

~~~java
@Override
public boolean equals(Object other) {
    if (!(other instanceof Price price)) {
        return false;
    }

    return amount.compareTo(price.amount) == 0;
}

@Override
public int hashCode() {
    return amount.hashCode();
}
~~~

For `10.0` and `10.00`, `equals()` returns `true` while `BigDecimal.hashCode()` may differ due to scale. This implementation violates the contract.

If you want scale-independent numeric comparison, normalize in the hash:

~~~java
@Override
public int hashCode() {
    return amount.stripTrailingZeros().hashCode();
}
~~~

Other attributes such as `currency` must still be included in the hash if they participate in `equals()`.

### 5.4. Distinguishing Equality from Currency Rounding

`stripTrailingZeros()` only normalizes numeric representation, not currency rounding rules.

For example, whether 10.005 USD should round to 10.01 USD is a separate business rule depending on transaction type and rounding policy. Do not use `stripTrailingZeros()` to replace a `RoundingMode` or the currency's prescribed scale.

If rounding is needed, provide an explicit behavior or policy, such as `roundForSettlement()` or a domain service responsible for calculations.

## 6. Using Java Records for Value Objects

### 6.1. Records Automatically Generate equals() and hashCode()

Since Java 16, `record` has been a suitable choice for many simple Value Objects. Java automatically generates the constructor, accessors, `equals()`, `hashCode()`, and `toString()` based on its components.

~~~java
public record Address(
    String street,
    String city,
    String postalCode,
    String countryCode
) {
    public Address {
        street = Objects.requireNonNull(street).trim();
        city = Objects.requireNonNull(city).trim();
        postalCode = Objects.requireNonNull(postalCode).trim();
        countryCode = Objects.requireNonNull(countryCode).trim()
            .toUpperCase(Locale.ROOT);
    }
}
~~~

Two `Address` instances with the same components after normalization will be equal according to the automatically generated `equals()`.

~~~java
Address a = new Address(
    "12 Nguyen Hue",
    "Ho Chi Minh City",
    "700000",
    "vn"
);

Address b = new Address(
    "12 Nguyen Hue",
    "Ho Chi Minh City",
    "700000",
    "VN"
);

System.out.println(a.equals(b)); // true
~~~

Normalizing `countryCode` to uppercase is a decision in this example. Perform similar normalization only when domain rules confirm both spellings represent the same value.

### 6.2. Records Only Provide Shallow Immutability

Record components are `final`, but if a component points to a mutable object, that object can still be modified.

Example:

~~~java
public record Tags(List<String> values) {
}
~~~

If an `ArrayList` is passed in, the caller can still modify the list after creating `Tags`. That can alter the record's equality and `hashCode`.

Copy and freeze the collection instead:

~~~java
public record Tags(List<String> values) {
    public Tags {
        values = List.copyOf(values);
    }
}
~~~

For arrays, copy both on input and output, and define equality by array contents if that is the desired semantics.

### 6.3. Array Pitfall in Records

Java arrays do not compare contents via default `equals()`. Two arrays with the same bytes are still unequal if they are distinct instances.

~~~java
byte[] first = {1, 2, 3};
byte[] second = {1, 2, 3};

System.out.println(first.equals(second)); // false
System.out.println(Arrays.equals(first, second)); // true
~~~

If a record contains `byte[]` and uses auto-generated `equals()`, the record uses the array's `equals()` semantics, which compares array identity.

A Value Object containing an array must protect immutability itself and define equality by contents:

~~~java
public final class Digest {

    private final byte[] bytes;

    public Digest(byte[] bytes) {
        this.bytes = Objects.requireNonNull(bytes).clone();
    }

    public byte[] bytes() {
        return bytes.clone();
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) {
            return true;
        }

        if (!(other instanceof Digest digest)) {
            return false;
        }

        return Arrays.equals(bytes, digest.bytes);
    }

    @Override
    public int hashCode() {
        return Arrays.hashCode(bytes);
    }
}
~~~

If using a record for array data, override the accessor to return a copy and override `equals`/`hashCode` to compare contents. Do not assume records automatically make every component deeply immutable.

## 7. Common Mistakes When Implementing equals() and hashCode()

### 7.1. Overriding equals() But Forgetting hashCode()

This is the most common mistake. Two objects may be equal according to `equals()` yet have different hashes. `HashSet` and `HashMap` will not behave as expected.

Always treat `equals()` and `hashCode()` as a pair. Whenever you change the attributes participating in equality, review both methods.

### 7.2. Using == to Compare Objects

~~~java
return this.currency == money.currency;
~~~

For objects like `Currency`, `String`, or other Value Objects, use `equals()` instead of `==`, unless comparing enums or intentionally checking identity.

### 7.3. Omitting a Constituent Value Attribute

If `Money` only compares `amount` and omits `currency`, 100 USD will equal 100 VND. If `Address` omits `countryCode`, two addresses in different countries could be considered equal.

Identify all attributes constituting the value completely before writing code.

### 7.4. Including Technical Attributes in Equality

A `createdAt`, `cacheKey`, or `displayLabel` field does not necessarily belong to the business value. If included in equality, two identical values may be considered different solely because of creation time or display label.

### 7.5. Using Mutable Fields in hashCode()

If `hashCode` depends on a mutable list or a changeable field, the object may end up in the wrong bucket after mutation.

Value Objects should be immutable. If mutable data must be used, do not use that object as a key in a hash collection while its data can change.

### 7.6. Using instanceof with Uncontrolled Inheritance

Equality must be symmetric. If a superclass and subclass compare different sets of attributes, `a.equals(b)` could be `true` while `b.equals(a)` is `false`.

For Value Objects, it is usually best to use a `final` class or a `record` to prevent inheritance. If a hierarchy is needed, design equality semantics carefully and verify symmetry and transitivity.

### 7.7. Using hashCode as an Identifier

`hashCode` is not guaranteed to be unique, can change when algorithms or data change, and is not designed for long-term storage. Do not use it in place of an ID, business key, or checksum.

### 7.8. Using Objects.hash() Without Understanding Collisions

`Objects.hash()` does not produce unique hashes. Collisions are normal and collections resolve them using `equals()`. Do not write business logic assuming two hashes being different or equal implies anything about equality.

### 7.9. Confusing compareTo() with equals()

`Comparable.compareTo()` defines ordering. `equals()` defines equality. With `BigDecimal`, these two methods have different semantics regarding scale. If a Value Object implements `Comparable`, consider making `compareTo()` consistent with `equals()`, especially when using `TreeSet` or `TreeMap`.

## 8. Impact of Equality on Collections

### 8.1. HashSet Deduplicates Elements by equals/hashCode

~~~java
Set<Money> values = new HashSet<>();

values.add(new Money(
    new BigDecimal("25.0"),
    Currency.getInstance("USD")
));

values.add(new Money(
    new BigDecimal("25.00"),
    Currency.getInstance("USD")
));

System.out.println(values.size()); // 1 if Money normalizes scale
~~~

If `hashCode()` is inconsistent with `equals()`, `HashSet` may retain both objects.

### 8.2. HashMap Using Value Objects as Keys

~~~java
Map<Money, String> labels = new HashMap<>();

Money key = new Money(
    new BigDecimal("50.00"),
    Currency.getInstance("USD")
);

labels.put(key, "Fifty dollars");

Money lookup = new Money(
    new BigDecimal("50.0"),
    Currency.getInstance("USD")
);

System.out.println(labels.get(lookup)); // Fifty dollars
~~~

Being able to look up an entry using a different instance with the same value is a major benefit of Value Objects.

### 8.3. TreeSet and TreeMap Use Comparison Ordering

`TreeSet` and `TreeMap` rely on `compareTo()` or a `Comparator` to determine position and equivalence in the tree. If `compareTo()` returns 0 for two objects while `equals()` returns `false`, `TreeSet` may treat them as the same element even though `HashSet` treats them as different.

Therefore, when a Value Object implements `Comparable`, ensure the comparison ordering aligns with equality if you want safe behavior across both groups of collections.

### 8.4. Do Not Mutate an Object After Using It as a Key

~~~java
Set<MutableKey> keys = new HashSet<>();
MutableKey key = new MutableKey("A");

keys.add(key);
key.setValue("B");

// contains(key) may fail to find it in the old bucket
~~~

This illustrates the risk of mutable keys. With immutable Value Objects, this problem is eliminated by design.

## 9. Testing equals() and hashCode()

### 9.1. Verifying Value-Based Equality

~~~java
@Test
void moneyWithSameValueShouldBeEqual() {
    Money first = new Money(
        new BigDecimal("10.0"),
        Currency.getInstance("USD")
    );

    Money second = new Money(
        new BigDecimal("10.00"),
        Currency.getInstance("USD")
    );

    assertEquals(first, second);
}
~~~

### 9.2. Verifying the hashCode() Contract

~~~java
@Test
void equalMoneyShouldHaveSameHashCode() {
    Money first = new Money(
        new BigDecimal("10.0"),
        Currency.getInstance("USD")
    );

    Money second = new Money(
        new BigDecimal("10.00"),
        Currency.getInstance("USD")
    );

    assertEquals(first, second);
    assertEquals(first.hashCode(), second.hashCode());
}
~~~

### 9.3. Verifying Different Attributes

~~~java
@Test
void differentCurrencyShouldNotBeEqual() {
    Money usd = new Money(
        new BigDecimal("10"),
        Currency.getInstance("USD")
    );

    Money vnd = new Money(
        new BigDecimal("10"),
        Currency.getInstance("VND")
    );

    assertNotEquals(usd, vnd);
}
~~~

### 9.4. Verifying HashSet and HashMap Behavior

~~~java
@Test
void equalMoneyShouldBeOneElementInHashSet() {
    Set<Money> values = new HashSet<>();

    values.add(new Money(
        new BigDecimal("10.0"),
        Currency.getInstance("USD")
    ));

    values.add(new Money(
        new BigDecimal("10.00"),
        Currency.getInstance("USD")
    ));

    assertEquals(1, values.size());
}
~~~

~~~java
@Test
void equivalentMoneyShouldFindHashMapEntry() {
    Map<Money, String> values = new HashMap<>();

    values.put(
        new Money(
            new BigDecimal("10.0"),
            Currency.getInstance("USD")
        ),
        "ten"
    );

    Money lookup = new Money(
        new BigDecimal("10.00"),
        Currency.getInstance("USD")
    );

    assertEquals("ten", values.get(lookup));
}
~~~

### 9.5. Verifying equals() Contract Properties

Verify reflexivity, symmetry, transitivity, consistency, and non-nullity. You can write dedicated tests or use an equality contract verification library if the project already uses one.

Example:

~~~java
@Test
void equalsShouldBeSymmetricAndTransitive() {
    Money a = new Money(
        new BigDecimal("10.0"),
        Currency.getInstance("USD")
    );

    Money b = new Money(
        new BigDecimal("10.00"),
        Currency.getInstance("USD")
    );

    Money c = new Money(
        new BigDecimal("10.000"),
        Currency.getInstance("USD")
    );

    assertEquals(a, a);
    assertEquals(a, b);
    assertEquals(b, a);
    assertEquals(b, c);
    assertEquals(a, c);
    assertNotEquals(a, null);
}
~~~

This test illustrates the basic cases. A thorough test suite should use varied values and object types, including hash collision cases if necessary.

## 10. Equality and Ubiquitous Language in the Domain

### 10.1. Equality Is a Business Decision

Whether two objects are equal is not just a Java implementation detail. It is part of the Value Object's definition.

For example, two addresses with the same house number and street name but different postal codes may be two distinct addresses. Two time periods with the same start time but different end times definitely do not represent the same period.

Whether an email is case-sensitive depends on identity rules and the receiving mail system. Do not automatically lowercase every email if the domain does not permit it.

### 10.2. Normalization Needs an Owner

If multiple systems independently normalize the same data using different rules, equality between them may become inconsistent.

Determine:

- Which context owns the value definition?
- Which normalization rules apply?
- Does normalization happen on input, when creating the Value Object, or on display?
- Does the original representation need to be preserved for reconciliation?

Not all differing representations should be merged. Some cases require preserving raw input for auditing or regulatory compliance.

### 10.3. Equality Helps the Model Express Concepts More Clearly

When a Value Object has accurate equality, business code becomes easier to read:

~~~java
if (requestedAddress.equals(customer.deliveryAddress())) {
    // Same shipping address value according to domain definition
}
~~~

Callers do not need to manually compare individual attributes everywhere. The equality rule is defined once inside the Value Object and reused consistently.

## 11. Checklist for Designing equals() and hashCode()

Before completing a Value Object, check:

- The business meaning of the value is clearly defined.
- All attributes participating in equality are selected.
- Metadata that does not belong to the value is excluded.
- Data normalization and comparison rules are specified.
- `equals()` satisfies reflexivity, symmetry, transitivity, consistency, and non-nullity.
- Equal objects always have the same `hashCode()`.
- `hashCode()` uses the same components and semantics as `equals()`.
- The object is immutable, or data participating in equality cannot mutate.
- No mutable arrays or collections are exposed externally.
- If using a record, component semantics match the intended equality.
- If using `BigDecimal`, whether scale belongs to the value has been explicitly decided.
- If implementing `Comparable`, the relationship between `compareTo()` and `equals()` has been examined.
- Unit tests cover equality, `hashCode`, and collection behavior.

## 12. Practice Exercise: Value Object for a Delivery Time Window

A delivery system has a `DeliveryWindow` Value Object representing the time slot in which a customer can receive a shipment, consisting of:

- `start`: start timestamp.
- `end`: end timestamp.
- `timeZone`: applicable time zone.

Assumed policies:

- `start` and `end` are required.
- `end` must be after `start`.
- `timeZone` is part of the value because the same local time in two time zones can represent two different time windows.
- Two `DeliveryWindow` instances are equal if `start`, `end`, and `timeZone` are all equal under the chosen semantics.
- The object must not be mutated after creation.

Tasks:

1. Identify the attributes participating in equality.
2. Implement `DeliveryWindow` as a `record` or `final` class.
3. Validate `end` after `start` in the constructor.
4. Implement or leverage appropriate `equals`/`hashCode`.
5. Create two instances with identical values and verify they are equal.
6. Change `timeZone` and verify the result is not equal under the assumed policy.
7. Use `DeliveryWindow` as a `HashMap` key and look it up with an equivalent instance.
8. Write tests for null cases, invalid time ranges, and equality.

### 12.1. Suggested Record Implementation

~~~java
public record DeliveryWindow(
    Instant start,
    Instant end,
    ZoneId timeZone
) {
    public DeliveryWindow {
        Objects.requireNonNull(start);
        Objects.requireNonNull(end);
        Objects.requireNonNull(timeZone);

        if (!end.isAfter(start)) {
            throw new IllegalArgumentException(
                "End must be after start"
            );
        }
    }
}
~~~

The `record` automatically generates `equals()` and `hashCode()` based on the three components. Because `Instant` and `ZoneId` are immutable value types, they fit this example well.

If the business wants to consider two windows equal when they represent the same absolute time interval regardless of display time zone, `timeZone` might not participate in equality. That is a different semantic decision and must be confirmed before implementation.

## Conclusion

Value Objects are identified by value, so `equals()` and `hashCode()` must accurately reflect the business meaning of the attributes that constitute that value. `equals()` determines whether two objects are equivalent; `hashCode()` enables hash-based data structures to locate and organize those objects consistently.

A good Value Object has clear equality semantics, is immutable, and is thoroughly tested. Pay attention to data types with special comparison rules such as `BigDecimal`, mutable components inside records, and the differences between `equals()`, `hashCode()`, and `compareTo()`. When these rules are properly defined in the model, Value Objects can be compared, stored in collections, and reused reliably across the entire business domain.
