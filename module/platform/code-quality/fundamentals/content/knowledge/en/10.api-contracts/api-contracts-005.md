# Conventions for null, Optional, and Empty Collections

One customer-lookup method returns `null`. An order-lookup method returns an empty list. Another method returns `Optional<Customer>`. All three can represent not finding data, yet each forces callers to handle it differently. Without consistent project conventions, seemingly simple lines of code can lead to `NullPointerException`, swallowed system errors, or misinterpretation of business data.

In the **API Contracts** chapter of the `CODE_QUALITY_FUNDAMENTALS` module, code quality ties closely to code being **reliable, understandable, and easy to change**. A good API contract answers clearly: which data may be absent, what absence means, when it is an error, and what callers must check. `null`, `Optional`, and empty collections are all valid tools, but they do not carry the same meaning.

After this lesson, you will be able to:

- Distinguish "no single result," "zero elements," "not yet provided," and "unable to retrieve due to error."
- Choose suitable return types among `T`, `Optional<T>`, `List<T>`, `Map<K, V>`, and dedicated domain result types.
- Define clearly when parameters, collection elements, and return values are permitted to be `null`.
- Use `Optional` properly with `ofNullable`, `map`, `flatMap`, `orElse`, and `orElseGet`.
- Design empty collections, modification rights, and data copies according to the contract.
- Write tests for absence, error, empty-data, and API-change compatibility branches.

## 1. An API Contract Must Clarify What "Absent" Means

Compare four situations in a sales system:

1. No customer found with ID `C-123`.
2. Customer `C-123` exists but has no orders yet.
3. The system has not yet executed the step to fetch order history.
4. The order history database is down and cannot return results.

These four situations are distinct:

| Situation | Meaning | Typically Appropriate Representation |
| --- | --- | --- |
| Look up one customer by ID and none exists | No matching entity | `Optional<Customer>.empty()` on lookup APIs |
| Find orders for a customer and there are 0 orders | Query succeeded, 0 elements | Empty `List<Order>` |
| Query has not run yet | Result is not yet determined | Unloaded state, dedicated result type, or async execution mechanism |
| Query failed due to error | Actual outcome unknown | Explicit exception or error type; never pretend by returning an empty list |

If every case turns into `null`, callers are forced to guess the cause. If a database error is converted to `List.of()`, the UI might display "Customer has no orders" even though the data could not be retrieved.

**Principle:** before choosing a return type, distinguish **a valid but absent result** from **inability to perform the operation**. That is a business difference, not merely a syntactic difference.

## 2. Why Does `null` Easily Create Implicit Contracts?

`null` is a special reference-type value in Java representing the absence of a referenced object at that location. By itself, it does not say "not found," "not entered," "deleted," or "errored."

Example of an underspecified API:

```java
Customer findCustomer(String customerId);
```

A caller might write:

```java
String name = repository.findCustomer("C-123").name();
```

If the method returns `null` when not found, `name()` causes a `NullPointerException`. Callers have to read documentation or implementation code to know whether they must check for `null`.

Having `null` in an API also forces call sites to add defensive logic, typically:

```java
Customer customer = repository.findCustomer("C-123");
if (customer != null) {
    showCustomer(customer);
}
```

This pattern is fine when **the contract clearly specifies** that the value can be null. The problem is lacking consistent conventions, causing callers to forget checks or guess meanings.

### `null` Still Has Legitimate Uses

There is no need to ban `null` outright. It can appear at boundaries with legacy libraries, JavaBeans, JDBC, JSON, or frameworks whose contracts permit it. An optional parameter in an external API can also use `null` under a defined convention.

However, in APIs your team designs, ask yourself: **can callers tell whether absence is possible directly from the signature, return type, or docs at the call site?** If not, consider a more explicit model.

In Java, `Objects.requireNonNull(value, "value")` helps reject forbidden `null` inputs right at the boundary, rather than letting failures surface far from where the data entered.

## 3. Choosing `T`, `Optional<T>`, or Collections Based on Result Cardinality

A helpful classification is checking **how many values** an operation can return:

| Return Type | Typical Contract Meaning | Example |
| --- | --- | --- |
| `Customer` | Must have exactly one object on normal return | Creating a customer succeeds |
| `Optional<Customer>` | May have 0 or 1 object | Lookup by ID |
| `List<Order>` | May have 0, 1, or many elements | Listing orders |
| `Map<String, Price>` | May have 0 or many key–value pairs | Price table by product code |
| Dedicated result type | More states to distinguish than present/absent | Loaded, not loaded, unauthorized, transient error |

