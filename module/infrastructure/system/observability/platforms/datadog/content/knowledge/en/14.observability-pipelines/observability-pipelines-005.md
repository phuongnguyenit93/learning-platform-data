# Routing to Datadog, Archives, and Other Destinations

A system may need logs for fast investigation in Datadog, retain a dataset in object storage, and send a specific event type to another specialized system. If branches are created without clear contracts, the same record may be delivered multiple times, sensitive data may travel down an unprocessed branch, or one slow destination may degrade freshness across the entire flow.

Routing determines **which records go where**. Fan-out allows a single record to go to multiple destinations according to policy. In Datadog Observability Pipelines, that policy must be mapped onto the sources, processors, and destinations supported by the Worker version.

This lesson uses logs for illustration. Do not assume the same configuration or connectors apply to metrics, traces, and all telemetry types.

## 1. Learning objectives

After this lesson, you will be able to:

- Distinguish exclusive routing from fan-out.
- Build a source–destination matrix with separate data contracts.
- Place mandatory processing before every relevant branch.
- Distinguish object storage written by the Worker from Datadog native Archives.
- Evaluate ACKs, retries, buffers, and the impact of a failing destination.
- Estimate delivery counts by policy without confusing them with billing.
- Verify routing with fixtures and fresh data at each destination.

You should understand that the Worker is an operational data hop and that connector availability depends on product and version. This lesson does not require provisioning cloud destinations or sending data to a real third party.

## 2. Exclusive routing vs. fan-out

### Exclusive routing

A record is directed to one branch according to defined mechanics and precedence. For example, a lab source goes to a lab destination, while a production source goes to a different destination.

### Fan-out

A record may require multiple deliveries: both to Datadog for fast search and to an approved storage bucket.

```mermaid
flowchart LR
    A[Record after mandatory processing] --> R[Routing policy]
    R --> D[Datadog]
    R --> O[Object storage]
    R --> X[Other supported destination]
```

Do not infer Worker behavior from the first-match rules of a Datadog Logs index list. Routing components, multiple paths entering the same destination, and overlapping conditions must be verified against the schema and version.

Desired policy is one part; whether the implementation enforces it accurately must be tested.

## 3. Every destination needs a contract

| Destination group | Questions to define |
| --- | --- |
| Datadog | Site, organization, authentication method, intake schema, and downstream policies |
| Object storage | Account or project, bucket/container, prefix, format, encryption, and lifecycle |
| Other systems | Supported connector, protocol, endpoint, authentication, schema, and data permissions |

Do not use the Datadog UI URL as a log intake endpoint. Do not treat every destination as an interchangeable HTTP URL.

### Minimum data contract

Document for each destination:

```text
Which records are allowed to arrive.
Required fields and fields to remove.
Timestamps and units.
ID formatting.
How messages or structured data are represented.
Retention period and read permissions.
Evidence of successful delivery.
Behavior when the destination rejects or slows down.
```

The same event may need different representations in each system. Preserve shared semantics and verify per-destination transformations rather than just comparing identical raw payloads.

## 4. Place mandatory processing before branch points

Suppose a token must never reach any destination in the flow. If you mask only on the Datadog branch, a storage branch split off earlier could still receive the raw record.

A logical model:

```text
Receive data
→ parse per source
→ validate and apply mandatory data processing
→ normalize shared fields
→ determine destination set
→ transform per each destination's contract
→ send.
```

Actual placement still depends on supported processors and topology. The goal is for every relevant path to pass through the right policy.

### Copies to inspect

- Parsed attributes.
- Retained raw message or payload strings.
- Source fields preserved after remapping.
- Buffers or error paths per deployment model.
- Output at every in-scope destination.

For error handling, fallback behavior must stay consistent with policy. Do not automatically send raw data to another destination just to maintain availability when policy forbids it.

## 5. Illustrative routing matrix

Suppose the problem confirmed these needs:

