# Execution Schedulers

## subscribeOn: Changing Where Source Subscription Occurs

A reactive pipeline describes how data flows from a source through operators to a subscriber. However, subscribing to a source is itself work that may need scheduling: a cold source might open a cursor, call a synchronous library, read a file, or register a listener. If these operations run on the application's event-processing thread, they can block the thread and slow down other requests.

Project Reactor provides **subscribeOn** to control the scheduler used when subscribing to the source. With synchronous sources, signals emitted directly during subscription are typically also produced on the thread used by that scheduler. This is particularly useful when wrapping a blocking API into a **Mono** or **Flux**.

**subscribeOn** plays a different role from **publishOn**. subscribeOn schedules subscribing and requesting upstream; publishOn shifts processing of downstream signals after the operator's placement onto the chosen scheduler. Understanding this boundary helps place schedulers properly and avoids expecting every part of a pipeline to automatically run on the same thread.

### 1. Subscription travels from subscriber back to source

When **subscribe** is called, subscription travels backward from the subscriber toward the source publisher. Publishers establish subscriptions along the operator chain, after which the source begins emitting data according to demand:

~~~text
Assembly:
Source -> map -> filter -> Subscriber

Subscription:
Subscriber <- filter <- map <- Source

Data signals:
Source -> map -> filter -> Subscriber
~~~

Subscription flows upstream, while data signals flow downstream. Therefore, changing the scheduler at the subscription stage can affect where the source is invoked and where synchronous upstream operators process the signals emitted by the source.

For example, **Flux.range** is a synchronous source. When a subscriber subscribes, the source emits elements while handling the subscription:

~~~java
import reactor.core.publisher.Flux;

Flux.range(1, 3)
    .map(value -> value * 10)
    .subscribe(System.out::println);
~~~

Without a scheduling operator, the synchronous source and the transformation may run on the thread calling **subscribe**. In a reactive web application, that thread may be an event-loop thread; performing blocking work on this thread can reduce the capacity to serve concurrent requests.

### 2. subscribeOn schedules source subscription

**subscribeOn(scheduler)** instructs Reactor to perform the upstream subscription process on the chosen scheduler:

~~~java
import reactor.core.publisher.Flux;
import reactor.core.scheduler.Schedulers;

Flux.range(1, 3)
    .map(value -> value * 10)
    .subscribeOn(Schedulers.single())
    .subscribe(value ->
        System.out.println(
            Thread.currentThread().getName() + ": " + value
        )
    );
~~~

With a synchronous source such as **Flux.range**, subscription is executed on a worker of **Schedulers.single()**. The source emits elements during that process, so the upstream **map** and the data-receiving callback in this example may also run on this thread if there is no other scheduler boundary.

**subscribeOn** does not create a new thread for each element. Schedulers usually manage and reuse workers/threads. Choosing a scheduler determines where scheduled work is executed, while thread count and reuse depend on the scheduler type.

### 3. Wrapping blocking calls properly

A common mistake is calling a blocking API before creating the Mono:

~~~java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

// The repository call happens immediately when this expression is evaluated.
Mono<Customer> wrong =
    Mono.just(legacyRepository.findCustomer(customerId))
        .subscribeOn(Schedulers.boundedElastic());
~~~

**subscribeOn** cannot shift a call that already occurred at assembly time onto another scheduler. In this example, **findCustomer** runs before **Mono.just** is created. If the call takes a long time, the thread evaluating the expression is still blocked.

Defer the call using **Mono.fromCallable** and then schedule the subscription:

~~~java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<Customer> customer =
    Mono.fromCallable(() ->
        legacyRepository.findCustomer(customerId)
    )
    .subscribeOn(Schedulers.boundedElastic());
~~~

**fromCallable** invokes the function only upon subscription and turns thrown exceptions into an **onError** signal. **subscribeOn** moves the subscription to the callable onto a scheduler suited for blocking work. If the callable returns null, the Mono completes empty instead of emitting a null element.

For an API returning a synchronous list, you can defer both the API call and Flux creation:

~~~java
import reactor.core.publisher.Flux;
import reactor.core.scheduler.Schedulers;

Flux<Customer> customers =
    Flux.defer(() ->
        Flux.fromIterable(legacyRepository.loadCustomers())
    )
    .subscribeOn(Schedulers.boundedElastic());
~~~

The factory inside **defer** runs upon subscription. Because subscription is scheduled via **boundedElastic**, the **loadCustomers** call and synchronous emission from the Iterable can run on that worker. Each cold subscription invokes the factory again and can read fresh data.

### 4. Why is boundedElastic suited for blocking?

Reactor provides shared schedulers for common workload types:

| Scheduler | Purpose | Typical usage |
| --- | --- | --- |
| **Schedulers.parallel()** | Short, non-blocking computational work | CPU-bound transformations, pure data processing |
| **Schedulers.boundedElastic()** | Blocking or long-waiting work | Synchronous JDBC, blocking HTTP APIs, synchronous file reads |
| **Schedulers.single()** | Sequential work on one shared thread | Tasks requiring serialization within an appropriate scope |
| **Schedulers.immediate()** | Immediate execution on the current thread | Special cases requiring no scheduling shift |

**boundedElastic** bounds thread resources and supports blocking tasks with wait times. It is usually the right choice when integrating legacy libraries without reactive APIs. **parallel** should not be used for blocking calls because its workers are designed for non-blocking computation.

If an entire library already supports non-blocking I/O and returns a Publisher, there is no need to wrap it in **fromCallable** just to use **subscribeOn**. Keep the reactive API as-is and schedule only when there is a specific reason.

### 5. subscribeOn and publishOn solve two different things

To understand their areas of effect clearly, compare the two operators:

| Operator | Schedules | Primary scope of effect |
| --- | --- | --- |
| **subscribeOn(scheduler)** | Subscription and request traveling upstream | Where the source is subscribed; with synchronous sources, where source emission and upstream steps execute |
| **publishOn(scheduler)** | Forwarding downstream signals via scheduler | Operators located downstream after the placement of publishOn |

Combined example:

~~~java
import reactor.core.publisher.Flux;
import reactor.core.scheduler.Schedulers;

Flux.range(1, 3)
    .map(this::readOrPrepareValue)
    .subscribeOn(Schedulers.boundedElastic())
    .publishOn(Schedulers.parallel())
    .map(this::calculateResult)
    .subscribe(this::storeResult);
~~~

With a synchronous source, **readOrPrepareValue** sits upstream of **publishOn** and executes on the thread started by **subscribeOn**. At **publishOn**, signals switch to **parallel**; **calculateResult** and the downstream callback continue on that scheduler unless another scheduling boundary is placed later.

If the goal is to switch per-element processing after a specific step, use **publishOn** at that boundary. If the goal is to subscribe to a blocking source on another scheduler, use **subscribeOn** with a lazily created source.

### 6. Placement of subscribeOn in a pipeline

**subscribeOn** affects upstream subscription regardless of where it is placed in the chain. However, to make it easy for readers to see which source is being scheduled, it is usually best to place it near the source:

~~~java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<Customer> customer =
    Mono.fromCallable(() -> legacyRepository.findCustomer(customerId))
        .subscribeOn(Schedulers.boundedElastic())
        .map(this::toCustomerView);
~~~

Placing it near the source clearly expresses that the blocking call runs on bounded elastic. Subsequent operators do not automatically move to another scheduler; they continue processing signals on the emitting thread until a boundary such as **publishOn** is reached.

If there are multiple **subscribeOn** calls in the same pipeline, they should not be used as a way to divide the pipeline into multiple data-processing zones. They schedule subscription and requests at upstream points, whereas switching threads for data-processing steps should be expressed with **publishOn**. In most cases, a single **subscribeOn** near the source is sufficient and clearest.

### 7. subscribeOn with hot sources

With a cold source, each subscription typically initiates creating or reading data. **subscribeOn** can schedule where that startup operation executes.

With a hot source, the producer may already be running independently of subscribers. When a subscriber subscribes, **subscribeOn** only schedules the call registering with the source or listener; it does not automatically move the thread the producer uses to emit subsequent events.

For example, an external event bus invoking callbacks on its own thread:

~~~java
import reactor.core.publisher.Flux;
import reactor.core.scheduler.Schedulers;

Flux<ExternalEvent> events =
    externalEventBus.events()
        .subscribeOn(Schedulers.boundedElastic())
        .publishOn(Schedulers.parallel())
        .map(this::normalize);
~~~

Here, listener registration can happen on bounded elastic. When the event bus emits callbacks on its own thread, **publishOn** shifts subsequent processing to parallel. If **publishOn** is omitted, event-handling operators may run on the thread the event bus uses to invoke callbacks.

Read the source API documentation to know which thread it emits signals on and whether it supports cancellation. **subscribeOn** cannot control an external producer if the producer manages its own lifecycle and emission thread.

### 8. Each subscriber can trigger a separate subscription

With a cold source created via a factory, each subscription performs its own subscription process. Therefore, each subscription can execute on the chosen scheduler:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

AtomicInteger loads = new AtomicInteger();

Mono<Integer> value =
    Mono.fromCallable(() -> loads.incrementAndGet())
        .subscribeOn(Schedulers.boundedElastic());

value.subscribe(System.out::println);
value.subscribe(System.out::println);
~~~

Two subscribers create two subscriptions and the callable is invoked twice. The scheduler may reuse workers/threads; that does not turn two subscriptions into a single shared execution. If you need to share one result across multiple subscribers, you must choose an appropriate sharing or caching mechanism, rather than relying on using the same scheduler.

### 9. Demand and cancellation still flow through the subscription

