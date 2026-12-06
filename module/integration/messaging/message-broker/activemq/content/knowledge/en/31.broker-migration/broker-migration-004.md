# Migrating Policies, Redelivery, DLQ, Expiry, Security, and Resource Limits

> **Chapter:** Broker Migration  
> **Scope:** Migrating operational policies from **ActiveMQ Classic** to **ActiveMQ Artemis** (or standardizing across both brokers): destination policies, redelivery, dead-letter queues (DLQ), expiry, authorization, and resource limits. The focus is preserving **observable business behavior**, not copying XML attribute names verbatim. Configuration examples must be verified on the exact broker/client versions before applying to production.

## 1. Migration Goal: Migrate Semantics, Not Literal Config Files

Both brokers support JMS messaging, queues/topics, persistence, and failed-message handling, but their policy models and enforcement points differ. A Classic configuration may place flow control in `destinationPolicy`, redelivery mostly in client policy, and DLQ on the broker; Artemis typically configures many behaviors under `address-settings`, with redelivery attempts and dead-letter routing managed by the broker.

A successful migration must demonstrate that:

- Valid messages are still sent/received on the right queues/addresses and routing types.
- Failed messages are redelivered with appropriate delays/attempt counts; poison messages reach the right DLQ.
- Expired messages are routed/removed according to the agreed retention contract.
- Producers, consumers, and operators have exact send/consume/browse/manage permissions.
- When resources hit thresholds, the broker applies backpressure or rejects per policy without silently dropping messages.
- Disk, memory, paging, and DLQs have appropriate capacities, alerts, and runbooks.

**Do not treat identically named values as identical semantics.** For example, Classic's `memoryLimit` and Artemis's `max-size-bytes` are not an identical disk quota; Classic `TempUsage` has no 1:1 Artemis metric; and `RedeliveryPolicy` on a Classic client is not `max-delivery-attempts` on an Artemis broker.

## 2. Inventory Effective Policies on Classic Before Writing Target Config

Do not read a single XML block and assume it represents the active running policy. Collect startup configurations, loaded plugins, client URIs, actual destinations, and per-application overrides.

| Group | Classic Items to Inventory | Questions to Answer |
|---|---|---|
| Destination mapping | Queue/topic names, `*`/`>` wildcards, and virtual destinations if any | Which destinations are actually created and routed? |
| Destination policy | `policyEntry`, `memoryLimit`, `producerFlowControl`, related cursors/prefetch | Which queue uses which policy? |
| Redelivery | Client `RedeliveryPolicy`, transaction rollbacks, max redeliveries, delays | How long between the first and final redelivery attempts? |
| DLQ | `sharedDeadLetterStrategy`/`individualDeadLetterStrategy`, prefixes, process expired/non-persistent | Which messages go to DLQ? What is the DLQ queue name? |
| Expiry | Producer TTL/`JMSExpiration`, `expireMessagesPeriod`, expiry plugins/consumers | How are expired messages scanned and handled? |
| Security | Authentication plugins, authorization entries, groups, JAAS/LDAP/SSL | Which roles can send, consume, browse, admin? |
| Resources | `systemUsage` memory/store/temp, KahaDB path, filesystems, temp paths | What are the logical limits and physical capacities? |
| Client behavior | Persistent delivery, transacted sessions, async send, failover URIs, prefetch | What assumptions do clients make about confirmation/retries? |

Build a policy table **by destination pattern** with columns: source pattern, target destination, routing type, producer role, consumer role, redelivery attempts/delay, DLQ, expiry, memory/backpressure, owner, and test case. Record per-queue exceptions for critical queues; broad wildcards can mask specific policies.

### 2.1 Distinguishing Classic and Artemis Wildcards

| Meaning | Classic | Artemis |
|---|---|---|
| Single segment/word | `*` | `*` |
| Multiple segments | `>` | `#` |
| Example matching `orders.created` | `orders.*` | `orders.*` |
| Example matching tree `orders.eu.created` | `orders.>` | `orders.#` |

The two multi-segment wildcards can differ when there is no child segment (e.g., a destination named literally `orders`). Test `orders`, `orders.eu`, and `orders.eu.created`; do not assume replacing `>` with `#` is always equivalent. Precedence order and more-specific `address-setting` selection must also be tested on the target Artemis version.

