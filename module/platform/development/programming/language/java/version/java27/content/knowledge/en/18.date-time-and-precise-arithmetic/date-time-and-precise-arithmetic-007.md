# BigInteger, Math, and Choosing Random Number Generators in Java 27

When programming in Java 27, three categories of requirements appear similar on the surface as "working with numbers", yet carry very different technical demands:

1. **Integers exceeding `long` limits**: use `java.math.BigInteger` for arbitrary-precision integer arithmetic within available resource limits.
2. **Arithmetic on primitive types**: use `java.lang.Math` for mathematical functions and overflow detection via the `...Exact` family when needed.
3. **Random number generation**: choose the right algorithm among `java.util.random.RandomGenerator`, `ThreadLocalRandom`, `SplittableRandom`, and `java.security.SecureRandom` according to speed, reproducibility, concurrency, and security requirements.

These are all supported Java SE APIs in **Java 27**. The content uses only official syntax without `--enable-preview` and discourages random-generation patterns unsuitable for security contexts.

## 1. Choosing the Right Numeric Type and Generator Before Writing Code

| Need | Primary choice | Why |
| --- | --- | --- |
| Counters and operations strictly within 32-bit range | `int` and `Math.addExact(...)` when overflow must be caught | Compact, low allocation |
| Integers potentially larger than `int` but fitting `long` | `long` and `Math.multiplyExact(...)` or other exact operations | 64-bit, overflow-checked |
| Integers unbounded by 64 bits | `BigInteger` | Exact integer-value arithmetic |
| Currency, decimal ratios requiring rounding rules | `BigDecimal` and `RoundingMode` | Do not use `BigInteger` to represent fractional decimals directly |
| Trigonometric, logarithmic, square-root functions | `Math` with `double`/`float` | Floating-point approximations per Java rules |
| Test data needing reproducible sequences from a seed | `RandomGeneratorFactory` + fixed algorithm name + seed | Reproduces sequence for the chosen generator |
| General random numbers in straightforward workflows | `RandomGenerator` or `ThreadLocalRandom.current()` | Clean bounded-range APIs |
| Parallel compute tasks needing independent generators | `SplittableRandom` or suitable `SplittableGenerator` | Uses `split()` to separate state instead of sharing one object |
| Recovery codes, tokens, unpredictable values | `SecureRandom` | Cryptographically strong random generator |

**Do not use `double` to store huge integers** merely because `double` has a large magnitude range; `double` keeps only finitely many binary digits accurately and rounds beyond that. Conversely, `BigInteger` does **not** replace all floating-point computations.

## 2. `BigInteger`: Arbitrary-Length Exact Integers

`BigInteger` is an **immutable** class in the `java.math` package. Its integer value can contain far more digits than `long`, subject to memory, runtime, and implementation limits. Every operation such as `add`, `multiply`, or `pow` returns **a new `BigInteger` value** (or may reuse an instance per implementation), never mutating the operands.

### 2.1. Creating `BigInteger` Properly

```java
import java.math.BigInteger;

BigInteger zero = BigInteger.ZERO;
BigInteger one = BigInteger.ONE;
BigInteger ten = BigInteger.TEN;

BigInteger fromLong = BigInteger.valueOf(2_000_000_000L);
BigInteger fromText = new BigInteger("123456789012345678901234567890");
BigInteger binary = new BigInteger("101101", 2); // 45
```

- `BigInteger.valueOf(long)` suits values already in `long`.
- `new BigInteger(String)` suits decimal strings too large for `long`.
- `new BigInteger(String, radix)` suits representations in base 2–36.
- Constants `ZERO`, `ONE`, `TWO`, `TEN` are convenient for common operations.
- Malformed numeric strings throw `NumberFormatException`. Do not accept unboundedly long numeric strings from clients and parse them unchecked, as that can cause heavy CPU/memory load.

**Do not pass an oversized number as a `long` literal before conversion**:

```java
// Wrong: literal already exceeds long range before calling valueOf
// BigInteger bad = BigInteger.valueOf(123456789012345678901234567890L);

// Correct:
BigInteger good = new BigInteger("123456789012345678901234567890");
```

### 2.2. Java Operators Do Not Replace `BigInteger` Methods

For primitives, we write `a + b`, `a * b`, and `a % b`. For `BigInteger`, call methods:

| Operation | BigInteger | Example |
| --- | --- | --- |
| Add | `a.add(b)` | Integer `a + b` |
| Subtract | `a.subtract(b)` | `a - b` |
| Multiply | `a.multiply(b)` | `a × b` |
| Integer divide | `a.divide(b)` | Integer division, truncated toward zero |
| Remainder | `a.remainder(b)` | Remainder takes dividend's sign if non-zero |
| Quotient and remainder | `a.divideAndRemainder(b)` | Two-element array `[quotient, remainder]` |
| Absolute value | `a.abs()` | Non-negative value |
| Exponentiation | `a.pow(nonNegativeInt)` | Exponent is a non-negative `int` |
| Greatest common divisor | `a.gcd(b)` | Non-negative GCD |
| Comparison | `a.compareTo(b)` | Negative / 0 / positive |
| Min / max | `a.min(b)` / `a.max(b)` | Select value |
| Bit length of magnitude | `a.bitLength()` | Useful for bit algorithms |

Complete example:

```java
// File: BigIntegerBasicsDemo.java
import java.math.BigInteger;

public class BigIntegerBasicsDemo {
    public static void main(String[] args) {
        BigInteger a = new BigInteger("98765432109876543210");
        BigInteger b = new BigInteger("12345678901234567890");

        System.out.println(a.add(b));       // 111111111011111111100
        System.out.println(a.subtract(b));  // 86419753208641975320
        System.out.println(a.gcd(b));       // 900000000090
        System.out.println(a.compareTo(b) > 0); // true

        BigInteger power = BigInteger.TEN.pow(30);
        System.out.println(power); // 1 followed by 30 zeros
    }
}
```

Note that `a.add(b);` does **not** increment `a`. To update the variable holding the sum, write `a = a.add(b);`. Immutability lets you share a `BigInteger` value without worrying that an addition on another reference will mutate it.

### 2.3. Compare Contents, Not References

```java
BigInteger left = new BigInteger("1000000000000000000");
BigInteger right = new BigInteger("1000000000000000000");

System.out.println(left.equals(right));       // true
System.out.println(left.compareTo(right) == 0); // true

// Do not use left == right to compare values.
```

Use `equals` for equality and `compareTo` for ordering. Although `BigInteger` is immutable and the JVM may reuse certain instances, the rule remains: `==` compares only object references.

## 3. Division, Remainders, and Negative Numbers

Negative integers easily cause confusion between **integer-division remainder** and **non-negative modulo**.

```java
BigInteger negative = BigInteger.valueOf(-17);
BigInteger modulus = BigInteger.valueOf(5);

System.out.println(negative.divide(modulus));     // -3
System.out.println(negative.remainder(modulus));  // -2
System.out.println(negative.mod(modulus));        // 3

System.out.println(-17 / 5);                // -3
System.out.println(-17 % 5);                // -2
System.out.println(Math.floorDiv(-17, 5));  // -4
System.out.println(Math.floorMod(-17, 5));  // 3
```

Why do they differ?

- `BigInteger.divide` truncates the quotient **toward 0**, matching integer `/`.
- `BigInteger.remainder` returns a remainder following `%`; when the dividend is negative, a non-zero remainder is also negative.
- `BigInteger.mod` returns a **non-negative** remainder in `0 .. m - 1`, requiring `m > 0`.
- `Math.floorDiv` rounds the quotient toward negative infinity. `Math.floorMod` takes the sign of the divisor (or 0); for a positive divisor, the result lies in `[0, m)`.

Comparison table:

| Need | Choose |
| --- | --- |
| Integer division matching `long` | `a.divide(b)` |
| Both quotient and remainder in one step | `a.divideAndRemainder(b)` |
| Remainder matching Java `%` | `a.remainder(b)` |
| Arithmetic modulo with positive modulus | `a.mod(positiveModulus)` |
| Primitive integer division rounded down | `Math.floorDiv(x,y)` |
| Wrapping negative indices into `0..n-1` with `n > 0` | `Math.floorMod(index,n)` |

Division by 0 throws `ArithmeticException`. `BigInteger.mod(m)` and modular operations such as `modPow` and `modInverse` require a positive modulus per API preconditions; validate before calling.

## 4. Exponentiation, Modulo, and Prime Numbers

`BigInteger` provides essential operations for large-integer algorithms:

```java
BigInteger base = BigInteger.valueOf(7);
BigInteger exponent = BigInteger.valueOf(100);
BigInteger modulus = BigInteger.valueOf(13);

BigInteger result = base.modPow(exponent, modulus);
System.out.println(result); // 9: 7^100 mod 13

BigInteger g = BigInteger.valueOf(48).gcd(BigInteger.valueOf(18));
System.out.println(g); // 6

BigInteger inverse = BigInteger.valueOf(3)
        .modInverse(BigInteger.valueOf(11));
System.out.println(inverse); // 4, since 3 * 4 mod 11 = 1
```

