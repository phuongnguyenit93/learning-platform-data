# Avoiding Duplicate Statement Declarations Between XML and Annotations

MyBatis permits using XML and annotations in the same application, even within the same Mapper. What must be controlled is that every mapped statement has a unique identifier within the active `Configuration`. One method should never simultaneously receive two SQL definitions with the same ID from both XML and annotations.

This goes beyond avoiding code duplication. When two sources register the same statement, the application can fail while building `SqlSessionFactory` or initializing the corresponding configuration. The fix is to designate one owning source for the statement and remove the other definition while preserving parameters, mappings, and execution options.

## 1. Understanding the Real Identifier of a Statement

Given the Mapper interface:

```java
package com.example.users;

public interface UserMapper {
    User findById(Long id);
}
```

The identifier used for normal method binding is:

```text
com.example.users.UserMapper.findById
```

The XML side creates the exact same identifier with:

```xml
<mapper namespace="com.example.users.UserMapper">
    <select id="findById" resultType="com.example.users.User">
        SELECT id, email, status
        FROM app_user
        WHERE id = #{id}
    </select>
</mapper>
```

Keep this rule in mind:

```text
XML        : namespace + "." + id
Annotation : fully-qualified Mapper interface name + "." + method name
```

The XML file name is not part of the statement identifier. Two differently named files can still register the same identifier if they declare the same namespace and `id`.

