# Export field allowlist: list of fields permitted for export

## 1. Permission to view a list does not automatically allow exporting all attributes

A list API returns only the record code, amount, and state. The export feature, however, uses reflection to write every entity attribute to a file. The result ends up containing emails, recipient bank accounts, internal notes, or role relationships that the UI never exposed.

Another version deletes sensitive columns from the visible sheet while keeping them in a hidden sheet or template metadata. Just because a user does not see them immediately does not mean the data was removed from the artifact.

**Export field allowlist** is the catalog of fields and representations that the server permits to be included in an export type within a specific authoritative context.

The goal is to prevent unauthorized data from entering the file or related surfaces, rather than exporting broadly and trying to hide it at the end.

In business logic security, exports often aggregate large amounts of data into an artifact that is easy to store and forward. Therefore, boundaries must cover row scope, fields, job creation permission, execution permission, and result retrieval permission.

## 2. Field allowlists live inside a multi-dimensional policy

### 2.1. A field may be permitted in one context but not in another

Influencing factors can include:

- Report/export type and system-accepted business purpose.
- Tenant, actor, and permitted object scope for reading/exporting.
- Field, representation, and row-level conditions.
- Supported format and template/renderer.
- Creation, execution, and artifact download times under contract.

A client-submitted `purpose = audit` value does not create audit authorization on its own. It is only an input to be validated against policy if the product supports that purpose.

### 2.2. Separate row, field, and export action permissions

| Control layer | Question |
|---|---|
| Export request permission | Is the actor allowed to create this type of job? |
| Row scope | Which records are included? |
| Field/representation | For each row, which values and at what level of detail may be exported? |
| Execution permission | Which plan is the worker allowed to execute, and on what basis? |
| Result retrieval permission | Who may view status, metadata, and download the file? |

Correct fields on wrong rows still leak data. Correct rows with an unauthorized bank account column still leak data. Knowing a job ID does not create download permission either.

### 2.3. Do not treat an admin label as an unlimited allowlist

A tenant admin might not be allowed to read all personal or platform data. Support staff might view status without being allowed to export financial details.

Define permissions according to actual capabilities and scope. Secrets such as credentials, session tokens, recovery codes, or authentication data should not appear in general reporting exports merely because an actor holds a broad role.

## 3. Design an explicit field catalog

### 3.1. Public field IDs differ from column names or property paths

An illustrative catalog for an expense report:

| Public field ID | Exported value | Notable conditions |
|---|---|---|
| `reference` | Record code | Within permitted row scope |
| `submittedAt` | Submission timestamp per contract | Clear format/time zone |
| `amount` | Amount per report basis | Accompanied by appropriate currency/unit |
| `currency` | Currency | Do not implicitly mix different currencies |
| `state` | Selected business state | Clearly indicate snapshot/freshness |
| `requesterDisplayName` | Permitted display name | Do not serialize the entire requester object |
| `requesterEmail` | Email | Requires corresponding permission and row condition |
| `payeeAccountLast4` | Restricted representation | Not equivalent to permission to export the full account |

A real catalog should only contain capabilities intentionally supported by the product. Do not let clients submit SQL expressions, DB column names, JSON paths, or arbitrary getter names.

### 3.2. Each field must define its source and renderer

A field definition may describe:

```text
stable fieldId
display label per supported locale
data type and semantics
server-managed source/projection
supported representations
permission and row conditions
dependencies on other fields if any
format/renderer version
```

An amount field might require currency. A person's name field must not return the entire entity containing email/roles via `toString` or a JSON fallback.

Dependencies must be resolved within an authorization-checked plan; do not automatically add a private column just so a renderer can run.

### 3.3. New domain fields are not exported automatically

Do not use `entity.getProperties()`, `SELECT *`, or all enum values to build a default list. When a secure attribute is added to the domain, existing exports must continue omitting it unless an explicit decision opens that capability.

An allowlist denies new fields by default. A denylist such as "export everything except password and bankAccount" easily misses new sensitive attributes or another nested path.

### 3.4. Masking is a policy-governed representation

`payeeAccountLast4` should be treated as a distinct field/representation, not `bankAccountNumber` plus a `mask=false` flag that the client can toggle.

