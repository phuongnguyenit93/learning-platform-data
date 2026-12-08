# Identifiers

## 1. Concept and Role in a DSL

An **identifier** is a name used to identify a meaningful element in a language, such as a variable, property, function, data type, table, field, rule, workflow, or domain entity. In a Domain-Specific Language (*DSL*), identifiers form the bridge between syntax and business concepts: authors use names to point to the exact object or action the system understands.

Example in an order-management DSL:

```text
rule "vip-discount" {
    when customer.tier == "GOLD"
    then order.discountPercent = 10
}
```

In this example:

- `customer` and `order` are identifiers denoting objects or variables available in context.
- `tier` and `discountPercent` are property names.
- `rule`, `when`, and `then` are language-defined keywords, not free-form identifiers in these positions.
- `"vip-discount"` is a string literal used as a rule label. It is not automatically an identifier merely because it names a rule.

A DSL can use identifiers for many kinds of entities. Lexical rules decide which character sequences count as names; syntactic analysis decides where names appear; semantic analysis determines what object a name refers to and whether it is valid.

Identifiers therefore have three layers to distinguish:

1. **Lexical form:** does the character sequence satisfy name-formation rules?
2. **Syntactic position:** does the name appear in a position allowed by the grammar?
3. **Meaning:** is the name declared, in the right scope, and of the right kind of object?

A string can be lexically valid yet semantically invalid. For instance, `unknownCustomer` may be a valid identifier, but without a corresponding declaration or binding, the semantic analyzer must report an error.

## 2. How Do Identifiers Differ from Keywords, Literals, and Display Labels?

Lexical elements can look similar while carrying different roles.

| Element | Role | Example |
|---|---|---|
| Identifier | Refers to a named symbol or element | `customer`, `totalAmount`, `calculateTax` |
| Keyword | Reserved word with fixed syntactic meaning | `rule`, `when`, `then` |
| Literal | Value written directly in the program | `42`, `"GOLD"`, `true` |
| Comment | Explanatory text ignored or preserved for tools | `// apply only to active orders` |
| Display label | Human-readable label, possibly unused for symbol resolution | `"VIP Customer"` |

Example:

```text
let customerName = "An";
let orderTotal = 250000;
```

`customerName` and `orderTotal` are identifiers; `let` may be a keyword depending on the DSL; `"An"` and `250000` are literals.

Display labels can contain spaces, punctuation, or natural language. Do not assume a display label is an identifier. A system might use a stable identifier like `vip_customer` while displaying the label `"Loyal Customer"`. This separation lets you rename UI labels without breaking references in DSL documents.

## 3. Lexical Rules for Identifiers

### 3.1. Starting and continuing characters

A common rule is that a name must start with a letter or underscore, and subsequent characters may include letters, digits, and underscores.

Example of a simple ASCII grammar:

```text
IDENTIFIER = LETTER (LETTER | DIGIT | "_")*
LETTER     = "A".."Z" | "a".."z" | "_"
DIGIT      = "0".."9"
```

Under this illustrative rule:

| String | Valid? | Explanation |
|---|---|---|
| `customer` | Yes | Starts with a letter |
| `_internal` | Yes | Starts with an underscore |
| `order2` | Yes | Digit appears after the first character |
| `customer_name` | Yes | Underscore appears inside |
| `2ndOrder` | No | Starts with a digit |
| `order-total` | No | Hyphen is not permitted |
| `customer name` | No | Contains a space |
| `total.amount` | Not a single identifier | May be a multi-part property access expression |

This is only one design choice. A DSL may allow hyphens, Unicode characters, or other rules. What matters is that the grammar states it clearly and the lexer enforces it uniformly.

### 3.2. General EBNF rule

An identifier can be described in EBNF:

```text
Identifier ::= IdentifierStart IdentifierContinue*
IdentifierStart ::= Letter | "_"
IdentifierContinue ::= Letter | Digit | "_"
```

If a DSL supports hierarchical names like `customer.address.city`, that is usually a separate syntactic construct built from multiple identifiers:

```text
QualifiedName ::= Identifier ("." Identifier)*
```

