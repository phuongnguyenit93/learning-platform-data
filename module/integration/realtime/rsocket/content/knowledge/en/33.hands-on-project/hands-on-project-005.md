# Integrating a Browser UI via RSocket over WebSocket

In this hands-on lab, we build a browser interface that connects to a Java Spring Boot application using RSocket over WebSocket. The browser sends a greeting request, receives a real-time notification stream, and dispatches update commands. The backend handles RSocket routes, while the UI manages connection state, renders data, cancels subscriptions when components unmount, and reconnects when the network recovers.

RSocket provides asynchronous, bidirectional, and reactive communication over TCP or WebSocket, supporting request-response, fire-and-forget, stream, and channel models. When bringing RSocket into the browser, WebSocket is the appropriate transport layer because browsers natively provide a WebSocket API. RSocket continues to handle framing, setup, routing metadata, flow control, and interaction models inside that connection.

## 1. Learning Outcomes

After this lab, the application provides the following capabilities:

1. The browser opens a WebSocket connection to the RSocket endpoint `/rsocket` and completes RSocket SETUP.
2. Users enter a name, send a request-response to route `browser.greeting`, and display the result from the server.
3. The UI subscribes to request-stream `browser.notifications`, receives new notifications, and updates the list in real time.
4. Users send a command requiring no reply via fire-and-forget to route `browser.command`; the UI distinguishes between sent status and confirmed business status.
5. When a component unmounts or the user navigates away, subscriptions are canceled and connections are closed according to application ownership.
6. When the connection drops, the UI displays the status, attempts to reconnect with backoff, and avoids creating multiple parallel connections.
7. In production deployments, HTTPS pages use `wss://`, and the server enforces Origin checks and authenticates connections before allowing route calls.

## 2. Overall Architecture

```mermaid
flowchart LR
    UI[Browser UI<br/>React] -->|RSocket frames over WSS| WS[WebSocket endpoint<br/>/rsocket]
    WS --> RS[RSocket server<br/>Spring Boot]
    RS --> G[browser.greeting<br/>request-response]
    RS --> N[browser.notifications<br/>request-stream]
    RS --> C[browser.command<br/>fire-and-forget]
```

The browser does not invoke a Java method directly. It sends payloads along with routing metadata. Spring maps route metadata to `@MessageMapping` methods. Both sides must agree on data MIME type, metadata MIME type, route names, and data schemas.

| Component | Responsibility |
| --- | --- |
| React UI | Collects user actions, displays status and real-time data |
| RSocket JS client | Performs SETUP, serializes payloads, attaches routing metadata, manages interactions and demand |
| WebSocket transport | Carries RSocket frames over the browser's WebSocket connection |
| Spring Boot RSocket server | Receives frames, authenticates, routes, and invokes reactive handlers |
| Service layer | Executes business logic, accesses data, and emits events |

WebSocket is a long-lived full-duplex connection. After HTTP Upgrade completes, both sides can send frames over the same connection. RSocket runs inside this connection and supports its own interaction models. An open WebSocket alone does not mean RSocket SETUP or application authentication has succeeded.

## 3. Preparing the Spring Boot Backend

The backend requires Spring Boot, Spring WebFlux, and RSocket. With Maven, common dependencies are:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-rsocket</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-webflux</artifactId>
</dependency>
```

Configure the RSocket server to use WebSocket transport in `application.yml`:

```yaml
server:
  port: 8080

spring:
  rsocket:
    server:
      transport: websocket
      mapping-path: /rsocket
```

When running locally, the endpoint is `ws://localhost:8080/rsocket`. Production must terminate TLS at the application or reverse proxy and serve a `wss://` endpoint. If using a reverse proxy, the proxy must forward HTTP Upgrade headers and keep connections open long enough for RSocket heartbeats.

### 3.1. Defining Payloads

The following records describe the exchanged data. They can be placed in separate Java files according to project layout.

```java
public record GreetingRequest(String name) {}

public record GreetingResponse(String message) {}

public record Notification(
    long sequence,
    Instant createdAt,
    String message
) {}

public record BrowserCommand(
    String commandId,
    String action,
    String target
) {}
```

