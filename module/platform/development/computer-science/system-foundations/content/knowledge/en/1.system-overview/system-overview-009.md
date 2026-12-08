# How to Read System Diagrams, Data Flows, and Failure Paths

## 1. Why Do Engineers Need to Read System Diagrams?

A computer system typically consists of many components: applications, processes, servers, databases, queues, networks, caches, and external services. When everything works normally, users see only a single feature. When that feature slows down or fails, engineers must determine which components a request passed through, where data changed, and which component failed to fulfill its responsibility.

System diagrams turn a complex structure into a shared model for communication. They show:

- Which components exist and each component's primary responsibility.
- Where data flows from and to, and over which protocol or mechanism.
- Which component calls which, and in what order.
- Which boundaries separate ownership, networks, processes, or trust zones.
- When one step fails, how errors can propagate to subsequent steps.

A good diagram does not need to depict every detail. It needs to answer the specific question being asked. High-level architecture diagrams help clarify major blocks; sequence diagrams suit call ordering; deployment diagrams locate where components run; data flow diagrams clarify where data is read, transformed, and stored.

In **Computer Science System Foundations**, this skill ties together computer architecture, operating systems, networking, storage, processes, distributed systems, and operations. Knowing how to read diagrams lets learners explain how a request traverses a system and trace failures from evidence.

## 2. Start with the Question, Not the Drawing

Before reading or drawing a diagram, identify the question to answer.

| Question | Typically Appropriate Diagram |
|---|---|
| Which subsystems exist and who uses them? | System context / context diagram |
| Which services, processes, and data stores make up the app? | Container / component diagram |
| In what order does a request traverse components? | Sequence diagram |
| Where is data created, transformed, stored, and transmitted? | Data flow diagram |
| On which machines, nodes, or network zones do components run? | Deployment diagram |
| How does a component change states? | State machine diagram |
| Along which dependencies can failures propagate? | Dependency graph / failure propagation diagram |

Naming and notation vary across teams and tools. Always read the legend and scope of a diagram before drawing conclusions from its shapes.

A diagram without stated scope can mislead. For instance, an arrow from an API to a database might mean a read query, a write operation, a persistent connection, or a logical dependency. Look for labels or accompanying docs to confirm the exact meaning.

## 3. Distinguishing Context, Component, and Deployment Diagrams

Architecture can be viewed at multiple zoom levels.

### 3.1. System Context Diagram

A context diagram places the system in its surrounding environment: users, organizations, external systems, and primary interactions.

Example:

~~~mermaid
flowchart LR
    U["User"]
    S["Ordering System"]
    P["Payment Gateway"]
    W["Shipping Carrier"]
    N["Notification Service"]
    U -->|"Create and track orders"| S
    S -->|"Request payment"| P
    S -->|"Create delivery request"| W
    S -->|"Send notifications"| N
~~~

This diagram answers who the system communicates with. It does not specify which database is queried, which HTTP endpoints are called, or which processes handle a request.

### 3.2. Component Diagram

A component diagram zooms into a system or application. It can show APIs, business modules, schedulers, caches, database adapters, and internal services.

~~~mermaid
flowchart TD
    A["API Gateway"]
    B["Order Service"]
    C["Inventory Service"]
    D[("Order Database")]
    E[("Inventory Database")]
    A --> B
    B --> C
    B --> D
    C --> E
~~~

Component diagrams clarify responsibilities and logical dependencies. They do not necessarily indicate which physical or virtual machine hosts each component.

### 3.3. Deployment Diagram

A deployment diagram maps software onto infrastructure: virtual machines, nodes, container runtimes, subnets, load balancers, storage, and availability zones.

~~~mermaid
flowchart TB
    Internet["Internet"]
    LB["Load Balancer"]
    subgraph AppZone["Application Zone"]
        A1["App instance 1"]
        A2["App instance 2"]
    end
    subgraph DataZone["Data Zone"]
        DB[("Database primary")]
        R[("Read replica")]
    end
    Internet --> LB
    LB --> A1
    LB --> A2
    A1 --> DB
    A2 --> DB
    DB --> R
~~~

Avoid mixing all three zoom levels into one diagram if it makes the picture unreadable. One application can deploy as many instances; one instance can house many modules; one system can integrate with many external systems.

