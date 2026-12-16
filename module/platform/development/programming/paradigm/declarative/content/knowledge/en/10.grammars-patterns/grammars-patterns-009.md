# Separating Syntax Rules from Post-Parse Business Semantics

A declarative language often lets users write rules in syntax close to business terminology: filtering orders, applying discounts, describing constraints, or declaring desired state. To execute safely and consistently, the system must separate two questions: **does the text follow the language's valid structure?** and **does that structure have valid meaning in the business domain?**

The grammar defines which strings count as syntactically valid statements. Parsing converts that string into a structure such as an abstract syntax tree (AST). Afterward, semantic analysis stages verify field names, data types, units, permissions, and business rules. Only when required checks pass does the engine evaluate the rule or build an execution plan.

Separating these layers lets a DSL keep stable syntax while the business model evolves, and ensures errors are reported in the right place. A statement can be grammatically valid yet meaningless, such as comparing an amount of money with a text string or applying a discount exceeding allowed limits.

## 1. A Rule Has Two Layers of Meaning

Suppose a sales system allows declaring discount rules. An administrator wants to write:

```text
rule gold_order_discount
when customer.tier == GOLD and order.total >= 1000000 VND
then discount 10%;
```

The business intent is: if the customer belongs to the GOLD tier and the order total is at least one million Vietnamese Dong, the system produces a 10% discount decision.

To accept this rule, the system must answer two groups of questions:

| Layer | Question | Examples |
|---|---|---|
| Syntax | Are keywords, names, operators, and terminators in the right positions? | Has `rule`, `when`, `then`; expression has `and`; action has percentage and `;` |
| Semantics | Do components exist, match types, and satisfy business rules? | `customer.tier` is customer tier; `GOLD` is a valid tier; `order.total` is VND money; discount rate is within allowed bounds |

The parser can accept `discount 150%;` because it is well-formed per the grammar. However, the semantic checker can reject it because policy only allows discounts from 0 to 50%. Conversely, if `then` is omitted, the parser must report a syntax error before examining the discount rate.

## 2. Grammar Describes the Shape of Statements

Formal grammar can be described using EBNF (Extended Backus–Naur Form). For the simple discount DSL above, an illustrative grammar is:

```ebnf
rule          = "rule", identifier,
                "when", expression,
                "then", action, ";" ;

expression    = disjunction ;
disjunction   = conjunction, { "or", conjunction } ;
conjunction   = negation, { "and", negation } ;
negation      = [ "not" ], comparison ;
comparison    = primary, [ comparator, primary ] ;

primary       = qualifiedName | literal | "(", expression, ")" ;
qualifiedName = identifier, { ".", identifier } ;

comparator    = "==" | "!=" | ">" | ">=" | "<" | "<=" ;
literal       = number, [ currencyCode ]
              | string
              | "true"
              | "false" ;

action        = "discount", number, "%" ;
identifier    = letter, { letter | digit | "_" } ;
number        = digit, { digit }, [ ".", digit, { digit } ] ;
currencyCode  = "VND" | "USD" | "EUR" ;
```

This is a simplified illustrative grammar, not a full lexer/parser specification for a production system. A real implementation must also define whitespace, comments, string escapes, Unicode characters, decimal formatting, and exact token positions.

The grammar enables the parser to recognize overall structure:

- A declaration begins with `rule`, followed by a rule name.
- `when` introduces the condition expression.
- `then` introduces the action.
- Expressions can combine conditions using `and`, `or`, `not`, and comparisons.
- The `discount` action takes a percentage value.

The grammar does not need to know whether `GOLD` is a valid customer tier or whether one million VND qualifies for a promotion. Those are questions for the semantic step.

## 3. Operator Precedence Also Belongs to Syntax

An expression can be read multiple ways without defined operator precedence. Example:

```text
A or B and C
```

Typically, `and` has higher precedence than `or`, so the expression is read as:

```text
A or (B and C)
```

