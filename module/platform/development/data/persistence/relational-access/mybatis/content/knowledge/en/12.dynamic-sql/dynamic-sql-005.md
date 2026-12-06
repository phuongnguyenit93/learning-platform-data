# Generating Update Field Lists with set

In MYBATIS, the application deliberately writes SQL and declares how parameters and results map to Java. When an operation updates only the supplied fields, the assignment list in the `UPDATE` statement changes according to input. The `<set>` element helps assemble that list, prepend the `SET` keyword, and strip any appropriate trailing comma.

This lesson belongs to the **Dynamic SQL** chapter, focusing on combining `<set>` with `<if>`, handling statements with no updated fields, and distinguishing skipping a field from explicitly writing `NULL`. These principles support Mapper design, transactions, testing, and batching in Java or Spring Boot applications.

## 1. Objectives

After this lesson, you will be able to:

- Use `<set>` to generate an assignment list of varying length.
- Explain the mechanism for adding `SET` and removing a trailing comma.
- Keep mandatory `WHERE` conditions independent of the updated fields.
- Reject inputs with no changes instead of relying on `<set>` to produce valid SQL.
- Handle `false`, `0`, and requests to write SQL `NULL` properly.
- Verify that an operation modifies only fields within its contract.

## 2. The Problem of Dynamic Update Lists

A fixed update statement:

```sql
UPDATE user_account
SET email = ?,
    display_name = ?,
    enabled = ?
WHERE id = ?;
```

When allowing only the name or only the `enabled` flag to change, not every assignment needs to appear.

Assembling with `<if>` elements manually without comma handling easily yields:

```sql
UPDATE user_account
SET display_name = ?,
WHERE id = ?;
```

or drops the comma between two assignments. This often surfaces on certain input combinations while other combinations still run.

`<set>` helps keep the assignment list structure valid:

```xml
<set>
    <if test="email != null">
        email = #{email},
    </if>
    <if test="displayName != null">
        display_name = #{displayName},
    </if>
</set>
```

Each branch can end with a trailing comma. After branches are selected, `<set>` prepends the keyword and strips the trailing comma using its built-in handling.

## 3. set Processes SQL Text, It Does Not Detect Changed Properties Automatically

Overview flow:

```text
Input object
    → if test conditions are evaluated
    → assignments are selected
    → set assembles the SET clause
    → placeholders are bound via JDBC
    → database executes UPDATE
```

`<set>` does not:

- Compare the Java object with existing data to automatically know which fields changed.
- Iterate over every field of a JavaBean to generate column names.
- Add `WHERE` or limit the number of updated rows automatically.
- Validate values against business rules.
- Decide whether `null` means skip or write `NULL`.

The Mapper author still selects each assignment and the condition under which it appears.

## 4. Complete Example: Partial Update of an Account Profile

### 4.1. Schema and Contract

```sql
CREATE TABLE user_account (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    email VARCHAR(255) NOT NULL,
    display_name VARCHAR(120) NOT NULL,
    enabled BOOLEAN NOT NULL,
    biography VARCHAR(1000),
    version INTEGER NOT NULL DEFAULT 0
);
```

Boolean column syntax may need adjustment depending on the database engine. The SQL assembly principles and Java input model do not depend on a specific schema representation of flags.

The main operation in the example has the contract:

```text
Locate the account by mandatory tenantId and accountId.
Only email, displayName, and enabled may be changed.
A null input field means do not update that field.
At least one field must be provided.
When provided, email and displayName must satisfy application rules.
```

`biography` and `version` are in the schema for later extensions. They are not automatically updated by the profile-edit operation simply because the table has those columns.

### 4.2. Input JavaBean

```java
package com.example.account;

public class AccountProfilePatch {
    private String email;
    private String displayName;
    private Boolean enabled;

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public Boolean getEnabled() {
        return enabled;
    }

    public void setEnabled(Boolean enabled) {
        this.enabled = enabled;
    }

    public boolean hasChanges() {
        return email != null
            || displayName != null
            || enabled != null;
    }
}
```

`Boolean` represents three states: not provided, `true`, and `false`. With `boolean`, the default `false` cannot distinguish between "field not sent" and "explicitly disabled".

`hasChanges()` checks whether any field was supplied under this contract. It does not prove that the new value differs from data already in the database.

### 4.3. Mapper Interface

```java
package com.example.account;

import org.apache.ibatis.annotations.Param;

public interface AccountMapper {
    int updateProfile(
        @Param("tenantId") Long tenantId,
        @Param("accountId") Long accountId,
        @Param("patch") AccountProfilePatch patch
    );
}
```