## 3. Classic → Artemis Policy Mapping Table

| Requirement | ActiveMQ Classic | ActiveMQ Artemis | What to Verify |
|---|---|---|---|
| Destination-level memory | `policyEntry memoryLimit` | `address-setting max-size-bytes` | Measurement scope/units and address mapping |
| Producer backpressure | `producerFlowControl` + `SystemUsage` | `address-full-policy=BLOCK` or `PAGE` | Blocking vs. spilling to disk are different behaviors |
| Persistent store cap | `storeUsage` + persistence adapter | Journal/paging filesystem capacity and memory/address policies | No direct single `storeUsage` byte-limit equivalent |
| Temporary store | `tempUsage` and cursor behavior | Memory/paging/temporary queue lifecycle | Do not map `TempUsage` to a fake metric |
| Redelivery | Client `RedeliveryPolicy` + rollback | Broker `max-delivery-attempts`, delay, multiplier | Attempt count, initial attempt counting, and rollback semantics |
| DLQ | Shared/individual dead-letter strategy | `dead-letter-address` and target queue | Naming, routing type, ACL, retention |
| Expiry | JMS TTL + expiration scan/policy | `expiry-address`, `expiry-delay`, expiry scan | Which messages have TTL, where expired messages go |
| Authentication | Simple/JAAS/LDAP plugins | Suitable security manager/JAAS/LDAP | Identity source and credential rotation |
| Authorization | `authorizationEntry` read/write/admin | Per-address `security-setting` permissions | Browse/manage rights and auto-create |
| Durable topic backlog | Durable subscription destination | Multicast subscription queue | Offline backlog, naming, and retention |

**The mapping table is a starting point, not an automatic converter.** Every row needs tests proving behavior on the target broker. If semantics cannot be preserved identically, document the difference and obtain business owner sign-off before cutover.

## 4. Redelivery: Moving Intentionally from Client Policy to Broker Policy

### 4.1 Where Do Classic Clients and Artemis Brokers Manage Retries?

In Classic, `RedeliveryPolicy` is commonly configured on the OpenWire client to control delays and redelivery counts on session rollback/connection failures. The broker DLQ strategy handles poisoned/client-rejected messages once limits are exceeded per protocol/provider rules. Because policies can differ across consumer clients, two apps reading the same queue might exhibit different retry behaviors.

Artemis can manage redelivery via address settings: `max-delivery-attempts`, `redelivery-delay`, `redelivery-multiplier`, `max-redelivery-delay`. During migration, decide on **one authoritative policy source** and align client behavior; do not let application-level retry loops compound uncontrollably with broker redeliveries.

### 4.2 Classic Client Policy Example

```java
import org.apache.activemq.ActiveMQConnectionFactory;
import org.apache.activemq.RedeliveryPolicy;

ActiveMQConnectionFactory factory =
        new ActiveMQConnectionFactory("tcp://classic.example:61616");

RedeliveryPolicy redelivery = new RedeliveryPolicy();
redelivery.setInitialRedeliveryDelay(1000);
redelivery.setRedeliveryDelay(2000);
redelivery.setUseExponentialBackOff(true);
redelivery.setBackOffMultiplier(2.0);
redelivery.setMaximumRedeliveries(5);
factory.setRedeliveryPolicy(redelivery);
```

This is Classic client-side configuration. During inventory, verify the actual factory used by the application; a consumer might use a different factory or URI overrides. `maximumRedeliveries` must be interpreted alongside the initial delivery and broker/provider behavior, not by reading the raw number in isolation as total attempts.

### 4.3 Artemis Address Settings Example

Example for queues under the `orders` address:

```xml
<address-settings>
    <address-setting match="orders.#">
        <redelivery-delay>1000</redelivery-delay>
        <redelivery-multiplier>2.0</redelivery-multiplier>
        <max-redelivery-delay>30000</max-redelivery-delay>
        <max-delivery-attempts>5</max-delivery-attempts>
    </address-setting>
</address-settings>
```

