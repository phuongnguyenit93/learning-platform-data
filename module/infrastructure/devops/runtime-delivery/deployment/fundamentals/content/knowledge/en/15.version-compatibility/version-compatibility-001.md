# Why Old and New Versions Must Operate Together During the Transition Period

When updating a running service, the new version rarely replaces the entire old version at the exact same moment. In a rolling deployment, groups of instances are replaced sequentially; in a canary deployment, both versions receive traffic simultaneously; in Blue-Green, the old environment still needs to exist so traffic can be shifted back. Even after the server has been updated, mobile applications, workers, consumers, or external clients may continue using old protocols and data formats for days or months.

Therefore, components that need to communicate with one another must maintain compatibility during the transition period. A new version must understand data created by the old version; the old version may have to continue processing data created by the new version; APIs and messages must not change abruptly in ways that break un-updated components. This is an important design condition of **DEVOPS_DEPLOYMENT_FUNDAMENTALS**: a successful deployment must account for the entire system operating concurrently, not just the new artifact alone.

## 1. Why Do Two Versions Coexist?

A system is typically updated incrementally because service continuity must be maintained while replacing workloads. For example, an API has eight replicas. The orchestrator creates two new replicas, waits until they are ready, and only then terminates a portion of the old replicas. During that time, the load balancer may route requests to both the old and new versions.

Two versions can also coexist across different layers:

- A new API server communicates with an un-updated mobile app.
- New and old workers read messages from the same queue.
- An upgraded service calls a supporting service still running the previous version.
- Two groups of applications read from and write to the same database while the schema is being expanded.
- A new instance reads cache or session data created by an old instance.
- Blue and Green access shared data concurrently before and after cutover.

Coexistence may last only a few minutes during a small rollout, or much longer if clients update slowly or if there are multiple independent service teams. Therefore, you should not assume that every component will be upgraded simultaneously.

## 2. What Does Version Compatibility Mean?

Two versions are compatible when they can participate together in a system while still exchanging data and fulfilling the agreed contract. Compatibility can involve APIs, database schemas, messages, caches, sessions, configurations, network protocols, and business behavior.

Compatibility can be viewed in two directions:

- **Backward compatibility:** a new component still works with interfaces or data created according to the old version. For example, a new API server still accepts requests from an old client.
- **Forward compatibility:** an old component can continue processing data or interfaces created by the new version within the designed scope. For example, an old consumer ignores a new field that does not affect its functionality.

These two terms are often used from the perspective of a specific product or protocol. When writing requirements, you must specify which component is the producer, which component is the consumer, and which version must be compatible with which version. Simply writing "support compatibility" without specifying the direction easily leads to misunderstandings.

A compatibility contract should define:

- The components and versions participating in communication.
- The data structure and the meaning of each field.
- Required fields, optional fields, and default values.
- How unknown fields or values are handled.
- Rules for errors, retries, and state changes.
- The time window during which old versions remain supported.

## 3. Layers Where Compatibility Must Be Maintained

Compatibility is not just about keeping old API URLs. A system can fail when versions coexist anywhere a contract or state is shared.

| Layer | Examples of breaking changes | Risk when two versions run together |
|---|---|---|
| HTTP API | Renaming fields, deleting endpoints, changing data types | Old clients cannot send or parse data |
| Database schema | Dropping columns, changing types, or immediately adding required constraints | Old code fails on queries or data writes |
| Message/event | Renaming fields, changing event meaning, adding unsupported enums | Old consumers reject or misinterpret messages |
| Cache | Changing value or key structure without versioning | Old instances misread new data |
| Session/token | Changing session format or required claims | Users are logged out or requests are rejected |
| File/config | Renaming configuration fields or changing file formats | Old instances fail to start |
| Internal protocol | Changing handshake or mismatched TLS/API requirements | Old and new services cannot connect |

Before changing a shared contract, the team must identify all producers and consumers that may exist during the rollout period. A change is considered safe only when all components still permitted to run can understand the data state and communication during the transition period.

## 4. Extending APIs in an Additive Manner

APIs often need to support old clients longer than the lifecycle of a server version. A mobile app may not be updated immediately; an integration partner may release on its own schedule; an internal service may not be deployed in the same batch.

Changes that are generally easier to keep compatible:

- Adding a new endpoint while keeping the old endpoint during the support window.
- Adding an optional field with a sensible default.
- Adding response metadata that old clients can ignore.
- Adding new capabilities without changing the meaning of existing fields.
- Allowing clients to omit new fields and having the server handle them with default behavior.

Changes that risk breaking compatibility:

- Removing or renaming a field currently in use.
- Changing the data type, unit of measurement, or meaning of a field.
- Turning an optional field into a required one that old clients do not send.
- Changing the response structure so old clients can no longer parse it.
- Changing error codes or statuses in ways old clients misinterpret.
- Removing an endpoint before old consumers have migrated.

For example, the old response:

~~~json
{
  "order_id": "O-1042",
  "status": "accepted"
}
~~~

The new response can add an optional field:

~~~json
{
  "order_id": "O-1042",
  "status": "accepted",
  "delivery_note": "Leave at reception"
}
~~~

Old clients can continue reading `order_id` and `status` if their parser ignores unknown fields. However, not every client or serializer automatically ignores new fields; you must test with the actual libraries and configurations in use. If a client uses a strict schema, adding a field may still require a new contract version or updating the parser beforehand.

You should not reuse an old field with a new meaning. If `status` previously represented acceptance status but now represents payment status, old clients may misunderstand it even though the data type is still a string.

## 5. Database Schemas Must Remain Compatible During the Transition

A database is often shared across multiple replicas. When old and new code run simultaneously, both versions can read from and write to the same schema. Therefore, schema changes must be rolled out in order so un-updated versions do not break.

Suppose the new version needs a **delivery_note** column in the orders table. If a migration adds the column and immediately sets it to `NOT NULL` without a default, old code that still creates orders without sending this value may fail.

A safe sequence typically includes:

1. **Expand:** add new columns or structures in a way that old code still works, such as allowing `NULL` or providing an appropriate default.
2. **Compatible deploy:** release code that can read both old and new data; if needed, the new code writes both old and new formats during the transition period.
3. **Migrate/backfill:** update old data in batches, with load throttling and progress tracking.
4. **Switch usage:** gradually shift read and write paths to the new structure after compatible instances have been deployed.
5. **Contract:** drop old columns, tables, or compatibility paths only when no version or consumer depends on them anymore.

This is the **expand–migrate–contract** pattern. It breaks schema changes into small steps so that each intermediate state can still be correctly understood by running versions.

Migrations must consider table locking duration, additional storage generated, resumability, idempotency, and behavior upon interruption. For large tables, batch backfilling is usually safer than a single long-running transaction updating the entire dataset.

## 6. Message Producers and Consumers Must Agree on the Contract

In an event-driven system, producers write messages to a broker and consumers read those messages. Both components can be deployed independently, so old messages may still sit in the queue after the producer has been upgraded.

For example, a new producer emits a message:

~~~json
{
  "event_type": "OrderCreated",
  "order_id": "O-1042",
  "schema_version": 2,
  "delivery_note": "Leave at reception"
}
~~~

An old consumer may not know about `delivery_note` or `schema_version`. If its parser ignores unknown fields and processes the core fields, the new message may remain compatible. However, if the consumer rejects any unfamiliar field or requires an exact schema match, the message will fail.

Several design principles:

- Add new fields as optional first.
- Set explicit defaults when a field is absent.
- Consumers need a strategy for unknown fields and enum values.
- Do not change the meaning of existing events or fields.
- Do not remove a field until all old consumers have stopped using it.
- Keep `schema_version` or equivalent metadata when multiple formats must coexist.
- Determine queue retention and how long old messages can still be consumed.

In particular, never assume that once a new producer is deployed, the queue contains only new messages. Backlogged messages may be processed hours or days later by an updated consumer.

## 7. Deployment Order of Producers and Consumers

When changing a message schema, the deployment order can determine whether the system continues working during the transition period.

A common workflow:

1. Upgrade consumers to understand both old and new messages while producers still emit the old format.
2. Verify that new consumers can process old messages.
3. Upgrade producers to begin emitting the new field or schema.
4. Monitor processing success rates, message retries, and dead-letter queues.
5. Wait until old messages expire from their lifecycle and confirm no old consumers remain.
6. Only then remove support for the old format if it is no longer needed.

If the new producer is deployed first, it may emit messages that old consumers do not understand. If the new consumer is deployed first and still understands old messages, the transition period is generally safer.

