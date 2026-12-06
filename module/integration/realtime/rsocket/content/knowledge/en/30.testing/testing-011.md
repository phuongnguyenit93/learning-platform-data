# Simulating Network Loss, Rejected Resume, and Server Restarts

RSocket Connection Resumption allows resuming a connection after a temporary transport interruption. This feature is useful when TCP or WebSocket drops briefly, but it is not a recovery mechanism that always succeeds. Both client and server must support resume and retain enough session state and retransmission frames.

Three scenarios must be tested separately:

1. Brief network interruption while the server stays alive and retains the session: the client can resume successfully.
2. The server no longer holds the session/token or required frame buffer: the server rejects resume.
3. The server process restarts: in-memory resume state from the old process is normally lost, so the client cannot resume the old session through the default mechanism.

A crucial principle when designing tests is distinguishing transport/session recovery from business recovery. RSocket resume can continue active interactions if protocol state remains intact; it does not automatically restore lost database transactions, background jobs, or business cursors.

## 1. Distinguishing the Three Failure Modes

| Scenario | What Happens | Expectation |
| --- | --- | --- |
| Network interruption | Connectivity is cut, yet both client and server remain running with session and frame buffers intact. | Client opens a new transport and sends RESUME; server may reply with RESUME_OK. |
| Resume rejected | Token is unrecognized, session expired, or one side lacks frames needed for replay. | Server replies with `ERROR[REJECTED_RESUME]`; client stops trying to resume that session. |
| Server restart | Old server process stops; in-memory session manager and frame store are lost. | With in-memory state, the new instance does not recognize the old session and rejects RESUME. Client must create a new connection and recover at the application layer. |

A network interruption is not the same as a server restart. During a network partition, the server can keep the session alive and continue streams once the client reconnects. When a server process is replaced, in-memory state from the old instance does not magically appear on the new instance.

## 2. How Does Connection Resumption Work?

RSocket resumption is an optional capability. The client enables resume during SETUP and sends a resume identification token. When the transport drops, the client opens a new transport connection and sends a RESUME frame instead of SETUP. The server looks up the old session by token and validates the frame positions sent, received, and buffered on both sides.

If sufficient state exists, the server replies with RESUME_OK. Both peers continue from the agreed protocol positions and can retransmit unacknowledged frames. Active streams can continue without the application issuing new requests.

~~~text
Client                                  Server
  |                                       |
  |----------- SETUP (resume token) ----->|
  |<---------- connection ready ----------|
  |                                       |
  |----------- REQUEST_STREAM ----------->|
  |<-------------- PAYLOAD ---------------|
  |<-------------- PAYLOAD ---------------|
  |                                       |
  X  TCP/WebSocket interrupted            |
  |                                       |
  |  open new transport connection        |
  |----------- RESUME (token, positions)->|
  |<---------- RESUME_OK -----------------|
  |                                       |
  |<-------------- PAYLOAD ---------------|
  |<-------------- PAYLOAD ---------------|
  |                                       |
  |     interaction continues             |
~~~

Two key frames:

| Frame | Stream ID | Meaning |
| --- | --- | --- |
| RESUME (0x0D) | 0 | Client requests resuming the old connection, carrying the token and frame positions. |
| RESUME_OK (0x0E) | 0 | Server accepts and reports the last position received from the client. |

RESUME and RESUME_OK are connection-level frames, not business request-response messages. If the server cannot continue the session, it replies with ERROR containing code `REJECTED_RESUME`.

## 3. What State Must Remain Intact for Resume to Succeed?

Resume needs more than just knowing the token. Both ends must retain the state needed to determine which frames require retransmission:

- The resume identification token from the original connection.
- Frame positions sent and received in both directions.
- Frames not yet acknowledged by the peer, still held in the retransmission buffer.
- The session and state of active streams.
- Protocol configuration and MIME types matching the initial connection.
- Session lifetime still within the allowed resume window.

The protocol uses implied positions: each peer infers positions from the sequence of exchanged frames. The client sends the last position received from the server and the earliest position it still retains. The server checks whether the frames needing replay still exist on both sides.

Resume is designed only for disconnects where both peers' state stays intact. The protocol does not assume one side can lose all state and reconstruct it solely from a token.

The resume token is an opaque identifier for a connection. Each connection's token should be unique, unpredictable, and valid only for that session's lifecycle. Do not log raw tokens or reuse an old session's token when sending a fresh SETUP.

