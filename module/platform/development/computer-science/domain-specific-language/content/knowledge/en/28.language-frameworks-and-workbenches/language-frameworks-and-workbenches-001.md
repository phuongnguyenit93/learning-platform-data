# ANTLR

## 1. What is ANTLR?

ANTLR (*ANother Tool for Language Recognition*) is a parser generator tool that builds parsers from grammars. Instead of writing an entire lexer and parser manually by hand, developers describe the language structure in grammar files. ANTLR reads the grammar and generates source code for the lexer, parser, and supporting components in the chosen target language.

In DSL (*Domain-Specific Language*) development, ANTLR can be used to build the front-end for:
- Configuration languages.
- Business rule languages.
- Query DSLs.
- Workflow description languages.
- Schema declaration languages.
- Embedded expression languages inside an application.
- Scripting languages with restricted scope and data types.

For example, a rule DSL:

~~~text
rule "large-order" {
    when order.total >= 1000000
    then applyDiscount(order, 0.05)
}
~~~

The grammar describes how a rule can be validly written. ANTLR generates a lexer to recognize tokens such as keywords, identifiers, strings, braces, and operators; the parser combines tokens into structures such as rule declarations, conditions, and action calls.

After the parser creates a parse tree, the application can traverse the tree to build an AST or domain model, resolve names, perform type checking, and prepare for execution.

ANTLR provides syntax recognition. It does not automatically define the full semantics of a DSL, create a business runtime, or decide rules such as access control, data types, or execution order. Those parts must be designed in subsequent layers of the toolchain.

## 2. Role of ANTLR in a DSL Toolchain

A common DSL architecture:

~~~text
DSL source
    |
    v
ANTLR Lexer
    |
    v
Token stream
    |
    v
ANTLR Parser
    |
    v
Parse tree
    |
    v
AST / Domain model builder
    |
    v
Name resolution and type checking
    |
    v
Validation and diagnostics
    |
    v
Interpreter / Compiler / Model transformation
~~~

Each step has its own responsibility:

| Component | Responsibility |
|---|---|
| Grammar | Defines tokens and syntactic structure |
| Lexer | Converts characters into tokens |
| Token stream | Stores the sequence of tokens for the parser |
| Parser | Validates token order and builds the parse tree |
| Parse tree | Represents the matched grammar rules |
| AST builder | Builds an abstract model for the application |
| Semantic analyzer | Resolves symbols, checks types, and validates constraints |
| Runtime/compiler | Executes or transforms the program |

ANTLR typically generates the lexer and parser from the same grammar or from two separate grammars. The host application is responsible for managing source files, configuration, diagnostics, the semantic model, and the runtime.

## 3. Grammars in ANTLR

A grammar is a formal description of the strings accepted by a language. In ANTLR, a grammar typically contains:
- Lexer rules: describe tokens.
- Parser rules: describe token structures.
- Alternatives, repetitions, and groupings.
- Precedence and associativity through how parser rules are organized.
- Certain options or extension behaviors.

### 3.1. Parser Rules and Lexer Rules

Common convention:
- Parser rules start with a lowercase letter.
- Lexer rules start with an uppercase letter.

Example:

~~~antlr
grammar MiniCalc;

program
    : statement* EOF
    ;

statement
    : ID '=' expression ';'
    ;

expression
    : INT
    | ID
    ;

ID
    : [a-zA-Z_] [a-zA-Z_0-9]*
    ;

INT
    : [0-9]+
    ;

WS
    : [ \t\r\n]+ -> skip
    ;
~~~

`program`, `statement`, and `expression` are parser rules. `ID`, `INT`, and `WS` are lexer rules.

A lexer rule describes how to recognize a token from characters. A parser rule describes how to combine tokens into larger structures.

### 3.2. Choice and Repetition Syntax

Common notations:

| Syntax | Meaning |
|---|---|
| `A B` | A followed by B |
| `A \| B` | Choose A or B |
| `A?` | A appears 0 or 1 time |
| `A*` | A appears 0 or more times |
| `A+` | A appears at least 1 time |
| `(A B)` | Group elements |
| `~A` | Token or character not belonging to A in the appropriate lexer/parser context |
| `EOF` | End of input |

Example:

~~~antlr
parameterList
    : parameter (',' parameter)*
    ;

parameter
    : ID ':' typeName
    ;
~~~

This grammar allows a parameter list with one or more elements separated by commas.

### 3.3. Labels

Labels allow naming a token or rule reference within an alternative:

~~~antlr
assignment
    : target=ID '=' value=expression
    ;
~~~

The generated context can provide corresponding fields for a visitor or listener to access. Labels make processing code easier to read than relying on child indices or token positions.

### 3.4. Alternative Labels

You can name each alternative to generate a separate context class:

~~~antlr
expression
    : left=expression op=('*' | '/') right=expression # Multiplicative
    | left=expression op=('+' | '-') right=expression # Additive
    | INT                                            # IntegerLiteral
    | ID                                             # Identifier
    | '(' expression ')'                            # Parenthesized
    ;
~~~

Alternative labels are useful when building an AST because each kind of expression can be handled in its own method.

## 4. Combined Grammars vs. Split Lexer/Parser Grammars

### 4.1. Combined Grammar

A combined grammar contains both parser rules and lexer rules:

~~~antlr
grammar ConfigDsl;

document
    : declaration* EOF
    ;

declaration
    : 'setting' ID '=' value ';'
    ;

value
    : STRING
    | INT
    | 'true'
    | 'false'
    ;

ID
    : [a-zA-Z_] [a-zA-Z_0-9]*
    ;

INT
    : [0-9]+
    ;

STRING
    : '"' (~["\\\r\n] | '\\' .)* '"'
    ;

WS
    : [ \t\r\n]+ -> skip
    ;
~~~

This approach is convenient for small and medium grammars where the lexer and parser are tightly coupled.

### 4.2. Separate Lexer Grammar

A lexer grammar defines only tokens:

~~~antlr
lexer grammar ConfigLexer;

SETTING: 'setting';
TRUE: 'true';
FALSE: 'false';
ASSIGN: '=';
SEMI: ';';
ID: [a-zA-Z_] [a-zA-Z_0-9]*;
INT: [0-9]+;
WS: [ \t\r\n]+ -> skip;
~~~

### 4.3. Separate Parser Grammar

A parser grammar uses the token vocabulary from the lexer grammar:

~~~antlr
parser grammar ConfigParser;

options {
    tokenVocab = ConfigLexer;
}

document
    : declaration* EOF
    ;

declaration
    : SETTING ID ASSIGN value SEMI
    ;

value
    : TRUE
    | FALSE
    | INT
    | ID
    ;
~~~

Splitting the grammar is useful when the lexer is complex, has multiple modes, or needs to reuse a token vocabulary. In return, the build pipeline must generate the lexer first so the parser can use the token vocabulary.

### 4.4. When to Choose Which?

| Situation | Usually Suitable Choice |
|---|---|
| Small DSL, simple syntax | Combined grammar |
| Lexer with multiple modes | Split lexer and parser |
| Multiple parsers sharing tokens | Separate lexer grammar |
| Multiple contributors managing a large grammar | Split by responsibility or modules with clear conventions |
| Complex embedded language | Separate lexer/parser per region may be used |

There is no mandatory rule that large grammars must always be split. What matters is having clear build order, token ownership, and dependency management.

## 5. Lexer Rules and Tokenization

The lexer reads source characters and produces a token stream. Each token typically has:
- Token type.
- Text or lexeme.
- Start and stop index.
- Line and column.
- Channel.
- Token index.

Example:

~~~text
total = price + tax
~~~

Conceptual token stream:

~~~text
ID("total")
ASSIGN("=")
ID("price")
PLUS("+")
ID("tax")
EOF
~~~

### 5.1. Longest Match and Rule Priority

When multiple lexer rules can match at the same position, ANTLR typically prioritizes the rule matching the longest string; if lengths are equal, rule order can determine which token is selected.

Example:

~~~antlr
IF: 'if';
ID: [a-zA-Z_] [a-zA-Z_0-9]*;
~~~

The string `if` matches both `IF` and `ID` with the same length, so rule order causes `IF` to be chosen. The string `ifReady` is longer under `ID`, so it is recognized as an identifier.

Keywords and identifiers must be defined carefully to avoid splitting valid names incorrectly.

### 5.2. Whitespace and Skip

If whitespace has no meaning in the DSL, it can be skipped:

~~~antlr
WS
    : [ \t\r\n]+ -> skip
    ;
~~~

If a formatter, comment attachment, or tooling needs to preserve whitespace/newlines, tokens can be sent to a hidden channel instead of being discarded completely.

### 5.3. Channels

Token channels allow preserving tokens that the parser does not process as syntactic tokens by default. Commonly used channels:
- Default channel for tokens needed by the parser.
- Hidden channel for whitespace/comments or trivia.

Example:

~~~antlr
LINE_COMMENT
    : '//' ~[\r\n]* -> channel(HIDDEN)
    ;

WS
    : [ \t\r\n]+ -> channel(HIDDEN)
    ;
~~~

Keeping comments in the token stream helps formatters, documentation tools, and editors attach comments to the appropriate nodes.

### 5.4. String Literals and Escapes

A simple string lexer rule:

~~~antlr
STRING
    : '"' (ESCAPE | ~["\\\r\n])* '"'
    ;

fragment ESCAPE
    : '\\' [btnfr"\\]
    ;
~~~

This is only an example of an escape set. A real-world DSL must clearly define Unicode escapes, multiline strings, raw strings, and errors when encountering invalid escapes.

### 5.5. Number Literals

Example:

~~~antlr
NUMBER
    : DIGIT+ ('.' DIGIT+)? ([eE] [+-]? DIGIT+)?
    ;

fragment DIGIT
    : [0-9]
    ;
~~~

If the DSL supports hex, exponents, units, or digit separators, the grammar must be extended and boundary cases tested. The lexer identifies the lexeme; the semantic or literal conversion step can validate the value range.

### 5.6. Lexer Modes

Lexer modes are useful when token recognition depends on context, for example:
- Content inside string templates.
- Embedded SQL.
- Block comments.
- Interpolation.
- Interleaved markup and expressions.

A mode can have its own lexer rules. Commands like `pushMode`, `popMode`, or `mode` control state transitions.

Conceptual example for templates:

~~~antlr
OPEN_TEMPLATE
    : '{{' -> pushMode(EXPRESSION)
    ;

mode EXPRESSION;

CLOSE_TEMPLATE
    : '}}' -> popMode
    ;

EXPR_ID
    : [a-zA-Z_] [a-zA-Z_0-9]*
    ;

EXPR_WS
    : [ \t\r\n]+ -> skip
    ;
~~~

Modes allow the lexer to switch vocabulary by context. You must explicitly handle `EOF` when inside another mode and avoid unclosed mode stacks.

## 6. Parser Rules and DSL Structure

The parser combines tokens into structures according to the grammar. Parser rules can describe:
- Program or document root.
- Declaration.
- Statement.
- Expression.
- Type.
- Rule or workflow.
- Blocks and collections.

Configuration DSL example:

~~~antlr
document
    : declaration* EOF
    ;

declaration
    : 'setting' ID ':' typeName '=' value ';'
    ;

typeName
    : 'String'
    | 'Integer'
    | 'Boolean'
    ;

value
    : STRING
    | INT
    | BOOLEAN
    ;

BOOLEAN
    : 'true'
    | 'false'
    ;
~~~

In real grammars, keywords can be defined as separate tokens for easier management instead of using string literals directly inside parser rules.

### 6.1. EOF in the Root Rule

The root parser rule should generally end with `EOF`:

~~~antlr
program
    : statement* EOF
    ;
~~~

Without `EOF`, the parser may accept a valid prefix and leave trailing tokens behind without the caller realizing it.

### 6.2. Optional and Repeated Constructs

For example, a block may be empty or contain multiple statements:

~~~antlr
block
    : '{' statement* '}'
    ;
~~~

If at least one statement is required, use `statement+`. Choose the right multiplicity so the grammar reflects semantics and produces clear diagnostics.

### 6.3. Dangling Else

Conditional grammars must avoid ambiguity regarding which `if` an `else` belongs to. A common approach is to structure nested `if` parser rules and explicitly define the alternative for the `else` branch. Nested `if` statements should be tested to confirm the desired binding.

### 6.4. Left Recursion and Expression Grammars

Expressions naturally exhibit left recursion:

~~~antlr
expr
    : expr '*' expr
    | expr '+' expr
    | INT
    ;
~~~

ANTLR 4 supports certain forms of direct left recursion and can rewrite them internally to handle precedence. However, the grammar must follow ANTLR's constraints and rules; indirect left recursion is not supported in the same way as direct left recursion.

A clear way to express precedence:

~~~antlr
expression
    : expression op=('*' | '/') expression # Multiplicative
    | expression op=('+' | '-') expression # Additive
    | INT                                   # IntegerLiteral
    | ID                                    # Identifier
    | '(' expression ')'                   # Parenthesized
    ;
~~~

Alternative order affects precedence in direct left-recursive rules. Precedence and associativity should be verified with tests rather than relying on intuition.

### 6.5. Associativity

Subtraction is typically left-associative:

~~~text
a - b - c
~~~

is interpreted as:

~~~text
(a - b) - c
~~~

Some operators can be right-associative, such as exponentiation depending on the DSL specification. ANTLR supports specifying associativity in applicable grammar cases; behavior should be verified with parse tree tests.

## 7. Building an AST or Model from the Parse Tree

ANTLR produces a parse tree reflecting the grammar. Applications usually do not want to use the parse tree directly as the domain model because the parse tree contains many syntactic details such as parentheses, commas, and intermediate grammar nodes.

An AST builder step can:
- Drop nodes that only serve grammar structure.
- Create expression and statement nodes.
- Normalize literals.
- Attach source spans.
- Attach metadata needed for semantic analysis.
- Preserve comments or trivia in an auxiliary structure if needed.

Example:

~~~antlr
assignment
    : target=ID '=' value=expression ';'
    ;
~~~

The AST can be:

~~~text
AssignmentNode
- target: Identifier("total")
- value: BinaryExpression(
    operator = "+",
    left = Identifier("price"),
    right = Identifier("tax")
  )
- sourceRange: ...
~~~

The AST should describe the structural meaning of the DSL rather than copying every parser context verbatim.

### 7.1. Preserving Source Locations

Each AST node should have a source span so diagnostics can point back to the source. Start/stop tokens can be taken from the parser context and converted into the application's range representation.

You must define the offset unit: bytes, UTF-16 code units, or Unicode code points. Editor protocols may use a different unit than the internal lexer/runtime.

### 7.2. Parse Tree or AST?

| Criterion | Parse tree | AST/domain model |
|---|---|---|
| Reflects grammar | Very directly | Abstracted |
| Preserves syntactic punctuation | Can access tokens and contexts | Typically stripped |
| Suitability for semantic model | Not always | Usually more suitable |
| Use for formatters | Useful if trivia is kept | Requires additional source/token mapping |
| Stability when grammar changes | Can change significantly | Can keep a more stable API |

Both the parse tree and the AST can be kept: the parse tree for editor tooling, and the AST for semantics and runtime.

## 8. Listener and Visitor

ANTLR provides two commonly used parse tree traversal styles: listener and visitor.

### 8.1. Listener

A listener receives callbacks when traversal enters or exits a rule. Methods typically follow an enter/exit pattern for parser rules.

Example:

~~~java
public class DeclarationListener
        extends MiniCalcBaseListener {

    @Override
    public void exitStatement(MiniCalcParser.StatementContext ctx) {
        String name = ctx.ID().getText();
        System.out.println("Found assignment: " + name);
    }
}
~~~

Listeners are suitable when reacting to traversal events and can use `ParseTreeWalker` to walk the tree.

### 8.2. Visitor

A visitor invokes the method corresponding to a node and returns an application-defined value.

Example:

~~~java
public class AstBuilder extends MiniCalcBaseVisitor<AstNode> {

    @Override
    public AstNode visitIntegerLiteral(
            MiniCalcParser.IntegerLiteralContext ctx) {
        return new IntegerNode(
            Integer.parseInt(ctx.INT().getText())
        );
    }

    @Override
    public AstNode visitIdentifier(
            MiniCalcParser.IdentifierContext ctx) {
        return new IdentifierNode(ctx.ID().getText());
    }
}
~~~

Visitors are usually well suited for building an AST or evaluating values from a tree. Concrete return types such as `AstNode`, `ExpressionNode`, or a custom result type can be used.

### 8.3. Comparing Listener and Visitor

| Criterion | Listener | Visitor |
|---|---|---|
| Traversal control | Typically managed by the walker | Visitor decides which children to visit |
| Return value | No built-in tree value return mechanism | Can return results |
| Best suited for | Collecting information, enter/exit events | AST building, evaluation, transformation |
| Skipping children | Requires controlling walker or state | Can simply omit visiting children |
| Context management | Typically uses a stack or state | Can pass values via parameters |

There is no single choice for every project. Listeners suit uniform traversal; visitors suit cases where each node requires custom logic and return values.

### 8.4. Alternative Labels and Generated Methods

When using alternative labels, ANTLR generates a separate context class for each alternative and corresponding visitor/listener methods. This makes processing code clearer, especially for expression trees.

Labels should be given meaningful names, and you should avoid depending on generated class names if the grammar is not yet stable.

## 9. Semantic Analysis After ANTLR Parsing

ANTLR validates structure against the grammar, yet a program can parse successfully while still being semantically invalid.

Example:

~~~text
let total: Money = customer.name
~~~

The grammar may accept the declaration, type, and property access. Only the semantic analyzer determines whether `customer.name` is a `String` or `Money` and whether the assignment is valid.

Semantic steps typically include:

1. Collecting declarations.
2. Building scopes and symbol tables.
3. Resolving identifiers and qualified names.
4. Checking type compatibility.
5. Checking cross-node constraints.
6. Checking permissions and visibility.
7. Attaching semantic metadata to the AST.
8. Producing diagnostics.

### 9.1. Symbol Table

A symbol table maps names within a scope to declarations or symbols:

~~~text
Scope: Billing
  customerLimit -> VariableSymbol
  calculateTax  -> FunctionSymbol

Scope: Billing.check
  order         -> ParameterSymbol
~~~

If shadowing is allowed, lookup must follow scoping rules. Do not rely solely on a single global map by name.

### 9.2. Type Checking

The semantic analyzer can traverse the AST to infer types:

~~~text
inferType(BinaryExpression("+", left, right))
~~~

Then it checks whether the operator supports that pair of types and whether the resulting type is compatible with the context.

### 9.3. Cross-References and Graph Invariants

A workflow may parse cleanly yet reference a non-existent step. This is a semantic error, not a syntax error. The semantic analyzer must resolve references and validate invariants across the entire model.

### 9.4. Separating Grammar from Semantics

Do not cram all business rules into the parser grammar or semantic actions. Keeping them separate helps ensure:
- The grammar stays focused on syntax.
- Semantic rules can be tested independently.
- Diagnostics can be categorized.
- The runtime and editor share the same model.
- Grammar changes have minimal impact on domain logic.

## 10. Error Handling and Recovery

A useful parser for a DSL editor must provide good diagnostics and be able to continue parsing after certain errors.

### 10.1. Lexer Errors

Examples:
- Invalid characters.
- Unclosed strings.
- Invalid escapes.
- Malformed number literals.
- Unclosed comments.

The lexer must produce messages with source ranges and avoid infinite loops when encountering unrecognized characters.

### 10.2. Parser Errors

Example:

~~~text
rule "discount" {
    when order.total >
    then applyDiscount(order)
}
~~~

The parser can report a missing expression after the greater-than operator. The diagnostic should point to the error location or the token the parser expected.

### 10.3. Error Listeners

ANTLR allows attaching error listeners to receive syntax errors. An application can implement a custom listener to collect:
- Line and column.
- Offending token.
- Error message.
- Exception or expected token information if available.

In an editor application, errors should not simply be printed to the console. They should be translated into the DSL's diagnostic model.

### 10.4. Default Error Strategy

ANTLR provides an error strategy for handling syntax errors. The parser can perform recovery by inserting or deleting tokens in certain situations to continue parsing.

A recovered tree is useful for an editor because users still receive multiple diagnostics. However, a parse tree produced after recovery should not be treated as a valid program for execution.

### 10.5. Bail Strategy

In some pipelines, you may want to stop immediately upon the first parse error, such as strict batch compilation or artifact format validation. In that case, an appropriate bail strategy can be used.

Choosing between recovery and bail depends on the goal:
- Editors need to continue analyzing.
- Compilers may collect multiple errors and then stop before code generation.
- Runtimes must not execute invalid models.

### 10.6. Stable Diagnostics

ANTLR errors should be translated into error codes and messages defined by the DSL. Applications should not depend directly on internal ANTLR runtime wording because messages may change across versions.

## 11. Grammar Ambiguity and Debugging

A grammar may have multiple ways to parse the same string or have conflicts in predicting alternatives.

### 11.1. Ambiguity

For example, an overly broad expression grammar may prevent the parser from knowing which alternative a string belongs to. Ambiguity commonly appears in:
- Overlapping optional constructs.
- Dangling else.
- Prefix expressions.
- Alternatives sharing common prefixes.
- Embedded language boundaries.
- Rules with multiple valid interpretations.

### 11.2. Left Recursion

ANTLR 4 supports direct left recursion for parser rules within its supported scope. Expression grammars often use this to express precedence. Be careful not to confuse direct left recursion with indirect/mutual recursion.

### 11.3. Common Prefixes

If multiple alternatives start with the same token sequence, the parser may need additional lookahead. You can left-factor the grammar to clarify the structure:

~~~antlr
statement
    : ID ('=' expression ';' | '(' argumentList? ')' ';')
    ;
~~~

This is an example of factoring; real grammars must consider ambiguity and semantics.

### 11.4. ANTLR Diagnostic Tools

During grammar development, you can enable parser diagnostics or profiling to see:
- Which decisions consume significant lookahead.
- Which alternatives cause ambiguity.
- Which rules have prediction conflicts.
- How the parse tree is constructed.

Use the right tools for your ANTLR version and target runtime. Do not optimize a grammar solely to silence warnings without verifying semantics.

### 11.5. Grammar Tests

For each construct:
- A minimal valid example.
- A complex valid example.
- Boundary examples.
- Invalid examples.
- Potentially ambiguous examples.
- Nested structure examples.

Tests should assert the parse tree or AST shape, not merely check that the parser did not throw an exception.

## 12. Semantic Predicates and Actions

ANTLR supports extension mechanisms such as semantic predicates and embedded actions. They can be useful, but must be used cautiously.

### 12.1. Semantic Predicates

A predicate is a Boolean condition evaluated during parsing to help decide alternatives in cases where the grammar requires context.

Illustrative example:

~~~antlr
declaration
    : {isTypeName(_input.LT(1).getText())}? ID ID ';'
    ;
~~~

This is only a conceptual example; predicate syntax and placement must follow your ANTLR version and target language.

Predicates can make the parser depend on a symbol table or external context. If state changes inconsistently, parse results can become hard to reproduce.

### 12.2. Embedded Actions

A grammar can contain target-language code that runs as the parser/lexer processes a rule. For example, an action might update state or compute a value.

Limitations:
- The grammar becomes tied to a single target language.
- Harder to reuse.
- Harder to test independently.
- Can introduce side effects into parsing.
- Easily mixes syntax with domain semantics.

For DSLs needing multi-target language support or editor tooling, it is usually better to keep the grammar relatively declarative and perform AST/semantic work in a separate layer.

### 12.3. When to Use Them?

Predicates/actions may be reasonable when:
- Context-sensitive disambiguation is required and a pure grammar is insufficient.
- There is a single fixed parser target.
- The logic is small, stable, and tested.
- The overhead of separating it is negligible.

If the logic involves business rules, access control, or type checking, it belongs in the semantic analyzer.

## 13. Generated Code and Target Languages

ANTLR generates code for supported target languages. The corresponding runtime must be included in the application.

Generated artifacts typically include:
- Lexer class.
- Parser class.
- Base listener and listener interface.
- Base visitor and visitor interface if visitor generation is enabled.
- Token vocabulary or metadata.
- Serialized ATN or internal automaton data.

Class and file names depend on the grammar name, package, and tool configuration.

### 13.1. Generated Source Is Not for Manual Editing

Do not edit the generated lexer/parser directly because the next generation run will overwrite them. Changes should be made in:
- The grammar.
- Wrapper code or base classes owned by the application.
- The AST builder.
- Error listeners/strategies.
- Build configuration.

### 13.2. Target Language

ANTLR supports multiple target languages through corresponding tools/runtimes. Verify:
- Target support in the version being used.
- Compatible runtime library.
- Package/namespace configuration.
- Build process.
- Debugging and tooling support.

Do not mix generated code from one tool version with a different runtime version unless compatibility is confirmed.

### 13.3. Version Compatibility

The tool and runtime should be managed at the same version or according to the official compatibility matrix. When upgrading versions:
- Regenerate the parser.
- Recompile.
- Run grammar tests.
- Run semantic integration tests.
- Check diagnostics and performance.
- Verify whether generated artifacts changed unexpectedly.

## 14. Integrating ANTLR in a Java Project

A conceptual build workflow:

1. Store grammars in a source directory managed by the build system.
2. Run the ANTLR tool to generate Java sources.
3. Compile generated sources alongside application code.
4. Include the ANTLR runtime dependency on the classpath.
5. Initialize `CharStream`, lexer, token stream, and parser.
6. Invoke the root parser rule.
7. Handle diagnostics.
8. Traverse the parse tree to build the AST/model.

Java example:

~~~java
String source = """
    let total = price + tax;
    """;

CharStream input = CharStreams.fromString(source);

MiniCalcLexer lexer = new MiniCalcLexer(input);
CommonTokenStream tokens = new CommonTokenStream(lexer);
MiniCalcParser parser = new MiniCalcParser(tokens);

MiniCalcParser.ProgramContext tree = parser.program();

AstBuilder builder = new AstBuilder();
AstNode model = builder.visit(tree);
~~~

The class names in the example assume a grammar named `MiniCalc`. A production application should configure error listeners before parsing, check for syntax errors, and avoid turning a recovery tree into an executable model if parsing fails.

### 14.1. Build Integration

The build tool needs to know:
- Input grammar files.
- Output directory.
- Target language.
- Package or namespace.
- Whether to generate visitors/listeners.
- ANTLR tool version.
- Runtime dependency version.

Generated output should reside in a well-managed build or generated-source directory. Avoid having multiple grammar sources generate classes with conflicting names.

### 14.2. Runtime Lifecycle

For each source document, the application typically creates:
- `CharStream`.
- Lexer.
- `TokenStream`.
- Parser.
- Error collector.
- Parse tree.

These objects may hold per-parse state. Do not share a single parser instance across concurrent threads or documents unless the runtime guarantees thread safety.

### 14.3. Reuse and Caching

You can cache:
- Grammar-generated classes (once loaded).
- Parse trees or ASTs keyed by document version.
- Semantic models.
- Compiled representations.

Caches must be tied to source version and grammar/runtime version. When the source or grammar changes, stale entries must be invalidated.

## 15. Integrating ANTLR with a DSL Editor and LSP

ANTLR can serve as the parser backend for a language server.

A processing flow:
- The editor sends document open/change notifications.
- The language server updates the document snapshot.
- The lexer/parser analyzes the source.
- The error listener creates diagnostics.
- The AST builder creates the semantic model.
- The resolver produces symbol/reference information.
- The server provides completion, hover, definition, references, and formatting.

### 15.1. Incremental Parsing

Standard ANTLR parsers typically re-parse the entire input. For small files, this is usually simple enough. For large files or real-time editing, you can:
- Debounce document changes.
- Cancel obsolete parses.
- Parse in the background.
- Cache ASTs by version.
- Use parser strategies or libraries supporting incremental parsing if appropriate.
- Re-run only affected semantic passes when dependency tracking is present.

Do not assume ANTLR automatically provides incremental parsing for every grammar; document management and tree updates must be explicitly designed.

### 15.2. Code Completion

Completion can use the token stream, parse context, and semantic model to determine valid token types at the cursor position.

When source is incomplete, parser recovery can help infer context, but completion must handle cases where the parser is in an error state.

### 15.3. Source Ranges

Token start/stop indices and line/column positions must be converted to LSP position encoding. With Unicode, offset units must be consistent across ANTLR, the AST, and the client editor.

### 15.4. Diagnostics

Do not send raw ANTLR errors directly if stable, user-friendly messages are needed. The language server can map errors to:
- Custom error codes.
- Severity.
- Range.
- Normalized messages.
- Related information.
- Quick fixes when safely determinable.

## 16. Testing Grammars and Parsers

A grammar is part of the public language specification; grammar changes can break old sources or alter parse structures.

### 16.1. Positive Tests

Every parser rule needs valid examples:
- Empty program if allowed.
- Single declaration.
- Multiple declarations.
- Nested expressions.
- Nested blocks.
- String/number literals.
- Comments and whitespace.
- All alternatives.

### 16.2. Negative Tests

Verify:
- Missing required tokens.
- Unbalanced parentheses/braces.
- Unclosed strings.
- Invalid tokens.
- Wrong keyword order.
- EOF in the middle of a construct.
- Extra tokens after the root rule.

Confirm that the parser emits diagnostics at the right locations and recovery does not crash the application.

### 16.3. Parse Tree Shape Tests

Two valid inputs might parse into unintended trees if precedence or alternative ordering is wrong. Tests should verify:
- Context types.
- Child counts.
- Parent-child relationships.
- Operator binding.
- Alternative labels.

### 16.4. AST Tests

Verify the AST builder:
- Correct node types.
- Correct literal values.
- Correct source spans.
- Correct child ordering.
- Identifiers are not bound incorrectly.
- Comments/trivia are preserved where needed.

### 16.5. Regression Tests

Every grammar bug should become a permanent test. When modifying rules, re-run the entire sample source corpus to catch breaking changes.

### 16.6. Fuzz Testing

Generate random inputs or mutations from valid sources to verify:
- Lexer/parser do not crash.
- No infinite loops.
- No abnormal memory consumption.
- Error recovery terminates.
- Source ranges are always valid.
- Results are deterministic for the same input and version.

## 17. Performance and Grammar Design

ANTLR uses prediction-based parsing driven by the grammar and lookahead. A grammar can parse correctly yet be slow if many decisions are hard or patterns require excessive lookahead.

Points to watch:
- Avoid unnecessary overlapping lexer rules.
- Reduce ambiguity.
- Factor common prefixes when it improves grammar clarity and efficiency.
- Avoid overly broad parser rules with many hard-to-distinguish alternatives.
- Use token channels properly instead of manual trivia handling when unnecessary.
- Skip building a parse tree if only tokenization is needed, when supported by the API.
- Avoid expensive semantic predicates.
- Measure lexer and parser times separately.
- Measure memory on large inputs.
- Test worst-case inputs.

### 17.1. SLL and LL Prediction

ANTLR 4 uses a prediction strategy that can utilize SLL and LL depending on configuration and situation. SLL is often faster but may require falling back to LL when information is insufficient. Understand your version and API before changing prediction modes.

Do not enable fast modes and ignore errors or ambiguities without tests proving correctness.

### 17.2. Parse Tree Memory

Parse trees can be large for long inputs. If the application only needs a small AST for execution, consider discarding intermediate data after AST construction, or using a listener/visitor to collect the model in a single pass where suitable.

However, editors may need both the parse tree and token stream for navigation, completion, formatting, and diagnostics. Whether to retain or release them depends on use cases.

### 17.3. Lexer Modes and Performance

Multiple modes are not inherently slow, but overlapping rules or complex regex-like patterns can make lexing expensive. Measure with a realistic corpus and adversarial inputs rather than guessing from rule counts.

## 18. Security When Parsing Untrusted DSLs

If users can submit arbitrary source text, the parser is a boundary processing untrusted input.

Safeguards:
- Limit source size.
- Limit parse duration.
- Limit diagnostic count.
- Avoid semantic actions with side effects.
- Do not execute code during parsing.
- Limit nesting depth or node counts within runtime capabilities.
- Control stack and memory for deeply nested inputs.
- Do not log raw sources containing secrets.
- Handle encoding and Unicode explicitly.
- Separate parsing from runtime execution and capability access.

### 18.1. Parser Denial of Service

Pathological grammars or inputs can trigger heavy prediction branching, deep trees, or large node counts. Test worst-case inputs and apply appropriate timeouts/resource budgets.

### 18.2. Semantic Actions and Trust Boundaries

If a grammar contains actions that call host APIs or perform I/O, parsing an untrusted file can trigger side effects before the program is validated. It is better for the parser to recognize structure only; side effects should occur during a capability-controlled execution phase.

### 18.3. Error Message Safety

User-supplied token text may contain control characters or sensitive content. When included in diagnostics or logs, escape it and limit its length.

## 19. Managing the Grammar as a Language Artifact

A grammar is not just an implementation file; it is part of the DSL specification.

Manage:
- Grammar version.
- ANTLR tool and runtime versions.
- Target language.
- Lexer/parser package.
- Token vocabulary.
- Generated source policy.
- Test corpus.
- Compatibility notes.
- Migration plans when syntax changes.

### 19.1. Backward Compatibility

Adding new syntax is often compatible, but changing keywords or precedence can cause old sources to parse differently.

For example, a previously valid identifier might become a keyword. When adding keywords, consider escaping or a reserved-word policy.

### 19.2. Grammar Versioning

If multiple source versions must be supported, you can:
- Maintain separate grammars per version.
- Include a version directive in source files.
- Parse a common syntax and then migrate the AST.
- Select the parser based on project configuration.

Do not silently apply a new grammar if the semantics of older sources change.

### 19.3. Generated Code Policy

You may choose not to commit generated sources and generate them during the build, or commit generated sources if required by your workflow. Either way, the tool version must be pinned and outputs must be reproducible.

### 19.4. Documentation

Each major parser rule should have syntax examples and explanations. Grammar comments, the language reference, and the test corpus should be updated together whenever syntax changes.

## 20. Common Mistakes

1. **Treating ANTLR as an entire DSL framework:** ANTLR generates the lexer/parser; the semantic model and runtime still need to be designed.
2. **Putting all logic in the grammar:** Makes the grammar hard to reuse and test.
3. **Omitting EOF in the root rule:** Can silently ignore trailing tokens.
4. **Confusing lexer and parser rules:** Leads to incorrect tokenization.
5. **Neglecting keyword priority:** Identifiers get recognized as unintended tokens.
6. **Dropping comments with skip:** Formatters and documentation tooling lose their data.
7. **Confusing parse trees with ASTs:** Domain logic becomes tightly coupled to generated contexts.
8. **Not preserving source locations:** Diagnostics cannot point back to the file.
9. **Not testing precedence:** Expressions parse incorrectly without raising errors.
10. **Editing generated code:** Changes are lost upon regeneration.
11. **Mismatched tool/runtime versions:** Builds or runtimes may be incompatible.
12. **Only testing that the parser doesn't crash:** Fails to verify tree shape and semantics.
13. **Executing side effects in grammar actions:** Parsing untrusted sources becomes a security risk.
14. **Uncontrolled error recovery:** Recovery trees get mistakenly used for execution.
15. **No resource limits:** Large or deeply nested inputs cause overload.

## 21. Workflow for Building a DSL with ANTLR

A practical implementation workflow:

1. **Define the DSL syntax:** Write valid and invalid source examples first.
2. **Design the token vocabulary:** Keywords, identifiers, literals, operators, delimiters, and comments.
3. **Write lexer rules:** Handle longest match, escapes, whitespace, channels, and modes.
4. **Write parser rules:** Document root, declarations, statements, expressions, and precedence.
5. **Generate the lexer/parser:** Pin the ANTLR tool version and target language.
6. **Integrate with the build:** Runtime dependency, generated source directory, and packages.
7. **Build parser diagnostics:** Custom error listener and error strategy.
8. **Build the AST/domain model:** Use an appropriate visitor or listener.
9. **Implement semantic analysis:** Symbol resolution, type checking, and cross-node validation.
10. **Integrate with editors:** Source ranges, LSP diagnostics, completion, and navigation.
11. **Write tests:** Grammar, parse tree, AST, errors, regression, and fuzz tests.
12. **Measure performance:** Lexer, parser, tree memory, and worst-case inputs.
13. **Manage versions:** Grammar, tool, runtime, and syntax compatibility.
14. **Connect execution:** Interpreter, compiler, or model transformation after validation succeeds.

Starting with a small grammar, testing core constructs, and expanding according to domain needs—while keeping syntax, semantics, and runtime in layers with clear responsibilities—makes the DSL easier to maintain.

## 22. Conclusion

ANTLR is a useful parser generator for building DSL front-ends. From a grammar, ANTLR generates a lexer and parser, producing a token stream and parse tree so the application can construct an AST, resolve symbols, check types, and execute or compile programs.

Using ANTLR effectively requires a clearly designed grammar, accurate tokenization, tested precedence, appropriate diagnostics and recovery, and consistent management of generated code and tool/runtime versions. When integrating into an editor, preserve source positions, comments/trivia, and document state; when handling untrusted sources, enforce resource limits and avoid side effects during parsing. ANTLR provides the syntactic foundation, while the quality of the DSL depends on how the rest of the toolchain builds upon that foundation.
