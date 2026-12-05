# SQL++ and the N1QL Name in the Spring Data Couchbase API

> **Goal:** Properly distinguish the query language name **SQL++** from its legacy name **N1QL**, recognize APIs that still retain `n1ql` in Spring Data Couchbase, and write safe `@Query` queries capable of mapping back to documents.

In a Spring Boot application using Spring Data Couchbase, we typically store Java objects as JSON documents, look them up by ID using the Key/Value API, and search by conditions using the Query Service. The language understood by the Query Service is now called **SQL++** by Couchbase; previously, Couchbase's implementation of SQL++ was named **N1QL** (pronounced roughly like "nickel"). For compatibility reasons, many examples, internal classes, and helper expressions in Spring Data Couchbase still keep the name `N1QL` or `n1ql`.

The key takeaway right away: **there are not two different query languages to choose between SQL++ and N1QL in this context**. When encountering `@Query("#{#n1ql.selectEntity} ...")`, we are still asking Couchbase to execute a SQL++ query.

## 1. Why Does Spring Data Couchbase Need a Query Language?

Suppose an e-commerce application stores documents like the following in the `products` collection:

```json
{
  "sku": "KB-100",
  "category": "keyboard",
  "name": "Mechanical keyboard",
  "price": 1250000,
  "specs": {
    "layout": "TKL",
    "switch": "brown"
  }
}
```

If the document key is known to be `product::KB-100`, we can read it directly by ID via the Key/Value API. However, the question "find all products in the `keyboard` category priced under 2 million" requires filtering multiple documents based on their JSON content. That is the role of SQL++.

Example of querying directly in the Couchbase Query Workbench:

```sql
SELECT p.sku, p.name, p.price, p.specs.layout AS layout
FROM `catalog`.`commerce`.`products` AS p
WHERE p.category = "keyboard"
  AND p.price < 2000000
ORDER BY p.price ASC;
```

In this example, `catalog` is the **bucket**, `commerce` is the **scope**, and `products` is the **collection**. These three components form the path to the set of documents to query. The backticks around each name are SQL++ identifier quoting syntax. These names are illustrative only; the application must use its configured path.

SQL++ is familiar to those who know SQL thanks to clauses like `SELECT`, `FROM`, `WHERE`, `ORDER BY`, and `GROUP BY`, while also accessing nested JSON structures such as `p.specs.layout`. There is no need to convert documents into relational tables before filtering.

| Access Method | Best Suited When | Notable Characteristics |
| --- | --- | --- |
| Key/Value | The exact ID of a single document is known | Typically faster and consumes fewer resources than search queries |
| SQL++ via Query Service | Filtering, sorting, aggregating, or joining multiple documents is needed | Depends on indexes and has scan consistency settings |
| Spring Data Repository/`@Query` | Wanting to invoke queries via Java methods and map results to entities | Spring Data generates or processes the SQL++ statement, then sends it to Couchbase for execution |

**Note:** SQL++ uses the **Query Service**; it is not synonymous with Analytics Service queries or Search Service full-text search. Choose the service according to your problem's requirements.

## 2. SQL++ and N1QL: One Language, Two Generations of Names

| Appearing Name | Meaning | How to Read It in Code |
| --- | --- | --- |
| **SQL++** | The current name used in Couchbase documentation for the JSON query language | This is the name to use when describing new functionality |
| **N1QL** | The former name of Couchbase's SQL++ implementation | Often appears in older articles, APIs, or examples |
| `@Query` | Spring Data Couchbase annotation for declaring string-based queries | The query string is SQL++, even if JavaDoc still refers to N1QL |
| `#n1ql.selectEntity`, `#n1ql.filter` | SpEL variables provided by Spring Data Couchbase | **Keep the exact spelling `n1ql`**; do not change it to `#sqlpp` |
| Names like `StringBasedN1qlQueryParser` | Internal class names within the Spring Data Couchbase library | Historical trace of the API, not an indication of a different language |

You may encounter documentation URLs containing `/n1ql/` while the page title reads "SQL++ for Query". Similarly, the JavaDoc for `org.springframework.data.couchbase.repository.Query` still uses the term "N1QL queries". This is an artifact of renaming and API compatibility.

**Practical rule:** in new documentation and technical discussions, refer to the query language as **SQL++**; in source code, configuration, or SpEL expressions, **keep the exact `n1ql` API names provided by your version of Spring Data Couchbase**. Do not rename annotations, properties, or namespaces just because Couchbase changed how it refers to the language.

## 3. Path of a Query from Repository to Couchbase

