# CDC Pipeline, Outbox, and Deduplicating Consumer

In an ordering application, creating an order typically requires updating a database and publishing a Kafka event. If the application commits the database first and then sends to Kafka, the process can crash between the two operations and lose the event. If it sends to Kafka first and the database rolls back, consumers may receive an event for an order that does not exist. This is the dual-write problem: two independent systems not sharing a single transaction.

This hands-on lab builds a **Transactional Outbox + Change Data Capture (CDC)** pipeline using PostgreSQL, Debezium, Kafka Connect, and Spring Kafka. The application writes the order and the event in the same database transaction; Debezium reads changes from the WAL and streams events to Kafka; the consumer writes projections using event-ID-based deduplication.

This lesson belongs to the **Hands-on Practice** chapter of the **KAFKA** module. After completing it, you will be able to:

- Explain why dual-write can lose or over-publish events.
- Create an outbox table and write events in the same transaction as business data.
- Configure PostgreSQL logical replication and the Debezium Outbox Event Router.
- Route events by aggregate type and use the aggregate ID as the Kafka key.
- Write a Spring Kafka consumer capable of reprocessing the same event without duplicating side effects.
- Test rollbacks, CDC, ordering, duplicate delivery, and connector recovery.

## 1. Architecture and Data Flow

The lab pipeline consists of four components:

    Spring Boot Order Service
          |
          | Single PostgreSQL transaction
          v
    +-----------------------------+
    | orders                      |
    | outbox_events               |
    +-----------------------------+
          |
          | PostgreSQL WAL / logical replication
          v
    Debezium PostgreSQL Connector
          |
          | Outbox Event Router SMT
          v
    Kafka topic: orders.events
          |
          | key = aggregateid
          v
    Spring Kafka Consumer
          |
          | Single consumer database transaction
          v
    +-----------------------------+
    | processed_events            |
    | order_projection            |
    +-----------------------------+

The application does not publish the event directly after saving the order. It inserts a row into the outbox in the same transaction as the order. When the transaction commits, both rows appear together; when it rolls back, both disappear together. Debezium reads committed changes from the database log and emits events to Kafka.

Consumers must still tolerate duplicate delivery. The connector may replay some records after a restart, connection loss, or offset recovery. Outbox solves atomicity between the source database and the intent to emit an event; it does not by itself create end-to-end exactly-once guarantees for all target systems.

### Technologies and Prerequisites

- Java 17 or higher and Spring Boot/Spring Kafka.
- PostgreSQL with logical replication enabled.
- Running Kafka broker and Kafka Connect worker.
- Debezium PostgreSQL connector and Outbox Event Router SMT installed in Kafka Connect.
- A separate database for consumer projections, or a separate schema managed in an independent transaction.

The examples use PostgreSQL, JSONB, and Debezium 2.x. Property names or plugin installation steps may differ across Debezium, Kafka Connect, and Spring Kafka versions. Consult documentation matching your deployed versions and keep the same connector version across all workers in a distributed Connect cluster.

## 2. Create the Source Database Schema

Create the orders and outbox tables in the same database:

    CREATE TABLE orders (
        id UUID PRIMARY KEY,
        customer_id VARCHAR(100) NOT NULL,
        amount NUMERIC(18, 2) NOT NULL,
        currency VARCHAR(3) NOT NULL,
        status VARCHAR(30) NOT NULL,
        created_at TIMESTAMPTZ NOT NULL DEFAULT now()
    );

    CREATE TABLE outbox_events (
        id UUID PRIMARY KEY,
        aggregatetype VARCHAR(255) NOT NULL,
        aggregateid VARCHAR(255) NOT NULL,
        type VARCHAR(255) NOT NULL,
        payload JSONB NOT NULL,
        timestamp TIMESTAMPTZ NOT NULL DEFAULT now()
    );

Outbox columns follow Outbox Event Router conventions:

| Column | Role |
|---|---|
| id | Unique identifier of the event |
| aggregatetype | Aggregate group used for topic routing |
| aggregateid | Aggregate identifier, used as the Kafka key |
| type | Event type, e.g., OrderCreated |
| payload | Event content |
| timestamp | Event creation timestamp |

In this example, `aggregatetype` is `orders`, so the target topic is `orders.events`. `aggregateid` is the order ID, so events belonging to the same order share the same Kafka key. Keep column names and data types aligned with the SMT configuration; if you rename columns, update the connector config accordingly.

You do not need a separate table per event type. One outbox table can store multiple aggregate types and event types, provided the schema and access policies fit.

## 3. Write the Order and Outbox in the Same Transaction

