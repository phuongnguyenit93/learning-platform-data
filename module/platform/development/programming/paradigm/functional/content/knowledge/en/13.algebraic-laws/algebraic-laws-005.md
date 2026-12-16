# Examples from Numbers, Strings, Lists, and Condition Combinators

In **Functional Programming**, many seemingly distinct operations share the same structure: **combining two values into one value of the same kind**. Adding two numbers, concatenating two strings, joining two lists, and combining two validation checks are all familiar examples. When a combining operation obeys **algebraic laws**, we can reason about programs using equations rather than tracing every execution step.

This lesson belongs to the **Algebra and Laws** chapter of the `FUNCTIONAL_PROGRAMMING` module. We will use concrete operations to understand **associativity**, **identity**, **commutativity**, and **idempotence**, and apply them to `fold`, higher-order functions, and combining business rules. The final sections discuss practical limitations: floating-point rounding error, data ordering, short-circuit evaluation, immutable data, side effects, and memory cost.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Write and explain the associativity, identity, commutativity, and idempotence laws.
2. Determine which laws addition, multiplication, string concatenation, list concatenation, and Boolean operations satisfy in concrete data domains.
3. Recognize **Semigroup** and **Monoid** through approachable examples, and distinguish them from Functor and Monad.
4. Design a generic `fold` function for combining operations and analyze preconditions for merging data chunks.
5. Combine predicates using `AND`, `OR`, negation, and De Morgan's laws while understanding the impact of short-circuit evaluation.
6. Recognize cases where mathematical equations no longer hold intact at runtime due to data types, rounding error, mutation, or I/O.

## 2. Core Laws of Combining Operations

Consider a set of values \(A\) and a binary operation:

\[
\oplus : A \times A \rightarrow A.
\]

The notation \(a\oplus b\) denotes the result of combining two values in \(A\). **Closure** means the result remains in \(A\), so it can continue to be combined with other values of the same kind.

Common laws:

| Law | Equation | Practical question |
|---|---|---|
| Associative | \((a\oplus b)\oplus c=a\oplus(b\oplus c)\) | Does changing **parenthesization** change the result? |
| Two-sided identity | \(e\oplus a=a=a\oplus e\) | Is there a value that combines without changing \(a\)? |
| Commutative | \(a\oplus b=b\oplus a\) | Does swapping the **order** of two values change the result? |
| Idempotent | \(a\oplus a=a\) | Does combining a value with itself keep the result unchanged? |

**Do not confuse associativity with commutativity:** associativity only allows changing parentheses while **preserving element order**. For example, \(a+b+c\) can be grouped as \((a+b)+c\) or \(a+(b+c)\), whereas swapping \(a\) and \(b\) relies on **commutativity**, a different requirement.

### What Are Semigroup and Monoid?

- **Semigroup** is a set \(A\) with a **closed and associative** binary operation.
- **Monoid** is a semigroup with an additional **two-sided identity element** \(e\).
- Commutativity and idempotence are **not required** for a monoid.

For example, strings with concatenation and the empty string form a monoid, even though string concatenation is not commutative. The same holds for lists with concatenation and the empty list. In API design, knowing algebraic laws tells us when we can group, append, initialize folds, or split batches safely by **value**.

### Valid Transformation Diagram

~~~text
          (a ⊕ b) ⊕ c     ==     a ⊕ (b ⊕ c)
           /      \                  /     \
        a ⊕ b      c                a      b ⊕ c

               REGROUPING, NO REORDERING
~~~

These equations assume \(\oplus\) is a **value-level** operation and the law's preconditions hold. When a program has side effects, "equality" also depends on whether we include observable actions; the final sections analyze this in detail.

## 3. Examples from Numbers: Addition and Multiplication

On the set of integers \(\mathbb{Z}\), addition satisfies:

\[
(a+b)+c=a+(b+c),\quad a+0=0+a=a,\quad a+b=b+a.
\]

Multiplication is also associative and commutative, but its identity element is \(1\):

\[
(ab)c=a(bc),\quad a\cdot1=1\cdot a=a.
\]

**Difference in identity element:** use `0` for sums; use `1` for products. This is why `reduce` for summation normally starts with `0` while `reduce` for products starts with `1`.

~~~ts
const numbers = [2, 3, 4];

const sum = numbers.reduce((acc, n) => acc + n, 0);    // 9
const product = numbers.reduce((acc, n) => acc * n, 1); // 24

const sumEmpty = ([] as number[]).reduce(
  (acc, n) => acc + n,
  0
); // 0

