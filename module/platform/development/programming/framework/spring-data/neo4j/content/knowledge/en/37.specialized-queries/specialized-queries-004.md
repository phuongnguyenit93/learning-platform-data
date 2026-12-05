# Full-Text Search via Cypher and Mapping Results with Scores

Applications frequently need to search content by keywords in titles, descriptions, or long-form text. `CONTAINS` queries or standard string matching work for simple conditions, but they do not tokenize text and do not rank results by relevance. Neo4j provides **full-text indexes** backed by Apache Lucene to search analyzed terms and return a `score` for each hit.

In Spring Data Neo4j, you can invoke full-text search via Cypher and map both the node and the score into a DTO. This lesson uses the Cypher 25 `SEARCH` clause as the current syntax, while also showing the legacy procedure for compatibility with Neo4j versions prior to 2026.09 or applications still using Cypher 5.

## 1. What Problem Does a Full-Text Index Solve?

A full-text index indexes `STRING` properties or `STRING` lists on nodes and relationships. If a property is a list of strings, each element is analyzed separately while tokens remain associated with that property. Lucene analyzes the content into tokens, allowing queries to find words appearing inside text rather than requiring the entire property to match the input string.

For example, an article titled `Graph databases for recommendation systems` can be found with the keyword `recommendation`, even though that keyword is not the entire `title` value.

Distinguishing between index types:

| Index Type | Purpose | Suitable Example |
|---|---|---|
| Range index | Exact value lookup, comparison, prefix, or sorting by property | `status = 'PUBLISHED'`, `createdAt > ...` |
| Text index | String matching operations such as exact, prefix, contains, or suffix | Substring search on a property |
| Full-text index | Tokenized word search, supporting Lucene query syntax and relevance scores | Searching articles by keywords across title, summary, and content |

Full-text indexes are not automatically selected by the Cypher planner like range indexes. A query must explicitly specify the index via `SEARCH` or the corresponding full-text procedure. Results include a relevance score for ranking.

## 2. Creating a Full-Text Index for Nodes

Suppose an application has `Article` nodes with `title`, `summary`, and `content` properties. Create an index with a stable name:

```cypher
CREATE FULLTEXT INDEX articleSearch IF NOT EXISTS
FOR (article:Article)
ON EACH [article.title, article.summary, article.content];
```

`ON EACH` lets a single full-text index cover multiple properties. Any `Article` node that has at least one indexed property participates in the index according to full-text index rules.

The index name `articleSearch` is used when querying. Name it according to its purpose and manage index creation statements in your project's schema migrations or deployment scripts. SDN does not automatically create full-text indexes merely because an entity has `@Node` or a `String` property.

You can configure an analyzer in `OPTIONS`:

```cypher
CREATE FULLTEXT INDEX articleSearch IF NOT EXISTS
FOR (article:Article)
ON EACH [article.title, article.summary, article.content]
OPTIONS {
    indexConfig: {
        `fulltext.analyzer`: 'english'
    }
};
```

Using the `english` analyzer is appropriate when the text is primarily English and you want the analyzer to handle English stop words and language rules. If the data is multilingual, choose an analyzer appropriate for the actual language; do not default to the English analyzer for Vietnamese content. When unspecified, Neo4j uses the default `standard-no-stop-words` analyzer.

Available analyzers can be listed with:

```cypher
CALL db.index.fulltext.listAvailableAnalyzers();
```

The analyzer is applied both to content during indexing and to the query string. Therefore, the same word may be normalized or tokenized according to the analyzer's rules.

## 3. Creating a Full-Text Index for Relationships

Full-text search also applies to relationship properties. For example, an application storing comment text on a `COMMENTED` relationship:

```cypher
CREATE FULLTEXT INDEX commentMessageSearch IF NOT EXISTS
FOR ()-[comment:COMMENTED]-()
ON EACH [comment.message];
```

This index searches the `message` property of `COMMENTED` relationships. When querying, results can include the relationship and score:

```cypher
MATCH ()-[comment:COMMENTED]-()
SEARCH comment IN (
    FULLTEXT INDEX commentMessageSearch
    FOR $term
    LIMIT $limit
)
SCORE AS score
RETURN type(comment) AS relationshipType,
       comment.message AS message,
       score
ORDER BY score DESC;
```

Full-text node indexes and relationship indexes share the same tokenization and scoring concepts, but the index name must point to the entity type that was indexed.

