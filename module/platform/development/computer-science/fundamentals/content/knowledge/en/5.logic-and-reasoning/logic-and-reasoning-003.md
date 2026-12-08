# Implication, Equivalence, Necessary Conditions, and Sufficient Conditions

"If a student completes all required assignments, then the student is eligible for a certificate." Is this statement enough to conclude that someone who received a certificate **definitely** completed every required assignment? Is "having completed the assignments" a **necessary** condition, a **sufficient** condition, or both? If we check only the exam score and omit the other conditions, is the algorithm still correct?

Such questions appear in software specifications, designing `if` conditions, program testing, database queries, and proving algorithm correctness. **Propositional logic** provides symbols and rules to separate interpretations that are easily confused in natural language.

This lesson belongs to the **Logic and Reasoning** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**, a program that builds computer science foundations through computational thinking, information representation, logic, algorithms, data structures, and complexity; while connecting these concepts to how programs operate on operating systems, networks, databases, and real-world problems.

## 1. Learning Outcomes

After this lesson, you can:

1. Identify the **hypothesis (antecedent)** and **conclusion (consequent)** in an implication `P → Q`; construct and read the truth table for implication.
2. Distinguish the **converse**, **inverse**, and **contrapositive**, and recognize the logically equivalent pair.
3. Express **necessary condition**, **sufficient condition**, and **necessary and sufficient condition** accurately using the symbols `→` and `↔`.
4. Translate "if", "only if", and "if and only if" sentences into logical conditions to write and test programs.
5. Detect invalid reasoning such as **affirming the consequent** and **denying the antecedent**, using counterexamples to refute incorrect claims.
6. Understand the limits of two-valued logic when applied to systems with missing data, changing state, and concurrency.

## 2. Starting from Propositions and Truth Values

A **proposition** is a statement that can be evaluated as **true** (denoted `T`) or **false** (denoted `F`) in a specified context.

Examples:

- "8 is divisible by 4" is a **true** proposition.
- "7 is even" is a **false** proposition.
- "This registration is valid" can only be determined true/false after defining what "valid" means and knowing the registration state.
- "Save the data!" is an **imperative command**, not a two-valued logical proposition.

We commonly use letters `P`, `Q`, `R` to represent propositions. Basic operators include:

| Symbol | Name | Read as | Meaning |
| --- | --- | --- | --- |
| `¬P` | Negation (*NOT*) | Not P | Flips the true/false value of P. |
| `P ∧ Q` | Conjunction (*AND*) | P and Q | True when **both P and Q** are true. |
| `P ∨ Q` | Inclusive disjunction (*OR*) | P or Q | True when **at least one** of P and Q is true. |
| `P → Q` | Implication (*implication*) | If P then Q | False only when P is true and Q is false. |
| `P ↔ Q` | Biconditional (*biconditional*) | P if and only if Q | True when P and Q have the same truth value. |

In standard propositional logic, `∨` is **inclusive OR**, meaning the case where both are true still yields true. "Either this or that, but not both" is **exclusive OR** (XOR), a different operator.

For formulas with multiple operators, use parentheses to avoid precedence mistakes: `(P ∧ Q) → R` has a different meaning from `P ∧ (Q → R)`.

## 3. Implication `P → Q`: If P Then Q

An implication consists of two parts:

- `P`: **antecedent / hypothesis** (*antecedent*).
- `Q`: **consequent / conclusion committed when P is true** (*consequent*).

The statement `P → Q` states that **there is no situation where P is true yet Q is false**, within the scope under consideration. It does not assert that P actually occurs, nor does it assert that Q can only occur because of P.

### 3.1. Truth Table

| P | Q | `P → Q` | Explanation |
| --- | --- | --- | --- |
| True | True | **True** | The antecedent holds, and the consequent also holds. |
| True | False | **False** | The antecedent holds, yet the committed consequent is violated. |
| False | True | **True** | The antecedent does not occur; no violation of the implication. |
| False | False | **True** | The antecedent does not occur; no violation of the implication. |

Equivalently, we can write:

```text
P → Q  ≡  ¬P ∨ Q
¬(P → Q)  ≡  P ∧ ¬Q
```

From the second formula, a **counterexample** that makes `P → Q` false must simultaneously satisfy `P` and `¬Q`.

