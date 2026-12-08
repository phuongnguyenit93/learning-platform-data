# Invalid-Name Diagnostics in a DSL

In a Domain-Specific Language (DSL), users typically name variables, rules, data types, functions, fields, modules, or domain resources. When a name appears in a program, the system must determine which object that name refers to. This process is called **name resolution**.

A name can be lexically valid yet still invalid in its usage context. For example, the name may be undeclared, outside the visible scope, duplicated by another declaration, referencing the wrong kind of object, or ambiguous because multiple objects match. Some names are already invalid at the lexical analysis stage, such as containing disallowed characters or violating naming rules.

**Invalid-name diagnostics** are the mechanism for detecting, classifying, and explaining those issues to users. Good diagnostics help authors know which name has a problem, where the error occurs, why the name is rejected, and how it can be fixed. Diagnostics must also help the compiler continue analyzing independent parts so multiple helpful errors can be reported in a single run.

## 1. Names and Name Resolution in a DSL

### 1.1. What Is a Name?

A **name** is a symbol used to reference a declaration or component in a model. Depending on the DSL, a name can represent:

- A variable or constant.
- A data type or type alias.
- A function, operator, or transformer.
- A rule, workflow, or action.
- A property of a domain object.
- A module, namespace, or package.
- A table, data field, or data source.
- A generic parameter or function parameter.

For example:

~~~text
let orderTotal = order.total

rule WeekendDiscount {
    when customer.tier is GOLD
    then applyDiscount(orderTotal)
}
~~~

In this example, `orderTotal`, `order`, `total`, `WeekendDiscount`, `customer`, `tier`, and `applyDiscount` are all names that must be interpreted according to the DSL's declaration and scoping rules.

### 1.2. What Is Name Resolution?

Name resolution is the process of finding the object that a name references. The resolver typically uses:

- The name text and identifier structure.
- The current scope.
- Declarations effective in that scope.
- Imported namespaces or modules.
- The object kind required by the context.
- Name shadowing and lookup precedence rules.

For example, in the expression:

~~~text
customer.address.city
~~~

the system may need to resolve `customer` first, determine its type, locate the `address` property on that type, and finally look up `city` on the type of `address`.

If a segment is not found at any step, the system must pinpoint the exact failing segment. A generic message like "could not resolve expression" will not be sufficiently helpful.

### 1.3. Name Validity Depends on Context

A name may be valid in one position yet invalid in another.

For example:

~~~text
type Customer

let customer: Customer
~~~

`Customer` is valid in a position requiring a type. However, if a DSL has function-call syntax and the user writes:

~~~text
Customer()
~~~

finding the type `Customer` is not enough to conclude the call is valid. The context may require a callable function or constructor.

Therefore, name diagnostics need to distinguish "name not found" from "name found, but not the required object kind".

## 2. Categories of Name-Related Errors

Invalid names can be detected across multiple phases. Clear classification helps the system deliver accurate messages and avoid lumping every case into one generic error.

| Error Category | Meaning | Example |
|---|---|---|
| Lexical error | Character sequence does not form a valid identifier | `customer-name` in a DSL disallowing hyphens |
| Undeclared name | No matching declaration in lookup scopes | Using `customerTier` before declaring it |
| Duplicate name | Multiple conflicting declarations in the same scope | Declaring two variables with the same name in a block |
| Ambiguous name | Multiple declarations match a single reference equally well | Two imported modules both provide `format` |
| Inaccessible name | Declaration exists but is not visible in current context | Calling a `private` component from another module |
| Wrong namespace | Name written with an invalid namespace path | `finance.tax.rate` when module `finance` has no `tax` |
| Wrong object kind | Name exists but is not the kind required by that position | Using a variable as a data type |
| Wrong signature | Function name exists but no overload matches | Calling `round` with an invalid argument count |
| Reserved name | Name conflicts with a keyword or disallowed system name | Declaring a variable named `when` |
| Normalization or character error | Name has Unicode representations or confusing characters | Two identifiers look identical yet differ after normalization |

Not every DSL has all of these categories. A small language may need only lexical, undeclared, and duplicate-declaration errors. A DSL with modules, plugins, and a rich type system typically needs more diagnostic categories.

## 3. Identifier Errors at the Lexical Stage

### 3.1. Identifier Rules

Before resolution, the lexer must determine whether a character sequence is a valid identifier. A simple rule might be:

