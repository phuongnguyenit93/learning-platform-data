# Undeliverable Errors and the RxJavaPlugins Mechanism

In RxJava, a normal error is propagated downstream to a Subscriber via the `onError` signal. However, there are times when the Subscriber has already canceled the subscription, the stream has already completed, or another error has already terminated the stream. At that point, there is no longer a valid recipient to accept a new error.

Such errors are called **undeliverable errors**. RxJava routes them to the global error-handling mechanism `RxJavaPlugins.onError`. This mechanism lets applications record late errors, contract violations, or errors lacking an error consumer, instead of letting them vanish silently.

Distinguish clearly between two places where errors are handled:

- Operators such as `onErrorResumeNext` handle errors belonging to a stream and can substitute or recover a result for downstream.
- `RxJavaPlugins.setErrorHandler` handles errors that cannot be delivered downstream or errors routed to the global hook.

The global handler does not replace business error handling inside individual pipelines. It is the final observation and classification line for errors that no longer have a valid delivery path.

## 1. Signal Lifecycle and When an Error Becomes Undeliverable

According to Reactive Streams, a subscription can emit multiple `onNext` signals, then terminate with exactly one terminal signal: `onComplete` or `onError`. After a terminal signal, the subscription must not emit additional data or terminal signals.

RxJava applies the same rule to Observable, Flowable, and other Publisher types. Once downstream has disposed or the stream has ended, a new error cannot be sent via that subscription's `onError`.

Example of a valid lifecycle:

~~~text
onSubscribe
    |
    v
onNext(value 1)
    |
    v
onNext(value 2)
    |
    v
onComplete
~~~

Example of a late signal:

~~~text
onSubscribe
    |
    v
onNext(value)
    |
    v
dispose
    |
    v
onError(late failure)  ---> RxJavaPlugins.onError
~~~

In the second situation, downstream has already unsubscribed. A failure arriving afterward cannot be sent down an already-disposed subscription. RxJava routes that error to the global error handler.

An undeliverable error is not necessarily a bug in business algorithms. It can arise from an asynchronous callback completing late after the user leaves a screen, a canceled network request, or a source emitting an error after downstream has already received a terminal result.

## 2. Common Causes

Several situations can produce an undeliverable error:

| Situation | Why it cannot be delivered |
|---|---|
| A callback calls `onError` after downstream disposes | The subscription is no longer receiving signals. |
| A source emits an error after `onComplete` | The stream has already terminated normally. |
| A second error occurs after the first `onError` | A terminal signal has already been sent. |
| Another `flatMap` branch emits an error after one branch already terminated the whole stream | Downstream may have received the first error and remaining branches were canceled. |
| `subscribe` has no error consumer and the source emits an error | There is no business callback to receive the error. |
| An asynchronous callback reports a failure after the request or task was canceled | The failure result no longer has its original recipient. |

For example, a UI subscribes to a long-lived data source. The user closes the screen and the subscription is disposed. Afterward, a callback from an external library returns a network error. That error cannot be delivered to the closed screen.

Another example is multiple inner Publishers running concurrently. If one branch fails and the default policy terminates the entire pipeline immediately, the remaining branches are canceled. Another branch might be completing with an error right at cancellation time, leaving the second error with no downstream recipient.

Do not treat every error appearing near dispose time as safe to ignore. A late error can still indicate a configuration error, protocol violation, or system issue that requires investigation.

## 3. Distinguishing Delivered Errors From Undeliverable Errors

A delivered error occurs while the subscription can still receive a terminal signal. Downstream can handle it with an error consumer or recovery operator:

~~~java
Observable<Order> orders = orderRepository.findOrders()
    .onErrorResumeNext(error -> {
        log.warn("Failed to load orders", error);
        return Observable.empty();
    });
~~~

In the example, the source error is turned into an empty stream. Downstream still receives a normal completion after the error-handling operator.

An undeliverable error occurs when the `onError` delivery path is no longer valid. For example, downstream disposed before the error callback was invoked:

~~~java
Observable<Order> orders = orderRepository.findOrders();

Disposable disposable = orders.subscribe(
    order -> render(order),
    error -> showError(error)
);

disposable.dispose();
// An error callback arriving after this point cannot be delivered
// to the Subscriber that just disposed.
~~~

If a source adapter calls `RxJavaPlugins.onError` itself for a late error, the global handler receives that error. With emitters provided by RxJava, calling `onError` after dispose can also route the error to the plugin.

The deciding factor is not which layer threw the error, but whether the subscription still has a valid recipient.

## 4. RxJavaPlugins.onError and setErrorHandler

