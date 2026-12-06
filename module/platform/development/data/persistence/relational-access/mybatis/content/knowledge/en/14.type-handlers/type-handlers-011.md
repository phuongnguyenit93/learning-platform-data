# Handling Null When Converting Custom Values

A retry policy might use NULL to mean "inherit global configuration", `0` to mean "do not retry", and positive numbers to indicate the maximum retry count. If a handler reads an integer and treats `0` as NULL by default, two distinct business behaviors get collapsed.

In the **TypeHandler** chapter of MYBATIS, proper NULL handling coordinates the Java type, JDBC method, `BaseTypeHandler`, binding configuration, and how results are assigned to objects. MyBatis helps Java applications write SQL proactively and map data consistently, yet does not choose business meaning for an absent value on its own.

This lesson builds a `RetryLimit` value object and a handler reading/writing an `INTEGER` column. SQL examples use PostgreSQL; JDBC rules around `getInt` and `wasNull` are central to preserving the distinction between SQL NULL and `0`.

## 1. Start with a Data Meaning Table

Example conventions:

| SQL Column `retry_limit` | Java Value | Meaning |
|---|---|---|
| NULL | `retryLimit == null` | Inherit global policy |
| `0` | `RetryLimit.of(0)` | Do not retry |
| `3` | `RetryLimit.of(3)` | Allow up to three retries |
| Negative number | Invalid | Data error, do not convert to NULL or `0` |

NULL is not a value object holding `0`. An existing `RetryLimit` instance always carries a non-negative integer under the contract.

Preserve both directions:

```text
SQL NULL → Java null → SQL NULL
SQL 0    → RetryLimit(0) → SQL 0
SQL 3    → RetryLimit(3) → SQL 3
```

If business logic needs to apply a default when NULL, define separately when the effective policy is computed. Stored value and effective value are not necessarily the same piece of information.

## 2. Kinds of "Absence" to Distinguish

| State | What It Actually Expresses |
|---|---|
| Java parameter is NULL | Input value is absent or requests setting NULL per contract |
| SQL column is NULL | Cell holds no regular value |
| Request omitted property | Not necessarily the same as requesting NULL |
| SQL did not select column | Result does not provide that data |
| Query returned no rows | No matching result object in normal flow |
| Conversion failed | Data reading issue, not a valid NULL state |

A handler only observes the value JDBC provides at a single column or parameter. It cannot know which fields the user sent in an HTTP request and cannot recover a column omitted by the query.

Do not use a single catch-all NULL to mask all of the above when the business layer needs to distinguish them.

## 3. Why Does getInt Need wasNull?

JDBC `getInt` returns a primitive `int`. That type cannot represent NULL, so SQL NULL may be observed through a return value of `0` paired with `wasNull` status.

Correct read pattern:

```java
int raw = rs.getInt(columnName);
if (rs.wasNull()) {
    return null;
}
return RetryLimit.of(raw);
```

Incorrect read pattern under this lesson's contract:

```java
int raw = rs.getInt(columnName);
return raw == 0 ? null : RetryLimit.of(raw);
```

The buggy snippet turns a genuine `0` in the table into Java `null`. The application could fall back to inherited configuration instead of honoring the request for zero retries.

### wasNull applies to the most recent column read

Check immediately after the relevant getter:

```java
int raw = rs.getInt("retry_limit");
long policyId = rs.getLong("policy_id");
if (rs.wasNull()) {
    return null;
}
```

In the snippet above, `wasNull` reflects reading `policy_id`, no longer a reliable indicator for `retry_limit`. If `policy_id` is non-NULL, a NULL `retry_limit` could be misinterpreted as `0`.

Every overload reading by name, by index, or from `CallableStatement` must uphold this same rule.

## 4. Object-Returning Getters Detect NULL Differently

Some JDBC methods return reference types that can return `null` directly, such as `getString`, `getBigDecimal`, or `getBytes` under their respective contracts.

For example, a string handler can check:

```java
String raw = rs.getString(columnName);
if (raw == null) {
    return null;
}
```

