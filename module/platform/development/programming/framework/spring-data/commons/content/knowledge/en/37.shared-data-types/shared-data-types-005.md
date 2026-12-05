# GeoResult, GeoResults, and store-supported result types

## Objectives and scope

A "find nearby places" query can return more than just a list of places. Each result can carry its distance to the query center; the overall result set can carry average distance metadata or pagination information.

In the **SPRING_DATA_COMMONS** module, the types `GeoResult`, `GeoResults`, and `GeoPage` provide shared structures for representing that information. They do not automatically add spatial search capabilities to every repository.

This lesson belongs to the **Shared Data Types** chapter. The objectives are:

1. Read elements, distances, and metadata from geo results accurately.
2. Distinguish distance units from numeric values.
3. Understand the limits of average, limit, ordering, and pagination.
4. Choose return types according to the store module and execution model.
5. Transform geo results into DTOs without distorting their semantics.

The Commons examples use Java 17 or later and require no database to illustrate value objects. The MongoDB or Redis examples have their scopes explicitly noted; running them requires the corresponding module, driver, data, mapping, and indexes.

## 1. Commons represents results; the store executes queries

The query flow can be viewed as:

~~~mermaid
flowchart LR
    A["Center and search scope"] --> B["Store repository or template"]
    B --> C["Geo operators and indexes"]
    C --> D["Content with distances"]
    D --> E["GeoResult or supported wrapper"]
    E --> F["Service and output DTO"]
~~~

An interface appearing on the classpath only proves that the application can reference that Java type. It does not prove that:

- The store understands the `Near` or `Within` query keywords.
- The driver exposes a corresponding API.
- Location data has been mapped properly.
- The spatial index already exists.
- The repository supports the same return types in both imperative and reactive models.

