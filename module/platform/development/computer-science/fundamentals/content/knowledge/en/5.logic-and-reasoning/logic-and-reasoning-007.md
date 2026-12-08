# Valid Inference, Hypotheses, Conclusions, and Common Reasoning Fallacies

"If a student has enrolled and paid, then the student gets access to the course." Someone sees that a student **already has access** and concludes that the person **must have paid**. That conclusion sounds plausible, yet does it actually follow from the original rule? If an administrator is granted access through a different mechanism, the conclusion will be false.

In computer science, such confusions do not appear only in debates. They can turn into bugs in `if` conditions, database queries, authorization rules, algorithms, and how test results are interpreted. To reason reliably, we must clearly separate **hypotheses**, **inference rules**, and **conclusions**, while understanding precisely what **validity** means and finding a **counterexample** when an inference is invalid.

This lesson belongs to the **Logic and Reasoning** section of computer science fundamentals. It connects computational thinking, formal logic, algorithms, programming, data structures, testing, and operating real applications.

## Learning Objectives

After this lesson, you can:

1. Identify propositions, hypotheses, conclusions, background assumptions, and logical connectives.
2. Distinguish a **valid argument** from an **argument with true premises** and a **sound argument**.
3. Apply valid inference rules such as *modus ponens*, *modus tollens*, disjunctive syllogism, and quantified reasoning.
4. Refute an inference using a **counterexample** or a truth-value assignment.
5. Spot common fallacies: affirming the consequent, denying the antecedent, confusing necessary with sufficient conditions, equivocation, hasty generalization, and confusing correlation with causation.
6. Translate a business rule into a Boolean expression, verify it via truth tables and code, and recognize the limits of formal proof relative to real system behavior.

## 1. What Components Make Up an Argument?

An **argument** presents one or more **premises** to support a **conclusion**. Premises can be facts, definitions, rules, or temporarily accepted assumptions.

Example:

> Premise 1: If the system receives a valid verification code, then the request is marked as verified.
>
> Premise 2: Request X received a valid verification code.
>
> Conclusion: Request X is marked as verified.

To inspect an inference, first understand the following:

| Component | Meaning | Verification Question |
| --- | --- | --- |
| Proposition | A statement determinable as true or false in a clear context | Is the statement clear enough to evaluate truth value? |
| Premise | Something accepted as a starting point of the argument | Does the premise come from data, a rule, or an assumption? |
| Background assumption | Something implicitly assumed, yet capable of determining the conclusion | Are there edge cases or missing data? |
| Inference rule | How premises transition to a conclusion | Does the reasoning pattern preserve truth? |
| Conclusion | What the reasoner aims to deduce | Is it guaranteed, merely probable, or unsupported? |

A question like "Is the user logged in?" is **not** a true/false assertive proposition until information and context are supplied. The sentence "The system is fast" is likewise insufficiently precise without stating a metric and threshold. When writing specifications, turn vague statements into evaluable conditions.

### Three-Step Model

~~~mermaid
flowchart LR
    A["Hypotheses and facts"] --> B["Valid inference rules"]
    B --> C["Guaranteed conclusion<br/>if premises are true"]
    A --> D["Evaluate sources and assumptions"]
    D --> E["Are premises actually true?<br/>Any missing conditions?"]
~~~

The two branches must be examined separately: **the form of the inference** and **the reliability of the premises**. An argument can be formally valid yet rest on false data.

## 2. Foundations of Propositional Logic

In **propositional logic**, each variable such as P, Q, R represents a proposition taking **True (T)** or **False (F)**. We use connectives to form compound expressions.

| Symbol | Read as | Truth Condition |
| --- | --- | --- |
| `¬P` | not P | P is false |
| `P ∧ Q` | P and Q | both P and Q are true |
| `P ∨ Q` | P or Q (inclusive) | at least one of the two is true |
| `P → Q` | if P then Q | false only when P is true and Q is false |
| `P ↔ Q` | P if and only if Q | P and Q have the same truth value |

**"Or" in propositional logic is normally inclusive:** P ∨ Q is true even when both P and Q are true. "Choose exactly one of the two" is exclusive OR (XOR), which must be stated separately.

### 2.1. Truth Table of Implication

