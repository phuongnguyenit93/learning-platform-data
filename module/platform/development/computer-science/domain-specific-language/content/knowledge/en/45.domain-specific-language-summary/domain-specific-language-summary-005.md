# Consolidation Exercises on DSL

The exercises in this section help learners connect the concepts encountered when studying Domain-Specific Languages (DSLs): selecting a business domain, designing syntax, lexer, parser, AST, semantic analysis, type system, runtime, APIs, plugins, security, testing, packaging, and lifecycle governance. The goal is not merely to memorize definitions, but to apply them to a problem with concrete data, rules, and users.

You can work through the exercises topic by topic or treat them as a continuous mini-project. For each exercise, record assumptions, sample inputs, expected outputs, and design rationale. When a question has multiple reasonable answers, what matters is explaining the trade-offs and stating the conditions under which a choice fits.

## 1. How to use this exercise set

### 1.1. Levels

| Level | Objective | Exercise format |
|---|---|---|
| Recall | Remember terms and distinguish concepts | Short questions, comparisons |
| Application | Apply a technique to an example | Write schemas, tokens, ASTs |
| Analysis | Find issues and explain causes | Debugging, boundaries, conflicts |
| Design | Combine multiple components | Design a DSL and runtime |
| Evaluation | Compare trade-offs and select options | Architecture review, migration |
| Synthesis | Build an end-to-end slice | Mini-project |

### 1.2. How to structure solutions

For design exercises, a solution should include:
- Context and assumptions.
- Functional and non-functional requirements.
- Data model or syntax.
- Expected behavior.
- Edge cases and errors.
- Testing approach.
- Limitations and alternatives.

### 1.3. Self-check

After completing an exercise, ask yourself:
1. Could someone else reproduce the result?
2. Are all terms and semantics defined?
3. Are missing data or multiple matching rules handled?
4. Is code separated from data?
5. Do tests verify both results and errors?
6. Does the design stay within the chosen scope?

## 2. Exercise 1 — Distinguishing a DSL from a general-purpose language

### Prompt

A team wants to create the following syntax to describe free-shipping eligibility:

~~~text
shippingPolicy {
    when order.total >= 1000000 VND
    then fee = 0 VND
}
~~~

Answer:
1. Why can this be considered a DSL?
2. What is its business domain?
3. Who are the target users?
4. What are the pros and cons of using Java or Python to express the same rule?
5. When is a simple configuration file better than a DSL?

### Hints

Consider vocabulary, abstraction, syntax, semantics, authors, and the kinds of changes users need to make. Do not conclude a DSL is better just because the syntax looks short.

### Expected output

A description of the domain, personas, benefits, and limitations. State at least two reasons to use a DSL and two reasons why it might not be warranted.

## 3. Exercise 2 — Choosing a small domain

### Prompt

Choose one of the following domains:
- Free-shipping eligibility.
- Support ticket triage.
- Registration application review.
- Promotion eligibility.
- Expense request approval.

Write a project brief covering:
1. Problem to solve.
2. Users and domain experts.
3. Bounded context.
4. In-scope and out-of-scope.
5. Five domain terms.
6. At least five rules.
7. Inputs and outputs.
8. Three edge cases.
9. Verifiable success criteria.

### Hints

Narrow the scope to a single decision or process. Leave out payments, notifications, or production integrations if they are not needed to validate the DSL.

### Expected output

A project brief concrete enough for others to understand what the DSL will express and how to verify it is correct.

## 4. Exercise 3 — Building a domain model

### Prompt

For the free-shipping domain, design:
- Entities.
- Value objects.
- Enums.
- Relationships.
- Required and optional fields.

A starting schema suggestion:

~~~text
Customer {
    id: CustomerId
    tier: CustomerTier
}

Order {
    id: OrderId
    customerId: CustomerId
    total: Money
    region: RegionCode
    containsBulkyItem: Boolean
}
~~~

