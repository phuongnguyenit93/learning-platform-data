# Longest Match Rule

In *lexical analysis* of a DSL (*Domain-Specific Language*), the lexer reads source text and divides it into tokens such as keywords, identifiers, numbers, strings, operators, and delimiters. An important problem arises when the same sequence of characters can start multiple different token types or match multiple tokens of different lengths.

The **longest match rule** (*maximal munch* or *longest-match rule*) requires the lexer, at the current position, to choose the valid token with the longest match according to the language's lexical rules. After choosing the token, the lexer continues from the character immediately following that token.

For example, if a DSL has operators `>`, `>=`, `=`, `==` and the input is:

```text
total >= limit
```

the lexer must recognize `>=` as a single token instead of splitting it into `>` and `=`. Similarly, for `==`, the lexer selects the two-character operator rather than two separate `=` tokens.

This rule makes tokenization consistent and predictable. However, it only resolves how to choose a token at a given position; it does not replace the grammar, semantic analysis, or operator precedence rules.

## 1. Tokens and Matched Slices

A token is a lexical unit that the parser receives from the lexer. Each token typically has a kind, the original text slice (*lexeme*), a parsed value if needed, and a source location.

DSL example:

```text
if score >= 90 then award = true
```

The lexer can produce the token sequence:

```text
KEYWORD("if")
IDENTIFIER("score")
GREATER_EQUAL(">=")
NUMBER("90")
KEYWORD("then")
IDENTIFIER("award")
EQUALS("=")
BOOLEAN("true")
```

The original text slice corresponding to a token is called its lexeme. For example, the lexeme of the `GREATER_EQUAL` token is `>=`.

At a position in the source, multiple token rules may match a prefix simultaneously. The lexer needs a consistent way to decide token boundaries. Maximal munch is the standard rule for doing so.

## 2. Stating the Longest Match Rule

Suppose the lexer is at position `i` in the source string. Let `M` be the set of slices starting at `i` that are accepted by at least one token rule. The longest match rule picks the slice with the largest number of characters or input units according to the lexer's model.

Briefly stated:

1. Start at the current character.
2. Keep reading as long as the input prefix under consideration can still form a valid token.
3. Remember the farthest point accepted by a token rule.
4. When unable to continue, emit the token corresponding to the farthest accepting point.
5. Advance the cursor to immediately after the chosen token and repeat.

For example, if valid operators are `:`, `::`, and `::=`, the input `::=` must be recognized as a single `::=` token because that is the longest valid match starting at the current position.

### 2.1. Example with comparison operators

Suppose a DSL defines:

| Token | Lexeme |
|---|---|
| `LESS` | `<` |
| `LESS_EQUAL` | `<=` |
| `SHIFT_LEFT` | `<<` |
| `SHIFT_LEFT_ASSIGN` | `<<=` |

Inputs are analyzed as follows:

| Input at current position | Selected token | Reason |
|---|---|---|
| `<` | `LESS` | Only one valid character |
| `<=` | `LESS_EQUAL` | Longer than `<` |
| `<<` | `SHIFT_LEFT` | Longer than `<` and matches all two characters |
| `<<=` | `SHIFT_LEFT_ASSIGN` | Longest among valid tokens starting with `<<` |

If the lexer immediately picks `<` as soon as it recognizes it, it could split `<<=` into `<`, `<`, `=` and lose the meaning of the longer operator.

### 2.2. The lexer does not need to read the entire file

Longest match only needs to look far enough to determine the longest valid token starting at the current position. Lexers usually use finite-state machines to know whether a match can still continue. Once past the last accepting point with no valid continuation left, the lexer emits the recorded token.

In some cases, the lexer must read a few extra characters and then rewind to the *last accepting position*. This is controlled lookahead and backtracking, which does not mean the parser must re-parse the entire input.

## 3. Why Is Longest Match Needed?

If a DSL has tokens whose lexemes are prefixes of other tokens, the lexer needs a rule to avoid selecting the shorter token too early.

Example:

```text
=
==
!=
>=
->
::
```

