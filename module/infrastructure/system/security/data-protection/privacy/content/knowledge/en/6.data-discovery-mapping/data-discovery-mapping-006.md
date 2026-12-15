# Data in Message Queues and Caches

> **Chapter:** Data Discovery and Mapping  
> **Scope:** SECURITY_DATA_PROTECTION_PRIVACY — understanding how personal data traverses asynchronous systems and caching layers, in order to establish purpose specification, data minimization, sharing governance, retention, deletion, and privacy impact assessment.

## Learning Objectives

After this lesson, learners will be able to:

1. Describe the path of personal data inside **message queues / event streams** and **caches**, including commonly overlooked copies.
2. Identify personal data in **payloads, headers, routing keys, cache keys, metadata, logs, dead-letter queues, and backups**, rather than inspecting only the primary database.
3. Build a **data inventory** and **data flow map** for queues, event streams, consumers, and caching tiers.
4. Distinguish **TTL, retention, acknowledgment, eviction, compaction, replay, and deletion**, and understand why they do not automatically mean data has been deleted everywhere.
5. Propose **Privacy by Design** controls including data minimization, access control, encryption, retention limits, deletion workflows, and preventing data resurrection after deletion.
6. Analyze a real-world scenario to map data and assess privacy risks.

## 1. Scenario: Account Deleted Yet Data Still Appears

An online learning platform lets learners update their email and request account deletion. The primary database deleted the profile per workflow. Yet a few days later:

- Support staff find the old email inside a **dead-letter queue (DLQ)** holding failed notification-delivery events.
- A recommendation service still displays the old display name because it reads from **cache**.
- A consumer replays event history and **recreates part of the deleted profile**.
- Monitoring logs contain full payloads from failed processing attempts.

The application may have processed the database delete command properly, yet **data still persists and can continue being processed in intermediary components**.

This is the central problem of data discovery and mapping: knowing **where data passes through**, **where it is copied**, **who can access it**, **how long it persists**, and what happens when users edit, withdraw choices, or submit valid deletion requests.

## 2. Why Do Queues and Caches Belong in Data Protection Scope?

Message queues and caches are often called "technical infrastructure". Yet from a privacy standpoint, they can still **store, transmit, and process personal data**.

**Message queues** let sending and receiving components execute asynchronously. A message broker or streaming system can retain messages awaiting consumers, for retries, or for replay depending on product and configuration. Examples: email queues, account signup event streams, lesson completion notifications.

**Caches** keep copies of data or computed results to reduce latency and system load. Caches can live in process memory, Redis/Memcached, API gateways, CDNs, browsers, or across multiple layers simultaneously. Examples: displayed profile details, computed access rights, personalized search results.

### 2.1. Differences in purpose and data form

| Aspect | Message queue / event stream | Cache |
| --- | --- | --- |
| **Primary purpose** | Hand off work, events, or data between components | Serve data again faster or avoid repeated computation |
| **How copies form** | Producer emits message; broker stores/routes; consumer may write elsewhere | App writes value to cache or cache stores response content automatically |
| **Where data resides** | Payload, headers, key, topic/queue, retries, DLQ, consumer, logs, backups | Key, value, index, memory, replicas, snapshots, disk persistence, CDN, browser |
| **Lifecycle mechanisms** | Acknowledgment, message retention limit, size limit, offset, retry, DLQ, compaction depending on type | TTL, invalidation, eviction, updates, replicas, backups, browser/CDN |
| **Typical risks** | Unexpected data persistence, replays, repeated retries, fan-out to many consumers | Returning stale/wrong-subject data, key leakage, shared caches, over-retention or missed invalidation |
| **Points to check** | Producers, brokers, subscriptions/consumers, schemas, configs, DLQs, downstream storage | Cache writers/readers, key structure, TTL, namespaces, HTTP cache policies, invalidation, and copies |

**Note:** not every queue retains messages after consumer processing, and not every cache persists to disk. Actual behavior depends on system type, deployment mode, and configuration. Thus data maps must reflect real implementation rather than guessing from technology names.

### 2.2. Illustrating an asynchronous flow with cache

~~~~mermaid
flowchart LR
    U[Learner] --> API[Profile API]
    API --> DB[(Account DB)]
    API --> P[Producer: profile.updated]
    P --> Q[(Broker / Topic)]
    Q --> C1[Notification consumer]
    Q --> C2[Cache update consumer]
    C1 --> M[Email service]
    C1 --> DQ[(Retry / DLQ)]
    C2 --> K[(Profile cache)]
    K --> B[Profile page]
    DB --> API
~~~~

Each arrow can be a **personal data processing flow**. If email is present in the message, then the broker, notification consumer, DLQ, and error logs may all store or transmit email; if display name is cached, both cache key and value belong in the inventory.

## 3. Where to Find Personal Data Inside Message Queues?

