# Distinguishing Missing Properties, null, Empty Strings, and Zero

An update request might omit the note field, send note as `NULL`, send an empty string, or send new content. For monetary amounts, `0` can be a valid request; for status flags, `false` can be an explicit intent to disable a feature. If every case is tested with one generic condition pattern, the mapper can easily drop data the caller wanted to update.

In the **Dynamic SQL** chapter of MYBATIS, data meaning must remain clear from Java input to OGNL and SQL. MyBatis lets you write statements deliberately and map parameters through JDBC and results back to objects, but it cannot recover "whether a field was sent" if the input-conversion layer has already discarded it.

This lesson uses a customer settings record with display name, note, credit limit, and notification-enabled status. SQL examples use PostgreSQL, where empty strings are distinct from SQL `NULL` in the example's text columns.

## 1. States That Look Similar Yet Carry Different Meanings

Consider these illustrative inputs:

```json
{}
```

```json
{"note": null}
```

```json
{"note": ""}
```

```json
{"note": "   "}
```

```json
{"creditLimit": 0, "notificationEnabled": false}
```

A partial-update contract can define:

| State | Illustrative Meaning |
|---|---|
| `note` omitted | Keep the stored note unchanged |
| `note` sent as `NULL` | Clear the note to SQL `NULL` |
| `note` sent as empty string | Store a zero-length string |
| `note` sent as whitespace-only | Keep or normalize per explicit rule |
| `creditLimit` sent as `0` | Set credit limit to `0` |
| `notificationEnabled` sent as `false` | Turn notifications off |

These are business rules, not meanings imposed automatically by MyBatis. An application may choose to normalize empty strings to `NULL`, but must do so deliberately and understand which states are merged.

## 2. "Missing Property" Has at Least Three Different Meanings

### 2.1. Request Lacks a Field

Input omitting `note` is information about presence in the request. To preserve the distinction from `"note": null`, the request-to-Java layer needs a way to represent presence.

If both inputs turn into a bean with `note == null` and no extra metadata, the mapper cannot tell which original input occurred.

### 2.2. JavaBean Lacks the Referenced Property

The class only has `note`, yet XML writes:

```xml
<if test="patch.notes != null">
    ...
</if>
```

This is a property-name mistake, not a request to skip updating the note. Accessing a non-existent property on a bean can cause reflection errors or expression evaluation errors, depending on location and context.

Do not use "missing property in request" to explain errors caused by missing properties on a Java class.

### 2.3. Parameter Name Does Not Exist in the Mapper Context

The interface declares:

```java
@Param("patch") SettingsPatch patch
```

but XML uses `data.note`. The name `data` may not exist in the parameter map built by MyBatis. This is a mapper contract bug and can lead to parameter-binding errors.

| Where Is It Missing? | Nature |
|---|---|
| Input field was not sent | Business state to preserve if meaningful |
| Property does not exist on bean | Model mismatch or typo in mapping |
| `@Param` name does not exist | Parameter-reference bug |

These three situations must not all be collapsed into `NULL` to continue querying.

## 3. What Information Do Nullable Beans and Primitives Preserve?

A bean:

```java
private String note;
private Integer retryLimit;
private Boolean enabled;
```

can represent `NULL` for each field. Yet `note == null` alone cannot distinguish an absent note from an explicitly sent `NULL` if the binding layer merges both cases.

With primitives:

```java
private int retryLimit;
private boolean enabled;
```

the defaults are `0` and `false`, respectively. If a request omits a field and the converter constructs a bean with those defaults, the application may be unable to distinguish that from an explicit request sending `0` or `false`.

| Type | Can Represent NULL? | Distinguishes Absent from Explicit NULL Automatically? |
|---|---|---|
| `int`, `boolean` | No | No |
| `Integer`, `Boolean` | Yes | No, if holding only a single nullable value |
| Value plus presence flag | Yes | Yes, when input layer updates the flag accurately |
| Plain Map plus `containsKey` | Yes | Yes, when map actually retains sent keys |

