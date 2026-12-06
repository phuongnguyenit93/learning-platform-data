# Domain restriction, function extension, and codomain changes

In the **Functions** chapter, this lesson presents three common operations on a function: restricting the domain, extending the function to a larger domain, and changing the codomain. These operations may keep the value assignment rule unchanged while altering the set of allowed inputs, the declared set of outputs, or properties such as injectivity, surjectivity, and bijectivity.

This lesson belongs to the `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS` module. The module builds mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics; at the same time, it develops skills in reasoning about correctness, analyzing algorithm growth, and modeling problems with mathematical notation and structures. A clear understanding of domain and codomain helps describe APIs, data types, transformations, and functions in programs accurately, while avoiding wrong conclusions about invertibility or the range of results.

After this lesson, learners can:

- Distinguish the domain, codomain, and image/range of a function.
- Define the restriction of a function to a subset of its domain.
- Explain when a function can be extended to a larger domain.
- Distinguish domain extension from enlarging or narrowing the codomain.
- Determine the impact of these operations on injectivity, surjectivity, and bijectivity.
- Recognize the condition for an inverse function to exist and how to modify domains to produce an inverse function.
- Apply these concepts to function specifications, APIs, and data transformations.

## 1. Domain, codomain, and image of a function

A function `f:A→B` assigns to each element `x` in set `A` exactly one element `f(x)` in set `B`.

Three sets to distinguish:

- **Domain** `A`: the set of allowed inputs that can be passed into the function.
- **Codomain** `B`: the target set declared in the function definition; every output value must belong to this set.
- **Image of the function** (*image* or *range*) `f(A)`: the set of values actually produced by the function.

The image is defined by:

\[
f(A)=\{f(x)\mid x\in A\}\subseteq B.
\]

The image is always a subset of the codomain, though not necessarily equal to the codomain. A function is called **surjective** if `f(A)=B`.

For example, consider:

\[
f:\mathbb R\to\mathbb R,\qquad f(x)=x^2.
\]

The domain is `ℝ`, the declared codomain is `ℝ`, but the image is only:

\[
f(\mathbb R)=[0,+\infty).
\]

Therefore this function is not surjective from `ℝ` to `ℝ`, because no negative real number is the square of a real number.

If we define the same rule via:

\[
g:\mathbb R\to[0,+\infty),\qquad g(x)=x^2,
\]

then the image is still `[0,+∞)`, yet now the image equals the codomain. Hence `g` is surjective. The two definitions have the same domain and assignment rule, but different codomains and thus differ in surjectivity.

## 2. Restricting a function to a subset of its domain

Given a function `f:A→B` and a subset `S⊆A`, the **restriction of `f` to `S`** is the function having the same assignment rule but accepting only inputs in `S`:

\[
f|_S:S\to B,
\qquad
f|_S(x)=f(x)\quad(x\in S).
\]

The notation `f|S` is read as "f restricted to S". The graph of the restricted function is the part of the original graph consisting only of pairs whose first component belongs to `S`:

\[
Graph(f|_S)=\{(x,f(x))\in Graph(f)\mid x\in S\}.
\]

The image of the restricted function is:

\[
(f|_S)(S)=f(S)=\{f(x)\mid x\in S\}.
\]

Since `S⊆A`, we have `f(S)⊆f(A)⊆B`. When narrowing the domain, the number of allowed inputs decreases or stays the same; the image may shrink or stay the same, but cannot contain values outside the original image.

### Example: restricting the squaring function

With `f:ℝ→ℝ`, `f(x)=x²`, consider the subset `S=[0,+∞)`. The restricted function is:

\[
f|_S:[0,+\infty)\to\mathbb R,
\qquad f|_S(x)=x^2.
\]

The assignment rule does not change; only the input domain is narrowed. On the new domain, the function becomes injective: if `x,y≥0` and `x²=y²`, then `(x-y)(x+y)=0`. Since `x+y≥0`, the equality implies `x=y` (if `x+y=0` then `x=y=0`; otherwise `x-y=0`).