In this case, `customer`, `address`, and `city` are three distinct identifiers; the dot is a delimiter token. The parser can construct a property-access node or a qualified-name node depending on DSL semantics.

### 3.3. Case sensitivity

A DSL must decide whether identifiers are *case-sensitive*.

If case-sensitive:

```text
customer
Customer
CUSTOMER
```

are three distinct names.

If case-insensitive, those spellings may be treated as the same name. The system then needs a normalization rule, such as converting to lowercase using a locale-independent rule before symbol-table lookup.

Case sensitivity can be useful for developer-oriented DSLs because it aligns with many host languages. Case insensitivity can be convenient for configuration DSLs written by domain experts, though it invites name collisions and complicates verbatim display. Do not change this policy arbitrarily after DSL documents have been stored.

### 3.4. Whitespace and delimiters

Normally, spaces cannot appear inside a single identifier. The parser uses whitespace to separate tokens:

```text
customer tier
```

may be two separate identifiers, not a single name containing a space. If a DSL needs names with spaces, it can use a *quoted identifier* or a string-typed label field:

```text
field "Customer tier" {
    type = string
}
```

Specify clearly whether the quoted string in this position is a quoted identifier or merely a label. The two concepts should not be mixed up.

## 4. Quoted Identifiers

Some DSLs allow names containing spaces, hyphens, special characters, or colliding with keywords by enclosing them in special delimiters.

Hypothetical syntax example:

```text
select [Order Total], [Customer Name]
from [Sales Report]
where [Order Status] == "PAID"
```

In this example, square brackets denote quoted identifiers. Another DSL might use double quotes or backticks:

```text
select [order-total]
from [monthly sales]
```

There is no universal convention across all DSLs. The design team must determine:

- Opening and closing delimiters for quoted names.
- How to escape the delimiter character itself inside the name.
- Whether the name is case-sensitive.
- Whether Unicode normalization applies.
- In which positions quoted identifiers are permitted.
- Whether quoted identifiers may match keywords.
- Whether empty or whitespace-only names are allowed.

Quoted identifiers allow expressing names the way users expect, but complicate the grammar and error messages. Only add them when the domain truly needs names with characters outside the ordinary identifier set.

## 5. Keywords and Identifiers

### 5.1. Reserved keywords

A *reserved keyword* is a word set aside for the DSL's syntax. If `rule` is a keyword, users cannot declare an ordinary variable named `rule` in positions where the lexer recognizes keywords.

Example:

```text
rule "discount" {
    when order.total > 100000
    then discount.percent = 10
}
```

The words `rule`, `when`, and `then` serve structural roles. Reserving them keeps the grammar easy to parse and reduces ambiguity.

### 5.2. Contextual keywords

Some DSLs treat a word as a keyword only in a certain context. For example, `from` might be a keyword inside a query statement, while still allowed as an identifier in another construct if the grammar permits it.

```text
query {
    from orders
}

variable from = "source"
```

This is a hypothetical example of a contextual keyword. This design reduces the number of reserved words, but the parser must track context more precisely. Avoid creating too many exceptions that prevent authors from predicting which words are allowed as names.

### 5.3. Handling keyword conflicts

There are several strategies:

1. **Fully reserved:** keywords cannot be used as ordinary identifiers.
2. **Allow quoted identifiers:** users can write names matching keywords inside quotes.
3. **Contextual keywords:** reserve words only in specific syntactic positions.
4. **Avoid common words as control keywords:** pick domain-specific keywords to reduce conflicts.

For example, if `order` is a keyword, users may need to wrap that name in square brackets or another quoted-identifier syntax to declare a variable. Specific rules depend on the DSL.

## 6. Naming Conventions in a DSL

Lexical rules determine which names are valid; naming conventions keep valid names readable and consistent.

### 6.1. Common styles

| Style | Example | Commonly used for |
|---|---|---|
| camelCase | `customerName`, `totalAmount` | Variables, properties, functions in many programming APIs |
| PascalCase | `CustomerAccount`, `OrderPolicy` | Data types, entities, structs |
| snake_case | `customer_name`, `total_amount` | Field names, variables, or configuration |
| kebab-case | `customer-name`, `monthly-report` | Slugs, configuration names, or quoted identifiers |
| UPPER_SNAKE_CASE | `MAX_RETRY`, `DEFAULT_LIMIT` | Constants or special configuration names |

