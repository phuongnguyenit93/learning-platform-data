# Distinguishing Bug Detection from Automatic Fix Generation

A Java static analysis tool can recognize that an expression poses a bug risk, yet that **does not mean the tool knows exactly how the program should be fixed**. Detecting bugs and generating fixes are two related yet distinct problems.

For example, the analyzer sees a value that may be `null` before calling `length()`. It can prove a control path leads to a dereference when the value is not guaranteed non-null. Yet the program’s intent might be rejecting the request, using a default string, skipping the record, returning an empty result, or letting an exception propagate up to the caller. Each option produces different behavior. No single syntactic replacement is automatically right in every application.

This lesson belongs to the **Rule Design and Testing** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. The goal is distinguishing diagnostics from repairs, understanding why a rule can detect well yet lack a safe autofix, designing tiers of fix proposals, building preconditions and testing Java fixes, and integrating the workflow into IDE, build, and CI.

**Core principle:** A finding answers **“what can go wrong and where is the evidence?”**. A fix answers **“how must the code change to fulfill the right intent without breaking other behavior?”**. Never conflate the two questions.

## 1. Detection and Repair Are Two Different Outputs

A static analysis rule can typically produce a diagnostic with:

- Rule ID and problem description.
- File, line, column, or logical location.
- Relevant expressions, symbols, methods, or fields.
- Trace/data paths or conditions leading to the warning.
- Severity and sometimes confidence.
- Supplementary information helping developers verify.

A fix-generation system additionally needs:

- One or more **candidate edits**.
- Preconditions determining whether current code is suitable for application.
- Rationale for choosing the fix and assumptions about intent.
- Conflict checks with other edits.
- Preview, apply, and undo mechanisms.
- Post-fix validation: parse, compile, tests, and re-analysis.

| Aspect | Bug Detection | Repair Generation |
| --- | --- | --- |
| Question | Is there a bug pattern or dangerous path? | Which change solves the problem properly? |
| Evidence | AST, types, CFG, data flow, contracts, traces | Bug evidence plus intent, preconditions, and edit scope |
| Output | Diagnostic/finding | Patch, code action, or repair candidate |
| Risk | False positives/false negatives | Wrong semantics, broken code, or hidden bugs |
| Verification | Is the finding grounded? | Is the patch accurate, safe, and appropriate? |

An analyzer can **detect accurately yet be unable to pick a fix automatically**. This is not an automation defect; it can be the right design decision when information about intent is insufficient.

## 2. Pipeline from Rule to Fix

The workflow can be modeled in steps:

~~~mermaid
flowchart TD
    A["Java source / bytecode"] --> B["Rule detector"]
    B --> C{"Evidence of violation?"}
    C -->|No| D["Do not emit finding"]
    C -->|Yes| E["Diagnostic + evidence"]
    E --> F{"Suitable repair strategy?"}
    F -->|No| G["Explanation and manual fix guidance"]
    F -->|Yes| H["Check preconditions"]
    H --> I{"Patch applicable?"}
    I -->|No| G
    I -->|Yes| J["Generate candidate edit"]
    J --> K["Preview / review"]
    K --> L["Apply patch"]
    L --> M["Parse, compile, test, analyze again"]
~~~

This is a **conceptual model**. Some IDEs show code actions directly beside diagnostics; some analyzers only emit reports while another tool handles patch generation. An automated program repair system may try multiple candidates and evaluate them against a test suite.

### Layers That Should Not Be Merged

1. **Detection:** the rule identifies the issue.
2. **Explanation:** the rule provides evidence and context.
3. **Fix proposal:** generates one or more plausible fixes.
4. **Applicability check:** verifies whether the patch fits the exact location and conditions.
5. **Validation:** checks the code after fixing.
6. **Acceptance:** developer or policy decides whether to accept.

A finding can be valid at step 1 yet fail to pass step 3 or 4. A patch can be applicable at step 4 yet still fail at step 5.

## 3. Tiers of Automated Fix Support

Not all tools use identical terminology, yet these tiers can be distinguished:

| Tier | Form | Automation Level |
| --- | --- | --- |
| **No fix** | Diagnostic and explanation | Developer decides |
| **Fix guidance** | Suggests APIs or handling approaches | Developer writes code |
| **Candidate fix** | One or more repair options | Developer chooses |
| **Quick fix / code action** | IDE generates patch at warning site | Developer previews/applies |
| **Safe automatic fix** | Tool applies patch when preconditions are clear | Can be automatic within allowed scope |
| **Automated program repair** | Generates and tests multiple candidates | Needs strong validation and approval policy |

**Quick fixes do not automatically equal safe fixes.** They can merely be convenience edits users still need to review. Likewise, an auto-fix applied cleanly as text does not guarantee the bug was properly fixed.

### When Should Autofix Not Be Offered?

- Multiple fixes exist with distinct semantics.
- Business requirements or security policies must be known.
- Object/resource ownership is undetermined.
- APIs or schemas must change across multiple modules.
- Safe remediation requires architectural changes.
- Patches may alter exception behavior or transaction boundaries.
- Tool lacks information about Java versions or framework contracts.

**Offering no autofix** is sometimes a more responsible outcome than a patch guessing intent.

## 4. Detection Confidence Differs from Fix Confidence

Separate at least three concepts:

- **Severity:** potential impact if the issue exists.
- **Detection confidence:** certainty that the diagnostic reflects a real issue under the rule’s model.
- **Fix confidence:** certainty that a candidate patch matches intent without unintended changes.

Examples:

| Situation | Detection Confidence | Fix Confidence |
| --- | --- | --- |
| Creating an exception without throwing inside a clear guard clause | High | Potentially high if changing statement directly to `throw` |
| Value may be null before dereference | High under data-flow model | Low without knowing whether to reject, default, or skip |
| SQL input reaching sink | High if source/sink models are accurate | Medium/low without knowing query structure and dynamic identifiers |
| Collection generic mismatch | High on type mismatch | Low without knowing whether the collection or argument has the right type |
| Resource opened yet unclosed on one branch | High if ownership is clear | Can be high converting to try-with-resources, yet needs scope/exception checks |

A rule can detect with high confidence yet have **no safe repair strategy**. Do not lower severity simply because no autofix exists; those two attributes answer different questions.

## 5. Why Is Detecting Easier Than Choosing a Fix?

Analyzers often only need to prove a violation condition or a possible path. For instance:

~~~java
static int length(String value) {
    return value.length();
}
~~~

If the contract permits `value == null`, the analyzer can warn about the dereference. Yet to fix it, it must know the desired behavior:

~~~java
static int length(String value) {
    if (value == null) {
        throw new IllegalArgumentException("value is required");
    }
    return value.length();
}
~~~

Or:

~~~java
static int length(String value) {
    return value == null ? 0 : value.length();
}
~~~

Or:

~~~java
static java.util.Optional<Integer> length(String value) {
    return java.util.Optional.ofNullable(value).map(String::length);
}
~~~

All three approaches can eliminate the NPE path, yet **have different semantics**:

- Reject the input.
- Accept null as length 0.
- Express an optionally absent result via `Optional`.

You cannot choose one merely from seeing `value.length()`.

### Detection Can Often Use a Narrower Abstraction

The rule only needs to know `value` has state `MAYBE_NULL`. Repair must additionally know **API contracts, callers, data, and business requirements**. Thus, repair typically requires more information than detection.

## 6. Easy-to-Fix Example: Creating an Exception Yet Forgetting to Throw

~~~java
static void requireValid(boolean valid) {
    if (!valid) {
        new IllegalArgumentException("invalid account");
    }
    performOperation();
}
~~~

`new IllegalArgumentException(...)` creates an object and discards it. If the intent was stopping when `valid == false`, the program keeps executing.

A checker can detect the pattern **exception object created but not thrown**. Once the AST confirms this is a standalone expression statement inside a check branch, a reasonable candidate fix is:

~~~java
static void requireValid(boolean valid) {
    if (!valid) {
        throw new IllegalArgumentException("invalid account");
    }
    performOperation();
}
~~~

### Why Can This Case Have High Fix Confidence?

- The expression constructs an exception.
- The resulting value is unused.
- It sits inside a conditional branch apparently meant to reject input.
- Adding `throw` is a local edit.
- Compilation and tests can be checked for both branches.

Still, the rule must inspect context. If code intentionally creates an exception to pass to a logging API or a factory with other side effects, the patch cannot be applied blindly. In this example, the expression is discarded, so no API receives the object.

**Lesson:** Fixes are safer when the rule understands structure and call-site intent, rather than just spotting the string `new Exception`.

## 7. Example Without a Universal Fix: Null Dereference

~~~java
static int userNameLength(User user) {
    return user.getName().length();
}
~~~

An analyzer can see `user` or `getName()` may be null. Yet fixes carry different meanings:

**Option A — require non-null parameter:**

~~~java
static int userNameLength(User user) {
    java.util.Objects.requireNonNull(user, "user");
    return user.getName().length();
}
~~~

This only protects `user`. If `getName()` can still return null, the later dereference remains at risk.

**Option B — check name:**

~~~java
static int userNameLength(User user) {
    if (user == null || user.getName() == null) {
        return 0;
    }
    return user.getName().length();
}
~~~

This treats missing data as length 0, which may violate business logic.

**Option C — reject invalid input:**

~~~java
static int userNameLength(User user) {
    if (user == null) {
        throw new IllegalArgumentException("user is required");
    }
    String name = user.getName();
    if (name == null) {
        throw new IllegalStateException("user name is missing");
    }
    return name.length();
}
~~~

**Option D — change contract to return an optional result:**

~~~java
static java.util.OptionalInt userNameLength(User user) {
    if (user == null || user.getName() == null) {
        return java.util.OptionalInt.empty();
    }
    return java.util.OptionalInt.of(user.getName().length());
}
~~~

Option D may require updating callers and public APIs. It is not a local quick fix.

### Conclusion for Nullness Rules

The rule should provide:

- Dereference expression and null-state trace.
- Origin of the nullable state.
- Relevant contracts/annotations.
- Where guards can be placed.

It should generate an autofix only if **null policy** is clearly defined and preconditions are strong enough. Otherwise, give guidance and let the developer choose semantics.

## 8. Conditional Example: Comparing Strings with `==`

~~~java
static boolean isAdmin(String role) {
    return role == "ADMIN";
}
~~~

If the goal is comparing **contents**, using `==` is wrong because object `==` checks reference identity. With a literal on one side, a candidate fix can be:

~~~java
static boolean isAdmin(String role) {
    return "ADMIN".equals(role);
}
~~~

This also avoids NPE when `role` is null.

Yet not every `a == b` on objects should turn into `a.equals(b)`:

~~~java
if (left == right) {
    // May be checking whether two references point to the exact same object.
}
~~~

Changing to `left.equals(right)` alters semantics and can throw NPE if `left == null`. A fixer must verify **the specific rule identified value-equality intent**, not blindly replace `==` tokens.

### Preconditions for Fixing String Equality

A safer strategy might only propose automatically when:

- One operand is a verified non-null string literal or constant.
- The other operand has type `String` or compatible per rule.
- The checker identified this as a content comparison.
- The fix places the constant on the left to avoid NPE.
- No special identity semantics exist in the contract.

If conditions fall short, only offer candidates for review or generate no fix.

