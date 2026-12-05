# SearchResult, SearchResults, and scored results

## 1. Objectives and applicable versions

In the **Shared Data Types** chapter of the **Spring Data Commons** module, a search result may need to retain both the data and a score related to the query. Returning only entities or DTOs can cause the application to lose information needed for display, ranking, or result explanation.

Two types to recognize:

~~~java
org.springframework.data.domain.SearchResult
org.springframework.data.domain.SearchResults
~~~

These APIs were introduced in Spring Data Commons **4.0**. The examples assume the project is using a version line that supports them; do not copy these imports verbatim into a 3.x project and create custom classes with the same names to mask dependency errors. See [SearchResult Javadoc](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/SearchResult.html) and [SearchResults Javadoc](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/SearchResults.html).

After this lesson, you should be able to:

- Keep a content item and its Score together in a single result.
- Read the wrapper structure of a SearchResults collection properly.
- Map entities to DTOs without accidentally detaching scores.
- Choose the right ranking direction according to the score contract.
- Distinguish the number of returned elements from the total result count.
- Design a search adapter around the store's capabilities.
- Expose an HTTP response with clear semantics.

The examples use Java 17 or later. Most code constructs illustrative data in memory without assuming a specific database.

## 2. A result has two parts: content and score

Suppose searching for repository documentation returns:

| Document | Sample score |
| --- | --- |
| Repository fundamentals | 0.91 |
| Customizing repositories | 0.84 |
| Data auditing | 0.42 |

In this example, the application defines a higher score as more relevant. That is a policy of this illustrative score set, not a rule applicable to every type of score.

Structure to preserve:

~~~text
SearchResult<Article>
    |
    +-- content: Article
    |
    +-- score: Score
~~~

Avoid holding an independent List<Article> and List<Double> and pairing them by index. If just one of the two lists is filtered or re-sorted, scores can end up attached to the wrong documents.

The wrapper makes the data-score relationship explicit in the Java type system.

## 3. Creating and reading SearchResult<T>

Illustrative DTO:

~~~java
public record ArticleSummary(long id, String title) {
}
~~~

Creating a single result:

~~~java
import org.springframework.data.domain.Score;
import org.springframework.data.domain.SearchResult;

ArticleSummary article =
        new ArticleSummary(101L, "Repository fundamentals");

SearchResult<ArticleSummary> result =
        new SearchResult<>(article, Score.of(0.91));

ArticleSummary content = result.getContent();
Score score = result.getScore();

double numericValue = score.getValue();
~~~

There is an overload accepting double directly:

~~~java
SearchResult<ArticleSummary> result =
        new SearchResult<>(article, 0.91);
~~~

With the Score-accepting constructor, both content and score must be non-null. Constructors and accessors are documented in the [SearchResult API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/SearchResult.html).

Constructing objects in the example does not execute a search. The numbers 0.91 and 0.84 are merely fixtures to illustrate the processing flow, not scores computed by Commons from the title.

### 3.1. Score is more than a bare double

Score can hold a value alongside ScoringFunction metadata. A score created from a raw value alone does not carry the full algorithm definition; `Score.of(value)` uses an unspecified function. See the [Score API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/Score.html).

~~~java
String functionName =
        result.getScore().getFunction().getName();
~~~

The application should not infer a display policy solely from numericValue falling between 0 and 1.

A value of 0.91 does not inherently mean "91% certain to be right". To display probabilities or confidence labels, a separate contract and calibration method are required.

### 3.2. Score is query-scoped information

The same document can receive different scores for two different queries.

Therefore, do not put a fixed score field on an entity and treat it as a permanent relevance property of the document. If you need to store search history, design a record with query context, configuration version, and corresponding results.

A score attached to a single search run does not replace business attributes of the document.

## 4. SearchResults<T> holds a collection of scored results

~~~java
import java.util.List;

import org.springframework.data.domain.SearchResult;
import org.springframework.data.domain.SearchResults;

SearchResults<ArticleSummary> results = new SearchResults<>(
        List.of(
                new SearchResult<>(
                        new ArticleSummary(
                                101L, "Repository fundamentals"),
                        0.91),
                new SearchResult<>(
                        new ArticleSummary(
                                102L, "Customizing repositories"),
                        0.84)));
~~~

Important note on generics:

~~~text
SearchResults<ArticleSummary>
          |
          v
List<SearchResult<ArticleSummary>>
          |
          v
ArticleSummary + Score
~~~

`getContent()` returns the SearchResult items, not directly a List<ArticleSummary>.

### 4.1. Iterating over results

