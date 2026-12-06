# Managing Sensitive Data and Schema Lifecycles

Kafka often retains events long-term to serve multiple consumers, replays, audits, and recovery. Because a single record can be replicated across brokers, retry topics, Dead Letter Topics (DLTs), analytics systems, and backups, sensitive data placed in Kafka can appear in more places than expected. When schemas change or an individual requests data correction/deletion, merely updating a Java class or registering a new schema version does not alter already-written records.

Sensitive data management must therefore be designed alongside data contracts and schema lifecycles. You need to know which fields are sensitive, why they must be stored, who can read them, how long they are kept, how they are encrypted/anonymized, how they are handled in logs and DLTs, and how to modify or retire fields without breaking old consumers. Schema Registry helps manage structure and compatibility; data protection policies must also be enforced across producers, brokers, consumers, storage systems, and operational workflows.

## 1. Identify Sensitive Data Before Placing It in Events

Before designing a schema, classify data by sensitivity level and intended purpose. Not every field carries the same risk or requires the same safeguards.

Example order event:

```json
{
  "eventId": "evt-9012",
  "orderId": "ORD-2048",
  "customerId": "CUS-73",
  "email": "customer@example.com",
  "phone": "+84901234567",
  "shippingAddress": "12 Example Street",
  "paymentToken": "tok_xxx",
  "amount": 1250000,
  "currency": "VND"
}
```

In this example, `email`, `phone`, `shippingAddress`, and `paymentToken` require careful review. `customerId` may be a pseudonymous identifier yet still linkable to an individual through other systems. `orderId` or `eventId` is usually less sensitive, though it can still become identifying when joined with other sources.

A simple classification:

| Data Category | Examples | Typical Measures to Consider |
|---|---|---|
| Public | Product category, public catalog names | Can be transmitted normally if free of sensitive metadata |
| Internal | Processing status, workflow codes | Service/team-level ACLs, restricted read access |
| Personal data | Email, phone number, address, customer identifiers | Minimize, restrict access, clear retention, encrypt or tokenize when appropriate |
| Auth/secrets | Access tokens, API keys, passwords, private keys | Never put in events; use secret managers and dedicated auth mechanisms |
| Financial/highly sensitive | Account details, payment data, sensitive profiles | Reduce storage scope, encrypt/tokenize, access auditing, strict retention policies |

Classification must be grounded in context and applicable organizational regulations. A field whose name does not resemble PII can still be sensitive—for example, device location, linkable customer codes, or free-form user input.

## 2. Data Minimization Principle

The most effective measure is often not publishing unnecessary data in the first place. Before adding a field to an event, ask:

- Which consumer actually needs this field?
- Can consumers fetch the data via a controlled API instead of copying it into events?
- Can a reference ID or token be sent instead of the raw value?
- Does the field need to be stored in every event or only in a limited event type?
- Does the field need to persist in retry topics, DLTs, analytics, and backups?
- Can the field be omitted from logs/traces while still preserving troubleshooting capability?

For instance, instead of broadcasting full shipping addresses to every consumer, an event can carry only `addressRef` so only authorized consumers retrieve address details from a dedicated service. This reduces copies of personal data, though it introduces a runtime dependency and requires handling reference service unavailability.

Do not use Kafka headers to pass sensitive data just because headers are small or less conspicuous. Keys, values, and headers are all stored in the record and can surface in logs, traces, DLTs, or admin tools. Apply classification across the entire record.

## 3. Document Data Classification and Meaning in Schemas

Schemas should describe field meanings clearly enough for producers, consumers, and reviewers to understand proper usage. Avro supports `doc`; JSON Schema supports `description` and annotations; Protobuf supports comments and supplementary governance conventions.

Avro example:

```json
{
  "type": "record",
  "name": "CustomerContactUpdated",
  "namespace": "com.example.customer.events",
  "fields": [
    {
      "name": "eventId",
      "type": "string",
      "doc": "Stable event ID; preserved across retries or replays."
    },
    {
      "name": "customerRef",
      "type": "string",
      "doc": "Pseudonymous reference code; not a credential."
    },
    {
      "name": "email",
      "type": ["null", "string"],
      "default": null,
      "doc": "Personal email; only authorized consumers may process."
    }
  ]
}
```

