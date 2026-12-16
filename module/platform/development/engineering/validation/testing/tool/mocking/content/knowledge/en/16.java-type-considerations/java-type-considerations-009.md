# `equals`, `hashCode`, `toString`, and Important Limitations

In Java unit tests, Mockito frequently needs to decide whether an actual argument matches an expected argument. When you write `when(repository.find(expected))` or `verify(publisher).publish(expected)`, object matching usually relies on `equals()`. Consequently, a class with an improper `equals()` or `hashCode()` implementation can cause stub mismatches, failed verifications, or baffling collection behavior.

`toString()` plays a different role: it helps humans read logs and failure messages. It is not a stable data format for tests to parse or treat as a communication contract. Furthermore, Mockito handles certain `Object` methods specially; `equals()`, `hashCode()`, and `toString()` should not be treated like ordinary business methods to stub or verify.

This lesson belongs to the **Java Type Considerations** chapter of the `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING` module. We examine the contracts of these three methods, how Mockito matches objects, when to use `eq`, `same`, `argThat`, or `ArgumentCaptor`, and how to design test doubles to check real business data without coupling to details prone to change during refactoring.

## 1. The `equals()` Contract

`equals(Object)` defines when two objects are considered equal in value. Any `equals()` implementation must satisfy these properties:

| Property | Meaning |
| --- | --- |
| **Reflexive** | For any non-null object, `x.equals(x)` must return `true`. |
| **Symmetric** | If `x.equals(y)` is `true`, then `y.equals(x)` must also be `true`. |
| **Transitive** | If `x.equals(y)` and `y.equals(z)` are both `true`, then `x.equals(z)` must be `true`. |
| **Consistent** | As long as information used in comparison does not change, repeated calls to `equals()` must return the same result. |
| **Null comparison** | For any non-null object, `x.equals(null)` must return `false`. |

A simple value example:

```java
import java.util.Objects;

final class CustomerId {
    private final String value;

    CustomerId(String value) {
        this.value = Objects.requireNonNull(value);
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        if (other == null || getClass() != other.getClass()) {
            return false;
        }
        CustomerId that = (CustomerId) other;
        return value.equals(that.value);
    }

    @Override
    public int hashCode() {
        return Objects.hash(value);
    }
}
```

Two distinct `new CustomerId("C-42")` objects are considered equal because they represent the same identifier value:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotSame;

CustomerId first = new CustomerId("C-42");
CustomerId second = new CustomerId("C-42");

assertNotSame(first, second); // Two distinct references.
assertEquals(first, second);  // Yet equal by value.
```

JUnit's `assertEquals` checks equality according to the type's `equals()` contract. `assertSame`/`assertNotSame` checks identity—whether two variables point to the exact same instance. These two concepts must not be conflated.

### Value Objects and Entities May Define Equality Differently

- **Value objects** are typically equal when their value components are equal. For example, `Money(1000, "VND")` can equal another `Money` instance holding the same amount and currency.
- **Entities** can use a stable identifier to recognize the same entity even when mutable state differs. For instance, two customer records sharing a customer ID can represent the same entity even after a name change.

Do not blindly include every field in `equals()`. Choose components reflecting the type's real equality semantics. If an entity compares all mutable fields, two instances representing the same entity can suddenly stop being equal after updating a name or address.

## 2. The `hashCode()` Contract

`hashCode()` provides an integer value used by hash-based structures such as `HashMap` and `HashSet` to bucket objects. Its primary rules:

1. If `x.equals(y)` is `true`, then `x.hashCode() == y.hashCode()` **must** be `true`.
2. If `x.equals(y)` is `false`, two objects **are allowed** to share the same hash code. Collisions are normal.
3. While information used by `equals()` does not change, `hashCode()` must remain consistent across calls.
4. Java does not require hash codes to be unique, does not require specific numerical values, and does not guarantee values stay identical across separate program runs.

Therefore, the standard implementation uses the **exact same set of fields** for both `equals()` and `hashCode()`:

```java
@Override
public boolean equals(Object other) {
    if (this == other) return true;
    if (!(other instanceof CustomerId that)) return false;
    return value.equals(that.value);
}

