# Property-Based Testing

When building a Domain-Specific Language (DSL), testing with a few fixed examples is often insufficient to uncover bugs arising from combinations of syntax, data, types, and execution state. An expression may work on positive integers yet fail on negative numbers; a parser may read short programs properly yet fail on deep nesting; a serializer may preserve simple objects yet lose data when optional fields or Unicode appear; an optimizer may produce results differing from the interpreter on a rare subset of inputs.

**Property-based testing** is a testing methodology where the author describes properties that must hold across many automatically generated inputs. Instead of writing only one input and one expected output, you define generators that produce data belonging to the domain under test, and then define properties/invariants to verify behavior. The framework executes the property repeatedly with varied inputs and typically attempts to shrink any failing input down to a simpler counterexample.

For instance, with an arithmetic expression DSL, a property might state: parsing a valid expression, formatting it, and reparsing it must preserve structure/semantics; or evaluating an expression with the interpreter and the compiled evaluator must yield the same result. A generator can build ASTs containing literals, addition, multiplication, and parentheses; a serializer converts the AST to source text; the parser reads it back; the evaluator compares results.

~~~mermaid
flowchart TD
    A[Define property] --> B[Generate input]
    B --> C[Run DSL operation]
    C --> D[Check invariant]
    D --> E{Pass?}
    E -->|Yes| F[Generate next case]
    F --> B
    E -->|No| G[Shrink counterexample]
    G --> H[Reproduce and diagnose]
~~~

Property-based testing is particularly well suited for DSLs because the input space is vast: numerous grammar productions, expression trees, data types, optional variants, import graphs, rule combinations, and execution states. This approach does not completely replace example-based tests; the two complement each other. Example tests express specific business scenarios, whereas property tests uncover bugs across wide combinations that test authors can hardly enumerate exhaustively.

## 1. What Is Property-Based Testing?

A property is a general statement about system behavior. It describes what must hold for every input in a defined domain, or for every input satisfying preconditions.

A property typically takes the form:

~~~text
for every input x in Domain:
    if Precondition(x):
        assert Invariant(Operation(x))
~~~

Examples:
- For every valid AST, serializing then reparsing must preserve structure under canonical form.
- For every supported expression, the interpreter and compiler must yield equivalent results.
- For every valid schema, payloads generated according to the schema must pass the validator.
- For every invalid input, the parser must return diagnostics with valid source spans and not crash.
- For every valid command sequence, the state machine must never transition into an illegal terminal state.

### Generators

A generator is the component that constructs inputs following a specific distribution or structure. For a DSL, generators can produce source text, token streams, ASTs, schemas, module graphs, input data, or operation sequences.

### Shrinking

When an input causes a property to fail, shrinking searches for a smaller input that still reproduces the failure. For example, an 80-step workflow shrinks down to two steps and one failing branch, making root-cause analysis much easier.

### Seeds and reproducibility

Frameworks typically use a random seed to generate inputs. When a test fails, the seed and counterexample must be saved for exact replay. Never merely log "property failed after 342 tries" without reproduction data.

### Statistical exploration

Property tests do not prove correctness over an infinite input space. They raise coverage by exploring diverse inputs sampled from generators. Quality depends on the property, generator, distribution, shrinker, and trial count.

## 2. Why Are DSLs Well Suited to Property-Based Testing?

DSLs typically have a grammar defining the set of valid programs and semantics defining how programs behave. This provides a strong foundation for generating structured inputs and checking general relationships.

### Large syntactic space

A grammar can combine declarations, statements, expressions, types, annotations, imports, and nested blocks. Manual tests struggle to cover every combination.

### Type and value combinations

An expression may combine `Integer`, `Decimal`, `String`, `Boolean`, date/time, collections, nullability, and function calls. Bugs often surface only at type boundaries or in nested combinations.

### Multiple implementations requiring equivalence

A DSL may have an interpreter, compiler, optimizer, evaluator, serializer, and code generator. Independent implementations can be tested on the same inputs and compared semantically.

### Natural round-trips

The parser and formatter/serializer have an inverse relationship. An AST formatted and then reparsed should be equivalent to the original AST under canonicalization rules.

### Rich state transitions

Workflow/rule engines have states, retries, timeouts, branches, events, and cancellations. Model-based properties can generate action sequences and verify invariants throughout.

### Regressions from past failures

Once a counterexample is found, it can be saved as a regression example. Property tests keep searching for new bugs while the regression corpus prevents old ones from returning.

## 3. Example-Based Testing vs. Property-Based Testing

The two approaches answer different questions.

| Criterion | Example-based | Property-based |
|---|---|---|
| Inputs | Chosen by the author. | Generated automatically. |
| Expected results | Usually concrete values. | Invariants or general relations. |
| Goal | Verify known business scenarios. | Explore diverse cases and combinations. |
| Debugging | Usually immediately clear. | Requires shrinking to simplify. |
| Coverage | Depends on the example list. | Depends on generators and distribution. |
| Reproducibility | Fixed inputs. | Seeds/counterexamples must be saved. |
| Role | Regressions, acceptance, and specific edge cases. | Invariants, algebraic laws, and differential testing. |

Fixed example test:

~~~java
@Test
void addsTwoNumbers() {
    assertEquals(7, evaluator.evaluate("3 + 4"));
}
~~~

General property:

~~~java
@Property
void additionIsCommutative(@ForAll int a, @ForAll int b) {
    assertEquals(
        evaluator.evaluate(a + " + " + b),
        evaluator.evaluate(b + " + " + a)
    );
}
~~~

The example above holds only if the DSL defines addition over integers without differing overflow semantics. With string concatenation or `Decimal` rounding, commutativity may have distinct semantics. Properties must reflect the language specification rather than applying mathematical laws outside the supported domain.

## 4. Defining Strong Properties

Properties must be precise enough to distinguish valid from faulty behavior, have clear input domains, and avoid false assumptions.

### Invariants

