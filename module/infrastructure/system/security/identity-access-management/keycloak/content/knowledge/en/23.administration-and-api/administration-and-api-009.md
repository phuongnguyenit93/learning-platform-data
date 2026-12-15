# Safe Idempotency When Creating or Updating Configurations

## 1. Re-Running the Same Request Must Converge to the Same State

A client-creation job may stop after Keycloak has created the resource yet before the job saves the ID. On re-run, if the job creates a second resource or deletes the same-named object to start over, it can break links and introduce unintended changes.

Safe idempotency aims for this behavior: **re-applying the same desired state produces no further meaningful changes once the system has reached that state**.

Notation:

```text
reconcile(reconcile(current, desired), desired)
    has equivalent business outcome to
reconcile(current, desired)
```

This does not merely mean a command returns no error. It requires preserving the exact ID, configuration, role mappings, and related side effects.

In Keycloak administration, no single rule such as "try create, if it fails then update" suits every resource. Automation needs to understand identifiers, management authority, schemas, and the semantics of each operation.

## 2. Distinguish Configuration State from Side-Effecting Actions

Some requests describe desired state; others are one-time actions.

| Request | Approach |
| --- | --- |
| Client has specific redirect URIs | Reconcile current configuration against desired configuration |
| User has assigned business roles | Inspect existing mappings, then add or remove strictly within scope |
| Group has managed attributes | Compare only fields owned by the job |
| Rotate client secret | Manage as a sensitive action; never repeat arbitrarily |
| Send action email | May send multiple times if retried; requires dedicated policy |
| Delete resource | Carries lifecycle and reference impacts; do not treat as a routine update |

Do not re-run a secret-generation command simply because a GET response does not allow comparing the secret in plaintext. Similarly, running a job twice must not cause users to receive duplicate emails outside policy.

HTTP methods alone are also insufficient to conclude every detail. Verify the endpoint contract and version behavior, especially when providers or extensions can introduce additional side effects.

## 3. Resource Identifiers Must Be Namespaced

A single name alone is rarely sufficient to identify an administrative object.

| Resource | Business key to consider |
| --- | --- |
| Client | Realm and `clientId` |
| Realm role | Realm and role name |
| Client role | Realm, owning client, and role name |
| Group | Realm and position in group hierarchy per model |
| Client scope | Realm and scope name |
| Identity provider | Realm and configured alias |
| User | Identifier matching the user model, data source, and realm policy |

Identical group names in two branches do not automatically refer to the same group. A `reader` role in two different clients is not a single permission either.

Many APIs take an internal ID in the path, while administrators declare desired state by business name. Automation must resolve and record the accurate mapping.

```text
Realm: training
Client ID: portal-web
Internal ID: <client-resource-id>
```

If an object is deleted and recreated, its ID can change even if the name remains identical. Never treat delete-and-recreate as equivalent to an update.

## 4. Resource Ownership and Field Ownership

Before modifying a resource, answer two questions:

1. Does the job have authority to manage this object?
2. Which fields or associations on that object does the job own?

For example, a job configuring redirect URIs does not necessarily manage roles, secrets, or every mapper on the client.

| Model | Meaning | Risks to control |
| --- | --- | --- |
| Full-resource ownership | Desired state is the source of truth for the resource | May overwrite manual changes or another system's settings |
| Field-subset ownership | Modifies only designated fields | Must merge accurately and preserve out-of-scope data |
| Element-subset ownership | Manages only specific role mappings, scopes, or members | Must distinguish job-owned elements from those granted by others |

A protected registry or metadata store can record management authority. An attribute such as `managed-by=automation` is untrustworthy if users or callers themselves can set it to pull an object into the job's scope.

If a resource shares a name yet ownership cannot be established, stop in a conflict state. Taking over ownership must be an intentional, reviewable change, not the default consequence of a search command.

## 5. Declare Desired State Explicitly

Example automation-layer specification:

```json
{
  "kind": "oidc-client",
  "key": {
    "realm": "training",
    "clientId": "portal-web"
  },
  "ownedFields": [
    "enabled",
    "publicClient",
    "standardFlowEnabled",
    "implicitFlowEnabled",
    "directAccessGrantsEnabled",
    "redirectUris",
    "/attributes/pkce.code.challenge.method"
  ],
  "desired": {
    "enabled": true,
    "publicClient": false,
    "standardFlowEnabled": true,
    "implicitFlowEnabled": false,
    "directAccessGrantsEnabled": false,
    "redirectUris": [
      "https://portal.example.com/oidc/callback"
    ],
    "attributes": {
      "pkce.code.challenge.method": "S256"
    }
  }
}
```

This is an illustrative automation schema, not a request sent verbatim to the Admin REST API. Field-path representation must be implemented consistently; the key `pkce.code.challenge.method` inside attributes is a single data key, not three nested objects.

The example contains no client secret. Issuing or rotating credentials must follow a separate workflow.

Do not place values generated fresh on every run—such as random timestamps, new UUIDs, or new secrets—inside desired state unless an actual change is intended. Such values will cause every run to detect a diff.

