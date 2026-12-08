# Distinguishing Null, Missing Data, and Errors

> **Chapter:** Data and State  
> **Module:** Code Quality Fundamentals (`CODE_QUALITY_FUNDAMENTALS`) — understanding the properties that determine whether source code is reliable, understandable, and easy to change.

## Learning Objectives

After this lesson, you can:

1. Distinguish **`null`**, **unprovided values**, **data not found**, **empty values**, **not yet loaded**, and **operation failure**.
2. Explain why using the same `null` value to represent multiple states reduces correctness, readability, and reliability.
3. Choose the right Java contract: non-null types, `Optional<T>`, exceptions, or explicit multi-state result types.
4. Recognize the difference between an **absent** property and a property with **JSON `null`** when handling partial updates.
5. Avoid common pitfalls with `Map.get()`, SQL `NULL`, default values, caches, and external service calls.
6. Design tests for each data state, including infrastructure failures and business boundaries.

## 1. One Word "Nothing" Can Hide Many States

Suppose a service receives a request to read a customer profile:

- No customer with ID `123` exists in the database.
- Customer `123` exists, but has not set a nickname yet.
- The profile is currently being loaded from another service.
- The query timed out, so it is unknown whether the customer exists.
- The API receives an update command, but the client omitted the `nickname` field.
- The client sent the `nickname` field with value `null` to clear the nickname.

All six situations could be collapsed into a single `null` result, yet their proper handling differs completely. If collapsed:

- "Not found" might turn into "unauthorized," "operation failed," or "create new."
- A timeout might be mistaken for a non-existent customer and overwrite data.
- An update request omitting a field might accidentally erase the stored value.
- The UI might display "no data yet" when the system is actually experiencing an outage.

In the **Data and State** chapter, the first question must be: **"Which business state is being represented?"** Only then should you decide the Java type, JSON structure, or database value.

### Concept Comparison Table

| State | Meaning | Example | Usually reasonable handling |
| --- | --- | --- | --- |
| **Present value** | Valid data exists | `nickname = "An"` | Use according to contract |
| **`null`** | A technical representation of no reference/value; meaning defined by contract | `String nickname = null` | Interpret only after knowing the field's contract |
| **Missing property** | Field was not sent or key is absent | JSON does not contain `nickname` | For PATCH, may mean "keep unchanged" |
| **Not found** | Lookup succeeded, but no matching record exists | No customer with ID `123` | `Optional.empty()` or a `NotFound` result |
| **Empty** | A value of a type exists, with zero elements/characters | `""`, `List.of()` | Use the empty value if it has valid meaning |
| **Not applicable** | Field has no meaning for this object | `companyTaxId` for an individual | Model with separate object types/conditions |
| **Not loaded** | Data is unknown because fetching has not started or finished | UI is showing a spinner | Separate state; do not display as "does not exist" |
| **Failure** | Cannot complete the operation under the contract | Database unreachable | Return/record error, with retry or handling policy |

**`null` does not inherently mean "not found" or "error."** It only indicates that a Java reference variable currently points to no object, or that a JSON/database field holds `null` per that system's specification.

## 2. Contracts Must Separate Three Independent Questions

When encountering a potentially absent value, ask in order:

1. **Did the operation succeed?** If the query failed, the outcome is undetermined, even if the return type allows `null`.
2. **If it succeeded, is the data present?** For example, the lookup completed and the customer does not exist.
3. **If present, is the inner value valid/empty?** For instance, the profile has a blank string nickname or one not yet set.

These three questions sit at different levels:

~~~text
Execute operation
├── Failed
│   └── Error with context, handling, and retryability
└── Succeeded
    ├── No result
    │   └── Checked and confirmed not found
    └── Result present
        ├── Valid value
        └── Possibly empty / null value (if contract permits)
~~~

This diagram does not claim every API needs three nested wrapper objects. It helps prevent a common mistake: **putting failure information into the same state as missing data**.

### Examples of Differences in a Retail System