Define an event with a stable event ID. Include the event ID in the payload so the consumer can deduplicate easily; the Outbox Event Router can also propagate the outbox ID as metadata/headers depending on configuration:

    public record OrderCreated(
            UUID eventId,
            UUID orderId,
            String customerId,
            BigDecimal amount,
            String currency,
            Instant occurredAt) {
    }

Service writing the order and outbox:

    @Service
    public class OrderService {
        private final OrderRepository orderRepository;
        private final JdbcTemplate jdbcTemplate;
        private final ObjectMapper objectMapper;

        public OrderService(
                OrderRepository orderRepository,
                JdbcTemplate jdbcTemplate,
                ObjectMapper objectMapper) {
            this.orderRepository = orderRepository;
            this.jdbcTemplate = jdbcTemplate;
            this.objectMapper = objectMapper;
        }

        @Transactional
        public UUID createOrder(
                String customerId,
                BigDecimal amount,
                String currency) {

            UUID orderId = UUID.randomUUID();
            UUID eventId = UUID.randomUUID();
            Instant now = Instant.now();

            Order order = new Order(
                    orderId, customerId, amount, currency, "CREATED");
            orderRepository.save(order);

            OrderCreated event = new OrderCreated(
                    eventId, orderId, customerId, amount, currency, now);

            final String payload;
            try {
                payload = objectMapper.writeValueAsString(event);
            }
            catch (JsonProcessingException ex) {
                throw new IllegalStateException(
                        "Cannot serialize OrderCreated event", ex);
            }

            jdbcTemplate.update("""
                    INSERT INTO outbox_events
                        (id, aggregatetype, aggregateid, type, payload, timestamp)
                    VALUES (?, ?, ?, ?, CAST(? AS jsonb), ?)
                    """,
                    eventId,
                    "orders",
                    orderId.toString(),
                    "OrderCreated",
                    payload,
                    Timestamp.from(now));

            return orderId;
        }
    }

The code assumes `OrderRepository` and `JdbcTemplate` share the same PostgreSQL `DataSource` and transaction manager. Do not place the outbox write in an independent transaction such as `REQUIRES_NEW`. If the two operations use different transactions, the dual-write bug remains.

Payload serialization happens before the transaction commits. If serialization fails, the runtime exception rolls back the transaction; the order is not persisted alone. Likewise, if the outbox insert fails, the transaction rolls back the order write as well.

Do not call `KafkaTemplate.send()` in this service to emit the same event. Debezium will read the outbox from the WAL once the source transaction commits. Avoid publishing via both CDC and `KafkaTemplate` simultaneously, as doing so creates two emission paths and can duplicate events.

## 4. Enable Logical Replication on PostgreSQL

The Debezium PostgreSQL connector uses logical decoding to read changes. On PostgreSQL, server configuration must meet at least:

    wal_level = logical
    max_replication_slots = 10
    max_wal_senders = 10

Actual values should be sized based on the number of connectors and system load. Changing some parameters may require restarting PostgreSQL. Do not apply directly to production without evaluating maintenance windows and WAL storage capacity.

Create a dedicated user for the connector, granting connection, table read, and replication privileges according to your PostgreSQL version:

    CREATE ROLE debezium LOGIN REPLICATION PASSWORD 'use-a-secret-store';
    GRANT CONNECT ON DATABASE orders TO debezium;
    GRANT USAGE ON SCHEMA public TO debezium;
    GRANT SELECT ON TABLE public.outbox_events TO debezium;

Debezium also needs permissions to create or use a publication and replication slot. Exact privilege requirements depend on the PostgreSQL version, publication configuration, and how the connector is operated. In production environments, prefer creating publications/slots via controlled administrative procedures rather than granting superuser privileges to the connector.

If the connector is allowed to auto-create publications, configure the publication to cover only the captured table list. If creating the publication manually, ensure the outbox table is included in that publication. Slot and publication names must be unique within the cluster and must not be shared across two independent connectors.

## 5. Configure the Debezium PostgreSQL Connector

Before creating the connector, verify that the Debezium plugin and Outbox Event Router SMT are installed on every Kafka Connect worker. One worker missing the plugin can prevent tasks from starting even though the REST API accepted the configuration.

