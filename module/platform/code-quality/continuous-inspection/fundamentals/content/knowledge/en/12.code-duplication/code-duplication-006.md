# When to Extract Shared Logic and When to Keep It Independent

During software development, teams frequently encounter similar code segments in multiple places. Some repeated segments implement the same business rule and can be consolidated into a shared component. Other segments are only syntactically similar while representing different concepts; trying to merge them can produce confusing abstractions and tightly couple modules.

Therefore, detecting duplication (repeated code) does not mean every similar segment must be extracted. The right decision requires weighing business meaning, likelihood of changing together, stability, component responsibility, maintenance cost, and dependency risk. In continuous code quality inspection, the duplication metric is a signal to identify areas needing review; developers and reviewers must determine the context-appropriate solution.

## 1. What is code duplication?

**Code duplication** is the situation where the same piece of logic, structure, or knowledge is represented repeatedly across multiple locations in a codebase. Duplicated code can appear in several forms:

- **Exact duplication:** multiple segments have nearly identical content.
- **Structural duplication:** syntax or processing flow is similar, while variable names, values, or a few statements differ.
- **Semantic duplication (logic/knowledge duplication):** the same business rule is implemented separately in multiple places, even if source code does not look identical.
- **Data or configuration duplication:** the same value, list, or policy is declared across multiple files and risks drifting out of sync.

Static analysis tools typically detect exact or structural duplication based on tokens, statements, or code blocks. Semantic duplication is harder to detect automatically because two code segments can use very different syntax while implementing the same rule. Conversely, two syntactically similar segments do not necessarily share the same meaning.

For example, two functions both containing a loop and an `if` statement may be handling two different business rules. A tool may flag them as a duplicated block; deciding whether to merge still requires someone who understands the business domain.

## 2. Why can duplication increase maintenance costs?

When the same rule is implemented in multiple places, each change to the rule may require updating multiple copies. If one location is updated while another is missed, system behavior can become inconsistent.

Common consequences:

- **Out-of-sync bug fixes:** a bug is fixed in one copy yet persists elsewhere.
- **Business rule drift:** modules handle the same policy differently after multiple updates.
- **Increased review effort:** reviewers must verify whether multiple similar segments were all updated completely.
- **Increased testing surface:** the same logic must be verified in multiple locations or modules.
- **Unclear source of truth:** developers do not know which implementation is authoritative when changes are needed.
- **Higher regression risk:** copies can gradually diverge and produce unpredictable behavior.

However, not all duplication is harmful. A short, stable, rarely changing segment can be cheaper than creating a shared abstraction. Some repetition is intentional to keep module boundaries independent or allow each team to evolve on its own lifecycle. The goal is to reduce duplication that drives up change costs, not to drive the count of similar lines to zero.

## 3. What do duplication measurement tools tell you?

Analyzers typically divide code into blocks or token sequences, then search for parts whose similarity exceeds a threshold. Depending on the tool, reports may show:

- Files or locations containing duplicated blocks.
- Number of lines considered duplicated lines.
- Number of duplicated blocks.
- Duplication percentage across the overall project or on new code.
- Language groups, modules, or code scopes with high duplication.

A simple way to interpret the percentage is:

\[
\text{Duplication rate} = \frac{\text{Lines identified as duplicated}}{\text{Total lines in measurement scope}} \times 100\%
\]

This is a general interpretation. Real tools may calculate by blocks, tokens, statements, or custom rules; the denominator may also exclude comments, blank lines, auto-generated code, or certain file types. Therefore, read the platform's metric definition before comparing figures.

### Duplication on new code and overall project

- **Overall duplication** indicates the level of duplication within the analyzed codebase scope. It helps locate accumulated technical debt and areas needing long-term improvement.
- **New-code duplication** focuses on code classified as new relative to a baseline or diff. It helps prevent new PRs from continuing to add copied logic, while still allowing legacy duplication to be addressed according to plan.

These two figures complement each other. A PR may add no new duplication while the codebase still has a high overall duplication rate. Conversely, overall duplication may barely change even when a small PR creates a new duplicated block. Inspect scope, locations, and change history rather than looking only at the percentage.

### Limitations of automated reports

Tools may miss semantic duplication or flag segments that are intentionally similar. Common cases that easily trigger warnings include:

- Template-generated initialization or mapping structures.
- Migrations or test cases with repeated layouts.
- Switch/case blocks or schema declarations with similar shapes.
- Algorithms with similar syntax but different business rules.

Therefore, a duplication finding is a starting point for inspection, not an automatic requirement to extract into a shared function or library.

