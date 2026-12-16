# Combining Combinatorial Testing with Risk Prioritization and Boundary Values

A feature often depends on multiple parameters: account type, data state, access channel, configuration, file type, quantity, or timing. Testing every possible combination causes test counts to skyrocket. Conversely, picking only a few convenient cases risks missing bugs that trigger when parameters interact.

Test design must coordinate three perspectives:

- **Combinatorial testing:** selecting representative combinations to cover interactions among parameters.
- **Risk-based prioritization:** focusing effort on combinations with high failure probability or severe impact.
- **Boundary Value Analysis (BVA):** probing near transition points between valid and invalid domains.

These three perspectives complement one another. Combinatorial coverage uncovers interaction defects; risk analysis decides which combinations run first or need deeper checking; BVA ensures critical limit points are tested deliberately. This lesson guides how to combine them into a suite that provides justified coverage while concentrating on scenarios critical to the product.

## 1. Why Combine All Three Techniques?

Suppose a file upload feature has parameters:

- Browser: Chrome or Firefox.
- Operating system: Windows or macOS.
- File size class: below limit, at limit, or exceeding limit.
- File type: PDF or PNG.

Testing all combinations produces:

2 × 2 × 3 × 2 = 24 combinations.

As parameter counts or values per parameter rise, full combinations grow by the product of value counts. With 8 parameters, each having 4 values, combinations already hit 4^8 = 65,536.

Not every combination carries equal importance. Some are rarely used; others sit right at capacity limits or involve browsers with defect history. Thus:

- Combinatorial testing produces a combination set with defined interaction coverage.
- Risk-based prioritization ranks and adds high-consequence combinations.
- BVA adds values just below, exactly at, and just above boundaries.

Using pairwise alone can miss bugs appearing only when three or more conditions combine. Selecting tests purely by risk can overlook non-obvious interactions. Testing only boundary values can miss bugs caused by configuration, environment, or data-type combinations.

## 2. Identifying Parameters and Value Domains

A parameter (*factor*) is an input element or condition that can vary and affect the behavior under test. A parameter value (*level*) is a specific choice or representative class.

Example:

| Parameter | Values |
|---|---|
| Browser | Chrome, Firefox |
| Operating system | Windows, macOS |
| File size class | Below limit, at limit, exceeding limit |
| File type | PDF, PNG |

When compiling parameter lists, consider:

- Direct user inputs.
- Saved data states or types.
- Configurations and feature flags.
- Roles, permissions, or customer segments.
- Environments, platforms, browsers, and versions.
- External services or integration modes.
- Time values, quotas, and resource conditions.

Do not force every technical field into the combination set. Select parameters capable of altering behavior, creating processing branches, or affecting risk. A field used solely for logging without behavioral impact does not need to become a factor.

### 2.1. Using Equivalence Classes to Select Levels

You do not need to list every possible value. Use equivalence partitioning to group values expected to behave identically, then pick a representative per class.

For example, maximum file size is 10 MiB:

| Level | Data class | Representative value |
|---|---|---|
| SIZE-BELOW | Smaller than limit | 9 MiB |
| SIZE-AT | Exact limit | 10 MiB |
| SIZE-ABOVE | Larger than limit | 10 MiB + 1 byte |

These three levels preserve essential distinctions around the boundary. Using only "small file" and "large file" can miss bugs at exactly 10 MiB.

### 2.2. Do Not Merge Values with Different Behaviors

A level must have consistent expected behavior for the target objective. For example:

- PDF and PNG files may require separate levels if the system uses different parsers or validation rules.
- Account statuses Active and Suspended must be two levels if upload permissions differ.
- Sizes below, at, and above the threshold must be separated when comparison conditions are under test.

If a class is too broad or hits distinct processing branches, split the levels before generating combinations.

## 3. Understanding Combinatorial Coverage Levels

Combinatorial testing offers multiple coverage levels. The chosen level dictates which interactions must appear in the suite.

