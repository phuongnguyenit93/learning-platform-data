# Simplifying Grammar Rules in DSLs

## Learning Objectives

After this lesson, learners will be able to:

- Explain grammar rules (production rules) and their role in describing DSL syntax.
- Identify redundant, repetitive, hard-to-read, or ambiguous rules.
- Simplify grammars by grouping common parts, removing unnecessary rules, using repetition and optional notations, separating operator precedence levels, and structuring clearly.
- Understand when to eliminate left recursion or perform left factoring to fit a parser.
- Distinguish simplifying grammar notation from changing the language accepted by the grammar.
- Verify that a simplified grammar still describes valid constructs accurately and preserves the intended meaning.

## 1. What Is a Grammar Rule?

A grammar describes how components of a language can combine to form valid expressions, statements, or programs. In a DSL, the grammar specifies the order in which users can write keywords, names, literals, operators, blocks, and domain constructs.

A **grammar rule** (or production rule) describes how a nonterminal symbol can be replaced by a sequence of terminal and/or other nonterminal symbols.

For example, a simple DSL might use:

~~~text
assignment ::= IDENTIFIER "=" expression
expression ::= INTEGER
             | IDENTIFIER
~~~

Where:

- assignment and expression are nonterminals, i.e., constructs defined by other rules.
- IDENTIFIER, INTEGER, and the equals sign are terminals or tokens provided by the lexer.
- The ::= symbol means “is defined as”.
- The | symbol denotes alternative choices.

The assignment rule states that an assignment consists of an identifier name, an equals sign, and an expression. The expression rule states that an expression can be an integer or an identifier.

Grammars are usually expressed in BNF (Backus-Naur Form), EBNF (Extended Backus-Naur Form), PEG, or the syntax of a parser tool. Exact notation may vary, but the common goal is to describe the valid structure of the language.

## 2. Why Simplify Rules?

As a DSL evolves, its grammar is often extended across many changes. One rule may be added to support new syntax; another rule may be copied to handle a similar case; or multiple branches may be added without considering common structure. The result can be a long, hard-to-understand, and hard-to-maintain grammar.

Simplifying rules helps:

- **Reduce repetition:** similar constructs can share a single nonterminal.
- **Clarify intent:** rule names and groupings make syntax components explicit.
- **Reduce ambiguity:** alternatives, precedence order, and operator scopes are expressed transparently.
- **Support parsers:** the grammar can be adapted to fit LL, LR, PEG, or a specific parser generator.
- **Ease extensibility:** adding a new construct requires fewer changes to unrelated rules.
- **Ease testing:** each rule can be tested with valid and invalid examples.
- **Help users learn the DSL:** consistent syntax is usually easier to learn and explain.

However, a shorter grammar is not automatically better. An overly general rule can hide important differences, make the parser harder to handle, or defer errors until later stages. The goal is to remove unnecessary complexity while preserving the language's structure and meaning.

## 3. Identifying Redundant and Hard-to-Maintain Rules

Before modifying a grammar, understand the warning signs that rules have problems.

### 3.1. Repeated Branches

Example:

~~~text
statement ::= printStatement
            | logStatement
            | sendStatement

printStatement ::= "print" STRING
logStatement   ::= "log" STRING
sendStatement  ::= "send" STRING
~~~

The last three rules share the same structure: a keyword followed by a string. If the only difference is the keyword, the common structure can be grouped:

~~~text
statement ::= outputCommand
outputCommand ::= outputKeyword STRING
outputKeyword ::= "print" | "log" | "send"
~~~

The new notation clearly highlights what is shared and what differs. However, if each command has different semantics or arguments, do not merge them just because they look alike. The grammar needs to reflect differences meaningful to the parser and subsequent stages.

### 3.2. Rules with a Single Unnecessary Alternative

Example:

~~~text
expression ::= simpleExpression
simpleExpression ::= INTEGER
~~~

If simpleExpression is not used elsewhere and does not express an important concept, it can be collapsed:

~~~text
expression ::= INTEGER
~~~

Yet if simpleExpression is a meaningful concept in the specification or is reused in multiple other rules, keeping the separate name can make the grammar more readable.

