# ThreadLocalRandom: Bound Limits and Handling Invalid Inputs in Java

**Topic:** Java 7 — ThreadLocalRandom  
**Lesson:** Bound limits and invalid inputs  
**Practice environment:** Java 17+; `java.util.concurrent.ThreadLocalRandom` debuted in Java 7 yet **remains a current API**. Examples use the Java standard library, preferring currently supported techniques; no obsolete knowledge or legacy APIs are used.

## 1. Why do bound limits matter?

An application rarely needs every possible value of a numeric type. It needs values in **a domain with business meaning**: a list index, retry wait time, a 1–6 die, a sampling ratio, or simulation values within a given interval.

`ThreadLocalRandom.current()` obtains the pseudorandom generator appropriate for **the currently executing thread**. However, the generator **cannot guess the business meaning of the bounds**. It only enforces the method's contract. If the application passes wrong bounds, three problems can happen:

1. Java throws `IllegalArgumentException` because the range is **invalid**.
2. Java still generates a valid number per the API, yet the application **misunderstands the upper bound**, leading to off-by-one bugs.
3. Before calling the API, the application **computes a bound that overflows**, causing the passed input to differ from what was intended.

For instance, for a 5-element list, valid indices are `0..4`. The right call is:

```java
int index = ThreadLocalRandom.current().nextInt(5);
```

For a die with faces `1..6`:

```java
int die = ThreadLocalRandom.current().nextInt(1, 7);
```

**The two calls do not use the same input bounds** because they represent domains differently. Clearly understanding `origin` (lower bound) and `bound` (**exclusive** upper bound) is the foundation for using randomness safely.

### 1.1. Three goals of this lesson

- Read the contracts of the `nextInt`, `nextLong`, and `nextDouble` overloads accurately and spot invalid cases.
- Protect application boundaries: validate inputs, prevent overflow, avoid wrong index selection, and keep `NaN`/Infinity out of probability ranges.
- Write tests properly for pseudorandom data: **check properties and exceptions**, rather than hardcoding an incidentally generated number.

This material covers **bounds and invalid inputs**, not a lesson claiming `ThreadLocalRandom` performance or instructing how to create security keys with a PRNG.

## 2. Central rule: the half-open interval [origin, bound)

For two-bound overloads:

```java
int value = ThreadLocalRandom.current().nextInt(origin, bound);
```

The value satisfies:

```text
origin <= value < bound

Lower bound: origin inclusive.
Upper bound: bound EXCLUSIVE.
Validity condition: origin < bound.
```

For example, `nextInt(-3, 4)` can generate `-3, -2, -1, 0, 1, 2, 3` — **never 4**.

It is not a closed interval `[origin,bound]`. It is not an open-both-ends interval `(origin,bound)`. The notation `[a,b)` is called a **half-open interval**.

### 2.1. Why is the half-open design useful?

- The length of an array slice `[lo, hi)` equals `hi-lo` when that difference does not overflow.
- Two adjacent intervals `[0,5)` and `[5,10)` neither overlap nor leave gaps.
- `nextInt(list.size())` naturally yields indices `0..size-1`.
- `for (int i=0; i<length; i++)` loops use the same convention.
- `[1,6)` and `[1,7)` differ by exactly one value, 6; easy to check for off-by-one errors.

**Overflow note:** even though values are represented as half-open intervals, computing `bound-origin` in `int`/`long` is not always safe. A later section isolates this bug.

### 2.2. Summary table of overloads and invalid inputs

| API | Result domain | Validity condition | Common mistake |
| --- | --- | --- | --- |
| `nextInt()` | Full `int` domain | No bound | Trying to force non-negative with `Math.abs` |
| `nextInt(bound)` | `[0,bound)` | `bound > 0` | `bound = 0` for an empty list |
| `nextInt(origin,bound)` | `[origin,bound)` | `origin < bound` | Confusing bound as inclusive; equal bounds |
| `nextLong()` | Full `long` domain | No bound | Assuming result is non-negative |
| `nextLong(bound)` | `[0,bound)` | `bound > 0` | Zero/negative bound or overflowing bound computation |
| `nextLong(origin,bound)` | `[origin,bound)` | `origin < bound` | Computing `long` width manually and overflowing |
| `nextDouble()` | `[0.0,1.0)` | No bounds passed | Using `<= 1.0` as a loose test |
| `nextDouble(bound)` | `[0.0,bound)` | Positive bound per contract | Zero/negative bound; external non-finite input |
| `nextDouble(origin,bound)` | `[origin,bound)` | Origin must be less than bound | Equal, reversed, or non-finite arguments |
| `nextBoolean()` | `true`/`false` | No bounds passed | Thinking random boolean itself verifies authorization |

For `double`, applications should **validate finite values with `Double.isFinite`** before calling if bounds come from untrusted input. That a floating-point operation accepts/converts infinities in some implementation is no reason to treat `NaN`/Infinity as a meaningful probability range.

### 2.3. A single value is still a valid range

`nextInt(5,6)` always returns 5. `nextLong(100L,101L)` always returns 100. A half-open interval can contain **exactly one integer value**.

Conversely, `nextInt(5,5)` is an **empty range** and throws `IllegalArgumentException`. If an application wants to treat an empty domain as "no choice available," define that logic explicitly and return `Optional`/an error message; do not expect the PRNG to invent a dummy value.

## 3. Reading nextInt arguments and testing real error cases

### 3.1. Four cases to distinguish

```java
ThreadLocalRandom rng = ThreadLocalRandom.current();

int any = rng.nextInt();       // Can be negative, 0, or positive.
int index = rng.nextInt(10);   // 0..9.
int value = rng.nextInt(-3, 4); // -3..3.
int one = rng.nextInt(5, 6);   // Always 5.
```

This is a snippet used inside an appropriate class/method, requiring `ThreadLocalRandom` imported. For `nextInt(bound)`, `bound` must be **positive**. With two bounds, `origin` can be negative as long as it is less than `bound`.

`nextInt(0)`, `nextInt(-1)`, `nextInt(3,3)`, and `nextInt(4,3)` are all invalid inputs and should have tests.

### 3.2. Runnable program: int ranges and four exceptions

Create `IntBoundsDemo.java`:

```java
import java.util.concurrent.ThreadLocalRandom;
public class IntBoundsDemo {
  public static void main(String[] args) {
    ThreadLocalRandom rng = ThreadLocalRandom.current();
    boolean valid = true;
    for (int i = 0; i < 10_000; i++) {
      int value = rng.nextInt(-11, 12);
      valid &= value >= -11 && value < 12;
    }
    int failures = 0;
    try { rng.nextInt(0); } catch (IllegalArgumentException ex) { failures++; }
    try { rng.nextInt(-1); } catch (IllegalArgumentException ex) { failures++; }
    try { rng.nextInt(4, 4); } catch (IllegalArgumentException ex) { failures++; }
    try { rng.nextInt(5, 4); } catch (IllegalArgumentException ex) { failures++; }
    System.out.println("range-valid=" + valid);
    System.out.println("single-value=" + rng.nextInt(5, 6));
    System.out.println("invalid-rejected=" + failures);
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all IntBoundsDemo.java
java IntBoundsDemo
```