Multi-character tokens are often built from single symbols that also carry their own meaning. Maximal munch lets the lexer recognize the longer token whenever the entire match is valid.

This rule brings several benefits:

- **Consistent token boundaries:** the same input string is split into tokens according to a deterministic rule.
- **Supports operators with common prefixes:** `>` and `>=`, or `=` and `==`, are not split erroneously.
- **Reduces reliance on manual check ordering:** the lexer does not always have to test every long token before every short token via an error-prone if/else list.
- **Fits DFAs well:** can be implemented efficiently via a finite-state machine generated from lexical rules.
- **Easy lexical extensibility:** longer tokens with common prefixes can be added if allowed by the spec and precedence rules are clearly defined.

Maximal munch does not automatically make a grammar unambiguous. It only determines how the lexer picks lexemes; the parser still handles token structure according to the grammar.

## 4. Longest Match and Keywords vs. Identifiers

A common case is when keywords also match the identifier rule.

Suppose identifiers are described by:

```regex
[A-Za-z_][A-Za-z0-9_]*
```

and `if` is a keyword. The string `if` matches both the identifier rule and the keyword rule. The string `ifx` matches the identifier rule across all three characters.

A common implementation is:

1. The lexer recognizes the full longest identifier sequence.
2. After reading the lexeme, look it up in a keyword table.
3. If the lexeme matches a reserved keyword, emit the keyword token.
4. Otherwise, emit an identifier token.

Example:

| Lexeme | Result |
|---|---|
| `if` | `IF` |
| `ifx` | `IDENTIFIER("ifx")` |
| `if_1` | `IDENTIFIER("if_1")` |
| `while` | `WHILE` if it is a keyword |
| `whileCount` | `IDENTIFIER("whileCount")` |

If the lexer splits `ifx` into `IF` followed by `IDENTIFIER("x")`, it chose the shorter prefix instead of the longest identifier.

### 4.1. Reserved keywords

With *reserved keywords*, a specific lexeme cannot be used as an ordinary identifier name. For instance, `if` is always the `IF` token.

Recognizing an identifier and then looking up a keyword table is a common implementation because keywords normally follow the same character rules as identifiers.

### 4.2. Contextual keywords

Some DSLs use *contextual keywords*. A word like `where` might be an identifier in one position yet a keyword in another.

In that case, the lexer can emit `IDENTIFIER("where")`, and the parser or a subsequent stage decides its role based on context. This is a separate design choice; maximal munch still picks the entire lexeme `where` when it is the longest identifier match.

### 4.3. Precedence when lengths are equal

Maximal munch decides which token has the longest lexeme. However, if two rules accept the exact same slice of the same length, the lexer needs an additional *tie-breaking* rule.

For example, both the `IDENTIFIER` rule and the `IF` keyword rule match the string `if` exactly. Both rules have the same length. The lexer can:

- Prioritize keyword tokens via a keyword table.
- Prioritize the rule declared earlier in the lexer generator.
- Emit an identifier and re-classify via a keyword table.

Tie-breaking order must be documented or follow the lexer generator's specification. Do not assume maximal munch resolves equal-length ties on its own.

## 5. Longest Match Rule with Numbers and Literals

Numeric literals often share many prefixes. For instance, a DSL might support integers, decimals, and scientific notation.

```text
42
3.14
6.02e23
0xFF
```

The lexer must identify the whole literal according to the numeric grammar defined by the DSL. Some situations require special attention:

- `12.5` may be one decimal number, not `12`, a dot, and `5`.
- `1e10` may be an exponent number if the DSL supports that notation.
- `0xFF` may be a hexadecimal number if the DSL supports the `0x` prefix.
- `1..10` may be number `1`, range operator `..`, and number `10` if the DSL uses `..` to represent ranges.

### 5.1. Conflict between decimals and dot operators

Suppose a DSL supports both decimal numbers and the range operator `..`:

```text
1.5
1..10
```

The lexer needs rules so it does not read `1..10` as a malformed decimal or unexpected tokens. One approach is defining the numeric literal grammar explicitly—for example, a decimal point must be followed by a digit, while the `..` operator is recognized separately. Details depend on the DSL's numeric grammar.