~~~java
for (SearchResult<ArticleSummary> hit : results) {
    ArticleSummary article = hit.getContent();
    double value = hit.getScore().getValue();

    System.out.println(
            article.title() + " -> " + value);
}
~~~

### 4.2. Scored stream vs. content-only stream

~~~java
List<SearchResult<ArticleSummary>> scored =
        results.stream().toList();

List<ArticleSummary> articles =
        results.contentStream().toList();
~~~

`stream()` keeps the wrapper; `contentStream()` unwraps it and streams only the content. The list returned by getContent is unmodifiable through that API. See the [SearchResults API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/SearchResults.html).

Only use contentStream when the task genuinely does not need scores. Once converted into List<ArticleSummary>, do not attempt to reattach scores by index from a source that may have changed.

Do not assume the entire object graph is immutable merely because the list is unmodifiable. If T is a mutable entity, the content itself can still hold mutable state.

### 4.3. Number of returned elements

~~~java
int returnedCount = results.getContent().size();
~~~

This is the number of results currently held in the object.

If the query was capped at 10 elements, a returnedCount of 10 does not prove there are only 10 matching documents across the entire index.

Do not name that number `totalElements` if the application does not have the corresponding total count.

## 5. Mapping content while keeping scores attached

Suppose the adapter returns a domain object:

~~~java
public record ArticleDocument(
        long id,
        String title,
        String body) {
}
~~~

A single hit:

~~~java
SearchResult<ArticleDocument> original =
        new SearchResult<>(
                new ArticleDocument(
                        101L,
                        "Repository fundamentals",
                        "Detailed content..."),
                0.91);

SearchResult<ArticleSummary> mapped = original.map(
        document -> new ArticleSummary(
                document.id(),
                document.title()));
~~~

