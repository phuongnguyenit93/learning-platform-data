# Verifying Actually Supported Keywords in Your Running Version

In **SPRING_DATA_COUCHBASE**, repository method names can express query conditions, sorting, result limits, or certain summary operations without writing SQL++ manually. However, seeing a keyword in **Spring Data Commons** documentation or a **Spring Data JPA** example is **not enough to conclude** that your running version of Spring Data Couchbase supports that keyword. Sometimes the parser accepts the method name while the Couchbase query creator cannot translate it; other times, a valid SQL++ query is generated yet returns the wrong set of documents due to mapping, `NULL`/`MISSING`, JSON types, indexes, or consistency.

This lesson belongs to the **Derived Queries** chapter and focuses on an essential operational skill: **verifying and proving which keywords are genuinely supported in the version you are running**. This is an inseparable part of building a Couchbase data access layer with document mapping, repositories, `CouchbaseTemplate`, and SQL++; bucket/scope/collection choices, indexes, TTL, CAS, transactions, and reactive APIs also affect test outcomes and guarantee boundaries.

> **Principle:** Never treat "it compiles in Java" or "there is a similar example online" as proof of support. A keyword should only be considered **verified** when it works properly across **your application's exact combination of library versions, mappings, Couchbase Server, and repository type**, backed by boundary-tested data.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Identify the exact running versions of **Spring Data Couchbase**, **Spring Data Commons**, **Spring Boot/BOM**, Couchbase SDK, and Couchbase Server.
2. Distinguish verification layers: **parser grammar**, **Couchbase query creator**, **executed SQL++**, **mapping**, **result semantics**, and **index cost**.
3. Build a verification matrix for keyword groups: basic predicates, comparisons, strings, nulls, nested paths, sorting, limits, count, exists, and delete.
4. Understand why a method may initialize cleanly yet still produce unexpected results when encountering `NULL`, `MISSING`, arrays, or mistyped data.
5. Use integration tests against a controlled Couchbase environment to confirm the keywords your application actually needs.
6. Observe generated SQL++, run queries with real parameters, and inspect `EXPLAIN` before drawing performance conclusions.
7. Test **imperative** and **reactive** repositories separately if the system uses both.
8. Recognize when to switch from derived queries to `@Query`, `CouchbaseTemplate`, or the appropriate SDK API.
9. Record version-tied evidence and re-run verification after upgrading dependencies or Couchbase Server.

## 2. A Keyword Can Be "Supported" at Multiple Different Levels

Take this method example:

```java
List<Customer> findByStatusAndLoyaltyPointsGreaterThan(
    String status, Integer threshold
);
```

The name looks valid: `status` equals a value and `loyaltyPoints` is greater than a threshold. Yet you must distinguish the following verification layers.

| Layer | Question to answer | Types of failures that can occur |
| --- | --- | --- |
| **1. Java compilation** | Are the interface, parameter types, and return type valid Java? | Compilation error; duplicate method signature. |
| **2. Name parsing** | Does Spring Data recognize `GreaterThan` and the properties properly? | `PropertyReferenceException` or repository creation error. |
| **3. Couchbase query creation** | Does Spring Data Couchbase translate the condition into suitable SQL++? | Unsupported keyword/combination; query creation error. |
| **4. Mapping and binding** | Does `loyaltyPoints` map to `loyalty_points`, with parameters bound with the right types? | SQL++ runs yet queries the wrong field or fails mapping. |
| **5. Server execution** | Is the SQL++ valid, backed by an appropriate index, and targeting the right namespace? | Query Service returns syntax, index, or permission errors. |
| **6. Result semantics** | For thresholds, null, missing, and boundary data, is the result set accurate? | Wrong boundaries, wrong ID set, missing records. |
| **7. Operations** | Is the query fast, stable, consistent, and within load budgets? | Large scan, timeout, stale reads missing recent writes. |

Passing only layers 1 or 2 **cannot be called full support**. You must verify all the way from method name to query results over representative data.

### 2.1. Spring Data Commons Is Not Synonymous with Spring Data Couchbase

**Spring Data Commons** provides shared building blocks, including method-name parsing and the `PartTree`/property-path model. **Spring Data Couchbase** decides how to use the parsed result to generate queries and execute operations on Couchbase.

Therefore:

- A suffix recognized by the parser **does not prove** the Couchbase module can translate it to SQL++.
- A keyword illustrated in JPA documentation **is not** a promise that Couchbase behaves identically.
- A working method on `CouchbaseRepository` **does not prove** the corresponding variant on `ReactiveCouchbaseRepository` shares identical return types and behavior.
- A SQL++ statement running directly in Query Workbench **does not prove** the repository generates that exact statement, including type discriminators and metadata mappings.

Conversely, do not declare a keyword "unsupported" just because it is absent from one documentation snippet: check the exact release and test in a proper environment.

## 3. First Step: Lock Down the Exact Running Versions

A Spring Boot application typically uses dependency management/BOMs, so the version in your build declaration may **differ** from the resolved artifact version on the runtime classpath. Record **resolved versions**, not just a version number from a guide.

Sample recording sheet:

