# Designing Business-Friendly Syntax with Precise Semantics

## 1. Purpose of a DSL

A domain-specific language (DSL) is a language designed for a specific problem domain. It provides vocabulary, structures, and operations tailored to how people in that field describe their work.

Examples:

- A pricing DSL describes discount conditions and how final prices are calculated.
- A routing DSL describes conditions for choosing a warehouse or carrier.
- An authorization DSL describes who may perform which action on which resource.
- A query DSL describes data to retrieve and filter criteria.
- A configuration DSL describes the desired state of a service.

A good DSL lets authors express intent at the business level, while the engine is responsible for parsing and executing according to a defined contract.

The goal is not to make syntax resemble natural language so closely that anything can be written arbitrarily. The goal is to create a language close enough to domain terminology to be readable, yet formal enough for a compiler or interpreter to determine precisely:

- Which structures are valid?
- Which data does each name refer to?
- What type does an expression have?
- What do operators mean and what is their precedence?
- In what order are rules selected?
- How are missing or invalid data handled?
- What outcomes can execution produce?
- Which operations are prohibited?

That is how a DSL supports declarative programming: authors describe conditions and desired outcomes, and the engine interprets them under stable semantics.

## 2. Business-Friendly Does Not Mean Natural Language

A requirement such as:

~~~text
Ship the order quickly when the customer is important,
unless the destination is restricted.
~~~

may be understandable to humans yet ambiguous to machines:

- How fast is "quickly"?
- Is "important" determined by customer tier, revenue, or rating score?
- Which list defines "restricted," and as of what point in time?
- If the customer is important but the address is restricted, which rule wins?
- Does "ship" mean deciding on a shipping plan or actually calling a carrier?

A DSL should require those concepts to be defined:

~~~text
policy "priority-shipping" version 1 {
  input customer: Customer
  input destination: Destination
  input context: ShippingContext

  decide first_match {
    when customer.tier == CustomerTier.GOLD
      and not (destination.country in context.restrictedCountries)
    then approve(method = ShippingMethod.EXPRESS);

    otherwise reject(code = "DESTINATION_RESTRICTED");
  }
}
~~~

This is still illustrative syntax, yet each element can be bound to a concrete field, type, and rule.

A business-aligned language should narrow the gap between domain terminology and DSL names. It should not hide technical decisions that must be explicitly stated.

## 3. Start from the Domain Model, Not from Punctuation

Before choosing curly braces, colons, or keywords, define the domain model:

- Entities: `Order`, `Customer`, `Destination`, `Shipment`.
- Attributes: `status`, `tier`, `country`, `weight`.
- Values: `PAID`, `GOLD`, `VN`, `EXPRESS`.
- Quantities: money, mass, duration, distance.
- Actions or outcomes: `approve`, `reject`, `select`, `calculate`.
- Conditions: `equals`, `greater than`, `belongs to`, `exists`.
- Data sources: request input, snapshot, catalog version.

A glossary table can be agreed upon with domain experts:

| Business term | Name in DSL | Type |
| --- | --- | --- |
| Order status | `order.status` | `OrderStatus` |
| Customer tier | `customer.tier` | `CustomerTier` |
| Destination country | `destination.country` | `CountryCode` |
| Package weight | `order.weight` | `Mass` |
| Order total | `order.total` | `Money` |
| Request timestamp | `context.requestedAt` | `Instant` |

Names should reflect domain concepts, not internal database column or class names unless those details are part of the DSL contract.

## 4. Choose the DSL Scope

Before designing, define where the DSL's responsibilities stop:

| Scope | Example | Characteristics |
| --- | --- | --- |
| Expression DSL | Conditions and calculations | Small, easy to embed in configuration |
| Rule DSL | Multiple conditions and conclusions | Needs precedence and conflict semantics |
| Query DSL | Filtering, joins, projections | Needs a data model and query planning |
| Workflow DSL | Steps and states | Needs orchestration, error handling, and recovery |
| Configuration DSL | Desired state and parameters | Needs merging, defaults, and validation |
| Policy DSL | Permissions, limits, decisions | Needs fail-safe behavior, auditing, and versioning |

Do not lump everything into a single language merely because they share declarative syntax. A Boolean expression and a side-effecting workflow have very different semantic requirements.

Keeping the DSL small within its chosen scope keeps grammar, type system, diagnostics, and security manageable.

## 5. External DSL vs. Embedded DSL

There are two common implementation approaches.

An **External DSL** has its own syntax, stored in files or sent via APIs. It typically requires its own lexer/parser, AST, validator, and runtime.

~~~text
policy.shipping
rules/order-policy.dsl
~~~

Advantages:

- People who do not write Java can still read or edit it.
- Syntax can be designed closely to the domain.
- Can be versioned, audited, and statically analyzed independently.

Costs:

- Must build a parser and tooling.
- Must maintain the grammar and compatibility.
- Requires strong error messages and editor support.

An **Embedded DSL** uses the syntax of a host language such as Java, Kotlin, or Scala:

~~~java
Specification<Order> eligible =
    hasStatus(OrderStatus.PAID)
        .and(totalAtLeast(minimumTotal))
        .and(destinationIn(allowedCountries));
~~~

An embedded DSL reuses the host language's compiler, type checker, and IDE. However, syntax is constrained by that language and may require users to understand Java/Kotlin.

Choose external or embedded based on users, specification lifecycle, security requirements, and operational cost.

## 6. Design from Business Examples

Suppose you need to describe a shipping policy:

- Only process paid orders.
- Package weight must not exceed the service limit.
- Only ship to supported countries.
- If multiple rules match, the first rule wins.
- If no rule matches, reject with a specific reason code.

An illustrative DSL:

~~~text
policy "standard-shipping" version 1 {
  input order: Order
  input destination: Destination

  decide first_match {
    when order.status == OrderStatus.PAID
      and order.weight <= 20 kg
      and destination.country in [CountryCode.VN, CountryCode.SG]
    then approve(method = ShippingMethod.STANDARD);

    otherwise reject(code = "NO_ELIGIBLE_SERVICE");
  }
}
~~~

Readers can recognize the business intent, while the engine can still parse, type-check, and evaluate expressions deterministically.

Identifiers like `OrderStatus.PAID`, `ShippingMethod.STANDARD`, `Order`, and `Destination` are not arbitrary strings. They must be declared in the type environment or catalog trusted by the DSL.

## 7. Grammar Is the Syntactic Contract

Grammar specifies which token sequences form valid programs. A small grammar can be written in EBNF:

~~~ebnf
policy        = "policy", string, "version", integer,
                "{", inputDecl, { inputDecl }, decisionBlock, "}" ;

inputDecl     = "input", identifier, ":", typeName ;

decisionBlock = "decide", "first_match", "{",
                ruleClause, { ruleClause }, otherwiseClause,
                "}" ;

ruleClause    = "when", expression, "then", decision, ";" ;

otherwiseClause
              = "otherwise", decision, ";" ;

decision      = "approve", "(", argumentList, ")"
              | "reject", "(", argumentList, ")" ;

argumentList  = argument, { ",", argument } ;
argument      = identifier, "=", ( literal | nameRef ) ;

expression    = orExpr ;
orExpr        = andExpr, { "or", andExpr } ;
andExpr       = notExpr, { "and", notExpr } ;
notExpr       = "not", notExpr | comparison ;
comparison    = primary, [ compareOp, primary | "in", listLiteral ] ;

compareOp     = "==" | "!=" | "<" | "<=" | ">" | ">=" ;
primary       = nameRef, [ "(", [ expression, { ",", expression } ], ")" ]
              | literal
              | "(", expression, ")" ;

literal       = string | number | boolean | quantity ;
quantity      = number, unitName ;
listLiteral   = "[", [ listItem, { ",", listItem } ], "]" ;
listItem      = literal | nameRef ;
nameRef       = identifier, { ".", identifier } ;
typeName      = identifier, { ".", identifier } ;
identifier    = letter, { letter | digit | "_" } ;
unitName      = identifier ;
integer       = digit, { digit } ;
number        = [ "-" ], digit, { digit }, [ ".", digit, { digit } ] ;
boolean       = "true" | "false" ;
string        = '"', { stringChar | escape }, '"' ;
stringChar    = ? any Unicode scalar except quote, backslash, CR and LF ? ;
escape        = ? backslash followed by quote, backslash, n, r or t ? ;
letter        = ? ASCII letter A-Z or a-z ? ;
digit         = "0" | "1" | "2" | "3" | "4"
              | "5" | "6" | "7" | "8" | "9" ;
~~~

The grammar above is an illustrative example, not a standard for any existing DSL. When implementing, you still need to complete string escape and comment handling in the lexer, permitted function signatures, arithmetic operators, and additional decision types.

The example grammar restricts identifiers to ASCII letters, digits, and underscores. If Unicode identifiers are needed, normalization and identifier comparison rules must be defined rather than left to locale or platform defaults.

The key point is that grammar specifies syntactic structures cleanly instead of vague rules like "any line containing a condition."

## 8. Grammar Must Specify Tokens and Lexical Rules

Parsers typically operate on tokens produced by a lexer. A DSL should specify:

- Which characters can start and continue an identifier.
- Whether keywords are case-sensitive.
- How string literals escape quotes and newlines.
- Whether number literals allow signs, fractional parts, and exponents.
- How unit suffixes are recognized.
- Which syntax is used for comments.
- Whether whitespace and newlines are significant or merely separators.
- Whether Unicode identifiers are permitted.

Example:

~~~text
MAX_WEIGHT
maxWeight
"Customer is active"
20 kg
12.50 USD
~~~

If `OrderStatus.PAID` is an enum literal, the parser should retain the name-reference structure so the semantic resolver can distinguish it from a field like `order.status`. If `USD` is a currency code, the grammar and type checker must recognize it as a currency unit, not merely a string token.

Never let the lexer or parser guess formatting based on the host machine's locale. Configuration DSLs generally need a stable, machine-readable format.

## 9. Precedence and Associativity

The expression:

~~~text
A or B and C
~~~

needs a single unambiguous reading. A common choice is:

1. Primary and comparison operators.
2. `NOT`.
3. `AND`.
4. `OR`.

Under that rule:

~~~text
A or B and C
~~~

parses as:

~~~text
A or (B and C)
~~~

Grammar can encode precedence through nonterminal layers such as `orExpr`, `andExpr`, and `comparison`. This is clearer than relying on undocumented parser behavior.

Support parentheses so authors can express grouping explicitly:

~~~text
(A or B) and C
~~~

For arithmetic operators, also publish precedence for multiplication, division, addition, subtraction, and unary minus. Do not assume users will guess right solely from familiar symbols.

## 10. Syntactic Validity vs. Static Semantics

Grammar answers whether a character sequence is structurally well-formed. It does not guarantee the expression makes sense.

Example:

~~~text
order.weight <= "heavy"
~~~

This may be grammatically valid if both sides are primary expressions, yet type-invalid because `Mass` cannot be compared with `String`.

A DSL needs at least two layers of checks:

- **Syntax validation:** do tokens and structure match the grammar?
- **Semantic/type validation:** do names exist, are types compatible, are operators applicable, and are values valid?

Semantic errors should be caught before execution whenever possible. A policy should not be published merely because the parser can build an AST.

## 11. Type System Makes Intent Precise

The type system should model domain types, not just primitives:

| DSL type | Meaning | Example |
| --- | --- | --- |
| `Boolean` | True/false condition | `order.isPaid` |
| `String` | Text | `customer.name` |
| `Integer` | Whole number | `item.quantity` |
| `Decimal` | Decimal number | `order.total` |
| `Money` | Monetary amount with currency | `100 USD` |
| `Mass` | Weight with unit | `20 kg` |
| `Instant` | Point in time | `context.now` |
| `Duration` | Length of time | `30 min` |
| `Enum` | Finite set of values | `OrderStatus.PAID` |
| `List<T>` | List of elements of type `T` | `["VN", "SG"]` |
| `Option<T>` | Potentially absent value | `customer.middleName` |

The type checker must know which fields exist on `Order`, `Destination`, and other inputs. It must also know which comparisons are valid.

For example:

- `Money` can only be compared directly when currencies are compatible.
- `Mass` can only be compared after unit normalization or conversion.
- `Instant` can be compared with `Instant`.
- `Instant` cannot be added to `Money`.
- `List<CountryCode>` may only contain valid country codes.

## 12. Literals with Units

Literals with units clarify physical and domain quantities:

~~~text
20 kg
5 km
30 min
100 USD
~~~

If the input `order.weight` has type `Mass`, the comparison:

~~~text
order.weight <= 20 kg
~~~

can be valid. If `order.weight` were `Money`, the exact same expression must be rejected during type checking.

The engine must specify:

- Which units are supported?
- What is the internal canonical unit?
- Is automatic conversion within the same dimension allowed?
- Where does rounding happen?
- What error is reported for incompatible units?
- Is currency conversion permitted, and where do exchange rates come from?

Converting `kg` to `g` is a deterministic unit conversion. Converting `USD` to `VND` depends on exchange rates and timestamps, so it cannot be treated as a constant conversion.

## 13. Enum Types Instead of Arbitrary Strings

Avoid using free-form strings for finite states:

~~~text
order.status == "PAID"
~~~

Better is:

~~~text
order.status == OrderStatus.PAID
~~~

`OrderStatus.PAID` resolves to an `OrderStatus` value. Consequently:

~~~text
order.status == CustomerTier.GOLD
~~~

is rejected because `GOLD` belongs to `CustomerTier`, not `OrderStatus`.

Enums catch typos, enable autocomplete, and allow the engine to verify compatibility. If the domain has states dynamically extended by external systems, use a type with different semantics rather than pretending it is a closed enum.

