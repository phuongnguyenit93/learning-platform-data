# Grammar Ambiguity

In designing a Domain-Specific Language (DSL), the grammar specifies how tokens combine into declarations, statements, and expressions. **Grammar ambiguity** occurs when a grammar allows at least one valid input string to have multiple different parse trees. In that case, the same program can be structured in multiple ways, leading to multiple interpretations or execution outcomes.

Grammar ambiguity is an issue in the language's structural specification. A parser might pick one parse using a precedence rule, yet the fact that the parser still runs does not prove the underlying grammar was unambiguous. For a DSL, the designer must decide which structure users intend to express, and then make the grammar or parsing policy reflect that decision openly and consistently.

## 1. Definition of Grammar Ambiguity

A formal grammar is called ambiguous if there exists at least one string in its language that has more than one parse tree. Equivalently, there exists a string with more than one leftmost derivation or more than one rightmost derivation.

Two things must be distinguished:

- A string can have multiple derivation sequences because independent nonterminals are replaced in different orders. That alone is not enough to conclude the grammar is ambiguous if those sequences produce the same parse tree.
- If the same string has two distinct parse trees, its syntactic structure is genuinely non-unique and the grammar is ambiguous.

For example, consider the expression grammar:

```text
Expression -> Expression "+" Expression
            | Expression "*" Expression
            | "(" Expression ")"
            | IDENTIFIER
```

The following string can be parsed in two ways:

```text
price + tax * rate
```

The first tree groups multiplication first:

```mermaid
flowchart TD
    A1[Expression: +] --> B1[price]
    A1 --> C1[Expression: *]
    C1 --> D1[tax]
    C1 --> E1[rate]
```

The second tree groups addition first:

```mermaid
flowchart TD
    A2[Expression: *] --> B2[Expression: +]
    B2 --> C2[price]
    B2 --> D2[tax]
    A2 --> E2[rate]
```

The first tree represents `price + (tax * rate)`, whereas the second represents `(price + tax) * rate`. The two structures can yield different results. If the DSL does not define precedence or grouping rules, authors cannot know for sure what an expression means.

## 2. Distinguishing Grammar Ambiguity from Related Issues

### 2.1. Grammar Ambiguity vs. Lexical Ambiguity

Lexical ambiguity occurs when the lexer has multiple ways to split a character sequence into tokens. For example, a DSL has operators `>` and `>=`; the lexer needs to recognize `>=` as a single token, usually via the longest-match rule.

Grammar ambiguity occurs after tokens have been created. If the lexer already produced the right token sequence `IDENTIFIER`, `+`, `IDENTIFIER`, `*`, `IDENTIFIER` yet the grammar permits two parse trees, that is grammar ambiguity.

The longest-match rule can solve certain tokenization issues, but it does not resolve precedence between addition and multiplication. The two layers must be designed separately.

### 2.2. Grammar Ambiguity vs. Semantic Ambiguity

Semantic ambiguity occurs when the syntactic structure is already unique yet the business meaning remains unclear. Example:

```text
apply discount 10
```

The parser can recognize this as a command applying a discount, yet the number `10` could mean 10 percent or 10 currency units if the DSL does not define types and units. This is a domain semantics problem.

A program can have both syntactic ambiguity and semantic ambiguity. However, fixing the grammar does not replace defining types, units, business rules, and timing of application.

### 2.3. Ambiguous Grammars vs. Parser Conflicts

A parser generator may report shift/reduce or reduce/reduce conflicts. Conflicts are a signal to investigate, yet they do not always prove a grammar is ambiguous. An unambiguous grammar may still fall outside the class handled by a specific parser with its current lookahead or configuration.

Conversely, a parser may use precedence or a default rule to choose one parse in an ambiguous grammar. The program then has a deterministic outcome under that parser, yet the grammar specification itself still permits multiple structures.

## 3. Common Sources of Ambiguity

### 3.1. Operators Without Clear Precedence

The following grammar is ambiguous:

```text
Expr -> Expr "+" Expr
      | Expr "*" Expr
      | NUMBER
```