Descriptions inside schemas aid reviews and documentation generation, yet `doc` or `description` does not encrypt fields, create ACLs, or block consumers from reading data. If your Registry or platform supports tags/rules for data classification, use them to augment governance, while verifying whether rules are enforced at runtime or serve only as metadata.

Never place real personal data in schema examples, defaults, comments, or subject names. Schemas are often accessible to many developers and CI tools; schema metadata must also be treated carefully for security.

## 4. Encryption Across Layers

Encryption should match where data is protected and who can access it:

| Protection Layer | What It Protects | Limitations |
|---|---|---|
| TLS between clients and brokers/Registry | Protects data in transit over the network | Does not protect bytes stored on brokers or data after consumer decryption |
| Encryption at rest for volumes/disks/backups | Protects storage media against unauthorized physical access | Authorized brokers or processes can still read data while running |
| Field-level/payload encryption | Keeps specific fields encrypted inside Kafka and intermediaries | Requires key management, decryption permissions, rotation, and query handling |
| Tokenization | Replaces sensitive values with reference tokens | Requires protecting the vault/mapping service and handling token service availability |
| Masking/redaction | Reduces exposure in logs, UIs, or environments not needing full values | Does not replace protecting original data in topics |

TLS and encryption at rest are baseline layers, yet they do not protect payloads from every principal permitted to read a topic. If multiple consumers can read the same topic while only a subset should see emails or account numbers, you may need separate topics by sensitivity level, tokenization, or field-level encryption with dedicated decryption permissions.

## 5. Field-Level Encryption and Envelope Encryption

With field-level encryption, producers encrypt sensitive fields before serializing records. A common design is envelope encryption:

1. The application requests a Key Management Service (KMS) to generate or issue a data encryption key (DEK).
2. Use the DEK to encrypt the payload/field using a suitable authenticated encryption algorithm, such as AES-GCM.
3. The KMS protects the DEK with a key encryption key (KEK) and returns the wrapped DEK.
4. The record stores ciphertext, nonce/IV, authentication tag, and required key-identifying metadata.
5. Authorized consumers extract the wrapped DEK, ask KMS to unwrap it, and decrypt the ciphertext.

Record illustration:

```json
{
  "eventId": "evt-9012",
  "customerRef": "CUS-73",
  "emailEncrypted": {
    "algorithm": "AES-256-GCM",
    "keyRef": "kms://customer-events/key-version-4",
    "nonce": "base64...",
    "ciphertext": "base64...",
    "wrappedDek": "base64..."
  }
}
```

This is an illustrative structure, not a mandatory wire format. Never store plaintext DEKs or KEKs in Kafka, schemas, source code, or logs. `keyRef` is merely a reference identifier, not a secret; KMS permissions must be granted per workload identity.

Authenticated encryption detects tampered ciphertext. Nonces/IVs must be generated per algorithm requirements and never reused with the same key in an unsafe way. Use vetted cryptographic libraries rather than inventing custom algorithms or encryption formats.

### Trade-offs of Field-Level Encryption

- Consumers without decryption rights can still forward ciphertext, yet cannot run business logic needing plaintext.
- Searching, filtering, grouping, or joining on encrypted fields becomes difficult.
- Randomized encryption causes the same value to yield different ciphertexts; good for security, yet prevents direct equality comparison.
- Deterministic encryption can leak whether two values are equal and requires risk evaluation before use.
- Key rotation may require re-encrypting old data or maintaining multiple key versions during transition.

If lookups by email/identifier are needed, consider tokenization or keyed HMAC in a controlled design. Unkeyed hashes of low-entropy values like phone numbers or emails are vulnerable to dictionary attacks; do not treat plain SHA-256 as safe anonymization.

## 6. Tokenization and Pseudonymization

Tokenization replaces raw data with a token carrying no direct meaning. For example, events carry `customerRef=CUS-73` instead of email and address. A token service holds the mapping between tokens and real data with separate access controls on the mapping.

Pseudonymization replaces direct identifiers with another code, yet individuals can still be re-identified with a mapping table or auxiliary data. Thus, pseudonymous data may still constitute personal data depending on context and should not be treated as public data.