**Verified stdout:**

```text
range-valid=true
single-value=5
invalid-rejected=4
```

**Explanation:** 10,000 samples from `[-11,12)` are checked against the **API invariant** rather than printing actual numbers. The `nextInt(5,6)` call has 5 as its only valid value. Four invalid calls are caught by their **expected exception type**, rather than catching broad `Exception` and silently ignoring it.

### 3.3. Valid input for Java, yet wrong for the target

For example, `nextInt(1,6)` is **valid** in Java, but if you intend to roll a six-sided die it is **wrong for business logic** because it only yields `1..5`. This bug is hard to catch with tests that only catch exceptions — you must test the bound policy by verifying **input conventions**.

Conversely, `nextInt(1,7)` is correct for `1..6`. Do not use "how many times 6 appeared" as an acceptance test; verify that the bound logic represents all 6 values.

## 4. nextLong: large limits and subtraction overflow

A `long` value has a wider domain than `int`. Usage:

```java
long number = ThreadLocalRandom.current().nextLong(1_000L, 2_000L);
```

The value satisfies `1000 <= number < 2000`.

**Do not compute range size manually** via:

```java
long width = upperExclusive - lowerInclusive;
```

...when both bounds can be near `Long.MIN_VALUE` and `Long.MAX_VALUE`. The subtraction can overflow even though **`lowerInclusive < upperExclusive`** holds. `ThreadLocalRandom.nextLong(origin,bound)` handles the range per contract; there is no need for the application to compute a `long` width and apply manual modulo.

### 4.1. Runnable program: range spanning nearly the whole long domain

Create `LongBoundsDemo.java`:

```java
import java.util.concurrent.ThreadLocalRandom;
public class LongBoundsDemo {
  public static void main(String[] args) {
    ThreadLocalRandom rng = ThreadLocalRandom.current();
    boolean fullRangeValid = true;
    for (int i = 0; i < 10_000; i++) {
      long value = rng.nextLong(Long.MIN_VALUE, Long.MAX_VALUE);
      fullRangeValid &= value >= Long.MIN_VALUE && value < Long.MAX_VALUE;
    }
    int failures = 0;
    try { rng.nextLong(0L); } catch (IllegalArgumentException ex) { failures++; }
    try { rng.nextLong(7L, 7L); } catch (IllegalArgumentException ex) { failures++; }
    try { rng.nextLong(9L, 2L); } catch (IllegalArgumentException ex) { failures++; }
    System.out.println("extreme-range-valid=" + fullRangeValid);
    System.out.println("single-long=" + rng.nextLong(100L, 101L));
    System.out.println("invalid-rejected=" + failures);
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all LongBoundsDemo.java
java LongBoundsDemo
```

**Verified stdout:**

```text
extreme-range-valid=true
single-long=100
invalid-rejected=3
```

**Key point:** `Long.MIN_VALUE` and `Long.MAX_VALUE` can be valid bounds to the two-argument overload because `origin` is less than `bound`, even though their mathematical difference exceeds `Long.MAX_VALUE`. **Do not replace this with `Math.abs(nextLong()) % width`** due to overflow, modulo bias, and bound bugs.

### 4.2. Wanting the entire long domain

If no limit is needed, use `rng.nextLong()`. It can return negative or positive numbers, including values near the extremes. If a code path requires a strictly positive `long`, use `rng.nextLong(positiveBound)` or separate validation, rather than applying `Math.abs` to all possible values.

### 4.3. A huge range is not necessarily "invalid"

Manually computing `width` and overflowing is an **application calculation bug**, not proof that the generator cannot handle the range. However, if the domain imposes a maximum width limit (e.g., one request can only pick across 1,000 IDs), check using a wider type or overflow-checked subtraction and report a **business error**, rather than mistaking the RNG's technical limits for a policy.

## 5. nextDouble: half-open with floating point and non-finite inputs

`nextDouble()` returns a value in `[0.0,1.0)`. Overloads with `bound` or `origin`/`bound` also use an exclusive upper bound.

Example:

```java
double p = ThreadLocalRandom.current().nextDouble();
double x = ThreadLocalRandom.current().nextDouble(-0.75, 0.5);
double y = ThreadLocalRandom.current().nextDouble(0.75);
```

This is a snippet. We have `0.0 <= p < 1.0`, `-0.75 <= x < 0.5`, and `0.0 <= y < 0.75`.

**Validation for `double` inputs must be stricter than for `int`/`long`** when data comes from requests:

- `NaN` makes ordinary comparisons behave unusually: `NaN < 1.0` is `false` and `NaN >= 1.0` is also `false`.
- `Double.POSITIVE_INFINITY` or `Double.NEGATIVE_INFINITY` makes no sense in many probability or latency ranges.
- `origin == bound`, even when both are `0.0` or `-0.0`, does not form a domain of positive width.
- Do not call `nextDouble(Double.NaN,1.0)` and rely on the result for business logic.
- Validate both `Double.isFinite(origin)` and `Double.isFinite(bound)` before applying numeric policies.
- At very high precision, consider rounding; do not assume a range between two real numbers **always has infinitely many representable `double` values**.

### 5.1. Runnable program: double ranges and invalid bounds

Create `DoubleBoundsDemo.java`:

```java
import java.util.concurrent.ThreadLocalRandom;
public class DoubleBoundsDemo {
  public static void main(String[] args) {
    ThreadLocalRandom rng = ThreadLocalRandom.current();
    boolean valid = true;
    for (int i = 0; i < 10_000; i++) {
      double a = rng.nextDouble(-0.75, 0.5);
      double b = rng.nextDouble(0.75);
      valid &= a >= -0.75 && a < 0.5 && b >= 0.0 && b < 0.75;
    }
    int errors = 0;
    try { rng.nextDouble(0.0); } catch (IllegalArgumentException ex) { errors++; }
    try { rng.nextDouble(2.0, 2.0); } catch (IllegalArgumentException ex) { errors++; }
    try { rng.nextDouble(5.0, -5.0); } catch (IllegalArgumentException ex) { errors++; }
    System.out.println("finite-range-valid=" + valid);
    System.out.println("invalid-rejected=" + errors);
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all DoubleBoundsDemo.java
java DoubleBoundsDemo
```

**Verified stdout:**

```text
finite-range-valid=true
invalid-rejected=3
```

Random samples are not printed because they differ across runs. **Testing** rests on numeric invariants and exception counts for clearly invalid bounds.

### 5.2. Why not generate with `origin + rng.nextDouble()*(bound-origin)`?

A manual transformation can run into:

- Overflow or Infinity in `bound-origin` even when both bounds are finitely representable.
- Rounding producing results at or outside the desired bound if not carefully handled.
- `NaN`/Infinity from input.
- A distribution different from what you expect when handling unusual bounds.

Prefer `rng.nextDouble(origin,bound)`, combined with external validation for domain rules. Do not write a custom numeric sampler without clear justification and mathematical tests.

