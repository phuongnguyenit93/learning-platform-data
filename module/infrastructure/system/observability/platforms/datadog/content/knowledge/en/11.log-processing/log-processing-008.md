# Enriching Data with Lookups and Reference Tables

A log may contain a service code or resource ID yet lack the owning team, criticality tier, or classification details needed for investigation. A lookup uses a key in the log to look up data managed elsewhere, then adds corresponding attributes.

In Datadog, you can use lookup or reference table capabilities supported by your account and processing path. A small mapping can live inside processor configuration; a larger catalog or one updated independently may suit the corresponding reference table mechanism.

The value of lookups lies in consistency: multiple sources share one definition. The risk lies there too: a wrong key or stale table can attach wrong metadata to many logs at once. This lesson covers key design, mismatch handling, and table lifecycle management so enriched data remains verifiable.

## 1. The Lookup Model

```text
Key from log
  + managed mapping table
  → find a matching row
  → add values to target attributes
```

Example source log:

```json
{
  "service": "checkout-api",
  "env": "lab",
  "app": {
    "service_code": "svc-checkout"
  },
  "event_name": "request_completed",
  "message": "Synthetic checkout completed"
}
```

Conceptual reference table:

| Service code | Owner team | Tier | Runbook key |
| --- | --- | --- | --- |
| `svc-checkout` | `checkout` | `critical` | `checkout-api` |
| `svc-inventory` | `inventory` | `standard` | `inventory-api` |
| `svc-catalog` | `catalog` | `standard` | `catalog-api` |

Desired outcome may add:

```json
{
  "enrichment": {
    "owner_team": "checkout",
    "tier": "critical",
    "runbook_key": "checkout-api"
  }
}
```

Which fields can be fetched in a single operation and how columns are specified depend on the supporting tool. Do not assume a simple mapping processor can automatically read all columns of a multi-attribute table.

## 2. Lookups Add Context, Not Event Measurement

A table can tell which team owns a service, but it does not prove a request succeeded. Source logs must still supply the event, timestamp, status, and execution data appropriately.

| Data | Semantically appropriate source |
| --- | --- |
| When the request finished | Application or event source |
| Operation status/error | Execution data |
| Service code | Source identity or workload config |
| Owning team | Managed ownership catalog |
| Tier or runbook key | Standardized operational catalog |

Do not take a static table saying "service is usually healthy" to assign a healthy outcome to every log. Lookups should reflect reference information, not fabricate runtime evidence.

## 3. Choosing Inline Mapping vs. a Reference Table

### 3.1. Small Mapping Inside a Processor

Suited for catalogs with few values that are stable and easy to review alongside the pipeline—for example, mapping three service codes to teams.

The convenience is seeing the rule in the same configuration. Changing the mapping may require pipeline change procedures and can easily drift into duplicate copies if multiple places maintain the same list.

### 3.2. Separately Managed Reference Table

Suited when the catalog is larger, has its own canonical source, or needs updates on an independent lifecycle. Import, sync, refresh, column selection, and permissions depend on the feature in use.

Confirm:

- Which source generates the table.
- Who is permitted to update it.
- Which key is used for lookups.
- Which columns are added to logs.
- When changes take effect.
- Whether version/update info exists for cross-checking.
- Behavior when the table is not ready or data is invalid.

### 3.3. Use the Same Data Contract

In either form, mappings must keep one meaning for keys and targets. Do not let an inline mapping say `svc-checkout → checkout` while a centralized table says the same key belongs to another team without a transition plan.

## 4. Designing Lookup Keys

### 4.1. The Key Must Exist Before the Lookup Step

If service code sits inside message, parse it into an attribute first. A pipeline filter must also be able to select the source using data available at that moment.

```mermaid
flowchart LR
    L[Source log] --> P[Parse key field]
    P --> N[Normalize key per contract]
    N --> K[Lookup]
    K --> E[Enriched attributes]
    E --> Q[Queries, grouping, and operational assets]
```

Lookup does not automatically understand `service_code=...` strings in arbitrary message formats.

### 4.2. Choose Stable Keys