Many teams search for personal fields only in the **message body/payload**. This misses data sitting outside the body or replicated across the system.

### 3.1. Message structures to discover

A message may contain the following parts:

| Part | Example | Risks |
| --- | --- | --- |
| **Payload / body** | Notification email, name, support request text, learning history | Contains info exceeding purpose; stored in broker and multiple consumers |
| **Message key / partition key** | User ID, email, phone number, session ID | Easily surfaces in monitoring tools, logs, and operational snapshots |
| **Headers / attributes** | Tenant ID, request ID, tokens, recipient name, tracking ID | Headers can also be copied, stored, and forwarded |
| **Routing key / topic / queue name** | Partitioned by customer or user | Identifiers exposed inside metadata or resource names |
| **Timestamp / offset / delivery metadata** | Publish time, retry count, consumer ID | Can help reconstruct behavior or link to other records |
| **Processing errors** | Exceptions containing full payload, request URL, or parameters | Info leaks into logs, error trackers, and DLQs |
| **Consumer-side copies** | History tables, caches, analytics warehouses, sent emails | Data leaves broker under separate lifecycles |

Example of a profile-change notification message:

~~~~json
{
  "key": "user-42",
  "headers": {
    "event_type": "profile.updated",
    "trace_id": "trace-demo-123"
  },
  "payload": {
    "user_id": "user-42",
    "email": "learner@example.test",
    "display_name": "Illustrative Learner",
    "updated_at": "2026-11-30T09:00:00+07:00"
  }
}
~~~~

Identifiers and emails in this example are dummy data. Even when replacing email with an internal ID, that ID can still link to an individual through databases or other systems; **pseudonymization does not automatically turn data into anonymous data**.

### 3.2. Infrastructure types to distinguish

- **Work queues:** consumers fetch tasks, process, and acknowledge; inspect unacked retention, retries, timeouts, and DLQs.
- **Event streaming / distributed logs:** multiple consumers can read the same events with independent offsets; inspect event retention limits and replayability.
- **Pub/sub:** messages can broadcast to multiple subscribers; inventory each subscriber and its storage channels.
- **Delayed / scheduled queues:** messages may wait hours or days before processing; send time cannot be treated as end of storage.
- **Retry queues and DLQs:** failed messages often persist longer than the main processing path and may hold both payload and failure reasons.

Example technologies include Kafka, RabbitMQ, SQS, Pub/Sub, or equivalents. Product names **are insufficient to determine retention policies**; read active configs for specific topics, queues, subscriptions, and backup setups.

### 3.3. "Hidden" data in logs, traces, and observability tools

When a consumer fails, a developer might add:

~~~~text
ERROR cannot process event: {"user_id":"user-42","email":"learner@example.test",...}
~~~~

Even after the broker deletes or expires the message, this error log can remain inside the monitoring platform. Points to inspect include:

1. Producer logs before publishing.
2. Broker logs, audit logs, and admin consoles.
3. Consumer logs during schema parsing or error handling.
4. Traces, metric labels, correlation IDs, and crash reports.
5. Data sent to logging/observability vendors.
6. Retry queues, DLQs, replay tools, and exports downloaded by operators.

**Principle:** do not dump full personal payloads into logs just to debug. Use error codes, event types, scoped IDs, and minimal operational metadata; if sensitive content is genuinely needed for incident handling, restrict access and retention time.

## 4. Where to Find Personal Data Inside Caches?

Caches span multiple layers, each potentially holding different data types and deletion mechanisms.

### 4.1. Easily overlooked cache locations

| Layer | Example | What to determine |
| --- | --- | --- |
| **Local / in-process cache** | In-service map, worker memory | What values are held, when refreshed, isolated by tenant/user, how many sessions spanned? |
| **Distributed cache** | Redis, Memcached, key-value stores | Keys, values, TTL, replicas, eviction, backup/persistence, admin access, environment scope |
| **Application / query cache** | Query results, ORM cache, aggregates | Cached by which parameters, which users can receive results, how invalidated? |
| **HTTP / reverse proxy cache** | Gateway, proxy, edge | Cache headers, cache keys, could private content be cached in shared storage? |
| **CDN / edge cache** | Pages or responses cached at edge POPs | Public or personalized content, expiration, purge, geographic scope |
| **Browser / client storage** | HTTP cache, service worker, IndexedDB, localStorage | What data is stored on device, persists past logout, who shares the device? |
| **Third-party caches** | SDKs, analytics tools, or search services | Processing terms, where data goes, lifecycle, and deletion capabilities |

A data map that lists only Redis while ignoring HTTP caches or browser storage can miss copies living outside servers.

### 4.2. Cache keys can also contain personal data

Examples of keys **to avoid by default**:

~~~~text
profile:learner@example.test
search:user-42:sensitive-keyword
session:phone-number
~~~~

