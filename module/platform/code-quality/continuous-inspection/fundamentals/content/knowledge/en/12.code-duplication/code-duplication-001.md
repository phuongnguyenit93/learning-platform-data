# Concept of Duplicated Blocks and How Tools Detect Them

In the **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS** module, the team integrates code quality evaluation into commits, pull requests (PRs), and CI using rules, quality profiles, quality gates, along with coverage, duplication, and complexity metrics. Duplication measures the extent of repeated code segments within the analysis scope. Understanding the concept of duplicated blocks and how tools find them helps the team distinguish harmful copies from legitimately similar structures.

A duplicated block is commonly called a code clone. It is a code segment whose content or structure is identical or nearly identical to another code segment according to the tool's criteria. Two blocks may reside in the same file, across different files, across multiple modules, or even across different repositories if the system is capable of analyzing that scope.

Tools do not necessarily understand that two code segments implement the same business rule. Most duplication detectors search for similarity patterns in text, tokens, or syntactic structure. Therefore, results must be read in context: some repetitions should genuinely be consolidated, some are merely similar in form, and there is also logic with the same meaning written differently enough that the tool does not recognize it.

## 1. What is a duplicated block?

A duplicated block is a code region whose content or structure is similar enough to another code region to pass the tool's detection criteria. These two regions may be called a clone pair; when there are multiple similar regions, the tool may group them into a clone group.

A simple example:

~~~typescript
function calculateFirstOrderTotal(subtotal: number, tax: number): number {
  const total = subtotal + tax;
  return Math.round(total * 100) / 100;
}

function calculateSecondOrderTotal(subtotal: number, tax: number): number {
  const total = subtotal + tax;
  return Math.round(total * 100) / 100;
}
~~~

The two functions have different names, but their bodies perform the same calculation. A token-based or structure-based tool can recognize the body as a duplicated block.

However, two similar segments do not necessarily have to be merged. They might share a pricing calculation rule and should call a shared function. Or they might belong to two business domains whose rules change independently, in which case merging them creates unwanted coupling. The tool only provides a signal for developers to investigate; design decisions must be based on semantics and responsibility boundaries.

### 1.1. Common forms of duplication

- **Verbatim duplication:** a code segment is copied almost intact to another location.
- **Duplication after renaming:** the structure and statements are identical, but variable names, function names, or constants have been changed.
- **Duplication with minor edits:** two segments share the same main structure but differ by a few statements or conditions.
- **Pattern-based duplication:** multiple segments repeat the same processing structure, changing only data or parameters.
- **Semantic duplication:** code segments serve the same purpose but are written with different structures or algorithms.

The first forms are usually easier to detect with text or token analysis. Semantic duplication is much harder and often requires deep analysis, business domain knowledge, or human review.

### 1.2. Code clones and copy-paste

Copy-paste is a common way code clones are created: a developer copies a code segment and adjusts it for a new location. However, code clones do not come solely from copy-paste. Two people can independently write similar segments because they follow the same pattern, call the same API, or implement a familiar algorithm.

Conversely, not every copy-paste operation creates duplication that the tool will report. If the copied segment has been heavily modified, falls below the minimum threshold, or is within an excluded scope, the tool may not detect it.

## 2. Similarity levels of code clones

In code clone detection research, a classification by degree of similarity is commonly used. Naming and boundaries may vary across literature or tools, but the four categories below help clarify common similarity types.

### 2.1. Type 1 — Nearly verbatim duplication

Two blocks are identical in statements and structure; the main differences may be whitespace, line breaks, or comments.

Example:

~~~javascript
function isEligible(age) {
  if (age >= 18) {
    return true;
  }
  return false;
}
~~~

~~~javascript
function isEligible(age){
    if(age >= 18){
        return true;
    }
    return false;
}
~~~

If the tool normalizes formatting or ignores whitespace and comments, the two blocks can be detected as a Type 1 clone.

### 2.2. Type 2 — Duplication after renaming or changing constants

The statement structure is identical, with differences in identifier names, literal values, or certain surface details.

~~~typescript
function calculateNetPrice(price: number, discount: number): number {
  const result = price - discount;
  return Math.max(result, 0);
}
~~~

~~~typescript
function calculateAvailableCredit(balance: number, used: number): number {
  const remaining = balance - used;
  return Math.max(remaining, 0);
}
~~~