`modPow` computes modular exponentiation without materializing the enormous `base.pow(exponent)` integer, making it suitable for modular arithmetic algorithms. `modInverse` exists only when the value and modulus are coprime (and the modulus is positive); otherwise Java throws `ArithmeticException`.

### 4.1. Primality Testing Is Probabilistic

```java
BigInteger candidate = new BigInteger("32416190071");
System.out.println(candidate.isProbablePrime(100)); // true

BigInteger composite = BigInteger.valueOf(91);
System.out.println(composite.isProbablePrime(100)); // false
```

`isProbablePrime(certainty)` checks whether a number is **probably prime**, not a deterministic primality proof in all cases. With an appropriate `certainty`, the false-positive probability is bounded per specification; `false` guarantees composite, while `true` means very likely prime. If an algorithm requires a deterministic prime proof, use specialized primality-proving procedures beyond a single probabilistic check.

`BigInteger.probablePrime(bitLength, random)` generates a probable prime of the given bit length. **Do not cobble together your own cryptosystem** out of `modPow` and self-generated primes; for key generation, signatures, or key exchange, prefer audited cryptographic APIs such as `KeyPairGenerator` and established security libraries. `BigInteger` supplies underlying math, not the full security guarantees of a protocol.

### 4.2. Bits and Primitive Conversions

`BigInteger` also provides `testBit`, `setBit`, `clearBit`, `shiftLeft`, and `shiftRight`. There is no unsigned right shift equivalent to `>>>` because representation width is not fixed.

```java
BigInteger flags = BigInteger.ZERO.setBit(5);
System.out.println(flags);            // 32
System.out.println(flags.testBit(5)); // true
System.out.println(flags.clearBit(5));// 0

BigInteger huge = BigInteger.ONE.shiftLeft(100);
System.out.println(huge.bitLength()); // 101
```

Narrowing conversions such as `intValue()` or `longValue()` **can lose information** if the value exceeds the target range. When correctness must be protected, use `intValueExact()` or `longValueExact()` to throw `ArithmeticException` if the value does not fit.

```java
BigInteger huge = BigInteger.TEN.pow(40);

// long unsafe = huge.longValue();       // May drop high bits
// long safe = huge.longValueExact();     // ArithmeticException
long safe = BigInteger.valueOf(2026).longValueExact();
System.out.println(safe); // 2026
```

## 5. Application Example: Factorials with `BigInteger`

For `n! = 1 × 2 × ... × n`, `long` represents exact values only up to `20!`; starting at `21!`, it exceeds `Long.MAX_VALUE`. Using `BigInteger`:

```java
// File: FactorialDemo.java
import java.math.BigInteger;

public class FactorialDemo {
    static BigInteger factorial(int n) {
        if (n < 0 || n > 5_000) {
            throw new IllegalArgumentException("n must be 0..5000");
        }

        BigInteger result = BigInteger.ONE;
        for (int i = 2; i <= n; i++) {
            result = result.multiply(BigInteger.valueOf(i));
        }
        return result;
    }

    public static void main(String[] args) {
        System.out.println(factorial(5));   // 120
        System.out.println(factorial(21));  // 51090942171709440000
        System.out.println(factorial(0));   // 1
    }
}
```

**The `5_000` limit is merely a resource-protection policy for the example**, not a limit of `BigInteger` itself. In services accepting user input, bound input size, CPU time, memory usage, output string length, and request rate. `BigInteger` does not make computations "infinite" in terms of resources.

## 6. `Math`: Primitive Arithmetic, Overflow, and Floating-Point Operations

The `Math` class holds `static` methods, with no instances to construct. Some methods operate on `int`/`long`, others on `float`/`double`.

### 6.1. Integer Overflow: Silent Wraparound or Explicit Error?

Operators `+`, `-`, `*` on `int`/`long` can **overflow** without throwing an exception:

```java
int wrapped = Integer.MAX_VALUE + 1;
System.out.println(wrapped); // -2147483648
```

If business logic cannot tolerate wraparound, use the exact API family:

```java
int sum = Math.addExact(1_500_000_000, 500_000_000);
long product = Math.multiplyExact(2_000_000_000L, 3L);
int value = Math.toIntExact(2026L);

System.out.println(sum);     // 2000000000
System.out.println(product); // 6000000000
System.out.println(value);   // 2026

// Math.addExact(Integer.MAX_VALUE, 1); // ArithmeticException
// Math.absExact(Integer.MIN_VALUE);     // ArithmeticException
// Math.toIntExact(Long.MAX_VALUE);      // ArithmeticException
```

| Method | Purpose |
| --- | --- |
| `addExact(x,y)` | Addition, throws on overflow |
| `subtractExact(x,y)` | Subtraction, throws on overflow |
| `multiplyExact(x,y)` | Multiplication, throws on overflow |
| `incrementExact(x)`, `decrementExact(x)` | Checked add/subtract 1 |
| `negateExact(x)`, `absExact(x)` | Negation/absolute value checking the minimum-value edge case |
| `toIntExact(longValue)` | Converts `long` to `int` without data loss |
| `divideExact(x,y)` | Integer division checking `MIN_VALUE / -1` and division by zero |
| `floorDiv(x,y)`, `floorMod(x,y)` | Floor-rounded quotient and floor-division modulo |
| `floorDivExact(x,y)` | Combines floor division with overflow checking |
| `powExact(x, exponent)` | Integer exponentiation with overflow checking, per current Java 27 overloads |

**Scope:** `...Exact` methods do not promote results beyond `int`/`long` into `BigInteger`; they **throw an error**. If numbers genuinely exceed fixed-width integers, use `BigInteger` from the start. `Math.abs(Integer.MIN_VALUE)` returns the same minimum negative value because its positive counterpart is not representable; `Math.absExact` catches this situation.

### 6.2. Division with Rounding

```java
System.out.println(-7 / 3);               // -2
System.out.println(Math.floorDiv(-7, 3));  // -3
System.out.println(Math.floorMod(-7, 3));  // 2

System.out.println(Math.ceilDiv(7, 3));    // 3
System.out.println(Math.ceilDiv(-7, 3));   // -2
```

Use `floorDiv`/`floorMod` when logic needs positive-range modulo or cyclic indexing; use `ceilDiv` when computing how many "buckets" are needed for items `(7 items, 3 items per bucket → 3 buckets)`. Avoid mechanically writing `(n + d - 1) / d`, which can overflow and behaves incorrectly for certain negative inputs.

### 6.3. `Math` with `double` Is Not Exact Decimal Arithmetic

```java
System.out.println(0.1 + 0.2 == 0.3); // false
System.out.println(Math.sqrt(81.0));  // 9.0
System.out.println(Math.hypot(3.0, 4.0)); // 5.0
```

`double` uses finite-precision binary representation; many decimal fractions are not represented exactly. `Math.sqrt`, `log`, `sin`, and `pow` are floating-point operations; they do not turn values into exact decimals.

- `Math.pow(double,double)` returns `double`, **unsuitable** for computing large exact integers and casting.
- `Math.hypot(x,y)` computes `sqrt(x² + y²)` in a way that avoids intermediate overflow/underflow better than the naive formula.
- `Math.fma(a,b,c)` computes fused multiply-add with a **single rounding**, improving floating-point accuracy; it does not solve exact decimal currency needs.
- When decimal rounding per financial rules is needed, use `BigDecimal` and `RoundingMode` according to the business contract.

### 6.4. Comparing Mathematical API Families

| API | Numeric domain | Suitable guarantee |
| --- | --- | --- |
| Primitive integer operators | `int`/`long` | Fast, does not automatically signal overflow |
| `Math.*Exact` | `int`/`long` | Signals overflow with `ArithmeticException` |
| `BigInteger` | Arbitrary integers | Exact integer arithmetic, with memory/CPU cost |
| `Math` on `double` | Binary floating-point | Approximate math functions subject to floating-point rules |
| `BigDecimal` | Arbitrary decimals by precision/scale | Controlled decimal arithmetic and rounding |

What **"exact"** means depends on the requirement: to catch overflow use `Math.addExact`; to exceed `long` use `BigInteger`; to compute `12.35 × 7.5` for currency use `BigDecimal`; physical measurements typically use `double` with appropriate tolerances.

## 7. Random Generation: Distinguishing Statistical vs. Security Needs

*Pseudorandom* values are generated from an algorithm's state. The same algorithm and initial state reproduce the same sequence, which is great for simulations and tests. Yet that exact property means **statistical PRNGs must never be used to generate security tokens**.

