# Serialization, unit conversion, and input data compatibility

## 1. Objectives and scope

In the **Shared Data Types** chapter of the **Spring Data Commons** module, types such as Range, Distance, Point, Vector, or Score help represent data with semantics. When they cross HTTP, message queues, files, or a store, the application must decide how to encode and restore those semantics.

A standalone numeric value is not enough for every case:

~~~text
distance = 1500
timestamp = 1795568400
score = 0.9
~~~

The missing questions are: what unit, which representation is the timestamp in, which function produced the score, and how will the receiver interpret them?

After this lesson, you should be able to:

- Separate external data contracts from Java implementations.
- Keep values paired with their required units or metadata.
- Normalize units before comparing and building queries.
- Preserve exact inclusive/exclusive bounds of Range.
- Distinguish JSON conversion, query-parameter conversion, and store conversion.
- Design intentional input compatibility.
- Test round-trips by data meaning rather than just comparing strings.

The Java examples use Java 17 or later. The Jackson snippets explicitly target the Jackson 2 branch; if a project uses a different API branch, use the corresponding configuration. Having a data type in Commons does not guarantee every serializer or store supports that type automatically in the same way.

## 2. Four distinct steps often lumped together as conversion

~~~text
External data
        |
        v
Parse structure and syntactic types
        |
        v
Normalize units, time, and conventions
        |
        v
Validate domain and contract
        |
        v
Types used in business logic / queries
        |
        v
Store adapter
~~~

Distinguishing the steps:

| Step | Example | Key question |
| --- | --- | --- |
| Deserialize | Read JSON value and unit into DTO | Does the payload have valid structure and types? |
| Normalize | Convert 1.5 km to 1500 m | Does the value retain the same meaning after conversion? |
| Validate | Radius is non-negative and within limits | Is the input allowed? |
| Store conversion | Write application type to database representation | How does the module/driver persist and read it? |
| Serialize response | Produce JSON per public schema | Does the client receive sufficient semantics? |

A successful deserialization step does not prove the input is valid under business rules.

Conversely, a valid Java object does not prove the serializer will produce the exact schema expected by the client.

## 3. Serializable is not a JSON contract

Some library types implement java.io.Serializable. That does not automatically define:

- JSON field names.
- How enums or metrics are represented.
- Date-time formats.
- Units of numeric values.
- Deserializability via constructors/factories.
- Schema compatibility with older clients.

Do not assume `ObjectMapper` can reconstruct a type simply because it can serialize that type's getters.

Similarly, `toString()` primarily serves as a string representation of an object; do not use its output as a long-term storage format if the API does not publish a stable parsing contract.

For external data exchange, an application-owned DTO usually makes it explicit what information is exposed and how it evolves over time.

Native Java serialization is also a separate mechanism from JSON. It is not a default choice for accepting objects over HTTP just because a class carries the Serializable marker.

## 4. Choose a public schema preserving sufficient semantics

Instead of exposing only:

~~~json
{
  "radius": 1500
}
~~~

a clearer contract is:

~~~json
{
  "radius": {
    "value": 1500,
    "unit": "m"
  }
}
~~~

DTO:

~~~java
import java.math.BigDecimal;

public record DistancePayload(BigDecimal value, String unit) {
}
~~~

The names `m` and `km` in this article are public application conventions. Do not force clients to send full Java enum names simply because the server uses an enum internally.

Schema decisions should be written down:

| Rule | Illustrative choice |
| --- | --- |
| Accepted units | m or km |
| Is omitting unit allowed? | No |
| Are uppercase/whitespace accepted? | No in this strict example |
| Negative values | Reject |
| Maximum radius | 200,000 m per example policy |
| Canonical unit | m |
| Returned unit | m |

Do not guess the unit from the magnitude of value. The value 2 could be 2 m or 2 km; no mathematical rule can infer the client's intent from that number alone.

## 5. Distance and Spring Data metric conversion

Distance belongs to:

~~~java
org.springframework.data.geo.Distance
~~~

Example using an explicit metric:

~~~java
import org.springframework.data.geo.Distance;
import org.springframework.data.geo.Metrics;

