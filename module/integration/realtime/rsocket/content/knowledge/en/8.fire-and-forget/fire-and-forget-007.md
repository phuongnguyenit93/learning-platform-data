# Practice: Sending Sensor Data and Verifying Ingestion

Fire-and-Forget (FNF) fits when a client needs to send an event to an RSocket server without receiving a response for each send. For example, an IoT device periodically sends temperature, humidity, or battery status. The client sends the payload and continues its work; the server ingests the event to log, store, or forward it to a processing pipeline.

What must be understood clearly is that FNF provides no business receipt. Completion of the send operation on the client does not prove the server persisted the data or finished processing. This hands-on lesson builds a sensor reading ingestion flow, verifies behavior on the server side, and adds a separate verification mechanism when the business needs to know an event was ingested.

## 1. How Does FNF Work?

In RSocket, the requester sends a `REQUEST_FNF` frame containing a payload and waits for no response payload from the responder. In Spring RSocket, the client typically invokes `RSocketRequester` with `.send()`, while the server uses a handler returning `Mono<Void>`.

```text
Sensor device / Client                  RSocket Server
        |                                      |
        |------ REQUEST_FNF (sensor data) ---->|
        |                                      |  receive payload
        |                                      |  validate data
        |                                      |  store / forward
        |                                      |
        |         no business response         |
        |                                      |
        |------ REQUEST_FNF (next event) ----->|
```

FNF has these characteristics:

- A request carries one payload and creates no corresponding business response.
- The client does not wait for server processing outcomes like request-response.
- The server can still perform asynchronous work after receiving the payload.
- Errors during server processing are not returned as an FNF business response. The server must log, emit metrics, or route failed events into an internal handling mechanism.
- FNF does not on its own provide durable storage confirmation, exactly-once guarantees, or processing status querying.

In Spring, `Mono<Void>` from `.send()` represents send completion or failure on the client according to the API and transport. It is not an ACK confirming the server wrote data to a database. When a connection drops, the client may not know whether the server received the payload right before the disconnect.

## 2. Designing the Payload for Sensor Data

A sensor reading should carry a stable event identifier so logs can be correlated, status checked, and duplicate sends deduplicated. Example:

```java
public record SensorReading(
        String eventId,
        String deviceId,
        long sequence,
        long measuredAtEpochMs,
        double temperatureC,
        double humidityPercent
) {}
```

Field meanings:

| Field | Purpose |
| --- | --- |
| `eventId` | Unique ID of the reading, kept unchanged when resending the same event |
| `deviceId` | Identifier of the emitting device |
| `sequence` | Monotonically increasing per-device sequence number to detect gaps or out-of-order arrival |
| `measuredAtEpochMs` | Measurement timestamp at the device, in epoch milliseconds |
| `temperatureC` | Temperature in degrees Celsius |
| `humidityPercent` | Relative humidity, from 0 to 100 percent |

Example payload in JSON:

```json
{
  "eventId": "7e5b2c4e-1db9-4f5c-9e73-4fbb63d7e5b1",
  "deviceId": "sensor-hcm-014",
  "sequence": 1827,
  "measuredAtEpochMs": 1795348800000,
  "temperatureC": 29.4,
  "humidityPercent": 76.2
}
```

`eventId` should be generated once at the source and preserved across retries. If every retry generates a new ID, the server cannot recognize two payloads as the same event. `sequence` helps detect data gaps per device, yet does not replace event ID because a sequence may restart after a device reset or session change.

## 3. Building the Server-Side Data Ingestion Handler

Create a route to receive sensor readings. With Spring RSocket, a `@MessageMapping` method returning `Mono<Void>` matches the fire-and-forget interaction model:

```java
@Controller
public class SensorController {

    private final SensorService sensorService;

    public SensorController(SensorService sensorService) {
        this.sensorService = sensorService;
    }

    @MessageMapping("sensors.reading")
    public Mono<Void> receive(SensorReading reading) {
        return sensorService.storeIfAbsent(reading)
                .doOnSuccess(ignored -> log.info(
                        "Sensor reading stored: eventId={}, deviceId={}, sequence={}",
                        reading.eventId(), reading.deviceId(), reading.sequence()))
                .doOnError(error -> log.error(
                        "Cannot store sensor reading: eventId={}",
                        reading.eventId(), error));
    }
}
```

`storeIfAbsent` is an idempotent persistence operation: if `eventId` already exists, no second record is created. Depending on the system, this can be implemented via a unique constraint on `event_id`, an insert-if-absent statement, or a controlled upsert.

The handler should complete `Mono<Void>` after the required server-side work finishes. If it merely logs and pushes work onto an internal queue, that log only confirms the handler received and forwarded under current logic; it does not prove the final task completed. Clearly define what milestone counts as "ingested": received in memory, written to the database, or written to a durable queue.

