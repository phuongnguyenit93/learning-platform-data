# Finalizing Flow Diagrams, Data Contracts, and System Acceptance Criteria

In this capstone lab, you finalize the design for a real-time factory equipment monitoring and control system. The design must show how data flows from devices to backend services and dashboards, which contract each RSocket interaction uses, how data is authenticated, persisted, and replayed, and which tests prove the system meets requirements.

The deliverable is more than an architecture diagram. An implementable design must connect four pillars: **data flows**, **request/response/event contracts**, **operational failure rules**, and **measurable acceptance criteria**. Every arrow in a diagram must specify its producer, consumer, route, schema, delivery semantics, and observability.

## 1. Project Context: Factory Live Monitor

A factory operates CNC machines, conveyors, and robots. Each machine emits telemetry such as temperature, speed, vibration, and operating state. Operators monitor real-time dashboards, issue confirmed control commands, and review events that occurred while a device or browser was offline.

The system uses Java, Spring Boot, and RSocket over TCP or WebSocket. The project must demonstrate all four interaction models:

- **Request-response** for device registration, sending commands, and receiving explicit acceptance outcomes.
- **Fire-and-forget** for heartbeats or best-effort signals that can be lost without corrupting business state.
- **Request-stream** for dashboards receiving machine status and events in real time.
- **Request-channel** for devices sending telemetry batches upstream while receiving ACKs and commands from the server.

The system must remain operational when a client reconnects, a consumer processes slowly, or a downstream dependency fails temporarily. Data needing replay must be durably stored; an RSocket connection must never be treated as a message queue.

### 1.1 Roles and Needs

| Role | Need | Must Never Happen |
|---|---|---|
| Device Agent | Send telemetry and heartbeats; receive commands and report execution results | Retries duplicating telemetry records or commands |
| Operator Dashboard | View latest status, history, and alerts; send commands | Silent event loss during reconnects |
| Device Gateway | Manage device sessions, authenticate, throttle, and ingest batches | One faulty device exhausting gateway resources |
| Dashboard Gateway | Serve browsers via WebSocket, authorize per machine/factory | Users reading or controlling out-of-scope machines |
| Domain Services | Manage machine states, commands, events, and business rules | Sending ACK before persisting per committed semantics |
| Operations Team | Monitor connections, latency, backlogs, errors, and resources | Inability to pinpoint failing layer or missing runbooks |

### 1.2 Scope and Design Assumptions

To make acceptance testable, agree on the following baseline assumptions. When adapting to another environment, record substitute values and rationales.

| Attribute | Lab Assumption |
|---|---|
| Active devices | 100 simulated devices concurrently |
| Telemetry rate | Average 10 samples/sec/device |
| Dashboards | 20 concurrent operator sessions |
| Telemetry batch | Up to 50 events or 200 ms, whichever comes first |
| Batch payload | Up to 256 KiB after encoding |
| Retained history | Last 24 hours in the lab event store |
| Telemetry-to-dashboard latency | p95 ≤ 1 second under target load |
| Command acceptance ACK time | p95 ≤ 300 ms, excluding physical machine execution |
| Recoverability | Clients reconnect and resume from committed cursor/sequence |

These figures are **sample acceptance targets**, not default limits of RSocket or Spring Boot. Record hardware specs, instance counts, JVM versions, transports, and test datasets in the results report.

## 2. Deliverables to Complete

The team must submit a consistent design package. Do not let diagrams, routes, and DTOs describe three contradictory systems.

| Code | Deliverable | Minimum Contents |
|---|---|---|
| D1 | Architecture diagram | Clients, both transport endpoints, services, database, outbox, broker, and consumers |
| D2 | Flow/sequence diagrams | Registration, telemetry, heartbeat, commands, dashboard streams, and reconnects |
| D3 | Route catalog | Route names, interaction models, requester/responder, auth, and response semantics |
| D4 | Data contract | Envelope, DTOs, fields, types, units, versions, and sample payloads |
| D5 | Error contract | Business errors, protocol errors, retryability, idempotency, and status lookup |
| D6 | Security/flow-control design | TLS, principals, metadata, permissions, payload limits, demand, and concurrency |
| D7 | Acceptance matrix | Preconditions, actions, expected outcomes, and measurable evidence |
| D8 | Test/operations plan | Unit, integration, contract, load, fault injection, metrics, and runbooks |

Each deliverable must have an owner and trace to corresponding acceptance criteria. For example, D4 must be verified by automated contract tests rather than manual inspection alone.

## 3. Reference Architecture Diagram

The sample design separates the device TCP endpoint and browser WebSocket endpoint into two dedicated Spring Boot gateway processes. This clarifies transports, ports, and TLS settings for each side; do not assume a single auto-configured RSocket server can simultaneously bind both TCP and WebSocket.

```mermaid
flowchart LR
    DEV[Device Agents] <-->|RSocket TCP + TLS :7000| DG[Device Gateway<br/>Spring Boot]
    WEB[Operator Browser] <-->|RSocket WebSocket + TLS<br/>HTTPS :8443 /rsocket| WG[Dashboard Gateway<br/>Spring Boot WebFlux]
    DG --> APP[Domain Application Services]
    WG --> APP
    APP --> DB[(PostgreSQL<br/>machines / commands / events / outbox)]
    DB --> RELAY[Outbox Relay]
    RELAY --> BROKER[(Message Broker)]
    BROKER --> DG
    BROKER --> WG
    BROKER --> ANA[Analytics Consumer]
    BROKER --> NOTI[Notification Consumer]
    BROKER --> PROJ[Read Model / Projection]
    PROJ --> DB
```

Both gateways share domain contracts and application services, and can deploy from the same codebase with distinct transport configs. If consolidating into one process, the team must demonstrate custom server binding and lifecycle management for both transports rather than listing two `transport` values under one property.

### 3.1 Component Responsibilities

| Component | Responsibility | Owned Data |
|---|---|---|
| Device Agent | Connects over TCP/TLS, sends batches, receives commands, retries idempotently | Local sequences, un-ACKed events, device credentials |
| Device Gateway | Authenticates devices, manages request-channels, enforces limits, validates sequences | Ephemeral session state, not canonical history |
| Dashboard Gateway | WebSocket/TLS, authenticates operators, authorizes routes and streams | Per-browser-session subscriptions |
| Domain Services | Checks permissions, persists telemetry, updates machine state, manages commands | Business rules and canonical state |
| PostgreSQL | Stores machine state, events, idempotency/inbox, commands, and outbox | Application's durable source of truth |
| Outbox Relay | Publishes committed events to the broker, retries publishing | Broker delivery status |
| Broker | Retention/queues, fan-out, and independent consumer support | Messages within configured retention |
| Consumers | Analytics, alerting, and read-model projections | Consumer-specific projections |