Choosing wrappers separates `NULL` from `0` or `false`. To distinguish presence as well, additional design is required.

## 4. OGNL Is Not a Generic "Entered" Check for All Types

In MyBatis, `test` is evaluated via OGNL and the result is converted into a decision on whether to include the SQL fragment.

These conditions do not mean the same thing:

```xml
<if test="patch.creditLimit">
```

```xml
<if test="patch.creditLimit != null">
```

The first treats the numeric value as a boolean condition; zero may fail to trigger the branch. The second checks for value presence and keeps `BigDecimal.ZERO`.

Similarly:

```xml
<if test="patch.notificationEnabled">
```

only fits when the intent is "run branch when value is true". It does not fit when the intent is "caller passed a Boolean, including FALSE".

The corresponding condition for an optional Boolean is usually:

```xml
<if test="patch.notificationEnabled != null">
```

For a string, do not rely on `test="name"` assuming empty strings evaluate to false. A non-NULL reference is not automatically processed as the non-empty string rule the application expects.

## 5. Writing Conditions According to Data Type

| Data and Intent | Illustrative Condition |
|---|---|
| Optional number, 0 allowed | `amount != null` |
| Only positive numbers valid | Non-NULL and numeric check, combined with validation per contract |
| Optional Boolean, keep both true/false | `enabled != null` |
| Run branch only when Boolean is true | `enabled != null and enabled` |
| String allowed to be empty, not NULL | `text != null` |
| Non-NULL and non-empty string | `text != null and text != ''` |
| List has elements | `ids != null and ids.size() > 0` |
| Patch field specified, including NULL | Presence flag or `containsKey` |

Inside XML attributes, comparison symbols can be represented with appropriate entities, e.g., `&gt;` for `>` and `&lt;` for `<`.

### Do Not Compare Numbers with Empty Strings

A mis-copied pattern:

```xml
<if test="patch.creditLimit != null and patch.creditLimit != ''">
    credit_limit = #{patch.creditLimit},
</if>
```

applies a string condition to a number. OGNL performs type coercion during comparison; comparing against an empty string can cause numeric `0` to behave unexpectedly due to coercion.

Use:

```xml
<if test="patch.creditLimit != null">
    credit_limit = #{patch.creditLimit},
</if>
```

If negative numbers are forbidden, that belongs to the value domain and must be checked separately. Do not use empty string comparisons as a roundabout way to validate numbers.

## 6. Empty Strings and Whitespace Strings Need Dedicated Policies

```java
String empty = "";
String spaces = "   ";
String content = "Ghi chú";
```

`text != ''` excludes empty strings but does not automatically exclude whitespace-only strings. A simple normalization rule can be:

```java
private static String normalizeOptionalText(String value) {
    if (value == null) {
        return null;
    }
    String normalized = value.trim();
    return normalized.isEmpty() ? null : normalized;
}
```

This helper intentionally collapses `NULL`, empty strings, and `trim()`-empty whitespace strings to `NULL`. If the application needs to keep the distinction for updates or display, do not apply this function automatically to that field.

Codes or text where whitespace is meaningful should not be trimmed arbitrarily either. String policies must reflect the field's semantics, not just convenience for an XML condition.

The following example preserves the distinct states of `note`. For display name, by contrast, the contract forbids new names that are empty or whitespace-only.

## 7. Practice Schema

```sql
CREATE TABLE customer_settings (
    settings_id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    display_name VARCHAR(100) NOT NULL,
    note VARCHAR(300),
    credit_limit NUMERIC(15, 2) NOT NULL DEFAULT 0,
    notification_enabled BOOLEAN NOT NULL DEFAULT TRUE
);

INSERT INTO customer_settings (
    settings_id, tenant_id, display_name, note,
    credit_limit, notification_enabled
)
VALUES (
    101, 1, 'Nguyễn An', 'Ghi chú ban đầu',
    100000.00, TRUE
);
```

