# Stubbing with Generics and Type Inference

## 1. Why Do Generics Matter When Stubbing with Mockito?

In Java unit tests, **Mockito** provides mocks to isolate repositories, HTTP clients, or dependency ports. With `when(...).thenReturn(...)`, a test specifies what a mock method will return. When methods use **generics** such as `Repository<User>`, `Optional<User>`, or `List<User>`, the Java compiler must infer the right types on both sides of the stubbing call.

Consider a repository whose element type is `User`:

~~~java
interface Repository<T> {
    Optional<T> findById(String id);
    T save(T value);
}

record User(String id, String email) {}
~~~

With a properly typed mock, Java can verify stub results at compile time:

~~~java
Repository<User> users = mock(Repository.class); // Unchecked warning.

User lan = new User("u-1", "lan@example.com");
when(users.findById("u-1")).thenReturn(Optional.of(lan));
when(users.save(lan)).thenReturn(lan);
~~~

The snippet above illustrates return types, though calling `mock(Repository.class)` triggers an unchecked generic warning. In JUnit 5 tests, prefer `@Mock Repository<User> users` with `MockitoExtension` as shown in the complete example in Section 3 to avoid manual casts. **Do not use the raw type `Repository`** when you can specify the `User` type argument.

This protection comes from **Java's static type checking**, not from Mockito checking every generic detail at runtime. Java uses *type erasure*, so type arguments like `User` in `List<User>` are not preserved intact for most runtime operations.

## 2. Cases Requiring Type Inference

| API Declaration | Type Mockito Must Return | Points to Note |
| --- | --- | --- |
| `User find(String id)` | `User` | Stub with the exact domain object. |
| `Optional<User> find(String id)` | `Optional<User>` | Do not return `User` directly or `Optional<String>`. |
| `List<User> all()` | `List<User>` | List elements must also be typed as `User` at compile time. |
| `T save(T value)` on `Repository<User>` | `User` | `T` is already bound to `User` when using the repository. |
| `<T> T decode(String body, Class<T> type)` | Depends on the `Class<T>` passed | `User.class` infers `T = User`; `Order.class` infers `T = Order`. |
| `<T> Optional<T> decodeOptional(String, Class<T>)` | Corresponding `Optional<T>` | Nested types are still checked at compile time. |

The two common sources of inference are **interface type parameters** (`Repository<User>`) and **method-level type parameters** (`<T> T decode(...)`). In both cases, the type in `thenReturn` must be compatible with the return type of the call inside `when`.

## 3. Self-Contained Example: Mocking a Generic Repository and a Generic Method

Consider a user-import feature. `ImportService` decodes payload data, checks whether the user already exists, and then asks to save the new user. To test that logic, we use:

- `Repository<User>`: one generic interface specialized for `User`.
- `Decoder`: a port with a generic method `<T> T decode(String, Class<T>)`.
- `@Mock`: creates two mocks in JUnit Jupiter; **`ImportService` remains the real object**.
- `@Captor`: inspects the `List<User>` passed to the storage port.

The example uses Java 17, JUnit Jupiter, and Mockito. Reference Maven test dependencies:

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

These are illustrative versions, not implying the latest release. The project needs a test runner supporting JUnit Jupiter; a compatible Maven Surefire version or Gradle's `useJUnitPlatform()` works.

Create `src/test/java/demo/GenericStubbingTest.java`:

~~~java
package demo;

