# Designing a Full-System Diagram with Assumptions, Trust Boundaries, and Recovery Plans

In the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module, learners connect data representation, CPU, memory, operating systems, storage, networking, security, virtualization, containers, and distributed systems to explain performance, synchronization, and reliability. This lab synthesizes those layers into one complete system design. The task is to draw an architecture diagram, state explicit assumptions, identify trust boundaries, trace data flows, and describe how the system recovers when components fail.

The goal is not to create a diagram packed with as many boxes as possible. A good diagram helps readers answer: who sends data to whom, which network the data traverses, which components hold privileges over sensitive data, where failure points lie, how failures are detected, and how service is restored.

## 1. Problem Context

Design an online retail platform for a store with a website and mobile app. Users can browse products, log in, place orders, pay through an external provider, and track shipping status. Store staff manage catalog, inventory, and orders via an admin interface.

The system must support these primary flows:

1. Customers open the website or app and load the product catalog.
2. Customers log in, view account info, and place orders.
3. The system checks inventory, reserves stock for the order, and persists the order.
4. An external payment service processes payment and sends results back to the system.
5. Background workers handle post-order tasks, such as notifications and fulfillment requests.
6. Admin staff update products, prices, and order statuses.

This is a reference design for a medium-scale system. When completing the exercise, you may adjust assumptions provided you document the rationale and update flows, trust boundaries, and recovery plans accordingly.

## 2. Documenting Assumptions Before Drawing

A diagram is meaningful only when the designer states what is assumed. Otherwise, readers may mistakenly assume a component is already deployed or a target is guaranteed.

| Category | Illustrative assumption | Impact on design |
|---|---|---|
| Deployment scope | Single geographic region deployed across two availability zones | Tolerates single-AZ outage; does not address full-region disaster |
| Load | Roughly 100 req/s at peak, with short promo spikes | APIs need horizontal scaling; queues and DB connections must be bounded |
| Data | Catalog is read-heavy; orders and inventory require consistent updates | Catalog can be cached; order writes go through DB primary and transactions |
| Latency | Target read API p95 under 300 ms under agreed load | Must measure per endpoint and separate DB, network, and app wait times |
| Availability | 99.9% monthly service target; database RTO at most 60 minutes | Requires monitoring, backups, standby, and recovery drills |
| Data loss | Target RPO at most 5 minutes for committed order data | Must choose replication and WAL/log archiving meeting that target |
| Payments | External payment provider; never store full card numbers | Store only reference tokens/IDs and required transaction states |
| Authentication | Identity provider supporting OIDC; APIs validate tokens | Dedicated trust boundary with identity provider and key management |
| Recovery | Encrypted backups stored with isolated access and periodic restore tests | Backups must reside outside DB primary's failure domain |
| Operations | On-call team, centralized metrics/logs/traces, and config management | Requires operational RBAC and incident response runbooks |

These numbers are illustrative exercise assumptions, not default guarantees or configurations. For instance, a 5-minute RPO holds only if actual replication or log archiving protects data within that window; a daily backup does not meet this RPO. If an organization does not need such a low RPO, a simpler design accepting greater data loss on recovery may be chosen.

### Distinguishing recovery objectives

- **RTO (Recovery Time Objective):** target maximum duration to restore service after an incident.
- **RPO (Recovery Point Objective):** maximum tolerable data loss interval, measured backward from the failure instant.
- **SLO (Service Level Objective):** measurable service target, such as success rate or p95 latency.

RTO and RPO must be defined per data class or service. A catalog website can tolerate slightly slower recovery than the order-intake pipeline. Never assign one blanket number to every component without analyzing business impact.

## 3. Functional and Non-Functional Requirements

Before choosing technologies, translate business needs into testable requirements.

### Functional requirements

- Users browse catalogs, search products, and view details.
- Users authenticate and access only their own account data.
- An order preserves prices, quantities, and status at placement time.
- Overselling beyond inventory policy is forbidden.
- Every payment request carries an identifier to prevent duplicate charges on retry.
- Payment results and shipping statuses update via traceable flows.
- Staff perform only admin actions authorized for their roles.

### Non-functional requirements

- **Performance:** measure p50/p95/p99, throughput, and wait times per endpoint.
- **Scalability:** APIs and workers scale instances independently; DB is protected by connection caps.
- **Consistency:** order creation and inventory reservation occur in one transaction; payment status updates via controlled events.
- **Security:** encrypt data in transit and at rest; least privilege; no secrets inside source code or container images.
- **Reliability:** timeouts, bounded retries, idempotency, backups, and documented recovery procedures.
- **Observability:** requests carry correlation IDs; metrics, logs, and traces follow incidents across components.
- **Operability:** health checks, controlled deployments, rollbacks, and incident runbooks.

## 4. Overall Architecture Diagram

