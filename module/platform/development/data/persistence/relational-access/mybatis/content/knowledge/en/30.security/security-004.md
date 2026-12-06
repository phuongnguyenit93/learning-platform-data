# Preventing Dynamic SQL from Updating or Deleting Outside the Permitted Scope

An `UPDATE` or `DELETE` statement can use `#{...}` everywhere and still be dangerous if its scoping conditions are lost. In MyBatis, `<where>`, `<set>`, and `<if>` help produce syntactically valid SQL; they do not understand whether an operation is allowed to affect a single record, a tenant, or a specific set of IDs.

This article focuses on keeping mandatory conditions fixed, handling empty inputs in ways that never widen scope, and verifying affected rows before a transaction commits. The goal is to ensure missing or invalid data leads to rejection or zero affected rows rather than becoming a broader command.

## 1. Define the scope first

"Having a `WHERE` clause" is not enough to call a statement safe. You must know the operation contract:

| Command type | Typical scope |
|---|---|
| Edit profile | One ID belonging to the caller's tenant and permissions |
| Versioned state change | One ID, tenant, and current version |
| Delete selected set | Non-empty ID set, within tenant, with size limit |
| Purge old data | Defined tenant or admin scope, mandatory time threshold, processed in batches |
| Special bulk deletion | Dedicated command, dedicated permissions, and intentional workflow |

An operation to "edit one user" must not silently turn into "edit every user in the tenant" when the ID is missing. Likewise, an optional filter must not implicitly mean "process everything when no filter is supplied".

## 2. The `<where>` trap with optional conditions

Unsafe example:

```xml
<delete id="deleteByFilter">
    DELETE FROM app_user
    <where>
        <if test="tenantId != null">
            tenant_id = #{tenantId}
        </if>
        <if test="id != null">
            AND id = #{id}
        </if>
    </where>
</delete>
```

If both `tenantId` and `id` are missing, `<where>` may emit no condition at all. The remaining SQL is:

```sql
DELETE FROM app_user
```

If only `tenantId` is present, the operation could delete every record in that tenant even when the user intended to delete a single record.

`<where>` only inserts the `WHERE` keyword when content is non-empty and trims leading conjunctions. It does not require an ID, tenant, or any business condition to be present.

Similarly, writing:

```sql
WHERE 1 = 1
```

and appending optional conditions does not make the scope any safer. When no extra condition applies, the expression remains true for every record.

## 3. Keep mandatory conditions in fixed SQL

For deleting exactly one user within a tenant:

```java
public interface UserMapper {
    int deleteById(
        @Param("tenantId") long tenantId,
        @Param("id") long id
    );
}
```

```xml
<delete id="deleteById">
    DELETE FROM app_user
    WHERE tenant_id = #{tenantId}
      AND id = #{id}
</delete>
```

`@Param` here belongs to `org.apache.ibatis.annotations.Param`. Neither condition is inside `<if>`, so neither can be dropped due to a missing value.

The service must still validate that the ID fits the data domain and that the caller has permission to act. A `long` type alone does not prove authorization or validity. The key point is that the mapper design never treats a missing ID as a signal to broaden the SQL.

If user ownership, state, or mandatory version applies, add those conditions per contract. Do not make them optional just to reuse a single statement across disparate flows.

## 4. Tenant scope must come from a verified context

A request might send:

```json
{
  "tenantId": 999,
  "ids": [10, 11]
}
```

Nothing in `#{tenantId}` verifies the caller belongs to tenant 999. Placeholders only keep values separate from SQL syntax.

A proper flow typically looks like:

```text
Authenticated identity
        |
        v
Determine tenant and action permissions
        |
        v
Combine with request-selected target
        |
        v
Mapper receives verified tenant
```

For administrative operations that can choose a tenant, matching permission checks must exist. Never share a single service method for regular operations and system-wide operations simply by allowing `tenantId = null`.

## 5. Deleting by list: empty lists must never widen scope

Interface:

```java
int deleteByIds(
    @Param("tenantId") long tenantId,
    @Param("ids") List<Long> ids
);
```

SQL with a no-op branch when the list is unusable:

```xml
<delete id="deleteByIds">
    DELETE FROM app_user
    WHERE tenant_id = #{tenantId}
      AND
      <choose>
          <when test="ids != null and !ids.isEmpty()">
              id IN
              <foreach collection="ids"
                       item="id"
                       open="("
                       separator=","
                       close=")">
                  #{id}
              </foreach>
          </when>
          <otherwise>
              1 = 0
          </otherwise>
      </choose>
</delete>
```