### 3.2. Why Is Implication Still True When P Is False?

Suppose the rule is: "If an integer is divisible by 4, then that number is even."

Let `P(n)` be "`n` is divisible by 4", and `Q(n)` be "`n` is even".

- `n = 8`: P is true and Q is true → implication is true.
- `n = 6`: P is false, Q is true → implication is still true.
- `n = 7`: P is false, Q is false → implication is still true.
- No integer is both divisible by 4 and odd, so the implication holds for **all** integers.

When P is false, propositional logic **provides no information about whether Q is true or false**; both cases are consistent with "if P then Q". This is called **vacuous truth**.

In everyday communication, "if" may carry additional meanings of time, causation, promise, or responsibility. Here, the symbol `→` expresses only a **truth-value condition**; it does not by itself state that P causes Q or that event P occurs before Q.

### 3.3. A Practical Case

"If a transaction has been confirmed as successful, the system must have a valid record of that transaction."

Let `S` = "transaction is confirmed as successful", `R` = "a valid record exists".

The guaranteed rule is `S → R`. A failed transaction does not make the rule false; the dangerous situation is **the system reporting success without having a record** (`S ∧ ¬R`).

This rule is part of a state specification. To guarantee it under network failures, process crashes, or concurrent transactions, the program also needs appropriate storage design and confirmation protocols.

## 4. Converse, Inverse, Contrapositive: Do Not Flip Direction Arbitrarily

From the original proposition `P → Q`, we get four common statements:

| Name | Symbol | How to Read |
| --- | --- | --- |
| Original proposition | `P → Q` | If P then Q. |
| **Converse** | `Q → P` | If Q then P. |
| **Inverse** | `¬P → ¬Q` | If not P then not Q. |
| **Contrapositive** | `¬Q → ¬P` | If not Q then not P. |

**Important rules:**

```text
P → Q  ≡  ¬Q → ¬P        (original is equivalent to contrapositive)
Q → P  ≡  ¬P → ¬Q        (converse is equivalent to inverse)
```

The symbol `≡` means **the two formulas always have the same truth value** under every assignment to P and Q.

### 4.1. An Example Refuting the Converse

Take the domain to be the integers, with:

- `P(n)`: "`n` is divisible by 4".
- `Q(n)`: "`n` is even".

Then:

| Statement | Content | True for all integers? |
| --- | --- | --- |
| `P → Q` | Divisible by 4 implies even. | **Yes**. |
| `Q → P` | Even implies divisible by 4. | **No**; `n = 2` is a counterexample. |
| `¬P → ¬Q` | Not divisible by 4 implies odd. | **No**; `n = 2` is a counterexample. |
| `¬Q → ¬P` | Odd implies not divisible by 4. | **Yes**. |

From `P → Q` we **cannot** conclude `Q → P`. Observing that Q is true does not prove that P occurred: Q may be true for another reason.

### 4.2. Comparison Truth Table

| P | Q | `P → Q` | `Q → P` | `¬P → ¬Q` | `¬Q → ¬P` |
| --- | --- | --- | --- | --- | --- |
| T | T | T | T | T | T |
| T | F | F | T | T | F |
| F | T | T | F | F | T |
| F | F | T | T | T | T |

The columns of the original and contrapositive are always identical; the columns of the converse and inverse are also always identical. This is a direct truth-table proof of the equivalences.

## 5. **Sufficient** Condition: What Guarantees What?

**P is a sufficient condition for Q** means: **whenever P is true, Q must be true**. Symbolically:

```text
P is sufficient for Q  ⇔  P → Q
```

For example, for an integer `n`:

- "`n` is divisible by 4" is a **sufficient condition** for "`n` is even".
- "`n` is even" is **not sufficient** to conclude "`n` is divisible by 4", because `n = 2` is even yet not divisible by 4.

A sufficient condition is not necessarily the only condition leading to the result. There may be many ways for Q to be true; P is simply one way sufficient to **guarantee** Q.

In systems, the phrase "meets sufficient conditions for approval" needs clarification: **one sufficient condition** or **the entire set of required conditions**? If the actual rule requires all three checks, passing a single check alone is not a sufficient condition.

## 6. **Necessary** Condition: What Cannot Be Missing?

**Q is a necessary condition for P** means: **P cannot be true when Q is false**. Symbolically it is also:

```text
Q is necessary for P  ⇔  P → Q
```

We can understand this via the contrapositive: `¬Q → ¬P`. **Without Q, P cannot occur**.

For integers:

- "`n` is even" is a **necessary condition** for "`n` is divisible by 4".
- Knowing only that `n` is even is still **not sufficient** to conclude it is divisible by 4.

In the same proposition `P → Q`:

- P is **sufficient** for Q.
- Q is **necessary** for P.

These are two ways of expressing **the same relationship**, viewed from two opposite sides. Learners easily reverse the direction because the word "necessary" often feels "more important", whereas logic considers only the true/false relationship between two conditions.

### 6.1. Quick Conversion Table

| Verbal Statement | Symbol |
| --- | --- |
| P is a **sufficient** condition for Q. | `P → Q` |
| P is a **necessary** condition for Q. | `Q → P` |
| Q is a **necessary** condition for P. | `P → Q` |
| Q is a **sufficient** condition for P. | `Q → P` |
| P is a necessary and sufficient condition for Q. | `P ↔ Q` |

Self-check tip: when writing "A is a **necessary** condition for B", ask "If **A is absent**, can B occur?". If the answer is "no", you have `B → A`.

## 7. **Necessary and Sufficient** Condition: Equivalence `P ↔ Q`

`P ↔ Q` is read "P **if and only if** Q" (*often abbreviated* **iff**). This formula is true when P and Q share the same truth value:

| P | Q | `P ↔ Q` |
| --- | --- | --- |
| True | True | **True** |
| True | False | **False** |
| False | True | **False** |
| False | False | **True** |

Equivalence can be split into **two directions of implication**:

```text
P ↔ Q  ≡  (P → Q) ∧ (Q → P)

P ↔ Q  ≡  (P ∧ Q) ∨ (¬P ∧ ¬Q)
```

Therefore, to prove `P ↔ Q`, one must prove **both P → Q and Q → P**. Proving only one direction establishes only a **necessary condition** or a **sufficient condition**, not both.

### 7.1. Example Valid in Both Directions

For any integer `n`, let:

- `P(n)`: "`n` is even".
- `Q(n)`: "there exists an integer `k` such that `n = 2k`".

These are two ways to specify evenness. We have:

```text
n is even  ↔  there exists an integer k such that n = 2k
```

- Forward direction `P → Q`: by the definition of even numbers, such `k` exists.
- Reverse direction `Q → P`: if `n = 2k` with integer `k`, `n` is divisible by 2 and therefore even.

Another algorithmic example: for any integer `n`, `n` is even **if and only if** `n mod 2 = 0`, under the standard modulo convention. This relation lets us implement parity checks using the `%` operator in many languages.

### 7.2. "Only If" Is Not "If and Only If"

"An account is **granted access only if authenticated**" states only:

```text
Granted access  →  Authenticated
```

It does **not** say that every authenticated account is granted access. Roles, policies, and resource status may still be required. To claim two-way equivalence, all conditions must be identified and the reverse direction proven.

## 8. Translating Natural Language Accurately into Logic

Natural language phrasing can create confusion between directions:

| Sentence | Formula | Verification Reading |
| --- | --- | --- |
| "**If** P **then** Q." | `P → Q` | P suffices for Q to occur. |
| "Q **if** P." | `P → Q` | Same as "if P then Q". |
| "P **only if** Q." | `P → Q` | Q is a necessary condition for P. |
| "P **if** Q." | `Q → P` | Q is a sufficient condition for P. |
| "P **if and only if** Q." | `P ↔ Q` | Both directions must hold. |
| "P is a **necessary** condition for Q." | `Q → P` | Q cannot be true without P. |
| "P is a **sufficient** condition for Q." | `P → Q` | If P is true, Q must be true. |

**Example:** "To receive a certificate, a student **must** score at least 70." Let `C` = "receives certificate", `S` = "score ≥ 70". Then `C → S`; scoring 70 is **necessary**, not necessarily **sufficient**. If the specification also requires completing mandatory assignments, scoring 70 alone does not guarantee `C`.

### 8.1. When a Requirement Sentence Is Not Clear Enough

