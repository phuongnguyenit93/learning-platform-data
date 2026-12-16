# New Defaults and the Risk of Breaking Legacy Behavior

Defaults allow a declarative system to operate when users omit details. A SQL column may have a `DEFAULT`, a configuration field may have an initial value, a DSL attribute may be inferred, and an API may apply a page size if the client omits the parameter.

Defaults are often dismissed as minor conveniences, yet in reality they are part of the semantic contract. When a default changes, the exact same legacy input can yield a different outcome without a single line of caller code changing. A version upgrade can cause queries to return different row sets, transactions to wait longer, rules to apply more broadly, or security configurations to weaken.

Therefore, changing a default must be treated as changing product behavior. You must identify who is affected, which layer applies the default, how legacy data is interpreted, how concurrent versions interact, and how to roll back.

## 1. Defaults Are Part of the Contract

An operation may accept inputs with many optional fields. When a field is omitted, the system must decide what that absence means.

Example order-search API:

~~~http
GET /orders
~~~

The client passes no page size, sort order, or status filter. The server may choose:

- Default page size of 20.
- Default sort by `createdAt DESC`.
- Fetch only orders within the current tenant's scope.

These choices directly affect results and resource consumption. If page size changes from 20 to 100, legacy clients may receive more data, larger payloads, and heavier queries. If sort changes from newest-first to oldest-first, the first page contains different content despite an unchanged request.

### 1.1. Defaults Differ from Required Values

A required field forces the caller to supply a value. A field with a default allows the caller to omit it and accept the system's policy.

| Declaration | When Caller Omits |
|---|---|
| Required | Reject or report validation error |
| Optional, no default | Preserve absent state or apply dedicated semantics |
| Optional with default | Apply the default value |
| Nullable | Allow `null` value if specified by contract |

Do not conflate *optional* and *nullable*. A field can be omitted without allowing `null`; or it can be explicitly passed as `null` to mean clearing the value.

### 1.2. Defaults Turn Into Implicit Inputs

Given the exact same request:

~~~json
{
  "amount": 500000
}
~~~

two server versions can apply two different fee levels because the default `feeRate` changed. The caller never sent `feeRate`, yet it still participates in the calculation.

When a default value affects business outcomes, record it as a meaningful input. This helps explain why the exact same request at two points in time produced different outputs.

## 2. Distinguishing Absent, Null, and Explicit Values

One of the most common causes of compatibility bugs is collapsing three states into one:

1. **Absent:** the caller omitted the field.
2. **Explicit null:** the caller sent the field with value `null`.
3. **Explicit value:** the caller sent a concrete value, including `0`, `false`, or an empty string if the type permits.

These three states can carry different meanings.

Configuration example:

| Timeout State | Possible Chosen Meaning |
|---|---|
| Absent | Use application default |
| `null` | Invalid or disable timeout per contract |
| `0` | Fail immediately without waiting |
| `5000` | Timeout of 5,000 milliseconds |

If code uses truthy/falsy checks or checks `null` improperly, `0` can be mistaken for absent and overwritten by the default.

### 2.1. JSON and PATCH

For a partial-update API, absent and `null` usually need to be distinguished:

~~~json
{
  "displayName": null
}
~~~

This request may mean deleting `displayName`. If the client omits `displayName` altogether, it may mean keeping the current value.

A plain Java DTO using nullable fields may fail to distinguish these two states after deserialization. You may need a dedicated presence representation, JSON Merge Patch semantics, or a wrapper with an `isPresent` flag.

Do not mechanically apply defaults to every absent field in a `PATCH`. Doing so can overwrite existing data with defaults simply because the client omitted the field.

### 2.2. Empty Values Are Not Necessarily Absent

The following can be explicit inputs:

- `0` for quantities or fee rates.
- `false` for boolean flags.
- `""` (empty string) for strings.
- `[]` for empty lists.
- `{}` for empty objects.

Defaults should only apply when absence is clearly established. Avoid truthy/falsy checks like `value || defaultValue` in JavaScript if `0`, `false`, or `""` are valid values.

