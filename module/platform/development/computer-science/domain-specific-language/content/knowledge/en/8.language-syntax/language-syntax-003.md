# User-Facing Notation in DSLs

A Domain-Specific Language (DSL) is created so users can express work using familiar concepts from a specific domain. A major factor deciding whether a DSL is easy to use is **user-facing notation**: how concepts, rules, and operations are presented externally for users to read, write, and share.

User-facing notation encompasses keywords, identifiers, operators, delimiters, expression grouping, value formats, line-breaking rules, and other layout conventions. It is the surface users interact with directly. Behind that surface, the system may parse text into a syntax tree, an intermediate model, or data structures for validation and execution.

Designing notation is more than picking brackets or command names. You must understand who will write the DSL, what terminology they know, what errors are likely to happen, whether non-programmers need to read the content, and how long the syntax will be maintained. Good notation helps users recognize meaning and predict behavior; arbitrary notation can make a DSL hard to learn, hard to read, and hard to extend.

## 1. What Is User-Facing Notation?

### 1.1. The Surface of the Language

User-facing notation is how a DSL presents content in a form users can read or produce. For example, a discount rule might be written as:

~~~text
rule WeekendDiscount {
    when order.day is Saturday or Sunday
    then apply discount 10%
}
~~~

In this example:

- **rule**, **when**, **then**, **is**, **or** are keywords or connectors with syntactic meaning.
- **WeekendDiscount** is the identifier naming the rule.
- **order.day** is a reference to a domain property.
- **Saturday**, **Sunday** are values understood by the DSL under a data type.
- **10%** is a percentage value.
- Curly braces and line breaks group the condition part with the action part.

Authors can read this rule like a policy statement. The parser can transform it into an AST, while the runtime executes the action according to defined semantics.

### 1.2. Distinguishing External Notation from Internal Representation

A domain concept can be presented in multiple ways. For example, a user writes:

~~~text
order.total >= 500000
~~~

The parser can build a comparison node with two operands. The system does not need to keep the exact original text form to evaluate the expression; it can use a normalized internal structure.

| Layer | Role | Example |
|---|---|---|
| User-facing notation | How users write and read | order.total >= 500000 |
| Syntactic structure | Describes relationships between elements | GreaterThan node with two operands |
| Semantic representation | Describes meaning after type and domain checking | Comparing order total against a monetary threshold |
| Execution mechanism | Evaluates or translates the expression | Runtime evaluation or generating a query predicate |

Separating these layers allows a team to improve the parser, optimize, or swap backends without necessarily altering the syntax users rely on. However, if external notation changes, stored DSL content may need migration or continued backward compatibility.

### 1.3. Textual Notation and Other Representations

DSLs commonly use text, but user-facing notation does not have to be plain text alone.

| Representation | How Users Interact | Common Examples |
|---|---|---|
| Textual | Type keywords, expressions, and delimiters | SQL, regular expressions, rule languages |
| Structured configuration | Fill in fields, keys, and values | YAML or JSON constrained by a domain schema |
| Tabular | Edit rows and columns in templates | Condition and action decision tables in rule tools |
| Visual | Connect blocks, nodes, or arrows | Workflow designers or process diagrams |
| Hybrid | Edit via UI and view as text | Editors with forms, tables, and a DSL text mode |

Different representations can describe the same domain model. Regardless of which form is chosen, consistent semantics must be defined so content is understood identically.

## 2. Goals of User-Facing Notation

### 2.1. Help Users Express Intent Accurately

Users think in domain concepts such as customer, order, limit, role, or deadline. Notation should let them express those concepts directly.

For example, in a policy DSL:

~~~text
when customer.tier is GOLD
and order.total >= 2000000
then grant freeShipping
~~~

Users can immediately recognize this as the condition granting free shipping to GOLD-tier customers when an order reaches the specified threshold.

If the same rule had to be written using internal indices, field codes, or obscure function names, users would have to memorize an extra mapping layer between business concepts and technical details.

### 2.2. Reduce Cognitive Load

Familiar notation helps users focus on business content instead of decoding syntax.

For example, the comparison operator **>=** is familiar to people trained in programming or mathematics. Yet for business users, writing **at least** or **greater than or equal to** may be easier to grasp.

There is no single best notation for all audiences. A DSL for data engineers might favor concise expressions and familiar operators. A DSL for operations staff might favor near-natural-language statements and guided forms.