A statement like "When the score reaches 70, issue the certificate" could be read as score 70 being **sufficient**, yet the stakeholder might implicitly require completing mandatory assignments. Never silently upgrade `S → C` into `C ↔ S`. Clarify:

- Is a score of 70 **one of the necessary conditions** or a **sufficient condition for issuance**?
- If a student scores 70 without completing mandatory assignments, what should the system return?
- If a student completes the assignments yet scores 69.99, what is the outcome?
- Are there other conditions, such as identity verification or payment, outside the original sentence?

Translating prose into logic often **exposes specification gaps**, rather than merely shortening sentences.

## 9. Valid Inference Rules and Two Common Fallacies

From implication, we have two valid inference forms:

### 9.1. Affirming the Antecedent (*modus ponens*)

```text
P → Q
P
------
Q
```

Example: "If `n` is divisible by 4 then `n` is even"; "`n = 12` is divisible by 4"; infer "12 is even".

### 9.2. Denying the Consequent (*modus tollens*)

```text
P → Q
¬Q
------
¬P
```

Example: "If an integer `n` is divisible by 4 then `n` is even"; "`n` is odd"; infer "`n` is not divisible by 4". This is a direct application of the contrapositive.

### 9.3. Fallacy of Affirming the Consequent

```text
P → Q
Q
------
P    (INVALID)
```

Example: "If an account has admin permissions then it can access page A"; "the account can access page A"; infer "the account is an administrator". This is wrong because page A may allow access to multiple roles.

### 9.4. Fallacy of Denying the Antecedent

```text
P → Q
¬P
------
¬Q   (INVALID)
```

Example: "If `n` is divisible by 4 then `n` is even"; "`n = 6` is not divisible by 4"; we cannot infer "6 is odd".

Both invalid inferences typically stem from confusing **one-way implication** with **two-way equivalence**.

### 9.5. Combining Multiple Rules

If `P → Q` and `Q → R`, then `P → R`. This is **transitivity of implication**:

```text
P → Q
Q → R
------
P → R
```

Example: "certificate issued → course completed", "course completed → all required assignments submitted". Infer "certificate issued → all required assignments submitted", **provided both rules are verified guarantees**. An inaccuracy in any link renders inferences built upon it unreliable.

## 10. How to Prove Implication and Equivalence

For propositions with variables, it is essential to **specify the domain** and proof strategy.

### 10.1. Direct Proof

Proposition: "For every integer `n`, if `n` is divisible by 4 then `n` is even."

Assume `n` is divisible by 4. Then there exists an integer `k` such that `n = 4k = 2(2k)`. Since `2k` is an integer, `n` is divisible by 2, i.e., `n` is even. We have proven `P(n) → Q(n)` for an arbitrary `n` in the integers.

### 10.2. Proof by Contrapositive

Instead of proving `P → Q`, prove `¬Q → ¬P`. For the example above:

If `n` is odd then `n` cannot be a multiple of 4, because every multiple of 4 is divisible by 2. Hence `¬Q → ¬P`, which is equivalent to `P → Q`.

The contrapositive method is especially useful when **negating the consequent** is easier to work with than **the original hypothesis**.

### 10.3. Two-Direction Equivalence Proof

To prove the proposition:

```text
For integer n:
n is divisible by 6  ↔  n is divisible by 2 and n is divisible by 3
```

We do two parts:

1. **Forward direction:** if `n = 6k` with integer `k`, then `n = 2(3k)` and `n = 3(2k)`; thus `n` is divisible by both 2 and 3.
2. **Reverse direction:** if `n` is divisible by 3, write `n = 3k`. Since `n` is even and 3 is odd, `k` must be even; there exists integer `t` such that `k = 2t`. Hence `n = 3(2t) = 6t`, so `n` is divisible by 6.

Both directions are proven. Note that this example requires **both conditions simultaneously** on the right-hand side. From "divisible by 2" alone one cannot infer "divisible by 6".

### 10.4. Refutation by Counterexample

To refute a statement "for all `n`, `P(n) → Q(n)`", it suffices to find **one** `n` in the domain such that `P(n)` is true and `Q(n)` is false.

For example, "Every even number is divisible by 4" is false due to `n = 2`. There is no need to list hundreds of even numbers. Conversely, testing a finite number of passing cases **is insufficient** to prove a claim over an infinite domain.