| Component | Value to pin | Why you need to know it |
| --- | --- | --- |
| Spring Boot | Application version | Manages the Spring Data stack via its BOM. |
| Spring Data Couchbase | Artifact `spring-data-couchbase` and resolved version | Determines query creator and repository implementation. |
| Spring Data Commons | Artifact `spring-data-commons` and resolved version | Affects parser, shared keywords, and property paths. |
| Couchbase Java SDK | Actual artifact/version | Query options, diagnostics, DML, KV API. |
| Couchbase Server | Test cluster version and configuration | SQL++, indexes, and features must be supported by the server. |
| Repository type | `CouchbaseRepository` vs. `ReactiveCouchbaseRepository` | Can differ in API, adapters, and execution behavior. |
| Mapping configuration | Bucket, scope, collection, `@Field`, discriminator, and converters | Determines actual SQL++/JSON. |

### 3.1. How to Read the Dependency Tree

If the project uses Maven, one inspection method is viewing the application's dependency tree. Example command for **implementers running against their own project**:

```bash
./mvnw dependency:tree
```

Then locate `spring-data-couchbase`, `spring-data-commons`, `spring-boot`, and `java-client`. If filtering, use the syntax supported by your project's Maven plugin and shell environment; do not assume a single filter flag works across all versions.

If the project uses Gradle:

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight \
  --configuration runtimeClasspath \
  --dependency spring-data-couchbase
./gradlew dependencyInsight \
  --configuration runtimeClasspath \
  --dependency spring-data-commons
```

These are **example inspection commands**, not steps you must run while merely reading this guide. Actual commands can differ on Windows, by configuration name, or in multi-module builds.

**Record:** application commit, resolved artifact versions, Server version, and test date. If you later reuse a PASS result on another branch, verify the environment still shares the same key components.

### 3.2. Do Not Mix Documentation from Different Releases

An article written for an older Spring Data Couchbase version may use APIs that differ in newer releases. Even when method names stay the same, property-path translation, parameter binding, projections, or reactive support may change.

Sensible documentation workflow:

1. Open the **reference documentation for the exact resolved release** of Spring Data Couchbase.
2. Cross-check query derivation/repositories against the Spring Data common docs for the same release train.
3. Read release notes/changelogs when a keyword or return type is critical.
4. If docs do not clearly confirm a feature, **mark it unverified** rather than inferring from other modules.
5. Use integration tests as concrete proof for your own application.

## 4. Build a Keyword Verification Matrix—Not a Guaranteed List

The table below is a **list of test candidates** for common requirements. The "what to prove" column highlights what needs careful verification; **no row is guaranteed supported across every version of Spring Data Couchbase**.

| Group | Candidate method name examples | What must be proven |
| --- | --- | --- |
| Equality | `findByStatus`, `findByEmail` | Java name → JSON, parameter type, query scope. |
| Combining conditions | `findByStatusAndCity`, `findByStatusOrCity` | `And`/`Or` grouping and parameter order. |
| Comparisons | `findByLoyaltyPointsGreaterThan`, `...LessThanEqual` | `>`/`>=`/`<`/`<=` boundaries. |
| Ranges | `findByLoyaltyPointsBetween` | Both bounds, numeric type, boundary values. |
| Value sets | `findByCityIn`, `findByStatusNotIn` | Array argument, empty set, null. |
| Strings | `findByDisplayNameStartingWith`, `...Containing`, `...Like` | Wildcards, character escaping, exact field. |
| Case sensitivity | `findByDisplayNameContainingIgnoreCase` | Parser, SQL++ translation, Unicode. |
| Nulls | `findByPhoneIsNull`, `...IsNotNull` | `NULL` vs. `MISSING`; data types. |
| Nested objects | `findByAddress_City` | Property path, `@Field` at each level. |
| Fixed sorting | `findByStatusOrderByCreatedAtDesc` | `ORDER BY` on right field/direction. |
| Dynamic sorting | `findByStatus(String, Sort)` | Is the `Sort` parameter accepted and applied? |
| Limiting | `findTop3ByStatusOrderByCreatedAtDesc` | Is `LIMIT` applied server-side? |
| Pagination | `findByStatus(String, Pageable)` | `LIMIT`/`OFFSET`/sort and page metadata. |
| Counting | `countByStatus` | Counts documents accurately without loading entities. |
| Existence | `existsByEmail` | Returns accurate Boolean for 0/1/many documents. |
| Conditional delete | `deleteByStatus`, `removeByStatus` | Supported at runtime? Uses DML or per-entity delete? |
| Complex forms | `Distinct`, `Regex`, `Near`, array keywords | Use only if release docs and tests confirm support. |

**Special warning:** `deleteBy...` is a **mutating write operation** that cannot be tested casually in a shared environment. Likewise, `Regex`, `Near`, or keywords from another Spring Data module must not be added to code just because the shared parser accepts the name. Categorize by features **actually needed**, instead of trying every conceivable keyword.

### 4.1. Candidate Status Tracking Sheet

You can track verification outcomes like this:

| Status | Meaning |
| --- | --- |
| `NOT_CHECKED` | Only seen in docs or requested as a need. |
| `PARSE_ONLY` | Parser/repository startup accepted the name, not yet proven to run properly. |
| `QUERY_OK` | SQL++ executes without error on sample data. |
| `BEHAVIOR_PASS` | Boundary, mapping, and null/missing test suite returns expected results. |
| `PERFORMANCE_PASS` | Checked `EXPLAIN`, limits, and load suited to application scale. |
| `BLOCKED` | Unsupported, behavior differs from requirements, or cannot be proven. |

Never promote a candidate from `NOT_CHECKED` to `BEHAVIOR_PASS` solely because the project starts up. For delete operations, also verify **deletion scope**, mutation results, data safety, and rollback.

## 5. Sample Entity for Testing Query Derivation

Suppose the CRM stores customers in bucket `app`, scope `crm`, and collection `customers`. A document:

```json
{
  "customer_code": "C002",
  "status": "ACTIVE",
  "loyalty_points": 10,
  "display_name": "Lan Anh",
  "email": "lan@example.test",
  "address_info": {"city_name": "HANOI"}
}
```

Corresponding entity:

```java
package example.crm;