If we also change the codomain to `[0,+∞)`, we get:

\[
h:[0,+\infty)\to[0,+\infty),\qquad h(x)=x^2.
\]

The function `h` is both injective and surjective, and is therefore bijective. Changing the codomain will be analyzed separately in the subsequent sections.

## 3. Effect of domain restriction on function properties

Suppose `f:A→B` and `S⊆A`.

### 3.1. Injectivity

If `f` is injective on `A`, then the restricted function `f|S` is also injective on `S`. Indeed, if `x,y∈S` and `f|S(x)=f|S(y)`, then `f(x)=f(y)`. Because `f` is injective on `A`, it follows that `x=y`.

The converse does not always hold: a function that is not injective on the whole domain can become injective when restricting the domain to eliminate inputs that cause output collisions.

For example, `x²` on `ℝ` is not injective because `f(1)=f(-1)=1`. When restricting the domain to `[0,+∞)`, the function becomes injective.

### 3.2. Surjectivity

If `f:A→B` is surjective, the restricted function `f|S:S→B` is not necessarily still surjective. It is surjective only when:

\[
f(S)=B.
\]

For example, the function `f:ℝ→[0,+∞)`, `f(x)=x²` is surjective. If we restrict the domain to `S=[1,+∞)`, the new image is `[1,+∞)`, so the restricted function is no longer surjective onto `[0,+∞)` because values in `[0,1)` are not produced.

If at the same time we change the codomain to the image `f(S)`, the restricted function:

\[
f|_S:S\to f(S)
\]

is always surjective by the definition of the image. This function may still fail to be injective.

### 3.3. Bijectivity

Domain restriction preserves injectivity if the original function is injective, but may lose surjectivity onto the old codomain. Therefore, a bijective function after domain restriction does not automatically remain bijective if the same codomain is kept.

However, if we choose the new codomain equal to the image `f(S)`, then `f|S:S→f(S)` is surjective. When the original function is injective, the restricted function is also injective; therefore:

\[
f\text{ is injective on }A
\quad\Rightarrow\quad
f|_S:S\to f(S)\text{ is bijective}.
\]

This is a common way to turn an injective function into a bijection between a subdomain and its corresponding image.

## 4. Extending a function to a larger domain

Given `f:A→B` and a set `C` containing `A`, i.e., `A⊆C`, a function `F:C→B` is called an **extension** of `f` if it preserves all values of `f` on the original domain:

\[
F|_A=f,
\]

equivalently:

\[
\forall x\in A,\quad F(x)=f(x).
\]

In other words, `F` is defined on all old inputs plus new inputs belonging to `C\A`. For old inputs, the result must not be changed.

A perspective through graphs:

\[
Graph(f)\subseteq Graph(F).
\]

Function extension differs from function restriction:

- Restriction: reduces the domain and keeps the old values on the remaining domain.
- Extension: enlarges the domain and keeps the old values on the original domain.

### Example: multiple ways to extend the same function

Let:

\[
f:[0,1]\to\mathbb R,\qquad f(x)=x.
\]

We can extend `f` to all of `ℝ` by:

\[
F_1:\mathbb R\to\mathbb R,\qquad F_1(x)=x.
\]

Another extension is:

\[
F_2(x)=
\begin{cases}
0,&x<0,\\
x,&0\le x\le1,\\
1,&x>1.
\end{cases}
\]

Both `F₁` and `F₂` agree with `f` on `[0,1]`, so both are extensions of `f`. They differ on inputs outside the original domain. Both are also continuous on `ℝ`, yet in general there is no reason for a function to have only a single unique extension.