## 6. Validating inputs at the application boundary before calling the RNG

For numbers arriving from forms, HTTP requests, config, or databases, process in three layers:

```text
Raw input (string/JSON)
       |
       v
Parse to exact type, catch NumberFormatException
       |
       v
Validate domain (origin < bound, max width, quotas, finite)
       |
       v
ThreadLocalRandom.current().nextInt/nextLong/nextDouble
       |
       v
Use result under explicit business rules
```

**Do not rely solely on the PRNG's exceptions for all input validation.** It knows whether bounds are valid, not business rules like "each request may select across at most 1,000 IDs."

### 6.1. Checking width without int overflow

If `origin` and `exclusiveBound` are `int`, subtracting in `long` avoids overflow:

```java
long width = (long) exclusiveBound - origin;
if (origin >= exclusiveBound || width > maxAllowedWidth) {
    throw new IllegalArgumentException("invalid interval");
}
```

This is a snippet; `maxAllowedWidth` is defined by the application. The cast to `long` must occur **before the subtraction**, not after:

```java
long wrong = (long) (exclusiveBound - origin); // Int subtraction may already overflow.
```

This is a snippet **illustrating a bug**. If `width` from `long` bounds can overflow within `long` itself, use a policy with `Math.subtractExact`/`BigInteger`/other comparison rules.

### 6.2. Runnable program: parsing and enforcing domain limits

Create `BoundsValidationDemo.java`:

```java
import java.util.concurrent.ThreadLocalRandom;
public class BoundsValidationDemo {
  static int sampleLimited(int origin, int exclusiveBound) {
    long width = (long) exclusiveBound - origin;
    if (origin >= exclusiveBound || width > 1_000L)
      throw new IllegalArgumentException("invalid or too-wide interval");
    return ThreadLocalRandom.current().nextInt(origin, exclusiveBound);
  }
  public static void main(String[] args) {
    int sample = sampleLimited(-5, 5);
    int errors = 0;
    try { sampleLimited(5, 5); } catch (IllegalArgumentException ex) { errors++; }
    try { sampleLimited(6, 2); } catch (IllegalArgumentException ex) { errors++; }
    try { sampleLimited(-1_000, 1_000); } catch (IllegalArgumentException ex) { errors++; }
    try { Integer.parseInt("2147483648"); } catch (NumberFormatException ex) { errors++; }
    System.out.println("sample-valid=" + (sample >= -5 && sample < 5));
    System.out.println("input-errors=" + errors);
    System.out.println("max-width-accepted=" + (sampleLimited(0, 1_000) >= 0));
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all BoundsValidationDemo.java
java BoundsValidationDemo
```

**Verified stdout:**

```text
sample-valid=true
input-errors=4
max-width-accepted=true
```

**Four errors counted:**

1. `origin==bound` creates an empty domain.
2. `origin>bound` reverses the bounds.
3. `width=2,000` exceeds the 1,000 quota.
4. The string `"2147483648"` exceeds `Integer.MAX_VALUE`, so `Integer.parseInt` throws `NumberFormatException`.

The program cleanly separates **parse errors**, **numeric range errors**, and **width policy errors**. These are three distinct reasons that can map to appropriate user messages/API responses.

### 6.3. Why does width>1,000 not replace origin<bound?

When `origin==bound`, `width=0`, which is not greater than 1,000 yet is still an **empty domain**. When `origin>bound`, `width` is negative, so an upper-width check also fails to catch it. Therefore validate **`origin < bound`** first; the width quota comes afterward.

### 6.4. Distinguish sample count from width

A request might ask for `nextInt(0,10)` **100 million times**. Bounds are valid and width is small, yet the job can still cause CPU DoS. Hence you must check **`sampleCount`**, deadlines, concurrency quotas, and output volume **in addition to** bound checks.

## 7. Closed intervals [min,max] and the max+1 bug

The `ThreadLocalRandom.nextInt(origin,bound)` interface uses an **exclusive bound**, whereas business rules sometimes specify **both bounds inclusive**.

An error-prone example:

```java
int number = ThreadLocalRandom.current().nextInt(min, max + 1);
```

This snippet is **conditional**: if `max==Integer.MAX_VALUE`, `max+1` overflows to `Integer.MIN_VALUE`. The call then receives a negative upper bound and may throw an exception or represent the wrong range.

### 7.1. Safe approach for any closed int interval

For `int`, you can convert the bound to `long` **before adding 1**:

```java
static int randomInclusive(int min, int max) {
    if (min > max) throw new IllegalArgumentException("min > max");
    long upperExclusive = (long) max + 1L;
    return Math.toIntExact(ThreadLocalRandom.current().nextLong(min, upperExclusive));
}
```

This is a complete method snippet placed in a class with proper imports. When `max==Integer.MAX_VALUE`, `upperExclusive==2_147_483_648L` is still representable in `long`. The `nextLong` result always lies in the input `int` domain; `Math.toIntExact` verifies the result upon narrowing.

**Do not blindly apply a similar formula to `long` using `Long.MAX_VALUE+1`.** The full `long` domain can be obtained with `nextLong()`, or when a special closed interval with maximum `long` is needed, redesign without adding past the `long` limit.

### 7.2. Runnable program: inclusive int including Integer.MAX_VALUE

Create `InclusiveIntDemo.java`:

```java
import java.util.concurrent.ThreadLocalRandom;
public class InclusiveIntDemo {
  static int randomInclusive(int min, int max) {
    if (min > max) throw new IllegalArgumentException("min > max");
    long upperExclusive = (long) max + 1L;
    return Math.toIntExact(ThreadLocalRandom.current().nextLong(min, upperExclusive));
  }
  public static void main(String[] args) {
    boolean ordinaryValid = true;
    for (int i = 0; i < 10_000; i++) {
      int v = randomInclusive(-2, 2);
      ordinaryValid &= v >= -2 && v <= 2;
    }
    int top = randomInclusive(Integer.MAX_VALUE, Integer.MAX_VALUE);
    boolean fullDomainValid = true;
    for (int i = 0; i < 100; i++) {
      int value = randomInclusive(Integer.MIN_VALUE, Integer.MAX_VALUE);
      fullDomainValid &= value >= Integer.MIN_VALUE && value <= Integer.MAX_VALUE;
    }
    boolean invertedRejected = false;
    try { randomInclusive(10, 9); } catch (IllegalArgumentException ex) { invertedRejected = true; }
    System.out.println("closed-range-valid=" + ordinaryValid);
    System.out.println("max-int-selected=" + (top == Integer.MAX_VALUE));
    System.out.println("full-domain-valid=" + fullDomainValid);
    System.out.println("inverted-rejected=" + invertedRejected);
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all InclusiveIntDemo.java
java InclusiveIntDemo
```

**Verified stdout:**

```text
closed-range-valid=true
max-int-selected=true
full-domain-valid=true
inverted-rejected=true
```