This order depends on actual compatibility capabilities. If the new consumer cannot read old messages or the old producer cannot communicate with the new consumer, a transition stage using an adapter, dual format, or versioned topic is required.

## 8. Caches, Sessions, and Tokens Are Also Shared Contracts

Caches are often treated as temporary data, yet during a rollout they can be created by the old version and read by the new version. If the value format changes, the new instance may fail to parse or misinterpret the contents.

Ways to reduce risk:

- Use versioned cache keys when the format changes incompatibly.
- Allow parsers to read both old and new formats during the transition period.
- Do not change the meaning of a key actively used by multiple versions.
- Have an appropriate TTL or cache eviction plan.
- Avoid flushing the entire cache at once if doing so causes a spike in load on the data source.

Sessions and tokens also need consideration. If the new version changes the session structure, old instances may fail to read sessions written by new instances. For tokens, changing claims or signing keys requires a period where verifiers still validate previously issued valid tokens.

A signing key rotation process can keep the old key in a verify-only state for a period of time while the new key is used to sign new tokens. Only remove the old key after old tokens have expired or revocation policies have taken effect.

## 9. N and N-1: Defining the Compatibility Window

`N` typically represents the current version, while `N-1` is the immediately preceding version. A common policy is to require the new version to be compatible with at least `N-1` during rollout and rollback.

For example:

| Phase | Versions that may coexist | Requirements |
|---|---|---|
| Before rollout | N-1 | System is running stably |
| During rollout | N-1 and N | APIs, schemas, messages, and caches are compatible |
| After rollout | N, possibly with N-1 clients | Old clients remain supported per policy |
| Rollback window | N or N-1 | N-1 can still run with current data and schemas |
| After contract | N and supported clients | Old compatibility code can be removed once dependencies are confirmed gone |

Not every system only needs `N-1`. Mobile clients or external partners may have many older versions in the wild. The policy must be based on actual usage data, support contracts, and consumer update timelines.

For internal systems deployed synchronously, the compatibility window can be short. For public APIs, the window may span several months and requires a clear deprecation schedule.

## 10. Testing Compatibility Before Deployment

Unit tests on the new version are not enough to prove two versions can run together. Teams must test the producer/consumer pairs and data states that may occur during rollout.

Useful methods:

- **Contract testing:** verifies that consumers and providers both adhere to the API or message contract.
- **Compatibility test:** runs new consumers against old data and old consumers against new data within the supported scope.
- **Migration test:** applies migrations to a representative data snapshot and runs both old and new versions.
- **Replay test:** replays stored messages or requests that have been sanitized of sensitive data.
- **Integration test:** runs multiple service versions concurrently in a staging/test environment.
- **Canary verification:** checks actual behavior at small scale before expanding.

A test matrix may include:

| Producer | Consumer | Outcome to verify |
|---|---|---|
| Old | Old | Existing behavior remains correct |
| Old | New | New consumer can read old data |
| New | Old | Old consumer can handle new data within committed compatibility scope |
| New | New | New contract functions correctly |

Not every system has to support all four combinations. The matrix must reflect the combinations that can actually occur during rollout, rollback, and client lifecycles. Unsupported combinations must be prevented via deployment ordering or routing controls.

## 11. Deprecation and Retiring Support for Old Versions

Maintaining compatibility forever increases complexity. When an old endpoint, field, or schema is no longer needed, the team can deprecate and then remove it according to plan.

A deprecation process may include:

1. Identify components or clients still using the old interface.
2. Announce the end-of-support date and migration path.
3. Add telemetry to measure usage of the old interface.
4. Provide guides or adapters for consumers needing to update.
5. Wait through the committed support window.
6. Confirm no critical traffic or consumer still depends on it.
7. Remove the old interface in a dedicated release and monitor after the change.

Do not delete an API simply because a new server version has been deployed. External clients may be outside the team's control. For public APIs, deprecation must be communicated per contract policy and backed by data showing usage has dropped.

## 12. Changes That Easily Break Compatibility

Some changes look minor yet can cause failures during the transition period:

- Changing units from seconds to milliseconds while keeping the same field name.
- Changing an enum and assuming every consumer knows all values.
- Adding a required field that old clients do not send.
- Changing field ordering or serialization format in an order-dependent protocol.
- Changing the session format while users still hold old sessions.
- Dropping a database column immediately after deploying new code.
- Changing a cache key without supporting reads from the old key.
- Changing configuration defaults or semantics that old and new versions interpret differently.
- Emitting new messages before all consumers are capable of reading them.

