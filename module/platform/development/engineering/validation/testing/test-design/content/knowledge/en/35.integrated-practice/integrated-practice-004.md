# Building a Configuration Test Suite Using Constrained Pairwise Testing

A product often has many configuration factors that jointly affect behavior: operating system, browser, account type, authentication method, device, language, network, or feature flags. Testing every combination can cause the number of tests to explode rapidly. Pairwise testing reduces the number of configurations to run by ensuring every feasible pair of values between any two factors appears at least once.

However, real-world configurations usually have constraints. Some combinations are invalid or unsupported by the product. For instance, administrator accounts must have MFA enabled; a browser is supported only on one operating system; or a payment method is available only in a specific country. If you generate pairwise tests as though all combinations were valid and then filter out invalid rows at the end, the test suite may silently lose pairs that needed to be covered.

Constrained pairwise testing combines a factor/level model with validity rules to produce a smaller configuration set that still covers every pair of values that can appear in a valid configuration. This lesson walks through the full workflow: identifying factors, describing constraints, determining feasible pairs, generating a covering set, checking coverage, and turning each configuration into an executable test case.

After this lesson, learners can:

- Identify factors and levels from configuration requirements.
- Distinguish full combinatorial testing, pairwise testing, and risk-based testing.
- Express prohibition, mandatory, conditional, and dependency constraints.
- Determine feasible value pairs based on the valid configuration space.
- Construct a small covering set and verify pairwise coverage independently.
- Detect defects caused by filtering invalid configurations after test generation.
- Add tests for higher-order interactions or specific risks.
- Convert each configuration row into a test case with data, expected results, and traceability.
- Clearly report scope, constraints, coverage, and limitations of the test suite.

## 1. The Configuration Combination Problem

Suppose a web application runs across multiple operating systems, browsers, account types, security settings, and network conditions. Each factor has multiple values. If you test all combinations, the test count equals the product of each factor's level count.

For example, with 5 factors:

- Operating system: Windows, macOS, Linux.
- Browser: Chrome, Firefox, Safari.
- Account role: Viewer, Editor, Admin.
- MFA: Disabled, TOTP, Security key.
- Network: Stable, Intermittent.

Number of configurations before constraints:

\[
3 \times 3 \times 3 \times 3 \times 2 = 162
\]

If you add language, application version, or tenant type, combinations grow quickly. Full combinatorial testing can become too expensive for every regression run.

### 1.1. Why Is Pairwise Often Useful?

Many configuration defects arise from interactions between two factors, for example:

- Browser and operating system.
- Role and permission.
- MFA and authentication method.
- Network and retry policy.
- Locale and data format.

Pairwise aims to ensure every pair of levels between every pair of factors appears in at least one test. It reduces the number of rows compared to exhaustive combinations while maintaining systematic, explicit coverage.

### 1.2. Pairwise Does Not Prove All Combinations Work

Pairwise does not guarantee catching every defect caused by three-, four-, or multi-factor interactions. If a bug triggers only when Admin + Security Key + Safari + Intermittent Network occur together, pairwise may miss it because it does not test that four-dimensional combination.

Therefore, pairwise is a second-order interaction test-selection technique. Additional tests must be added based on risk, defect history, architecture, and specific requirements.

## 2. Factors, Levels, and Test Configurations

A configuration model consists of factors and levels:

- **Factor:** a parameter that can vary in the configuration.
- **Level:** a specific value chosen for a factor.
- **Configuration/test row:** a combination picking exactly one level for each factor.
- **Constraint:** a rule specifying which combinations are valid or invalid.
- **Covering set:** a chosen set of configurations meeting the coverage goal.

Example:

| Factor | Level |
|---|---|
| Account type | Standard, Privileged |
| Browser | Chromium, Firefox |
| MFA | Off, On |
| Network | Stable, Intermittent |

One configuration might be:

| Account type | Browser | MFA | Network |
|---|---|---|---|
| Privileged | Chromium | On | Stable |

Every row must have exactly one value per factor. Never leave a level blank unless "Not configured" is a valid state modeled as its own level.

### 2.1. Selecting Factors from Requirements

Factors should come from variations that can change behavior or risk, such as:

- Supported platforms and versions.
- Roles or account types.
- Authentication methods.
- Security settings.
- Network states.
- Language/locale.
- Data types or formats.
- Feature flags or deployment configurations.

Do not include every data attribute in the model merely because it can vary. Prioritize factors affecting rules, execution paths, compatibility, or failure modes.

### 2.2. Levels Must Be Clear and Mutually Exclusive

Levels must be defined so others can understand and reproduce them. For example, "Slow network" must be translated into a measurable profile, such as agreed latency, bandwidth, and packet-loss rates. Ambiguous levels make test configurations non-reproducible.

### 2.3. Do Not Mix Factors with Expected Results

"Login succeeds" is usually an expected result, not a factor. "MFA On/Off" is a factor because it is an input configuration. Using outcomes as factors mixes conditions with results.

## 3. Combinatorial Coverage Levels

### 3.1. Full Combinatorial Coverage

Full combinatorial testing runs every valid combination. It provides complete coverage within the defined factor/level model, though test counts can be very large.

### 3.2. Pairwise Coverage

Pairwise requires every feasible pair of levels between each pair of factors to appear at least once in the test suite.

If factor A has levels A1/A2 and factor B has levels B1/B2, the pairs to cover are:

- A1-B1.
- A1-B2.
- A2-B1.
- A2-B2.

When constraints exist, only pairs that can appear in at least one valid configuration belong to the set of pairs to cover.

### 3.3. Higher-Order Coverage

- 2-way: all level pairs.
- 3-way: all feasible level triples.
- 4-way: all feasible level quadruples.

Increasing strength generally increases the number of rows. Choose strength based on risk and interaction evidence rather than assuming higher-order is always better.

### 3.4. Pairwise Is Not Random Testing

A test suite with few rows is not necessarily pairwise. Pairwise requires a verifiable coverage criterion: every feasible pair between every factor pair must appear. You cannot evaluate it by a gut feeling that values look "well mixed."

## 4. What Is a Constraint?

A constraint is a rule restricting factor/level combinations. It can originate from product requirements, support matrices, architecture, or environmental limits.

### 4.1. Prohibition Constraints

A pair or combination is disallowed.

Examples:

- Browser = Safari is valid only when OS = macOS.
- Account type = Privileged must not occur with MFA = Off.

### 4.2. Mandatory Constraints

One condition forces another factor to have a specific value.

Examples:

- If Role = Admin then MFA = On.
- If Payment = BankTransfer then Country must be in the bank-transfer supported group.

### 4.3. Dependency Constraints

One factor's level determines which levels are allowed for another factor.

Examples:

- If Authentication = SSO then Identity Provider must be Corporate.
- If Deployment = OnPremise then CloudRegion does not apply.

### 4.4. Conditional Exclusion Constraints

Examples:

- If Browser = LegacyBrowser then FeatureX must be Off.
- If Network = Offline then Operation = ReadOnly.

### 4.5. Distinguishing Constraints from Expected Failures

If a combination is rejected by the product by design, clarify the test objective:

- Exclude that combination from the valid configuration covering set if it cannot exist in a valid configuration.
- Create separate negative tests to verify the system rejects invalid configurations if required.

Never skip constraint validation testing merely because the combination does not appear in the pairwise set.

## 5. Modeling Constraints Accurately

A constraint must specify its condition, scope, and rationale. Do not leave only prose notes and let test authors guess.

Example:

~~~text
IF AccountType = Privileged
THEN MFA = On

IF Browser = Safari
THEN OS = macOS
~~~

This can be written as logical expressions:

\[
(AccountType = Privileged) \Rightarrow (MFA = On)
\]

\[
(Browser = Safari) \Rightarrow (OS = macOS)
\]

### 5.1. Constraints Must Come from Confirmed Rules

Do not invent constraints just to reduce row count. If the product actually supports a combination, removing it from the model drops coverage. Each constraint should trace to a requirement, compatibility matrix, or engineering decision with an owner.

### 5.2. Checking for Conflicting Constraints

Example:

- Admin requires MFA On.
- Admin requires MFA Off.

These two rules make every Admin configuration invalid. Before generating tests, detect conflicts and request clarification. Never silently discard one rule.

### 5.3. Distinguishing Not Applicable from Invalid

