# Designing Mapper XML with Clear Parameters and Explicit resultMap

This hands-on exercise builds a mapper for managing users per tenant. The Java contract clearly names every parameter; the XML explicitly writes the SQL and maps each column to the DTO. The expected outcome is that a reader can trace a value from the Java call to the JDBC placeholder, and then from the result column to the property without guessing.

This exercise belongs to the **Integrated Practice** chapter of the **MYBATIS** module. The scope covers Mappers, dynamic SQL, `resultMap`, enum TypeHandlers, generated keys, Spring transaction integration, and contract testing. The example uses modern Java with `java.time`, Spring Boot/MyBatis-Spring, and PostgreSQL; identity mechanisms, `timestamptz`, and `LIMIT` require adjustment if using another database.

## 1. Requirements and Data Contract

Implement four operations:

1. Find one user by `tenantId` and `userId`.
2. Search a list by tenant, optional email/status, and cursor id.
3. Insert a user and receive the database-generated id.
4. Update display name and status by tenant/id.

Conventions:

- Every business query is scoped to a tenant.
- The tenant comes from the authenticated application context, never blindly trusting a value from the request body.
- Email is compared using a value normalized according to the application's business rules.
- Java status and database values share the same names: `ACTIVE`, `DISABLED`.
- Result pages are ordered by ascending id; `afterId` is the last id of the previous page.
- `limit` must be validated in the range 1 to 100 before calling the mapper.
- UPDATE in this exercise replaces two required fields; null does not mean "keep unchanged".

This contract ensures dynamic SQL only expresses genuinely optional conditions rather than guessing the meaning of inputs.

## 2. PostgreSQL Schema for the Practice Environment

```sql
CREATE TABLE app_user (
    id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id    bigint NOT NULL,
    email        varchar(320) NOT NULL,
    display_name varchar(100) NOT NULL,
    status       varchar(20) NOT NULL,
    created_at   timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_app_user_tenant_email UNIQUE (tenant_id, email),
    CONSTRAINT ck_app_user_status
        CHECK (status IN ('ACTIVE', 'DISABLED'))
);

CREATE INDEX idx_app_user_tenant_id
ON app_user (tenant_id, id);
```

The unique constraint protects email uniqueness within each tenant. It does not automatically perform case normalization; that requirement must be defined separately and applied consistently across schema and application if business rules require it.

The `(tenant_id, id)` index is a starting point for the pagination approach in this exercise, not a substitute for inspecting execution plans on real workloads. A common status-filtering query may need separate evaluation as data grows.

## 3. Result DTO with a Clear Access Contract

Enum:

```java
package com.example.user;

public enum UserStatus {
    ACTIVE,
    DISABLED
}
```

DTO:

```java
package com.example.user;

import java.time.OffsetDateTime;

public class UserRow {
    private Long id;
    private Long tenantId;
    private String email;
    private String displayName;
    private UserStatus status;
    private OffsetDateTime createdAt;

    public UserRow() {
    }

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }

    public Long getTenantId() { return tenantId; }
    public void setTenantId(Long tenantId) { this.tenantId = tenantId; }

    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }

    public String getDisplayName() { return displayName; }
    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public UserStatus getStatus() { return status; }
    public void setStatus(UserStatus status) { this.status = status; }

    public OffsetDateTime getCreatedAt() { return createdAt; }
    public void setCreatedAt(OffsetDateTime createdAt) {
        this.createdAt = createdAt;
    }
}
```

This exercise uses a bean with a no-arg constructor and explicit accessors to focus on the XML. If you replace it with an immutable type, you must design the corresponding constructor mapping rather than keeping setter mapping and assuming all object types behave identically.

`OffsetDateTime` is used per the JDBC/driver contract supporting PostgreSQL timezone-aware timestamp columns. In tests, compare instants according to the intended semantics rather than assuming the database always returns the exact offset sent by the application.

## 4. Filter Object Containing Only Search Parameters

```java
package com.example.user;

public final class UserFilter {
    private final String email;
    private final UserStatus status;
    private final Long afterId;
    private final int limit;

    public UserFilter(String email, UserStatus status,
                      Long afterId, int limit) {
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("limit must be in [1, 100]");
        }
        if (afterId != null && afterId < 0) {
            throw new IllegalArgumentException("afterId must be non-negative");
        }
        this.email = email;
        this.status = status;
        this.afterId = afterId;
        this.limit = limit;
    }

    public String getEmail() { return email; }
    public UserStatus getStatus() { return status; }
    public Long getAfterId() { return afterId; }
    public int getLimit() { return limit; }
}
```