Using `Instant` requires importing `java.time.Instant`. When serializing JSON, both sides must agree on timestamp representation, null handling, and field names. If using a serializer other than JSON, update the data MIME type accordingly and configure compatible serializers on both sides.

### 3.2. Writing the RSocket Routes

```java
import java.time.Duration;
import java.time.Instant;
import java.util.concurrent.atomic.AtomicLong;

import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.stereotype.Controller;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

@Controller
public class BrowserRSocketController {

    private final AtomicLong sequence = new AtomicLong();
    private final BrowserCommandService commandService;

    public BrowserRSocketController(BrowserCommandService commandService) {
        this.commandService = commandService;
    }

    @MessageMapping("browser.greeting")
    public Mono<GreetingResponse> greeting(GreetingRequest request) {
        String name = request.name() == null || request.name().isBlank()
            ? "friend"
            : request.name().trim();

        return Mono.just(new GreetingResponse("Hello, " + name + "!"));
    }

    @MessageMapping("browser.notifications")
    public Flux<Notification> notifications() {
        return Flux.interval(Duration.ofSeconds(2))
            .onBackpressureLatest()
            .map(tick -> new Notification(
                sequence.incrementAndGet(),
                Instant.now(),
                "Real-time notification #" + (tick + 1)
            ));
    }

    @MessageMapping("browser.command")
    public Mono<Void> command(BrowserCommand command) {
        return commandService.execute(command);
    }
}
```

`BrowserCommandService` represents the application's business service. In a real project, the service must check permissions, validate inputs, and handle `commandId` idempotently if clients may resend commands after disconnects. Returning `Mono<Void>` fits fire-and-forget: the client receives no business result from this interaction. If the UI needs confirmation that a command was accepted or completed, use request-response and return a receipt with an explicit status.

`Flux.interval` is only a sample data source. In a real system, replace it with a publisher from an event bus, database change feed, or event-emitting service. When the client cancels the stream, the server-side subscription must cancel to release resources. If events need to be replayed after a reconnect, application-level cursors, sequences, or resume mechanisms are required; a new stream does not automatically know which events the client previously received.

## 4. Preparing the Browser Application

The example uses React, TypeScript, and Vite. Scaffold a Vite app with the React TypeScript template, then install the RSocket JS packages and browser buffer encoders:

```bash
npm create vite@latest rsocket-browser -- --template react-ts
cd rsocket-browser
npm install
npm install rsocket-core rsocket-websocket-client rsocket-buffer-utils rsocket-types buffer
```

The RSocket JS packages must come from a compatible API generation. Keep the lockfile in source control so environments reinstall the exact same dependency graph. If your project pins specific package versions, verify export names and TypeScript types against those versions before upgrading.

### 4.1. Configuring the WebSocket URL

Create the `VITE_RSOCKET_URL` environment variable:

```dotenv
# Local development
VITE_RSOCKET_URL=ws://localhost:8080/rsocket
```

Production uses a `wss://` URL pointing to the TLS-configured endpoint, such as `wss://api.example.com/rsocket`. Pages loaded over HTTPS must connect via WSS; browsers block unencrypted `ws://` connections in secure contexts under mixed-content policies.

If frontend and backend run on different origins, configure an Origin allowlist on the WebSocket server or proxy. The WebSocket handshake includes an `Origin` header; the server must validate `Origin` against allowed domains. Standard HTTP CORS does not replace Origin validation for WebSockets.

In local development, you can proxy WebSockets through Vite so the frontend shares the same host:

```ts
// vite.config.ts
import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/rsocket': {
        target: 'ws://localhost:8080',
        ws: true,
        changeOrigin: true,
      },
    },
  },
});
```

With this proxy, the frontend can connect to `ws://localhost:5173/rsocket` locally. Do not ship development addresses in production bundles.

## 5. Creating the RSocket JS Client

RSocket JS needs to know how to serialize data and metadata. The example below uses JSON for data and keeps Buffer metadata intact. Routing metadata is encoded as composite metadata with the well-known MIME type `MESSAGE_RSOCKET_ROUTING`.