### 2.3. Establish Consistency

The same meaning should be expressed using the same convention. If a DSL uses **is** for status comparison in one place but **equals** elsewhere without a semantic difference, users must learn two ways to write the same operation.

Consistency should be maintained across:

- Keyword names and property names.
- Value and unit formatting.
- Condition grouping.
- Action expressions.
- Naming and namespace conventions.
- Error and warning presentation.

### 2.4. Support Discoverability and Learning

Good notation helps users discover what the DSL can do. Clear function names, completion hints, domain-relevant examples, and concrete error messages all support learning.

If a DSL offers many capabilities, users should not be required to memorize the entire keyword list. Editors can provide autocomplete, parameter descriptions, examples, and context-aware suggestions.

### 2.5. Easy Re-Reading and Communication

DSL artifacts are often stored in repositories, databases, or rule management systems. Someone else may read them months or years later.

Notation should make it easy for readers to understand:

- Which target or subject a rule applies to.
- Which conditions must hold.
- What actions will occur.
- What values and units are used.
- Which parts are optional and which are required.

Re-readability matters just as much as initial writing speed. Overly terse syntax may save keystrokes but forces readers to guess meaning.

## 3. Core Elements of Notation

### 3.1. Keywords

Keywords are words with special syntactic meaning, such as:

- **rule** to declare a rule.
- **when** to begin a condition.
- **then** to begin an action.
- **and**, **or**, **not** to combine logical expressions.
- **true**, **false**, **null** to represent special values.

Keywords should be concise, consistent, and avoid colliding with common identifiers. If a DSL allows keyword extensions, namespace rules or collision-avoidance mechanisms are needed.

Avoid adding keywords merely to make syntax resemble natural prose. Each keyword should have a clear role and avoid misleading readers about semantics.

### 3.2. Identifiers

Identifiers name rules, variables, data fields, functions, or modules.

For example:

~~~text
rule HighValueCustomer
let orderTotal = order.total
call finance.calculateTax(orderTotal)
~~~

Naming rules need to answer:

- Is it case-sensitive?
- Can names start with digits?
- Are underscores or hyphens allowed?
- Is Unicode supported?
- Can names match keywords?
- What is the maximum name length?
- Are there domain or namespace naming conventions?

Names should reflect domain meaning. **customerStatus** is generally easier to understand than an encoded name like **cst_st** without accompanying documentation.

### 3.3. Literal Values

Literals are values written directly in expressions. Common types include:

| Type | Example | Design Notes |
|---|---|---|
| Integer | 12, 1000 | Specify signs, grouping separators, and range |
| Decimal | 12.5 | Specify decimal point and precision |
| String | "Hồ Chí Minh" | Specify quote characters and escaping rules |
| Boolean | true, false | Avoid multiple spellings for the same value |
| Date | 2026-11-15 | Specify format and time zone if applicable |
| Percentage | 10% | Define whether 10% is stored as 0.1 or 10 |
| Currency | 500000 VND | Bind value with currency unit |
| Null value | null | Specify comparison and propagation rules |

Literal formats should align with how users enter data and how values are stored. For example, if a DSL allows commas as decimal separators in a locale, the parser must clearly distinguish that comma from an argument separator.

### 3.4. Operators

Operators represent computations or relationships between values.

| Group | Example | Meaning |
|---|---|---|
| Arithmetic | +, -, *, / | Numeric calculation |
| Comparison | ==, !=, <, <=, >, >= | Compare two values |
| Logical | and, or, not | Combine conditions |
| Membership | in, contains | Test element membership or inclusion |
| Range | between, within | Test numeric intervals or time windows |
| Null | is null, is not null | Check for null values |

Not every operator fits every domain. A financial DSL may need currency comparison operators while disallowing adding two values in different currencies. A temporal DSL may need **before**, **after**, and **within** to express time relations clearly.

### 3.5. Delimiters and Grouping Symbols

Parentheses, commas, colons, and semicolons mark structural boundaries.

For example:

~~~text
calculateTax(amount: 1000000, region: "VN")
~~~

Parentheses group arguments; commas separate arguments; colons associate parameter names with values.

Common conventions include:

- Parentheses for grouping expressions or parameter lists.
- Square brackets for lists or indexing.
- Curly braces for declaration blocks.
- Colons for key-value mapping or type annotations.
- Dots for property access or namespaces.
- Commas or newlines for element boundaries.

