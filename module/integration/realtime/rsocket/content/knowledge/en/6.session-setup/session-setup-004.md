# KEEPALIVE Interval and Connection Maximum Lifetime

RSocket runs over a connection-oriented transport such as TCP or WebSocket. A connection may still appear alive at the application layer while the underlying link has dropped, a device has switched networks, or a proxy has evicted an idle connection. If no application data is sent for an extended period, both sides may fail to notice immediately that the peer has lost connectivity.

RSocket addresses connection health checking with the **KEEPALIVE frame**. During session setup, the client sends two parameters in SETUP: the interval between KEEPALIVE frames and the maximum duration the client waits for a server response before considering the server inactive. Choosing these two values directly affects how fast failed connections are detected, network load, mobile battery consumption, and stability when network latency fluctuates.

## 1. What Does KEEPALIVE Check?

KEEPALIVE is an RSocket protocol-layer frame used to confirm a connection can still exchange frames with the peer. It is not a business request and does not belong to any individual stream.

Key characteristics:

- KEEPALIVE always uses **Stream ID = 0**, because it applies to the entire connection.
- The client must send KEEPALIVE periodically with flag **R (Respond) = 1**.
- Upon receiving a KEEPALIVE with `R = 1`, the peer must send back a KEEPALIVE with `R = 0` and echo the received data.
- The server may proactively send a KEEPALIVE with `R = 1` when required by the application; a client receiving it must also respond according to the rule above.
- Receiving KEEPALIVE from the client informs the server the client is still active; receiving KEEPALIVE from the server informs the client the server is still active.

Both sides can use KEEPALIVE to detect dead links. However, per the specification, the client is the party required to send proactively on a periodic basis. The server may send proactively per application needs, and any peer receiving a frame with `R = 1` must respond.

## 2. Two Parameters in SETUP

The client passes two parameters in the SETUP frame (Stream ID equal to `0`):

| Parameter | Meaning | Units and Constraints |
|---|---|---|
| `Time Between KEEPALIVE Frames` | Duration the client expects between two periodic KEEPALIVE sends. | Milliseconds, 31-bit unsigned integer, MUST be greater than `0`. |
| `Max Lifetime` | Duration the client allows the server not to respond to KEEPALIVE before considering the server dead or unreachable. | Milliseconds, 31-bit unsigned integer, MUST be greater than `0`. |

Both values are encoded in SETUP as 31-bit integers. The maximum representable range is `2^31 - 1` milliseconds. These are session parameters announced by the client at connection establishment, not configuration values for individual requests or streams.

### 2.1. Time Between KEEPALIVE Frames

This parameter is the client's KEEPALIVE sending period. For example, if set to `20,000 ms`, the client will send KEEPALIVE periodically at approximately 20-second intervals.

A short interval helps peers detect lost connections sooner, while generating more frequent check traffic. A long interval reduces frame count and power consumption, but slows failure detection. The interval must match the network type, device, and idle duration permitted by proxies or load balancers.

The specification provides reference benchmarks by connection type: around `500 ms` may be reasonable for server-to-server connections; for mobile-device-to-server connections, the sending interval is typically greater than `30,000 ms`. These are context-oriented examples, not mandatory values for every system.

### 2.2. Max Lifetime

Max Lifetime is the response wait limit the client uses to evaluate the server. When the client sends KEEPALIVE with `R = 1`, the server must respond with KEEPALIVE `R = 0`. If the server does not respond within Max Lifetime, the client may conclude the peer has lost connectivity.

This is the client-evaluating-server wait limit described in SETUP. If the server needs a separate timeout policy to detect a client that stops sending KEEPALIVE, the server-side implementation or application must manage that policy; do not assume Max Lifetime in SETUP is automatically a symmetric timeout for the server.

This value must be wide enough to tolerate multiple delayed or lost KEEPALIVE frames, sudden network latency spikes, scheduler pauses, and runtime pauses. If set too short, the client may falsely mark a healthy connection as failed. If set too long, the application has to wait a long time to realize the server is gone.

Max Lifetime is not the maximum lifetime of a TCP socket, not the deadline of a stream, nor the session lifetime when using Resume. It is the KEEPALIVE response wait threshold the client uses for detecting an inactive peer.

## 3. KEEPALIVE Exchange Sequence

