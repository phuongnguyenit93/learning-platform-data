# Testing export, correction, and deletion

> **Chapter:** Testing and Verification  
> **Module:** `SECURITY_DATA_PROTECTION_PRIVACY` — protecting privacy throughout the entire personal data lifecycle: purpose specification, collection reduction, transparency notices, exercising data subject rights; implementing Privacy by Design in sharing, retention, deletion, and privacy impact assessments.

## 1. Learning objectives

After this lesson, learners will be able to:

1. Distinguish **export** (data extraction/provision), **correction** (rectification), and **deletion** (erasure) from related legal rights or workflows.
2. Build a **test matrix from an individual's request to every place data resides**, including business services, caches, search indexes, logs, data warehouses, replicas, and vendors.
3. Write test cases for **requester verification, subject-scoped authorization, data scope, integrity, and delivery channel security**.
4. Verify that corrections **are not overwritten by stale data** via events, batches, sync, and replays.
5. Test deletion or processing restriction across **success, partial failure, network loss, retries, backup/restore, and justified retention exceptions**.
6. Verify outcomes using **structured evidence and verification metrics**, rather than relying solely on HTTP `200` or a UI "success" toast.
7. Connect testing to Privacy by Design, purpose limitation, retention limits, individual rights, processor governance, and privacy impact assessments.

## 2. From privacy requirements to technical criteria

A data subject may request to know what data is processed, receive a copy, correct inaccurate information, or delete data within permitted scope. In product engineering, there are typically three flow groups to test:

| Flow | Core question | Outcomes to verify |
|---|---|---|
| **Export** | "Can the right in-scope data be received securely?" | File/API reflects accurate scope and version without leaking others; download is protected and time-limited |
| **Correction** | "Has inaccurate information been updated everywhere required?" | System of record is accurate; relevant replicas update/overwrite controllably; stale values do not return |
| **Deletion** | "Has data requiring deletion been erased or stopped from use as required?" | Originals, copies, and recipients handled within obligations; exceptions and pending items recorded |

Legal terms must be distinguished:

- **Right of access and receiving a data copy** is not necessarily identical to **right to data portability**. Required data categories, formats, conditions, and recipients may vary by regulation.
- **Data correction** does not always permit "overwriting every historical event." Certain records must preserve history while recording amending details.
- **Data deletion** is not necessarily an unconditional right for every record. Retention obligations or valid exceptions may exist; retained parts must be classified, purpose-restricted, and protected.
- **Logging out, uninstalling an app, or clearing local cache** is not equivalent to requesting data deletion from backends and processors.

**Do not apply a single list of deadlines, formats, or exceptions across all countries.** When designing tests, derive conditions, response deadlines, applicable subjects, and obligation scopes from laws, policies, and contracts governing each operation.

## 3. Principle: test full-lifecycle outcomes

An API can return `200 OK` even though the actual job is still running or one service failed to delete data. A screen can show the new phone number while notification emails still pull the old number from cache. An export file can contain someone else's data due to flawed object authorization.

Therefore, never write only a test like this:

```python
# Anti-pattern: checking HTTP status alone is insufficient.
response = client.delete("/privacy/subjects/test-user-1")
assert response.status_code == 200
```

This test does not prove:

- Who submitted the request and whether they hold authority for that subject?
- Whether the request was classified, approved, and scoped properly?
- Whether the source DB, replicas, events, files, search indexes, and partners received the change?
- Whether partial errors, retries, or old-event replays recreated data?
- Which parts were retained on a valid basis, and which parts must be blocked from further use?
- What evidence proves the actual result and at what timestamp?

**Testing goal:** starting from an authorized action, verify the expected state **at every data location**, including valid limits and non-resurrection.

## 4. Prerequisites: data map and ownership

Before writing tests, inventory every place data can traverse.

| Location | Examples | Export | Correction | Deletion |
|---|---|---|---|---|
| **System of record** | Account, CRM, Order, Support | Extract per permitted scope | Controlled update or amending note | Delete/restrict/retain with basis |
| **Consuming services / read models** | Shipping profile, support cache | Usually via aggregator or approved scope | Receive update events | Delete/hide/restrict per policy |
| **Data lake / warehouse / BI** | Events, customer segments, reports | Only sources defined in scope | Update identifying data when needed | Delete, reduce granularity, or evaluate true anonymization |
| **Search index / cache** | Customer search, profile cache, CDN | Not necessarily an independent export source | Invalidate/reindex | Delete keys/docs; prevent regeneration |
| **File / object storage** | Images, contracts, attachments | Issue secure copy | Replace version/update metadata | Delete objects and versions within feasible/required scope |
| **Logs / audit trail** | Access audits, security logs | Assess whether log types fall in disclosure scope | Never edit in ways destroying evidence integrity | Appropriate retention/exceptions; de-identify where possible |
| **Message broker / DLQ** | Profile events, retry queues | Do not emit full internal payloads by default | Block stale replays from overwriting | Block replays from "resurrecting" data |
| **Processors / partners** | Email, analytics, support, fulfillment | Per roles and obligations | Coordinate notice/updates when needed | Coordinate deletion/restriction and collect results |
| **Backups / snapshots** | DB backups, periodic archives | Not used as ordinary export path | Restore plan avoids overwriting newer state | Purge schedule, isolation, and anti-resurrection controls |

**Data lineage** must show where data originates, where it transforms, where it is copied, who owns it, and what retention applies. Without a map, tests usually check only where developers expect data to be, missing where it actually lives.

### 4.1. Processing scope matrix