### 3.1. Full Combination (Exhaustive Combination Coverage)

Full combination checks every combination of all parameters. This is the most thorough level for the defined levels, though cost escalates fast.

Consider full combination when:

- Parameter and level counts are small.
- Defect consequences are very high.
- Parameters interact tightly.
- The feature is core financial, security, or safety logic.
- It can be automated and executed reliably at acceptable cost.

### 3.2. Pairwise (All-Pairs Coverage)

Pairwise ensures every pair of levels of every pair of parameters appears at least once in the suite, within valid combinations.

For example, for Browser and Operating system, the suite must contain:

- Chrome + Windows.
- Chrome + macOS.
- Firefox + Windows.
- Firefox + macOS.

If File size class and File type are added, pairs involving those two parameters must also be covered. Pairwise does not require every four-parameter combination to appear.

Pairwise is frequently effective because many defects stem from two-factor interactions, such as browser with OS or file type with size.

### 3.3. t-Wise (Multi-Dimensional Interaction Coverage)

t-wise generalizes pairwise:

- 2-wise: all level pairs.
- 3-wise: all level combinations of every triple of parameters.
- 4-wise: all level combinations of every quadruple of parameters.

Higher levels generally need more tests. Never assume 2-wise is always sufficient. If evidence shows bugs surface only when multiple factors combine, increase coverage for the affected parameter group or add targeted tests.

### 3.4. Comparing Levels

| Coverage level | What is guaranteed | When to use |
|---|---|---|
| Full combination | Every combination of chosen levels | Few parameters, very high risk |
| Pairwise | Every level pair across parameters | Large configuration spaces, common two-way interactions |
| 3-wise | Every level triple | Risk or history of three-way interaction bugs |
| 4-wise or higher | Higher-dimensional interactions | Critical domains or concrete evidence requiring it |
| Targeted combinations | Combinations chosen by rules or risk | Supplementing baseline coverage |

A suite with pairwise coverage does not mean all behaviors are verified. Document the coverage level and combinations excluded by constraints.

## 4. Building Baseline Combinations Before Prioritization

To combine techniques systematically, start with a justified set of parameters and levels. Do not pick combinations intuitively and label them pairwise.

Basic workflow:

1. List parameters capable of influencing behavior.
2. Define levels for each parameter using equivalence classes, states, or configurations.
3. Mark constraints rendering certain combinations invalid.
4. Select coverage level: full, pairwise, 3-wise, or another target.
5. Generate or construct a combination set meeting that coverage level.
6. Re-verify that all required pairs or tuples appear.
7. Supplement mandatory business and risk-based combinations.

### Constraints Between Parameters

Some combinations cannot occur or are invalid under the model. Examples:

- SSO login mode does not use a local password.
- A file format is unsupported on a specific input channel.
- Suspended accounts cannot perform resource-creation actions.

When generating combinations, feed constraints into the model to avoid nonsensical cases. However, if the system can receive an invalid combination via API or integration, design dedicated negative tests verifying validation rejects it.

Never exclude a combination merely because setup is hard or data is not yet available. Each exclusion constraint must stem from requirements, contracts, or business models.

## 5. Incorporating Boundary Values into the Combinatorial Model

Boundary values are points near limits where behavior transitions from acceptance to rejection or changes processing tiers. For numeric, date/time, length, or capacity parameters, identify boundaries before generating combinations.

### 5.1. Using Levels to Represent Boundary Positions

For example, a file limit is 10 MiB, with byte as the smallest unit:

| Level | Value | Isolated size-rule outcome |
|---|---:|---|
| Below | 10 MiB - 1 byte | Accept |
| At | 10 MiB | Accept |
| Above | 10 MiB + 1 byte | Reject |

When fed into pairwise, File size has three levels. Each level combines with Browser, OS, and File type according to the chosen coverage level.

