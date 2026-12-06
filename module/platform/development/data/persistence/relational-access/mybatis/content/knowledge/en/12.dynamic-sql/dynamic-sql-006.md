# Customizing Prefixes and Suffixes with trim

Dynamic SQL often runs into stray characters at boundaries: a leading `AND` in a condition list, a trailing comma in assignments, or parentheses that should only appear when there is content inside. Handling these cases manually with multiple `if` branches quickly makes mappers hard to read.

In the **Dynamic SQL** chapter of MYBATIS, `trim` collects an SQL fragment, cleans up its leading and trailing edges, and adds appropriate prefixes and suffixes. The Java application still writes the SQL deliberately; MyBatis performs fragment assembly and parameter binding, then maps results back to objects per the chosen configuration.

This lesson uses a customer profile example to build optional condition groups, dynamic SET clauses, and column–value list pairs in INSERT. Sample SQL uses PostgreSQL with `BOOLEAN`, `LIMIT`, and `OFFSET`.

## 1. trim Handles Boundaries of an SQL Fragment

Example:

```xml
<trim prefix="WHERE" prefixOverrides="AND |OR ">
    <if test="name != null">
        AND display_name = #{name}
    </if>
    <if test="enabled != null">
        AND enabled = #{enabled}
    </if>
</trim>
```

If only `enabled` is present, the inner content is:

```sql
AND enabled = ?
```

`trim` strips the leading `AND` and prepends `WHERE`:

```sql
WHERE enabled = ?
```

If neither condition produces content, `trim` does not emit an empty `WHERE`.

You can picture the processing flow:

```text
Evaluate child elements
    → collect generated SQL content
    → trim outer whitespace
    → if non-empty, inspect leading and trailing edges to strip
    → prepend declared prefix and append suffix
    → insert into surrounding SQL statement
```

`trim` is not a parser that understands full SQL syntax or semantics. It does not generate conditions on its own, validate parameters, or insert every connector in the middle of fragments.

## 2. Four Attributes to Distinguish

| Attribute | Role | Example |
|---|---|---|
| `prefix` | Text added at the start of a non-empty group | `WHERE`, `SET`, `AND (` |
| `suffix` | Text added at the end of a non-empty group | `)` |
| `prefixOverrides` | Patterns at the start of the content to remove | `AND |OR ` |
| `suffixOverrides` | Patterns at the end of the content to remove | `,` |

Example creating an `OR` group joined by `AND`:

```xml
<trim prefix="AND (" suffix=")" prefixOverrides="OR ">
    <if test="name != null">
        OR display_name = #{name}
    </if>
    <if test="email != null">
        OR email = #{email}
    </if>
</trim>
```

With both conditions, the group is equivalent to:

```sql
AND (display_name = ? OR email = ?)
```

The prefix `AND (` is not removed by `prefixOverrides="OR "`. Overrides apply to the boundaries of the inner content, whereas `prefix`/`suffix` wrap around it afterward.

## 3. Overrides Are Boundary Patterns, Not Regular Expressions

The string:

```xml
prefixOverrides="AND |OR "
```

consists of patterns separated by `|`. It is not an arbitrary regular expression.

Things to watch out for:

- Matching is case-insensitive under `trim`'s standard mechanism.
- Whitespace inside the pattern is a significant part of matching.
- Only matching patterns at the leading or trailing boundary are handled; it does not strip all `AND`/`OR` or commas throughout the SQL.
- It does not loop repeatedly until all extra character sequences are removed.

### Why Include Whitespace After AND or OR?

An overly broad pattern like:

```xml
prefixOverrides="OR"
```

can match the start of a name beginning with `OR`, such as `ORDER_CODE`, if the SQL fragment starts with that identifier. `trim` does not know that this is a column name rather than the `OR` operator.

The pattern `OR ` expresses a clearer normal boundary. Still, if SQL is formatted with `OR` followed immediately by a newline, a pattern with only a space after `OR` may not match the actual opening text.

For custom patterns, keep formatting consistent—such as `OR email = ...` on the same line. Do not assume `trim` normalizes every form of SQL whitespace before checking overrides.

### Does Not Strip Connectors in the Middle

Invalid content like:

```sql
AND display_name = ? AND OR email = ?
```

is not turned into a valid expression by `prefixOverrides` alone. `trim` can strip the leading `AND`; the `AND OR` in the middle remains the mapper's responsibility.

## 4. When to Use where, set, and When to Use trim?

MyBatis has two convenience elements:

```xml
<where>
    ...
</where>
```

and:

```xml
<set>
    ...
</set>
```

They serve standard patterns: `WHERE` condition groups and `SET` assignment groups.

