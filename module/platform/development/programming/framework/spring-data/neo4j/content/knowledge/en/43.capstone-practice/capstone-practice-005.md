# Writing Multi-Step Queries, Projections, and Pagination

In this capstone, you will build a movie catalog search feature on a Neo4j graph. A request can filter movies by title, genre, and release year range; the result must include lists of genres and actors while returning each movie only once. The API also needs to return the total count of matching results for UI pagination. A detail endpoint will aggregate a movie's actors, directors, and genres.

This lab combines three core Spring Data Neo4j (SDN) skills: writing multi-step Cypher with WITH and OPTIONAL MATCH, projecting graphs into DTOs containing only necessary data, and paginating after grouping by the root node. We will build queries, repositories, services, controllers, and integration tests around one cohesive requirement.

## 1. Goals and Deliverables

You are building a Movie Catalog API for a movie discovery and streaming application. The graph stores movies, production crew, and genres:

~~~mermaid
graph LR
    P1[Person: An] -->|ACTED_IN| M1[Movie: The Graph]
    P2[Person: Binh] -->|ACTED_IN| M1
    P3[Person: Lan] -->|DIRECTED| M1
    M1 -->|IN_GENRE| G1[Genre: Sci-Fi]
    M1 -->|IN_GENRE| G2[Genre: Drama]
    P1 -->|ACTED_IN| M2[Movie: Query Paths]
    P3 -->|DIRECTED| M3[Movie: Graph Stories]
    M2 -->|IN_GENRE| G1
    M3 -->|IN_GENRE| G2
~~~

When complete, the application must provide:

1. An endpoint searching movies by title, genre, fromYear, and toYear.
2. Results containing movieId, title, released, genreNames, and actorNames.
3. Each movie appearing only once even with multiple actors and genres.
4. Deterministic pagination ordered by released descending, movieId ascending.
5. An accurate total count of matching movies via a count query.
6. A movie detail endpoint returning actors, directors, and genres in one DTO.
7. An endpoint recommending other movies based on shared actors.
8. Integration tests proving queries, projections, counts, and pagination work together.

Sample endpoints:

| Method | URL | Purpose |
|---|---|---|
| GET | /api/movies?genre=Sci-Fi&page=0&size=10 | Search movies and paginate |
| GET | /api/movies/M-01 | View details of a movie |
| GET | /api/movies/M-01/similar?limit=5 | Find movies with shared actors |

## 2. Graph Design and Data Rules

The capstone uses three labels and three relationship types:

| Component | Key properties | Meaning |
|---|---|---|
| Person | personId, name, born | Actor or director |
| Movie | movieId, title, released | Movie |
| Genre | name | Movie genre |
| ACTED_IN | — | Person acted in Movie |
| DIRECTED | — | Person directed Movie |
| IN_GENRE | — | Movie belongs to Genre |

Relationship directions are standardized as follows:

- Person -[:ACTED_IN]-> Movie
- Person -[:DIRECTED]-> Movie
- Movie -[:IN_GENRE]-> Genre

Set uniqueness constraints for business keys:

~~~cypher
CREATE CONSTRAINT person_id IF NOT EXISTS
FOR (p:Person) REQUIRE p.personId IS UNIQUE;

CREATE CONSTRAINT movie_id IF NOT EXISTS
FOR (m:Movie) REQUIRE m.movieId IS UNIQUE;

CREATE CONSTRAINT genre_name IF NOT EXISTS
FOR (g:Genre) REQUIRE g.name IS UNIQUE;
~~~

Constraints protect uniqueness when multiple requests create data concurrently. Repositories use the business ID as `@Id`; in this capstone IDs are application-assigned, so entities do not use `@GeneratedValue`.

## 3. Creating Sample Data

Run the following Cypher on the database used for the lab:

~~~cypher
MERGE (an:Person {personId: 'P-01'})
SET an.name = 'An', an.born = 1988
MERGE (binh:Person {personId: 'P-02'})
SET binh.name = 'Binh', binh.born = 1990
MERGE (chi:Person {personId: 'P-03'})
SET chi.name = 'Chi', chi.born = 1985
MERGE (lan:Person {personId: 'P-04'})
SET lan.name = 'Lan', lan.born = 1978
MERGE (minh:Person {personId: 'P-05'})
SET minh.name = 'Minh', minh.born = 1980

MERGE (scifi:Genre {name: 'Sci-Fi'})
MERGE (drama:Genre {name: 'Drama'})

MERGE (m1:Movie {movieId: 'M-01'})
SET m1.title = 'The Graph', m1.released = 2024
MERGE (m2:Movie {movieId: 'M-02'})
SET m2.title = 'Query Paths', m2.released = 2022
MERGE (m3:Movie {movieId: 'M-03'})
SET m3.title = 'Graph Stories', m3.released = 2025
MERGE (m4:Movie {movieId: 'M-04'})
SET m4.title = 'Pattern Lab', m4.released = 2021