## 11. Logic with Variables and Quantifiers: Scope Determines Meaning

In mathematics and programming, conditions often depend on inputs. `P(x)` is a **predicate**: given a specific `x` in the domain, we obtain a true or false proposition.

- `∀x ∈ D: P(x)` — **every** element `x` in domain `D` satisfies P.
- `∃x ∈ D: P(x)` — **there exists at least one** element `x` in `D` satisfying P.

Example:

```text
∀n ∈ Z: (n is divisible by 4) → (n is even)
```

The negation of the claim above is:

```text
∃n ∈ Z: (n is divisible by 4) ∧ (n is odd)
```

Specifying `D` is crucial. "`x² ≥ 0`" holds for real numbers `x`, but a similar expression with fixed-width integers may need to account for **overflow when squaring**. And if switching to complex numbers, the ordering relation "≥" has no standard definition as on real numbers.

### 11.1. Empty Sets and Quantifiers

If `D` is empty, `∀x ∈ D: P(x)` is true in formal logic because there is no counterexample, whereas `∃x ∈ D: P(x)` is false because there is no element.

For instance, the business rule "the student completed **all** required assignments" may evaluate to true as a set check when the list of required assignments is empty. Yet a certification policy might require **at least one required assignment**. In that case, `|D| > 0` must be added to the specification rather than relying on intuition about the word "all".

## 12. Running Case Study: Determining Certificate Eligibility

Suppose a course has three confirmed requirements:

1. The student has completed **all required assignments**.
2. The final exam score is **at least 70** on a 0–100 scale.
3. The student has completed **identity verification**.

The program must answer a binary question: whether the student is **eligible for a certificate**. Let:

- `C`: completed all required assignments.
- `S`: final score ≥ 70.
- `V`: identity verified.
- `E`: eligible.

Under the **specific policy of this example**:

```text
E ↔ (C ∧ S ∧ V)
```

This is a **necessary and sufficient** condition: when all three conditions are true, the student is evaluated as eligible; if any one of the three is false, the student is not eligible.

### 12.1. Separating Directions to Avoid Overclaiming

From the formula above, we deduce:

- `E → C`: completing required assignments is a **necessary condition** for E.
- `E → S`: score ≥ 70 is a **necessary condition** for E.
- `E → V`: identity verification is a **necessary condition** for E.
- `(C ∧ S ∧ V) → E`: **all three conditions being true together** is a sufficient condition for E.

We must not replace this with `S → E`. Knowing only a high score does not allow concluding that assignments were completed or identity was verified.

A clear counterexample: a student scores 95 (`S` true), has not completed required assignments (`C` false), and has verified identity (`V` true). Under the stated policy, `E` remains false.

### 12.2. Decision Table

| C | S | V | `E = C ∧ S ∧ V` |
| --- | --- | --- | --- |
| False | False | False | **False** |
| False | False | True | **False** |
| False | True | False | **False** |
| False | True | True | **False** |
| True | False | False | **False** |
| True | False | True | **False** |
| True | True | False | **False** |
| True | True | True | **True** |

The number of combinations of three Boolean conditions is `2³ = 8`. The table helps catch a common bug: using `OR` instead of `AND`, which allows a single condition alone to grant the certificate.

### 12.3. Python Implementation According to Specification

The following function computes only **the eligibility condition value**, without issuing the certificate or modifying the database:

```python
def is_eligible(
    completed_required: bool,
    score: int,
    identity_verified: bool,
) -> bool:
    if not isinstance(completed_required, bool):
        raise TypeError("completed_required must be bool")
    if not isinstance(identity_verified, bool):
        raise TypeError("identity_verified must be bool")
    if isinstance(score, bool) or not isinstance(score, int):
        raise TypeError("score must be an integer")
    if not 0 <= score <= 100:
        raise ValueError("score must be in [0, 100]")

    return (
        completed_required
        and score >= 70
        and identity_verified
    )


assert is_eligible(True, 70, True) is True
assert is_eligible(True, 69, True) is False
assert is_eligible(False, 95, True) is False
assert is_eligible(True, 100, False) is False
```

In a product with decimal scores, the score representation type, precision, and rounding rules must be defined before writing the function. This example intentionally chooses **integer** scores so preconditions stay clear.

### 12.4. Using Truth Tables to Test Logic