Keys frequently show up in admin dashboards, logs, diagnostic commands, key listings, or metrics; hence, **do not assume only values need protection**. Prefer purpose-scoped keys using appropriate internal identifiers, avoiding putting raw emails, phone numbers, sensitive queries, or secrets directly into key names. Even with internal IDs, keys may remain personal data if linkable back to individuals.

### 4.3. Cache values and risk of cross-user data mixing

An error-prone example:

~~~~text
cache_key = "dashboard:latest"
cache_value = personalized_dashboard_for_current_user
~~~~

If multiple users query a key lacking proper scoping, a later user can receive the previous user's dashboard. This is both a security risk (wrong-person access) and a privacy impact.

For data requiring user or tenant isolation, ensure **cache keys, access conditions, and retrieval logic enforce the right scope**. Merely adding user ID to the key is not enough: the application must still authenticate and verify permissions where data is accessed.

### 4.4. HTTP caching and personalized content

An API returning private profiles can use HTTP cache policies restricting shared caching. Example:

~~~~http
Cache-Control: no-store
Content-Type: application/json
~~~~

This illustrates responses containing sensitive info **that should not be cached**. Choose configs based on purpose, response type, and actual system behavior. For data permitted to cache privately per user, clearly design cache scope, authentication, expiration, and deletion/invalidation. Avoid using public caching by default for personalized responses.

## 5. Mapping Data Flows: Looking Across Components

To discover data in queues/caches, connect **source → intermediary → processor → store → recipient → deletion point**.

### 5.1. Reference map

~~~~mermaid
flowchart TD
    U[Data subject] --> API[API / Application]
    API --> DB[(Primary database)]
    API --> PC[Producer / Outbox]
    PC --> BR[(Queue / Event broker)]
    BR --> W1[Profile consumer]
    BR --> W2[Notification consumer]
    BR --> W3[Analytics consumer]
    BR --> RETRY[(Retry / DLQ)]
    W1 --> REDIS[(Distributed cache)]
    W2 --> EXT[Notification provider]
    W3 --> DW[(Analytics store)]
    API --> LOCAL[(Local cache)]
    API --> EDGE[(CDN / Browser cache)]
    API -. Logs / Traces .-> OBS[(Observability)]
    W1 -. Logs / Traces .-> OBS
    W2 -. Logs / Traces .-> OBS
    W3 -. Logs / Traces .-> OBS
    DB -. Backups .-> BACKUP[(Backup)]
    REDIS -. Snapshots / Replicas if configured .-> RBACK[(Cache replica / backup)]
~~~~

The diagram only illustrates common possibilities. Real systems may have multiple consumer groups, topics, deployment regions, backups, and third-party services. Every branch carrying data must be checked independently.

### 5.2. Sample data inventory table

| Component | Fields potentially present | Purpose | Owner / accessors | Retention / deletion |
| --- | --- | --- | --- | --- |
| Topic `profile.updated` | User ID, changed attributes, timestamp | Profile sync | Platform team; subscribed consumers | Inspect retention, retries, replay, and copies |
| DLQ of `profile.updated` | Failed messages, headers, failure reason | Investigate and reprocess | Authorized operations team | Error handling and DLQ purge workflow |
| Redis profile cache | Account key, display name, UI preferences | Speed up profile loads | Profile API, authorized operations | TTL, invalidation on edit/delete, replicas/backups |
| Analytics events | Linked ID, event type, timestamp, progress | Measure effectiveness and improve content | Analytics team; vendor if any | Separate durations for raw and aggregated data |
| Error logs | Event type, trace ID, possibly message | Troubleshooting | Engineering, monitoring platform | PII filtering policy, access rights, retention |
| Browser cache | Responses/files and possibly personalized data | Fast client-side access | App and user device | Cache policy, logout cleanup, device clearing |

The table must be populated with **actual configuration values and real owners**, never "default" guesses for retention. For each component, distinguish intended config, live value, and verification method.

### 5.3. Metadata template to record per flow

During inventorying, each row should minimally answer:

- **Resource name and ID:** system, environment, topic/queue/cache namespace, deployment region; avoid putting secrets in docs.
- **Producers and consumers:** producing service, receiving service, subscriptions, accountable engineering contacts.
- **Data subject:** whom the data relates to (users, staff, third parties in files).
- **Schema / format:** event type, payload, headers, key; which fields are personal data.
- **Purpose and processing basis:** why processed, what data level is needed for functionality, applicable conditions.
- **Transmission paths and recipients:** internal systems, vendors, subprocessors, or other processing regions.
- **Access controls:** service accounts, admin roles, read/write/export permissions.
- **Lifecycle:** TTL, retention, retries, DLQ, replay, compaction, eviction, snapshots/backups, purge.
- **Individual rights:** how to locate, rectify, restrict, or delete data upon valid request.
- **Evidence:** schema version, owner, inspected configs, review date, paths to authorized technical docs.

