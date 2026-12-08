# Consistency

Consistency is a core design principle of a Domain-Specific Language (DSL). A consistent DSL helps users predict how to write expressions, understand the meaning of constructs, and apply what they learned in one area to another. Once a syntactic or semantic rule is established, users can rely on it to read and write new expressions without learning a new exception for every feature.

Consistency is not just making code look pretty or identically formatted. It spans alignment across vocabulary, syntactic structure, meaning, data types, error messages, documentation, and how the language evolves over time. If the same keyword carries two unrelated meanings, or two similar-looking constructs are handled differently without a clear reason, users will struggle to predict DSL behavior.

## 1. What Is Consistency in a DSL?

A consistent DSL is a language whose design rules are applied systematically across its entire scope. Users can recognize familiar patterns and reason from them. For example, if every condition uses `when`, every action uses `then`, and every comparison follows the same type rules, readers understand new rules much more easily.

Consistency can be examined through these questions:

- Is the same domain concept named with the same term everywhere?
- Do constructs serving the same role share the same syntactic form?
- Does an operator retain its meaning across data types and contexts?
- Are rules for types, missing values, scope, and precedence uniform?
- Are similar errors detected and explained in similar ways?
- Do documentation, examples, and tools reflect the exact same rules?

Consistency reduces the number of rules users must memorize. Instead of learning each feature as an isolated case, users learn a handful of general patterns and apply them across many scenarios.

## 2. Why Consistency Matters

### 2.1. Reduces Learning Overhead

New DSL users typically start with a few basic constructs. If other constructs follow the same pattern, initial knowledge transfers cleanly. For instance, once users understand how to write conditions in a rule, they recognize how to write similar conditions in filters or policies.

Conversely, if each part of the language uses a different keyword and punctuation style for the same idea, users must memorize fragmented rules. Learning becomes slow and error-prone.

### 2.2. Makes Behavior Predictable

Users cannot know every feature of a DSL in advance. However, if features follow shared principles, users can predict how a new expression works. For example, if `==` always means equality comparison and `and` always combines conditions with boolean logic, users do not need to look up their meanings in every rule type.

### 2.3. Reduces Bugs and Maintenance Costs

Inconsistent constructs often cause subtle bugs: an expression remains syntactically valid yet carries a different meaning than intended. Uniform conventions make it easier for authors, reviewers, and tools to spot anomalies.

When a development team adds features, a clear rule system shows them which pattern to follow when extending the language. This curbs the tendency for each new feature to invent its own syntax, data types, or error messages.

### 2.4. Supports Tooling and Automation

Formatters, parsers, editors, validators, and documentation generators all rely on the DSL's rules. When rules are consistent, tools behave uniformly with fewer special cases. For instance, a formatter can apply the same line-breaking rules to all `rule`, `entity`, and `workflow` blocks if they share a similar declaration structure.

## 3. Layers of Consistency

Consistency should be considered across multiple interconnected layers.

| Layer | What Needs to Be Unified | Example Issue When Lacking Consistency |
|---|---|---|
| Vocabulary | Concept names, keywords, naming style | Calling the same concept `customer` in one place and `client` in another without distinction |
| Syntax | Statement structure, delimiters, block nesting | One declaration type using `{}` while another uses `begin/end` with no reason |
| Semantics | Meaning of keywords, operators, and expressions | `and` acting as logical AND in one place and string concatenation in another |
| Data types | Type coercion, comparison, units, missing values | Directly adding two monetary types despite different currency codes |
| Scope and ordering | Scope, precedence, rule priority | The same expression yielding different results due to unclear evaluation order |
| Formatting | Indentation, newlines, spacing, layout conventions | Formatter and documentation using two different styles |
| Errors and diagnostics | Error categorization, location, explanation | The same type error failing compilation in one context and silently coercing in another |
| Docs and tooling | Examples, guides, formatter, IDE, versioning | Documentation using deprecated syntax |