An invariant is a condition that must always hold within a scope. Examples:
- Every AST node has a source span within source bounds.
- Every resolved reference points to an existing symbol.
- No terminal process instance reverts to `RUNNING`.
- Item count in a collection remains unchanged across serialize/parse.

### Algebraic laws

Some operations obey algebraic laws:
- Integer addition is associative within non-overflowing bounds.
- Sorting twice gives the same result as sorting once.
- Normalizing a value multiple times yields the same result as normalizing once (idempotence).
- Parse/format exhibits stable canonicalization.

### Metamorphic relations

When absolute expected outputs are hard to know, apply an input transformation whose effect on output follows a known law. For example, adding comments does not change evaluation results; altering whitespace does not change the AST; consistently renaming a variable at its declaration and references preserves semantics.

### Differential properties

Run the same input through two independent implementations and compare: interpreter and compiler, parser A and parser B, old runtime and new runtime. Avoid sharing code paths that could cause both to exhibit the same bug.

### Round-trip properties

Verify transformation chains such as `AST -> source -> AST`, `object -> JSON -> object`, or `schema -> generated model -> schema`. Compare using an appropriate semantic/canonical representation.

### Domain properties

A business DSL may need domain-specific properties: totals are non-negative, allocations do not exceed capacity, approval thresholds obey policy, workflows emit no events after cancellation. These properties must be confirmed by domain owners.

### Avoiding tautological properties

Properties should not call the same function to compute both expected and actual results. If the formatter and parser share a buggy implementation, round-tripping might pass even though semantics are broken. Use independent oracles or laws verifiable from another model.

## 5. Generators for DSLs

Generators determine which inputs get explored. Good generators produce rich valid inputs with deliberate distributions and shrink cleanly.

There are multiple generator levels:

| Level | Generated input | Used to test |
|---|---|---|
| Character | Characters, Unicode, whitespace. | Lexer and encoding. |
| Token | Token sequences. | Parser token handling. |
| AST | Expression/declaration trees. | Serializer, compiler, and evaluator. |
| Source | DSL text. | End-to-end parser and diagnostics. |
| Semantic model | Types, symbols, module graphs. | Resolver and type checker. |
| Runtime data | Inputs/variables/contexts. | Evaluation and execution. |
| Command sequences | Start, signal, retry, cancel. | State machines and workflow runtimes. |
| Environment | Configs, plugins, dependency versions. | Integration and lifecycle. |

### Generating ASTs then serializing to source

For properties requiring valid sources, generating ASTs is usually more reliable than generating random text. The generator understands the grammar and builds well-formed nodes. A serializer then emits source to test the parser.

### Generating source text directly

Text generators are useful for lexers, malformed syntax, error recovery, and fuzzing. However, purely random characters usually fail syntax checks right at the start of the file and never explore deeper parser logic.

### Recursive generators

Expression grammars can be recursive:

~~~text
Expr
  = Literal
  | Variable
  | Unary(Operator, Expr)
  | Binary(Expr, Operator, Expr)
  | Call(FunctionName, List<Expr>)
  | Group(Expr)
~~~

Generators must cap depth/size to prevent overly deep or huge trees.

### Weighted choices

Generator distributions should favor common constructs while reserving percentages for edge cases. For instance, 50% simple expressions, 30% binary/nested, 10% function calls, and 10% boundary forms. Actual ratios should reflect the DSL's grammar and workload.

### Recursive size control

Recursive generators must decrement their size budget when descending into child branches. Otherwise, they can create huge trees or infinite recursion.

### Separating valid and invalid generation

Valid generators test semantics. Invalid generators inject deliberate errors like missing delimiters, wrong types, or unresolved references. Do not mix both goals without classifying expected behavior.

## 6. Grammar-Aware Generators

Grammar-aware generators understand productions and construct structurally valid nodes.

Example expression grammar:

~~~text
Expression
    = Literal
    | Identifier
    | "(" Expression ")"
    | Expression Operator Expression
    | Identifier "(" Arguments ")"
~~~

The generator selects a production, builds child expressions, and constructs the AST. To avoid ambiguity, the AST serializer must insert necessary parentheses according to precedence.

### Depth budgets

Set depth limits to avoid overly deep trees. Decrease the probability of recursive branches as depth approaches the limit.

### Node budgets

Even shallow trees can become very wide. Node budgets limit the total number of AST nodes.

### Production coverage

Track how often each production is selected. If the generator rarely produces lambdas or generic types, property tests may miss critical parts of the grammar.

### Semantic-aware generation

A syntactically valid AST may fail type checking. A semantic-aware generator maintains an environment/symbol table to generate in-scope variables, arity-matching function calls, and type-compatible expressions.

### Scope-aware variable generation

When generating blocks, the generator tracks which variables are declared in each scope, which are captured, and how shadowing applies. This produces many semantically valid programs rather than only syntactically valid ones.

### Module-aware generation

With imports, the generator constructs module dependency graphs without cycles—or with cycles per policy. References are generated from genuinely exported symbols so the resolver executes deeply.

## 7. Generators for Expressions and Type Systems

Expression generators should accept a target type to constrain validity.

For example, a generator can take an expected type:

~~~text
generateExpression(expectedType, depth):
    if depth == 0:
        return generateLiteral(expectedType)

    choose compatible production:
        literal
        variable of expectedType
        function call returning expectedType
        operator whose result is expectedType
        conditional with both branches expectedType
~~~

### Typed generation

If the expected type is `Boolean`, the generator produces comparisons, logical operators, or Boolean literals. If `Decimal`, it emits appropriate literals and operators.

### Type boundaries

Generate values at min/max, zero, negative, empty strings, maximum precision, scale boundaries, `null`, and optional absence. Boundary values find bugs far more often than uniform random distributions.

### Numeric overflow

If the DSL uses fixed-width integers, generators should sample around `MIN_VALUE`/`MAX_VALUE` and verify overflow semantics. Never assume Java overflow and DSL overflow always match.

### Decimal precision

