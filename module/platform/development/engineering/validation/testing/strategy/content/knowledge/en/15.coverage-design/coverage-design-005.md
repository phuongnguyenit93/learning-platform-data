# Selecting Configuration Combinations by Risk and Required Interactions

## Lesson Objectives

A product may run across multiple operating systems, browsers, devices, user roles, languages, data regions, authentication methods, and feature configurations. Each configuration dimension can have many values. Testing every combination causes case counts to grow rapidly, often exceeding available time, environments, and staff. Choosing only a few convenient combinations risks missing defects that surface only when factors interact.

In the VALIDATION_TESTING_STRATEGY, coverage design must select configuration combinations based on risk and the interactions requiring verification. The team must identify which factors affect behavior, which combinations are valid, which pairs or groups of factors can trigger defects, and which conditions have consequences large enough to require deep testing. Techniques such as equivalence partitioning, boundary value testing, pairwise, and t-wise reduce case volume while maintaining purposeful coverage.

After this lesson, learners can:

- Identify configuration dimensions and meaningful values for the product.
- Explain why testing all combinations is usually infeasible.
- Distinguish single-factor, pairwise, t-wise, and exhaustive combination testing.
- Select combinations based on risk, interactions, boundary conditions, and defect history.
- Apply constraints to exclude invalid combinations.
- Build a test suite that is traceable, reproducible, and updatable when configurations change.
- Evaluate limitations of pairwise and add targeted deep tests when needed.

## 1. Why Design Configuration Combinations?

Configuration defects rarely appear when each factor is tested in isolation. An application may work on Chrome and Firefox, and support Vietnamese and English, yet fail when Firefox uses Vietnamese and the user holds an admin role. An API may work with each authentication method individually, yet fail when a token expires at the exact moment a new feature flag is enabled.

Common configuration dimensions:

- **Platform:** operating system, OS version, CPU architecture, browser, and browser version.
- **Device:** desktop, mobile phone, tablet, screen size, memory, and hardware capabilities.
- **Roles and permissions:** guest, staff, manager, administrator, read/write permissions, or data-scoped permissions.
- **Language and region:** locale, time zone, currency, date/time format, number formatting, and regulatory region.
- **Authentication and security:** password, MFA, SSO, tokens, session timeout, cookie policy, and access rights.
- **Data and state:** empty data, large data, legacy records, transaction state, boundary data, and invalid data.
- **Product configuration:** feature flags, service tiers, limits, compatibility modes, and tenant settings.
- **Operational conditions:** fast/slow network, disconnect, concurrent load, deployment region, and dependent services.

A defect may stem from a single dimension, yet many others arise from interactions between two or more dimensions. Combination design helps teams test interactions likely to alter behavior rather than testing disconnected lists of values.

## 2. Combinatorial Explosion

Suppose an application supports:

- 3 operating systems.
- 4 browsers or client types.
- 3 roles.
- 2 languages.
- 2 authentication methods.
- 3 network states.

If every dimension is independent and every value can combine, the number of combinations is:

\[
3 \times 4 \times 3 \times 2 \times 2 \times 3 = 432
\]

Just six dimensions create 432 combinations. If each combination needs multiple business scenarios, testing time multiplies further. In practice, many dimensions have dozens of values, or combinations must also run across multiple data versions and business flows.

Exhaustive testing can fit when value counts are very small or consequences require complete evidence within a narrow scope. For large systems, teams typically need a justified combination-reduction strategy.

Two distinct concerns must be separated:

1. **Value coverage:** has each value of each dimension been tested at least once?
2. **Interaction coverage:** have pairs or groups of values likely to influence each other been tested?

A test suite can cover all individual values yet miss interactions. For instance, Chrome and Firefox are both tested, and Vietnamese and English are both tested, yet no case combines Firefox with Vietnamese.

## 3. Identifying Configuration Dimensions and Values to Test

Do not throw every configurable attribute into a matrix immediately. First, identify which factors can alter product behavior or risk.

