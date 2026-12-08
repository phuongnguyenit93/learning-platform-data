# Extended Euclid and Bézout Solutions

> **Topic:** Computer Science Algorithms → **Number-Theoretic Algorithms**.  
> **Key takeaways:** Given two integers `a, b`, find the **nonnegative** `g = gcd(a,b)` and two integer coefficients `x, y` satisfying **Bézout's identity** `a·x + b·y = g`. Understand why the extended Euclidean algorithm produces `x,y`; handle negative `a/b`, zero, and overflow; apply it to linear Diophantine equations, modular inverses, linear congruences, and CRT when moduli are not coprime. Includes complete Java 17 programs and independent verification suites.

## 1. Standard Euclid, Extended Euclid, and Bézout's Identity

The **standard Euclidean algorithm** only finds the **greatest common divisor**:

`gcd(a,b)`.

The **extended Euclidean algorithm** also finds **two integers** `x,y` such that:

`a·x + b·y = gcd(a,b)`.

The equation above is called **Bézout's identity**, and `(x,y)` is **a pair of Bézout coefficients**.

Example:

`240·(-9) + 46·47 = -2160 + 2162 = 2`.

Since `gcd(240,46)=2`, `x=-9`, `y=47` is a pair of Bézout coefficients.

**Important:** `x,y` are **not necessarily positive**, and are **not unique**. The algorithm returns **one solution pair** corresponding to the chosen Euclidean division sequence.

### 1.1. Convention for `gcd`

In this lesson, `gcd(a,b)` is always **nonnegative**.

- If at least one of `a,b` is nonzero, then `gcd(a,b)>0`.
- `gcd(a,0)=|a|`.
- `gcd(0,b)=|b|`.
- By convention, `gcd(0,0)=0`.

When `(a,b)=(0,0)`, Bézout's equation becomes `0·x+0·y=0` and **every pair** `(x,y)` satisfies it; the program chooses **(0,0)** as the canonical result for this case.

When `a` or `b` is negative, never return a negative `gcd` simply because a programming language's division operator operates on negative numbers.

### 1.2. "Extended" Does Not Mean Finding All `x,y`

Extended Euclid computes a single triple:

`(g,x,y)`.

From one pair `(x0,y0)` you can then derive **all pairs of Bézout coefficients**, provided `a,b` are not both zero:

`x = x0 + (b/g)·t`

`y = y0 − (a/g)·t`,

for all `t∈ℤ`. This general formula will be proved later.

## 2. Why Does Euclidean Division Preserve `gcd`?

For **nonnegative** `a,b` with `b>0`, there exist a unique quotient `q` and remainder `r` such that:

`a = q·b + r`, with `0 ≤ r < b`.

Equivalently:

`r = a − q·b`.

An integer `d` divides both `a` and `b` if and only if `d` divides both `b` and `r`:

- If `d|a` and `d|b`, then `d|(a−q·b)=r`.
- If `d|b` and `d|r`, then `d|(q·b+r)=a`.

Because the two pairs share the same set of common divisors:

`gcd(a,b) = gcd(b,r)`.

Repeating division, the nonnegative remainder **strictly decreases** whenever nonzero, so it eventually reaches `0`. **The last nonzero remainder is the gcd**.

### 2.1. Division Chain Example for 240 and 46

```text
240 = 5 × 46 + 10
 46 = 4 × 10 +  6
 10 = 1 ×  6 +  4
  6 = 1 ×  4 +  2
  4 = 2 ×  2 +  0
```

The last nonzero remainder is `2`:

`gcd(240,46)=2`.

| Step | a | b | q = a div b | r = a mod b |
|---:|---:|---:|---:|---:|
| 1 | 240 | 46 | 5 | 10 |
| 2 | 46 | 10 | 4 | 6 |
| 3 | 10 | 6 | 1 | 4 |
| 4 | 6 | 4 | 1 | 2 |
| 5 | 4 | 2 | 2 | 0 |

Standard Euclid can stop at `gcd=2`. But if we need modular inverses or integer equation solutions, we also need **x and y**.

## 3. Back-Substitution to Find Bézout Coefficients

We will express `2` as a linear combination of the **two original numbers** `240` and `46`.

From the division chain:

`2 = 6 − 1·4`.

Substitute `4 = 10 − 1·6`:

`2 = 6 − (10−6) = 2·6 − 10`.

Substitute `6 = 46 − 4·10`:

`2 = 2·(46−4·10) − 10 = 2·46 − 9·10`.

Substitute `10 = 240 − 5·46`:

`2 = 2·46 − 9·(240−5·46)`.

Simplify:

`2 = (-9)·240 + 47·46`.

Thus:

`g = 2`, `x = -9`, `y = 47`.

### 3.1. Algorithmic Idea

In each Euclidean division step, if we already know how to write the **next remainder** in terms of the two original numbers, we can back-compute the coefficients.

Extended Euclid automates that back-substitution via a **coefficient recurrence**, without needing to store and algebraically manipulate the entire chain of division equations.

### 3.2. Linear Combination Invariant

If at some step:

`a_current = s_a·A + t_a·B`

`b_current = s_b·A + t_b·B`,

where `A,B` are the two original numbers, then `r = a_current − q·b_current` is also a combination of `A,B`:

`r = (s_a − q·s_b)·A + (t_a − q·t_b)·B`.

Hence every remainder remains expressible as an **integer** linear combination of `A` and `B`. When a remainder equals the `gcd`, its corresponding coefficients are the Bézout solution.

## 4. Recursive Extended Euclid

Assume `a,b` are **nonnegative**. If `b=0`, we have:

`gcd(a,0)=a` and `a·1 + 0·0 = a`.

Base case:

`extended(a,0) = (a,1,0)`.

If `b>0`, set:

`q = a div b`, `r = a mod b`.

Recurse:

`extended(b,r) = (g,x1,y1)`.

By definition:

`b·x1 + r·y1 = g`.

Since `r=a−q·b`:

`b·x1 + (a−q·b)·y1 = g`.

Rearranging:

`a·y1 + b·(x1−q·y1) = g`.

Thus the result for `(a,b)` is:

`g = g`

`x = y1`

`y = x1 − q·y1`.

This is the **core coefficient transition formula** of Extended Euclid.

### 4.1. Pseudocode

```text
extendedNonnegative(a, b):      // a >= 0, b >= 0
    if b == 0:
        return (g=a, x=1, y=0)

    q = a div b
    r = a mod b
    (g, x1, y1) = extendedNonnegative(b, r)

    return (g, x=y1, y=x1−q*y1)
```

**Do not confuse** `x=x1` and `y=y1`: as recursion unwinds, the coefficients swap roles and `y` additionally subtracts `q*y1`.

### 4.2. Recursive Output Depends on Argument Order

For `(240,46)`, one result is `(-9,47)`. Swapping `a,b` to `(46,240)` yields `(47,-9)`.

Do not compare `x,y` against a single "canonical answer" if an algorithm uses a different division order or normalization scheme. What is mandatory is:

`a*x+b*y = gcd(a,b)`

and that `gcd` is correct and nonnegative.

## 5. Iterative Extended Euclid and Two Coefficient Pairs

The iterative form is often preferable when avoiding recursion and makes invariant checking straightforward.

Initialize with nonnegative `A,B`:

```text
oldR = A       r = B
oldS = 1       s = 0
oldT = 0       t = 1
```

Maintain:

`oldR = oldS·A + oldT·B`

`r    = s·A + t·B`.

At each iteration:

```text
q = oldR div r

(oldR, r) = (r, oldR−q*r)
(oldS, s) = (s, oldS−q*s)
(oldT, t) = (t, oldT−q*t)
```

When `r=0`:

`g = oldR`, `x = oldS`, `y = oldT`.

### 5.1. Why Does the Invariant Hold?

Initially:

`oldR = A = 1·A+0·B`.

`r = B = 0·A+1·B`.

After one step:

`newR = oldR−q*r`
`= (oldS−q*s)·A + (oldT−q*t)·B`.

