# Archiving to cloud object storage

An index serving frequent search may not need to retain every log type for a long period. However, operations teams may still need older data to investigate an event discovered late. Archiving to object storage is one way to separate longer-term retention needs from the dataset always indexed for immediate search.

An archive must be designed as a complete data path: which logs are selected, which identity writes, where objects live, how they are encrypted and how long they are kept, who can read them back, and whether the restoration process meets needs.

This lesson presents that model in Datadog Logs. Cloud options, permissions, storage classes, and read-back mechanisms must be confirmed per site, organization, integration, and current version. Do not treat an existing bucket as proof that archiving works.

## 1. Learning objectives

After this lesson, you can:

- Distinguish archives from indexes and source raw backups.
- Clearly select log scopes and object storage destinations.
- Separate archive write permissions from read and search-restoration capabilities.
- Check encryption, lifecycle, permissions, and object layout.
- Confirm a lab record is actually present in the archive.
- Evaluate retrieval times and cost groups.
- Monitor the archive path and document recovery limits.

You should understand that logs pass through ingestion and pipelines before corresponding storage or usage policies. This lesson does not require creating cloud resources or changing permissions on a real account.

## 2. Where do archives sit in the log lifecycle?

You can visualize it as:

```mermaid
flowchart LR
    A[Sources and collectors] --> B[Datadog ingestion]
    B --> C[Log processing pipelines]
    C --> D[Index per policy]
    C --> E[Archive selection per configuration]
    E --> F[Cloud object storage]
    F --> G[Read back / restore per supported mechanism]
    G --> H[Dataset searchable within created scope]
```

This diagram shows responsibilities, not a guarantee that every branch is enabled. Archives must be configured and verified separately.

### Not indexed does not mean not archived

A record excluded from an index can still be archived if that scope and data path are appropriately configured.

Conversely, if a record is dropped at the source before sending, the Datadog archive has no data to write. Enabling an archive today also does not retroactively pull logs that never entered the archive path previously.

### Archives are not raw pre-processing copies by default

Archived data can reflect transformations from the corresponding processing stream. If a pipeline normalized, modified, or dropped a field, do not assume the archive retains the raw pre-change version.

Inspect sample object contents and the data contract. This matters for timestamps, service, trace context, and scrubbed information.

## 3. Choose the scope to archive

Write down requirements before configuring:

```text
Which services or sources need to be kept?
Which environments fall within scope?
Which event types and context are needed?
How long after an event might retrieval be needed?
Who has permission to use and who manages the archive path?
What retrieval wait time is acceptable?
```

Do not select only errors if late investigations also require related activity records. Also do not assume keeping all data longer is always better.

The dataset must meet requirements confirmed by the organization regarding purpose, retention duration, and access permissions. This lesson does not prescribe a universal duration for all log types.

### Filters rely on data at the selection point

If using `env`, `service`, or `source`, verify actual post-processing values per the archive mechanism. Fields modified in a pipeline can cause a filter to stop matching the intended source.

With multiple archives, check ordering and routing conditions. Do not assume a record is copied to every matching destination. When using ordered routing, design specific scopes before broad scopes per policy.

## 4. Choose the object storage destination

Common object storage platforms in supported archive mechanisms can include Amazon S3, Azure Blob Storage, and Google Cloud Storage. Confirm specific capabilities for your organization and site before rollout.

| Illustrative platform | Destination structure to specify |
| --- | --- |
| Amazon S3 | Account, bucket, and prefix per configuration |
| Azure Blob Storage | Appropriate subscription or account scope, storage account, container, and path |
| Google Cloud Storage | Project, bucket, and prefix per configuration |

Destination names must be clear enough to distinguish lab, environment, and owner. Example logical prefix:

```text
datadog/production/
```

This is a scope illustration, not an already created resource or a mandatory Datadog layout.

### Cloud regions and sites are not automatically aligned

Applications, the Datadog site, and object storage can sit in different locations by design. Check support, data paths, latency, data transfer fees, and internal requirements.

Do not select a destination based solely on application location and assume all conditions are satisfied. Nor treat a region choice as satisfying all organizational data requirements.

## 5. Write identity and read-back identity

