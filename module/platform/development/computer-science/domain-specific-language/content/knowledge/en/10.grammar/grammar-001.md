# Production Rules

In a Domain-Specific Language (DSL), a **production rule** is a rule that describes a syntactic construct that can be formed from smaller components. The set of production rules defines the grammar of the DSL: they specify what declarations a program may contain, how expressions are combined, where blocks begin and end, and which token sequences are considered valid.

Production rules form the foundation for building parsers and syntax documentation. When a grammar is clearly specified, a parser can transform text into a parse tree or an abstract syntax tree (AST), and users can know which rules govern how a construct is written. Production rules define syntactic form; business meaning, data types, and domain-model-dependent conditions are typically checked in the subsequent semantic analysis phase.

## 1. Formal Grammars and Production Rules

A formal grammar can be described as a four-tuple:

\[
G = (N, \Sigma, P, S)
\]

Where:

- \(N\) is the set of nonterminals, used to name syntactic constructs.
- \(\Sigma\) is the set of terminals, usually corresponding to tokens produced by the lexer.
- \(P\) is the set of productions, describing how a nonterminal can be replaced.
- \(S\) is the start symbol, representing the top-level construct that the parser needs to recognize.

A production rule typically has the form:

\[
A \rightarrow \alpha
\]

Here, \(A\) is a nonterminal and \(\alpha\) is a sequence of terminal or nonterminal symbols. The arrow means that the construct on the left-hand side can be expanded into the sequence of components on the right-hand side.

Example:

```text
Assignment -> Identifier "=" Expression
```

This rule states that an assignment consists of an identifier name, an equals sign, and an expression. `Assignment` and `Expression` are nonterminals; `Identifier` can be a token type; `"="` is a specific terminal token.

A grammar may have multiple rules for the same left-hand symbol. Each rule describes a different valid form. The parser uses those rules to determine the structure of the input.

## 2. Terminal and Nonterminal Symbols

### 2.1. Terminal Symbols

Terminal symbols are units that are not further replaced by production rules during parsing. In a DSL, they are typically tokens such as:

- Keywords: `service`, `rule`, `when`, `then`.
- Operators: `=`, `+`, `>=`, `and`.
- Delimiters: `{`, `}`, `(`, `)`, `,`.
- Data tokens: `IDENTIFIER`, `STRING`, `INTEGER`.

A `STRING` token can represent many different lexemes such as `"catalog"` or `"payment"`. The grammar usually only needs to refer to the token type, while the lexer is responsible for recognizing the string contents.

### 2.2. Nonterminal Symbols

Nonterminal symbols name constructs that can consist of multiple components. For example:

- `Program`: the entire program.
- `Declaration`: a declaration.
- `ServiceDeclaration`: a service declaration.
- `Property`: a configuration property.
- `Expression`: an expression.
- `FunctionCall`: a function call.

Nonterminals give the grammar a hierarchical structure. Instead of enumerating every possible token sequence, the designer describes how smaller constructs combine into larger ones.

### 2.3. Distinguishing Tokens from Grammar Symbols

A name like `Identifier` may be treated as a token produced by the lexer, whereas `Expression` is a syntactic construct built by the parser from multiple tokens. A specification must use consistent notation: for example, using uppercase for token names and construct names, while placing literal keywords in double quotes.

## 3. Grammar Example for a Service Declaration DSL

Suppose a DSL allows describing a service with a replica count and a network port:

```text
service "catalog" {
    replicas = 3
    port = 8080
}
```

The grammar can be described in EBNF as follows:

```ebnf
Program             = { ServiceDeclaration } ;
ServiceDeclaration  = "service", STRING, "{",
                      { Property }, "}" ;
Property            = ReplicasProperty | PortProperty ;
ReplicasProperty    = "replicas", "=", INTEGER ;
PortProperty        = "port", "=", INTEGER ;
```

How to read it:

- `Program` consists of zero or more service declarations.
- `ServiceDeclaration` starts with the keyword `service`, followed by a name string and a configuration block.
- The block may contain zero or more `Property` items.
- `Property` may be a replicas property or a port property.
- Both `ReplicasProperty` and `PortProperty` require an integer token after the `=` sign.

This grammar describes the syntactic structure. It does not specify that `replicas` must be greater than 0, that `port` must be between 1 and 65535, or whether service names may be duplicated. Those conditions belong to semantic validation or domain rules.

## 4. Reading and Writing Production Rules

There are several notations for representing production rules. Two common forms are BNF and EBNF.

