# Changing Conventions Without Mixing Formatting Noise With Behavioral Fixes

A pull request fixing a shipping-fee condition only needs to change **>** to **>=**. Yet if the author simultaneously runs a formatter across the entire module, the diff can contain thousands of lines changing spaces, line breaks, and code layout. Reviewers must hunt for one critical behavioral change buried inside massive presentation edits. The risk of missing a bug rises, even though the formatted code looks more uniform.

In the **CODE_QUALITY_FUNDAMENTALS** module, the goal is understanding the properties that determine whether source code is **reliable, understandable, and changeable**. In the **Conventions and Consistency** chapter, the issue is not merely picking indentation styles or naming rules. Equally important is **changing conventions properly** so code becomes more consistent without obscuring functional, contractual, or side-effect changes.

This lesson helps you separate **format-only changes**, **behavior-preserving refactors**, **contract changes**, and **behavioral fixes**; structure commits and PRs; and use formatters, tests, and reviews as complementary safeguards without mistaking formatting tools for proof that code remains right.

## 1. Why Does Consistency Have Value?

A consistent codebase helps readers predict:

- What class, method, and variable names usually signify.
- How conditions, exceptions, `null`, and return values are represented.
- How files, packages, modules, and tests are structured.
- Where maintainers should look for business rules.
- Which command applies standard formatting and how CI verifies it.

As a result, maintainers focus on **meaningful behavioral differences** instead of constantly decoding each author's style. Conventions can cover indentation, braces, import order, naming, class layout, error messages, or testing practices.

However, different convention types carry **different change risks**. Changing indentation width is not like renaming a public method. The closer a change gets to contracts, runtime behavior, or framework mechanics, the less it belongs inside a "code formatting" change.

**The goal of standardization** is reducing future reading and modification cost—**not creating massive review cost during the standardization pass itself**.

## 2. Four Change Types to Keep Distinct

| Change type | Goal | Examples | Can it affect behavior/contract? |
| --- | --- | --- | --- |
| **Pure formatting (format-only)** | Adjust presentation while keeping tokens and program meaning intact. | Indentation, line wrapping, whitespace outside literals. | Expected not to; still verify sensitive cases. |
| **Behavior-preserving refactor** | Change structure for readability or changeability while preserving observable contractual outcomes. | Extract method, move branch to guard clause, split responsibilities. | Possible if done wrongly; needs equivalence tests. |
| **Contract change** | Alter what external consumers may rely on. | Rename public method, error codes, response types, default configs. | Yes; check compatibility and migration. |
| **Behavior fix/addition** | Change program output per requirements. | Change free-shipping threshold check from `>` to `>=`. | Intentional; requires tests protecting new behavior. |

Use **format-only** strictly: modifying only surface presentation where **meaning and token structure remain unchanged**. Adding curly braces, altering imports, extracting variables, or swapping operators are not automatically formatting changes, even if an automated tool performs them.

### Things Often Mistaken for Format-Only

- **Renaming classes or methods:** can affect APIs, reflection, serialization, scripts, or external clients.
- **Sorting/editing imports:** reordering explicit imports usually leaves Java programs unchanged, yet adding/removing static imports, changing wildcard imports, or colliding names can alter symbol resolution.
- **Converting a loop to a Stream:** is a refactor; can change ordering, error handling, lazy evaluation, or side effects.
- **Converting `if/else` to a boolean expression:** can change evaluation order, short-circuiting, and exceptions.
- **Switching explicit types to `var`:** can alter inferred types in certain constructs and affect subsequent overload resolution.
- **Changing log or exception messages:** can impact monitoring tools, tests, and users even when calculations stay identical.
- **Reformatting JSON:** whitespace in JSON objects rarely changes data meaning, yet can break signatures, byte comparisons, or clients tied to raw representation.

Never use a "code cleanup" label to hide a functional change.

## 3. End-to-End Example: Even One Comparison Sign Matters

Suppose the confirmed business policy is:

1. Merchandise subtotal must be non-negative.
2. Orders of **500,000 VND or more** get free standard shipping.
3. Orders below the threshold pay the standard **30,000 VND** fee.
4. Express delivery adds **20,000 VND**, even when the standard fee is 0.

The initial implementation has a small bug: the condition uses **>** instead of **>=**. To highlight the difference between formatting and behavior, we intentionally **do not fix the bug yet** during the style-standardization step.

### Before Formatting