Common `trim` configurations express the corresponding idea:

```xml
<trim prefix="WHERE" prefixOverrides="AND |OR ">
    ...
</trim>
```

```xml
<trim prefix="SET" suffixOverrides=",">
    ...
</trim>
```

The `where` element handles common whitespace variants after `AND`/`OR` in its built-in logic; a custom override string with only a space should not be assumed equivalent for all formatting styles.

| Need | Usually Clearer Choice |
|---|---|
| Standard optional WHERE clause | `where` |
| Optional UPDATE assignment list | `set` |
| Group `AND (...)` or `OR (...)` only when non-empty | `trim` |
| Dynamic parenthesized, comma-separated column list | `trim` |
| Prefixes/suffixes outside standard patterns | `trim` |

There is no need to replace every `where` or `set` with `trim`. The main benefit of `trim` is customizing fragment shapes where actually needed.

## 5. Schema for the Profile Example

```sql
CREATE TABLE customer_profile (
    profile_id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    display_name VARCHAR(100) NOT NULL DEFAULT 'Chưa đặt tên',
    email VARCHAR(200),
    enabled BOOLEAN NOT NULL DEFAULT TRUE
);

INSERT INTO customer_profile (
    profile_id, tenant_id, display_name, email, enabled
)
VALUES
    (101, 1, 'Nguyễn An', 'an@example.test', TRUE),
    (102, 1, 'Trần Bình', NULL, FALSE),
    (201, 2, 'Nguyễn An', 'an@example.test', TRUE);
```

Every query in the example keeps a separate tenant condition. Optional search groups must not replace that scope condition.

`display_name` and `enabled` have defaults to illustrate omitting columns in `INSERT`. The `email` column allows NULL, helping distinguish "do not update email" from "update email to NULL" in the PATCH section.

## 6. Java Objects

### 6.1. ProfileFilter

```java
package example.profiles;

public class ProfileFilter {
    private String namePrefix;
    private String email;
    private Boolean enabled;

    public String getNamePrefix() {
        return namePrefix;
    }

    public void setNamePrefix(String namePrefix) {
        this.namePrefix = namePrefix;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }

    public Boolean getEnabled() {
        return enabled;
    }

    public void setEnabled(Boolean enabled) {
        this.enabled = enabled;
    }
}
```

Search rules for the example:

```text
matching tenant
    AND (name matches prefix OR email matches), if group has data
    AND enabled matches, if status filter is present
```

If neither name nor email is provided, the entire parenthesized group is omitted. `Boolean enabled` is checked against NULL so the filter still applies when the caller passes `false`.

### 6.2. ProfileView

```java
package example.profiles;

public class ProfileView {
    private Long id;
    private String name;
    private String email;
    private Boolean enabled;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }

    public Boolean getEnabled() {
        return enabled;
    }

    public void setEnabled(Boolean enabled) {
        this.enabled = enabled;
    }
}
```

### 6.3. ProfilePatch

```java
package example.profiles;

public class ProfilePatch {
    private String name;
    private String email;
    private boolean emailSpecified;
    private Boolean enabled;

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }

    public boolean isEmailSpecified() {
        return emailSpecified;
    }

    public void setEmailSpecified(boolean emailSpecified) {
        this.emailSpecified = emailSpecified;
    }

    public Boolean getEnabled() {
        return enabled;
    }

    public void setEnabled(Boolean enabled) {
        this.enabled = enabled;
    }
}
```

`emailSpecified` is a DTO design choice, not a built-in MyBatis mechanism:

- `false`: do not modify email.
- `true` and email non-NULL: assign new email.
- `true` and email NULL: set email to SQL NULL.

If you only use `email != null`, the mapper cannot express clearing email to NULL with the same rule.

## 7. Dynamic OR Group with Prefix and Suffix

Mapper interface:

```java
package example.profiles;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface ProfileMapper {
    List<ProfileView> search(
        @Param("tenantId") Long tenantId,
        @Param("filter") ProfileFilter filter,
        @Param("limit") int limit,
        @Param("offset") int offset
    );

    int patch(
        @Param("tenantId") Long tenantId,
        @Param("id") Long id,
        @Param("patch") ProfilePatch patch
    );

    int insertOptional(
        @Param("tenantId") Long tenantId,
        @Param("id") Long id,
        @Param("name") String name,
        @Param("email") String email,
        @Param("enabled") Boolean enabled
    );
}
```

Result mapping and search query:

```xml
<resultMap id="profileViewMap"
           type="example.profiles.ProfileView"
           autoMapping="false">
    <id property="id" column="profile_id"/>
    <result property="name" column="display_name"/>
    <result property="email" column="email"/>
    <result property="enabled" column="enabled"/>
</resultMap>

<select id="search" resultMap="profileViewMap">
    SELECT profile_id, display_name, email, enabled
    FROM customer_profile
    WHERE tenant_id = #{tenantId}

    <trim prefix="AND (" suffix=")" prefixOverrides="OR ">
        <if test="filter.namePrefix != null and filter.namePrefix != ''">
            OR display_name LIKE CONCAT(#{filter.namePrefix}, '%')
        </if>
        <if test="filter.email != null and filter.email != ''">
            OR email = #{filter.email}
        </if>
    </trim>

    <if test="filter.enabled != null">
        AND enabled = #{filter.enabled}
    </if>

    ORDER BY profile_id
    LIMIT #{limit} OFFSET #{offset}
</select>
```

The lesson's XML declarations are placed inside:

```xml
<mapper namespace="example.profiles.ProfileMapper">
    <!-- ResultMap and statements go here. -->
</mapper>
```

The example requires `filter` to be non-NULL. Search strings are normalized by service rules before calling the mapper; checking `!= ''` does not automatically exclude whitespace-only strings.

### Generated SQL by Number of Group Conditions

| Name | Email | Fragment from trim |
|---|---|---|
| Absent | Absent | No content |
| Present | Absent | `AND (display_name LIKE CONCAT(?, '%'))` |
| Absent | Present | `AND (email = ?)` |
| Present | Present | `AND (display_name LIKE CONCAT(?, '%') OR email = ?)` |

Even when the OR group has no content, the SQL statement still keeps the tenant condition. If a status filter is present, it continues to be appended with AND.

## 8. Parentheses Determine Group Semantics

With both name and email, the intent is:

```sql
WHERE tenant_id = ?
  AND (display_name LIKE CONCAT(?, '%') OR email = ?)
```

If you drop the parentheses and assemble:

```sql
WHERE tenant_id = ?
  AND display_name LIKE CONCAT(?, '%')
   OR email = ?
```

SQL operator precedence can allow the email branch to escape the tenant condition that applied originally.

`trim` helps create parentheses only when there is content, but the mapper author must still decide `AND`, `OR`, and proper grouping structure. It cannot infer which conditions are mandatory in the business domain.

Do not place fixed outer parentheses and use `trim` only for inner conditions if the group can be empty:

```sql
AND ()
```

is not a valid expression. Putting the parentheses in `prefix` and `suffix` ensures they appear together only when the group has content.

## 9. Dynamic SET and Trailing Commas

Statement to update a profile:

```xml
<update id="patch">
    UPDATE customer_profile
    <trim prefix="SET" suffixOverrides=",">
        <if test="patch.name != null">
            display_name = #{patch.name},
        </if>
        <if test="patch.emailSpecified">
            email = #{patch.email,jdbcType=VARCHAR},
        </if>
        <if test="patch.enabled != null">
            enabled = #{patch.enabled},
        </if>
    </trim>
    WHERE tenant_id = #{tenantId}
      AND profile_id = #{id}
</update>
```

Each assignment ends with a comma. `trim` strips the outermost trailing comma at the end of the group and prepends `SET`.

Example changing only the name:

```sql
UPDATE customer_profile
SET display_name = ?
WHERE tenant_id = ? AND profile_id = ?;
```

Example changing email and status:

```sql
UPDATE customer_profile
SET email = ?, enabled = ?
WHERE tenant_id = ? AND profile_id = ?;
```

The comma between the two assignments is kept; only the trailing comma at the end boundary is stripped.

In a typical `UPDATE`, you can use `<set>` to express the same need more clearly. This example uses `trim` to show the roles of `prefix` and `suffixOverrides` directly.

### No Assignments Is a Case That Must Be Decided

If no branch produces content, `trim` does not add `SET`. The statement can become:

```sql
UPDATE customer_profile
WHERE tenant_id = ? AND profile_id = ?;
```

This is invalid SQL. `trim` does not skip the whole mapped statement or turn the call into a no-op.

The service can reject a patch with no specified fields:

```java
if (patch == null) {
    throw new IllegalArgumentException("Missing update payload");
}

boolean hasAssignment = patch.getName() != null
    || patch.isEmailSpecified()
    || patch.getEnabled() != null;

if (!hasAssignment) {
    throw new IllegalArgumentException("No fields to update");
}
```

ID, tenant, name rules, and other data must also be valid per the service contract. Do not use a dummy assignment like `profile_id = profile_id` just to mask an empty case without deciding the meaning of the request.

## 10. Dynamic INSERT Must Keep Columns and Values Aligned