Generate `Decimal`s at maximum scale, maximum precision, negative values, zero, and values near rounding boundaries. Compare according to scale and rounding mode contracts.

### Temporal values

Generate `Instant`s around the epoch, leap days, timezone offsets, DST transitions, and supported date range boundaries. If the DSL uses local time, test ambiguous/nonexistent local times.

### Nullability and optionality

Generate all three states when allowed by schema: missing field, explicit null, and present value. Keep them distinct if the API/DSL distinguishes them.

## 8. Shrinking: Minimizing Counterexamples

Shrinking is a major strength of property-based testing. When a large input fails, the framework tries reducing the input while keeping the property failing.

Example failing input:

~~~text
process Fulfill {
    step Validate { ... }
    parallel Ship {
        branch A { ... }
        branch B { ... }
    }
    if condition {
        call nested(...)
    }
}
~~~

The shrinker can strip unrelated declarations, remove branches, simplify expressions, and reduce literals to produce a smaller case.

### Shrinking ASTs

Common shrinking operations:
- Replace a subtree with one of its children.
- Replace an expression with a literal of the same type.
- Remove unnecessary statements.
- Shorten lists to fewer elements.
- Reduce nesting depth.
- Reduce declaration count.
- Simplify strings/numbers to simpler values.
- Remove annotations unrelated to the failure.

### Preserving validity

If a property applies only to type-correct programs, the shrinker must keep the program valid. Removing a declaration might leave a reference unresolved; replacing an expression might alter its type. Grammar-aware and type-aware shrinkers keep counterexamples meaningful.

### Shrinking invalid inputs

For properties testing parser error recovery, the shrinker may need to preserve a specific syntax error. For instance, always keep the missing token or malformed delimiter while stripping unrelated source.

### Local minima

Shrinking typically finds a smaller input under defined reduction steps without guaranteeing a global minimum. Shrinker quality depends on how structures are modeled.

### Shrinking must not mask bugs

If shrinking turns an input into a case where the property no longer applies, the framework may report confusing results. Use sensible preconditions/assumptions and ensure shrink candidates remain inside the test domain.

## 9. Properties for Lexers and Tokenizers

Lexers can be verified using general laws.

### Valid token spans

Every token must have valid start/end offsets: `start` is non-negative, `end` does not exceed source length, and `end >= start`.

### Token ordering

The token stream must be ordered by source position, without overlaps unless the lexer defines channel/overlap semantics.

### Concatenation/coverage

If the lexer preserves trivia, concatenating token and trivia lexemes in order must reconstruct the source per encoding/normalization rules. If whitespace is dropped, source reconstruction must use the source buffer and offsets.

### Keywords and identifiers

Keywords must receive the right token type; identifiers longer than keywords such as `ifReady` must not tokenize as `IF` followed by `IDENTIFIER` if the grammar requires longest match.

### Unicode stability

The lexer must handle surrogate pairs, combining marks, and non-BMP characters per language specification.

### Invalid characters

Disallowed characters must emit diagnostics with accurate source spans, without hanging or silently skipping them.

### Metamorphic whitespace property

Inserting whitespace at grammar-permitted positions does not change the meaningful token sequence or AST. Comments can likewise be inserted at valid positions without altering semantics.

## 10. Properties for Parsers and ASTs

The parser is an area where property-based testing explores broad grammar structures.

### Parse-format-parse

For any valid AST `A`:

1. Format `A` into source `S`.
2. Parse `S` into AST `B`.
3. Compare `A` and `B` under canonical AST equivalence.

Do not compare object identity or source formatting if the formatter is allowed to normalize.

### AST source spans

Each node has a source span inside the source, and child spans lie within parent bounds per grammar rules. Synthetic nodes need explicit semantics.

### Deterministic parsing

Identical source and language version must yield equivalent ASTs and diagnostics. Do not let hash iteration order or global mutable state alter results.

### Whitespace/comment invariance

Valid whitespace/comment transformations must not alter the semantic AST. If a CST stores trivia, compare a semantic projection instead of the full tree.

### Parentheses relations

Wrapping expressions in grammar-permitted parentheses preserves evaluation results, though AST shapes may differ. Properties should compare semantic equivalence or normalized ASTs.

### Error recovery properties

The parser must not crash on arbitrary source within resource limits. Diagnostic spans must be valid, and recovery must make progress to avoid infinite loops.

### Prefix properties

For grammars supporting incomplete parses, prefixes of valid sources may yield partial trees or incomplete diagnostics. Do not assume every prefix parses cleanly.

## 11. Properties for Formatters and Pretty-Printers

Formatters typically possess stability and semantic-preservation properties.

### Idempotence

Formatting an already-formatted source again must yield unchanged output:

~~~text
format(format(source)) == format(source)
~~~

This property must clarify whether the formatter preserves comments, line endings, and trivia.

### Semantic preservation

Parsing the original source and the formatted source must yield equivalent AST semantics.

### Stable output

The same AST and formatting configuration must produce identical output. Avoid depending on locale or platform newlines when the contract specifies canonical output.

### Width constraints

If the formatter enforces a line width, lines should obey documented rules except for unsplittable literals/tokens.

### Comment preservation

If comments carry meaning for documentation or directives, the formatter must not lose or misplace them.

### Unicode and escaping

Format/parse round-trips must preserve exact string values, escape sequences, and Unicode normalization per contract.

## 12. Properties for Interpreters, Compilers, and Optimizers

A DSL may have multiple execution engines, creating opportunities for differential testing.

### Interpreter/compiler equivalence

For every program `P` and input `X` in the supported domain:

~~~text
evaluateInterpreter(P, X)
    == evaluateCompiled(P, X)
~~~

Normalize exceptions, decimal scales, ordering, and observed side effects before comparing.

### Optimizer preservation

For optimizer `O`:

~~~text
evaluate(P, X) == evaluate(O(P), X)
~~~

Properties should avoid programs with undefined behavior or nondeterministic functions unless semantics are specified.

### Constant folding