Managed service codes are usually better than free-form messages or random container names. Display names can change while logical identity stays the same.

If using service name as the key, document how renames are managed. If using a dedicated code, ensure both source and table use the same catalog.

### 4.3. Normalize Intentionally

Common differences:

```text
svc-checkout
SVC-CHECKOUT
svc-checkout<trailing whitespace>
```

Trimming or case normalization may be needed via supported mechanisms, but only when the contract states those values share one identity.

Do not lowercase every key if case genuinely distinguishes entities. Wrong normalization can cause two distinct keys to collide on the same value.

### 4.4. Preserve Right Data Types

Key `001` as a string differs from numeric value `1` if leading zeros carry meaning. CSVs, parsers, or import tools can silently alter types unless controlled.

Inspect the actual representation of both the source field and key column, not only how it looks in a display table.

## 5. Composite Keys When One Dimension Is Not Enough

The same service code may have different owners or classifications by environment/unit. In that case, a single key is insufficient.

Conceptual table:

| Environment | Service | Owner team |
| --- | --- | --- |
| `lab` | `checkout-api` | `learning` |
| `prod` | `checkout-api` | `checkout` |

A supported composite-key mechanism may be needed. If you must build a string such as:

```text
prod|checkout-api
```

define order, delimiter, and escaping rules. If components can contain `|`, naive string concatenation can create collisions.

Do not add environment into the key merely because it is available if ownership does not actually vary by environment. Every added dimension increases table-source synchronization requirements.

## 6. Small Lookup Processor Example

For a simple inline mapping, an illustrative processor matching the corresponding schema looks like:

```json
{
  "type": "lookup-processor",
  "name": "Map service code to owner team",
  "is_enabled": true,
  "source": "app.service_code",
  "target": "enrichment.owner_team",
  "lookup_table": [
    "svc-checkout,checkout",
    "svc-inventory,inventory",
    "svc-catalog,catalog"
  ],
  "default_lookup": "unknown"
}
```

This is an example of one processor, not a full pipeline creation request. Use the actual schema and capabilities of the tool being deployed.

Meaning:

| Item | Role |
| --- | --- |
| Source | Attribute containing the already parsed key |
| Target | Attribute receiving the looked-up value |
| Lookup table | Small key–value pairs in this example |
| Default | Configured fallback value when no matching mapping is found |

The pair values in the example are simple, with no internal delimiters. Do not assume every complex CSV or multi-column table uses the exact same representation.

### 6.1. Why Place Under `enrichment.owner_team`?

Separating enrichment fields distinguishes them from values emitted by the source itself. It also aids verification before promoting that data into a canonical field or downstream rule.

If you later want to use a `team` tag for reporting or routing, an explicit normalization step and contract are needed. Do not blindly overwrite every source `team` field without confirming they share the same meaning.

### 6.2. Source Does Not Use Query Syntax

`app.service_code` is an attribute name. A query like `@app.service_code:svc-checkout` serves a different role; do not pass the entire query as the source field name.

If the field is unparsed, fix the parser dependency rather than adding more mapping lines to cure a problem that is not a missing key.

## 7. Preparing Structured Reference Tables

A conceptual CSV table might be:

```csv
service_code,owner_team,tier,runbook_key
svc-checkout,checkout,critical,checkout-api
svc-inventory,inventory,standard,inventory-api
svc-catalog,catalog,standard,catalog-api
```

Before loading into a supported reference table mechanism, verify:

1. Headers match the schema, with no near-duplicate keys from typos.
2. The key column has consistent type/representation.
3. No empty key rows outside policy.
4. Keys are sufficiently unique for the desired lookup relationship.
5. Values are meaningful and contain no unnecessary secrets.
6. Encoding, delimiter, and quoting match the import tool.
7. Canonical source and updater are identified.

Update capabilities from external storage or automatic refresh depend on the feature/account. Do not assume editing a file outside the system updates the imported table instantaneously.

## 8. Duplicate Keys and One-to-Many Relationships

### 8.1. One Key with Two Conflicting Values

Example:

```text
svc-checkout → checkout
svc-checkout → platform
```