For `2 + 3 * 4`, the grammar does not indicate whether multiplication or addition should be grouped first. Similarly, logical operators `and` and `or` also need a clear precedence order.

### 3.2. Same-Level Operators Without Defined Associativity

With the grammar:

```text
Expr -> Expr "-" Expr | NUMBER
```

the string `10 - 3 - 2` can be grouped as:

```text
(10 - 3) - 2
10 - (3 - 2)
```

If the DSL wants subtraction to be left-associative, it must specify and encode that in the grammar or parser policy. For certain operators like comparisons, a DSL may forbid consecutive chaining to prevent unclear interpretations.

### 3.3. Dangling Else

A classic example is nested `if` statements:

```text
if conditionA then
    if conditionB then approve
else reject
```

The `else` keyword could pair with the inner `if conditionB` or the outer `if conditionA`. If the grammar does not specify, the string has two parses.

### 3.4. Branches with a Common Prefix

A grammar may have alternatives starting with the same token:

```text
Statement -> IDENTIFIER "=" Expression
           | IDENTIFIER "(" ArgumentList ")"
```

Looking only at the first token, the parser cannot yet tell whether it is an assignment or a function call. A common prefix by itself does not necessarily make a grammar ambiguous; the next token can distinguish the two branches. However, if branches overlap or have compatible endings, they can produce multiple parses. Left factoring helps reorganize the grammar for easier predictive parsing.

### 3.5. Optional Constructs and Block Boundaries

Optional elements such as `else`, separators, semicolons, or nested blocks can cause a token to attach to multiple constructs. Inconsistent closing delimiters or allowing omitted separators in multiple places increases the likelihood of ambiguity.

For example, a DSL might allow property declarations both inside and outside a block without clear terminators. When two declarations sit adjacent, the parser may not know which property ends the current block.

## 4. Analyzing an Expression Example with Derivations

Revisit the grammar:

```text
Expr -> Expr "+" Expr
      | Expr "*" Expr
      | IDENTIFIER
```

For `a + b * c`, one leftmost derivation can produce addition at the root:

```text
Expr
=> Expr + Expr
=> a + Expr
=> a + Expr * Expr
=> a + b * c
```

Another leftmost derivation can produce multiplication at the root:

```text
Expr
=> Expr * Expr
=> Expr + Expr * Expr
=> a + b * c
```

In the second derivation, the `Expr` symbol on the left of multiplication is expanded into addition. Two leftmost derivations produce two distinct trees for the same string, so the grammar is ambiguous.

This is how to prove ambiguity for a specific grammar: merely exhibit one string and two distinct parse trees. Proving a grammar is unambiguous requires reasoning over all strings the grammar can generate, which is much harder.

## 5. Eliminating Ambiguity by Stratifying Precedence

A common approach is dividing expressions into multiple nonterminal symbols by precedence. For example, multiplication has higher precedence than addition:

```ebnf
Expression = Expression, "+", Term | Term ;
Term       = Term, "*", Factor | Factor ;
Factor     = "(", Expression, ")" | IDENTIFIER | NUMBER ;
```

In this grammar:

- `Expression` handles addition.
- `Term` handles multiplication.
- `Factor` handles basic values and parenthesized expressions.

Because `Expression` uses `Term` and `Term` uses `Factor`, multiplication is grouped inside before addition combines `Term`s.

An EBNF form without direct left recursion:

```ebnf
Expression = Term, { "+", Term } ;
Term       = Factor, { "*", Factor } ;
Factor     = "(", Expression, ")" | IDENTIFIER | NUMBER ;
```

In a recursive descent parser, loops can read operands sequentially and build a left-associative AST. For example, when reading `a - b - c`, the parser starts with `a`, then builds `Subtract(a, b)` followed by `Subtract(Subtract(a, b), c)`.

Note: writing a grammar in precedence levels settles how operators of different levels group, yet AST construction must still reflect the defined associativity. Do not rely purely on token order and build trees arbitrarily.