| Record type | Datadog | Object storage | Specialized destination |
| --- | --- | --- | --- |
| Production activity needing investigation | Yes | Yes | No |
| Low-value health-check info for fast search | No per example policy | Yes | No |
| Production error/critical | Yes | Yes | No, unless in specialized group |
| Events classified for specialized system | Yes | Yes | Yes |
| Lab info | Lab destination per chosen scope | Per lab policy | Not by default |
| Missing fields or failing mandatory contract | Designed error-handling path | Per verified permissions and policy | Do not broadcast widely |

This is a hypothetical policy, not a recommendation to keep every log type or a list of built-in destinations.

### Error-handling paths also require design

If you need a place to keep failed records for inspection, verify product capabilities along with permissions and retention there. If choosing to block or drop, there must be a way to observe the impact.

Do not assume a dead-letter destination or a raw bucket permitted to hold all failed data automatically exists.

## 6. Overlapping conditions can cause duplicate deliveries

A record can be both an error and a specialized event. If two independent routes both send to the same Datadog destination, the implementation may produce two deliveries depending on topology.

Desired policy might be:

```text
Destination set for record = Datadog + storage + specialized destination.
In the normal path, each destination receives one copy by design.
```

To achieve that, use supported routing and branch-joining mechanisms to avoid accidentally writing into the same sink via multiple paths.

Do not rely on hoping the backend deduplicates everything. Retries and delivery semantics also have their own properties, so deduplication at the routing layer does not automatically guarantee system-wide exactly-once delivery.

### Test records at policy intersections

Fixtures with only one category per record may miss overlaps. Include records that satisfy multiple conditions simultaneously to verify delivery counts per destination.

## 7. Counting deliveries by policy

Suppose a batch of 1,000 records is partitioned into non-overlapping groups for manual calculation:

- 800 normal production activity records.
- 150 health-check info records.
- 40 production error records outside the specialized group.
- 10 specialized events.

Under the example policy:

| Destination | Selected records | Expected deliveries before retries |
| --- | --- | --- |
| Datadog | 800 + 40 + 10 | 850 |
| Object storage | All four groups | 1,000 |
| Specialized destination | 10 | 10 |

Total deliveries equal 1,860, even though the source only emitted 1,000 records.

### Do not use delivery counts to directly infer cost

Records vary in size. Formatting, compression, batching, added fields, and removed fields all affect bytes. Each product also meters usage differently.

The numbers above verify fan-out logic. They do not equal network request counts, object counts, or a bill.

If source groups overlap, do not sum them as if they were independent. First determine the actual record set and destination set.

## 8. Datadog destination requires the right site and schema

The Worker must configure the Datadog destination via a supported mechanism: intake target, site, organization, and appropriate authentication credentials.

Verify:

- Which organization does the credential belong to?
- Is the selected site accurate?
- Are custom endpoints or proxies affecting the delivery path?
- Are timestamp, service, source, and tags populated with the right semantics?
- How will Datadog-side pipelines and indexes process the records?

An accepted request does not prove the record was indexed or that current queries will surface it. Continue verifying final data with the right permissions, time range, and retention policies.

A Datadog API key is used only as needed for that destination. Do not send it to object storage or another destination as a shared credential.

## 9. Object storage from Worker vs. Datadog native Archives

Two models must be distinguished:

```text
Model A:
Worker → Datadog ingestion → processing → native Archive per configuration.

Model B:
Worker → object storage destination directly.
```

The two stored copies may reflect different processing stages, use different formats or layouts, and have different permission paths.

### Writing objects does not guarantee historical views

An object containing JSON logs does not automatically become a Datadog native Archive usable for all rehydration features.

If the goal is to read data back via a specific Datadog mechanism, verify the destination, format, layout, metadata, and permissions supported by that mechanism. Test a small read-back.

Do not name a prefix `datadog-archive` and assume compatibility is established.

### Data may differ after Datadog-side pipelines

The direct storage branch can hold Worker output, whereas native Archives may reflect additional downstream processing depending on the actual flow.

Document each copy's contract. If identical fields are needed, verify with sample records rather than assuming they match just because they came from the same source.

## 10. Other destinations require checking the real connector

A specialized system may require different protocols, schemas, encryption, or authentication. Choose only destinations supported by your Worker version and environment.