The diagram below illustrates a deployment across two availability zones. Dashed boundaries denote distinct trust zones. This is a logical diagram: in real deployments, some boxes may be cloud-managed services or internal systems.

```mermaid
flowchart TB
    subgraph B0[TB-0: Public devices and networks - untrusted]
        U[Browser / mobile app]
        A[Admin staff]
    end

    subgraph B1[TB-1: Public edge]
        DNS[Public DNS]
        WAF[CDN / WAF / load balancer]
    end

    subgraph B2[TB-2: Private application network]
        GW[Ingress / API gateway]
        subgraph AZ1[Availability Zone A]
            API1[API container A]
            WK1[Worker container A]
        end
        subgraph AZ2[Availability Zone B]
            API2[API container B]
            WK2[Worker container B]
        end
        Q[Message broker / queue]
        R[Outbox relay]
        CACHE[Catalog cache]
    end

    subgraph B3[TB-3: Private data network]
        DBP[(DB primary)]
        DBS[(DB standby / replica)]
        OBJ[(Object storage)]
        BK[(Encrypted backup / PITR logs)]
    end

    subgraph B4[TB-4: External partner systems]
        IDP[Identity provider / OIDC]
        PAY[Payment provider]
        SHIP[Shipping partner]
    end

    subgraph B5[TB-5: Restricted operations plane]
        OBS[Metrics / logs / traces / alerting]
        SEC[Secrets / KMS / configuration]
        OPS[Admin bastion / CI-CD]
    end

    U -->|DNS query| DNS
    DNS -->|A/AAAA/HTTPS answer| U
    A -->|DNS query| DNS
    DNS -->|A/AAAA answer| A
    U -->|HTTPS| WAF
    A -->|VPN + MFA| OPS
    WAF --> GW
    GW --> API1
    GW --> API2
    API1 -->|Internal TLS| DBP
    API2 -->|Internal TLS| DBP
    API1 --> CACHE
    API2 --> CACHE
    DBP -->|Outbox records| R
    R -->|Publish events| Q
    Q --> WK1
    Q --> WK2
    WK1 -->|Internal TLS| DBP
    WK2 -->|Internal TLS| DBP
    DBP -->|Replication| DBS
    DBP -->|Backup / WAL archive| BK
    API1 --> OBJ
    API2 --> OBJ
    U <-->|OIDC redirect / callback| IDP
    API1 -->|JWKS / metadata| IDP
    API2 -->|JWKS / metadata| IDP
    WK1 --> PAY
    WK2 --> PAY
    PAY -->|Webhook HTTPS| WAF
    WK1 --> SHIP
    WK2 --> SHIP
    API1 -.-> OBS
    API2 -.-> OBS
    WK1 -.-> OBS
    WK2 -.-> OBS
    DBP -.-> OBS
    Q -.-> OBS
    SEC -.-> API1
    SEC -.-> API2
    SEC -.-> WK1
    SEC -.-> WK2
    OPS --> GW
    OPS -.-> SEC
```

### How to read the diagram

- Users query public DNS for the edge address, then send HTTPS to the WAF/CDN. WAF/CDN filters requests, blocks common web attacks, and caches public content.
- Ingress/API gateway routes requests to API instances inside the private network. APIs deploy across at least two availability zones so one zone continues serving if the other fails.
- APIs handle synchronous business logic and write authoritative data to DB primary. Caches hold only regenerable data or data with clear expiration policies.
- APIs write outbox events inside the same DB business transaction; an outbox relay publishes events to the message broker so workers process background tasks. Workers can call payment or shipping partners without holding user HTTP requests open throughout.
- DB standby receives replication from primary. Backups and recovery logs are stored in a separate store with isolated access permissions.
- The identity provider and payment provider are external systems sitting outside the application's trust boundary.
- Observability, secrets management, and CI/CD belong to the operations plane. Access to them must be restricted and audited.

Update the diagram if an actual deployment uses a single DB without standby, lacks a broker, or spans only one availability zone. Never draw components as if they exist when outside actual deployment scope.

## 5. Trust Boundaries and Access Controls

A **trust boundary** is where data or commands cross from a zone with one trust level, control scope, or principal to another. Every crossing requires authentication, input validation, least-privilege authorization, and appropriate auditing.