MERGE (an)-[:ACTED_IN]->(m1)
MERGE (binh)-[:ACTED_IN]->(m1)
MERGE (lan)-[:DIRECTED]->(m1)
MERGE (m1)-[:IN_GENRE]->(scifi)
MERGE (m1)-[:IN_GENRE]->(drama)

MERGE (an)-[:ACTED_IN]->(m2)
MERGE (minh)-[:DIRECTED]->(m2)
MERGE (m2)-[:IN_GENRE]->(scifi)

MERGE (binh)-[:ACTED_IN]->(m3)
MERGE (chi)-[:ACTED_IN]->(m3)
MERGE (lan)-[:DIRECTED]->(m3)
MERGE (m3)-[:IN_GENRE]->(drama)

MERGE (minh)-[:DIRECTED]->(m4)
MERGE (m4)-[:IN_GENRE]->(drama);
~~~

The dataset is designed intentionally:

- M-01 has two actors and two genres to test multi-relationship cases.
- M-02 and M-03 share actors with M-01 to test recommendations.
- M-04 has no actors to test OPTIONAL MATCH.
- M-01 was released in 2024; M-02 in 2022; M-03 in 2025; M-04 in 2021.

Verify the graph:

~~~cypher
MATCH (m:Movie)
OPTIONAL MATCH (p:Person)-[:ACTED_IN]->(m)
WITH m, collect(DISTINCT p.name) AS actors
OPTIONAL MATCH (m)-[:IN_GENRE]->(g:Genre)
RETURN m.movieId AS movieId,
       m.title AS title,
       actors,
       collect(DISTINCT g.name) AS genres
ORDER BY movieId;
~~~

## 4. Declaring Entities and DTO Projections

The Movie entity is the repository's aggregate root:

~~~java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Movie")
public class Movie {

    @Id
    private String movieId;

    private String title;

    private Integer released;

    protected Movie() {
    }

    public Movie(String movieId, String title, Integer released) {
        this.movieId = movieId;
        this.title = title;
        this.released = released;
    }

    public String getMovieId() { return movieId; }
    public String getTitle() { return title; }
    public Integer getReleased() { return released; }
}
~~~

The entity only declares Movie's own properties. Read endpoints use custom Cypher to retrieve required relationships instead of loading the entire graph into the entity.

DTO for search results:

~~~java
import java.util.List;

public record MovieSearchRow(
        String movieId,
        String title,
        Integer released,
        List<String> genreNames,
        List<String> actorNames) {
}
~~~

The first three properties correspond to the Movie domain entity. The last two properties are additional values returned by the custom query. With DTO projections in SDN, extra property names must match the aliases in the Cypher record exactly; simple types and collections of simple types are supported, whereas Maps are not supported by this DTO projection mechanism.

DTO for the detail page:

~~~java
import java.util.List;

public record MovieDetailRow(
        String movieId,
        String title,
        Integer released,
        List<String> genreNames,
        List<String> directorNames,
        List<String> actorNames) {
}
~~~

DTO for recommendations:

~~~java
import java.util.List;

public record SimilarMovieRow(
        String movieId,
        String title,
        Integer released,
        Long sharedActorCount,
        List<String> sharedActorNames,
        List<String> genreNames) {
}
~~~

These DTOs are read models. Do not use them as entities to write back to the graph; they only hold data for a specific read use case.

## 5. Writing a Multi-Step Search Query

The search requirements are:

- Filter Movies whose title contains the search string, case-insensitively.
- Filter by release year range if provided by the user.
- Filter by genre if provided by the user.
- Return each Movie once with its list of genres and actors.
- Sort first, then apply pagination.

Query:

~~~cypher
MATCH (m:Movie)
WHERE ($title IS NULL OR toLower(m.title) CONTAINS toLower($title))
  AND ($fromYear IS NULL OR m.released >= $fromYear)
  AND ($toYear IS NULL OR m.released <= $toYear)

OPTIONAL MATCH (m)-[:IN_GENRE]->(g:Genre)
WITH m, collect(DISTINCT g.name) AS genreNames
WHERE $genre IS NULL
   OR any(name IN genreNames WHERE toLower(name) = toLower($genre))

OPTIONAL MATCH (m)<-[:ACTED_IN]-(actor:Person)
WITH m,
     genreNames,
     collect(DISTINCT actor.name) AS actorNames

RETURN m, genreNames, actorNames
ORDER BY m.released DESC, m.movieId ASC
SKIP $skip
LIMIT $limit;
~~~

### 5.1. Reading Each Step of the Query

**Step 1 — MATCH and filter Movie properties**

~~~cypher
MATCH (m:Movie)
WHERE ($title IS NULL OR toLower(m.title) CONTAINS toLower($title))
  AND ($fromYear IS NULL OR m.released >= $fromYear)
  AND ($toYear IS NULL OR m.released <= $toYear)
~~~

At this step each row represents one Movie. Conditions use nullable parameters to support optional filters. The service should convert blank strings to null so an empty search string does not match every title.

**Step 2 — Fetch genres and group by movie**