Values are illustrative: 1-second initial delay, scaled by the multiplier and capped at 30 seconds. Test the actual timeline under your target broker version, transaction rollbacks, consumer crashes, and reconnects. Do not just verify XML properties; measure actual timestamps of each redelivery.

### 4.4 Converting Retry Budgets

Compare two configurations by **timeline**, not just comparing `5` to `5`:

```text
attempt 1: initial delivery
attempt 2: first redelivery after delay
attempt 3..N: later redeliveries with configured backoff
final: route to DLQ or apply provider-specific terminal behavior
```

Create intentional consumer rollback tests and process crash tests. Record delivery counts, the redelivered flag, inter-attempt delays, and when messages enter the DLQ. If the Classic application also manually forwards retry messages to another queue, decouple that flow from broker redelivery before migration; otherwise, a single failure can multiply retry counts.

## 5. DLQ: Migrating Destinations and Failed-Message Ownership

### 5.1 Classic Individual Dead-Letter Strategy

Classic can use per-queue DLQs so operators know which destination a message originated from:

```xml
<destinationPolicy>
    <policyMap>
        <policyEntries>
            <policyEntry queue="orders.>">
                <deadLetterStrategy>
                    <individualDeadLetterStrategy
                        queuePrefix="DLQ."
                        useQueueForQueueMessages="true"
                        processExpired="false"
                        processNonPersistent="false"/>
                </deadLetterStrategy>
            </policyEntry>
        </policyEntries>
    </policyMap>
</destinationPolicy>
```

For example, messages from `orders.created` go to `DLQ.orders.created` under the individual strategy. `processExpired` and `processNonPersistent` are business decisions: whether expired or non-persistent messages should enter the DLQ. Verify the actual behavior of your running Classic version and active policy; do not assume another broker's defaults apply.

### 5.2 Artemis Dead-Letter Address and Queue

Artemis routes messages exceeding delivery attempts to a dead-letter address. You must explicitly define the target address/queue and grant operator permissions:

```xml
<address-settings>
    <address-setting match="orders.#">
        <dead-letter-address>DLQ</dead-letter-address>
        <max-delivery-attempts>5</max-delivery-attempts>
        <redelivery-delay>1000</redelivery-delay>
    </address-setting>
</address-settings>

<addresses>
    <address name="DLQ">
        <anycast>
            <queue name="DLQ"/>
        </anycast>
    </address>
</addresses>
```

This example uses a shared DLQ address. If the Classic source used per-queue individual DLQs, you can create separate DLQ addresses/queues or preserve source property/header conventions; do not dump all messages into one queue if doing so destroys traceability. Verify `ANYCAST` routing and that the address/queue mapping matches the target JMS queue.

### 5.3 DLQ Parity Checklist

- [ ] Same message categories sent to DLQ: poison, max-rollback exceeded, expired, or non-persistent?
- [ ] DLQ naming preserves originating queue/address traceability.
- [ ] Original destination, event ID, correlation ID, exception/reason, and delivery count are preserved or enriched.
- [ ] DLQ has appropriate persistence and dedicated capacity/retention.
- [ ] Producers cannot write directly to the DLQ unless explicitly required.
- [ ] Business consumers cannot accidentally consume from the DLQ.
- [ ] Operators have properly scoped browse/replay/purge permissions.
- [ ] Replay preserves event IDs or idempotency keys, with rate limiting and auditing.
- [ ] Alerts trigger when DLQ grows by count, bytes, or oldest age.

Do not replay in bulk before fixing the root cause of poison messages. Replays require approval, rate limits, and duplicate-effect prevention.

## 6. Expiry: Migrating TTL and Expired Message Handling

### 6.1 Producer-Set TTL and Broker-Enforced Expiry

JMS producers can set a time-to-live (TTL) on send. The broker records an expiration timestamp; once expired, the message is no longer eligible for consumer delivery. Migration must preserve:

- Producer-supplied TTL (or default TTL policy if configured).
- Clock accuracy and synchronization between producers and brokers.
- Destination for expired messages: discard, route to an expiry destination/address, or audit workflow.
- Broker expiration scan and cleanup intervals.
- Impact of expiry on DLQs, durable subscriptions, and backlogs.

