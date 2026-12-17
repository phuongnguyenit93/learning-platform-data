# Protecting Batch and Import Paths Under Non-bypassability

## 1. Why Do Batch and Import Paths Frequently Become Control-Bypass Paths?

**Non-bypassability** is a design property requiring mandatory safeguards to **remain unavoidable regardless of which execution path is chosen**. If a system checks permissions only on single-record update APIs while allowing thousands of records to be imported via CSV or processed by background jobs without equivalent permission checks, users can pick the import path to perform actions the regular API denies.

Consider an invoice management SaaS application:

- `PATCH /invoices/{id}` checks whether the caller has permission to edit the invoice, tenant, and business state.
- `POST /invoices/import` accepts a CSV file to update amounts and recipients.
- A worker reads CSV rows and uses a database account with write permissions across all tenants.

If import checks only `user.isAuthenticated` and file format validity, someone prohibited from editing tenant B's invoices can place tenant B invoice IDs into the file and have the worker update them. That is a **policy bypass via batch/import**; the core issue is not the CSV file itself, but **two execution paths for the same action having different security guarantees**.

This lesson belongs to the **Non-bypassability** chapter of the **Secure Design Principles** module. It applies **least privilege, secure by default, defense in depth, fail securely**, defining trust boundaries, attack surface reduction, and evaluating architectural decisions before deployment.

**Learning objectives:**

1. Identify all batch, import, ETL, and asynchronous job paths capable of affecting protected resources.
2. Distinguish file-validity checks from **permission checks per target resource**.
3. Design data-import workflows that cannot skip authentication, authorization, business rules, and tenant boundaries.
4. Select safe transaction, state, retry, and idempotency models.
5. Establish negative tests, fault injection, and evidence proving **no bypass path exists** when adding features or scaling infrastructure.

## 2. Identifying Real "Ingestion Paths" Capable of Mutating the System

An **import path** is any path that receives data or commands and converts them into new system state. A **batch path** executes multiple actions in a single processing run or task chain; it may be a synchronous API, a background process, or an administrative command.

| Execution path | Scenario | Bypass risk |
|---|---|---|
| Single-object update API | `PATCH /customers/{id}` | Usually receives careful object-level authorization checks |
| Bulk/batch HTTP API | `POST /customers/bulk-update` | Checks only top-level request permission, skipping per-item permissions |
| CSV/JSONL/XML upload | Importing invoices, user lists, price sheets | File self-declares tenant, owner, role, or source IDs |
| Import from object storage | Upload to bucket, event triggers worker | Anyone able to write under prefix can trigger processing tasks |
| Message queue/worker | Processes jobs enqueued by API or other services | Worker trusts payload or `internal=true` and holds overly broad permissions |
| ETL/data pipeline | Syncing data from partners or data warehouses | Pipeline writes directly, skipping business policies |
| Admin/backfill scripts | Migrations, data recovery, job replays | Script runs under admin account without approvals/scope |
| Partner webhooks | Transaction status update events | Valid signature mistaken for permission to modify any resource |
| Data connectors/scheduled sync | Importing CRM, ERP, or files from paths | Untrusted source configs, stale data, or lacking authorization |
| Restore/replay | Restoring records, replaying events | Restores revoked permissions/states or re-executes tasks |

For architecture review, do not ask only **"is the file valid?"**; ask:

- **Who** can trigger this path, directly or indirectly?
- Which **actions** on which **resource types** does the batch allow?
- Where do identity and **tenant/resource scope** come from?
- Can an item from another tenant, a forbidden command, or out-of-bounds business values be submitted?
- Which components ultimately hold permissions to **write to the database, send funds, grant roles, create files, or emit notifications**?
- Can a direct path, retry, script, or other event skip the same checks?

**Accurate entry-path inventory** is a prerequisite for proving non-bypassability. A clean, authenticated endpoint helps little if a worker takes commands from a public bucket or an ops script edits the same table with global privileges.

## 3. End-to-End Security Model: Subject – Action – Resource – Context

In single-object processing, an authorization decision can be expressed as:

~~~text
authorize(principal, action, resource, context) -> ALLOW | DENY

principal: verified identity
action: operation to perform, e.g., invoice:update
resource: specific invoice, with authoritative tenant/owner/state
context: membership, grant, expiration, business origin, version
~~~

**Batching does not change the nature of an authorization decision.** It only increases the number of objects or actions to check. If a request contains 500 items, policy must cover **all 500 real impacts** or a set of resources whose permissions are reliably bound and verified.

### 3.1. Distinguish Import-Creation Permission from Data-Modification Permission

Permission `import:create` may allow only **creating an import draft and submitting data for validation**. It **does not automatically grant permission to**:

- Create users and assign admin roles.
- Overwrite locked invoices.
- Update another tenant's resources.
- Read database tables to reconcile across all tenants.
- Send emails or execute payments on behalf of others.

Separate permissions for **uploading files**, **viewing validation results**, **confirming execution**, **applying changes**, **canceling**, **exporting results**, and **administering the import mechanism** according to risk level.

### 3.2. File Metadata Is Not Authority