```ts
// src/rsocket/client.ts
import { Buffer } from 'buffer';
import {
  IdentitySerializer,
  JsonSerializer,
  RSocketClient,
  encodeAndAddWellKnownMetadata,
  encodeRoute,
  MESSAGE_RSOCKET_ROUTING,
} from 'rsocket-core';
import RSocketWebSocketClient from 'rsocket-websocket-client';
import { BufferEncoders } from 'rsocket-buffer-utils';

export function routeMetadata(route: string): Buffer {
  return encodeAndAddWellKnownMetadata(
    Buffer.alloc(0),
    MESSAGE_RSOCKET_ROUTING,
    encodeRoute(route),
    BufferEncoders,
  );
}

export function createRSocketClient(url: string) {
  return new RSocketClient({
    serializers: {
      data: JsonSerializer,
      metadata: IdentitySerializer,
    },
    setup: {
      keepAlive: 30_000,
      lifetime: 90_000,
      dataMimeType: 'application/json',
      metadataMimeType: 'message/x.rsocket.composite-metadata.v0',
    },
    transport: new RSocketWebSocketClient(
      { url },
      BufferEncoders,
    ),
  });
}
```

`keepAlive` is the interval at which the client sends keepalive signals; `lifetime` is the threshold peers use to detect dead connections at the protocol level. Both values must align with network conditions and proxy timeouts. If a proxy closes idle connections before keepalive arrives, adjust the proxy or heartbeat intervals rather than merely increasing UI retries.

`metadataMimeType` declares composite metadata because routing is an entry inside that metadata. `routeMetadata` builds the routing entry per request. Route names must match `@MessageMapping` on the backend verbatim. Changing MIME types, serializers, or metadata formats on one side without updating the other causes SETUP or route handling to fail.

## 6. Managing Connection Lifecycle in React

Do not create a new RSocket connection on every render. A connection is a long-lived resource; create it inside a hook or service with clear ownership, store connection state, and close it when the owner's lifecycle ends.

```tsx
// src/rsocket/useRSocket.ts
import { useEffect, useState } from 'react';
import type { RSocket } from 'rsocket-types';
import { createRSocketClient } from './client';

type ConnectionState = 'connecting' | 'connected' | 'reconnecting' | 'error';
type RetryPolicy = (error: unknown) => boolean;
const retryAll: RetryPolicy = () => true;

export function useRSocket(url: string, shouldRetry: RetryPolicy = retryAll) {
  const [socket, setSocket] = useState<RSocket | null>(null);
  const [state, setState] = useState<ConnectionState>('connecting');
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let disposed = false;
    let attempt = 0;
    let activeSocket: RSocket | null = null;
    let retryTimer: ReturnType<typeof setTimeout> | undefined;
    let stableTimer: ReturnType<typeof setTimeout> | undefined;
    let connectionSubscription: { cancel(): void } | undefined;

    function scheduleReconnect(reason?: unknown) {
      if (disposed) return;
      activeSocket?.close();
      activeSocket = null;
      setSocket(null);
      if (stableTimer) clearTimeout(stableTimer);
      if (reason !== undefined && !shouldRetry(reason)) {
        setState('error');
        setError(String(reason));
        return;
      }

      setState('reconnecting');
      if (reason !== undefined) setError(String(reason));

      const exponentialDelay = Math.min(1_000 * 2 ** attempt, 30_000);
      const delayWithJitter = exponentialDelay * (0.5 + Math.random());
      attempt = Math.min(attempt + 1, 10);
      retryTimer = setTimeout(connect, Math.round(delayWithJitter));
    }

    function connect() {
      if (disposed) return;
      setState(attempt === 0 ? 'connecting' : 'reconnecting');
      const client = createRSocketClient(url);
      connectionSubscription = client.connect().subscribe({
        onSubscribe(subscription) {
          subscription.request(1);
        },
        onComplete(connectedSocket) {
          activeSocket = connectedSocket;
          if (disposed) {
            connectedSocket.close();
            return;
          }

          setSocket(connectedSocket);
          setState('connected');
          setError(null);
          if (stableTimer) clearTimeout(stableTimer);
          stableTimer = setTimeout(() => { attempt = 0; }, 30_000);

          connectedSocket.onClose().subscribe({
            onComplete() { scheduleReconnect(); },
            onError(closeError) { scheduleReconnect(closeError); },
          });
        },
        onError(connectError) {
          scheduleReconnect(connectError);
        },
      });
    }

    connect();

    return () => {
      disposed = true;
      if (retryTimer) clearTimeout(retryTimer);
      if (stableTimer) clearTimeout(stableTimer);
      connectionSubscription?.cancel();
      activeSocket?.close();
    };
  }, [url, shouldRetry]);

  return { socket, state, error };
}
```