To group differently, the author uses parentheses:

```text
(A or B) and C
```

In the EBNF above, `disjunction` contains `conjunction`s, and `conjunction` contains `negation`s. This stratification expresses that `and` groups before `or`. The parser therefore produces an AST with unambiguous grouping; the evaluator does not have to guess intent from raw characters.

The grammar must also define operator associativity, such as subtraction usually being left-associative: `a - b - c` is read as `(a - b) - c`. For chained comparison operators like `a < b < c`, the DSL must decide whether to permit chaining or require `a < b and b < c`. Do not leave interpretation up to each parser implementation.

## 4. The Parser Builds an AST, Not Business Policy

Once the lexer splits tokens and the parser validates structure, the system can build an AST. For the discount example, the conceptual tree looks like:

```text
Rule(name = "gold_order_discount")
├── Condition: AND
│   ├── EQUAL
│   │   ├── Field(customer.tier)
│   │   └── Name(GOLD)
│   └── GREATER_OR_EQUAL
│       ├── Field(order.total)
│       └── Money(1000000, VND)
└── Action: Discount(10, PERCENT)
```

The AST preserves structure and relationships between components. It does not need to keep every original parenthesis or whitespace span because those details generally do not affect meaning. If tooling needs to highlight code or underline errors, the parser can store source spans (start/end positions) on each node.

A compact Java data model illustrating the AST:

```java
sealed interface Expr permits And, Or, Not, Compare, FieldRef, Literal {}
sealed interface Action permits Discount {}

enum Operator { EQ, NE, GT, GE, LT, LE }

record And(Expr left, Expr right) implements Expr {}
record Or(Expr left, Expr right) implements Expr {}
record Not(Expr operand) implements Expr {}
record Compare(Expr left, Operator operator, Expr right) implements Expr {}
record FieldRef(List<String> path) implements Expr {}
record Literal(Object value, String unit) implements Expr {}

record Rule(String name, Expr condition, Action action) {}
record Discount(BigDecimal percentage) implements Action {}
```

This is an illustrative model; production code needs type-safe value representations, per-node validation, and appropriate constructors. The benefit of an AST is that downstream steps operate on a typed structure rather than re-parsing strings repeatedly.

## 5. What Does Semantic Analysis Do?

Once an AST is built, the system checks whether that structure can be interpreted in the business context. Common tasks include:

### Name Resolution

Every referenced name must resolve in a valid environment. For example:

- `customer.tier` must be a field exposed by the DSL.
- `order.total` must exist in the data model.
- `GOLD` must be a defined customer tier.
- `discount` must be an action allowed in this rule category.

If someone writes `customer.tire`, the parser can still build `FieldRef(customer.tire)` because the string is syntactically well-formed as a name. Only the name resolver discovers that `tire` does not exist in the model.

### Type Checking

Operators must be applied to compatible types. Example:

```text
customer.tier == GOLD
order.total >= 1000000 VND
```

The first comparison needs two values of the customer-tier type. The second comparison needs two monetary values with compatible units. The expression `order.total >= "one million"` may be syntactically valid yet ill-typed.

### Unit and Value Domain Checking

Money is not merely a decimal number; it carries a currency unit. Comparing `100 USD` with `1000000 VND` requires exchange-rate and rate-timestamp rules, or must be rejected if the DSL does not support currency conversion.

A discount rate of `150%` can parse into a percentage number yet be invalid if policy confines discounts to 0 through 50. Such bounds are semantic conditions or business checks, not syntactic structure.

### Context and Permission Checking

A field may exist yet not be permitted in every rule type. For example, a DSL for customer support agents might forbid reading internal credit-risk fields. The system must verify access permissions and data scope before evaluation.

### Cross-Rule Consistency Checking

Two individual rules may each be valid yet conflict when both apply. For example, one rule gives 10% off and another gives 20% off on the same order. The system needs a conflict-resolution policy: pick highest priority, stack, take the maximum, or report a conflict. Results must not depend arbitrarily on file order or load order unless explicitly specified.