### 5.2. Is a negative sign an operator or part of the literal?

Many languages recognize `-` as a separate unary operator, and `42` as a number token:

```text
-42
```

can produce `MINUS` followed by `NUMBER(42)`. The parser combines them into a negative expression.

Another DSL may let the lexer recognize negative numbers as a single literal. This choice affects tokenization and expressions like `a-42`, so it must be clearly defined. Maximal munch does not decide on its own whether `-` belongs to the number token or is a separate operator; that is a lexical design choice.

### 5.3. Malformed numbers

The lexer must distinguish valid tokens from literal-like malformed sequences. For example, if the DSL requires digits after a decimal point, `12.` might be parsed as `NUMBER(12)` followed by `DOT`, or reported as an error depending on the spec. Do not let longest match yield accidental results without an explicit definition.

## 6. Longest Match with Operators and Delimiters

A DSL may have many operators sharing prefixes:

```text
=   +
==   =
!=   !
<=   <
>=   >
&&   &
||   |
->   -
```

If input starts with `>=`, the lexer selects `>=` if it is a valid token. If input only has `>` or the next character cannot form a longer operator, the lexer selects `>`.

Example with the assignment operator family:

| Input | Tokenization |
|---|---|
| `=` | `ASSIGN` |
| `==` | `EQUAL_EQUAL` |
| `===` | DSL-dependent: `STRICT_EQUAL` if defined, or `EQUAL_EQUAL` then `ASSIGN` if that split is valid |
| `+=` | `PLUS_ASSIGN` |
| `+` | `PLUS` |

You cannot deduce how `===` is parsed solely from `==` existing. If the DSL defines no three-character token, maximal munch picks the longest valid token according to the actual rule set, then continues analyzing the remainder.

### 6.1. Example with arrow operators

Suppose a DSL has:

```text
->
-->
-
```

On input `-->`, the lexer chooses `-->` if that token is defined. If only `->` and `-` exist, the lexer picks the longest valid token at the starting position and continues from the rest. This can produce a different split, so define tokens according to domain syntax.

### 6.2. Longer slices are not preferred if invalid

Maximal munch selects the longest slice **accepted by a token rule**. A longer string that belongs to no valid token is not selected just because it is longer.

For instance, if a DSL defines only `>` and `=`, without `>=`, input `>=` can be tokenized as `GREATER` and `ASSIGN` if the grammar permits. If the grammar forbids that sequence, the parser reports an error. The longest match rule does not invent new operators in the language.

## 7. Lexer Algorithm Following Maximal Munch

A hand-written lexer can implement maximal munch by recording the last position where a state accepted a token.

Simple model:

```text
scanToken():
    start = current
    state = START
    lastAcceptingState = NONE
    lastAcceptingPosition = NONE

    while current < input.length:
        nextState = transition(state, input[current])

        if nextState does not exist:
            break

        state = nextState
        current = current + 1

        if state is accepting:
            lastAcceptingState = state
            lastAcceptingPosition = current

    if lastAcceptingState is NONE:
        report lexical error at start

    current = lastAcceptingPosition
    emit token for lastAcceptingState and input[start:current]
```

This pseudocode illustrates the principle. A production lexer must also handle end-of-file states, priority among equal-length rules, string/comment modes, literal values, and error recovery.

### 7.1. Step-by-step example

Suppose the lexer has operators `=`, `==`, and `=>`. Input at the current position is:

```text
==>
```

A state machine can operate as follows:

1. Read first character `=`: the current state already accepts token `=`.
2. Read second character `=`: state accepts token `==`; this is a farther accepting point.
3. Read third character `>`: if there is no `==>` token and no valid transition from the `==` state, the lexer stops.
4. Emit token `==` per the farthest accepting point.
5. Set the cursor before `>` so the next token is scanned from that position.

If the DSL does have a `==>` token, the lexer continues to the third character and picks the longer token.

### 7.2. Lookahead and rollback

