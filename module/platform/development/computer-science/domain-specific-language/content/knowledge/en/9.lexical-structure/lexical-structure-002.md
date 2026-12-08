# Keywords

In a Domain-Specific Language (DSL), keywords are words or character sequences with special meanings predefined by the language. They are typically used to denote structures, operations, conditions, or core domain concepts. For example, in a hypothetical query DSL, keywords like `select`, `from`, and `where` might specify the data to retrieve, the data source, and the filtering condition.

Keywords are an important part of the **lexicon** and **lexical analysis**. They help authors express programs according to a unified convention, while helping the analyzer recognize statement structure.

However, keywords must be designed carefully. If there are too many keywords, users must memorize many rules and easily encounter naming conflicts. If there are too few keywords or their meanings are unclear, the syntax can become hard to read and hard to parse. A good DSL chooses an adequate set of keywords, uses them consistently, and ties them to clear domain semantics.

## 1. What Is a Keyword?

A keyword is a token in the form of a word or symbol that the language reserves for a syntactic or semantic purpose. When the analyzer encounters a keyword in an appropriate position, it interprets the word according to its defined role.

For example, a DSL describing an order-processing workflow might use hypothetical syntax:

~~~text
workflow processOrder {
  step validateOrder
  step reserveInventory
  step chargePayment
}
~~~

In this example:

- `workflow` opens a workflow declaration.
- `step` introduces a step.
- `processOrder` is a workflow name chosen by the author.
- `validateOrder`, `reserveInventory`, and `chargePayment` are step names.

`workflow` and `step` are keywords because the language predefines their meanings. The remaining names are identifiers chosen by the author to name elements in the model.

A keyword can consist of a word such as `entity`, `contains`, `where`, or a sequence of symbols such as `->`, depending on language design. In many DSLs, symbols like brackets, commas, and operators are also special tokens, though not all of them are called keywords in the narrow sense.

### 1.1. Keywords and identifiers

Keywords and identifiers can look alike because both are typically written with letters. The difference lies in their roles in the language.

| Characteristic | Keyword | Identifier |
| --- | --- | --- |
| Origin | Predefined by the language | Named by the author following naming rules |
| Meaning | Fixed meaning in syntax or semantics | Refers to a declared entity, variable, type, property, or component |
| Renamability | Usually cannot be changed arbitrarily | Can be renamed if references are updated |
| Scope | Usually applies language-wide or in a syntactic context | Can depend on scope, module, or namespace |
| Examples | `entity`, `contains`, `when` | `Customer`, `Order`, `customerId` |

Example:

~~~text
entity Customer {
  field customerId: Integer
  field name: String
}
~~~

In this hypothetical syntax, `entity` and `field` are keywords. `Customer`, `customerId`, `Integer`, and `name` are identifiers or type names declared in the model. Depending on the DSL, some built-in type names may be treated as special names or keywords; that must be specified in the specification.

A useful rule is not to confuse "names that appear frequently in examples" with "keywords". Only words reserved by the language are keywords. Domain names like `Customer` or `Order` may appear very frequently yet still remain identifiers.

### 1.2. Keywords and built-in names

A DSL may provide built-in function names, data types, or constants such as `String`, `Integer`, `sum`, `count`, `true`, `false`, and `null`. Not all of these names are necessarily keywords.

For example, `sum(total)` might be a built-in function call. In that case, `sum` is looked up as a function name in the symbol environment. Conversely, if the grammar specifies `sum` as a special syntactic element appearing only after `calculate`, it can be treated as a keyword.

Making this distinction helps when designing extensibility. Built-in function names can be replaced or extended through libraries; keywords are typically part of the grammar and harder to change because they affect how programs are parsed.

## 2. The Role of Keywords in Lexical Analysis

Before the parser builds the program structure, DSL text is usually converted into a stream of tokens. The lexical analyzer (lexer or scanner) reads characters and recognizes meaningful units such as keywords, identifiers, numbers, strings, operators, and delimiters.

For example, given the statement:

~~~text
select customerId from Customer where active == true
~~~

The lexer might produce an abstract token sequence:

| Text | Token kind |
| --- | --- |
| `select` | Keyword `SELECT` |
| `customerId` | Identifier |
| `from` | Keyword `FROM` |
| `Customer` | Identifier |
| `where` | Keyword `WHERE` |
| `active` | Identifier |
| `==` | Comparison operator |
| `true` | Boolean literal or literal keyword |