Never let gateways hold the sole copy of event history in memory. Across process restarts, required state must rebuild from the database, broker, or reconnecting devices.

When running multiple replicas, design fan-out and session routing explicitly. Each Dashboard Gateway instance holds distinct browser sessions and must receive events for browsers connected to that instance; a single competing-consumers group may deliver an event to only one gateway, leaving browsers on other replicas without updates. Use pub/sub or a dedicated subscription/group per gateway instance, filtering locally by active subscriptions. For device commands, maintain a `deviceId -> gatewayInstance` registry with TTL/lease; the broker routes per device, and the gateway owning the live session forwards commands down the channel. If a device is offline, commands remain `PENDING` in the database and are loaded by the gateway upon reconnect instead of relying on expiring broker notifications.

### 3.2 Transport and Endpoint Selection

| Client | Transport | Sample Endpoint | Purpose |
|---|---|---|---|
| Device Agent on factory network | RSocket TCP/TLS | `device-gateway.internal:7000` | Long-lived link for telemetry and downlink commands |
| Operator Browser | RSocket WebSocket/TLS | `https://live.example.com:8443/rsocket` | Runs inside browsers via HTTPS/WebSocket |
| Outbox Relay/consumers | Broker client protocol | Internal broker endpoint | Event storage, distribution, and replay |

Example Device Gateway configuration:

```yaml
spring:
  rsocket:
    server:
      transport: tcp
      port: 7000
      ssl:
        enabled: true
        key-store: file:/run/secrets/device-gateway.p12
        key-store-type: PKCS12
        key-store-password: ${DEVICE_GATEWAY_KEYSTORE_PASSWORD}
```

Example Dashboard Gateway configuration using WebFlux WebSocket over HTTPS:

```yaml
server:
  port: 8443
  ssl:
    enabled: true
    key-store: file:/run/secrets/dashboard-gateway.p12
    key-store-type: PKCS12
    key-store-password: ${DASHBOARD_GATEWAY_KEYSTORE_PASSWORD}

spring:
  rsocket:
    server:
      transport: websocket
      mapping-path: /rsocket
```

Here, `server.ssl.*` secures the WebFlux HTTP/WebSocket endpoint, while `spring.rsocket.server.ssl.*` secures the standalone TCP RSocket server. Browser clients use HTTPS/WebSocket; device clients must trust the CA signing the TCP gateway certificate and verify hostname/SAN. Never disable hostname verification to bypass TLS errors.

## 4. Business Flow Diagrams

### 4.1 Telemetry Flow from Device to Dashboard

```mermaid
sequenceDiagram
    participant D as Device Agent
    participant G as Device Gateway
    participant S as Telemetry Service
    participant DB as PostgreSQL
    participant R as Outbox Relay
    participant O as Broker
    participant W as Dashboard Gateway
    participant B as Browser
    D->>G: SETUP + authentication metadata
    G-->>D: Session accepted
    D->>G: request-channel devices.session (batch)
    G->>S: Validate identity, sequence, batch size
    S->>DB: Insert inbox/events + update machine state
    S->>DB: Insert outbox record (same transaction)
    DB-->>S: Commit
    S-->>G: BatchAck(PERSISTED)
    G-->>D: BatchAck
    R->>DB: Read committed outbox record
    R->>O: Publish machine event
    O->>W: Deliver event to live subscription
    W-->>B: request-stream event
```

The `PERSISTED` ACK is sent only after the transaction writing events/inbox and required state commits. The outbox relay publishes events post-commit; if the relay redelivers, consumers deduplicate by `eventId`.

### 4.2 Control Command Flow

```mermaid
sequenceDiagram
    participant B as Browser
    participant W as Dashboard Gateway
    participant C as Command Service
    participant DB as PostgreSQL
    participant R as Outbox Relay
    participant O as Broker
    participant G as Device Gateway
    participant D as Device Agent
    B->>W: request-response machines.command
    W->>C: Validate operator + authorization
    C->>DB: Save command by idempotencyKey
    DB-->>C: Commit operationId
    C-->>W: CommandAccepted(ACCEPTED)
    W-->>B: CommandAccepted
    R->>DB: Read command outbox record
    R->>O: Publish command dispatch event
    O->>G: Deliver command for active device session
    G->>D: request-channel downlink CommandDelivery
    D->>G: CommandResult(eventId, operationId)
    G->>C: Persist command result
    C->>DB: Update command state + outbox
    C-->>W: Live command status event
    W-->>B: request-stream status update
```

`ACCEPTED` means the server has persisted the command and taken responsibility for workflow orchestration. It does not mean the machine has executed it. The dashboard must display distinct states such as `ACCEPTED`, `DISPATCHED`, `SUCCEEDED`, `FAILED`, and `EXPIRED`.

### 4.3 Reconnect and Replay Flow

```mermaid
sequenceDiagram
    participant D as Device Agent
    participant G as Device Gateway
    participant DB as Durable Event Store
    participant B as Broker / Live Feed
    D-xG: Transport lost
    Note over D: Retain un-ACKed events and last sequence
    D->>G: Reconnect + SETUP
    D->>G: Resume session or resend from lastAckSequence + 1
    G->>DB: Deduplicate eventId, verify sequence
    DB-->>G: Existing/new events + nextExpectedSequence
    G-->>D: BatchAck + gap/duplicate status
    Note over B: Dashboard reconnects with lastSeenSequence
    B->>DB: Read durable events after cursor
    DB-->>B: Replay then transition to live feed without gaps
```

RSocket Resumption can recover a session while resume state remains available. Business replay across longer outages must rely on the event store/broker cursor and sequence. Clients keep un-ACKed events in durable storage or a bounded spool rather than only in RAM if zero loss is required.

## 5. Route Catalog and Interaction Contracts

Every route must define an explicit interaction model. Never choose FNF purely for lower overhead if the client needs to know whether the server persisted the data.