No database operations are needed to test the formula:

```python
from itertools import product

for completed, enough_score, verified in product(
    (False, True), repeat=3
):
    score = 70 if enough_score else 69
    expected = completed and enough_score and verified
    actual = is_eligible(completed, score, verified)
    assert actual is expected
```

Testing all 8 combinations of the three conditions checks the Boolean structure. However, this is **not yet complete testing**: one must still test score boundaries, invalid data types, missing data cases, and actual state updates in the system.

### 12.5. Distinguishing Logical Conditions from Actions

`E` is the proposition "eligible", whereas "**issue the certificate**" is an action that mutates state. The sentence "if E then issue the certificate" does not by itself create a certificate record in a database.

A real system may need to:

- Read achievement data **consistently** at evaluation time.
- Verify the learner and course identifiers match.
- Write the certificate and ensure no duplicate record is created if a network request is retried.
- Distinguish "**eligible**" from "**successfully issued**" when storage errors occur.

Thus, the proposition `E ↔ (C ∧ S ∧ V)` is a **business contract** for the decision, while guaranteeing accurate recording requires additional system rules and execution mechanisms.

## 13. Using Implication and Equivalence in Specifications and Testing

In specifications, a formula may express a **one-way guarantee**, a **two-way definition**, or a **system invariant**. They must be distinguished.

| Verbal Requirement | Formula | Meaning in Testing |
| --- | --- | --- |
| "If processing succeeds then data has been saved." | `S → L` | Look for counterexample `S ∧ ¬L`. |
| "Only authenticated accounts may view the resource." | `View → Auth` | Cannot have `View = T` and `Auth = F`. |
| "Request is valid iff both fields X and Y are present." | `Valid ↔ (X ∧ Y)` | Test both when complete and when missing each field. |
| "A unique code may be issued only once." | `Confirmed → Unique` | Every confirmed record must obey uniqueness. |
| "Counter equals total valid events recorded." | `Count = NumberOfValidEvents` | Compare published state against source data. |

**Do not write `↔` when you only have evidence for `→`.** For example, `Success → Saved` does not mean `Saved → Success`: a record might already exist beforehand or belong to an incomplete operation.

### 13.1. Preconditions and Postconditions

A function can be described in Hoare-style notation:

```text
{ P }  program  { Q }
```

Idea: if the **precondition P** holds before execution and the program terminates normally under its defined semantics, then the **postcondition Q** must hold. This is a conditional claim about program correctness, not a simple implication between two state variables at the same instant.

Example with a function adding two non-negative integers within non-overflow range:

```text
P: a >= 0, b >= 0 and a + b is within the representable range
Q: result = a + b and result >= a
```

If the no-overflow condition is omitted when the program uses fixed-width integers, `Q` may fail for out-of-range arithmetic. Logic helps pinpoint **which assumptions are necessary** to prove an algorithm correct.

### 13.2. Combining Conditional Rules

Suppose:

```text
(Valid ∧ Authenticated) → Accepted
Accepted → Logged
```

We deduce `(Valid ∧ Authenticated) → Logged` by transitivity. However, we must not deduce `Logged → Accepted`: the system might also log failed requests. Distinguishing implication direction avoids mistakes when building monitoring and reporting.

## 14. Limits When Applying Two-Valued Logic to Real Systems

Propositional logic in the sections above assumes every proposition is **true or false**. Real-world data sometimes contains unknown, in-progress, or unsynchronized states.

### 14.1. Missing Values in Databases

In SQL, `NULL` typically denotes an unknown or absent value, and comparison expressions with `NULL` use **three-valued** logic (`TRUE`, `FALSE`, `UNKNOWN`). Example:

```sql
SELECT id
FROM learners
WHERE final_score >= 70;
```

If `final_score` is `NULL`, the condition `final_score >= 70` yields `UNKNOWN` instead of `TRUE` or `FALSE`; the `WHERE` filter keeps only rows evaluating to `TRUE`. One should not treat `UNKNOWN` as identical to `FALSE` in every expression, because combining `NOT`, `AND`, and `OR` can yield different results.

To specify "eligible", decide whether a missing score means **insufficient data**, **failing**, or **data error**. This decision belongs to the problem domain; do not let an implicit SQL comparison dictate policy.

