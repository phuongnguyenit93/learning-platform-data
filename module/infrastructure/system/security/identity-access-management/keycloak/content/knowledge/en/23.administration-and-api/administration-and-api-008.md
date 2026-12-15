# Pagination, Search, and Error Handling at Scale

A Keycloak administration script may work cleanly with a handful of users yet fail when handling tens of thousands of objects. Failures rarely stem from single-request syntax; they arise in how pages are traversed, resources are accurately identified, retries occur after interruptions, and actual completion is determined.

This lesson focuses on the Admin REST API, using users as the primary example and extending to clients, groups, and organizations. Examples apply cross-platform without depending on Java or Spring. Parameter contracts must be checked against the running Keycloak version.

## 1. Define Job Scope Before Scanning Data

A bulk job must clearly specify:

```text
Target server and realm
Object type and selection criteria
Admin identity and data visibility scope
Desired changes
Volume and concurrency limits
Checkpointing, reconciliation, and result reporting method
```

Do not assume the list readable by an administrative account represents all resources in the realm. Fine-grained admin permissions can filter results, while user federation can affect data sources and search behavior.

Start in planning-only mode: collect IDs, selection reasons, and planned changes. The apply phase processes only those identified IDs, with appropriate checks against current state.

## 2. Understanding `first` and `max` in Offset Pagination

Many Admin REST API endpoints use:

- `first`: offset, the starting position index in the result set per endpoint contract.
- `max`: maximum number of results requested for one page.

Example fetching the first page of users:

```bash
curl --silent --show-error --fail-with-body --get \
  'https://identity.example.org/admin/realms/learning-prod/users' \
  --header "Authorization: Bearer ${ADMIN_ACCESS_TOKEN}" \
  --data-urlencode 'first=0' \
  --data-urlencode 'max=100' \
  --data-urlencode 'briefRepresentation=true'
```

The token is obtained beforehand via an appropriately authorized identity and must never be printed to logs. The realm in the path is the realm name, not its internal ID.