## 4. Configuring Resume in RSocket Java

In RSocket Java, `RSocketConnector` enables resume on the client and `RSocketServer` enables resume on the server. Both sides must configure the capability. The examples below show RSocket Java 1.1.x APIs; use the version managed by your project's BOM and verify the API for that version.

Client:

~~~java
Resume clientResume = new Resume()
    .sessionDuration(Duration.ofSeconds(30))
    .retry(Retry.fixedDelay(
        20,
        Duration.ofMillis(500)
    ));

RSocketConnector connector = RSocketConnector.create()
    .keepAlive(
        Duration.ofSeconds(1),
        Duration.ofSeconds(5)
    )
    .resume(clientResume);

Mono<RSocket> connection =
    connector.connect(TcpClientTransport.create("localhost", 7000));
~~~

`sessionDuration` defines how long the session is kept resumable. `retry` on the client defines the reconnection retry policy during recovery. Keepalive detects unresponsive peers; the 1-second/5-second values in this example fit fast tests rather than production defaults.

Server:

~~~java
Resume serverResume = new Resume()
    .sessionDuration(Duration.ofSeconds(30));

CloseableChannel server = RSocketServer
    .create(socketAcceptor)
    .resume(serverResume)
    .bind(TcpServerTransport.create("localhost", 7000))
    .block();
~~~

The server must also retain sessions and frame stores for the resume duration. Do not enable resume on the client alone and expect the server to support it automatically.

### Using Spring RSocketRequester

Spring `RSocketRequester.Builder` lets you configure `RSocketConnector` directly via `rsocketConnector(...)`:

~~~java
Resume clientResume = new Resume()
    .sessionDuration(Duration.ofSeconds(30))
    .retry(Retry.fixedDelay(
        20,
        Duration.ofMillis(500)
    ));

RSocketRequester requester = RSocketRequester.builder()
    .rsocketConnector(connector -> connector
        .keepAlive(
            Duration.ofSeconds(1),
            Duration.ofSeconds(5)
        )
        .resume(clientResume)
    )
    .tcp("localhost", 7000);
~~~

The requester's connection is established on the first interaction. With Spring Boot server auto-configuration, you can customize `RSocketServer` using `RSocketServerCustomizer`:

~~~java
@Bean
RSocketServerCustomizer resumeServerCustomizer() {
    return server -> server.resume(
        new Resume().sessionDuration(Duration.ofSeconds(30))
    );
}
~~~

If the project does not use Boot auto-configuration, configure `RSocketServer` directly as shown earlier. Verify resume is active on both client and server via logs or protocol frame inspection.

## 5. Designing a Network-Controllable Test Environment

Do not rely on unplugging cables or manually toggling Wi-Fi to test. Place a TCP proxy between client and server, then programmatically inject latency, packet interruption, or socket closure.

Testcontainers provides a Toxiproxy module:

~~~xml
<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>testcontainers-toxiproxy</artifactId>
    <scope>test</scope>
</dependency>
~~~

If your project does not import the Testcontainers BOM, declare the module version matching the Testcontainers version used in the project.

Example test architecture:

~~~text
JUnit / Testcontainers
       |
       v
RSocket Client
       |
       v
Toxiproxy
       |
       v
RSocket Server Container
~~~

The client must connect to the proxy's host and port. If the client connects directly to the server, toxics added to the proxy will not affect the connection under test.

Toxiproxy can:

- Inject latency and jitter to simulate slow networks.
- Limit bandwidth.
- Block traffic in one or both directions.
- Trigger timeouts or close TCP connections.
- Restore traffic flow by removing toxics.

For resume tests, distinguish a network blackhole from a TCP reset. A blackhole blocks traffic and forces keepalive to detect a timeout; a reset closes the socket immediately. Both are useful and exercise different recovery paths.

## 6. Simulating Bidirectional Network Interruption

With Testcontainers Toxiproxy, you can block both downstream and upstream traffic with zero bandwidth:

~~~java
proxy.toxics().bandwidth(
    "cut-downstream",
    ToxicDirection.DOWNSTREAM,
    0
);

proxy.toxics().bandwidth(
    "cut-upstream",
    ToxicDirection.UPSTREAM,
    0
);
~~~

In the test, keep an active stream running and wait for the client to detect the lost connection via keepalive timeout. Then remove both toxics:

~~~java
proxy.toxics().get("cut-downstream").remove();
proxy.toxics().get("cut-upstream").remove();
~~~

With bandwidth set to 0, Toxiproxy blocks data without necessarily closing the TCP socket immediately. This simulates a blackhole. If you need the connection closed after a delay, use a timeout toxic with a duration greater than 0 or toggle the proxy via Toxiproxy's API.

Never set the test wait shorter than keepalive max lifetime. If the client needs up to 5 seconds to detect an unresponsive peer, give the test extra headroom for retry and resume.

## 7. Scenario A — Brief Network Interruption, Resume Succeeds

Goal: verify an active stream continues after connectivity returns while the server process and session state remain intact.

Setup:

1. Enable resume on both client and server.
2. Set a sufficiently long session duration, such as 30 seconds.
3. Have the client connect through Toxiproxy.
4. Open a Request-Stream with monotonically increasing sequence numbers.
5. Cut traffic in both directions briefly.
6. Wait for the client to detect disconnect and attempt RESUME.
7. Remove toxics before the session expires.
8. Verify the stream continues without creating a new SETUP session.

Sample responder:

~~~java
public record Event(long sequence, Instant createdAt) {}

@Controller
public class ResumeTestController {

    @MessageMapping("events.live")
    Flux<Event> liveEvents() {
        return Flux.interval(Duration.ofMillis(100))
            .map(sequence -> new Event(
                sequence,
                Instant.now()
            ));
    }
}
~~~

The test can use `StepVerifier` to consume several events before cutting the network, wait for recovery, and then verify subsequent events arrive:

~~~java
StepVerifier.create(
        requester.route("events.live")
            .retrieveFlux(Event.class)
    )
    .expectNextCount(3)
    .then(() -> cutNetwork(proxy))
    .thenAwait(Duration.ofSeconds(7))
    .then(() -> restoreNetwork(proxy))
    .expectNextCount(5)
    .thenCancel()
    .verify(Duration.ofSeconds(20));
~~~

`cutNetwork` and `restoreNetwork` are test helpers wrapping Toxiproxy. Timings in this example must be tuned to match your configured keepalive, retry, and session duration.

Required assertions:

- The server process did not restart during the test.
- The client observed one transport loss.
- The client sent RESUME after opening a new transport.
- The server accepted and replied with RESUME_OK.
- The active interaction resumed.
- The client did not issue a fresh SETUP for the same interaction.
- No event sequences are missing within the frame range guaranteed for retransmission by resume.

Do not verify only that a brand-new request succeeds after removing the toxic. That could happen via a fresh SETUP reconnect rather than resuming the old session. Inspect frames, session IDs, or logs/interceptors to tell the difference.

## 8. Scenario B — Resume Is Rejected

The server may reject RESUME when:

- The resume token is unrecognized.
- The session retention duration has expired.
- The server no longer holds the frames needing retransmission.
- The frame positions requested by the client are invalid.
- The server does not support resumption.
- Other conditions prevent the server from continuing the session.

A repeatable way to test this is creating a session and waiting longer than `sessionDuration` before the client attempts to resume. Another is starting a fresh test server with resume enabled that has no session state for the old token.

~~~text
Client                                  Server
  |                                       |
  |----------- SETUP (token T-1) -------->|
  |<---------- connection ready ----------|
  |                                       |
  X transport disconnected                |
  |                                       |
  |----------- RESUME (token T-1) ------->|
  |                                       | token/session gone
  |<---------- ERROR[REJECTED_RESUME] ----|
  |                                       |
  |  stop resuming session T-1            |
  |                                       |
  |----------- new SETUP (token T-2) ---->|
  |<---------- connection ready ----------|
~~~

Per the protocol, upon receiving `ERROR[REJECTED_RESUME]`, the client MUST NOT attempt to resume that session again. The client must terminate the old resume path. If the application wants to keep working, it must establish a new connection via SETUP and recover at the application layer.

Do not confuse these two errors:

| Error | Timing | Meaning |
| --- | --- | --- |
| `REJECTED_SETUP` | During initial connection creation when SETUP requests resume and the server rejects the setup config. | Server refused a setup requesting resume. |
| `REJECTED_RESUME` | Client had an earlier session and sent RESUME after transport drop. | Server cannot continue the old session. |

## 9. Scenario C — Server Restart

This scenario commonly surprises resume tests if relying only on default settings:

1. Client and server establish a connection with resume enabled.
2. Server stores the session manager and frame store in process memory.
3. Client opens an active stream.
4. Server process stops or container restarts.
5. Client detects the transport failure and attempts to reconnect.
6. The new server instance receives RESUME yet lacks the old process's session/token/frame state.
7. The server replies with `ERROR[REJECTED_RESUME]`.

RSocket Java provides `InMemoryResumableFramesStore` and session manager classes in package `io.rsocket.resume`. State in RAM does not survive a JVM/process shutdown. Enabling `.resume(...)` does not persist sessions to a database or replicate them across instances.

Diagram:

~~~text
Client                  Server instance A
  |                            |
  |------ SETUP token T ------>|
  |<----- session active ------|
  |------ REQUEST_STREAM ----->|
  |<--------- PAYLOAD ----------|
  |                            |
  |                    process crash
  |                            X
  |                            |
  |                 Server instance B
  |                            |
  |------ RESUME token T ----->|
  |                            | token T does not exist
  |<-- ERROR[REJECTED_RESUME] -|
  |                            |
  |------ new SETUP ---------->|
  |<----- new session ---------|
~~~

### Setting Up a Server Restart Test

Place the server behind Toxiproxy while keeping the upstream address/port stable. The test must be able to:

- Stop server A's container or process.
- Start server B's process on the same endpoint.
- Keep the client process and client-side resume state running.
- Wait for the client to send RESUME to server B.
- Verify server B rejects session A's token.

If the test starts a new server with a fresh `Resume` instance, its in-memory session store is empty. That is the exact condition needed to prove old-instance state does not automatically transfer to a new instance.

### What Happens After Rejection?

The client must never resend RESUME with the old token. The application should:

1. Record that the old session is lost.
2. Open a new RSocket connection with SETUP.
3. Re-authenticate and re-establish required metadata.
4. Re-create the request stream or channel.
5. Use a business cursor/sequence to resume from the last durably processed position.
6. Use idempotency keys on commands with side effects to prevent duplicate execution.

Example cursor query:

~~~java
public record SubscribeEvents(
    UUID aggregateId,
    long afterSequence
) {}

Flux<Event> resumeAtApplicationLevel(
        RSocketRequester requester,
        UUID aggregateId,
        long lastProcessedSequence) {

    return requester
        .route("events.from-sequence")
        .data(new SubscribeEvents(
            aggregateId,
            lastProcessedSequence
        ))
        .retrieveFlux(Event.class);
}
~~~

This is application-level replay. It opens a new interaction and replays events from a business cursor rather than using the RSocket RESUME protocol.

## 10. Why Does Server Restart Differ from Network Interruption?

RSocket resume is designed for transport failures while both peers' state stays intact. A server restart can wipe out:

- Resume tokens and token-to-session mappings.
- Frame retransmission buffers.
- Implied positions.
- Active streams and data-source subscriptions.
- Connection context and session-bound resources.

Even with a durable frame buffer, the application still has to restore stream and responder execution state. A `Flux.interval` running inside the old JVM cannot magically resume inside a new JVM just by replaying frames.

Supporting resume across process restarts requires advanced design: session state, token mappings, frame stores, positions, and responder/stream reconstruction must all be persisted or rebuilt consistently. Neither RSocket Java nor Spring Boot provides that out of the box.

With multiple replicas, sticky routing can return a client to the same instance after a network blip. However, sticky routing cannot save the session if that instance restarts or disappears. If a client routes to a different replica, that replica must also share the resume state to accept the token.

## 11. Distinguishing Resume from Reconnect

RSocket Java has two separate mechanisms:

| Mechanism | Behavior | Resumes Active Interactions? |
| --- | --- | --- |
| Resume | Restores the old session using a token and frame positions. | Potentially yes, if both sides retained state and the server accepts. |
| Reconnect | Creates a brand-new connection after the old connection drops. | Does not automatically restore old streams; the application must resend needed requests. |

`RSocketConnector.resume(Resume)` and `reconnect(Retry)` are mutually exclusive options in RSocket Java. With resume enabled, the connector retains frame state for retransmission; reconnect is simpler and avoids retaining a retransmission buffer for old sessions.

Do not mistake retrying a request after reconnect for resume. If an earlier request had side effects, retrying can execute the business action a second time. Use an idempotency key or query operation state before resending.

## 12. Resume Does Not Guarantee Business Exactly-Once Execution