For each field or data category, document:

- **Data category:** email, phone number, address, photos, notes, payment info, sensitive data.
- **Source owner:** service holding the system of record and how the subject is verified.
- **Derived copies:** caches, events, indexes, analytics models, and processors.
- **Purpose / legal basis:** processing purpose and conditions; exceptions when rights are exercised.
- **Action contract:** how export/correction/deletion applies at each location.
- **Consistency model:** synchronous or asynchronous, completion milestones, and retries.
- **Evidence:** query results, partner confirmations, minimized audit events, or job status.
- **Owner and SLA:** who handles failures, internal deadlines, and re-evaluation milestones.

To avoid recording personal data details in test documentation, use field names, schemas, secret-free references, and synthetic fixtures.

## 5. Start with a request state model

Export, correction, and deletion flows may require identity verification, exception review, approvals, or asynchronous execution. Tests need **meaningful** states rather than bare HTTP codes.

A reference model:

```mermaid
stateDiagram-v2
    [*] --> Received
    Received --> IdentityVerification
    IdentityVerification --> Rejected: Unverified / insufficient authority
    IdentityVerification --> Scoped: Eligible for intake
    Scoped --> InProgress: Scope & basis determined
    InProgress --> PartiallyCompleted: Service or partner unresponsive
    PartiallyCompleted --> InProgress: Retry / exception handling
    InProgress --> Completed: All in-scope tasks verified
    InProgress --> ExceptionRecorded: Portion retained with basis
    ExceptionRecorded --> Completed: Appropriate result recorded and communicated
    Received --> Cancelled: Request cancelled where permitted
    Rejected --> [*]
    Cancelled --> [*]
    Completed --> [*]
```

**Note:** this is an internal example, not a mandatory statutory state list. A request may need to inform the user about what was handled, what remains retained, and why at an appropriate level; never collapse every outcome into "success."

### 5.1. End-to-end invariants

Regardless of request type:

1. Requesters are **verified commensurate with risk** and hold authority for the right subject.
2. Nobody can access/edit/delete another person's data by swapping IDs in URLs or bodies.
3. Purpose, scope, and processing exceptions are determined and controllably recorded.
4. `requestId` and proper idempotency keys handle retries without duplicating exports or losing traces.
5. Audits record progress, decisions, and outcomes **without copying personal payloads**.
6. Exported data or evidence is delivered only to authorized persons, never exposed via public links, logs, or notifications.
7. The system never declares "completed" while mandatory tasks remain unverified.

## 6. Testing export: right person, right data, right scope

Exports typically combine: verify subject → gather data across services → normalize → filter/redact content → package → grant download access → expire and clean up files.

### 6.1. Distinguishing three verification layers

**Layer 1 — Request authority and scope:** does the requester have authority? Which data falls in scope, including account-linked details, derived data, and applicable limits?

**Layer 2 — Accuracy and usability:** is data complete/accurate within scope, right version, duplicate-free, missing no required fields, with clear timezones/formats?

**Layer 3 — Delivery security:** are files stored, transmitted, downloaded, and expired securely? Are links individually scoped, auth-gated, or short-lived signed per design? Can another subject download across tenants or guess URLs?

### 6.2. Sample export contract

```http
POST /v1/privacy/requests
Authorization: Bearer <authorized-user-token>
Content-Type: application/json
Idempotency-Key: demo-export-req-0001

{
  "type": "export",
  "scope": ["account", "orders", "support"]
}
```

Illustrative response:

```json
{
  "requestId": "prq_demo_001",
  "type": "export",
  "status": "received",
  "createdAt": "2026-11-30T04:00:00Z"
}
```

After processing, an authorized user may receive a protected **download reference**:

```json
{
  "requestId": "prq_demo_001",
  "status": "completed",
  "artifact": {
    "format": "json",
    "downloadReference": "dl_demo_009",
    "expiresAt": "2026-12-01T04:00:00Z"
  }
}
```

`downloadReference` is an illustrative reference, not an actual public URL. The file-retrieval endpoint must **re-verify identity and authority** or use time-limited, strictly scoped download tokens protected against leakage per design.

### 6.3. Export test case matrix

| Test case | Expected outcome |
|---|---|
| Subject A requests A's own data | Export contains exact items within decided scope |
| A changes `subjectId` to B | Rejected; creates no job, file, or disclosure of B's existence contrary to policy |
| Support staff without export rights | Denied even if able to read profiles in UI |
| Data spans Account, Order, Support | Export includes in-scope data groups without omitting services |
| One service temporarily fails | Job stays incomplete/partial; never releases an incomplete file labeled "complete" |
| Record updates during export | Applies consistent snapshot or "as-of" policy; records data timestamp |
| Third-party data inside conversations/tickets | Handled per disclosure rules protecting others' rights |
| Data has Unicode, newlines, leading zeros, timezones | Formatting preserves semantics; no corruption or truncation |
| Export to JSON/CSV/ZIP | Verify encoding, schema, filenames, special characters, and readability |
| Filenames or values contain `../` or control chars | No path traversal or extraction outside intended directory |
| CSV values starting with `=`, `+`, `-`, or `@` | Defend against CSV formula injection if opened in spreadsheets |
| Download URL expires or password/permission revoked | Follows security policy; no out-of-scope link reuse |
| Concurrent export requests | No mixing of files or metadata between users |
| Export removed past retention | File unreachable via endpoints/object store within controlled scope |
| Audits and notifications | No raw payloads, download tokens, or sensitive data in unprotected channels |