By updating **both coefficient pairs** with the exact same formula, the invariant is preserved. When `r` reaches `0`, `oldR` is the `gcd` by Euclid's algorithm and also carries its Bézout representation.

### 5.2. Coefficient Trace Table for the Example

For `A=240, B=46`:

| After step | oldR | r | oldS | oldT | s | t |
|---:|---:|---:|---:|---:|---:|---:|
| Initial | 240 | 46 | 1 | 0 | 0 | 1 |
| q=5 | 46 | 10 | 0 | 1 | 1 | -5 |
| q=4 | 10 | 6 | 1 | -5 | -4 | 21 |
| q=1 | 6 | 4 | -4 | 21 | 5 | -26 |
| q=1 | 4 | 2 | 5 | -26 | -9 | 47 |
| q=2 | 2 | 0 | -9 | 47 | 23 | -120 |

Finally, `oldR=2`, `oldS=-9`, `oldT=47`.

Verify each row against the invariant, e.g., the row where `oldR=6`: `(-4)·240 + 21·46 = -960+966 = 6`.

### 5.3. Negative Numbers: Why Normalize First?

Division with remainder on negative numbers differs across languages. In Java, `long` division `/` and remainder `%` with negative operands do not follow the **nonnegative** remainder convention of mathematical Euclidean division.

The safe approach:

1. Run Extended Euclid on `A=|a|`, `B=|b|`.
2. Obtain `(g,xAbs,yAbs)` such that `|a|·xAbs+|b|·yAbs=g`.
3. Restore the signs of the coefficients:

   `x = sign(a)·xAbs`

   `y = sign(b)·yAbs`.

With `sign(0)=0`, this remains valid when one operand is `0`. The case where both are `0` is handled separately.

Example:

`(-240)·9 + 46·47 = -2160+2162=2`.

Therefore, for `a=-240, b=46`, one solution is `(g=2, x=9, y=47)`.

**Note:** `Math.abs(Long.MIN_VALUE)` overflows because `|−2^63|=2^63` cannot be represented in a signed `long`. Using `BigInteger` avoids this bug.

## 6. Java 17 — Two Verified Extended Euclid Implementations

This program implements both **recursive** and **iterative** forms on `BigInteger`, standardizes `(0,0)→(g=0,x=0,y=0)`, and verifies that both methods return the exact same result under the same division rule.

Save as **ExtendedEuclidBezoutDemo.java**:

```java
import java.math.BigInteger;

public class ExtendedEuclidBezoutDemo {
    static final BigInteger ZERO = BigInteger.ZERO;
    static final BigInteger ONE = BigInteger.ONE;

    record Answer(BigInteger gcd, BigInteger x, BigInteger y) {
        boolean valid(BigInteger a, BigInteger b) {
            return a.multiply(x).add(b.multiply(y)).equals(gcd);
        }
    }

    static Answer recursiveNonnegative(BigInteger a, BigInteger b) {
        if (b.signum() == 0) {
            return new Answer(a, ONE, ZERO);
        }

        BigInteger[] qr = a.divideAndRemainder(b);
        BigInteger q = qr[0];
        BigInteger r = qr[1];
        Answer child = recursiveNonnegative(b, r);

        return new Answer(
                child.gcd(),
                child.y(),
                child.x().subtract(q.multiply(child.y())));
    }

    static Answer iterativeNonnegative(BigInteger a, BigInteger b) {
        BigInteger oldR = a, r = b;
        BigInteger oldS = ONE, s = ZERO;
        BigInteger oldT = ZERO, t = ONE;

        while (r.signum() != 0) {
            BigInteger q = oldR.divide(r);

            BigInteger nextR = oldR.subtract(q.multiply(r));
            BigInteger nextS = oldS.subtract(q.multiply(s));
            BigInteger nextT = oldT.subtract(q.multiply(t));

            oldR = r;
            r = nextR;
            oldS = s;
            s = nextS;
            oldT = t;
            t = nextT;
        }
        return new Answer(oldR, oldS, oldT);
    }

    static Answer extended(BigInteger a, BigInteger b,
                           boolean recursive) {
        if (a.signum() == 0 && b.signum() == 0) {
            return new Answer(ZERO, ZERO, ZERO);
        }

        BigInteger positiveA = a.abs();
        BigInteger positiveB = b.abs();
        Answer positive = recursive
                ? recursiveNonnegative(positiveA, positiveB)
                : iterativeNonnegative(positiveA, positiveB);

        BigInteger x = positive.x().multiply(
                BigInteger.valueOf(a.signum()));
        BigInteger y = positive.y().multiply(
                BigInteger.valueOf(b.signum()));
        return new Answer(positive.gcd(), x, y);
    }

    static void show(String as, String bs) {
        BigInteger a = new BigInteger(as);
        BigInteger b = new BigInteger(bs);

        Answer rec = extended(a, b, true);
        Answer iter = extended(a, b, false);
        if (!rec.equals(iter) || !rec.valid(a, b)
                || rec.gcd().signum() < 0
                || !rec.gcd().equals(a.gcd(b))) {
            throw new IllegalStateException(
                    "Mismatch between recursive and iterative EGCD");
        }

        System.out.println("(" + a + ", " + b + ") => gcd="
                + rec.gcd() + ", x=" + rec.x() + ", y=" + rec.y()
                + ", verified=" + rec.valid(a, b));
    }

    public static void main(String[] args) {
        show("240", "46");
        show("30", "18");
        show("99", "78");
        show("-240", "46");
        show("0", "-7");
        show("0", "0");

        // |Long.MIN_VALUE| exceeds long range, but BigInteger handles it.
        show("-9223372036854775808", "0");
    }
}
```

Run:

```bash
javac -encoding UTF-8 ExtendedEuclidBezoutDemo.java
java ExtendedEuclidBezoutDemo
```

Stdout:

```text
(240, 46) => gcd=2, x=-9, y=47, verified=true
(30, 18) => gcd=6, x=-1, y=2, verified=true
(99, 78) => gcd=3, x=-11, y=14, verified=true
(-240, 46) => gcd=2, x=9, y=47, verified=true
(0, -7) => gcd=7, x=0, y=-1, verified=true
(0, 0) => gcd=0, x=0, y=0, verified=true
(-9223372036854775808, 0) => gcd=9223372036854775808, x=-1, y=0, verified=true
```

### 6.1. Why Do Recursive and Iterative Versions Match in the Program?

Both use **the exact same Euclidean division on nonnegative integers** and the same base case `(a,0)→(a,1,0)`. One computes coefficients bottom-up as recursion returns; the other transforms coefficients at each loop iteration. Because they follow the same rules, on test inputs they produce **the exact same triple**, not merely the same `gcd`.

Do not infer that every EGCD implementation must return the same `x,y`: changing initialization/normalization or shifting the solution by parameter `t` can produce a different, equally valid pair.

### 6.2. Why Is `BigInteger` Important?

The coefficient formula involves multiplications `q·y1` or `q·s`. With `int` or `long`, intermediate operations can overflow; even taking the absolute value of `Long.MIN_VALUE` overflows with `Math.abs(long)`.

`BigInteger` provides:

- `abs()`, `signum()`.
- `divideAndRemainder()`.
- `multiply()`, `subtract()`, `add()`.
- `gcd()` to serve as a **verification oracle** (not a substitute for explaining the algorithm).

The `BigInteger` version does not overflow a fixed integer width, though it still requires sufficient memory and time for very large integers.

### 6.3. Never Copy `long` to `BigInteger` and Cast Back Carelessly

For `a=Long.MIN_VALUE, b=0`, `gcd` equals **9223372036854775808**, exceeding `Long.MAX_VALUE`. Casting back to `long` loses the true value. Only convert back to `long` via `longValueExact()` once you have proved the value fits within range.

### 6.4. The `%` Rule with Negative Numbers