## 14. Missing Values, Null, and Option

A DSL must define how a nonexistent field, a `null` field, and a default value differ.

One design option is using `Option<T>`:

~~~text
customer.middleName: Option<String>
~~~

Authors must check presence before reading the value:

~~~text
isPresent(customer.middleName)
and customer.middleName.value == "An"
~~~

Another option is supporting null-safe operators or `exists` expressions. Regardless of the choice, semantics must be documented.

Do not let `null` silently evaluate to `false` in every comparison if users are unaware of it. If the DSL wants three-valued logic like SQL, define `TRUE`, `FALSE`, and `UNKNOWN` along with truth tables.

## 15. Boolean Semantics and Short-Circuiting

A DSL can choose two-valued Boolean logic if inputs are fully validated prior to evaluation:

- `AND` returns true when both sides are true.
- `OR` returns true when at least one side is true.
- `NOT` inverts true and false.

If `Option` or `UNKNOWN` is supported, semantics must be extended explicitly.

Short-circuiting also needs to be defined. One option:

- `AND` evaluates the left side first; if false, the right side does not need evaluation.
- `OR` evaluates the left side first; if true, the right side does not need evaluation.
- Expressions must be pure, with no side effects.

When expressions are pure and have no observable errors, evaluation order does not affect the outcome. If operations can fail—such as division by zero—short-circuit rules must be documented and tested.

## 16. Choosing Semantics for Rule Matching

When multiple rules match, the engine must follow a policy:

| Policy | Behavior |
| --- | --- |
| First match | Selects the first matching rule |
| Highest priority | Selects the rule with the highest priority |
| All matches | Returns all matching rules |
| Unique match | Requires exactly one rule to match, otherwise errors |
| Collect decisions | Combines results using a defined composition operation |

The DSL example above uses `first_match`. That means declaration order is part of the semantics: if two rules match, the one appearing first wins.

If you want declaration order not to matter, use explicit numeric priorities or `unique match`. Never let the engine arbitrarily pick rules based on hash map iteration order or file load order.

## 17. Define Behavior When No Rule Matches

Options include:

- Require an `otherwise` clause.
- Return `NoMatch` as a typed outcome.
- Use a configured default decision.
- Report an error if the policy requires a decision.

For security, payment, or quota policies, the default should fail closed when no safe decision can be determined. For recommendation systems, no-match may be a normal outcome.

Never automatically treat no-match as allow. That can create vulnerabilities when new rules have not yet been declared or input data is incomplete.

## 18. Separate Decision Expressions from Execution Actions

A policy DSL should typically return a decision or command data rather than executing HTTP calls, writing to databases, or sending emails directly inside expressions.

For example:

~~~text
then approve(method = STANDARD)
~~~

should be understood as constructing a typed decision, not directly invoking a shipping carrier service.

The application layer receives the decision and performs side effects within an appropriate transaction or workflow. This separation enables:

- Analyzing policies without connecting to external services.
- Testing decision outcomes independently.
- Controlling permissions and execution limits.
- Auditing inputs, policy versions, and decisions.
- Swapping adapters without changing policy semantics.

If a DSL truly describes workflows, it needs a dedicated model for actions, state, retries, and compensation; do not mix arbitrary actions into an expression language.

## 19. From Source Text to Execution

A pipeline typically follows this structure:

~~~text
DSL source
   |
   v
Lexer
   |
   v
Parser
   |
   v
Abstract Syntax Tree (AST)
   |
   v
Name resolution
   |
   v
Type checking
   |
   v
Semantic validation
   |
   v
Normalized / compiled plan
   |
   v
Evaluation with explicit input context
   |
   v
Typed decision result
~~~

Each stage has a distinct responsibility:

- Lexer identifies tokens.
- Parser validates structure and constructs the AST.
- Name resolution links identifiers to inputs, fields, enums, or functions.
- Type checker confirms operations are valid.
- Semantic validator checks domain rules, rule ordering, and completeness.
- Compiler builds a safe plan or bytecode.
- Evaluator runs the plan with an input snapshot and returns a result.

Do not collapse everything into string replacement followed by `eval`. That destroys type checking, error traceability, and capability bounds.

## 20. AST Preserves Structure and Origin

The AST represents program structure after parsing:

~~~text
And
  |
  +-- Equal
  |     +-- Field(order.status)
  |     +-- EnumLiteral(OrderStatus.PAID)
  |
  +-- LessThanOrEqual
        +-- Field(order.weight)
        +-- QuantityLiteral(20, kg)
~~~

The AST should retain:

- Node type.
- Child nodes.
- Resolved symbol/type.
- Source span (file, line, column, offset).
- Policy/module identity.
- Version or metadata needed for diagnostics.

Keeping source spans lets error messages point directly to the offending expression. When the compiler normalizes or optimizes the AST, source mapping ensures users still see locations in the original file.

## 21. Static Validation Before Publishing

A policy should not be deployed if:

- An identifier cannot be resolved.
- A field does not exist.
- Operand types are incompatible.
- A literal fails to parse.
- A unit does not belong to the dimension.
- A function is not on the allowlist.
- Rule ordering is invalid.
- `otherwise` is missing when required by the policy.
- Decision output does not match the contract.
- The policy contains circular references or exceeds complexity limits.

Static validation does not replace runtime validation. Live inputs may still be missing, have the wrong version, or violate constraints. However, it eliminates many defects during authoring or before publishing.

## 22. Static Type Checking vs. Runtime Validation

These two validation layers serve different purposes:

| Static check | Runtime check |
| --- | --- |
| Does the field exist in the schema? | Does the payload contain the required field? |
| Are expression types compatible? | Is the value within allowed domain bounds? |
| Is the enum literal declared? | Does the enum value belong to the active schema version? |
| Is the function permitted to be called? | Can the function finish within the time limit? |
| Does the rule have the right decision type? | Is the input snapshot consistent? |

For example, the compiler knows `order.weight` is `Mass`. Runtime still must check that weight is non-negative and the payload has normalized units.

## 23. Permitted Functions in a DSL

Do not allow calling arbitrary methods on Java objects. A safe DSL should have a registered set of functions:

~~~text
contains(list, value)
startsWith(text, prefix)
isPresent(option)
daysBetween(start, end)
roundMoney(amount, currencyRule)
isBusinessDay(date, calendar)
~~~

Each function should declare:

- Name and version.
- Parameter types.
- Return type.
- Whether it is pure.
- Cost or execution limits.
- Error-handling rules.
- Required permissions if the function accesses data.

In a pure expression DSL, prefer registering only pure functions. Functions that fetch external data or trigger side effects belong at the application boundary.

## 24. Do Not Grant the DSL Arbitrary Object Access

A DSL that permits:

~~~text
customer.getClass().getClassLoader()
~~~

or arbitrary method calls can inadvertently open the entire Java runtime to policy authors.

That is no longer a bounded DSL; it is effectively a general-purpose code execution engine. Risks include:

- Reading files or environment variables.
- Making network calls.
- Spawning threads.
- Accessing reflection.
- Infinite loops.
- Reading cross-tenant data.
- Calling side-effecting methods.

Use an explicit object model, field/function allowlists, and a restricted evaluator. Never expose `Class`, reflection, classloaders, processes, or the filesystem unless the domain requires them.

## 25. Parser Strategy: Recursive Descent, LL, PEG, and Parser Generators

Several implementation approaches:

| Approach | Characteristics | Suitable when |
| --- | --- | --- |
| Recursive descent | Hand-written functions corresponding to grammar rules | Small grammars, direct control |
| LL parser | Left-to-right parsing choosing productions via lookahead | Grammars that can be factored for prediction |
| PEG | Ordered choice, typically avoiding ambiguity via alternative order | Wanting direct grammar expression |
| Parser generator | Generates a parser from a grammar specification | Large grammars or standard tooling needs |

No single choice is best for every DSL. For small grammars, recursive descent is easy to debug. For complex grammars, a parser generator can reduce manual bugs and provide better diagnostics.

When using PEG, alternative ordering becomes part of parsing semantics. With an ambiguous grammar, a parser may select a different parse tree than expected. Test grammars with boundary examples.

## 26. Error Recovery and Diagnostics

A DSL used in operations needs actionable error messages:

~~~text
policy shipping.dsl:14:23
TYPE_MISMATCH

Expected: Mass
Found: Money
Expression:
  order.weight <= 20 USD

Hint:
  Use a mass unit such as kg or g.
~~~

A good message should include:

- Stable error code.
- File and location.
- Offending expression.
- Expected type and actual type.
- Fix hint if determinable.
- Relevant schema source or function signature.

The parser can use synchronization points such as semicolons or block-closing braces to continue collecting errors after the first syntax error. Error recovery helps authors receive multiple errors in one validation pass, though it must never produce a fake AST and allow publishing when parsing failed.

## 27. Designing Keywords and Field Names

Some principles:

- Reserve keywords for language constructs, not every business concept.
- Name fields using domain vocabulary.
- Namespace or qualify enum literals to avoid confusion.
- Avoid overly generic keywords like `value`, `data`, or `item` when more specific names exist.
- Define case sensitivity explicitly.
- Avoid letting a word serve as both a keyword and an identifier without an escape rule.