The server must also validate input data. For example, reject an empty `eventId`, an invalid `deviceId`, `humidityPercent` outside 0–100, or non-finite numeric values. A device identifier inside the payload does not prove permission to send; authenticate the peer and verify the device belongs to the authenticated tenant or account.

## 4. Sending Sensor Readings from the Client

The client uses a route matching `@MessageMapping` on the server:

```java
public Mono<Void> sendReading(SensorReading reading) {
    return requester
            .route("sensors.reading")
            .data(reading)
            .send();
}
```

`requester` is an `RSocketRequester` configured with a data MIME type and codec compatible with the server. For example, if both sides use JSON, both must support JSON for the `SensorReading` type.

Do not call `.block()` inside the application's reactive processing flow. Return `Mono<Void>` so the calling layer decides how to subscribe, apply timeouts, and handle send errors. For example, a publisher emitting multiple readings can send sequentially:

```java
public Mono<Void> sendReadings(Flux<SensorReading> readings) {
    return readings
            .concatMap(this::sendReading)
            .then();
}
```

`concatMap` waits for the local send operation of the previous reading to finish before sending the next reading. It does not wait for the server to confirm the reading was stored. To increase throughput, you can use `flatMap(this::sendReading, concurrency)` with an appropriate concurrency limit. Avoid unbounded concurrency or unbounded queues when devices emit faster than the system can send and process.

For realtime data sources, define an overload policy: keep a bounded queue, drop oldest samples, keep only the latest sample, reduce sampling frequency, or switch to a confirmed channel. The choice depends on whether losing some samples is acceptable.

## 5. Verifying Ingestion on the Server Side

Because FNF returns no business response, verification must rely on receiver-side signals or a separate query channel. Three levels are common:

| Verification level | Evidence | Can conclude |
| --- | --- | --- |
| Handler invoked | Log or counter inside the handler | Server entered the handler |
| Durably stored | Record with `eventId` in database or durable queue | Event was saved at the defined milestone |
| Business processed | Processing state or downstream result | Business work reached the corresponding state |

### 5.1. Logging and Metrics on the Server

Logging `eventId`, `deviceId`, and storage outcome enables per-event reconciliation. Metrics can track readings received, readings stored successfully, validation errors, duplicates, and processing latency.

Do not count only client `.send()` calls and treat that as the count of events received by the server. Verification counters must sit at the handler or after the corresponding durable storage step.

### 5.2. Checking Status via a Separate Request-Response

If the client needs to know whether an event has been stored, expose a lookup route by `eventId`:

```java
public record SensorReceipt(
        String eventId,
        String status,
        long acceptedAtEpochMs
) {}

@MessageMapping("sensors.reading.status")
public Mono<SensorReceipt> status(String eventId) {
    return sensorService.findReceipt(eventId);
}
```

The client sends via FNF first, then uses a separate request-response to query status:

```java
public Mono<SensorReceipt> sendAndVerify(SensorReading reading) {
    return sendReading(reading)
            .then(Mono.defer(() -> requester
                    .route("sensors.reading.status")
                    .data(reading.eventId())
                    .retrieveMono(SensorReceipt.class)));
}
```

The snippet above illustrates a single lookup immediately after sending. In real systems, server-side persistence may finish later than the first lookup. Use bounded retries and timeouts when the receipt is not yet found, or expose a dedicated status stream. The status route must clearly distinguish "not seen yet," "received," "stored," and "processed"; never return `accepted` before reaching the durable milestone the system promises.

The status channel is an independent request-response, not an ACK sent back for the FNF interaction. If immediate, exact confirmation is required for every command, request-response is usually simpler.

### 5.3. Verifying via Persisted Storage

In integration tests or operations, you can query the database by `eventId` after sending. This directly verifies the durable storage milestone. When data is processed asynchronously, the query should wait within a finite deadline rather than assuming the record appears the instant `.send()` completes.

## 6. What FNF Does Not Confirm

Keep three events separate:

1. **Client send finished:** the `.send()` publisher completed on the client side.
2. **Server received request:** the frame arrived at the server and the handler was invoked.
3. **Server finished processing:** data was saved or business work completed.

FNF sends no response to confirm step 2 or step 3 to the client. If the connection drops during sending, the client may not know whether the server received the payload before the break. If the client retries, the server may see the same reading multiple times.

Therefore:

- Do not interpret `Mono<Void>` completion as the server writing to the database.
- Do not assume FNF provides exactly-once delivery.
- Do not retry an event with a new ID; preserve `eventId` so the server can deduplicate.
- Do not ignore errors in the server handler; record logs, emit metrics, and route errors to an appropriate retry or dead-letter mechanism.
- Do not use FNF for operations requiring an immediate decisive outcome, such as payments, critical state updates, or control commands needing confirmation.

