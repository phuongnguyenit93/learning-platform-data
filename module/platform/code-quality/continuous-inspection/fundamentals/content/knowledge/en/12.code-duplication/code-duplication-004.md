# Duplication on Changed Code vs. Overall Project

Code duplication occurs when the same code segment or very similar segments are written in multiple places. When a business rule changes, the team may have to update multiple copies; if one place is missed, parts of the system may behave differently. Duplication analysis helps identify repeated code areas so the team can assess maintenance costs and reuse opportunities.

In continuous code quality inspection, it is necessary to distinguish **duplication on changed code** from **duplication on the overall project**. The overall project metric shows the accumulated picture of the codebase; the metric on changed code focuses on the code that a PR is introducing. A project may have high overall duplication due to legacy code, while a new PR creates no additional copies. Conversely, overall duplication may be low while a small PR introduces a significant repeated block.

These two perspectives complement each other. The team can use the new-code metric to prevent duplication debt from growing, while planning improvements to legacy code based on actual scope and risk.

## 1. What is code duplication?

Code duplication is the repetition of similar code structure, statements, or logic across multiple locations. Similarity can range from nearly verbatim copies to segments sharing the same structure while differing in variable names, constants, or a few statements.

For example, two functions handling shipping fees follow the same sequence of steps: checking address, getting distance, applying thresholds, and calculating fee. If the two functions are copied and edited separately, a threshold change might be updated in only one place.

```javascript
function calculateStandardDelivery(distance) {
  if (distance <= 5) return 20000;
  if (distance <= 15) return 35000;
  return 50000;
}

function calculateExpressDelivery(distance) {
  if (distance <= 5) return 30000;
  if (distance <= 15) return 45000;
  return 60000;
}
```

The two functions have nearly identical structures but different fee tiers. This may be worth examining as duplication if the difference is simply configurable parameters. However, extracting into a shared function is only appropriate when both policies genuinely share the same rule and change lifecycle. If standard and express fees are governed by independent policies, a shared abstraction may make the code harder to understand.

## 2. Common forms of duplicated code

Clone detection tools typically search for code segments whose similarity exceeds a threshold. A common classification in clone research helps visualize duplication forms, though exact naming and detection capabilities depend on the analyzer.

| Clone form | Characteristics | General example |
|---|---|---|
| Type 1 – nearly identical | Minor differences in whitespace, formatting, or comments | Two identical statement blocks formatted differently by a formatter |
| Type 2 – structurally similar | Variable names, function names, or literals may differ | `total = price * rate` and `amount = cost * taxRate` |
| Type 3 – partially similar | Some statements added, removed, or modified | Two functions with the same processing flow, one having an extra validation step |
| Type 4 – behaviorally equivalent | Different structure, yet may perform equivalent behavior | Two algorithms with different syntax producing the same result for an input domain |

Many static code analysis tools mainly detect duplication forms based on tokens, statements, or syntactic structure. Do not assume a typical scanner can prove two syntactically different code segments are semantically equivalent. When behavioral equivalence must be determined, inspect algorithms, inputs, state, and execution conditions.

### 2.1. Clone blocks, duplicated lines, and duplication percentage

A report may describe:

- **Clone block:** a code region considered duplicated with one or more other regions.
- **Duplicated lines:** the number of lines counted by the tool as belonging to duplicated regions.
- **Duplicated blocks:** the number of clone groups or segments identified.
- **Duplication percentage/density:** the ratio of duplicated lines to total lines within the measurement scope.

Tools may count by tokens, statements, lines, or blocks; rules for counting duplicated lines may also vary. Therefore, use definitions and figures provided by the same analyzer when comparing. Do not infer duplicated lines merely by counting lines in a screenshot or summing block counts if blocks overlap.

## 3. Why inspect duplication in two scopes?

### 3.1. Overall project duplication

The overall/project duplication metric measures duplicated code within the project's configured source scope at a revision. It shows existing duplication debt in the codebase and helps identify modules with many repeated areas.

This metric is useful for:

- Tracking code structure quality trends across multiple versions.
- Identifying modules or directories with many clone segments.
- Planning refactoring and reducing maintenance costs.
- Assessing the cumulative impact of many changes over a long period.