In this implementation, the recursive core only receives nonnegative `a.abs(), b.abs()`, so `divideAndRemainder` produces nonnegative remainders. When you need a modulo residue of a negative number in applications, use `BigInteger.mod(m)` with `m>0` to normalize the remainder into `[0,m)`.

## 7. Proof That Bézout's Identity Exists

Bézout's theorem states that for any two integers `a,b` not both zero, there exist `x,y∈ℤ` such that:

`a·x+b·y=gcd(a,b)`.

### 7.1. Proof via Extended Euclid

Work first with `A=|a|`, `B=|b|`.

- At the base case `b=0`, `(g,x,y)=(a,1,0)` holds.
- Assume the recursive call on `(b,r)` satisfies `b·x1+r·y1=g`.
- Substituting `r=a−q·b` and choosing `x=y1`, `y=x1−q·y1` gives `a·x+b·y=g`.

Backward induction on the number of Euclidean steps produces integer coefficients for the initial pair. Adjusting coefficient signs according to the signs of `a,b` preserves the equality.

At the same time, Euclid's algorithm preserves `gcd`, so `g` is indeed the `gcd` of the initial pair.

### 7.2. `gcd` Is the Smallest Positive Linear Combination

For `a,b` not both zero, consider the set:

`S = {a·x+b·y > 0 : x,y∈ℤ}`.

Bézout's identity shows that `g=gcd(a,b)` belongs to `S`. Every linear combination `a·x+b·y` is divisible by `g` since `g` divides both `a` and `b`. Therefore, every positive element of `S` is at least `g`.

Hence **`g` is the smallest positive integer expressible as a linear combination of `a,b`**.

An important corollary: the equation `a·x+b·y=c` has integer solutions **if and only if** `g|c` (when `a,b` are not both `0`).

### 7.3. Existence Does Not Imply a Unique Coefficient Pair

If `(x0,y0)` satisfies Bézout's identity and `g>0`, every pair:

`x=x0+(b/g)·t`,
`y=y0−(a/g)·t`

also satisfies it:

`a·x+b·y = a·x0+b·y0 + t·(a·b/g−b·a/g) = g`.

For example, with `a=240, b=46`:

`x=-9+23t`, `y=47−120t`.

- `t=0`: `(-9,47)`.
- `t=1`: `(14,-73)`.

Check: `240·14+46·(-73)=3360−3358=2`.

### 7.4. Why Are These All the Solutions?

Suppose another pair `(x,y)` also yields `g`. Subtract the base pair:

`a·(x−x0)+b·(y−y0)=0`.

Divide by `g`:

`(a/g)·Δx = −(b/g)·Δy`.

Since `gcd(a/g,b/g)=1`, coprimality implies `b/g` divides `Δx` and `a/g` divides `Δy` with a matching parameter `t`. This gives precisely:

`Δx=(b/g)t`, `Δy=−(a/g)t`.

This argument also holds when exactly one of `a,b` is `0` (dividing by `g>0`); if both are `0`, the solutions must be handled separately.

## 8. Linear Diophantine Equations

**Two-variable linear Diophantine equation**:

`a·x+b·y=c`, with integer `a,b,c` and **integer** `x,y` required.

If `(a,b)≠(0,0)`, let `g=gcd(a,b)>0`.

**Solvability condition:** `c` is divisible by `g`.

### 8.1. Proof of Necessity

If `a·x+b·y=c`, since `g` divides both `a` and `b`, `g` divides the left-hand sum. Thus `g|c`.

### 8.2. Proof of Sufficiency

If `c=g·k`, Bézout gives `a·u+b·v=g`. Multiply by `k`:

`a·(u·k)+b·(v·k)=c`.

Thus one particular solution is:

`x0=u·(c/g)`, `y0=v·(c/g)`.

### 8.3. All Solutions

When `g|c`:

`x = x0 + (b/g)·t`

`y = y0 − (a/g)·t`

for **all `t∈ℤ`**.

Every solution has this form by the difference-of-two-solutions argument.

### 8.4. Example `30x+18y=6`

We have:

`gcd(30,18)=6`, Bézout: `30·(-1)+18·2=6`.

Particular solution:

`(x0,y0)=(-1,2)`.

All solutions:

`x=-1+3t`, `y=2−5t`.

For `t=1`, we get `(x,y)=(2,-3)`:

`30·2+18·(-3)=60−54=6`.

For `t=0`, the pair `(-1,2)` also satisfies the equation.

### 8.5. No-Solution Example

`30x+18y=5`.

Because `gcd=6` **does not divide `5`**, there is no integer solution, even though infinitely many real solutions exist.

**Do not confuse:** a two-variable linear equation over the reals can have solutions even when the integer Diophantine equation has none.

### 8.6. Case Where Both `a` and `b` Are `0`

`0·x+0·y=c`.

- If `c=0`: **every integer pair `(x,y)`** is a solution.
- If `c≠0`: **no solution**.

Never apply the formula `c/g` when `g=0`; that would divide by zero.

### 8.7. Adding the Constraint `x,y≥0`

An integer Diophantine solution does not automatically guarantee a **nonnegative** solution.

In the example `30x+18y=6`, substituting `x=-1+3t`, `y=2−5t`:

- `x≥0 ⇒ t≥1`.
- `y≥0 ⇒ t≤0`.

These two conditions contradict each other, so there is **no nonnegative solution**, even though infinitely many integer solutions exist.

For `30x+18y=60`:

- Particular solution from Bézout multiplied by `10`: `(-10,20)`.
- `x=-10+3t`, `y=20−5t`.
- `x≥0 ⇒ t≥4`; `y≥0 ⇒ t≤4`.

Only `t=4` remains, giving `(x,y)=(2,0)`.

When given bounds like `0≤x≤X`, `0≤y≤Y`, convert each inequality into an interval for `t`, watch out for **reversing inequality signs when dividing by a negative number**, and use `floorDiv/ceilDiv` correctly with negative numbers. Never pick an arbitrary solution and assume it satisfies the bounds.

## 9. Java 17 — Solving and Parameterizing Diophantine Equations

This standalone program uses `BigInteger` Extended Euclid and distinguishes three states: **no solution**, **all pairs are solutions**, and **a one-parameter solution family**.

Save as **BezoutDiophantineDemo.java**:

```java
import java.math.BigInteger;

public class BezoutDiophantineDemo {
    static final BigInteger ZERO = BigInteger.ZERO;
    static final BigInteger ONE = BigInteger.ONE;

    record Egcd(BigInteger g, BigInteger x, BigInteger y) {}

    static Egcd nonnegative(BigInteger a, BigInteger b) {
        if (b.signum() == 0) return new Egcd(a, ONE, ZERO);
        BigInteger[] qr = a.divideAndRemainder(b);
        Egcd sub = nonnegative(b, qr[1]);
        return new Egcd(
                sub.g(), sub.y(),
                sub.x().subtract(qr[0].multiply(sub.y())));
    }

    static Egcd extended(BigInteger a, BigInteger b) {
        if (a.signum() == 0 && b.signum() == 0) {
            return new Egcd(ZERO, ZERO, ZERO);
        }
        Egcd r = nonnegative(a.abs(), b.abs());
        return new Egcd(
                r.g(),
                r.x().multiply(BigInteger.valueOf(a.signum())),
                r.y().multiply(BigInteger.valueOf(b.signum())));
    }

    record Solution(String type, BigInteger g,
                    BigInteger x0, BigInteger y0,
                    BigInteger dx, BigInteger dy) {
        BigInteger x(BigInteger t) {
            return x0.add(dx.multiply(t));
        }

        BigInteger y(BigInteger t) {
            return y0.add(dy.multiply(t));
        }
    }

    static Solution solve(BigInteger a, BigInteger b, BigInteger c) {
        Egcd r = extended(a, b);
        if (r.g().signum() == 0) {
            return new Solution(c.signum() == 0 ? "ALL" : "NONE",
                    ZERO, ZERO, ZERO, ZERO, ZERO);
        }
        if (!c.remainder(r.g()).equals(ZERO)) {
            return new Solution("NONE", r.g(),
                    ZERO, ZERO, ZERO, ZERO);
        }

        BigInteger factor = c.divide(r.g());
        return new Solution(
                "PARAMETRIC", r.g(),
                r.x().multiply(factor),
                r.y().multiply(factor),
                b.divide(r.g()),
                a.divide(r.g()).negate());
    }

    static void print(String as, String bs, String cs) {
        BigInteger a = new BigInteger(as);
        BigInteger b = new BigInteger(bs);
        BigInteger c = new BigInteger(cs);
        Solution sol = solve(a, b, c);

        String prefix = a + "x + " + b + "y = " + c + ": ";
        if (sol.type().equals("NONE")) {
            System.out.println(prefix + "no integer solution");
            return;
        }
        if (sol.type().equals("ALL")) {
            System.out.println(prefix + "all integer pairs");
            return;
        }

        System.out.println(prefix + "gcd=" + sol.g()
                + ", base=(" + sol.x0() + "," + sol.y0() + ")"
                + ", step=(" + sol.dx() + "," + sol.dy() + ")");

        if (!a.multiply(sol.x0()).add(
                b.multiply(sol.y0())).equals(c)) {
            throw new IllegalStateException("Bad base solution");
        }
    }

    public static void main(String[] args) {
        print("30", "18", "6");
        Solution one = solve(
                new BigInteger("30"),
                new BigInteger("18"),
                new BigInteger("6"));
        BigInteger t = ONE;
        BigInteger x = one.x(t), y = one.y(t);
        System.out.println("t=1: (" + x + "," + y
                + "), verified="
                + new BigInteger("30").multiply(x).add(
                        new BigInteger("18").multiply(y))
                        .equals(new BigInteger("6")));

        print("30", "18", "5");
        print("30", "18", "60");

        Solution sixty = solve(
                new BigInteger("30"), new BigInteger("18"),
                new BigInteger("60"));
        BigInteger four = new BigInteger("4");
        System.out.println("c=60, t=4: ("
                + sixty.x(four) + "," + sixty.y(four)
                + "), nonnegative="
                + (sixty.x(four).signum() >= 0
                   && sixty.y(four).signum() >= 0));

        print("0", "0", "0");
        print("0", "0", "7");
        print("0", "-7", "14");
        print("-15", "25", "5");
    }
}
```

Run:

```bash
javac -encoding UTF-8 BezoutDiophantineDemo.java
java BezoutDiophantineDemo
```

Stdout:

```text
30x + 18y = 6: gcd=6, base=(-1,2), step=(3,-5)
t=1: (2,-3), verified=true
30x + 18y = 5: no integer solution
30x + 18y = 60: gcd=6, base=(-10,20), step=(3,-5)
c=60, t=4: (2,0), nonnegative=true
0x + 0y = 0: all integer pairs
0x + 0y = 7: no integer solution
0x + -7y = 14: gcd=7, base=(0,-2), step=(-1,0)
-15x + 25y = 5: gcd=5, base=(-2,-1), step=(5,3)
```

### 9.1. Why Can Steps `dx,dy` Be Negative or Zero?

By formula:

`dx=b/g`, `dy=−a/g`.

If `b` is negative, `dx` is negative. If `a=0`, `dy=0`: `y` is fixed and `x` varies freely in steps of `±1` when `|b|=g`. For instance, `0x−7y=14` has `y=-2` and `x` arbitrary; the program outputs `x=0−t`, `y=-2`.

### 9.2. A Particular Solution Is Not Necessarily Smallest

The `x0,y0` returned by Euclid can be negative or large in magnitude; it is only one **particular solution**. If you want nonnegative `x,y`, minimal sum, or minimal `|x|`, you must **choose `t`** according to the extra constraints/objective.

### 9.3. Modulo Mistake with Negative `c`

Divisibility `g|c` is checked via `c.remainder(g).equals(ZERO)` with `g>0`; the sign of `c` does not affect divisibility. By contrast, **normalizing a remainder modulo `m`** within a congruence class uses `c.mod(m)` with `m>0`.

## 10. Modular Inverse from Bézout Coefficients

Given an integer `a` and modulus `m≥2`, a **modular multiplicative inverse modulo `m`** of `a` is an integer `r` satisfying:

`a·r ≡ 1 (mod m)`.

An inverse exists **if and only if**:

`gcd(a,m)=1`.

### 10.1. Why Is `gcd=1` Necessary?

If `a·r≡1 mod m`, there exists an integer `q` such that:

`a·r−m·q=1`.

That is, `1` is an integer combination of `a` and `m`. Any common divisor of `a,m` must divide `1`, so `gcd(a,m)=1`.

### 10.2. Why Is `gcd=1` Sufficient?

Extended Euclid gives:

`a·x + m·y = 1`.

Taking modulo `m`:

`a·x ≡ 1 (mod m)`.

Thus `x` is an inverse. We can normalize:

`inverse = x mod m`

to obtain the canonical representative in `[0,m)`.

### 10.3. Example `3` Modulo `11`

Extended Euclid:

`11 = 3·3 + 2`.

`3 = 1·2 + 1`.

Back-substitute:

`1 = 3 − (11−3·3) = 4·3 − 1·11`.

Hence the inverse of `3` modulo `11` is **4**, because:

`3·4 = 12 ≡ 1 (mod 11)`.

### 10.4. Example with Negative `a`

The inverse of `-3 mod 11` is **7**:

`(-3)·7 = -21 ≡ 1 (mod 11)`,

since `-21+22=1`.

In Java, normalizing with `BigInteger.mod(BigInteger.valueOf(11))` keeps the remainder **nonnegative**.

### 10.5. Example with No Inverse

`6` modulo `9` has no inverse because `gcd(6,9)=3>1`. Never compute `6^(m−2)` via Fermat's theorem when `m` is not prime and does not satisfy the required hypotheses.

### 10.6. Modulus `1`

The inverse modulo `1` is not defined under the standard convention for a group of units with `1 != 0`; the `inverseOrNull` method requires **`m≥2`**. Linear congruences modulo `1` have the separate interpretation that every integer is congruent to `0` — handled in the next section.

## 11. Linear Congruence `a·x ≡ b (mod m)`

Given `m>0`, find all integers `x` such that:

`a·x ≡ b (mod m)`.

Equivalently, there exists an integer `y` with:

`a·x − m·y = b`.

Let `g=gcd(a,m)` (always `>0` because `m>0`).

**A solution exists if and only if `g` divides `b`.**

### 11.1. Canceling the Common Factor

If `g|b`, divide `a,b,m` by `g`:

`a' = a/g`, `b'=b/g`, `m'=m/g`.

Then:

`a'·x ≡ b' (mod m')`.

Since `gcd(a',m')=1`, when `m'≥2`, the inverse of `a'` modulo `m'` exists and:

`x0 ≡ b'·(a')^(-1) (mod m')`.

All integer solutions:

`x=x0+m'·t`, with `t∈ℤ`.

### 11.2. Number of Solution Classes Modulo `m`

In the representative range `[0,m)`, if `g|b` there are **exactly `g` solution classes**:

`x0, x0+m', ..., x0+(g−1)m'`.

If `g` does not divide `b`, the number of solutions is `0`.

### 11.3. Example `6x ≡ 9 (mod 15)`

We have `gcd(6,15)=3`, and `3` divides `9`, so solutions exist.

Divide by `3`:

`2x ≡ 3 (mod 5)`.

The inverse of `2` modulo `5` is `3`, so:

`x ≡ 3·3 ≡ 4 (mod 5)`.

The solution classes modulo `15` are:

`x ∈ {4,9,14}`.

Check:

`6·4=24≡9 mod 15`,
`6·9=54≡9 mod 15`,
`6·14=84≡9 mod 15`.

If the equation were `6x≡8 mod 15`, since `3` does not divide `8`, there is **no solution**.

### 11.4. Case `a=0`

