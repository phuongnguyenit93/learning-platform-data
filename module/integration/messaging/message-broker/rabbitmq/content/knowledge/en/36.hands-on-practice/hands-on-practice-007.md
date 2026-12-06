# Order Processing with Outbox, Inbox, and Idempotent Business Logic

> **Chapter:** Integrated Hands-On Practice  
> **Problem Statement:** Build an order creation and inventory reservation workflow using **PostgreSQL + RabbitMQ + Java/Spring AMQP**, applying **transactional outbox**, **inbox/idempotent consumer**, **publisher confirms**, **mandatory returns**, **ACK after commit**, and controlled **retry/recovery**.
>
> **Execution Scope:** Docker Compose and two Spring Boot processes on a development machine; optionally extended to a RabbitMQ cluster/quorum queue in an isolated staging environment. All data, accounts, and event IDs in this lab are **synthetic**; never run fault-injection commands, data deletion, or broker restarts in production.
>
> **Version Notes:** Java examples target JDK 17+, compatible Spring Boot 3.x / Spring AMQP releases, RabbitMQ 4.x, and PostgreSQL 17. When implementing, **pin exact patches and image digests** and verify API/configuration against the version in use; these examples do not replace production security, performance, or DR reviews.

## 1. Why Are Outbox and Inbox Needed?

An HTTP request to create an order has at least two effects:

1. Write the order to the database.
2. Emit an `OrderCreated` event so the inventory service reserves stock.

If implemented as two independent operations:

```java
orderRepository.save(order);              // DB COMMIT?
rabbitTemplate.convertAndSend(event);     // RabbitMQ accepted?
```

a crash can occur **after the DB commit but before publishing**: the order exists, yet the inventory service never receives the event. If you publish first and the DB transaction rolls back, the inventory service might reserve stock for a non-existent order. And if the broker accepted the message while the client timed out before receiving the confirm, a retry can create **two physical deliveries**.

The **transactional outbox** writes the business change and a "to-be-published" record inside the **same local DB transaction**. A separate dispatcher publishes outbox records using RabbitMQ confirms. The **transactional inbox** writes a processed marker inside the **same transaction** as the consumer's business change. On a duplicate delivery, the consumer recognizes the ID and does not apply the side effect a second time.

The goal is **not exactly-once physical delivery**, but rather:

- Never drop a committed order's publish intent, assuming the DB/outbox is protected and the dispatcher can recover.
- Cross-system delivery may be **at-least-once** and produce **duplicates**.
- One logical event produces **at most one business effect within a local transaction boundary**.
- Provide an auditable basis to reconcile event IDs and investigate `IN_DOUBT` states.
- Avoid distributed transactions / two-phase commit between RabbitMQ and PostgreSQL.

### Learning Outcomes

After this lab, learners will be able to:

1. Design two bounded contexts (`orders` and `inventory`) with separate database ownership.
2. Write the order, idempotency key, and outbox record in a single PostgreSQL transaction.
3. Claim outbox rows with a lease using `FOR UPDATE SKIP LOCKED`, marking published only after confirms + no returns.
4. Preserve the same `eventId` across publish retries, distinguishing attempt IDs from logical IDs.
5. Consume with manual ACK after DB commit; record the inbox marker and update stock in the same transaction.
6. Handle duplicate HTTP requests, duplicate RabbitMQ deliveries, and crashes at every step of the flow.
7. Emit result events (`StockReserved` or `StockRejected`) via outbox so order status transitions to its terminal outcome.
8. Distinguish out-of-stock (business rejection) from transient infrastructure failures without causing retry storms.
9. Use DLX/DLQ/quarantine and approved replays instead of purging queues.
10. Verify producer/consumer SQL invariants, queue routing, redelivery, SLOs, and reconciliation by event IDs.

## 2. Business Requirements and Processing Contract

The HTTP client sends:

```http
POST /orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: web-checkout-12345

{"sku":"BOOK-1","quantity":2}
```

The synchronous API response means **the order was accepted**, not that stock is already reserved:

```json
{
  "orderId": "9b3e457d-bab3-4f6c-a897-dc1e1833c902",
  "status": "CREATED"
}
```

RabbitMQ then handles asynchronous processing:

1. `order-service` creates an order record with `status=CREATED` and an `OrderCreated` outbox record.
2. The order dispatcher publishes the event to `orders.events` with routing key `orders.created`.
3. `inventory-service` consumes the event from `inventory.order-created.q`.
4. Inside **a single inventory DB transaction**, the inbox inserts the new `eventId` and decrements stock if sufficient; creates a reservation and a `StockReserved`/`StockRejected` outbox record.
5. The inventory dispatcher publishes the result to `inventory.events`.
6. `order-service` consumes the result from `orders.inventory-result.q`, deduplicates via inbox, and updates the order to `RESERVED` or `REJECTED` in one transaction.
7. The client polls `GET /orders/{orderId}` or receives an application-layer notification (advanced).

**Business rule:** never automatically "restock/compensate stock" just because a RabbitMQ connection fails. The inventory transaction may already have committed while the ACK was lost; duplicate events are prevented from decrementing stock twice by the inbox and reservation uniqueness.

### What This Lab Does NOT Guarantee

- No atomic transaction spans **both databases and the broker**.
- RabbitMQ confirms are not equivalent to a consumer database commit.
- Durable queues and persistent messages do not replace backups, cluster HA, or RPO.
- A single RabbitMQ node in Compose **has no node-level HA**, even with durable queues.
- API idempotency applies only if the caller **reuses the exact same key** for the same request.
- It does not automatically solve all business sagas (payments, refunds, shipping, cancellation after reservation).

## 3. Overall Architecture

```mermaid
flowchart LR
    HTTP[Checkout HTTP] --> OS[order-service]
    OS --> ODB[(ordersdb)]
    ODB --> OO[(orders outbox)]
    OO --> OD[Orders outbox dispatcher]
    OD -->|confirmed + mandatory| EX1[orders.events topic]
    EX1 --> IQ[inventory.order-created.q]
    IQ --> IS[inventory-service]
    IS --> IDB[(inventorydb)]
    IDB --> IN[inventory inbox + reservations]
    IDB --> IO[(inventory outbox)]
    IO --> ID[Inventory outbox dispatcher]
    ID -->|confirmed + mandatory| EX2[inventory.events topic]
    EX2 --> OQ[orders.inventory-result.q]
    OQ --> OS
    IQ -.-> DLX[errors.dlx + DLQs]
    OQ -.-> DLX
```

Intentional design choices:

- **Each service writes only to its own database.** In this lab, both databases share one PostgreSQL instance to save resources; they are still two distinct **local transactions**, not one global transaction.
- Each messaging direction has an **outbox** and each consumer has an **inbox**.
- RabbitMQ only transports data and confirms publish/delivery; business completion is proven by a **database commit**.
- Every event carries an `eventId` UUID independent of the `orderId` UUID.
- Every HTTP request carries an `Idempotency-Key` to prevent duplicate order creation from HTTP retries.
- DLQs only hold messages that fail processing policies; landing in a DLQ is not business completion.

## 4. Order and Outbox State Machines

### Order State

```mermaid
stateDiagram-v2
    [*] --> CREATED: HTTP request accepted
    CREATED --> RESERVED: StockReserved event processed
    CREATED --> REJECTED: StockRejected event processed
    RESERVED --> [*]
    REJECTED --> [*]
```

Do not allow a late-arriving event to flip `RESERVED` to `REJECTED` or vice versa. One logical result event is deduplicated by the inbox; if **two different, conflicting result events** arrive, raise an incident rather than silently overwriting status.

### Outbox State

```mermaid
stateDiagram-v2
    [*] --> PENDING: local transaction commits
    PENDING --> LEASED: worker claims a batch
    LEASED --> PUBLISHED: confirm ACK and no mandatory return
    LEASED --> PENDING: NACK, return, timeout, failure
    LEASED --> LEASED: worker lease expires, another claim
    PUBLISHED --> [*]
```

- `PENDING`: no successful confirm yet.
- `LEASED`: a dispatcher owns the row for a bounded time window.
- `PUBLISHED`: broker confirmed receipt with **no mandatory return**; the consumer has not necessarily committed yet.
- Lease expiration or a DB update failure after confirm can **republish the same eventId**.
- That is why you need an inbox, not just an outbox.
- Retries need backoff+jitter and an appropriate cap policy; never delete records just because attempts increased.

## 5. Event Envelope with Stable Identity

Use the following JSON contract:

```json
{
  "eventId": "12c22386-f061-4399-9542-156d07c9a5ae",
  "orderId": "9b3e457d-bab3-4f6c-a897-dc1e1833c902",
  "type": "OrderCreated",
  "sku": "BOOK-1",
  "quantity": 2,
  "schemaVersion": 1
}
```

Result events use the same envelope structure, differing only in `eventId` and `type`:

```json
{
  "eventId": "47ba92b9-a76f-45e7-8926-918733c5a98b",
  "orderId": "9b3e457d-bab3-4f6c-a897-dc1e1833c902",
  "type": "StockReserved",
  "sku": "BOOK-1",
  "quantity": 2,
  "schemaVersion": 1
}
```

| Field | Rule |
| --- | --- |
| `eventId` | Stable UUID **across all publish attempts of the same event** |
| `orderId` | Order aggregate identifier shared across both services |
| `type` | `OrderCreated`, `StockReserved`, `StockRejected` |
| `sku` | Order SKU, non-sensitive string in the lab |
| `quantity` | Positive integer |
| `schemaVersion` | Schema version for compatibility checks |
| HTTP `Idempotency-Key` | Request-level key; does not replace `eventId` |
| Attempt/correlation ID | May change on every publish attempt; never used as dedup key |

**Do not** generate a new `eventId` on every outbox retry. If an order is published twice with two fresh IDs, the inbox will treat them as two logical events; reservation uniqueness can still prevent over-reserving, but the pipeline will generate unnecessary conflicts/poison messages.

## 6. Tooling and Prerequisites

| Component | Used in lab |
| --- | --- |
| JDK | 17+; verify compatibility with your Spring Boot version |
| Spring Boot / Spring AMQP | Compatible versions, including `spring-boot-starter-amqp` in Boot 3.x |
| Spring JDBC + PostgreSQL driver | Local transactions, SQL inventory/outbox/inbox |
| RabbitMQ | RabbitMQ 4.x with Management plugin for inspection; single broker in lab |
| PostgreSQL | 17 (two databases `ordersdb` and `inventorydb`) |
| Docker Compose | Broker + DB in containers |
| Maven | Build/run both Spring Boot services |
| curl / HTTP client | Send HTTP requests with `Idempotency-Key` |
| psql or Docker exec psql | Verify invariants and queue-related SQL |
| Metrics / logs | Publisher confirm, return, retry, duplicate, inbox commits, queue ready/unacked |

No cloud account, Kubernetes cluster, or production secrets are required. Ensure your machine has sufficient RAM/disk and ports 5432/5672/15672 are not already occupied by another service.

### Artifact Naming in This Guide

The project layout and snippets `compose.yml`, `schema-orders.sql`, and Java classes below are **sample code in the lesson**, not files created outside the assigned scope.

## 7. Expected Files in the Hands-On Project

```text
orders-inbox-outbox-lab/
  compose.yml
  sql/
    orders.sql
    inventory.sql
  order-service/
    pom.xml
    src/main/resources/application.yml
    src/main/java/lab/orders/
      OrderApplication.java
      OrderController.java
      OrderService.java
      OrderResultListener.java
      OrderResultService.java
    src/main/java/lab/common/
      OrderEvent.java
      OutboxStore.java
      OutboxDispatcher.java
  inventory-service/
    pom.xml
    src/main/resources/application.yml
    src/main/java/lab/inventory/
      InventoryApplication.java
      InventoryListener.java
      InventoryService.java
    src/main/java/lab/common/
      OrderEvent.java
      OutboxStore.java
      OutboxDispatcher.java
  topology-provisioner/
    src/main/java/lab/topology/
      TopologyBootstrap.java
```

In this simplified sample, `lab.common` is **copied in a controlled manner** into each service to avoid requiring Maven multi-module configuration. Production should place schema/serialization contracts in a versioned shared library or contract schemas, while avoiding forcing both services to deploy simultaneously.

## 8. Docker Compose for the Lab Environment

