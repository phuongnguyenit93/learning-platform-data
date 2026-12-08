# EBNF Notation

## What is EBNF?

When designing a grammar for a domain-specific language (DSL), the development team needs a way to describe precisely which constructs are considered valid. A single list of examples is not enough to define every acceptable way of writing programs. General rules are needed so that authors, parser implementers, and language maintainers share the same understanding of the syntax.

**EBNF (Extended Backus–Naur Form)** is a notation used to describe formal grammars. It extends the idea of BNF with convenient symbols for choice, grouping, optional parts, and repetition. As a result, grammar specifications are often more concise and easier to read than writing every construct with separate recursive rules.

EBNF is a *language for describing languages*. It is not the DSL syntax that end users write, nor is it a parser or a compiler. For example, a DSL might use the keywords RULE, WHEN, and THEN; EBNF describes how those keywords combine into a valid rule declaration.

Example of an EBNF rule:

    ruleDeclaration = "RULE", string, "WHEN", expression,
                      "THEN", action ;

The rule above states that a rule declaration consists, in order, of the keyword RULE, a string value, the keyword WHEN, an expression, the keyword THEN, and an action. The comma denotes sequencing in the EBNF convention used in this document; the semicolon terminates a production.

EBNF is commonly used to:

- Specify the syntax of programming languages, DSLs, configuration languages, and data formats.
- Serve as reference documentation for DSL programmers.
- Serve as input to a parser generator or as a basis for writing a parser by hand.
- Analyze valid structures, detect ambiguities, and examine operator precedence.
- Maintain consistency among the specification, frontend, formatter, and IDE tools.

## Origins and Idea of BNF

Backus–Naur Form (BNF) notation is used to describe the syntactic structure of a language using production rules. Each rule defines how a nonterminal symbol can be replaced by another sequence of symbols.

A simple BNF example:

    <digit> ::= "0" | "1" | "2" | "3" | "4"
              | "5" | "6" | "7" | "8" | "9"

    <number> ::= <digit> | <digit> <number>

<digit> and <number> are nonterminal symbols. The strings "0" through "9" are terminal symbols. The symbol ::= means “is defined as”, while | denotes a choice between alternatives.

The <number> rule uses recursion: a number can be a single digit or a digit followed by another number. This is how repetition is expressed in BNF. EBNF adds repetition notation so the same structure can be written more concisely:

    digit  = "0" | "1" | "2" | "3" | "4"
           | "5" | "6" | "7" | "8" | "9" ;

    number = digit, { digit } ;

{ digit } means repeating digit zero or more times. Therefore, number consists of one mandatory digit followed by zero or more digits.

The word “Extended” reflects the addition of convenient ways to write common structures. There are many EBNF variants used across different documents and tools; therefore, a DSL specification should clearly state the dialect or notational convention it uses.

## Basic Components of a Production

An EBNF production usually has the form:

    nonterminal = expression ;

Where:

- **Nonterminal:** the name of the construct being defined, such as expression, ruleDeclaration, or identifier.
- **Definition symbol:** usually = in many EBNF variants; some documents use ::= in the BNF style.
- **Expression:** a sequence of symbols describing the ways to produce that nonterminal.
- **Terminator:** usually ; in the chosen dialect.

An expression can contain terminals, nonterminals, sequences, alternatives, groupings, optional parts, and repetitions.

### Terminal — Terminal Symbols

A terminal is a symbol that appears directly in the input text and is not further replaced by another production. Terminals are typically:

- Keywords: RULE, WHEN, THEN, AND.
- Operators: +, -, >=, ==.
- Delimiters: (, ), ,, ..
- Literals written in fixed form, such as the Boolean keyword TRUE.
- A token class recognized by the lexer, such as identifier, number, or string.

In documentation, fixed-word or symbol terminals are usually enclosed in double quotes:

    assignmentOperator = "=" | "+=" | "-=" ;

Some specifications use single quotes instead of double quotes. The important thing is to be consistent and clearly state which quotes represent terminals.

### Nonterminal — Nonterminal Symbols

A nonterminal is the name of a construct that can be expanded by another production. It helps divide the grammar into meaningful components.

Example:

    assignment = identifier, "=", expression ;