`0·x≡b mod m` has solutions if and only if `b≡0 mod m`.

If so, **every integer `x`** is a solution. In that case `g=m`, `m'=1`, represented uniformly as:

`x≡0 (mod 1)`.

Never invoke the modular inverse algorithm modulo `1` here; set `x0=0` directly.

## 12. Java 17 — General Inverse and Congruence Solver

This standalone program uses `BigInteger` to avoid overflow, supports negative `a,b` and positive `m`, and prints the number of solution classes in the original modulus.

Save as **BezoutModularInverseDemo.java**:

```java
import java.math.BigInteger;

public class BezoutModularInverseDemo {
    static final BigInteger ZERO = BigInteger.ZERO;
    static final BigInteger ONE = BigInteger.ONE;

    record Egcd(BigInteger g, BigInteger x, BigInteger y) {}

    static Egcd nonnegative(BigInteger a, BigInteger b) {
        if (b.signum() == 0) return new Egcd(a, ONE, ZERO);
        BigInteger[] qr = a.divideAndRemainder(b);
        Egcd child = nonnegative(b, qr[1]);
        return new Egcd(
                child.g(), child.y(),
                child.x().subtract(qr[0].multiply(child.y())));
    }

    static Egcd extended(BigInteger a, BigInteger b) {
        if (a.signum() == 0 && b.signum() == 0) {
            return new Egcd(ZERO, ZERO, ZERO);
        }
        Egcd r = nonnegative(a.abs(), b.abs());
        return new Egcd(
                r.g(),
                r.x().multiply(BigInteger.valueOf(a.signum())),
                r.y().multiply(BigInteger.valueOf(b.signum())));
    }

    // null if no inverse exists; requires m >= 2.
    static BigInteger inverseOrNull(BigInteger a, BigInteger m) {
        if (m.compareTo(ONE) <= 0) {
            throw new IllegalArgumentException("Modulus must be >= 2");
        }
        Egcd r = extended(a, m);
        return r.g().equals(ONE) ? r.x().mod(m) : null;
    }

    record Congruence(boolean solvable, BigInteger residue,
                      BigInteger period, BigInteger classesModM) {}

    static Congruence solveLinear(
            BigInteger a, BigInteger b, BigInteger m) {
        if (m.signum() <= 0) {
            throw new IllegalArgumentException("Modulus must be positive");
        }
        Egcd r = extended(a, m);
        BigInteger g = r.g();

        if (!b.mod(g).equals(ZERO)) {
            return new Congruence(false, ZERO, ZERO, ZERO);
        }

        BigInteger period = m.divide(g);
        BigInteger residue;
        if (period.equals(ONE)) {
            // Congruence modulo 1: every integer x is valid.
            residue = ZERO;
        } else {
            BigInteger reducedA = a.divide(g);
            BigInteger reducedB = b.divide(g);
            BigInteger inverse = inverseOrNull(reducedA, period);
            if (inverse == null) {
                throw new IllegalStateException(
                        "Reduced a must be invertible");
            }
            residue = inverse.multiply(reducedB).mod(period);
        }
        return new Congruence(true, residue, period, g);
    }

    static void showInverse(String as, String ms) {
        BigInteger a = new BigInteger(as);
        BigInteger m = new BigInteger(ms);
        BigInteger inv = inverseOrNull(a, m);
        System.out.println("inverse(" + a + " mod " + m + ") = "
                + (inv == null ? "none" : inv));
        if (inv != null
                && !a.multiply(inv).mod(m).equals(ONE)) {
            throw new IllegalStateException("Bad inverse");
        }
    }

    static void showCongruence(String as, String bs, String ms) {
        BigInteger a = new BigInteger(as);
        BigInteger b = new BigInteger(bs);
        BigInteger m = new BigInteger(ms);
        Congruence c = solveLinear(a, b, m);

        String head = a + "x ≡ " + b + " (mod " + m + "): ";
        if (!c.solvable()) {
            System.out.println(head + "no solution");
            return;
        }

        if (!a.multiply(c.residue()).subtract(b)
                .mod(m).equals(ZERO)) {
            throw new IllegalStateException("Bad residue");
        }
        System.out.println(head + "x ≡ " + c.residue()
                + " (mod " + c.period() + ")"
                + "; classes modulo " + m + " = "
                + c.classesModM());
    }

    public static void main(String[] args) {
        showInverse("3", "11");
        showInverse("-3", "11");
        showInverse("10", "17");
        showInverse("6", "9");

        showCongruence("6", "9", "15");
        showCongruence("6", "8", "15");
        showCongruence("0", "0", "7");
        showCongruence("0", "3", "7");
        showCongruence("-4", "8", "12");
    }
}
```

Run:

```bash
javac -encoding UTF-8 BezoutModularInverseDemo.java
java BezoutModularInverseDemo
```

Stdout:

```text
inverse(3 mod 11) = 4
inverse(-3 mod 11) = 7
inverse(10 mod 17) = 12
inverse(6 mod 9) = none
6x ≡ 9 (mod 15): x ≡ 4 (mod 5); classes modulo 15 = 3
6x ≡ 8 (mod 15): no solution
0x ≡ 0 (mod 7): x ≡ 0 (mod 1); classes modulo 7 = 7
0x ≡ 3 (mod 7): no solution
-4x ≡ 8 (mod 12): x ≡ 1 (mod 3); classes modulo 12 = 4
```

### 12.1. Inverse Must Use a Positive Modulus

Java `BigInteger.mod(m)` requires `m>0`. In `solveLinear`, `g=gcd(a,m)>0` since `m>0`. In `inverseOrNull`, `m≥2`, so normalizing `r.x().mod(m)` always yields a representative in `[0,m)`.

### 12.2. Do Not Treat One Representative as the Entire Solution Class Set

In `6x≡9 mod 15`, `residue=4`, `period=5` means:

`x=4+5t`.

There are **3 representatives** modulo `15`: `4,9,14`. Printing only residue `4` while omitting `period=5` may mislead readers into thinking there is only one solution class modulo `15`.

### 12.3. Why Not Compute `inverse(a,m)` When `gcd>1`?

No integer `x` satisfies `a·x≡1 mod m` when `gcd(a,m)>1`. For a congruence with right-hand side `b`, we must **divide `a,b,m` by `gcd`** first; only then does `a'` have an inverse modulo `m'`.

## 13. CRT Without Requiring Coprime Moduli

The Chinese Remainder Theorem (CRT) is often taught for coprime moduli. With Extended Euclid, we can also merge **any two congruences with positive moduli**:

`x ≡ r1 (mod m1)`,

`x ≡ r2 (mod m2)`.

Let `g=gcd(m1,m2)`.

**Solvability condition:**

`g | (r2−r1)`.

That is, **the two residues must be compatible modulo `gcd`**.

### 13.1. Deriving from Bézout

Write `x=r1+m1·t`. Substitute into the second congruence:

`m1·t ≡ r2−r1 (mod m2)`.

This is precisely the linear congruence problem from the previous section.

If `g` does not divide `r2−r1` ⇒ no solution.

If `g` divides it, set:

`m1'=m1/g`, `m2'=m2/g`, `d=(r2−r1)/g`.

Then:

`m1'·t ≡ d (mod m2')`.

Since `gcd(m1',m2')=1`, use Extended Euclid to find the inverse of `m1'` modulo `m2'` (when `m2'>1`), then:

`t0 ≡ d·inverse(m1',m2') (mod m2')`.

Then:

`x0=r1+m1·t0`.

All solutions:

`x ≡ x0 (mod lcm(m1,m2))`

with:

`lcm(m1,m2)=m1·(m2/g)`.

If `m2'=1`, the reduced congruence modulo `1` holds trivially, so pick `t0=0`.

### 13.2. Compatible Example

`x≡2 mod 6`, `x≡5 mod 9`.

`gcd(6,9)=3` and `(5−2)=3` is divisible by `3`. Solution:

`x≡14 mod 18`,