This rule is a starting point, not an absolute law. For example, `Optional<List<Order>>` sometimes makes sense if "list does not exist yet" truly differs from "list exists but is empty." Yet if a method always runs a query and returns 0 or more results, `List<Order>` is usually simpler and clearer.

### Signatures for Two Different Questions

```java
interface CustomerRepository {
    Optional<Customer> findById(CustomerId id);

    List<Customer> findByCity(String city);
}
```

`findById` returns 0 or 1 customer. `findByCity` can find 0, 1, or many people. Callers are guided directly by the types:

```java
Optional<Customer> maybeCustomer = repository.findById(id);

List<Customer> customersInCity = repository.findByCity("Da Nang");
for (Customer customer : customersInCity) {
    showCustomer(customer);
}
```

The `for` loop executes 0 times when the list is empty, with no prior null check needed. Meanwhile, `Optional` prompts callers to consider the absence case before accessing the object.

## 4. Java Example: Consistent Contracts in a Repository

Suppose Java 17 is used with simple customer data:

```java
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

record CustomerId(String value) {
    CustomerId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Customer ID is required");
        }
    }
}

record Customer(CustomerId id, String name, String city) {
    Customer {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(name, "name");
        Objects.requireNonNull(city, "city");
    }
}

interface CustomerRepository {
    Optional<Customer> findById(CustomerId id);
    List<Customer> findByCity(String city);
}

final class InMemoryCustomerRepository implements CustomerRepository {
    private final Map<CustomerId, Customer> customers;

    InMemoryCustomerRepository(Map<CustomerId, Customer> customers) {
        this.customers = Map.copyOf(customers);
    }

    @Override
    public Optional<Customer> findById(CustomerId id) {
        Objects.requireNonNull(id, "id");
        return Optional.ofNullable(customers.get(id));
    }

    @Override
    public List<Customer> findByCity(String city) {
        Objects.requireNonNull(city, "city");
        return customers.values().stream()
                .filter(customer -> customer.city().equals(city))
                .toList();
    }
}
```

Contract of this example:

- `findById` **never returns null**: if no matching ID exists, it returns `Optional.empty()`.
- `findByCity` **never returns null**: if no customer lives in that city, it returns an empty `List`.
- Parameters `id` and `city` must not be null; `Objects.requireNonNull` rejects early with a `NullPointerException` identifying the parameter.
- `Map.copyOf` creates a map unmodifiable via the Map API and rejects null keys/values; the records in this example forbid null component fields.
- `Stream.toList()` in Java 17 returns a list unmodifiable via operations like `add`; the `List` may be empty.

The example illustrates an **in-memory** contract. A real repository also needs to handle connection errors, timeouts, pagination, and data consistency. If the database fails, it must not silently turn the error into `Optional.empty()` or `List.of()`, because callers would then be unable to distinguish "no data" from "could not fetch data."

## 5. `Optional`: Absence Is a Valid Branch of the Result

`Optional<T>` is a container that can hold **one non-null object** or hold no value. It is especially useful for 0-or-1 lookup patterns:

```java
Optional<Customer> customer = repository.findById(customerId);
```

What matters is not "wrapping a value for the sake of it," but **making the absence case visible** in the signature.

### Ways to Create `Optional`

```java
Optional<String> name = Optional.of("Mai");       // Has value.
Optional<String> missing = Optional.empty();       // No value.
Optional<String> fromApi = Optional.ofNullable(rawName);
```

- `Optional.of(value)` requires `value` to be non-null; passing null causes `NullPointerException`.
- `Optional.ofNullable(value)` returns `Optional.empty()` when `value == null`.
- `Optional.empty()` intentionally represents the absence of a value.

Never write a method declared to return `Optional<Customer>` that sometimes `return null`. Doing so breaks the very contract `Optional` exists to express:

```java
// Contract violation: Optional return value can still be null.
Optional<Customer> findById(CustomerId id) {
    return null;
}
```

Callers can hit a `NullPointerException` right at `findById(id).map(...)`, even when trusting that absence is represented by `Optional.empty()`.

### Using `Optional` According to the Caller's Intent

When absence is normal, you can use:

```java
repository.findById(id)
        .ifPresent(this::showCustomer);
```

When a default value is needed:

```java
String displayName = repository.findById(id)
        .map(Customer::name)
        .orElse("Unknown customer");
```

When the object is required:

```java
Customer customer = repository.findById(id)
        .orElseThrow(() -> new IllegalArgumentException(
                "Customer not found: " + id.value()));
```

The last example shows that **caller policy** decides whether "not found" is an error in the current context. The repository layer describes the fact of "0 or 1 result"; the business layer decides whether to reject the operation when no result exists.

Do not call `optional.get()` without ensuring a value is present; when empty, `get()` throws `NoSuchElementException`. In most cases, `map`, `ifPresent`, `orElse`, `orElseGet`, or `orElseThrow` expresses intent more clearly.

## 6. `map`, `flatMap`, and Common Pitfalls When Handling `Optional`

Suppose `Customer` has a non-null name that needs converting to uppercase:

```java
Optional<String> upperName = repository.findById(id)
        .map(Customer::name)
        .map(String::toUpperCase);
```

If no customer is found, the final result is `Optional.empty()`; the transformations do not run. If `map` returns null, `Optional.map` converts that result into `Optional.empty()` per Java's contract. Therefore, **do not rely on a mapper returning null to signal a system error**: the error can be mistaken for normal absence.

When a transforming function **already returns an `Optional`**, use `flatMap` to avoid nested containers:

```java
Optional<String> preferredName(Customer customer) {
    String name = customer.name().trim();
    return name.isEmpty() ? Optional.empty() : Optional.of(name);
}

Optional<String> name = repository.findById(id)
        .flatMap(this::preferredName);
```

`map(this::preferredName)` would produce `Optional<Optional<String>>`. `flatMap` flattens the two absence steps into a single `Optional<String>`.

Note: with `flatMap`, the mapping function must **return a non-null `Optional`**. If the mapper returns null, the method throws `NullPointerException`. Explicit representation of absence avoids implicit conventions between functions.

### `orElse` Differs From `orElseGet` in When the Default Is Evaluated

```java
Customer customer = repository.findById(id)
        .orElse(createGuestCustomer());
```

The argument `createGuestCustomer()` **is evaluated before** `orElse` runs, even when the customer was found. If creating a guest customer consumes resources or has side effects, the outcome can be surprising.

When you want to create the default only if actually empty:

```java
Customer customer = repository.findById(id)
        .orElseGet(this::createGuestCustomer);
```

`orElseGet` accepts a `Supplier` and invokes it only when no value is present. Both options yield the same data when the default is a cheap constant, yet **differ in evaluation timing and computational cost**.

## 7. `Optional` Has Limits: Do Not Use It to Hide Errors and Distinct States

`Optional.empty()` only expresses "no value"; it does not state the reason. Consider three outcomes of a shipping-quote request:

- Not computed yet because the user has not entered an address.
- Address is outside supported regions.
- Carrier service is currently failing.

If all three become `Optional.empty()`, the UI cannot tell whether to ask for an address, report unsupported region, or suggest retrying.

You can use a dedicated result type when these states are part of the contract:

```java
sealed interface QuoteResult
        permits QuoteAvailable, AddressRequired, UnsupportedRegion {}

record QuoteAvailable(long feeVnd) implements QuoteResult {
    QuoteAvailable {
        if (feeVnd < 0) {
            throw new IllegalArgumentException("Fee cannot be negative");
        }
    }
}

record AddressRequired() implements QuoteResult {}

record UnsupportedRegion(String region) implements QuoteResult {
    UnsupportedRegion {
        if (region == null || region.isBlank()) {
            throw new IllegalArgumentException("Region is required");
        }
    }
}
```

Callers can distinguish the three business outcomes. An infrastructure failure like a timeout can be reported via an exception or a dedicated error variant if the contract requires result-type recovery. **Never substitute `QuoteAvailable(0)` for a network error**: a fee of 0 can be a real quote, completely different from failing to retrieve a quote.

Nor do you need a sealed hierarchy for every simple operation. If there is only "found / not found," `Optional<T>` is already concise and sufficiently expressive.

## 8. Why Are Empty Collections Usually Better Than `null`?

An API returning multiple elements should allow callers to iterate directly over the result:

```java
List<Order> orders = orderRepository.findByCustomer(customerId);

for (Order order : orders) {
    render(order);
}
```