## 6. Specifying Associativity and Non-Associative Operators

Precedence decides how operators of different levels group; associativity decides how operators at the same level group.

| Associativity Type | Grouping | Example |
|---|---|---|
| Left | Left to right | `(a - b) - c` |
| Right | Right to left | `a = (b = c)` |
| Non-associative | Direct chaining disallowed | `a < b < c` rejected |

For subtraction, left associativity is usually suitable. For assignment, right associativity is commonly used if assignment expressions return values. For comparisons, a DSL may require `a < b and b < c` instead of allowing `a < b < c`.

If the parser generator supports precedence and associativity declarations, those declarations must be treated as part of the language specification. Documentation, parser, formatter, and IDE must use the same rules.

## 7. Resolving Dangling Else

There are several ways to eliminate `else` ambiguity.

### 7.1. Pairing with the Nearest If

A common convention pairs `else` with the nearest unmatched `if`. Under this convention:

```text
if a then
    if b then approve
    else reject
```

is interpreted as `else` belonging to `if b`.

This rule is easy to apply, though it must be documented clearly in the DSL reference.

### 7.2. Using Block-Ending Keywords

The DSL can require `end` for each block:

```text
if a then
    if b then
        approve
    else
        reject
    end
end
```

Each `end` closes one `if` construct, so boundaries do not rely on an implicit pairing rule.

### 7.3. Using Curly Braces

Another approach uses `{}`:

```text
if a {
    if b {
        approve
    } else {
        reject
    }
}
```

Block delimiters help both the parser and readers determine scope clearly. If a DSL uses indentation, it must define exact rules for how tabs, spaces, and blank lines affect structure.

### 7.4. Separating Matched and Unmatched Statements

Grammatically, `if` statements can be divided into forms with complete `else` pairs and forms missing `else`:

```text
Statement  -> Matched | Unmatched
Matched    -> IF Expr THEN Matched ELSE Matched | Other
Unmatched  -> IF Expr THEN Statement
            | IF Expr THEN Matched ELSE Unmatched
```

This split makes the grammar unambiguous under the convention that `else` pairs with the nearest `if`. However, it makes the grammar longer and harder to read. For small DSLs, block-ending keywords or curly braces are usually easier to understand.

## 8. Modifying the Grammar vs. Using Parser Directives

There are two common approaches to handling ambiguity: modifying the grammar, or keeping the grammar and adding parser rules.

### 8.1. Rewriting the Grammar

Rewriting the grammar expresses the desired structure directly in the specification. Expression stratification, splitting `matched`/`unmatched`, adding delimiters, or left factoring fall into this category.

The advantage is that structure is explained directly in the grammar and can be shared across multiple parsers or tools. The drawback is that the grammar can become longer, and sometimes the parse tree needs a transformation pass to build a convenient AST.

### 8.2. Declaring Precedence in a Parser Generator

Some parser tools allow declaring precedence levels and associativity for tokens. For example, the grammar can still be written:

```text
Expr -> Expr "+" Expr
      | Expr "*" Expr
      | IDENTIFIER
```

and then configured so `*` has higher precedence than `+`, with both left-associative. The parser generator uses that information to resolve certain shift/reduce conflicts.

This approach is concise and common in expression grammars. However, precedence directives are a parser-generator policy; maintainers must document them clearly and test so other tools do not apply a different interpretation.

### 8.3. Semantic Predicates and Contextual Information

Some DSLs need to consult a symbol table or data types to choose a parse. For example, a name might be interpreted as a type name or a variable name depending on prior declarations. The parser can use a semantic predicate or a semantic analysis step to decide.

This approach is useful when syntax genuinely depends on context, though it couples the parser more tightly to program state. Use it judiciously and keep semantic validation separate from the grammar when possible.

## 9. Generalized Parsers and Representing Multiple Parses

Not every system needs to eliminate all ambiguity at the parsing stage. Some generalized parsers can retain multiple parses in a shared structure, often called a parse forest or shared packed parse forest.