**Complete data does not mean "dumping every internal record."** Access/copy rights and portability rights can differ in scope. Tests must apply **approved scoping rules**, never assuming all audit logs, secret keys, third-party info, or internal inferences must be exported.

### 6.4. Reconciling file against source data

Create fixtures with three record groups:

- A has 2 orders and 1 support ticket.
- B has 1 order with a different ID.
- One of A's support tickets mentions B, governed by third-party data rules.

After exporting A:

1. Verify **2 orders + 1 ticket** permitted and all contract fields match.
2. Verify **none of B's private data** leaks via wrong joins.
3. Verify ordering, timestamps, currency units, Vietnamese/Unicode characters, and optional fields.
4. Download the actual file as A—not merely checking the job status JSON.
5. Delete the export per retention and verify it can no longer be downloaded.

When partial export is required, verify stripping disallowed parts **does not distort the meaning** of the remaining data.

## 7. Testing security during export generation and download

Exports can turn a tightly authorized datastore into a trivially shareable file. Therefore, test:

- **Authentication:** creation/download endpoints must reject unauthenticated callers or revoked sessions.
- **Object-level authorization:** changing `requestId` or `artifactId` cannot retrieve another user's file (**BOLA/IDOR**).
- **Least privilege:** aggregation workers can only read required sources and write to the designated file store.
- **Transport and storage:** transmitted over TLS; temporary storage and export files encrypted where appropriate; object store ACLs are private.
- **Link lifetime:** download tokens or presigned URLs have short TTLs, exact object scoping, and post-revocation handling matching architecture.
- **Filenames and Content-Disposition:** never put emails or ID numbers in filenames or URLs; prevent header/path injection.
- **CSV/Excel injection:** protect against user values interpreted as spreadsheet formulas without needlessly altering raw values in controlled JSON exports.
- **Archive safety:** ZIP archives contain no path-traversal entries, dangerous symlinks, or colliding names; enforce size limits.
- **Retention:** purge export files, temporary uploads, caches, thumbnails, and unneeded versions.
- **Logging:** never log full files or authorized download links; minimize information in notification emails.

If files are sent via email, assess risks of **misdirected recipients and long-term mail retention**, rather than assuming email is secure for every data category.

## 8. Testing correction: fixing accurately without breaking valid history

**Correction (rectification)** ensures active data is updated or supplemented when inaccurate within applicable scope and conditions. Distributed systems commonly have a **system of record**, read replicas, caches, search engines, analytics systems, and partners.

### 8.1. Example correction request

User A updates their contact phone number from an old test value to a new test value:

```http
PATCH /v1/account/contact
Authorization: Bearer <authorized-user-token>
Content-Type: application/json
If-Match: "profile-v7"

{
  "phone": "+84-000-111-222"
}
```

Values here are fake test-environment data. A proper response returns the new version:

```json
{
  "accountReference": "account_demo_A",
  "profileVersion": 8,
  "phone": "+84-000-111-222",
  "status": "updated"
}
```

`If-Match` illustrates **concurrency control**. If the profile was already updated from version 7 to 8, the server can reject the stale update with `412 Precondition Failed` or an appropriate error rather than overwriting newer data.

### 8.2. Layers to verify

| Location or behavior | What to check |
|---|---|
| Input validation | Types, formats, length, valid values; reject scripts or disallowed fields |
| Authority | A cannot alter B's phone; staff require matching operational permissions |
| Source of truth | New state and version persisted accurately; unrelated fields preserved |
| API/read model | API returns new value, not stale cache indefinitely |
| Search / cache / UI | Correct account invalidated/updated within expected window |
| Events / messages | Events carry version or metadata so consumers block out-of-order updates |
| Downstream processors | Active recipients are updated/notified where rules and tasks require |
| Logs / audits | Record timestamp, actor/flow, modified field, and outcome; omit full sensitive values where unneeded |
| Historical systems | Do not erase or rewrite mandatory immutable records; apply amendments per workflow |
| Derived data | Assess whether decisions, reports, or inferences based on wrong data need review |

### 8.3. Preventing stale value resurrection

Common bug scenario:

1. Profile A is updated from version 7 to version 8.
2. Event `ContactChanged(v8)` is processed.
3. A worker retries an older event `ContactChanged(v7)`.
4. Search index or CRM writes back the old phone number, causing partial correction failure.

Test that consumers reject stale events:

```python
# Pseudocode: illustrative material, not a full implementation.
def apply_contact_update(current, incoming):
    if incoming.version <= current.version:
        return current  # Ignore duplicate or out-of-order updates

    return current.with_updates(
        phone=incoming.phone,
        version=incoming.version
    )
```

**Real-world implementation conditions:** versions must come from a trusted source ordered per entity scope. Checking and writing must be **atomic**, such as a transaction or compare-and-swap; splitting them into two steps leaves a race condition that can still overwrite newer values. Also test duplicate deliveries, retries, consumer restarts, and backfills.

### 8.4. Do not confuse correction with arbitrary overwriting

For example, a shipping address used on a completed invoice or transaction may need to retain its **value at the time of occurrence** for evidentiary validity. Updating an account's current address should not necessarily rewrite all past invoices retroactively.

Tests must distinguish:

- **Current state:** accurate info for new operations.
- **Historical fact:** state recorded at transaction time, potentially requiring preservation with an explanatory note/amendment.
- **Derived copy:** replicated lookup data that must be updated if still used as current data.
- **Incorrect inference:** flawed predictions/assessments that may need impact review and adjustment rather than merely editing source fields.

