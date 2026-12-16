# Separating the Syntax Tree from the Domain Semantic Model

When building a DSL (Domain-Specific Language), the parser must turn text into a structure that a program can process. However, a structure that reflects how the author typed the statements is not necessarily a good model for representing business concepts. A syntax tree may contain parentheses, keywords, variable names, and token ordering; the application instead needs to know that it represents a discount policy, eligibility condition, discount rate, and order cap.

Therefore, a DSL architecture typically separates two representations:

- **Abstract Syntax Tree (AST):** represents the structure of the program according to the grammar after omitting unnecessary syntactic details.
- **Domain Semantic Model (or domain model):** represents the business meaning that the application needs to understand, validate, optimize, or execute.

The AST answers the question "which expression did the author write according to the DSL syntax?". The domain model answers "what does that expression mean in the business domain?". Separating the two layers allows syntax to evolve without forcing all business logic to change with it.

This lesson is framed within declarative programming: users describe desired conditions or policies, while the engine analyzes and decides how to evaluate them. We use an order-discount DSL throughout to highlight the boundary between syntax and semantics.

## 1. Why Should the Syntax Tree Not Be Used as the Domain Model?

Suppose a user writes:

~~~text
discount when customer.isMember and order.total >= VND(500000)
    rate 10 percent
    limit VND(100000)
~~~

The parser might produce a tree consisting of:

- A `discount` declaration node.
- A `when` condition node.
- An `AND` node.
- Two property-reference nodes.
- A greater-than-or-equal comparison node.
- A currency literal node.
- A `rate` node.
- A `limit` node.

That is a suitable structure to reflect the grammar. Yet the sales service needs more concrete concepts:

- This is a conditional discount policy.
- The target audience is member customers.
- The minimum order total is 500,000 VND.
- The discount rate is 10%.
- The maximum discount amount is 100,000 VND.

If pricing logic must traverse syntax nodes like `WhenNode`, `AndNode`, or `LiteralNode`, business logic becomes directly coupled to the parser. When the grammar changes, many application components may have to be modified.

### 1.1. Two Layers Solve Two Different Problems

| Criterion | AST | Domain Semantic Model |
|---|---|---|
| Goal | Represent program structure | Represent business concepts |
| Dependencies | Grammar and DSL syntax | Domain rules and concepts |
| Components | Nodes, operators, literals, references | Policies, conditions, domain values, permitted actions |
| Example | `AndExpression`, `CompareExpression` | `MemberOrderDiscount` |
| Primary consumers | Parser, syntax validator, semantic analyzer | Domain service, evaluator, business optimizer |
| Frequent changes | Syntax, delimiters, keywords | Policies, limits, business rules |

The AST can retain source information for error reporting. The domain model can drop syntactic details and focus on resolved meaning.

### 1.2. An AST Does Not Always Need an Intermediate Model

For a small DSL, the AST may already be close enough to domain concepts. For example, a DSL that only expresses pure arithmetic expressions can feed the expression tree directly to an evaluator.

However, when an application has business rules, multiple equivalent syntaxes, multiple input sources, or multiple execution engines, a dedicated semantic model is usually valuable. Do not introduce an intermediate layer just to increase class count; there must be a genuine boundary of responsibility and lifecycle.

## 2. Where the AST and Domain Model Sit in the Pipeline

A DSL implementation pipeline typically includes these steps:

~~~text
DSL Text
    |
    v
Lexer / Tokenizer
    |
    v
Parser
    |
    v
Concrete Syntax Tree (optional)
    |
    v
Abstract Syntax Tree
    |
    v
Semantic Analysis
    |
    v
Domain Semantic Model
    |
    v
Validation / Planning / Optimization
    |
    v
Evaluator or Runtime
~~~

Not every implementation needs to store a Concrete Syntax Tree (CST). A parser can construct the AST directly. The diagram illustrates the conceptual boundaries:

- The lexer recognizes tokens such as identifiers, keywords, literals, and operators.
- The parser checks whether tokens match the grammar and builds the syntactic structure.
- The AST holds the parts needed for further analysis.
- Semantic analysis resolves names, types, references, and expression meaning.
- The domain model represents the parsed domain policy or rule.
- The validator checks business invariants; the planner or optimizer prepares how to evaluate.
- The runtime evaluates the model against the data and context of a single invocation.