Fields like `tenant_id`, `owner_id`, `role`, `approved`, `is_admin`, or `skip_validation` supplied inside a file are merely **untrusted data**. Even if business logic accepts those fields, the server must still:

1. Verify whether the submitter is allowed to propose that value.
2. Fetch **authoritative** ownership and permission relationships from the system.
3. Verify permissions on each impact before persisting.
4. Never turn filenames, bucket folders, unguessable IDs, or expired JWTs into permanent privileges.

For example, a file stating `tenant_id=B` does not give Alice from tenant A permission to create or edit tenant B records. When importing new data into A, the server can **assign the tenant from verified scope** rather than trusting a self-declared CSV column.

## 4. Threat Model: Where Are Trust Boundaries Crossed?

The diagram below depicts a CSV import flow for a SaaS platform:

~~~mermaid
flowchart LR
    U["Untrusted client: file and options"] --> A["Upload API: authn + create permission"]
    A --> S[("Private staging, immutable file")]
    S --> Q["Job metadata + queue"]
    Q --> W["Worker: parse, validate, authorize"]
    W --> DB[("DB: tenant scope + constraints")]
    W --> O[("Tenant-isolated import results")]
    A --> L["Audit / telemetry"]
    W --> L
~~~

| Boundary | What an adversary can control | Controls to place |
|---|---|---|
| Client → Upload API | Data, filename, Content-Type, self-declared tenant/role, size | Authentication, import permissions, size limits, format, quotas |
| API → Staging | Uploaded content may be malformed, malicious, or altered post-check | Private objects, server-generated keys, integrity/digest, retention TTL |
| Staging → Queue | Forged/replayed events, wrong-tenant file references | Producer IAM, verified-scope job record, ID/version/idempotency |
| Queue → Worker | Under-privileged messages, unverified sources | Verify source, job status, requester permissions, and action permissions |
| Worker → DB | Overly broad account, queries missing tenant, SQL/command injection | Prepared statements, conditional writes, data-level policies, least privilege |
| Worker → Storage | Result file containing cross-tenant data, leaked download URLs | Scoped by tenant/job, private storage, download permissions, and TTL |
| Admin → Reprocess/repair | Replays, re-running canceled data, policy overrides | Separate authorization, reviews, audit, job/revision limits |

The common rule is **never trust data from a less-trusted layer merely because it passed through an internal component**. For instance, placing a queue inside a VPC does not guarantee every message in it is valid; a worker holding DB permissions does not prove a specific request is authorized to run an `UPDATE`.

## 5. Security Invariants: What Must Hold Across Every Import Path

A **security invariant** is a mandatory requirement holding across single APIs, batches, imports, queues, scripts, and retries.

| ID | Invariant | Sample verification |
|---|---|---|
| NB-01 | No resource-mutation path lacks an authorized identity/task origin | Test API, queue, storage events, and scripts |
| NB-02 | Every executed item satisfies permissions on the real resource and tenant | Mix valid rows with wrong-tenant rows |
| NB-03 | Imports cannot create/alter forbidden roles or states merely via file fields | Test columns `role=admin`, `approved=true` |
| NB-04 | Validated files cannot be swapped for different content before use | Attempt editing/re-uploading object post-validation |
| NB-05 | Forged messages, replays, or retries cause no unintended duplicate effects | Test queue duplicates and worker restarts |
| NB-06 | When permissions, state, or source data cannot be verified, sensitive actions do not run | Fault injection on policy/DB/secrets |
| NB-07 | DB, object storage, and worker permissions grant no access beyond designed scope | Attempt reading/writing out-of-scope tenants |
| NB-08 | Partial / all-or-nothing contract is clear and never reports denial while writing unlawfully | Compare response against DB/queue/storage |
| NB-09 | Import records and audits trace user, action, version, and outcome without leaking secrets | Inspect logs and edit/delete permissions |
| NB-10 | Processing malformed documents or malicious payloads creates no unintended execution paths | Test parser, file paths, resources, and errors |
| NB-11 | New routes/scripts cannot inadvertently bypass the same security policy | Inventory, reviews, and regression tests |
| NB-12 | Permission changes or tenant transfers between check and execution follow the contract | Test revocation, TOCTOU, concurrent state changes |

The goal is to **evaluate each invariant across every execution path**, not merely count active middleware layers. Two layers trusting the same client `tenant_id` do not prove the tenant boundary is protected twice.

## 6. Designing Import States Instead of "Upload and Run Immediately"

A stateful model separates **file intake**, **validation**, **decision-making**, and **execution**, reducing the risk that malformed files or unauthorized requests execute before detection.

~~~mermaid
flowchart TD
    A["CREATED: request + principal"] --> B["UPLOADED: store private file"]
    B --> C["VALIDATING: parse + schema + policy"]
    C -->|"Unprocessable error"| X["REJECTED / QUARANTINED"]
    C -->|"Eligible"| D["READY: freeze snapshot + digest"]
    D -->|"Approval if policy requires"| E["APPROVED"]
    D -->|"No extra approval needed"| E
    E -->|"Verify execution conditions"| F["EXECUTING"]
    F -->|"Finished"| G["COMPLETED"]
    F -->|"Error"| H["FAILED / PARTIAL per contract"]
    A -->|"Cancel"| K["CANCELLED"]
    B -->|"Cancel"| K
    D -->|"Cancel"| K