If the goal is one primary owner, this is a data error. Do not rely on an assumption that "first row wins" or "last row wins" to resolve semantics.

Check for duplicates before updating and rely on tool-supported behavior explicitly.

### 8.2. Genuinely Multiple Ownership Roles

A service may have an application dev owner, infrastructure owner, and support group. In that case, two values are not necessarily an error, yet they need separate meaningful columns/keys:

```text
application_owner_team
infrastructure_owner_team
support_group
```

Name columns per organizational schema. Do not cram multiple roles into one orderless field and leave reports or notifications guessing what it means.

### 8.3. Do Not Treat Lookup as an Arbitrary Database Join

A processor may only support mapping one key to one value, or have limits on columns, size, or updates. Do not assume all one-to-many, temporal join, or dynamic query capabilities of a database.

If requirements exceed capabilities, choose an appropriate enrichment point or data architecture instead of building fragile workaround steps inside log pipelines.

## 9. Mismatches, Missing Keys, and Table Unavailability

Three distinct situations:

| Situation | Meaning |
| --- | --- |
| Missing key | Log lacks the attribute to look up |
| Not found | Key exists, yet no matching row |
| Lookup could not execute | Table/config/component unavailable or errored per mechanism |

Not every tool generates three separate states automatically. Design observability accordingly and understand which cases the default value covers.

### 9.1. `unknown` Makes Gaps Visible

An `unknown` value can group logs with undetermined owners. It does not fix the key or the table.

Assign an owner and a way to distinguish causes: new source, wrong case, parser bug, stale table, or missing configuration. Avoid assigning all unknown cases to a real team just so reports have no blanks.

### 9.2. Do Not Let Fallbacks Accidentally Alter Critical Scopes

If enriched data is used for routing or participates in supported access policies, defaults must be designed alongside that mechanism. A broad-privilege default group should not appear merely because a lookup missed.

The presence of a tag or field does not by itself enforce permissions. Verify real policies using identities and representative data if access scope depends on this output.

## 10. Effective Time of Reference Data

### 10.1. Which Table Does Ingest-Time Lookup Use?

In a pipeline enrichment model, new logs are enriched using the table data active at processing time. If the table changes owner, logs arriving afterward can carry the new owner.

That does not automatically mean the owner at the time of an old event was the new owner. Late-arriving logs must be interpreted with this timing model.

### 10.2. Do Not Assume As-Of Joins by Default

To know "who owned it at event time," you need a design with history/effective dating and suitable lookup capability. Current-state lookup by a single key does not preserve that automatically.

You may need to retain ownership/version info from the source, use a versioned table, or perform a separate enrichment step designed for that requirement. Choose per actual capability rather than assuming the processor infers from timestamps.

### 10.3. Updating a Table Does Not Rewrite All Old Logs

Results added at ingest typically belong to the processed record. Updating a table should not be understood as retroactively modifying all stored attributes.

If a tool supports query-time lookup, its semantics may differ from ingest-time enrichment. State explicitly which model is in use when reading history and reports.

## 11. Managing Updates and Freshness

An update workflow can include:

1. Pull data from the canonical ownership source.
2. Check schema, types, duplicates, and missing rows.
3. Review which keys are added, changed, or removed.
4. Test against a representative synthetic log set.
5. Apply via the supported table mechanism.
6. Confirm observable timestamp/version or update metadata.
7. Generate new logs to verify post-change values.
8. Document the owner and rollback steps.

If caching or refresh cycles exist, know the effective propagation time. Do not continuously mutate data without knowing which version is currently being read.

### Removing a Key Is Also a Change

When a service retires, deleting its row can shift late-arriving logs to `unknown`. Whether to keep historical catalog entries or remove them should follow data lifecycle and table semantics.

## 12. Verify Using a Fixture Matrix

