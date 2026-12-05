# Higher/lower score semantics and scoring-function-dependent normalization

Two search results with scores of 0.2 and 0.8 are not enough to decide which result is better. If those are cosine similarities under the usual convention, 0.8 indicates higher similarity. If they are distances to be minimized, 0.2 is the closer result. Even a number between 0 and 1 does not prove it is the probability that the result is correct.

In the **Shared Data Types** chapter of **Spring Data Commons**, this lesson focuses on the semantics of scores in query results. Shared abstractions carry values and results across layers, yet score meaning, ranking direction, and normalization remain tied to the scoring function, module, backend, and query configuration. You cannot pick thresholds or flip sort order solely from a field named `score`.

## 1. A score must be accompanied by a semantic contract

When receiving a score value, you need to know at least:

| Metadata | Question |
|---|---|
| Scoring function | Is this cosine similarity, cosine distance, L2, dot product, or another score? |
| Better direction | Are larger or smaller values preferred? |
| Value range | Can it be negative, is it bounded, is it finite? |
| Transformation | Does the backend return raw values or a transformed score? |
| Computation context | Which query, model, data, and configuration produced the score? |
| Usage policy | Is it used for ranking, threshold filtering, display, or combining sources? |

A Java `double` field carries only a numeric value. A wrapper type for scores or search results must also be used according to the contract of the scoring function and module; type names do not automatically put all numbers on the same scale.

Example of an explicit contract:

```text
function: cosine_similarity
raw score: 0.8
higher is better: true
input vectors: nonzero, same embedding space
```

Another contract:

```text
function: euclidean_distance
raw score: 0.2
higher is better: false
input vectors: same dimensions and data convention
```

The two numbers must not be compared directly as if they came from the same function.

## 2. Similarity and distance have opposite directions

Common conventions:

| Quantity | Typical direction | Notes |
|---|---|---|
| Cosine similarity | Higher is better | For non-zero vectors, mathematical range is [-1, 1] |
| Cosine distance defined as `1 - cosine` | Lower is better | Under this definition, mathematical range is [0, 2] |
| Euclidean/L2 distance | Lower is better | Non-negative, no fixed upper bound without data constraints |
| Squared L2 distance | Lower is better | Square of L2; same order, different values/thresholds |
| Dot product | Usually higher is preferred for maximum inner product search | Vector magnitude affects the value |
| Text search score | Usually higher is preferred | Scale depends on function, query, and corpus statistics |

This table describes well-defined mathematical quantities. A backend may return a transformation of them, such as distance, negative dot product, or a score mapped to a bounded interval.

Therefore, having the word `cosine` in a configuration name is not enough to know whether the response holds cosine similarity or a distance derived from it.

Read the contract of the repository, template, or backend operation in use. Do not infer direction from whether an application DTO field is named `score`, `distance`, `rank`, or `similarity`.

## 3. Cosine similarity and cosine distance

For two non-zero vectors, cosine similarity is defined as:

```text
c = (u · v) / (||u|| × ||v||)
```

If cosine distance is defined by the formula:

```text
d = 1 - c
```

then the same pair of vectors can be described by two different numbers:

| Cosine similarity c | Cosine distance d | Relative interpretation |
|---:|---:|---|
| 1.0 | 0.0 | Same direction |
| 0.8 | 0.2 | More aligned than the c = 0.2 case |
| 0.2 | 0.8 | Less similar than the c = 0.8 case |
| 0.0 | 1.0 | Orthogonal in vector space |
| -1.0 | 2.0 | Opposite directions |

This relationship follows the chosen mathematical definition, not a claim that every backend returns the exact `1 - c` form.

A zero vector has no defined cosine similarity under the formula above because the denominator is 0. You need a policy for such data according to the model and backend; do not silently turn every case into a score of 0 and treat it as a valid match.

Floating-point error can push a computed value near a boundary slightly outside its theoretical range. Tolerance policies must be intentional; do not blindly clamp arbitrary odd scores into [-1, 1] to hide misreading the scoring function.