```mermaid
flowchart LR
    A["Repository Method"] --> B["Spring Data generates / processes SQL++"]
    B --> C["Couchbase SDK"]
    C --> D["Query Service"]
    D --> E["Index Service"]
    D --> F["Data Service"]
    D --> G["JSON result rows"]
    G --> H["Spring Data maps entity / projection"]
```

Spring Data has two common ways to create queries:

1. **Derived query:** declare a method name like `findByCategory(String category)`, and the library parses the name and builds the condition.
2. **String-based query:** declare the SQL++ statement directly via `@Query`; Spring Data provides additional support for SpEL expressions, parameter binding, and result mapping mechanisms.

If a query only retrieves a document by its ID key, Spring Data Couchbase usually takes the Key/Value path. If filtering by attributes or searching for multiple documents, the library usually generates a query via the Query Service. The Java method name does not dictate a separate "N1QL mechanism"; ultimately, the SQL++ statement is still executed by Couchbase.

### Entity and Repository Example

Suppose the connection configuration selects the bucket `catalog`. The entity is stored in scope `commerce`, collection `products`:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.repository.Collection;
import org.springframework.data.couchbase.repository.Scope;

@Document
@Scope("commerce")
@Collection("products")
public class Product {
    @Id
    private String id;

    @Field
    private String sku;

    @Field
    private String category;

    public Product() { }

    public Product(String id, String sku, String category) {
        this.id = id;
        this.sku = sku;
        this.category = category;
    }

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }
    public String getSku() { return sku; }
    public void setSku(String sku) { this.sku = sku; }
    public String getCategory() { return category; }
    public void setCategory(String category) { this.category = category; }
}
```

The repository below demonstrates **the same business intent** using both declaration styles:

```java
import java.util.List;
import org.springframework.data.repository.query.Param;
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.couchbase.repository.Query;

public interface ProductRepository extends CouchbaseRepository<Product, String> {

    // Spring Data infers the condition from the method name.
    List<Product> findByCategory(String category);

    // Developer-declared query, with SpEL and named parameters.
    @Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} AND category = $category")
    List<Product> findByCategorySqlpp(@Param("category") String category);
}
```

Invocation example:

```java
List<Product> items = productRepository.findByCategorySqlpp("keyboard");
```

The condition `category = $category` does not concatenate the string `keyboard` directly into the SQL++ statement; Spring Data binds the value corresponding to `@Param("category")`. This is the appropriate way to pass user input and handle values containing quotes or special characters.

Note the hierarchy: the bucket name is determined by the connection configuration; `@Scope` and `@Collection` specify the entity's scope/collection. When needing to dynamically select a collection or use multiple buckets, you must consider the configuration/override rules of the Spring Data version in use.

## 4. Decoding `#{#n1ql...}` in `@Query`

Core example:

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} AND category = $1")
List<Product> searchByCategory(String category);
```

There are **three different syntactic layers** here:

| Component | Where It Is Processed | Role |
| --- | --- | --- |
| `@Query("...")` | Spring Data Couchbase | Declares the query content on the Repository method |
| `#{#n1ql.selectEntity}`, `#{#n1ql.filter}` | Spring Expression Language inside Spring Data | Substituted with SQL++ fragments based on entity metadata and configuration |
| `$1` | SQL++ query parameter mechanism | Receives the value of the first Java method parameter |

Common `n1ql` variables:

| Expression | Purpose |
| --- | --- |
| `#{#n1ql.selectEntity}` | Generates the `SELECT ... FROM ...` clause needed for Spring Data to map **the full entity**, including document ID and CAS metadata |
| `#{#n1ql.filter}` | Generates the entity type discrimination condition based on the type discriminator information managed by Spring Data |
| `#{#n1ql.fields}` | List of fields/metadata required for entity mapping |
| `#{#n1ql.bucket}` | Bucket name corresponding to the entity, properly quoted |
| `#{#n1ql.scope}`, `#{#n1ql.collection}` | Scope and collection names resolved from configuration/mapping |

These are **Spring Data helper expressions**: do not paste `#{#n1ql.selectEntity}` directly into Couchbase Query Workbench expecting the server to understand it. Spring Data must substitute it before sending the query to Couchbase.

### Why Should You Keep `selectEntity` and `filter`?

When a method returns `Product`, Spring Data needs enough data to reconstruct the Java document: not only the JSON properties, but also metadata such as ID/CAS. `#{#n1ql.selectEntity}` helps generate the selection clause suited to the mapper.

In addition, multiple entity types can share a single collection. Spring Data typically attaches type information to the document, such as a `_class` type discriminator field. `#{#n1ql.filter}` adds the corresponding type filter condition to `WHERE` to avoid accidentally pulling in documents of other entity types.

