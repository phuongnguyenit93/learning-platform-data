# Excluded Properties and Modified-Field Flags in Hibernate Envers

Hibernate Envers is a module that records change history of JPA/Hibernate entities. When an entity is marked `@Audited` and modified through an appropriate **entity lifecycle**, Envers can store a historical record in an audit table such as `customer_accounts_AUD`, linked to a revision. When querying the past, the application can read the entity state at an earlier time/revision without writing all snapshot storage logic manually.

However, not every property in an entity needs history; nor is every auditing question simply "what value did the entity have back then?". Two very common requirements are:

1. **Excluding certain properties from history:** such as access tokens, computed data, technical notes, or data with only current value. Envers supports `@NotAudited` and corresponding audit override configurations.
2. **Knowing which properties changed at each revision:** such as filtering revisions where `status` or `creditLimit` was modified, rather than revisions where only another entity property changed. Envers supports **modified flags**, usually enabled via `@Audited(withModifiedFlag = true)`.

These are two independent decisions:

- `@NotAudited` means **do not record history** for the excluded property.
- `withModifiedFlag = true` means **record history for the audited property and add metadata marking whether it changed in a given revision**.

If misunderstood, an application may lose required historical evidence, create overly wide audit schemas, mistakenly assume the changed flag holds the old value, or call `hasChanged()` queries before modified flag columns are configured.

This lesson covers Envers's revision model, applying `@Audited` and `@NotAudited`, modified flags at entity/field/global-configuration levels, `hasChanged()`/`hasNotChanged()` queries, relationships and inherited objects, migrations, security, bulk DML limits, testing, and real-world business scenarios.

---

## 1. How Does Envers Store History?

Suppose the live table is:

```sql
CREATE TABLE customer_accounts (
    id BIGINT PRIMARY KEY,
    organization_id UUID NOT NULL,
    email VARCHAR(320) NOT NULL,
    display_name VARCHAR(200) NOT NULL,
    status VARCHAR(32) NOT NULL,
    credit_limit NUMERIC(18, 2),
    last_viewed_at TIMESTAMP WITH TIME ZONE
);
```

An application needs to know at which revision an account was set to `ACTIVE`, `SUSPENDED`, or `CLOSED`.

With Envers, audited entity changes can produce:

```text
customer_accounts
    id | organization_id | email | display_name | status | credit_limit
    10 | org-A           | ...   | An           | ACTIVE | 5000

REVINFO
    REV | REVTSTMP
      1 | ...
      2 | ...
      3 | ...

customer_accounts_AUD
    id | REV | REVTYPE | email | display_name | status | credit_limit | ...
    10 |  1  |    0    | ...   | An           | NEW    | 5000         | ...
    10 |  2  |    1    | ...   | An           | ACTIVE | 5000         | ...
    10 |  3  |    1    | ...   | An           | ACTIVE | 7000         | ...
```

This is a conceptual diagram. Table/column names, data types, and how revisions are recorded depend on mapping, naming strategy, and revision strategy.

Typically:

- `REV` identifies a revision.
- `REVTYPE` indicates change type (add, modify, delete).
- Audited columns hold data used by Envers to reconstruct historical state.
- One revision can encompass multiple entities modified in the same transaction.
- Revision numbers are not the number of `setStatus()` calls or user clicks on save.

### 1.1. What Is a Revision?

A revision is a historical numbering unit managed by Envers when audit work is recorded. Usually, audited changes in the same transaction share the same revision number.

Example:

```text
Transaction T1
    Customer#10.status = ACTIVE
    Customer#11.status = ACTIVE
    Commit
      |
      +-- Revision 101
            +-- Customer#10_AUD
            +-- Customer#11_AUD

Transaction T2
    Customer#10.creditLimit = 7000
    Commit
      |
      +-- Revision 102
            +-- Customer#10_AUD
```

Envers is not automatic event sourcing: audit rows represent state/revisions under ORM mechanics, not replacing domain events and full business causes of changes.

### 1.2. REVTYPE and Changed Flags Are Two Different Pieces of Information

`REVTYPE` describes whether the entity was added, modified, or deleted.

Modified flags describe **which property was considered changed at the corresponding revision**.

For example, a `REVTYPE = MOD` row may have:

```text
status_MOD       = false
credit_limit_MOD = true
display_name_MOD = false
```

Meaning the entity had a modification revision, and `creditLimit` specifically was the property marked changed.

## 2. Sample Entity for This Lesson

Spring Boot/Jakarta Persistence example with Envers:

```java
import jakarta.persistence.*;
import org.hibernate.envers.Audited;
import org.hibernate.envers.NotAudited;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

@Entity
@Table(name = "customer_accounts")
@Audited
public class CustomerAccount {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @Column(name = "organization_id", nullable = false)
    private UUID organizationId;

    @Column(nullable = false)
    private String email;

    @Column(name = "display_name", nullable = false)
    private String displayName;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private AccountStatus status;

    @Column(name = "credit_limit", precision = 18, scale = 2)
    private BigDecimal creditLimit;

    @NotAudited
    @Column(name = "last_viewed_at")
    private Instant lastViewedAt;

    protected CustomerAccount() {}

    public void rename(String newName) {
        this.displayName = newName;
    }

    public void changeStatus(AccountStatus newStatus) {
        this.status = newStatus;
    }

    public void changeCreditLimit(BigDecimal newLimit) {
        this.creditLimit = newLimit;
    }

    public void recordView(Instant at) {
        this.lastViewedAt = at;
    }
}
```

Enum:

```java
public enum AccountStatus {
    NEW, ACTIVE, SUSPENDED, CLOSED
}
```

In this configuration:

- `@Audited` on the entity asks Envers to audit supported persistent properties per mapping.
- `lastViewedAt` carries `@NotAudited` so it is not recorded as a historical property of `CustomerAccount`.
- Remaining properties, such as `status` and `creditLimit`, are audited.
- **Modified flags are not yet enabled** just because the entity has `@Audited`.

To know the `status` value at revision 25, regular audit history suffices. To easily **filter revisions where `status` actually changed**, consider modified flags.

## 3. `@Audited` and `@NotAudited`: Scope of Application

Typically an entity is marked:

```java
@Entity
@Audited
public class CustomerAccount {
    // ...
}
```

`@Audited` tells Envers to track the history of the entity and properties within audit scope. Yet some fields should not be stored:

```java
@NotAudited
private Instant lastViewedAt;
```

**`@NotAudited` means "exclude the property from auditing", not "do not store the property in the live table".**

### 3.1. Comparing `@NotAudited` and `@Transient`

| Annotation | Live Table | Envers Audit Table | Purpose |
|---|---|---|---|
| Regular `@Column` in `@Audited` entity | Stored | Usually audited per mapping | Persistent data needing history |
| `@NotAudited` + `@Column` | Still stored | Not audited | Persistent yet no need/should not keep history |
| JPA `@Transient` | Not mapped persistently | Not audited as persistent field | Computed/runtime property |
| Java `transient` | Not persistent per matching access rules | Not audited | Unsaved runtime state |
| `@Version` | Used for optimistic locking | Usually excluded from auditing by default Envers config | Concurrency management |

Detailed behaviors depend on access strategy, mapping, version, and overrides. In particular, `@Version` fields are commonly skipped by default `org.hibernate.envers.do_not_audit_optimistic_locking_field`, though verify against your project config.

### 3.2. Example of a Persistent Yet Unaudited Field

```java
@Audited
@Entity
public class ApiClient {

    @Id
    private UUID id;

    @Column(nullable = false)
    private String displayName;

    @NotAudited
    @Column(name = "last_used_at")
    private Instant lastUsedAt;
}
```

If `lastUsedAt` changes constantly while users only need display name history, omitting this timestamp from audit history helps:

- Reduce unnecessary historical data.
- Avoid pulling a high-churn field into audit snapshots.
- Simplify "business change" questions when this field carries no audit meaning.

However, if security requirements demand an activity history for API clients, excluding `lastUsedAt` from Envers does not create a replacement audit trail; a separate access log/security event mechanism is needed.

## 4. What Does an Excluded Property Affect?

Suppose:

```java
CustomerAccount c = em.find(CustomerAccount.class, id);
c.recordView(Instant.now());
```

When Hibernate flushes the persistent change to `lastViewedAt`:

- The `customer_accounts` table can be UPDATED.
- `lastViewedAt` is not stored as a historical column in `customer_accounts_AUD`.
- A change **consisting solely of unaudited properties** generally has no reason to create a new audit revision for the entity if no other audited data changes in Envers; check exact behavior per mapping, dirty tracking, and version.
- If the same transaction also changes `status`, Envers records a revision for `status`; `lastViewedAt` itself still does not become part of the historical snapshot.