@Override
public int hashCode() {
    return Objects.hash(value);
}
```

The example above uses `instanceof` pattern matching from Java 16+. On older Java versions, use an explicit type check and cast like in Section 1's `CustomerId`. For `final` classes, checking `instanceof CustomerId` avoids inheritance symmetry issues.

### Why Must `equals` and `hashCode` Be Consistent?

If two equal objects produce different hash codes, they can land in different buckets in a `HashMap`. An inserted key may fail to be found using another key that is supposedly equal:

```java
Map<CustomerId, String> customers = new HashMap<>();
customers.put(new CustomerId("C-42"), "Lan");

String name = customers.get(new CustomerId("C-42"));
assertEquals("Lan", name);
```

To run this example, import `java.util.HashMap`, `java.util.Map`, and the JUnit assertion. The lookup works because of `CustomerId`'s `equals/hashCode` contract.

**Do not write tests asserting a specific magic hash code** like `assertEquals(12345, id.hashCode())` unless the hash algorithm itself is a specialized contract under test. Usually it suffices to verify consistency between equal instances.

## 3. Beware of Mutable Objects as Keys

An object used as a key in a `HashMap` or element in a `HashSet` should not mutate fields participating in `equals()`/`hashCode()` while stored in the collection.

For example:

```java
import java.util.HashSet;
import java.util.Objects;
import java.util.Set;

final class MutableAccountKey {
    private String accountId;

    MutableAccountKey(String accountId) {
        this.accountId = accountId;
    }

    void setAccountId(String accountId) {
        this.accountId = accountId;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof MutableAccountKey that)) return false;
        return Objects.equals(accountId, that.accountId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(accountId);
    }
}

Set<MutableAccountKey> keys = new HashSet<>();
MutableAccountKey key = new MutableAccountKey("A-1");
keys.add(key);

key.setAccountId("A-2"); // Mutating a hashCode field after insertion.

// No longer guaranteed to locate the element via the bucket chosen at insertion.
```

When adding the key, `HashSet` picks a bucket using the current hash code. After `accountId` changes, the new hash code may differ; the collection does not automatically relocate the element to a new bucket. As a result, `contains(key)` or `remove(key)` can fail to find it.

**Prevention:** use immutable keys, such as `record CustomerId(String value)` or classes with `final` fields; if an identifier must change, create a new key and update the collection explicitly.

## 4. The `toString()` Contract

`toString()` returns a human-readable string representation, typically for logging, debugging, and error messages:

```java
record PaymentReference(String orderId, String provider) {}

PaymentReference reference = new PaymentReference("O-42", "BANK");
System.out.println(reference);
```

A record automatically generates `toString()`, usually showing the type name and component values. However, do not assume every Java class shares a fixed `toString()` format.

Key rules to remember:

- `toString()` is not a serialization format. Do not persist it for parsing back or use it as an inter-system protocol.
- There is no guarantee the string stays identical across versions, refactors, compilers, or code-generation libraries.
- Avoid asserting the entire `toString()` string in business unit tests, unless that exact text format is a public contract under test (such as a statement or report formatter).
- Never include passwords, access tokens, sensitive payment details, or unnecessary personal data in `toString()`; logs may be stored and shared more broadly than expected.
- For object graphs with cyclic references or deeply nested collections, auto-generated `toString()` implementations can produce huge strings, consume excessive resources, or trigger infinite recursion if cycles are unhandled.

If you need a stable text format, define a dedicated API such as `toAuditLine()`, a serialization DTO, or a formatter with an explicit contract, and test that format intentionally.

## 5. Mockito Matches Objects Using `equals()`

When stubbing or verifying a method taking an object, Mockito typically matches arguments using `equals()`. For example:

```java
interface CustomerRepository {
    Optional<Customer> find(CustomerId id);
    void save(Customer customer);
}

CustomerRepository repository = mock(CustomerRepository.class);

CustomerId expectedId = new CustomerId("C-42");
when(repository.find(expectedId)).thenReturn(Optional.of(customer));

// A different CustomerId instance that is equal per equals() still matches.
Optional<Customer> result =
    repository.find(new CustomerId("C-42"));