The [Repository query return types](https://docs.spring.io/spring-data/commons/reference/repositories/query-return-types-reference.html) documentation states that geo types are only available on stores that support spatial queries; some modules provide their own wrappers.

Distinguish two situations:

1. The application constructs a `GeoResults<T>` itself from known data.
2. The repository infrastructure creates `GeoResults<T>` when executing a query.

The first situation only needs Commons classes. The second depends on the actual capabilities of the store module and that query mechanism.

## 2. GeoResult is a single element paired with a distance

`GeoResult<T>` contains:

| Component | Meaning |
|---|---|
| `T content` | Result object |
| `Distance distance` | Distance attached to the result in the query context |

Example:

~~~java
import org.springframework.data.geo.Distance;
import org.springframework.data.geo.GeoResult;
import org.springframework.data.geo.Metrics;

public class OneGeoResultExample {

    public record PlaceView(
        String id,
        String name
    ) {
    }

    public static void main(String[] args) {
        PlaceView place = new PlaceView(
            "p-101",
            "Central Coffee"
        );

        GeoResult<PlaceView> hit = new GeoResult<>(
            place,
            new Distance(0.8, Metrics.KILOMETERS)
        );

        String name = hit.getContent().name();
        double value = hit.getDistance().getValue();
        String unit = hit.getDistance().getUnit();

        System.out.println(name);
        System.out.println(value + " " + unit);
    }
}
~~~

The distance in this example is assigned purely to illustrate using the value object. This program does not compute distance from coordinates and does not prove the place is actually 0.8 km from the center.

`T` does not have to be an entity. It can be a projection, an internal DTO, or a result element type returned by a store API.

The formal definition is in [GeoResult](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/geo/GeoResult.html). Its constructor requires non-null content and distance.

### Distance is tied to a specific context

A place does not have an "intrinsic distance" of 0.8 km. It is that far from **a reference point**, under **a measurement model**, within **a specific query**.

If the same place is queried from a different center, its distance changes. Therefore, do not store or cache a `GeoResult` as if distance were an immutable property of the place.

Distance also does not inherently include:

- The center coordinates.
- The original search radius.
- The timestamp when the data was read.
- Road-network travel distance.
- Travel time.

If the business needs those details, they must belong to the query contract or additional response fields.

## 3. Distance must always be read alongside its Metric

`Distance` represents a value paired with a `Metric`:

~~~java
Distance kilometers = new Distance(1.0, Metrics.KILOMETERS);
Distance miles = new Distance(1.0, Metrics.MILES);
~~~

Both values have `getValue() == 1.0`, yet they do not represent the same distance.

An explicit conversion is:

~~~java
Distance oneMile = new Distance(1.0, Metrics.MILES);
Distance inKilometers = oneMile.in(Metrics.KILOMETERS);

double kilometers = inKilometers.getValue();
~~~

Do not convert units by constructing a new Distance from the same raw number:

~~~java
// Reassigns a different meaning to 1.0, rather than converting 1 mile to km.
Distance relabeled = new Distance(
    oneMile.getValue(),
    Metrics.KILOMETERS
);
~~~

See [Distance](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/geo/Distance.html) and [Metrics](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/geo/Metrics.html).

### NEUTRAL does not default to meters

The single-parameter constructor:

~~~java
Distance distance = new Distance(5);
~~~

uses the neutral metric. Do not assume this means 5 meters or 5 km.

The normalized value and the meaning used by a store must be determined from the API being called. For queries using a spherical model, normalized data may mean something different from a standard length measurement.

Also do not take `getNormalizedValue()` and expose it to clients under a field named `distanceKm`. That value is represented in the metric's base scale, not automatically a display unit.

### Custom Metrics require a compatible base scale

`Metric` defines a multiplier relative to a base scale. Consequently, conversions only make sense when the participating metrics share a compatible base.

Do not look only at matching abbreviations and assume a store API metric converts properly with every Commons metric. The adapter must understand the units and base scale it receives.

In the helper later in this article, the example accepts only `Metrics.KILOMETERS` and `Metrics.MILES` and normalizes them to km. Neutral or other metrics must be handled intentionally by the adapter.

The base-scale contract is documented in [Metric](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/geo/Metric.html).

## 4. GeoResults is a list of GeoResult elements plus an average

`GeoResults<T>` implements `Iterable<GeoResult<T>>`. You can iterate over it directly or retrieve the list with `getContent()`.

Store-free example:

~~~java
import java.util.List;

import org.springframework.data.geo.Distance;
import org.springframework.data.geo.GeoResult;
import org.springframework.data.geo.GeoResults;
import org.springframework.data.geo.Metrics;

public class GeoResultsExample {

    public record PlaceView(
        String id,
        String name
    ) {
    }

    public static GeoResults<PlaceView> sample() {
        List<GeoResult<PlaceView>> hits = List.of(
            new GeoResult<>(
                new PlaceView("p-101", "Central Coffee"),
                new Distance(0.8, Metrics.KILOMETERS)
            ),
            new GeoResult<>(
                new PlaceView("p-102", "Garden Coffee"),
                new Distance(2.2, Metrics.KILOMETERS)
            )
        );

        return new GeoResults<>(
            hits,
            Metrics.KILOMETERS
        );
    }

    public static void main(String[] args) {
        GeoResults<PlaceView> results = sample();

        for (GeoResult<PlaceView> hit : results) {
            System.out.println(
                hit.getContent().name()
                    + ": "
                    + hit.getDistance().getValue()
                    + " "
                    + hit.getDistance().getUnit()
            );
        }

        int returnedCount = results.getContent().size();

        Distance average = results.getAverageDistance();

        System.out.println("Returned: " + returnedCount);
        System.out.println(
            "Average: " + average.getValue()
                + " " + average.getUnit()
        );
    }
}
~~~

In this fixture, both distances are in km, so the average is 1.5 km.

The sample data is pre-built. `GeoResults` does not look up locations, derive distances from content, or call a database.

The constructor and accessor APIs are documented in [GeoResults](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/geo/GeoResults.html).

### GeoResults is not a Page

`results.getContent().size()` is the number of elements in the current list. It is not automatically the total number of matching places across the entire store.

`GeoResults` itself provides no page number, page size, or total page count. A result set that was capped by a limit can still be wrapped in GeoResults.

Also do not call `results.stream()` or `results.map(...)` as if it were Streamable. When you want to use the Stream API, start from:

~~~java
results.getContent().stream()
~~~

## 5. Average does not automatically solve all unit and scope issues

Three ways of constructing GeoResults are worth distinguishing:

~~~java
new GeoResults<>(hits);

new GeoResults<>(hits, Metrics.KILOMETERS);

new GeoResults<>(
    hits,
    new Distance(1.5, Metrics.KILOMETERS)
);
~~~

The first two compute the average from the list. The last accepts an average supplied by the caller.

Having `getAverageDistance()` on an object does not mean that average was computed across the store's entire dataset.

### Normalize elements before averaging

When building results yourself, do not feed values with different units directly into the same average calculation.

For example:

~~~text
Element A: 1 km
Element B: 1 mile

Average of raw numbers: (1 + 1) / 2 = 1
Average after converting to km: approximately 1.304672 km
~~~

In the referenced Spring Data Commons source implementation, average calculation averages `Distance.getValue()` and creates a Distance with the output metric. There is no step converting each element into that metric before averaging.

Therefore, simply passing `Metrics.KILOMETERS` to the constructor does not substitute for normalizing input distances. The list-only constructor also uses the neutral metric for the average in the referenced implementation.

Details can be seen in the [GeoResults source code](https://raw.githubusercontent.com/spring-projects/spring-data-commons/main/src/main/java/org/springframework/data/geo/GeoResults.java). When working with a specific version, check its contract/implementation; the example in this lesson explicitly normalizes so it does not rely on implicit conversion assumptions.

### Average of which list?

If a query returns the 20 nearest results, the average of those 20 elements is not the average of every place within the radius.

If only one page is fetched, the page's average is not automatically the average across all pages.

If elements are filtered out later for business reasons, the old average may no longer match the returned set. You must determine which set the metadata was computed over and recompute it when needed.

### Empty sets and zero values

In the referenced averaging constructor, an empty list produces an average of 0 in the supplied metric. That is an implementation representation convention.

In a business contract, "no places found" differs from "places at distance 0". The example DTO later returns `averageDistanceKm: null` when the set is empty while keeping `returnedCount: 0`.

### List snapshots

When creating wrappers yourself, pass a snapshot list and avoid mutating the source data afterward. An unmodifiable view does not mean the entire object graph was deep-copied.

The average may also have been stored when the wrapper was constructed. Mutating the list contents or source objects afterward can make the metadata inconsistent with the application's design.


## 6. GeoPage adds pagination without counting data on its own

`GeoPage<T>` extends `PageImpl<GeoResult<T>>`. Hence, each page element is `GeoResult<T>`, not just `T`.

Signature and type example:

~~~java
GeoPage<PlaceView> geoPage = /* result from a supporting API */;
Page<GeoResult<PlaceView>> page = geoPage;
~~~

This illustrates type compatibility, not a complete initialization statement.

When constructing a page manually from a known list and an already determined total:

~~~java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.geo.GeoPage;
import org.springframework.data.geo.GeoResults;

GeoResults<PlaceView> currentResults = /* current page results */;

GeoPage<PlaceView> page = new GeoPage<>(
    currentResults,
    PageRequest.of(0, 2),
    12
);
~~~

This snippet assumes the caller actually has a matching total of 12. The constructor does not run a count query to verify that number, nor does it slice a larger list down to two elements.

`getAverageDistance()` reads metadata from the GeoResults used to build the page. Do not assume it is the average across all 12 places if the source only contains the current page's elements.

See [GeoPage](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/geo/GeoPage.html) and [GeoPage source code](https://raw.githubusercontent.com/spring-projects/spring-data-commons/main/src/main/java/org/springframework/data/geo/GeoPage.java).

### Do not fabricate a total from list size

If a query returns at most 20 nearest results, `total = 20` does not prove there are only 20 matching places in the store.

If the total is unknown, choose an output contract that does not promise a total rather than wrapping the data in a Page with a guessed number.

When mapping a page to DTOs, the element received by the mapper is still GeoResult:

~~~java
Page<PlaceView> placesOnly = geoPage.map(
    GeoResult::getContent
);
~~~

That mapping drops distance from the output element type. That can be appropriate if the API does not need distances, provided it is an intentional decision.

Specialized average metadata is not part of the general `Page` contract. If the response needs it, put that metadata into a designed representation rather than assuming every map operation preserves all specialized metadata.

## 7. MongoDB: return types tied to queries and execution models

With imperative Spring Data MongoDB, a repository can declare a method:

~~~java
import org.springframework.data.geo.Distance;
import org.springframework.data.geo.GeoResults;
import org.springframework.data.geo.Point;
import org.springframework.data.mongodb.repository.MongoRepository;

public interface PlaceRepository
    extends MongoRepository<Place, String> {

    GeoResults<Place> findByLocationNear(
        Point center,
        Distance radius
    );
}
~~~

In this signature, `Place` is an aggregate mapped for MongoDB with an appropriate `location` property. The repository snippet does not define the model or database configuration.

A call site might look like:

~~~java
Point center = new Point(106.70, 10.78);
Distance radius = new Distance(5, Metrics.KILOMETERS);

GeoResults<Place> results =
    repository.findByLocationNear(center, radius);
~~~

Under the geographic coordinate system assumed by the example, `x` is longitude and `y` is latitude. Commons' `Point` itself only represents x/y; the geographic convention comes from how it is used with the store.

Spring Data MongoDB documents geo queries returning entities or GeoResults, and how metrics affect queries. There is no need to copy low-level operators from another example directly into a Commons repository. See [MongoDB-specific Query Methods — Geo-spatial Queries](https://docs.spring.io/spring-data/mongodb/reference/mongodb/repositories/query-methods.html#mongodb.repositories.queries.geo-spatial).

### Location data and indexes must match

Verify:

- Whether data is stored as GeoJSON or a coordinate format supported by that API.
- Coordinate order and coordinate system.
- Which type of geo index the query requires.
- Which units input and output distances are expressed in.
- Any constraints or limits of the server/module version.

An annotation such as `@GeoSpatialIndexed` provides index metadata. The presence of the annotation does not prove the database currently has that index.

Spring Data MongoDB requires index creation policy to be enabled or executed explicitly per application configuration. See [MongoDB Index Creation](https://docs.spring.io/spring-data/mongodb/reference/mongodb/mapping/mapping-index-management.html).

### Do not declare two methods differing only by return type

A query may offer different result-type choices in store documentation. However, Java does not allow declaring two methods with the same name and parameter types differing only in return type.

When comparing `List<Place>` against `GeoResults<Place>`, treat them as design alternatives or use distinct valid method names. Do not put two identical signatures into the same interface.

## 8. Reactive MongoDB does not use every imperative wrapper

A reactive repository can return:

~~~java
import org.springframework.data.geo.Distance;
import org.springframework.data.geo.GeoResult;
import org.springframework.data.geo.Point;
import org.springframework.data.mongodb.repository.ReactiveMongoRepository;

import reactor.core.publisher.Flux;

public interface ReactivePlaceRepository
    extends ReactiveMongoRepository<Place, String> {

    Flux<GeoResult<Place>> findByLocationNear(
        Point center,
        Distance radius
    );
}
~~~

Spring Data MongoDB documentation states that reactive geo queries support domain types and `GeoResult<T>` inside reactive wrappers. `GeoResults` and `GeoPage` are not supported as corresponding wrappers on reactive geo repositories because they involve pre-computing an average.

You can pass `Pageable` to supported queries to control the slice of results, though doing so does not produce a total or turn Flux into GeoPage. This limitation is described in [MongoDB geo repository queries](https://docs.spring.io/spring-data/mongodb/reference/mongodb/repositories/query-methods.html).

### Computing an average in reactive code is a processing decision

If the application needs an average over a finite source, it must aggregate distances within the chosen scope. That may require waiting for the source to complete.

If you use `collectList()` to build GeoResults yourself, the application is explicitly materializing the list. Doing so does not make `Mono<GeoResults<T>>` a repository return type automatically supported by every repository.

Do not call `block()` just to convert a reactive flow to imperative style for the convenience of wrapping it. Choose an output contract and processing strategy that fit the execution lifecycle.

For a large or unbounded source, the notion of a "final average of the entire source" must be redesigned around a concrete scope, window, or limit.

## 9. Redis: same GeoResults, but content can be GeoLocation

Spring Data Redis provides geo APIs at the template/operations layer. Results can take the form:

~~~java
GeoResults<RedisGeoCommands.GeoLocation<String>>
~~~

Here, the content of each GeoResult is a GeoLocation holding the member name and requested location details, not automatically the application's `Place` entity.

Search API example:

~~~java
import org.springframework.data.geo.Distance;
import org.springframework.data.geo.GeoResults;
import org.springframework.data.geo.Point;
import org.springframework.data.redis.connection.RedisGeoCommands;
import org.springframework.data.redis.core.GeoOperations;
import org.springframework.data.redis.domain.geo.GeoReference;

public final class RedisNearbyExample {

    private RedisNearbyExample() {
    }

    public static GeoResults<
        RedisGeoCommands.GeoLocation<String>
    > find(
        GeoOperations<String, String> operations,
        Point center,
        Distance radius
    ) {
        RedisGeoCommands.GeoSearchCommandArgs options =
            RedisGeoCommands.GeoSearchCommandArgs
                .newGeoSearchArgs()
                .includeDistance()
                .includeCoordinates()
                .sortAscending()
                .limit(20);

        return operations.search(
            "places:geo",
            GeoReference.<String>fromCoordinate(center),
            radius,
            options
        );
    }
}
~~~

This code assumes the Redis server and driver support the command used and that the key already holds appropriate geo data. The example illustrates the operations API, not a claim that every Redis repository derived query has the same return type.

Purpose of each option:

| Option | Purpose |
|---|---|
| `includeDistance()` | Requests returning distance from center |
| `includeCoordinates()` | Requests returning coordinates |
| `sortAscending()` | Requests ordering from nearest to farthest |
| `limit(20)` | Caps the number of returned elements |

If the query does not request distance, do not interpret a missing value or an adapter fallback value as a measured distance of 0.

These APIs are described in [GeoOperations](https://docs.spring.io/spring-data/redis/docs/current/api/org/springframework/data/redis/core/GeoOperations.html), [GeoSearchCommandArgs](https://docs.spring.io/spring-data/redis/docs/current/api/org/springframework/data/redis/connection/RedisGeoCommands.GeoSearchCommandArgs.html), and [GeoReference](https://docs.spring.io/spring-data/redis/docs/current/api/org/springframework/data/redis/domain/geo/GeoReference.html).

### GeoLocation is not automatically a domain object

You can obtain the member via `hit.getContent().getName()`. If the member is an ID, the application must fetch detailed data as needed.

Do not cast:

~~~java
GeoResults<GeoLocation<String>>
~~~

to:

~~~java
GeoResults<Place>
~~~

They have different content structures. The adapter must map explicitly while keeping each distance paired with the right member.

If you batch-enrich details and discard some members that no longer exist, the final set's average needs to be reconsidered. Do not keep stale metadata for a modified list without an explicit convention.

The member/point structure is described in [GeoLocation](https://docs.spring.io/spring-data/redis/docs/current/api/org/springframework/data/redis/connection/RedisGeoCommands.GeoLocation.html).

## 10. Nearest-first ordering is a query contract

A `GeoResults` instance can be constructed from a list in any order. The wrapper does not re-sort by distance on construction.

Therefore:

~~~java
GeoResult<PlaceView> first = results.getContent().get(0);
~~~

only retrieves the first element. It does not prove that element is the closest place.

To rely on this access pattern, you must:

1. Check that the list is non-empty.
2. Have a query contract or processing step that guarantees nearest-to-farthest order.
3. Preserve the exact distance attached to each element across mapping steps.

If sorting manually, compare distances with compatible semantics/units. Do not compare `getValue()` of a km value against a mile value as if they shared the same unit.

### Limit and sort must align with business intent

Fetching an arbitrary subset and sorting in memory is not always equivalent to fetching the N nearest results from the store.

When a query uses an option that favors finding some results quickly without guaranteeing the global nearest set, do not advertise the response as "the N nearest places" unless that contract is actually satisfied.

If distances are tied, subsequent ordering may require an additional rule. The wrapper does not automatically provide a tie-breaker by ID.


## 11. Normalizing results before shared consumption

The following helper selects a narrow contract:

- Accepts only distances measured in `Metrics.KILOMETERS` or `Metrics.MILES`.
- Converts each element to km.
- Rejects non-finite or negative numbers.
- Preserves each element's order and content.
- Recomputes the average over the normalized list itself.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

import org.springframework.data.geo.Distance;
import org.springframework.data.geo.GeoResult;
import org.springframework.data.geo.GeoResults;
import org.springframework.data.geo.Metric;
import org.springframework.data.geo.Metrics;

public final class GeoResultNormalizer {

    private GeoResultNormalizer() {
    }

    public static <T> GeoResults<T> toKilometers(
        Iterable<GeoResult<T>> source
    ) {
        Objects.requireNonNull(source, "source is required");

        List<GeoResult<T>> normalized = new ArrayList<>();

        for (GeoResult<T> hit : source) {
            Objects.requireNonNull(hit, "geo result is required");

            Distance distance = hit.getDistance();
            Metric metric = distance.getMetric();

            if (metric != Metrics.KILOMETERS
                    && metric != Metrics.MILES) {
                throw new IllegalArgumentException(
                    "The adapter must provide a supported measured distance"
                );
            }

            if (!Double.isFinite(distance.getValue())
                    || distance.getValue() < 0) {
                throw new IllegalArgumentException(
                    "Distance must be finite and non-negative"
                );
            }

            Distance kilometers = distance.in(
                Metrics.KILOMETERS
            );

            if (!Double.isFinite(kilometers.getValue())) {
                throw new IllegalArgumentException(
                    "Converted distance must be finite"
                );
            }

            normalized.add(new GeoResult<>(
                hit.getContent(),
                kilometers
            ));
        }

        return new GeoResults<>(
            List.copyOf(normalized),
            Metrics.KILOMETERS
        );
    }
}
~~~

This is the helper's policy, not a claim that all other metrics are invalid. If a store returns a different unit or normalized representation, the adapter must convert it according to the store's contract before entering a flow using this helper.

Do not relabel an unknown-unit number with the km metric just to pass validation.

The helper intentionally ignores any pre-existing average on the source. It defines the output average as the mean of the returned normalized elements. If the business needs an average over a broader set, use separate metadata with a clearly documented scope.

### Keeping distance when transforming content

When mapping an entity to a DTO, retain that exact result's distance:

~~~java
GeoResult<PlaceView> mapped = new GeoResult<>(
    toPlaceView(hit.getContent()),
    hit.getDistance()
);
~~~

This is an illustration where `toPlaceView` is an application content mapper. Do not recompute distance merely because the content type changed, unless the business actually changes how distance is measured.

When enriching from multiple sources, preserve the association between member/ID and distance. Zipping two lists by index after one list changed order can attach another place's distance.

## 12. Designing query ports around real store capabilities

You can keep the service independent of MongoDB or Redis through a port:

~~~java
import org.springframework.data.geo.GeoResults;

public interface NearbyPlacePort {

    GeoResults<PlaceView> findNear(NearbyQuery query);
}
~~~

~~~java
public record PlaceView(
    String id,
    String name
) {
}
~~~

An input model for geographic coordinate search:

~~~java
import org.springframework.data.geo.Distance;
import org.springframework.data.geo.Metrics;
import org.springframework.data.geo.Point;

public record NearbyQuery(
    double longitude,
    double latitude,
    double maxDistanceKm,
    int limit
) {
    public NearbyQuery {
        if (!Double.isFinite(longitude)
                || longitude < -180
                || longitude > 180) {
            throw new IllegalArgumentException(
                "Invalid longitude"
            );
        }

        if (!Double.isFinite(latitude)
                || latitude < -90
                || latitude > 90) {
            throw new IllegalArgumentException(
                "Invalid latitude"
            );
        }

        if (!Double.isFinite(maxDistanceKm)
                || maxDistanceKm <= 0
                || maxDistanceKm > 50) {
            throw new IllegalArgumentException(
                "Distance must be in (0, 50] kilometers"
            );
        }

        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException(
                "Limit must be between 1 and 100"
            );
        }
    }

    public Point center() {
        return new Point(longitude, latitude);
    }

    public Distance radius() {
        return new Distance(
            maxDistanceKm,
            Metrics.KILOMETERS
        );
    }
}
~~~

The 50 km and 100 result limits are illustrative policies. A store module may impose stricter coordinate or query limits, and the adapter must enforce additional checks when needed.

`Point` does not automatically become a type carrying full CRS metadata. The example explicitly establishes the geographic coordinate convention right in the field names and the port. See the [Point](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/geo/Point.html) API.

### Contract to specify clearly for the adapter

In this example, the port implementation must:

1. Search by center and radius from the query.
2. Apply the result limit according to store capabilities.
3. Return results nearest-first if required by the feature.
4. Provide actual distances returned by the query or calculated under defined rules.
5. Map content to `PlaceView` and distances to metrics accepted by the helper.
6. Apply scoping/business predicates inside the query when needed.
7. Report an appropriate error if a required capability does not exist, rather than returning dummy distances.

This is an application-designed contract. Creating the interface does not implement any of these steps automatically.

If a store does not support the same repository operation yet provides an appropriate template API, the adapter can use that API. If spatial extensions or custom queries are needed, implement and verify them in the respective module.

Do not cite the presence of `GeoResults` in Commons as proof that ordinary JPA/JDBC repositories understand all geo queries automatically.

## 13. Output DTOs expressing distances and average scope

A DTO can avoid exposing the internal structure of Distance or entities:

~~~java
import java.util.List;
import java.util.Objects;

import com.fasterxml.jackson.annotation.JsonInclude;

import org.springframework.data.geo.GeoResults;

public record NearbyResponse(
    List<Hit> content,
    Summary summary
) {
    public NearbyResponse {
        content = List.copyOf(content);
        Objects.requireNonNull(summary, "summary is required");
    }

    public static NearbyResponse from(
        GeoResults<PlaceView> source
    ) {
        GeoResults<PlaceView> normalized =
            GeoResultNormalizer.toKilometers(source);

        List<Hit> content = normalized.getContent()
            .stream()
            .map(hit -> new Hit(
                hit.getContent().id(),
                hit.getContent().name(),
                hit.getDistance().getValue()
            ))
            .toList();

        Double average = content.isEmpty()
            ? null
            : normalized.getAverageDistance().getValue();

        return new NearbyResponse(
            content,
            new Summary(content.size(), average)
        );
    }

    public record Hit(
        String id,
        String name,
        double distanceKm
    ) {
    }

    @JsonInclude(JsonInclude.Include.ALWAYS)
    public record Summary(
        int returnedCount,
        Double averageDistanceKm
    ) {
    }
}
~~~

Field names explicitly indicate the km unit. `returnedCount` is the number of returned elements; it is not named `totalElements` because the port has not promised the total count of the entire matching set.

The annotation on Summary reflects a choice to keep the average field when null with a compatible Jackson JSON converter. When using another converter or custom serialization settings, verify the actual serialized output.

For the two-place fixture, the expected output is:

~~~json
{
  "content": [
    {
      "id": "p-101",
      "name": "Central Coffee",
      "distanceKm": 0.8
    },
    {
      "id": "p-102",
      "name": "Garden Coffee",
      "distanceKm": 2.2
    }
  ],
  "summary": {
    "returnedCount": 2,
    "averageDistanceKm": 1.5
  }
}
~~~

When empty:

~~~json
{
  "content": [],
  "summary": {
    "returnedCount": 0,
    "averageDistanceKm": null
  }
}
~~~

The service can use the same representation:

~~~java
import java.util.Objects;

public final class NearbyPlaceService {

    private final NearbyPlacePort places;

    public NearbyPlaceService(NearbyPlacePort places) {
        this.places = Objects.requireNonNull(places);
    }

    public NearbyResponse search(NearbyQuery query) {
        Objects.requireNonNull(query, "query is required");

        return NearbyResponse.from(
            places.findNear(query)
        );
    }
}
~~~

This service still needs an adapter implementing the port. It does not create geospatial indexes, fix units of data from unknown sources, or compute road-network routing.

Do not round distances too early and then use the rounded numbers for filtering or averaging. If a fixed number of display digits is desired, choose an appropriate presentation policy and precision.

## 14. Value-object tests and integration tests are two separate layers

You can test the normalization flow without a database:

~~~java
import java.util.List;

import org.junit.jupiter.api.Test;

import org.springframework.data.geo.Distance;
import org.springframework.data.geo.GeoResult;
import org.springframework.data.geo.GeoResults;
import org.springframework.data.geo.Metrics;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;

class GeoResultsContractTest {

    @Test
    void normalizesBeforeAveraging() {
        List<GeoResult<PlaceView>> hits = List.of(
            new GeoResult<>(
                new PlaceView("p-1", "One"),
                new Distance(1, Metrics.KILOMETERS)
            ),
            new GeoResult<>(
                new PlaceView("p-2", "Two"),
                new Distance(1, Metrics.MILES)
            )
        );

        GeoResults<PlaceView> normalized =
            GeoResultNormalizer.toKilometers(hits);

        assertEquals(
            Metrics.KILOMETERS,
            normalized.getContent().get(1)
                .getDistance().getMetric()
        );

        assertEquals(
            1.609344,
            normalized.getContent().get(1)
                .getDistance().getValue(),
            0.00001
        );

        assertEquals(
            1.304672,
            normalized.getAverageDistance().getValue(),
            0.00001
        );
    }

    @Test
    void doesNotInventAClosestFirstOrder() {
        GeoResults<PlaceView> source = new GeoResults<>(
            List.of(
                new GeoResult<>(
                    new PlaceView("far", "Far"),
                    new Distance(2.2, Metrics.KILOMETERS)
                ),
                new GeoResult<>(
                    new PlaceView("near", "Near"),
                    new Distance(0.8, Metrics.KILOMETERS)
                )
            ),
            Metrics.KILOMETERS
        );

        GeoResults<PlaceView> normalized =
            GeoResultNormalizer.toKilometers(source);

        assertEquals(
            "far",
            normalized.getContent().get(0)
                .getContent().id()
        );
    }

    @Test
    void distinguishesEmptyFromZeroDistance() {
        GeoResults<PlaceView> empty = new GeoResults<>(
            List.<GeoResult<PlaceView>>of(),
            Metrics.KILOMETERS
        );

        NearbyResponse response = NearbyResponse.from(empty);

        assertEquals(0, response.content().size());
        assertEquals(0, response.summary().returnedCount());
        assertNull(response.summary().averageDistanceKm());
    }

    @Test
    void requiresTheAdapterToDeclareDistanceMeaning() {
        List<GeoResult<PlaceView>> hits = List.of(
            new GeoResult<>(
                new PlaceView("p-1", "One"),
                new Distance(1)
            )
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> GeoResultNormalizer.toKilometers(hits)
        );
    }
}
~~~

These are sample tests for learners, not a report of execution against a specific database. Tolerances in conversion checks avoid inappropriate string comparisons or exact floating-point equality.

The tests above do not prove that:

- The store finds the right places within the radius.
- Coordinates are stored in the right order.
- The geo index exists and is used.
- The query actually returns distances in the expected unit.
- Limit and sort meet business requirements.
- A reactive repository supports the declared wrapper.

Those require adapter/store integration tests.

### Recommended integration matrix

| Scenario | What to observe |
|---|---|
| A point right at the center | Distance is 0 or near 0 within store precision |
| A point at a known distance | Units and conversions are right within acceptable tolerance |
| Swapped longitude/latitude | Bad data caught via clear fixtures |
| No matching points | Empty set and metadata match contract |
| More points than limit | Output count is not mistaken for total |
| Two equal distances | Does ordering satisfy the chosen tie-breaking rule? |
| Query missing distance option | Adapter does not expose a fake measured distance |
| Missing required geo index | Failure is identified at the integration layer |
| Reactive query | Element types and execution lifecycle match module capabilities |
| Enriching data by member ID | Distances remain paired with the right objects after mapping |
| Filtering out an element | Final average matches the scope of content |

## 15. Choosing a return type based on required information

| Need | Candidate type | What to verify |
|---|---|---|
| Places only | `List<T>` or corresponding wrapper | Does the query need to keep distances? |
| Single element with distance | `GeoResult<T>` in a supported API | Cardinality and reference-point context |
| Result set with distances | `GeoResults<T>` | Metric and average scope |
| Paginated geo results | `GeoPage<T>` if supported by API | Source of total and which set the average covers |
| Reactive geo on MongoDB | `Flux<GeoResult<T>>` or supported domain stream | Do not assume GeoResults/GeoPage are supported like imperative |
| Redis GEO operations | `GeoResults<GeoLocation<M>>` per API | Member, distance option, and mapping to domain |
| Store with dedicated wrapper | Module-defined type | Do not force all metadata into a different wrapper |

Choose the return type after deciding which information must be kept. If you choose `List<T>` up front, distances may be lost from the output model even though the store computed them.

Conversely, putting `GeoResults` into a signature does not produce accurate distances if the query and adapter do not supply them.

## 16. Practice exercises and quick troubleshooting

Practice:

1. Create two GeoResult instances with the same unit and read content/distance.
2. Create GeoResults with an explicit metric and check the fixture's average.
3. Mix km and miles, then normalize each element before averaging.
4. Handle an empty set without presenting an average of 0 as a real measurement.
5. Pick a supported store and identify the API executing the geo query.
6. Verify coordinate mapping, indexes, units, sort, and limit.
7. If using Redis, map members to DTOs while preserving the right distances.
8. If using reactive, pick the right wrapper and avoid materializing everything just to reuse a DTO.
9. When pagination is needed, verify the source of total before exposing it.
10. Document clearly whether average is computed over the page, the returned list, or another set.

Troubleshooting:

| Symptom | What to check |
|---|---|
| Distances off by a factor of thousands | Are meters, km, or normalized values being mixed up? |
| Average disagrees with elements | Were metrics mixed, the list modified, or a differently scoped source average kept? |
| First element is not the closest | Did the query guarantee ordering? |
| Changing return type breaks repository | Does the module and imperative/reactive model support that wrapper? |
| GeoLocation returned without place name | Is content member metadata rather than the domain object? |
| Geo index annotation present but query fails | Has the index actually been created in the store? |
| Empty set interpreted as all points at center | Is a zero average being exposed as a real measurement? |
| Page "total" equals the exact limit | Was the total actually determined or just taken from list size? |

The key points to keep clear are: **GeoResult holds content paired with distance; GeoResults holds the list and metadata; units and scope define what the numbers mean; the store module determines which queries and result types are actually supported.**