### 4.1. `@NotAudited` Does Not Guarantee Removing Every Trace in the System

If a sensitive property is excluded from Envers, the data may still reside in:

- The live table.
- Database backups/snapshots.
- SQL/parameter logs if logging is enabled carelessly.
- Change data capture.
- Application logs.
- Outbox/event payloads.
- Old revision history from before the annotation changed.

Thus `@NotAudited` only configures Envers auditing for that mapping, not a sensitive-data purge policy.

### 4.2. Reading a Historical Entity Lacks Excluded Field Values

Example:

```java
CustomerAccount historical =
    auditReader.find(CustomerAccount.class, id, revision);
```

If `lastViewedAt` is not audited, **do not rely on `historical.getLastViewedAt()` as its value at the revision**. That field has no historical data for Envers to reconstruct; depending on type and mapping, the observed value may be null/default or not reconstructed per business intent.

If a history UI requires that field, excluding it may be the wrong choice.

### 4.3. Do Not Infer Change Reason from a Single Snapshot

An audit row may show status transitioned to ACTIVE, without stating "which admin" or "why". For actor info, extend the revision entity with actor/tenant/correlation metadata per policy; for business reasons, write explicit audit events/outbox records.

## 5. Choosing Which Properties to Exclude from Auditing

There is no absolute list; the decision stems from history goals and storage policies.

Common candidates to consider:

| Property Category | Example | Reason to Consider Not Auditing |
|---|---|---|
| Runtime/diagnostic | `lastViewedAt`, `lastPolledAt` | Changes frequently, low domain history value |
| Cached data | `cachedSummary` | Recomputable, not source of truth |
| Sensitive data | `apiKeyHash`, `resetToken` | Do not want old copies kept long-term |
| Technical data | `lastSyncAttemptAt` | Better suited to operational logs |
| Temporary relationships | Temporary assignment | History may be unnecessary |
| Large payloads | Large text/blob | Audit size can grow rapidly, needs separate retention |

**Warning:** examples like `apiKeyHash` may fall under specific security/audit requirements. Do not blindly exclude or retain all sensitive fields. Evaluate threat models, legal obligations, investigation needs, and retention policies.

### 5.1. Computed Data May Not Need Mapping at All

If a value can be derived from other properties and is not persisted, use a Java getter or `@Transient` instead of adding a persistent column and marking it `@NotAudited`.

### 5.2. Large Data May Require Its Own Mechanism

A document with a large `byte[] attachmentContent` should not by default audit the entire blob at every revision. Store a versioned object reference (hash/object storage key) instead of copying payloads into Envers; design immutability and historical lookup in object storage.

### 5.3. Properties Carrying Important Invariants Should Be Audited

`status`, `ownerId`, `creditLimit`, `approvalState`, or finance/permission-related properties usually need history to trace business workflows. Excluding them merely to save audit columns can lose vital data for operations and compliance.

## 6. SQL Schema Example When Excluding a Field

Mapping:

```java
@Entity
@Audited
@Table(name = "customer_accounts")
public class CustomerAccount {

    @Id
    private Long id;

    @Column(nullable = false)
    private String displayName;

    @NotAudited
    private Instant lastViewedAt;

    private String status;
}
```

The live table may contain:

```text
customer_accounts
-----------------
id
display_name
last_viewed_at
status
```

Audit table:

```text
customer_accounts_AUD
---------------------
id
REV
REVTYPE
display_name
status

-- No last_viewed_at under @NotAudited
```

Depending on naming strategy, audit columns do not necessarily match Java field names verbatim. In production, manage schemas via migrations (Flyway/Liquibase or equivalent) and verify actual DDL rather than guessing all column names from examples.

## 7. What Problem Do Modified Flags Solve?

Suppose revision history for Customer#10:

| Revision | displayName | status | creditLimit |
|---:|---|---|---:|
| 21 | An | NEW | 5,000 |
| 22 | An | ACTIVE | 5,000 |
| 23 | An Nguyen | ACTIVE | 5,000 |
| 24 | An Nguyen | ACTIVE | 7,000 |

If you only need state at revision 23, Envers reads the snapshot.

To answer **"Which revisions changed status?"**, you could compare snapshots across revisions. However:

- Many revisions must be fetched to compare.
- There may be many properties and many entities.
- Entity additions/deletions, relationships, nulls, and custom types must be accounted for.
- History queries become hard to optimize.

**Modified flags** are metadata columns written by Envers alongside the audit row for each enabled property, typically boolean.

Example:

```text
customer_accounts_AUD
----------------------------------------------------------------
id | REV | REVTYPE | display_name | status | credit_limit
   | DISPLAY_NAME_MOD | STATUS_MOD | CREDIT_LIMIT_MOD
----------------------------------------------------------------
10 | 22  | MOD     | An           | ACTIVE | 5000
   | false            | true       | false

10 | 23  | MOD     | An Nguyen    | ACTIVE | 5000
   | true             | false      | false

10 | 24  | MOD     | An Nguyen    | ACTIVE | 7000
   | false            | false      | true
```

Thanks to this, a history query can filter where `status` changed without manually comparing rows in Java.

### 7.1. The Changed Flag Is Revision Metadata

`STATUS_MOD = true` is understood in the context of the audit row/revision: Envers recorded `status` changed in that revision according to Envers's change-tracking/mapping.

It does **not** mean:

- Current status differs from default value.
- Status changed right before the user opened the page.
- There was a dedicated SQL UPDATE statement solely for status.
- Setter `setStatus()` was called at least once.
- A user viewed that record.
- The final database row was committed if the transaction actually rolled back.

### 7.2. Envers Is Not a Source-Level Assignment Tracker

A Java method may call a setter multiple times in one transaction:

```java
account.changeStatus(AccountStatus.SUSPENDED);
account.changeStatus(AccountStatus.ACTIVE);
```

If the final value equals the initial value at flush time, the ORM may not generate an audited modification for status. Modified flags reflect Envers and dirty-checking semantics, **not counting every setter invocation**.

## 8. Enabling Modified Flags at the Entity Level

Common approach:

```java
import org.hibernate.envers.Audited;

@Entity
@Audited(withModifiedFlag = true)
public class CustomerAccount {

    @Id
    private Long id;

    private String displayName;

    private String status;

    private BigDecimal creditLimit;

    @NotAudited
    private Instant lastViewedAt;
}
```

With this configuration, Envers typically generates modified flag columns for supported audited properties, such as:

```text
displayName_MOD
status_MOD
creditLimit_MOD
```

Actual column names go through naming strategy and the default `_MOD` or configured suffix; **do not expect a modified flag for `lastViewedAt`** because that field is excluded from auditing.

### 8.1. Advantages

- No need to annotate every audited property individually.
- Can use `hasChanged()` on many frequently queried properties.
- Standardizes conventions across the whole entity.

### 8.2. Costs

- Increases column count in each audit table.
- Increases written data and storage.
- With many properties, audit schemas and migrations grow larger.
- May require indexes and query tuning per workload.
- Future suffix/naming changes require migrations.

Do not enable flags system-wide just thinking "a few extra boolean columns are negligible" when there are hundreds of entities and many audited fields.

## 9. Enabling Modified Flags Only for Selected Properties

If only `status` and `creditLimit` need change-history filtering, keep normal auditing on the entity and put `@Audited(withModifiedFlag = true)` on just the properties needing flags.

Example:

```java
@Entity
@Audited
public class CustomerAccount {

    @Id
    private Long id;

    private String displayName;

    @Audited(withModifiedFlag = true)
    private AccountStatus status;

    @Audited(withModifiedFlag = true)
    private BigDecimal creditLimit;

    @NotAudited
    private Instant lastViewedAt;
}
```

Intent:

- `displayName` is audited without necessarily having a modified flag column.
- `status` and `creditLimit` are audited and have changed flags.
- `lastViewedAt` is not audited and has no modified flag.

Check your exact version/mapping if both class-level and field-level annotations specify differing `withModifiedFlag` values, as effective mapping/overrides should be verified against actual DDL.

### 9.1. Why Choose Based on Business Questions?

For example:

- Support teams often ask "when did status change?" → flag on `status`.
- Credit managers ask "when did credit limit change?" → flag on `creditLimit`.
- Rarely does anyone query "all revisions where displayName changed" → flag may not be needed yet.

This lowers cost while still serving key historical queries.

### 9.2. Cannot Enable a Flag on a `@NotAudited` Field to Get History

Wrong idea example:

```java
@NotAudited
@Audited(withModifiedFlag = true)
private String secret;
```