This hook creates a connection and automatically retries when the transport closes or `connect` fails. Delays grow exponentially up to 30 seconds with jitter; the attempt counter resets to 0 only after the connection remains stable for 30 seconds. Pass `shouldRetry` to stop retrying on non-recoverable authentication errors, such as an expired token requiring re-login. When the URL changes or the component unmounts, timers and subscriptions are canceled, and the active socket is closed. The `RSocket` type comes from the `rsocket-types` package installed earlier.

In larger applications, place the connection manager in a provider/context or managed singleton service. Each screen then registers only the interactions it needs and never closes the shared socket itself. Ownership rules must be clear so one component does not close a connection still used by another.

## 7. Sending Request-Response from the UI

Request-response is suitable when the UI needs a single result for a request, such as fetching a greeting, profile info, or resource details.

```tsx
import { useState } from 'react';
import { routeMetadata } from './rsocket/client';
import { useRSocketContext } from './rsocket/RSocketProvider';

export function GreetingPanel() {
  const { socket, state, error } = useRSocketContext();
  const [name, setName] = useState('An');
  const [message, setMessage] = useState('');
  const [pending, setPending] = useState(false);

  function sendGreeting() {
    if (!socket || pending) return;
    setPending(true);
    setMessage('');

    socket.requestResponse({
      data: { name },
      metadata: routeMetadata('browser.greeting'),
    }).subscribe({
      onSubscribe(subscription) {
        subscription.request(1);
      },
      onError(requestError) {
        setMessage(`Unable to fetch greeting: ${String(requestError)}`);
        setPending(false);
      },
      onComplete(payload) {
        setMessage(payload.data.message);
        setPending(false);
      },
    });
  }

  return (
    <section>
      <p>Status: {state}</p>
      {error && <p role="alert">{error}</p>}
      <label>
        Name
        <input value={name} onChange={event => setName(event.target.value)} />
      </label>
      <button disabled={!socket || pending} onClick={sendGreeting}>
        {pending ? 'Sending...' : 'Send greeting'}
      </button>
      <p aria-live="polite">{message}</p>
    </section>
  );
}
```

In RSocket JS, request-response returns a `Single`: the `onComplete(payload)` callback receives the result payload, while `onError` receives errors. Request-stream is a `Flowable` and uses `onNext(payload)` for each item. For requests that may take longer, display a pending indicator, set an appropriate timeout, and allow the user to retry. Only auto-retry if the operation is safe to repeat or uses an idempotency key.

## 8. Receiving Real-Time Data with Request-Stream

Request-stream fits when the client subscribes to a continuous data source, such as notifications, processing statuses, or dashboard metrics. RSocket uses demand to regulate how many payloads may be sent to the client.