A normal connection has the following general sequence:

```text
Client                                      Server
  |                                            |
  |--------------- SETUP --------------------->|
  |       interval, maxLifetime, MIME types    |
  |                                            |
  |<-------------- SETUP response -------------|
  |                                            |
  |---- KEEPALIVE (R=1, data=D) --------------->|
  |                                            |
  |<--- KEEPALIVE (R=0, data=D) ---------------|
  |                                            |
  |       ... wait until next interval ...     |
  |                                            |
  |---- KEEPALIVE (R=1, data=E) --------------->|
  |                                            |
  |<--- KEEPALIVE (R=0, data=E) ---------------|
  |                                            |
```

The data-echo rule helps the sender match responses with emitted KEEPALIVE frames. The responding peer must preserve the received data intact. The response frame has `R = 0`, so it does not trigger another round of responses.

If the server proactively sends KEEPALIVE with `R = 1`, the client must also return KEEPALIVE `R = 0` and echo the data. This allows the server to proactively check on the client when the application needs to, even though the periodic sending interval in SETUP is the client's responsibility.

### 3.1. Fields in the KEEPALIVE Frame

KEEPALIVE has Frame Type `0x03` and Stream ID equal to `0`. Its content comprises:

- `R` (Respond) flag: whether the peer is requested to respond with KEEPALIVE.
- `Last Received Position`: the most recently received position, usable in the Resume mechanism. If the implementation does not support the position field, set it to `0`.
- `Data`: optional data echoed back by the peer in the response frame.

`Last Received Position` tracks transmission progress when resumability is enabled. It is not a business request sequence number and does not replace the `R` flag or the two timing parameters in SETUP.

## 4. Choosing Interval and Max Lifetime

The two parameters answer two different questions: interval determines the signal-sending frequency; max lifetime determines the wait time before concluding a peer is unresponsive. In operation, max lifetime generally must be greater than interval and large enough to accommodate several delayed or missed cycles.

For example, an internal client-to-server connection might start with a 20-second interval and a 90-second max lifetime. With these two values, the client emits KEEPALIVE roughly every 20 seconds and has a maximum wait of about 90 seconds for a server response before considering the connection inactive. Measure in practice to tune for RTT, jitter, JVM pause durations, and infrastructure timeout policies.

| Context | Interval Selection Guidance | Max Lifetime Considerations |
|---|---|---|
| Server-to-server on a stable network | Can be short; the spec notes 500 ms as a reasonable benchmark. | Account for RTT, load, and possible scheduler delays; avoid false timeouts. |
| Mobile-to-server | Typically longer than 30 seconds per spec examples. | Allow for latency and device network switches or brief sleep; balance against failure detection time. |
| Through proxy/load balancer with idle timeout | Choose an interval shorter than the infrastructure idle threshold with a safety margin. | Large enough to absorb jitter, without exceeding the application's failure detection target. |
| Low-traffic connection needing fast peer-loss detection | Keep interval steady according to failure detection needs. | Set based on the failure wait time acceptable to the product. |

No single pair of values fits every application. Before choosing, investigate the idle timeouts of load balancers, reverse proxies, NATs, and firewalls along the path. If the interval exceeds the idle duration allowed by infrastructure, the transport may be closed before RSocket can send the next KEEPALIVE.

## 5. Java Configuration Example

With RSocket Java, the client can configure the two parameters via `RSocketConnector.keepAlive(interval, maxLifeTime)`. The example below chooses a 20-second interval and a 90-second wait threshold:

```java
import java.time.Duration;
import org.springframework.messaging.rsocket.RSocketRequester;

RSocketRequester requester = RSocketRequester.builder()
    .rsocketConnector(connector -> connector.keepAlive(
        Duration.ofSeconds(20),
        Duration.ofSeconds(90)
    ))
    .tcp("localhost", 7000);
```

`RSocketRequester.Builder.rsocketConnector(...)` lets you customize the underlying `RSocketConnector`. `keepAlive` takes two `Duration` arguments in order: sending interval and maximum wait time for peer response. These two values are placed in SETUP when the client opens a connection. The example uses TCP; for WebSocket, you can replace `.tcp("localhost", 7000)` with `.websocket(uri)`, while the RSocket-layer KEEPALIVE principles remain the same.