If `ids` is empty or `null`, the SQL still contains an unsatisfiable predicate. There is no scenario where `IN` is dropped leaving only the tenant or the whole table.

This is a defensive layer at the mapper. The service should reject empty lists before querying so it returns a clear input error and avoids unnecessary work.

Do not write the following pattern:

```xml
<if test="ids != null and !ids.isEmpty()">
    AND id IN (...)
</if>
```

if dropping that condition alters the command's scope. An optional SQL branch is only valid when that condition itself is genuinely optional in the business logic.

## 6. Validate lists in the service

Example enforcing a max of 100 IDs, rejecting nulls, invalid values, or duplicates:

```java
static List<Long> validateIds(List<Long> requestedIds) {
    if (requestedIds == null || requestedIds.isEmpty()) {
        throw new IllegalArgumentException("ids must not be empty");
    }
    if (requestedIds.size() > 100) {
        throw new IllegalArgumentException("too many ids");
    }

    Set<Long> uniqueIds = new LinkedHashSet<>();

    for (Long id : requestedIds) {
        if (id == null || id <= 0) {
            throw new IllegalArgumentException("invalid id");
        }
        if (!uniqueIds.add(id)) {
            throw new IllegalArgumentException("duplicate id");
        }
    }

    return new ArrayList<>(uniqueIds);
}
```

The collections in this example belong to `java.util`. The `id > 0` check is an illustrative domain convention and should be adjusted if the system uses a different ID domain.

You may choose to deduplicate rather than reject duplicates, but then you must check the affected row count against the number of distinct IDs. Never compare deleted rows against the length of an un-deduplicated list and conclude the scope is wrong.

Capping the element count also helps control query cost, placeholder counts, and database or driver limits.

## 7. `<set>` does not protect update scope

Example:

```xml
<update id="updateByFilter">
    UPDATE app_user
    <set>
        <if test="displayName != null">
            display_name = #{displayName},
        </if>
        <if test="email != null">
            email = #{email},
        </if>
    </set>
    <where>
        <if test="id != null">
            id = #{id}
        </if>
    </where>
</update>
```

If a new name is provided without an ID, valid SQL could update the entire table. If no column is selected, `<set>` also does not automatically turn the operation into a well-contracted no-op; the SQL may become invalid.

Two separate questions must be answered:

1. **Which columns may be modified?**
2. **Which records may be modified?**

An allowed-column list does not replace target conditions. Correct target conditions also do not permit a client to modify every column of the record.

## 8. Represent patches with explicit intent

Simply checking `value != null` cannot distinguish between:

- No request to change the field.
- A request to set the field to `null`.

An internal input type can track change flags separately:

```java
public final class ProfilePatch {
    private final boolean changeDisplayName;
    private final String displayName;
    private final boolean changeEmail;
    private final String email;

    public ProfilePatch(
            boolean changeDisplayName,
            String displayName,
            boolean changeEmail,
            String email) {
        this.changeDisplayName = changeDisplayName;
        this.displayName = displayName;
        this.changeEmail = changeEmail;
        this.email = email;
    }

    public boolean isChangeDisplayName() {
        return changeDisplayName;
    }

    public String getDisplayName() {
        return displayName;
    }

    public boolean isChangeEmail() {
        return changeEmail;
    }

    public String getEmail() {
        return email;
    }
}
```

The service decides which columns are allowed to be cleared, checks constraints, and rejects no-op patches. Clients must never send column names or a free-form `SET` string.

This object illustrates how to represent intent internally. How JSON endpoints represent omitted fields must be designed accordingly; a boolean flag does not magically populate accurately merely because a binder populates a DTO.

## 9. Dynamic update with fixed target conditions

Interface:

```java
int updateProfile(
    @Param("tenantId") long tenantId,
    @Param("id") long id,
    @Param("expectedVersion") int expectedVersion,
    @Param("patch") ProfilePatch patch
);
```

XML:

```xml
<update id="updateProfile">
    UPDATE app_user
    <set>
        <if test="patch != null and patch.changeDisplayName">
            display_name = #{patch.displayName},
        </if>
        <if test="patch != null and patch.changeEmail">
            email = #{patch.email},
        </if>
        version = version + 1
    </set>
    WHERE tenant_id = #{tenantId}
      AND id = #{id}
      AND version = #{expectedVersion}
      AND
      <choose>
          <when test="patch != null and
                      (patch.changeDisplayName or patch.changeEmail)">
              1 = 1
          </when>
          <otherwise>
              1 = 0
          </otherwise>
      </choose>
</update>
```