The key point is that the parser should not decide all business meaning on its own. The parser determines valid structure; the semantic analyzer interprets that structure within a specific domain environment.

## 3. Concrete Syntax Tree vs. Abstract Syntax Tree

A Concrete Syntax Tree (CST) reflects the full grammar structure more closely than an AST. It may contain nodes for parentheses, commas, keywords, and auxiliary elements. An AST typically omits details that serve only textual notation.

For example, consider the expression:

~~~text
(order.total >= VND(500000)) and customer.isMember
~~~

A CST might keep nodes for opening parenthesis, closing parenthesis, and the `and` keyword. An AST can simplify to:

~~~text
And
├── GreaterThanOrEqual
│   ├── Property(order, total)
│   └── MoneyLiteral(500000, VND)
└── Property(customer, isMember)
~~~

The AST still retains the structure required to analyze the expression without necessarily retaining every token.

### 3.1. When Is a CST Needed?

A CST is useful when tooling needs to:

- Reformat the DSL while preserving layout style.
- Provide syntax highlighting and editor code-editing support.
- Refactor syntax while preserving comments or parenthesis positions.
- Regenerate text closely matching the original.
- Report errors precisely at tokens or text spans.

If the DSL is only loaded once to evaluate policies, an AST may suffice. If an editor, formatter, or refactoring tool is needed, retaining a CST or token stream is helpful.

### 3.2. The AST Should Reflect Structure, Not Cram Business Logic into Node Names

An AST can use generic nodes:

~~~text
Expression
├── BinaryExpression(operator, left, right)
├── UnaryExpression(operator, operand)
├── PropertyAccess(target, property)
├── FunctionCall(name, arguments)
├── Identifier(name)
└── Literal(value)
~~~

Or use specialized nodes:

~~~text
AndExpression(left, right)
GreaterThanOrEqual(left, right)
PropertyReference(path)
MoneyLiteral(amount, currency)
~~~

Which approach to choose depends on the grammar and analysis needs. The AST should clarify expression structure, while meanings like "the order qualifies for a member discount" belong in the domain model after semantic analysis.

## 4. Example AST for a Discount Policy

Illustrative DSL:

~~~text
discount MemberDiscount {
    when customer.isMember
         and order.total >= VND(500000)

    rate 10 percent
    limit VND(100000)
}
~~~

The parser might produce an AST like this:

~~~text
DiscountDeclaration
├── name: MemberDiscount
├── condition: AndExpression
│   ├── PropertyAccess
│   │   ├── target: Identifier(customer)
│   │   └── property: isMember
│   └── GreaterThanOrEqual
│       ├── PropertyAccess
│       │   ├── target: Identifier(order)
│       │   └── property: total
│       └── MoneyLiteral
│           ├── amount: 500000
│           └── currency: VND
├── rate: PercentageLiteral(10)
└── limit: MoneyLiteral(100000, VND)
~~~

This AST does not yet prove that:

- `customer` is an object present in the context.
- `customer.isMember` has Boolean type.
- `order.total` has `Money` type.
- the literal's currency is compatible with the order's currency.
- `rate` lies within the permitted business range.
- `limit` is non-negative and has an appropriate unit.

Those checks belong to semantic analysis and domain validation.

## 5. Domain Semantic Model

The domain semantic model represents the concepts the application actually needs. For the discount example, the model might include:

- `DiscountPolicy`: a discount policy.
- `EligibilityCondition`: the condition for the policy to apply.
- `CustomerMembershipCondition`: requires the customer to be a member.
- `MinimumOrderAmount`: the minimum order total threshold.
- `PercentageRate`: the discount percentage.
- `MaximumDiscount`: the maximum discount amount.
- `Currency`: the currency type.

The model can be represented using data types independent of the parser:

~~~java
import java.math.BigDecimal;
import java.util.Currency;
import java.util.List;

record DiscountPolicy(
    String id,
    EligibilityCondition eligibility,
    Percentage rate,
    Money maximumDiscount
) {}

sealed interface EligibilityCondition
    permits MemberOnly, MinimumOrderAmount, AllOf {}

