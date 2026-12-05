# Score, Similarity, and ScoringFunction by version

## 1. A single number is not enough to understand relevance

A search result with a score of `0.8` does not tell you whether it is good or bad. That value could be:

- A distance, where smaller usually means closer.
- A similarity, where larger usually means more similar.
- A score transformed by the backend from an underlying metric.
- A normalized value used by the application for a specific search contract.

In the **Shared Data Types** chapter of the **SPRING_DATA_COMMONS** module, three abstractions help preserve this essential context:

| Type | Primary role |
| --- | --- |
| `Score` | A numeric value paired with scoring function metadata |
| `Similarity` | A `Score` subtype carrying normalized similarity semantics in `[0, 1]` |
| `ScoringFunction` | Describes the scoring function used or requested |

They commonly appear in vector search, though executing the search itself still belongs to the storage module and backend. The shared types do not automatically create vector indexes or make every repository support the same search operation.

After this lesson, you can:

- Identify the version milestone introducing these APIs.
- Distinguish a raw score from a normalized similarity.
- Choose comparison direction and thresholds according to score semantics.
- Use factories and ranges for their intended purposes.
- Preserve required metadata when passing scores from repositories to services or APIs.

## 2. Version milestone and package to use

The three APIs in this article belong to the package:

```java
org.springframework.data.domain
```

Corresponding imports:

```java
import org.springframework.data.domain.Score;
import org.springframework.data.domain.Similarity;
import org.springframework.data.domain.ScoringFunction;
```