## 9. Resource Leak Example: try-with-resources Is Not a Blind Substitution

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

static int readFirstByte(Path path) throws IOException {
    InputStream input = Files.newInputStream(path);
    return input.read();
}
~~~

If the method owns `input`, not closing it can leak. A usually reasonable fix:

~~~java
static int readFirstByte(Path path) throws IOException {
    try (InputStream input = Files.newInputStream(path)) {
        return input.read();
    }
}
~~~

Yet to automatically convert complex code to try-with-resources, a fixer must check:

- Does this method genuinely **own** the object, or was it passed by the caller?
- Is the resource returned or stored in a field?
- Are there multiple close paths or closes elsewhere?
- Are there multiple resources where closing order matters?
- Does `catch`/`finally` perform logic other than closing?
- Does the Java source level support try-with-resources?
- How are exceptions during `close` handled?

Try-with-resources has **suppressed exceptions** semantics that differ from some manual `finally` blocks. Thus the conversion can alter exception behavior.

**Safe fix:** apply automatically for simple structural patterns where the tool proves ownership and all exit paths. For complex control flow, only suggest converting to try-with-resources and supply the resource location.

## 10. Security Example: Detecting SQL Injection Does Not Auto-Generate Safe Queries

~~~java
import java.sql.SQLException;
import java.sql.Statement;

static void find(Statement statement, String fromRequest)
        throws SQLException {
    String sql = "SELECT id FROM users WHERE name = '" + fromRequest + "'";
    statement.executeQuery(sql);
}
~~~

A taint analyzer can identify `fromRequest` as untrusted data, trace propagation into the SQL string, and reach the `executeQuery` sink. The finding can be very valuable because the trace pinpoints **source, propagation, and sink**.

Yet a fixer must understand:

- How many parameters does the query have and in what order?
- Does the concatenated expression contain constants, dynamic identifiers, or SQL fragments?
- Is `fromRequest` a value or a column/table name?
- Are there overloads or wrappers around JDBC?
- Can the caller switch from `Statement` to `Connection`?
- Do exception and transaction handling change?

An illustrative fix when data is strictly a **username value**:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

static void find(Connection connection, String fromRequest)
        throws SQLException {
    String sql = "SELECT id FROM users WHERE name = ?";
    try (PreparedStatement statement =
            connection.prepareStatement(sql)) {
        statement.setString(1, fromRequest);
        statement.executeQuery();
    }
}
~~~

This cannot be applied mechanically to every dynamic SQL query. **Table/column names cannot be bound as values via standard placeholders**; allowlists and controlled identifier construction are required. If a query splices multiple SQL fragments, a safe fix may require API and design changes.

### Fixer Behavior in Security Rules

- Detection can report findings with traces.
- Explanation can recommend parameterized queries.
- Fix proposals are automatic only if query structure is simple enough to map placeholders and parameters reliably.
- If dynamic identifiers or unclear semantics exist, generate no automatic patch.
- After fixing, verify query behavior, parameter binding, and security regression tests.

## 11. Generic Mismatch Example: Knowing There Is an Issue Without Knowing the Right Type

~~~java
import java.util.List;

static boolean hasId(List<String> ids, int id) {
    return ids.contains(id);
}
~~~

A checker can recognize `List<String>` is incompatible with an `Integer` argument under normal usage of `contains`. Yet fixes branch in multiple directions:

~~~java
// May be right if IDs are stored as strings.
return ids.contains(Integer.toString(id));
~~~

Or changing the entire data model:

~~~java
List<Integer> ids;
~~~

Or fixing callers to pass normalized codes. No evidence inside a single finding suffices to decide which direction is right.

A fixer can automatically convert `int` to `String` only if **an established contract** confirms the list holds string IDs and normalized conversion is intended. Otherwise, the rule should report the mismatch without **generating an autofix**.

## 12. A Fix Is a Semantic Transformation, Not Just Text Editing

A patch must be evaluated by program behavior:

- Does the return value change?
- Which exceptions can be thrown before vs. after?
- Does expression evaluation order change?
- Do side effects run more or fewer times?
- Do thread visibility or synchronization change?
- Does resource ownership/lifetime change?
- Are security boundaries preserved?
- Do public APIs, binary compatibility, and serialization change?
- Do logging, metrics, and transaction behavior change?

For example, changing:

~~~java
return value != null && value.length() > 0;
~~~

to:

~~~java
return value != null;
~~~

makes the code shorter, yet the two expressions are **not equivalent** if `value` can be an empty string.

### Successful Compilation Does Not Prove a Fix Is Right

The compiler only proves code meets compilation constraints. A patch may compile yet:

- Return different results.
- Drop an exception.
- Close resources only on normal paths.
- Bind SQL parameters in the wrong order.
- Bypass an authorization check.
- Turn identity comparison into value comparison.
- Create dead code or disable tests’ ability to catch bugs.

Thus **validation must be stronger than parse/compile** whenever semantics matter.

## 13. Designing Rule and Fixer as Two Independent Components

A testable design:

~~~text
Rule:
    analyze(program, context)
        -> zero or more Diagnostic

FixProvider:
    propose(diagnostic, currentProgram, context)
        -> zero or more FixCandidate

FixCandidate:
    edits
    preconditions
    applicability
    rationale
    expectedBehavior
    validationRequirements
~~~

Do not force every rule to have a fixer. Relationships can be:

- A rule has **no fix**.
- A rule has a single fix for clear cases.
- A rule has multiple fix candidates for distinct intents.
- One fixer can serve multiple rules when semantics match.
- A finding may require **fixing in the caller or API owner**, not at the reported location.

### Pseudocode Example

~~~text
diagnostics = detector.run(compilationUnit)