If data loss is unacceptable, consider request-response with an ACK after durable persistence, request-channel with a custom acknowledgment protocol, or a message broker with persistence and consumer acknowledgments. The choice must reflect business durability and recovery requirements.

## 7. Retries, Deduplication, and Data Ordering

A client may encounter send errors due to closed connections, timeouts, or transport failures. When retrying, it cannot always know whether the previous attempt reached the server. The safe way to handle this is designing idempotent persistence.

For example:

- `eventId` is the unique key of a reading and remains unchanged across all retries.
- The database enforces a unique constraint on `event_id`.
- If an existing event is received, the server does not create a new record and can increment a `duplicate_event` metric.
- `sequence` increments per device to detect missing samples or out-of-order arrival.
- If strict ordering is required, the server must implement a buffer/reorder policy or reject stale sequences; never rely on completion order of concurrent FNF requests.

Retries should have bounds, backoff, and jitter. Do not retry invalid payloads or authentication errors indefinitely. For critical events, save the reading to an outbox or local durable queue before sending so processing can resume after a device restart.

## 8. Rate Regulation and Overload Handling

FNF provides no server-side demand per reading. Therefore, the client must proactively pace its send rate and the server must enforce clear resource limits.

Measures include:

- Using `concatMap` or `flatMap` with bounded concurrency to cap in-flight sends on the client.
- Bounding queue sizes and choosing an overflow policy suited to the telemetry type.
- Setting payload limits and checking sizes before encoding.
- Enforcing per-device or per-tenant rate limits on the server.
- Monitoring persistence latency, queue depth, error counts, and duplicate events.
- If RSocket leasing is enabled on the connection, the requester must honor the TTL and request count granted by the peer; leases cap initiated requests and do not confirm payload processing.

If the server must throttle rates based on current load and the client needs to know exactly when to proceed, design a feedback mechanism or switch to a suitable interaction model. Do not treat FNF as a stream with application-level backpressure.

## 9. Testing the Sensor Data Ingestion Flow

Tests must separate the client's send operation from the server's receive and storage behavior.

### 9.1. Testing the Client Send Operation

```java
StepVerifier.create(
        requester.route("sensors.reading")
                .data(reading)
                .send())
        .verifyComplete();
```

This test only verifies that the send publisher completes according to the API. It does not prove the handler ran or that the database holds the record.

### 9.2. Testing the Persistence Service

Unit test `SensorService` separately to verify that valid readings are saved, duplicate events do not create a second record, invalid data is rejected, and repository errors are recorded properly.

### 9.3. End-to-End Integration Testing

1. Start the RSocket server and connect the client over the actual transport.
2. Create a reading with a fixed `eventId`.
3. Send via the `sensors.reading` route using FNF.
4. Wait within a finite deadline and query the receipt or database by `eventId`.
5. Verify the saved data has the expected `deviceId`, `sequence`, timestamp, and measurement values.
6. Resend the same `eventId` to confirm the server creates no duplicate record.
7. Send an invalid payload or simulate a storage failure to verify server-side logs, metrics, and error handling.

An end-to-end test can await state using Awaitility or an equivalent polling mechanism. Do not use a fixed `Thread.sleep` as proof that the server finished processing; that makes tests slow and prone to flakiness.

## 10. When Should Fire-and-Forget Be Used?

FNF fits telemetry, metrics, observability events, or notifications where the client needs no per-send result and the system has a policy accepting data loss or performing separate verification.

Consider another interaction model if:

- The client must know the server persisted successfully before continuing: use request-response with an ACK after durable storage.
- The client sends a continuous data stream and needs demand-based throttling: consider request-stream or request-channel with an appropriate flow-control protocol.
- Data must survive connection losses and process restarts: use a durable queue/outbox or persistent broker.
- Each command requires a specific business outcome or error: use request-response.

## 11. Practice Checklist

- [ ] Each sensor reading has a stable `eventId` and per-device `sequence`.
- [ ] Client and server agree on route, data MIME type, and codec.
- [ ] Server validates payloads and verifies the device's permission to send.
- [ ] FNF handler returns `Mono<Void>` and completes after the defined processing milestone.
- [ ] Server writes logs/metrics at ingestion and durable storage points.
- [ ] Client understands `.send()` only confirms the client-side send, not a business ACK.
- [ ] Retries preserve `eventId`; server deduplicates via a unique key.
- [ ] Queues, concurrency, payload sizes, and rate limits are bounded.
- [ ] Integration tests verify data on the server via receipt or database.
- [ ] If ingestion guarantees are required, an appropriate ACK or durable storage mechanism is chosen.

When implementing sensor reading ingestion, define upfront which milestone counts as "ingested" and place verification evidence at that exact milestone. FNF keeps event sending lightweight without waiting for a response per payload; the reliability of the overall workflow still depends on how the server stores data, how the client retries, and how the system detects missing or duplicate events.