record MemberOnly() implements EligibilityCondition {}

record MinimumOrderAmount(Money amount)
    implements EligibilityCondition {}

record AllOf(List<EligibilityCondition> conditions)
    implements EligibilityCondition {}

record Money(BigDecimal amount, Currency currency) {}

record Percentage(BigDecimal value) {}
~~~

The example uses records and sealed interfaces, available since Java 17. These types illustrate the domain model structure; in a real project, appropriate invariant checks, constructors, or factories must be added.

`Percentage` needs a consistent representation convention. For instance, `10 percent` can be normalized to the decimal value `0.10`; multiplying `Money` by `Percentage` then uses this value directly. `Money` must also specify scale, rounding mode, and how differing currencies are rejected or converted. These details must not be left to individual evaluators.

### 5.1. The Domain Model Uses Business Language

The domain model should use domain-meaningful names:

- `MinimumOrderAmount` instead of `GreaterThanOrEqualNode`.
- `MaximumDiscount` instead of `LimitLiteral`.
- `MemberOnly` instead of `PropertyAccess(customer, isMember)`.

Business names spare domain services from needing to know what syntax the user wrote.

### 5.2. The Domain Model Is Not an AST Clone

If the domain model merely renames AST nodes while keeping identifiers, tokens, and syntactic structure, separating the layers adds little value.

For example, a model that only has:

~~~text
DomainAndNode
DomainPropertyAccessNode
DomainMoneyLiteralNode
~~~

still mirrors the grammar. A better domain model expresses meaning:

~~~text
MemberOnly
MinimumOrderAmount(VND(500000))
PercentageRate(0.10)
MaximumDiscount(VND(100000))
~~~

The domain model can normalize multiple notations into the same representation.

## 6. Semantic Analysis: From Structure to Meaning

Semantic analysis interprets the AST using a symbol table, type environment, module imports, and domain rules.

For the `MemberDiscount` AST, this step can:

1. Resolve the name `MemberDiscount` and check for duplicate names.
2. Verify that `customer` and `order` exist in the policy context.
3. Verify that `customer.isMember` returns a Boolean.
4. Verify that `order.total` has type `Money`.
5. Verify that `VND(500000)` has the same currency or a valid conversion rule.
6. Verify that `rate` is a `Percentage` and within the allowed range.
7. Verify that `maximumDiscount` is non-negative `Money`.
8. Construct `DiscountPolicy` and `EligibilityCondition`.

If a step fails, do not build a seemingly valid domain model containing unresolved bindings. Return a collection of diagnostics and construct the model only once severe errors have been resolved.

### 6.1. Distinguishing Syntax Errors from Semantic Errors

| Error type | Example | Detection stage |
|---|---|---|
| Syntax error | Missing parenthesis or keyword | Parser |
| Unresolved reference | No binding for `customer` | Name resolution |
| Type error | Comparing `Money` with `Region` | Type checking |
| Domain validation error | Discount rate exceeds policy limit | Domain validation |
| Runtime data error | Context lacks customer data at execution time | Runtime |

Proper classification helps error messages identify the cause and the processing stage.

### 6.2. The Semantic Model Can Hold Resolved Types

An AST typically holds names like `Identifier("customer")`. After semantic analysis, references can be replaced by resolved symbols or bindings:

~~~text
Unresolved AST:
    Identifier("customer").isMember

Resolved expression:
    ReadProperty(
        symbol = ContextSymbol<Customer>(customer),
        property = Customer.isMember
    )
~~~

The final domain model can lower further to `MemberOnly` without retaining the syntactic path.

For example, the `AND` node in the AST maps to `AllOf` containing two domain conditions: `MemberOnly` and `MinimumOrderAmount(Money(VND, 500000))`. This transformation folds the property-access detail `customer.isMember` into the membership concept, while turning the comparison of `order.total` against a literal into an order-threshold constraint.

## 7. Transforming the AST to the Domain Model

A mapper or semantic analyzer is responsible for converting the AST into the domain model. It should not merely copy nodes; it must verify and interpret semantics.

Hypothetical example:

~~~java
DiscountPolicy toDomain(DiscountDeclarationAst ast,
                        SemanticContext context) {
    EligibilityCondition eligibility =
        mapCondition(ast.condition(), context);

    Percentage rate =
        mapPercentage(ast.rate(), context);

    Money maximum =
        mapMoney(ast.limit(), context);

    validateDiscountRate(rate);
    validateMaximumDiscount(maximum);

    return new DiscountPolicy(
        ast.name(),
        eligibility,
        rate,
        maximum
    );
}
~~~

This is Java pseudocode illustrating responsibilities. `mapCondition`, `mapPercentage`, and `mapMoney` must resolve names, types, and values according to the DSL rules.

### 7.1. Do Not Let the Domain Model Depend on the Parser

The domain model should not import parser packages or hold references to AST classes. Dependencies should flow from the DSL implementation layer into the domain:

~~~text
Parser / AST
      |
      v
Semantic Analyzer / Mapper
      |
      v
Domain Model
      |
      v
Domain Evaluator
~~~

The domain application can use the domain model without instantiating the parser. This enables independent business testing and allows policies to be constructed from APIs, databases, or other admin tools.

### 7.2. The Mapper Must Report Contextual Errors

If the AST contains a `VND` literal while order data uses `USD`, the mapper should not throw just a generic error. It needs to report:

- The source location of the literal.
- The expected type or currency.
- The value received.
- Whether a conversion rule is supported.

That way, the DSL author can fix the exact expression.

## 8. Source Location and Diagnostics

When the AST is converted into a domain model, some syntactic details are discarded. Yet the system still needs to point out errors at their locations in the DSL file.

Source metadata can be kept separately:

~~~java
record SourceSpan(
    int startLine,
    int startColumn,
    int endLine,
    int endColumn
) {}

record Located<T>(
    T value,
    SourceSpan source
) {}
~~~

AST nodes can carry a `SourceSpan`. When the mapper builds the domain model, diagnostics or a mapping table maintain the link between domain elements and source positions.

It is not necessary to put `SourceSpan` into every domain object. You can use a `SemanticArtifact` containing the domain model alongside a source map:

~~~text
SemanticArtifact
    domainModel
    sourceMap
    diagnostics
    sourceVersion
~~~

The domain evaluator only needs `domainModel`. Editors or administration tools use `sourceMap` to highlight the rule that produced a result.

### 8.1. Diagnostics Should Have Codes and Severity Levels

A useful diagnostic typically includes:

- A stable error code.
- Severity: `error`, `warning`, or `info`.
- An understandable message.
- A source span.
- Fix suggestions if available.
- Links to related rules or symbols.

Stable error codes allow IDEs, CI, and automated analysis tools to handle diagnostics without parsing message strings.

### 8.2. Synthesized Errors and Parser Recovery

A parser may attempt error recovery to report multiple syntax errors in a single pass. However, an AST produced after recovery may contain `ErrorNode`s or incomplete fragments.

The semantic analyzer must know how to handle error nodes: skip dependent parts, emit controlled additional diagnostics, or halt conversion. Do not turn an error node into a default value inside the domain model.

## 9. Normalization and Equivalent Representations

Two ways of writing may carry the same meaning:

~~~text
order.total >= VND(500000)
~~~

and:

~~~text
VND(500000) <= order.total
~~~

The parser builds ASTs that differ in operand order. The semantic analyzer can normalize both into the same domain condition:

~~~text
MinimumOrderAmount(VND(500000))
~~~

Normalization helps:

- Reduce the number of representation forms the evaluator must support.
- Compare or cache policies semantically.
- Detect duplicate rules.
- Generate consistent policy descriptions.
- Optimize equivalent conditions.

### 9.1. Normalize Only When Transformations Preserve Semantics

Not every expression can be reordered arbitrarily. For example, comparisons with `null`, `unknown` values, divisions that may fail, or functions with side effects can cause algebraic rewrites to change results.

A semantic model should specify:

- Whether an operation is commutative.
- Whether an operation is associative.
- How missing values are handled.
- Whether expressions are guaranteed pure.
- Arithmetic precision and rounding rules.

Apply canonicalization only when backed by proof or an appropriate semantic contract.

## 10. The Domain Model and Different Input Sources

A major benefit of separating the domain model is that the same model can be created from multiple sources:

~~~text
DSL Text --------> Parser -----------+
                                     |