Java 27 provides `java.util.random.RandomGenerator` as a **common contract** for many generators. `java.util.Random`, `SplittableRandom`, `ThreadLocalRandom`, and `SecureRandom` all implement this interface, yet their **security guarantees are not the same**.

### 7.1. Decision Matrix

| Scenario | Tool | Seed / concurrency | Safe for secrets? |
| --- | --- | --- | --- |
| Computation/simulation without requiring a specific algorithm | `RandomGenerator` via factory | Choose implementation, seed if needed | No |
| Tests requiring repeatable outputs | `RandomGeneratorFactory.of(name).create(seed)` | Fix algorithm name, seed, and call order | No |
| Per-thread general randomness with low contention | `ThreadLocalRandom.current()` | Thread-local state, disallows arbitrary `setSeed` | No |
| Tasks that split into independent subtasks | `SplittableRandom.split()` or `SplittableGenerator` | Separate generator per task | No |
| Access tokens, secret recovery codes, unpredictable IVs/nonces | `SecureRandom` and suitable crypto APIs | Let provider seed entropy, manage lifecycle properly | **Yes** |
| Quick `[0.0,1.0)` float in non-sensitive code | `Math.random()` | Cannot specify seed directly via `Math` | No |

`Math.random()` is a convenient built-in for pseudorandom `double`s, but lacks explicit algorithm/seed control and is unsuitable for security. In new code, `RandomGenerator` expresses design intent more clearly and makes injecting generators into testable components easy.

## 8. `RandomGenerator`: Unified API for General PRNGs

`RandomGenerator` supports `nextInt()`, `nextInt(bound)`, `nextInt(origin,bound)`, `nextLong`, `nextDouble`, `nextBoolean`, streams of random numbers, and more sampling methods.

Example using a named algorithm:

```java
// File: RandomRangesDemo.java
import java.util.random.RandomGenerator;

public class RandomRangesDemo {
    public static void main(String[] args) {
        RandomGenerator rng = RandomGenerator.of("L64X128MixRandom");

        int die = rng.nextInt(1, 7);       // 1..6
        int position = rng.nextInt(10);    // 0..9
        long identifier = rng.nextLong(100L, 200L); // 100..199
        double sample = rng.nextDouble(); // [0.0, 1.0)

        System.out.println("Die = " + die);
        System.out.println("Position = " + position);
        System.out.println("Identifier = " + identifier);
        System.out.println("Sample = " + sample);
    }
}
```

In `nextInt(origin,bound)`, **origin is inclusive**, **bound is exclusive**. If `origin >= bound` or `bound <= 0` in the corresponding overloads, the API throws `IllegalArgumentException`. Do not write `(int)(Math.random() * range)` when `nextInt(range)` exists: bounded methods express bounds explicitly and avoid bias pitfalls from naive modulo reduction.

### 8.1. Fixed Seeds for Reproducible Tests

```java
// File: ReproducibleRandomDemo.java
import java.util.random.RandomGenerator;
import java.util.random.RandomGeneratorFactory;

public class ReproducibleRandomDemo {
    public static void main(String[] args) {
        var factory = RandomGeneratorFactory.of("L64X128MixRandom");

        RandomGenerator first = factory.create(2027L);
        RandomGenerator again = factory.create(2027L);

        boolean same = true;
        for (int i = 0; i < 10; i++) {
            if (first.nextInt(1_000_000) != again.nextInt(1_000_000)) {
                same = false;
            }
        }

        System.out.println("Same sequence = " + same); // true
    }
}
```

To reproduce a run, record the **algorithm, seed, environment version where relevant, call order, and call count**, not just the seed. One extra `nextLong` call on a branch alters the entire subsequent sequence. When parallelizing tasks, sampling timing across threads can vary, so **do not share a mutable generator** across threads and expect identical sequences across runs.

`RandomGeneratorFactory.getDefault()` and `RandomGenerator.getDefault()` are convenient when no specific algorithm is constrained; **do not** rely on the default to keep a sequence identical across JDK upgrades. Specify the algorithm name explicitly in config or tests.

### 8.2. Selecting Generators via Factory

`RandomGeneratorFactory` lets you inspect available implementations and metadata such as algorithm name, group, period, split/jump capability, and deprecation status.

```java
import java.util.Comparator;
import java.util.random.RandomGeneratorFactory;

RandomGeneratorFactory.all()
    .filter(f -> !f.isDeprecated())
    .sorted(Comparator.comparing(RandomGeneratorFactory::name))
    .forEach(f -> System.out.println(f.name()));
```