import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("crm")
@Collection("customers")
public class Customer {

    @Id
    private String id;

    @Field("customer_code")
    private String customerCode;

    @Field
    private String status;

    @Field("loyalty_points")
    private Integer loyaltyPoints;

    @Field("display_name")
    private String displayName;

    @Field
    private String email;

    @Field("address_info")
    private Address address;

    protected Customer() {
        // For Spring Data mapping.
    }

    public String getId() {
        return id;
    }

    // Business constructors and other getters/setters omitted.
}

class Address {

    @Field("city_name")
    private String city;

    protected Address() {}
}
```

All method names use **Java properties** like `loyaltyPoints`, `displayName`, and `address.city`. SQL++ and indexes reference the JSON fields `loyalty_points`, `display_name`, and `address_info.city_name`.

Inspect the exact persisted JSON documents: custom converters and null-storage policies can affect the data. Repository mapping may add metadata/type discriminators, so test fixtures inserted directly via the SDK must match the type condition generated by the query creator.

## 6. Isolate Candidate Keywords into Small Test Repositories

A candidate repository for comparison queries:

```java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface CustomerComparisonCandidateRepository
        extends CouchbaseRepository<Customer, String> {

    List<Customer> findByStatusAndLoyaltyPointsGreaterThan(
        String status, Integer points
    );

    List<Customer> findByStatusAndLoyaltyPointsBetween(
        String status, Integer lower, Integer upper
    );

    List<Customer> findByStatusAndAddress_City(
        String status, String city
    );
}
```

A candidate repository for string/limit queries:

```java
import java.util.List;

public interface CustomerTextCandidateRepository
        extends org.springframework.data.couchbase.repository.CouchbaseRepository<Customer, String> {

    List<Customer> findByDisplayNameContainingIgnoreCase(
        String text
    );

    List<Customer> findTop2ByStatusOrderByLoyaltyPointsDescCustomerCodeAsc(
        String status
    );
}
```

**These signatures are candidates under verification, not claims that Couchbase supports every keyword.** If a method is unsupported by the query creator, Spring repository initialization can fail and prevent the entire application context from starting. That is why candidate groups belong in **isolated test contexts** or toggleable test modules so one failing keyword does not break all other checks.

Do not add experimental "trial" keywords into production repositories and wait for runtime failures. Features enter production code only after being proven on the exact version combination.

## 7. Layer-by-Layer Testing: From Parser to Results

### 7.1. Testing Method-Name Syntax and Property Paths

For example, `findByStatusAndAddress_City` must traverse from `Customer.address` to `Address.city`. Writing `findByStatusAndAddressInfoCityName` after seeing JSON `address_info.city_name` causes the parser to look for the wrong property.

At the Spring Data Commons layer, `PartTree` helps inspect method-name parsing. A syntax check (if the corresponding API exists in your release) might look like:

```java
import org.springframework.data.repository.query.parser.PartTree;