since `14 mod 6=2`, `14 mod 9=5`; `lcm(6,9)=18`.

### 13.3. Incompatible Example

`x≡2 mod 6`, `x≡4 mod 9`.

`gcd=3` but `4−2=2` is not divisible by `3` ⇒ **no `x`** satisfies both.

### 13.4. Negative Residue

`x≡−1 mod 8`, `x≡5 mod 6` has solution:

`x≡23 mod 24`.

Because `−1 mod 8` is equivalent to `7 mod 8`, and `23 mod 8=7`, `23 mod 6=5`.

Always normalize the residue into `[0,modulus)` before returning.

## 14. Java 17 — Merging Two Congruences Using Bézout

The standalone program below uses Extended Euclid on `m1,m2` and avoids assuming the two moduli are coprime.

Save as **BezoutGeneralizedCrtDemo.java**:

```java
import java.math.BigInteger;

public class BezoutGeneralizedCrtDemo {
    static final BigInteger ZERO = BigInteger.ZERO;
    static final BigInteger ONE = BigInteger.ONE;

    record Egcd(BigInteger g, BigInteger x, BigInteger y) {}
    record Congruence(BigInteger residue, BigInteger modulus) {}

    static Egcd extendedNonnegative(BigInteger a, BigInteger b) {
        if (b.equals(ZERO)) return new Egcd(a, ONE, ZERO);
        BigInteger[] qr = a.divideAndRemainder(b);
        Egcd child = extendedNonnegative(b, qr[1]);
        return new Egcd(child.g(), child.y(),
                child.x().subtract(qr[0].multiply(child.y())));
    }

    static Congruence canonical(BigInteger r, BigInteger m) {
        if (m.signum() <= 0) {
            throw new IllegalArgumentException("Modulus must be positive");
        }
        return new Congruence(r.mod(m), m);
    }

    static Congruence merge(Congruence c1, Congruence c2) {
        Congruence a = canonical(c1.residue(), c1.modulus());
        Congruence b = canonical(c2.residue(), c2.modulus());

        BigInteger m1 = a.modulus(), m2 = b.modulus();
        Egcd eg = extendedNonnegative(m1, m2);
        BigInteger g = eg.g();
        BigInteger diff = b.residue().subtract(a.residue());

        if (!diff.mod(g).equals(ZERO)) {
            return null; // The two congruences conflict modulo gcd.
        }

        BigInteger reducedM2 = m2.divide(g);
        BigInteger t;
        if (reducedM2.equals(ONE)) {
            t = ZERO;
        } else {
            // eg.x*m1 + eg.y*m2 = g.
            // => eg.x is the inverse of m1/g modulo m2/g.
            t = eg.x().multiply(diff.divide(g)).mod(reducedM2);
        }

        BigInteger lcm = m1.multiply(reducedM2);
        BigInteger x0 = a.residue().add(m1.multiply(t)).mod(lcm);
        return new Congruence(x0, lcm);
    }

    static void show(String label, String r1, String m1,
                     String r2, String m2) {
        Congruence first = canonical(
                new BigInteger(r1), new BigInteger(m1));
        Congruence second = canonical(
                new BigInteger(r2), new BigInteger(m2));
        Congruence result = merge(first, second);

        if (result == null) {
            System.out.println(label + ": no solution");
            return;
        }

        if (!result.residue().mod(first.modulus())
                    .equals(first.residue())
                || !result.residue().mod(second.modulus())
                    .equals(second.residue())) {
            throw new IllegalStateException("CRT result invalid");
        }

        System.out.println(label + ": x ≡ "
                + result.residue() + " (mod " + result.modulus() + ")");
    }

    public static void main(String[] args) {
        show("Compatible", "2", "6", "5", "9");
        show("Contradictory", "2", "6", "4", "9");
        show("Negative residue", "-1", "8", "5", "6");
        show("Nested moduli", "14", "18", "2", "4");
        show("Zero residues", "0", "4", "0", "6");
    }
}
```

Run:

```bash
javac -encoding UTF-8 BezoutGeneralizedCrtDemo.java
java BezoutGeneralizedCrtDemo
```

Stdout:

```text
Compatible: x ≡ 14 (mod 18)
Contradictory: no solution
Negative residue: x ≡ 23 (mod 24)
Nested moduli: x ≡ 14 (mod 36)
Zero residues: x ≡ 0 (mod 12)
```

### 14.1. Why Use the Coefficient `eg.x` of `m1,m2`?

Extended Euclid on `(m1,m2)` gives:

`eg.x·m1 + eg.y·m2 = g`.

Divide by `g`:

`eg.x·(m1/g) + eg.y·(m2/g) = 1`.

Thus `eg.x` is an inverse of `m1/g` modulo `m2/g`, when the reduced modulus is `>1`. This avoids running EGCD a second time inside `merge`.

### 14.2. Why Is the Output Modulus the `lcm`?

If `x0` satisfies both congruences, `x0+k·m1` still satisfies the first congruence, but to also satisfy the second congruence the shift must be a common multiple of `m1,m2`. The smallest positive period is **`lcm(m1,m2)`**.

### 14.3. Merging Many Congruences

To combine `x≡r_i mod m_i` for multiple `i`, start from a valid congruence class and repeatedly call `merge`. If any call returns `null`, the whole system has **no solution**. If all steps succeed, the final class represents all solutions modulo the `lcm` of all moduli.

Never misuse coprime CRT when moduli have `gcd>1`; compatible cases still have solutions, but the period is the `lcm` rather than the blind product.

## 15. Complexity and Large-Number Risks

### 15.1. Number of Division Iterations

In both standard and Extended Euclid, each step replaces `(a,b)` with `(b,a mod b)`, reducing the remainder. For nonnegative `a,b` with `b>0`, the number of divisions is:

**`O(log min(a,b))`** in loop iterations (worst cases correspond to consecutive Fibonacci numbers).

When one argument is `0`, `gcd` and coefficients are handled immediately by convention.

### 15.2. Bit Complexity

When `a,b` are multi-digit `BigInteger` values, **a single division or multiplication is not `O(1)`**. The number of Euclidean iterations remains logarithmic in operand magnitude, but bit-level cost depends on the library's arbitrary-precision arithmetic algorithms.

Saying "Extended Euclid is `O(log min(a,b))`" refers to **the number of division steps**, not always actual wall-clock time across all number representations.

### 15.3. Memory

The iterative form maintains a constant number of big-integer variables ⇒ **`O(1)` state objects** if ignoring integer bit width.

The recursive form adds stack depth equal to the number of division steps ⇒ `O(log min(a,b))` frames in positive cases.

The bit size of the coefficients is also significant. For inputs near the `long` limit, intermediate products `q*coefficient` can overflow if you try to use `long`.

### 15.4. Connection to Fibonacci Numbers

Consecutive Fibonacci pairs produce Euclidean chains with many quotients `q=1`, such as:

`gcd(89,55)`, `gcd(144,89)`.

They are commonly used to stress-test the Euclidean iteration count, yet the iteration count remains logarithmic in the input magnitude.

## 16. Common Implementation Pitfalls

### Pitfall 1 — Returning only `gcd` without `x,y`

The task asks for **Bézout solutions**, not just the greatest common divisor. Return `(g,x,y)` and verify `a*x+b*y=g`.

### Pitfall 2 — Mixing up coefficients when unwinding recursion

Correct: if the call `(b,r)` returns `(g,x1,y1)`, then `(a,b)` returns `x=y1`, `y=x1−q*y1`. Do not return `x1,y1` unchanged.

### Pitfall 3 — Not handling `(0,0)`

`gcd(0,0)=0` by convention; every `x,y` satisfies Bézout. Never divide by `gcd=0` when deriving general solutions or solving Diophantine equations.

### Pitfall 4 — `Math.abs(Long.MIN_VALUE)` overflow

Its positive counterpart is not representable in `long`. Use `BigInteger` or an unsigned representation with a separate proof.