Hashing, tokenizing, or partially masking does not automatically make data public. You still need to assess what the remaining information allows linking or inferring, and who is allowed to receive that representation.

## 4. Request contract and field selection

### 4.1. Export request example

```http
POST /tenants/{tenantId}/expense-exports
Content-Type: application/json
Idempotency-Key: client-export-request-key

{
  "exportType": "EXPENSE_SUMMARY",
  "fields": ["reference", "amount", "currency", "state"],
  "filters": {
    "states": ["SUBMITTED", "APPROVED"]
  },
  "format": "CSV"
}
```

The target tenant is verified against the actor. Filters only narrow row scope; they do not grant permission to view the entire tenant. Fields and format are only proposed choices and must be evaluated by the server.

### 4.2. Input rules must be clear

A contract may choose:

1. If `fields` is absent, use an explicitly defined minimal default set for the export type.
2. If `fields` is present, the list must be non-empty, within element count limits, and use supported IDs.
3. Duplicate fields or fields unusable in the context are rejected per contract.
4. No wildcard `*`, arbitrary field paths, or sensitivity bypass flags.
5. Field order is the requested column order if the product supports that option.

This is a sample policy. If a project ignores unsupported fields, it must clearly state the effective fields and not generate a file that looks as though the full request was fulfilled. Do not silently export everything on empty input or parse errors.

### 4.3. Do not disclose secret fields through errors

Codes like `FIELD_NOT_EXPORTABLE` can be used for fields not accepted in the context, according to permitted disclosure rules. Do not return DB schemas or the system's full privileged catalog.

Available field lists, if exposed via a discovery endpoint, must also be filtered by export type and appropriate policy. Knowing a field ID does not grant permission to use it.

### 4.4. Per-row field permissions

An actor might be allowed to export their own email, but not every member's email. Do not treat an actor's permission for a field on one row as permission for all rows.

You may choose to accept a field only if it has a permitted representation across the entire row scope, or use a per-row policy with clearly documented masking/omission. Ensure empty values clearly distinguish absent data, restricted data, or errors; do not produce misleading reports.

The main example below checks for a valid representation over the intended scope. Row-dependent cases require a plan and writer that enforce the corresponding condition.

## 5. Java illustration: resolving the field plan server-side

The following dependencies represent the application contract. The plan is built server-side, not deserialized from a client object named "approved plan".

```java
ResolvedExportPlan resolvePlan(
        ActorContext actor,
        ExportRequestInput input) {

    ValidatedExportRequest request = inputRules.validateAndBound(input);
    ExportDefinition definition = catalog.requireExportType(
            request.exportType());

    exportPolicy.requireCanRequest(actor, definition);
    ExportRowScope rowScope = rowScopes.requireAllowedScope(
            actor, definition, request.filters());

    List<String> requestedIds = request.hasFieldSelection()
            ? request.fieldIds()
            : definition.explicitDefaultFieldIds();

    Set<String> seen = new HashSet<>();
    List<ResolvedColumn> columns = new ArrayList<>();

    for (String fieldId : requestedIds) {
        if (!seen.add(fieldId)) {
            throw new ExportInputException("DUPLICATE_EXPORT_FIELD");
        }

        FieldDefinition field = definition.requirePublicField(fieldId);
        ColumnGrant grant = fieldPolicy.requireExportableForScope(
                actor, field, rowScope);

        columns.add(columnCompiler.compile(field, grant));
    }

    return plans.freeze(
            actor.tenantId(), actor.principalId(),
            definition.version(), rowScope, columns, request.format());
}
```

Key contracts:

- Field ID length, field count, filter structure, and format are bounded before expensive work.
- `explicitDefaultFieldIds` is an intentional list, not every property/enum added in code.
- `requirePublicField` maps IDs to static/managed definitions; no reflection from client strings.
- `requireExportableForScope` evaluates the field and representation within the actual row scope, not just a generic role.
- `compile` selects server-supported extractors/renderers and leaves no arbitrary raw field read path.
- The plan fixes column order, representation, and definition version so template changes cannot automatically open additional fields.
- Resolving the plan does not guarantee permissions remain intact at job runtime or file download; lifecycle checks are needed in subsequent stages.