The two annotations have conflicting intent: one excludes the field from auditing, the other requests auditing/change flag. Do not combine them as a trick to "store only changed boolean without storing value" and expect Envers to support it as desired.

If you need to know **a secret was rotated** without storing the old secret, design another audit-safe property like `secretRotationAt`, `secretVersion`, or a `SecretRotated` domain event and audit that property/event. Do not force Envers to store secret values just to get proof of change.

## 10. Enabling Modified Flags at Configuration Scope

Envers has a property to enable modified flags broadly:

```properties
org.hibernate.envers.global_with_modified_flag=true
```

In Spring Boot, Hibernate properties can be passed via:

```properties
spring.jpa.properties.org.hibernate.envers.global_with_modified_flag=true
```

When enabled globally, Envers can create flags for audited properties across many audited entities per that version's effective mapping.

### 10.1. Global Configuration Does Not Remove Schema Review

If a system has:

- 120 audited entities.
- An average of 25 audited properties per entity.

you could end up managing thousands of modified-flag columns across audit tables. This is only an illustrative estimate, yet enough to show costs must be evaluated before enabling the global setting.

### 10.2. Do Not Apply Globally When Only a Few Reports Need It

If one report only filters changes to `Invoice.status`, enable the flag on that exact field instead of all fields of all entities.

### 10.3. Changing the Property in an Existing Application

If audit tables already exist, changing Java annotations or properties **does not ensure the database automatically gets flag columns**. With `ddl-auto=validate` or Flyway/Liquibase-managed migrations, the app may fail at startup or on SQL INSERT when columns are missing.

Apply the corresponding migration before deploying code that expects to write flags.

## 11. Naming Modified-Flag Columns

Envers supports a configurable suffix for modified flag columns. Common property:

```properties
org.hibernate.envers.modified_flag_suffix=_MOD
```

This expresses the common convention: data column `status` gets `status_MOD`. Naming strategies may alter casing and physical names.

### 11.1. Setting a Custom Name per Field

`@Audited` supports configuring `modifiedColumnName` in Envers versions that provide it:

```java
@Audited(
    withModifiedFlag = true,
    modifiedColumnName = "status_changed"
)
@Enumerated(EnumType.STRING)
private AccountStatus status;
```

This is an example when the application wants a clearer audit column name than the `status_MOD` convention.

### 11.2. When Is a Custom Name Needed?

- Audit schema already follows its own convention.
- DB enforces identifier length limits.
- Nested/embedded properties produce overly long names.
- SQL reports should be easier to read.
- Collision with an existing column must be avoided.

### 11.3. Do Not Arbitrarily Change Suffixes Once Data Exists

Changing `_MOD` to `_CHANGED` can make Envers mapping look for columns different from the existing schema. You must:

1. Identify all affected audit tables.
2. Create column rename/add migrations.
3. Decide historical flag values.
4. Deploy under a compatibility plan.
5. Verify `hasChanged()` queries still work.

Renaming metadata columns is not cosmetic in a system that already has history.

## 12. Querying Revisions with AuditReader

Envers provides `AuditReader`, typically obtained from `AuditReaderFactory`:

```java
import jakarta.persistence.EntityManager;
import org.hibernate.envers.AuditReader;
import org.hibernate.envers.AuditReaderFactory;

AuditReader reader = AuditReaderFactory.get(entityManager);
```

Reading an entity at a revision:

```java
CustomerAccount historic = reader.find(
    CustomerAccount.class,
    customerId,
    revisionNumber
);
```

Finding the list of revisions with entity changes:

```java
List<Number> revisions = reader.getRevisions(
    CustomerAccount.class,
    customerId
);
```

### 12.1. `getRevisions` Does Not Tell Which Field Changed

`reader.getRevisions(...)` returns revision numbers for the audited entity, not a map of changed fields.

You could read each revision and compare snapshots manually, yet if the frequent question is "which revisions changed status?", modified flags and Envers AuditQuery are a better fit.

### 12.2. Revision Number Differs from Timestamp

`REV` is a revision number from a generator; timestamps come from revision metadata and do not let you infer "all changes second-by-second" by adding/subtracting revisions.

Use Envers APIs to query revisions/timestamps instead of guessing time intervals from numeric values.

## 13. `AuditEntity.property(...).hasChanged()`

When `status` has a valid modified flag, you can query revisions where this field was marked changed:

```java
import org.hibernate.envers.AuditReader;
import org.hibernate.envers.AuditReaderFactory;
import org.hibernate.envers.query.AuditEntity;

AuditReader reader = AuditReaderFactory.get(em);

@SuppressWarnings("unchecked")
List<Object[]> history = reader.createQuery()
    .forRevisionsOfEntity(
        CustomerAccount.class,
        false,
        true
    )
    .add(AuditEntity.id().eq(customerId))
    .add(AuditEntity.property("status").hasChanged())
    .addOrder(AuditEntity.revisionNumber().asc())
    .getResultList();
```

Explanation:

- `forRevisionsOfEntity(CustomerAccount.class, false, true)` requests revision history results including metadata rather than entities only; the third parameter includes deleted revisions per the API.
- `AuditEntity.id().eq(customerId)` filters to one entity.
- `AuditEntity.property("status").hasChanged()` uses `status`'s modified flag.
- `addOrder(...asc())` orders by revision number.
- Results as `Object[]` typically contain historical entity, revision entity, and `RevisionType` in the three-element API shape; verify result shape for your actual method/version.

### 13.1. Why Not Use `WHERE status = 'ACTIVE'` Instead of `hasChanged`?

Querying:

```java
.add(AuditEntity.property("status").eq(AccountStatus.ACTIVE))
```

filters audit snapshots whose **status value is ACTIVE**. Yet many revisions can carry status ACTIVE even when that revision only modified `displayName` or `creditLimit`.

By contrast:

```java
.add(AuditEntity.property("status").hasChanged())
```

filters revisions where **status's changed flag** was recorded as true.

Two different questions:

- "What state did the entity have at revision R?" → filter snapshot value.
- "Was status modified at revision R?" → modified flag.

### 13.2. Adding a New-Value Condition

If you want revisions where status changed **to ACTIVE**:

```java
.add(AuditEntity.property("status").hasChanged())
.add(AuditEntity.property("status").eq(AccountStatus.ACTIVE))
```

This is the intersection of two conditions: field changed and snapshot value equals ACTIVE.

Depending on data/behavior on `ADD` and `DEL`, you may also need `AuditEntity.revisionType()` to include only modifications.

## 14. `hasNotChanged()`: Property Did Not Change in a Revision

When a modified flag is present, Envers also supports the `hasNotChanged()` predicate:

```java
List<?> rows = reader.createQuery()
    .forRevisionsOfEntity(
        CustomerAccount.class,
        false,
        false
    )
    .add(AuditEntity.id().eq(customerId))
    .add(AuditEntity.property("status").hasNotChanged())
    .getResultList();
```

This means in the audited revisions examined, `status` **was not marked changed**.

### 14.1. `hasNotChanged` Does Not Return Every Transaction That Did Not Touch Status

Suppose there are 10,000 transactions in the system, while Customer#10 only has 3 audit revisions. `hasNotChanged()` examines **Customer#10's audit rows**, without inventing rows for every transaction where Customer#10 was untouched.

If there is no audit row at revision 500, the query cannot "return revision 500 with status not changed" as an event of that entity.

### 14.2. Distinguish "Unchanged" from "Never Evaluated"

A false flag speaks about that specific audited row; it does not conclude the business never called a setter, never read the entity, or never ran a command that ultimately rolled back.

### 14.3. When Is `hasNotChanged` Useful?

- Finding revisions that changed `creditLimit` while keeping `status` unchanged.
- Comparing groups of changes to classify updates.
- Checking a rule like "only financial fields changed in this revision".

Example:

```java
.add(AuditEntity.property("creditLimit").hasChanged())
.add(AuditEntity.property("status").hasNotChanged())
```

This query uses two flags; if one field lacks a modified flag, the query may be unsupported or fail depending on mapping/version.

## 15. Distinguishing ADD, MOD, and DEL When Reading Flags

Envers has the standard `RevisionType`:

```java
import org.hibernate.envers.RevisionType;

RevisionType.ADD;
RevisionType.MOD;
RevisionType.DEL;
```

Typically the database stores a corresponding column like `REVTYPE`, whose values may map to numbers 0/1/2 under common mappings.

### 15.1. ADD Revisions

When an entity is created, audited properties appear for the first time. Modified flags on ADD may be set according to Envers's semantics for new entities (often meaning the properties were introduced into history), **and should not be interpreted as a property having just changed relative to an already-existing entity snapshot**.