Resume maintains protocol continuity by frame positions within the bounds of retained state. It does not guarantee a business operation runs exactly once.

Example:

1. Client sends a payment command.
2. Server receives the frame and invokes the payment service.
3. Payment service commits the transaction.
4. Connection drops before the client receives the response.
5. Frames retransmit after resume or the client retries the command on a new connection.

If the handler is not idempotent, the payment could execute twice. Therefore:

- Every command with side effects should carry a stable idempotency key.
- Consumers should record processed keys in the same transaction as the business update.
- Responses should return the prior execution's result when the key already exists.
- For event streams, use event IDs/sequences to deduplicate.
- For long-running jobs, persist job state and cursors in a database.

RSocket resume and idempotency solve different problems: one preserves protocol continuity, while the other protects business semantics under retries or replays.

## 13. Testing Session Expiry and Frame Buffers

Beyond server restarts, actively force sessions to become non-resumable:

| Condition | How to Trigger | Expected Result |
| --- | --- | --- |
| Session expired | Wait longer than `sessionDuration` before reconnecting. | Server no longer holds the session and rejects RESUME. |
| Non-existent token | Send RESUME with a token unknown to the session manager in a protocol/custom harness test. | `ERROR[REJECTED_RESUME]`. |
| Discontinuous frame buffer | Lower retention limits or force needed replay positions out of the store. | Server rejects because it cannot replay all required frames. |
| Server lacks resume support | Connect to a test server receiving RESUME without the capability enabled. | `ERROR[REJECTED_RESUME]`. |
| Client restart | Stop the client JVM and start a fresh client process lacking the old token/frame state. | Client sends a fresh SETUP; it cannot resume the old session from application config alone. |

Do not hand-craft protocol frames in routine business tests. For malformed tokens or implied positions, use low-level protocol tests only when verifying parsers and error codes. Most integration tests can rely on session expiry or starting a fresh server instance to create realistic rejection scenarios.

## 14. Test Matrix

A thorough test suite should verify both frame-level outcomes and application-level behavior:

| Test Case | Network/Server Action | Protocol Expectation | Application Expectation |
| --- | --- | --- | --- |
| Resume succeeds | Short network cut, server stays alive | `RESUME` → `RESUME_OK` | Existing stream continues. |
| Slow network | Inject latency/jitter | Connection stays alive or times out per threshold | Do not issue duplicate requests just because responses are slow. |
| Session expired | Wait past session duration | `REJECTED_RESUME` | Open new connection and resubscribe using cursor. |
| Server restart | Stop A, start B with fresh state | `REJECTED_RESUME` | Do not assume existing streams continue automatically. |
| Client restart | Stop and start a new client process | Fresh `SETUP` | Recover from application cursor. |
| Frame buffer depleted | Prevent full frame replay | `REJECTED_RESUME` | Application fallback runs. |
| Resume retries exhausted | Keep network broken past retry policy | Resume flow fails | Surface unavailable state, do not loop forever. |
| Side effect with lost response | Let server commit, then drop response | Session may replay frames/requests | Idempotency prevents double business execution. |
| Multiple concurrent streams | Open multiple interactions before cutting network | Streams recover within the session | Events never mix across streams. |

## 15. Observing Protocol Frames and Logs

During tests, make sure you can observe:

- When transport disconnect is detected.
- When reconnect/resume starts.
- Whether RESUME was sent or the client switched to a new connection.
- Whether the server returned `RESUME_OK` or `ERROR[REJECTED_RESUME]`.
- Resume tokens logged as hashes or shortened IDs, never raw tokens.
- Session duration and elapsed time from disconnect to resume.
- Number of frames queued in the retransmission buffer.
- Count of recovered interactions vs. recreated interactions.
- Count of application-level replays/resubscribes.

Never log sensitive payloads or raw resume tokens. In tests, you can enable protocol interceptors or RSocket Java wire logging at an appropriate level. Wire logging should be disabled or masked before production.

Suggested metrics:

| Metric | Meaning |
| --- | --- |
| `rsocket_resume_attempts_total` | Total client resume attempts. |
| `rsocket_resume_success_total` | Number of resumes accepted by server. |
| `rsocket_resume_rejected_total` | Number of `REJECTED_RESUME` responses received. |
| `rsocket_resume_duration` | Time from disconnect until interactions resume. |
| `rsocket_resume_buffer_bytes` | Frame bytes retained for retransmission. |
| `rsocket_transport_disconnects_total` | Total transport disconnections. |
| `rsocket_application_resubscribe_total` | Number of times streams had to be recreated at the application layer. |