const productEmpty = ([] as number[]).reduce(
  (acc, n) => acc * n,
  1
); // 1
~~~

### Subtraction and Division Are Not Associative

Subtraction is **not associative**:

\[
(10-4)-2=4,\qquad10-(4-2)=8.
\]

Neither is division:

\[
(24/6)/2=2,\qquad24/(6/2)=8.
\]

Therefore, subtraction or division cannot be arbitrarily computed by splitting a list into groups and combining group results with the same operation.

Subtraction on integers lacks a two-sided identity: \(a-0=a\), yet \(0-a\neq a\) in general. Moreover, because it already fails associativity, it does not form a semigroup on \(\mathbb{Z}\) under subtraction.

### Distributivity: A Different Law, Not Associativity

Addition and multiplication are related via the distributive law:

\[
a(b+c)=ab+ac.
\]

This law is very useful for simplifying or transforming expressions, yet it is **distinct** from the associativity of each individual operation. Always specify the **value domain** and **operation** when applying any law.

## 4. Caution: Mathematical Numbers Differ from JavaScript `number`

Mathematically, integer addition is associative. In JavaScript/TypeScript, the `number` type primarily uses IEEE 754 floating-point numbers. Rounding error makes addition **fail strict associativity**:

~~~ts
const a = 1e16;
const b = -1e16;
const c = 1;

const left = (a + b) + c;  // 1
const right = a + (b + c); // 0

console.log(left === right); // false
~~~

Because `-1e16 + 1` rounds back to `-1e16`, changing parentheses alters the result. Even when all elements are finite, parallel aggregation or reordering a floating-point sum can yield slightly different results. In addition, `NaN`, infinities, and overflow/underprecision prevent transferring real-number mathematical assumptions directly to runtime.

When an example needs **exact integer addition**, JavaScript provides `bigint`:

~~~ts
const leftExact = (10n + 20n) + 30n;
const rightExact = 10n + (20n + 30n);
console.assert(leftExact === rightExact); // Both equal 60n.
~~~

`bigint` represents integers with arbitrary precision within runtime resource limits. Even so, multiplication/division still require checking domain and semantics; for instance, `bigint` division truncates to an integer quotient and must not divide by `0n`. Do not assert a law over an entire type if an operator can throw on such inputs.

**Design takeaway:** When relying on associativity to optimize, decide whether you need **exact equality** or **approximation within an allowable tolerance**. For currency, integers in the smallest unit or an exact decimal model suited to business needs are typically required.

## 5. Examples from Strings: Text Concatenation

Consider the set of strings with concatenation \(\Vert\):

\[
("ab"\Vert"cd")\Vert"ef"
= "abcdef"
= "ab"\Vert("cd"\Vert"ef").
\]

The identity element is the empty string \(\varepsilon=""\):

\[
\varepsilon\Vert s=s=s\Vert\varepsilon.
\]

However, concatenation is **not commutative**:

\[
"hello "\Vert"world"="hello world"\neq"worldhello "="world"\Vert"hello ".
\]

Thus, strings with concatenation and the empty string form a **non-commutative monoid**.

~~~ts
const words = ["Functional", " ", "programming"];
const sentence = words.reduce(
  (text, part) => text + part,
  ""
);
// "Functional programming"

const byLeft = ("ab" + "cd") + "ef";
const byRight = "ab" + ("cd" + "ef");
console.assert(byLeft === byRight);
~~~

Note two characteristics:

1. **Grouping:** a paragraph can be built from pieces and the pieces concatenated while preserving content if **order is unchanged**.
2. **Position:** the final segment cannot arbitrarily move to the front; text data is order-dependent.

With many elements and long strings, repeated concatenation can allocate many intermediate strings and consume memory. In JavaScript, `array.join("")` is often a readable choice, while runtimes may optimize string concatenation in their own ways. An algebraic law states that **expressions are equal in content**, not automatically equal in computational cost.

~~~ts
const parts = ["A", "B", "C"];
const text = parts.join(""); // "ABC", without inserting any separator.
~~~

Note: joining strings with `""` satisfies the identity law, whereas joining with `","` or another separator does **not** automatically share the same identity law for every separated join; the operation and identity value must be defined consistently.

## 6. Examples from Lists: Concatenation and the Empty List

For lists of the same element type, let \(\mathbin{+\!\!+}\) denote concatenation:

\[
([1]\mathbin{+\!\!+}[2,3])\mathbin{+\!\!+}[4]
=[1,2,3,4]
=[1]\mathbin{+\!\!+}([2,3]\mathbin{+\!\!+}[4]).
\]