| Route | Interaction | Requester → Responder | Purpose | Result/ACK |
|---|---|---|---|---|
| `devices.register` | Request-response | Device → Device Gateway | Register/sync device version | `DeviceRegistrationResult` |
| `devices.heartbeat` | Fire-and-forget | Device → Device Gateway | Best-effort liveness update | No business response |
| `devices.session` | Request-channel | Device ↔ Device Gateway | Uplink telemetry batches and downlink ACKs/commands | `DeviceSessionMessage` |
| `machines.{machineId}.watch` | Request-stream | Browser → Dashboard Gateway | Snapshot and continuous events from cursor | `MachineStreamMessage` stream |
| `machines.command` | Request-response | Browser → Dashboard Gateway | Create idempotent control command | `CommandAccepted` |
| `machines.command-status` | Request-response | Browser → Dashboard Gateway | Query command status after timeout/reconnect | `CommandStatus` |

### 5.1 Spring Handler Sketch

The methods below illustrate contract shapes. Underlying services must implement authentication, transactions, deduplication, and resource controls as specified in subsequent sections.

```java
@Controller
class DeviceRSocketController {

    private final DeviceService deviceService;
    private final TelemetryService telemetryService;
    private final DeviceCommandFeed commandFeed;

    DeviceRSocketController(DeviceService deviceService,
                            TelemetryService telemetryService,
                            DeviceCommandFeed commandFeed) {
        this.deviceService = deviceService;
        this.telemetryService = telemetryService;
        this.commandFeed = commandFeed;
    }

    @MessageMapping("devices.register")
    Mono<DeviceRegistrationResult> register(
            @Payload DeviceRegistrationRequest request, Principal principal) {
        return deviceService.register(principal.getName(), request);
    }

    @MessageMapping("devices.heartbeat")
    Mono<Void> heartbeat(@Payload Heartbeat heartbeat, Principal principal) {
        return deviceService.touch(principal.getName(), heartbeat);
    }

    @MessageMapping("devices.session")
    Flux<DeviceSessionMessage> session(
            @Payload Flux<DeviceSessionInput> inputs, Principal principal) {
        String devicePrincipal = principal.getName();
        Flux<DeviceSessionMessage> acknowledgements = inputs.concatMap(input ->
            switch (input.type()) {
                case TELEMETRY_BATCH -> telemetryService
                    .persistBatch(devicePrincipal, input.telemetryBatch())
                    .map(DeviceSessionMessage::ack);
                case COMMAND_RESULT -> deviceService
                    .recordResult(devicePrincipal, input.commandResult())
                    .map(DeviceSessionMessage::commandResultAck);
            });
        Flux<DeviceSessionMessage> commands = commandFeed
            .watchForDevice(devicePrincipal)
            .map(DeviceSessionMessage::command);
        return Flux.merge(acknowledgements, commands);
    }
}
```

`Mono<Void>` on the heartbeat route produces no business response payload. `devices.session` takes an input publisher from the device and returns an output publisher to the device; outputs may carry ACKs and commands. Each output message needs a clear discriminator/schema so clients distinguish `BATCH_ACK`, `COMMAND`, and `SESSION_NOTICE`.

`persistBatch(...)` must emit `PERSISTED` ACKs only after the transaction commits. One pattern is completing the transaction first and constructing the ACK in a publisher outside the transaction; never emit ACKs from an in-transaction callback prior to commit. `concatMap` preserves batch processing order for a device. If replaced with higher concurrency, sequence and ACK contracts must tolerate out-of-order completions.

The Dashboard Gateway defines its own stream and command routes:

```java
@Controller
class DashboardRSocketController {

    private final MachineFeed machineFeed;
    private final CommandService commandService;

    DashboardRSocketController(MachineFeed machineFeed,
                               CommandService commandService) {
        this.machineFeed = machineFeed;
        this.commandService = commandService;
    }

    @MessageMapping("machines.{machineId}.watch")
    Flux<MachineStreamMessage> watch(@DestinationVariable String machineId,
                                     @Payload WatchRequest request,
                                     Principal principal) {
        return machineFeed.watchAuthorized(
            principal.getName(), machineId, request);
    }

    @MessageMapping("machines.command")
    Mono<CommandAccepted> command(@Payload CommandRequest request,
                                  Principal principal) {
        return commandService.accept(principal.getName(), request);
    }

    @MessageMapping("machines.command-status")
    Mono<CommandStatus> commandStatus(@Payload CommandStatusRequest request,
                                      Principal principal) {
        return commandService.findStatus(principal.getName(), request.operationId());
    }
}
```

`watchAuthorized(...)` must enforce permissions before returning a stream. Never authenticate only at SETUP and let clients swap `machineId` in routes to read other machines.

### 5.2 RSocket Client Sketch

Device clients send batches over request-channel and receive ACKs/commands on the same stream:

```java
Flux<DeviceSessionMessage> sessionMessages = deviceRequester
    .route("devices.session")
    .data(deviceSessionInputs, DeviceSessionInput.class)
    .retrieveFlux(DeviceSessionMessage.class);
```

FNF Heartbeat:

```java
Mono<Void> heartbeatSent = deviceRequester
    .route("devices.heartbeat")
    .data(heartbeat)
    .send();
```

Browsers open streams from the last displayed cursor:

```java
Flux<MachineStreamMessage> liveEvents = dashboardRequester
    .route("machines.{machineId}.watch", machineId)
    .data(new WatchRequest(lastSeenMachineEventSequence, true))
    .retrieveFlux(MachineStreamMessage.class);
```

Sending a command and receiving acceptance ACK:

```java
Mono<CommandAccepted> accepted = dashboardRequester
    .route("machines.command")
    .data(commandRequest)
    .retrieveMono(CommandAccepted.class);
```

These snippets assume `RSocketRequester` was configured with the right transport and authentication metadata. Publishers execute only when subscribed; tests must subscribe and assert terminal/result signals rather than merely constructing `Mono` or `Flux` variables.

### 5.3 Per-Interaction Contracts

**Request-response — `devices.register`**

- Request includes `deviceModel`, `firmwareVersion`, `capabilities`, and `registrationNonce`.
- Device identity comes from the authenticated principal/mTLS/JWT; never trust a self-declared `deviceId` in the payload.
- Response returns `REGISTERED` or `ALREADY_REGISTERED`, `serverTime`, `nextExpectedSequence`, and `policyVersion`.