**Do not misinterpret the full-domain check:** `value >= Integer.MIN_VALUE && value <= Integer.MAX_VALUE` is always `true` for an `int`, so that line verifies the API runs without throwing on extreme bounds, **not** that the distribution is uniform or likely to hit both extremes in 100 draws. Distribution tests require dedicated statistical techniques and should not assert that every rare value appears.

### 7.3. Is there a simpler way if you only want the full domain?

Yes: `ThreadLocalRandom.current().nextInt()`. The inclusive helper is useful when inputs vary and any closed interval must be supported. If the domain is always the entire `int` range, calling the unbounded method is clearer.

## 8. Overflow and why Math.abs cannot fix every value

Three common anti-patterns:

```java
int x = Integer.MAX_VALUE + 1;                       // Overflow.
int y = Math.abs(ThreadLocalRandom.current().nextInt()); // Can be negative.
int z = Math.abs(ThreadLocalRandom.current().nextInt()) % size; // Bias/error when size=0.
```

These snippets illustrate **what not to use** in index/range code. In Java, `int` arithmetic wraps on overflow. `Math.abs(Integer.MIN_VALUE)` still returns a negative number because the magnitude of `MIN` cannot be represented as a positive `int`.

Instead of drawing an arbitrary random number and transforming it, use the **bounded overload** `nextInt(size)` with positive `size`. When applications need overflow protection, use `Math.addExact`, `Math.subtractExact`, cast to a wider type **before the arithmetic**, or use `BigInteger` if the domain exceeds `long`.

### 8.1. Runnable program: seeing overflow without depending on random numbers

Create `OverflowPitfallsDemo.java`:

```java
import java.util.concurrent.ThreadLocalRandom;
public class OverflowPitfallsDemo {
  public static void main(String[] args) {
    int wrapped = Integer.MAX_VALUE + 1;
    long widened = (long) Integer.MAX_VALUE + 1;
    boolean absNegative = Math.abs(Integer.MIN_VALUE) < 0;
    int dice = ThreadLocalRandom.current().nextInt(1, 7);
    System.out.println("int-upper-overflow=" + (wrapped < 0));
    System.out.println("wide-upper-valid=" + (widened == 2_147_483_648L));
    System.out.println("abs-min-negative=" + absNegative);
    System.out.println("dice-valid=" + (dice >= 1 && dice <= 6));
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all OverflowPitfallsDemo.java
java OverflowPitfallsDemo
```

**Verified stdout:**

```text
int-upper-overflow=true
wide-upper-valid=true
abs-min-negative=true
dice-valid=true
```

**Analysis:**

- `Integer.MAX_VALUE+1` evaluated in `int` → wraps to a negative value.
- `(long)Integer.MAX_VALUE+1` evaluated in `long` → produces valid `2147483648L`.
- `Math.abs(Integer.MIN_VALUE)` is negative → wrong if you assume absolute value is always non-negative.
- `nextInt(1,7)` returns `1..6` → no need for modulo, absolute value, or ad-hoc bound additions.

### 8.2. What is modulo bias?

If you draw a pseudorandom number over a domain of `K` possibilities and take `%n` where `n` does not divide `K`, some remainders have more preimages than others. The result can be **biased**. `nextInt(n)` has proper bounded generation logic, eliminating common range-conversion bugs.

Do **not** claim `%n` always produces a wrong distribution for every `n`/source; the issue is that you have no general guarantee if you invent the transformation yourself. Use the bounded API directly when the goal is a random index/bucket.

## 9. Empty lists and index errors

Picking an element from `List<T>` is the most common use case for `nextInt(size)`:

```java
List<String> names = List.of("A", "B", "C");
int index = ThreadLocalRandom.current().nextInt(names.size());
String name = names.get(index);
```

This is a snippet. For a 3-element list, indices `0..2` are valid. However, if the list is empty, `names.size()==0` → `nextInt(0)` throws `IllegalArgumentException`.

**Validate first** instead of catching the RNG error and calling it "list index out of bounds." For `null` input, a different error is `NullPointerException` when reading `items.size()`; service APIs should explicitly define whether `null` is allowed.

### 9.1. Runnable program: picking an element and handling empty/null

Create `ChoiceValidationDemo.java`:

```java
import java.util.*;
import java.util.concurrent.ThreadLocalRandom;
public class ChoiceValidationDemo {
  static <T> T choose(List<T> items) {
    Objects.requireNonNull(items, "items");
    if (items.isEmpty()) throw new IllegalArgumentException("empty collection");
    return items.get(ThreadLocalRandom.current().nextInt(items.size()));
  }
  public static void main(String[] args) {
    List<String> names = List.of("A", "B", "C");
    boolean inList = names.contains(choose(names));
    boolean emptyRejected = false, nullRejected = false;
    try { choose(List.of()); } catch (IllegalArgumentException ex) { emptyRejected = true; }
    try { choose(null); } catch (NullPointerException ex) { nullRejected = true; }
    System.out.println("choice-valid=" + inList);
    System.out.println("empty-rejected=" + emptyRejected);
    System.out.println("null-rejected=" + nullRejected);
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all ChoiceValidationDemo.java
java ChoiceValidationDemo
```

**Verified stdout:**

```text
choice-valid=true
empty-rejected=true
null-rejected=true
```

### 9.2. Should you re-pick if the list is concurrently changing?

If the list is modified by another thread after reading `size` but before `get(index)`, even though the random index was valid for the old snapshot, an unsynchronized `ArrayList` can still change and cause an exception or data race.

**`ThreadLocalRandom` does not make `List` thread-safe.** Solutions include an immutable snapshot like `List.copyOf` when appropriate, holding a lock around the selection step per policy, or using concurrent structures and suitable algorithms. Do not treat an `index<size` check as a safe protocol in a concurrent environment.

### 9.3. Uniform over entries ≠ uniform over business entities

If a `List` contains duplicate records for one customer multiple times, uniform selection by **index** does not mean equal probability per customer. Valid bounds only ensure the index does not exceed the array; they do not enforce business-tier fairness policies.

## 10. Probability: the [0.0, 1.0] contract for input probability

For event-style randomness:

```java
boolean happens = ThreadLocalRandom.current().nextDouble() < p;
```

This is a snippet. `p` is a business probability parameter, usually allowed in **[0.0,1.0]**:

- `p==0.0`: event is **always `false`** because random ≥ 0.
- `p==1.0`: event is **always `true`** because random < 1.
- `0<p<1`: results vary; no guarantee of an exact ratio on a small sample.
- `p<0`, `p>1`, `NaN`, or `Infinity`: **domain-invalid** input. Decide to throw/reject rather than silently clamping if the API does not publish a clamping policy.

**Do not confuse `[0,1]` for input probability with `[0,1)` of `nextDouble()`:** input `p=1.0` is valid for an always-true event even though `nextDouble()` never returns `1.0` itself.

### 10.1. Runnable program: validating finite probabilities

Create `ProbabilityValidationDemo.java`:

```java
import java.util.concurrent.ThreadLocalRandom;
public class ProbabilityValidationDemo {
  static boolean event(double probability) {
    if (!Double.isFinite(probability) || probability < 0.0 || probability > 1.0)
      throw new IllegalArgumentException("probability must be finite in [0, 1]");
    return ThreadLocalRandom.current().nextDouble() < probability;
  }
  public static void main(String[] args) {
    int rejected = 0;
    double[] invalid = {-0.1, 1.1, Double.NaN, Double.POSITIVE_INFINITY, Double.NEGATIVE_INFINITY};
    for (double probability : invalid) {
      try { event(probability); } catch (IllegalArgumentException ex) { rejected++; }
    }
    System.out.println("zero-always-false=" + !event(0.0));
    System.out.println("one-always-true=" + event(1.0));
    System.out.println("invalid-probabilities=" + rejected);
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all ProbabilityValidationDemo.java
java ProbabilityValidationDemo
```

**Verified stdout:**

```text
zero-always-false=true
one-always-true=true
invalid-probabilities=5
```

**Why use `Double.isFinite` before comparing?** `NaN` has special comparison rules that easily cause `p<0||p>1` **not to detect** `NaN`. The test also covers both `Infinity` directions.

### 10.2. Do not write random-ratio tests like "100 trials must give exactly 10"

If `p=0.1`, the count of `true` events in 100 trials is a random variable. There is no guarantee of exactly 10. Statistical tests require proper probability thresholds, sample sizes, and confidence levels; correctness unit tests should focus on **bounds, invalid inputs, and deterministic cases like `p=0`/`p=1`**.

## 11. Test reproducibility: do not hardcode results of current()

`ThreadLocalRandom.current()` **has no valid client seed setter**. `setSeed` on `ThreadLocalRandom` throws `UnsupportedOperationException`; do not try to use it to "lock" the random sequence in tests.

If random number logic is part of a business helper, accept the `java.util.random.RandomGenerator` abstraction (available since Java 17) and pass the implementation in:

```java
static int sample(RandomGenerator generator, int origin, int bound) {
    if (origin >= bound) throw new IllegalArgumentException("empty range");
    return generator.nextInt(origin, bound);
}
```

This is a method snippet requiring `RandomGenerator` imported and an enclosing class. Production can pass `ThreadLocalRandom.current()`, while tests pass `SplittableRandom(seed)`.

### 11.1. Runnable program: seeded tests and rejected setSeed

Create `SeededBoundsTestDemo.java`:

```java
import java.util.*;
import java.util.random.RandomGenerator;
import java.util.concurrent.ThreadLocalRandom;
public class SeededBoundsTestDemo {
  static int sample(RandomGenerator generator, int origin, int bound) {
    if (origin >= bound) throw new IllegalArgumentException("empty range");
    return generator.nextInt(origin, bound);
  }
  public static void main(String[] args) {
    RandomGenerator a = new SplittableRandom(2026L);
    RandomGenerator b = new SplittableRandom(2026L);
    boolean matches = true, valid = true;
    for (int i = 0; i < 1_000; i++) {
      int x = sample(a, -10, 11), y = sample(b, -10, 11);
      matches &= x == y;
      valid &= x >= -10 && x < 11;
    }
    boolean seedRejected = false;
    try { ThreadLocalRandom.current().setSeed(77L); }
    catch (UnsupportedOperationException ex) { seedRejected = true; }
    System.out.println("repeatable=" + matches);
    System.out.println("range-valid=" + valid);
    System.out.println("threadlocal-seed-rejected=" + seedRejected);
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all SeededBoundsTestDemo.java
java SeededBoundsTestDemo
```

**Verified stdout:**

```text
repeatable=true
range-valid=true
threadlocal-seed-rejected=true
```

**Do not interpret `repeatable=true` as proof that `ThreadLocalRandom` is seed-reproducible.** Repeatability here comes from **two independent `SplittableRandom` instances receiving the same seed**, same algorithm, and same call order. `ThreadLocalRandom` is tested separately to confirm `setSeed` is rejected.

### 11.2. What should unit tests check?

- **Positive cases:** samples are always within the desired range.
- **Negative cases:** invalid ranges throw `IllegalArgumentException`, unparseable inputs throw `NumberFormatException`.
- **Boundary cases:** `origin==bound`, reversed bounds, `bound=0`, extreme integers, probabilities `0`/`1`.
- **Deterministic paths:** helpers accept seeded generators to reproduce inputs in a controlled environment.
- **Concurrency:** results remain valid when multiple workers call `current()`, without asserting thread ordering.
- **Performance:** benchmark separately; do not treat unit tests as distribution benchmarks.

### 11.3. Do not use a PRNG as security keys

A seeded generator like `SplittableRandom` helps stabilize tests, yet should **not** be used to generate API tokens, password reset tokens, session secrets, or cryptographic nonces. Nor is `ThreadLocalRandom` suitable for security-sensitive randomness. Section 14 has an example distinguishing them.

## 12. Multiple threads: verify bounds without assuming ordering

A benefit of `ThreadLocalRandom.current()` is that worker threads can generate randomness without updating a shared `Random` object. However:

- `ThreadLocalRandom` does not guarantee each task gets a separate seed per logical task ID.
- Do not claim two tasks' outputs can never collide.
- Do not assert one thread runs before another thread.
- Do not use random results to verify that a shared mutable object is thread-safe.
- If CPU/RAM/time limits are needed, enforce service-level quotas rather than relying on valid bounds.

### 12.1. Runnable program: 4 tasks × 1,000 samples

Create `ConcurrentBoundsDemo.java`:

```java
import java.util.*;
import java.util.concurrent.*;
public class ConcurrentBoundsDemo {
  public static void main(String[] args) throws Exception {
    ExecutorService pool = Executors.newFixedThreadPool(4);
    try {
      List<Callable<Integer>> tasks = new ArrayList<>();
      for (int worker = 0; worker < 4; worker++) {
        tasks.add(() -> {
          int violations = 0;
          ThreadLocalRandom rng = ThreadLocalRandom.current();
          for (int i = 0; i < 1_000; i++) {
            long value = rng.nextLong(-1_000L, 1_000L);
            if (value < -1_000L || value >= 1_000L) violations++;
          }
          return violations;
        });
      }
      List<Future<Integer>> futures = pool.invokeAll(tasks, 5, TimeUnit.SECONDS);
      int violations = 0;
      for (Future<Integer> future : futures) violations += future.get();
      System.out.println("tasks=" + futures.size());
      System.out.println("samples=" + 4 * 1_000);
      System.out.println("violations=" + violations);
    } finally {
      pool.shutdownNow();
      pool.awaitTermination(5, TimeUnit.SECONDS);
    }
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all ConcurrentBoundsDemo.java
java ConcurrentBoundsDemo
```

**Verified stdout:**

```text
tasks=4
samples=4000
violations=0
```

**Explanation:**

1. Each `Callable` obtains `ThreadLocalRandom.current()` **inside the worker executing it**, not in `main`.
2. Each task counts violations locally, with no shared non-atomic counter.
3. `main` uses `ExecutorService.invokeAll` **with a timeout**, then `Future.get()` to retrieve the error count from each task.
4. The test prints neither random values nor thread names, so output stays stable across scheduling variations.
5. If a worker exceeds the timeout or is canceled, `Future.get` can throw; the demo does not silently treat canceled tasks as PASS.