Items to verify:

- The endpoint accepts the right data type.
- Authentication mechanism and credential permissions.
- Server verification and TLS as required.
- Batching behavior, size limits, and error responses.
- Mapping of severity, timestamp, and key attributes.
- Ability to read back and confirm records.

Do not force a single common schema and ignore that one destination rejects certain fields or interprets timestamps differently.

A connector error should not be solved by widening permissions to unrelated data scopes.

## 11. What does ACK mean on a multi-destination flow?

When a source has an acknowledgement mechanism, you need to know which milestone ACK corresponds to:

```text
Worker received into memory?
Written to configured buffer?
Delivered to at least one destination?
Or met another condition of the source and topology?
```

Do not assume ACK means every destination durably stored the record. Check source, destination, and actual configuration capabilities.

If a source uses UDP, it does not have the same ACK model to convey backpressure upstream. Packets that never reached the Worker cannot be reconstructed by the Worker.

### Delivery can cause duplicates or gaps

Retries help recover from transient failures, but can hit cases where the sender does not know whether the destination already wrote the data. Idempotency or deduplication depends on protocols and destinations.

Set expectations based on the data. Analytics logs have different requirements from a complete transactional ledger.

## 12. How does a slow destination affect other branches?

Inspect queues, buffers, and topology wiring:

| Scenario | Questions to test |
| --- | --- |
| Datadog temporarily unreachable | Do storage and other destinations continue as designed? |
| Storage writes slowly | Which queue grows, and does it affect sources? |
| Specialized destination rejects a record type | Is that record retried, dropped, or routed to an error path? |
| Buffer reaches limit | Is the configured behavior drop, block, or something else? |
| Worker restarts | Which queued data survives, and what happens to ordering and duplicates? |

Even with separate buffers, branches can still share CPU, memory, disk, or network. Do not treat drawing separate queues as proof of complete resource isolation.

### Increasing buffers does not fix sustained overload

If data arrives faster than processing capacity over long periods, queues will face pressure up to their limits. Reduce unnecessary work or fix bottlenecks rather than just raising all buffer sizes.

When a branch is optional by design, its error policy may differ from mandatory branches. However, never choose to route data to an unapproved fallback just to preserve throughput.

## 13. Preserving data across per-destination transformations

Fields to verify:

- Timestamp and timezone.
- Service, environment, and version per source.
- HTTP codes separate from severity.
- Numeric durations with units.
- Request or trace IDs preserving exact representation.
- Message, error stack, and investigative data.
- Fields that must be removed within the right scope.

A destination using different key names does not justify altering semantics. A long ID should not be cast to a number and lose digits just to satisfy an undesigned mapping.

If a field is dropped because a destination does not support it, document the impact on investigation capability. Do not call outputs equivalent just because they share the same message.

## 14. Testing routing with fixtures before real traffic

The sample set should include:

| Sample | What to verify |
| --- | --- |
| Normal production | Baseline destination set |
| Health-check info | Branch excluded from fast search yet kept per policy |
| Production error | Incident data retained |
| Specialized event that is also an error | Overlap and duplicate delivery |
| Lab | Does not accidentally go to out-of-scope production destinations |
| Missing env or service | Unclassified path |
| Invalid payload | Parsing error behavior |
| Fake token in multiple fields | Mandatory processing before all branches |

For each record, record the expected destination set and expected fields at each destination. Do not just write "pipeline ran successfully".

Use only synthetic or approved values. Event markers belong in log attributes; do not turn every fixture into a new custom metric tag.

## 15. Verifying end-to-end by destination

A sequence:

1. Confirm records were generated and received by the Worker within the test scope.
2. Confirm processing steps and routing decisions via available observability.
3. Review errors, retries, queues, and results per destination.
4. Search for records in Datadog with the right site, organization, time, and fields.
5. Read representative objects or records at the storage destination via an approved mechanism.
6. Verify other destinations have the right schema and record set.
7. Test a slow or failing destination scenario in the lab environment.
8. Record verified hops and remaining limitations.

Object storage typically batches writes; do not expect each event to create an object immediately. Request counts or object counts do not equal record counts.

