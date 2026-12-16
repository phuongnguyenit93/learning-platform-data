# Aligning on the Meaning of Sanity Testing Within Each Team

## 1. Why Does "Sanity Test" Mean Different Things to Different People?

After fixing a shipping fee defect, a developer sends a message: "New build is on staging, please help run sanity." QA takes this to mean a quick check of the checkout flow. The test manager expects QA to run a smoke test suite across the whole application. Another team member thinks sanity means only re-running the exact case that reproduced the defect. At the end of the session, the report says "sanity passed," yet no one knows for sure which behaviors were checked.

This divergence can cause three problems:

- **Misaligned expectations:** the requester thinks broad checks happened, while the executor checked only one spot.
- **Hard-to-interpret evidence:** the same "sanity PASS" label covers different scopes, data, and depths across runs.
- **Unfounded release decisions:** the team assumes a sanity run replaced smoke, confirmation, or regression testing.

The term **sanity testing** is not used identically across teams. Some teams use it for a narrow, quick check focused on a recently changed area; some use it almost synonymously with smoke testing; others use it to mean a preliminary check after a bug fix. Therefore, do not assume every organization shares one single definition.

What matters is that **the team agrees on its operational definition**: when to run it, what parts to check, how deep to go, who executes it, what constitutes a pass, and what decisions that run authorizes.

In the **VALIDATION_TESTING_FUNDAMENTALS** module, learners build software testing foundations from distinguishing error, defect, and failure to verification, validation, test levels and types; designing test cases, preparing data/environments, choosing manual or automated testing, logging defects, and evaluating coverage by risk. This lesson belongs to the **Run Purposes** chapter and focuses on aligning on the meaning of sanity testing so team members use terminology consistently and do not overgeneralize conclusions beyond the tested scope.

After this lesson, you will be able to:

- Explain why sanity testing can be understood differently across teams.
- Distinguish sanity usage from smoke, confirmation/retest, and regression testing.
- Establish a sanity testing convention based on trigger, purpose, scope, depth, duration, and exit criteria.
- Select sanity test cases based on the change and risk.
- Accurately report PASS, FAIL, BLOCKED, NOT RUN, and INCONCLUSIVE.
- Use sanity results appropriately in decisions to continue testing or release.

## 2. What Is Sanity Testing?

In many development teams, **sanity testing** is a relatively narrow-scoped check performed after a change or upon receiving a new build, aimed at confirming that the related area behaves reasonably at a basic level and that the change did not introduce obvious errors within the focus scope.

For example, after fixing a shipping fee rule:

- Check that the pricing service starts up and returns valid responses.
- Check that a Standard customer below the threshold still pays the fee.
- Check that a Gold customer at the exact threshold gets free shipping.
- Check that the total price response is not missing fields or using wrong units.

This run focuses on the logic and areas impacted by the change. It does not automatically cover the entire ordering journey, all payment methods, all browsers, or every regression scenario of the product.

### 2.1. No Single Sanity Scope Fits Every Team

When defining sanity, avoid vague phrases like "run important tests" or "check if the build looks fine." Such statements leave unclear:

- "Important" by what criteria?
- Fine at what level?
- Check only the modified feature or the whole system?
- Should integrations and side effects be checked?
- When a case is blocked, what is the conclusion?

A team convention might adopt the following interpretation:

> **Sanity testing is a targeted, time-boxed check scoped to a change; it confirms core behaviors of the impacted area and essential direct dependencies before deciding to move to broader testing.**

This is a sample definition for the team to discuss and tailor. A team may use another definition provided it is documented and applied consistently.

### 2.2. Sanity Is Not a Comprehensive Quality Certification

Sanity runs usually have a narrower scope and shorter duration than a full regression run. Accordingly:

- Sanity PASS means the selected conditions passed in the recorded build/environment.
- Sanity FAIL means an issue occurred within the tested scope or execution conditions requiring investigation.
- Sanity BLOCKED means execution or conclusion could not proceed due to missing conditions.
- Sanity PASS does not prove the entire feature, entire system, or all risks are safe.

Do not use sanity results to substitute for coverage reports or to hide unexecuted critical tests.

## 3. Why Does the Term Sanity Often Cause Confusion?

