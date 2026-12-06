# Distinguishing Protocol Keepalive from TCP Keepalive and Business Timeouts

An RSocket connection can stay open for minutes or hours to serve realtime streams. During that time, no business payloads may be sent at all. Mobile networks can roam, servers can restart, NATs or load balancers can close idle connections, and a business operation may require its own processing deadline. Lumping all these situations into a single "timeout" concept easily causes systems to close connections too early, detect failures too late, or cancel a request while the session is still healthy.

RSocket keepalive, TCP keepalive, and business timeouts address three different scopes. RSocket keepalive checks peer liveness at the RSocket protocol layer; TCP keepalive checks connectivity at the transport layer; business timeouts bound the wait time or inactivity period of an operation or session defined by the application. They can be enabled together, but do not replace one another.

This lesson explains each mechanism, how to coordinate with proxy/load balancer timeouts, how to configure and observe them in Java/Spring Boot applications, and common testing scenarios.

## 1. Why Distinguish Timeout Types?

Suppose a device-monitoring application opens an RSocket connection over TCP. The client receives sensor data as a stream while sending control commands. When the device has no changes, the server may emit no payloads for a while. Meanwhile:

- RSocket needs to know whether the peer is still responding at the protocol level.
- The OS needs to detect a TCP peer or network path that has vanished without sending FIN/RST.
- A load balancer may impose a time limit on connections transmitting no data.
- A snapshot request must return a result within a few seconds.
- A control session may expire if the user performs no actions for some duration.

These are different clocks. A connection may remain healthy while a request has timed out; a request may finish quickly even if TCP keepalive has never sent a probe; or a proxy may close a connection before the application detects the peer disconnected.

### 1.1. Three Scopes to Remember

| Mechanism | Scope | Question It Answers |
|---|---|---|
| RSocket keepalive | RSocket session/connection | Is the RSocket peer still exchanging frames and responding within protocol limits? |
| TCP keepalive | TCP connection | Is the TCP peer or link still responding to transport-layer probes? |
| Business timeout | Request, stream, or application session | Did this operation complete or remain active within the allowed business timeframe? |

RSocket keepalive and TCP keepalive are generally viewed as connection-detection mechanisms, whereas business timeouts control application behavior. All three can run simultaneously on the same connection.

## 2. How Does RSocket Keepalive Work?

After the transport is established and the RSocket session completes `SETUP`, both sides can exchange business frames. When there are no payloads, RSocket can still send connection-level `KEEPALIVE` frames to maintain activity and detect an unresponsive peer.

`KEEPALIVE` uses stream ID `0`, because it acts on the connection rather than belonging to a specific business stream. This frame can request a peer response. If the respond flag is set, the receiving peer must send a keepalive response frame per the protocol. Some implementations also use keepalive frames to carry the last received frame position when resume capability is enabled; that position serves session recovery, not business processing confirmation.

When configuring RSocket, there are typically two timing values:

- **Keepalive interval:** time between keepalive sends when the connection needs to be maintained.
- **Keepalive max lifetime:** maximum duration an endpoint accepts without receiving appropriate activity/frames from the peer before considering the connection invalid.

API names can vary across libraries, but the configuration meaning generally corresponds to sending cadence and the deadline for detecting an unresponsive peer. Specific values should be checked against the implementation and version in use.

```mermaid
sequenceDiagram
    participant C as RSocket Client
    participant S as RSocket Server
    Note over C,S: Session SETUP complete; no business payload
    C->>S: KEEPALIVE (streamId=0, respond requested)
    S-->>C: KEEPALIVE (streamId=0)
    Note over C,S: Peer responds; connection stays active
    C->>S: KEEPALIVE (next send after interval)
    S-->>C: KEEPALIVE
```

If an endpoint does not receive the required frames/activity within the lifetime limit, the implementation can close the connection and propagate errors to active streams using it. Closing the connection impacts many streams at once; it does not mean every individual request had exceeded its business deadline.