The name `patch` is declared by `@Param`, so XML uses `patch.email`, `patch.displayName`, and `patch.enabled`.

### 4.4. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.account.AccountMapper">

    <update id="updateProfile">
        UPDATE user_account
        <set>
            <if test="patch.email != null">
                email = #{patch.email},
            </if>
            <if test="patch.displayName != null">
                display_name = #{patch.displayName},
            </if>
            <if test="patch.enabled != null">
                enabled = #{patch.enabled},
            </if>
        </set>
        WHERE tenant_id = #{tenantId}
          AND id = #{accountId}
    </update>

</mapper>
```

The `WHERE` conditions are outside `<set>` and are not wrapped in optional branches. The caller must prepare a non-null `patch` before accessing its properties under this Mapper contract.

The list of column names is hardcoded in the XML. Only values are passed via `#{...}`; the user cannot directly dictate an arbitrary SQL column name string.

## 5. Validating Input Before Calling the Mapper

A service layer should enforce the contract that the XML relies on:

```java
package com.example.account;

public class AccountService {
    private final AccountMapper mapper;

    public AccountService(AccountMapper mapper) {
        this.mapper = mapper;
    }

    public int updateProfile(
        Long tenantId,
        Long accountId,
        AccountProfilePatch patch
    ) {
        if (tenantId == null || accountId == null) {
            throw new IllegalArgumentException("Missing account identifier");
        }

        if (patch == null || !patch.hasChanges()) {
            throw new IllegalArgumentException("No fields to update");
        }

        if (patch.getEmail() != null
                && patch.getEmail().isBlank()) {
            throw new IllegalArgumentException("Email cannot be blank");
        }

        if (patch.getDisplayName() != null
                && patch.getDisplayName().isBlank()) {
            throw new IllegalArgumentException("Display name cannot be blank");
        }

        return mapper.updateProfile(tenantId, accountId, patch);
    }
}
```

The example uses `String.isBlank()` and assumes a Java version supporting that method. Blank checks are not the entirety of email or name validation: length, format, normalization rules, and permission to edit the account must be enforced per the real application.

`tenantId` must come from an appropriate authentication/authorization context. Having a parameter named `tenantId` in the Mapper does not automatically verify that the caller is authorized to pick that tenant.

If callers have multiple paths to the Mapper, maintain the validation contract at a point covering all paths. Do not add validation only in one controller and assume background jobs or other callers are already protected.

## 6. Generated SQL for Each Combination

### 6.1. Changing Only the Name

```java
AccountProfilePatch patch = new AccountProfilePatch();
patch.setDisplayName("Nguyễn Minh");
service.updateProfile(7L, 10L, patch);
```

Conceptual SQL:

```sql
UPDATE user_account
SET display_name = ?
WHERE tenant_id = ?
  AND id = ?;
```

### 6.2. Changing Email and Disabling Account

```java
AccountProfilePatch patch = new AccountProfilePatch();
patch.setEmail("minh.nguyen@example.test");
patch.setEnabled(Boolean.FALSE);
service.updateProfile(7L, 10L, patch);
```

Conceptual SQL:

```sql
UPDATE user_account
SET email = ?,
    enabled = ?
WHERE tenant_id = ?
  AND id = ?;
```

The `display_name` branch does not appear. The comma after the last assignment in XML is no longer present before `WHERE` in the final SQL.

`false` is still updated because the test is `patch.enabled != null`, not a truthiness test on the flag.

### 6.3. All Fields Provided

When all three fields are non-null, every `<if>` can participate. These are independent branches, not a chain selecting only one branch.

The SQL has three assignments, in the order declared in the Mapper. This order aids readability; each column–placeholder pair defines the update relationship.

## 7. No Updated Fields: set Does Not Invent a Fallback Assignment

If all branches are skipped, the body of `<set>` is empty. It does not invent a valid assignment on its own.

You can end up with an invalid structure like:

```sql
UPDATE user_account
WHERE tenant_id = ?
  AND id = ?;
```

Adding a `patch != null` guard to every test only prevents a property access error; if all tests are false, the empty assignment list problem remains.

Choose a policy for requests with no changes:

| Policy | Implementation |
| --- | --- |
| Reject the request | Validate before the Mapper, as in the main example |
| Treat as a no-op | Service layer skips calling the Mapper and documents the result meaning clearly |
| Always perform a fixed write | Use only when business logic genuinely requires updating a fixed column |

