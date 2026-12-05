# Distance, Metric, and unit conventions

A feature that searches for stores within a 500-meter radius can produce results that are off by a factor of a thousand if one layer interprets 500 as meters while another interprets it as kilometers. Such a bug still compiles, the query still runs, and the returned data can still look plausible if you only inspect a few records.

In the **Shared Data Types** chapter of **Spring Data Commons**, `Distance`, `Metric`, and `Metrics` represent a distance value along with its unit convention. They provide an abstraction for integrating modules, but they do not automatically make every data store share the same coordinate system, measurement formula, or geo query protocol. This lesson focuses on preserving unit semantics from the API through the service layer to the storage module.

## 1. Distance consists of a value and a Metric

The types belong to the `org.springframework.data.geo` package:

```java
import org.springframework.data.geo.Distance;
import org.springframework.data.geo.Metric;
import org.springframework.data.geo.Metrics;

Distance radius = new Distance(5, Metrics.KILOMETERS);

System.out.println(radius.getValue());
System.out.println(radius.getMetric());
```

`radius` describes the value 5 in the kilometers metric. Both components must be interpreted together:

| Component | Role |
|---|---|
| `getValue()` | Numeric value in the current metric |
| `getMetric()` | Metric convention accompanying the numeric value |
| `getNormalizedValue()` | Value normalized according to the metric's multiplier |
| `in(targetMetric)` | Creates a distance representation in a compatible target metric |

Extracting only `getValue()` and passing it along as a `double` loses the unit information. A variable named `distance` holding the number 5 cannot tell on its own whether it means 5 km, 5 miles, or a context-neutral value.

`Distance` is a value object representing a distance quantity. Constructing a `Distance` does not compute the distance between two points, query a database, or determine the coordinate system of the data.

## 2. Metric is a conversion convention; Metrics provides built-in options

`Metric` describes metadata for unit conversion, including a multiplier and an abbreviation. `Metrics` provides common built-in metrics:

```java
Metric kilometers = Metrics.KILOMETERS;
Metric miles = Metrics.MILES;
Metric neutral = Metrics.NEUTRAL;
```

Example:

```java
Distance fiveKilometers = new Distance(5, Metrics.KILOMETERS);
Distance threeMiles = new Distance(3, Metrics.MILES);
```

`Metric` should not be treated merely as a display label. Its multiplier participates in normalization and conversion. Two implementations with the same abbreviation but different multipliers do not automatically have the same numeric meaning.

Conversely, the abbreviation is not a parser for arbitrary HTTP strings either. A request sending `unit=km` needs an application rule to map that string to a supported metric.

This mechanism is not a physical unit system with dimensional checking at the Java type level. The application must still maintain consistency regarding the meaning of metrics and how the module uses them.

## 3. NEUTRAL does not default to meters

The following two constructions must be distinguished:

```java
Distance explicit = new Distance(500, Metrics.KILOMETERS);
Distance neutral = new Distance(500);
```

The value-only constructor uses the neutral metric. There is no basis for concluding that `new Distance(500)` always means 500 meters.

The neutral metric is useful when the unit is determined by a specific context or operation. However, there must be a clear contract at the usage site. Depending on the module, data model, and operation, a raw numeric value may be interpreted in coordinate units, according to query conventions, or in some other normalized form.

The following assumptions are unsafe without knowing the context:

```text
Distance(500) definitely means 500 m.
Distance(1) definitely means 1 km.
NEUTRAL automatically inspects the coordinate system to determine the unit.
```

If the public API accepts meters while the query layer uses kilometers, convert 500 meters explicitly into `new Distance(0.5, Metrics.KILOMETERS)`.

Attaching an explicit unit at the application boundary avoids passing a neutral value across multiple layers and leaving the final layer to guess the unit.

## 4. How is the normalized value calculated?

`Distance` uses a multiplier mechanism conceptually structured as:

```text
normalizedValue = value / sourceMetric.multiplier

targetValue = normalizedValue × targetMetric.multiplier
```

