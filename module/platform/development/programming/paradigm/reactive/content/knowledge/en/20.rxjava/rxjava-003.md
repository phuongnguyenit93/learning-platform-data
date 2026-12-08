# Disposable and Subscription in Cancellation Management

In a reactive application, subscribing to receive data also means starting work that has its own lifecycle. That work may be listening to events, calling an API, running a timer, reading data from a socket, or processing a long-lived stream. When a screen closes, a request is no longer needed, or a service stops, the application must unsubscribe to stop receiving data and release resources.

RxJava provides `Disposable` to manage unsubscribing across source types such as `Observable`, `Single`, `Maybe`, and `Completable`. For `Flowable`, RxJava follows Reactive Streams and uses `Subscription`, where `request(n)` controls demand and `cancel()` stops data reception. The two mechanisms are closely related but have distinct APIs and purposes.

This lesson belongs to the **RxJava** chapter of the `REACTIVE_PROGRAMMING` module, where learners practice asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure, along with `Mono`, `Flux`, operators, schedulers, error handling, and pipeline testing in the Java ecosystem. The content focuses on holding subscription handles, grouping disposables by owner, replacing running tasks, and ensuring cancellation is tested clearly.

## 1. A Subscription Has a Lifecycle From Registration to Termination

A reactive source typically does not execute until there is a subscriber. When `subscribe` is called, the source starts sending signals according to that publisher type's contract. A subscription can end in three common ways:

- The source completes normally with `onComplete`.
- The source emits an error with `onError`.
- The consumer actively cancels because it no longer needs data.

The first two cases are terminal signals from the source. The third is a control action from the consumer side. Unsubscribing does not mean the source completed normally.

In RxJava, lambda-based `subscribe` overloads usually return a `Disposable`. The application must keep this object if it wants to actively cancel the work later.

```java
Disposable timer = Observable.interval(1, TimeUnit.SECONDS)
    .subscribe(value -> System.out.println("Tick: " + value));

// When ticks are no longer needed:
timer.dispose();
```

`dispose()` requests stopping the subscription and propagates cancellation upstream. `isDisposed()` reports whether the handle is already in the disposed state:

```java
if (!timer.isDisposed()) {
    timer.dispose();
}
```

Usually there is no need to check before calling `dispose()`, because disposal is designed to be safe to call multiple times. Checking `isDisposed()` is useful when observing state or avoiding additional work at the application layer; it does not replace ownership management.

## 2. `Disposable` and `Subscription` Solve Two Different Problems

`Disposable` is the cancellation handle in the RxJava API. `Subscription` is the Reactive Streams contract, encompassing both demand and cancel.

| Characteristic | `Disposable` | `Subscription` |
|---|---|---|
| Primary API | `dispose()`, `isDisposed()` | `request(long n)`, `cancel()` |
| Purpose | Unsubscribe and stop receiving signals. | Control demand and unsubscribe. |
| Commonly seen on | `Observable`, `Single`, `Maybe`, `Completable`; also lambda-based subscribe overloads of `Flowable`. | `Flowable` when working directly with Reactive Streams `Subscriber`. |
| Backpressure | No request API on the handle itself. | `request(n)` tells how many more elements the subscriber can receive. |
| Cancellation | `dispose()` | `cancel()` |

`Observable` does not support backpressure. `Flowable` supports backpressure and implements `org.reactivestreams.Publisher`. When subscribing with an explicit `Subscriber`, the `Subscription` is delivered via `onSubscribe`:

```java
Flowable.range(1, 5).subscribe(new Subscriber<Integer>() {
    private Subscription subscription;

    @Override
    public void onSubscribe(Subscription subscription) {
        this.subscription = subscription;
        subscription.request(1);
    }

    @Override
    public void onNext(Integer value) {
        System.out.println("Received: " + value);
        if (value == 3) {
            subscription.cancel();
        } else {
            subscription.request(1);
        }
    }

    @Override
    public void onError(Throwable error) {
        error.printStackTrace();
    }

    @Override
    public void onComplete() {
        System.out.println("Completed");
    }
});
```

The Subscriber requests one element at a time. After receiving the third element, it calls `cancel()` so no more data is requested. This is how demand and lifecycle of a `Flowable` are controlled directly.

If you use a lambda overload of `Flowable`, RxJava creates an internal subscriber and returns a `Disposable` for the consumer to unsubscribe:

```java
Disposable handle = Flowable.range(1, 100)
    .subscribe(value -> process(value));

handle.dispose();
```