```tsx
import { useEffect, useState } from 'react';
import { routeMetadata } from './rsocket/client';
import { useRSocketContext } from './rsocket/RSocketProvider';

type Notification = {
  sequence: number;
  createdAt: string;
  message: string;
};

export function NotificationPanel() {
  const { socket, state } = useRSocketContext();
  const [items, setItems] = useState<Notification[]>([]);
  const [streamError, setStreamError] = useState<string | null>(null);

  useEffect(() => {
    if (!socket) return;

    let subscriptionRef: { request(n: number): void; cancel(): void } | null = null;
    const stream = socket.requestStream({
      data: {},
      metadata: routeMetadata('browser.notifications'),
    });

    const subscription = stream.subscribe({
      onSubscribe(current) {
        subscriptionRef = current;
        current.request(10);
      },
      onNext(payload) {
        const notification = payload.data as Notification;
        setItems(previous => [...previous, notification].slice(-100));
        // Request one more item after the current item is accepted.
        subscriptionRef?.request(1);
      },
      onError(error) {
        setStreamError(String(error));
      },
      onComplete() {
        subscriptionRef = null;
      },
    });

    return () => {
      subscription.cancel();
      subscriptionRef = null;
    };
  }, [socket]);

  return (
    <section>
      <p>Connection status: {state}</p>
      {streamError && <p role="alert">Stream error: {streamError}</p>}
      <ul aria-live="polite">
        {items.map(item => (
          <li key={item.sequence}>
            {new Date(item.createdAt).toLocaleTimeString()} — {item.message}
          </li>
        ))}
      </ul>
    </section>
  );
}
```

The example initially requests 10 items and then requests one more item after each receipt. This demonstrates bounded demand; tune the request size based on processing capacity and payload size. Do not request unbounded items if the UI could stall or data arrives faster than render speed. The state list is capped at 100 items to prevent unbounded memory growth. At high event rates, batch multiple events into a single UI update.

When the component unmounts, `subscription.cancel()` stops the stream. The server must observe cancellation to stop upstream work. Without cancellation, reopening the screen repeatedly creates extra streams and increases server load.

## 9. Sending Commands with Fire-and-Forget

Fire-and-forget is used for commands where the client needs no response payload, such as requesting a cache refresh or recording a non-critical signal. The client can still observe transport-level send failures, but receives no business confirmation from the handler.

```ts
import { routeMetadata } from './rsocket/client';
import type { RSocket } from 'rsocket-types';

export function sendRefreshCommand(
  socket: RSocket,
  target: string,
  onSent: () => void,
) {
  const command = {
    commandId: crypto.randomUUID(),
    action: 'refresh',
    target,
  };

  return socket.fireAndForget({
    data: command,
    metadata: routeMetadata('browser.command'),
  }).subscribe({
    onSubscribe(subscription) {
      subscription.request(1);
    },
    onComplete() {
      onSent();
    },
    onError(error) {
      console.error('Failed to send command:', error);
    },
  });
}
```

Call `subscribe` to actually execute the interaction; in the UI, pass `onComplete` to display "sent" and `onError` to report transport failures. `RSocket` is the type of a connected socket. Never display "processed successfully" because fire-and-forget carries no business acknowledgement. If users need to know the outcome, switch the route to request-response and return a `CommandReceipt`, such as `{ commandId, status }`.

`commandId` supports idempotency when the application must retry after network errors. The backend should store or check IDs scoped to user/workload and return the same result for duplicate submissions. Not all commands are safe to retry.

## 10. Request-Channel for Bidirectional Exchange

Request-channel is used when the client sends a stream of payloads while simultaneously receiving a stream of responses over the same interaction. An example is a UI continuously sending location points or typing progress and receiving real-time validation results.

On the server side, the handler takes an input `Flux` and returns an output `Flux`:

```java
@MessageMapping("browser.live-validation")
public Flux<ValidationResult> validateLive(Flux<ValidationInput> inputs) {
    return inputs
        .map(validator::validate)
        .onBackpressureBuffer(100);
}
```

On the browser side, pass a `Flowable` as the payload source for `requestChannel`. How you construct a `Flowable` depends on the RSocket JS package and version in use. Regardless of API, the source must respect demand and support cancellation when the user stops the action. Never feed an unbounded emission loop into a channel. Set queue bounds and define how to handle producers faster than consumers.

Do not use request-channel just to send multiple independent requests. If commands are unrelated and require separate results, multiple request-response calls are usually easier to track. Choose a channel when the two streams are coupled within a single session and share a synchronized lifecycle.

## 11. Combining Panels into One Screen

A dashboard page can organize three areas: connection status at the top, a request-response panel to fetch data, and a stream panel to display notifications. Action buttons are enabled only when the socket is connected and inputs are valid. All panels share one provider to avoid opening multiple WebSocket sessions per page.