assignment, identifier, and expression are nonterminals if they are defined by separate productions. The parser uses those rules to determine whether a token sequence is an assignment.

Nonterminal names should describe their syntactic role and follow a consistent convention, such as ruleDeclaration, functionCall, argumentList, and comparisonExpression. Avoid overly generic names like thing, part, or item if they do not help readers understand the structure.

### Sequence

Components written in sequence indicate that they must appear in the described order. In the dialect used here, a comma represents sequencing:

    assignment = identifier, "=", expression ;

An assignment requires an identifier, followed by an = sign, followed by an expression. If the input is missing any component or has them in the wrong order, it does not match this production.

Some EBNF dialects do not require commas and write sequences directly. For example, assignment = identifier "=" expression ; may appear in other documents. Do not mix two styles in the same specification.

### Alternative

The | symbol denotes a choice among one or more alternatives. A nonterminal can be formed from any branch:

    booleanLiteral = "TRUE" | "FALSE" ;

    statement = assignment | functionCall | ruleDeclaration ;

booleanLiteral can be TRUE or FALSE. statement can be an assignment, a function call, or a rule declaration.

Alternatives should be reviewed to avoid overlaps that cause ambiguity. If two branches can accept the same token sequence yet produce different interpretations, the parser may not know which branch to pick. In that case, the grammar needs to be redesigned, distinguishing context added, or an appropriate precedence mechanism specified.

### Grouping

Parentheses are used to group a subexpression, especially when combining alternatives with sequences or repetitions:

    sign = [ "+" | "-" ] ;

    arithmeticOperator = ( "+" | "-" | "*" | "/" ) ;

In the first example, parentheses or brackets group the + and - sign alternatives into an optional part. In the second example, the group defines an arithmetic operator chosen from four symbols.

### Optional

Square brackets [ ... ] denote a part that can appear once or not at all:

    elseClause = [ "ELSE", action ] ;

A rule may or may not have an ELSE branch. When an optional part has multiple sequential components, the entire group is treated as optional:

    functionCall = identifier, "(", [ argumentList ], ")" ;

A function call may have no arguments, but it still must have the pair of parentheses. Therefore, send() is valid under this production, whereas send without parentheses is not a functionCall.

### Zero-or-More Repetition

Curly braces { ... } denote that the inner part can repeat zero or more times:

    argumentList = expression, { ",", expression } ;

An argument list requires at least one expression, followed optionally by multiple pairs of a comma and an expression. This structure accepts one argument, two arguments, or more.

If an entire repeated part can appear zero times, it represents the empty string. Example:

    parameterTail = { ",", identifier } ;

parameterTail can be empty or consist of one or more pairs of a comma and an identifier.

### One-or-More Repetition

Many documents refer to the one-or-more construct as + or write it as a mandatory element followed by a repetition. Because notation is not uniform across dialects, an explicit, easy-to-understand way to write it is:

    identifier = letter, { letter | digit | "_" } ;

This rule requires at least one leading letter, followed by zero or more letters, digits, or underscores. Hence, an identifier cannot be empty.

### Empty String (Epsilon)

The empty string is a string containing no terminals. In formal literature, it is often denoted ε (epsilon), while many EBNF dialects express the empty string via an empty production or optional/repetition constructs.

Example:

    optionalSemicolon = [ ";" ] ;

A production can derive the empty string if the ; does not appear. If ε is used directly, the convention must be documented because not all parser generators accept the same notation.

## Table of Common EBNF Symbols

The table below summarizes the convention used in this document. Other dialects may alter some symbols or termination rules.

| Symbol | Meaning | Example |
|---|---|---|
| = | Defines a nonterminal | digit = ... ; |
| ; | Terminates a production | digit = "0" ; |
| , | Sequences in order | pair = identifier, ":", value ; |
| \| | Chooses one of the alternatives | sign = "+" \| "-" ; |
| ( ... ) | Groups an expression | op = ("+" \| "-") ; |
| [ ... ] | Optional part, zero or one time | fraction = [ ".", digit ] ; |
| { ... } | Repeated part, zero or more times | digits = digit, { digit } ; |
| "..." | Fixed-text terminal | "WHEN" |
| unquoted name | Nonterminal or token class name by convention | expression, identifier |
| (* ... *) | Comment in EBNF documentation in some dialects | (* rule declaration *) |