The lexer may read past characters that do not belong to the ultimately chosen token. When no valid transition remains, it rewinds to the last accepting position.

For example, if the lexer is scanning `123abc` and the grammar only allows integers to be consecutive digits, it can recognize `123` and continue with `abc` as an identifier, or report an error if the DSL enforces a boundary rule on adjacent tokens. Handling depends on the grammar and adjacent-token rules.

Rollback should be bounded and deliberate. With a DFA, recording the last accepting position makes implementation efficient without running every regex independently over the entire string.

## 8. Implementation via Rule Ordering and Lexer Generators

A small lexer can use manual check branches. A large lexer typically uses a lexer generator or a state machine generated from token expressions.

### 8.1. Checking long tokens before short tokens

For a fixed operator list, a simple approach is sorting by descending length:

```java
List<String> operators = List.of(
    ">>=", "<<=", "==", "!=", ">=", "<=", "->", "+", "-", "=", ">", "<"
);
```

The lexer tries longer tokens before shorter tokens. This is easy to follow for small symbol sets, provided you ensure:

- The list is sorted properly.
- Token boundaries are checked if needed.
- Operators are not confused with prefixes of literals or identifiers.
- Equal-length cases have clear precedence rules.

Do not rely on element ordering in `List.of` without verification, as adding a new operator later could break the ordering.

### 8.2. Trie for tokens with common prefixes

A trie is a character-tree data structure used to store strings with shared prefixes. For operators:

```text
>
>=
>>
>>=
```

A trie can share prefix nodes `>` and `>>`, while marking nodes that terminate valid tokens. When scanning input, the lexer descends as deep as possible and remembers the deepest valid terminating node.

Advantages:

- Reuses common prefixes.
- Easily finds the longest token in a fixed symbol set.
- Can be auto-generated from a token list.

Tries work well for operators and delimiters. For names, numbers, and strings with complex rules, lexers usually combine multiple state machines or DFAs.

### 8.3. DFAs and lexer generators

Many lexer generators convert token expressions into an NFA and then a DFA or equivalent state machine. In a DFA, every state has transitions by character and certain states are accepting states.

When running a DFA, the lexer can:

1. Start from the start state.
2. Read characters and transition states.
3. Record every accepting state visited.
4. Stop when no valid transition exists.
5. Select the farthest accepting state.

If multiple rules accept at the farthest point, the tool needs a tie-breaking rule such as declaration order or token priority.

## 9. Maximal Munch and Rule Priority Order

Two rules are frequently confused:

- **Longest match:** prefers a longer lexeme.
- **Rule priority:** when multiple rules match a slice of the exact same length, chooses the higher-priority rule.

Example:

```text
IF         = "if"
IDENTIFIER = [A-Za-z_][A-Za-z0-9_]*
```

For `if`, both rules match two characters. Lengths are equal, so the lexer must prioritize `IF` or match `IDENTIFIER` and look up a keyword table.

For `ifelse`, the identifier rule matches six characters, which is longer than the keyword token `if`. The lexer must choose `IDENTIFIER("ifelse")`, not split into `IF` and `IDENTIFIER("else")` unless the DSL intentionally defines fused-keyword syntax that way.

### 9.1. General rule

A common lexer strategy is:

1. Select the lexeme with the greatest length.
2. If multiple rules match the longest lexeme, pick the highest-priority rule.
3. If still tied, use declaration order or report a lexer configuration error depending on the tool.

Some lexer generators specify different priority rules. Read the documentation for the tool in use instead of assuming all generators behave identically.

## 10. Maximal Munch Is Not a Parsing Rule

The lexer and parser solve two different layers of problems.

- The lexer determines tokens from a character sequence.
- The parser determines syntactic structure from a token sequence.

For example, the lexer may recognize:

```text
NUMBER(1)
PLUS(+)
NUMBER(2)
MULTIPLY(*)
NUMBER(3)
```

for the input:

```text
1 + 2 * 3
```

Maximal munch does not decide that multiplication binds tighter than addition. That is the job of the grammar or parser precedence rules.