Replacing constant expressions with precomputed values must preserve results. For example, `2 * 3` can fold to `6`, while respecting overflow, decimal rounding, and evaluation errors.

### Short-circuit semantics

For `AND`/`OR`, the right-hand expression may not evaluate when the left side determines the result. Properties must inspect both values and side effects/call counts if the DSL permits side-effecting functions.

### Evaluation order

If the DSL defines argument or operand evaluation order, properties can record execution traces to confirm that order. Never assume operators are commutative when side effects exist.

### Exception equivalence

The interpreter and compiler must classify errors equivalently per contract: divide-by-zero, unresolved variable, type error, timeout. Messages may vary, but error codes/semantic categories must match.

### State equivalence

For workflow engines, compare final states and event traces across two runtime versions on the same generated workflow/inputs when identical semantics are expected.

## 13. Metamorphic Testing for DSLs

Metamorphic testing checks relationships between inputs and outputs under known transformations.

Useful metamorphic relations:

| Input transformation | Expected relation |
|---|---|
| Add valid whitespace | AST semantics unchanged. |
| Add non-directive comments | Evaluation result unchanged. |
| Format then parse | Equivalent AST. |
| Consistently rename variables | Result unchanged when bindings stay intact. |
| Reorder independent declarations | Semantics unchanged if permitted by language. |
| Add valid redundant parentheses | Evaluation result unchanged. |
| Serialize then deserialize | Equivalent model. |
| Run optimizer | Result unchanged. |
| Evaluate same input twice in pure DSL | Identical result. |
| Add unused declaration | Semantics of target portion unchanged if loading has no side effects. |

### Caution with assumptions

Reordering declarations is safe only if declaration order carries no semantics. Adding comments may be unsafe if the DSL uses comment directives. Variable renaming must update all references and avoid capturing/shadowing another symbol.

### Conditional relations

Every metamorphic property needs preconditions. For example, adding parentheses is valid only around expressions where parentheses do not alter generic/type parsing.

### Transformation chains

Multiple transformations can be applied sequentially: format, insert comments, rename symbols, reorder independent declarations. Compare canonical semantics after each step to locate where behavior diverges.

## 14. Properties for Schemas and Serialization

DSL schemas often feature diverse combinations of fields, types, and constraints.

### Generated payload validity

Given schema `S`, a generator produces payload `P` conforming to `S`. The validator must accept `P`.

### Mutation invalidation

Generate valid `P`, then mutate one field in a way that violates a constraint. The validator must reject it with the corresponding error path.

### Serialize-deserialize round-trip

`Object O -> bytes/text -> O2`. Compare `O` and `O2` per type semantics, especially `Decimal`, timestamps, `null`, collections, and enums.

### Schema compatibility

Given old and new schema versions, verify the compatibility checker returns accurate outcomes for documented changes. Generate schema mutations: add optional field, remove field, change type, tighten range, add enum value.

### Default behavior

Payloads omitting fields with defaults must construct models per default policy. Explicit `null` must be handled distinctly if the schema permits nullability.

### Unknown fields

Properties test strict/permissive/preserve modes: strict rejects; permissive ignores; preserve retains fields across parse-serialize per contract.

### Reference resolution

Generators construct schema graphs with valid and invalid references. The resolver must resolve exact versions, detect missing dependencies, and report cycles per policy.

### Constraint consistency

Generators can combine constraints and then seek payloads satisfying or violating them. Verify the validator never accepts out-of-domain data.

## 15. Properties for Rule Engines

Rule DSLs typically involve conditions, priorities, agendas, actions, and conflict resolution.

### Evaluation determinism

Given unchanged rule set and input, decision results must be stable when semantics require deterministic execution.

### Rule order invariance

If policy states declaration order has no effect, permuting rule declarations must not alter results. If rule order acts as a tie-breaker, properties must respect order or test that specific policy.

### Non-matching rules

Adding a rule whose condition is always false must not change decision results, unless the engine defines observable audit/reporting semantics.

### Duplicate rules

Adding a duplicate rule may:
- Leave outcome unchanged while increasing activation count.
- Be rejected by the validator.
- Trigger multiple actions if allowed by semantics.

Properties must reflect the rule engine contract rather than assuming duplicates are harmless.

### Priority

If a higher-priority rule fires under a policy that executes only the highest-priority rule, adding lower-priority rules must not change the winner. If the engine fires all matching rules, test agenda ordering.

### Conflict resolution

Generate conflicting rule sets and check winners by priority, salience, specificity, or configured policy. A simple reference resolver can serve for comparison.

### Action traces

Record action calls and their order. Properties verify actions do not run when rule conditions are false, actions do not execute twice if idempotency is required, and failed actions are reflected accurately.

## 16. Properties for Workflow and State Machine DSLs

Workflow DSLs typically require testing sequences of actions rather than single inputs.

### State invariants

Examples:
- Completed processes have no active tasks.
- Cancelled processes dispatch no new tasks.
- A task has at most one active owner at a time if required by contract.
- Join-all completes only after all mandatory branches finish.
- Retry counts never exceed max attempts.
- Cancelled timers never fire.

### Model-based testing

Build a small state machine model independent of the implementation. A generator produces command sequences like `start`, `signal`, `advance time`, `retry`, `cancel`, and `resume`. Compare model state with engine state after each command.

### Sequence generation

A sequence might be:
1. Start instance.
2. Complete first task.
3. Advance virtual clock.
4. Deliver callback.
5. Trigger retry.
6. Cancel instance.

The generator must know which commands are valid in the current state or deliberately generate invalid commands to verify rejection.

### Virtual time

Use a simulated clock instead of real sleeps to test timeouts, schedules, and retries. This keeps tests fast and reproducible.

### Parallel branches

Generate multiple branches completing in varied orders. Final states must obey join policies regardless of valid scheduling interleavings.

### Event duplication and ordering

Generate duplicate, delayed, or reordered events if supported by the runtime. Verify idempotency, sequence handling, and final state.

### Compensation