You can pass only optional columns that have data so the database applies defaults for omitted columns:

```xml
<insert id="insertOptional">
    INSERT INTO customer_profile
    <trim prefix="(" suffix=")" suffixOverrides=",">
        profile_id,
        tenant_id,
        <if test="name != null">
            display_name,
        </if>
        <if test="email != null">
            email,
        </if>
        <if test="enabled != null">
            enabled,
        </if>
    </trim>

    <trim prefix="VALUES (" suffix=")" suffixOverrides=",">
        #{id},
        #{tenantId},
        <if test="name != null">
            #{name},
        </if>
        <if test="email != null">
            #{email,jdbcType=VARCHAR},
        </if>
        <if test="enabled != null">
            #{enabled,jdbcType=BOOLEAN},
        </if>
    </trim>
</insert>
```

Both groups always contain `profile_id` and `tenant_id`, so neither becomes empty when optional fields are absent. The ID in the example is application-supplied, not a generated key that MyBatis needs to retrieve after insert.

If `name = null`, `email = null`, and `enabled = null`, the equivalent SQL is:

```sql
INSERT INTO customer_profile (profile_id, tenant_id)
VALUES (?, ?);
```

`display_name` and `enabled` are populated by table defaults. The `email` column receives the state dictated by the schema when omitted.

If `enabled = false`, `enabled != null` is still true, so the SQL passes `FALSE`. Using `test="enabled"` here would treat `FALSE` as not requesting the column, causing the default `TRUE` to be applied against intent.

### Two Invariants to Preserve

```text
Number of generated columns = number of generated value expressions
Order of columns            = order of corresponding values
```

Conditions in both groups must stay synchronized. If the column list checks `email != null` while the value list checks an additional condition, the column count can mismatch or values can bind to the wrong positions.

`trim` only removes the trailing comma of each group. It does not cross-check the two groups to catch broken invariants.

### Omitting a Column Differs from Passing NULL

A default is not applied automatically to every explicit NULL. In the example schema, passing an explicit NULL into `display_name` or `enabled` can also violate `NOT NULL`.

If business logic needs to distinguish omitting a value from an explicit NULL in `INSERT`, a suitable representation model is needed; a single nullable property is not always enough to preserve all input states.

## 11. Adds Prefix/Suffix Only When Content Exists, Without Understanding That Content

A `trim` whose `if` conditions all fail normally emits neither prefix nor suffix. However, if there is static SQL text inside, it may still be considered non-empty.

Example:

```xml
<trim prefix="WHERE" prefixOverrides="AND ">
    /* optional filters */
    <if test="name != null">
        AND display_name = #{name}
    </if>
</trim>
```

The SQL comment is text inside the statement. When `name` is absent, `trim` may still prepend `WHERE` to that comment, yet there is no valid conditional expression.

An SQL comment can also stand before `AND`, preventing the leading pattern from matching the expected position. XML comments `<!-- ... -->` behave differently because they are not SQL fragments sent to the database like `/* ... */`.

Content being non-empty as a string does not guarantee it is a valid SQL clause. Inspect the final SQL rather than just checking whether XML tags are closed properly.

## 12. trim Can Be Nested, with Each Group Having Its Own Role

You can write a general structure:

```xml
<where>
    tenant_id = #{tenantId}

    <trim prefix="AND (" suffix=")" prefixOverrides="OR ">
        <if test="filter.namePrefix != null">
            OR display_name LIKE CONCAT(#{filter.namePrefix}, '%')
        </if>
        <if test="filter.email != null">
            OR email = #{filter.email}
        </if>
    </trim>
</where>
```

Here:

- The inner group handles the OR choices and parentheses.
- The outer group handles the WHERE clause.
- The tenant condition is present independently of the optional group.

Do not create multiple layers just to handle the same comma or `AND` when it is unclear which layer is responsible. When nesting groups, you should be able to describe the generated SQL when the inner group is empty while the outer group still has data.

If inner conditions may only pick one in priority order, you can use `choose` inside `trim`. Then `choose` picks which content appears, while `trim` handles the boundaries of the generated content. Neither mechanism fixes semantic errors in the other.

## 13. Parameter Binding Remains a Separate Responsibility

Caller-supplied values are passed using:

```xml
#{filter.email}
```

or:

```xml
#{patch.email,jdbcType=VARCHAR}
```

`trim` does not escape data in place of binding. Nor does it turn input data into a valid column name.

`prefix`, `suffix`, and override strings in the examples are fixed configuration controlled by the mapper. There is no need to take arbitrary syntax strings from the caller and inject them directly into SQL to achieve dynamic condition groups.

