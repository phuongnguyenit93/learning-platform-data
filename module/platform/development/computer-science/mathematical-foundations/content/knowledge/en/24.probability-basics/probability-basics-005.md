# Probability of unions, intersections, and complements

In the **Computer Science Mathematical Foundations** module, probability provides the language for describing uncertainty in randomized algorithms, simulation, data transmission, and result analysis. The three most important set operations on events are **union**, **intersection**, and **complement**. They represent "at least one event occurs", "both events occur together", and "the event under consideration does not occur", respectively. Correctly understanding the relationship among these three operations helps compute probabilities without double-counting or omitting outcomes.

## 1. Sample spaces and events

A random experiment can produce multiple outcomes. The **sample space** `Ω` is the set of all possible outcomes. An **event** is a subset of the sample space:

```text
A ⊆ Ω
```

Event `A` occurs when the outcome of the experiment belongs to `A`. For example, when rolling a fair six-sided die:

```text
Ω = {1, 2, 3, 4, 5, 6}
A = {2, 4, 6}  (xuất hiện mặt chẵn)
B = {4, 5, 6}  (xuất hiện số lớn hơn 3)
```

If all elementary outcomes are equally likely, the probability of event `A` is:

```text
P(A) = |A| / |Ω|
```

For a fair die, `P(A)=3/6=1/2`. This counting formula applies directly only when the sample space is finite and elementary outcomes are equally likely. In a general model, probabilities are assigned according to the probability axioms.

## 2. Three operations on events

Since events are subsets of `Ω`, we can use set operations to combine events.

### 2.1. Union: at least one event occurs

The union of two events `A` and `B` is:

```text
A ∪ B = {ω ∈ Ω | ω ∈ A hoặc ω ∈ B}
```

`A ∪ B` occurs when `A` occurs, or `B` occurs, or both occur together. The word "or" here is **inclusive OR**, not excluding the case where both are true.

With the die example:

```text
A = {2, 4, 6}
B = {4, 5, 6}
A ∪ B = {2, 4, 5, 6}
```

The union has four outcomes, so `P(A∪B)=4/6=2/3`.

### 2.2. Intersection: both events occur together

The intersection of two events is:

```text
A ∩ B = {ω ∈ Ω | ω ∈ A và ω ∈ B}
```

`A ∩ B` occurs when the outcome belongs to both `A` and `B` simultaneously.

In the example:

```text
A ∩ B = {4, 6}
```

Therefore `P(A∩B)=2/6=1/3`.

### 2.3. Complement: the event does not occur

The complement of `A`, denoted `Aᶜ` or `Ā`, consists of all outcomes in `Ω` not belonging to `A`:

```text
Aᶜ = Ω \ A = {ω ∈ Ω | ω ∉ A}
```

In the die example:

```text
Aᶜ = {1, 3, 5}
P(Aᶜ) = 3/6 = 1/2
```

`A` and `Aᶜ` cannot occur together, and one of the two certainly occurs. Hence they partition the sample space.

## 3. Probability axioms and basic corollaries

A probability function `P` assigns each event a number in `[0,1]` and satisfies the Kolmogorov axioms:

1. **Non-negativity:** `P(A) ≥ 0` for every event `A`.
2. **Normalization:** `P(Ω)=1`.
3. **Countable additivity:** if `A₁,A₂,...` are pairwise disjoint, then:

```text
P(⋃ᵢ Aᵢ) = Σᵢ P(Aᵢ)
```

From these axioms it follows that:

```text
P(∅) = 0
0 ≤ P(A) ≤ 1
```

With `Aᶜ` being the complement of `A`, the two events `A` and `Aᶜ` are disjoint and their union equals `Ω`. Therefore:

```text
P(A) + P(Aᶜ) = P(Ω) = 1
```

This yields the complement probability formula:

```text
P(Aᶜ) = 1 - P(A)
```

This formula often helps compute a complex event by considering its simpler opposite case.