Safeguards here:

- Tenant, ID, and version are always present in `WHERE`.
- Only display name and email can be updated; there is no `${setClause}`.
- Version is incremented by SQL, never taken as an arbitrary new version from the client.
- An empty or `null` patch modifies nothing, not even the version.
- The `SET` clause remains syntactically valid thanks to the version increment, yet only executes when the patch condition permits.

The service should still reject empty patches before calling the mapper. The `1 = 0` branch is a safeguard for other call paths or integration mistakes, not a replacement for input error reporting.

## 10. Check row counts before the transaction ends

When deleting a set of IDs, two common contracts exist:

- Delete all valid IDs within scope; missing IDs are ignored.
- Require every selected ID to be in scope and deleted; if even one is missing, roll back everything.

Choose explicitly. The example below implements the second contract:

```java
@Transactional
public int deleteUsers(List<Long> requestedIds) {
    long tenantId = tenantContext.requireTenantId();
    accessPolicy.requireCanDeleteUsers(tenantId);

    List<Long> ids = validateIds(requestedIds);
    int affected = userMapper.deleteByIds(tenantId, ids);

    if (affected != ids.size()) {
        throw new IllegalStateException("Delete scope mismatch");
    }

    return affected;
}
```

`tenantContext` and `accessPolicy` are application-provided components. `@Transactional` in the example is Spring's transaction mechanism; the method must be invoked through the proper transaction proxy, the mapper must participate in the same transaction, and the exception must trigger rollback under the actual configuration.

The row count condition must be checked **before commit**. If the command ran in auto-commit or a separate transaction, throwing an exception afterward cannot undo already committed data.

Do not treat row count as the sole protection layer. An overly broad command can still incur lock contention and processing cost before being rolled back; SQL scoping conditions must be right from the start.

## 11. Understand the limits of affected row counts

How row counts are interpreted depends on command type, database, driver, and configuration. For an update that does not alter column values, some configurations may report matched rows versus actually changed rows differently.

Verify the contract in the target environment. Specifically:

- Do not assume `0` always means non-existent if an update can leave data unchanged.
- With optimistic locking, incrementing the version ensures a successful update produces a visible change, though actual row counts still need testing.
- Triggers or cascades may affect related data that the mapper's returned row count does not fully capture.
- With batching, the return value from a mapper call is not necessarily the final row count of each command.

When using `ExecutorType.BATCH`, consider flush timing, `BatchResult`, and JDBC outcomes. Special values like `Statement.SUCCESS_NO_INFO` do not provide an exact row count to compare against the ID set size. If the contract strictly requires exact scope verification, choose an execution mode and verify that it meets that requirement.

Do not copy an `affected`-checking example meant for standard execution straight into batch execution and assume identical semantics.

## 12. Be careful with `OR` and parentheses

The following SQL can escape tenant scope:

```sql
WHERE tenant_id = ?
  AND status_code = ?
   OR email_verified = FALSE
```

Due to operator precedence, `email_verified = FALSE` can select records outside the intended tenant.

If the intent is to restrict by tenant first and then match either condition:

```sql
WHERE tenant_id = ?
  AND (
      status_code = ?
      OR email_verified = FALSE
  )
```

In dynamic SQL, toggled branches can make condition grouping hard to read. Keep parentheses explicit and test meaningful combinations, especially for write commands.

Having `tenant` in the SQL text is not enough; `tenant` must constrain the entire record-selection expression.

## 13. Soft deletes are still writes requiring scope

Soft deletes typically look like:

```sql
UPDATE app_user
SET deleted_at = ?, version = version + 1
WHERE tenant_id = ?
  AND id = ?
  AND deleted_at IS NULL
  AND version = ?
```

If the ID or tenant condition is omitted, the entire table can be marked deleted. Avoiding the `DELETE` keyword does not reduce the need for protection.

`deleted_at IS NULL` expresses valid state transitions, but does not replace tenant and ID. You also need rules on whether repeated calls return idempotent success or report a conflict; do not rely on a single row count to infer every situation.

## 14. Broad cleanup flows should be separate use cases

An intentional job to purge old data must never be triggered by passing `id = null` to a single-record delete mapper.

A dedicated design may require:

- Defined permissions and invocation source.
- A mandatory timestamp cutoff bounded by policy.
- Eligible record states.
- Per-batch row limits or explicit key-set selection.
- Clear transaction boundaries and re-runnability.
- Recording result metadata without exposing sensitive data.