Algorithms such as Earley or GLR can handle broader classes of grammars and preserve parsing alternatives rather than immediately picking one branch. Downstream systems can use semantics, types, or context to prune invalid interpretations.

This approach is useful when grammars are large, syntax has many overlapping constructs, or natural-language-like inputs with multiple parses must be supported. However, it increases complexity: the number of parses can grow rapidly, error reporting becomes harder, and the disambiguation pass needs clear rules.

For configuration DSLs or business DSLs, it is usually better to design syntax so users have a single interpretation. Retain multiple parses only when intentionally required and backed by a reliable disambiguation mechanism.

## 10. PEG and Ordered Choice

Parsing Expression Grammars (PEG) use ordered choice. If a grammar writes `A / B`, the parser tries `A` first; if `A` succeeds, `B` is not chosen under that rule. Thus, branch order affects parsing.

PEG does not have multi-parse-tree ambiguity in the same sense as traditional CFGs, because ordered choice defines a specific trial order. However, branch ordering can allow a broad branch to shadow a specific branch, causing input to be recognized in a way the designer did not intend.

For example, if one branch matches any sequence starting with `IDENTIFIER`, placing it before a more specific branch can prevent the specific branch from ever being selected. Therefore, PEG still requires careful design and testing; ordered choice is a choice semantics, not proof that a DSL's expression is natural or easy to understand.

## 11. Grammar Ambiguity vs. Inherent Language Ambiguity

Distinguish between:

- **Ambiguous grammar:** a specific set of rules generates at least one string with multiple parse trees.
- **Inherently ambiguous language:** the formal language itself cannot be described by any unambiguous grammar within the grammar class under consideration.

An ambiguous grammar does not mean the language it generates is inherently ambiguous. For example, the expression grammar `Expr -> Expr + Expr | Expr * Expr | IDENTIFIER` is ambiguous, yet it can be rewritten into a precedence-stratified grammar to eliminate ambiguity.

In formal language theory, there exist context-free languages that are inherently ambiguous. This means no unambiguous context-free grammar exists for them. In practical DSLs, this case is rare; most issues come from grammar design and can be resolved by clarifying syntax or constraining constructs.

## 12. Can You Automatically Prove a Grammar Is Unambiguous?

For an arbitrary context-free grammar, the problem of deciding whether the grammar is ambiguous is undecidable. Therefore, no general algorithm exists that always terminates and returns an exact yes/no answer for every context-free grammar.

That does not mean development teams cannot control ambiguity. You can:

- Prove a specific grammar unambiguous by structural analysis or induction over parse trees.
- Choose a grammar class with deterministic parsing properties, such as an LR grammar suited for an LR parser.
- Use grammar analysis tools to detect conflicts within the supported parser class.
- Write tests for confusing strings and verify the expected AST.
- Restrict syntax to eliminate cases with multiple interpretations.

Testing many examples is helpful, yet it does not prove a grammar is unambiguous for all inputs. It only verifies the tested cases. For critical DSLs, combine specification, grammar reasoning, and automated testing.

## 13. Process for Handling Ambiguity in a DSL

When you discover the parser has multiple parses or users interpret syntax differently, follow these steps:

1. **Collect the ambiguous string:** save a minimal example demonstrating the issue.
2. **Inspect tokens:** verify the lexer produced the expected token sequence; if wrong, fix it at the lexical layer.
3. **Construct the parse trees:** identify the different structural parses the grammar permits.
4. **Determine intended meaning:** consult domain users to decide the right interpretation.
5. **Choose a resolution:** modify the grammar, add delimiters, specify precedence/associativity, or apply an intentional parser rule.
6. **Check impact:** see whether existing programs change trees or lose validity.
7. **Update specification and tooling:** synchronize parser, formatter, IDE, documentation, and error messages.
8. **Add regression tests:** keep the ambiguous string and related variants in the test suite.

Prefer resolutions that DSL authors can see directly in the code. If a parser silently chooses a branch based on internal details, users will struggle to predict results.

## 14. Testing Ambiguity and Parser Consistency