If a report only wants "status changes on an existing entity", filter `RevisionType.MOD`:

```java
.add(AuditEntity.revisionType().eq(RevisionType.MOD))
.add(AuditEntity.property("status").hasChanged())
```

### 15.2. MOD Revisions

This is the canonical case for interpreting `status_MOD` true/false on audited changes to an existing entity.

### 15.3. DEL Revisions

Under common Envers configuration, a DEL row may retain only ID/revision metadata while other data is null, unless a delete-storage setting (such as `store_data_at_delete` in supported versions) is enabled.

Therefore:

- Do not assume DEL row values or flags behave identically to MOD.
- Verify data/DDL/behavior under your specific revision strategy and settings.
- In "which field changed" reports, filter MOD specifically to avoid ambiguity around deletions.

### 15.4. One Transaction Modifying Multiple Fields

If a transaction changes both `status` and `creditLimit`, a MOD audit row can have:

```text
STATUS_MOD       = true
CREDIT_LIMIT_MOD = true
DISPLAY_NAME_MOD = false
```

The same revision can have multiple flags true; there is no guarantee of "one revision, only one field changed".

## 16. Modified Flags Do Not Store Old Values

Suppose:

```text
Revision 18: status = NEW
Revision 19: status = ACTIVE, STATUS_MOD = true
```

The flag `STATUS_MOD = true` says status changed at revision 19, **without directly storing the value NEW**.

To display:

```text
18 -> 19: NEW -> ACTIVE
```

you need data from two appropriate snapshots:

1. Historical entity at revision 19 (new value).
2. Historical state from the entity's preceding revision (old value).
3. Compare fields with null and mapping rules.

### 16.1. The Preceding Revision Is the Entity's Revision, Not Necessarily `REV - 1`

For example, Customer#10 has revisions `[3, 9, 27]`.

To get the old state before revision 27, Customer#10's previous audited revision is 9, not 26.

Do not call `reader.find(Customer.class, id, revision - 1)` assuming it is the immediately preceding audit row; Envers may return state as-of that point, yet when listing change events you must determine the entity's actual previous revision.

### 16.2. Cannot Recover Old Values of `@NotAudited` Fields from Envers

If `secret` is not audited, a modified flag on another audit-safe field may show a rotation event occurred without recovering the prior secret. That is usually the exact security behavior desired.

## 17. Example: Status Change History Report

A service building a DTO:

```java
public record StatusChangeRow(
    Number revision,
    AccountStatus status,
    RevisionType revisionType
) {}
```

Illustrative code:

```java
@Transactional(readOnly = true)
public List<StatusChangeRow> listStatusChanges(
        Long accountId) {

    AuditReader reader = AuditReaderFactory.get(em);

    @SuppressWarnings("unchecked")
    List<Object[]> rows = reader.createQuery()
        .forRevisionsOfEntity(
            CustomerAccount.class,
            false,
            false
        )
        .add(AuditEntity.id().eq(accountId))
        .add(AuditEntity.revisionType().eq(RevisionType.MOD))
        .add(AuditEntity.property("status").hasChanged())
        .addOrder(AuditEntity.revisionNumber().asc())
        .getResultList();

    return rows.stream()
        .map(tuple -> {
            CustomerAccount state =
                (CustomerAccount) tuple[0];

            Object revisionEntity = tuple[1];
            RevisionType type =
                (RevisionType) tuple[2];

            Number rev = extractRevisionNumber(revisionEntity);

            return new StatusChangeRow(
                rev,
                state.getStatus(),
                type
            );
        })
        .toList();
}
```

`extractRevisionNumber(...)` is an application helper; how revision IDs are extracted depends on the project's revision entity class (default/custom). The snippet only illustrates standard query API shape and requires adding appropriate getters/imports.

### 17.1. Do Not Hardcode Casting Revision Entity to Long

When `forRevisionsOfEntity(..., false, ...)` returns metadata, the second element is usually a **revision entity object**, not necessarily a `Number`. If using a custom revision entity containing actor and timestamp, cast to that class and read its ID.

### 17.2. Authorization of Audit History

A history report may contain PII or values from before permissions were restricted. Even if the current entity exposes only a few fields, audit rows can reveal older values.

Check:

- Tenant/resource authorization before querying.
- Whether `VIEW_HISTORY` permission differs from `VIEW_CURRENT`.
- Redaction and retention of audit data.
- Never expose entire historical objects directly over JSON arbitrarily.

Envers does not define ACLs for audit history on its own.

## 18. Why Might `hasChanged` Fail When Flags Are Not Enabled?

Suppose entity:

```java
@Entity
@Audited
public class Invoice {

    @Id
    private Long id;

    private String status;
}
```

You write:

```java
reader.createQuery()
    .forRevisionsOfEntity(Invoice.class, false, true)
    .add(AuditEntity.property("status").hasChanged())
    .getResultList();
```

If no modified flag for `status` is configured/mapped, Envers lacks the metadata column needed to filter as requested. Depending on version, it may throw an exception when building/executing the audit query.

**You cannot simply add `hasChanged()` in a Java query and assume Envers will compare all historical records automatically to detect changed fields.**

### 18.1. Enabling Flags Changes Both Mapping and Schema

Adding:

```java
@Audited(withModifiedFlag = true)
private String status;
```

may require a migration to add `status_MOD` to `invoice_AUD`.

### 18.2. Do Not Forget Pre-Migration Historical Data

Suppose audit rows exist from before modified flags existed. Adding a column:

```sql
ALTER TABLE invoice_AUD
ADD COLUMN status_MOD BOOLEAN;
```

may leave old rows with `NULL`. Querying `hasChanged()` on old data will not automatically yield accurate answers because that metadata was never recorded.

Options:

- Accept supporting modified flags only for new revisions and document the effective cutoff.
- Backfill flags via a process comparing history per entity, revision, and old data if feasible.
- Provide a separate report with "unknown before revision X" semantics.
- Restrict queries to the post-migration period.

Do not blindly set all old rows' flags to `false` without proving they did not change; doing so creates false history.

## 19. Migration When Starting to Use Modified Flags

A suitable design process:

### 19.1. Survey Actual Schema and Queries

- Which entities have `@Audited`?
- Which audit tables already exist?
- Which fields will enable `withModifiedFlag`?
- How many audit rows exist? What is the retention?
- Do legacy tools/reports depend on audit table columns?
- Are there custom naming strategies or quoted identifiers?

### 19.2. Define Target Schema

Example:

```sql
ALTER TABLE customer_accounts_AUD
ADD COLUMN status_MOD BOOLEAN;

ALTER TABLE customer_accounts_AUD
ADD COLUMN credit_limit_MOD BOOLEAN;
```

This is illustrative SQL; adjust data types/column names for your actual database/dialect/schema.

### 19.3. Decide on Legacy Data

If not backfilled, `NULL` should be treated as "changed flag information unavailable", not "false".

If backfilling, build a process comparing audited snapshots in strict revision order, accounting for ADD/MOD/DEL, nulls, custom types, and relationships. For large datasets, run chunked migrations and benchmark performance.

### 19.4. Plan the Rollout

If application code starts INSERTing into `status_MOD` before the migration is applied, SQL errors can happen.

A rollout plan typically includes:

1. Add compatible audit flag columns first.
2. Deploy code with flags enabled.
3. Confirm new audit rows write flags properly.
4. Update `hasChanged` reports/queries.
5. Backfill or communicate historical boundaries if needed.
6. Run monitoring/schema validation.

### 19.5. Do Not Treat Hibernate `ddl-auto=update` as a Migration Strategy

In production, changing Envers metadata requires managed schema migrations with rollback plans, backups, and data verification. Automatic Hibernate schema updates may not handle backfills, indexes, column renames, or multi-version compatibility across deployments.

## 20. Switching from Audited to `@NotAudited` After the System Is Running

Suppose `apiKeyHash` was previously audited, and now you decide to stop storing it:

```java
@NotAudited
@Column(name = "api_key_hash")
private String apiKeyHash;
```

Consequences:

- New revisions stop recording this property per the new mapping.
- The old column in the audit table may still exist.
- **Old historical values are not automatically deleted**.
- Reports reading history via the new mapping may stop returning the old field, yet the database still holds the data.
- Backups and replicas may also retain old information.

### 20.1. Old Data Security Issue

If the goal of excluding the field is retention/privacy, adding `@NotAudited` only stops future writes. Removing past data requires a remediation program covering:

- Which data is sensitive?
- Must it be deleted/anonymized in audit tables, backups, replicas, logs, or exports?
- Are there legal obligations to retain or erase?
- Are any triggers/indexes/constraints affected?
- How is revision consistency preserved?