```

Assume `Customer` and `customer` are declared in the fixture. The second call matches the stub because both `CustomerId`s are equal by value, not because they share the same reference.

Likewise, verification:

```java
verify(repository).save(expectedCustomer);
```

normally accepts a different actual instance if `expectedCustomer.equals(actualCustomer)` returns `true`. Thus, the quality of a DTO or domain object's `equals()` directly affects stubbing and verification.

### Complete Example: Stubbing by Value Object

```java
import java.util.Optional;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

record CustomerId(String value) {}
record Customer(String id, String name) {}

interface CustomerRepository {
    Optional<Customer> find(CustomerId id);
}

class CustomerLookupService {
    private final CustomerRepository repository;

    CustomerLookupService(CustomerRepository repository) {
        this.repository = repository;
    }

    Optional<Customer> find(String rawId) {
        return repository.find(new CustomerId(rawId));
    }
}

class CustomerLookupServiceTest {
    @Test
    void matchesEquivalentCustomerIdValue() {
        CustomerRepository repository = mock(CustomerRepository.class);
        Customer expected = new Customer("C-42", "Lan");

        when(repository.find(eq(new CustomerId("C-42"))))
            .thenReturn(Optional.of(expected));

        CustomerLookupService service =
            new CustomerLookupService(repository);

        assertEquals(Optional.of(expected), service.find("C-42"));
    }
}
```

A `record` auto-generates `equals()` and `hashCode()` from its components. Hence, `new CustomerId("C-42")` inside the SUT equals `new CustomerId("C-42")` in the stub. The test proves the service builds the right ID and returns the matching result.

## 6. Distinguishing `equals`-Based Matching From `same()`

Sometimes the requirement is not "an object with the same value," but "must pass **this exact instance**." Mockito provides `same(expected)` for identity matching:

```java
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.ArgumentMatchers.same;
import static org.mockito.Mockito.verify;

verify(repository).save(eq(expectedCustomer));   // Equal by equals().
verify(repository).save(same(expectedCustomer)); // Exact same instance.
```

These two lines are **alternatives** in separate tests; if the method is called only once, do not expect both verifications to match the same call in standard usage.

| Matcher | Condition | When to Use |
| --- | --- | --- |
| `eq(expected)` | Argument equals `expected` by equality | Contract cares about data/values |
| `same(expected)` | Argument is the exact same instance | Contract genuinely requires object identity |
| `argThat(predicate)` | Argument satisfies a custom predicate | Only certain fields or business rules matter |
| `any(Type.class)` | Argument is of the type and non-null in modern matchers | Contents are irrelevant to the scenario under test |
| `ArgumentCaptor<T>` | Captures the actual argument after invocation for assertions | Need to inspect multiple fields with clear failure messages |

Do not use `same` merely because a class lacks `equals()`. If data has value semantics, implement proper equality or use a matcher describing the contract. Using `same` will break tests whenever the SUT allocates a new instance with identical contents—even when that is completely valid.

## 7. When Any Argument Uses a Matcher, Every Argument Must Use a Matcher

Suppose a repository has a two-parameter method:

```java
interface PaymentRepository {
    PaymentResult find(String region, PaymentCommand command);
}
```

If you use `eq` for the object, use a matcher for the other parameter too:

```java
when(repository.find(
    eq("VN"),
    eq(expectedCommand)
)).thenReturn(result);
```

Do not mix literals and matchers in the same invocation:

```java
// Wrong: first argument is a literal, second is a matcher.
// when(repository.find("VN", eq(expectedCommand))).thenReturn(result);
```

If you want raw values for both parameters, omit matchers entirely:

```java
when(repository.find("VN", expectedCommand)).thenReturn(result);
```

In both valid forms, object matching relies on argument equality. `eq` clarifies matcher intent and allows mixing with `any`, `argThat`, or `same` on other parameters.

## 8. When to Use `ArgumentCaptor` Instead of `equals`?

If an object has many fields, yet only a few belong to the test's business contract, comparing the whole object can be too strict. Use `ArgumentCaptor` to capture the actual object and assert individual fields:

```java
record PaymentCommand(
    String orderId,
    long amountInCents,
    String currency,
    String correlationId
) {}

interface PaymentPort {
    void submit(PaymentCommand command);
}

final class PaymentService {
    private final PaymentPort port;

