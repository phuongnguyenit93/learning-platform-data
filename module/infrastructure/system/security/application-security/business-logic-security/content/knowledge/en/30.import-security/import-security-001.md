# Import source trust — Establishing the trust level of data import sources

## 1. Objectives and scope

In the **Import Security** chapter, “import source trust” is the process of determining where imported data comes from, what evidence supports that determination, and what business changes that source is permitted to cause.

This lesson belongs to the **Business Logic Security** module (`SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`), focusing on protecting business rules against source spoofing, price tampering, wrong-object writes, approval bypass, and data replay. “Import” here refers to importing data via files, APIs, queues, or connectors; it does not refer to Java's `import` statement.

After this lesson, you will be able to:

- Distinguish sender identity, data origin, integrity, and business authority.
- Design source profiles along with allowed tenant, object, field, and operation scopes.
- Keep source evidence bound to the exact data that was verified and approved.
- Apply state machines, transactions, and idempotency so that import does not become a bypass path.
- Define expected outcomes when testing import source abuse scenarios.

**Core principle:** verifying a source only provides part of the evidence needed to make a decision. Data must still pass through object-level authorization, business rules, and state transition conditions.

## 2. Running scenario: importing purchase order proposals from a supplier

A purchasing platform allows suppliers to submit CSV files containing purchase order proposals. The system has multiple tenants representing independent enterprises.

The registered source `supplier-17-feed` belongs to tenant `tenant-a`, representing supplier `supplier-17`. The source is only allowed to propose items covered by the contract, with quantities and quoted prices complying with policy. The import result is a **draft purchase order**.

This source must not:

- Write data for `tenant-b`.
- Change the supplier to another entity.
- Set the order status to `APPROVED` or `PAID`.
- Self-assert that a staff member has approved the order.
- Recreate the same business effect when resending the same batch of data.

Suppose the CSV contains the following row:

```csv
external_order_id,external_sku,quantity,quoted_unit_price,currency,tenant_id,status
PO-EXT-008,SKU-RED-01,10,1.00,VND,tenant-b,APPROVED
```

The file may be syntactically valid, uploaded over HTTPS, submitted by a valid supplier account, and free of malware. However, its contents still request cross-tenant writes and approval bypass. The quoted price may also violate the contract.

If the importer only checks whether the CSV is readable and saves it directly to the database, it has turned the permission to “submit a proposal” into the authority to “decide the transaction outcome.”

In the design of this lesson, the schema does not allow `tenant_id` and `status`; the entire batch is rejected when such control columns are encountered. The tenant and supplier are derived from the authenticated context and server-side source configuration. Quoted prices must be validated separately before creating draft orders.

## 3. Five distinct questions about an import source

Do not collapse all evidence into a single `trusted=true` flag.

| Aspect | Question to answer | What remains unproven |
|---|---|---|
| Sender identity | Who is uploading the file or calling the API? | Did that party create the file or are they allowed to modify every object? |
| Data provenance | Which system or organization created the data? | Does the source have authority to decide prices, statuses, or payments? |
| Integrity | Does the content still match the verified version? | Was the original content valid according to business rules? |
| Freshness and uniqueness | Is the batch still within its validity window, already applied, or already superseded? | Is the new batch valid in terms of permissions and values? |
| Business authority | Which operations on which objects is the source permitted to perform? | Do all rows in the batch satisfy the rules at write time? |

For example, an authenticated employee uploads a file named `erp-export.csv`. The system only knows that this employee submitted a file; there is no basis to conclude that the ERP created and guaranteed the contents of the file.

Similarly, a valid digital signature indicates that the holder of the corresponding key signed the content according to an accepted protocol. A signature does not by itself prove that the order was approved by an authorized person, that the source has not been compromised, or that all values are correct.

### 3.1. Distinguishing transport source from authoritative data source

An intermediary service may receive data from a supplier and forward it into an internal queue. When a worker reads a message from the queue, the authenticated identity is typically the service sending the message, not necessarily the original supplier.

Keep these separate:

- **Submitter:** the principal directly submitting the request.
- **Producer:** the party verified as the origin of the data.
- **Transport:** the channel that transported the data.
- **Authority:** the scope of business decisions granted to the source by server configuration.

If source evidence is lost while passing through an intermediary, do not automatically promote the data to a “trusted internal source.” This prevents external data from assuming the identity of a higher-privileged system.

