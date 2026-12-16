# `WrongTypeOfReturnValue`, Generics, and Spy Configuration

In Java unit tests, Mockito often catches stubbing errors right where we configure the mock. A very confusing message is `WrongTypeOfReturnValue`: a method supposed to return `Customer`, `int`, or `Optional<Customer>` is given an incompatible value. Sometimes the error appears after a `when(spy.method()).thenReturn(...)` line that looks completely valid under Java types, making the test author suspect Mockito, generics, or another mock not even mentioned in the assertion.

To diagnose accurately, separate **three mechanisms**:

1. **The method's return-type contract** at runtime: Mockito is not allowed to return `String` from a method returning `int` or `Customer`.
2. **How Java handles generics**: type erasure, compiler-inserted casts, concrete generic return types, and bridge methods can cause `WrongTypeOfReturnValue` or `ClassCastException` to surface at different points.
3. **How spies are stubbed**: `when(spy.method())` **runs the real method during setup**. The real method can throw errors, access I/O, or call other mocks, complicating diagnosis.

This lesson belongs to the **Troubleshooting** chapter of module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. We will use Java 17, JUnit 5, and Mockito to identify causes, reproduce errors in a controlled manner, fix with `doReturn(...).when(spy)` when appropriate, and prefer test doubles at dependency boundaries rather than spying the logic under test. This approach aligns with the module's goal: using mocks, stubs, fakes, spies, argument matchers, `verify`, and `ArgumentCaptor` just enough without making tests brittle during refactoring.

## 1. What Does `WrongTypeOfReturnValue` Actually Say?

`WrongTypeOfReturnValue` is a **Mockito misuse** exception, usually appearing when Mockito detects that **a stub's return value is incompatible with the return type of the method it is configuring or invoking**.

An illustrative message:

```text
org.mockito.exceptions.misusing.WrongTypeOfReturnValue:
String cannot be returned by count()
count() should return int
```

Read the message in two halves:

- **`String cannot be returned`:** the value the test tried to give the mock has an invalid type.
- **`count() should return int`:** the invocation Mockito is processing has a contract to return `int`, not `String`.

**Do not automatically conclude** that the production implementation of `count()` is wrong. Many cases stem from **test setup**: stubbing the wrong type, using raw generics, a spy running real methods during `when`, or stubbing and invoking the same mock across threads.

Situations to distinguish:

| Symptom | Possibility to check |
| --- | --- |
| `String cannot be returned by count(); count() should return int` | Stub data does not match the actual return type |
| Compiler reports `thenReturn(...)` does not accept the argument | Java caught the mismatch at compile time; no Mockito runtime error yet |
| `ClassCastException` when extracting from a generic container | Inner element type is wrong after type erasure or raw/unchecked API usage |
| `IndexOutOfBoundsException`, `NullPointerException` right on `when(spy...)` | The spy's real method executed during setup |
| Message mentions **another mock's method** | The spy may have called a nested mock while recording the stubbing |
| Test only fails under parallel/full-suite execution | Shared state/mock, concurrent setup, or resource lifecycle is suspect |

**Diagnostic goal:** pinpoint which exact invocation is being stubbed, what value was supplied, that method's true return type, and whether any real method executed during setup.

## 2. Reproducing Return-Type Errors on a Plain Mock

First, let us create a **simple and deliberately wrong** example to see that the error does not necessarily involve a spy.

```java
interface CounterPort {
    int count();
}
```

With the compile-time type-checked stubbing API:

```java
CounterPort counter = mock(CounterPort.class);

when(counter.count()).thenReturn(7);     // Valid: int/Integer.
// when(counter.count()).thenReturn("7"); // Does not compile.
```

Java already knows `count()` returns `int`, so passing a `String` argument to `thenReturn` is rejected. This is an advantage of `when(...).thenReturn(...)` when clear type signatures exist.

However, `doReturn(Object)` accepts an object that the compiler cannot yet check for compatibility against the return type of the invocation selected afterward:

```java
import org.junit.jupiter.api.Test;
import org.mockito.exceptions.misusing.WrongTypeOfReturnValue;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.mock;

class WrongReturnTypeTest {
    @Test
    void rejectsStringAsReturnValueOfIntMethod() {
        CounterPort counter = mock(CounterPort.class);

        assertThrows(WrongTypeOfReturnValue.class,
            () -> doReturn("seven").when(counter).count());
    }
}
```

This deliberately wrong example can run as an **API diagnostic** test: Mockito detects that `String` cannot be the return value of `count()`.

Fix with:

```java
CounterPort counter = mock(CounterPort.class);
when(counter.count()).thenReturn(7);
// Or, when doXxx is genuinely needed:
doReturn(7).when(counter).count();
```

Do not use `doReturn` to "bypass" type safety in every test. **For plain mocks and side-effect-free value-returning methods**, `when(...).thenReturn(...)` is usually clearer and safer. `doReturn` is primarily useful with spies or special stubbing scenarios.

## 3. Spies Differ from Plain Mocks in **Execution Timing**

A normal Mockito mock does not run real method bodies when calling unstubbed methods. A **spy**, by contrast, runs real method bodies unless configured otherwise.

Example of a class reading from a map:

```java
import java.util.HashMap;
import java.util.Map;

final class PriceCache {
    private final Map<String, Integer> prices = new HashMap<>();

    int findVnd(String sku) {
        Integer price = prices.get(sku);
        if (price == null) {
            throw new IllegalStateException("Price not found: " + sku);
        }
        return price;
    }

    void put(String sku, int amountVnd) {
        prices.put(sku, amountVnd);
    }
}
```

Here is the **dangerous** way to stub a spy:

```java
PriceCache spyCache = spy(new PriceCache());

when(spyCache.findVnd("SKU-404")).thenReturn(25_000);
```

Actual execution sequence:

1. Java must evaluate the argument to `when(...)`.
2. It calls `spyCache.findVnd("SKU-404")` **right during setup**.
3. Because the spy has no stub for that call yet, the real method runs.
4. `prices` does not contain `SKU-404`, so the method throws `IllegalStateException`.
5. `thenReturn(25_000)` never gets configured.

The error here is `IllegalStateException` from the **real method**, not `WrongTypeOfReturnValue`. This matters: **do not lump every failure during `when(spy...)` into one single cause**.

### Fixing with `doReturn(...).when(spy)`

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.when;

class PriceCacheSpyTest {
    @Test
    void avoidsRealLookupDuringStubbing() {
        PriceCache cache = spy(new PriceCache());

        assertThrows(IllegalStateException.class,
            () -> when(cache.findVnd("SKU-404"))
                .thenReturn(25_000));

        // Does not run real findVnd when defining the stub.
        doReturn(25_000).when(cache).findVnd("SKU-404");

        assertEquals(25_000, cache.findVnd("SKU-404"));
    }
}
```

`doReturn(25_000).when(cache).findVnd("SKU-404")` tells Mockito which invocation to stub **without calling the real implementation of `findVnd` at setup time**. When the test calls `cache.findVnd("SKU-404")` later, Mockito returns the stubbed value.

**Yet `doReturn` does not make a wrong type valid.** Writing `doReturn("wrong").when(cache).findVnd("SKU-404")` lets Mockito throw `WrongTypeOfReturnValue` because the method requires `int`. Use `doReturn` to avoid spy side effects, not to skip type checks.

## 4. Tricky Situation: Spy Calls **Another Mock** During `when`

A more confusing version happens when the real method on the spy calls a mocked dependency.

```java
interface RevisionPort {
    int currentRevision();
}

final class ReportBuilder {
    private final RevisionPort revisions;

    ReportBuilder(RevisionPort revisions) {
        this.revisions = revisions;
    }

    String build() {
        return "report-rev-" + revisions.currentRevision();
    }
}
```

Test setup:

```java
RevisionPort revisions = mock(RevisionPort.class);
ReportBuilder builder = spy(new ReportBuilder(revisions));

when(builder.build()).thenReturn("REPORT-STUB");
```

`builder.build()` runs for real while evaluating `when`'s argument because `builder` is a spy. Inside the real method, `revisions.currentRevision()` is called on another mock. This can lead to:

- **Real side effects/exceptions** if the spy method does more work than expected.
- **Stubbing bound to the wrong invocation** in setups with nested mock calls, depending on execution path and how Mockito records invocations. A `WrongTypeOfReturnValue` message may mention the dependency method (`currentRevision()` returning `int`) even though the test line looks like it is stubbing `build()` returning `String`.
- **Confusing outcomes** when the same mock is stubbed/invoked concurrently or setup uses complex callbacks.

This is **a signal to investigate**, not a guarantee that every Mockito version throws the exact same exception on those three lines. The reliable diagnostic approach is identifying which real method executed during stub setup.

If you are forced to spy `ReportBuilder`, write:

```java
doReturn("REPORT-STUB").when(builder).build();
```

Yet if the goal is **testing `ReportBuilder.build()`**, it is better **not to spy the SUT itself**:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class ReportBuilderTest {
    @Test
    void formatsRevisionReturnedByDependency() {
        RevisionPort revisions = mock(RevisionPort.class);
        when(revisions.currentRevision()).thenReturn(12);

        ReportBuilder builder = new ReportBuilder(revisions);

        assertEquals("report-rev-12", builder.build());
    }
}
```

This is a genuine unit test: the report-formatting logic runs for real while the revision number comes from the `RevisionPort` mock. If `build()` were stubbed to `"REPORT-STUB"`, the test would only prove Mockito returns its own stub rather than testing production logic.

## 5. Generics and Type Erasure: Why Can the Error Change Names?

Java generics are largely implemented via **type erasure**. For example:

```java
interface Repository<T> {
    T find(String id);
}

record Customer(String id) {}
```

In source code, `Repository<Customer>.find(...)` is viewed as returning `Customer`. Yet the generic method `T find(...)` after erasure can have a runtime return type of `Object` (here `T` has no explicit bound). The Java compiler inserts a cast wherever a `Customer` is expected.

This creates two different checking layers:

1. **Mockito** sees the runtime contract of the intercepted method and stubbing configuration.
2. **Java** casts the result to `Customer` where the application consumes it.

A wrong-typed value may **not** trigger `WrongTypeOfReturnValue` when stubbing an erased-to-`Object` method, yet causes `ClassCastException` afterward.