A factor may not apply in a branch. For example, when Auth = Password, IdentityProvider is unused. This can be modeled with a conditional N/A level or a dependent variable. Distinguish N/A from an actual selectable value.

### 5.4. Constraints Should Not Be Overly Broad

A rule like "Safari browser is disallowed" eliminates every Safari configuration, whereas the requirement might only forbid Safari on Windows/Linux. Express conditions narrowly and accurately.

## 6. Determining Feasible Pairs

Constrained pairwise does not require covering pairs that cannot appear in any valid configuration. Before building the covering set, determine the valid configuration space or derive feasible pairs from constraints.

Workflow:

1. List all factors and levels.
2. Write constraints with traceable sources.
3. Determine which configurations are valid.
4. For each pair of factors, list level pairs appearing in at least one valid configuration.
5. Put feasible pairs into the coverage checklist.
6. Do not count constraint-forbidden pairs as coverage gaps.

### 6.1. Constraint Example

For AccountType and MFA:

- Standard + Off: valid.
- Standard + On: valid.
- Privileged + On: valid.
- Privileged + Off: invalid because Admin requires MFA.

Hence, the Privileged + Off pair is not a feasible pair to cover in the valid pairwise set. However, if you need to test that invalid configurations are rejected, create a separate negative validation test.

### 6.2. Never Filter After Pairwise Generation Without Re-Checking

A common mistake:

1. Generate unconstrained pairwise tests.
2. Delete invalid rows.
3. Call the remainder pairwise.

Deleting rows can cause some feasible pairs to vanish. The result no longer guarantees pairwise coverage. You must generate a covering set respecting constraints or run a coverage checker after filtering and add back missing rows.

## 7. Practice Exercise: Web Application Access Configuration

We will build a configuration test suite for the workspace access flow. The goal is to test interactions among account type, browser, MFA, and network conditions.

### 7.1. Defining Factors and Levels

| Code | Factor | Level 0 | Level 1 |
|---|---|---|---|
| F1 | Account type | Standard | Privileged |
| F2 | Browser | Chromium | Firefox |
| F3 | MFA | Off | On |
| F4 | Network | Stable | Intermittent |

### 7.2. Requirements and Constraints

- Standard accounts can use MFA Off or On.
- Privileged accounts require MFA On.
- Both Chromium and Firefox are within the browser support scope of this exercise.
- Stable and Intermittent are the two network profiles defined in the test lab.
- All other combinations are valid in this example.

Single constraint:

\[
F1 = Privileged \Rightarrow F3 = On
\]

Total unconstrained combinations:

\[
2 \times 2 \times 2 \times 2 = 16
\]

Four combinations are eliminated due to Privileged + MFA Off, corresponding to two browsers and two network profiles. That leaves 12 valid configurations.

### 7.3. Listing Feasible Pairs

| Factor Pair | Feasible Level Pairs |
|---|---|
| Account type × Browser | Standard-Chromium, Standard-Firefox, Privileged-Chromium, Privileged-Firefox |
| Account type × MFA | Standard-Off, Standard-On, Privileged-On |
| Account type × Network | Standard-Stable, Standard-Intermittent, Privileged-Stable, Privileged-Intermittent |
| Browser × MFA | Chromium-Off, Chromium-On, Firefox-Off, Firefox-On |
| Browser × Network | Chromium-Stable, Chromium-Intermittent, Firefox-Stable, Firefox-Intermittent |
| MFA × Network | Off-Stable, Off-Intermittent, On-Stable, On-Intermittent |

There are 23 feasible pairs in total to cover. The Privileged-Off pair is omitted because the constraint forbids it.

## 8. Creating the Pairwise Covering Set

A covering set is a set of valid configuration rows such that every feasible pair appears at least once.

For this exercise, a 5-row set achieves pairwise coverage:

| Test ID | Account type | Browser | MFA | Network |
|---|---|---|---|---|
| PW-01 | Privileged | Chromium | On | Stable |
| PW-02 | Privileged | Firefox | On | Intermittent |
| PW-03 | Standard | Firefox | Off | Stable |
| PW-04 | Standard | Chromium | On | Intermittent |
| PW-05 | Standard | Chromium | Off | Intermittent |

Every row satisfies the constraint. No row contains Privileged + MFA Off.

### 8.1. Checking Account type × Browser Pairs

