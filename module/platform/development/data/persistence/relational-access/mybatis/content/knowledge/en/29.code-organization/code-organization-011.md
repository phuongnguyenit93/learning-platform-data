# Reviewing Changes When Regenerating from a New Schema

Regenerating MyBatis code from a new schema is not a matter of replacing files and compiling. A new column can change an `INSERT` statement; a renamed column can affect handwritten mappers; an altered numeric type can keep the same Java type while changing valid ranges and rounding rules.

The goal of reviewing is to explain every significant change from migration through models, mappers, SQL, and application behavior. MyBatis Generator produces repetitive code; the development team must still verify the new code is compatible with data, communication contracts, and real deployment steps.

## 1. Three things that must be compared together

A regeneration pass spans at least three layers of change:

```text
Migration or new schema
            |
            v
Generator output: Java, XML, query support code
            |
            v
Consuming code: services, adapters, DTOs, handwritten mappers, tests
```

Reading only model diffs misses the SQL side. Reading only SQL misses how the application constructs input objects or consumes results. Seeing a green build does not prove updates, defaults, tenant checks, and transactions still behave accurately.

A useful rule of thumb:

> Every schema change must have an explained impact; every significant output change must have an identified cause.

If the generator removes a method when the migration did not touch keys or related config, never treat that as normal without investigating.

## 2. Pin inputs before generating a diff

To ensure a diff reflects schema changes, fix the inputs:

| Input | Information to lock down |
|---|---|
| Schema | Known migration version or snapshot |
| Generator | Tool version and invocation method |
| Target runtime | Such as classic/XML MyBatis or Dynamic SQL |
| JDBC driver | Driver version used for metadata introspection |
| Configuration | Tables, schemas, packages, model types, overrides, and plugins |
| Build environment | JDK and conditions affecting output |

Avoid changing the schema, upgrading the generator, swapping drivers, and altering naming rules all in one giant diff if you can separate them. When multiple axes shift at once, it is hard to tell if a property disappeared due to a column rename, a new runtime, or the generator reading the wrong schema.

If a tool upgrade must land in the same release, establish a reference point by running the new tool against the old schema first. That separates tool-driven diffs from schema-driven diffs.

## 3. Prepare a reliable baseline

Before regenerating:

1. Identify which schema and configuration the current generated code corresponds to.
2. Check for uncommitted edits in version control so nothing gets overwritten accidentally.
3. Separate generator-owned directories from handwritten files.
4. Confirm the set of tables expected to be affected.
5. Prepare a test database or schema built cleanly from known migrations.

Never rely on a shared dev database altered ad-hoc by hand and impossible to reproduce as the sole source of truth. The generator can introspect that database cleanly and produce outputs that do not match the migrations actually being deployed.

Nor should you wipe an entire source folder to "clean up" without checking whether custom files live inside it. Generating to an isolated staging output or working on a clean checkout makes comparison far clearer.

## 4. Generate into a controlled output before replacing active code

A technically safe workflow looks like:

```text
Old schema + pinned configuration
              |
              v
    Explainable baseline
              |
New schema + identical configuration
              |
              v
   Isolated new output
              |
              v
  Compare files and contents
              |
              v
Update consumers + run tests
              |
              v
Approve output and rollout plan
```

Do not rely solely on merging to spot what was removed. If a file is no longer generated under the new schema while an old copy remains in the source tree, builds may keep compiling the stale file and hide the removal.

Therefore, inventory added, modified, and discontinued files in the new output. "Seeing no deleted lines in merged XML" does not mean the new schema still supports everything.

## 5. Schema change example

Suppose table `customer` changes as follows:

| Field | Before | After |
|---|---|---|
| Display name | `full_name VARCHAR(100)` | `display_name VARCHAR(150)` |
| Tenant | Not present | `tenant_id BIGINT NOT NULL` |
| Credit limit | `credit_limit DECIMAL(10,2)` | `credit_limit DECIMAL(18,4)` |
| Email verification | Not present | `email_verified BOOLEAN NOT NULL DEFAULT FALSE` |
| Version | `version INTEGER` | `version BIGINT` |

