# Updating Partial or All Allowed Fields

## 1. Objectives and Scope

In the **CRUD Statements** chapter of the **MYBATIS** module, an `UPDATE` must clearly express which columns are allowed to change and what each input value means. "Full update" does not necessarily mean rewriting every column in the table, and "partial update" is not simply skipping every null value.

MyBatis allows you to explicitly write SQL, bind Java parameters, and use dynamic SQL to build the appropriate `SET` column list. Developers still must define the data contract, `WHERE` condition, field-edit permissions, and transaction boundaries.

After this lesson, you can:

- Distinguish replacing the entire set of allowed fields from updating a subset.
- Design inputs that can express "not sent," "value sent," and "request to clear value."
- Use the `set` element for dynamic `UPDATE`s without producing trailing commas.
- Reject empty requests and avoid updating fields outside edit permissions.
- Check affected row counts and use a version column to detect concurrent updates.

The examples use MyBatis 3 with standalone `SqlSession` and standard JDBC transactions. When integrating Spring Boot/MyBatis-Spring, transaction boundaries must be coordinated through the corresponding Spring mechanism.

## 2. "All" Must Have a Defined Scope

Suppose the `app_user` table has:

| Column | Role | Who Decides Changes in the Example? |
| --- | --- | --- |
| `id` | User identifier | Used as condition, not editable content |
| `tenant_id` | Data scope | Context source authenticated by the application |
| `display_name` | Display name | Allowed to edit |
| `email` | Contact email, nullable | Allowed to edit |
| `role_code` | User role | Not part of this profile-editing API |
| `created_at` | Creation timestamp | Not editable content |
| `updated_at` | Update timestamp | Managed by SQL/application |
| `version` | Concurrency control | Managed by SQL and transaction rules |

In this lesson, "all allowed fields" means **display_name and email**. It does not include `role_code`, `tenant_id`, or `created_at`.

Do not accept an arbitrary `Map` from a request and use its keys as `SET` column names. Hardcoded column names in Mapper XML serve as an easy-to-inspect and reviewable allowlist.

Tenant and access-control conditions must also come from trusted sources. Adding `tenant_id = #{tenantId}` does not authenticate whether the caller is permitted to pick any `tenantId`.

## 3. Two Update Contracts

### 3.1. Replacing All Allowed Fields

Requires supplying the target state of both fields:

```text
New name: required and non-empty
New email: may be a string or NULL per contract
```

SQL always sets both `display_name` and `email`. If `email` is null, the `email` column is set to SQL `NULL`; it does not preserve the old email.

This option fits when a form or API genuinely owns the entire field group and can send the complete target state.

### 3.2. Partial Update

Requires changing only the specified fields. For each field, distinguish:

| Request State | Meaning |
| --- | --- |
| Field omitted | Keep current value |
| Non-NULL value sent | Write new value |
| NULL sent | Clear value if the field allows NULL; otherwise reject |

Examples:

```json
{"displayName": "An Nguyễn"}
```

updates only the name and preserves the email.

```json
{"email": null}
```

requests clearing the email under the lesson's contract.

```json
{}
```

is an empty request and is rejected in this example.

Do not rely solely on a nullable `String` field expecting it to distinguish an omitted field from a present field holding null. Converting the request into an update object must preserve field-presence information.

## 4. Why `if field != null` Is Not Enough

A common dynamic `UPDATE` pattern:

```xml
<set>
    <if test="displayName != null">
        display_name = #{displayName},
    </if>
    <if test="email != null">
        email = #{email},
    </if>
</set>
```

This only works if the contract explicitly decides that null always means "do not update." It cannot express a request to "set email to NULL."

Other empty values also need explicit policies:

- `""` is an empty string, not automatically "not sent."
- `0` is a valid number, not automatically "not sent."
- `false` is a boolean choice, not automatically "not sent."

Therefore, the update contract must be designed before writing `<if>` expressions. Do not choose a condition simply because it makes the SQL shorter.

## 5. Input Objects for Both Update Approaches

### 5.1. Replacement Object

```java
package example.persistence;

public class ProfileReplacement {
    private String displayName;
    private String email;

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }
}
```