These layers are not isolated. For example, inconsistent vocabulary terms can produce two different property names, making the type system and error messages harder to follow.

## 4. Consistency in Vocabulary and Naming

Vocabulary is what users notice first. A DSL should establish a canonical glossary for domain concepts, keywords, data types, and operations.

### 4.1. One Concept, One Clear Name

Suppose a sales domain uses the concept of customer. If the DSL alternates among `customer`, `client`, and `buyer` for the same concept without distinguishing roles, readers may assume these are three distinct object types.

```text
// Unclear whether these names refer to the same entity
customer.email
client.email
buyer.email
```

Choose one canonical name, such as `customer`, and use it consistently. If the domain genuinely distinguishes `buyer` from `customer`—for instance, purchaser vs. account holder—the model must define that distinction rather than collapsing them into one term.

### 4.2. Standardize Naming Rules

Naming conventions can specify:

- Types and concepts use `PascalCase`, e.g., `Order`, `CustomerId`.
- Properties and variables use `camelCase`, e.g., `orderDate`, `totalAmount`.
- Constants or enum values use one consistent casing, e.g., `PENDING`, `APPROVED`.
- Language keywords use one casing form, avoiding mixing `when`, `WHEN`, and `When` unnecessarily.
- Units, currencies, and durations use defined symbols or domain types.

This is one example convention; no single casing style is mandatory for every DSL. What matters is that the choice is documented, applied evenly, and suited to the audience.

### 4.3. Distinguish Synonyms from Distinct Concepts

In natural language, many words have overlapping meanings. In a DSL, every name needs a sharp semantic boundary. If two terms truly differ, keep both names and define their relationship. If they are business synonyms, choose one canonical name and record aliases in documentation or metadata if helpful.

## 5. Consistency in Syntax

Syntax dictates how keywords, names, expressions, delimiters, and blocks combine. A DSL may adopt a declarative style, an expression-oriented style, or a near-natural-language style. Once chosen, apply it systematically.

### 5.1. Same Construct Type, Same Form

For example, a DSL can use the `rule ... { ... }` pattern for all rules:

```text
rule freeShipping {
    when order.total >= 1_000_000
    then shipping.fee = 0
}

rule remoteSurcharge {
    when destination.zone == "remote"
    then shipping.fee += 15_000
}
```

Both rules share the same declaration header, block opening, condition syntax, and action syntax. Readers learn the pattern once and apply it to every rule.

If constructs differ fundamentally in nature, their syntax may differ. For instance, declaring a data type and declaring a rule have different goals, so they need not be forced into the same keyword. Consistency does not mean everything must look identical.

### 5.2. Standardize Delimiters and Block Nesting

A DSL should clearly establish:

- Whether blocks open and close with `{}` or keywords like `begin` and `end`.
- Whether semicolons are required at the end of statements.
- Where commas separate parameters, elements, or properties.
- How lists, expressions, and sub-blocks nest.
- How long expressions wrap across lines.

For example, if the DSL chooses `{}` for blocks, use it consistently across `entity`, `rule`, and `workflow`. If one construct requires a special form, documentation must explain why.

### 5.3. Consistency in Expressing Conditions

Suppose a DSL supports filter conditions. Choose one canonical style:

```text
where order.status == PAID
where order.total >= 500_000
where customer.region in ["north", "central"]
```

Avoid mixing unnecessary variations for the same goal:

```text
where order.status == PAID
filter order.total >= 500_000
only customer.region in ["north", "central"]
```

`where`, `filter`, and `only` could be three distinct keywords if the DSL defines three distinct operations. If they are merely three ways to write the same filter, such variety adds learning burden without benefit.

## 6. Consistency in Semantics

Semantics defines what a valid expression means and how it is processed. Identical syntax whose semantics shift by context can be more dangerous than differing syntax, because users naturally assume two similar expressions behave the same way.

### 6.1. One Operator, One Predictable Meaning

