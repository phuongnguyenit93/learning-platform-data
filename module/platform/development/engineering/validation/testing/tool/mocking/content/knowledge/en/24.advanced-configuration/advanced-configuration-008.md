# Serializable Mocks and Related Constraints

## 1. Why Does Mockito Have a Serializable Option?

In the **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING** module, we learn to use test doubles and Mockito to isolate dependencies in Java unit tests: configuring stubbing, choosing argument matchers, using `verify` and `ArgumentCaptor`, distinguishing mocks, stubs, fakes, and spies, and avoiding tests that break easily during refactoring. In the **Advanced Configuration** chapter, a rarely used yet worth-understanding option is a **serializable mock**.

Suppose a legacy web system stores a component in an HTTP session. The framework needs to serialize the session to persist, replicate, or restore state. If an object in the session holds a test-created mock, Java serialization can fail. Mockito lets you explicitly create mocks with `withSettings().serializable()` to handle those special scenarios.

However, this is **not the default choice for every mock**. If you are testing a pricing service that calls `PriceCatalog`, you usually only need:

~~~java
PriceCatalog catalog = mock(PriceCatalog.class);
~~~

There is no reason to make mocks serializable just because a unit test uses Mockito. Mockito's documentation also emphasizes that this feature is **rarely needed in unit tests**. Enable it only when **an object containing the mock genuinely must cross a Java serialization boundary** in the test scenario.

### Learning Objectives

After this lesson, you can:

- Explain what `java.io.Serializable` is and distinguish **being marked serializable** from **a successful round-trip**.
- Create mocks with `mock(Type.class, withSettings().serializable())` or `@Mock(serializable = true)`.
- Write tests using `ObjectOutputStream`, `ObjectInputStream`, and in-memory byte arrays.
- Distinguish `SerializableMode.BASIC` from `SerializableMode.ACROSS_CLASSLOADERS`.
- Analyze why object graphs, stubbing, `Answer`, spies, and nested dependencies can cause serialization to fail.
- Recognize limits with the inline mock maker, `final` classes, classloaders, and mismatched library versions.
- Separate business-logic tests from passivation/session/serialization tests.
- Diagnose errors such as `NotSerializableException` and pick simpler solutions: real DTOs/value objects, explicit fakes, or redesigned boundaries.

> Examples target **Java 17+, JUnit Jupiter, Mockito 5.x**. Java native serialization, classloaders, and mock maker mechanisms depend on runtime configuration. Simple snippets illustrate principles; cross-classloader scenarios, session replication, and compatibility must be tested in corresponding environments rather than inferred from a same-JVM round-trip alone.

## 2. Java Serialization Differs from JSON Serialization

**Java native serialization** is the mechanism of `java.io.ObjectOutputStream` and `java.io.ObjectInputStream`. It converts an eligible object graph into bytes and reconstructs objects through the Java runtime.

Example of a serializable value object:

~~~java
import java.io.Serial;
import java.io.Serializable;

record OrderSnapshot(
    String orderId,
    int quantity
) implements Serializable {
    @Serial
    private static final long serialVersionUID = 1L;
}
~~~

When `OrderSnapshot` is written with `ObjectOutputStream`, its `String` and `int` fields can be handled by Java serialization. These bytes are **not** JSON and are not an API contract for JavaScript clients.

Comparison:

| Technology | Output data | Question to verify |
| --- | --- | --- |
| `ObjectOutputStream` | Java serialization stream | Can the object graph serialize/deserialize in the target runtime? |
| Jackson `ObjectMapper` | JSON (or configured mapper format) | Does the JSON API have the right fields, formats, and converters? |
| Protobuf/Avro | Schema-driven data | How do schema and version compatibility behave? |
| Cache/session store | May be Java bytes, JSON, or another format | Which serializer is actually configured? |

Attaching `Serializable` to a mock does not guarantee Jackson will serialize it into useful JSON. Conversely, a record serialized cleanly to JSON by Jackson **does not mean** it is automatically valid for Java native serialization.

**Confirm which serializer the real system uses before choosing this Mockito option.**

## 3. Serializable Is a Necessary Condition, Not a Guarantee

`Serializable` is a Java marker interface. A class declaring `implements Serializable` allows Java serialization to inspect its instances, yet writing successfully depends on the **entire traversed object graph**.

~~~java
import java.io.Serializable;

final class CartState implements Serializable {
    private static final long serialVersionUID = 1L;

    String orderId;
    Object collaborator;
}
~~~

If `collaborator` is a non-serializable object, writing `CartState` can throw `NotSerializableException`, even though `CartState` itself `implements Serializable`.

The same applies to mocks:

- A mock created in serializable mode can carry the serialization marker/support mechanism.
- Yet stubbing values, `Answer` callbacks, spy state, or related references may still be non-serializable.
- If a class or library is unavailable upon deserialization, `ClassNotFoundException` can occur.
- If two sides have incompatible class/schema definitions, `InvalidClassException` or other compatibility errors can occur.
- Checking `mock instanceof Serializable` only inspects one local property, not replacing a real round-trip.

Therefore, when the requirement is **"the mock must cross a serialization boundary"**, test *actual serialize and deserialize operations* instead of calling `instanceof` alone.