These are conventions, not mandatory syntactic requirements. A DSL should pick a style suited to its users and use it consistently in documentation, examples, and tooling.

### 6.2. Choosing domain-meaningful names

Names should describe concepts users understand:

```text
customer
invoice
shippingAddress
taxRate
approvalStatus
```

Avoid vague names like `x1`, `tmp`, or `data2` in long-lived business rules. Abbreviations can be useful when standard in the field, but should follow conventions and be documented.

### 6.3. Separating domain names from technical names

A business-oriented DSL should favor domain language over forcing users to know internal application structures.

For example:

```text
when customer.isPreferred
then apply loyaltyBenefit
```

can be easier to understand than an expression based on database table codes, columns, or storage-layer class names. A mapping layer between DSL identifiers and the internal model lets the team change implementations without forcing users to edit every DSL document.

### 6.4. Avoiding overly similar names

Names like `userId`, `userID`, `userid`, and `user_id` can cause confusion, especially in case-insensitive DSLs. Rules should check for near-duplicate names or names differing only in spelling style when a domain has many symbols.

## 7. Scope and Name Resolution

An identifier only has meaning once the system determines which symbol it refers to. This task is called **name resolution**.

### 7.1. Symbol table

The semantic analyzer typically uses a symbol table to store information about declared symbols: name, kind, type, scope, declaration location, and related metadata.

Example:

```text
let taxRate = 0.08

rule "calculate-total" {
    let subtotal = order.subtotal
    let tax = subtotal * taxRate
    return subtotal + tax
}
```

The symbol table might record:

| Name | Symbol kind | Scope |
|---|---|---|
| `taxRate` | Variable or constant | Module scope |
| `calculate-total` | Rule name | Rule list |
| `subtotal` | Local variable | Rule body |
| `tax` | Local variable | Rule body |
| `order` | Provided variable/context | Execution scope |

The table above is illustrative only. Actual declarations and scopes depend on the grammar and execution model of the DSL.

### 7.2. Scope

*Scope* determines where a name is visible and usable. A DSL may have:

- Global or module scope.
- Scope within a rule or workflow.
- Local block scope.
- Parameter scope of a function or lambda expression.
- Namespace or package scope.

Example:

```text
let currency = "VND"

rule "order-total" {
    let subtotal = order.subtotal
    let tax = subtotal * taxRate
    return subtotal + tax
}
```

`currency` may belong to module scope; `subtotal` and `tax` may exist only inside the rule body. If an author references `tax` outside the rule, the semantic analyzer must report an error unless the DSL has a rule exporting that name to an outer scope.

### 7.3. Shadowing

*Shadowing* occurs when a declaration in an inner scope has the same name as a declaration in an outer scope. Example:

```text
let status = "NEW"

rule "check-order" {
    let status = order.status
    return status
}
```

Inside the rule body, `status` can refer to the local variable and hide the outer variable. A DSL may allow, warn on, or forbid shadowing. If allowed, resolution rules must clearly prioritize the innermost scope.

Shadowing is convenient in some languages, but can make it hard for readers to tell which declaration a name refers to. In configuration or business DSLs, restricting shadowing often reduces confusion.

### 7.4. Namespaces and qualified names

Namespaces group related symbols and avoid name collisions.

Example:

```text
sales.Order
inventory.Stock
billing.Invoice
```

These may be qualified names consisting of a namespace and a member name. The dot is usually a delimiter token, not necessarily part of a single identifier.

If two modules both declare `Status`, their full names might be `sales.Status` and `shipping.Status`. The DSL needs rules for imports, aliases, and precedence when multiple matching names exist.

### 7.5. Imports and aliases

A DSL may support imports to use symbols from other modules:

```text
import sales.Order as SalesOrder
import billing.Invoice

rule "invoice-check" {
    when SalesOrder.total > 0
    then Invoice.validate()
}
```

The example illustrates the idea, not the syntax of a specific DSL. With aliases, the symbol table must track the relationship between the name used in the document and the original symbol. Import errors should clearly indicate missing modules, unexported names, or duplicate aliases.

