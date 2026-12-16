# `getAllValues` to Verify Data Across Multiple Calls

When a service calls the same collaborator multiple times, checking only the last call can miss bad data in earlier calls. Mockito provides `ArgumentCaptor<T>` to collect arguments passed to a mock; specifically, **`getAllValues()` returns a list of the captured values**, making it suitable for inspecting the entire sequence of data sent out by the system under test (SUT).

For example, a service processes three inventory reservation requests, accepts two, and rejects one. We want to know: did the service emit **exactly two events**, is the content of each event accurate, and does the emission order obey the contract? `getAllValues()` helps answer those questions after the interaction has been verified.

This lesson belongs to the **Argument Captors** chapter of the Mockito practice module for Java unit testing. The focus is on combining `verify(..., times(n))`, `captor.capture()`, and `getAllValues()`; distinguishing them from `getValue()`; handling multiple arguments; understanding limitations with varargs/mutable objects; and avoiding over-verification that makes tests fragile under refactoring.

## 1. The problem: one mock called multiple times

Suppose a `ReservationBatchService` sends events to `ReservationEventSink` after each successful reservation:

~~~mermaid
flowchart LR
    T["JUnit 5 test"] --> S["ReservationBatchService<br/>Real SUT"]
    S --> I["InventoryPort<br/>Mockito mock"]
    S --> E["ReservationEventSink<br/>Mockito mock"]
    E -. "production" .-> M["Message broker / outbox"]
    I -. "production" .-> A["Inventory API"]
    E --> C["ArgumentCaptor<br/>captures each ReservationEvent"]
    C --> L["getAllValues()<br/>List&lt;ReservationEvent&gt;"]
~~~

If the service calls:

~~~java
sink.publish(new ReservationEvent("O-1", "SKU-A", 2));
sink.publish(new ReservationEvent("O-3", "SKU-C", 3));
~~~

we can use a single captor to collect **both** `ReservationEvent` arguments in one verification:

~~~java
ArgumentCaptor<ReservationEvent> events =
    ArgumentCaptor.forClass(ReservationEvent.class);

verify(sink, times(2)).publish(events.capture());

List<ReservationEvent> published = events.getAllValues();
~~~

`published` contains data from the two matching calls, in the order captured within this verification context. The lines above illustrate the syntax; they must run **after** the SUT actually calls `sink.publish(...)`. Mockito does not write to a real message broker, and a captor does not prove external infrastructure outside the JVM received the events.

## 2. How do `getValue()` and `getAllValues()` differ?

| API | Returned content | When to use |
| --- | --- | --- |
| `captor.capture()` | Registers argument capture in a Mockito call. | Placed **inside** `verify(mock).method(captor.capture())`. |
| `captor.getValue()` | The **last** captured value. | When verifying one call, or intentionally caring only about the final argument. |
| `captor.getAllValues()` | `List<T>` containing **all** values recorded by the captor. | When a method was called multiple times and the entire argument sequence must be checked. |

Suppose a captor sequentially captured three strings `"A"`, `"B"`, `"C"`:

~~~java
String last = captor.getValue();           // "C"
List<String> all = captor.getAllValues();  // ["A", "B", "C"]
~~~

This illustrates the result **after capturing**, not runnable code against an unpopulated captor. `getValue()` does not return the first call or an arbitrary element; with multiple values, it returns the **last captured value**. If no value has been captured yet, calling `getValue()` has no valid data to return and Mockito may throw an exception.

**Key rule:** `capture()` registers a Mockito matcher; it does not produce test data. Never call `captor.capture()` to obtain an object to feed into the SUT or pass to `assertEquals` as an expected value. Retrieve data via `getAllValues()` **after verification**.

## 3. Sample service: receiving three requests and emitting two events

We use Java 17+ with `record` so data objects are immutable and have value-based `equals`. The types below are an example in the same package; in a real project they can be split into separate files following Java conventions.

~~~java
import java.util.List;
import java.util.Locale;
import java.util.Objects;

interface InventoryPort {
    boolean reserve(String sku, int quantity);
}

interface ReservationEventSink {
    void publish(ReservationEvent event);
}

record ReservationLine(String orderId, String sku, int quantity) {}

record ReservationEvent(String orderId, String sku, int quantity) {}

record BatchResult(int accepted, int rejected) {}

final class ReservationBatchService {
    private final InventoryPort inventory;
    private final ReservationEventSink sink;