Add the necessary types and explain:
1. Why should `Money` not simply be `Decimal`?
2. Should `CustomerId` and `OrderId` both just be `String`?
3. Should `RegionCode` be an enum or a free-form string?
4. How should an unspecified customer tier be handled?
5. What is the cardinality of the `Customer`–`Order` relationship?

### Hints

Distinguish representation from semantics. Two values that are both strings can still be two distinct domain types.

## 5. Exercise 4 — Designing rules and a decision table

### Prompt

Create rules for the following policy:
- Orders of 1,000,000 VND or more receive free shipping.
- `PREMIUM` customers receive free shipping.
- Bulky items incur a 50,000 VND surcharge.
- Remote regions incur a 30,000 VND surcharge.

Tasks:
1. Write the rules in natural language.
2. Convert them into a decision table.
3. Identify situations where multiple rules match simultaneously.
4. Propose conflict resolution.
5. Define no-match behavior.
6. Provide five test cases with expected results.

### Hints

Do not assume whether surcharges combine with free shipping. State an explicit policy—for instance, base shipping is waived while special surcharges still apply, or a priority rule determines the total fee.

### Expected output

A rule catalog, decision table, resolver policy, and runnable test cases.

## 6. Exercise 5 — Designing a lexical grammar

### Prompt

The DSL supports:
- Keywords: `rule`, `when`, `then`, `and`, `or`, `not`.
- Identifiers.
- Integers and decimals.
- Strings.
- Operators: `==`, `!=`, `<`, `<=`, `>`, `>=`.
- Parentheses and dots.
- Line comments starting with `//`.

Tasks:
1. Write lexical rules for each token.
2. Distinguish keywords from identifiers.
3. Explain maximal munch for `>=` and `>`.
4. Define how negative signs are handled.
5. Define whitespace and newlines.
6. State how to handle a comment at end-of-file without a trailing newline.

### Hints

Test keyword boundaries with `rule` and `ruleName`. Clarify whether the minus sign is a separate token or part of a numeric literal.

### Expected output

A token catalog with patterns, priorities, and valid/invalid examples.

## 7. Exercise 6 — Tokenizing a source snippet

### Prompt

Given the source:

~~~text
rule PremiumDiscount {
    when customer.tier == PREMIUM and order.total >= 500000
    then discount = 0.10
}
~~~

List the token stream in order. For each token, record:
- Type.
- Lexeme.
- Literal value if applicable.
- Line and column.
- Source span.

Then replace `>=` with `>` and explain what changes in the token stream.

### Hints

Pick a line/column and offset convention before computing. Use half-open span intervals for easier verification.

### Expected output

A complete token table including `EOF` and exact positions.

## 8. Exercise 7 — Parsing and AST

### Prompt

Consider the expression:

~~~text
customer.active and (order.total >= 500000 or customer.tier == PREMIUM)
~~~

Tasks:
1. Write a simple expression grammar.
2. Define precedence of `and`, `or`, and comparisons.
3. Draw or describe the AST.
4. Explain why the AST differs from the token stream.
5. Specify the diagnostic for an expression missing a closing parenthesis.

### Hints

A possible AST is:

~~~text
And(
    Field("customer.active"),
    Or(
        GreaterEqual(Field("order.total"), Integer(500000)),
        Equal(Field("customer.tier"), EnumValue("PREMIUM"))
    )
)
~~~

You do not need to keep every parenthesis in the AST once grouping is captured by the tree structure. However, source spans remain useful for diagnostics.

## 9. Exercise 8 — Semantic analysis and type checking

### Prompt

Given the schema:
~~~text
Customer {
    active: Boolean
    tier: CustomerTier
}

Order {
    total: Money
    quantity: Integer
}
~~~

Determine which expressions are valid:
1. `customer.active and order.quantity > 0`
2. `order.total > 100000 VND`
3. `customer.tier == PREMIUM`
4. `order.total + order.quantity`
5. `customer.active == "yes"`
6. `order.quantity >= 1.5`

For each expression, explain the type checking and propose a diagnostic if invalid.

### Hints

Examine operand types, supported operators, units, and implicit conversions. Disallow implicit conversions that could lose meaning.