`RxJavaPlugins` is RxJava's global extension point. Applications can register an error handler with `setErrorHandler`:

~~~java
import io.reactivex.rxjava3.plugins.RxJavaPlugins;

RxJavaPlugins.setErrorHandler(error -> {
    log.error("RxJava received undeliverable error", error);
});
~~~

Once the handler is installed, errors routed to `RxJavaPlugins.onError` are forwarded to this consumer.

Without a custom handler, RxJava uses default behavior that prints the error and forwards it to the current thread's uncaught exception handler. Thus, an undeliverable error can still appear in stderr or runtime logs even when no Subscriber received it.

`setErrorHandler` is JVM-global in scope. Install it once during application startup, where RxJava configuration is managed centrally. Do not call it inside individual repositories, services, or requests, because components can overwrite each other's handlers.

Example configuration at startup:

~~~java
import io.reactivex.rxjava3.exceptions.Exceptions;
import io.reactivex.rxjava3.exceptions.UndeliverableException;
import io.reactivex.rxjava3.plugins.RxJavaPlugins;

public final class RxJavaErrorConfiguration {
    private RxJavaErrorConfiguration() {}

    public static void install() {
        RxJavaPlugins.setErrorHandler(error -> {
            Throwable cause = error;

            if (error instanceof UndeliverableException
                    && error.getCause() != null) {
                cause = error.getCause();
            }

            Exceptions.throwIfFatal(cause);

            log.error("Undeliverable RxJava error", error);
        });
    }
}
~~~

RxJava may wrap undeliverable errors in `UndeliverableException` to indicate there is no longer an eligible Subscriber. Some errors representing contract violations or programming errors may be passed directly. Therefore, the handler should accept any `Throwable`, inspect the wrapper when classifying, and still preserve the original exception in logs.

`Exceptions.throwIfFatal` ensures fatal errors such as virtual machine errors are not treated like ordinary application errors. Do not catch and swallow every `Throwable` inside the handler.

## 5. Classifying Late Errors Instead of Ignoring Everything

Certain I/O errors can arise when a network operation is canceled. For instance, a socket is closed while downstream disposes. Depending on the driver and cancellation timing, the callback may report an `IOException` or a networking library-specific exception.

Known errors can be classified:

~~~java
RxJavaPlugins.setErrorHandler(error -> {
    Throwable cause = error instanceof UndeliverableException
            && error.getCause() != null
        ? error.getCause()
        : error;

    Exceptions.throwIfFatal(cause);

    if (isExpectedCancellationFailure(cause)) {
        log.debug("Ignoring I/O error arriving after cancellation", cause);
        return;
    }

    log.error("Undeliverable RxJava error requiring investigation", error);
    errorReporter.capture(error);
});
~~~

`isExpectedCancellationFailure` must be an application-specific rule based on the exception type and evidence that the operation was canceled. Do not write a rule like `cause instanceof IOException` and ignore all I/O errors: the same exception type can also indicate connection drops, DNS failures, or service outages requiring alerts.

A safe classification policy should:

- Preserve the original exception and stack trace.
- Lower log level only for known, explainable late errors.
- Forward unexplained errors to observability systems or an error reporter.
- Never ignore fatal errors.
- Never perform blocking I/O or long-running work inside the error handler.
- Avoid letting the handler itself throw a new error.

If the handler throws an exception, RxJava must process the handler's failure through the plugin and uncaught-exception mechanisms. Therefore, keep the handler short, stable, and independent of any service that might itself be failing.

## 6. OnErrorNotImplementedException and Subscribing Without an Error Consumer

Another common cause is subscribing to an Observable without supplying an error callback:

~~~java
source.subscribe(value -> render(value));
~~~

If `source` emits an error, there is no business error consumer. RxJava raises `OnErrorNotImplementedException` and forwards the error to the global plugin mechanism.

Safer ways to write this:

~~~java
source.subscribe(
    value -> render(value),
    error -> showError(error)
);
~~~

Or keep the error inside the operator chain and return a Publisher for the caller to handle:

~~~java
Observable<Dashboard> dashboard = loadDashboard()
    .onErrorResumeNext(error -> {
        log.warn("Could not load dashboard", error);
        return Observable.just(Dashboard.unavailable());
    });
~~~

Do not rely on `RxJavaPlugins.setErrorHandler` to replace error consumers for business streams. The global handler does not know which request needs an error message displayed, whether to retry, or which HTTP error code to return. Those decisions must be handled in the pipeline or appropriate calling layer.

## 7. Using tryOnError When Adapters Can Receive Late Callbacks