## 4. Note on the Word "Container" in Architecture Diagrams

In the C4 Model, **container** means a runnable or data-storing unit, such as a web application, API service, or database. It does not necessarily mean a Docker container or Kubernetes container.

In deployment or infrastructure diagrams, container may refer to a concrete packaging technology like an OCI container. When reading diagrams, check the context and legend to avoid confusing an architectural unit with process packaging.

Also distinguish:

- **Component:** a part of an application with a clear responsibility.
- **Process:** a running OS process with its own address space and resources.
- **Container runtime unit:** a process packaging environment per deployment technology.
- **Host / node:** physical or virtual machine providing execution resources.

One component does not necessarily map one-to-one to one process; a single process can host many components.

## 5. Read Boundaries Before Reading Arrows

Boundaries mark where responsibility, ownership, or trust models change. Common boundary types:

- **Process boundary:** the two sides run in separate processes.
- **Host boundary:** data travels from one machine to another.
- **Network boundary:** data crosses a network or zone with different policies.
- **Trust boundary:** data crosses from one trust zone to another with a different trust level.
- **Storage boundary:** data moves from volatile memory to persistent storage.
- **Administrative boundary:** two systems belong to different teams or organizations.

For example, a function call between two modules in the same process differs fundamentally from an HTTP request over a network. A function call shares an address space and needs no serialization; an HTTP request requires data encoding, transport, timeouts, and network error handling.

~~~mermaid
flowchart LR
    subgraph Client["User Device"]
        B["Browser"]
    end
    subgraph Public["Public Edge Zone"]
        W["Web Gateway"]
    end
    subgraph Private["Internal Service Zone"]
        A["Application Service"]
    end
    subgraph Data["Data Zone"]
        DB[("Database")]
    end
    B -->|"HTTPS"| W
    W -->|"Internal RPC"| A
    A -->|"SQL over private link"| DB
~~~

Every boundary is a checkpoint for authentication, authorization, encryption, rate limiting, and error handling.

## 6. How to Read Arrows and Data Flow Labels

Arrows generally depict data movement direction or dependency direction. Exact meaning must come from labels.

A clear flow label should convey details such as:

- Source and destination.
- Data or event type.
- Protocol or transport mechanism.
- Synchronous or asynchronous semantics.
- Whether authentication, encryption, or permission checks occur at the boundary.
- Timing or conditions under which data is sent.

For instance, **POST /orders, HTTPS, synchronous** is far more informative than an unlabeled arrow. **OrderCreated event, queue, asynchronous** tells readers it is a message pushed to a queue, not a call blocking until a consumer finishes.

Do not assume every arrow points the same way as the response path. A request-response exchange has at least two logical directions: the request going to the server and the response returning to the client. Diagrams can draw two separate arrows or use a sequence diagram to show both clearly.

## 7. Distinguishing Data Flow and Control Flow

**Data flow** describes how data moves, gets transformed, or gets stored.

**Control flow** describes which step runs next, which conditions govern branching, and which component orchestrates execution.

For example, in a checkout workflow:

- Data: order ID, amount, payment token, transaction result.
- Control: validate cart, reserve inventory, call payment gateway, confirm order or compensate.

A diagram showing only data arrows may hide error branches. A diagram showing only control steps may hide where sensitive data travels across components.

When investigating incidents, ask both questions: which data passed through, and which control branch executed?

### 7.1. Notation in Classic Data Flow Diagrams

In a classic Data Flow Diagram (DFD), four symbol types commonly appear:

- **External entity:** an actor or system outside the modeled scope, such as a user or payment gateway.
- **Process:** a step receiving data, transforming it, and producing outputs.
- **Data store:** a place holding data, such as a database or file repository.
- **Data flow:** a named arrow depicting data moving between entities, processes, and stores.

Different schools draw processes as circles, rounded rectangles, or other shapes; data stores also vary visually. Rely on the diagram's legend rather than shape guesses. A DFD focuses on how data is transformed and stored; it usually does not depict exact chronological ordering like a sequence diagram.

DFDs can be decomposed by level: a context diagram depicts the system as one high-level process with external entities; lower levels break that process into smaller processes. When decomposing, keep inputs and outputs balanced between parent and child diagrams so data neither vanishes nor appears from nowhere.

## 8. Reading Synchronous and Asynchronous Flows