For standard geographic metrics, the multiplier is tied to the library's distance normalization convention; it is not simply numbers like 1 and 1000 as in an ordinary meter/kilometer conversion table.

In the corresponding spherical geographic interpretation, the normalized value relates to angular distance according to the model and factor used by the metric. Do not read `getNormalizedValue()` and assume it is a count of meters.

Example:

```java
Distance radius = new Distance(5, Metrics.KILOMETERS);

double kilometers = radius.getValue();
double normalized = radius.getNormalizedValue();
```

The two variables have different meanings. The first is 5 in the km metric; the second has been divided by the multiplier and is no longer a 5 km number suitable for direct display.

A storage module may need the normalized value or have its own converter. The application must use the module's appropriate API rather than passing `normalized` into every geo query simply because it is named normalized.

## 5. Convert using `in` instead of relabeling

Converting kilometers to miles:

```java
Distance original = new Distance(5, Metrics.KILOMETERS);
Distance converted = original.in(Metrics.MILES);

System.out.println(original.getValue());
System.out.println(converted.getValue());
```

The first value remains 5 km. The second is approximately 3.107 miles according to the metric conversion.

The following only creates a different quantity, not a unit conversion:

```java
// 5 miles, not 5 km converted to miles.
Distance relabeled = new Distance(original.getValue(), Metrics.MILES);
```

Conversion must adjust the numeric value, not just swap the label. `in(...)` returns a representation in the target metric; do not assume the original variable changed its metric if you ignore the return value.

Converting back and forth can introduce small floating-point errors. When verifying values, convert to the same metric and use an appropriate tolerance rather than exact equality of two `double` numbers after multiple conversions.

Do not use display-rounded values to re-determine search boundaries. Keep full calculation precision for queries and round only at the presentation layer if required by the contract.

## 6. Normalize units right at the API boundary

An explicit HTTP contract can require both value and unit:

```json
{
  "radius": {
    "value": 500,
    "unit": "m"
  }
}
```

The application chooses kilometers as its internal convention while declaring that it only accepts `m`, `km`, and `mi`.

Example normalizer using modern Java syntax:

```java
import java.util.Locale;

import org.springframework.data.geo.Distance;
import org.springframework.data.geo.Metrics;

final class SearchRadiusPolicy {

    private static final double MAX_RADIUS_KM = 50.0;

    static Distance toKilometers(Double value, String unit) {
        if (value == null || !Double.isFinite(value) || value <= 0) {
            throw new InvalidRadiusException(
                    "Radius must be a finite number greater than 0");
        }
        if (unit == null || unit.isBlank()) {
            throw new InvalidRadiusException("Radius unit must be specified");
        }

        String normalizedUnit = unit.strip().toLowerCase(Locale.ROOT);

        Distance radius = switch (normalizedUnit) {
            case "m" -> new Distance(value / 1000.0, Metrics.KILOMETERS);
            case "km" -> new Distance(value, Metrics.KILOMETERS);
            case "mi" -> new Distance(value, Metrics.MILES)
                    .in(Metrics.KILOMETERS);
            default -> throw new InvalidRadiusException(
                    "Supported units: m, km, mi");
        };

        double kilometers = radius.getValue();
        if (!Double.isFinite(kilometers)
                || kilometers <= 0
                || kilometers > MAX_RADIUS_KM) {
            throw new InvalidRadiusException(
                    "Converted radius must be greater than 0 and not exceed 50 km");
        }

        return radius;
    }
}

final class InvalidRadiusException extends RuntimeException {

    InvalidRadiusException(String message) {
        super(message);
    }
}
```

The 50 km cap is an illustrative policy, not a Spring Data Commons limit. The example chooses to reject a radius of 0; another business case might allow 0 if its meaning and corresponding query behavior are defined.

Post-conversion checks protect the internal contract against overly large values, overflow, or tiny values that lose precision during unit conversion. Do not rely merely on the `Distance` constructor succeeding to conclude that the input is valid for business rules.

At the HTTP layer, `InvalidRadiusException` should be mapped to an input error according to API policy. Do not catch all geo/database errors and turn them into the same "invalid unit" error.

## 7. Check limits after unifying units