**subscribeOn** schedules subscription and demand requests traveling upstream on the scheduler. It does not change backpressure rules: the Publisher is still only allowed to emit the number of elements requested. When downstream cancels the subscription, the cancellation request still propagates back up the operator chain to the source.

If the source is a blocking API that does not support mid-flight interruption, cancelling the subscription does not necessarily stop an already-running call immediately. Cancellation can prevent further signal emission or subsequent requests, but a blocking JDBC or legacy library call may only finish when that API returns or natively supports cancellation.

When integrating blocking sources, configure timeouts at the API or connection level if the library supports them. Do not rely on Reactor cancellation as a mechanism guaranteed to interrupt every OS-level blocking call.

### 10. Handling errors from a subscribeOn source

Errors arising inside a lazy source still travel along the reactive signal channel. Example:

~~~java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<Customer> customer =
    Mono.fromCallable(() -> legacyRepository.findCustomer(customerId))
        .subscribeOn(Schedulers.boundedElastic())
        .onErrorResume(DataAccessException.class, error ->
            Mono.empty()
        );
~~~

If the repository throws **DataAccessException**, **fromCallable** turns the exception into **onError**. The **onErrorResume** operator handles that error downstream and replaces it with an empty Mono. Switching schedulers does not alter the error type or recovery policy; it only determines where the source call is executed.

If an error occurs immediately when invoking a method before the Publisher is constructed, **subscribeOn** cannot turn that exception into a signal. Therefore, place potentially failing calls inside **fromCallable** or a **defer** factory.

### 11. Testing the scheduler of source subscription

You can verify the thread executing the factory by recording the thread name when the source is created:

~~~java
import java.util.concurrent.atomic.AtomicReference;

import reactor.core.publisher.Mono;
import reactor.core.scheduler.Scheduler;
import reactor.core.scheduler.Schedulers;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertTrue;

Scheduler scheduler = Schedulers.newSingle("source-subscription-test");
AtomicReference<String> sourceThread = new AtomicReference<>();

Mono<Integer> source =
    Mono.defer(() -> {
        sourceThread.set(Thread.currentThread().getName());
        return Mono.just(42);
    })
    .subscribeOn(scheduler);

try {
    StepVerifier.create(source)
        .expectNext(42)
        .verifyComplete();

    assertTrue(sourceThread.get().startsWith("source-subscription-test"));
} finally {
    scheduler.dispose();
}
~~~

The factory in **defer** runs when the subscription reaches the source. The test verifies that the thread name has the prefix of the created scheduler. Custom schedulers must be disposed after the test so background threads are not retained.

In application tests, prefer verifying required behavior rather than depending too heavily on internal thread names. If you only need to prove a call is deferred, you can use a counter; if you need to prove a specific scheduler is used, inject the scheduler or use a clearly named scheduler as shown.

### 12. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling blocking API before **Mono.just** | API runs immediately on the thread evaluating the expression | Use **fromCallable** or **defer** |
| Thinking **subscribeOn** switches all downstream segments | Subsequent steps may still run on the emitting thread | Use **publishOn** at boundaries needing a switch |
| Using **parallel** for JDBC or blocking APIs | Workers meant for computation get blocked | Use **boundedElastic** or non-blocking APIs |
| Thinking **subscribeOn** creates a new thread per element | Misunderstanding scheduler lifecycle | Schedulers manage and reuse workers |
| Using **subscribeOn** to control a hot producer's thread | Producer may still emit on its own thread | Schedule downstream callbacks using **publishOn** |
| Creating a custom scheduler without disposing it | Background threads and resources may be leaked | Manage scheduler lifecycle explicitly |
| Using multiple **subscribeOn** calls to partition a pipeline | Hard to read and does not clearly express data-processing boundaries | Place one **subscribeOn** near the source and use **publishOn** when needed |

### 13. Process for choosing subscribeOn

When deciding whether **subscribeOn** is needed, ask yourself:

1. Does the source perform synchronous or blocking work when subscribed to?
2. Is the source call deferred or already happening at assembly time?
3. Which scheduler fits the workload characteristics: blocking, CPU-bound, or sequential?
4. Do downstream steps need to switch to another scheduler? If so, where should **publishOn** be placed?
5. Is the source cold or hot; does subscribeOn control source creation or only listener registration?
6. Can cancellation stop the source call or only prevent subsequent signals?
7. Where is any custom scheduler managed and disposed?

In the REACTIVE_PROGRAMMING module, **subscribeOn** is the tool for scheduling source subscription and upstream requests. Combining it with lazy sources like **fromCallable** or **defer** moves blocking APIs off the event loop. Use **publishOn** for downstream processing boundaries that need a scheduler switch. Properly distinguishing these two operators keeps **Mono**/**Flux** pipelines predictable, avoids blocking critical threads, and manages execution resources deliberately.