~~~cypher
OPTIONAL MATCH (m)-[:IN_GENRE]->(g:Genre)
WITH m, collect(DISTINCT g.name) AS genreNames
~~~

OPTIONAL MATCH keeps a Movie even if it has no Genre. When no g node is found, g.name is null; collect skips nulls so genreNames is an empty list. WITH ends genre expansion and collapses all genres into one row per Movie.

**Step 3 — Filter by the collected genre list**

~~~cypher
WHERE $genre IS NULL
   OR any(name IN genreNames WHERE toLower(name) = toLower($genre))
~~~

This condition sits after WITH because genreNames exists only at that point. Filtering on g.name before grouping would filter individual relationship rows and drop the movie's remaining genres from the returned list.

**Step 4 — Fetch actors after genres are grouped**

~~~cypher
OPTIONAL MATCH (m)<-[:ACTED_IN]-(actor:Person)
WITH m,
     genreNames,
     collect(DISTINCT actor.name) AS actorNames
~~~

The query expands actors after grouping genres. Thus, the actor list does not cross-multiply with the genre list. DISTINCT removes duplicate names if the graph has multiple relationships pointing to the same person.

**Step 5 — Return the root node and extra values**

~~~cypher
RETURN m, genreNames, actorNames
ORDER BY m.released DESC, m.movieId ASC
SKIP $skip
LIMIT $limit
~~~

The query returns node m so SDN maps domain properties into the DTO; genreNames and actorNames are additional projected properties. The sort includes movieId as a tie-breaker so movies from the same year have a deterministic order.

### 5.2. Why Not MATCH Every Relationship at Once?

A naive query might write:

~~~cypher
MATCH (m:Movie)
OPTIONAL MATCH (m)<-[:ACTED_IN]-(actor:Person)
OPTIONAL MATCH (m)-[:IN_GENRE]->(genre:Genre)
RETURN m,
       collect(actor.name) AS actorNames,
       collect(genre.name) AS genreNames;
~~~

If a movie has 3 actors and 2 genres, two consecutive OPTIONAL MATCH clauses generate up to 6 intermediate rows for that movie. When collecting, actor and genre names can repeat. Using `collect(DISTINCT ...)` eliminates duplicates in the output, yet the query still creates and processes unnecessary Cartesian product rows.

Separating branches with WITH and aggregating after each branch keeps cardinality under control:

~~~mermaid
flowchart TD
    A[MATCH Movie] --> B[OPTIONAL MATCH Genre]
    B --> C[WITH Movie + collect genres]
    C --> D[Filter genre]
    D --> E[OPTIONAL MATCH Actor]
    E --> F[WITH Movie + genres + collect actors]
    F --> G[RETURN DTO row]
    G --> H[ORDER BY / SKIP / LIMIT]
~~~

### 5.3. Role of WITH

WITH serves three important purposes:

- Passes needed variables into the next query stage.
- Groups or computes aggregations such as count, collect, max, and avg.
- Filters intermediate results using WHERE after aggregation.

Variables not listed in WITH go out of scope for subsequent query parts. For instance, writing `WITH m, collect(g.name) AS genreNames` drops any earlier `actor` variable (if present) from later stages.

## 6. Writing the Corresponding Count Query

When a repository returns Page, SDN needs the total number of matches to populate totalElements and totalPages. The count query must apply the exact same filters as the page query:

~~~cypher
MATCH (m:Movie)
WHERE ($title IS NULL OR toLower(m.title) CONTAINS toLower($title))
  AND ($fromYear IS NULL OR m.released >= $fromYear)
  AND ($toYear IS NULL OR m.released <= $toYear)

OPTIONAL MATCH (m)-[:IN_GENRE]->(g:Genre)
WITH m, collect(DISTINCT g.name) AS genreNames
WHERE $genre IS NULL
   OR any(name IN genreNames WHERE toLower(name) = toLower($genre))

RETURN count(m);
~~~

The count query does not need to expand ACTED_IN relationships because actorNames is not part of the filter. After WITH, only one row remains per Movie, so `count(m)` equals the number of matching movies. Omitting the genre-grouping step or counting after a multi-relationship expansion can inflate the count above the actual Movie count.

Keep filter and count queries in sync. If the page query includes a genre filter while the count query forgets it, page content might show 2 movies while totalElements reports 4.

## 7. Repository with Page and DTO Projections

The repository combines the page query and count query:

~~~java
import java.util.Optional;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface MovieRepository extends Neo4jRepository<Movie, String> {

    @Query(
        value = """
            MATCH (m:Movie)
            WHERE ($title IS NULL OR toLower(m.title) CONTAINS toLower($title))
              AND ($fromYear IS NULL OR m.released >= $fromYear)
              AND ($toYear IS NULL OR m.released <= $toYear)
            OPTIONAL MATCH (m)-[:IN_GENRE]->(g:Genre)
            WITH m, collect(DISTINCT g.name) AS genreNames
            WHERE $genre IS NULL
               OR any(name IN genreNames WHERE toLower(name) = toLower($genre))
            OPTIONAL MATCH (m)<-[:ACTED_IN]-(actor:Person)
            WITH m, genreNames, collect(DISTINCT actor.name) AS actorNames
            RETURN m, genreNames, actorNames
            ORDER BY m.released DESC, m.movieId ASC
            SKIP $skip
            LIMIT $limit
            """,
        countQuery = """
            MATCH (m:Movie)
            WHERE ($title IS NULL OR toLower(m.title) CONTAINS toLower($title))
              AND ($fromYear IS NULL OR m.released >= $fromYear)
              AND ($toYear IS NULL OR m.released <= $toYear)
            OPTIONAL MATCH (m)-[:IN_GENRE]->(g:Genre)
            WITH m, collect(DISTINCT g.name) AS genreNames
            WHERE $genre IS NULL
               OR any(name IN genreNames WHERE toLower(name) = toLower($genre))
            RETURN count(m)
            """
    )
    Page<MovieSearchRow> search(
        @Param("title") String title,
        @Param("genre") String genre,
        @Param("fromYear") Integer fromYear,
        @Param("toYear") Integer toYear,
        Pageable pageable
    );

    @Query("""
        MATCH (m:Movie {movieId: $movieId})
        OPTIONAL MATCH (m)-[:IN_GENRE]->(g:Genre)
        WITH m, collect(DISTINCT g.name) AS genreNames
        OPTIONAL MATCH (m)<-[:DIRECTED]-(director:Person)
        WITH m, genreNames, collect(DISTINCT director.name) AS directorNames
        OPTIONAL MATCH (m)<-[:ACTED_IN]-(actor:Person)
        WITH m, genreNames, directorNames,
             collect(DISTINCT actor.name) AS actorNames
        RETURN m, genreNames, directorNames, actorNames
        """)
    Optional<MovieDetailRow> findDetailByMovieId(
        @Param("movieId") String movieId
    );

    @Query("""
        MATCH (source:Movie {movieId: $movieId})
              <-[:ACTED_IN]-(shared:Person)-[:ACTED_IN]->(candidate:Movie)
        WHERE candidate <> source
        WITH candidate,
             count(DISTINCT shared) AS sharedActorCount,
             collect(DISTINCT shared.name) AS sharedActorNames
        OPTIONAL MATCH (candidate)-[:IN_GENRE]->(genre:Genre)
        WITH candidate, sharedActorCount, sharedActorNames,
             collect(DISTINCT genre.name) AS genreNames
        RETURN candidate,
               sharedActorCount,
               sharedActorNames,
               genreNames
        ORDER BY sharedActorCount DESC,
                 candidate.released DESC,
                 candidate.movieId ASC
        LIMIT $limit
        """)
    List<SimilarMovieRow> findSimilarMovies(
        @Param("movieId") String movieId,
        @Param("limit") int limit
    );
}
~~~

Notes:

- Custom queries using Pageable must explicitly include both `$skip` and `$limit` parameters in Cypher.
- With Page, a `countQuery` is required to compute the total result count accurately.
- Pageable passed to a custom query should use `Sort.unsorted()`; the query itself declares a deterministic ORDER BY, and SDN does not apply Pageable sorting automatically to this pattern.
- Do not pass Pageable together with a separate Sort or Limit on the same method; Pageable already carries pagination and sort metadata.
- The query returns the root node m/candidate alongside extra values so SDN can map the DTO projection.
- Aliases `genreNames`, `actorNames`, `directorNames`, and `sharedActorCount` must match the record property names exactly.

## 8. Pagination from Service and Controller

Do not let clients pass arbitrary page sizes. The service must validate non-negative page numbers and cap size to protect the database:

~~~java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.util.StringUtils;

@Service
public class MovieCatalogService {

    private static final int MAX_PAGE_SIZE = 100;

    private final MovieRepository movieRepository;

    public MovieCatalogService(MovieRepository movieRepository) {
        this.movieRepository = movieRepository;
    }

    @Transactional(readOnly = true)
    public MoviePageResponse search(
            String title,
            String genre,
            Integer fromYear,
            Integer toYear,
            int page,
            int size) {

        if (page < 0) {
            throw new IllegalArgumentException("page must be zero or greater");
        }
        if (size < 1 || size > MAX_PAGE_SIZE) {
            throw new IllegalArgumentException("size must be between 1 and 100");
        }
        if (fromYear != null && toYear != null && fromYear > toYear) {
            throw new IllegalArgumentException("fromYear must not exceed toYear");
        }

        String normalizedTitle = StringUtils.hasText(title) ? title.trim() : null;
        String normalizedGenre = StringUtils.hasText(genre) ? genre.trim() : null;

        Pageable pageable = PageRequest.of(page, size, Sort.unsorted());
        Page<MovieSearchRow> result = movieRepository.search(
            normalizedTitle,
            normalizedGenre,
            fromYear,
            toYear,
            pageable
        );

        return new MoviePageResponse(
            result.getContent(),
            result.getNumber(),
            result.getSize(),
            result.getTotalElements(),
            result.getTotalPages(),
            result.hasNext()
        );
    }
}
~~~