Distance kilometers =
        new Distance(5.0, Metrics.KILOMETERS);

Distance miles = kilometers.in(Metrics.MILES);

double displayedValue = miles.getValue();
~~~

The in method creates a Distance in the target metric while preserving the corresponding normalized value. See the [Distance API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/geo/Distance.html).

The three common constants on Metrics are KILOMETERS, MILES, and NEUTRAL. See the [Metrics API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/geo/Metrics.html).

### 5.1. Do not change the label while keeping the same number

If you change a value's metric from kilometers to miles while keeping the same numeric value, you have usually changed the physical distance.

A proper conversion is required, not just swapping the unit field in JSON.

Likewise:

~~~json
{
  "value": 1500,
  "unit": "km"
}
~~~

does not have the same meaning as value 1500 with unit m.

### 5.2. NEUTRAL does not default to meters

The constructor `new Distance(value)` uses the neutral metric, taking the input value in that metric's normalized form. `getNormalizedValue()` is also not a promise to "return meters". This is stated in the [Distance contract](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/geo/Distance.html).

Therefore, do not take radiusMeters and write:

~~~java
new Distance(radiusMeters);
~~~

assuming it accurately expresses the distance in meters.

If the application boundary normalizes to meters, explicitly convert to the chosen metric when constructing the domain type.

### 5.3. Library rules and business rules must stay consistent

When using the library's metric conversion, keep it within the same calculation path and test with an appropriate tolerance.

If the product has its own measurement or rounding rules, define those rules at the adapter. Do not scatter different conversion factor tables across controllers, services, and serializers and expect round-trips to match bit-for-bit.

## 6. Example codec normalizing m and km

The following code uses BigDecimal at the HTTP boundary to keep m/km conversion with an exact decimal factor. Only when constructing Distance does it convert to double as required by that API.

~~~java
import java.math.BigDecimal;

import org.springframework.data.geo.Distance;
import org.springframework.data.geo.Metrics;

public final class DistancePayloads {

    private static final BigDecimal MAX_METERS =
            new BigDecimal("200000");

    private DistancePayloads() {
    }

    public static BigDecimal toMeters(DistancePayload input) {
        if (input == null
                || input.value() == null
                || input.unit() == null) {

            throw new IllegalArgumentException(
                    "Distance must have value and unit");
        }

        BigDecimal factor = switch (input.unit()) {
            case "m" -> BigDecimal.ONE;
            case "km" -> new BigDecimal("1000");
            default -> throw new IllegalArgumentException(
                    "Unit must be m or km");
        };

        BigDecimal meters = input.value().multiply(factor);

        if (meters.signum() < 0
                || meters.compareTo(MAX_METERS) > 0) {

            throw new IllegalArgumentException(
                    "Distance must be within 0..200000 m");
        }

        return meters;
    }

    public static Distance toDistance(DistancePayload input) {
        BigDecimal meters = toMeters(input);
        double kilometers = meters.movePointLeft(3).doubleValue();

        return new Distance(
                kilometers,
                Metrics.KILOMETERS);
    }

    public static DistancePayload canonical(
            DistancePayload input) {

        return new DistancePayload(toMeters(input), "m");
    }
}
~~~

The maximum radius in this code is an illustrative policy, not a global ceiling imposed by Spring Data.

Equivalent input example:

~~~java
DistancePayload a =
        new DistancePayload(
                new BigDecimal("1.5"), "km");

DistancePayload b =
        new DistancePayload(
                new BigDecimal("1500"), "m");

boolean equivalent =
        DistancePayloads.toMeters(a)
                .compareTo(DistancePayloads.toMeters(b)) == 0;
~~~

compareTo checks the numeric value of BigDecimal. Do not use equals if the goal is numeric equivalence, because scales may differ.

### 6.1. Where rounding occurs must be defined

If the contract allows precision only up to centimeters, the application must choose:

- Reject inputs with higher precision.
- Or round using a documented rounding mode.

The example above does not enforce that scale limit yet; it only converts units and validates bounds.