## 4. Enabling the Feature with withSettings().serializable()

Mockito's basic API:

~~~java
import static org.mockito.Mockito.*;

PriceCatalog catalog = mock(
    PriceCatalog.class,
    withSettings().serializable()
);
~~~

`withSettings().serializable()` tells Mockito to create the mock with basic Java serialization support. This option is applied **at mock creation**, not when you call `when` or `verify`.

Simple example interface:

~~~java
package example.serialization;

interface PriceCatalog {
    int unitPriceCents(String sku);
}
~~~

With a serializable mock:

~~~java
PriceCatalog catalog = mock(
    PriceCatalog.class,
    withSettings().serializable()
);

when(catalog.unitPriceCents("SKU-BOOK"))
    .thenReturn(1_250);
~~~

`thenReturn(1_250)` uses a standard `Integer` value; this is a simple, readable stub example whose round-trip can be verified.

### Comparing Configurations

~~~java
// Ordinary mock: does not explicitly request Serializable.
PriceCatalog ordinary = mock(PriceCatalog.class);

// Mock needing to cross a Java serialization boundary.
PriceCatalog serializable = mock(
    PriceCatalog.class,
    withSettings().serializable()
);
~~~

Do not conclude `ordinary` always fails with every serializer in every environment: mocked type, mock maker, and configuration can vary. What matters is that Mockito **does not promise by default** that every mock can round-trip as a serializable dependency; when a special requirement exists, configure and test it explicitly.

## 5. Testing In-Memory Round-Trip with ObjectOutputStream

You can test whether a mock truly survives Java serialization within the **same JVM**, without files or networking.

The helper below performs round-trips for eligible objects:

~~~java
package example.serialization;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.ObjectInputStream;
import java.io.ObjectOutputStream;

final class JavaSerialization {
    private JavaSerialization() {}

    static byte[] write(Object value) throws IOException {
        try (ByteArrayOutputStream bytes =
                    new ByteArrayOutputStream();
             ObjectOutputStream output =
                    new ObjectOutputStream(bytes)) {
            output.writeObject(value);
            output.flush();
            return bytes.toByteArray();
        }
    }

    static Object read(byte[] bytes)
            throws IOException, ClassNotFoundException {
        try (ByteArrayInputStream input =
                    new ByteArrayInputStream(bytes);
             ObjectInputStream objectInput =
                    new ObjectInputStream(input)) {
            return objectInput.readObject();
        }
    }
}
~~~

In production, **never deserialize Java native serialization data from untrusted sources**. This helper reads only bytes generated by the test itself for test scenarios. Java deserialization poses severe security risks if an application accepts uncontrolled data; use safe serializers/schemas and class filters per real security policy.

### JUnit Jupiter and Mockito Test

~~~java
package example.serialization;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import java.io.Serializable;

import org.junit.jupiter.api.Test;

class SerializableMockTest {
    @Test
    void configuredMockSurvivesBasicRoundTrip()
            throws Exception {
        PriceCatalog catalog = mock(
            PriceCatalog.class,
            withSettings().serializable()
        );
        when(catalog.unitPriceCents("SKU-BOOK"))
            .thenReturn(1_250);

        // Check marker, but DO NOT stop at the marker.
        assertInstanceOf(Serializable.class, catalog);

        byte[] bytes = JavaSerialization.write(catalog);

        // This is a reconstructed instance, not the same reference.
        PriceCatalog restored =
            (PriceCatalog) JavaSerialization.read(bytes);

        assertNotSame(catalog, restored);
        assertTrue(mockingDetails(restored).isMock());

        // Test simple stub only after deserialization.
        assertEquals(
            1_250,
            restored.unitPriceCents("SKU-BOOK")
        );

        // Verify invocation occurred AFTER restore.
        verify(restored).unitPriceCents("SKU-BOOK");
    }
}
~~~

How to read the test:

1. `mock(..., withSettings().serializable())` explicitly requests a serializable mock.
2. `thenReturn` attaches fixed behavior.
3. `write` writes the Java object stream to a byte array.
4. `read` reconstructs an instance.
5. `assertNotSame` ensures we are not just checking the original reference.
6. `mockingDetails(restored).isMock()` indicates the reconstructed instance is still recognized by Mockito as a mock in this scenario.
7. The stub is called **after deserialization** to verify expected behavior.
8. `verify(restored)` observes the invocation on the **restored mock**, not confusing it with the original mock.

This test verifies round-tripping **within the test's own JVM and classloader**. It **does not prove** that session replication on another server or another application version works.

## 6. Mocking with @Mock(serializable = true)

Besides `MockSettings`, Mockito supports annotation declaration:

~~~java
package example.serialization;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class AnnotatedSerializableMockTest {
    @Mock(serializable = true)
    PriceCatalog catalog;

    @Test
    void fieldMockCanBeRoundTripped() throws Exception {
        when(catalog.unitPriceCents("SKU-PEN"))
            .thenReturn(275);

        PriceCatalog restored = (PriceCatalog)
            JavaSerialization.read(
                JavaSerialization.write(catalog)
            );

        assertEquals(
            275,
            restored.unitPriceCents("SKU-PEN")
        );
    }
}
~~~