~~~text
identifier = letter, { letter | digit | "_" } ;
~~~

With this rule, a name starts with a letter and subsequent characters can be letters, digits, or underscores.

Valid examples:

~~~text
customer
customer2
order_total
DiscountPolicy
~~~

Invalid examples under the rule above:

~~~text
2customer
order-total
customer name
~~~

Error messages should explain the violated rule, such as "Identifier cannot start with a digit", rather than simply reporting "invalid token".

### 3.2. Special Characters and Separators

A DSL may allow certain special characters in names, such as hyphens or dots. However, if dots are also used for property access or namespace separation, the lexer and parser must have clear disambiguation rules.

For example:

~~~text
customer.address
~~~

This could be a hierarchical identifier name or a property access `address` on object `customer`. Diagnostics must be based on defined syntactic structure rather than guessing intent solely from character strings.

### 3.3. Reserved Keywords

Some words are reserved for syntax:

~~~text
rule
when
then
type
function
import
~~~

If a user declares:

~~~text
let when = 10
~~~

the parser may reject it because `when` is a keyword. The diagnostic should name the keyword and may suggest an alternative name like `whenValue` if appropriate.

A DSL may use contextual keywords, meaning a word is a keyword only in specific positions. In that case, error messages must reflect the exact context rather than claiming the word is always forbidden.

### 3.4. Unicode and Look-Alike Characters

If the DSL supports Unicode in identifiers, specify:

- Which Unicode character classes are permitted.
- Whether identifiers are case-sensitive.
- Which normalization form strings undergo.
- How combining characters are handled.
- Whether invisible characters or control characters are accepted.

Two names may look identical on screen while having different code-point sequences. For example, an accented letter can be represented as a precomposed code point or a base letter plus a combining mark. Without normalization rules, users may struggle to understand why two names do not match.

**Homoglyphs** from different scripts can also create names resembling standard names. For DSLs with access to sensitive data or critical actions, the system should warn about or restrict easily confused names.

### 3.5. Diagnostics at the Lexer Stage

The lexer usually has the exact source location for an erroneous token. A diagnostic should include:

- A stable error code, such as `LEX_INVALID_IDENTIFIER`.
- Start and end positions of the offending text.
- The identifier text read so far, if available.
- The relevant identifier rule.
- A fix suggestion when reliably determinable.

If the lexer can recover, it should skip the erroneous token or emit a controlled error token so the parser can continue processing the rest of the input.

## 4. Undeclared Names

### 4.1. Concept

An **unresolved name** (or **undefined name**) occurs when the system finds no matching declaration in any permitted lookup scope.

For example:

~~~text
let total = order.amount
let tax = taxRate * total
~~~

If `taxRate` has not been declared, the system must report that this name is undefined.

### 4.2. Distinguishing Undeclared from Inaccessible

Two cases are frequently confused:

- Undeclared: there is no matching object in the declarations known to the system.
- Inaccessible: a matching object exists, yet visibility rules forbid using it here.

For example, if `finance.taxRate` exists yet is `private`, accessing it from the sales module should be diagnosed as an access permission error rather than a non-existent name. This distinction helps users know whether to add a declaration or adjust access scope.

### 4.3. Undeclared Names Due to Typos

A common mistake:

~~~text
let discount = customer.discoutRate
~~~

In the schema, the property might be `discountRate`. The system can suggest a similarly spelled name:

~~~text
Property "discoutRate" not found on type Customer.
Did you mean "discountRate"?
~~~

Suggestions should appear only when there is a sufficiently close candidate fitting the context. If multiple comparable candidates exist, list several options instead of picking one automatically.

### 4.4. Scope-Based Lookup

When searching for a name, the system usually checks the current scope and then walks up to parent scopes or imported namespaces.

~~~text
module sales {
    let taxRate = 0.08

    function calculate(order) {
        return order.total * taxRate
    }
}
~~~

Inside `calculate`, `taxRate` is found in the module scope if DSL rules allow referencing module variables from inside functions.

If the name is not found in any valid scope, the diagnostic should describe the relevant lookup context, such as "Could not find `taxRate` in function or module `sales`".

## 5. Duplicate Declarations

### 5.1. Duplicates Within the Same Scope

A **duplicate declaration** occurs when a single scope contains multiple declarations with the same name where DSL rules forbid it.