Do not run arbitrary `DELETE FROM ..._AUD` SQL to "clean up a field" and corrupt audit history, referential integrity, or compliance requirements.

### 20.2. Do Not Change a Field to `@Transient` Just to Prevent Auditing

If the field still needs to be stored in the live table, `@Transient` makes it non-persistent in JPA. That is a much bigger business data mapping change than `@NotAudited`.

## 21. Inherited Properties: `@AuditOverride`

In systems with `@MappedSuperclass`, certain properties are inherited by many entities. Example:

```java
@MappedSuperclass
public abstract class OperationalMetadata {

    @Column(name = "created_by")
    private String createdBy;

    @Column(name = "last_sync_attempt_at")
    private Instant lastSyncAttemptAt;
}
```

One entity might want to audit `createdBy` while excluding `lastSyncAttemptAt`.

Envers supports `@AuditOverride` / `@AuditOverrides` for certain inherited or component property overrides per mapping/version.

Intent example:

```java
import org.hibernate.envers.AuditOverride;
import org.hibernate.envers.Audited;

@Entity
@Audited
@AuditOverride(
    forClass = OperationalMetadata.class,
    name = "lastSyncAttemptAt",
    isAudited = false
)
public class Invoice extends OperationalMetadata {

    @Id
    private Long id;

    private String status;
}
```

### 21.1. When to Use `@AuditOverride`?

- A shared base class exists, yet each entity has a different audit policy.
- An embeddable contains multiple fields, and a specific entity only needs to audit part of it.
- Cannot place `@NotAudited` directly on the base field because it would affect other entities.

### 21.2. Do Not Use Overrides to Replace Security Architecture

An override only adjusts audit mapping. If a field carries sensitive data needing a system-wide retention policy, establish a shared convention rather than letting every entity toggle it arbitrarily without oversight.

### 21.3. Verify Annotation Placement

JPA has field access and property access. Hibernate Envers reads metadata per mapping. An override with the wrong Java property name or placed inconsistently with the access strategy may not have the expected effect. Verify DDL/behavior on the actual version.

## 22. Entity Relationships: Not Auditing an Association vs. Not Auditing the Target

Suppose `Invoice` references `Currency`:

```java
@Entity
@Audited
public class Invoice {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    private Currency currency;
}
```

There are two separate questions:

1. Do we need history of **which currency the invoice pointed to**?
2. Do we need history of **attributes inside Currency**?

### 22.1. `@NotAudited` on an Association

```java
@NotAudited
@ManyToOne(fetch = FetchType.LAZY)
private Currency currency;
```

Intent: this association is excluded from Invoice's audit history. Querying Invoice at an old revision cannot by default tell which Currency was attached back then.

### 22.2. Auditing an Association Whose Target Entity Is Not Audited

For rarely changing or non-audited reference data, Envers provides a mechanism like:

```java
import org.hibernate.envers.RelationTargetAuditMode;

@Audited(
    targetAuditMode = RelationTargetAuditMode.NOT_AUDITED
)
@ManyToOne(fetch = FetchType.LAZY)
private Currency currency;
```

Intent: Envers tracks the association on Invoice, yet target Currency has no separate audit history, so historical associations can point to **the current state** of Currency instead of a historical Currency snapshot.

This differs from `@NotAudited` on the association itself.

### 22.3. Beware When Reference Data Meaning Changes

If Currency has display names or conversion rules that change, historical Invoices may point to the current Currency; displaying "Currency name in the past" may be inaccurate if the UI reads current target state.

If audit reports require an exact snapshot of reference data, audit the target or store an immutable code/snapshot appropriate to the domain.

### 22.4. `targetAuditMode` Depends on Mapping

Not every association type, composite key, or collection shares identical `NOT_AUDITED` target semantics. Special mechanisms such as `@AuditJoinTable`, `@NotFound`, join tables, and target entity auditing should be checked against your Hibernate Envers version.

## 23. Collections and Modified Flags

An entity has:

```java
@Entity
@Audited(withModifiedFlag = true)
public class PurchaseOrder {

    @Id
    private Long id;

    @OneToMany(mappedBy = "order")
    private List<OrderLine> lines = new ArrayList<>();
}
```

A common question is: "When an OrderLine is added or removed, will `lines_MOD` automatically be right?"

The answer cannot be simplified to "every change in the object graph flips every flag".

### 23.1. Distinguish Ownership and Association Mapping

- Relationship owning side and inverse side differ.
- `@OneToMany(mappedBy=...)` may not own the FK.
- Collection auditing may need an audit join table or child entity tracking.
- Collection dirty checking has its own behavior.
- Changing a scalar property of a child is not necessarily treated as a **collection membership change** on the parent.

### 23.2. A Collection Flag Does Not Aggregate All Child Changes

Example:

```java
OrderLine line = em.find(OrderLine.class, id);
line.changeQuantity(4);
```

Even though OrderLine is audited, do not conclude `PurchaseOrder.lines_MOD` will definitely be true. Collection membership may be unchanged; only child scalar `quantity` changed.

If you need a report of "all changes related to the Order aggregate", design queries/metadata aggregating child revisions, or emit domain events at the application layer.

### 23.3. Avoid Inferring Over Inverse Collections After Clear

In batch imports, adding a child with `line.setOrder(parentRef)` does not mean a managed inverse collection on the parent was dirty-checked. Envers tracks actual events/mappings; test association revision flags along exact persist/update/remove paths.

### 23.4. When to Exclude an Association from Auditing?

If an association is purely cache/temporary with no historical value, `@NotAudited` may fit. However, if it represents ownership, approver, group members, or business relationship state, omitting auditing can lose investigative data.

## 24. Embeddables and Nested Properties

An entity has a value object:

```java
@Embeddable
public class MailingAddress {

    private String city;
    private String postalCode;
    private String street;
}
```

Entity:

```java
@Entity
@Audited
public class CustomerAccount {

    @Id
    private Long id;

    @Embedded
    private MailingAddress address;
}
```

When auditing/modified-flagging components inside an embeddable:

- Check how Hibernate Envers flattens/maps component fields into audit columns.
- Verify whether flags live on the container property or nested fields per version/mapping.
- Use Envers-supported overrides/annotations when excluding a nested property.
- Verify whether `AuditEntity.property(...).hasChanged()` accepts the nested path in your specific version.
- Do not invent an SQL flag name like `address_city_MOD` and assume Envers metadata matches.

### 24.1. Distinguish Replacing an Object from Changing Values

Code:

```java
customer.setAddress(
    new MailingAddress("Hanoi", "100000", "Street A")
);
```

If the new address has the exact same persistent values as the old one, dirty checking and Envers do not necessarily treat components as changed merely because the Java object reference changed.

### 24.2. Custom Types Need Accurate Equals/Dirty Checking

With `AttributeConverter`, custom basic types, or mutable value objects, how Hibernate detects changes depends on equality/mutability plans. If changed-flag logic is critical, write integration tests for null→value, value→null, and updating a field with the same value.

## 25. Entity Version and Modified Flags

Many audited entities have:

```java
@Version
private long version;
```

Hibernate uses `@Version` for optimistic locking. Envers by default usually excludes the version field per setting:

```properties
org.hibernate.envers.do_not_audit_optimistic_locking_field=true
```

### 25.1. Version Incrementing Does Not Mean Every Field Changed

A revision can increment version on entity update, yet that does not tell whether `status` or `displayName` changed. Only modified flags carry field-specific information when configured.

### 25.2. Do Not Use `@Version` as Change History

The version column increments on updates without storing old snapshots or actor/timestamp. Envers revision numbers and entity versions are **two distinct concepts**.

### 25.3. When Using Bulk SQL

Bulk HQL/Criteria UPDATEs normally do not automatically increment `@Version` per entity lifecycle unless handled explicitly, nor does Envers receive per-row entity lifecycle audit events. Modified flags do not cure that limitation.

## 26. Which Operations Does Envers Typically Track?

Entity lifecycle path:

```java
@Transactional
public void changeAccountStatus(Long id, AccountStatus status) {
    CustomerAccount account =
        em.find(CustomerAccount.class, id);

    if (account == null) {
        throw new IllegalArgumentException("Not found");
    }

    account.changeStatus(status);
}
```

The managed entity is dirty-checked by Hibernate, producing an UPDATE if persistent state meaningfully changed. With Envers listeners active, entity audit revisions and modified flags are recorded when the transaction flushes/commits per configuration.

### 26.1. Multiple Edits Before Flush

```java
account.changeStatus(AccountStatus.SUSPENDED);
account.changeStatus(AccountStatus.ACTIVE);
```