The easiest operator to misread is `P → Q`. In classical logic, this is **material implication**:

| P | Q | P → Q |
| :---: | :---: | :---: |
| True | True | True |
| True | False | **False** |
| False | True | True |
| False | False | True |

Therefore, "If P then Q" **does not claim** that P causes Q, nor does it assert that P has occurred. It merely forbids the case where **P is true while Q is false**. When P is false, the implication is deemed true by truth-table definition, sometimes called **vacuously true**.

Rule example: "If a student has submitted complete documents, then the request is moved to review status." A request **without complete documents** does not falsify the rule above, regardless of whether that request gets reviewed under an exception or not.

In natural language, "if" sometimes implies causality or temporal sequence. When translating into formal logic, state clearly whether we are using material implication, causation, or another operational rule.

### 2.2. Reading Negation and Parentheses

- `¬(P ∧ Q)` is equivalent to `¬P ∨ ¬Q`.
- `¬(P ∨ Q)` is equivalent to `¬P ∧ ¬Q`.
- `P → Q` is equivalent to `¬P ∨ Q`.
- `P ↔ Q` is equivalent to `(P → Q) ∧ (Q → P)`.

These are **logical equivalences** holding under every T/F assignment in classical propositional logic. Using explicit parentheses avoids misreading the scope of negation: "not both true" does not mean "both false".

## 3. Valid Inference Differs from True Premises and True Conclusions

An argument is **valid** when **there exists no** situation where **all premises are true yet the conclusion is false**. This is a property **of the inference structure**, not a claim that real-world facts have been verified.

Notation:

~~~text
Γ ⊨ C

Meaning: under every interpretation making all premises in Γ true,
conclusion C is also true.
~~~

Distinguish three questions:

1. **Is the argument valid?** Can there be a counterexample making the premises true and the conclusion false?
2. **Are the premises actually true in reality?** Are the evidence, conditions, timing, and data trustworthy?
3. **Is the conclusion actually true?** Can it be confirmed through data or independent observation?

If **the argument is valid** and **all premises are actually true**, we have a **sound argument** in the deductive sense: the conclusion is guaranteed to be true.

### Example: Valid Form Yet False Premise

~~~text
Premise 1: Every computer requires no electricity.
Premise 2: Machine A is a computer.
Conclusion: Machine A requires no electricity.
~~~

The inference pattern "all X have property Y; A is X; therefore A has Y" is **valid**. However, Premise 1 is false for ordinary computers. The argument is therefore **unsound**, even though the inference structure has no flaw.

### Example: True Conclusion Yet Invalid Inference

~~~text
Premise: If a number is divisible by 4, then it is even.
Premise: 6 is even.
Conclusion: 6 is divisible by 4.
~~~

In this example, the conclusion is false. Yet even if we replace 6 with 8, making the conclusion true, **the inference pattern** remains invalid. An accidentally true conclusion cannot fix a broken argument structure.

**Practical rule:** When assessing validity, do not ask only whether the conclusion happens to be true; ask whether the premises **force** the conclusion to be true in **every** case satisfying the premises.

## 4. Fundamental Valid Inference Rules

These rules are the "building blocks" for mathematical proofs, code-level reasoning, and business-condition checks.

### 4.1. Modus Ponens: Affirming the Antecedent

~~~text
P → Q
P
─────
Q
~~~

Example: "If a transaction is verified, then the system marks its status VERIFIED"; transaction X is verified; deduce X's status is VERIFIED **provided the applied rule holds**.

### 4.2. Modus Tollens: Denying the Consequent

~~~text
P → Q
¬Q
─────
¬P
~~~

Example: "Every record processed successfully has result code SUCCESS"; record X **does not** have code SUCCESS; conclude X **does not belong to the successfully processed group** under the stated rule and meaning of result codes. Distinguish "does not have the code" from "has not checked the code yet"; missing information is not automatically a negated proposition.

### 4.3. Hypothetical Syllogism

~~~text
P → Q
Q → R
─────
P → R
~~~

Example: "If input data has valid format, then the parser accepts it"; "if the parser accepts it, then the data moves to normalization"; deduce valid input format **suffices for** data moving to normalization, assuming both rules hold simultaneously.

### 4.4. Disjunctive Syllogism

~~~text
P ∨ Q
¬P
─────
Q
~~~