    PaymentService(PaymentPort port) {
        this.port = port;
    }

    void pay(String orderId, long amountInCents) {
        port.submit(new PaymentCommand(
            orderId, amountInCents, "VND", java.util.UUID.randomUUID().toString()
        ));
    }
}
```

The test protects only the three business fields:

```java
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

class PaymentServiceTest {
    @Test
    void submitsRequiredPaymentFields() {
        PaymentPort port = mock(PaymentPort.class);
        PaymentService service = new PaymentService(port);

        service.pay("O-42", 200_000L);

        ArgumentCaptor<PaymentCommand> captor =
            ArgumentCaptor.forClass(PaymentCommand.class);
        verify(port).submit(captor.capture());

        PaymentCommand actual = captor.getValue();
        assertEquals("O-42", actual.orderId());
        assertEquals(200_000L, actual.amountInCents());
        assertEquals("VND", actual.currency());
    }
}
```

Do not assert `correlationId` against a fixed string since it is randomly generated and outside the condition under test. If the contract requires a correlation ID to be present, explicitly assert `assertNotNull`/`assertFalse(isBlank())` rather than ignoring it completely.

### Comparing Options

| Verification Style | Strengths | Limitations |
| --- | --- | --- |
| `verify(port).submit(expected)` | Concise; ideal when object equality reflects the entire contract | Checks every field included in `equals()` |
| `verify(port).submit(eq(expected))` | Clear when combined with other matchers | Still relies on full-object `equals()` |
| `verify(port).submit(argThat(...))` | Checks only the fields selected in the predicate | Long predicates hurt readability; mismatch diagnostics are less specific |
| `ArgumentCaptor` + per-field assertions | Pinpoints which field failed; ignores out-of-scope metadata | More verbose; captures a reference rather than taking a snapshot |

**Rule:** a captor is not automatically better than `equals`. If the type is a small, immutable value object where every field matters, `eq(expected)` is very clear. If a DTO carries varying metadata or the test needs detailed per-field assertions, a captor fits better.

## 9. Mutable Objects and Equality-Based Stubbing

If a mutable object is passed as a stub argument and fields involved in `equals()` are modified afterward, matching may no longer behave as declared:

```java
final class MutableCommand {
    private String orderId;

    MutableCommand(String orderId) {
        this.orderId = orderId;
    }

    String orderId() {
        return orderId;
    }

    void setOrderId(String orderId) {
        this.orderId = orderId;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof MutableCommand that)) return false;
        return Objects.equals(orderId, that.orderId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(orderId);
    }
}
```

A test creating `expected` with `"O-1"`, stubbing with it, and then mutating `expected.orderId` to `"O-2"` shifts the equality condition away from the original intent. Likewise, a captor typically retains a **reference** to the passed object rather than snapshotting its state at call time.

Solutions:

1. Prefer immutable DTOs/value objects, such as `record`s or classes with `final` fields.
2. Never mutate an expected object after using it as a stub argument or hash collection key.
3. When you must verify exact state at call time, use `doAnswer` to copy the needed fields immediately when the mock receives the call.
4. When only certain conditions matter, use `argThat` with a pure predicate; never let a matcher mutate objects or test state.

## 10. `BigDecimal`, Arrays, and Non-Obvious Equality

Not every Java type follows the equality intuition a test author might expect.

### `BigDecimal`: `equals` Differs From `compareTo`

`BigDecimal.equals` checks both numeric value and scale:

```java
import java.math.BigDecimal;

BigDecimal a = new BigDecimal("10.0");
BigDecimal b = new BigDecimal("10.00");

assertFalse(a.equals(b));
assertEquals(0, a.compareTo(b));
```

Both numbers are numerically equal, yet `equals` returns `false` because their scales differ. If the business contract only cares about monetary value, decide whether to normalize scale or match with `compareTo(...) == 0`:

```java
when(pricePort.quote(argThat(amount ->
    amount != null && amount.compareTo(new BigDecimal("10.00")) == 0
))).thenReturn(new BigDecimal("9.00"));
```

This assumes `pricePort.quote(BigDecimal)` returning `BigDecimal`. When scale itself belongs to the contract (e.g., accounting formatting), `equals` may be more accurate. Choose based on domain semantics, not habit.

### Arrays: Do Not Use Array `equals` to Compare Contents

In Java, an array's `equals()` inherited from `Object` does not compare elements like `Arrays.equals(...)`:

```java
int[] first = {1, 2, 3};
int[] second = {1, 2, 3};