### 3.1. Listing Configuration Dimensions

For each dimension, record its name, values, information source, and applicable scope.

| Dimension | Example values | Why it may matter |
|---|---|---|
| Browser | Chrome, Firefox, Safari, Edge | Differences in engines, cookies, fonts, APIs, and rendering. |
| Operating system | Windows, macOS, Android, iOS | Differences in permissions, keyboards, file systems, and device capabilities. |
| Role | Guest, staff, manager, administrator | Differing permissions and accessible data. |
| Locale | vi-VN, en-US, ja-JP | Differing date, number, currency formats, and text lengths. |
| Auth method | Password, SSO, MFA | Differing login flows, sessions, and error handling. |
| Data state | Empty, normal, large, boundary | Can trigger different processing branches or limits. |
| Feature flag | Enabled, disabled | Can alter flows, data, and compatibility. |
| Network | Stable, high latency, intermittent | Affects timeouts, retries, synchronization, and experience. |

### 3.2. Selecting Representative Values

For dimensions with many values, group them into equivalence partitions if values within a group are expected to behave similarly. For instance, supported browser versions sharing the same engine might be represented by a few versions per support policy. However, the newest and oldest supported versions often warrant separate review.

Do not merge values solely because their names look similar. Base grouping on behavior, platform, defect history, and support commitments. Values differing in permissions, security, locale, or limits usually should not be merged if those differences can affect outcomes.

### 3.3. Defining Value Domains and Boundary Conditions

Each dimension may need representative and boundary values. Examples:

- Upload size: 0 bytes, below limit, exact limit, over limit.
- Record count: 0, 1, typical count, near limit, over limit.
- Login session: freshly created, nearly expired, expired, revoked.
- Screen size: smallest supported, common, largest supported.
- API version: current, previous supported version, version nearing deprecation.

Combination design does not replace boundary value testing. A pairwise matrix may combine representative values yet still need extra boundary cases for dimensions with critical business or technical thresholds.

## 4. Choosing Interaction Coverage Levels

### 4.1. Single-Factor Testing

Each test varies one factor while holding all others fixed. This helps catch defects linked to individual values and simplifies root-cause isolation.

For example, hold Chrome, staff role, and vi-VN locale constant while testing each authentication method in turn. Next, hold other dimensions fixed and vary the browser.

Its strength is simplicity and easy diagnosis. Its limitation is missing bugs that emerge only when multiple factors combine. Hence, single-factor is a starting baseline, not a complete interaction coverage strategy.

### 4.2. Pairwise Testing

Pairwise testing selects combinations such that every pair of values between any two dimensions appears at least once in the test suite. For example, given browser, role, and language, a pairwise suite must cover every pair:

- Browser × role.
- Browser × language.
- Role × language.

A common practical assumption is that many interaction defects stem from one or two factors combining. Pairwise can sharply reduce test counts compared to exhaustive testing, though it does not guarantee catching defects requiring three or more simultaneous factors.

Example with three binary dimensions:

| Case | Browser | Role | Language |
|---|---|---|---|
| T1 | Chrome | Admin | vi-VN |
| T2 | Chrome | Staff | en-US |
| T3 | Firefox | Admin | en-US |
| T4 | Firefox | Staff | vi-VN |

These four cases cover all four value pairs for every pair of dimensions. However, if a bug occurs only with Firefox + Admin + vi-VN + MFA, the pairwise set above will not detect it because it does not cover that four-way interaction.

### 4.3. T-wise Testing

T-wise testing generalizes pairwise. For level t, the test suite is designed so every combination of values across every group of t dimensions appears at least once within valid constraints.

- **2-wise:** pairwise coverage.
- **3-wise:** covers every combination of three dimensions.
- **4-wise:** covers every combination of four dimensions.

Higher t increases test volume. Choose t based on complexity, defect history, consequences, and known interactions. Avoid raising t across the entire system if only certain areas carry high interaction risk.

### 4.4. Selective Exhaustive Testing