The empty list is the identity element:

\[
[]\mathbin{+\!\!+}xs=xs=xs\mathbin{+\!\!+}[].
\]

List concatenation is not commutative:

\[
[1]\mathbin{+\!\!+}[2]=[1,2]\neq[2,1]=[2]\mathbin{+\!\!+}[1].
\]

In TypeScript, `concat` or spread syntax creates a new list:

~~~ts
const xs: readonly number[] = [1, 2];
const ys: readonly number[] = [3, 4];

const combined = [...xs, ...ys]; // [1, 2, 3, 4]
console.assert(xs.length === 2); // xs is not mutated.
console.assert(ys.length === 2); // ys is not mutated.
~~~

On **lists of values**, list concatenation is associative with an identity. Yet there are two runtime pitfalls:

- `[...xs, ...ys]` creates a **new array**, but does not deep-clone inner objects. If two lists share mutable objects, mutating those objects can still alter the "observable contents" of both.
- `push` and `splice` mutate arrays in place. If a reducer shares a mutable accumulator across runs, an operation intended to mean "concatenate lists" can cause side effects and break substitutional reasoning.

Unsafe example:

~~~ts
const shared: string[] = [];

function collectBad(rows: readonly string[]): string[] {
  return rows.reduce((acc, row) => {
    acc.push(row);
    return acc;
  }, shared);
}

const first = collectBad(["A"]);
const second = collectBad(["B"]);
// first and second both reference shared = ["A", "B"].
~~~

A clear solution is creating a fresh accumulator within each call's scope and never letting mutable references leak. If step-by-step immutability is required, use concatenation returning new arrays or an appropriate **persistent data structure**.

### Cost of List Concatenation in a Fold

~~~ts
const groups = [[1, 2], [3, 4], [5, 6]];
const flattened = groups.reduce<readonly number[]>(
  (acc, group) => [...acc, ...group],
  []
);
// [1, 2, 3, 4, 5, 6]
~~~

This is a clear value-level expression, yet it copies the entire accumulated prefix at every step. With \(n\) small groups, total copied elements can grow as \(O(n^2)\). When performance matters, one can use `groups.flat()`, build a private array using local mutation, or use a persistent structure; **cost optimization** does not require abandoning data ownership contracts and clear reasoning at function boundaries.

## 7. Boolean Conditions: Combining with AND, OR, XOR

Suppose we have Boolean conditions. They are `true` or `false` values, and we can combine them in multiple ways.

| Operation | Mathematical form | Identity element | Associative | Commutative | Idempotent |
|---|---|---|---|---|---|
| AND | \(a\land b\) | `true` | Yes | Yes | Yes |
| OR | \(a\lor b\) | `false` | Yes | Yes | Yes |
| XOR | \(a\oplus b\) | `false` | Yes | Yes | No |

Examples:

- `true && x` has the same **Boolean value** as `x`, so `true` is the identity for AND.
- `false || x` has the same **Boolean value** as `x`, so `false` is the identity for OR.
- `false XOR x = x`; however, `x XOR x = false`, so XOR is not idempotent.
- Both AND and OR are idempotent: `x && x` and `x || x` have the same **Boolean value** as `x`.

### Truth Table

| \(a\) | \(b\) | \(a\land b\) | \(a\lor b\) | \(a\oplus b\) |
|---|---|---|---|---|
| false | false | false | false | false |
| false | true | false | true | true |
| true | false | false | true | true |
| true | true | true | true | false |

We can combine sequences of conditions using `every`/`some` or `reduce`:

~~~ts
const checks = [true, true, false];

const allPass = checks.reduce(
  (acc, passed) => acc && passed,
  true
); // false

const anyPass = checks.reduce(
  (acc, passed) => acc || passed,
  false
); // true

console.assert([].every(() => false) === true);
console.assert([].some(() => true) === false);
~~~

Results on the empty set are not arbitrary: AND has no condition to refute it, so it returns **identity `true`**; OR has no condition to satisfy it, so it returns **identity `false`**. These two values are the mathematical basis for `every([])` and `some([])` in JavaScript.

One execution difference to remember: `reduce` still invokes the callback for every element visited, even when the Boolean accumulator is already `false` for AND or `true` for OR. Conversely, `every` and `some` can **stop iterating early** once the outcome is decided. Equal Boolean results do not imply equal callback invocation counts.

### Negation, De Morgan, and Distribution

The two De Morgan's laws:

\[
\neg(a\land b)=(\neg a)\lor(\neg b),\qquad
\neg(a\lor b)=(\neg a)\land(\neg b).
\]