**Fire-and-forget — `devices.heartbeat`**

- Minimal payload contains `sentAt`, `bootId`, and `sequence`.
- Server updates last-seen keyed by authenticated principal.
- Heartbeats may drop; online status relies on TTL and multiple signals rather than a single message.
- Never use FNF for commands, payments, or telemetry requiring durable persistence confirmation.

**Request-channel — `devices.session`**

- Device sends `DeviceSessionInput` on the input stream; discriminator `type` distinguishes `TELEMETRY_BATCH` and `COMMAND_RESULT`.
- Server returns `BatchAck`, `CommandDelivery`, or `SessionNotice` on the output stream.
- Each event has an ID/sequence; each command has `commandId` and `operationId`.
- Server validates batch size, sequence, permissions, and quotas before persisting.
- `PERSISTED` ACKs emit only after commit; downlink commands carry `expiresAt` so devices ignore expired commands.

**Request-stream — `machines.{machineId}.watch`**

- Request carries `afterSequence`, `includeSnapshot`, and allowed filters.
- Server verifies the operator is authorized to read that machine within its tenant/site.
- Response stream emits `MachineStreamMessage` containing an initial snapshot/version followed by events with sequences greater than the cursor.
- On reconnect, the client sends `lastSeenSequence`; the server replays missing events and transitions seamlessly to the live feed without gaps.

**Command request-response — `machines.command`**

- Request contains `idempotencyKey`, `machineId`, `commandType`, `parameters`, and `expiresAt`.
- Server validates role, site/machine scope, machine state, and command schema.
- Response returns `ACCEPTED` with `operationId`; execution outcomes arrive later via the event/status stream.
- Same key and same request hash return the stored result; same key with different contents returns a conflict.

## 6. Shared Data Contracts

### 6.1 Envelope Rules

Events requiring storage or deduplication share a consistent envelope:

| Field | Type | Required | Rule |
|---|---|---:|---|
| `schemaVersion` | string | Yes | Contract version, e.g., `1.0` |
| `eventId` | UUID/string | Yes | Unique per logical event, preserved across retries |
| `machineId` | string | Yes | Device ID; server cross-checks against principal |
| `sequence` | integer | Yes | Monotonically increasing per device/boot epoch |
| `occurredAt` | RFC 3339 UTC | Yes | Timestamp when the device generated the event |
| `sentAt` | RFC 3339 UTC | Yes | Timestamp when the device sent the batch |
| `eventType` | string | Yes | Bounded, versioned event taxonomy |
| `payload` | object | Yes | Schema defined per `eventType` |
| `traceId` | string | No | Used for logs/tracing, never as an idempotency key |

`tenantId` and `principalId` derive from the authenticated security context. If payloads carry these fields for debugging, the server must cross-check them and never use them as authorization sources.

Timestamps use UTC with explicit timezone. Measurements must carry explicit units—such as temperature in `celsius`, speed in `rpm`, vibration in `mm_per_s`. Never change units without bumping versions or updating contracts.

### 6.1.1 Versioning and Compatibility Rules

- Bump minor version when adding optional fields that older consumers can ignore.
- Bump major version or introduce a new route/schema when altering field semantics, data types, units, or adding new required fields.
- During rollouts, servers support the current version and immediately preceding version for an agreed deprecation window.
- Consumers must define behavior for unknown event types/enums: ignore with a metric for non-critical events, or reject explicitly for unrecognized commands.
- Store schema fixtures in contract tests; test new producers against old consumers before deploying.

### 6.2 Telemetry Events and Batches

Example JSON batch:

```json
{
  "schemaVersion": "1.0",
  "batchId": "9f2b5b7a-9d30-4db9-a6e6-bf4c16c4a201",
  "machineId": "CNC-014",
  "bootId": "boot-2026-11-22-01",
  "firstSequence": 4201,
  "lastSequence": 4202,
  "sentAt": "2026-11-22T08:15:30.250Z",
  "events": [
    {
      "eventId": "a0b3b31b-4d82-4f92-9c0c-bf56ec83d001",
      "sequence": 4201,
      "occurredAt": "2026-11-22T08:15:30.050Z",
      "eventType": "telemetry.sample",
      "payload": {
        "temperature": {"value": 68.4, "unit": "celsius"},
        "spindleSpeed": {"value": 1450, "unit": "rpm"}
      }
    },
    {
      "eventId": "a0b3b31b-4d82-4f92-9c0c-bf56ec83d002",
      "sequence": 4202,
      "occurredAt": "2026-11-22T08:15:30.150Z",
      "eventType": "telemetry.sample",
      "payload": {
        "temperature": {"value": 68.6, "unit": "celsius"},
        "spindleSpeed": {"value": 1452, "unit": "rpm"}
      }
    }
  ]
}
```

Rules:

- `batchId` identifies the batch; `eventId` identifies each event. Retrying a batch preserves both IDs.
- `firstSequence`/`lastSequence` must match the contiguous device sequences inside; the server detects gaps and duplicates within the same `bootId`.
- One batch contains events from only one machine and one boot epoch.
- If a batch mixes already-persisted duplicate events and new events, the server deduplicates old ones, saves new ones, and ACKs exact counts.
- Cap both event count and total encoded byte size; do not limit element count alone.

On `devices.session`, each input payload is wrapped in `DeviceSessionInput` to distinguish telemetry batches from command results. The batch above forms the `payload` of the `TELEMETRY_BATCH` variant:

```json
{
  "type": "TELEMETRY_BATCH",
  "payload": {
    "schemaVersion": "1.0",
    "batchId": "9f2b5b7a-9d30-4db9-a6e6-bf4c16c4a201",
    "machineId": "CNC-014",
    "bootId": "boot-2026-11-22-01",
    "firstSequence": 4201,
    "lastSequence": 4201,
    "events": [
      {
        "eventId": "a0b3b31b-4d82-4f92-9c0c-bf56ec83d001",
        "sequence": 4201,
        "occurredAt": "2026-11-22T08:15:30.050Z",
        "eventType": "telemetry.sample",
        "payload": {"temperature": {"value": 68.4, "unit": "celsius"}}
      }
    ]
  }
}
```