In the table, the | symbol is shown escaped in the Markdown cell to avoid confusion with table syntax; in actual grammar files, the choice symbol is a standard vertical bar.

Some EBNF documents also use ? ... ? for special sequences, - for symbol set subtraction, or .. for character ranges. These extensions are not universally supported. If a DSL specification needs to use them, clearly define their meaning rather than assuming every tool understands them the same way.

## Reading and Building Productions from Examples

Suppose a DSL needs to support constant declarations:

    DEFINE MIN_TOTAL = 1000000

We can start with the production:

    constantDeclaration = "DEFINE", identifier, "=", number ;

This production describes the high-level structure accurately. However, for the grammar to be complete, identifier and number must be defined:

    constantDeclaration = "DEFINE", identifier, "=", number ;

    identifier = letter, { letter | digit | "_" } ;

    number = digit, { digit } ;

    letter = "A" | "B" | "C" | "D" | "E" | "F" | "G"
           | "H" | "I" | "J" | "K" | "L" | "M" | "N"
           | "O" | "P" | "Q" | "R" | "S" | "T" | "U"
           | "V" | "W" | "X" | "Y" | "Z"
           | "a" | "b" | "c" | "d" | "e" | "f" | "g"
           | "h" | "i" | "j" | "k" | "l" | "m" | "n"
           | "o" | "p" | "q" | "r" | "s" | "t" | "u"
           | "v" | "w" | "x" | "y" | "z" ;

    digit = "0" | "1" | "2" | "3" | "4"
          | "5" | "6" | "7" | "8" | "9" ;

This grammar accepts identifiers starting with a letter followed by letters, digits, or underscores; numbers consist solely of digits. It does not yet support negative numbers, decimal numbers, grouping separators, exponents, or literals with units. If the DSL needs those forms, the productions must be deliberately extended.

When reading a production, trace each nonterminal until reaching terminals or an understood repetition/optional construct. The process of replacing a nonterminal with an alternative of its production is called a derivation. If the start symbol can be expanded into the input token sequence, that sequence belongs to the language described by the grammar.

## Complete Example: EBNF for a Simple Rule DSL

This section builds a small grammar for an order-rule DSL. The goal is to illustrate how EBNF is used to describe programs consisting of constant and rule declarations, logical expressions, comparisons, function calls, and actions.

### Desired Input Syntax

A file might contain declarations such as:

    DEFINE MIN_TOTAL = 1000000

    RULE "VIP discount"
    WHEN order.total >= MIN_TOTAL
      AND customer.segment IS "VIP"
    THEN discount.rate = 10
    ELSE discount.rate = 0

    RULE "Free shipping"
    WHEN customer.segment IS "VIP"
      AND order.total >= MIN_TOTAL
    THEN shipment.setFee(0)

This is a hypothetical language. The example uses newlines to separate declarations and rules; the grammar below describes tokens after the lexer has handled whitespace and comments. If newlines are syntactically significant, a NEWLINE token must appear in the grammar; to focus on declaration structure, this example assumes the lexer/parser has a mechanism to separate top-level declarations.

### Program-Level Grammar

    program = { declaration } ;

    declaration = constantDeclaration | ruleDeclaration ;

    constantDeclaration = "DEFINE", identifier, "=", literal ;

    ruleDeclaration = "RULE", string,
                      "WHEN", expression,
                      "THEN", action,
                      [ "ELSE", action ] ;

program is the start symbol in this example. It consists of zero or more declarations. Each declaration is either a constant or a rule. A rule has a name, a condition, a main action, and an optional ELSE action.

If the DSL requires a file to have at least one declaration, it can be written as program = declaration, { declaration } ;. If empty files are allowed, the { declaration } form is more appropriate.

### Grammar for Expressions