Example:

~~~ts
const isAdult = true;
const hasConsent = false;

const notEligible = !(isAdult && hasConsent);
const equivalent = !isAdult || !hasConsent;
console.assert(notEligible === equivalent);
~~~

Boolean distributive laws:

\[
a\land(b\lor c)=(a\land b)\lor(a\land c),
\]
\[
a\lor(b\land c)=(a\lor b)\land(a\lor c).
\]

They help simplify complex conditional rules when **operands are pure Boolean values**.

## 8. Combining Predicate Functions into Business Rules

Instead of combining precomputed Boolean results, we can combine **checking functions**. A *predicate* has signature \(P:A\rightarrow\mathrm{Bool}\): it takes data of type \(A\) and returns true/false.

User example:

~~~ts
type User = {
  readonly age: number;
  readonly verified: boolean;
  readonly banned: boolean;
};

type Predicate<T> = (value: T) => boolean;

const isAdult: Predicate<User> = user => user.age >= 18;
const isVerified: Predicate<User> = user => user.verified;
const isAllowed: Predicate<User> = user => !user.banned;

function and<T>(
  left: Predicate<T>,
  right: Predicate<T>
): Predicate<T> {
  return value => left(value) && right(value);
}

function or<T>(
  left: Predicate<T>,
  right: Predicate<T>
): Predicate<T> {
  return value => left(value) || right(value);
}

const eligible = and(and(isAdult, isVerified), isAllowed);
const sample: User = { age: 22, verified: true, banned: false };
console.assert(eligible(sample) === true);
~~~

We have **lifted AND** from Boolean values to predicate functions: combining two predicates into a new predicate. The signature of `and` can be written:

\[
\operatorname{and}:(A\to\mathrm{Bool})\times
(A\to\mathrm{Bool})\to(A\to\mathrm{Bool}).
\]

The identity element is the function that always returns `true`:

~~~ts
const alwaysTrue = <T>(_value: T): boolean => true;
const alwaysFalse = <T>(_value: T): boolean => false;

const adultOrIdentity = and(alwaysTrue<User>, isAdult);
const verifiedOrFalse = or(alwaysFalse<User>, isVerified);
~~~

If the predicates are **pure and total**, combining with AND and OR inherits the corresponding laws **by result for every input**. That is, for every user `u`:

\[
\operatorname{and}(\operatorname{and}(p,q),r)(u)
=\operatorname{and}(p,\operatorname{and}(q,r))(u).
\]

This enables building filters, access rules, and business conditions out of small reusable functions.

### Building Rules from a List of Predicates

~~~ts
function allOf<T>(
  checks: readonly Predicate<T>[]
): Predicate<T> {
  return value => checks.every(check => check(value));
}

function anyOf<T>(
  checks: readonly Predicate<T>[]
): Predicate<T> {
  return value => checks.some(check => check(value));
}

const canPurchase = allOf<User>([
  isAdult,
  isVerified,
  isAllowed
]);

const canEnterDemo = anyOf<User>([
  isVerified,
  isAdult
]);
~~~

`allOf([])` is always true and `anyOf([])` is always false, matching the identities of AND and OR. If a business rule requires "no rules" to mean **deny**, explicitly enforce a non-empty rule list or define a separate default policy rather than deriving it from `every`.

## 9. Short-Circuiting, Lazy Evaluation, and Condition Side Effects

In JavaScript, `&&` and `||` perform **short-circuit** evaluation:

- `a && b` does not evaluate `b` if `a` is `false`.
- `a || b` does not evaluate `b` if `a` is `true`.
- `every` stops upon encountering an element that fails; `some` stops upon encountering an element that passes.

This makes predicate combinators efficient: a cheap or frequently rejecting check can be placed before an expensive check. Yet it is also why **equality of values** does not necessarily mean **equality of side effects**.

~~~ts
const trace: string[] = [];
const p = (_n: number) => {
  trace.push("p");
  return false;
};
const q = (_n: number) => {
  trace.push("q");
  return true;
};

const result = and(p, q)(123);
// result === false
// trace === ["p"]: q did not run.
~~~

In pure Boolean logic, \(p\land q=q\land p\). When `p` and `q` write logs, however, `and(p,q)` and `and(q,p)` can produce **different log sequences**. That is, the final result is the same, yet **observable behavior** is no longer equivalent. A condition could throw an error, read the clock, or mutate state; swapping conditions could change which exception or state update occurs.

### JavaScript Specifics: `&&` and `||` Do Not Always Return Booleans