### 2.1. Keepalive Is Not a Business Heartbeat

A `KEEPALIVE` frame only shows that the peer at the protocol layer can still exchange frames. It does not prove that:

- A specific route's handler is still processing properly.
- The database or message broker is ready.
- A control command has been executed.
- The user is still active in the UI.
- A stream is emitting correct data or meeting its SLA.

For example, the server's event loop keeps sending keepalives regularly while a database query is hung. The RSocket connection may remain healthy yet the data-fetching request has exceeded its business deadline. Conversely, the server may have no payload because the device has not changed, yet keepalive still confirms the connection is alive.

## 3. At What Layer Does TCP Keepalive Operate?

TCP keepalive is a mechanism of the operating system / network stack. When enabled on a socket, the OS can send TCP probes after a connection has had no data for a period. If the peer or link does not respond after the configured number of attempts and spacing, the TCP stack can report a connection error to the application.

TCP keepalive is useful when a connection enters a half-open state: one side has disappeared or shut down abruptly while the other side has not received FIN/RST. Without application data flowing, a socket can remain in an apparently open state for a long time. TCP keepalive provides a transport-layer way to detect this.

Common OS-level parameters include:

| Parameter | Meaning |
|---|---|
| Enable/SO_KEEPALIVE | Enables TCP keepalive probes for the socket. |
| Idle time | Duration a connection has no data before the first probe. |
| Probe interval | Spacing between probes when no response is received. |
| Probe count | Number of failed probes before the TCP stack concludes the connection is dead. |

Parameter names and configuration methods depend on the operating system. Java can enable the `SO_KEEPALIVE` socket option, but idle time, interval, and probe count typically need configuration at the OS level or via platform/network-stack options supported by the runtime. Enabling `SO_KEEPALIVE` alone does not guarantee a short failure-detection deadline suitable for realtime.

### 3.1. TCP Keepalive Does Not Understand RSocket

TCP only knows bytes and connection state. It knows nothing about `REQUEST_STREAM`, `PAYLOAD`, `CANCEL`, routes, or metadata contents. A successful TCP probe does not confirm the RSocket server processed a frame; it only indicates the TCP peer/path responded at the transport layer.

Conversely, RSocket keepalive is a frame inside the transport connection. It checks exchange capability at the protocol layer. If an application runs RSocket over TCP, both TCP keepalive and RSocket keepalive can coexist. If running RSocket over WebSocket, RSocket keepalive can still be used inside RSocket frames; additionally, there is WebSocket ping/pong depending on the implementation.

### 3.2. TCP Keepalive and Network Device Timeouts

NATs, firewalls, reverse proxies, and load balancers can purge state or close idle connections based on their own timers. TCP keepalive probes may keep some NAT/firewall state alive if the device treats probes as valid traffic, but do not assume every proxy resets its idle timer on TCP ACKs. An application-layer proxy may only count WebSocket/RSocket data or HTTP as activity; actual behavior depends on the device type and configuration.

If infrastructure closes connections after a certain idle period, ensure keepalive traffic observable by that infrastructure occurs more frequently than that threshold, with enough buffer for jitter and scheduling. When you do not control the infrastructure, test along the actual deployment network path instead of relying solely on local configuration.

## 4. Business Timeouts: Limits on Requests and Sessions

Business timeouts are defined by the application according to product requirements. They can apply to a single call, a stream, or a user session.

For example:

- A snapshot request must return results within 3 seconds.
- A telemetry stream must not stay silent for more than 45 seconds if the device is expected to report data regularly.
- A control session expires after 10 minutes without user interaction.
- A firmware update command must complete in at most 20 minutes.

These limits do not mean the connection has failed. The application can cancel a timed-out request while keeping the RSocket connection open to serve other requests.

### 4.1. Request Deadline

A deadline is the final point in time by which an operation is allowed to finish. When the deadline expires, the client can stop waiting and cancel the subscription. The server should observe the cancellation and stop unnecessary work if possible. For operations with side effects, the client timing out does not prove the server did not execute the operation; an idempotency key or status-query API is needed for reconciliation.