The two functions have the same processing structure even though the variable names and business semantics differ. A tool using token normalization can replace identifier names with a common symbol and detect the similarity.

### 2.3. Type 3 — Duplication with edited, added, or removed statements

Two blocks retain most of a shared structure but have some statements added, deleted, or modified.

For example, two order-checking functions both validate status and amount, but one also checks the refund limit. A tool with difference tolerance can recognize most of the two blocks as similar.

The tolerance level depends on the algorithm and configuration. If too much difference is allowed, results may include many segments that are only partially similar and have no refactoring value.

### 2.4. Type 4 — Functional or semantic duplication

Two code segments perform the same function but may differ in structure, language, or algorithm.

For example, one segment uses a loop to compute a sum, while another uses a reduce function. Both can produce the same result without being similar in tokens or syntax.

Detecting Type 4 is harder because the tool must infer behavior or meaning. Many duplication measurement tools in CI primarily look for clones based on text, tokens, or structure rather than proving two code segments have the same semantics. Therefore, do not expect typical duplication metrics to identify every piece of repeated business logic.

### 2.5. Comparison table of clone levels

| Clone type | Characteristics | Typical detection level |
|---|---|---|
| Type 1 | Nearly identical verbatim, differing in formatting or comments | Easy |
| Type 2 | Renamed variables, functions, or literals while preserving structure | Fairly easy with token normalization |
| Type 3 | Some statements added, deleted, or modified | Depends on the algorithm's tolerance |
| Type 4 | Same behavior or meaning but different structure | Hard, often requires semantic analysis |

This is a conceptual model; not every tool classifies or reports clones using these exact four labels.

## 3. Why can duplication increase maintenance costs?

Duplication becomes a problem when multiple copies represent the same rule or responsibility but must be maintained separately.

Suppose refund-limit checking logic is copied into three services. When the policy changes, the team must find and update all three places. If only two places are updated, behavior across services becomes inconsistent. Tests may still pass in each service if the test suite does not check the new policy at the missed location.

Some common impacts:

- **Increased cost of change:** the same rule must be modified in multiple places.
- **Easy to miss copies:** developers do not know another location also needs updating.
- **Inconsistent behavior:** copies gradually diverge after multiple edits.
- **Hard-to-maintain tests:** multiple copies require similar test suites.
- **Difficult root-cause tracing:** a bug may appear only in one copy that has drifted.
- **Increased code size:** repeated statements make the codebase longer and harder to read.

However, duplication is not always harmful. Some short, stable repetitions, or those belonging to two independent business domains, may be easier to understand than a shared abstraction. The goal is not to delete every similar segment, but to reduce repetition that increases the cost of change or creates inconsistency risks.

## 4. How do tools detect duplicated blocks?

Implementations differ across products, but the detection pipeline typically has main stages: scope selection, code preprocessing, building a comparable representation, candidate search, similarity verification, and result aggregation.

~~~mermaid
flowchart TD
    A["Source files and scope configuration"] --> B["Select languages, file types, and exclusions"]
    B --> C["Preprocessing / normalization"]
    C --> D["Tokenize or analyze structure"]
    D --> E["Build index and find candidate regions"]
    E --> F["Compare against similarity threshold"]
    F --> G["Group related clones"]
    G --> H["Compute duplicated blocks, lines, or density"]
    H --> I["Report locations and metrics"]
    I --> J["Developer review and handling decision"]
~~~

### 4.1. Selecting the analysis scope

Before searching for clones, the tool needs to know which files are in scope:

- Supported languages and file types.
- Source directories and modules to analyze.
- Whether to compare across files or only within each file.
- Whether to analyze test code.
- Whether to exclude auto-generated code, vendor libraries, build outputs, or minified files.
- Whether to limit scope by project, branch, or New Code.

Scope determines the results. If a source directory is excluded, duplication in that directory will not appear. If the tool only compares within the same module, copies in another module may not be found.

Exclusion rules need a rationale. Excluding entire directories just to lower duplication can make reports look better while hiding real issues.

### 4.2. Preprocessing and normalization

Source code may be normalized before comparison to reduce unimportant differences. Depending on the tool, this step may:

- Normalize whitespace and line breaks.
- Ignore or strip comments.
- Normalize variable names or identifiers.
- Normalize literals such as strings and numbers.
- Ignore certain syntactic constructs that do not affect the comparison.
- Split code into units such as statements, tokens, functions, or blocks.