In this case, `Disposable` is a convenient handle provided by RxJava; it does not strip `Flowable` of its backpressure contract. When precise control over `request(n)` is needed, implement `Subscriber` and use `Subscription`.

## 3. Hold the `Disposable` Instead of Abandoning the Subscription

A `subscribe()` call that discards the handle makes it hard for the component to cancel work when its lifecycle ends.

Avoid:

```java
void startWatching(String accountId) {
    accountRepository.observeBalance(accountId)
        .subscribe(this::renderBalance);
}
```

If `observeBalance` emits indefinitely, the subscription can continue holding the callback and a reference to the component after the component is no longer visible. This can cause memory leaks, updates to a closed UI, or continued consumption of network resources.

Store the handle instead:

```java
private Disposable balanceSubscription;

void startWatching(String accountId) {
    balanceSubscription = accountRepository
        .observeBalance(accountId)
        .subscribe(this::renderBalance, this::showError);
}

void stopWatching() {
    if (balanceSubscription != null) {
        balanceSubscription.dispose();
        balanceSubscription = null;
    }
}
```

This example has one subscription. If a component creates many subscriptions, storing each handle individually easily leads to forgetting to cancel a branch. `CompositeDisposable` helps manage a group of tasks sharing ownership.

## 4. Grouping Multiple Subscriptions With `CompositeDisposable`

`CompositeDisposable` is a container that owns multiple `Disposable`s. When `dispose()` is called on the container, all disposables added to it are canceled.

```java
private final CompositeDisposable disposables =
    new CompositeDisposable();

void start() {
    disposables.add(
        accountRepository.observeBalance()
            .subscribe(this::renderBalance, this::showError)
    );

    disposables.add(
        notificationRepository.observeNotifications()
            .subscribe(this::showNotification, this::showError)
    );

    disposables.add(
        Observable.interval(30, TimeUnit.SECONDS)
            .subscribe(ignored -> refreshStatus())
    );
}

void stop() {
    disposables.dispose();
}
```

When `stop()` is called, all three subscriptions are canceled. This approach fits components or services that have multiple data sources sharing the same termination point.

### Distinguishing `clear()` and `dispose()`

The two methods have different meanings:

- `clear()` disposes all current disposables and empties the container. The container can still accept new disposables afterward.
- `dispose()` disposes all current disposables and marks the container as terminated. Any disposables added afterward are disposed immediately.

Example of a component that can start and stop multiple times:

```java
private final CompositeDisposable screenTasks =
    new CompositeDisposable();

void onStart() {
    screenTasks.add(loadDashboard().subscribe(this::render));
}

void onStop() {
    screenTasks.clear();
}

void onDestroy() {
    screenTasks.dispose();
}
```

`clear()` fits a scope that can be restarted. `dispose()` fits when the owner has permanently ended, such as a destroyed component or service shutdown.

### `remove()` and `delete()`

When a task finishes earlier than its owner, you can remove it from the container:

- `remove(disposable)` removes and disposes that disposable.
- `delete(disposable)` removes it from the container without disposing it.

Choose the right method based on ownership. If the container remains responsible for canceling the task, use `remove`. If ownership has been transferred elsewhere and the task must continue, `delete` avoids unintended cancellation.

`CompositeDisposable` supports concurrent operations on the container. However, that does not make mutable state accessed by callbacks thread-safe; shared data still needs appropriate synchronization or an immutable design.

## 5. Replacing a Running Task With `SerialDisposable`

Some components only want to keep one active task at a time. When a new task arrives, the old one must be canceled. A classic example is keyword search: each time the user types, the previous query is no longer needed.

`SerialDisposable` manages one disposable at a time. Calling `set(next)` replaces the current disposable and disposes the old one.

```java
private final SerialDisposable activeSearch =
    new SerialDisposable();

void search(String query) {
    Disposable next = searchService.search(query)
        .subscribe(
            this::renderResults,
            this::showSearchError
        );

    activeSearch.set(next);
}

void closeSearch() {
    activeSearch.dispose();
}
```

When `search()` is called again, the previous subscription is disposed. When `closeSearch()` is called, the current subscription is also canceled. If `SerialDisposable` has already been disposed, a disposable passed in afterward will also be disposed immediately.

### `set()` differs from `replace()`

`SerialDisposable` provides two ways to swap:

- `set(next)` replaces the current disposable and disposes the old one.
- `replace(next)` replaces the current disposable without disposing the old one.