### 3.3. Intermediate Rules That Add No Meaning

Example:

~~~text
statement ::= statementCore
statementCore ::= assignment
               | conditional
               | loop
~~~

If statementCore is used only once and does not represent a meaningful class of constructs, its alternatives can be moved directly into statement:

~~~text
statement ::= assignment
            | conditional
            | loop
~~~

Do not eliminate every intermediate nonterminal. A well-named nonterminal can help break a grammar into understandable sections even if used in only one place.

### 3.4. Overly Long Rules Containing Unrelated Cases

A rule with dozens of branches can be hard to read and easy to overlook during updates:

~~~text
value ::= INTEGER | DECIMAL | STRING | TRUE | FALSE
        | IDENTIFIER | DATE | TIME | DURATION
        | "(" expression ")" | listLiteral
        | objectLiteral | functionCall
~~~

It can be split into meaningful groups:

~~~text
value ::= literal
        | nameOrCall
        | collectionLiteral
        | groupedExpression

literal ::= INTEGER | DECIMAL | STRING | TRUE | FALSE | DATE | TIME | DURATION
nameOrCall ::= IDENTIFIER | functionCall
collectionLiteral ::= listLiteral | objectLiteral
groupedExpression ::= "(" expression ")"
~~~

Grouping does not necessarily reduce total line count, yet it gives each rule a clear responsibility. That is also a form of cognitive and maintenance simplification.

### 3.5. Unpredictable or Ambiguous Rules

Example:

~~~text
expression ::= expression "+" expression
             | expression "*" expression
             | INTEGER
~~~

This rule permits both addition and multiplication without specifying which operator has higher precedence. An expression like 2 + 3 * 4 can be parsed into multiple syntax trees if no precedence rule is present.

Simplification must clarify associativity and precedence, not just shorten the rule.

## 4. Principles Before Simplifying

### 4.1. Define the Current Accepted Language

Before editing a rule, list the statements or expressions the DSL must accept. This example set serves as the baseline for before-and-after comparison.

For example, if the current grammar accepts:

~~~text
price = 10
price = 10 + 5
price = (10 + 5) * 2
~~~

then the new grammar must continue accepting those expressions if the goal is solely refactoring. At the same time, identify invalid cases such as operations missing operands or unbalanced parentheses.

### 4.2. Distinguish Syntax from Semantics

The grammar answers which structures are valid. It usually does not decide whether a variable name exists, whether types are compatible, whether a user has permission to perform an action, or whether business rules are satisfied.

For example, a grammar may accept:

~~~text
cancel order
~~~

Yet DSL semantics may reject the operation if the order has already shipped. Do not complicate the grammar by trying to encode every dynamic data state when those conditions belong in semantic checks or runtime validation.

### 4.3. Keep the Boundary Between Lexer and Parser

The lexer recognizes tokens like IDENTIFIER, INTEGER, STRING, PLUS, or WHEN. The parser uses those tokens to build structure.

If the lexer already recognizes >= as a single GREATER_EQUAL token, the grammar should reference that token instead of repeating character-level details. Simplifying a grammar should not mix character-recognition responsibilities with structural organization.

### 4.4. Choose an Appropriate Abstraction Level

Rule names should describe concepts meaningful to the language, such as expression, statement, condition, parameterList, or objectLiteral. Avoid overly generic names like part1, item2, or groupA because they do not help readers understand structure.

### 4.5. Prioritize Clarity Over Line Count

Two rules may be equivalent in the language they accept, yet one is much easier to understand. For instance, expressing a list with EBNF is usually clearer than a long recursive chain. Choose the notation that helps readers predict structure and helps tooling process stably.

## 5. Technique 1: Factoring Common Structures

When multiple rules share the same structural pattern, create a shared nonterminal.

### 5.1. Before Grouping

~~~text
variableDeclaration ::= "let" IDENTIFIER "=" expression
constantDeclaration ::= "const" IDENTIFIER "=" expression
parameterDeclaration ::= "param" IDENTIFIER "=" expression
~~~

All three rules share the pattern of keyword, identifier, equals sign, and expression. This can be expressed as:

~~~text
declaration ::= declarationKind IDENTIFIER "=" expression
declarationKind ::= "let" | "const" | "param"
~~~

This style reduces repetition and makes adding a new declaration kind easier.

### 5.2. When Not to Group

If one declaration kind has a different structure, over-grouping can make the rule harder to understand:

~~~text
declaration ::= declarationKind IDENTIFIER "=" expression
              | "const" IDENTIFIER ":" type "=" expression
              | "param" IDENTIFIER ":" type
~~~

Separate the distinct cases instead:

~~~text
declaration ::= variableDeclaration
              | constantDeclaration
              | parameterDeclaration

variableDeclaration ::= "let" IDENTIFIER "=" expression
constantDeclaration ::= "const" IDENTIFIER ":" type "=" expression
parameterDeclaration ::= "param" IDENTIFIER ":" type
~~~

There are more rules, but each kind's structure is clear. Simplification must preserve the genuine meaning and differences of each construct.

## 6. Technique 2: Using Repetition and Optional Notations

Many grammars have recursive rules solely to express lists or elements that can appear multiple times. EBNF provides notations that make these constructs more concise.

### 6.1. Lists via Recursion

BNF might express a parameter list as:

~~~text
parameterList ::= parameter
                | parameter "," parameterList
~~~

This rule describes one or more parameters separated by commas.

In EBNF, this can be written:

~~~text
parameterList ::= parameter { "," parameter }
~~~

In common EBNF notation:

- { X } means X appears zero or more times.
- [ X ] means X is optional, appearing zero or one time.
- ( X | Y ) groups alternatives.

Exact conventions vary by tool, so read the documentation of the grammar format you are using.

### 6.2. Optional Components

A function call statement may have an optional argument list:

~~~text
functionCall ::= IDENTIFIER "(" [ argumentList ] ")"
~~~

This rule allows all of:

~~~text
refresh()
refresh(orderId)
refresh(orderId, true)
~~~

Without optional notation, BNF might require two branches:

~~~text
functionCall ::= IDENTIFIER "(" ")"
               | IDENTIFIER "(" argumentList ")"
~~~

Optional notation clearly signals that argumentList may be omitted.

### 6.3. Potentially Empty Lists

An argument list may allow being empty:

~~~text
argumentList ::= [ expression { "," expression } ]
~~~

Or it can be written:

~~~text
argumentList ::= expression { "," expression }
~~~

The two rules are not equivalent. The first allows an empty list; the second requires at least one expression. Choose according to the DSL's requirements.

### 6.4. Lists with a Trailing Comma

Some languages permit a trailing comma:

~~~text
argumentList ::= expression { "," expression } [ "," ]
~~~

As a result, both forms can be valid:

~~~text
calculate(1, 2, 3)
calculate(1, 2, 3,)
~~~

If the DSL does not want to allow trailing commas, omit that optional part. Small details like this directly affect grammar compatibility.

## 7. Technique 3: Eliminating Left Recursion When Required by the Parser

Left recursion occurs when a nonterminal can expand into a sequence starting with itself.

### 7.1. Direct Left Recursion

Example:

~~~text
expression ::= expression "+" term
             | term
~~~

This rule describes an additive expression consisting of a previous expression, a plus sign, and a term. It is a natural way to describe left associativity of addition.

However, a simple recursive descent parser might call expression, then immediately call expression again without consuming any token. That causes infinite recursion.

### 7.2. Converting to Non-Left-Recursive Form

The rule above can be converted into:

~~~text
expression ::= term expressionTail
expressionTail ::= "+" term expressionTail
                 | ε
~~~

ε (epsilon) denotes the empty string. The new rule requires a term first, followed by zero or more pairs of a plus sign and a term.

Using EBNF:

~~~text
expression ::= term { "+" term }
~~~

The EBNF notation is shorter and usually easier to read.

### 7.3. Indirect Left Recursion

Indirect left recursion occurs when a rule leads back to itself through one or more other nonterminals:

~~~text
A ::= B "x" | "a"
B ::= A "y" | "b"
~~~