for each diagnostic in diagnostics:
    candidates = fixProvider.propose(diagnostic)

    if candidates is empty:
        showExplanation(diagnostic)
        continue

    for each candidate in candidates:
        if candidate.preconditions hold:
            showPreview(candidate)
        else:
            markNotApplicable(candidate)
~~~

This is architectural pseudocode, not a specific API of Error Prone, SpotBugs, or IDEs.

### Metadata a Fix Candidate Should Carry

| Field | Purpose |
| --- | --- |
| `fixId` | Repair strategy identifier |
| `applicability` | Automatic, conditional, or manual |
| `edits` | Source regions to modify |
| `preconditions` | Conditions for edits to be valid |
| `rationale` | Why the repair fits |
| `behaviorNotes` | Semantics that might change |
| `validation` | Required compile/test/static checks |
| `confidence` | Repair confidence, separate from detection |
| `toolVersion` | Tracks fixer behavior changes |

Not every standard report format includes fix fields; platforms may store this metadata separately.

## 14. Preconditions: Conditions to Prevent Wrong Edits

Preconditions are assumptions that must hold **at the moment the patch is applied**.

For example, a fixer replacing `==` with `equals` might require:

- The current AST node is still the diagnosed comparison.
- Both operands still have compatible types.
- One operand is a non-null constant.
- The rule confirmed value-equality intent.
- The file has not changed since the candidate was generated.
- No other edit already replaced the same expression.

A resource-leak fixer might require:

- The resource variable is initialized inside the wrapped region.
- The method owns the resource.
- The reference does not escape outward.
- No second close or custom lifecycle exists.
- No `finally` logic needs preservation.
- The language level supports the proposed construct.

### Patches Against Stale Source Must Be Rejected

Suppose the IDE builds a candidate for `String role == "ADMIN"` at line 20. The user edits the file before clicking Apply. If the fixer uses old offsets without re-validating AST/version, it may corrupt unrelated code.

Safe patch application should check:

1. File identity and version/hash.
2. Range or AST node still matches.
3. Preconditions still hold.
4. Edits do not conflict.
5. Otherwise, request regenerating candidates.

**Never try to “guess the new position” and apply a stale patch onto modified source.**

## 15. Generating Patches via AST Is Better Than Text Replacement for Semantic Rules

A naive text edit:

~~~text
replace "==" with ".equals(...)"
~~~

can misfire because it does not know:

- Whether `==` compares primitives or references.
- Which operand is nullable.
- Whether it is `String` or another type.
- Expression operator precedence.
- Surrounding comments/formatting/imports.
- Whether the code sits inside a lambda, annotation, or nested expression.

A fixer using **AST and symbol resolution** can identify exact nodes and build structured edits. For large refactorings, a rewrite engine can manage imports, type references, and formatting.

However, AST edits **do not by themselves guarantee right semantics**. They only make targeting locations and constructing source syntax more reliable than text find-and-replace.

### String Equality Fix Example

If the fixer knows one side is a literal and the checker confirmed value equality, it can replace node:

~~~java
role == "ADMIN"
~~~

with:

~~~java
"ADMIN".equals(role)
~~~

That is a concrete transformation with explicit preconditions. Do not generalize it into replacing every `a == b` with `a.equals(b)`.

## 16. Overlapping Edits and Multiple Findings in the Same Code Region

A method can have multiple findings:

~~~java
static int size(String value) {
    if (value == null) {
        return value.length();
    }
    return value.length();
}
~~~

One rule may report a dereference inside the `value == null` branch; another may report an unreachable branch or contradictory condition. Two fixes may touch the same `if` block.

Applied independently, the second patch may:

- No longer satisfy preconditions.
- Overwrite the first patch.
- Produce uncompilable code.
- Make the first finding vanish while leaving another behind.
- Alter semantics in ways the original candidate did not anticipate.

### Management Strategies

- Group edits by file/range/AST node.
- Detect overlaps before applying.
- Establish precedence or prompt the user to choose.
- Re-analyze after each impactful batch of edits.
- Do not apply multiple patches generated against the same snapshot if they conflict.
- Keep raw findings so you can evaluate which findings were resolved by a single shared patch.

One patch can resolve multiple findings—for instance, a shared guard protecting two dereferences. In that case, record **one patch linked to multiple diagnostics**, rather than duplicating the same edit twice.

## 17. Distinguishing Quick Fix, Refactoring, and Automated Repair

| Form | Scope | Example |
| --- | --- | --- |
| **Quick fix** | Local edit tied to a finding | Adding `throw` to an exception statement |
| **Refactoring** | Structural change preserving intended behavior | Extracting a method, changing an API and updating call sites |
| **Recipe/rewrite** | Rule-driven transformation across many source files | Replacing a deprecated API with a newer API |
| **Automated program repair** | Generating and evaluating multiple patch candidates | Trying guards, null handling, or expression alternatives against tests |

A quick fix is easy to verify yet narrow in scope. Refactoring requires analyzing callers and binary compatibility. Automated repair can explore many candidates, yet **passing tests is not absolute proof a candidate is right**, because test suites may lack assertions or behavior coverage.

Tools such as Error Prone can emit diagnostics and some checkers supply suggested fixes; IDEs provide code actions; rewrite frameworks can run multi-file recipes. **Not every checker or finding has an autofix**, and exact support varies by tool/version.

## 18. Testing Detection: Does the Rule Report Accurately?

A rule needs at least two fixture groups:

- **Positive cases:** code that must produce findings.
- **Negative cases:** code that must not produce findings.

Example for a String equality rule:

**Positive:**

~~~java
final class PositiveStringEquality {
    boolean check(String role) {
        return role == "ADMIN";
    }
}
~~~

**Negative — intentional identity:**