That does not mean every getter uses the same mechanism. When picking a JDBC method, verify:

- Does the getter return a primitive or a reference type?
- Which read methods does the driver support for that column type?
- What values are valid within the business domain?
- How is SQL NULL detected without losing `0`, `FALSE`, or empty arrays?

Some environments support reading typed objects through JDBC. Even then, verify driver support and conversion policy. The main example uses `getInt`/`wasNull` to highlight distinguishing the two states.

## 5. The RetryLimit Value Object

```java
package example.jobs;

public final class RetryLimit {
    private final int value;

    private RetryLimit(int value) {
        this.value = value;
    }

    public static RetryLimit of(int value) {
        if (value < 0) {
            throw new IllegalArgumentException("Retry limit must not be negative");
        }
        return new RetryLimit(value);
    }

    public int getValue() {
        return value;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        if (!(other instanceof RetryLimit)) {
            return false;
        }
        RetryLimit that = (RetryLimit) other;
        return value == that.value;
    }

    @Override
    public int hashCode() {
        return Integer.hashCode(value);
    }

    @Override
    public String toString() {
        return "RetryLimit(" + value + ")";
    }
}
```

The value object does not wrap a nullable `Integer` inside itself. Absence lives in the enclosing object's `RetryLimit` reference, while any constructed `RetryLimit` carries a valid value.

This design preserves cleanly:

```text
No dedicated RetryLimit → inherit
RetryLimit with value 0 → explicit decision not to retry
```

Another Java type may choose a different model, as long as it preserves the exact states the business domain actually distinguishes.

## 6. Complete Handler with Three NULL Read Paths

```java
package example.mybatis;

import example.jobs.RetryLimit;
import java.sql.CallableStatement;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import org.apache.ibatis.type.BaseTypeHandler;
import org.apache.ibatis.type.JdbcType;
import org.apache.ibatis.type.MappedJdbcTypes;
import org.apache.ibatis.type.MappedTypes;

@MappedTypes(RetryLimit.class)
@MappedJdbcTypes(value = JdbcType.INTEGER, includeNullJdbcType = true)
public class RetryLimitTypeHandler extends BaseTypeHandler<RetryLimit> {

    @Override
    public void setNonNullParameter(
            PreparedStatement ps,
            int parameterIndex,
            RetryLimit parameter,
            JdbcType jdbcType) throws SQLException {
        ps.setInt(parameterIndex, parameter.getValue());
    }

    @Override
    public RetryLimit getNullableResult(
            ResultSet rs,
            String columnName) throws SQLException {
        int raw = rs.getInt(columnName);
        if (rs.wasNull()) {
            return null;
        }
        return decode(raw);
    }

    @Override
    public RetryLimit getNullableResult(
            ResultSet rs,
            int columnIndex) throws SQLException {
        int raw = rs.getInt(columnIndex);
        if (rs.wasNull()) {
            return null;
        }
        return decode(raw);
    }

    @Override
    public RetryLimit getNullableResult(
            CallableStatement cs,
            int columnIndex) throws SQLException {
        int raw = cs.getInt(columnIndex);
        if (cs.wasNull()) {
            return null;
        }
        return decode(raw);
    }

    private RetryLimit decode(int raw) throws SQLException {
        try {
            return RetryLimit.of(raw);
        } catch (IllegalArgumentException ex) {
            throw new SQLException(
                "Invalid retry_limit value: " + raw,
                "22000",
                ex
            );
        }
    }
}
```

Read methods check NULL before constructing the value object. Valid `0` passes into `RetryLimit.of(0)`, while negative values produce an explicit conversion error.

The handler holds no fields for request data, runs no side queries, and never closes `ResultSet` or statements. Lifecycle of those JDBC resources is managed by MyBatis and the enclosing transaction mechanism.

Do not assume the base class automatically calls `wasNull` on behalf of all `getNullableResult` logic. For custom handlers, the read contract must be implemented explicitly on all active read paths.

## 7. Writing NULL Differs from setNonNullParameter

In standard MyBatis flow:

```text
Non-NULL RetryLimit parameter
    → setNonNullParameter
    → ps.setInt(...)

NULL RetryLimit parameter
    → TypeHandler NULL binding mechanism
    → JDBC setNull with appropriate type
```

Therefore, merely adding a NULL check inside `setNonNullParameter` does not solve the full NULL-binding policy.

An explicit placeholder:

```xml
#{retryLimit,javaType=example.jobs.RetryLimit,jdbcType=INTEGER,typeHandler=example.mybatis.RetryLimitTypeHandler}
```

provides Java type, `JdbcType`, and matching handler. When the value is NULL, `JdbcType.INTEGER` tells JDBC which parameter type to set to NULL.

If `JdbcType` is omitted from the placeholder, MyBatis also has `jdbcTypeForNull`. The usual default is `OTHER`, yet you should not assume every driver and column type accepts that same NULL binding approach.

Declaring the right type on the `INTEGER` column parameter keeps the local contract clear. Changing `jdbcTypeForNull` globally can affect many other mappers and must be evaluated against real scope.

## 8. includeNullJdbcType Does Not Mean Nullable Column

The annotation:

```java
@MappedJdbcTypes(value = JdbcType.INTEGER, includeNullJdbcType = true)
```

relates to handler registration and lookup when `JdbcType` is not specified concretely.

It does not:

- Grant permission to store NULL in a `NOT NULL` column.
- Automatically call `setNull` properly for placeholders lacking type info.
- Automatically check `wasNull` inside the handler.
- Turn value `0` into NULL.
- Cause an unregistered handler to appear automatically in every `Configuration`.

Two independent pieces of information exist:

| Information | Example |
|---|---|
| JDBC type in handler lookup key | `INTEGER` or unspecified |
| Call data value | NULL, `RetryLimit(0)`, `RetryLimit(3)` |

Keeping the two concepts separate prevents writing valid annotations while still handling NULL data incorrectly.

## 9. Schema and Bean Holding Nullable Values

### 9.1. Table job_policy

```sql
CREATE TABLE job_policy (
    policy_id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    retry_limit INTEGER DEFAULT 3,
    CONSTRAINT ck_job_policy_retry_limit
        CHECK (retry_limit >= 0)
);

INSERT INTO job_policy (policy_id, tenant_id, retry_limit)
VALUES
    (1001, 1, NULL),
    (1002, 1, 0),
    (1003, 1, 3);
```

The column allows NULL. A non-negative `CHECK` does not replace `NOT NULL` in PostgreSQL. `DEFAULT 3` applies when a matching `INSERT` omits the column or requests `DEFAULT`; it does not replace an explicit NULL parameter with `3`.

### 9.2. JobPolicy

```java
package example.jobs;

public class JobPolicy {
    private Long id;
    private Long tenantId;
    private RetryLimit retryLimit;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public Long getTenantId() {
        return tenantId;
    }

    public void setTenantId(Long tenantId) {
        this.tenantId = tenantId;
    }

    public RetryLimit getRetryLimit() {
        return retryLimit;
    }

    public void setRetryLimit(RetryLimit retryLimit) {
        this.retryLimit = retryLimit;
    }
}
```

The `retryLimit` property does not pre-initialize a default value. Thus, Java `null` can continue representing the inherited state after reading SQL NULL.

If the effective retry count must be computed, the service can combine the specific policy and global config in an explicit step rather than mutating raw data inside a setter or handler.

## 10. Mapper Preserving NULL Policy in Both Directions

Interface:

```java
package example.jobs;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface JobPolicyMapper {
    int insert(JobPolicy policy);

    JobPolicy findById(
        @Param("tenantId") Long tenantId,
        @Param("id") Long id
    );

    int updateRetryLimit(
        @Param("tenantId") Long tenantId,
        @Param("id") Long id,
        @Param("retryLimit") RetryLimit retryLimit
    );

    List<JobPolicy> findByRetryLimit(
        @Param("tenantId") Long tenantId,
        @Param("retryLimit") RetryLimit retryLimit
    );
}
```

XML:

```xml
<mapper namespace="example.jobs.JobPolicyMapper">
    <resultMap id="jobPolicyMap"
               type="example.jobs.JobPolicy"
               autoMapping="false">
        <id property="id" column="policy_id"/>
        <result property="tenantId" column="tenant_id"/>
        <result property="retryLimit"
                column="retry_limit"
                javaType="example.jobs.RetryLimit"
                jdbcType="INTEGER"
                typeHandler="example.mybatis.RetryLimitTypeHandler"/>
    </resultMap>

    <insert id="insert" parameterType="example.jobs.JobPolicy">
        INSERT INTO job_policy (policy_id, tenant_id, retry_limit)
        VALUES (
            #{id},
            #{tenantId},
            #{retryLimit,javaType=example.jobs.RetryLimit,jdbcType=INTEGER,typeHandler=example.mybatis.RetryLimitTypeHandler}
        )
    </insert>

    <select id="findById" resultMap="jobPolicyMap">
        SELECT policy_id, tenant_id, retry_limit
        FROM job_policy
        WHERE tenant_id = #{tenantId}
          AND policy_id = #{id}
    </select>

    <update id="updateRetryLimit">
        UPDATE job_policy
        SET retry_limit = #{retryLimit,javaType=example.jobs.RetryLimit,jdbcType=INTEGER,typeHandler=example.mybatis.RetryLimitTypeHandler}
        WHERE tenant_id = #{tenantId}
          AND policy_id = #{id}
    </update>

    <select id="findByRetryLimit" resultMap="jobPolicyMap">
        SELECT policy_id, tenant_id, retry_limit
        FROM job_policy
        WHERE tenant_id = #{tenantId}
        <choose>
            <when test="retryLimit == null">
                AND retry_limit IS NULL
            </when>
            <otherwise>
                AND retry_limit = #{retryLimit,javaType=example.jobs.RetryLimit,jdbcType=INTEGER,typeHandler=example.mybatis.RetryLimitTypeHandler}
            </otherwise>
        </choose>
        ORDER BY policy_id
    </select>
</mapper>
```

The handler is selected locally on both parameters and `resultMap`. If you register the handler by type in `Configuration`, declarations can be more concise, yet you must still verify usage sites share the same rule.

NULL in `updateRetryLimit` means actively resetting to inherit. NULL in `findByRetryLimit` means searching for rows currently inheriting. Both meanings are expressed in each method's SQL.

## 11. callSettersOnNulls and Bean Initial Values

Having the handler return `null` properly is not the end of mapping. MyBatis also has to decide whether to assign that result to the object.

Under standard settings, `callSettersOnNulls` is disabled. A setter is not necessarily invoked when the read value is `null`.

Consider a bean variant with:

```java
private RetryLimit retryLimit = RetryLimit.of(3);
```

If the handler reads SQL NULL and returns `null`, yet the setter is skipped, the property may retain `RetryLimit(3)`. The Java result no longer reflects the inherited policy in the source data.

Design directions to consider carefully:

- Keep read beans with nullable properties uninitialized to a substitute default, as in the main example.
- If the contract requires invoking setters for NULL, examine `callSettersOnNulls` and its effect on other mappers.
- Compute effective default values in a dedicated processing layer instead of mixing them into raw data state.

Configuration if chosen by the application:

```xml
<settings>
    <setting name="callSettersOnNulls" value="true"/>
</settings>
```

This setting does not allow assigning `null` to primitives. Nor does it fix a handler that already lost the distinction between SQL NULL and `0`.

## 12. Missing Row Differs from Row with NULL Column

With `findById` in the example:

```text
No matching policy_id
    → no JobPolicy result object.

Matching policy_id, retry_limit NULL
    → JobPolicy with id and tenantId, retryLimit NULL.
```

Selecting a non-NULL ID clarifies record existence. If you select only a single nullable column and return a scalar, no matching row and a matching row holding NULL can both surface as Java `null` at the call site.

If business logic needs to distinguish them, pick a result structure containing an identifier or presence info.