Do not round early multiple times when going from m to km and then to a display unit. Keep a sufficiently accurate canonical representation and round where required by the contract.

## 7. Range serialization must preserve both values and bound kinds

Two ranges:

~~~text
[100, 500]
[100, 500)
~~~

share the same endpoint values yet differ in meaning at 500.

Serializing only:

~~~json
{
  "min": 100,
  "max": 500
}
~~~

cannot express that difference unless the contract fixes the bound types for both endpoints.

A more flexible schema:

~~~json
{
  "unit": "kg",
  "lower": {
    "kind": "INCLUSIVE",
    "value": 100.00
  },
  "upper": {
    "kind": "EXCLUSIVE",
    "value": 500.00
  }
}
~~~

A range without an upper bound:

~~~json
{
  "unit": "kg",
  "lower": {
    "kind": "INCLUSIVE",
    "value": 100.00
  },
  "upper": {
    "kind": "UNBOUNDED",
    "value": null
  }
}
~~~

In this illustrative contract, both lower and upper objects are required. UNBOUNDED explicitly represents an unbounded side; omitting upper entirely does not automatically imply the same meaning.

### 7.1. DTOs for bounds

~~~java
public enum BoundKind {
    INCLUSIVE,
    EXCLUSIVE,
    UNBOUNDED
}
~~~

~~~java
import java.math.BigDecimal;

public record DecimalBoundPayload(
        BoundKind kind,
        BigDecimal value) {
}
~~~

~~~java
public record WeightRangePayload(
        String unit,
        DecimalBoundPayload lower,
        DecimalBoundPayload upper) {
}
~~~

Place each public type in its own Java file when implementing. These snippets are not a single Java file and do not require creating extra source files at this writing stage.

### 7.2. Converting to Range<BigDecimal> with validation

~~~java
import java.math.BigDecimal;
import java.util.Optional;

import org.springframework.data.domain.Range;

public final class WeightRanges {

    private WeightRanges() {
    }

    public static Range<BigDecimal> decode(
            WeightRangePayload input) {

        if (input == null || !"kg".equals(input.unit())) {
            throw new IllegalArgumentException(
                    "Weight range must use unit kg");
        }

        Range.Bound<BigDecimal> lower =
                bound(input.lower());
        Range.Bound<BigDecimal> upper =
                bound(input.upper());

        Optional<BigDecimal> from = lower.getValue();
        Optional<BigDecimal> to = upper.getValue();

        if (from.isPresent() && to.isPresent()) {
            int order = from.get().compareTo(to.get());

            if (order > 0) {
                throw new IllegalArgumentException(
                        "Lower must not exceed upper");
            }

            if (order == 0
                    && (!lower.isInclusive()
                        || !upper.isInclusive())) {

                throw new IllegalArgumentException(
                        "Empty ranges are not permitted in this policy");
            }
        }

        return Range.of(lower, upper);
    }

    private static Range.Bound<BigDecimal> bound(
            DecimalBoundPayload input) {

        if (input == null || input.kind() == null) {
            throw new IllegalArgumentException(
                    "Each bound must have a kind");
        }

        if (input.kind() == BoundKind.UNBOUNDED) {
            if (input.value() != null) {
                throw new IllegalArgumentException(
                        "UNBOUNDED must not have a value");
            }

            return Range.Bound.unbounded();
        }

        if (input.value() == null
                || input.value().signum() < 0) {

            throw new IllegalArgumentException(
                    "Finite bound must have a non-negative value");
        }

        return switch (input.kind()) {
            case INCLUSIVE ->
                    Range.Bound.inclusive(input.value());
            case EXCLUSIVE ->
                    Range.Bound.exclusive(input.value());
            case UNBOUNDED ->
                    throw new IllegalStateException(
                            "UNBOUNDED already handled");
        };
    }
}
~~~

This policy picks one unit, rejects negative weights, and rejects certain empty ranges under BigDecimal ordering. Those are application rules, not the full capabilities of Range.

A codec serializing in the reverse direction must also read each Bound and preserve its kind and value. Do not serialize unbounded into a fake large number.