A grammar test suite should cover the following groups:

- **Mixed expressions:** multiple operators across different and identical precedence levels, with and without parentheses.
- **Nested statements:** `if`, `else`, nested blocks, and terminating delimiters.
- **Common prefixes:** function calls, assignments, and declarations with similar openings.
- **Lists and optional parts:** empty lists, single elements, multiple elements, trailing commas.
- **Names and keywords:** names matching keywords, escaped names, and contextual keywords.
- **Invalid inputs:** verify the parser rejects and points to the right error location.

For every important string, check the parse tree or AST, not just whether the parser accepts the input. Two parses might happen to reduce to the same value in one specific test case, yet the syntactic structure still needs to be right.

If the system uses a generalized parser, check the number of parse trees or the parse forest structure for selected examples. If using a deterministic parser, verify that precedence directives or priority rules apply as expected.

## 15. Impact of Ambiguity on DSL Tooling

Ambiguity does not affect only the runtime. It also impacts:

- **Formatter:** may insert parentheses or line breaks according to a structure different from the author's intent.
- **Syntax highlighting:** may highlight a word as a keyword when it is actually an identifier.
- **IDE and autocomplete:** suggestions vary depending on how the parser interprets incomplete code.
- **Refactoring:** renaming or moving constructs can affect the wrong AST node if interpretation is non-unique.
- **Error messages:** the parser may point to an error far from the root cause because it took an unintended parse branch.
- **Code generation and optimization:** two different trees can produce different behaviors or generated code.

Therefore, tools must share the same grammar specification and parsing policy. Do not let the formatter or IDE interpret a separate syntax from the runtime.

## 16. Comprehensive Example: Approval Condition DSL

Suppose a DSL allows writing:

```text
rule "approve-order" {
    when customer.isVerified
         and order.total >= 1000000
         or customer.isPremium
    then approve order
}
```

If `and` and `or` have no precedence, the condition can be interpreted in two ways:

```text
(customer.isVerified and order.total >= 1000000)
or customer.isPremium
```

or:

```text
customer.isVerified
and (order.total >= 1000000 or customer.isPremium)
```

The two interpretations can lead to different approval decisions. There are two design options:

1. Specify that `and` has higher precedence than `or` and document it clearly in the specification.
2. Require authors to use parentheses to indicate condition grouping.

If policy requires that the customer be verified and also either have a large enough order total or be a Premium customer, the clear way to write it is:

```text
when customer.isVerified
     and (order.total >= 1000000 or customer.isPremium)
```

The parser builds an AST with `and` at the root and an `or` node on the right branch. Semantic analysis then checks that `isVerified` and `isPremium` are booleans, `order.total` has an appropriate currency type, and `approve` is a valid action in the rule context. Thus, the grammar defines expression grouping while semantic analysis validates types and domain rules.

## 17. Design Principles to Minimize Ambiguity

An easy-to-understand DSL should follow these principles:

- **Publish precedence and associativity:** do not leave users guessing how operators group.
- **Use consistent block delimiters:** choose curly braces, end keywords, or indentation with clear rules.
- **Limit overlapping constructs:** avoid letting the same token sequence start multiple statement forms without a stable way to distinguish them.
- **Separate syntax and semantics:** let the grammar describe form while semantic analysis checks names, types, and domain rules.
- **Name symbols clearly:** the grammar and AST should reflect the concepts of the DSL.
- **Document parser policies:** precedence, ordered choice, semantic predicates, and conflict resolution rules should be recorded.
- **Keep tooling unified:** parser, formatter, IDE, and runtime must rely on the same syntactic semantics.
- **Test confusing cases:** preserve examples as regression tests when the grammar evolves.

Grammar ambiguity occurs when a string can yield multiple distinct parse trees. To control it, designers must determine the intended interpretation, express it via clear production rules or parser policies, and verify the AST and behavior with concrete examples. A DSL with a predictable grammar helps users write programs with stable meaning while helping the parser and development tools coordinate consistently as the language grows.