`DeviceSessionInput` uses enum `type` (`TELEMETRY_BATCH` or `COMMAND_RESULT`) with `payload` holding the matching DTO. The `COMMAND_RESULT` variant uses the same `type`/`payload` envelope containing the defined command result DTO. Decoders must reject unknown `type` values or mismatched variant payloads rather than silently ignoring unrecognized messages.

### 6.3 Heartbeat

```json
{
  "schemaVersion": "1.0",
  "bootId": "boot-2026-11-22-01",
  "lastTelemetrySequence": 4202,
  "sentAt": "2026-11-22T08:15:31.000Z",
  "health": "OK"
}
```

Device identity is derived from the connection principal. Heartbeats carry no new credentials and must never serve as proof that a device executed a command.

### 6.4 Batch Acknowledgement

```json
{
  "schemaVersion": "1.0",
  "batchId": "9f2b5b7a-9d30-4db9-a6e6-bf4c16c4a201",
  "status": "PERSISTED",
  "acceptedCount": 2,
  "duplicateCount": 0,
  "nextExpectedSequence": 4203,
  "serverTime": "2026-11-22T08:15:30.310Z"
}
```

Minimum statuses to define: `PERSISTED`, `DUPLICATE`, `GAP_DETECTED`, `REJECTED`, and `RETRY_LATER`. `RETRY_LATER` applies only to transient failures; devices retain the batch and retry with the same ID after backoff. `GAP_DETECTED` must return `nextExpectedSequence` so the client knows how to resynchronize.

### 6.5 Command Request and Accepted Response

Request:

```json
{
  "schemaVersion": "1.0",
  "idempotencyKey": "2c7e1f83-5c5a-46f3-88a2-4c40f34bce31",
  "machineId": "CNC-014",
  "commandType": "SET_SPINDLE_SPEED",
  "parameters": {"rpm": 1200},
  "expiresAt": "2026-11-22T08:16:00Z"
}
```

Response:

```json
{
  "schemaVersion": "1.0",
  "operationId": "op-7c29a0",
  "machineId": "CNC-014",
  "status": "ACCEPTED",
  "acceptedAt": "2026-11-22T08:15:31.100Z"
}
```

`idempotencyKey` is scoped per principal and route/operation. The server stores the request hash. Same key and same hash return the saved response; same key with a different hash returns `IDEMPOTENCY_KEY_CONFLICT`. Never trust `operatorId` or `tenantId` inside payloads to identify the sender.

### 6.6 Command Delivery and Device Result

Command delivery via request-channel output:

```json
{
  "schemaVersion": "1.0",
  "commandId": "cmd-51b4",
  "operationId": "op-7c29a0",
  "commandType": "SET_SPINDLE_SPEED",
  "parameters": {"rpm": 1200},
  "issuedAt": "2026-11-22T08:15:31.200Z",
  "expiresAt": "2026-11-22T08:16:00Z"
}
```

Result:

```json
{
  "schemaVersion": "1.0",
  "eventId": "c6d4ac43-5b20-4d55-8a66-4a1c6c3b0c10",
  "commandId": "cmd-51b4",
  "operationId": "op-7c29a0",
  "status": "SUCCEEDED",
  "completedAt": "2026-11-22T08:15:32.450Z"
}
```

The device must deduplicate `commandId` so redelivered commands do not execute side effects twice. If a command expires, the device reports `EXPIRED` or discards it per contract; the server updates operation state and emits a status event.

Channel output uses `DeviceSessionMessage` with discriminator `type` (`BATCH_ACK`, `COMMAND`, `COMMAND_RESULT_ACK`, or `SESSION_NOTICE`), where `payload` carries the corresponding DTO. Both sides must handle unknown message types per versioning policy rather than casting every output to an ACK.

Example output ACK:

```json
{
  "type": "BATCH_ACK",
  "payload": {
    "schemaVersion": "1.0",
    "batchId": "9f2b5b7a-9d30-4db9-a6e6-bf4c16c4a201",
    "status": "PERSISTED",
    "acceptedCount": 2,
    "duplicateCount": 0,
    "nextExpectedSequence": 4203
  }
}
```

### 6.7 Machine Event for Dashboards

```json
{
  "schemaVersion": "1.0",
  "machineId": "CNC-014",
  "sequence": 9122,
  "sourceSequence": 4202,
  "eventId": "a0b3b31b-4d82-4f92-9c0c-bf4c16c4d002",
  "eventType": "telemetry.sample",
  "occurredAt": "2026-11-22T08:15:30.150Z",
  "payload": {
    "temperature": {"value": 68.6, "unit": "celsius"},
    "spindleSpeed": {"value": 1452, "unit": "rpm"}
  }
}
```

In `MachineStreamMessage`, `sequence` is the server-assigned `machineEventSequence`, monotonically increasing across all events for a machine (telemetry, alarms, and command statuses). Optional `sourceSequence` retains the device sequence for traceability. Dashboard cursors use `machineEventSequence` rather than device sequence because the two counters have different scopes. `eventId` is for deduplication; `traceId` is for observability. Never use timestamps as the sole cursor because device clocks can drift and multiple events can share a timestamp.

Because the stream delivers both snapshots and events, `MachineStreamMessage` wraps one of two variants:

```json
{
  "schemaVersion": "1.0",
  "type": "SNAPSHOT",
  "machineId": "CNC-014",
  "sequence": 9122,
  "payload": {
    "status": "RUNNING",
    "temperature": 68.6,
    "spindleSpeed": 1452
  }
}
```

```json
{
  "schemaVersion": "1.0",
  "type": "EVENT",
  "machineId": "CNC-014",
  "sequence": 9123,
  "sourceSequence": 4203,
  "payload": {
    "eventId": "a0b3b31b-4d82-4f92-9c0c-bf4c16c4d003",
    "eventType": "machine.status.changed",
    "occurredAt": "2026-11-22T08:15:31.150Z",
    "status": "IDLE"
  }
}
```

Clients advance their cursor only after successfully applying the corresponding event/snapshot. If a client persists the cursor before updating its UI or durable state, a crash in between could cause missed events upon reconnect.

## 7. Error Contract and Idempotency Rules

Distinguish protocol errors from business outcomes:

| Category | Examples | Representation | Client Handling |
|---|---|---|---|
| Validation | `INVALID_COMMAND`, malformed fields | Application error or `REJECTED` result per contract | Fix request; do not retry |
| Authorization | `FORBIDDEN_MACHINE`, wrong tenant | Security error per policy | Do not retry; log audit |
| Conflict | `MACHINE_BUSY`, `IDEMPOTENCY_KEY_CONFLICT` | Stable domain result/error | Query state or request new decision |
| Temporary overload | `RETRY_LATER` | Result/`REJECTED` with reason and retry hint | Backoff + jitter, keep same event/key |
| Persistence failure | Database unavailable | Transient application error | Bounded retries with deduplication |
| Connection lost | TCP reset/WebSocket close | Session/transport failure | Reconnect; query operation and replay from cursor |
| Protocol invalid | Invalid MIME/schema/frame | RSocket protocol error | Fix client/server contract; do not retry blindly |

### 7.1 Inbound Event Deduplication

Define a unique constraint on `(authenticated_device_id, event_id)` or an equivalent key. Inbox claims and event/state writes should occur inside the proper transaction. On duplicate events, skip re-applying side effects and return an ACK indicating the duplicate or stored outcome.

### 7.2 Command Idempotency

Define a unique constraint on `(principal_id, operation, idempotency_key)`. Store request hash, status, and response. Retries reuse the existing key. If the same key arrives with a different hash, return a conflict. Key retention must exceed the committed retry/replay window.

### 7.3 Outbox and Replay

Persist machine state/events and outbox rows in the same transaction. The relay may republish if it crashes after publishing but before marking sent; consumers deduplicate via `eventId`. Replay uses durable cursors/sequences rather than relying on RSocket Resumption as a history store.

## 8. Metadata, Authentication, and Authorization

Metadata specifications must clarify what lives in SETUP versus per-request metadata:

| Metadata | Scope | Purpose | Rule |
|---|---|---|---|
| Authentication | SETUP or chosen auth mechanism | Authenticate device/operator | Short-lived token or mTLS; never log credentials |
| Routing | Per request | Select route (`devices.session`, `machines.command`, ...) | Routes allowlisted and authorized |
| Trace/correlation | Per request | Correlate logs/traces | Length-bounded, never used as identity |
| Content type | SETUP/metadata per contract | Select codec/schema | Accept supported MIME types only |

For composite metadata, specify exact MIME types and entries in the contract—for example routing metadata `message/x.rsocket.routing.v0` and authentication metadata matching the chosen Spring Security/RSocket setup. Never embed bearer tokens in standard data payloads.

Security rules:

- Derive device identity from certificates/JWT principals; cross-check authorized machines.
- Operators can read/control only machines within assigned tenants/sites.
- Enforce authorization on every route and machine, not just at SETUP.
- Require TLS on untrusted networks; manage certificate rotation and truststores.
- Bound metadata/payload sizes, stream counts, request rates, and sessions.
- Never trust self-declared `tenantId`, `deviceId`, or `operatorId` in payloads.
- Audit commands including principal, machine, `operationId`, `commandType`, timestamp, and outcome; omit secrets.

## 9. Flow Control, Batching, and Quotas

Sample limits for the project:

| Resource | Sample Limit | Behavior When Exceeded |
|---|---:|---|
| Events per batch | 50 | Split batch on client or reject batch |
| Encoded batch payload | 256 KiB | Reject and record metric |
| Batch flush interval | 200 ms | Flush buffered events on timeout |
| Un-ACKed batches/device | 4 | Pause new batch sends or await demand |
| Concurrent commands/device | 2 | Bounded queue or `RETRY_LATER` |
| Dashboard streams/operator | By role/site quota | Controlled rejection when quota exceeded |
| Server inbound queue | Bounded per instance | Load shed when full, never buffer unboundedly |

`REQUEST_N` counts RSocket payload frames, not events inside a batch. A payload carrying 50 events consumes only one unit of demand. Therefore, you must bound in-flight batch counts, event counts per batch, and total bytes.

For request-channel, the server must process inputs according to demand and bounded concurrency. `concatMap` preserves order at lower throughput; bounded `flatMap` tolerates out-of-order completions and relies on sequences for safe reordering/updates.

`LEASE` can throttle how many new requests a peer may initiate within a time window if both peers support and configure it properly. `LEASE` does not replace `REQUEST_N`, business rate limiters, or payload limits.

## 10. Reconnect and Resumption Contract

Devices maintain `bootId`, `lastAckSequence`, and un-ACKed events. On disconnect:

1. Client reconnects with exponential backoff and jitter.
2. Re-establishes authentication/SETUP; if RSocket Resumption is enabled, attempts resume per session policy.
3. If resume fails or session state expired, opens a new session.
4. Resends events from `lastAckSequence + 1` with original `eventId`/`batchId`.
5. Server deduplicates persisted events, detects gaps, and returns `nextExpectedSequence`.
6. Client removes events from its spool only after `PERSISTED` ACK or confirmed status per contract.

Devices track `lastAckSequence` per `bootId`; dashboards track `lastSeenMachineEventSequence` per machine. When a dashboard reconnects, it sends that machine cursor; the server reads retained history and transitions to the live stream. The replay-to-live handoff must avoid gaps: use contiguous broker offsets/cursors, or subscribe live first, capture a high-watermark, read history up to that watermark, and deduplicate overlapping live events.

Resumption restores session/frame state within buffer limits; cursors/event stores restore business history. The two mechanisms complement rather than replace each other.

## 11. Functional Acceptance Criteria

Each criterion has an ID linking to test cases and evidence. Teams may adjust thresholds per requirements, but must lock them before acceptance testing.