The parser receives the token stream and checks whether they form a valid structure according to the grammar. Afterward, semantic analysis can determine whether `customerId` is a property of `Customer`, whether `active` has a boolean type, and whether the comparison is valid.

Simple processing flow:

~~~text
DSL text
    |
    v
Lexer / Scanner
    |
    v
Token stream
    |
    v
Parser
    |
    v
Syntax tree / AST
    |
    v
Semantic checking
    |
    v
Executable model or program
~~~

### 2.1. Recognizing keywords

A common approach is for the lexer to read a character sequence under identifier rules first, and then look up that string in the keyword set.

For example, if the lexer reads the string `workflow`:

- If `workflow` is in the keyword table, emit token `WORKFLOW`.
- Otherwise, emit token `IDENTIFIER` with value `workflow`.

This lets the lexer recognize keywords without writing a separate character-by-character rule for every word. The parser works with token kinds, while the name information can be retained for error reporting or AST construction.

Another approach is for the grammar to allow keywords in specific rules and have the parser handle them directly. However, for a DSL with many keywords, explicit token classification usually makes the specification and error messages easier to understand.

### 2.2. Longest-match rule

If a DSL has operators or keywords sharing prefixes, the lexer usually needs to apply the longest-match (maximal munch) rule: select the longest valid token at the current position.

For example, if there are operators `=`, `==`, and `=>`, the sequence `==` needs to be recognized as a single equality-comparison token, not two `=` tokens. Similarly, if the language has `end` and `endIf`, the lexer needs to determine token boundaries using identifier and grammar rules, avoiding arbitrary string splitting.

For word-like keywords, recognition usually relies on identifier boundaries. If `if` is a keyword, `ifEnabled` should still be recognized as a single identifier, not an `IF` token followed by `IDENTIFIER` `Enabled`.

### 2.3. Keywords alone do not guarantee a valid statement

The lexer only determines token kinds. A statement can contain valid keywords yet still be syntactically or semantically invalid.

Example:

~~~text
select from where
~~~

The words `select`, `from`, and `where` may all be valid keywords, but the statement lacks required identifiers and conditions. The parser must report a syntax error.

Another example:

~~~text
select unknownField from Customer
~~~

The statement may conform to the grammar, but `unknownField` does not exist in the `Customer` model. This is a semantic or reference-checking error, not a keyword-recognition error.

## 3. Categories of Keywords

Not every DSL classifies keywords the same way. Some distinguish reserved keywords, contextual keywords, and literals. These groups help control naming capabilities and syntax evolution.

### 3.1. Reserved keywords

A reserved keyword is a word that is not allowed as an ordinary identifier anywhere the grammar permits an identifier.

For example, if `entity` is a reserved keyword, the following snippet is invalid:

~~~text
entity entity {
  field id: Integer
}
~~~

The second entity name collides with the keyword. The author must choose another name, such as `EntityRecord`.

Advantages of reserved keywords:

- Easy for the lexer and parser to recognize.
- Grammar is usually clear and less ambiguous.
- Easy for readers to distinguish language constructs from user-defined names.

Disadvantages:

- Shrinks the naming space.
- A word might become a new keyword in a later version and break old identifiers.
- Users may have to rename familiar domain concepts.

For example, if a DSL initially allows declaring an entity named `Order` and later adds `order` as a keyword, case-sensitivity policy and compatibility with legacy models must be considered.

### 3.2. Contextual keywords

A contextual keyword is treated as a keyword only in a specific position or construct. Elsewhere, the same character sequence can be used as an identifier.

For example, in a hypothetical DSL:

~~~text
entity Order {
  field status: String
}

query orders {
  where status == "PAID"
}
~~~

`where` can be a keyword when appearing inside a query construct, yet be allowed as a property name or identifier in another context if clearly specified by the grammar.

Contextual keywords reduce the number of reserved names and help evolve the DSL with minimal impact on existing identifiers. However, the parser becomes more complex because token meaning depends on position.

Do not turn every keyword into a contextual one arbitrarily. If too many words can act as both keywords and identifiers, readers struggle to predict how code is parsed and error messages can be hard to explain.

### 3.3. Literal keywords

Certain special values such as booleans or null are often represented as literals:

~~~text
active = true
deleted = false
description = null
~~~

`true`, `false`, and `null` may be emitted by the lexer as distinct literal tokens, or treated as special keywords in the grammar. Whichever technical classification is chosen, the language must clearly specify:

- Is it case-sensitive?
- Can the literal be used as an identifier?
- Is a null value different from an undeclared field?
- Which data types do the literals convert to?

For example, `null` usually indicates the absence of a value, whereas omitting a field in configuration might mean "use default". These two cases should not be conflated if the DSL's semantics distinguish them.

### 3.4. Structural and domain keywords

Keywords can be grouped by design role:

- **Structural keywords:** define blocks, declarations, scopes, or control flow, such as `entity`, `workflow`, `if`, `else`, `end`.
- **Action keywords:** specify operations, such as `create`, `update`, `delete`, `select`.
- **Relation keywords:** describe links or dependencies, such as `hasMany`, `belongsTo`, `dependsOn`.
- **Constraint keywords:** describe conditions, such as `required`, `unique`, `when`, `assert`.
- **Literal keywords:** represent special values like `true`, `false`, and `null`.

This is a purpose-based grouping for design and documentation, not a mandatory taxonomy for every compiler.

## 4. Keywords in a DSL Grammar

Keywords are part of the grammar. The grammar specifies how tokens combine into statements, declarations, or expressions.

For example, a simple grammar for an entity declaration might be written in EBNF:

~~~text
EntityDeclaration = "entity", Identifier, "{",
                    { FieldDeclaration },
                    "}" ;

FieldDeclaration  = "field", Identifier, ":", TypeName ;
~~~

According to this grammar:

- `entity` must appear at the start of an entity declaration.
- It is followed by an `Identifier`.
- Curly braces open and close the declaration scope.
- Inside there can be zero or more `FieldDeclaration` items.
- Each `FieldDeclaration` begins with `field`, followed by a name and a type.

A valid declaration:

~~~text
entity Customer {
  field id: Integer
  field name: String
}
~~~

An invalid declaration:

~~~text
entity {
  field id Integer
}
~~~

The second example omits the entity name and the colon between the field name and type. The keywords `entity` and `field` are still recognized, but the token stream fails to satisfy the grammar.

### 4.1. Keywords determine structure

Keywords such as `entity`, `field`, `relation`, and `constraint` help the parser identify what kind of declaration it is reading.

~~~text
entity Customer {
  field id: Integer
}

relation places {
  from Customer
  to Order
}

constraint CustomerMustHaveName {
  require Customer.name != ""
}
~~~

The opening keyword of each block helps readers quickly grasp the purpose of a DSL snippet. When designing, choose consistent wording and avoid using the same keyword for multiple unrelated constructs.

### 4.2. Keywords in expressions

A DSL may have keywords for logical operators or conditions:

~~~text
query activeCustomers {
  from Customer
  where active == true and country == "VN"
}
~~~

In the example, `where` introduces the filtering condition; `and` combines two conditions. If the DSL supports `or` and `not`, their precedence and associativity must be specified.

For example, the expression:

~~~text
where active == true or country == "VN" and verified == true
~~~

can be interpreted in two ways without explicit precedence rules. A typical grammar gives `and` higher precedence than `or`, or requires parentheses to avoid ambiguity:

~~~text
where (active == true or country == "VN")
  and verified == true
~~~

Logical keywords are not just readable names; they need exact semantics in expressions.

## 5. Naming Rules and Case Sensitivity

A DSL must specify how keywords and identifiers are recognized so authors do not encounter surprises.

### 5.1. Is it case-sensitive?

Some languages are case-sensitive; others are case-insensitive.

If the DSL is case-sensitive, `entity` and `Entity` are two different strings. Then, if only `entity` is a keyword, `Entity` can be treated as an identifier.

If the DSL is case-insensitive, `entity`, `Entity`, and `ENTITY` can all be treated as the same keyword. The lexer must normalize comparison, while possibly preserving the original spelling for display.

Example:

| Spelling | Case-sensitive DSL | Case-insensitive DSL |
| --- | --- | --- |
| `entity` | Keyword | Keyword |
| `Entity` | Can be an identifier | Keyword |
| `ENTITY` | Can be an identifier | Keyword |
| `myEntity` | Identifier | Identifier |

No single choice fits every DSL. Choose based on user habits, host-language conventions, and compatibility goals. Most importantly, document it clearly and apply it consistently.

### 5.2. Identifier naming rules

If identifiers share the same letter forms as keywords, rules are needed to avoid conflicts. For example:

- Start with a letter or underscore.
- Subsequent characters can include letters, digits, and underscores.
- Must not collide with reserved keywords.
- Must not contain whitespace or syntactic delimiter characters.
- Have clear rules for Unicode if non-Latin names are permitted.

Valid identifiers under a simple convention:

~~~text
Customer
customerId
_orderStatus
OrderLine2
~~~

Invalid identifiers under the same convention:

~~~text
2Customer
customer id
where
~~~

These rules are just examples. The DSL specification must state exactly which characters are permitted and how duplicate names are handled.

### 5.3. Unicode and name normalization

If a DSL allows Unicode identifiers, two strings can look identical yet be encoded with different code point sequences. This can cause confusion when searching, comparing, or checking for duplicate names.

You can specify Unicode normalization, restrict the character set, or recommend a naming convention. For DSLs used in multilingual systems, consider readability, editor tooling, and homoglyph risks that cause confusion.

Do not silently alter user-entered names if normalization could merge two distinct identifiers into one. Normalization rules must be decided upfront and applied consistently during both declaration and lookup.

## 6. When a Keyword Needs to Be Used as an Identifier

A domain concept may collide with a keyword. For example, a system may have an entity named `Order`, `Group`, `User`, or properties named `type`, `value`. If those names are reserved, users need an alternative representation.

### 6.1. Renaming the identifier

The simplest approach is choosing a different name:

~~~text
entity OrderRecord {
  field orderType: String
}
~~~

This is easy to read, though it sometimes alters business terminology. If the official domain name is `Order`, forcing users to call it `OrderRecord` can create an unnecessary gap between the model and the business.

### 6.2. Using escaped or quoted names

Some DSLs allow enclosing special names in quotes or escape markers:

~~~text
entity `order` {
  field `type`: String
}
~~~

Or:

~~~text
entity "order" {
  field "type": String
}
~~~

This illustrative syntax distinguishes a keyword from an identifier with the same text. However, you must clearly specify which quotes are supported, how to escape characters inside the name, and how the name is represented in the AST, error messages, or generated code.

Quotes can also signify string literals. Therefore, do not use the exact same syntax for identifier names and string values unless the grammar provides an unambiguous way to tell them apart.

### 6.3. Using contextual keywords

If a word only needs special meaning in one position, a contextual keyword can avoid forbidding that word everywhere.

For example, `where` is only treated as a keyword in a query declaration, while in a valid field-name position it can be used as an identifier if the grammar causes no ambiguity.

This approach must be weighed against readability and parser complexity. If the rules become too unpredictable, escaped identifiers may be a clearer solution.

## 7. Designing a Keyword Set for a DSL

The keyword set should reflect the domain model and the main tasks of the language. Do not start by gathering lots of English words and turning them into keywords.

### 7.1. Start from core constructs

Identify the constructs users need to express frequently:

- Concept declarations: `entity`, `type`, `field`.
- Relation declarations: `relation`, `has`, `belongsTo`.
- Queries: `select`, `from`, `where`, `groupBy`.
- Constraints: `require`, `unique`, `optional`.
- Control flow: `if`, `else`, `for`, `while`.
- Workflows: `workflow`, `step`, `dependsOn`.
- Values and states: `true`, `false`, `null`, `enabled`.

Not every DSL needs every group. A DSL solely describing schemas may not need control-flow keywords; a query DSL may not need `workflow` or `step`.

### 7.2. Prefer consistent terminology

If you use `entity` for a domain concept, avoid using `object` for the same meaning elsewhere unless there is a semantic difference. Likewise, if you use `field` to describe properties, consider sticking with it instead of alternating between `field`, `property`, and `attribute` without reason.

A consistent keyword set helps:

- Users learn and remember more easily.
- Documentation avoids explaining synonymous terms.
- Parsers and tooling stay easier to maintain.
- Extensions avoid introducing multiple ways to express the same meaning.

### 7.3. Limit the number of keywords

Every new keyword reduces the naming space and can conflict with legacy configurations. Add a keyword only when it expresses a truly necessary construct or semantic meaning.

If a capability can be expressed clearly via a function name, type name, or library, there is no need to add another keyword to the grammar.

For example, `sum` can be a built-in function instead of a keyword. The designer can then extend the library with `avg`, `min`, and `max` without modifying the grammar for each function.

### 7.4. Avoid overly generic or vague keywords

Words like `do`, `run`, `process`, or `handle` can have broad meanings. If used as keywords, explain precisely what they execute or introduce.