~~~text
let discountRate = 0.10
let discountRate = 0.15
~~~

A helpful diagnostic should point to both the new declaration and the prior declaration:

~~~text
Name "discountRate" is already declared in this scope.
First declaration: line 1.
Duplicate declaration: line 2.
~~~

The location of the first declaration helps users find the conflict and decide whether to rename or update the existing declaration.

### 5.2. Duplicates Across Name Kinds

A DSL may allow or forbid a variable and a function having the same name. The namespaces of each declaration kind must be defined.

For example, if types, functions, and variables reside in separate namespaces, identical names may not collide. If they share a single namespace, the system must report an error or provide clear resolution rules.

Results must not depend on the order in which the parser encounters declarations.

### 5.3. Colliding Names Across Modules and Imports

Two modules may both export the same name:

~~~text
import sales.format
import finance.format

let result = format(value)
~~~

If both functions are brought into the same namespace without aliases, the call `format` can be ambiguous. Users can resolve this with qualified names:

~~~text
sales.format(value)
finance.format(value)
~~~

Or declare aliases:

~~~text
import sales.format as formatSales
import finance.format as formatMoney
~~~

The diagnostic should indicate which declarations conflict and offer ways to disambiguate them.

### 5.4. Whether to Allow Name Shadowing

Some languages allow an inner declaration to shadow an outer declaration:

~~~text
let rate = 0.05

function calculate() {
    let rate = 0.10
    return rate
}
~~~

Inside the function, `rate` refers to the local variable. This is shadowing, not necessarily an error.

The DSL must specify whether shadowing is allowed, whether warnings are needed, and how users can access outer-scope names. If shadowing is forbidden, the diagnostic should state clearly which declaration is being shadowed and why.

## 6. Ambiguous Names

### 6.1. When Is a Name Ambiguous?

An **ambiguous name** occurs when two or more declarations match a single reference equally well and resolution rules cannot pick one uniquely.

For example:

~~~text
import sales.discount
import loyalty.discount

apply discount to order
~~~

If both modules provide an object named `discount` and the DSL lacks a precedence rule, this reference is ambiguous.

### 6.2. Difference from Duplicate Declarations

A duplicate declaration is a conflict at the definition site. An ambiguous name is a conflict at the usage site because multiple candidates match equally.

A program can contain multiple declarations with the same name in different namespaces and still be completely valid. The error occurs only when the user references one with a short name insufficient to identify the object.

### 6.3. Diagnostics Should List Candidates

For example:

~~~text
Reference "discount" could not be uniquely resolved.
Candidates:
  - sales.discount
  - loyalty.discount
Use a qualified name or import one name with an alias.
~~~

Limit the list if there are too many candidates and sort by relevance. However, never omit candidates that could alter the outcome.

### 6.4. Do Not Resolve Ambiguity by Arbitrary Order

Selecting the first candidate by import order or directory scan order makes results unpredictable. An unrelated change in configuration could cause the program to call a different function.

If the DSL has precedence rules, such as local before imported, those rules must be publicly specified and deterministic. When multiple candidates still remain at the same priority level, the system should report an error.

## 7. Existing but Inaccessible Names

### 7.1. Access Scope

A declaration may exist yet be usable only within a restricted scope:

- `private`: only within the owning component.
- `internal`: within a module or package.
- `public`: accessible externally per contract.

These are illustrative levels; a DSL may use different keywords or have only a subset of levels.

For example:

~~~text
module finance {
    private function internalTaxRule(amount) {
        ...
    }
}

module sales {
    let tax = finance.internalTaxRule(order.total)
}
~~~

If `internalTaxRule` is private, the reference from module `sales` is invalid.

### 7.2. Access-Permission Diagnostics

The message should state:

- That the name was found.
- The declaration location.
- The current access level.
- The scope attempting the access.
- A valid fix if one exists.

For example: "`finance.internalTaxRule` is declared `private` in module `finance` and cannot be called from module `sales`. Use the public API provided by module `finance`."

### 7.3. Avoiding Exposure of Sensitive Information

In multi-user or multi-module environments with separate permissions, revealing the names of inaccessible declarations can also leak internal structure.

Diagnostic policies must balance debuggability and security. A generic message may be shown to users lacking permission to inspect metadata, while administrative tooling receives fuller details.

## 8. Wrong Object Kind