## 3. Layers Where Defaults Can Be Applied

In an application, defaults can exist across many layers:

~~~text
Client request
     |
     v
API / deserialization default
     |
     v
Application configuration default
     |
     v
Domain model default
     |
     v
Database column default
     |
     v
Runtime / engine default
~~~

If multiple layers apply defaults, establish precedence and a single source of truth. A database default may not trigger if the ORM sends an explicit `NULL`. A constructor default may execute before persistence. A config server may override values from files.

### 3.1. Defaults at the API Boundary

An API can populate defaults during deserialization or validation. This gives the application service normalized objects, provided create and update/patch requests are distinguished.

Advantages:

- API contract is clear when defaults are documented.
- Legacy clients can continue omitting new fields.
- Validation happens early.

Risks:

- Defaults are applied before business context is known.
- Clients cannot express absent vs. `null` separately if DTOs lack presence tracking.
- Changing an API default affects all consumers simultaneously.

### 3.2. Defaults in the Domain Model

The domain model can set defaults for invariants or domain policies.

~~~java
public final class OrderOptions {
    private final boolean giftWrapped;
    private final int priority;

    public OrderOptions(Boolean giftWrapped, Integer priority) {
        this.giftWrapped = giftWrapped != null && giftWrapped;
        this.priority = priority == null ? 3 : priority;
    }
}
~~~

This example illustrates input normalization, though folding `null` into `false` is only valid if the domain defines `null` and absent identically. If callers need three states, the constructor must take a presence representation rather than a nullable `Boolean`.

Domain defaults apply consistently across adapters. However, do not place environment defaults such as database hostnames or deployment timeouts inside the domain model.

### 3.3. Defaults in the Database

SQL lets columns declare defaults:

~~~sql
CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    status VARCHAR(20) NOT NULL DEFAULT 'PENDING',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

When an `INSERT` omits the `status` column, the database applies the default. If `INSERT` passes an explicit `NULL`, the default typically does not replace `NULL`; a `NOT NULL` constraint will reject the statement.

~~~sql
INSERT INTO orders (id) VALUES (1001);

INSERT INTO orders (id, status)
VALUES (1002, NULL);
~~~

These two statements mean different things. The first uses default `PENDING`; the second explicitly requests writing `NULL` and fails `NOT NULL`.

Changing a column `DEFAULT` normally affects future inserts when the column is omitted. It does not automatically update existing rows to the new value. How adding a column with a default materializes values for existing rows depends on the database engine and version; migrations must be verified on the target engine.

### 3.4. Defaults in Framework Configuration

Spring Boot can provide defaults in configuration files:

~~~yaml
checkout:
  timeout: 3s
  maximum-items: 20
~~~

Or in configuration classes:

~~~java
@ConfigurationProperties(prefix = "checkout")
public record CheckoutProperties(
    Duration timeout,
    Integer maximumItems
) {
    public CheckoutProperties {
        timeout = timeout == null ? Duration.ofSeconds(3) : timeout;
        maximumItems = maximumItems == null ? 20 : maximumItems;
    }
}
~~~

This constructor example only illustrates the mechanism: `null` values normalize to defaults while `0` is preserved so validation can reject it if invalid. This binding still folds absent and explicit `null`; if the contract must distinguish them, use a presence representation or inspect requests prior to standard binding.

Configuration defaults must be distinguished from overrides via environment variables, command-line flags, profiles, or secret stores. Final effective values must be traceable to their source.

## 4. Precedence Across Default Sources

A system can receive values from:

- Built-in application defaults.
- Shared configuration files.
- Profile-specific configuration files.
- Environment variables.
- System properties or command-line arguments.
- Remote configuration services.
- Request or tenant settings.

There is no universal precedence order across all frameworks. Precedence must be defined in the contract and verified by tests.

### 4.1. A Multi-Layered Configuration Example

Suppose the application default timeout is 3 seconds:

~~~text
Built-in default:      3s
application.yml:       5s
application-prod.yml:  8s
Environment variable:  10s
Command line:          12s
~~~