Do not confuse **expiry** with **redelivery**. Redelivery involves unacknowledged messages; expiry involves messages past their valid lifetime. Expired messages should not be replayed like failed messages unless explicitly permitted by business rules.

### 6.2 Classic: Producer TTL and Expiration Scan

Producers can set TTL via JMS:

```java
MessageProducer producer = session.createProducer(queue);
producer.setTimeToLive(60_000); // 60 seconds
producer.send(message);
```

Classic destination policies can control how frequently expired messages are scanned:

```xml
<destinationPolicy>
    <policyMap>
        <policyEntries>
            <policyEntry queue="orders.>"
                         expireMessagesPeriod="1000">
                <deadLetterStrategy>
                    <individualDeadLetterStrategy
                        queuePrefix="DLQ."
                        useQueueForQueueMessages="true"
                        processExpired="false"/>
                </deadLetterStrategy>
            </policyEntry>
        </policyEntries>
    </policyMap>
</destinationPolicy>
```

`expireMessagesPeriod` is the scan interval in milliseconds in Classic configuration. `1000` is a lab value only. `processExpired` controls whether expired messages are handled by the dead-letter strategy as DLQ messages; if expiry auditing is needed, define a dedicated destination and test on your exact version. Do not assume expired messages automatically appear in the DLQ.

### 6.3 Artemis: Expiry Address

Artemis can route expired messages to an expiry address. Example:

```xml
<address-settings>
    <address-setting match="orders.#">
        <expiry-address>ExpiryQueue</expiry-address>
    </address-setting>
</address-settings>

<addresses>
    <address name="ExpiryQueue">
        <anycast>
            <queue name="ExpiryQueue"/>
        </anycast>
    </address>
</addresses>
```

If using `expiry-delay`, verify exact version semantics: it applies a TTL to messages without an existing expiration, and should not accidentally overwrite producer-supplied TTLs. The expiry address needs an appropriate queue/routing type and ACLs; without an expiry destination, messages may be discarded per broker behavior.

### 6.4 Expiry Parity Test

Send the same message profile with a 5-second TTL to both source and target brokers:

1. Send a persistent message with no consumer.
2. Send a non-persistent message if used by the workload.
3. Record `JMSExpiration`/expiration metadata and send timestamp.
4. Wait longer than TTL plus the scan interval; verify the message is no longer delivered to business consumers.
5. Inspect the expiry destination/address or DLQ per defined policy.
6. Check offline durable topic subscriptions: expired messages must not linger past contract limits.

Compare **when messages disappear/move**, not merely whether `expiry-address` exists in XML. Differences in scan intervals can keep messages around longer than TTL; if expiry SLAs are strict, measure worst-case timing.

## 7. Security: Migrating Identities, Roles, and Permissions

### 7.1 Separating Authentication and Authorization

- **Authentication:** verifies who the client is (username/password, certificate, LDAP/JAAS, or identity provider).
- **Authorization:** defines which destinations a client may send to, consume from, browse, or manage.
- **Transport security:** TLS protects traffic in transit and authenticates server/client certificates per configuration.
- **Secret lifecycle:** rotation, revocation, expiry, auditing, and keeping secrets outside config files/source control.

Do not copy plaintext Classic user/password entries into the new broker. Create target identities/roles, verify certificate/trust chains, rotate secrets, and run negative permission tests before cutover.

### 7.2 Classic: Authentication Plugin and Authorization Map

Example Classic configuration with simple authentication and authorization plugins:

```xml
<plugins>
    <simpleAuthenticationPlugin>
        <users>
            <authenticationUser username="orders-producer"
                                password="REPLACE_FROM_SECRET_STORE"
                                groups="order-producers"/>
            <authenticationUser username="orders-consumer"
                                password="REPLACE_FROM_SECRET_STORE"
                                groups="order-consumers"/>
            <authenticationUser username="dlq-operator"
                                password="REPLACE_FROM_SECRET_STORE"
                                groups="dlq-operators"/>
        </users>
    </simpleAuthenticationPlugin>

    <authorizationPlugin>
        <map>
            <authorizationMap>
                <authorizationEntries>
                    <authorizationEntry queue="orders.>"
                        read="order-consumers"
                        write="order-producers"
                        admin="broker-admins"/>
                    <authorizationEntry queue="DLQ.>"
                        read="dlq-operators"
                        write="broker-admins"
                        admin="broker-admins"/>
                </authorizationEntries>
            </authorizationMap>
        </map>
    </authorizationPlugin>
</plugins>
```