Suppose policy permits at most 50 km. The following two requests are equivalent in magnitude despite very different numeric values:

```text
value=1000, unit=m
value=1, unit=km
```

If you only compare the raw value `value <= 50`, the 1000 m request is rejected while the 1 km request is accepted. Conversely, a request in miles can exceed the km limit even though its numeric value looks smaller than 50.

A sensible sequence:

1. Check that value and unit are present and value is finite.
2. Map the unit against the supported set.
3. Convert to the internal convention.
4. Apply business limits in that same convention.
5. Pass `Distance` with an explicit metric into the query layer.

Do not rely on variable names, UI language, or an undocumented default to decide the unit. If a default is desired, document that default explicitly in the API contract and use it consistently.

## 8. You can define a meter Metric, but understand its scope

`Metrics` is not an exhaustive enumeration of every possible unit. You can implement a custom `Metric` when compatible conversions are needed.

Example of a meter metric based on the same conversion scale as kilometers:

```java
import org.springframework.data.geo.Metric;
import org.springframework.data.geo.Metrics;

enum ExtraMetric implements Metric {

    METERS;

    @Override
    public double getMultiplier() {
        return Metrics.KILOMETERS.getMultiplier() * 1000.0;
    }

    @Override
    public String getAbbreviation() {
        return "m";
    }
}
```

Then:

```java
Distance meters = new Distance(500, ExtraMetric.METERS);
Distance kilometers = meters.in(Metrics.KILOMETERS);
```

The target value is about 0.5 km under the corresponding conversion.

The crucial point is that the multiplier must share the same normalization base as the metrics used in conversion. Merely returning the abbreviation `m` with an arbitrary multiplier does not create a meaningful meter metric.

A custom metric working in `Distance` operations does not mean every module, converter, serializer, or data store protocol understands it. Confirm support before passing a new metric into a specific query.

For an API that only needs to accept meters from users, converting to `Metrics.KILOMETERS` right at the boundary as in section 6 is usually simpler than requiring the entire integration pipeline to recognize a new metric.

## 9. Distance does not determine the coordinate system of Point

Example of a point:

```java
import org.springframework.data.geo.Point;

Point origin = new Point(106.7009, 10.7769);
```

`Point` represents x and y values. Whether they mean longitude/latitude, the coordinate reference system, and axis order must be defined by the application and module contracts.

Do not infer that:

```text
Point always has coordinates in meters.
The distance between two Points can be obtained by coordinate differences labeled as KILOMETERS.
A Distance with the km metric will automatically convert any Point to an appropriate coordinate system.
```

With longitude/latitude data, one degree is not a fixed meter distance at every location and direction. With a projected planar coordinate system, the unit might be meters, yet you still must know the exact reference system and operation being used.

`Distance` does not automatically supply a CRS or SRID for the overall query. If the backend requires those details, the application must configure and pass the data according to the backend/module API.

Converting distance units and transforming coordinate systems are two distinct operations. Converting 500 m to 0.5 km does not turn a longitude/latitude pair into planar coordinates.

## 10. Integrating with a module's geo queries

An application contract can keep input types explicit:

```java
import java.util.List;

import org.springframework.data.geo.Distance;
import org.springframework.data.geo.GeoResult;
import org.springframework.data.geo.Point;

interface NearbyShopReader {

    List<GeoResult<Shop>> findNearby(Point origin, Distance maximumDistance);
}
```

This is an **illustrative application port**, not a built-in interface automatically implemented by Spring Data. The module adapter must perform the geo query using an appropriate repository, template, or API.

The service can call:

```java
Distance radius = SearchRadiusPolicy.toKilometers(500.0, "m");
List<GeoResult<Shop>> matches = nearbyShopReader.findNearby(origin, radius);
```

The adapter needs to know:

| Question | Why it must be determined |
|---|---|
| Does the backend support the desired near/within operation? | Commons does not provide every geo operation itself |
| Which coordinate model does the data use? | Affects measurement and query generation |
| Which unit or normalized value does the query expect? | Avoids mixing up `getValue()` and `getNormalizedValue()` |
| Are geo indexes and mappings configured properly? | A Java signature does not create execution support |
| Which metric do result distances use? | Required to represent and compare in the right unit |