Actual decisions follow purpose, regulations, rights, and processor responsibilities—not table names.

## 9. Testing deletion: more than deleting one database row

Deletion is difficult because data spreads across many places. Request outcomes may include **erasure**, **verifiable anonymization**, **processing restriction**, or **justified partial retention** per regulations and request scope.

### 9.1. Deletion orchestration flow

```mermaid
flowchart TD
    A["Intake deletion request"] --> B["Verify requester & scope"]
    B --> C{"Basis for partial retention?"}
    C -- "Yes" --> D["Segregate retained data; restrict purpose & access"]
    C -- "No" --> E["Identify records & copies to process"]
    D --> E
    E --> F["Issue request-ID commands to source, cache, index, analytics, partners"]
    F --> G["Collect results, idempotent retries, handle partial errors"]
    G --> H{"All in-scope tasks verified?"}
    H -- "No" --> I["Pending/Partial/Exception; continue processing"]
    I --> G
    H -- "Yes" --> J["Record minimal evidence and communicate outcome"]
    J --> K["Verify restore/replay does not resurrect data"]
```

**Never treat "emitted `DeleteRequested` event" as completion.** A consumer might be offline, dead-lettered, or copies may sit outside the event bus.

### 9.2. Mandatory test cases

| Scenario | Correct outcome to verify |
|---|---|
| Delete account spanning multiple services | Every store holds clear tasks, status, and matching outcomes |
| Duplicate request submitted | Idempotent; causes no inconsistent state or wrong deletions |
| Service temporarily unreachable | Explicit partial/pending state; bounded retries with owner |
| Slow consumer | Never reports completed prematurely; post-window reconciliation exists |
| Search index still holds document | Index deleted or invalidated at completion; old results stop appearing |
| Cache/CDN still holds data | Cache invalidated/purged within controlled scope |
| Old event replayed post-deletion | Deleted info is not recreated without basis |
| Backup restored | Workflow reapplies tombstones/current state before serving |
| Data retained under obligation | Not unlawfully erased; retained slice access/use restricted with documented reason |
| Data used in analytics | Evaluate linkability, erasure, or transformation in scope; never assume "anonymized" just from hashed IDs |
| Partner unresponsive | Do not claim partner completion; track confirmations/exceptions |
| Wrong target deleted | Identifiers prevent cross-person/account/tenant collisions; test collision cases |
| User wants to keep using service | Workflow separates service-essential/obligatory data; communicates consequences accurately |
| Logs or backups cannot erase immediately | Retention, access rights, handling plan, and exceptions documented; no overpromising |

### 9.3. Idempotency, tombstones, and ordering

Records can return post-deletion due to late events, old snapshots, or recurring sync jobs. A **tombstone** or versioned deletion state registry can block recreation.

Illustrative event example:

```json
{
  "eventType": "SubjectDeletionRequested",
  "eventId": "evt_demo_delete_3",
  "requestId": "prq_demo_delete_15",
  "subjectReference": "subject_demo_A",
  "deletionGeneration": 12,
  "requestedAt": "2026-11-30T04:00:00Z"
}
```

This is a **fake internal identifier**; in real systems, references and deletion requests themselves can still be personal data. Restrict event readers and retention. If identifying tombstones cannot be kept long-term after the purpose ends, choose limited reconciliation mechanisms, proper TTLs, and safe restore designs.

Invariants:

- Deletion handlers are **idempotent** for the same `requestId`.
- Once a newer deletion generation is confirmed, stale create/update events must not revive data.
- Each consumer logs verifiable completion outcomes, not just message receipt.
- Where exceptions apply, retained data serves **only remaining permitted purposes**, never flowing arbitrarily to marketing/analytics.
- Overall system status becomes "completed" only when approved criteria are met; otherwise report partial or exception.

### 9.4. Logical deletion, physical deletion, and crypto-erasure

- **Soft delete** sets a flag hiding rows from the UI. This is **not automatically data erasure**: the database still holds the record and other privileged actors can read it.
- **Hard delete** removes rows from primary storage, yet copies may survive in indexes, caches, WALs, replicas, backups, logs, and exports.
- **Crypto-erasure** destroys decryption keys so encrypted data becomes inaccessible under those keys. Effectiveness depends on **all remaining copies being encrypted** with no surviving keys or plaintext copies.
- **Anonymization** requires assessing re-identification risk across data sources and recipients; hashing emails or keeping stable IDs often remains linkable to individuals.

Tests must state **precisely what was proven**. Never declare "permanently wiped every byte from all storage media" merely because a SQL query returned 0 rows.

## 10. Backups, restores, and non-directly-accessible copies

Backups serve availability and recovery; they are also a risk source because they preserve data states **prior to** correction or deletion.

### 10.1. Four minimum tests

1. **Export after restore:** the system does not re-export erased profiles after restoring older data.
2. **Correction after restore:** source of truth and read models do not revert to inaccurate values, or are resynced before opening access.
3. **Deletion after restore:** reapply deletion/tombstone states or equivalent mechanisms before serving; never expose resurrected records to users.
4. **Backup expiration:** backups and snapshots expire per policy schedule; access rights and decryption capabilities are governed.

If infrastructure cannot selectively delete individual records from immutable backups, implement **copy-protection procedures** and lifecycle/restore policies fulfilling applicable obligations—never substituting unverifiable promises.

### 10.2. Simulated recovery scenario