A can start with B, and B in turn can start with A. When the parser expands along this path, it can return to A before consuming any token.

Eliminating indirect left recursion requires considering nonterminal ordering and substituting dependent rules. Do not simply rewrite one line without checking the full derivation chain.

### 7.4. Not Every Parser Needs Left Recursion Eliminated

Left recursion is not always an error. LR parsers usually handle left recursion well and can produce suitable structures for operator chains. PEG and modern parser generators may have their own mechanisms.

Therefore, transform left recursion only when the parser or tool requires it, or when transforming makes the grammar easier to understand. If transforming, preserve the tree structure and operator associativity.

## 8. Technique 4: Left Factoring to Extract Shared Parts

Left factoring extracts an identical prefix shared by multiple branches into a common part. This technique is useful for parsers that decide branches using limited token lookahead.

### 8.1. Example with a Common Prefix

~~~text
statement ::= "if" expression "then" statement
            | "if" expression "then" statement "else" statement
~~~

Both branches begin with if, expression, then, and statement. The common prefix can be factored out:

~~~text
statement ::= "if" expression "then" statement optionalElse
optionalElse ::= "else" statement
               | ε
~~~

Or in EBNF:

~~~text
statement ::= "if" expression "then" statement [ "else" statement ]
~~~

The new notation explicitly shows that the else part is optional.

### 8.2. Why Use Left Factoring?

If a parser must select a branch before reading enough tokens to distinguish them, a common prefix can cause conflicts or require backtracking. Left factoring defers the decision until the parser sees the differing part.

### 8.3. Beware of Dangling Else Ambiguity

Nested if examples can be ambiguous:

~~~text
if a then if b then x else y
~~~

Does else bind to the nearest if or the outermost if? This is a syntactic-semantics issue, not merely a rule-shortening issue. The grammar or parser rules must specify it clearly. One approach splits statements into matched statements and unmatched statements; another defines an explicit priority rule in the parser.

Left factoring does not automatically remove all ambiguity. It only separates the shared prefix; the else-binding rule must still be specified.

## 9. Technique 5: Separating Operator Precedence and Associativity Levels

One reason DSL grammars become hard to understand is placing all operators in a single expression rule.

### 9.1. Ambiguous Rule

~~~text
expression ::= expression "+" expression
             | expression "*" expression
             | INTEGER
             | "(" expression ")"
~~~

With this grammar, the expression:

~~~text
2 + 3 * 4
~~~

can be interpreted as two trees:

~~~text
      +
     / \
    2   *
       / \
      3   4
~~~

or:

~~~text
      *
     / \
    +   4
   / \
  2   3
~~~

The two trees yield different results. The grammar needs to express that multiplication has higher precedence than addition.

### 9.2. Splitting Expressions by Precedence Level

You can write:

~~~text
expression ::= addition
addition ::= multiplication { ("+" | "-") multiplication }
multiplication ::= unary { ("*" | "/") unary }
unary ::= ("-" | "!") unary
        | primary
primary ::= INTEGER
          | IDENTIFIER
          | "(" expression ")"
~~~

In this structure:

- primary holds basic elements.
- unary handles unary operators.
- multiplication handles multiplication and division.
- addition handles addition and subtraction.

Because addition uses multiplication as operands, multiplication is grouped before addition. The expression 2 + 3 * 4 is parsed as 2 + (3 * 4).

### 9.3. Left Associativity

Addition is usually left-associative in many languages:

~~~text
10 - 3 - 2
~~~

is interpreted as:

~~~text
(10 - 3) - 2
~~~

The EBNF rule:

~~~text
addition ::= multiplication { ("+" | "-") multiplication }
~~~

represents an ordered chain of operands. When building the AST, the parser typically loops from left to right to create a left-associative tree.

### 9.4. Right Associativity

Exponentiation is usually right-associative in some languages:

~~~text
2 ^ 3 ^ 2
~~~

is interpreted as:

~~~text
2 ^ (3 ^ 2)
~~~

This can be described with right recursion:

~~~text
power ::= primary [ "^" power ]
~~~

Do not use a single uniform repetition pattern for all operators if they have different associativity.

