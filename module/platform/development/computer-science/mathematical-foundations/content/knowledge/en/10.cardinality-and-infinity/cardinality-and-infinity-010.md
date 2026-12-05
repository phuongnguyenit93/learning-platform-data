# Limits of encoding objects as finite strings

In the **Cardinality and Infinity** chapter, this lesson analyzes the mathematical limits of representing objects using finite strings of symbols. A computer stores programs, data, and descriptions using finite-length strings over a finite alphabet. That creates an important limitation: there are only countably many finite strings, whereas there are uncountable sets of objects, such as the set of real numbers. Therefore, it is impossible to assign an exact and distinct finite code to every object belonging to an uncountable set.

This lesson belongs to the `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS` module. The module builds mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics; at the same time, it trains the ability to reason about correctness, analyze algorithm growth, and model problems using mathematical notation and structures. Results on cardinality help understand the limits of data representation, finite programs, computable numbers, finite precision, and the difference between describing an object and approximating that object.

After this lesson, learners can:

- Model an encoder as a function from a set of objects to a set of finite strings.
- Prove that the set of all finite strings over a finite alphabet is countable.
- Distinguish finite sets, countable sets, and uncountable sets.
- Explain why it is impossible to injectively encode every real number using finite strings over a finite alphabet.
- Use Cantor's diagonal argument to prove that certain sets of infinite strings or sets of real numbers are uncountable.
- Distinguish finite descriptions, object-generating programs, exact representations, and approximate representations.
- Understand why there are only countably many finite programs and computable real numbers, even though the set of real numbers is uncountable.
- Recognize these limits when designing data formats, algorithms, and numerical systems.

## 1. Objects, codes, and decoding

Suppose `X` is the set of objects to be represented, and `Σ` is a finite alphabet, such as:

\[
\Sigma=\{0,1\}
\]

or a chosen set of ASCII characters. The notation `Σ*` denotes the set of all finite strings over `Σ`, including the empty string `ε`.

An exact encoder can be modeled by a function:

\[
enc:X\to\Sigma^*.
\]

If the object needs to be recovered exactly from the code, two different objects must have different codes:

\[
enc(x)=enc(y)\Rightarrow x=y.
\]

That is the **injectivity** condition. If `enc` is not injective, there are two different objects with the same code; looking only at the code will not uniquely determine the original object.

We can also model the decoder by a function:

\[
dec:\Sigma^*\rightharpoonup X,
\]

where the partial arrow notation indicates that not every string needs to be a valid code. For every encoded object, we need:

\[
dec(enc(x))=x.
\]

This condition also forces `enc` to be injective: if `enc(x)=enc(y)`, applying `dec` to both sides gives `x=y`.

If a string only describes an object approximately, or multiple objects are treated as the same result, we are considering a lossy representation or an equivalence relation on objects. In that case, one cannot assume the code is an exact encoding of each individual object.

## 2. The set of finite strings is countable

A set is called **countable** if it is finite or can be listed as a finite or countably infinite sequence. A countably infinite set can have its elements placed in one-to-one correspondence with the natural numbers `0,1,2,...`.

Suppose the alphabet `Σ` has `k` symbols, with `1≤k<∞`. Consider strings by length:

\[
\Sigma^*=\bigcup_{n=0}^{\infty}\Sigma^n.
\]

Here `Σ⁰={ε}` has only one empty string. For each length `n`, the number of strings is:

\[
|\Sigma^n|=k^n.
\]

Since `k` is finite, each set `Σⁿ` is finite. The set `Σ*` is a countable union of finite sets, so `Σ*` is countable.

We can visualize the enumeration as follows:

1. List the empty string `ε`.
2. List all strings of length 1.
3. List all strings of length 2.
4. Continue with lengths 3, 4, and upward.

Within each length, choose a fixed order, such as lexicographical order. Each finite string will appear in a specific length group and at a finite position within that group. Therefore, we can number all strings using natural numbers.

### Example with the binary alphabet

With `Σ={0,1}`, the first strings by length are:

| Length | Strings |
|---:|---|
| 0 | `ε` |
| 1 | `0`, `1` |
| 2 | `00`, `01`, `10`, `11` |
| 3 | `000`, `001`, `010`, `011`, `100`, `101`, `110`, `111` |

At length `n`, there are `2ⁿ` strings. The total number of strings is:

\[
1+2+2^2+2^3+\cdots
\]

This sum is not finite, yet the strings can still be enumerated by length. Therefore `{0,1}*` is countably infinite, not uncountable.

The result holds not only for the binary alphabet. Every finite, non-empty alphabet produces a countable set of finite strings. Even if the alphabet is countably infinite, `Σ*` remains countable: for each finite length `n`, the Cartesian product `Σⁿ` is countable and a countable union of countable sets remains countable.