Avoid reusing the same symbol for multiple hard-to-distinguish roles if users frequently read complex expressions.

### 3.6. Whitespace and Newlines

Whitespace can serve merely to separate tokens or carry syntactic significance.

For example, a DSL might allow:

~~~text
when order.total > 1000000
and customer.tier is GOLD
~~~

or:

~~~text
when order.total > 1000000 and customer.tier is GOLD
~~~

If newlines are insignificant, the parser should treat both forms identically. If newlines terminate statements or group blocks, that rule must be documented explicitly.

Relying on indentation can keep text clean and readable, but requires clear rules for tabs versus spaces, blank lines, and indentation errors. If users often copy-paste content across tools, indentation-sensitive syntax requires careful design.

### 3.7. Comments

Comments let authors explain intent without affecting execution.

For example:

~~~text
# Apply promotional discount during weekend campaign
rule WeekendDiscount {
    when order.day is Saturday or Sunday
    then apply discount 10%
}
~~~

The DSL must specify how comments begin, where they end, and whether multi-line comments are supported. If DSL content serves as documentation or undergoes auditing, comments can be vital for maintainability.

## 4. Choosing a Notation Style

### 4.1. Near-Natural-Language Notation

For example:

~~~text
when order total is at least 1000000
then apply free shipping
~~~

Advantages:

- Close to how domain experts phrase rules.
- Easy to read for people unfamiliar with programming operators.
- Allows rules to read like business sentences.

Limitations:

- Sentences get verbose and potentially ambiguous.
- Requires strict grammar rules to prevent multiple interpretations.
- Difficult to support arbitrary complex expression structures.

Natural language does not automatically make syntax easy to understand. If a sentence has multiple clauses, exceptions, or nested negations, readers can still misinterpret it.

### 4.2. Mathematical and Programming Notation

For example:

~~~text
order.total >= 1000000 && order.status == PAID
~~~

Advantages:

- Concise.
- Uses conventions familiar to programmers.
- Easy to compose expressions and build analysis tools.

Limitations:

- Can be harder for business users to read.
- Some symbols carry different meanings across contexts.
- Users must understand operator precedence and data types.

This style suits technical audiences or scenarios requiring high expression composability.

### 4.3. Key-Value Declarative Notation

For example:

~~~yaml
rule:
  name: WeekendDiscount
  condition:
    field: order.day
    operator: in
    value:
      - Saturday
      - Sunday
  action:
    type: applyDiscount
    percent: 10
~~~

Advantages:

- Clear structure.
- Easy to validate against a schema.
- Works well with form generators and data-processing tools.

Limitations:

- Verbose across lines and keys.
- Complex expressions can be awkward to represent.
- Users must know the data schema and nesting rules.

YAML or JSON formats become a form of DSL only when the application assigns domain-specific semantics to that structure. An ordinary configuration file is not necessarily a DSL.

### 4.4. Tabular Notation

A rule set can be presented as a table:

| Condition | Operator | Value | Action |
|---|---|---|---|
| order.total | greater than or equal | 1,000,000 VND | Free shipping |
| customer.tier | equals | GOLD | Apply member discount |

Tables fit repetitive condition structures where users edit visually. However, nested conditions, complex OR groups, or multi-step actions can make tables unwieldy.

### 4.5. Visual Notation

A workflow designer can represent processing steps with blocks and arrows. Users drag and connect steps instead of writing text.

The advantage is seeing control flow directly. Limitations include large diagrams becoming hard to lay out, difficult to compare via text diffs, and hard to operate via keyboard without strong accessibility support.

### 4.6. Combining Multiple Styles

A product may offer forms for basic input, tables for editing conditions, and a text mode for viewing or editing advanced expressions.

When supporting multiple representations, define a shared semantic model. Switching between modes must preserve information, including comments, ordering, metadata, and constructs that one mode does not display directly.

## 5. Designing Clear Grammar Rules

### 5.1. Grammar Describes Valid Writing

A *grammar* defines how tokens combine into valid constructs. A small DSL can describe its grammar in EBNF.

Simple example:

~~~text
rule        = "rule", identifier, "{", condition, action, "}" ;
condition   = "when", expression ;
action      = "then", actionExpression ;
expression  = comparison, { logicalOperator, comparison } ;
comparison  = reference, comparisonOperator, literal ;
reference   = identifier, { ".", identifier } ;
~~~