If a step fails after side effects, properties can confirm compensations run in the right order and final state complies with the saga contract.

## 17. Generators and Shrinkers for Workflows

Workflow ASTs are structurally more complex than expressions.

### Generating valid workflow graphs

Start from an acyclic graph or supported flow model. Generate start, task, gateway, join, and terminal nodes; then add edges satisfying reachability/dependency constraints.

### Ensuring terminal paths

If the DSL requires every path to terminate, the generator must ensure each branch has a path to a terminal node. For negative testing, deliberately generate graphs lacking terminal paths.

### Generating parallelism

Generate compatible parallel splits and joins. Join-all requires all branches; race gateways may apply cancellation policies.

### Generating loops

If the DSL supports loops, cap iteration counts in tests and use virtual execution budgets to prevent infinite execution.

### Shrinking graphs

Remove unrelated branches, collapse subprocesses, drop intermediate nodes, lower loop counts, and simplify conditions. The shrinker must preserve the execution path reproducing the bug.

### Preserving causal sequences

For command sequences, shrinking must retain prerequisite commands. Dropping `start` or task completion might prevent a later `cancel` command from testing the same failure.

## 18. Property-Based Testing in Java with jqwik

jqwik is a popular property-based testing framework for Java that integrates with the JUnit Platform.

Example property:

~~~java
import net.jqwik.api.ForAll;
import net.jqwik.api.Property;

class ArithmeticProperties {

    @Property(tries = 500)
    void additionIsCommutative(
            @ForAll int left,
            @ForAll int right) {

        long first = (long) left + right;
        long second = (long) right + left;

        assertEquals(first, second);
    }
}
~~~

The example uses `long` to avoid `int` overflow in the property itself. When testing DSL integer semantics, align the oracle with the language's overflow rules.

### Basic generators

~~~java
import net.jqwik.api.Arbitraries;
import net.jqwik.api.Arbitrary;

Arbitrary<Integer> smallIntegers() {
    return Arbitraries.integers().between(-1000, 1000);
}
~~~

### AST generators

~~~java
Arbitrary<Expr> literals() {
    return Arbitraries.integers()
        .between(-100, 100)
        .map(IntLiteral::new);
}

Arbitrary<Expr> expressions() {
    return Arbitraries.recursive(
        literals(),
        children -> Combinators.combine(
            children,
            Arbitraries.of(BinaryOperator.values()),
            children
        ).as(BinaryExpr::new),
        5
    );
}
~~~

This is an illustrative example; control depth/size, type compatibility, and operator domains. Division can generate a zero divisor; that suits error-semantics testing but must be excluded from properties requiring finite numeric results.

### Parse-format-parse property

~~~java
@Property
void formattingPreservesAst(@ForAll("validExpressions") Expr expression) {
    String source = formatter.format(expression);
    Expr reparsed = parser.parseExpression(source);

    assertEquals(
        canonicalize(expression),
        canonicalize(reparsed)
    );
}
~~~

### Interpreter/compiler equivalence property

~~~java
@Property
void compiledAndInterpretedResultsMatch(
        @ForAll("wellTypedPrograms") Program program,
        @ForAll("validInputs") RuntimeInput input) {

    Object interpreted = interpreter.evaluate(program, input);
    Object compiled = compiler.compile(program).execute(input);

    assertEquals(normalize(interpreted), normalize(compiled));
}
~~~

### Reproducibility

When jqwik finds a counterexample, save the seed/report and add the shrunk case to the regression corpus if it is a real bug. Never discard a counterexample simply because a single rerun on a developer machine passed.

## 19. Property-Based Testing with QuickTheories

QuickTheories is another Java option providing generators and property assertions.

Conceptual example:

~~~java
qt()
    .forAll(integers().all())
    .check(value -> {
        String source = literalFormatter.format(value);
        int parsed = parser.parseInteger(source);
        return parsed == value;
    });
~~~

Exact syntax depends on library version. When choosing a framework, consider:
- Support for recursive `Arbitrary` construction.
- Custom shrinking.
- Seeds and replay.
- JUnit/Gradle integration.
- Failure diagnostics.
- Generator performance.
- APIs for sample classification/distribution.

Do not pick a framework purely for concise syntax. For DSLs, custom generators and shrinkers usually matter more.

## 20. Decoupling Generators from the Production Parser

Generators must not invoke the production parser to decide everything about valid inputs and then use that same parser as the oracle. If the generator accepts only ASTs accepted by the parser, parser bugs on a production rule may go unnoticed.

### Independent AST constructors

Build ASTs via constructors/model builders and check invariants independently. Then serialize into source.

### Grammar models

If the grammar is defined as metadata, the generator can use the grammar model while still testing the parser implementation independently.

### Reference implementations

For a DSL subset, build a simple, slower, crystal-clear parser/evaluator as an oracle. Compare it against the production implementation.

### Golden corpora

Store canonical ASTs or semantic results for representative programs. Property tests add randomized inputs while the golden corpus protects core contracts.

### Avoiding shared bugs

If the generator and parser share a broken precedence table, both may agree on wrong semantics. An independent oracle or metamorphic law reduces this risk.

## 21. Distribution, Coverage, and Classification

High trial counts do not guarantee good exploration. Understand how inputs are distributed.

### Uniform distributions

Sampling uniformly across values causes boundaries to appear rarely. Across 32-bit integers, uniform sampling almost never hits `MIN`/`MAX`.

### Boundary-biased generation

Deliberately increase probabilities for:
- Zero, one, minus one.
- Min/max integers.
- Empty and singleton collections.
- Empty strings, long strings, Unicode.
- Near-limit nesting.
- Optional missing/null/present states.
- Duplicate keys and duplicate declarations.
- Boundary dates/times.

### Classify and collect

Frameworks can classify samples by production, depth, type, operator, or branch. If 90% of samples are literals, tests are not exploring binary expressions despite high trial counts.

### Coverage targets

Set minimum targets for each production or category. If generators fall short, adjust distributions.