~~~java
final class NegativeIdentityComparison {
    boolean same(Object left, Object right) {
        return left == right;
    }
}
~~~

If the checker only targets String content equality, it must not report this `Object` identity case.

### Verifying Diagnostics

Detection tests should verify:

- Rule ID.
- Primary location.
- Message or stable message properties.
- Severity if part of the contract.
- Diagnostic count when multiple nodes exist.
- Contexts that must not report.
- Relevant Java versions and expression types.

Do not assert merely “some warning occurred.” An unrelated compiler error can fail the test and give a false impression that the rule detected properly.

## 19. Testing Fixers: Output After Repair Must Match Expectations

Detection tests do not suffice to test autofixes. Dedicated tests are needed:

~~~text
Input fixture:
    code with finding

Expected diagnostic:
    rule id + location

Expected fix:
    source after applying candidate

Assertions:
    patch applies cleanly
    output matches expected content
    does not edit unintended regions
    output parses/compiles
    rule no longer reports the fixed finding
~~~

Illustrative test example:

~~~java
// Input
static boolean isAdmin(String role) {
    return role == "ADMIN";
}

// Expected output
static boolean isAdmin(String role) {
    return "ADMIN".equals(role);
}
~~~

This is a teaching fixture. A real test also needs dependency/test harness declarations and proper rule/fixer configuration.

### Testing When No Fix Should Be Generated

An important case is **a finding must be reported without an autofix**.

Example:

~~~java
static int length(String value) {
    return value.length();
}
~~~

If `value` may be null yet the contract does not state whether to reject or default, the fixer must not choose on its own. Tests should assert:

- Diagnostic appears.
- No automatic fix is offered.
- Explanation clearly notes choosing a null-handling policy is required.

Negative tests for fixers prevent a common design flaw: **offering a fix merely because the tool can synthesize an edit**, rather than because the edit is safe.

## 20. Three-Layer Test Suite for a Rule

| Layer | Goal | Example |
| --- | --- | --- |
| **Detector tests** | Find the right patterns and avoid false positives | String equality vs. identity comparison |
| **Fixer tests** | Accurate patches applied only when conditions hold | Literal-left String comparison converted to `equals` |
| **Behavior tests** | Verify post-fix runtime behavior | `null` inputs, equality cases, exception contracts |

Add **integration tests** to check plugin execution inside `javac`/Gradle/Maven, and **regression tests** for bugs that previously caused fixers to produce faulty patches.

Do not lump everything into one giant hard-to-diagnose test. When a test fails, you need to know whether the fault lies in **matcher, preconditions, edit generation, build integration, or runtime behavior**.

## 21. Testing Fixer Boundary Cases

A reliable fixer must be tested against:

- Generic types, wildcards, and raw types.
- Null operands.
- Overloads and static imports.
- Lambdas, method references, and nested expressions.
- Comments inside expressions.
- Multi-line formatting.
- Unicode identifiers and line endings.
- Different source levels/JDKs.
- Code modified by a formatter.
- Methods inside generated sources.
- Multiple findings on the same node.
- Files modified after code-action generation.
- Colliding imports or shadowed class names.
- Checked exceptions and exception propagation.
- APIs with side effects or identity semantics.

Not every fixer needs to support every case. Yet **unsupported cases must be rejected or downgraded to manual suggestions**, never applying a potentially wrong patch.

## 22. Idempotence and Not Editing Out of Scope

A fix should usually be **idempotent**:

~~~text
applyFix(applyFix(source)) == applyFix(source)
~~~

Running the fixer a second time must not keep altering already-fixed code. This is a valuable property for automated pipelines.

Also verify:

- **Minimality:** edit only necessary regions.
- **Stability:** formatting/imports do not oscillate across runs.
- **No unrelated edits:** do not reformat the whole file when fixing one expression, unless the tool has an explicit policy.
- **No regressions:** do not introduce new findings of the same or other rules.
- **Determinism:** identical input and version produce identical candidates, if committed by the tool.

A formatter may touch the whole file for style rules. That is not necessarily wrong, yet **formatting changes** must be separated from **semantic fixes** so reviewers understand diffs.

## 23. Post-Fix Validation: From Parsing to Behavior

A candidate patch can pass through validation layers:

1. **Patch validity:** edit ranges and preconditions still hold.
2. **Syntax/parse:** valid Java source.
3. **Compile/type checking:** `javac` accepts it and symbols resolve.
4. **Rule re-run:** target finding disappears because the root cause was fixed.
5. **Regression tests:** critical behaviors are preserved.
6. **Focused tests:** previously failing branch no longer reproduces.
7. **Broader test suite:** no regressions introduced.
8. **Additional static/security analysis:** no new findings introduced.
9. **Review:** responsible human approves semantics and scope.

Not every tiny patch needs the entire test suite in the IDE before previewing. Yet patches auto-applied by CI or automated repair need validation policies commensurate with **change risk and scope**.

### Finding Disappearing Does Not Prove the Fix Is Right

A fixer might insert:

~~~java
@SuppressWarnings("SomeRule")
~~~

making the diagnostic vanish while the runtime bug remains. That is **hiding the finding**, not repair.

Validation must inspect **code behavior and traces**, not just decreasing warning counts. If a finding vanished because a file was excluded or the rule disabled, that is not proof of a successful fix either.

## 24. Testing Behavior Appropriately

For the null dereference example, tests must make policy clear.

If the contract is **reject null**:

~~~java
@Test
void rejectsMissingUser() {
    assertThrows(IllegalArgumentException.class,
        () -> service.userNameLength(null));
}
~~~

If the contract is **return an absent result**, tests must verify an empty `Optional` rather than an exception.

For SQL injection, security tests must verify:

- User values are bound as data.
- Quotes or special characters do not alter query structure.
- Dynamic identifiers (if any) are allowlisted.
- Transaction and authorization behavior remain intact.