| Fixture | Expectation to confirm |
| --- | --- |
| Valid key with matching row | Receives right target attributes |
| Key absent from table | Designed default/mismatch behavior |
| Key field missing | Does not fabricate a valid mapping |
| Case mismatch | Follows normalization rules, not guesswork |
| Leading/trailing spaces | Handled per contract with visible cause |
| Code with leading zeros | Preserves string/numeric identity |
| Composite key with different env | Does not return another environment's row |
| Table with duplicate keys | Caught beforehand or handled explicitly per tool |
| Target already exists | Checks keep/overwrite behavior per actual processor |
| Table recently updated | New logs reflect active version; history understood properly |

Use pipeline/processor sample testing when available, then verify end-to-end with new logs. A successful table import does not prove the source key exists in the log at the right stage.

### Finding Results in Datadog

With properly recognized service and attributes, for example:

```text
service:checkout-api env:lab @enrichment.owner_team:checkout
```

This syntax assumes a custom attribute parsed/enriched as designed. If metadata is turned into tags via another mechanism, use the corresponding syntax.

Open a specific log to compare both the source key and target value. Seeing a group with the right name does not prove every log in that group mapped correctly.

## 13. Monitoring Lookup Quality

You can monitor:

- New keys not yet in the table.
- Logs missing the key field.
- Default value spikes after a deployment.
- Tables not updated along the service lifecycle.
- Data with conflicting target values.
- Changes in downstream group counts after updates.

Denominators must be clear. Rates by log count can be dominated by one high-traffic service; rates by unique services/keys measure catalog coverage differently.

A small `unknown` percentage by log count does not prove all critical services are covered. Check priority keys and sources per operational needs.

## 14. Data Protection and Table Update Permissions

Reference tables can become a shared context source across many records. Include only columns needed for observability; do not use them to hold passwords, tokens, or unnecessary personal information.

Table read/update permissions and log read permissions may be separate mechanisms. Lookup results copied into logs can expand where reference data appears. Inspect effective access scopes for the feature in use.

An owner/tier change can affect notifications or reports without touching application code. Therefore, table updates require accountability and verification evidence similar to configuration changes.

## 15. Impact on Cardinality and Cost

Adding attributes to logs does not by itself create extra records, yet fields used for grouping, metrics generation, or tags can increase downstream data combinations.

An owner team with a managed value set differs from a per-entity identifier column. Do not convert every table column into metric tags merely because lookup can fetch them.

How lookup/reference table usage and generated data are metered depends on product and account configuration. Monitor real outcomes after changes while keeping the dimensions needed for investigation.

## 16. Common Mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Lookup before parser | Source key absent | Order dependencies properly and check field state |
| Using volatile display names as keys | Mappings break after renames | Use stable identities or migration procedures |
| Arbitrary case normalization | Two identities merged | Follow source contract |
| CSV auto-converting `001` to `1` | Mismatches or wrong matches | Explicit types and representative fixtures |
| Ignoring duplicate keys | Outcome depends on poorly understood behavior | Check uniqueness per intended relationship |
| One default team for all lookup errors | Hides gaps and misroutes | Monitored `unknown` with clear causes |
| Treating current table as historical ownership | Time-based reports lose accuracy | Distinguish ingest-time, query-time, and as-of |
| Updating table and expecting old logs to change | Misreads history | Document model and effective timestamp |
| Copying every column into tags | Unnecessary data/group explosion | Select columns per question and signal type |

## 17. Lookup and Reference Table Practice Lab

In an allowed environment or testing tool:

1. Choose a synthetic key such as service code and define its meaning.
2. Create a small table with owner/tier or non-sensitive operational info.
3. Decide whether inline mapping or a reference table suits account capabilities.
4. Parse/normalize the key before the lookup step if needed.
5. Choose a target clearly separating enriched data from source fields.
6. Design behavior for missing keys and mismatches.
7. Test valid, wrong-case, missing, and duplicate-key fixtures.
8. Generate new logs and compare source keys with results in Datadog.
9. Change one row in the lab table, checking effective timing and how old logs read.
10. Document canonical source, owner, update process, and quality signals.

The lesson is complete when the learner can trace an enriched attribute back to its source key and the mapping version used. Intentional lookups add operational context to Datadog logs, while key contracts, fallbacks, and effective timing keep outcomes explainable and maintainable.