### 3.1. The Term Follows Multiple Traditions

In practice, teams may encounter these usages:

1. **Sanity as a narrow post-change check:** quickly verifying the recently modified area and its immediate neighborhood.
2. **Sanity as a new-build check:** confirming several core behaviors before continuing testing.
3. **Sanity near-synonymous with smoke:** some teams call the initial quick check sanity, even though other teams call it smoke.
4. **Sanity after a bug fix:** checking the related area after a developer fixes a defect; scope may overlap with confirmation testing.

These usages are not inherently wrong within an internal context, yet they cause confusion when switching teams, reading reports, working with partners, or aggregating metrics without a glossary.

### 3.2. Do Not Argue Over Labels Alone

Instead of asking "is sanity really smoke?", ask:

- What event triggers this run?
- What does it need to confirm?
- Which test cases are executed?
- Which components are in scope?
- Does it need to check broad flows or side effects?
- After the run, what conclusions is the team allowed to draw?

If two people use the same word yet answer these differently, the problem is an unclear convention. Align on the execution content first, then lock in the name.

## 4. Distinguishing Sanity from Smoke, Confirmation, and Regression Testing

Test run purposes may sit close together while answering different questions. The table below uses a common reference convention; teams should adjust the glossary to their own organization.

| Run Type | Primary Question | Typical Scope | Trigger Timing | Decision Supported |
| --- | --- | --- | --- | --- |
| **Smoke testing** | Is the build stable enough to begin deeper testing? | Broad across core flows, yet shallow | After a new deploy/build or before a test cycle | Should the build be accepted to continue testing? |
| **Sanity testing** | Does the change/focus area behave reasonably at the required level? | Narrow and targeted to the change | After a change, new build, or localized fix | Can broader testing proceed in this area? |
| **Confirmation testing / retesting** | Has the specific defect been fixed? | Focused on the steps and conditions reproducing the defect | After a defect fix is available | Is the defect confirmed no longer reproducing under test conditions? |
| **Regression testing** | Did the change break previously working behavior? | Related areas and behaviors to protect | After code, config, data, or dependency changes | Are there unintended side effects in other areas? |

### 4.1. Smoke Testing: Is the Build Good Enough to Proceed?

Smoke tests are usually a relatively broad yet shallow set checking main flows and basic build usability. For example:

- The app starts and users can log in.
- The product catalog loads.
- The shopping cart can be opened.
- Checkout can be accessed.
- Key APIs respond according to basic contracts.

Smoke tests catch blatantly broken builds before the team invests time in deep testing. They typically do not inspect every rule of every feature in detail.

### 4.2. Sanity Testing: Does the Changed Part Make Sense?

Sanity tests usually focus on the specific change and the closest paths likely to be affected. After changing a shipping fee formula, the team might check:

- Boundary just below the threshold.
- Exact threshold.
- Just above the threshold.
- Relevant membership tier.
- One voucher scenario impacting net amount.

Sanity may run after smoke or follow a separate process depending on the team. If a new build cannot start, functional sanity cannot be concluded as PASS just because code review succeeded.

### 4.3. Confirmation Testing: Has the Specific Defect Been Fixed?

Confirmation testing (often called retesting) re-checks a reported defect. If the bug was "Gold customer with net amount exactly 400,000 is still charged a fee," confirmation testing must reproduce the exact conditions:

- Same Gold tier condition.
- Net amount exactly 400,000.
- Applicable policy version.
- Expected result is 0 fee per confirmed requirements.

If this test PASSES, it provides evidence that the specific defect no longer reproduces under those conditions. It does not prove other boundaries or areas are unaffected.

### 4.4. Regression Testing: Are There Side Effects Elsewhere?

Regression tests check behaviors that must continue working correctly after a change. For a shipping fee bug fix, regression may include:

- Standard below threshold still incurs a fee.
- Standard at threshold still gets free shipping.
- Gold below threshold still incurs a fee.
- Valid vouchers still apply properly.
- Totals match across checkout, order creation API, and invoices.
- Payment methods and delivery zones are not unintentionally affected.

Regression can be broad or risk-targeted. A narrow sanity run does not automatically replace regression.