### 9.5. Precedence and Associativity Must Be Clearly Specified

For each operator group, the specification should state:

- Whether the group has higher or lower precedence than other groups.
- Whether operators are left- or right-associative.
- Whether operators within the same group share the same precedence level.
- Whether any operators are non-associative or require explicit parentheses.
- Which data types are allowed.

Stratifying the grammar is a common way to express precedence. Some parser generators allow declaring precedence and associativity separately; in that case, the grammar can remain shorter, but those declarations must be clearly documented.

## 10. Technique 6: Standardizing List Structures and Separators

Lists appear frequently in DSLs: function parameters, configuration fields, conditions, collection items, and type lists.

### 10.1. One-or-More List

BNF:

~~~text
identifierList ::= IDENTIFIER
                 | IDENTIFIER "," identifierList
~~~

EBNF:

~~~text
identifierList ::= IDENTIFIER { "," IDENTIFIER }
~~~

The EBNF rule clearly states the list has at least one identifier and subsequent elements are separated by commas.

### 10.2. Potentially Empty List

~~~text
identifierList ::= [ IDENTIFIER { "," IDENTIFIER } ]
~~~

This rule allows zero elements. If the construct requires at least one element, omit the square brackets.

### 10.3. List with Optional Trailing Separator

~~~text
identifierList ::= IDENTIFIER { "," IDENTIFIER } [ "," ]
~~~

A trailing comma helps when writing multi-line lists and reduces diff noise when adding elements. However, it is also a syntactic choice; decide whether to support it in the DSL.

### 10.4. Avoid Duplicating List Rules Everywhere

If a DSL has multiple comma-separated list types, create dedicated rules at an appropriate level:

~~~text
argumentList ::= expression { "," expression }
fieldList ::= field { "," field }
parameterList ::= parameter { "," parameter }
~~~

Do not create a single generic list rule if elements have different boundaries or separators. Distinct names help the parser and documentation convey each list's exact role.

## 11. Technique 7: Simplifying with EBNF

EBNF extends BNF with repetition, optional, and grouping notations. It helps express common structures more concisely.

| Need | Common BNF | Common EBNF |
|---|---|---|
| One choice | A can derive B or C | A can derive B or C |
| Optional | Two branches with and without X | A ::= [ X ] |
| Zero or more | Recursion with epsilon | A ::= { X } |
| Grouped choice | Create auxiliary nonterminal | A ::= (B or C) |
| One or more | List recursion | A ::= X { X } |

Example of a block construct:

~~~text
block ::= "{" { statement } "}"
~~~

This rule states that a block consists of an opening curly brace, zero or more statements, and a closing curly brace.

EBNF helps readers immediately see occurrence counts without tracing multiple recursive rules. Note, however, that EBNF symbols can differ across tools. Some tools use ? for optional, * for zero or more, and + for one or more; others use square brackets and curly braces.

## 12. Simplifying Without Changing the Language

A grammar transformation can alter the set of strings a language accepts. Therefore, distinguish two goals:

1. **Equivalent refactoring:** changing the notation or rule structure while still accepting the exact same set of strings.
2. **Specification change:** deliberately adding or removing syntax, meaning the set of valid strings changes.

### 12.1. Equivalence Example

BNF:

~~~text
items ::= item
        | item "," items
~~~

Equivalent EBNF:

~~~text
items ::= item { "," item }
~~~

Both describe one or more comma-separated items, under the EBNF convention used above.

### 12.2. Non-Equivalence Example

~~~text
arguments ::= expression { "," expression }
~~~

If changed to:

~~~text
arguments ::= [ expression { "," expression } ]
~~~

the new grammar accepts an empty list, whereas the old grammar required at least one expression. This is a language change, not just a shorter way of writing it.

### 12.3. Preserving Semantics and AST Structure

Two grammars can accept the same strings yet produce different parse trees. If the AST differs, downstream processing may need changes.

For example, the old grammar had an additionTail nonterminal; the new grammar uses EBNF repetition. The parser may build the AST differently even for the same source string. Ensure the AST still accurately represents operands, order, and associativity.

