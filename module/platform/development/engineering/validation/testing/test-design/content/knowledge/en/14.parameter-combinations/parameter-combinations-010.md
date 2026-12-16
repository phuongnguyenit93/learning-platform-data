# Designing Configuration, Platform, or Access-Permission Matrices

A feature can operate across many configurations, platforms, or permission contexts. For example, an application runs on multiple operating systems and browsers; an API supports multiple authentication versions; a resource can be accessed by multiple roles with varying permissions. Each factor has multiple values, and combinations among them can alter behavior.

Testing every combination can cause test counts to surge rapidly. Picking only a few familiar configurations risks missing bugs that surface when two or more factors interact. Parameter matrix design helps select targeted combinations, measure coverage, and prioritize high-risk pairings.

This lesson explains how to identify factors and values, construct full or reduced matrices, apply pairwise and t-wise, handle constraints, design platform and access-permission matrices, and maintain traceability from requirements to each execution run.

After this lesson, learners will be able to:

- Identify factors, levels, configurations, and observable outcomes.
- Calculate exhaustive combination counts and recognize when reduction is warranted.
- Choose pairwise, t-wise, or exhaustive testing based on risk.
- Build platform, version, configuration, and access-permission matrices.
- Model invalid or constrained combinations.
- Measure coverage, record results, and trace combinations back to requirements.

## 1. What Is a Parameter Combination Matrix?

A parameter combination matrix lists combinations of values across multiple input factors or environmental conditions. Each row represents one configuration to test; each column represents one factor.

For example, a web application may depend on:

- Operating system: Windows, macOS.
- Browser: Chrome, Firefox.
- Role: Viewer, Editor.
- MFA: off, on.

A row such as `Windows + Chrome + Editor + MFA on` is a configuration combination. Running a test on that combination must define expected behavior: the app launches, the user logs in, and Editor permissions are enforced properly.

### 1.1. Fundamental Concepts

| Concept | Meaning | Example |
|---|---|---|
| Factor | A variable dimension capable of altering behavior | Operating system |
| Level | A specific value of a factor | Windows, macOS |
| Combination | A choice of one value for each factor | Windows + Chrome + Viewer + MFA off |
| Constraint | Rule excluding or limiting combinations | Admin requires MFA enabled |
| Expected result | Behavior observable under that combination | Login succeeds, permissions accurate |
| Coverage | Extent to which factors, pairs, or combinations were tested | Every value pair between two factors appears at least once |

Not every factor is a user-entered parameter. Operating system, browser version, server config, feature flags, role, and MFA state are also factors eligible for the matrix.

### 1.2. When Should You Use a Matrix?

A matrix is useful when:

- The product supports multiple operating systems, browsers, devices, or versions.
- A feature has multiple configurations, feature flags, or integration providers.
- Behavior depends on role, permission, resource type, ownership, or authentication state.
- Multiple business options combine, such as customer type, payment method, and region.
- You need proof that a set of configurations was verified prior to release.

If there is only one simple condition with a few values, a decision table or equivalence partition may suffice. Combination matrices shine when multiple factors can interact.

## 2. Identifying Factors and Levels

Matrix quality depends on selecting the right factors. Omitting an essential factor prevents even pairwise algorithms from delivering coverage for it.

### 2.1. Finding Factors from Requirements and Architecture

Inspect the following sources:

- Product requirements and acceptance criteria.
- Supported platform matrices.
- API contracts and protocol versions.
- Deployment configurations and feature flags.
- Authentication mechanisms, roles, and permissions.
- Data or states capable of altering behavior.
- Defect history and integrations with prior issues.

Ask: "If this factor's value changes, can behavior, compatibility, or expected results change?" If yes, that factor likely belongs in the matrix.

### 2.2. Selecting the Appropriate Granularity

Do not create an overly broad factor if internal values behave differently. For instance, `Browser=Chromium-based` can merge Chrome and Edge only if they truly share the same code path and support tier. If the product has custom integrations or distinct defect history, separate them.