If no additional conditions are imposed, we can choose arbitrary values in `B` for each new element of `C\A`. When `B` is nonempty, at least one extension can always be created by choosing a fixed value `b₀∈B` for every new input. If the extension is required to be continuous, differentiable, linear, or preserve some structure, existence and uniqueness will depend on the additional conditions.

## 5. Extensions may not be unique

An original function does not necessarily determine values outside its domain. Therefore, there can be many different functions extending the same given function.

The example in the previous section shows that `F₁` and `F₂` are two different continuous extensions of the same function on `[0,1]`. This shows that even the continuity condition is not enough to guarantee uniqueness in that example.

When a problem asks to prove a unique extension, two parts must be proved:

1. There exists at least one function `F` on the larger domain satisfying the extension condition.
2. If `F` and `G` are both extensions satisfying the additional conditions, then `F=G` across the entire new domain.

Additional conditions may be a functional equation, linearity, continuity together with boundary values, or a recursive rule. One must not infer uniqueness solely from the condition `F|A=f`, because this condition only fixes values on `A`.

## 6. Gluing functions into a common extension

Two functions defined on different domains can be combined. Let `f:A→B` and `g:C→B`. If they agree on the intersection:

\[
\forall x\in A\cap C,\quad f(x)=g(x),
\]

then we can define the function `h:A∪C→B` by:

\[
h(x)=
\begin{cases}
f(x),&x\in A,\\
g(x),&x\in C.
\end{cases}
\]

The agreement condition on `A∩C` ensures that an input belonging to both domains is not assigned two different results. The function `h` then extends both `f` and `g`.

If there exists `x∈A∩C` such that `f(x)≠g(x)`, the glued formula above does not define a function because the same input has two required values. This is an important check when merging lookup tables, configurations, or partial functions.

## 7. Changing the codomain without changing the assignment rule

Suppose `f:A→B` and set:

\[
I=f(A)=\{f(x)\mid x\in A\}.
\]

Since `I⊆B`, we can view the same assignment rule as a function:

\[
f':A\to I,\qquad f'(x)=f(x).
\]

The new function has the same domain and the same value for each input, but the codomain is narrowed from `B` down to exactly the image `I`. By definition, `f'` is always surjective onto `I`.

This operation is often called **corestriction** (narrowing the codomain). It differs from domain restriction: corestriction keeps the inputs and actual values unchanged, changing only the declared target set.

### Example: squaring with the image as codomain

With:

\[
f:\mathbb R\to\mathbb R,\qquad f(x)=x^2,
\]

the image is `[0,+∞)`. We can corestrict it to:

\[
f':\mathbb R\to[0,+\infty),\qquad f'(x)=x^2.
\]

The rule and all numerical results are identical. The difference is that the new codomain consists only of values that can actually occur; therefore the new function is surjective.

## 8. Enlarging the codomain

If `f:A→B` and `C` is a set containing `B`, we can view `f` as a function:

\[
\widetilde f:A\to C,\qquad \widetilde f(x)=f(x).
\]

Since `f(A)⊆B⊆C`, every output value still belongs to the new codomain. This is **enlargement of the codomain**. The assignment rule and the image do not change, yet the new codomain may contain additional values that are never produced by the function.

For example, the identity function:

\[
id:\{1,2\}\to\{1,2\},\qquad id(x)=x
\]

is bijective. If we view that same rule as the function:

\[
g:\{1,2\}\to\{1,2,3\},\qquad g(x)=x,
\]

then `g` is still injective, but not surjective because `3` does not belong to the image. Hence `g` is not bijective.

In general, if we only enlarge the codomain while keeping the domain and assignment rule unchanged:

- Injectivity does not change.
- The image does not change.
- Surjectivity may be lost because the new codomain has extra elements outside the image.
- Bijectivity may be lost if surjectivity no longer holds.

## 9. Narrowing the codomain: validity conditions and effects

One cannot arbitrarily replace `B` with a smaller set. For the same assignment rule to define a function `f':A→C`, the mandatory condition is:

\[
f(A)\subseteq C.
\]

If there is an input `x∈A` such that `f(x)∉C`, then the output of that input does not belong to the new target set; the definition `A→C` is invalid.

When the condition is satisfied:

- Injectivity does not change because the input domain and the value for each input remain unchanged.
- Surjectivity holds if and only if `f(A)=C`.
- If `C=f(A)`, the new function is surjective by definition.

For example, with `f:ℝ→ℝ`, `f(x)=x²`, we cannot change the codomain to `(-∞,0]` because `f(1)=1` does not belong to the new target set. However, we can change it to `[0,+∞)` because every real square belongs to that set.

Note that `C` does not have to be a subset of `B` in the set-theoretic sense in every situation; the core condition is `f(A)⊆C` and that the output values are viewed as elements of set `C`. In typical presentations, we choose `C⊆B` to narrow the codomain inside the original target set.

## 10. Combined effects on injectivity, surjectivity, and bijectivity

The following table summarizes the effect of each operation. "May change" means the property is not guaranteed to be preserved in all cases.

| Operation | Injectivity | Surjectivity | Image |
|---|---|---|---|
| Restrict domain `A` to `S⊆A`, keep codomain `B` | If originally injective, remains injective; may become injective | May be lost; holds when `f(S)=B` | Becomes `f(S)`, a subset of `f(A)` |
| Extend domain from `A` to `C⊇A` | If originally injective, may be lost if new inputs cause collisions | If originally surjective, remains surjective; if not, may become surjective | Contains the old image and may be larger |
| Narrow codomain to `C` with `f(A)⊆C` | Unchanged | Holds when `f(A)=C` | Unchanged |
| Enlarge codomain to `C` containing old codomain | Unchanged | May be lost if `C` is larger than the image | Unchanged |

Extending the domain can break injectivity. For example, the function `f:[0,+∞)→[0,+∞)`, `f(x)=x²` is injective. If we extend the domain to `ℝ` while still using codomain `[0,+∞)`, the two inputs `1` and `-1` both give result `1`, so the new function is no longer injective.

Extending the domain can enlarge the image and can make a function surjective onto the chosen codomain, but one must not assume that always happens. One must compute the new image or prove it directly.

## 11. Inverse functions and choosing suitable domains

A function `f:A→B` has a two-sided inverse `f⁻¹:B→A` if and only if `f` is bijective. If the function is not injective, an output may correspond to multiple inputs, so a unique inverse value cannot be determined. If the function is not surjective, there are elements in the codomain that are not the output of any input, so the inverse function cannot be defined on all of `B`.

Sometimes we can restrict the domain and change the codomain to create a bijective function.

Example:

\[
f:\mathbb R\to[0,+\infty),\qquad f(x)=x^2
\]

is not injective. Restrict the domain to `[0,+∞)`:

\[
h:[0,+\infty)\to[0,+\infty),\qquad h(x)=x^2.
\]

The function `h` is bijective. Its inverse is the principal square root:

\[
h^{-1}(y)=\sqrt y,\qquad y\ge0.
\]

The choice of the new domain reflects the decision that we are considering only non-negative roots. If the problem requires both negative and positive roots, this single-valued inverse function cannot be used to represent all solutions of squaring.

## 12. Examples in computer science

### 12.1. Domain restriction of a data processing function

Suppose a `parse` function is described on the set of all strings:

```text
parse : String -> Result
```

However, a component only accepts strings that have been validated against a specific format. Let `ValidInput ⊆ String` be the set of valid strings. Then we can restrict the function to `ValidInput`:

```text
parseValid : ValidInput -> Result
parseValid(x) = parse(x)
```

Domain restriction clarifies the contract that the component only accepts valid inputs. This does not automatically prove the function handles them correctly; it only changes the permitted input domain and can eliminate input cases that do not need handling inside that component.

### 12.2. Changing the codomain in an API