However, the overall metric can be dominated by the volume of legacy code. A small PR that increases duplication in one module may not noticeably shift the project-wide rate.

### 3.2. Duplication on new or changed code

The new-code duplication metric focuses on code identified as new relative to the tool's baseline. Depending on the product, this scope can be determined from the PR diff, reference branch, previous version, or a point in time.

This metric is useful for:

- Preventing PRs from creating unnecessary extra copies.
- Including duplication conditions in quality gates for new code.
- Reviewing clone blocks that were just added or modified.
- Evaluating a change's impact without forcing the PR to resolve all legacy debt.

Not all line changes are counted equally. One tool may consider added or modified lines as new code; another uses SCM diff, merge base, or its own determination method. Verify the active new-code definition.

### 3.3. Two scopes answer two different questions

| Scope | Main question | How it is used |
|---|---|---|
| Overall project | How much duplication does the codebase currently have? | Track quality debt and plan refactoring |
| New/changed code | Does the current PR introduce additional duplication? | PR review and quality gate evaluation |

A project may have 18% overall duplication while a new PR has only 1%. This shows the current PR introduces little extra duplicated code, not that legacy debt has been resolved. Conversely, a project with 2% overall duplication can still have a PR with 14% duplicated new code; a small project-wide rate should not obscure a new problem.

## 4. How duplication percentage is calculated

A commonly used general formula is:

\[
\text{Duplication \%} = \frac{\text{Lines counted as duplicated}}{\text{Total lines in measurement scope}} \times 100\%
\]

Numerator and denominator must belong to the same scope, revision, and counting definition. A tool may use analyzable lines, executable statements, tokens, or another unit instead of raw LOC.

### 4.1. Example on the overall project

Suppose a project has 40,000 lines of code in measurement scope and the analyzer identifies 4,800 lines as duplicated lines:

\[
\frac{4,800}{40,000} \times 100\% = 12\%
\]

Overall project duplication is 12% under the analyzer's definition. This figure describes the proportion of lines counted as duplicated, not that 12% of the system's functionality is redundant or buggy.

### 4.2. Example on new code

A PR adds 240 new lines of code. The analyzer identifies 36 lines within the new-code scope belonging to clone blocks:

\[
\frac{36}{240} \times 100\% = 15\%
\]

Duplication on new code is 15%. If the quality gate sets a maximum threshold of 5%, this condition will fail. The 5% threshold is only an example; apply the project's actual policy.

### 4.3. Do not add module percentages together

If modules vary in size, do not take a simple arithmetic mean of duplication rates to represent the entire project. Under the same definition and non-overlapping scopes, the aggregated rate is calculated from total duplicated lines divided by corresponding total LOC.

Example:

| Module | Duplicated lines | Total lines in scope | Duplication |
|---|---:|---:|---:|
| `catalog` | 600 | 10,000 | 6% |
| `order` | 900 | 30,000 | 3% |
| **Overall project** | **1,500** | **40,000** | **3.75%** |

The aggregated rate is `1,500 / 40,000 = 3.75%`, not the arithmetic average 4.5%. If modules share sources or scopes overlap, deduplicate before aggregating or use the tool's official aggregation mechanism.

## 5. How to understand duplication on changed code

This is the most confusing part because a clone can consist of one new code segment and one pre-existing segment.

### 5.1. New code duplicates legacy code

Suppose a PR adds a validation function closely resembling a function already in `LegacyValidator`. The clone pair has one side in new code and the other side in legacy code.

When evaluating new code, what matters is whether the added code repeats existing codebase logic. Many tools only count lines belonging to new code toward new-code duplication, rather than counting both sides of the clone pair. However, exact handling depends on the analyzer and new-code definition.

When reading results, inspect both locations: the new location shows what the PR just added; the old location shows what logic might be reused or needs revisiting. Do not assume both sides belong to the PR just because they form a clone pair.

### 5.2. Both copies added in the same PR

If a PR adds two similar code blocks in two new files, both may fall within new-code scope. Depending on how the analyzer calculates duplicated lines, lines from one or both sides may be counted toward the numerator. Do not assume a one-sided or two-sided counting rule; check the tool's documentation and report examples.