Admin API ---------------------------+--> Domain Model
                                     |
Database Policy Records -------------+
                                     |
Programmatic Builder ----------------+
~~~

For example, an admin page can create a `DiscountPolicy` via a form. Another service can call an API to submit configuration. DSL text can also be compiled into the same `DiscountPolicy`.

If the domain model is independent of the parser, the evaluator does not need to know whether a policy came from the DSL or an API.

### 10.1. The Domain Model as a Shared Contract

The domain model can serve as the internal contract among:

- Policy authoring tools.
- Storage and versioning.
- Business validators.
- Evaluators.
- Optimizers.
- Result-explanation APIs.

This reduces coupling to the grammar and allows each component to evolve independently.

### 10.2. Do Not Turn the Domain Model into an Arbitrary DTO

A bag of fields without invariants is not necessarily a domain model. If `DiscountPolicy` allows negative `rate`, `maximumDiscount` with a mismatched currency, or invalid empty conditions, the evaluator has to defend itself in many places.

Use constructors or factories to enforce invariants at model construction time. Domain values such as `Money` and `Percentage` should validate units and valid ranges.

## 11. Evaluating the Domain Model

Once the semantic model exists, the evaluator processes it against a context:

~~~java
DiscountResult evaluate(
    DiscountPolicy policy,
    Order order,
    Customer customer
) {
    if (!isEligible(policy.eligibility(), order, customer)) {
        return DiscountResult.notApplicable();
    }

    Money rawDiscount = order.total()
        .multiply(policy.rate());

    Money applied = min(
        rawDiscount,
        policy.maximumDiscount()
    );

    return DiscountResult.applied(applied);
}
~~~

This example illustrates how the evaluator works with domain concepts. It does not traverse `AndExpression`, `PropertyAccess`, or `MoneyLiteral`. Those nodes were already converted by the semantic analyzer into meaningful policies.

The multiplication and `min` function in the example are hypothetical domain operations. The implementation must ensure the two `Money` values share the same currency and apply the published rounding rules before constructing `DiscountResult`.

### 11.1. Separating Evaluation from Side Effects

If the evaluator only computes results, it is easy to test and can be optimized. Recording transactions, updating the database, or publishing events should belong to an application service or workflow with its own contract.

Example:

~~~text
Evaluate DiscountPolicy
        |
        v
DiscountResult
        |
        v
Application Service
        |
        +--> Persist order
        +--> Publish event
~~~

Do not let AST traversal or condition checking automatically send notifications or deduct money.

### 11.2. Explaining Results

The domain model can help explain why a policy was or was not applied:

~~~text
Decision:
    eligible = false

Reasons:
    - Customer is not a member
    - Minimum order amount is 500000 VND
~~~

To show the position back in the DSL, combine the domain model's reason codes with the source map. The domain evaluator does not need to depend on the AST to generate business reasons.

## 12. Versioning Syntax and the Semantic Model

The grammar and the domain model have different lifecycles.

- Grammar version changes notation, keywords, or statement structure.
- Semantic model version changes business meaning or structure.
- Runtime version changes evaluation behavior, precision, or supported capabilities.

A syntax change may leave the domain model unchanged. For instance, changing the keyword `when` to `if` while still producing the same `EligibilityCondition`.

Conversely, a business change such as adding caps per customer segment may require a new domain model even if the grammar barely changes.

### 12.1. Versioning Artifacts

A compiled artifact can store:

~~~text
CompiledPolicy
    grammarVersion
    semanticModelVersion
    domainModel
    sourceHash
~~~

When loading an artifact, the runtime checks whether the model version is compatible or requires migration/recompilation. Do not assume an old domain model can always run on a new evaluator.

### 12.2. Separating Migration from Parsing

If the domain model schema changes, a migration can transform the old model to the new model:

~~~text
DomainModel v1
      |
      v
Migration
      |
      v
DomainModel v2
~~~

Migration should check new invariants and clearly report cases that cannot be converted automatically. The parser should not bear the responsibility of migrating stored business data.

## 13. Testing the Boundaries

Test each stage and the contracts between stages independently.

### 13.1. Parser Tests