For a small area with severe consequences, teams may test all valid combinations. For example, an access-control matrix of three roles and two resource types may be small enough for full testing. This fits when scope is bounded and missing a combination is unacceptable.

Exhaustive testing can be used for a critical subset of dimensions alongside pairwise or t-wise for the remainder.

## 5. Selecting Combinations by Risk

Not every pair or value holds equal importance. A combination may deserve high priority if it involves:

- Core business flows such as payment, login, approval, or transaction recording.
- Access permissions, sensitive data, tenant isolation, or security boundaries.
- Widely used devices, browsers, or versions.
- Boundary values or error states with major consequences.
- Recent changes, newly refactored components, or newly upgraded dependencies.
- Defect history on similar combinations.
- High uncertainty or low operational detectability.

### 5.1. Assessing Risk for Combinations

Each combination or interaction group can be evaluated by:

| Factor | Question |
|---|---|
| Impact | If this combination fails, what are the consequences for users, data, or business? |
| Likelihood | Do these values create conditions prone to defects? |
| Exposure | How many users, transactions, or environments use this combination? |
| Uncertainty | Has the component or interaction been verified previously? |
| Detectability | Can defects be caught before release, or only when users encounter them? |
| Recoverability | Can the feature be toggled off, rolled back, or data restored quickly? |

Teams can use qualitative scales (low/medium/high) or numeric scores for ranking. Scores are merely decision aids; state assumptions clearly and avoid false precision when data is lacking.

### 5.2. Increasing Coverage in High-Risk Areas

A practical strategy might combine:

- Pairwise for common configuration dimensions.
- 3-wise for interaction groups with defect history or high complexity.
- Exhaustive testing for small, critical matrices.
- Boundary value testing for limits and thresholds.
- Specialized testing for security, performance, compatibility, and recovery.
- Exploratory testing to uncover unmodeled interactions.

Do not treat a passing pairwise matrix as proof that all risks are controlled.

## 6. Handling Constraints and Invalid Combinations

In practice, not all values can combine. Examples:

- An authentication method is only supported on specific browsers or platforms.
- A feature exists only in premium service tiers.
- A role is barred from accessing certain data types.
- An app version does not support a new API version.
- A device mode does not exist on a specific OS.

These conditions are called constraints. When generating combinations, exclude invalid cases per product rules. However, do not exclude a combination simply because it is hard to test or uncommon if it represents a valid state users can encounter.

### 6.1. Distinguishing Invalid vs. Unsupported

- **Invalid combination:** disallowed by product business or technical rules. Verify the system rejects or handles it properly.
- **Unsupported combination:** outside support commitments. Determine whether the product must explicitly reject, display a message, or provide fallback behavior.
- **Valid but rare combination:** used infrequently yet still needs risk-based evaluation.
- **Unclear combination:** clarify requirements or policy before deciding to exclude it from the suite.

For instance, if MFA is unsupported on an older device, verify the user receives clear guidance and is not trapped in an un-loginable state. Do not simply delete that combination from the matrix without verifying rejection behavior.

### 6.2. Documenting Constraints Explicitly

Constraints can be expressed in plain language:

~~~text
- If platform = iOS, browser must belong to the supported browser group on iOS.
- If plan = Basic, advancedExport must = false.
- If role = Guest, accessLevel cannot be Admin.
- If authMethod = SSO, tenant must have an identity provider configured.
~~~

Constraints should cite authoritative bases such as requirements, product policies, or technical limits. When rules change, regenerate or review the combination matrix.

## 7. Combining Pairwise with Equivalence Partitioning and Boundary Values

Pairwise addresses interactions across dimensions, whereas equivalence partitioning and boundary values address value selection within each dimension. They complement each other.

Example with a product quantity field:

- Valid partition: 1 to 100.
- Invalid partitions: less than 1 and greater than 100.
- Boundary values: 0, 1, 2, 99, 100, 101.

Putting only one representative value (like 10) into a pairwise matrix risks missing bugs at limits 1 or 100. Teams should define a separate boundary set and choose how to combine it with critical dimensions.