## 6. Step-by-Step Discovery of Queues and Caches

Data discovery does not mean reading every live message indiscriminately. First leverage **configs, schemas, code, and metadata**, then verify with authorized samples or suitable test data.

### Step 1 — Define business scope

Pick a specific journey, e.g.: learner updates email; creates account; saves progress; requests deletion. State product purpose, involved personal data groups, and participating services.

### Step 2 — List emission and consumption points

For each journey, identify:

1. APIs or tasks creating messages.
2. Topics, queues, subscriptions, event buses, and routing keys.
3. Consumers, retry workers, DLQs, and operational/replay tools.
4. Caches written/read/invalidated, including local caches and CDNs.
5. Databases, analytics warehouses, email services, and external systems receiving data downstream of consumers.

Do not stop at the first consumer. A consumer can emit further messages, write to another cache, or copy to a data warehouse.

### Step 3 — Read data contracts and active configurations

Inspect schemas (JSON Schema, Avro, Protobuf, or other formats), event docs, broker configs, cache settings, backup policies, ACLs, and actual implementations.

Example minimal event contract:

~~~~json
{
  "event_type": "lesson.completed",
  "event_version": 2,
  "user_ref": "internal-ref-42",
  "lesson_id": "lesson-006",
  "occurred_on": "2026-11-30"
}
~~~~

This illustrates **less data**; `user_ref` can still be personal data due to linkability. Do not conclude data is anonymous just because email is absent.

### Step 4 — Inspect error and operational branches

Commonly missed branches:

- Infinite retries or repeated retries with original payloads.
- DLQs with no processing SLA or no owner.
- Consumers logging raw messages on schema errors.
- Admin UIs exposing payloads to many roles.
- Replay tools exporting messages to files.
- Snapshots or cache persistence creating disk copies.
- Analytics pipelines pulling from the broker without appearing on diagrams.

### Step 5 — Verify with authorized test data

Generate a test event with **dummy identifiers** in a suitable environment, trace its path, and test modifying and deleting the info. Inspect cache keys/values, message headers, logs, and DLQs within authorized scope. If inspecting real data is necessary, access only required samples under active policies and permissions, avoiding copying sensitive info into tickets or personal tools.

### Step 6 — Reconcile diagram with reality and confirm owners

Compare expected lists against live components, documenting missing info, owners responsible for verification, and interim controls. Update the map when adding topics, consumers, SDKs, cache namespaces, or changing retention periods.

## 7. Retention, TTL, Eviction, Compaction, and Deletion: Never Confuse Them

Many privacy incidents start with "this data expires automatically", yet systems have distinct lifecycle mechanisms.

| Mechanism | Technical meaning | What **cannot be inferred** |
| --- | --- | --- |
| **Message acknowledgment / delete-after-consume** | Consumer confirms completion per queue mechanics; message may leave the main queue | Does not prove data disappeared from retries, DLQ, logs, consumers, or copies |
| **Broker retention** | Broker limits time/size retaining records per configuration | Does not automatically apply to data copied or exported by consumers |
| **Replay / offset reset** | Re-reads events still present in logs | Does not mean individual-level deletion is supported; can recreate old data |
| **Log compaction** | Keeps/updates records per key per broker mechanics; may use tombstones in some models | Not an instant delete across all replicas or consumers; behavior depends on config |
| **Cache TTL** | Value expires from validity after set duration | Does not delete data in source DB, logs, snapshots, or other cache tiers |
| **Eviction** | Cache drops values due to memory pressure/policy | Does not guarantee predictable deletion timing; values can linger if not evicted |
| **Invalidation** | Marks or removes cache entries when data changes | Does not automatically propagate to all cache tiers, replicas, browsers, or backups |
| **Backup retention** | System retains redundant copies on schedule | Does not guarantee copies disappeared immediately after primary deletion |
| **Purge / deletion workflow** | Process ending data lifecycle per purpose, scope, and applicable obligations | Complete only when processed systems, exceptions, and verification methods are stated |

### 7.1. TTL is not the answer to every deletion request

Suppose a Redis profile cache has a 24-hour TTL. When a user changes their display name, the stale cached version may still be served during that TTL if the app fails to invalidate. If the user requests account deletion, waiting 24 hours **does not by itself prove** compliance with the request and applicable statutory timelines; sensitivity, usage, copies, and specific conditions must still be evaluated.

TTLs can also be **refreshed** by app logic, or a key can expire only to be repopulated from an older database/broker copy. Check cache creation, refresh, and invalidation logic.

### 7.2. Consumer deleted, yet broker may still hold events