Conversely, avoid splitting factors that create no behavioral difference. Every extra factor multiplies combinations and maintenance effort. Record justifications when merging or splitting.

### 2.3. Levels Must Be Representative and Testable

For a factor with many versions, you do not need to list every version if support policy permits equivalence grouping. You can pick:

- Minimum supported version.
- Latest supported version.
- Version with major changes or defect history.
- One representative version per platform family.

Selections must align with actual support policy. Do not include end-of-life versions in a release matrix as if compatibility were still promised, unless the goal is verifying rejection behavior or migration paths.

### 2.4. Factor Definition Template

| Factor ID | Factor | Values | Source/rationale | Notes |
|---|---|---|---|---|
| F-OS | Operating System | Windows, macOS | Supported platform matrix | Specify exact version in run environment |
| F-BROWSER | Browser | Chrome, Firefox | Web compatibility requirement | Record browser version |
| F-ROLE | Role | Viewer, Editor | Authorization matrix | Use isolated test accounts |
| F-MFA | MFA | Off, On | Authentication configuration | When on, use an account able to complete MFA step |

Every factor requires a name, level list, confirmation source, and environment setup instructions. Avoid vague labels like `Config A`, `Mode 1`, or `Type B` without explanation.

## 3. Exhaustive Testing (Full Factorial)

Full factorial creates one test for every possible combination of factors. If the first factor has (L_1) levels, the second has (L_2) levels, and so on, the combination count is:

\[
N = \prod_{i=1}^{k} L_i
\]

Where `k` is the factor count and `L_i` is the level count of the `i`-th factor.

For example, 4 binary factors have:

\[
2 \times 2 \times 2 \times 2 = 16
\]

If there are 5 factors with 3, 3, 2, 2, and 4 levels respectively, the combination count is:

\[
3 \times 3 \times 2 \times 2 \times 4 = 144
\]

Counts grow multiplicatively, not additively. That is why matrices must be designed purposefully.

### 3.1. When Is Full Factorial Appropriate?

- Factor and level counts are small, with low execution cost.
- All combinations are meaningful and supported.
- Interaction bug consequences are severe, such as financial permissions or sensitive data.
- Exhaustive verification of all combinations must be proven.
- Combinations carry complex dependencies poorly covered by reduction methods.

Full factorial is also practical at unit-test or pure-model levels, where each combination runs fast without spinning up real environments.

### 3.2. When Is Full Factorial Impractical?

If an app supports 6 browsers, 5 operating systems, 4 account types, 3 authentication methods, and 4 regions, the full product runs into thousands of combinations. Provisioning and executing all on real devices consumes excessive time, cost, and maintenance effort.

In that case, apply pairwise or t-wise to cover lower-order interactions, then supplement high-risk combinations via targeted tests.

## 4. Pairwise: Covering All Value Pairs

Pairwise testing selects a small set of combinations such that for every pair of factors, every valid level pair between them appears at least once.

For instance, with factors `OS`, `Browser`, `Role`, and `MFA`, pairwise guarantees:

- Every OS–Browser pair needing testing appears.
- Every OS–Role pair needing testing appears.
- Every OS–MFA pair needing testing appears.
- Likewise for Browser–Role, Browser–MFA, and Role–MFA.

Pairwise rests on the pragmatic hypothesis that many configuration bugs stem from two-factor interactions. It is a test-reduction method, not proof that every bug is caught.

### 4.1. Illustrative 4-Binary-Factor Matrix

Suppose all four factors have two values and every combination is supported:

- OS: Windows (W), macOS (M).
- Browser: Chrome (C), Firefox (F).
- Role: Viewer (V), Editor (E).
- MFA: Off (0), On (1).

Full factorial needs 16 combinations. The following pairwise matrix uses 8 combinations:

| Test | OS | Browser | Role | MFA |
|---|---|---|---|---|
| CFG-01 | Windows | Chrome | Viewer | Off |
| CFG-02 | Windows | Chrome | Editor | On |
| CFG-03 | Windows | Firefox | Viewer | On |
| CFG-04 | Windows | Firefox | Editor | Off |
| CFG-05 | macOS | Chrome | Viewer | On |
| CFG-06 | macOS | Chrome | Editor | Off |
| CFG-07 | macOS | Firefox | Viewer | Off |
| CFG-08 | macOS | Firefox | Editor | On |

With this matrix, every level pair between any two factors appears. For instance, Windows pairs with both Chrome and Firefox; Viewer pairs with MFA Off and On; Editor also pairs with both MFA states.

*This matrix is a pairwise example for four unconstrained binary factors. If a product has constraints or different levels, generate and verify the matrix against the actual model.*

### 4.2. Expected Results Must Be Defined Per Factor

The matrix alone specifies which configuration runs. It does not automatically state expected results. In this example, suppose:

- Every OS–Browser pair in the matrix is supported and renders properly.
- Viewer logs in, views data, yet cannot edit.
- Editor logs in, views, and edits data.
- MFA Off requires no second verification step at login.
- MFA On requires completing the second verification step at login.

Each run must verify both platform compatibility and permission behavior. Writing only "app opens" leaves access permissions untested.

### 4.3. Pairwise Does Not Guarantee Three- or Four-Way Interactions

A defect may appear only when Windows, Firefox, Editor, and MFA On occur simultaneously. Pairwise guarantees each value pair appears, yet does not guarantee every four-way combination appears.

Therefore, supplement specific combinations if:

- Defect history shows bugs appearing only in a multi-factor configuration.
- A security flow depends simultaneously on role, MFA, and resource type.
- A feature flag interacts with a specific platform or version.
- A major change elevates risk for a group of combinations.

## 5. t-Wise: Covering Combinations of t Factors or More

t-wise testing extends the pairwise idea. `t=2` is pairwise; `t=3` is three-wise; `t=4` is four-wise. The goal is that every valid level combination of every group of `t` factors appears at least once.

| Technique | What is covered | When to consider |
|---|---|---|
| 1-wise | Each level of every factor appears | Basic checks, representative values |
| Pairwise (2-wise) | Every level pair between two factors | Many configurations, two-way interaction risk |
| 3-wise | Every level triple across three factors | Defects potentially depending on three simultaneous conditions |
| 4-wise | Every level quadruple | Flows with many linked conditions and high risk |
| Full factorial | All combinations | Small space or mandatory exhaustive coverage |

Increasing `t` typically increases combination counts. High `t` need not apply to all factors. You can apply pairwise broadly across the overall matrix and three-wise to factor groups directly tied to a critical feature.

### 5.1. Selecting Coverage Order by Risk

Examples:

- OS–Browser: pairwise may suit general compatibility checks.
- Role–Action–Resource sensitivity: requires three-way coverage or decision tables because permissions depend simultaneously on all three.
- MFA–Role–Region–Identity provider: consider three-wise or dedicated tests for sensitive authentication flows.
- A combination that previously caused data loss: test that exact combination directly despite already having pairwise.

t-wise does not replace business analysis. A rare combination with severe consequences still warrants dedicated testing.

## 6. Constraints Between Factors

In practice, not every combination is valid or deployable.

Examples:

- A browser is unsupported on a specific operating system.
- Production environments disallow enabling debug mode.
- Administrator role requires MFA enabled.
- An authentication method is available only in one region.
- An API version does not support a new feature.

These rules are called constraints. When generating a matrix, incorporate constraints into the model to avoid producing unrunnable or meaningless combinations.

### 6.1. Classifying Constraints

| Type | Example | Handling |
|---|---|---|
| Unsupported combination | Safari on a platform outside the support matrix | Exclude from required compatibility configs or verify unsupported notice if needed |
| Mandatory condition | Admin must have MFA enabled | Permit only Admin + MFA On combinations |
| Exclusion condition | Production cannot enable debug | Forbid Production + Debug On combinations |
| Version dependency | Feature X exists starting in API v2 | Allow X enabled only with API v2 |
| Data condition | A permission applies only to resources owned by the organization | Set up matching data prior to running |

