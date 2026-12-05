# Matching Commons Keywords Against What a Store Actually Implements

The keyword list in Spring Data Commons describes a shared vocabulary used when parsing repository method names. That list is not a promise that every Spring Data module can build queries for every keyword.

For example, `Regex` can be recognized by the parser as a condition type, yet a standard JPA repository does not gain derived regular-expression query support from that alone. MongoDB, by contrast, has its own regex query mechanism. Even when a store supports an operator, property types, method signatures, mappings, indexes, and key models still govern validity and runtime behavior.

Within Spring Data Commons, the skill to cultivate is reading the shared vocabulary and then cross-checking against the specific module rather than applying the full list blindly to every repository.

After this lesson, you should be able to:

- Distinguish subject keywords, condition operators, and modifiers.
- Explain why being parseable does not mean being executable.
- Cross-check keywords against the right module, version, property type, and store.
- Spot the difference between `existsBy...` and the `...Exists` suffix.
- Choose derived queries, declared queries, or repository fragments according to actual capabilities.

## 1. Four Layers to Pass Before Getting Results

A method name passes through multiple layers:

```text
Method name
       ↓
Commons recognizes structure and keywords
       ↓
Resolve properties on the domain, validate parameters
       ↓
Store module translates condition parts into a query
       ↓
Store executes, module maps results
```

Four questions can be separated:

| Layer | Question | Example Issue |
|---|---|---|
| Name syntax | Which subject and conditions is the name split into? | `Regex` is recognized as an operator |
| Domain and signature | Do properties, types, and parameters align? | Wrong property name, missing argument |
| Store module | Does the query creator implement that condition type? | Parser knows `REGEX`, yet JPA does not translate it into a derived query |
| Storage system | Is the query valid and does it meet requirements? | Missing partition key or missing required index |

Success at one layer does not prove the remaining layers succeed. Conversely, a property-path error is not evidence that the store lacks support for an operator.

## 2. Group Keywords Properly Before Cross-Checking

### 2.1. Subject Keywords

The part before `By` describes the overall intent of the method:

| Group | Examples | Intent |
|---|---|---|
| Read | `findBy...`, `readBy...`, `getBy...` | Retrieve data |
| Count | `countBy...` | Count data matching conditions |
| Existence | `existsBy...` | Check whether matching results exist |
| Delete | `deleteBy...`, `removeBy...` | Delete by conditions |
| Limit | `findFirstBy...`, `findTop10By...` | Limit results if supported by the module |
| Deduplicate | `findDistinctBy...` | Request distinctness per module capability and semantics |

The subject vocabulary also includes variants like `query`, `search`, and `stream`. Do not assume every variant shares the same capabilities for return types, streaming, or resource management across every store.

Inherited methods such as `CrudRepository.findById` also have reserved contracts targeting the identifier. Do not use the existence of a CRUD method as proof that every derived keyword is implemented by the module.

### 2.2. Condition Operators

The following keywords can be recognized by Commons in the condition part. The table lists representative forms, not every alias.

| Group | Examples in Method Name | General Intent |
|---|---|---|
| Equality/inequality | `Is`, `Equals`, `Not` | Compare values |
| Range/comparison | `Between`, `LessThan`, `GreaterThanEqual` | Conditions on ordered values |
| Time | `Before`, `After` | Before/after comparisons if supported by module and type |
| Null | `IsNull`, `IsNotNull` | Null checks |
| Set | `In`, `NotIn` | Compare against a set of values |
| String pattern | `Like`, `StartingWith`, `EndingWith`, `Containing` | String matching as defined by the module |
| Empty collection | `IsEmpty`, `IsNotEmpty` | Emptiness check in supported contexts |
| Boolean | `True`, `False` | Boolean conditions |
| Regular expression | `Regex`, `MatchesRegex` | Regex condition if supported by the store |
| Spatial | `Near`, `Within` | Geographic/spatial conditions |
| Presence | `Exists` | Check existence of property/field if implemented by module |