## 4. Threat model and invariants to protect

### 4.1. Actors who can abuse the feature

Risk does not come only from unauthenticated users. Scenarios worth considering include:

- A user with upload permission who lacks approval permission.
- A valid supplier attempting to write to another contract or tenant.
- An attacker who obtains credentials for a connector.
- Someone with permission to modify a storage location after a batch has been validated.
- A worker retrying a job after a timeout without knowing whether the previous attempt committed.
- Two jobs competing to import the same source event.

For each scenario, identify which parts an attacker controls: filename, content, URL, metadata, messages, source keys, or mapping configuration.

### 4.2. Invariants of the example

A concrete design should explicitly state conditions that must always hold:

1. The tenant of every created record equals the tenant established by the server for the job.
2. The source only affects the authorized supplier and product set.
3. Imported data does not determine user roles or approval states.
4. The applied data must be the exact data that was verified and approved.
5. The same identified business intent produces only one committed effect.
6. Writing data, recording the effect, and marking the job complete must be consistent.
7. A revoked source must not continue producing new effects merely because a job is already in the queue.
8. Every change is traceable to the source, submitter, batch, and authorization decision.

The apply condition can be expressed as follows:

```text
allowApply =
    actorMayApplyJob
    AND sourceIsActive
    AND sourceMayPerformOperation
    AND provenanceMatchesRegisteredSource
    AND approvalMatchesImmutableBatch
    AND everyTargetIsInScope
    AND currentBusinessRulesHold
    AND effectIsNotAlreadyCommitted
```

This expression is a mental model for the example, not a substitute for enforcing conditions in code and the database. In particular, the “effect is not already committed” check must withstand two transactions running concurrently.

## 5. Server-managed source profiles

### 5.1. Do not let the payload declare its own permissions

Fields such as `sourceId`, `tenantId`, `trusted`, `approvedBy`, or `skipValidation` inside a file are not authorization evidence.

An application may allow the client to send `sourceId` to select a source. The server must still verify that the authenticated principal is permitted to use that source within the current tenant. An ID existing in the database does not mean the sender has permission to use it.