```text
Given:
  backup B contains profile A version 7 and an undeleted account C
  the live system holds profile A version 8 (corrected)
  deletion request for account C completed in scope

When:
  restore B into an isolated test environment

Then:
  before serving traffic, synchronize current state
  A must reach version 8 (never revert to version 7)
  C must not resurrect contrary to policy
  tests verify API, search index, cache, and workers
  audit logs the restore step without recording raw profiles
```

Never test restores using real customer data in unapproved environments; prefer synthetic fixtures and snapshots.

## 11. Testing authorization and identity verification

All three operations are high-sensitivity: export can bulk-leak data, correction can corrupt records, and deletion can disrupt service or destroy evidence.

### 11.1. Risk-based identity assurance

Tests should examine:

- Does the logged-in user genuinely represent the requesting subject?
- Is **step-up verification** required for sensitive data or full-profile exports?
- How is authority verified for legal representatives, guardians, or authorized organizations?
- Does the intake channel reveal others' account existence via errors or timing?
- Does the verification flow **collect unnecessary sensitive ID documents**? How are newly collected proofs protected, retention-limited, and erased?
- If credentials were compromised or recently changed, are anti-abuse controls guarding exports?

**Do not turn verification into an undue barrier to exercising rights.** Choose methods proportionate to risk and regulation, leveraging trusted authenticated sessions when suitable while storing minimal verification evidence.

### 11.2. Cross-tenant and BOLA/IDOR

Test A attempting to access B's resources by:

- Modifying `subjectId` in the body.
- Modifying `requestId` and `artifactId` on download paths.
- Swapping tokens mid-export.
- Sending requests with another `tenantId` in URL/headers.
- Using low-privilege staff accounts to edit/delete out-of-scope records.
- Guessing object keys or generated export paths.

Expectation: both APIs and workers check permissions **in a trusted context**, not just in the UI. Returning `202 Accepted` must never let a privileged background job operate on another person's object.

## 12. Testing asynchronous systems and partial failures

Real data flows rarely sit inside a single transaction. For meaningful tests, actively inject faults in test environments.

### 12.1. Controlled fault scenarios

| Fault point | Test method | Invariant to preserve |
|---|---|---|
| Export worker crashes mid-run | Kill worker before packaging | Never release an incomplete file marked completed |
| Partner fails correction | Stub timeout or 5xx | Enters pending status with retry/escalation path |
| Duplicate deletion event | Replay same `eventId` | Idempotent; deletes no unintended records |
| Out-of-order update event | Deliver version 8 before version 7 | Never overwrite newer data with older data |
| Cache invalidation fails | Temporarily disable cache adapter | Never mark completed while required verification fails |
| Search index lags | Delay index consumer | Reconcile postconditions; do not mistake lag for non-existence |
| Partner silent on deletion | Stub pending past internal deadline | Track owner and explicit state; no "fake success" |
| Deleted-entity job replayed | Replay old logs | Never recreate deleted subject's data |
| Permissions change mid-job | Revoke session/grant | File issuance and processing obey defined policy; no leaks |
| Concurrent correction requests | Race on same field | Versioning/preconditions or proper conflict resolution |

### 12.2. Eventual consistency: bounded "eventually right" checks

A service may propagate updates after seconds or minutes. Tests should not `sleep(30)` and assume completion—this is both flaky and uninformative on failure.

Instead:

1. Define **technical completion milestones** per service and maximum internal agreement windows.
2. Poll postconditions at sensible intervals with a bounded timeout.
3. On timeout, fail with **service, request ID, status, and timestamp**, never printing personal data.
4. Verify job orchestration never marks completed before mandatory postconditions hold.
5. Track legal/partner SLAs separately without confusing them with multi-second pipeline latency.

Example Python test helper:

```python
import time

def assert_eventually(predicate, *, timeout_s=10, interval_s=0.2):
    deadline = time.monotonic() + timeout_s

    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(interval_s)

    raise AssertionError("Expected postcondition was not reached")
```

This is an illustrative test helper. In real tests, predicates must query state through trusted APIs using test privileges and synthetic data—avoid polling production or leaking payloads in errors.

## 13. Writing integration tests with synthetic fixtures

### 13.1. Minimal fixture set

Build **purely synthetic** test data with tenant boundaries and multiple copies:

| Subject | Tenant | Account | Orders | Support | Cache/index | Recipient |
|---|---|---|---|---|---|---|
| A | T1 | Fake email/contact A | Two fake orders | One ticket containing A's info | Read model A | Test partner 1 |
| B | T1 | Fake email/contact B | One fake order | One ticket of B | Read model B | None |
| C | T2 | Fake profile C | One fake order | None | Read model C | Test partner 2 |

Properties to intentionally seed into fixtures:

- Identical full names with distinct `subjectId`s to catch **wrong-person deletion from name/email collisions**.
- Null fields, Unicode strings, `+` emails, comma/quote strings, different timezones.
- Exception-retained records alongside deletable records within the same account.
- One copy in cache/index, one event in DLQ, and one file in object storage.
- One newer correction version and one late-arriving stale event.
- One succeeding partner and one erroring partner.
- An account in another tenant to test **no cross-subject actions**.

**Never use real customer data as shared fixtures or public test snapshots.** If testing with production-origin data is ever required, it must go through separate approval, de-identification, and environmental controls—never assuming dropping names is enough.

### 13.2. Illustrative pytest export example

Assume the test environment provides `privacy_api`, `tokens`, and `fixture_state` fixtures; these are illustrative interfaces, not built-in libraries.