import java.util.List;
import java.util.Optional;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Captor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.anyList;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class GenericStubbingTest {

    record User(String id, String email) {}

    interface Repository<T> {
        Optional<T> findById(String id);
        List<T> saveAll(List<T> entities);
    }

    interface Decoder {
        <T> T decode(String payload, Class<T> targetType);
    }

    static final class ImportService {
        private final Repository<User> users;
        private final Decoder decoder;

        ImportService(Repository<User> users, Decoder decoder) {
            this.users = users;
            this.decoder = decoder;
        }

        List<User> importOne(String payload) {
            User user = decoder.decode(payload, User.class);

            if (users.findById(user.id()).isPresent()) {
                return List.of();
            }

            return users.saveAll(List.of(user));
        }
    }

    @Mock
    Repository<User> users;

    @Mock
    Decoder decoder;

    @Captor
    ArgumentCaptor<List<User>> savedBatch;

    @Test
    void importsNewUserAndCapturesTypedList() {
        User lan = new User("u-1", "lan@example.com");

        // Class<User> binds decode's T to User.
        when(decoder.decode("payload-1", User.class))
            .thenReturn(lan);

        // Repository<T>'s T is already bound to User.
        when(users.findById("u-1"))
            .thenReturn(Optional.empty());
        when(users.saveAll(anyList()))
            .thenReturn(List.of(lan));

        ImportService service = new ImportService(users, decoder);
        List<User> result = service.importOne("payload-1");

        assertEquals(List.of(lan), result);
        verify(users).saveAll(savedBatch.capture());
        assertEquals(List.of(lan), savedBatch.getValue());
    }

    @Test
    void doesNotSaveExistingUser() {
        User lan = new User("u-1", "lan@example.com");
        when(decoder.decode("payload-1", User.class))
            .thenReturn(lan);
        when(users.findById("u-1"))
            .thenReturn(Optional.of(lan));

        ImportService service = new ImportService(users, decoder);
        assertTrue(service.importOne("payload-1").isEmpty());

        verify(users, never()).saveAll(anyList());
    }
}
~~~

Both tests run the real `ImportService`; the two collaborators are mocks. In the first test, `@Captor ArgumentCaptor<List<User>>` lets us retrieve the list passed to `saveAll` without a raw cast from `List.class`. The second test does not stub `saveAll` because the "already exists" branch must not call the storage port.

Run with Maven Surefire configured for JUnit Jupiter:

~~~powershell
mvn -Dtest=GenericStubbingTest test
~~~

Expected result: **2 tests run, 0 failures, 0 errors**. The example opens no database, HTTP, or external service connections; green tests only prove the service responds accurately to the mocked outcomes.

## 4. How Interface Generics and Method Generics Differ

With `Repository<T>`, the type parameter is fixed when declaring the variable or field:

~~~java
@Mock Repository<User> users;
~~~

Here, the signature `Optional<T> findById(...)` resolves to `Optional<User>`. Therefore, the line below is **type-invalid** and must be rejected by the compiler:

~~~java
// DOES NOT COMPILE: Optional<String> is not Optional<User>.
// when(users.findById("u-1"))
//     .thenReturn(Optional.of("not a User"));
~~~

With a generic method:

~~~java
interface Decoder {
    <T> T decode(String payload, Class<T> targetType);
}
~~~

`T` is inferred **per call**:

~~~java
record Order(String id) {}

Decoder decoder = mock(Decoder.class);
User user = new User("u-1", "lan@example.com");
Order order = new Order("o-1");

when(decoder.decode("user-json", User.class)).thenReturn(user);
when(decoder.decode("order-json", Order.class)).thenReturn(order);
~~~

`User.class` has type `Class<User>` and `Order.class` has type `Class<Order>`, so the compiler infers `T = User` and `T = Order` respectively. Using one `Decoder` for multiple types does not mean the mock loses typing on individual Java calls.

When an expression is complex and Java reports a type-inference error, you can **explicitly supply the method's type witness**:

~~~java
when(decoder.<User>decode("user-json", User.class))
    .thenReturn(user);
~~~

Writing `<User>` makes the intent explicit, though it is usually unnecessary when `Class<User>` already supplies enough information. Do not add type witnesses to every call mechanically.

## 5. How Argument Matchers Affect Type Inference

Mockito uses matchers such as `any()`, `anyList()`, `eq(...)`, or `argThat(...)` to specify argument-matching criteria. Matchers are themselves generic Java methods, so pay close attention to inferred types.

### Typed Matchers in Generic Calls

~~~java
User lan = new User("u-1", "lan@example.com");

when(decoder.decode(anyString(), eq(User.class)))
    .thenReturn(lan);