| Boundary | Traffic crossing | Primary risks | Required controls |
|---|---|---|---|
| TB-0 → TB-1: Internet to edge | HTTPS requests from customers and admins | Bots, DDoS, malicious requests, credential stuffing, API abuse | TLS, WAF/rate limits, DDoS protection, request size validation, strong admin auth |
| TB-1 → TB-2: Edge to application | Requests past edge layer | Header spoofing, direct backend access, internal endpoint abuse | Allow only ingress to call APIs; validate trusted headers; service-to-service auth |
| TB-2 → TB-3: Application to data | SQL, cache, messages, object storage | Data leak, SQL injection, over-privileged access, accidental modification/deletion | Private network, TLS, parameterized queries, least-privilege IAM/DB roles, audit logs, encryption at rest |
| TB-2 → TB-4: Application to partners | OIDC, payment API, shipping API, webhooks | Leaked tokens, spoofed endpoints, forged webhooks, partner outages | TLS, issuer/audience checks, secrets management, webhook signatures, timeouts, idempotency |
| TB-5 → other zones: Operations | SSH/console, CI/CD, secrets, config | Admin takeover, unauthorized changes, key leakage | MFA, RBAC, bastion/VPN, change approvals, audit logs, short-lived credentials |
| TB-3 → isolated backups | DB data and recovery logs | Ransomware or DB account deleting backups too | Separate backup credentials, encryption, immutable retention, restore tests |

Never treat a private network as proof that all internal requests are trustworthy. A compromised container can issue malicious queries or requests to other components if network and application permissions are overly broad. Each service needs its own identity and access strictly to resources and actions needed for its role.

### Data classification

| Data class | Examples | Handling |
|---|---|---|
| Public | Product names, descriptions, approved images | Safe to cache publicly; still control integrity and publishing origin |
| Internal | Warehouse status, operational reports | Restricted to authorized internal accounts and services |
| Personal | Names, emails, shipping addresses | Restricted access, encrypted in transit/at rest, minimize logging |
| Auth-sensitive | Password hashes, tokens, API keys, session secrets | Appropriate algorithms and secret stores; never log or bake into images |
| Payment | Payment tokens, partner transaction IDs | Minimize storage scope; never store full card data without dedicated controls |
| Backups | DB snapshots, WAL, object versions | Encrypted, restricted permissions, stored across failure domains, retention controlled |

## 6. Web Access and Order Placement Flows

### Website access

1. Browser parses the HTTPS URL and queries DNS if no valid cached entry exists.
2. Browser establishes TCP/TLS for HTTP/1.1 or HTTP/2, or QUIC/TLS 1.3 for HTTP/3 if supported.
3. WAF/CDN inspects the request and may serve static content from cache. Dynamic requests forward to the API gateway.
4. API validates token, checks authorization, and queries cache or DB primary depending on data type.
5. API returns HTTP status, headers, and body. Browser continues fetching static assets or calling additional APIs.

### Order placement and payment

Order placement is critical because duplicate orders, overselling stock, and double charging must be prevented. A reference design:

```mermaid
sequenceDiagram
    participant C as Client
    participant API as Order API
    participant DB as DB Primary
    participant R as Outbox Relay
    participant Q as Message Broker
    participant W as Payment Worker
    participant P as Payment Provider

    C->>API: POST /orders + idempotency key
    API->>API: Validate token, validate request
    API->>DB: BEGIN transaction
    API->>DB: Check/reserve inventory, create PENDING order
    API->>DB: Write event to outbox
    API->>DB: COMMIT
    API-->>C: 202 Accepted + order ID
    R->>DB: Read unpublished outbox
    R->>Q: Publish OrderCreated
    Q-->>R: ACK publish
    R->>DB: Mark event published
    Q->>W: Deliver OrderCreated
    W->>P: Create payment with idempotency key
    P-->>W: Payment reference / provisional result
    W->>DB: Update payment status
    W->>Q: ACK message after saving result
    P-->>API: Final result webhook (if used)
    API->>API: Verify signature and deduplicate
    API->>DB: Update order/payment status
```

This diagram illustrates a logical flow. Depending on the payment provider, outcomes may return synchronously in the API response, asynchronously via webhook, or both. The system must define clear order states, such as `PENDING_PAYMENT`, `PAID`, `PAYMENT_FAILED`, `CANCELLED`, and `FULFILLING`.

### Why use a transactional outbox?

If the API commits an order to the DB and only then sends a message, the process can stop between those two steps. The order then exists without an event ever being sent. If it sends the message first and then the DB transaction rolls back, the worker may process a nonexistent order.

A transactional outbox closes this gap by writing business data and the event record in the same DB transaction. A relay reads the outbox and publishes events post-commit. The relay may double-publish if stopped after the broker accepts a message yet before the DB marks it sent; therefore consumers still need idempotency.

Message brokers commonly provide at-least-once delivery under standard configurations. Applications must not assume messages arrive strictly once. Consumers record processed event IDs or idempotency keys, perform conditional state transitions, and ACK only once results are durably stored. Transient errors can be retried; unrecoverable errors after bounded retries should move to a dead-letter queue for investigation.

### Handling uncertain payment outcomes

A timeout calling the payment provider does not prove the transaction failed. The partner may have accepted the request and charged the customer while the response was lost on the network. The worker must query status using the payment reference or resend with the same idempotency key per provider contract. Never initiate a brand-new payment transaction with a different key merely because the previous request timed out.