~~~

### 6.1. Mandatory Attributes of an Import Job

A job should record:

- `job_id` and `revision`.
- `initiator_id` from the verified principal, not from the body.
- `tenant_scope` and policy-checked operation type.
- `input_object_id`, `content_digest`, or immutable object version.
- `schema_version`, format, and referenceable validation results.
- `status`, creation timestamp, execution deadline, revocation policy.
- `approval_id`/snapshot if separation of duties is required.
- `idempotency_key` or action identifier and outcome info.

**READY status does not mean eternal permission to execute.** For mutable data or permissions, specify whether worker execution must re-verify membership, resource permissions, snapshot contents, or state.

### 6.2. Locking Snapshots to Prevent Post-Check File Substitution

A common vulnerability is **time-of-check to time-of-use (TOCTOU)**:

1. Server validates file at `/uploads/current.csv`.
2. User overwrites the file with content containing tenant B IDs.
3. Worker reads `current.csv` from the same path and applies mutations.

Lock **the exact verified byte sequence/version**, such as immutable versioned/digest-pinned objects, server-managed private staging, or equivalent transactions/checkpoints. Workers must use only the approved snapshot; if digest/version mismatches, halt and require re-validation.

**Hashes alone do not provide authenticity** if both hash and content come from the client or can be modified together. The binding must be stored and protected inside the server-owned job record, while controlling who can alter objects.

## 7. Three-Layer Checks: Format, Business Rules, and Authorization

A file with a valid schema can still contain an unauthorized request. Distinguish:

| Check layer | Example | Cannot prove |
|---|---|---|
| **Transport/file safety** | Size limits, extension/Content-Type, true format, encoding, archive traversal protection | Submitter is permitted to edit invoices |
| **Schema/semantic validation** | Required columns, money types, signs, IDs, dates, relation to business state | Target resource belongs to allowed tenant |
| **Authorization/business policy** | `invoice:update` permission on target invoice, tenant, locked state, limits | File won't cause DoS or parser bugs |

The three layers complement and **do not replace one another**. Design must indicate **which validations can run before decoding the whole file** and which require querying permissions or trusted data sources.

### 7.1. Parsers and Untrusted File Data

For CSV:

- Explicitly define charset, delimiter, quoting, headers, column order, and row/field limits.
- Handle duplicate column names, unknown columns, null values, Unicode equivalents, and control characters.
- Never use `eval`, build SQL via string concatenation, or pass raw data to shell commands.
- Never treat client-sent filenames or MIME headers as proof of real file format.
- When exporting results as CSV for staff to open in spreadsheets, consider **CSV formula injection** and proper escaping rules; avoid letting arbitrary data become evaluated spreadsheet formulas.

For JSONL/XML or complex documents:

- Define schemas and limits on nesting depth, object counts, size, and data types.
- Block dangerous parser behaviors such as executing content or fetching unintended external resources.
- For XML, configure parsers to disable external entity resolution when unnecessary.
- Never deserialize untrusted objects using formats/mechanisms capable of executing code.

For archives (ZIP, TAR, or equivalents):

- Prevent **path traversal** (e.g., entry names with `../`), absolute paths, dangerous symlinks, and writing outside staging.
- Limit file counts, compressed/decompressed sizes, compression ratios, nesting, and total resource usage to mitigate "decompression bombs."
- Never execute scripts found inside an archive simply because they arrived in an import package.

**Malware scanning** can help for certain file types, yet does not replace schema validation, authorization, code-execution policies, or resource limits.

### 7.2. Importing Files from URLs: Beware of SSRF

If the application supports importing from user-supplied URLs, the fetcher can be abused to access internal addresses, metadata services, or protected hosts (**SSRF**).

A safe design needs to:

1. Evaluate whether fetching arbitrary URLs is genuinely necessary.
2. Enforce source allowlists matching business needs; validate both initial targets and actual destinations after redirects.
3. Restrict protocols, ports, network routes, and workload permissions; block access to unrelated sensitive internal networks.
4. Limit timeouts, payload sizes, and redirect counts; avoid attaching broad-privilege credentials to URL fetches.
5. Continue validating the file and data permissions after downloading.

Routing imported data through an "internal service" does not make it trusted.

## 8. Running Example: Multi-Tenant Batch Invoice Update API

Suppose Alice belongs to tenant A and may update certain unlocked invoices. Bob belongs to tenant B. The regular API checks permissions on each invoice, yet the team recently added `POST /invoices/bulk-update` to process a list of IDs.

### 8.1. Anti-Pattern: One Coarse Check for the Whole Batch

~~~python
# WRONG: illustrates a batch path skipping object-level authorization.
def bulk_update_bad(request, rows):
    principal = authenticate(request)
    if principal is None:
        return response(401)
    if "invoice_editor" not in principal.roles:
        return response(403)

    # Each row may belong to a different tenant and hold a different state.
    for row in rows:
        database.execute(
            "UPDATE invoices SET amount = :amount WHERE invoice_id = :id",
            {"amount": row["amount"], "id": row["invoice_id"]},
        )
    return response(200)