An API may declare:

```text
getStatus : Request -> Status
```

If the set `Status` contains many theoretical statuses while the function only returns three specific statuses, the actual image can be modeled as `ReturnedStatus ⊆ Status`. When narrowing the codomain to `ReturnedStatus`, the function becomes surjective by definition if all three statuses can actually be returned.

Conversely, if the codomain is enlarged to add a new status that the function never returns, the function will not be surjective. This can matter when a client assumes every value in the codomain can occur.

### 12.3. Extending functions across versions

An initial version of a converter may accept an input format set `A`. A later version supports additional new formats, forming a domain `C` with `A⊆C`. For the later version to be a compatible extension of the older version, it must preserve the results on all old inputs:

\[
\forall x\in A,\quad F_{new}(x)=F_{old}(x).
\]

If old outputs are changed, the new version is no longer an extension under this definition, even though it may still satisfy a new specification. The condition of preserving behavior on the old domain is a formal way to express backward compatibility.

## 13. Common mistakes

| Mistake | Why is it wrong or insufficient? | How to fix |
|---|---|---|
| Confusing codomain with image | The codomain may contain values that never appear | Write `B` and `f(A)` separately |
| Restricting the domain but forgetting to update the domain in the function notation | Can mislead readers about the allowed input set | Write `f|S:S→B` |
| Extending the domain while changing values on the old domain | No longer satisfies the definition of an extension | Check `F|A=f` |
| Assuming a function extension is always unique | Values outside the old domain can be chosen in multiple ways | State additional conditions and prove uniqueness if needed |
| Narrowing the codomain without checking the image | There may be outputs outside the new target set | Prove `f(A)⊆C` first |
| Assuming changing the codomain does not affect surjectivity | Surjectivity depends on the codomain | Check `f(A)=B` with the new codomain |
| Assuming domain restriction always preserves surjectivity | The image may lose some values | Compute the image `f(S)` |
| Creating an inverse function when the function is not yet bijective | There may be no unique input or the codomain may not be covered | Check injectivity and surjectivity, or adjust domains appropriately |

## 14. Procedure for analyzing an operation on a function

When a problem asks to restrict, extend, or change the codomain of a function, perform:

1. **Write the original definition:** record the full `f:A→B` and rule `f(x)`.
2. **Identify the operation:** does the input set change, does the codomain change, or both?
3. **Check validity conditions:** for a new codomain `C`, we must have `f(A)⊆C`; for a domain extension `A⊆D`, exactly one value in the codomain must be assigned to every new element.
4. **Write the new function:** record the domain, codomain, and assignment rule clearly.
5. **Compute the image:** determine the actual result set of the new function.
6. **Check properties:** re-evaluate injectivity, surjectivity, bijectivity, and invertibility.
7. **Check behavior on the old domain:** if calling it an extension, confirm all old values are preserved.

Before concluding, ask yourself:

- Which inputs are allowed to be passed into the function after the operation?
- Do all output values belong to the new codomain?
- Did the image change, and if not, why?
- Which domain does injectivity depend on?
- Which codomain is surjectivity being evaluated against?
- If a unique extension is required, what condition determines the new values?

## 15. Takeaways

- The domain is the input set; the codomain is the declared target set; the image is the set of values actually produced.
- Restricting a function `f:A→B` to `S⊆A` creates a function `f|S:S→B` with the same values on the remaining inputs.
- Extending a function to a larger domain must preserve values on the old domain; the new values may not be unique.
- Changing the codomain to `C` is valid when the image lies within `C`; choosing `C=f(A)` makes the function surjective.
- Enlarging the codomain does not change the image or injectivity, but may lose surjectivity.
- Restricting the domain can turn a non-injective function into an injective one, but may lose surjectivity onto the old codomain.
- A function has a two-sided inverse if and only if it is bijective; sometimes a bijection can be created by choosing suitable domains and codomains.