Example connector configuration:

    {
      "name": "orders-outbox-connector",
      "config": {
        "connector.class": "io.debezium.connector.postgresql.PostgresConnector",
        "tasks.max": "1",
        "database.hostname": "postgres",
        "database.port": "5432",
        "database.user": "debezium",
        "database.password": "inject-from-secret-store",
        "database.dbname": "orders",
        "topic.prefix": "orders-cdc",
        "plugin.name": "pgoutput",
        "slot.name": "orders_outbox_slot",
        "publication.name": "orders_outbox_publication",
        "publication.autocreate.mode": "filtered",
        "table.include.list": "public.outbox_events",
        "transforms": "outbox",
        "transforms.outbox.type": "io.debezium.transforms.outbox.EventRouter",
        "transforms.outbox.table.field.event.id": "id",
        "transforms.outbox.table.field.event.key": "aggregateid",
        "transforms.outbox.table.field.event.type": "type",
        "transforms.outbox.table.field.event.payload": "payload",
        "transforms.outbox.route.by.field": "aggregatetype",
        "transforms.outbox.route.topic.replacement": "${routedByValue}.events",
        "transforms.outbox.table.expand.json.payload": "true"
      }
    }

Key points to understand:

- `database.hostname`, `database.port`, `database.user`, `database.password`, and `database.dbname` identify the source database. Never store real passwords in configuration files committed to Git.
- `topic.prefix` identifies the connector in Debezium's internal CDC topics. The Event Router routes outbox events by `aggregatetype`.
- `plugin.name=pgoutput` uses PostgreSQL's built-in logical decoding.
- `slot.name` and `publication.name` identify the logical replication resources.
- `table.include.list` restricts captured tables in this lab.
- `transforms.outbox.*` configures the Outbox Event Router: taking `id` as the event ID, `aggregateid` as the Kafka key, `type` as the event type, and `payload` as the value.
- `table.expand.json.payload=true` tells the SMT to expand the JSON payload so consumers receive structured JSON content rather than an escaped JSON string nested inside.

With this configuration, outbox rows with `aggregatetype` equal to `orders` are routed to the `orders.events` topic, and `aggregateid` becomes the key. Pre-create topics in environments where configuration control matters; do not rely on auto topic creation in production.

The `publication.autocreate.mode` property may differ or be unavailable in older Debezium versions. If using an unsupported version, create the publication per the connector's instructions and set the appropriate auto-create mode. Verify the exact property names for your running connector version.

Register the connector via the Kafka Connect REST API:

    curl -X POST http://localhost:8083/connectors \
      -H "Content-Type: application/json" \
      --data @orders-outbox-connector.json

Check status:

    curl http://localhost:8083/connectors/orders-outbox-connector/status

Both connector and task should be in `RUNNING` state. If the task is `FAILED`, check the stack trace in the response and the Connect worker logs; common causes include missing plugins, publication/slot permissions, incorrect connection details, unreachable database, or invalid SMT configuration.

When the connector starts for the first time, snapshot mode may read existing rows in the captured table. Start the lab with an empty outbox table or have a clear plan for existing rows; otherwise, historical events may be emitted during connector initialization.

## 6. Create the Topic and Verify Key/Ordering

Create the target topic with an appropriate partition count and replication factor for your environment:

    kafka-topics.sh \
      --bootstrap-server localhost:9092 \
      --create \
      --topic orders.events \
      --partitions 6 \
      --replication-factor 1

Replication factor 1 is only suitable for a single broker in a local lab. In multi-broker environments, choose replication factor and `min.insync.replicas` according to data durability requirements.

The Event Router uses `aggregateid` as the key. Thus, all events sharing the same order ID go to the same partition as long as partition count and partitioning rules do not change. Kafka guarantees ordering within a partition, with no global order across the six partitions.

If you increase the topic's partition count, key-to-partition mapping may change. Old and new events for the same order may land in different partitions afterward. If end-to-end ordering per aggregate is mandatory, plan partition changes and test thoroughly before applying.

## 7. Idempotent Spring Kafka Consumer

The consumer writes projections to the target database. Create a table for processed events and a projection table:

    CREATE TABLE processed_events (
        event_id UUID PRIMARY KEY,
        processed_at TIMESTAMPTZ NOT NULL DEFAULT now()
    );

    CREATE TABLE order_projection (
        order_id UUID PRIMARY KEY,
        customer_id VARCHAR(100) NOT NULL,
        amount NUMERIC(18, 2) NOT NULL,
        currency VARCHAR(3) NOT NULL,
        last_event_id UUID NOT NULL,
        updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
    );

The consumer DTO can share the same payload structure:

    public record OrderCreated(
            UUID eventId,
            UUID orderId,
            String customerId,
            BigDecimal amount,
            String currency,
            Instant occurredAt) {
    }