### 4.5. Runs Can Overlap

One test case can serve different purposes. For instance, the Gold-at-threshold case:

- Is confirmation when reproducing the specific bug.
- Is sanity when selected to quickly check a pricing change.
- Is regression when protecting existing behavior across future fixes.

What changes the purpose is **the question the run is answering and the trigger context**, not just the name of the test case.

## 5. Building a Team Sanity Testing Glossary

A useful convention should be brief enough for everyone to remember, yet concrete enough to execute identically.

### 5.1. Seven Elements to Align On

| Element | Question to Decide | Example Convention |
| --- | --- | --- |
| **Trigger** | When must sanity run? | After a small change is deployed to a test environment or after a bug fix in team scope |
| **Purpose** | What is the run confirming? | Core behavior of the change works reasonably |
| **Scope** | What parts must be checked? | Recently changed feature and direct dependencies |
| **Depth** | How shallow or deep? | Core happy path, key boundaries, and select error cases by risk |
| **Time-box** | What is the expected duration? | Team agrees based on change size and risk, not a rigid number for every change |
| **Exit criteria** | What conditions end and conclude the run? | All mandatory cases PASS or BLOCKED/FAIL statuses are explicitly reported |
| **Ownership/report** | Who prepares, executes, reviews, and receives results? | Change owner collaborates with QA; report ties to build, environment, and test IDs |

### 5.2. Sample Glossary Template

A team might adopt a convention such as:

~~~text
Run name: Sanity

Purpose:
  Quickly verify core behaviors of the change and direct dependencies
  before moving to broader testing.

Triggers:
  - Build containing changes to a feature/component within team scope.
  - Bug fix deployed to the test environment.
  - Request for a targeted check after a configuration change.

Scope:
  - Test conditions directly attached to the change.
  - High-risk/boundary cases in the impacted area.
  - Key dependencies if touched by the change.

Not included by default:
  - Full regression suite.
  - Deep performance/security testing.
  - Validation of all user journeys.

Outcomes:
  PASS / FAIL / BLOCKED / NOT RUN / INCONCLUSIVE.

Minimum report:
  Build, environment, change ID, test IDs, results, evidence,
  related defects, and untested risks.
~~~

This is only a template. Teams must confirm it fits their actual workflow and responsibilities. Do not copy verbatim if your team's triggers or scope differ.

### 5.3. Document Exception Cases

A good convention also addresses non-standard situations:

- If the build is unstable or smoke fails, should sanity run?
- If the environment lacks a required dependency, how is it marked?
- If a change affects multiple components, how far does sanity expand?
- If a bug fix carries high financial or access-control risk, are separate confirmation and regression runs required?
- Who decides when the sanity time-box ends with cases still unexecuted?

Never unilaterally convert unexecuted cases to PASS just to close out a run.

## 6. Designing Sanity Scope by Change and Risk

Sanity should not be a fixed, unchanging checklist. It needs to be selected according to the change and risk.

### 6.1. Start from Change Impact

Before selecting tests, identify:

1. Which components, APIs, data, or rules changed?
2. Which requirements and acceptance criteria are involved?
3. Which direct dependencies may be affected?
4. Which failures carry the largest consequences?
5. Are there refactorings that could alter behavior?
6. Which environment and data are needed to establish conditions?

Without knowing what the change touches, sanity easily turns into a random run.

### 6.2. Prioritize Test Conditions

You can prioritize by:

- Severity if behavior is wrong.
- Likelihood of failure.
- Size and complexity of change.
- Defect history in that area.
- Early detectability via a small test.
- Execution cost and reproducibility.

For instance, pricing changes must prioritize boundaries, units, and totals; banner copy changes may prioritize display, responsiveness, and open/close behavior. Do not apply the same test set to every type of change.

### 6.3. Layered Scope

A practical selection approach:

| Layer | Content | Include in Sanity? |
| --- | --- | --- |
| **Core changed behavior** | Main behavior just modified | Almost always yes |
| **Critical boundaries** | High-consequence boundaries and scenarios | Yes when directly related |
| **Direct dependencies** | APIs, components, or data directly used by the change | Yes based on risk |
| **Adjacent behavior** | Nearby behaviors likely to be affected | Selectively |
| **Unrelated regression** | Areas not directly related | Usually left to regression suite |
| **Deep non-functional** | In-depth load, penetration, resilience | Run on dedicated plan/risk basis, not in sanity by default |

