# Mutable Objects and When Data Is Observed

## 1. The problem: capturing an argument does not necessarily capture its state at call time

Suppose you are testing a service that notifies two customers. The service reuses the same `MutableNotice` object, updating its `recipient` field before passing it to a publishing gateway:

~~~java
MutableNotice notice = new MutableNotice("", "New order");

notice.setRecipient("alice@example.com");
gateway.publish(notice);

notice.setRecipient("bob@example.com");
gateway.publish(notice);
~~~

After running the service, we use Mockito's `ArgumentCaptor` to capture the arguments of both calls:

~~~java
ArgumentCaptor<MutableNotice> captor =
        ArgumentCaptor.forClass(MutableNotice.class);

verify(gateway, times(2)).publish(captor.capture());

List<MutableNotice> captured = captor.getAllValues();
~~~

A common expectation is that `captured.get(0)` will have Alice as the recipient and `captured.get(1)` will have Bob. **That expectation is wrong** if both calls received **the same mutable object**. When inspected after the service finishes, both elements reference the object as last modified, so both see `"bob@example.com"`.

That is the core point of this lesson: **Mockito records the object passed in; it does not automatically make historical copies of the object's state on each call.**

This lesson belongs to the **Argument Captors** chapter of module **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING**: practicing test doubles, stubbing, argument matchers, `verify`, and `ArgumentCaptor` to isolate dependencies in Java unit tests. The goal is choosing the right observation timing, avoiding false passes or confusing failures, and not verifying more interaction details than the business contract demands.

After this lesson, you can:

1. Explain the difference between an **object reference**, **current state**, and a **call-time snapshot**.
2. Predict the results of `getValue()` and `getAllValues()` when the SUT mutates the same object across multiple calls.
3. Use `doAnswer` to copy the data to check **right when the mock is called**, instead of waiting until verification.
4. Understand why `List.copyOf(...)` or a Java `record` holding mutable references is not necessarily a **deep snapshot**.
5. Prefer immutable messages and contract-based tests across asynchronous boundaries.
6. Choose among `ArgumentCaptor`, matchers, state assertions, or fakes according to the test objective.

## 2. Quick recap of how ArgumentCaptor works

A standard `ArgumentCaptor` pattern:

~~~java
ArgumentCaptor<Order> captor =
        ArgumentCaptor.forClass(Order.class);

service.place(request);           // Run the real SUT.

verify(repository).save(captor.capture());

Order saved = captor.getValue();
assertEquals("ORD-42", saved.orderId());
~~~

In this example, `repository` is a mock. Mockito records the `save(order)` call; when the test runs `verify(...).save(captor.capture())`, the captor extracts the argument that was passed.

| Component | Meaning |
| --- | --- |
| `ArgumentCaptor<T>` | Utility for retrieving arguments from mock interactions |
| `capture()` | Matcher used in `verify` to collect matching arguments |
| `getValue()` | Retrieves the most recently captured value |
| `getAllValues()` | Retrieves values captured across matching calls |
| `verify(mock, times(n))` | Checks for exactly `n` matching calls; combinable with `capture()` |

With an **immutable** DTO, keeping a reference causes no problem because data never changes. With a **mutable** DTO, reading the object's fields after running the SUT can reveal its **current state**, not its state at the moment it entered the mock.

### 2.1. A captor is not a field-level recorder of objects

Suppose:

~~~java
MutableNotice notice = new MutableNotice(
        "alice@example.com", "New order");

gateway.publish(notice);
notice.setRecipient("bob@example.com");
~~~

Mockito received a reference to `notice` on the `publish` call. When the test later calls `captor.getValue().recipient()`, it sees **Bob**. Mockito did not silently store a copy with recipient equal to Alice.

This differs from capturing an immutable value like `String`, `BigDecimal`, or a record containing only immutable components. When the object itself cannot be modified, deferred observation cannot distort information in this way.

## 3. Timeline: invocation time vs. observation time

Observe the following sequence:

~~~text
T0  new MutableNotice("", "New order")
T1  notice.setRecipient("alice@example.com")
T2  gateway.publish(notice)      // First call keeps reference R
T3  notice.setRecipient("bob@example.com")
T4  gateway.publish(notice)      // Second call still references R
T5  service finishes
T6  verify(... captor.capture())
T7  getAllValues() -> [R, R]
T8  read R's recipient -> "bob@example.com"
~~~

Represented as a diagram:

~~~mermaid
sequenceDiagram
    participant SUT as BroadcastService
    participant MSG as MutableNotice R
    participant MOCK as Mock Gateway
    participant TEST as JUnit Test

    SUT->>MSG: setRecipient(Alice)
    SUT->>MOCK: publish(R) call 1
    Note over MOCK: Stores reference R
    SUT->>MSG: setRecipient(Bob)
    SUT->>MOCK: publish(R) call 2
    Note over MOCK: Stores the same reference R
    TEST->>MOCK: verify(times(2), captor.capture())
    MOCK-->>TEST: Both arguments are R
    TEST->>MSG: Read recipient on R
    MSG-->>TEST: Bob
~~~

Key observations:

- The two calls occurred at **T2** and **T4** with *different field values*.
- Both arguments stored in the interaction history are **reference R**.
- When the test observes at **T7/T8**, both see the **same latest state**.
- Having elements at two distinct indices in `getAllValues()` **does not prove** they are two distinct objects.

**Distinction needed:** Mockito records calls as they occur; using `capture()` inside `verify` later to retrieve arguments **does not mean** it freezes object contents at call time. Regardless of when the call occurred, the test must explicitly manage snapshotting if field values over time must be preserved.

## 4. Runnable example: a service intentionally reusing a mutable DTO

The example uses Java 17+, JUnit Jupiter, and Mockito. We build a service with an **intentionally error-prone** design to see the issue clearly, then fix it with immutable payloads.

Structure:

~~~text
src/
├── main/java/com/example/messaging/
│   └── BroadcastService.java
└── test/java/com/example/messaging/
    └── BroadcastServiceTest.java
~~~

The service takes a message body and a list of recipients. In the first version, it reuses one `MutableNotice` and changes the recipient before each send. `MutableGateway` is mocked so tests do not send real notifications.

### 4.1. Production code for the experiment

Place in `src/main/java/com/example/messaging/BroadcastService.java`:

~~~java
package com.example.messaging;

import java.util.List;
import java.util.Objects;

public final class BroadcastService {
    private final MutableGateway gateway;

    public BroadcastService(MutableGateway gateway) {
        this.gateway = Objects.requireNonNull(gateway);
    }

    public void broadcast(String body, List<String> recipients) {
        validate(body, recipients);

        // Intentionally reuse one object to illustrate the risk.
        MutableNotice shared = new MutableNotice("", body);

        for (String recipient : recipients) {
            shared.setRecipient(recipient);
            gateway.publish(shared);
        }
    }

    static void validate(String body, List<String> recipients) {
        if (body == null || body.isBlank()
                || recipients == null || recipients.isEmpty()) {
            throw new IllegalArgumentException("Invalid broadcast request");
        }

        for (String recipient : recipients) {
            if (recipient == null || recipient.isBlank()) {
                throw new IllegalArgumentException("Invalid recipient");
            }
        }
    }
}

final class MutableNotice {
    private String recipient;
    private final String body;

    MutableNotice(String recipient, String body) {
        this.recipient = Objects.requireNonNull(recipient);
        this.body = Objects.requireNonNull(body);
    }

    String recipient() {
        return recipient;
    }

    String body() {
        return body;
    }

    void setRecipient(String recipient) {
        this.recipient = Objects.requireNonNull(recipient);
    }
}

interface MutableGateway {
    void publish(MutableNotice notice);
}

// Snapshot DTO consisting of two immutable Strings.
record NoticeSnapshot(String recipient, String body) {}

// Better design: gateway accepts an immutable message.
interface ImmutableGateway {
    void publish(NoticeSnapshot notice);
}

final class ImmutableBroadcastService {
    private final ImmutableGateway gateway;

    ImmutableBroadcastService(ImmutableGateway gateway) {
        this.gateway = Objects.requireNonNull(gateway);
    }

    void broadcast(String body, List<String> recipients) {
        BroadcastService.validate(body, recipients);

        for (String recipient : recipients) {
            gateway.publish(new NoticeSnapshot(recipient, body));
        }
    }
}
~~~

**Design warning:** the first `BroadcastService` deliberately shares a mutable object, which is not a pattern to copy into production. If a `MutableGateway` implementation keeps the reference for asynchronous sending, Alice's message could turn into Bob's before being processed. Synchronous mock tests alone cannot prove real delivery is safe.

`ImmutableBroadcastService` gives each recipient a fresh `NoticeSnapshot`. The record has two immutable `String` fields, so message contents stay stable once created.

### 4.2. Gradle configuration used for the example