When refactoring a grammar, verify:

- Has the set of valid inputs changed?
- Does each input produce an equivalent AST structure?
- Is expression evaluation order preserved?
- Do error messages still point to the right locations?
- Do the formatter, syntax highlighting, and editor tools need updates?

## 13. Process for Simplifying a Grammar

You can proceed through the following steps:

### Step 1: Collect Input Examples

Record valid DSL programs, invalid programs, and edge cases. Include simple expressions, nested constructs, empty lists, trailing separators, and operators.

### Step 2: Identify Rules and Dependencies

List nonterminals, terminals, and active rules. Diagram or record relationships among them to know where each rule is referenced.

### Step 3: Find Repetition and Unnecessary Rules

Inspect branches with identical structures, meaningless intermediate nonterminals, recursive lists, and overly long rules. Do not delete a rule before knowing its dependents.

### Step 4: Choose Appropriate Transformations

- Group common structures into clearly named nonterminals.
- Use EBNF for repetition and optionality if supported by the tool.
- Eliminate left recursion when required by the parser.
- Apply left factoring when shared prefixes hinder predictability.
- Separate operator precedence levels and specify associativity.
- Separate semantically distinct constructs even if they look similar.

### Step 5: Compare Accepted String Sets

Run previous examples through the new grammar. Verify that valid cases remain accepted and invalid cases remain intentionally rejected.

### Step 6: Inspect AST and Semantics

Check parse tree structure, operand ordering, block boundaries, and branch attachments. Verify that name resolution, type checking, and execution receive the right structure.

### Step 7: Update Documentation and Tooling

If the grammar changed syntax, update user guides, examples, parser, formatter, syntax highlighting, language server, and error messages.

### Step 8: Record Decisions

Document which rules changed, why, whether the change is compatible, and which version applies. This helps the team understand the rationale behind the new grammar structure.

## 14. Comprehensive Example: Simplifying a DSL Expression Grammar

Suppose a DSL initially has the grammar:

~~~text
expression ::= expression "+" expression
             | expression "-" expression
             | expression "*" expression
             | expression "/" expression
             | INTEGER
             | IDENTIFIER
             | "(" expression ")"
~~~

Issues:

- Direct left recursion may not suit a recursive descent parser.
- Does not express precedence between multiplication/division and addition/subtraction.
- Does not clearly express operator associativity.
- Base cases and operators are mixed in the same rule.

### 14.1. Splitting by Precedence Level

It can be refactored into:

~~~text
expression ::= additive

additive ::= multiplicative { ("+" | "-") multiplicative }

multiplicative ::= unary { ("*" | "/") unary }

unary ::= ("+" | "-") unary
        | primary

primary ::= INTEGER
          | IDENTIFIER
          | "(" expression ")"
~~~

The new grammar has the levels:

| Level | Role |
|---|---|
| expression | General entry point for expressions |
| additive | Addition and subtraction |
| multiplicative | Multiplication and division |
| unary | Unary plus or minus |
| primary | Literals, names, and parenthesized expressions |

### 14.2. How the New Grammar Parses Expressions

For:

~~~text
2 + 3 * 4
~~~

The additive level receives two multiplicative operands. The right operand is 3 * 4, processed at the multiplicative level first. Thus, the resulting tree corresponds to 2 + (3 * 4).

For:

~~~text
10 - 3 - 2
~~~

The loop in additive can build the tree from left to right, corresponding to (10 - 3) - 2. If right associativity is desired, a different rule is needed rather than using the same repetition pattern.

### 14.3. Extending Expressions with Comparisons and Logic

If the DSL supports comparisons, AND, and OR, levels can be added:

~~~text
expression ::= logicalOr

logicalOr ::= logicalAnd { "or" logicalAnd }

logicalAnd ::= comparison { "and" comparison }

comparison ::= additive [ comparator additive ]

comparator ::= "==" | "!=" | ">" | ">=" | "<" | "<="

additive ::= multiplicative { ("+" | "-") multiplicative }

multiplicative ::= unary { ("*" | "/") unary }

unary ::= ("not" | "+" | "-") unary
        | primary