If there is insufficient basis to establish a mandatory field grant, do not use an empty grant to mean "unrestricted". Reject or report an error matching the cause.

## 6. Projections and writers must enforce the same allowlist

### 6.1. Do not export everything and then delete prohibited columns

Error-prone flow:

```text
load entire entity/graph
→ convert all properties to a map or workbook
→ delete a few columns from the main sheet
→ return artifact
```

Data can remain in nested fields, hidden sheets, metadata, logs, or another renderer. Denylists also easily drift as models evolve.

A cleaner approach is querying/projecting only what the plan requires, then having the writer output only the resolved columns.

### 6.2. Writer illustration restricting columns

```java
for (ExportRow row : source.readAuthorizedChunks(plan)) {
    List<ExportCell> cells = new ArrayList<>(plan.columns().size());

    for (ResolvedColumn column : plan.columns()) {
        cells.add(column.extractPermittedValue(row));
    }

    writer.writeRow(cells);
}
```

This snippet only expresses the contract. `readAuthorizedChunks` must genuinely enforce row scope; `extractPermittedValue` must use the granted renderer and conditions, without falling back to serializing the whole object on an unexpected type.

Do not add `map.putAll(entity)` after the loop, or let a hook/template append properties outside the plan.

### 6.3. Minimize data fetched from the source when possible

Fetch only the data needed to produce permitted representations. If raw data must be read for an authoritative transformation, confine it to the appropriate processing path—do not include it in debug rows, logs, or secondary artifacts.

A display-name field does not need to load and serialize the entire account relationship. A restricted representation does not grant every downstream component access to the full source.

### 6.4. Sorting, filtering, and aggregation also have separate permissions

Omitting a sensitive column from output while allowing callers to filter, sort, or group by all of its values can create an inference channel through returned rows/counts.

Output field allowlists must pair with permitted query criteria. Row scope must be applied before counts/aggregations and must not be overridden by client filters.

For aggregated fields, use only the permitted dataset and domain-accurate formulas. Do not create a seemingly harmless column that incorporates values from restricted rows.

## 7. Formats have different leakage surfaces

### 7.1. CSV and spreadsheet data

An allowlist decides which fields are exported, not whether cell contents are safe when opened in a spreadsheet application.

A text value can be interpreted as a formula by a consumer depending on its behavior. Syntactically correct CSV quoting does not automatically make every string harmless text in spreadsheets.

You need serialization policies tailored to the consumer/contract, such as explicit text cell representation where the format supports it, or handling text that could be interpreted unintentionally. Do not treat this as a reason to skip the allowlist; the two layers address different risks.

### 7.2. Workbooks can contain data outside the visible area

Control hidden sheets, hidden columns, comments, formulas, named ranges, pivot/data caches, and auxiliary parts that templates or writers might carry along.

Do not use hiding or collapsing as a mechanism to remove fields. When reusing templates, verify what stale data or links they might hold, rather than inspecting only the main sheet's headers.

### 7.3. JSON, documents, and structured reports

A JSON exporter can accidentally include full nested objects; a report can retain data in metadata or content not rendered in the main view.

Do not rely on CSS, layout, or a presentation layer to guarantee data is absent from the artifact. Renderers must use the same projection/allowlist and avoid embedding unnecessary source objects.

### 7.4. Headers and filenames are also output data

Use controlled column labels, supported locales/formats, and properly generated/sanitized filenames. Do not let callers use a field name as a resource path or a renderer expression.

Do not put emails, payout accounts, or confidential data into filenames/URLs merely for search convenience without appropriate need and authorization.

## 8. Asynchronous jobs and permission changes during export

### 8.1. Record a deterministic specification

The job must reference the tenant, actual requester, export type, row scope/selection, filters, field order, representations, format, and relevant definition/renderer versions.

If using idempotency, the fingerprint must reflect meaningful choices. Reusing a key while switching from a restricted field to a full field must not produce a new artifact outside contract.

Do not let a worker read the current entity and include all fields just because an older plan lacks a new attribute.

### 8.2. Workers must not use their broad privileges to open up data

A service may access multiple tenants for technical reasons, but each job must remain bound to an accepted plan and specific authority.

