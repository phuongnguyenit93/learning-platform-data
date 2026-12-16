# Default Values for Primitive and Reference Types

## 1. When unstubbed, what will a mock return?

In Java unit tests, **mocks** help isolate dependencies such as repositories, API clients, or notification gateways. Mockito lets tests explicitly configure return values (*stubbing*), check parameters with argument matchers, and verify interactions with `verify` or `ArgumentCaptor`. Before using these techniques, you must understand what happens when a test **does not configure an invocation at all**.

On a standard Mockito mock, unstubbed methods **do not run the dependency's real logic**. Instead, Mockito uses a default answer, commonly called `RETURNS_DEFAULTS`. This answer depends on the method's **declared return type**:

- Primitive types such as `int`, `boolean`, and `double` receive zero or an equivalent value.
- Many common reference types such as `String` or business objects receive `null`.
- Certain reference types **have important exceptions**: boxed wrappers `Integer` and `Boolean` have corresponding default values; many collections and `Optional` have empty values.
- `void` methods perform no action by default, yet Mockito still records the invocation so it can be verified.

**Key point:** this is **Mockito's default behavior**, not the contract of the real repository, API, or service. A test can pass by receiving default `0`/`false`/`null` even when the author forgot to stub the required business case.

## 2. Default return values table

The table below describes a standard mock with `RETURNS_DEFAULTS` in modern Mockito when the method is **unstubbed** and has no custom answer configured:

| Method return type | Example declaration | Typical result |
| --- | --- | --- |
| `boolean` | `boolean enabled()` | `false` |
| `byte`, `short`, `int`, `long` | `int count()` | `0` or type-appropriate zero |
| `float`, `double` | `double amount()` | `0.0` in the corresponding type |
| `char` | `char category()` | NUL character, `'\u0000'` (not the digit `'0'`) |
| Primitive wrappers | `Integer countBoxed()`, `Boolean enabledBoxed()` | `0`, `false` in the corresponding wrapper type |
| Arbitrary business object | `Product findById(String id)` | Normally `null` |
| `String` | `String label()` | `null`, **not** automatically turned into an empty string |
| Common collections | `List<String> tags()`, `Set<String> roles()`, `Map<String, String> headers()` | Appropriate empty collection |
| `Optional<T>` | `Optional<Product> find(String id)` | `Optional.empty()` |
| `void` | `void notifyUser(String id)` | No return value; does nothing by default |

**You cannot apply a rule that "all reference types return `null`."** Mockito has special handling for wrappers, collections, `Optional`, and certain other JDK types. Exact behavior for less common types may depend on the Mockito version or chosen Answer. When a value is an important business condition, stub it explicitly.

### Distinguish from Java default values

Java also has default values for uninitialized *fields*: `int` is `0`, `boolean` is `false`, and reference-type fields are `null`. However, that is **the Java language's field initialization rule**; it differs from Mockito's mechanism for answering method calls on a mock.

For example, an uninitialized local variable in Java cannot be used before assignment. Meanwhile, `inventory.count("BOOK")` on a mock can return `0` because Mockito handled that method invocation.

## 3. Hands-on example: observing default types

Suppose an application has an inventory lookup port. We want to exercise `@Mock` behavior before setting up any stubs. The example uses **JUnit Jupiter 5**, **MockitoExtension**, and Java 17.

A Maven project can declare the test dependencies:

~~~xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>5.11.4</version>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.mockito</groupId>
    <artifactId>mockito-junit-jupiter</artifactId>
    <version>5.15.2</version>
    <scope>test</scope>
</dependency>
~~~

The versions above merely illustrate a concrete dependency set; in a real project, use centrally managed versions and a test runner supporting JUnit Platform.

Create the file `src/test/java/demo/DefaultAnswerTest.java`:

~~~java
package demo;

