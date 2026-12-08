# Data minimization — Minimizing data in business rules

## 1. Goal: every piece of data must serve a clear decision

In the **Privacy Rules** chapter of the business logic security module, data minimization is the practice of limiting the data collected, processed, transmitted, displayed, and retained to the actual needs of a defined purpose.

For example, an order tracking screen may only need the order ID, status, and estimated delivery date. It does not implicitly need date of birth, full address, verification documents, or customer payment history. Just because a database table contains those columns does not make them necessary for every order-reading API.

W3C sets out the principle of reducing the amount of data exchanged and the information an API must request to achieve a user's goal. This serves as a basis for examining data needs right when designing flows. See [W3C Privacy Principles — Data Minimization](https://www.w3.org/TR/privacy-principles/#data-minimization).

In business logic security, minimization also helps:

- Reduce fields a client could use to alter prices, forge states, or self-grant privileges.
- Limit employees authorized on a record from seeing information that does not serve that specific task.
- Reduce the number of sensitive data copies appearing in logs, events, caches, and export files.
- Keep dispute handling, duplicate-processing prevention, and approval checks operating with appropriate evidence.

The goal is not to delete all data as fast as possible. The goal is to have **just enough necessary data, in the right scope, at the right granularity, and for the right duration** to enforce defined rules.

The forms, data types, retention periods, and policies in this lesson are technical examples. Actual policies must be determined per product, data processing agreements, and deployment context; do not derive a universal retention period from illustrative numbers.

## 2. Distinguishing commonly confused mechanisms

| Mechanism | Question addressed | Limitation |
| --- | --- | --- |
| Data minimization | Is this data needed for this purpose and at this time? | Requires understanding the business workflow |
| Authorization | Who may perform which action or read which field? | Authorized users can still be given excessive data |
| Encryption | Who can decrypt stored or transmitted data? | Data still exists and can be misused after decryption |
| Masking | Which representation is shown in a given context? | Original values may still be present in responses or logs |
| Pseudonymization | Can direct identifiers be replaced with references? | Linkage and re-identification risks may still remain |
| Retention limits | When is data no longer kept for this purpose? | Copies and in-flight jobs still need handling |

If the backend sends the entire profile and the frontend only displays a few fields, data transmission has not been minimized. Users can inspect the response using developer tools or another client.

If scanned identity documents are encrypted yet every service can read and decrypt them, data proliferation remains. If emails are deterministically hashed and shared across all tenants, the hash can become a broad cross-context linkage identifier.

Defensive layers must work together; do not use one layer to declare others unnecessary.

## 3. Starting from purpose and business decisions

### 3.1. Ask which decision each field changes

For every field, answer:

1. Which feature needs it, and which decision depends on it?
2. Can less granular data or a verification result be used instead?
3. At which step, for how long, and in which service is the data needed?
4. Who has access, via which path, and with what work evidence?
5. What happens if the field is missing, wrong, or expired?

“We might need it someday” is not a defined need. “Fraud prevention” must also be made concrete as hypotheses, signals, and observation windows.

### 3.2. Data matrix by purpose

Consider an e-commerce system with customer support and delivery:

| Purpose | Data that may be needed | Data not implicitly needed |
| --- | --- | --- |
| View order status | Order ID, status, estimated delivery date | Date of birth, verification documents, payment details |
| Deliver to address | Selected address, name or contact method needed for shipping | Full purchase history, loyalty profile, risk score |
| Pick up at fixed point | Pickup point, pickup code, or designed verification proof | Home address if it serves no other step |
| Check eligibility under product policy | Verification outcome for the required attribute | Entire source profile if only one conclusion is needed |
| Investigate duplicate reward issuance | Entitlement key, operation, outcome, and relevant evidence | Full payment payload |
| Review specific order dispute | Relevant evidence within case scope | All orders and data of other customers |
| Operational reporting | Counts, ratios, and sufficiently coarse groups | Per-customer identified lists if no investigation is needed |

This table is an analytical starting point, not an absolute ban list. For instance, a dispute request may need additional delivery details, provided there is matching scope and authorization.