```python
def test_export_cannot_be_downloaded_by_another_subject(
    privacy_api, tokens, fixture_state
):
    # Use only synthetic subjects in the test environment.
    request_id = privacy_api.request_export(
        token=tokens["A"],
        scope=["account", "orders"],
    )

    privacy_api.wait_for_terminal_state(request_id, timeout_s=30)

    response_a = privacy_api.download_export(
        token=tokens["A"],
        request_id=request_id,
    )
    assert response_a.status_code == 200

    response_b = privacy_api.download_export(
        token=tokens["B"],
        request_id=request_id,
    )
    assert response_b.status_code in (403, 404)

    payload = response_a.json()
    assert payload["account"]["id"] == fixture_state["A"]["id"]
    assert all(
        order["ownerId"] == fixture_state["A"]["id"]
        for order in payload["orders"]
    )
```

Extend tests for different tenants, expired JWTs, pending jobs, expired files, missing export scope, exports containing third-party content, and artifacts kept past retention.

### 13.3. Pytest example for correction, cache, and stale events

```python
def test_correction_is_not_overwritten_by_old_event(
    privacy_api, accounts, events, search
):
    account_id = accounts.fake_account_a_id
    old_version = accounts.get_version(account_id)

    privacy_api.correct_contact(
        account_id=account_id,
        phone="+84-000-111-222",
        expected_version=old_version,
    )

    assert_eventually(
        lambda: search.get_phone(account_id) == "+84-000-111-222",
        timeout_s=15,
    )

    # Replay simulated old event to test anti-replay/out-of-order handling.
    events.publish_old_contact_event(
        account_id=account_id,
        version=old_version,
        phone="+84-000-999-999",
    )

    assert_eventually(
        lambda: search.get_version(account_id) > old_version,
        timeout_s=15,
    )
    assert search.get_phone(account_id) == "+84-000-111-222"
```

In real implementations, verify **version and data right after the consumer has processed the stale event**, rather than checking immediately before arrival. Waiting on consumer offsets or consumption confirmation avoids false passes.

### 13.4. Pytest example for deletion and idempotency

```python
def test_deletion_is_idempotent_across_retries(
    privacy_api, stores, tokens, fixture_state
):
    subject_id = fixture_state["A"]["id"]
    key = "demo-delete-idempotency-A"

    first = privacy_api.request_deletion(
        token=tokens["A"], idempotency_key=key
    )
    second = privacy_api.request_deletion(
        token=tokens["A"], idempotency_key=key
    )

    assert first.request_id == second.request_id

    privacy_api.wait_for_terminal_state(
        first.request_id, timeout_s=30
    )

    # Subsequent queries require proper test privileges
    # and check only data within deletion scope.
    assert not stores.account.has_active_personal_data(subject_id)
    assert not stores.search.has_personal_document(subject_id)
    assert not stores.cache.has_subject_profile(subject_id)

    # B must remain intact.
    assert stores.account.has_active_personal_data(
        fixture_state["B"]["id"]
    )
```

**Limitations of the example:** tests must reflect the exact defined scope, including valid retention holds. Never assert "zero personal data of any type remains" if records or audits are retained on a valid basis. Real tests must reconcile all services/partners and separately test restore/replay.

## 14. Verifying evidence without creating new data copies

An "evidence-backed" test can answer:

- Which request, who verified it, and who is accountable?
- What data scope and exceptions were decided?
- Which services were called, with what result, and when?
- Which export was generated, who could download it, whether links expired, and whether files were purged?
- Which version did correction update, and was it overwritten backward?
- Which stores reconciled deletion, and which partners remain pending?
- Were tests re-run after errors, schema updates, or restores?

Illustrative status audit record:

```json
{
  "privacyRequestId": "prq_demo_015",
  "requestType": "deletion",
  "status": "partially_completed",
  "subjectReference": "subject_demo_A",
  "verified": true,
  "processingResults": [
    {"system": "account", "status": "completed"},
    {"system": "search", "status": "completed"},
    {"system": "partner_demo", "status": "pending"}
  ],
  "exceptions": [
    {"category": "billing_records", "decision": "retain_restricted"}
  ],
  "lastReviewedAt": "2026-11-30T05:00:00Z"
}
```

This is synthetic data. In real applications, `subjectReference` and request history can be personal data requiring access controls, retention limits, and appropriate purpose.

### 14.1. Never capture evidence via screenshots containing real data

Avoid:

- Full screenshots of real health, financial, or identity records attached to QA tickets.
- Attaching personal-data export files to widely accessible bug trackers.
- Printing access tokens, download URLs, or sensitive JSON strings into CI logs.
- Storing production database dumps inside test pipelines.
- Using unprotected email hashes and claiming "anonymized."

Instead, use synthetic IDs, `PASS/FAIL` outcomes, record counts, properly evaluated hashes/checksums, access-restricted logs, and links to restricted evidence stores. **Checksums of low-entropy domains can still be reversed by matching**, so never publish them carelessly.

## 15. Distinguishing "completed," "in progress," and "exception"

A common product bug is displaying right upon intake:

> "Your data has been completely deleted."

This message can be false when a service is pending, invoices are retained, or backups follow a separate lifecycle.

Test response semantics:

| Actual state | More accurate message | What to test |
|---|---|---|
| Received, not yet run | "Request received; verifying/processing" | Never promise completed outcome |
| Export aggregating | "Preparing your data package" | Never serve incomplete or unprotected files |
| Source corrected, replicas syncing | "Updating across connected systems" if needed | Define when completion may be confirmed |
| Deletion awaiting unresponsive service | "Partially pending completion" | Owner, retries, tracking, and deadline exist |
| Portion retained on valid basis | "Some data is retained under applicable conditions" | Clear explanation without exposing others' secrets |
| In-scope tasks finished | "Request processed for confirmed scope" | Full reconciliation evidence and accurate result |