- Privileged-Chromium: PW-01.
- Privileged-Firefox: PW-02.
- Standard-Firefox: PW-03.
- Standard-Chromium: PW-04 or PW-05.

All 4 feasible pairs are present.

### 8.2. Checking Account type × MFA

- Privileged-On: PW-01 and PW-02.
- Standard-On: PW-04.
- Standard-Off: PW-03 and PW-05.

All 3 feasible pairs are present.

### 8.3. Checking Account type × Network

- Privileged-Stable: PW-01.
- Privileged-Intermittent: PW-02.
- Standard-Stable: PW-03.
- Standard-Intermittent: PW-04 or PW-05.

All 4 feasible pairs are present.

### 8.4. Checking Browser × MFA

- Chromium-On: PW-01 and PW-04.
- Chromium-Off: PW-05.
- Firefox-On: PW-02.
- Firefox-Off: PW-03.

All 4 feasible pairs are present.

### 8.5. Checking Browser × Network

- Chromium-Stable: PW-01.
- Chromium-Intermittent: PW-04 and PW-05.
- Firefox-Stable: PW-03.
- Firefox-Intermittent: PW-02.

All 4 feasible pairs are present.

### 8.6. Checking MFA × Network

- On-Stable: PW-01.
- On-Intermittent: PW-02 and PW-04.
- Off-Stable: PW-03.
- Off-Intermittent: PW-05.

All 4 feasible pairs are present.

### 8.7. Coverage Summary

| Factor Pair | Feasible Pairs | Covered | Result |
|---|---:|---:|---|
| F1 × F2 | 4 | 4 | PASS |
| F1 × F3 | 3 | 3 | PASS |
| F1 × F4 | 4 | 4 | PASS |
| F2 × F3 | 4 | 4 | PASS |
| F2 × F4 | 4 | 4 | PASS |
| F3 × F4 | 4 | 4 | PASS |
| **Total** | **23** | **23** | **PASS** |

This 5-row set achieves 100% feasible pair coverage under the stated model and constraint. That does not mean every 4-factor combination has been run or every configuration defect has been caught.

## 9. Why Cannot Just 4 Rows Be Used in This Example?

A pairwise set must cover pairs across all factors simultaneously. Constraints shrink the valid space, but that does not mean the minimum row count decreases proportionally.

In the example, all Privileged rows require MFA On. To cover AccountType × Browser and AccountType × Network, Privileged rows must include both browsers and both network profiles. Standard rows must supply the missing MFA × Browser and MFA × Network pairs. The 5-row set satisfies these requirements.

When evaluating a smaller set, check every feasible pair rather than relying on row count. If even one pair is missing, the set is not yet pairwise.

## 10. Creating Executable Test Cases from Each Configuration

A configuration describes only input conditions. To become a test case, each row needs preconditions, actions, expected results, data, and evidence.

### 10.1. Test PW-01

- Account type: Privileged.
- Browser: Chromium.
- MFA: On.
- Network: Stable.

**Preconditions:**

- Privileged account is active.
- MFA is enrolled.
- Workspace permits login.
- Browser and network profile are pinned.

**Steps:**

1. Open workspace in Chromium.
2. Enter valid credentials.
3. Complete MFA.
4. Wait for workspace page to finish loading.
5. Open the admin page restricted to privileged accounts.

**Expected result:**

- Login succeeds after MFA.
- Session is created with privileged role.
- Admin page is accessible.
- Audit event records the right account and timestamp.

### 10.2. Test PW-02

- Account type: Privileged.
- Browser: Firefox.
- MFA: On.
- Network: Intermittent.

**Additional objectives:**

- Verify MFA flow in a different browser.
- Verify retry or status messaging under intermittent network.
- Verify no duplicate sessions or duplicate authentication requests are created.

### 10.3. Test PW-03

- Account type: Standard.
- Browser: Firefox.
- MFA: Off.
- Network: Stable.

**Expected result:**

- Login succeeds per standard account policy.
- No MFA prompt if policy allows disabling it.
- Cannot access admin page.
- Session retains standard role.

### 10.4. Test PW-04

- Account type: Standard.
- Browser: Chromium.
- MFA: On.
- Network: Intermittent.

**Expected result:**

- MFA flow works on Chromium.
- During network interruptions, the system displays an understandable status and allows safe retry.
- No duplicate authentication sessions are created.