## 4. L2 and squared L2 preserve order but change thresholds

Euclidean distance:

```text
d = sqrt(sum((u_i - v_i)^2))
```

Squared L2:

```text
d_squared = sum((u_i - v_i)^2)
```

For non-negative distances, squaring preserves order: a smaller distance still has a smaller square. However, thresholds are not preserved.

For example:

```text
d <= 0.5
```

corresponds to:

```text
d_squared <= 0.25
```

If you switch a backend from returning L2 to returning squared L2 while keeping the 0.5 threshold unchanged, the accepted result range has changed.

When vectors are normalized to length 1, the following relation holds:

```text
L2_squared = 2 - 2 × cosine_similarity
```

For instance, a cosine similarity of 0.8 corresponds to squared L2 of 0.4 and L2 of approximately 0.6325 under that condition.

Do not apply this formula to arbitrary vectors without the unit-length condition. Relationships between functions depend on assumptions about the data, not just score field names.

## 5. Vector normalization vs. score normalization

Two operations are often loosely called normalization:

| Operation | What changes | Goal |
|---|---|---|
| Vector normalization | Vector components or length | Bring vectors to a convention such as unit norm |
| Score normalization | Value returned by scoring function | Bring scores to a direction/scale fitting the usage contract |

For unit-norm vectors, dot product equals cosine similarity. For vectors without that condition, dot product also depends on vector magnitude and is not bounded to [-1, 1].

For example, a vector pointing in the same direction with a larger magnitude can receive a higher dot product, even though the angle between the two vectors did not change.

Mapping scores to [0, 1] after a query does not normalize input vectors. Conversely, normalizing vectors does not prove the backend returned a score in [0, 1].

Also do not conflate normalizing a search score with converting units of geographic distance. A distance type with km/miles units and a distance score in an embedding space have different contracts.

## 6. There is no single normalization formula for all scores

Suppose the application wants a higher-is-better value in [0, 1]. Several valid formulas exist under different conditions.

### 6.1. Mapping cosine similarity to [0, 1]

For `c` in [-1, 1]:

```text
s = (c + 1) / 2
```

For example, c = 0.8 yields s = 0.9. This formula preserves the ordering of cosine similarity.

### 6.2. Inverting a non-negative distance

For `d >= 0`, you can choose:

```text
s = 1 / (1 + d)
```

For finite distances, the result lies in (0, 1]. Smaller distances yield larger scores. When d = 0, s = 1.

This is a transformation choice, not a universal default formula used by every Spring Data module.

### 6.3. From cosine distance to the same scale as section 6.1

If you know for certain that `d = 1 - c`, you can use:

```text
s = 1 - d / 2
```

With d = 0.2, the result is 0.9, consistent with `(c + 1) / 2` when c = 0.8.

However, using `1 / (1 + d)` for the same d = 0.2 gives approximately 0.8333. Both invert distance usefully, yet produce different numbers and thresholds.

Do not refer to both generically as "a normalized score of 0.9" and apply the same threshold without documenting the formula.

## 7. Java example: naming transformations after their preconditions

The following functions are an **illustrative application policy**, not mandatory Spring Data score-conversion API names:

```java
final class ApplicationScoreNormalization {

    static double cosineSimilarityToUnitInterval(double cosine) {
        requireFinite(cosine);
        if (cosine < -1.0 || cosine > 1.0) {
            throw new IllegalArgumentException(
                    "Cosine similarity must lie in [-1, 1]");
        }
        return (cosine + 1.0) / 2.0;
    }

    static double cosineDistanceToUnitInterval(double distance) {
        requireFinite(distance);
        if (distance < 0.0 || distance > 2.0) {
            throw new IllegalArgumentException(
                    "Example requires cosine distance = 1 - cosine, in [0, 2]");
        }
        return 1.0 - distance / 2.0;
    }

    static double nonNegativeDistanceToInverseScore(double distance) {
        requireFinite(distance);
        if (distance < 0.0) {
            throw new IllegalArgumentException(
                    "This transformation requires a non-negative distance");
        }
        return 1.0 / (1.0 + distance);
    }

    private static void requireFinite(double value) {
        if (!Double.isFinite(value)) {
            throw new IllegalArgumentException("Score must be finite");
        }
    }
}
```

