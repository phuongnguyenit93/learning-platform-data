# Example-Driven DSL Design

A Domain-Specific Language (DSL) is created to help users express work in a specific domain. If a team starts only with a grammar, AST, or type system, the language can end up reflecting the compiler's internal structure rather than how users actually think and work.

**Example-driven design** is an approach to developing a DSL that starts from concrete usage scenarios. The team collects scenarios, input data, and expected outputs; experiments with expressing them in candidate syntaxes; and then derives shared vocabulary, grammar, semantics, and type rules. Those examples are further expanded into test fixtures and executable documentation.

Suppose an e-commerce platform needs to let administrators configure promotions. Initial scenarios might include:

- Free shipping for Gold customers.
- 10% discount when order total exceeds a threshold.
- Do not apply promotions to excluded products.
- Route high-risk orders to manual review.

From these situations, the team recognizes that the language needs conditions, comparisons, logical operators, field access, numeric expressions, and decision outcomes.

One representation might be:

```text
rule "gold-free-shipping" {
    when customer.membership == "gold"
    then shipping.fee = 0
}

rule "large-order-discount" {
    when order.total >= 1000000
    then order.discountRate = 0.10
}
```

These examples do more than illustrate syntax. They clarify what the DSL means, which cases are valid, what outcomes must occur, and what needs to be tested.

## 1. Why Is Example-Driven Design Useful?

A DSL is a specialized language for a domain. Its quality depends on whether users can express real work clearly and safely.

Example-driven design helps:

- Understand how users describe problems in the domain.
- Discover truly necessary vocabulary and abstractions.
- Avoid adding syntax merely because it is easy to implement in the compiler.
- Check readability before the grammar is locked in.
- Uncover edge cases and ambiguities early.
- Build executable examples that serve as regression tests.
- Keep documentation, implementation, and expected behavior aligned.
- Support reviews with business experts who do not write compilers.

A grammar can look elegant formally yet mismatch how users think. Conversely, a natural-looking example can hide ambiguity or confusing semantics. An example-driven workflow surfaces both before heavy implementation investment.

## 2. Examples Are a Starting Point, Not a Complete Specification

An example shows one specific case. It does not specify all similar cases.

For example:

```text
when order.total >= 1000000
then shipping.fee = 0
```

This example leaves unspecified:

- What if `order.total` is `null`?
- If `total` is a `Decimal` with different scales, how does comparison work?
- If multiple rules write `shipping.fee`, which rule wins?
- If the condition is false, does any action happen?
- If the field `shipping.fee` does not exist, where is the error reported?
- Does assignment happen immediately or simply construct a decision result?
- Are function calls allowed inside conditions?

Each example should prompt questions to derive general rules. Then add more examples to verify whether the rules hold across diverse cases.

### Examples vs. Counterexamples

An example illustrates desired behavior. A counterexample shows where a design or assumption breaks down.

If the DSL allows any expression in a condition, try using an expression returning a `String`. If the type system does not reject it, the DSL may not yet enforce that conditions must be `Boolean`.

Counterexamples are valuable because they expose hidden assumptions.

## 3. Starting from Domain Scenarios

Before writing syntax, gather scenarios the DSL needs to support.

Scenario sources may include:

- Existing business processes.
- Spreadsheets or rule tables currently in use.
- Current forms and configurations.
- System APIs or commands.
- Support tickets and requests.
- Decisions made by business experts.
- Exception rules and failure cases.
- Manual procedures needing automation.

Each scenario should describe:

1. Context.
2. Input data.
3. Conditions or rules.
4. Expected outcome.
5. Exceptions.
6. Responsible person or system.
7. Permission and timing constraints.

Example order-review scenario:

```text
Scenario: High-value order from low-risk customer

Input:
  order.total = 12000000
  customer.risk = "low"

Expected:
  decision = "approve"

Exception:
  If customer.risk is undetermined, route to manual review.
```

This scenario supplies concrete inputs and expected behavior. The team can test candidate syntaxes against it and establish missing-value semantics.

## 4. Categorizing Examples by Purpose

Do not collect only simple success examples. A useful example set covers multiple categories.

| Category | Purpose | Illustration |
|---|---|---|
| Happy path | Normal flow | Simple rule returning a result |
| Boundary | Threshold edge values | `amount` equal to min/max |
| Negative | Invalid input | Wrong type or missing field |
| Edge case | Rare situations | Empty list, `null`, Unicode |
| Conflict | Multiple matching rules | Two rules writing the same field |
| Scale | Large data | Thousands of records |
| Security | Restricted permissions | Unpermitted function call |
| Migration | Legacy source | Deprecated syntax |
| Integration | System interaction | Host function timeout |