### 8.1. Namespaces by Name Kind

A DSL can have separate namespaces for:

- Data types.
- Values and variables.
- Functions.
- Modules.
- Properties.

For example:

~~~text
type Customer
let customer: Customer
~~~

If the user writes:

~~~text
let another: customer
~~~

then `customer` is a variable, not a type. The system found the name, yet it has the wrong object kind for a type declaration position.

### 8.2. Using a Variable as a Function

~~~text
let taxRate = 0.10
taxRate(order.total)
~~~

The name `taxRate` exists, yet it is not a callable function. The diagnostic should state: "`taxRate` is a value of type `Decimal`, not a function. Did you mean to call `calculateTax`?"

### 8.3. Using a Function as a Value

A DSL may require calling a function before using its result:

~~~text
let total = calculateTax
~~~

If the DSL does not support first-class functions, a function name cannot be used as a value. If supported, the system needs to determine the function type and how parameters are passed.

### 8.4. Distinguishing Wrong Kind from Wrong Signature

If a name is not a function, that is a wrong-object-kind error. If the name is a function yet no overload accepts the passed arguments, that is a signature resolution error.

These two errors should have distinct codes and messages because their fixes differ.

## 9. Qualified Names and Invalid Namespaces

### 9.1. Simple Names and Qualified Names

Simple name:

~~~text
taxRate
~~~

Qualified name:

~~~text
finance.taxRate
~~~

Qualified names prevent conflicts and clarify origin. However, every segment in the path must resolve within its corresponding namespace.

### 9.2. First Segment Does Not Exist

~~~text
finanace.taxRate
~~~

If the right module is `finance`, the error lies at the first segment `finanace`. The diagnostic can suggest:

~~~text
Namespace "finanace" not found.
Did you mean "finance"?
~~~

### 9.3. Namespace Exists but Next Segment Is Missing

~~~text
finance.tax
~~~

If the `finance` namespace does not export `tax`, the system should indicate that `tax` does not exist inside `finance`, instead of reporting the entire path as invalid.

### 9.4. Property Access and Namespaces

A dot may represent property access, namespace qualification, or both depending on syntax. The type checker should distinguish them based on the type of the left-hand side and the grammar.

If `customer` is a variable of type `Customer`, `customer.address` may be a property. If `finance` is a namespace, `finance.taxRate` may be a qualified name. When the left-hand side fails to resolve, subsequent errors may merely be cascading errors.

### 9.5. Aliases and Imports

When a user imports a module under an alias:

~~~text
import finance.tax as tax

tax.calculate(amount)
~~~

The alias `tax` has its own scope and collision rules. If an alias conflicts with a local variable, the system must apply namespace rules or report a clear error.

## 10. Function Names and Overloading

### 10.1. A Function Name Can Have Multiple Signatures

A DSL may support overloading:

~~~text
function format(value: Date): String
function format(value: Money): String
~~~

When calling `format(order.total)`, the system needs to determine the type of `order.total` and select the matching signature.

### 10.2. No Matching Overload

If the function name exists yet no signature accepts the current arguments, the diagnostic should state that the function name was found but the argument list does not match.

For example:

~~~text
function round(value: Decimal): Integer
function round(value: Decimal, scale: Integer): Decimal

round("12.5")
~~~

The name `round` exists, yet there is no overload accepting `String`. The message could be:

~~~text
No version of "round" accepts an argument of type String.
Supported signatures:
  round(Decimal): Integer
  round(Decimal, Integer): Decimal
~~~

### 10.3. Too Many Matching Overloads

If multiple overloads match equally after applying implicit conversions, the call can be ambiguous. The diagnostic should list the competing signatures and require explicit casting or explicit parameter specification.

### 10.4. Wrong Generic Type-Parameter Count

Given the declaration:

~~~text
Map<K, V>
~~~

if the user writes `Map<String>`, the number of type arguments does not match. This is a generic arity error, not that the name `Map` does not exist.

The diagnostic should state the required number of type parameters and the number supplied.

## 11. Designing a Helpful Diagnostic

### 11.1. Core Components

A name diagnostic should contain:

1. **Error code:** a stable identifier for IDEs, CI, and documentation references.
2. **Severity:** error, warning, or information.
3. **Message:** direct description of the issue.
4. **Source location:** line, column, or character span causing the error.
5. **Related locations:** original declaration or other candidates.
6. **Fix suggestions:** one or more well-grounded remedies.
7. **Context:** relevant module, scope, or object kind.