Similarly, the lexer can recognize a completely lexically valid sequence of tokens that the parser still rejects because the structure is invalid.

### 10.1. Tokenization does not resolve semantics

The lexer can recognize `Customer` as an identifier, yet it does not know whether the `Customer` type exists in the current namespace. That belongs to name resolution.

The lexer can recognize `42` as a number, yet it does not know whether that number lies within the allowed bounds for the `replicas` property. That belongs to semantic checking or validation.

### 10.2. Do not fix grammar bugs by altering longest match rules

If the parser misinterprets an expression due to operator precedence, changing token ordering in the lexer is not the proper solution. Fix the grammar or the parser's precedence configuration.

## 11. Cases Requiring Special Handling

Maximal munch is a useful rule, yet it does not mean every token in every context is recognized under the same mode.

### 11.1. Character strings

Once the lexer receives a string opener, it usually switches to *string mode*. In this mode, spaces, operators, or comment markers are string content rather than standalone tokens.

Example:

```text
message = "a >= b // this is text"
```

`>=` and `//` inside the string must not be recognized as an operator or comment. The lexer processes according to string literal rules until a valid closing quote.

### 11.2. Comments

If a DSL supports both single-line comments `//` and the division operator `/`, the lexer needs to distinguish them:

```text
total = amount / count
// calculate the total
```

Upon seeing `/`, the lexer may need to inspect the next character to know whether it is division or the start of a `//` comment. When comments are defined as a longer token, maximal munch helps select `//` whenever both characters form a comment marker.

### 11.3. Context-dependent lexical modes

Some DSLs use special syntax inside template strings, interpolation, embedded expressions, or query blocks. The lexer can switch between lexical modes to apply different rule sets.

Example:

```text
template "Hello ${user.name}"
```

Outside the string, literal text inside, and the expression inside `${...}` can use different token rules. Maximal munch applies within each mode according to the active rule set.

### 11.4. Semantically dependent tokens

Some cases cannot be decided by character count alone because a token's role depends on declarations or context. For example, type names may be distinguished from variable names in certain syntaxes.

Normally, let the lexer emit a generic token like `IDENTIFIER`, and let the parser or semantic analysis classify it by context. Avoid forcing the lexer to know the entire symbol table if doing so tightly couples the layers.

## 12. Common Mistakes When Applying Longest Match

### 12.1. Picking the first matching token

If the lexer checks `>` before `>=` and stops as soon as a token matches, input `>=` can be split incorrectly. Keep scanning to find the farthest accepting point.

### 12.2. Confusing length with semantic precedence

A longer token is chosen due to lexical rules, not because that operator has higher precedence in expressions. Precedence belongs to the parser.

### 12.3. Forgetting equal-length ties

Keywords and identifiers can match the same lexeme. Include tie-breaking or a keyword table lookup strategy.

### 12.4. Assuming every prefix is a standalone token

A longer token may share a prefix with a shorter token. When the longer token is defined and matches, the lexer usually selects it. However, if the extension does not form a valid token, the lexer can pick the shorter token and process the remainder.

### 12.5. Ignoring token boundaries

Recognizing the longest token does not mean ignoring boundary rules. For instance, if a DSL has numbers and identifiers, `123abc` needs explicit handling: either split into a number and an identifier, or report an invalid literal error. Do not leave results to accidental implementation details.

### 12.6. Using standalone regexes without checking interactions

A regex may match its token accurately in isolation, yet combining multiple regexes can create conflicts. The lexer needs a global policy for longest match, tie-breaking, and lexical modes.

### 12.7. Adding new tokens that change how old code splits

Adding a longer operator or a new keyword can change how an older program is tokenized. A DSL needs lexical compatibility tests when expanding the token set.

## 13. Testing the Longest Match Rule

Test by common-prefix groups. For each group, prepare cases for the short token, long token, near-miss sequences, and invalid sequences.

### 13.1. Operator tests

If the DSL has `=`, `==`, `=>`, and `>=`, test each token individually, combined with whitespace, and in expressions:

```text
a = b
a == b
a => b
a >= b
a > = b
```