In the `LIKE` query of the example, `%` and `_` still act as wildcards if present in parameters. Binding prevents data from becoming syntax outside value positions, but it does not alter `LIKE` pattern semantics. If literal prefix matching is required, the service and SQL need an appropriate escape policy.

## 14. Calling Patch to Set Email to NULL

The snippet below assumes `SqlSessionFactory sqlSessionFactory` is available, the mapper is registered, and sample data for tenant 1 exists:

```java
ProfilePatch patch = new ProfilePatch();
patch.setEmailSpecified(true);
patch.setEmail(null);
patch.setEnabled(false);

try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession()) {
    ProfileMapper mapper = session.getMapper(ProfileMapper.class);
    int affectedRows = mapper.patch(1L, 101L, patch);

    if (affectedRows != 1) {
        throw new IllegalStateException("Did not update exactly one profile");
    }
    session.commit();
}
```

The SQL has two assignments: email is set to NULL with the appropriate JDBC type, and enabled is set to FALSE. `trim` strips the trailing comma so the SET clause is valid.

The return value is the affected row count, not a re-read object. If the calling layer needs the complete post-update state, an appropriate return mechanism or query consistent with the system's transaction is needed.

When integrating Spring Boot via MyBatis-Spring, transaction boundaries are normally managed by Spring services. The manual `SqlSession` example here illustrates direct MyBatis flow; do not open a separate session manually inside a flow that needs to participate in an existing Spring transaction.

## 15. Cases to Cross-Check Against Generated SQL

| Situation | What to Look for in Final SQL |
|---|---|
| Completely empty condition group | No prefix or empty parentheses for the group |
| Only first condition has data | No leftover leading AND/OR |
| Only last condition has data | Override still applies to the fragment that ends up first |
| Two OR conditions present | `OR` kept between them and parentheses intact |
| Single UPDATE assignment | Has `SET`, no comma before `WHERE` |
| Multiple UPDATE assignments | Commas preserved between assignments |
| Empty patch | Service handles per contract before calling mapper |
| INSERT with mandatory columns only | Both lists remain non-empty and aligned |
| Boolean FALSE value | Not skipped by a truthy test mistake |
| Body has SQL comment at group start | Override pattern and clause semantics remain valid |

Beyond SQL shape, check the order of bound values. An `INSERT` with the right number of question marks where the `email` column receives the `name` value is still corrupted data.

## 16. Common Mistakes

| Symptom | Cause to Check |
|---|---|
| `WHERE` still has extra `AND` | Override does not match actual start or a comment precedes it |
| Column name loses leading characters | Override pattern is too broad without a word boundary |
| Broken `AND`/`OR` in middle of group | `trim` does not repair inner syntax |
| Comma before `WHERE` | Wrong `suffixOverrides` or comma not at expected group boundary |
| Empty `UPDATE` causes SQL error | No assignments yet mapper was still called |
| `INSERT` fails with column/value count mismatch | Conditions or ordering across the two `trim` blocks out of sync |
| `FALSE` becomes default `TRUE` | Direct Boolean truthiness test instead of non-NULL check |
| Cannot clear email to `NULL` | Only checking non-NULL email to determine update intent |
| `OR` breaks tenant scope | Missing parentheses or common condition placed wrong |
| Prefix appears despite thinking no condition matched | Static text inside makes group non-empty |

Do not fix every error by adding patterns to overrides. If middle conditions or connectors are wrong, fix the mapper structure itself rather than asking `trim` to act as a general SQL fixer.

## 17. Practice Exercises

Using the lesson's schema and mapper:

1. Build three filters: name only, email only, and both; compare parentheses and `OR` placement in the SQL.
2. Omit name/email while passing `enabled` as `FALSE`; determine which group is skipped and which filter still applies.
3. Update one field and then multiple fields; explain which comma is stripped and which comma is kept.
4. Express two distinct requests: leave email untouched and clear email to `NULL`.
5. Analyze an empty patch and choose how the service handles it before calling the mapper.
6. Insert with only ID and tenant, then insert adding `enabled` `FALSE`; compare columns, placeholders, and defaults.
7. In a separate practice run, desynchronize conditions between the column list and value list to identify the invariant that must hold when editing the mapper.
8. Analyze the impact of an SQL comment preceding `AND`, as well as the difference between an `OR` pattern and an `OR ` pattern with a boundary space.

A clear `trim` configuration defines what content is dynamic, what characters may be redundant at both boundaries, and when the wrapper should be added. Choosing conditions, keeping columns and values aligned, and scoping data must still be expressed clearly in the SQL and the mapper's Java contract.