For resource management, tests can use a fake resource to confirm `close()` is invoked on:
- Normal path.
- Early return.
- Exception from read operation.
- Exception from internal processing.

Tests must reflect API contracts, not just confirm the code compiles.

## 25. Suggested Fixes in Error Prone and Java Tools

Several ecosystems can emit **suggested fixes** attached to diagnostics:

- **Error Prone:** a checker can supply source edit suggestions via its checker fix mechanism. Not every checker offers fixes, and suggested fixes must be reviewed for semantics.
- **IDE inspections:** can offer quick fixes built on the IDE’s AST/type model; multiple options may exist.
- **PMD and linters/source analyzers:** quick-fix capabilities depend on the rule, plugin, and version.
- **SpotBugs:** mainly analyzes bytecode; fixing source requires mapping from class/method back to source and generally lacks a single universal fix for every detector.
- **Rewrite frameworks:** can execute multi-file recipes to transform source by rules; recipes do not automatically prove changes meet business requirements.

These are directional descriptions. Check **specific documentation and versions** before expecting a rule to have an autofix or a plugin to apply patches during builds.

### Detection Tools and Rewrite Engines Can Be Separate

An SAST tool may report an SQL injection trace; a separate rewrite recipe may convert certain JDBC patterns to parameterized queries. Combining them is safe only when the recipe has **preconditions** and matching tests. Never assume that because a tool finds an issue, a rewrite engine can automatically fix every instance.

## 26. Classifying Repair Strategies by Risk

| Fix Category | Conditions | Recommended Operation |
| --- | --- | --- |
| **Mechanical / syntax-level** | Clear, local semantic transformation | Can offer quick fix after thorough testing |
| **Contract-preserving** | Preserves API/behavior per known contract | Preview and compile/test |
| **Policy-dependent** | Requires choosing reject/default/skip/propagate | Offer multiple choices, do not auto-apply |
| **Cross-file/API change** | Modifies callers, interfaces, or schemas | Reviewed refactoring |
| **Security-sensitive** | Queries, authorization, cryptography, trust boundaries | Strict validation and review |
| **Architecture-level** | Changes ownership, concurrency, or transactions | Manual guidance/plan, no simple quick fix |

Never judge a fix safe solely by small line diff count. A single-line change from `==` to `equals` can alter identity semantics. Conversely, a multi-file refactoring can be the right fix if it preserves contracts and is tested.

## 27. Multi-Option Fixes: Showing Developers the Trade-Offs

When no single repair exists, UIs can present choices:

~~~text
Finding: value may be null at value.length()

Option A: Reject null
  - Add guard and throw exception
  - Preserves fail-fast behavior, yet requires defining exception contract

Option B: Provide default
  - Use default value
  - Changes behavior for null inputs

Option C: Propagate absence
  - Return Optional or absence-representing type
  - May require updating callers/API

Option D: Fix upstream contract
  - Guarantee producer never returns null
  - Fix at source if contract requires non-null
~~~

The options are not equivalent. The system should state **consequences and scope** rather than just labeling them “Fix safely.”

Once an option is selected, update preconditions and validation to match its semantics. A rejected candidate should not be silently re-suggested/re-applied on the next run without a new decision.

## 28. Conflicts Between Fixes and Evolving Code

A common IDE scenario:

1. Analyzer creates a finding on snapshot S.
2. Fix provider builds an edit at range R.
3. Developer edits the file, producing snapshot S2.
4. User clicks Apply on the old candidate.

Without checking, range R may no longer point to the original expression.

A safe fix engine should:

- Bind candidates to document version or content hash.
- Re-resolve the AST node when applying.
- Re-check preconditions one final time.
- Reject the patch if the target vanished or changed meaning.
- Regenerate diagnostics/fix candidates on the new snapshot.

In CI, source is usually fixed during a workspace build; yet automated repair tools must still verify patches apply to the exact revision and are not overwritten by concurrent jobs.

## 29. Interactions Among Multiple Fixes

Two fixes can be independent or dependent:

- Two different files with no dependency.
- Two edits in one file whose ranges do not overlap.
- Two fixes modifying the same expression.
- Fix A changes an API, invalidating Fix B’s precondition.
- Fix A changes imports while Fix B relies on old imports.
- One larger patch resolves multiple diagnostics.

A batch repair must compute an **edit set**, detect overlaps, and determine ordering. After applying a group of edits, re-analyze to confirm which findings remain.

Never apply a batch of patches generated from **one old snapshot** if patches might overlap. Generate fresh candidates after each batch or use controlled edit merging.

## 30. API Design for Custom Rules with Repairs

A rule framework can decouple detectors and fixers:

~~~java
interface Detector<C> {
    java.util.List<Diagnostic> analyze(C context);
}

interface FixProvider<C> {
    java.util.List<FixCandidate> propose(
        Diagnostic diagnostic, C context);
}
~~~

Mock data model:

~~~java
record FixCandidate(
    String id,
    String description,
    String applicability,
    java.util.List<TextEdit> edits,
    java.util.List<String> preconditions,
    java.util.List<String> validationSteps
) {}

record TextEdit(
    String file,
    int startOffset,
    int endOffset,
    String replacement
) {}
~~~

This is an **illustrative API**, not a built-in interface in Error Prone or the JDK. Real implementations typically operate on AST nodes, source positions, and compiler contexts rather than raw offsets alone.

### Detector Responsibilities

- Detect exact rule conditions.
- Supply primary locations and evidence.
- Emit no diagnostics outside scope.
- Include positive/negative tests.
- Never depend on a fixer to determine a finding.

### Fixer Responsibilities