## 8. Unicode and Multilingual Identifiers

### 8.1. Should Unicode be allowed?

A DSL aimed at global users may need identifiers containing Unicode characters:

```text
kháchHàng
địa_chỉ
café
商品
```

Allowing Unicode keeps names close to the users' language, but increases requirements for the lexer, normalization, rendering, and security. Another option is allowing only ASCII identifiers while supporting multilingual display names via strings or metadata.

No single choice fits every DSL. Consider the target audience, integration systems, editor tooling, and risk-control capabilities.

### 8.2. Unicode normalization

Some characters can be represented by multiple visually equivalent code point sequences. For example, an accented character can be represented as a precomposed character or a base letter plus a combining mark.

If the DSL compares names by raw code point sequences, two representations might be treated as two different identifiers despite looking virtually identical. Unicode normalization, commonly NFC, helps eliminate this discrepancy.

The policy must be applied consistently at declaration, reference, storage, and name resolution. Do not normalize on one side while leaving the other unnormalized.

### 8.3. Confusable characters

Some characters from different scripts look nearly identical, such as Latin and Cyrillic letters. Attackers or users might accidentally create two identifiers that look alike yet are actually distinct.

For DSLs with permission to execute actions, consider:

- Detecting confusable characters in sensitive names.
- Warning on visually similar names within the same scope.
- Restricting mixing multiple scripts in a single identifier unless needed.
- Displaying code points or warnings in admin tools during investigation.
- Never ignoring inappropriate bidirectional text-control characters in identifiers.

### 8.4. Clear Unicode rules

If supporting Unicode, rely on standardized character properties such as `XID_Start` and `XID_Continue` instead of guessing letter ranges by code blocks. Separately specify how combining marks, connector characters, and normalization are handled.

The DSL documentation must state the level of Unicode support and the Unicode data version used if behavior depends on that version.

## 9. How Does the Lexer Recognize Identifiers?

The lexer reads the source string and creates tokens. A lexer typically recognizes identifiers using start and continue rules, then checks whether the scanned word belongs to the keyword list.

Example workflow:

```text
Source: customer.tier == "GOLD"

Tokens:
IDENTIFIER("customer")
DOT(".")
IDENTIFIER("tier")
EQUAL_EQUAL("==")
STRING("GOLD")
```

A simple lexer can perform:

1. Read the first character.
2. If valid as an identifier start, continue reading valid continuation characters.
3. Obtain the full string.
4. Look up the string in the keyword table.
5. If it is a keyword, emit the keyword token; otherwise, emit an `IDENTIFIER` token.
6. Record source location for use by the parser and diagnostics.

The *longest match* rule is typically applied so the lexer grabs the longest valid token sequence. For instance, `customerName` must be recognized as one identifier, not split into `customer` and `Name` merely because both parts could be names.

### 9.1. Example lexer grammar

Illustrative lexer grammar for ASCII identifiers:

```antlr
IDENTIFIER
    : [a-zA-Z_] [a-zA-Z_0-9]*
    ;

INTEGER
    : [0-9]+
    ;

WS
    : [ \t\r\n]+ -> skip
    ;
```

If there are keywords, order keyword and identifier rules so the token output matches the parser tool in use. Many lexer generators apply rule ordering and match length according to their own rules; read the tool's documentation and test cases like `rule`, `ruleName`, and `Rule`.

For example, if `rule` is a keyword, the lexer must not accidentally tokenize `ruleName` as keyword `rule` plus identifier `Name`. Longest match usually handles this properly.

### 9.2. Separating lexical validation from semantic validation

The lexer checks name shape, but should not shoulder every business rule. Examples:

- `customer_1` may be lexically valid.
- `unknownCustomer` may be lexically valid yet undeclared.
- `order.total` may be valid property-access syntax, though the type of `total` might disallow comparing with a string.
- `deleteAllData` may be a lexically valid function name yet disallowed in a sandbox.

Clear separation of responsibilities produces accurate error messages and keeps the lexer simple.

## 10. Identifiers in the AST and Semantic Analysis

The parser typically creates dedicated AST nodes for identifiers instead of storing loose raw strings.