Pagination response DTO:

~~~java
import java.util.List;

public record MoviePageResponse(
        List<MovieSearchRow> content,
        int page,
        int size,
        long totalElements,
        int totalPages,
        boolean hasNext) {
}
~~~

Controller:

~~~java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/movies")
public class MovieController {

    private final MovieCatalogService movieCatalogService;

    public MovieController(MovieCatalogService movieCatalogService) {
        this.movieCatalogService = movieCatalogService;
    }

    @GetMapping
    public MoviePageResponse search(
            @RequestParam(required = false) String title,
            @RequestParam(required = false) String genre,
            @RequestParam(required = false) Integer fromYear,
            @RequestParam(required = false) Integer toYear,
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "20") int size) {

        return movieCatalogService.search(
            title, genre, fromYear, toYear, page, size
        );
    }
}
~~~

Example request:

~~~http
GET /api/movies?genre=Sci-Fi&page=0&size=10
~~~

Response format:

~~~json
{
  "content": [
    {
      "movieId": "M-01",
      "title": "The Graph",
      "released": 2024,
      "genreNames": ["Sci-Fi", "Drama"],
      "actorNames": ["An", "Binh"]
    },
    {
      "movieId": "M-02",
      "title": "Query Paths",
      "released": 2022,
      "genreNames": ["Sci-Fi"],
      "actorNames": ["An"]
    }
  ],
  "page": 0,
  "size": 10,
  "totalElements": 2,
  "totalPages": 1,
  "hasNext": false
}
~~~

In a real application, map invalid parameter errors to HTTP 400 via validation or an exception handler. Never return stack traces or internal Cypher to clients.

## 9. Detail Query: Aggregating Multiple Relationship Branches

The detail endpoint needs lists of genres, directors, and actors. The three relationship branches must be collected sequentially:

~~~cypher
MATCH (m:Movie {movieId: $movieId})

OPTIONAL MATCH (m)-[:IN_GENRE]->(g:Genre)
WITH m, collect(DISTINCT g.name) AS genreNames

OPTIONAL MATCH (m)<-[:DIRECTED]-(director:Person)
WITH m, genreNames,
     collect(DISTINCT director.name) AS directorNames

OPTIONAL MATCH (m)<-[:ACTED_IN]-(actor:Person)
WITH m, genreNames, directorNames,
     collect(DISTINCT actor.name) AS actorNames

RETURN m, genreNames, directorNames, actorNames;
~~~

This query illustrates a key rule: each relationship branch is aggregated before opening the next branch. If a movie has no actors or directors, OPTIONAL MATCH still preserves the movie and the corresponding collection is an empty list.

Service:

~~~java
@Transactional(readOnly = true)
public MovieDetailRow findDetail(String movieId) {
    return movieRepository.findDetailByMovieId(movieId)
        .orElseThrow(() -> new MovieNotFoundException(movieId));
}
~~~

Add this method to MovieCatalogService from the pagination section; it is a read operation so it can use the same read-only transaction boundary.

The controller can expose the endpoint:

~~~java
@GetMapping("/{movieId}")
public MovieDetailRow getDetail(@PathVariable String movieId) {
    return movieCatalogService.findDetail(movieId);
}
~~~

MovieNotFoundException is an application-defined exception and should map to HTTP 404. The detail DTO contains neither full Person nor Genre entities; it carries only the movie's name/ID and the scalar lists needed for display.

## 10. Recommendation Query: Finding Movies with Shared Actors

Another graph-oriented requirement is recommending movies that share actors with the currently viewed movie:

~~~cypher
MATCH (source:Movie {movieId: $movieId})
      <-[:ACTED_IN]-(shared:Person)-[:ACTED_IN]->(candidate:Movie)
WHERE candidate <> source

WITH candidate,
     count(DISTINCT shared) AS sharedActorCount,
     collect(DISTINCT shared.name) AS sharedActorNames

OPTIONAL MATCH (candidate)-[:IN_GENRE]->(genre:Genre)
WITH candidate, sharedActorCount, sharedActorNames,
     collect(DISTINCT genre.name) AS genreNames

RETURN candidate,
       sharedActorCount,
       sharedActorNames,
       genreNames
ORDER BY sharedActorCount DESC,
         candidate.released DESC,
         candidate.movieId ASC
LIMIT $limit;
~~~

The query performs these steps:

1. Traverse backward from the source movie to its actors.
2. Traverse from those actors to other movies.
3. Exclude the source movie.
4. Aggregate shared actor count and names per candidate movie.
5. Fetch each candidate's genres.
6. Sort by shared actor count, release year, and ID.
7. Limit the number of results.

Notice how `WITH candidate, ...` produces one row per recommended movie before fetching genres. Without grouping first, candidates with multiple shared actors and genres would fan out.

The service can restrict limit to between 1 and 20 and call the repository:

~~~java
@Transactional(readOnly = true)
public List<SimilarMovieRow> findSimilar(String movieId, int limit) {
    if (limit < 1 || limit > 20) {
        throw new IllegalArgumentException("limit must be between 1 and 20");
    }
    return movieRepository.findSimilarMovies(movieId, limit);
}
~~~