### 6.2. Do Not Confuse Invalid Combinations with Bugs Needing Testing

There are two distinct objectives:

1. **Valid configuration testing:** run only permitted combinations and verify behavior.
2. **Configuration validation testing:** intentionally supply a prohibited combination to verify the system rejects it, explains properly, and refuses to launch the invalid config.

For instance, Admin + MFA Off may not be a valid deployment configuration. Still, the configuration admin API needs a test verifying it rejects creating that configuration. Do not silently drop invalid cases if the goal is verifying the configuration validator.

### 6.3. Pairwise Under Constraints

Constraints can prevent certain level pairs from appearing. For example, if Admin requires MFA On, `Role=Admin + MFA=Off` is not a valid pair and sits outside the valid coverage denominator.

When using a matrix generator with constraints:

- State constraints via verifiable expressions or rules.
- Verify no row violates constraints.
- Verify all valid pairs are covered.
- Document pairs that cannot appear and why.
- Never report 100% pairwise if the tool merely built a matrix without checking coverage.

## 7. Designing Platform and Configuration Matrices

Platform matrices typically combine operating systems, browsers, devices, versions, resolutions, or deployment environments. The aim is verifying the product operates within its committed support envelope.

### 7.1. Selecting Factors for Platform Matrices

Example factors:

| Factor | Example levels | Details to specify |
|---|---|---|
| Operating System | Windows, macOS, Linux, iOS, Android | Version and CPU architecture |
| Browser | Chrome, Firefox, Safari, Edge | Supported version and engine |
| Device | Desktop, tablet, phone | Screen size, touch, memory |
| Locale | vi-VN, en-US, ja-JP | Date, number, currency formatting, and language |
| Network | Stable Wi-Fi, slow network, offline | Bandwidth, latency, and recovery |
| Feature flag | On, Off | User scope and rollout configuration |
| API version | v1, v2 | Compatibility and per-version behavior |

Do not merge device with operating system if the objective requires distinguishing touch behavior, memory, or screen dimensions. Nor treat locale as language alone; it can affect date, decimal, and currency formatting.

### 7.2. Prioritized Platform Matrices

A practical approach groups configurations into tiers:

- **Mandatory:** combinations representing popular, committed supported platforms.
- **Support boundaries:** minimum version, latest version, or configurations with major differences.
- **High risk:** combinations with defect history or impacting critical flows.
- **Pairwise supplements:** remaining combinations selected to cover factor pairs.

Mandatory and high-risk groups must be retained even if a pairwise algorithm does not select them.

### 7.3. Expected Results in Platform Matrices

Not every combination simply has a "Pass" outcome. Define concrete observable criteria:

- Application loads and renders accurately.
- Navigation, forms, and core actions work.
- Data is not corrupted by locale or encoding.
- No severe console or UI errors within scope.
- Supported features work properly; unsupported features are hidden or clearly reported per contract.
- Behavior under slow or dropped networks aligns with retry and recovery policies.

Record results per combination, version, and environment so defects are reproducible.

## 8. Designing Access-Permission Matrices

Permission testing must weigh multiple factors simultaneously: role, action, resource type, ownership relationship, resource state, sensitivity level, and additional authentication state.

### 8.1. Identifying Permission Factors

Example document-management app:

| Factor | Levels | Question to verify |
|---|---|---|
| Role | Admin, Editor, Viewer | Which role does the user hold? |
| Action | Read, Update, Delete | Which action is requested? |
| Resource sensitivity | Standard, Restricted | Does the resource require extra protection? |
| MFA | Verified, Not verified | Is the second verification step complete? |
| Ownership | Own, Other team | Whose scope owns the resource? |
| Resource state | Draft, Published, Archived | Does current state allow the action? |

You do not need to put every factor into a single matrix. Split into related matrices for baseline permissions, ownership permissions, resource states, and step-up authentication.