Do not read this table as a list "enabled out of the box" on JPA, JDBC, MongoDB, Cassandra, or Redis.

### 2.3. Conjunctions, Modifiers, and Ordering

Other elements must also be cross-checked:

- `And`, `Or`: combine condition parts.
- `IgnoreCase`, `AllIgnoreCase`: request case-handling within applicable scope.
- `OrderBy...Asc`, `OrderBy...Desc`: static ordering.
- `First`, `Top`: limits; do not automatically create a stable result order.
- `Distinct`: has no single deduplication interpretation applied uniformly to all result types.

Supporting individual operators in isolation does not guarantee every combination of them is valid. For example, equality comparison capability does not prove a store supports `Or`, and read support does not prove derived delete support.

## 3. Reading a Method Name as Independent Requirements

Consider:

```java
findTop5ByStatusAndEmailContainingIgnoreCaseOrderByCreatedAtDesc(...)
```

For this method to work properly, multiple capabilities are required:

| Component | What Is Required |
|---|---|
| `find...By` | Module supports derived read methods |
| `Top5` | Supports limiting in this form |
| `Status` | Valid, queryable `status` property |
| `And` | Combining conditions is supported |
| `EmailContaining` | Supports containment on `email`'s type |
| `IgnoreCase` | Supports case-insensitive handling |
| `OrderByCreatedAtDesc` | Supports sorting on `createdAt` |
| Return type | Fits result cardinality and execution model |

A bug can live in any row. Do not try random aliases before knowing which layer is rejecting the method.

When a name includes nested properties, path resolution is also needed, such as `Customer_Address_ZipCode`. Having the parser understand that boundary does not mean every store can join, traverse references, or filter on the corresponding layout.

## 4. The Real Contract Is the Intersection of Multiple Capabilities

You can use this checklist:

```text
A derived query works when all hold simultaneously:
  - Commons parses the name structure properly.
  - Properties and parameters are right.
  - The module implements the requested operators/modifiers.
  - The store accepts the query under current schema/mapping.
  - Results and access costs fit the use case.
```

A "supported" cell in documentation often leaves out crucial questions:

- Does the operator apply to strings, numbers, and collections alike?
- Does the parameter expect one value, two values, a boolean, or a collection?
- How are null values and empty collections interpreted?
- Does a missing field differ from a field holding null?
- Are specific indexes or keys required?
- Does support on a synchronous read repository imply support for the same return type reactively?

Therefore, cross-check **keywords**, **property types**, **signatures**, **mappings**, and **store constraints** together.

## 5. Concrete Comparison Between JPA and MongoDB

The table below illustrates major differences in standard derivation mechanisms. It is not an exhaustive list or certification across all versions, providers, and configurations.

| Requirement in Name | Spring Data JPA | Spring Data MongoDB |
|---|---|---|
| `Email`, `EmailIs`, `EmailEquals` | Equality comparison on suitable persistent property | Field value comparison via mapping |
| `EmailContaining` with string property | Substring search based on LIKE mechanism | String matching via MongoDB module mechanism |
| `EmailContainingIgnoreCase` | Supported for suitable string types | Supported; execution is not SQL LIKE |
| `EmailRegex` | Not a derived query operator implemented in standard JPA | Regex supported |
| `EmailExists(boolean)` | No corresponding derived "column presence" check contract | Can check field existence via exists condition |
| `existsByEmail(value)` | Checks whether an entity matches the condition | Checks whether a document matches the condition |
| `LocationNear`, `LocationWithin` | No corresponding spatial derivation in standard JPA | Has geospatial query mechanism with type, operator, and index constraints |

Using extensions, custom fragments, or store-specific declared queries may give an application extra capabilities. That is not evidence that the module's default derived query engine supports the same keyword.

### 5.1. "Both Supported" Does Not Mean Identical Behavior

With `ContainingIgnoreCase`, do not compare names alone:

- JPA must translate the request into an expression executed by the provider and relational database.
- MongoDB uses the module and store's string pattern-matching mechanism.
- Collation, Unicode, null values, and index usage rules can differ.
- Whether input characters are treated as literal text or patterns depends on the operator; do not swap `Containing`, `Like`, and `Regex` arbitrarily.