    ReservationBatchService(InventoryPort inventory, ReservationEventSink sink) {
        this.inventory = Objects.requireNonNull(inventory);
        this.sink = Objects.requireNonNull(sink);
    }

    BatchResult process(List<ReservationLine> lines) {
        Objects.requireNonNull(lines, "lines");
        int accepted = 0;
        int rejected = 0;

        // Illustrative contract: process in input list order.
        for (ReservationLine line : lines) {
            if (line.quantity() <= 0) {
                throw new IllegalArgumentException("Quantity must be positive");
            }

            String sku = Objects.requireNonNull(line.sku(), "sku")
                .trim()
                .toUpperCase(Locale.ROOT);

            if (sku.isEmpty()) {
                throw new IllegalArgumentException("Invalid SKU");
            }

            if (inventory.reserve(sku, line.quantity())) {
                sink.publish(
                    new ReservationEvent(line.orderId(), sku, line.quantity())
                );
                accepted++;
            } else {
                rejected++;
            }
        }

        return new BatchResult(accepted, rejected);
    }
}
~~~

With inputs ordered as `O-1`, `O-2`, `O-3`:

- `O-1` is in stock; the service emits an event for `SKU-A`.
- `O-2` is out of stock; the service emits no event.
- `O-3` is in stock; the service emits an event for `SKU-C`.

The **public result** must be `BatchResult(2, 1)`. The **business side effect** must be two `sink.publish(...)` calls carrying the exact data for `O-1` and `O-3`, in the order the requests are processed in this example.

## 4. Complete test with `times(2)` and `getAllValues()`

The example uses **JUnit Jupiter (JUnit 5)** and Mockito. `MockitoExtension` initializes both mocks before each test. The SUT is constructed directly via its constructor so it is clear which mocks are injected.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertIterableEquals;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class ReservationBatchServiceTest {
    @Mock InventoryPort inventory;
    @Mock ReservationEventSink sink;

    @Test
    void multipleRequestsCaptureTwoEventsInOrder() {
        // Arrange: real input data, not matchers.
        List<ReservationLine> lines = List.of(
            new ReservationLine("O-1", " sku-a ", 2),
            new ReservationLine("O-2", "SKU-B", 1),
            new ReservationLine("O-3", "sku-c", 3)
        );

        when(inventory.reserve("SKU-A", 2)).thenReturn(true);
        when(inventory.reserve("SKU-B", 1)).thenReturn(false);
        when(inventory.reserve("SKU-C", 3)).thenReturn(true);

        ReservationBatchService service =
            new ReservationBatchService(inventory, sink);

        // Act: call real SUT logic.
        BatchResult result = service.process(lines);

        // Assert: public batch output.
        assertEquals(new BatchResult(2, 1), result);

        // Verify: exactly two events were sent to the sink.
        ArgumentCaptor<ReservationEvent> captor =
            ArgumentCaptor.forClass(ReservationEvent.class);
        verify(sink, times(2)).publish(captor.capture());

        // Assert all data passed across this boundary.
        assertIterableEquals(
            List.of(
                new ReservationEvent("O-1", "SKU-A", 2),
                new ReservationEvent("O-3", "SKU-C", 3)
            ),
            captor.getAllValues()
        );
    }
}
~~~

Why verify both sides?

1. `assertEquals(new BatchResult(2, 1), result)` proves the service returns **the right accepted/rejected counts**.
2. `verify(sink, times(2)).publish(captor.capture())` proves there were **exactly two publish calls** and instructs Mockito to capture each argument.
3. `assertIterableEquals(expected, captor.getAllValues())` proves **both payloads** are correct, not only the last one.
4. `record` enables value-based comparison of events; `assertIterableEquals` preserves **ordering** semantics because the example contract specifies publishing in input order.

In this scenario, we do not need extra `verify(inventory).reserve(...)` calls for each line: the stubbing plus results/events already demonstrate the primary behavior. If **exact reservation call ordering** were its own separate contract, test it in a dedicated scenario; do not verify it merely because Mockito allows it.

### When `times(n)` is a meaningful condition

`times(2)` fits because the batch accepts exactly two requests and each accepted request must emit one event. It is not merely a loop detail; it is part of the **one-event-per-successful-request rule**.

If the count is not fixed and not part of the contract, a different verification mode such as `atLeastOnce()` may be appropriate before checking captured data as needed. However, do not relax the count if doing so could let unexpected duplicate events go undetected.

## 5. Checking the whole list after capture

There are several ways to check the `getAllValues()` list; the choice depends on the business properties to protect.

### Comparing the full list when order matters