This is an illustrative set of changes for analysis. How migrations execute and their compatibility level depend on the database, existing data, and rollout strategy; do not run a direct rename simply because the table displays old and new names side by side.

A model diff might look like:

```diff
- private String fullName;
+ private String displayName;

+ private Long tenantId;
+ private Boolean emailVerified;

- private Integer version;
+ private Long version;

  private BigDecimal creditLimit;
```

Actual Java types depend on configuration and metadata read by the generator. Notice `creditLimit` may remain `BigDecimal`: there is no Java-type diff, yet numeric behavior and range changed.

## 6. Reviewing models: do more than count new fields

For each property, check:

- Do new names match conventions and true meaning?
- Does the Java type cover the column's full value range?
- Do wrapper vs. primitive choices fit unset states and `null` values?
- Did getters, setters, constructors, or class hierarchies change?
- Did BLOB or key columns alter the class structure?
- Did new sensitive data appear in models used outside the persistence layer?

In our example:

- `fullName` changing to `displayName` requires checking every read and write site.
- `tenantId` is a mandatory column, yet having getters/setters does not create a tenant policy.
- `version` moving from `Integer` to `Long` may break comparisons, DTOs, or conversion code.
- `creditLimit` requires testing scale and range even though `BigDecimal` stayed unchanged.

Never cast `long` down to `int` just to get a green compile without checking value ranges. If the API contract still uses smaller numbers, enforce bounds checks or update the contract properly.

## 7. Reviewing generated XML statements or SQL

For XML-based runtimes, inspect at least these areas:

| Group | What to inspect |
|---|---|
| `resultMap` | New columns, new properties, identity keys, and mapping types |
| Column lists | Any missing, duplicate, or stale column names |
| `SELECT` | Which data is read, and did result width change? |
| `INSERT` | Column list, value order, generated keys, and defaults |
| `UPDATE` | Written column scope, selective behavior, and `WHERE` clauses |
| `DELETE` | Target predicates, keys, and required bounds |
| `ByExample` criteria | Changed property/column names, behavior on empty criteria |

A new full insert statement might contain:

```sql
INSERT INTO customer (
    id,
    display_name,
    tenant_id,
    credit_limit,
    email_verified,
    version
)
VALUES (?, ?, ?, ?, ?, ?)
```

Match placeholder positions against `ParameterMapping` or parameter expressions. Do not just skim the column list while ignoring how the application populates the input object.

If using the Dynamic SQL runtime, the same questions apply—except inspect mappers, table/column metadata, and DSL code instead of looking for XML files that runtime does not generate.

## 8. Database defaults and `null` values are behavioral changes

In the example, `email_verified` defaults to `FALSE`. Two insert statements carry different meanings:

```sql
INSERT INTO customer (display_name, tenant_id)
VALUES (?, ?)
```

```sql
INSERT INTO customer (
    display_name,
    tenant_id,
    email_verified
)
VALUES (?, ?, ?)
```

In the first statement, the database can apply the default because the column is omitted from the insert list. In the second, if the application supplies `NULL`, standard defaults do not replace an explicit `NULL`; a `NOT NULL` column can make the statement fail.

Therefore, check:

- Which flows use full inserts vs. selective inserts?
- How are fields initialized on new objects?
- Should the database manage defaults or should the application pass explicit values?
- Do full updates overwrite unset fields?
- Do any flows intentionally need to set a column to `NULL`?

Do not mechanically switch every operation to selective as a blanket fix. Selective operations carry their own contract and may fail to express clearing a value in the way your application expects.

## 9. A new tenant column does not automatically protect queries

After regeneration, the model may include `tenantId` and inserts may write it, yet a primary-key lookup can still generate:

```sql
WHERE id = ?
```

If new requirements mandate tenant scoping, review every read and write path:

```sql
WHERE id = ?
  AND tenant_id = ?
```

This is a data-access policy change, not something finished automatically by the generator.

Audit these paths:

- Primary-key lookups.
- Primary-key updates and deletes.
- List queries, counts, and reports.
- Handwritten mappers or string-based statement calls.
- Batch jobs and background tasks.
- Caches or query contexts if the app uses a custom tenant mechanism.

`tenantId` must come from a verified, resolved context—never blindly trusted from client input simply because a DTO gained a matching field.

## 10. A new or widened version column does not create optimistic locking

A generated update may still produce:

```sql
UPDATE customer
SET display_name = ?, version = ?
WHERE id = ?
```

When the contract requires:

```sql
UPDATE customer
SET display_name = ?, version = version + 1
WHERE id = ?
  AND tenant_id = ?
  AND version = ?
```

Beyond SQL, the application must check affected row counts and handle version mismatches. Changing `version` from `INTEGER` to `BIGINT` adds neither that condition nor that logic.

If using plugins or custom code for optimistic locking, verify they still recognize property names, types, and parameter positions after regeneration. Do not inspect only generated mappers while overlooking runtime components modifying calls.

## 11. Decimals can change without any Java-type change

With `credit_limit` moving from `DECIMAL(10,2)` to `DECIMAL(18,4)`, both configurations may map to `BigDecimal`. Still review:

- Do application rounding rules still fit?
- Does validation permit four decimal places or still cap at two?
- Do DTOs, file exports, messages, and downstream consumers handle the new scale?
- Do intermediate calculations drop into `double` or narrower types?
- How does the database handle values with more decimal places than the column allows?

Test both legacy values and values exercising the new range and precision. A test using only `100.00` may miss the application truncating two newly supported decimal places.

Do not compare `BigDecimal` solely as strings if numeric equality is intended; conversely, if scale is part of the contract, test it explicitly rather than overlooking it.

## 12. Review code not managed by the generator

Once you understand the output diff, locate impacted call sites:

| Area | Risk |
|---|---|
| Handwritten mappers | Stale column names or missing required columns |
| Services | Old getters/setters, stale type or default assumptions |
| DTO adapters | Renamed or retyped storage fields leaking straight to APIs |
| SQL providers | Concatenating or building SQL against old schemas |
| `TypeHandler`s | No longer match column types or semantics |
| Plugins | Rely on old property names, column names, or internal paths |
| Batch jobs | Missing mandatory values across part of a list |
| Test fixtures | Sample data violating new schema constraints |
| Reports and background jobs | Rarely executed yet still referencing old structures |

Java method-name mismatches are usually caught by the compiler. SQL column names, OGNL property paths, and string-based lookups may fail only when execution hits that runtime branch.

If external DTOs are already separated from persistence models, you can preserve the API field `fullName` and populate it from `row.getDisplayName()` inside the adapter. You do not have to rename APIs solely because a database column changed; those are separate contracts to manage intentionally.

## 13. Check markers, merges, and discontinued files

Regeneration can produce misleading diffs if merge behavior is misunderstood:

- Generated sections update while handwritten parts still reference dropped columns.
- Legacy files no longer generated remain in the source tree.
- Edited comments or markers stop the tool from recognizing its owned blocks.
- Two packaged XML resources define conflicting statements.
- New code generates into one directory while the build still compiles another.

Therefore, inspect the list of packaged resources alongside content diffs. A green Java compile does not prove MyBatis is loading the updated XML.

Never clean up noisy diffs by stripping comments or markers arbitrarily. If you need to suppress noise like timestamps in comments, adjust config via a verified workflow while checking impact on future merges and regeneration.

## 14. Test according to change risk

Select tests by semantics, not diff line counts.

| Change | Meaningful tests |
|---|---|
| Column rename | Reads, inserts, and updates across both generated and handwritten mappers |
| Added `tenant_id` | Tenant A cannot read or alter Tenant B's data on affected paths |
| Added column with default | Omitted-column insert, explicit-value insert, and null insert per contract |
| Decimal change | Boundary values, new scale, and rounding rules |
| Version type change | Reading/writing values beyond old type bounds and conflict handling |
| Key change | Mapper signatures, generated keys, and update/delete predicates |
| BLOB or JSON change | Handlers, nulls, sizes, and data round-trips |
| Model restructuring | Affected constructors, adapters, and serialization paths |