primary ::= INTEGER
          | IDENTIFIER
          | "(" expression ")"
~~~

Lower levels in this chain are parsed first and become operands for higher levels. Consequently, multiplication has higher precedence than addition; addition has higher precedence than comparison; comparison has higher precedence than AND; and AND has higher precedence than OR.

This is an illustrative design. A real DSL might choose different precedence levels or disallow consecutive comparison chains. Rules must fit the domain's meaning and be documented.

## 15. Common Mistakes When Simplifying Rules

### 15.1. Over-Reduction

Merging distinct constructs into one generic rule can make the grammar hard to understand and force the parser to handle many exceptions. Keep separate nonterminals when they express different concepts.

### 15.2. Deleting Rules Still in Use

A seemingly redundant nonterminal might be referenced by the parser, documentation, tests, or other tools. Before deleting, map out dependency relationships.

### 15.3. Accidentally Allowing New Inputs

Changing a one-or-more list into an optional list can make empty constructs valid. Adding an optional trailing separator also expands the accepted input set.

### 15.4. Altering Operator Precedence

Lumping all operators into a single rule can change the parse tree. For subtraction, division, or exponentiation, grouping order directly affects results.

### 15.5. Confusing Left Recursion with Grammar Errors

Left recursion can fit LR parsers nicely. Eliminate it only when the parser in use does not support it or when a different structure is needed. Improper transformation can make the grammar harder to read or change the syntax tree.

### 15.6. Using EBNF with Inconsistent Notation

Documents may use curly braces for repetition or for literal blocks; some parser generators use different syntax. Do not mix notations from different variants without explanation.

### 15.7. Checking Only Whether the Parser Accepts or Rejects

A parser may still accept input yet build a different AST. Check tree structure, evaluation order, and downstream step behavior too.

## 16. Self-Check Exercises

### Exercise 1: Finding Redundant Rules

Given the grammar:

~~~text
statement ::= assignment | printStatement
assignment ::= IDENTIFIER "=" expression
printStatement ::= "print" expression
expression ::= INTEGER | IDENTIFIER
~~~

Identify which rules can be grouped or kept as-is. Explain why assignment and printStatement should not be merged merely because both contain expression.

### Exercise 2: Converting BNF to EBNF

Given:

~~~text
nameList ::= IDENTIFIER
           | IDENTIFIER "," nameList
~~~

Rewrite in EBNF and explain whether the list allows being empty.

### Exercise 3: Eliminating Left Recursion

Convert the rule:

~~~text
term ::= term "*" factor | factor
~~~

into a form suitable for a recursive descent parser. Explain the role of epsilon or repetition notation.

### Exercise 4: Left Factoring

Given:

~~~text
command ::= "open" IDENTIFIER
          | "open" IDENTIFIER "with" expression
~~~

Factor out the common prefix and rewrite in EBNF. State under what condition the with part is accepted.

### Exercise 5: Determining Operator Precedence

For the expression 4 + 5 * 2 - 3, determine the grouping order if multiplication has higher precedence than addition/subtraction and addition/subtraction are left-associative. Draw or describe the corresponding AST.

### Exercise 6: Checking Equivalence

Compare the two rules:

~~~text
list ::= item { "," item }
~~~

and:

~~~text
list ::= [ item { "," item } ]
~~~

Explain whether they accept the same set of strings and give one input accepted only by the second rule.

### Exercise 7: Planning a Refactoring

A DSL has a long expression grammar with all operators in a single rule, and the parser is encountering conflicts. Propose simplification steps, how to verify input sets before and after, and how to confirm the AST does not change unexpectedly.

## Conclusion

Simplifying grammar rules is the process of making a grammar clearer, less repetitive, and easier to process while preserving the exact constructs the DSL must support. Common techniques include factoring common parts, using EBNF repetition and optional notations, eliminating left recursion when required by the parser, left factoring, and separating operator precedence levels. Every transformation must be evaluated for accepted string sets, AST structure, associativity, and semantics. A good grammar is not necessarily the shortest grammar; it is one that accurately expresses the DSL's intent, suits the parser, and can be maintained by developers over the long term.