Happy paths establish basic usage. Boundary and negative cases define semantics. Conflict and security cases reveal the boundaries of the model.

## 5. From Examples to DSL Vocabulary

The language should use vocabulary close to the domain users understand.

Suppose the domain is order management. Users frequently say:

- Order.
- Customer.
- Shipping.
- Discount.
- Risk.
- Approval.
- Region.
- Threshold.

These terms can become type, field, function, or construct names.

However, not every business term needs to be a keyword. Distinguish:

- Language keywords.
- User-defined identifiers.
- Built-in functions.
- Domain types.
- Data model fields.
- Labels or descriptions meant only for documentation.

Turning every domain concept into a keyword bloats the grammar and hampers extensibility. Usually, keep the grammar small while expressing business vocabulary through types, functions, identifiers, and schemas.

For example, instead of creating a keyword per customer segment, use enums or fields:

```text
customer.segment == "gold"
customer.segment == "silver"
customer.segment == "standard"
```

When the domain adds a new segment, schemas or data can expand without editing the grammar.

## 6. Designing Examples Before Choosing Syntax

The same behavior can be expressed in multiple syntax styles.

Example condition and outcome:

```text
when order.total >= 1000000:
    outcome "freeShipping"
```

Or expression style:

```text
if order.total >= 1000000 then "freeShipping" else "standardShipping"
```

Or rule block style:

```text
rule "free-shipping" {
    condition order.total >= 1000000
    result "freeShipping"
}
```

To choose, compare:

- Can users read it quickly?
- Does the syntax scale when adding conditions?
- Can it express multiple statements?
- Are scope and precedence clear?
- Is it easy to build a formatter and editor support?
- Can it be parsed with helpful error messages?
- Does it fit the domain vocabulary?

Do not pick a syntax merely because it is shortest. Overly terse syntax may lack room for metadata, error handling, or nested structure.

## 7. Using Examples to Derive the Grammar

Once you have a set of examples, look for recurring structures.

```text
rule "discount" {
    when order.total >= 1000000
    then order.discount = 0.1
}

rule "priority" {
    when customer.tier == "gold"
    then order.priority = true
}
```

Common elements:

- `rule` keyword.
- Rule name.
- Block.
- `when` condition.
- `then` action.
- Expressions with field access.
- Literals and operators.

From there, sketch the grammar:

```text
Rule        ::= "rule" StringLiteral Block
Block       ::= "{" WhenClause ThenClause "}"
WhenClause  ::= "when" Expression
ThenClause  ::= "then" Statement
Expression  ::= ...
Statement   ::= ...
```

This is only a conceptual grammar. Next, check ambiguity, precedence, associativity, optional clauses, and error recovery.

A single example can over-specialize the grammar. Collect multiple scenarios sharing structure yet varying data, nested expressions, and exceptions to find the right abstractions.

## 8. Using Examples to Define Semantics

After grammar, define what each construct means.

```text
when A and B then C
```

Decide:

- Is `A` evaluated before `B`?
- Is `B` skipped when `A` is false?
- Does `C` run only when both are true?
- What if `A` or `B` is unknown?
- If `C` errors, does execution stop or continue?
- If `C` has side effects, how is order guaranteed?

These questions are semantics, not syntax.

A helpful technique is tabulating behavior:

| A | B | Result of `A and B` |
|---|---|---|
| true | true | true |
| true | false | false |
| false | true | false |
| false | false | false |

If the DSL supports `unknown`/`null`, expand the table for three-valued logic and document the handling clearly.

## 9. Executable Examples as Specifications

Examples can be stored alongside expected results and executed automatically.

Example fixture:

```yaml
name: gold-customer-free-shipping
source: |
  when customer.segment == "gold":
      outcome "freeShipping"
input:
  customer:
    segment: gold
expected:
  outcome: freeShipping
```

A test runner can use this fixture to:

1. Parse the source.
2. Validate types and symbols.
3. Build the context.
4. Execute.
5. Compare results.
6. Display diagnostics if output differs from expected.

When examples run in CI, they become executable specifications. If an implementation change accidentally alters behavior, tests catch it.