This rule remains valid when ∨ is **inclusive OR**. For example, the service runs on machine A or B; machine A is not running the service; thus the service runs on B — provided the premise "A or B" is actually true.

### 4.5. Conjunction Elimination and Introduction

~~~text
Conjunction elimination:      Conjunction introduction:

P ∧ Q                        P
─────                        Q
P                            ─────
                             P ∧ Q

Similarly, from P ∧ Q one can also infer Q.
~~~

From `P ∧ Q`, we are allowed to infer P alone and Q alone. Conversely, having proven **both P and Q**, we may conclude `P ∧ Q`. One cannot infer `P ∧ Q` from **P alone**.

## 5. Identifying Invalid Inference via Counterexamples

An argument is **invalid** if we can construct **one** situation where all premises are true while the conclusion is false. This situation is called a **counterexample**, or a **countermodel** in formal logic.

### 5.1. Affirming the Consequent Fallacy

~~~text
P → Q
Q
─────
P        ← INVALID
~~~

Example: "If the server loses power, then the service stops responding"; "the service is not responding"; conclude "the server lost power". Wrong because the service could be unresponsive due to overload, software bugs, or networking.

**Logical counterexample:** P = False ("server did not lose power"), Q = True ("service is not responding"). Then P → Q is true and Q is true, yet P is false.

### 5.2. Denying the Antecedent Fallacy

~~~text
P → Q
¬P
─────
¬Q       ← INVALID
~~~

Example: "If the user is an administrator, then they can view the report"; "user X is not an administrator"; conclude "X cannot view the report". Wrong if X has access through an analyst role.

**Logical counterexample:** P = False, Q = True. Then P → Q is true and ¬P is true, yet ¬Q is false.

### 5.3. Confusing the Converse and Contrapositive

From `P → Q`, one cannot automatically conclude `Q → P` (the **converse**), yet one can always infer logical equivalence with `¬Q → ¬P` (the **contrapositive**).

| Statement | Relation to P → Q |
| --- | --- |
| `P → Q` | Original proposition |
| `Q → P` | Converse; **not automatically equivalent** |
| `¬P → ¬Q` | Inverse; **not automatically equivalent** |
| `¬Q → ¬P` | Contrapositive; **always equivalent in classical logic** |

Quick check: test an assignment **P = False, Q = True**. Then P → Q is true, while both Q → P and ¬P → ¬Q are false.

## 6. Necessary, Sufficient, and Equivalent Conditions

The statement `P → Q` can be read accurately as:

- P is a **sufficient condition** for Q.
- Q is a **necessary condition** for P.

In other words, **whenever P occurs, Q must occur**, yet Q can still occur for another reason.

Example: "If an integer is divisible by 4, then it is even."

- Divisibility by 4 **suffices to** conclude it is even.
- Being even is **necessary** for a number divisible by 4.
- Being even is **not sufficient** to conclude divisibility by 4; 6 is a counterexample.

If we have both `P → Q` and `Q → P`, we get `P ↔ Q`: P is a **necessary and sufficient condition** for Q.

### Watch Out for "Only If" Rules

- "**Only if** the user has a valid ticket **may they enter**" is typically written: `May_enter → Has_valid_ticket`.
- "**If** the user has a valid ticket, then they may enter" is written: `Has_valid_ticket → May_enter`.
- "May enter **if and only if** having a valid ticket" expresses **both directions**.

Real systems may also involve capacity limits, opening hours, admin overrides, or suspended accounts; hence we must clarify which conditions are **necessary** and which are **sufficient**. Mixing up implication direction can lead to granting access erroneously.

## 7. Quantifiers: "Every", "There Exists", "No One"

Propositional logic treats a statement as a T/F variable. **Predicate logic** allows talking about objects and relationships between them.

| Symbol | Meaning | Example |
| --- | --- | --- |
| `∀x, P(x)` | For all x, P(x) is true | Every authenticated request has a session token |
| `∃x, P(x)` | There exists at least one x such that P(x) is true | At least one student completed the lesson |
| `∀x, A(x) → B(x)` | Every x satisfying A also satisfies B | Every published lesson passed review |
| `∃x, A(x) ∧ B(x)` | There exists x satisfying both A and B | There is a lesson that is both published and illustrated |