Example abstract AST structure:

```text
PropertyAccess
├── Identifier("customer")
└── Identifier("tier")
```

The semantic analyzer then resolves the name:

1. Find `customer` in the current scope or provided context.
2. Determine the type of `customer`.
3. Check whether that type has a `tier` property.
4. Determine the type and access permissions of that property.
5. Attach a link from the AST node to the resolved symbol.

After resolution, the node can store a symbol ID or reference to symbol metadata rather than relying solely on the string name. This helps with rename, go-to-definition, diagnostics, and code completion.

### 10.1. Undeclared name errors

Example:

```text
rule "check" {
    when customer.unknownField == "X"
    then allow()
}
```

If `Customer` has no `unknownField` property, the semantic analyzer should report an error on that exact name and may suggest similar properties like `customer.tier` or `customer.status`.

### 10.2. Duplicate name errors

If the DSL forbids duplicate declarations in the same scope:

```text
let amount = 100
let amount = 200
```

then the second declaration must produce an error. The diagnostic should point to the new declaration location and may link to the previous declaration location.

### 10.3. Overload resolution

If a DSL allows multiple functions with the same name but different parameters, the semantic analyzer must pick the right function based on argument count and types. If no candidate fits or multiple candidates tie, report an ambiguity error instead of choosing unpredictably.

## 11. Renaming and Identifier Stability

A name can appear in many places. When renaming a symbol, tools should know which places actually refer to the same symbol.

Example:

```text
let taxRate = 0.08

rule "invoice-total" {
    let tax = invoice.subtotal * taxRate
    return invoice.subtotal + tax
}
```

If the user renames `taxRate`, a rename tool should update the exact declaration and references, without replacing matching character sequences inside comments or string literals.

To do that, a language server or IDE needs symbol resolution and source location info in the AST. Plain text find-and-replace can accidentally alter literals, comments, or another similarly named identifier.

### 11.1. Technical names and stable identifiers

In some systems, identifiers may be renamed over time. If DSL documents are stored long-term or referenced by external systems, consider distinguishing:

- **Display name:** users can change it for readability.
- **DSL identifier:** name used in source code with compatibility rules.
- **Stable ID:** internal name-independent key used to link data or preserve references across renames.

Not every DSL needs three layers. However, for systems with many documents, many users, and long histories, separating stable IDs from display names can reduce migration costs.

### 11.2. Changing identifier rules

Once a DSL has users, changing naming rules can break parsing for legacy documents. For example, a new version allows hyphens or Unicode while the old version did not.

A versioning strategy is needed:

- Keep the parser compatible with the old version during a transition period.
- Provide tooling to find and fix identifiers that are no longer valid.
- Warn before dropping support for old syntax.
- Specify how duplicate names after normalization or case folding are handled.
- Maintain test fixtures for DSL documents from released versions.

## 12. Security and Reliability of Identifiers

Identifiers are parser inputs and are sometimes forwarded to databases, filesystems, APIs, or runtimes. Therefore, safety must also be considered.

### 12.1. Do not interpolate identifiers into external statements arbitrarily

If a DSL lets users pick a table or field name and the application turns it into SQL, do not concatenate the name string directly into the statement without checks. Query parameters usually protect data values, while table/column names often need separate validation because not every identifier position supports bind parameters.

Map DSL identifiers to metadata or a controlled allowlist. If SQL identifier quoting is needed, use the database engine's proper quoting mechanism and still verify that the name is allowed.

### 12.2. Prevent unauthorized symbol access

An identifier can point to a sensitive function or resource. The semantic analyzer and runtime must check permissions, not just whether the name exists.

For example, the DSL allows `readReport` but forbids `deleteAccount` for a read-only role. Permissions should be tied to explicit capabilities or policies, and checked at runtime when needed because permissions can change after validation time.

### 12.3. Limits on length and symbol count

Excessively long names, too many declarations, or deeply nested namespaces can increase parsing and storage costs. A DSL should set reasonable limits for identifier length, symbol count, namespace depth, and document size.

Limits should be generous enough for legitimate needs while preventing unusual inputs from causing uncontrolled resource consumption.

### 12.4. Unicode spoofing and control characters