### 10.5. Test PW-05

- Account type: Standard.
- Browser: Chromium.
- MFA: Off.
- Network: Intermittent.

**Expected result:**

- Login succeeds per policy.
- System handles network interruptions without reporting false success.
- Standard role is preserved accurately.
- No unexpected MFA prompts outside policy.

### 10.6. Do Not Use One Generic Expected Result for All Rows

Pairwise ensures configuration pair coverage, not expected result specification. Each row may trigger different rules or side effects. If every test asserts only HTTP 200, tests can miss wrong roles, bypassed MFA, or duplicate sessions.

## 11. Negative Tests for Constraints

The valid pairwise set contains only valid configurations. Critical constraints also need dedicated negative tests if the product accepts or saves configurations.

Examples:

| Test ID | Invalid Configuration | Expected Result |
|---|---|---|
| CN-01 | Privileged + MFA Off | Rejected with clear policy error |
| CN-02 | Unsupported browser on chosen OS | Rejected when saving configuration |
| CN-03 | SSO without required Identity Provider | Disallowed from activating configuration |
| CN-04 | Network Offline while operation requires connectivity | Displays unavailable state, does not report success |

Do not include these negative rows in valid pairwise coverage as if they were valid configurations. Track validation coverage and valid configuration coverage separately.

## 12. Algorithms for Generating Constrained Pairwise Sets

When factor/level counts are large, generating a covering set manually becomes hard. Constraint-aware pairwise/covering-array tools can be used.

A general workflow:

1. Enter factors and levels.
2. Enter constraints in expressions or rules supported by the tool.
3. The tool determines valid configurations.
4. Identify feasible pairs between each pair of factors.
5. Generate rows covering the feasible pairs.
6. Export test configurations.
7. Run an independent coverage checker.
8. Add tests based on risk or higher-order interactions.

### 12.1. Greedy Set Cover

A simple heuristic:

- Initialize the set of uncovered feasible pairs.
- Enumerate valid configurations.
- Pick the configuration covering the most uncovered pairs.
- Mark those pairs as covered.
- Repeat until no uncovered pairs remain.
- Re-optimize row count if needed.

Greedy is a heuristic; it does not guarantee finding the globally smallest set. For large models, tools can use specialized covering-array algorithms such as IPOG or other search techniques.

### 12.2. Coverage Checking Pseudocode

~~~text
validConfigurations = allConfigurations filtered by constraints

feasiblePairs = empty set
for each pair of factors (Fi, Fj):
    for each valid configuration:
        add (Fi, value_i, Fj, value_j) to feasiblePairs

coveredPairs = empty set
for each selected test row:
    for each pair of factors (Fi, Fj):
        add (Fi, value_i, Fj, value_j) to coveredPairs

missingPairs = feasiblePairs minus coveredPairs

PASS if missingPairs is empty
FAIL otherwise
~~~

The coverage checker should be independent of the generation logic. If the generator and checker share the same bug in interpreting constraints, both may falsely report PASS.

### 12.3. Checking Constraints Independently

Besides pairwise coverage, verify that every selected row satisfies all constraints. Two assertions are needed:

- No configuration violates any constraint.
- No feasible pair is missing.

Satisfying one condition does not automatically prove the other.

## 13. Advanced Constraint Types

### 13.1. Implication Constraints

If A = a1 then B must equal b2.

Example:

~~~text
IF PaymentMethod = BankTransfer
THEN Country = VN
~~~

### 13.2. Exclusion Constraints

Two levels cannot appear together.

~~~text
NOT (Browser = Legacy AND FeatureFlag = NewRenderer)
~~~

### 13.3. Multi-Condition Constraints

~~~text
IF Role = Admin AND Auth = SSO
THEN MFA = On
~~~

### 13.4. Cardinality Constraints

Some configurations limit how many options may be enabled:

~~~text
At most 2 optional plugins may be enabled
At least 1 recovery method must be configured
~~~

Cardinality constraints must be expressed accurately in the tool or checker. If the tool lacks support, perform controlled preprocessing and verify coverage after filtering.

### 13.5. Version-Dependent Constraints

A level is supported only starting from a certain version:

~~~text
IF AppVersion < 5.0
THEN FeatureX = Off
~~~