This is a code snippet intended to be placed inside a method (e.g., `main`). Available algorithm names can vary by JDK/provider. No single algorithm is best for every purpose; never declare one "cryptographically secure" solely from `stateBits()` or a huge period. Those metrics do not confer cryptographic security.

**LXM** generators such as `"L64X128MixRandom"` are strong statistical PRNGs for simulations and tests; they are **not** suitable for secrets. When cross-environment compatibility matters, verify that the algorithm is supported and maintain consistent tests.

## 9. `ThreadLocalRandom` and `SplittableRandom` in Multithreaded Environments

### 9.1. `ThreadLocalRandom`: Never Share a `Random` Object

In concurrent code, `ThreadLocalRandom.current()` supplies a generator bound to the current thread:

```java
import java.util.concurrent.ThreadLocalRandom;

static int chooseWorkerSlot(int count) {
    if (count <= 0) {
        throw new IllegalArgumentException("count must be positive");
    }
    return ThreadLocalRandom.current().nextInt(count);
}
```

Call `ThreadLocalRandom.current()` inside the **executing thread**, never storing the instance to pass to another thread. `ThreadLocalRandom` is designed to reduce contention in multithreaded workloads and does not support caller-supplied `setSeed`.

When tests require reproducing an exact seeded sequence, `ThreadLocalRandom` is inconvenient. Avoid using it for tokens, password resets, or anything requiring unpredictability.

### 9.2. `SplittableRandom`: Splitting Generators Across Tasks

`SplittableRandom` offers `split()` to produce a new generator with independent state for a separate execution branch:

```java
// File: SplitRandomDemo.java
import java.util.SplittableRandom;

public class SplitRandomDemo {
    public static void main(String[] args) {
        SplittableRandom parent = new SplittableRandom(42L);
        SplittableRandom taskA = parent.split();
        SplittableRandom taskB = parent.split();

        int a = taskA.nextInt(100);
        int b = taskB.nextInt(100);

        System.out.println("Task A sample = " + a);
        System.out.println("Task B sample = " + b);
    }
}
```

`SplittableRandom` is **not thread-safe** and is meant to be **split, not shared** across multiple threads. Giving each task its own instance avoids threads mutating shared generator state.

If you prefer coding to an interface rather than a concrete class, `RandomGenerator.SplittableGenerator` represents generators supporting splitting. Reproducibility under parallel execution still depends on **how task trees and `split` calls are structured**. For strict determinism, use an explicit seed/branch allocation scheme rather than relying on thread scheduling order.

### 9.3. Why General Java PRNGs Are Not "Cryptographically Secure"

A pseudorandom algorithm can have an immense period, great statistical distribution, high speed, and reproducibility; none of that **proves unpredictability** to an adversary observing part of the output. `RandomGenerator` is a general interface and does **not** guarantee cryptographic security for every implementation. For secret values, use a cryptographically secure source and proper secret-generation/management workflows.

## 10. `SecureRandom`: Generating Unpredictable Values

`java.security.SecureRandom` provides a cryptographically strong random source backed by platform providers. The example below generates a 32-byte token and encodes it as URL-safe Base64 for API transmission:

```java
// File: SecureTokenDemo.java
import java.security.SecureRandom;
import java.util.Base64;

public class SecureTokenDemo {
    private static final SecureRandom SECURE_RANDOM = new SecureRandom();

    static String newToken() {
        byte[] bytes = new byte[32]; // 256 bits of output data
        SECURE_RANDOM.nextBytes(bytes);

        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(bytes);
    }

    public static void main(String[] args) {
        String token = newToken();
        System.out.println("Generated token length = " + token.length());
        // Never print or log real tokens in production.
    }
}
```

URL-safe Base64 encoding of 32 bytes **without padding** typically produces **43 characters**. The example prints only the length to avoid leaking token contents. In production applications, tokens also need expiration, storage/validation/revocation policies, and protection against leakage in logs or URLs; sufficient randomness alone is **not** a complete authentication system.

Important rules:

- `new SecureRandom()` lets the provider seed from an appropriate entropy source. **Never** use `new SecureRandom(new byte[]{1,2,3})` or a fixed seed for secrets.
- `SecureRandom.getInstanceStrong()` selects an algorithm per security configuration; not every program needs to call it. Some providers/configurations can **block** while gathering entropy.
- Speed, algorithm name, seeding mechanism, and behavior may depend on the provider/OS.
- Do not convert `SecureRandom.nextLong()` into a numeric token and assume it has 256 bits of entropy. Generate enough **bytes** per security policy, or use dedicated cryptographic APIs.
- `SecureRandom` inherits bounded methods from `Random`/`RandomGenerator`, yet you must still design the numeric range, collision probabilities, and token unpredictability properly.