PartTree parsed = new PartTree(
    "findByStatusAndLoyaltyPointsGreaterThan",
    Customer.class
);
```

**Checking the parser alone is not enough.** Successfully constructing a `PartTree` does not confirm that the Couchbase query creator handles `GreaterThan` properly, that SQL++ has an index, or that boundary results are right.

For nested paths, test both `AddressCity` and `Address_City` if the entity has both a flat `addressCity` property and nested `address.city`. Prove that the method targets the right JSON field, not merely that it parses.

### 7.2. Testing Repository Initialization

Enable **a small group of candidate methods** inside an isolated Spring test application context. Confirm the repository bean initializes cleanly. Record verbatim errors when initialization fails, including property or keyword names.

This only reaches **PARSE_ONLY or successful initialization**, not proof that the query executes properly. Some failures surface only when the method is invoked, depending on the version's query-creation strategy.

### 7.3. Executing Against Fixed Fixtures

Create a test dataset with deterministic IDs and invoke each method. Assert against **sets of IDs, or ordered lists of IDs** when the query has `OrderBy`. Never merely assert "does not throw" or "result is not null."

Sample dataset:

| ID | `status` | `loyalty_points` | `display_name` | `address_info.city_name` |
| --- | --- | ---: | --- | --- |
| `candidate::c01` | ACTIVE | 9 | An | HANOI |
| `candidate::c02` | ACTIVE | 10 | Lan Anh | HANOI |
| `candidate::c03` | ACTIVE | 11 | LAN BINH | DANANG |
| `candidate::c04` | ARCHIVED | 12 | Lan Chau | HANOI |
| `candidate::c05` | ACTIVE | `MISSING` | Lan Duong | HCM |
| `candidate::c06` | ACTIVE | `NULL` | Lân Giang | HANOI |

Note that `MISSING` in the table means the field is absent from JSON, not the string `"MISSING"`. If seeding via entity mapping blurs the null/missing distinction, write fixtures directly with the SDK using controlled JSON and metadata matching Spring Data's queries.

| Test case | Expected result |
| --- | --- |
| `findByStatusAndLoyaltyPointsGreaterThan("ACTIVE", 10)` | `{candidate::c03}` |
| `findByStatusAndLoyaltyPointsBetween("ACTIVE", 9, 11)` | `{candidate::c01, candidate::c02, candidate::c03}` |
| `findByStatusAndAddress_City("ACTIVE", "HANOI")` | `{candidate::c01, candidate::c02, candidate::c06}` |
| `findByDisplayNameContainingIgnoreCase("lan")`, if modifier is supported | `{candidate::c02, candidate::c03, candidate::c04, candidate::c05}`; does not automatically include `Lân`. |
| `findTop2ByStatusOrderByLoyaltyPointsDescCustomerCodeAsc("ACTIVE")`, with valid sort | `candidate::c03` then `candidate::c02`, provided missing/null values are not sorted ahead by backend and index ordering. |

The `Top2` case needs extra checks for `NULL`/`MISSING` handling; rather than guessing their sort order, create **a dedicated fixture set with only valid numbers** to verify `TopN`/`OrderBy`, and **another set with null/missing** to evaluate policy. Separating them shows whether a keyword itself is broken or whether data/sort behavior caused the difference.

### 7.4. Example Integration Test for Boundary Verification

The JUnit 5 skeleton below assumes the test context connects to **a dedicated test Couchbase instance**, has candidate repositories wired, and has seeded `candidate::c01`–`candidate::c06` with matching metadata. Add setup/teardown per project configuration; never run directly against production collections.

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.Set;
import java.util.stream.Collectors;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class DerivedKeywordContractTest {

    @Autowired
    CustomerComparisonCandidateRepository repository;

    @Test
    void greaterThanExcludesBoundaryAndWrongStatus() {
        Set<String> ids = repository
            .findByStatusAndLoyaltyPointsGreaterThan("ACTIVE", 10)
            .stream()
            .map(Customer::getId)
            .collect(Collectors.toSet());

        assertThat(ids).containsExactlyInAnyOrder("candidate::c03");
    }

    @Test
    void betweenIncludesBothBounds() {
        Set<String> ids = repository
            .findByStatusAndLoyaltyPointsBetween("ACTIVE", 9, 11)
            .stream()
            .map(Customer::getId)
            .collect(Collectors.toSet());

        assertThat(ids).containsExactlyInAnyOrder(
            "candidate::c01",
            "candidate::c02",
            "candidate::c03"
        );
    }
}
```

This is an **intentional test skeleton**, not a standalone runnable project. It requires appropriate test dependencies, Couchbase Server/SDK, indexes, mappings, and fixtures configured in the test environment. Configure test queries with sufficient consistency to see seeded fixtures; avoid arbitrary `Thread.sleep(...)` calls as proof that indexes are ready.

### 7.5. Proving the Query Runs Server-Side

A test checking only output values can still overlook heavy data-loading issues. For `Top3` or `Pageable`, verify that `LIMIT`/`OFFSET` is applied in SQL++ rather than fetching everything and slicing in Java.

Enable logging/tracing using **the exact configuration for your project's Spring Data Couchbase and Couchbase SDK versions** or cluster query observability tools. Logs should let you correlate methods, SQL++ statements, query options, and timings when needed.

Do not assume every version logs SQL++ automatically just by setting a logger to DEBUG. Avoid logging sensitive values such as emails, tokens, or user identifiers in real environments.

## 8. Cross-Checking Generated SQL++ Against Real Mapping

Suppose Java has:

```java
@Field("loyalty_points")
private Integer loyaltyPoints;

@Field("address_info")
private Address address;
```

and `Address.city` uses:

```java
@Field("city_name")
private String city;
```

An illustrative SQL++ statement matching the intent:

```sql
SELECT c.*
FROM `app`.`crm`.`customers` AS c
WHERE c.`status` = "ACTIVE"
  AND c.`loyalty_points` > $minPoints
  AND c.`address_info`.`city_name` = $city;
```

However, the Spring Data-generated query may add a **discriminator**, metadata for mapping ID/CAS, different aliases, and different parameter bindings. When verifying a keyword, inspect the **actual** query to confirm:

- Does the query target `app.crm.customers`?
- Does `loyaltyPoints` become `loyalty_points`?
- Does the nested property become `address_info.city_name`?
- Does a type-discriminator condition exclude manually inserted fixtures?
- Does the projection include enough metadata for entity mapping?
- Are parameters bound in the right order and JSON type?

If results are empty even when data looks right, do not jump to concluding the keyword is unsupported. The query may be hitting the wrong collection, hitting stale indexes, missing a discriminator, using a different converter, or receiving swapped comparison bounds.