This object holds only the two editable fields. `ID`, `tenantId`, and `expectedVersion` are passed as separate parameters instead of turning the entire database entity into editable content.

If an API accepts JSON, the request-ingestion step must ensure the target state satisfies the contract. Do not assume a simple Java structure automatically proves all required JSON fields were present.

### 5.2. Partial Update Object

```java
package example.persistence;

public class ProfilePatch {
    private boolean displayNameSpecified;
    private String displayName;
    private boolean emailSpecified;
    private String email;

    public boolean isDisplayNameSpecified() {
        return displayNameSpecified;
    }

    public void setDisplayNameSpecified(boolean displayNameSpecified) {
        this.displayNameSpecified = displayNameSpecified;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public boolean isEmailSpecified() {
        return emailSpecified;
    }

    public void setEmailSpecified(boolean emailSpecified) {
        this.emailSpecified = emailSpecified;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }

    public boolean hasChanges() {
        return displayNameSpecified || emailSpecified;
    }
}
```

The `emailSpecified` flag separates whether an edit was requested from the email value:

```java
ProfilePatch clearEmail = new ProfilePatch();
clearEmail.setEmailSpecified(true);
clearEmail.setEmail(null);
```

A request changing only the name:

```java
ProfilePatch rename = new ProfilePatch();
rename.setDisplayNameSpecified(true);
rename.setDisplayName("An Nguyễn");
```

These flags are an illustrative internal model. The public API is not required to force users to send `emailSpecified` fields. The request-conversion layer can set the flags based on the actual presence of JSON fields or the input format used.

Do not set the flag merely because the value is non-null; doing so would lose the ability to represent clearing the email.

## 6. Mapper Interface with Separate Identifiers and Version

```java
package example.persistence;

import org.apache.ibatis.annotations.Param;

public interface ProfileMapper {
    int replaceAllowedFields(
        @Param("tenantId") Long tenantId,
        @Param("id") Long id,
        @Param("expectedVersion") Long expectedVersion,
        @Param("changes") ProfileReplacement changes
    );

    int patchAllowedFields(
        @Param("tenantId") Long tenantId,
        @Param("id") Long id,
        @Param("expectedVersion") Long expectedVersion,
        @Param("changes") ProfilePatch changes
    );
}
```

Method names distinguish the two contracts. `@Param` keeps paths like `changes.email` stable in XML.

The return value is the affected row count in normal write execution mode. The example uses a `SIMPLE` session to preserve that clear meaning; do not interpret immediate return values of `ExecutorType.BATCH` under the same assumption.

## 7. SQL Replacing All Allowed Fields

```xml
<update id="replaceAllowedFields">
    UPDATE app_user
    SET display_name = #{changes.displayName, jdbcType=VARCHAR},
        email = #{changes.email, jdbcType=VARCHAR},
        version = version + 1,
        updated_at = CURRENT_TIMESTAMP
    WHERE id = #{id, jdbcType=BIGINT}
      AND tenant_id = #{tenantId, jdbcType=BIGINT}
      AND version = #{expectedVersion, jdbcType=BIGINT}
</update>
```

Only the two content fields are written. `version` and `updated_at` are metadata managed by the update workflow.

When the new email is null, declaring `jdbcType=VARCHAR` expresses the SQL type for the null bind path. `${...}` is unnecessary, and do not put quotes around placeholders.

SQL does not validate whether `displayName` is business-valid. The service layer must reject null or whitespace-only names; the schema should also have suitable constraints.

Full replacement should not be implemented by fetching a previously read entity and updating all of its fields. That can overwrite values the caller did not intend to change or is not permitted to edit.

## 8. SQL Partially Updating with `set`

```xml
<update id="patchAllowedFields">
    UPDATE app_user
    <set>
        <if test="changes != null and changes.displayNameSpecified">
            display_name = #{changes.displayName, jdbcType=VARCHAR},
        </if>
        <if test="changes != null and changes.emailSpecified">
            email = #{changes.email, jdbcType=VARCHAR},
        </if>
        version = version + 1,
        updated_at = CURRENT_TIMESTAMP
    </set>
    WHERE id = #{id, jdbcType=BIGINT}
      AND tenant_id = #{tenantId, jdbcType=BIGINT}
      AND version = #{expectedVersion, jdbcType=BIGINT}
    <if test="changes == null
              or (!changes.displayNameSpecified and !changes.emailSpecified)">
        AND 1 = 0
    </if>
</update>
```