In most situations where a request or timer is replaced, `set()` is the desired choice because the previous task is no longer used. `replace()` is only appropriate when the application has transferred ownership of the old disposable elsewhere and takes responsibility for managing it.

If you need to swap multiple disposables sequentially in a chain, `SequentialDisposable` provides a similar mechanism for sequential task updates. Choose a container matching the actual lifecycle rather than writing mutable fields and manual disposal across multiple branches.

### Use `switchMap` when replacement is part of the data stream

If new requests arrive from a publisher, `switchMap` usually expresses the intent better than manually managing `SerialDisposable`:

```java
Observable<SearchResult> results = searchQueries
    .debounce(250, TimeUnit.MILLISECONDS)
    .distinctUntilChanged()
    .switchMap(query -> searchService.search(query));
```

When a new query arrives, `switchMap` disposes the previous inner publisher's subscription and switches to the new inner publisher. Replacement is managed inside the pipeline, keeping errors and query lifecycles within the same reactive chain.

## 6. Canceling Subscriptions and Releasing Upstream Resources

Disposing does more than stop the consumer from receiving data. It also asks upstream to stop work and release resources if the source supports cancellation.

You can observe when an `Observable` is disposed with `doOnDispose`, and observe every kind of termination with `doFinally`:

```java
Observable<Event> events = eventSource
    .doOnDispose(() -> log.info("Observer disposed"))
    .doFinally(() -> log.info("Subscription finished"));
```

`doOnDispose` runs only when the subscription is disposed. `doFinally` runs after complete, error, or dispose. Use `doFinally` when metrics or synchronous cleanup must always execute after every kind of termination.

Example integrating an external listener:

```java
Observable<Event> observeEvents() {
    return Observable.create(emitter -> {
        Listener listener = event -> {
            if (!emitter.isDisposed()) {
                emitter.onNext(event);
            }
        };

        eventBus.register(listener);
        emitter.setCancellable(() -> eventBus.unregister(listener));
    });
}
```

When downstream disposes, the cancellable is invoked to unregister the listener. Without unregistering the listener, the event bus could continue holding the callback and related component. Checking `emitter.isDisposed()` helps avoid sending more data once canceled, but listener cleanup is what actually releases the resource.

For sources with asynchronous cleanup, connect cleanup to the source API or a resource-managing publisher. `doFinally` takes a synchronous callback; it does not wait for an asynchronous cleanup publisher returned from the callback.

## 7. Cancellation Is Cooperative, Not a Rollback

When `dispose()` is called, the consumer signals it needs no further events. Upstream can stop immediately if the source supports cancellation. However, a callback that has already started running or an I/O operation that does not support interruption may continue.

Key points to understand:

- Dispose does not reverse side effects that have already occurred, such as a transaction already sent to a payment system.
- A callback executing at the time of dispose may have already started and cannot be retracted.
- A blocking API may continue running if the library does not support cancel/interrupt.
- Dispose does not emit `onComplete` to signal normal completion.
- If work requires a business rollback, a separate rollback or compensation API must be called.

For example, canceling an HTTP request may close the connection or stop reading the response depending on the client. That does not guarantee the server has not processed the request. For write operations, an idempotency key or reconciliation mechanism is needed if the client does not know how far the server got.

## 8. Distinguishing `dispose`, `take`, `takeUntil`, and `timeout`

You do not always need to keep a handle and call dispose manually. Several operators express termination conditions right inside the pipeline.

| Mechanism | Condition | Downstream signal |
|---|---|---|
| `dispose()` | Owner actively cancels the handle. | Stops receiving; emits no terminal signal just to confirm cancellation. |
| `take(n)` | Received n elements. | Completes normally after the n-th element and cancels upstream. |
| `takeUntil(other)` | Condition publisher emits a signal. | Completes when the condition triggers and cancels upstream. |
| `timeout(duration)` | No signal within the deadline. | Emits a timeout error and cancels upstream. |
| `switchMap` | Outer source emits a new value. | Disposes the old inner publisher and switches to the new inner publisher. |

Example limiting the number of elements:

```java
Observable<Event> firstTen = eventSource.take(10);
```

After ten elements, downstream completes and the upstream subscription is disposed. There is no need to hold a handle just to cancel after the tenth element.

Example terminating on a lifecycle signal:

```java
Observable<Event> screenEvents = eventSource
    .takeUntil(screenDestroyed);
```

When `screenDestroyed` emits a signal, the subscription to `eventSource` is canceled and the downstream flow completes. This is useful when lifecycles are modeled as a publisher.