## 9. Checking Edge Semantics: `NULL`, `MISSING`, and JSON Types

Couchbase JSON distinguishes:

```json
{"loyalty_points": 0}
```

```json
{"loyalty_points": null}
```

```json
{}
```

```json
{"loyalty_points": "10"}
```

Only the first document holds the number 0; the second holds JSON null; the third lacks the field; the fourth holds a **string**, not a number. The outcome of `loyalty_points > 5` must be tested under SQL++ semantics over JSON data, not inferred from the Java `Integer` property.

### 9.1. `IsNull` Does Not Automatically Mean "Missing Field"

A candidate:

```java
List<Customer> findByPhoneIsNull();
```

must be checked to see whether the generated SQL++ uses `IS NULL` or different logic. In Couchbase:

- `IS NULL`: only fields explicitly set to null.
- `IS MISSING`: field does not exist.
- `IS NOT VALUED`: combines null or missing under SQL++ semantics.

If business logic means "no phone provided," decide **whether `MISSING` must be included**. A roughly similar keyword name is no substitute for defining the exact target document set.

### 9.2. `IgnoreCase` Differs from Stripping Vietnamese Accents

If candidate `ContainingIgnoreCase` is supported, test `Lan`, `LAN`, and `lan`. Yet **case-insensitive** does not mean **accent-insensitive**: `Lan` and `Lân` remain different unless separate accent-normalization rules exist.

Inspect the SQL++ or pre-normalized search field; do not assume Spring Data Couchbase automatically applies `LOWER` or Unicode collation the way JPA or another search engine might.

### 9.3. Arrays of Objects Are Not Single Nested Objects

An `address.city` property in a nested object differs from `contacts[].value` inside an array of objects. The parser recognizing a path does not prove the query creator generates "there exists **one element** in the array satisfying all predicates."

When querying array elements, SQL++ provides constructs such as `ANY ... SATISFIES ... END`. That is usually a strong reason to move to `@Query`/`CouchbaseTemplate` instead of expecting a concatenated property-name method to convey the intent.

## 10. Separately Testing Sorting, Limiting, and Return-Type Keywords

Many bugs appear not in `WHERE`, but in how a method handles `ORDER BY`, `LIMIT`, `OFFSET`, or mapping single results vs. collections.

### 10.1. `OrderBy` and `Sort`

Candidates:

```java
List<Customer> findByStatusOrderByLoyaltyPointsDesc(String status);

List<Customer> findByStatus(
    String status,
    org.springframework.data.domain.Sort sort
);
```

Verify:

1. Does `OrderByLoyaltyPointsDesc` produce `ORDER BY loyalty_points DESC`?
2. Is `Sort.by("loyaltyPoints")` translated to the JSON field name?
3. When multiple documents tie on points, does the result need a secondary key for stability?
4. If both `OrderBy` in the method name and a `Sort` parameter are present, does their combination/precedence match requirements? **Never assume behavior** across versions.
5. Does SQL++ order `NULL`/`MISSING` differently from user expectations?

### 10.2. `First`/`Top`

Candidates:

```java
List<Customer> findTop3ByStatusOrderByLoyaltyPointsDesc(
    String status
);

java.util.Optional<Customer>
findFirstByStatusOrderByLoyaltyPointsDesc(String status);
```

Tests must prove both:

- At most **N documents** are returned.
- `LIMIT` is applied **at the Query Service**, or an equivalent execution plan with acceptable cost.

`First` without `OrderBy` only means "one selected result"—it does **not** mean "oldest" or "newest." `Top1` also cannot replace a uniqueness constraint on email or customer code.

### 10.3. `Page`, `Slice`, `List`, and `Optional`

Choose return types based on the business contract:

| Type | What to test |
| --- | --- |
| `Optional<Customer>` | Cases with 0, 1, and multiple results; multiple results must not be silently masked. |
| `List<Customer>` | Without `Top`/`Pageable`, is data actually bounded? |
| `Page<Customer>` | Page content, total count, count query, sort, and page index. |
| `Slice<Customer>` | Does your Couchbase version support this type, and does it avoid a count query? |
| `long countBy...` | Counts documents accurately, not confused with valued-field counts. |
| `boolean existsBy...` | 0 documents → false, multiple documents → true; does not replace uniqueness. |

Do not declare two methods with the same name and parameters differing only by `List<Customer>` vs. `Page<Customer>` in the same interface: Java does not overload on return type.

## 11. `deleteBy...` Operations Require a Dedicated Test Process

`deleteBy...` and `removeBy...` belong to Spring Data's general derived-query family, but **Spring Data Couchbase support and execution semantics must be verified on your exact version**.

A candidate:

```java
// Place only inside an isolated test repository.
long deleteByTenantIdAndStatus(
    String tenantId,
    String status
);
```

For delete operations, a "runs without error" test is **not enough**. You need to know:

- Does the parser accept the name and does the query creator actually generate a delete operation?
- Does it run one SQL++ `DELETE` or query-then-delete per document?
- Does the `tenantId` predicate truly isolate tenants?
- Does a `long` return type (if supported) reflect the **count of successfully deleted documents**?
- Does it apply CAS/optimistic locking or callbacks like `delete(entity)`?
- When a document is modified between lookup and deletion, how does the operation behave?
- If part of the operation fails, do outcomes, retries, and transactions match design?