### 10.1. Generating a Uniformly Random `BigInteger` Below a Bound

When you need an integer uniformly distributed in `[0, upperExclusive)` with `upperExclusive > 0`, avoid blindly calling `randomBigInteger.mod(limit)`, which can introduce *modulo bias* when the sample range is not divisible by the bound.

A simple approach uses **rejection sampling**:

```java
import java.math.BigInteger;
import java.security.SecureRandom;

static BigInteger secureBelow(BigInteger upperExclusive, SecureRandom random) {
    if (upperExclusive.signum() <= 0) {
        throw new IllegalArgumentException("upperExclusive must be positive");
    }

    BigInteger candidate;
    do {
        candidate = new BigInteger(upperExclusive.bitLength(), random);
    } while (candidate.compareTo(upperExclusive) >= 0);

    return candidate;
}
```

The `BigInteger(numBits, Random)` constructor generates a non-negative integer using the given `Random` source; `SecureRandom` extends `Random`, so it can be passed here. Each candidate lies in `[0, 2^bits)`; the loop discards candidates outside the bound and returns a **non-negative value strictly below the upper bound**. Provided the bit source is properly random, rejection avoids distribution bias from modulo.

This illustrates **integer sampling**, not a full cryptographic protocol design. For high-assurance security requirements, evaluate timing, entropy policy, domain-specific APIs, and how outputs are used.

### 10.2. Anti-Pattern: `Math.random` for Secrets

```java
// DO NOT USE FOR SECURITY:
// int resetCode = (int) (Math.random() * 1_000_000);
```

Values generated this way come from a small range with limited unpredictability and a PRNG without cryptographic guarantees. Even if replaced with `SecureRandom.nextInt(1_000_000)`, a 6-digit code has only one million possibilities; if used as an OTP, you still need rate limiting, expiration, temporary lockouts, and other application controls. Session tokens require a substantially larger state space.

## 11. Combining `Math` and `BigInteger` with Randomness: Reproducible Simulations

A simulation often needs both exact counting and non-sensitive randomness. **Inject `RandomGenerator` into functions**, letting callers decide the algorithm and seed:

```java
// File: DiceSimulationDemo.java
import java.math.BigInteger;
import java.util.random.RandomGenerator;
import java.util.random.RandomGeneratorFactory;

public class DiceSimulationDemo {
    static BigInteger countSixes(RandomGenerator rng, int trials) {
        if (trials < 0) {
            throw new IllegalArgumentException("trials must be non-negative");
        }

        BigInteger sixes = BigInteger.ZERO;
        for (int i = 0; i < trials; i++) {
            if (rng.nextInt(1, 7) == 6) {
                sixes = sixes.add(BigInteger.ONE);
            }
        }
        return sixes;
    }

    public static void main(String[] args) {
        var factory = RandomGeneratorFactory.of("L64X128MixRandom");

        BigInteger first = countSixes(factory.create(2027L), 100_000);
        BigInteger repeat = countSixes(factory.create(2027L), 100_000);

        System.out.println("Reproduced = " + first.equals(repeat)); // true
        System.out.println("Sixes: " + first);
    }
}
```

`BigInteger` here illustrates an exact, immutable counter, even though `100_000` trials easily fit in an `int`. In real programs, choose `long` or `Math.addExact` when their ranges suffice instead of defaulting to `BigInteger` for every counter.

Injecting the generator into methods lets you:

- Write tests with fixed seeds.
- Swap algorithms without changing simulation logic.
- Avoid mixing statistical PRNGs with `SecureRandom` in secret-generation paths.
- Clarify whether a generator belongs to a task or a thread, reducing risks of improper state sharing.

## 12. Common Pitfalls and Fixes