| Situation | What should the contract say? |
| --- | --- |
| Looking up a non-existent promo code | Lookup succeeded, code not found |
| Customer did not enter a promo code | No code provided, base price may apply |
| Customer entered `""` | An empty string value; accept or reject per policy |
| Promo verification service timed out | Cannot determine validity; clear error policy needed |
| Service returns a 0 VND discount code | Valid result with **numeric value 0** |
| Response has key `discount` equal to `null` | Field is present with no value; must follow API contract |

In particular, **`0`, `false`, and empty strings do not automatically mean "no data."** If they are valid values, do not treat them as missing.

## 3. `null` in Java: Type-Valid, Dangerous When Ambiguous

For Java reference variables, `null` is assignable unless a specific contract or check prevents it. Calling a method on `null` causes a `NullPointerException`:

~~~java
String nickname = null;
// nickname.trim(); // NullPointerException.
~~~

That is usually a programming bug, not a business case to "fix" with `catch (NullPointerException)`. A better approach is defining **which values are allowed to be null right at the boundary**.

### 3.1. Required Input: Validate Early

If every order must have a customer ID, the contract should express that:

~~~java
import java.util.Objects;

record OrderCommand(String customerId, long amountVnd) {
    OrderCommand {
        Objects.requireNonNull(customerId, "customerId");
        if (customerId.isBlank() || amountVnd < 0) {
            throw new IllegalArgumentException("Invalid order");
        }
    }
}
~~~

`Objects.requireNonNull` catches a missing reference when constructing data; `isBlank()` adds the business rule. **Non-null does not mean valid**: `""` is non-null yet still not a customer ID.

If `null` is a valid business value, do not add null-forbidding checks just to "make code look clean." Document clearly when and why it is accepted.

### 3.2. Optional Input: Naming and Defaulting Rules

Suppose a note is optional:

~~~java
static String displayNote(String rawNote) {
    if (rawNote == null || rawNote.isBlank()) {
        return "No note";
    }
    return rawNote;
}
~~~

This function **intentionally** treats `null` and blank strings identically for **display**. That does not mean you can overwrite the original stored data with `"No note"`. In the storage layer, you may need to preserve the distinction between an absent value and an empty note.

A default rule is valid only when business rules allow it. For money, credit limits, permissions, or payment status, turning `null` into `0`, `false`, or "paid" can cause serious errors.

### 3.3. Where to Declare Nullability

You can use `@Nullable`, `@NonNull` annotations and static analysis tools if the project has chosen an annotation system. These annotations vary by library and tooling support; **they do not replace runtime validation** at boundaries receiving data from HTTP, databases, or external libraries.

Variable names, types, constructors, and contract docs should agree on whether `null` is accepted. If an annotation claims non-null while the method actually returns `null` on timeout, the core issue is a **broken contract**, not missing annotation syntax.

## 4. `Optional<T>` Expresses Expected Absence

In Java, `Optional<T>` is most useful when **a result may normally not exist**, especially as the return type of lookup methods.

~~~java
import java.util.Optional;

record Customer(long id, String nickname) {}

interface CustomerRepository {
    // Found -> Optional containing Customer.
    // Does not exist -> Optional.empty().
    // Data access failure -> throw error per data-layer contract.
    Optional<Customer> findById(long id);
}

final class CustomerService {
    private final CustomerRepository repository;

    CustomerService(CustomerRepository repository) {
        this.repository = repository;
    }

    Customer loadRequiredCustomer(long id) {
        return repository.findById(id)
                .orElseThrow(() ->
                        new IllegalArgumentException("Customer not found"));
    }
}
~~~

Key point: **`Optional.empty()` only represents "not found" after a successful lookup** under this contract. If the database connection fails, the repository must not catch the exception and return empty, because that misleads the service layer into interpreting an infrastructure outage as "customer does not exist."

In production code, use a dedicated exception or error type instead of the illustrative `IllegalArgumentException` if the API needs to distinguish not-found from invalid arguments; HTTP status mapping must follow the API contract.

### 4.1. Usage and Limits of `Optional`

~~~java
Optional<String> maybeNickname = Optional.of("An");
String display = maybeNickname.orElse("Guest");

Optional<String> noNickname = Optional.empty();
String fallback = noNickname.orElse("Guest");
~~~