Keep metric label cardinality low. Never use resume tokens, session IDs, or user IDs as metric labels.

## 16. Common Mistakes

| Symptom | Possible Cause | Fix |
| --- | --- | --- |
| Client never sends RESUME | `.resume(...)` not enabled or connector misconfigured. | Check `rsocketConnector` and connector logs. |
| Server returns `REJECTED_SETUP` on connect | Client requested resume while server lacks the capability. | Enable resume on the server or stop requesting resume in SETUP. |
| Server returns `REJECTED_RESUME` after restart | New instance lacks old session/token/frame state. | Use a new SETUP and application-level resubscribe. |
| Resume fails after a long outage | Session duration expired. | Tune session duration and retry window to match SLA. |
| Resume rejected under high load | Frame buffer could not retain the needed frame range or memory cap is too low. | Size buffers, retention, and producer/consumer rates. |
| Client retries RESUME endlessly after `REJECTED_RESUME` | Failure to distinguish rejection from transient transport errors. | Stop resuming the old session; create a new connection per policy. |
| Stream resumes yet business work duplicates | Retried/replayed non-idempotent side effect. | Add idempotency keys, outbox/inbox, or event sequences. |
| Client hits a different replica and gets rejected | Session state lives only on the original replica. | Use sticky routing for session lifetime or design shared/durable session state. |
| Test never sees a disconnect | Client connects directly to server, bypassing proxy, or wait is too short. | Ensure client routes through Toxiproxy and wait past keepalive timeout. |

## 17. Implementation and Testing Checklist

- [ ] Resume is enabled on both client and server.
- [ ] Session duration exceeds expected network outage windows.
- [ ] Keepalive is configured to detect disconnects within SLA.
- [ ] Client retry attempts and recovery time are bounded.
- [ ] Frame buffer size and memory usage are measured with multiple active streams.
- [ ] Toxiproxy/Testcontainers simulates latency, blackholes, and TCP closes.
- [ ] `RESUME_OK` is tested while the server keeps the session alive.
- [ ] `REJECTED_RESUME` is tested when token, session, or frame buffer is gone.
- [ ] Server process restart is tested to verify in-memory state is lost.
- [ ] Client restart is tested to verify client token/frame state is not magically restored.
- [ ] After `REJECTED_RESUME`, the old session is abandoned and a new SETUP is created.
- [ ] Cursors, event IDs, and idempotency keys handle business recovery.
- [ ] Protocol outcomes, recovery durations, and resubscribe counts are recorded.

## 18. Key Takeaways

- RSocket resume is an optional, optimistic capability; it does not guarantee recovery across every outage.
- The client sends RESUME using the initial SETUP token; the server replies with `RESUME_OK` if state and frame positions remain sufficient.
- Resume requires both client and server to retain session state and frame buffers across the outage.
- After `ERROR[REJECTED_RESUME]`, the client must not try resuming that session again.
- `REJECTED_SETUP` happens when initial setup asks for resume and the server refuses; `REJECTED_RESUME` happens when restoring an existing session fails.
- Short network interruptions can resume successfully if the server process and session state remain intact.
- Server restarts usually wipe in-memory session managers and frame stores; new instances do not automatically know old tokens.
- RSocket Java offers `RSocketConnector.resume(...)` on the client and `RSocketServer.resume(...)` on the server; Spring lets you configure the connector through `RSocketRequester.Builder`.
- Reconnect opens a new connection, whereas resume attempts to continue the old session and interactions.
- Resume does not provide business exactly-once semantics; commands with side effects still require idempotency.
- Once resume is rejected, issue a fresh SETUP and restore streams from an application-level cursor/sequence.

## References

- [RSocket Protocol — Resuming Operation, RESUME and RESUME_OK](https://rsocket.io/about/protocol/)
- [RSocket Java — RSocketConnector API](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/core/RSocketConnector.html)
- [RSocket Java — RSocketServer API](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/core/RSocketServer.html)
- [RSocket Java — Resume State and Frame Store](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/resume/package-summary.html)
- [Spring Framework — RSocketRequester Advanced Configuration](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [Testcontainers — Toxiproxy Module](https://java.testcontainers.org/modules/toxiproxy/)