Accepted states:

- `note` can be NULL, empty string, or non-empty string.
- `credit_limit` is non-NULL and can equal `0`.
- `notification_enabled` is non-NULL and can equal `FALSE`.
- `display_name` cannot be set to NULL; the service also enforces non-blank rules on new names.

Table defaults do not substitute for every NULL input. Omitting a column in `INSERT` and passing explicit `NULL` are two different behaviors; passing `NULL` into a `NOT NULL` column can also raise an error.

## 8. Update DTO Preserving Presence of note

```java
package example.settings;

import java.math.BigDecimal;

public class SettingsPatch {
    private String name;
    private String note;
    private boolean noteSpecified;
    private BigDecimal creditLimit;
    private Boolean notificationEnabled;

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public String getNote() {
        return note;
    }

    public void setNote(String note) {
        this.note = note;
        this.noteSpecified = true;
    }

    public boolean isNoteSpecified() {
        return noteSpecified;
    }

    public BigDecimal getCreditLimit() {
        return creditLimit;
    }

    public void setCreditLimit(BigDecimal creditLimit) {
        this.creditLimit = creditLimit;
    }

    public Boolean getNotificationEnabled() {
        return notificationEnabled;
    }

    public void setNotificationEnabled(Boolean notificationEnabled) {
        this.notificationEnabled = notificationEnabled;
    }
}
```

The `note` setter both assigns the value and records intent:

```java
SettingsPatch absent = new SettingsPatch();
// absent.isNoteSpecified() == false

SettingsPatch clear = new SettingsPatch();
clear.setNote(null);
// clear.isNoteSpecified() == true, clear.getNote() == null

SettingsPatch empty = new SettingsPatch();
empty.setNote("");
// empty.isNoteSpecified() == true, empty.getNote().length() == 0
```

When mapping request data to the DTO, call `setNote` only if the `note` field was actually specified under the contract. The binding library in use must uphold this rule; MyBatis does not perform that request-conversion step itself.

The example only needs separate presence tracking for `note` because that is the field allowed to be cleared to `NULL`. For non-nullable fields, the policy is that `NULL` means no update value; if an API wants to reject explicit `NULL` for those fields, the input layer must track presence there as well to detect and reject it.

## 9. Result Object and Mapper

### 9.1. SettingsView

```java
package example.settings;

import java.math.BigDecimal;

public class SettingsView {
    private Long id;
    private String name;
    private String note;
    private BigDecimal creditLimit;
    private Boolean notificationEnabled;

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

    public String getNote() {
        return note;
    }

    public void setNote(String note) {
        this.note = note;
    }

    public BigDecimal getCreditLimit() {
        return creditLimit;
    }

    public void setCreditLimit(BigDecimal creditLimit) {
        this.creditLimit = creditLimit;
    }

    public Boolean getNotificationEnabled() {
        return notificationEnabled;
    }

    public void setNotificationEnabled(Boolean notificationEnabled) {
        this.notificationEnabled = notificationEnabled;
    }
}
```

### 9.2. Interface

```java
package example.settings;

import java.util.Map;
import org.apache.ibatis.annotations.Param;

public interface SettingsMapper {
    int patch(
        @Param("tenantId") Long tenantId,
        @Param("id") Long id,
        @Param("patch") SettingsPatch patch
    );

    SettingsView findById(
        @Param("tenantId") Long tenantId,
        @Param("id") Long id
    );

    int patchFromMap(
        @Param("tenantId") Long tenantId,
        @Param("id") Long id,
        @Param("patch") Map<String, Object> patch
    );
}
```

The map method is illustrated separately below. Names `tenantId`, `id`, and `patch` are the contract with XML; renaming them requires updating the corresponding expressions.

## 10. Dynamic SQL Preserving NULL, Empty Strings, 0, and false