`@Mock(serializable = true)` is a Mockito annotation option, distinct from Java's `@Serial`. In JUnit Jupiter, `MockitoExtension` processes `@Mock` fields and manages mocks per test.

**Do not enable `serializable = true` on every `@Mock` out of habit.** It is a specialized technical requirement and can introduce mock maker, stubbing, and object-graph constraints. If a service unit test does not cross a serialization boundary, plain `@Mock` is clearer.

### Constructor Injection Remains Preferred

`@Mock(serializable = true)` does not change how a service receives dependencies:

~~~java
PriceService service = new PriceService(catalog);
~~~

If `PriceService` is not designed to be serialized, the test should just use mocks per business needs. Do not force the service or its graph to become serializable merely because one mock has this setting.

## 7. BASIC and ACROSS_CLASSLOADERS: Two Different Modes

Mockito provides `org.mockito.mock.SerializableMode`:

- `NONE`: does not request serialization support.
- `BASIC`: basic mock serialization mode.
- `ACROSS_CLASSLOADERS`: mode supporting scenarios where the mock must deserialize in a **different classloader** context; opt-in and more complex.

Syntax:

~~~java
import static org.mockito.Mockito.*;

import org.mockito.mock.SerializableMode;

PriceCatalog basic = mock(
    PriceCatalog.class,
    withSettings().serializable()
);

PriceCatalog explicitBasic = mock(
    PriceCatalog.class,
    withSettings().serializable(SerializableMode.BASIC)
);

PriceCatalog crossLoader = mock(
    PriceCatalog.class,
    withSettings().serializable(
        SerializableMode.ACROSS_CLASSLOADERS
    )
);
~~~

Choose the mode by requirement:

| Scenario | Mode to consider | What must be verified |
| --- | --- | --- |
| Unit test not serializing mocks | `NONE` / default mock | Service outputs and port interactions |
| Java serialization round-trip in same classloader | `BASIC` | Actual `ObjectOutputStream`/`ObjectInputStream` |
| Session replication or deserialization across classloaders | `ACROSS_CLASSLOADERS` | Test under exact classloader/JVM/app configuration |
| Passing DTOs via JSON or HTTP | Do not serialize Mockito mocks | JSON contract of DTOs and real adapter |

**ACROSS_CLASSLOADERS is not "turn on and portable everywhere."** Related classes/interfaces must exist and be compatible at the deserialization site; `Answer`s and participating object graph elements must still satisfy serialization requirements. Differences in application setup, classpath, Mockito/Byte Buddy versions, and Java runtime can affect results.

### Why Not Use ACROSS_CLASSLOADERS for Every Test?

This mode requires extra processing and Mockito's docs treat it as an advanced option. It makes sense when a **classloader boundary is genuinely a requirement**. Without that requirement, picking a regular mock or `BASIC` keeps tests easier to read with fewer assumptions.

## 8. Same-JVM Round-Trip Does Not Prove Cross-Classloader Compatibility

The following two tests check different levels:

~~~java
// Tests within the same process/standard classloader.
byte[] bytes = JavaSerialization.write(mock);
Object restored = JavaSerialization.read(bytes);
~~~

versus:

~~~text
Web node A / classloader A
    -> serialize session object graph
        -> byte stream
            -> web node B / classloader B
                -> deserialize
                    -> restore state + dependencies
~~~

The first test can pass because all Mockito, application, and stub classes are already loaded in the same environment. In the second environment, issues can occur:

- Class missing from node B's classpath.
- A class has an incompatible `serialVersionUID` or structure.
- Classloader B fails to load the exact type the stream needs.
- Java modules, class visibility, or mock maker incompatibilities.
- An `Answer` or collaborator in the graph is non-serializable.
- Different application/framework versions produce an incompatible graph.

If the goal is real replication, write **integration tests close to the actual deployment system**, rather than extrapolating from `assertNotSame` and `instanceof Serializable`.

### Do Not Turn Serialized Mocks into Long-Term Contracts

A mock contains internal Mockito implementation state and stubbing metadata. It is not a stable DTO to persist year over year, serve as a public message, or send between services with independent release lifecycles.

When durable data exchange is needed, prefer schemas like JSON/Protobuf/Avro or proper value objects, and re-supply dependencies from the container/DI after receiving the data.

## 9. Object Graph: Failure Points Outside the Mock

Suppose a session holds both order data and a collaborator:

~~~java
package example.serialization;

import java.io.Serial;
import java.io.Serializable;

final class SessionState implements Serializable {
    @Serial
    private static final long serialVersionUID = 1L;

    private final String sessionId;
    private final PriceCatalog catalog;

    SessionState(String sessionId, PriceCatalog catalog) {
        this.sessionId = sessionId;
        this.catalog = catalog;
    }

    String sessionId() {
        return sessionId;
    }

    PriceCatalog catalog() {
        return catalog;
    }
}
~~~

The whole graph can be tested:

~~~java
@Test
void sessionGraphUsesSerializableCatalogMock()
        throws Exception {
    PriceCatalog catalog = mock(
        PriceCatalog.class,
        withSettings().serializable()
    );
    when(catalog.unitPriceCents("SKU-PEN"))
        .thenReturn(275);

    SessionState state = new SessionState(
        "SESSION-1", catalog
    );

    SessionState restored = (SessionState)
        JavaSerialization.read(
            JavaSerialization.write(state)
        );

    assertEquals("SESSION-1", restored.sessionId());
    assertEquals(
        275,
        restored.catalog().unitPriceCents("SKU-PEN")
    );
}
~~~

Making `catalog` serializable **is not sufficient by itself**: every other non-`transient` field in `SessionState` must also meet serialization requirements. For example, adding a `Thread worker`, `ExecutorService`, or non-serializable I/O object as a field can break `SessionState` round-tripping.

### Reproducible NotSerializableException Example

~~~java
import java.io.NotSerializableException;
import java.io.Serial;
import java.io.Serializable;

final class BrokenState implements Serializable {
    @Serial
    private static final long serialVersionUID = 1L;

    private final Object nonSerializable = new Object();
}

@Test
void graphFailsBecauseNestedFieldIsNotSerializable() {
    assertThrows(
        NotSerializableException.class,
        () -> JavaSerialization.write(new BrokenState())
    );
}
~~~

This test shows that an object `implements Serializable` can still fail when the graph holds a non-serializable field. That is precisely what to watch out for in graphs holding Mockito mocks, spies, `Answer`s, or complex collaborators.

## 10. Stubbing and Answer: Every Participating Component Must Be Eligible

Simple stub example:

~~~java
when(catalog.unitPriceCents("SKU-PEN"))
    .thenReturn(275);
~~~

The value `275` is boxed into an `Integer`, which is serializable. For basic cases, configuring stubs this way is simpler than a callback holding external state.

Meanwhile:

~~~java
Map<String, Integer> prices =
    new HashMap<>(Map.of("SKU-PEN", 275));

when(catalog.unitPriceCents(anyString()))
    .thenAnswer(invocation ->
        prices.getOrDefault(
            invocation.getArgument(0, String.class), 0
        )
    );
~~~

A `thenAnswer` callback can capture a reference to `prices` or outer objects. Even though `HashMap` supports serialization when its elements are eligible, **lambda Answers are not guaranteed serializable by default**. Closures, captured objects, and Answer implementation classes all require scrutiny.

If a mock must serialize, do not assume a `thenAnswer(inv -> ...)` that runs before serialization will still work after a round-trip.

### Answer Without Serializable

A class implementing `Answer` without `implements Serializable`:

~~~java
import org.mockito.invocation.InvocationOnMock;
import org.mockito.stubbing.Answer;

final class FixedPriceAnswer implements Answer<Integer> {
    @Override
    public Integer answer(InvocationOnMock invocation) {
        return 275;
    }
}
~~~

When this callback becomes part of the stubbing graph, it can cause Java serialization to fail. Do not turn tests into Mockito riddles by assuming every Answer is serializable.

A more explicit version:

~~~java
import java.io.Serial;
import java.io.Serializable;

import org.mockito.invocation.InvocationOnMock;
import org.mockito.stubbing.Answer;

final class SerializableFixedPriceAnswer
        implements Answer<Integer>, Serializable {
    @Serial
    private static final long serialVersionUID = 1L;

    @Override
    public Integer answer(InvocationOnMock invocation) {
        return 275;
    }
}
~~~

Configuration:

~~~java
when(catalog.unitPriceCents(anyString()))
    .thenAnswer(new SerializableFixedPriceAnswer());
~~~

Implementing `Serializable` on `Answer` **still does not guarantee** success if the Answer itself stores non-serializable fields or the graph has other issues. Therefore, test round-tripping of the **actual configuration**.

### Do Not Overuse Custom Answers to Rescue Test Design

If the goal is just returning 275 for SKU-PEN, `thenReturn(275)` is cleaner and safer. If complex, stateful pricing rules are needed, consider a fake `InMemoryPriceCatalog` or testing the real implementation instead of engineering a large callback solely to make it serializable.

## 11. When Exceptions, ArgumentCaptor, or Invocation History Join the Graph

A mock can record invocations and stubbing. In a test:

~~~java
when(catalog.unitPriceCents("SKU-PEN"))
    .thenReturn(275);

catalog.unitPriceCents("SKU-PEN");
~~~

Mockito holds interaction history on the mock. Serializing a mock after many complex invocations/stubs involves **the recorded arguments, related values, and Mockito internals**, complicating the graph.

Notes:

- Do not assume arbitrary arguments are all serializable.
- Avoid serializing mocks with huge graphs just to carry `verify` across two tests.
- Do not rely on **pre-serialization** invocation counts being preserved across every mock maker, classloader, and version without an explicit contract and compatibility test.
- After round-tripping, tests should verify **new calls on the restored mock** if that is what needs checking.
- `ArgumentCaptor` is for observing arguments in tests, not a DTO to store in sessions or send over the network.

**The goal of a serializable mock is satisfying a specific serialization requirement**, not turning a mock into a database storing interaction history.

## 12. Spies Can Serialize, but Are More Complex Than Pure Mocks