### Pairwise and combinatorial coverage

Some bugs occur when two factors combine, such as nullable `Decimal`s inside nested collections or Unicode identifiers in imported modules. Pairwise/combinatorial strategies complement random generation.

### Rare paths

Very rare grammar branches may require dedicated generators or explicit example tests. Do not expect random testing to discover every path automatically.

## 22. Preconditions and Assumptions

Properties may hold only on a subdomain of inputs.

For instance, addition is commutative when there are no side effects and overflow semantics do not break the law. Under wraparound `int`s, addition remains commutative modulo $2^{32}$; if the DSL traps overflow, the operation may fail depending on operands. The property must reflect this accurately.

### Preconditions

Preconditions define valid inputs. Generators should construct valid inputs upfront, reducing discarded samples.

### Assumptions

Some frameworks offer `assume`/filters to skip unsuitable samples. Over-filtering wastes time and runs far fewer actual cases.

### Generate by construction

Prefer constructing valid inputs directly over generating arbitrary inputs and discarding most of them. For instance, generate non-zero divisors via range exclusions rather than post-filtering.

### Negative properties

For invalid inputs, properties should state expected rejections/diagnostics. Do not use assumptions to filter out invalid inputs when the goal is testing the validator.

### Undefined behavior

If the language specification leaves a case undefined, properties should not assert one specific output. Verify that the engine returns a clear category or rejects the input per policy.

## 23. Determinism, Randomness, and Flaky Tests

Property-based tests use randomness yet must remain reproducible.

### Seed logging

Upon failure, log the seed, trial count, shrunk counterexample, generator version, and DSL language version.

### Fixed seeds in regressions

Use fixed seeds to replay past bugs, but avoid locking the entire property suite to one static seed. That reduces exploration.

### Random seeds in CI

Use fresh seeds per build or a scheduled seed rotation. On failure, CI must output full details needed for replay.

### Nondeterministic runtimes

If the DSL includes concurrency, timers, or random functions, tests must inject deterministic clocks/random sources and control schedulers. Otherwise failures cannot be reproduced.

### Stable ordering

Do not compare collections by order unless guaranteed by contract. Canonicalize results or compare by key.

### Environment dependencies

Locales, timezones, default charsets, filesystem ordering, and system clocks can make properties flaky. Inject explicit configurations/environments.

## 24. Stateful Properties and Model-Based Testing

Single properties typically verify single operations. Stateful engines require testing operation sequences.

### Model state

Create a lightweight model representing expected state, such as process status, active tasks, retry counts, and completed branches.

### Commands

Commands are actions like `start`, `complete task`, `signal`, `advance time`, `retry`, `pause`, `resume`, or `cancel`.

### Preconditions

Each command has validity preconditions. For example, completing a task is valid only while the task is active; resuming is valid only when the instance is suspended.

### Postconditions

After each command, compare the model against the implementation. For invalid commands, the engine must reject per contract without illegal state changes.

### Sequence shrinking

When a sequence fails, the shrinker strips unrelated commands and shrinks command arguments to produce a shorter sequence.

### Persistence/restarts

Model-based tests can inject restarts mid-sequence. After recovery, engine state must match the model without duplicating side effects.

### Parallel schedules

Generate interleavings of event/worker completions. Use a deterministic scheduler to control ordering and replay failures.

## 25. Fuzzing and Property-Based Testing

These two techniques are closely related yet distinct.

| Technique | Input generation | Primary goal |
|---|---|---|
| Property-based testing | Structured generators and explicit properties. | Verify invariants/semantics. |
| Grammar-based fuzzing | Grammar-driven generators. | Explore parser/runtime across diverse sources. |
| Mutation fuzzing | Mutate seed corpus. | Find crashes and edge cases. |
| Coverage-guided fuzzing | Select inputs via code coverage. | Expand execution paths. |
| Differential fuzzing | Compare multiple implementations. | Find semantic disagreements. |

### Grammar-based fuzzing

Generate valid source per grammar, then mutate delimiters, keywords, literals, or nesting to test the parser and recovery.

### Mutation fuzzing

Start from known sources and delete, repeat, swap tokens, insert Unicode, or change literal lengths.

### Coverage guidance

Coverage-guided fuzzers discover inputs reaching unexplored parser branches. Enforce resource limits and triage crashes/hangs.

### Property oracles

Fuzzing needs an oracle to tell whether output is wrong. Properties such as parser crash freedom, interpreter/compiler equivalence, or round-trip semantics serve as oracles.

### Regression corpora

Every discovered crash or semantic mismatch should be saved, minimized into a small test case, and run in the regression suite.

## 26. Testing the Parser with Arbitrary Source

Not every input is valid. The parser must handle arbitrary inputs within resource bounds.

Useful properties:
- Parser does not crash on any byte/text input within bounds.
- Parsing always finishes within a defined budget.
- Every diagnostic span lies within the source.
- Error recovery always makes progress or terminates.
- Parser produces no nodes with null child references violating contract.
- Reparsing the same source/version yields stable results.
- Oversized or overly deeply nested inputs are rejected cleanly.

### Invalid UTF-8

If APIs accept bytes, generators can produce malformed byte sequences. Decoders must report appropriate errors rather than silently replacing bytes if the contract mandates strict decoding.

### Unterminated literals/comments

Generate unclosed strings, unclosed block comments, and incomplete escapes. Check diagnostic locations and recovery.

### Token boundaries

Generate truncated operators, long identifiers, incomplete number exponents, and malformed Unicode surrogates.

### Resource exhaustion

Generate deep nesting, giant tokens, and backtracking-heavy grammar patterns. Confirm the parser enforces budgets.

### Crash-only properties are insufficient

A parser may avoid crashing while building a wrong AST. Combine with structural invariants, differential parsing, and round-trip properties.

## 27. Properties for Name Resolution and Type Checking

Resolvers/type checkers manage scope and dependency state.

### Scope visibility

Variables declared in an inner scope must not be accessible outside that scope unless the language supports escaping.

