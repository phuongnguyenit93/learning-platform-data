# Interface Default Methods and Calling Real Implementations

## 1. What Do Java Default Methods Mean for Mockito?

Since Java 8, an **interface** can declare `default` methods with an **executable body**. This allows an interface to describe a contract while also providing shared behavior for implementing classes. When writing Java unit tests with Mockito, the key point to remember is: **a method having a real body does not mean a mock will automatically run that body**.

Consider an interface used for a user registration system:

~~~java
interface CustomerDirectory {
    Optional<Customer> findByEmail(String normalizedEmail);

    default String normalize(String rawEmail) {
        return rawEmail.strip().toLowerCase(Locale.ROOT);
    }

    default boolean isRegistered(String rawEmail) {
        return findByEmail(normalize(rawEmail)).isPresent();
    }
}
~~~

`findByEmail(...)` is an **abstract method**, whereas `normalize(...)` and `isRegistered(...)` are **default methods**. A real implementation can inherit both default methods; in that case, they execute the email normalization and user lookup logic.

However, if you write:

~~~java
CustomerDirectory directory = mock(CustomerDirectory.class);
~~~

then a standard mock uses Mockito's default answers for **unstubbed** calls:

- `directory.normalize(" LAN@EXAMPLE.COM ")` normally returns `null` because the return type is `String`.
- `directory.isRegistered("lan@example.com")` returns `false` because the return type is `boolean`.
- Mockito **does not automatically execute** the normalization code or the `findByEmail(...)` call inside the default method.

This is a critical distinction between **Java language rules** and **mock behavior**. To execute the real implementation of a default method on a mock, you must explicitly instruct Mockito to do so, or pick a test double configured to call real methods.

## 2. Distinguishing Abstract, Default, and Static Interface Methods

| Method Kind | Example | Body in Interface | Behavior on Regular Unstubbed Mock |
| --- | --- | --- | --- |
| Abstract | `Optional<Customer> findByEmail(String email);` | No | Mockito returns a default answer by type, e.g., `Optional.empty()` for standard `Optional`. |
| Default | `default String normalize(String email) { ... }` | Yes | Usually **does not invoke the real body**; `String` may return `null`. |
| Default returning primitive | `default boolean isRegistered(String email) { ... }` | Yes | Usually returns `false` instead of running real logic. |
| Static | `static boolean valid(String email) { ... }` | Yes | Called via the interface name per Java rules; not an instance default method call on a mock. |

Default methods participate in Java's **dynamic dispatch**: an implementing class can override them; if not overridden, calls on a real instance use the default implementation according to interface inheritance rules.

When multiple interfaces provide conflicting default method signatures, **Java requires the implementing class to resolve the conflict**; Mockito does not pick between two conflicting implementations automatically. Inside a concrete class, you can specify a parent interface's implementation via `InterfaceName.super.method()` when Java rules permit.

**Attention:** `thenCallRealMethod()` only makes sense when Mockito has a **real implementation to call**, such as an interface default method or a concrete class method. You cannot ask Mockito to call the body of an abstract method that has no body.

## 3. Three Ways to Make Default Methods Run for Real

Mockito offers different options depending on the scope of real code you want the test to execute:

| Option | Example Syntax | Scope |
| --- | --- | --- |
| Enable a single default method | `when(mock.normalize(anyString())).thenCallRealMethod()` | Only matching calls to `normalize` run for real. |
| Configure one method via `do...when` | `doCallRealMethod().when(mock).normalize(anyString())` | Also invokes the real implementation on matching calls; avoids evaluating the real method during stubbing. |
| Use a real-calling default Answer | `mock(CustomerDirectory.class, CALLS_REAL_METHODS)` | Unstubbed methods **with bodies** can run for real; abstract methods still have no real logic to invoke. |
| Use a spy on an implementation | `spy(new InMemoryDirectory())` | Most unstubbed methods run on the spy object as a partial mock. |

Choose the **narrowest** option sufficient for the scenario. If you want to test the logic of a default method, enable only the needed method on the mock and explicitly stub its abstract dependencies. If you want to test collaboration with a stateful implementation, a spy or fake may fit better, provided all real side effects are controlled.