Keyword names should reflect their role in the DSL. For instance, `dependsOn` describes a dependency relationship more clearly than `after` if the language models a dependency graph rather than mere textual order.

### 7.5. Choose keywords aligned with the domain context

DSL keywords should stay close to the users' domain vocabulary. A library-management DSL might use `borrow`, `return`, and `reservation`; a data-analytics DSL might use `dataset`, `filter`, `groupBy`, and `aggregate`.

Even so, do not place business-domain nouns into the keyword set just because they are important. Names like `Book`, `Reader`, `Customer`, or `Product` are usually identifiers declared by a specific model. Keywords should be reserved for general language constructs.

## 8. Extending Keywords and Version Compatibility

As a DSL evolves, the team may need to add keywords. This is a change that affects syntax and compatibility.

Suppose version 1 allows an identifier named `group`. In version 2, the team wants to add a `group` keyword to express data grouping. Legacy configurations might contain:

~~~text
entity group {
  field id: Integer
}
~~~

If `group` becomes a reserved keyword, legacy configurations may no longer parse. Therefore, a keyword management policy is needed.

### 8.1. Compatibility strategies

| Strategy | Approach | Advantages | Trade-offs |
| --- | --- | --- | --- |
| Contextual keyword | Treat the word as a keyword only in specific grammar positions | Minimizes breaking old identifiers | More complex parser and grammar |
| Escape identifier | Allow quoting names that match keywords | Users keep exact domain names | Syntax and escape rules require documentation |
| Grammar versioning | Select the keyword set by file version | Preserves old behavior exactly | Must maintain multiple versions |
| Aliases or alternatives | Provide a new keyword while still supporting the old way | Gradual migration | May prolong support burden |
| Warn before reserving | Warn first, then forbid in a major release | Gives users time to update | Requires release process and notices |

No single strategy fits all DSLs. For configurations stored long-term or exchanged across systems, versioning and migration tools are often critical.

### 8.2. Do not silently change keyword meanings

If a keyword currently means A and a new version wants to use it for meaning B, this change can make the same configuration behave differently.

For example, `optional` might initially mean a field can be absent, and later be changed to "allows null". These two concepts are not always equivalent. An omitted field and a field supplied with `null` may have different behavior.

If semantics must change, consider a new keyword, a new grammar version, or explicit migration rules.

### 8.3. Published keyword list

The DSL specification should provide a list of keywords, describing their meaning, scope of use, and version status.

A simple table:

| Keyword | Role | Context | Version |
| --- | --- | --- | --- |
| `entity` | Starts an entity declaration | Top level | 1 |
| `field` | Declares a property | Inside `entity` | 1 |
| `relation` | Declares a relation | Top level | 1 |
| `where` | Introduces a filter condition | Inside `query` | 1 |
| `groupBy` | Declares grouping fields | Inside `query` | 1 |
| `constraint` | Starts a constraint | Top level | 1 |

This list helps users know which names are reserved, lets editors highlight accurately, and helps the development team assess impact when adding new keywords.

## 9. Keyword-Related Error Messages

Good error messages help users distinguish keyword errors, syntax errors, and identifier errors.

For example, if the DSL encounters an unsupported keyword:

~~~text
entity Customer {
  field name: String
  mandatory field id: Integer
}
~~~

If `mandatory` is not a valid keyword in that position, the parser can report:

~~~text
Syntax error at line 3, column 3:
Unexpected keyword 'mandatory'.
Expected: 'field'.
~~~

If a user uses a reserved keyword as a name:

~~~text
entity where {
  field id: Integer
}
~~~

The message can be:

~~~text
Invalid identifier 'where':
the name is reserved by the DSL.
Use a different name or quote the identifier.
~~~

Messages should indicate:

- Error location.
- Encountered token or name.
- Expected tokens or constructs.
- Reason the name was rejected.
- Applicable fix.

Do not simply emit a generic "Invalid syntax" if the lexer or parser has enough information to explain the specific error.

## 10. Keywords in Editors and Developer Experience

A well-designed keyword set also helps tools support DSL authors.

### 10.1. Syntax highlighting

Editors can color keywords differently from identifiers, literals, and strings. This helps users recognize program structure faster.

For example, in the snippet:

~~~text
entity Customer {
  field name: String
  field active: Boolean
}
~~~

The editor can highlight `entity` and `field` as keywords; `Customer`, `name`, and `active` as identifiers; `String` and `Boolean` as data types; and braces as structure.