~~~java
List<ReservationEvent> actualEvents = captor.getAllValues();

assertIterableEquals(
    List.of(
        new ReservationEvent("O-1", "SKU-A", 2),
        new ReservationEvent("O-3", "SKU-C", 3)
    ),
    actualEvents
);
~~~

Because this is an ordered `List`, the comparison will fail if events are swapped. That is desirable **only when** the service guarantees processing/publishing in order.

### Checking individual properties of each element

If you only want to diagnose a few fields:

~~~java
List<ReservationEvent> events = captor.getAllValues();

assertEquals(2, events.size());
assertEquals("O-1", events.get(0).orderId());
assertEquals("SKU-A", events.get(0).sku());
assertEquals(3, events.get(1).quantity());
~~~

This helps when objects have many properties, though it can be verbose and cause the test to overlook some elements. When the model is a small `record`, comparing the entire list as in the main test is usually clearer.

### When order is not part of the contract

For concurrent services, event order should not be assumed. You can compare a **multiset**: elements and **occurrence counts** must match, while order does not matter.

One way in JUnit without adding an assertion library is counting frequencies:

~~~java
import static java.util.stream.Collectors.counting;
import static java.util.stream.Collectors.groupingBy;
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import java.util.Map;
import java.util.function.Function;

// Placed in the test after verification and capture succeed.
List<ReservationEvent> expected = List.of(
    new ReservationEvent("O-1", "SKU-A", 2),
    new ReservationEvent("O-3", "SKU-C", 3)
);

Map<ReservationEvent, Long> expectedCounts =
    expected.stream().collect(
        groupingBy(Function.identity(), counting())
    );

Map<ReservationEvent, Long> actualCounts =
    captor.getAllValues().stream().collect(
        groupingBy(Function.identity(), counting())
    );

assertEquals(expectedCounts, actualCounts);
~~~

**Do not simply compare `Set`s** if duplicate events are meaningful: a `Set` discards multiplicity and could miss emitting two identical events instead of one. With AssertJ (if the project already uses it), `containsExactlyInAnyOrder(...)` expresses this more concisely; that is an assertion library feature, not a Mockito-specific one.

## 6. `@Captor` helps reduce repetitive initialization code

Instead of writing `ArgumentCaptor.forClass(...)` in every test, Mockito supports the `@Captor` annotation:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Captor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class ReservationBatchWithCaptorAnnotationTest {
    @Mock InventoryPort inventory;
    @Mock ReservationEventSink sink;

    @Captor ArgumentCaptor<ReservationEvent> events;

    @Test
    void retrievesListOfPublishedEvents() {
        when(inventory.reserve("SKU-X", 1)).thenReturn(true);
        when(inventory.reserve("SKU-Y", 2)).thenReturn(true);

        ReservationBatchService service =
            new ReservationBatchService(inventory, sink);

        BatchResult result = service.process(List.of(
            new ReservationLine("O-X", "SKU-X", 1),
            new ReservationLine("O-Y", "SKU-Y", 2)
        ));

        assertEquals(new BatchResult(2, 0), result);

        verify(sink, times(2)).publish(events.capture());
        assertEquals(
            List.of(
                new ReservationEvent("O-X", "SKU-X", 1),
                new ReservationEvent("O-Y", "SKU-Y", 2)
            ),
            events.getAllValues()
        );
    }
}
~~~

`@Captor` **does not capture arguments automatically**: you still must pass `events.capture()` into the verified call. `MockitoExtension` initializes `@Captor` fields alongside `@Mock` fields. Without the extension or an equivalent annotation-initialization mechanism, the field may remain `null`.

**Which to choose?** For a standalone test, inline `forClass(...)` shows which scenario owns the captor. If the entire test class repeatedly captures the same type, `@Captor` can reduce boilerplate. Either way, avoid sharing a captor holding recorded history across independent scenarios.

## 7. A method with multiple parameters: use two captors or one record

Suppose a notification port accepts two separate parameters:

~~~java
interface NotificationPort {
    void send(String recipientId, String templateCode);
}
~~~

The SUT calls sequentially:

~~~java
notifier.send("C-1", "WELCOME");
notifier.send("C-2", "REMINDER");
~~~

After running the real SUT, each argument position can be captured using **two independent captors**:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import org.mockito.ArgumentCaptor;

// Placed in the test after notifier received two calls.
ArgumentCaptor<String> recipients =
    ArgumentCaptor.forClass(String.class);
ArgumentCaptor<String> templates =
    ArgumentCaptor.forClass(String.class);