## 6. From AST to Type-Checked Representation

A clean architecture often produces an intermediate representation after semantic checking. The initial AST may hold unresolved names; a typed AST or intermediate representation (IR) replaces them with resolved references and concrete data types.

For example, the node:

```text
Field(customer.tier)
```

can be lowered into:

```text
ResolvedField(
    entity = Customer,
    field = tier,
    type = CustomerTier
)
```

Then the evaluator does not need to look up the name `tier` from scratch on every order. It can read the resolved field directly via validated metadata. Similarly, the literal `1000000 VND` can be normalized into a `Money` value with explicit type and currency unit.

The IR is also a good boundary for optimization. The engine can normalize expressions, combine pure conditions, or generate query plans without altering meaning. Every transformation must preserve semantics; if that cannot be proven, do not apply the optimization.

## 7. Static Semantics vs. Dynamic Semantics

Semantic checks can be divided into two broad groups.

**Static semantics** can be checked before executing rules:

- Do field names and functions exist?
- Are types compatible?
- Do literals conform to valid formats and value domains?
- Is the action permitted in this context?
- Does the rule reference valid data or schema versions?

**Dynamic semantics** describe what happens when evaluating a rule against a specific data state:

- If `customer.tier` is GOLD and the order total meets the threshold, the condition evaluates to true.
- If a field has no value, the condition behaves according to the defined null/unknown policy.
- If multiple rules match simultaneously, the engine applies the priority or combination policy.
- Actions produce decisions or state-change requests under the runtime contract.

A rule can pass static checks yet match zero records at runtime. That is not a syntax error or a type error; it is the evaluation result on current data.

## 8. Distinguishing Syntax Errors, Semantic Errors, and Execution Errors

Layer separation enables more accurate error messages:

| Error Type | Example | Stage Detected |
|---|---|---|
| Lexical error | Character `@` belongs to no token | Lexer |
| Syntax error | Missing `then`, missing `;`, unbalanced parentheses | Parser |
| Name resolution error | `customer.tire` does not exist | Semantic analyzer / name resolver |
| Type error | Comparing Money with String | Type checker |
| Domain/business error | 150% discount exceeds policy | Business validator |
| Runtime data error | Required value missing or data violates runtime assumptions | Evaluator / runtime |
| External action failure | Database or service applying the action fails | Integration / execution layer |

For example, the following inputs should yield different errors:

```text
rule r when customer.tier == GOLD then discount 10%;
```

Syntactically valid; whether semantically valid depends on schema and policy.

```text
rule r when customer.tier == GOLD discount 10%;
```

Missing keyword `then`, so syntax error.

```text
rule r when customer.unknownField == GOLD then discount 10%;
```

Well-formed syntax, but name resolution error if that field does not exist.

```text
rule r when order.total >= "many" then discount 10%;
```

Parses into a comparison of two expressions, but type error if Money cannot be compared with String.

Error messages should point out source location, offending field or operator, and an appropriate fix suggestion. Avoid reporting every case as "invalid rule," leaving users unable to tell whether to fix syntax, schema, or policy.

## 9. Action Semantics and Side-Effect Boundaries

A DSL can describe conditions and actions. However, evaluating conditions and executing side effects should be cleanly separated.

For discount rules, evaluation can return a pure decision:

```java
record DiscountDecision(
    boolean matched,
    BigDecimal percentage,
    String ruleId
) {}
```

The engine reads the type-checked AST, evaluates the condition against the order context, and produces a `DiscountDecision`. A separate component applies the decision to the order, writes audit logs, or emits events. That way, testing a rule will not accidentally persist data or send notifications.

If the DSL permits invoking actions directly, the contract must state clearly:

- Are actions idempotent?
- When multiple rules match, does the action run once or multiple times?
- If an action fails, are earlier actions rolled back?
- Can rules re-run when data changes?
- Are permissions and resource limits enforced on invoked functions?