This illustrates local plugins; production setups often use JAAS/LDAP/certificate integration. Replace password placeholders with proper secret injection. Producers only need `write` on `orders.>`; consumers need `read`; DLQ operators only need `read`/browse/replay per approved workflows. `admin` is destination administration per the authorization map and must not be granted broadly to application users.

### 7.3 Artemis: Permissions by Address Pattern

Artemis defines permissions via `security-setting` and roles. Example:

```xml
<security-settings>
    <security-setting match="orders.#">
        <permission type="send" roles="order-producers"/>
        <permission type="consume" roles="order-consumers"/>
        <permission type="browse" roles="order-operators"/>
        <permission type="createDurableQueue" roles="broker-admins"/>
        <permission type="deleteDurableQueue" roles="broker-admins"/>
        <permission type="manage" roles="broker-admins"/>
    </security-setting>

    <security-setting match="DLQ">
        <permission type="consume" roles="dlq-operators"/>
        <permission type="browse" roles="dlq-operators"/>
        <permission type="send" roles="broker-admins"/>
        <permission type="manage" roles="broker-admins"/>
    </security-setting>
</security-settings>
```

This is a permission mapping; role membership must be supplied by the active security manager/JAAS/LDAP. If queues are auto-created, check whether address/queue creation permissions are needed; do not grant create/delete rights to every producer just to bypass provisioning errors. For DLQs, operators need browse/consume; replay may require send rights to the source destination and must be audited.

### 7.4 Security Parity Requires Positive and Negative Tests

| Identity | Send orders | Consume orders | Browse DLQ | Manage broker |
|---|---:|---:|---:|---:|
| `order-producer` | Allow | Deny | Deny | Deny |
| `order-consumer` | Deny | Allow | Deny | Deny |
| `dlq-operator` | Deny | Deny | Allow | Deny |
| `broker-admin` | Per policy | Per policy | Per policy | Allow |

Always test denied paths. A migration that only tests valid users can accidentally leave permissions overly broad. Verify broker-side authorization failures in logs and ensure clients cannot fall back to anonymous connections.

## 8. Resource Limits: Do Not Copy Byte Limits Mechanically

### 8.1 Classic: SystemUsage and Destination Memory Limits

Classic can set broker-level memory/store/temp limits:

```xml
<systemUsage>
    <systemUsage>
        <memoryUsage>
            <memoryUsage limit="512 mb"/>
        </memoryUsage>
        <storeUsage>
            <storeUsage limit="80 gb"/>
        </storeUsage>
        <tempUsage>
            <tempUsage limit="20 gb"/>
        </tempUsage>
    </systemUsage>
</systemUsage>
```

Destinations can have `memoryLimit` and `producerFlowControl`. These limits control broker usage/backpressure, not hard filesystem-enforced quotas. During migration, measure actual heap/RSS, store bytes, temp bytes, and free disk space; do not rely solely on JMX percentage metrics as physical capacity.

### 8.2 Artemis: Global Memory, Address Thresholds, and Paging Policy

Example:

```xml
<core>
    <global-max-size>536870912</global-max-size>
    <address-settings>
        <address-setting match="orders.#">
            <max-size-bytes>67108864</max-size-bytes>
            <page-size-bytes>10485760</page-size-bytes>
            <address-full-policy>BLOCK</address-full-policy>
        </address-setting>
    </address-settings>
</core>
```

- `global-max-size` bounds the broker-wide memory budget.
- `max-size-bytes` is the per-address memory threshold, not a disk quota.
- `page-size-bytes` controls page file size; it does not cap total paging store usage.
- `BLOCK` applies backpressure; `PAGE` spills messages to disk; `FAIL` rejects; `DROP` can lose messages.