verify(notifier, times(2)).send(
    recipients.capture(),
    templates.capture()
);

assertEquals(
    List.of("C-1", "C-2"),
    recipients.getAllValues()
);
assertEquals(
    List.of("WELCOME", "REMINDER"),
    templates.getAllValues()
);
~~~

Each list contains data from **one parameter position** across matching calls. Within the same verification and two normal calls, element at index `i` in the recipients list corresponds to element at index `i` in the templates list.

If the fields must always be handled as a single **business unit**, an API taking a `Notification(recipientId, templateCode)` record can make both production and unit tests easier to read: only one `ArgumentCaptor<Notification>` is needed. However, do not alter production signatures just to save one line of test code.

**Avoid reusing a single captor for two positions just because both are `String`.** That mixes two kinds of data into one list, losing the distinction between "list of recipients" and "list of templates."

## 8. `getAllValues()` across multiple verifications and varargs methods

### One captor used across multiple verifications

A captor continues accumulating values across multiple verifications. `getAllValues()` returns **everything that captor recorded**, without scoping itself to one method or business scenario.

Therefore:

- Prefer creating a **fresh captor for each verification goal**.
- When collecting all calls to the same method, normally use **a single** `verify(mock, times(n)).method(captor.capture())`.
- Do not reuse a captor for unrelated verifications and then treat `getAllValues()` as a global call log of the mock.
- Do not assume element positions represent global chronological order if values were accumulated across separate verifications.

`getAllValues()` is a list of **captured arguments**, not an API for querying a mock's entire history. The verification expression determines which calls are inspected and which values are collected.

### Varargs methods

Consider a method with a variable-length parameter:

~~~java
interface TagPublisher {
    void publish(String... tags);
}
~~~

With varargs, Mockito documentation describes `getAllValues()` as returning **captured values from multiple invocations**, including cases where varargs elements are flattened into a single list. Do not assume `getAllValues()` always preserves the boundary between `["A", "B"]` from the first call and `["C"]` from the second call.

Whether element-by-element or whole-array capture happens also depends on the captor's type and the Mockito API/version. If a test must protect **argument groups per call**, choose an appropriately typed captor or design an API accepting an explicit request/record object, then verify based on the specific contract. Do not copy a varargs captor snippet written for another Mockito version without verifying its semantics.

## 9. Two special traps: mutable objects and nondeterministic ordering

### Captors hold references, not state snapshots

Suppose a service reuses **the same mutable object** `event`:

~~~java
// Risk illustration:
// event.setStatus("FIRST");
// sink.publish(event);
// event.setStatus("SECOND");
// sink.publish(event);
~~~

The captor may record **the same reference** on both calls. When inspecting `getAllValues()` afterward, both elements may reflect the object's **latest state**, rather than `FIRST` and `SECOND` like a snapshot.

Therefore:

- Prefer passing immutable objects (such as `record`s) at event-publishing boundaries.
- Do not rely on a captor to "freeze" mutable contents at the time the mock was called.
- If the contract requires a data snapshot at send time, design/copy the data explicitly and test at the appropriate level.

### Do not enforce ordering on asynchronous systems

In the synchronous test of `ReservationBatchService`, input order is guaranteed by the loop. In an asynchronous or multi-threaded service, call order can depend on scheduling.

When order is not part of the contract, `assertIterableEquals(...)` can make tests *flaky*. Check the right set of values and occurrence counts rather than assuming the first event always comes from the first task. If strict ordering is required by the specification, design a mechanism to enforce order and test that mechanism explicitly.

## 10. Common mistakes

| Symptom | Likely cause | How to handle |
| --- | --- | --- |
| `getAllValues()` is empty | Not captured yet, called too early, or verification did not run. | Call the real SUT first; run `verify(...).method(captor.capture())` before reading the list. |
| `getValue()` only returns the last event | That API only returns the last captured value. | Use `getAllValues()` to check all calls. |
| `Wanted 2 times but was 1 time` | SUT emitted too few events or test conditions differed from expected. | Check scenario, stubbing, and the "one event per successful request" rule. |
| `Wanted 2 times but was 3 times` | SUT emitted extra or duplicate events. | Do not replace with `atLeast(2)` if duplicate emission is a business bug. |
| `ArgumentCaptor.capture()` used as input data | `capture()` is a matcher, not an object factory. | Put `capture()` in verification; use real data when calling the SUT. |
| Event contents across calls all match the final state | Captor holds references to a mutated object. | Use immutable payloads or copy data at the right time. |
| Order assertions fail intermittently | Service publishes asynchronously with no order guarantee. | Compare order-independently while preserving occurrence counts. |
| `@Captor` is `null` | `MockitoExtension` or annotation initialization is not enabled. | Configure the extension or use `ArgumentCaptor.forClass(...)`. |
| Test breaks on refactoring despite right behavior | Verified counts/order not in the contract. | Narrow verification to business side effects and payloads. |
| Test passes yet real message broker/database fails | Mockito only records calls to mocks. | Write integration/contract tests for adapters and real infrastructure. |