The `set` tag adds the `SET` keyword and handles trailing commas via the corresponding trim mechanism. It helps dynamic branches produce valid syntax without manually guessing which branch comes last.

Two things must be kept distinct:

1. **Valid SET syntax:** the example always includes `version` and `updated_at`.
2. **Meaningful business request:** at least one editable field must be specified.

If metadata is added to avoid an empty `SET` without checking for empty requests, a request with no content edits could still bump `version` and alter `updated_at`. The example blocks this in the service while also keeping `AND 1 = 0` as a guard in case `changes` is null or specifies no fields.

The guard branch updates zero rows. It does not replace the service's input validation error with a "no-op success" outcome.

### 8.1. SQL When Changing Only the Name

With `displayNameSpecified=true`, `emailSpecified=false`:

```sql
UPDATE app_user
SET display_name = ?,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE id = ?
  AND tenant_id = ?
  AND version = ?
```

The `email` column is omitted from `SET` and remains unchanged.

### 8.2. SQL When Clearing Email

With `emailSpecified=true`, `email` null, and name unspecified:

```sql
UPDATE app_user
SET email = ?,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE id = ?
  AND tenant_id = ?
  AND version = ?
```

The email placeholder binds as SQL `NULL` with the appropriate type. Whether the column allows `NULL` is still governed by the schema and data contract.

## 9. Putting Both Statements into Mapper XML

The two update blocks above live in the same namespace:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.persistence.ProfileMapper">
    <!-- Place replaceAllowedFields update here. -->
    <!-- Place patchAllowedFields update here. -->
</mapper>
```

This is a placeholder skeleton, not runnable XML until the statements shown earlier are inserted. Each ID matches a method in the interface.

The examples also require a table with a non-null `version` column, matching column types, initial data, and Mapper registration. MyBatis does not generate schemas from DTOs.

## 10. Service Validating Inputs and Committing

The following example manages standalone MyBatis. Identifier values must come from a context authorized by the application.

```java
package example.service;

import org.apache.ibatis.session.ExecutorType;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

import example.persistence.ProfileMapper;
import example.persistence.ProfilePatch;
import example.persistence.ProfileReplacement;

public final class ProfileService {
    private final SqlSessionFactory factory;

    public ProfileService(SqlSessionFactory factory) {
        this.factory = factory;
    }

    public void replace(
            Long tenantId,
            Long id,
            Long expectedVersion,
            ProfileReplacement changes) {
        validateTarget(tenantId, id, expectedVersion);
        if (changes == null) {
            throw new IllegalArgumentException("Thiếu nội dung thay thế");
        }
        validateDisplayName(changes.getDisplayName());

        try (SqlSession session = factory.openSession(ExecutorType.SIMPLE)) {
            ProfileMapper mapper = session.getMapper(ProfileMapper.class);
            int rows = mapper.replaceAllowedFields(
                tenantId, id, expectedVersion, changes
            );
            requireOneRow(rows);
            session.commit();
        }
    }

    public void patch(
            Long tenantId,
            Long id,
            Long expectedVersion,
            ProfilePatch changes) {
        validateTarget(tenantId, id, expectedVersion);
        if (changes == null || !changes.hasChanges()) {
            throw new IllegalArgumentException("Không có trường cần cập nhật");
        }
        if (changes.isDisplayNameSpecified()) {
            validateDisplayName(changes.getDisplayName());
        }

        try (SqlSession session = factory.openSession(ExecutorType.SIMPLE)) {
            ProfileMapper mapper = session.getMapper(ProfileMapper.class);
            int rows = mapper.patchAllowedFields(
                tenantId, id, expectedVersion, changes
            );
            requireOneRow(rows);
            session.commit();
        }
    }