## 4. Probability formula for the union of two events

When adding `P(A)` and `P(B)`, every outcome belonging to the intersection `A∩B` is counted twice. To correct for double counting, we subtract the probability of the intersection once:

```text
P(A ∪ B) = P(A) + P(B) - P(A ∩ B)
```

This is the **addition formula of probability**, or the inclusion–exclusion principle for two events.

### 4.1. Proof by partitioning

We can write the union into two disjoint parts:

```text
A ∪ B = A ⊔ (B \ A)
```

Since the two parts are disjoint:

```text
P(A ∪ B) = P(A) + P(B \ A)
```

On the other hand:

```text
B = (B \ A) ⊔ (A ∩ B)
P(B) = P(B \ A) + P(A ∩ B)
```

Hence `P(B\A)=P(B)-P(A∩B)`. Substituting into the union expression, we obtain:

```text
P(A ∪ B) = P(A) + P(B) - P(A ∩ B)
```

### 4.2. Die example

With `A={2,4,6}` and `B={4,5,6}`:

```text
P(A) = 3/6
P(B) = 3/6
P(A ∩ B) = 2/6

P(A ∪ B) = 3/6 + 3/6 - 2/6
         = 4/6
         = 2/3
```

If we directly added `3/6+3/6`, the result `1` would be wrong because outcomes `4` and `6` were counted twice.

## 5. Mutually exclusive events

Two events `A` and `B` are **mutually exclusive** if they cannot occur together:

```text
A ∩ B = ∅
```

Then `P(A∩B)=0`, so the union formula simplifies to:

```text
P(A ∪ B) = P(A) + P(B)
```

Example in a single roll of a die:

- `A`: rolling a `1`.
- `B`: rolling a `6`.

The two events are mutually exclusive, so the probability of rolling `1` or `6` is `1/6+1/6=1/3`.

One must not confuse **mutually exclusive** with **independent**. Mutually exclusive means two events cannot occur together; independent means knowing one event occurred does not change the probability of the other. Two events with positive probability that are mutually exclusive are not independent.

## 6. Intersection formula and conditional probability

From the definition of conditional probability, if `P(B)>0`:

```text
P(A | B) = P(A ∩ B) / P(B)
```

We deduce:

```text
P(A ∩ B) = P(A | B) P(B)
```

Similarly, if `P(A)>0`:

```text
P(A ∩ B) = P(B | A) P(A)
```

This is how to compute the intersection probability given information that one event has occurred.

### 6.1. Card drawing example

Draw one card at random from a standard 52-card deck. Let:

- `A`: the drawn card is a heart.
- `B`: the drawn card is a King (K).

There are 13 hearts, 4 Kings, and only one card that is both a heart and a King (King of hearts):

```text
P(A) = 13/52
P(B) = 4/52
P(A ∩ B) = 1/52

P(A ∪ B) = 13/52 + 4/52 - 1/52
         = 16/52
         = 4/13
```

This example illustrates subtracting the intersection when two characteristics can appear together on a single outcome.

## 7. Independent events and the intersection formula

Two events `A` and `B` are independent if:

```text
P(A ∩ B) = P(A)P(B)
```

Then the union formula becomes:

```text
P(A ∪ B) = P(A) + P(B) - P(A)P(B)
```

Example: tossing two independent fair coins. Let `A` be the first toss landing heads and `B` be the second toss landing heads:

```text
P(A) = 1/2
P(B) = 1/2
P(A ∩ B) = 1/4
P(A ∪ B) = 1/2 + 1/2 - 1/4 = 3/4
```

Independent does not mean mutually exclusive. In the example, both tosses can land heads, so the intersection has probability `1/4` different from `0`.

## 8. Union formula for three events

For three events `A`, `B`, `C`, if we add the individual probabilities separately, pairwise intersections are counted twice; the triple intersection is counted three times. We subtract the pairwise intersections, and then add back the triple intersection:

```text
P(A ∪ B ∪ C)
= P(A) + P(B) + P(C)
  - P(A ∩ B) - P(A ∩ C) - P(B ∩ C)
  + P(A ∩ B ∩ C)
```

This is the inclusion–exclusion principle for three sets. The final plus sign corrects for the triple intersection having been subtracted too many times.

With more events, plus and minus signs alternate according to the intersection size:

- Add the probabilities of individual events.
- Subtract the sum of probabilities of pairwise intersections.
- Add the sum of probabilities of triple intersections.
- Continue alternating up to the intersection of all events.

## 9. De Morgan's laws for events

De Morgan's rules in set theory apply directly to events:

```text
(A ∪ B)ᶜ = Aᶜ ∩ Bᶜ
(A ∩ B)ᶜ = Aᶜ ∪ Bᶜ
```

Interpretation:

- "Neither `A` nor `B` occurs" (i.e., neither of the two events occurs) is equivalent to "`A` does not occur and `B` does not occur".
- "Not both `A` and `B` occur together" is equivalent to "at least one of the two events does not occur".

Combined with the complement formula:

```text
P((A ∪ B)ᶜ) = 1 - P(A ∪ B)
P((A ∩ B)ᶜ) = 1 - P(A ∩ B)
```

For example, the probability that at least one of two backup systems works can be computed as `1` minus the probability that both fail, if the "fail" event is properly modeled.

## 10. Monotonicity and probability bounds

If `A⊆B`, then every outcome causing `A` to occur also causes `B` to occur. Therefore:

```text
P(A) ≤ P(B)
```

Since `A⊆A∪B` and `B⊆A∪B`, we have:

```text
P(A) ≤ P(A∪B)
P(B) ≤ P(A∪B)
```

For the intersection:

```text
P(A∩B) ≤ P(A)
P(A∩B) ≤ P(B)
```

From the union formula and the non-negativity of the intersection probability:

```text
P(A∪B) ≤ P(A) + P(B)
```

This is the union bound for two events. For `n` events:

```text
P(⋃ᵢ₌₁ⁿ Aᵢ) ≤ Σᵢ₌₁ⁿ P(Aᵢ)
```

This bound may not be tight because it ignores intersections. It is especially useful when a simple upper bound is needed for the probability that at least one error occurs.

## 11. Application example in computer systems

Suppose a request is sent through two redundant servers. Let:

- `A`: the first server fails during the considered interval.
- `B`: the second server fails during the same interval.

The event of system service outage when both servers fail together is `A∩B`. If the two failures are independent and each server has failure probability `p`, we have:

```text
P(A ∩ B) = p²
```

The probability that at least one server fails is:

```text
P(A ∪ B) = p + p - p² = 2p - p²
```

The probability that both servers stay operational is the complement of `A∪B`:

```text
P((A ∪ B)ᶜ) = 1 - (2p - p²)
             = (1-p)²
```

In practice, the independence assumption may fail if both servers share the same power supply, the same network zone, or the same underlying service. When common-cause failures exist, dependence must be modeled rather than multiplying probabilities by default.

## 12. Example of computing "at least one" using the complement

Toss a fair coin `n` times independently. The probability of getting heads at least once can be computed using the complement:

- `A`: at least one heads.
- `Aᶜ`: all `n` tosses are tails.

Because the tosses are independent:

```text
P(Aᶜ) = (1/2)ⁿ
P(A) = 1 - (1/2)ⁿ
```

For `n=4`:

```text
P(A) = 1 - 1/16 = 15/16
```

Directly counting sequences with at least one `1` bit also works, but the complement is usually shorter because there is only one all-`0` bit sequence.

## 13. Distinguishing union, intersection, complement, and independence

| Concept | Notation | Meaning |
|---|---|---|
| Union | `A∪B` | At least one of the two events occurs |
| Intersection | `A∩B` | Both events occur together |
| Complement | `Aᶜ` | `A` does not occur |
| Mutually exclusive | `A∩B=∅` | The two events cannot occur together |
| Independent | `P(A∩B)=P(A)P(B)` | Occurrence of one event does not change the probability of the other |