`spy(real)` creates a test double that runs real methods by default. When needing a **serializable spy**, `spy(real)` has no overload taking `MockSettings`. Mockito supports an advanced construction form:

~~~java
import static org.mockito.Mockito.*;

import java.util.ArrayList;
import java.util.List;

@SuppressWarnings("unchecked")
List<String> spiedList = mock(
    ArrayList.class,
    withSettings()
        .spiedInstance(
            new ArrayList<>(List.of("A", "B"))
        )
        .defaultAnswer(CALLS_REAL_METHODS)
        .serializable()
);
~~~

However:

1. The spied object's state can hold references to non-serializable classes.
2. Calling real methods can produce side effects during test execution.
3. `spy(real)` is generally **not a live forwarding wrapper** around the `real` object; it has its own copying/state semantics.
4. When stubbing a spy, `when(spy.method())` can invoke the real method during Arrange; use `doReturn(...).when(spy)...` when the real method must not run.
5. Mock maker and class type (especially `final` classes) can restrict combining serialization.

**Default recommendation:** if code needs serializable data, create **real value objects** and mock collaborators elsewhere. Do not use a serializable spy merely because the test already had a spy.

## 13. Limits with Final Classes, Inline Mock Maker, and Subclass Maker

Mockito has multiple mock-generation mechanisms (*mock makers*). In Mockito 5, the inline mock maker is used by default in common setups and supports mocking many `final` classes/methods. However, **being able to mock a final class** differs from **being able to combine mocking a final class with serializable mode**.

Per Mockito documentation, the inline mock maker **does not support combining final/enum mocking with explicit serialization requests** such as `withSettings().serializable()`. Do not write:

~~~java
// Do not treat this as a guaranteed configuration:
final class FinalCatalog {
    int unitPriceCents(String sku) {
        return 275;
    }
}

// Some environments/mock makers will reject this configuration.
FinalCatalog catalog = mock(
    FinalCatalog.class,
    withSettings().serializable()
);
~~~

and assume it will definitely run in every runtime. When Mockito throws an exception at mock creation time, read the error message to identify the **mock maker, target type, and specific settings**.

### What Does Choosing a Mock Maker Mean?

Common built-in options:

| Mock maker | Basic characteristics | Consequence for serializable mocks |
| --- | --- | --- |
| `INLINE` | Intercepts many `final` types via instrumentation | Some final + serialization combinations are unsupported |
| `SUBCLASS` | Mocks by generating subclasses | Cannot mock final classes; serialization still depends on class/graph |
| `PROXY` | Intended for interfaces | Does not apply to arbitrary concrete classes |

Mockito provides `org.mockito.MockMakers` and `MockSettings.mockMaker(...)` in supported versions to select a specific mock maker. Example for an interface:

~~~java
import org.mockito.MockMakers;

PriceCatalog catalog = mock(
    PriceCatalog.class,
    withSettings()
        .mockMaker(MockMakers.SUBCLASS)
        .serializable()
);
~~~

This is an **intentional configuration when supported by the environment**, not a trick that fixes every error. `SUBCLASS` cannot make a final class subclassable. And changing mock makers does not automatically make non-serializable `Answer`s or state serializable.

### Do Not Confuse Mocking Final Classes with Mocking Value Objects

Even if a version can mock `String`/`BigDecimal`/records or final DTOs in some circumstance, **do not mock them to act as data fixtures**. Use real objects and test business behavior; most unit tests do not need serializable mocks in the first place.

## 14. Classloaders, JVM, and Version Compatibility

`SerializableMode.ACROSS_CLASSLOADERS` targets cases where deserialization occurs under a different classloader. Yet real systems involve additional factors:

- Class hierarchies and interface definitions must be compatible.
- Mockito, Byte Buddy, JVM, and dependency versions may differ.
- Module systems, class visibility, and security policies can block class loading.
- `serialVersionUID` and the object graph structure of custom classes may change.
- Code used during restoration may be incompatible with old stubs.
- If the session contains bean/proxy/container objects, related classes/proxies must also be compatible.

Do not use a single-process JUnit test to claim sessions can migrate between node A and node B running different versions. When such a requirement exists, design **integration tests with the real passivation/replication mechanism** and an appropriate version matrix.

### serialVersionUID Is Not a Silver Bullet

A class implementing `Serializable` can declare:

~~~java
@Serial
private static final long serialVersionUID = 1L;
~~~

This partially manages compatibility for classes you control. It **does not** guarantee every structural change is compatible, and cannot fix Mockito-generated classes, stubbing, or dependencies changing between two runtimes.

## 15. Java Serialization and Security Boundaries

Java native deserialization carries security risks if accepting byte streams from untrusted sources. Adding `withSettings().serializable()` only changes a mock's serializability; it **does not make byte streams safer**.

For real applications:

- Avoid Java native serialization for untrusted payloads.
- Prefer schema/data formats such as JSON/Protobuf/Avro for service communication.
- If Java deserialization is unavoidable, control data sources and apply appropriate class filtering/allowlisting such as `ObjectInputFilter` per your project's security policy.
- Do not place secrets, session tokens, or sensitive data inside test/mock object graphs unnecessarily.
- Do not log raw serialized bytes or dump entire graphs if they could contain sensitive information.
- Do not rely on `Serializable` as a signing, encryption, or authentication mechanism.