An application migrating stores must verify with real data examples, not merely check that methods still compile.

## 6. JPA Example: Choosing Implemented Keywords

Suppose `JpaCustomer` is a JPA entity with a `String` property `email`, with mapping and repository scanning configured.

```java
import java.util.List;

import org.springframework.data.jpa.repository.JpaRepository;

interface JpaCustomerRepository
        extends JpaRepository<JpaCustomer, Long> {

    List<JpaCustomer> findByEmailContainingIgnoreCase(String fragment);

    boolean existsByEmail(String email);
}
```

The two methods serve different purposes:

- The first finds entities whose email satisfies the substring search.
- The second checks existence of an entity matching the email comparison.

### 6.1. Parser Recognizing Regex Does Not Make JPA Implement Regex

A declaration you should not add to a standard JPA repository expecting automatic derivation:

```java
// Example not supported by standard JPA derived queries:
List<JpaCustomer> findByEmailRegex(String pattern);
```

Changing it to `findByEmailMatchesRegex(...)` does not fix the underlying issue when both aliases are parsed as condition type `REGEX`.

You can observe the parser layer in isolation using Commons, with a type used purely to describe structure:

```java
import org.springframework.data.repository.query.parser.PartTree;

class CustomerShape {
    String email;
}

PartTree tree = new PartTree(
    "findByEmailRegex",
    CustomerShape.class
);

tree.getParts().forEach(part -> {
    System.out.println(part.getProperty().toDotPath());
    // email

    System.out.println(part.getType().name());
    // REGEX
});
```

This snippet opens no connections, invokes no JPA query builder, and sends no queries to a database. It only shows that Commons recognized the path and condition type.

If you genuinely need regex with a relational database, pick a suitable solution such as a native query or a fragment leveraging the database engine's capabilities. Then re-evaluate dialect dependence, parameter binding, and performance.

### 6.2. Right Keyword with Wrong Property Type Still Fails

Suppose an entity has a persistent collection `orders` and a string `email`:

```java
// For a valid persistent collection in JPA:
List<JpaCustomer> findByOrdersIsEmpty();

// Do not interpret IsEmpty as an empty-string check on email:
List<JpaCustomer> findByEmailIsEmpty();
```

JPA supporting empty-collection checks does not mean the same operator applies to strings. If business rules want email equal to an empty string, express the appropriate comparison and distinguish it from null email.

Similarly, `Containing` on a supported collection carries collection-membership semantics, not substring search inside a text representation of the collection.

## 7. MongoDB Example: Regex and Exists Have Distinct Semantics

Suppose `MongoCustomer` is a properly mapped document where `email` is a string field:

```java
import java.util.List;

import org.springframework.data.mongodb.repository.MongoRepository;

interface MongoCustomerRepository
        extends MongoRepository<MongoCustomer, String> {

    List<MongoCustomer> findByEmailRegex(String pattern);

    List<MongoCustomer> findByEmailExists(boolean exists);

    boolean existsByEmail(String email);
}
```

### 7.1. Exists in the Subject Differs from Exists in the Condition

Compare:

```java
repository.existsByEmail("ann@example.com");
repository.findByEmailExists(true);
```

The first call asks: "Does any document have an email equal to the given value?"

The second call asks: "Which documents have the email field present?"

Example data:

```javascript
{ "_id": "c1", "email": "ann@example.com" }
{ "_id": "c2", "email": null }
{ "_id": "c3" }
```

Under MongoDB field-existence semantics:

- The field-exists condition includes both `c1` and `c2`.
- That condition excludes `c3`.
- `existsByEmail("ann@example.com")` checks for existence of a document matching the value, not existence of any email field.

Do not rewrite `findByEmailExists(true)` into `findByEmailIsNotNull()` assuming they are always equivalent. A field holding null is still an existing field.

### 7.2. Regex Is Not a Default Literal Search