Never hold a DB transaction open while waiting on external payment APIs. Save `PENDING_PAYMENT`, commit, and then let the worker call the partner. Upon receiving results, the worker or webhook updates state in a new transaction. If payment fails, business workflows can release reserved inventory via a controlled compensating action.

## 7. Mapping System Layers onto the Architecture

A full-system diagram must show which physical and OS resources each logical component rests upon.

| Foundation layer | Components in design | What to document |
|---|---|---|
| CPU & compute | API, workers, DB engine, broker | vCPU counts, concurrency levels, CPU limits, saturation points |
| Memory | App heaps, caches, DB buffers, OS page cache | RAM limits, memory pressure, swap, OOM risks |
| Operating system | VM/nodes running containers, processes, threads, scheduler | File descriptor limits, threads, cgroups, security updates |
| Storage | DB volumes, WAL, object storage, backups | Durability, IOPS, latency, encryption, retention, restore |
| Networking | VPC/subnets, routes, firewalls, TCP/QUIC, DNS | Paths, allowed ports, timeouts, TLS, network failure domains |
| Virtualization/containers | VMs, container images, runtime, orchestrator | Resource requests/limits, health checks, rollouts, isolation |
| Data | DB, cache, queue, object store | Authoritative sources, consistency, TTLs, idempotency |
| Observability | Metrics, logs, traces, alerting | Correlation IDs, dashboards, alert thresholds, log retention |

### Virtual machines and containers

A common choice runs API and worker containers on VMs or nodes managed by an orchestrator. Containers package the application and required libraries; the host kernel still manages processes, memory, networking, and filesystems. A container is not a full VM and does not create an independent kernel.

Configure CPU/memory requests and limits suited to load. Too-low limits cause CPU throttling or OOM kills; missing limits allow one worker to starve sibling workloads. DB data must reside on persistent volumes or a managed DB service; a container's writable layer is normally ephemeral and must never be the sole store for orders.

### Separating durable data from regenerable data

- DB primary stores authoritative business state.
- Cache holds data reloadable from the DB or origin; losing cache must never lose orders.
- Queue holds events awaiting processing; requires proper durability, replication, retention, and dead-letter settings.
- Object storage holds product images, documents, or uploads; requires versioning and lifecycle policies.
- Backups preserve recovery copies independent of the live DB.

## 8. Networking and Protocols Between Components

Draw explicit network paths so readers know which components are allowed to communicate with which.

| Source | Destination | Illustrative protocol | Rules |
|---|---|---|---|
| Browser/app | WAF/CDN | HTTPS over TCP/TLS or QUIC/HTTP/3 | Only required public ports; valid certificates |
| WAF/CDN | Ingress | HTTPS or authenticated private link | Backends never accept direct Internet traffic |
| API | DB primary | DB protocol over TLS | Restricted to required subnets/identities; bounded pool |
| API | Cache | Cache protocol over private network/TLS if supported | No direct Internet exposure |
| API/worker | Broker | Broker protocol with TLS and auth | Separate publish and consume permissions per topic/queue |
| Worker | Payment/shipping provider | HTTPS API | Timeouts, bounded retries, idempotency, certificate verification |
| DB primary | DB standby | Protected replication channel | Allow only identified replication nodes/ports |
| DB/backup agent | Object/backup storage | HTTPS or dedicated storage protocol | Backup principal holds minimal required permissions |
| Node/container | Observability system | Agent/exporter or OTLP | Do not ship secrets or unnecessary personal data |

Never open entire subnets on all ports just so components "connect easily." Network rules should default-deny and explicitly permit required flows. Account for return traffic, health checks, DNS, time synchronization, and administrative paths.

### DNS, TLS, and time synchronization

DNS helps clients discover service addresses, though DNS caches and TTLs must be factored in when switching endpoints. TLS protects channels; internal services can use mutual TLS (mTLS) to authenticate both client and server. Certificates should renew automatically with alerts prior to expiration.

Machines should synchronize clocks via trusted time sources. Timestamps for logs and traces should be stored in UTC while retaining correlation IDs across hosts. System clocks can drift; never rely solely on timestamps across nodes to establish strict global event ordering. For workflows requiring strict order, use sequences, versions, transactions, or appropriate synchronization.

## 9. Data, Consistency, and Sources of Truth

Every data class needs one authoritative source. For example:

| Data | Authoritative source | Replicas or caches |
|---|---|---|
| Orders | DB primary | Read replicas, UI caches if staleness is acceptable |
| Inventory | DB primary or dedicated single-writer inventory service | Cache for reference display only; re-verify at order placement |
| Product catalog | DB primary/CMS | CDN and application caches |
| Product images | Object storage | CDN cache |
| Payment status | Verified outcome from payment provider written to DB | Events and read models |
| Unprocessed events | Broker together with outbox/inbox state | Consumer checkpoints or processed event IDs |