~~~ts
const fallback = "" || "default"; // "default"
const raw = "hello" && 7;         // 7
~~~

These two operators normally return **one of their operands according to truthiness/falsiness**, without automatically converting every input to a Boolean. The laws in section 7 describe the set \(\{\text{false},\text{true}\}\); when working with `null`, `undefined`, empty strings, objects, or numbers, keep **Boolean semantics** distinct from **JavaScript's operand-selection mechanism**.

**Design rule:** If you need to prove laws and reorder checks, keep predicates **pure**, avoid mutating external state, and clearly constrain the input domain. If you need to record every error, do not use `&&` in place of an **error-accumulation** mechanism; see the next section.

## 10. Short-Circuit AND vs. Accumulating All Validation Errors

In data validation, sometimes we only need to know whether every condition passes:

~~~ts
const isPositive = (n: number): boolean => n > 0;
const isSmall = (n: number): boolean => n < 100;

const valid = [isPositive, isSmall].every(check => check(10));
// true
~~~

If we want to return **all error messages**, however, a short-circuit Boolean expression is insufficient. One option is for each check to return a list of errors, combined via list concatenation:

~~~ts
type Validation<T> = (value: T) => readonly string[];

const positive: Validation<number> = n =>
  n > 0 ? [] : ["Must be greater than 0"];

const lessThan100: Validation<number> = n =>
  n < 100 ? [] : ["Must be less than 100"];

function collectErrors<T>(
  checks: readonly Validation<T>[],
  value: T
): string[] {
  return checks.reduce<string[]>(
    (errors, check) => errors.concat(check(value)),
    []
  );
}

const errors = collectErrors(
  [positive, lessThan100],
  150
);
// ["Must be less than 100"]
~~~

Here, combining **error lists** obeys the laws of list concatenation; every check gets a chance to run in order. Accumulating messages differs from choosing a short-circuiting success/failure branch like `Result` or `Either`. In many functional libraries, this is the distinction between **applicative/accumulating validation** and **monadic** computation chains that stop at the first error.

If checks have side effects (network calls, database writes), running all of them still carries cost and risk. For clean algebraic reasoning, use **pure checks** to produce error data; execute side effects in a separate layer if needed.

## 11. A Shared Monoid Interface for Four Groups of Examples

When we see multiple combining operations obeying the same laws, we can write a generic API:

~~~ts
type Monoid<A> = {
  readonly empty: A;
  readonly combine: (left: A, right: A) => A;
};

function foldMonoid<A>(
  items: readonly A[],
  monoid: Monoid<A>
): A {
  return items.reduce(monoid.combine, monoid.empty);
}
~~~

The `Monoid<A>` type **describes the API shape**, rather than proving that `combine` is truly associative or that `empty` is an identity element. Verifying the laws remains the responsibility of the instance creator.

~~~ts
const bigIntSum: Monoid<bigint> = {
  empty: 0n,
  combine: (a, b) => a + b
};

const stringJoin: Monoid<string> = {
  empty: "",
  combine: (a, b) => a + b
};

function listConcat<T>(): Monoid<readonly T[]> {
  return {
    empty: [],
    combine: (a, b) => [...a, ...b]
  };
}

const allTrue: Monoid<boolean> = {
  empty: true,
  combine: (a, b) => a && b
};

const anyTrue: Monoid<boolean> = {
  empty: false,
  combine: (a, b) => a || b
};

foldMonoid([2n, 3n, 5n], bigIntSum);    // 10n
foldMonoid(["a", "b", "c"], stringJoin); // "abc"
foldMonoid([[1], [2, 3]], listConcat<number>()); // [1, 2, 3]
foldMonoid([true, false], allTrue);     // false
foldMonoid([true, false], anyTrue);     // true
~~~

### Combining Predicates Is Also a Monoid Example

With the `Predicate<T>` type defined earlier, we can build a monoid under AND:

~~~ts
function predicateAnd<T>(): Monoid<Predicate<T>> {
  return {
    empty: (_value: T) => true,
    combine: (p, q) => value => p(value) && q(value)
  };
}

const rules = foldMonoid(
  [isAdult, isVerified, isAllowed],
  predicateAnd<User>()
);

rules({ age: 22, verified: true, banned: false }); // true
~~~

Here, **combining two functions** creates a new function that accepts a shared input and ANDs both results. The Monoid laws hold under **extensional (value-level) equality of functions**, assuming the predicates are pure, return Booleans, and terminate. Checking two newly created functions with `===` in JavaScript typically sees **two distinct function objects** even though they agree on every input; that is not an appropriate way to test function laws.