### 7.3. Convert units before checking order

If another contract gives lower and upper their own separate units, normalize both sides to the same unit before comparing.

~~~text
lower = 2 kg
upper = 1500 g
~~~

is not an ascending range merely because the numeric value 2 is smaller than 1500.

Better yet, pick a single shared unit at the range level if that fits the API.

Multiplying by a positive factor preserves order. A conversion that reverses order or loses precision cannot be applied simply by mapping both endpoints and assuming every bound type remains valid.

## 8. Time: keep time zone, unit, and precision explicit

### 8.1. Numeric timestamps require a unit

A large integer can represent epoch seconds, epoch milliseconds, or another convention.

If choosing epoch time, the field name or schema must make it explicit:

~~~json
{
  "createdAtEpochMillis": 1795568400000
}
~~~

Do not use a heuristic like "large enough numbers are milliseconds" as a default data contract. It easily causes valid data to be misinterpreted.

### 8.2. ISO-8601 and representing the same Instant

Another option is exposing timestamps with an explicit offset:

~~~json
{
  "createdAt": "2026-11-25T00:00:00Z"
}
~~~

The following two representations denote the exact same instant:

~~~java
import java.time.Instant;
import java.time.OffsetDateTime;

Instant a = Instant.parse(
        "2026-11-25T00:00:00Z");

Instant b = OffsetDateTime.parse(
        "2026-11-25T07:00:00+07:00")
        .toInstant();

boolean sameMoment = a.equals(b);
~~~

Direct string comparison will miss that equivalence.

LocalDateTime contains neither an offset nor a zone. If input is local time, the application must have a rule determining the zone instead of silently assuming an undocumented time zone.

### 8.3. Time ranges must preserve endpoint semantics

An explicit payload:

~~~json
{
  "fromInclusive": "2026-11-25T00:00:00Z",
  "untilExclusive": "2026-11-26T00:00:00Z"
}
~~~

can be converted to:

~~~java
Range<Instant> period =
        Range.rightOpen(fromInclusive, untilExclusive);
~~~

The snippet assumes both Instants have been parsed and checked for order.

Do not rename untilExclusive to a generic field named to and mislead clients into treating it as inclusive of the endpoint.

### 8.4. Precision across the store

Java may retain a different level of precision from a column type or driver.

If the database truncates or rounds timestamps, a round-trip from Java through the store will not necessarily preserve every original digit.

Document the supported precision, normalize at a well-defined point, and test readback. Do not add an arbitrary tolerance just to make tests pass without understanding how the store altered the value.

## 9. Point and coordinate order

A general Point holds x and y. When an application uses it for geographic locations, it must define what the two axes mean.

A public DTO can choose:

~~~json
{
  "longitude": 106.70,
  "latitude": 10.78
}
~~~

If the adapter defines x as longitude and y as latitude:

~~~java
import org.springframework.data.geo.Point;

Point point = new Point(longitude, latitude);
~~~

This is the convention chosen for that adapter; it is not a claim that every number pair in Point represents geographic coordinates in the same reference system.

For a longitude/latitude contract in degrees, validate:

- Finite values.
- Longitude lies within the range defined by the API, typically -180 to 180.
- Latitude lies within the range defined by the API, typically -90 to 90.
- Axis order when converting to store format.
- Coordinate reference system and corresponding angular units.

Do not swap axes just because a UI names its variables lat and lon in a different order.

A Range of coordinates or a bounding box also does not automatically express every geographic situation, such as a window crossing the antimeridian. That is a concern of the concrete geographic query model.

## 10. Vector and Score require compatible metadata

### 10.1. Vector is not just a JSON array

Vector has existed since Spring Data Commons 3.5 and can be created from API-supported numeric representations. Some internal representations are not suitable for converting arbitrarily to float/double arrays. See the [Vector API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/Vector.html).

An application contract can choose:

~~~json
{
  "model": "catalog-embedding-v1",
  "encoding": "float32",
  "dimensions": 3,
  "values": [0.1, 0.2, 0.3]
}
~~~

Three dimensions here serve only as an example, not a production embedding configuration.