~~~

`eq(User.class)` keeps the second parameter typed as `Class<User>`; the compiler has what it needs to pick `T = User`. Whenever matchers are used in a call, **all arguments must use matchers**; the following is an invalid mix:

~~~java
// WRONG at stubbing execution: mixing a matcher with a raw argument.
// when(decoder.decode(anyString(), User.class)).thenReturn(lan);
~~~

### For Collections, Use Matching Collection Matchers

~~~java
when(users.saveAll(anyList())).thenReturn(List.of(lan));
~~~

On `Repository<User>`, the `saveAll` parameter is `List<User>`. `anyList()` provides a matcher for a compatible list and works well when you only care that the service passed *a list*. If which exact users the list contains is a business requirement, check it with `verify`, `argThat`, or `ArgumentCaptor<List<User>>`.

You can provide an explicit type argument to the matcher when the compiler needs assistance:

~~~java
when(users.saveAll(
        org.mockito.ArgumentMatchers.<User>anyList()))
    .thenReturn(List.of(lan));
~~~

Here `<User>` specifies **the element type used by the compiler for checking**, not an instruction for Mockito to inspect every list element at runtime. Standard `anyList()` also does not match `null`; if you want to simulate `null`, verify clearly why that input is contractually valid.

### When Overloads Exist

If an API has multiple overloads or nested generics where `any()` makes the call ambiguous, choose an appropriately typed matcher such as `any(User.class)` or `ArgumentMatchers.<User>any()`. Still, avoid increasing API complexity solely to fit stubbing: clear interfaces with concrete arguments make both production code and tests easier to understand.

## 6. `Optional<T>`, `List<T>`, and Nested Types

Nested types express contracts precisely. For example:

~~~java
interface SearchPort<T> {
    Optional<List<T>> search(String query);
}

@Mock
SearchPort<User> searchPort;
~~~

With `SearchPort<User>`, the result of `search(...)` is `Optional<List<User>>`:

~~~java
User lan = new User("u-1", "lan@example.com");

when(searchPort.search("java"))
    .thenReturn(Optional.of(List.of(lan)));

when(searchPort.search("none"))
    .thenReturn(Optional.empty());
~~~

The two stubs describe **having a result list** and **having no result**. `Optional.empty()` is inferred as `Optional<List<User>>` from the `thenReturn` context. Never accidentally return `null` if the port's contract promises to always return an `Optional`.

Key distinctions:

| Value | Common Interpretation |
| --- | --- |
| `Optional.empty()` | No result found, per the `Optional` return contract. |
| `Optional.of(List.of())` | A `List` value is present, and that list is empty. |
| `null` | Not an `Optional`; may violate the contract and cause `NullPointerException`. |

Choose stubbing matching the **semantics of the real dependency**. The fact that code compiles does not prove the test's state representation matches the external system.

## 7. Wildcards, Raw Types, and Limitations of Type Erasure

### Why Avoid Raw Types?

The following loses generic type information:

~~~java
// Not recommended: Repository is a raw type.
Repository rawRepository = mock(Repository.class);
~~~

With a raw type, the compiler struggles to check `T` and emits `unchecked` warnings. A test can accidentally stub a list of the wrong type or save the wrong kind of object. Prefer fully typed fields such as `@Mock Repository<User> users`. Do not place `@SuppressWarnings("unchecked")` across an entire test class just to hide this lack of safety.

### What Does Type Erasure Mean?

Java checks `List<User>` at compile time, yet at runtime the `User` element type is not preserved as a `Class<List<User>>`. Mockito can check the outer returned object type at runtime, but cannot guarantee every element inside a list is the right type once raw casts or unsafe code are introduced.

Thus, the following is an example of **bad stub data sneaking past when type safety is deliberately bypassed**:

~~~java
// Example NOT TO DO: raw typing to bypass generic checks.
// List wrong = List.of("not-a-user");
// when(users.saveAll(anyList())).thenReturn(wrong);
~~~