## 4. Checking Index State Before Querying

After creation, a full-text index needs time to populate. While its state is `POPULATING`, the index is not ready for use. Check with:

```cypher
SHOW FULLTEXT INDEXES;
```

Useful columns include `name`, `state`, `populationPercent`, `entityType`, `labelsOrTypes`, and `properties`. Only route queries to use the index once its state is `ONLINE`.

If the index is not `ONLINE`, check for population errors and index creation permissions. Do not confuse a `CREATE FULLTEXT INDEX` statement returning successfully with the index having finished populating.

## 5. Querying with the SEARCH Clause in Cypher 25

Starting in Neo4j 2026.09, the preferred way to query a full-text index is the Cypher 25 `SEARCH` clause:

```cypher
MATCH (article:Article)
SEARCH article IN (
    FULLTEXT INDEX articleSearch
    FOR $term
    LIMIT $limit
)
SCORE AS score
RETURN article, score
ORDER BY score DESC, article.slug ASC;
```

Key parts:

1. `MATCH (article:Article)` declares the node variable to be searched.
2. `SEARCH article IN (...)` instructs Neo4j to look up nodes via the full-text index.
3. `FULLTEXT INDEX articleSearch` selects the created index.
4. `FOR $term` passes the query string to the index.
5. `LIMIT $limit` limits the number of results retrieved from the full-text search.
6. `SCORE AS score` names the returned relevance score.
7. `RETURN article, score` returns the node along with its score for the application layer to map.

A full-text index returns results in descending score order. `ORDER BY score DESC` makes the ordering explicit in the query; adding `article.slug` as a tiebreaker keeps ordering deterministic when two results have equal scores.

The `$term` and `$limit` parameters must be bound as Cypher parameters. The full-text index name is a schema element in the statement and should be kept fixed in the query rather than concatenating arbitrary strings from requests into Cypher syntax.

## 6. Lucene Search Syntax

Full-text query strings are parsed using Lucene syntax. Several common forms:

| Query String | Meaning |
|---|---|
| `graph database` | Searches for tokens matching the words in the query |
| `"graph database"` | Phrase search matching tokens in the specified order |
| `graph AND database` | Requires both terms |
| `graph OR database` | Matches either term |
| `graph NOT legacy` | Excludes results containing the negated term per Lucene syntax |
| `title:recommendation` | Restricts search to the `title` property if that property is in the index |
| `title:"graph database"` | Searches for a phrase within the `title` property |

Example of a phrase query:

```cypher
MATCH (article:Article)
SEARCH article IN (
    FULLTEXT INDEX articleSearch
    FOR '"graph database"'
    LIMIT 20
)
SCORE AS score
RETURN article.title AS title, score;
```

Common analyzers, including the default analyzer, typically normalize tokens to lowercase. Therefore, full-text search is generally case-insensitive. It searches analyzed tokens rather than performing an exact comparison against the entire property.

If the application only wants a plain text search box, decide explicitly whether users are allowed to enter Lucene syntax such as `AND`, `OR`, quotation marks, and property prefixes. Parameter binding prevents input from becoming Cypher syntax, but the query string is still interpreted according to the Lucene query language.

## 7. Legacy Procedures for Neo4j Before 2026.09 or Cypher 5

For Neo4j versions prior to 2026.09 or applications using Cypher 5, you can query using a procedure:

```cypher
CALL db.index.fulltext.queryNodes(
    'articleSearch',
    $term,
    {limit: $limit}
)
YIELD node, score
RETURN node AS article, score
ORDER BY score DESC;
```

The procedure returns two main columns:

- `node`: the node matching the full-text query.
- `score`: the Lucene score indicating how relevant the node is to the query string.

The corresponding procedure can be used for a relationship index:

```cypher
CALL db.index.fulltext.queryRelationships(
    'commentMessageSearch',
    $term,
    {limit: $limit}
)
YIELD relationship, score
RETURN relationship.message AS message, score
ORDER BY score DESC;
```

Version note: in Cypher 25, `db.index.fulltext.queryNodes()` and `db.index.fulltext.queryRelationships()` were deprecated starting in Neo4j 2026.10 in favor of `SEARCH`. They remain a compatible option for older versions and Cypher 5; for new deployments on Cypher 25, prefer `SEARCH`.

## 8. The Article Entity in Spring Data Neo4j

Create an entity with the indexed properties:

```java
import org.springframework.data.annotation.Version;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Article")
public class Article {

    @Id
    private String slug;

    @Version
    private Long version;

    private String title;
    private String summary;
    private String content;

    protected Article() {
    }

    public Article(String slug, String title, String summary, String content) {
        this.slug = slug;
        this.title = title;
        this.summary = summary;
        this.content = content;
    }

    public String getSlug() {
        return slug;
    }

    public String getTitle() {
        return title;
    }

    public String getSummary() {
        return summary;
    }

    public String getContent() {
        return content;
    }
}
```

This example uses an application-assigned `slug` as the ID. `@Version` of type `Long` helps SDN detect new entities and control concurrent updates. Leave the version field `null` on new objects so SDN manages it; do not assign the version manually in services.

## 9. Mapping the Node and Score with a DTO Projection

Full-text search results consist of two distinct things: the `Article` entity and the query-time `score`. Do not add `score` as a persisted property on the entity just to hold search results. Use a dedicated DTO:

```java
public record ArticleSearchHit(
    String slug,
    String title,
    String summary,
    Double score
) {}
```

The DTO holds the display fields and the score for that search. With Spring Data Neo4j DTO projections, domain properties are extracted from the node, while additional properties like `score` are extracted from the query record. Property names and aliases must match exactly.

Repository declaration:

```java
import java.util.List;

import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;
import org.springframework.transaction.annotation.Transactional;

public interface ArticleRepository extends Neo4jRepository<Article, String> {

    @Transactional(readOnly = true)
    @Query("""
        MATCH (article:Article)
        SEARCH article IN (
            FULLTEXT INDEX articleSearch
            FOR $term
            LIMIT $limit
        )
        SCORE AS score
        RETURN article, score
        ORDER BY score DESC, article.slug ASC
        """)
    List<ArticleSearchHit> searchByFullText(
        @Param("term") String term,
        @Param("limit") int limit
    );
}
```

`ArticleRepository` has domain type `Article`, while the search method returns `ArticleSearchHit`. SDN uses the `article` node to map domain properties and reads `score` from the extra column in the record. Name `score` in `SCORE AS score` to match the `score` component of the record.

If the repository needs compatibility with older Neo4j versions/Cypher 5, replace the query body with `db.index.fulltext.queryNodes(...) YIELD node, score` and return `node AS article, score`. The DTO projection follows the exact same property-name and alias matching rule.

## 10. Custom Record Mapping with Neo4jClient

When you want explicit control over every result column or do not need full entity hydration, use `Neo4jClient`. This example returns flat fields instead of returning the node:

```java
import java.util.Collection;

import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Repository;

@Repository
public class ArticleSearchDao {

    private final Neo4jClient neo4jClient;

    public ArticleSearchDao(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    public Collection<ArticleSearchHit> search(String term, int limit) {
        return neo4jClient.query("""
            MATCH (article:Article)
            SEARCH article IN (
                FULLTEXT INDEX articleSearch
                FOR $term
                LIMIT $limit
            )
            SCORE AS score
            RETURN article.slug AS slug,
                   article.title AS title,
                   article.summary AS summary,
                   score
            ORDER BY score DESC, slug ASC
            """)
            .bind(term).to("term")
            .bind(limit).to("limit")
            .fetchAs(ArticleSearchHit.class)
            .mappedBy((typeSystem, record) -> new ArticleSearchHit(
                record.get("slug").asString(),
                record.get("title").asString(),
                record.get("summary").isNull()
                    ? null
                    : record.get("summary").asString(),
                record.get("score").asDouble()
            ))
            .all();
    }
}
```

In this approach:

1. Cypher returns the columns `slug`, `title`, `summary`, and `score`.
2. `.bind(...).to(...)` passes parameters separately from the query string.
3. `fetchAs(ArticleSearchHit.class)` declares the result type.
4. `mappedBy(...)` reads each `Record` and constructs the DTO.
5. `all()` executes the query and returns the result collection.

`Neo4jClient` does not automatically turn these flat columns into an entity graph. The application is responsible for mapping aliases, data types, and nulls. This is a strong fit for read models or aggregated results needing a custom shape.

## 11. Choosing DTO Projection or Neo4jClient?