### 11.1. Organizing Safe Delete Tests

1. Use a **test-only bucket/scope/collection** whose data can be deleted and recreated.
2. Seed at least two tenants, two statuses, and documents with safeguard flags.
3. Run a **dry-run count/SELECT ID** using the exact intended delete predicate.
4. Execute the delete operation only over a tightly scoped fixture set.
5. Verify each ID's existence/absence afterward via key-value, reconciling with reported mutation counts.
6. Test zero matches, multiple matches, `NULL`/`MISSING`, and write conflicts.
7. Never extrapolate those test results to a different SDK or Server version.

**Never test derived deletes directly on real customer data just to "see if the keyword is supported."**

If your version does not provide a clear derived delete mechanism, use a known guaranteed delete API, explicit SQL++ DML, or per-ID key-value deletion with CAS checks as needed. Do not force a repository to infer a risky mutation from a method name.

## 12. Inspecting Indexes and Performance After Keywords Work Correctly

A query can return right results on six fixtures while scanning huge numbers of documents in production. Especially for `Containing`, `Sort`, `Pageable`, `TopN`, and `countBy`, inspect the query plan.

Illustrative index if the real application uses a `_class` type discriminator:

```sql
CREATE INDEX ix_customer_type_status_points
ON `app`.`crm`.`customers`(
    `_class`,
    `status`,
    `loyalty_points`
);
```

A logical query to inspect:

```sql
EXPLAIN
SELECT c.*
FROM `app`.`crm`.`customers` AS c
WHERE c.`status` = "ACTIVE"
  AND c.`loyalty_points` > 10
ORDER BY c.`loyalty_points` DESC
LIMIT 3;
```

The statements above are **only examples**; Spring Data may use a different discriminator or not emit `_class` as assumed. When measuring for real:

1. Capture the **exact** SQL++ being executed, including namespace, discriminator, projection, `ORDER BY`, and `LIMIT`.
2. Run `EXPLAIN` on the matching Couchbase Server version.
3. Inspect the selected index, scan, fetch, sort, and number of documents processed.
4. Compare plans for selective inputs and low-selectivity inputs.
5. Check whether the index omits `MISSING` values by configuration when querying missing fields.
6. Evaluate cost on pages with large offsets or `LIKE` patterns starting with wildcards.
7. Do not create a new index for every keyword if they can share an access path.

`EXPLAIN` does not prove business correctness; pair it with result assertions and boundary data tests.

## 13. Consistency: Do Not Blame a "Broken Keyword" When the Index Has Not Seen Fixtures Yet

Couchbase's key-value path and SQL++/secondary-index path have different update characteristics:

```text
save(customer)                        -> document write succeeds
findById(customer.id)                 -> direct lookup by ID
findByStatusAndLoyaltyPoints...(...)  -> query via Query Service/index
```

Right after seeding fixtures, a derived query may not see new documents under standard scan consistency. If a test expects newly written data to appear immediately in queries, configure an appropriate **query scan consistency**—such as `REQUEST_PLUS` equivalent when supported by the API/version—or use an explicit index-readiness check.

Do not fix flakiness with an arbitrary `Thread.sleep(1000)` and call the test reliable: index catch-up times vary with load. A wait loop with **a clear timeout and verifiable condition** beats a blind sleep, while still requiring you to distinguish index timeouts from keyword bugs.

### 13.1. TTL and CAS During Tests

- **TTL:** Fixtures with expiration can vanish before all assertions run; do not immediately blame `existsBy` or `countBy`.
- **CAS:** If tests update/delete the same document across threads, CAS conflicts can alter outcomes; isolate concurrency and test data.
- **Transactions:** Individual repository calls do not form an atomic snapshot. If business rules require transactions, test the SDK/Spring Data Couchbase transaction mechanism separately.
- **Collection:** When test queries return empty, verify the entity points to the right bucket/scope/collection and that indexes exist there.

## 14. Testing Imperative and Reactive Repositories Separately

A derived query can be declared in an imperative repository:

```java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface CustomerRepository
        extends CouchbaseRepository<Customer, String> {

    java.util.List<Customer> findByStatusAndLoyaltyPointsGreaterThan(
        String status,
        Integer min
    );
}
```

And a reactive candidate:

```java
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;
import reactor.core.publisher.Flux;

public interface ReactiveCustomerRepository
        extends ReactiveCouchbaseRepository<Customer, String> {

    Flux<Customer> findByStatusAndLoyaltyPointsGreaterThan(
        String status,
        Integer min
    );
}
```

Verify separately:

- Does the reactive repository initialize cleanly?
- Are SQL++ and predicates semantically equivalent?
- Does the publisher emit **all** expected items and handle errors properly?
- Are limits, pagination, and return types supported by the module?
- Does `Flux.take(3)` only cap **consumed** items, or does SQL++ actually include `LIMIT 3`?

Reactive APIs do not make an unsupported keyword supported, nor do they guarantee index freshness. When writing tests, use Reactor test utilities or controlled blocking in test code where appropriate—**never** introduce `block()` into production reactive request pipelines.

## 15. From Observed Symptoms to Diagnostics