When choosing `Regex`, the input has regex pattern semantics. Characters like `.`, `*`, `^`, `$` are not just literal text characters.

If the requirement is searching for user-entered literal text, decide explicitly whether regex syntax is permitted. Do not replace `Containing` with `Regex` merely because both can search strings.

Nor mechanically convert SQL LIKE syntax with `%` and `_` into regex syntax. Search behavior must be designed for the operator actually chosen.

### 7.3. Near and Within Require Valid Spatial Conditions

A module having geospatial keywords is not enough for any arbitrary method to work. Check:

- Which property stores the location and which geometry type it uses.
- Which operator is generated and which coordinate system is used.
- Distance parameters, units, and return types.
- Index requirements, especially for near operations needing an appropriate geospatial index.

There is no shortcut from "Commons lists Near" to "every repository can use Near on any field."

## 8. Cassandra: Operator Support Still Must Fit the Key Model

Cassandra clearly illustrates the gap between "a translatable operator" and "a valid query for the data layout."

Suppose a table is designed as follows:

```sql
CREATE TABLE event_by_tenant (
    tenant_id text,
    created_at timestamp,
    event_id uuid,
    description text,
    PRIMARY KEY (tenant_id, created_at, event_id)
);
```

Suppose the domain directly maps `tenantId`, `createdAt`, and `eventId` to the corresponding columns. An illustrative method in a Cassandra repository:

```java
List<TenantEvent> findByTenantIdAndCreatedAtGreaterThanEqual(
    String tenantId,
    Instant createdFrom
);
```

The intent corresponds to the CQL condition:

```sql
WHERE tenant_id = ? AND created_at >= ?
```

The bind markers above describe a CQL prepared statement, not a shared annotation string across every module.

Here, the condition supplies partition key `tenant_id` and a bound on clustering column `created_at`. If the entity uses a nested key object instead of direct properties, the method path must also match that Java model.

### 8.1. Dropping the Partition Key Is Not Just Renaming the Method

You cannot conclude that:

```java
List<TenantEvent> findByCreatedAtGreaterThanEqual(Instant createdFrom);
```

will be a valid and efficient access query like the tenant-scoped method. Same `GreaterThanEqual` keyword, yet the data access scope has changed.

If the use case requires reading by time across multiple tenants, revisit the table design, query strategy, and operational limits. Do not assume adding a filtering mechanism fixes the design.

### 8.2. And and Or Are Not Symmetric Capabilities Across Every Store

Commons knows how to split both `And` and `Or`. CQL has no general SQL-like `OR` operation, so do not assume a Cassandra method with `Or` is supported merely because an analogous JPA method works.

String operators from relational stores also do not automatically become portable string searches on Cassandra. Cross-check the module's keyword table and the access patterns Cassandra permits.

## 9. Redis: Repository Indexes Are Not All of Redis's Capabilities

A Redis server offers many data structures and commands. Spring Data's Redis repositories provide only a specific set of derived capabilities built on the module's indexing mechanism, notably indexed repositories.

Simple example:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.redis.core.RedisHash;
import org.springframework.data.redis.core.index.Indexed;

@RedisHash("customers")
class RedisCustomer {
    @Id
    String id;

    @Indexed
    String tenantId;

    @Indexed
    String email;
}
```

Repository:

```java
import java.util.List;

import org.springframework.data.repository.CrudRepository;