This is an illustrative grammar. It shows that a rule consists of a name, a block, a condition, and an action; a condition can consist of multiple comparisons joined by logical operators.

A grammar must clearly specify:

- Which tokens are accepted.
- Which parts are required or optional.
- Element ordering.
- How blocks and expressions nest.
- Operator precedence rules.
- How repeated elements and empty lists are handled.

### 5.2. Operator Precedence

When an expression contains multiple operators, evaluation order must be defined.

For example:

~~~text
customer.tier == GOLD or order.total > 1000000 and order.isPaid
~~~

If **and** has higher precedence than **or**, the expression is interpreted as:

~~~text
customer.tier == GOLD
or
(order.total > 1000000 and order.isPaid)
~~~

If users do not know this rule, they may misread the condition. Parentheses should be supported so authors can express logical grouping explicitly.

DSL documentation must include an operator precedence table, associativity directions, and examples. Users should not have to infer rules merely from syntax.

### 5.3. Minimal Syntax vs. Alternative Forms

A DSL can support multiple ways of writing the same meaning. For example:

~~~text
order.total >= 1000000
~~~

and:

~~~text
order.total is at least 1000000
~~~

Both can express the same comparison. However, too many alternative syntaxes increase learning, testing, and documentation costs.

Pick one canonical form for storage or auto-formatting. Alternative forms should only be supported when they substantially improve accessibility or fit a specific user group.

### 5.4. Syntactic Sugar and Canonical Syntax

Syntactic sugar is a shorter way to write a construct that can also be expressed in canonical syntax.

For example:

~~~text
order.total between 100000 and 500000
~~~

can be equivalent to:

~~~text
order.total >= 100000 and order.total <= 500000
~~~

Syntactic sugar improves readability when it reflects a clear domain concept. Still, every sugared form needs an exact semantic definition, boundary handling (inclusive vs. exclusive), and a mapping to canonical representation.

### 5.5. Syntax Versioning

When a grammar changes, saved DSL programs may be read by newer versions. A syntax version can be declared at the top of a document or stored in metadata.

Illustrative example:

~~~text
syntaxVersion 2

rule WeekendDiscount {
    when order.day in [Saturday, Sunday]
    then apply discount 10%
}
~~~

The parser can use the version to select the grammar or apply compatibility rules. Do not silently reinterpret old content under new semantics if doing so alters business outcomes.

## 6. Naming and Domain Terminology

### 6.1. Names Should Reflect Business Concepts

Field and function names are part of the language. If the domain model uses the term **deliveryAddress**, the DSL should prefer that name rather than inventing another term like **shipTo** without reason.

A shared vocabulary keeps documentation, source code, UI, and rules aligned.

### 6.2. Avoid Cryptic Abbreviations

Names like **custTyp**, **ordAmt**, or **dscPct** may be short, but they confuse newcomers. Spelling names out reduces the need to look up meanings.

Abbreviations should only be used when they are widely established domain terms clearly defined in documentation.

### 6.3. Namespaces and Name Collisions

When a DSL spans multiple modules, names can be organized by namespaces:

~~~text
sales.customerTier
finance.taxRate
shipping.deliveryZone
~~~

Namespaces clarify origin and prevent collisions. Define rules for imports, aliases, and handling unqualified names.

### 6.4. Distinguish Display Labels from Technical Identifiers

A product might display the label **Priority Customer** in the UI while using the stable identifier **PRIORITY_CUSTOMER** in the DSL.

Separating display labels from identifiers lets the UI translate languages without forcing DSL programs to change. If identifiers change with UI translations, stored programs can become unportable or fail to parse.

## 7. Units, Date/Time, and Context-Dependent Values

### 7.1. Values Must Carry Units When Needed

The number 100 could mean 100 VND, 100 kilograms, 100 percent, or 100 days. If a DSL stores raw numbers without expressing units, expressions can be misinterpreted.

For example:

~~~text
order.total >= 1000000 VND
shipment.weight <= 20 kg
discount.rate = 10%
subscription.duration = 30 days
~~~

The DSL should define valid units, conversion rules, and rounding policies. Avoid automatically adding or comparing values of different units without explicit conversion rules.

### 7.2. Dates and Times

Dates and times have many representations. A DSL needs to define:

- Supported date formats.
- Whether timestamps include time zones.
- How timezone-naive time values are interpreted.
- Whether time intervals are inclusive of start and end points.
- How business days and holidays are calculated.