Specify the version range and source of the compatibility rule. When versions change, regenerate feasible pairs and review coverage.

## 14. When Is Pairwise Insufficient?

Pairwise suits many configuration interactions but is not the sole strategy.

Consider 3-way or scenario-based tests when:

- Historical defects occurred only when three factors combined.
- A transaction traverses multiple feature flags and states.
- Security risks arise from combining role, tenant, and authentication.
- Complex interactions exist among browser, OS, and hardware.
- Rare configurations carry very high impact.
- Requirements are met only when multiple conditions hold together.

Examples:

- Admin + SSO + MFA Off may be a forbidden combination requiring a negative test.
- Safari + macOS + WebAuthn may require 3-way testing if defect history indicates specific issues.
- Intermittent network + Retry enabled + Payment timeout may create duplicate transaction risk.

### 14.1. Risk-Based Augmentation

After pairwise, add mandatory tests based on risk:

- Critical security boundary tests.
- Special start/end state tests.
- Recovery and idempotency tests.
- Most frequently used configurations.
- Rare but high-impact configurations.
- Configurations that previously caused incidents.

Keep augmented tests documented separately so it is clear which rows belong to the pairwise set and which were added by risk.

## 15. Evaluating Coverage and Model Quality

A solid pairwise suite requires checking both the model and the test rows.

### 15.1. Coverage Checklist

- Every factor has a description and requirement source.
- Every level has a clear definition.
- Constraints have owners and rationale.
- No conflicting constraints exist.
- Every test row is valid.
- Feasible pairs are derived from valid configurations.
- Every feasible pair is covered at least once.
- Negative tests for constraints are managed separately.
- Risk-based additions are explicitly documented.
- Test IDs and traceability are maintained.

### 15.2. Pair Coverage Is Not Branch Coverage

A pairwise set may cover every pair of levels without executing every branch in code. Conversely, high branch coverage does not prove every configuration was tested. Report both metrics for their respective goals.

### 15.3. Coverage Changes When Constraints Change

Adding or removing a constraint can alter the set of feasible pairs. Regenerate or re-verify the covering set. Never retain a 100% pairwise coverage claim after the factor/constraint model changes without re-verification.

## 16. Managing Data and Environments for Each Row

Each configuration needs reproducible data and environment setup.

Record:

- Test ID and configuration ID.
- Application version.
- OS/browser/version.
- Account fixture and role.
- MFA enrollment state.
- Network profile.
- Feature flags.
- Seeds or dependent data.
- Constraint set version.
- Expected result and evidence.

Do not share mutable accounts across rows running in parallel if tests can alter MFA, sessions, or roles. Create isolated fixtures or serialize non-replicable resources.

## 17. Test Case Template for Constrained Pairwise

~~~markdown
## Test ID: PW-01

- Requirement IDs:
- Factor model version:
- Constraint set version:
- Configuration row:
  - Account type:
  - Browser:
  - MFA:
  - Network:
- Pairwise pairs covered:
- Risk tags:

### Preconditions
- Account fixture:
- Account state:
- Browser and version:
- MFA enrollment:
- Network profile:
- Feature flags:

### Steps
1. Apply the configuration.
2. Start the user workflow.
3. Execute the defined action.
4. Observe the result and side effects.

### Expected result
- Business outcome:
- Authentication/session state:
- Authorization result:
- Error/retry behavior:
- Audit/telemetry evidence:

### Cleanup
- Revoke session:
- Reset MFA fixture:
- Restore network profile:
- Remove test data:

### Evidence
- Run ID:
- Environment:
- Logs/trace:
- Actual result:
- Pass/fail:
~~~

## 18. Factor and Constraint Management Matrix

~~~markdown
## Model ID: CFG-WORKSPACE-01

### Factors
| ID | Factor | Levels | Requirement |
|---|---|---|---|
| F1 | Account type | Standard, Privileged | REQ-AUTH-01 |
| F2 | Browser | Chromium, Firefox | REQ-COMP-02 |
| F3 | MFA | Off, On | REQ-SEC-03 |
| F4 | Network | Stable, Intermittent | REQ-RES-04 |

### Constraints
| ID | Rule | Source | Owner |
|---|---|---|---|
| C-01 | Privileged implies MFA On | REQ-SEC-03 | Security owner |