With Unicode identifiers, beware of homoglyphs, bidirectional text-control characters, and invisible characters. They can make code render differently from actual character order or make two visually identical names resolve to two different symbols.

You can warn, reject certain control characters, or provide a safe-rendering mode in editors and review tools.

## 13. Error Messages and DSL Author Experience

Error messages about identifiers should clearly state:

- Which name caused the error.
- What kind of error it is: lexically invalid, undeclared, duplicate name, out of scope, type mismatch, or insufficient permission.
- Location in the document.
- Related declaration, if any.
- Fix suggestion when reliably determinable.

Example:

```text
rules.dsl:12:18: error E102: Unknown property 'custmer.tier'
Did you mean 'customer.tier'?
```

Suggestions should only be offered when there is a close, unambiguous candidate. Do not auto-fix if multiple plausible options exist.

For editors, diagnostics need exact ranges. If the lexer and parser preserve source spans, the IDE can underline the exact identifier and display info on hover.

## 14. Testing Identifier Rules

A DSL should have dedicated test suites for the lexer, parser, and semantic analyzer.

### 14.1. Lexical tests

| Group | Example input | Expected result |
|---|---|---|
| Lowercase | `customer` | Valid identifier |
| Uppercase | `Customer` | Per DSL case policy |
| Underscore | `_private` | Per grammar |
| Trailing digit | `field2` | Valid under typical grammar |
| Leading digit | `2field` | Invalid under illustrative ASCII grammar |
| Separator character | `customer-name` | Valid if grammar permits or quoted |
| Whitespace | `customer name` | Two tokens or error depending on position |
| Keyword | `rule` | Keyword or identifier per policy |
| Unicode | `kháchHàng` | Per Unicode policy |
| Quoted name | `"Customer tier"` | Per quoted-identifier grammar |

### 14.2. Name-resolution tests

Tests are needed for:

- Declared and undeclared names.
- Names in nested scopes.
- Allowed or disallowed shadowing.
- Namespaces, imports, and aliases.
- Duplicate names after Unicode normalization or case folding.
- Overloads with one candidate, no candidates, or multiple ambiguous candidates.
- Role-based symbol access permissions.

### 14.3. Property-based and fuzz testing

You can generate random identifier strings matching the grammar to verify the lexer does not crash, loop infinitely, or classify tokens inconsistently. For quoted identifiers, test escapes, missing closing delimiters, combining Unicode, and very long inputs.

A useful property is that if a lexer accepts an identifier, serializing and re-parsing it under the normalization policy must produce the exact same symbol name under the DSL's rules.

## 15. Process for Designing Identifiers for a DSL

You can follow these steps:

1. **Identify named elements:** variables, properties, functions, rules, types, namespaces, or resources.
2. **Choose the character set:** ASCII or Unicode; define start and continuation characters.
3. **Define casing:** case-sensitive or normalized during resolution.
4. **Define keywords:** reserved or contextual; decide whether quoted identifiers are supported.
5. **Define name structure:** simple names, qualified names, namespaces, imports, and aliases.
6. **Design scopes:** declaration scope, shadowing, lifetime, and lookup rules.
7. **Define semantic resolution:** existence, type, overload, and access-permission checks.
8. **Normalization and security:** Unicode handling, homoglyphs, length limits, and names used when generating external statements.
9. **Tooling integration:** store source spans and symbol metadata to support completion, rename, hover, and go-to-definition.
10. **Testing and versioning:** test valid/invalid documents and preserve compatibility when changing rules.

Naming rules should be decided early because they directly affect the grammar, documentation, APIs, editors, and stored DSL files.

## 16. Conclusion

Identifiers are lexical elements used to name and refer to symbols in a DSL. Good identifier design specifies valid characters, casing, keywords, quoted identifiers, Unicode, namespaces, and scope. The lexer recognizes the name form; the parser determines syntactic position; the semantic analyzer resolves the name and verifies type, declaration, and access permissions.

Identifiers are also part of the DSL user experience. Clear, consistent names tied to domain concepts make documents readable and maintainable. As a DSL evolves over the long term, pay attention to renaming, version compatibility, Unicode normalization, and security so references remain clear and reliable.