## 3. Bounded code length and the number of possible codes

The set of all finite strings is countably infinite because length is unbounded. If we impose a maximum length bound `L`, the number of possible codes becomes finite.

With an alphabet of `k` symbols, the number of strings of exact length `L` is:

\[
k^L.
\]

The number of strings of length at most `L` is:

\[
\sum_{i=0}^{L}k^i=
\begin{cases}
\dfrac{k^{L+1}-1}{k-1},&k>1,\\
L+1,&k=1.
\end{cases}
\]

For binary codes of exact length 8 bits, there are only `2⁸=256` codes. If lengths from 0 to 8 bits are allowed, there are:

\[
1+2+4+\cdots+256=511
\]

distinct codes.

By the Dirichlet principle (pigeonhole principle), if we need to injectively encode `N` different objects using binary strings of exact length `L`, a necessary condition is:

\[
N\le2^L.
\]

Therefore:

\[
L\ge\lceil\log_2N\rceil.
\]

This is the lower bound for fixed-length codes. For variable-length codes of length at most `L`, the number of available codes is larger because there are multiple lengths; then the sum `1+2+...+2^L` must be used to count the possibilities. Either way, if the finite object set is larger than the number of possible codes, then at least two objects must share a code.

## 4. Corollary: only countably many objects have finite codes

Since `Σ*` is countable, if there exists an injective encoding:

\[
enc:X\hookrightarrow\Sigma^*,
\]

then `X` must be finite or countably infinite. There cannot be an injection from an uncountable set into a countable set.

We can state this from the decoding direction: if a fixed decoder accepts finite strings and each valid string determines only one object, then the set of objects the decoder can produce is the image of a subset of `Σ*`. The image of a countable set remains countable. Therefore, a fixed decoder cannot produce every element of an uncountable set.

This conclusion does not depend on how long or complex codes are. Allowing arbitrarily long codes while still requiring each code to be a finite string only creates more codes within a countable set. No choice of finite lengths turns the set of finite strings into an uncountable set.

## 5. The set of real numbers is uncountable

The set of real numbers `ℝ` is uncountable. We prove that a subset of it, the interval `(0,1)`, is already uncountable using Cantor's diagonal argument.

Suppose to the contrary that every real number in `(0,1)` can be listed as a sequence:

\[
x_1,x_2,x_3,\ldots
\]

Write each number in a decimal expansion that does not end with infinitely many 9s. We can represent:

\[
x_i=0.d_{i1}d_{i2}d_{i3}\ldots
\]

where `dᵢⱼ` is the decimal digit at position `j` of the `i`-th number.

Construct a new number:

\[
y=0.c_1c_2c_3\ldots
\]

with:

\[
c_i=
\begin{cases}
1,&d_{ii}\ne1,\\
2,&d_{ii}=1.
\end{cases}
\]

Each digit `cᵢ` is only 1 or 2, so `y` is a real number in `(0,1)` and its expansion has no issue of ending with infinitely many 9s.

For every `i`, the `i`-th digit of `y` differs from the `i`-th digit of `xᵢ`. Therefore `y≠xᵢ` for all `i`. The number `y` belongs to `(0,1)` yet does not appear in the list, contradicting the assumption that the list contains every number in the interval.

Hence `(0,1)` and therefore `ℝ` is uncountable.

## 6. Impossible to exactly encode every real number with finite strings

Suppose there is an injective encoder from the set of real numbers into finite binary strings:

\[
enc:\mathbb R\to\{0,1\}^*.
\]

Since `{0,1}*` is countable, injectivity would force `ℝ` to be countable. Yet we proved `ℝ` is uncountable. This is a contradiction.

Thus:

\[
\boxed{\text{There does not exist an injective encoding }
\mathbb R\to\{0,1\}^*.}
\]

In words, one cannot assign a finite bit string to each real number such that every real number has its own code and the number can be recovered exactly from the code.

This still holds if another finite alphabet is used, such as decimal digits, Unicode characters, or a finite symbol set. Changing the finite alphabet only changes the representation, not the cardinality of the set of all finite strings.

### Why are finite decimal representations not enough?

Terminating decimals like `0.5`, `2.75` can be written as finite strings. Any rational number can also be represented by a pair of finite integers, such as `p/q` with `q≠0`.

But many real numbers have non-repeating infinite decimal expansions, such as `√2` and `π`. Their complete expansion requires infinitely many digits. A finite string cannot contain that entire expansion written out digit by digit directly.

This does not mean `√2` or `π` cannot have a finite description. We can describe `√2` as the unique positive root of the equation `x²=2`, or describe `π` by a mathematical definition or an approximation-computing program. These are descriptions that generate or specify the object, not a finite decimal expansion listing all of its digits.