```yaml
services:
  postgres:
    image: postgres:17
    environment:
      POSTGRES_USER: lab
      POSTGRES_PASSWORD: ${PG_PASSWORD:?set PG_PASSWORD first}
      POSTGRES_DB: postgres
    ports:
      - "127.0.0.1:5432:5432"
    volumes:
      - pg_lab_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U lab -d postgres"]
      interval: 5s
      timeout: 3s
      retries: 30

  rabbitmq:
    image: rabbitmq:4-management
    hostname: rabbitmq-lab
    environment:
      RABBITMQ_DEFAULT_USER: lab
      RABBITMQ_DEFAULT_PASS: ${RABBITMQ_PASSWORD:?set RABBITMQ_PASSWORD first}
      RABBITMQ_DEFAULT_VHOST: orders
    ports:
      - "127.0.0.1:5672:5672"
      - "127.0.0.1:15672:15672"
    volumes:
      - rabbitmq_lab_data:/var/lib/rabbitmq
    healthcheck:
      test: ["CMD", "rabbitmq-diagnostics", "-q", "check_running"]
      interval: 5s
      timeout: 5s
      retries: 30

volumes:
  pg_lab_data:
  rabbitmq_lab_data:
```

**Warnings:**

- `postgres:17` and `rabbitmq:4-management` are sample tags for a lab. In production, pin exact patches and tested digests; do not use mutable tags.
- Bind `127.0.0.1` so plaintext AMQP/Management/PostgreSQL are not exposed outside the lab machine.
- Passwords are injected from Compose environment variables; **do not** commit `.env` files containing real secrets.
- The RabbitMQ lab uses user `lab`; production must use separate service accounts (publisher/consumer/provisioner) with least-privilege permissions.
- `check_running` shows the RabbitMQ application is running, **not** that quorum queues, routing, or business SLOs are healthy.
- Never run `docker compose down -v` when you still need outbox/queues for reconciliation; the `-v` flag **deletes volumes**.
- One RabbitMQ node has no node-level HA; this lab verifies **correctness logic**, not quorum failover.

### Start the Lab

```bash
# Linux/macOS. Generate secrets only in the lab session; never paste secrets into tickets.
export PG_PASSWORD='replace-with-strong-lab-password'
export RABBITMQ_PASSWORD='replace-with-strong-lab-password'

docker compose up -d
docker compose ps

# Read-only commands to verify general readiness.
docker compose exec rabbitmq rabbitmq-diagnostics -q listeners
docker compose exec rabbitmq rabbitmq-diagnostics -q alarms
```

On Windows PowerShell, set environment variables with `$env:PG_PASSWORD = '...'` and `$env:RABBITMQ_PASSWORD = '...'` in the current session. Avoid writing passwords into command history or shared files; use a secret provider from your development environment if available.

### Create the Two Databases (Once per Lab)

```bash
docker compose exec -T postgres \
  psql -U lab -d postgres -c 'CREATE DATABASE ordersdb;'

docker compose exec -T postgres \
  psql -U lab -d postgres -c 'CREATE DATABASE inventorydb;'
```

These two `CREATE DATABASE` statements are **not idempotent** if the DB already exists; subsequent runs do not need to re-create them. Use Postgres ACLs to separate users/databases in real systems.

## 9. `ordersdb` Schema: Orders, Inbox, and Outbox

Example `sql/orders.sql`:

```sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    client_request_key TEXT NOT NULL UNIQUE,
    sku TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    status TEXT NOT NULL
      CHECK (status IN ('CREATED','RESERVED','REJECTED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE inbox_events (
    consumer_name TEXT NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE outbox_events (
    id UUID PRIMARY KEY,
    aggregate_id UUID NOT NULL,
    event_type TEXT NOT NULL,
    routing_key TEXT NOT NULL,
    payload JSONB NOT NULL,
    status TEXT NOT NULL DEFAULT 'PENDING'
      CHECK (status IN ('PENDING','LEASED','PUBLISHED')),
    attempts INTEGER NOT NULL DEFAULT 0 CHECK (attempts >= 0),
    next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    lease_owner TEXT,
    lease_until TIMESTAMPTZ,
    published_at TIMESTAMPTZ,
    last_error_code TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX outbox_pending_idx
    ON outbox_events (next_attempt_at, created_at)
    WHERE status = 'PENDING';

CREATE INDEX outbox_lease_idx
    ON outbox_events (lease_until)
    WHERE status = 'LEASED';

CREATE INDEX outbox_order_idx
    ON outbox_events (aggregate_id, created_at);
```

**Table semantics:**

- `orders.client_request_key` unique prevents two HTTP retries from creating two orders.
- `inbox_events` is used by the consumer processing `StockReserved`/`StockRejected` results.
- `outbox_events.id` is the **eventId** preserved across retries.
- `LEASED` includes a lease expiry in case a worker crashes mid-flight.
- `PUBLISHED` rows must not be auto-purged by age without an auditable retention/outbox reconciliation policy.
- Outbox tables may add payload schema hash, trace/correlation, and version fields when production requires them.

## 10. `inventorydb` Schema: Stock, Reservations, Inbox, and Outbox

Example `sql/inventory.sql`:

```sql
CREATE TABLE stock (
    sku TEXT PRIMARY KEY,
    available INTEGER NOT NULL CHECK (available >= 0)
);

CREATE TABLE reservations (
    order_id UUID PRIMARY KEY,
    event_id UUID NOT NULL UNIQUE,
    sku TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    result TEXT NOT NULL CHECK (result IN ('RESERVED','REJECTED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE inbox_events (
    consumer_name TEXT NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE outbox_events (
    id UUID PRIMARY KEY,
    aggregate_id UUID NOT NULL,
    event_type TEXT NOT NULL,
    routing_key TEXT NOT NULL,
    payload JSONB NOT NULL,
    status TEXT NOT NULL DEFAULT 'PENDING'
      CHECK (status IN ('PENDING','LEASED','PUBLISHED')),
    attempts INTEGER NOT NULL DEFAULT 0 CHECK (attempts >= 0),
    next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    lease_owner TEXT,
    lease_until TIMESTAMPTZ,
    published_at TIMESTAMPTZ,
    last_error_code TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX outbox_pending_idx
    ON outbox_events (next_attempt_at, created_at)
    WHERE status = 'PENDING';

CREATE INDEX outbox_lease_idx
    ON outbox_events (lease_until)
    WHERE status = 'LEASED';

INSERT INTO stock (sku, available)
VALUES ('BOOK-1', 10), ('BOOK-2', 0);
```

`stock.available >= 0` is an invariant enforced by the database. `reservations.order_id` unique is the second line of defense: one order cannot reserve stock twice even if upstream emits a duplicate with a different event ID.

### Apply the Schemas

```bash
# Run from the hands-on project directory.
docker compose exec -T postgres \
  psql -v ON_ERROR_STOP=1 -U lab -d ordersdb < sql/orders.sql

docker compose exec -T postgres \
  psql -v ON_ERROR_STOP=1 -U lab -d inventorydb < sql/inventory.sql

# Read-only checks:
docker compose exec -T postgres \
  psql -U lab -d inventorydb -c 'TABLE stock;'
```

The sample `CREATE TABLE` scripts run once; production should use Flyway/Liquibase with versioned migrations, preflight checks, and rollback/forward-fix strategies. Re-running migrations must never silently drop tables "to keep things clean".

## 11. RabbitMQ Topology for Both Messaging Directions

| Resource | Type | Purpose |
| --- | --- | --- |
| `orders` | Virtual host | Isolate lab topology and identities |
| `orders.events` | Topic exchange, durable | Publish `OrderCreated` |
| `inventory.order-created.q` | Durable classic queue (lab) | Receive order events |
| Binding `orders.created` | Topic binding | Route from `orders.events` to inventory queue |
| `inventory.events` | Topic exchange, durable | Publish `StockReserved` or `StockRejected` |
| `orders.inventory-result.q` | Durable classic queue (lab) | Orders receive stock results |
| Binding `inventory.*` | Topic binding | Covers `inventory.reserved` / `inventory.rejected` |
| `errors.dlx` | Direct exchange, durable | Receives rejected deliveries when DLX is configured |
| `inventory.order-created.dlq` | Durable queue | Holds failed inventory messages |
| `orders.inventory-result.dlq` | Durable queue | Holds failed result events |

**Lab decision:** use durable **classic queues** on a single broker to keep startup simple. When moving to a three-node staging cluster, evaluate **quorum queues** with tested placement, majority, policies, and dead-letter strategy. Do not treat a single-node durable classic queue as HA.

### Topology Rules

- Provision before starting dispatch/consume.
- One provisioner owns declarations; avoid having both applications continuously auto-declare with conflicting arguments.
- Never change `x-queue-type` on a queue with data by re-declaring it.
- DLX/DLQ must have real queues and bindings; setting `x-dead-letter-exchange` alone is not enough.
- Never publish test messages into a production exchange "for a quick check".

## 12. Bootstrap Topology with Java Client (One-Time Run)

You can use a small Java class with `com.rabbitmq:amqp-client`, run in the lab project with `configure` permissions:

```java
package lab.topology;

import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.util.HashMap;
import java.util.Map;

public final class TopologyBootstrap {
    public static void main(String[] args) throws Exception {
        ConnectionFactory cf = new ConnectionFactory();
        cf.setHost("localhost");
        cf.setPort(5672);
        cf.setVirtualHost("orders");
        cf.setUsername(required("RABBITMQ_USER"));
        cf.setPassword(required("RABBITMQ_PASSWORD"));

        try (Connection conn = cf.newConnection("lab-topology");
             Channel ch = conn.createChannel()) {

            ch.exchangeDeclare(
                    "orders.events", BuiltinExchangeType.TOPIC, true);
            ch.exchangeDeclare(
                    "inventory.events", BuiltinExchangeType.TOPIC, true);
            ch.exchangeDeclare(
                    "errors.dlx", BuiltinExchangeType.DIRECT, true);

            Map<String, Object> invArgs = new HashMap<>();
            invArgs.put("x-queue-type", "classic");
            invArgs.put("x-dead-letter-exchange", "errors.dlx");
            invArgs.put(
                    "x-dead-letter-routing-key", "inventory.failed");

            ch.queueDeclare(
                    "inventory.order-created.q",
                    true, false, false, invArgs);
            ch.queueBind(
                    "inventory.order-created.q",
                    "orders.events",
                    "orders.created");

            Map<String, Object> orderArgs = new HashMap<>();
            orderArgs.put("x-queue-type", "classic");
            orderArgs.put("x-dead-letter-exchange", "errors.dlx");
            orderArgs.put(
                    "x-dead-letter-routing-key", "orders.failed");

            ch.queueDeclare(
                    "orders.inventory-result.q",
                    true, false, false, orderArgs);
            ch.queueBind(
                    "orders.inventory-result.q",
                    "inventory.events",
                    "inventory.*");

            ch.queueDeclare(
                    "inventory.order-created.dlq",
                    true, false, false, Map.of("x-queue-type", "classic"));
            ch.queueDeclare(
                    "orders.inventory-result.dlq",
                    true, false, false, Map.of("x-queue-type", "classic"));
            ch.queueBind(
                    "inventory.order-created.dlq",
                    "errors.dlx", "inventory.failed");
            ch.queueBind(
                    "orders.inventory-result.dlq",
                    "errors.dlx", "orders.failed");
        }

        System.out.println("Topology bootstrap complete");
    }

    private static String required(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing " + key);
        }
        return value;
    }

    private TopologyBootstrap() {}
}
```

**Limitations:** This example uses plaintext AMQP on `localhost` lab only. Production uses AMQPS/TLS, host verification, a secret manager, separated configure/write/read permissions, auditing, and CI-managed topology. The bootstrap does **not delete** existing queues; if a queue already exists with different declaration arguments, RabbitMQ may return `PRECONDITION_FAILED`. Do not purge/delete queues just to make the command pass.

### Production Permission Separation

- Topology provisioner: `configure` on exact resources, with review.
- Orders publisher: `write` on `orders.events`.
- Inventory consumer: `read` on `inventory.order-created.q`.
- Inventory publisher: `write` on `inventory.events`.
- Orders result consumer: `read` on `orders.inventory-result.q`.
- Never use `administrator` or `guest` across all services in production.

## 13. Libraries and Spring Boot Configuration