interface RedisCustomerRepository
        extends CrudRepository<RedisCustomer, String> {

    List<RedisCustomer> findByTenantIdAndEmail(
        String tenantId,
        String email
    );
}
```

The example assumes repository scanning and Redis infrastructure are configured, and data is written through the repository's index-maintaining mechanism.

What must be verified is not just equality and `And`, but also that both fields carry suitable indexes. Do not assume the module scans all keys automatically to compensate for missing indexes.

### 9.1. Do Not Grab GreaterThan or Regex from Commons and Apply Arbitrarily

Standard Redis repositories do not automatically provide a full range/regex query language merely because Commons recognizes those condition types. For example, a score-ranking need may fit a sorted set and custom implementation better than a `findByScoreGreaterThan(...)` method derived from equality indexes.

If you use an additional search feature in the Redis ecosystem or a custom fragment, clearly distinguish it as a different mechanism from the default repository derivation engine.

Key takeaway: **server capabilities, client/template capabilities, and derived query capabilities are three related yet distinct scopes.**

## 10. JDBC/R2DBC, Neo4j, and Elasticsearch Also Need Individual Cross-Checking

You cannot deduce a support matrix from the fact that a store has an operator in its native language.

| Module | Inference to Avoid | What Must Be Cross-Checked |
|---|---|---|
| JDBC | Database has a regex function, so derived queries must support `Regex` | Spring Data JDBC query derivation, dialect, and property types |
| R2DBC | Shares SQL with JDBC, so all keywords and return types are identical | R2DBC module, driver, query mechanism, and reactive contracts |
| Neo4j | Cypher can express a condition, so any method name will translate | Spring Data Neo4j query creator, nodes/relationships, and parameter types |
| Elasticsearch | Query DSL has many query types, so every Commons keyword works | Module keyword table, index mapping, analyzers, and actual query type |

For example, in Elasticsearch, searching an analyzed `text` field and a `keyword` field serve different purposes. Do not take a correct result on one mapping as proof for every mapping with the same property name.

In Neo4j, a path across relationships is not merely concatenating Java field names. It also depends on how the domain is mapped onto the graph and the module's derivation capabilities.

With JDBC/R2DBC, the fact that declared SQL can write a join does not prove a derived query will automatically construct that same join when traversing nested objects.

## 11. Project-Specific Verification Workflow

### Step 1: Identify the Module Actually Backing the Repository

Do not look solely at whether the interface extends `Repository` or `CrudRepository`. Know which repository factory manages that interface and which store the domain maps to.

Signals to check in a project include dependencies, repository scanning configuration, store-specific super-interfaces, and domain mapping annotations. In multi-store applications, repositories may need explicit partitioning to avoid binding to the wrong module.

### Step 2: Identify the Exact Versions in Use

Use the dependency versions resolved in the project, including when managed indirectly by a BOM. Do not pull the latest online documentation and assume it matches your application.

Distinguish at least:

- Spring Data Commons version.
- Store module version.
- Driver/provider and server versions when relevant limits apply.

A feature appearing in an enum or docs of another version does not prove it exists in your current environment.

### Step 3: Read Both Layers of Documentation

Cross-check:

1. Spring Data's general keyword list: helps understand what the parser recognizes.
2. The query methods/query creation section and keyword table of the store module for your exact version: shows what is implemented.

Also read notes on parameter types, sorting/pagination limits, and operators by data type.

If a table does not list a combination, do not assume it is supported just because its parts appear elsewhere. Look for limitations or matching examples, then verify in the exact configuration before making it an application contract.

### Step 4: Build a Table for the Methods You Actually Need

Example way to record findings, not an ecosystem-wide support matrix:

| Method/Use Case | Module | Operators to Check | Additional Constraints | Design Conclusion |
|---|---|---|---|---|
| Find email containing literal text | JPA | `Containing`, `IgnoreCase` | String property, case/index rules | Suitable derived query can be used |
| Find email by regex | JPA | `Regex` | Standard JPA derived query does not implement | Choose store-specific query or fragment if needed |
| Find documents having email field | MongoDB | `Exists` | Distinguish missing field vs. null | Use proper field-existence condition |
| Read tenant events from a timestamp | Cassandra | `And`, `GreaterThanEqual` | Partition/clustering keys | Use a table serving that access path |
| Find customer by tenant and email | Redis | Equality, `And` | Repository indexes on both fields | Ensure corresponding mappings and indexes |

For a real project, add versions and verification evidence. There is no need to build a giant matrix for operators the application does not use.

### Step 5: Verify Both Name Parsing and Runtime Behavior

At the parser layer, you can inspect `PartTree` to see paths and `Part.Type`. This checks how the name is interpreted.

At the module/store layer, verify the real method with mappings and representative data. A mocked repository returning canned data cannot test whether the query creator supports an operator.

Useful test data includes:

- A matching value and a near-miss value that must not match.
- Case differences when `IgnoreCase` is present.
- Strings with special characters when pattern matching is present.
- Nulls and missing fields if the store distinguishes them.
- Data from a different tenant or partition.
- Multiple records sharing the same sort value when limits or pagination apply.

These checks must be run in the actual project setup; reading method names in documentation cannot substitute for them.

## 12. Choosing How to Handle an Unimplemented Keyword

There is no single fix for every case.

| Cause | Appropriate Remedy |
|---|---|
| Wrong property name or boundary | Fix the path, possibly using `_` for clarity |
| Wrong parameter type or count | Fix signature to match operator contract |
| Module does not implement operator | Rephrase business condition or pick another query mechanism |
| Store forbids current access path | Revisit schema, indexes, keys, or data model |
| Query runs yet differs from desired semantics | Clarify operator, null, case, collection, and mapping |
| Combination too complex for method name | Use a query-building API or repository fragment |

### 12.1. Declared Queries Can Solve a Specific Use Case

When supported by the module, you can write a declared query via an appropriate annotation or named query. Respect its dedicated language and binding rules: JPQL/SQL, MongoDB filters, CQL, Cypher, or Query DSL are not one shared language.

Using a declared query does not add new operators to the derivation engine. It selects a different implementation path for the method.

Do not assume a module falls back automatically to a full scan or an equivalent query when encountering an unsupported keyword.

### 12.2. Fragments Fit When Specialized Capabilities Are Needed

Examples:

- Using a relational database's native regex function.
- Building a MongoDB aggregation pipeline or same-element array condition.
- Accessing a Redis sorted set by score range.
- Crafting a specialized graph or structured search query.

In these cases, a fragment keeps the specialized implementation in a controlled place instead of forcing a method name to claim a contract the store does not provide.

## 13. Do Not Turn a Shared Interface into a Fake Support Promise

Consider a base interface:

```java
import java.util.List;