In Reactor, `Mono.timeout` can bound the response wait time:

```java
Mono<Quote> quote = requester
    .route("quote.snapshot")
    .data(new QuoteQuery("ACME"))
    .retrieveMono(Quote.class)
    .timeout(Duration.ofSeconds(3));
```

If no signal arrives within 3 seconds, the publisher emits a timeout error and cancels the upstream subscription according to Reactor semantics. This is an application-layer deadline; it does not close the RSocket connection itself and does not replace keepalive.

### 4.2. Stream Idle Timeout

A long-lived stream may need a limit on the time between two events. In Reactor, `Flux.timeout(Duration)` applies a wait limit for the next signal; the wait timer resets after each signal. Therefore, this is usually an inter-element / idle timeout, not a cap on the stream's total lifetime.

```java
Flux<Quote> updates = requester
    .route("quote.watch.{symbol}", "ACME")
    .retrieveFlux(Quote.class)
    .timeout(Duration.ofSeconds(45));
```

The snippet above fits when the system expects the stream to emit at least one event every 45 seconds. If valid data can stay quiet longer, this timeout will produce false positives. In that case, choose a threshold based on the data cadence, or emit a dedicated business heartbeat if the client needs to know the data source's status.

If you want to cap the total lifetime of a stream, use a separate lifecycle limit, such as `take(Duration.ofMinutes(10))`, or an application-managed deadline. Do not confuse the maximum gap between two events with the total duration limit of a session.

### 4.3. Session Idle Timeout

Session idle timeout is usually based on user activity or business operations, such as no control commands for 10 minutes. It can expire even while RSocket keepalive and TCP keepalive continue operating steadily.

A session can contain multiple streams. When a business session expires, the application must decide which streams to close, which subscriptions to release, and whether the RSocket connection should remain open to serve other sessions. Do not automatically close the entire transport just because one user expired if the connection is shared across other independent interactions.

## 5. Comparing the Three Mechanisms

| Criterion | RSocket keepalive | TCP keepalive | Business timeout |
|---|---|---|---|
| Operating layer | RSocket protocol | TCP/OS network stack | Application/domain |
| Monitored unit | RSocket connection/session | TCP socket connection | Request, stream, user session, or business operation |
| Signal | `KEEPALIVE` frame | TCP probe/ACK | Timer, deadline, idle event, or domain rule |
| Understands business payload? | No | No | Possibly, depending on application logic |
| Goal | Detect unresponsive protocol peer and maintain session | Detect half-open TCP connections | Ensure operations/sessions meet product deadlines |
| When expired | RSocket connection may close; multiple streams affected | Socket may error/close | Associated request/stream/session times out or expires |
| Can run without payloads? | Yes | Yes, when socket is idle and enabled | Yes, if timer/idle rules are configured |
| Replaces other mechanisms? | No | No | No |

An example helps distinguish them: a device emits no new temperature reading for 60 seconds. If RSocket keepalive still responds and the TCP socket remains healthy, the connection is still active. However, if the SLA requires the sensor to report data every 30 seconds, the application may mark the telemetry stream stale or idle-timed-out. That is a business decision, not proof that the TCP or RSocket connection has died.

## 6. Configuring RSocket Keepalive in Java

With rsocket-java, `RSocketConnector` lets you configure the keepalive interval and maximum activity wait time. Example:

```java
import java.time.Duration;
import io.rsocket.core.RSocketConnector;
import io.rsocket.transport.netty.client.TcpClientTransport;

RSocketConnector connector = RSocketConnector.create()
    .keepAlive(
        Duration.ofSeconds(20),  // keepalive interval
        Duration.ofSeconds(90)   // keepalive max lifetime
    );

Mono<RSocket> connection = connector.connect(
    TcpClientTransport.create("localhost", 7000)
);
```