    private static void validateTarget(
            Long tenantId, Long id, Long expectedVersion) {
        if (tenantId == null || tenantId <= 0L
                || id == null || id <= 0L
                || expectedVersion == null || expectedVersion < 0L) {
            throw new IllegalArgumentException("Định danh hoặc version không hợp lệ");
        }
    }

    private static void validateDisplayName(String displayName) {
        if (displayName == null || displayName.trim().isEmpty()) {
            throw new IllegalArgumentException("Tên hiển thị không được rỗng");
        }
    }

    private static void requireOneRow(int rows) {
        if (rows != 1) {
            throw new IllegalStateException("Không cập nhật đúng một hồ sơ");
        }
    }
}
```

The example only checks minimal conditions to clarify the flow. Email format, length, data normalization, and other business rules must be added per schema and application requirements.

Checking `trim().isEmpty()` does not automatically persist the trimmed name. If you want to normalize the name before writing, perform that explicitly in the input-processing step.

If an exception occurs before commit, the session is still closed. With standalone sessions, JDBC transactions, and writes tracked by MyBatis as in the example, uncommitted writes are handled by rollback upon closing accordingly. Do not extend this assumption to externally managed transactions or operations outside the session's tracking.

## 11. Version and Concurrent Updates

Suppose a record has version 5. Two users read that state:

```text
User A sends name change, expectedVersion=5.
User B sends email change, expectedVersion=5.
```

Command A updates successfully and increments version to 6. Command B, running later with condition version 5, will no longer match that record.

This detects that B was based on stale state. Do not automatically retry B with the new version without a conflict-resolution policy; doing so can silently overwrite or bypass a change the user needs to review.

Even two patches modifying different columns conflict under the whole-record version model in this lesson. This is a choice to protect profile consistency, not an automatic per-field merge system.

If business rules allow per-field merging, design appropriate concurrency conditions and cross-field invariants. Dynamic `UPDATE` on its own does not solve that problem.

MyBatis core does not automatically increment versions or add optimistic locking conditions just because a DTO has a `version` property. In the example, the SQL explicitly expresses both.

## 12. Interpreting Affected Row Counts

With a unique ID, valid tenant, and matching version, the expectation is one row:

| Result | Interpretation to Consider |
| --- | --- |
| 1 | One row updated per conditions, though commit is still needed to finalize the transaction |
| 0 | No matching row, stale version, wrong scope, or empty-patch guard branch |
| Greater than 1 | Conditions or uniqueness assumptions have an issue |
| Exception | Possible binding, SQL, constraint, or connection error; do not treat as a normal 0 result |

From 0 alone, you cannot always distinguish a non-existent record from one in another tenant or with a changed version. The application must decide how to respond without accidentally leaking out-of-scope data.

Drivers/database engines can differ in reporting matched rows vs. actually changed rows on a no-change `UPDATE`. The example always increments `version` on a valid update, so even sending the same name/email produces an intentional metadata change.

If business logic wants to skip requests that change no content, design an explicit detection and response mechanism. That is a different policy from "a patch with no fields."

## 13. Error-Prone Patterns

### 13.1. Dropping the Identifier Condition When ID Is Null

Do not write a dynamic condition that only adds `WHERE id` when ID is non-null and still allows `UPDATE` to run when ID is missing. For editing a single profile, the identifier is mandatory and `WHERE` must have a fixed structure.

The `set` tag only handles the `SET` clause; it does not ensure the `UPDATE` has a safe or properly scoped `WHERE` clause.

### 13.2. Rewriting All Entity Properties

An entity can contain roles, tenant, administrative status, and metadata. Using it as the payload and updating all properties over-expands edit scope.

DTOs containing only allowed fields and hardcoded `SET` columns keep this under control. Authorization checks and schema enforcement are still needed at appropriate layers.

### 13.3. Using COALESCE to Keep Old Values While Wanting to Allow Clearing

```sql
SET email = COALESCE(?, email)
```

means null preserves the old email. It cannot simultaneously express that null clears the email in the same contract based solely on that value.

If three states are needed, add presence metadata as in the lesson's patch object or an equivalent structure.

### 13.4. Dynamically Interpolating Column Names from Input

Do not replace a two-field DTO with SQL like `${columnName} = #{value}` where `columnName` is supplied arbitrarily by callers. Value binding does not protect directly interpolated structural fragments.