Color only assists reading. Highlighting should rely on an appropriate parser or lexer, not simple string search, because keywords can appear inside comments or string literals.

### 10.2. Auto-completion

Editors can suggest valid keywords based on cursor position. After `entity`, the tool can suggest an identifier name; inside an entity, after `field`, it can suggest property names and types.

Context-aware suggestions prevent users from having to memorize the entire grammar. To achieve this, the tool needs to understand parse state or use the Language Server Protocol (LSP) if the DSL has a suitable editor ecosystem.

### 10.3. Documentation and hover help

Each keyword should have a short description, valid examples, allowed context, and links to detailed explanations. When a user hovers over a keyword, the editor can display the corresponding documentation.

If a keyword has been marked deprecated, the editor can display a warning and suggest a replacement keyword.

## 11. Comprehensive Example: Designing Keywords for a Domain-Modeling DSL

Suppose we are building a DSL to describe entities, fields, relations, and constraints. An initial keyword set might include:

| Group | Proposed keywords | Purpose |
| --- | --- | --- |
| Declaration | `entity`, `field` | Describe entities and properties |
| Relation | `relation`, `from`, `to` | Link entities |
| Constraint | `constraint`, `require`, `unique` | Describe validity conditions |
| Query | `query`, `where`, `select` | Select and filter data |
| Logic | `and`, `or`, `not` | Combine conditions |
| Literal | `true`, `false`, `null` | Represent special values |

An example model:

~~~text
entity Customer {
  field id: Integer
  field name: String
  field active: Boolean
}

entity Order {
  field id: Integer
  field status: String
}

relation places {
  from Customer [1]
  to Order [0..*]
}

constraint ActiveCustomerRequired {
  require Customer.active == true
}
~~~

In this example:

- `entity` opens an entity declaration.
- `field` declares a property.
- `relation` opens a relation.
- `from` and `to` specify the two ends of the relation.
- `constraint` opens a constraint.
- `require` introduces a condition that must be satisfied.
- `true` is a boolean literal.

The names `Customer`, `Order`, `places`, `id`, `name`, `active`, and `status` are declared identifiers. `Integer`, `String`, and `Boolean` may be built-in type names. If the DSL treats built-in types as keywords, state so in the specification; alternatively, they can be handled as names in a type registry.

The chosen keywords reflect the core constructs of the domain. When expansion is needed, the team can add syntax for enums, inheritance, optional properties, or queries, while evaluating conflicts with existing identifiers and version compatibility.

## 12. Common Mistakes When Designing Keywords

**Reserving too many words.** Turning every function name, data type, and business term into a keyword shrinks the naming space. Reserve keywords only for constructs or syntactic semantics that genuinely need them.

**Failing to distinguish keywords from identifiers.** When documentation calls every important word a keyword, users do not know which names can be changed or extended. Publish a clear list of keywords and built-in names.

**Inconsistent naming.** Using multiple near-synonyms for the same construct makes the grammar harder to learn. Pick one primary term and use it consistently.

**Not defining case sensitivity.** Users might write `Entity` in one file and `entity` in another and get different results. The specification must explicitly define the comparison policy.

**No way to escape keywords.** A valid domain name might collide with a keyword. If the DSL reserves names broadly, provide a clear alternative naming syntax.

**Adding keywords without considering compatibility.** Old identifier names can become new keywords and render legacy configurations invalid. Assess stored data and provide a migration path.

**Relying on syntax highlighting to determine syntax.** Editor coloring is not proof that a statement is valid. The lexer and parser determine tokens and structure according to the specification.

**Leaving keyword meanings vague.** Words like `run` or `process` must be precisely defined regarding inputs, outputs, errors, and side effects. Otherwise, users cannot easily predict behavior.

## 13. Conclusion

Keywords are words or symbols reserved by a DSL for defined syntactic or semantic roles. They help recognize constructs, operations, and domain rules while supporting the lexer, parser, and editor tooling. Keywords must be distinguished from identifiers, built-in function names, and literals so users clearly understand naming rules.

When designing keywords, start from the DSL's core constructs, choose consistent terminology, keep the keyword count small, and explicitly define case sensitivity, identifier escaping, contextual scope, and versioning. When adding keywords, review potential conflicts with existing names and provide appropriate error messages, documentation, and migration tools.

A good keyword set does not need to be large. It needs to be expressive enough for users to state domain tasks clearly, stable enough for configurations to be maintained across versions, and consistent enough for both the parser and human readers to arrive at the same meaning.