### Expected output

A table of expression, inferred type, valid/invalid, and diagnostic.

## 10. Exercise 9 — Designing result types

### Prompt

Determine the result types for the following queries:
1. Fetch the names of all `Customer`s.
2. Find a `Customer` by ID with a unique constraint.
3. Count paid `Order`s.
4. Group revenue by `Customer`.
5. Fetch a `Customer` with their list of `Order`s.
6. Stream all `Event`s in chronological order.

Explain the differences between:
- `String` and `List<String>`.
- `Customer` and `Optional<Customer>`.
- `Optional<List<Order>>` and `List<Optional<Order>>`.
- `List<T>` and `Stream<T>`.
- `Page<T>` and `CursorPage<T>`.

### Hints

Distinguish element types, cardinality, nullability, ordering, and evaluation strategies.

### Expected output

A result type for each query along with semantic explanations.

## 11. Exercise 10 — Designing an interpreter or compiler

### Prompt

Pick an expression:
~~~text
order.total >= 1000000 VND and customer.tier == PREMIUM
~~~

Describe the pipeline:
1. Lexer produces tokens.
2. Parser builds the AST.
3. Semantic analyzer checks fields and types.
4. Compiler generates IR or interpreter evaluates AST.
5. Runtime receives context.
6. Decision result is serialized.

State:
- Which components run once at compile time?
- Which components run on each request?
- At which stage are diagnostics generated?
- How are source spans preserved in the AST?
- When the schema changes, how should artifacts be handled?

### Hints

Distinguish compile-time artifacts from runtime inputs. Do not re-parse payloads as DSL source.

## 12. Exercise 11 — API payload and schema

### Prompt

Design the request/response for a `ShippingPolicy` evaluation endpoint.

Request must include:
- Order total.
- Currency.
- Customer tier.
- Region.
- Bulky flag.

Response must include:
- Eligible.
- Final fee.
- Reason codes.
- Policy version.

Define:
1. Type of each field.
2. Required/optional/nullable.
3. Decimal precision.
4. Error payload.
5. Schema version.
6. Handling of unknown fields.
7. Distinguishing missing from `null`.

### Hints

`Money` needs both amount and currency. Reason codes should be more stable than free-form message text. Clients must not supply a policy version to force the server to run an unauthorized version.

## 13. Exercise 12 — Plugins and a stable core

### Prompt

Suppose the DSL core supports `Boolean`, `Integer`, `Decimal`, records, and rule evaluation. The team wants to add:
- Tax calculation function.
- PostgreSQL connector.
- Workflow validator.
- SQL backend.
- Formatter.

Classify each feature into core or plugin and explain why. Then design an extension contract for a function provider.

### Hints

Consider generality, dependencies, lifecycle, release cadence, and capabilities. The core defines interfaces; plugins implement them.

### Expected output

A classification table, dependency direction, interface, and sample manifest.

## 14. Exercise 13 — Preventing runtime injection

### Prompt

An API accepts `sortField` and `filterValue` and builds SQL:

~~~java
String sql = "SELECT * FROM orders WHERE status = '" +
    filterValue + "' ORDER BY " + sortField;
~~~

Tasks:
1. Identify the two injection risks.
2. Rewrite using a parameterized query.
3. Design an allowlist for `sortField`.
4. Explain why parameter binding does not directly apply to identifiers.
5. State how to restrict tenant scope.
6. Propose security tests for abnormal inputs.

### Hints

`filterValue` needs parameter binding. Identifiers need mapping from an enum or server-side allowlist. Tenant ID should come from the authenticated context.

### Expected output

A safe query, identifier policy, and negative test suite.

## 15. Exercise 14 — Testing a rule set

### Prompt

There are three rules:
- Premium customers receive a 10% discount.
- Orders over 2,000,000 VND receive a 5% discount.
- Blocked customers are not approved.

Design tests including:
1. One test per rule.
2. Boundary test at 2,000,000 VND.
3. Test where two discount rules match simultaneously.
4. Test for a blocked customer who is also Premium.
5. Test where no rule matches.
6. Invariant properties for discounts.
7. Expected decision trace.