This is a client-side configuration example with TCP transport. The server must also configure keepalive appropriately via the API of its implementation. Do not copy the 20/90 second numbers straight to production without considering load balancer, firewall, and proxy timeouts and the system's failure-detection requirements.

With Spring Boot, the connector can be configured through builders/callbacks provided by the Spring Boot and Spring Messaging versions in use. Check the exact API of the project's dependency versions; library versions may differ in how `RSocketConnector` and transport options are passed.

### 6.1. Configuring TCP Keepalive Separately

TCP keepalive is a socket option. At the Java socket level, `SO_KEEPALIVE` can be enabled as follows:

```java
socket.setKeepAlive(true);
```

If the application uses Reactor Netty or another TCP transport, enable the corresponding option on the channel/socket created by the transport. Next, administrators need to check the OS or runtime values for idle time, probe interval, and probe count. How these values are set is not uniform across Linux, Windows, and container environments.

Merely enabling `SO_KEEPALIVE` without tuning OS parameters can make dead-connection detection slower than realtime requirements allow. Measure the actual time from cutting the network until the application receives a socket error.

### 6.2. Configuring Business Timeouts

Business timeouts should be placed close to the operation being protected. For example, a snapshot request has a 3-second deadline; a telemetry stream has a 45-second idle timeout; a control session has a 10-minute inactivity limit.

```java
Mono<Quote> snapshot = requester
    .route("quote.snapshot")
    .data(new QuoteQuery("ACME"))
    .retrieveMono(Quote.class)
    .timeout(Duration.ofSeconds(3));

Flux<Quote> telemetry = requester
    .route("device.telemetry.{id}", "device-42")
    .retrieveFlux(Quote.class)
    .timeout(Duration.ofSeconds(45)); // max time between events

Flux<Quote> boundedSession = telemetry
    .take(Duration.ofMinutes(10)); // max stream lifetime in this example
```

In a real application, you would not necessarily use the same `Quote` data type for device telemetry; the snippet focuses on where to place each timeout type. When combining idle timeout and max lifetime, make sure it is clear which publisher owns the lifecycle to avoid unintended subscription cancellations.

## 7. Coordinating with Proxies, Load Balancers, and Firewalls

A connection may pass through many layers: client, NAT, firewall, load balancer, reverse proxy, service mesh, and server. Each layer may have its own idle timeout or connection duration limit. If a layer closes the connection before RSocket detects it, the client may see a transport error instead of a protocol timeout error.

Map out the actual limits along the network path:

| Layer | Configuration to Check | Question to Answer |
|---|---|---|
| Client runtime | RSocket keepalive, connect timeout, request timeout | How fast does the client detect an unresponsive peer? |
| Server runtime | RSocket keepalive, connection limits, idle policy | Does the server actively close idle connections? |
| TCP/OS | `SO_KEEPALIVE`, idle, interval, probe count | How long does the TCP stack take to report an error? |
| NAT/firewall | TCP connection idle timeout | Does the device drop mappings when there is no traffic? |
| Load balancer/proxy | TCP or WebSocket idle timeout, max connection age | What traffic counts as activity? Are long-lived connections closed? |
| Application | Request deadline, stream idle timeout, session expiration | How long is an operation or session still valid? |

A practical rule is to set the RSocket keepalive interval shorter than the idle timeout of any infrastructure that could close the connection, with enough margin for jitter, CPU load, and scheduling delays. Keepalive max lifetime must be long enough not to treat normal network delay as failure, while still meeting broken-connection detection goals. TCP keepalive can serve as an additional detection layer, especially for idle TCP connections, but should not be the sole mechanism if fast detection is needed.

There is no single fixed ordering that fits every timeout type. A request deadline can be much shorter than connection lifetime; a session idle timeout can be longer than a request deadline; TCP keepalive may detect failures slower than RSocket keepalive. Choose values according to each layer's goal rather than trying to make all values equal.

### 7.1. Timing Coordination Example