Note that quantified formulas implicitly or explicitly require a **domain of objects**. "Every x" could mean every user in a class, every row in a table, or every integer; different domains can yield different truth values.

### 7.1. Reasoning with Quantifiers

Knowing `∀x, Student(x) → HasID(x)` and `Student(Lan)`, we infer `HasID(Lan)`. This is **instantiating a specific case** from a general rule, then applying modus ponens.

If we find student Lan completed the lesson, we prove `∃x, Completed(x)`. However, **one** example does not prove `∀x, Completed(x)`.

### 7.2. Negating Quantifiers

~~~text
¬(∀x, P(x))  ⇔  ∃x, ¬P(x)
¬(∃x, P(x))  ⇔  ∀x, ¬P(x)
~~~

"Not every student submitted" means **at least one student has not submitted**, not "no student submitted". "There does not exist a student who has not submitted" is what equals "every student submitted".

### 7.3. Quantifier Order Matters

The following two statements are not equivalent:

- `∀x ∃y, Helps(y, x)`: **each** student has **someone** helping them, possibly different helpers.
- `∃y ∀x, Helps(y, x)`: there is **some single person** who helps **every** student.

The second statement is stronger. Swapping the order of `∀` and `∃` in a specification can completely alter the problem.

## 8. Running Example: Reasoning About Course Access Permissions

Suppose a learning platform has a rule **within the scope of this example**: a user can access content when they **are an administrator**, or **are both enrolled and paid**. To verify the rule rigorously, define:

- E: user is enrolled (*enrolled*).
- P: user has paid (*paid*).
- A: user has admin permissions (*admin*).
- G: system grants access (*granted*).

**Complete specification:** `G ↔ (A ∨ (E ∧ P))`.

Here ↔ indicates **two-way equivalence**: in this lesson's model, G is true **if and only if** A is true or both E and P are true. This is a hypothetical policy for the lesson, not a universal policy across all platforms.

### 8.1. Policy Truth Table

| E: Enrolled | P: Paid | A: Admin | G: Granted |
| :---: | :---: | :---: | :---: |
| False | False | False | False |
| False | False | True | True |
| False | True | False | False |
| False | True | True | True |
| True | False | False | False |
| True | False | True | True |
| True | True | False | True |
| True | True | True | True |

Eight rows cover all combinations of three independent Boolean variables. Several conclusions:

1. `E ∧ P → G` is **true** under the policy: being enrolled and paid is **sufficient** for access.
2. `A → G` is **true**: being an administrator is also sufficient for access.
3. `G → P` is **false**: an unpaid administrator can still access.
4. `¬E → ¬G` is **false**: an unenrolled person can be an administrator.
5. `¬G → ¬A` is **true** under the policy: if denied access, one cannot simultaneously be an administrator, provided permission data and access decisions accurately reflect the policy at evaluation time.

### 8.2. Counterexample to a False Conclusion

Someone reasons: "If enrolled and paid then granted access; this person has access; therefore this person has paid."

Counterexample: `A = True`, `E = False`, `P = False`. Then under the policy `G = True`. The premises "E ∧ P → G" and "G" are both true, yet the conclusion "P" is false. **One counterexample suffices to refute validity.**

### 8.3. Deriving the Denial Case

From `G ↔ (A ∨ (E ∧ P))`, applying negation and De Morgan's laws:

~~~text
¬G
⇔ ¬(A ∨ (E ∧ P))
⇔ ¬A ∧ ¬(E ∧ P)
⇔ ¬A ∧ (¬E ∨ ¬P)
~~~

Under this policy, being denied means **lacking admin permissions** and **missing at least one of enrollment or payment**. From `¬G` one cannot immediately conclude **both E and P are false**.

~~~mermaid
flowchart TD
    S["Access request"] --> A{"Has admin permission?"}
    A -- "Yes" --> Y["Allow"]
    A -- "No" --> E{"Enrolled?"}
    E -- "No" --> N["Deny"]
    E -- "Yes" --> P{"Paid?"}
    P -- "Yes" --> Y
    P -- "No" --> N
~~~

The diagram reflects a logical check order for the Boolean expression. However, execution order may change if one step requires a network or database query. What matters is that the result matches **the specification** under the same valid data state.