When a generic update API is required, keep a controlled allowlist of fields and types. Do not turn a flexibility requirement into permission to edit arbitrary columns.

### 13.5. Enabling Batch While Keeping Single-Row Count Assumptions

In `ExecutorType.BATCH`, the immediate return value of each `UPDATE` call must not be checked as the final row count as in the `SIMPLE` service pattern. Handle flush and batch results under a dedicated contract.

Dynamic SQL also produces varying `SET` shapes, which can affect statement grouping in batching. Measure with actual data and usage rather than assuming batching always forms a single uniform batch.

## 14. Verifying with Distinguishing Test Values

Assume the initial profile:

```text
id=101, tenant_id=42
 display_name="An cũ"
 email="an.old@example.com"
 role_code="MEMBER"
 version=5
```

Cases to verify in the project:

| Case | What Must Be Confirmed |
| --- | --- |
| Replace name and email | Both fields take target state; `role` and `created_at` remain unchanged |
| Replace with null email | Email becomes SQL `NULL` if schema permits |
| Patch name only | Name changes, email unchanged |
| Patch clearing email only | Email becomes `NULL`, name unchanged |
| Patch both fields | Both change in the same transaction |
| Empty patch | Rejected; `version` and `updated_at` unchanged |
| Name specified as null/empty | Rejected per contract |
| Wrong tenant | Out-of-scope profile is not updated |
| Stale version | Does not overwrite newer state |
| Subsequent related operation fails | Entire unit of work rolls back when business requires atomicity |

Read back in an appropriate context after commit and verify columns that must not change as well. Checking only `rows == 1` can miss an `UPDATE` that accidentally altered `role` or cleared `email`.

If the database engine or driver differs from development, verify null binding, timestamps, affected row counts, and schema constraints on the target system.

These scenarios are implementation guidance, not confirmation that the lesson's examples were executed in the current environment.

## 15. Integrating into Spring Boot

In a MyBatis-Spring application, Mappers are typically injected into services and transaction boundaries are configured using the appropriate Spring mechanism. Do not manually open a standalone session and assume it participates in the existing transaction.

Contract principles remain unchanged:

- Include only allowed columns in `SET`.
- Keep identifiers, data scope, and version in `WHERE` as required.
- Distinguish omitted fields from requests to set null.
- Check row counts according to the execution mode used.
- Verify commit/rollback with real transactions.

Caching does not replace concurrency control. `TypeHandler` does not replace deciding which fields may be edited. `resultMap` maps read results; it does not decide the `UPDATE` column list.

## 16. Self-Check

1. Does "full update" mean you must `SET` every column in the table?
2. Why can checking only `email != null` not express a request to clear the email?
3. Does the `set` tag guarantee an `UPDATE` will not be missing `WHERE`?
4. Why should an empty patch still be blocked if SQL always updates `updated_at`?
5. Does MyBatis automatically increment `version` just because a DTO has a `version` field?
6. Does a row count of 0 always mean the record does not exist?
7. Are two patches modifying two different columns guaranteed not to conflict?

**Answer Hints:**

1. No. You must define the set of editable fields for the specific API or business operation.
2. Null was already used to mean "do not update"; presence metadata is needed to distinguish a clear request.
3. No. `set` primarily handles `SET` syntax and commas; identifier/scope conditions must be designed separately.
4. If not blocked, a request with no content edits can still change metadata or bump `version` unintentionally.
5. No. SQL or a configured additional mechanism must express that rule.
6. No. It could be the wrong tenant, a stale version, or a guard branch blocking the update.
7. Not guaranteed. With a whole-record version as in the example, the second patch based on the stale version is detected as a conflict.

A clear `UPDATE` must answer **which fields are allowed to change, which fields were actually requested to change, what NULL means, and which record is permitted to receive the change**. When that contract is consistently expressed across DTO, service, and SQL, MyBatis can execute flexible updates while keeping scope under control.