### 8.1. Synchronous Flow

In synchronous communication, the caller normally waits for an operation's result before proceeding with dependent steps.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant D as Database
    C->>A: Send request
    A->>D: Query
    D-->>A: Result
    A-->>C: Response
~~~

This path is straightforward to trace because request and response sit within a single processing chain. However, response time depends on sequential waits. If the database slows down, the API holds connections and resources longer.

### 8.2. Asynchronous Flow

In asynchronous communication, a producer submits work or an event and can proceed before a consumer finishes processing it.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Order API
    participant Q as Message Queue
    participant W as Worker
    participant D as Database
    C->>A: Create order
    A->>D: Save Pending state
    A->>Q: Publish OrderCreated
    Q-->>A: Broker acks message receipt
    A-->>C: Return order ID
    Q->>W: Deliver message
    W->>D: Process and update order
~~~

An acknowledgment from the broker only confirms the broker accepted the message under configured guarantees. It does not prove the worker succeeded in business processing.

Asynchrony decouples producer and consumer speeds, yet introduces intermediate states, retries, duplicate delivery, dead-letter queues, and convergence lag.

## 9. Reading Sequence Diagrams Over Time

Sequence diagrams depict interactions along a vertical timeline. Each participant is a component; the vertical dashed line is its lifeline; arrows represent messages or calls.

Common symbols:

- Solid arrow: call or message sent.
- Dashed arrow: reply or return message in many conventions.
- Activation bar: interval during which a participant is actively executing work.
- `alt`: conditional branches.
- `opt`: optional branch.
- `loop`: repeated section.
- `par`: parallel branches.
- `Note`: annotation on conditions or behavior.

Example with success and failure branches:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant P as Payment Service
    C->>A: POST /checkout
    A->>P: Authorize payment
    alt Payment succeeds
        P-->>A: Approved
        A-->>C: 201 Created
    else Payment declined
        P-->>A: Declined
        A-->>C: 402 Payment Required
    else Timeout
        P--xA: No response before deadline
        A-->>C: 504 Gateway Timeout
    end
~~~

When reading, inspect timeout branches closely. A timeout does not guarantee the server-side operation never happened. The server may have processed and committed while the response got lost in transit.

## 10. Tracing Data Across Representations

Data frequently changes shape as it moves through a system:

1. User enters data in the UI.
2. Client serializes into JSON or a request format.
3. API decodes and validates the payload.
4. Service converts into domain objects.
5. Repository translates into database statements.
6. Database persists as records or pages.
7. Events are serialized for transmission via a broker.
8. Consumers decode and update downstream systems.

Each transformation can introduce bugs:

- Dropped fields or mismatched field names.
- Unit mismatches, e.g., milliseconds interpreted as seconds.
- Encoding or timezone mismatches.
- Loss of numeric precision.
- Incompatible schema versions.
- Incomplete enum or status mappings.
- Writing to the database without publishing the event, or vice versa.

A data flow diagram should indicate where validation, serialization, transformation, persistence, and publishing occur when those steps matter to the question at hand.

## 11. Classifying Data by Sensitivity

Not all data passing through a system can be logged or sent to every component.

Common sensitivity tiers:

- Public data.
- Internal data.
- Personal data.
- Authentication secrets such as passwords, API tokens, or private keys.
- Financial data or data subject to special protection requirements.

When drawing a data flow diagram, mark flows carrying sensitive data and the boundaries they cross. This supports checking TLS, encryption at rest, access controls, masking, retention, and audit logging.

Never log raw tokens, passwords, or private keys merely for debugging convenience. Use request IDs or trace IDs for correlation instead of secrets.

## 12. Reading Dependency Graphs to Understand Failure Paths

A dependency graph shows which components depend on which other components to finish work.

~~~mermaid
flowchart LR
    U["Client"]
    G["API Gateway"]
    O["Order Service"]
    I["Inventory Service"]
    P["Payment Service"]
    D[("Order DB")]
    Q[["Event Queue"]]
    W["Notification Worker"]
    U --> G
    G --> O
    O --> D
    O --> I
    O --> P
    O --> Q
    Q --> W
~~~

If the Payment Service fails, order creation fails if payment is a synchronous required step. If the Notification Worker fails, the order may still succeed while notifications arrive late. The two failures have different impacts because of their positions in the dependency graph.