~~~java
public static long calculate(long subtotalVnd,boolean express){
    if(subtotalVnd<0){throw new IllegalArgumentException("negative");}
    long standardFee=subtotalVnd>500_000L?0L:30_000L;
    return express?standardFee+20_000L:standardFee;
}
~~~

### After Formatting Only

~~~java
public static long calculate(long subtotalVnd, boolean express) {
    if (subtotalVnd < 0) {
        throw new IllegalArgumentException("negative");
    }

    long standardFee = subtotalVnd > 500_000L
            ? 0L
            : 30_000L;
    return express ? standardFee + 20_000L : standardFee;
}
~~~

The second version has consistent spaces and line breaks, yet **still keeps `>`**, along with the same names, values, expressions, and operation order. Therefore, barring external environment constraints, both versions are expected to behave identically—**including the bug at the exact threshold**.

That is deliberate for a format-only change: never silently fix bugs while restyling. **The bug will be fixed in a separate change with test evidence.**

### Fix Behavior in the Next Step

In a dedicated functional commit or pull request, change the exact condition:

~~~diff
-    long standardFee = subtotalVnd > 500_000L
+    long standardFee = subtotalVnd >= 500_000L
             ? 0L
             : 30_000L;
~~~

This diff immediately shows reviewers which business decision changed: **an order of exactly 500,000 VND now gets free standard shipping**. No need to hunt through hundreds of newly indented lines.

When multiple independent changes exist, a clean sequence is typically **format-only -> behavioral change**, or the reverse for urgent bug fixes; what matters is **separating reviewable boundaries** and verifying behavior at each step.

## 4. Why Mixing Formatting With Behavioral Fixes Creates Risk

A single change blending both goals creates multiple problems:

| Risk | Symptom | Consequence |
| --- | --- | --- |
| **Diff noise** | Hundreds of whitespace-only lines surround a few meaningful lines. | Reviewers miss condition or value changes. |
| **Hard root-cause tracking** | One commit alters an algorithm while restyling the whole file. | Hard to tell which edit caused a regression. |
| **Hard cherry-pick and rollback** | Functional patch bundled with sweeping formatting. | More conflicts when backporting to maintenance branches. |
| **Hard before/after comparison** | Code moves and changes layout simultaneously. | Diff tools struggle to highlight real code movement. |
| **Loss of blame signal** | Every line points to the new formatting commit. | Harder to find who made earlier logic edits and why. |
| **Tests struggle to isolate boundaries** | CI only runs after all edits are combined. | Unclear whether formatting was safe before behavior changed. |
| **Review overload** | One large multi-purpose PR. | Security, contract, and business review gets less focus. |

**This is not an argument against formatters.** Formatters are very helpful. Risk comes from **failing to control the timing, scope, and kind of change** a formatter introduces.

## 5. Does Format-Only Truly Preserve Everything?

For ordinary Java, changing whitespace **between tokens** without altering literal contents, meaningful comments, or syntactic structure generally does not alter computational results. Yet the word "generally" matters: **never assume every whitespace edit is harmless**.

Places needing extra care:

- **String literals and text blocks:** whitespace **inside string values** can be data. Java text blocks have indentation and whitespace rules; altering them can change resulting string values.
- **Comments and newlines:** a newline can decide which code sits inside a single-line comment. Valid formatters must preserve syntactic structure.
- **Whitespace-sensitive config files:** YAML, Makefiles, Python, and some other languages attach syntactic meaning to whitespace; do not apply Java assumptions to every file.
- **Files used for signing or byte comparisons:** changing line endings, encoding, or whitespace can change hashes/signatures even when app logic is unchanged.
- **Generated code, vendored files, migrations:** contents may be managed by other tools or version-locked; never reformat arbitrarily.
- **Javadoc, docs, and examples:** reformatting whitespace for layout is one thing; altering contract descriptions or values in examples is a content change.

Example of **two strings differing in data**:

~~~java
String expectedA = "A B";
String expectedB = "AB";

assert !expectedA.equals(expectedB);
~~~

Whitespace here is part of the value. Removing spaces inside a literal is **not a pure formatting change**.

**Verification principle:** do not just ask "does the diff look like formatting?"; ask "did any token, literal, annotation, contract, or side effect change?".

## 6. Conventions Should Have a Single Canonical Source

Projects easily drift into developer A using one IDE formatter, developer B using another config, and CI enforcing a third rule set. Every file edit then produces unnecessary layout diffs.

A sound alignment approach:

1. **Choose a minimal rule set**, favoring automation and team familiarity.
2. **Store configuration alongside code** so everyone can reproduce outputs with the same version and settings.
3. **Document how to run the formatter and linter**, plus how CI checks them.
4. **Separate formatters from other rules**: formatters handle layout, linters/checkers catch potential defects, and organization rules belong in review.
5. **Assign convention ownership** so rules do not shift randomly on personal whim.

Example snippet of an **.editorconfig** file:

~~~ini
root = true

[*]
charset = utf-8
end_of_line = lf
insert_final_newline = true

[*.java]
indent_style = space
indent_size = 4
~~~

EditorConfig helps supported tools align on basic file properties. It **does not fully specify** method-chain wrapping, import ordering, annotations, or all Java formatting choices. Enforcing those details requires a matching formatter and config managed alongside the codebase.

Do not introduce configs just to force a new style without assessing migration cost, especially on large repositories or active maintenance branches.

## 7. Sequence for Executing a Convention Change

A noise-reducing plan can follow these phases:

~~~mermaid
flowchart TD
    A["Identify convention to change"] --> B["Assess scope and risk"]
    B --> C["Lock configuration and tooling"]
    C --> D["Create isolated format-only change"]
    D --> E["Inspect raw diff, build, and tests"]
    E --> F{"Any changes outside formatting scope?"}
    F -- "Yes" --> G["Split or fix unsuitable edits"]
    G --> E
    F -- "No" --> H["Review and integrate format-only"]
    H --> I["Apply behavioral fix/refactor separately"]
    I --> J["Test contract and review business logic"]
~~~

### Phase 1 — Define the Target Change

For example: "All Java sources in the Checkout module use four-space indentation and the pinned formatter version."

Avoid vague goals like "clean everything up". A good convention change has **a verifiable scope and completion criteria**.

### Phase 2 — Lock Down Scope

Determine:

- Which directories/source files are in scope?
- Are generated code, vendored sources, migrations, or doc examples excluded?
- Are multiple languages with different whitespace rules involved?
- How will maintenance branches and open PRs be affected?
- Does the codebase have unmerged functional work prone to conflicts?

You do not have to format the whole repository immediately. You can scope to a module or newly touched files if synchronization cost is too high.

### Phase 3 — Record Baseline

Before the format-only change, record **build/test status** on the baseline version. If the baseline already has failures, know which came beforehand rather than blaming the formatter later.

Use Git and build commands appropriate to the project; these are reference examples, **not a report that commands were executed**:

~~~bash
git status --short
git diff --check

# Use the build/test command actually defined by your project:
./gradlew test
~~~

If a project does not use Gradle or has no tests configured yet, do not treat sample commands as runnable promises. The core point is having **baseline evidence and a comparison point**.

### Phase 4 — Formatting Only

Apply the pinned tool to the **pre-selected scope**. Within this commit, do not simultaneously adjust conditions, rename APIs, add business rules, or delete code "while you're in there".

Note that formatters or **Organize Imports** features can do more than adjust whitespace. Inspect configuration, diffs, and import changes before calling the entire outcome format-only.

### Phase 5 — Review and Verify

Inspect raw diffs, run corresponding builds/tests, and confirm nothing out-of-scope slipped in. Whitespace-ignoring diffs can assist inspection, yet **never replace reading the raw diff**.

### Phase 6 — Perform Behavioral Fixes or Refactors Separately

Once standardization is integrated or isolated into its own commit, proceed with functional changes backed by behavioral tests and proper review. For the shipping-fee bug in Section 3, a separate commit changes **>** to **>=**.

## 8. Reading Diffs to Spot Noise vs. Real Changes

The Git commands below illustrate review aids:

~~~bash
# Inspect exact changes in the working tree:
git diff

# Check whitespace issues recognized by Git:
git diff --check

# Help spot differences ignoring whitespace changes:
git diff --ignore-all-space

# View word-level differences, helpful in some cases:
git diff --word-diff
~~~

**Important warning:** `git diff --ignore-all-space` can hide meaningful whitespace edits, such as space changes inside string literals or whitespace-sensitive files. It **does not prove code equivalence**. Always inspect the **raw diff**, especially around literals, comments, text blocks, config files, and value-changing lines.

**`git diff --check`** helps spot certain whitespace errors; it does not compile, run tests, or prove behavior is right.

### Review in a Deliberate Order

1. Check the **list of changed files**: are any out-of-scope files modified?
2. Inspect the **raw diff**: did any token, literal, or call path change?
3. Use alternative diff views **as aids**, never relying on whitespace-ignoring mode as sole proof.
4. Inspect **imports, annotations, text blocks, resources, and generated files** separately if touched by the formatter.
5. Verify builds/tests and the documented formatter command.
6. Record clearly what is presentation-only and what needs functional work in a follow-up PR.