## 6. Omitted, `null`, Empty, and Default Do Not Have the Same Meaning

Within an administrative specification, define clearly:

| Data form | Possible meaning at the automation layer |
| --- | --- |
| Field omitted | Do not manage that field |
| `false` | Intentionally set boolean to false |
| Empty list | Intentionally have zero elements in the job-managed set |
| `null` | A defined meaning, if any; do not assume reset by default |
| Specific value | Target configuration to achieve |

That is the automation contract's meaning. When translating to the API, use the exact semantics of the real endpoint. Never assume omitting a field, sending `null`, and sending an empty list yield the same result.

For instance, sending `redirectUris: []` can leave a client with zero accepted callbacks, whereas leaving redirect URIs unmanaged must preserve existing state.

Default values may be populated by the server or change across versions. Compare only in-contract fields and normalize them per verified schema, rather than byte-comparing entire JSON documents.

## 7. Canonical Diff: Compare Semantics Rather Than JSON Ordering

GET responses typically contain IDs, server-generated data, defaults, or read-only fields. Comparing raw responses directly against desired files can cause the job to see differences constantly and always send updates.

A comparison pipeline:

```text
Observed representation
    -> strip out-of-scope fields
    -> normalize types and defaults per contract
    -> canonicalize collections with set semantics
    -> compare against normalized desired state
```

Be careful with collections:

- If order has no contractual meaning, canonicalize to prevent spurious diffs.
- If order determines behavior, preserve and compare ordering.

For example, a URI list may be handled with set semantics appropriate to the API, whereas ordering or priority of authentication flow steps carries security significance. Do not sort every JSON array mechanically.

Do not coerce the string `"false"` into boolean `false` everywhere. Some configuration maps use string values per schema, while other fields are genuine booleans.

Secrets, masked values, and unreadable data must not participate in diffs like ordinary fields. Never compare `"********"` against a desired secret and conclude a new secret must be created.

## 8. Reconciliation Algorithm for Create or Update

```text
function reconcile(spec):
    validate spec and target environment
    resolve resource using exact namespace and business key

    if resource does not exist:
        require creation is allowed by the ownership contract
        create with a validated writable representation
        resolve and record the actual resource ID
    else:
        require resource ownership is established

    observed = read current resource
    diff = compare owned projection of observed with desired

    if diff is empty:
        report NO_CHANGE
        return

    validate security impact and dependencies
    recheck required preconditions
    write a representation that preserves unmanaged data correctly
    read back resource
    require normalized owned projection matches desired
    report APPLIED
```

If a newly created resource already has the exact desired configuration, do not send an update just so every code branch executes the same path.

A `NO_CHANGE` outcome should genuinely issue zero unnecessary write calls. That reduces load, audit noise, and side effects from providers or listeners.

## 9. Create Conflicts and Timeouts Do Not Mean Starting Over

Example searching for a client:

```http
GET /admin/realms/training/clients?clientId=portal-web HTTP/1.1
Host: sso.example.com
Authorization: Bearer <automation-token>
```

Automation must inspect exact matches, result count, and ownership. If absent, it can send a POST to create the client per contract.

A contention scenario:

```text
Job A reads: client absent
Job B reads: client absent
Job A creates successfully
Job B attempts creation and receives conflict
```

Job B must read back and determine whether the existing object belongs to the same management workflow. A conflict does not automatically grant permission to take over an arbitrary object with the same `clientId`.

Another scenario:

```text
POST was processed by Keycloak
Response was lost on the network
Job does not know whether resource was created
```

Before retrying, verify using the business key and trustworthy management metadata. Neither retry creation endlessly nor delete the discovered object just to recreate it cleanly.

Some endpoints return the ID via `Location`, or CLI tools offer an ID-return mode. Store and verify the ID through supported mechanisms; never parse a UI notification sentence with brittle rules.

## 10. Updates Must Preserve Out-of-Scope Fields and Respect Real Requests

When an API accepts an update representation, omitted fields can carry different meanings per endpoint. Automation must know whether to construct a merged representation or send a narrow subset of fields.

An approach when the contract calls for read-modify-write:

1. Read current state.
2. Keep writable fields that must be preserved per schema.
3. Replace job-owned fields with desired values.
4. Strip read-only fields and data not permitted for re-submission.
5. Send the update using the right endpoint request.
6. Read back and compare the managed portion.

Never send the entire GET JSON straight back to the server without examining read-only data, secrets, metadata, and fields with special semantics.

Also do not assume a PUT operation or CLI `update` command checks versions. If the API lacks corresponding conditional update support, a GET followed by PUT is not an atomic compare-and-swap.

Concurrent changes from the Admin Console or another job can be overwritten. Enforce a single-source-of-truth management policy, writer coordination, or genuine endpoint-supported concurrency checks.

Re-reading and comparing fingerprints of critical fields right before writing can detect some changes, yet a race window still remains. Do not describe that technique as an atomic transaction.

## 11. Full Field Sets vs. Managed Element Subsets Need Different Reconciliation

Suppose existing role mappings contain:

```text
reader    -> managed by job
auditor   -> granted by another workflow
```