Some modules provide geo derived queries or converters accepting `Distance`; other cases require a template, fragment, or custom query. Do not add a `Near` method name to every repository and assume the module supports it.

In particular, a data store's native API might accept meters for one operator while another API or coordinate type has a different convention. When using Spring Data abstractions, verify the exact conversion layer being applied.

## 11. Preserving the metric of result distances

`GeoResult<T>` can accompany a result object with a `Distance`. When building a response, avoid sending just a unitless number:

```json
{
  "shopId": 101,
  "distance": 0.48
}
```

The client does not know whether 0.48 is km, miles, or another value. A clearer contract:

```json
{
  "shopId": 101,
  "distance": {
    "value": 0.48,
    "unit": "km"
  }
}
```

A DTO can normalize to km if the adapter provided a compatible geographic metric and the contract permits it:

```java
import org.springframework.data.geo.Distance;
import org.springframework.data.geo.Metrics;

record DistanceView(double value, String unit) {

    static DistanceView fromGeographicDistance(Distance distance) {
        if (distance.getMetric() != Metrics.KILOMETERS
                && distance.getMetric() != Metrics.MILES) {
            throw new IllegalArgumentException(
                    "Response example only accepts distances defined as km or mi");
        }

        Distance kilometers = distance.in(Metrics.KILOMETERS);
        return new DistanceView(kilometers.getValue(), "km");
    }
}
```

Restricting metrics in the example is a contract choice. If the application supports other metrics, extend the policy intentionally.

If the adapter receives a raw number defined by the backend as meters, convert it to an explicit metric according to the adapter contract before building the DTO. Do not take a neutral `Distance` and call `in(KILOMETERS)` as though `NEUTRAL` inherently meant meters.

How a JSON library serializes a framework type directly by default is not necessarily the API schema the application wants to maintain. DTOs make values, units, and rounding policies explicit.

## 12. Search radius and returned distance serve two distinct roles

A request may use a 5 km radius, while each store can be 0.48 km, 1.2 km, or 4.9 km away from the origin. Do not populate each result's distance field with the request's radius.

Distinguish between:

| Quantity | Meaning |
|---|---|
| Search radius | Query limit/scope requested by the user |
| Distance to each result | Value determined by measurement or query for that item |
| Average distance if present | Aggregate quantity across a result set under a specific contract |

The radius unit and the result display unit may differ if there is an explicit conversion. For example, the API accepts meters, the service uses km, and the UI displays miles.

However, every conversion must preserve the source meaning. A backend-normalized value must not be labeled as a result distance in km merely because the request radius uses km.

If the data store computes distance using a spherical model or another approximation, the result is not automatically road-network path length. `Distance` does not turn geographic distance into driving distance or travel time.

## 13. Comparing, rounding, and search boundaries

When comparing values in application code, unify the metric first:

```java
Distance limit = new Distance(5, Metrics.KILOMETERS);
Distance candidate = new Distance(3, Metrics.MILES);

double candidateKm = candidate.in(Metrics.KILOMETERS).getValue();
boolean within = candidateKm <= limit.getValue();
```

This example only illustrates numeric comparison between two distances that already share compatible semantics. It does not replace the backend's geographic check or boundary tolerance policy.

Do not compare `3 <= 5` directly and draw a conclusion merely because the number 3 miles is smaller than the number 5 km. Numbers must be in the same unit before comparing with ordinary arithmetic operators.

For points near the radius boundary, understand the measurement formula, storage precision, and the query operator's boundary-inclusion policy. Do not add an arbitrary epsilon and treat it as a universal fix for geo discrepancies.

Rounding for display must also be documented. If a result is rounded from near 0.500 km to a display figure, the client should not use the rounded display number to reverse-engineer exact query inclusion.

Keep sufficient precision during computation; round in the response or UI when required, and apply the same display rule to equivalent results.