This lesson uses byte arrays created by the test itself; it is not recommending exposing endpoints that accept serialized objects from users.

## 16. Should Services or Dependencies Be Serialized in a Session?

A common design mistake is placing **service objects and collaborators** into a session when what actually needs saving is **session data**.

Unsuitable example:

~~~java
// Do not store gateways/repositories/mocks in a session
// just to remember the user's shopping cart.
class UserSession {
    PriceCatalog catalog;
    PlaceOrderService service;
    String cartId;
}
~~~

A better design separates the **session snapshot** from the service:

~~~java
package example.serialization;

import java.io.Serial;
import java.io.Serializable;

record CartSnapshot(
    String cartId,
    String sku,
    int quantity
) implements Serializable {
    @Serial
    private static final long serialVersionUID = 1L;
}
~~~

The session holds only `CartSnapshot`. When a new request arrives, the application service receives the snapshot and dependencies are supplied by Spring/DI or the application layer, **with no need to serialize collaborators**.

Advantages:

- Saved data is simple and verifiable using real objects.
- Avoids carrying Mockito internals, proxies, connections, or threads.
- Easier to version/migrate across nodes than serializing an entire service graph.
- Serialization tests do not depend on `when/verify` call counts.
- Service unit tests still mock ports normally.

**The right solution is usually designing a leaner object graph, not enabling serializable on all mocks.**

## 17. Separating Two Test Groups: Business Logic and Serialization

A pricing service using `PriceCatalog` has two distinct testing responsibilities.

### Group A: Business Unit Tests

~~~java
PriceCatalog catalog = mock(PriceCatalog.class);

when(catalog.unitPriceCents("SKU-BOOK"))
    .thenReturn(1_250);

PriceService service = new PriceService(catalog);

assertEquals(3_750, service.total("SKU-BOOK", 3));

verify(catalog).unitPriceCents("SKU-BOOK");
~~~

No `Serializable` needed because the goal is calculation and collaborator interaction.

### Group B: Testing Snapshot/Session Data

~~~java
CartSnapshot original =
    new CartSnapshot("CART-1", "SKU-BOOK", 3);

CartSnapshot restored = (CartSnapshot)
    JavaSerialization.read(
        JavaSerialization.write(original)
    );

assertEquals(original, restored);
~~~

Only when the application genuinely keeps a mock inside a graph crossing a serialization boundary (typically a legacy situation or specialized test) should you add `withSettings().serializable()` tests as in Section 5 or 9.

### Minimal PriceService for Illustration

~~~java
package example.serialization;

final class PriceService {
    private final PriceCatalog catalog;

    PriceService(PriceCatalog catalog) {
        this.catalog = catalog;
    }

    int total(String sku, int quantity) {
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException(
                "Invalid price request"
            );
        }
        return Math.multiplyExact(
            catalog.unitPriceCents(sku), quantity
        );
    }
}
~~~

The real service runs real multiplication; `PriceCatalog` is a mocked port. Group A needs no network or Java serialization. Group B verifies the persisted data itself. Separating them keeps tests fast, clear, and decoupled from Mockito-generated class details.

## 18. Distinguishing Mock Round-Trips from Cloning, JSON, and Durable Storage

| Operation | Resulting object | Guarantees? |
| --- | --- | --- |
| Assigning `PriceCatalog b = a` | Same reference | Creates no copy, does not serialize |
| `ObjectOutputStream` then `ObjectInputStream` | Object reconstructed from Java stream | Requires compatible graph and runtime |
| `withSettings().serializable()` | Mock configured for Java serialization | Does not guarantee every graph, answer, or classloader works |
| Jackson serializing a DTO | JSON data per mapper | Does not imply native Java Serializable |
| `SerializableMode.ACROSS_CLASSLOADERS` | Mockito configuration supporting cross-classloader cases | Does not automatically guarantee cross-version, cross-node production |
| Real snapshot DTO | Business value | Usually more stable than storing mocks/proxies |

Additionally, deserialization **is not** a constructor-calling mechanism like normal `new`, and does not by default guarantee that DI bean lifecycles, listeners, or resources are re-initialized as the application expects. Test the real lifecycle if the object graph has initialization logic.

## 19. Workflow for Diagnosing NotSerializableException

When hitting `java.io.NotSerializableException`, investigate in this order:

1. **Confirm the serializer:** is it genuinely using `ObjectOutputStream`, or Jackson/Kryo/another Redis serializer?
2. **Identify the root object:** are you serializing the mock directly, a session state, or an entire object graph?
3. **Read the class name in the exception:** the error points to the non-serializable class, though the referencing root may sit deep in the graph.
4. **Check mock settings:** was the mock created with `serializable()`/`@Mock(serializable=true)`?
5. **Check stubbing:** does `thenReturn` return valid objects? Does `thenAnswer` capture lambdas, state, callbacks, or collaborators?
6. **Check spies:** is real state or a non-serializable collaborator retained?
7. **Check final classes/mock makers:** is there an unsupported inline + final + serializable combination?
8. **Check classloaders/versions:** did the error happen during write, read, or class re-initialization?
9. **Minimize the case:** use a simple interface mock + `thenReturn` primitive/String to verify the underlying mechanism.
10. **Re-evaluate the design:** does the mock actually need to be serialized, or should only DTOs be serialized?