- `Optional.of(value)` requires `value` to be non-null; if null, it throws `NullPointerException`.
- `Optional.ofNullable(value)` produces empty when `value == null`, **losing distinctions** if multiple reasons originally produced null.
- `Optional.map(...)` turns a null mapper result into empty. Thus it is unsuitable if a mapper returning null represents a state that must stay distinct.
- `orElse(defaultValue)` always evaluates its argument expression before the call; if creating the default is expensive or has side effects, use `orElseGet(supplier)` so it runs only when empty.
- Calling `get()` on empty throws `NoSuchElementException`; usually prefer `orElseThrow(...)` with a meaningful error, `ifPresent(...)`, or `map(...)`.

Do not put `Optional` into every entity field, parameter, or serialized structure by default; effectiveness depends on frameworks, project conventions, and contracts. In particular, **`Optional<Optional<T>>` is usually a sign that a clearer state model is needed** when one Optional layer tries to distinguish "omitted" from "sent null."

### 4.2. Empty Values Can Be Better Than `null`

If a query asks for orders of a customer who has no orders, an empty list may be a sensible result:

~~~java
List<OrderSummary> orders = List.of();
boolean hasOrders = !orders.isEmpty();
~~~

Returning `List.of()` instead of `null` makes iterating and counting safer for callers when **zero elements** is a valid state. However, if the query fails, **never return an empty list** to hide the failure. When you need to distinguish "not yet loaded" from "loaded and empty," store loading state separately.

## 5. When Both "No Data" and "Error" Are Cases to Handle

Not every failure has to be an exception. Depending on the API, you can use:

- **`Optional<T>` + exceptions:** suitable when not-found is normal, while infrastructure errors should propagate and be handled at a higher boundary.
- **Multi-branch result types:** suitable when callers must explicitly handle "found," "not found," and "unavailable" as contract branches.
- **Dedicated exceptions:** suitable for errors not expected on the happy path, where important failure categories still need distinction.

Java 17 example using `sealed interface` and `record`:

~~~java
import java.util.Objects;

sealed interface FetchResult<T>
        permits Found, Missing, Failed {}

record Found<T>(T value) implements FetchResult<T> {
    public Found {
        Objects.requireNonNull(value, "value");
    }
}

record Missing<T>() implements FetchResult<T> {}

record Failed<T>(String errorCode) implements FetchResult<T> {
    public Failed {
        Objects.requireNonNull(errorCode, "errorCode");
    }
}
~~~

A caller can handle all three states without inferring from null:

~~~java
static String describe(FetchResult<String> result) {
    if (result instanceof Found<?> found) {
        return "Found: " + found.value();
    }
    if (result instanceof Missing<?>) {
        return "Not found";
    }
    if (result instanceof Failed<?> failure) {
        return "Unable to look up: " + failure.errorCode();
    }
    throw new IllegalStateException("Unknown result type");
}
~~~

With generic result types, Java 17 does not allow certain forms of pattern matching against concrete type arguments due to type erasure; use wildcards as above and design APIs to avoid unsafe casts.

**You do not have to create a result type for every method.** The goal is clear branch semantics, not mechanically increasing class counts. If a library already represents failures clearly, use it consistently.

### 5.1. Preserve the Failure Cause

~~~java
try {
    return repository.findById(customerId);
} catch (DatabaseTimeoutException ex) {
    // Wrong: a timeout does not mean the customer does not exist.
    return Optional.empty();
}
~~~

The snippet above is an **anti-pattern**, with `DatabaseTimeoutException` as an illustrative exception type. Instead of returning empty, the data layer should let the exception propagate or convert it into a well-defined error preserving the cause for diagnosis. At the API boundary, hide internal technical details from end users while logging necessary context in a controlled manner.

Returning custom error codes also requires considering what is retryable versus non-retryable. "Not found," "forbidden," "bad input," and "service unavailable" are not the same kind of failure.

## 6. Omitted JSON Fields Differ from Fields Containing `null`

This is where information loss happens very easily when implementing partial profile updates.

Consider three requests:

~~~json
{}
~~~

~~~json
{"nickname": null}
~~~