When integrating callback APIs, the emitter may be disposed before the error callback fires. `ObservableEmitter` provides `tryOnError` to attempt sending the error and return whether delivery succeeded or failed.

~~~java
Observable<Data> data = Observable.create(emitter -> {
    CancellableCall call = legacyClient.fetch(
        result -> {
            if (!emitter.isDisposed()) {
                emitter.onNext(result);
                emitter.onComplete();
            }
        },
        error -> {
            if (!emitter.tryOnError(error)) {
                metrics.increment("rxjava.late_error");
                log.debug("Error arrived after emitter finished", error);
            }
        }
    );

    emitter.setCancellable(call::cancel);
});
~~~

`tryOnError` returns `false` when the error cannot be delivered because the emitter is already disposed or terminated. Unlike `onError`, this try-method lets the adapter decide how to handle failed delivery without automatically routing the error to the plugin.

This is useful when the adapter has its own policy, such as incrementing a metric or sending the error to an error reporter. If you want to centralize all late errors at the global handler, you can call `RxJavaPlugins.onError(error)` when `tryOnError` returns `false`:

~~~java
if (!emitter.tryOnError(error)) {
    RxJavaPlugins.onError(error);
}
~~~

Do not check `isDisposed()` and then call `onError` as an absolute guarantee:

~~~java
if (!emitter.isDisposed()) {
    emitter.onError(error);
}
~~~

A race can still happen between the two statements: downstream disposes right after the check. `tryOnError` is better suited when you need to know accurately whether error emission succeeded.

`FlowableEmitter` also has a corresponding API to attempt sending an error. When integrating callback sources, read the emitter's contract carefully and ensure resources are canceled when downstream disposes.

## 8. Errors From Concurrent Branches

Operators that merge multiple inner Publishers can encounter multiple errors close together in time. Under the default fail-fast policy, the first error can terminate downstream and cancel the remaining branches. If another branch reports an error while being canceled, that error can become undeliverable.

~~~java
Observable<Result> results = ids
    .flatMap(id -> remoteClient.load(id));
~~~

If business logic needs to collect errors from branches rather than terminating immediately on the first failure, RxJava offers error-delaying variants, such as `flatMap` with `delayErrors` or `flatMapDelayError` depending on source type and overload.

~~~java
Observable<Result> results = ids
    .flatMap(
        id -> remoteClient.load(id),
        true,
        8
    );
~~~

In the Observable example, the `true` parameter delays forwarding errors until the appropriate branches complete. Choose the overload matching the source type and RxJava version in use.

Delaying errors does not mean ignoring errors. It changes when errors are delivered downstream and can allow more work to continue running after the first error. Use it when business logic wants to gather results/errors from multiple branches while still designing cancellation and timeouts for hung branches.

## 9. Do Not Confuse RxJavaPlugins With Error-Recovery Operators

The two mechanisms have different purposes:

| Mechanism | Scope | Purpose |
|---|---|---|
| `onErrorReturn` / `onErrorResumeNext` | Single pipeline | Replaces an error with a fallback value or Publisher. |
| `retry` | Single pipeline | Re-subscribes to the source per retry policy. |
| `doOnError` | Single pipeline | Observes an error before it continues downstream. |
| `subscribe(onNext, onError)` | Single subscription | Delivers the terminal error to the recipient's callback. |
| `RxJavaPlugins.setErrorHandler` | Entire JVM | Observes and classifies undeliverable errors or errors routed to the plugin. |

For example, a service failure can recover via retry and fallback:

~~~java
Observable<Profile> profile = profileClient.load(userId)
    .retry(2)
    .onErrorResumeNext(error -> {
        log.warn("Could not load profile", error);
        return Observable.just(Profile.guest());
    });
~~~

If the pipeline recovers successfully, downstream receives the fallback value. The global handler does not get involved.

Conversely, if a callback reports an error after downstream disposes, `onErrorResumeNext` in the already-canceled pipeline no longer gets a chance to run. In that case the adapter must handle the late error or forward it to `RxJavaPlugins.onError`.

## 10. Testing Undeliverable Errors

`RxJavaPlugins` uses global static configuration, so tests must restore plugin state after running. Do not let one test's handler affect another test; avoid running tests that mutate global plugins in parallel without isolation.

Example testing an emitter emitting an error after downstream disposes:

~~~java
import io.reactivex.rxjava3.core.Observable;
import io.reactivex.rxjava3.core.ObservableEmitter;
import io.reactivex.rxjava3.exceptions.UndeliverableException;
import io.reactivex.rxjava3.plugins.RxJavaPlugins;
import io.reactivex.rxjava3.observers.TestObserver;
import java.io.IOException;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertInstanceOf;