### Deliberate Example Using Raw Types

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class RawGenericRepositoryTest {
    @Test
    @SuppressWarnings({"rawtypes", "unchecked"})
    void demonstratesWhyRawGenericStubbingIsUnsafe() {
        Repository<Customer> customers = mock(Repository.class);

        Repository raw = customers;
        // Raw call find() has erased return type Object.
        when(raw.find("C-7")).thenReturn("NOT_A_CUSTOMER");

        assertThrows(ClassCastException.class, () -> {
            Customer customer = customers.find("C-7");
            // Java must cast the return value to Customer.
            customer.id();
        });
    }
}
```

In this example, the typed reference `customers` makes Java expect `Customer`; the raw reference `raw` breaks compiler checks. Method `find` has erased return type `Object`, so Mockito can accept `String` during stubbing, and the program fails when casting upon use.

**Do not adopt deliberately broken examples as production test patterns.** To fix, eliminate raw types:

```java
Repository<Customer> customers = mock(Repository.class);
when(customers.find("C-7")).thenReturn(new Customer("C-7"));
```

In code with `Repository<Customer> customers = mock(Repository.class)`, the compiler may warn about unchecked conversion depending on declaration and version; you can use `@Mock Repository<Customer> customers` with `MockitoExtension` to avoid writing raw mock class literals explicitly in tests.

**Takeaway:** not every generic mismatch produces `WrongTypeOfReturnValue`. If you see `ClassCastException` after calling a generic API, look for raw types, unchecked casts, `Object`-typed stubs, generic containers holding wrong elements, and bridge methods.

## 6. Concrete Return Types and Bridge Methods

Now consider a class implementing a generic interface with a concrete return type:

```java
interface CustomerStore extends Repository<Customer> {}

final class InMemoryCustomerStore implements CustomerStore {
    @Override
    public Customer find(String id) {
        return new Customer(id);
    }
}
```

`InMemoryCustomerStore.find(...)` in source has return type `Customer`. The compiler can generate a **bridge method** to preserve polymorphism after type erasure, because the generic interface still has an erased-to-`Object` signature.

With a reference mocked by the concrete class:

```java
import org.junit.jupiter.api.Test;
import org.mockito.exceptions.misusing.WrongTypeOfReturnValue;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.mock;

class ConcreteGenericReturnTest {
    @Test
    void rejectsReturnValueIncompatibleWithConcreteMethod() {
        InMemoryCustomerStore store = mock(InMemoryCustomerStore.class);

        assertThrows(WrongTypeOfReturnValue.class,
            () -> doReturn("NOT_A_CUSTOMER")
                .when(store).find("C-7"));
    }
}
```

On this invocation path, the method is called through a class whose signature returns `Customer`, so Mockito can immediately verify that `String` is the wrong type. If invoked through a raw generic method `Object find(...)`, the outcome and failure site can differ.

### When Debugging Bridge Methods

If a stack trace mentions a generic method, generic superclass, or unexpected type:

- Check the **declared type of the mock variable**: `Repository<Customer>`, `CustomerStore`, or `InMemoryCustomerStore`?
- Check the **actual method being intercepted** and its return type; in reflection, `Method.isBridge()` distinguishes bridge methods from implementing methods.
- Remove raw casts and generic helpers lacking clear type parameters.
- If using `doReturn` or an `Answer` returning arbitrary objects, try switching to compile-time type-checked `when(...).thenReturn(...)` on **plain mocks**.
- Never hack around errors with `(Customer) (Object) "bad"`; that cast merely shifts the failure elsewhere.

**Note:** exact Mockito bridge-method handling can depend on the mock maker and version. This lesson does not assert a single error message for every bridge scenario; the diagnostic criterion remains the **effective return type of the invocation** and the **value actually returned**.

## 7. Generic Containers: Right `Optional` Class, Wrong Inner Type

A subtle class of errors occurs when the outer return type is **right**, yet the generic value inside is **wrong**. Consider the signature:

```java
import java.util.Optional;

interface CustomerFinder {
    Optional<Customer> findCustomer(String customerId);
}
```

`Optional<Customer>` at runtime is still just `Optional`; the type argument `Customer` does not become an automatic Mockito runtime check on the inner contents.

Deliberately wrong example:

```java
import java.util.Optional;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.mock;

class GenericContainerTest {
    @Test
    void wrongOptionalElementCanFailAfterStubbing() {
        CustomerFinder finder = mock(CustomerFinder.class);

        // doReturn(Object) bypasses Optional<Customer> checks at compile time.
        doReturn(Optional.of("NOT_CUSTOMER"))
            .when(finder).findCustomer("C-7");

        assertThrows(ClassCastException.class, () -> {
            Customer customer =
                finder.findCustomer("C-7").orElseThrow();
            customer.id();
        });
    }
}
```

Mockito sees an `Optional`, meaning the **outer return class is valid**. Yet where the value is extracted as `Customer`, Java casts the element to `Customer` and may throw `ClassCastException`.

Fixed example:

```java
CustomerFinder finder = mock(CustomerFinder.class);
when(finder.findCustomer("C-7"))
    .thenReturn(Optional.of(new Customer("C-7")));