With **Spring Boot 3.x** and JDK 17+, dependencies needed in **both** service modules:

```xml
<!-- pom.xml excerpt: versions come from the Spring Boot BOM/parent. -->
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-jdbc</artifactId>
  </dependency>
  <dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <scope>runtime</scope>
  </dependency>
  <dependency>
    <groupId>com.fasterxml.jackson.core</groupId>
    <artifactId>jackson-databind</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
  </dependency>
</dependencies>
```

The Order service also needs `spring-boot-starter-web` to handle REST requests. Check the compatibility matrix of Boot / Spring AMQP / RabbitMQ Java client and Java runtime; Spring Boot 4.x differs in starters and packaging, so never copy dependency lists blindly.

### Order Service `application.yml`

```yaml
server:
  port: 8081
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/ordersdb
    username: lab
    password: ${PG_PASSWORD}
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: orders
    username: lab
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    dynamic: false
  main:
    banner-mode: "off"
app:
  outbox:
    exchange: orders.events
    poll-delay-ms: 500
```

### Inventory Service `application.yml`

```yaml
server:
  port: 8082
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/inventorydb
    username: lab
    password: ${PG_PASSWORD}
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: orders
    username: lab
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    dynamic: false
app:
  outbox:
    exchange: inventory.events
    poll-delay-ms: 500
```

`spring.rabbitmq.dynamic=false` prevents the application from auto-creating an `AmqpAdmin` bean via auto-configuration; consumers still require the queues to already exist in order to subscribe. Verify properties against your exact Boot release. `ackMode=MANUAL` in code overrides the listener default for this lab.

**Security:** Plaintext credentials in the Compose demo are strictly for loopback use; in production use `ssl.enabled=true`, CA trust/hostname verification, least-privilege identities, secret injection, network policies, and TLS on both DB and RabbitMQ.

## 14. Shared Event DTO Across Both Services

File `lab/common/OrderEvent.java` (copy into both projects or use a shared schema module):

```java
package lab.common;

import java.util.UUID;

public record OrderEvent(
        UUID eventId,
        UUID orderId,
        String type,
        String sku,
        int quantity,
        int schemaVersion) {

    public OrderEvent {
        if (eventId == null || orderId == null) {
            throw new IllegalArgumentException("Missing event/order ID");
        }
        if (type == null || type.isBlank()) {
            throw new IllegalArgumentException("Missing event type");
        }
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order content");
        }
        if (schemaVersion != 1) {
            throw new IllegalArgumentException(
                    "Unsupported schemaVersion: " + schemaVersion);
        }
    }
}
```

**Never serialize JPA entities directly** into messages. The event schema is an inter-service contract and must not depend on internal Java classes or DB schemas. When upgrading versions, consumers must support compatibility or route unsupported versions to quarantine before retrying.

### IDs That Must Not Be Confused

```text
HTTP request key:    web-checkout-12345
Order ID:            9b3e457d-bab3-4f6c-a897-dc1e1833c902
OrderCreated ID:     12c22386-f061-4399-9542-156d07c9a5ae
StockReserved ID:    47ba92b9-a76f-45e7-8926-918733c5a98b
Publish attempt #1: correlation=OrderCreated ID + random suffix
Publish attempt #2: correlation=OrderCreated ID + new random suffix
```

The `OrderCreated` event ID **remains identical across all retries**; `StockReserved` is a **new event** and therefore has a different ID. The HTTP `Idempotency-Key` lets a client retry POST without creating another order/outbox row.

## 15. Bootstrapping Both Applications with Proper Transaction Boundaries

In `order-service`:

```java
package lab.orders;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.scheduling.annotation.EnableScheduling;

@SpringBootApplication(scanBasePackages = "lab")
@EnableScheduling
public class OrderApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrderApplication.class, args);
    }
}
```

In `inventory-service`:

```java
package lab.inventory;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.scheduling.annotation.EnableScheduling;

@SpringBootApplication(scanBasePackages = "lab")
@EnableScheduling
public class InventoryApplication {
    public static void main(String[] args) {
        SpringApplication.run(InventoryApplication.class, args);
    }
}
```

Each service is a **separate runtime/JAR** containing only its own classes and its copy of `lab.common`. `scanBasePackages="lab"` allows Spring to discover `OutboxStore`/`OutboxDispatcher` under `lab.common`. Do not package both `@SpringBootApplication` classes into the same artifact without configuration isolation.

### Database Transaction Configuration

Spring Boot with a standard JDBC `DataSource` automatically creates an appropriate `PlatformTransactionManager`. The code in this guide places `@Transactional` on **public methods of Spring service beans** and invokes them from **another bean** so the transaction proxy applies.

**Pitfall to avoid:** calling `this.persistAndPublish()` from within the same class while expecting `@Transactional` to take effect via the Spring proxy; or calling RabbitMQ publish **inside the DB transaction** and expecting PostgreSQL and RabbitMQ to roll back together.

## 16. Shared Code: Outbox Record and Repository

Class `lab/common/OutboxStore.java` is copied into both services. SQL executes against **each service's own database** (`ordersdb` or `inventorydb`).

```java
package lab.common;

import java.util.List;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;

@Repository
public class OutboxStore {
    private final JdbcTemplate jdbc;

    public OutboxStore(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public record ClaimedEvent(
            UUID eventId, String routingKey, String jsonBody) {}

    @Transactional
    public List<ClaimedEvent> claimBatch(String worker, int limit) {
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("invalid batch limit");
        }

        // Claim is atomic inside one short local DB transaction.
        // PostgreSQL SKIP LOCKED prevents two workers claiming
        // the same row at the same instant.
        String sql = """
            WITH picked AS (
              SELECT id
              FROM outbox_events
              WHERE (status = 'PENDING'
                     AND next_attempt_at <= now())
                 OR (status = 'LEASED'
                     AND lease_until < now())
              ORDER BY created_at, id
              LIMIT ?
              FOR UPDATE SKIP LOCKED
            )
            UPDATE outbox_events AS e
            SET status = 'LEASED',
                lease_owner = ?,
                lease_until = now() + interval '90 seconds',
                attempts = attempts + 1,
                updated_at = now()
            FROM picked
            WHERE e.id = picked.id
            RETURNING e.id, e.routing_key,
                      e.payload::text AS json_body
            """;

        return jdbc.query(
            sql,
            (rs, rowNum) -> new ClaimedEvent(
                    rs.getObject("id", UUID.class),
                    rs.getString("routing_key"),
                    rs.getString("json_body")),
            limit,
            worker
        );
    }

    public void markPublished(UUID eventId, String worker) {
        int updated = jdbc.update("""
            UPDATE outbox_events
            SET status = 'PUBLISHED',
                lease_owner = NULL,
                lease_until = NULL,
                published_at = now(),
                last_error_code = NULL,
                updated_at = now()
            WHERE id = ? AND status = 'LEASED'
              AND lease_owner = ?
            """, eventId, worker);

        if (updated != 1) {
            throw new IllegalStateException(
                    "Outbox lease no longer owned: " + eventId);
        }
    }

    public void releaseForRetry(
            UUID eventId, String worker, String reason) {

        // Demo: fixed 15s delay; production should use
        // bounded exponential backoff + jitter + alert thresholds.
        jdbc.update("""
            UPDATE outbox_events
            SET status = 'PENDING',
                lease_owner = NULL,
                lease_until = NULL,
                next_attempt_at = now() + interval '15 seconds',
                last_error_code = ?,
                updated_at = now()
            WHERE id = ? AND status = 'LEASED'
              AND lease_owner = ?
            """, reason, eventId, worker);
    }
}
```

### Concurrency Analysis

- `FOR UPDATE SKIP LOCKED` lets multiple workers claim **different rows** instead of contending on the same row.
- The claim transaction **commits before calling RabbitMQ**; DB locks are never held while waiting for confirms.
- A worker killed after claiming leaves rows `LEASED`; those rows become claimable again after 90 seconds.
- If the broker accepted the event but the worker died before `markPublished`, the event is republished **with the same eventId**.
- `lease_owner` prevents an old worker from marking a row published after ownership moved to another worker.
- Keep claim batches small because dispatching below waits synchronously for confirms. Picking a batch of 100 with a 90s lease could cause trailing rows to expire **before they are published**.
- The lab sets batch size **3**, confirm wait **8 seconds**, and lease **90 seconds**; production must size the lease against tail latency, network stalls, rollbacks, and worker throughput.
- `PUBLISHED` rows should be retained under an auditable retention policy rather than deleted immediately upon confirm.

### An Important Limitation of `SKIP LOCKED`

`SKIP LOCKED` lets multiple workers avoid waiting on row locks; it **does not create exactly-once publishing**. A lease expiring right while the old worker is still publishing can create duplicate physical messages. The consumer inbox/idempotency layer is what handles that case.

## 17. Dispatcher with `RabbitTemplate`, Correlated Confirm, and Mandatory Return

Class `lab/common/OutboxDispatcher.java`:

```java
package lab.common;

import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageBuilder;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class OutboxDispatcher {
    private final RabbitTemplate rabbit;
    private final OutboxStore store;
    private final String exchange;
    private final String worker = "outbox-" + UUID.randomUUID();

    public OutboxDispatcher(
            RabbitTemplate rabbit,
            OutboxStore store,
            @Value("${app.outbox.exchange}") String exchange) {
        this.rabbit = rabbit;
        this.store = store;
        this.exchange = exchange;
    }

    @Scheduled(
        fixedDelayString = "${app.outbox.poll-delay-ms:500}")
    public void poll() {
        // Small batch so work completes well inside the 90s lease.
        for (OutboxStore.ClaimedEvent event
                : store.claimBatch(worker, 3)) {
            publishOne(event);
        }
    }

    private void publishOne(OutboxStore.ClaimedEvent event) {
        // Stable logical messageId = outbox ID.
        // Each publication attempt has its own correlation ID.
        String attempt = event.eventId()
                + ":" + UUID.randomUUID();

        CorrelationData correlation = new CorrelationData(attempt);

        Message message = MessageBuilder.withBody(
                    event.jsonBody().getBytes(StandardCharsets.UTF_8))
                .setMessageId(event.eventId().toString())
                .setContentType(MessageProperties.CONTENT_TYPE_JSON)
                .setDeliveryMode(MessageDeliveryMode.PERSISTENT)
                .build();

        try {
            rabbit.send(
                exchange, event.routingKey(),
                message, correlation
            );

            CorrelationData.Confirm confirm =
                correlation.getFuture().get(8, TimeUnit.SECONDS);

            // mandatory=true and publisher-returns=true are required
            // for a returned unroutable message to be observed here.
            if (correlation.getReturned() != null) {
                store.releaseForRetry(
                    event.eventId(), worker, "UNROUTABLE");
                return;
            }
            if (!confirm.isAck()) {
                store.releaseForRetry(
                    event.eventId(), worker, "PUBLISH_NACK");
                return;
            }

            store.markPublished(event.eventId(), worker);

        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            store.releaseForRetry(
                event.eventId(), worker, "INTERRUPTED");

        } catch (Exception failure) {
            // May be timeout, disconnect, DB failure while updating
            // status, or another unknown result. Log only safe codes.
            store.releaseForRetry(
                event.eventId(), worker, "IN_DOUBT");
        }
    }
}
```

### What Actually Creates Correctness

- `send(...)` **does not mean the message was confirmed by the broker**.
- `getFuture().get(...)` waits for the correlated publish confirm ACK/NACK.
- `getReturned()` checks mandatory return when the exchange cannot route the message to any queue.
- Only `ACK && not returned` transitions the outbox row to `PUBLISHED`.
- Timeouts, connection drops, and DB update failures are all potentially **IN_DOUBT** outcomes, so keep the event and retry with the same `eventId`.
- `deliveryMode=PERSISTENT` helps with durable queues; it **does not replace** broker-level HA or confirms.
- `poll()` does not wrap the RabbitMQ call inside a DB transaction, avoiding holding row locks over network waits.
- When RabbitMQ is down, the job retries after 15 seconds; with multiple instances, use bounded exponential backoff + jitter.

### Intentional Limitations of This Sample