For the referenced user endpoint, a successful response is an array of representations. Parameters are described in [Keycloak Admin REST API — Users](https://www.keycloak.org/docs-api/26.8.1/rest-api/index.html#_users).

### 2.1. Do Not Assume Every Endpoint Shares the Same Contract

User, subgroup, organization, and relational list endpoints may differ in:

| Aspect | What to verify |
|---|---|
| Page defaults | One endpoint may default to a smaller count than another |
| Search parameters | `search`, field filters, `q`, and `exact` do not share identical meanings everywhere |
| Representation | Full vs. brief, nested hierarchy vs. flat |
| Visibility | Results may be filtered by caller permissions |
| Ordering | Do not assume sorting by ID or arbitrary requested sort orders |
| Termination condition | Must rely on the endpoint's documented and verified contract |

Never set `max` to negative or huge values just to pull an entire realm at once. That can spike memory, latency, and load on the database or federation backends.

### 2.2. Empty Arrays Must Be Valid Outcomes, Not Masked Errors

Treat `[]` as an empty page only when the request succeeded and the JSON has the expected data type. Never turn timeouts, proxy HTML pages, parse errors, or `403` responses into empty arrays and conclude traversal finished.

Similarly, `204 No Content` from a mutation endpoint is not JSON to pass unconditionally to a parser. HTTP handlers must respect the status and response contract of each operation.

## 3. Example Page Traversal to Build an Inventory

The JavaScript snippet below illustrates orchestration structure. `readPage` is an HTTP function with timeouts and error checking; `saveCandidate` writes a single candidate keyed by run/realm/ID. This is not a Keycloak SDK.

```javascript
async function collectUserCandidates({
  readPage,
  saveCandidate,
  pageSize = 100,
  maxPages = 10000
}) {
  let first = 0;
  let received = 0;

  for (let pageNumber = 0; pageNumber < maxPages; pageNumber++) {
    const users = await readPage({
      first,
      max: pageSize,
      briefRepresentation: true
    });

    if (!Array.isArray(users)) {
      throw new Error('Invalid user list response');
    }

    if (users.length === 0) {
      return { received, pagesRead: pageNumber + 1 };
    }

    for (const user of users) {
      if (!user || typeof user.id !== 'string' || user.id.length === 0) {
        throw new Error('User lacks valid identifier');
      }

      await saveCandidate({ id: user.id, username: user.username });
    }

    received += users.length;
    first += users.length;
  }

  throw new Error('Page limit exceeded; inspect before continuing');
}
```

The example uses the number of received rows to advance the offset and stops on an empty page, provided the endpoint contract supports this. Do not treat this as a universal iterator for every API. If an endpoint has different limits or rules, the pagination adapter must reflect them.

`saveCandidate` must deduplicate by ID; at large scale, use a checkpoint store with uniqueness constraints rather than holding full objects in RAM. IDs are opaque values: do not force every user ID to be a UUID when federation sources use other formats.

During this phase, do not modify objects being scanned. Paged traversal does not produce a consistent snapshot of a mutating dataset.

## 4. Offsets Can Skip Items When Reading and Mutating Together

Suppose the disabled users list is:

```text
U1, U2, U3, U4, U5, U6
```

A script reads `first=0,max=2`, receives U1 and U2, then re-enables both users. The list filtered by `enabled=false` now becomes:

```text
U3, U4, U5, U6
```

If the script next reads `first=2,max=2`, it may receive U5 and U6. U3 and U4 are skipped because preceding rows disappeared from the result set.

The same bug occurs when deleting objects during pagination or editing an attribute used as a filter/sort key.

### 4.1. Separate ID Scanning from Applying Changes

A more reliable workflow:

```mermaid
flowchart LR
    S[Scan list in read scope] --> P[Save candidate IDs and criteria]
    P --> R[Read latest state per ID]
    R --> V[Verify criteria still hold]
    V --> M[Apply controlled changes]
    M --> B[Read back / reconcile]
    B --> C[Write per-object checkpoint]
```

Separating the two steps prevents the script itself from shrinking or reordering the scanned set. However, other admins or sync processes can still modify data between pages.

### 4.2. Deduplication Does Not Equal Zero Omissions

ID deduplication prevents processing the same object multiple times. It cannot detect objects that never appeared because the result set shifted.

When a complete point-in-time inventory is required, design change-control windows, snapshot-capable source lists, or supplemental reconciliation mechanisms. Do not invent `cursor`, `sort`, or `snapshot` parameters that the Keycloak endpoint does not support.

In an ever-changing system, run reconciliation cycles against authoritative sources and document the boundaries of each scan. Never report "entire realm at time T" if you only ran offset pagination while data mutated continuously.

## 5. Search to Select Candidates, ID to Act

Fuzzy search is suitable for operators exploring data. It should never directly select targets for sensitive operations.

Example exact-username search on the users endpoint:

```bash
curl --silent --show-error --fail-with-body --get \
  'https://identity.example.org/admin/realms/learning-prod/users' \
  --header "Authorization: Bearer ${ADMIN_ACCESS_TOKEN}" \
  --data-urlencode 'username=svc-course-sync' \
  --data-urlencode 'exact=true' \
  --data-urlencode 'first=0' \
  --data-urlencode 'max=20'
```

`exact` applies per endpoint documentation; it does not automatically make every search parameter across all resources exact. Use field-specific filters when targeting one field, rather than a generic `search` that can match username, name, or email.

After searching, check result count, realm, identifiers, and selection criteria. When expecting exactly one object yet receiving multiple or ambiguous results, never pick `results[0]` to proceed.

### 5.1. Email Is Not a Default Global Key

Do not assume an email always uniquely identifies a single user across all realm/federation configurations. Never automatically merge or delete accounts solely on matching emails.

Likewise, friendly client ID and internal client ID are distinct values. Many client endpoints require the internal ID in the path, not the displayed `clientId` string. Groups with identical names on different branches must also be distinguished by ID/scope.

### 5.2. Encode Queries and Preserve Semantics

Use a library's query builder or `--data-urlencode`. Characters such as `+`, `&`, spaces, or quotes inside data must never be concatenated raw into URLs in ways that alter parameters.

Do not mix multiple search parameters without understanding endpoint precedence. An API may ignore certain filters when generic `search` is present. Test with representative data and verify version documentation.

## 6. Search Results Are Affected by Permissions and Data Sources

When using fine-grained admin permissions, Keycloak filters which resources a caller can view during queries. A narrowly privileged service account may receive fewer users than a realm admin account. This mechanism is described in [Defining permissions for viewing realm resources](https://www.keycloak.org/docs/26.8.2/server_admin/index.html#_fine_grain_permissions).

Therefore:

- Do not treat an empty list as definitive proof a resource does not exist anywhere in the realm.
- Do not use a fully privileged account to verify an inventory that a restricted automation job will run and assume identical results.
- Do not grant `realm-admin` merely to make returned counts "more accurate" without defining the required scope.

User federation can also route queries to external sources, introducing latency or import behaviors depending on configuration. Large read jobs should not be treated as operationally free merely because they use GET.

The `count` endpoint is useful for observability, provided it uses the exact same filter criteria, same identity, and matches version semantics. Do not take a count at job start as an immutable page count while data or permissions keep changing.

## 7. Classify Errors Before Deciding to Retry

| Situation | Design-oriented handling |
|---|---|
| `400` | Inspect payload, fields, and conditions; usually do not retry as-is |
| `401` | Check token/auth flow; may fetch a fresh token and retry within appropriate bounds |
| `403` | Identify missing permission or disallowed scope; do not repeat the same request hoping for success |
| `404` | Verify realm/ID and current state; object may have been altered/deleted |
| `409` | State or identifier conflict; read back and decide per desired state |
| `429` | Throttle down, honor `Retry-After` if present, cap concurrency |
| `5xx` or network error | Classify transient errors and check whether the request may already have executed |
| `2xx` with invalid schema body | Contract or intermediary failure; do not treat as valid success |

This is a classification table, not a replacement for per-endpoint docs. Status codes may originate from Keycloak, a proxy, or an intermediary component.

### 7.1. Avoid Infinite Refresh Loops

If hundreds of workers hit an expired token simultaneously and all request new tokens at once, the job can generate heavy load. Coordinate token acquisition, timeouts, and retry counts.

A `403` is not fixed by refreshing continuously. Wrong audience/client/role scope or policies also require diagnosis, not random extra permissions.

### 7.2. Not Found Is Not Always Success

For a deletion plan using a verified ID, a non-existent object may match the desired state. However, a `404` caused by the wrong realm or wrong URL cannot be recorded as "deleted successfully."

For an update plan, a missing object may require a distinct skipped/conflict state. Never automatically create a new object as a replacement when the task is strictly updating an existing one.

## 8. Retries Must Account for Idempotency and Unknown Outcomes

A timeout only says the client did not receive a result in time. It does not prove the server failed to execute the request.

Example:

```text
Client sends POST to create user
Keycloak creates user successfully
Connection drops before client receives response
Client resends POST
```

The second attempt may hit a conflict, or create a different side effect if identifier rules allow. Do not assume every POST is safe to retry.

[RFC 9110 on HTTP semantics](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2) distinguishes method idempotency. In administrative practice, you must also consider endpoint semantics, business constraints, and accompanying side effects.

### 8.1. Reconcile State After Unknown Outcomes

A desired-state strategy:

```text
Send mutation
    -> explicit success received: read back/verify per requirement
    -> deterministic error received: classify and record outcome
    -> timeout or connection lost: mark uncertain
         -> look up by reliable ID/identifying key
         -> if desired state reached: mark verified
         -> if not reached and safe to retry: bounded retry
         -> if undetermined: keep uncertain for handling
```

`409` after POST does not automatically prove the existing object is the one the job created. Verify keys and appropriate ownership attributes, not just a matching display name.

If a creation response provides `Location` or an ID, store it per contract. Follow `Location` only within allowed sources/paths; never send an admin token to an arbitrary URL returned by an untrusted component.

### 8.2. Bounded Backoff

Use exponential backoff with jitter to avoid synchronized worker retries. Conceptual example:

```text
delay = random(0, min(cap, base * 2^attempt))
```

Enforce attempt caps, overall operation deadlines, and maximum concurrency. When `Retry-After` is present, parse integer-seconds or HTTP-date formats properly. If the wait exceeds the job budget, defer or halt cleanly with state rather than ignoring the header and retrying early.

Do not assume every Keycloak endpoint shares identical rate limiting or always emits `429`; limits may come from a gateway or upstream protection layer.

## 9. Batch Jobs Need Per-Object Checkpoints, Not Just Per-Page

Saving "read up to offset 1000" does not tell you which users updated successfully, especially after the result set shifts.

Per-object state might look like:

```json
{
  "run_id": "user-policy-sync-2026-11-30",
  "realm": "learning-prod",
  "object_id": "user-id-7c12",
  "operation": "update-approved-attribute",
  "state": "verified",
  "attempts": 1,
  "plan_version": "v2"
}
```

This is an illustrative orchestration schema, not a built-in Keycloak object. States may include `planned`, `running`, `verified`, `already-correct`, `skipped`, `failed`, and `uncertain` as needed.

Checkpoints must be persisted durably and deduplicated by job/realm/object key. On restart, read real state before repeating mutations with unknown outcomes.

Never mark a job complete merely because the loop threw no exceptions. If `failed`, `uncertain`, or unprocessed items remain, the report must reflect them accurately.

## 10. Minimize Unintended Changes and Update Contention

Between planning and updating, another administrator may edit the same object. Re-read relevant fields and verify the object still satisfies plan conditions.

Do not assume the Admin REST API always supports `ETag`/`If-Match`, versioning, or multi-request transactions uniformly. Where endpoints lack suitable concurrency controls, apply coordination mechanisms, write windows, or architectural reconciliation.

When building update payloads:

- Include only necessary and permitted fields per endpoint contract.
- Distinguish omitted fields, `null` values, and empty lists.
- Never echo back full representations containing read-only fields or masked secrets without understanding how they are handled.
- Do not use PUT as an implicit PATCH unless the endpoint carries those semantics.

A "small" update built from a stale snapshot can still overwrite valid changes made by someone else if the payload is overly broad.

With multiple workers, partition work stably by ID or shard; never let two workers process one object toward two conflicting desired states. Cap concurrency based on real load tolerance, including database and federation backends.

## 11. Observe Enough for Auditing Without Exposing Data

Job logs should include run ID, realm, object ID, operation type, HTTP status, attempt count, latency, and reconciliation outcome. Bounded diffs may be saved to explain changes.

Never log bearer tokens, credentials, or full user profiles by default. Error responses may contain data needing redaction; sanitize and bound them before shipping to centralized logs.

A summary report can distinguish:

```text
Rows received from API
Unique IDs in inventory
Planned objects
Objects brought to desired state
Objects already correct
Skipped due to changed conditions
Deterministic failures
Uncertain outcomes
Unprocessed items
```

API row counts and unique ID counts need not match if duplicates appeared across pages. Discrepancies must be explained, not silently swallowed by a Set and reported as an unexplained total.

Completion metrics must rest on the inventory and per-item statuses, along with the scan's consistency limitations.

## 12. Scenarios to Verify Before Broad Rollout

| Scenario | What to observe |
|---|---|
| Fewer than, equal to, and more than one page | Neither drops the last page nor loops infinitely |
| Server returns smaller page than requested | Adapter does not misinterpret outside contract |
| Additions/deletions or filter changes during scan | Duplicates/skips understood and reconciliation works |
| Two objects with similar names | Does not accidentally pick the first match |
| Narrowly privileged caller | Inventory reflects actual visibility scope without over-reporting |
| Token expires mid-job | Bounded refresh without token-request storms |
| Timeout after mutation | Marked uncertain and reconciled before retrying |
| Single object fails mid-batch | Other items retain clear states; no checkpoint loss |
| Job restarts | Does not repeat unintended mutations or drop uncertain items |
| Concurrent updates from elsewhere | Does not silently overwrite stale snapshots |

Reliable bulk administration rests on three pillars: selecting exact targets via unambiguous identifiers, scanning data with awareness of pagination limits, and recording verified outcomes per operation. When these three layers stay crisp, network glitches or shifting data pages no longer turn into mass omissions or misapplied changes.