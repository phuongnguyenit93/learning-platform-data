# Sharing Column Lists with Consistent Aliases

User information can appear in many queries: reading a single account, listing accounts, or reading both the creator and approver of the same workflow ticket. If each query uses different column labels, resultMaps are hard to reuse. If two accounts are joined and both return labels `id` and `name`, data from the two roles can easily be misread.

In the **Reusable SQL** chapter of MYBATIS, a shared column list needs a clear contract for column sources, table aliases, and result labels. MyBatis lets you actively write SQL, insert fragments with include, and map results to Java objects according to that contract.

This lesson uses a user-information fragment for both standalone queries and both sides of a JOIN. SQL examples use PostgreSQL; result aliases are written in lowercase with underscores to avoid depending on how specific database engines preserve camelCase names with quotes.

## 1. Table aliases and column aliases are two different parts

In the SQL statement:

```sql
SELECT u.display_name AS user_name
FROM app_user u;
```

there are three names to distinguish:

| Component | Role |
|---|---|
| `u` | Table alias, used to identify the column source in SQL |
| `display_name` | Source column name in the table |
| `user_name` | Column label of the result set |

With the standard setting `useColumnLabel=true`, MyBatis reads by the column label provided by JDBC. Therefore, the resultMap uses:

```xml
<result property="name" column="user_name"/>
```

Changing the table alias from `u` to `account` does not require changing the label `user_name`. However, if `AS user_name` is changed to `AS display_text`, the result mapping must be reviewed.

```text
Table alias identifies where SQL gets data.
Column label identifies the data name in the JDBC result set.
Property identifies where the Java object receives the data.
```

Sharing column lists works effectively when these three roles are kept separate and consistent.

## 2. The problem with SELECT * and duplicate labels in JOINs

Suppose a ticket has a creator and an approver, both stored in `app_user`. A query without explicit labels:

```sql
SELECT creator.user_id, creator.display_name,
       approver.user_id, approver.display_name
FROM ticket t
LEFT JOIN app_user creator ON creator.user_id = t.created_by
LEFT JOIN app_user approver ON approver.user_id = t.approved_by;
```

The result set may have two columns both labeled `user_id` and two columns both labeled `display_name`.

A `column="user_id"` does not clearly express which role to read. The fact that a driver allows accessing a duplicate label does not guarantee MyBatis will pick the side business logic intends.

If `SELECT *` is used, the result list can also change when the schema adds columns and increase the number of duplicate labels.

A purposeful projection should have distinct labels:

```text
creator_id, creator_name, creator_email
approver_id, approver_name, approver_email
```

Both groups share the same user structure but have role-based namespaces.

## 3. Choosing a contract for the column fragment

There are two common scenarios:

| Scenario | Result label contract |
|---|---|
| Multiple queries each return one UserSummary | Keep the same labels `id`, `name`, `email` |
| One query contains multiple UserSummary objects by role | Add prefixes such as `creator_`, `approver_` |

You can use a fragment that takes two configuration properties:

```text
tableAlias   → alias of the SQL source
resultPrefix → prefix of the result label
```

For example:

```xml
<sql id="userSummaryColumns">
    ${tableAlias}.user_id AS ${resultPrefix}id,
    ${tableAlias}.display_name AS ${resultPrefix}name,
    ${tableAlias}.email AS ${resultPrefix}email
</sql>
```

Each include provides fixed configuration strings for these two properties. Record values to query are still bound with `#{...}` at runtime.

You do not need every fragment to accept a slew of configuration variables. The two properties here have specific responsibilities: changing the SQL source while keeping the projection structure, and naming result groups by role when needed.

## 4. Practice schema and data