1. No metrics or distributed tracing are included in the snippet; add them during exercises.
2. `releaseForRetry` can fail if the DB is unavailable; **lease expiry** still acts as a safety net, though alerts are needed.
3. A timeout after broker acceptance can create a physical duplicate; an inbox is mandatory.
4. Do not run 1,000 threads concurrently against one RabbitMQ Channel. Spring `RabbitTemplate` / connection factories manage channels; benchmark concurrency, confirm latency, and caching.
5. `UNROUTABLE` is usually a topology error; production should alert on and separate permanent misconfigurations rather than hot-retrying forever.
6. Fixed-delay polling does not enforce strict ordering across aggregates; if per-order ordering is required, design partitioning/sequencing or single-writer rules per contract.
7. Cleanup/closing is not guaranteed if the process receives `SIGKILL`; the lease is the recovery mechanism.

### Note on Return Ordering Race

In Spring AMQP versions supporting correlated returns, returned messages are attached to `CorrelationData` before the confirm completes under framework guarantees. You must **verify this with an unroutable test** after every Spring / RabbitMQ Java client upgrade; never assume all version combinations share identical APIs or behavior.

## 18. Why Not Mark `PUBLISHED` Before Confirm?

Suppose:

```text
T0  outbox.status = LEASED
T1  publisher sends to socket
T2  application prematurely sets status = PUBLISHED
T3  TCP connection drops before broker accepts publish

Result: event may be permanently lost from delivery flow.
```

Conversely, if marked only after confirm:

```text
T0  outbox.status = LEASED
T1  broker accepts and confirms
T2  application crashes before DB markPublished
T3  lease expires; next worker republishes same eventId

Result: duplicate delivery is possible, but inbox can dedup.
```

Choose **at-least-once + idempotency**, never "at-most-once due to lost publishes".

## 19. Orders API: Same `Idempotency-Key` Creates Only One Order

Code `lab/orders/OrderService.java`:

```java
package lab.orders;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.List;
import java.util.UUID;
import lab.common.OrderEvent;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {
    private final JdbcTemplate jdbc;
    private final ObjectMapper mapper;

    public OrderService(JdbcTemplate jdbc, ObjectMapper mapper) {
        this.jdbc = jdbc;
        this.mapper = mapper;
    }

    public record OrderView(
            UUID orderId, String sku, int quantity, String status) {}

    @Transactional
    public OrderView create(
            String requestKey, String sku, int quantity) {

        if (requestKey == null || requestKey.isBlank()
                || requestKey.length() > 120) {
            throw new IllegalArgumentException(
                "Invalid Idempotency-Key");
        }
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException(
                "Invalid SKU or quantity");
        }

        UUID newOrderId = UUID.randomUUID();

        List<UUID> createdIds = jdbc.query("""
            INSERT INTO orders
                (id, client_request_key, sku, quantity, status)
            VALUES (?, ?, ?, ?, 'CREATED')
            ON CONFLICT (client_request_key) DO NOTHING
            RETURNING id
            """,
            (rs, n) -> rs.getObject(1, UUID.class),
            newOrderId, requestKey, sku, quantity
        );

        if (createdIds.isEmpty()) {
            OrderView existing = getByRequestKey(requestKey);
            if (!existing.sku().equals(sku)
                    || existing.quantity() != quantity) {
                throw new IllegalArgumentException(
                    "Idempotency-Key reused with different payload");
            }
            return existing;
        }

        UUID orderId = createdIds.get(0);
        OrderEvent event = new OrderEvent(
            UUID.randomUUID(),
            orderId,
            "OrderCreated",
            sku, quantity, 1
        );

        jdbc.update("""
            INSERT INTO outbox_events
              (id, aggregate_id, event_type, routing_key, payload)
            VALUES (?, ?, ?, ?, ?::jsonb)
            """,
            event.eventId(), event.orderId(), event.type(),
            "orders.created", toJson(event)
        );

        // order + outbox commit together when method returns.
        return new OrderView(orderId, sku, quantity, "CREATED");
    }

    @Transactional(readOnly = true)
    public OrderView get(UUID orderId) {
        return jdbc.queryForObject("""
            SELECT id, sku, quantity, status
            FROM orders WHERE id = ?
            """,
            (rs, n) -> new OrderView(
                rs.getObject("id", UUID.class),
                rs.getString("sku"),
                rs.getInt("quantity"),
                rs.getString("status")),
            orderId
        );
    }

    private OrderView getByRequestKey(String key) {
        return jdbc.queryForObject("""
            SELECT id, sku, quantity, status
            FROM orders WHERE client_request_key = ?
            """,
            (rs, n) -> new OrderView(
                rs.getObject("id", UUID.class),
                rs.getString("sku"),
                rs.getInt("quantity"),
                rs.getString("status")),
            key
        );
    }

    private String toJson(OrderEvent event) {
        try {
            return mapper.writeValueAsString(event);
        } catch (JsonProcessingException ex) {
            // Runtime exception rolls back both rows.
            throw new IllegalStateException(
                "Cannot serialize event", ex);
        }
    }
}
```

### Why Does This Transaction Need a `UNIQUE` Constraint?

If two HTTP requests with the **same key** arrive concurrently:

- The PostgreSQL unique constraint / `ON CONFLICT` ensures only one insert creates an order.
- The other request reads back the same ID/status.
- If the same key is reused with a different payload, it returns a conflict error instead of silently creating another order.
- You do not need table-wide locks or Java `synchronized`, which fails across multiple pods.

Crucially, the `OrderCreated` outbox row is inserted **in the same DB transaction** only for the winning insert; retried requests generate no extra events.

## 20. Controller Returns `202 Accepted`, Without Promising Stock Reservation

Code `lab/orders/OrderController.java`:

```java
package lab.orders;

import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
public class OrderController {
    private final OrderService orders;

    public OrderController(OrderService orders) {
        this.orders = orders;
    }

    public record CreateOrder(String sku, int quantity) {}

    @PostMapping
    public ResponseEntity<OrderService.OrderView> create(
            @RequestHeader("Idempotency-Key") String requestKey,
            @RequestBody CreateOrder request) {

        OrderService.OrderView view = orders.create(
            requestKey, request.sku(), request.quantity());

        return ResponseEntity.status(HttpStatus.ACCEPTED).body(view);
    }

    @GetMapping("/{id}")
    public OrderService.OrderView get(@PathVariable UUID id) {
        return orders.get(id);
    }
}
```

**Production API refinements:** map `IllegalArgumentException` on key-payload mismatch to HTTP `409 Conflict`, validation errors to `400`, and unknown orders to `404` via `@ControllerAdvice`. In this minimal sample, Boot returns `500` for unhandled exceptions; exercises should add proper error handling and correlation tracing.

### HTTP `Idempotency-Key` Differs from `eventId`

A web client that times out can resend POST with the same key, and the server returns the same order ID even if the previous response was lost. If the client generates a different key on retry, the server **cannot reliably know** it represents the same purchase intent; this API contract must be documented clearly for consumers.

## 21. Inventory Transaction: Inbox + Stock + Reservation + Result Outbox

This is the **core mechanism** of the hands-on lab. A single transaction in `inventorydb` executes all of:

1. Insert into `inbox_events` with unique `consumer_name + eventId`.
2. Decrement stock via a **conditional `UPDATE`** when available quantity suffices.
3. Insert reservation result `RESERVED` or `REJECTED`.
4. Insert the result outbox event in the same transaction.
5. Commit; **only afterward** does the listener ACK the broker.

Code `lab/inventory/InventoryService.java`:

```java
package lab.inventory;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.UUID;
import lab.common.OrderEvent;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class InventoryService {
    private final JdbcTemplate jdbc;
    private final ObjectMapper mapper;

    public InventoryService(
            JdbcTemplate jdbc, ObjectMapper mapper) {
        this.jdbc = jdbc;
        this.mapper = mapper;
    }

    @Transactional
    public void onOrderCreated(OrderEvent event) {
        if (!"OrderCreated".equals(event.type())) {
            throw new IllegalArgumentException(
                "Unsupported event: " + event.type());
        }

        int inboxNew = jdbc.update("""
            INSERT INTO inbox_events (consumer_name, event_id)
            VALUES ('inventory-created', ?)
            ON CONFLICT DO NOTHING
            """,
            event.eventId()
        );

        if (inboxNew == 0) {
            // Same logical event delivered again.
            // Its previous DB business effect was already committed.
            return;
        }

        // Conditional UPDATE is atomic; concurrent orders cannot
        // reduce available below zero.
        int stockRows = jdbc.update("""
            UPDATE stock
            SET available = available - ?
            WHERE sku = ? AND available >= ?
            """,
            event.quantity(), event.sku(), event.quantity()
        );

        boolean reserved = stockRows == 1;
        String result = reserved ? "RESERVED" : "REJECTED";
        String type = reserved ? "StockReserved" : "StockRejected";
        String routingKey = reserved
                ? "inventory.reserved" : "inventory.rejected";

        // Unique order_id stops two reservations for one order.
        jdbc.update("""
            INSERT INTO reservations
                (order_id, event_id, sku, quantity, result)
            VALUES (?, ?, ?, ?, ?)
            """,
            event.orderId(),
            event.eventId(),
            event.sku(),
            event.quantity(),
            result
        );

        OrderEvent reply = new OrderEvent(
            UUID.randomUUID(),
            event.orderId(),
            type,
            event.sku(),
            event.quantity(),
            1
        );

        jdbc.update("""
            INSERT INTO outbox_events
                (id, aggregate_id, event_type, routing_key, payload)
            VALUES (?, ?, ?, ?, ?::jsonb)
            """,
            reply.eventId(),
            reply.orderId(),
            reply.type(),
            routingKey,
            toJson(reply)
        );
    }

    private String toJson(OrderEvent event) {
        try {
            return mapper.writeValueAsString(event);
        } catch (JsonProcessingException ex) {
            throw new IllegalStateException(
                "Cannot serialize inventory result", ex);
        }
    }
}
```

### Why Does This Prevent Overselling?

Suppose stock for `BOOK-1=1` and two orders for quantity 1 arrive simultaneously:

```sql
UPDATE stock
SET available = available - 1
WHERE sku = 'BOOK-1' AND available >= 1;
```

In PostgreSQL, `UPDATE` acquires a row lock and evaluates the condition under proper concurrency semantics. Only one transaction succeeds in subtracting 1; the second transaction sees `available=0` and updates 0 rows → `StockRejected`. Never use read-then-write such as:

```java
int old = readAvailable(sku);
if (old >= quantity) {
    writeAvailable(sku, old - quantity);
}
```

Two consumers could both read the stale stock and overwrite each other, causing oversell / lost updates.

### Why Must the Inbox Be in the Same Transaction?

If the inbox insert committed earlier and the stock transaction failed afterward, the message would be marked processed while stock remained untouched; redeliveries would then be skipped. Here, marker + stock + reservation + outbox **roll back or commit together**.

### Out-of-Stock Is Not a Technical Exception

`StockRejected` is a **business outcome** caused by `available < quantity`, not an error for infinite retries. The consumer commits the rejection + result outbox and ACKs the message. Database timeouts or connection loss are technical infrastructure errors: roll back the transaction and handle via appropriate retry/DLQ policies.

## 22. Inventory Consumer: Manual ACK After Transaction Completes

Code `lab/inventory/InventoryListener.java`:

```java
package lab.inventory;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.Channel;
import java.io.IOException;
import lab.common.OrderEvent;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class InventoryListener {
    private final InventoryService inventory;
    private final ObjectMapper mapper;

    public InventoryListener(
            InventoryService inventory, ObjectMapper mapper) {
        this.inventory = inventory;
        this.mapper = mapper;
    }

    @RabbitListener(
        queues = "inventory.order-created.q",
        ackMode = "MANUAL")
    public void receive(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties().getDeliveryTag();
        OrderEvent event;

        try {
            event = mapper.readValue(
                message.getBody(), OrderEvent.class);
        } catch (Exception invalidPayload) {
            // Only works as intended if DLX/DLQ topology is verified.
            channel.basicReject(tag, false);
            return;
        }

        try {
            // A distinct Spring bean; @Transactional commits/rolls
            // back before returning to this listener method.
            inventory.onOrderCreated(event);
        } catch (Exception technicalFailure) {
            // Demo: no immediate requeue loop.
            // Message goes to lab DLQ when DLX is correctly configured.
            channel.basicNack(tag, false, false);
            return;
        }

        // Business commit is complete, including inbox marker.
        channel.basicAck(tag, false);
    }
}
```