A component on the critical synchronous path directly affects request completion. A background-work component may only delay or omit an auxiliary task.

## 13. Failure Domains: Faults Are Often Scoped to a Blast Radius

A **failure domain** is the set of components that can fail together due to a shared underlying incident.

Examples:

- One process crashes while the host stays healthy.
- One host loses power, affecting every process on it.
- One rack or availability zone fails, affecting multiple hosts.
- One subnet suffers routing errors, affecting services using it.
- One leaked credential compromises every service sharing it.
- One failing database cluster disrupts multiple dependent apps.

Redundancy only works if redundant copies do not share a single failure domain. Two instances on the same host offer no protection if that host loses power. Two replicas in the same network zone offer no protection if that zone becomes isolated.

When reading deployment diagrams, inspect which failure domains hold the replicas, and whether they share power, networking, storage, credentials, or a control plane.

## 14. Distinguishing Local, Dependency, and Cascading Failures

- **Local failure:** one component fails while other components keep working.
- **Dependency failure:** a component cannot finish work because an upstream service it needs is failing.
- **Cascading failure:** failure in one component overloads or breaks others, triggering a wider chain reaction.

For example, a slow database causes the API to hold many pending requests. The connection pool fills up; new requests cannot acquire connections. The gateway times out and retries; retries add even more load to the API and database. A database slowdown turns into a system-wide outage.

~~~mermaid
flowchart TD
    D["Database slow"]
    P["API holds connections long"]
    C["Connection pool exhausted"]
    T["Requests time out"]
    R["Clients retry"]
    L["Load increases further"]
    D --> P --> C --> T --> R --> L
    L --> D
~~~

Failure paths often contain feedback loops. Reading only Gateway logs reveals timeouts and retries while hiding the root cause in the database or connection pool.

## 15. Reading Failure Paths Along a Causal Chain

A helpful technique is separating an incident into stages:

1. **Trigger:** initiating event, e.g., a node loses connectivity.
2. **Fault:** defect or failure inside a component, e.g., socket fails to connect.
3. **Error state:** invalid or missing state produced.
4. **Propagation:** error spreads to dependent components.
5. **Symptom:** user-visible manifestation, e.g., HTTP 503.
6. **Impact:** ultimate consequence, e.g., users cannot place orders.

Stages do not always appear in a neat visible order. A fault can be masked by retries or fallbacks, and symptoms may surface later than the trigger.

Example:

~~~text
Trigger: network packet loss spikes
Fault: database connections time out
Error: transaction fails to complete before deadline
Propagation: API holds requests and pool slots
Symptom: p99 spikes, followed by 503s
Impact: users cannot complete checkout
~~~

Distinguishing causes from symptoms prevents blindly raising timeouts or restarting services without fixing the underlying fault.

## 16. Timeouts, Retries, and Ambiguous Outcomes

A timeout only states that the caller did not receive a response within its allotted window. It does not prove the server-side operation failed.

Example:

1. Client sends a payment request.
2. Payment Service receives it and calls the provider.
3. Provider processes it successfully.
4. Response is lost or arrives after the deadline.
5. Client receives a timeout.

If the client retries a non-idempotent request, duplicate transactions can occur. Diagrams should therefore show where idempotency keys are generated, where outcomes are stored, and where retry decisions happen.

A retry policy must define:

- Which errors are retryable.
- Maximum attempt count.
- Overall deadline and per-attempt timeout.
- Backoff and jitter.
- Idempotency or deduplication mechanisms.
- Stop conditions and final error reporting.

Never retry infinitely. Retries can overwhelm an already degraded service.

## 17. Reading Transaction Flows and Commit Boundaries

A request may span multiple steps while only some are durably committed.

Example order creation:

1. Validate input.
2. Reserve inventory.
3. Create payment transaction.
4. Persist order record.
5. Publish event.
6. Send notification.

If each step uses a separate system, the whole workflow may not sit inside a single ACID transaction. A failure after step 3 can leave partial intermediate state.

When reading diagrams, mark:

- Points where data is durably committed.
- Points producing external side effects.
- Points safe to retry.
- Points requiring compensation or rollback.
- Points where state may be temporarily inconsistent.