The compiler will warn, or code will fail later when treating an element as `User`. The fix is to keep `List<User>` intact from the beginning and supply proper test data.

### Wildcards and Capture Conversion

On a method returning `List<? extends Number>`, a stubbing expression can hit errors due to **wildcard capture**: the compiler treats the `?` type at the call site as a specific unknown type. When hitting inference errors with wildcards, do not rush to cast to a raw type or use `doReturn` solely to get past the compiler, because that weakens type safety.

Consider using an explicitly typed intermediate variable, adjusting the API to return a type suited to callers, or using `thenAnswer` if the answer truly needs dynamic computation. Verify each option with your project's compiler. The goal is clarifying the contract, not forcing tests past type constraints with unsafe casts.

## 8. When Is `thenAnswer(...)` Better Than `thenReturn(...)`?

`thenReturn(...)` works when the test needs a fixed value. If you want the result to depend on passed arguments while preserving generics, `thenAnswer(...)` can return a value derived from the actual invocation:

~~~java
when(users.saveAll(anyList()))
    .thenAnswer(invocation -> invocation.getArgument(0));
~~~

In the `Repository<User>` context, `saveAll` returns `List<User>` and `getArgument(0)` retrieves the input list. This is convenient when the fake port is assumed to return the list it received.

Even so, the `Answer` above **does not simulate real database transactions or ID generation**. If the real adapter modifies data before returning it, the test must model that exact contract. Do not pack complex logic into `Answer` just to create a hard-to-follow fake; when state must persist across multiple calls, a dedicated fake can be clearer.

## 9. Just-Enough Interaction Testing with Generics

In the user-import example, asserting `verify(users).saveAll(savedBatch.capture())` makes sense because persisting the exact batch of users is a **business effect**. Conversely, you do not need to verify every getter call, every internal transformation step, or add `verifyNoMoreInteractions(...)` out of habit. Those assertions make tests brittle on refactor without adding proof of real requirements.

Guiding principles:

1. **Keep data types faithful to the contract:** `Repository<User>`, `Optional<User>`, `List<User>` clear from start to finish.
2. **Put concrete data in stubs when it matters:** `when(users.findById("u-1"))` pinpoints the exact object being looked up.
3. **Choose typed matchers:** use `anyList()` or `eq(User.class)` in the right places; avoid broad matchers when argument values matter.
4. **Use captors for boundary-crossing data:** `@Captor ArgumentCaptor<List<User>>` verifies the saved elements, though it does not run a real database.
5. **Update stubs when contracts change:** moving from `Optional<T>` to a result wrapper or from exceptions to failure results requires reflecting that change in tests.
6. **Add integration tests at real ports:** mocks do not prove generic JSON mapping, database queries, validation, or external service compatibility.

## 10. Practice Exercises

Starting from `GenericStubbingTest`, perform the following:

1. Replace user `lan` with `minh` in the import test, updating `id`, `payload`, and corresponding stubbing. Observe how the `User` type stays consistent throughout.
2. Try passing `Optional.of("wrong type")` to `thenReturn` on `users.findById(...)`. The compiler must reject `Optional<String>` in place of `Optional<User>`. Restore `Optional.of(lan)`.
3. Add a generic call returning `Order` via `Decoder` and stub `decode(..., Order.class)` in another test. Explain why the compiler infers `T` independently for each call.
4. Replace `anyList()` with `ArgumentMatchers.<User>anyList()` in the `saveAll` stub and compare code clarity. Use `@Captor` to verify the exact data passed to `saveAll`.
5. Switch `findById("u-1")` from `Optional.empty()` to `Optional.of(lan)` and confirm the service does not call `saveAll`. This is a more meaningful business check than verifying every internal step.

**Remember:** Generics in Mockito should first be understood as **Java type contracts**. `thenReturn` accepts values matching the inferred return type of the `when` call; `Repository<User>` fixes `T` at the interface level, while `<T> T decode(...)` infers `T` per invocation. Maintaining explicit types on stubs, matchers, and captors catches bugs early while keeping unit tests focused on the real object's decisions and meaningful interactions.