## 7. A finite description does not mean every object is describable

An object with an infinite structure can still be specified by a finite description. Example:

- `√2` is specified by the equation `x²=2` together with the condition `x>0`.
- The sequence `1,1,1,...` is described by the rule “every element equals 1.”
- The set of even numbers is described by `{2n | n∈ℤ}`.
- A program can generate infinitely many elements according to a finite rule.

These examples do not contradict the cardinality limit. The set of all finite descriptions is still only countable. They only show that some infinite objects belonging to the object set can be finitely described.

For a fixed decoder, each valid finite string must determine an object or a result according to the defined rule. Since there are only countably many strings, only countably many objects can be described in that way. In an uncountable set, there must be objects that have no finite description in the encoding language under consideration.

## 8. Finite programs and computable numbers

An ordinary computer program is a finite string of symbols in a programming language. With a finite or countable alphabet, the set of all finite programs is countable.

Each program can compute a function, generate a sequence, or specify a real number according to a concrete computational convention. Because there are only countably many programs, there are only countably many objects specified by such programs.

A **computable real number** is usually understood as a real number for which a finite algorithm exists that can produce rational approximations with arbitrarily small error, when supplied with the required precision. Since each algorithm is a finite string, the set of computable real numbers is countable.

Meanwhile, the set of real numbers is uncountable. Because a countable set cannot contain an entire uncountable set, there exist uncountably infinitely many real numbers that are uncomputable under this model of computation.

That does not tell us whether any specific given real number is computable or not. It is a result about cardinality: the quantity of uncomputable real numbers is vastly larger than the quantity of real numbers that can be specified by finite programs.

## 9. Rational, algebraic sets, and objects with finite descriptions

Not every important number set is uncountable. Some infinite sets can be encoded by finite strings because they are countable.

### 9.1. Natural numbers, integers, and rational numbers

The sets `ℕ` and `ℤ` are countable. The set of rational numbers `ℚ` is also countable because each rational number can be represented by a pair of integers `(p,q)` with `q≠0`, and the pairs can then be listed in a suitable order.

Many pairs represent the same rational number, such as `1/2=2/4`. We can choose the reduced form with a positive denominator to get a unique canonical representation. Even without normalization, the set of integer pairs remains countable so the set of rational values is countable.

### 9.2. Algebraic numbers

A real number is called **algebraic** if it is a root of a nonzero polynomial with integer coefficients. There are countably many polynomials with finite integer coefficients, because each polynomial is described by a finite sequence of integers. Each nonzero polynomial has only finitely many complex roots. A countable union of finite root sets is countable.

Therefore the set of algebraic numbers is countable. Numbers like `√2` are algebraic and have a finite description via the polynomial `x²-2=0` together with an appropriate root-selection condition.

### 9.3. Transcendental numbers

A real number that is not algebraic is called a transcendental number. Since algebraic numbers are countable while `ℝ` is uncountable, the set of transcendental numbers is uncountable. This shows that the majority of real numbers in the sense of cardinality are transcendental, even though many familiar constants have short descriptions.

## 10. Infinite strings differ from finite strings

An important point is:

- The set of all **finite** strings over a finite alphabet is countable.
- The set of all **infinite** strings over an alphabet with at least two symbols is uncountable.

With the binary alphabet, the set of infinite strings is:

\[
\{0,1\}^{\mathbb N}.
\]

Each element is an infinite sequence `b₀b₁b₂...`. We prove this set is uncountable using Cantor's diagonalization.

Suppose the infinite strings can be listed:

\[
s_0,s_1,s_2,\ldots
\]

where `sᵢ` has `j`-th symbol `sᵢ(j)`. Construct the string `t` by:

\[
t(i)=1-s_i(i).
\]

The string `t` differs from `sᵢ` at position `i` for every `i`. Thus `t` is not in the list, a contradiction. Hence the set of infinite binary strings is uncountable.

A real number can be associated with an infinite digit string. But if we want to store all digits exactly, we need an infinite object or a finite rule determining the digits. Storing only finitely many digits stores an approximation, not the entire infinite string.

## 11. Describing, generating, storing, and approximating

When saying an object is “encoded,” one must specify the exact goal:

| Goal | Meaning | Example |
|---|---|---|
| Direct storage | Record the entire representation in a finite string | Integer `12345` |
| Rule-based description | A finite string specifies a rule defining the object | “Positive root of `x²=2`” |
| On-demand generation | A finite program produces parts of the object when needed | A program generating prime numbers |
| Approximation | Store an approximate value within a specified error or precision | `π ≈ 3.14159` |
| External reference | The string is a key to retrieve data elsewhere | URI, database ID |

These goals are not equivalent. A program that generates the digits of `π` does not store all digits of `π`; it stores a rule allowing more digits to be computed. A finite decimal close to `π` is an approximation, not equal to `π` exactly. A database ID only identifies an object when combined with the database and lookup rules.

