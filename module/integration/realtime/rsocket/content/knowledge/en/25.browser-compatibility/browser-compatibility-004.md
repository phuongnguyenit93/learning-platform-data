# Subscribing, Cancelling, and Cleaning Up Streams Across the UI Lifecycle

Browser applications typically only need realtime data while a screen is visible. For example, an order detail page subscribes to a status update stream when the user opens the page and stops receiving data when they leave. If every re-render creates another subscription, or a component unmounts while its stream keeps running, the application can receive duplicate events, update stale state, and hold unnecessary network resources.

With RSocket, a client invokes request-stream or request-channel to receive data asynchronously. A stream's subscription has its own lifecycle, independent of the underlying RSocket connection. Therefore, two layers must be managed:

- **RSocket connection:** typically shared at the application or login session level.
- **UI subscription:** created when a screen needs data and cancelled when the screen no longer needs it.

When a component leaves the screen, cancel its corresponding subscription via cancellation. Only close the RSocket connection when the connection owner has no remaining consumers or the application is ending the session.

## 1. UI Lifecycle and Stream Lifecycle

An order-tracking screen typically goes through these steps:

1. The component mounts and receives the order ID to watch.
2. The application acquires an active RSocket connection from the connection manager.
3. The client sends a request-stream to route `orders.events`.
4. The server emits status events; the client updates the UI.
5. When the component unmounts or the order ID changes, the client cancels the old stream.
6. If it needs to track another order, the component subscribes to a new stream with a new request.

~~~mermaid
sequenceDiagram
    participant UI as Order screen
    participant M as Connection manager
    participant C as RSocket client
    participant S as RSocket server
    UI->>M: acquire connection
    M-->>UI: shared RSocket socket
    UI->>C: requestStream(orders.events)
    C->>S: REQUEST_STREAM
    loop While screen is active
        S-->>C: PAYLOAD OrderEvent
        C-->>UI: onNext(event)
    end
    UI->>C: subscription.cancel()
    C->>S: CANCEL (stream ID)
    Note over S: Stop data source and clean up stream resources
    Note over M,C: Shared connection can still serve other screens
~~~

Cancelling a stream does not necessarily close the socket. One RSocket connection can multiplex multiple streams; cancelling one stream only terminates that specific interaction.

## 2. Distinguishing Connect, Subscribe, and Cancel

These actions have distinct meanings:

| Action | Scope | Meaning |
|---|---|---|
| Connect | RSocket connection | Opens the transport and establishes an RSocket session |
| Subscribe | One interaction/stream | Starts receiving data from request-stream or request-channel |
| Cancel | One subscription | Requests stopping a specific active stream |
| Close connection | Entire session | Closes the RSocket socket and remaining interactions |

If a web page opens a shared RSocket connection, each component should only manage the subscriptions it creates. A component must not call close connection during cleanup if other components are still using the same socket.

The connection manager can provide a lease or reference count. Each screen acquires a lease when it needs the socket and releases the lease when finished. The manager only closes the connection when no consumers remain and application policy permits closing.

## 3. Subscribing to Request-Stream in the Browser

In the browser, RSocket typically runs over WebSocket because JavaScript on a web page cannot open raw TCP sockets to a server on its own. The client connects over WebSocket or secure WebSocket (WSS), completes RSocket setup, and then invokes interactions. This lesson assumes the connection manager has already established a socket using the appropriate transport.

RSocket JavaScript exposes request-stream as a `Flowable`. Upon subscribing, the client receives a `Subscription`; it can call `request(n)` to request a number of items and `cancel()` to cancel the interaction.

The following example uses application-defined encode/decode functions to convert requests and payloads using the codec agreed upon with the server:

~~~javascript
function watchOrderEvents(socket, orderId, onEvent, onError) {
  let streamSubscription;

  socket.requestStream(encodeOrderEventsRequest(orderId)).subscribe({
    onSubscribe(subscription) {
      streamSubscription = subscription;
      subscription.request(1);
    },
    onNext(payload) {
      try {
        onEvent(decodeOrderEvent(payload));
      } catch (error) {
        streamSubscription?.cancel();
        onError(error);
        return;
      }

      // Only request the next item after processing the current item.
      streamSubscription?.request(1);
    },
    onError(error) {
      onError(error);
    },
    onComplete() {
      // Server completed the stream normally.
    }
  });

  return () => streamSubscription?.cancel();
}
~~~

`encodeOrderEventsRequest` and `decodeOrderEvent` are application adapters. They must use the exact data MIME type, metadata MIME type, and route expected by the server. This snippet focuses on the `Flowable` lifecycle: receiving `Subscription`, issuing demand, handling items, and returning a cleanup function.

Avoid calling `request(Infinity)` on a long-lived stream if the UI cannot process data at a matching rate. Requesting one item at a time is a simple way to demonstrate controlled demand. Under higher load, you can request in batches and use a bounded queue.

## 4. Binding Subscriptions to the React Lifecycle

In React, `useEffect` fits synchronizing a component with an external subscription. The effect creates the stream when dependencies change; the cleanup function cancels the stream before the effect re-runs or the component unmounts.

The example assumes `connectionManager.acquire()` returns a lease with `socket` and `release()`. The manager owns the shared connection; the component owns only its own stream.

~~~jsx
import { useEffect, useState } from "react";

export function OrderEvents({ connectionManager, orderId }) {
  const [events, setEvents] = useState([]);
  const [error, setError] = useState(null);
  const [finished, setFinished] = useState(false);

  useEffect(() => {
    let disposed = false;
    let lease;
    let streamSubscription;

    setError(null);
    setFinished(false);
    setEvents([]);

    connectionManager.acquire()
      .then((acquiredLease) => {
        if (disposed) {
          acquiredLease.release();
          return;
        }

        lease = acquiredLease;
        lease.socket
          .requestStream(encodeOrderEventsRequest(orderId))
          .subscribe({
            onSubscribe(subscription) {
              streamSubscription = subscription;
              subscription.request(1);
            },
            onNext(payload) {
              if (disposed) return;
              try {
                const event = decodeOrderEvent(payload);
                setEvents((current) => [...current, event]);
              } catch (decodeError) {
                setError(decodeError);
                streamSubscription?.cancel();
                return;
              }
              streamSubscription?.request(1);
            },
            onError(streamError) {
              if (!disposed) setError(streamError);
            },
            onComplete() {
              if (!disposed) setFinished(true);
            }
          });
      })
      .catch((connectionError) => {
        if (!disposed) setError(connectionError);
      });

    return () => {
      disposed = true;
      streamSubscription?.cancel();
      lease?.release();
    };
  }, [connectionManager, orderId]);

  return (
    <section>
      <h2>Order Status {orderId}</h2>
      {error && <p role="alert">Unable to receive updates.</p>}
      {finished && <p>Update stream has ended.</p>}
      <ul>
        {events.map((event) => (
          <li key={event.sequence}>
            {event.status}
          </li>
        ))}
      </ul>
    </section>
  );
}
~~~

Key points:

- The `disposed` flag prevents callbacks from updating state after the component has left the screen.
- `streamSubscription.cancel()` stops the exact request-stream the component subscribed to.
- `lease.release()` notifies the connection manager that the component is no longer using the socket.
- The effect depends on `connectionManager` and `orderId`; when `orderId` changes, the old stream is cleaned up before the new stream starts.
- Cleanup does not call `socket.close()`, because the socket may still be in use by other components.

In the example, `events` is reset when `orderId` changes so histories of two orders do not mix. If the screen needs to revisit previous history, store state keyed by `orderId`. Either way, bound the number of events kept in state to avoid unbounded memory growth on long-open screens.

## 5. Avoiding Duplicate Subscriptions Caused by Rendering

Do not create subscriptions directly inside the body of a function component:

~~~jsx
// Avoid: every render may create another stream.
function OrderEvents({ socket, orderId }) {
  socket.requestStream(encodeOrderEventsRequest(orderId))
    .subscribe({
      onNext: (payload) => console.log(payload)
    });

  return <div>Watching order</div>;
}
~~~