@Test
void loiSauDisposeDuocChuyenDenPluginHandler() {
    List<Throwable> received = new CopyOnWriteArrayList<>();
    AtomicReference<ObservableEmitter<Integer>> emitterRef =
        new AtomicReference<>();

    RxJavaPlugins.setErrorHandler(received::add);
    try {
        TestObserver<Integer> observer = Observable.<Integer>create(
            emitterRef::set
        ).test();

        observer.dispose();

        emitterRef.get().onError(new IOException("late callback"));

        assertEquals(1, received.size());
        assertInstanceOf(UndeliverableException.class, received.get(0));
        assertInstanceOf(IOException.class, received.get(0).getCause());
    } finally {
        RxJavaPlugins.reset();
    }
}
~~~

The test verifies that downstream has disposed, so the error from the emitter cannot be delivered via the subscription. RxJava routes the error to the global handler; the original I/O error can still be read from the `UndeliverableException`'s cause.

You can test `tryOnError` separately:

~~~java
import io.reactivex.rxjava3.core.Observable;
import io.reactivex.rxjava3.core.ObservableEmitter;
import io.reactivex.rxjava3.observers.TestObserver;
import java.io.IOException;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertFalse;

@Test
void tryOnErrorTraVeFalseKhiEmitterDaDispose() {
    AtomicReference<ObservableEmitter<Integer>> emitterRef =
        new AtomicReference<>();

    TestObserver<Integer> observer = Observable.<Integer>create(
        emitterRef::set
    ).test();

    observer.dispose();

    boolean delivered = emitterRef.get()
        .tryOnError(new IOException("late callback"));

    assertFalse(delivered);
}
~~~

In this test, `tryOnError` does not send the error to the plugin automatically. The adapter receives `false` and can choose to record metrics, log, or call `RxJavaPlugins.onError` per application policy.

Additional cases worth testing:

- `onError` after dispose is routed to the plugin handler.
- `tryOnError` returns `false` when the emitter is already disposed or terminated.
- Source errors while downstream is active are delivered to the regular error consumer.
- `subscribe` without an error consumer produces `OnErrorNotImplementedException`.
- Multiple failing branches are handled properly under fail-fast or delay-errors policies.
- The handler is reset after tests and does not leak configuration to other tests.
- Fatal errors are not classified as ignorable.

## 11. Configuring and Operating the Global Handler

A useful production handler needs clear limits and observability:

- Install once at application startup, before streams needing the configuration run.
- Log the original exception along with its stack trace; if wrapped, preserve both wrapper and cause details.
- Attach metrics by error group, source module, or integration type when identifiable.
- Lower log level only for late errors confirmed to be normal consequences of cancellation.
- Avoid calling blocking APIs, synchronous network calls, or performing retries inside the handler.
- Do not throw new exceptions from the handler.
- Do not use the handler for business recovery or re-emitting signals to disposed Subscribers.

`RxJavaPlugins.reset()` clears all global plugin hooks, not just the error handler. Therefore, use it only in tests or where plugin lifecycles are intentionally managed. Do not call reset arbitrarily inside a request or shared library.

If an application has multiple modules, let one application-level configuration component own the handler. Other modules can supply classifiers or error reporters to that component, rather than overwriting the global handler on their own.

## 12. Process for Handling Undeliverable Errors

When receiving an error from `RxJavaPlugins`, handle it in this order:

1. Preserve the full exception, including wrapper and cause.
2. If classification is needed, detect `UndeliverableException` and read its cause.
3. Call `Exceptions.throwIfFatal` so fatal errors are never swallowed.
4. Determine whether the error is a known consequence of cancellation or a sign of a system fault.
5. Record appropriate logs and metrics; route unexplained errors to observability systems.
6. Review subscription lifecycles and source adapters to reduce late callbacks.
7. Add tests for races between dispose, terminal signals, and asynchronous callbacks.

Not every undeliverable error can be prevented. An external callback can complete after cancellation even when the application called cancel properly. What matters is classifying with evidence, preserving diagnostic details, and ensuring business errors while a subscription is active are still delivered normally through the pipeline.

`RxJavaPlugins` is RxJava's final-line global error-handling mechanism. Use error operators for business scenarios, provide error consumers on subscriptions, and configure the plugin to observe errors that no longer have a recipient. By understanding terminal lifecycles, cancellation, and callback races, applications can manage late errors without hiding failures or disrupting other processing streams.