**Important:** `basicNack(tag,false,false)` **does not automatically create a retry queue or guarantee a durable DLQ copy**. In the lab, DLX and DLQ are provisioned; production needs to evaluate dead-lettering strategy by queue type/version, retry controllers, alerts, and data retention. During a prolonged DB outage, all messages would go straight to the DLQ instead of recovering automatically; this is a **sample choice to avoid hot requeue loops**, not a complete retry strategy.

### Crash After Commit Before ACK

```mermaid
sequenceDiagram
    participant R as RabbitMQ queue
    participant L as Inventory listener
    participant D as inventorydb
    R->>L: OrderCreated(eventId E)
    L->>D: inbox E + stock change + result outbox
    D-->>L: COMMIT success
    Note over L: Process crashes before basicAck
    R->>L: Redelivery E after connection closes
    L->>D: INSERT inbox E ON CONFLICT DO NOTHING
    D-->>L: Already present, no stock update
    L-->>R: basicAck
```

On redelivery, no new reservation or outbox record is created because the inbox marker already exists. This achieves **idempotent business correctness**: multiple physical deliveries, one DB effect.

## 23. Orders Receives `StockReserved`/`StockRejected` and Updates Status

Class `lab/orders/OrderResultService.java`:

```java
package lab.orders;

import lab.common.OrderEvent;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderResultService {
    private final JdbcTemplate jdbc;

    public OrderResultService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void onInventoryResult(OrderEvent event) {
        String target;
        if ("StockReserved".equals(event.type())) {
            target = "RESERVED";
        } else if ("StockRejected".equals(event.type())) {
            target = "REJECTED";
        } else {
            throw new IllegalArgumentException(
                    "Unexpected result type: " + event.type());
        }

        int firstTime = jdbc.update("""
            INSERT INTO inbox_events (consumer_name, event_id)
            VALUES ('orders-inventory-result', ?)
            ON CONFLICT DO NOTHING
            """,
            event.eventId()
        );

        if (firstTime == 0) {
            // Redelivery of the same result event.
            return;
        }

        int affected = jdbc.update("""
            UPDATE orders
            SET status = ?, updated_at = now()
            WHERE id = ? AND status = 'CREATED'
            """,
            target, event.orderId()
        );

        if (affected != 1) {
            // Unknown order or conflicting terminal transition:
            // rollback inbox marker and investigate via DLQ.
            throw new IllegalStateException(
                "Order missing or already terminal: " + event.orderId());
        }
    }
}
```

### Why Disallow Overwriting a Terminal State?

If an integration bug emitted both `StockReserved` and `StockRejected` for the same order, `UPDATE orders SET status=? WHERE id=?` would leave whichever message arrived last as the final state without any business guard. Checking `status='CREATED'` blocks overwrites and routes the inconsistency for investigation.

This is a **minimal FSM**; production workflows may include extra states (paid, packed, cancelled) requiring explicit saga compensation design.

## 24. Orders Result Consumer Also Uses Inbox and ACKs After Commit

Code `lab/orders/OrderResultListener.java`:

```java
package lab.orders;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.Channel;
import java.io.IOException;
import lab.common.OrderEvent;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderResultListener {
    private final OrderResultService service;
    private final ObjectMapper mapper;

    public OrderResultListener(
            OrderResultService service, ObjectMapper mapper) {
        this.service = service;
        this.mapper = mapper;
    }

    @RabbitListener(
        queues = "orders.inventory-result.q",
        ackMode = "MANUAL")
    public void receive(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties().getDeliveryTag();
        OrderEvent event;

        try {
            event = mapper.readValue(
                message.getBody(), OrderEvent.class);
        } catch (Exception invalidPayload) {
            channel.basicReject(tag, false);
            return;
        }

        try {
            // Runs in a separate Spring bean transaction.
            service.onInventoryResult(event);
        } catch (Exception failure) {
            channel.basicNack(tag, false, false);
            return;
        }

        channel.basicAck(tag, false);
    }
}
```

### Distinct Inboxes per Service

- `inventorydb.inbox_events` tracks events processed by consumer `inventory-created` (`OrderCreated`).
- `ordersdb.inbox_events` tracks events processed by consumer `orders-inventory-result` (`StockReserved`/`StockRejected`).
- The same `eventId` can be processed independently by multiple consumer groups in fanout routing; the inbox primary key requires both `consumer_name` and `event_id`.
- In this model, each event type has one representative consumer group; do not confuse a cluster-wide shared Redis table (outside the business DB transaction) with a transactional inbox.

## 25. JSON Serializer Configuration and Spring Message Content Type

The dispatcher sends UTF-8 JSON with `contentType=application/json`; listeners invoke Jackson `ObjectMapper` directly on the message body. This avoids Java serialization dependencies.

You can additionally add:

- A schema registry / JSON Schema and CI compatibility checks.
- Event type allowlists (avoiding deserializing arbitrary classes via `__TypeId__` headers).
- `schemaVersion`, event timestamps, and correlation/causation IDs.
- Payload size limits, content-type validation, and PII redaction.
- Signatures/integrity checks if trust boundaries require them.
- Retry/quarantine policies when encountering unsupported schemas.

**Dependency note:** Both projects must have Jackson JSON databind on the classpath (`spring-boot-starter-web` typically brings Jackson into `order-service`; the non-web `inventory-service` must verify or explicitly declare `com.fasterxml.jackson.core:jackson-databind` via the BOM). JSON records will also need the Java Time module if timestamp fields are added later.

## 26. Placing Transaction Boundaries Side by Side

| Step | DB transaction | RabbitMQ side effect | What happens on crash? |
| --- | --- | --- | --- |
| POST create | Orders insert + outbox insert | Not published yet | Local tx rolls back both or commits both |
| Claim outbox | Orders DB update status `LEASED` | Not published yet | Lease timeout lets another worker claim |
| Publish | **No DB transaction held** | AMQP publish + confirm | Timeout/in-doubt → retry with same event ID |
| Mark PUBLISHED | Orders DB update | Broker may have already accepted | If DB update fails, duplicate publish occurs |
| Inventory consume | Inbox + stock + reservation + result outbox | Delivery unacked | DB tx rolls back or commits |
| Inventory ACK | Inventory DB COMMITTED | `basicAck` | Lost ACK → redelivery, inbox deduplicates |
| Publish result | Separate inventory outbox | Broker confirms | Same as producer; may retry |
| Orders consume result | Inbox + status update | Delivery unacked | Atomically commit/roll back in orders DB |
| Orders ACK | Orders DB COMMITTED | `basicAck` | Lost ACK → redelivery, inbox deduplicates |

**No transaction spans both `ordersdb` and `inventorydb`.** Correctness comes from event-driven state transitions and idempotency, not 2PC.

## 27. Detailed End-to-End Flow

```mermaid
sequenceDiagram
    participant H as HTTP client
    participant OD as ordersdb
    participant OP as Orders dispatcher
    participant R as RabbitMQ
    participant IC as Inventory listener
    participant ID as inventorydb
    participant IP as Inventory dispatcher
    participant OC as Order result listener
    H->>OD: POST with Idempotency-Key
    OD-->>H: Commit order CREATED + outbox OrderCreated
    OP->>OD: Claim outbox with SKIP LOCKED
    OP->>R: Publish OrderCreated(E1), mandatory
    R-->>OP: Confirm ACK
    OP->>OD: Mark E1 PUBLISHED
    R->>IC: Deliver E1
    IC->>ID: Tx inbox E1 + stock + reservation + outbox E2
    ID-->>IC: COMMIT
    IC-->>R: basicAck E1
    IP->>ID: Claim result E2
    IP->>R: Publish StockReserved/Rejected(E2)
    R-->>IP: Confirm ACK
    IP->>ID: Mark E2 PUBLISHED
    R->>OC: Deliver E2
    OC->>OD: Tx inbox E2 + status RESERVED/REJECTED
    OD-->>OC: COMMIT
    OC-->>R: basicAck E2
    H->>OD: GET /orders/id
    OD-->>H: Current terminal status
```

**Asynchronous nature:** After HTTP 202, status `CREATED` may persist while RabbitMQ/DB/consumers are temporarily unavailable. Applications should provide status queries, SSE, or webhooks; avoid continuous HTTP client polling at 10 requests/second in production.

## 28. Scenarios Guaranteed to Produce Duplicate Deliveries

### A. Broker Confirms ACK, Dispatcher Dies Before Marking DB

```text
Order outbox E1 = LEASED
Publish E1 -> RabbitMQ accepted and confirmed
Dispatcher SIGKILL before markPublished
Lease expires
Another dispatcher republishes E1 with same messageId
Inventory receives E1 twice
First: inbox insert succeeds, stock/reservation/output commit
Second: inbox conflict -> no stock update; ACK
```

### B. Inventory DB Commits, Consumer Dies Before ACK

```text
Inventory inbox E1 + stock change + outbox E2 commit
Connection closes before ACK
RabbitMQ redelivers E1
Inbox already contains E1
No second stock decrement or E2 outbox
ACK duplicate
```

### C. Inventory Result Outbox Confirms and Orders Consumer Repeats

```text
Inventory publishes result E2, broker accepts
Confirm is lost or dispatcher markPublished fails
Inventory publishes E2 again
Orders consumes twice
First: inbox E2 + status transition commit
Second: inbox E2 conflict -> ACK without second transition
```

### D. HTTP Client Retry

```text
Client sends POST with Idempotency-Key K
Order DB transaction commits, response lost
Client retries POST with SAME K and SAME payload
Unique request_key finds existing order
No new order/outbox event
```

Cases A/B/C produce duplicate **physical messages**; D produces duplicate **HTTP attempts**. All require idempotency at the appropriate layer.

## 29. Scenarios Where the System Can Still Lose Data

Outbox/inbox reduce risk, but they are not magic.

- Total database loss without proper backup/replication → outbox and inbox can be lost.
- TTL/overflow/drop policies discard messages before consumption without a replay source → events lost at the broker.
- Loss of quorum / improper DR loses uncommitted data per consensus semantics.
- Queues purged/deleted; definitions export does not contain message bodies.
- Producer mistakenly marks `PUBLISHED` before confirm → publish intent lost.
- Consumer ACKs early before DB commit → work lost on crash.
- Outbox cleanup deletes payloads/rows too soon → impossible to replay confirmed-but-uncommitted business events.
- Unroutable message whose return is ignored → publish marked successful even though no queue received it.
- Misconfigured DLX causes `basicNack(requeue=false)` to discard messages.
- Non-idempotent external APIs (payments/email) inside local transactions → the inbox only deduplicates local DB writes, not external side effects.
- Changing event ID on retry or breaking consumer schema compatibility → duplicates or poison messages.
- Unbounded credit/backpressure/consumer concurrency causes backlog/retention to breach SLOs.

**Reconciling business event IDs and running DR tests** remain production requirements.

## 30. Checklist Before Running End-to-End

After creating the projects and pasting snippets into the corresponding paths:

- [ ] Java compiler/JDK version matches the Spring Boot BOM.
- [ ] Both projects declare `postgresql`, Spring JDBC, Spring AMQP, and Jackson JSON dependencies.
- [ ] `order-service` includes `spring-boot-starter-web`; `inventory-service` does not necessarily need an HTTP server.
- [ ] Each app has **only one datasource** pointing to the database it owns.
- [ ] `OrderApplication`/`InventoryApplication` annotate `@EnableScheduling` and scan `lab.common`.
- [ ] `OutboxStore`/`OutboxDispatcher` sit in a Spring-scanned package.
- [ ] Both apps set `spring.rabbitmq.dynamic=false`; topology is bootstrapped **once** by the provisioner.
- [ ] RabbitMQ `orders` vhost exists and topology matches.
- [ ] Spring Boot config enables correlated publisher confirms, publisher returns, and mandatory flag.
- [ ] Every listener uses manual ACK and ACKs only after `@Transactional` service methods return.
- [ ] `ordersdb` contains `orders`, `inbox_events`, `outbox_events`.
- [ ] `inventorydb` contains `stock`, `reservations`, `inbox_events`, `outbox_events`.
- [ ] Only synthetic data, localhost bindings, and lab environments are used.
- [ ] No real secrets appear in code, logs, or Git.
- [ ] No leftover queues exist with conflicting declaration arguments.