Parameter types, parameter counts, and return types do not distinguish annotation statement IDs either. This mechanism is implemented in [MyBatis MapperAnnotationBuilder](https://mybatis.org/mybatis-3/xref/org/apache/ibatis/builder/annotation/MapperAnnotationBuilder.html). For XML, `id` must be unique within the namespace per [Mapper XML documentation](https://mybatis.org/mybatis-3/sqlmap-xml.html#select).

Uniqueness is scoped to one `Configuration`. Two `SqlSessionFactory` instances with independent configurations can share identical IDs for two different datasources; in that case, control which Mapper binds to which factory. That differs from two competing definitions inside one configuration.

## 2. Example Causing a Conflict Between XML and Annotations

Suppose `User` is a JavaBean with `id`, `email`, and `status` properties and matching getters/setters. The Mapper has an annotation SQL statement:

```java
package com.example.users;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

public interface UserMapper {
    @Select({
        "SELECT id, email, status",
        "FROM app_user",
        "WHERE id = #{id}"
    })
    User findById(@Param("id") Long id);
}
```

Yet XML still retains the old definition:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
        "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.users.UserMapper">
    <select id="findById" resultType="com.example.users.User">
        SELECT id, email, status
        FROM app_user
        WHERE id = #{id}
    </select>
</mapper>
```

Both attempt to register:

```text
com.example.users.UserMapper.findById
```

Having identical SQL in both places does not merge them into one valid declaration. Likewise, changing the annotation SQL to a different condition does not create a new statement if the method name stays the same.

The error message may include something like this within a longer exception stack:

```text
Mapped Statements collection already contains key
com.example.users.UserMapper.findById
```

Depending on version and resource-loading context, the message may also point to the two resources involved. MyBatis uses a strict registry map to catch duplicate keys; see [Configuration.StrictMap](https://mybatis.org/mybatis-3/xref/org/apache/ibatis/session/Configuration.html).

Do not expect XML to "take precedence over" annotations or a later-loaded source to "override" an earlier one. Duplicate SQL definitions are not an intentional override mechanism for selecting queries by classpath order.

## 3. First Fix: XML Owns the Statement

If the query stays in XML, the method declares only the Java contract and parameter names:

```java
package com.example.users;

import org.apache.ibatis.annotations.Param;

public interface UserMapper {
    User findById(@Param("id") Long id);
}
```

Keep `<select id="findById">` in XML and remove `@Select` from the method.

`@Param` remains useful and does not register a SQL statement. It names the argument so XML can access it as `#{id}`. Thus, having `@Param`, `@Mapper`, or Spring annotations alongside an XML Mapper does not create a statement conflict.

When XML owns the statement, declare execution options on the XML statement itself:

```xml
<select id="findById"
        resultType="com.example.users.User"
        timeout="5"
        useCache="false">
    SELECT id, email, status
    FROM app_user
    WHERE id = #{id}
</select>
```

Do not leave `@Options(timeout = 5)` on a method without a SQL annotation expecting it to add attributes onto `<select>`. XML and annotation statement configurations are not merged attribute by attribute like that.

The same rule applies when transferring settings such as generated keys, `selectKey`, result mappings, or fetch options. Place them where the statement is actually defined, rather than leaving stray annotations that look applied when they are not.

## 4. Second Fix: Annotations Own the Statement

If the query is simple and you prefer SQL right beside the method, keep `@Select` and remove only the XML element defining that statement:

```java
package com.example.users;

import org.apache.ibatis.annotations.Options;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

public interface UserMapper {
    @Select({
        "SELECT id, email, status",
        "FROM app_user",
        "WHERE id = #{id}"
    })
    @Options(timeout = 5, useCache = false)
    User findById(@Param("id") Long id);
}
```

For that same method, `<select id="findById">` no longer exists in that namespace's XML.

You do not need to delete the entire XML file if it still contains other statements, result maps, or shared configurations. The goal is removing the duplicate definition of that specific statement, not forcing the entire project onto a single format.

If after removing the XML statement the annotation query does not run, inspect Mapper registration, classpath, and configuration initialization. Never restore two duplicate SQL definitions under the same ID just to silence another error.

## 5. Validly Mixing XML and Annotations in One Mapper

A single Mapper can split ownership by method:

```java
package com.example.users;

import java.util.List;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

public interface UserMapper {
    @Select({
        "SELECT id, email, status",
        "FROM app_user",
        "WHERE id = #{id}"
    })
    User findById(@Param("id") Long id);

    List<User> search(@Param("status") String status,
                      @Param("emailPattern") String emailPattern);
}
```

XML defines only `search`:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
        "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.users.UserMapper">
    <select id="search" resultType="com.example.users.User">
        SELECT id, email, status
        FROM app_user
        <where>
            <if test="status != null">
                status = #{status}
            </if>
            <if test="emailPattern != null">
                AND email LIKE #{emailPattern}
            </if>
        </where>
        ORDER BY id
    </select>
</mapper>
```

The two statements have distinct IDs:

```text
com.example.users.UserMapper.findById  -> annotation
com.example.users.UserMapper.search    -> XML
```

This is a clean separation of responsibilities. Simple queries sit beside the method; heavily branched queries live in XML if the team finds them easier to maintain there. Each method still has exactly one SQL source.

Likewise, SQL produced by `@SelectProvider`, `@InsertProvider`, `@UpdateProvider`, or `@DeleteProvider` registers statements per method. Providers are not a loophole to keep a second XML copy under the same ID.

## 6. Using Annotation SQL with an XML resultMap Is Not a Duplicate Declaration

Splitting the SQL source from the result-mapping description is another valid combination. For example, XML contains only the result map:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
        "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.users.UserMapper">
    <resultMap id="userMap" type="com.example.users.User"
               autoMapping="false">
        <id column="user_id" property="id"/>
        <result column="email_address" property="email"/>
        <result column="account_status" property="status"/>
    </resultMap>
</mapper>
```

The annotation defines the SQL and references that mapping:

```java
@Select({
    "SELECT id AS user_id,",
    "       email AS email_address,",
    "       status AS account_status",
    "FROM app_user",
    "WHERE id = #{id}"
})
@ResultMap("com.example.users.UserMapper.userMap")
User findById(@Param("id") Long id);
```

Here there are two distinct kinds of configuration objects:

```text
Mapped statement: com.example.users.UserMapper.findById
Result map      : com.example.users.UserMapper.userMap
```

A result map is not a second query. Reusing XML result maps via `@ResultMap` is documented in [Mapper Annotations documentation](https://mybatis.org/mybatis-3/java-api.html#mapper-annotations).

For this to work, the XML holding the mapping must be loaded into the right `Configuration`. If the file sits at the same package path as the Mapper interface, MyBatis can locate the corresponding XML automatically; if stored elsewhere, configure XML loading explicitly.

Do not simultaneously declare `<resultMap id="userMap">` and `@Results(id="userMap", ...)` in the same namespace expecting them to merge. Result maps have their own registry and likewise require a single clear definition per ID.

`<sql>` fragments and `<include>` belong to XML mappers. Do not assume arbitrary XML constructs can be copied verbatim into `@Select` strings for reuse. Reusing result shapes via `@ResultMap` and reusing SQL fragments are separate mechanisms.

## 7. Why Renaming Files or Overloading Methods Does Not Solve It

### 7.1. Renaming an XML file does not change its namespace

These two resources still conflict if both declare namespace `com.example.users.UserMapper` and statement `findById`:

```text
mappers/UserMapper.xml
legacy/UserMapper-old.xml
```

Adding `-old` does not cause `mapper-locations` scanning to ignore the file. A backup copy sitting on the classpath becomes an active source of real definitions.

Arbitrarily changing the namespace is not a default fix either. Mapper proxies look up statements by interface; a different namespace breaks binding to the intended method. If a separate Mapper is genuinely needed, create clear interface and ID boundaries matching its responsibility.

### 7.2. Java method overloading does not create two statement IDs

The example below has two Java methods with different signatures:

```java
User find(Long id);
User find(String email);
```

Yet the normal statement name remains:

```text
com.example.users.UserMapper.find
```

Attaching SQL annotations to both overloads causes both to register that same ID and fail. Having one XML statement named `find` likewise cannot route two calls to two SQL queries based on Java parameter types.

Give methods distinct names:

```java
User findById(@Param("id") Long id);
User findByEmail(@Param("email") String email);
```

Clear method names also communicate query intent and prevent confusion during refactoring.

### 7.3. Same short name across two namespaces can still be valid

These two full IDs do not collide:

```text
com.example.users.UserMapper.findById
com.example.audit.AuditUserMapper.findById
```

However, a direct call using the short name `findById` can fail as ambiguous when multiple namespaces define that name in the configuration. For `SqlSession.selectOne(...)` or cross-Mapper references, use the full ID.

An "already contains key" error and an "is ambiguous" error are different issues: one is a duplicate full identifier, while the other is simply omitting the namespace during lookup.

## 8. Distinguishing Duplicate Definitions from a Resource Discovered Multiple Times

During configuration loading, MyBatis tracks loaded resources to avoid re-parsing the same resource across recognized loading paths. For instance, Mapper annotations look up same-package XML, while MyBatis-Spring can also receive XML paths through resource settings.

Therefore, do not assume that seeing two mechanisms capable of finding the same file automatically registers duplicate statements. Inspect the actual resources and statement ID in the error. Resource tracking is implemented in [MapperAnnotationBuilder](https://mybatis.org/mybatis-3/xref/org/apache/ibatis/builder/annotation/MapperAnnotationBuilder.html) and [XMLMapperBuilder](https://mybatis.org/mybatis-3/xref/org/apache/ibatis/builder/xml/XMLMapperBuilder.html).

On the other hand, two distinct XML files declaring the same ID are still competing definitions even if their SQL matches. Things to check when an error appears after moving resources:

- Both the original file and a legacy copy lie within scan paths.
- Two modules or two JARs share the same namespace and statement.
- Stale resources remain in build output directories or packaged artifacts.
- Configuration loads an unexpected XML alongside new annotation SQL.

In Spring Boot, duplicate Mapper Spring bean errors are a separate class of issue from duplicate mapped statement errors in MyBatis. Allowing bean overriding or adding `@Primary` does not resolve two SQL definitions sharing the same ID.

## 9. Intentional Exception: databaseId Variants

MyBatis supports selecting statements by `databaseId`, such as one generic definition and one tailored to a specific database engine. After variant selection, the configuration resolves the effective statement for that ID.

This is an intentional feature, not proof that arbitrary duplicate XML and annotation declarations can coexist. Never sprinkle `databaseId` randomly just to dodge collisions during SQL migration. You need configured database IDs, a variant strategy, and verification on each target database.

For applications targeting a single SQL variant, the easiest principle to maintain remains one statement source per method. Intentional variants should live consistently within that owning source.

## 10. Process for Migrating a Statement Between Formats

A safe migration preserves full behavior rather than just moving SQL text.

### Step 1: Identify the ID and active source

Record the Mapper's full name, method name, and corresponding XML statement. Check all references to that ID, such as nested selects or direct `SqlSession` calls.

In a typical Java project, search with commands like:

```powershell
rg -n 'namespace="com\.example\.users\.UserMapper"|id="findById"' src/main/resources
rg -n 'findById|@Select|@SelectProvider' src/main/java
```

Finding `id="findById"` under another namespace does not prove duplication; match both namespace and ID. Also inspect packaged artifacts and actual resource-loading settings, since source searches miss dependency JARs.

### Step 2: Transfer the entire execution contract

| Aspect | What to Preserve When Migrating |
|---|---|
| Parameters | `@Param` names, object prefixes, bind types, null handling |
| Results | `resultMap`, constructor mapping, column aliases, collections |
| Generated keys | `useGeneratedKeys`, `keyProperty`, `keyColumn`, `selectKey` |
| Performance | `timeout`, `fetchSize`, relationship strategies if any |
| Caching | `useCache`, `flushCache`, related cache namespaces |
| Dynamic SQL | Conditions, empty-list handling, null behavior |
| Database | SQL dialects, database ID, vendor-specific features |

### Step 3: Remove the old SQL source in the same change

When moving from XML to annotations, delete the old `<select>`, `<insert>`, `<update>`, or `<delete>`. When moving the opposite way, delete the SQL or provider annotation.

Keep `@Param` if XML needs those names. Check annotations that only served the old annotation statement and move needed settings into XML. Never leave half the configuration on each side expecting them to merge.

### Step 4: Build configuration and run real use cases

Verify there are no duplicates, mappings load cleanly, and calls return right data. If resources moved, run a clean build appropriate for the project so test artifacts contain no stale copies.

### Step 5: Verify references and write outcomes

For read queries, confirm columns, nulls, and relationships stay accurate. For write queries, verify affected row counts, generated keys, guard conditions, and transaction boundaries. Application startup proves only part of the contract.

## 11. Verification at Configuration and Integration Levels

A minimal configuration-initialization check can catch many dual-loaded annotation/XML errors:

```java
import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.apache.ibatis.session.Configuration;
import org.junit.jupiter.api.Test;

class UserMapperConfigurationTest {
    @Test
    void registersExpectedStatement() {
        Configuration configuration = new Configuration();

        assertDoesNotThrow(() -> configuration.addMapper(UserMapper.class));
        assertTrue(configuration.hasStatement(
                "com.example.users.UserMapper.findById"));
    }
}
```

This example assumes the required XML sits on the classpath where `addMapper` can discover it. If the application loads XML via custom Spring Boot configuration, this check does not replace full application-context initialization; an integration test using those exact resource locations is needed.

Once configuration builds successfully, inspecting the resource attached to a statement aids diagnosis:

```java
String statementId = "com.example.users.UserMapper.findById";
String resource = sqlSessionFactory.getConfiguration()
        .getMappedStatement(statementId)
        .getResource();
```

This confirms which registration source is active. It does not prove SQL is business-correct and cannot bypass duplicate errors that fail before factory creation completes.

A thorough verification suite should cover initializing Mappers with real resources, calling migrated methods, and asserting returned data or persisted changes. Mocking Mappers skips statement registration entirely and cannot detect these conflicts.

| Error Message or Symptom | Diagnostic Direction |
|---|---|
| `Mapped Statements ... already contains key` | Two sources defining the same statement ID |
| `Result Maps ... already contains key` | Two sources defining the same result map ID |
| `Invalid bound statement (not found)` | Missing statement for Mapper/method or XML not loaded |
| `... is ambiguous` | Short name missing namespace when multiple definitions match |
| Duplicate Mapper bean in Spring | Bean registration/scanning config, distinct from MyBatis statement registry |
| Starts up, but behavior changed | Parameters, mappings, SQL, or options not fully migrated |

A Mapper can combine XML and annotations effectively when ownership boundaries are clear. Identify statements by full ID, keep one SQL source per method, and reuse result maps by reference instead of duplicating definitions. That keeps manual SQL management in MyBatis consistent as the application evolves or gradually shifts between formats.