```

The same applies to `List<Customer>`, `Map<String, Customer>`, `CompletionStage<Customer>`, or custom wrappers. Always ensure the **generic contents** obey the contract, not only the outer wrapper class.

**Do not infer:** "Mockito did not throw `WrongTypeOfReturnValue`, so the stub must be right." Java generics can defer the failure until an element is extracted or an async result completes.

## 8. `@Spy`, `@Mock`, and `@InjectMocks` Do Not Share the Same Job

These three annotations often sit side by side in older tests, yet have distinct meanings:

| Annotation | Effect | Risk if misunderstood |
| --- | --- | --- |
| `@Mock` | Creates a mock dependency; unstubbed methods usually return defaults | Assuming real methods are running |
| `@Spy` | Creates/prepares a spy capable of running real methods | `when(spy.method())` causing side effects during setup |
| `@InjectMocks` | Mockito attempts to instantiate/inject `@Mock`/`@Spy` into target | Assuming full Spring DI or that every field was injected successfully |
| `@Captor` | Creates `ArgumentCaptor` to inspect arguments passed to mocks | Using captors to intercept behavior instead of inspecting payloads |

In simple unit tests, **explicit constructor injection is usually clearest**:

```java
RevisionPort revisions = mock(RevisionPort.class);
ReportBuilder sut = new ReportBuilder(revisions);
```

There is no need for `@InjectMocks` to instantiate an object with one constructor and two easy-to-pass dependencies. `@InjectMocks` helps in complex fixtures, yet is not a full DI container: it does not replace Spring's `@Qualifier`, does not invent arbitrary missing dependencies, and does not guarantee valid domain state if constructors/fields lack inputs.

### Spy Annotation with a Pre-Constructed Real Object

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Spy;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.doReturn;

@ExtendWith(MockitoExtension.class)
class AnnotatedPriceCacheTest {
    @Spy
    PriceCache cache = new PriceCache();

    @Test
    void stubsARealSpyWithoutExecutingLookupAtSetup() {
        doReturn(29_000).when(cache).findVnd("SKU-1");

        assertEquals(29_000, cache.findVnd("SKU-1"));
    }
}
```

This is an `@Spy` example with **explicit** initialization. The `new PriceCache()` constructor still runs when the field initializes; `doReturn` only prevents the real `findVnd` method from executing **while setting up the stub**, not the constructor that already ran earlier.

Never use `MockitoExtension` together with `MockitoAnnotations.openMocks(this)` to initialize the same annotations: it can re-create mocks/spies or make teardown confusing.

## 9. Spies Created from an Instance: Do Not Assume They Always Delegate to the Original

When writing:

```java
PriceCache original = new PriceCache();
original.put("SKU-1", 18_000);

PriceCache cacheSpy = spy(original);
```

A regular Mockito spy **is not a simple proxy forwarding every call to the exact `original` object**. It is created from the initial state of the existing instance; subsequent updates through one instance do not automatically synchronize fields on the other.

Example with state held inside the object:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.spy;

class SpyStateCopyTest {
    @Test
    void originalAndSpyAreNotOneSharedMutableObject() {
        PriceCache original = new PriceCache();
        PriceCache cacheSpy = spy(original);

        // Adding/replacing state may not reflect identically;
        // see reference-field note below.
        cacheSpy.put("SKU-1", 18_000);

        assertEquals(18_000, cacheSpy.findVnd("SKU-1"));
    }
}
```

**Watch out for objects containing reference fields.** In `PriceCache`, the `prices` field references a `HashMap`; copying initial state for the spy may still **share the same `Map` instance** with `original`. Thus the test only asserts the spy works with its state, **not** that `original` definitely fails to see new entries.

More accurate rules:

- Mockito typically **does not delegate every call** from the spy to `original`.
- Primitive/immutable fields may exist as copied state.
- Fields referencing resources or collections may **point to the same shared object**.
- Never rely on calling `close()` on both `original` and `spy` without understanding **resource ownership**.
- If a test must mutate state, interact consistently with the **instance under test**; even better, do not spy when you only need a real object.

When needing to stub external dependencies, mocking a `Repository`/`Gateway` via constructor usually causes fewer surprises than spying a complex stateful service.

## 10. Spying a Side-Effecting Constructor: `doReturn` Cannot Save the Constructor

Suppose a production class opens a connection upon construction:

```java
class RemoteLookup {
    RemoteLookup() {
        // Anti-pattern example: constructor may open sockets or read files.
    }

    String fetch(String key) {
        // Real HTTP/DB call in the application.
        return "LIVE:" + key;
    }
}
```

Code:

```java
RemoteLookup lookup = spy(new RemoteLookup());
doReturn("FAKE").when(lookup).fetch("C-7");
```

avoids calling `fetch("C-7")` during setup, yet **does not stop** `new RemoteLookup()` from executing its constructor. If the real constructor opens a socket, the socket may already be open before Mockito builds the spy.

**Design solution:** put external communication behind an interface:

```java
interface RemoteLookupPort {
    String fetch(String key);
}

final class CustomerLabelService {
    private final RemoteLookupPort remote;

    CustomerLabelService(RemoteLookupPort remote) {
        this.remote = remote;
    }