### 4.1. BNF

BNF (Backus–Naur Form) uses substitution rules. A simple example:

```text
<expression> ::= <term> | <expression> "+" <term>
<term>       ::= <number> | "(" <expression> ")"
<number>     ::= <digit> | <digit> <number>
<digit>      ::= "0" | "1" | "2" | "3" | "4"
               | "5" | "6" | "7" | "8" | "9"
```

The symbol `::=` is usually read as “is defined as”. The `|` symbol denotes choice: the left-hand side can be replaced by one of the alternatives on the right-hand side.

### 4.2. EBNF

EBNF (Extended BNF) adds shorthand notation to make choices, optional parts, and repetition easier to read. A common convention is:

| Symbol | Meaning | Example |
|---|---|---|
| `=` or `::=` | Defines a rule | `Expr = Term ;` |
| `\|` | Chooses one of multiple alternatives | `Sign = "+" \| "-" ;` |
| `[ ... ]` | Optional part, appearing zero or one time | `[ "." Fraction ]` |
| `{ ... }` | Repeated part, appearing zero or more times | `{ "," Identifier }` |
| `( ... )` | Grouping of components | `("+" \| "-")` |
| `;` | Ends a rule in many EBNF variants | `Number = Digit ;` |

EBNF notation has many variants across documentation and tools. A DSL specification should explicitly state the convention in use so readers do not mistake square brackets or curly braces for actual tokens of the language.

For example, a parameter list can be written as:

```ebnf
ParameterList = Parameter, { ",", Parameter } ;
```

This rule requires at least one `Parameter`, followed optionally by more parameters, each preceded by a comma. If an empty list is allowed, it should be written as:

```ebnf
ParameterList = [ Parameter, { ",", Parameter } ] ;
```

The difference between the two rules is important: the first rule does not accept an empty list; the second rule does.

## 5. Choice and Repetition in Production Rules

A construct often has multiple variants. Production rules allow describing them using choice and repetition.

### 5.1. Choice

For example, a declaration type can be a service or a task:

```ebnf
Declaration = ServiceDeclaration | TaskDeclaration ;
```

The parser recognizes one of the two forms based on the leading token or the subsequent structure.

### 5.2. Optional Parts

A service can have an optional environment label:

```ebnf
ServiceDeclaration = "service", STRING,
                     [ "environment", STRING ],
                     "{", { Property }, "}" ;
```

If the `environment` part is absent, the declaration is still valid under this rule.

### 5.3. Repetition

A block can contain multiple properties:

```ebnf
ServiceBody = "{", { Property }, "}" ;
```

The `{ Property }` notation in EBNF means that `Property` repeats zero or more times. It differs from the curly braces `{` and `}` that are actual tokens of the DSL, even though they share the same character shape. When writing documentation, this distinction should be explained.

## 6. Recursion in Production Rules

Recursion allows a construct to contain itself, directly or indirectly. This is an important mechanism for describing nested expressions, nested blocks, and lists of arbitrary length.

### 6.1. Direct Recursion

A rule has direct recursion when the left-hand symbol appears immediately on the right-hand side:

```text
List -> Item
List -> Item "," List
```

This rule describes a list with one or more elements. An equivalent, more readable EBNF form is:

```ebnf
List = Item, { ",", Item } ;
```

### 6.2. Indirect Recursion

Indirect recursion occurs when a symbol leads through a chain of rules back to itself:

```text
A -> B
B -> C
C -> A | "x"
```

Here, `A` leads to `B`, `B` leads to `C`, and `C` can lead back to `A`.

### 6.3. Recursion for Expressions

An expression grammar can use recursion to represent nested operations:

```text
Expression -> Expression "+" Term | Term
Term       -> Term "*" Factor | Factor
Factor     -> NUMBER | "(" Expression ")"
```

This structure places multiplication at the `Term` level and addition at the `Expression` level, thereby expressing precedence. However, the first two rules have direct left recursion, which requires attention when using recursive descent or LL parsers.

## 7. Left Recursion and Transformations

Left recursion occurs when a symbol can derive a sequence beginning with itself, for example:

```text
Expression -> Expression "+" Term | Term
```

In a recursive descent parser written directly from this rule, the parsing function for `Expression` may call itself immediately without consuming any token, leading to infinite recursion.

A common transformation is to factor the repeating part into a tail symbol:

```ebnf
Expression      = Term, ExpressionTail ;
ExpressionTail  = ("+" | "-"), Term, ExpressionTail | ε ;
Term            = Factor, TermTail ;
TermTail        = ("*" | "/"), Factor, TermTail | ε ;
Factor          = NUMBER | "(", Expression, ")" ;
```

Here, `ε` (epsilon) denotes the empty string, meaning the tail may be omitted. An EBNF variant can write the tail using `{ ... }`:

```ebnf
Expression = Term, { ("+" | "-"), Term } ;
Term       = Factor, { ("*" | "/"), Factor } ;
Factor     = NUMBER | "(", Expression, ")" ;
```

When implementing the parser, a loop can construct left-associative expressions. Merely changing the grammar form without constructing the AST properly can alter associativity; the parser must combine operands in order to preserve the intended semantics.

Not every parser requires eliminating left recursion. Some LR parsers handle left recursion naturally and often use it to describe left-associative operator chains. Whether to transform depends on the chosen parser algorithm.

## 8. Production Rules and Operator Precedence

Production rules can encode precedence by splitting expressions into multiple levels. For example:

```ebnf
Expression  = OrExpression ;
OrExpression = AndExpression, { "or", AndExpression } ;
AndExpression = CompareExpression, { "and", CompareExpression } ;
CompareExpression = AddExpression,
                    [ CompareOperator, AddExpression ] ;
AddExpression = MultiplyExpression,
                { ("+" | "-"), MultiplyExpression } ;
MultiplyExpression = Primary,
                     { ("*" | "/"), Primary } ;
Primary = NUMBER | IDENTIFIER | "(", Expression, ")" ;
CompareOperator = "==" | "!=" | "<" | "<=" | ">" | ">=" ;
```

Lower levels in the tree are invoked by higher levels. Because `MultiplyExpression` sits below `AddExpression`, multiplication and division are grouped before addition and subtraction. `AndExpression` sits below `OrExpression`, so `and` is grouped before `or`.

The `CompareExpression` rule in this example allows at most one comparison in a chain. Therefore, the expression `a < b < c` is not accepted under this rule. If the DSL wants to support chained comparisons, clear semantics must be defined and the grammar updated accordingly.

Precedence does not automatically determine associativity for all operators. For operators at the same level, repetition structures and AST construction must agree on left or right associativity. If an operator is non-associative, the grammar should restrict the number of occurrences or semantic analysis must reject invalid chains.

## 9. From Production Rules to Derivations

Derivation is the process of applying production rules to replace a nonterminal with the right-hand side of a matching rule. A final string consisting solely of terminal symbols is called a string generated by the grammar.

Consider the simple grammar:

```text
Assignment -> Identifier "=" Number
Number     -> Digit | Digit Number
Digit      -> "0" | "1" | "2" | ... | "9"
```

We can derive the string:

```text
count = 42
```

An illustrative sequence of derivation steps:

```text
Assignment
=> Identifier "=" Number
=> "count" "=" Number
=> "count" "=" Digit Number
=> "count" "=" "4" Number
=> "count" "=" "4" Digit
=> "count" "=" "4" "2"
```

At each step, a nonterminal is replaced by the right-hand side of a rule. When no nonterminals remain, we obtain the complete token sequence.

### 9.1. Leftmost and Rightmost Derivations

- **Leftmost derivation:** at each step, replaces the leftmost nonterminal.
- **Rightmost derivation:** at each step, replaces the rightmost nonterminal.

Both approaches can produce the same final string if the grammar is unambiguous, though the order in which rules are applied differs. This concept is useful when studying top-down and bottom-up parsers.

### 9.2. The Language Generated by a Grammar

The language of a grammar \(G\), denoted \(L(G)\), is the set of all strings consisting solely of terminal symbols that can be derived from the start symbol \(S\). In other words, production rules define the set of syntactically valid programs.

A DSL needs to choose an appropriate start symbol, typically `Program`, so the parser knows the starting point and the top-level construct it must recognize.

## 10. Parse Trees and ASTs

A string can be derived according to the rules and form a parse tree. Each node in the tree corresponds to a grammar symbol; child nodes reflect the right-hand side used in the production rule.

For example, for the expression `2 + 3 * 4`, the parse tree has the structure:

```mermaid
flowchart TD
    A[Expression] --> B[Term: 2]
    A --> C[+]
    A --> D[Term]
    D --> E[Factor: 3]
    D --> F[*]
    D --> G[Factor: 4]
```

An AST typically omits auxiliary nodes such as parentheses or intermediate symbols not needed by later stages, retaining meaningful constructs such as addition and multiplication. For example, the AST might be an `Add` node with two children: the number `2` and a `Multiply` node containing `3` and `4`.