### 5.2. Never Replace Boundaries with a Mid-Domain Representative

If file size only has "small" and "large" levels, a pairwise suite may cover all level pairs yet still fail to check the exact threshold. Pairwise only guarantees declared levels are combined; it never invents boundary values on its own.

Therefore, before generating combinations, select sufficiently detailed levels:

- Representative inside valid class.
- Just below boundary.
- Exactly at boundary.
- Just above boundary.
- Other invalid classes if meaningful.

Not every boundary needs all points in every run cycle. Base decisions on risk and requirement objectives, while keeping critical boundaries in the mandatory suite.

### 5.3. Multi-Parameter Boundaries

When multiple parameters have boundaries, combinations can multiply sharply. A practical approach:

1. Test each boundary independently, keeping other parameters at stable values.
2. Include critical boundary levels in the combinatorial suite.
3. Create additional tests for high-risk boundary interactions.
4. Use 3-wise or higher when clear justification exists.

For instance, order quantity and inventory stock both have limits. Tests must check:

- Quantity right at the field limit.
- Quantity right at remaining stock.
- Cases where both limits sit close together.

Do not test each field only in isolation if the actual rule states quantity cannot exceed available_stock.

## 6. Prioritizing Combinations by Risk

After obtaining a baseline combination set, assess which combinations carry severe consequences if mishandled and which have high defect likelihood.

Risk can be evaluated across:

- **Impact:** consequence if a bug occurs, e.g., data loss, financial error, privilege bypass, or service outage.
- **Likelihood:** relative probability based on complexity, usage frequency, recent changes, and defect history.
- **Exposure:** number of users, transactions, or systems affected.
- **Detectability:** whether the defect is easily caught before causing harm.

A simple scoring method is:

Risk score = Impact × Likelihood

Each factor can be scored from 1 to 5. High scores rank relative order rather than exact statistical probability. Exposure and detectability can serve as adjustment factors or tie-breakers when two tests share the same score; if folded into the formula, consistently apply the risk model agreed upon by the team. If the organization has a formal risk model, use it.

Illustrative rating scale:

| Score | Impact | Likelihood |
|---:|---|---|
| 1 | Negligible consequence, easy recovery | Very rare or few signs of occurring |
| 2 | Minor impact on a narrow group | Low likelihood |
| 3 | Noticeable impact with workarounds | Possible |
| 4 | Major impact on workflow or many users | High likelihood |
| 5 | Data loss, financial error, privilege bypass, or severe outage | Very likely or recurring history |

Teams can set High, Medium, and Low thresholds per risk governance procedures. Never treat an illustrative score threshold as a mandatory standard for every project.

### 6.1. Signals Raising Priority

- Parameter changed recently in the current release.
- Area with frequent past defects.
- Data or operation affecting money, permissions, security, or integrity.
- Combination sitting at a boundary between two services.
- Scenario used frequently or affecting many users.
- Bug hard to spot via standard monitoring.
- Behavior capable of creating irreversible data or duplicate transactions.

### 6.2. Prioritize by Combination, Not Only by Individual Parameter

A parameter may carry medium risk alone yet high risk when combined with another factor.

Examples:

- File size at limit carries risk due to byte and storage handling.
- Older browsers carry risk for uploads or memory handling.
- PNG files may take a different image-decoding branch than PDFs.
- Combining Firefox + macOS + exact-limit file may deserve priority if recent changes touched that browser path.

Thus, risk assessment must examine parameters, parameter pairs, and justified multi-dimensional combinations.

## 7. End-to-End Example: Combining Upload Configuration with File Limits

Suppose confirmed requirements state:

- System supports PDF and PNG uploads.
- Maximum size is 10 MiB, inclusive of exactly 10 MiB.
- In this example, 1 MiB = 1,048,576 bytes, so the 10 MiB limit equals 10,485,760 bytes.
- Oversized files must be rejected without partial storage.
- Supported on Chrome and Firefox, running on Windows and macOS.