Use the target database engine and driver when testing metadata, defaults, generated keys, or specialized types. A substitute database may test basic flows yet fail to match those behaviors.

For dynamic SQL, exercise branches with conditions both enabled and disabled. A renamed field might appear only inside a rarely used `<if>` or `<foreach>` block.

## 15. Verify old and new code can coexist

During multi-instance deployments, both can run simultaneously:

```text
Old application version
New application version
        |
        v
Same migrating database
```

Renaming or dropping columns directly can break old instances even when new code passes every test.

An expand-and-contract rollout typically follows:

1. Add new structures in a way still compatible with old code.
2. Migrate or backfill data with verification.
3. Keep old and new data synchronized while both versions write.
4. Roll out new read/write code per plan.
5. Confirm no consumers remain on old structures.
6. Drop old structures in a later release.

If the new app writes both columns while the old app writes only the old column, you cannot assume both stay synchronized automatically. Plan transitional consistency for both sides via migrations, database compatibility mechanisms, or rollout sequencing.

During this window, the generator can see both old and new columns. Never call a generated full-column update from a partially populated object and wipe transitional data.

## 16. Revisit performance and caching when data shapes shift

Adding columns can widen generated selects even when the app uses only a few fields. With large payloads or BLOBs, transfer and mapping costs can shift significantly.

Points to review where relevant:

- Is a dedicated projection needed instead of loading the entire expanded model?
- Does the new tenant predicate have an index suited to query patterns?
- Do count and pagination queries share identical filters?
- Do caches hold data that new policies forbid sharing across tenants?
- Do new writes invalidate caches as designed?

Do not tune everything blindly just because generation produced a diff. Focus on queries whose shape, predicates, or payload size actually changed, then inspect execution plans and measure under realistic conditions.

## 17. Review notes template

A concise review summary can follow:

```text
Input schema:
- Target migration identified.
- Test database rebuilt from migrations.

Tooling:
- Generator, driver, and configuration pinned.
- Target runtime unchanged in this pass.

Intentional changes:
- full_name -> display_name.
- Added tenant_id and email_verified.
- Expanded credit_limit and version.

Application impact:
- Adapters preserve existing API field names.
- Tenant-required read/write paths updated in SQL accordingly.
- Version rules re-verified.

Verification:
- Build and XML packaging verified.
- Read/write/default/decimal/tenant/version tests pass.
- Two-version compatibility verified per rollout plan.

Open items:
- List specifically; avoid vague notes like "needs more checking."
```

The summary should record final conclusions and any assumptions affecting rollout decisions. Do not enumerate every getter/setter file changed when a clear model diff already explains them.

## 18. Red flags requiring a pause to clarify

- More tables or files changed than the planned migration scope.
- Primary keys or key-based methods disappeared without explanation.
- Java types shifted unexpectedly despite seemingly unchanged schema.
- New XML files are absent from the packaged application artifact.
- Regenerated directories retain stale files with unclear ownership.
- New SQL compiles yet lacks test data exercising new value ranges.
- Tenant or version columns appear without policies enforcing their use.
- Rename/drop plans break old application versions prematurely.

"Pause" means holding off on accepting outputs for deployment until the root cause is understood. Never patch a few generated lines manually to hide a diff and move on; put durable customizations into generator configuration or team-owned code.

## 19. Criteria for completing a regeneration review

A regeneration pass is ready for review and integration when:

- Input schemas and tools are reproducible.
- Added, modified, and discontinued file lists are reconciled.
- Java and SQL diffs are fully explained by schema changes.
- Handwritten code and affected DTOs have been updated intentionally.
- Defaults, nulls, keys, types, and update predicates are verified by risk.
- Builds genuinely package and consume the updated models, mappers, and resources.
- Migration and rollout plans never assume two versions cannot overlap.
- No unresolved items remain that could corrupt application data or contracts.

A generator's value lies in reproducing repetitive code consistently. Review's value lies in ensuring every new output still delivers exactly what the application intends to read, write, and promise externally.