Function names and domain checks help prevent feeding an unbounded text score into a formula valid only for cosine similarity.

The example intentionally rejects out-of-range values. If an application permits slight floating-point boundary drift, define that policy explicitly and identify the source of error. Do not remove all checks merely because the backend uses floating-point numbers.

In particular, you must know whether the backend already transformed the score. If a value already mapped to [0, 1] passes through `(x + 1) / 2` again, the scale shifts a second time and old thresholds lose their meaning.

## 8. A value in [0, 1] is not automatically a probability

A result with a normalized score of 0.9 does not automatically mean "90% chance of answering correctly" or "90% certainty of belonging to the same topic".

An arithmetic transformation only changes the scale. Interpreting a number as a probability requires a model and calibration/evaluation process tailored to the specific event, dataset, and domain.

Expressions to distinguish:

```text
Normalized similarity score: 0.9
```

and:

```text
Probability that a label is correct: 0.9
```

The second statement requires different evidence than taking cosine and shifting/rescaling it.

When displaying to users, name it accurately such as similarity level or ranking score. Do not relabel it as confidence just because the number can be multiplied by 100.

A score that works well for relative ranking within one query is also not necessarily suitable for automatic accept/reject decisions using a single global threshold.

## 9. Filtering thresholds must be converted with the same formula

Suppose the contract requires cosine similarity of at least 0.8:

```text
c >= 0.8
```

Equivalent forms under the stated assumptions:

| Score form | Corresponding condition |
|---|---|
| Cosine similarity c | c >= 0.8 |
| Cosine distance d = 1 - c | d <= 0.2 |
| Normalized score s = (c + 1) / 2 | s >= 0.9 |
| Inverse score from d, s = 1 / (1 + d) | s >= 1 / 1.2, approximately 0.8333 |
| Squared L2 of unit-norm vectors | d_squared <= 0.4 |

Do not copy the number 0.8 across all score forms and treat it as the same condition.

With transformations that decrease as distance increases, the inequality direction flips when converting to a higher-is-better scale. Also clarify whether exact boundaries are inclusive and use unrounded values in filtering decisions.

A backend-enforced threshold and a post-query filter can behave differently in performance and result count. If you fetch only top-k and filter in memory, the response may contain fewer than k items; post-filtering does not fetch replacements for omitted candidates.

Whether a threshold can be pushed into the query depends on the module, query type, and backend. A score abstraction in Commons does not guarantee every repository has the same threshold parameter or result type.

## 10. Batch min-max normalization changes threshold meaning

One way to normalize scores as higher-is-better is:

```text
s = (raw - minRaw) / (maxRaw - minRaw)
```

This formula depends on the specific result set used to compute min and max.

Suppose three results have raw scores A = 9, B = 8, C = 0:

```text
A → 1
B → 8/9, approximately 0.889
C → 0
```

If only A and B are taken for normalization:

```text
A → 1
B → 0
```

B's raw score did not change, yet its normalized score dropped drastically just because the candidate set changed. A 0.8 threshold across two batches no longer expresses the same quality level.

If all raw scores are equal, the denominator is 0. The application must have a policy for that case; do not let NaN slip into JSON or decision logic implicitly.

Min-max can still be useful for specific purposes, provided it is clearly documented as result-set-relative normalization. Do not treat it as proof that scores across queries, pages, or backends have become globally comparable.

## 11. Maintaining ranking direction in application code

An illustrative application contract:

```java
import java.util.Comparator;
import java.util.List;
import java.util.Objects;

enum ScoreDirection {
    HIGHER_IS_BETTER,
    LOWER_IS_BETTER
}

record ScoreContract(String function, ScoreDirection direction) {

    ScoreContract {
        Objects.requireNonNull(function);
        Objects.requireNonNull(direction);
        if (function.isBlank()) {
            throw new IllegalArgumentException("Scoring function must be specified");
        }
    }
}

record SearchHit(String id, String title, double rawScore) {

    SearchHit {
        Objects.requireNonNull(id);
        Objects.requireNonNull(title);
        if (!Double.isFinite(rawScore)) {
            throw new IllegalArgumentException("Example accepts finite scores only");
        }
    }
}

final class SearchHitOrdering {

    static List<SearchHit> bestFirst(
            List<SearchHit> hits,
            ScoreContract contract) {

        Comparator<SearchHit> byScore =
                Comparator.comparingDouble(SearchHit::rawScore);

        if (contract.direction() == ScoreDirection.HIGHER_IS_BETTER) {
            byScore = byScore.reversed();
        }

        return hits.stream()
                .sorted(byScore.thenComparing(SearchHit::id))
                .toList();
    }
}
```

These types are application-defined, not API signatures promised for every Spring Data module. The example assumes all hits in the list share the same `ScoreContract` and comparable context.

The `id` key breaks ties deterministically within the received list. It does not create a snapshot across requests and does not replace the backend's ordering policy during candidate retrieval.

The function only sorts the received set. If the adapter fetched the wrong top-k in reverse order, reversing the list afterward cannot recover the good results that were never retrieved.

Configure the right ranking direction right in the query path, then use application code to preserve or verify the contract when needed.

## 12. Repository and adapter boundaries must preserve score metadata

An application search port can return hits alongside a score contract description. The module adapter is responsible for converting native results without losing semantics.

Questions to settle at the adapter:

| Topic | Example questions |
|---|---|
| Module result type | Does the score live in a hit, wrapper, or separate metadata? |
| Query function | Is it using cosine, L2, dot product, or which backend function? |
| Returned direction | Did the repository already sort best-first? |
| Transformation | Is the score raw distance or rescaled similarity? |
| Missing values | How is the absence of a score represented? |
| Capability limits | Are thresholds, top-k, paging, or approximate search supported? |

In versions/modules that provide dedicated wrappers for scores, similarities, or search results, use them according to the metadata and contract of the corresponding API. Do not assume every class has an identical `getScore()` method or every scoring function has the same factory/normalizer.

Simply extending `Repository` does not automatically grant vector search capabilities. Derived queries, templates, repository fragments, and index configuration must match the active module.

If a result has no score, do not fill in 0 to plug a gap. For distance, 0 may be the best possible value; for another function, 0 means something else. A missing-score state must be represented explicitly.

Likewise, do not return a raw score without metadata and leave the controller to guess the function from the repository name. That is an inter-layer interface decision that must be maintained when swapping backends.

## 13. Exposing raw and normalized scores clearly

If an API needs to expose both forms, an illustrative schema can be chosen:

```json
{
  "id": "doc-101",
  "title": "Document A",
  "rawScore": {
    "value": 0.2,
    "function": "cosine_distance_1_minus_cosine",
    "direction": "LOWER_IS_BETTER"
  },
  "normalizedScore": {
    "value": 0.9,
    "transform": "cosine_distance_to_unit_interval_v1",
    "direction": "HIGHER_IS_BETTER"
  },
  "searchConfiguration": "catalog-embedding-v3"
}
```

This is an application schema, not the default JSON of every Spring Data result. The transform name expresses the `1 - raw / 2` formula under the chosen cosine distance convention.

Not every endpoint needs to expose raw scores publicly. However, internal layers and diagnostic tools need enough context to explain why a result was accepted or ranked ahead of another.

A configuration version can be tied to the embedding model, vector normalization, scoring function, and transformation rules. Changing a key part of the contract should be reviewed together with thresholds and how clients interpret scores.

Rounding in responses is a presentation decision. Do not use rounded values in place of raw scores in filtering logic or to claim two hits are truly tied.

## 14. Do not compare scores across queries/backends mechanically

A text score of 12 from query A and 8 from query B does not prove query A's result is a better business match. Likewise, cosine similarities from two different embedding models do not automatically share the same quality distribution despite sharing the [-1, 1] range.