When there are no orders, `orders` is an empty list; the loop naturally executes 0 times. If the API returned `null`, every caller would have to check first:

```java
if (orders != null) {
    for (Order order : orders) {
        render(order);
    }
}
```

Repeated null checks lengthen code and open the door to forgotten checks. They also turn `null` into a state that most callers do not need to distinguish from zero elements.

A useful contract for methods returning multiple results:

> Return a non-null collection. If the query succeeds with zero elements, return an empty collection. If the query cannot be executed, report an error per a separate contract.

### Is `Optional<List<T>>` Necessary?

For a method like `findOrdersByCustomer` that always performs a query, `Optional<List<Order>>` usually adds an unnecessary branch:

```java
Optional<List<Order>> findOrdersByCustomer(CustomerId id);
```

Callers must ask both "is there a list?" and "does the list have elements?", whereas an empty list already accurately represents zero orders.

However, `Optional<List<Order>>` can make sense when **there truly are two states to distinguish**: not yet queried versus queried and empty. Document that meaning clearly; for long-lived public APIs, explicit state types like `NotLoaded`/`Loaded(List<Order>)` can express this more clearly.

A decision tree for choosing return types:

```text
How many elements does a successful result have?
        |
        +-- Exactly 1 -----------> T (or error if impossible)
        |
        +-- 0 or 1 --------------> Optional<T>
        |
        +-- 0 to many -----------> Non-null Collection<T>
        |
        +-- Multiple states
            beyond count --------> Explicit domain result type
```

## 9. Empty Collections: Same Contents, Different Mutability Contracts

In Java, several ways of creating an empty list share the same contents yet have different behaviors:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> a = List.of();
List<String> b = Collections.emptyList();
List<String> c = new ArrayList<>();
```

| Creation Method | Can Elements Be Added via List API? | Suitable When |
| --- | --- | --- |
| `List.of()` | No | Returning an empty result callers may not modify |
| `Collections.emptyList()` | No | Returning an empty collection, supporting older Java APIs |
| `new ArrayList<>()` | Yes | Callers need to actively build or modify the list |

`List.of()` and `Collections.emptyList()` create unmodifiable empty lists; an `add` call throws `UnsupportedOperationException`. `new ArrayList<>()` is a mutable list. If an API does not let callers modify internal data, returning an unmodifiable list is usually the safer choice.

### Avoid Letting Callers Mutate the Owner's State

Consider a class holding a list of orders:

```java
final class OrderHistory {
    private final List<Order> orders = new ArrayList<>();

    List<Order> getOrders() {
        return orders; // Leaks mutable internal list.
    }
}
```

Callers could call `getOrders().clear()` and wipe data inside the object without going through business rules. If you only want to provide a snapshot of the list:

```java
final class OrderHistory {
    private final List<Order> orders = new ArrayList<>();

    List<Order> getOrders() {
        return List.copyOf(orders);
    }
}
```

`List.copyOf` returns a list unmodifiable via its API and removes the caller's ability to alter the source list's structure through the returned result. It also **rejects null elements**. This is a shallow copy: if the `Order` objects themselves have mutable state, callers can still mutate individual objects inside if their API permits it.

If the contract needs a **live view** reflecting changes in the original list, or callers are allowed to modify it, that is a different design and must be documented. Never assume "List is mutable" or "List is always immutable" solely from the `List<T>` type.

## 10. Collections Containing `null`: An Easily Forgotten Boundary

Returning a non-null list **does not mean its elements are all non-null**:

```java
List<String> names = new ArrayList<>();
names.add("An");
names.add(null);
```

A caller:

```java
for (String name : names) {
    System.out.println(name.toUpperCase());
}
```

will hit a `NullPointerException` on the null element.

The contract must distinguish two levels:

1. **Can the collection itself be null?**
2. **Can elements inside the collection be null?**

If the list forbids null elements, enforce the rule where the data is built, such as using `List.of` or `List.copyOf`, both of which reject null elements. If nullable elements truly have meaning, clarify how callers handle them or consider an element type representing absence.

Similarly, `Map<K,V>` needs conventions for null keys and values. `Map.of` and `Map.copyOf` reject null keys/values. Do not assume every `Map` shares those rules: `HashMap` can contain null keys and values.

### `Map.get` and the Ambiguity Between Missing Keys and Null Values

`Map.get(key)` returns null when there is no mapping, yet in maps permitting null values, it also returns null when the key **exists and is mapped to null**:

```java
Map<String, String> profile = new java.util.HashMap<>();
profile.put("phone", null);