An effective workflow:

1. Identify equivalence partitions for each dimension.
2. Select representative values within each partition.
3. Add boundary values and special states.
4. Identify constraints between dimensions.
5. Generate a pairwise or t-wise set over valid representative values.
6. Add uncovered boundary cases or high-risk combinations.
7. Double-check that all critical requirements have evidence.

## 8. Process for Designing a Configuration Combination Suite

### Step 1: Define Objectives and Scope

Describe the feature, business flow, or risk to verify. Identify product version, environments, and relevant user groups.

### Step 2: List Configuration Dimensions

Record factors that can influence behavior: platform, browser, role, locale, authentication, data, feature flags, and operational conditions.

### Step 3: Select Representative and Boundary Values

Use equivalence partitioning to reduce value counts while retaining meaningful versions, states, and thresholds. Consider common values, rare but critical values, and values with defect history.

### Step 4: Define Constraints

Exclude invalid combinations per confirmed rules. Document unsupported combinations and rejection behaviors requiring verification.

### Step 5: Assess Interactions and Risk

Identify dimensions likely to interact. Choose 2-wise, 3-wise, or higher levels for needed areas. Flag high-consequence combinations for dedicated testing.

### Step 6: Generate and Review the Combination Set

Use covering-array generators or build controlled matrices. Verify all required values and pairs are covered, along with constraints, data, and environment feasibility.

### Step 7: Attach Combinations to Test Scenarios

Each combination must map to a specific test objective. Not every combination needs full E2E execution; unit, API, integration, or UI checks can be used depending on risk.

### Step 8: Execute and Store Evidence

Save configuration, version, data, environment, results, and defects. Ensure combinations can be reproduced when a test fails.

### Step 9: Update When the Product Changes

When adding browsers, roles, auth methods, or feature flags, review the matrix and constraints. Do not continue using an old combination set if it no longer represents supported configurations.

## 9. Practical Example: Order Management Application

An order management app runs on desktop browsers and mobile devices. The team needs to test the order detail screen across dimensions:

- Platform: Desktop, Mobile.
- Browser: Chrome, Firefox, Safari.
- Role: Staff, Manager.
- Locale: vi-VN, en-US.
- Auth: Password, SSO.

Generating all combinations yields 2 × 3 × 2 × 2 × 2 = 48 cases before considering data and network states. The team identifies constraints: Safari is supported only on eligible platforms; SSO is enabled only for tenants with an identity provider configured.

The team chooses this approach:

1. Test all roles against sensitive actions like view, edit, and refund in API/service tests.
2. Use pairwise for platform, browser, locale, and auth within valid combinations.
3. Add 3-wise for high-risk interactions like browser × locale × auth if defect history indicates issues with cookies, redirects, or formatting.
4. Test boundary values with orders totaling 0, very large amounts, or multiple currencies if supported.
5. Keep a few representative E2E tests for staff and manager to verify real journeys.
6. Run dedicated security tests for refund permissions and tenant isolation.

The team does not need to run every E2E case across all 48 combinations. Each check sits at a layer matching its risk. If a bug surfaces on Safari with SSO and vi-VN locale, the team saves the exact combination to reproduce it, then considers increasing coverage for related interactions.

## 10. Using Covering Arrays and Combination Generators

With many dimensions and complex constraints, teams can use pairwise or t-wise generators. The output is typically called a covering array: a test set designed to cover every value group of size t within valid combinations.

Tools reduce errors from manual matrix construction, yet they do not inherently understand business risk. Designers must still:

- Choose the right dimensions and values.
- Specify valid constraints.
- Choose the appropriate t level.
- Add boundary cases and high-risk combinations.
- Verify generated combinations can actually run in real environments.
- Ensure each combination has required data and scenarios.

Do not choose a tool solely because it produces the fewest tests. The goal is the smallest test suite that meets needed evidence levels, not minimizing test count at all costs.

## 11. Reproducing and Managing Test Results