Do not arbitrarily add `id = id` just to avoid a syntax error. A no-op UPDATE can still affect locks, triggers, audits, reported row counts, or processing resources depending on the database and configuration.

If `updated_at = CURRENT_TIMESTAMP` is always included, the SQL may be valid even when all optional fields are omitted. That means an empty request still writes an update timestamp. Choose and test this behavior deliberately rather than treating it as a technical patch with no business impact.

## 8. Skipping a Field vs. Writing NULL

With the primary model:

```xml
<if test="patch.displayName != null">
    display_name = #{patch.displayName},
</if>
```

`displayName = null` means do not generate an assignment. It does not generate `display_name = NULL`.

This contract suits the mandatory fields in the example, but is insufficient if a nullable column such as `biography` must support:

```text
Do not mention biography  → keep existing value.
Provide a string          → replace content.
Explicitly provide null   → clear content to SQL NULL.
```

A nullable `String` value has only two states, so additional presence information is required.

### 8.1. Input Model with a Presence Flag

```java
package com.example.account;

public class AccountBiographyPatch {
    private boolean biographyPresent;
    private String biography;

    public boolean isBiographyPresent() {
        return biographyPresent;
    }

    public void setBiographyPresent(boolean biographyPresent) {
        this.biographyPresent = biographyPresent;
    }

    public String getBiography() {
        return biography;
    }

    public void setBiography(String biography) {
        this.biography = biography;
    }
}
```

The data-ingestion layer must set the flag properly according to the input contract. A deserialization mechanism that does not preserve the distinction between an absent field and a null field will not automatically create all three states just because this class exists.

Example creating a clear request:

```java
AccountBiographyPatch patch = new AccountBiographyPatch();
patch.setBiographyPresent(true);
patch.setBiography(null);
```

### 8.2. Generating the Assignment When Present

Additional Mapper method:

```java
int updateBiography(
    @Param("tenantId") Long tenantId,
    @Param("accountId") Long accountId,
    @Param("patch") AccountBiographyPatch patch
);
```

Additional statement:

```xml
<update id="updateBiography">
    UPDATE user_account
    <set>
        <if test="patch.biographyPresent">
            biography = #{patch.biography,jdbcType=VARCHAR},
        </if>
    </set>
    WHERE tenant_id = #{tenantId}
      AND id = #{accountId}
</update>
```

The example explicitly writes null and specifies the JDBC type of the nullable column. Null/TypeHandler handling must match the driver and schema in use.

Before calling, you must still verify `patch != null`, valid identifiers, and `biographyPresent = true`; if there is no assignment, do not call the statement. A presence flag resolves the meaning of null, not the requirement to handle empty lists.

If you combine multiple fields of this kind into one patch, `hasChanges()` should inspect each field's presence flag accordingly, not just check for non-null values.

## 9. false, 0, and Empty Strings Need Dedicated Rules

### 9.1. Boolean false

Wrong for a contract that updates both values:

```xml
<if test="patch.enabled">
    enabled = #{patch.enabled},
</if>
```

This omits the assignment from the SQL when the flag is `false`. A `!= null` test is more appropriate when null represents "not provided".

### 9.2. Numeric Value 0

If updating stock quantity with `Integer stockQuantity`, the presence test can be:

```xml
<if test="patch.stockQuantity != null">
    stock_quantity = #{patch.stockQuantity},
</if>
```

This is an extended example requiring the JavaBean and schema to have the corresponding property and column. The value `0` must be kept if it represents out-of-stock. Do not use the numeric value itself as a truthy presence flag.

### 9.3. Empty Strings

Empty strings may be rejected, normalized, or carry specific meaning. Do not automatically write:

```xml
<if test="patch.email != null and patch.email != ''">
```

to silently ignore an empty email update request if the API should report invalid data.

In particular, `hasChanges()` validation in Java and `test` expressions in XML must agree. If Java treats an empty string as a provided field while XML drops it, a request thought to have changes can still yield an empty `SET` list.

## 10. set Is Equivalent to a Special Case of trim

The same assembly mechanism can be expressed with:

```xml
<trim prefix="SET" suffixOverrides=",">
    <if test="patch.email != null">
        email = #{patch.email},
    </if>
    <if test="patch.displayName != null">
        display_name = #{patch.displayName},
    </if>
</trim>
```

