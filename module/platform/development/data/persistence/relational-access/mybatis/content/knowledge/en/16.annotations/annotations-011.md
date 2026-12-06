# Choosing XML or Annotations Based on Query Complexity

MyBatis allows declaring SQL in Mapper XML or on Java methods using annotations. Both routes go through MyBatis's statement, parameter, result-mapping, and executor pipeline. Choosing where SQL lives primarily affects readability, maintainability, and testability; it does not make a query execute faster on its own.

A primary-key lookup is usually easy to read right on the interface. A search query with many dynamic conditions, multiple JOINs, and nested result structures often needs dedicated space so readers can see the full contract clearly. The goal is choosing the representation matching actual complexity rather than forcing every statement in a project into a single format.

## 1. Assessing Three Dimensions of Complexity

Do not just count SQL lines. A long but static query can be easier to understand than a short query full of branches and hidden rules.

| Complexity Dimension | Question to Ask | Signals to Watch For |
| --- | --- | --- |
| SQL structure | How many parts of the query interact? | Multiple JOINs, CTEs, subqueries, computed expressions |
| SQL variability | Which conditions alter the SQL shape? | Many `if`, `choose`, `foreach`, interdependent conditions |
| Result mapping | What Java structure is the ResultSet turned into? | Constructors, associations, collections, prefixes, and TypeHandlers |

Organizational complexity matters too: who typically edits SQL, what review tools are used, what conventions the module follows, and whether SQL fragments need reuse.

For instance, a ten-line SELECT reading five columns by ID may still fit annotations nicely. A six-line UPDATE with ten optional fields, two version rules, and special `null` semantics may call for XML or a more structured SQL generation mechanism.

## 2. Annotations Fit When Both SQL and Contract Are Compact

Java 17 example:

```java
public interface AccountLookupMapper {
    @Select("""
        SELECT id, email
        FROM app_account
        WHERE id = #{id}
        """)
    AccountRow findById(@Param("id") Long id);
}
```

Suppose `AccountRow` is a JavaBean with `id` and `email` properties plus matching getters and setters. The SQL is short, columns match property names, and the method immediately conveys its read intent.

Annotations are usually convenient when:

- SQL is static without heavy dynamic branching.
- Mapping rules are flat and straightforward.
- Readers want to see the method signature and SQL in one place.
- The statement does not need many shared fragments.
- Changes typically affect a single independent method.

Simple INSERT, UPDATE, or DELETE operations can also stay on the interface. Still, short SQL must have right conditions, bind parameters properly, and run inside an appropriate transaction. Annotations do not add `WHERE` clauses, optimistic locking, or commits automatically.

### Text blocks improve formatting, not complexity

Java text blocks make multi-line SQL much cleaner than `+` concatenation. They do not make a large tree of dynamic conditions simple.

If reviewers must constantly juggle Java syntax, XML syntax inside `<script>`, OGNL expressions, and SQL together, reading overhead may outweigh keeping everything in the interface.

## 3. Annotations Still Support Dynamic SQL

Do not choose XML based on the assumption that annotations can hold only static SQL. With the default XML language driver, `<script>` works:

```java
@Select("""
    <script>
    SELECT id, email
    FROM app_account
    <where>
        <if test="email != null">
            email = #{email}
        </if>
    </where>
    ORDER BY id
    </script>
    """)
List<AccountRow> search(@Param("email") String email);
```

This example uses the same dynamic SQL elements commonly seen in XML. The difference lies in storage location and presentation.

As branches grow, check whether readers can still easily answer these questions:

1. With no input conditions, what is the final SQL?
2. Can any combination produce invalid SQL?
3. Does an empty list drop a condition or emit `IN ()`?
4. Is the same branch duplicated across multiple methods?
5. Is the scope of an UPDATE or DELETE easy to verify?

Moving from annotation strings to XML does not solve those logic questions by itself, yet it can offer a clearer layout for auditing them.

## 4. XML Fits When Clear Structure and Reuse Are Needed

Mapper XML is often convenient for:

| Need | XML Mechanism or Benefit |
| --- | --- |
| Heavily branched dynamic SQL | `if`, `choose`, `where`, `set`, `trim`, `foreach` laid out in dedicated structure |
| Shared column lists or SQL snippets | `sql` and `include` |
| Complex result mapping | `resultMap`, constructors, associations, collections, and related attributes |
| Extending a result map | `extends` |
| Per-map auto-mapping control | `autoMapping` on `resultMap` |
| Long SQL needing separate review | SQL and metadata separated from Java signatures |

XML carries its own costs: extra resource files to package, statement names must stay synced with methods, Java refactoring tools do not guarantee all namespaces and properties in XML update accurately, and many errors surface only when MyBatis parses or executes the mapping.

Therefore, moving every one-line SELECT into XML may not make a module easier to read. The benefit must come from the structure you need to express, not merely changing file extensions.

## 5. Hybrid Example: Simple Read via Annotation, Search via XML

One Mapper interface can contain both annotation-based methods and XML-backed statements. There is no need to split into two mappers solely because SQL lives in different places.

The following example uses an `app_account` table with columns `id`, `email`, `display_name`, `status`, and `created_at`. Pagination uses PostgreSQL-style `LIMIT ... OFFSET ...`; adapt syntax if the target database engine requires otherwise.

### 5.1. Result object

```java
package com.example.account;

public class AccountSummary {
    private Long id;
    private String email;
    private String displayName;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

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
}
```

### 5.2. Mapper interface

```java
package com.example.account;

import java.util.List;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.ResultMap;
import org.apache.ibatis.annotations.Select;

public interface AccountSearchMapper {

    @Select("""
        SELECT id, email, display_name
        FROM app_account
        WHERE id = #{id}
        """)
    @ResultMap("summaryMap")
    AccountSummary findById(@Param("id") Long id);

    List<AccountSummary> search(
            @Param("status") String status,
            @Param("namePattern") String namePattern,
            @Param("sort") String sort,
            @Param("limit") int limit,
            @Param("offset") long offset);
}
```

`findById` keeps SQL in the annotation and references a result map in XML. `search` declares only the signature; its statement resides in XML with an ID matching the method name.

### 5.3. Mapper XML

Resource with namespace matching the interface:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
        "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.account.AccountSearchMapper">

    <resultMap id="summaryMap"
               type="com.example.account.AccountSummary"
               autoMapping="false">
        <id column="id" property="id"/>
        <result column="email" property="email"/>
        <result column="display_name" property="displayName"/>
    </resultMap>

    <sql id="summaryColumns">
        id, email, display_name
    </sql>

    <select id="search" resultMap="summaryMap">
        SELECT <include refid="summaryColumns"/>
        FROM app_account
        <where>
            <if test="status != null">
                AND status = #{status}
            </if>
            <if test="namePattern != null">
                AND display_name LIKE #{namePattern}
            </if>
        </where>
        ORDER BY
        <choose>
            <when test="sort == 'NAME'">
                display_name ASC, id ASC
            </when>
            <otherwise>
                created_at DESC, id DESC
            </otherwise>
        </choose>
        LIMIT #{limit} OFFSET #{offset}
    </select>

</mapper>
```

The design decisions are explicit:

- `<where>` inserts `WHERE` when conditions exist and strips leading `AND` when needed.
- When both filters are absent, the query returns an unfiltered page; this must be accepted API behavior.
- Data values are bound with `#{...}`.
- Sort order selects from fixed SQL snippets via `<choose>`, never interpolating user-supplied column names via `${sort}`.
- Key `id` serves as a tie-breaker so pagination order stays deterministic when names or creation times match.
- `summaryMap` is shared by both the annotation statement and the XML statement.

The service should check that `limit` stays within allowed bounds, `offset` is non-negative, and `sort` belongs to API-supported values. Blank strings may be normalized to absent filters per the application contract.

Here `namePattern` is a pre-built LIKE pattern such as `%An%`. If the API needs literal substring matching, handle wildcards `%`, `_` and dialect-appropriate escaping. Parameter binding protects the boundary between data and SQL syntax, but does not alter LIKE wildcard semantics.

### 5.4. Packaging XML properly

The XML can live at the matching classpath location:

```text
com/example/account/AccountSearchMapper.xml
```