### Hints

Define the resolver before writing expected results. A correct final output does not guarantee the trace is correct.

### Expected output

A test matrix with inputs, fired rules, expected decision, and side effects.

## 16. Exercise 15 — Testing the lexer

### Prompt

Write tests for:
- Keyword boundaries.
- Overlapping operators.
- String escapes.
- Unterminated strings.
- Multi-line comments.
- Unicode identifiers.
- CRLF.
- EOF.
- Invalid characters.

Add two properties:
- Token spans always fall within the source.
- The lexer always makes progress or terminates.

If an incremental lexer exists, compare incremental output against a full lex after an edit.

### Hints

Check token type, lexeme, decoded value, span, and diagnostics. Fuzz malformed inputs while capping time and memory.

## 17. Exercise 16 — Packaging a DSL product

### Prompt

Package the `ShippingPolicy` DSL into a deployable package for staging and production.

Define:
1. Artifacts to package.
2. Manifest.
3. Runtime and plugin dependencies.
4. Versioning and lockfile.
5. Configuration schema.
6. Secret management.
7. Checksums, signatures, and SBOM.
8. Clean install test.
9. Upgrade and rollback.
10. Release notes.

### Hints

Build the package once and promote the same artifact across environments. Endpoints and secrets live in deployment configuration rather than modifying the package.

## 18. Exercise 17 — Language ownership and lifecycle

### Prompt

A DSL is used by five teams, yet currently only one developer understands the compiler and publishes packages.

Design an ownership model covering:
- Language Owner.
- Architect.
- Specification Maintainer.
- Runtime Maintainer.
- Security Owner.
- Release Manager.
- Domain Expert.

Define:
1. Language charter.
2. RFC process.
3. Decision rights.
4. Versioning and compatibility policy.
5. Security response.
6. Deprecation window.
7. Succession plan.
8. End-of-life process.

### Hints

Distinguish doers from accountable owners. Avoid having a single individual hold all release rights and institutional knowledge.

## 19. Exercise 18 — Choosing an architecture and evaluating trade-offs

### Prompt

A DSL can execute in two ways:
- An interpreter directly over the AST.
- A compiler producing IR evaluated by a runtime.

Compare:
- Implementation complexity.
- Startup and runtime performance.
- Diagnostics.
- Caching.
- Debugging.
- Compatibility.
- Plugin integration.
- Reproducibility.

Then recommend an option for:
1. A small internal DSL.
2. A DSL with high runtime request volume.
3. A DSL needing multiple backends.
4. A DSL allowing untrusted users to author rules.

### Hints

No single option is best in all cases. State assumptions about workloads, trust boundaries, and operational needs.

## 20. Capstone exercise — Building an end-to-end mini DSL

### 20.1. Goal

Build a small DSL to describe a policy with inputs, rules, outputs, and tests. You may use free-shipping eligibility, ticket triage, or application review.

### 20.2. Phase 1: Domain brief

Create:
- Problem statement.
- Personas.
- Bounded context.
- Glossary.
- In-scope/out-of-scope.
- Success criteria.

### 20.3. Phase 2: Domain model

Define:
- Entities.
- Value objects.
- Enums.
- Relationships.
- Input/output types.
- Nullability and constraints.

### 20.4. Phase 3: Language design

Define:
- Tokens.
- Grammar.
- Operator precedence.
- Literals.
- Statements.
- Function calls.
- Error behavior.

### 20.5. Phase 4: Implementation

Choose an interpreter or compiler. Build a minimal lexer, parser, AST, semantic analyzer, and runtime.

### 20.6. Phase 5: Tests

Include:
- Lexer tests.
- Parser tests.
- Type tests.
- Rule tests.
- Boundary tests.
- Conflict tests.
- Security tests.
- Integration tests.

### 20.7. Phase 6: API

Create request/response schemas, structured errors, and a schema version. Verify serialization round-trips.

### 20.8. Phase 7: Extension