### 8.2. Baseline Permission Table

Suppose baseline policy is:

| Role | Read | Update | Delete |
|---|---|---|---|
| Admin | Allow | Allow | Allow |
| Editor | Allow | Allow | Deny |
| Viewer | Allow | Deny | Deny |

This table is a decision table for two factors: Role and Action. It sets expected results before introducing other factors.

### 8.3. Adding Sensitive Resource and MFA Conditions

Suppose an extra rule states: `Restricted` resources require verified MFA; if MFA is unverified, all actions are denied. When MFA is verified or the resource is `Standard`, permissions follow the role table.

To avoid ambiguity, precedence order is:

1. If resource is Restricted and MFA is Not verified, deny stating MFA is required.
2. If MFA passes, check Role–Action against the baseline permission table.
3. If the role lacks permission, deny for insufficient role permission.

### 8.4. Targeted Combinations to Verify

| Test | Role | Action | Resource | MFA | Expected result |
|---|---|---|---|---|---|
| ACL-01 | Admin | Read | Standard | Not verified | Allow per baseline permissions |
| ACL-02 | Editor | Update | Standard | Not verified | Allow |
| ACL-03 | Viewer | Update | Standard | Verified | Deny due to insufficient role permission |
| ACL-04 | Editor | Update | Restricted | Not verified | Deny, require MFA |
| ACL-05 | Editor | Update | Restricted | Verified | Allow |
| ACL-06 | Viewer | Read | Restricted | Verified | Allow |
| ACL-07 | Viewer | Delete | Restricted | Verified | Deny due to insufficient role permission |
| ACL-08 | Admin | Delete | Restricted | Not verified | Deny, require MFA even for Admin |

Cases ACL-04 and ACL-08 verify MFA takes precedence before role permissions. ACL-05 and ACL-07 verify that after passing MFA, role permissions still apply. These are critical interaction combinations to preserve even when the overall matrix is reduced.

### 8.5. Verifying Negative Permissions and Non-Leakage of Data

When denying permission, verify:

- Forbidden resource content is neither read nor returned.
- Data is neither updated nor deleted.
- Success events are not emitted.
- Responses do not leak sensitive data or confirm resource existence when policy forbids it.
- Permissions are denied at the server-side API, not merely by hiding UI buttons.

A permission matrix checking HTTP status alone is insufficient. Verify actual data and side effects.

## 9. Combining Full Factorial, Pairwise, and Risk-Based Testing

You do not need a single technique across the whole system. Combine approaches:

1. Use full factorial for small yet sensitive factor groups.
2. Use pairwise for broad platform matrices.
3. Use three-wise for interactions with multiple linked conditions.
4. Add direct tests for combinations that previously caused defects or carry severe impact.
5. Keep a small smoke suite running on every build.

Examples:

- OS–Browser–Device–Locale matrix: pairwise for general compatibility.
- Role–Action–Resource sensitivity–MFA: permission table plus three-way tests for Restricted flows.
- Payment provider–Currency–Region: full factorial if small, or risk-based tests if providers are numerous.
- Feature flag–API version–Data schema: test supported transition and backward-compatibility combinations.

### 9.1. Prioritizing by Risk

Score each combination by:

- Impact if a bug occurs.
- Likelihood of bugs due to changes or defect history.
- Usage frequency of the configuration.
- Interaction complexity.
- Detectability by other tests.

Give high priority to combinations affecting security, permissions, transactions, critical data, or app launchability. Never discard uncommon combinations if failure consequences are severe.

## 10. Building a Matrix Step by Step

### Step 1: Define the Test Objective

State whether the matrix verifies platform compatibility, deployment configuration, access permissions, or integration behavior. A matrix can serve multiple goals, yet each test must clearly state what it checks.

### Step 2: List Factors and Levels

Record names, values, sources, versions, and setup steps. Each level must be concrete enough to provision the environment.

### Step 3: Define Constraints