### 14.2. Timing and Concurrent State

Suppose at time `t₁`, a student satisfies all three conditions so `E(t₁)` is true. Later at `t₂`, verification is revoked. `E(t₂)` may be false. Therefore, propositions about state must be **tied to an evaluation timestamp**.

A system with multiple processes might read individual fields at different times; the combined values may not reflect a consistent state. To enforce "if certificate issued then eligible at issuance time", proper transaction design, synchronization, and timestamp/decision logging are required.

### 14.3. Code Conditionals Are Not Identical to the Symbol `→`

In Python, the statement:

```python
if authenticated:
    allow_access()
```

expresses **control flow**: if the condition evaluates to true, the program calls a function. It does not by itself prove that every call to `allow_access()` occurs only when authenticated; other code paths might call this function. To prove the guarantee "granted access → authenticated", one must examine **all** execution paths that can grant access.

In addition, Boolean operators in programming languages have rules for evaluation order and **short-circuiting**. In Python, `and` and `or` can return an operand (not necessarily a `bool`) when used on non-Boolean values. When translating logical formulas into code, ensure inputs have the expected types and avoid accidentally introducing side effects into checks.

## 15. Common Mistakes and How to Fix Them

| Mistake | Wrong Example | How to Fix |
| --- | --- | --- |
| Treating a necessary condition as sufficient. | "Authenticated, so definitely granted access." | Authentication may be **necessary**, but permission policies are still needed. |
| Reversing implication. | From "divisible by 4 → even" inferring "even → divisible by 4". | Use counterexample `n = 2`; only the **contrapositive** is always equivalent to the original. |
| Treating "only if" as "if and only if". | "Approved only if verified" turned into "approved ↔ verified". | `Approved → Verified` is what was actually stated. |
| Thinking P false makes `P → Q` false. | "Not divisible by 4", so the rule about multiples of 4 is false. | Implication is false only when `P` is true and `Q` is false. |
| Treating `P → Q` as P causing Q. | "If it rains then the road is wet" read as rain being the sole cause. | Logical implication does not describe causality or uniqueness by itself. |
| Proving one direction and claiming equivalence. | Proving `P → Q`, then claiming `P ↔ Q`. | Must also prove `Q → P`. |
| Ignoring the domain. | Using one integer example to conclude a formula holds for all real numbers. | Specify domain `D` before using `∀` or `∃`. |
| Equating missing data with false. | `NULL` score treated as 0 without a rule. | Explicitly specify the meaning of undefined data. |
| Testing only the happy path. | Testing all three conditions present, never testing missing each condition. | Use truth tables and counterexample cases. |

## 16. Practice Exercises with Guided Answers

### Exercise 1 — Identify Necessary and Sufficient

Given `P`: "integer `n` is divisible by 10", `Q`: "`n` is divisible by 5".

Determine whether P is sufficient for Q; whether Q is sufficient for P; write the contrapositive of `P → Q`.

**Answer:** P is sufficient for Q because every multiple of 10 is a multiple of 5. Q is necessary for P. Q is not sufficient for P because `n = 5` is divisible by 5 but not by 10. Contrapositive: "If `n` is not divisible by 5 then `n` is not divisible by 10", equivalent to the original proposition.

### Exercise 2 — Translate "If" and "Only If"

Let `A`: "user has edit permission", `V`: "user is authenticated".

a. "The user has edit permission **only if** authenticated."

b. "If the user is authenticated, then the user has edit permission."

c. "The user has edit permission **if and only if** authenticated."

**Answer:** (a) `A → V`; (b) `V → A`; (c) `A ↔ V`. Statement (b) may be an **unsafe policy** if authentication is not enough for editing, yet the logical translation must still adhere accurately to the sentence. Assessing whether it is reasonable is the next step in requirements review.

### Exercise 3 — Spot the Invalid Inference

Given two facts: "If the course is completed then all required assignments have been submitted", "all required assignments have been submitted". Can we infer "the course is completed"?

**Answer:** No. This is the fallacy of **affirming the consequent**. The student may have submitted all assignments without passing the final exam; assignment submission is only a **necessary** condition according to the given facts.

### Exercise 4 — Equivalence Condition

Given `P(n)`: "`n` is an integer divisible by 6", `Q(n)`: "`n` is divisible by 2 and divisible by 3". Prove `P ↔ Q`.