assertNotEquals(first, second);
assertTrue(java.util.Arrays.equals(first, second));
```

If a dependency accepts an array and the test needs to check contents, use `argThat(values -> Arrays.equals(values, expected))` or a captor with JUnit's `assertArrayEquals`. Never rely on default array equality to match contents.

## 11. How Does Mockito Handle `equals`, `hashCode`, and `toString` on Mocks?

These three `Object` methods serve special roles for Mockito itself:

- **`equals()` and `hashCode()`:** Mockito does not treat them like normal business methods for stubbing/verifying. The framework needs identity/internal rules to manage mocks and interactions. Do not write `when(mock.equals(...))` or `verify(mock).hashCode()` to test application logic.
- **`toString()`:** mocks typically produce descriptive type/object strings to aid logging and failure messages. String details are not a stable contract; do not assert exact `mock.toString()` text.
- **Domain methods:** `equals/hashCode/toString` of **real objects passed into mocks** still affect argument matching, collections, and diagnostics as usual.

Distinguish the two cases:

```java
CustomerId expected = new CustomerId("C-42");
when(repository.find(eq(expected))).thenReturn(Optional.empty());
```

Here Mockito compares actual `CustomerId` instances using `CustomerId`'s equality.

By contrast:

```java
PaymentRepository repository = mock(PaymentRepository.class);
```

`repository` is a mock. Avoid writing business tests around stubbing/verifying `repository.equals(...)` or asserting the exact string generated by `repository.toString()`.

If two mocks must be distinguished, use distinct references, variable names, or Mockito mock naming for diagnostics—never `toString()` as a business ID.

## 12. Implementing Equality With Inheritance and Code Generators

### Equality Between Superclass and Subclass

A superclass comparing via `instanceof` can break symmetry if a subclass extends equality with new fields. For example:

- `base.equals(child)` returns `true` because it checks only superclass fields.
- `child.equals(base)` returns `false` because the subclass also checks its own fields.

This violates symmetry. For value objects, safer options usually are:

1. Make value types `final` when inheritance is not needed.
2. Use `record` for simple, immutable value objects.
3. If equality across a hierarchy is truly required, explicitly design a type policy (such as `getClass()` or a well-defined cross-hierarchy equality strategy) and test all contract properties.

### Lombok and Auto-Generated Code

Annotations such as `@EqualsAndHashCode` or `@Data` can generate `equals/hashCode/toString`. This is convenient, yet you must audit which fields are included:

- Should mutable fields, caches, or metadata participate in equality?
- Could ORM relationships or lazy collections cause `equals` to hit the database or trigger infinite recursion?
- Are any sensitive fields accidentally exposed in `toString`?
- If two entities share an ID while differing in state, does all-fields equality match the domain?

Never assume "generated code is always business-correct." Generated code simply follows configuration; equality design remains a domain modeling decision.

## 13. Testing `equals`/`hashCode` Contracts Without Locking Implementation

For value objects, basic contract relationships can be verified with JUnit:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotEquals;

class CustomerIdEqualityTest {
    @Test
    void equalIdsHaveEqualHashCodes() {
        CustomerId first = new CustomerId("C-42");
        CustomerId second = new CustomerId("C-42");
        CustomerId other = new CustomerId("C-99");

        assertEquals(first, first); // Reflexive.
        assertEquals(first, second); // Equal by value.
        assertEquals(second, first); // Symmetric in this pair.
        assertEquals(first.hashCode(), second.hashCode());
        assertNotEquals(first, other);
    }
}
```

A thorough test can also check transitivity, consistency, and null comparison. Never assert **a specific hardcoded hash number**; check only the hash code invariant across equal objects.

For complex types or equality critical across many modules, a dedicated equality contract library (such as EqualsVerifier) can be used if the project accepts that dependency. Do not add a library just for a trivial value class; direct JUnit tests usually suffice.