If the framework ranks command-line flags above all other sources, the effective value is 12 seconds. During operations, reading the YAML file alone will not explain the runtime value.

### 4.2. Avoid Conflicting Duplicate Defaults

If the same field defaults to 3 seconds in code, 5 seconds in YAML, and 8 seconds in a Helm chart, maintainers struggle to know which value represents the true contract.

Recommendations:

- Pick one authoritative source for the baseline default.
- Override per environment only with clear justification.
- Publish the sources and precedence rules.
- Write tests verifying the final effective value for each key profile.
- Log configuration source names if supported, without logging secrets.

### 4.3. Tenant and User Defaults

Tenants can override certain policies, and users can override personal preferences. Define boundaries:

~~~text
Platform default
      |
      v
Tenant policy override
      |
      v
User preference override
      |
      v
Effective value
~~~

Not every field can be overridden at every tier. Security limits, maximum transaction timeouts, or data retention minimums may be platform policies that tenants or users cannot weaken.

## 5. Why Changing Defaults Can Break Legacy Behavior

A default change can alter outputs even when caller source code does not change. Common scenarios:

| Changed Default | Behavior That Can Change |
|---|---|
| Page size 20 → 100 | Increases returned rows, database load, and payload size |
| Sort ASC → DESC | Changes which records appear on the first page |
| Timeout 30s → 5s | Legacy requests may time out early |
| Retries 1 → 3 | Increases call volume and risk of duplicate side effects |
| Cache TTL 0 → 60s | Data may become stale for a period |
| Status PENDING → DRAFT | Order processing workflow changes |
| TLS verification on → off | Weakens connection security |
| Access policy default allow → deny | Legacy consumers may lose access |
| Rule fallback changes | Previously accepted datasets may be rejected |

Defaults can affect correctness, performance, security, and operational costs.

### 5.1. Changing Behavior Without Changing Schema

An API still accepts the same JSON, a table still has the same columns, a DSL still parses cleanly. Yet if a new default applies, execution semantics have changed.

This is why checking compilation, schema compatibility, or parser compatibility is not enough. Test behavioral compatibility against legacy inputs, especially inputs omitting fields.

### 5.2. New Defaults Can Alter Side Effects

Suppose default retries increase from 1 to 3. For a read operation, extra retries may only increase load. For payments or emails, retries can create duplicate side effects if idempotency is absent.

Defaults for retries, timeouts, concurrency, or batch sizes must be evaluated alongside the semantics of the operations executed.

### 5.3. Security Defaults Must Fail Closed

If policies or configurations are missing, defaulting to allow can grant unintended access. For permissions, authentication, TLS verification, or tenant isolation, choose safe behavior when settings are absent or invalid.

Even so, switching a default from allow to deny is an operational breaking change. Announce it, observe impacted consumers, and provide a migration path rather than flipping it silently in a minor upgrade.

## 6. Static Defaults and Dynamic Defaults

Static defaults are fixed values, such as page size `20` or status `PENDING`. Dynamic defaults are computed at evaluation time, such as current timestamp, locale, tenant policy, or a random value.

### 6.1. Static Defaults

~~~java
int pageSize = request.pageSize() == null
    ? 20
    : request.pageSize();
~~~

Given the same request and policy version, normalized results match.

### 6.2. Dynamic Defaults

~~~java
Instant effectiveAt = request.effectiveAt() == null
    ? clock.instant()
    : request.effectiveAt();
~~~

Evaluating the same request at two different times can yield different `effectiveAt` values. This may match business requirements, but the applied value must be recorded.

### 6.3. Materialize Defaults When Reproducibility Matters

If a dynamic default affects long-lived decisions, compute it once and persist the applied value:

- Store `effectiveAt` on the record.
- Store the exchange rate or policy version used.
- Store timezone or locale if they affect formatting.
- Store the random seed if outcomes must be reproducible.
- Store the default policy version in audits or events.

When reading history back, use the materialized value instead of recomputing a new default from the current environment.