### 12.2. Why not use Math.random() in the example?

`Math.random()` remains valid for very simple code, but it does not expose per-thread generator selection at the callsite. The lesson focuses on `ThreadLocalRandom.current()` so learners understand per-thread generation. That is not a claim that `Math.random()` is deprecated.

## 13. Real-world case: random jitter/backoff and bound-addition overflow

Suppose a service wants to choose a delay from 200 to **under 500 milliseconds**:

```java
long delayMs = ThreadLocalRandom.current().nextLong(200L, 500L);
```

This is a snippet. Results are `200..499` ms, **excluding 500**.

If the bound is computed as `base + window`, there is an overflow risk:

```java
long upper = Math.addExact(base, window); // Throws ArithmeticException on overflow.
long jitter = ThreadLocalRandom.current().nextLong(base, upper);
```

This snippet requires valid `base`, `window`, and policy. `Math.addExact` detects overflow instead of letting `long` wrap and pass a wrong range into `nextLong`.

### 13.1. Runnable program: valid jitter and values near Long.MAX_VALUE

Create `BackoffBoundsDemo.java`:

```java
import java.util.concurrent.ThreadLocalRandom;
public class BackoffBoundsDemo {
  static long jitter(long minInclusive, long maxExclusive) {
    if (minInclusive < 0 || minInclusive >= maxExclusive)
      throw new IllegalArgumentException("invalid delay range");
    return ThreadLocalRandom.current().nextLong(minInclusive, maxExclusive);
  }
  public static void main(String[] args) {
    long delay = jitter(200L, 500L);
    long nearMax = jitter(Long.MAX_VALUE - 3, Long.MAX_VALUE);
    boolean invalid = false, overflowDetected = false;
    try { jitter(500L, 500L); } catch (IllegalArgumentException ex) { invalid = true; }
    try { Math.addExact(Long.MAX_VALUE, 1L); }
    catch (ArithmeticException ex) { overflowDetected = true; }
    System.out.println("normal-valid=" + (delay >= 200L && delay < 500L));
    System.out.println("near-max-valid=" + (nearMax >= Long.MAX_VALUE - 3 && nearMax < Long.MAX_VALUE));
    System.out.println("empty-delay-rejected=" + invalid);
    System.out.println("overflow-detected=" + overflowDetected);
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all BackoffBoundsDemo.java
java BackoffBoundsDemo
```

**Verified stdout:**

```text
normal-valid=true
near-max-valid=true
empty-delay-rejected=true
overflow-detected=true
```

**Do not use `Long.MAX_VALUE` as a production wait time just because the RNG allows it.** This is a numeric boundary check, not a sensible deadline. Systems need a max delay, max retries, an overall request deadline, and a scheduling policy; avoid blocking sleeps on event-loop/critical threads.

### 13.2. Do not use jitter in place of rate limits

Random delays help spread out retry storms, yet carry no guarantee that 100 tasks will spread evenly down to the millisecond. Backpressure/quotas remain necessary when the system has real CPU/network/database limits.

## 14. Valid bounds do not mean randomness safe enough for secrets

`ThreadLocalRandom` is a **non-cryptographic** PRNG. Even if you call `nextLong(Long.MIN_VALUE,Long.MAX_VALUE)` with a huge number of possibilities, that does **not** make the output a secure secret.

**Do not use `ThreadLocalRandom` for:**

- Session tokens, password reset tokens.
- API keys or authorization secrets.
- OTPs/challenges when guess resistance is needed.
- Cryptographic keys, nonces in a cryptographic protocol.
- Tokens that attackers could predict and abuse.

Use `java.security.SecureRandom` and choose entropy/token length based on the threat model. Validating token format/length is **insufficient** to prove secure generation; the randomness source must be right.

### 14.1. Runnable program: distinguishing simulation from secret bytes

Create `SecureVsNonSecureDemo.java`:

```java
import java.security.SecureRandom;
import java.util.concurrent.ThreadLocalRandom;
public class SecureVsNonSecureDemo {
  public static void main(String[] args) {
    int simulation = ThreadLocalRandom.current().nextInt(100);
    byte[] token = new byte[32];
    SecureRandom secure = new SecureRandom();
    secure.nextBytes(token);
    boolean allZero = true;
    for (byte b : token) allZero &= b == 0;
    System.out.println("simulation-valid=" + (simulation >= 0 && simulation < 100));
    System.out.println("secure-byte-count=" + token.length);
    System.out.println("token-created=" + (token.length == 32));
    System.out.println("not-printed=true");
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all SecureVsNonSecureDemo.java
java SecureVsNonSecureDemo
```

**Verified stdout:**

```text
simulation-valid=true
secure-byte-count=32
token-created=true
not-printed=true
```

**Explanation:** the program only prints the byte count and a sample property, without emitting secrets to stdout. `SecureRandom` provides a more appropriate primitive for secret bytes. Generating 32 bytes is illustrative; real applications must define token expiration, access control, encoding, rotation, and token-handling policies.

**Do not test security by asserting a token has at least one non-zero byte.** A valid CSPRNG can still produce an all-zero sample with extremely small probability; "looking random" is not a security test. `allZero` in the example is only computed locally and **not used as a PASS criterion**. Security properties must be evaluated by algorithm/provider and threat model.

## 15. Decision table: is the bug in the API or business logic?

| Situation | Issue type | How to handle |
| --- | --- | --- |
| `nextInt(0)` | Invalid input to API | Validate `size>0`; return empty-domain error |
| `nextInt(-1)` | Negative bound | Reject |
| `nextInt(8,8)` | Equal bounds | Reject or define single-value case as `[8,9)` |
| `nextInt(9,8)` | Reversed bounds | Reject |
| `nextInt(1,6)` used for a 1–6 die | Java accepts it, yet **wrong business logic** | Change to `[1,7)` |
| `nextLong(Long.MIN_VALUE,Long.MAX_VALUE)` | Valid range, huge mathematical width | Call API directly; do not compute signed `long` width manually |
| `nextDouble(0.0)` | Non-positive bound | Reject |
| `probability=NaN` | Invalid domain, unusual comparisons | `Double.isFinite` then check `[0,1]` |
| `probability=+Infinity` | Invalid domain | Reject |
| `maxInclusive=Integer.MAX_VALUE`, calling `max+1` in `int` | Overflow before calling API | Promote to `long` before adding |
| `maxInclusive=Long.MAX_VALUE`, calling `max+1` in `long` | Overflow, exceeds `long` domain | Redesign or use `nextLong()` if full domain |
| `Math.abs(Integer.MIN_VALUE)` | Extreme arithmetic | Use bounded RNG instead of `abs`/modulo |
| Empty list | `nextInt(list.size())` passes bound 0 | Validate empty/null |
| Concurrent list mutated between `size` and `get` | Shared-state race | Snapshot/lock/ownership |
| Requesting 1 billion samples | Bounds may be valid yet resources are abused | CPU/memory quotas, deadline |
| Security token using `ThreadLocalRandom` | Wrong RNG tier | `SecureRandom` |
| Test asserting a specific random number | Flaky test | Assert bounds or inject a seeded generator |