### `thenCallRealMethod()` and `doCallRealMethod()` Are Not Always Identical

On a **pure mock**, `when(mock.defaultMethod(...)).thenCallRealMethod()` is usually readable because an unstubbed mock does not run the real body during configuration. On a **spy**, the expression inside `when(...)` can **call the real method immediately during stub setup**, causing unintended state changes, exceptions, or I/O. In that case, prefer:

~~~java
doCallRealMethod().when(spyObject).method(arguments);
~~~

Distinguish **stub configuration time** from **actual invocation time**. `doCallRealMethod` does not execute the real method simply because the setup line executes; the real method runs when a matching call occurs.

## 4. Complete Example: Java Defaults vs. Real Behavior on a Mock

Let us build a simple `RegistrationService`. It determines whether an email can still be registered based on `CustomerDirectory.isRegistered(...)`. The service under test is the **real object**; the directory can be a mock, a mock configured to call real methods, or a spy.

The example uses **Java 17**, JUnit Jupiter, and Mockito. In a Maven project with a test runner supporting JUnit Platform, test dependencies can be declared as:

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

This is merely an illustrative set of versions, not necessarily the latest releases. Real projects should use build-managed versions along with a JUnit Jupiter-compatible Surefire plugin or Gradle setup.

Create `src/test/java/demo/InterfaceDefaultMethodTest.java`:

~~~java
package demo;

import java.util.HashMap;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class InterfaceDefaultMethodTest {

    record Customer(String email) {}

    interface CustomerDirectory {
        // Abstract: contract only, no method body.
        Optional<Customer> findByEmail(String normalizedEmail);

        default String normalize(String rawEmail) {
            Objects.requireNonNull(rawEmail, "rawEmail");
            return rawEmail.strip().toLowerCase(Locale.ROOT);
        }

        default boolean isRegistered(String rawEmail) {
            String normalized = normalize(rawEmail);
            return findByEmail(normalized).isPresent();
        }
    }

    static final class RegistrationService {
        private final CustomerDirectory customers;

        RegistrationService(CustomerDirectory customers) {
            this.customers = customers;
        }

        boolean canRegister(String rawEmail) {
            return !customers.isRegistered(rawEmail);
        }
    }

    static final class InMemoryDirectory implements CustomerDirectory {
        private final Map<String, Customer> customers = new HashMap<>();

        void put(Customer customer) {
            customers.put(customer.email(), customer);
        }

        @Override
        public Optional<Customer> findByEmail(String normalizedEmail) {
            return Optional.ofNullable(customers.get(normalizedEmail));
        }
        // Both interface default methods are inherited.
    }

    @Mock
    CustomerDirectory directory;

    @Test
    void plainMockDoesNotExecuteDefaultMethodBodies() {
        assertNull(directory.normalize(" LAN@EXAMPLE.COM "));
        assertFalse(directory.isRegistered(" LAN@EXAMPLE.COM "));

        // This demonstrates mock behavior, not a business logic check.
        RegistrationService service = new RegistrationService(directory);
        assertTrue(service.canRegister(" LAN@EXAMPLE.COM "));
    }

    @Test
    void thenCallRealMethodUsesNestedDefaultsAndStubbedAbstractMethod() {
        // Both default methods normalize and isRegistered must be enabled.
        when(directory.normalize(anyString()))
            .thenCallRealMethod();
        when(directory.isRegistered(anyString()))
            .thenCallRealMethod();

        // The abstract method cannot run for real on this mock.
        when(directory.findByEmail("lan@example.com"))
            .thenReturn(Optional.of(new Customer("lan@example.com")));

        RegistrationService service = new RegistrationService(directory);

        assertFalse(service.canRegister(" LAN@EXAMPLE.COM "));
        verify(directory).isRegistered(" LAN@EXAMPLE.COM ");
        verify(directory).normalize(" LAN@EXAMPLE.COM ");
        verify(directory).findByEmail("lan@example.com");
    }

    @Test
    void doCallRealMethodEnablesOneDefaultMethod() {
        doCallRealMethod()
            .when(directory).normalize(anyString());

        assertEquals("lan@example.com",
            directory.normalize(" LAN@EXAMPLE.COM "));

        verify(directory).normalize(" LAN@EXAMPLE.COM ");
    }

    @Test
    void callsRealMethodsRunsUnstubbedDefaultImplementations() {
        CustomerDirectory defaultAware =
            mock(CustomerDirectory.class, CALLS_REAL_METHODS);

        doReturn(Optional.of(new Customer("lan@example.com")))
            .when(defaultAware).findByEmail("lan@example.com");

        RegistrationService service =
            new RegistrationService(defaultAware);

        assertFalse(service.canRegister(" LAN@EXAMPLE.COM "));
        verify(defaultAware).normalize(" LAN@EXAMPLE.COM ");
        verify(defaultAware).findByEmail("lan@example.com");
    }

    @Test
    void spyUsesRealDefaultsButCanOverrideOneDependency() {
        InMemoryDirectory original = new InMemoryDirectory();
        original.put(new Customer("lan@example.com"));
        InMemoryDirectory observed = spy(original);

        RegistrationService service = new RegistrationService(observed);
        assertFalse(service.canRegister(" LAN@EXAMPLE.COM "));

        // On a spy, prefer doReturn when overriding stateful behavior.
        doReturn(Optional.empty())
            .when(observed).findByEmail("lan@example.com");

        assertTrue(service.canRegister(" LAN@EXAMPLE.COM "));
        verify(observed, times(2)).findByEmail("lan@example.com");
    }
}
~~~