Example:

~~~text
order.status == "paid"
~~~

For closed enums requiring static checking, prefer:

~~~text
order.status == OrderStatus.PAID
~~~

## 28. Keyword-Based or Symbol-Based Syntax?

Two common styles:

~~~text
when order.total >= 100 USD and customer.tier == CustomerTier.GOLD
~~~

and:

~~~text
order.total >= 100 USD && customer.tier == CustomerTier.GOLD
~~~

Keywords like `and`, `or`, `not` are often easier for business users to read. Symbols like `&&`, `||`, `==` are concise and familiar to programmers.

The example grammar above chose `and`/`or`/`not`; the `&&` and `||` example is an alternative syntax that would need to be added to the grammar if supported.

Choose based on primary users, not designer preference. Keep the entire DSL consistent; avoid supporting multiple synonymous notations without clear need, because each variant adds documentation, parser, and testing overhead.

## 29. Semantics of Numbers and Money

The DSL must declare:

- What digit/precision limits apply to integers and decimals?
- Are exponents supported?
- Does division have a default scale?
- What is the rounding mode?
- Does overflow fail or saturate?
- Does `Money` require a currency?
- Is comparing two different currencies allowed?

Example:

~~~text
order.total >= 100 USD
~~~

is valid only if `order.total` is `Money` compatible with `USD`. Do not automatically apply current exchange rates unless the policy explicitly declares the rate source and timestamp.

For money, use decimal arithmetic with explicit scale/rounding rules. Never default to binary floating point for financial values.

## 30. Semantics of Dates, Times, and Instants

An expression like:

~~~text
order.createdAt >= today
~~~

can be ambiguous if `today` lacks a defined timezone and data type.

Prefer explicit input context:

~~~text
order.createdAt >= context.startOfBusinessDay
~~~

or functions with explicit contracts:

~~~text
isWithinBusinessDays(order.createdAt, context.now, 3, calendar)
~~~

Clocks, timezones, and calendars must be supplied explicitly. Never let the evaluator read the host machine's system clock or local timezone, because the same policy and payload could yield different outcomes across machines.

## 31. Defining Null and Evaluation Errors

A DSL can take one of two directions:

**Two-valued Boolean:** inputs are validated beforehand; a missing required field is an input error; optional fields are modeled as `Option` and require presence checks.

**Three-valued logic:** expressions yield `TRUE`, `FALSE`, and `UNKNOWN`; operators follow published truth tables similar to SQL `NULL` handling.

Do not mix both models implicitly. If `UNKNOWN` is used, rule matching must state whether `UNKNOWN` counts as a non-match or fails the entire policy.

Also distinguish:

- Parse error: source violates grammar.
- Type error: operation violates type rules.
- Input validation error: runtime payload violates contract.
- Evaluation error: computation cannot complete.
- Decision rejection: valid business rejection outcome.

These categories require different handling and carry different severity.

## 32. Compiling a DSL to SQL or Query Plans

A query DSL can be translated into SQL, provided the compiler preserves semantics:

~~~text
DSL AST
  |
  v
Type/name validation
  |
  v
Relational plan
  |
  v
SQL + bound parameters
  |
  v
Database
~~~

Never concatenate input strings directly into SQL:

~~~java
String sql = "SELECT * FROM orders WHERE status = '" + status + "'";
~~~

Instead, build the SQL structure from the AST and pass values via bind parameters:

~~~sql
SELECT *
FROM orders
WHERE status = ?
~~~

Identifiers such as table or column names usually cannot be bound as parameters. If the DSL allows dynamic field selection, the compiler must resolve fields through a schema and allowlist of valid identifiers.

## 33. Preserving Semantics Between Evaluators and SQL

A policy may run in-memory or compile to SQL. Both execution paths must be contractually equivalent:

- String case sensitivity.
- Collation and Unicode normalization.
- `NULL`/`UNKNOWN` semantics.
- Decimal precision and rounding.
- Timezone and timestamp precision.
- Enum comparisons.
- Operations on lists and empty collections.

For instance, Java's `String.equals` and a case-insensitive database collation can return different results. Never assume identical source expressions behave identically if backend semantics diverge.

You can restrict the DSL to a subset that translates faithfully, or reject compiling expressions that lack an equivalent mapping.

## 34. DSL Versioning and Compatibility

When grammar or semantics change, manage versions explicitly:

~~~text
policy "standard-shipping" version 2 {
  ...
}
~~~

A version can identify:

- Grammar version.
- Type schema version.
- Function catalog version.
- Rule-matching semantics.
- Default behavior.
- AST or compiled plan serialization format.