**Hint and result:** Prove `P → Q` using `n = 6k`. Prove `Q → P` using `n = 3k`, where `n` being even forces `k` to be even, hence `n = 6t`. The result holds for all integers.

### Exercise 5 — Testing Business Logic

A request to open a resource is accepted if and only if **the request token is valid (V)**, **the user is authenticated (A)**, and **access permission is present (P)**.

1. Write the formula for `Accepted`.
2. Determine whether `A` is a necessary, sufficient, or both condition for `Accepted`.
3. Write three rejection test cases, each missing only one condition.
4. If the check for `P` is omitted in source code, which counterexample shows the program violates the specification?

**Reference answer:**

```text
Accepted ↔ (V ∧ A ∧ P)

V=T, A=F, P=T -> Accepted=F
V=F, A=T, P=T -> Accepted=F
V=T, A=T, P=F -> Accepted=F
V=T, A=T, P=T -> Accepted=T
```

`A` is a **necessary** condition, not **sufficient**. An implementation omitting `P` will accept `V=T, A=T, P=F`, whereas the specification requires rejection.

### Exercise 6 — Counterexample for a Universal Statement

Consider the statement "For every integer `n`, if `n²` is even then `n` is divisible by 4". Determine true/false.

**Answer:** False. `n = 2` gives `n² = 4`, which is even, yet 2 is not divisible by 4. The counterexample satisfies the antecedent and negates the consequent. Another true statement is "If `n²` is even then `n` is even", yet one **cannot** arbitrarily upgrade "even" to "divisible by 4".

## 17. Procedure for Checking a Conditional Statement

When encountering a requirement sentence, a theorem, or a condition in code, follow this sequence:

1. **Define P and Q.** Each side must be a proposition determinable as true/false in a clear context.
2. **Identify the scope.** Is it speaking about one specific object or every element in a domain? What point in time and state are assumed?
3. **Determine the direction.** "If P then Q" is `P → Q`; "P only if Q" is also `P → Q`; "P if Q" is `Q → P`.
4. **Classify the relation.** In `P → Q`, P is sufficient for Q and Q is necessary for P. To have necessary **and** sufficient, the converse direction must hold.
5. **Search for counterexamples.** For `P → Q`, check the case `P ∧ ¬Q`; for `P ↔ Q`, check both `P ∧ ¬Q` and `¬P ∧ Q`.
6. **Connect to testing.** For a Boolean formula, build a truth table or design at least one test case for each key branch.
7. **Check realizability.** Determine whether missing data, side effects, integer overflow, timing, and concurrency affect the guarantee.

### Quick Reference Table

| Item | Formula / Rule |
| --- | --- |
| If P then Q | `P → Q` |
| P is sufficient for Q | `P → Q` |
| Q is necessary for P | `P → Q` |
| P only if Q | `P → Q` |
| P if Q | `Q → P` |
| P is necessary and sufficient for Q | `P ↔ Q` |
| Two directions of equivalence | `(P → Q) ∧ (Q → P)` |
| Equivalent contrapositive | `P → Q ≡ ¬Q → ¬P` |
| Implication is false when | `P ∧ ¬Q` |
| Equivalence is false when | `(P ∧ ¬Q) ∨ (¬P ∧ Q)` |
| Valid inference | `P → Q` and `P` implies `Q`; `P → Q` and `¬Q` implies `¬P` |
| Invalid inference | `P → Q` and `Q` implies `P`; `P → Q` and `¬P` implies `¬Q` |

## 18. Summary

An implication `P → Q` asserts that **there is no case where P is true yet Q is false**. From this, P is a **sufficient condition** for Q and Q is a **necessary condition** for P. The contrapositive `¬Q → ¬P` is always equivalent to the original proposition, whereas the converse `Q → P` cannot be automatically inferred. A **necessary and sufficient condition** is written `P ↔ Q` and requires **both directions of implication**.

In computer science, these relations help convert prose into testable specifications, select branch conditions, write preconditions and postconditions, detect reasoning errors, and prove algorithms. When applying them to real programs, explicitly specify **data domains, rules for missing values, observation timing, and storage/concurrency guarantees**. Logic provides a precise language to express what must hold; program and infrastructure design ensure it holds in practice.