One healthy destination does not speak for the remaining destinations. Track each branch separately to know true coverage.

## 16. Migrating from old send paths must avoid duplicate ingestion

If an Agent still sends directly to Datadog while the same record also passes through the Worker to Datadog, two copies may be produced depending on deployment.

During cutover:

- Identify which sources are migrated and the cutover timestamp.
- Test a small, identifiable scope first.
- Document if a parallel send period is intentional for verification.
- Reconcile by data and send path rather than treating two copies as two business events.
- Decommission redundant paths on schedule once verified.

Fallback paths must also meet mandatory data policies. A fallback that skips masking is unsuitable if masking must happen before every external send.

## 17. Permissions and lifecycle of each copy

Each destination has its own permissions and retention. Deleting or expiring data in Datadog does not automatically delete object storage; revoking credentials on one branch does not revoke read permissions on copies that already exist.

Document:

```text
Who manages destination credentials?
Who reads data at the destination?
How long is data retained?
Who changes lifecycle or policies?
When an incident ends, which copies still need to be kept?
```

Do not share a single key across all destinations. When rotating secrets, verify active configuration, retry flows, and new data per the deployment mechanism.

Broad cloud permissions can create read paths outside Datadog. Evaluate both layers when designing access scope.

## 18. Cost and observability of routing paths

Track quantities with clear units:

- Input records or bytes.
- Records selected into each branch.
- Output bytes, requests, or objects per destination.
- Retries, errors, drops, and queues per branch.
- Worker resources and buffer disk.
- Usage at destinations.

A lower rate of records reaching Datadog could be an accurate filtering policy or a branch failure. Compare against the routing matrix and source volume rather than celebrating a lower number.

Specific pricing and billing depend on products and providers. Evaluate the total system, including additional destinations and operational work, rather than just one indexing portion.

## 19. Routing contract template

```text
Sources / telemetry types:
Worker and connector versions:
Classification fields and authoritative sources:
Mandatory processing before branches:

Destination:
- Record scope
- Endpoint / target resource
- Identity and permissions
- Schema, time, units, and IDs
- Delivery evidence
- Buffer / retry / errors
- Retention and read access

Overlapping conditions:
How unintended duplicate deliveries are avoided:
Path for invalid records:
Remaining direct send paths:

Fixtures and expected destination sets:
Per-branch test results:
Failure test results:
Usage and owners:
Remaining limitations:
```

This template describes logic, not Worker YAML or API schemas. Never put credentials into the document.

## 20. Thinking exercise

A security error record matches two routes, both sending to Datadog. A storage branch splits off before the token-masking step. The team calls every object in storage a native Archive even though they have never tested reading it via the recovery mechanism. When storage slows down, they increase every buffer without knowing which queue is filling.

Answer the following:

1. Which policies are at risk of being misimplemented?
2. How should the destination-set matrix describe overlapping records?
3. Where must the mandatory masking step sit in the topology?
4. Which conditions must be proven before promising rehydration capability?
5. How must ACKs and retries be interpreted across sources and destinations?
6. What evidence identifies which branch is causing pressure?
7. Why does one successful destination not validate the whole pipeline?
8. How should permissions, retention, and costs be documented for each copy?

A complete answer separates policy from implementation, avoids unintended duplicate deliveries, and checks each destination in practice.

## 21. Self-check

1. How does exclusive routing differ from fan-out?
2. Why should index routing rules not be applied directly to every Worker topology?
3. Where must mandatory processing be placed to cover multiple branches?
4. Across which contracts does direct object storage differ from native Archives?
5. Which quantities cannot be inferred one-to-one from source record counts?
6. Through which resources can a failing destination affect remaining branches?
7. Why does ACK not automatically mean every copy is durably stored?
8. How should duplicates be checked when migrating from a direct send path to the Worker?
9. What evidence confirms routing meets the right destination sets, data, and failure behavior?

Answer using a record, its expected destination set, and evidence at each branch. Routing is valuable when data reaches the right place, keeps the right meaning, and creates no paths outside the designed policy.