If a formatting change is too large to review with reasonable confidence, **split the scope** rather than rushing to merge just because an automated tool generated the diff.

## 9. Commits, Pull Requests, and Review Boundaries

Depending on size and release cadence, pick one of these structures:

| Structure | When appropriate | Notes |
| --- | --- | --- |
| **Separate format-only PR** | Broad standardization or many files. | Review formatting goals without mixing functional edits. |
| **Two separate commits in one PR** | Small change that cannot split PRs due to dependencies or schedule. | Keep each commit single-purpose; reviewers inspect each commit and total diff. |
| **Format only newly edited files/lines** | Large repo, many branches, no repo-wide formatting plan yet. | Stay consistent with active conventions to avoid drift. |
| **Module-by-module waves** | Too hard to absorb a massive diff all at once. | Pick independent boundaries; coordinate open PRs. |

A commit pair might look like:

~~~text
style(checkout): apply agreed Java formatting
fix(checkout): include threshold in free standard shipping
~~~

Commit names are merely examples. What matters is **one commit for presentation changes, one commit for business decisions**.

### When Two Commits in One PR Are Not Enough

If a formatting commit touches thousands of lines and the behavioral commit edits the exact same file, the combined PR diff remains huge. Reviewers must explicitly inspect the functional commit alone. For high-risk changes, prefer **independent PRs**: merge format-only first, then rebase the feature onto the standardized base.

During urgent security patches or production incidents, do not delay fixing a bug to reformat first: **prioritize a small, tested behavioral patch**, then schedule standardization afterward.

## 10. Example Protecting Behavioral Changes With JUnit 5

After separate formatting standardization, the condition-fixed implementation might look like:

~~~java
public final class ShippingFeePolicy {
    private static final long FREE_THRESHOLD = 500_000L;
    private static final long STANDARD_FEE = 30_000L;
    private static final long EXPRESS_SURCHARGE = 20_000L;

    private ShippingFeePolicy() {
    }

    public static long calculate(long subtotalVnd, boolean express) {
        if (subtotalVnd < 0L) {
            throw new IllegalArgumentException("negative");
        }

        long standardFee = subtotalVnd >= FREE_THRESHOLD
                ? 0L
                : STANDARD_FEE;
        return express ? standardFee + EXPRESS_SURCHARGE : standardFee;
    }
}
~~~

JUnit 5 cases confirming exact boundaries:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class ShippingFeePolicyTest {
    @Test
    void belowThresholdPaysStandardFee() {
        assertEquals(30_000L,
                ShippingFeePolicy.calculate(499_999L, false));
    }

    @Test
    void atThresholdGetsFreeStandardShipping() {
        assertEquals(0L,
                ShippingFeePolicy.calculate(500_000L, false));
    }

    @Test
    void expressStillAddsSurchargeAtThreshold() {
        assertEquals(20_000L,
                ShippingFeePolicy.calculate(500_000L, true));
    }

    @Test
    void expressBelowThresholdPaysBothComponents() {
        assertEquals(50_000L,
                ShippingFeePolicy.calculate(499_999L, true));
    }

    @Test
    void negativeSubtotalIsRejected() {
        assertThrows(IllegalArgumentException.class,
                () -> ShippingFeePolicy.calculate(-1L, false));
    }
}
~~~

During the **format-only** step, existing baseline tests must continue giving identical results. Specifically, **atThresholdGetsFreeStandardShipping** is added to prove **the boundary bug**: it fails with **>** and passes once fixed to **>=**.

Do not force this new test to pass inside the format-only commit by sneaking in the operator change. Place both the test and the business fix in the separate behavioral change, or clearly document the red-test -> fix -> green-test progression in the bug-fix PR.

## 11. Green Tests Alone Do Not Prove a Change Is Safe

Testing is valuable evidence, yet tests only observe behaviors explicitly asserted. A misconfigured formatter can alter text-block payloads without failing existing tests if no test checks that exact payload.

Combine multiple protective layers:

| Evidence | What does it help detect? | What can it not prove? |
| --- | --- | --- |
| **Presentation-only raw diff** | Did any token, value, or doc change unexpectedly? | Not formal proof across all cases. |
| **Successful build/compile** | Code stays valid and references compile. | That business outputs and side effects remain right. |
| **Unit tests** | Do tested scenarios preserve expected results? | Untested behaviors. |
| **Integration/contract tests** | Interactions, serialization, DB, frameworks, and boundary contracts. | All load, security, and concurrency scenarios. |
| **CI formatter check** | Reproducibility of presentation conventions. | Business semantics or access control. |
| **Code owner review** | Context, out-of-test impacts, and needed exceptions. | Cannot replace full verification. |

Evidence strength should match risk. Normalizing spaces in a small helper is far less risky than altering imports, annotations, or layouts near transaction, security, and serialization boundaries.

## 12. Naming Conventions Are Not Just Formatting

A standardization effort might want to change:

- `getFee` to `calculateShippingFee`;
- `flag` to `isEligible`;
- DTO suffixes or package names;
- enum names, error codes, JSON field names;
- metrics labels and logging schemas.

These edits affect **understandability and consistency**, yet are not format-only. Specifically in Java, renaming public symbols can affect:

1. **Source compatibility:** other modules stop compiling if they call old names.
2. **Binary compatibility:** precompiled bytecode fails to locate old methods.
3. **Reflection/frameworks:** class, method, or field names may be looked up by string.
4. **Serialization:** property names and schemas may be external client contracts.
5. **Monitoring:** observability tools may group by metric names or log fields.
6. **Documentation:** examples, Javadoc, and integration guides may need updates.

For internal renames, IDE rename tools help, yet dynamic references and scope still need inspection. For public names, compatibility shims or migration plans may be required instead of bulk renames.

**Never label an API-renaming PR as format-only simply because calculation logic stayed unchanged.**

## 13. Consistency Does Not Mean One Rule for Every Context

A codebase can contain Java, SQL, JSON, YAML, Markdown, shell scripts, and generated sources. Each has different syntax rules and tooling.

Examples:

| Scope | Potentially suitable convention | Risk if applied mechanically |
| --- | --- | --- |
| **Java source** | Unified formatter for spaces, line wrapping, and configured imports. | Import cleanup or refactor tools altering semantics. |
| **SQL migrations** | Readable indentation, column casing, and comments. | Never accidentally alter statement order, literals, or applied migrations. |
| **YAML** | Consistent indentation and explicit quoting where needed. | Wrong indentation alters data structure. |
| **JSON** | Readable formatting preserving schema. | Byte edits can affect signatures or snapshots. |
| **Markdown/Javadoc** | Consistent headings, examples, tables, and glossary. | Rewording contract descriptions can change meaning. |
| **Generated code** | Formatting owned by the generator. | Manual edits get overwritten on next generation. |

Define clearly **the scope managed by formatters** and **justified exceptions** instead of forcing every file through one tool.

## 14. Using Formatters on Active Multi-Developer Branches

When multiple developers work concurrently, bulk formatting increases merge conflicts. Coordination principles:

- **Announce scope and timing** of format-only waves so open branches know when to rebase or sync.
- **Schedule formatting during calmer periods** if multiple PRs touch the same files.
- **Never mix half-finished features** into a format-only commit.
- **Once the new convention merges**, align IDE and CI formatters so diffs do not ping-pong.
- **For maintenance branches**, consider keeping old formatting if backporting formatting commits causes needless conflicts.
- **When upgrading formatter versions**, treat and review it as a dedicated migration rather than hiding a plugin bump inside a bug-fix PR.

Avoid two teams running two formatter versions that rewrite the exact same file back and forth on every PR. **Reproducibility** is part of a convention's value.

## 15. Do Not Hand-Edit Lines to "Comply" When Tools Exist

For automatable layout rules, manual formatting across files leads to inconsistency. A configured formatter verified in CI cuts debates and repeated edits.

Still, not every style choice belongs in automation. Some conventions belong at the **review and design** level, such as:

- Method names must express intent.
- Public error codes must remain stable and clear.
- Components should have explainable responsibilities.
- Processing branches must make allow/deny conditions explicit.
- Side effects must be visible and tested.

These criteria depend on business context and cannot be replaced by "formatting passed, so quality is good".

Mature teams combine **formatters for machine-decidable layout**, **linters/checkers for suitable static rules**, and **human review for semantics and contracts**.

## 16. Writing PR Descriptions So Reviewers Focus on the Right Issues

For a format-only PR, keep descriptions brief and concrete:

~~~markdown
## Goal
Standardize Java formatting in the Checkout module per the agreed configuration.

## Scope
- Only Java files listed in the diff.
- No changes to logic, APIs, schemas, or public contracts.
- No edits to generated code or migrations.