~~~json
{"nickname": "An"}
~~~

If the API specifies:

- **Key `nickname` absent:** keep the current nickname unchanged.
- **Key present with `null`:** clear the nickname, if business rules allow it.
- **Key present with a string:** set the new nickname after validation.

Then these are **three distinct states**. A Java DTO containing only `String nickname` that deserializes to `null` for both of the first two cases can **lose information about property presence**.

### 6.1. A Minimal Java Example Distinguishing Missing and Null

Assuming the JSON parser provides a `Map<String, Object>` that preserves keys with null values, we can illustrate it as follows:

~~~java
import java.util.Map;
import java.util.Objects;

final class ProfilePatch {
    private ProfilePatch() {}

    static String applyNickname(
            String currentNickname,
            Map<String, Object> patch
    ) {
        Objects.requireNonNull(patch, "patch");

        if (!patch.containsKey("nickname")) {
            return currentNickname; // Not sent -> keep unchanged.
        }

        Object raw = patch.get("nickname");
        if (raw == null) {
            return null; // Sent null -> clear, if API allows.
        }

        if (!(raw instanceof String nickname)) {
            throw new IllegalArgumentException("Nickname must be a string");
        }
        if (nickname.isBlank() || nickname.length() > 50) {
            throw new IllegalArgumentException("Invalid nickname");
        }
        return nickname;
    }
}
~~~

`containsKey("nickname")` tells whether the key exists; `get("nickname") == null` is **not enough** to distinguish the two cases. In real designs, prefer a DTO/parsing layer modeling **`unchanged / clear / set`** rather than letting `Map<String,Object>` leak into the domain. This example only illustrates the PATCH contract; it does not validate full JSON, profile edit permissions, Unicode grapheme length, or persistence.

Not every API uses null as a delete instruction. **JSON Merge Patch** has its own rules for null when deleting object members; **JSON Patch** represents edits as explicit operations; custom PATCH APIs may choose different rules. Always verify the exact **Content-Type and update contract** rather than assuming all PATCH endpoints behave like this example.

### 6.2. Absence and Null Across Different Contexts

| Context | Absent | Has value `null` | What to clarify |
| --- | --- | --- | --- |
| POST create | Field not sent | Field present, value null | Are there defaults? Required or optional field? |
| PATCH partial update | No change (if contract specifies) | Clear/set null (if permitted) | Must distinguish presence from value |
| JSON response | Field omitted | Field present with null | Are clients allowed to infer one shared meaning? |
| Java `Map<K,V>` | `containsKey(k) == false` | `containsKey(k) == true` and `get(k) == null` | `Map.get(k)` alone is insufficient |
| Web form | No input submitted | Often has no native null like JSON | Needs explicit form-parsing rules |
| Database | No row | Row exists, column holds SQL `NULL` | Record lookup and column value are two different levels |

### 6.3. An Enum or Sum Type Can Make the API Clearer

In an update use case, a field can be modeled with three commands:

~~~java
sealed interface NicknameUpdate
        permits KeepNickname, ClearNickname, SetNickname {}

record KeepNickname() implements NicknameUpdate {}
record ClearNickname() implements NicknameUpdate {}
record SetNickname(String value) implements NicknameUpdate {
    public SetNickname {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Nickname required");
        }
    }
}
~~~

Advantage: the domain does not have to guess whether `null` means "not sent," "clear," or "error"; each branch has a clear name. The API layer converts JSON into one of the three commands, and the domain applies the corresponding rule.

If in reality there are only two states and no clear operation exists, a three-branch type may be unnecessary complexity. **The number of states in the model should match the number of states in the business rules.**

## 7. SQL `NULL` Is Not the Same as a Non-Existent Row

In SQL, a column holding `NULL` typically represents an unknown or non-applicable value depending on the schema. An existing row with a null column **differs** from a query returning zero rows.

~~~sql
-- Row exists with NULL nickname:
SELECT id, nickname
FROM customers
WHERE id = 123;

-- Correct way to check for a NULL column:
SELECT id
FROM customers
WHERE nickname IS NULL;

-- Do not use = NULL to check for missing values:
SELECT id
FROM customers
WHERE nickname = NULL;
~~~