The transactional outbox pattern writes business data and outgoing event records in the same database transaction; a separate relay process later publishes events to the broker. This reduces the risk of saving an order while losing the event between two independent writes. Consumers still need to handle duplicates safely.

## 18. Queues, At-Least-Once Delivery, and Duplicates

A message broker may redeliver a message if the consumer fails to acknowledge in time, crashes, or leaves the broker uncertain whether processing finished.

Under **at-least-once** semantics, a message can be delivered multiple times. Consumers must be idempotent or use deduplication keys.

Diagram:

~~~mermaid
sequenceDiagram
    participant Q as Queue
    participant W as Worker
    participant D as Database
    Q->>W: Deliver message M
    W->>D: Write result
    D-->>W: Commit succeeds
    Note over W: Worker crashes before ACK
    Q->>W: Redeliver message M
    W->>D: Check idempotency key
    D-->>W: Already processed
    W-->>Q: ACK
~~~

If the worker commits results and crashes before ACKing, the broker redelivers the message. Without idempotency, side effects occur twice.

When reading queue diagrams, locate ACKs, retries, visibility timeouts, dead-letter queues, ordering rules, and where processed state is stored.

## 19. Backpressure and Unbounded Queue Growth

If producers create work faster than consumers process it, queue depth grows. This increases memory usage, wait times, and message age.

Backpressure slows or throttles producers when consumers fall behind. Common techniques:

- Bounding pending message counts.
- Bounding consumer concurrency.
- Rejecting or returning overload codes when queues fill.
- Throttling intake rates.
- Using bounded queues with intentional drop policies for droppable data.
- Scaling consumers when resources allow and downstream dependencies are not bottlenecked.

An unbounded queue can mask overload temporarily before causing massive latency or out-of-memory crashes. When drawing data flows, show queue bounds and behavior when full.

## 20. Observability: Using Logs, Metrics, and Traces Together

The three observability signals answer different questions:

| Signal | Question Answered | Example |
|---|---|---|
| Logs | What happened at a specific moment? | Database timeout, authentication error |
| Metrics | How often or how severely is something occurring? | Error rate, p99, queue depth |
| Traces | Which components did a request visit and where was time spent? | Gateway 5 ms, API 40 ms, DB 800 ms |

No single signal replaces the other two. Metrics detect anomalies; traces show request paths; logs supply event details within spans.

Telemetry must carry timestamps, service names, environments, and correlation fields. Machine clocks must be synchronized well enough to order events; within a single process, measure durations using monotonic clocks to avoid skew from wall-clock adjustments.

## 21. Trace IDs, Spans, and Context Propagation

Distributed tracing models a request across services as a trace made up of spans.

- **Trace:** the full journey of a request or logical unit of work.
- **Span:** a single operation with start/end timestamps, attributes, and parent-child relationships.
- **Trace ID:** shared identifier for the trace.
- **Span ID:** identifier for one span.
- **Parent span:** the span that invoked or created the current span.
- **Context propagation:** passing trace context across HTTP headers, message metadata, or equivalent mechanisms.

~~~mermaid
flowchart LR
    A["Gateway<br/>Span A"]
    B["Order API<br/>Span B"]
    C["Inventory<br/>Span C"]
    D["Database<br/>Span D"]
    A --> B
    B --> C
    B --> D
~~~

If one service calls another without propagating trace context, the trace breaks. With message queues, trace context must be placed into message metadata so consumers attach related spans.

Do not put secrets or personal data into baggage/trace attributes without clear justification and policy controls.

## 22. Reading Waterfall Traces to Find Slow Segments

A waterfall trace displays spans along a timeline. A single request might include:

- DNS lookup.
- TCP connect.
- TLS handshake.
- Waiting on a connection pool.
- Calling a downstream service.
- Querying a database.
- Reading/writing object storage.
- Serializing the response.

If total duration is 1.2 seconds and a database span takes 900 ms, investigate the database or its access path. If waiting on the connection pool takes 700 ms while the query itself takes 20 ms, the issue likely lies in pool limits or connections held too long.

Keep in mind:

- Parent spans typically encompass child span durations; do not blindly sum all spans.
- Parallel spans can overlap in time.
- Trace sampling may skip some requests.
- Missing spans can stem from missing instrumentation, lost context, or sampling.
- Network time measured at the caller can include queuing and server wait time.

