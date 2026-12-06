# Limitations of Method Overloading Sharing the Same Statement Name

## 1. The Problem: Java Distinguishes Signatures, MyBatis Looks Up Statements by Name

In the **MYBATIS** module, Java applications actively write SQL and use Mappers to map method calls to data operations. A Mapper looks like an ordinary Java interface, yet locating the corresponding SQL follows a specific rule: in standard Mapper mapping, a statement is identified by **namespace and statement name**, not by the full Java method signature.

This lesson belongs to the **Mapper** chapter and focuses on the limitations of method overloading when multiple methods share the same statement name.

Java permits:

```java
String findDisplayName(long id);
String findDisplayName(String email);
```

The compiler distinguishes both methods by parameter types. However, if both belong to `example.mybatis.AccountMapper`, they do not automatically receive two independent SQL statements just because their input types differ.

The statement name looked up by the standard rule is:

```text
example.mybatis.AccountMapper.findDisplayName
```

Therefore, separate two claims:

- Java accepts two overloaded method declarations.
- MyBatis has two independent mapped statements serving those two methods.

The first claim does not prove the second. This is a design error that can cause startup failure, runtime binding errors, or results returning without error yet violating the business contract.

## 2. Java Overloading vs. Statement Identification

### 2.1. Java Inspects Method Signatures

In Java, methods can be overloaded by varying parameter count or types. Changing only the return type does not form a valid overload.

```java
String findDisplayName(long id);
String findDisplayName(String email);
String findDisplayName(long id, long tenantId);
```

These three methods have distinct Java signatures. The compiler can pick the right overload at each call site.

### 2.2. Mapped Statements Do Not Use Parameter Type Lists as Keys

In Mapper XML:

```xml
<mapper namespace="example.mybatis.AccountMapper">
    <select id="findDisplayName" resultType="string">
        SELECT display_name
        FROM accounts
        WHERE id = #{id}
    </select>
</mapper>
```

The full identifier key is namespace plus id:

```text
example.mybatis.AccountMapper.findDisplayName
```

It does not automatically become:

```text
example.mybatis.AccountMapper.findDisplayName(long)
example.mybatis.AccountMapper.findDisplayName(String)
```

MyBatis may retain Java method metadata to handle parameters and results, but that does not turn the statement registry into an overload-dispatching SQL selector across all signatures.

| Aspect | Java | Standard MyBatis Statement |
| --- | --- | --- |
| Distinguishing methods | Name and parameter type list | Namespace and statement id |
| Role of parameter names | Does not create overloads | Used to resolve bound values per configuration |
| Role of return type | Insufficient to create overloads | Guides result retrieval and conversion |
| Consequence of duplicate names | Valid if parameters differ | Does not auto-create independent statements |

## 3. How Overload Bugs Manifest

```mermaid
flowchart TD
    A[Caller selects a Java overload] --> B[Mapper proxy receives method]
    B --> C[Locate statement by interface and method name]
    C --> D[One mapped statement is selected]
    D --> E[Prepare parameter context for invoked overload]
    E --> F[Bind against statement SQL]
    F --> G[Execute and map result]
```

The subtle trap is that Java overload resolution succeeds, while statement lookup still points to the exact same SQL definition.

One overload supplies `id`, another supplies `email`. If the shared statement only uses `#{id}`, Java picking the email overload does not cause MyBatis to switch the condition to `WHERE email = ...`.

## 4. Example 1: Two Overloads, One XML, Parameter Name Error

### 4.1. Interface Compiles Cleanly

```java
package example.mybatis;

import org.apache.ibatis.annotations.Param;

public interface AccountMapper {
    String findDisplayName(@Param("id") long id);
    String findDisplayName(@Param("email") String email);
}
```

### 4.2. Only One Statement Exists

```xml
<mapper namespace="example.mybatis.AccountMapper">
    <select id="findDisplayName" resultType="string">
        SELECT display_name
        FROM accounts
        WHERE id = #{id}
    </select>
</mapper>
```

This is Mapper XML content; in practice, place it in a valid XML resource, register it in configuration, and ensure the interface is on the classpath.

### 4.3. Call by ID

```java
String name = mapper.findDisplayName(1001L);
```

The parameter context contains `id`, matching `#{id}`. The call can run properly if connectivity and data are valid.

### 4.4. Call by Email