Service processing once per event ID:

    @Service
    public class OrderProjectionService {
        private final JdbcTemplate jdbcTemplate;

        public OrderProjectionService(JdbcTemplate jdbcTemplate) {
            this.jdbcTemplate = jdbcTemplate;
        }

        @Transactional
        public void applyOnce(OrderCreated event) {
            int inserted = jdbcTemplate.update("""
                    INSERT INTO processed_events (event_id)
                    VALUES (?)
                    ON CONFLICT (event_id) DO NOTHING
                    """,
                    event.eventId());

            if (inserted == 0) {
                return;
            }

            jdbcTemplate.update("""
                    INSERT INTO order_projection
                        (order_id, customer_id, amount, currency,
                         last_event_id, updated_at)
                    VALUES (?, ?, ?, ?, ?, now())
                    ON CONFLICT (order_id) DO UPDATE SET
                        customer_id = EXCLUDED.customer_id,
                        amount = EXCLUDED.amount,
                        currency = EXCLUDED.currency,
                        last_event_id = EXCLUDED.last_event_id,
                        updated_at = now()
                    """,
                    event.orderId(),
                    event.customerId(),
                    event.amount(),
                    event.currency(),
                    event.eventId());
        }
    }

Inserting into `processed_events` and updating `order_projection` happen inside the same database transaction. If the projection update fails, the `event_id` insert also rolls back. When the event is redelivered, the consumer can retry from scratch. If the transaction committed while the Kafka offset remained uncommitted, redelivery finds the existing `event_id` and skips duplicating the side effect.

The listener invokes the service:

    @KafkaListener(
            topics = "orders.events",
            groupId = "orders-projection")
    public void onOrderCreated(OrderCreated event) {
        orderProjectionService.applyOnce(event);
    }

The JSON deserializer must be configured to target the controlled DTO. Example in Spring Boot:

    spring:
      kafka:
        consumer:
          enable-auto-commit: false
          key-deserializer: org.apache.kafka.common.serialization.StringDeserializer
          value-deserializer: org.springframework.kafka.support.serializer.JsonDeserializer
          properties:
            spring.json.value.default.type: com.example.events.OrderCreated
            spring.json.trusted.packages: com.example.events
            spring.json.use.type.headers: false

Ensure Jackson has the Java Time module registered if the DTO contains `Instant`. Trust only the required event packages; never open trusted packages to all classes. Select an acknowledgment mode and error handler so offsets are committed only after the listener/service succeeds per application policy. Do not enable time-based auto commit for flows requiring exact control over acknowledgment timing.

Deduplication in the consumer database only protects side effects within that same database transaction. If the consumer calls a payment API or sends an email, those external calls do not roll back with the database. When deduplication is needed for external systems, pass `eventId` as an idempotency key to the target service or write a downstream outbox on the consumer side to dispatch external commands reliably.

## 8. Run the Lab

Execute in order:

1. Start PostgreSQL, the Kafka broker, and Kafka Connect; confirm the connector plugin is present on workers.
2. Enable logical replication and create the database user and publication/slot according to lab configuration.
3. Create the `orders` and `outbox_events` tables; create the `orders.events` topic.
4. Start the Order Service and register the Debezium connector.
5. Verify the connector and task are in `RUNNING` state.
6. Start the projection consumer and verify the target database has `processed_events` and `order_projection` tables.
7. Call the API to create an order.
8. Verify the source database has one `orders` row and one `outbox_events` row with the same order ID in its payload.
9. Read the `orders.events` topic; confirm the event carries the matching event ID, order ID, and key.
10. Verify the consumer database has one `processed_events` entry and one projection row for that order.

You can read the topic with the console consumer to inspect keys and values:

    kafka-console-consumer.sh \
      --bootstrap-server localhost:9092 \
      --topic orders.events \
      --from-beginning \
      --property print.key=true \
      --property key.separator=" : "

If the topic already contains data from previous runs, use a new group ID or limit consumption so old records are not confused with newly generated events. In environments with real data, avoid running `--from-beginning` casually because it can print sensitive payloads.

## 9. Mandatory Test Scenarios

| Scenario | How to execute | Expected outcome |
|---|---|---|
| Successful commit | Create an order normally | Both `orders` and `outbox_events` have rows; Kafka receives one logical event |
| Source rollback | Throw a runtime exception after saving the order and before transaction commit | Neither `orders` nor `outbox_events` has rows; no event is emitted from that transaction |
| Duplicate event | Resend the same payload with the same `eventId` | `processed_events` has only one row for that event ID; projection is not re-applied |
| Two events on same aggregate | Create two sequential events for the same order ID | Same Kafka key and same partition; offsets increase in broker write order |
| Two different aggregates | Create events for two order IDs | May land on the same or different partitions; no global ordering required |
| Connector restart | Pause connector, create event, then restart connector | Event is forwarded once connector recovers; consumer tolerates possible redelivery |
| Consumer restart after DB commit | Let service commit database, then stop consumer before offset is acknowledged | Kafka may redeliver the event; idempotency prevents duplicate updates |
| Malformed schema/payload | Inject a malformed event into a test topic | Consumer logs contextual error; record is retried or quarantined per error policy |