Mapping targets the content; the score stays attached to the mapped result. To verify the API contract, see [SearchResult.map](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/SearchResult.html#map(java.util.function.Function)).

For the whole set:

~~~java
SearchResults<ArticleDocument> raw =
        new SearchResults<>(List.of(original));

SearchResults<ArticleSummary> summaries = raw.map(
        document -> new ArticleSummary(
                document.id(),
                document.title()));
~~~

This expresses that the application is reshaping the display data, not recomputing relevance.

### 5.1. Map is not a new search

If you drop body or rename DTO fields, the results are not automatically re-queried on the index.

If user-facing content is transformed in a way that alters search meaning, re-evaluate using the original score. Preserving the numeric value across map does not prove that score remains valid for arbitrary content transformations.

### 5.2. Do not use map as a filter

Map should produce a valid target content item for each element. Do not return null to mean "drop this result".

If you need to filter results in the application, use an explicit filter step and understand its impact on returned count, ordering, and result completeness.

## 6. Interpreting score according to scoring function and query contract

Some searches use similarity, while others use distance. Which direction is "better" is not determined solely by the field name score. Spring Data explains this in [Vector Search](https://docs.spring.io/spring-data/commons/reference/repositories/vector-search.html).

Illustrative example of two contracts:

| Contract | Document A | Document B | Better |
| --- | --- | --- | --- |
| Relevance score increasing with fit | 0.91 | 0.84 | A |
| Distance increasing with separation | 0.10 | 0.35 | A |

A descending sort applied to both tables would be right for the first table and wrong for the second.

### 6.1. Some functions have explicit names

ScoringFunction provides factories such as cosine, euclidean, dotProduct, and unspecified; the function name can be read via getName. See the [ScoringFunction API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/ScoringFunction.html).

~~~java
import org.springframework.data.domain.Score;
import org.springframework.data.domain.ScoringFunction;

Score annotatedScore = Score.of(
        0.91,
        ScoringFunction.cosine());
~~~

Creating a Score with a function does not run a cosine calculation on two vectors. It associates the value with a function context; the backend or computation layer must supply the actual value.

### 6.2. Normalized similarity is not a probability

Similarity is a Score subtype intended for similarity semantics normalized to the 0 to 1 range in the inspected factories. See the [Similarity API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/Similarity.html).

Even so, that does not turn the score into a probability that a result is correct.

Two systems both reporting normalized similarity do not necessarily yield the same result quality at a 0.8 threshold. Data, embeddings, index configuration, and search behavior still govern real-world meaning.

Therefore, a display threshold like "relevant result" must be evaluated on the application's data rather than chosen just because a number looks plausible.

## 7. Ranking, filtering, and limiting results

### 7.1. Sort only when you know the score direction

With the illustrative higher-is-better score set:

~~~java
import java.util.Comparator;
import java.util.List;

Comparator<SearchResult<ArticleSummary>> ranking =
        Comparator.<SearchResult<ArticleSummary>>comparingDouble(
                hit -> hit.getScore().getValue())
                .reversed()
                .thenComparingLong(
                        hit -> hit.getContent().id());

List<SearchResult<ArticleSummary>> ranked =
        results.stream()
                .sorted(ranking)
                .toList();
~~~

The secondary ID comparator provides a deterministic tie-breaker when two scores are equal within the processed set.

This code only reorders elements already brought into the application. It does not ask the backend to re-search the full dataset and cannot bring in documents absent from the result set.

For distance scores with a lower-is-better contract, the comparator must use the matching direction.

Do not assume a constructor accepting a List automatically understands score semantics, recomputes scores, or applies product ranking policies. The application and adapter must define the ordering source to preserve.

### 7.2. Do not use Sort by a domain field to guess score ordering

A property such as title or createdAt can be a domain sort criterion. Score, by contrast, can be search-time metadata rather than a property stored on the entity.

Therefore, do not assume `Sort.by("score")` is understood by every module as relevance ordering.

Check the specific module's search API and sorting rules. If you choose a different domain ordering, displayed results may no longer be prioritized by relevance as before.

### 7.3. Threshold filtering after taking top K

Example of an illustrative policy accepting scores of at least 0.8:

~~~java
List<SearchResult<ArticleSummary>> accepted =
        results.stream()
                .filter(hit ->
                        hit.getScore().getValue() >= 0.8)
                .toList();
~~~

This is a threshold for the active higher-is-better score set.

If the backend returns only top 10 and the application filters down to 3, do not infer that the entire index contains only 3 documents meeting the threshold. The local filter evaluated only the 10 returned results.

If the contract requires finding all results above a threshold or returning a specific maximum count, design the query/adapter accordingly around store capabilities.

### 7.4. Reranking requires a clear new score semantic

An application may apply a reranking step after retrieving candidates.

In that case, distinguish between:

- The score produced by the retrieval backend.
- The score produced by the reranker.
- The final order used for the response.

Do not overwrite the numeric value while still advertising it as the score from the old function or profile.

If the product needs to show both, build a DTO holding both metadata items separately rather than stuffing them into one ambiguous score field.

## 8. SearchResults is neither Page nor Slice

| Result type | Primary information |
| --- | --- |
| List<T> | Content, without a mandatory score layer |
| SearchResult<T> | Single content item paired with Score |
| SearchResults<T> | Collection of scored results |
| Page<T> | Content with pagination metadata and total count per Page contract |
| Slice<T> | A window with information about whether further results may exist |
| Window<T> | Results supporting corresponding scrolling mechanisms |

Do not call Page methods such as getTotalElements on a SearchResults.

If you need scored results paired with pagination, choose a supporting module API or an application envelope that reflects only real, available information.

Do not fabricate:

~~~text
totalElements = current top K element count
totalPages = 1
hasNext = false
~~~

just to fill every field of a pagination schema in the response.

A response capped at 10 results can simply report returnedCount and the requested limit. If no count or continuation token exists, do not invent them.

Spring Data's return-type catalog also notes that actual support depends on the storage module; an abstraction appearing in Commons does not make every query method work automatically. See [Repository query return types](https://docs.spring.io/spring-data/commons/reference/repositories/query-return-types-reference.html).

## 9. Service example using a search adapter

To keep the example independent of a specific store, define an application-owned port:

~~~java
import org.springframework.data.domain.SearchResults;
import org.springframework.data.domain.Vector;

public interface ArticleSearchPort {

    SearchResults<ArticleDocument> search(
            Vector queryVector,
            long tenantId,
            int limit);
}
~~~

This is an application interface, not a repository method for which Spring Data automatically derives an implementation just from the name search.

Two supporting abstractions:

~~~java
import org.springframework.data.domain.Vector;

public interface TextEmbeddingProvider {
    Vector embed(String text);
}
~~~

~~~java
public interface CurrentTenant {
    long requiredTenantId();
}
~~~

Service:

~~~java
import org.springframework.data.domain.SearchResults;
import org.springframework.data.domain.Vector;
import org.springframework.stereotype.Service;

@Service
public class ArticleSearchService {

    private final ArticleSearchPort searchPort;
    private final TextEmbeddingProvider embeddings;
    private final CurrentTenant currentTenant;

    public ArticleSearchService(
            ArticleSearchPort searchPort,
            TextEmbeddingProvider embeddings,
            CurrentTenant currentTenant) {

        this.searchPort = searchPort;
        this.embeddings = embeddings;
        this.currentTenant = currentTenant;
    }

    public SearchResults<ArticleSummary> search(
            String text, int limit) {

        if (text == null || text.isBlank()) {
            throw new IllegalArgumentException(
                    "Search query text must not be blank");
        }

        if (limit < 1 || limit > 50) {
            throw new IllegalArgumentException(
                    "limit must be between 1 and 50");
        }

        long tenantId = currentTenant.requiredTenantId();
        Vector vector = embeddings.embed(text.strip());

        SearchResults<ArticleDocument> matches =
                searchPort.search(vector, tenantId, limit);

        return matches.map(document ->
                new ArticleSummary(
                        document.id(),
                        document.title()));
    }
}
~~~

Place each public type in its own Java file in a real implementation. The example does not provide implementations of the adapter, embedding provider, or tenant context.

### 9.1. Responsibilities of the adapter

The implementation must select the API of a module capable of executing the required kind of search.

The adapter must clearly define:

- Which model/index the query vector is compatible with.
- Vector dimensions and representation compatible with the backend.
- Where tenant filtering and mandatory conditions are enforced.
- How the result limit is applied.
- What type of value score is, which function/profile it uses, and its ranking direction.
- Which result ordering is passed to the application.
- Whether total count or continuation metadata exists.

Commons provides the data types to hold results. It does not select an embedding model, create indexes, or guarantee that the backend supports vector search.

### 9.2. Data scope must not be entrusted to the client

The tenant must come from an authenticated context, not from taking a query parameter as proof of access rights.

Access-control filters must be applied within the adapter's query design. Fetching global top K and filtering by tenant in the application can drop valid tenant results and is not a complete data-isolation mechanism.

When testing, prove that neither the returned data nor response metadata leaks scope outside the user's permissions.

### 9.3. Creating fixtures does not replace real search

To illustrate the service, a test can return SearchResults constructed with List.of as shown earlier.

That fixture tests mapping and application flow. It does not prove the index is operational, scoring is accurate, or the store query configuration is valid.

Do not put a hardcoded score list into a production adapter and treat it as an equivalent search implementation.

## 10. Designing scored responses around an application contract

There is no need to make the HTTP contract depend directly on how a serializer reflects every getter of SearchResults or Score.

Example of an application-defined response:

~~~java
import java.util.List;

public record ArticleHit(
        ArticleSummary article,
        double score) {
}
~~~

~~~java
import java.util.List;

public record ArticleSearchResponse(
        List<ArticleHit> items,
        int returnedCount,
        String scoreProfile,
        boolean higherIsBetter) {
}
~~~

Mapper:

~~~java
import java.util.List;

import org.springframework.data.domain.SearchResults;

public final class ArticleSearchResponses {

    private ArticleSearchResponses() {
    }

    public static ArticleSearchResponse from(
            SearchResults<ArticleSummary> matches,
            String scoreProfile,
            boolean higherIsBetter) {

        List<ArticleHit> items = matches.stream()
                .map(hit -> new ArticleHit(
                        hit.getContent(),
                        hit.getScore().getValue()))
                .toList();

        return new ArticleSearchResponse(
                items,
                items.size(),
                scoreProfile,
                higherIsBetter);
    }
}
~~~

The two parameters scoreProfile and higherIsBetter must come from the defined endpoint/adapter policy. Do not let the client supply them or infer them from a single numeric value.

Example JSON for the illustrative score set:

~~~json
{
  "items": [
    {
      "article": {
        "id": 101,
        "title": "Repository fundamentals"
      },
      "score": 0.91
    },
    {
      "article": {
        "id": 102,
        "title": "Customizing repositories"
      },
      "score": 0.84
    }
  ],
  "returnedCount": 2,
  "scoreProfile": "article-demo-v1",
  "higherIsBetter": true
}
~~~

`article-demo-v1` is an illustrative application contract label. It is not a function name or built-in Spring Data constant.

Do not put `totalElements: 2` in this example because the code only knows it is returning two elements.

If an endpoint mixes multiple heterogeneous score types, a single response-level label may be insufficient. Design appropriate per-item metadata or normalize under a tested policy.

## 11. Comparisons to avoid

### 11.1. Comparing scores from two queries without shared context

A score of 0.9 for query A and 0.8 for query B does not prove result A is "better" in product terms.

Query context, candidate pools, models, and configurations may differ. Ranking is meaningful primarily within the defined contract of a given search run.

### 11.2. Mixing scores from two backends and sorting directly

If one source returns distance while another returns similarity, sorting all numeric values in one direction corrupts the meaning.

Even when directions match, scales may not be comparable. A federated system needs an explicit fusion or reranking policy.

Do not divide by the maximum score in a batch and treat that as reliable normalization across queries.

### 11.3. Using unevaluated thresholds

An illustrative threshold of 0.8 is not a universal default of Spring Data or all embedding models.

When changing models, indexes, or scoring profiles, application thresholds may need re-evaluation against representative data.

### 11.4. Treating empty results as infrastructure errors or vice versa

An empty SearchResults can be a valid search outcome.

Connection failures, timeouts, or configuration errors should not be caught and turned into an empty SearchResults merely to return HTTP 200.

The application layer must distinguish "searched and found no matches" from "could not execute search".

## 12. Testing content, scores, and metadata

### 12.1. Verifying map preserves content-score pairs

~~~java
SearchResult<ArticleDocument> original =
        new SearchResult<>(
                new ArticleDocument(
                        101L,
                        "Repository fundamentals",
                        "Content..."),
                0.91);

SearchResult<ArticleSummary> mapped =
        original.map(document ->
                new ArticleSummary(
                        document.id(),
                        document.title()));

assertEquals(101L, mapped.getContent().id());
assertEquals("Repository fundamentals",
        mapped.getContent().title());
assertEquals(original.getScore(), mapped.getScore());
~~~

This snippet assumes the corresponding assertion imports. It verifies mapping, not the quality of scores produced by a backend.

### 12.2. Testing the empty case

~~~java
SearchResults<ArticleSummary> empty =
        new SearchResults<>(List.of());

ArticleSearchResponse response =
        ArticleSearchResponses.from(
                empty, "article-demo-v1", true);

assertEquals(0, response.returnedCount());
assertTrue(response.items().isEmpty());
~~~

The response does not need to fake a page with an ungrounded total count or hasNext flag.

### 12.3. Test matrix

| Group | What to verify |
| --- | --- |
| Mapping | Each element's id/title stays paired with its exact Score |
| Multiple results | Content and score lists are not separated and mismatched by index |
| Tied scores | Secondary ordering policy exists if contract requires determinism |
| Score direction | Higher-is-better and lower-is-better do not share a wrong comparator |
| Empty results | Not mistaken for a query error |
| Backend errors | Not turned into a successful empty result |
| Limits | returnedCount is not advertised as the total across the entire index |
| Scope | Users cannot see data outside their tenant/access permissions |
| Query/index | Vector, function, and adapter configuration align |
| Response | Does not leak body or internal fields absent from DTO |
| Config upgrades | Profile/thresholds are re-evaluated upon relevant changes |

Mock ports are useful for testing the service. Integration tests against the store verify the actual query path and metadata. Evaluating search quality on a representative dataset is yet another task distinct from those two test layers.

## 13. Common mistakes

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Import does not exist | Using 4.0 API on older dependencies | Choose a version stack supporting that API |
| getContent assigned to wrong generic | Confusing List<SearchResult<T>> with List<T> | Read the right wrapper type |
| Response loses scores | Using contentStream too early | Keep SearchResult until DTO construction |
| Scores attached to wrong documents | Separating content and score into two lists | Keep them in the same object |
| Distance results appear reversed | Always sorting scores descending | Apply direction matching the score contract |
| UI shows 91% confidence | Treating score as probability | Document the real meaning and scale |
| Returning total equal to top K | Confusing current subset with total matches | Use returnedCount or real total metadata |
| Repository fails to execute query | Inferring store capability from Commons types | Use a module-supported API |
| Tenant results missing or out of scope | Improper post-filtering after global retrieval | Enforce scoping inside the search path |
| Model changed while keeping old threshold | Threshold no longer calibrated | Manage scoring profiles and evaluate quality |
| Response leaks internal model details | Serializing library types directly | Use an application-contract DTO |

## 14. Practice exercises

1. Create three SearchResult<ArticleDocument> items with sample scores and group them into SearchResults.
2. Iterate over both content and Score, then compare stream with contentStream.
3. Map to ArticleSummary and verify each score stays paired with the right document.
4. Design one higher-is-better policy and one lower-is-better distance policy.
5. Check ordering when two scores are equal.
6. Build a response with returnedCount and scoreProfile without inventing a total count.
7. Define a search port and describe which store implementation will provide it.
8. Verify tenant scope and result limits according to the adapter contract.
9. Explain why a score is not a probability and why top K is not a total count.
10. Distinguish mapping tests, query integration tests, and search-quality evaluation.

The exercise is complete when you keep **content-score pairs intact**, interpret **scores in context**, and expose **precisely the metadata that the search path actually provides**.