Reads from a read replica can lag behind primary. Flows requiring immediate read-after-write consistency—such as order confirmation pages—can read from primary or use read-your-writes mechanisms. Never treat cache as the source of truth for inventory or balances without corresponding consistency guarantees.

A DB transaction ensures a group of local updates commit or roll back together. When a workflow spans DB, broker, and payment provider, no single ACID transaction wraps the entire system. Use state machines, outbox, idempotency, and compensating actions to handle multi-step processes.

## 10. Performance Analysis and Resource Budgets

Diagrams should note key limits, not just component names. For example:

- APIs enforce concurrent request limits and timeouts to DB, cache, and broker.
- Connection pools per replica must be sized against maximum replica counts, including rollouts and autoscaling.
- Workers cap concurrency so they do not overwhelm the DB or payment provider.
- Queues set length and message-age thresholds; breaching thresholds triggers alerts or throttles producers.
- Caches define TTLs, memory caps, and thundering-herd mitigation on cache misses.
- DB monitors CPU, RAM, IOPS, connections, lock waits, replication lag, and free disk space.
- Object storage and backup jobs cap bandwidth or run on schedules avoiding service disruption.

Little's Law helps estimate concurrent in-flight work:

\[
L = \lambda \times W
\]

If an API receives 100 requests/second and each occupies a worker for 0.2 seconds on average, roughly 20 requests are processing or waiting in that scope on average. This is not the mandatory worker count; measure latency distributions, bursts, queues, and CPU/DB utilization before choosing limits.

If each request holds a DB connection for 50 ms on average and there are 100 DB operations/second, average borrowed connections under a simple model are:

\[
100 \times 0.05 = 5\text{ connections}
\]

Maximum pool size must never be picked solely from averages. Account for peak bursts, long transactions, maximum replicas, and the total DB connection budget. Raising pool limits when the DB is already saturated can worsen query latencies.

### Backpressure and overload

When APIs or workers fall behind load, the system must cap queues, shed load early, or throttle producers. Retries require backoff, jitter, and maximum attempt caps. Immediate retries from thousands of clients can trigger a retry storm.

For queues, monitor:

- Queued message count and age of oldest message.
- Publish rate vs. consume rate.
- Retry counts and dead-letter queue counts.
- Average and p95 consumer processing latency.
- Active consumer count and broker connection errors.

For APIs, monitor request rate, p95/p99 latency, error rate, CPU/RAM saturation, pool wait, timeouts, and retry ratios. For DBs, monitor query latency, connections, locks, I/O, replication lag, and backup status.

## 11. Failure-by-Failure Recovery Plans

Recovery plans must specify detection signals, impact, automated actions, operator actions, and criteria verifying recovery.

| Failure | Detection signals | Impact | Recovery plan |
|---|---|---|---|
| API container crashes | Health checks fail, restart count rises, 5xx rises | Partial request errors or slowdowns | Orchestrator removes instance from load balancer and restarts it; inspect logs, memory limits, and crash cause |
| Availability zone loses connectivity | Zone health checks fail, network timeouts spike | Reduced capacity; some requests fail | Shift traffic to healthy zones; verify remaining capacity and restore nodes once zone stabilizes |
| DB primary fails | DB connections fail, health checks and replication monitors error | Order writes pause | Verify standby freshness, fence old primary, promote standby, update endpoints, and verify consistency before opening writes |
| DB logical bug or accidental deletion | Audits/logs, business reconciliation, or anomaly alerts | Corrupt data despite healthy hosts | Halt offending jobs, preserve evidence, PITR restore to isolated environment, verify, then execute safe data migration |
| Queue unavailable | Publish/consume errors, rising queue lag | Background jobs delayed; outbox grows | Retain events in outbox, restore broker, replay events; idempotent consumers handle duplicates |
| Cache data lost | Cache misses jump, hit ratio drops | Increased load on DB | Warm cache gradually, cap concurrency, and use jittered TTLs to prevent cache stampede |
| Payment provider timeout | Timeouts or indeterminate transaction state | Orders remain pending | Do not start new charge; query status via idempotency key/reference, wait for webhook or reconcile before transitioning state |
| Object storage disruption | Upload/download errors, rising latency | Images/files fail to load | Bounded retries; preserve upload metadata/state; fail over to versioned/replicated copies per storage SLA |
| Credential compromise | IAM alerts, anomalous access patterns | Risk of unauthorized access | Revoke/rotate credentials, isolate principal, inspect audit logs, assess blast radius, and securely re-issue keys |
| Cloud region disaster | Multiple services unreachable simultaneously | Full service outage possible | Activate cross-region DR plan if required by goals; restore data and services in dependency order |