In a streaming system, a consumer reading an event and writing results to a database does not mean the message vanished from the broker's log. Other consumers may read retained history; offsets track consumption position, not privacy policy.

Every deletion policy must examine **retention duration at the broker**, replayability, DLQs, exports, and places where consumers copied data. For systems using compaction or tombstones, understand actual behavior and effective timing of the technology and config in use; do not use a single deletion event as sole proof that data is gone everywhere.

### 7.3. Cache persistence, replicas, and backups

Distributed caches can have replicas and disk-persistence modes. Deploying Redis with snapshot or append-only persistence means data may appear in saves or replicas depending on configuration. Pure in-memory caches have a different lifecycle.

The data map must distinguish:

- **Data actively read by the application**.
- **Data still sitting in cache memory or other nodes**.
- **Data existing in snapshots, backups, logs, or observability systems**.
- **Data regenerable from sources or old event streams**.

Relying solely on a key delete command or TTL value is insufficient to describe all these layers.

## 8. Privacy by Design for Events and Caches

### 8.1. Emit only data needed by consumers

An uncontrolled event-publishing pattern sends the **entire account record** on every change:

~~~~json
{
  "event_type": "profile.updated",
  "user_id": "user-42",
  "full_profile": {
    "email": "learner@example.test",
    "phone": "example-only",
    "birth_date": "2000-01-01",
    "home_address": "demo-address",
    "display_name": "Sample Learner"
  }
}
~~~~

If the consumer only needs to know **display name changed**, sending birth date, address, or phone number is excessive.

A data-minimized variant:

~~~~json
{
  "event_type": "profile.display_name_changed",
  "event_version": 1,
  "user_ref": "internal-ref-42",
  "display_name": "New Display Name",
  "occurred_at": "2026-11-30T09:00:00+07:00"
}
~~~~

In some designs, consumers may need only the ID and change type and fetch minimal attributes via an authorized API. That reduces data on the broker yet introduces inter-service dependency, API load, and new access risks; weigh against purpose and operational requirements.

### 8.2. Restrict recipients from the architecture level

- Separate topics/queues by purpose and consumption scope where reasonable.
- Use service accounts and ACLs allowing consumers to read only necessary sources.
- Control permissions to read payloads, view headers, administer DLQs, and run replays.
- Review before adding a new subscriber, as it may constitute a **new data recipient**.
- Do not feed one rich personal-data stream to every analytics need just for convenience.

### 8.3. Design caches to avoid leaks and stale data

- Keep sensitive info out of keys, URLs, and namespace names.
- Partition caches by tenant/user/permission context when values cannot be shared.
- Do not cache personalized responses in shared tiers without ensuring proper scoping.
- Define TTLs aligned with purpose and required freshness, paired with invalidation on key changes.
- Update or invalidate caches when access rights, account status, or relevant consents change.
- Inspect backups, replicas, logs, and client-device storage when designing deletion mechanisms.

### 8.4. Protect messages and caches

Appropriate security controls may include encryption in transit, encryption at rest, broker authentication, separated read/write permissions, secret protection, environment isolation, audit logging, restricting admin UI access, and incident handling.

**Encryption does not replace purpose limitation.** An authorized consumer with valid read rights can still use data beyond its original purpose. Privacy requires technical controls alongside usage rules and accountability.

## 9. Deleting and Rectifying Data Across Queues/Caches

Upon a valid data subject request or end of purpose, processes must be able to locate and handle relevant data across all controllable components, subject to retention exceptions under applicable rules.

### 9.1. A deletion scenario to handle

A learner requests account deletion. The system stores profiles in DB, emits events to a broker, caches display names in Redis, and has an analytics consumer.

~~~~mermaid
sequenceDiagram
    participant U as Learner
    participant A as Account Service
    participant D as Database
    participant B as Broker
    participant C as Consumer
    participant K as Cache
    participant W as Privacy Coordinator
    U->>A: Valid deletion request
    A->>W: Determine scope, basis, and exceptions
    W->>A: Authorize execution per scope
    A->>D: Delete / restrict appropriate data
    A->>B: Emit deletion signal
    B->>C: Consumer receives signal
    C->>K: Invalidate / purge related cache entries
    C->>C: Handle copies or derived data in scope
    C-->>A: Record processing outcome
    A-->>U: Respond per workflow and applicable deadlines
~~~~

**This is a conceptual diagram**, not a promise that one deletion event suffices to satisfy obligations. For broker history, consumer-exported data, or existing DLQs, corresponding retention policies must be checked. Also account for partial deletion failures or deletion events arriving after previously queued update events.

### 9.2. Preventing data resurrection on replay

A subtle risk is **data resurrection**: the system deleted data in active stores, yet a consumer replays old events and recreates the information.

Example sequence:

1. Day 1: broker stores `profile.created` containing display name.
2. Day 5: learner's deletion request is approved; database and cache deleted.
3. Day 6: a new consumer replays from Day 1 to rebuild summary tables.
4. Consumer is unaware the account was deleted and writes the old profile back.

Strategies to consider depending on architecture:

- Maintain a **deletion-state indicator** during processing/replay to avoid restoring terminated data, while minimizing data retained in that indicator.
- Check event ordering, versions, and current state before updating target stores.
- Build workflows handling personal data in event history, DLQs, and backups within technical feasibility and applicable requirements.
- Test deletion after retries, after replays, and when a consumer resumes after prolonged downtime.
- Record outcomes per system and track unhandled portions; do not report full success merely because the primary database deleted.

Retaining a marker to prevent resurrection can itself constitute processing personal data. Design such markers with dedicated purpose, basis, access control, and retention limits, avoiding keeping full profiles indefinitely under the label "tombstone".

### 9.3. Rectifying inaccurate data must also traverse intermediary layers

When a learner updates email or changes name, stale caches may display wrong info; update messages may arrive late or be retried. Determine:

- Which record is the authoritative source (source of truth).
- How consumers handle duplicate, late, or out-of-order events.
- By which keys and scopes caches are invalidated/updated.
- Whether inferred data or analytics copies based on old values need updating.
- Cases where history must be retained under a valid obligation and how historical use is restricted.

## 10. Typical Privacy Risks and Controls

| Situation | Impact on individuals | Control direction |
| --- | --- | --- |
| Producer broadcasts full profile to many consumers | Data shared beyond need, hard to govern recipients | Minimal event contracts, purpose-scoped topics, restrict consumers |
| Error queue keeps sensitive messages indefinitely | Data lingers and many operators can read it | DLQ owner, clear retention, error handling, and scheduled purge |
| Error logs contain full payloads | Out-of-purpose copies, broadened access | Redaction at source, minimal logging, access control, and retention |
| Cache keys contain email or sensitive keywords | Identifiers exposed in admin/monitoring tools | Low-info keys, key-listing access control, avoid embedding sensitive content |
| Personalized cache uses shared key | Others receive data not belonging to them | Scoped cache keys; authentication/authorization; user-isolation testing |
| Long TTL without invalidation on permission change | Continues displaying stale or unauthorized data | Event-driven invalidation, fitting TTL, grant/revoke testing |
| Consumer replays after deletion | Deleted data is recreated | Replay controls, scoped deletion markers, recovery testing |
| External SDK receives detailed events | Tracking or out-of-purpose usage | Inspect schemas, contracts, auto-collected fields, onward-use rights |
| Cache snapshots kept unmanaged long-term | Copies persist beyond expectations | Inventory persistence and backups, retention, access rights, end-of-life cleanup |
| Aggregate reports from overly small groups | Individuals can be inferred backward | Assess re-identification risk, aggregation thresholds, filter limits |

## 11. Case Study: Learning Platform Updating Email and Recommending Lessons

### 11.1. Initial architecture

A learning platform has:

- Account API receiving email, display name, and notification preferences.
- Profile database as the primary data store.
- Producer publishing `user.updated` containing the full profile to the broker.
- Consumer sending notifications via an email partner.
- Second consumer updating profile cache in Redis.
- Third consumer sending events to analytics for lesson recommendations.
- Failed messages pushed to DLQ; monitoring logs payloads on errors.
- Redis TTL is 7 days; no active invalidation on delete commands.

**Privacy requirements:** learners must understand what purposes data serves, be able to edit email, change notification preferences, and request data processing/deletion per applicable rights.

### 11.2. Field-level data mapping

| Field | Where from? | Where present | Questions to resolve |
| --- | --- | --- | --- |
| Email | Provided by learner | DB, broker, email consumer, DLQ, logs, email partner | Must it be sent to analytics/cache consumers? |
| Display name | Provided by learner | DB, broker, Redis, API, UI | On name change/account deletion, how is cache refreshed? |
| Account ID | System generated, linked to person | DB, message key, consumer, cache key | Can linkage scope be reduced and who can look it up? |
| Notification preference | Set by learner | DB, broker, email consumer | Are preference changes enforced before sending notifications? |
| Learning events | Observed by system | Broker, analytics store, recommendation model | Is individual-level identification needed and how long retained? |
| Recommendation scores | Inferred by system | Cache, analytics store, recommendation page | Accurate, explainable, and mechanism when source data changes? |

### 11.3. Improvement plan

**For events:** split into `profile.display_name_changed`, `notification.preference_changed`, and purpose-scoped progress events; include only fields each consumer needs. Avoid broadcasting full profiles to every subscriber.

**For notifications:** consumers must check current state or use proper update mechanisms so messages do not violate newly changed preferences when processing queued messages. Inspect and govern data sent to the provider.

**For caches:** scope keys per user, set proportional TTLs, and invalidate whenever name, permissions, or account status change. Check cache layers beyond Redis.