Token design considerations:

- Tokens must not be easily derivable from original values.
- Mappings/vaults need dedicated ACLs, audits, backups, and rotation procedures.
- Avoid reusing tokens across scopes unnecessarily if doing so enables cross-system activity correlation.
- Consumers should resolve tokens only with valid purpose and authorization.
- Have a plan when the token service is temporarily unreachable.

## 7. Protecting Data in Keys, Headers, Logs, and Tracing

Sensitive data often leaks outside the main payload:

- Kafka keys may contain emails, account numbers, or direct identifiers.
- Headers may carry authorization tokens, session IDs, or personal data.
- Producer/consumer logs may dump entire records during debugging.
- Exception and DLT headers may contain payloads or error details from external systems.
- Distributed traces may attach event values or request bodies to span attributes.
- Dashboards and admin tools may display keys/values to anyone permitted to view topics.

Practical rules:

1. Use stable technical keys such as pseudonymous entity IDs; avoid credentials or direct personal data unless required.
2. Put only necessary metadata in headers; never put auth tokens or secrets.
3. Log event ID, topic, partition, offset, and processing outcome instead of entire payloads.
4. Redact sensitive fields in logs, exceptions, traces, and metric labels.
5. Never put emails, phone numbers, or customer IDs directly into metric labels, as this exposes data and causes high cardinality.
6. Verify serializer/deserializer error handlers do not log full payloads upon errors.
7. Apply the same rules to retry topics, DLTs, archives, and replay tools.

Safer logging example:

```java
log.info("Processed eventId={} topic={} partition={} offset={} result={}",
        eventId, record.topic(), record.partition(), record.offset(), "SUCCESS");
```

When payload inspection is needed, use an audited, time-limited access workflow rather than enabling broad full-data logging in production.

## 8. Access Control for Kafka and Schema Registry

Schema Registry does not replace Kafka ACLs. Grant permissions separately for each component:

| Principal | Permissions Scoped to Need |
|---|---|
| Producer service | Write to specific topics; read/register schemas under permitted subjects |
| Consumer service | Read specific topics and use specific consumer groups |
| Schema deployment pipeline | Register versions and check compatibility; does not need read access to all topics |
| Operator | Controlled administrative permissions, audited with break-glass when needed |
| DLT/replay service | Read/write access only to required retry/DLT topics |

Protection principles:

- Use TLS for Kafka and Registry connections.
- Use SASL/OAuth or platform-supported authentication; never embed passwords in repositories.
- Grant least-privilege ACLs per topic, group, and cluster resource.
- Separate schema registration rights from produce rights if workflows require schema review.
- Audit reads on sensitive topics, ACL changes, schema registrations, and replays.
- Rotate credentials and revoke access for decommissioned workloads.

Topic-level ACLs are not field-level ACLs. If a consumer can read a topic, it can typically read all records in that topic. To restrict access per field, split data streams, apply field-level encryption, or use a controlled intermediary service.

## 9. Retention and Data Lifecycles in Kafka

Kafka stores records in segments. With `cleanup.policy=delete`, old segments can be deleted based on retention time or retention size. With `cleanup.policy=compact`, the log cleaner retains the latest record per key within each partition; compaction is a background process and does not immediately erase every prior version.

Example configuring a topic with 7-day retention:

```bash
kafka-configs.sh --bootstrap-server localhost:9092 \
  --entity-type topics \
  --entity-name customer-events \
  --alter --add-config cleanup.policy=delete,retention.ms=604800000
```

Verify effective configuration:

```bash
kafka-configs.sh --bootstrap-server localhost:9092 \
  --entity-type topics \
  --entity-name customer-events \
  --describe
```

Seven days is merely an example. Choose retention based on business purpose, audit requirements, replay capability, capacity, and retention policies. Data may be copied to other topics, DLTs, data lakes, backups, or downstream systems; setting retention on the source topic does not automatically delete those copies.

### Compaction Is Not an Immediate Delete Command

In compacted topics, a tombstone (a record with a key and null value) marks the key as deleted from current state. Tombstones are retained per `delete.retention.ms` before the cleaner can purge them. This works well for state topics/changelogs, yet does not immediately purge all historical records containing personal data.