Verify:

- Actual element count matches dimensions and the target index.
- Model/profile is permitted for the query path.
- Numeric type and precision conform to the contract.
- Elements are non-null and contain no disallowed special values.
- Payload does not exceed supported size limits.

Two vectors with the same dimension count generated by two different embedding models do not necessarily belong to the same comparable space.

Do not treat changing a model label as a valid vector conversion. Also do not pad with zeros or truncate elements to make dimensions match unless the algorithm and contract explicitly define that behavior.

### 10.2. Score needs semantics, not just a scale

A search response can choose:

~~~json
{
  "score": 0.9,
  "scoreProfile": "catalog-search-v1",
  "higherIsBetter": true
}
~~~

These labels are an application contract. They must accurately reflect how the adapter produces results.

Do not convert a score from distance to similarity merely by changing a label or always using `1 - value`. The normalization function must match the source score's definition and value range.

A numeric value alone also does not mean probability. Serializing 0.9 as 90% can change the meaning perceived by the client.

If the application uses Score, Similarity, or SearchResults, check that the Spring Data release line supports those APIs; this group of types was introduced in Commons 4.0. Do not assume every API in the same package exists in every version.

## 11. JSON configuration and conversions across layers are not identical

### 11.1. ObjectMapper example for DTOs and Java time

With the Jackson 2 branch and corresponding Java time dependency:

~~~java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.databind.json.JsonMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

ObjectMapper mapper = JsonMapper.builder()
        .addModule(new JavaTimeModule())
        .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
        .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
        .build();
~~~

This illustrates configuring a standalone mapper. In a Spring Boot application, integrate the policy into the ObjectMapper actually used by the HTTP converters, avoiding creating a separate default mapper and assuming endpoints share the same configuration.

The FAIL_ON_UNKNOWN_PROPERTIES flag expresses a choice to reject unknown properties. It does not automatically govern every kind of type coercion, duplicate keys, or domain data rules.

Example of reading a DTO and normalizing:

~~~java
DistancePayload input = mapper.readValue(
        """
        {
          "value": 1.5,
          "unit": "km"
        }
        """,
        DistancePayload.class);

DistancePayload output =
        DistancePayloads.canonical(input);

String json = mapper.writeValueAsString(output);
~~~

The serializer emits the public DTO data. The codec enforces units and value domains. Both responsibilities stay distinct.

### 11.2. Query parameters do not always follow the same path as JSON bodies

A converter in Spring's ConversionService can convert query-parameter strings into a Java type.

A Jackson deserializer, on the other hand, processes JSON via an HTTP message converter. Configuring one does not automatically prove the other changed.

Similarly, a custom converter for database mapping belongs to the storage module's configuration. It does not automatically act as a JSON input reader.

| Data crossing | What to check |
| --- | --- |
| Query parameter | Argument resolver, ConversionService, or corresponding formatter |
| JSON body | Actual HttpMessageConverter and ObjectMapper |
| XML body | Selected XML converter/parser |
| Database | Store module mapping and custom conversions |
| Message queue/cache | Serializer and version for that message/cache |

You can share domain normalization functions such as toMeters across adapters. Still, each entry path must be wired properly to that function.

### 11.3. Library support modules do not replace application schemas

A Jackson module may provide serializers/deserializers for certain Spring Data types. Verify the exact library and version line in use.

Do not assume registering a module will:

- Support all Commons types.
- Choose business units for the application.
- Enforce validation.
- Stay compatible with schemas inferred independently by older clients.
- Standardize storage formats across all store types.

If a public API must maintain a stable schema, explicit DTOs and mappers minimize coupling to internal serialization details.

## 12. Legacy input compatibility via an explicit adapter

Suppose an older version accepted:

~~~json
{
  "radiusKm": 1.5
}
~~~

The newer version wants to accept:

~~~json
{
  "radius": {
    "value": 1500,
    "unit": "m"
  }
}
~~~

During a compatibility window, a boundary DTO can accept both forms while rejecting requests that send both simultaneously.

~~~java
import java.math.BigDecimal;