    String labelFor(String customerId) {
        return "Customer: " + remote.fetch(customerId);
    }
}
```

Targeted test:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class CustomerLabelServiceTest {
    @Test
    void buildsLabelWithoutOpeningRemoteConnection() {
        RemoteLookupPort remote = mock(RemoteLookupPort.class);
        when(remote.fetch("C-7")).thenReturn("VIP");

        CustomerLabelService service = new CustomerLabelService(remote);

        assertEquals("Customer: VIP", service.labelFor("C-7"));
    }
}
```

This uses a **mock dependency** rather than spying a real SDK. The test touches no network, and the output reflects `CustomerLabelService`'s real logic.

## 11. `@Spy` Lifecycle: Use One Annotation Initialization Mechanism

JUnit 5 can use `MockitoExtension` as in section 8; the extension initializes `@Mock` and `@Spy` fields and manages strictness checks per config.

If not using the extension, initialize manually:

```java
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mockito.Spy;
import org.mockito.MockitoAnnotations;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.doReturn;

class ManualSpyAnnotationsTest {
    @Spy
    PriceCache cache = new PriceCache();

    private AutoCloseable annotationResources;

    @BeforeEach
    void init() {
        annotationResources = MockitoAnnotations.openMocks(this);
    }

    @AfterEach
    void close() throws Exception {
        if (annotationResources != null) {
            annotationResources.close();
        }
    }

    @Test
    void stubsSpyWithDoReturn() {
        doReturn(12_000).when(cache).findVnd("SKU-1");
        assertEquals(12_000, cache.findVnd("SKU-1"));
    }
}
```

**Close `annotationResources`** when using `openMocks(this)`; do not confuse this `close()` with closing real connections a spy might hold. If a spy wraps an `AutoCloseable` object holding business resources, manage **ownership and real resource cleanup** separately per contract.

Avoid `Mockito.reset(spy)` as an error-handling measure: it clears stubbings/invocation history without fixing generic types, closing resources, or repairing a broken test fixture.

## 12. `@InjectMocks` Together with `@Spy`: When to Avoid?

A hard-to-read setup often looks like:

```java
@Mock
RevisionPort revisions;

@Spy
@InjectMocks
ReportBuilder reportBuilder;
```

The intent is "build a real `ReportBuilder`, inject mock `revisions`, then spy it". Depending on constructors, fields, and instantiation order, Mockito attempts to inject. Yet without knowing exactly when the instance initializes, or if a real method on the spy calls a mock during setup, diagnosing stubbing failures becomes very difficult.

In a unit test that needs to run `build()` for real, a simpler option is:

```java
RevisionPort revisions = mock(RevisionPort.class);
when(revisions.currentRevision()).thenReturn(9);

ReportBuilder builder = new ReportBuilder(revisions);
assertEquals("report-rev-9", builder.build());
```

No spy needed. If partial mocking is **genuinely** needed—such as temporarily intercepting an expensive method in legacy code—create dependencies explicitly first, construct the spy afterward, and use `doReturn` on the intercepted method. Separate goals clearly:

- **Testing `ReportBuilder.build()` logic:** mock `RevisionPort`, do not stub `build()`.
- **Testing other logic in the same class, needing to intercept `build()` temporarily:** spying `ReportBuilder` is possible, yet treat it as a signal to extract dependencies and reduce coupling.

That Mockito can construct an instance via a constructor does not prove the dependency holds complete valid state. If a test hits `NullPointerException` inside a real method, inspect constructors, fields, and setup before changing stub styles.

## 13. `doAnswer` Must Also Return the **Right Type**

When a test uses `Answer` for dynamic responses:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class DynamicAnswerTest {
    @Test
    void answerMustRespectReturnType() {
        CounterPort counter = mock(CounterPort.class);

        when(counter.count()).thenAnswer(invocation -> 7);

        assertEquals(7, counter.count());
    }
}
```

`Answer` receives the invocation and returns an object; the key requirement remains: `count()` returns `int`, so the answer must supply a compatible `Integer` via boxing. An answer returning a string or incompatible wrapper can cause Mockito to detect a mismatch **at invocation time**, rather than when declaring the stub.

Design error:

```java
// Can fail when the mock method is actually invoked:
// when(counter.count()).thenAnswer(invocation -> "seven");
```

For generic methods:

- Return the right **outer type**: `Optional`, `List`, `CompletionStage`, etc.
- Ensure the right **inner element/value type**.
- Do not use `Answer<Object>` and unchecked casts to push every error past the compiler.
- When dynamic behavior is unnecessary, `thenReturn(typedValue)` is simpler and easier to maintain.

### `void` Methods: Cannot Call `thenReturn`

```java
interface MailPort {
    void send(String address);
}

MailPort mail = mock(MailPort.class);

// Does not compile: calling send() yields no value for when(...).
// when(mail.send("buyer@example.test")).thenReturn("OK");

// On plain mocks, unstubbed void methods do nothing by default.
mail.send("buyer@example.test");
verify(mail).send("buyer@example.test");
```

To simulate failures on `void` methods, use `doThrow(...).when(mail).send(...)`; to simulate controlled side effects, use `doAnswer(...)` appropriately. Never try returning a `String` from a `void` method and treat it as a generics issue.

## 14. Wrong Arguments, Overloads, and Matchers: The Error Might Not Be the Return Type

A test involving overloads or matchers might be stubbing the **wrong method**:

```java
interface IdLookup {
    Customer find(String id);
    String find(long numericId);
}
```

Both calls return different types. When a test author sees `find` yet overlooks **argument types**, an ambiguous matcher can prevent compilation or pick an unintended overload.

Disambiguate with typed matchers:

```java
IdLookup lookup = mock(IdLookup.class);