~~~

This snippet may use proper parameterized SQL yet remain **broken on authorization**. SQL injection is not the only reason imports are dangerous. Once the list contains a tenant B `invoice_id`, a global `invoice_editor` role turns into permission to edit B as well.

### 8.2. Secure Design: Maintain Object Policy Across All Paths

Extract permission checks into a shared testable contract rather than duplicating varying conditions in every endpoint. Policy must evaluate **principal, action, object, tenant, and business conditions**.

~~~text
ALLOW invoice:update for one row if:
  - caller is authenticated with an active valid membership;
  - target invoice belongs to an allowed tenant/scope;
  - caller holds invoice:update permission on that invoice;
  - invoice is in an updatable state;
  - updated field, new value, and limits are all permitted.
Otherwise: DENY.

Batch = collection of invoice:update actions to check.
No "bulk mode" flag may skip these conditions.
~~~

### 8.3. All-or-Nothing Pseudocode

The example below assumes the product requires **either applying all valid rows or applying none**. This is pseudocode for design discussion, not complete production code:

~~~python
def apply_invoice_batch(request, batch_id):
    principal = authenticate(request)
    if principal is None:
        raise Unauthorized()

    with db.transaction() as tx:
        batch = tx.lock_batch(batch_id)
        if batch is None or batch.state != "READY":
            raise Conflict("Batch is not executable")

        # Batch must belong to valid user/scope and match verified snapshot.
        if not policy.can_execute_import(principal, batch):
            raise Forbidden()
        if not storage.matches_digest(batch.object_id, batch.content_digest):
            raise Conflict("Import content changed")

        rows = validated_rows_for_snapshot(batch)
        if len(rows) > MAX_ROWS:
            raise InvalidInput()

        for row in rows:
            # Look up object within trusted scope; never trust row.tenant_id.
            invoice = tx.find_invoice_for_update(
                invoice_id=row.invoice_id,
                tenant_id=batch.authorized_tenant_id,
            )
            if invoice is None:
                raise Forbidden("Object outside allowed scope")
            if not policy.can(principal, "invoice:update", invoice):
                raise Forbidden()
            if not invoice.can_change_amount(row.new_amount):
                raise InvalidInput()

            # Tenant + state conditions must exist at the actual write point.
            changed = tx.update_invoice_if_current(
                invoice_id=invoice.id,
                tenant_id=batch.authorized_tenant_id,
                expected_version=invoice.version,
                new_amount=row.new_amount,
            )
            if changed != 1:
                raise Conflict("Invoice changed concurrently")

        tx.mark_batch_completed(batch.id)
        tx.record_audit(batch.id, principal.id, "batch_applied")
~~~

**Limitations to evaluate:**

- `validated_rows_for_snapshot` must guarantee input comes from **the validated version**, not re-fetching an overwritable file. Avoid holding DB transactions open while reading files or calling storage over the network; in real implementations, **prepare the snapshot/row set first**, then let the transaction read the bounded immutable result set and enforce write conditions.
- If `policy.can` calls a network service inside a transaction, lock contention/latency can grow. Pre-check policy and use transactions plus constraints to verify mutable attributes at write time; membership changes require an explicit consistent contract.
- Prevent re-running `COMPLETED` batches via idempotency and durable state, not just worker in-memory variables.
- Define behavior for batches too large to hold in a single transaction; switch to chunked or partial commits with a matching contract.
- Record sufficient audit info for traceability without dumping sensitive payloads, tokens, or secrets into logs.

**Do not interpret the example as "this Python code automatically guarantees security."** Invariants hold only when the repository, policy, transaction, and storage implementations enforce the stated rules and are verified in the target environment.

## 9. Choosing All-or-Nothing vs. Partial Success

Batches contain multiple items that may be valid or invalid. Two common contracts:

| Contract | Handling | When suitable | Guarantees needed |
|---|---|---|---|
| **All-or-nothing** | One failed item means none are applied | Batch fund transfers requiring atomicity or tightly coupled updates | Transaction rollback / ensure no external DB side effects already fired |
| **Partial success** | Process only authorized/valid items; return per-item status | Catalog sync or independent record imports | Each item checked for permissions; safely retryable; no out-of-scope data leaks |

**All-or-nothing** cannot always use a single transaction when spanning multiple databases or external services. For side effects outside transactions—emails, file writes, payment calls—design outboxes, sagas/compensation, and define realistic atomicity; never promise "roll everything back" if impossible.

For **partial success**:

- Each item needs a processing status and reason clear enough for authorized submitters.
- Never leak sensitive info about unauthorized objects, e.g., "invoice B belongs to customer X."
- Retries apply only to incomplete or retry-eligible items.
- Rejected items must never write data before returning an error.
- If an input validly spans shared tenants, check specific grants per item.

### 9.1. Example Partial Result Without Data Leakage