**For logs and DLQ:** log only error codes and needed metadata; protect payloads if retained for troubleshooting; assign owner, access rights, retention limits, and final disposition workflow.

**For analytics:** collect only progress and signals needed for recommendations; assess using aggregate metrics for content-quality measurement; evaluate consequences if the inference model errs.

**For deletion:** establish a workflow tracking database, cache, DLQ, analytics store, partners, and derived data; test after replay to prevent restoring stale information.

### 11.4. Pre-release acceptance criteria

1. Flow diagram exists for email, display name, and learning events across all relevant queues/caches.
2. Owners of each topic, consumer, DLQ, and cache namespace confirm purpose, fields, read rights, and retention.
3. No email remains in event streams sent to consumers not needing email.
4. Notification preference changes, name edits, and profile deletions properly affect caches and dependent systems.
5. Retries and replays do not re-trigger invalid processing or resurrect terminated data.
6. Logs and monitoring tools do not store personal fields beyond need; access is controlled.
7. Ability to demonstrate completion of data subject request steps within applicable scope and conditions.

## 12. Privacy Impact Assessment (PIA/DPIA) for Queues and Caches

Queues and caches frequently change configurations, consumers, and recipients. Thus, a privacy impact assessment should examine at least:

| Question | Significance |
| --- | --- |
| **Who is affected?** | Direct users, people in uploaded data, shared-device users, mentioned third parties |
| **What personal data?** | Provided, observed, inferred; direct/indirect; contextually sensitive |
| **What purpose?** | Task handoff, sync, caching, analytics, notifications, security, or new purposes |
| **Who are recipients?** | Consumers, operations teams, vendors, subprocessors, monitoring tools |
| **How long does data persist?** | Broker retention, retries, DLQ, cache TTL, snapshots/backups, and consumer-side data |
| **What causes harm?** | Exposure, unexpected tracking, out-of-purpose use, inaccurate data, post-deletion resurrection |
| **Severity and likelihood?** | Scale, sensitivity, recipient count, granularity, and recoverability |
| **Which controls?** | Data minimization, access control, encryption, recipient bindings, invalidation, deletion, testing |
| **Residual risk?** | Which stores still hold data, which technical limits remain unaddressed, who is accountable |
| **When to re-assess?** | Adding consumers, enabling payload logging, changing retention configs, adding caches, or expanding purposes |

Whether a formal PIA/DPIA, specific documentation format, and notice obligations are required depends on applicable regulations, processing types, and concrete context. Impact-assessment thinking remains valuable even before mandatory triggers apply.

## 13. Common Misconceptions

**"A queue only passes messages, so it is not a data store."**  
Many systems buffer messages, retry, use DLQs, or support retention/replay. Inspect actual configs and copies.

**"Once a consumer acks, all copies disappear."**  
Ack pertains to queue consumption mechanics; logs, DLQs, downstream data, and other stores have separate lifecycles.

**"Setting a cache TTL handles personal data deletion."**  
TTL does not replace change-driven invalidation, source and copy deletion, or appropriate rights-handling workflows.

**"Data in Redis is only temporary, no inventory needed."**  
Caches can hold names, emails, sessions, private content; replicas, snapshots, and keys must be examined.

**"We replaced email with user ID, so data is no longer identifiable."**  
If the ID can link to an account, data may still relate to an individual; assess identifiability in context.

**"We can always emit the full object and let consumers pick the fields they need."**  
The full object has already been shared with the broker and consumers; minimize data prior to emission whenever possible.

**"Broker defaults are enough."**  
Retention, replay, DLQ, backups, and permissions vary by deployment. Inspect live systems and applicable conditions.

**"Only the primary database needs handling when a user requests deletion."**  
Queues, caches, logs, inferred data, recipients, and copies may still hold data requiring governance within rights scope.

## 14. Hands-on Exercise: Discovering Data in Queues and Caches

An e-commerce system has the following architecture:

1. An API receives customer email, shipping address, and shopping cart.
2. On order placement, a producer emits `order.created` with full order details.
3. The broker retains events for shipping, email, and analytics systems to consume.
4. The email consumer occasionally fails; messages go to DLQ and logs print raw payloads.
5. The web service caches the latest order under key `last-order:<email>` in Redis with a 30-day TTL.
6. The CDN caches some API responses that the dev team has not checked for shipping addresses.
7. A customer requests an address correction, then later requests data deletion under applicable rights.

### Tasks

1. Draw producer → broker → consumer → store/cache/partner, adding all relevant error branches and copies.
2. List at least six places that may contain email or address, including metadata, keys, logs, and DLQ.
3. Point out three decisions inconsistent with data minimization or purpose-based access control.
4. Distinguish Redis TTL, broker retention, order record deletion, and deletion at partners.
5. Propose a test plan for verifying address updates and deletions, including retries/replays and potential data resurrection.
6. Write two questions to ask operations and two questions for the data vendor/recipient.