Therefore, the standard pattern for queries returning **full entities** is:

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} AND category = $1")
List<Product> findProductsInCategory(String category);
```

Do not replace it with `SELECT *` or `SELECT sku, category` and assume Spring Data will build a complete entity with proper ID/CAS. Queries selecting fewer columns are better suited for **projections/DTOs** or aggregate values, provided the mapping and return type are defined appropriately.

### Positional and Named Parameters

The following two approaches serve equivalent purposes:

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} AND category = $1")
List<Product> byPosition(String category);

@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} AND category = $category")
List<Product> byName(@Param("category") String category);
```

`$1` is the **first** positional parameter in SQL++/Spring Data syntax; `$category` is a named parameter provided by `@Param`. Do not mix positional parameters `$1` with named parameters `$category` in **the same** `@Query` statement. Do not build SQL++ strings from user input via string concatenation.

Parameters are for **values** (such as category names), not for arbitrarily substituting field names, bucket names, or SQL++ syntax fragments. If you must choose a sort field dynamically, validate the field name against an allowlist or use the library-supported `Sort` mechanism.

## 5. Distinguishing Pure SQL++ Queries from Spring Data-Assisted Queries

The query below is written in **pure SQL++** for Query Workbench, the SDK, or APIs that send raw SQL++ strings directly:

```sql
SELECT META(p).id AS documentId, p.sku, p.category
FROM `catalog`.`commerce`.`products` AS p
WHERE p.category = "keyboard";
```

`META(p).id` is the document ID managed by Couchbase, which is different from requiring the JSON body to contain a field named `id`. The result of this query consists of rows with `documentId`, `sku`, and `category`, which may not match the structure of a full `Product`.

Conversely, the Repository form:

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} AND category = $1")
List<Product> findByCategory(String category);
```

lets Spring Data choose the `SELECT/FROM` clause and type discriminator condition. Both produce a SQL++ statement sent to the Query Service, but **the expected output and mapping responsibilities differ**.

This matters when moving a query from Query Workbench into `@Query`: a statement that runs on the server may not return valid Java entities if metadata is missing or the result structure does not match.

## 6. Indexes: Operational Requirement for SQL++ Queries

The "N1QL" name in the API does not change indexing requirements. For a query with `WHERE category = ...`, you should create an appropriate **secondary index** on the actual collection:

```sql
CREATE INDEX idx_products_category
ON `catalog`.`commerce`.`products`(category);
```

For large datasets, the field order in a composite index, filter conditions, sort order, and selectivity determine whether an index can be used. Inspect the execution plan before optimizing:

```sql
EXPLAIN
SELECT p.sku, p.category
FROM `catalog`.`commerce`.`products` AS p
WHERE p.category = "keyboard";
```

Queries can fail or become very expensive without an appropriate index. A **primary index** is convenient for exploring data in a learning environment, but should not be the default strategy for production query paths. For `@Query` examples with `#{#n1ql.filter}`, real-world index design must also account for the type discriminator field (usually `_class`) alongside other search predicates.

Checklist order when a query is slow: verify the correct bucket/scope/collection; verify the index exists and is online; run `EXPLAIN`; observe index scan, document fetch, and sort steps; finally consider tuning the index and query for actual traffic.

## 7. Query Consistency: Read-After-Write May Not See Data Immediately

Couchbase separates Key/Value and Query/Index into different access paths. A document just written successfully via the Key/Value API may not yet be updated in the SQL++ index. Therefore:

- `findById(id)` can read the document by key, while a `findByCategory(...)` query might not see that document at the exact same moment.
- The commonly used default scan consistency mode for queries is `NOT_BOUNDED`: it prioritizes speed and accepts that the index may not yet have caught up with recent writes.
- `REQUEST_PLUS` instructs the query to wait until the index has processed changes made prior to the request; in return, latency may increase.

For methods where newly written data must appear immediately in SQL++ results, Spring Data Couchbase supports configuring scan consistency, for example:

```java
import com.couchbase.client.java.query.QueryScanConsistency;
import org.springframework.data.couchbase.repository.ScanConsistency;

@ScanConsistency(query = QueryScanConsistency.REQUEST_PLUS)
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} AND category = $1")
List<Product> findFreshByCategory(String category);
```

This is an example of a **method declaration snippet** placed inside a Repository. Choose consistency based on business requirements and measure latency; `REQUEST_PLUS` does not turn an arbitrary query into a transaction with absolute isolation.

## 8. Placing SQL++ Properly in Spring Data Couchbase Architecture