Null in `email`, `status`, or `afterId` means no corresponding filter is applied. An empty string does not automatically mean null; the input-handling layer must normalize or reject it per the API contract.

Do not place `tenantId` inside an arbitrary request filter. It is passed separately from a trusted context so that the mandatory condition is easy to spot during mapper review.

## 5. Mapper Interface Naming Every Parameter

```java
package com.example.user;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface UserMapper {
    UserRow findById(
        @Param("tenantId") long tenantId,
        @Param("userId") long userId
    );

    List<UserRow> search(
        @Param("tenantId") long tenantId,
        @Param("filter") UserFilter filter
    );

    int insert(@Param("user") UserRow user);

    int updateProfile(
        @Param("tenantId") long tenantId,
        @Param("userId") long userId,
        @Param("displayName") String displayName,
        @Param("status") UserStatus status
    );
}
```

These names form part of the contract with the XML:

| Java | Path in XML |
| --- | --- |
| `@Param("tenantId")` | `#{tenantId}` |
| `@Param("filter") UserFilter` | `#{filter.email}`, `filter.status` in expressions |
| `@Param("user") UserRow` | `#{user.email}`, `keyProperty="user.id"` |
| `@Param("displayName")` | `#{displayName}` |

Do not rely on parameter names remaining in bytecode or on default names like `param1`. Whenever a `@Param` name changes, update all related placeholders and dynamic SQL expressions.

Do not overload methods with the same name to represent different SQL statements. A statement is bound to the namespace and method name; names like `findById`, `search`, `insert`, and `updateProfile` express responsibility more clearly.

## 6. Complete Mapper XML

Place the resource, such as `mybatis/user/UserMapper.xml`, in a configured loading location. Content:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.user.UserMapper">

  <resultMap id="userRowResult"
             type="com.example.user.UserRow"
             autoMapping="false">
    <id property="id" column="id"
        javaType="java.lang.Long" jdbcType="BIGINT"/>
    <result property="tenantId" column="tenant_id"
            javaType="java.lang.Long" jdbcType="BIGINT"/>
    <result property="email" column="email"
            javaType="java.lang.String" jdbcType="VARCHAR"/>
    <result property="displayName" column="display_name"
            javaType="java.lang.String" jdbcType="VARCHAR"/>
    <result property="status" column="status"
            javaType="com.example.user.UserStatus"
            jdbcType="VARCHAR"
            typeHandler="org.apache.ibatis.type.EnumTypeHandler"/>
    <result property="createdAt" column="created_at"
            javaType="java.time.OffsetDateTime"
            jdbcType="TIMESTAMP_WITH_TIMEZONE"/>
  </resultMap>

  <sql id="userColumns">
    u.id, u.tenant_id, u.email, u.display_name, u.status, u.created_at
  </sql>

  <select id="findById" resultMap="userRowResult">
    SELECT <include refid="userColumns"/>
    FROM app_user u
    WHERE u.tenant_id = #{tenantId,jdbcType=BIGINT}
      AND u.id = #{userId,jdbcType=BIGINT}
  </select>

  <select id="search" resultMap="userRowResult">
    SELECT <include refid="userColumns"/>
    FROM app_user u
    <where>
      u.tenant_id = #{tenantId,jdbcType=BIGINT}
      <if test="filter.email != null">
        AND u.email = #{filter.email,jdbcType=VARCHAR}
      </if>
      <if test="filter.status != null">
        AND u.status = #{filter.status,
          javaType=com.example.user.UserStatus,
          jdbcType=VARCHAR,
          typeHandler=org.apache.ibatis.type.EnumTypeHandler}
      </if>
      <if test="filter.afterId != null">
        AND u.id &gt; #{filter.afterId,jdbcType=BIGINT}
      </if>
    </where>
    ORDER BY u.id ASC
    LIMIT #{filter.limit,jdbcType=INTEGER}
  </select>

  <insert id="insert"
          useGeneratedKeys="true"
          keyProperty="user.id"
          keyColumn="id">
    INSERT INTO app_user (tenant_id, email, display_name, status)
    VALUES (
      #{user.tenantId,jdbcType=BIGINT},
      #{user.email,jdbcType=VARCHAR},
      #{user.displayName,jdbcType=VARCHAR},
      #{user.status,
        javaType=com.example.user.UserStatus,
        jdbcType=VARCHAR,
        typeHandler=org.apache.ibatis.type.EnumTypeHandler}
    )
  </insert>

  <update id="updateProfile">
    UPDATE app_user
    SET display_name = #{displayName,jdbcType=VARCHAR},
        status = #{status,
          javaType=com.example.user.UserStatus,
          jdbcType=VARCHAR,
          typeHandler=org.apache.ibatis.type.EnumTypeHandler}
    WHERE tenant_id = #{tenantId,jdbcType=BIGINT}
      AND id = #{userId,jdbcType=BIGINT}
  </update>