List prohibited combinations, dependencies, and mandatory conditions. Separate business constraints from technical limitations and note confirming owners.

### Step 4: Calculate Full-Factorial Counts

Multiply level counts to gauge scale. With constraints, compute over the valid combination set rather than the raw product; generator tools can enumerate feasible sets.

### Step 5: Select Coverage Level

Pick full factorial, pairwise, t-wise, or a hybrid based on risk, cost, and interaction defect evidence.

### Step 6: Retain Mandatory Combinations

Add standard configurations, boundary versions, security-critical combinations, historical-defect combinations, and transition scenarios. Do not let reduction algorithms drop them.

### Step 7: Generate and Review the Matrix

If using a tool, record tool version, inputs, constraints, and seed if applicable. Check for zero duplicate rows, zero constraint violations, and compliance with target coverage.

### Step 8: Attach Expected Results and Test Data

Each row requires concrete accounts, data, configurations, and expected results. For permission matrices, specify resource, owner, and state. For platform matrices, specify OS/browser versions and device.

### Step 9: Execute and Save Evidence

Log test ID, combination, actual environment, build version, outcome, defects, and appropriate logs. If a row cannot run due to environment unavailability, mark `Blocked` or `Not Run`, never Pass.

### Step 10: Assess Gaps and Update

When adding platforms, roles, feature flags, or new versions, update factors/levels, constraints, matrix, and related tests. Do not merely append an arbitrary row while ignoring its impact on coverage.

## 11. Measuring Matrix Coverage

Different coverage metrics answer different questions.

| Metric | Meaning | Limitation |
|---|---|---|
| Factor-level coverage | Has every level of each factor appeared? | Does not guarantee interactions between factors |
| Pairwise coverage | Has every valid level pair between every pair of factors appeared? | Does not guarantee three-way or higher combinations |
| t-wise coverage | Has every valid combination of each group of t factors appeared? | Does not guarantee combinations higher than order t |
| Constraint coverage | Have constraints been verified with zero violating rows? | Does not prove all business behaviors work |
| Risk coverage | Have high-risk combinations been tested? | Depends on quality of risk assessment |
| Requirement coverage | Does every requirement have linked tests? | Links alone do not ensure sufficient test quality |

For pairwise, clearly define the denominator as the count of valid level pairs per constraints. If a pair cannot occur, do not count it as missed; however, document why it is infeasible.

## 12. Managing Data, Environments, and Repeatability

Even a well-designed matrix is unreliable if rows run on undefined data or configurations.

### 12.1. Record Actual Configuration

Each run should save:

- OS, version, and architecture.
- Browser or runtime and version.
- Application build or commit.
- Feature flags and relevant configurations.
- Role, permissions, and MFA state of the test account.
- Region, locale, time zone, and dependent services.
- Execution timestamp and result.

Do not rely on vague environment labels like "Windows latest." Record exact versions or details sufficient to reproduce.

### 12.2. Isolate Accounts and Permissions

For permission matrices, each role should have a dedicated account or fixture. Never mutate the role of a shared account across parallel tests if interference can occur. Resource data must specify owner, group, state, and sensitivity level.

### 12.3. Avoid Execution-Order Dependencies

A test should not require the previous row to succeed to set up permissions or state. If a matrix involves configuration-change sequences, document dependencies explicitly and isolate setup. Clean up test data afterward so subsequent runs stay unaffected.

### 12.4. Controlled Parallel Execution

Configuration tests can run in parallel when environments and data are isolated. Never run two tests concurrently if both mutate a global feature flag or share a single-use account state. If isolation is impossible, mark that group for sequential execution.

## 13. Matrix Record and Result Template

A matrix row should be tracked by a stable ID. Example:

| Field | Example |
|---|---|
| Matrix ID | MAT-WEB-PAIR-01 |
| Test ID | CFG-05 |
| OS | macOS, version logged in environment |
| Browser | Chrome, version logged in environment |
| Role | Viewer |
| MFA | On |
| Constraint | No violations |
| Objective | Platform compatibility and Viewer verification |
| Expected result | Login succeeds after MFA; read allowed; edit denied |
| Build | Specific Build ID |
| Actual result | Recorded after execution |
| Status | Pass / Fail / Blocked / Not Run |
| Evidence | Logs, screenshots, request ID, or run report |

Design matrices and execution results should be managed separately or separated cleanly via distinct fields. Selecting a row in the plan does not mean it has been run.

## 14. Common Mistakes

**Selecting factors by intuition.** Omitting a directly influencing factor makes every coverage algorithm incomplete. Base selections on requirements, architecture, defect history, and risk.

**Using pairwise and claiming all combinations were tested.** Pairwise guarantees only level pairs. Three- or multi-factor combinations may still be missing.

**Omitting constraints during matrix generation.** Output may contain undeployable combinations or miss valid pairs. Record constraints and verify coverage post-generation.

**Dropping all uncommon combinations.** An infrequently used configuration can still carry severe impact if broken. Prioritize by risk, not frequency alone.

**Checking only whether the app loads.** Permission matrices must verify both allowed and denied actions; platform matrices must verify core flows and data.

**Omitting environment versions.** Bugs cannot be reproduced without knowing exact OS, browser, build, and config.

**Treating unrunnable rows as Pass.** Unavailable environments must be logged Blocked or Not Run and tracked separately.

**Failing to update matrices when the product changes.** New levels, versions, or constraints alter valid combinations and coverage denominators.

## 15. Matrix Review Checklist

Before approving a matrix, verify:

- Are test objectives clear?
- Do factors tie directly to behavior or risk?
- Does each factor have concrete levels, sources, and setup instructions?
- Have constraints and unsupported combinations been defined?
- Has the full-factorial combination count been computed?
- Does selected coverage level align with risk?
- Are mandatory and high-risk combinations preserved?
- Has pairwise/t-wise been verified against the valid combination set?
- Does every row have defined expected results and test data?
- Does each run capture environment version, build, and evidence?
- Are Blocked/Not Run rows separated from Pass?
- Is the matrix linked to requirements and updated when factors/levels change?

## 16. Knowledge Self-Check

1. A system has 3 factors with 2, 3, and 4 levels respectively. How many combinations does full factorial need?
2. What does pairwise guarantee, and what does it not guarantee?
3. If Admin requires MFA enabled, how should the `Admin + MFA off` pair be handled in the valid configuration matrix? When must that pair still be tested?
4. Why must a permission matrix test denied actions, not just allowed actions?
5. When should you pick three-wise or full factorial instead of pairwise?
6. Can a row that failed to run due to an environment error count as Pass?

**Suggested answers:**

1. (2 \times 3 \times 4 = 24) combinations.
2. Pairwise guarantees every valid level pair between every pair of factors appears at least once; it does not guarantee every three-way or full combination.
3. Exclude from the valid configuration matrix per constraint. Still requires configuration-validation testing to verify the system rejects Admin when MFA is off.
4. Because authorization bugs can permit unauthorized actions or expose/modify data. Both granted and denied permissions must be verified.
5. When risk or defect history shows multi-factor interactions, or when combination counts are small enough to test exhaustively.
6. No. Record Blocked or Not Run and resolve environment causes before concluding execution coverage.

## 17. Key Takeaways for Combination Matrix Design

- Factors are variables; levels are values; each row is a configuration combination to test.
- Full factorial covers all combinations, yet counts grow as the product of level counts.
- Pairwise covers all valid level pairs; t-wise extends to groups of t factors.
- Constraints must be documented explicitly and incorporated into matrix generation and verification.
- Keep mandatory, high-risk, and historical-defect combinations outside the pairwise set when needed.
- Platform matrices need recorded versions; permission matrices must verify both allow and deny.
- Every row needs expected results, data, environment, run status, and traceable evidence.
- Never treat a selected combination as executed; distinguish Pass, Fail, Blocked, and Not Run.