Timeout example:

```java
Single<Profile> profile = profileService.load(userId)
    .timeout(3, TimeUnit.SECONDS);
```

If the source emits no signal within three seconds, downstream receives a timeout error. Timeout does not guarantee the server-side operation was rolled back; it only terminates the client-side subscription and asks upstream to stop.

## 9. Cancellation in `Flowable` Pipelines and Backpressure

With `Flowable`, `Subscription` manages both demand and cancellation. If the subscriber no longer needs data, call `cancel()` to stop receiving. If using a lambda `subscribe`, the `Disposable` returned by RxJava is a convenient handle to cancel the internal subscriber.

```java
Disposable subscription = Flowable.range(1, 1_000_000)
    .onBackpressureBuffer(128)
    .observeOn(Schedulers.computation())
    .subscribe(this::process, this::handleError);

// When the component ends:
subscription.dispose();
```

Backpressure controls how many elements are requested; cancellation stops receiving data when the consumer no longer needs the subscription. The two mechanisms cooperate but do not replace each other. A subscriber with zero demand can still keep a subscription active; it has not canceled just because it has not requested more yet.

When canceled, `Flowable` propagates cancellation upstream. Operators can release queues and cancel inner publishers. For a custom source, implement `Subscription.cancel()` to stop emitting and close the corresponding resources.

Do not hold an unbounded queue hoping dispose will solve every overload condition. Design backpressure, buffer limits, and subscription lifecycles together.

## 10. Managing Scope by Component or Service

A practical rule is that the disposable container should share the lifecycle of the component owning the subscriptions.

| Owner | Where to store handle | When to cancel |
|---|---|---|
| A single request | Local variable or request scope | When the response is canceled or the request finishes. |
| A screen/component | Component's `CompositeDisposable` | `clear()` on pause; `dispose()` on permanent destruction. |
| A replaceable task | `SerialDisposable` | `set()` when a new task arrives; `dispose()` when the owner ends. |
| A long-lived service | Service's `CompositeDisposable` | `dispose()` during lifecycle shutdown. |
| A demand-controlling `Flowable` subscriber | `Subscription` | `cancel()` when data is no longer needed. |

Do not use one global `CompositeDisposable` for components with different lifecycles. If one screen calls `clear()` on a shared container, it can cancel another screen's subscriptions. Each owner should manage only the work it is responsible for terminating.

### Do not use `isDisposed()` as a data synchronization mechanism

`isDisposed()` is handle status information, not a synchronization lock. One thread might check `false`, and then another thread disposes before the first thread executes its next action. If callbacks access shared mutable state, use proper thread-safe mechanisms such as atomics, small-scoped locks, or serialization on a scheduler.

## 11. Testing Cancellation With `TestObserver` and `TestSubscriber`

RxJava provides `TestObserver` and `TestSubscriber` to test signals, demand, and cancellation without relying on wall-clock time.

### Testing `Disposable` of an `Observable`

```java
TestScheduler scheduler = new TestScheduler();

TestObserver<Long> observer = Observable.interval(
        1, TimeUnit.SECONDS, scheduler
    )
    .test();

scheduler.advanceTimeBy(2, TimeUnit.SECONDS);
observer.assertValues(0L, 1L);

observer.dispose();
scheduler.advanceTimeBy(5, TimeUnit.SECONDS);

observer.assertValues(0L, 1L);
assertTrue(observer.isDisposed());
```

`TestScheduler` controls virtual time. After the observer disposes, advancing time by another five seconds produces no further elements for the observer. The test needs no `Thread.sleep` and runs fast and reliably.

### Testing `Subscription` and demand of `Flowable`

```java
TestSubscriber<Integer> subscriber = Flowable.range(1, 5)
    .test(0);

subscriber.assertNoValues();
subscriber.request(2);
subscriber.assertValues(1, 2);

subscriber.cancel();
subscriber.request(3);
subscriber.assertValues(1, 2);
subscriber.assertNotComplete();
```

The subscriber starts with zero demand and receives no elements. After requesting two, it receives exactly two elements. Once canceled, further requests do not cause the source to emit more data. `TestSubscriber` helps verify both backpressure and cancellation.

### Testing cleanup on dispose

```java
AtomicBoolean cleaned = new AtomicBoolean();

TestObserver<Long> observer = Observable.interval(
        1, TimeUnit.SECONDS, scheduler
    )
    .doOnDispose(() -> cleaned.set(true))
    .test();

observer.dispose();

assertTrue(cleaned.get());
```