</mapper>
```

Multi-line placeholders are solely for readability; the property name and mapping attributes remain a single `#{...}` expression.

### Why Design It This Way?

- The namespace matches the fully qualified interface name.
- Each statement id matches a corresponding method.
- `resultMap` describes all properties to be used.
- `autoMapping="false"` prevents this exercise from depending on global auto-mapping settings.
- The fragment contains only the column list, without trailing commas or FROM/WHERE clauses.
- The tenant condition is always present, not inside an `<if>` that could disappear.
- Values are bound with `#{...}`; there is no text substitution from input via `${...}`.
- The enum uses the name-based TypeHandler, not ordinal which breaks if enum order changes.
- The generated key explicitly specifies the target object via `user.id`.

Explicitly specifying `javaType`/`jdbcType` in the example makes the contract visible. In real projects, attributes that MyBatis reliably infers can be omitted; do not add incorrect types just to make the mapper look "more explicit".

## 7. Minimal Integration Configuration

Example resource configuration via the Spring Boot starter:

```yaml
mybatis:
  mapper-locations: classpath*:/mybatis/user/*.xml
```

Register the interface using the application's scan mechanism, for example:

```java
@Configuration
@MapperScan("com.example.user")
public class UserMyBatisConfiguration {
}
```

`Configuration` belongs to Spring and `MapperScan` belongs to MyBatis-Spring. The example assumes a suitable datasource/factory is already configured. With multiple factories, specify which factory/template the mapper belongs to per your project's configuration.

Do not simultaneously declare SQL annotations on methods already defined via XML in this exercise. That can register duplicate mapped statements.

The resource loading pattern must match the actual packaged artifact. Having a file in the source directory alone does not prove it was packaged and loaded by the factory.

## 8. Service Setting Transaction Boundaries and Validating Input

Example create operation:

```java
@Transactional
public UserRow createUser(long trustedTenantId,
                          String normalizedEmail,
                          String displayName) {
    if (trustedTenantId <= 0) {
        throw new IllegalArgumentException("tenantId must be positive");
    }
    if (normalizedEmail == null || normalizedEmail.isBlank()) {
        throw new IllegalArgumentException("email is required");
    }
    if (displayName == null || displayName.isBlank()) {
        throw new IllegalArgumentException("displayName is required");
    }

    UserRow user = new UserRow();
    user.setTenantId(trustedTenantId);
    user.setEmail(normalizedEmail);
    user.setDisplayName(displayName);
    user.setStatus(UserStatus.ACTIVE);

    int affected = userMapper.insert(user);
    if (affected != 1 || user.getId() == null) {
        throw new IllegalStateException("Insert did not satisfy its contract");
    }

    UserRow stored = userMapper.findById(trustedTenantId, user.getId());
    if (stored == null) {
        throw new IllegalStateException("Inserted user could not be read");
    }
    return stored;
}
```

The example assumes the mapper runs under a standard executor with immediate update counts, not `ExecutorType.BATCH`. In batch mode, mapper return values do not have the same meaning, and generated keys may only become available after flush depending on driver/configuration.

Only the id is configured to be populated via generated keys. Database-generated `createdAt` is not automatically populated onto the bean just because the insert succeeded; re-querying in the example ensures the full DTO is returned per the contract.

Transactions must actually be active, such as calling through a Spring proxy bean in the appropriate configuration. An annotation on an internally self-invoked method does not guarantee the advice ran.

Length, format, and normalization checks for email/name should be completed according to application requirements. The unique constraint remains the safeguard when two requests race; checking "does it already exist" before inserting does not replace the constraint.

## 9. Update: Separating Non-Existence from Invalid Data

Example service:

```java
@Transactional
public void updateProfile(long trustedTenantId,
                          long userId,
                          String displayName,
                          UserStatus status) {
    if (trustedTenantId <= 0 || userId <= 0) {
        throw new IllegalArgumentException("Invalid identity");
    }
    if (displayName == null || displayName.isBlank() || status == null) {
        throw new IllegalArgumentException("Profile values are required");
    }

    int affected = userMapper.updateProfile(
        trustedTenantId, userId, displayName, status
    );
    if (affected != 1) {
        throw new UserNotFoundException(userId);
    }
}
```