If final state equals initial state, dirty checking may produce no change as expected. Do not treat every setter invocation as an immutable Envers event.

### 26.2. persist and remove

```java
em.persist(account);
em.remove(account);
```

Envers has ADD/DEL semantics per entity lifecycle, yet the net effect of multiple operations within the same transaction may be coalesced or behave differently from an external command log. Test real workflows rather than expecting one audit row per call.

### 26.3. Rollback

If the transaction rolls back, audit rows belonging to the same database transaction normally roll back too. Do not send audit events outside the DB just because Envers prepared SQL if the business requires committed changes only.

## 27. Bulk HQL/Criteria and Native SQL Bypass Entity Audit Paths

Bulk update example:

```java
int changed = em.createQuery("""
    update CustomerAccount a
    set a.status = :status
    where a.organizationId = :orgId
    """)
    .setParameter("status", AccountStatus.SUSPENDED)
    .setParameter("orgId", orgId)
    .executeUpdate();
```

This is **bulk DML** running directly against the database per the query, without loading managed entities and running per-row entity lifecycle updates.

Important consequences:

- Envers typically **does not automatically generate per-entity audit revisions** for bulk-updated rows.
- Modified flags are not automatically written per row.
- Per-entity `@PreUpdate` callbacks do not run.
- Entities already loaded in the persistence context may become stale.
- Versioning and cache invalidation need separate policies.

### 27.1. Native SQL and JDBC

`EntityManager.createNativeQuery(...)` or `JdbcTemplate.update(...)` also does not turn each modified row into an Envers entity event. Database triggers can still fire, yet that is a different mechanism from Envers.

### 27.2. Do Not Use Envers as Proof Every DB Write Was Audited

If the system has multiple writers — batch jobs, SQL maintenance scripts, import tools, ETL — inventory which write paths pass through the Hibernate entity lifecycle and which do not. If all must be audited, database auditing/CDC/triggers or a dedicated workflow may be needed.

### 27.3. When Bulk Updates Are Mandatory

Consider:

1. Switching to managed entity updates in chunks if row count/performance allows.
2. Writing audit rows/metadata via a purpose-built mechanism with clear DB transaction and revision semantics (without pretending to match Envers unless guaranteed).
3. Using appropriate database change capture/event sourcing.
4. Recording a domain-level bulk operation event if the business only requires a summary.

Do not manually insert a few `_AUD` columns while ignoring revision consistency, revision strategies, composite keys, foreign keys, ordering, and metadata.

## 28. Modified Flags and Dirty-Checking Accuracy

Envers relies on Hibernate entity state/mapping/event infrastructure to detect changes. Therefore understand several cases.

### 28.1. Reassigning the Same Value

```java
account.changeStatus(AccountStatus.ACTIVE);
// Status was already ACTIVE before the call.
```

If there is no actual value change, Hibernate may not emit an UPDATE/audit revision for status. A modified flag is not a "setter invoked flag".

### 28.2. Null to Non-Null

```text
creditLimit: null -> 1000
```

This is a meaningful change; the appropriate modified flag should reflect the changed property if the entity update is audited via a supported path.

### 28.3. Non-Null to Null

```text
displayName: "An" -> null
```

This is also a change, though it may be rejected by a database `NOT NULL` constraint. If the transaction rolls back, no audit row is committed.

### 28.4. Mutable Types and Deep Changes

A JSON/custom mutable type field might be mutated *in-place* without changing the object reference. If Hibernate mapping/mutability plans do not detect it properly, Envers cannot reliably emit changed flags either.

Use immutable value objects, proper custom-type equality, and dirty tracking; test mappings when fields are critical.

### 28.5. Precision and Converters

For timestamps/numbers, Java values may differ while database column precision rounds to the same value. With `AttributeConverter` or custom types, understand Hibernate snapshot equality. Do not take every pre-flush Java difference as 100% proof of differing historical SQL values.

## 29. Modified Flags Do Not Solve Concurrency and Overwrites

Two users edit Customer#10 concurrently. Envers can record sequential revisions upon commits, yet does not prevent lost updates if transaction concurrency policies are missing.

### 29.1. Optimistic Locking

`@Version` can detect certain conflicts when Hibernate UPDATEs a managed entity.

```java
@Version
private long version;
```

A transaction losing the version check rolls back, so its audit revision is not committed. Modified flags only describe changes audited successfully.

### 29.2. Example Scenario

```text
T1: Alice loads status=NEW, version=1
T2: Bob loads status=NEW, version=1

T1: status=ACTIVE -> commit (version=2)
T2: status=SUSPENDED -> version conflict -> rollback
```

Envers should not be expected to also record "the revision where Bob changed status" if Bob's transaction rolled back. To audit **attempts** including failures, use a separate event/audit mechanism distinct from committed state history.

### 29.3. Concurrent Field Updates

Two users modifying two different fields while sharing `@Version` can still conflict. That is an aggregate concurrency decision, unrelated to whether modified flags exist.

## 30. Should Changed Flags Be Used as Change Events for Integration?

Suppose an external service needs notifications whenever `creditLimit` changes. You could use history queries filtering `creditLimit_MOD = true` and poll revisions.

Recognize the limitations:

- Envers is not a message queue with automatic delivery guarantees.
- A revision entity can record multiple entities per transaction.
- A poller needs checkpoints/idempotency.
- Bulk SQL can skip Envers.
- Permission/tenant scope must be enforced.
- Audit rows can be purged per retention.
- Deleted entities and data-at-delete need separate handling.

If downstream systems need near-real-time business events, **transactional outbox** is usually a much clearer choice.

### 30.1. A Changed Flag Carries Incomplete Business Meaning

`creditLimit_MOD = true` only says the field changed, not:

- Who approved it?
- Why was the limit raised/lowered?
- Which business request caused it?
- Was it a system adjustment?
- Does the customer need notification?

A `CreditLimitApproved` domain event can carry dedicated fields and delivery guarantees.

### 30.2. When Is Envers Well-Suited for Reporting?

- Looking up state history.
- Finding revisions where a field changed.
- Comparing before/after values.
- Investigating business discrepancies when audit coverage is complete.
- Showing a timeline to authorized staff.

Use Envers for **historical queries**, rather than turning it into a business execution bus.

## 31. Query Performance with `hasChanged`

An audit table can grow very large. A query filtering:

```java
.add(AuditEntity.property("status").hasChanged())
.add(AuditEntity.id().eq(accountId))
```

should normally include narrowing conditions such as:

- Entity ID.
- Revision range/timestamp window.
- Validated organization/tenant scope.
- Revision type.
- Pagination/batch processing as supported by API.

### 31.1. Indexes on Audit Tables

An index can serve queries by entity ID and revision:

```sql
CREATE INDEX idx_customer_aud_id_rev
ON customer_accounts_AUD (id, REV);
```

If the system heavily filters `status_MOD` on large datasets, consider indexes/partial indexes per dialect after measuring query plans. Do not assume indexing a boolean column is always helpful since selectivity can be very low.

### 31.2. Query Plans Depend on Revision Strategy

Envers has revision strategies such as DefaultAuditStrategy and ValidityAuditStrategy (depending on version/configuration) with different ways of determining revision validity. Query reconstruction and performance can differ.

Modified flags are metadata inside audit rows and do not replace validity interval semantics of each entity snapshot.

### 31.3. Do Not Load All Revisions and Filter in Java

Inefficient example:

```java
List<Number> revs = reader.getRevisions(
    CustomerAccount.class,
    accountId
);

for (Number rev : revs) {
    CustomerAccount oldState =
        reader.find(CustomerAccount.class, accountId, rev);
    // Compare all fields...
}
```

With a few dozen revisions this is acceptable for simple cases. With millions of rows or repeated queries, it causes heavy I/O. If modified flags are enabled with matching semantics, use an audit query with `hasChanged()` to filter in the database.

## 32. Audit History in Multi-Organization Systems

For example, `CustomerAccount` has `organizationId`.

Current repositories may apply tenant filters or `@TenantId`, yet do not assume every AuditReader query automatically carries the same authorization policy as current repositories.

### 32.1. Safety Rules

- Verify the principal belongs to the accessed organization.
- Verify permission to view the resource's history.
- Scope audit queries by authenticated ID/resource.
- Never return the entire audit table without tenant boundaries.
- Test a user from org A requesting entity history of org B.
- Do not rely on unguessable global IDs in place of authorization.

### 32.2. Past Access Rights Data

A document that transferred owners or organizations may have particularly sensitive history. "Who currently has permission to view history before the transfer?" needs an explicit policy; do not infer current permissions automatically cover all historical states.