Add the recommendation endpoint to MovieController:

~~~java
import java.util.List;

@GetMapping("/{movieId}/similar")
public List<SimilarMovieRow> getSimilar(
        @PathVariable String movieId,
        @RequestParam(defaultValue = "5") int limit) {
    return movieCatalogService.findSimilar(movieId, limit);
}
~~~

## 11. When to Choose Page, Slice, or List?

| Return type | Metadata | Count query | When to use |
|---|---|---|---|
| Page<T> | Total elements, total pages, current page | Requires separate count query with custom queries | UI needs to display total page count |
| Slice<T> | Whether a next page exists | No count query needed | Infinite scrolling or "load more" pagination |
| List<T> | List only | No Page metadata created | Small, fixed-limit result sets |
| Flux<T> | Stream of elements | Streaming via reactive driver | Reactive processing or large streamed datasets |

With custom Cypher returning Slice, the query still needs `$skip` and `$limit`, a deterministic ORDER BY, and an unsorted Pageable. SDN determines whether a next page exists by fetching one extra element. With Page, you must declare a separate `countQuery`. Count queries can be costly on complex filters or large graphs; request totals only when the UI genuinely needs them.

## 12. Deterministic Pagination and Performance

### 12.1. Always Use Deterministic Ordering

Never paginate a query without ORDER BY. When multiple movies share the same released year, sorting only by year can still produce unstable order across requests. Add a business ID as a tie-breaker:

~~~cypher
ORDER BY m.released DESC, m.movieId ASC
~~~

### 12.2. Paginate After Aggregating by Root Node

In this capstone, each final row represents one Movie. SKIP/LIMIT sits after the aggregating WITH clauses so pagination counts movies, not intermediate actor/genre rows.

Placing SKIP/LIMIT before collecting relationships lets a movie with many relationships consume multiple slots, causing a page to return fewer movies than expected.

### 12.3. Large Offsets Are Expensive

Large SKIP values force the database to walk past earlier rows to locate the slice to return. At very high page numbers, offset pagination becomes slow. An alternative is keyset pagination based on the sort keys of the previous page's last item.

For example, when ordering by released descending and movieId ascending, the next page after cursor `(lastReleased, lastMovieId)` filters with:

~~~cypher
MATCH (m:Movie)
WHERE m.released < $lastReleased
   OR (m.released = $lastReleased AND m.movieId > $lastMovieId)
RETURN m
ORDER BY m.released DESC, m.movieId ASC
LIMIT $limit;
~~~

This example assumes released is non-null. If the dataset allows null release years, define null ordering explicitly and encode null state in the cursor. Keyset pagination avoids skipping prior pages' rows, though the API must store and return cursors instead of page numbers.

### 12.4. Keep Count Queries Simple

The count query should count only root Movies matching the filter. Do not collect actorNames if the actor list is not used in filtering. Never use `COUNT(*)` after expanding multiple relationships unless rows have already been collapsed to one row per Movie.

## 13. Integration Testing

Tests must run against a Neo4j test database configured for the Spring context, such as Test Harness or Testcontainers. Fixture data should mirror the capstone structure.

Example repository test:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.data.neo4j.DataNeo4jTest;
import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

@DataNeo4jTest
class MovieRepositoryCapstoneTest {

    @Autowired
    MovieRepository movieRepository;

    @Autowired
    Neo4jClient neo4jClient;

    @BeforeEach
    void createFixture() {
        neo4jClient.query("""
            CREATE (an:Person {personId: 'P-01', name: 'An'})
            CREATE (binh:Person {personId: 'P-02', name: 'Binh'})
            CREATE (chi:Person {personId: 'P-03', name: 'Chi'})
            CREATE (lan:Person {personId: 'P-04', name: 'Lan'})
            CREATE (minh:Person {personId: 'P-05', name: 'Minh'})
            CREATE (scifi:Genre {name: 'Sci-Fi'})
            CREATE (drama:Genre {name: 'Drama'})
            CREATE (m1:Movie {movieId: 'M-01', title: 'The Graph', released: 2024})
            CREATE (m2:Movie {movieId: 'M-02', title: 'Query Paths', released: 2022})
            CREATE (m3:Movie {movieId: 'M-03', title: 'Graph Stories', released: 2025})
            CREATE (m4:Movie {movieId: 'M-04', title: 'Pattern Lab', released: 2021})
            CREATE (an)-[:ACTED_IN]->(m1)
            CREATE (binh)-[:ACTED_IN]->(m1)
            CREATE (lan)-[:DIRECTED]->(m1)
            CREATE (m1)-[:IN_GENRE]->(scifi)
            CREATE (m1)-[:IN_GENRE]->(drama)
            CREATE (an)-[:ACTED_IN]->(m2)
            CREATE (minh)-[:DIRECTED]->(m2)
            CREATE (m2)-[:IN_GENRE]->(scifi)
            CREATE (binh)-[:ACTED_IN]->(m3)
            CREATE (chi)-[:ACTED_IN]->(m3)
            CREATE (lan)-[:DIRECTED]->(m3)
            CREATE (m3)-[:IN_GENRE]->(drama)
            CREATE (minh)-[:DIRECTED]->(m4)
            CREATE (m4)-[:IN_GENRE]->(drama)
            """).run();
    }