MyBatis can locate the matching XML resource when the mapper is registered. Projects can also load mapper resources via configuration or `mapper-locations` in Spring Boot integration.

What must be confirmed is that the file lands in the built artifact and is loaded by the right `SqlSessionFactory`. In this example, even `findById` with annotation SQL depends on XML because it references `summaryMap` there.

Never assume an XML file existing in a source directory is guaranteed to be present at runtime.

## 6. Result Shape Can Drive the Choice More Strongly Than SQL

A ten-line JOIN returning one parent with many children must manage identities, empty child rows, duplicate aliases, and deduplication through nested mapping rules.

Conversely, a long CTE returning just three flat columns may need no complex result map at all. Thus, SQL length and mapping complexity are two independent axes.

| Result Shape | Organizational Approach to Consider |
| --- | --- |
| Flat object, clear column names | Either annotation or XML stays concise; follow module conventions |
| Multiple SELECTs sharing column renames | Named map via `@Results` and `@ResultMap`, or XML result map |
| Constructors and immutable children | Choose the format making argument completeness and instantiation timing easy to check |
| Parent-child via JOIN | Result map with explicit aliases, identity keys, and prefixes; XML is often clearer |
| Aggregate with multiple collections | Revisit query strategy itself, not just SQL storage format |

Do not reuse one complex map everywhere just to cut down declarations. If a detail map uses nested selects, reusing it on lists can cause N+1 queries. Separating flat projections from detail projections keeps behavior clearer.

For immutable collections, moving mapping to XML does not by itself resolve when a collection completes construction. Flat projections followed by application-level aggregate assembly after reading all rows may be needed, depending on MyBatis version and strategy.

## 7. XML and Annotations Create No Automatic Performance Difference

If two declarations produce the same SQL, parameters, result map, and options, there is no basis for assuming one makes the database run faster than the other.

Performance factors to check include:

- Final SQL and execution plan.
- Indexes, statistics, and rows scanned.
- Number of database round trips, especially nested selects.
- Row duplication volume from multi-collection JOINs.
- Pagination and result-limiting strategy.
- Fetch size, executor type, batching, and session lifecycle.
- Caching and transaction boundaries.

Switching between annotations and XML can change performance only if it accidentally alters options or SQL—that is an execution-configuration change, not an inherent advantage of the file extension.

For example, forgetting `@Options(useGeneratedKeys = true, ...)` when moving an INSERT to XML can break ID assignment. Dropping cache or timeout settings likewise alters behavior even when the SQL looks identical.

## 8. Migrating a Statement from Annotations to XML

Statements can be migrated one by one instead of rewriting an entire mapper at once.

### Step 1: Record the existing contract

Identify:

- Namespace and method name.
- Parameter names from `@Param`.
- Returned columns and aliases.
- Result type, result map, or constructor mapping.
- Options: timeout, fetch size, cache, statement type, generated keys.
- Behavior for empty inputs, zero rows, or multiple rows.

This is the specification to preserve during migration, not just copying the SQL string.

### Step 2: Create the XML statement with the matching method ID

For instance, `findById` can move into:

```xml
<select id="findById" resultMap="summaryMap">
    SELECT id, email, display_name
    FROM app_account
    WHERE id = #{id}
</select>
```

After migration, the interface retains only:

```java
AccountSummary findById(@Param("id") Long id);
```

### Step 3: Remove the old SQL annotation

Do not leave `@Select` on `findById` alongside `<select id="findById">` in the same namespace. Both attempt to register the same mapped statement; there is no reliable contract saying one will silently override the other as intended.

Similarly, do not declare the same result map ID in both `@Results` and XML. Pick one owner for the definition and reference it elsewhere when needed.

### Step 4: Transfer corresponding execution metadata

If a prior INSERT used generated keys, XML needs matching attributes:

```xml
<insert id="insert"
        useGeneratedKeys="true"
        keyProperty="account.id"
        keyColumn="id">
    INSERT INTO app_account (email, display_name)
    VALUES (#{account.email}, #{account.displayName})
</insert>
```

The method signature must keep its parameter name:

```java
int insert(@Param("account") NewAccountCommand account);
```