In a `LEFT JOIN`, do not use `retry_limit` as the sole column determining whether a child object exists when NULL is a valid policy state. An appropriate `notNullColumn` typically relies on the child record's key under that contract.

## 13. SQL May Have Transformed NULL Before the Handler Reads It

Example:

```sql
SELECT COALESCE(retry_limit, 3) AS retry_limit
FROM job_policy;
```

The handler no longer sees SQL NULL for those rows. JDBC returns `3` and `wasNull` is `false` for the result expression.

This can be a valid effective-value projection, yet it no longer retains the raw state of `retry_limit`.

Name columns and DTOs to match their meaning, such as distinguishing:

```text
configuredRetryLimit → nullable, meaning inherit
effectiveRetryLimit  → number after applying inheritance rules
```

Do not add `COALESCE` just to avoid handling NULL while expecting the mapper to still distinguish the original source. Once SQL collapses states, the handler cannot recover that information.

Similarly, an `INSERT` omitting the column to use the default and an `INSERT` passing explicit NULL are not the same operation. The main mapper always passes `retry_limit`; when the Java value is NULL, it requests storing SQL NULL, not `DEFAULT 3`.

## 14. Partial Updates Must Preserve NULL Intent

If a `PATCH` API defines:

```text
Omit retryLimit → leave unchanged
Send retryLimit NULL → reset to inherit
Send retryLimit 0 → disable retries
```

a DTO with only a nullable `RetryLimit` property may not retain enough information. You need a presence flag, a stateful patch structure, or a `Map` checked intentionally by key.

Writing:

```xml
<if test="retryLimit != null">
    retry_limit = #{retryLimit},
</if>
```

makes it impossible to assign NULL to reset to inherit. That is an issue of SQL fragment selection, not a bug in `getNullableResult` or `setNonNullParameter`.

`updateRetryLimit` in this lesson avoids ambiguity through a dedicated contract: every call requests assigning that value, including NULL. A multi-field `PATCH` method requires a fuller intent model in the upper layer.

Do not use `COALESCE(param, old_column)` if clearing back to NULL must be supported; that expression keeps the old value when the parameter is NULL, losing the reset-to-inherit intent.

## 15. Invalid Values and JDBC Errors Are Not NULL

A handler must never do:

```java
try {
    // Read and convert.
} catch (Exception ex) {
    return null;
}
```

This merges SQL NULL, invalid negative numbers, driver errors, and column-reading errors into the same inherited state.

This lesson's handler returns `null` only when JDBC confirms SQL NULL. A negative number is real data outside `RetryLimit`'s domain, so `decode` throws an error preserving the root cause.

The `CHECK` constraint in the example table blocks inserting negative numbers directly. An independent projection can illustrate read failures without modifying schema:

```sql
SELECT
    9999 AS policy_id,
    1 AS tenant_id,
    -1 AS retry_limit;
```

When mapped through `jobPolicyMap`, the handler must detect the invalid data instead of turning it into `null` or `RetryLimit(0)`.

How the service layer handles errors and rolls back transactions belongs to the transaction boundary. The handler only propagates conversion errors rather than managing the entire transaction itself.

## 16. Observing Write–Read Cycles with NULL, 0, and Positive Numbers

The snippet below assumes `SqlSessionFactory sqlSessionFactory` is configured with the mapper loaded:

```java
RetryLimit[] values = {
    null,
    RetryLimit.of(0),
    RetryLimit.of(5)
};

try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession()) {
    JobPolicyMapper mapper = session.getMapper(JobPolicyMapper.class);

    for (int i = 0; i < values.length; i++) {
        JobPolicy policy = new JobPolicy();
        policy.setId(2001L + i);
        policy.setTenantId(1L);
        policy.setRetryLimit(values[i]);

        if (mapper.insert(policy) != 1) {
            throw new IllegalStateException("Could not insert policy");
        }
    }
    session.commit();
}

try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession()) {
    JobPolicyMapper mapper = session.getMapper(JobPolicyMapper.class);
    JobPolicy inherited = mapper.findById(1L, 2001L);
    JobPolicy disabled = mapper.findById(1L, 2002L);
    JobPolicy explicit = mapper.findById(1L, 2003L);

    if (inherited == null || disabled == null || explicit == null) {
        throw new IllegalStateException("Missing practice records");
    }

    System.out.println(inherited.getRetryLimit() == null);
    System.out.println(RetryLimit.of(0).equals(disabled.getRetryLimit()));
    System.out.println(RetryLimit.of(5).equals(explicit.getRetryLimit()));
}
```