The consumer must verify the job/message origin, tenant, and corresponding artifact/operation. A self-declared `actorId`, field list, or scope in a message is not a valid grant on its own.

### 8.3. Pattern requiring re-checking current permissions

In this lesson's model, at job execution time the worker must re-establish export request permissions, row/field grants, and current conditions per contract. If a field is no longer allowed, the job must not export that field using service privileges.

You may choose to fail the entire job or produce a restricted representation if the contract explicitly supports it. The strict pattern chooses not to publish an artifact if the requested plan is no longer permitted; do not silently produce a partial report while claiming it is complete.

If the product uses a time-bounded delegation fixed at job intake, clearly document which conditions are preserved and its limits. Do not assume every export job is an indefinite read right.

### 8.4. Chunking does not automatically solve mid-flight revocation

Long-running jobs can encounter membership, ownership, or field policy changes between chunks. Know which data snapshot is used and at which point/time permissions are checked.

You can check relevant versions/epochs at boundaries per design, but a single final recheck does not automatically provide global immediate revocation guarantees. If strict guarantees are needed, revocation paths and publish/delivery steps need sufficiently strong synchronization protocols.

Do not hold an arbitrarily long large transaction open just to avoid defining semantics for long exports.

### 8.5. Temporary artifacts must not be exposed before completion

Write to a staging area with appropriate permissions, and do not issue public URLs for files still being written. If a job is blocked or fails, do not let callers download partially written data outside contract.

Job/artifact metadata must accurately reflect the field plan and state. Databases and object storage are typically two separate boundaries; handle publication, orphans, and cleanup according to actual protocols, without assuming a local transaction rolls back all stored bytes.

## 9. Download permissions, caching, and artifact lifecycle

### 9.1. Check permission to receive the file, not just who created the job

Status, metadata, and download all require appropriate permissions. Unpredictable job IDs or paths do not replace authorization.

Depending on policy, sufficient current permissions covering the packaged field/row scope or a still-valid capability/delegation may be required. Checking `requesterId` alone can be insufficient when record sharing has been revoked or data roles have changed.

For large artifacts, one option is invalidating them when relevant permission/scope bases change and requiring regeneration. Another approach requires an appropriate verification model. Do not claim that checking a generic role always proves permission over every historical row in the file.

### 9.2. Time-limited URLs are capabilities with practical limits

If issuing a URL where possession alone enables downloading, understand its scope and expiration. Someone who loses permission can still use an old URL until it expires if the mechanism does not re-check/revoke it.

Do not promise immediate revocation just because the URL-issuing endpoint checked permissions at issuance time. Achieving different controls requires corresponding distribution and revocation mechanisms.

Do not use public buckets or secret filenames as the primary barrier.

### 9.3. Cache/reuse artifacts strictly by plan

Two users with identical filters must not automatically share an artifact if their field grants or row scopes differ. Cache keys/bindings must reflect the authorized context and projection.

Subsequently expanding a role does not automatically add columns to a finalized artifact. Narrowing a role must handle artifact retrieval according to policy, not merely rely on the file having been validly created earlier.

### 9.4. Retention and cleanup without losing necessary trails

Define job/file retention periods, staging access permissions, and cleanup for failed/orphaned artifacts. Audits can retain necessary references/digests/field manifests without keeping all exported data indefinitely.

The server cannot recall every byte a user previously downloaded validly. State the limits accurately while blocking unauthorized new downloads or sharing.

## 10. Error behavior, manifests, and auditing

### 10.1. Do not fall back to broad exports when a plan fails

Unsupported fields, incompatible renderers, or failures to load field policies must not trigger `exportAllProperties` or `SELECT *` as a fallback.

Do not mark a file complete if fields were dropped or had their representation changed against contract. If a best-effort mode exists, define it clearly and still never expand data permissions.

### 10.2. Manifests help verify what was actually exported

A manifest may record field IDs, order, representations, definition/renderer versions, format, and necessary snapshot/scope references. Row counts or aggregations in a manifest can also be sensitive and require read authorization.

Do not store raw source data, tokens, or credentials in a manifest merely for traceability. A digest can help verify integrity, but does not by itself prove the underlying data was authorized for export.

### 10.3. Audit across the entire lifecycle