Changes that can invalidate old thresholds include:

- Changing the embedding model or input preprocessing.
- Switching from unit-normalized vectors to unnormalized vectors.
- Changing the distance function or the score form returned by the backend.
- Changing corpus/index statistics in text search.
- Changing batch normalization or candidate selection methods.
- Changing multi-source ranking fusion policies.

If combining text and vector scores via a weighted sum, understand the scale and contribution of each source. Simply rescaling both to [0, 1] does not guarantee they are calibrated to be summed as commensurate evidence.

Another approach is combining ranks instead of raw numbers, such as a rank fusion strategy with its own parameters. That remains a search policy to be designed and evaluated, not an automatic behavior obtained just from wrapping results in a shared score type.

Approximate search also requires separate consideration: score normalization does not turn an approximate candidate set into exact global nearest neighbors. If results shift due to index or retrieval configuration, rescaling cannot recover missed candidates.

## 15. Scenarios for verifying score semantics

| Scenario | What to verify |
|---|---|
| Two cosine similarities 0.2 and 0.8 | Under this convention, 0.8 is better |
| Two distances 0.2 and 0.8 | Under a minimization convention, 0.2 is better |
| Cosine similarity 0.8 mapped to [0, 1] | Formula `(c + 1) / 2` yields 0.9 |
| Cosine distance 0.2 per `1 - c` | Using `1 - d / 2` yields 0.9 |
| Same d = 0.2 with inverse distance | Result is approximately 0.8333, not 0.9 |
| Switching L2 to squared L2 | Convert the threshold, do not keep the same number |
| Backend already normalized | Do not apply the transformation a second time unintentionally |
| Min-max across different top-k sets | Do not treat the threshold as a global quality gauge |
| Zero vector in cosine | Follow data/backend policy, do not fake a valid score |
| Missing, NaN, or infinite score | Represent/handle intentionally, do not replace with 0 |
| Equal scores after rounding | Do not infer equal raw scores or original ranks |
| Changing model/scoring function | Re-evaluate thresholds and contract version |

When debugging issues, record the raw score, function, ranking direction, and applied transformation. Recording only a final number may be insufficient to tell whether the bug lies in the query, adapter, normalization, or threshold policy.

## 16. Self-check exercises

### Scenario 1: Always sorting scores descending

An endpoint receives raw Euclidean distance yet reuses the similarity comparator.

**Analysis:** the farthest result in the fetched set may be placed first. Keep the better-direction explicit in the contract and align retrieval and display with that direction.

### Scenario 2: A score of 0.9 is displayed as 90% accuracy

The score was computed from cosine via a linear rescaling formula.

**Analysis:** rescaling does not create probabilities. Label it accurately as similarity level, and only interpret as probability when supported by an appropriate model and calibration.

### Scenario 3: Switching cosine similarity to cosine distance while keeping threshold >= 0.8

The new backend uses `d = 1 - c`.

**Analysis:** both direction and threshold value are wrong. The condition `c >= 0.8` corresponds to `d <= 0.2` under this definition.

### Scenario 4: The same document gets a different normalized score when changing limit

The application normalizes with min-max over the current result set.

**Analysis:** the scale depends on the batch's min/max. Changing candidate count can shift scores even when raw scores stay unchanged; do not treat that threshold as a fixed standard across requests.

### Scenario 5: Assuming normalized vectors mean every score is in [0, 1]

The backend returns another measure such as cosine distance or a score transformed by a custom convention.

**Analysis:** vector normalization and score normalization are two different operations. Know the exact function and result form being received.

### Scenario 6: Assigning 0 to results with no score

An adapter wants to avoid missing values in the DTO.

**Analysis:** 0 can represent the best possible distance or another valid value. Missing-score states must be preserved separately rather than turned into fake ranking evidence.

A score can be used correctly when the application preserves the scoring function, better direction, value range, and applied transformations. Maintain that contract from the module/repository through the service to the API, and choose thresholds and display rules matching those semantics rather than relying on a standalone number.