With Groovy DSL `build.gradle`:

~~~groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    testImplementation platform('org.junit:junit-bom:5.11.4')
    testImplementation 'org.junit.jupiter:junit-jupiter'
    testImplementation 'org.mockito:mockito-junit-jupiter:5.15.2'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
~~~

The versions in the snippet are fixed examples for this exercise, not meant to represent the latest library releases. `MockitoExtension` manages `@Mock` and `@Captor` fields; `useJUnitPlatform()` enables JUnit Jupiter in Gradle's `test` task.

## 5. Unit test: why `getAllValues` shows the final state

Create `src/test/java/com/example/messaging/BroadcastServiceTest.java`:

~~~java
package com.example.messaging;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

import java.util.ArrayList;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Captor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class BroadcastServiceTest {
    @Mock MutableGateway mutableGateway;
    @Mock ImmutableGateway immutableGateway;

    @Captor ArgumentCaptor<MutableNotice> mutableCaptor;
    @Captor ArgumentCaptor<NoticeSnapshot> immutableCaptor;

    @Test
    void capturedReferencesShowLatestStateNotPastSnapshots() {
        BroadcastService service = new BroadcastService(mutableGateway);

        service.broadcast(
                "New order",
                List.of("alice@example.com", "bob@example.com"));

        verify(mutableGateway, times(2))
                .publish(mutableCaptor.capture());

        List<MutableNotice> captured =
                mutableCaptor.getAllValues();

        assertEquals(2, captured.size());

        // Both positions point to the exact same object.
        assertSame(captured.get(0), captured.get(1));

        // Both see the LAST assigned recipient.
        assertEquals("bob@example.com",
                captured.get(0).recipient());
        assertEquals("bob@example.com",
                captured.get(1).recipient());
    }

    @Test
    void doAnswerCanRecordValueAtEachInvocation() {
        List<NoticeSnapshot> observedAtCallTime = new ArrayList<>();

        doAnswer(invocation -> {
            MutableNotice notice =
                    invocation.getArgument(0, MutableNotice.class);

            // Copy the two immutable Strings RIGHT WHEN mock is called.
            observedAtCallTime.add(new NoticeSnapshot(
                    notice.recipient(), notice.body()));
            return null; // Because publish(...) returns void.
        }).when(mutableGateway).publish(any(MutableNotice.class));

        BroadcastService service = new BroadcastService(mutableGateway);
        service.broadcast(
                "New order",
                List.of("alice@example.com", "bob@example.com"));

        assertEquals(
                List.of(
                        new NoticeSnapshot("alice@example.com", "New order"),
                        new NoticeSnapshot("bob@example.com", "New order")),
                observedAtCallTime);

        verify(mutableGateway, times(2))
                .publish(any(MutableNotice.class));
    }

    @Test
    void immutableMessagesRetainDistinctHistoricalValues() {
        ImmutableBroadcastService service =
                new ImmutableBroadcastService(immutableGateway);

        service.broadcast(
                "New order",
                List.of("alice@example.com", "bob@example.com"));

        verify(immutableGateway, times(2))
                .publish(immutableCaptor.capture());

        assertEquals(
                List.of(
                        new NoticeSnapshot("alice@example.com", "New order"),
                        new NoticeSnapshot("bob@example.com", "New order")),
                immutableCaptor.getAllValues());
    }

    @Test
    void invalidRecipientIsRejectedBeforePublishing() {
        BroadcastService service = new BroadcastService(mutableGateway);

        assertThrows(
                IllegalArgumentException.class,
                () -> service.broadcast(
                        "New order",
                        List.of("alice@example.com", "  ")));

        verifyNoInteractions(mutableGateway);
    }
}
~~~

The tests in this class serve distinct roles:

| Test | Verified conclusion |
| --- | --- |
| `capturedReferencesShowLatestStateNotPastSnapshots` | `ArgumentCaptor` retains **two passes of the same reference**; reading afterward reveals the final value |
| `doAnswerCanRecordValueAtEachInvocation` | `doAnswer` observes **state right as each mock call happens** and explicitly creates a snapshot |
| `immutableMessagesRetainDistinctHistoricalValues` | A fresh immutable DTO per publish gives `getAllValues()` two trustworthy historical values |
| `invalidRecipientIsRejectedBeforePublishing` | Checks real SUT validation and avoids external side effects on bad input |

In the first test, both `bob@example.com` assertions are **proof of aliasing**, not a claim that sending to the same customer twice is correct business logic. The test intentionally exposes the danger of reusing objects.