Do not bump versions only when syntax changes. Changing precedence, null semantics, rounding, or switching `first-match` to `all-match` can alter results even when source files still parse cleanly.

## 35. Migration and Deprecation

When changing a DSL:

1. Identify affected sources.
2. Provide diagnostics or migration tools.
3. Support reading older versions during a transition window if needed.
4. Create a new version with clear semantics.
5. Compare decisions between old and new versions across a representative input suite.
6. Roll out with controlled publishing.
7. Monitor errors and outcomes after rollout.

Never reinterpret legacy sources under new semantics without versioning. That undermines auditing and can silently alter historical decisions.

## 36. Testing Grammar

Syntax testing should cover:

- Valid examples for every production rule.
- Invalid examples for every token and construct.
- Precedence and grouping.
- String escapes and Unicode.
- Number literals and unit suffixes.
- Nested parentheses.
- Comments and whitespace.
- Unexpected end-of-file mid-expression.
- Keywords used as identifiers.
- Error recovery at delimiters.

Golden tests can store source, expected AST, and expected diagnostics. When grammar changes, AST diffs make unintended semantic shifts easy to spot.

## 37. Testing Semantics and Type Systems

Beyond parser tests, verify:

- Every valid field resolves to the right type.
- Unknown fields are rejected.
- Wrongly typed enum literals are rejected.
- Comparisons across units of the same dimension are handled properly.
- Comparisons across incompatible dimensions are rejected.
- Currency mismatches are not silently converted.
- Missing fields and `Option` semantics behave correctly.
- `first_match` and `otherwise` work as specified.
- Decision output types match the contract.
- Non-allowlisted functions are rejected.

Source that parses cleanly yet fails type checking is still an invalid policy and must not be published.

## 38. Property-Based and Differential Testing

Property-based testing can verify invariants:

- Identical input snapshots and policy versions always produce identical decisions.
- Reordering source rules does not change outcomes if semantics use unique priorities without source-order tie-breaking and priorities stay unchanged.
- Alpha-renaming or reformatting does not change semantics.
- Unit conversions preserve physical magnitude within defined tolerances.
- No input produces a decision type outside the published set.

Differential testing is useful when two evaluators exist:

1. Run the AST evaluator over an input suite.
2. Run the SQL backend or compiled evaluator over the same inputs.
3. Compare outputs.
4. Classify discrepancies caused by `NULL`, collation, decimals, or timezones.

If two backends are not equivalent, the compiler must restrict expressions or report unsupported errors rather than silently returning divergent results.

## 39. Security and Resource Limits

DSLs may be written by business users, admins, or plugins. Enforce limits on:

- Source size.
- AST depth.
- Rule count.
- Evaluated node count.
- Execution time.
- Collection size.
- Function invocation count.
- Output size.
- Input field access permissions.

Never let a DSL arbitrarily spawn threads, read files, invoke processes, or access the network. If data-fetching functions are needed, expose them through explicitly authorized capabilities with timeouts and auditing.

Input data is also untrusted data. Validate schemas, bound string/list sizes, and prevent regex expressions prone to catastrophic backtracking.

## 40. Multi-Tenancy and Data Access Permissions

If multiple tenants share a DSL engine, isolate the input context per tenant:

- Which fields may a policy read?
- Which tenant owns the policy?
- Can it reference another tenant's data?
- Which functions may be called?
- Who is authorized to create, edit, publish, and roll back policies?
- Which factors key the compiled plan cache?

Never cache compiled plans or decisions solely by source text if tenants, schema versions, or function catalogs can differ. Cache keys must include the identity and version of every context element affecting semantics.

## 41. Observability and Decision Explainability

A business DSL must explain why a policy chose an outcome:

~~~text
Decision: APPROVE
Policy: standard-shipping
Version: 1
Matched rule: rule-1

Conditions:
  order.status == OrderStatus.PAID                        -> true
  order.weight <= 20 kg                                   -> true
  destination.country in [CountryCode.VN, CountryCode.SG] -> true

Result:
  method = ShippingMethod.STANDARD
~~~

Traces can record policy ID/version, input snapshot reference, matched rule, condition evaluations, and decision code. Avoid logging unnecessary personal data or secrets.

Decision explanations should be derived from the AST and evaluation trace rather than generating post-hoc explanations disconnected from actual evaluation.

## 42. Managing Policy Lifecycle

A policy typically progresses through:

~~~text
Draft
  |
  v
Parse and validate
  |
  v
Test / review
  |
  v
Approved
  |
  v
Published version
  |
  +--> Active
  |
  +--> Retired / rolled back
~~~