### 15.1. Should you catch IllegalArgumentException from the RNG?

At boundaries where inputs are untrusted, **validate first** to give clear errors to users and avoid using exceptions for normal control flow. At lower layers, the API's `IllegalArgumentException` remains helpful because it blocks invalid states.

Avoid:

```java
try {
    return ThreadLocalRandom.current().nextInt(origin, bound);
} catch (IllegalArgumentException ignored) {
    return 0;
}
```

This snippet is an **anti-pattern**: it hides invalid input behind 0, which may be a valid index yet **does not reflect the user's choice**. If you want a default of 0, define an explicit business rule and check the domain first.

### 15.2. Categorizing errors in a REST API

Suppose an API accepts `min`, `maxExclusive`, `count`:

- Parse errors or invalid ranges: usually a **4xx validation response** (per API contract).
- Exhausted work quota: return a busy/rate-limited status per contract.
- Resource errors or internal failures: classify separately, do not report as a random range error.
- Non-finite probability errors: reject before generating randomness.

This is an API design principle, not a requirement that every system use the exact same HTTP status codes. What matters is **not turning every exception into a vague "random failed."**

## 16. Good testing for random bounds

### 16.1. Test properties instead of specific numbers

Unstable approach:

```java
// Wrong goal for a unit test: the number can differ across runs.
assertEquals(6, ThreadLocalRandom.current().nextInt(1, 7));
```

This snippet illustrates a **flaky** test; `assertEquals` belongs to a test framework rather than the default Java SE API. Better approach:

```java
int sample = ThreadLocalRandom.current().nextInt(1, 7);
assertTrue(sample >= 1 && sample < 7);
```

This is a snippet; `assertTrue` is also a test-framework method. In our runnable examples, we use `System.out.println` to print invariants rather than depending on a test library.

### 16.2. Test invalid inputs by specific exception

In modern unit tests, you can use `assertThrows(IllegalArgumentException.class, () -> rng.nextInt(0))` in JUnit if the project already includes JUnit. Do not assume JUnit is part of Java SE; the standalone examples here use `try/catch` to avoid dependencies.

### 16.3. Boundary tests needed per type

For `int`:

- `bound==0`, `bound==-1`.
- `origin==bound`.
- `origin>bound`.
- Single-value range `[k,k+1)`.
- Ranges with negative numbers, 0, or near extremes.
- Inclusive upper bound equal to `Integer.MAX_VALUE`.
- Empty/null lists and single-element lists.

For `long`:

- `bound==0`/negative.
- Equal bounds and reversed bounds.
- `[Long.MIN_VALUE,Long.MAX_VALUE)` range.
- Ranges near `Long.MAX_VALUE`.
- Full domain using `nextLong()` when appropriate.
- Business width addition that can overflow and needs `Math.addExact`.

For `double`/probability:

- `bound==0.0`/negative.
- Equal bounds.
- `NaN`/`±Infinity` from input; reject per finite policy.
- `p==0.0`, `p==1.0`, `0<p<1`.
- Very close bounds may need rounding/precision tests.
- Do not assert exact frequencies of a small batch.

### 16.4. Metamorphic/property-based checks

Useful properties:

- For valid inputs, **every** output lies in `[origin,bound)`.
- For a single-element `int` range, output always equals that element.
- For invalid `origin>=bound`, the method throws `IllegalArgumentException`.
- For a seeded generator with the same seed and call order, results are reproducible in a controlled environment.
- For a list of size `n>0`, the index always belongs to `[0,n)`.
- For probability `0`/`1`, the event is always `false`/`true`.
- Under concurrency, every worker's sample stays in range; aggregation has no lost updates when state is per-task.

**You cannot prove a uniform distribution solely from 10,000 trials returning values in range.** Range testing verifies **correctness of bounds**, whereas randomness quality is a different kind of check.

## 17. Performance and safety in production

### 17.1. Avoid excessive work from numerically valid inputs

A request can have valid bounds and still trigger massive load:

```text
min=0, maxExclusive=10
count=1000000000
```

The inputs are not wrong for the RNG, yet requesting a billion samples can consume CPU, memory, and network if returning the entire output. You must enforce **`count`**, payload bytes, timeouts, concurrency quotas, and service-level rate limits.

### 17.2. Fast nextInt() will not rescue an O(n²) algorithm

In a hot loop, PRNG cost is rarely the sole bottleneck. Before optimizing:

1. Separate number-generation cost from object-processing and data-writing costs.
2. Measure a JIT-warmed workload with JMH if a microbenchmark is needed.
3. Compare local/shared `Random`, `ThreadLocalRandom`, and `SplittableRandom` under the right concurrency pattern.
4. Do not print each random value in a benchmark.
5. Ensure correctness tests and constraints are not dropped for speed.
6. Do not put crypto APIs in non-secure benchmarks and draw conclusions about security.
7. Do not run unbounded stress tests; set time/memory limits.

### 17.3. If deterministic replay is needed

Use the `RandomGenerator` abstraction provided since Java 17 and `SplittableRandom(seed)` (or another seeded implementation) with per-test/per-task ownership. `ThreadLocalRandom.current()` fits multithreaded workloads that do not require per-task sequence replay.

Do not use a mutable `SplittableRandom` instance **shared across multiple threads** because it is not designed to be thread-safe. Do not assume a thread pool keeps each task on the same worker across runs.

### 17.4. If security is needed

Choose `SecureRandom` and an appropriate threat model. Do not use `nextInt(Integer.MAX_VALUE)` as a "strong OTP code" merely because the range is large. Entropy, secrecy, session lifecycle, and retry/rate limits are distinct parts of secure design.

## 18. Code review checklist for bounds

1. Is `ThreadLocalRandom.current()` called on the thread running the computation needing randomness?
2. Is this **non-security** randomness or used for secrets? If secrets, is `SecureRandom` used?
3. For `nextInt(bound)`/`nextLong(bound)`, is `bound>0` validated?
4. For two bounds, is **`origin<bound`** validated?
5. Does the code honor **origin inclusive, bound exclusive**?
6. Can the range contain negative numbers, and does the code avoid wrongly forcing everything non-negative?
7. If a list is empty or `null`, is there a clear business policy before `nextInt(size)`?
8. Are `Math.abs(Integer.MIN_VALUE)` or manual modulo avoided for index picking?
9. Is `maxInclusive+1` in `int`/`long` avoided where it could overflow?
10. For full-range inclusive `int`, are bounds promoted to `long` before adding 1?
11. For extreme `long` ranges, is manual signed-`long` width computation avoided so it doesn't overflow?
12. When computing interval width, is widening cast applied before subtraction and a separate quota enforced?
13. Are numeric inputs from strings parsed with explicit `NumberFormatException` handling?
14. For `double` bounds, are `NaN`/Infinity rejected per domain policy?
15. Is probability `p` in **[0,1]** and checked with `Double.isFinite`?
16. Is valid `p=1` distinguished from the generator's exclusive `bound=1`?
17. Are property-based assertions used instead of asserting an arbitrary number from `current`?
18. If tests need the same sequence, is a seeded generator injected?
19. Are calls to `ThreadLocalRandom.current().setSeed` avoided?
20. Are invalid ranges not silently converted into default values?
21. Are RNG errors kept separate from application errors like count quotas, parsing, and security?
22. Is concurrency handled separately for lists, arrays, maps, or accumulators?
23. Are `sampleCount`, memory, CPU, and request deadlines bounded?
24. When using jitter, are min/max, overflow checks, max retries, and max total deadline present?
25. Are current Java 17+ APIs confirmed and APIs exclusive to newer JDKs avoided if targeting 17?
26. Have examples been compiled, run, and verified by properties rather than specific random values?