Do not diagnose root causes from a single trace alone. Correlate multiple traces, metrics, and logs within the same time window.

## 23. Designing Logs for Tracing

Structured logs aid filtering and correlation. A log record might contain:

~~~json
{
  "timestamp": "2026-11-29T10:15:30.120Z",
  "level": "ERROR",
  "service": "order-api",
  "environment": "production",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "request_id": "req-8f31",
  "operation": "create_order",
  "dependency": "payment-service",
  "error_code": "UPSTREAM_TIMEOUT",
  "duration_ms": 1500
}
~~~

Structured fields let you pull all logs for a request, filter by service, or group errors. Avoid logging unstructured prose strings and expecting reliable queries.

Avoid logging secrets, authorization headers, cookies, private keys, or unnecessary personal data. Apply appropriate retention, access control, and masking.

## 24. Metrics and Cardinality

Metrics reveal trends and blast radius. Common metrics include:

- Request rate.
- Error rate.
- Latency histograms and p50/p95/p99.
- CPU, memory, file descriptor, and connection pool usage.
- Queue depth and message age.
- Retry counts.
- Database connection wait times.
- Thread pool or worker pool saturation.

Do not attach high-cardinality labels like request ID, user ID, or trace ID to metrics. That can spawn millions of time series, inflate costs, and overload monitoring systems. Such identifiers belong in logs or traces.

Metrics should use bounded labels such as service, route template, status class, region, or dependency name. Use route templates rather than raw URLs containing dynamic IDs to prevent cardinality explosions.

## 25. Classifying Errors to Choose the Right Action

Not every error should be retried or mapped to the same status code.

| Error Category | Example | Typical Action Considered |
|---|---|---|
| Validation | Missing field, bad format | Return client error; do not retry |
| Authentication | Expired or invalid token | Require re-authentication per policy |
| Authorization | Insufficient permissions | Deny; do not retry |
| Not found | Resource does not exist | Verify identifier or state |
| Conflict | Version mismatch, idempotency conflict | Read current state and resolve in business logic |
| Rate limit | Quota exceeded | Back off as instructed or shed load |
| Dependency timeout | Upstream service unresponsive | Bounded retry if operation is safe |
| Resource exhaustion | Out of connections, RAM, or disk | Shed load, restore capacity |
| Internal bug | Null dereference, violated invariant | Log, investigate, and fix bug |

An HTTP status or error code captures only part of the semantics. For instance, 503 can stem from overload or an unavailable dependency; inspect logs and traces to identify the cause.

## 26. Tracing an Incident from Symptom to Root Cause

When users report a failing feature, follow this sequence:

1. Clarify the affected operation, timestamp, user scope, and environment.
2. Check metrics to confirm when error rates, latency, or resource usage shifted.
3. Grab a request ID or trace ID from a failing request.
4. Read the trace chronologically to spot the first slow or failing span.
5. Open logs for the relevant service and span to inspect error codes, dependencies, and state.
6. Check recent deployments, config edits, schema changes, or traffic shifts around the start time.
7. Cross-reference dependency graphs and failure domains to scope impact.
8. Separate root fault, propagated failures, and secondary symptoms.
9. Apply reversible mitigations, such as rollbacks, reducing concurrency, or disabling non-essential dependencies.
10. Once stable, reproduce the bug and add tests, alerts, or protective limits.

Do not begin by restarting every service. Restarts can wipe volatile clues, drop in-flight requests, or mask configuration bugs.

## 27. Integrated Example: Order Creation Request Times Out

Suppose a user clicks "Create Order" and gets a timeout error. The path might look like:

~~~mermaid
sequenceDiagram
    participant U as Browser
    participant G as API Gateway
    participant O as Order Service
    participant I as Inventory
    participant P as Payment
    participant D as Order DB
    U->>G: POST /orders
    G->>O: Forward request
    O->>I: Reserve stock
    I-->>O: Reserved
    O->>P: Authorize payment
    Note over P: Slow processing
    P--xO: Response arrives after deadline
    O-->>G: Timeout / unknown outcome
    G-->>U: 504 Gateway Timeout
~~~

Questions to answer:

- Did Inventory reserve the stock?
- Did Payment capture funds or is it still processing?
- Did Order DB write the order?
- Did the Gateway time out on its own deadline or did Order Service time out first?
- Was the Payment response lost or did the provider fail to finish?
- Could a retry create a duplicate charge?