For instance, **within last 30 days** needs clarity on the reference timestamp and time zone. When results affect business logic, the clock source should be controlled and substitutable in tests.

### 7.3. Locale-Specific Number Formatting

Some countries use dots as thousands separators and commas as decimal points; others use the opposite convention.

If a DSL allows locale-based numeric input, the parser must know which locale applies. Never guess formatting from raw strings, because **1,234** can be read differently.

For DSL files stored in repositories or automated pipelines, a single canonical format is easier to exchange and test. The UI can display numbers according to user locale and save them in canonical format.

## 8. User-Friendly Notation Does Not Mean Arbitrary Syntax

### 8.1. Natural Language Can Be Ambiguous

A sentence like:

~~~text
Give discount to large orders from loyal customers
~~~

can have multiple interpretations:

- Both large orders and loyal customers are required conditions.
- Either a large order or a loyal customer suffices.
- Only applies when loyal customers place orders above some threshold.

A DSL needs structure to explicitly represent logical relationships, thresholds, and condition scopes.

### 8.2. Avoid Overloaded Keywords

A word like **active** could describe an account, an order, or a campaign. If the same word changes meaning depending on context, specify types or namespaces so readers know which object is referenced.

### 8.3. Syntax Must Parse Deterministically

Valid DSL content should have an unambiguous parse. If a string can match two distinct structures with no disambiguation rule, the parser may raise an ambiguity error or pick an unexpected interpretation.

Grammar design should avoid unnecessary conflicts, define precedence, and provide delimiters where boundaries are unclear.

### 8.4. Do Not Equate Readability with Looking Like English

A DSL can use English, Vietnamese, or specialized terminology. What matters is that target users understand it and concepts are used consistently.

A syntax using English words whose domain names, error messages, and documentation are inconsistent can still be hard to learn. Concise syntax with familiar operators can be far better suited for technical users.

## 9. Designing Notation for Accessibility

### 9.1. Do Not Rely on Color Alone

If an editor uses color to distinguish keywords, errors, and values, pair it with icons, underlines, labels, or text messages. Users with color-vision deficiency still need to perceive status clearly.

### 9.2. Support Keyboards and Assistive Technologies

For DSLs with visual interfaces, every important action should be keyboard-operable. Buttons, input fields, and blocks need accessible names so screen readers can identify them.

### 9.3. Understandable Error Messages

Errors should indicate location, invalid content, and how to fix it. Avoid exposing raw parser codes or stack traces alone.

For example:

**Unhelpful message:** Unexpected token at position 42.

**More helpful message:** Property **order.deliverDate** does not exist. Did you mean **order.deliveryDate**?

Fix suggestions should be grounded in real schemas and context. Avoid suggesting a field name solely by string similarity if its data type or domain context does not fit.

### 9.4. Supporting New Users

An editor can provide:

- Starter rule templates.
- Context-aware keyword suggestions at cursor position.
- Function and parameter descriptions.
- Valid examples.
- Live validation while typing.
- Safe previews of rule impact where feasible.

These aids help users learn the syntax directly inside their workspace.

## 10. Internationalization and Localization of Notation

### 10.1. Display Language vs. Syntax Language

A DSL can keep fixed English keywords while translating the UI, documentation, and error messages. This keeps DSL files uniform across environments.

For example, the identifier **customerTier** remains constant in programs, while the UI displays the label **Hạng khách hàng**.

### 10.2. When Should Keywords Be Translated?

If a DSL targets non-technical users, localized keywords can accelerate initial learning. However, if the same programs must be exchanged across countries or run across environments, maintaining multiple keyword sets increases support costs.

One option is keeping one canonical syntax while providing localized UIs, docs, and autocomplete hints. If multiple keyword sets are allowed, specify normalization on save and conversion across language versions.

### 10.3. Unicode and Identifiers

Unicode support lets display names and comments use many languages. Still, identifiers must be handled consistently:

- Define Unicode normalization (e.g., NFC).
- Specify which characters are permitted in names.
- Guard against lookalike characters with different code points.
- Specify case sensitivity.
- Establish policies for control and invisible characters.

In high-security systems, validate identifiers to mitigate homoglyph confusion.

## 11. Error Messages and Debuggability

### 11.1. Syntax Errors

Syntax errors occur when content violates the grammar.