## Verification
- Inspected raw diff and checked touched literals/imports/annotations.
- Existing build/tests: record actual result at run time.
- Formatter check: record actual result at run time.

## Separation
Fixing the free-shipping condition at the 500,000 VND threshold
will be handled in a separate behavioral PR with boundary tests.
~~~

For a behavioral fix PR, describe **old rule, new rule, proving tests, and client impact**. Never write "just cleanup" when boundary outputs change.

The template above is an **example to apply**, not a claim that builds or tests ran in this lesson.

## 17. Pre-Merge Checklist for a Convention Change

Evaluate along two tracks so neither goal is missed:

### A. Consistency and Scope

1. **Is the new convention documented?** Can others reproduce formatter output?
2. **Is scope accurate?** Were out-of-module files or generated code touched unintentionally?
3. **Is the change classified accurately?** Did format-only sneak in renames, import changes, refactors, or behavior fixes?
4. **Was the raw diff reviewed?** Not just whitespace-ignored views.
5. **Are exceptions justified?** Are whitespace-sensitive files and generated outputs handled properly?

### B. Protecting Behavior and Contracts

6. **Is the baseline known?** Which failures pre-dated formatting?
7. **Do post-format builds/tests match baseline results?** Actual results recorded clearly.
8. **Were any literals, text blocks, or configs altered?**
9. **Were public APIs, serialization, reflection, or annotations affected?**
10. **If there is a separate behavioral fix, do tests verify expected outputs?**
11. **Can each goal be reviewed, rolled back, or cherry-picked independently?**
12. **Have developers on other branches been informed of the new convention?**

A PR does not need every metric listed above, yet reviewers need **evidence proportionate to the breadth and risk of the change**.

## 18. Practice Scenarios

### Scenario A — Formatter Hides a Condition Change

A PR has 1,200 formatter-changed lines plus one line changing **quantity > 10** to **quantity >= 10**. The PR description only says "normalize code style".

**Question:** Where is the risk, and how should the workflow change?

**Hint:** Changing the operator alters behavior at boundary 10. Separate it from the format-only commit/PR, state the new requirement, and add tests for 9, 10, and 11. Re-review the raw diff if needed to ensure no other logic edits are hidden.

### Scenario B — Using `git diff -w` as Sole Proof

A developer runs a tool, sees whitespace-ignoring mode reports zero diff, and concludes "100% behavior unchanged".

**Question:** Is that conclusion guaranteed?

**Hint:** No. Whitespace-ignoring mode can mask space changes inside string literals or whitespace-sensitive data. Inspect raw diffs, check file/literal types, run builds/tests, and review.

### Scenario C — Renaming Public APIs in a Formatting PR

The team wants consistent naming, so it renames **getStatus()** to **currentStatus()** on an API consumed by other modules in the same whitespace PR.

**Question:** Is this format-only?

**Hint:** No. Renaming APIs can affect source/binary compatibility, reflection, docs, and clients. Classify as a contract change/refactor, check callers, and plan compatibility.

### Scenario D — Urgent Bug Fix Mid-Standardization

While preparing a 300-file formatting PR, an urgent authorization bug is found in 1 file.

**Question:** What should happen first?

**Hint:** Prioritize a small authorization patch with tests and security review, independent of merging the large formatting batch. Coordinate merge/rebase afterward and resume planned standardization.

### Scenario E — Each IDE Produces a Different Format

Two developers repeatedly commit ping-pong diffs because two IDEs format the same file differently.

**Question:** Is the fix just reminding everyone to "be more careful"?

**Hint:** No. Version-control the configuration, provide a unified formatter command, and check in CI for reproducible results. Convention ownership must also be clear.

### Scenario F — Tests Pass Yet Text Block Payload Changed

A misconfigured formatter alters indentation inside a Java text block sent to an external service. Existing tests only check API call counts, not payload contents.

**Question:** What evidence is missing?

**Hint:** Payloads can change even while tests pass. Inspect raw diffs on text blocks, add payload/contract tests against the consumer's spec, and exclude or configure the formatter properly.

---

**Key Takeaway:** **Consistency helps read and maintain code, yet the way conventions change must also be trustworthy.** Isolate **format-only**, **refactors**, **contract changes**, and **behavioral fixes** into reviewable scopes; use unified formatters; inspect raw diffs; verify with tests; and check sensitive areas. Once formatting noise is separated from functional edits, reviewers clearly see **what actually changed, why it changed, and what evidence proves it right**.