### 6.4. Time-Boxing Must Not Degrade Evidence Quality

Time-boxing prevents sanity runs from dragging indefinitely, yet is no excuse to skip high-risk cases and still report PASS. When time expires:

- Record executed cases and their results.
- Mark unexecuted cases as NOT RUN.
- Mark unexecutable cases as BLOCKED.
- State risks lacking evidence.
- Recommend continuing sanity, moving to regression, or escalating as appropriate.

Teams can agree on reference durations by change type, while allowing extensions when risk is high.

## 7. Applied Example: Changing Shipping Fee Rules

Suppose a retail system has approved rules:

- Standard gets free shipping when post-discount total is at least 500,000 VND.
- Gold gets free shipping when post-discount total is at least 400,000 VND.
- Below the threshold, the fee is 30,000 VND.

A change fixes a bug: Gold customers with net amount exactly 400,000 VND were still charged the fee.

### 7.1. Scoping the Change

| Field | Information |
| --- | --- |
| Change ID | CH-PRICE-17 |
| Defect | BUG-217 |
| Requirement | Gold gets free shipping at net amount ≥ 400,000 VND |
| Changed component | Shipping rule in pricing component |
| Direct dependencies | Membership tier, net amount after voucher |
| Risk | Wrong fee calculation, displayed total differs from order creation amount |

### 7.2. Targeted Sanity Suite

| Test ID | Condition | Expected | Selection Reason |
| --- | --- | --- | --- |
| SAN-PRICE-01 | Gold, net = 400,000 | Fee 0 | Exact defect point |
| SAN-PRICE-02 | Gold, net = 399,999 | Fee 30,000 | Lower boundary check |
| SAN-PRICE-03 | Gold, net = 400,001 | Fee 0 | Upper boundary check |
| SAN-PRICE-04 | Standard, net = 500,000 | Fee 0 | Ensure Standard branch unaffected |
| SAN-PRICE-05 | Gold, gross = 410,000, discount = 10,000 | Net 400,000, fee 0 | Check net calculation via voucher |

This sanity suite still does not cover every scenario. For example, it has not checked expired vouchers, multiple vouchers, delivery zones, order creation API, and invoices. Those items may belong to regression or supplemental tests depending on change impact.

### 7.3. Related Confirmation and Regression

| Purpose | Cases Run | Question Answered |
| --- | --- | --- |
| Confirmation | Exact reproduction Gold net 400,000 | Has BUG-217 been fixed? |
| Sanity | SAN-PRICE-01…05 | Do core pricing behavior and related branches make sense? |
| Regression | Checkout total, invoice, vouchers, shipping zones, payment handoff | Did the change break other related behaviors? |
| Smoke | Login, view product, open cart, enter checkout | Is the build stable enough to continue testing? |

One test can appear in multiple runs, but purpose and reporting must stay explicit. If only confirmation ran, do not write "regression complete."

## 8. Example After a Configuration or Dependency Change

Not every sanity run originates from code changes. Suppose the team changes the Promotion Service URL or enables a feature flag for a customer segment.

Sanity can check:

1. The application reads the new configuration.
2. The pricing component calls the right dependency or route.
3. Valid vouchers are processed properly.
4. Invalid vouchers return status per contract.
5. Responses and totals do not change unexpectedly.

If the change touches networking, authentication, or external contracts, testing may require integration tests rather than unit/component tests alone. A sanity run is **a chosen purpose and scope**, not a fixed technical test level.

## 9. Sanity Testing Execution Workflow

### Step 1 — Receive Change Information

Gather change ID, defect ID if any, build/version, changed components, requirements, owner, and deployment notes. If it is unclear what the change touches, ask the implementer or Tech Lead before selecting tests.

### Step 2 — Define the Run Objective

Write a brief statement:

> "This sanity run confirms that the pricing component calculates Gold shipping fee based on net amount at the new threshold without altering the Standard branch."

The objective must be concrete enough to identify relevant tests.

### Step 3 — Select Test Conditions and Test Cases