## 9. Translating Logical Expressions into Code and Tests

The Python example below isolates the business expression inside a pure function, making results easy to verify against a truth table.

~~~python
def can_access(enrolled: bool, paid: bool, admin: bool) -> bool:
    """Illustrative rule: admin OR (enrolled AND paid)."""
    return admin or (enrolled and paid)


# Independent test cases designed from the truth table.
cases = [
    (False, False, False, False),
    (False, False, True,  True),
    (False, True,  False, False),
    (False, True,  True,  True),
    (True,  False, False, False),
    (True,  False, True,  True),
    (True,  True,  False, True),
    (True,  True,  True,  True),
]

for enrolled, paid, admin, expected in cases:
    assert can_access(enrolled, paid, admin) == expected

# Counterexample: having access does not prove payment.
assert can_access(enrolled=False, paid=False, admin=True) is True
~~~

With only three Boolean variables, testing all 2³ = 8 combinations is a form of **exhaustive truth-table testing**. This technique proves the function produces the right output for **the eight described Boolean cases**, yet does not by itself verify that database records are accurate, that the user genuinely holds admin privileges, or that the business policy itself is sensible.

In Python, `or` and `and` use **short-circuit evaluation**: if `admin` is True, `enrolled and paid` need not be evaluated to determine the result. For side-effect-free Boolean values, that preserves logic. If later terms call APIs, read databases, or mutate state, evaluation order can affect real behavior. Separate **data fetching** from **logic evaluation** to reduce unintended dependencies.

### 9.1. Logically Sound Yet Wrong Due to Data

A conclusion is only as strong as the premises it relies on. Suppose a cache holds `paid=True` from yesterday while today's transaction was refunded; `can_access` still computes the formula correctly, yet the result no longer reflects current policy. One must specify **timing**, **data sources**, **consistency**, and how updates propagate.

That is why we must distinguish:

- **Logically valid:** expressions and inference rules contain no formal flaws.
- **Specification-compliant:** the function implements the approved policy.
- **Operationally correct:** input data and authorization enforcement reflect reality, including exceptions and concurrent changes.

## 10. Reasoning with Missing Data and Multi-Valued Logic

In classical propositional logic, P takes either T or F. Yet real software frequently encounters **unknown**, **failed to load**, **not applicable**, or **missing record** states. Never automatically treat all such states as False.

Example: the system has not received a response from the payment service. Then "paid" may be **undetermined**, rather than "confirmed unpaid".

### 10.1. SQL and NULL Values

In SQL, `NULL` represents missing or unknown information depending on context; many comparisons with `NULL` return **UNKNOWN** in three-valued logic. The following query **fails** to identify users with a `NULL` transaction ID:

~~~sql
-- Do not use "= NULL" to check for missing values.
SELECT *
FROM payments
WHERE transaction_id = NULL;

-- Proper SQL syntax to check NULL:
SELECT *
FROM payments
WHERE transaction_id IS NULL;
~~~

In a `WHERE` clause, rows are retained only when the condition is **TRUE**; FALSE and UNKNOWN are not selected. This differs from assuming UNKNOWN behaves like FALSE in every inference. For example, `NOT (transaction_id = 'X')` on a row with `transaction_id = NULL` remains UNKNOWN, so that row is also omitted.

Systems must clearly define policies for unknown data: **temporary denial**, **verification prompt**, or **special handling**. Do not interpret "not yet proven P" as "proven ¬P".

### 10.2. Closed-World vs. Open-World Assumptions

- **Closed-world assumption:** in some systems, anything not stored as a fact may be treated as false by application convention.
- **Open-world assumption:** not knowing a statement is true is insufficient to conclude it is false.

These two models suit different use cases. When designing rule systems, queries, and permission policies, explicitly state **how missing data is interpreted**. Do not apply two-valued logical inference mechanically to an environment with unknown states.

## 11. Deduction, Induction, and Causal Reasoning

Beyond formal deductive logic, humans also use observations to make predictions. One must know **the degree of certainty** each form of reasoning provides.