| Symptom | Possibilities to check | Remediation direction |
| --- | --- | --- |
| Startup error "No property ..." | Misspelled Java property, ambiguous nested path | Check entity and `@Field`; use `_` to separate nested paths where needed. |
| Repository fails to initialize on keyword | Query creator does not support combination | Isolate candidate and test exact release; use `@Query` if needed. |
| Java compiles, runtime call fails | Binder, mapping, SQL++, or server lack support | Capture exception, SQL++, and resolved versions. |
| Query returns empty despite document existing | Wrong collection, discriminator, index consistency, JSON type | Check `findById` and real JSON, actual query, and indexes. |
| `GreaterThan` returns wrong boundary values | Different predicate than expected or mixed types | Test `9/10/11` against threshold 10; verify `>` vs `>=`. |
| `IgnoreCase` misses uppercase data | Unsupported modifier, SQL++ does not normalize, or Unicode mismatch | Test multiple casings; fall back to `LOWER` or a normalized field. |
| `Top3` returns 3 rows but slowly | Limit not pushed to Query Service or poor index | Inspect SQL++/`EXPLAIN`; tune `WHERE + ORDER BY + LIMIT`. |
| `countBy` differs from UI total | Different filters, index lag, TTL, or count semantics | Compare SQL++ and ensure matching dataset/consistency. |
| `deleteBy` deletes more than expected | Missing tenant/hold check, unexpected operation semantics | Stop tests; audit predicates, API behavior, audit logs, and recovery. |
| Passes alone, fails in full suite | Shared fixtures, index lag, teardown, or concurrency | Isolate tests, pin IDs, control consistency and cleanup. |

### 15.1. Do Not Confuse Three Kinds of "Unsupported"

1. **Unparseable:** the framework rejects the method name or refuses to construct a query.
2. **Unable to generate valid SQL++:** the parser understands the name, but the Couchbase query creator/backend does not implement it.
3. **Fails application behavior:** the query runs yet fails semantics, data types, consistency, or performance.

All three can lead to deciding **not to use that keyword in production**, though each has a different fix. A thorough test record specifies **which layer failed**.

## 16. When to Switch to `@Query` or `CouchbaseTemplate`?

An unsupported keyword does not mean the business requirement cannot be implemented on Couchbase. SQL++ has far richer expressive power than method names.

Example requirement: "Find ACTIVE customers with points from 10 up to below 20, with an optional city filter." Explicit SQL++:

```sql
SELECT c.*
FROM `app`.`crm`.`customers` AS c
WHERE c.`status` = $status
  AND c.`loyalty_points` >= $minInclusive
  AND c.`loyalty_points` < $maxExclusive
  AND ($city IS NULL OR c.`address_info`.`city_name` = $city)
ORDER BY c.`loyalty_points` DESC
LIMIT $limit;
```

This SQL++ illustrates **intent** and parameter binding, not a complete `@Query` string you can copy into every Spring Data Couchbase version: entity projections, metadata, discriminators, and binding syntax must follow your actual library and configuration rules.

Selection guide:

- **Derived query:** for common conditions, verified keywords, and a few clear properties.
- **`@Query`:** when conditions are fixed yet require transparent SQL++, such as `IS MISSING`, `CASE` expressions, or complex parenthesized groups.
- **`CouchbaseTemplate`:** when building flexible filters from multiple runtime inputs while controlling query options and mapping within the API's scope.
- **Couchbase SDK Query/KV API:** when needing specific queries/DML or operations that repositories cannot express adequately; always check binding, permissions, and mutation outcomes.
- **FTS:** when the problem is multi-token text search, relevance ranking, or fuzzy matching, rather than overusing derived `Containing`/`Like`.

When switching tools, keep testing results, indexes, and consistency; avoid turning an "unsupported keyword" problem into a "buggy hand-written SQL++" problem.

## 17. Pre- and Post-Upgrade Verification Workflow

A workflow suited for project CI:

```mermaid
flowchart TD
    A[Pin versions and namespace] --> B[Select candidate keywords]
    B --> C[Read release-specific docs]
    C --> D[Initialize test repository]
    D --> E{Repository created?}
    E -- No --> F[Record BLOCKED and reason]
    E -- Yes --> G[Seed fixtures and matching index]
    G --> H[Execute, assert IDs and boundaries]
    H --> I{Semantics correct?}
    I -- No --> F
    I -- Yes --> J[Inspect SQL++ and EXPLAIN]
    J --> K{Performance and consistency met?}
    K -- No --> L[Tune or switch API]
    K -- Yes --> M[Record versioned PASS evidence]
```

Whenever any of the following change, re-run the relevant checks:

- Upgrading Spring Data Couchbase or Spring Data Commons.
- Upgrading Spring Boot/BOM such that resolved dependencies change.
- Upgrading Couchbase Java SDK or Couchbase Server.
- Changing converters, `@Field` aliases, type discriminators, or bucket/scope/collection.
- Changing indexes or `NULL`/`MISSING` storage rules.
- Switching between imperative and reactive repositories, or changing return types.
- Modifying sorting, limiting, count, exists, or delete logic.

### 17.1. Sample Evidence Record