### 5.3. PR edits an old block making it more similar to another

A PR may modify legacy code and cause two blocks to become similar. The tool may treat the modified lines as new code, or detect clones based on current blocks. Thus, a small change can increase new-code duplication even when most of the code segment already existed beforehand.

Inspect the diff and both clone locations to identify exactly what was added/edited and what is merely old context.

### 5.4. Rename, move, and refactor

When moving files, renaming symbols, or refactoring structure, the tool may pair clones differently than before due to changes in paths, fingerprints, or syntax. New-code duplication results may shift even though similar logic remains. Verify using the diff, SCM metadata, and clone block details.

## 6. Example comparing two scopes on the same project

Suppose a project has 50,000 LOC, of which 6,000 lines are counted as duplicated. A PR adds 300 LOC and has 45 new lines inside clone blocks.

| Metric | Numerator | Denominator | Result |
|---|---:|---:|---:|
| Overall project duplication | 6,000 | 50,000 | 12% |
| PR new-code duplication | 45 | 300 | 15% |

The two percentages do not contradict each other. The overall rate is computed across the entire project; the new-code rate looks only at new code. The PR has higher duplication than the overall level, even though its contribution to project-wide duplicated lines is still small.

Suppose the team later refactors an old module, reducing project-wide duplicated lines to 5,000 out of 50,000 LOC while the new PR remains unchanged. Overall duplication drops to 10%, while the PR's new-code duplication remains 15%. This is a logical result: refactoring legacy code improves the overall picture, but does not change the quality of new code in that PR.

## 7. Why can duplication cause risk?

Duplicated code is not automatically a bug. Risk arises when copies must change together without any mechanism to guarantee synchronization.

### 7.1. Logic drifts over time

When a business rule changes, one copy may be updated while another is missed. As a result, the system processes the same action differently across different flows.

### 7.2. Bug-fix cost increases

A bug residing in multiple copies must be found and fixed in multiple places. If the team only fixes the first reported location, remaining locations can continue causing bugs.

### 7.3. Testing and review must be repeated

Multiple copies increase the number of locations requiring review and testing. A common change may need many similar tests to ensure every place stays consistent.

### 7.4. Security or inconsistent data-validation risks

If authentication, authorization, or input filtering logic is copied, one copy may receive a security patch while another still uses the old handling. This is why clones in sensitive areas must be evaluated by risk, not just by percentage.

## 8. When is duplication acceptable?

Not every similar code segment needs to be extracted into a shared abstraction. There are cases where intentional duplication reduces coupling and keeps components independent.

Consider keeping repeated code when:

- The two code segments belong to two different business domains and are expected to change independently.
- Creating a shared abstraction requires many parameters or conditional branches that make the API hard to understand.
- The code segment is very small, stable, and has low maintenance cost.
- The code is auto-generated, and the generation source is what should be managed.
- Sharing creates unwanted dependencies between modules or teams.

Conversely, consider refactoring when code segments share the same business meaning, the same change rules, and need simultaneous updates. Decisions must be grounded in context, not merely because the scanner flagged a clone.

## 9. How to review a clone block

When the scanner reports duplication, open both or multiple related locations and examine:

1. **Business meaning:** do the code segments solve the same problem?
2. **Input conditions:** do they share the same assumptions, validation, and boundary rules?
3. **Output behavior:** do results and side effects need to be identical?
4. **Change lifecycle:** when a rule changes, do the segments need simultaneous updates?
5. **Module boundaries:** do the segments belong to the same layer or bounded context?
6. **Testability:** can a shared abstraction be created while still testing behaviors independently?
7. **Abstraction cost:** is the shared solution simpler than keeping two code segments?

After review, you can decide to extract a function, create a shared module, parameterize differences, keep intentional duplication, or record an exception per process. Do not refactor merely to lower a percentage if the result is a harder-to-understand abstraction.

## 10. Ways to reduce duplication

### 10.1. Extract a function or method

When multiple functions repeat the same group of operations, you can move the common part into a separate function and pass differing data via parameters.