### 32.3. Do Not Log Entire Audit Rows

Old snapshots can hold emails, addresses, monetary amounts, and sensitive statuses. Log only metadata/IDs compliant with privacy policies, never serializing whole historical entities by default.

## 33. Retention and the Right to Be Forgotten

Audit data is retained long-term for compliance, yet also faces minimization requirements.

### 33.1. `@NotAudited` Is Prevention, Not Deletion

Adding `@NotAudited` does not erase existing audit rows or old backups.

### 33.2. Separate Retention Policy Needed

A policy might specify:

- Keep invoice revision history 7 years per applicable regulation.
- Keep operational login timestamps only 90 days in telemetry.
- Never store raw tokens/private keys in Envers.
- Anonymize historical PII upon valid request.
- Enforce history read permissions and audit access to audit logs.

These numbers are illustrative only; retention must follow applicable law and organizational policy.

### 33.3. Deleting Audit Rows Can Affect Envers Queries

If some revision rows are deleted leaving others inconsistent, reconstructing historical state and modified flag semantics may stop behaving as expected.

Design purging/anonymization around entity/revision strategy, backups, FKs, and reporting needs. Never run ad hoc DELETEs based solely on a date column.

## 34. Impact of Renaming Fields or Changing Data Types

Suppose changing:

```java
private String status;
```

to:

```java
private AccountStatus lifecycleState;
```

Changes to consider:

1. Current column mapping.
2. Audit data column mapping.
3. Modified flag column name, if derived from property name.
4. Enum/string converter mapping.
5. `AuditEntity.property("...")` queries.
6. Indexes/SQL reports.
7. Schema migration and backward compatibility.
8. Historical values no longer belonging to the new enum.

### 34.1. Renaming a Field Does Not Auto-Rename Audit Columns

If the audit schema has `status_MOD` while new code expects `lifecycle_state_MOD`, runtime errors can happen without proper migration.

### 34.2. Backward-Compatible Enum Evolution

Renaming or removing enum constants can prevent Envers from reading historical rows containing old values. Consider converters/legacy mappings or maintaining compatibility when changing domain representations.

### 34.3. Changing `@NotAudited` to Audited

If a field previously unaudited becomes audited, the audit table needs a data column for the field. Historical revisions prior to the migration **do not automatically hold past values** for that field.

Do not populate all old rows with the current value and present it as a true historical snapshot.

## 35. Testing `@NotAudited` with a Transaction Modifying Only the Excluded Field

An integration test should:

1. Persist CustomerAccount, commit.
2. Record initial revisions via AuditReader in a fresh context.
3. Execute a transaction modifying only `lastViewedAt`.
4. Commit.
5. Re-read the current row and confirm the new timestamp.
6. Verify Envers history does not store that timestamp value.
7. Verify revision creation semantics on your version.
8. Ensure no accidental audited-field mutation occurred in the same transaction.

Intent example:

```java
@Transactional
public void recordView(Long id, Instant time) {
    CustomerAccount account =
        em.find(CustomerAccount.class, id);

    account.recordView(time);
}
```

**Test goal:** prove the field is excluded from audit history even though the live table updated.

### 35.1. Also Test Modifying Both Fields

```java
account.recordView(time);
account.changeStatus(AccountStatus.ACTIVE);
```

On commit, an audit revision for status is created, while `lastViewedAt` is not part of the historical snapshot.

## 36. Testing Modified Flags on the Exact Field

Create an entity `@Audited(withModifiedFlag = true)`, then run separate transactions:

```text
T1: Persist entity NEW
T2: Change status NEW -> ACTIVE
T3: Change displayName "An" -> "An Nguyen"
T4: Change creditLimit 5000 -> 7000
```

After commits, verify the audit table/revision queries:

| Revision | STATUS_MOD | DISPLAY_NAME_MOD | CREDIT_LIMIT_MOD |
|---|---|---|---|
| T2 | true | false | false |
| T3 | false | true | false |
| T4 | false | false | true |

Rows illustrate **MOD revisions**; do not apply identical expectations to ADD/DEL without verifying provider behavior.

### 36.1. Testing `hasChanged` Queries

- `status.hasChanged()` returns revision T2.
- `displayName.hasChanged()` returns T3.
- `creditLimit.hasChanged()` returns T4.
- Combining `status.hasNotChanged()` with `creditLimit.hasChanged()` returns T4.
- If flags are enabled only on status, do not assume `hasChanged` on displayName works.

### 36.2. Testing Nulls and Same Values

- null → 1000.
- 1000 → null (if schema allows).
- 1000 → 1000.
- Change status then revert it before flush.
- Change an unaudited field in the same transaction.
- Test proper field/property access annotations.

The goal is verifying changed flags reflect persistent state Envers considers changed, not counting setter calls.

## 37. Testing Migrations and Legacy History

In an environment with existing audit data:

1. Create audit rows under a schema **without flags**.
2. Apply migration adding flag columns.
3. Deploy new mapping.
4. Create new revisions.
5. Verify new rows record flags accurately.
6. Verify old rows display with "unknown" semantics if unbackfilled.
7. If backfilled, cross-check against snapshots/expected changes.
8. Confirm reports do not treat null as false.
9. Test deployment rollback under an appropriate compatibility plan.

### 37.1. Do Not Test Only Against Empty New Schemas

A fresh database generated from mappings may work while existing production lacks columns or contains null historical flags. Migration tests need pre-rollout data.

### 37.2. Check Indexes and Query Plans

With large audit tables, adding boolean columns is not the only concern. History queries may JOIN/aggregate on revision metadata, so measure performance with realistic volumes.

## 38. Testing Write Paths Outside the Entity Lifecycle

A test suite should compare:

**Path A — managed update:**

```java
@Transactional
public void changeStatusManaged(Long id) {
    CustomerAccount c = em.find(
        CustomerAccount.class,
        id
    );
    c.changeStatus(AccountStatus.ACTIVE);
}
```

**Path B — bulk HQL:**

```java
@Transactional
public void changeStatusBulk(Long id) {
    em.createQuery("""
        update CustomerAccount c
        set c.status = :status
        where c.id = :id
        """)
        .setParameter("status", AccountStatus.ACTIVE)
        .setParameter("id", id)
        .executeUpdate();
}
```

Verify:

- The database live row changed in both paths.
- Envers audit/modified flags appear on the entity lifecycle path.
- The bulk path does not by default create a per-row audit revision.
- Persistence context is stale after bulk if the entity was already loaded.
- Versioning/audit/permission rules are designed separately if bulk is required.

Do not use a successful database UPDATE as proof Envers recorded full history.

## 39. Common Misconceptions

| Misconception | Consequence | Correct Understanding |
|---|---|---|
| `@NotAudited` stops saving the field in the live table | Lost/misunderstood live data | Only excludes the field from Envers audit mapping |
| `@Transient` and `@NotAudited` are identical | Broken mapping | Transient is non-persistent; NotAudited stays persistent |
| `@Audited` automatically adds flags | `hasChanged()` fails | Enable modified flags explicitly |
| `status_MOD=true` holds old status | Wrong reports | Flag only marks field changed; old value comes from prior snapshot |
| One revision corresponds to one setter | Misread history | Revisions track audited entity changes in transactions |
| Every MOD revision means every field changed | Wrong filtering | Possibly only certain flags are true |
| `hasNotChanged` returns every system revision | Wrong results | Only evaluates audited rows of the entity/query |
| `@NotAudited` deletes saved history | Legacy privacy leak | Annotation does not purge old data |
| Adding flag annotation without schema migration | SQL error | Update `_AUD` columns properly |
| Old NULL flag equals false | Wrong history | NULL can mean unknown/pre-migration |
| Global flags have zero cost | Schema bloat | Enable selectively or measure storage |
| Child relationship edit flips parent collection flag | Wrong semantics | Check ownership/mapping/association changes |
| `targetAuditMode=NOT_AUDITED` equals `@NotAudited` | Wrong history reads | Audits association, yet target lacks history |
| Bulk HQL UPDATE still creates Envers revisions | Missing audit | Bulk bypasses per-entity listeners |
| Field version increment proves changed fields | Wrong | `@Version` differs from modified flags |
| Envers is an event bus | Missed events/side effects | Use outbox/saga when delivery is needed |
| Audit query auto-enforces tenant permissions | History leak | Scope resources + authorize explicitly |
| Soft delete removes all audit data | Wrong retention | Separate audit persistence/retention |
| `hasChanged` queries need no flag indexes | Slow at scale | Measure query plans and design indexes |
| Hardcode audit column names | Mapping/dialect mismatch | Verify DDL/version/naming strategy |
| Renaming enum has no impact on history | Old entity hydration error | Protect backward compatibility |