| Reasoning Type | Characteristic | Example | Strength of Conclusion |
| --- | --- | --- | --- |
| Deduction (*deduction*) | Premises entail conclusion via a valid rule | Every approved request has an ID; X is approved; thus X has an ID | Guaranteed if all premises are true |
| Empirical induction (*induction*) | Generalizes from multiple cases | 98/100 recent queries finished under 1 second | Supports prediction, does not guarantee the next case |
| Abduction (*abduction*) | Selects hypothesis explaining observed data | Service is slow and CPU is high, possibly due to overload | Hypothesis needing further verification |
| Causal reasoning | Identifies factors producing changes in outcomes | Changing the algorithm lowered latency after controlling other factors | Requires controlled measurement and ruling out alternative causes |

**Empirical induction** differs from **proof by mathematical induction**. Mathematical induction is a **rigorous deductive** method over natural numbers: proving a base case and the step from n to n+1 to conclude a proposition holds for all n in the domain.

Example of mathematical induction for a sum:

~~~text
Proposition P(n): 1 + 2 + ... + n = n(n + 1)/2, n ≥ 1.

Base case: n = 1, both sides equal 1.
Assume P(n) holds.

1 + 2 + ... + n + (n + 1)
= n(n + 1)/2 + (n + 1)
= (n + 1)(n + 2)/2

Thus P(n + 1) follows. Therefore P(n) holds for all n ≥ 1.
~~~

This argument uses two valid deductive parts to prove an infinite family of cases, **not** "testing a few n and guessing the pattern holds".

## 12. Common Fallacies Beyond the `P → Q` Form

Not every fallacy can be exposed by a truth table. Many arise when **selecting premises**, **defining concepts**, or **reading data**.

| Fallacy | Example | Real Issue |
| --- | --- | --- |
| **Hasty generalization** | "Three UI testers liked it, so all users will like it" | Sample too small or unrepresentative |
| **Confusing correlation with causation** | "Dark-mode users study longer, so dark mode increases study time" | Could be user-group differences or confounding variables |
| **Post hoc** | "After upgrading the version, the network slowed; so the release caused the bug" | Temporal sequence alone does not prove causation |
| **False dilemma** | "Either store all data, or debugging is impossible" | Ignores middle options like anonymization and bounded retention |
| **Equivocation** | Using "verified" first for email, later for legal identity | Same word carrying two different meanings |
| **Circular reasoning** | "The system is reliable because outputs are always right; outputs are right because the system is reliable" | Conclusion is already assumed in the premises |
| **Ad hominem** | "This test proposal is wrong because its author is junior" | Attacks the speaker instead of evaluating evidence |
| **Straw man** | "You want to reduce logs; so you want zero logging at all" | Distorts an argument to attack an easier version |
| **Composition/division fallacy** | "Every function is fast, so the whole app is fast" | Ignores networking, I/O, coordination, and resources |
| **Absence of evidence as evidence of absence** | "No security bug found yet, so no bug exists" | Not detected does not mean non-existent |

**Spotting a fallacy does not automatically mean the conclusion is false.** The conclusion might still be true for other reasons; what we have shown is simply that **the argument being used fails** to support it.

### 12.1. Distinguishing Correlation and Causation in Experiments

Suppose an application swaps its caching mechanism, and afterward average response time drops. Before concluding the change caused the drop, check **request volume**, **hardware**, **cache hit ratio**, **measurement timing**, **network traffic**, and concurrent changes. Controlled experiments or proper comparisons strengthen causal inference; looking at two before/after numbers alone is insufficient.

### 12.2. Distinguishing Absence of Evidence from Evidence of Absence

"No record found" can result from a wrong query, lack of permissions, unsynchronized data, or genuinely no record. To infer "no record exists" from an empty result, we need **additional premises**: the query is correct, the search scope is complete, and the data at that moment is authoritative.

## 13. Step-by-Step Method for Checking an Argument

When evaluating an argument in coursework, technical discussions, or program specifications, follow this process:

1. **Write down the exact conclusion to prove.** Avoid shifting the target midway: "there exists one" differs from "for all", "likely" differs from "certain".
2. **List explicit premises.** Write each fact and rule clearly; note data source and timestamp if operational data.
3. **Uncover hidden assumptions.** For example, "only one access path exists", "no exceptions", "all transactions are synced".
4. **Formalize into logical expressions** where possible. Use P, Q, R, parentheses, quantifiers, and domains.
5. **Check implication direction.** Distinguish necessary, sufficient, converse, and contrapositive.
6. **Try to find a counterexample.** Try to construct a case where premises hold yet the conclusion fails. Just **one** such case refutes validity.
7. **If no counterexample is found, prove validity.** Use inference rules, full truth tables for few variables, equivalence transformations, or other proof techniques.
8. **Check premises against reality.** Formal validity does not guarantee data sources, measurements, or business assumptions are right.
9. **Test the program implementation.** Compare code against specifications and edge cases, rather than checking only happy-path examples.

### A Refutation Technique Using SAT

Given premises `P1, P2, ..., Pk` and conclusion `C`, to check inference validity in classical propositional logic, check whether the following formula is **satisfiable**:

~~~text
P1 ∧ P2 ∧ ... ∧ Pk ∧ ¬C
~~~

- If **satisfiable**, an assignment making it true is a **counterexample**: all premises are true while the conclusion is false.
- If **unsatisfiable (UNSAT)**, no counterexample exists, so the premises **entail** the conclusion.

This idea connects logic to **SAT/SMT solvers**, program verification, and constraint-analysis tools. With many variables, a truth table has 2ⁿ rows and becomes huge; SAT uses search and deduction techniques to avoid scanning every row sequentially, though hard problem classes can still consume substantial resources.

**Note:** If the premise set itself is contradictory, the formula is UNSAT for any C. In classical logic, any conclusion is entailed by definition, yet this **does not** prove C is a useful real-world truth. Always check **consistency of premises** when working with rule systems and policies.

## 14. From Logical Inference to Program Verification

In programming, we often want to prove an action preserves an important condition. One notation is a **Hoare triple**:

~~~text
{P}  program  {Q}

P: precondition
Q: postcondition
~~~

Intuition: if **precondition P holds before execution**, and the program **terminates normally**, then **Q holds after execution**, under the assumptions of the execution model. This describes **partial correctness**; proving total correctness also requires proving the program **terminates**.

Example:

~~~python
def add_one(x: int) -> int:
    return x + 1

# Under precondition x >= 0 and Python arbitrary-precision integers,
# postcondition: result >= 1.
assert add_one(0) == 1
assert add_one(5) == 6
~~~

Two `assert` statements test only a couple of examples; **proving** the postcondition requires arithmetic reasoning: "if x ≥ 0 then x + 1 ≥ 1", applied to every x satisfying the precondition.

### 14.1. Loop Invariants

Consider a program summing numbers from 1 to n:

~~~python
def sum_to_n(n: int) -> int:
    if n < 0:
        raise ValueError("n must be non-negative")

    total = 0
    k = 0
    while k < n:
        k += 1
        total += k
    return total
~~~

A **loop invariant** is `total = k(k + 1)/2` and `0 ≤ k ≤ n`.

- **Initialization:** k = 0, total = 0 so the invariant holds.
- **Maintenance:** incrementing k from k to k+1 and adding k+1 to total yields `(k + 1)(k + 2)/2`.
- **Termination:** k increases by 1 per iteration and never exceeds n; when the loop stops, k = n. From the invariant, the returned sum equals `n(n + 1)/2`.

The key is **the proof structure**: precondition, invariant, and termination condition bridge hypotheses to the conclusion. Running a few tests is useful, yet does not replace that complete argument.

### 14.2. Operating Systems, Networks, and Databases Context

In a real service, conclusions about post-operation state also depend on **transaction atomicity**, network errors, concurrency, and whether data was read from the same instant. For example, two concurrent requests both checking "one seat remaining" and then both recording "booked" can violate capacity constraints if the system lacks proper locking or atomic updates.

Proving a pure function under Boolean logic remains valuable, yet is insufficient to prove **an entire service** correct in an environment with failures and concurrency. When building systems, explicitly state the validity scope of each premise and which guarantees are enforced by infrastructure.

## 15. Self-Check Exercises and Scenarios

### Exercise 1 — Identify the Inference Pattern

Given two premises:

1. If a file has a valid digital signature, then the signature-check step returns SUCCESS.
2. File X's signature-check step returned SUCCESS.

Someone concludes "file X definitely has a valid digital signature". Which pattern is this? Write P, Q accordingly and point out another cause that could yield SUCCESS if the rule above holds in only one direction.