### A Rule Cannot Arbitrarily Be Assigned a Monoid

Not every operation has a suitable `empty`: on the integers, `Math.max` has no identity element within \(\mathbb{Z}\), because it would require a number less than or equal to **every** integer. In an extended model containing \(-\infty\), \(-\infty\) is the identity for max, but one must decide whether infinities belong in the valid domain.

Likewise, one cannot set `empty: 0` for subtraction and call it a monoid just because `a - 0 = a`; both associativity and left identity are missing.

## 12. From Monoid to `foldMap` and Data Aggregation

A major benefit of algebraic laws is that we can **map each element to the quantity being accumulated**, and then use the same fold mechanism:

~~~ts
function foldMap<A, B>(
  items: readonly A[],
  map: (item: A) => B,
  monoid: Monoid<B>
): B {
  return items.reduce(
    (acc, item) => monoid.combine(acc, map(item)),
    monoid.empty
  );
}

type Order = {
  readonly id: string;
  readonly amountInCents: bigint;
  readonly paid: boolean;
};

const orders: readonly Order[] = [
  { id: "A", amountInCents: 1200n, paid: true },
  { id: "B", amountInCents: 800n, paid: false },
  { id: "C", amountInCents: 500n, paid: true }
];

const paidTotal = foldMap(
  orders.filter(order => order.paid),
  order => order.amountInCents,
  bigIntSum
); // 1700n
~~~

`foldMap` needs only the combining operation and identity of the target type \(B\). We can swap summing amounts for joining order IDs, merging message lists, or ANDing evaluations without changing the algorithm structure.

### Aggregating Multiple Metrics in One Pass

A state holding **total amount** and **order count** can be combined componentwise:

~~~ts
type OrderStats = {
  readonly sumCents: bigint;
  readonly count: bigint;
};

const statsMonoid: Monoid<OrderStats> = {
  empty: { sumCents: 0n, count: 0n },
  combine: (a, b) => ({
    sumCents: a.sumCents + b.sumCents,
    count: a.count + b.count
  })
};

const stats = foldMap(
  orders,
  order => ({ sumCents: order.amountInCents, count: 1n }),
  statsMonoid
);
// { sumCents: 2500n, count: 3n }

// Avoid dividing when count === 0n.
const averageCents =
  stats.count === 0n
    ? null
    : Number(stats.sumCents) / Number(stats.count);
~~~

State merging forms a monoid via componentwise integer addition. A **direct arithmetic mean** does not share this property if we only store each group's average: the average of two averages does not equal the overall average when group sizes differ. Keeping the pair **(sum, count)** merges groups arithmetically correctly. Converting `bigint` to `number` for division is appropriate only when precision bounds and rounding rules are guaranteed.

## 13. Why Do Algebraic Laws Enable Chunking and Parallel Processing?

Given a dataset partitioned into contiguous blocks \(X\), \(Y\), \(Z\), under a monoid operation:

\[
\operatorname{fold}(X \mathbin{+\!\!+}Y)
=\operatorname{fold}(X)\oplus\operatorname{fold}(Y).
\]

This is the basis for merging local results:

~~~ts
const batches: readonly (readonly bigint[])[] = [
  [1n, 2n],
  [3n, 4n],
  [5n, 6n]
];

const partialSums = batches.map(batch =>
  foldMonoid(batch, bigIntSum)
);

const total = foldMonoid(partialSums, bigIntSum);
// 21n
~~~

However, distinguish:

1. **Associativity** permits changing **grouping** while preserving value results.
2. **Commutativity** is required to arbitrarily change the **order of groups**. String or list concatenation is associative yet non-commutative, so parallel merging must preserve the original order.
3. If the step function has **side effects**, execution count or execution order also affects logs, I/O, and state; mathematical laws on return values do not grant permission to rerun or split arbitrarily.
4. With floating-point `number`, addition is not strictly associative like integers; chunking algorithms can produce slight differences in results.
5. Parallel processing pays off when processing cost is large enough; on small lists, splitting and merging overhead can outweigh the benefit.

### Relation to Recursion and Laziness

A fold packages a pattern of **recursion over a data structure**: the result of the preceding part is combined with the subsequent part. With an associative operation, some algorithms also use *tree reduction* to reduce nesting depth. However, in a lazily evaluated language, an operation such as `&&` might not need to evaluate the rest once the outcome is known; replacing the entire chain by eagerly precomputing every element **loses early termination** and can turn a terminating computation into a non-terminating one if unneeded parts are infinite or divergent.