If `==` denotes equality comparison, it should preserve that meaning across supported contexts. For incompatible types, the DSL can reject the comparison or define specific comparison semantics, but it must never silently turn `==` into assignment or pattern matching.

| Operator | Suggested Meaning |
|---|---|
| `==` | Equality comparison |
| `!=` | Inequality comparison |
| `<`, `<=` | Ordering comparison |
| `>`, `>=` | Ordering comparison |
| `and` | Conjunction of two boolean conditions |
| `or` | Disjunction of two boolean conditions |
| `not` | Negation of a boolean condition |

If the DSL uses keywords instead of symbols, keep semantics equally uniform. An operator does not have to support every type; consistency lies in clearly defined applicability rules and exceptions.

### 6.2. Do Not Silently Alter Meaning by Context

For example, `+` can add numbers, add money values of the same currency, or concatenate strings if the language supports those operations. Yet if `+` in another context means "append condition" or "trigger rule," users will struggle to predict behavior.

When overloading an operator, specify supported types and ensure the meaning aligns with common expectations. When meanings diverge significantly, a clearly named function is usually better.

### 6.3. Consistency in Precedence

A DSL must define operator precedence and expression grouping. For instance, in:

```text
not A or B and C
```

users need to know whether `and` binds tighter than `or` or if expressions evaluate left-to-right. A safe approach is documenting a clear precedence table and encouraging parentheses for complex expressions:

```text
(not A) or (B and C)
```

Avoid having different precedence orders between a `rule` condition and a `query` filter unless a specialized reason is explicitly documented.

### 6.4. Consistency for Missing Values and Booleans

When data is missing, boolean expressions may need to handle unknown states. The DSL must specify whether comparing against a missing value yields `false`, `null`, `unknown`, or an error. If three-valued logic is used, explain how `and`, `or`, and `not` behave with `unknown`.

For example, `customer.email == "a@example.com"` when email is absent must yield a well-defined result. If one part of the DSL treats missing values as `false` and another raises an error, users will encounter inconsistent outcomes.

## 7. Consistency in Data Types and Units

Data types are part of semantics. A DSL should apply the same type rules everywhere: property declarations, expressions, function parameters, and return values.

### 7.1. Avoid Ambiguous Implicit Coercions

For example, do not automatically treat the string `"100"` as an integer in a numeric comparison without explicit conversion rules. Implicit coercion can let malformed data slip past checks or behave differently depending on context.

```text
// Clearer when the DSL enforces numeric types
order.total >= 100

// Avoid silently interpreting strings as numbers
order.total >= "100"
```

If type casting is supported, provide explicit conversion functions and define behavior when conversion fails.

### 7.2. Consistency in Units

Numeric values with units cannot be treated as bare numbers. `5 kg` and `500 g` can be compared after unit conversion; `5 USD` and `500 VND` require an exchange rate and valuation timestamp.

The DSL should use domain types or unit metadata to block invalid operations. Rules for comparison, addition, subtraction, and rounding should be uniform across all expressions.

### 7.3. Consistency in Dates and Times

Distinguish calendar dates, absolute instants, and local times. If a property is a `Date`, do not compare it implicitly with an `Instant` without conversion rules. Time zones, precision, and rounding rules must be defined consistently.

## 8. Consistency in Scope and Evaluation Rules

Scope determines which names or variables can be referenced at a given location. A DSL needs clear rules for module, entity, rule, lambda, and nested block scopes.

For example:

```text
entity Order {
    status: OrderStatus

    rule canShip {
        when status == PAID
        then shippingAllowed = true
    }
}
```

Inside the `rule` block, `status` can resolve to `Order.status` via entity scope. If the same name appears inside another nested block, the DSL must specify name resolution order and explicit qualification rules when conflicts arise.

Execution priority rules must also be consistent. When multiple rules match, the DSL must define whether they run in declaration order, by priority, by group, or independently. Execution order must never depend accidentally on internal traversal order of data structures.

## 9. Consistency in Formatting and Presentation Style