*Hint:* This is **affirming the consequent**; one must know SUCCESS occurs **only if** the signature is valid before inferring the reverse.

### Exercise 2 — Choose a Counterexample

Statement: "If someone completed all exercises, then they watched all videos." Assume this is rule P → Q. Can we infer from "this person did not complete the exercises" that "this person did not watch all videos"? Give a T/F assignment making both premises true yet the conclusion false.

### Exercise 3 — Necessary, Sufficient, and Equivalence

A booking service specifies: "If a request has a valid time **and** a room is available, then it can be **placed in the pending queue**". Identify the sufficient condition for entering the pending queue. Can we infer that every request in the pending queue had a room available? To infer that, which direction rule would need to be added?

### Exercise 4 — Truth Table

Build the four-row table of `(P ∧ Q) → P` and determine whether this proposition is **always true**. Do the same for `(P ∨ Q) → P` and point out the counterexample row if any.

*Short answer:* `(P ∧ Q) → P` is always true. `(P ∨ Q) → P` is false when P = False, Q = True.

### Exercise 5 — Negating Quantifiers

Accurately negate both statements:

1. "Every record is synced within 2 seconds."
2. "At least one server is currently overloaded."

*Hint:* Negation of "every" is "there exists at least one ... not"; negation of "there exists at least one" is "every ... not".

### Exercise 6 — Invalid Inference in a Learning System

In the policy G ↔ (A ∨ (E ∧ P)) from Section 8, evaluate:

1. `G → (A ∨ E)`
2. `G → (E ∧ P)`
3. `¬G → (¬A ∧ (¬E ∨ ¬P))`

For each statement, prove via logical transformation or give a counterexample with specific values for E, P, A.

### Exercise 7 — Real-World Data

A report shows 85% of users who enabled the learning-hint feature completed the lesson, compared to 60% in the group who did not enable it. State at least three hypotheses that could explain the difference besides the effect of the hint feature. What additional data or experimental design would strengthen a causal conclusion?

### Exercise 8 — Loop Proof

For the `sum_to_n` function in Section 14, write out yourself:

- Precondition and postcondition.
- Loop invariant.
- Why the loop terminates.
- One edge case to test besides n = 5.

## 16. Checklist for Catching Reasoning Errors

Before trusting a conclusion in analysis, programming, or algorithm evaluation, ask yourself:

1. **Are hypotheses stated explicitly?** Are there implicit conditions or omitted exceptions?
2. **Are words like "if", "only if", "every", "some" interpreted with the right direction and domain?**
3. **Are you inferring backward from effect to cause** without ruling out other possibilities?
4. **Is there any case where all premises are true yet the conclusion is false?** If so, the argument is invalid.
5. **If the argument is valid, are the premises true and trustworthy?** Is the data fresh, complete, and consistent?
6. **Are you proving certainty or merely predicting with high probability?** Are you confusing deduction with empirical induction?
7. **Do tests check counterexamples, missing data, and edge cases?**
8. **If using the conclusion to drive program logic**, are there concurrency, caching, network, or database risks that could invalidate premises?

## Key Takeaways

- A **valid inference** is one where **it is impossible** for all premises to be true while the conclusion is false. An accidentally true conclusion never makes an invalid inference pattern valid.
- A **sound argument** requires both **valid form** and **true premises**. Validity does not replace verifying data, sources, and assumptions.
- `P → Q` states **P is sufficient for Q** and **Q is necessary for P**; it does not automatically permit inferring `Q → P` or `¬P → ¬Q`.
- Inference rules like **modus ponens**, **modus tollens**, and the contrapositive enable rigorous reasoning. **A single counterexample** suffices to refute the validity of an inference.
- With quantifiers, "not all" differs from "none"; the order of **for all / there exists** can change a specification's meaning.
- Boolean logic and truth tables help verify program policies. In practice, one must still manage missing data, infrastructure failures, concurrent state, and business interpretation.
- Never confuse **mathematical proof** with **observing a few test runs**, or **statistical correlation** with **causation**.

**Self-check question:** Upon seeing that a user already has access to a course, what additional premises do you need to conclude with certainty that they have paid, and how would you verify that inference using a truth table or counterexample?