SQL uses **three-valued logic** for many expressions: `TRUE`, `FALSE`, and `UNKNOWN`. Standard equality comparisons against `NULL` evaluate to `UNKNOWN`, so `WHERE nickname = NULL` does not select null rows as beginners might expect.

Keep in mind:

- `COUNT(*)` counts rows; `COUNT(nickname)` counts only non-null `nickname` values. They can differ even when querying the exact same rows.
- `COALESCE(nickname, 'Customer')` substitutes a display fallback for null in the query, which can hide distinctions needed by business logic.
- A `NOT NULL` constraint prevents SQL null, **not** empty strings, whitespace, or business-invalid values.
- Unique-index semantics with null and certain operations depend on the DBMS; do not assume identical behavior across all databases.

### JDBC: Primitive Values and `wasNull()`

With JDBC, primitive getters return default values when a SQL column is NULL. To distinguish **SQL null from a real value of 0**, call `ResultSet.wasNull()` immediately after the relevant getter:

~~~java
int creditLimit = resultSet.getInt("credit_limit");
boolean missingCreditLimit = resultSet.wasNull();

if (missingCreditLimit) {
    // SQL NULL value; must not be interpreted as a credit limit of 0.
} else {
    // creditLimit may legitimately be 0.
}
~~~

This is a snippet inside `ResultSet`-handling code, not a standalone program. ORMs and other mappers have their own mechanisms; check the contract of the library you use.

## 8. "Not Loaded", "Not Found", and "Load Failed" in Memory / Cache

A value in a cache can be in several situations:

1. **Cache/source not yet checked**.
2. **Loading**.
3. **Loaded and value found**.
4. **Loaded and confirmed absent** (negative cache, if supported by design).
5. **Load failed**.

If you only store `Map<Id, Data>` and let `get(id) == null` represent all of them, the program cannot tell whether to load more data, show "not found," or report an error. Storing a marker for negative caching requires a reasonable TTL because new records may appear later.

~~~mermaid
stateDiagram-v2
    [*] --> NotLoaded
    NotLoaded --> Loading: start loading
    Loading --> Loaded: received value
    Loading --> NotFound: query succeeded but empty
    Loading --> Failed: timeout / error
    Failed --> Loading: retry per policy
    NotFound --> Loading: cache expired / refresh
    Loaded --> Loading: needs refresh
~~~

Not every system needs to store all five states above. However, a UI displaying asynchronous data usually must distinguish at least **loading / success / empty / error** so it does not mislead users.

### Do Not Infer Error as Absence

Suppose an inventory lookup service fails to respond. Returning `Optional.empty()` could cause the system to assume "product does not exist" or "out of stock" and make wrong decisions. If stale data is permitted temporarily, label it clearly as **stale cached data** with its update timestamp and risk policy—do not pretend a fresh query succeeded.

## 9. Default Values, Sentinels, and Null Object: Use Deliberately

### 9.1. Default Values

`defaultIfNull(value, 0)` looks helpful for avoiding `NullPointerException`, but is safe only when `0` is truly the business default. If `0` is a "real value," replacing null with 0 hides the unknown state.

~~~java
// Wrong example if null means credit limit is unknown:
long creditLimit = rawLimit == null ? 0L : rawLimit;
~~~

Reasonable defaults might be **display language**, **items per page**, or a UI preference, if specified by the contract. Never replace a failed state with a success default.

### 9.2. Sentinel Values

`-1`, `"UNKNOWN"`, or `Long.MIN_VALUE` are sometimes used as special values. This requires ensuring the sentinel **can never be a valid value** and every place interprets it uniformly. Otherwise, an arithmetic operation or conversion can accidentally turn the sentinel into real data.

Meaningful types like `OptionalLong`, `enum`, or `record` are usually easier to read for important business data.

### 9.3. Null Object Pattern

A "do nothing" object can be useful for auxiliary behaviors:

~~~java
interface Notifier {
    void send(String message);
}

final class NoOpNotifier implements Notifier {
    @Override
    public void send(String message) {
        // Intentionally sends no notification under this configuration.
    }
}
~~~