The same fixture can feed documentation, tutorials, regression tests, compatibility tests, playgrounds, and IDE demos. For reuse, keep the fixture format stable and avoid depending on uncontrolled external data.

## 10. Golden Examples and Expected Outputs

Golden tests store reviewed outputs. Outputs can be:

- Normalized AST.
- Type information.
- Diagnostics.
- Evaluation results.
- Generated source.
- Execution traces.
- Formatted DSL source.

For example:

```text
Input:
  2 + 3 * 4

Expected AST:
  Add(
    Integer(2),
    Multiply(Integer(3), Integer(4))
  )

Expected result:
  14
```

Golden outputs let reviewers inspect how the compiler understands examples. Never update golden files automatically without reviewing diffs and reasons. If expected outputs are generated from the very implementation under test, bugs can become enshrined.

## 11. Designing Progressive Examples

A tutorial or design walkthrough should increase complexity step by step.

A sensible progression:

1. Literals and expressions.
2. Variables and assignments.
3. Conditions.
4. Functions.
5. Collections.
6. Modules and imports.
7. Error handling.
8. Host integration.
9. Complete workflows or policies.

The first example should introduce only one construct. Each subsequent example adds one new capability while keeping a familiar context.

Step 1 – single condition:

```text
when order.total >= 500000
```

Step 2 – combining conditions:

```text
when order.total >= 500000
     and customer.segment == "gold"
```

Step 3 – adding outcome:

```text
when order.total >= 500000
     and customer.segment == "gold":
    outcome "freeShipping"
```

Step 4 – handling remaining cases:

```text
when order.total >= 500000
     and customer.segment == "gold":
    outcome "freeShipping"
otherwise:
    outcome "standardShipping"
```

This progression helps learners see which problem each new construct solves.

## 12. Contrast Examples and Negative Examples

Good examples include valid/invalid pairs to clarify boundaries.

Valid example:

```text
let total: Decimal = 125.50
```

Invalid example if the DSL requires `Decimal`:

```text
let total: Decimal = "125.50"
```

Tests should verify a clear diagnostic, such as `expected Decimal but found String`.

Negative examples teach users which types are permitted, which syntax is invalid, why the compiler rejects it, how to fix it, and when runtime checks are needed. Never show invalid source without explaining the expected diagnostic.

## 13. Boundary Examples and Edge Cases

Example-driven design should cover domain boundaries.

Example with a discount threshold:

```text
when order.total >= 1000000:
    outcome "discount"
otherwise:
    outcome "regular"
```

Important inputs:

| `order.total` | Expected |
|---:|---|
| 999999 | regular |
| 1000000 | discount |
| 1000001 | discount |
| 0 | regular |
| null | Per defined null policy |
| -1 | Per domain validation |

Boundary examples clarify operators, numeric types, null semantics, and validation.

Empty collections, Unicode, overflow, timezones, duplicate rules, and concurrent execution expose design flaws that happy paths never reveal.

## 14. Example Matrix

When a DSL has many constructs, a matrix prevents focusing only on a few common examples.

| Feature | Basic | Boundary | Invalid | Interaction |
|---|---|---|---|---|
| Numeric expression | `2 + 3` | Max integer | Overflow | Decimal promotion |
| Condition | `A and B` | Unknown | String as Boolean | Short-circuit |
| Function | Simple call | Default arg | Wrong arity | Host function |
| Collection | List literal | Empty list | Wrong element type | Nested iteration |
| Module | Simple import | Cycle | Missing symbol | Alias collision |
| Rule | One match | No match | Invalid output | Multiple rules |

The matrix organizes example coverage. It does not replace a test plan, yet highlights which features lack representative cases.

## 15. Example-Driven Design and User Journeys

A single example tests one construct. A user journey shows how users perform work end-to-end.

Example rule-authoring journey:

1. User opens the editor.
2. Selects the domain schema.
3. Writes the rule.
4. Receives completion and diagnostics.
5. Runs a preview with sample input.
6. Inspects the decision trace.
7. Saves a draft.
8. Publishes a revision.
9. Monitors execution.
10. Rolls back if issues occur.

Journeys reveal where the DSL needs tooling or lifecycle support beyond grammar alone.

Test examples in a real editor or playground. A syntax that looks natural on paper can be awkward to type, hard to format, or difficult to diagnose mid-edit.

## 16. Designing APIs and Built-Ins from Examples

Usage examples often reveal which built-in functions are needed and which APIs are too low-level.