### Pitfall 5 — Assuming positive remainder for `%` when `a` is negative

Java remainder on negative numbers can be negative. Run Euclid on absolute values and adjust coefficient signs, or use a consistent proven Euclidean division.

### Pitfall 6 — Returning a negative `gcd`

Canonical `gcd` must be nonnegative. For `a=-240, b=46`, `g=2`, not `-2`.

### Pitfall 7 — Printing `x,y` as if unique

All Bézout solutions form a family parameterized by `t`; the pair produced by the algorithm is just one representative.

### Pitfall 8 — Missing invariant verification

A "plausible-looking" pair `x,y` can still be wrong. Always check `a*x+b*y=gcd(a,b)` and that `g` is the greatest common divisor.

### Pitfall 9 — Using modular inverse when `gcd(a,m)>1`

When `gcd>1`, the inverse does not exist. Do not take `x` from EGCD when `g>1` and call it the inverse of `a`.

### Pitfall 10 — Not normalizing the inverse into `[0,m)`

The coefficient `x` can be negative; use `x.mod(m)` with `m>0` to return the canonical residue.

### Pitfall 11 — Allowing `m=0` in modulo

Modulo `0` is undefined. Modular inverse requires `m≥2`; linear congruences/CRT require `m>0` in this model.

### Pitfall 12 — Skipping `m'=1` after dividing by `gcd`

A congruence modulo `1` holds for all `x`; do not call inverse modulo `1`. Choose `residue=0, period=1`.

### Pitfall 13 — Miscounting solutions modulo `m`

`a·x≡b mod m` has **`g=gcd(a,m)`** representatives modulo `m` when `g|b`, not always one.

### Pitfall 14 — Declaring a Diophantine equation unsolvable because `x0` is negative

Bézout solutions allow **negative** `x,y`. If nonnegative solutions are required, solve for `t` using inequalities instead of immediately rejecting the general integer solution.

### Pitfall 15 — Forgetting to multiply by `c/g`

From `a*u+b*v=g`, a solution to `a*x+b*y=c` is `(u*c/g, v*c/g)`, not always `(u,v)`.

### Pitfall 16 — Wrong sign in parametric step formula

Correct: `dx=b/g`, `dy=−a/g`. If both use `+`, the sum `a*x+b*y` changes with `t`.

### Pitfall 17 — Checking `g|c` when `g=0`

The case `a=b=0` must be handled separately beforehand; never call division or remainder with `g=0`.

### Pitfall 18 — Assuming CRT requires coprime moduli

When `m1,m2` are not coprime, solutions exist if `gcd` divides the difference of residues. For example, `2 mod 6` and `5 mod 9` have solution `14 mod 18`.

### Pitfall 19 — Using `m1*m2` as the CRT period when `gcd>1`

The true period is `lcm(m1,m2)`, not always `m1*m2`. In the example above, `lcm=18`, product `=54`.

### Pitfall 20 — Not normalizing negative residues

`x≡−1 mod 8` is equivalent to `x≡7 mod 8`; canonical CRT output normally returns `[0,lcm)`.

### Pitfall 21 — Checking CRT against only one modulus

A system solution must satisfy **both** congruences. Test `x.mod(m1)==r1` and `x.mod(m2)==r2`.

### Pitfall 22 — Confusing modulo solution count with integer solutions

A congruence has infinitely many integer solutions `x=x0+period*t`, but finitely many **representatives in `[0,m)`**. Clarify which modulus you are counting in.

### Pitfall 23 — Overflowing `q*coefficient` in the loop

Updating `oldS−q*s` involves multiplication; `int/long` is insufficient for arbitrary inputs. Use `BigInteger` or prove range bounds.

### Pitfall 24 — Confusing `BigInteger.remainder` and `BigInteger.mod`

`remainder` takes the dividend's sign; `mod(m)` with `m>0` returns a nonnegative residue. Use the right one for divisibility checks vs. modular normalization.

### Pitfall 25 — Calling `BigInteger.divide()` with a zero divisor

Handle `gcd=0` and `m=0` explicitly. `BigInteger` does not automatically fix invalid-case algorithm logic.

### Pitfall 26 — Picking a solution with `x>=0` while forgetting `y>=0`

Constraints on `t` must take the **intersection of all intervals**. For `30x+18y=6`, `x>=0` requires `t>=1` while `y>=0` requires `t<=0` ⇒ no nonnegative solution.

### Pitfall 27 — Wrong rounding direction in boundary inequalities

To solve `dx*t ≥ c` when `dx` is negative, flip the inequality and use floor/ceil division correctly for negative numbers. In Java, `BigInteger.divide` truncates toward `0`, not automatically floor for all signs.

### Pitfall 28 — Unchecked narrowing from `BigInteger` to `long`

`longValue()` can drop high bits. When converting, use `longValueExact()` and handle out-of-range errors.

### Pitfall 29 — Using Extended Euclid on floating-point numbers

The proof relies on Euclidean division and divisibility in **integers**. Do not replace `a,b` with floating-point numbers and expect the same behavior.

### Pitfall 30 — Not verifying solutions by plugging back into original equations

After computing a solution, especially in CRT and Diophantine problems, substituting back and checking exact equality is vital QA to catch sign or modulo bugs.

## 17. Testing, Verification, and Boundary Cases

| Input | Expected |
|---|---|
| EGCD(240,46) | `g=2, x=-9, y=47` |
| EGCD(30,18) | `g=6, x=-1, y=2` |
| EGCD(99,78) | `g=3, x=-11, y=14` |
| EGCD(-240,46) | `g=2, x=9, y=47` |
| EGCD(0,-7) | `g=7, x=0, y=-1` |
| EGCD(0,0) | `g=0`, canonical pair `(0,0)` |
| EGCD(Long.MIN_VALUE,0) | `g=9223372036854775808`, no overflow |
| `30x+18y=6` | Base `(-1,2)`, step `(3,-5)` |
| `30x+18y=5` | No integer solution |
| `30x+18y=60`, `x,y≥0` | Unique solution `(2,0)` |
| `0x+0y=0` | All integer pairs |
| `0x+0y=7` | No solution |
| `inv(3 mod 11)` | `4` |
| `inv(-3 mod 11)` | `7` |
| `inv(6 mod 9)` | None |
| `6x≡9 mod 15` | `x≡4 mod 5`, three residues mod `15` |
| `6x≡8 mod 15` | No solution |
| `0x≡0 mod 7` | All `x` |
| `x≡2 mod 6`, `x≡5 mod 9` | `x≡14 mod 18` |
| `x≡2 mod 6`, `x≡4 mod 9` | No solution |
| `x≡−1 mod 8`, `x≡5 mod 6` | `x≡23 mod 24` |
| `x≡14 mod 18`, `x≡2 mod 4` | `x≡14 mod 36` |

### 17.1. Randomized Differential Testing

A strong test suite uses **independent** computations:

1. Generate integer `a,b` (including negative and `0`); run both recursive and iterative Extended Euclid.
2. Compare `gcd` against `BigInteger.gcd` or an independent standard Euclid implementation.
3. Verify `a*x+b*y=g`, `g≥0`, and that `g` divides `a,b` when `g>0`.
4. For Diophantine equations, generate `c` and check `g|c` (excluding `a=b=0`).
5. When solvable, pick several positive and negative `t`, plug `x0+dx*t`, `y0+dy*t` back into the equation.
6. For small modulus `m`, verify inverse by **enumerating all residues `[0,m)`** to confirm existence; if it exists, `inverse * a` must equal `1 mod m`.
7. For linear congruences, iterate `x=0..m−1` and compare the matching list against the classes produced by `gcd` reduction.
8. For CRT, iterate `x=0..lcm−1` to find the true residues satisfying both equations; compare against `merge`.
9. For large numbers like `Long.MIN_VALUE`, avoid casting to `long` and compare using `BigInteger`.
10. Test negatives, zero, modulus `1` in congruences, non-coprime moduli, and unsolvable equations.