**Independent tests** follow the default JUnit Jupiter lifecycle. `MockitoExtension` initializes `@Mock CustomerDirectory directory` for the tests that use it. Tests that create `defaultAware` or their own spy do not rely on a mock from a prior test.

In a Maven project with Surefire supporting JUnit Jupiter, run:

~~~powershell
mvn -Dtest=InterfaceDefaultMethodTest test
~~~

The expected result for this example is **5 tests, 0 failures, 0 errors**. This is expected from the sample code rather than an observed build run in the workspace.

## 5. Why Must Both Default Methods Be Enabled When One Calls the Other?

In the example above, `isRegistered(...)` calls `normalize(...)` and `findByEmail(...)` on the current instance:

~~~java
default boolean isRegistered(String rawEmail) {
    String normalized = normalize(rawEmail);
    return findByEmail(normalized).isPresent();
}
~~~

When the real body of `isRegistered(...)` executes **on a Mockito mock**, those nested calls still pass through the mock's dispatch mechanism. Mockito **does not automatically enable the real body of `normalize(...)`** simply because it was called from a default method running for real.

If you only stub:

~~~java
when(directory.isRegistered(anyString())).thenCallRealMethod();
~~~

then `normalize(...)` can still return `null` on a regular mock; `findByEmail(null)` may receive a default answer or an unintended stub. The outcome can easily become `false` or fail elsewhere, failing to actually test the email normalization rule.

To uphold the test's assumptions, handle **all points that genuinely affect the decision**:

~~~java
when(directory.normalize(anyString())).thenCallRealMethod();
when(directory.isRegistered(anyString())).thenCallRealMethod();
when(directory.findByEmail("lan@example.com"))
    .thenReturn(Optional.of(new Customer("lan@example.com")));
~~~

Not every method needs to run for real. For instance, `findByEmail(...)` is abstract, so **deliberately stub its result** instead of trying to invoke a non-existent body. This style also makes the mocked data and the real code behavior immediately clear to anyone reading the test.

### What Does `CALLS_REAL_METHODS` Solve?

When you create:

~~~java
CustomerDirectory directory =
    mock(CustomerDirectory.class, CALLS_REAL_METHODS);
~~~

unstubbed default methods such as `normalize` and `isRegistered` can run their real implementations consistently without enabling each method individually. However, `findByEmail` remains abstract; Mockito applies its default answer mechanism for that type if unstubbed, such as returning `Optional.empty()` for standard `Optional`.