Therefore, **equality of results under algebraic laws** and **equivalence of evaluation strategy/cost** are two requirements that must be examined separately.

## 14. Where Functor and Monad Fit

In the functional programming module, the names **Functor**, **Monad**, and **Monoid** often appear nearby, yet they describe different structures:

| Concept | Focus | Example |
|---|---|---|
| Semigroup | Combine two values of the same kind associatively | Joining two strings |
| Monoid | Semigroup plus an identity element | Joining lists with `[]` |
| Functor | `map` transforms values inside a context while preserving the context's shape | `array.map(f)` |
| Monad | `flatMap`/`bind` chains contextual computations obeying specific laws | `Option`, `Result`, `Array` in suitable models |

A list can simultaneously participate in **multiple structures**: list concatenation forms a monoid; element mapping exemplifies functor; `flatMap` can express multi-result computation chains. Sharing a data type name does not mean the operations are the same.

There is a neat law when `f` is a pure function:

\[
\operatorname{map}(f, xs\mathbin{+\!\!+}ys)
=\operatorname{map}(f,xs)\mathbin{+\!\!+}\operatorname{map}(f,ys).
\]

That is, **map distributes over list concatenation** by value. This law explains many pipeline optimizations. However, when `f` writes logs, makes network calls, or mutates shared objects, one must re-evaluate evaluation order and side effects before transforming the program.

## 15. Verifying Laws with Examples and Property-Based Testing

To confirm that a `combine` can be used as a monoid, verify the three laws across values in the valid domain:

\[
\begin{aligned}
\operatorname{combine}(\operatorname{combine}(a,b),c)
&=\operatorname{combine}(a,\operatorname{combine}(b,c)),\\
\operatorname{combine}(e,a)&=a,\\
\operatorname{combine}(a,e)&=a.
\end{aligned}
\]

Concrete tests help expose bugs, yet are not a proof for **all** values in an infinite domain. For simple types, one can exhaustively test finite domains; for large domains, *property-based testing* generates many cases and shrinks counterexamples (*shrinking*).

### Example: Exhaustively Checking AND Laws on Booleans

~~~ts
const bools = [false, true] as const;

for (const a of bools) {
  for (const b of bools) {
    for (const c of bools) {
      const left = (a && b) && c;
      const right = a && (b && c);
      console.assert(left === right);
    }
  }

  console.assert((true && a) === a);
  console.assert((a && true) === a);
}
~~~

Separating both sides into variables avoids operator-precedence mistakes and makes the checked expressions clear in code.

### Example: Testing String Concatenation Laws

~~~ts
const samples = ["", "A", "B", "AB", "x y"];

for (const a of samples) {
  for (const b of samples) {
    for (const c of samples) {
      const left = (a + b) + c;
      const right = a + (b + c);
      console.assert(left === right);
    }
  }
  console.assert(("" + a) === a);
  console.assert((a + "") === a);
}
~~~

For lists, compare **element contents by value** rather than array reference identity:

~~~ts
const a = [1], b = [2, 3], c = [4];
const left = a.concat(b).concat(c);
const right = a.concat(b.concat(c));

console.assert(
  JSON.stringify(left) === JSON.stringify(right)
);
~~~

`JSON.stringify` works here only because the arrays contain simple numbers and have no special structures. For complex structures, use deep comparison matching the desired semantics; two objects with identical contents but distinct references can still be **equivalent** under the design's laws.

### Distinguishing Law Tests from Behavioral Tests

If a callback has side effects, also test call order, call count, and external state. A test suite that checks only return values can miss effect differences. Algebraic laws are most safely applied to **pure functions**, immutable data, and well-defined combining operations.

## 16. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| "Associativity means order can be swapped" | Associativity allows regrouping parentheses; commutativity allows swapping order |
| "Every addition in a program is associative" | For floating-point numbers, rounding can break exact associativity |
| "The identity element of AND is `false`" | AND has identity `true`; OR has identity `false` |
| "A Monoid must be commutative" | A Monoid only requires closure, associativity, and an identity element |
| "Array concatenation can reorder chunks arbitrarily" | List concatenation is not commutative; element order must be preserved |
| "Using `push` is completely equivalent to immutable concatenation" | `push` mutates the object and can affect shared references |
| "Since \(p\land q=q\land p\), swapping two check calls is always safe" | Short-circuiting and side effects can alter execution order and call counts |
| "`&&` in JavaScript always returns a Boolean" | The operator can directly return the value of one of its operands |
| "Having `empty` and `combine` guarantees a monoid" | API types do not prove laws; the operations must be verified |
| "The average of averages equals the overall average" | Only true under special conditions, such as equal group weights; usually one must track sum and count |