### 5.1. Interpreting the first test accurately

After `BroadcastService.broadcast(...)` finishes:

- Mock `mutableGateway` received **two calls**.
- Both calls had the **same object** `shared` as argument.
- When execution ended, `shared.recipient()` equaled Bob.
- `getAllValues()` holds two references to `shared`, not two copies.
- `assertSame` confirms the objects at both positions genuinely share the same identity.

Therefore, the statement below **is not** a valid way to verify each delivery's value in this scenario:

~~~java
// WRONG PREDICTION when the service reuses the same object:
assertEquals("alice@example.com",
        mutableCaptor.getAllValues().get(0).recipient());
~~~

It fails even though at the time of the first call, the recipient field did hold Alice. The takeaway is not "Mockito captured the wrong argument," but that **the test is reading state at a different time than what it tries to prove**.

### 5.2. What happens if you only call `getValue`?

~~~java
verify(mutableGateway, times(2))
        .publish(mutableCaptor.capture());

MutableNotice last = mutableCaptor.getValue();
assertEquals("bob@example.com", last.recipient());
~~~

`getValue()` returns the most recently captured argument. With two calls passing the same instance, that provides even less recipient history. Even when the list contains distinct references, `getValue()` only lets you observe the last capture's argument; to inspect everything, use `getAllValues()`.

## 6. `doAnswer`: creating a snapshot right when the mock is called

In `doAnswer`, the callback executes **at the exact moment the matching mock call occurs**. This lets the test build a value independent of the object that will continue being mutated:

~~~java
List<NoticeSnapshot> observations = new ArrayList<>();

doAnswer(invocation -> {
    MutableNotice message =
            invocation.getArgument(0, MutableNotice.class);

    observations.add(new NoticeSnapshot(
            message.recipient(), message.body()));

    return null;
}).when(mutableGateway).publish(any(MutableNotice.class));
~~~

The difference from `ArgumentCaptor` is that the test actively **reads fields and constructs a snapshot right inside the callback**. Afterward, if the service changes `message.recipient`, the saved `NoticeSnapshot` record still holds the old recipient string.

~~~mermaid
flowchart LR
    A["Service calls publish(mutable R)"] --> B["doAnswer runs immediately"]
    B --> C["Reads recipient and body"]
    C --> D["Creates immutable NoticeSnapshot"]
    D --> E["Stores snapshot in test list"]
    E --> F["Service continues and mutates R"]
    F --> G["Assert snapshots after completion"]
~~~

### 6.1. Why does the callback return `null`?

`MutableGateway.publish(MutableNotice)` has return type `void`. With Mockito's `doAnswer` for `void` methods, the `Answer` can return `null`:

~~~java
return null;
~~~

This return value is a Mockito callback detail, **not a business return value** of `publish`.

Avoid accidentally performing real I/O inside the callback. In unit tests, `doAnswer` should do minimal work: save a snapshot, check a condition if needed, or simulate a controlled error.

### 6.2. Why not simply store the reference inside `doAnswer`?

This snippet **does not solve** the problem:

~~~java
List<MutableNotice> observations = new ArrayList<>();

doAnswer(invocation -> {
    observations.add(
            invocation.getArgument(0, MutableNotice.class));
    return null;
}).when(mutableGateway).publish(any(MutableNotice.class));
~~~

Even though `doAnswer` runs at the right moment, the code still **stores the reference**. If the SUT keeps reusing that same object, every element in `observations` will also show the final state.

The decisive step is creating a **copy of the meaningful data** inside the callback:

~~~java
observations.add(new NoticeSnapshot(
        message.recipient(), message.body()));
~~~

Both the right observation timing **and** a stable snapshot data type are necessary.

### 6.3. When is `doAnswer` necessary, and when is it redundant?

Use `doAnswer` if:

- The DTO passed to the mock may be mutated by the SUT **after the call**.
- The same instance is passed multiple times, yet the test must protect **each call's state**.
- You need to grab values right at the boundary before a callback or subsequent logic mutates the object.

You do not necessarily need `doAnswer` if:

- The DTO is genuinely immutable and never modified after sending.
- The test only needs to verify call counts or immutable arguments.
- You only need to check the interaction via `verify(gateway).publish(expected)`.
- A fake that records snapshotted data is more readable than a complex callback.

**Limitation:** `doAnswer` in the example proves the value at the **moment the SUT called the mock**. It does not prove a real gateway, especially an asynchronous one, received and processed that value on time. Integration or contract tests are needed for real boundaries.