Not every tool performs all of the steps above. Some tools use tokens, some use abstract syntax trees (ASTs), and some use other representations. Stronger normalization increases the ability to find similar segments after renaming, but also risks treating segments with different meanings as identical.

### 4.3. Tokenizing source code

Tokenization converts code into a sequence of tokens representing keywords, identifiers, operators, delimiters, and literals as defined by the tool.

For example, the code segment:

~~~typescript
const total = price + tax;
return total;
~~~

can be represented conceptually as:

~~~text
KEYWORD IDENTIFIER OPERATOR IDENTIFIER OPERATOR IDENTIFIER
KEYWORD IDENTIFIER
~~~

If another segment only renames variables, the normalized token sequence may remain identical. This helps the tool detect Type 2 clones even when the text does not match verbatim.

### 4.4. Indexing and finding candidate regions

Comparing every code segment against every other segment can be very expensive in large repositories. Therefore, many algorithms build indexes to quickly find potentially similar regions.

Some common techniques in clone detection:

- **Hashing:** creating fingerprints for token segments or substrings; regions with matching fingerprints are grouped as candidates.
- **N-grams or token windows:** splitting the token sequence into fixed-length windows to find segments sharing many tokens.
- **Suffix tree or suffix array:** supporting fast discovery of common substrings in large datasets.
- **AST-based matching:** comparing syntax tree structures to reduce dependence on text formatting.
- **Fingerprinting:** creating a stable identifier for a code region to track findings across analysis runs.

These are common technical approaches, not a single algorithm used by every tool. Products may combine multiple techniques and apply language-specific optimizations.

### 4.5. Verifying candidates against thresholds

After finding candidate regions, the tool checks whether they are similar enough according to defined criteria. Criteria may include:

- Minimum number of consecutive tokens.
- Minimum number of statements or lines.
- Allowed level of difference.
- Whether the language structures are compatible.
- Whether gaps or differing statements exceed the threshold.

Thresholds prevent reporting very short and common segments, such as a simple return statement. Specific thresholds typically depend on the language and product. You should not take a fixed number from one tool and apply it to another.

### 4.6. Grouping clones and generating reports

One code region may be similar to multiple other regions. The tool may group related locations into a clone group to avoid presenting fragmented pairs.

Reports typically provide:

- File and location of each block.
- Code segments considered similar.
- Number of blocks or lines counted as duplicated.
- Duplication percentage.
- Analysis scope such as the whole project or New Code.
- Links to details so developers can compare two regions.

How a line repeated in multiple locations is counted can differ between platforms. Read the metric definition before summing numbers from reports.

## 5. What do tools commonly ignore or treat as equivalent?

To recognize similar code, tools may ignore certain surface differences. However, exact rules depend on the language and algorithm.

| Element | Possible handling | Notes |
|---|---|---|
| Whitespace and line breaks | Ignored or normalized | Usually does not change program meaning |
| Comments | May be ignored | Some comments carry important information for readers even though they do not affect execution |
| Variable or parameter names | May be normalized | Helps detect copied segments that were renamed |
| Literals | May be preserved or normalized | Two different values may represent different business rules |
| Added or deleted statements | A tolerance level may be allowed | Higher tolerance requires more contextual review |
| Syntactic structure | May be compared via AST | Depends on parser and language |
| Actual behavior | Usually not proven by typical clone detectors | Requires tests, semantic analysis, or review |

For example, two segments both call a permission-check function but pass different roles. If the tool normalizes literals too aggressively, they may be flagged as clones. However, the difference in roles may be an important business requirement. Developers must inspect the specific content before refactoring.

## 6. What can tools miss?

No duplication tool guarantees finding every form of repetition. Common limitations include:

- Same logic written using a different algorithm.
- The same business rule implemented across multiple layers with different names and structures.
- Code segments edited enough to fall outside the similarity threshold.
- Copies located outside the analyzed repository or module scope.
- Unsupported languages or file types.
- Code clones too short to reach the reporting threshold.
- Variants generated from templates or code generators handled by separate rules.

Therefore, zero duplication does not prove a project has no repeated business logic. It only indicates that the tool found no clones under its current method, thresholds, and scope.

Conversely, a duplication warning does not by itself prove that the code segments should be merged. They may be standard repeated structures, two different business domains, or code that must remain independent due to security and deployment boundaries.