Investigation steps:

1. Look up the request's trace ID.
2. Check if the Inventory span succeeded.
3. Check whether the Payment span timed out, retried, or received a late response.
4. Check Payment Service logs by idempotency key.
5. Check transaction status at the payment provider.
6. Check Order DB to see if the order is Pending, Confirmed, or Failed.
7. Compare commit timestamps against when the Gateway returned 504.

A user may see a timeout even though payment succeeded. Systems need status-query APIs or reconciliation processes rather than telling users to blindly resubmit an unsafe operation.

## 28. Drawing Diagrams for Investigation: Practical Guidelines

When creating diagrams to help teams investigate:

- Name components after stable service names or responsibilities.
- Mark process, host, network, trust, and ownership boundaries where meaningful.
- Label arrows with data type, protocol, and sync/async style.
- Highlight persistent stores, queues, caches, and side-effect points.
- Show success, timeout, retry, and fallback paths if they affect behavior.
- Show failure domains and redundant replicas.
- Include version or last-updated date so readers know if the diagram is current.
- Separate high-level overview diagrams from detailed sequence diagrams.
- Use consistent color or symbol conventions with a legend.
- Omit implementation details that do not help answer the diagram's question.

Operational diagrams must match reality. If a service was split, a database swapped, or a queue removed, stale diagrams can send investigations down the wrong path.

## 29. Common Mistakes When Reading Diagrams

- **Treating every arrow as a synchronous call:** message queues and event buses have different semantics from request-response.
- **Ignoring the response path:** requests reach the server, yet failures can happen on the return path.
- **Confusing logical diagrams with deployment diagrams:** two boxes on a logical chart might share a process or host.
- **Omitting trust boundaries:** sensitive data might traverse untrusted zones unchecked.
- **Treating a broker ACK as completed business work:** ACKs may confirm receipt only.
- **Omitting commit points:** unclear whether an operation had durable effects.
- **Equating timeout with failure:** the outcome may be unknown.
- **Overlooking retries and duplicates:** one fault can produce repeated side effects.
- **Ignoring failure domains:** replicas might fail together in one incident.
- **Reading only logs of the service returning the error:** the root cause may sit in a downstream dependency.
- **Summing every span duration:** parallel and parent-child spans overlap.
- **Using request IDs as metric labels:** causes cardinality explosions.
- **Relying on outdated diagrams:** components and paths evolved while docs stayed stale.

## 30. Checklist for Reading a System Diagram

When handed a new diagram, ask:

1. Which question does this diagram answer, and what is its scope?
2. Does each box represent a system, service, process, component, or deployment node?
3. Which boundaries are process, host, network, trust, or storage boundaries?
4. Do arrows show data flow, control flow, dependencies, or messages?
5. What are the protocols and sync/async semantics?
6. Which paths do requests and responses follow?
7. Where is data validated, transformed, cached, and committed?
8. Which components are hard dependencies, and which are auxiliary work?
9. Where are timeouts, retries, queues, and duplicates handled?
10. Which failure domains can take down multiple components together?
11. How can trace IDs, request IDs, logs, and metrics link the steps?
12. When was the diagram last updated, and does it reflect current deployment?

## 31. Key Takeaways

- Choose diagram types by question: context, component, deployment, data flow, sequence, or state machine.
- Read scope, legend, and boundaries before interpreting arrows.
- Distinguish systems, components, processes, containers, and hosts.
- Data flow describes how data moves; control flow describes execution order and branching.
- Synchronous flows make callers wait; asynchronous flows create intermediate states and require handling duplicates/retries.
- Sequence diagrams clarify request ordering, responses, timeouts, and error branches.
- Dependency graphs reveal critical-path components and failure propagation paths.
- Failure domains indicate which components can share a single outage.
- Timeouts do not prove server-side operations failed to commit.
- Queues can deliver messages multiple times; consumers need idempotency.
- Logs, metrics, and traces complement each other; trace context must propagate across service boundaries.
- Read waterfall traces to spot slow spans without blindly summing parent and child durations.
- Classify errors before deciding to retry, fall back, or reject.
- Trace from symptoms to root cause using metrics, traces, logs, and data state.
- Keep diagrams updated to match actual architecture and deployment.