```java
String name = mapper.findDisplayName("an@example.test");
```

Java selects the `String`-parameter overload. However, the statement is still `AccountMapper.findDisplayName`, and the SQL still expects `#{id}`. This overload's context provides `email`, not `id`.

The outcome is typically a binding error such as `Parameter not found`, listing available parameter names depending on version/configuration. This does not mean the email is missing from the table; the SQL path was wrong before any email search could even execute.

Renaming `@Param("email")` to `@Param("id")` only makes both overloads supply the same parameter name. It does not change the SQL from primary-key lookup to email lookup.

## 5. Example 2: Two XML Statements with the Same ID Do Not Create Overloads

A common mistaken fix:

```xml
<select id="findDisplayName" parameterType="long" resultType="string">
    SELECT display_name FROM accounts WHERE id = #{id}
</select>

<select id="findDisplayName" parameterType="string" resultType="string">
    SELECT display_name FROM accounts WHERE email = #{email}
</select>
```

Two statements with the same namespace and id are not distinguished merely by `parameterType`. In standard registration, duplicate definitions can cause MyBatis to report an already-existing mapped statement while building the configuration.

`parameterType` describes the input type for parameter processing; it does not create an overload lookup table for MyBatis to pick statements by argument type.

Similarly:

- Changing `resultType` does not create two independent statements.
- Adding different `@Param` names does not change the statement key.
- Naming an id `findDisplayNameLong` while keeping the method named `findDisplayName` does not create a new automatic link.
- The `databaseId` feature separates SQL per configured database vendor, not Java overload dispatch.

Do not invent statement IDs with signature-like suffixes expecting Mappers to parse that syntax automatically. Match method names and statement IDs under clear contracts.

## 6. Example 3: Two SQL Annotations with the Same Method Name

```java
public interface AccountMapper {
    @Select("SELECT display_name FROM accounts WHERE id = #{id}")
    String findDisplayName(@Param("id") long id);

    @Select("SELECT display_name FROM accounts WHERE email = #{email}")
    String findDisplayName(@Param("email") String email);
}
```

This compiles because Java accepts overloading. When registering SQL annotations under standard rules, both definitions require statement names built from the same interface and method name.

Thus, annotations do not bypass the naming limit: registration can fail with a duplicate statement error. Failure may happen at bootstrap rather than waiting until method invocation.

Switching from XML to annotations or SQL providers should not be treated as enabling automatic overload dispatch. Providers supply dynamic SQL with their own context, but do not use that complexity to mask a Mapper contract lacking clear operation names.

## 7. Example 4: No Exception Thrown, Yet Business Conditions Are Silently Dropped

A more dangerous failure occurs when both overloads can bind into the same SQL:

```java
public interface AccountMapper {
    String findDisplayName(@Param("id") long id);

    String findDisplayName(@Param("id") long id,
                           @Param("tenantId") long tenantId);
}
```

Single SQL statement:

```xml
<select id="findDisplayName" resultType="string">
    SELECT display_name
    FROM accounts
    WHERE id = #{id}
</select>
```

Caller invokes:

```java
String name = mapper.findDisplayName(1001L, 20L);
```

The call still supplies `id`, so SQL binds and executes. However, `tenantId` never appears in the SQL. If the caller expects to read only accounts belonging to tenant 20, the current query does not enforce that condition.

| Caller Input | What Caller Expects | What SQL Actually Does |
| --- | --- | --- |
| `id=1001`, `tenantId=20` | Find account 1001 within tenant 20 | Finds account 1001 regardless of tenant |

The return value may be valid as a Java type while violating data contracts or access scope. Adding a parameter never causes MyBatis to automatically append a WHERE condition.

Tests that only verify "no exception thrown" will miss this bug. You need multi-tenant fixture data and explicit assertions that cross-tenant records are not returned.

## 8. Not Every Overload Fails Immediately

Example:

```java
String findById(@Param("id") long id);
String findById(@Param("id") Long id);
```

If only one statement `findById` exists, both calls can share that SQL because they use the same parameter name and compatible input semantics. That does not prove MyBatis created two statements or separate SQL paths for primitive vs. boxed types.

The limitation to remember is: **you cannot rely on overloading to declare two independent SQL statements under the same method name in standard mapping**. Some cases sharing a single SQL happen to run, yet they usually make APIs harder to read, harder to extend, and fragile when one overload's contract changes.