```xml
<mapper namespace="example.settings.SettingsMapper">
    <resultMap id="settingsViewMap"
               type="example.settings.SettingsView"
               autoMapping="false">
        <id property="id" column="settings_id"/>
        <result property="name" column="display_name"/>
        <result property="note" column="note"/>
        <result property="creditLimit" column="credit_limit"/>
        <result property="notificationEnabled" column="notification_enabled"/>
    </resultMap>

    <update id="patch">
        UPDATE customer_settings
        <set>
            <if test="patch.name != null">
                display_name = #{patch.name},
            </if>
            <if test="patch.noteSpecified">
                note = #{patch.note,jdbcType=VARCHAR},
            </if>
            <if test="patch.creditLimit != null">
                credit_limit = #{patch.creditLimit,jdbcType=NUMERIC},
            </if>
            <if test="patch.notificationEnabled != null">
                notification_enabled = #{patch.notificationEnabled,jdbcType=BOOLEAN},
            </if>
        </set>
        WHERE tenant_id = #{tenantId}
          AND settings_id = #{id}
    </update>

    <select id="findById" resultMap="settingsViewMap">
        SELECT
            settings_id,
            display_name,
            note,
            credit_limit,
            notification_enabled
        FROM customer_settings
        WHERE tenant_id = #{tenantId}
          AND settings_id = #{id}
    </select>
</mapper>
```

Each condition has a specific responsibility:

| Condition | Data Preserved |
|---|---|
| `patch.name != null` | Updates name only when a new value is provided per DTO contract |
| `patch.noteSpecified` | Preserves both `NULL` note and empty-string note when specified |
| `patch.creditLimit != null` | Preserves credit limit of `0` |
| `patch.notificationEnabled != null` | Preserves `FALSE` status |

`jdbcType=VARCHAR` on the note parameter clarifies binding when the Java value is `NULL`. That declaration does not create a presence flag, nor does it turn `NULL` into an empty string.

`set` manages the assignment list and trailing comma. It does not resolve patch requests with zero assignments; the service must still handle that case before calling the mapper.

## 11. Validation Must Not Discard Valid Values

An illustrative validation step:

```java
private static void validatePatch(SettingsPatch patch) {
    if (patch == null) {
        throw new IllegalArgumentException("Missing update payload");
    }

    if (patch.getName() != null && patch.getName().trim().isEmpty()) {
        throw new IllegalArgumentException("New name cannot be empty");
    }

    if (patch.getCreditLimit() != null
            && patch.getCreditLimit().signum() < 0) {
        throw new IllegalArgumentException("Credit limit cannot be negative");
    }

    boolean hasAssignment = patch.getName() != null
        || patch.isNoteSpecified()
        || patch.getCreditLimit() != null
        || patch.getNotificationEnabled() != null;

    if (!hasAssignment) {
        throw new IllegalArgumentException("No fields to update");
    }
}
```

A credit limit of `0` is accepted because the domain check is non-negative. Boolean `FALSE` still counts as an assignment because the check is non-`NULL`.

A note explicitly set to `NULL` is also an assignment, as that is a request to clear the note under the contract. Do not use "all values are NULL" to conclude a patch is empty when the DTO carries presence flags.

Other rules such as string length, precision/scale, or access scope must still conform to system rules. Do not push all validation into XML conditions and silently drop invalid data as though the caller had not sent it.

## 12. Calling Patch with 0, false, and Explicit NULL

The snippet below assumes `SqlSessionFactory sqlSessionFactory` is configured, the mapper is registered, and the validation helper sits in the appropriate caller class:

```java
SettingsPatch patch = new SettingsPatch();
patch.setNote(null);
patch.setCreditLimit(java.math.BigDecimal.ZERO);
patch.setNotificationEnabled(false);
validatePatch(patch);

try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession()) {
    SettingsMapper mapper = session.getMapper(SettingsMapper.class);
    int affectedRows = mapper.patch(1L, 101L, patch);

    if (affectedRows != 1) {
        throw new IllegalStateException("Did not update exactly one setting");
    }
    session.commit();
}

try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession()) {
    SettingsMapper mapper = session.getMapper(SettingsMapper.class);
    SettingsView stored = mapper.findById(1L, 101L);

    if (stored == null) {
        throw new IllegalStateException("Updated setting not found");
    }

    System.out.println(stored.getNote() == null);
    System.out.println(stored.getCreditLimit().signum() == 0);
    System.out.println(Boolean.FALSE.equals(stored.getNotificationEnabled()));
}
```