In RSocket Java, the defaults on `RSocketConnector` are a 20-second interval and a 90-second max lifetime. These are defaults of the Java implementation, not mandatory defaults of the protocol specification. Check the library version in use and configure explicitly if the application has specific operational requirements.

## 6. Timeout, Connection Closing, and Recovery

When no response is received within Max Lifetime, the client can consider the server inactive. The application typically needs to handle what follows, for example:

1. Mark the current connection unavailable and stop sending new requests over it.
2. Record the cause, timestamp of the last KEEPALIVE, and timeout duration for observability.
3. Close or dispose of the connection per implementation behavior.
4. If application policy permits, create a new connection and repeat the session setup step.
5. If using Resume, attempt to restore the session per Resume configuration and retained state; if unable to resume, the application needs a strategy for creating a new connection and recovering business state.

KEEPALIVE only detects an unresponsive peer or link. It does not define business request retries, does not guarantee an operation was not processed, and does not automatically recover streams after a connection drop. For state-mutating requests, design idempotency keys or status-query mechanisms to avoid duplicate execution when the client does not know how far the server processed.

The specification also distinguishes detecting a dead transport from deciding to close due to idleness: missing KEEPALIVE can help detect half-open TCP or dead WebSocket connections, but the policy for closing idle connections belongs to the application. Request keepalive and timeout semantics are also the responsibility of the application/implementation. Thus, do not treat KEEPALIVE as a complete lifecycle management policy.

## 7. Common Configuration Mistakes

- **Interval too long relative to infrastructure idle timeout:** proxies or NATs may close the connection before the next KEEPALIVE frame is sent.
- **Interval too short:** creates excessive control frames, increasing CPU and network load; on mobile devices, also increases battery drain.
- **Max Lifetime too close to interval:** minor jitter or a JVM pause can trigger false timeouts.
- **Max Lifetime too large:** slow dead-connection detection, causing new requests to be sent over an unusable connection.
- **Confusing Max Lifetime with session lifetime:** Resume can maintain a session across multiple transport connections; Max Lifetime is solely the KEEPALIVE response wait threshold from SETUP.
- **Assuming KEEPALIVE confirms business processing:** KEEPALIVE only checks connectivity. It does not confirm a request has been processed or data has been committed.
- **Responding to KEEPALIVE with `R = 1`:** the receiving peer must reply with `R = 0`; if both sides keep requesting responses, an unnecessary ping-pong loop can occur.

## 8. Testing and Observability

Test the following scenarios on the exact transport the application deploys:

1. Normal connection: client sends periodic KEEPALIVE and server responds properly with `R = 0`, echoing data.
2. Server proactively sends KEEPALIVE: client responds properly once and does not create a continuous response loop.
3. Server unresponsive: client detects exceeding Max Lifetime according to implementation behavior.
4. Packet loss or latency spikes: confirm configuration does not generate false timeouts within expected jitter bounds.
5. Idle connection through proxy/NAT: confirm interval is short enough to keep the connection alive under infrastructure policy.
6. Mobile network switching from Wi-Fi to cellular or device briefly sleeping: verify failure detection, reconnect, and Resume if enabled.
7. Value `0` or exceeding the 31-bit field range: confirm configuration is rejected or validated before constructing SETUP.

In production, monitor sent/received KEEPALIVE counts, last-received timestamp, timeout counts, reconnect counts, reconnection duration, and transport close reasons. These metrics help distinguish an overloaded server, unstable network, and overly sensitive timeout configuration.

## 9. Conclusion

`Time Between KEEPALIVE Frames` defines the client's period for sending connection-check signals; `Max Lifetime` defines how long the client waits for a server response before considering the peer inactive. The client sends periodic KEEPALIVE with `R = 1`, and the peer replies with `R = 0` and echoes data. Choose the interval based on network type and infrastructure idle timeouts, choose max lifetime large enough to tolerate multiple delays or lost responses, and test alongside the application's reconnect/Resume policy.

References:

- [RSocket Protocol – SETUP Frame and KEEPALIVE Frame](https://rsocket.io/about/protocol/)
- [RSocket Java – RSocketConnector](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/core/RSocketConnector.html)
- [Spring Framework – RSocketRequester and RSocketConnector configuration](https://docs.spring.io/spring-framework/reference/rsocket.html)