<details>
<summary>Reference guidance</summary>

- Places to check include the API and request logs, order database, payload and key/headers of `order.created`, broker, shipping/email/analytics consumers, DLQ, error logs, Redis keys/values, CDN, downstream data stores, and backups.
- Analytics events may not need full shipping addresses; design separate events or datasets per purpose. Logging raw payloads creates unneeded copies. Using email in cache keys expands exposure surface.
- TTL does not guarantee immediate deletion on address change or valid request. Broker retention and vendor data copies have distinct scopes.
- Check whether consumers process stale events after address changes; whether caches invalidate; whether DLQs have retention and deletion workflows; whether CDN caches private data; and which requests vendors handle.
- Ask operations: what are actual retentions for topics, DLQs, logs, and caches? Are there replicas, backups, replays/exports? Ask recipients: for what purpose is data used, is it shared onward? Under what workflow and timeframe is data deleted/restricted?

</details>

## 15. Review Checklist for Queues and Caches

Before deploying an asynchronous flow or cache to production:

- [ ] **Purpose** and accountable owner are known for every queue, topic, consumer, and cache namespace.
- [ ] **Payloads, headers, keys, routing metadata**, and all individually identifiable fields are inventoried.
- [ ] **Retries, DLQs, replays, logs, traces, exports**, and downstream stores are inspected.
- [ ] **Local caches, distributed caches, API/CDN/browser caches** are discovered if present in the flow.
- [ ] Data is minimized **before emitting messages** and before writing to caches whenever possible.
- [ ] **Recipients, ACLs, and payload-reading permissions** (including admin tools) are controlled.
- [ ] Encryption, service account security, environment isolation, and access controls are reviewed.
- [ ] **Retention, TTL, eviction, invalidation, compaction, and backups** are verified against actual behavior.
- [ ] **Rectification, restriction, and deletion** are designed across relevant components per applicable rights/obligations.
- [ ] **Retries, replays, error handling, and lagging consumers** are tested after data edits or deletions.
- [ ] Personalized content is verified not to be cached or returned to the wrong person.
- [ ] Measures exist to prevent/minimize **data resurrection** and handle valid retention exceptions.
- [ ] **Risks to people** are assessed, not only system speed and stability.
- [ ] Verification evidence and review triggers exist for adding consumers, SDKs, changing retention, or expanding purposes.

## 16. Glossary and Takeaways

| Term | Explanation |
| --- | --- |
| **Producer / Consumer** | Component emitting / receiving and processing messages in an asynchronous flow |
| **Broker / Topic / Queue** | Intermediary component or resource managing, routing, and potentially retaining messages depending on design |
| **Payload / Header / Message key** | Content, auxiliary info, and key of a message; all can hold personal data |
| **Retry / DLQ** | Retry mechanism / queue holding failed messages for further handling |
| **Retention** | Policy keeping data/messages by time, size, or system rules |
| **Replay / Offset** | Re-reading retained data / position marker of read progress in some streaming systems |
| **Cache TTL / Eviction** | Expiration time / removal from cache per memory policy; not system-wide deletion |
| **Cache invalidation** | Removing or marking stale cache entries when source data, permissions, or state change |
| **Compaction / Tombstone** | Key-based optimization/deletion-marker mechanism in some systems; effect and timing depend on implementation |
| **Data inventory / Data flow map** | Data catalog / diagram of sources, flows, storage locations, recipients, and termination points |
| **Data resurrection** | Deleted data getting recreated from old events, backups, or stale copies |
| **Privacy by Design** | Embedding purpose limitation, data minimization, rights protection, and lifecycle governance from initial design |

**Conclusion:** message queues and caches can process, copy, retain, and recreate personal data. Protecting privacy requires mapping **messages, metadata, cache tiers, error paths, consumer-side data, and recovery mechanisms**, then tying them to purpose, owners, access permissions, retention limits, and data subject rights workflows.

### Further reading

- [NIST Privacy Framework](https://www.nist.gov/privacy-framework) — managing privacy risk in data processing activities.
- [Apache Kafka Documentation](https://kafka.apache.org/documentation/) — reference retention, log compaction, and consumer behavior for your deployed version.
- [Redis Documentation](https://redis.io/docs/latest/) — reference TTL, eviction, persistence, replication, and access control for specific configurations.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — practices for logging while limiting sensitive data and protecting operational info.

> **Application note:** this content provides technical guidance and risk identification. Data subject rights, processing bases, retention limits and exceptions, impact assessment duties, and notice requirements must be determined under the laws, contracts, and policies actually governing the system. Broker/cache examples do not replace official documentation for the deployed technology and version.