- Valid syntax produces the expected AST structure.
- Operator precedence is reflected accurately.
- Parentheses alter the tree as expected.
- Currency literals preserve amounts and currencies.
- Invalid syntax produces diagnostics with locations.

### 13.2. Semantic Analysis Tests

- Identifiers resolve to the correct symbols.
- Properties have appropriate types.
- Incompatible currencies are rejected.
- Out-of-range rates report errors.
- Duplicate names or policies are detected.

### 13.3. Mapping Tests

- The discount example AST produces the right `DiscountPolicy`.
- Two equivalent notations produce the same domain model.
- Unsupported nodes produce clear diagnostics.
- The source map still links domain elements to source positions.
- No domain object is created when severe semantic errors exist.

### 13.4. Domain Model Tests

- Constructors/factories reject violated invariants.
- `Money` refuses to add or compare mismatched currencies.
- `Percentage` stays within the specified range.
- `EligibilityCondition` evaluates accurately.
- `DiscountResult` respects `maximumDiscount` and rounding rules.

### 13.5. End-to-End Tests

Pass DSL text through the entire pipeline and verify the business outcome:

~~~text
DSL source
    -> AST
    -> Domain Model
    -> Evaluation
    -> Expected DiscountResult
~~~

End-to-end tests verify that the layers connect properly; unit tests per layer isolate the root cause when something fails.

## 14. Common Architectural Mistakes

**Using the AST as the domain model even after business concepts diverge from the grammar.** Domain logic must know every parser detail and becomes hard to change.

**Putting business rules into the parser.** The parser grows complex and becomes difficult to reuse with other data sources.

**Domain model holding parser tokens or nodes.** The two layers depend on each other in reverse, defeating the separation.

**Mapper merely copying fields.** Unresolved references, type mismatches, or invariants go unchecked.

**Discarding source locations too early.** Users receive generic errors and do not know which line to fix.

**Constructing domain objects despite semantic analysis failure.** The runtime must cope with incomplete models and may make wrong decisions.

**Normalizing expressions without accounting for null or side effects.** Two semantically inequivalent expressions get merged into one.

**Creating an overly generic domain model.** Every concept becomes a generic expression node and the evaluator ends up decoding the grammar again.

**Splitting layers without independent consumers.** The AST and domain model duplicate each other without establishing a real responsibility boundary.

## 15. Practical Implementation Workflow

1. Identify the business concepts the DSL needs to represent.
2. Design the grammar and examples of valid/invalid syntax.
3. Build the lexer and parser to produce an appropriate CST or AST.
4. Design the AST around expression structure, not business details.
5. Build the symbol table and semantic context.
6. Resolve identifiers, property paths, and types.
7. Transform the AST to the domain model using a semantic analyzer/mapper.
8. Check invariants and normalize the domain representation.
9. Keep a source map and diagnostics for developer tooling.
10. Feed the domain model to the validator, planner, or evaluator.
11. Test parser, semantic analysis, mapping, and domain logic separately.
12. Version the grammar, domain model, and compiled artifacts.

## 16. Viewing Through Declarative Programming

In a declarative DSL, source text describes desired conditions or policies. The AST helps the engine understand expression structure. Semantic analysis turns that structure into typed, validated business meaning. The domain model serves as a more stable contract between the language side and the application side.

When the two layers are separated properly, designers can change how the DSL is written while preserving business meaning. The same policy can also be created from a DSL, an API, or an admin UI and share a single evaluator. The engine can still optimize the domain model without depending on tokens, parentheses, or grammar keywords.

Layer separation is not an end in itself. If a DSL is simple and the AST already represents the domain directly, using a single model can be reasonable. When syntax, business rules, and runtime have distinct lifecycles, separate AST and domain models contain change, enable independent testing, and keep semantics clear.

## 17. Conclusion

The AST represents the syntactic structure received by the parser; the domain semantic model represents the business meaning required by the application. The lexer and parser handle text, the semantic analyzer resolves names and types, the mapper builds the domain model, and the validator and evaluator operate on domain concepts.

A good boundary keeps the AST independent of business logic, keeps the domain model independent of the parser, and preserves source mapping to explain errors or results. This organization allows a DSL to change syntax, support additional policy creation sources, and evolve the runtime without dragging every component along with a single change.