Suppose infrastructure closes connections if it sees no traffic for 120 seconds. The application might pick an RSocket keepalive interval of 20 seconds and max lifetime of 90 seconds, after confirming that server/client and proxy actually pass these frames along the connection path. A snapshot request still has a 3-second deadline; a telemetry stream has a 45-second idle timeout; a user session expires after 10 minutes of inactivity.

```mermaid
flowchart TD
    A[No business payload] --> B[RSocket KEEPALIVE every 20 seconds]
    B --> C{Peer responds within 90s lifetime?}
    C -->|Yes| D[Keep connection and streams]
    C -->|No| E[Close connection, handle reconnect]
    D --> F{Telemetry has event within 45 seconds?}
    F -->|Yes| G[Stream continues]
    F -->|No| H[Mark telemetry stale/idle timeout]
    G --> I{User active within 10 minutes?}
    I -->|Yes| J[Business session continues]
    I -->|No| K[Expire session and release related streams]
```

The numbers in the example only illustrate scope separation. Before applying them, verify each hop's real idle timeout, jitter levels, background traffic, proxy policies, and SLA requirements. A keepalive frame does not necessarily reset every intermediate device's timer if the device does not treat that frame as qualifying traffic.

## 8. Distinguishing Timeouts from Reconnect and Resume

A timeout is the determination that a wait period has exceeded its limit. Reconnect is the act of recreating the transport/connection after the old connection was lost. Resume is an optional capability to continue a resumable RSocket session if the implementation, both sides, and configuration support it.

These three are related but not synonymous:

1. RSocket keepalive exceeding lifetime can cause the connection to be closed.
2. The client detects the closed connection and starts reconnecting according to its retry/backoff policy.
3. If resume is enabled and state remains available, the client can attempt to continue the session; otherwise, the application must open a new session and re-establish necessary streams.

TCP keepalive failure can also cause the socket to error and trigger the same reconnect workflow. A request's business timeout can expire while the connection remains healthy; in that case, usually only the request needs to finish, without reconnecting the entire connection.

### 8.1. Retries Must Consider Business Impact

Do not automatically resend every request after a timeout or disconnect. A command may have reached the server and executed, while the response was lost on the way back. If the client resends without an idempotency key, the operation may execute twice.

For state-changing operations, use a command ID / idempotency key, persist processing results, and provide a way to query status. For telemetry streams, the client may need to re-subscribe and use sequence numbers or event offsets to detect missing data gaps. RSocket Resume does not replace durable storage and business reconciliation policies.

### 8.2. Does Canceling a Subscription Truly Stop Work?

When Reactor times out a publisher, it cancels the upstream subscription. The RSocket runtime can translate cancellation into a stream cancellation signal. The server handler should react to cancellation by stopping work, aborting queries, or releasing subscriptions when possible.

However, cancellation cannot automatically stop a blocking task or an external system that does not support cancellation. If a handler calls a blocking API without its own timeout, the client's deadline expiring may merely stop the client from waiting while server-side work keeps running. Propagate deadlines or cancellation tokens to processing layers that support them.

## 9. Observability and Diagnostics

To tell which timeout occurred, logs and metrics must record the scope clearly. A log stating only `TimeoutException` is usually insufficient to distinguish a request deadline, a stream idle timeout, or a lost connection.

Track the following information:

- **RSocket connection:** setup timestamp, sent/received keepalives, lifetime expiration counts, connection close reason, and reconnects.
- **TCP socket:** socket state, reset/timeout errors, network-loss detection time, and OS keepalive settings.
- **Infrastructure:** proxy/load balancer idle timeouts, WebSocket close codes, connection close timestamps, and upstream reset counts.
- **Request/stream:** route, processing duration, deadline, idle gap between events, cancellation, error type, and payload count.
- **Business session:** last activity timestamp, expiration timestamp, and number of streams closed with the session.

Do not log tokens, credentials, or sensitive payloads in keepalive logs. Keepalive frames carry no business meaning; frame-count metrics should only be used to observe connection health and protocol traffic.