Expected results must come from the token specification, not guesswork based on visual appearance.

### 13.2. Keyword and identifier tests

For keyword `if`, test:

```text
if
ifx
if_2
if9
```

`if` may be a keyword token, whereas the longer sequences are typically identifiers if defined that way by the grammar.

### 13.3. Number and dot tests

If the DSL has decimal numbers and range operators, test:

```text
12
12.5
1..10
1.0..2.0
```

Ensure the lexer does not confuse decimal points with the range operator.

### 13.4. Comment and string tests

Test operator and comment symbols inside strings, escaped strings, comments starting with a prefix shared with an operator, and unclosed comments if the DSL supports multiline comments.

### 13.5. Source position and recovery tests

When the lexer reads ahead and rewinds to the last accepting point, token positions must remain accurate. After a lexical error, the cursor must advance or apply a recovery strategy to avoid an infinite loop on the same character.

## 14. Comprehensive Example: Designing a Lexer for a Condition DSL

Suppose a condition DSL supports:

```text
if score >= 90 and level != "guest" then award = true
```

Relevant token set:

| Group | Tokens |
|---|---|
| Keywords | `IF`, `AND`, `THEN` |
| Identifiers | `IDENTIFIER` |
| Operators | `GREATER_EQUAL`, `NOT_EQUAL`, `ASSIGN`, `GREATER`, `EQUAL` |
| Literals | `NUMBER`, `STRING`, `BOOLEAN` |

The lexer can use the rules:

```text
">="  -> GREATER_EQUAL
">"   -> GREATER
"!="  -> NOT_EQUAL
"!"   -> BANG (if supported by the DSL)
"=="  -> EQUAL_EQUAL
"="   -> ASSIGN
```

When scanning `>=`, the lexer passes through the accepting state for `>` and continues to the accepting state for `>=`. It chooses the farther accepting state. When scanning a standalone `>`, no following character matches to form a longer operator, so the `GREATER` token is emitted.

When scanning `if`, the lexer recognizes the longest identifier lexeme and checks the keyword table to emit `IF`. When scanning `ifScore`, the whole string is a longer identifier and is not split into `IF` and `Score`.

The parser then receives the token sequence and builds the conditional expression. Precedence among `and`, `>=`, and `!=` is decided by the grammar or precedence rules, not maximal munch.

## 15. Takeaways

- The longest match rule requires the lexer to pick the longest valid lexeme starting at the current position.
- This rule is especially helpful for operators and delimiters with common prefixes such as `>`, `>=`, `>>`, and `>>=`.
- When multiple rules match a lexeme of the exact same length, a tie-breaking rule such as token priority or a keyword table is required.
- Identifiers are normally read in full before consulting the keyword table, preventing `ifx` from being split into `if` and `x`.
- Maximal munch can be implemented using a DFA, a trie, or a hand-written lexer recording the last accepting position.
- The lexer may need lookahead and rollback to the last accepting position to emit the longest token.
- This rule does not determine operator precedence, grammar structure, or semantic meaning.
- Strings, comments, numeric literals, and lexical modes require separate rules to avoid misrecognizing prefixes.
- When extending the token set, test shared prefixes and backward compatibility with existing programs.

## 16. Self-Check Questions

1. What is the longest match rule? On what criterion does the lexer choose a token?
2. If a DSL has `>`, `>=`, `>>`, and `>>=`, how must the lexer handle the input `>>=`?
3. Why should the sequence `ifx` not be split into the keyword `if` and identifier `x` when a longer identifier is accepted?
4. How does maximal munch differ from priority rules between equal-length tokens?
5. Why do lexers typically recognize identifiers first and then look up a keyword table?
6. What does maximal munch solve, and what does it not solve, in DSL compilation?
7. Describe how a lexer uses the last accepting state to read the longest token.
8. Why might `1..10` need special rules when a DSL supports both decimal numbers and a range operator?
9. What must the lexer do to distinguish `//` as a comment from `/` as division?
10. List key test cases when adding a new operator that shares a prefix with an older operator.
