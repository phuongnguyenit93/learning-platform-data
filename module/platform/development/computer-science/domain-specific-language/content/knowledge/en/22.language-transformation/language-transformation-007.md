# Semantic Preservation

## 1. What Is Semantic Preservation?

During the transformation of a Domain-Specific Language (DSL), a compiler or tool may alter program representations: normalizing syntax, building an AST, lowering to IR, optimizing expressions, or generating code for a target language. **Semantic preservation** is the requirement that the transformed program retains the specified meaning and behavior of the original program within defined conditions.

For example, a DSL has the expression:

~~~text
total = (price * quantity) + shipping
~~~

A normalization step may remove unnecessary parentheses:

~~~text
total = price * quantity + shipping
~~~

If the DSL's grammar and precedence specify that both expressions share the same grouping, result, and behavior, this transformation preserves semantics.

Conversely, changing it to:

~~~text
total = price * (quantity + shipping)
~~~

is not a superficial formatting change. It alters calculation structure and usually yields a different result.

Semantic preservation is not merely keeping the final value in a single example. Depending on the DSL, semantics also encompasses:

- Expression values and types.
- Evaluation order.
- State mutations.
- Side effects such as writing data or sending notifications.
- Exceptions and how errors propagate.
- Access permissions and security constraints.
- Time, currency, unit, and rounding behavior.
- Event ordering or observable workflow outcomes.

A transformation is valid only when it preserves the observable aspects required by the DSL contract.

## 2. Why Does Semantic Preservation Matter?

Language transformation generally aims to make programs easier to read, analyze, or execute efficiently. If a transformation alters meaning, users can receive wrong results even when generated code is syntactically valid.

For example, a fee-calculation DSL:

~~~text
fee = amount * rate
~~~

A generator might translate the expression to Java, SQL, or an IR. If one target rounds at each multiplication while the DSL specifies rounding only after summing, results can diverge. Both programs run cleanly yet are no longer equivalent.

Semantic preservation ensures:

- Optimizations do not alter results.
- Translating a DSL to a target language does not change business rules.
- Normalizing an AST does not discard essential information.
- Changing storage or representation preserves behavior.
- Program refactoring remains safe.
- Outputs across different backends can be compared fairly.
- A foundation exists for testing and proving compiler correctness.

In business DSLs, subtle discrepancies can affect money, access control, approval workflows, or persisted data. Therefore, clearly define what counts as observable behavior.

## 3. Program Semantics and Observable Behavior

To say two programs are equivalent, their meaning must first be defined.

A program can be understood through:

- Return values.
- Post-execution state.
- Sequence of side effects.
- Exceptions or errors.
- Interactions with the environment.
- Timing or event order when part of the contract.

### 3.1 Return Value Alone Is Insufficient

Two programs may return the same number while causing different side effects.

~~~text
original:
  log("start")
  return calculate()

transformed:
  return calculate()
~~~

If `log` is an observable behavior, the two programs are not equivalent despite returning identical values.

### 3.2 Post-Execution State

Consider:

~~~text
balance = balance - amount
~~~

A transformation might compute the new value using another expression. To preserve semantics, the post-execution `balance` state and related invariants must hold.

### 3.3 Sequence of Side Effects

Two actions:

~~~text
reserve_inventory()
charge_payment()
~~~

may not commute. If `reserve` fails, charging first could create an undesirable state. A transformation that reorders them changes behavior even though both actions get called.

### 3.4 Errors and Exceptions

If the original program raises `DivisionByZero` while the transformed program returns `0`, behavior has changed. Errors are part of semantics whenever the DSL defines how errors are observed or handled.

### 3.5 Environment

Programs execute within an environment consisting of inputs, configs, time, external state, and services. Comparing two programs requires the same environment or a clearly specified relationship between environments.

## 4. Formal Models for Describing Semantics

A general view treats program `P` evaluated in environment `E` and state `S` as producing a result, new state, and effects:

\[
\operatorname{Eval}(P, E, S) = (R, S', Trace)
\]

Where:

- `P` is the program or expression.
- `E` is the environment holding bindings and configuration.
- `S` is the initial state.
- `R` is the result or error.
- `S'` is the post-execution state.
- `Trace` is the sequence of observable events or side effects.

A transformation `T` preserves semantics if `P` and `T(P)` exhibit equivalent behavior across all environments and states within the applicable scope.

Illustrative notation:

\[
P \simeq T(P)
\]

This notation is meaningful only once the equivalence relation is defined. Some DSLs care only about the final value; others must consider traces, errors, and state.

### 4.1 Big-Step Semantics

Big-step semantics describes a program from start to final outcome:

\[
\langle e, \sigma \rangle \Downarrow v
\]

Read as: expression `e` in state \(\sigma\) evaluates to value `v`.

If expressions have side effects, the model extends to:

\[
\langle e, \sigma \rangle \Downarrow (v, \sigma')
\]

Transformations must preserve the relation between the result and new state.

### 4.2 Small-Step Semantics

Small-step semantics describes individual transition steps:

\[
e \rightarrow e'
\]

It is helpful when evaluation order, intermediate states, exceptions, or loops matter.

For example:

~~~text
(1 + 2) * 3
    -> 3 * 3
    -> 9
~~~

A transformation may produce a different sequence of steps while still ending in equivalent behavior. Then, individual steps need not match identically; one must show steps simulate one another under the chosen relation.

### 4.3 Operational and Denotational Views

Operational semantics focuses on how a program executes. Denotational semantics maps a program to a mathematical object representing its meaning.

These two views support different goals:

- Operational semantics helps verify ordering, state, and effects.
- Denotational semantics helps prove two expressions share the same abstract meaning.

Formal notation is not mandatory for every transformation. However, a sufficiently clear semantic model is needed to state correctness conditions.

## 5. Levels of Semantic Equivalence

The word "equivalence" can mean several things.

### 5.1 Value Equivalence

Two expressions produce the same value on a set of inputs:

~~~text
2 * 3
3 + 3
~~~

If numeric domain and data types define multiplication and addition as non-overflowing integers, both expressions share the value `6`.

### 5.2 State Equivalence

Two programs produce the same observable state after execution. Internal state may differ if unobservable from the outside.

### 5.3 Observational Equivalence

Two programs are observationally equivalent if every observation the environment is allowed to make is identical. Observations can include outputs, exceptions, events, created files, or resource states.

### 5.4 Contextual Equivalence

Two expressions are contextually equivalent if substituting one for the other in any valid program/context causes no change in observable behavior.

This is stronger than two expressions yielding the same output in one specific test.

### 5.5 Refinement

A transformation sometimes narrows the set of possible behaviors rather than keeping exact equivalence. This may count as refinement if allowed by the specification.

For instance, a program previously allowed returning one of several unordered results; the new program chooses a deterministic order. This is valid only if the DSL contract permits implementations to pick that order.

Do not call refinement "equivalence" if users expect exact legacy behavior to remain unchanged.

## 6. Conditions and Preconditions of a Transformation

Many transformations are valid only under specific assumptions.

For example:

~~~text
x + 0  ->  x
~~~

This looks obvious, yet one must know:

- Is `x` a numeric type?
- Does addition have side effects?
- Are `NaN` or signed zero values possible?
- Can overflow or traps occur?
- Does the numeric type have special rounding rules?

A transformation should have **preconditions** specifying when it is permitted to apply.

For example:

~~~text
Transformation: x + 0 -> x
Preconditions:
  - x has an integer type with the specified arithmetic semantics
  - evaluating x has no duplicated or removed side effect
  - no observable distinction is made by the target arithmetic model
~~~

This is an abstract description. Actual preconditions depend on DSL types and semantics.

### 6.1 Hoare-Style Reasoning

A transformation can be described with precondition `P` and postcondition `Q`:

\[
\{P\}\ T\ \{Q\}
\]

where `P` states assumptions before transforming, `T` is the transformation, and `Q` states properties that must hold afterward.

### 6.2 Do Not Apply When Information Is Missing

If the compiler cannot prove preconditions hold, the safe choice is usually keeping the original program. Never assume inputs are always valid merely because a few examples run properly.

## 7. Preserving Control Flow and Evaluation Order

Evaluation order is a vital part of semantics.

For example:

~~~text
check_balance(account) and reserve_funds(account)
~~~

If `AND` short-circuits, `reserve_funds` runs only when `check_balance` returns true. Transforming it to:

~~~text
reserve_funds(account) and check_balance(account)
~~~

can alter side effects or state.

### 7.1 Left-to-Right Evaluation

If the DSL mandates left-to-right evaluation, the compiler must preserve that order whenever expressions can produce side effects or errors.

For example:

~~~text
f() + g()
~~~

If `f` and `g` mutate state, swapping call order can alter the result.

### 7.2 Short-Circuiting

For `AND`:

~~~text
false and expensive_check()
~~~

If the DSL specifies short-circuiting, `expensive_check` must not be called. Replacing it with a combinator function that always evaluates both sides can alter behavior.

For `OR`:

~~~text
true or fallback()
~~~

`fallback` must not be called if `OR` short-circuits.

### 7.3 Conditional Expressions

~~~text
if condition then a() else b()
~~~

Only one branch executes. Transforming it into:

~~~text
a() + b()
~~~

does not preserve semantics if either function has side effects or can raise an error.

### 7.4 Reordering

Reordering two expressions is safe only when they are proven independent, have no mutually affecting observable effects, and have no differences in errors or concurrency.

## 8. Side Effects and State

An expression is pure if its result depends solely on its inputs and evaluating it mutates no external state.

Potentially pure example:

~~~text
subtotal * tax_rate
~~~

Side-effecting examples:

~~~text
account.balance = account.balance - amount
send_email(customer.email)
write_audit_log(event)
~~~

### 8.1 Do Not Eliminate Side-Effecting Calls

Transforming:

~~~text
log_access()
return 0
~~~

into:

~~~text
return 0
~~~

is valid only if `log_access` has no observable side effects or those effects are specified as non-observable.

### 8.2 Do Not Duplicate Calls

Transforming:

~~~text
let x = read_next_value()
return x + x
~~~

into:

~~~text
return read_next_value() + read_next_value()
~~~

may read two different values. A side-effecting expression cannot be duplicated arbitrarily.

### 8.3 Aliasing and Shared State

Two variables can reference the same object. If the compiler assumes independence and reorders reads/writes, results can be wrong.

Alias analysis helps determine whether two expressions may access the same memory. When independence cannot be proven, preserve safe ordering.

### 8.4 Volatile and Concurrent State

In concurrent environments or with volatile variables, duplicating reads or removing a read can change observable behavior. DSL and target semantics must define memory models and required guarantees.

## 9. Exceptions, Errors, and Failure Outcomes

A transformation must not suppress observable errors.

For example:

~~~text
10 / x
~~~

If `x` equals `0`, the expression may raise an error. Transforming it into:

~~~text
if x == 0 then 0 else 10 / x
~~~

turns an error behavior into a normal value.

### 9.1 Exception Order

If two expressions can both fail, reordering them can change which exception is observed first.

### 9.2 Error Recovery

A compiler may continue analyzing after a syntax error to report additional diagnostics. However, it should not generate executable code from program parts lacking reliable semantics unless explicitly designed for such a mode.

### 9.3 Business Errors vs. Infrastructure Errors

Failing a promotion eligibility check is a business outcome. Failing to connect to a database is an infrastructure error. Transformations should not collapse both into `false` if the DSL contract distinguishes them.

## 10. Arithmetic, Overflow, and Floating-Point Numbers

Algebraic identities hold only within a specific numeric model.

### 10.1 Bounded Integers

For unbounded mathematical integers:

\[
(a+b)-b = a
\]

With bounded integers and overflow, results depend on policy:

- Wraparound.
- Trap or exception.
- Saturating arithmetic.
- Undefined or implementation-defined behavior.

For example, if addition overflows via wraparound, some identities still hold in modular arithmetic. If overflow raises an exception, reordering or dropping operations can suppress exceptions.

### 10.2 Floating-Point Numbers

IEEE 754 floating-point numbers include `NaN`, positive/negative infinity, and signed zero. Familiar algebraic rewrites may fail.

For example:

~~~text
x * 0 -> 0
~~~

If `x` is `NaN`, `x * 0` usually remains `NaN`, not `0`. If `x` is infinity, the result can also be `NaN`.

For example:

~~~text
x + 0 -> x
~~~

With signed zero, `NaN` payloads, or rounding modes, this rewrite can change observable outputs in some models.

### 10.3 Reassociation

~~~text
(a + b) + c -> a + (b + c)
~~~

For floating-point numbers, addition is not always associative due to rounding. Different groupings can yield different results.

### 10.4 Decimal and Currency

Financial DSLs may use decimal arithmetic with explicit precision and rounding modes. Never replace decimal math with `double` merely for target convenience.

Preserve:

- Precision.
- Scale.
- Rounding mode.
- When rounding occurs.
- Currency and units.
- Overflow rules.

### 10.5 Conditional Transformations

If a DSL has a fast-math or approximate-arithmetic mode, some rewrites may be permitted by contract. Document clearly that this represents an accepted precision trade-off, not exact equivalence.

## 11. Null, Unknown, and Missing Values

If a DSL has nullable types or three-valued logic, Boolean transformations must preserve the corresponding semantics.

For instance, in three-valued logic:

~~~text
unknown and false = false
unknown and true  = unknown
~~~

Two-valued Boolean laws cannot be applied blindly when values may be `unknown`.

### 11.1 Null Coalescing

~~~text
value ?? fallback()
~~~

Normally `fallback` evaluates only when `value` is null. Transforming to:

~~~text
if value is null then fallback() else value
~~~

preserves semantics if null checks and `value` evaluation match, with no mutation between two reads.

### 11.2 Missing vs. Null

If a DSL distinguishes an omitted field from a `null`-valued field, data transformations must retain presence information. Collapsing both into a single `null` can lose the meaning of defaults or update commands.

## 12. Time, Currency, and Domain Types

In business DSLs, domain types often carry rules that generic rewrites must never ignore.

### 12.1 Time and Timezones

~~~text
start_at + 1 day
~~~

is not necessarily equivalent to:

~~~text
start_at + 24 hours
~~~

With timezones and daylight saving time, a calendar day can be longer or shorter than 24 hours. The compiler must preserve exact types and time-addition semantics.

### 12.2 Currency

~~~text
100 USD + 100 EUR
~~~

may be invalid without an exchange rate or conversion policy. Transformations must not strip units or treat all monetary figures as plain numbers.

### 12.3 Units of Measure

~~~text
distance = speed * duration
~~~

Unit analysis can prove the result has type `Length`. If the generator strips unit metadata too early, subsequent steps may perform invalid operations.

### 12.4 Domain Invariants

A transformation can preserve numeric values while violating a domain invariant. For example, swapping the update order of `startDate` and `endDate` can create an invalid intermediate state if the system observes each step.

## 13. Preserving Bindings and Name Scopes

An AST transformation must keep references bound to the right symbols.

For example:

~~~text
let rate = 5

scope {
  let rate = 10
  print(rate)
}
~~~

The name `rate` inside `scope` points to the inner variable. If a transformation performs plain text replacement or moves declarations without updating bindings, `print` might resolve to the outer variable.

### 13.1 Alpha-Renaming

Renaming a local variable preserves semantics if:

- Only that exact symbol is renamed.
- Every resolved reference to that symbol is updated.
- No accidental variable capture or shadowing is introduced.
- Public names are unchanged if external APIs depend on them.

For example:

~~~text
let x = 10
print(x)
~~~

can be renamed to:

~~~text
let temporary = 10
print(temporary)
~~~

### 13.2 Variable Capture

When moving an expression into another scope, free names in the expression can be captured by an identically named declaration.

For example:

~~~text
let x = 1
function f() {
  let y = x + 1
}
~~~

If `y` is inlined or moved into a scope with a different `x`, the result can change. Transformations must rely on symbol identity and alpha-renaming to prevent capture.

### 13.3 Closures

Lambdas or closures can capture variables from outer scopes. When lowering closures into classes or callbacks in the target, preserve captured variables and when their values are read.

## 14. Common Transformations and Correctness Conditions

### 14.1 Constant Folding

Constant folding precomputes expressions depending solely on constants:

~~~text
2 * 3 + 4
~~~

to:

~~~text
10
~~~

Safe only if:

- Operators have deterministic compile-time semantics.
- Types and overflow match runtime behavior.
- There are no side effects.
- There is no dependence on clocks, randomness, or environment.
- Diagnostics or source mappings can still trace back if needed.

### 14.2 Constant Propagation

~~~text
let limit = 10
if count > limit
  reject()
~~~

can replace `limit` with `10` if the compiler proves the binding is immutable and truly constant.

### 14.3 Dead Code Elimination

~~~text
if false
  send_notification()
~~~

The branch can be removed if the condition is guaranteed `false` and skipping the branch loses no required behavior such as compile-time diagnostics or side-effecting declarations.

### 14.4 Common Subexpression Elimination

~~~text
let a = x * y
let b = x * y
~~~

can compute `x * y` once if:

- `x` and `y` do not change in between.
- Evaluation has no side effects.
- No differing state-dependent errors can occur.
- No concurrency or volatile semantics alter the result.

### 14.5 Function Inlining

~~~text
result = double(value)
~~~

to:

~~~text
result = value * 2
~~~

is semantics-preserving if the function truly equals that expression, with no side effects, exceptions, overload differences, or argument-evaluation differences.

### 14.6 Loop Transformations

Loop unrolling or loop fusion can boost performance, provided they preserve:

- Iteration counts.
- Element ordering.
- Side effects.
- `break`/`continue` conditions.
- Exception order.
- Loop-carried data dependencies.

### 14.7 Boolean Simplification

~~~text
condition and true -> condition
~~~

can hold for two-valued Booleans under matching operator semantics. If expressions involve nullable Booleans or three-valued logic, check the specific truth table.

## 15. Transforming from DSL to IR and Target Language

A compiler typically has multiple representations:

~~~text
DSL source
    |
    v
Parse tree
    |
    v
AST
    |
    v
Typed AST
    |
    v
Intermediate Representation (IR)
    |
    v
Target code
~~~

Each step must preserve the semantics needed by subsequent steps.

### 15.1 Parse Tree to AST

The AST can drop parentheses or redundant tokens, yet must retain precedence, associativity, literals, bindings, and source locations required downstream.

### 15.2 AST to Typed AST

Attaching types and symbol references must not alter program meaning. If an expression's type cannot be determined, the compiler must report an error rather than picking an arbitrary type.

### 15.3 Typed AST to IR

IR can lower high-level DSL constructs into simpler operations. For example, a discount rule can be expressed as comparisons, branches, and monetary math. Preserve:

- Trigger conditions.
- Units and types.
- Check ordering.
- Rejection or error outcomes.
- Side effects and transaction boundaries.

### 15.4 IR to Target

The target language may have semantics different from the DSL. The generator must emulate DSL semantics with equivalent target constructs rather than translating keywords literally.

For instance, if the DSL uses exact decimals and the target defaults to binary floating point, the generator must choose an appropriate decimal type or library.

## 16. Simulation Relations Between Two Representations

When source and target have different structures, individual execution steps cannot be required to match one-for-one. A simulation relation can be defined between source and target states.

Notation:

\[
S \mathrel{\mathcal{R}} T
\]

means source state `S` corresponds to target state `T`.

A preservation argument may state:

1. Initial source and target states are related.
2. Each source step is simulated by one or more target steps.
3. The state relation holds after the steps.
4. Final outcomes and observable behaviors correspond.

### 16.1 Forward Simulation

Forward simulation typically proves every source step can be simulated by the target. This reasoning style helps when translating from a DSL to a concrete target.

### 16.2 Bisimulation

Bisimulation requires both systems to simulate each other under a relation. This is a stronger requirement suited for proving two semantics behaviorally equivalent in both directions.

### 16.3 Not Every Compiler Needs Full Formal Proofs

These concepts help frame what must be preserved. In real-world projects, one can combine rule specifications, unit tests, property-based tests, differential tests, and translation validation rather than proving an entire compiler in formal logic.

## 17. Preserving Semantics in Optimization

An optimizer applies a sequence of transformations to IR or AST. Each pass needs an explicit contract:

- Input representation.
- Output representation.
- Preconditions.
- Assumed invariants.
- Semantics that must be preserved.
- Diagnostics or metadata updated.

### 17.1 Pass Ordering

Two transformations may not commute. Applying `A` then `B` can differ from `B` then `A`, especially when one pass introduces or removes constructs used by the other.

The optimizer should define a pass order or use pass dependencies.

### 17.2 Idempotence

A normalization pass should generally be idempotent:

\[
T(T(P)) = T(P)
\]

This means re-running the pass makes no further program changes. Not every optimization is idempotent, though the property is valuable for normalization and formatters.

### 17.3 Termination

If passes repeatedly create constructs that another pass rewrites back, the pipeline may fail to converge. Use strategies such as:

- Fixed pass ordering.
- Iteration bounds.
- A decreasing measure per transformation.
- Detecting repeated IR states.

### 17.4 Do Not Optimize Across Semantic Boundaries

An optimizer must not assume every function call is pure or every variable is immutable. Effect analysis, alias analysis, or trustworthy annotations are needed to verify conditions.

## 18. Semantic Preservation in Business DSLs

Business DSLs often have semantics reaching beyond ordinary arithmetic.

### 18.1 Rules and Policies

~~~text
when customer.tier == GOLD
 and order.total >= 2000000 VND
then discount 10 percent
~~~

Transformations may combine conditions or emit IR, yet must preserve:

- Both conditions must hold.
- The `VND` unit.
- Discount calculation basis.
- Ordering or short-circuiting if meaningful.
- Rules when `customer` or `order` is missing data.

### 18.2 Workflows

~~~text
reserve inventory
charge payment
confirm order
~~~

Do not reorder steps merely because the target supports parallel execution. Steps carry state dependencies and failure compensations.

### 18.3 Authorization

A transformation must not eliminate permission checks or reorder operations so an action runs prior to authorization.

### 18.4 Auditing

If the DSL requires recording audit events, transformations that drop or merge events can violate the contract even when final business results match.

### 18.5 Currency, Rounding, and Timezones

Preserve domain types, precision, rounding modes, currency conversions, and time rules. Never strip everything down to raw numbers or metadata-free timestamps if doing so loses semantics.

## 19. Semantic Preservation vs. Source Information Preservation

These two requirements are related but distinct.

**Semantic preservation** focuses on program behavior.

**Source information preservation** focuses on retaining comments, formatting, original names, source ranges, and structure for IDEs, diagnostics, or round-trips.

For example, two expressions may be runtime-equivalent while differing in comments:

~~~text
// Important business rule
discount = amount * 0.1
~~~

If the AST drops comments, runtime semantics remain intact, yet formatting or refactoring tools cannot recover the comment.

A DSL pipeline typically needs to preserve both kinds of information:

- Semantic model for the compiler.
- Trivia/source maps/metadata for tooling.

Do not treat retaining comments as a requirement of semantic equivalence unless specified by the contract, yet preserve them when tools require round-trips or source edits.

## 20. Verifying Transformations

Verification ranges from example tests to formal proofs.

### 20.1 Unit Tests per Transformation

For constant folding:

- Input AST before transformation.
- Output AST after transformation.
- Evaluation results of both trees.
- Edge cases such as overflow, division by zero, and nullable types.

Do not check output strings alone; verify semantics under the DSL model.

### 20.2 Differential Testing

Run the original program and the transformed program on the same input, environment, and state. Compare:

- Result.
- State.
- Exceptions.
- Trace.

For example:

~~~text
original = evaluate(sourceProgram, context)
transformed = evaluate(transform(sourceProgram), context)

assert equivalent(original, transformed)
~~~

The `equivalent` function must reflect the contract. Comparing only results while ignoring side effects misses bugs.

### 20.3 Property-Based Testing

Generate inputs across the domain and check properties:

~~~text
for all valid x:
  evaluate(x + 0) == evaluate(x)
~~~

Properties must be scoped by type and semantics. For floating-point or nullable values, do not apply general arithmetic laws without accounting for special cases.

### 20.4 Metamorphic Testing

Metamorphic testing uses relationships across inputs/outputs when absolute ground truth is hard to compute.

For example, if normalization is defined as idempotent:

~~~text
normalize(normalize(program)) == normalize(program)
~~~

Or two backends must be equivalent:

~~~text
runJava(generateJava(program))
    is equivalent to
runPython(generatePython(program))
~~~

### 20.5 Translation Validation

Rather than proving the entire compiler, translation validation verifies that a specific transformation run or concrete output preserves desired properties.

It can compare before/after IR, check invariants, or invoke an independent validator. This is especially valuable when optimizers are complex or involve many passes.

### 20.6 Golden Tests

Golden tests compare generated code against expected output files. They catch unintended output changes, though they do not prove semantics. Two different files can be equivalent; two files matching expected formatting can still harbor runtime bugs.

## 21. Evidence and Proof Obligations per Transformation

Each transformation should clearly document what must be proven.

Documentation template:

~~~text
Rule ID: fold-integer-add
Input: Add(IntegerLiteral(a), IntegerLiteral(b))
Output: IntegerLiteral(a + b)

Preconditions:
  - Both operands are compile-time constants
  - The DSL integer overflow policy is known
  - The operation does not raise an observable exception

Preserved properties:
  - Result value
  - Result type
  - Observable diagnostics required by the language

Validation:
  - Boundary tests
  - Differential evaluation
  - Overflow cases
~~~

### 21.1 Proof Obligations

A proof obligation is a proposition that must be established for a transformation to be deemed valid. For example:

- Expression values before and after are equal.
- All side effects retain exact count and order.
- Bindings of all identifiers remain unchanged.
- No extra exceptions are introduced and none are suppressed.
- Output types remain compatible.

### 21.2 Unprovable Rules

If a transformation fails to satisfy preconditions, the optimizer should skip it. Not optimizing is usually safer than applying a transformation based on unfounded assumptions.

### 21.3 Recording Assumptions

If semantics depend on configuration such as overflow mode or fast-math, record that config in the compilation context or IR. Never let passes guess.

## 22. Semantic Discrepancies Across Targets

A DSL may generate Java, Python, JavaScript, or SQL. Targets can differ on:

- Numeric types and overflow.
- Null and missing values.
- Boolean evaluation.
- Execution order.
- Exceptions.
- Date/time.
- Unicode and string comparisons.
- Transactions and concurrency.

### 22.1 Do Not Translate Keyword-for-Keyword

For example, a DSL has short-circuiting `AND`. If the target backend uses an operator that evaluates both operands, the generator must emit equivalent control flow rather than translating to a direct operator.

### 22.2 Runtime Support Libraries

A backend may need helper libraries to emulate DSL semantics:

- Decimal arithmetic.
- Three-valued Booleans.
- Durations and timezones.
- Null/missing distinctions.
- Error/result propagation.

These helpers are part of the translation strategy and must be versioned with the runtime.

### 22.3 Target Cannot Express Semantics

If a target cannot accurately represent a DSL behavior, there are three options:

- Use runtime support or additional lowering.
- Restrict the DSL feature on that backend.
- Report an unsupported-feature error instead of emitting wrong code.

Never silently alter semantics to fit the target.

## 23. Common Mistakes

### Comparing Only the Final Value

Two programs can return the same value while differing in side effects, state, or exceptions.

**Fix:** define the observable behavior set and compare all relevant components.

### Applying Algebraic Laws Without Checking Types

Laws valid for mathematical integers can fail for floating-point numbers, overflow, or decimals.

**Fix:** tie transformations to explicit types and arithmetic modes.

### Ignoring Evaluation Order

Reordering expressions with side effects can mutate state unexpectedly.

**Fix:** use effect analysis and preserve ordering per semantics.

### Assuming Functions Are Pure

Function calls can write logs, read clocks, hit the network, or mutate state.

**Fix:** optimize only with proof of purity or an effect contract.

### Losing Bindings When Renaming or Moving Code

String-based renaming can cause variable capture or change referenced symbols.

**Fix:** operate on symbol identities and update reference graphs.

### Testing Only Output Source

Generated code can look structurally valid while behaving wrongly.

**Fix:** combine golden tests with differential, property-based, and integration tests.

### Assuming Targets Are Equivalent

Java, Python, JavaScript, and SQL have distinct semantics.

**Fix:** define DSL semantics independently and test every backend.

### Applying Transformations Without Preconditions

An optimization may work in most cases yet fail on null, `NaN`, or overflow.

**Fix:** verify preconditions; if unprovable, keep the program intact.

## 24. Process for Designing and Verifying Transformations

When adding a transformation to a DSL compiler, follow:

1. **Define the goal:** normalization, optimization, lowering, or target translation.
2. **Define semantics:** describe results, state, effects, errors, and observations.
3. **Define equivalence scope:** value, state, trace, or contextual equivalence.
4. **Write preconditions:** types, constantness, purity, aliasing, overflow, and relevant config.
5. **Define the transformation:** input nodes, output nodes, and source mapping.
6. **State proof obligations:** properties that must hold.
7. **Update IR metadata:** preserve symbol bindings, types, effects, and source locations.
8. **Write tests:** normal, boundary, error, side-effect, and target-specific cases.
9. **Compare before/after:** use a reference evaluator or runtime whenever possible.
10. **Monitor regressions:** test across backends and compiler changes.

A transformation should be rejectable when conditions are unclear. That is normal optimizer behavior: apply only changes supported by solid evidence.

## 25. End-to-End Example: Optimizing Expressions in a Pricing DSL

DSL:

~~~text
let subtotal = unit_price * quantity
let tax = subtotal * tax_rate
let total = subtotal + tax
return total
~~~

Suppose:

- `unit_price` and `subtotal` have type `Money`.
- `quantity` is a non-negative `Integer`.
- `tax_rate` is `Decimal`.
- Calculations use decimal arithmetic.
- Rounding occurs only at specified steps.
- Local variables are immutable.

### 25.1 Constant Propagation

If `tax_rate` is constant `0.1`, the compiler can replace references with literal `0.1` provided the binding is immutable and precision is preserved.

### 25.2 Expression Inlining

Replacing:

~~~text
let tax = subtotal * 0.1
~~~

with an equivalent expression requires considering whether keeping `subtotal` avoids recomputing `unit_price * quantity` multiple times.

### 25.3 Common Subexpressions

If `subtotal` is used in multiple places, the compiler can compute it once and reuse it. This is valid if the computation is pure and inputs do not change.

### 25.4 Rounding

Do not rewrite:

~~~text
round(subtotal * tax_rate)
~~~

into:

~~~text
round(subtotal) * round(tax_rate)
~~~

unless mathematical specifications and rounding rules prove both expressions equivalent. In monetary calculations, rounding at different points usually yields different numbers.

### 25.5 Verification

Run original and optimized programs on identical inputs:

- Small values.
- Quantity equal to `0`.
- Boundary values.
- Decimals with many fractional digits.
- Values that may trigger overflow per policy.
- Invalid data error cases.

Compare total amount, currency, state, and diagnostics against the contract. If two backends yield different results, identify which backend violates DSL semantics.

## 26. Self-Check Questions

1. What does semantic preservation mean in language transformation?
2. Why is returning the same value insufficient to prove two programs are equivalent?
3. Distinguish value equivalence, observational equivalence, and contextual equivalence.
4. What is the purpose of a transformation's preconditions?
5. Why must evaluation order and short-circuiting be preserved?
6. How do side effects and aliasing affect optimization?
7. Why can algebraic laws fail for floating-point numbers?
8. How can null, unknown, currency, and timezones break a transformation?
9. How must alpha-renaming avoid variable capture?
10. How do simulation relations help prove source and target correspondence?
11. Distinguish constant folding, constant propagation, and common subexpression elimination.
12. How do differential testing and property-based testing verify transformations?
13. How does translation validation differ from proving an entire compiler?
14. Why must every target backend undergo separate semantic testing?

Semantic preservation is the core contract of every DSL transformation. By clearly defining observable behaviors, preconditions, side effects, data types, and proof obligations, a compiler can normalize, optimize, and generate code while retaining the exact meaning authored in the DSL.