```tsx
// src/rsocket/RSocketProvider.tsx
import { createContext, useContext, type PropsWithChildren } from 'react';
import { useRSocket } from './useRSocket';

type RSocketContextValue = ReturnType<typeof useRSocket>;
const RSocketContext = createContext<RSocketContextValue | null>(null);

export function RSocketProvider({
  url,
  children,
}: PropsWithChildren<{ url: string }>) {
  const value = useRSocket(url);
  return (
    <RSocketContext.Provider value={value}>
      {children}
    </RSocketContext.Provider>
  );
}

export function useRSocketContext() {
  const value = useContext(RSocketContext);
  if (!value) {
    throw new Error('useRSocketContext must be used inside RSocketProvider');
  }
  return value;
}
```

Root component example:

```tsx
import { RSocketProvider } from './rsocket/RSocketProvider';

const url = import.meta.env.VITE_RSOCKET_URL as string;

export function App() {
  return (
    <RSocketProvider url={url}>
      <main>
        <h1>RSocket realtime dashboard</h1>
        <GreetingPanel />
        <NotificationPanel />
      </main>
    </RSocketProvider>
  );
}
```

Panels own only their individual subscriptions. When a panel unmounts, it cancels its own interaction; the provider closes the socket when the entire application or login session ends.

The UI state should distinguish at least: `connecting`, `connected`, `reconnecting`, and `error`. Disable send buttons when no socket is available. User-facing error messages should stay concise; technical details can be logged on client/server with a correlation ID, without logging tokens or sensitive data.

## 12. Reconnecting When the Network Recovers

An RSocket/WebSocket connection is a transport session. When a laptop switches networks, a tab sleeps, a proxy closes an idle connection, or the server restarts, that session can terminate. The application needs an explicit reconnect policy.

A common strategy:

1. Transition UI state to `closed` or `error` when `onClose` signals termination.
2. Wait with exponential backoff, such as 1, 2, 4, 8 seconds, up to a cap.
3. Add random jitter so multiple browsers do not reconnect simultaneously.
4. Stop retrying on user logout, component/provider unmount, or unrecoverable authentication errors.
5. Once the new connection succeeds, re-subscribe to needed streams and synchronize data via cursor/sequence if required by business rules.
6. Cap retry counts or fall back to a slower cadence after hitting the cap; provide a manual retry button when appropriate.

Do not run separate reconnect timers inside individual panels. The connection manager should be the single authority deciding when to create a new socket. When reconnecting, cancel streams on the old socket before registering streams on the new socket. If the server emits notifications with sequence numbers, the client can send the last processed sequence to recover missed items. If the server does not support replay, the UI must indicate that data during the disconnection window may have been missed.

## 13. Securing Browser Connections

### 13.1. WSS and Origin Validation

Production must serve pages over HTTPS and connect over `wss://`. The server or reverse proxy must validate the `Origin` header against an exact allowlist, such as permitting only `https://app.example.com`. Never reflect arbitrary Origins or allow `*` when endpoints use cookies or credentials. `Origin` restricts which web pages may initiate browser connections; it does not replace authentication and authorization.

### 13.2. User Authentication

The Browser WebSocket API does not allow JavaScript to set arbitrary headers like `Authorization` when calling `new WebSocket(url)`. Common options include:

- Session cookies protected with `Secure`, `HttpOnly`, and appropriate `SameSite` policies; validate Origin and defend against cross-site WebSocket hijacking.
- Short-lived tokens sent in RSocket SETUP payload/metadata or per-request metadata according to the backend's Spring Security RSocket configuration. The server must authenticate before allowing route calls.
- Single-use, short-lived connection tickets issued over an authenticated HTTPS request and verified during session establishment.

Never pass bearer tokens or long-lived secrets in query strings: URLs appear in access logs, telemetry, and monitoring tools. When placing tokens in SETUP metadata, restrict lifetime and scope, never log sensitive metadata, and close connections on authentication failure. Never assume a browser is authenticated just because the WebSocket Upgrade succeeded.

### 13.3. Route and Data Authorization