- Propose edits only when sufficient info exists.
- Declare preconditions.
- Produce minimal edits.
- Avoid altering semantics outside the goal.
- Include expected-output tests.
- Decline ambiguous cases.

A good detector remains useful even when **it has no fixer**.

## 31. Measuring Fixer Quality Separately from Detector Quality

A rule dashboard can measure:

| Metric | Meaning |
| --- | --- |
| Detection precision/recall on fixtures | How accurately the rule detects |
| Fix availability | Share of findings with candidate fixes |
| Applicability rate | Share of candidates meeting preconditions |
| Apply success rate | Share of patches applying cleanly |
| Compile success | Share of fixed code compiling |
| Test pass rate | Share of patches passing matching tests |
| Acceptance rate | Share of candidates accepted by developers |
| Regression rate | Share of fixes introducing new bugs |
| Manual override/revert | Share of patches edited or reverted |

Do not optimize naively for **highest autofix percentage**. A complex security rule may be right to provide only guidance, whereas forcing automatic patches risks dangerous semantic changes.

Metrics must clarify denominators. For instance, `fix availability` should be computed over **findings the rule is designed to fix**, not all findings across all rules.

## 32. Appropriate Workflows for IDE, Build, and CI

### In the IDE

- Display diagnostics and evidence.
- Separate quick fixes from refactorings.
- Clearly state whether a candidate applies automatically or requires a choice.
- Preview diffs before applying.
- Reject stale candidates when files change.
- Allow undo.

### In the Build

- Run detectors as part of compile or analysis tasks.
- Optionally run fixers in **dry-run/check** mode to report available patch proposals.
- Do not silently batch-modify source in regular builds unless policy explicitly mandates it.
- Keep diagnostic output and patch candidates distinct.
- Verify modified code via compilation and tests.

### In CI

- Can produce artifacts holding proposed patches or guidance annotations.
- Never auto-commit/push patches without an approved workflow.
- Set quality gates based on findings/risk, not on whether an autofix exists.
- If bots are allowed to open patches, verify exact revision, run validation, and require appropriate human review.
- Log original traces, patches, and validation results for auditing.

A finding can fail CI even with no autofix. Conversely, a style finding with an autofix does not necessarily need to fail CI.

## 33. Checklist Before Enabling Auto-Apply

~~~text
Detection:
  [ ] Rule ID and evidence clear
  [ ] Positive/negative fixtures executed
  [ ] False-positive cases verified

Repair:
  [ ] Desired semantics established
  [ ] Concrete, checkable preconditions
  [ ] Patch edits only necessary region
  [ ] No unhandled overlapping edits
  [ ] Never applied to stale source snapshots

Validation:
  [ ] Parse/compile succeeds
  [ ] Target finding vanishes due to fixed code
  [ ] Not merely suppressed/excluded
  [ ] Relevant tests executed
  [ ] Static/security analysis creates no regressions

Workflow:
  [ ] Preview or diff inspectable
  [ ] Undo/revert available
  [ ] Review policy and owner defined
  [ ] Tool/version/patch/result logged
~~~

Not every IDE quick fix needs the full CI auto-apply checklist. This checklist targets decisions to **allow the system to modify source automatically without a human authoring each edit**.

## 34. Common Misconceptions

| Wrong Claim | Accurate Understanding |
| --- | --- |
| “If the analyzer found a bug, it must know how to fix it.” | Detection may lack intent and contract info. |
| “No autofix means a weak rule.” | A rule can detect accurately while automatic repair is unsafe. |
| “Quick fixes are always safe.” | Quick fixes can still alter semantics or require preconditions. |
| “Successful compilation proves the patch is right.” | Compilation checks only syntax/types and certain build constraints. |
| “Warning disappearing after fix is enough.” | Could be caused by suppression, disabled rule, or excluded scope. |
| “Every null dereference should add `Objects.requireNonNull`.” | May need a default, Optional, rejection, or fixing the producer. |
| “Every `==` on Strings can be replaced by `a.equals(b)`.” | Identity might be intentional and `a` might be null. |
| “Every resource leak converts to try-with-resources automatically.” | Ownership, control flow, and exception semantics must be clear. |
| “Every SQL injection fixes by swapping Statement for PreparedStatement.” | Dynamic identifiers and query construction may need redesign. |
| “A short patch is low risk.” | One token can change identity, authorization, or exception behavior. |
| “Multiple fixes can apply simultaneously from one snapshot.” | Edits can overlap or invalidate each other’s preconditions. |
| “Passing tests is absolute proof.” | Test suites may lack coverage or assertions. |
| “Fixers should always return at least one option.” | Offering no fix when ambiguous is the right behavior. |
| “Disabling the rule is a kind of fix.” | That changes detection/reporting, not the buggy code. |
| “Every rule must bundle both detector and fixer.” | Separating components improves testing and reuse. |

## 35. Self-Check Exercises with Answers

### Exercise 1. Does Detection Have an Autofix?

An analyzer reports `value.length()` may dereference null. It does not know whether the API should reject or return a default.

**Question:** Should it automatically insert `return 0`?

**Answer:** No. That is a semantic choice. The rule should provide trace and location, while fixes require explicit contracts/policies.

### Exercise 2. Forgotten `throw` on Exception

~~~java
if (!valid) {
    new IllegalArgumentException("invalid");
}
~~~

**Question:** Why can this have a relatively safe autofix?

**Answer:** If the AST confirms this is a discarded exception creation inside a guard clause, patching `throw new ...` likely matches intent. Tests and preconditions are still needed.

### Exercise 3. String Equality

~~~java
return role == "ADMIN";
~~~

**Question:** Why is `"ADMIN".equals(role)` usually a better candidate than `role.equals("ADMIN")`?