### 3.3. A caller-asserted purpose does not grant permission

A request with `purpose=FRAUD_INVESTIGATION` must not automatically unlock data for the sender. Purpose must be tied to a server-permitted operation type and work evidence such as an open, validly assigned case.

An employee with the SUPPORT role also does not implicitly read every order. Tenant, object, assigned record, action, data fields, and current state must all be checked together.

## 4. Minimizing across multiple dimensions

Reducing the number of columns in one table is not enough. Consider these seven dimensions:

| Dimension | Design question | Example |
| --- | --- | --- |
| Field count | Are there fields that do not affect the decision? | Do not collect date of birth when updating delivery preference |
| Granularity | Is an exact value needed to this level? | Daily reporting instead of per-second timestamps |
| Object count | Is the entire set of records needed? | Read only orders in the active case |
| Time | Does it need to be kept after the purpose ends? | Access expires per record lifecycle |
| Recipients | Which service or partner needs which field? | Carrier does not receive internal risk score |
| Copy count | Is it being duplicated across logs, caches, and exports? | Do not put addresses into events broadcast to all consumers |
| Linkability | Do identifiers enable cross-purpose joining? | Separate references per tenant and purpose |

Lower granularity can still identify someone when combined. A very small geographic area, rare timestamp, and specialty product together may correspond to a single person. Evaluate the dataset as a whole, not just individual fields in isolation.

## 5. Treating data as part of invariants

Illustrative invariants for an order system:

```text
Input data
  contains only fields permitted for the current command.

Returned data
  is the intersection of task need, current permissions,
  object scope, and record state.

Condition evidence
  must come from a trusted source, match the subject,
  match the purpose, and still be valid.

Duplicate-prevention evidence
  must persist sufficiently to uphold defined business commitments.

End of purpose
  does not automatically open permission for another purpose.
```

For example, a refund workflow needs to know what was collected, who approved, and what has been refunded. Reducing data must not allow total refunds to exceed total collected or break the “requester cannot self-approve” rule.

If requester and approver references must be kept to enforce separation of duties, that is a concrete business requirement. You can restrict storage location, readers, and display detail instead of deleting references and breaking the rule.

Similarly, replacing a trusted verification result with a client-sent boolean is a loss of control, not safe minimization.

## 6. Constraining input data and preventing mass assignment

### 6.1. An API should not accept an entire entity

Suppose a delivery-method selection command accepts an overly broad payload:

```json
{
  "orderId": "order-340",
  "customerId": "customer-17",
  "customerProfile": {
    "birthDate": "1996-01-01",
    "identityDocumentRef": "document-raw-09"
  },
  "shippingAddressRef": "address-21",
  "deliveryOption": "STANDARD",
  "totalPriceMinor": 1,
  "approved": true,
  "riskScore": 0
}
```

This flow has at least two problems: it carries unnecessary data and creates opportunities to bind internal attributes the sender must not modify.

A more appropriate command might be:

```json
{
  "shippingAddressRef": "address-21",
  "deliveryOption": "STANDARD",
  "expectedOrderVersion": 7
}
```

Order ID comes from the route; actor and tenant come from the authenticated context. The server must still verify that the referenced address belongs to the permitted scope, the order is in a modifiable state, and delivery fees are computed accurately.

Using a reference does not automatically make data safe. If the sender picks another customer's `address-21` and the server omits authorization checks, the flow can still expose or misuse that address.

### 6.2. Explicitly allowlisting fields

- Use dedicated commands for each business action.
- Map only allowed fields; never bind requests directly to persistence entities.
- Define how unknown fields are handled; for sensitive commands, reject them to detect property injection.
- Check field-level authorization for conditional fields.
- Do not log raw bodies for “easy debugging” after deliberately excluding fields from the model.
- Inspect nested objects, arrays, file attachments, and free-text fields.