Expressions are divided into levels to represent operator precedence:

    expression = orExpression ;

    orExpression = andExpression, { "OR", andExpression } ;

    andExpression = comparison, { "AND", comparison } ;

    comparison = additiveExpression,
                 [ comparisonOperator, additiveExpression ] ;

    comparisonOperator = "==" | "!=" | ">" | ">="
                       | "<" | "<=" | "IS" ;

    additiveExpression = multiplicativeExpression,
                         { ( "+" | "-" ), multiplicativeExpression } ;

    multiplicativeExpression = primary,
                               { ( "*" | "/" ), primary } ;

    primary = literal
            | qualifiedName
            | functionCall
            | "(", expression, ")" ;

These levels specify that * and / are grouped within multiplicativeExpression, + and - within additiveExpression, comparisons at the next level, then AND and OR. With this structure, AND has higher precedence than OR because an orExpression contains andExpressions.

The comparison production allows at most one comparison operator. Therefore, the sequence a < b < c is not accepted by this grammar as a chained comparison. If the DSL needs to support chained comparisons, separate semantics and productions must be defined.

### Grammar for Names, Literals, and Function Calls

    qualifiedName = identifier, { ".", identifier } ;

    functionCall = qualifiedName, "(", [ argumentList ], ")" ;

    argumentList = expression, { ",", expression } ;

    literal = number | string | booleanLiteral ;

    booleanLiteral = "TRUE" | "FALSE" ;

    number = digit, { digit }, [ ".", digit, { digit } ] ;

    identifier = letter, { letter | digit | "_" } ;

qualifiedName allows multi-level property references such as order.customer.address. functionCall allows zero arguments or an argument list. number here supports non-negative integers and decimals; if negative signs are needed, the sign can be placed in a unary expression production rather than attached to literal.

The definitions of string, letter, and digit depend on lexer conventions. They can be described in detail in EBNF or noted as tokens recognized by the lexer under a separate lexical specification. For Unicode identifiers, the accepted character set and normalization rules must be clearly specified.

### Grammar for Actions

    action = assignment | functionCall ;

    assignment = qualifiedName, "=", expression ;

An action can be an assignment to a property or a function call. The grammar only defines the shape. It does not verify whether the property is writable or whether the function exists and is allowed to be called; those conditions belong to semantic analysis.

## How EBNF Expresses Operator Precedence

A common mistake when writing a grammar is placing all operators in the same production:

    expression = primary, { ( "+" | "*" | "AND" | "OR" ), primary } ;

This production allows a chain of operators but does not clearly describe precedence. A parser might build a tree from left to right or require additional rules; a reader of the grammar cannot reliably infer how a + b * c should be grouped.

A common approach is to split expressions into levels:

    expression = additiveExpression ;

    additiveExpression = multiplicativeExpression,
                         { ( "+" | "-" ), multiplicativeExpression } ;

    multiplicativeExpression = primary,
                               { ( "*" | "/" ), primary } ;

    primary = number | identifier | "(", expression, ")" ;

With this grammar, a + b * c is parsed as a + (b * c) because multiplicativeExpression is recognized as a unit on the right-hand side of addition. Parentheses allow changing the grouping:

    (a + b) * c

### Left and Right Associativity

Associativity determines how operators at the same precedence level are grouped when parentheses are omitted. For example, subtraction is typically left-associative:

    a - b - c

is interpreted as (a - b) - c, not a - (b - c). A repetition production:

    additiveExpression = multiplicativeExpression,
                         { ( "+" | "-" ), multiplicativeExpression } ;

is usually implemented by having the parser accumulate from left to right. If an operator needs right associativity, such as exponentiation in many languages, the grammar or AST construction step must explicitly reflect that rule.

Example of a right-recursive production for exponentiation:

    powerExpression = primary, [ "^", powerExpression ] ;

Under this production, a ^ b ^ c has the structure a ^ (b ^ c). Ensure that the chosen parser can handle the production as written or transform the grammar appropriately.

## Recursion in EBNF

Recursion occurs when a nonterminal is defined in terms of itself, directly or indirectly. It is useful for describing nested structures, lists, and expressions.

Example of a parenthesized expression:

    expression = number | "(", expression, ")" ;

An expression can be a number or another expression enclosed in parentheses. This rule allows arbitrarily deep nesting of parentheses.

Example of a recursive list:

    argumentList = expression
                 | expression, ",", argumentList ;

EBNF can replace this recursive notation with repetition:

    argumentList = expression, { ",", expression } ;