**Do not compare `x,y` against a single hardcoded pair when changing implementations**: different pairs can still be valid as long as Bézout's identity holds. Checking the invariant and substituting solutions back are the core criteria.

## 18. Exercises with Solutions

### Exercise 1 — `gcd` via Euclid

Compute `gcd(240,46)`.

**Answer:** `2`, from the division chain in Section 2.

### Exercise 2 — Bézout

Find `x,y` such that `240x+46y=2`.

**Answer:** `x=-9, y=47`.

### Exercise 3 — Verification

What is `240·14+46·(-73)`?

**Answer:** `2`. This is another Bézout solution besides `(-9,47)`, corresponding to `t=1`.

### Exercise 4 — Recursive Formula

If `extended(b,r)` returns `(g,x1,y1)`, what coefficients does `extended(a,b)` return?

**Answer:** `x=y1`, `y=x1−q*y1`, where `q=a div b`.

### Exercise 5 — Iterative Invariant

What do variables `oldS,oldT` represent?

**Answer:** `oldR=oldS·A+oldT·B` where `A,B` are the initial nonnegative inputs.

### Exercise 6 — Zero Case

What is the `gcd` of `extended(0,0)` by convention?

**Answer:** `gcd=0`; a canonical pair is `x=0, y=0`, while every pair satisfies `0=0`.

### Exercise 7 — Negative Numbers

A Bézout pair for `(-240,46)`?

**Answer:** `g=2, x=9, y=47`.

### Exercise 8 — `Long.MIN_VALUE`

Why should `Math.abs(long)` not be used with `Long.MIN_VALUE`?

**Answer:** `|−2^63|=2^63` exceeds `Long.MAX_VALUE`, so `Math.abs` returns a negative value due to overflow.

### Exercise 9 — Diophantine Condition

Does `30x+18y=5` have an integer solution?

**Answer:** no, because `gcd=6` does not divide `5`.

### Exercise 10 — Diophantine Base Solution

What is a particular solution of `30x+18y=6`?

**Answer:** `(-1,2)`.

### Exercise 11 — All Solutions

Write the general solution of `30x+18y=6`.

**Answer:** `x=-1+3t`, `y=2−5t`, for integer `t`.

### Exercise 12 — Nonnegative Solutions

Does `30x+18y=6` have a solution with `x,y≥0`?

**Answer:** no, because `t≥1` and `t≤0` conflict.

### Exercise 13 — `c=60`

Nonnegative solution of `30x+18y=60`?

**Answer:** `(2,0)` is the unique nonnegative solution.

### Exercise 14 — Inverse Condition

When does `a` have an inverse mod `m≥2`?

**Answer:** `gcd(a,m)=1`.

### Exercise 15 — `Inverse(3,11)`

Inverse of `3` modulo `11`?

**Answer:** `4`, because `3·4≡1 mod 11`.

### Exercise 16 — `Inverse(-3,11)`

Inverse of `-3` modulo `11`?

**Answer:** `7`, because `-3·7=-21≡1 mod 11`.

### Exercise 17 — No Inverse

Does `6` have an inverse modulo `9`?

**Answer:** no, `gcd(6,9)=3`.

### Exercise 18 — Linear Congruence

Solve `6x≡9 mod 15`.

**Answer:** `x≡4 mod 5`; representatives modulo `15` are `4,9,14`.

### Exercise 19 — Unsolvable Congruence

Does `6x≡8 mod 15` have a solution?

**Answer:** no, because `gcd=3` does not divide `8`.

### Exercise 20 — Congruence with `a=0`

What are the solutions to `0x≡0 mod 7`?

**Answer:** all integer `x`; represented as `x≡0 mod 1`.

### Exercise 21 — Compatible CRT

Solve `x≡2 mod 6`, `x≡5 mod 9`.

**Answer:** `x≡14 mod 18`.

### Exercise 22 — Conflicting CRT

Does `x≡2 mod 6`, `x≡4 mod 9` have a solution?

**Answer:** no, because `gcd=3` does not divide the difference `2`.

### Exercise 23 — CRT with Negative Residue

`x≡−1 mod 8`, `x≡5 mod 6`?

**Answer:** `x≡23 mod 24`.

### Exercise 24 — CRT Period

Why is the period of a two-congruence system `lcm(m1,m2)` rather than always the product?

**Answer:** two valid solutions must differ by a common multiple of both `m1,m2`; the smallest positive common multiple is `lcm`. When `gcd>1`, the product is strictly larger than the `lcm`.

### Exercise 25 — Separate Constraint `x,y≥0`

Does having a Diophantine solution with `x<0` prove that the `x,y≥0` problem has no solution?

**Answer:** no. You must examine **all integer `t`** in the solution family and intersect the constraint intervals.

### Exercise 26 — Uniqueness of Bézout

Are the coefficients `x,y` in `ax+by=g` necessarily unique?

**Answer:** no, there is a parametric family in `t` whenever `a,b` are not both `0`.

### Exercise 27 — Number of Division Steps

How does the iteration count of Extended Euclid grow?

**Answer:** `O(log min(|a|,|b|))` divisions when both are nonzero, though `BigInteger` bit cost must be accounted for separately.

### Exercise 28 — Modulo Check

When you want a nonnegative residue of `x mod m` in Java `BigInteger` with `m>0`, what should you use?

**Answer:** `x.mod(m)`; do not conflate it with `remainder` on negative numbers.

## 19. Pre-Submission Checklist

1. Is `gcd` normalized to be nonnegative?
2. Is `(0,0)` handled separately before dividing by `g`?
3. When one of `a,b` is `0`, are coefficient signs right?
4. Is exact arithmetic used for inputs that could exceed `long`?
5. Is the recursive formula exact: `x=y1`, `y=x1−q*y1`?
6. Does the iterative version update `oldR/r`, `oldS/s`, and `oldT/t` with the same `q`?
7. Are `q*coefficient` multiplications protected against overflow?
8. For negatives, are division/remainder rules consistent and coefficient signs restored?
9. Do you verify `a*x+b*y=gcd(a,b)` using big integers?
10. Do you remember that Bézout coefficients are not unique?
11. Does `ax+by=c` check `g|c`?
12. When `g=0`, are `c=0` and `c≠0` handled separately?
13. When solvable, are base `x,y` scaled by `c/g`?
14. Are the general steps `(b/g,−a/g)`?
15. When `x,y` have bounds, do you solve the interval for `t` rather than picking an arbitrary solution?
16. For inverse, is modulus `≥2` and `gcd(a,m)=1`?
17. Is the inverse normalized into `[0,m)`?
18. Does linear congruence divide out `gcd` before taking an inverse?
19. Is `m'=1` (all `x`) handled separately?
20. Do you distinguish infinitely many integer solutions from the number of residue classes modulo `m`?
21. Does CRT check that `gcd` divides the difference of the two residues?
22. Is the CRT modulus `lcm`, not the product when two moduli share a factor?
23. Are negative residues normalized via positive `mod`?
24. Do you verify that the CRT solution satisfies **all** congruences?
25. Have you tested negative `c`, negative `a/b`, zero, modulus `1`, and no-solution cases?
26. Have you cross-checked recursive/iterative versions against an independent `gcd`?
27. Have you brute-forced small residues for modular inverse, linear congruences, and CRT?
28. Did you account for `BigInteger.divide/remainder` differing from floor-mod on negative inputs?
29. For performance analysis, did you distinguish iteration count from `BigInteger` operation cost?
30. Do you use `longValueExact()` if converting a solution back to `long`?

**Takeaway:** Extended Euclid not only returns `gcd(a,b)`, but also **a Bézout certificate** `a*x+b*y=g`. With that identity, we solve `ax+by=c` iff `g|c`, compute modular inverses modulo `m` iff `gcd(a,m)=1`, solve linear congruences, and merge CRT congruences even when moduli share common factors. Always normalize `gcd` to be nonnegative, handle `(0,0)` separately, use exact arithmetic, and **verify against the original equation**.