If the job manages only `reader`, it must not remove `auditor` simply because that role is absent from the job's input.

Under a full-set ownership model, omitting an element means removing it. Under a subset ownership model, you must track which elements the job previously created or was assigned to manage.

That cannot always be inferred from the current list alone. A management registry or sufficiently explicit ownership contract may be needed.

Similarly, a job managing one mapper must not replace the entire mapper list with a list containing only that mapper. A job managing one client scope does not automatically own replacing all default scopes on the client.

When removing roles or scopes, examine effects on effective permissions, composites, and referencing parties. A small data diff can represent a major privilege change.

## 12. Dependencies and Intermediate States Must Be Safe

A complete configuration can span multiple steps:

```text
Client
  -> roles or client scopes
  -> mappers
  -> scope bindings
  -> role mappings
  -> verify token and API behavior
```

Build a dependency graph so you never reference non-existent IDs. Save checkpoints and re-read state when resuming after failures.

A sequence of Admin REST requests is not automatically a transaction. If step three fails, earlier steps may already be applied.

Beyond final state, inspect intermediate states. Never open an overly broad redirect URI or grant a strong temporary role hoping subsequent steps will work and planning to narrow it later.

Where appropriate and supported, prepare resources in a disabled state and enable them only after verifying required configuration. However, determine which identities can still administer the resource in that state and how to handle mid-run interruptions.

Rollback also requires careful semantics. Deleting a newly created client may be unsafe if other systems already reference or bind to it. Prefer designing forward reconciliation and compensating only steps known to be safe.

## 13. Deletion and Secret Rotation Require Dedicated Workflows

### Resource Deletion

A resource absent from desired state is not an automatic delete command. If supporting pruning, define explicitly:

- Which owned resources are eligible.
- Whether source data is complete and was read successfully.
- Which protected or referenced resources must never be auto-deleted.
- How planning and impact verification work.
- How incomplete operations are reported.

Never bulk-delete based on a single list page or an incompletely loaded input file.

### Secret Rotation

Rotation should carry an action identifier or workflow state indicating which rotation instance is active. Results must be stored in a secret management system and coordinated with consumers.

If a response is lost after the server generated a secret, do not immediately generate another secret while ignoring consumer state. Verify and recover using supported APIs and procedures.

Never put real secrets into plans, diffs, audits, or source code. A configuration state may reference a secret version or identifier instead of the secret value.

## 14. Bounded Retries and Post-Write Verification

Distinguish error categories:

| Situation | Handling direction |
| --- | --- |
| Invalid data | Stop and fix input; do not retry infinitely |
| Insufficient permissions | Stop and determine exact permission scope |
| Conflict or concurrent change | Read back and reconcile per ownership |
| Timeout or infrastructure error | Check indeterminacy, then bounded retry when appropriate |
| Server normalizes data differently from desired | Inspect schema and canonicalization; avoid endless update loops |
| Readback mismatch | Report unconverged state; do not record success |

Backoff, jitter, attempt limits, and overall deadlines must fit the task. Avoid layered retries multiplying request counts unintentionally.

After writing, compare readback data against the contract. A successful response alone does not prove mappers, scopes, and tokens enforce the intended security behavior; for authentication or authorization changes, add functional verification on tokens and APIs.

Do not try to "fix" every difference returned by the server if the difference falls outside ownership or is server-managed metadata.

## 15. Testing Safe Idempotency

| Test case | Expected result |
| --- | --- |
| First run when resource does not exist | Creates exact resource and records ID |
| Second run with identical desired state | `NO_CHANGE`, zero unnecessary writes |
| Server reorders an unordered set | Produces no spurious diff |
| Authentication flow step order changes | Detected when order is in-contract |
| Unowned field added externally | Preserved |
| Same-named resource outside ownership | Stops with conflict; no silent takeover |
| Two jobs create concurrently | Conflict reconciled properly; no miscreation or misdeletion |
| Response lost after create | Finds existing state accurately; no blind recreation |
| Interrupted between dependent steps | Resumes cleanly from observed state |
| Admin edits configuration concurrently | Detected or handled per chosen concurrency policy |
| Desired omits resources or input incomplete | No auto-deletion outside pruning policy |
| Response contains masked secret | No auto-rotation triggered by uncomparable diff |
| Readback wrong or incomplete | Does not report completion |
| Server upgrade changes schema or defaults | Detected and contract updated under test |

A useful metric is the write call count on a second run with identical input: once converged, that count should be zero for configuration portions not requiring repeated actions.

## 16. Reporting Convergence State

A report can include:

```text
Target server and realm
Business key and verified resource ID
Applied ownership
Counts of created, updated, unchanged, and conflicted resources
Disclosable changed fields
Readback results
Incomplete dependent steps
Final state: converged, partial, or failed
```

Preserve correlation IDs to link with admin events, without logging tokens or secrets. Separate technical errors from discrepancies requiring ownership or governance decisions.

Safe idempotency comes from a clear state contract, accurate management authority, and readback-driven reconciliation. Reliable automation knows when to change, when to leave untouched, and when to stop because it lacks sufficient grounds to proceed.