## 7. Reading duplication metrics properly

Platforms may report several different metrics. You must distinguish duplicated blocks, clone pairs, duplicated lines, and duplication percentage.

### 7.1. Duplicated blocks

Duplicated blocks is the number of code regions identified as duplicated according to the tool's criteria. One block may have one or more copies. Some tools report the number of clone groups, while others report the number of pairs or regions; these counts should not be treated as equivalent.

### 7.2. Duplicated lines

Duplicated lines is the number of lines the tool counts toward duplication. Counting rules may differ when a line appears in multiple copies or when clones overlap.

Use the platform's definition rather than inferring line counts from a list of clone pairs.

### 7.3. Duplication density

A common representation:

\[
\text{Duplication Density} =
\frac{\text{Lines counted as duplicated}}
{\text{Total lines eligible for analysis}}
\times 100\%
\]

For example, if the scope has 1,000 eligible lines and the tool counts 80 duplicated lines:

\[
\frac{80}{1000} \times 100\% = 8\%
\]

The 8% rate is only meaningful when you know the scope, line-counting method, and exclusions. A tool may use a different denominator or counting method, so read the product's metric documentation.

### 7.4. New Code duplication and overall duplication

- **New Code duplication:** measures duplication in code identified as new relative to a baseline.
- **Overall duplication:** measures across the entire analyzed codebase scope.

A PR may introduce no new duplication while the project still has a high overall duplication rate due to legacy technical debt. Conversely, overall duplication may be low while a new PR copies a large block into two places.

Track the two scopes separately. PR quality gates typically focus on New Code to control current changes, while the overall dashboard helps plan long-term improvements.

### 7.5. Do not interpret a single metric in isolation

Low duplication density does not prove good design. A system may duplicate business logic in ways that are hard to detect with tokens. High duplication density also does not mean every clone should be merged. You must look at location, meaning, change frequency, and maintenance cost.

## 8. Example: detecting copied shipping-fee calculation logic

Suppose two modules share the same remote-area shipping surcharge calculation. A developer copied the logic from the orders module to the replacements module.

### Before refactoring

~~~typescript
function shippingFeeForOrder(weightKg: number, remoteZone: boolean): number {
  let fee = 12000 + weightKg * 2500;

  if (remoteZone) {
    fee += 15000;
  }

  return Math.round(fee);
}

function shippingFeeForReplacement(weightKg: number, remoteZone: boolean): number {
  let fee = 12000 + weightKg * 2500;

  if (remoteZone) {
    fee += 15000;
  }

  return Math.round(fee);
}
~~~

The tool may detect the bodies of both functions as a clone group. The developer needs to verify whether the two flows truly use the same fee policy and share the same change cycle.

### After verifying the same rule

The shared calculation can be extracted:

~~~typescript
function calculateShippingFee(weightKg: number, remoteZone: boolean): number {
  let fee = 12000 + weightKg * 2500;

  if (remoteZone) {
    fee += 15000;
  }

  return Math.round(fee);
}

function shippingFeeForOrder(weightKg: number, remoteZone: boolean): number {
  return calculateShippingFee(weightKg, remoteZone);
}

function shippingFeeForReplacement(weightKg: number, remoteZone: boolean): number {
  return calculateShippingFee(weightKg, remoteZone);
}
~~~

This refactoring may be appropriate if the two flows genuinely share the same rule and need to change together. If the fee policies for orders and replacements will diverge in the future, consider separating the policies or passing explicit configuration rather than forcing them to share code.

### 8.1. Tests after refactoring

Before merging, there should be tests verifying the result of each flow. After refactoring, re-run tests to ensure the results remain unchanged.

~~~typescript
describe("calculateShippingFee", () => {
  it("calculates the standard zone fee", () => {
    expect(calculateShippingFee(2, false)).toBe(17000);
  });

  it("adds the remote zone surcharge", () => {
    expect(calculateShippingFee(2, true)).toBe(32000);
  });
});
~~~

The test example only illustrates verifying the output. Real systems must confirm currency units, rounding rules, weight limits, and invalid input cases.

After making changes, run tests and re-analyze on the exact commit. Verify whether duplication decreased according to the tool's measurement, while reviewing whether the abstraction is meaningful and does not increase coupling.

## 9. When to refactor and when to keep code segments separate?