```text
let shipping = calculateShipping(order, destination)
let eligible = isEligibleForDiscount(customer, order)
```

If users repeatedly write complex expressions to compute a common business concept, a built-in or domain function may be warranted.

However, do not add a function solely for one rare example. Review multiple scenarios and identify stable abstractions.

Each function needs defined signatures, input/output types, nullability, error behavior, side effects, required capabilities, performance constraints, and versioning.

## 17. Designing the Type System from Data Examples

Data examples identify which types the type system must support.

```text
Customer {
    id: UUID
    name: String
    membership: Membership
    joinedAt: DateTime
    creditLimit: Decimal?
}
```

From this data, the team must decide:

- Does `Decimal` have precision and scale?
- Does `DateTime` include a timezone?
- Is `Membership` an enum or a string?
- Is `creditLimit` optional or nullable?
- Can fields be absent from input?
- Are records immutable?
- How is access to a non-existent field handled?

A schema example can serve as input for type checking, serialization, and documentation tests.

## 18. Designing Error Messages from Mistake Examples

Create mistake examples that real users are likely to write.

```text
when order.total > "1000":
    outcome "discount"
```

Diagnostics should state the error location, expected type, received type, related construct, and how to fix it when determinable.

Example diagnostic:

```text
DSL-TYPE-014 at rules/discount.dsl:1:20
Cannot compare Decimal with String.
Use a Decimal literal or convert the input explicitly.
```

Designing error messages from mistake examples avoids generic diagnostics like `invalid expression` that give users no guidance on fixing the code.

## 19. Using Examples to Detect Ambiguity

Syntax can have multiple ways to parse.

```text
a - b - c
```

If associativity is unspecified, the expression could parse as `(a - b) - c` or `a - (b - c)`.

Another example:

```text
match value {
    case A | B => result
}
```

The `|` symbol could mean pattern alternation or bitwise OR depending on position and grammar.

Use contrast examples to confirm the parser has one unambiguous interpretation. If syntax is ambiguous, adjust the grammar or require parentheses.

## 20. Designing Examples for Migration and Versioning

As the DSL evolves, old examples specify behavior to preserve and how to migrate.

Old syntax example:

```text
legacyDate("2025-01-31")
```

New syntax:

```text
date("2025-01-31")
```

Migration examples should show when transformations are equivalent and when users must choose a timezone or format.

A codemod can transform source, yet examples must verify before/after outputs on representative cases. Ambiguous cases should emit diagnostics rather than guessing.

Examples should note language version or runtime requirements if syntax exists only in certain versions. Historical examples should be kept versioned when semantics change.

## 21. Examples as Documentation and Docs as Tests

Documentation can embed code blocks that run automatically. Each example can be extracted and compiled or executed in CI.

Benefits:

- Detects stale documentation.
- Confirms syntax remains valid.
- Ensures expected outputs are accurate.
- Supports versioned documentation.
- Generates playground samples from the same source.

Tag block categories clearly:

- Runnable example.
- Pseudocode.
- Illustrative output.
- Invalid example used to explain diagnostics.

Never blindly execute every code block, as documentation may contain pseudocode or side-effecting examples.

## 22. Reviewing Examples with Domain Experts

Business experts can verify behavior and vocabulary without reading parser implementations.

A review session can ask:

- Do examples reflect real work?
- Do expected outputs match policy?
- Does terminology feel natural?
- Were important exceptions missed?
- Could users interpret the syntax differently?
- Could a rule trigger unintended effects?

Reviews should separate business feedback from syntax decisions. A domain expert can confirm a rule is right without necessarily choosing the best grammar.

## 23. Examples Focused on Safety and Security

Examples must also demonstrate permission boundaries.

A rule reading an order can be simple:

```text
when order.total > 1000000:
    outcome "review"
```

If a program calls a function reading customer profiles, examples should show granted capabilities or clear limits. Never put examples in docs that implicitly allow the DSL to access every service or filesystem.

Security examples can cover allowed vs. denied functions, tenant isolation, resource limits, timeouts, input validation, safe error handling, and ensuring previews produce no side effects.

## 24. Managing an Example Corpus

As examples grow, organize them into a searchable, versioned, reusable corpus.

```text
examples/
  basics/
    expressions.dsl
    variables.dsl
  rules/
    discount.dsl
    shipping.dsl
  types/
    optional-fields.dsl
    union-types.dsl
  errors/
    wrong-type.dsl
    missing-symbol.dsl
  migration/
    v2-to-v3/
      before.dsl
      after.dsl
  integration/
    host-functions.dsl
```