Especially in desired-state systems, controllers may evaluate the same configuration repeatedly. Actions must be designed around target state and safe re-execution rather than assuming each statement runs exactly once.

## 10. The Same Layer Separation Appears in SQL, Java, and Configuration

DSLs are not the only place with grammars and semantics. Many programming platforms share similar layers:

| System | Syntax / Parsing | Semantic Analysis and Execution |
|---|---|---|
| SQL | Parser validates `SELECT`, `FROM`, `WHERE`, expressions, and query structure | Binder resolves tables/columns, checks types/permissions; planner picks plan; database executes |
| Java | Lexer/parser checks program and expression structure | Compiler resolves names, checks types, overloads, and access; JVM executes bytecode |
| Java Stream | Java compiler parses lambdas and API calls as Java expressions | Type checker validates generic/function types; Stream runtime runs pipeline per API contract |
| Prolog/Datalog | Parser accepts facts, rules, and queries per language grammar | Engine solves variables, applies rules, unification or fixed-point evaluation |
| Constraint model | Parser/API constructs expressions and constraints | Model checker validates domains/types; solver propagates, branches, and optimizes |
| Desired-state YAML/JSON | Parser validates document structure | Schema/API validation checks fields, types, permissions; controller reconciles actual state |

In SQL, a column name can be syntactically valid yet absent from the referenced table. In Java, an expression can parse yet fail compilation due to incompatible types. In YAML configuration, a document can parse into a map yet be rejected by an API because a field has the wrong type or unsupported value. All three show that successful parsing does not equate to valid program or configuration meaning.

## 11. Do Not Let the Parser Become a Policy Container

A maintainable design keeps the grammar small and stable while business rules live in the semantic analyzer, schema, or appropriate policy engine.

For instance, do not create separate grammar rules for each customer tier:

```ebnf
goldRule = "gold_customer_rule", ... ;
silverRule = "silver_customer_rule", ... ;
```

Instead, the grammar only needs to understand names and expressions:

```ebnf
comparison = qualifiedName, comparator, value ;
```

The semantic analyzer determines that `customer.tier` has type `CustomerTier` and `GOLD` is a valid enum value. When the business adds a `PLATINUM` tier, the system can update the schema or enum data without touching the grammar or parser.

Similarly, a 50% maximum discount should live in configuration policy or a domain validator rather than being hardcoded into the grammar. That way, policy updates do not require releasing a new parser.

However, if the business genuinely introduces a new language construct, such as `within business_hours`, that is a grammar change and may warrant bumping the DSL version. Distinguish syntactic changes from changes to domain values or rules.

## 12. Testing Each Layer Independently

DSL testing should cover lexer, parser, AST, semantic analyzer, and evaluator. If only end-to-end results are tested, it is hard to tell whether a bug lies in the grammar, schema, or business logic.

| Layer | Positive Tests | Negative Tests |
|---|---|---|
| Lexer | Recognize keywords, identifiers, numbers, currency units, strings | Unknown characters, unclosed strings, malformed numbers |
| Parser | Statements matching grammar produce expected AST | Missing keywords, wrong order, wrong parentheses/terminators |
| AST | Correct `and`/`or` precedence, correct node structure | Does not produce wrong nodes or lose parenthesized grouping |
| Name resolution | Fields and enums present in schema | Nonexistent fields, ambiguous names |
| Type checking | Money compared to Money, enum to enum | Money compared to String, Boolean used as number |
| Business validation | Discount within bounds, permitted action | Excess percentage, unauthorized action |
| Evaluation | Matching context produces right decision | Non-matching context, null data per policy |
| Integration | Decision applied and audited properly | Service failure, retry, rollback, or re-execution |

Several useful testing techniques:

- **Golden tests:** store inputs and expected ASTs/diagnostics to detect parser changes.
- **Property-based tests:** generate expressions and verify the parser/evaluator preserve defined properties.
- **Round-trip tests:** parse then pretty-print, then parse again and compare normalized ASTs.
- **Differential tests:** evaluate the same expression using both an interpreter and an SQL backend if both support a common semantic subset.
- **Boundary tests:** test exact thresholds, one unit below, one unit above, and null values.
- **Negative tests:** verify errors are reported at the right layer with useful source locations.

## 13. Security When Accepting Rules from Users

A DSL allowing users to declare rules is still an input surface that must be protected. Never turn user strings into Java code and invoke `eval` or compile and run arbitrary code. The parser should accept only constructs permitted by the grammar; the semantic analyzer should resolve only fields and functions on an allowlist.

Measures to consider:

- Limit document length, AST depth, and node counts to prevent resource-exhaustion inputs.
- Cap function call counts, query complexity, and evaluation time.
- Disallow access to reflection, filesystem, network, or internal APIs unless the DSL requires it.
- Enforce authorization on every field and action, not just at login.
- Use parameter binding when translating conditions to SQL; never concatenate input strings into queries.
- Record rule versions, authors, effective timestamps, and validation results.

A rule that passes parsing and type checking may still not be authorized to run under a specific tenant or role. Authorization is part of execution semantics and must be checked in the appropriate context.

## 14. Grammar Evolution and Backward Compatibility of Legacy Rules

DSLs typically outlive a single application release. When the grammar changes, old rules may fail to parse or be interpreted differently. Several principles help mitigate risk:

1. Version the language or schema for incompatible changes.
2. Avoid silently changing operator precedence.
3. Have the parser emit deprecation warnings for syntax scheduled for removal before rejecting it.
4. Store versioned ASTs/IRs or rule snapshots when historical decisions must be reproducible.
5. Run the test suite across all existing rules before releasing a new grammar.
6. Separate policy data from the grammar so business threshold changes do not require a new parser.

If a rule is re-evaluated months later, the system needs to know which grammar, schema, and policy versions produced the earlier decision. Without storing associated versions, the same text string can yield a different outcome after the data model or policy evolves.

## 15. Pipeline from Text to Decision

Processing layers can be summarized as follows:

```text
DSL text
    |
    v
Lexer: recognize tokens
    |
    v
Parser: validate grammar and build AST
    |
    v
Semantic analysis
  - resolve names
  - check types and units
  - check domains and permissions
  - check rule conflicts
    |
    v
Typed AST / IR
    |
    v
Evaluator or query planner
    |
    v
Decision / result
    |
    v
Controlled side-effect layer
```

Not every system has each module separated identically as shown. A compiler or framework may merge certain steps. What matters is keeping responsibilities distinguishable: grammar defines shape, semantic analysis confirms meaning, the engine evaluates or plans, and the side-effect layer performs permitted actions.

## 16. How to Decide Whether a Change Belongs to Grammar or Semantics

When a new requirement arrives, ask:

1. Do users need a new statement construct, or merely a new business field/value?
2. Do tokens, operators, component order, or expression grouping change?
3. Can the existing structure express the requirement while needing additional type, permission, or bound checks?
4. Does the new rule apply statically to every document or depend on runtime data?
5. Could the change cause old rules to be interpreted differently?
6. Is a DSL or schema version bump needed?

For example, adding the `PLATINUM` customer tier is usually a value-domain and enum-data change; the grammar can stay intact. Adding a `matches` operator or new grouping syntax is a grammar change requiring parser support. Changing maximum discount from 50% to 40% is a policy change; never edit the grammar just because a numeric threshold changed.

Separating syntax rules from business semantics makes a DSL easier to evolve and govern. The parser answers "does this structure conform to the language?", the semantic analyzer answers "is this structure valid under the current model and policy?", and the engine answers "what is the result when applied to this data?" Keeping these three questions separate delivers clear error messages, layered testing, safe optimization, and business evolution without rewriting the language every time.