Artemis does not have a `memoryUsage/storeUsage/tempUsage` triad with Classic semantics. Persistent journal, paging, large-message store, and filesystems must be sized separately. Base disk sizing on mount capacity minus reserves and other workloads, not on `max-size-bytes`.

### 8.3 Capacity Cross-Reference Table

| Resource | Classic | Artemis | Acceptance Method |
|---|---|---|---|
| Memory | `memoryUsage` + destination `memoryLimit` | `global-max-size` + address `max-size-bytes` | Heap/RSS and broker/address usage within bounds |
| Persistent storage | `storeUsage` + KahaDB/JDBC | Journal filesystem | Persistent backlog test and disk growth |
| Temporary/non-persistent | `tempUsage` + cursors | Queue/address memory, paging, and lifecycle | Test non-persistent and temporary destinations |
| Paging | Cursor/store behavior per policy | Address paging via `PAGE` | Page bytes, depage rate, and disk reserve |
| Producer backpressure | `producerFlowControl` | `BLOCK`/`FAIL` or `PAGE` | Send latency/exceptions and ingress rate |
| Disk exhaustion | Actual filesystem | Journal/paging/large-message filesystems | Free bytes/inodes, I/O latency, and time-to-full |

Do not translate `storeUsage=80 gb` into `max-size-bytes=80 gb`. They operate at completely different layers. Set address memory thresholds based on heap headroom; set disk capacity based on backlog bytes, persistence overhead, page growth, DLQ, and safety reserves.

## 9. Standardize a Policy Manifest Before Deployment

Do not leave policies buried in two separate XML files. Create a versioned manifest with owners and test evidence to cross-reference source and target. Example row for an order flow:

| Field | Example Value |
|---|---|
| Source destination pattern | `orders.>` |
| Target address pattern | `orders.#` |
| Routing | Queue/`ANYCAST` |
| Producer role | `order-producers` |
| Consumer role | `order-consumers` |
| Redelivery | 5 attempts per measured timeline; backoff capped at 30 s |
| DLQ | `DLQ.orders.*` or per-source DLQ queue |
| Expiry | Producer TTL; expired routed to `ExpiryQueue` |
| Backpressure | Classic flow control; Artemis `BLOCK` |
| Capacity | Benchmarked memory/address thresholds and disk reserve |
| Owner | Business team owning orders |
| Evidence | Test IDs R1–R8, S1–S4, C1–C5 |

The manifest must record the **effective policy**, not merely intended policy. Where policies have per-destination exceptions, add dedicated rows specifying the more-specific pattern. Version the manifest alongside releases so responders know which policy was active during an incident.

### 9.1 Testing Wildcard Conflicts

Suppose you have patterns:

- `orders.#`: general order policy.
- `orders.payment.#`: payment-specific policy.
- `orders.payment.refund`: policy for the refund queue.

Create test destinations at every specificity level as well as an unmatched destination. On Artemis, verify which `address-setting` wins; on Classic, verify which `policyEntry` applies. Never infer precedence solely by eyeballing the XML order.

### 9.2 Defining Routing Types Explicitly

Classic queues usually map to `ANYCAST` addresses/queues in Artemis; topic publications usually use `MULTICAST` with subscription queues. If an address has multiple routing types or JMS clients auto-create destinations, check the actual routing type clients use. Do not leave an address with an incompatible routing type and then misdiagnose send/consume failures as policy bugs.

Explicit address/queue example:

```xml
<addresses>
    <address name="orders">
        <anycast>
            <queue name="orders.created"/>
            <queue name="orders.payment"/>
        </anycast>
    </address>
    <address name="order-events">
        <multicast>
            <queue name="billing-subscription"/>
            <queue name="analytics-subscription"/>
        </multicast>
    </address>
</addresses>
```

This illustrates the routing model; real address/queue mappings must match JMS destinations and client configurations. Never create a new subscription queue without deciding its retention, consumer owner, and expiry behavior.

## 10. Policy Parity Test Matrix

Run on lab/staging brokers using production-like message profiles, producer transaction modes, consumer behaviors, and measurement windows. Record source and target results side by side; capture exact numbers and message IDs rather than just PASS/FAIL.