### Environment and Credentials

```bash
# Linux/macOS, both applications read the same RabbitMQ lab credentials.
export PG_PASSWORD='your-private-lab-db-password'
export RABBITMQ_PASSWORD='your-private-lab-amqp-password'
export RABBITMQ_USER='lab'

docker compose ps

# Run TopologyBootstrap in your IDE or Maven exec with
# com.rabbitmq:amqp-client on the runtime classpath.
# Never paste passwords directly into command arguments.
```

If using Windows PowerShell, set `$env:PG_PASSWORD`/`$env:RABBITMQ_PASSWORD`/`$env:RABBITMQ_USER` in the terminal session before starting both processes; verify the programs receive the environment variables properly.

## 31. Running Both Spring Boot Applications

If you generated the two Spring Boot Maven projects via an IDE or Initializr:

```bash
# Terminal 1
mvn -f order-service/pom.xml spring-boot:run

# Terminal 2
mvn -f inventory-service/pom.xml spring-boot:run
```

Inject secrets safely into each process per environment. Never echo resolved secrets to logs. In an IDE, configure environment variables inside protected run configurations.

**Order service** listens on HTTP `localhost:8081`; `inventory-service` runs a Rabbit listener and dispatcher and needs no HTTP server if the project only uses Spring core/AMQP/JDBC.

### Startup Verification Before Requests

```bash
# RabbitMQ listeners and provisioned queues:
docker compose exec rabbitmq \
  rabbitmq-diagnostics -q listeners

docker compose exec rabbitmq \
  rabbitmqctl list_queues -p orders \
  name type messages_ready messages_unacknowledged consumers

# Verify both DBs have the right schemas:
docker compose exec -T postgres \
  psql -U lab -d ordersdb -c '\dt'

docker compose exec -T postgres \
  psql -U lab -d inventorydb -c '\dt'
```

You should see two registered consumers on the two queues once both apps start and topology is valid. If `@RabbitListener` fails to register, inspect vhost, username, queue names, configuration, and permissions before emitting events.

## 32. Happy Path: Create Order and Reserve Two Books

Initially `inventorydb.stock` holds:

| SKU | Available |
| --- | ---: |
| `BOOK-1` | 10 |
| `BOOK-2` | 0 |

### Send a Request

```bash
curl -i -X POST 'http://localhost:8081/orders' \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: checkout-book-001' \
  -d '{"sku":"BOOK-1","quantity":2}'
```

The immediate response may show `CREATED`. Dispatchers and consumers then run on schedule, and eventually `GET /orders/{id}` should show `RESERVED`.

### Inspect via Database

```bash
docker compose exec -T postgres \
  psql -U lab -d ordersdb -c \
  'SELECT id, client_request_key, sku, quantity, status FROM orders;'

docker compose exec -T postgres \
  psql -U lab -d ordersdb -c \
  'SELECT id, event_type, status, attempts, published_at FROM outbox_events;'

docker compose exec -T postgres \
  psql -U lab -d inventorydb -c \
  'SELECT sku, available FROM stock ORDER BY sku;'

docker compose exec -T postgres \
  psql -U lab -d inventorydb -c \
  'SELECT order_id, event_id, result FROM reservations;'

docker compose exec -T postgres \
  psql -U lab -d inventorydb -c \
  'SELECT consumer_name, event_id, processed_at FROM inbox_events;'
```

### Expected Results

- One order with `status=RESERVED`.
- One `ordersdb.outbox_events` row containing `OrderCreated` marked `PUBLISHED`.
- One `inventorydb.inbox_events` row for that event.
- One `inventorydb.reservations` row for that order with `RESERVED`.
- `BOOK-1.available` decreased from **10 to 8**, never negative.
- One `inventorydb.outbox_events` result `StockReserved` marked `PUBLISHED`.
- One `ordersdb.inbox_events` row for the result event.
- Both main RabbitMQ queues settle back to `ready=0`/`unacked=0` after completion.

**Note:** `PUBLISHED` in the outbox only reflects broker-level publish confirmation; only `orders.status=RESERVED` and `inventory.reservations` prove business completion.

## 33. Request-Level Idempotency: Retrying HTTP with the Same Key

Send the **same request** with the **same `Idempotency-Key`**:

```bash
curl -i -X POST 'http://localhost:8081/orders' \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: checkout-book-001' \
  -d '{"sku":"BOOK-1","quantity":2}'
```

### PASS Criteria

| Invariant | Expectation |
| --- | --- |
| Order ID in second response | **Identical** to first |
| `orders` rows for `client_request_key` | **1** |
| `OrderCreated` outbox rows for that order | **1** |
| Inventory reservations per `order_id` | **1** |
| Stock `BOOK-1` | Remains **8**, no extra decrement |
| Order status | `RESERVED` |

Verify with SQL:

```sql
SELECT count(*) AS orders_for_key
FROM orders
WHERE client_request_key = 'checkout-book-001';

SELECT o.id, count(e.id) AS created_events
FROM orders AS o
LEFT JOIN outbox_events AS e
  ON e.aggregate_id = o.id
 AND e.event_type = 'OrderCreated'
WHERE o.client_request_key = 'checkout-book-001'
GROUP BY o.id;
```

### Sending the Same Key with a Different Payload

```bash
curl -i -X POST 'http://localhost:8081/orders' \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: checkout-book-001' \
  -d '{"sku":"BOOK-1","quantity":3}'
```

The sample code throws `IllegalArgumentException`; once `@ControllerAdvice` is added, the API should return `409 Conflict`. **Do not create a new order** when an HTTP client reuses a key with a conflicting payload.

## 34. Out-of-Stock Is a Business Outcome, Not a Retry Exception

Send an order for `BOOK-2` where `available=0`:

```bash
curl -i -X POST 'http://localhost:8081/orders' \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: checkout-book-002' \
  -d '{"sku":"BOOK-2","quantity":1}'
```

Expected:

- API accepts `CREATED`, then transitions to `REJECTED`.
- `inventorydb.stock` for `BOOK-2` remains **0**.
- Reservation row has `result=REJECTED`.
- Inventory outbox has `StockRejected`.
- Order inbox processes the result and order status updates to `REJECTED`.
- No technical error spam; insufficient stock is a normal **business condition**.
- Never purge queues or infinitely retry simply because stock is empty.

**Advanced:** if a SKU does not exist, the current sample treats it like "insufficient stock". In production, decide whether `UnknownSku` should be a validation failure distinct from `OutOfStock` and define schema compatibility accordingly.

## 35. SQL Invariants: No Overselling and No Duplicate Reservations

Re-verify with SQL:

```sql
-- inventorydb
SELECT sku, available
FROM stock
ORDER BY sku;

SELECT order_id,
       count(*) AS reservations_for_order
FROM reservations
GROUP BY order_id
HAVING count(*) > 1;

SELECT event_id,
       count(*) AS inbox_duplicate_rows
FROM inbox_events
GROUP BY event_id
HAVING count(*) > 1;
```

Both `HAVING count(*) > 1` queries must return **0 rows** due to database constraints. They do not by themselves guarantee a single **business effect** if code invokes external APIs outside the DB; that is why transactions/idempotency must cover the side effects themselves.

### Testing Concurrent Orders

Reset data in a **disposable lab** by recreating the fresh environment, or pick another synthetic SKU with `available=1`. Send two requests with different keys concurrently, each with `quantity=1`.

Expected:

- Exactly one `StockReserved` and one `StockRejected`.
- `stock.available` ends at `0`.
- No negative stock and never two `RESERVED` reservations for initial stock of 1.
- The conditional SQL `UPDATE` executes safely inside its transaction.

**Never** run `UPDATE stock SET available=1` on production to set up tests.

## 36. Fault Injection 1 — RabbitMQ Down After Orders DB Commits

### Objective

Prove that orders and outbox records are still persisted when the broker is unreachable, and the dispatcher publishes them once the broker returns.

### Lab Steps

1. Record baseline rows in `ordersdb.outbox_events` and `orders`.
2. Strictly in the Compose lab, stop RabbitMQ:

   ```bash
   docker compose stop rabbitmq
   ```

3. Send a new POST with a unique `Idempotency-Key`.
4. Verify the `CREATED` order and `PENDING/LEASED` outbox row exist in `ordersdb`.
5. Verify application logs report connection errors/confirm timeouts while **preserving the outbox row**.
6. Restart the broker:

   ```bash
   docker compose start rabbitmq
   ```

7. Wait for listener/queue readiness and automatic dispatcher retry.
8. Verify outbox transitions to `PUBLISHED` and the order becomes `RESERVED`/`REJECTED` based on stock.
9. Reconcile event IDs across outbox, inbox, reservations, and order status.

### PASS Criteria

- No committed order is missing an outbox row.
- The event is eventually dispatched after broker recovery (assuming DB and scheduler stay healthy).
- Any duplicate attempts do not decrement stock twice.
- No queue deletion, PVC/volume wipe, or cluster reset was used.

**Limitation:** Compose `stop`/`start` on a single broker only tests process availability; it does not simulate quorum failover of a production cluster.

## 37. Fault Injection 2 — Crash After Publisher Confirm Before `markPublished`

This is the core outbox test: **broker accepted the message, DB has not recorded it yet**.

### Lab-Only Hook

Insert a debug flag right after the confirm ACK/returns check and **before** `store.markPublished(...)`:

```java
// LAB-ONLY INJECTION, NEVER KEEP IN PRODUCTION.
if (Boolean.getBoolean("lab.crashAfterConfirm")) {
    Runtime.getRuntime().halt(72);  // abrupt process death
}
store.markPublished(event.eventId(), worker);
```

`Runtime.halt` kills the JVM immediately without running shutdown hooks; this is a **controlled crash simulation** and must never be enabled outside the lab. Run it on **one synthetic event** at a time; never set a global flag in an environment with shared traffic.

### Steps

1. In a clean lab, submit an order with a new request key.
2. Enable the hook only on `order-service` when the dispatcher reaches the test event.
3. Verify RabbitMQ received the event (via inventory inbox or broker counters).
4. `order-service` dies before marking `PUBLISHED`; outbox remains `LEASED`.
5. Disable the hook and restart `order-service`.
6. After the 90-second lease expires, the row is reclaimed and republished with the same `eventId`.
7. The inventory inbox record already exists → the second delivery **does not** decrement stock.
8. Query `reservations` and `stock`, and check duplicate metrics in telemetry.

### PASS Criteria

- Physical publish attempts for `E` may exceed 1.
- `inventory.inbox_events` has only one row for `E`.
- One `reservation` exists for the order and stock decreased **once**.
- Result outbox emits only one logical result event even though inventory received duplicate `E`.
- No distributed transaction needed.

## 38. Fault Injection 3 — Crash After Inventory DB Commit Before ACK

This window is very common when a consumer finishes the DB transaction and gets killed right afterward.

### Sample Hook

In `InventoryListener`, right after `inventory.onOrderCreated(event)` succeeds and **before** `channel.basicAck(tag,false)`:

```java
// LAB ONLY. Trigger on one synthetic eventId, never all messages.
if (Boolean.getBoolean("lab.crashAfterInventoryCommit")) {
    Runtime.getRuntime().halt(73);
}
channel.basicAck(tag, false);
```

### Steps

1. Use another test order with a fresh ID and sufficient stock.
2. Enable the hook only in the lab `inventory-service`.
3. `OrderCreated` is delivered; inventory commits:
   - Inbox marker `E`.
   - Stock decrement.
   - Reservation row.
   - Result outbox `E2`.
4. The JVM crashes before ACK. RabbitMQ detects the closed channel/connection.
5. Restart the consumer without the hook.
6. RabbitMQ redelivers `E`; `ON CONFLICT DO NOTHING` in the inbox returns 0.
7. Consumer ACKs the duplicate without updating stock or inserting a new result event.
8. Verify stock, reservation, outbox, and final order status.

### PASS Criteria

RabbitMQ may record a redelivery, while the business ledger shows only a single processing effect. If stock was decremented twice, **the test FAILS**—fix the transaction/idempotency logic rather than increasing retries or purging queues.

## 39. Fault Injection 4 — Error Before Transaction Commit

Inject an exception **inside** `InventoryService.onOrderCreated` after the conditional stock update and **before** inserting the result outbox row (lab only), for example:

```java
// LAB ONLY: insert just before inventory outbox INSERT.
if (Boolean.getBoolean("lab.failInsideInventoryTx")) {
    throw new IllegalStateException("lab rollback simulation");
}
```

### Expected

- `@Transactional` rolls back the inbox marker, stock update, and reservation.
- The RabbitMQ consumer handler catches the exception and issues NACK `requeue=false` per the sample.
- With valid DLX/DLQ configuration, the message moves to `inventory.order-created.dlq`.
- After fixing the bug and disabling the hook, the message must be **replayed in a controlled manner** with the same `eventId`.
- During replay, the fresh transaction commits and stock decrements once.
- Never ACK early or turn on `autoAck=true` "to stop errors".

**Note:** The lab sends messages directly to the DLQ on technical errors. Production needs delayed transient retries, attempt caps, and properly durable DLQ/quarantine handling. Do not use RabbitMQ Management "get messages" in ACK mode just "to inspect" payloads unless you understand its side effects.

## 40. Fault Injection 5 — Missing Binding and Mandatory Return

### Objective

Prove that publisher confirm ACK **alone does not guarantee a message reached a queue**.

### Steps

1. In the disposable lab vhost, temporarily remove the binding between `orders.events` and `inventory.order-created.q` via the topology provisioner or approved UI action.
2. Submit a test order with a new key.
3. The dispatcher publishes with `mandatory=true`.
4. RabbitMQ may confirm ACK for the attempt **and** send a mandatory `basic.return` because it was unroutable.
5. Code detects `correlation.getReturned() != null` and keeps the outbox row eligible for retry.
6. Restore the exact binding and verify queue type and routing key.
7. The dispatcher retries with the same `eventId`.
8. Inventory processes it and the order reaches its terminal state.

### PASS Criteria

- Outbox is **not** marked `PUBLISHED` while unroutable.
- Logs/metrics record `UNROUTABLE` without leaking payloads/secrets.
- After fixing the binding, the event routes, confirms, and completes business processing.
- No queues were purged or deleted.

**Scope:** Break bindings only in the lab. In production, bindings are shared contracts and removing one can drop traffic for other services.

## 41. Fault Injection 6 — Lost API Response

This scenario requires breaking nothing in RabbitMQ:

1. Client sends `POST /orders` with `Idempotency-Key` `K`.
2. Server saves the order and outbox and sends the response, but network/client loses it.
3. Client retries **the exact same `K`** with the same payload.
4. Server locates the existing order and returns the same order ID/status.
5. If a retry uses a different key `K2`, that is a **new logical request** per the API contract; the server cannot guess otherwise.

### PASS Criteria

- Same key → same order ID.
- No new outbox event created for the reused key.
- The data owner enforces an appropriate key TTL/lifecycle policy.
- Reusing a key with a different payload is rejected and investigated.

In production, APIs can store a **payload hash + idempotency key** and response snapshot to return the exact original response within a defined window. The demo stores `sku`/`quantity` fields and order status.

## 42. Fault Injection 7 — Concurrent Requests Competing for Last Stock

Assume `available=1` for a synthetic SKU and send two HTTP requests with **two distinct keys**, each requesting 1 unit:

- Both HTTP requests are accepted with orders `CREATED`.
- The first inventory transaction updates stock to `0` and creates `StockReserved`.
- The second transaction fails to match `available>=1` and creates `StockRejected`.
- Result events move both orders to their correct terminal statuses.
- Stock is non-negative and there are never two `RESERVED` reservations for an initial stock of 1.

### PASS Criteria

```text
accepted_orders = 2
final_status_reserved = 1
final_status_rejected = 1
stock_available = 0
stock_never_negative = true
duplicate_reservation_for_order = false
```

**Note:** Request-key uniqueness protects a **single logical request**, while the conditional stock `UPDATE` protects **shared inventory state**; neither replaces the other.

## 43. Fault Injection 8 — Poison Event and DLQ

In the lab vhost, send a JSON event with an unsupported `schemaVersion` or unparseable body to `orders.events` with routing key `orders.created` using an authorized test publisher.

Expected:

1. Consumer fails parsing/validation before business processing.
2. `basicReject(tag,false)` does not requeue.
3. With proper DLX/DLQ setup, the message dead-letters into `inventory.order-created.dlq`.
4. No inventory inbox marker, reservation, or stock decrement is written.
5. The DLQ has an owner and retention policy; sanitized logs record the failure.
6. Replay only after fixing schema/consumer compatibility or deciding how to handle it.
7. Never purge the main queue because of a single poison event.

**Warning:** Classic queue DLX transfers are generally not guaranteed at-least-once across all failure modes. Where high data protection is needed, review dead-lettering semantics/quorum queue strategies for your RabbitMQ release and ensure durable quarantine/retry/outbox coverage.

## 44. Fault Injection 9 — Multiple Competing Outbox Workers

Run **two instances of the same service** pointing to the same local DB and RabbitMQ (in the lab only). Each instance's dispatcher gets a random `workerId`.

### Test

1. Submit 50 orders with distinct keys.
2. Measure events claimed and sent by each worker.
3. `FOR UPDATE SKIP LOCKED` prevents the same row from being claimed **simultaneously** during normal transactions.
4. Kill one worker after it claims rows.
5. After lease expiry, the surviving worker reclaims those rows.
6. Verify physical duplicates may occur while inbox idempotency remains intact.
7. Measure claim/query/confirm latencies and backlog drain.

### PASS Criteria

- No outbox row remains stuck permanently in `LEASED` after lease expiration.
- No duplicate reservation/stock side effects occur.
- No prolonged starvation caused by a batch of failing rows.
- Alerts exist for oldest pending outbox age and repeated attempts.

### Lease Caveats

In production, if processing runs slower than the lease duration, two workers could publish the same event concurrently. That **does not break idempotency** as long as the event ID is stable, though it increases broker load and requires tuning lease/batch/concurrency alongside `last_error_code` and `attempts` monitoring.

## 45. Fault Injection 10 — Node Loss in a Quorum Cluster

**Advanced staging-only exercise**, not for the single-node Compose broker.

1. Stand up a three-node RabbitMQ cluster across appropriate failure domains.
2. Create quorum queues with three members; verify via `rabbitmq-queues quorum_status`.
3. Test publisher confirms and consumer ACKs while cleanly stopping one node.
4. Do not stop a second node when doing so would lose majority.
5. Measure reconnection, leader election, confirm latency, and duplicate deliveries.
6. Recover the node and wait for replicas to catch up.
7. Reconcile outbox/inbox/stock just as in the lab.
8. Run a load/burst test with one node down to measure capacity headroom.

Three-member quorum queues require a **majority of two members** for normal operation. A client successfully connecting to another node does not prove a quorum queue has majority. Never delete PVCs or reset the cluster to "clean up" a fault test.

## 46. Expected Test Outcomes

| Test | PASS condition | FAIL condition |
| --- | --- | --- |
| HTTP create | Orders + outbox atomic | Order exists without outbox |
| HTTP duplicate | Same key → same order ID | Second order/outbox created |
| Payload mismatch | Key reused with different body rejected | Old order overwritten |
| Publish confirm | `PUBLISHED` only on ACK + no return | Marked published before confirm |
| Broker down | Pending/lease retried after recovery | Committed event dropped |
| Confirm ACK then crash | May resend; inventory deduplicates | Stock decremented twice |
| Inventory COMMIT then crash | Redelivered; inbox deduplicates | Duplicate reservation/result event |
| Rollback inside inventory TX | No partial inbox/stock/outbox committed | Marker exists without stock update |
| Insufficient stock | `REJECTED` business outcome | Infinite retries or negative stock |
| Missing binding | Mandatory return; outbox retries | Unroutable marked successful |
| Poison payload | DLQ/quarantine with evidence | Silently discarded |
| Concurrent orders | No oversell | Negative stock |
| Multiple dispatchers | Lease reclaimed; stable event ID | Stuck `LEASED` forever |
| Quorum node loss | Majority intact; pipeline recovers | Data reset/deleted to fix |
| Post-recovery | All required events accounted for | Logical event ID with unknown outcome |

**Do not look only at queue depth reaching 0.** A queue emptied via purge/TTL/drop can still be missing business events.

## 47. Reconciling by Event IDs, Not Just Message Counts

Across records in `ordersdb` and `inventorydb`:

- Every `orders` row must have exactly one initial `OrderCreated` outbox row.
- Every `OrderCreated` delivered and committed at inventory has exactly one inbox marker.
- Every inventory-processed order has one reservation result.
- Every reservation result has exactly one result outbox event.
- Every result event processed by `order-service` has one inbox marker.
- Every order whose result arrived is `RESERVED` or `REJECTED`.
- Events may temporarily be `PENDING`/`LEASED`/`IN_DOUBT` or in a DLQ; **do not treat non-terminal as lost**.
- No negative stock and no two reservations for the same order.
- No outbox row marked `PUBLISHED` while an unhandled mandatory return occurred.

### `ordersdb` Queries

```sql
SELECT o.id, o.client_request_key, o.status,
       count(e.id) AS order_created_events
FROM orders AS o
LEFT JOIN outbox_events AS e
  ON e.aggregate_id = o.id
 AND e.event_type = 'OrderCreated'
GROUP BY o.id, o.client_request_key, o.status
ORDER BY o.id;

SELECT id, aggregate_id, event_type,
       status, attempts, next_attempt_at, published_at,
       last_error_code
FROM outbox_events
WHERE status <> 'PUBLISHED'
ORDER BY created_at;

SELECT consumer_name, count(*) AS processed_result_events
FROM inbox_events
GROUP BY consumer_name;
```

### `inventorydb` Queries

```sql
SELECT sku, available FROM stock ORDER BY sku;

SELECT order_id, event_id, sku, quantity, result
FROM reservations ORDER BY created_at;

SELECT consumer_name, count(*) AS processed_order_events
FROM inbox_events GROUP BY consumer_name;

SELECT id, aggregate_id, event_type, status, attempts
FROM outbox_events ORDER BY created_at;
```

### Why Separate Queries on Both DBs Aren't 100% Reconciliation?

You must join by `order_id`/`event_id` via an authorized **read-only reconciliation job** or sanitized snapshot exports without introducing cross-service runtime writes. If outbox rows are archived/cleaned up, retain a ledger/audit trail long enough for reconciliation. Never rely on simple row `COUNT(*)` checks to prove zero lost events while confirm timeouts and retries are occurring.

## 48. Required Observability for the Lab

Suggested custom application-instrumented metrics/counters (not default RabbitMQ exporter metrics):

| Metric | Safe labels | Meaning |
| --- | --- | --- |
| `app_outbox_pending` | service/environment | Unconfirmed events |
| `app_outbox_oldest_age_seconds` | service/environment | Age of oldest pending event |
| `app_outbox_publish_attempts_total` | service/result | Attempts and duplicate exposure |
| `app_outbox_confirm_total` | service/ACK/NACK/return/timeout | Publish reliability |
| `app_inbox_duplicates_total` | service/consumer | Deduplicated redeliveries |
| `app_business_results_total` | service/RESERVED/REJECTED | Business outcomes |
| `app_inventory_stock_available` | bounded sku | Lab stock availability |
| `app_message_processing_seconds` | service/operation | p95/p99 processing latency |
| `rabbitmq_queue_messages_ready` | queue/vhost | Broker backlog |
| `rabbitmq_queue_messages_unacked` | queue/vhost | In-flight deliveries |

Actual RabbitMQ exporter metric names and collection modes depend on the plugin/version; the `app_*` names above are **suggested custom metrics**, not built-in metrics.

### Preventing Cardinality Explosion

Never put `eventId`, `orderId`, HTTP idempotency keys, full exception messages, or customer IDs into Prometheus labels. Record IDs in logs/traces with appropriate sampling and access controls.

### Recommended Alerts

- Outbox `oldest pending age` exceeds the business SLO.
- `PUBLISHED` stops increasing while the API is still accepting orders.
- Mandatory returns/NACKs spike.
- Inbox duplicate rate spikes (possible reconnect/lease sizing issue).
- `consumers = 0` while queue backlog grows.
- DLQ is non-empty or oldest DLQ age breaches SLA.
- Inventory processing failure rate exceeds error budget.
- Quorum queue reduced redundancy / lost majority (staging/production).
- Database connection pool saturation.
- Low disk space as backlog grows.