    @Test
    void shouldReturnOneMoviePerRowAndCorrectTotal() {
        Page<MovieSearchRow> firstPage = movieRepository.search(
            null,
            "sci-fi",
            null,
            null,
            PageRequest.of(0, 1, Sort.unsorted())
        );

        assertThat(firstPage.getTotalElements()).isEqualTo(2);
        assertThat(firstPage.getContent()).hasSize(1);

        MovieSearchRow first = firstPage.getContent().get(0);
        assertThat(first.movieId()).isEqualTo("M-01");
        assertThat(first.genreNames())
            .containsExactlyInAnyOrder("Sci-Fi", "Drama");
        assertThat(first.actorNames())
            .containsExactlyInAnyOrder("An", "Binh");

        Page<MovieSearchRow> secondPage = movieRepository.search(
            null,
            "Sci-Fi",
            null,
            null,
            PageRequest.of(1, 1, Sort.unsorted())
        );

        assertThat(secondPage.getTotalElements()).isEqualTo(2);
        assertThat(secondPage.getContent()).hasSize(1);
        assertThat(secondPage.getContent().get(0).movieId()).isEqualTo("M-02");
    }

    @Test
    void shouldKeepMovieWithoutActors() {
        MovieDetailRow detail = movieRepository.findDetailByMovieId("M-04")
            .orElseThrow();

        assertThat(detail.movieId()).isEqualTo("M-04");
        assertThat(detail.actorNames()).isEmpty();
        assertThat(detail.directorNames()).containsExactly("Minh");
        assertThat(detail.genreNames()).containsExactly("Drama");
    }

    @Test
    void shouldFindSimilarMoviesBySharedActors() {
        var recommendations = movieRepository.findSimilarMovies("M-01", 5);

        assertThat(recommendations)
            .extracting(SimilarMovieRow::movieId)
            .containsExactly("M-03", "M-02");

        assertThat(recommendations)
            .extracting(SimilarMovieRow::sharedActorCount)
            .containsOnly(1L);
    }
}
~~~

The fixture is created using Neo4jClient inside `@BeforeEach`. With `@DataNeo4jTest`, this participates in the test transaction and rolls back after each test; if replaced with an independent Driver/session, manage cleanup explicitly.

### 13.1. Required Test Cases

| Test case | What to verify |
|---|---|
| No filters supplied | Returns all movies in deterministic order |
| Filter genre Sci-Fi | Includes only M-01 and M-02 |
| Filter title Query | Matches only Query Paths |
| Year range 2023–2025 | Includes M-01 and M-03 |
| M-01 has multiple actors/genres | Single row, no duplicate names |
| M-04 has no actors | Query still returns the movie with empty actorNames |
| Page size 1 | Two pages contain two distinct movies |
| Count query | totalElements matches movie count, not relationship row count |
| Negative page or out-of-range size | Service rejects the request |
| Nonexistent movieId | Detail endpoint returns 404 |

## 14. Evaluating Queries with PROFILE

After verifying functional correctness, use PROFILE to check whether the query performs redundant work:

~~~cypher
PROFILE
MATCH (m:Movie)
WHERE m.released >= 2022
OPTIONAL MATCH (m)-[:IN_GENRE]->(g:Genre)
WITH m, collect(DISTINCT g.name) AS genreNames
WHERE 'Sci-Fi' IN genreNames
OPTIONAL MATCH (m)<-[:ACTED_IN]-(actor:Person)
WITH m, genreNames, collect(DISTINCT actor.name) AS actorNames
RETURN m, genreNames, actorNames
ORDER BY m.released DESC, m.movieId ASC
SKIP 0
LIMIT 10;
~~~

Observe:

- Rows before and after each WITH to see how cardinality shrinks.
- DB Hits to spot operators touching many nodes/relationships.
- Expand operators and index seeks/scans.
- Sorts and aggregations that may consume memory.
- Page cache hits/misses if present in the profile.

Do not optimize solely by the final record count. A query returning 10 movies could still traverse millions of relationships prior to grouping. On large datasets, inspect the query plan, add indexes/constraints matching filter predicates, and consider full-text indexes if title search requires full-text matching.

## 15. Common Errors and Remedies