```javascript
function calculateDeliveryFee(distance, baseFee, middleFee, longFee) {
  if (distance <= 5) return baseFee;
  if (distance <= 15) return middleFee;
  return longFee;
}

function calculateStandardDelivery(distance) {
  return calculateDeliveryFee(distance, 20000, 35000, 50000);
}

function calculateExpressDelivery(distance) {
  return calculateDeliveryFee(distance, 30000, 45000, 60000);
}
```

This example reduces repeated conditional logic. Before applying it, verify that the policies share the same rules for thresholds, distance units, negative values, and invalid input cases.

### 10.2. Create a shared module or library

If multiple services genuinely need the same rule, logic can be moved into a shared library. Versioning, dependencies, and ownership must be managed so library changes do not create unexpected coupling or release risks.

### 10.3. Use configuration or data tables for differences

If code segments share the same algorithm but differ in thresholds, rates, or labels, differences can be placed into configuration or a data table. This works well when data is cleanly structured and needs separate management.

### 10.4. Use templates or code generation when appropriate

In some systems, repeated code is generated from schemas or templates. In such cases, modifying the template source or generator can be more sustainable than directly editing generated files. Classify generated code properly in the analysis scope and still inspect artifacts if they impact the product.

### 10.5. Avoid overly generic abstractions

An abstraction with too many parameters, boolean flags, or special branches can be harder to read than two separate code segments. Prefer abstractions that express a stable business concept with a clear name. If two segments are only syntactically similar with different purposes, keeping them separate may be the better decision.

## 11. Measuring duplication in CI and pull requests

A duplication-checking pipeline typically includes:

```mermaid
flowchart TD
    A[Check out exact revision and baseline] --> B[Build and prepare source]
    B --> C[Scanner detects clone blocks]
    C --> D[Compute project-wide measures]
    C --> E[Identify clone parts in new code]
    D --> F[Publish project duplication]
    E --> G[Publish new-code duplication]
    F --> H[Quality gate and dashboard]
    G --> H
    H --> I[PR review and clone handling]
```

This is a conceptual model. How the scanner detects clones, counts lines, and links PRs depends on the tool.

### 11.1. Consistent source scope

Duplication can only be compared meaningfully if runs use the same rules for production source, test source, generated code, vendor code, and exclusions. If one run includes the `generated/` directory and the next excludes it, the rate can shift significantly without any refactoring.

### 11.2. Baseline and Git history

New-code duplication often depends on a baseline or SCM diff. CI must check out the right commit, provide the reference branch, and have sufficient history as required by the analyzer. If the baseline is wrong, clones can be misclassified between new and legacy code.

### 11.3. Scanner and server results

The scanner may detect clones on the runner and send measures to the server. If processing is asynchronous, CI must wait for the server to finish before reading the quality gate. Successful upload does not mean the duplication gate has passed.

### 11.4. Keep run evidence

Store commit SHA, branch, project key, scanner version, scope/exclusions, baseline, and task ID. When duplication changes abruptly, this metadata helps distinguish a source change, baseline shift, and configuration change.

## 12. Setting quality gates for duplication

Quality gates can place conditions on overall duplication or on new code. The two approaches have different goals.

### 12.1. Gate on new code

A gate on new code helps prevent PRs from creating extra duplication. For example, the team may set a maximum of 5% duplication on new code. Specific thresholds must be based on current baseline, tool reliability, and project type.

The advantage is that PRs do not have to resolve all historical duplication to be merged. The team can keep legacy debt in the backlog and require new changes not to worsen the situation.

### 12.2. Gate on the overall project

An overall gate may fit when a project has a stable baseline and the team wants to keep the rate below a threshold. However, if the codebase already has high duplication, this gate can block even PRs that do not increase duplication. In that case, a transition policy or planned gradual reduction target is needed.

### 12.3. Do not rely on a single rate for the entire decision

A small clone in rarely used code may carry less risk than a clone in authorization or pricing logic. A quality gate can check the percentage, but review must examine code type, severity/risk, number of locations, and need for synchronized changes.

Do not exclude directories or disable rules just to make a gate pass. If duplication is intentional, record the reason and scope under an exception process.

## 13. Example of handling duplication in a PR

A PR adds two new endpoints. The scanner detects:

- A new clone block in the second endpoint similar to the first endpoint.
- A clone block in a new endpoint similar to a pre-existing helper.
- Project overall duplication is 7%, while the PR's new-code duplication is 11%.

The team reviews in sequence:

1. Open the clone locations to determine which parts are in the PR and which are legacy code.
2. Check whether the two endpoints share the same business rule or merely surface structure.
3. Check whether the existing helper has a suitable API and belongs to the right owning module.
4. If logic is genuinely shared, extract or call the helper and add tests for edge/differing cases.
5. If the two endpoints must change independently, document the rationale for keeping them separate and assess whether there is a safer way to reduce duplication.
6. Re-run tests and scanner on the new commit.
7. Confirm new-code duplication changed due to refactoring, not baseline or exclusions.

In this example, the 7% overall rate provides codebase context; the 11% new-code rate indicates the current PR needs inspection. The two figures should not replace each other.

## 14. Common mistakes when reading duplication figures

| Symptom or interpretation | Possible cause | How to check |
|---|---|---|
| Overall duplication drops but PR still fails | New code has a high duplication rate | Inspect new-code duplication and PR clone locations |
| New-code duplication drops after changing baseline | New-code scope changed | Compare reference branch, merge base, and new-code definition |
| Rate increases after enabling a new analyzer version | Detection algorithm or threshold changed | Compare scanner versions and clone rules |
| Rate drops after adding generated code | Denominator or exclusions changed | Check source inventory and denominator calculation |
| One clone pair counted as multiple blocks | Overlapping blocks or how the tool groups clones | Review analyzer's duplicated lines/blocks definitions |
| Same logic not detected | Tool does not support that clone type or threshold is too high | Check analyzer capabilities and review manually |
| Clones across multiple modules double-counted | Shared source or overlapping project scopes | Check project mapping and aggregation configuration |
| Overall rate hides weak modules | Large module with low rate dilutes aggregate figure | Inspect duplication by module and high-risk locations |

When figures change, inspect source diff, baseline, scanner version, rules/configuration, source scope, and exclusions before concluding the team improved or regressed.

## 15. Duplication review checklist

- [ ] Distinguished overall project duplication from new-code duplication.
- [ ] Understood how the analyzer defines clone blocks and duplicated lines.
- [ ] Numerator and denominator belong to the same scope, revision, and measurement definition.
- [ ] Identified the baseline/reference branch used to classify new code.
- [ ] Inspected both the new-code location and corresponding clone location.
- [ ] Did not merge two segments solely because they are syntactically similar while differing in business meaning.
- [ ] Considered module ownership and logic change lifecycle.
- [ ] Generated code, vendor code, test sources, and exclusions are handled consistently.
- [ ] Module-level figures are viewed alongside aggregated figures when needed.
- [ ] Gates on new code and overall project are clearly distinguished.
- [ ] Refactoring has tests protecting before/after behavior.
- [ ] Did not disable rules or exclude code just to lower the percentage.
- [ ] Post-change results are tied to the exact commit and analysis task.

## 16. Terms to remember

| Term | Meaning |
|---|---|
| Code duplication | Repeated code or code with very similar structure across multiple locations |
| Clone detection | Technique for detecting similar code segments |
| Clone block | A code region identified as duplicated with another region |
| Duplicated lines | Number of lines counted by the tool as belonging to duplicated regions |
| Duplication percentage | Ratio of duplicated lines to total lines in the measurement scope |
| Overall duplication | Duplication calculated across the entire project scope |
| New-code duplication | Duplication calculated on new code relative to a baseline |
| Clone pair | A pair of code regions identified with a level of similarity |
| Source scope | Set of files included in analysis |
| Baseline | Reference point distinguishing new code from existing code |
| Refactoring | Improving code structure while preserving external behavior |
| Generated code | Code automatically generated from templates, schemas, or tools |

Overall project duplication indicates existing duplicated-code debt; duplication on changed code indicates whether the current PR introduces repeated code into the codebase. To interpret them accurately, use the same clone definitions, scope, and baseline, inspect both sides of a clone pair, and evaluate business meaning before refactoring. When CI tracks the two scopes separately and quality gates focus on new code, the team can stop duplication from growing while still planning legacy debt cleanup based on risk and evidence.