### Other Errors to Distinguish

| Symptom | Common meaning | Investigation path |
| --- | --- | --- |
| `NotSerializableException` on write | A non-serializable component is in the graph | Check fields, stubs, Answers, and collaborators |
| `ClassNotFoundException` on read | Cannot resolve class from stream | Classpath/classloader and versions |
| `InvalidClassException` | Class incompatible with stream or JVM conditions | Check class, serialVersionUID, version definitions |
| Mockito exception when mocking final | Unsupported mock maker/settings combination | Check final type and serialization settings |
| `ClassCastException` after read | Restored type incompatible at cast site | Classloader and type identity |
| Unit test passes, session test fails | Graph/serializer/session lifecycle differs from unit test | Test at the real session boundary |
| JSON test passes, Java stream fails | The two serializers have different contracts | Write tests for the right serializer |

Do not swallow exceptions and mark tests passing. If the requirement is truly a round-trip, the test must **fail when serialization fails** and report the offending component clearly.

## 20. Common Anti-Patterns

| Anti-pattern | Why it is dangerous | Better alternative |
| --- | --- | --- |
| Enabling `serializable()` on every mock | Adds unnecessary constraints | Enable only at boundaries that require it |
| Asserting only `instanceof Serializable` | Does not verify the actual object graph | Serialize + deserialize + assert |
| Serializing mocks into production sessions | Carries framework internals and dependencies | Store business DTOs/snapshots |
| Using `ACROSS_CLASSLOADERS` as a fix-all trick | Does not solve missing classes or invalid Answers/graphs | Test real classloaders; fix the root cause |
| Mocking a final class and demanding serializable regardless of mock maker | Has unsupported combinations | Use interface ports or real value objects |
| `thenAnswer` lambda capturing a service/thread | May be non-serializable and carry external state | `thenReturn` or properly designed/tested Answers |
| Spy with real I/O resources and serializable | Complex graph, side effects, hard-to-control lifecycle | Test real objects/port mocks, separate state |
| Serializing mocks to "keep verify history" across tests | Couples tests to framework internals | Fresh fixture per test, verify within test |
| Using Java serialization for public APIs | JVM/class coupling and security risks | JSON/Protobuf/Avro/schemas |
| Assuming same-JVM round-trip proves multi-node | Different classloaders/versions/infrastructure | Deployment-accurate integration tests |
| Skipping session/cache cleanup between tests | Leaked data causes flakiness | Separate fixtures and storage per test |
| Testing serialization while simultaneously testing complex business logic | Hard to tell which layer broke | Split into small tests per boundary |

## 21. Practical Scenario: Web Session Passivation

A web application needs to write sessions to storage and restore them after a worker is replaced. In an old design, the session has a `PriceCatalog` field.

There are two approaches.

**Approach A — Keep the mock-containing graph for legacy characterization tests:**

1. Create the `PriceCatalog` mock with `serializable()`.
2. Use simple stubs, keeping the graph serializable.
3. Place the mock inside a compatible `SessionState`.
4. Serialize and deserialize `SessionState`.
5. Verify restored state and minimal stub behavior.
6. If the real system uses different classloaders, run appropriate classloader integration tests, considering `ACROSS_CLASSLOADERS`.
7. Document limitations: the test does not prove production sessions are safe or suitable for long-term storage.

**Approach B — Redesign the session to hold only data:**

1. The session holds `CartSnapshot` with `cartId`, `sku`, `quantity`.
2. `PlaceOrderService` and `PriceCatalog` are supplied by DI on the new request.
3. Service unit tests need no serializable mocks.
4. Snapshot serialization tests use real value objects.
5. Session integration tests verify passivation/restore using the framework's real serializer.

In most new applications, **Approach B is easier to operate, easier to version, and lower in coupling**. The serializable mock feature mainly exists to support special contexts, not as an ideal dependency-passing model.

## 22. Practice Exercises

**Exercise A — create mock:** Write `PriceCatalog catalog = mock(PriceCatalog.class, withSettings().serializable());`. Stub `unitPriceCents("SKU-PEN")` to return 275. How does this differ from `mock(PriceCatalog.class)`?

**Exercise B — round-trip:** Use `JavaSerialization.write` and `read`, restore the mock, and assert `unitPriceCents("SKU-PEN") == 275`. Why is checking only `instanceof Serializable` insufficient?

**Exercise C — annotation:** With JUnit Jupiter, declare `@Mock(serializable = true)` and `@ExtendWith(MockitoExtension.class)`. At what point in the test lifecycle is the mock field created?

**Exercise D — object graph:** A `SessionState implements Serializable` contains `Object nonSerializable = new Object()`. Predict the error on serialization. Why does modifying a different mock in the session not fix this error?

**Exercise E — Answer:** Stub `thenAnswer` with a lambda capturing a `Thread` and a map. Why should you not claim the graph is serializable, even if the map itself can be serialized? Propose a simpler alternative.