React can render a component multiple times due to state, props, parent renders, or development checks. Subscribing during render can open a new stream on every render with no cleanup attached to the subscription.

Create subscriptions inside `useEffect` or a dedicated hook with cleanup. Keep `connectionManager` stable via a context/provider or a singleton service with a clear lifecycle; creating a new manager object on every render causes the effect to continually clean up and re-subscribe.

React Strict Mode in development may run a setup-cleanup-setup cycle to detect side effects missing cleanup. A properly managed subscription must withstand this cycle without leaving stale streams behind.

## 6. When Screen Parameters Change

Suppose a component is watching `ORD-1001` and the user switches to `ORD-1002`. The effect runs cleanup for the old stream, then subscribes to the new stream. Cleanup must cancel the subscription before the new request begins to avoid receiving events for both orders simultaneously.

If an asynchronous callback resolves after cleanup, the `disposed` flag prevents it from mutating state. If the application needs to distinguish old and new data explicitly, attach `orderId` to each event and verify it before updating.

Never use a single global subscription variable across all components. Two screens may watch different routes on the same socket; each component must hold its own stream handle.

## 7. Cancelling Streams and Backpressure in the Browser

RSocket JS `Flowable` uses demand to throttle how many payloads are delivered to the subscriber. The client can:

- Request one item with `request(1)` and request the next after finishing processing.
- Request a small batch if the UI can process items in batches.
- Pause requesting new items when the tab or screen cannot process data.
- Call `cancel()` when the component no longer cares about the stream.

If payload processing is asynchronous, do not increase demand immediately when processing starts. Request the next item after the current operation completes:

~~~javascript
onNext(payload) {
  processEvent(decodeOrderEvent(payload))
    .then(() => streamSubscription.request(1))
    .catch((error) => {
      streamSubscription.cancel();
      reportProcessingError(error);
    });
}
~~~

This example assumes `processEvent` returns a `Promise` and the subscriber saved `streamSubscription`. When processing multiple items concurrently, cap concurrency and pending items. Backpressure at the RSocket layer does not automatically bound an unbounded JavaScript queue created by the application itself.

## 8. The Server Must React to CANCEL

When a client cancels a request-stream, RSocket sends a `CANCEL` frame for that stream. The server must allow cancellation to propagate to the publisher and the underlying data source.

Spring handler example:

~~~java
import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.stereotype.Controller;
import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;

@Controller
public class OrderEventsController {

    private final OrderEventService eventService;

    public OrderEventsController(OrderEventService eventService) {
        this.eventService = eventService;
    }

    @MessageMapping("orders.events")
    public Flux<OrderEvent> watch(OrderEventsRequest request) {
        return eventService.watch(request.orderId())
            .doFinally(signal -> {
                if (signal == SignalType.CANCEL) {
                    log.debug("Order event stream cancelled: {}",
                        request.orderId());
                }
            });
    }
}
~~~

`doFinally` is invoked when the stream completes, errors, or cancels. It can be used for metrics and lifecycle logging. If the data source opens resources requiring asynchronous closure, use resource management such as `Flux.usingWhen` to ensure cleanup across all three termination paths.

Example managing a subscription to an event source:

~~~java
public Flux<OrderEvent> watch(String orderId) {
    return Flux.usingWhen(
        eventSource.open(orderId),
        handle -> handle.events(),
        EventHandle::close,
        (handle, error) -> handle.close(),
        EventHandle::close
    );
}
~~~

`EventHandle` and `eventSource` are application-defined abstractions. `close()` returns `Publisher<Void>` so asynchronous cleanup completes properly. When the client cancels, `usingWhen` invokes the corresponding cleanup branch; without resource management, consumers or listeners may linger after the UI has left the screen.

Cancellation only requests stopping the interaction. It cannot undo side effects the server already performed before receiving `CANCEL`. Therefore, data-watching request-streams should favor read operations; for write operations, design idempotency and separate result confirmation.