An illustrative data structure:

~~~text
Diagnostic {
    code: "NAME_NOT_FOUND"
    severity: Error
    message: "Name 'taxRate' not found"
    primarySpan: source:12:18-12:25
    related: []
    suggestions: ["tax.rate", "taxAmount"]
}
~~~

The field names and format above are only examples. What matters is that diagnostics contain structured data, not just a raw text string that is hard to process.

### 11.2. Messages Should Be Concise and Specific

Good messages usually answer three questions:

- Which name has an issue?
- What did the system expect?
- What can the user do next?

For example:

**Too vague:** "Name resolution failed."

**More specific:** "Property `deliveryDate` not found on type `Order`. Available properties are `createdAt`, `paidAt`, and `shippedAt`."

### 11.3. Precise Source Location

Diagnostics should attach to the exact offending name segment, avoiding highlighting the entire line or entire expression unnecessarily.

For qualified names:

~~~text
finance.tax.rate
        ^^^
~~~

If `tax` does not exist in namespace `finance`, the primary span should surround `tax`. If `rate` does not exist on the type resolved from `finance.tax`, the primary span should surround `rate`.

### 11.4. Related Information

For duplicate declarations, reference the earlier declaration. For ambiguous names, reference each candidate. For visibility errors, link to the declaration site and access level.

These related locations help IDEs show navigation links and help users fix issues faster.

### 11.5. Stable Error Codes

Error codes should not depend on display language or message wording. For example:

| Illustrative Code | Case |
|---|---|
| `NAME_INVALID_IDENTIFIER` | Identifier violates syntax rules |
| `NAME_NOT_FOUND` | Name not found |
| `NAME_DUPLICATE` | Duplicate declaration |
| `NAME_AMBIGUOUS` | Ambiguous reference |
| `NAME_NOT_VISIBLE` | Name exists but is inaccessible |
| `NAME_WRONG_KIND` | Name has wrong object kind |
| `NAME_BAD_QUALIFIER` | Invalid namespace or qualifier segment |
| `NAME_NO_MATCHING_OVERLOAD` | No matching function signature |
| `NAME_GENERIC_ARITY` | Wrong number of type arguments |

Stable codes let tools filter, group, and test diagnostics without parsing prose messages.

## 12. Name-Fix Suggestions

### 12.1. Finding Similar Names

When a name is not found, the system can search for candidates spelled similarly. Some methods:

- Levenshtein distance.
- Prefix or suffix matching.
- Word-by-word comparison in `camelCase` or `snake_case` names.
- Prioritizing names in the same scope or domain type.
- Comparing names in imported namespaces.

String distance is only one signal. A similarly spelled name of the wrong kind or inaccessible visibility may not be a good suggestion.

### 12.2. Prioritizing Candidates by Context

For example, if the user writes:

~~~text
order.shippedAt
~~~

and the `Order` type has properties `shippedOn`, `shippedBy`, and `createdAt`, the system should prioritize candidates that are properties of matching data types over a similarly named global function.

Ranking can be based on:

1. Same namespace or scope.
2. Same declaration kind.
3. Name edit distance.
4. Matching data type and signature.
5. Accessibility level.

### 12.3. Do Not Auto-Fix When Multiple Possibilities Exist

If multiple names are similarly spelled, the diagnostic should offer choices rather than automatically replacing the text. A wrong automatic fix can alter program behavior.

A quick fix should be applied automatically only when there is a single high-confidence candidate that does not alter semantics beyond the user's clear intent.

### 12.4. Suggesting Adding a Declaration or Import

If a name exists in an unimported module, the system can suggest adding an import:

~~~text
calculateTax not found in the current scope.
This function is provided by module finance.
Suggestion: import finance.calculateTax
~~~

Suggest this only when the module is actually accessible and will not create a new name conflict.

## 13. Recovery After Name Resolution Errors

### 13.1. Why Is Recovery Needed?

A compiler or editor usually wants to display multiple errors in a single analysis pass. If it stops immediately at the first undeclared name, the user must fix errors one by one across multiple runs.

Recovery helps the system continue processing parts that do not depend on the current error.

### 13.2. Error Symbols