If there is truly only one lookup-by-id operation, a single method with an explicit input type is usually enough. Null handling, ID validation, and type conversion belong at an appropriate calling boundary.

## 9. Preferred Fix: Method Names Expressing Exact Criteria

For looking up by id or email within a tenant, use two independent statement names.

### 9.1. Test Schema with Clear Constraints

```sql
CREATE TABLE accounts (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    email VARCHAR(200) NOT NULL,
    display_name VARCHAR(100) NOT NULL,
    UNIQUE (tenant_id, email)
);

INSERT INTO accounts (id, tenant_id, email, display_name)
VALUES
    (1001, 10, 'an@example.test', 'Nguyễn An'),
    (2001, 20, 'an@example.test', 'Trần Bình');
```

Use an isolated test database; the script assumes the table does not yet exist. Email is unique within a tenant, not globally across the entire table.

### 9.2. Interface Without Overloaded SQL Names

```java
package example.mybatis;

import org.apache.ibatis.annotations.Param;

public interface AccountLookupMapper {
    String findDisplayNameById(
            @Param("id") long id,
            @Param("tenantId") long tenantId);

    String findDisplayNameByEmail(
            @Param("email") String email,
            @Param("tenantId") long tenantId);
}
```

### 9.3. Corresponding Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.mybatis.AccountLookupMapper">
    <select id="findDisplayNameById" resultType="string">
        SELECT display_name
        FROM accounts
        WHERE id = #{id}
          AND tenant_id = #{tenantId}
    </select>

    <select id="findDisplayNameByEmail" resultType="string">
        SELECT display_name
        FROM accounts
        WHERE email = #{email}
          AND tenant_id = #{tenantId}
    </select>
</mapper>
```

Register the XML resource using an appropriate mechanism, such as the `<mappers>` section in MyBatis configuration:

```xml
<mappers>
    <mapper resource="mapper/AccountLookupMapper.xml"/>
</mappers>
```

Place the resource on the classpath at the exact declared path. If registering the interface with XML auto-discovery instead, use the convention path matching the interface name.

The two full names are now distinct:

```text
example.mybatis.AccountLookupMapper.findDisplayNameById
example.mybatis.AccountLookupMapper.findDisplayNameByEmail
```

### 9.4. Results to Verify

| Call | Result on Sample Data |
| --- | --- |
| `findDisplayNameById(1001, 10)` | `Nguyễn An` |
| `findDisplayNameById(1001, 20)` | `null` |
| `findDisplayNameByEmail("an@example.test", 10)` | `Nguyễn An` |
| `findDisplayNameByEmail("an@example.test", 20)` | `Trần Bình` |

Tenant IDs in the application layer must come from a trusted access context and authorization rules. Tenant-filtered queries do not replace full authorization checks; here they illustrate that method contracts must be reflected in SQL.

## 10. Single-Statement Option: A Query Object with an Explicit Contract

If business logic genuinely defines one operation "look up an account by exactly one criterion," a single method with an input object can replace overloading.

### 10.1. Input Object

```java
package example.mybatis;

public final class AccountLookup {
    private final long tenantId;
    private final Long id;
    private final String email;

    private AccountLookup(long tenantId, Long id, String email) {
        if (tenantId <= 0) {
            throw new IllegalArgumentException("tenantId must be positive");
        }
        boolean hasId = id != null;
        boolean hasEmail = email != null && !email.trim().isEmpty();
        if (hasId == hasEmail) {
            throw new IllegalArgumentException(
                    "Exactly one criterion of id or email must be provided");
        }
        if (hasId && id <= 0) {
            throw new IllegalArgumentException("id must be positive");
        }
        this.tenantId = tenantId;
        this.id = id;
        this.email = hasEmail ? email : null;
    }

    public static AccountLookup byId(long tenantId, long id) {
        return new AccountLookup(tenantId, id, null);
    }

    public static AccountLookup byEmail(long tenantId, String email) {
        return new AccountLookup(tenantId, null, email);
    }

    public long getTenantId() {
        return tenantId;
    }

    public Long getId() {
        return id;
    }