For the rollback test, create a lab-only test branch or endpoint to intentionally throw a runtime exception after writing the outbox. Never expose such a fault-injection endpoint in production.

To verify duplicate handling, republish the same event ID to a test topic or invoke the handler twice with the same DTO. The outcome must show one `processed_events` row and one business side effect. Never generate a new event ID when retrying the same logical event.

## 10. Operations, Retention, and Recovery

### Monitoring the Connector and WAL

Monitor connector/task state, task errors, processing duration, WAL retained by the replication slot, and database disk usage. If the connector stays stopped for a long time, the replication slot can retain unacknowledged WAL and fill PostgreSQL disk quickly. Set alerts on slot lag and have a runbook for unrecoverable connectors; arbitrarily deleting active slots or resetting offsets can break CDC resumption at the exact position.

### Cleaning Up the Outbox

The outbox table grows with event volume. Design retention and cleanup based on required retention duration, connector progress, re-snapshot needs, and investigation requirements. Never delete immediately upon insert just because you saw the event on Kafka once. A safe cleanup process needs to know how far the connector has read and have a recovery plan if the connector must re-snapshot or recreate its slot.

At large scale, you can partition the table by time or use a batched deletion job. Clean up in small batches to avoid long transactions and table bloat. Retain event IDs and necessary metadata in downstream systems so investigations remain possible after outbox cleanup.

### Kafka Retention and Replay

Topic retention must be long enough to cover consumer outages and replay windows. If a consumer is down longer than retention, Kafka may delete events before the consumer reads them. Neither a DLT nor an outbox replaces backup/retention planning for business data.

When replaying, keep the original event ID so consumers recognize the same event. If you need to apply a new business change, emit a new event with a new ID and clear provenance; never mutate an old event and replay it under the same identifier.

## 11. Common Errors and Diagnostics

| Symptom | Possible cause | What to check |
|---|---|---|
| Connector task `FAILED` right at startup | Missing plugin, wrong config, or cannot connect to PostgreSQL | Connect worker logs, connector status, and REST config |
| Events do not appear on topic | Table missing from publication/include list, uncommitted transaction, or wrong SMT routing | Check outbox row, publication, slot, connector task, and target topic |
| Wrong topic name | Wrong `aggregatetype` or route replacement | Compare `aggregatetype` values against route configuration |
| Empty Kafka key | Wrong aggregate ID column name or SMT key mapping | Check `table.field.event.key` and `aggregateid` data |
| Consumer deserialization error | Payload not expanded to JSON or DTO mismatch | Check `table.expand.json.payload`, raw bytes/value, and JSON deserializer |
| Event processed twice | Connector redelivery or consumer committed offset after DB commit failure | Check event ID and `processed_events` |
| Outbox table grows rapidly | Missing cleanup or connector lag | Monitor slot lag, WAL, and retention policy |
| PostgreSQL runs out of disk space | Replication slot retaining WAL too long | Recover connector/slot per runbook and safely reclaim space |
| Per-order ordering violated | Unstable key, parallel consumer processing, or increased partition count | Check key, partition, concurrency, and partition change history |

Never delete a replication slot, publication, or connector offset just to turn status back to `RUNNING`. Before resetting, determine the processed WAL position, remaining outbox rows, and snapshot/replay strategy; resetting improperly can skip or replay large volumes of events.

## 12. Completion Criteria

- [ ] Order and outbox event written in the same database transaction.
- [ ] Verified rollback leaves neither an order nor an outbox row.
- [ ] PostgreSQL logical replication and Debezium connector are operational.
- [ ] Outbox Event Router routes by aggregate type.
- [ ] Kafka key is derived from aggregate ID.
- [ ] Consumer processes events within a target database transaction.
- [ ] `processed_events` table prevents the same event ID from causing duplicate side effects.
- [ ] Duplicate delivery and consumer restart tests both produce correct outcomes.
- [ ] Verified ordering within a partition and understood limitations when increasing partitions.
- [ ] Established monitoring plan for connector, replication slot, WAL, outbox cleanup, and Kafka retention.

The outcome of this lab is a resilient CDC pipeline: the source database atomically records business state and emission intent; Debezium streams events to Kafka; the consumer deduplicates before updating target state. Operated properly, the system tolerates restarts and message redeliveries without depending on single-delivery assumptions.