## 9. Distinguishing Cancel, Complete, and Error

The three termination signals require different handling:

| Signal | Initiated by | Meaning in UI | Appropriate handling |
|---|---|---|---|
| Cancel | Subscriber/client | User left the screen or no longer needs data | Stop stream, release resources |
| Complete | Publisher/server | Data source finished emitting normally | Mark completed; do not treat as an error |
| Error | Publisher or transport | Cannot continue receiving data | Display error, log, and consider reconnect |

When a component unmounts, cleanup proactively calls cancel. Do not transition the UI into an error state merely because the component itself cancelled the subscription. An `onError` callback may still arrive from a real error before cleanup; check `disposed` so state is not updated after unmount.

## 10. Managing Shared Connections with Leases

An application may have multiple screens sharing one RSocket socket. The connection manager should separate socket management from stream management:

~~~javascript
class RSocketConnectionManager {
  constructor(connect) {
    this.connect = connect;
    this.socketPromise = null;
    this.references = 0;
  }

  async acquire() {
    this.references += 1;

    try {
      if (!this.socketPromise) {
        this.socketPromise = this.connect().catch((error) => {
          this.socketPromise = null;
          throw error;
        });
      }

      const socket = await this.socketPromise;
      let released = false;

      return {
        socket,
        release: () => {
          if (released) return;
          released = true;
          this.references -= 1;
          // Socket closure policy is decided at the manager level.
        }
      };
    } catch (error) {
      this.references -= 1;
      throw error;
    }
  }
}
~~~

This is an ownership skeleton; production implementations must handle concurrent acquire races, closed sockets, failed connects, and reconnection. When `references` reaches 0, the manager can keep the socket idle for a period for reuse or close it per application policy. Never close the socket just because one component released while other leases remain active.

When a user logs out, the manager must cancel streams belonging to that user's session, close the connection per security policy, and clear credentials from memory. When switching accounts, do not reuse a session carrying an old identity if the application's authentication model binds identity at `SETUP`.

## 11. Reconnect and Re-subscribing to Streams

If the transport fails, active streams terminate with an error. Terminated subscriptions do not automatically resume just because the connection manager opens a new socket. The application must decide whether to re-subscribe.

For an event stream with sequence numbers, you can save the last processed sequence and send it in the next request:

~~~javascript
let lastProcessedSequence = 0;

function subscribeFrom(socket, orderId) {
  let streamSubscription;

  socket.requestStream(
    encodeOrderEventsRequest({
      orderId,
      afterSequence: lastProcessedSequence
    })
  ).subscribe({
    onSubscribe(subscription) {
      streamSubscription = subscription;
      subscription.request(1);
    },
    onNext(payload) {
      const event = decodeOrderEvent(payload);
      applyEvent(event);
      lastProcessedSequence = event.sequence;
      streamSubscription?.request(1);
    },
    onError(error) {
      scheduleReconnectAndResubscribe(error);
    }
  });

  return () => streamSubscription?.cancel();
}
~~~

This snippet illustrates the cursor concept; real implementations must keep the `Subscription` reference in scope to cancel and request demand properly. The cursor should only be updated after an event is successfully applied. If the client finishes processing before saving the cursor, the server may replay the event; handlers must tolerate duplicates.

Reconnect and resubscribe represent application-layer recovery. RSocket Resume, if configured and supported at both ends, can restore the session and retained streams. If resume fails or the client restarts, the application still needs business cursor/replay mechanisms to recover data.

When retrying connections, use bounded backoff with jitter to avoid many tabs or clients reconnecting in bursts. Avoid spawning multiple concurrent reconnect loops for the same connection manager.

## 12. Background Tabs, Navigation, and Closing the Browser

Browsers may throttle timers or pause certain work when a tab is in the background. Applications must decide based on product requirements:

- Keep the stream open if the user needs data immediately upon returning.
- Cancel the stream when the tab is hidden if data can be recovered via snapshot or cursor.
- Keep the connection open while temporarily reducing demand to save processing.
- When the tab becomes visible again, check whether the socket is still active; if not, reconnect and resubscribe.