The parser produces either a parse tree or an AST depending on the architecture. Semantic analysis then checks types, names, scopes, and domain rules on this structure. The backend can use the checked AST or another intermediate representation for execution or code generation.

## 11. Production Rules for Lists and Nested Structures

Lists and nested blocks are common components in DSLs. Production rules need to explicitly show whether a list can be empty, how elements are separated, and whether a trailing separator is permitted.

Example property list:

```ebnf
PropertyList = [ Property, { ";", Property } ] ;
```

This rule allows an empty list and uses a semicolon to separate properties. If the DSL does not allow an empty list, omit the square brackets:

```ebnf
PropertyList = Property, { ";", Property } ;
```

A block can nest by letting `Block` contain `Statement`, where a `Statement` can itself be a `Block`:

```ebnf
Block      = "{", { Statement }, "}" ;
Statement  = Assignment | IfStatement | Block ;
Assignment = IDENTIFIER, "=", Expression, ";" ;
IfStatement = "if", Expression, Block, [ "else", Block ] ;
```

This recursive structure allows a block to contain other blocks at multiple levels. The parser needs to handle matching opening and closing delimiters to determine the scope of each block.

## 12. Production Rules Do Not Replace Semantic Checks

A grammar can verify that a property is written in the form `replicas = INTEGER`, but it does not necessarily determine whether that integer is valid for the domain. A program can be syntactically correct yet semantically invalid.

| Rule | Appropriate Handling Layer | Example |
|---|---|---|
| A declaration starts with `service` | Syntax | Recognizing a service construct |
| A property has the form name, `=`, value | Syntax | `replicas = 3` |
| The `replicas` value must be greater than 0 | Semantics/domain | Rejecting `replicas = 0` if policy requires a positive number |
| Service names must be unique | Semantics | Disallowing two services with the same name |
| References must point to an existing service | Semantics | `depends_on = "missing"` |
| The user has permission to deploy the service | Runtime/policy | Checking permissions at execution time |

Some simple constraints can be placed in tokens or production rules, but trying to encode every data constraint into the grammar usually makes the grammar complex and hard to maintain. It is better to let the grammar describe structure while semantic analysis validates conformance to the domain model.

## 13. Production Rules and Parser Choice

The same language can be parsed using different parser strategies. The grammar form and the parser algorithm must be compatible.

### 13.1. Top-Down Parsers

A top-down parser starts from the start symbol and attempts to expand nonterminals to match input tokens. Recursive descent is a common implementation. Grammars are typically organized so the parser can decide which rule to use based on a few lookahead tokens.

LL grammars usually need to avoid direct left recursion and may require left factoring if multiple alternatives start with the same token sequence.

### 13.2. Bottom-Up Parsers

A bottom-up parser starts from input tokens and gradually combines them into larger constructs up to the start symbol. LR parsers are a common example. Many left-recursive grammars can be handled naturally by LR parsers.

### 13.3. Parser Conflicts

A parser generator may report shift/reduce or reduce/reduce conflicts. Conflicts can stem from an ambiguous grammar, or because the grammar does not fit the parser class or lacks sufficient lookahead information. The designer should investigate the cause rather than merely adding a precedence rule to silence the warning.

If the tool supports precedence and associativity declarations, those settings must reflect the DSL specification and be tested with potentially confusing expressions.

## 14. Left Factoring and Rule Predictability

Left factoring is a grammar transformation technique that extracts the common prefix of multiple rules. This technique is useful for top-down parsers when alternatives begin with the same token.

Example initial grammar:

```text
Statement -> "identifier" "=" Expression
           | "identifier" "(" ArgumentList ")"
```

Both branches begin with `identifier`. The common part can be factored out:

```text
Statement -> "identifier" StatementTail
StatementTail -> "=" Expression
               | "(" ArgumentList ")"
```

After recognizing `identifier`, the parser reads the next token to decide whether it is an assignment or a call. Extracting the prefix makes the grammar better suited for predictive parsers and reduces backtracking.

Left factoring does not change the generated language when performed correctly, though it can change the shape of the parse tree. If the AST needs distinct structures for assignment and function call, the parser or an AST transformation step needs to reconstruct the corresponding nodes.

## 15. How to Design a Set of Production Rules for a DSL

A grammar can be built layer by layer from high-level constructs down to details:

1. **Choose the start symbol:** typically `Program`, `Document`, or `Module`.
2. **List top-level constructs:** declarations, definitions, rules, blocks, or statements.
3. **Identify tokens:** keywords, names, numbers, strings, operators, and delimiters.
4. **Write rules for each construct:** use nonterminals with clear, meaningful names.
5. **Describe choices and repetition:** decide on empty lists, optional parts, and element counts.
6. **Design expressions in layers:** specify precedence, associativity, and parentheses.
7. **Review recursion:** check for left recursion, indirect recursion, and parser predictability.
8. **Separate semantic checks:** avoid putting runtime-data-dependent rules into the grammar unnecessarily.
9. **Create derivation examples:** show which rules generate a sample program.
10. **Test edge cases:** nested structures, empty lists, prefix-overlapping choices, and invalid inputs.

Symbol names should reflect the concepts they describe. `ServiceDeclaration` is easier to understand than `Rule7`, and `ExpressionTail` indicates the role of the trailing part of an expression. Good names allow the specification and parser code to be read together.

## 16. Testing Grammars and Production Rules

A grammar needs a test suite covering both valid and invalid programs.

### 16.1. Acceptance and Rejection Tests

For each rule, create at least one valid example. Also create invalid examples such as missing required tokens, wrong delimiters, misplaced blocks, or missing components in an expression.

For example:

```text
service "catalog" {
    replicas = 3
}
```

is valid according to the illustrative grammar; whereas:

```text
service "catalog" {
    replicas 3
}
```

is invalid because the `=` token is missing according to the `ReplicasProperty` rule.

### 16.2. Testing AST Structure

Beyond verifying that the parser accepts the input, check that the resulting tree has the expected structure. For `2 + 3 * 4`, the AST should have multiplication as a child of addition according to the precedence rules.

### 16.3. Testing Recursion and Input Size

Deeply nested structures or long lists can cause the parser to consume significant memory or stack space. Test depth, input size, and error reporting when supported limits are exceeded.

### 16.4. Regression Testing

When adding new rules, re-run old examples to detect cases where a string previously had one parse interpretation but is now understood differently. Grammar changes can be breaking changes even if programs still compile.

## 17. Managing Grammar Changes

Production rules are part of the language contract. When adding or modifying rules, consider the impact on existing programs, parsers, formatters, syntax highlighting, documentation, and code generators.

A change can:

- Allow a new syntactic form.
- Make an old sequence invalid.
- Change operator precedence or associativity.
- Introduce new conflicts in the parser generator.
- Turn a word that was previously an identifier into a reserved keyword.

Therefore, a DSL may need grammar versioning or a compatibility policy. When changes have significant impact, provide warnings, migration tools, or migration guides. A standard grammar test suite helps verify behavior across versions.

## 18. Comprehensive Example: Grammar for a Workflow DSL

Suppose a DSL describes a workflow consisting of steps, where each step can depend on other steps:

```text
workflow "release" {
    task "compile" {}
    task "test" {
        depends_on = ["compile"]
    }
    task "publish" {
        depends_on = ["test"]
    }
}
```

A simplified EBNF grammar:

```ebnf
Program          = WorkflowDeclaration ;
WorkflowDeclaration = "workflow", STRING,
                      "{", { TaskDeclaration }, "}" ;
TaskDeclaration  = "task", STRING,
                   "{", [ DependsOn ], "}" ;
DependsOn        = "depends_on", "=", "[",
                   STRING, { ",", STRING }, "]" ;
```

This grammar requires each task to have a block; the block can be empty or contain `DependsOn`. Under the current rules, if `DependsOn` is present, the list must contain at least one string. If the DSL wants to allow an empty list, the corresponding rule must be updated.

The parser can produce an AST consisting of `WorkflowDeclaration` containing a list of `TaskDeclaration` nodes; each task has a name and a dependency list. Afterward, semantic analysis checks whether task names are unique, whether the names in `depends_on` exist, and whether the dependency graph contains cycles. Those checks are not solved by production rules alone.

This example illustrates the role of each layer: production rules define the form of the workflow; the parser builds the structure; semantic analysis checks the validity of domain relationships; and the runtime or backend executes the steps in dependency order.

Production rules are the tool for precisely describing how a DSL is structured. By defining terminal symbols, nonterminal symbols, choices, repetition, recursion, and a start symbol, designers create a grammar that parsers can process and users can learn. When combined with precedence rules, AST structures, semantic checks, and a test suite, a DSL can evolve while maintaining a clear and consistent syntax.