The archive path needs cloud authentication supported by both Datadog and the provider. Depending on the platform, this may involve a role, service account, or principal per integration.

Do not assume the three clouds use the same key-file pattern or permission model.

### Permission groups to design

| Need | Capability to verify |
| --- | --- |
| Archive writing | Write objects to the right destination scope |
| Destination check | Read metadata or list per integration requirements |
| Read back | Read objects needed for search or restoration |
| Encryption key usage | Key operations corresponding to writing and reading per configuration |
| Lifecycle management | Who may change lifecycle, retention, or delete objects |

Exact action names and resources must follow the provider and current integration documentation. Do not copy an account-wide policy just to test connectivity.

### Successful writing does not prove read-back works

The identity or workflow for restoration may require different permissions. A read-back failure can stem from object read permissions, key permissions, storage class state, or path scope.

Test both capabilities in an authorized scope. Do not wait for an old incident to discover the archive can only write and lacks a working read path.

### Buckets do not need to be public

Write and read permissions should be tied to designed identities. Do not open public access to work around unisolated identity errors.

Do not put cloud credentials, Datadog API keys, or decryption keys in object names, queries, tickets, or fixtures.

## 6. Encryption and keys are part of recoverability

Objects can be protected using mechanisms supported by the cloud and integration. If using keys managed under separate policies, account for both usage permissions and key lifecycles.

Questions to answer:

- Under what configuration is data encrypted?
- Does the write identity have required key operations?
- Does the read-back identity have corresponding permissions?
- If a key is rotated, disabled, or deleted, can old archives still be read?
- Where is decryption test evidence stored per policy?

An object still existing does not mean the data remains usable. Losing permissions or key usability can cause restoration to fail.

Do not place literal key values into sample configurations to test. Use the environment's supported identity and key management mechanisms.

## 7. Prefix, layout, and object format

Archives typically batch multiple records into objects per product mechanism, potentially using compression and corresponding partition layouts. One record does not necessarily equal one object.

Before relying on a destination, check:

- Root or prefix used by the archive configuration.
- Objects created by the exact data path.
- Format, compression, and appropriate reading method.
- Which fields remain in archived records.
- Timestamp rules in the layout, if any.

Do not infer object paths from event date or send date without verifying how the product organizes them. Late-arriving data can make time-based lookup require extra attention.

### Preserve layouts recognizable by read-back mechanisms

Do not arbitrarily rename, move, or rewrite objects in an active archive if read-back functionality depends on that layout.

If data migration or destination changes are needed, verify supported mechanisms and impact on historical data. A cloud tool being able to read an object does not prove Datadog can search it again under the new structure.

## 8. Lifecycle: retention period and storage classes

Object storage can support lifecycles to transition storage classes or delete data conditionally. This is a different policy from Datadog index retention.

Document clearly:

```text
Duration data must be retained.
Timestamp baseline used by the lifecycle.
Initial storage class and transition steps.
Restore delay or pre-read step if any.
Deletion conditions.
Who has permission to modify.
```

### Object age differs from event age

A newly created object can contain logs with older timestamps. A lifecycle based on object creation time is not automatically equivalent to a retention policy measured from when events occurred.

If requirements place strict conditions on data age, verify how batching and actual timestamps satisfy those conditions.

### Cheaper classes may carry retrieval trade-offs

A storage class requiring restoration or having different read latency may not be immediately ready for rehydration. Confirm Datadog's mechanism supports that state and storage class.

Do not choose solely by storage price per unit. Account for time, operations, and costs when retrieval is needed.

### Immutability or retention locks

If using mechanisms restricting object deletion or modification, evaluate consequences and administrative permissions before applying. They can affect data handling and lab cleanup.

Do not enable them by habit for a trial before defining purpose and resource scope.

## 9. Verifiable configuration workflow

### Step 1: confirm source and policy

Select log filters, post-pipeline data to retain, and usage duration. Record the owner.

### Step 2: prepare the cloud destination

Define appropriate resource, prefix, region, encryption, and lifecycle. Keep lab separated from shared data scopes when possible.

### Step 3: configure identity per integration

Grant exact required permissions for writing and the read-back plan. Check all relevant policy layers if using cross-account or dedicated keys.