### Shadowing

Declaring a same-named variable in an inner scope must follow shadowing rules. Upon exiting the scope, the outer binding must be restored.

### Alpha-renaming

Renaming a variable and all its references to a non-conflicting name must preserve semantics. This is a useful metamorphic property for symbol binding.

### Reference resolution

Every resolved reference must point to a valid declaration. Missing references must emit diagnostics instead of returning null symbols that crash later passes.

### Type soundness relation

If the type checker accepts an expression of type `T`, the evaluator must return a value in domain `T` per semantics. Properties can generate well-typed expressions and evaluate them.

### Generic substitution

Generate valid generic types and substitutions, verifying type inference/substitution preserves results under equivalent applications.

### Import graphs

Generate module dependency graphs with versions and cycles. The resolver must resolve dependencies accurately and detect cycles per policy.

## 28. Properties for Optimizers and Code Generators

Code generation is another prime area for differential/property testing.

### Generated code compiles

For every schema/program in the supported subset, generated Java code must compile cleanly.

### Generated behavior equivalence

Generated adapters/validators must behave equivalently to reference runtime validators.

### Naming stability

Identical schema identities/versions must generate stable type/field names per naming policy.

### Round-trip schema generation

`Schema DSL -> JSON Schema/OpenAPI -> re-import into DSL` should preserve semantics for the supported subset. Do not demand lossless round-trips when target formats cannot express source metadata; define loss boundaries explicitly.

### Optimization equivalence

Code generators may perform constant folding, dead-code elimination, or inlining. Properties compare outputs against a reference interpreter.

### Deterministic artifacts

Identical inputs and tool versions must yield byte-for-byte stable artifacts when build reproducibility is required. If metadata like timestamps are injected, strip or normalize them.

## 29. Controlling Side Effects in Property Tests

A property running hundreds of times could create files, send messages, or mutate databases. Without isolation, tests become slow and non-reproducible.

### Pure functions first

Separate pure parsing/evaluation from I/O adapters whenever possible. Properties over a pure core are fast and shrink cleanly.

### Fake services

Inject fake clocks, repositories, message publishers, and external clients. Record side-effect traces for comparison.

### Transaction rollbacks

When using a test database, each trial can run in a rolled-back transaction, bearing in mind asynchronous workers may execute outside the transaction.

### Unique test namespaces

Each trial needs distinct correlation/idempotency keys to avoid data collisions.

### Cleanup

Generators/test harnesses must clean up resources even when properties fail or shrink. Prevent earlier trials from affecting later ones.

### Side-effect equivalence

Compare operation traces rather than only final outputs. Two implementations may return the same value while emitting different message counts.

## 30. Organizing Property Suites in CI

Property tests can take longer than fixed unit tests. Split into profiles.

### Fast suite

Run moderate trial counts, small generators, stable seeds, and core properties on every pull request.

### Extended suite

Run high trial counts, large inputs, deep nesting, fuzz corpora, and concurrency in nightly or scheduled pipelines.

### Regression suite

Retain every discovered counterexample, fixed tests, and minimized sources. Run frequently since cost is usually low.

### Performance suite

Measure generator/property timing separately from parser runtime. Avoid rigid timing assertions in unit tests due to noisy CI environments.

### Failure artifacts

CI should save:
- Seed.
- Shrunk counterexample.
- DSL source or AST serialization.
- Generator parameters/version.
- DSL language version.
- Engine/compiler version.
- Relevant runtime configuration.
- Redacted traces/logs.

### Flaky triage

If a property fails only under parallel execution, inspect shared state, random seeds, static caches, test resources, and schedulers. Never mask race conditions with infinite test retries.

## 31. Evaluating Generator Quality

A good generator does not merely create many inputs; it creates inputs with high testing value.

### Validity rate

For valid-input generators, most samples must be valid for the target stage. If 99% of samples are rejected by the type checker, the generator is not exploring semantics.

### Structural diversity

Track depth, node counts, production distributions, operator frequencies, type combinations, and scope sizes.

### Boundary frequency

Ensure min/max, empty, singleton, null, duplicates, deep nesting, and long literals appear frequently enough.

### Shrink quality

Are shrunk counterexamples easy to understand? Do they preserve the bug? Does shrinking finish fast enough?

### Mutation sensitivity

A strong property should fail when representative bugs are injected into the implementation. Mutation testing evaluates whether properties actually catch bugs.

### Independent oracles

Assess whether generators/oracles depend on the same implementation under test.

### Seed diversity

Run varied seeds while saving failing ones. Rotate seeds by commit/build ID while keeping a fixed seed set for regressions.

## 32. Comprehensive Example: Testing a DSL Parser and Evaluator

Suppose the DSL supports integer literals, unary minus, addition, subtraction, multiplication, and parentheses. We want to confirm parser and evaluator consistency.

AST model:

~~~java
sealed interface Expr permits IntLiteral, UnaryExpr, BinaryExpr {}

record IntLiteral(long value) implements Expr {}

record UnaryExpr(char operator, Expr operand) implements Expr {}

record BinaryExpr(char operator, Expr left, Expr right) implements Expr {}
~~~

Generators construct depth-bounded ASTs, a serializer adds parentheses per precedence, and the parser parses the source.

~~~java
@Property(tries = 500)
void parseFormatPreservesExpression(
        @ForAll("expressions") Expr expression) {

    String source = formatter.format(expression);
    Expr parsed = parser.parse(source);

    assertEquals(
        canonicalize(expression),
        canonicalize(parsed)
    );
}
~~~

Another property compares the evaluator against a reference evaluator:

~~~java
@Property(tries = 500)
void optimizedEvaluatorMatchesReference(
        @ForAll("safeExpressions") Expr expression) {

    long expected = referenceEvaluator.evaluate(expression);
    long actual = optimizedEvaluator.evaluate(expression);

    assertEquals(expected, actual);
}
~~~

The `safeExpressions` generator should avoid division by zero if division exists in the grammar, and handle overflow per defined semantics. To test divide-by-zero errors, write a separate property for exceptions/error codes.