```sql
CREATE TABLE app_user (
    user_id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    display_name VARCHAR(100) NOT NULL,
    email VARCHAR(200)
);

CREATE TABLE ticket (
    ticket_id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    subject VARCHAR(200) NOT NULL,
    created_by BIGINT NOT NULL,
    approved_by BIGINT,
    FOREIGN KEY (created_by) REFERENCES app_user(user_id),
    FOREIGN KEY (approved_by) REFERENCES app_user(user_id)
);

INSERT INTO app_user (user_id, tenant_id, display_name, email)
VALUES
    (101, 1, 'Nguyễn An', 'an@example.test'),
    (102, 1, 'Trần Bình', NULL),
    (201, 2, 'Người dùng tenant khác', 'other@example.test');

INSERT INTO ticket (
    ticket_id, tenant_id, subject, created_by, approved_by
)
VALUES
    (1001, 1, 'Duyệt hồ sơ', 101, 102),
    (1002, 1, 'Phiếu chưa duyệt', 101, NULL),
    (1003, 1, 'Cùng người tạo và duyệt', 101, 101);
```

The three tickets let us observe:

- Two roles with different IDs.
- An approver role that does not yet exist.
- Two roles referencing the same user.

The JOIN conditions below also enforce tenant matching between tickets and users. Explicit column aliases do not replace necessary scope or relationship conditions in SQL.

## 5. Shared Java types

### 5.1. UserSummary

```java
package example.users;

public class UserSummary {
    private Long id;
    private String name;
    private String email;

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
}
```

### 5.2. TicketView

```java
package example.tickets;

import example.users.UserSummary;

public class TicketView {
    private Long id;
    private String subject;
    private UserSummary createdBy;
    private UserSummary approvedBy;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getSubject() {
        return subject;
    }

    public void setSubject(String subject) {
        this.subject = subject;
    }

    public UserSummary getCreatedBy() {
        return createdBy;
    }

    public void setCreatedBy(UserSummary createdBy) {
        this.createdBy = createdBy;
    }

    public UserSummary getApprovedBy() {
        return approvedBy;
    }

    public void setApprovedBy(UserSummary approvedBy) {
        this.approvedBy = approvedBy;
    }
}
```

Both associations use the `UserSummary` type. The role of each object lies in the property on `TicketView` and the mapping prefix, not an inference from the original `user_id` column name.

## 6. Defining the user fragment and resultMap

### 6.1. UserReadMapper interface

```java
package example.users;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface UserReadMapper {
    UserSummary findById(
        @Param("tenantId") Long tenantId,
        @Param("userId") Long userId
    );

    List<UserSummary> findAll(@Param("tenantId") Long tenantId);
}
```

### 6.2. XML

```xml
<mapper namespace="example.users.UserReadMapper">
    <resultMap id="userSummaryMap"
               type="example.users.UserSummary"
               autoMapping="false">
        <id property="id" column="id"/>
        <result property="name" column="name"/>
        <result property="email" column="email"/>
    </resultMap>

    <sql id="userSummaryColumns">
        ${tableAlias}.user_id AS ${resultPrefix}id,
        ${tableAlias}.display_name AS ${resultPrefix}name,
        ${tableAlias}.email AS ${resultPrefix}email
    </sql>

    <select id="findById" resultMap="userSummaryMap">
        SELECT
        <include refid="userSummaryColumns">
            <property name="tableAlias" value="u"/>
            <property name="resultPrefix" value=""/>
        </include>
        FROM app_user u
        WHERE u.tenant_id = #{tenantId}
          AND u.user_id = #{userId}
    </select>

    <select id="findAll" resultMap="userSummaryMap">
        SELECT
        <include refid="userSummaryColumns">
            <property name="tableAlias" value="account"/>
            <property name="resultPrefix" value=""/>
        </include>
        FROM app_user account
        WHERE account.tenant_id = #{tenantId}
        ORDER BY account.user_id
    </select>
</mapper>
```

The two statements use different source aliases, yet both return the labels:

```text
id, name, email
```

Hence, both can use the unprefixed `userSummaryMap`. The source alias is substituted according to each caller, while the result labels maintain the same contract.

An empty `resultPrefix` is an intentional configuration value in standalone queries. It differs from failing to supply a property required by the fragment.

## 7. Using the same fragment twice in one JOIN

### 7.1. TicketReadMapper interface

```java
package example.tickets;

import org.apache.ibatis.annotations.Param;

public interface TicketReadMapper {
    TicketView findById(
        @Param("tenantId") Long tenantId,
        @Param("ticketId") Long ticketId
    );
}
```

### 7.2. XML mapping both roles