## 4. When should you extract a shared component?

Extracting a code segment into a shared function, class, module, or library is usually appropriate when the copies genuinely represent the same concept and are likely to change together.

Positive signals include:

1. **Same business meaning:** the locations implement the same rule or transformation, not merely similar surface form.
2. **Same reason to change:** when the policy changes, the locations generally need to be updated simultaneously.
3. **Stable contract:** shared inputs, outputs, and behavior can be defined without many flags or special parameters.
4. **Clear boundaries:** the new component has a focused responsibility and a name reflecting its exact meaning.
5. **Appropriate callers:** callers genuinely need the same behavior, not just a syntactic reuse opportunity.
6. **Reduced maintenance cost:** editing one place reduces rule-drift bugs without creating excessive dependencies.
7. **Independently testable:** shared behavior has clear tests, and callers can verify their integration.

A useful question is: "If this rule changes, do these locations usually need to change together?" If the answer is yes and they share the same business owner, that is a good sign for extraction.

### Example: sharing an email normalization rule

Suppose both the signup flow and member invitation flow must normalize email addresses according to the same agreed rule. Initially, each place has a copy:

```javascript
function normalizeEmailForSignup(email) {
  return email.trim().toLowerCase();
}

function normalizeEmailForInvite(email) {
  return email.trim().toLowerCase();
}
```

If both flows must follow the same rule, it can be extracted into a shared function:

```javascript
function normalizeEmail(email) {
  return email.trim().toLowerCase();
}

function signup(email) {
  const normalizedEmail = normalizeEmail(email);
  // Continue signup processing...
}

function inviteMember(email) {
  const normalizedEmail = normalizeEmail(email);
  // Continue invitation processing...
}
```

The benefit here is not just eliminating a few repeated lines. Both flows use a single normalization definition that can be unit-tested once at the function level and integration-tested in each flow. If the rule changes under a shared policy, the team has one place to update.

Before merging, still verify the actual rules of the email system. This example assumes the team decided trimming and lowercasing is the right shared behavior; it should not be applied mechanically to every email identity system.

## 5. When should you keep code segments independent?

Keeping code independent can be the right choice when segments are syntactically similar yet differ in meaning, lifecycle, or ownership.

Signs you should keep code independent:

- **Different business rules:** the segments may look alike yet handle different policies.
- **Different rates of change:** one rule changes frequently while the other is stable or belongs to a different roadmap.
- **Different owners:** teams need autonomy and independent deployment.
- **Different business domain boundaries:** placing them into one abstraction would leak one module's concepts into another.
- **Abstraction requires many special branches:** the shared function would need many boolean flags, callbacks, or optional parameters to serve different callers.
- **Creates unnecessary dependencies:** independent modules would have to import a large library or depend on an inappropriate layer.
- **Cost of understanding the abstraction exceeds cost of repetition:** readers must trace an extra layer of indirection without reducing actual changes.

### Example: two shipping-fee calculations

Two modules may have nearly identical formulas:

```javascript
function calculateRetailShipping(weight, distance) {
  return weight * 0.5 + distance * 0.2;
}

function calculateMedicalShipping(weight, distance) {
  return weight * 0.5 + distance * 0.2;
}
```

Looking at the code, the two current formulas are identical. However, retail shipping fees and medical transport fees may belong to two different policies. Medical fees may change due to preservation rules, cold-chain requirements, or specialized contracts; retail fees may change due to commercial campaigns.

If the two rules have different owners and lifecycles, keeping two separate functions allows them to change independently. If the business later confirms both share one fee policy and will always change in lockstep, there is then a basis to extract. Decisions are based on meaning and how things change, not solely on whether two expressions currently look the same.

## 6. Evaluating the cost of an abstraction

Extracting shared code reduces one kind of cost while potentially introducing others. Before merging, weigh at least four aspects:

### Cohesion

A component has high cohesion when its internal functionality serves a single clear responsibility or concept. A shared function should have a focused purpose. If a utility module collects many unrelated functions simply because they are reused, cohesion can be low and the module becomes hard to manage.

### Coupling

Extracting a function into a shared package can cause many modules to depend on that package. If the package changes frequently, many callers may have to update simultaneously. A shared abstraction should have a small, stable contract and depend in the right architectural direction.

### Change coupling

If multiple locations are frequently edited in the same PR to maintain one rule, that is a sign the responsibility can be consolidated. If they usually change separately, forcing them to share code can increase conflicts and slow down deployments.

### Cognitive load