Record who requested, which user or service executed, the tenant, export type, accepted plan, permission changes handled, and publication/downloads per policy.

Do not just log `export success`. Distinguish job accepted, generating, artifact ready, denied, expired, and downloaded when recording those events is required.

Denial audits need a mechanism that is not lost when a business transaction rolls back. Logging errors must not cause unauthorized fields to enter the file.

### 10.4. Additional resource limits

Cap field counts, rows/ranges, artifact sizes, relationship depths, and concurrent jobs as needed. An allowlist alone does not make a multi-million-row export cheap.

Do not use load pressure as an excuse to skip field checks or switch to a less controlled generic renderer.

## 11. Testing the export field allowlist

| Situation | Expectation |
|---|---|
| Valid field, proper permissions and scope | Only the granted representation is exported |
| Field outside catalog, wildcard, or property path | No arbitrary reflection/reading; outcome matches contract |
| Field exists, but actor is not allowed to export it | No sensitive values in the artifact or auxiliary parts |
| No fields provided | Explicit defaults used, not the entire entity |
| Empty or duplicate fields | Per contract, no broad fallback |
| Model/enum adds a new sensitive attribute | Old exports do not automatically include the new column |
| Masked field and raw field swapped | Grant for masked field cannot be used to export full value |
| Field permission only valid on some rows | Permission on one row is not applied to all rows |
| Selecting requester object / nested relation | Does not serialize the full entity via fallback |
| Filtering/sorting/grouping by disallowed fields | Does not create an inference leak outside policy |
| Worker has broader credentials than requester | Still executes only the accepted plan and authority |
| Permission lost before or during job | Does not publish artifact violating chosen semantics |
| Permission lost after creation, before download | Artifact retrieval permission checked per contract |
| Same key, but meaningful field/order/representation changed | Conflict detected or handled per fingerprint definition |
| Reusing cache across different actor/row scope | Does not return a file from another context |
| Template has hidden sheets/columns, comments, or stale data | Does not carry out-of-allowlist fields into output file |
| Text values consumers may treat as formulas | Handled per serialization policy, not just syntactic quoting |
| Job fails mid-way | Temporary files do not become an unauthorized partial download path |

### 11.1. Inspect actual artifacts, not just headers

For every supported format, inspect data and related auxiliary parts. A correct header does not prove there are no hidden columns, nested objects, or extra metadata.

Also check that sensitive source fields do not appear under aliases, in notes, filenames, logs, or renderer errors. Do not search only for one known column name.

### 11.2. Fixtures need both permitted and prohibited data

Create multiple tenants/owners, distinct sensitive fields, and row-dependent permission cases. If all rows share the same permissions and all fields are public, an overly broad writer may still appear correct.

Include positive cases for valid exports, including granted restricted representations. A system that rejects every field does not meet business needs.

### 11.3. Lifecycle and version testing

Control the timing of permission revocation, owner changes, or catalog/template updates across enqueue, chunk execution, publication, and download. Confirm that retries or job recovery do not expand fields.

Test database, worker, and storage integrations matching the architecture. Unit testing a field list alone does not prove the renderer/template truly excludes other data.

## 12. Design self-review

Before enabling an export type, answer:

1. Does the field catalog have explicit IDs, sources, and representations, or is it pulling all properties?
2. Are export permission, row scope, and field/row conditions evaluated independently and thoroughly?
3. How are defaults, empty lists, unknown fields, wildcards, and nested paths handled?
4. Can a masked representation be reopened to raw via an input flag?
5. Do queries and writers fetch/write only the data needed for the plan?
6. Do formats/templates have hidden surfaces or stale data outside the main sheet/view?
7. Do workers, retries, and permission changes preserve the granted data boundaries?
8. Do temporary artifacts, publication, caching, and downloads have clear permission contracts?
9. Do manifests/audits tell which fields were actually exported without leaking extra secrets?
10. Do tests inspect actual artifact contents across the entire lifecycle, rather than checking only headers or DTOs?

An export field allowlist is valuable when limits are preserved from the request, projection, and renderer through to the final artifact and recipient. Ungranted columns must not become extractable data, whether through nested objects, templates, caches, or a worker with broader permissions.