## 17. Applied Exercises

**Exercise 1 — Classify operations.** For each operation below, determine associativity, identity element (if any), and commutativity on the stated domain: integer addition, integer multiplication, integer subtraction, string concatenation, list concatenation, and Boolean AND.

**Exercise 2 — Identity for fold.** Explain why `[].every(predicate)` returns `true` and `[].some(predicate)` returns `false`. If a system requires "no conditions means deny," how should you design it?

**Exercise 3 — Checking order.** Given segments `["Hello ", "world", "!"]`, if combined across multiple workers and then merged, can results be merged in whatever order workers finish? When does grouping still produce the same sentence?

**Exercise 4 — Imprecise data.** Evaluate `(1e16 + -1e16) + 1` and `1e16 + (-1e16 + 1)` in JavaScript. Why do they differ even though the real-number addition law states associativity?

**Exercise 5 — Combining predicates.** Build a rule allowing document access if `isEmployee` or `isManager`, **and** the user is not locked. Write it using `and`/`or`; explain which checks short-circuiting might skip.

**Exercise 6 — Proper aggregation.** Two groups have `(sum, count)` values `(100, 2)` and `(900, 9)`. Why does averaging `(50 + 100) / 2` not yield the overall average? Merge them properly using `(sum, count)`.

**Exercise 7 — Spotting a fake Monoid.** Someone defines `combine(a, b) = a - b`, `empty = 0`. Point out at least two violated laws with concrete counterexamples.

**Exercise 8 — Accumulating errors.** With two independent checks, when should you use Boolean AND and when should you concatenate error lists? Describe the impact of stopping at the first error on users and computational cost.

### Suggested Answers

1. Integer addition and multiplication: associative, commutative, identities `0` and `1` respectively. Subtraction: neither associative nor commutative, no two-sided identity. String/list concatenation: associative with identities `""`/`[]`, not commutative. AND: associative, commutative, identity `true`, idempotent.
2. For AND, the identity element is `true`; for OR, `false`. If missing rules must deny, check that the rule list is **non-empty** before calling `every`, or use a condition representation with an explicit default contract.
3. Worker completion order cannot be used arbitrarily because string concatenation is not commutative. Grouping can change, provided segments are still joined in their original order.
4. Results are `1` and `0` due to IEEE 754 rounding; mathematical real numbers and `number` do not obey identical exact laws.
5. `and(or(isEmployee, isManager), isAllowed)`, where `isAllowed = user => !user.locked`. When `isEmployee` is true, `isManager` may be skipped; when both role checks are false, `isAllowed` may be skipped.
6. The true average is \((100+900)/(2+9)=1000/11\approx90.91\), not `75`. Merge via componentwise addition and divide only at the end when `count > 0`.
7. `(10-4)-2=4` differs from `10-(4-2)=8`: not associative. `0-3=-3` differs from `3`: no left identity.
8. AND fits when only **true/false** is needed and short-circuiting is acceptable. Concatenating error lists fits when reporting **all independent errors**; it runs more checks and requires ensuring checks are pure or have well-managed side effects.

## 18. Checklist for Applying Laws in Software Design

1. **Specify the domain:** What set is the combining operation closed on? Are there exceptions such as `NaN`, `null`, overflow, or invalid inputs?
2. **Verify the laws:** Is the operation associative? Does it have a two-sided identity? Is it commutative or idempotent, and are those laws actually needed?
3. **Design the fold:** Is the initial value genuinely the identity element? Does empty-list behavior match business expectations?
4. **Data ownership:** Does combining mutate inputs or share a mutable accumulator across runs?
5. **Ordering:** Are elements or batches allowed to be reordered? With associativity alone, order must be preserved.
6. **Side effects:** Do predicates or fold steps log, do I/O, throw errors, or read the clock such that reordering changes behavior?
7. **Performance:** Are string/list concatenation costs, predicate re-evaluations, and batch splitting overhead acceptable?
8. **Verification:** Have associativity and identity laws been tested on representative data, counterexamples, and edge cases?

Examples from **numbers, strings, lists, and conditions** reveal a shared language for program design: identify the combining operation, understand the identity element, and use the same `fold` or function composition structure to process data. The strength of this approach lies in **laws that can be stated and tested**, as well as knowing **when mathematical laws alone cannot predict program behavior**: floating-point numbers, evaluation order, mutation, and side effects can all alter results or observable state.