```text
Feature: findByStatusAndLoyaltyPointsGreaterThan
Application commit: <commit>
Spring Data Couchbase: <resolved-version>
Spring Data Commons: <resolved-version>
Couchbase SDK: <resolved-version>
Couchbase Server: <version>
Repository type: imperative
Entity/collection: Customer / app.crm.customers
Fixture IDs: candidate::c01...candidate::c06
Expected IDs: candidate::c03
Actual IDs: <result>
SQL++ / query options evidence: <location>
EXPLAIN / index evidence: <location>
Status: BEHAVIOR_PASS / PERFORMANCE_PASS / BLOCKED
Notes: <failure category or limitations>
```

Placeholders `<...>` in the template are project-specific fields to fill in, not measured values. Store results in your engineering docs or CI reports tied to specific versions and commits.

## 18. Self-Check Exercises

### Exercise A — Parser or backend?

`PartTree` parses `findByDisplayNameContainingIgnoreCase` successfully. Can you conclude that your running Spring Data Couchbase version supports case-insensitive matching?

**Answer:** Not yet. `PartTree` confirms name parsing, not that the Couchbase query creator produces valid SQL++ and behavior. You must initialize the repository, execute it, and test `lan`, `Lan`, and `LAN` on representative data.

### Exercise B — Right results, poor performance

`findTop3ByStatusOrderByLoyaltyPointsDesc` returns the right three customers in a small test, yet runs slowly on one million documents. Can you conclude the `Top3` keyword works well?

**Answer:** Not operationally. Check whether SQL++ includes `LIMIT 3` at the Query Service, inspect `EXPLAIN`, verify indexes for filters and ordering, check scanned/sorted document counts, null/missing values, and latency under load.

### Exercise C — Null and missing

A method named `findByPhoneIsNull` returns documents with JSON `"phone": null`, but omits documents missing the `phone` field. Is that definitely a Spring Data Couchbase bug?

**Answer:** Not necessarily. SQL++ distinguishes `NULL` from `MISSING`. Clarify the business contract; if both are desired, use an explicit expression like `IS NOT VALUED` and test separately.

### Exercise D — Conditional deletion

A team plans to use `deleteByStatus("ARCHIVED")` on a shared multi-tenant collection. Is testing that the method initializes enough?

**Answer:** No. Verify derived delete support, tenant scoping, hold/cutoff predicates, execution mechanism, mutation outcomes, concurrency, and transactions. Use an isolated environment with dry-runs—never test on production.

### Exercise E — Dependency upgrade

Why can upgrading Spring Boot/BOM require re-running an already-passing keyword test even when repository code didn't change?

**Answer:** Resolved dependencies—including Spring Data Commons/Couchbase and possibly the SDK—may change. Parsers, query creators, binders, or default behaviors can shift; a PASS applies to a specific version stack, not just a method name.

### Exercise F — Reactive queries

Does `Flux<Customer> findByStatus(...)` followed by `.take(3)` guarantee that the SQL++ query fetches only three rows?

**Answer:** No. `take(3)` is a publisher operator; verify the actual Server query if you want `LIMIT 3` to reduce load. If your version supports `Top3` or a limit-capable query API, test that mechanism server-side.

### Checklist Before Marking a Keyword "Supported"

| Question | Evidence required |
| --- | --- |
| Have actual dependencies been pinned? | Dependency tree and Server version. |
| Do release-specific docs mention the keyword? | Link/notes for the exact release; never substitute JPA docs. |
| Has the repository bean initialized and the method been called? | Passing integration test. |
| Does SQL++ target the right JSON fields and collection? | Verified actual query or trace. |
| Have 0/1/many results and boundary values been tested? | Assertions against expected ID sets. |
| Have `NULL`, `MISSING`, arrays, and Unicode been tested if relevant? | Dedicated fixtures and verified outcomes. |
| Do `Top`/`Pageable` enforce limits server-side? | SQL++/execution plan, not just `List.size()`. |
| Do count/exists have accurate semantics and acceptable load? | Tests, `EXPLAIN`, and query observation. |
| Does delete enforce tenant scope, permissions, and mutation outcomes? | Isolated environment tests, dry-run, and audit trail. |
| Have reactive variants been tested independently if used? | Publisher assertions and query evidence. |
| Are indexes and consistency fit for production? | `EXPLAIN`, query options, and controlled benchmarks. |
| Are results tied to versions and re-run after upgrades? | CI/evidence reports and change history. |

## 19. Key Takeaways

**No universal Spring Data keyword table automatically guarantees behavior across every Spring Data Couchbase version.** Real support must be verified across the chain: **resolved dependencies → method-name parser → Couchbase query creator → SQL++ and binding → JSON mapping → boundary-data results → indexes/consistency/performance**.

Use derived queries only when the keyword matches business semantics in your deployed version. For `IgnoreCase`, `IsNull`, `First`/`Top`, `Slice`, `deleteBy`, nested arrays, and complex combinations, concrete testing matters far more than guessing from method names. When a feature is unsupported or its semantics are unclear, use `@Query`, `CouchbaseTemplate`, or the Couchbase SDK API as appropriate while maintaining validation, result limits, index governance, TTL, CAS, transactions, and reactive standards. Tie PASS reports to **versions, configuration, fixtures, and evidence** so upgrades remain controlled rather than guesswork.