System.out.println(profile.get("phone")); // null
System.out.println(profile.get("email")); // null
```

If you need to distinguish them, use `containsKey`:

```java
boolean phoneProvided = profile.containsKey("phone"); // true
boolean emailProvided = profile.containsKey("email"); // false
```

Additionally, `Map.getOrDefault` only uses the default value when the key **has no mapping**; if the key is present and mapped to null, it can return null. When a project forbids null values, avoid introducing this ambiguity into data structures in the first place.

## 11. Null Conventions for Input Parameters

Whether a parameter may be null should be part of the API. Compare:

```java
void updatePhone(CustomerId id, String phone);
```

If `phone == null`, what does the API intend to do?

- Clear the existing phone number?
- Leave this field unchanged?
- Return an input error?
- Set the phone number to an unknown state?

Four different behaviors should not be collapsed into an implicit convention. An API can separate operations:

```java
void changePhone(CustomerId id, String newPhone);
void clearPhone(CustomerId id);
```

The `clearPhone` signature directly expresses the intent to delete; `changePhone` can require `newPhone` to be non-null and match business formatting.

When an API needs to combine operations, you can define a type representing the action rather than using `null` to mean both "keep" and "clear":

```java
sealed interface PhoneChange
        permits KeepPhone, ClearPhone, SetPhone {}

record KeepPhone() implements PhoneChange {}

record ClearPhone() implements PhoneChange {}

record SetPhone(String value) implements PhoneChange {
    SetPhone {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Phone is required");
        }
    }
}
```

Now `KeepPhone`, `ClearPhone`, and `SetPhone` are three type-distinguishable requests. This structure makes sense if distinguishing three states is a genuine requirement; for an API that only changes a phone number simply, two clearly named methods may be easier to understand.

### Should `Optional` Be Used as a Parameter?

You can write `updatePhone(id, Optional<String> phone)`, yet callers have to wrap `Optional` at every call site, and the `Optional`-typed parameter itself can still be passed `null`. By common Java practice, `Optional` fits best for **0-or-1 return values**; for parameters, overloads, clearly named methods, or dedicated request types are usually easier to use.

That is a design guideline, not a language rule. If an API establishes a clear benefit to using `Optional` as a parameter, it must still document that the `Optional` itself cannot be null and what `Optional.empty()` means.

## 12. Nullable Annotations, Documentation, and Boundary Checks

Java's standard type system does not distinguish `String` from "guaranteed non-null `String`" at the language level. Static analysis tools can use nullability annotations, though **annotation names and enforcement levels depend on the library/tool**.

Example documenting intent at the documentation level:

```java
/**
 * Finds a customer by ID.
 *
 * @param id non-null customer ID
 * @return non-null Optional; empty when no customer matches
 * @throws NullPointerException if id is null
 */