## 19. Exercises and guided answers

**Exercise 1 — Two int bounds.** Run `IntBoundsDemo`; replace `[-11,12)` with `[-2,3)`. List the valid values without including 3.

**Exercise 2 — Zero bound.** Try `nextInt(0)` and `nextLong(0)`. Write an assertion checking specifically for `IllegalArgumentException`.

**Exercise 3 — Equal bounds.** Try `nextInt(7,7)`. Why must it not be interpreted as a range with the single element 7? Fix it to `nextInt(7,8)`.

**Exercise 4 — Empty list.** Run `ChoiceValidationDemo` and change the helper to return `Optional<T>` when the list is empty. Explain the trade-off between returning empty and throwing.

**Exercise 5 — Long extremes.** Run `LongBoundsDemo` with bounds `Long.MIN_VALUE` and `Long.MAX_VALUE`. Why can `bound-origin` overflow even though the API call is valid?

**Exercise 6 — Double range.** Run `DoubleBoundsDemo`; add a check for `nextDouble(-0.25,0.25)`; assert every value lies in the half-open interval.

**Exercise 7 — Invalid doubles.** Write a `sampleFinite` function validating `Double.isFinite` on user input and rejecting `NaN`, Infinity, and reversed bounds.

**Exercise 8 — Domain quota.** Run `BoundsValidationDemo` and change max width from 1000 to 256. Why is `origin<bound` insufficient to enforce the quota?

**Exercise 9 — Inclusive max.** Run `InclusiveIntDemo`; test `[Integer.MAX_VALUE-2,Integer.MAX_VALUE]`. Why is `(long)max+1` safe while `max+1` in `int` is unsafe?

**Exercise 10 — Full int domain.** Compare `nextInt()` with `randomInclusive(Integer.MIN_VALUE,Integer.MAX_VALUE)` for validity; which option is clearest if you always want the full domain?

**Exercise 11 — Math.abs issue.** Run `OverflowPitfallsDemo` and explain the value of `Math.abs(Integer.MIN_VALUE)`. Write the proper way to pick a random index.

**Exercise 12 — Dice.** Roll a `1..6` die in two ways: `nextInt(1,7)` and `nextInt(6)+1`; explain the condition under which the addition approach can be dangerous on larger domains.

**Exercise 13 — Probability.** Run `ProbabilityValidationDemo`. Check `p=0`, `p=1`, and the 5 invalid probabilities. Why not compare exact frequencies over 100 trials?

**Exercise 14 — Reproducible test.** Run `SeededBoundsTestDemo`. Replace seed 2026 with 42 in both generators and confirm the same call order gives the same results.

**Exercise 15 — Multiple workers.** Run `ConcurrentBoundsDemo` with 8 tasks on a 4-thread pool. Do not assert thread execution order and do not share mutable counters.

**Exercise 16 — Thread-local vs task-local.** Run two tasks sequentially on a single-worker thread and analyze why `current()` does not create a seed per logical task ID.

**Exercise 17 — Backoff.** Run `BackoffBoundsDemo`; add max attempts, overall deadline, and `Math.addExact` when computing the upper bound.

**Exercise 18 — API validation.** Design an endpoint accepting `origin, bound, count`, returning distinct errors for parse failure, empty range, too-wide range, and count exceeding quota.

**Exercise 19 — Secure random.** Run `SecureVsNonSecureDemo`. Explain why `ThreadLocalRandom` is not used to generate reset tokens and why secret bytes are not printed.

**Exercise 20 — Test matrix.** Build an `int`/`long`/`double` matrix covering normal, empty, reversed, extreme, non-finite, and boundary conditions; verify on JDK 17 with a deadline, without hanging or generating excessive random counts.

## 20. Summary

- `ThreadLocalRandom.current()` is how you obtain the generator for the current thread, suitable for **nonsecurity randomness** in modern Java.
- Bounded `nextInt`, `nextLong`, and `nextDouble` use **[origin,bound)**: `origin` inclusive, `bound` exclusive.
- `nextInt(bound)`/`nextLong(bound)` require positive `bound`; two-bound overloads require `origin` less than `bound`. Invalid inputs are signaled via `IllegalArgumentException`.
- Do not try to guess random numbers in unit tests; test **ranges, exceptions, and invariants**.
- `Math.abs(Integer.MIN_VALUE)` does not yield a positive number, and `maxInclusive+1` can overflow if computed in the same type; use bounded methods and wider types where appropriate.
- For extreme `long` values, do not manually compute signed `long` width; call `nextLong(origin,bound)` per contract.
- Application data needs additional validation: non-empty lists, finite probabilities in `[0,1]`, max range width, `sampleCount` quotas, and deadlines.
- `ThreadLocalRandom`'s seed cannot be set manually via `setSeed`; when tests need reproducibility, inject a seeded `RandomGenerator`.
- A concurrency-friendly RNG **does not automatically make shared state thread-safe**.
- Do not use `ThreadLocalRandom` for secrets; use `SecureRandom` and an appropriate security policy.
- The APIs and concepts presented **still apply in Java 17+**, without relying on obsolete/legacy techniques.

## Official documentation

- [ThreadLocalRandom — Java SE 17 API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ThreadLocalRandom.html): bound overloads, `current()`, `setSeed`, per-thread pseudorandomness.
- [ThreadLocalRandom — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ThreadLocalRandom.html): confirms the APIs remain supported.
- [RandomGenerator — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/random/RandomGenerator.html): `nextInt`/`nextLong`/`nextDouble` contract, testable abstraction.
- [SplittableRandom — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SplittableRandom.html): seeded generator usable for reproducible tests with clear ownership.
- [Math — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Math.html): `abs`, `addExact`, `toIntExact`, and overflow behavior.
- [Integer — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Integer.html): extreme values and `parseInt`.
- [Double — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Double.html): `isFinite`, `NaN`/Infinity.
- [SecureRandom — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/SecureRandom.html): cryptographic randomness.
- [ExecutorService — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ExecutorService.html): bounded task execution and executor lifecycle.