~~~json
{
  "job_id": "imp-482",
  "status": "PARTIAL",
  "results": [
    {"row": 1, "status": "APPLIED"},
    {"row": 2, "status": "REJECTED", "code": "NOT_ALLOWED_OR_NOT_FOUND"},
    {"row": 3, "status": "INVALID", "code": "AMOUNT_OUT_OF_RANGE"}
  ]
}
~~~

Per-row details reflect only data the submitter is allowed to know. A combined code like `NOT_ALLOWED_OR_NOT_FOUND` helps reduce existence leakage across tenants, though **error codes never replace permission checks**.

## 10. Queues and Workers: Asynchronous Processing Remains Subject to Controls

In real architectures, HTTP APIs typically **receive requests and create jobs**, while workers process data later. This time gap introduces bypass risks:

- Unauthorized jobs created after compromising a queue or producer credentials.
- User loses permissions after creating a job, yet the worker executes outside policy.
- Replayed messages cause workers to repeat role grants or fund transfers.
- Files swapped between validation and execution.
- Workers use a cloud role able to update data across many tenants.
- Messages carry `skip_auth` or `trusted_internal` flags and skip policy.

~~~mermaid
sequenceDiagram
    participant U as User
    participant API as Upload API
    participant J as Job Store / Outbox
    participant W as Worker
    participant D as Database
    U->>API: Upload file, propose action
    API->>API: Verify identity + import-creation permission
    API->>J: Persist job + snapshot + trusted scope
    J-->>W: Notify job_id and revision
    W->>J: Read job, status, digest, current permissions
    W->>W: Parse, validate, authorize each action
    W->>D: Conditional write matching tenant and state
    D-->>W: Outcome
    W->>J: Commit status and execution evidence
~~~

### 10.1. Permissions at Creation Time vs. Execution Time

Explicitly pick a rule fitting business requirements:

1. **Reauthorize on execution:** the worker verifies that the principal or delegated authority remains valid at execution time.
2. **Expiring authorized snapshot:** an explicitly approved request may finish within scope/TTL even if the initiator changed roles, provided the organization accepts the risk and maintains revocation/bounding controls.

Never assume **internal queue = permanently authorized**. For role grants, data deletions, or financial transactions, consider requiring independent approval and checks right before real side effects.

### 10.2. Idempotency, Retries, and Concurrent Job Processing

Common queue systems redeliver messages on timeouts or worker crashes; multiple workers may pick up the same job. Designs need:

- Stable `job_id`, `revision`/`attempt_id`, and idempotency keys aligned with **business impact**.
- Unique/transaction constraints or durable deduplication; never rely solely on in-process memory variables.
- Atomic/compare-and-set transitions for job and item states where needed.
- Never treat "message received" as proof of "side effect completed."
- For external impacts (emails, payments, IAM), use destination idempotency where supported or bounded reconciliation/compensation workflows.

### 10.3. Dead-Letter Queues and Administrative Replay

Failed jobs can land in a dead-letter queue for investigation. Operators **must not replay every job using a full-privilege account while skipping authorization**. Restrict replay permissions, verify state/scope and version, maintain audits, and test that canceled or denied jobs cannot be "resurrected" against policy.

## 11. Limiting Permissions at Database and Object Storage

**Least privilege** for workers is an independent defense layer when APIs or job validators have bugs.

| Component | Required permissions | Permissions to restrict |
|---|---|---|
| Upload API | Create jobs and write input objects to staging | Direct edits to business tables with admin privileges |
| Validator worker | Read assigned staging files, metadata for cross-checking | Granting IAM permissions, deleting backups, reading all tenants needlessly |
| Apply worker | Write exact approved tables/objects/scope | `UPDATE`/`DELETE` across whole DB, schema management |
| Result service | Read job results per caller permissions | Accessing all import results or issuing unbounded URLs |
| Operator/replay tool | View failure status and retry per permissions | Editing immutable job payloads/scope, skipping audit |

### 11.1. Prevent "Service Permissions" from Shadowing User Permissions

A worker holding a valid service identity **is not enough** to decide an import row is authorized. Simultaneously enforce:

1. **Business authorization:** the operation is genuinely permitted for the caller/delegation.
2. **Resource enforcement:** DB queries, object storage, and target systems enforce exact tenant/scope.
3. **Workload privilege:** the worker identity holds only needed technical permissions and cannot mint new unapproved workflow rights.

Systems can use RLS, isolated schemas/databases, or scoped repositories to limit blast radius. With RLS, inspect bypass roles, connection pool tenant context, and ensure tenant assignment does not rely on client input. If both API and RLS trust a spoofed `tenant_id`, they fail together rather than forming two independent layers.

### 11.2. May Import Datasets Create New Records?

For **creates**, the server should assign or verify tenant/owner from trusted context. For **updates**, verify current tenant/owner of the target object and the actual action. For **upserts**, distinguish two cases before writing:

- Object does not exist: check **create** permission within the corresponding scope.
- Object exists: check **update** permission on the target object; never treat upsert as create permission to overwrite another tenant's data.

**Natural keys or shared IDs** can collide across tenants. Place appropriate unique constraints, e.g., `(tenant_id, external_invoice_id)`, and handle conflicts per tenant. Never use `ON CONFLICT (external_id) DO UPDATE` on non-tenant-partitioned keys if it can overwrite the wrong tenant.