If an external reference is used, the complete information to identify the object includes both the code and the external environment. One cannot attribute all of that information to the ID string alone.

## 12. Limits of finite precision in computers

A computer stores a finite amount of bits in each finite memory region. A fixed-length floating-point format can only represent finitely many bit patterns, so there are only finitely many distinct values in that format.

For example, a format with `b` total bits has at most `2ᵇ` bit patterns. Some patterns may be reserved for special values, yet the total number of representations remains finite. Meanwhile, the set of real numbers in any interval of positive length is uncountable. Consequently, floating-point numbers are only a finite subset of the possible values in the mathematical model.

Consequences:

- It is impossible to represent every real number exactly using a fixed-length number format.
- Floating-point operations can round, overflow, or lose precision.
- Increasing the number of bits increases the number of representable values, yet for each finite length, the number of values remains finite.
- Arbitrary-precision representations can grow length on demand, yet each result stored at a given moment still uses a finite string; it does not produce exact finite codes for all real numbers.

This is a cardinality limitation, not merely a restriction of a specific hardware standard.

## 13. Limits when encoding all programs and data

Because the set of finite programs is countable, there cannot be a separate finite program for each arbitrary function over an uncountable domain if it is required that all functions be described exactly by programs.

The set of all functions from `ℕ` to `{0,1}` is equivalent to the set of all infinite binary strings. This set is uncountable, whereas the set of finite programs is countable. Therefore, there exist functions from natural numbers to bits that are not computed by any program in the chosen model.

This result does not say that every practical piece of data needs a separate program. Many objects can be described by the same program with finite parameters, or generated from input data. However, the entire set of descriptions remains within a countable set if all description components are finite strings over a countable alphabet.

## 14. Scope limits of the conclusion and cases to state clearly

The conclusion “cannot encode all objects using finite strings” must be understood within its proper scope.

**First, the object must be identified exactly.** If multiple objects are treated as equivalent or only an approximation is needed, we are encoding equivalence classes or approximate results, not each individual original object.

**Second, the decoder must be fixed.** If a string is interpreted based on a database, device, secret key, or external state, then that context is part of the decoding mechanism. A short code can reference large data, yet the code itself does not contain all the data.

**Third, the encoding language must have a finite or countable alphabet.** This is the condition for the set of finite strings to be countable. If each “symbol” were allowed to be an arbitrary element of an uncountable set, then a string of just one symbol could already encode uncountably many possibilities. But that is no longer the standard finite-symbol model of digital computers.

**Fourth, infinite strings are not finite strings.** An infinite bit stream can contain uncountable information, yet cannot be stored in its entirety inside a finite object. An algorithm can produce a stream over time; that only produces the specific stream determined by the algorithm's rule, and does not allow finite programs to produce all infinite streams.

## 15. Procedure for evaluating a claim about encoding

When encountering a claim that a type of object can be encoded using finite strings, check:

1. **Identify the object set:** are the objects integers, rational numbers, real numbers, programs, functions, or other structures?
2. **Identify the alphabet:** is the set of symbols used to form codes finite, countable, or uncountable?
3. **Identify the length:** do codes have fixed length, bounded length, or finite strings of arbitrary length?
4. **Identify the exactness requirement:** do we need exact object recovery, a rule description, an approximation, or only a reference to external data?
5. **Identify the decoding:** does each valid code determine a unique object according to a fixed rule?
6. **Compare cardinalities:** does the code set have sufficient cardinality to admit an injective mapping from the object set?
7. **State the limits:** if the whole set cannot be encoded, identify which subset can be encoded, such as rational, algebraic, or computable objects.

Before concluding, ask yourself:

- Is the set of strings under consideration countable?
- Is the set of objects to be encoded countable?
- Does the code recover the object exactly or only describe or approximate it?
- Is any external information being implicitly used?
- Are we considering finite strings or infinite strings?
- Is an example of an object with a short description being mistaken for a conclusion that every object has a short description?

## 16. Takeaways

- Over a non-empty finite alphabet, the set of all finite strings `Σ*` is countably infinite.
- If exact encoding requires recovering each object, the encoder must be injective.
- There is no injective mapping from an uncountable set into a countable set of finite strings.
- The set of real numbers and the set of infinite binary strings are uncountable; therefore all of them cannot be exactly encoded using finite strings.
- There are only countably many finite programs, computable real numbers, and objects with finite descriptions in a fixed language.
- An infinite object can still have a finite description, yet not every object in an uncountable set has such a description.
- Rule-based description, on-demand generation, external reference, and approximation are different goals from exact storage of the entire object.
- Finite length and finite precision impose limits on the number of representable values in a computer.