All three checks should evaluate to `true` under the contract. Reading back in a fresh session observes stored data instead of merely checking three properties sitting unchanged in the input object in memory.

With Spring Boot and MyBatis-Spring, read/write steps can be organized inside transaction-managed services. Never put session-opening or commit logic inside a handler as a substitute for that mechanism.

## 17. Cases to Verify Individually

| Case | Result to Preserve |
|---|---|
| SQL NULL on read-by-name path | Java `null` |
| SQL NULL on read-by-index path | Java `null` |
| SQL NULL from `CallableStatement` | Java `null` |
| SQL `0` | `RetryLimit(0)`, not `null` |
| Positive SQL integer | Exact declared value |
| Negative SQL integer in faulty projection | Conversion error, no silent default |
| Java `null` parameter | NULL binding with appropriate type |
| Bean with initial default value | Does not unintentionally mask SQL NULL |
| SQL with `COALESCE` | Clear distinction between raw data and effective value |
| `PATCH` omitting field | Not confused with request to set NULL |

Beyond the `decode` helper's outputs, observe that the handler is actually selected in parameter/result mappings. A correct helper alone does not prove a mapper is invoking it.

## 18. Common Pitfalls

| Symptom | What to Check |
|---|---|
| Both NULL and `0` turn into inherit | Is the handler using `raw == 0` instead of `wasNull`? |
| SQL NULL turns into `RetryLimit(0)` | Was `wasNull` forgotten or checked after another getter? |
| Handler returns `null` yet bean keeps `3` | Initial value and `callSettersOnNulls` |
| Writing NULL rejected by driver on type | Placeholder `JdbcType` and active `jdbcTypeForNull` |
| Annotation has `includeNullJdbcType` yet NULL still fails | Confusing handler registration with NULL data handling |
| Cannot reset policy back to inherit | Does dynamic SQL skip NULL parameters? |
| Finding `retry_limit` equal to NULL returns no rows | Do you need an `IS NULL` branch instead of equality? |
| Negative number turns into `null` | Overly broad catch returning `null`? |
| Thought NULL was stored yet read back `3` | Did `INSERT` omit the column/default or did `SELECT` use `COALESCE`? |
| Real policy lost in `LEFT JOIN` | Does existence check rely on nullable `retry_limit`? |

When diagnosing, trace values from Java, parameter binding, actual column, `SELECT` expression, JDBC getter, `wasNull`, and finally the object setter. NULL can be improperly collapsed at several distinct points along that path.

## 19. Practice Exercises

Using the lesson's value object, handler, and mapper:

1. Read the three sample records and reconcile inherit, retry-disabled, and explicit retry limit.
2. Analyze what happens if `wasNull` is removed and only `RetryLimit.of(raw)` is called.
3. Place a `policy_id` getter between `getInt` and `wasNull` in a separate snippet; determine which column's NULL status is being tested.
4. Write NULL, `0`, and positive integers, read back, and compare both SQL values and Java value objects.
5. Compare a bean without initializers against a bean initializing `RetryLimit(3)`, keeping `callSettersOnNulls` configuration explicit.
6. Add a projection using `COALESCE` and identify which information is no longer preserved for the handler.
7. Design a `PATCH` with presence tracking to distinguish leaving unchanged from resetting to NULL (inherit).
8. Analyze a negative value or JDBC failure and explain why it must not be converted into a valid Java `null`.

Proper NULL handling preserves absence from JDBC to the Java model and from Java back to SQL. Handlers must separate NULL from valid values, configuration must provide the right binding types, and SQL and target objects must avoid collapsing states outside the business contract.