## 14. Common Errors When Using Mockito With Object Equality

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Stub fails to match even though two DTOs "look identical" | DTO did not override `equals` or equality fields differ | Check domain equality; use a record/value object or contract-based `argThat` |
| `verify(mock).save(expected)` fails | Actual argument is not equal to expected per `equals` | Use a captor to inspect actual data and assert per field |
| Equal keys cannot be found in `HashMap` | `equals` and `hashCode` are inconsistent or key was mutated | Use immutable keys and the same fields in both methods |
| Test fails when correlation ID or timestamp changes | Assertion compares entire DTO containing varying metadata | Use a captor and assert the subset of business fields |
| `BigDecimal("1.0")` does not match `BigDecimal("1.00")` | `BigDecimal.equals` checks scale | Normalize scale or compare with `compareTo` if domain permits |
| Arrays have identical contents, yet matcher fails | Array `Object.equals` compares identity | Use `Arrays.equals` or `assertArrayEquals` |
| `same(expected)` fails despite matching data | Matcher requires the exact same instance | Use `eq(expected)` when value equality is the contract |
| Assertions on `toString()` break after refactoring | Test relies on an unstable debug format | Assert fields or outputs with explicit contracts |
| Logs or test reports leak sensitive data | `toString` prints every field into the string | Mask or omit sensitive fields from string representation |
| Trying to stub `mock.equals(...)` or verify `hashCode()` | Mockito handles Object methods specially | Test equality on real domain objects, not mocks |

## 15. Workflow for Choosing Argument Matching in Tests

1. **Identify what is being compared:** is it a mock, domain object, DTO, or value object?
2. **Clarify the type's equality:** should two distinct instances with identical data be considered equal?
3. **Check `equals/hashCode`:** if objects serve as arguments or keys, both methods must be consistent and cover domain-appropriate fields.
4. **Pick a matcher:** `eq` for values, `same` for identity, `argThat` for predicates, `any` when contents are irrelevant.
5. **Choose a captor when inspection is needed:** verify the call, capture the argument, and assert the relevant fields.
6. **Keep objects stable:** avoid mutating expected objects after stubbing; prefer immutable DTOs/value objects.
7. **Never treat `toString` as a protocol:** assert text only when formatting is the public output under test.
8. **Avoid over-verification:** do not verify `equals/hashCode/toString` on mocks or non-contractual details.

### Self-Check Questions

**Question 1.** If `a.equals(b)` is `true` yet `a.hashCode()` differs from `b.hashCode()`, what can go wrong?

**Answer:** `HashMap`/`HashSet` can place the two objects in different buckets and fail to find a key via an equivalent instance. This violates the `equals/hashCode` contract.

**Question 2.** Does `verify(repository).save(expected)` require the argument to be the exact same `expected` instance?

**Answer:** No. Mockito normally compares via `equals`. If the contract requires the exact same reference, use `same(expected)`.

**Question 3.** When should you use `ArgumentCaptor` instead of `eq(expected)`?

**Answer:** When an object has many fields yet the test only protects a subset of business fields, or when per-field assertions give clearer failure diagnostics.

**Question 4.** Are two `BigDecimal` values with the same numeric value but different scales guaranteed to return `true` from `equals`?

**Answer:** No. `equals` accounts for scale; `compareTo` returns 0 when numeric values match.

**Question 5.** Should unit tests assert exact `mock.toString()` output?

**Answer:** No. That is diagnostic information supplied by Mockito, not a stable business contract.

**Question 6.** Does a captor automatically snapshot an object at the moment the mock is called?

**Answer:** No. It usually keeps a reference to the passed object. If a mutable object changes after invocation, values read from the captor may reflect the new state. Use immutable DTOs or snapshot fields via `doAnswer` if needed.

**Remember:** `equals()` defines whether two objects are equal by value; `hashCode()` must stay consistent with equality so collections work properly; `toString()` primarily serves human readers and diagnostics. Mockito typically relies on equality for argument matching, so pick `eq`, `same`, `argThat`, or `ArgumentCaptor` based on the actual contract under test. Favor immutable value objects, avoid arbitrary assertions on hash codes or `toString()`, and verify only the business fields that matter so Java unit tests stay clear, reliable, and resilient to refactoring.