A common technique creates an **error symbol** in place of an unresolved name. This symbol carries an error state and a special type so subsequent steps know the root cause has already been reported.

For example:

~~~text
let total = unknownPrice + tax
let result = total * discountRate
~~~

If `unknownPrice` is undeclared, the resolver can create an `ErrorSymbol`. The semantic analyzer avoids reporting numerous meaningless extra errors simply because the type of `unknownPrice` is unknown.

### 13.3. Avoiding Cascading Errors

One root error can trigger many secondary errors:

~~~text
unknownCustomer.address.city
~~~

If `unknownCustomer` does not exist, do not simultaneously report that `address` and `city` do not exist, because the system has no type for the root object yet.

Report the error at the first unresolvable segment, then propagate the error state through the rest of the expression.

### 13.4. Continuing Analysis of Independent Parts

~~~text
let a = missingOne
let b = missingTwo
let c = 10
~~~

The system can report two undeclared-name errors and still process `c` normally.

### 13.5. Limits of Recovery

Overly aggressive recovery can generate many spurious diagnostics. If the next construct cannot be identified, the parser or resolver should synchronize at a safe boundary such as a semicolon, closing brace, or next declaration.

The goal is to report additional independent errors without generating a chain of false errors from a single cause.

## 14. Diagnostics Across the Compiler Pipeline

A pipeline can divide responsibilities:

~~~mermaid
flowchart TD
    A["DSL Source"] --> B["Lexer"]
    B --> C["Parser"]
    C --> D["AST & Scope Construction"]
    D --> E["Name Resolver"]
    E --> F["Type Checker"]
    F --> G["Diagnostic Collector"]
    B -.-> G
    C -.-> G
    D -.-> G
    E -.-> G
    F -.-> G
    G --> H["IDE / CLI / Report"]
~~~

### 14.1. Lexer

The lexer is responsible for detecting malformed identifiers, invalid characters, and token errors. It knows character positions, yet usually does not know whether a name is declared.

### 14.2. Parser

The parser detects names or constructs placed in invalid positions according to the grammar. For example, a keyword used where an identifier is expected can produce a syntax error.

### 14.3. Scope Construction

Once declaration structure exists, the system builds a symbol table or scope graph. It records name, declaration kind, scope, source location, and access permissions.

Duplicate declarations can usually be detected in this phase.

### 14.4. Name Resolver

The resolver finds targets for each reference. It detects undeclared names, ambiguities, wrong namespaces, and inaccessible symbols.

### 14.5. Type Checker

The type checker can detect valid names with the wrong kind or wrong signature. For example, a name resolved to a `Decimal` variable yet used as a function.

### 14.6. Diagnostic Collector

A diagnostic collector can standardize error codes, locations, severities, and related data. The IDE, CLI, or API then presents them appropriately.

Separating diagnostic generation from presentation allows the same compiler to support multiple tools without rewriting error-detection logic.

## 15. Symbol Tables and Data Needed for Diagnostics

### 15.1. Symbol Table

The symbol table stores information about recognized declarations:

~~~text
Symbol {
    name
    kind
    type
    scope
    visibility
    declarationSpan
    module
}
~~~

This is a conceptual model. An implementation can use hash maps, scope trees, module graphs, or another indexing structure.

### 15.2. Scope Graph

The scope graph describes relationships between scopes:

- Child scopes see declarations from parent scopes per rules.
- Module imports can bring names into the current scope.
- Namespaces can contain child namespaces.
- Some scopes may be restricted by access permissions.

This graph helps the resolver find names and explain why a declaration is or is not visible.

### 15.3. Storing Declaration Locations

Each symbol should retain the source span of its declaration site. When reporting duplicates or references to inaccessible names, diagnostics can link to the original location.

### 15.4. Storing Declaration Kinds

Kind information distinguishes variables, functions, types, namespaces, and properties. If a position requires a `TypeSymbol` yet the resolver finds only a `ValueSymbol`, the system can emit a wrong-kind error instead of a not-found error.

### 15.5. Separating Public and Internal Symbols

For modules or plugins, the symbol table must indicate which symbols are exported. Do not put every internal declaration into the public lookup set.

## 16. Diagnostics in IDEs and Command-Line Tools

### 16.1. Direct Display in Editors

An IDE can underline erroneous name segments, show messages on hover, and open diagnostic lists. If quick fixes exist, users can choose to fix a name, add an import, or change a qualifier.