The SQL contains the three intended assignments:

```sql
UPDATE customer_settings
SET note = ?,
    credit_limit = ?,
    notification_enabled = ?
WHERE tenant_id = ? AND settings_id = ?;
```

The name is left unchanged because no new value was supplied. Note becomes SQL `NULL`, credit limit becomes `0`, and notifications become `FALSE`.

When using MyBatis-Spring in Spring Boot, a service can manage transactions instead of manual `SqlSession`. Either way, the presence model and typed conditions must stay identical to uphold the update request.

## 13. With Maps, get and containsKey Answer Two Different Questions

A standard Java map:

```java
java.util.Map<String, Object> absent = new java.util.HashMap<>();

java.util.Map<String, Object> explicitNull = new java.util.HashMap<>();
explicitNull.put("note", null);
```

Results:

| Check | absent | explicitNull |
|---|---|---|
| `get("note")` | NULL | NULL |
| `containsKey("note")` | false | true |

Therefore:

```xml
<if test="patch.note != null">
```

cannot preserve setting `note` to `NULL`. Whereas:

```xml
<if test="patch.containsKey('note')">
```

checks whether the key was specified, not merely the key's value.

This example uses a sub-map passed via `@Param("patch")`. Special parameter maps created by MyBatis for mapper parameter names may throw errors when accessing non-existent names; do not generalize that every map in every context silently returns `NULL` for a wrong name.

## 14. Mapper Option Updating from a Map

Add this statement to `SettingsMapper`'s namespace if practicing the map approach:

```xml
<update id="patchFromMap">
    UPDATE customer_settings
    <set>
        <if test="patch.containsKey('note')">
            note = #{patch.note,jdbcType=VARCHAR},
        </if>
        <if test="patch.containsKey('creditLimit')">
            credit_limit = #{patch.creditLimit,javaType=java.math.BigDecimal,jdbcType=NUMERIC},
        </if>
        <if test="patch.containsKey('notificationEnabled')">
            notification_enabled = #{patch.notificationEnabled,javaType=java.lang.Boolean,jdbcType=BOOLEAN},
        </if>
    </set>
    WHERE tenant_id = #{tenantId}
      AND settings_id = #{id}
</update>
```

This is a map contract allowing only the three listed keys. Before the mapper, the service must:

- Require the map to be non-NULL and have at least one allowed key.
- Reject keys outside the contract or handle them under an explicit policy.
- Ensure `creditLimit` and `notificationEnabled` have proper types and are non-NULL if provided.
- Allow `note` to be NULL per the chosen rule.

`Map<String, Object>` does not automatically verify that a monetary amount is a `BigDecimal`. An empty string sent in a monetary field must be caught during type conversion or validation rather than being treated by default as "not sent".

Declaring `javaType` does not turn arbitrary raw data in a map into valid business values. Typed DTOs usually make contracts clearer; Maps are useful when key-based presence is an intentional choice and input validation is maintained thoroughly.

## 15. SQL NULL in Search Conditions Differs from NULL in Assignments

An assignment:

```sql
SET note = NULL
```

sets the column to the `NULL` state.

A condition:

```sql
WHERE note = NULL
```

is not how rows with a `NULL` note are matched. SQL requires:

```sql
WHERE note IS NULL
```

Therefore, a filter distinguishing "do not filter note" from "filter note is NULL" also needs presence or an explicit mode. For example, with a filter model having `noteRequested` and `note`:

```xml
<if test="filter.noteRequested">
    <choose>
        <when test="filter.note == null">
            AND note IS NULL
        </when>
        <otherwise>
            AND note = #{filter.note,jdbcType=VARCHAR}
        </otherwise>
    </choose>
</if>
```

This is a condition fragment for a separate filter, not a drop-in replacement for the patch statement. With an empty-string note, the value-comparison branch queries `note = ''` per the example's PostgreSQL semantics.

A presence flag of the same structural form can still serve two different operations: updating a value or requesting a filter. Name and contract them according to the operation being performed.

## 16. Merging States Does Not Solve Multi-Meaning Patches

### COALESCE Keeps Old Value When Parameter Is NULL

```sql
SET note = COALESCE(?, note)
```

can suit a "NULL means do not edit" rule, but cannot simultaneously use that same parameter to express "clear note to NULL". Two intents have been merged.

### Converting NULL to Empty String

That erases the difference between no value and a zero-length string. If the contract needs them to differ, that is a data mutation rather than a binding fix.

### Using 0 or false as Sentinel Values

If credit limit `0` and status `FALSE` are both valid, do not use them as "do not update" signals. A sentinel is only meaningful when the data domain and contract explicitly define it; wrappers/presence usually express it more directly.

### Configuration Assigning NULL on the Read Side

Settings such as `callSettersOnNulls` affect how query results populate objects or maps. They do not restore omitted request fields and do not fix OGNL conditions on the write side.

Similarly, a NULL property on a result bean might result from SQL returning NULL, omitting a column, or a mapping mismatch. Do not use a result bean's state to infer original request presence reliably.

## 17. Behavior Matrix for the Example

| Request | Java State to Preserve | Expected SQL or Validation |
|---|---|---|
| `note` omitted | `noteSpecified` false | No `note` assignment |
| `note` sent as `NULL` | `noteSpecified` true, `note` NULL | `note = ?` with value `NULL` |
| `note` sent as empty | `noteSpecified` true, `note` `""` | Stores empty string per contract |
| `note` sent as whitespace | `noteSpecified` true, string kept | Kept or normalized per published policy |
| Name sent as empty | `name` non-NULL yet invalid | Service rejects |
| Credit limit sent as `0` | `BigDecimal` zero, non-NULL | Credit limit assignment included |
| Notification sent as `false` | `Boolean.FALSE`, non-NULL | Status assignment included |
| No fields to update | No assignments per presence | Service handles before creating empty UPDATE |
| XML misspells `notes` | No such valid property | Fix mapper contract; do not treat as omitted field |
| Map has `note` with value `NULL` | `containsKey` true | Preserves intent to clear note |

When cross-checking, examine both SQL text and bound values. A valid `UPDATE` statement that drops the `0` or `FALSE` assignment still violates the requirement.

## 18. Practice Exercises

Using the lesson's schema and mapper, execute each request separately from an appropriate data state:

1. Omit `note`, then specify `note` as `NULL`; compare assignment counts in SQL and post-update re-read state.
2. Set `note` to an empty string and compare `note = ''` against `note IS NULL`.
3. Set credit limit to `0` and notifications to `FALSE`; explain why non-NULL checks preserve both values.
4. Analyze failures when testing numeric values directly for truthiness or comparing numbers with empty strings.
5. Build two maps both returning `NULL` from `get` yet differing in `containsKey`; describe the corresponding SQL of the map approach.
6. Design request-to-DTO conversion so the `note` setter is not called when the field is absent, yet is called when `NULL` is explicitly sent.
7. Analyze a wrong `@Param` name and a non-existent bean property, distinguishing them from input omitting a field.
8. Define policy for whitespace strings and explicit `NULL` on `NOT NULL` fields before adding further mapper conditions.

Correct dynamic SQL preserves presence, type, and value semantics. When states are represented clearly in Java, OGNL conditions can select the right SQL fragments without accidentally collapsing `NULL`, empty strings, `0`, and `FALSE` into the same request.