    public String getEmail() {
        return email;
    }
}
```

### 10.2. One Method, One Statement

```java
String findDisplayName(@Param("query") AccountLookup query);
```

Assuming the method belongs to the corresponding Mapper namespace, SQL can use:

```xml
<select id="findDisplayName" resultType="string">
    SELECT display_name
    FROM accounts
    WHERE tenant_id = #{query.tenantId}
    <choose>
        <when test="query.id != null">
            AND id = #{query.id}
        </when>
        <otherwise>
            AND email = #{query.email}
        </otherwise>
    </choose>
</select>
```

Callers must supply a non-null query; the object's factory methods ensure exactly one valid criterion. If input arrives from deserialization or another DTO model, enforce equivalent validation at an appropriate boundary.

This approach is valid because **a single statement intentionally uses dynamic SQL**, rather than expecting MyBatis to pick among duplicate-named statements. Each SQL branch must still be tested with boundary data.

Do not dump unrelated read and write operations into one object "holding every possible field." Use this approach only when the business contract genuinely represents one unified operation.

## 11. Keeping Overloads at an Outer Java Layer

If a convenient caller API requires overloads, keep overloading in a service or facade and delegate to distinctly named Mapper methods:

```java
public final class AccountLookupService {
    private final AccountLookupMapper mapper;

    public AccountLookupService(AccountLookupMapper mapper) {
        this.mapper = mapper;
    }

    public String displayName(long id, long tenantId) {
        return mapper.findDisplayNameById(id, tenantId);
    }

    public String displayName(String email, long tenantId) {
        return mapper.findDisplayNameByEmail(email, tenantId);
    }
}
```

The service in this example only illustrates call delegation. In plain Java, the passed Mapper must remain within a valid session scope. In Spring, the Mapper must be managed properly by the integration layer. Input validation and authorization belong at appropriate application boundaries.

Java resolves overloading on the service; each branch then calls a Mapper statement with a different name. This does not require the statement registry to distinguish overload signatures.

### Default Methods as an Intentional Option

You can use `default` methods to wrap distinctly named SQL methods inside a Mapper supporting appropriate default method invocation:

```java
public interface AccountLookupMapper {
    String findDisplayNameById(
            @Param("id") long id,
            @Param("tenantId") long tenantId);

    String findDisplayNameByEmail(
            @Param("email") String email,
            @Param("tenantId") long tenantId);

    default String displayName(long id, long tenantId) {
        return findDisplayNameById(id, tenantId);
    }

    default String displayName(String email, long tenantId) {
        return findDisplayNameByEmail(email, tenantId);
    }
}
```

`@Param` imports belong to `org.apache.ibatis.annotations.Param`. The two SQL methods remain linked to the two statements declared earlier. The two `displayName` methods are Java wrappers without SQL annotations and do not need two XML statements sharing id `displayName`.

Test both wrappers on your project's MyBatis/JDK combination. Do not treat this example as a reason to put complex business rules inside Mappers; the service remains the natural place for transaction boundaries and business orchestration.

## 12. Same Name Across Two Namespaces Is Not the Same Error

Two different Mappers can both have a `findById` method:

```text
example.mybatis.CustomerMapper.findById
example.mybatis.ProductMapper.findById
```

The two full names differ thanks to their namespaces. That is not two statements sharing the same key within one namespace.

However, do not split a simple cohesive operation across multiple Mappers just to preserve overloaded names at all costs. Split Mappers according to sensible data responsibilities or application scope.

### Note on Mapper Inheritance

Child interfaces can inherit methods from parent interfaces. MyBatis has rules for looking up statements across interface hierarchies, yet those rules do not turn two identically named methods into two separate statements keyed by parameter signature.

If a child interface adds an overload sharing a name with a parent operation, inspect the entire inheritance contract, active namespace, and callers still invoking the older method. Generics or covariant return-type overrides also do not replace distinct statement names when distinct SQL is genuinely needed.

Adding `tenantId` via an overload on a child interface can leave the old unfiltered call path intact. When data access requirements change, review the exposed API rather than merely adding a new signature.

## 13. Why Certain Checks Are Insufficient

### Java Compilation Alone

Proves syntax and call-site types are valid; does not prove statements are uniquely registered with the right SQL.

### Building SqlSessionFactory Alone

Can catch certain duplicate definitions, but does not prove every method binds all inputs properly or enforces all business conditions.

### Checking hasStatement Alone

```java
boolean present = configuration.hasStatement(
        "example.mybatis.AccountMapper.findDisplayName");