### Step 4: create the archive configuration in Datadog

Use the organization's archive feature, selecting the confirmed cloud integration and destination, filter, and order per design. Do not assume an existing cloud connection has sufficient permissions for every prefix.

### Step 5: test the real data path

Generate a few lab records from a collected source, rather than manually uploading a file from a personal account. You must prove the Datadog archive path itself can write.

### Step 6: inspect objects and content

Confirm the new object contains the test record along with important post-processing fields. Then verify read or restoration capability within the designed scope.

UI action names and configuration schemas depend on actual capabilities. Follow the exact product and version instead of guessing API URLs or payloads.

## 10. A small probe for the lab archive

Assume a lab source whose metadata is normalized to service `archive-lab` and env `lab`, and the archive filter selects that scope.

A synthetic payload might include:

```json
{
  "message": "archive-check-001 verification event",
  "lab_event_id": "archive-check-001",
  "level": "info",
  "operation": "archive_verification"
}
```

Use a fresh timestamp per the source's logging format and record the UTC window. The fields in the example do not automatically become standard metadata if your pipeline is not configured; inspect actual records.

Do not put secrets or real user data in probes.

### Three-stage verification

| Stage | Evidence |
| --- | --- |
| Source and ingestion | Record generated, collector read it, and appropriate send-path evidence exists |
| Archive selection | Filter and post-pipeline values match the record |
| Object storage | New object at right destination contains record with marker |

Archives can write in batches and have latency. Do not immediately demand a dedicated object for a single probe. Wait per the supported mechanism and check for errors if expectations are exceeded.

A new non-zero-byte object is not sufficient; it could contain other source data. Confirm the marker or representative content within the right scope.

## 11. Read sample objects to verify the data contract

Use authorized tools and appropriate identities in the test environment. Read according to the archive's format and compression mechanism.

Verify:

- Event timestamp and timezone.
- `service`, `source`, `env`, or key routing fields.
- Message and probe marker.
- Request or trace context to preserve, if in scope.
- Normalized or unit-converted fields.
- Test sensitive values removed per policy.

Do not assume the object is the raw source file. Compare against the designed output contract and document observed transformations.

If a field was lost before archiving, simply extending object retention will not recover that field.

## 12. Test the retrieval plan

Writing data is half the problem. Rehearse the read-back plan using a small span per product capabilities.

Things to confirm:

- Can you identify the archive and time range containing the data?
- Can the identity read and decrypt objects?
- Does the storage class state require a restore step?
- Does the supported search or rehydration mechanism recognize the data?
- Can responsible users query the restored dataset?
- Do time and usage fit needs?

Do not assume a cloud read operation with a personal account proves Datadog's rehydration path works. The two identities and mechanisms can differ.

One successful sample restore supports capability for that scope. It does not prove every object, every year of data, or every storage class is ready.

## 13. Monitor archives against expected activity

Signals to watch per deployment capabilities:

- New write or authentication errors.
- New objects during windows with expected data.
- Unusual changes in object counts or volume.
- Changes to destination, prefix, or policies.
- Key usage or read-back permission errors.
- Results of restoration drills.

### Lack of new objects requires context

A quiet source may generate no data in that window. Having no new objects does not automatically prove the archive is broken.

Compare against input log volume matching the filter and batching behavior. Conversely, continuous new objects do not prove the most critical source is still being selected.

Monitor by source group and requirement, not solely total bucket size.

## 14. Troubleshooting table

| Symptom | Check next |
| --- | --- |
| No new objects | Filter, input data, destination, batching, and write errors |
| Right bucket but different prefix | Effective archive configuration and product-generated layout |
| Write denied | Identity, resource policy, path scope, and key permissions if any |
| Object exists but probe missing | Filter, timestamp, different batch, post-pipeline content |
| Cloud read works but restore fails | Restoration stream read identity, layout, format, and product support |
| Old data unreadable | Lifecycle, storage class state, keys, and active permissions |
| Archive empty for one log type | Source dropped before ingestion or no longer matches filter |
| Usage grows rapidly | Broad filter, duplicate logs, debug logs, multiple sources, and read-back activity |
| Log indexed but not archived | Two separate policies; check archive configuration independently |