public record NearbyRequest(
        DistancePayload radius,
        BigDecimal radiusKm) {
}
~~~

~~~java
public final class NearbyRequests {

    private NearbyRequests() {
    }

    public static DistancePayload normalize(
            NearbyRequest request) {

        if (request == null) {
            throw new IllegalArgumentException(
                    "Request must not be null");
        }

        boolean hasCurrent = request.radius() != null;
        boolean hasLegacy = request.radiusKm() != null;

        if (hasCurrent == hasLegacy) {
            throw new IllegalArgumentException(
                    "Exactly one of radius or radiusKm must be provided");
        }

        DistancePayload selected = hasCurrent
                ? request.radius()
                : new DistancePayload(
                        request.radiusKm(), "km");

        return DistancePayloads.canonical(selected);
    }
}
~~~

This policy does not guess the unit from a numeric value. The legacy field is named radiusKm and its contract defines the unit, giving the adapter a sound basis for conversion.

Even when both forms send an equivalent distance, the example still rejects them. The goal is to avoid having one input source describe the same data in two ways. Another application may pick a different rule, provided it is documented and tested.

### 12.1. Changes that can still break contracts

| Change | Compatibility risk |
| --- | --- |
| Changing m to km without converting value | Alters data meaning |
| Making unit mandatory | Older clients omit the field |
| Changing closed min/max to half-open range | Changes query result set |
| Changing epoch millis to seconds under same field name | Timestamps are misinterpreted |
| Renaming enum values accepted from clients | Older payloads may fail to parse |
| Changing vector model | Matching dimensions do not guarantee compatibility |
| Changing score profile | Old thresholds or ranking direction may no longer hold |
| Adding response fields | Strict legacy readers may reject them |

"Compatibility" must consider both producers and consumers, not merely whether the new server can parse an old JSON payload.

### 12.2. Reader/writer matrix

| Writer | Reader | What to verify |
| --- | --- | --- |
| Old | New | Legacy adapter reads and normalizes properly |
| New | Old | Which schema old readers receive; whether versioned endpoints are needed |
| New | New | Current schema and validation work properly |
| Data persisted by old version | New code | Is version identified and converted soundly? |

Reading multiple input formats does not require the server to return multiple output formats forever. A canonical output simplifies new clients, though changing output for old clients must follow a proper versioning strategy.

Do not silently change the meaning of an old field and consider an unchanged field name to be compatible.

### 12.3. Missing, null, and zero values

With a typical DTO record, an omitted field and a field explicitly sent as null may both deserialize to null under the active configuration.

If a PATCH API needs to distinguish:

- Omitted: keep existing value.
- Sent as null: clear value.
- Sent as 0: set value to 0.

then an explicit presence model or patch mechanism is needed. Do not use a single Double or bare null to represent every state.

NearbyRequest in the example is a request choosing one complete radius representation, not a PATCH implementation.

## 13. Persisted data, messages, and caches also need contracts

A store can persist Distance as a number paired with a unit, a normalized number, an embedded object, or a native type supported by the module.

Decide:

- Which representation is canonical at the storage layer.
- How schema versions are identified.
- How far precision and units are preserved.
- Which meaning indexes and queries read.
- How older data is migrated or read compatibly.

Do not alter the storage representation merely through an HTTP serializer change and assume all queries still behave accurately.

For messages or caches, Java class names and internal field layouts of a dependency do not automatically form a durable schema across upgrades.

An application-managed envelope can include a schemaVersion alongside concrete data. That version must have real reader/writer rules, not just an added number without handling differences.

## 14. Testing round-trips by meaning

### 14.1. JSON DTO round-trip

~~~java
DistancePayload canonical =
        DistancePayloads.canonical(
                new DistancePayload(
                        new BigDecimal("1.5"), "km"));

String encoded =
        mapper.writeValueAsString(canonical);

DistancePayload decoded =
        mapper.readValue(
                encoded, DistancePayload.class);

assertEquals("m", decoded.unit());
assertEquals(
        0,
        new BigDecimal("1500")
                .compareTo(decoded.value()));
~~~