Not every failure should trigger automatic failover. Promoting a DB standby without verifying the old primary's state can cause split-brain or data loss. Procedures require fencing to stop the old primary from accepting writes, checking replication lag, and choosing an appropriate recovery point.

## 12. Backups, Replication, and Data Recovery

These three mechanisms solve distinct problems:

- **Replication** maintains copies on other nodes. It aids failover when the primary node breaks, yet logical errors or accidental deletions replicate to standbys too.
- **Backups** create independent point-in-time recovery copies. They enable recovery from corruption, human error, or broad outages.
- **Point-in-Time Recovery (PITR)** combines base backups with transaction logs (e.g., WAL) to restore to a moment just prior to an error within available log retention.

An illustrative policy:

1. Take scheduled full backups and verify backup completion.
2. Archive WAL or transaction logs continuously to an isolated backup store to achieve the target RPO.
3. Encrypt backups in transit and at rest; separate backup deletion privileges from routine DB admin privileges.
4. Use immutable retention or tamper protection for the required duration.
5. Store copies in a failure domain separate from DB primary; for regional DR, replicate copies to another region.
6. Monitor age of latest backup, log archive lag, storage capacity, and job failures.
7. Run periodic restore drills into an isolated environment; verify data, schema, permissions, and app readability.

A backup job reporting success does not prove the system can recover. Only a completed restore test with verified data proves recoverability. Measure restore duration to verify whether actual RTO meets the objective.

### Illustrative DB recovery sequence

1. Declare the incident and halt write workloads that could worsen corruption.
2. Scope the failure: node failure, zone outage, corrupted data, or compromised credentials.
3. If only primary failed, check standby health, replication lag, and fencing before promoting.
4. If data is logically corrupted, pinpoint the last known-good timestamp and run PITR into an isolated environment.
5. Verify order counts, monetary totals, inventory states, constraints, and referential integrity.
6. Update endpoints/routing, reopen writes gradually, and monitor errors, replication, and latency.
7. Document any data loss, compensating actions needed, and post-incident lessons.

## 13. Application and Background Worker Recovery

### API

- Keep APIs stateless so new instances accept traffic without restoring local in-memory sessions.
- Store sessions or shared state in an appropriate store with TTLs and access control.
- Use readiness probes to route traffic only when ready, and liveness probes to detect wedged processes.
- Deploy via rolling or canary rollouts with health checks and image/config rollback capability.
- Version configurations and released images; never rely on temporary files inside containers.

### Workers and message brokers

- Persist business workflow progress in the DB, not solely in worker RAM.
- Keep consumers idempotent and ACK only after committing outcomes.
- Retry transient errors with backoff/jitter; cap retry attempts.
- Route persistently failing messages to a dead-letter queue with dashboards and replay runbooks.
- After broker recovery, ramp consumer concurrency gradually to avoid slamming DBs and partners with traffic spikes.

### Cache and object storage

- Cache can rebuild from DB; after cache loss, throttle refill concurrency and stagger TTLs with jitter.
- Object storage needs versioning or soft-delete recovery if required by business rules.
- File metadata must stay consistent with upload state; avoid marking files complete before objects are durably stored.

## 14. Observability and Operations

An architecture cannot recover reliably if operators cannot see where failures occur. Systems need three complementary signals:

- **Metrics:** time-series measurements such as request rate, error rate, latency, CPU, RAM, queue lag, DB connections, and replication lag.
- **Logs:** structured events with timestamp, severity, service name, version, request ID, and error details. Never log tokens, passwords, or unnecessary personal data.
- **Traces:** span trees tracking a request across gateway, API, DB, broker, and workers; use trace IDs to link synchronous and asynchronous steps.

### Minimum telemetry baseline

| Component | Metrics to monitor | Example alerts |
|---|---|---|
| Edge/API | Request rate, p95/p99, 4xx/5xx, TLS errors, rate-limit hits | 5xx surge, p99 breaches SLO, certificate errors |
| API container | CPU throttling, memory working set, restarts, OOM kills, worker saturation | Rising restarts/OOMs or growing request queue |
| DB primary | CPU, RAM, I/O latency, connections, lock waits, query latency, free disk | Connections near max, saturated I/O, low disk |
| DB standby | Replication lag, replay status, WAL backlog | Lag exceeds RPO threshold or standby falling behind |
| Broker | Queue depth, oldest message age, publish/consume rates, DLQ | Message age climbing or unusual DLQ spike |
| Workers | Processing latency, retries, failures, concurrency | Sustained elevated error or retry rates |
| Cache | Hit ratio, evictions, memory, latency | Sharp hit-ratio drop driving DB load spike |
| Object/backup | Upload errors, storage usage, last good backup, restore test age | Overdue backups or failed restore drills |
| Security | Login failures, privilege changes, secret accesses, webhook signature failures | Anomalous activity or unauthorized access |