Optional<Customer> findById(CustomerId id);
```

A project may adopt an annotation system like `@Nullable`, `@NonNull`, or equivalent tools for static checking. But do not assume adding an annotation makes the JVM block null at runtime. To guard boundaries at runtime, use intentional validation with appropriate messages.

### Fail Fast in the Right Place

```java
Customer getRequiredCustomer(CustomerId id) {
    Objects.requireNonNull(id, "id");
    return repository.findById(id)
            .orElseThrow(() -> new IllegalArgumentException(
                    "Customer does not exist: " + id.value()));
}
```

This example distinguishes two kinds of failure:

- `id == null`: violates the API's precondition, rejected immediately.
- `id` is valid yet no customer is found: fails the business requirement "customer must exist."

In a web system, the HTTP layer can translate the second case into an appropriate response, such as 404 depending on policy and security requirements. Avoid letting every layer guess and turn every error into `null`.

If a nullable field is valid, document its meaning and test that branch; "fail fast" does not mean forbidding all absent values.

## 13. JSON and HTTP Boundaries: Omitted Fields Differ From Null Fields and Empty Arrays

Contracts for returning Java objects and contracts for JSON/HTTP can follow different conventions. Consider three JSON payloads:

```json
{}
```

```json
{"phone": null}
```

```json
{"phone": ""}
```

For partial update requests (`PATCH`), many APIs need to distinguish:

- Field `phone` omitted: keep current value.
- `"phone": null`: request deletion, if the contract allows it.
- `"phone": ""`: empty string; may be rejected or carry a specific meaning.

Do not assume every deserialization library preserves these three meanings automatically. A DTO with just `String phone` can make both "omitted field" and "null field" become Java `null`, unless configured or modeled with explicit presence state.

In JSON, `[]` also differs from `null`:

```json
{"orders": []}
```

represents a list with 0 elements, whereas:

```json
{"orders": null}
```

does not by itself state whether the list was queried or not. The API contract must choose a consistent meaning, while also specifying when a field may be omitted altogether.

### Common HTTP Examples

- `GET /customers/C-123` not found: commonly returns 404 under resource contracts.
- `GET /customers?city=Hue` query succeeded with no matches: commonly returns 200 with `[]`.
- Query failed because backend service is unavailable: report an appropriate error; do not return 200 with `[]` to pretend there is no data.

These are common design conventions, **not** the single mandatory HTTP outcome for every system. OpenAPI/schema documentation and contract tests must align with API consumers.

## 14. Testing Contracts for Absence, Emptiness, and Errors

An API can work properly when data is present yet fail when data is absent. Therefore, special branches must be tested:

| Situation | Expected Contract |
| --- | --- |
| Look up existing ID | `Optional.of(customer)` |
| Look up non-existent ID | `Optional.empty()`; not null |
| Query list with elements | Collection containing valid elements |
| Query list with no elements | Empty collection; not null |
| Pass null parameter where forbidden | Rejected immediately, defined error |
| Result contains null element where forbidden | Blocked before returning or when building the collection |
| Broken backend | Signals error; does not pretend empty result |
| Caller attempts to mutate read-only list | Does not alter owner's data |

JUnit 5 example testing the in-memory repository from section 4:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import java.util.List;
import java.util.Map;

class CustomerRepositoryContractTest {
    private final CustomerId knownId = new CustomerId("C-1");
    private final Customer known =
            new Customer(knownId, "Lan", "Hanoi");

    private final CustomerRepository repository =
            new InMemoryCustomerRepository(Map.of(knownId, known));

    @Test
    void returnsEmptyOptionalForUnknownId() {
        assertTrue(repository.findById(
                new CustomerId("missing")).isEmpty());
    }

    @Test
    void returnsNonNullEmptyListWhenNoCustomerMatches() {
        List<Customer> result = repository.findByCity("Hue");
        assertNotNull(result);
        assertTrue(result.isEmpty());
    }

    @Test
    void rejectsNullInput() {
        assertThrows(NullPointerException.class,
                () -> repository.findById(null));
    }

    @Test
    void returnedListIsNotModifiable() {
        List<Customer> result = repository.findByCity("Hanoi");
        assertThrows(UnsupportedOperationException.class,
                () -> result.add(known));
    }
}
```

These tests verify several observable contracts: absence, emptiness, preconditions, and collection mutability. This example does not simulate a database outage; for repositories using real I/O, integration tests or error-boundary tests are needed to confirm backend failures are properly reported.

Do not merely test `result != null`. An `Optional.empty()` may be right, and `List.of()` may be right, yet the exact semantics for each method must be verified.

## 15. Changing APIs: Preserving Compatibility and Avoiding Semantic Drift

Suppose the legacy method is:

```java
Customer findById(CustomerId id); // Returns null if not found.
```

You want to change it to:

```java
Optional<Customer> findById(CustomerId id);
```

This is a **source signature change**: call sites assigning the result to `Customer` will no longer compile. In published Java libraries, changing a method's return type can also break binary compatibility with compiled client code, because the bytecode method descriptor includes the return type.

A controlled migration approach is to add a clearly named new API, then move call sites on a plan:

```java
Optional<Customer> findOptionalById(CustomerId id) {
    return Optional.ofNullable(findLegacyById(id));
}

/** @deprecated Use findOptionalById instead. */
@Deprecated
Customer findLegacyById(CustomerId id) {
    // Legacy behavior: null when absent.
    return legacyLookup(id);
}
```

This snippet illustrates a **transition layer**: preserve old behavior and migrate call sites gradually. In a real implementation, `legacyLookup` and adapters must be clearly defined; avoid creating a circular call between the two methods. Once clients have migrated, removal of the old API can be scheduled per versioning policy.