A good abstraction helps readers grasp intent without repeating details. An overly generic abstraction forces readers to trace multiple layers, parameters, and configuration branches just to understand simple behavior.

You can use the following weighing table:

| Criterion | Favors extraction | Favors keeping independent |
|---|---|---|
| Meaning | Same concept, same rule | Different semantics or policies |
| Change history | Frequently change together | Frequently change separately |
| API | Small, clear contract | Needs many flags or exceptions |
| Cohesion | New component has focused responsibility | Must group unrelated responsibilities |
| Coupling | Stable and reasonable dependencies | Creates unnecessary cross-domain dependencies |
| Ownership | Same owner or policy | Business teams/domains need independence |
| Maintenance | One edit properly updates all callers | One change may unintentionally affect other callers |

## 7. Avoiding premature extraction and overly generic abstractions

Some teams apply the "Don't Repeat Yourself" (DRY) principle too rigidly, treating every similar line as something that must be merged. DRY aims to avoid repeating the same knowledge or rule, not to eliminate every textual similarity.

### Extracting before understanding what is shared

Two code segments may look identical today yet evolve in different directions. Creating an abstraction too early often forces the shared API to keep expanding to handle exceptions. The result is a function with many parameters and confusing branches.

### Overusing boolean parameters

Example of an abstraction showing signs of being overly generic:

```javascript
function calculateFee(amount, isMedical, isInternational, usePromotion) {
  // Multiple branches to serve different policies...
}
```

If each flag represents an independent policy, the function may be bundling multiple unrelated concepts. Instead of continually adding flags, check whether policies belong in separate modules or should use clearer, meaningful interfaces.

### Creating an oversized "common" or "utils"

A shared library can become a dumping ground for every reused code snippet, without responsibility boundaries. Over time, every module depends on it and a small change can have broad impact. Shared components should be organized by relevant business concepts or technical capabilities, with small APIs and clear owners.

### The rule of three is only a heuristic

Some teams use the rule of thumb "repeat a few times before extracting" to avoid premature abstraction. This is not a mandatory number. A critical security rule may need a single canonical implementation from the very first time; conversely, three syntactically similar segments with different business semantics may still belong apart. Use repetition count as a signal to inspect, not as the sole decision criterion.

## 8. Safe decision and refactoring process

When the analyzer reports a duplicated block or a reviewer spots repeated logic, the following process can be applied:

```mermaid
flowchart TD
    A[Identify repeated code segment] --> B[Compare semantics and business rules]
    B --> C{Same concept and reason to change?}
    C -- No --> D[Keep independent and record rationale]
    C -- Yes --> E[Assess cohesion, coupling, and ownership]
    E --> F{Does abstraction have a clear, stable API?}
    F -- No --> D
    F -- Yes --> G[Write/check characterization tests]
    G --> H[Extract minimal shared part]
    H --> I[Update callers and run tests]
    I --> J[Verify behavior and duplication metrics]
    J --> K[Review and merge]
```

### Execution steps

1. **Identify repeated locations:** read the finding, open all related blocks, and verify whether they truly share the same purpose.
2. **Check change history:** inspect whether the locations changed together or independently in prior PRs; consult code owners if needed.
3. **Define the shared contract:** describe inputs, outputs, errors, side effects, and invariants that all callers must follow.
4. **Check the abstraction:** confirm the new component has a clear name, good cohesion, reasonable dependencies, and avoids many exception flags.
5. **Protect current behavior:** add or run characterization tests to capture each caller's behavior before changing code.
6. **Extract the minimal shared part:** move only the truly shared logic into the new function/module; keep caller-specific parts in the callers.
7. **Run tests:** execute appropriate unit, integration, and regression tests; also verify callers with distinct behavior.
8. **Re-evaluate:** inspect diff, complexity, duplication, coverage, and dependency impact.
9. **Review:** ask reviewers and code owners to confirm the abstraction boundary fits the architecture and business domain.

Refactoring should preserve observable behavior if the PR's goal is solely reducing duplication. If business logic changes at the same time, separate the two types of changes or explain them clearly so reviewers can assess risk.

## 9. Handling duplication findings in commits, PRs, and CI

In continuous inspection, tools can detect duplicated blocks and display locations on dashboards or PRs. The team should handle them by scope:

- **On new code:** review early because the repetition was just added and can be prevented before becoming technical debt.
- **On legacy code:** prioritize areas that change frequently, have recurring bugs, or clearly hinder maintenance.
- **Auto-generated code or intentional patterns:** check exclusion scope and project policy before making changes.
- **Syntactically similar segments with different meanings:** record the reason for keeping them independent if the finding needs explanation or an exemption.