Counting beforehand is useful information, yet does not guarantee the subsequent delete affects the exact same set of rows if data changes between the two statements. When precision is required, select and process targets under appropriate transaction isolation or concurrency control.

Names like `deleteExpiredSessionsBefore` or `purgeArchivedOrders` are clearer than a `deleteByFilter` whose conditions are all optional.

## 15. Role of interceptors and broad-SQL blockers

A plugin can detect statements missing `WHERE` or inspect sensitive statements. This is a supporting layer, not complete proof of scope.

The following clauses all contain `WHERE` yet remain overly broad:

```sql
WHERE 1 = 1
```

```sql
WHERE tenant_id = ?
```

```sql
WHERE tenant_id = ? AND id = ? OR 1 = 1
```

A plugin does not inherently know whether a request intended to edit one row or an entire tenant. Regex scanning for `WHERE` also does not fully understand grammar, comments, CTEs, or dialects.

If using a SQL parser tool, define the scope of inspected statements, supported dialects, and behavior when parsing fails. Never silently let sensitive commands pass merely because the parser cannot understand the syntax. Continue keeping mandatory conditions in mappers and testing the use cases.

## 16. Defensive testing matrix

Use dummy data with at least two tenants and easily distinguishable IDs. Check database state after operations, not just return values.

| Scenario | Expected confirmation |
|---|---|
| Missing ID on single-record command | Rejected or zero rows affected |
| `null` or empty list | Service rejects; calling mapper directly deletes nothing |
| Duplicate IDs | Matches rejection or normalization policy |
| List exceeding limit | Write command never executes |
| ID belonging to another tenant | Does not update or delete out-of-tenant records |
| Mixed in-scope and out-of-scope IDs | Matches defined rollback or skip contract |
| Empty patch | Modifies neither data nor version |
| Updating one field only | Other fields remain unchanged |
| Intentional null-setting request | Matches validation and presence contract |
| Version mismatch | Does not overwrite newer data |
| Branch with `OR` | Tenant still bounds the entire target set |
| Exception after write command | Rollback actually occurs when contract requires |
| Batch if applicable | Flushes and per-command results handled properly |

Rollback tests must observe state from an appropriate boundary after the transaction finishes. Do not rely solely on in-memory objects or a cached session.

## 17. Inspecting generated SQL for risky branches

Besides database tests, generate `BoundSql` from mapped statements across parameter combinations:

```text
valid tenant + non-empty ids
 valid tenant + empty ids
 valid tenant + null ids
 patch with one field
 patch with two fields
 empty patch
 null patch
```

The goal is to confirm:

- Mandatory tenant and ID conditions do not vanish.
- Empty branches emit a no-op predicate or are rejected by design.
- No unintended `IN ()` appears.
- Parameter mappings still align with the SQL.
- No request data enters column names, `SET`, or `WHERE` via `${...}`.

Inspecting SQL strings is a supporting layer. It does not prove permission logic is right or that the database behaves identically to the reader's mental model; integration tests remain essential evidence.

## 18. Fixes to avoid

| Fix | Why it is insufficient |
|---|---|
| Adding `WHERE 1 = 1` | Expression remains true for the entire table |
| Putting all conditions inside `<where>` | Mandatory conditions can all vanish together |
| Only converting `${...}` to `#{...}` | Prevents syntax injection but creates no scoping conditions |
| Only checking caller is logged in | Does not verify permission for tenant and target object |
| Counting first, then deleting unconstrained | Data can change between the two statements |
| Detecting too many rows after auto-commit | No transaction remains to roll back committed changes |
| Blocking SQL lacking `WHERE` via regex | Does not understand condition semantics or all dialects |
| Using one mapper for single-row and system-wide ops | Missing values can be misinterpreted as broadened scope |

## 19. A set of practical rules

- Every write command has a concrete scope contract.
- Mandatory tenant, ID, ownership, or version conditions stay fixed in SQL per use case.
- Missing or empty inputs must never widen the target set.
- Updated column lists are application-controlled, never taking SQL fragments from requests.
- Services validate permissions, value domains, and operation sizes before the mapper.
- Check row counts inside the transaction when the contract requires, accounting for driver and execution mode semantics.
- Broad operations are designed separately and scoped intentionally.
- Out-of-scope data tests must prove those records remain untouched.

Dynamic SQL is helpful when options are genuinely optional. For conditions determining which data a command may touch, make them explicit, mandatory, and proven by tests along both normal and missing-input paths.