The three operations—union, intersection, and complement—are operations on event sets. Mutual exclusivity and independence are different relationships between events. One cannot infer independence merely because two events appear unrelated in description; the probability condition must be checked.

## 14. Problem-solving workflow

1. Identify the sample space and the event to compute.
2. Write the event using set notation: union, intersection, or complement.
3. Draw a Venn diagram or partition the sample space if counting overlaps is error-prone.
4. If using the counting formula `|A|/|Ω|`, check whether elementary outcomes are equally likely.
5. For the union of two events, use `P(A)+P(B)-P(A∩B)`.
6. For the complement, use `1-P(A)`.
7. For the intersection, check whether conditional probability or an independence assumption is available.
8. If events are mutually exclusive, confirm empty intersection before directly adding probabilities.
9. Check that the result lies in `[0,1]` and satisfies bounds like `P(A∩B)≤P(A)`.
10. Explicitly state model assumptions, especially equal likelihood and independence.

## 15. Common mistakes

1. **Treating "A or B" as mutually exclusive:** in probability, union normally includes the case where both occur together.
2. **Adding probabilities without subtracting the intersection:** leads to double counting.
3. **Confusing intersection with union:** intersection requires both events to occur; union only needs at least one.
4. **Forgetting the sample space when taking complements:** `Aᶜ` is always understood relative to the `Ω` under consideration.
5. **Using `P(Aᶜ)=1-P(A)` without identifying the complement:** clearly describe the "not A" case.
6. **Confusing mutual exclusivity with independence:** mutual exclusivity means empty intersection; independence means intersection probability equals the product of probabilities.
7. **Using `P(A∩B)=P(A)P(B)` without independence:** this formula holds only when the two events are independent.
8. **Using favorable outcomes divided by total outcomes when not equally likely:** an appropriate probability distribution must be used.
9. **Omitting the triple intersection when using inclusion–exclusion:** for three events, `P(A∩B∩C)` must be added back after subtracting pairwise intersections.
10. **Assuming union probability always equals the sum of individual probabilities:** this holds only when events are pairwise mutually exclusive.
11. **Assuming system failures are independent by default:** common causes can make failure probabilities dependent.
12. **Not checking the value range:** the final probability must lie between `0` and `1`.

## 16. Self-check

1. What does `A∪B` mean? Answer: at least one of the two events occurs, including the case where both occur together.
2. What does `A∩B` mean? Answer: both `A` and `B` occur together.
3. What is the complementary event `Aᶜ`? Answer: all outcomes in `Ω` not belonging to `A`.
4. What is the complement probability formula? Answer: `P(Aᶜ)=1-P(A)`.
5. What is the union formula for two events? Answer: `P(A∪B)=P(A)+P(B)-P(A∩B)`.
6. When can `P(A)+P(B)` be added directly? When `A∩B=∅`.
7. Must two independent events be mutually exclusive? No; independence allows the intersection to have positive probability.
8. If `A⊆B`, which probability relation holds? `P(A)≤P(B)`.
9. If two events are independent, what is the intersection formula? `P(A∩B)=P(A)P(B)`.
10. Why is computing "occurs at least once" often done via the complement? Because the event "occurs zero times" can be easier to compute.
11. In the union formula for three events, why must the triple intersection be added back? Because after subtracting pairwise intersections, the triple intersection was subtracted too much.
12. What does the union bound for multiple events state? `P(⋃ᵢ Aᵢ)≤ΣᵢP(Aᵢ)`.

Union, intersection, and complement help translate verbal statements into exact operations on events. When computing a union, subtract the intersection to avoid double counting; when computing a complement, subtract the original event's probability from `1`; when computing an intersection, multiply two probabilities only if the events have been proved or assumed independent. These checks are the foundation for building reliable probability models in discrete mathematics and computer science.