| Need | Suitable Choice | Reason |
|---|---|---|
| Return an entity along with computed values like score | Repository `@Query` + DTO projection | SDN uses domain mapping and takes extra properties from the record |
| Return only a few columns for a search screen | `Neo4jClient` + DTO mapper | Exact control over columns, aliases, and nulls |
| Handle complex records or combine multiple data types | `Neo4jClient` | Full manual control over mapping |
| Query returning full entities per the domain model | Repository or `Neo4jTemplate` | Leverages SDN's mapping metadata |

Do not make `score` a property of `Article` because the score depends on the query string and index at search time. One article can receive different scores in two different queries.

## 12. Pagination and Limiting Results

Full-text search typically needs to return top results rather than every matching node. The `SEARCH` clause supports `SKIP`/`OFFSET` and `LIMIT` directly inside the search specification:

```cypher
MATCH (article:Article)
SEARCH article IN (
    FULLTEXT INDEX articleSearch
    FOR $term
    SKIP $offset
    LIMIT $pageSize
)
SCORE AS score
RETURN article, score
ORDER BY score DESC, article.slug ASC;
```

With the legacy procedure, pass `skip` and `limit` in the options map:

```cypher
CALL db.index.fulltext.queryNodes(
    'articleSearch',
    $term,
    {skip: $offset, limit: $pageSize}
)
YIELD node, score
RETURN node AS article, score
ORDER BY score DESC;
```

Limiting results inside the full-text search avoids loading an overly large set of nodes into the application. When paginating deeply, weigh the cost of `SKIP` and ensure stable ordering. If multiple results have the same score, add a stable property like `slug` to `ORDER BY`.

## 13. Understanding Relevance Scores Properly

`score` is a relevance score computed by Lucene based on the query and the analyzer-processed content. A higher value generally indicates a more relevant match within that specific search's result set.

Do not interpret the score as a probability of correctness or a similarity percentage. Scores are not bounded between 0 and 1 and are not normalized business quality ratings.

Guidelines for using scores:

- Use scores to rank results within the same full-text query.
- Do not directly compare scores between two different query strings.
- Do not assume scores from two different indexes/analyzers share the same scale.
- Do not compare raw full-text scores with vector similarity scores without a dedicated normalization/reranking step.
- If combining multiple result sources, rank each source independently or use an appropriate rank-fusion algorithm.

Scores are useful for ordering and displaying relative relevance. If the UI needs labels like "highly relevant" or "possibly related," calibrate thresholds using real data rather than picking arbitrary cutoffs.

## 14. Data Updates and Eventual Consistency

By default, full-text index updates are performed synchronously during transaction commit. You can configure:

```cypher
CREATE FULLTEXT INDEX articleSearch IF NOT EXISTS
FOR (article:Article)
ON EACH [article.title, article.summary, article.content]
OPTIONS {
    indexConfig: {
        `fulltext.eventually_consistent`: true
    }
};
```

When `fulltext.eventually_consistent` is enabled, index changes are applied on a background thread as soon as possible rather than on the commit path. This can reduce index-update overhead during write transactions, but a search immediately after a write might not yet reflect the newly modified content.

If you need to wait for the index to update in tests or special workflows, Neo4j provides the `db.index.fulltext.awaitEventuallyConsistentIndexRefresh()` procedure. Do not call this procedure on normal search requests; it can block waiting for pending index updates.

Only enable eventual consistency when the business tolerates post-write search latency. If strict read-after-write consistency is required for full-text results, keep the default synchronous update mode or design an appropriate wait workflow.

## 15. Testing Full-Text Search and Score Mapping

Integration tests should run against a Neo4j version compatible with the Cypher syntax being used and confirm the index is `ONLINE` before checking results.

Cases to test:

1. Create several `Article` nodes with different titles, summaries, and contents.
2. Create the full-text index and wait for the `ONLINE` state.
3. Search with a term present in a title and confirm the matching article appears.
4. Search with a term appearing only in `content` to verify all declared properties are indexed.
5. Search with a quoted phrase and verify phrase-search behavior.
6. Verify results are sorted in descending score order.
7. Verify the DTO receives `slug`, `title`, `summary`, and `score` accurately.
8. Verify nullable properties are mapped safely in the `Neo4jClient` mapper.
9. Verify `limit` and `skip` do not return more elements than requested.
10. If eventual consistency is enabled, test index update lag and only await refresh in tests when necessary.
11. If supporting the legacy procedure, run separate integration tests against the corresponding Neo4j/Cypher 5 version.

Do not just check that the returned list is non-empty. Verify that the right nodes are returned, scores are finite numbers, ranking order is correct, and the DTO receives every field the API requires.