### 6.4. Avoid Implicit Environment Dependencies

Values such as machine default timezone, process locale, encoding, or system clock can differ across laptops, containers, and production. If they affect semantics, pass or configure them explicitly.

## 7. Defaults in SQL and Schema Evolution

Database defaults can shield old writers when adding new columns, yet they do not solve all compatibility problems.

### 7.1. Adding a Column with a Default

Suppose a new version requires a `priority` column:

~~~sql
ALTER TABLE orders
ADD COLUMN priority INTEGER NOT NULL DEFAULT 3;
~~~

Legacy writers unaware of `priority` can still `INSERT` if the database applies the default to omitted columns. This enables backward-compatible schema expansion during some rollouts.

However, verify:

- Does the database apply defaults for `INSERT`s from legacy writers?
- Does the ORM send `priority` with an explicit `NULL`?
- How is historical data backfilled?
- Do check constraints or triggers interact with it?
- What is the migration cost on large tables?

### 7.2. Database Defaults vs. Application Defaults

If the application always sends `priority = 0`, the database never gets a chance to apply `DEFAULT 3`. If the application omits the field and the ORM excludes the column from `INSERT`, the database can apply the default. Behavior depends on the mapping and the exact SQL issued.

Designate ownership clearly:

- Either the application normalizes values before persisting; or
- The database defaults omitted columns.

If both are needed to protect multiple writers, keep identical semantics and verify with integration tests.

### 7.3. Changing a Default Is Not a Backfill

Altering a `DEFAULT` usually affects only future inserts:

~~~sql
ALTER TABLE orders
ALTER COLUMN priority SET DEFAULT 5;
~~~

Previously stored rows retain their old `priority`. Updating historical data to `5` requires a conditional `UPDATE` migration and business impact evaluation.

Do not blindly update every row matching the old default unless you know whether users intentionally chose that value. Distinguish system-assigned defaults from user-supplied inputs.

### 7.4. Multi-Stage Schema Migration

When multiple versions run concurrently, use an expand-migrate-contract workflow:

1. **Expand:** add new columns or structures so legacy writers keep working.
2. **Deploy compatible code:** the new version reads both old and new data.
3. **Backfill:** migrate old data in batches safely repeatable on retry.
4. **Switch behavior:** enable new defaults or logic after sufficient observation.
5. **Contract:** drop old structures only once legacy consumers are gone.

Never change defaults and enforce new constraints in the same step if old application instances can still write incompatible data.

## 8. Defaults in DSLs and Rule Engines

DSLs often allow omitting properties for conciseness:

~~~text
rule "high-value-order" {
    when order.total >= 500000
    then requireReview()
}
~~~

If priority, scope, or effective date is omitted, the engine must apply defaults. Changing defaults can change rule priority, target datasets, or active timestamps for old rules.

### 8.1. Semantic Defaults of a DSL

Examples:

- Missing priority → `100`.
- Missing scope → current tenant only.
- Missing effective date → start upon publish.
- Missing fallback action → reject or require review.

These are semantic decisions, not mere object initialization values.

### 8.2. Grammar Defaults Differ from Domain Defaults

A parser may supply syntactic defaults such as an empty list when an optional clause is omitted. The domain model may define business defaults such as approval thresholds or deadlines.

Do not mix the two:

- Grammar defaults aid structural parsing.
- Domain defaults determine business meaning.

When domain policies change, the grammar should not have to change. Keeping them separate clarifies migrations and versioning.

### 8.3. Versioning DSL Semantics

An old rule can be parsed with a new grammar yet evaluated under new defaults. To prevent silent meaning shifts:

- Attach `languageVersion` or `policyVersion` to rules.
- Preserve default semantics according to the version created.
- Require explicit migration to upgrade rules.
- Compile rules into artifacts carrying version metadata.
- Provide diff reports before publishing new versions.

Example:

~~~text
ruleVersion: 1
missingPriority: 100
~~~

If version 2 changes `missingPriority` to `50`, rule version 1 retains its original meaning until migrated or re-approved.

## 9. Defaults in Java APIs and Libraries