If needed, create a plugin function or validator. The core exposes only interfaces and a registry.

### 20.9. Phase 8: Packaging

Create a manifest, lock dependencies, build artifacts, checksums, and installation instructions. Test a clean install.

### 20.10. Phase 9: Governance

Document language owner, version policy, change process, and support boundaries.

### 20.11. Deliverables

A deliverable mini-project includes:
- Domain brief.
- Glossary and model.
- Grammar reference.
- DSL source examples.
- Lexer/parser implementation.
- AST or IR.
- Runtime or compiler.
- Test suite.
- API schema.
- Security notes.
- Package manifest.
- README and release notes.

## 21. Answer hints and reasoning guide

This section provides reasoning guidance rather than replacing each group's own solutions.

### 21.1. When does a DSL deliver value?

A DSL delivers value when users frequently modify a structured rule set that requires review and explanation, and domain syntax narrows the gap between business intent and implementation. For a single static configuration, a DSL may add overhead.

### 21.2. A good small domain

A good domain has a clear decision boundary, a moderate number of entities, a stable vocabulary, mockable inputs, and verifiable expected results.

### 21.3. Type safety

Strongly typed domain values such as `Money`, `CustomerId`, and `RegionCode` prevent confusing scalars that share a representation. Decimals and units require clear semantics.

### 21.4. Lexer and parser

The lexer recognizes tokens. The parser builds syntactic structures. The semantic analyzer validates fields, functions, and types. The runtime or generated backend executes semantics.

### 21.5. Parameterization

Runtime data must pass through parameter binding. Dynamic identifiers require allowlists. Never concatenate raw input into DSL source or SQL text.

### 21.6. Plugin boundaries

The core defines a stable contract; plugins depend on the core API. The plugin manager checks manifests, versions, capabilities, and lifecycles. The core does not import plugin implementations.

### 21.7. Testing strategy

Combine example-based, boundary, decision-table, property-based, fuzz, regression, and integration tests. Coverage measures scope, not whether expected behavior is right.

### 21.8. Packaging

A package contains a manifest, artifacts, dependency lock, config schema, documentation, checksums, and provenance. The same artifact is promoted across environments using external configuration.

### 21.9. Governance

Every shared DSL needs an owner, decision rights, a specification source of truth, compatibility policy, release process, security contact, and deprecation/EOL policy.

## 22. Project self-assessment

After finishing the mini-project, answer:
1. Was the chosen domain small enough and valuable?
2. Do users understand the vocabulary and syntax?
3. Can semantics be predicted from the specification?
4. Do errors pinpoint both location and cause?
5. Does the type system prevent critical mistakes?
6. Does the runtime keep code separate from data?
7. Are rule conflicts and no-match behaviors defined?
8. Are API contracts versioned and validated?
9. Can plugins be upgraded independently?
10. Do tests cover boundaries and security?
11. Can the package be installed in a clean environment?
12. Is someone accountable for changes and releases?

## 23. Reflection questions

1. Which DSL concept was hardest to translate from theory into implementation?
2. Which design decision had the greatest impact on extensibility?
3. Where did you have to narrow scope?
4. Did any rule look simple at first yet produce conflicts?
5. Which type of diagnostic helped users fix source most effectively?
6. If you added a second backend, which parts would need to change?
7. If untrusted users wrote rules, how would the threat model change?
8. As the DSL gains consumers, how must ownership and compatibility evolve?

## Conclusion

These consolidation exercises help learners view a DSL as a complete system rather than just new syntax. A DSL must originate from a concrete domain and users, have a clear vocabulary and model, a parseable grammar, verifiable semantics, safe runtime boundaries, and stable output contracts.

The lexer, parser, type system, compiler/interpreter, APIs, plugins, security, testing, packaging, and governance are all interconnected. A grammar change can affect the parser and tooling; a type or payload change can affect consumers; a new plugin can introduce dependencies and permission risks; a release requires compatibility and migration. The end-to-end mini-project helps learners see those connections and practice making trade-offs grounded in real requirements.