OWASP API3 covers both exposing unauthorized readable properties and modifying sensitive properties via mass assignment. Its recommendation to explicitly select readable or updatable properties aligns directly with small commands and responses. See [API3:2023 — Broken Object Property Level Authorization](https://api-security.owasp.org/editions/2023/en/0xa3-broken-object-property-level-authorization/).

A small DTO does not automatically make the serializer reject unknown fields. Actual configuration or validation is required at the request decoding layer and must be verified at the HTTP level.

### 6.3. Progressive collection

There is no need to demand every piece of data upon account creation. Addresses can be collected at delivery selection, or an attribute verified when the user actually uses a feature requiring it.

If a user chooses pickup at a fixed location, the system should review whether a home address serves any purpose in this flow. Do not keep fields mandatory simply because an old form had them.

Notes fields also need clear guidance. If a system routinely receives ID numbers or health details in unrelated notes, fix how questions are asked and processed; do not merely hide them on the final screen.

## 7. Returning data via task-specific projections

### 7.1. Do not return entities and rely on the frontend to hide fields

A support endpoint checking order progress does not need the same response as a customer's address-management page or a shipping console.

A dedicated projection can be defined:

```java
import java.time.LocalDate;
import java.util.UUID;

public record OrderSupportSummary(
        UUID orderId,
        String status,
        LocalDate estimatedDeliveryDate) {
}
```

This record uses Java 17 syntax. It illustrates a three-field contract for viewing progress, without address, phone number, or payment data.

Adding a sensitive attribute to the underlying entity should not automatically surface it in this API. Explicit projections reduce coupling to storage schemas.

### 7.2. Combining projections with object scope

An illustrative query for an agent assigned to a case:

```sql
SELECT o.id AS order_id,
       o.status,
       o.estimated_delivery_date
FROM orders o
JOIN support_case c
  ON c.tenant_id = o.tenant_id
 AND c.order_id = o.id
WHERE o.tenant_id = :tenant_id
  AND o.id = :order_id
  AND c.id = :case_id
  AND c.assigned_agent_id = :agent_id
  AND c.state = 'OPEN';
```

The tenant and agent parameters must come from trusted context. Case assignment is server-controlled data; clients cannot assign themselves as handlers just to read an order.

The query selects exact required fields and fetches only the object belonging to the assigned case. It does not replace checking whether the employee account is active and still authorized for this feature.

An orchestration skeleton in **Java pseudocode**:

```java
OrderSupportSummary readSupportSummary(
        AuthenticatedAgent agent,
        UUID caseId,
        UUID orderId) {

    authorization.requireCurrentPermission(
            agent, "READ_ASSIGNED_ORDER_SUMMARY");

    return database.readOnlyTransaction(tx -> {
        SummaryRow row = tx.findAssignedOpenCaseSummary(
                agent.tenantId(),
                agent.id(),
                caseId,
                orderId
        ).orElseThrow(ResourceNotAvailableException::new);

        return new OrderSupportSummary(
                row.orderId(),
                row.status(),
                row.estimatedDeliveryDate());
    });
}
```

The repository and exception types in this skeleton must be implemented per application. Error contracts must avoid disclosing whether an object exists in another tenant.

If a task genuinely needs the full address, use a separate action and projection with matching authorization conditions. Do not add a client-selectable `includeSensitive=true` parameter to an existing endpoint and treat that as sufficient control.

### 7.3. Caches also need scope and current permissions

Caching a response authorized for agent A and returning it to agent B is a leak path even if the original query was correct.

Determine:

- Whether source data or viewer-dependent responses are being cached.
- Whether cache keys reflect tenant, projection type, and result-affecting conditions.
- How current permissions are checked before returning data.
- Whether closing a case, reassigning, or expiring access invalidates the old read path.
- Whether cache headers and proxy layers align with the privacy of the response.

Including the actor in the cache key does not solve the case where that actor just had permissions revoked. Never use a stale response as a perpetual authorization decision.

## 8. Using verification results instead of source profiles when possible

### 8.1. Replace “who is this person?” with the necessary question

A feature whose policy requires buyers to meet an age threshold may only need the result “meets threshold under this policy,” without every service holding birth dates and document images.

An illustrative assertion:

```json
{
  "assertion_id": "assertion-260",
  "subject_ref": "subject-ref-18",
  "tenant_id": "tenant-03",
  "audience": "restricted-product-ordering",
  "purpose": "CHECK_PRODUCT_ELIGIBILITY",
  "attribute": "AGE_AT_LEAST_REQUIRED_THRESHOLD",
  "result": true,
  "policy_version": "eligibility-v2",
  "issued_at": "2026-11-22T08:00:00Z",
  "expires_at": "2026-11-22T08:15:00Z",
  "issuer": "trusted-verification-service"
}
```

This is an illustrative data model, not a self-authenticating token. A JSON payload naming a trusted issuer does not prove who issued it. The server must retrieve results over an authenticated channel or verify assertion protection mechanisms per the designed protocol.

### 8.2. Less data still requires tight binding

The assertion consumer must check:

- Issuer and integrity.
- Whether the subject matches the actor performing the operation.
- Whether tenant, audience, and purpose match.
- Whether the verified policy and threshold fit the current decision.
- Validity window and revocation mechanism if required by protocol.
- Whether the assertion is reusable or bound to a single specific operation.

Do not accept `eligible=true` from a client and skip checks. Do not use an age-eligibility result to allow price tampering or self-approving orders. Where other rules require ownership, state order, or limits, those checks must still be enforced.

The verification service may still need original data in its own workflow. That place must be analyzed as a separate processing scope; moving data to another service does not eliminate the need for minimization.

### 8.3. A boolean can still be sensitive

Verification outcomes, risk flags, or group membership states can reveal significant information. Do not expose them on a public endpoint merely because they are shorter than the full source profile.

An API that allows probing subject IDs in bulk and returns “eligible/not eligible” can become an information-harvesting oracle. Object permissions, purpose scope, query rate controls, and proper error contracts are required.

## 9. Preventing data spread through events, logs, and telemetry

### 9.1. Domain events should not be full-entity snapshots

An `order.approved` event usually does not need to carry the full customer profile, address, payment details, and internal notes.

A more minimal model for consumers that genuinely need to know about the state transition:

```json
{
  "schema_version": 1,
  "event_id": "event-820",
  "event_type": "order.approved",
  "tenant_id": "tenant-03",
  "order_ref": "order-ref-340",
  "operation_id": "operation-73",
  "state_before": "PENDING_APPROVAL",
  "state_after": "APPROVED",
  "occurred_at": "2026-11-22T08:05:00Z",
  "policy_version": "approval-policy-v5"
}
```

Events can still constitute personal data via `order_ref`. Consumers and topic readers do not automatically have permission to join it with customer profiles.

If a delivery consumer needs the address, it can fetch a delivery projection via a separate API after checking current permissions and state. A reference in an event is not an access grant. This avoids broadcasting addresses to every consumer, though it introduces a dependency on the source service requiring clear retries and error handling.

If delivery data must be placed directly in a message, exact recipients, fields, retention, and copies must be constrained. Do not treat everything on a message bus as internal and therefore freely usable.

### 9.2. Outboxes and dead-letter queues are also data stores

An outbox ties events to a committed transaction; it does not automatically make payloads minimal. An outbox storing entire entities is still a sensitive replica.

Similarly, payloads filtered at the consumer may remain intact in the broker or dead-letter queue. Strip unnecessary parts before storing or publishing. Set permissions, retention, and deletion procedures for outboxes, retry queues, and dead-letter queues alike.

Replaying old events after a purpose has ended must not automatically grant permission to re-fetch data. Consumers must handle “no longer permitted to fetch” states rather than opening a special access path to force replays through.

### 9.3. Logs must suffice for investigation without recording all data

A decision log may include actor ref, object ref, action, outcome, reason code, timestamp, and policy version. When needing to know which field was rejected, you can usually log the field name or validation code without logging the raw value.

OWASP recommends avoiding direct logging of data such as access tokens, passwords, secret keys, and sensitive payment data. See [Logging Cheat Sheet — Data to exclude](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#data-to-exclude).

In the design here, also audit:

- Middleware that logs request and response bodies.
- Exceptions containing entities or payloads.
- Auto-generated `toString()` methods on objects holding sensitive data.
- Trace attributes, APM, and session replay.
- URLs, query strings, and attachment filenames.
- Metric labels and error messages sent to external tools.

If birth dates were removed from the database yet middleware still logs raw requests, the retention-reduction goal is unmet. Sampling reduces copy volume but does not replace deciding which fields are permitted to be logged.

## 10. Retention by lifecycle rather than a single global TTL

### 10.1. Each data type has its own lifecycle

| Data type | Event triggering need review | Potentially appropriate handling |
| --- | --- | --- |
| Delivery data | Delivery completed and defined operational need ended | Restrict access, delete, or reduce granularity per policy |
| Support records | Case closed, follow-up window ended | Revoke ordinary read permissions |
| Source verification evidence | Verification process completed | Keep at accountable store or discard per dedicated purpose |
| Verification assertions | Expired or revoked | Do not use for new decisions |
| Security logs | Defined investigation window ended | Delete or aggregate per policy |
| Idempotency records | Retry commitment and duplicate-prevention need ended | Keep parts needed for invariants or delete per workflow |
| Export files | Job and download window expired | Revoke accessibility and handle stored artifacts |

Rows do not default to the same period. Data sufficient for shipping may no longer be needed when running aggregate reports. Conversely, a transaction reference may still be needed for reconciliation even when the address is no longer needed in that service.

### 10.2. Data state model

An illustrative technical state machine:

```mermaid
stateDiagram-v2
    [*] --> ACTIVE: Purpose currently in effect
    ACTIVE --> RESTRICTED: Ordinary usage rights end
    RESTRICTED --> PURGE_PENDING: Eligible for deletion processing
    PURGE_PENDING --> PURGED: In-scope destinations confirmed
    RESTRICTED --> RETENTION_EXCEPTION: Approved exception
    RETENTION_EXCEPTION --> PURGE_PENDING: Exception expires
    PURGED --> [*]
```

`RESTRICTED` does not mean data may continue serving every feature. `RETENTION_EXCEPTION` requires reason, scope, approver, access permissions, and review date; do not use it as a default indefinite retention state.

`PURGED` must reflect actual completion scope. If only the primary record was deleted while exports, indexes, or retry messages still hold copies, completion cannot be reported across all those destinations.

## 11. Coordinating transactions with deletion tasks and in-flight work

Suppose a profile export job was created while a case was open, and then the case closed before the job ran. If the job only trusts permissions from enqueue time, it may produce a file containing data after the purpose ended.

A handling flow may look like:

1. A transaction marks the purpose inactive or increments the processing permission version.
2. Ordinary read access is invalidated and required cleanup tasks are written to the outbox.
3. Workers pick up tasks and check current version, status, and scope before reading data.
4. Each deletion or restriction target is processed with safely retryable operations.
5. Per-target outcomes are recorded, failures retried, and completion marked only once defined criteria are met.

A canceled flag in a job table does not automatically retract data a worker has already read. For sensitive operations, explicitly identify which read or issuance points must re-check permissions, with appropriate synchronization or versioning at those points.

Data already sent to an external recipient cannot be retracted by a local transaction alone. Track recipients and processes for copies within scope of responsibility rather than claiming a rollback deleted everything everywhere.

Deletion operations must not keep database transactions open across network calls to multiple systems. Use durable progress state, idempotency, and reconciliation to complete per target.

### 11.1. Backups and restores also belong to the lifecycle

A backup may not allow immediate row-level deletion. The design must track which backups hold data, who may restore them, how long backups are kept before disposal, and how deletion or restriction decisions are re-applied before restored data serves traffic.

Do not simply restore a database and let old workers replay events containing removed data. Check states, versions, and relevant processing lists during restoration.

## 12. Keeping enough evidence for idempotency and invariants

### 12.1. Do not delete unique keys and recreate past effects

A rewards system may need to prevent the same qualifying event from receiving a reward twice. If the entire ledger and duplicate-prevention trail are deleted immediately when a user closes an account, old requests or messages could be processed as new.

Instead of keeping the entire user profile, define a minimal record containing:

- Tenant scope and benefit type.
- Reference to the qualifying event or business key.
- Operation or committed effect result.
- Processing state and timestamp needed for duplicate-prevention commitments.
- Rule version and truly necessary related evidence.

These references can still relate to an individual, so they need protection and a retention policy. “Needed for deduplication” does not mean keeping every payload field forever.

### 12.2. Fingerprints must be minimal yet distinguish meaning

Command fingerprints must include fields that alter the business effect. Omitting quantity or destination just to shrink the fingerprint can cause different payloads to be mistaken for identical retries.

Conversely, there is no need to store raw bodies or source data that do not participate in the command. Normalized representations and appropriate keyed hashing can be used when inputs risk being probed. Manage normalization and key versions so retries still within commitment are not treated as new operations due to calculation changes.

Idempotency does not replace current permissions. On replay, verify whether the actor is still allowed to receive the result, then return an appropriate projection. Storing a business result reference instead of a full response containing addresses reduces data in the idempotency cache.

If byte-exact replay is required, analyze what old responses contain, who may read them, and for how long. Never automatically prioritize stale cache hits over revoking read access to sensitive fields.

## 13. Masking, pseudonymization, and aggregated data: use within limits

### 13.1. Mask where you protect

Displaying a phone number as `***1234` may fit a confirmation task, yet fails the goal if the response still includes `fullPhone`.

Masking must happen before data crosses a boundary where the recipient lacks permission to see the original value. Also inspect secondary fields, metadata, validation errors, exports, and raw file download paths.

A masked value can still identify someone when combined with name, region, or rare orders. Do not treat “masked” as a universal safe classification for all recipients.

### 13.2. Scoped references reduce unnecessary linkage

In an anti-abuse analytics system, it may be necessary to link a subject's behavior within a single campaign without joining all activity across the entire product.

A conceptual model:

```text
scoped_ref = HMAC(
    managed_scope_key,
    canonical(tenant, purpose, analysis_period, subject_id)
)
```

The canonical representation must avoid ambiguity between components. Keys are managed by the system; purpose and scope parameters must not be freely altered per client request.

This design produces scoped references; it does not prove the data is anonymous. Anyone holding auxiliary data or access to the mapping source can still link records. W3C also highlights indirect identification and linkability with other information when assessing de-identified data. See [Privacy Principles — De-identified Data](https://www.w3.org/TR/privacy-principles/#de-identified-data).

Do not use plain hashes of emails or phone numbers as proof of anonymization: input spaces can be guessed. HMAC also does not eliminate other signals such as rare histories or granular locations.

Rotating references too early can cause detectors to lose the ability to link behavior within the protection window. Using permanently stable references makes the linkage scope too broad. Choose rotation cycles and linking mechanisms per specific need, separated from mandatory deduplication keys when needed.

Do not use a truncated string as an absolute unique key without considering collisions and handling. The convenience of a short reference does not replace authoritative business identifiers.

### 13.3. Aggregation does not automatically prevent inference

A report stating “one person bought product X in region Y at time Z” comes close to exposing an individual record even without names.

Risk can be reduced by:

- Merging groups that are too small or suppressing their results.
- Reducing unnecessary time, location, or attribute granularity.
- Restricting the ability to issue multiple overlapping queries to infer individuals.
- Sharing required aggregate figures instead of exporting the underlying record set.
- Checking auxiliary data the recipient already possesses.

A group-size threshold is only one partial control; it does not guarantee anonymity across all combinations and recipients.

## 14. Tracking copies and export permissions

A change in the primary table is not enough to complete a data change. Map every place the same value can travel:

```mermaid
flowchart LR
    A["Field-restricted command"] --> B["Business service"]
    B --> C["Purpose-scoped source store"]
    B --> D["Payload-restricted event"]
    B --> E["Decision log"]
    C --> F["Authorized projection"]
    F --> G["Permitted client or task"]
    D --> H["Properly scoped consumer"]
    C -. "Separate lifecycle" .-> I["Backup and restore"]
    G -. "Copy tracking" .-> J["Time-limited export file"]
```

Key questions:

- Are there caches, search indexes, data warehouses, or temporary files?
- Do consumers store copies longer than the source?
- Do support, monitoring, or external integration tools receive raw payloads?
- Who is permitted to download exports, and do download links remain valid after permission revocation?
- Do copies have owners, expiration dates, and reconciliation mechanisms?

A time-limited download URL can still be shared before expiration. If current permissions must be checked on every download, use a serving mechanism that meets that requirement; do not assume a signed URL can always be revoked immediately.

Export jobs should store controlled criteria and scope rather than an entire large profile. Before generating and releasing the file, check permissions, purpose, and allowed fields at the respective times.

Do not restrict fields in regular APIs while leaving CSV endpoints or GraphQL resolvers returning full entities. Recipients can switch to the less controlled path to obtain the same data.

## 15. An illustrative timeline

Consider a customer buying goods for home delivery who later needs help checking progress:

| Time | Business event | Data rule |
| --- | --- | --- |
| Account creation | Customer has not chosen to buy | Do not require an address just in case |
| Selecting home delivery | Delivery address needed | Collect or choose the right address; verify reference permissions |
| Order confirmation | Order committed | Emit appropriate event; do not broadcast full customer profile |
| Opening support case | Assigned agent checks progress | Projection has only order ID, status, and estimated delivery date |
| Addressing an address issue | Task introduces a different need | Grant appropriate action permission without automatically opening full profile |
| Closing case | Ordinary support work ends | Case-based permission no longer valid for subsequent reads |
| Old export job starts running | Permissions at enqueue time are stale | Re-check; do not export merely because job was created earlier |
| Delivery data retention need ends at a service | Data lifecycle transitions state | Handle per policy; track related copies |
| Client replays an old operation | Must determine whether effect occurred | Preserve deduplication while applying current read permissions |

If an order has a dispute requiring certain evidence to be retained, the workflow must specify the exact dataset, authority, and duration of the exception. Do not retain the entire profile merely because one part of the information is still needed.

The timeline also shows that the same subject can hold different permissions at each step. Viewing an address once does not turn into permission to view addresses across all future tasks.

## 16. Logic abuse test matrix for data handling

Tests should observe actual data crossing boundaries: HTTP responses, queries, events, logs, caches, and export files. Checking only that the UI hides fields is insufficient.

| Scenario | Result to verify |
| --- | --- |
| Adding `approved`, `riskScore`, or `totalPriceMinor` to disallowed command | Does not alter price, privileges, or state via mass assignment |
| Injecting sensitive fields into nested objects | Explicit field policy enforced at every controlled level |
| Using another user's address ref | Denied by object authorization; address is not used |
| Changing tenant ID or actor ID in payload | Does not alter scope derived from authenticated context |
| Employee reading an order outside assigned case | Returns no order summary or secondary details |
| Client sending investigation purpose | Does not unlock sensitive projection without authorization and work evidence |
| Case just closed or reassigned | Subsequent reads check current conditions |
| GraphQL request adding sensitive field | Cannot fetch field simply because parent object is readable |
| Downloading CSV or export of same object | Applies matching scope and fields; does not revert to full entity |
| New sensitive attribute added to entity | Existing projection response does not automatically include it |
| Response masks a field | Original value does not appear in other fields, metadata, or secondary downloads |
| Client-forged assertion | Not treated as trusted verification result |
| Validly signed assertion with wrong subject, tenant, or audience | Not applied to current operation |
| Expired assertion or mismatched policy | Cannot bypass condition |
| Valid eligibility result on wrong order state | State machine still rejects command |
| Sending token or sensitive data triggering validation error | Logs and error tracking do not contain raw values outside policy |
| Body-logging middleware enabled | Does not push raw payload past restricted boundaries |
| Direct inspection of outbox or dead-letter queue | Contains only permitted payloads with permissions and lifecycle |
| Replaying old event after purpose ends | Does not grant read access or restore old data |
| Export worker runs after permission revoked | Does not release file based on stale permissions |
| Deletion workflow fails on one target | Does not report full-scope completion; retries exact missing target |
| Deletion task delivered multiple times | Does not corrupt balances, invariants, or other records |
| Deleting profile then replaying old reward message | Does not issue same benefit again within deduplication commitment |
| Idempotency replay after losing field read permission | Does not return stale sensitive response just because cache exists |
| Rotating keys or fingerprint versions | Retries within commitment are not mistaken for new operations |
| Same subject appears in two tenants | Does not enable cross-joining outside permitted scope |
| Report has overly small groups or overlapping queries | Defined inference controls enforced; not assumed safe due to missing names |
| Restoring old backup | Lifecycle decisions re-applied before serving data |
| Retention exception expires | Review and follow-up workflow enforced rather than defaulting to indefinite keep |
| Less data causes missing approval evidence | Changes that break separation-of-duties checks are not deployed |

For log or event tests, use synthetic values with distinct markers to detect where they are copied. Real personal data is not needed to prove a payload is written to multiple destinations.

Concurrency tests must create controlled scenarios among case closure, data reads, and job execution. Define which point determines active authorization to evaluate outcomes; do not make an absolute revocation promise the architecture cannot enforce.

Beyond checking for the absence of excess data, run positive tests: assigned users can still complete tasks, transactions still reconcile, and duplicate requests still do not trigger a second effect.

## 17. Implementing a verifiable minimization change

A suitable roadmap for an active system:

1. **Pick one flow:** write down its purpose, decisions, and invariants that must not be broken.
2. **Map the data:** document sources, recipients, copies, retention periods, and owners.
3. **Design smaller contracts:** task-specific commands, projections, assertions, and events.
4. **Enforce on the server:** check fields, objects, tenant, state, and current permissions.
5. **Handle compatibility:** migrate consumers and clients; do not keep legacy full-entity endpoints indefinitely.
6. **Review existing data:** handle excess copies per plan rather than merely stopping new ones.
7. **Measure and operate:** track both exposure reduction and preservation of business rules.

Useful metrics include:

| Group | Example |
| --- | --- |
| Collection scope | Count of fields lacking clear purpose in each command |
| Transmission scope | Count of recipients and fields per event type |
| Accessibility | Count of detailed data read paths; expired case-based permissions |
| Retention | Overdue records, stuck deletion jobs, unconfirmed targets |
| Copies | Unproperly expired exports; indexes or queues holding stale payloads |
| Business correctness | Valid retry rate, duplicate detection, reconciliation, and approvals |
| Task experience | Cases needing supplemental data requests, handling time, and errors from missing data |

Reducing field counts does not automatically equate to proportional risk reduction: one original document field can be far more sensitive than many status fields. Consider content, recipient count, duration, and linkability.

When proposing new data, proposers must state which decision improves and why existing data is insufficient. If nobody uses a field anymore, review both collection and historical copies instead of only removing it from the UI.

## 18. Design mistakes to avoid

- Collecting an entire profile upfront just to avoid designing multi-step forms.
- Using the same entity for requests, responses, events, and logs.
- Letting clients declare purposes or permission flags to read extra data.
- Masking only in the UI while keeping raw values in the response.
- Treating encryption, hashing, or random references as justification to retain all data.
- Deleting duplicate-prevention evidence while promising the same effect cannot happen twice.
- Caching sensitive responses and ignoring current permissions on replay.
- Using one TTL across source profiles, assertions, logs, and ledgers without considering purpose.
- Declaring deletion complete after handling only the primary database.
- Restoring backups or replaying events in a way that brings out-of-purpose data back into service.
- Using fraud prevention as justification for unlimited collection and linkage.
- Stripping data to the point where authorization, approvals, or reconciliation can no longer be enforced.

A design meets its goal when it can explain for every piece of data: **which decision needs it, who may use it within what scope, why this granularity is enough, when the need ends, and what minimal evidence remains required to uphold business rules**.