when(lookup.find("C-7")).thenReturn(new Customer("C-7"));
when(lookup.find(42L)).thenReturn("legacy-42");
```

If a call has multiple parameters, Mockito's rule is: **when one argument uses a matcher, the remaining arguments of the same invocation must also use matchers**:

```java
interface MailQueue {
    void enqueue(String recipient, Customer payload);
}

MailQueue queue = mock(MailQueue.class);

verify(queue).enqueue(
    org.mockito.ArgumentMatchers.eq("buyer@example.test"),
    org.mockito.ArgumentMatchers.any(Customer.class)
);
```

This last snippet assumes the test already ran the SUT and enqueuing once is the contract. It demonstrates proper matcher syntax, **not** a standalone test that can run and pass without any invocation.

Commonly distinct exceptions:

- `InvalidUseOfMatchersException`: mixed matchers/literals wrongly or used matchers outside a valid invocation.
- `WrongTypeOfReturnValue`: return value incompatible with the stubbed/intercepted method.
- `ClassCastException`: wrong type cast when retrieving data, common with generics/raw types.
- `PotentialStubbingProblem`: certain stubbing/actual invocation mismatches under strict stubs.

Diagnose from the **first error type and stack trace**, rather than tweaking matchers blindly when the bug is `doReturn("wrong")`.

## 15. Concurrency: `WrongTypeOfReturnValue` Can Also Be a Symptom

Mockito includes a familiar warning for **unsafely written multithreaded tests**, especially when stubbing a mock while another thread is invoking or stubbing the same object.

Anti-pattern example:

```java
// Do not do:
// Thread A: when(sharedMock.load()).thenReturn(customer);
// Thread B: sharedMock.load() or configuring another stub concurrently.
```

Consequences can include interleaved interaction/stubbing state, schedule-dependent assertions, and errors resembling return-type mismatches. Never assume **every `WrongTypeOfReturnValue` means a Mockito race**; first check ordinary type mismatches and spies executing real methods.

### How to Design Stable Async Tests

1. Create isolated mocks per test.
2. Complete all `when`/`doReturn` setup before starting workers.
3. Never modify stubs or call `reset(mock)` while workers are actively using the mock.
4. Use `Future`, `CompletableFuture`, or `CountDownLatch` to confirm tasks finished before asserting final results.
5. Ensure workers shut down before teardown; close `ExecutorService` with proper lifecycle.
6. Never use `Thread.sleep` to guess that tasks finished.
7. Never leave `MockedStatic`/`MockedConstruction` open across other tests; scoped mocking has thread/scope limits.

Complete example with a worker and stubbing done **before** execution:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class SafeAsyncMockTest {
    @Test
    void completesWorkAfterStableStubbing() throws Exception {
        RevisionPort revisions = mock(RevisionPort.class);
        when(revisions.currentRevision()).thenReturn(21);

        ExecutorService executor = Executors.newSingleThreadExecutor();
        try {
            Future<String> work = executor.submit(
                () -> new ReportBuilder(revisions).build());

            assertEquals("report-rev-21",
                         work.get(1, TimeUnit.SECONDS));
            verify(revisions).currentRevision();
        } finally {
            executor.shutdownNow();
            executor.awaitTermination(1, TimeUnit.SECONDS);
        }
    }
}
```

By awaiting `Future.get(...)`, the test does not gamble when verifying an invocation from the worker. If the worker throws an exception, `get` propagates the failure back to the test; we do not confuse "call missing" with "task unfinished".

## 16. Step-by-Step Diagnostic Workflow

When a stack trace reports `WrongTypeOfReturnValue`, follow this sequence before altering production code:

```mermaid
flowchart TD
    A["WrongTypeOfReturnValue or ClassCastException"] --> B["Read method + return type in message"]
    B --> C{"Error right at doReturn/Answer?"}
    C -- "Yes" --> D["Check runtime type of stub/Answer"]
    C -- "No" --> E{"Is when(spy.method()) present?"}
    E -- "Yes" --> F["Real method ran during setup; check nested mock/I-O"]
    F --> G["Use doReturn if spy is forced; prefer mocking dependencies"]
    E -- "No" --> H{"Generic/raw/unchecked cast involved?"}
    H -- "Yes" --> I["Check erased return, container element, bridge"]
    H -- "No" --> J["Check overload/matcher and thread race"]
    D --> K["Re-run minimal case with isolated mock"]
    G --> K
    I --> K
    J --> K
    K --> L["Assert real SUT and verify necessary interactions"]
```

### Step 1 — Read the **Mentioned Method**, Not Only the Test Line

For example:

```text
String cannot be returned by currentRevision()
currentRevision() should return int
```

Locate everywhere `currentRevision()` is called, including inside a **spy's real method** executed at `when(...)`. The outer test line may look like it is stubbing `ReportBuilder.build()`, while internal execution hits `RevisionPort`.