`NoOpNotifier` makes sense when business rules **permit sending no notification**. It is inappropriate if notification is mandatory under the contract. Null Object can improve readability and reduce repetitive null checks, yet can also hide configuration errors if misapplied.

## 10. End-to-End Example: Looking Up and Updating a Customer Nickname

Suppose a system supports reading a profile and updating an optional nickname.

**Read contract:**

- Customer exists, nickname may be null: return the profile, explicitly representing optional data.
- Customer does not exist: "not found" result.
- Database unavailable: failure; must not return "not found."

**PATCH contract:**

- `nickname` omitted: keep unchanged.
- `nickname: null` sent: clear nickname if allowed.
- `nickname: "An"` sent: update after validation.
- `nickname: ""` sent: reject or handle according to chosen business rule.

A dangerous design is:

~~~java
Customer load(long id) {
    try {
        return repository.findById(id).orElse(null);
    } catch (RuntimeException ignored) {
        return null; // Conflates infrastructure failure with not found.
    }
}
~~~

This code leaves the caller unable to tell why the result is null. Catching all `RuntimeException` also hides programming bugs, making diagnosis harder.

A design with a clearer contract:

~~~java
Optional<Customer> findCustomer(long id) {
    // Repository returns empty only when lookup succeeds with no matching record.
    // Data access failures must translate into appropriate errors.
    return repository.findById(id);
}

// The update side receives state only after the HTTP layer parses/validates:
// KeepNickname, ClearNickname, or SetNickname.
~~~

Here the two snippets illustrate the contract: `repository` is a dependency of the service, and the update command types were defined in section 6.3. In a full implementation, add authorization checks, authentication, concurrent-update handling, and transactions. This lesson focuses on **correctness of data states**, not replacing security design or transactional consistency.

### Expected Outcomes Table

| Input / event | Correct state | What must not happen |
| --- | --- | --- |
| GET ID with profile, null nickname | Profile exists; nickname not set | Returning 404 just because nickname is null |
| GET ID with no profile | Not found | Returning a default profile as if stored |
| GET when database times out | Failure | Returning empty/404 as a successful lookup |
| PATCH `{}` | Keep nickname | Automatically clearing nickname |
| PATCH `{"nickname":null}` | Clear nickname if allowed | Ignoring delete command by not distinguishing missing |
| PATCH `{"nickname":"An"}` | Set new nickname | Saving unvalidated value |
| PATCH `{"nickname":""}` | Per policy: reject or accept | Silently converting to null if contract forbids |

## 11. Testing So States Are Not Equated

A good test suite must pick **semantically distinct cases**, not just easy-to-write inputs.

JUnit 5 example for `ProfilePatch.applyNickname` from section 6.1:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import java.util.HashMap;
import java.util.Map;

class ProfilePatchTest {
    @Test
    void missingFieldKeepsCurrentValue() {
        assertEquals("Old",
                ProfilePatch.applyNickname("Old", Map.of()));
    }

    @Test
    void explicitNullClearsValue() {
        Map<String, Object> patch = new HashMap<>();
        patch.put("nickname", null); // Map.of does not allow null.
        assertNull(ProfilePatch.applyNickname("Old", patch));
    }

    @Test
    void providedValueReplacesCurrent() {
        assertEquals("New",
                ProfilePatch.applyNickname("Old",
                        Map.of("nickname", "New")));
    }

    @Test
    void blankOrWrongTypeIsRejected() {
        assertThrows(IllegalArgumentException.class,
                () -> ProfilePatch.applyNickname(
                        "Old", Map.of("nickname", "")));
        assertThrows(IllegalArgumentException.class,
                () -> ProfilePatch.applyNickname(
                        "Old", Map.of("nickname", 123)));
    }
}
~~~

Query scenarios to test separately:

| Test | What must be asserted |
| --- | --- |
| Repository returns `Optional.of(customer)` | Service returns customer even when inner optional field is null |
| Repository returns `Optional.empty()` | Service handles "no record" per contract |
| Repository throws connection/timeout error | Error propagates or maps properly, **does not become empty** |
| Map has key mapped to null | Differs from Map without that key |
| SQL NULL column | Not interpreted as primitive 0 |
| External error response | Not cached as a "not found" result |
| Cache holds a negative entry | Can re-check source upon expiration |