```xml
<mapper namespace="example.tickets.TicketReadMapper">
    <resultMap id="ticketViewMap"
               type="example.tickets.TicketView"
               autoMapping="false">
        <id property="id" column="ticket_id"/>
        <result property="subject" column="ticket_subject"/>

        <association property="createdBy"
                     resultMap="example.users.UserReadMapper.userSummaryMap"
                     columnPrefix="creator_"
                     notNullColumn="id"/>

        <association property="approvedBy"
                     resultMap="example.users.UserReadMapper.userSummaryMap"
                     columnPrefix="approver_"
                     notNullColumn="id"/>
    </resultMap>

    <select id="findById" resultMap="ticketViewMap">
        SELECT
            t.ticket_id AS ticket_id,
            t.subject AS ticket_subject,
            <include refid="example.users.UserReadMapper.userSummaryColumns">
                <property name="tableAlias" value="creator"/>
                <property name="resultPrefix" value="creator_"/>
            </include>,
            <include refid="example.users.UserReadMapper.userSummaryColumns">
                <property name="tableAlias" value="approver"/>
                <property name="resultPrefix" value="approver_"/>
            </include>
        FROM ticket t
        LEFT JOIN app_user creator
          ON creator.user_id = t.created_by
         AND creator.tenant_id = t.tenant_id
        LEFT JOIN app_user approver
          ON approver.user_id = t.approved_by
         AND approver.tenant_id = t.tenant_id
        WHERE t.tenant_id = #{tenantId}
          AND t.ticket_id = #{ticketId}
    </select>
</mapper>
```

The `<include>` elements use full names because the fragment lives in another namespace. Both XML files must be loaded into the same MyBatis configuration serving this mapper.

The fragment has no trailing comma. The statement places commas between the ticket columns, the creator group, and the approver group. Inserting a fragment does not automatically add delimiters to the SELECT list.

Each include has its own properties. Using alias `creator` in one include does not force the other to use `creator`; values are supplied at each insertion site.

## 8. The contract between resultPrefix and columnPrefix

The two attributes are related but belong to different layers:

| Attribute | Where is it? | What does it do? |
|---|---|---|
| `resultPrefix` in the example | Custom property for include | Generates SQL labels such as `creator_id` |
| `columnPrefix` | Association of resultMap | When reading, prepends prefix to column names required by the child mapping |

`resultPrefix` is not a special built-in MyBatis attribute; it is a configuration variable name defined by this lesson's fragment.

For the creator role:

```text
Fragment:
    creator.user_id AS creator_id

Child ResultMap:
    column="id"

Association:
    columnPrefix="creator_"

Column read:
    creator_ + id = creator_id
```

Complete comparison table:

| Role | Source column | Returned label | Java property |
|---|---|---|---|
| Creator | `creator.user_id` | `creator_id` | `createdBy.id` |
| Creator | `creator.display_name` | `creator_name` | `createdBy.name` |
| Creator | `creator.email` | `creator_email` | `createdBy.email` |
| Approver | `approver.user_id` | `approver_id` | `approvedBy.id` |
| Approver | `approver.display_name` | `approver_name` | `approvedBy.name` |
| Approver | `approver.email` | `approver_email` | `approvedBy.email` |

Do not change the child mapping to `column="creator_id"` while still using `columnPrefix="creator_"`. That configuration can cause the name being looked up to become `creator_creator_id`, which does not match the result set.

Similarly, `notNullColumn="id"` is evaluated with the prefix, so it checks `creator_id` or `approver_id` according to the respective association.

## 9. Absent relationships and NULL descriptive columns

For ticket `1002`, the `approved_by` column is NULL. The LEFT JOIN finds no corresponding approver, and the approver-side columns are NULL. The association has:

```xml
columnPrefix="approver_" notNullColumn="id"
```

so it uses `approver_id` as the existence indicator.

Expected result:

```text
approvedBy = null
```

For ticket `1001`, approver `102` has a NULL email, but ID and name exist. The result must still have a valid `approvedBy`, with only `approvedBy.email` being NULL.

Do not use a nullable descriptive field such as `email` to decide whether to create the association. Also do not replace ID with a non-NULL COALESCE value just for display and then use that very column as the existence indicator.