**Answer:** The non-null constant receiver prevents NPE if `role` is null. Still, apply only when the rule confirms content-comparison intent.

### Exercise 4. Identity Comparison

~~~java
return left == right;
~~~

**Question:** Can this automatically become `left.equals(right)`?

**Answer:** No. This might be an intentional identity check, and `left` may be null. Only fix with evidence that value equality is required.

### Exercise 5. Resource Ownership

A method receives an `InputStream` from its caller and does not close it.

**Question:** Should the stream automatically be wrapped in try-with-resources?

**Answer:** Not if the method does not own the resource. Closing the stream can break the caller’s contract. Determine ownership first.

### Exercise 6. SQL Injection

A query takes both a parameter value and a table name from a request.

**Question:** Is turning every concatenation into `?` sufficient?

**Answer:** No. Values can be bound, yet table/column identifiers cannot be bound as ordinary parameter values. Allowlists and safe identifier designs are needed.

### Exercise 7. Collection Generic Mismatch

`List<String>.contains(id)` receives an `Integer`.

**Question:** Is the fix always calling `String.valueOf(id)`?

**Answer:** No. The collection’s type itself might be wrong; check domain models and contracts.

### Exercise 8. Finding and Severity

A finding has HIGH severity yet no fix candidate.

**Question:** Should severity be lowered?

**Answer:** Not merely for lacking a fixer. Severity reflects impact; fix availability reflects automatic repairability.

### Exercise 9. Fix Confidence

The detector is certain `value` can be null, yet the API contract is unclear.

**Answer:** Detection confidence can be high; fix confidence is low. Present options or guidance rather than auto-applying.

### Exercise 10. Patch on Modified File

The IDE creates a fix, then the user edits the expression before applying.

**Answer:** Verify document version/hash, AST target, and preconditions. If they no longer match, reject the old candidate and regenerate.

### Exercise 11. Overlapping Edits

Two fixes edit the same expression.

**Answer:** Detect the overlap and never apply both from a stale snapshot. Pick an order, merge under control, or require human review.

### Exercise 12. Compilation Passes

A patch changes `return value.length()` to `return 0`; compilation and existing tests pass.

**Question:** Does that prove the patch is right?

**Answer:** Not yet. Tests may miss null inputs and the contract might forbid 0. Verify semantics and add tests.

### Exercise 13. Finding Vanished Due to Suppression

After adding `@SuppressWarnings`, the diagnostic disappears.

**Answer:** That is suppression, not repair. Verify code behavior is genuinely safe.

### Exercise 14. Testing Fixers

A rule has positive detector tests yet no expected-output tests.

**Question:** Is that enough to verify an autofix?

**Answer:** No. Test patch generation, exact output, preconditions, and post-fix validation.

### Exercise 15. Idempotence

Running a formatter/fixer twice in a row alters code differently each time.

**Answer:** The fixer may be unstable or formatting non-idempotent. Investigate and ensure the second run produces no further unintended edits.

### Exercise 16. Multi-File Auto-Fix

A recipe changes an interface API yet misses updating some callers.

**Answer:** That is an incomplete cross-file refactoring. Identify all call sites, compile all modules, and check binary/source compatibility.

### Exercise 17. Auto-Fix Rate

A team boosts its autofix rate by generating `return null` patches for every nullable warning.

**Answer:** The metric rises while quality drops because semantics are inconsistent. Measure acceptance, test success, and regressions; never optimize fix count at any cost.

### Exercise 18. Having No Fix Is Reasonable

A rule detects a dynamic SQL query taking a table name from input without enough schema info to generate an allowlist.

**Answer:** Keep the finding, point out source/sink, and guide allowlist design. Do not generate an autofix guessing identifiers.

### Exercise 19. One Fix Resolving Multiple Findings

A new guard protects two dereferences inside the same method.

**Answer:** One patch can link to multiple diagnostics. Preserve the patch-to-findings mapping and re-analyze after applying.

### Exercise 20. Tool-Specific Support

One Error Prone checker provides a suggested fix while another only emits a diagnostic.

**Answer:** Normal. Fix support is a per-checker/tool/version capability, not a default property of the entire analyzer.

## 36. Quick Reference Workflow

~~~text
1. Verify the rule's diagnostic and evidence.
2. Identify the desired semantics/contract.
3. Separate detection confidence from fix confidence.
4. Pick support tier: no fix, guidance, candidate, quick fix, auto-apply.
5. Write preconditions for candidates.
6. Build edits with appropriate AST/source mapping.
7. Check stale source and overlapping edits.
8. Preview patch and state behavior changes.
9. Parse/compile, rerun rule, run tests, and security checks.
10. Confirm finding vanished due to fixed code, not suppression/filtering.
11. Record version, patch, validation, and acceptance decision.
12. Add positive/negative/fix/regression fixtures.
~~~

## 37. Key Takeaways

**Detecting bugs and automatically generating fixes are two distinct capabilities.** An analyzer can accurately detect null dereferences, SQL injections, resource leaks, or API misuse while still lacking enough information to choose a change matching program intent. Fixes must account for contracts, ownership, exception behavior, data semantics, API compatibility, and effects beyond the warning site.

A well-designed rule separates the **detector** from the **fix provider**, supplies clear evidence, proposes patches only when preconditions are met, and tests both findings and post-fix outputs independently. Clean compilation or disappearing warnings alone do not prove repair correctness; verify behavior, tests, re-analysis, and confirm the finding was not merely masked.

When reading a warning in IDE, build, or CI, ask two separate questions: **“Does the rule have enough evidence to call this an issue?”** and **“Is there enough information to alter code automatically while preserving the right semantics?”**. Answering both cautiously produces helpful Java tooling, reduces manual toil on clear cases, and prevents ungrounded autofixes from introducing new bugs.