### 9.1. Quick Diagnostic Table

| Symptom | Possibilities to Check |
|---|---|
| Connection closes after a fixed silent interval | Proxy/load balancer/firewall idle timeout; does the RSocket keepalive interval pass through that hop? |
| RSocket reports lifetime timeout even though TCP socket has not errored | Peer is not sending/processing RSocket frames on time; event loop blocked; frames dropped or delayed. |
| TCP reports reset/timeout before RSocket lifetime | TCP peer, network, or OS detected failure first; check probes and network path. |
| Request times out while other streams keep working | Request's business deadline expired; connection may still be healthy. |
| Telemetry times out while keepalive stays normal | Data source or handler is not emitting events; check device, broker, and data SLA. |
| User gets logged out even though connection remains active | Session idle timeout or domain expiration. |
| Client retry runs command twice | Missing idempotency key or reconciliation state after timeout/reconnect. |

## 10. Testing Timeout Mechanisms

Do not only test that a connection can open and send one request. Network and business scenarios must be tested separately:

1. **No payloads but healthy connection:** pause business events while keepalive runs; verify the connection is not closed.
2. **Peer stops responding at protocol level:** simulate a hung server/client or blocked frame processing; verify RSocket lifetime timeout per configuration.
3. **TCP half-open:** sever the network link or drop the peer abruptly without FIN/RST; measure how long TCP keepalive takes to detect the failure.
4. **Proxy idle timeout:** route through a production-like load balancer/reverse proxy; verify whether keepalive frames keep the connection alive.
5. **Slow request:** make the handler respond slower than the deadline; verify client timeout and server cancellation handling.
6. **Stream with no events:** stop the telemetry source while keeping the connection; verify business idle timeout triggers independently.
7. **Session expiration:** keep the connection healthy with no user activity; verify domain session expires and releases the right streams.
8. **Reconnect and retry:** drop the connection after the server receives a command but before the client receives the response; verify idempotency and reconciliation.

In unit tests, use `StepVerifier.withVirtualTime` for Reactor timers to test timeouts without waiting in real time. Integration tests still need a real RSocket connection and an appropriate transport/proxy environment to verify protocol- and TCP-level keepalive. Do not conclude TCP keepalive works solely from a publisher unit test.

## 11. Timeout Design Checklist

Before putting a long-lived RSocket connection into production, determine:

- What are each endpoint's keepalive interval and max lifetime?
- Does the peer respond to keepalives properly per the protocol?
- Is TCP keepalive enabled; what idle, interval, and probe count does the OS use?
- What idle timeouts or max connection ages do NATs, firewalls, proxies, and load balancers have?
- Which requests have deadlines; are deadlines propagated across processing layers?
- Which streams need idle timeouts; how long can the data source legitimately stay silent?
- Based on what activity does a business session expire, and which streams must close upon expiration?
- On timeout, does the client retry; is the operation idempotent or backed by a command ID?
- Do metrics/logs distinguish connection timeout, request deadline, stream idle, and session expiration?
- Are there integration tests for flaky networks, half-open sockets, and proxy timeouts?

## 12. Conclusion

RSocket keepalive, TCP keepalive, and business timeouts all relate to time, yet they observe different layers. RSocket keepalive uses `KEEPALIVE` frames to check peer liveness at the protocol level and maintain the connection. TCP keepalive uses OS-level probes to detect half-open sockets or unresponsive peers. Business timeouts bound wait durations, silent intervals, or lifetimes of requests, streams, or sessions according to product requirements.

When implementing in Java/Spring Boot, configure and observe each timeout type independently, then verify them alongside proxies, load balancers, and the real network path. A healthy connection does not guarantee a request succeeded; an expired request does not mean the connection died; and reconnecting does not guarantee an operation was not executed. Distinguishing these three scopes properly helps realtime systems detect failures on time, avoid unnecessary connection drops, and handle retries safely.