Consistent labels help the configuration recognize the right source; NULL semantics must still be preserved according to the relationship structure.

## 10. When both roles have the same ID

Ticket `1003` has the same creator and approver: user `101`.

The two associations must receive:

```text
createdBy.id = 101
approvedBy.id = 101
```

The roles are not merged merely because both columns have the same numeric value. The prefix still identifies the result group intended for each association.

Do not rely on Java reference comparison `createdBy == approvedBy` to define this contract. Whether the same instance or distinct instances representing the same user are used depends on the mapping process and result structure; what business logic should verify is each role's identifier and values.

A dataset containing only tickets with the same creator and approver can hide label-assignment bugs. You also need cases with two different IDs and names to detect reading from the wrong side of the JOIN.

## 11. Configuration properties are not runtime parameters

The fragment uses:

```xml
${tableAlias}.user_id AS ${resultPrefix}id
```

with fixed properties such as:

```xml
<property name="tableAlias" value="creator"/>
```

This is text substitution during include expansion. It generates table/column name syntax that JDBC cannot accept as an ordinary value.

Data values still use:

```xml
#{tenantId}
#{ticketId}
```

Do not write `#{tableAlias}.user_id` expecting a JDBC question mark to become a table alias. Nor is there any need to accept an arbitrary alias from a request to use this column template.

The source of the properties in the example is mapper configuration controlled by the author. Passing syntax strings from callers into text-substitution sites is a different design requiring strict validation of allowed names; it is not required for sharing projections in this lesson.

Renaming a property in the fragment requires updating all include sites. Changing the `resultPrefix` property also requires verifying `columnPrefix` in the resultMap consuming the results.

## 12. Consistent labels do not automatically reshape Java objects

If a flat DTO has properties:

```text
creatorId, creatorName, approverId, approverName
```

you can use a flat resultMap or an appropriate naming convention.

However, `TicketView` in this lesson has:

```text
createdBy: UserSummary
approvedBy: UserSummary
```

Enabling `mapUnderscoreToCamelCase` does not automatically turn the group `creator_id`, `creator_name` into a `createdBy` object with identity mapping and existence rules.

You must still declare associations matching the actual Java structure. Result aliases provide clear data sources; `resultMap` describes the target object shape.

With explicit mappings in this lesson, there is no need to rely on camelCase rules to match label `name` to property `name`, or `ticket_subject` to property `subject`.

## 13. Things to keep stable besides label names

### Data types

An `id` label should continue carrying data compatible with the `Long` property in `UserSummary`. Changing a numeric expression into a formatted string while keeping the same alias does not make the data type compatible.

### Data semantics

`name` in the projection needs the same meaning across callers. A query returning a legal name while another returns a different descriptive string requires an explicit decision on whether they share the same DTO contract.

### Column set

If a new property needs to be added, update the fragment and related mappings. If a query only needs ID and name, it can have a smaller projection instead of always loading wider data just because a shared fragment exists.

### Syntactic scope of use

A fragment containing `AS ...` fits a SELECT list. Do not copy it verbatim into an INSERT column list or an UPDATE SET clause and expect valid syntax.

Read lists, write lists, and assignments may require separate fragments even when derived from the same physical columns.

## 14. Extending with computed columns or other sources

A query can return data from a view or expression while keeping stable labels to reuse the same resultMap, provided semantics and types remain compatible.

For instance, a `name` label can be produced by an agreed-upon expression. However, clarify whether it represents a stored name or a transformed display name. Do not let a shared fragment hide special logic intended only for one screen.

If an extra ticket-specific column is needed, the statement can select that column outside the user fragment, with its own label and matching mapping. The caller must manage commas between groups.

Do not let a new computed column share a label with a column already in the fragment. Sharing fragments does not automatically detect all duplicate labels in the complete SELECT list.

## 15. Calling the mappers and verifying each role

The following snippet assumes `SqlSessionFactory sqlSessionFactory` is configured and has loaded both XML mappers:

```java
try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession()) {
    example.users.UserReadMapper users =
        session.getMapper(example.users.UserReadMapper.class);
    example.tickets.TicketReadMapper tickets =
        session.getMapper(example.tickets.TicketReadMapper.class);

    example.users.UserSummary user = users.findById(1L, 101L);
    example.tickets.TicketView first = tickets.findById(1L, 1001L);
    example.tickets.TicketView pending = tickets.findById(1L, 1002L);

    if (user == null || first == null || pending == null) {
        throw new IllegalStateException("Không tìm thấy dữ liệu mẫu");
    }

    System.out.println(user.getName());
    System.out.println(first.getCreatedBy().getId());
    System.out.println(first.getApprovedBy().getId());
    System.out.println(first.getApprovedBy().getEmail() == null);
    System.out.println(pending.getApprovedBy() == null);
}
```

Expected output:

```text
Nguyễn An
101
102
true
true
```

Verify both IDs and descriptive fields. If you only check that an association is non-NULL, a bug that assigns the creator ID to the approver can still go undetected.

Real-world application data may have other optional relationships or filters; callers must handle nulls per their contract before calling deep getters.

## 16. Inspecting metadata and final SQL when diagnosing

The ticket query result set should have the labels:

```text
ticket_id
ticket_subject
creator_id
creator_name
creator_email
approver_id
approver_name
approver_email
```

When diagnosing, compare the expanded SQL and JDBC metadata, especially `ResultSetMetaData.getColumnLabel(...)` in environments using column labels.

Source names like `creator.user_id` in the SQL statement are not what the resultMap needs to read verbatim if the query returns `AS creator_id`.

In a system with changed `useColumnLabel` or a different driver, check how metadata is exposed rather than assuming from how a database admin UI displays columns.

Consistency should be evaluated at all three layers:

| Layer | Question |
|---|---|
| SQL after include | Do source aliases exist and are labels unique per role? |
| JDBC result set | Do actual labels and types match the contract? |
| Java objects | Does each association receive the right ID, name, and email for its role? |

## 17. Common pitfalls

| Symptom | What to check |
|---|---|
| SQL reports non-existent alias | Does the `tableAlias` property match FROM/JOIN? |
| Creator and approver unintentionally get the same data | Did the two includes use the wrong source alias or prefix? |
| Association is missing properties | Does `resultPrefix` match `columnPrefix` and column names in the child mapping? |
| Column searched with duplicated prefix | Was `creator_` put in the child mapping and `columnPrefix` added on top? |
| No approver exists yet a dummy object is created | Is existence still based on the real ID, not a NULL-replacing expression? |
| NULL email drops the entire association | Is a nullable column used as `notNullColumn` instead of the ID? |
| Shared fragment updated but old resultMap gets no data | Was a label or expression type changed without updating the mapping? |
| SQL has an extra comma | Are delimiter conventions between caller and fragment aligned? |
| Standalone query works, two-role JOIN is wrong | Is there a separate result namespace for each usage? |
| Metadata changes when schema adds a column | Is `SELECT *` used instead of a stable projection? |

A shareable fragment name does not prove every call site provides the right properties and resultMap. Insertion sites are part of the contract and must be reviewed alongside the original definition.

## 18. Practice exercises

Using the lesson's schema and two mappers:

1. Read a `UserSummary` via `findById` and `findAll`; compare result labels despite different source aliases.
2. Read ticket `1001` and trace which column of creator/approver goes into which property.
3. Read ticket `1002` to distinguish no approver from an approver with NULL email in ticket `1001`.
4. Read ticket `1003` and compare both roles by ID rather than relying on Java reference equality.
5. In a separate change, mismatch `resultPrefix` and `columnPrefix`; pinpoint where the label contract breaks before making them consistent.
6. Add a new summary field, and list every place to review: schema or expression, fragment, resultMap, DTO, and callers.
7. Design an ID-and-name-only projection for a small list, explaining when a separate fragment is better than using an overly broad projection.
8. Inspect the JDBC labels of the JOIN query to spot duplicate columns or duplicated prefixes.

A well-shared column list keeps SQL sources clear and result labels stable per role. When fragments, include properties, and resultMaps all follow that contract, queries can reuse projections without making Java object data ambiguous.