This is an illustrative example. If the product adds browsers, operating systems, formats, or other limits, update parameters and levels.

### 7.1. Defining Parameters and Levels

| Parameter code | Parameter | Level 0 | Level 1 | Level 2 |
|---|---|---|---|---|
| A | Browser | Chrome | Firefox | — |
| B | OS | Windows | macOS | — |
| C | File size | 10 MiB - 1 byte | 10 MiB | 10 MiB + 1 byte |
| D | File type | PDF | PNG | — |

Full combinations equal 2 × 2 × 3 × 2 = 24.

### 7.2. Illustrative Six-Test Pairwise Suite

The following table covers every level pair across the four parameters A, B, C, and D:

| Test | Browser | OS | File size | File type |
|---|---|---|---:|---|
| P1 | Chrome | Windows | 10 MiB - 1 byte | PDF |
| P2 | Firefox | macOS | 10 MiB - 1 byte | PNG |
| P3 | Chrome | macOS | 10 MiB | PNG |
| P4 | Firefox | Windows | 10 MiB | PDF |
| P5 | Firefox | Windows | 10 MiB + 1 byte | PNG |
| P6 | Chrome | macOS | 10 MiB + 1 byte | PDF |

Checking coverage:

- Browser × OS: includes Chrome/Windows, Chrome/macOS, Firefox/Windows, and Firefox/macOS.
- Browser × File type: includes Chrome/PDF, Chrome/PNG, Firefox/PDF, and Firefox/PNG.
- OS × File type: includes Windows/PDF, Windows/PNG, macOS/PDF, and macOS/PNG.
- File size × Browser: each size level appears with both browsers.
- File size × OS: each size level appears with both operating systems.
- File size × File type: each size level appears with both PDF and PNG.

Under the levels and independence assumptions in this example, six tests cover all level pairs. Pairwise reduces cases from 24 to 6, yet does not cover all four-parameter combinations.

### 7.3. Attaching Expected Results to Each Boundary Level

| File size | Expected result |
|---|---|
| 10 MiB - 1 byte | Upload succeeds; stored size matches input byte count |
| 10 MiB | Upload succeeds; system accepts exact limit |
| 10 MiB + 1 byte | Reject; no partial file saved; no quota consumed as a successful upload |

Each test in the pairwise table should also verify:

- File type is recognized accurately.
- Uploaded content is unaltered outside published rules.
- File associates with the right account or record.
- On rejection, no orphan file or dangling upload state remains.
- Outcomes remain consistent across UI, API, and storage if those layers are in scope.

### 7.4. Ordering Execution by Risk

Illustrative relative risk assessment:

| Test | Focal combination | Impact | Likelihood | Score | Priority |
|---|---|---:|---:|---:|---|
| P3 | Chrome, macOS, at limit, PNG | 5 | 4 | 20 | High |
| P4 | Firefox, Windows, at limit, PDF | 5 | 4 | 20 | High |
| P5 | Firefox, Windows, exceeding limit, PNG | 5 | 3 | 15 | High |
| P6 | Chrome, macOS, exceeding limit, PDF | 5 | 3 | 15 | High |
| P1 | Chrome, Windows, below limit, PDF | 3 | 2 | 6 | Lower |
| P2 | Firefox, macOS, below limit, PNG | 3 | 2 | 6 | Lower |

Scores above illustrate ranking only. Teams must adjust for defect history, usage frequency, release changes, and real consequences.

At-limit and over-limit tests run early because defects could reject valid files or store oversized ones. Remaining tests still run to complete pairwise coverage.

## 8. Supplementing High-Risk Combinations Outside the Pairwise Set

A pairwise suite may omit a three- or four-dimensional combination the team knows is critical. In the upload example, suppose a recent change touched PNG handling on Firefox running macOS right at the limit. If the pairwise set lacks that exact combination, add a targeted test.