## 7. `record`, `List.copyOf`, and the risk of shallow snapshots

Java `record`s are convenient for describing immutable payloads, yet **a record does not automatically make its component objects immutable**.

Consider:

~~~java
record BatchNotice(String customerId, List<String> tags) {}
~~~

When constructed:

~~~java
List<String> tags = new ArrayList<>();
tags.add("created");

BatchNotice notice = new BatchNotice("CUS-01", tags);
tags.add("confirmed");
~~~

`notice.tags()` still references **the same mutable list**. Although the record's `tags` field cannot be reassigned, elements inside the list can still change.

### 7.1. Use `List.copyOf` when elements are suitable

Inside the record's compact constructor:

~~~java
record BatchNotice(String customerId, List<String> tags) {
    BatchNotice {
        tags = List.copyOf(tags);
    }
}
~~~

`List.copyOf(tags)` creates a list unmodifiable through the `List` API that does not reflect subsequent changes to the source list. For `List<String>`, since `String`s are immutable, this is generally sufficient to isolate the list contents.

However:

~~~java
final class MutableItem {
    private String code;

    MutableItem(String code) {
        this.code = code;
    }

    String code() {
        return code;
    }

    void setCode(String code) {
        this.code = code;
    }
}

record ItemBatch(List<MutableItem> items) {
    ItemBatch {
        items = List.copyOf(items);
    }
}
~~~

The list copy here is only a **shallow copy**: each `MutableItem` inside is still the same reference. If an element is modified later, `ItemBatch` also sees the new code.

### 7.2. Deep-copy to the extent needed

To snapshot element properties as well, convert to immutable DTOs:

~~~java
record ItemSnapshot(String code) {}

record ItemBatchSnapshot(List<ItemSnapshot> items) {
    ItemBatchSnapshot {
        items = List.copyOf(items);
    }
}

List<ItemSnapshot> copiedItems = sourceItems.stream()
        .map(item -> new ItemSnapshot(item.code()))
        .toList();

ItemBatchSnapshot snapshot =
        new ItemBatchSnapshot(copiedItems);
~~~

In this example, `ItemSnapshot` holds only an immutable `String`; `ItemBatchSnapshot` holds an unmodifiable list, so later changes to the source `MutableItem`s cannot corrupt the snapshot.

**There is no automatic "deep copy" suited to every object graph.** With nested data, decide which fields must remain stable and copy them according to the contract. In layered domains, a factory converting to immutable DTOs is usually cleaner than ad-hoc manual copying inside tests.

## 8. `ArgumentCaptor` with mutable objects: misleading assertions

### 8.1. Checking current state instead of historical state

~~~java
verify(mutableGateway).publish(mutableCaptor.capture());
assertEquals("alice@example.com",
        mutableCaptor.getValue().recipient());
~~~

This assertion only passes if at the **moment the test reads recipient**, the captured object still holds Alice. If the service or a collaborator changed the field, verification may fail even though the message was right when `publish` ran.

Conversely, an assertion could **falsely pass** if the field was initially wrong yet later updated to the expected value before the test read it.

### 8.2. Using `argThat` can still observe late state

~~~java
verify(mutableGateway).publish(
        argThat(message ->
                "alice@example.com".equals(message.recipient())));
~~~

`argThat` is a matcher evaluated during verification; the predicate inspects the object Mockito retained. If the same reference was mutated before verification ran, the matcher can also see **the post-mutation state**. Replacing `ArgumentCaptor` with `argThat` does not solve the timing problem on its own.

When what needs protecting is the **value at call time**, snapshot inside `doAnswer`, or better yet, pass immutable DTOs straight from the SUT.

### 8.3. Copying after `getAllValues` is too late

~~~java
verify(mutableGateway, times(2))
        .publish(mutableCaptor.capture());

List<NoticeSnapshot> lateCopies =
        mutableCaptor.getAllValues().stream()
                .map(m -> new NoticeSnapshot(
                        m.recipient(), m.body()))
                .toList();
~~~

`lateCopies` contains immutable DTOs, yet both still carry recipient Bob if `shared` already changed to Bob. The data from Alice's moment **is no longer in the reference being read**. You cannot recover history by copying late.

By contrast, `doAnswer` copying right inside `publish` preserves Alice and Bob as two distinct snapshots.

## 9. When should you change the production design?