### Coverage
- Strength: 2-way
- Feasible pair count: 23
- Covered pair count: 23
- Missing pairs: 0
- Invalid rows: 0
- Risk-based additions:
- Model version:
- Review date:
~~~

## 19. Common Mistakes

**Generating unconstrained pairwise then deleting rows violating constraints without re-checking.** Deleting rows can drop feasible pairs. Run a coverage checker after any filtering step.

**Treating every value pair as mandatory.** Pairs forbidden by constraints are not feasible pairs. Distinguish impossible pairs from untested pairs.

**Inventing constraints to cut test counts.** False constraints lose coverage. Every rule needs a source and owner.

**Treating N/A as an ordinary value.** N/A may simply mean the factor does not apply in that branch. Define semantics clearly.

**Using pairwise to replace all risk-based tests.** Pairwise does not guarantee finding 3-way bugs or special risks. Add intentional tests.

**Asserting one generic result for every configuration.** Rows may differ in role, MFA, or retry behavior. Expected results must fit each configuration.

**Failing to test constraints with negative tests.** Valid pairwise does not prove the system rejects invalid configurations.

**Reporting 100% coverage without stating the model.** State factors, levels, constraints, strength, and how feasible pairs were calculated.

**Not versioning the model.** When constraints change, old coverage may become invalid. Store model version and constraint set version.

**Relying on one generator tool and trusting output blindly.** Verify with an independent coverage checker and review critical constraints.

## 20. Review Checklist for a Constrained Pairwise Test Suite

- Are test objectives and requirements clear?
- Do factors genuinely influence behavior or risk?
- Are levels concrete, mutually exclusive, and reproducible?
- Do constraints have requirement sources, owners, and versions?
- Are constraints free of contradictions or overly broad rules?
- Are valid and invalid combinations distinguished?
- Are feasible pairs derived from valid configurations?
- Does the test suite cover every feasible pair at least once?
- Was an independent coverage checker run?
- Are there separate tests verifying rejection of constraint-violating configurations?
- Are 3-way/higher-order tests included based on risk and defect history?
- Are expected results tailored to each configuration?
- Are fixtures and environments isolated for parallel runs?
- Are Test IDs, model version, constraint version, and evidence saved?
- Does the coverage report clearly state pairwise scope and limitations?

## 21. Self-Check Questions

1. How do factors and levels differ?
2. What does pairwise coverage require between two factors?
3. Why should you not generate unconstrained pairwise tests and then delete invalid rows?
4. Is the pair Privileged + MFA Off in the example a feasible pair? Why or why not?
5. What does the 5-row set in this exercise prove, and what does it not prove?
6. Why are negative tests needed for constraints?
7. When should 3-way tests be added?
8. Why run a coverage checker independent of the generator?

**Suggested answers:**

1. A factor is a configuration parameter; a level is a specific value that the factor can take.
2. Every feasible pair of levels between each pair of factors must appear at least once in the test suite.
3. Because deleting rows can remove feasible pairs; the filtered output may no longer achieve pairwise coverage.
4. No. The constraint states Privileged requires MFA On, so Privileged-Off cannot occur in any valid configuration.
5. It proves every feasible pair in the stated 4-factor model and constraint is covered; it does not prove all 4-way combinations or all configuration defects are detected.
6. Because the valid pairwise set contains only valid configurations; you must verify the system rejects invalid configurations per rule.
7. When risk, defect history, or architecture indicates a three-factor interaction could cause failures.
8. To avoid the generator and checker sharing the same constraint interpretation bug and falsely reporting coverage as met.

## 22. Key Takeaways for Constrained Pairwise Configuration Testing

- Derive factors and levels from requirements, compatibility, and risk.
- Model constraints clearly with traceable sources and owners.
- Require coverage only for feasible pairs appearing in valid configurations.
- Never filter rows after generation without re-checking coverage.
- Valid pairwise tests and negative constraint tests are two separate objectives.
- Covering sets must be verified by an independent coverage checker.
- Pairwise does not replace higher-order or risk-based testing.
- Each configuration needs its own expected result, fixture, environment, and evidence.
- Version the factor model and constraint set for reproducibility.
- Report 100% pairwise coverage strictly within the defined model and strength.