`UserNotFoundException` is an application exception you must provide. For PostgreSQL and keyed UPDATEs in this exercise, the row-count contract is tested under the active driver. With other database engines/drivers, verify update-count semantics before relying on the same condition.

A wrong tenant must not be allowed to modify the record either. The way non-existence is reported must align with policies that prevent cross-tenant data leakage.

If overwrite protection during concurrent updates is required, add a version column and optimistic locking condition. The current mapper does not provide that mechanism; a WHERE clause on id alone does not prevent lost updates.

## 10. Reading and Paginating by Contract

First page call:

```java
UserFilter firstPage = new UserFilter(
    null, UserStatus.ACTIVE, null, 20
);
List<UserRow> rows = userMapper.search(trustedTenantId, firstPage);
```

The next page uses the last id of the previous page if data was returned:

```java
Long afterId = rows.get(rows.size() - 1).getId();
UserFilter nextPage = new UserFilter(
    null, UserStatus.ACTIVE, afterId, 20
);
```

Extracting the last element only runs when the list is non-empty. Other filters and the tenant must stay consistent when moving forward.

`ORDER BY id ASC` and `id > afterId` create a clear forward-navigation scheme. It is not an API for jumping to an arbitrary page number, and it does not create a fixed snapshot across concurrent data modifications.

The service must reject `filter == null` or construct a valid default filter before calling the mapper. The XML in this exercise uses a required-filter contract and does not infer defaults when the object is absent.

## 11. Test Matrix to Execute

### Parameter Contract

- `findById` reads properly with valid tenant/id.
- Same user id with a different tenant returns no data.
- Every `@Param` name matches the XML.
- Null filter is handled before the mapper per the contract.

### Mapping

- `tenant_id` is assigned to `tenantId`.
- `display_name` is assigned to `displayName`.
- Enum reads both ACTIVE and DISABLED correctly.
- `created_at` maps the instant correctly per the TypeHandler/driver.
- Does not depend on `mapUnderscoreToCamelCase` because the result map is explicit.

### Dynamic SQL and Pagination

- With no optional filters, tenant and LIMIT remain intact.
- Email-only, status-only, afterId-only, and combined filters are all valid.
- Results increase by id with no duplicates across two pages on fixed data.
- Out-of-range limit is rejected.
- An empty page returns an empty list.

### Writes and Transactions

- Insert receives an id and re-querying retrieves createdAt.
- Duplicate email within the same tenant is rejected by the constraint.
- Same email across two tenants is handled according to the defined schema.
- Update does not alter another tenant's data.
- An error inside the transaction rolls back the proper scope.
- Invalid enum/database values are not silently converted into a default status.

Use PostgreSQL or an environment matching the exercise's schema/driver for integration tests. A substitute database with a different dialect or timestamp type may not accurately verify these contracts.

## 12. Diagnosing Issues in This Exercise

| Symptom | Where to check first |
| --- | --- |
| Mapped statement not found | Namespace, method id, scan, and mapperLocations |
| Parameter not found | `@Param` names and paths like `filter.email` |
| No getter for `user`/`filter` | Actual parameter shape vs. XML |
| Property cannot be set | `property`, DTO, column type, and TypeHandler |
| Enum cannot be read | Database value and enum names; do not switch to ordinal to mask the error |
| Insert produces no id | Key property, key column, and driver generated-key support |
| SQL fails only on one filter | Final SQL of that exact dynamic branch |
| Duplicate statement/resultMap | Duplicate mapper copies or SQL annotations overlapping XML |

When inspecting SQL, you can use `BoundSql` or scoped logging with synthetic data. DEBUG can log parameters and TRACE can log result rows; do not use real data just to verify name mapping.

## 13. Completion Criteria for the Exercise

The exercise is considered complete when:

1. Interface, namespace, and statement ids are consistent.
2. All parameters are explicitly named, without relying on compiler/MyBatis defaults.
3. Columns and properties are connected via an explicit `resultMap`.
4. Dynamic SQL preserves tenant conditions, ordering, and limits per the contract.
5. Enums, timestamps, and generated keys are verified on the target driver/database.
6. The service manages input validation, transactions, and write results.
7. Read/write, tenant, dynamic branch, and rollback cases in the matrix are tested.

Clear Mapper XML design creates three independently reviewable contracts: what Java passes, what SQL executes, and where results map. When those three contracts align, extending queries, testing, and optimizing MyBatis rest on a verifiable foundation.