If an event log uses `cleanup.policy=delete`, emitting a tombstone to another topic does not delete old records in the event log topic. If a topic uses `compact,delete`, retention can still delete segments by time/size; a key's final record can also expire. Understand the exact topic type before designing deletion workflows.

## 10. Handling Requests to Correct or Delete Personal Data

Kafka is a distributed, replicated log and may have many copies beyond the primary topic. Any data deletion request must identify every place data is stored or copied:

- Source topics and partition replicas.
- Retry topics, tiered retries, DLTs, and audit topics.
- Consumer databases, search indexes, caches, and data warehouses.
- Object storage, archives, snapshots, and backups.
- Logs, traces, metric labels, and operational support tools.
- Copies created by connectors or other pipelines.

Never promise that deleting a record via a Kafka API makes data vanish instantly and irrecoverably. `DeleteRecords` can advance the log start offset; retention/compaction cleans up data in the background. Replicas, backups, filesystem snapshots, or tiered storage have separate lifecycles.

### Recommended Handling Workflow

1. Verify the request and identify the target data per organizational policy.
2. Trace lineage to locate relevant topics, partitions, consumer stores, DLTs, archives, and backups.
3. Prevent new copies from being generated by updating producers/consumers or source policies.
4. Pick the appropriate handling method: retention/segment deletion, compacted state update, topic rebuild, downstream deletion, or crypto-shredding.
5. Execute under an approved, audited workflow, ensuring out-of-scope data is not lost.
6. Process backups and copies per published schedules/technical capabilities.
7. Verify outcomes across each system and retain audit evidence per policy.

Specific legal procedures depend on data types, jurisdictions, contracts, and organizational retention policies. This technical lesson does not replace consulting authorized legal/compliance teams on legal obligations.

## 11. Crypto-Shredding: Destroying Keys to Make Ciphertext Unreadable

For data encrypted at the field level with a DEK dedicated to an individual or specific data scope, one strategy to consider is **crypto-shredding**: destroying the key needed to decrypt the ciphertext. If all copies of the key and materials needed to recover it are securely destroyed, remaining ciphertext may become practically undecryptable.

Crypto-shredding is trustworthy only when:

- Keys are stored separately from Kafka and encrypted data.
- Each deletion scope has its own sufficiently granular key (e.g., per subject/entity or well-defined data group).
- No copies of the key remain in backups, caches, exports, logs, or other systems.
- KMS provides explicit key destruction/disabling workflows and auditing.
- No plaintext copies exist in DLTs, databases, analytics, or logs.
- Destroying a key does not destroy data belonging to other users sharing that key.

If a single DEK is shared across millions of records, destroying it affects all of those records. If keys are backed up in recoverable ways, deleting a key in one location does not guarantee ciphertext cannot be decrypted. Crypto-shredding does not automatically remove metadata, ciphertext, plaintext copies, or identifying information residing in other systems.

## 12. Schema Lifecycle: From Design to Retirement

Schemas outlive a single application deployment because old records may still be re-read during retention or from archives. A lifecycle workflow should cover these stages:

```mermaid
flowchart TD
    A[Design data contract] --> B[Classify fields and purpose]
    B --> C[Review schema and compatibility]
    C --> D[Register version]
    D --> E[Deploy compatible consumers]
    E --> F[Deploy producers emitting new schema]
    F --> G[Monitor usage and errors]
    G --> H[Deprecate old field/version]
    H --> I[Replay/retention horizon passes]
    I --> J[Retire support or delete per policy]
```

### Stage 1: Design

- Identify event and subject owners.
- Document each field's meaning, type, unit, timezone, nullability, and sensitivity.
- Add only fields needed by identified consumers.
- Choose keys and partitioning per business ordering.
- Decide whether sensitive fields are omitted, tokenized, or encrypted.

### Stage 2: Review and Compatibility

- Store schemas in source control.
- Check syntax and compatibility against the subject's policy.
- Run contract tests with payloads from supported versions.
- Verify old consumers can read new records and new consumers can read old records per rollout plan.
- Review sensitivity changes: adding PII fields or altering usage purposes requires a data protection review.