| Application Need | Typically Suitable Approach |
| --- | --- |
| Retrieve/update a single product by known ID | Repository `findById` or Key/Value operations via `CouchbaseTemplate` / SDK |
| Find products by simple business conditions | Repository derived query, paired with an appropriate index |
| Specific SQL++ conditions requiring direct control over `WHERE` | Repository `@Query` with `#n1ql.selectEntity` and `#n1ql.filter` if returning entities |
| Flexible querying via fluent API | `CouchbaseTemplate`, e.g., the `findByQuery` path |
| Direct SQL++ execution needing lower-level control | Couchbase Java SDK query API |
| Asynchronous, non-blocking data streams | Spring Data Couchbase reactive API when the entire stack is suitable |

SQL++ solves **query-based data retrieval and manipulation**; it does not replace other Couchbase mechanisms. **TTL** governs document expiration; **CAS** supports concurrency control / optimistic locking; **transactions** establish atomic boundaries for a sequence of operations. When executing SQL++ `UPDATE`/`DELETE` directly through lower-level APIs, you must explicitly account for the application's mapping, versioning, TTL, and transaction rules rather than assuming all Repository behaviors apply automatically.

Similarly, switching from a synchronous repository to a **reactive repository** does not turn SQL++ into a different language, nor does it eliminate the need for indexes or index synchronization latency considerations.

## 9. Common Mistakes When Reading Docs and Adapting Examples

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| "New docs say SQL++ but Java examples use `n1ql`" | Spring Data retains historical API names | Keep `#n1ql.*` in code; use the name SQL++ when explaining |
| Pasting `#{#n1ql.selectEntity}` into Query Workbench causes an error | It is SpEL processed by Spring Data | Run pure SQL++ in Workbench; let Spring Data resolve SpEL inside `@Query` |
| Query Workbench returns results but Repository returns empty | `#n1ql.filter` requires matching entity type metadata, or the query targets the wrong collection | Check document discriminator, mapping, bucket/scope/collection, and sample data |
| Query runs but entity mapping fails/misses ID | Hand-written `SELECT` lacks required metadata/projection fields | Use `#n1ql.selectEntity` for full entities; design an explicit projection if fetching only a few fields |
| `No index available` or slow query | Missing index, poor index choice, or querying the wrong collection | Create a secondary index matching predicates; inspect with `EXPLAIN` |
| Document just saved isn't visible in attribute queries | Index updates asynchronously under `NOT_BOUNDED` | Evaluate `REQUEST_PLUS` or KV read by ID depending on requirements |
| Query errors out when substituting user input containing quotes | Manual string concatenation | Use `$1`/`$name` and parameter binding |

## 10. Mini Practice Exercise

Consider the task of adding an API to "list products with `category = "mouse"`":

1. Declare the `Product` entity and verify annotations point to the collection `catalog.commerce.products`.
2. Use `List<Product> findByCategory(String category)`; identify this as a **derived query** and note that it will require an appropriate index.
3. Rewrite it using `@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} AND category = $1")`; explain the roles of the two SpEL variables and `$1`.
4. Create a secondary index for `category`; use `EXPLAIN` in Query Workbench with a **pure SQL++** statement to inspect the access path.
5. Write a new document, then try reading by ID and querying by `category` in turn; observe and explain the difference that can occur under `NOT_BOUNDED`.

**Self-Check Questions:**

- Why is `#n1ql.selectEntity` still valid even though the modern name of the language is SQL++? **Because `n1ql` is a Spring Data variable name kept for API compatibility, while the query sent to Couchbase still uses SQL++.**
- Why shouldn't you use `SELECT sku, category` for a method returning `List<Product>` without further consideration? **Because that projection may lack the metadata and fields required by the full entity mapper.**
- When do indexes and scan consistency matter? **When queries search multiple documents by predicates and when business logic needs to observe recently written changes.**

## Official References

- [Couchbase — Query Data with SQL++](https://docs.couchbase.com/server/current/n1ql/query.html): current language name, origin of the N1QL name, and role of the Query Service.
- [Couchbase — SQL++ for Query Reference](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/index.html): JSON query syntax and statement types.
- [Spring Data Couchbase — Couchbase repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): `@Query`, SpEL `#n1ql.*`, parameters, and scan consistency.
- [Spring Data Couchbase — Collection Support](https://docs.spring.io/spring-data/couchbase/reference/couchbase/collections.html): bucket/scope/collection mapping.

**Remember:** SQL++ is the current query language name for the Couchbase Query Service; N1QL is the legacy name still present in many Spring Data Couchbase APIs. Understanding the exact boundary between **SQL++ statements**, **SpEL expressions `#n1ql.*`**, **`$...` parameters**, and **entity mapping** will help you write correct, safe, and maintainable `@Query` methods.