Do not rely solely on `beforeunload` for cleanup. Browsers can close tabs abruptly or limit handler execution time. Component lifecycle cleanup, application-level connection management, and server-side timeouts remain necessary.

With multiple tabs, each tab can maintain its own connection or share one through a coordination mechanism such as `SharedWorker`. Either way, clearly define who owns the socket and who is permitted to close it. One tab must never close a connection serving another tab.

## 13. Avoiding Stale Callbacks and Stale Data

Stream callbacks can run after props have changed or a component has unmounted. The `disposed` flag blocks state updates after cleanup, while complex pipelines may also benefit from a generation ID:

~~~javascript
let generation = 0;

function startWatching(orderId) {
  const currentGeneration = ++generation;

  return subscribeToOrder(orderId, (event) => {
    if (currentGeneration !== generation) return;
    renderEvent(event);
  });
}

function stopWatching(cancel) {
  generation += 1;
  cancel();
}
~~~

A generation ID ignores late callbacks from an older subscription after a newer subscription has started. It does not replace `cancel`; it serves as an extra UI-side safeguard.

When a stream emits rapidly, avoid appending to a state array indefinitely. You can retain only the latest N events, batch updates, or use a bounded store. If the UI only needs the latest state, overwrite a snapshot instead of keeping the full history.

## 14. Testing Subscription, Cancellation, and Cleanup

A test suite should verify behavior on both client and server:

1. Mounting a screen creates exactly one subscription for the watched route.
2. Re-rendering does not create unintended new subscriptions.
3. Changing `orderId` cancels the old stream before subscribing to the new stream.
4. Unmounting calls `cancel` exactly once and performs no state updates after cleanup.
5. Releasing a lease does not close the socket while other components are using it.
6. The server receives `CANCEL` and stops the publisher or frees the event listener.
7. Natural server completion is displayed differently from an error.
8. Transport errors trigger bounded reconnect and resubscribe from the cursor.
9. Replayed events do not apply business state twice.
10. Multiple components watch different routes without cancelling each other's subscriptions.

On the server side, you can use `StepVerifier` to test cancellation:

~~~java
StepVerifier.create(controller.watch(
        new OrderEventsRequest("ORD-1002")
    ))
    .thenRequest(1)
    .expectNextCount(1)
    .thenCancel()
    .verify();
~~~

To confirm cleanup actually ran, attach a counter or mock to the resource handle and verify `close()` is called after cancellation. Integration tests over a real transport can additionally confirm `CANCEL` reaches the server and the data source is released.

On the browser side, use your UI test framework to mount/unmount components and mock `Flowable`. Verify `subscription.cancel()` is called, `lease.release()` is called, and late callbacks do not mutate state after unmount.

## 15. Implementation Checklist

Before adding a realtime stream to a screen, verify:

- The connection manager has clear ownership and is shared at the proper level.
- Each component holds its own subscription handle.
- Stream subscription lives in a lifecycle hook/effect, not in render.
- Cleanup cancels the subscription and releases the lease.
- Only the connection manager or owner closes the socket.
- The client issues bounded demand and handles errors separately from completion.
- The server reacts to `CANCEL` and cleans up upstream resources.
- Reconnect does not create infinite loops or duplicate connections.
- Resubscribe uses a cursor/sequence if data loss must be avoided.
- The UI bounds memory and ignores stale callbacks.

## 16. Conclusion

Stream subscription and cancellation must align with the UI lifecycle. A component initiates a request-stream when it needs data, retains the `Subscription` to throttle demand, and calls `cancel` on unmount or when watched parameters change. The server must propagate cancellation to the publisher and release listeners, consumers, or associated resources.

The RSocket connection typically belongs to the application or session, while each stream belongs to the component consuming it. Separating these two lifecycles lets multiple screens share a socket safely, avoids duplicate subscriptions, and prevents prematurely closing connections. When recovery from network failures is needed, reconnect and resubscribe must follow an explicit policy, with cursors when exact data replay is required.