| Symptom | Cause | Remedy |
|---|---|---|
| A movie appears multiple times | Multiple MATCH relationships produce multiple rows | Aggregate by Movie with WITH and `collect(DISTINCT ...)` |
| actorNames repeats based on genre count | Actors and genres matched in parallel before aggregation | Aggregate one branch before opening the next |
| Movies without actors disappear | Using MATCH instead of OPTIONAL MATCH | Use OPTIONAL MATCH for optional relationships |
| genreNames is empty when filtering by genre | Filtering `g.name` before collecting | Collect genres first, then filter the list in WHERE after WITH |
| totalElements exceeds movie count | Counting after relationship joins multiplied rows | Count root nodes after collapsing to one row per Movie |
| Page returns fewer movies than pageSize | SKIP/LIMIT applied before aggregation | Paginate after grouping by root node |
| Page query complains of missing parameter | Custom query missing `$skip` or `$limit` | Add both parameters to Cypher |
| Custom Page lacks accurate total count | Missing `countQuery` | Declare a `countQuery` mirroring all filters |
| DTO field null or mapping error | Alias does not match DTO property name | Use exact aliases and verify data types |
| DTO projection rejects Map | SDN DTO projection does not support extra Map fields | Use scalars/collections or a custom Neo4jClient mapper |
| Order shifts between pages | ORDER BY lacks a tie-breaker | Add business ID to ORDER BY |
| Deep pages run slowly | Large SKIP offset | Use keyset/cursor pagination |
| Query returns huge payloads | Returning unneeded nodes/relationships or unbounded collections | Return only needed fields and bound collections |
| Page count is too slow | Count query scans a large graph | Use Slice if the UI does not need total count, or optimize filters |

## 16. Capstone Acceptance Criteria

The capstone is considered complete when:

- The graph contains Person, Movie, Genre, and properly directed relationships.
- Constraints enforce unique business IDs.
- The search query uses at least two WITH stages and includes OPTIONAL MATCH.
- The query returns exactly one row per Movie.
- The query does not cross-multiply actors with genres.
- DTO projections populate the root Movie and extra collections.
- The Page query has deterministic ORDER BY, `$skip`, and `$limit`.
- The count query applies the same filters as the page query.
- The service validates page, size, and year ranges.
- The API returns a DTO response with pagination metadata.
- Detail and similar-movies queries both use multi-step Cypher.
- Integration tests verify filters, projections, counts, pagination, and missing-relationship cases.
- PROFILE is used to inspect query plans and cardinality.

## 17. Post-Capstone Extensions

Once the baseline version is working, you can extend it with:

1. Add filters by director and minimum actor count.
2. Add rating range filters and sorting by released or rating.
3. Return relationship properties such as character roles using `@RelationshipProperties` and a dedicated DTO.
4. Use full-text indexes for searching titles and synopses.
5. Replace Page with Slice for infinite scroll.
6. Add cursor pagination to avoid large offsets.
7. Create tailored projections for mobile vs. web to minimize payloads.
8. Add authorization so only certain roles see internal fields.
9. Measure query latency, record counts, and payload sizes per endpoint.
10. Write tests for graphs with many actors, multiple genres, and missing relationships.

## 18. Self-Assessment Exercises

1. Explain why a query with two parallel OPTIONAL MATCH clauses can produce a Cartesian product between actors and genres.
2. Rewrite the query so it returns only one row per Movie.
3. Explain how `WITH m, collect(g.name) AS genreNames` changes variable scope.
4. Move the genre filter condition from before WITH to after WITH and compare the results.
5. Write the `countQuery` corresponding to title, year, and genre filters.
6. Replace Page with Slice and explain the difference regarding the count query.
7. Intentionally omit `$skip` or `$limit` in the custom query and observe warnings/results.
8. Remove movieId from ORDER BY and explain why pagination can become unstable.
9. Add a second IN_GENRE relationship to M-01 and verify actorNames does not duplicate.
10. Add a movie with no ACTED_IN relationships and test OPTIONAL MATCH.
11. Use PROFILE to identify the operator producing the most rows.
12. Write keyset pagination based on released and movieId.
13. Explain why a DTO-projection custom query needs to return the root node m along with extra properties.
14. Wrap MovieSearchRow into a dedicated response DTO and write JSON tests.
15. Propose a cheaper pagination query if the UI only needs to know whether a next page exists.

## References

- [Spring Data Neo4j — Projections](https://docs.spring.io/spring-data/neo4j/reference/projections/sdn-projections.html)
- [Spring Data Neo4j — Repository projections](https://docs.spring.io/spring-data/neo4j/reference/repositories/projections.html)
- [Spring Data Neo4j FAQ — Custom queries with Page and Slice](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Spring Data Neo4j — Query methods and pagination](https://docs.spring.io/spring-data/neo4j/reference/repositories/query-methods-details.html)
- [Neo4j Cypher Manual — WITH](https://neo4j.com/docs/cypher-manual/current/clauses/with/)
- [Neo4j Cypher Manual — OPTIONAL MATCH](https://neo4j.com/docs/cypher-manual/current/clauses/optional-match/)
- [Neo4j Cypher Manual — Aggregating functions](https://neo4j.com/docs/cypher-manual/current/functions/aggregating/)
- [Neo4j Cypher Manual — ORDER BY, SKIP and LIMIT](https://neo4j.com/docs/cypher-manual/current/clauses/order-by/)
- [Neo4j Cypher Manual — Query tuning](https://neo4j.com/docs/cypher-manual/current/planning-and-tuning/)