This snippet assumes the Jackson 2 mapper and assertion imports are configured.

The test does not force the JSON to contain exact string representations `1500.0` or `1500` if the contract only requires numeric equivalence.

If a schema intentionally uses decimal strings with a specific format, then string formatting becomes an explicit part to test separately.

### 14.2. Metric conversion and tolerance

A cross-metric check can use a tolerance per the chosen policy:

~~~java
Distance original =
        new Distance(5.0, Metrics.KILOMETERS);

Distance restored = original
        .in(Metrics.MILES)
        .in(Metrics.KILOMETERS);

assertEquals(
        original.getValue(),
        restored.getValue(),
        1e-9);
~~~

The tolerance in the snippet is merely an illustrative value for that calculation, not a default tolerance for every distance or every store.

Do not compare doubles via strings rounded in a display step and use that to conclude domain conversion is accurate.

### 14.3. Range round-trip

With the bound schema, verify all of:

- Lower value.
- Lower kind.
- Upper value.
- Upper kind.
- Unit.
- Unbounded states.

Also testing `contains` right at the endpoints catches bugs that turn EXCLUSIVE into INCLUSIVE even though both numbers stay the same.

### 14.4. Additional test matrix

| Group | Key scenarios |
| --- | --- |
| Distance | Equivalent m/km, negatives, exceeding cap, missing/unknown units |
| Range | All bound kinds, unbounded, lower greater than upper |
| Time | Same Instant with different offsets, epoch in right unit, precision across store |
| Point | Correct axis order, finite values, coordinate ranges |
| Vector | Dimension mismatch, wrong model, invalid elements |
| Score | Profile and score direction match contract |
| JSON parser | Coercion, unknown properties, duplicate keys per policy |
| Compatibility | Old format, new format, both sent, neither sent |
| Runtime | Endpoint's actual ObjectMapper/converters |
| Store | Persist, read back, and query accurately after conversion |

In-memory codec tests verify normalization. HTTP tests verify serializers and real wiring. Store tests verify mapping and real precision. Never use one kind of test as a substitute conclusion for all data paths.

## 15. Common mistakes

| Mistake | Consequence | Resolution |
| --- | --- | --- |
| Serializing only a numeric value | Loses unit or profile | Use a schema carrying full metadata |
| Treating Serializable as JSON support | Wrong deserialization or contract | Check serializers and DTOs |
| Treating normalized distance as meters | Queries use wrong distances | Pick explicit metrics and adapters |
| Changing unit without converting number | Changes physical value | Use consistent conversion logic |
| Comparing BigDecimal with equals everywhere | Different scales look numerically unequal | Choose comparison matching the goal |
| Keeping only min/max of a flexible Range | Loses bound kinds | Encode kind and unbounded explicitly |
| Guessing seconds/millis from magnitude | Misinterpreted timestamps | State unit in field name/schema |
| Treating matching dimensions as same vector model | Searches wrong vector space | Verify model/index/profile |
| Treating database converter as JSON converter | One path works, the other fails | Configure each adapter in the right place |
| Undocumented fallback unit | Masks input errors or misreads old clients | Use grounded legacy adapters |
| Testing only output strings | Misses semantic shifts | Test round-trips and boundary values |
| Changing output without checking old readers | Breaks clients despite cleaner new schema | Check compatibility matrix |

## 16. Practice exercises

1. Design a distance DTO with value and unit, choosing a canonical unit.
2. Normalize m/km and enforce limits before constructing Distance.
3. Describe a Range preserving all bound kinds and unbounded states.
4. Choose a time format with explicit units/offsets.
5. If using coordinates, define axis order and coordinate reference system.
6. If using vectors or scores, define compatible model/profile metadata.
7. Write an adapter recognizing legacy input with a known unit.
8. Reject conflicting inputs instead of silently picking one value.
9. Verify codecs, HTTP, and store layers with appropriate round-trips.
10. Explain which changes alter only representation and which alter data meaning.

The exercise is complete when data flowing across layers preserves **values, units, bounds, precision, and context**, and all supported input formats have **explicit parsing and normalization rules**.