For integration tests, verify how your JSON library actually deserializes **missing versus explicit null**, as well as how the ORM maps SQL `NULL`. Unit tests using only `Map` do not prove the real external parser preserves field presence.

## 12. Code Review Checklist for Null and Absent Data

- [ ] I know what `null` means on each field/return value, and whether the contract allows it.
- [ ] I distinguish "no record" from "record exists with null optional field."
- [ ] I distinguish "not loaded" from "loaded with no results."
- [ ] I distinguish a successful empty lookup from a timeout/infrastructure failure.
- [ ] I do not accidentally treat `0`, `false`, `""`, or empty collections as absent data.
- [ ] For partial-update APIs, I distinguish an omitted field from a field sent as null.
- [ ] I do not use `Map.get()` alone when I need to know if the key exists.
- [ ] I do not return `Optional.empty()` in a catch block just to hide an error.
- [ ] Default values or Null Objects are genuinely permitted by business rules.
- [ ] I have checked JSON, database, cache, and external service boundaries if data crosses them.
- [ ] Tests cover failure, missing, null, empty, and valid values when those states differ semantically.

Warning signs when reading code include undocumented `getOrNull()` methods, `catch (Exception) { return null; }`, `Optional.ofNullable(...)` placed blindly after every data source, unjustified `COALESCE`, and long `if/else` chains trying to guess meaning from a sentinel value.

## 13. Common Misconceptions

**"`null` is always a bug."** In some contracts, null is a valid representation of an optional field; what matters is whether its meaning is clear and consistent.

**"Returning `Optional.empty()` is always safe."** Empty should only express normal absence. Infrastructure errors converted to empty deprive the system of failure signals.

**"Empty string and null are the same."** `""` is a string object of length 0; null references no string. Business rules may intentionally merge them for display, but you cannot merge them unconditionally everywhere.

**"`Map.get(key) == null` proves the key does not exist."** In Maps supporting null values, a key can be present and mapped to null.

**"In a PATCH API, omitting a field and sending null are the same."** The two states can carry different business commands; preserve that distinction through parsing/DTOs.

**"SQL `NULL` and no row are the same."** A row with a NULL column still exists; finding the record and reading a column value are two separate steps.

**"Using default values makes error handling easier."** Wrong defaults can turn lost data or failures into false success results.

**"If I checked for null, the data is guaranteed valid."** You must still validate value domains, content, permissions, consistency, and other constraints.

## 14. Self-Check Questions

1. A product lookup API returns `null` when no product exists and also returns `null` on a database timeout. What can go wrong at the call site? How would you fix the contract?
2. Why might `Optional<Customer>` be reasonable as the return type of `findById()`, yet insufficient to represent both "not found" and "unable to query" if both return empty?
3. Compare `null`, `""`, `List.of()`, `0`, and `false`. When are they valid data?
4. Given PATCH `{}` and PATCH `{"nickname":null}`, what information must the receiving method preserve to perform the two distinct actions correctly?
5. Why does `Map.containsKey(k)` matter when `Map.get(k)` returns null?
6. Does a SQL query `WHERE nickname = NULL` find rows containing SQL NULL? What should be written instead?
7. In JDBC, how do you distinguish an integer SQL NULL column from a real value of 0?
8. Should `COALESCE(discount, 0)` be used in every case? Give one context where doing so is right and one where it causes a bug.
9. A cache stores a negative entry, and later the data source gains that record. What is needed to avoid keeping the "not found" conclusion forever?
10. Propose at least five tests for the "lookup profile and update nickname" flow, including infrastructure failure and explicit null.

## Key Takeaways

**`null` is a representation, whereas "missing data" and "error" are states with distinct meanings.** Reliable code must state clearly when data was not sent, does not exist, has not loaded, is empty, or could not be retrieved. Choose `Optional`, exceptions, explicit result types, or default values according to the contract; preserve distinctions across JSON, Java, SQL, and caches; and test these branches so behavior stays accurate and easy to change.