Formatting does not replace semantics, yet it strongly affects readability. A DSL should establish standard conventions for indentation, spacing, line breaks, commas, and wrapping long expressions.

Example formatting style:

```text
rule freeShipping {
    when order.total >= 1_000_000
         and order.status == PAID
    then shipping.fee = 0
}
```

Conventions can cover:

- Fixed indent width per block level.
- Consistent line-breaking between conditions and actions.
- Consistent spacing around binary operators.
- Layout of multi-element lists, trailing commas, and multi-line expressions.
- Property ordering inside declarations when order is significant or insignificant.
- Placement of comments and docstrings next to relevant elements.

Provide an automated formatter if the DSL is used regularly. The formatter should produce a canonical format so the same expression does not appear in disparate styles across the repository.

## 10. Consistency in Error Messages

Users need structured, actionable error reporting. A consistent DSL categorizes errors, pinpoints locations, identifies offending expressions, and suggests fixes when possible.

| Error Category | Example | Information to Provide |
|---|---|---|
| Syntax error | Missing `}` or missing operand | Error location, expected construct |
| Name error | Reference `order.staus` does not exist | Invalid name, close valid suggestions if available |
| Type error | Comparing `Money` with `Date` | Actual type and required type |
| Semantic error | Invalid transition between two states | Violated rule and context |
| Configuration error | Missing required property | Property name and how to supply a value |
| Runtime error | Unable to reach data source | Failed operation and associated error code |

Example of a good error message:

```text
row: 12, column: 18
Unknown property: order.staus
Did you mean: order.status?
```

Error messages should use terminology consistent with documentation. If documentation names a concept `OrderStatus`, error messages should use that exact name rather than alternating loosely between "state" and "phase."

## 11. Consistency Between Syntax, Semantics, and Documentation

A DSL can be well-defined in code yet still confuse users if documentation uses outdated examples or tools fail to enforce published rules.

To maintain alignment:

1. Maintain a canonical vocabulary and glossary.
2. Define formal grammar or valid structure for every component.
3. Document semantics for keywords, operators, types, scope, and execution order.
4. Use consistent examples across docs, tutorials, tests, and error messages.
5. Base the formatter and validator on the same language definition.
6. Update documentation and examples whenever syntax or semantics change.

For instance, if `optional` means a property may be omitted in an entity declaration, documentation, parser, type checker, and schema generator must all interpret it the exact same way.

## 12. Consistency and Extensibility

DSLs commonly grow by adding new types, keywords, operators, and constructs. Every extension risks introducing exceptions that erode consistency.

When adding a feature, ask:

- Can the new feature reuse an existing construct?
- Does it introduce a keyword that overlaps or sounds synonymous with an existing one?
- Do its semantics align with general rules for operators and data types?
- Does it create exceptions in precedence, scope, or error handling?
- Does it make syntax less predictable or introduce redundant equivalent forms?

Not every exception is bad. A domain may need a special construct to express a genuinely distinct concept. Still, exceptions require clear justification, narrow scope, and explicit documentation.

### 12.1. Avoid Unnecessary Equivalent Forms

Suppose a DSL permits three ways to write the same condition:

```text
where order.total > 100
filter order.total > 100
only order.total > 100
```

If all three share identical semantics, users must memorize three keywords for zero gain. Choose one canonical form, or clearly specify how these forms differ.

### 12.2. Managing Breaking Changes

When modifying syntax or semantics, assess the impact on existing expressions. Use DSL versioning, deprecation warnings, migration tools, or parallel support for two versions over a transition window.

For example, if a new version alters how `and` and `or` associate, existing expressions may still parse yet produce different results. Such semantic changes must be treated as serious compatibility breaks with an explicit migration plan.

## 13. How to Build and Maintain Consistency

### 13.1. Create a Language Style and Design Specification

Before implementing many features, establish a language conventions document covering:

- Glossary and canonical names of domain concepts.
- Naming conventions and keyword casing.
- Syntax templates for `entity`, `rule`, `query`, `workflow`, or corresponding constructs.
- Operator table with precedence and associativity.
- Rules for data types, casting, units, and missing values.
- Scope rules, name resolution, and execution order.
- Formatting, commenting, and error-message conventions.
- Versioning, deprecation, and migration policies.

### 13.2. Build Canonical Examples and a Conformance Suite

Every critical rule should have valid and invalid examples. A conformance test suite ensures the parser, validator, interpreter, and formatter all adhere to a single definition.

For instance, if the DSL specifies `and` has higher precedence than `or`, include tests proving unparenthesized expressions parse accordingly. If `Money` only compares with `Money` of the same currency, include tests for both matching and mismatched currencies.

### 13.3. Share Formatter and Validator Core Logic

The formatter standardizes layout. The validator checks structure, names, types, and constraints. Both tools should derive from the same language definition or core library so the formatter never accepts an expression the validator rejects, or vice versa.

### 13.4. Review New Features Against Existing Principles

When adding a new keyword or construct, evaluate it within the entire rule system. A feature may look reasonable in isolation yet undermine overall consistency if it uses different terminology, different precedence, or inconsistent error messages.

### 13.5. Gather User Feedback

Observe how users write and read the DSL to spot places where they frequently ask questions, make mistakes, or interpret rules differently. If a construct repeatedly causes confusion, the issue may lie in its name, syntax, semantics, or documentation. Weigh any changes against backward compatibility for existing expressions.

## 14. Combined Example: Consistent vs. Inconsistent DSL

Suppose a DSL describes order shipping rules. An inconsistent design might look like:

```text
rule freeShipping {
    when order.total >= 1_000_000
    then shipping.fee = 0
}

policy remoteArea:
    if destination.zone == "remote"
    do shipping.fee += 15_000

filter paidOrders where order.status == PAID
```

These constructs mix `rule`, `policy`, `filter`, `when`, `if`, `then`, `do`, and differing delimiters. If they represent distinct concepts, those concepts must be defined; if they are arbitrary ways to write the same kind of rule, this design multiplies the conventions users must learn.

A more unified approach:

```text
rule freeShipping {
    when order.total >= 1_000_000
    then shipping.fee = 0
}

rule remoteAreaSurcharge {
    when destination.zone == "remote"
    then shipping.fee += 15_000
}

rule paidOrder {
    when order.status == PAID
    then order.isEligibleForShipping = true
}
```

All three rules use one declaration structure. If the DSL needs data querying or filtering, it can provide a separate construct because its purpose differs from declaring actions. Consistency demands distinguishing roles clearly rather than forcing every task into a single template.

## 15. Balancing Consistency with Flexibility

An overly rigid design can make it hard to express genuinely distinct domain concepts. Conversely, allowing too many ways to write things makes the language hard to learn and maintain.

Apply these guidelines:

- Enforce strong uniformity for common concepts and operations.
- Allow differences when the domain meaning or structure truly differs.
- Do not add syntax solely for stylistic variety when an existing construct expresses the idea clearly.
- When exceptions are necessary, explain the rationale and scope clearly.
- Favor predictability over temporary brevity.

For example, a DSL can use `rule` for condition-action rules, `entity` for data structures, and `workflow` for multi-step processes. Three distinct keywords are justified because they represent three distinct concept categories. Yet all three can share the same naming rules, block braces, indentation, comments, and error messages.

## 16. Conclusion

Consistency equips a DSL with a system of rules that is easy to learn, predictable, and maintainable. It must be upheld across vocabulary, syntax, semantics, data types, scope, formatting, error diagnostics, documentation, and language evolution.

A consistent DSL does not force every construct to look identical. It ensures that constructs serving the same role follow the same principles, while genuine domain differences are expressed clearly and purposefully. When designing or extending a DSL, prioritize reusable patterns, stable semantic rules, shared tooling, and controlled compatibility.