## 49. Security: Do Not Promote Lab Patterns Straight to Production

| In this lab | Required for production |
| --- | --- |
| Single RabbitMQ `lab` account | Separate producer/consumer/provisioner permissions, least privilege |
| Plaintext AMQP on `127.0.0.1` | AMQPS, CA verification, certificate rotation, network controls |
| Broad PostgreSQL `lab` user | Per-service DB users/schema ACLs, TLS, migrations |
| Passwords exported in shell env | Approved secrets manager/injection, audit/redaction |
| Single-node Compose RabbitMQ | Clustered quorum queues, node placement, DR/RPO |
| Fixed 15s delay | Exponential backoff + jitter and retry budgets/alerts |
| Sync per-event publisher confirms | Async confirms / bounded in-flight, throughput benchmarks |
| Single scheduler worker per service | Horizontal scaling / lease sizing, fairness/worker metrics |
| Plain JSON schema v1 | Versioned contracts/schema validation, compatibility checks |
| Simple catch-all listener → DLQ | Error-classified retry/DLQ strategy, at-least-once DLX where needed |
| No HTTP authentication | API AuthN/AuthZ, rate limiting, tenant isolation |
| No distributed tracing | Correlation/causation IDs, redaction, and auditing |
| No backup/restore | PostgreSQL/RabbitMQ backups, DR drills, event reconciliation |
| No external payment API | Saga compensations, external idempotency, timeout semantics |

**Warning:** A quorum queue by itself does not create exactly-once business delivery; it improves durability/availability under a specific failure model. An inbox is still needed to tolerate redelivery and replay.

## 50. Common Implementation Mistakes

| Symptom | Common root cause | How to investigate |
| --- | --- | --- |
| `@RabbitListener` fails to start | Queue does not exist yet or wrong vhost | Topology bootstrap, permissions |
| `PRECONDITION_FAILED` | Queue declared with mismatched args/type | Compare resources; do not purge |
| Outbox stays `PENDING` | Scheduling disabled or app down | `@EnableScheduling`, bean scanning |
| Outbox stays `LEASED` | Worker crashed / lease not reclaimed | Lease expiry, claim SQL, DB clock |
| Outbox keeps retrying `UNROUTABLE` | Missing binding or wrong exchange | Mandatory returns, routing key |
| Outbox retries `IN_DOUBT` | RabbitMQ down, TLS/auth error, confirm timeout | Broker logs, confirms, network |
| Stock decremented twice | Inbox outside same tx or changing `eventId` | DB unique keys and event envelope |
| Order stays `CREATED` forever | Inventory result not emitted/routed/consumed | Inventory outbox / result queue |
| Order status overwritten | Missing FSM terminal-state check | `OrderResultService` `WHERE status` |
| Inbox marker exists but stock unchanged | Inbox committed outside business tx | Transaction boundaries |
| DLQ receives no messages | Missing DLX/binding/consumer config | Topology & dead-letter policy |
| Poison loop | Repeated `NACK requeue=true` | Bounded retry/quarantine |
| Maven cannot find `ObjectMapper` | Jackson missing from classpath | Dependency tree / BOM |
| HTTP retry creates two orders | Missing unique key or changing key | `Idempotency-Key` API contract |
| Concurrent orders oversell | Read-then-write stock logic | Atomic conditional `UPDATE` |
| App starts but does not dispatch | `@Scheduled` proxy/scheduling failure | Scheduler lifecycle/logs |
| Messages emitted but order doesn't update | Result listener missing or DB error | Order inbox & result DLQ |

**Prioritize preserving evidence; never delete queues or data tables "to start fresh" when trying to verify at-least-once behavior.**

## 51. Runbook A — Outbox Stuck, RabbitMQ Unavailable

1. Record the time window, order IDs, `PENDING/LEASED` counts, and oldest age.
2. Check RabbitMQ listeners/TLS/auth/vhost/queue topology.
3. Check resource alarms and cluster/quorum health if HA is enabled.
4. Inspect dispatcher scheduling and thread/retry logs.
5. Verify outbox lease expiry and retry timestamps.
6. Never change `eventId` or delete outbox rows.
7. Restore broker/network/credentials and watch publisher confirms/returns.
8. Canary one `eventId`, verifying inventory inbox and stock effect.
9. Reconcile required events and business statuses; handle DLQ/retries.
10. Close the incident after oldest pending age and business SLOs recover.

## 52. Runbook B — Inbox Duplicates Rising, Risk of Double Stock Decrement

1. Capture duplicate event IDs, consumer names, and delivery attempts.
2. Verify `eventId` stability across outbox retries.
3. Verify inbox unique constraints and transaction boundaries.
4. Confirm stock `UPDATE` executes inside the same transaction as the inbox marker.
5. Verify listeners ACK only after commit, never using AMQP `autoAck`.
6. Check the commit-then-before-ACK crash window via staging fault injection.
7. If calling external APIs, verify idempotency at the target API.
8. Never purge queues "to clear duplicates"; valid events may be waiting in the queue.
9. If duplicate business effects already occurred, coordinate compensation through the business owner.
10. Add regression tests and ID reconciliation before release.

## 53. Runbook C — Order Stuck in `CREATED`

1. Verify `ordersdb.orders` has the row and its corresponding `OrderCreated` outbox row.
2. If outbox is not `PUBLISHED`: inspect dispatcher/confirm/return.
3. If published: inspect inventory queue ready/unacked/consumer counts.
4. If inventory inbox already has the event: inspect `reservations` and result outbox.
5. If result outbox is not published: inspect the inventory publisher.
6. If result published: inspect `orders.inventory-result.q` and result DLQ.
7. Check `OrderResultService` logs for terminal-state conflicts or unknown-order errors.
8. Reconcile event IDs across both DBs and RabbitMQ/metrics.
9. Never manually reset order status via SQL without knowing the exact event sequence.
10. Once root cause is fixed, replay the exact ID with dedup and canary verification.

## 54. Runbook D — Poison Payload Detected

1. Record `eventId`, schema version, producer source, and sanitized exception details.
2. Locate the message in the main queue/DLQ/quarantine using metadata.
3. Never use purge to eliminate a single poison event.
4. Verify retries are bounded and not causing a requeue loop.
5. Update producer schema/validator or consumer compatibility.
6. Test the fixed payload in staging and replay a small batch preserving original event IDs.
7. Reconcile inbox/stock/reservations and final order states.
8. Document DLQ ownership/retention and root cause.

## 55. Practical Acceptance Questions

1. Why does writing an order to the DB and publishing directly leave a dual-write gap?
2. What does an outbox make atomic, and what does it not make atomic?
3. Why must the inbox write sit inside the same transaction as the business update?
4. How does a unique HTTP key differ from a unique event ID?
5. Can an event still be published twice even after the broker confirms it?
6. Does a `PUBLISHED` outbox row guarantee the order is already `RESERVED`?
7. Why is `mandatory=true` needed in addition to correlated confirms?
8. Is a confirm timeout treated as `NACK` or `IN_DOUBT`?
9. Why keep the same `eventId` across retries while changing attempt IDs?
10. What problem does `SKIP LOCKED` solve?
11. What duplicate risk does lease expiration create?
12. When a worker dies right after claiming a row, is that row stuck forever?
13. Why avoid holding a DB transaction open while waiting for confirms?
14. How does a conditional `UPDATE` on stock prevent overselling?
15. Why must `reservations.order_id` be `UNIQUE`?
16. On out-of-stock, should the consumer NACK/retry or emit `StockRejected`?
17. What happens on a crash after inventory COMMIT before ACK?
18. On an inbox duplicate, may a new result outbox row be created?
19. Why must consumer ACK happen only after business COMMIT?
20. Does `NACK(requeue=false)` guarantee routing to a durable DLQ?
21. Does a single-node RabbitMQ lab prove HA?
22. For a 3-replica quorum queue, how many online members are needed for majority?
23. If an app retries POST with a **different key**, will the API treat it as the same order?
24. Why must a fresh `eventId` never be generated on each publish attempt?
25. How do you distinguish publisher broker acceptance from consumer business completion?
26. If a result event arrives twice with the same ID, how many times does order status change?
27. If two conflicting result events arrive, how does the code handle them?
28. Why must you monitor the outbox of both services?
29. Once an outbox row is marked `PUBLISHED`, can it be deleted immediately?
30. Can purged messages be recovered from a definitions export?
31. Which event IDs/ledgers must be reconciled to verify zero lost events?
32. Why is `eventId` unsuitable as a Prometheus metric label?
33. If the DB loses data, can the outbox still guarantee event delivery?
34. How would you scale this experiment up to a 3-node quorum cluster?
35. What evidence proves business idempotency, rather than merely healthy connections?
36. Why does the sample code use classic queues in the lab without claiming HA?
37. If a network glitch causes a duplicate, why shouldn't stock be automatically added back?
38. Should you rely on SQL constraints, Java `synchronized`, or a standalone Redis lock to keep stock non-negative?
39. How should HTTP request keys handle retention, tenant scoping, and payload hashes in production?
40. Which parts of this design are an asynchronous saga and which are local ACID transactions?

## 56. Summary and Completion Criteria

The **transactional outbox** turns message-publishing intent into durable state inside the same transaction as the business write. The dispatcher publishes and checks RabbitMQ confirms, yet between broker confirm and DB update there is always a **crash window that creates duplicates**. The **transactional inbox** turns duplicate deliveries into no-ops at the consumer via a unique event ID in a local transaction with business state. RabbitMQ **consumer ACK is sent only after DB COMMIT**.

Complete flow:

```text
HTTP Idempotency-Key
  -> Orders DB: order CREATED + outbox OrderCreated (atomic)
  -> RabbitMQ: publish confirm ACK + no mandatory return
  -> Inventory DB: inbox + stock/reservation + result outbox (atomic)
  -> RabbitMQ: ACK OrderCreated
  -> RabbitMQ: result publish confirm ACK + no return
  -> Orders DB: result inbox + order status terminal (atomic)
  -> RabbitMQ: ACK StockReserved/StockRejected
```

### Mandatory PASS Criteria

- [ ] One HTTP key → exactly one order and one `OrderCreated` logical event.
- [ ] Order and outbox commit/roll back together.
- [ ] Outbox is never marked `PUBLISHED` without confirm ACK or when a mandatory return occurs.
- [ ] Worker crashes / lease expirations never lose outbox events.
- [ ] Inventory inbox marker/stock/reservation/result outbox share a single transaction.
- [ ] Consumer ACKs after business commit; duplicate redeliveries do not decrement stock twice.
- [ ] Stock never goes negative even under concurrent competing orders.
- [ ] `StockRejected` is treated as a business outcome, not retried indefinitely.
- [ ] Orders result inbox and terminal state share a single transaction.
- [ ] Missing bindings/poison events/DLQ entries are detected and handled with clear ownership.
- [ ] Event IDs can be reconciled across both databases and RabbitMQ telemetry.
- [ ] RabbitMQ-down, confirm-before-mark crash, commit-before-ACK crash, and concurrent-order tests all PASS.
- [ ] No purge/reset/delete queue/data-directory shortcuts were used to make tests "green".
- [ ] Security/TLS/HA/backup/capacity controls are added prior to any production deployment.

**Key takeaway:** Outbox + inbox do not create an "exactly-once transport". They allow the application to **tolerate at-least-once delivery** across crash/retry windows, achieving **a single business effect per logical event** whenever all side effects remain inside appropriate transaction/idempotency boundaries.

## Official Reference Documentation

- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — AMQP 0-9-1 Concepts](https://www.rabbitmq.com/tutorials/amqp-concepts)
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch)
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — Production Deployment Guidelines](https://www.rabbitmq.com/docs/production-checklist)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [Spring AMQP — Reference Documentation](https://docs.spring.io/spring-amqp/reference/)
- [Spring AMQP — Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html)
- [Spring AMQP — Listener Containers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
- [Spring Boot — AMQP/RabbitMQ](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [PostgreSQL — Explicit Locking and SKIP LOCKED](https://www.postgresql.org/docs/current/explicit-locking.html)
- [PostgreSQL — SELECT / FOR UPDATE SKIP LOCKED](https://www.postgresql.org/docs/current/sql-select.html)
- [PostgreSQL — INSERT ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html)
- [PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html)