| ID | Group | Scenario | Evidence to Compare |
|---|---|---|---|
| R1 | Redelivery | Consumer rolls back once | Redelivered flag, delivery count, delay |
| R2 | Redelivery | Consumer process crashes after receive | Reconnect time and redelivery attempt |
| R3 | Redelivery | Exceeds maximum attempts | Final delivery attempt and DLQ arrival |
| R4 | Redelivery | Exponential backoff | Timestamp of each attempt, max delay |
| D1 | DLQ | Poison message from primary queue | DLQ name, original destination, `eventId` |
| D2 | DLQ | Failed non-persistent message | Routed or not routed to DLQ per contract |
| D3 | DLQ | Expired message | Expiry destination vs. DLQ vs. discard |
| D4 | DLQ | Operator replay | Audit trail, rate limit, idempotent business effect |
| E1 | Expiry | Short TTL, no consumer | Expiration timestamp and cleanup timing |
| E2 | Expiry | Offline durable subscription | Expired messages do not persist past contract |
| E3 | Expiry | Message without TTL | Default expiry policy behaves correctly |
| S1 | Security | Producer role sends to valid address | Send succeeds |
| S2 | Security | Producer attempts consume | Authorization denied |
| S3 | Security | Consumer attempts send | Authorization denied |
| S4 | Security | Regular user browses/manages DLQ | Authorization denied |
| C1 | Capacity | Classic memory/store/temp threshold | Blocking/errors, usage manager, and recovery |
| C2 | Capacity | Artemis `BLOCK` | Producer blocks and resumes after drain |
| C3 | Capacity | Artemis `PAGE` | Page growth, disk reserve, depaging |
| C4 | Capacity | Artemis `FAIL` | Exception raised and retry/backoff works |
| C5 | Capacity | Disk near full | Alert fires before threshold, broker avoids corruption |

### 10.1 Redelivery Comparison Criteria

Under identical consumer failures, compare:

- Total deliveries (separating initial delivery from redeliveries).
- Delay between consecutive attempts.
- Exact time the message enters the DLQ.
- Delivery count headers/properties and redelivered flags.
- Queue backlog during retries and impact on other messages.

Do not insist `JMSXDeliveryCount` match identically across every provider/version if semantics differ; what must be preserved is the agreed retry budget and business impact. If exact counts are required for audit, record attempt counts in the application keyed by event ID.

### 10.2 Security Criteria

Run positive and negative tests for every role. Where Classic authorization relies on plugin groups and Artemis relies on JAAS/LDAP roles, prove the identity → role → permission mapping end-to-end. Check:

- Queue and topic destinations.
- Durable/non-durable subscription create/delete.
- Browsing DLQ and replaying to the source queue.
- Address/queue auto-creation.
- Management API/JMX/console.
- TLS trust, client certificates, and credential rotation.

Security migration passes when users hold only required permissions; all out-of-scope operations are denied with appropriate logs/audits.

## 11. Deployment and Cutover Procedure

### 11.1 Before Cutover

1. Finalize the policy manifest, destination inventory, and owner for every queue/topic.
2. Create addresses/queues/DLQ/expiry destinations on Artemis; verify routing types.
3. Apply security roles, credentials, and TLS; run positive/negative tests.
4. Apply redelivery, expiry, and capacity settings; restart/reload as required by the version.
5. Run the full parity matrix on staging using production-like payloads and transaction modes.
6. Benchmark message sizes, store/page growth, consumer ACK rates, and DLQ growth.
7. Verify alerts, dashboards, backup/restore, and operator replay workflows.
8. Prepare a rollback plan with clear decision owners and stop criteria.

### 11.2 Cutover Without Dual Consumer Groups Processing the Same Business Logic

A safe sequence can look like:

1. Throttle producer ingress or enter the maintenance window.
2. Gracefully stop/close old producers; confirm in-flight transactions committed or unknown outcomes are logged.
3. Drain old queues if migrating backlog by processing on Classic; or run a tested bridge/data migration process if unprocessed messages must move.
4. Stop old consumers and confirm no active consumer remains on the same business partition.
5. Switch producers to Artemis; send a canary event with a dedicated event ID.
6. Verify send/commit, routing, security, consumer ACK, and business effect.
7. Gradually reopen ingress; monitor redelivery, DLQ, expiry, address size, paging, and disk.
8. Shut down the old broker only after backlog, in-flight, and transaction states are reconciled.