A failing test is only useful when the team can reproduce it and pinpoint its conditions. For configuration testing, store:

- Test ID or scenario name.
- Configuration dimensions and values.
- Application version, build, and commit.
- OS, browser, device, and versions.
- Feature flags, role, locale, and authentication method.
- Input data and initial state.
- Environment, network settings, and related dependencies.
- Expected result, actual result, logs, and evidence.
- Risk level and rationale for selecting the combination.

Avoid storing tokens, passwords, or personal data in logs and reports. Reference IDs or anonymized data can be saved to reproduce safely in test environments.

When a combination is no longer supported, update the matrix and record the decision. Do not silently drop a configuration from the suite because it fails frequently; determine whether it is a product defect, environment issue, or support policy change.

## 12. Measuring Coverage Quality

Useful metrics include:

| Metric | Meaning | How to use |
|---|---|---|
| Values covered | Percentage of each dimension's values tested. | Spot configuration values lacking evidence. |
| Pairwise or t-wise coverage | Percentage of valid value pairs/groups appearing in the test set. | Evaluate interaction coverage per design. |
| Risk coverage | Percentage of critical risks with combinations and test scenarios. | Ensure the suite reflects consequences and defect history. |
| Defect rate by combination | Defects found by platform, role, locale, or interaction group. | Spot configurations with recurring issues. |
| Execution time | Cost to run the combination suite. | Balance depth and pipeline feedback speed. |
| Reproducibility | Percentage of defects reproducible from saved configuration info. | Assess test data and environment quality. |

Do not merely report "ran 100 tests." State which dimensions, pairs, and risks those 100 tests covered, and which combinations remain untested. Achieving 100% pairwise coverage does not mean all possible defects are covered.

## 13. Common Mistakes

- **Testing only individual values:** missing defects caused by interactions across dimensions.
- **Treating pairwise as an absolute guarantee:** three-way or higher-order defects can still slip through.
- **Choosing random combinations without rationale:** difficult to prove critical risks were covered.
- **Merging behaviorally distinct values:** can mask version, permission, or locale defects.
- **Dropping hard-to-run combinations without confirmation:** may omit a valid configuration users actually use.
- **Ignoring boundary values:** interaction matrices do not automatically cover data thresholds.
- **Creating matrices without attached scenarios:** knowing which configurations ran without knowing what was verified.
- **Running every combination as E2E:** makes suites slow, resource-heavy, and hard to maintain.
- **Not saving exact configurations:** bugs cannot be reproduced once browser versions or feature flags change.
- **Failing to update matrices when products change:** suites gradually lose representativeness.
- **Optimizing only for test count:** cutting tests while dropping high-risk interactions is not an improvement.

## 14. Pre-Finalization Checklist for Combination Sets

- [ ] Testing objectives and risks to verify have been identified.
- [ ] Configuration dimensions affecting behavior have been listed.
- [ ] Representative values, equivalence partitions, and boundary values have been chosen.
- [ ] Valid constraints and unsupported combinations are clearly documented.
- [ ] Single-factor, pairwise, or t-wise coverage levels fit the risk.
- [ ] High-risk three-way or multi-way interactions are tested separately.
- [ ] Invalid combinations have verified rejection behaviors or messages where needed.
- [ ] Each combination is tied to an appropriate test scenario and layer.
- [ ] Environments, data, and configurations are reproducible.
- [ ] Results are saved alongside version, configuration, and evidence.
- [ ] A plan exists to update the matrix when product configurations change.
- [ ] Reports clearly state covered areas and remaining risks.

## Conclusion

Designing configuration combinations must begin with dimensions that can alter behavior, valid constraints, and interaction risks. Single-factor testing verifies individual values; pairwise and t-wise expand interaction coverage at lower cost than exhaustive testing; small yet critical combinations can be tested exhaustively. No combination-reduction technique replaces risk assessment, boundary values, and specialized evidence. A strong test suite has clear selection rationales, links every combination to an objective, remains reproducible, and updates alongside the product.