## 16. Common Pitfalls

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Query returns no results | Index is not `ONLINE`, wrong index name, or property not indexed | Check `SHOW FULLTEXT INDEXES`, labels/types, and property list. |
| Expecting Cypher to auto-select full-text index | Full-text indexes are not automatically chosen by the planner | Explicitly invoke `SEARCH` or the version-appropriate full-text procedure. |
| `SEARCH` is not recognized | Server/Cypher version does not support Cypher 25 SEARCH | Use the legacy procedure for older versions or upgrade server/Cypher configuration. |
| Full-text procedure reports deprecation | Using Cypher 25 on Neo4j 2026.10 or later | Migrate to `SEARCH ... FULLTEXT INDEX ... SCORE`. |
| DTO has null score | Query does not return `score`, alias differs from component name, or DTO mismatches record | Use `SCORE AS score` and keep the `score` alias consistent. |
| DTO does not receive node properties | DTO property names do not match domain properties or query does not return the node | Return the node in `RETURN` and align property/alias names. |
| Score interpreted as percentage | Misinterpreting Lucene relevance score | Treat score as a relative rank within the same search result set. |
| Newly written data missing from search | Index configured as eventually consistent or still populating | Check index configuration and await refresh when business/tests require it. |
| Paginated result order shifts on tied scores | Sorting only by score | Add a stable property as a secondary criterion in `ORDER BY`. |
| Query string behaves unexpectedly | User entered Lucene syntax such as `AND`, quotes, or property prefixes | Decide explicitly between plain search mode and advanced syntax; sanitize/handle query strings accordingly. |

## 17. Full-Text Search Implementation Workflow

1. Identify labels/types and text properties to search.
2. Create a full-text index with a stable name via migrations/schema deployment.
3. Choose an analyzer suited to the language and content characteristics; do not default to the English analyzer for all data.
4. Verify the index is `ONLINE` using `SHOW FULLTEXT INDEXES`.
5. For Neo4j 2026.09+ and Cypher 25, use `SEARCH ... FULLTEXT INDEX ... SCORE`; for older versions/Cypher 5, use the compatible procedure.
6. Return both the node and score in Cypher so SDN can map entity and DTO projections.
7. Use repository `@Query` + DTO projection when you need entity properties alongside score; use `Neo4jClient` when you want manual control over each record.
8. Bind query strings and limits with parameters; never concatenate user input into Cypher.
9. Limit results, sort by descending score, and add a stable secondary tiebreaker if needed.
10. Evaluate scores as relative ranks; never treat them as probabilities or compare them directly against scores from other search sources.
11. Enable eventual consistency only when index update latency is acceptable.
12. Test index state, results, scores, mapping, nulls, and Neo4j version compatibility.

## 18. Key Takeaways

Neo4j full-text indexes use Lucene to search tokens inside `STRING` properties on nodes or relationships and return a relevance `score`. Indexes must be created explicitly and invoked explicitly in Cypher. For Neo4j 2026.09 and later using Cypher 25, prefer `SEARCH ... FULLTEXT INDEX ... SCORE`; the `db.index.fulltext.queryNodes()` and `queryRelationships()` procedures target earlier versions or Cypher 5 and are deprecated in Cypher 25 as of 2026.10.

In Spring Data Neo4j, you can return nodes along with scores and use repository DTO projections so SDN maps domain properties and extra columns. When per-column control is needed, use `Neo4jClient.fetchAs(...).mappedBy(...)`. Keep aliases aligned with DTO component names, bind parameters separately, limit result counts, and treat scores as relative relevance within the same query. Check that the index is `ONLINE`, choose an appropriate analyzer, and weigh eventual consistency before shipping search to production.

## References

- [Neo4j Cypher Manual – Full-text indexes](https://neo4j.com/docs/cypher-manual/current/indexes/search-indexes/full-text-indexes/)
- [Neo4j Cypher Manual – Search index syntax](https://neo4j.com/docs/cypher-manual/current/indexes/syntax/)
- [Neo4j Operations Manual – Built-in full-text procedures](https://neo4j.com/docs/operations-manual/current/procedures/built-in-procedures/)
- [Spring Data Neo4j – Projections](https://docs.spring.io/spring-data/neo4j/reference/projections/sdn-projections.html)
- [Spring Data Neo4j – Neo4jClient FAQ](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