For example:

~~~text
rule WeekendDiscount {
    when order.day is Saturday
    then
}
~~~

The action part is missing. The parser should point out that an action expression is expected after **then**, rather than reporting only a generic failure.

### 11.2. Semantic Errors

An expression can be syntactically valid yet semantically invalid:

~~~text
when order.total contains "high"
then apply discount 10%
~~~

If **order.total** has type Money, the **contains** operator may be invalid. The semantic analyzer should report the actual type and supported operations.

### 11.3. Runtime Errors

An extension function may fail when calling an external service or when real data violates preconditions. The runtime must distinguish business errors from technical errors and associate them with the relevant expression or action.

### 11.4. Preserving Source Locations Across Transformations

If the DSL lowers through an AST, IR, and multiple passes, retain source location info or source maps. When the backend catches an error, the system can still point back to the line and column the user wrote.

This is part of the notation experience: users need to know where the issue lies in what they wrote, not in an internal structure they never see.

## 12. Auto-Formatting and Presentation Conventions

### 12.1. One Canonical Formatting Style

Auto-formatting keeps whitespace, line breaks, and indentation uniform. Multiple authors may write the same rule in different styles; a formatter normalizes them to a canonical layout for easy reading and diffing.

### 12.2. Formatters Must Not Alter Semantics

A formatter should only adjust presentation. It must never silently alter values, condition ordering, or expression grouping.

If the DSL has equivalent syntaxes, a formatter can rewrite to the canonical form while preserving meaning. Cases where meaning cannot be guaranteed must be left untouched or flagged clearly.

### 12.3. Presentation Conventions

DSL documentation should specify:

- Block indentation style.
- Line-breaking rules.
- Spacing around operators.
- Placement of commas and semicolons.
- Formatting for long lists.
- Multi-line string conventions.
- Property sorting if order is insignificant.

A consistent formatter helps code reviews focus on business changes rather than layout differences.

## 13. Evolving Notation Without Breaking Existing Content

### 13.1. Why Backward Compatibility Matters

DSL content may reside in databases, config files, repositories, or customer systems. When syntax evolves, legacy programs still need to be parsed or migrated in a controlled manner.

### 13.2. Adding New Syntax

Adding a new keyword or function carries low risk if that name was not already used as an identifier in existing content. However, if a new keyword collides with an existing user-defined name, the parser may interpret old programs differently.

Contextual keywords, namespaces, or prefixed syntax can help reduce collisions.

### 13.3. Modifying Existing Syntax

When renaming or removing old syntax:

1. Announce the new form and rationale.
2. Continue supporting the old form during a transition period if possible.
3. Emit warnings with source positions.
4. Provide automated migration tools when rules are deterministic.
5. Track syntax versions on stored content.

### 13.4. Never Change Semantics Silently

A subtle change in an operator, default value, or null handling can cause business rules to produce different outcomes. Treat semantic changes as breaking contract changes and regression-test active programs.

## 14. Process for Designing User-Facing Notation

Follow this workflow:

1. **Identify users:** who will write, read, review, and maintain the DSL?
2. **Gather domain terminology:** list concepts and the names users currently use.
3. **Choose representation styles:** text, structured config, table, visual, or hybrid.
4. **Identify core constructs:** declarations, conditions, actions, expressions, and grouping.
5. **Define tokens and naming rules:** keywords, identifiers, literals, operators, and delimiters.
6. **Write the grammar:** specify ordering, required parts, optional parts, and precedence.
7. **Define semantics:** specify data types, units, null handling, dates/times, and evaluation rules.
8. **Design error messages:** tie errors to source positions and domain concepts.
9. **Test with target users:** have them read, write, and modify realistic rules.
10. **Standardize and version:** supply a formatter, documentation, examples, and migration policies.

Use real examples from users' daily work rather than evaluating syntax solely on artificial expressions. Syntax that looks clean in documentation can become cumbersome when handling dozens of conditions, edge cases, and exceptions.

## 15. Complete Example: Designing Notation for a Promotion Policy DSL

Suppose a team needs a DSL for sales staff to read and edit promotional policies.

### 15.1. Initial Syntax

~~~text
rule LoyalCustomerOffer {
    description "Promotion for member customers"

    when customer.tier is GOLD
         and order.total >= 2000000 VND

    then grant discount 10%
         and grant freeShipping
}
~~~

Notation used:

- **rule** to declare a policy.
- **description** to record a human-readable summary.
- **when** and **then** to separate conditions from actions.
- **is** and **and** to compose conditions.
- **>=** to express a threshold.
- **VND** and **%** to specify units.

### 15.2. Business Reading

The rule means: a GOLD-tier customer whose order total is at least 2,000,000 VND receives a 10% discount and free shipping.

This notation lets sales staff read core conditions easily. Developers can still parse the syntax into an AST and validate data types before saving the rule.

### 15.3. Questions That Must Be Defined

- What happens if a customer is GOLD tier but the order total is below the threshold?
- Is the discount calculated before or after tax?
- Does 10% apply to the whole order or only eligible items?
- If two promotion rules both match, which takes priority?
- Can promotions stack?
- If a customer's tier changes during checkout, which tier applies?

These questions belong to business semantics and cannot be solved merely by making syntax look more like natural language. Good notation must let users express those decisions unambiguously.

### 15.4. Extending Rules with Condition Grouping

As policies grow more complex, the DSL can allow grouping:

~~~text
when (
    customer.tier is GOLD
    or customer.hasLoyaltyVoucher
)
and order.total >= 2000000 VND
then grant discount 10%
~~~

Parentheses clarify that a customer only needs to satisfy either tier or voucher status, while the order must still meet the value threshold.

### 15.5. Canonical Formatting

A formatter can normalize expressions to:

~~~text
rule LoyalCustomerOffer {
    description "Promotion for member customers"

    when (
        customer.tier is GOLD
        or customer.hasLoyaltyVoucher
    ) and order.total >= 2000000 VND

    then grant discount 10%
         and grant freeShipping
}
~~~

Normalization gives rules a consistent presentation style, facilitating comparison and change reviews.

## 16. Common Pitfalls in Notation Design

### 16.1. Too Many Ways to Write the Same Meaning

If a DSL allows **is**, **equals**, **==**, and **same as** to express the exact same comparison with no difference, users must memorize multiple variants. Pick one canonical form and support variants only with clear justification.

### 16.2. Overly Technical Keyword Names

Names like **evalNode**, **invokeHandler**, or **resolveRef** fit internal APIs but do not suit business users. User-facing notation should reflect domain concepts.

### 16.3. Using Near-Synonyms with Different Semantics

For instance, **active**, **enabled**, and **available** might describe distinct states. If used interchangeably without care, readers cannot tell which condition is actually checked.

### 16.4. Omitting Units and Default Values

The expression **duration > 30** leaves unclear whether 30 means seconds, minutes, or days. Undocumented defaults can cause the same rule to yield different outcomes across environments.

### 16.5. Error Messages Written Only for Parser Authors

Technical error messages do not help domain users fix rules. Translate errors into contextual messages naming domain concepts and remediation steps.

### 16.6. Changing Syntax Without Checking Saved Content

Adding keywords or altering parsing rules can invalidate legacy programs or change their meanings. Run compatibility checks and plan migrations.

### 16.7. Concise Syntax That Cannot Be Re-Read

Excessive brevity can make expressions rely on implicit knowledge. Prioritize re-readability, especially for rules governing money, access control, or critical workflows.

## 17. Self-Assessment Questions

1. How does user-facing notation differ from an AST and semantic representation?
2. Which elements make up the syntactic surface of a DSL?
3. When should near-natural-language syntax be used versus programming operators?
4. Why is defining operator precedence necessary?
5. What benefits does syntactic sugar bring, and what costs does it introduce?
6. Why should currency and duration values be expressed with explicit units or context?
7. Distinguish localized display labels from stable technical identifiers.
8. What information should a good error message contain?
9. What must a formatter guarantee to avoid altering program meaning?
10. When changing syntax, what steps ensure legacy DSL content continues to be supported?

## Conclusion

User-facing notation is the surface users rely on to read, write, and communicate models or rules in a DSL. It spans keywords, identifiers, literals, operators, delimiters, whitespace, comments, and layout conventions. Notation design should align with target users' knowledge, domain terminology, and task complexity.

Effective notation features deterministic grammar, clear semantics, consistent naming, understandable error diagnostics, and the ability to evolve without silently altering legacy content. Near-natural-language syntax, programming operators, structured configs, tables, and visual UIs can each fit depending on context. What matters is that users can express their intent accurately, re-read it reliably, and predict how the system will interpret it.