Drafts must never automatically affect production. Publishing must validate grammar, types, tests, permissions, and versions. Rollbacks must identify the exact version being restored.

If policies are edited by multiple contributors, review diffs at both the source level and AST/semantic diff level to see actual changes in conditions and decisions.

## 43. Process for Designing a DSL

A practical workflow:

1. Identify users and business decisions the DSL needs to express.
2. Collect real examples, boundary cases, and conflicting cases.
3. Standardize domain vocabulary and input schemas.
4. Choose an external or embedded DSL.
5. Define the type system and units.
6. Write a minimal grammar covering the selected examples.
7. Define precedence, evaluation order, and rule matching.
8. Define missing/null/error semantics.
9. Design the AST and source mapping.
10. Build name resolution and static validation.
11. Expose only allowlisted functions.
12. Build the evaluator or compiler.
13. Write parser, semantic, property, and security tests.
14. Pilot with domain users and refine vocabulary.
15. Version, review, and publish according to lifecycle controls.

Do not start with a massive grammar and try to cram every business requirement into it. Grammar should grow from agreed-upon examples and semantics.

## 44. End-to-End Example: Shipping Policy

### Source

~~~text
policy "standard-shipping" version 1 {
  input order: Order
  input destination: Destination

  decide first_match {
    when order.status == OrderStatus.PAID
      and order.weight <= 20 kg
      and destination.country in [CountryCode.VN, CountryCode.SG]
    then approve(method = ShippingMethod.STANDARD);

    when order.status == OrderStatus.PAID
      and order.weight <= 5 kg
      and destination.country == CountryCode.TH
    then approve(method = ShippingMethod.ECONOMY);

    otherwise reject(code = "NO_ELIGIBLE_SERVICE");
  }
}
~~~

### Static Checks

The compiler verifies:

- `Order` and `Destination` exist in the schema catalog.
- `order.status` has type `OrderStatus`.
- `OrderStatus.PAID` is a member of `OrderStatus`.
- `order.weight` has type `Mass`.
- `20 kg` and `5 kg` are `Mass` literals.
- `destination.country` has type `CountryCode`.
- The list `[CountryCode.VN, CountryCode.SG]` has type `List<CountryCode>`.
- `approve` returns `ShippingDecision`.
- `reject` returns the same `ShippingDecision` type.
- `first_match` includes `otherwise`.

### Runtime Input

~~~json
{
  "order": {
    "status": "PAID",
    "weight": {
      "value": "3.5",
      "unit": "kg"
    }
  },
  "destination": {
    "country": "VN"
  }
}
~~~

The adapter receiving the payload must parse `status` into `OrderStatus.PAID`, `country` into `CountryCode.VN`, and weight into `Mass` before passing the validated input to the evaluator.

### Evaluation

The first rule matches:

- `status` is `OrderStatus.PAID`: true.
- `weight` is at most `20 kg`: true.
- `country` is in `VN` or `SG`: true.

The engine returns:

~~~json
{
  "decision": "APPROVE",
  "method": "STANDARD",
  "policy": "standard-shipping",
  "version": 1,
  "matchedRule": 1
}
~~~

This is a decision outcome. The application layer can use it to create a shipment or invoke a carrier service through its own workflow. The DSL does not create shipments directly.

## 45. DSL Review Checklist

Before putting a DSL into production, verify:

- Do target users understand the vocabulary?
- Does every term have a clear domain definition?
- Is the grammar deterministic and unambiguous?
- Are precedence and grouping published?
- Does the type checker catch invalid fields and operations?
- Do units, currencies, time, and rounding have clear semantics?
- Are missing/`null`/`UNKNOWN` cases handled consistently?
- Are rule ordering and no-match behavior explicit?
- Are decisions separated from side effects?
- Are functions allowlisted with explicit type signatures?
- Does the AST retain source spans for error diagnostics?
- Do the compiler/evaluator enforce resource limits?
- Does SQL translation use bind parameters?
- Does versioning account for semantic changes?
- Do parser, semantic, property, differential, and security tests exist?
- Is there a draft/review/publish/rollback lifecycle?

## Conclusion

Designing a DSL means designing a contract between the business author and the execution engine. Syntax should use familiar vocabulary, while grammar, type system, precedence, rule matching, missing-value semantics, and error behavior must be exact. Readable yet ambiguous text is not a reliable specification.

Start from domain vocabulary and real examples, build a right-sized grammar, parse source into a typed AST with source mapping, and validate before execution. Restrict functions and permissions, separate decisions from side effects, version semantics, and test across backends when needed. Once those pieces are established, a DSL can be both readable to domain experts and strict enough for engines to process consistently, safely, and explainably.