### Stage 3: Registration and Deployment

- Register new schemas via CI/CD or a reviewed workflow.
- Deploy consumers capable of reading the new schema before producers emit new data when needed.
- Deploy producers via controlled rollouts.
- Monitor serialization/deserialization errors, schema IDs, consumer lag, and downstream behavior.

### Stage 4: Deprecation and Retirement

- Mark old fields deprecated in docs/contracts and notify consumer owners.
- Stop producers from writing old fields once consumers have migrated.
- Retain the ability to read old records across the needed retention/replay horizon.
- Remove fields/schemas or retire support only when no consumers, replays, archives, or audit requirements depend on them.
- Plan separate handling for historical data containing sensitive fields if actual data removal is the goal, since registering a new schema does not edit old records.

## 13. Changing Sensitive Fields Requires a Dedicated Strategy

Adding, changing, or removing sensitive fields is not merely a structural change:

| Change | Risk | Deployment Approach to Consider |
|---|---|---|
| Adding a new PII field | Expands data scope and access exposure | Evaluate purpose, consumers, retention, encryption, and compatibility before registering |
| Switching plaintext to ciphertext | Old consumers may fail to read or still expect plaintext | Add a new encrypted field, deploy consumers supporting both, switch producers, then retire plaintext field |
| Replacing direct identifiers with tokens | Consumers may rely on old format or need token resolution | Expand-contract; test token service and resolution permissions |
| Removing a field from a new schema | Old records still retain the field in Kafka/backups | Keep readers compatible; process historical data separately if true deletion is required |
| Changing field meaning while keeping type | Compatibility checks may still pass | Create a new field/event version and clearly document semantic contract |
| Changing keys containing personal data | Affects partitioning, compaction, and ordering | Plan topic/partition migration; avoid changing keys in place without evaluation |

Never switch an `email` field directly from plaintext to ciphertext while keeping the same name and `string` type if consumers do not know the format changed. Even if schema compatibility passes, old applications will receive ciphertext and mishandle it. Use distinct names/types/versions or a migration contract with explicit format identification rules.

## 14. Compatibility Does Not Mean Data Was Scrubbed

Schema Registry checks compatibility across schemas per policy. It does not:

- Edit old records in Kafka.
- Delete written fields from partition logs.
- Re-encrypt historical payloads.
- Delete data from retry topics, DLTs, backups, or downstream databases.
- Guarantee consumers do not log plaintext.
- Verify business meaning or data collection purpose.

For example, V2 drops the `phone` field and is compatible with some old consumers. Records written under V1 still contain phone numbers in Kafka's bytes. Consumers using schema V2 may not expose that field on the object, yet that does not mean the data was erased from the log.

Separate two responsibilities:

- **Schema evolution:** updating contracts so new applications work safely with old/new data.
- **Data lifecycle operations:** handling stored data under retention, deletion, migration, re-encryption, or archive policies.

The two tasks are related yet require separate plans and verification.

## 15. Retention Must Be Consistent Across Topics, DLTs, and Downstream Systems

An event can live longer than its source topic if consumers write it into databases or DLTs. When designing retention, establish a minimum lineage table:

| Storage Location | Questions to Define |
|---|---|
| Source topic | Retention time/size, delete or compact, who is allowed to replay? |
| Retry topic | Are max wait times and retention sufficient for retry backlogs? |
| DLT | Who handles it, retention period, replay workflow, and sensitive data deletion? |
| Consumer database | Are there processed markers, projections, caches, or PII copies? |
| Data lake/warehouse | Partitioning by date/subject, retention, and deletion workflow? |
| Backups/snapshots | Backup frequency, retention duration, encryption, and expiration process? |
| Logs/traces | Redaction, retention, read permissions, and exports? |

Do not set infinite retention on DLTs merely for investigation convenience. Conversely, do not set retention too short if error-handling and replay workflows are missing. Retention must align with operational SLAs and organizational data retention obligations.

## 16. Example Connection Security Configuration

Kafka clients should use TLS and an authentication mechanism supported by the cluster. Conceptual configuration example:

```properties
security.protocol=SASL_SSL
sasl.mechanism=SCRAM-SHA-512
sasl.jaas.config=org.apache.kafka.common.security.scram.ScramLoginModule required username="${KAFKA_USERNAME}" password="${KAFKA_PASSWORD}";
```

This is a SASL/SCRAM example; actual mechanisms may be OAuth, mTLS, or another platform-mandated method. Never commit real credentials into config files, images, or repositories; fetch secrets from a secret manager and rotate them periodically.

Schema Registry requires separate TLS/authentication/authorization per deployment. Using `SASL_SSL` on Kafka connections does not automatically protect HTTP connections to the Registry if the Registry endpoint lacks TLS configuration.

## 17. Common Mistakes

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Emails appear in consumer logs | Logging full `ConsumerRecord` or exceptions containing payloads | Log event ID/offset, redact fields, and inspect appenders/trace exporters |
| DLT holds raw sensitive payloads | Recoverer copies original values/headers | Review DLT ACLs/retention; encrypt or redact as needed while keeping investigation metadata |
| Consumers fail after field encryption | Old consumers still expect plaintext | Use expand-contract and deploy readers supporting the new format before producers |
| Schema compatibility passes yet business logic fails | Field meaning/unit changed without type change | Review semantic contract and version events/fields |
| Field removed from schema yet PII remains | New schema does not edit stored records | Perform data lifecycle operations across topics, downstream stores, archives, and backups |
| Tombstones fail to delete historical events | Tombstones only mark key deletion in compacted topics | Use retention/rewrite/deletion workflows matching the topic type |
| Key destroyed yet data remains decryptable | Remaining key backups, plaintext copies, or DEK caches | Inventory key material and all copies; audit crypto-shredding workflow |
| Consumers without decryption rights still see ciphertext | Topic ACL allows reading bytes | Expected behavior; restrict KMS permissions further and split topics if needed |
| Registry metadata contains sensitive info | Real data placed in schema examples/docs/defaults | Replace with synthetic data, review schema metadata, and restrict Registry access |
| Replays resurrect previously deleted data | Archives/DLTs/backups unprocessed or producers still emit duplicates | Track lineage, stop old sources from re-emitting, and apply deletion policies consistently |

## 18. Production Checklist

**Before releasing a schema:**

- Classify every field and document its intended purpose.
- Remove unnecessary fields; consider reference IDs/tokens instead of plaintext.
- Determine whether keys, values, and headers contain sensitive data.
- Select appropriate encryption/tokenization and key management.
- Review compatibility and rollouts with old consumers.
- Never place real data or secrets in schema metadata/defaults/examples.

**When operating Kafka:**

- Enable TLS and authentication; grant least-privilege ACLs.
- Separate topic read permissions from KMS decryption permissions.
- Redact logs, traces, exceptions, DLTs, and metric labels.
- Align retention across topics, retries, DLTs, databases, and archives.
- Monitor schema versions, consumer usage, replays, and copied data.
- Maintain key rotation, credential rotation, and access revocation workflows.

**When deprecating or deleting data:**

- Identify full lineage and all copies.
- Stop producers from emitting disallowed fields/data.
- Deploy consumers that no longer depend on old fields.
- Handle historical records, downstream stores, DLTs, archives, and backups per policy.
- If using crypto-shredding, verify no recoverable key material remains.
- Verify results and retain audit evidence.

## 19. Takeaways

Sensitive data management begins with classification and minimization: include in events only the fields consumers truly require. Schemas should document meanings and sensitivity levels, yet metadata does not create encryption or access control by itself. TLS protects data in transit; encryption at rest protects storage media; field-level encryption and tokenization limit plaintext access. Protect keys, headers, logs, traces, retry topics, DLTs, and backups alike.

Schema lifecycles span design, compatibility review, version registration, consumer/producer rollout, monitoring, deprecation, and retirement. Registering a new schema or removing a field from a schema does not erase old data in Kafka. Retention, compaction, deletion, downstream cleanup, and backups require dedicated workflows. When data must be deleted, trace the entire lineage; crypto-shredding is effective only when key material and all plaintext copies are thoroughly controlled. Designing data contracts and data lifecycles together allows Kafka systems to evolve while protecting data throughout retention and replay windows.