## 40. Exercise 1 — Excluding a Field from Auditing

An entity records login information:

```java
@Entity
@Audited
public class UserLogin {

    @Id
    private Long id;

    private String displayName;

    private Instant lastLoginAt;
}
```

Requirement: keep persisting `lastLoginAt` in the live table without recording Envers history.

**Hint:**

```java
@NotAudited
private Instant lastLoginAt;
```

Do not change it to `@Transient` if the column still needs to be stored.

**Question:** Are audit rows that saved `lastLoginAt` before adding the annotation automatically deleted?

**Answer:** No. Separate migration/retention/remediation is needed if old historical data must be erased.

## 41. Exercise 2 — Tracking Only Status

Requirement: audit all important fields of Invoice, yet reports only filter revisions where `status` changed.

**Hint:**

```java
@Entity
@Audited
public class Invoice {

    @Id
    private Long id;

    private BigDecimal amount;

    @Audited(withModifiedFlag = true)
    private String status;
}
```

Then:

```java
.add(AuditEntity.property("status").hasChanged())
```

**Question:** Can `amount.hasChanged()` be queried right away?

**Answer:** Not by default; only when mapping has a corresponding modified flag. Enable the flag for amount or compare historical snapshots differently.

## 42. Exercise 3 — Enabling Globally

A system has 300 audited entities, 40 properties each. The team wants to enable:

```properties
org.hibernate.envers.global_with_modified_flag=true
```

**Question:** What needs checking first?

**Hint:** Number of new audit columns, migrations for existing databases, storage/write amplification, queries needing flags, naming collisions, retention, and pre-migration data.

Do not conclude "because booleans are tiny, enabling globally is always good".

## 43. Exercise 4 — Distinguishing Snapshot vs. Changed

Audit rows:

```text
REV 101: status=ACTIVE, STATUS_MOD=true
REV 102: status=ACTIVE, STATUS_MOD=false, CREDIT_LIMIT_MOD=true
REV 103: status=SUSPENDED, STATUS_MOD=true
```

**Question 1:** Query `status = ACTIVE` retrieves which revisions?

**Answer:** 101 and 102 based on snapshot value.

**Question 2:** Query `status.hasChanged()` retrieves which revisions?

**Answer:** 101 and 103 based on the illustrated flags. If only MOD is needed, add a revision-type filter.

## 44. Exercise 5 — Flag Does Not Give Old Value

`STATUS_MOD=true` at revision 50, current status at that revision is `CLOSED`.

**Question:** Can you immediately know the previous value was `ACTIVE`?

**Answer:** No. You need historical state at the entity's previous audited revision, not inferring from a boolean flag.

## 45. Exercise 6 — Bulk Update

A background job runs:

```java
em.createQuery("""
    update Invoice i
    set i.status = 'OVERDUE'
    where i.dueDate < :cutoff
    """)
    .setParameter("cutoff", cutoff)
    .executeUpdate();
```

**Question:** Will all Invoices have `status_MOD=true` in Envers?

**Answer:** Not by default. Bulk HQL DML skips per-entity lifecycle auditing; another audit workflow or chunked managed updates are required.

## 46. Exercise 7 — Audit Relation or Target?

Invoice references Currency; Currency has no history because it is reference data.

**Question:** Should `@NotAudited` or `@Audited(targetAuditMode = NOT_AUDITED)` be used?

**Hint:** If you do not need to know which currency Invoice used at an old revision, exclude the association from auditing. If you want to record the association ID without historical Currency data, consider the appropriate target audit mode, understanding the target object may resolve to current state.

## 47. Checklist for Designing Property History and Modified Flags

1. **Audit purpose:** need to reconstruct past entities, query field changes, or both?
2. **Field classification:** business-critical, operational, sensitive, derived, temporary?
3. **Data minimization:** which fields should never enter audit tables?
4. **Retention:** which values must be kept/erased after specific periods?
5. **`@Audited` scope:** are entity and inherited/embedded properties properly audited?
6. **`@NotAudited`:** which fields excluded, and what reports are affected?
7. **`@Transient`:** does the field need persistence in the live table?
8. **Modified flags:** enabled entity-wide, per property, or globally?
9. **Column naming:** do suffixes/custom names avoid schema and naming strategy conflicts?
10. **Schema migration:** do `_AUD` columns exist before code deployment?
11. **Historical backfill:** are old flags treated as unknown or backfilled accurately?
12. **Revision type:** do reports distinguish ADD/MOD/DEL?
13. **Query semantics:** are `hasChanged` and `hasNotChanged` used accurately?
14. **History values:** need old/new values, not just changed booleans?
15. **Access strategy:** are field/property annotations placed consistently with mapping?
16. **Inheritance:** is `@AuditOverride` needed for mapped superclasses?
17. **Embeddables:** do nested fields and names match Envers metadata?
18. **Relations:** do association auditing and target audit mode match the domain?
19. **Collections:** do membership changes match reporting semantics?
20. **Dirty checking:** do mutable/custom converted types detect changes accurately?
21. **`@Version`:** avoid treating optimistic version as field-change history?
22. **Bulk DML:** are there writers bypassing entity lifecycle?
23. **Security:** does the actor have permission to view current and historical data?
24. **Tenant:** do audit queries scope organization properly?
25. **Performance:** have queries, indexes, audit table growth, and retention been measured?
26. **Migration backward compatibility:** might enum/field renames break old history?
27. **Testing:** cover null, same value, rollback, concurrent changes, ADD/MOD/DEL?
28. **Event delivery:** abusing Envers as outbox/CDC instead of audit?
29. **Privacy:** is there a remediation policy for old sensitive data in backups/logs?
30. **Monitoring:** monitor schema errors, audit inserts, history queries, purge jobs?

## 48. Key Takeaways

- **`@Audited`** enables audit history for supported entities/properties; enabling `@Audited` alone **does not provide modified flags**.
- **`@NotAudited`** excludes a persistent attribute from Envers history without **removing it from the live table** like `@Transient`.
- **Modified flags** tell which properties Envers recorded as changed at an audited revision; columns usually carry suffix `_MOD`.
- Enable flags via **`@Audited(withModifiedFlag = true)`** at entity/property level or **`org.hibernate.envers.global_with_modified_flag`** when appropriate.
- Names can be configured via `modifiedColumnName` and suffix via `org.hibernate.envers.modified_flag_suffix` per Envers version/mapping.
- **`AuditEntity.property("status").hasChanged()`** filters revisions where status was marked changed; **`hasNotChanged()`** filters audit rows where status was not marked changed.
- **Comparing snapshot values differs from querying changed flags:** `status = ACTIVE` can appear on many revisions that did not modify status.
- Modified flags do not store **old values**, do not count setter calls, and do not guarantee a revision equals a single field/SQL UPDATE.
- **ADD/MOD/DEL revisions** have different semantics; when reporting "field changes on existing entities", decide whether to filter MOD.
- **Migrations are mandatory** when enabling flags on systems with existing audit tables; adding an annotation does not backfill history.
- **Pre-migration NULL flags do not automatically mean false**; if unbackfilled, treat them as missing metadata.
- Switching a field from audited to `@NotAudited` **does not automatically erase old historical data**.
- **`@AuditOverride`** helps alter audit policies for inherited/embedded properties in supported mappings.
- **`@NotAudited` on an association differs from `targetAuditMode = NOT_AUDITED`**: one stops auditing the association, the other audits the link to a target without history.
- Collection/embedded modified flags require understanding **mapping and dirty-checking semantics**; do not assume every child edit sets a parent flag.
- **Bulk HQL/Criteria DML, native SQL, and non-lifecycle JDBC** do not automatically generate Envers per-entity audit rows/modified flags.
- Envers is state/revision history, **not a substitute for domain audits, outbox, authorization, or change delivery**.
- Audit history can contain sensitive data; **verify tenant isolation, history read permissions, retention, and redaction**.
- Tests must cover real transactions, pre-/post-migration audit data, nulls/same values, relation changes, versions/conflicts, and rollbacks.

**Conclusion:** Using Envers effectively requires explicitly deciding **which properties need stored history** and **which properties need queries for when they changed**. `@NotAudited` reduces unnecessary or inappropriate audit data, while `withModifiedFlag` locates revisions tied to the exact field without comparing every snapshot manually. Both features are trustworthy only when configured according to actual mappings, backed by audit column migrations, tested for revision and dirty-checking semantics, and paired with awareness that bulk DML or external writers bypass Envers. Combining these boundaries with security, authorization, and retention policies makes data history valuable for investigation and business needs without becoming a storage burden or source of inaccuracies.