A library can add parameters or change defaults without breaking source compilation for old callers. Nevertheless, runtime behavior can still change.

### 9.1. Overloads and Default Arguments

Java has no language-level default arguments. Libraries commonly use overloads:

~~~java
public Result search(Query query) {
    return search(query, 20);
}

public Result search(Query query, int pageSize) {
    // Execute search.
}
~~~

If a new version changes the first overload to:

~~~java
public Result search(Query query) {
    return search(query, 100);
}
~~~

old callers still compile and run, yet receive more results. This change is source/binary-compatible but behaviorally incompatible.

### 9.2. Builder Defaults

Builders can supply default values:

~~~java
SearchOptions options = SearchOptions.builder()
    .query("invoice")
    .build();
~~~

If the builder changes the default `pageSize`, every caller omitting that field is impacted. Document defaults in API specs and write compatibility tests for builders.

### 9.3. Serialization and Deserialization

Adding a field to JSON or events can be syntactically compatible if old consumers ignore unknown fields. However, new consumers need a default when reading old messages lacking that field.

Different serializers apply defaults differently. Clarify:

- What value is assigned to an absent field?
- Is an explicit `null` field accepted?
- Is the default persisted back into data?
- Does the default live in annotations, constructors, or custom deserializers?
- Do old consumers understand the new value?

In JSON Schema, the `default` keyword is normally an annotation describing a suggested value; standard validators do not mutate instances to fill it in. If defaults must be materialized, the application needs an explicit processing step or tooling with documented supplementary behavior.

## 10. Defaults in Desired State and Controllers

In desired-state systems, users describe target state. Controllers compare desired state against actual state and take action to converge.

An omitted field may be defaulted by the API server or controller before reconciliation:

~~~yaml
spec:
  image: example/orders:1.4
~~~

If `replicas` previously defaulted to `1` and a new version defaults to `3`, existing resources omitting `replicas` may change instance counts upon reprocessing, depending on the platform's storage and defaulting mechanics.

### 10.1. Defaulting and Persisted Objects

A system may:

- Persist exactly what the user sent and apply defaults at read time.
- Apply defaults before persisting.
- Apply defaults inside the controller on every reconciliation.

These three approaches behave differently on upgrades. If defaults are materialized into stored objects, changing defaults in a later release may leave old objects untouched. If defaults are applied only at read or reconciliation time, existing objects can change behavior immediately after an upgrade.

### 10.2. Idempotent Reconciliation

Controllers should converge to the same desired state across repeated runs. If a dynamic default depending on time or randomness is recomputed on every reconcile loop, the controller can trigger continuous mutations.

Materialize values needing stability into `spec`/`status` or a versioned store. Reconciliation should not invent fresh defaults on every iteration when business intent expects a fixed value.

### 10.3. API Versions and Conversion

When an API has multiple versions, the conversion layer must specify how absent fields and defaults map across versions. If the old version interprets absent as `1` and the new version interprets absent as `3`, conversion must preserve contract meaning or provide explicit migration steps.

## 11. Strategy for Safely Changing Defaults

Default changes should be rolled out in stages rather than flipped in a single release.

### 11.1. Assess Impact Before Changing

Inventory:

- Which consumers omit the field?
- How many legacy records lack a value?
- Are older clients or services still running?
- Does the default affect side effects or security permissions?
- Is historical data deserialized again in the future?
- Do jobs, events, or workflows persist states missing the field?

If you do not know how many consumers rely on the old default, do not assume the change is safe.

### 11.2. Observe Usage of the Old Default

Instrument to record:

- Rate of requests omitting the field.
- Rate of configurations using built-in defaults.
- Count of old rules lacking the new attribute.
- Count of messages missing the field.
- Count of records assigned defaults at read time.

You do not need to log entire payloads. Record only metadata sufficient to measure dependency without exposing sensitive data.

### 11.3. Introduce, Warn, Migrate, Switch

A rollout path can follow:

1. Add configurability for the new default while keeping the old default active.
2. Warn when consumers omit the field scheduled to change.
3. Provide tools or migrations to materialize desired values.
4. Let an opt-in group of tenants or environments test the new default.
5. Monitor outcomes and errors.
6. Switch the global default in a published release.
7. Retain an override or rollback path during a transition window.

Urgent security fixes may require a faster switch, yet consumer and operational impacts still require assessment.

### 11.4. Feature Flags and Staged Rollout

Feature flags enable activating the new default by tenant, user group, or traffic percentage. Ensure flags evaluate consistently within a single request/transaction and are audited when influencing business decisions.

Never allow the same record to be evaluated under two conflicting defaults within a single workflow if that breaks consistency.

### 11.5. Rollback

Rolling back code does not necessarily restore materialized data or undo side effects. Before changing a default, determine:

- Which values were persisted to the database?
- Can values assigned by the old default be distinguished from user-chosen values?
- Do emitted events record the effective value?
- Can the old policy version be restored?
- Is a reverse migration needed or just a configuration change?

If data changes are irreversible, use pausable rollouts and forward-fixes rather than assuming binary rollback is always safe.

## 12. Compatibility Testing When Changing Defaults

Tests must cover absent, `null`, and explicit values at every boundary.

### 12.1. Input Matrix

| Case | Question to Verify |
|---|---|
| Field absent | Which default is applied? |
| Field `null` | Is it rejected, kept as `null`, or defaulted? |
| Value `0` | Is it preserved? |
| Value `false` | Is it mistaken for missing? |
| Empty string | Is it valid or a validation error? |
| Explicit valid value | Does it override the default? |
| Out-of-domain value | Does it fail fast? |
| Legacy data | Does it preserve committed semantics? |

### 12.2. Golden Tests and Characterization Tests

Characterization tests record current behavior before changes. Golden tests store expected outputs for representative inputs.

Before changing a default:

1. Run tests with legacy inputs omitting the field.
2. Record current outputs and side effects.
3. Identify cases that must preserve compatibility.
4. Update expectations only for approved changes.

Never bulk-update snapshots just to make tests pass without evaluating why outputs changed.

### 12.3. Testing Across Producer and Consumer Versions

For APIs, events, or long-lived files, test this matrix:

| Producer | Consumer | Scenario |
|---|---|---|
| Old | New | Message lacks the new field |
| New | Old | Consumer ignores the new field or fails to understand values |
| Old | Old | Existing behavior must remain supported |
| New | New | New defaults and schema |

Specifically test stored messages replayed after the system upgrades. Replay must not silently apply new defaults and alter historical decisions.

### 12.4. Testing Final Effective Configuration

Boot the application context with each key profile and override source. Verify effective values, not merely a single YAML file.

Tests should cover:

- Built-in defaults.
- Shared configuration files.
- Profile-specific configs.
- Environment variables or system properties.
- Test overrides.
- Invalid or missing values.

### 12.5. Testing Migrations and Database Defaults

Run migrations on the target database engine, then verify:

- `INSERT` omitting the column.
- `INSERT` passing `NULL`.
- `INSERT` passing an explicit value.
- Existing rows predating the migration.
- Backfill affecting only intended rows.
- Old writers and new writers operating concurrently during rollout.

## 13. Tracking Which Defaults Were Actually Applied

When an error happens, knowing a request omitted a field is not enough. You must know which default the system applied.

Metadata can be recorded in audits or events:

~~~json
{
  "effectivePageSize": 20,
  "defaultPolicyVersion": "orders-v3",
  "defaultSource": "application-default"
}
~~~

Store only fields needed for explanation and reproducibility. You do not need to log every default on every request; prioritize defaults affecting business outcomes, permissions, money, timestamps, or side effects.

### 13.1. Explainability

A system can provide reasoning:

~~~text
pageSize = 20
source = application default
policyVersion = orders-v3
callerProvided = false
~~~

This helps support distinguish client-supplied values from system-applied defaults.

### 13.2. Defaults in Events and History

If an event stores only raw inputs without effective values, replay may apply a new default and generate different outcomes.