`NewAccountCommand` needs a writable `id` property along with getters for input fields. The example illustrates preserving parameter paths and generated keys; the schema must use a key-generation strategy compatible with the driver.

### Step 5: Test runtime behavior and packaged output

Initialize MyBatis with actual resources, invoke the statement, check returned data or affected row counts, and verify key options. Run in a build setup close to deployment to catch missing XML resources.

If SQL or mapping behavior also changed during migration, test both the new behavior and previously required behavior.

## 9. Watch Out for Names, Overloading, and Refactoring Tools

Mapped statements are typically identified by:

```text
<fully-qualified-interface-name>.<method-name>
```

For example:

```text
com.example.account.AccountSearchMapper.search
```

The ID is not differentiated by parameter type lists as in Java method overloading. Therefore, do not define multiple Mapper methods with the same name and different parameter lists expecting XML to host separate overloaded statements. Use intent-revealing names such as `findById`, `findByEmail`, and `searchByCriteria`.

When renaming a package or interface, update the XML namespace. When renaming a method, update the statement ID. When renaming a getter or `@Param` name, update placeholders and OGNL expressions.

Keeping annotations in Java does not mean every SQL string or property name is compiler-checked. Conversely, IDEs with solid XML support can assist navigation and some cross-checks. Refactoring safety depends on both tooling and integration tests.

## 10. When to Consider a SQL Provider

Beyond direct annotation SQL and XML, MyBatis offers provider annotations like `@SelectProvider` or `@UpdateProvider`. They allow a Java class to supply SQL.

Providers fit when SQL construction benefits from Java logic or a well-structured builder. However, they must not become a place for arbitrary string concatenation of user values. Data values still need proper bind parameters.

Putting logic inside a provider also creates another unit to test: generated SQL across input combinations, parameter names, and dialect compatibility. Do not switch to a provider solely to hide a long annotation string from the interface without making the structure clearer.

A module can use all three forms, provided there is a consistent rationale per statement group. A simple convention like "static CRUD uses annotations; dynamic search and nested mappings use XML" is usually easier to follow than ad-hoc choices.

## 11. Testing Aligned with SQL Organization Decisions

| Scenario | What to Verify |
| --- | --- |
| Simple annotation SQL | Placeholders, parameter types, and results are accurate |
| XML SQL | Namespace, statement ID, and resources load properly |
| Dynamic SQL | No filters, single filters, and key combinations produce valid SQL |
| List parameters | One element, multiple elements, and empty input behave deterministically |
| Dynamic sorting | Only allowlisted SQL snippets used, deterministic tie-breaker key |
| Nested mapping | Parent with many children, parent with zero children, unambiguous aliases |
| Format migration | Options, generated keys, and cache policies preserved |
| Transactions | Failure in a later step does not leave partial writes unexpectedly |

Mocking mappers helps test service reactions, yet never confirms MyBatis reads annotations or XML accurately. Real SQL boundaries require integration tests through real mappers.

For a multi-branched dynamic query, you do not need to test every combination mechanically. Pick combinations that alter SQL structure or risk errors, such as zero branches active, multiple branches active, empty lists, and interdependent conditions.

## 12. Practical Selection Matrix

| Scenario | Reasonable Starting Choice | Signal to Re-evaluate |
| --- | --- | --- |
| Single-row lookup by key, flat result | Annotation | Adding many variants, special mappings, or shared SQL |
| Static INSERT/UPDATE/DELETE | Annotation | Multi-field patches, complex keys, or multiple dialects |
| Long SQL, little dynamism | Follow module review convention | Hard to navigate strings or duplicated fragments |
| Search with many dynamic conditions | XML | Generation logic better served by a structured builder |
| Result map with multiple associations/collections | XML | Query producing excessive rows or N+1, needing a different read strategy |
| Multiple SELECTs sharing one mapping | Named map usable from both annotations and XML | SELECTs start returning different shapes or value domains |
| Many reusable SQL snippets | XML fragments or appropriate provider | Fragments over-generalized, final SQL hard to see |

Good choices make it easy for maintainers to see the final SQL, which parameters bind, what objects return, and how many queries actually hit the database. As queries evolve, individual statements can change format while keeping the Mapper interface and business contracts stable.