An additional test might be:

| Attribute | Value |
|---|---|
| Test ID | TC-UPLOAD-RISK-001 |
| Objective | Verify PNG handling branch at exact limit on Firefox/macOS |
| Browser / OS | Firefox / macOS |
| File type | PNG |
| File size | Exactly 10 MiB |
| Preconditions | Account permitted to upload; sufficient quota; endpoint ready |
| Action | Upload a PNG file sized exactly 10 MiB |
| Expected result | Upload succeeds; file stored completely; byte count accurate; no decoding errors |
| Evidence | Request, response, file metadata, and content checksum |

This test partially overlaps P3 in combination, yet adds deeper risk-driven checks such as checksums and image-processing paths. A test overlapping a combination is not redundant if it verifies a different oracle or impact.

### When to Add 3-Wise or 4-Wise?

- Previous bugs surfaced only when three parameters combined.
- A major change simultaneously impacts multiple factors.
- Parameters share resources or configuration.
- Behavior depends on ordering or intermediate state.
- Residual risk remains high after pairwise.

There is no need to raise the whole suite to 3-wise if risk centers on a small group. Keep pairwise as the baseline and add 3-wise for the relevant parameter group.

## 9. Combining Isolated Boundary Tests and Combinatorial Boundary Tests

When a boundary parameter exists, two distinct questions arise:

1. Is the boundary rule itself right?
2. Does the boundary rule remain right when combined with other parameters?

Example verifying file size:

- Isolated test: upload a file of exactly 10 MiB on one baseline configuration to verify the limit.
- Combinatorial test: upload a file of exactly 10 MiB across browsers, OSes, and file types per pairwise.
- Risk test: check a specific combination involving parser or storage-path changes.

Isolated tests aid diagnosing limit bugs. Combinatorial tests uncover interactions between limits and environments. Risk tests scrutinize branches with severe consequences.

### A Boundary May Require Multiple Tests by Data Type

For a 10 MiB file, adjacent values must be computed in bytes. For a 40-character string, clarify whether bytes, code points, or graphemes are counted. For timestamps, use the precision supported by the contract. One universal step increment cannot fit every parameter type.

## 10. Structuring Suites with a Multi-Layered Strategy

A practical strategy can have four layers:

| Layer | Content | Objective |
|---|---|---|
| Layer 1: Core | Main business flows with typical data | Verify basic functionality |
| Layer 2: Boundaries | Values just below, at, and just above key boundaries | Catch comparison, limit, and rounding bugs |
| Layer 3: Combinatorial | Pairwise or t-wise across influencing parameters | Catch interaction bugs |
| Layer 4: Risk-focused | Combinations with high impact, defect history, or recent changes | Focus on major risks |

Layers can share tests. For example, one pairwise test can simultaneously hit an exact boundary and sit in the high-risk group. Attach multiple coverage tags to one test rather than duplicating tests just to represent multiple goals.

### Avoid Duplicates Adding No Evidence

Two tests with identical data, environment, actions, and expected results usually add no coverage. If keeping both, state clear differences such as:

- Different oracle or observation layer.
- Different data entry path.
- Different initial state.
- Different risk objective.
- Different data creation or storage mechanism.

## 11. Setting Coverage Levels Matched to Risk

Never choose pairwise solely because it is popular. Consider:

- Number of parameters and levels.
- Valid combinations remaining after constraints.
- Usage frequency of each combination.
- Degree of independence among parameters.
- Defect history and current changes.
- Automation level and execution time.
- Consequence if an interaction is missed.

Selection guide:

| Situation | Suitable strategy |
|---|---|
| 2–3 parameters, few levels | Full combination may be feasible |
| Many independent configurations, bugs typically two-way | Pairwise as baseline |
| Evidence of three-way bugs | 3-wise for relevant group |
| Critical financial or access-permission features | Pairwise or t-wise plus mandatory risk-based tests |
| Multiple numeric or time boundaries | Isolated BVA plus critical boundary combinations |
| Many invalid combinations | Apply constraints and build separate negative tests |