### 16.2. Name Completion

Autocomplete can use the same scope and symbol table data to suggest valid names at the current position.

If a name is incomplete or missing, the suggestion list should filter by:

- Required object kind.
- Visible scope.
- Matching type or signature.
- Access permissions.
- Imported namespaces.

### 16.3. Navigating to Declarations

For resolved names, an IDE can navigate to the declaration site. For duplicate or ambiguous names, the IDE can open related locations.

### 16.4. Machine-Readable Formats

A CLI or language server can output diagnostics as JSON:

~~~json
{
  "code": "NAME_NOT_FOUND",
  "severity": "error",
  "message": "Name 'taxRate' not found",
  "range": {
    "start": { "line": 11, "character": 17 },
    "end": { "line": 11, "character": 24 }
  }
}
~~~

Actual format depends on the protocol. When using the Language Server Protocol, diagnostics can map to the protocol's standard structure so editors display them consistently.

### 16.5. Diagnostics in CI

In continuous integration workflows, diagnostics should have stable codes and source locations so logs can be searched, grouped, and linked to files. CI can enforce warning or error policies by code, though that decision belongs to tool configuration and should not alter compiler semantics.

## 17. Internationalizing Error Messages

### 17.1. Separating Error Codes from Messages

Error codes like `NAME_NOT_FOUND` should remain stable, while message prose can be translated into multiple languages.

### 17.2. Keeping Names Verbatim in Diagnostics

User-written names should generally be displayed verbatim, even when messages are localized. This helps users match them accurately against source code.

### 17.3. Do Not Translate Technical Identifiers

If a module or data field is named `customerTier`, do not automatically translate it inside the quoted identifier. A descriptive label may be added alongside it, yet the original identifier must be preserved.

### 17.4. Supporting Unicode Text

Source locations must convert accurately between byte offsets, code points, UTF-16 code units, or whichever unit the editor uses. If components use different counting systems, underlines may shift off the actual name.

## 18. Security and Reliability of Name Resolution

### 18.1. Do Not Allow Names to Arbitrarily Access Resources

If a DSL can reference files, URLs, environment variables, or services, name resolution must obey permitted resource lists and granted permissions.

A syntactically valid name does not mean the user has permission to access that object.

### 18.2. Preventing Unicode Confusion

Names containing homoglyphs can be used to spoof function or variable names. Warnings can be applied when a new name looks visually identical to an existing name while having different code points.

### 18.3. Do Not Leak Sensitive Symbols

In multi-tenant environments, diagnostics should not list names of modules or variables that the user lacks permission to view. Display policies must account for the diagnostic recipient's permissions.

### 18.4. Bounding Search Cost

Similar-name suggestions may need to compare against many symbols. In large projects, restrict the candidate set, use indices, and limit suggestion count to avoid slowing down the editor.

### 18.5. Do Not Execute Code When Suggesting

Generating name suggestions should rely on metadata and symbol tables. Never execute functions or plugins merely to check whether a name exists, as doing so can cause side effects or leak data.

## 19. Comprehensive Example: Name Diagnostics in a Sales DSL

Suppose a DSL has the declarations:

~~~text
module sales {
    type Customer {
        tier: CustomerTier
        discountRate: Decimal
    }

    function applyDiscount(rate: Decimal)
}

module finance {
    function calculateTax(amount: Money): Money
}
~~~

A user writes:

~~~text
import sales.Customer
import sales.applyDiscount
import finance.calculateTax

rule MemberOffer {
    when customer.tier is GOLD
    then applyDiscount(customer.discoutRate)
         and calculateTax(order.total)
}
~~~

Suppose `customer` and `order` have not been declared in the rule scope, and the correct property name is `discountRate`.

### 19.1. Diagnosing Undeclared Names

The system reports:

~~~text
NAME_NOT_FOUND: Name "customer" not found in the scope of rule MemberOffer.
NAME_NOT_FOUND: Name "order" not found in the scope of rule MemberOffer.
~~~

If the DSL requires declaring rule inputs, the user needs to declare or bind those two objects.

### 19.2. Diagnosing a Misspelled Property

Once `customer` is declared as `Customer`, the resolver looks up `discoutRate` and does not find it. Because `Customer` has `discountRate`, the system can suggest:

~~~text
NAME_NOT_FOUND: Property "discoutRate" not found on type Customer.
Suggestion: discountRate
~~~

### 19.3. Diagnosing an Argument Type Mismatch

If `order.total` has type `Decimal` while `calculateTax` requires `Money`, both the function name and property resolve successfully, yet the call remains invalid:

~~~text
TYPE_ARGUMENT_MISMATCH: calculateTax expects Money but received Decimal.
~~~

This is a type error at a stage after name resolution, not a missing-name error.

### 19.4. Diagnosing an Ambiguous Import

If another module also exports `applyDiscount`, importing without an alias can make the call ambiguous. The system must indicate both modules and require a qualified name or alias.

This example shows that a single DSL line can contain multiple kinds of issues. Diagnostics should classify each error accurately so users can fix them by root cause.

## 20. Common Mistakes in Name Diagnostics

### 20.1. Collapsing All Errors into "Not Found"

Wrong-kind names, private names, and ambiguous names have different causes. Collapsing them makes fixing harder for users and prevents IDEs from offering appropriate quick fixes.

### 20.2. Showing Only the Name Without a Location

A file can use the same name multiple times. Diagnostics must pinpoint the exact offending reference.

### 20.3. Failing to Point to Related Declarations

For duplicate declarations, reporting only the new location is insufficient. Users need to know where the prior declaration resides.

### 20.4. Suggesting Out-of-Context Names

A similarly spelled name with the wrong kind or inaccessible visibility can steer users toward invalid fixes. Suggestions must account for scope, kind, and type.

### 20.5. Generating Many Cascading Errors

If a root object does not exist, continuing to report that every child property does not exist clutters the diagnostic list.

### 20.6. Depending on Import Order

Selecting a name by module load order produces unstable results. Clear precedence rules or ambiguity errors are needed.

### 20.7. Ignoring Name Normalization

If Unicode, casing, or homoglyphs are handled inconsistently, users may encounter duplicate or not-found errors even when names look identical.

### 20.8. Messages Written Only for Compiler Developers

Messages like `SymbolResolutionException` or `UnknownBinding` may help in internal logs yet do not explain enough to DSL authors. Translate them into user-facing diagnostics.

## 21. Process for Building Name Diagnostics

An implementation process can include:

1. **Define naming rules:** valid characters, keywords, normalization, and case sensitivity.
2. **Identify symbol kinds:** variables, functions, types, properties, namespaces, and modules.
3. **Model scopes:** parent-child relationships, imports, visibility, and shadowing.
4. **Build symbol tables:** store name, kind, type, scope, and source spans.
5. **Implement the resolver:** look up names according to deterministic rules.
6. **Classify errors:** undeclared, duplicate, ambiguous, inaccessible, wrong kind, and wrong signature.
7. **Create structured diagnostics:** code, severity, message, location, and related information.
8. **Add controlled suggestions:** name matching, context filtering, and never auto-fixing when ambiguous.
9. **Design recovery:** use error symbols and avoid cascading errors.
10. **Integrate tooling:** editors, CLI, language server, and CI.

## 22. Self-Assessment Questions

1. How does name resolution differ from syntactic parsing?
2. Distinguish undeclared names, duplicate names, and ambiguous names.
3. Why is it necessary to distinguish non-existent names from inaccessible names?
4. How can a name be lexically valid yet invalid in context?
5. What information must a symbol table store to generate helpful diagnostics?
6. Why do diagnostics need stable error codes and precise source spans?
7. What factors beyond string edit distance should similar-name suggestions consider?
8. How do error symbols help avoid cascading errors?
9. Why should import order not randomly decide which name is selected?
10. How must name diagnostics coordinate with the type checker?

## Conclusion

Invalid-name diagnostics are an essential part of name resolution in a DSL. Errors can originate from malformed identifiers, undeclared names, duplicate declarations, ambiguous references, access permissions, namespaces, object kinds, or function signatures. Each case must be accurately classified so messages reflect the actual cause.

A helpful diagnostic has a stable code, specific message, accurate source location, and links to related declarations or candidates. Fix suggestions should rely on scope, symbol kind, and type; recovery mechanisms should continue analyzing independent parts without generating cascading errors. When the resolver, symbol table, type checker, and developer tools share a single structured diagnostic model, users can find and fix name errors faster while the system maintains consistent and predictable resolution behavior.