**Do not infer that `CALLS_REAL_METHODS` turns an interface mock into a real repository.** It does not access a database, instantiate implementations of abstract methods, or verify real data. Whenever an abstract method's result drives a business branch, stub it explicitly or use a fake/real adapter at the appropriate test level.

## 6. `thenCallRealMethod` vs. `doCallRealMethod`: Which Syntax to Choose?

For a default method, both syntaxes can produce the same effect when calls match:

~~~java
// On a regular mock: clear intent to run the default method.
when(directory.normalize(anyString()))
    .thenCallRealMethod();
~~~

~~~java
// Setup using the do...when family:
doCallRealMethod()
    .when(directory).normalize(anyString());
~~~

The difference lies in **how the call is evaluated during stubbing**. On a regular mock using `RETURNS_DEFAULTS`, `when(...)` does not run the default body while setting up the stub. On a spy or a mock already using `CALLS_REAL_METHODS`, `when(target.normalize(anyString()))` **can invoke the real body during the Arrange phase**.

In the `normalize(...)` example, calling the real method with dummy matcher data might produce results not reflecting valid emails; in other default methods, it could throw exceptions, mutate state, or trigger I/O. Therefore, when the test **must not run real code during configuration**, prefer `doCallRealMethod(...)`, or `doReturn(...)` if replacing the return value.

Notes:

- `thenCallRealMethod()` does not create a body for an abstract method.
- `doCallRealMethod()` does not create a body for an abstract method either.
- An unstubbed method on a spy **already tends to call the real implementation**; adding `doCallRealMethod` is not always necessary.
- If the test only needs a controlled return value, use `thenReturn(...)` on a regular mock or `doReturn(...)` on a spy instead of unnecessarily running real code.

## 7. Spying an Implementation: Which Real Code Gets Called?

When creating `spy(new InMemoryDirectory())`, unstubbed methods behave like a partial mock. If `InMemoryDirectory` does not override `normalize` and `isRegistered`, they use the **default implementations inherited from `CustomerDirectory`**. If an implementing class overrides a default method, a real call on the spy uses the **implementation selected by Java dispatch**, rather than forcing the interface's default body.

Example:

~~~java
class DirectoryWithOverride implements CustomerDirectory {
    @Override
    public Optional<Customer> findByEmail(String email) {
        return Optional.empty();
    }

    @Override
    public String normalize(String email) {
        return "custom:" + email.strip();
    }
}
~~~

If you spy an instance of `DirectoryWithOverride` and invoke the unstubbed `normalize(...)`, the result comes from the **class's override**, not `CustomerDirectory.normalize(...)`. That is Java polymorphism. Never assume "real method" always means "run the interface's original default method."

Another caveat: a Mockito spy may **copy object state when the spy is created**, rather than always delegating directly to the original instance. After `spy(original)`, interact with and assert against the spy passed to the real service; do not assume subsequent mutations on `original` automatically sync with the spy.

For implementations holding network clients, files, or transactions, unstubbed methods on a spy can still call real infrastructure. A safer approach is usually keeping the **real service** and mocking the **dependency ports**; use a spy only when you genuinely need to test part of an implementation.

## 8. Verify Real Behavior, Do Not Lock Tests to Every Internal Call

When testing `RegistrationService.canRegister(...)`, the meaningful business outcome is:

~~~java
assertFalse(service.canRegister(" LAN@EXAMPLE.COM "));
~~~

If the scenario requires ensuring the email was normalized before lookup, verifying at the lookup boundary is also reasonable:

~~~java
verify(directory).findByEmail("lan@example.com");
~~~

However, **not every default method call needs to be verified**. If `isRegistered` changes its implementation to call a different static helper while still querying the same normalized email and returning the same result, the test should not break simply because an internal helper changed.

For multi-parameter calls, if an argument matcher is used for one argument, every argument in the **same call** must use a matcher. For complex objects where multiple fields need inspection, `ArgumentCaptor` can capture the argument passed by the service for clear assertions. Yet for a specific string like `"lan@example.com"`, verifying with the literal is usually easiest to read.