For reproducible events, store:

- Effective values after normalization.
- Policy/default version.
- Evaluation timestamp if the default is dynamic.
- Schema or contract version.

Consumers can use the materialized values instead of recomputing current defaults.

## 14. Principles for Designing Defaults

Ten principles keep defaults understandable and safe:

1. **Defaults must have a business rationale.** Do not pick values solely for coding convenience.
2. **Defaults must be published.** APIs, DSLs, and configs must document behavior when fields are absent.
3. **Absent and null must have explicit semantics.** Never assume the two states are identical.
4. **Defaults should be stable and deterministic.** If dynamic, materialize when reproducibility matters.
5. **Do not scatter duplicate defaults across layers arbitrarily.** Define a source of truth and precedence.
6. **Security should fail closed.** Missing policies must never silently grant access.
7. **Changing defaults requires versioning or migration.** Especially for long-lived data and rules.
8. **Test legacy consumers.** Source compatibility does not prove behavioral compatibility.
9. **Track actually applied values.** Support explanation and investigation.
10. **Have a rollback or forward-fix plan.** Account for materialized data and side effects.

## 15. Common Mistakes

**Treating a default change as an internal refactor.** Legacy callers can get different outputs even without modifying requests.

**Conflating absent and null.** Update APIs can accidentally delete or overwrite data.

**Using truthy/falsy checks to apply defaults.** Valid values like `0`, `false`, or empty strings get overwritten.

**Duplicating defaults across code, YAML, and database.** Layers diverge over time.

**Assuming SQL `DEFAULT` applies when `INSERT` sends `NULL`.** Defaults usually apply only when columns are omitted or `DEFAULT` is explicitly requested.

**Assuming altering a column default updates existing rows.** Changing defaults and backfilling are two separate operations.

**Using dynamic defaults without persisting outcomes.** Replays or retries can produce different results.

**Changing retry or concurrency defaults without examining side effects.** Increasing retries can create duplicate actions.

**Changing security defaults without migration.** Can lock out legacy consumers or trigger unexpected operational failures.

**Parsing historical data under new semantics.** Legacy rules, events, or configs can change meaning.

**Testing only config files without testing effective values.** Environment variables or command-line flags can override them.

**Rolling back code while ignoring materialized data.** The system may retain new behavior even after code reverts.

## 16. Process for Changing a Default

A practical workflow can follow:

1. Identify the field, current default, and proposed default.
2. Define semantics for absent, `null`, and explicit values.
3. Locate consumers, legacy data, rules, and messages omitting the field.
4. Determine which layer applies the default and its precedence.
5. Assess impacts on correctness, performance, security, and side effects.
6. Write characterization tests for legacy behavior.
7. Design versioning, migration, or opt-in mechanisms.
8. Add warnings and telemetry.
9. Roll out in phases and observe results.
10. Materialize values requiring reproducibility.
11. Switch the global default once consumers are ready.
12. Verify rollback or forward-fix paths.

## 17. View from Declarative Programming

In declarative systems, callers describe what they care about and typically omit details the system can infer. Defaults are part of that inference mechanism. They make specifications more concise while also introducing implicit policy into execution.

When defaults change, the meaning of specifications omitting fields can change with them. Consequently, treat defaults as versioned parts of the contract, clarify where they apply, distinguish absent from `null` and explicit values, and record effective values whenever reproducibility is needed.

A safe change preserves legacy behavior for unmigrated consumers, allows controlled opt-in or transition, and removes old defaults only when evidence confirms data and consumers are ready.

## 18. Conclusion

New defaults can alter legacy behavior without changing caller requests, formulas, or source code. Risks arise at every layer: APIs, domain models, databases, framework configs, DSLs, event contracts, and desired-state controllers.

To change defaults safely, distinguish absent, `null`, and explicit values; unify default sources and override precedence; version semantics for long-lived data; test both old and new producers/consumers; and roll out through observation, migration, opt-in, and recovery plans. Handled this way, defaults keep specifications concise without turning into unexpected silent breaking changes.