When historical data is unavailable, start with qualitative assessments from business, development, operations, and security teams. Update priorities as new defects or telemetry emerge.

## 12. Controlling Constraints and Infeasible Combinations

In combinatorial testing, constraints define combinations that are invalid under the model. They trim test counts and avoid generating meaningless tests. Constraints must originate from business rules, data contracts, or confirmed technical conditions.

Examples:

- File type PDF can be uploaded only via certain channels.
- An account type lacks permission to use the feature.
- SSO authentication mode has no local password.

When excluding a combination:

1. Record the source constraint explicitly.
2. Determine whether the combination is unrepresentable or submittable yet prohibited.
3. If the API can receive the bad combination, build a negative test verifying rejection.
4. Exclude infeasible combinations from the valid pairwise set.
5. Verify the test generator enforced constraints accurately.

Never mark a combination infeasible simply because it is rare or hard to prepare. A rare combination that can occur in production can still pose high risk.

## 13. Choosing Execution Order by Risk and Dependencies

Risk prioritization guides which tests run early. However, execution order also depends on data, setup, and environment dependencies.

A sensible execution sequence:

1. Run smoke tests and verify environment readiness.
2. Run severe-risk tests with low defect-detection cost.
3. Run critical boundary tests and recently changed combinations.
4. Run remaining tests to finish pairwise or t-wise coverage.
5. Run extended or full-combination tests if scope and time permit.

If a test relies on data created by another test, consider independent fixtures or explicitly model dependencies. Never sort tests solely by risk score while breaking required state ordering.

### Priority Does Not Mean Dropping Tests

Low ranking does not automatically justify skipping a test. Scope reductions must follow release criteria, schedule, risk tolerance, and authorized decisions. Reports should state:

- Completed coverage level.
- Which tests remain unrun.
- Which risks remain open.
- Rationale and risk acceptor, if governed by process.

## 14. Writing Traceable Test Cases for Combinations and Boundaries

Each test should link to:

- Requirement or business rule.
- Factors and levels used.
- Combinations or level pairs covered by the test.
- Boundary ID if applicable.
- Risk ID and priority.
- Expected result and oracle.
- Test run, environment, and evidence.

Example traceability table:

| Test ID | Factor combination | Boundary ID | Risk ID | Requirement |
|---|---|---|---|---|
| P1 | Chrome / Windows / Below / PDF | BND-UPLOAD-MAX-BELOW | RISK-UPLOAD-01 | REQ-UPLOAD-01 |
| P3 | Chrome / macOS / At / PNG | BND-UPLOAD-MAX-AT | RISK-UPLOAD-01 | REQ-UPLOAD-01 |
| P5 | Firefox / Windows / Above / PNG | BND-UPLOAD-MAX-ABOVE | RISK-UPLOAD-02 | REQ-UPLOAD-01 |
| TC-UPLOAD-RISK-001 | Firefox / macOS / At / PNG | BND-UPLOAD-MAX-AT | RISK-UPLOAD-03 | REQ-UPLOAD-01 |

If a test covers multiple pairs, list covered pairs in a coverage field or let a management tool generate reports. What matters is proving coverage rather than slapping on a "pairwise" label.

## 15. Detailed Test Case Example for Over-Limit Input

| Attribute | Value |
|---|---|
| Test case ID | TC-UPLOAD-BOUNDARY-ABOVE-001 |
| Title | System rejects file one byte larger than the limit |
| Requirement | REQ-UPLOAD-01 |
| Boundary ID | BND-UPLOAD-MAX |
| Risk ID | RISK-UPLOAD-02 |
| Technique | BVA + combinatorial + risk-based |
| Factor levels | Firefox, Windows, PNG, 10 MiB + 1 byte |
| Preconditions | Account permitted to upload; sufficient quota; storage service active |
| Data | PNG file sized exactly 10 MiB + 1 byte |
| Step 1 | Open upload feature on Firefox/Windows |
| Step 2 | Select the prepared PNG file |
| Step 3 | Submit upload request |
| Step 3 result | System rejects per published size limit |
| Final outcome | No partial file stored; no successful upload record created; quota not deducted as a successful upload |
| Evidence | Request/response, byte size, metadata query, and quota status |
| Cleanup | Delete temporary test data if any |