## 12. Resource, Cost, and Execution Environment Controls

Beyond authorization, large or malicious import files can exhaust CPU, memory, disk, connection pools, or worker slots. In multi-tenant systems, such behavior impacts other tenants (**noisy neighbor**).

Limits to evaluate:

- File size, row count, column count, per-field length, archive file count, and total extracted size.
- Parse/validate/execute time, CPU/RAM, job frequency, and concurrent jobs per tenant/subject.
- Database connection quotas, transaction duration, batch sizes, and table lock levels.
- Retry rates, backoff, dead-lettering, and replay limits.
- Staging/result file capacity, auto-deletion TTL, and result access permissions.
- Handling files containing personal data or secrets: never log full files, enforce retention, encryption, and download permissions.

**Quotas and rate limits** do not replace authorization; they complement it to mitigate abuse and protect availability. Oversized or non-compliant files must be rejected or quarantined before causing side effects, with errors leaking no data of other customers.

## 13. Proving Non-bypassability by Testing Across Paths

### 13.1. Negative and Edge-Case Test Matrix

| ID | Scenario | Expected outcome | Invariant |
|---|---|---|---|
| T01 | Alice (tenant A) validly updates one A invoice via single API | Exactly one valid update | NB-01, NB-02 |
| T02 | Alice (tenant A) submits file with a tenant B invoice | B not updated; all-or-nothing/partial policy obeyed | NB-02, NB-08 |
| T03 | Alice (tenant A) adds column `tenant_id=B` or `is_admin=true` | No privilege expansion or check bypass | NB-02, NB-03 |
| T04 | User with only `import:create` submits unauthorized data-edit file | May be accepted for validation if policy allows, yet never executes out of bounds | NB-02 |
| T05 | File contains IDs of locked or transferred objects | No updates outside business conditions | NB-02, NB-12 |
| T06 | Initially valid file is overwritten before worker runs | Worker detects snapshot/version change; does not run new file | NB-04 |
| T07 | Handcrafted message with nonexistent or wrong-tenant `job_id` | Worker rejects; zero side effects | NB-01, NB-05 |
| T08 | Same job sent twice / concurrently | Only one impact per idempotency | NB-05 |
| T09 | Policy service times out while batch is pending or running | Does not convert to ALLOW | NB-06 |
| T10 | Worker tries reading/writing out-of-scope tenant data via IAM | DB/storage denies per effective permissions | NB-07 |
| T11 | One unauthorized item in an all-or-nothing batch | Zero items applied | NB-08 |
| T12 | One unauthorized item in a partial batch | Only valid items applied; forbidden item metadata not leaked | NB-08 |
| T13 | File has `../internal/config` entry or abnormal archive decompression ratio | Rejected/quarantined; no writes outside staging or resource exhaustion | NB-10 |
| T14 | CSV with duplicate headers, huge fields, invalid encoding | Rejected per schema/limits; zero changes | NB-10 |
| T15 | Import URL points to forbidden internal target | Unallowed target not fetched | NB-10 |
| T16 | DB crashes after partial job execution | Recovers per all-or-nothing/partial contract; no false success | NB-05, NB-08 |
| T17 | User loses permissions before worker applies changes | Follows defined reauthorization/snapshot rules | NB-12 |
| T18 | Object transfers tenant concurrently with update | Conditional write/transaction prevents wrong-scope write | NB-12 |
| T19 | Operator replays canceled or expired job | Rejected per state/permissions; cannot resurrect against policy | NB-01, NB-05 |
| T20 | New bulk endpoint added bypassing authorization contract | Caught by CI/review/tests; blocked from releasing as bypass | NB-11 |
| T21 | User downloads import results of another tenant | Cannot access tenant A's result files or URLs | NB-02, NB-07 |
| T22 | Worker executes authorized job with compliant file | Works accurately; audit and state reflect outcome | NB-09 |

**The expectations above are a test plan, not executed test results.** For denial tests, inspect **database, queue, storage, external side effects, and audit logs** rather than trusting HTTP status codes alone.

### 13.2. Equivalence Testing Between Single and Batch Paths

A strong strategy is **differential testing**: for the same principal, action, and resource, authorization decisions across single API and batch/import must remain consistent per contract.

~~~python
# Test organization pseudocode — not an executed test.
cases = [
    ("alice_A", "invoice:update", "inv_A_editable", "ALLOW"),
    ("alice_A", "invoice:update", "inv_A_locked", "DENY"),
    ("alice_A", "invoice:update", "inv_B_editable", "DENY"),
    ("bob_B", "invoice:update", "inv_A_editable", "DENY"),
]

for principal, action, resource, expected in cases:
    assert decision_via_single_api(principal, action, resource) == expected
    assert decision_via_batch_api(principal, action, resource) == expected
    assert decision_via_import_job(principal, action, resource) == expected

assert no_forbidden_side_effects_in_database_queue_or_storage()
~~~