Do not automatically refactor every warning. Decisions should be based on business meaning, likelihood of changing together, and the cost of creating an abstraction.

### 9.1. Consider merging when

- The code segments implement the same business rule.
- They tend to change at the same time.
- The shared part can be named clearly.
- Extraction does not expose internal details or create unnecessary dependencies.
- Sufficient tests exist to protect behavior before and after refactoring.
- Merging reduces the number of places to update when the policy changes.

### 9.2. Consider keeping separate when

- The two segments only look structurally similar but belong to two different business domains.
- They have independent reasons to change.
- An abstraction would require many parameters or control flags to distinguish behavior.
- Sharing creates coupling between modules that need independent deployment.
- The code segment is too small and stable, making the abstraction cost greater than the benefit.
- Security or ownership boundaries require keeping the logic independent.

### 9.3. Signs of a poor abstraction

A refactoring may reduce duplication while producing a harder-to-understand design. Watch out for:

- A shared function having too many parameters or boolean flags.
- Different business logic bundled into one large function with many branches.
- Generic function names that do not reflect responsibility.
- Calling modules needing to understand another module's internal details.
- Changing one rule forcing many unrelated components to be modified.
- Tests needing excessive state setup to verify a simple behavior.

The goal is to place shared logic at the right boundary and keep separate rules where responsibilities are clear.

## 10. Common techniques to reduce duplication

### 10.1. Extract function

Move a processing segment with a clear responsibility into its own function, then call that function where needed. This technique fits when repeated segments share the same meaning and input/output contract.

### 10.2. Extract module or component

When shared logic belongs to an independent responsibility used by multiple components, it can be extracted into a module or component. You must manage the public API, ownership, and change lifecycle.

### 10.3. Use configuration or data tables

If code segments differ only in certain values or data rules, the differences can be moved into configuration or a data table. This approach avoids copying entire processing branches, though it requires schema validation and control over configuration data.

### 10.4. Use strategy or polymorphism

When multiple flows share the same general process but differ in one business step, strategy or polymorphism can express the varying part clearly. Do not use a pattern just to reduce line count; the new structure must be easier to understand than the old one.

### 10.5. Use templates or generators for systematic code

If many files repeat because they are generated from the same pattern, consider improving the template or generator. Editing generated copies directly can be overwritten on the next build. Identify whether the source of truth is the template, schema, or generated code.

Not all duplication needs to be removed. Repeated structures required by frameworks, protocols, or configuration can be retained or excluded from metrics using justified rules.

## 11. Duplication in production code, tests, and generated code

### 11.1. Duplication in production code

This is usually the priority area because repeated logic can cause inconsistent business changes. Prioritize reviewing validation, calculations, access permissions, state transitions, and data access.

### 11.2. Duplication in test code

Tests may repeat setup structures, data, and assertions. Some repetition is acceptable so each test stays independent and readable. Some repetition can be moved into fixtures, builders, or helpers.

Avoid creating overly generic helpers that make it hard for readers to see what a test is verifying. Test readability and independence matter more than eliminating every repeated line.

### 11.3. Auto-generated code

Auto-generated code may have many similar blocks because the generator applies the same template. If developers only edit generated files, changes may be lost when the generator runs again.

Identify:

- Which files are the source of truth.
- Which files are auto-generated.
- Whether the duplication tool supports appropriate exclusions.
- Whether exclusions affect code areas that need oversight.
- Whether the template or generator needs improvement.

### 11.4. Vendor code and third-party libraries

Third-party code is usually not directly modifiable by the team. If included in the analysis scope, it can inflate duplication metrics without reflecting the quality of team-owned code.

It can be excluded via explicit configuration, while ensuring internal source directories are not accidentally excluded.

## 12. Duplication in commits, PRs, and CI

Detecting duplication early helps developers address it while the change context is still fresh.

An integration flow typically includes:

1. A developer creates a commit or updates a PR.
2. CI checks out the exact commit and determines the source scope.
3. The scanner analyzes code according to the quality profile and duplication settings.
4. The tool searches for clones within the selected scope.
5. Results are linked to the project, branch, commit, or PR.
6. The dashboard displays duplicated blocks, locations, and New Code/overall metrics.
7. The quality gate checks duplication conditions if configured by the project.
8. Developers review semantics and decide to refactor, keep separate, or record an exception.
9. CI runs again after changes to verify.