This test targets over-boundary input within a risk-selected combination. When it fails, collected evidence separates size-limit bugs from browser or storage bugs.

## 16. Common Limitations and Mistakes

- **Believing pairwise covers every defect:** three-way or multi-way bugs can still slip through.
- **Omitting boundaries from levels:** pairwise combines only declared values; it never creates threshold-adjacent values itself.
- **Picking overly broad levels:** equivalence classes contain distinct processing branches.
- **Omitting constraints:** generates impossible or nonsensical combinations.
- **Arbitrarily excluding rare combinations:** misses high-consequence scenarios.
- **Scoring risk by gut feel only:** lacks impact, likelihood, or justification.
- **Prioritizing only new features:** overlooks older paths carrying regression risk.
- **Using risk scores to delete tests:** turns ranking into scope cuts without documenting residual risk.
- **Skipping coverage verification:** calling a suite pairwise without confirming all level pairs.
- **Omitting expected results:** knowing which combination ran without knowing what state or impact should result.
- **Creating duplicate tests:** adding identical combinations without new oracles or evidence.
- **Failing to update when requirements change:** factors, levels, constraints, and risk scores drift from the product.

## 17. Strategy Review Checklist

| Category | Question |
|---|---|
| Scope | Have parameters affecting behavior been identified? |
| Levels | Do levels accurately represent equivalence classes and processing branches? |
| Boundaries | Are key below, at, and above boundaries included? |
| Precision | Do adjacent steps match the smallest data unit? |
| Constraints | Are infeasible combinations justified and documented? |
| Coverage | Is full, pairwise, or t-way level clearly stated? |
| Verification | Have all required level pairs or tuples appeared? |
| Risk | Have impact, likelihood, exposure, and defect history been weighed? |
| Additions | Do high-risk combinations outside the baseline have dedicated tests? |
| Expected results | Does each combination have verifiable outcomes and oracles? |
| Run order | Are high-priority tests and setup dependencies ordered appropriately? |
| Traceability | Are tests linked to requirements, factors, boundaries, and risk IDs? |
| Reporting | Are unrun tests and residual risks disclosed? |

## 18. Practical Workflow

When building a test suite combining combinatorial design, risk prioritization, and boundary values, follow:

1. Define behaviors, requirements, and risks to verify.
2. List parameters capable of changing outcomes.
3. Use equivalence partitioning to define meaningful levels.
4. Identify boundaries and add levels just below, at, and just above critical limits.
5. Record constraints and remove invalid combinations from the valid model; create negative tests if the system can receive them.
6. Estimate full combination counts to understand cost.
7. Choose full, pairwise, 3-wise, or suitable strength per risk and evidence.
8. Generate the baseline combination set and verify actual coverage.
9. Assess impact and likelihood of key areas or combinations.
10. Add boundary tests and multi-dimensional tests for high risks uncovered by the baseline.
11. Order execution by risk, dependencies, and data setup capability.
12. Record expected results, oracles, traceability, and residual risks.
13. Update factors, levels, constraints, and priorities when product or defect history changes.

An effective test suite does more than cut combination counts. It must explain which interaction levels were covered, which boundaries were tested, and why certain scenarios were prioritized. Pairwise or t-wise provides a systematic baseline; BVA preserves critical transition points; risk analysis focuses effort where failures carry major consequences. Combining all three produces a suite that is explainable, traceable, and aligned to product risk.