| ID | Criterion | How to Test | Passing Result |
|---|---|---|---|
| AC-01 | Device registers successfully | Request-response `devices.register` with valid credentials | Returns `REGISTERED`/`ALREADY_REGISTERED`; principal matches machine |
| AC-02 | Best-effort heartbeat | Send FNF `devices.heartbeat`, check last-seen | Server updates last-seen; client does not await business ACK |
| AC-03 | Telemetry batch ingestion | Send valid batch via `devices.session` | `PERSISTED` ACK emitted only after DB commit |
| AC-04 | Duplicate event protection | Resend identical `eventId`/`batchId` | Zero duplicate events/states; duplicate ACK reported explicitly |
| AC-05 | Sequence gap detection | Skip a sequence then send the next | Server returns `GAP_DETECTED` and `nextExpectedSequence` |
| AC-06 | Real-time dashboard | Subscribe `machines.{machineId}.watch` | New events render within p95 ≤ 1s at target load |
| AC-07 | Dashboard replay | Disconnect browser, emit events, reconnect from cursor | Receives all retained events without gaps or duplicate application |
| AC-08 | Command submission | Request-response `machines.command` | Returns `ACCEPTED` + `operationId` within p95 ≤ 300 ms |
| AC-09 | Command result | Device receives command and reports result | Status transitions properly from `DISPATCHED` to `SUCCEEDED`/`FAILED` |
| AC-10 | Command idempotency | Resend same key/hash multiple times | Creates only one operation; subsequent replies return stored result |
| AC-11 | Key conflict | Same key with different request hash | Rejects with `IDEMPOTENCY_KEY_CONFLICT`; creates no second operation |
| AC-12 | Tenant/site authorization | Operator/device accesses out-of-scope machine | Denied; zero data leakage and audit event recorded |
| AC-13 | Oversized payload | Send batch exceeding 256 KiB | Controlled rejection; no unbounded buffer growth |
| AC-14 | Slow consumer | Lower demand on dashboard/device consumer | Defined backpressure or drop/reject policy; memory stays stable |
| AC-15 | Connection loss | Sever TCP/WebSocket while streaming | Client reconnects; in-flight requests have deterministic/queryable state |
| AC-16 | Outbox publish retry | Stop relay after publish before marking sent | Event may republish but consumers deduplicate cleanly |
| AC-17 | System observability | Inject errors, rejections, disconnects, and load spikes | Metrics/logs/traces tagged by route and instance without high-cardinality labels |

## 12. Non-Functional Acceptance Criteria

The thresholds below establish a baseline for a test environment of 100 devices × 10 events/sec and 20 dashboard clients:

| ID | Metric | Sample Target | Evidence |
|---|---|---|---|
| NFR-01 | Telemetry throughput | Sustain 1,000 events/sec for 15 minutes | Load-test report and persisted counter |
| NFR-02 | Ingest-to-dashboard latency | p95 ≤ 1 second, p99 ≤ 2 seconds | Histogram across occurred/received/published/displayed timestamps |
| NFR-03 | Command acceptance | p95 ≤ 300 ms | `machines.command` timer excluding machine execution |
| NFR-04 | Duplicate side effects | 0 duplicate command executions in retry tests | Device command ledger and DB unique constraints |
| NFR-05 | Event recovery | Reconnect within 30s and replay all retained events | Sequence audit showing 0 missing and 0 duplicate events |
| NFR-06 | Resource stability | No continuous growth in heap/direct memory/threads/FDs over 2h soak | Dashboards and start/end soak baselines |
| NFR-07 | Backpressure | Queues/buffers stay within configured bounds | Queue depth, in-flight batches, and memory metrics |
| NFR-08 | Security | Zero cross-tenant access; TLS verification passes | Integration/security test report |
| NFR-09 | Availability probe | Connection and health route probes succeed per team SLO | Synthetic monitoring report |

When measuring latency, synchronize clocks across components or use server-recorded timestamps at checkpoints. Do not rely on device timestamps as absolute measurements if device clocks are unsynchronized; measure server receive-to-publish and note clock skew separately.

## 13. Test Matrix and Evidence

| Test Suite | Minimum Scenarios | Tools/Approach | Required Evidence |
|---|---|---|---|
| Unit | Validation, sequences, dedup, command state machine | JUnit, Mockito | Test reports and critical branch coverage |
| Reactor | Demand, cancellation, timeouts, retries, overflow | `StepVerifier`, `TestPublisher`, virtual time | Terminal signal and cleanup assertions |
| Contract | JSON/schema versions, required fields, enums, units | JSON Schema/contract tests or serializer tests | Contract fixtures and compatibility reports |
| RSocket integration | Four interaction models, routes, metadata, auth | `RSocketRequester`, Spring Boot test | Test reports and server logs |
| Transport | TCP/TLS, WebSocket/TLS, wrong port/path/cert | Integration tests and probes | Handshake/SETUP outcomes |
| Recovery | Dropped connections, duplicate batches, gaps, replay | Controlled fault injection | Sequence reconciliation and duplicate counts |
| Persistence | Crash between DB commit/outbox publish/ACK | Testcontainers or integration environment | DB rows, outbox state, consumer dedup |
| Load | 1,000 events/s, 20 dashboard clients | Gatling/JMeter/custom device simulator | Throughput, p95/p99, rejections, memory |
| Soak | Sustained load for 2 hours | Long-running load test | Heap/direct memory/thread/FD trends |
| Security | Invalid/expired tokens, wrong tenant, oversized metadata | Negative integration tests | Audit logs and zero data leakage |

### 13.1 Mandatory Fault Scenarios

1. Device loses TCP mid-batch before receiving ACK.
2. Server commits batch and connection drops before ACK reaches device.
3. Device resends an already-persisted batch.
4. Sequence gap or duplicate occurs after reboot and `bootId` change.
5. Dashboard reconnects with a cursor older than the retention window.
6. Outbox relay publishes successfully and crashes before marking sent.
7. Consumer receives the same event again after restarting.
8. Operator submits a command that times out despite server saving the operation.
9. Device receives a duplicate or expired command.
10. Slow consumer keeps demand low while producer accelerates.
11. Token expires while connection is open; verify re-auth/close policy.
12. Operator attempts to view/control another tenant's machine.

## 14. Minimum Observability and Runbook

Required metrics:

| Metric | Meaning |
|---|---|
| `rsocket_connections_active` | Active connections by transport/gateway |
| `rsocket_setup_failures_total` | SETUP failures by bounded reason |
| `rsocket_requests_total` | Requests by route, interaction, and outcome |
| `rsocket_request_duration_seconds` | Latency histogram |
| `telemetry_events_persisted_total` | Committed events |
| `telemetry_events_duplicate_total` | Deduplicated events |
| `telemetry_sequence_gaps_total` | Detected sequence gaps |
| `telemetry_batch_bytes` | Batch payload sizes |
| `rsocket_streams_active` | Active streams |
| `outbox_pending_records` | Outbox backlog |
| `broker_consumer_lag` | Consumer lag |
| `device_command_duration_seconds` | Duration from accepted to result |
| `jvm_buffer_memory_used_bytes` | Heap/direct buffer pools per binder |