Never run two consumer fleets concurrently against one logical queue without an idempotency/partitioning contract. If dual-publishing for shadow testing, use isolated destinations and consumers; never execute business side effects twice.

### 11.3 Rollback

Rollback must answer first:

- Which messages were received and committed by Artemis?
- Which messages were already processed by consumers on Artemis?
- Which messages remain pending/in-flight or in DLQ/expiry addresses?
- Are there any producer send/commit calls with unknown outcomes awaiting reconciliation?
- How do we return unprocessed events to Classic without breaking ordering or causing duplicate effects?

If Artemis has already accepted new messages, you cannot just flip producer URIs back to Classic and abandon messages on Artemis. You must drain, reverse-bridge, or perform a controlled replay with stable event IDs. Never let both brokers accept the same producer traffic simultaneously without explicit deduplication and routing design.

## 12. Common Migration Issues and Troubleshooting

| Post-Cutover Symptom | Possible Cause | Remediation |
|---|---|---|
| Messages never reach DLQ | Address pattern mismatch or different max attempts | Check effective `address-setting` and test rollback |
| Messages land in a shared DLQ, losing origin | Used shared DLQ instead of individual mapping | Split DLQs by address or preserve source metadata |
| Expired messages vanish | Missing `expiry-address` or different policy | Compare TTL, `expiry-address`, and routing |
| Producers block sooner than Classic | Lower Artemis `BLOCK`/address max or consumer lag | Measure memory/address thresholds and ACK rates instead of blindly raising limits |
| Disk fills rapidly after switching to `PAGE` | Insufficient paging headroom or ingress > egress | Throttle ingress, scale consumers/storage, monitor page growth |
| Consumers get authorization denied | Wrong role mapping or address permissions | Check `security-setting` and identity provider |
| Producers send ok, consumers get nothing | Wrong routing type or queue mapping | Verify `ANYCAST`/`MULTICAST` and JMS destinations |
| Retries happen far more frequently | App retries stacking with broker redelivery | Pick one retry owner and recalculate the timeline |
| DLQ replay causes duplicate effects | Event ID changed or consumer lacks inbox | Preserve idempotency key and audit replays |
| Old queue empty, messages missing in Artemis | Backlog not migrated or misconfigured bridge | Reconcile source/target event IDs and counts/bytes |

## 13. Final Acceptance Checklist

- [ ] Complete Classic inventory: destination patterns, effective policies, client overrides, plugins, and resource usage.
- [ ] Classic/Artemis wildcard mapping tested with and without child segments.
- [ ] Routing types and queue/subscription mappings verified.
- [ ] Redelivery attempts, delays, multipliers, and DLQ timing measured.
- [ ] DLQs preserve source destination, event ID, and operator permissions.
- [ ] Expiry TTL, scan timing, and expiry destinations tested.
- [ ] Authentication, authorization, and TLS have positive/negative tests.
- [ ] Memory/address thresholds, store/page capacities, and filesystem reserves benchmarked.
- [ ] Producer backpressure does not turn into silent drops or OOM.
- [ ] DLQ/expiry queues have retention, alerts, and replay workflows.
- [ ] Canary event produces business side effects exactly once.
- [ ] Backlogs, in-flight messages, and unknown outcomes reconciled before retiring old broker.
- [ ] Rollback rehearsed with stable event IDs and no dual-consumer side effects.

**Conclusion:** Migrating policies from Classic to Artemis means migrating the **behavior** of redelivery, DLQ, expiry, authorization, and resource controls. Classic typically combines destination policies, client redelivery, and dead-letter strategies; Artemis typically manages many behaviors through address settings, DLQ/expiry addresses, and security settings. There is no 1:1 conversion for byte limits or retry counts. A migration passes only when parity tests prove retry timelines, routing, expiry, access controls, and backpressure, and cutover/rollback reconcile every pending, in-flight, and unknown-outcome message.