### Correlation IDs and traces

When the API receives a request, generate or validate a request ID. When emitting events, embed the correlation ID and event ID in message metadata. Workers log these IDs across logs and traces. Operators can thus link an order-creation request to its event, payment provider call, and webhook outcome across asynchronous boundaries.

Metrics need bounded labels sufficient for slicing. Avoid putting user IDs, emails, or order IDs into metric labels due to high cardinality; those belong in access-controlled logs and traces with defined retention.

## 15. Deployment, Schema Evolution, and Secrets Management

System design must also cover how new releases safely reach production.

- Container images must build in controlled pipelines, undergo vulnerability scanning, and carry immutable tags/versions.
- Secrets such as DB passwords, API keys, and signing keys are fetched from a secret manager/KMS at runtime; never commit to Git or bake into images.
- CI/CD permissions should be scoped strictly to deploying the target service; production access and sensitive data mutations require separate controls.
- Database migrations should follow backward-compatible patterns: add new structures first, deploy apps supporting both old and new shapes, backfill data, and remove legacy structures only after verification.
- Rolling deploys must drain existing connections, finish in-flight messages, and shut down workers gracefully.
- Maintain application rollback capability; for destructive schema migrations, simple rollbacks may fail, requiring backups and forward-fix plans.

Never allow two concurrently running app versions to use incompatible schemas. Nor should an active key used by the old version be revoked before rollout completes and zero traffic remains on that key.

## 16. Dependency-Ordered Recovery Sequence

During a full-system outage, not every component should restart simultaneously. Define the dependency order:

1. **Core infrastructure:** networking, internal DNS, routing, KMS/secret manager, and admin access paths.
2. **Authoritative data stores:** DB primary or promoted standby; verify write readiness and data integrity.
3. **Brokers and object stores:** restore queues and object storage, inspecting backlogs and retention.
4. **APIs and workers:** start at reduced concurrency, verifying connectivity and health checks.
5. **Edge layer:** reopen traffic incrementally while watching error rates and latency.
6. **Business reconciliation:** verify orders, payments, inventory, pending messages, and incomplete jobs.

This order is a reference framework. If a read-only catalog service can serve from cache during DB recovery, it can come online earlier. However, never enable write flows for orders before the authoritative DB is ready or while payment states cannot be reconciled.

## 17. Practice Exercise: Designing and Refining Your Diagram

Use the online store scenario above or pick an equivalent system. Complete each step and document decisions alongside diagrams in a design spec.

### Step 1 — Write assumptions

Include at minimum:

- Expected user count and peak traffic load.
- Core datasets, growth rate, and read/write profiles.
- Latency and success-rate SLOs.
- RTO/RPO for critical datasets.
- Deployment region and failure domains to tolerate.
- Budget, staffing, and external partner constraints.

Mark which assumptions are measured, which are estimates, and which require confirmation from product owners.

### Step 2 — Draw components and data paths

The diagram must include at minimum:

- Clients, DNS, and public edge.
- Gateway or load balancer.
- Application services and workers.
- DB, cache, queue, and file/object store if needed.
- External systems such as identity or payment providers.
- Backups, observability, and operations plane.

Label arrows with protocols or data types. Distinguish synchronous from asynchronous flows. Separate primary write paths from cache/replica read paths.

### Step 3 — Draw trust boundaries

Mark at minimum: Internet, edge, private application, data, external partners, and operations zones. For every boundary crossing, specify:

- Calling principal and verified identity.
- Data crossing the boundary.
- Encryption and authentication mechanisms.
- Least-privilege permissions granted.
- Audit/log records captured.
- Behavior when authentication or validation fails.

### Step 4 — Trace two business flows

Draw sequence diagrams for:

1. A catalog read request from client through edge, API, cache/DB, back to response.
2. An order request traversing DB transaction, outbox, queue, worker, payment provider, and webhook.

At each step, note where timeouts, retries, duplicate records, or stale reads can happen.

### Step 5 — Build a failure and recovery table

Select at least five incidents, including:

- An application-layer failure.
- A database or storage failure.
- A network or availability-zone failure.
- A queue/worker failure.
- An external partner failure.

For each incident, document detection signals, user impact, automated actions, operator actions, relevant RTO/RPO, and recovery verification criteria.

### Step 6 — Check load and limits

Estimate concurrent requests, DB connections, queue backlogs, and CPU/RAM consumption. Identify saturation points and policies when limits are hit: bounded queues, rate limits, timeouts, capped retries, load shedding, or graceful degradation of non-essential features.

### Step 7 — Test recoverability

Simulate or rehearse: stopping an API container, disconnecting DB primary, pausing the broker, timing out the payment provider, and restoring DB from backup. Record actual times and compare against assumed RTO/RPO.