**Exercise F — SerializableMode:** Compare BASIC and ACROSS_CLASSLOADERS. Does a round-trip in the same classloader prove restoration works in a different classloader?

**Exercise G — final class:** With the inline mock maker, why might requesting both mocking a `final` class and `serializable()` be unsupported? What design fits better if the class is just a DTO?

**Exercise H — spy:** Describe how to create a spy with settings via `mock(..., withSettings().spiedInstance(real).defaultAnswer(CALLS_REAL_METHODS).serializable())`. Why must the real object's state be examined?

**Exercise I — storing sessions:** A team puts `OrderService` and `CatalogHttpClient` into the HTTP session and tries to enable serializable on every mock. Design a `CartSnapshot` storing only necessary data and re-provide dependencies on new requests.

**Exercise J — security:** Why should an endpoint never accept arbitrary `ObjectInputStream` bytes from the internet? Suggest appropriate serializers/schemas and validation for APIs.

**Exercise K — two test types:** Write one `PriceService.total` unit test with an ordinary mock and one `CartSnapshot` Java-stream round-trip test. What does each test prove?

**Exercise L — diagnostics:** A basic mock test serializes on a dev machine, yet throws `ClassNotFoundException` on another server. Build a checklist covering classpath, classloader, versions, and compatibility; why is `serializable()` insufficient?

### Answer Hints

| Exercise | Key points |
| --- | --- |
| A | `serializable()` configures the mock for Java serialization support; unnecessary for ordinary unit tests |
| B | Actual write/read, asserting the restored instance and behavior |
| C | MockitoExtension initializes mocks per test lifecycle before test code uses them |
| D | `NotSerializableException` from the Object field; the entire graph must be eligible |
| E | Answer/lambda/captured state are not automatically Serializable; prefer `thenReturn` or tested Answers |
| F | BASIC for basic cases; ACROSS_CLASSLOADERS is opt-in; real cross-classloader tests needed |
| G | Inline final mocking has limits with serializable; prefer real DTOs or interface ports |
| H | Must inspect spy fields and dependencies; do not confuse a spy with a wrapper |
| I | Session holds value objects; services are supplied again via DI |
| J | Java deserialization risks; use JSON/schemas, validate types and data |
| K | One test protects business logic/ports; one test protects stored data |
| L | Types/classpath/classloaders/versions must be compatible; mock settings are only one condition |

## 23. Checklist Before Choosing a Serializable Mock

- [ ] I verified the system's **actual serializer** is Java native serialization.
- [ ] I only enable `serializable()` when the mock **genuinely must cross a serialization boundary**.
- [ ] I distinguish Java `Serializable` from JSON serialization.
- [ ] I test a real round-trip with `ObjectOutputStream` and `ObjectInputStream`, not just `instanceof`.
- [ ] I understand a mock being serializable does not guarantee **the entire object graph** is valid.
- [ ] Values in stubbing and `Answer`s are serializable when required by the test.
- [ ] I do not use a lambda capturing a complex resource and assume it is serializable.
- [ ] I considered interface ports instead of mocking `final` classes with unsupported modes.
- [ ] I know how `BASIC` and `ACROSS_CLASSLOADERS` differ.
- [ ] I do not treat a same-JVM round-trip as proof of multi-node/classloader compatibility.
- [ ] I check Mockito, JVM, mock maker, and classpath versions when errors arise.
- [ ] I do not assume invocation history or identity is preserved across every environment.
- [ ] I do not put Mockito mocks/proxies into durable storage when storing DTOs suffices.
- [ ] I only verify contract-level calls, avoiding serialization to save test history.
- [ ] I never deserialize Java bytes from untrusted sources.
- [ ] I separate service unit tests from snapshot/session/serialization tests.
- [ ] I use real objects for records/value objects and mock collaborators at business boundaries.
- [ ] I know when integration tests are needed for passivation, classloaders, or distributed systems.

### References

- [Mockito 5 — `MockSettings.serializable()` API](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/MockSettings.html)
- [Mockito 5 — `SerializableMode`](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/mock/SerializableMode.html)
- [Mockito 5 — `MockMakers`](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/MockMakers.html)
- [Mockito 5 — `@Mock` annotation](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/Mock.html)
- [Mockito 5 — Mockito API (serializable mocks, spies, inline maker)](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/Mockito.html)
- [Java SE 17 — `Serializable`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/Serializable.html)
- [Java SE 17 — `ObjectOutputStream`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/ObjectOutputStream.html)
- [Java SE 17 — `ObjectInputFilter`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/ObjectInputFilter.html)
- [JUnit Jupiter User Guide](https://docs.junit.org/current/user-guide/)

---

**Takeaway:** `withSettings().serializable()` and `@Mock(serializable = true)` serve a **specialized** need: a Mockito mock must cross Java native serialization. That setting **does not guarantee** that every `Answer`, spy, final class, object graph, or classloader is compatible. Test actual round-trips, use `ACROSS_CLASSLOADERS` only when specifically required, and prefer storing **real DTOs/value objects** rather than serializing mocks or services. In most unit tests, ordinary mocks at collaborator boundaries and assertions on business behavior remain the better choice.