For standard update lists, `<set>` communicates intent more clearly. `trim` is suitable when different assembly rules are needed or to understand the prefix/suffix mechanism.

Do not write the `SET` keyword both outside and inside `<set>`:

```xml
UPDATE user_account SET
<set>
    ...
</set>
```

That can produce `SET SET ...`. Likewise, each assignment still needs a separator; `<set>` handles assembly under its own contract rather than parsing and fixing arbitrary malformed SQL expressions.

Keep each assignment together with its comma inside one clear branch, avoiding scattered commas across multiple branches that are hard to trace.

## 11. SET and WHERE Are Independent Boundaries

The update list determines **which columns are written**. The condition determines **which rows are written**.

A statement with a completely valid `<set>` can still update unintended rows if the condition is incomplete.

In the example:

```xml
WHERE tenant_id = #{tenantId}
  AND id = #{accountId}
```

is the mandatory scope. Do not turn those identifiers into optional conditions like:

```xml
<if test="accountId != null">
    WHERE id = #{accountId}
</if>
```

If id is missing, the condition can disappear. The right rule is to reject or handle missing input before executing a statement that requires an identifier.

Do not share an entire optional search-filter fragment verbatim with a keyed update command without re-establishing which conditions are mandatory. SQL reuse does not substitute for an impact-scope contract.

## 12. Affected Row Count and Transactions

With a standard executor, `int updateProfile(...)` returns the row count reported by the operation. The service layer must interpret it according to the driver, configuration, and kind of UPDATE used.

In some environments, the count may reflect matched rows or actually changed rows depending on settings. Therefore, `0` should not be interpreted mechanically as "id does not exist" if the statement merely wrote the same value again and the environment counts changes differently.

If business logic needs to distinguish non-existence, unauthorized access, no-change, or version conflict, design explicit mechanisms and error contracts. A single count cannot always differentiate all those states.

Transactions decide whether a sequence of related updates commits or rolls back. `<set>` does not open or complete transactions. When integrating with Spring, place transaction boundaries on the appropriate layer per Spring's transaction management; with manual `SqlSession`, commit or roll back according to the same business contract.

## 13. Partial Updates Do Not Solve Concurrent Writes Automatically

Two requests may update the same field concurrently or rely on previously read state. Writing only supplied fields reduces the chance of accidentally overwriting an entire stale object, but does not establish a conflict-handling policy on its own.

A version-based option:

```xml
<update id="updateProfileWithVersion">
    UPDATE user_account
    <set>
        <if test="patch.email != null">
            email = #{patch.email},
        </if>
        <if test="patch.displayName != null">
            display_name = #{patch.displayName},
        </if>
        <if test="patch.enabled != null">
            enabled = #{patch.enabled},
        </if>
        version = version + 1,
    </set>
    WHERE tenant_id = #{tenantId}
      AND id = #{accountId}
      AND version = #{expectedVersion}
</update>
```

This is an extended option requiring an added Mapper method with matching `@Param` annotations and providing `expectedVersion`.

Points to understand:

- `version = version + 1` is always an assignment, so the SQL is non-empty even if the patch has no fields.
- If business logic rejects an empty request that merely bumps version, prior validation is still needed.
- Zero rows updated must be handled per the application's conflict/not-found contract.
- MyBatis does not automatically update the version in the `patch` object just because SQL incremented the column.

Versioning is part of concurrent transaction design, not a built-in side effect of `<set>`.

## 14. Batching and Varying SQL Shapes

With multiple patches:

```text
Patch A → SET email = ?
Patch B → SET enabled = ?
Patch C → SET email = ?, enabled = ?
```

The same mapped statement can produce different SQL strings. When using a batch executor, grouping depends on the statement and the actual SQL shape; do not assume every call to the same method forms a single batch group.

Principles to maintain:

- Reject empty patches per element before queuing into a batch.
- Do not treat the immediate return value of each batch call as the completed affected row count.
- Inspect results and errors at the appropriate flush point.
- Keep transactions aligned with all-or-nothing commit or rollback requirements.
- Evaluate the cost of common SQL shapes if batching is on a critical path.

Do not reorder updates merely to group matching SQL shapes if doing so changes business ordering or conflicts across writes to the same record.

## 15. Verifying That Only Selected Fields Change

The snippets below provide integration-testing guidance in an application, assuming test data, Mapper, and test framework are set up.

Initial data:

```sql
INSERT INTO user_account (
    id, tenant_id, email, display_name, enabled, biography, version
)
VALUES (
    10,
    7,
    'old@example.test',
    'Tên cũ',
    TRUE,
    'Thông tin đang có',
    0
);
```