### Why two properties?

The round-trip property checks that the parser/formatter preserves the AST. The differential evaluator property checks runtime semantics. One property can pass while the other fails; separating them helps localize bugs.

### Adding metamorphic relations

Valid whitespace/comments can be inserted into source, reparsed, and compared against canonical ASTs. Parentheses can be added around expressions to confirm evaluation results remain unchanged.

## 33. Common Mistakes When Writing Property-Based Tests

**Overly weak properties.** Checking only that the parser does not crash misses wrong ASTs. Add invariants, differential tests, or round-trips.

**Generators producing only trivial inputs.** Tests never touch nested expressions, imports, enums, or boundaries. Monitor distributions and weight productions.

**Generators creating too many invalid inputs.** Semantic properties never execute because samples are rejected early. Generate valid inputs by construction.

**Lack of suitable shrinkers.** Thousand-line failing sources are hard to debug. Shrink ASTs, graphs, or command sequences structurally.

**Assumptions filtering too many samples.** Tests execute few useful trials and run slowly. Design generators for the right domain instead of heavy filtering.

**Using the same implementation as the oracle.** Both paths share the same bugs. Build an independent reference model or use metamorphic laws.

**Ignoring overflow and undefined behavior.** Mathematical properties mismatch DSL semantics. Specify domains and arithmetic policies clearly.

**Comparing unnormalized results.** Collection ordering, `Decimal` scale, or diagnostic wording causes false failures. Normalize per contract without erasing meaningful differences.

**Non-replayable random tests.** Missing seeds or counterexamples. Save complete reproduction metadata.

**Running high trial counts without coverage checks.** Large sample counts do not guarantee rare productions are reached. Classify and measure distributions.

**Properties with unisolated side effects.** One trial pollutes another. Use fake services, isolated namespaces, and cleanup.

**Not keeping regression counterexamples.** Old bugs reappear after generator updates. Save minimized inputs as regression fixtures.

**Running property tests only nightly.** Serious bugs slip past PRs. Keep a fast property suite in regular CI.

## 34. Workflow for Applying Property-Based Testing to DSLs

An adoption workflow can include:

1. **Select contracts:** identify whether the parser, formatter, evaluator, schema validator, rule engine, or workflow runtime is under test.
2. **Write properties:** state invariants, algebraic laws, metamorphic relations, or equivalences.
3. **Define domains:** distinguish valid, invalid, undefined, and unsupported inputs.
4. **Design models:** ASTs, schemas, workflow graphs, runtime state, or command models.
5. **Build generators:** grammar-aware, type-aware, scope-aware, and boundary-biased.
6. **Build shrinkers:** reduce trees, sources, graphs, and command sequences while preserving test conditions.
7. **Choose oracles:** expected models, reference interpreters, canonical forms, or differential implementations.
8. **Tune distributions:** production coverage, depth, size, edge values, and rare branches.
9. **Establish reproducibility:** seeds, generator versions, DSL versions, and counterexample artifacts.
10. **Integrate with CI:** fast suite, regression suite, and extended suite.
11. **Analyze failures:** replay, shrink, identify root cause, and add regression tests.
12. **Track quality:** mutation sensitivity, coverage distributions, shrink times, and flaky rates.

## 35. Checklist for Reliable Property Tests

Before promoting a property to CI, confirm:

- Does the property state a meaningful invariant per the language specification?
- Are preconditions and input domains defined?
- Does the generator produce the right kind of inputs needed by the test?
- Does the generator bound depth, size, and resources?
- Are boundary values and rare grammar productions included?
- Are samples classified to track distribution?
- Does the shrinker preserve conditions needed to reproduce the bug?
- Is the oracle independent of the implementation under test?
- Are results normalized per semantics?
- Can random seeds and counterexamples be replayed?
- Do tests isolate side effects and shared state?
- Are invalid inputs and error recovery tested where appropriate?
- Is there a regression corpus for discovered bugs?
- Does CI balance fast and extended suites appropriately?
- Are generator versions, DSL versions, and engine versions saved on failure?
- Are flaky rates and mutation sensitivity monitored?

## 36. Deliverables After Designing Property-Based Testing

A complete DSL property-based testing strategy typically provides:

- **Property catalog:** invariants, algebraic laws, metamorphic relations, and differential equivalences.
- **Input models:** characters, tokens, ASTs, sources, schemas, workflow graphs, runtime data, and command sequences.
- **Generator library:** grammar-aware, type-aware, scope-aware, boundary-biased, and invalid-input generators.
- **Shrinker library:** AST, source, schema, graph, and stateful sequence shrinkers.
- **Oracle strategy:** reference implementations, canonical forms, model states, and semantic comparisons.
- **Parser properties:** token spans, deterministic parsing, round-trips, whitespace invariance, and error recovery.
- **Runtime properties:** interpreter/compiler equivalence, optimizer preservation, evaluation order, and state invariants.
- **Schema properties:** generated payload validation, serialization round-trips, default/null behavior, and compatibility.
- **Rule/workflow properties:** conflict resolution, branch/join, retries, cancellations, timeouts, and compensation.
- **Reproducibility:** seeds, counterexamples, source versions, generator versions, and runtime configurations.
- **CI profiles:** fast, regression, extended, fuzzing, and performance runs.
- **Quality metrics:** production coverage, distribution, shrink quality, mutation sensitivity, and flaky rates.

Property-based testing expands DSL test coverage by verifying laws across purposefully generated inputs. Its value lies not in sheer random trial counts, but in combining precise properties, grammar- and semantics-aware generators, shrinkers yielding minimal counterexamples, independent oracles, and full replayability. For DSLs, it applies across lexers/parsers, formatters, type checkers, interpreters/compilers, optimizers, schema serializers, rule engines, and workflow state machines. When counterexamples become regression tests and generator distributions are monitored, property-based testing becomes a continuous bug-finding engine complementing business examples and integration tests.