Prioritize newly changed behavior, key boundaries, and direct dependencies. Distinguish mandatory cases from optional cases to run if time permits, along with reasons.

### Step 4 — Prepare Build, Data, and Environment

Record:

- Build/commit or version.
- Environment and configuration/feature flags.
- Customer data, membership tiers, vouchers, states.
- Real dependencies, mocks, stubs, or sandboxes.
- Reset/cleanup conditions and execution permissions.

If the environment lacks necessary conditions, do not assume results will match production.

### Step 5 — Execute and Save Evidence

Run tests in a logical sequence. Record actual results, expected results, request/trace IDs, logs, screenshots, or required data. If a test fails, pause or expand per team triage rules; do not skip failures simply because the run is time-boxed.

### Step 6 — Classify Outcomes

| Status | Meaning | Action |
| --- | --- | --- |
| **PASS** | Test ran and met oracle | Save evidence, continue per plan |
| **FAIL** | Actual differed from expected under valid conditions | Log defect or investigate root cause |
| **BLOCKED** | Could not execute due to environment, data, permissions, or dependencies | Log blocker, owner, and risk |
| **NOT RUN** | Not executed in this run | State reason and impact |
| **INCONCLUSIVE** | Ran, yet evidence/oracle insufficient to conclude | Clarify requirements or redesign check |

### Step 7 — Report Bounded Conclusions

The conclusion should state:

- Build, environment, and change tested.
- Counts of PASS/FAIL/BLOCKED/NOT RUN/INCONCLUSIVE.
- New or reproduced defects.
- Untested areas and residual risks.
- Recommended next step: proceed to regression, fix bug, wait for environment, or halt rollout.

Do not conclude "build is good" if sanity only checked one component.

## 10. Manual and Automated Sanity Testing

### 10.1. When to Automate?

Sanity tests are good candidates for automation when:

- Conditions and oracles are stable.
- Tests run frequently after each build/change.
- Data can be safely created and cleaned up.
- Repeated manual execution takes significant time.
- Clear evidence and results can be captured from the runner.

For example, shipping fee boundary cases or API contract checks can run automatically in the pipeline after deploying to the test environment.

### 10.2. When to Execute Manually?

Manual sanity is useful when:

- The change is new, unstable, and benefits from exploratory checking.
- UI/content requires visual evaluation.
- Environment or data cannot easily be automated.
- Quick verification of behavior lacking reliable automation is needed.
- The tester needs to observe the flow and ask follow-up questions.

Manual does not mean undisciplined: test objectives, data, steps, expected results, and minimal evidence are still required.

### 10.3. Combining Both Approaches

A team can automate core sanity cases in CI/CD, followed by a tester performing a narrow exploratory pass on the changed area. Reports must distinguish:

- Automated sanity: test IDs, pipeline run, build, and results.
- Manual sanity: executor, device/browser, steps performed, and evidence.

Do not merge both groups into a single PASS status if mandatory tests remain unexecuted.

## 11. Decision Rules After Sanity

Sanity is one signal in testing decisions, not an automatic license to release.

### 11.1. Sample Decision Table

| Outcome | Situation | Handling |
| --- | --- | --- |
| All mandatory cases PASS | Sanity goal met, no severe issues | Proceed to planned regression/testing |
| Severe FAIL | Core behavior wrong or high risk | Halt related scope, log defect, investigate |
| Unexplained FAIL | Could be product, test, or environment | Triage; do not unilaterally turn into PASS |
| BLOCKED present | Missing dependency or data | Restore condition or get authorized risk evaluation |
| NOT RUN present | Time-box expired or insufficient resources | State gap; decide whether to continue running |
| INCONCLUSIVE present | Unclear oracle or conflicting evidence | Clarify basis, do not conclude pass |

### 11.2. What Can a Sanity PASS Authorize?

By team convention, a sanity PASS typically allows:

- Moving on to regression or deeper testing.
- Advancing the build to UAT/acceptance if other conditions are ready.
- Proceeding to the next rollout step when separate gates and monitoring are in place.

A sanity PASS does not automatically authorize:

- Skipping mandatory regression.
- Closing a defect just because a different case passed.
- Claiming all requirements were tested.
- Releasing a high-risk feature while critical tests remain BLOCKED.

### 11.3. Who Decides?

QA/testers report results and risks. The change owner, Product Owner, release manager, or organizationally designated role decides next steps per process. For severe bugs, security issues, or financial risks, escalate per policy instead of letting the sanity executor accept the risk alone.

## 12. Sanity Testing Report Template

~~~text
Run ID: SAN-2026-041
Change ID: CH-PRICE-17
Related Defect: BUG-217
Build: 2.4.2
Environment: Staging
Objective:
  Confirm Gold shipping fee at net 400,000 VND threshold
  and directly related conditions.

In Scope:
  - SAN-PRICE-01 ... SAN-PRICE-05
  - Pricing component and quote API

Out of Scope:
  - Full checkout regression
  - Performance testing
  - Production payment provider

Results:
  PASS: 4
  FAIL: 1
  BLOCKED: 0
  NOT RUN: 0
  INCONCLUSIVE: 0

Defects:
  BUG-221 - Standard incorrectly given free shipping at 499,999 VND

Evidence:
  - Pipeline run / request IDs / sanitized responses

Conclusion:
  Sanity FAIL. Do not advance to the next gate for pricing
  until BUG-221 is analyzed and addressed.

Remaining Risks:
  Invoice and delivery zone regression not yet executed.

Executed by / Timestamp:
  QA owner / timestamp with timezone
~~~

These IDs and numbers are examples only. Actual reports must link to real artifacts and omit unnecessary secrets or personal data.

## 13. Common Mistakes

| Mistake | Consequence | Better Practice |
| --- | --- | --- |
| Everyone interprets sanity differently | Misaligned results and expectations | Write a shared glossary with trigger/scope/exit criteria |
| Calling sanity smoke without distinction | Unclear whether build gate or change-focused check | Describe purpose, scope, and supported decision |
| Using sanity in place of regression | Side effects in other areas may be missed | Run regression per change impact and risk |
| Re-running only the bug and calling it full sanity | Scope too narrow yet reported too broadly | Clearly label confirmation/retest and limitations |
| Sanity without test IDs or evidence | Cannot reproduce or audit | Save build, tests, actual/expected, and artifacts |
| Marking all PASS when time-box ends | Hides unexecuted tests | Use NOT RUN/BLOCKED and state risks |
| Running the exact same sanity suite for every change | Excess or missing tests for context | Select tests based on change impact |
| Sanity PASS treated as safe to release | Overgeneralizes conclusions beyond evidence | Combine smoke, regression, acceptance, release readiness, and monitoring |
| Ignoring the environment | May mistake environment errors for defects | Record config, dependencies, and data |
| Automating purely for speed | Tests become flaky or have weak oracles | Automate when objectives, data, and assertions are stable |

## 14. How to Align on Sanity in a Team Workshop

An alignment session can be short or long depending on how much definitions diverge. Include QA, developers, product owner, and release/operations managers if required by process.

### Step 1 — Collect Current Usages

Ask each member:

- When you hear "run sanity," what do you do?
- What event triggers you to run it?
- What report do you expect afterward?
- Are there recent examples where differing understandings caused trouble?

Record differences without immediately judging right or wrong.

### Step 2 — Align on the Primary Purpose

Pick an answer to the question:

> "After a sanity run, what does the team need to know to decide the next testing step?"

If the answer is "can we start testing the build?", the team may be describing smoke. If "is a specific bug fixed?", that is confirmation. If "does the recently changed area behave reasonably?", that aligns with change-focused sanity.

### Step 3 — Lock Down Boundaries and Triggers

Document:

- Which new builds, bug fixes, config changes, or deployments trigger it.
- Which components and dependencies are in scope.
- Mandatory test conditions.
- Tests deferred to regression or deeper testing.

### Step 4 — Lock Down Reporting and Decision Rights

Agree on statuses, templates, evidence storage, recipients, and who decides next steps. Clarify how BLOCKED/NOT RUN tests impact the gate.

### Step 5 — Pilot the Convention on a Real Change

Pick a recent change, apply the new definition, and observe duration and defect-detection effectiveness. If too broad or too narrow, adjust based on evidence.