They were introduced in **Spring Data Commons 4.0**. The `Since: 4.0` milestone is documented in [Score 4.0.0 API](https://docs.spring.io/spring-data/commons/docs/4.0.0/api/org/springframework/data/domain/Score.html), [Similarity at tag 4.0.0](https://raw.githubusercontent.com/spring-projects/spring-data-commons/4.0.0/src/main/java/org/springframework/data/domain/Similarity.java), and [ScoringFunction at tag 4.0.0](https://raw.githubusercontent.com/spring-projects/spring-data-commons/4.0.0/src/main/java/org/springframework/data/domain/ScoringFunction.java).

| Commons version | How to apply |
| --- | --- |
| 3.x and earlier lines | Do not use these three new classes/interfaces in that package; use application abstractions or module-specific APIs currently supported |
| From 4.0 onward, with APIs described here | You can use `Score`, `Similarity`, `ScoringFunction`, and related types |
| When migrating across versions | Check the exact APIs, overloads, and vector search integration of the corresponding storage module |

A module may already have returned search scores via its own API prior to Commons 4.0. That does not mean those scores were `org.springframework.data.domain.Score`.

The Java examples below take the API at **tag 4.0.0** as a concrete baseline. Do not infer an API's presence solely from a Spring Boot version name or a `current` doc page describing a different release line.

When implementing, inspect the resolved dependencies and version management platform. Upgrading Commons alone inside an incompatible ecosystem is not sufficient configuration for working vector search.

## 3. Score: numeric value and scoring function together

### 3.1. Creating and reading Score

```java
ScoringFunction cosine = ScoringFunction.cosine();

Score rawScore = Score.of(0.8, cosine);

double value = rawScore.getValue();
String functionName = rawScore.getFunction().getName();
```

In the 4.0 API, `Score` is an immutable value object. It holds a `double` value and a `ScoringFunction`. The factory above packages the metadata; it does not compute cosine from two vectors.

You can create a score without specifying a function:

```java
Score scoreWithoutFunction = Score.of(0.8);
```

The single-parameter factory uses `ScoringFunction.unspecified()`. This value expresses that no specific function description was supplied, not a default choice of cosine or Euclidean.

Factory and accessor details are documented in the [Score API](https://docs.spring.io/spring-data/commons/docs/4.0.0/api/org/springframework/data/domain/Score.html).

### 3.2. Do not assume the same value range for all scores

For example, raw cosine similarity can be negative for two non-zero real vectors. Meanwhile, pure Euclidean distance is non-negative and can exceed 1.

```java
Score rawCosine = Score.of(-0.2, ScoringFunction.cosine());
Score distance = Score.of(2.4, ScoringFunction.euclidean());
```

Those two values do not carry the same semantics even though both have type `Score`. Do not apply a blanket rule such as "score must be between 0 and 1" to every backend-returned score.

In application code, still verify that values are finite and conform to the backend contract. A value-object factory does not replace business validation or metric verification.

Example of a boundary layer enforcing its own requirement:

```java
import java.util.Objects;

static Score finiteScore(double value, ScoringFunction function) {
    if (!Double.isFinite(value)) {
        throw new IllegalArgumentException("Score must be a finite number");
    }

    return Score.of(value, Objects.requireNonNull(function));
}
```

This is the application policy in the example. It does not claim every backend returns the same value range.

### 3.3. Score is typically metadata for a single search run

The same document can have different scores for different query vectors. A score is not necessarily a durable attribute of the entity itself.

Therefore, it is usually better to keep scores in search results or result DTOs rather than overwriting the domain entity on every read. Data such as IDs, status, auditing metadata, and relevance scores have different lifecycles.

## 4. ScoringFunction: describes the measure, not an in-place vector calculator

### 4.1. Common factories

```java
ScoringFunction euclidean = ScoringFunction.euclidean();
ScoringFunction cosine = ScoringFunction.cosine();
ScoringFunction dotProduct = ScoringFunction.dotProduct();
ScoringFunction unspecified = ScoringFunction.unspecified();
```

The interface provides `getName()` along with factories describing common options. At the 4.0 milestone, this interface does not expose a method like `calculate(vectorA, vectorB)`.

Creating `ScoringFunction.cosine()` does not run a query, generate embeddings, or compute a similarity matrix. The executing backend or adapter is responsible for applying the measure.

Interface details are in [ScoringFunction 4.0.0](https://raw.githubusercontent.com/spring-projects/spring-data-commons/4.0.0/src/main/java/org/springframework/data/domain/ScoringFunction.java).

### 4.2. Functions have different semantics

| Underlying mathematical measure | Meaning | Typical direction for choosing better results |
| --- | --- | --- |
| Euclidean distance | L2 distance between two vectors | Smaller |
| Cosine similarity | Directional alignment, magnitude-independent after norm division | Larger |
| Dot product | Sum of element-wise products, influenced by magnitude | Larger in maximum inner product search |

This table describes the raw mathematical measures. A backend may return a transformed score, such as turning distance into a value that increases as relevance increases. Always verify the actual meaning of returned values rather than looking only at config names.

At tag 4.0.0, the `VectorScoringFunctions` enum also includes `TAXICAB` and `HAMMING`, in addition to `EUCLIDEAN`, `COSINE`, and `DOT_PRODUCT`:

```java
import org.springframework.data.domain.VectorScoringFunctions;

ScoringFunction hamming = VectorScoringFunctions.HAMMING;
```

The presence of a constant does not guarantee the storage module supports that metric in its indexes or queries. See [VectorScoringFunctions 4.0.0](https://raw.githubusercontent.com/spring-projects/spring-data-commons/4.0.0/src/main/java/org/springframework/data/domain/VectorScoringFunctions.java).

### 4.3. Describing a function does not change index configuration

A score labeled cosine does not turn an index configured for Euclidean into cosine. Likewise, writing a `ScoringFunction` implementation with a new name does not teach the backend how to execute that measure.

Maintain consistency across:

- The metric the index or query actually uses.
- The value returned by the backend.
- How the adapter interprets or normalizes scores.
- The metadata received by services and clients.

A function name helps carry context, yet it does not capture the entire search context such as embedding model, index version, dataset, and normalization policy.

## 5. Similarity: a score subtype with normalized semantics

### 5.1. Value range and interpretation direction

`Similarity` is a final subclass of `Score`. Its standard semantics are:

```text
0.0: least similar on the active scale
1.0: most similar on the active scale
```

Standard factory:

```java
Similarity similarity = Similarity.of(
        0.9,
        ScoringFunction.cosine());
```

`Similarity.of(...)` checks that the value lies in `[0, 1]` at the API milestone covered here. Values outside the range are rejected with `IllegalArgumentException`. Details are in the [Similarity 4.0.0 source code](https://raw.githubusercontent.com/spring-projects/spring-data-commons/4.0.0/src/main/java/org/springframework/data/domain/Similarity.java).

Example to contrast:

```java
Score raw = Score.of(-0.2, ScoringFunction.cosine());

// Not suitable for the normalized similarity factory:
// Similarity.of(-0.2, ScoringFunction.cosine());
```

A negative raw cosine value can be mathematically valid. It must be interpreted or transformed under an appropriate contract before being used as a normalized similarity.

### 5.2. `of` does not perform normalization itself

The call:

```java
Similarity.of(0.8, ScoringFunction.euclidean());
```

accepts a value `0.8` already interpreted as a normalized similarity associated with the specified function. It does not take a raw distance of `0.8` and apply a formula to convert distance to similarity.

Similarly:

```java
Score.of(0.8, ScoringFunction.cosine());
Similarity.of(0.8, ScoringFunction.cosine());
```

can hold the same numeric value and function descriptor yet differ in interpretation: one is packaged as a score, while the other is declared to be a normalized similarity.

Do not convert a raw score into a similarity simply by calling a different constructor/factory without knowing how the backend or adapter defines the scale.

### 5.3. `raw` skips validation; it is not a converter

The API also provides:

```java
Similarity trusted = Similarity.raw(
        0.9,
        ScoringFunction.cosine());
```

The `raw` factory constructs an instance without running the range validation that `of` performs, intended for data already guaranteed by a trusted source. It does not transform a raw distance or raw cosine into a normalized similarity.

At boundaries accepting values from clients or unverified sources, explicitly validate finiteness, value range, and permitted functions. Do not use `raw` to bypass validation errors.

### 5.4. Normalized does not mean probability

A similarity of `0.9` does not inherently mean "90% chance the document answers correctly". It is a value on a similarity scale, not a calibrated probability.

Two systems both returning `[0, 1]` can use different embedding models, transformations, and data distributions. Sharing the same format enables uniform handling, but does not guarantee that equal numbers mean equal business quality.

## 6. Numeric example: same vectors, different score meanings

Given query vector `q = (1, 0)` and four candidates:

| Candidate | Vector | Raw cosine similarity | Euclidean distance | Dot product |
| --- | --- | --- | --- | --- |
| A | `(1, 0)` | `1.0` | `0.0` | `1.0` |
| B | `(0.8, 0.6)` | `0.8` | Approximately `0.63246` | `0.8` |
| C | `(-1, 0)` | `-1.0` | `2.0` | `-1.0` |
| D | `(2, 0)` | `1.0` | `1.0` | `2.0` |

Numbers in the table illustrate the raw mathematical formulas before any backend-specific score transformation.

The three underlying formulas:

```text
dot(q, x) = sum of q[i] * x[i]

cosine(q, x) = dot(q, x) / (norm(q) * norm(x))

euclidean(q, x) = sqrt(sum of (q[i] - x[i])^2)
```

Cosine requires both vectors to have non-zero norms for the formula above to be defined.

Candidate D highlights the differences:

- It points in the same direction as the query, so cosine is 1.
- It differs from the query in magnitude, so Euclidean distance is 1.
- Its magnitude makes the dot product equal 2.

Therefore, do not switch from one metric to another while keeping the same threshold interpretation and ordering assumptions.

An example representing D's scores:

```java
Score cosineOfD = Score.of(1.0, ScoringFunction.cosine());
Score distanceOfD = Score.of(1.0, ScoringFunction.euclidean());
Score dotProductOfD = Score.of(2.0, ScoringFunction.dotProduct());
```

### 6.1. An illustrative normalization formula

Suppose an application defines its own rule:

```text
normalizedSimilarity = (rawCosine + 1) / 2
```

Under this custom rule:

| Raw cosine | Example's normalized similarity |
| --- | --- |
| `-1.0` | `0.0` |
| `0.0` | `0.5` |
| `0.8` | `0.9` |
| `1.0` | `1.0` |

Illustrative adapter code:

```java
static Similarity normalizeCosineForThisApi(double rawCosine) {
    if (!Double.isFinite(rawCosine)
            || rawCosine < -1.0
            || rawCosine > 1.0) {
        throw new IllegalArgumentException(
                "Raw cosine must lie in [-1, 1]");
    }

    double normalized = (rawCosine + 1.0) / 2.0;
    return Similarity.of(normalized, ScoringFunction.cosine());
}
```

The method name is intentionally tied to the example API's contract. This is not a claim that Commons or every database always uses that formula.

If the backend already returns normalized similarity, applying an extra transformation can skew thresholds. If the backend returns cosine distance instead of cosine similarity, the input no longer matches the meaning expected by the function above either.

### 6.2. Thresholds cannot be carried over mechanically

Under the example's custom formula, requiring:

```text
normalizedSimilarity >= 0.8
```

corresponds to:

```text
rawCosine >= 0.6
```

It is not equivalent to `rawCosine >= 0.8`.

Similarly, if a backend uses squared L2 distance, thresholds on distance and squared distance must be interpreted differently even though the ordering may match.

When changing indexes or backends, verify the transformation before carrying an old business threshold into the new system.

## 7. Ranges, thresholds, and comparison ordering

### 7.1. Creating a range for raw scores

```java
import org.springframework.data.domain.Range;

ScoringFunction euclidean = ScoringFunction.euclidean();

Range<Score> distanceBand = Score.between(
        Score.of(0.0, euclidean),
        Score.of(0.5, euclidean));
```

In the 4.0 API, `Score.between(...)` creates a range inclusive at both bounds. The example expresses the value interval from `0.0` to `0.5` for raw distance under the chosen contract.

Creating a range does not run a search. The storage module must have a query path that supports accepting and interpreting the corresponding range.

In the application, verify that both bounds share the same score type, same function, proper order, and same context. Do not treat the ability to create a `Range` as proof that two scores are comparable.

### 7.2. Creating a range for normalized similarity

```java
ScoringFunction cosine = ScoringFunction.cosine();

Range<Similarity> similarityBand =
        Similarity.between(0.8, 1.0, cosine);
```

Bounds in this example are also inclusive. If the backend supports normalized thresholds, the adapter or module must translate them into the native expression matching the query/index function.

`Similarity` extends `Score`, yet Java generics do not make `Range<Similarity>` assignable to `Range<Score>`.

When a Java contract requires `Range<Score>`, you can construct the right range type using `Similarity` bounds:

```java
Similarity minimum = Similarity.of(0.8, cosine);
Similarity maximum = Similarity.of(1.0, cosine);

Range<Score> boundsAsScore = Score.between(minimum, maximum);
```

This only satisfies the Java type system. Whether the module understands normalized similarity bounds still must be verified against that module's search API.

The range factories are shown in the source for [Score](https://raw.githubusercontent.com/spring-projects/spring-data-commons/4.0.0/src/main/java/org/springframework/data/domain/Score.java) and [Similarity](https://raw.githubusercontent.com/spring-projects/spring-data-commons/4.0.0/src/main/java/org/springframework/data/domain/Similarity.java).

### 7.3. Choosing a meaningful comparator

At this API milestone, `Score` does not provide a natural ordering via `Comparable`. If sorting in the application, an explicit comparator and context are required.

Example containing only raw Euclidean distances from a single search:

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

List<Score> distances = new ArrayList<>(List.of(
        Score.of(0.4, ScoringFunction.euclidean()),
        Score.of(0.1, ScoringFunction.euclidean()),
        Score.of(1.2, ScoringFunction.euclidean())));

distances.sort(Comparator.comparingDouble(Score::getValue));
```

The nearest distance comes first when sorted ascending.

For verified normalized similarities:

```java
List<Similarity> similarities = new ArrayList<>(List.of(
        Similarity.of(0.6, ScoringFunction.cosine()),
        Similarity.of(0.9, ScoringFunction.cosine()),
        Similarity.of(0.8, ScoringFunction.cosine())));

similarities.sort(
        Comparator.comparingDouble(
                (Similarity value) -> value.getValue()).reversed());
```

Do not mix a raw distance, a raw cosine, and a normalized similarity into the same list and sort solely by `getValue()`.

Even when two values both describe the cosine function, one being a raw score and the other a normalized similarity can still differ in scale. Both score type and normalization policy must be checked.

### 7.4. Top-k differs from a threshold

Top-k caps the number of results; a threshold determines which results qualify. A query requesting at most 10 results with a minimum similarity threshold can return fewer than 10.

In approximate search systems, candidate set quality also depends on index structure and search parameters. Do not treat a threshold or count limit as a guarantee of finding every qualifying document across the entire dataset.

## 8. Keeping Score with each search result

Commons 4.0 provides `SearchResult<T>` to hold content alongside that exact result's score.

Small example without querying a database:

```java
package example.search;

import org.springframework.data.domain.Score;
import org.springframework.data.domain.ScoringFunction;
import org.springframework.data.domain.SearchResult;
import org.springframework.data.domain.Similarity;

public class ScoreExample {

    public static void main(String[] args) {
        ScoringFunction cosine = ScoringFunction.cosine();

        Score nativeScore = Score.of(0.8, cosine);
        Similarity normalized = Similarity.of(0.9, cosine);

        SearchResult<String> hit =
                new SearchResult<>("document-17", normalized);

        System.out.println(nativeScore.getValue());
        System.out.println(nativeScore.getFunction().getName());
        System.out.println(hit.getContent());
        System.out.println(hit.getScore().getValue());
    }
}
```

The values are illustrative data. The code does not derive `0.9` from `0.8`; the application must have a valid normalization policy if those two values are related.

At tag 4.0.0, the `SearchResult(content, Score)` constructor retains the supplied score object. The `double` constructor creates a score with an unspecified function. When the function or normalized similarity type is known, passing the corresponding object preserves better context. See [SearchResult 4.0.0](https://raw.githubusercontent.com/spring-projects/spring-data-commons/4.0.0/src/main/java/org/springframework/data/domain/SearchResult.java).

In a real repository flow:

```text
Query vector and business filters
        |
        v
Storage module selects or identifies metric
        |
        v
Backend executes vector search
        |
        v
Adapter reads native score and metadata
        |
        v
Score or Similarity attached to each SearchResult<T>
        |
        v
Service applies business contract and builds response
```

When using declarative queries or module-specific APIs, verify whether the backend returns a score, which function was used, and whether the adapter performs normalization.

The presence of classes in Commons does not turn an arbitrary derived query into vector search. Keywords, special parameters, indexes, and return types must follow module capabilities; see the [Spring Data Vector Search overview](https://docs.spring.io/spring-data/commons/reference/repositories/vector-search.html).

CRUD, traditional derived queries, pagination, projections, Query by Example, and auditing still retain their own roles. Adding scores to results does not automatically configure those features or give them uniform capabilities across all stores.

## 9. Data contract when exposing scores externally

If a response contains only:

```json
{
  "score": 0.9
}
```

clients may not know whether to sort ascending or descending, whether the value is normalized, or which thresholds are meaningful.

The application can use a clearer DTO:

```java
public record ScoreView(
        double value,
        String representation,
        String function,
        String direction) {
}
```

Example DTO for normalized similarity:

```java
ScoreView scoreView = new ScoreView(
        similarity.getValue(),
        "normalized-similarity",
        similarity.getFunction().getName(),
        "higher-is-better");
```

`similarity` in this snippet is a `Similarity` object whose semantics have been verified by the adapter.

An illustrative response:

```json
{
  "id": "document-17",
  "title": "Repository abstraction",
  "score": {
    "value": 0.9,
    "representation": "normalized-similarity",
    "function": "COSINE",
    "direction": "higher-is-better"
  }
}
```

`COSINE` is the enum constant name at the version milestone illustrated here. If function names are part of a public contract requiring long-term stability, the application can map SDK names to API-managed names.

For raw scores, the interpretation direction should come from the adapter/backend contract. Do not always set `higher-is-better` simply because a field is named `score`.

Internally, you may also need to retain the embedding model, index version, or normalization version for evaluation. Scores from two queries with different contexts should not be mixed and ranked merely because they share a numeric range.

When score semantics change, treat it as a data contract change even though the `value` field still has type `double`.

## 10. Projects not yet on Commons 4.0

If a project is still on Commons 3.x, you can create an application abstraction to preserve semantics instead of replacing scores with an uncontextualized `double`:

```java
package example.search;

public record RelevanceValue(
        double value,
        String function,
        boolean normalized,
        boolean higherIsBetter) {
}
```

This is an application type, not a replacement implementation placed in Spring Data's package.

Each backend adapter is responsible for:

1. Reading the score via the API supported by the current module.
2. Identifying whether it is a distance, similarity, or transformed value.
3. Validating compliance with the contract.
4. Retaining required metadata in the internal type or response DTO.

When upgrading the platform to a release line with the new APIs, you can map the legacy abstraction to `Score` or `Similarity` at the adapter boundary. Do not rename the type and assume semantics have also been converted.

An upgrade plan must check Commons, the storage module, driver, backend, and indexes together. Having the new `Score` API does not prove old queries or index configurations have been compatibly upgraded.

## 11. Practice verifying semantics

### 11.1. Observing fundamental cases

| Operation or scenario | What to verify |
| --- | --- |
| `Score.of(0.8)` | Function is unspecified; does not auto-select a metric |
| `Score.of(-0.2, cosine)` | Raw score can be negative under the right metric |
| `Similarity.of(0.0, cosine)` and `of(1.0, cosine)` | Both endpoints of normalized similarity |
| `Similarity.of(-0.01, cosine)` | Standard factory rejects out-of-range values |
| `Similarity.of(1.01, cosine)` | Not accepted as a valid normalized similarity |
| `NaN` or infinite value at application boundary | Finite-number policy is enforced |
| `Similarity.raw(...)` | Understand validation is skipped; do not use as normalization |
| Range with lower bound exceeding upper bound | Application has an explicit validation policy |
| Scores using different functions | Not ranked together without a defined comparison rule |

When testing computed values, use an appropriate floating-point tolerance rather than relying on string comparisons or requiring exact floating-point equality everywhere.

### 11.2. Testing with the actual module and backend

For an active search query, verify:

- The index or query metric matches the context declared by the adapter.
- Whether returned scores are raw scores or normalized similarities.
- Thresholds are translated in the right direction and with the right formula.
- Relevance ordering matches the contract.
- Tenant filters and business conditions are not bypassed during vector search.
- Embedding model version and vector dimensions match the index.
- Result DTOs keep content paired with their corresponding scores.

A test that merely calls `Score.of(...)` in memory does not prove the backend supports the metric or enforces thresholds accurately.

Do not pick a threshold like `0.8` merely because it looks familiar. Evaluate it against representative data and retain context so you know when the threshold needs recalibration.

## 12. Common mistakes

| Symptom | Cause to investigate | Resolution |
| --- | --- | --- |
| Cannot import types from this article | Commons is actually pre-4.0 or wrong package used | Check resolved dependencies and version-matching APIs |
| Assuming creating ScoringFunction computes scores | Confused metric descriptor with computation engine | Use a suitable backend or computation algorithm |
| Farther results appear first | Sorted raw distance in the wrong direction | Identify native score semantics before choosing a comparator |
| Similarity rejects negative raw cosine | Passed unnormalized value into normalized factory | Apply contract-compliant transformation or keep raw Score |
| Using raw to bypass validation errors | Confused trusted factory with scale conversion | Validate source and semantics; do not skip validation to force data |
| Changed metric while keeping old threshold | Scale and interpretation direction changed | Recalibrate and test thresholds for the new metric |
| Merging and sorting scores from multiple models | Same numeric range without shared calibration | Preserve context and design explicit fusion rules |
| Constant exists, yet backend rejects it | Commons can describe a function the module/index does not support | Check actual module and backend capabilities |
| Client interprets 0.9 as 90% probability | Response contract lacks semantics | Document representation and business meaning clearly |
| New API compiles, yet query fails to run | Updated only value types without compatible vector search integration | Inspect the full stack, adapter, and indexes |

When using a search score, identify the API version, scoring function, value kind, "better" direction, and where normalization occurs. Those details allow `Score`, `Similarity`, and `ScoringFunction` to fulfill their shared role while respecting each data store's capabilities.