## 14. Common mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Using `new Distance(500)` to express meters without a contract | Backend may interpret a different unit | Convert to an explicit metric before querying |
| Changing metric while keeping the same numeric value | 5 km becomes 5 miles | Use the appropriate `in(...)` conversion |
| Displaying `getNormalizedValue()` as meters | Value and label disagree | Display `getValue()` after converting to the public metric |
| Comparing km numbers directly with mile numbers | Wrong radius conclusions | Normalize to the same metric |
| Passing `getValue()` into a native API with a different unit | Query too wide or too narrow | Place conversion rules in the adapter |
| Custom metric changing only the abbreviation | Wrong conversions | Use a compatible multiplier and confirm module support |
| Assuming Point carries a CRS | Misinterpreted coordinates | Document coordinate system and module conventions |
| Rounding before querying | Shifts search boundaries | Preserve precision until the presentation step |
| Using request radius as every result's distance | Semantically wrong response | Use each result's actual distance |
| Exposing unitless distance numbers | Clients must guess the unit | Return value with unit or a clearly defined schema |

A unit mismatch usually does not throw an exception. Therefore, verifying only that "the query succeeded without errors" or "some records were returned" is insufficient to confirm the contract is right.

## 15. Scenarios for verifying the unit contract

Useful learning scenarios:

| Input/condition | Expected behavior to define |
|---|---|
| 500 m | Converts to 0.5 km per internal policy |
| 1 km and 1000 m | Produce equivalent scope after conversion |
| 1 mi | Converts to approximately 1.609 km per metric |
| Missing unit | Reject or use documented default, never guess |
| Unsupported unit | Return an intentional input error |
| Negative or 0 | Follow the chosen radius policy |
| NaN/infinity if appearing at internal boundary | Never enter query as a valid radius |
| Value exceeding limit after conversion | Reject under the same standard unit |
| Result returns neutral metric | Adapter must resolve semantics before building response |
| Point near boundary | Cross-check against backend model and operator semantics |
| Custom metric | Verify conversion and integration chain support |

For equivalent input pairs, compare converted values within an appropriate tolerance. For query results, use test data whose locations and distances are determined under the backend's model, not just record counts.

These scenarios must also preserve tenant/permission filters. Normalizing radius correctly does not by itself guarantee the query only reads authorized data.

## 16. Self-check exercises

### Scenario 1: Request sends radius=500 without a unit

The frontend assumes meters; the backend creates `new Distance(500)`.

**Analysis:** the unit contract is missing. `NEUTRAL` does not automatically mean meters. Document the unit, normalize at the boundary, and pass an explicit metric into the query path.

### Scenario 2: Converting 5 km to miles with a new constructor

The code uses `new Distance(old.getValue(), Metrics.MILES)`.

**Analysis:** the code created 5 miles. To preserve the represented length, use the proper conversion such as `old.in(Metrics.MILES)`.

### Scenario 3: Sending normalizedValue in the response labeled as m

The team assumes normalized always means normalized to meters.

**Analysis:** `Distance`'s normalized value is based on the metric's multiplier, not a guarantee of meters. Convert to the public metric and read the numeric value in that metric.

### Scenario 4: A newly created meter Metric works in `in(...)` but the query fails

The backend adapter does not handle the new metric as expected.

**Analysis:** Commons' conversion capability and module integration support are two separate conditions. Normalize to a standard metric before calling the adapter, or add explicit adapter support.

### Scenario 5: Two coordinates differ by 0.01, so it is labeled 0.01 km

The actual data is longitude/latitude.

**Analysis:** coordinate degrees cannot be turned into km simply by attaching a label. Use a measurement appropriate to the chosen coordinate system and geographic model.

### Scenario 6: A result 480 m away is returned with distance=500 because the request searched within 500 m

The response reuses the input radius.

**Analysis:** radius is the query limit, whereas result distance is the distance to that specific item. Keep the source and meaning of the two quantities separate.

Using `Distance` effectively starts with keeping the numeric value and metric together. Standardize units at the boundary, distinguish the current value from the normalized value, and let the module adapter handle geo conventions properly before exposing results with explicit units.