Checks like `verifyNoMoreInteractions(directory)` can make tests brittle: default methods calling one another generate additional interactions on the mock. Impose "no more interactions" only when it is a genuine contractual constraint, not to count every implementation step.

## 9. Common Errors and Misconceptions

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Default method returns `null`/`false` unlike real code | Regular mock uses default return values for unstubbed calls. | Deliberately use `thenCallRealMethod`, `doCallRealMethod`, or `CALLS_REAL_METHODS`. |
| Outer default method runs for real, but result is still wrong | An inner default method or abstract method still returns the mock's default answer. | Stub/enable the nested calls that affect the business outcome. |
| Error when trying to call real body on an abstract method | The method has no body to execute. | Use `thenReturn/doReturn`, a fake implementation, or a real adapter when appropriate. |
| Exception occurs immediately at `when(spy.method())` | The spy ran the real implementation during setup. | Use `doReturn` or `doCallRealMethod` as intended. |
| Stub does not apply to a different email | Arguments did not match the stubbed condition. | Use concrete values or appropriate matchers; avoid overly broad assumptions. |
| `UnnecessaryStubbingException` under MockitoExtension | A stub was unused in the test, or execution took an unexpected branch. | Keep stubs only in tests that need them and remove redundant setup. |
| Spy returns different results from the original implementation | Spy state is out of sync with the original object, or a method was stubbed. | Inject the spy itself and check state and real/mock boundaries. |
| Test passes, but real database fails | Mock only proves how the service handles configured responses. | Add contract or integration tests for the real repository/adapter. |

### Why Avoid Hiding All Business Logic Inside Default Methods?

A small default method for simple normalization or delegation can make sense. Once it starts accumulating multiple branches, opening connections, or managing transactions, mixing mocked abstract dependencies with real default methods becomes hard to follow. Consider extracting complex logic into a **class/service with injected dependencies**, and testing that class as a real object.

Interface default methods are a feature of the **Java type system**; Mockito merely provides modes to control them in tests. Choosing between a mock, stub, spy, or fake should stem from the contract you need to prove, not from whichever Mockito API has shorter syntax.

## 10. Self-Check Practice Exercises

Starting from `InterfaceDefaultMethodTest` in Section 4, try each case in independent tests:

1. **Observe a regular mock:** call `directory.normalize(" LAN@EXAMPLE.COM ")` without stubbing and predict the output. Compare with the real default code to explain why the two behaviors differ.
2. **Enable only one default method:** enable `isRegistered` with `thenCallRealMethod` without enabling `normalize`, then check the result and lookup call. Explain the risk of passing `null` into the abstract method.
3. **Enable the full chain:** use `doCallRealMethod` for both `normalize` and `isRegistered`, stub `findByEmail("lan@example.com")` to return `Optional.of(customer)`, and confirm `canRegister(...)` is `false`.
4. **Switch the default Answer:** create a mock with `CALLS_REAL_METHODS`, leave `findByEmail` unstubbed, and observe the default result. Then stub an existing email and compare the business branch before and after stubbing.
5. **Test a class override:** create `DirectoryWithOverride`, spy it, and call `normalize(...)`. Compare the output with the interface's default implementation.
6. **Check against brittle tests:** remove verifications that merely assert internal helpers outside the contract, keeping output assertions and the normalized email lookup check.

**Completion criteria:** the learner distinguishes a **Java default method with a real body** from a **Mockito mock's default answer behavior**, knows how to activate real implementations using `thenCallRealMethod`/`doCallRealMethod` or `CALLS_REAL_METHODS`, and understands why a default method calling other abstract/default methods still requires configuring the corresponding test double behavior.

**Remember:** **default methods do not automatically run on a regular Mockito mock**. When you truly need to test an interface's default code, explicitly specify which methods run for real, stub abstract dependencies with business data, and assert outcomes or important interactions. With spies and `CALLS_REAL_METHODS`, always weigh the impact of real code execution, state, and test fragility during refactoring.