### Step 2 — Check the Actual Runtime Type, Not Just Variable Names

```java
Object stubValue = "seven";
// runtime type is String; not Integer.
// doReturn(stubValue).when(counter).count(); // Wrong.
```

With `Object`, raw generics, `Answer`, or unchecked casts, the compiler provides little protection. Replace with clearly typed values and avoid helpers returning `Object`.

### Step 3 — Ask Whether a Real Method Ran While Configuring a Spy

If the test has:

```java
when(spyService.calculate()).thenReturn(result);
```

try isolating:

```java
// If the goal is intercepting the real method:
doReturn(result).when(spyService).calculate();
```

Yet only use `doReturn` after confirming `result` matches `calculate()`'s return type. If the goal is testing `calculate()`, **do not stub it itself**; mock the dependencies it calls.

### Step 4 — Check Generics and Bridge Methods

Look for clues:

- Raw `Repository`, raw `List`, `Optional` built using raw/unchecked code.
- `@SuppressWarnings("unchecked")` or double casts through `Object`.
- Generic `Repository<T>` interface with an implementation returning a concrete type.
- Java `bridge method` appearing in stack traces, proxies, or mock makers.
- A value with the right wrapper class yet wrong inner element: `Optional.of("x")` instead of `Optional.of(new Customer("C-7"))`.

Never force wrong-typed data through casts to "get past Mockito"; fix the stub value or API types.

### Step 5 — Isolate Concurrency and Lifecycle

Run **just the single test method**, with fresh mocks/spies, disabling shared fixtures and awaiting workers. If it only fails across the full suite, check:

- Mocks shared via `static` fields or `@TestInstance(PER_CLASS)`.
- Mutating stubbings mid-flight while another thread calls the mock.
- Unclosed static/construction mocks.
- Resources left open inside spies or unstopped executors.
- Interactions left over from an earlier test due to mock reuse.

After finding the cause, restore parallel test execution if required by the project and re-verify stability. Never simply "disable parallelism" to hide fixture races.

## 17. Common Errors and Fixes Reference Table

| Symptom | Common cause | Targeted fix |
| --- | --- | --- |
| `WrongTypeOfReturnValue` on `int` method | `doReturn("x")` or `Answer` returning `String` | Return matching `Integer`/`int`; prefer typed `thenReturn` |
| `WrongTypeOfReturnValue` after `when(spy...)` | Real method ran, possibly calling another mock | Check nested invocations; use `doReturn` when spying is required |
| `IllegalStateException` stubbing `PriceCache.findVnd` | `when(spy...)` ran real method with missing data | Use `doReturn` or prepare real state; prefer not spying SUT |
| `ClassCastException` after `Repository<T>.find` | Raw generics or type erasure | Remove raw/unchecked stubs, construct proper `Customer` |
| `ClassCastException` from `Optional<Customer>` | `Optional` holds a `String` | Return valid `Optional<Customer>` |
| Error from bridge/override method | Runtime method differs from generic signature on reference type | Inspect reference/implementation types, avoid bad casts |
| `NullPointerException` with unconfigured `@Spy` | Constructor/fields uninitialized or real method ran | Initialize instance cleanly; use DI and `doReturn` properly |
| No mocks injected into SUT | Misunderstood `@InjectMocks` or missing extension | Use constructor injection; check annotation lifecycle |
| Exception calling `void` method | Used `when(voidMethod())` or bad stubbing | `doThrow`/`doAnswer` and `verify` |
| `InvalidUseOfMatchersException` | Mixed literals with matchers | Use `eq(...)` and consistent matchers |
| Flaky in parallel execution | Mock stubbed/invoked across multiple threads | Stub before starting; isolate mocks, await completion |
| Assertions pass only because SUT itself was stubbed | Spy/mocking blocked the real logic under test | Mock only external dependencies; call real SUT logic |
| Error disappears after `reset(spy)` yet returns later | Reset hid state/interactions without fixing root cause | Create fresh fixtures and fix types/spy/lifecycle |

## 18. Testing Both Valid and Invalid Cases Deliberately

A test suite preventing regressions covers:

| Goal | Recommended test | What is proven |
| --- | --- | --- |
| Guard concrete return-type contract | Wrong-type `doReturn` must be rejected | Mockito catches `String` for `int`/`Customer` method |
| Do not run real method when stubbing spy | `PriceCacheSpyTest` | `doReturn` avoids real lookup during setup |
| Business logic still tested | `ReportBuilderTest` | Real SUT combines revision number from dependency |
| No raw generics | Typed `Customer` stubbing | No bad casts from raw values |
| Generic wrapper holds right content | `Optional<Customer>` contains `Customer` | Result has right inner type, not just outer wrapper |
| Annotation fixture uses proper lifecycle | `AnnotatedPriceCacheTest` | `@Spy` initialized by one single mechanism |
| Async free of stubbing races | `SafeAsyncMockTest` | Stub before worker, await Future, then verify |

**Do not put all "deliberately throw `WrongTypeOfReturnValue`" tests into long-term business suites.** They are great for teaching and diagnosing the Mockito API; in real applications, tests should guard **business behavior** and data crossing dependencies. Testing the library's own type checks does not need repeating in every service.