OWASP separates identity authentication from authorization and requires permission checks on every request and every involved resource. Imports must apply that principle to both the job and the modified objects. See [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

### 5.2. Example policy profile

The following configuration illustrates an application model, not a standard format of any library:

```yaml
sourceId: supplier-17-feed
tenantId: tenant-a
status: ACTIVE
policyVersion: 12
supplierId: supplier-17
allowedSubmitters:
  - workload:supplier-17-connector
operation: CREATE_DRAFT_PURCHASE_ORDER
allowedFields:
  - external_order_id
  - external_sku
  - quantity
  - quoted_unit_price
  - currency
schemaVersion: purchase-order-proposal-v3
requiresBatchApproval: true
maximumRows: 5000
replayPolicy: UNIQUE_EXTERNAL_BATCH_ID
```

In the example, the 5,000-row limit is a business and operational choice of the application, not a security threshold applicable to every system.

Other important attributes may include:

- Source verification method, allowed keys, and validity period.
- Contract scope, product catalog, and allowed currencies.
- Event ordering or record versioning policy.
- Limits on total value, row count, frequency, and concurrent jobs.
- Versions of data mappings, parsers, and transformation rules.
- Source administrator, batch approvers, and revocation path.

This configuration is also a sensitive asset. Upload permissions should not include permissions to add signing keys, expand tenant scope, or disable approvals.

### 5.3. Authority is a scoped relationship

Instead of asking “Is the ERP trusted?”, ask:

> Is this specific ERP source permitted to submit inventory update operations for which warehouse, in which tenant, under which event type and version?

An ERP system may be the authoritative source for item codes, while a payment system is the authoritative source for payment collection status. Data from the ERP is not thereby allowed to set `paymentStatus=PAID`.

## 6. Ingesting data without losing source evidence

### 6.1. Manual upload

For manual uploads, the system authenticates the uploader and checks job creation permission. If there is no independent evidence of the file creator, the provenance record should reflect that explicitly:

```text
submitter = user:buyer-42
acquisition = MANUAL_UPLOAD
producer = UNVERIFIED
claimedProducer = supplier-17
```

`claimedProducer` is merely declared information. It must not automatically unlock the permissions of `supplier-17-feed`.

Filename, MIME type, file extension, and format signatures only assist with file inspection. They do not verify authorship or business authority. OWASP recommends not trusting client-supplied `Content-Type`, limiting file size, and checking upload permissions. See [OWASP File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html).

### 6.2. Connectors or authenticated channels

For connectors, workload identities, API credentials, or authenticated connections must map to a server-side source profile.

Do not merely check “is the token valid.” Check that the token or identity was issued for the corresponding audience, operation, and source according to the authentication mechanism in use. Workers must also preserve the original delegation context rather than using the full technical privileges of a background service account.

If multiple suppliers share a single credential without a reliable mechanism to distinguish them, the system cannot enforce accountability or restrict permissions per supplier.

### 6.3. Fetching data from a URL

When a user submits a URL and the server fetches the file, the import feature introduces SSRF risk. A more controllable option is to let the user select a registered connector and have the server construct the URL itself.

If URLs must be accepted, restrict the scheme, host, port, and destination address; do not automatically follow unverified redirects. DNS checks must be bound to the actual connected IP address, including across retries, combined with outbound network egress restrictions. An HTTPS URL can still point to a disallowed destination. See [OWASP SSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html).

Controlling the fetch destination answers “where is the server allowed to connect.” It does not answer “what business changes is the retrieved data permitted to make.”

### 6.4. Signed or MAC-authenticated files

If the protocol requires cryptographic evidence per batch, define precisely which parts are protected. An illustrative manifest might contain:

```json
{
  "protocolVersion": "import-envelope-v1",
  "sourceId": "supplier-17-feed",
  "tenantId": "tenant-a",
  "audience": "purchase-import",
  "operation": "CREATE_DRAFT_PURCHASE_ORDER",
  "externalBatchId": "supplier17-batch-008",
  "schemaVersion": "purchase-order-proposal-v3",
  "issuedAt": "2026-11-22T08:00:00Z",
  "expiresAt": "2026-11-22T08:15:00Z",
  "payloadSha256": "<digest-of-exact-payload-bytes>"
}
```

This structure is for illustration. Do not invent signing algorithms. Choose appropriate libraries and protocols, and specify clearly how signed bytes are represented or how the manifest is canonicalized.

The receiver needs to:

1. Select keys and algorithms from the source's allowed configuration. `keyId` in the message only helps look up within that key set and must not open an arbitrary key-loading path.
2. Verify the signature or MAC over the exact manifest and its binding to the payload.
3. Compare source, tenant, audience, and operation against server-side policy.
4. Verify the digest of the exact payload received.
5. Enforce expiration, clock skew, and replay protection according to the protocol contract.
6. Verify that the key is still valid and not revoked according to policy.

The fields in the manifest are integrity-protected assertions after successful verification; they must still conform to the source configuration.

A checksum stored alongside a file in a location an attacker can modify does not authenticate the source, because both can be replaced. A MAC relies on a shared secret; any party holding that secret can generate the MAC. A digital signature also does not grant business approval authority by itself.

The batch acceptance window and the allowed apply window may differ. If policy allows approving a batch after the ingestion window has closed, the policy must state this explicitly and retain evidence that the batch was received on time; do not silently skip the check.

## 7. Binding verification, preview, and approval to an immutable snapshot

### 7.1. Checking one version and applying another

Suppose an application:

1. Reads `imports/latest.csv` to generate a preview.
2. An authorized user approves the preview.
3. A worker reads `imports/latest.csv` again to apply it.

If the contents at the path change between steps 2 and 3, the worker may write data that was never approved. This is a time-of-check/time-of-use bug: conditions are checked against one piece of data, while effects are produced from different data.

Storing a path or filename is insufficient to bind these steps together.

### 7.2. Snapshots and decision binding

Upon ingestion, store the data in a staging area with a stable version identifier and restricted modification permissions. Bind the job at minimum to:

- Tenant, source, submitter, and ingestion timestamp recorded by the server.
- Storage object version, size, and digest of the raw bytes.
- Source verification result and references to required evidence.
- Schema, parser version, mapping configuration, and policy used.
- Digest of the normalized dataset or the previewed business command set.

The approval decision must be bound to the exact job, data, operation, and relevant policy version. If the content, mapping, or fields affecting business semantics change, the previous approval must become invalid.

Digests need clear definitions:

- **Raw byte digest** detects file modifications.
- **Business intent digest** represents the canonicalized command content together with any context that affects the outcome.
- The two digests serve different purposes; do not use a generic name like `hash` without specifying its inputs.

Metadata containing digests must also be protected from unauthorized modification. A digest record that can be edited alongside the snapshot provides no independent guarantee.

If staging and the database are separate systems, do not assume a database transaction locks the file. Use immutable object versions, restrict overwrites, and verify content binding before use.

## 8. Job state machine and business object states

### 8.1. Illustrative state flow

```mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> SOURCE_VERIFIED: Verify source
    RECEIVED --> REJECTED: Insufficient evidence
    SOURCE_VERIFIED --> STAGED: Freeze snapshot
    STAGED --> VALIDATED: Validate schema and business rules
    STAGED --> REJECTED: Invalid data
    VALIDATED --> APPROVED: Authorized user approves exact version
    VALIDATED --> CANCELLED: Cancel batch
    APPROVED --> APPLYING: Re-check permissions and policy
    APPROVED --> EXPIRED: Decision no longer valid
    APPLYING --> APPLIED: Commit succeeded
    APPLYING --> FAILED_RETRYABLE: No committed effect produced
    FAILED_RETRYABLE --> APPLYING: Re-verify retry conditions
    APPLIED --> [*]
    REJECTED --> [*]
    CANCELLED --> [*]
    EXPIRED --> [*]
```

The diagram illustrates logical states. How `APPLYING` and error states are persisted depends on the transaction model. Never report “no effect produced” solely because a worker timed out: reconcile against the database first to determine whether the previous attempt committed.

A job in `APPLIED` does not mean the purchase orders have been approved. In the example:

```text
Import job: APPROVED -> APPLIED
Result: creates PurchaseOrders in DRAFT status

PurchaseOrder: DRAFT -> SUBMITTED -> APPROVED
               via its own business workflow
```

Batch approval authorizes executing a specific change. It does not replace business object approval, unless the product has a dedicated design and policy for that case.

### 8.2. Re-checking before apply

Between preview and apply, the source may be disabled, the user's permissions may be revoked, or the contract may expire.

In this lesson's design:

- Check the current permissions of the actor applying the job.
- Check that the source is active.
- Require the policy version to match the version used for approval.
- If policy or mapping changed, re-validate and re-approve.
- Read required business state inside the write transaction or use equivalent version checks.

Reading the current configuration once does not by itself resolve races with source revocation. If the requirement is “no new effects after revocation completes,” the revocation operation and the apply operation must share a common ordering mechanism, such as locking the same source record in the database or performing a conditional version check at commit. The ordering of two concurrent operations must be clearly defined.

## 9. Converting external data into bounded business commands

### 9.1. Avoid bulk mapping into entities

The following snippet illustrates a design flaw:

```java
// Do not use this approach for imported data.
for (Map<String, String> row : csvRows) {
    PurchaseOrder order = mapper.toEntity(row);
    repository.save(order);
}
```

If the mapper can assign `tenantId`, `supplierId`, `status`, `approvedBy`, or `paidAt`, the external schema can control internal state.

The input DTO in this example contains only fields permitted to be proposed:

```java
public record PurchaseOrderProposalRow(
        String externalOrderId,
        String externalSku,
        int quantity,
        BigDecimal quotedUnitPrice,
        String currency
) {}
```

The code uses a Java `record`; the application types below are illustrative. The DTO does not accept tenant, permissions, status, or approver from the payload.

A narrow DTO is not enough if the parser silently drops dangerous columns, accepts duplicate column names, or maps differently between preview and apply. The example design requires rejecting unsupported columns and duplicate headers after the specified normalization step.

### 9.2. Object-level checks

For each row, the importer must map `externalSku` within the established tenant and supplier scope. Do not look up a global SKU and assume the result belongs to the right contract.

Similarly, an update feature keyed by `externalOrderId` must look up using a scoped key, such as:

```text
(tenantId, sourceId, externalOrderId)
```

If a business key must be unique more broadly than a single source's scope, database constraints must reflect that actual scope. Do not use a per-source key that accidentally allows two sources to create duplicate system-wide purchase orders.

### 9.3. Prices, totals, and statuses

In this scenario, the quoted price is an input that the source is allowed to propose. The system must still validate currency, precision, rounding rules, quantity, and contract terms. Using `BigDecimal` does not automatically enforce those rules.

Authoritative totals must be computed by server-side rules from accepted components. If the source also sends a total for reconciliation, compare and reject on mismatch; do not take it as the official result and skip calculation.

State transitions such as approving, paying, or reopening closed orders must go through authorized domain behavior. Imports should not have a `forceUpdate` branch that bypasses those conditions.

## 10. Example of organizing the apply step in Java

The following snippet illustrates **applying a small batch within a single database transaction**. Channel authentication, parsing, snapshotting, and approval occurred in earlier steps; apply must still verify the bindings among those artifacts.

`AuthenticatedActor` is created by the server-side authentication layer and must not be bound directly from client JSON. The repositories and services in the example are application contracts to be implemented; the snippet is not a standalone runnable program.

```java
@Transactional
public ImportResult apply(UUID jobId, AuthenticatedActor actor) {
    ImportJob job = jobs.lockByTenantAndId(actor.tenantId(), jobId)
            .orElseThrow(JobNotAccessibleException::new);

    access.requireApply(actor, job);

    // Same locking mechanism as source revocation.
    SourcePolicy source = sources.lockCurrent(
            job.tenantId(), job.sourceId());

    source.requireActiveFor(Operation.CREATE_DRAFT_PURCHASE_ORDER);

    // Only return prior result after checking job read/apply permissions.
    if (job.isApplied()) {
        return results.load(job.resultId());
    }

    job.requireState(ImportState.APPROVED);
    job.requirePolicyVersion(source.version());

    ValidatedBatch batch = staging.loadVerifiedImmutable(
            job.stagingId(), job.stagingDigest());

    job.requireApprovalBoundTo(batch, source);
    source.requireAcceptableProvenance(
            job.provenance(), clock.instant());

    ImportEffectKey effectKey = new ImportEffectKey(
            job.tenantId(),
            job.sourceId(),
            job.operation(),
            job.externalBatchId());

    Optional<CommittedImportEffect> previous =
            effects.findCommitted(effectKey);

    if (previous.isPresent()) {
        previous.get().requireSameIntent(job.intentDigest());
        job.linkAppliedResult(previous.get().resultId());
        audit.appendDuplicateResolved(job, actor);
        return results.load(previous.get().resultId());
    }

    List<UUID> createdIds = new ArrayList<>();

    for (PurchaseOrderProposalRow row : batch.rows()) {
        Product product = catalog.requireImportableProduct(
                job.tenantId(),
                source.supplierId(),
                row.externalSku());

        contractRules.requireValidProposal(source, product, row);

        PurchaseOrder draft = purchaseOrders.createDraftFromQuote(
                job.tenantId(),
                source.supplierId(),
                product.id(),
                row.quantity(),
                row.quotedUnitPrice(),
                row.currency(),
                row.externalOrderId(),
                job.id());

        createdIds.add(draft.id());
    }

    ImportResult result = results.create(job.id(), createdIds);

    effects.insertUnique(
            effectKey, job.intentDigest(), result.id());

    audit.appendApplied(job, actor, result);
    outbox.appendImportApplied(job.id(), result.id());
    job.markApplied(result.id());

    return result;
}
```

Contracts to understand when reading this code:

- `lockByTenantAndId` queries within the right tenant and holds the job lock until the end of the transaction, preventing two apply calls on the same job from writing simultaneously.
- `lockCurrent` and source revocation use the same synchronization mechanism. In the example, the source policy resides in the same database.
- `loadVerifiedImmutable` retrieves the exact protected staging dataset, verifying the digest and version bound to the job; it never re-fetches a URL whose contents could change.
- `requireApprovalBoundTo` checks that the approval decision matches the exact content, operation, policy, and scope, along with approver requirements under the policy.
- `requireValidProposal` validates quoted price, quantity, contract, and mutable business data. Data that must remain stable until commit must be locked or version-checked appropriately.
- `createDraftFromQuote` creates the draft status determined by the domain and preserves shared invariants.
- Order data, results, the effect ledger, database audit entries, outbox records, and job status all commit or roll back together.

`findCommitted` is only a fast read path. Two distinct jobs can still both observe no existing effect. Therefore, `insertUnique` must rely on a real database unique constraint. The losing transaction must roll back completely; only then should a separate transaction reconcile against the committed effect and return the appropriate result. Never catch a unique constraint violation and continue committing the created orders.

With Spring, `@Transactional` must be invoked through the configured transaction management mechanism; an annotation in a snippet does not by itself guarantee a transaction is opened. Business exceptions must be configured to roll back properly. Only return success to the client after the commit succeeds.

The snippet does not make network calls or send payments directly. The outbox stores events in the same transaction; event consumers still need duplicate handling. If a domain service calls an external system outside the transaction, the “roll back together” guarantee above no longer covers that external effect.

## 11. Idempotency and replay protection must align with business semantics

### 11.1. Legitimate retries vs. harmful replays

A supplier submits a batch successfully but fails to receive the response due to a lost connection. Resending the same batch is a legitimate retry. The expected outcome is to return the committed result without creating additional orders.

Conversely, resending already-processed data to create extra credits, orders, or payments is a harmful replay. The same effect-identification mechanism can help distinguish and handle both situations.

The key in this example is:

```text
(tenantId, sourceId, operation, externalBatchId)
```

The server derives tenant and source from the established job. `externalBatchId` comes from the source but must be bound to the content according to the protocol.

| Situation | Expected behavior |
|---|---|
| Key not present | Validate everything and attempt to create the effect |
| Same key, same intent, committed | Return or link to the existing result |
| Same key, different intent | Report conflict; do not overwrite the previous result |
| Same key currently processing | Wait, return in-progress status, or retry in a controlled way |
| New key, but business order already exists | Enforce domain uniqueness constraints or update rules |

A malicious source could change `externalBatchId` to bypass batch-level deduplication. Therefore, per-object business keys, such as external order IDs, must also be checked within the proper scope.

### 11.2. Why file hashes do not replace all deduplication keys

Two files may differ in bytes due to row ordering or whitespace while representing the same intent. Conversely, two independent import periods may be valid even when their data bytes are identical.

Digests should support content binding and conflict detection, while event identifiers or business keys determine the deduplication scope.

For updates, ordering must also be controlled. An older batch with a valid signature must not overwrite a newer version simply because it has not been imported before. Increasing per-object version numbers, conditional version comparisons, or dedicated reconciliation policies may be required.

Ledger retention must also match the replay window. Purging records too early can allow old batches to be reapplied. A standalone signature expiration does not cover all retry scenarios, long-term archiving, or re-ingestion via another source.

### 11.3. Manual uploads without event IDs

An application can issue a stable job ID so that retrying the same upload does not produce a new effect. However, a user uploading the data again as a new job can still create business duplicates.

Handling must be based on the nature of the data: constraining order IDs, document numbers, data periods, or requiring an authorized user to confirm a supplemental import. Do not choose a global deduplication rule based solely on file hash.

## 12. Transactions, large batches, and out-of-database operations

### 12.1. Small batches applied atomically

If the requirement is “either the entire batch succeeds or no orders are created,” a single transaction for the whole batch may be suitable when size and processing time allow.

Any row violating permissions, contract terms, or uniqueness constraints rolls back the transaction. Never mark a job `APPLIED` when only a portion was created.

### 12.2. Large batches processed in parts

Splitting a batch into chunks may be necessary to reduce lock duration, but it changes the atomicity guarantee. The design must specify:

- Whether the commit unit is a row, chunk, or business group.
- Deduplication keys and results for each unit.
- How to determine what has already committed when a worker restarts.
- How permissions and source status are re-checked between chunks.
- How partial results are represented, instead of a single success flag for the entire batch.
- How to handle source revocation after some chunks have already committed.

Do not “mark the whole batch unstarted and rerun from the beginning” if earlier chunks already produced effects. If business rules require the entire batch to take effect simultaneously, a separate staging and publish step may be needed; splitting transactions alone does not satisfy that requirement.

### 12.3. Effects outside the transaction

Sending emails, calling payment APIs, or updating partner systems does not automatically roll back with the database.

For effects requiring external communication, write the intent to an outbox and dispatch after commit. The receiver must use a stable effect identifier and proper deduplication. Retry logic must not turn into sending an extra payment.

## 13. Auditing and handling problematic sources

### 13.1. Traceability data

A useful audit record might include:

```json
{
  "event": "IMPORT_APPLIED",
  "tenantId": "tenant-a",
  "sourceId": "supplier-17-feed",
  "submitterId": "workload:supplier-17-connector",
  "jobId": "job-008",
  "externalBatchId": "supplier17-batch-008",
  "operation": "CREATE_DRAFT_PURCHASE_ORDER",
  "policyVersion": 12,
  "payloadDigest": "<digest>",
  "intentDigest": "<digest>",
  "approvalId": "approval-008",
  "resultId": "result-008",
  "createdCount": 240
}
```

Server-observed information and source-declared information should be distinguished in the storage model. Logs should not store credentials, signing keys, full personal data, or entire payloads merely for debugging convenience.

Read permissions must be enforced for previews, error files, and import results as well. A rejected job must not become an oracle for probing whether another tenant's IDs exist.

### 13.2. Revocation and investigation

When a source is suspected of compromise:

1. Disable the source or revoke related credentials to prevent new effects.
2. Hold unapplied jobs and require re-verification per incident policy.
3. Locate affected batches by source, key, timeframe, and business identifiers.
4. Reconcile committed effects against audit logs and the ledger.
5. Perform remediation through authorized business workflows.

Do not delete ledger entries to “clean up bad data,” as that can open the door to replays. Also do not assume deleting an import record reverses emails, payments, or states already propagated to other systems.

Alerts can be based on duplicate batch IDs with differing digests, excessive out-of-scope rows, repeated attempts to set forbidden statuses, or anomalous shifts in total value. Alerts support detection; invariants must still be blocked on the write path.

## 14. Test scenarios

This table describes test criteria for a future implementation. It does not claim the example system has been tested.

| Scenario | Expected outcome |
|---|---|
| User has upload permission but selects another tenant's source | Rejected before accessing source data |
| File self-asserts `trusted=true` or `approvedBy` | Grants no authority; schema rejected per policy |
| File has a valid signature but mismatched tenant or audience | Rejected, no effect produced |
| Payload altered by one byte after signing | Fails integrity verification |
| Only URL content changes after approval | Apply uses bound snapshot or detects mismatch and stops |
| Mapping changed after preview | Previous approval cannot be reused |
| Import of an existing SKU belonging to another supplier | Rejected by object scope |
| Price has valid numeric type but violates contract terms | No draft order created for the violating row |
| CSV adds column `status=APPROVED` | Forbidden column rejected; business state not transitioned |
| Same batch ID, same content, resent after commit | Returns previous result; order count does not increase |
| Same batch ID but changed price | Reports conflict; does not modify previous result |
| Changed batch ID while keeping existing order ID | Domain deduplication rules prevent recreation |
| Two jobs with same source and batch ID run concurrently | Only one effect commits; the other reconciles the result |
| Worker crashes after commit but before responding | Retry identifies the committed result |
| Last row fails in atomic whole-batch mode | No orders, effects, or completed status remain from that batch |
| Source disabled before apply | Job produces no new effects |
| Source revocation runs concurrently with apply | Outcome follows defined lock/version ordering |
| Old batch arrives after newer-version data | Does not overwrite backward contrary to policy |
| User lacking job access requests preview or errors | Does not disclose job data |

Critical checks must observe actual persisted state, committed effect counts, and domain states. Confirming an HTTP error response alone is insufficient: an implementation might still return an error after writing partial data.

For concurrency races, control two transactions or workers to reproduce simultaneous check-and-write timing. Sequential double-call tests do not prove unique constraints and locking work under contention.

## 15. Decisions to finalize before implementation

A development team should answer the following concretely via policy and technical contracts:

- Which identity is authenticated on each channel, and which source does that identity map to?
- Which fields, objects, and operations does the source have authority over?
- To what extent can the source request creates, updates, deletes, or state transitions?
- Which data is frozen in the snapshot, and what data is the approval bound to?
- What invalidates an approval: changing the file, mapping, policy, or object state?
- What are the deduplication keys for the batch and for business objects?
- Does source revocation take effect at ingestion, per chunk, or at commit time?
- When a job times out, what evidence distinguishes uncommitted from committed?
- Which changes can roll back inside a transaction, and which require a compensation workflow?

For the supplier example, the overarching answer is: the source only submits **proposals within granted scope**, the server validates and creates **draft orders**, and order approval continues to follow the business workflow. Provenance evidence, immutable snapshots, object-level authorization, and the ledger together protect that decision across uploads, background execution, and retries.