~~~mermaid
flowchart TD
    A["Commit / PR"] --> B["Check out exact revision"]
    B --> C["Scanner selects source scope"]
    C --> D["Detect clones and compute metrics"]
    D --> E["Report locations and duplicate groups"]
    E --> F{"New duplication exceeds policy?"}
    F -->|No| G["Continue review"]
    F -->|Yes| H["Developer compares semantics"]
    H --> I{"Same responsibility and reason to change?"}
    I -->|Yes| J["Refactor into shared component"]
    I -->|No| K["Keep separate and record rationale if needed"]
    J --> L["Test and re-analyze"]
    K --> M["Review decision"]
    L --> N["Quality Gate / PR status"]
    M --> N
    G --> N
~~~

### 12.1. Distinguishing new duplication from legacy duplication

PR quality gates can focus on duplication in New Code. This helps prevent PRs from adding new copies without forcing every change to clean up the entire codebase.

The overall dashboard is still needed to track legacy duplication debt. Teams can prioritize clone groups located in frequently changing modules or critical business flows.

### 12.2. Ensuring the right revision and scope

Duplication reports must correspond to the exact commit under review. If the scanner analyzes the wrong branch, lacks SCM history, or uses an incorrect source path, results may not reflect the PR diff.

When metrics change unexpectedly, check:

- Commit SHA and branch metadata.
- Target branch and baseline.
- Source paths and exclusions.
- Scanner version.
- Supported file types.
- New Code and overall code scopes.

### 12.3. Quality gates do not replace design review

A gate can check duplication density or duplicated block count against thresholds. It cannot automatically determine whether an abstraction is architecturally appropriate. Reviewers must inspect the code segments, business meaning, ownership, and ability to change independently.

## 13. Causes of unexpected changes in duplication results

| Symptom | Possible cause | How to investigate |
|---|---|---|
| Duplication spikes after a minor change | Formatter rewrote many lines or noisy diff | Check diff, line endings, and commit formatting |
| Duplication suddenly drops to 0 | Source path excluded or scanner failed to analyze files | Check scope and list of analyzed files |
| Similar code is not reported | Block below threshold, unsupported language, or difference exceeds tolerance | Check tool limits and algorithm type |
| Warnings appear in auto-generated code | Generator creates multiple copies from template | Identify generation source and exclusion policy |
| Two different business segments flagged as clones | Name or literal normalization made structures appear identical | Compare semantics and key values |
| PR metric differs from branch dashboard | Different New Code baseline or branch scope | Compare baseline, commit, and scope |
| Duplication issue shifts location after refactor | Clone fingerprint or SCM history changed | Track old/new locations and re-analyze |

Do not immediately adjust thresholds or disable rules when seeing abnormal results. First determine whether the change came from code, configuration, scope, or tool version.

## 14. Checklist for reading and handling duplication warnings

When a tool reports a duplicated block, check:

- [ ] The finding belongs to the right project, branch, commit, and analysis run.
- [ ] Two or more reported locations have been opened and compared.
- [ ] You understand whether the tool uses token, line, or structural criteria.
- [ ] The duplicated block is large enough and meaningful for maintenance.
- [ ] Do the segments share the same business rule or only look similar in form?
- [ ] Are they likely to change together?
- [ ] Would extracting create coupling or an overly generic abstraction?
- [ ] Do existing tests protect the behavior of the involved locations?
- [ ] Are auto-generated code, vendor code, or boilerplate handled properly?
- [ ] New Code and overall duplication are clearly distinguished.
- [ ] Exclusions have a rationale and do not hide critical source code.
- [ ] After refactoring, tests and analysis have been re-run on the exact revision.

## Conclusion

Duplicated blocks are code regions that are identical or nearly identical according to the tool's criteria; they can be found using text, token, or syntactic structure comparison, as well as indexing and fingerprinting techniques. Clone types Type 1 through Type 3 are generally easier to detect than Type 4 clones, which share the same meaning but differ in implementation. Duplication metrics help identify where maintenance costs may rise, but they do not automatically decide which code segments should be merged. The team must inspect semantics, responsibilities, and reasons to change, refactor when a clear abstraction exists, keep independent business domains separate, and then re-run tests and analysis on the exact commit. By understanding scope, thresholds, and tool limitations, developers can use duplication as evidence to improve design rather than optimizing a single percentage.