In an application, a gateway might process an object immediately, save it for retries, enqueue it, or return control before the network actually sends the data. If the SUT keeps mutating the shared DTO, the outcome depends on gateway implementation details, creating risk.

A safer design:

~~~java
record OutboundNotice(String recipient, String body) {}

interface NoticeGateway {
    void publish(OutboundNotice message);
}

final class SafeNoticeService {
    private final NoticeGateway gateway;

    SafeNoticeService(NoticeGateway gateway) {
        this.gateway = gateway;
    }

    void broadcast(String body, List<String> recipients) {
        for (String recipient : recipients) {
            gateway.publish(new OutboundNotice(recipient, body));
        }
    }
}
~~~

Each call receives a **new object with immutable contents**. Tests can capture with `ArgumentCaptor<OutboundNotice>` and compare against expected lists after the SUT runs, because the `String` fields cannot be mutated.

Beyond immutable DTOs, consider the **ownership** contract: who is allowed to modify or retain a reference? A clear rule might be "After publishing, the caller must not mutate the payload" or "The gateway receives an immutable snapshot." Designs using immutable values are easier to uphold than implicit conventions.

**Careful:** immutable payloads do not automatically solve every asynchronous bug (processing order, duplicate delivery, dropped messages, timeouts). They specifically address the risk of **data being altered after handing off a reference**.

## 10. With multiple calls, does `getAllValues` retain enough information?

`getAllValues()` is helpful when you need to check the **count and order of captured arguments**:

~~~java
verify(gateway, times(3)).publish(captor.capture());

List<NoticeSnapshot> values = captor.getAllValues();
assertEquals(3, values.size());
~~~

If each call passes a **separate immutable record**, the list lets you check payloads in call order.

If calls pass the same mutable object, the list can hold three references to the same instance. `values.size() == 3` is still true because three calls occurred, yet the field value at each index **is not a separate snapshot**.

### 10.1. Do not confuse `getValue` with `getAllValues`

| API | Observed value | Pitfall |
| --- | --- | --- |
| `getValue()` | Last argument among captured values | Provides no history of earlier calls |
| `getAllValues()` | List of captured arguments | Elements may be the exact same mutable object |
| `assertSame(a, b)` | Whether two references point to the same instance | Use when proving aliasing matters |
| `assertEquals(a, b)` | Whether two values are considered equal by `equals` | On mutable objects not overriding `equals`, often compares references |

In this lesson, `MutableNotice` does not override `equals`, so `assertSame` expresses identity more clearly than `assertEquals`. For `NoticeSnapshot` records, `assertEquals` checks contents appropriately.

### 10.2. Do not infer real-time timing from capture order

Element order in `getAllValues()` reflects the order of matching captured interactions; it does not tell you timestamps, processing latency, or I/O completion order in the real system. A message sent earlier at the API level is not guaranteed to be processed first by a broker or recipient.

If the contract requires **cross-dependency order** such as "save order before publishing event," use `InOrder` to check the call relationship. If the requirement involves asynchronous completion or latency, use synchronization primitives and integration tests.

## 11. Using `@Captor` properly

There are two ways to create a captor in tests:

~~~java
ArgumentCaptor<NoticeSnapshot> captor =
        ArgumentCaptor.forClass(NoticeSnapshot.class);
~~~

Or via annotation:

~~~java
@Captor
ArgumentCaptor<NoticeSnapshot> captor;
~~~

With `@Captor`, the captor must be initialized by an appropriate Mockito mechanism, such as `@ExtendWith(MockitoExtension.class)`. If you forget the extension and call no other initialization method, the field may be `null`.

The `@Captor` annotation is particularly helpful with generic types:

~~~java
@Captor
ArgumentCaptor<List<String>> tagsCaptor;
~~~

You still must recognize that `List<String>` is a mutable object, and capturing a list **does not make the list immutable**. Any snapshotting requirement must be handled intentionally.

### 11.1. Captors belong in verification, not business data setup

Recommended usage:

~~~java
service.execute(request);
verify(repository).save(captor.capture());
assertEquals(expected, captor.getValue());
~~~

Captors should primarily be used in the **Assert/Verify** step after the SUT runs. Avoid using `captor.capture()` as a matcher in stubbing just to extract data: when stubbing is not called, error messages can be obscure, and SUT behavior gets driven by capture details.

In many tests, if the expected argument is already known, `verify(repository).save(expected)` is simpler and introduces less coupling.

### 11.2. When the captor has captured no argument yet