import org.springframework.data.repository.NoRepositoryBean;
import org.springframework.data.repository.Repository;

@NoRepositoryBean
interface UniversalCustomerRepository<T, ID>
        extends Repository<T, ID> {

    List<T> findByEmailRegex(String pattern);
}
```

Even if every type `T` has an `email` property, the interface above forces a regex requirement onto every module inheriting from it. A MongoDB repository may fit, whereas a standard JPA repository lacks a matching derived implementation.

`@NoRepositoryBean` prevents creating a repository bean directly for the base interface; it does not make the interface's keywords portable capabilities.

If an application needs to switch stores, define a business contract at the application layer:

```java
interface CustomerLookup {
    List<CustomerSummary> searchByLiteralEmailFragment(String fragment);

    boolean hasExactEmail(String email);
}
```

This is an application API; it does not extend `Repository` and is not expected to generate queries from method names. Each implementation calls a concrete repository or client.

What must be agreed upon is the meaning of "literal fragment," case rules, null handling, and result shapes. Two implementations can use different tools while satisfying the same business examples.

If the requirement is genuinely regex, state the regex contract and its limits explicitly. Do not silently substitute substring matching when a new store does not offer equivalent capability.

## 14. Troubleshooting and Common Misleading Conclusions

| Symptom | Conclusion to Avoid | Next Check |
|---|---|---|
| `PartTree` parses cleanly | Store definitely supports it | Module's query creator |
| Property not found | Keyword must be unimplemented | Domain path and name-resolution precedence |
| Unsupported keyword error | Changing to an alias will fix it | Do aliases map to the same `Part.Type`? |
| Repository starts up cleanly | Every variant is right | Query creation timing and actual calls |
| Query runs yet misses results | Can only be bad data | Case, null, mapping, parameter types |
| Valid query runs very slowly | Keyword works so indexes don't matter | Access plan, indexes, and data volume |
| Engine has an operator | Repository automatically generates it | Scope of the module's derivation API |
| Derived delete works | Shares identical lifecycle and transactions with all bulk deletes | How the module executes delete operations |

An error from the store can be wrapped inside a repository-creation or query-creation exception. Reading the inner cause helps distinguish name syntax errors, path errors, unimplemented operators, and queries rejected by the storage system.

### 14.1. Top/First Does Not Guarantee Order Without OrderBy

Limiting result count and sorting are two separate requirements. A `Top5` method without a defined order should not be explained as "the five newest records."

To get the newest records, order by timestamp and potentially add a tie-breaker property when multiple records share the same timestamp. The module and store must support applying that ordering.

### 14.2. Distinct Does Not Automatically Pick Business Values to Deduplicate

A requirement to "count distinct customers" differs from "count distinct emails." The `Distinct` subject/modifier does not replace specifying a projection or counting expression.

Verify whether the module applies distinct on root objects, identifiers, or specific columns/values. Do not infer single-field counting semantics solely from seeing `Distinct` in the name.

### 14.3. Support Is Not a Performance Assessment

A regex or substring query may be supported by a module yet fail to use indexes the way the application expects. Functional support, result correctness, and execution cost must be evaluated separately.

## 15. Applied Exercises

### Exercise 1: Commons Recognizes, JPA Rejects

A JPA method `findByEmailRegex(String pattern)` is recognized by `PartTree` as `REGEX`. Is there a contradiction when the repository fails to create the query?

**Solution Hint:** No. Commons recognizes the shared vocabulary, while the JPA query creator implements only a subset of conditions. You must use a capability supported by the module or a specialized query implementation.

### Exercise 2: Distinguish Two Kinds of Exists

Given three documents:

```javascript
{ "_id": "1", "email": "a@example.com" }
{ "_id": "2", "email": null }
{ "_id": "3" }
```

Compare `existsByEmail("a@example.com")` with `findByEmailExists(true)`.

**Solution Hint:** The first method answers whether any document matches the email value. The second returns documents where the email field is present; under field-existence semantics, both documents `1` and `2` match. Do not equate field presence with a non-null value.

### Exercise 3: Same Keyword, Different Access Path

With table `event_by_tenant`, why doesn't a method with `TenantIdAndCreatedAtGreaterThanEqual` prove a method with only `CreatedAtGreaterThanEqual` also fits?

**Solution Hint:** The first supplies the partition key and bounds the clustering column. The second drops the partition scope. Being able to translate a comparison operator cannot fix Cassandra's access model.

### Exercise 4: Choose Keywords by Property Type

In JPA, an entity has collection `orders` and string `email`. Can you use `IsEmpty` on both to check "no data"?

**Solution Hint:** No. Checking an empty collection is a different contract from an empty string or null. Use operators matching both the property type and the business purpose.

### Exercise 5: Moving a Repository to Redis

An interface uses `findByScoreGreaterThan(...)` on an old store. Will moving to a Redis repository work automatically because Commons knows `GreaterThan`?

**Solution Hint:** No. Cross-check the indexing mechanism and actual derivation list of Redis repositories. If the use case is querying score ranges, a design using sorted sets with custom implementation may fit better.

### Exercise 6: Evaluating a Support Claim

A colleague says: "Spring Data docs list `Within`, so any repository can use it."

**Solution Hint:** Ask for the specific module and version, spatial property type, parameter types, generated operator, and index requirements. The shared list is not a per-store certification.

## 16. Key Takeaways

- The Commons keyword list is a shared vocabulary; module lists show what is implemented.
- Separate subject, condition, modifier, path, and return type when cross-checking.
- Parsing cleanly does not prove the query creator and store accept the method.
- `existsBy...` asks about matching results; `...Exists` can be a field-presence operator in supporting modules.
- Even the same keyword can differ in semantics by property type, mapping, null, case, and collection behavior.
- Cross-check the exact versions along with your project's schema/indexes/keys; do not take server capability as proof of derivation support.
- When derived queries fall short, choose declared queries, store APIs, or fragments with an explicit business contract.