The test verifies that the cleanup callback is invoked when the observer disposes. For asynchronous cleanup or out-of-process resources, also verify the final resource state rather than only verifying that the callback was called.

## 12. Practical Scenario: Managing Multiple Requests in an Account Screen

An account screen tracks balance, notifications, and sync status. When the screen appears, three sources are subscribed to. When the screen pauses, all subscriptions must stop to avoid updating a hidden UI and consuming unnecessary resources.

```java
final class AccountScreen {
    private final CompositeDisposable screenTasks =
        new CompositeDisposable();

    void onStart() {
        screenTasks.add(
            accountRepository.observeBalance()
                .subscribe(this::renderBalance, this::showError)
        );

        screenTasks.add(
            notificationRepository.observeUnreadCount()
                .subscribe(this::renderUnreadCount, this::showError)
        );

        screenTasks.add(
            syncService.observeSyncState()
                .subscribe(this::renderSyncState, this::showError)
        );
    }

    void onStop() {
        screenTasks.clear();
    }

    void onDestroy() {
        screenTasks.dispose();
    }

    private void renderBalance(BigDecimal balance) { /* UI update */ }
    private void renderUnreadCount(Integer count) { /* UI update */ }
    private void renderSyncState(SyncState state) { /* UI update */ }
    private void showError(Throwable error) { /* error handling */ }
}
```

`clear()` lets the component subscribe again on the next `onStart()`. When the component is destroyed permanently, `dispose()` marks the container as terminated. If `onStart()` is called after the container has been disposed, newly added disposables are disposed immediately; therefore, component lifecycle methods must be invoked in the proper order.

If a search request inside the screen needs to be replaced whenever the user types, use `SerialDisposable` or `switchMap` for that request alone. There is no need to cancel every subscription on the screen each time the query changes.

## 13. Common Cancellation-Management Mistakes

### Not keeping the handle

Subscribing without saving the `Disposable` leaves the component unable to cancel the subscription when it finishes. Keep the handle or add it immediately to an owning container.

### Using `dispose()` instead of `clear()` in a restartable scope

After `dispose()`, the container is terminated and accepts no more work. For components that can start and stop multiple times, use `clear()` on pause and only `dispose()` when the owner is permanently destroyed.

### Using `delete()` when the container should still be responsible for cancellation

`delete()` only removes the disposable from the container without canceling it. Unless ownership is transferred elsewhere, the subscription can keep running without a managed handle.

### Assuming dispose stops a running callback immediately

Cancellation is cooperative. Callbacks that have already started or blocking APIs without cancellation support can continue. Check the source's cancellation capability and configure timeouts at the client/driver.

### Sharing one container across multiple owners

One component calling `clear()` can accidentally cancel another component's work. A container must have a clear ownership scope.

### Confusing cancel with complete

Dispose is not `onComplete`. When cleanup is needed for complete, error, and cancel alike, use an appropriate lifecycle operator such as `doFinally`, or the source's resource management mechanism.

## 14. Subscription Lifecycle Design Checklist

- Save the `Disposable` from lambda-based `subscribe` overloads if active cancellation is needed.
- Use `Subscription` directly when needing to control `request(n)` and `cancel()` on a `Flowable`.
- Do not confuse `Observable` with `Flowable`: `Observable` has no backpressure.
- Group tasks sharing an owner using `CompositeDisposable`.
- Use `clear()` for reusable scopes; use `dispose()` when the owner permanently ends.
- Use `SerialDisposable.set()` when a new task replaces an old one.
- Use `switchMap` if inner publisher replacement can be expressed directly inside the pipeline.
- Unregister listeners, timers, and external resources during cleanup when upstream is disposed.
- Understand that cancellation does not roll back side effects that already occurred and does not guarantee blocking APIs stop immediately.
- Combine backpressure, concurrency, and buffering with the cancellation lifecycle.
- Test `Disposable`, `Subscription`, demand, and cleanup using `TestObserver`, `TestSubscriber`, and `TestScheduler`.
- Ensure every subscription has a clear owner and is terminated at the proper lifecycle point.

`Disposable` helps applications manage subscription lifecycles in RxJava APIs; `Subscription` adds demand and cancel control for `Flowable` per Reactive Streams. By holding handles properly, grouping work by owner, and tying cleanup to cancellation, pipelines can stop at the right time, avoid retaining unneeded listeners or resources, and maintain controllable backpressure behavior.