`getValue()` has no meaningful value before a successful capture. Start with a proper verification:

~~~java
verify(repository).save(captor.capture());
Order saved = captor.getValue();
~~~

If the SUT does not call `save`, `verify` itself should fail. Do not call `getValue()` before an interaction has been captured.

## 12. Multithreading, asynchrony, and completion timing

Observation timing becomes harder when the SUT runs asynchronously:

- The SUT may push a mutable object into a queue and mutate it before a worker processes it.
- Mock `publish(...)` may be called from another thread after the test method continues.
- The test may read `getAllValues()` too early before some calls occur.

In unit tests, design an **explicit synchronization point**: use a completion stage, future, latch, or test-controlled scheduler/executor. Only verify after the behavior under test has completed according to the contract.

If a test must snapshot across multiple threads, the structure holding results must also be thread-safe, with proper happens-before synchronization on reads/writes. A plain `ArrayList` like in the synchronous example in section 5 is **not** safe for concurrent writes from multiple threads.

**Never use `Thread.sleep` with arbitrary durations** hoping a mock has been called. That leads to flaky tests. Nor should you assume `doAnswer` snapshots at the moment an external system handles the message: it only runs when the **mock** invocation executes.

## 13. Verifying interactions just enough when data is mutable

When discovering an aliasing issue, a common wrong reaction is adding tons of `verify`, `InOrder`, and `ArgumentCaptor` calls to "lock down" every line of code. However, such tests become fragile and may still miss observation-timing bugs.

Choose based on the goal:

| Goal | Suitable testing approach |
| --- | --- |
| Only need to know repository was called with an immutable ID | `verify(repository).load("ORD-42")` |
| Inspect an immutable record payload published | `ArgumentCaptor<NoticeSnapshot>` or verify with a concrete value |
| Inspect state **at the exact call time** of a mutable DTO | `doAnswer` creating an immutable snapshot inside the callback |
| Inspect object arguments passed multiple times | `getAllValues()` combined with `assertSame`/identity check |
| Inspect state after processing in a fake repository | Assert collection or state inside the fake |
| Verify order: save order before publishing event | `InOrder` on repository/publisher |
| Verify no side effects on invalid input | `verifyNoInteractions(...)` |
| Verify real gateway serializes payload properly | Integration or contract test with real adapter |

Each verification should guard something meaningful. `ArgumentCaptor` is very helpful when the SUT constructs DTOs and information sits inside fields, yet always check **whether the object can be mutated after handoff** before choosing when to assert.

## 14. Common mistakes and how to handle them

| Symptom | Cause | How to fix |
| --- | --- | --- |
| `getAllValues()` has two elements but both show Bob | Both calls used the same mutable instance | Use `assertSame` to confirm aliasing; snapshot at invocation to check history |
| Test expects Alice yet captor sees Bob | SUT changed the field after the call | Do not treat a captor as a snapshot; use `doAnswer` or immutable payloads |
| `argThat` also sees the modified field | Matcher inspects the current reference at verify time | Do not treat matchers as history; snapshot when mock is called |
| Copying the list after `getAllValues()` is still wrong | Copy was made **after** the source data changed | Copy data inside `doAnswer` |
| `List.copyOf` did not prevent elements from mutating | Shallow copy; elements remain mutable | Convert elements to immutable DTOs and copy deeply enough |
| Record with `List<MutableItem>` still changes | Record only freezes the reference to the list | Create a snapshot record containing immutable elements |
| `getValue()` has no data | Verification has not captured any call | Call SUT, verify the right argument before reading captor |
| `@Captor` is null | Missing Mockito initialization | Use `MockitoExtension` or proper initialization |
| `doAnswer` stored object yet still sees Bob | Callback stored reference instead of copying | Build an immutable snapshot right inside the callback |
| Async test passes sometimes and fails other times | Did not wait for completion or shared unsafe data structures | Synchronize on job lifecycle, use suitable data structures |
| Mock test passes yet production sends to wrong recipient | Real adapter held reference to mutable DTO for deferred processing | Design immutable payloads and integration-test serialization/queues |
| Test checks every internal call yet misses mutation | Over-verification fails to answer data timing questions | Assert contract, observation timing, and ownership boundaries |

### 14.1. "Two items in the list" does not mean "two copies"

The snippet:

~~~java
List<MutableNotice> values = captor.getAllValues();
assertEquals(2, values.size());
~~~

only proves two captures occurred. To know whether there are two distinct instances, check identity when that is what the test wants to prove:

~~~java
assertSame(values.get(0), values.get(1)); // Same instance.
~~~

If the contract requires two independent messages, sharing the same instance is a design smell to fix; however, not every object-reuse pattern is wrong if the receiving API synchronously copies data under a clear contract. Evaluate based on how the real dependency consumes data.

### 14.2. Do not deduce past state from current state

`captor.getValue().recipient()` shows a value **at read time**. From that value alone, you cannot reverse-engineer what `recipient` held before the last mutation unless you have independent historical evidence. Knowing Mockito recorded the `publish` call does not equate to it recording all field values at that moment.

That is why this lesson uses `doAnswer` to build timely snapshots, or shifts the design toward immutability.

## 15. Practice exercises

### Exercise 1 — Predict captor output

Use `BroadcastService` with three recipients `"alice@example.com"`, `"bob@example.com"`, and `"carol@example.com"`. Verify `times(3)` and call `getAllValues()`. Predict the `recipient` value across all three elements and explain why.

### Exercise 2 — Check identity

Use `assertSame(captured.get(0), captured.get(1))`, then replace `BroadcastService` with a version that constructs a fresh `MutableNotice` per loop iteration. Re-run the test. Explain the difference between **the same instance** and **two instances with different contents**.

### Exercise 3 — Snapshot at the wrong time

After `getAllValues()`, build a list of `NoticeSnapshot` using `stream().map(...).toList()`. Explain why the new list can still contain the same final recipient at every position.

### Exercise 4 — Snapshot at the right time

Use `doAnswer` and create `NoticeSnapshot` when `publish` is called. Assert the list in order: Alice, Bob, Carol. Explain why you must copy values inside the callback rather than merely adding `MutableNotice` to a list.

### Exercise 5 — Immutable design

Replace `MutableNotice` with record `NoticeSnapshot` and allocate a new instance per recipient. Write a test using `ArgumentCaptor<NoticeSnapshot>` without `doAnswer`. Comment on the clarity of this test compared to using mutable DTOs.

### Exercise 6 — `List.copyOf` and nested mutable elements

Create a record `Batch(List<MutableItem>)` that copies the list in its constructor. Then modify `code` on a source `MutableItem` and inspect the record. Fix the design to snapshot each element's `code` field too.

### Exercise 7 — `argThat` is no substitute for a snapshot

With the service sharing `MutableNotice`, write `verify(...).publish(argThat(n -> n.recipient().equals("alice@example.com")))` after the SUT finishes. Explain why the matcher sees the new state and fails to verify the recipient at the first call.

### Exercise 8 — Fake vs. captor trade-off

Write a `FakeImmutableGateway` that stores a list of `NoticeSnapshot`. Compare assertions on the fake's list with `ArgumentCaptor<NoticeSnapshot>`. Identify when each expresses business requirements more clearly without verifying every operation.

### Exercise 9 — Asynchronous systems

Suppose a gateway pushes a `MutableNotice` reference into a queue for a worker to read later. Analyze what happens if the SUT updates `recipient` before the worker runs. Propose an immutable payload contract and an integration test verifying actual data passing through the queue.

## 16. End-of-lesson checklist

- [ ] I understand `ArgumentCaptor` retrieves argument references, **without automatically snapshotting object state**.
- [ ] I can explain why two calls passing the same mutable instance can display the same field value when read afterward.
- [ ] I know how to use `assertSame` when needing to prove aliasing.
- [ ] I distinguish `getValue()` from `getAllValues()`.
- [ ] I use `doAnswer` to create snapshot DTOs **right when the mock is called**.
- [ ] I do not merely store mutable references inside a callback and mistake that for snapshotting.
- [ ] I know a `record` is only shallowly immutable if it holds references to mutable collections or objects.
- [ ] I know `List.copyOf` copies the collection without deep-copying mutable elements.
- [ ] I know when immutable DTOs are better than complicating tests with callbacks.
- [ ] I do not use `argThat` post-run as a tool to reconstruct historical values of mutated fields.
- [ ] I test asynchronous code using explicit completion points rather than arbitrary `Thread.sleep`.
- [ ] I only verify interactions reflecting the business contract and add integration tests when needed.

**Takeaway:** what matters is not only **"Which argument was passed?"** but also **"What value did the data inside the argument hold at what moment?"**. `ArgumentCaptor` is well-suited to capturing references from mock interactions; to protect call-time state of mutable objects, capture timely snapshots via `doAnswer` or design immutable payloads from the start.