Quality gates can set a duplication threshold on new code, but thresholds must be based on project data and the tool's metric definitions. Do not block every PR simply because a legacy codebase has high overall duplication. Nor should you lower metrics by moving code into excluded directories or creating inappropriate abstractions.

When a finding is deemed not to need extraction, reviewers can record the rationale based on semantic differences, ownership, or change lifecycle. If the tool repeatedly flags intentional patterns, rule maintainers can consider narrow configuration or exclusions under policy, with evidence and an owner.

### Information to include in a PR

- Relevant duplication finding and block locations.
- Description of the rule or concept the blocks implement.
- Reason for choosing to extract or keep independent.
- Impact on APIs, dependencies, and callers.
- Tests run to prove behavior did not change.
- Re-analysis results and duplication metrics after refactoring.

## 10. Context-based decision examples

| Situation | Potentially appropriate decision | Reason |
|---|---|---|
| Two endpoints use the same customer-code format validation rule and the rule always changes together | Extract shared validator | Same business meaning; a single rule source avoids drift |
| Two modules have similar loops, one calculating tax and the other calculating insurance fees | Keep independent or share only a truly common technical primitive | Semantics, policies, and owners differ |
| Multiple services repeat identical retry logic with the same timeout and backoff standards | Consider a shared retry library | Same operational contract and can be tested centrally |
| Tests share similar arrange/act/assert structure while verifying different behaviors | Use a small test helper if it clarifies tests | Avoids boilerplate without obscuring each test's intent |
| Multiple migrations share the same form while changing schema per version | Usually keep independent | Migration history must reflect each specific change and should not be arbitrarily merged |
| Two screens share the same date formatting under one display policy | Can extract shared formatter | Same display rule and consistency is required |
| Two teams have similar code yet release independently and policies will soon diverge | Consider keeping separate or sharing a stable primitive | Avoids coupling that locks one team to another team's schedule |

The choices above depend on the real design. In some cases, only a small primitive should be shared, while orchestration and business policy stay within each module.

## 11. Tracking results after improvement

After refactoring, do not check only whether the duplication percentage dropped. Confirm whether the change genuinely made the code easier to maintain.

Useful evidence:

- **Duplication:** did duplicated block counts or percentages drop within the expected scope?
- **Complexity:** did extracting logic reduce complexity in needed functions, or merely shift complexity into the new abstraction?
- **Coverage:** how well do tests cover shared behavior and critical callers?
- **Change coupling:** are locations that previously required simultaneous edits now updated centrally?
- **Coupling/cohesion:** does the new component have a clear responsibility without creating broad dependencies?
- **Review effort:** are subsequent PRs easier to understand with fewer copies to check?
- **Regression:** is each caller's behavior preserved accurately?

A refactoring may reduce overall project duplication very little because the blocks were smaller than the tool's detection threshold. That does not mean the change failed. Similarly, a sharp drop in a metric does not prove the new abstraction is good. Evaluate using structure, tests, and cost of change in subsequent development cycles.

## 12. Checklist for deciding to extract or keep independent

- [ ] Read all blocks flagged by the tool in full; do not decide from duplication percentage alone.
- [ ] Do the code segments share the same meaning and business rule?
- [ ] Do they frequently change together and share the same owner?
- [ ] Can a small, stable, easy-to-understand shared API be defined?
- [ ] Does the new component have high cohesion and reasonable coupling?
- [ ] Would sharing require many boolean flags, callbacks, or special branches?
- [ ] Does keeping them independent help business domains or development teams change more safely?
- [ ] Do tests protect current behavior for all involved callers?
- [ ] Does the refactoring change structure only, or business logic at the same time?
- [ ] After changes, were tests run, diffs inspected, and duplication/complexity/coverage re-analyzed?
- [ ] If keeping independent, has the rationale regarding semantics, ownership, or change lifecycle been explained where needed?

## Conclusion

Extracting shared code is appropriate when repeated segments represent the same concept, share the same reason to change, and can be encapsulated behind a stable, cohesive contract. Keeping code independent is appropriate when segments are only similar in form while differing in meaning, owner, lifecycle, or need to evolve separately. Duplication metrics help surface places worth examining; the final decision must balance the benefit of reducing repetition against abstraction cost, cohesion, coupling, and testability. When teams use evidence from Git history, tests, reviews, and metrics across commits, PRs, and CI, reducing duplication improves maintainability instead of merely polishing a number.