When reviewing a change, ask: "What if the old version receives this data?" and "What if the new version reads old data?" These two questions often catch synchronous assumptions early that the real system does not guarantee.

## 13. Example: Changing Order Status in a Rolling Deployment

An order service currently uses the statuses **created**, **accepted**, and **cancelled**. The new version needs to add the status **awaiting_payment**.

If the new version starts writing this status while old workers are still running, old workers may encounter an unknown enum value and reject processing the order. Some old clients may also fail to display the new status.

The team can transition using these steps:

1. Update required workers and clients to handle unknown values or support the new status.
2. Deploy a version capable of reading both old and new statuses, without generating the new status yet.
3. Verify that new consumers still process existing data.
4. Enable the logic generating **awaiting_payment** by cohort or feature flag.
5. Monitor the count of orders in the new status, worker errors, and client feedback.
6. Only contract or remove old logic once supported consumers have migrated.

If old clients cannot display the new status, the server may need to keep the API response compatible by mapping the internal status to an old status during the support window, or restrict the release to updated clients. The mapping must be designed clearly so business logic is not distorted.

## 14. Rollback Requires Data to Remain Compatible with the Previous Version

Application rollback is only safe when the previous version can still run against current schemas, messages, caches, and data. If the new version has written data that the old version cannot read, reverting the image to the old version can break the system immediately upon rollback.

Before releasing, the team should determine:

- Can the previous version read the schema after migration?
- Can the previous version ignore or handle new fields/messages?
- Are caches and sessions created by the new version compatible with the previous version?
- Are there irreversible data writes or external side effects?
- If rollback is impossible, how will a forward fix or data recovery take place?

A useful principle is keeping data changes additive during the rollback window. Adding fields or tables is usually easier to keep compatible than deleting or redefining existing data. Breaking contract steps should be performed after the release has stabilized and the rollback window has ended per policy.

## 15. Compatibility-Controlled Deployment Process

A general process may include:

1. **Dependency survey:** list relevant producers, consumers, clients, schemas, messages, and caches.
2. **Define support window:** determine which versions can coexist and which combinations must be compatible.
3. **Design additive changes:** add new fields or structures so old versions continue working.
4. **Matrix testing:** test producer/consumer pairs and old/new data.
5. **Deploy consumers before producers change format:** when the message contract requires this order.
6. **Incremental rollout:** keep the old version running until the new version achieves readiness and required metrics.
7. **Observe:** monitor parse errors, schema mismatches, message retries, API errors, and invalid data.
8. **Migrate and switch usage:** update data or traffic once components are compatible.
9. **End transition window:** confirm no old consumers remain before contracting.
10. **Remove old compatibility code:** execute in a separate change with testing and a recovery plan.

The process can be automated with CI/CD, contract tests, migration checks, and policy gates. The pipeline should halt if tests indicate a supported version combination is no longer compatible.

## 16. Version Compatibility Checklist

Before deploying a change affecting a shared contract, the team can review:

- [ ] Listed server, client, worker, and consumer versions that may coexist.
- [ ] Specified backward/forward compatibility directions and required supported combinations.
- [ ] API does not remove, rename, or change the meaning of fields before old consumers have migrated.
- [ ] Database migrations follow expand–migrate–contract and are recoverable within the rollback window.
- [ ] Producers and consumers support old/new messages in the correct deployment order.
- [ ] Caches, sessions, tokens, and configurations have compatible read or transition mechanisms.
- [ ] Contract tests and compatibility tests cover real-world version combinations.
- [ ] Telemetry is in place to detect old clients, schema mismatches, parse errors, and message retries.
- [ ] Deprecation timelines and old-client support scope have been announced when needed.
- [ ] Contract phase runs only after confirming no components depend on the old interface.
- [ ] Rollback plan accounts for data written by the new version.

Two versions must operate together safely because deployments occur incrementally and clients or consumers do not necessarily update at the same time. Compatibility must be designed across APIs, databases, messages, caches, sessions, and shared contracts. When teams clearly define the support window, implement changes additively, test version pairs, and only remove old structures after dependencies are gone, both rollout and rollback stand on much safer ground.