```

Returning `true` only shows a statement with that name exists. It does not show two independent statements exist for two overloads and does not verify parameters across all call paths.

### Calling Only One Overload

Might pass the `id` branch while missing the `email` branch. Or both may run while one branch ignores the tenant condition.

### Mocking the Mapper Alone

Verifies service orchestration logic. It does not test the statement registry, XML, SQL annotations, or real MyBatis parameter binding.

## 14. Test Matrix for the Fixed Design

Use known test data with multiple tenants and non-existent cases:

| Case | What to Verify |
| --- | --- |
| Match both id and tenant | Returns right account |
| Matching id, wrong tenant | Does not return another tenant's account |
| Same email in two tenants | Each tenant receives only its own data |
| No matching id/email | Absence contract is preserved |
| Query with both criteria | Rejected when contract requires exactly one criterion |
| Query with no criteria | Rejected rather than broadening query |
| Invoke each default wrapper | Routes to the right distinctly named statement |
| XML/annotation startup | No duplicate statement definitions |

For methods returning a single value, verify SQL conditions and data constraints do not accidentally return multiple rows. Searching email globally when email is only unique per tenant can return multiple rows; fix the query contract rather than adding `LIMIT 1` to hide ambiguity.

When verifying actual executed SQL, control sessions and caches so observed outcomes do not come solely from local cache. When queries use dynamic SQL, test each branch and actual parameters.

## 15. Steps to Convert an Overloaded Mapper

1. List methods sharing names within the same Mapper, including inherited methods.
2. Determine whether each method truly represents the same SQL or a distinct business criterion.
3. Read the corresponding SQL definitions and rename methods to express criteria, such as `findById` and `findByEmail`.
4. Rename statement IDs to match method names; verify namespaces are accurate.
5. Update Java callers and any direct string statement ID calls.
6. Remove old duplicate or unused SQL definitions within the change scope.
7. Test all call paths, especially tenant conditions, `NULL`, missing inputs, and zero-result cases.
8. If an external overloaded API must remain, use a service/facade or explicit wrapper delegating to distinctly named statements.

When a Mapper serves multiple modules or external libraries, plan backward compatibility before removing old signatures. Do not assume refactoring one caller updated every consumer.

Renaming a Mapper method changes the contract between Java and SQL, so a small integration test is worth more than merely renaming until code compiles again.

## 16. Summary Table of Changes That Do Not Create SQL Overloads

| Change | Auto-Creates Separate SQL per Overload? | Reason |
| --- | --- | --- |
| Change Java parameter types | No | Statement key does not include that signature |
| Change parameter count | No | SQL may still target the same statement |
| Change `@Param` | No | Only changes bound value name contract |
| Change `parameterType` | No | Not an overload resolution key |
| Change `resultType` | No | Describes output, does not select statement by overload |
| Switch XML to annotations | No | Still needs non-colliding statement identifiers |
| Different method names and different IDs | Can create independent statements | Full names differ per mapping contract |
| Single query object and dynamic SQL | One statement with multiple branches | Branching is designed inside SQL, not overload registry |
| Java wrapper calling distinct SQL methods | Wrapper needs no duplicate SQL name | Java dispatches before hitting distinctly named statements |

## 17. Practice Exercises and Self-Check Questions

In an isolated test project:

1. Create two overloads like the id/email example and only one statement looking up by id.
2. Call both to observe the parameter-binding failure on the email path.
3. Switch to two separate method names and statements.
4. Add two tenants sharing the same email to test data-scope conditions.
5. Try a query object enforcing single-criterion rules or a Java wrapper if the API truly needs it.

Then answer:

- Which two identification mechanisms do Java and MyBatis use in this problem?
- Why do two `parameterType` attributes not let two `<select>` elements with the same id coexist as overloads?
- Why might adding `tenantId` to a signature fail to filter queries by tenant?
- Why does a primitive/boxed overload that runs not prove two SQL statements exist?
- How does a default wrapper method differ from an SQL-annotated method of the same name?
- Which tests catch wrong results returned without throwing exceptions?

The design principle is to give each independent SQL operation a clear name. When multiple inputs genuinely belong to one operation, use one input contract and controlled dynamic SQL. This keeps Mappers testable, maintains consistent parameters and results, and reduces confusion when scaling up to transactions, TypeHandlers, caching, or Spring Boot integration.