### Left Recursion

Left recursion occurs when a nonterminal can expand into a sequence starting with itself. Example:

    expression = expression, "+", term | term ;

Left recursion naturally expresses left associativity and often fits bottom-up parsers such as LR. However, a simple recursive descent parser may enter infinite recursion if it processes this production directly.

It can be transformed into a non-left-recursive form:

    expression = term, { "+", term } ;

A recursive descent parser can read a term first, then loop while encountering +. When building the AST, the parser accumulates nodes to the left to preserve the desired associativity.

Left recursion should not be eliminated mechanically without preserving semantics. Transforming a grammar can change how the parser builds trees if the corresponding AST combination step is not properly designed.

## EBNF and Parsers

EBNF describes the accepted language, while a parser is the program that reads input and checks or builds a structure according to the grammar. A grammar can serve as documentation, input to a parser generator, or a basis for writing a manual parser.

### Recursive Descent Parsers

In recursive descent, each nonterminal is typically implemented as a function. The function reads tokens matching the production and calls other functions to process child nonterminals.

For example, the production:

    assignment = qualifiedName, "=", expression ;

can correspond conceptually to the function:

    parseAssignment():
        target = parseQualifiedName()
        expect("=")
        value = parseExpression()
        return AssignmentNode(target, value)

This is pseudocode, not EBNF syntax. The implementation must specify what happens when a token does not match: report an error, try another branch, or recover at a synchronization point.

### Parser Generators

A parser generator takes a grammar and generates part or all of the parser code. Some tools use a grammar close to BNF/EBNF, while others add precedence directives, actions, or separate lexer rules. Not all tools support the exact same EBNF dialect.

When choosing a tool, check:

- The grammar syntax accepted by the tool.
- The parser family generated, such as LL, LR, or PEG parsers.
- How left recursion and choice conflicts are handled.
- Mechanisms for AST construction and attaching source locations.
- Error recovery capabilities and diagnostics.
- Integration with the lexer, IDE, and implementation language.
- Compatibility rules when the grammar changes.

### A Grammar Is Not a Parser

An EBNF file does not read programs by itself. It only describes valid strings according to a set of rules. To process a DSL, you still need a lexer or tokenizer, a parser, an AST construction step, and usually semantic analysis.

In addition, a grammar can accept more strings or fewer strings than intended if rules are written incorrectly. Test the grammar with valid examples, invalid examples, and edge cases.

## Distinguishing Syntax from Semantics

EBNF primarily describes syntactic structure. It can state what order keywords, identifiers, and expressions appear in a statement, but it usually does not fully express constraints that depend on symbol tables, data types, or domain state.

For example:

    SET order.total = "high"

This string may be syntactically valid if the grammar allows an assignment from qualifiedName to expression. However, it may be type-invalid if order.total is Money and "high" is String.

Similarly:

    CALL refund(order)

may be syntactically valid yet semantically invalid if refund is undeclared, the caller lacks permission, or the order is not in a state that permits refunds.

Checks that typically belong to semantic analysis include:

- Do variable, property, function, and module names exist?
- Are names within the current scope?
- Are data types compatible?
- Does a function have the right number and types of arguments?
- Is a property allowed to be read or written?
- Is an action valid for the object's state?
- Do rules contradict each other or violate domain policies?

Do not try to cram every semantic constraint into the grammar. Doing so usually makes the grammar hard to read, hard to analyze, and still fails to address conditions only known at runtime.

## Limitations and Grammar Ambiguity

A grammar needs to define clearly how each string is parsed. If a string can be parsed into multiple different parse trees that produce different meanings, the grammar is called ambiguous.

Example:

    expression = expression, "+", expression
               | expression, "*", expression
               | number ;

This grammar does not specify whether * has higher precedence than +, nor does it specify the associativity of the two operators. The string 1 + 2 * 3 can have multiple parse trees.

A common approach is stratifying by precedence as shown earlier. Another is using precedence directives in a parser generator, if supported by the tool. Whichever approach is chosen, the specification must describe the behavior observed by users.

### Dangling Else

A classic problem is determining which IF an ELSE belongs to when IF statements are nested:

    IF a THEN
        IF b THEN x
    ELSE y