Do not fix permission errors by making a bucket public. Do not move or rename data to test before knowing which layout the read-back mechanism depends on.

## 15. Costs span multiple categories

Plan around:

```text
Data passing through Datadog per product.
Volume and object count stored in the cloud.
Write, list, and read operations.
Relevant network data transfer.
Storage class transitions or restores if any.
Scanning, rehydration, and created search sets per usage mechanism.
Administrative work and restoration testing.
```

Exact accounting depends on provider, storage class, product, and terms. This lesson does not quote prices or a universal savings percentage.

Archiving can help separate storage needs from frequent indexing, but total cost also depends on how often retrieval is needed. A destination with low storage pricing may not fit if frequent restoration or immediate response is required.

Measure a representative workload and a small read-back test. Do not compare raw source file size alone against compressed object storage size to conclude overall efficiency.

## 16. Changing filters, destinations, or lifecycles requires timestamp markers

### Changing filters

New data may be selected differently. Old data never archived does not appear automatically just because a filter was widened.

### Changing destination or prefix

History may sit at the old destination while new data goes to the new one. Record timestamps and sources so investigators know where to look.

### Changing lifecycle or keys

Can affect readability or deletion of old data per cloud mechanisms. Confirm applied scope and rehearse critical parts before relying on the new setup.

Do not clean up objects in a shared prefix just to finish a lab. Only touch lab resources within the defined scope and check what still needs to be retained per policy.

## 17. Scenario: index drops info, archive must keep it

A team keeps errors in the index for fast search while operational info logs are excluded from the index by design. An archive is configured for production logs needing longer investigation.

To verify properly:

1. Pick a lab info record matching the designed archive policy.
2. Confirm it reaches ingestion and is processed properly.
3. Confirm its absence from the index is the expected exclusion outcome.
4. Locate the record in a new archive object using appropriate mechanisms and time range.
5. Verify fields needed for investigation remain intact.
6. Rehearse a small read-back if required by usage.

Do not use an empty index search to conclude the archive is also empty. Nor treat a new object as proof a specific record was kept without inspecting content or equivalent evidence.

## 18. Archive design template

```text
Purpose and owner:
Sources / env / services in scope:
Filter and order if any:
Processing occurring before archive:

Cloud / account or project:
Bucket or container / prefix:
Region and data path:
Write identity:
Read-back identity or mechanism:
Permission scope:
Encryption and key management:

Lifecycle, age thresholds, and retention period:
Storage class and read conditions:
Confirmed layout / format:

Probe and UTC window:
Inspected object and content:
Sample read-back or restoration result:
Evaluated cost categories:
Limits and re-test schedule:
```

Do not enter literal key or token values in the form. Use references so authorized personnel can locate the corresponding configurations.

## 19. Thinking exercise

An archive writes objects to a bucket. After several months, lifecycle rules move them to a class requiring restoration. Encryption key permissions are changed. The operations team only saved a saved-view link and believes all old logs can be searched immediately. Several new sources also use a different `env` than the archive filter.

Answer:

1. Which untested assumptions exist regarding read-back?
2. Why does successful object writing not guarantee decryption and restoration?
3. What does a saved view preserve and not preserve?
4. How does changing `env` affect archive scope?
5. What steps should a small rehearsal include?
6. How must timestamps, permissions, and lifecycles be documented to investigate old data?
7. Which cost categories must be counted beyond storage volume?
8. Can logs that never matched the archive be recovered simply by widening the filter today?

An answer is satisfactory when it separates writing, storing, reading, and searchability, and does not treat a bucket containing data as a complete recovery plan.

## 20. Self-check

1. How do archives differ from indexes in purpose and usage?
2. Why is an archive not a raw backup of every source by default?
3. How should write permissions and read-back permissions be verified separately?
4. How can encryption key lifecycles affect data that still exists?
5. How does object age differ from event age?
6. Why preserve the layout supported by the restoration mechanism?
7. What evidence does a successful archive probe require?
8. What context do both “no new objects” and “new objects present” require?
9. When changing filters, destinations, or lifecycles, how should history be documented?

Answer using a concrete log source, storage destination, and read-back test. Archives deliver operational value when data is properly selected, properly stored, and genuinely reusable under designed conditions.