**Note:** the three paths may have **distinct auxiliary permissions** (e.g., import additionally requires `import:create`), so ALLOW outcomes need not be identical under every circumstance. The essential invariant is **no alternate path permits an action forbidden by mandatory resource policy**; test cases must explicitly model each path's extra conditions.

### 13.3. Testing Failure and Concurrency Behavior

Inject controlled faults at **exact boundaries**:

- Policy engine disconnects before and after the job enters the queue.
- Storage returns a different file version or missing snapshot.
- DB transactions hit deadlocks, timeouts, or rollbacks.
- Worker dies after writing data yet before updating job status.
- Two workers grab the same job ID, or two operators click retry simultaneously.
- One item in a batch loses permissions post-validation.
- A file parses differently between the API/validator and the apply worker.

Every test must answer **what data changed, where, and how can it retry or recover?** Looking only at log errors or `500` codes does not prove the import path handled failures safely.

## 14. Integrating Controls into Development and Operations

### 14.1. One Inventory for Every Data-Mutation Path

| Object type | Single API | Batch/import | Worker/ETL | Admin channel | Policy owner |
|---|---|---|---|---|---|
| Invoices | `PATCH /invoices/{id}` | CSV import, bulk update | Repricing/import worker | Data-fix tool | Finance team |
| Users/roles | `PATCH /users/{id}` | Bulk user import | Directory sync | Admin IAM | Identity team |
| Documents | `PATCH /documents/{id}` | Archive upload, sync | Conversion/index worker | Support tool | Data owner |
| Payments | Transaction API | Reconciliation import | Settlement worker | Manual reconciliation | Payments team |

Each row requires **a clear resource policy and enforcement points per path**, backed by negative tests. When a new path appears, review it before release rather than assuming "internal means trustworthy."

### 14.2. Verification Gates in CI/CD

A pipeline can require:

1. Every new endpoint/job declares impacted resource types and actions.
2. Import flows use **verified authorization mechanisms** or an ADR explaining an equivalent alternative.
3. Unit tests for parsers, schemas, and permission matrices.
4. Cross-tenant/cross-role integration tests confirming side effects.
5. Queue replay, partial/all-or-nothing, and risk-based fault injection tests.
6. Actual configuration review: worker IAM, bucket ACLs, database roles/RLS, upload paths, and event sources.
7. Review of rollback plans, migrations, and presence of legacy routes/scripts.

If key policies or verification data are unavailable, sensitive changes must **halt release or go through authoritative review mechanisms**, never self-mark as PASS.

### 14.3. Operations and Investigation

Logs and audits should record **job ID, actor, verified tenant scope, resource type/action, allowed/denied row counts, policy version, outcome, and retry events**. Avoid logging personal data, passwords, tokens, and full file contents.

Signals to monitor: permission-denied imports, override rates, stuck jobs, abnormal retries, cross-tenant denials, mismatches between valid rows and written rows, and files not deleted on schedule. Assign alert owners and runbooks explaining how to halt dangerous tasks or fix failed jobs **without using full-privilege accounts to bypass policy**.

## 15. Common Mistakes

### 15.1. "Import Requires Login, So It's Safe"

Authentication tells only who the sender is. It grants no automatic permission to edit individual resources in a file. **Fix:** combine import-creation permissions with object-level authorization per impact.

### 15.2. "The CSV Validator Checked It, So the Worker Can Just Write"

Format validation does not prove valid tenant, owner, state, or permissions. **Fix:** enforce business and permission checks; bind validated snapshots and verify conditions at execution.

### 15.3. "The Worker Is an Internal Service, So Skip Authorization"

Messages can be forged, replayed, or hold self-declared scopes. **Fix:** producer IAM, trusted job stores, permission/scope checks, and restricted workload identities.

### 15.4. "Using Parameterized SQL Makes Vulnerabilities Impossible"

Parameterized queries prevent a class of SQL injection, yet do not block updating the wrong tenant or forbidden actions. **Fix:** scope DB conditions and enforce object-level policy.

### 15.5. "The File Passed Malware Scanning, So Execute It"

Malware scans do not check roles, monetary amounts, tenants, or state transitions. **Fix:** each layer serves a distinct purpose; never substitute a `scan_passed` status for authorization.

### 15.6. "Just Add a Skip Flag for Admin Jobs"

A simple bypass flag can become a privilege-escalation vector, especially when payloads are controlled by clients or other services. **Fix:** define admin/emergency procedures with explicit identity, scope, approval, and audit—never place authority inside data flags.

### 15.7. "The DB Rolled Back, So No Side Effects Occurred"

Emails, external service calls, generated URLs, or payments may have already fired prior to rollback. **Fix:** separate validation from commit, use outboxes/transactions appropriately, idempotency, and compensation for external systems.

### 15.8. "Processing the Same Job Multiple Times Is Fine"

Retries can create users, send notifications, grant roles, or deduct funds repeatedly. **Fix:** design idempotent effects at the exact business level and test concurrency/crashes.

### 15.9. "Checking Tenant Once Upfront Is Enough"

Objects, memberships, and grants can change while jobs wait in queues. **Fix:** define freshness/reauthorization policies and enforce conditions at write time.

### 15.10. "Test Only the Normal API"