import java.util.List;
import java.util.Optional;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class DefaultAnswerTest {

    record Product(String sku) {}

    interface InventoryPort {
        int quantity(String sku);
        long reserved(String sku);
        double price(String sku);
        boolean sellable(String sku);
        char shelfCode(String sku);

        Integer boxedQuantity(String sku);
        Boolean boxedSellable(String sku);
        String displayName(String sku);
        Product findProduct(String sku);
        List<String> tags(String sku);
        Optional<Product> findOptional(String sku);

        void auditLookup(String sku);
    }

    @Mock
    InventoryPort inventory;

    @Test
    void unstubbedPrimitiveMethodsReturnDefaultValues() {
        assertEquals(0, inventory.quantity("BOOK-01"));
        assertEquals(0L, inventory.reserved("BOOK-01"));
        assertEquals(0.0, inventory.price("BOOK-01"));
        assertFalse(inventory.sellable("BOOK-01"));
        assertEquals('\u0000', inventory.shelfCode("BOOK-01"));
    }

    @Test
    void unstubbedReferenceMethodsHaveTypeSpecificDefaults() {
        // Wrappers are not necessarily null.
        assertEquals(Integer.valueOf(0),
            inventory.boxedQuantity("BOOK-01"));
        assertEquals(Boolean.FALSE,
            inventory.boxedSellable("BOOK-01"));

        // Standard references do not auto-create real objects.
        assertNull(inventory.displayName("BOOK-01"));
        assertNull(inventory.findProduct("BOOK-01"));

        // Common collections and Optional have empty values.
        List<String> tags = inventory.tags("BOOK-01");
        assertNotNull(tags);
        assertTrue(tags.isEmpty());
        assertEquals(Optional.empty(),
            inventory.findOptional("BOOK-01"));
    }

    @Test
    void unstubbedVoidMethodDoesNothingButCanBeVerified() {
        inventory.auditLookup("BOOK-01");
        verify(inventory).auditLookup("BOOK-01");
    }
}
~~~

**Reading the results:** these tests do not stub any method; the assertions describe Mockito's default behavior. In the last test, `auditLookup` does not call a real audit system, yet Mockito still records the interaction trace so `verify` can assert on it.

Run the test with Maven Surefire configured for JUnit Jupiter:

~~~powershell
mvn -Dtest=DefaultAnswerTest test
~~~

The expected result is **3 tests executed and all passing**. If a library-type assertion differs on another Mockito version, read the error message and inspect the Answer in use before inferring a business contract.

## 4. Common misconceptions with primitive types

### `false` does not mean "the real dependency confirmed it does not exist"

Suppose a service has the method:

~~~java
interface UserRepository {
    boolean existsByEmail(String email);
    void save(String email);
}

class RegistrationService {
    private final UserRepository repository;

    RegistrationService(UserRepository repository) {
        this.repository = repository;
    }

    void register(String email) {
        if (repository.existsByEmail(email)) {
            throw new IllegalArgumentException("Email đã tồn tại");
        }
        repository.save(email);
    }
}
~~~

If a test merely creates `@Mock UserRepository repository` and calls `service.register("lan@example.com")`, the **unstubbed** `existsByEmail` method returns `false`. The service proceeds to save the account. If the intent was to test the case where the email already exists, such a test is testing the wrong scenario.

Stub explicitly:

~~~java
when(repository.existsByEmail("lan@example.com"))
    .thenReturn(true);

assertThrows(IllegalArgumentException.class,
    () -> service.register("lan@example.com"));

verify(repository, never()).save(anyString());
~~~

This snippet sits inside a test where `service` is a real `RegistrationService` and `repository` is the mock passed via its constructor, with corresponding JUnit/Mockito static imports. The assumption "email exists" becomes visible and the test verifies the key effect: **do not save**.

### `0` does not by itself prove "out of stock"

A mock whose `int quantity(String sku)` method returns `0` by default can send a reorder-recommendation calculator into the out-of-stock branch. Yet the test has not checked adapter logic, validated the SKU, or proven actual database results.

If the test truly wants the out-of-stock scenario, write `when(inventory.quantity("BOOK-01")).thenReturn(0)` to make the assumption explicit. If you want the in-stock scenario, return an appropriate positive quantity. A test should fail when business behavior is wrong, not pass simply because mock configuration was forgotten.

### NUL `char` differs from the character `'0'`

`'\u0000'` has character code 0; `'0'` is the digit character with Unicode code point U+0030. If code branches on a business character, stub the exact character instead of implicitly assuming the default value is a digit.

## 5. Reference types: `null`, empty, and special cases

A common pitfall when unit testing Java with Mockito is treating all reference types identically:

- **Domain objects:** an unstubbed `Product findProduct(...)` normally returns `null`. Accessing `inventory.findProduct(sku).sku()` can cause a `NullPointerException`.
- **`String`:** an unstubbed `displayName(...)` normally returns `null`, not `""`. Calling `trim()` or `length()` directly can fail.
- **Primitive wrappers:** `Integer` and `Boolean` have type-specific defaults provided by Mockito, yet they are still **objects** at runtime. Do not assume every real API returns 0 or `false`.
- **Collections:** common `List`, `Set`, and `Map` types can receive empty values so code can call `isEmpty()`. That **does not verify** the real system queried and found no results.
- **`Optional`:** `Optional.empty()` expresses "no value" in the API, but on a mock it may simply be an unintended default answer.

Business code example:

~~~java
Product product = inventory.findProduct("BOOK-01");
String sku = product.sku(); // May throw NullPointerException because the mock returns null.
~~~

To simulate a dependency returning a genuinely meaningful object, stub it:

~~~java
when(inventory.findProduct("BOOK-01"))
    .thenReturn(new Product("BOOK-01"));

Product product = inventory.findProduct("BOOK-01");
assertEquals("BOOK-01", product.sku());
~~~

In the example, `Product` and `InventoryPort` are declared as in the previous section. Tests must **create data intentionally**, without relying on Mockito's ability to auto-construct child objects.

## 6. Using `thenReturn` to override default values

In JUnit 5 with `MockitoExtension`, an independent test can configure the mock's expected outcomes:

~~~java
@Test
void explicitStubbingMakesScenarioClear() {
    when(inventory.quantity("BOOK-01")).thenReturn(12);
    when(inventory.sellable("BOOK-01")).thenReturn(true);
    when(inventory.displayName("BOOK-01"))
        .thenReturn("Java Testing");

    assertEquals(12, inventory.quantity("BOOK-01"));
    assertTrue(inventory.sellable("BOOK-01"));
    assertEquals("Java Testing",
        inventory.displayName("BOOK-01"));
}
~~~

This test illustrates direct **stubbing** and can be placed inside `DefaultAnswerTest`. `when(...).thenReturn(...)` overrides the default answer **for invocations matching the stubbed condition**. If code calls another SKU, the stub above does not apply and Mockito may return the default value for that other call.

When input values affect business behavior, argument matchers can be used:

~~~java
when(inventory.quantity(eq("BOOK-01"))).thenReturn(12);
~~~

Here the `eq(...)` matcher is equivalent to an exact value match for testing purposes. For methods with multiple parameters, if you use a matcher for one parameter, you must use matchers for **all parameters** in the same invocation.

When you need to inspect the arguments actually passed across a boundary, `verify` or `ArgumentCaptor` can help validate business requirements. Do not add verification to every call if outcome assertions already suffice to verify the observable contract.

## 7. `void` methods and default answer behavior

On a normal mock, calling an unconfigured `void` method does not execute the body of the real implementation. Because there is no return value, you cannot write `when(mock.voidMethod()).thenReturn(...)`.

Example:

~~~java
inventory.auditLookup("BOOK-01");
verify(inventory).auditLookup("BOOK-01");
~~~

This verifies **the requirement to call the audit port**; it does not prove an audit record was actually persisted. If you want to simulate the dependency failing, Mockito provides syntax for `void` methods:

~~~java
doThrow(new IllegalStateException("Audit unavailable"))
    .when(inventory).auditLookup("BOOK-01");

assertThrows(IllegalStateException.class,
    () -> inventory.auditLookup("BOOK-01"));
~~~

This snippet sits in a separate test with static imports for `doThrow` and `assertThrows`. Here `doThrow(...)` deliberately simulates an error; when unstubbed, `auditLookup` does nothing by default. If the requirement is to test real transactions, real data, or real adapter exceptions, an integration test at that boundary is required.

## 8. Default behavior does not mean a "smart" mock

Mockito offers different answer modes when creating mocks. Do not confuse default mock behavior with individually selected modes:

| Answer | Practical meaning | When to consider |
| --- | --- | --- |
| `RETURNS_DEFAULTS` | Primitives, references, collections/Optional according to the default values table. | Default for standard `mock(...)` and `@Mock`. |
| `RETURNS_SMART_NULLS` | Attempts to provide values that help spot unstubbed calls; for eligible types, may return a SmartNull that reports clearer errors when used. | Helps find missing stubbing; does not turn a mock into a real dependency. |
| `RETURNS_DEEP_STUBS` | Can auto-create child mocks to allow stubbing deep call chains. | Only in special situations; easily locks tests to internal structure. |
| `CALLS_REAL_METHODS` | Calls real methods when possible instead of answering completely like a default mock. | Requires understanding real side effects and object state; not a safe drop-in for every interface. |

Example selecting another Answer explicitly:

~~~java
@Mock(answer = org.mockito.Answers.RETURNS_SMART_NULLS)
InventoryPort inventory;
~~~

This is **an alternative** to the `@Mock InventoryPort inventory;` annotation in earlier examples, not a second field placed next to it. Each Answer has limitations; `RETURNS_SMART_NULLS` may still return zero, empty collections, or `null` for types where a SmartNull cannot be created.

With the Mockito API, `mock(InventoryPort.class, Answers.RETURNS_DEFAULTS)` can also specify the Answer explicitly, though most unit tests do not need to do so.

## 9. Pitfalls with strict stubbing and default values

`MockitoExtension` supports strict stubbing mode. It can warn about redundant stubs or parameter mismatches in certain cases, yet **it does not mean every unstubbed call is an error**. In many situations, unstubbed calls still return default values according to the table above.

Example:

~~~java
when(inventory.quantity("BOOK-01")).thenReturn(5);

int quantity = inventory.quantity("BOOK-02");
// The BOOK-02 call does not match the BOOK-01 stub.
~~~

Depending on context and strictness settings, Mockito may warn about stubbing mismatch; there are also cases where a call with different arguments receives the default value. **Do not rely on strict stubbing as a complete contract checker.** Keep in mind that `quantity("BOOK-02")` is not intentionally defined in this scenario.

Several principles keep tests less brittle during refactoring:

1. **Stub values that decide business branches** directly in the corresponding test, even when they match the default value. This expresses intent clearly.
2. **Do not create stubs for unused methods.** `UnnecessaryStubbingException` is often a sign of redundant setup or a scenario not taking the expected branch.
3. **Assert meaningful outcomes and effects**, rather than verifying every getter, helper call count, or internal ordering.
4. **Do not treat mock results as integration evidence.** `Optional.empty()` returned by a mock does not prove the real repository has no record; a `void` mock does not prove an email was sent.
5. **Use fakes or real adapters when real state/interaction is needed.** For storage logic or protocols, add contract tests or integration tests instead of trying to simulate every detail inside a mock.

## 10. Self-check exercises

With `DefaultAnswerTest` in Section 3, try:

1. Temporarily change `assertEquals(0, inventory.quantity("BOOK-01"))` to `assertEquals(5, ...)` and rerun to see the test fail. Then add `when(inventory.quantity("BOOK-01")).thenReturn(5)` right before the assertion: it should pass.
2. Observe the difference between `assertNull(inventory.displayName(...))` and `assertEquals("", inventory.displayName(...))`. The second fails when the method is unstubbed; stub `thenReturn("")` if an empty string is the data you want to test.
3. With `Optional<Product>`, try `assertEquals(Optional.empty(), inventory.findOptional("BOOK-01"))`, then stub `Optional.of(new Product("BOOK-01"))` in a separate test. Verify the difference between *absent* and *present*.
4. Try adding `verify(inventory).auditLookup("OTHER")` to the `void` test. Mockito will report the expected invocation was not found; change it back to `"BOOK-01"` so the test passes.

These exercises only clarify Mockito's behavior. When writing real business tests, **do not test every framework default value**: test business outcomes with clearly established data and assumptions.

**Remember:** unstubbed methods on a Mockito mock do not automatically call real dependencies. Primitives usually receive zero/`false`/NUL; reference types can receive `null` **or** special values such as zero-valued wrappers, empty collections, and `Optional.empty()`. The way to write reliable unit tests is to **explicitly stub inputs relevant to business decisions**, use just enough assertions and verifications, and leave verifying real components' behavior to integration tests.