Connection-level authentication is not enough. Every route must check whether the user is authorized to perform the operation or read the corresponding data. Enforce object ownership on the backend; do not trust `userId`, `tenantId`, or roles sent by the browser in data payloads. Derive identity from the authenticated security context and enforce payload/metadata size limits.

mTLS is generally better suited for service-to-service workload authentication. Browsers do not expose a JavaScript API to attach arbitrary client certificates per WebSocket; client certificate usage depends on browser configuration and managed devices. For typical browser users, use an appropriate session/token mechanism while keeping server TLS enforced.

### 13.4. Protecting the Frontend

- Never embed private keys, keystore passwords, or server secrets in frontend bundles.
- Avoid long-lived tokens in `localStorage`; prefer `HttpOnly` cookies or short-lived token issuance aligned with your auth architecture.
- Apply a Content Security Policy with `connect-src` allowing only required HTTPS/WSS endpoints.
- Escape data before rendering; never inject server-sent content into `innerHTML` without sanitization.
- Never log payloads, cookies, access tokens, or sensitive personal data to the browser console or telemetry.
- Limit concurrent streams, payload sizes, and send rates from the browser; the server must enforce per-user timeouts and quotas.

## 14. Reverse Proxy Configuration and Deployment

Example Nginx configuration terminating TLS at the proxy and forwarding WebSocket traffic to Spring Boot:

```nginx
location /rsocket {
    proxy_pass http://rsocket_backend;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection "upgrade";
    proxy_set_header Host $host;
    proxy_read_timeout 120s;
    proxy_send_timeout 120s;
    proxy_buffering off;
}
```

This is an illustrative configuration; upstream definitions, TLS certificates, Origin allowlists, authentication, and timeouts must fit your actual infrastructure. `proxy_read_timeout` must exceed the longest expected idle interval and align with RSocket keepalive settings. If the client sends keepalives every 30 seconds, a 120-second timeout leaves a buffer, though this should be measured and verified end-to-end across all hops.

When TLS terminates at Nginx, the browser connects via WSS to Nginx; the leg from Nginx to Spring Boot is HTTP in the example. Use an unencrypted internal leg only inside a controlled network boundary permitted by policy. If end-to-end encryption across the internal network is required, configure TLS between the proxy and backend.

Long-lived WebSocket connections stay pinned to a single backend instance for the session's duration. Load balancers distribute new connections, while open connections do not automatically migrate across instances during deployment. During rolling updates, drain connections, let clients reconnect, and store necessary session state in shared storage when running multiple instances. Do not rely on single-instance in-memory state if clients can reconnect to a different instance.

## 15. End-to-End Testing and Failure Scenarios

Testing should cover a real browser or browser automation tool, the RSocket backend, and the proxy if production uses one. The table below serves as a lab checklist:

| Scenario | How to Test | Expected Result |
| --- | --- | --- |
| Open valid WSS endpoint | Load HTTPS page and inspect WebSocket connection | WSS opens, RSocket SETUP succeeds, UI reports connected |
| Request-response | Enter a name and send greeting | UI displays the exact returned payload |
| Non-existent route | Send to an invalid route in a test environment | Client receives a clear error; server logs route failure |
| Request-stream | Open the notifications panel | Receives multiple payloads by demand; list stays bounded |
| Cancel stream | Close panel or unmount component | Subscription is canceled and server stops the associated publisher |
| Fire-and-forget | Send refresh command | Client confirms sent; backend logs execution; UI does not assume business ack |
| Network drop | Disable network or stop proxy | UI transitions state; reconnects with backoff and jitter |
| Server restart | Restart backend while browser is open | Old connection closes; client reconnects and re-subscribes to streams |
| Untrusted cert / wrong hostname | Use test endpoint with invalid TLS | Browser rejects WSS; UI reports appropriate connection error |
| Disallowed Origin | Open app from another origin in test | Server/proxy rejects handshake per policy |
| Expired or invalid token | Connect with invalid credentials | SETUP or request rejected; protected routes do not execute |
| Oversized payload or rapid sends | Generate test data exceeding limits | Server enforces quotas/limits and stays stable |