### A Complete Unit Test Without Any Spy

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class CustomerLabelBusinessTest {
    @Test
    void usesOnlyExpectedRemoteValue() {
        RemoteLookupPort remote = mock(RemoteLookupPort.class);
        when(remote.fetch("C-7")).thenReturn("Alice");

        CustomerLabelService service =
            new CustomerLabelService(remote);

        assertEquals("Customer: Alice", service.labelFor("C-7"));
        verify(remote).fetch("C-7");
    }
}
```

If `CustomerLabelService`'s implementation later changes from direct string concatenation to a pure formatter, the test stays valid because it verifies **the outcome and one boundary interaction**. No `spy(service)`, `verifyNoMoreInteractions(remote)`, or chain of internal helper mocks is needed.

## 19. Checklist Before Concluding the Root Cause

1. **Did you read the exact method name and return type in the error message?**
2. **What is the stub value's actual runtime type?** Is it `String` instead of `int`/`Customer`?
3. **Did `doReturn(Object)` or `Answer` bypass compiler type checks?**
4. **Did `when(spy.method())` execute a real method during setup?**
5. **Did the spy's real method call another mock before stubbing completed?**
6. **Are you spying the SUT itself and hiding the logic under test?**
7. **Are generics raw/unchecked, or does a wrapper hold the wrong element type?**
8. **Does a generic implementation have a bridge method/concrete return type to inspect?**
9. **Did Mockito pick the right overload for your argument types and matchers?**
10. **Were `@Mock`/`@Spy` initialized once by the extension or `openMocks`?**
11. **Did the spy's constructor initialize real resources or leave missing state?**
12. **Did you use `@InjectMocks` without verifying which dependencies were actually injected?**
13. **Is any thread configuring and calling the same mock concurrently?**
14. **Are there shared mocks, `reset`, unclosed static scopes, or lingering executors?**
15. **After fixing, does the test call the real SUT and verify only necessary interactions?**

## 20. Self-Check Questions

**Question 1.** Why does `when(counter.count()).thenReturn("seven")` usually fail to compile while `doReturn("seven").when(counter).count()` can throw `WrongTypeOfReturnValue` at runtime?

**Answer:** `thenReturn` is bound to `count()`'s return type in the API's generics, so the compiler rejects `String`. `doReturn` accepts `Object` first, and Mockito checks type compatibility only when binding the stub.

**Question 2.** Why can `when(spyCache.findVnd("SKU-404")).thenReturn(25_000)` throw `IllegalStateException` right during setup?

**Answer:** Because the argument to `when(...)` must be evaluated first; the real method on the spy executes and cannot find the SKU. `doReturn(25_000).when(spyCache).findVnd("SKU-404")` avoids running the real method while stubbing.

**Question 3.** If `when(spyBuilder.build()).thenReturn("REPORT")` produces a message mentioning `RevisionPort.currentRevision()`, what should you check first?

**Answer:** Check whether the real `build()` method ran during setup and called the nested `RevisionPort` mock. If you need to intercept `build()`, use `doReturn` with the right type; if you need to test `build()` logic, mock only `RevisionPort`.

**Question 4.** Why can generic `Repository<Customer>` trigger `ClassCastException` instead of `WrongTypeOfReturnValue`?

**Answer:** Method `T find(...)` may erase to returning `Object`. Raw stubbing can return a `String`, and the Java-inserted cast to `Customer` fails when the result is read.

**Question 5.** Is `doReturn(Optional.of("BAD")).when(finder).findCustomer(...)` guaranteed to be rejected by Mockito because of `Optional<Customer>`?

**Answer:** Do not assume so. Mockito may only check the outer `Optional` wrapper at runtime; the wrong generic element `String` can trigger `ClassCastException` when the application extracts it as `Customer`.

**Question 6.** Does using `@Spy` prevent `new RemoteLookup()`'s constructor from running for real?

**Answer:** No. With `spy(new RemoteLookup())`, the constructor already executed before Mockito created the spy. `doReturn` only avoids running the **stubbed method** during setup.

**Question 7.** Does `@InjectMocks` guarantee Spring-style bean resolution by `@Qualifier`?

**Answer:** No. It is Mockito's convenience mechanism attempting to inject mocks/spies into a target, not a Spring container. For simple unit tests, explicit constructor injection is easier to follow.

**Question 8.** When hitting errors only during parallel execution, should you immediately fix them with `lenient()` or `reset(mock)`?

**Answer:** No. Inspect cross-thread stubbing/invocation on the same mock, fixture lifecycles, resources, and worker completion. `lenient()`/`reset` do not solve wrong return types or races.

**Key takeaway:** `WrongTypeOfReturnValue` is primarily a **mismatch between a stub/`Answer` return value and the return type of the invocation Mockito is processing**. With **spies**, `when(spy.method())` executes the real method during setup, potentially hitting other dependencies and obscuring errors; when spying is unavoidable, consider `doReturn(...).when(spy)` with a correctly typed value. With **generics**, type erasure and bridge methods can defer errors into `ClassCastException` or shift where checks happen; never use raw types or unchecked casts to mask bad data. Ultimately, test the **real SUT logic**, mock dependencies at boundaries, manage annotation/thread lifecycles cleanly, and verify only meaningful contracts so Java tests stay resilient to refactoring.