If the grammar does not specify clearly, ELSE y could be interpreted as belonging to IF a or IF b. Many languages resolve this by convention—attaching ELSE to the nearest unmatched IF—or by using explicit delimiters or blocks.

### Choices with a Common Prefix

If two branches start with the same token, a top-down parser may need additional lookahead tokens or a grammar transformation. Example:

    statement = identifier, "=", expression
              | identifier, "(", [ argumentList ], ")" ;

Both branches start with identifier. The parser can read the identifier first and then inspect whether the next token is = or ( to decide the branch. For more complex grammars, factoring or a parser supporting adequate lookahead is needed.

## Writing Readable and Maintainable EBNF

A good grammar specification needs to serve both readers and implementers. Divide the grammar into meaningful sections, use clear names, and avoid overly long productions.

### Organizing by Layers

The grammar can be organized into groups:

- Program structure: program, declaration, module.
- Declarations: ruleDeclaration, constantDeclaration, functionDeclaration.
- Statements: statement, assignment, conditionalStatement.
- Expressions: expression, comparison, primary.
- Lexical rules: identifier, number, string, comment.

This organization helps readers trace from overall structure down to details. Place high-level productions first, followed by the definitions of referenced nonterminals.

### Using Consistent Nonterminal Names

Names should clearly convey their role, such as parameterList, functionCall, comparisonOperator, and ruleBody. Suffixes like List, Declaration, Expression, or Statement can follow a shared convention.

Do not use the same name for constructs with different meanings. If a grammar has both identifier and qualifiedName, clearly explain that identifier is a single name while a qualified name is a dot-separated chain of names.

### Avoiding Duplicate Productions

If multiple constructs use the same parameter list, define parameterList once and reference it. This makes it possible to update the rule in one place and reduces the risk of productions drifting out of sync.

However, do not create too many nonterminals just to replace a single simple symbol. The goal is to make the grammar clear, not to split it so finely that readers must trace through dozens of productions for a short expression.

### Specifying Lexical Conventions

EBNF can describe identifier and number character by character, but many specifications separate the lexical grammar from the syntactic grammar. For example, the syntax section treats identifier as a token, while the lexical section specifies the character set and how the lexer recognizes it.

Explicitly state:

- Which names are fixed terminals and which are token classes.
- Whether keywords are case-sensitive.
- Whether identifiers support Unicode.
- Which escape sequences string literals support.
- Whether numbers support exponents, negative signs, or unit suffixes.
- Whether comments and whitespace are handled in the lexer or in the grammar.

### Documenting Rules That Cannot Be Expressed in the Grammar

If a production is purely structural and still requires semantic checks, document it. For example, the grammar allows identifier to appear in a function-call position, but whether the function exists and can be called is verified by the semantic analyzer.

This note prevents implementers from mistakenly assuming that parser acceptance of a construct means the program is valid in every respect.

## EBNF Variants and Compatibility

There is no single way of writing EBNF used by all tools. Specifications may differ in:

- Using = versus ::= to define a production.
- Using commas for sequencing versus simply separating symbols with whitespace.
- Using a semicolon versus a period to end a production.
- Using { ... } for repetition versus the postfix * operator.
- Using [ ... ] for optional parts versus the postfix ? operator.
- Using single quotes versus double quotes for terminals.
- How empty strings, comments, and character ranges are written.
- How lexer-provided token names are written.

For example, the same meaning can be written in two styles:

    (* Style with commas *)
    argumentList = expression, { ",", expression } ;

    // A shorthand PEG/EBNF-like style
    argumentList <- expression ("," expression)*

The second example is closer to PEG notation and should not automatically be called standard EBNF. PEG (Parsing Expression Grammar) has ordered choice rules, which differ from how alternatives are interpreted in CFG/EBNF. Therefore, when porting grammars between tools, check both the syntax and the semantics of choice.

If using a parser generator, write the grammar in the dialect that the tool actually supports and document it in the project. Avoid writing a grammar that mixes ?, *, {}, and comment rules from multiple sources while assuming tools will interpret them uniformly.

## Process for Building a Grammar with EBNF

A practical workflow can move from examples to general rules:

1. **Collect sample programs:** record statements and configurations that users need to write, including typical cases and edge cases.
2. **Identify tokens:** classify keywords, identifiers, literals, operators, delimiters, and comments.
3. **Find repeating constructs:** identify declarations, rules, expressions, lists, and reusable blocks.
4. **Name nonterminals:** break constructs into components with meaningful names.
5. **Write productions:** use sequence, alternative, optional, repetition, and grouping to describe valid forms.
6. **Define precedence and associativity:** stratify expressions or specify the corresponding parser directives.
7. **Check for ambiguity and parsability:** inspect branches for common prefixes, left recursion, and overlapping alternatives.
8. **Cross-check examples:** verify that every valid sample program is accepted by the grammar and invalid examples are rejected at the right spot.
9. **Separate syntax from semantics:** record conditions that the semantic analyzer needs to check.
10. **Maintain versioning:** when modifying productions, assess the impact on legacy programs and update documentation, parser, and test suites.

A grammar should be treated as a versioned asset. Changing keywords, expression structure, or optional rules can cause old programs to parse differently, even when the backend has not changed.

## Testing a Grammar

A grammar needs to be validated with targeted input sets. Useful test groups include:

### Valid Examples

Create examples for every production and important combination. For functionCall, test zero arguments, one argument, and multiple arguments. For ruleDeclaration, test with ELSE and without ELSE.

### Invalid Examples

Test missing keywords, wrong ordering, missing closing parentheses, extra commas, malformed literals, and repetitions missing mandatory elements. Verify that the parser reports errors near the offending location.

### Precedence and Associativity Tests

Use expressions such as a + b * c, a - b - c, a OR b AND c, and parenthesized expressions to confirm the AST has the right structure.

### Boundary Tests

Test empty programs, single declarations, many declarations, long lists, deeply nested expressions, and comments in various positions. If the grammar limits depth or element count, verify the corresponding error messages.

### Regression Tests

Save sample programs along with their expected ASTs or parse results. When the grammar changes, re-run them to detect broken legacy syntax or unintended shifts in interpretation.

### Automated Grammar Testing

Some tools can generate strings from a grammar to test the parser, or generate near-valid strings by adding, deleting, and replacing tokens. Combining property-based testing and fuzzing helps uncover parser crashes, hangs, or incorrect handling of unusual inputs.

## Common Mistakes When Writing EBNF

### Confusing Terminals with Nonterminals

A terminal is a fixed symbol or a token provided by the lexer; a nonterminal is a construct defined by a production. Without a clear distinction, readers may not know whether identifier is a token or a production expanded character by character.

### Forgetting Mandatory Elements in Repetitions

{ item } allows zero items. If a list requires at least one element, it must be written item, { separator, item } rather than just { item }.

### Using Optional Parts That Make Constructs Too Broad

Multiple independent optional parts can allow invalid combinations. For example, if a declaration has two components that must appear together, do not put them in two separate [...] pairs; group both into a single optional part.

### Failing to Specify Precedence

Lumping all operators into one production typically leaves expression grouping unclear. Stratify by precedence or use a precedence mechanism supported by the tool.

### Failing to Check for Left Recursion

Left recursion may be valid in some parsers but causes issues for recursive descent. Choose the parser first or transform the grammar appropriately while preserving semantics.

### Treating the Grammar as a Complete Program Specification

Syntactic acceptance by the parser does not mean names, types, permissions, and domain rules are all valid. Separate semantic analysis and runtime validation.

### Mixing Multiple Dialects

A document that uses = and commas in one part and ::= with * and ? in another without explanation creates difficulty for reading or feeding into a parser generator. Choose one convention and declare it.

## Conclusion

EBNF is a useful notation for describing a DSL grammar in a structured way. Productions define nonterminals through terminals and constructs such as sequence, alternative, grouping, optional parts, and repetition. By combining these rules, designers can describe everything from program structure down to expressions and literals.

A good EBNF grammar needs to be clear about its dialect, tokens, precedence, associativity, recursion, and ambiguous cases. It describes syntax; conditions such as name resolution, type checking, permissions, and business rules typically require a semantic analyzer. When tested with valid, invalid, and boundary examples, EBNF becomes a reliable foundation for parsers, documentation, and DSL development tooling.