### Step 6 — Publish and Review

Place the glossary where the team regularly consults it, such as the test strategy or working agreement. Review it when architecture, pipelines, or release processes change.

## 15. Practice Exercises

### Exercise 1 — Distinguishing Run Purposes

Label as **SMOKE**, **SANITY**, **CONFIRMATION**, or **REGRESSION**:

1. After deployment, check login, viewing products, opening cart, and entering checkout.
2. After fixing the Gold fee bug, reproduce exact net amount 400,000 VND.
3. After a pricing change, check Gold at three boundary values and Standard at the relevant threshold.
4. After a pricing change, check that totals on invoices and payment APIs are unaffected.

**Hint:** (1) Smoke; (2) Confirmation; (3) Sanity under change-focused convention; (4) Regression.

### Exercise 2 — Spotting Ambiguous Definitions

A ticket says: "Run sanity before merge." List at least five pieces of information needing clarification.

**Hint:** Is the trigger pre-merge or post-deploy? Is the goal checking the build or the change? Which test IDs? Which environment? Who runs it? What dependencies exist? What are exit criteria? How are BLOCKED results handled? Does the merge gate require other tests?

### Exercise 3 — Choosing Sanity Scope by Change

A change only updates how order status labels are displayed. Propose sanity tests and identify tests not needed by default in this run.

**Hint:** Check labels for main statuses, pending/error statuses, responsiveness, and clear wording; check status mapping from API if affected. Do not run the entire performance suite or full payment flows by default if unimpacted.

### Exercise 4 — Handling Incomplete Results

Sanity has 4 mandatory tests: 3 PASS, 1 BLOCKED because the voucher sandbox service is down. Can you report "Sanity PASS"?

**Hint:** No. Report 3 PASS, 1 BLOCKED, state the impacted objective and unverified risk. Authorized stakeholders decide whether other testing can partially proceed or must wait for the dependency.

### Exercise 5 — Writing a Team Glossary

Draft a short sanity testing convention for your team covering trigger, purpose, scope, depth, time-box, exit criteria, and owner.

**Hint:** The definition should be clear enough for two independent members to pick roughly similar scopes for the same change. Test it against a real change to verify consistency.

### Exercise 6 — Evaluating a Sanity Report

Report: "Sanity passed. All good." No build, test IDs, environment, or evidence.

List at least six pieces of information to add and one conclusion readers are not yet allowed to draw.

**Hint:** Needs build, change ID, objective, scope, test IDs, status counts, actual/expected, evidence, executor, and remaining risks. Readers cannot conclude full regression or the whole system passed.

## 16. Sanity Testing Checklist

- [ ] Team has a glossary clearly defining sanity and distinguishing it from smoke, confirmation, and regression.
- [ ] Every run has a specific trigger and objective.
- [ ] Scope is selected by change impact and risk.
- [ ] Mandatory test conditions/cases have IDs and oracles.
- [ ] Build, environment, configuration, and data are recorded.
- [ ] Real/mock/sandbox dependencies are described when affecting evidence.
- [ ] Time-boxing does not cause unexecuted tests to be marked PASS.
- [ ] PASS, FAIL, BLOCKED, NOT RUN, and INCONCLUSIVE are distinguished.
- [ ] Evidence and related defects are traceable.
- [ ] Conclusions do not exceed the tested scope.
- [ ] Regression and deeper tests remain planned according to risk.
- [ ] Authorized owner decides next steps and accepted risks.
- [ ] Glossary is reviewed when processes or architecture change.

## 17. Key Takeaways

**Sanity testing has no single universal operational meaning shared identically by every team.** Some use it for narrow change-focused checks, others close to smoke or preliminary post-fix checks. That makes agreeing on an internal glossary far more important than debating terminology.

A clear sanity convention specifies trigger, purpose, scope, depth, time-box, exit criteria, owner, and reporting format. Distinguish sanity from smoke (is the build stable enough for further testing?), confirmation (is the specific defect fixed?), and regression (did the change cause side effects?). Results only prove the conditions executed against recorded oracles and environments. **Using each run purpose within its proper role and limits helps teams collaborate better, make grounded decisions, and avoid false security beyond the evidence.**