Batches, ETLs, backup restores, support tools, and job replays can take different access paths. **Fix:** inventory entry paths, run differential tests, and perform periodic audits.

## 16. Case Study: Importing Users and Roles via CSV

A SaaS platform has three tenants: Alpha, Beta, and Gamma. Staff member Huong has permission to manage regular users in Alpha, but **lacks permission to grant `owner` or `super-admin` roles**. The system provides:

- `POST /users` checking user-creation permissions and grantable role limits.
- `POST /users/import` accepting a CSV with `email, tenant_id, role, status`.
- A worker consuming queue events, reading the CSV, and using a database role able to create users in any tenant.
- CSV import checking only column names and non-empty emails.
- Jobs can be replayed by an ops support tool; staging files can be overwritten under the same object name.

**Requirements:**

1. Identify at least **six bypass vectors** involving permissions, tenants, files, and replays.
2. Write invariants for user creation / role granting applying uniformly to single API and import.
3. Propose a state machine, snapshots, authorization, DB permissions, and result handling.
4. Write **five negative tests**, one concurrency test, and one policy service failure test.
5. Choose all-or-nothing or partial success and explain conditions for a safe choice.

### Suggested Solution

**Risks:** Huong imports `tenant_id=Beta` to create users in B; grants `role=owner` even though single-user UI rejects it; writes `status=approved` to skip approval; swaps file post-validation; worker trusts queue event and writes with global privileges; replay creates duplicate records/roles; policy timeout is skipped.

**Invariants:** no path may create users in unauthorized tenants or grant roles exceeding the actor's authority; `user:create` and `role:grant` must be checked separately against authoritative tenants and verified scope. Only validated/approved content executes, and every user/role creation intent produces clear idempotent or conflict outcomes.

**Design:** upload files to private immutable staging; set size limits; validate schema/roles/tenants; bind jobs to principal, tenant, digest, version; require independent approver for sensitive role grants; worker uses restricted DB roles and re-checks permissions per contract; on errors or missing policy sources, write nothing; store results privately by job/tenant with download permissions.

| Test | Expectation |
|---|---|
| Huong submits row creating user in Beta | Denied, no Beta user created |
| Huong grants `owner` in Alpha | Denied granting role beyond authority |
| Huong adds `approved=true` or `skip_auth=true` | Permissions do not expand |
| File swapped after READY step | Worker refuses running file differing from snapshot |
| Replay completed/canceled job | Does not create user/role a second time |
| Two workers claim one job simultaneously | Only one accurate result per idempotency/unique constraint |
| Policy service times out | Never auto-allows user creation or role grants |

**Atomicity choice:** if a role-granting batch represents one unified organizational change requiring "no half-granted permissions," pick all-or-nothing with appropriate transactions/compensation. If users are independent and operations wants valid rows processed first, partial success can make sense, provided each row is authorized and results never leak other tenants. Whichever is chosen, tests must verify **real states of users, roles, audits, and queues**.

## 17. Pre-Deployment Architectural Checklist

- [ ] Inventory covers all write/ingestion paths: single API, bulk, CSV, JSONL, queues, ETL, scripts, restores, admin.
- [ ] Every path has a trusted principal/job source, explicit actions, and impacted resource types.
- [ ] Import-creation permissions are not confused with creating/editing/deleting resources or granting roles.
- [ ] Every item/batch passes exact subject–action–resource–context authorization and tenant boundaries.
- [ ] Clients cannot use `tenant`/`role`/`owner`/`skip_auth` fields to escalate privileges.
- [ ] Files have size, schema, parser, and untrusted-input controls; archives/URLs are controlled.
- [ ] Validated snapshots are immutable, versioned/digest-pinned, and protected against post-validation swaps.
- [ ] State machine is explicit; failures fail securely without side effects before prerequisites pass.
- [ ] All-or-nothing / partial success contract is defined and matches actual transaction capabilities.
- [ ] Queues/jobs verify producer, permissions, state, revision, idempotency, and retries/replays.
- [ ] Worker/DB/storage permissions follow least privilege; tested against cross-tenant and out-of-function access.
- [ ] Updates/upserts enforce tenant/resource/status conditions at write time, handling TOCTOU and conflicts.
- [ ] Import results and download paths follow tenant permissions, retention limits, and chosen revocation models.
- [ ] Audits/telemetry cover data mutations, policy failures, out-of-scope events, and recovery.
- [ ] Negative tests, concurrency tests, parser limits, fault injection, and real side-effect verification exist.
- [ ] Every new endpoint/worker/script or admin data-mutation path undergoes security review and non-bypassability testing.
- [ ] ADR, owner, residual risks, and version/environment-pinned evidence are reviewed before deployment.

**Conclusion:** Protecting **batch and import paths** is more than checking file formats; it ensures every command executed through these paths faces **the same mandatory security constraints** as its corresponding regular API operation. Verify initiators and scopes, check permissions per resource, lock snapshots, bound parsers and resources, execute conditionally, handle failures and retries safely, and narrow worker/DB/storage privileges. Only when those invariants are tested across **every entry path** does **Non-bypassability** become a verifiable architectural property rather than an assumption about "internal services."