| Symptom | Cause | Fix |
| --- | --- | --- |
| `long` factorial for large numbers turns negative/wrong | 64-bit integer overflow | Use `BigInteger` or enforce bounds with `Math.*Exact` |
| Creating `BigInteger` from literal `123...L` fails to compile | Literal already exceeds `long` range | Use `new BigInteger("...")` |
| Calling `a.add(b)` leaves `a` unchanged | `BigInteger` is immutable | Assign `a = a.add(b)` or store in a new variable |
| Comparing two `BigInteger`s with `==` returns `false` | `==` compares references | Use `equals` or `compareTo` |
| `remainder` returns negative, unlike expected modulo | Java `%`/`remainder` semantics | Use `mod(m)` with `m > 0` |
| `modInverse` throws `ArithmeticException` | No modular inverse or invalid modulus | Ensure `gcd(a,m) == 1` and `m > 0` |
| Converting `BigInteger` to `long` yields wrong value | `longValue()` can drop bits | Use `longValueExact()` |
| `Math.abs(Integer.MIN_VALUE)` stays negative | Positive counterpart is unrepresentable | Use `Math.absExact` to fail fast or widen type first |
| `Math.pow` cast to `long` gives wrong result | `Math.pow` computes `double`, which rounds | Use `BigInteger.pow` or `Math.powExact` if in range |
| `0.1 + 0.2 != 0.3` | Binary floating-point representation error | Use `BigDecimal` when exact decimal values are required |
| `nextInt(1, 6)` never returns 6 | Bound is **exclusive** | Use `nextInt(1, 7)` |
| Two tests differ despite using the same seed | Different algorithm or different call order | Fix algorithm, seed, and sampling sequence |
| Tests non-reproducible with `ThreadLocalRandom` | No per-caller seed control in normal use | Inject a seeded `RandomGenerator` |
| Random results vary in parallel runs | Sharing mutable state and nondeterministic scheduling | Split/assign separate generators deterministically |
| Tokens generated with `Math.random()` are predictable | PRNG is not a CSPRNG | Use `SecureRandom` with enough bytes |
| Generating `random % bound` is biased | Source range may not divide evenly by `bound` | Use `nextInt(bound)` or rejection sampling |
| Using `BigInteger` on huge inputs overloads machine | Arbitrary-precision math consumes heavy resources | Bound input size, exponent magnitude, and processing cost |

## 13. Java 27 Decision Checklist

1. **Clarify precision requirements:** integers exceeding `long` use `BigInteger`; operations fitting `long` that must not overflow use `Math.*Exact`.
2. **Identify numeric kind:** integers and decimals are separate problems; currency with fractional decimals requires `BigDecimal`.
3. **Avoid overflowed literals:** read huge integers from strings and bound input length.
4. **Know sign rules:** `remainder` differs from `mod`; `/` differs from `floorDiv` for negatives.
5. **Use checked conversions:** `longValueExact`/`intValueExact` when narrowing from `BigInteger` to primitives.
6. **Do not treat `Math` floating-point as exact finance math:** account explicitly for tolerances, bounds, and rounding.
7. **Choose randomness by purpose:** statistical PRNG for simulations; `SecureRandom` for secrets.
8. **If reproducibility is needed, fix algorithm and seed:** also record call order and experiment parameters.
9. **When multithreaded, manage generator ownership:** `ThreadLocalRandom` per thread; `SplittableRandom` split per task; never share mutable generators not built for concurrency.
10. **Use bounded methods:** `nextInt(origin,bound)` makes bounds clear and avoids flawed modulo handling.
11. **Protect secrets:** never pass fixed seeds to `SecureRandom`, never log tokens, add expiration and brute-force protections.
12. **Bound complexity:** `BigInteger` exponentiation/factorials, prime generation, and long random byte generation still need CPU, memory, and time limits.
13. **Read the Javadoc contract:** factory algorithms, deprecation, period, split capability, and providers affect design; never guess from class names.

## Official References (Java SE 27)

- [`BigInteger` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/math/BigInteger.html) — arbitrary integers, division/remainder, modulo, primality testing, exact conversions, bit operations.
- [`Math` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Math.html) — mathematical functions, overflow checking, floor/ceil division, floating-point operations.
- [`BigDecimal` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/math/BigDecimal.html) — exact decimal arithmetic with scale/rounding, contrasted with `BigInteger`.
- [`RandomGenerator` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/random/RandomGenerator.html) — generator interface and `nextInt`, `nextLong`, `nextDouble` methods.
- [`RandomGeneratorFactory` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/random/RandomGeneratorFactory.html) — algorithm selection, seeded generator creation, and metadata.
- [`java.util.random` — Java SE 27 package](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/random/package-summary.html) — guidance on choosing PRNGs for various workloads.
- [`SplittableRandom` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/SplittableRandom.html) — `split()` and avoiding shared mutable state.
- [`ThreadLocalRandom` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ThreadLocalRandom.html) — generator bound to the current thread.
- [`SecureRandom` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/SecureRandom.html) — CSPRNG source, providers/entropy, and potential blocking.