**Transparency is a testable property.** Users must understand what was done and what remains within valid scope; this underpins rights management and trust.

## 16. Useful metrics for testing and operations

| Metric | What it reflects | Risk if misinterpreted |
|---|---|---|
| % of flows with E2E tests | Export/correction/deletion coverage | Passing tests miss blind spots if inventory is incomplete |
| % of services/processors with contracts | Cross-system execution readiness | Having a contract without behavioral testing can still fail |
| Time to terminal state | Performance and responsiveness | Does not replace applicable statutory deadlines |
| Partial/exception request count | Friction points in execution | Valid exceptions are not necessarily defects |
| Blocked stale callbacks/events rate | Anti-replay and non-resurrection effectiveness | High rates may signal pipeline bugs needing fixes |
| Export files surviving past TTL | Post-delivery retention exposure | Must inspect copies, caches, object versions |
| Correction sync accuracy rate | Read-model consistency | Checking one endpoint is insufficient |
| Backup/restore test coverage | Post-recovery state protection | Must not use uncontrolled production dumps |
| BOLA/IDOR bugs in export/delete/edit | Object-level authorization | Must check workers and file-download paths too |
| Audit, owner, and partner response completeness | Workflow verifiability | Overly detailed audits can create new privacy risks |

Metrics must serve **risk management for individuals**, not merely ticket throughput speed. A fast export leaking someone else's data is a critical failure; a "fast" deletion skipping copy checks is untrustworthy.

## 17. Integrating tests into the SDLC and change management

Embed tests into build/release workflows:

1. **Design:** define purposes, bases, rights scope, data inventory, flows, and owners; join DPIA/PIA when needed.
2. **Contract review:** every new API, event, schema, or SDK must answer how it affects export/correction/deletion.
3. **Unit tests:** validation, idempotency, version checks, record selection rules, data mappings.
4. **Integration tests:** API ↔ system of record ↔ cache/search/events/mock partners, checking object authorization.
5. **End-to-end tests:** verified intake through actual outcomes and audits; include failure injection.
6. **Restore/replay tests:** verify corrected/erased data is not overwritten from old sources.
7. **Release gate:** critical tests PASS, blind spots evaluated, user impact approved.
8. **Operations:** monitor partial states, deadlines, processors, and periodically re-test on synthetic data.

### 17.1. What triggers re-testing?

- Adding PII tables/columns, data types, or new inferred attributes.
- Adding services, topics, DLQs, read models, indexes, or vendors.
- Changing user, tenant, or business reference identifiers.
- Changing export API versions or data formats.
- Changing retention, backup architecture, or deletion mechanisms.
- Granting staff groups new permissions or adding intake channels.
- Starting a new processing purpose, changing policies, obligations, or DPIA reviews.
- Incidents involving wrong-person exports, correction reverting to stale values, or incomplete deletions.

**Do not test only the "happy path" when adding features.** A change in an analytics system that never touches the rights API directly can still create a new copy requiring export/correction/deletion or managed exceptions.

## 18. Integrated scenario: e-commerce application

**Context:** User A has an account, two orders, one support ticket, and marketing preferences. Data lives in Account, Order, Support, Search, and an email provider. Certain invoices carry separate retention obligations.

### 18.1. Export request

A requests a copy of data within permitted scope. The test team:

- Verifies A's token cannot export B's data.
- Generates a package with permitted Account/Order/Support items; third-party info handled properly.
- Checks JSON/CSV for Unicode/Vietnamese characters and accurate timestamps.
- Checks the file downloads only with A's authority, links expire, and files disappear after TTL.
- Injects a Support outage to ensure the system does not ship a partial file labeled `completed`.

### 18.2. Correction request

A updates their contact email. The test team:

- System of record persists the new email after appropriate verification.
- Search, notification, and email systems use the new value per purpose, stopping sends to the old address where inappropriate.
- Event `AccountUpdated(v7)` arriving after `AccountUpdated(v8)` does not overwrite data.
- Past invoices requiring retention follow proper document-amendment workflows rather than silently rewriting history.
- Audits record outcomes without needlessly exposing the full email.

### 18.3. Deletion request

A submits a deletion request while still having transaction records subject to mandatory retention. The test team:

- Account, support profiles, and copies lacking ongoing purpose are deleted or processing-restricted per scope.
- Search, cache, analytics, and processors receive appropriate tasks; outcomes reconciled.
- Retained invoice records are permission- and purpose-isolated, no longer usable for marketing.
- Simulates an offline consumer, then retries, ensuring partial state is never masked.
- Restores an older backup in an isolated environment; deletion state is not lost.
- Communicates clearly what was processed vs. retained on a valid basis, without falsely claiming total erasure.

**Lesson:** the same person may need **to receive copies, fix info, and delete data** at different times. Tests must ensure changes execute **with the right permissions, purpose, and lifecycle**, never turning a privacy-rights operation into a new incident.