### `ArgumentCaptor` or `argThat` / `eq`?

All three have their place:

~~~java
// 1. Expected object is known and equals is suitable:
verify(sink).publish(
    new ReservationEvent("O-1", "SKU-A", 2)
);

// 2. Only a short condition needs checking:
verify(sink).publish(
    org.mockito.ArgumentMatchers.argThat(
        event -> event != null && event.quantity() > 0
    )
);

// 3. Multiple calls, need to inspect full payloads:
verify(sink, times(2)).publish(captor.capture());
List<ReservationEvent> events = captor.getAllValues();
~~~

These are **three alternative verification approaches**, not three lines that must all run in the same test. If there is only one call and one expected value, `verify(mock).method(expected)` is usually shorter and clearer than a captor. Use `getAllValues()` when **the collection of multiple arguments itself** is what needs proving.

## 11. Exercise: checking multiple notification deliveries

A `ReminderService` iterates over a list of overdue invoices and calls:

~~~java
interface ReminderGateway {
    void send(Reminder reminder);
}

record Reminder(String invoiceId, String customerId, int overdueDays) {}
~~~

Suppose the service sends notifications for three overdue invoices while skipping invoices not yet due.

**Practice instructions:**

1. Create an `ArgumentCaptor<Reminder>` for `ReminderGateway.send(...)`.
2. Use `verify(gateway, times(3))` with `captor.capture()` to collect the arguments.
3. Use `getAllValues()` to confirm each `invoiceId`, `customerId`, and `overdueDays` matches the requirements.
4. If the service does not guarantee order, replace the ordered assertion with a multiset comparison that preserves occurrence counts.
5. Explain why `captor.getValue()` is insufficient and why `capture()` must not be used to construct input `Reminder` objects.

**Reference code skeleton**, used after the real SUT has called the mock:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;

import java.util.List;
import org.mockito.ArgumentCaptor;

ArgumentCaptor<Reminder> captor =
    ArgumentCaptor.forClass(Reminder.class);

verify(gateway, times(3)).send(captor.capture());

List<Reminder> actual = captor.getAllValues();
assertEquals(3, actual.size());

// Add assertions with the three expected Reminder objects
// matching ReminderService's ordering contract.
~~~

This is an **illustrative skeleton placed inside a test method** that has already instantiated and executed `ReminderService` with a mock `gateway`. Specific invoice and customer names should come from the scenario's test data, not from Mockito matchers.

## 12. Checklist for applying `getAllValues()` purposefully

1. **Real SUT:** Did the test run real service logic, rather than calling the mock directly just to test Mockito?
2. **Right mock:** Is the verified object the exact collaborator the SUT received via its constructor?
3. **Right method:** Is `capture()` inside the verified method call, not inside inputs/fixtures/assertions?
4. **Right call count:** Does `times(n)` reflect a business rule, rather than an implementation loop count?
5. **Right data:** Is `getAllValues()` read **after verification**, and each required payload compared?
6. **Right order:** If asserting order, does the contract actually guarantee that order?
7. **Right multiplicity:** If ignoring order, are duplicate or missing events still caught?
8. **Immutability:** Could the payload be mutated after the mock received it, causing the captor not to reflect call-time state?
9. **No mixed goals:** Are separate captors used for distinct parameter positions or independent verification targets?
10. **No over-checking:** Could `verify(expected)` be used directly instead of a captor if only one call matters?
11. **Right test boundary:** Does this unit test confirm outgoing requests while a real adapter has integration tests when needed?

**Takeaway:** `ArgumentCaptor.getAllValues()` lets you inspect **all data from multiple captured calls**, rather than seeing only the last one via `getValue()`. Use `verify(..., times(n)).method(captor.capture())` after running the SUT, then compare the list against expected data according to the contract's rules for content, count, and order. A captor observes effects on a mock; unit test quality comes from choosing **the right interactions to protect**, avoiding tests that break on refactoring.