Each example can include metadata:

- ID.
- Feature.
- Language version.
- Expected result or diagnostic.
- Whether side effects occur.
- Input trust level.
- Documentation references.
- Test owner.

A structured corpus avoids copying the same example into multiple places where variants gradually drift.

## 25. Example Review and Change Process

When adding syntax or semantics, pull requests should add new examples or update existing ones.

Reviews can check:

- Does the example reflect real use cases?
- Are happy paths and boundaries covered?
- Was expected output independently verified?
- Are executable tests included?
- Is version metadata present?
- Are migration examples included for breaking changes?
- Are negative examples and diagnostics included?
- Are security implications addressed?

If a change is invisible to users, public examples may not be needed, though implementation tests are still required.

## 26. Common Mistakes in Example-Driven Design

**Using happy paths only.** The design misses nulls, boundaries, invalid inputs, and conflicts. Add negative and edge examples.

**Letting syntax lead the domain.** The language mirrors compiler structure rather than user work. Start from real scenarios and vocabulary.

**Generalizing from a single example.** The grammar becomes overly specialized. Collect multiple scenarios before locking abstractions.

**Examples without expected results.** Correct behavior cannot be verified. Record inputs alongside expected outputs or diagnostics.

**Examples not running in CI.** Docs and implementation drift apart. Turn runnable examples into executable specifications.

**Expected outputs generated from the tested implementation.** Tests can rubber-stamp bugs. Use independent specifications or oracles.

**Omitting language versions.** Users copy unsupported syntax. Attach version and runtime requirements.

**Treating pseudocode as real code.** Readers cannot tell which blocks run. Tag example types explicitly.

**Skipping editor and formatter trials.** Syntax readable on a page can be painful to type. Test inside real tooling.

**Failing to check ambiguity.** A simple example can mask multiple parses. Use contrast expressions and AST expectations.

**Silently editing historical examples.** Old-version docs lose accuracy. Keep versioned examples or document changes clearly.

**Examples with dangerous side effects.** Users trying examples could mutate real data. Use safe fixtures and sandboxes.

## 27. Process for Example-Driven DSL Design

This process can proceed in sequence:

1. Collect domain scenarios from users, workflows, and real data.
2. Describe inputs, expected behavior, exceptions, and constraints for each scenario.
3. Categorize happy path, boundary, negative, conflict, security, and integration cases.
4. Identify recurring vocabulary and domain concepts.
5. Prototype multiple syntax representations for the same behavior.
6. Review readability with users and domain experts.
7. Derive grammar and AST constructs from examples sharing structure.
8. Define semantics, type rules, evaluation order, and error behavior.
9. Create executable fixtures with expected results or diagnostics.
10. Add progressively complex examples for tutorials.
11. Check ambiguity, Unicode, nulls, numeric boundaries, and side effects.
12. Use examples to test formatters, language servers, and editor ergonomics.
13. Attach language versions and migration examples.
14. Organize a shared corpus for documentation, tests, and playgrounds.
15. Require example updates whenever public syntax or semantics change.

## 28. Self-Check Questions

1. What is example-driven design, and why does it fit DSLs?
2. Why cannot a single example replace a semantic specification?
3. What components should a domain scenario record?
4. What purposes do happy path, boundary, negative, and conflict examples serve?
5. How do you derive vocabulary from examples without turning every term into a keyword?
6. Why are multiple examples needed before finalizing a grammar?
7. By what criteria should syntax alternatives be compared?
8. How can examples help define evaluation order and null semantics?
9. What is an executable specification?
10. What kinds of outputs can golden examples store?
11. How do progressive examples support learners?
12. How should negative examples provide diagnostics and fixes?
13. How does an example matrix uncover missing feature coverage?
14. How do user journeys guide tooling design beyond grammar?
15. Why do examples need language version metadata?
16. How do you run code examples in documentation without executing pseudocode?
17. Which aspects should domain experts review in examples?
18. What metadata does an example corpus need to stay reusable?
19. How do you detect syntax ambiguity using contrast examples?
20. Design an example set for a discount calculation DSL, including scenarios, syntax, expected results, boundaries, invalid cases, and migration.

Example-driven design starts a DSL from the work users need to do and grows it into a language with clear rules. When examples cover normal cases, exceptions, errors, and integrations, they bridge the domain, syntax, semantics, implementation, documentation, and test suite.