For collection-returning APIs, switching from `null` to empty makes callers simpler yet **can still alter behavior** for clients that used `null` to represent "not loaded." Before changing, verify why `null` existed and introduce an explicit state if needed.

### Contracts Should Stay Consistent Across Layers

If the repository returns `Optional.empty()` for "not found," the service returns 404 for a required-data operation, and the controller returns JSON `null` in another context, those translations can make sense when each layer has a clear contract.

Danger arises when the same meaning gets arbitrarily converted, such as an SQL error into empty, empty into a shipping fee of 0, and 0 into a "free shipping" message. At each boundary, verify whether the translation preserves the essential business information.

## 16. Common Mistakes

**Returning null from a method declared `Optional<T>`.** This breaks the contract and causes failures at call sites.

**Using `Optional.of(value)` when `value` can be null.** It will throw `NullPointerException`; use `ofNullable` if null genuinely means no result.

**Calling `get()` unconditionally on an Optional.** When empty it throws `NoSuchElementException`; prefer handling styles that express intent clearly.

**Overusing `Optional<List<T>>`.** If the query completed and simply has 0..n elements, an empty collection usually expresses that completely.

**Returning `null` instead of an empty collection.** This forces every caller to add a check branch, unless null carries a distinct, clearly defined meaning.

**Returning internal mutable collections.** Callers can mutate the owner's state without passing business checks.

**Allowing null elements without documenting it.** A non-null collection can still contain null and crash during iteration.

**Using `Optional.empty()` or `List.of()` to mask errors.** Legitimately not found differs from unable to retrieve; preserve error information.

**Using null to combine "omitted" and "clear."** For partial updates, distinguish an absent field from an explicitly sent null if business logic requires it.

**Believing Optional or annotations automatically enforce data consistency.** They do not replace transactions, concurrency control, business validation, or cross-system error contracts.

## 17. Practice Scenarios

### Scenario A: Order History List

An API returns `null` when a customer has bought nothing, and `List<Order>` when they have orders. The UI checks for `null` to display "No orders yet."

Would you change the contract to always return non-null `List<Order>`, or keep `null` with a dedicated meaning? Describe what must change, tests for empty lists, and how to distinguish a failed database query.

### Scenario B: Looking Up a Phone Number

`findPhone(CustomerId id)` can encounter three cases: has a number, customer exists without a number, and customer does not exist.

Does `Optional<String>` convey enough information if callers must distinguish the last two cases? Propose a result type or a two-step lookup, and state the risks of using `null` for both.

### Scenario C: Profile Sync

A JSON request sends `{"phone": null}` to clear the phone number; omitting the `phone` field keeps it unchanged. Yet the DTO uses `String phone`, so both requests become `null`.

Identify what information was lost during deserialization. Propose how to preserve present/absent state and test empty JSON, null field, and string field cases.

### Scenario D: Unmodifiable Lists

A method directly returns its internal `ArrayList<Order>`. A client calls `clear()` to reset display data and inadvertently deletes history inside the service.

Propose a suitable return approach and explain the limits of shallow copying if `Order` is a mutable object.

### Scenario E: Errors Hidden Under Empty Results

A repository catches all `SQLException`s and returns `Optional.empty()`. Consequently, the controller rarely returns errors, yet many customers are shown as "does not exist" when the database loses connection.

Identify the violated contract, how to distinguish not-found from infrastructure errors, and tests to add.

## 18. Key Takeaways

A good convention helps API consumers tell **whether data is present**, **how many elements there are**, **why an operation failed**, and **who is permitted to modify the result**.

- `T` usually fits when a successful operation always yields one value.
- `Optional<T>` fits when 0 or 1 result is a valid situation; the `Optional` itself must never be null.
- Collections should normally be non-null and return empty when a query succeeds with 0 elements.
- Clarify whether the collection can be null, whether elements can be null, and whether the collection is modifiable.
- `null` can be a valid convention at certain boundaries, yet must have clear meaning; avoid using it to conflate missing data, unloaded state, and errors.
- `Optional.empty()` and empty collections must not be used to hide retrieval errors.
- Distinct business states need distinguishable types, contracts, or protocols; especially with `PATCH` and distributed systems.
- When changing APIs, check call sites and client behavior before removing legacy conventions.

Understandable and reliable source code begins with a small commitment: **callers know for sure what a return type means and how to handle absence**.