### 15.1. Changing Only One Field

```java
AccountProfilePatch patch = new AccountProfilePatch();
patch.setDisplayName("Tên mới");

service.updateProfile(7L, 10L, patch);
```

Re-read via an appropriate query and verify:

```text
display_name = Tên mới
email        = old@example.test
enabled      = true
biography    = Thông tin đang có
version      = 0
```

Fields outside the contract or omitted remain unchanged. Checking only the new name without checking email and enabled can miss a Mapper that overwrites remaining fields with unwanted values.

### 15.2. false Takes Effect

```java
AccountProfilePatch patch = new AccountProfilePatch();
patch.setEnabled(Boolean.FALSE);

service.updateProfile(7L, 10L, patch);
```

Verify the flag becomes false while email and display name remain per the test fixture. Each test case should reset state cleanly rather than accidentally depending on the previous case's outcome.

### 15.3. Empty Request Rejected Before Statement

```java
assertThrows(
    IllegalArgumentException.class,
    () -> service.updateProfile(7L, 10L, new AccountProfilePatch())
);
```

This is a service-layer rule check. Cases going through the real Mapper are still needed to verify `SET` assembly, placeholders, and database state.

### 15.4. Cases to Cover

| Case | Expectation to Verify |
| --- | --- |
| First field only, middle field only, last field only | No extra or missing commas |
| Multiple fields supplied together | All selected assignments execute |
| `enabled` false | Branch is not skipped |
| Numeric value 0 if applicable | Updated per contract |
| Null or empty patch | No statement generated with empty assignments |
| Blank email/name | Handled per published validation |
| Biography present with null | Writes SQL NULL |
| Biography absent | Existing data preserved |
| Wrong tenant | Does not modify another tenant's row |
| With version | Writes only when version condition matches |
| Failure mid-transaction | Post-rollback state matches requirement |

When observing re-read results, ensure the verification query actually reads state consistent with the transaction/session rather than inspecting a Java object still holding stale data.

## 16. Common Mistakes

| Symptom | Cause to Inspect |
| --- | --- |
| `SET SET` in SQL | Wrote `SET` outside the `set` element |
| Comma appears before `WHERE` | Manual assembly or comma placed outside handled scope |
| SQL has no assignments | All branches skipped; empty patch not handled |
| Unable to turn off flag | Tested boolean truthiness instead of presence |
| Unable to set quantity to 0 | Used number as truthy test flag |
| Unable to clear column to NULL | Nullable model currently means skip |
| Fields provided yet `SET` is still empty | Validation and XML tests use different string/presence rules |
| Multiple rows modified unexpectedly | `WHERE` missing or turned into an optional condition |
| Mapper call fails with property name error | Path does not match `@Param` or JavaBean |
| Unintended column updated | Model too broad or input dictates column names |

`#{columnName}` does not turn a value into a column name. Conversely, `${columnName}` is text substitution, not a general mechanism for letting users pick columns to update. A Mapper with an explicit list of allowed columns is easier to audit and maintain.

## 17. Practice Exercises

### Exercise 1: Assignment List

Design a product patch containing `name`, `price`, and `enabled`. Write a statement using `<set>` and `<if>`, and reject calls with no provided fields before invoking the Mapper.

### Exercise 2: Intentional NULL Write

A profile has a nullable `phone_number` column. Design an input model distinguishing unchanged, change number, and clear number. Write the appropriate assignment and re-read assertions for the three states.

### Exercise 3: false and 0

Allow disabling a product and setting stock to 0. Choose Java types, XML tests, and test data that catch these two values being ignored.

### Exercise 4: Conditions That Must Not Disappear

An update targets rows by `tenant_id` and `id`. Write validation and SQL so missing identifiers cannot become a full-table update. Explain why a valid `set` alone does not guarantee write scope.

### Exercise 5: Version and Empty Patch

Add a fixed version-increment assignment. Decide whether a no-change request should bump version, then express that decision in the calling layer rather than letting behavior emerge accidentally from SQL.

## 18. Summary

`<set>` helps build dynamic update clauses by prepending `SET` and removing a trailing comma from the selected assignment list. `<if>` elements still decide which columns are written, while `WHERE` determines which rows are written.

Keep the input model clear about presence, null, false, and 0. Block empty lists, keep mandatory conditions intact, and re-read data to confirm selected fields changed while other fields kept their contract.