Use route templates, transport, outcome, and instance as metric labels. Never use `deviceId`, `eventId`, `commandId`, or `streamId` as metric labels. Specific IDs belong in sampled, access-controlled logs and traces.

The runbook must answer:

- **Cannot connect**: check DNS, port, TCP/TLS, WebSocket path/Upgrade, SETUP, and authentication.
- **Telemetry delayed or rejected**: check batch size, demand, in-flight counts, queues, database, and consumer lag.
- **Dashboard missing events**: compare cursors/sequences, event store retention, outbox, and live-feed handoff.
- **Command stuck**: look up `operationId`, command expiry, device session, and command delivery ACK.
- **Resource growth**: inspect active streams, cancellations, direct memory, threads, FDs, and queues.

## 15. Project Execution Steps

Proceed in order so every decision remains verifiable:

1. **Lock context and SLOs**: specify device count, event rate, dashboard count, retention, and latency targets.
2. **Draw context/container diagrams**: depict actors, gateways, transports, domain services, database, outbox, broker, and consumers.
3. **Draw sequence diagrams**: cover at least telemetry, commands, and reconnect/replay.
4. **Finalize route catalog**: give each route an interaction model, requester/responder, and ACK semantics.
5. **Define DTOs/schemas**: specify fields, types, units, required/optional flags, versions, IDs, and sample payloads.
6. **Define errors/retries**: specify error codes, retryability, idempotency, sequence gaps, and status lookup.
7. **Lock security/flow-control**: specify TLS, metadata, principals, authorization, size limits, concurrency, `REQUEST_N`, and quotas.
8. **Build acceptance matrix**: give every criterion an ID, test method, and passing evidence.
9. **Create test plan**: cover unit, protocol, integration, failure, load, and soak testing.
10. **Review traceability**: every diagram arrow must map to a route/schema/test; every SLO must have a metric and alert.

## 16. Traceability Matrix Template to Complete

Include this table in the final report; leave no acceptance criterion untested and no route without a schema:

| Flow ID | Producer → Consumer | Route/Interaction | Contract | Persistence/ACK | Acceptance ID | Test ID |
|---|---|---|---|---|---|---|
| F-01 Register | Device → Device Gateway | `devices.register` / RR | `DeviceRegistrationRequest` | Response after auth | AC-01 | IT-REG-01 |
| F-02 Heartbeat | Device → Device Gateway | `devices.heartbeat` / FNF | `Heartbeat` | Best-effort, TTL | AC-02 | IT-HB-01 |
| F-03 Telemetry | Device ↔ Device Gateway | `devices.session` / Channel | `TelemetryBatch`, `BatchAck` | ACK after commit | AC-03–05 | IT-TEL-01–04 |
| F-04 Live view | Dashboard ← Gateway | `machines.{id}.watch` / Stream | `MachineEvent`, cursor | Replay from event store | AC-06–07 | IT-WATCH-01–03 |
| F-05 Command | Dashboard → Gateway → Device | `machines.command` / RR + channel downlink | `CommandRequest`, `CommandResult` | Idempotency + status | AC-08–11 | IT-CMD-01–04 |
| F-06 Fan-out | Outbox → Broker → Consumers | Broker topic/queue | `MachineEvent` | Outbox/inbox | AC-16 | IT-OUTBOX-01 |

When changing a route or DTO, update its linked flow ID, acceptance ID, and test ID. New contract versions require compatibility rules and a migration plan.

## 17. Definition of Done

Consider the design complete only when every condition below is satisfied:

- [ ] Diagrams include all actors, gateways, transports, application services, persistence, and broker; zero unlabeled arrows.
- [ ] Sequence diagrams cover telemetry, commands, and reconnect/replay.
- [ ] Every route specifies interaction model, request/response DTOs, auth, and ACK semantics.
- [ ] DTOs clearly specify schema version, IDs, sequence/cursor, timestamps, and units.
- [ ] Rules cover deduplication, idempotency, sequence gaps, retention, and replay.
- [ ] RSocket Resumption is clearly distinguished from durable event-store replay.
- [ ] Limits are defined for batch count/bytes, in-flight requests, concurrency, and queues.
- [ ] `REQUEST_N` and slow-consumer policies are documented.
- [ ] TLS, principals, route authorization, and tenant isolation are specified.
- [ ] Every AC/NFR criterion has a measurement method, test ID, and evidence.
- [ ] Fault tests cover post-commit/pre-ACK failures, reconnects, duplicates, and outbox replay.
- [ ] Dashboards, metrics, alerts, and runbooks cover connections, overload, lag, and resource leaks.
- [ ] All assumptions and acceptance thresholds are agreed upon by the team, instructor, and operations.

## 18. Design Review Questions

Before sign-off, the team must be able to explain:

1. Why do heartbeats use FNF while telemetry requires an ACK after persistence?
2. If the server commits a batch and loses the connection before ACKing, how does the device resend without duplicating data?
3. Why do browsers use WebSocket while devices use TCP? Which components configure ports and TLS?
4. Which cursor does the dashboard use to reconnect? How do you prove the replay/live handoff has no gaps?
5. If the same command is sent twice due to a timeout, how do the server and device prevent duplicate execution?
6. Does `REQUEST_N` count payloads or events inside a batch? Where are byte limits enforced?
7. When a device sends too fast, does the system buffer, throttle, reject, or drop per policy?
8. How does `ACCEPTED` ACK differ from `SUCCEEDED`?
9. If the broker delivers an event twice, how does the consumer protect its projection?
10. Which metric reveals whether an error affects a single stream or the entire connection?

If a question cannot be answered with a concrete contract, diagram, and runnable test, the design is not yet specific enough to hand off for implementation.

## References

- [RSocket Protocol — Interaction Models, Flow Control and Resumption](https://rsocket.io/about/protocol/)
- [Spring Framework — RSocket Messaging](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [Spring Boot — RSocket Server Configuration](https://docs.spring.io/spring-boot/reference/messaging/rsocket.html)
- [Project Reactor — Reference Guide](https://projectreactor.io/docs/core/release/reference/)
- [Apache Kafka — Design](https://kafka.apache.org/documentation/#design)
- [RabbitMQ — Reliability](https://www.rabbitmq.com/docs/reliability)