## 19. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| "Export API returning 200 is enough." | Must verify actual file, scope, permissions, accuracy, download links, and file cleanup. |
| "Dumping the entire database is most complete." | Can leak others, internal secrets, out-of-scope data, and unneeded copies. |
| "Having JSON definitely satisfies portability." | Formats, eligible data, conditions, and rights vary by law; define exact scope. |
| "Updating profile in primary DB finishes correction." | Caches, search, events, read models, and partners may still hold stale values. |
| "Sending a correction event means everywhere updated." | Must verify consumers, failures, versions, replays, and state reconciliation. |
| "Soft delete means permanent erasure." | Hiding flags leave records in source stores, backups, indexes, and exports. |
| "Deleting in Account deletes across the system." | Multiple copies and recipients exist; manage data lineage. |
| "Retrying deletion events is harmless." | Without idempotency and target checks, it can delete wrong records or revive data. |
| "Backups cannot be selectively deleted so skip testing." | Must verify retention, access, restore, and anti-resurrection controls. |
| "Deleting data means deleting mandatory accounting records." | Identify valid retention exceptions and restrict processing appropriately. |
| "Testing with real customer data is most accurate." | Synthetic fixtures and fault simulation are safer; real data needs separate approval. |
| "Just log all data as proof." | Creates new PII/token stores and disclosure risks. |
| "One passing test holds forever." | Adding services, SDKs, schemas, purposes, or changing retention introduces new gaps. |

## 20. Implementation checklist

- [ ] Clearly distinguish export/copy, portability, correction, and deletion by applicable scope and obligations.
- [ ] Up-to-date data inventory exists: source services, replicas, partners, logs, backups, caches, indexes, data warehouses.
- [ ] Requests verify identity and authority proportionate to risk without collecting needless sensitive data.
- [ ] Tested BOLA/IDOR, cross-tenant isolation, and export download authorization.
- [ ] Exports contain full in-scope data, leak no third parties, use valid encoding/formats, and enforce link security and TTLs.
- [ ] Incomplete or wrong-version export files are never released as "completed."
- [ ] Corrections update the system of record, enforce version/concurrency checks, and sync relevant copies.
- [ ] Tested out-of-order, duplicate, retry, and restore events so stale data never resurrects.
- [ ] Deletion classifies records to erase, retain with valid basis, and processing-restrict.
- [ ] Deletion orchestration tracks per-service/partner status, owners, retries, and completion evidence.
- [ ] Search indexes, caches, files, object versions, analytics, logs, and copies handled within scope.
- [ ] Backup/restore tested with synthetic fixtures; never serves improperly deleted/edited data.
- [ ] Audits omit credentials, full payloads, and export files; access rights and retention defined.
- [ ] Tests verify partial/failure/exception states and accurate user messaging.
- [ ] Automated CI tests, operational reconciliation, failure injection, and re-test triggers exist for new flows.
- [ ] Considered impacts on Privacy by Design, transparency notices, subject rights, processors, retention, and DPIA/PIA where risk requires.

## 21. Self-check

**Question 1.** An export API returns `200 OK` and a downloadable ZIP. Can the test be marked successful?

**Hint:** Not yet. Inspect downloader authorization, contents, third-party scope, formatting, link security, TTL, missing services, and temporary files.

**Question 2.** A swaps `requestId` to download B's export file. What defect is this and where must it be tested?

**Hint:** Object-level authorization flaw (BOLA/IDOR). Test download APIs, metadata, object stores, and file-issuing workers—not just UI.

**Question 3.** Profile updated properly in the database, yet the search index still displays the old phone number. Is correction complete?

**Hint:** Compare against contract and consistency window. If the index is still queried as active data requiring sync, completion cannot yet be confirmed for that scope.

**Question 4.** Event version 9 arrives before version 8. What can go wrong and how should you protect against it?

**Hint:** Consumers might overwrite newer data with stale data. Enforce trusted versioning, atomic updates, idempotency, and test out-of-order/replay handling.

**Question 5.** User requests deletion; primary record is gone, yet last month's backup still holds the data. Can you claim "permanently deleted everywhere"?

**Hint:** No. Clarify backup deletion obligations/capabilities, retention schedules, backup protections, and test restores against non-policy resurrection.

**Question 6.** An invoice must be kept under applicable obligations, while the person's marketing profile must be deleted. What is the right flow?

**Hint:** Classify by basis/purpose: retain the obligatory portion minimally with restricted secondary use; delete marketing data and communicate transparently.

**Question 7.** Two deletion requests with the same `Idempotency-Key` spawn two distinct deletion jobs. Why is this concerning?

**Hint:** Harder reconciliation, higher risk of races or wrong deletions, fails idempotency. Design safe duplicate handling converging on one verifiable in-scope result.

**Question 8.** A correction worker returns success while the email partner has not confirmed the update. Should the system report "updated across all systems"?

**Hint:** Not if partner outcome lies in required update scope. Use pending/partial states, retry/escalation, and accurate communication.

**Question 9.** Tests log real emails and customer export files in CI logs for easy inspection. What is the consequence?

**Hint:** Creates out-of-purpose personal data copies, widens reader access, and raises breach risk. Use synthetic fixtures and minimal evidence.

**Question 10.** Why re-test when adding a new data warehouse even if the subject-rights API did not change?

**Hint:** The warehouse is a new copy potentially falling under export/correction/deletion scope or managed exceptions; older tests do not cover the new flow.

### Core takeaways

**Testing export, correction, and deletion** goes beyond checking that endpoints return success statuses. You must prove **the right person, right scope, right purpose, right data, and right lifecycle** across every service, replica, and processor. Exports must be complete within scope yet protect others; corrections must propagate accurately and resist stale overwrites; deletions must govern exceptions, retries, backups, and data resurrection risks. Evidence must suffice for verification **without becoming a new personal data store**. That is how data subject rights and Privacy by Design become testable, monitorable, and continuously improvable engineering conditions.