Alongside UI tests, write Java handler tests verifying request-response outputs, stream termination on cancel, permission checks, and command idempotency. Integration tests must verify the WebSocket mapping path and RSocket SETUP, not merely invoke controller methods directly.

## 16. Observability and Troubleshooting

Monitor across browser, proxy, and backend:

- Active WebSocket/RSocket connections, new connections, closures, and reconnects.
- RSocket SETUP success rate, handshake failures, auth failures, and route errors.
- Counts, error rates, and latencies for request-response, fire-and-forget, stream, and channel.
- Open streams, cancellation counts, demand, payload sizes, and upstream queue depth.
- Normalized frontend/backend versions, endpoints, Origins, and correlation IDs without sensitive data.

| Symptom | Common Cause | Where to Check |
| --- | --- | --- |
| HTTP 404 opening WebSocket | Wrong mapping path or proxy route | Verify `/rsocket`, `mapping-path`, and `proxy_pass` |
| HTTP 400/426 or Upgrade failure | Proxy missing Upgrade/Connection headers or wrong HTTP version | Check WebSocket proxy configuration |
| HTTPS page reports mixed content | Frontend still using `ws://` | Switch production endpoint to `wss://` |
| WebSocket opens but RSocket SETUP fails | Incompatible MIME types, serializers, or SETUP | Compare data/metadata MIME types and client/server versions |
| Unknown route | Invalid routing metadata or mismatched route name | Check `routeMetadata` and `@MessageMapping` |
| Client receives duplicate data after reconnect | New stream reads data without a cursor | Use sequence/cursor and idempotent client handling |
| Stream keeps running after leaving screen | Subscription not canceled or server ignores cancel | Inspect React cleanup and publisher lifecycle |
| Connections drop periodically | Proxy idle timeout lower than keepalive or missed heartbeats | Align `keepAlive`, `lifetime`, and timeouts across all hops |
| Only some users fail to connect | Differing Origin, cookies, tokens, or permissions | Check handshake, authentication, and authorization by correlation ID |

Never log access tokens, cookies, session IDs, or full sensitive payloads during troubleshooting. Error codes, routes, timestamps, client versions, and correlation IDs are sufficient in most cases.

## 17. Extension Exercises

After completing the basic dashboard, implement the following extensions:

1. Replace `Flux.interval` with a stream from a real event publisher and support tenant-scoped notification filtering.
2. Add a `browser.notifications.history` request-response route taking a cursor to load history before opening the real-time stream.
3. Add sequence numbers, reconnects, and replay so the UI does not miss notifications during network outages.
4. Add authentication metadata or session cookies, testing expired tokens and route-level authorization.
5. Add a request-channel for an input screen with continuous validation feedback.
6. Add metrics for active connections, stream cancellations, reconnects, and end-to-end latency.
7. Deploy WSS behind a reverse proxy, testing Origin allowlists, TLS certificates, and rolling deployments.

## 18. Completion Criteria

- [ ] Spring Boot backend serves RSocket over WebSocket at mapping path `/rsocket`.
- [ ] Browser connects using RSocket JS with MIME types aligned with the backend.
- [ ] Route `browser.greeting` works via request-response.
- [ ] Route `browser.notifications` emits a stream and the UI updates based on demand.
- [ ] Route `browser.command` accepts fire-and-forget; the UI accurately reflects the level of confirmation.
- [ ] React cleanup cancels subscriptions and closes connections according to ownership.
- [ ] Reconnects use backoff/jitter without creating duplicate sockets or streams.
- [ ] Production uses WSS, an Origin allowlist, authentication, and route authorization.
- [ ] Failure cases are tested for handshakes, routes, cancellations, network drops, and certificates.
- [ ] Logs/metrics provide sufficient diagnostics without exposing credentials or sensitive payloads.

Through this project, learners combine reactive RSocket with a real browser interface. WebSocket transports frames for the browser, while RSocket delivers request-response, fire-and-forget, stream, and channel models with flow control. Integration quality depends on properly managing lifecycles, demand, reconnects, authentication, proxies, and operational observability; these concerns must be designed into the application from the outset.