## 18. Deliverables

A complete design submission should contain:

1. Overall architecture diagram naming components, deployment zones, and data flow directions.
2. Table of assumptions plus functional and non-functional requirements.
3. Trust boundary diagram or table with security controls.
4. Sequence diagrams for at least one read flow and one asynchronous write flow.
5. Table of authoritative data sources, caches, replicas, and consistency policies.
6. Table of failures, detection signals, impacts, and recovery plans.
7. Backup/replication policy, RTO/RPO targets, and restore test evidence.
8. List of required metrics, logs, traces, and alerts.
9. Trade-off notes: costs, remaining single points of failure, load limits, and unverified assumptions.

## 19. Self-Evaluation Criteria

| Criterion | Passing bar |
|---|---|
| Scope | Diagram accurately reflects requirements and assumptions are explicit |
| Data flows | Requests, transactions, and events can be traced end-to-end |
| Trust boundaries | Every boundary crossing enforces auth, authorization, and data validation |
| Data ownership | Clear which component holds write authority and where caches/replicas lag |
| Resource limits | Appropriate bounds on CPU, RAM, connections, queues, and storage |
| Recovery | Concrete actions for node, DB, queue, network, and partner failures |
| Backups | Independent copies and tested restore evidence exist |
| Observability | Metrics, logs, and traces suffice to locate failures and blast radius |
| Operations | Rollout, rollback, secret management, and incident runbooks exist |
| Trade-offs | Remaining limitations and rationale for current choices are documented |

A diagram with many boxes yet missing data paths, identities, trust boundaries, or recovery plans is not a complete design. Conversely, a simpler architecture with fewer boxes can fully satisfy requirements if assumptions are clear, controls are sound, and recovery is verified.

## 20. Common Design Mistakes

- **Drawing boxes without flows:** impossible to tell which API queries which DB, where workers consume messages, or which boundaries data crosses.
- **Assuming a private subnet is secure enough:** without service-to-service authentication and least privilege, one compromised component can pivot laterally.
- **Using cache as the primary data source:** cache loss or staleness can corrupt inventory, payment state, or account data.
- **Publishing messages post-commit without an outbox:** crashing between commit and publish loses events.
- **Assuming exactly-once message delivery:** retries or redeliveries cause duplicate side effects without idempotent consumers.
- **Unbounded retries:** brief outages escalate into retry storms that delay recovery.
- **Failing over DB primary without fencing:** the old primary can keep writing and cause split-brain.
- **Equating replication with backups:** accidental deletions replicate straight to standbys.
- **Never testing restores:** unknown whether backups have complete data, decryption keys, and acceptable restore times.
- **Leaving container resources unbounded:** a buggy worker can exhaust RAM/CPU and impact sibling workloads.
- **Logging sensitive data:** tokens, passwords, or personal data leak into observability pipelines.
- **Omitting correlation IDs:** hard to connect synchronous requests with asynchronous events and workers.

## 21. Self-Check

**Scenario 1:** The API committed an order yet the process stopped before sending the event to the queue. How do you prevent orphaned orders?

**Hint:** Write an outbox record inside the same transaction as the order. A relay reads and republishes unacknowledged events; consumers process idempotently.

**Scenario 2:** A worker's call to the payment provider timed out. How do you avoid double charging?

**Hint:** Keep transaction state indeterminate, reuse the same idempotency key/reference to query status or retry per provider contract, and reconcile before initiating any new operation.

**Scenario 3:** Both DB primary and standby are alive, yet replication lag exceeds RPO. Should standby be promoted automatically right away?

**Hint:** Do not decide solely from node liveness. Check whether primary can still write, fencing guarantees, unapplied log volume, and tolerable data loss. You may have to trade availability against data loss per agreed policy.

**Scenario 4:** Cache was flushed during a deployment and the DB suddenly receives heavy query traffic. What controls protect against overload?

**Hint:** Bounded cache warming, request coalescing, jittered TTLs, rate limits, and protecting the DB via connection pools/backpressure.

**Scenario 5:** A compromised API container can access the DB, broker, and object storage using a single shared account. What design flaw occurred?

**Hint:** Overly broad identity and permissions. Enforce distinct service identities, least privilege per resource and action, key rotation, audit logs, and network restrictions.

**Scenario 6:** DB backups finish nightly, yet the business requires a 5-minute RPO. Does the current design satisfy that requirement?

**Hint:** No. Continuously archive transaction logs/WAL or use suitable replication/backups, monitor archive lag, and verify PITR. Nightly backups remain useful yet cannot alone meet a 5-minute RPO.

Upon completing this lesson, learners should be able to explain how a request traverses the system, where data is protected, which resources can saturate, how failures propagate, and through what procedures service returns to healthy operation. That is how layered knowledge becomes a verifiable, operable, and recoverable system design.
