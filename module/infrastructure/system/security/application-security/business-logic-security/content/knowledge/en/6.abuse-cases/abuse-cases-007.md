# Abuse case prioritization

## 1. Prioritization is a risk-treatment decision, not just severity labeling

A development team may uncover dozens of ways to abuse business logic: tampering with prices at checkout, reading another tenant's records, re-claiming promotions, issuing duplicate refunds, or altering configuration to skip an approval step. Remediation capacity is always finite, so you need to know which cases must be blocked first, which require immediate investigation, and which can enter a time-bound plan.

**Abuse case prioritization** is the practice of ordering abuse situations by risk and urgency of action within a specific context. The output is not merely a score. It must identify:

- Which situations require action first and why.
- What evidence supports the assessment and what remains unknown.
- Immediate mitigations and root-cause fixes.
- Who owns it, when it will be reassessed, and which criteria allow closure.

In the **Abuse Cases** chapter of the **Business Logic Security** module, prioritization must anchor on assets and business invariants. Issues involving state machines, object-level authorization, transactions, or idempotency matter for prioritization only when linked to a business outcome that can be broken.

After this lesson, you should be able to:

- Write abuse cases concretely enough to compare risk.
- Assess impact, exploitability, and abuse scale without conflating factors.
- Handle missing evidence or unclear policy.
- Use a scoring scale as a supporting tool alongside escalation rules.
- Select risk-reduction measures and define completion evidence.

## 2. The unit of prioritization is a plausible prohibited outcome

A title like "API lacks validation" is too broad to evaluate. Describe the specific actor, conditions, and impact.

For example:

~~~text
Actor:
  Authenticated customer owning a shopping cart.

Valid flow:
  Select items, view price, confirm, and pay.

Deviation:
  Server takes the client-sent total as the amount to collect.

Prohibited outcome:
  Customer pays less than the policy-accepted price yet receives full goods.

Invariant:
  Granted value must match the payment obligation determined by the server.

Evidence:
  Test case succeeds in creating an order whose item value differs from the payable amount.
~~~

This description distinguishes a price-display bug from a path that causes real asset loss. It also tells you to check payment collection and fulfillment, not just the order-creation endpoint's response.

### 2.1. Separate confirmed issues, hypotheses, and policy gaps

| Status | Meaning | Required action |
| --- | --- | --- |
| Confirmed | Evidence exists of a path reaching an outcome violating a defined rule | Prioritize risk reduction and remediation |
| Plausible hypothesis | Suspected path exists but one link lacks confirmation | Prioritize verification based on potential impact |
| Unclear policy | No agreement yet on what is prohibited or permitted | Clarify with the business owner |
| Prevented within test scope | Control genuinely blocks the described outcome | Record evidence, define scope, and check related paths |

Do not call behavior fraud merely because the engineering team dislikes its outcome. If a campaign has not defined how many times one person may claim it, clarify the rule before concluding the system violates that rule.

Conversely, a single missing detail should not bury a high-consequence hypothesis at the bottom of the backlog. You can prioritize investigation or limit exposure before completing diagnosis.

### 2.2. Avoid double-counting the same risk

Three endpoints that all omit refund-budget checks may be three entry points to one shared root cause. Keep each path for testing, yet do not automatically triple-count the exact same loss.

Conversely, two bugs that look similar may affect different assets. Reading another customer's address and transferring funds from another customer's wallet may both involve object checks, yet their impact and recoverability differ.

A useful structure is:

~~~text
Shared risk or invariant
  -> abuse paths
  -> specific actors and conditions
  -> shared controls and path-specific controls
  -> test evidence per path
~~~

This grouping helps choose a fix point with broad impact while avoiding missing legacy endpoints, batch jobs, workers, or admin tools.

## 3. Start with assets and business impact

Impact must be described in terms of outcomes, not only technical bug names.

| Asset or obligation | Impact to evaluate | Guiding questions |
| --- | --- | --- |
| Money and balances | Monetary loss, unauthorized spending power, over-refunding entitlements | Are there per-transaction limits and aggregate limits? |
| Inventory or service capacity | Hoarding, overselling, locking out other users | How long and how much can one actor hold resources? |
| Personal data or tenant data | Unauthorized access, export, or usage | Which data, how many subjects, can it be recalled? |
| Approvals and admin privileges | Self-approval, privilege expansion, modifying grant conditions | Can one change turn into many subsequent wrong decisions? |
| Promotions and rewards | Duplicate issuance, budget overrun, converting perks to cash out of policy | Can benefits be transferred or withdrawn? |
| Workflows and service quality | Step skipping, backlog buildup, slowing critical jobs | Is scope a single user or shared resources? |
| Evidence and reconciliation | Masking activity, falsifying history, unexplainable balances | Is there an independent source for detection and recovery? |

Do not force every impact into a monetary figure without basis. A data disclosure cannot be treated as minor merely because no dollar figure is attached. Similarly, ability to alter ledgers and evidence can undermine many other controls.

### 3.1. Use grounded scenarios, not the largest imaginary consequence

Every impact description should show the causal chain:

~~~text
weakness
  -> action the actor can take
  -> broken decision or invariant
  -> affected asset and scope
~~~

For example, "can modify a field value" does not prove full system takeover. You need to know where the field is used, whether downstream checks exist, and whether a final effect can be produced.

Similarly, a request creating a pending record does not prove money moved. Yet if that record is authoritative input to a payout worker that performs no re-validation, evaluate the entire chain.

### 3.2. Single-occurrence impact and cumulative impact

A 100,000 VND discrepancy can become significant if repeatable across many accounts or transactions. A small inventory hold can become serious when automated and sustained.

Record separately:

- Impact of a single successful occurrence.
- Aggregate limits per object, account, tenant, or campaign.
- Repeatability and multi-actor coordination.
- Time window before controls actually halt effects.
- Ability to detect, halt, and recover.

A limit existing only in the UI or documentation does not count as an enforced limit.

## 4. Distinguish exploitability, scale, and urgency

These three factors are easily conflated.

### 4.1. Exploitability

Identify where the actor starts and what preconditions are needed:

- Unauthenticated guest, authenticated customer, employee, or administrator?
- Requires a real transaction, balance, approved record, or an assigned permission?
- Requires hard-to-obtain information, a narrow concurrency window, or multi-party coordination?
- Has the outcome been reproduced reliably, or is it still inferred?
- Does an existing control block a mandatory step?

Exploitability must be assessed **for the stated actor**. If the actor is a configuration editor who can publish directly, do not downgrade severity merely because few people hold that role. Role scarcity and account-takeover risk are supplementary exposure facts; they do not make intentional actions by the privilege holder themselves hard to perform.

Likewise, strong authentication makes account takeover harder. It does not stop a legitimate account holder from abusing their own permissions.

### 4.2. Scale or amplification potential

After the first success, how far can the actor repeat it?

- Restricted to one object or accessible across many objects?
- Within a single tenant or across multiple tenants?
- Automatable?
- Do new request keys or new accounts unlock additional benefits?
- Is there an actual hard budget, hold, or uniqueness constraint?
- Do policy changes continue affecting future transactions?

Rate limiting can slow velocity without necessarily reducing total extracted benefits. Over long windows or across multiple actors, re-examine the real effectiveness of that limit.

### 4.3. Urgency

Urgency concerns when action is needed:

- Is impact actively occurring or only potential?
- Is the flow already exposed to the relevant actors?
- Is an upcoming campaign or release about to widen exposure?
- How long do temporary controls remain effective?
- If delayed, will losses accumulate or become unrecoverable?

A critical flaw in an unlaunched feature can still block release. A lower-scoring flaw causing ongoing continuous impact may require immediate operational action first.

Do not reduce urgency to a vague impression like "sounds dangerous." State the event or timing that alters the need for action.

## 5. Evaluate existing controls before concluding residual risk

An abuse case should specify which controls genuinely break the abuse chain and which only aid visibility.

| Control | What it can reduce | What must not be assumed automatically |
| --- | --- | --- |
| Object-level authorization | Blocks actors lacking an appropriate relationship | Legitimate owners cannot abuse |
| Guarded state machine | Blocks invalid steps or ordering | Totals or quantities are always accurate |
| Atomic budget constraints | Prevents multiple requests from exceeding limits together | All credit sources or pricing decisions are accurate |
| Idempotency key | Prevents resending the same intent within key scope | A new key cannot reuse the entitlement |
| Business uniqueness | Prevents duplicating a single decision or effect | Sum of distinct decisions stays within budget |
| Rate limiting | Reduces velocity within applied scope | Total impact is small or multiple accounts do not exist |
| Logs and alerts | Improves detection and investigation | Effects are blocked before occurring |
| Reconciliation and adjustments | Helps detect and recover discrepancies in some cases | Every loss is recoverable |

A control counts only within its verified scope. If the main controller checks permissions while batch jobs and workers do not, do not mark the whole abuse case as prevented.

### 5.1. Clarify usage of initial risk and residual risk

Teams may use different terms. In this lesson:

- **Initial risk:** assessment along the described abuse path and scope prior to factoring in the mitigations under consideration.
- **Residual risk:** assessment after factoring in existing controls or deployed mitigations, backed by effectiveness evidence.

State the baseline explicitly. Do not compare one flaw evaluated without controls against another evaluated after full controls and treat the two scores as equivalent.

Planned mitigations do not reduce actual risk yet. After deployment, verify both primary paths and potential bypass paths before updating the assessment.

### 5.2. Avoid double-counting one benefit

If rate limits primarily reduce expansion velocity, reflect that effect in scale or impact window. Do not also deduct from exploitability if the actor can still easily achieve the first success.

If tenant checks bound data scope, update the impact scope accordingly. Do not both treat it as fully blocked and keep using the same fact to shrink every other component.

If a control genuinely blocks every mandatory link in the described situation, record its status as prevented within that scope. Do not keep it open just to assign a low score.

## 6. An illustrative scoring rubric for workshops

The scale below is defined by this lesson to illustrate comparison. It is not a mandatory standard and does not represent loss probability.

Use three components:

- `I`: severity of impact within the described baseline scope.
- `E`: ease of execution for the stated actor and conditions.
- `A`: amplification potential beyond a single success.

Each component ranges from 1 to 4:

| Level | I — impact | E — exploitability | A — amplification |
| --- | --- | --- | --- |
| 1 | Narrow effect, minor consequence in context, verified recovery path | Requires multiple identified hard-to-meet conditions | Blocked at a single object or single effect by hard limits |
| 2 | Noticeable bounded loss or disruption | Requires some uncommon conditions | Repeatable yet capped by a small enforced aggregate limit |
| 3 | Significant loss or breaks a critical rule | Practical conditions, achievable via a feasible sequence or race | Repeatable across multiple objects within a sizable scope or window |
| 4 | Very severe consequences under agreed asset criteria | Direct, reliable action with few obstacles for the stated actor | Broad expansion, multi-scope, or changes impacting future transactions |

Product-specific criteria must be added. "Minor" and "significant" need concrete examples understood identically by asset owners; the same monetary threshold cannot apply to every organization.

To avoid double counting, `I` evaluates the nature and severity within baseline scope; `A` evaluates scaling beyond that success. If a team already folded full scale into `I`, adjust the rubric rather than adding the same impact again into `A`.

A ranking helper formula:

~~~text
S = 3 × I + 2 × E + A
~~~

Scores range from 6 to 24. The weights reflect an illustrative choice that impact carries greater weight than the other two factors. An organization may choose differently, provided it documents and applies the choice consistently.

### 6.1. Scores have no quantitative meaning outside their design

A score of 24 does not mean twice as dangerous as 12. Nor does a one-point difference prove two items belong in different remediation batches.

Do not convert ordinal scores directly into expected monetary loss. Estimating expected loss requires grounded data on frequency, scope, and value; a 1–4 table does not supply those inputs.

Do not use decimal digits to create an illusion of precision. When two cases sit close together, return to the causal chain, assets, exposure, and evidence.

### 6.2. Escalation rules applied outside the score

Conditions may require immediate action regardless of calculated rank:

- Severe impact is actively occurring or credible indicators require immediate containment.
- An easy path is open to critical assets with no effective barrier.
- An upcoming release will substantially widen exposure.
- Evidence or control capability is being lost.
- A temporary mitigation is about to expire while the underlying risk remains unaddressed.

These conditions must be checked, recorded, and assigned owners. Do not automatically escalate every issue merely because it contains the words "money" or "admin."

## 7. Example ranking of a set of abuse cases

All situations below are **hypothetical examples for a commercial Java application**, not inspection results of a real system. Assume the relevant flows are evaluated ahead of a release; there is no evidence of active exploitation outside the test environment.

The team agreed on an asset rubric and gathered the following evidence:

| ID | Situation and key evidence | I | E | A | S |
| --- | --- | ---: | ---: | ---: | ---: |
| AC-01 | Checkout accepts client total; testing confirms downstream path uses that number to set payment obligations for high-value goods | 4 | 4 | 4 | 24 |
| AC-02 | File endpoint allows reading documents across tenants; conditions for obtaining out-of-scope references verified via a related flow | 4 | 3 | 4 | 22 |
| AC-03 | Two spend commands on the same wallet both exceed available balance; concurrency test confirms; wallet scope and value are bounded yet repeatable across many objects | 3 | 3 | 3 | 18 |
| AC-04 | Config editor can directly raise approval thresholds despite policy requiring independent approval; change affects future decisions | 4 | 4 | 4 | 24 |
| AC-05 | Promotions can be claimed repeatedly via multiple accounts, but eligible-subject definition and some barriers remain unclear | Pending | Pending | Pending | 12–21, provisional |
| AC-06 | Account with export permission can create multiple jobs slowing the shared queue; load test confirms bounded disruption | 2 | 4 | 3 | 17 |

For AC-05, the 12–21 range reflects only two hypothetical scenarios:

~~~text
Low scenario:  I=2, E=2, A=2 -> S=12
High scenario: I=3, E=4, A=4 -> S=21
~~~

This range does not confirm a policy violation exists. It highlights which questions could change prioritization decisions. Do not take an average and treat the risk as understood.

### 7.1. Why is AC-04 not downgraded just because admin privileges are needed?

The actor in the situation is someone who already holds config-editing permission. For that actor, the action is direct and easy. Thinking only of an external attacker needing account takeover overlooks abuse by legitimately authorized insiders.

Strong authentication or login logs may help, yet they do not replace independent approval for policy changes when that rule is mandatory.

### 7.2. Why must AC-03 inspect the ledger rather than just two responses?

A wallet has 1,000,000 VND available, and two commands simultaneously request spending 700,000 VND. If both succeed, total granted spend is 1,400,000 VND, exceeding initial availability by 400,000 VND.

The 400,000 VND figure is the over-disbursed spend entitlement in the example, not yet a complete description of financial harm. If a lost update happens at the source while both recipients are credited, ledger discrepancy may take a different shape.

Check balances, ledger entries, holds, and payout effects. Two HTTP success codes alone are insufficient to conclude the exact mechanism or loss amount.

### 7.3. Choosing remediation batches

An illustrative decision might be:

- AC-01, AC-02, and AC-04 must be blocked or remediated with evidence before opening the related flows.
- AC-03 is also a release blocker for the payout feature, despite scoring lower than some other cases.
- AC-06 gets a concrete remediation plan; deferral is allowed only if the owner accepts the residual risk and real exposure lies within verified bounds.
- AC-05 gets a task to clarify policy and verify high-impact conditions, rather than being forgotten because it lacks an exact score.

Ordering within the same batch may depend on which fix blocks multiple abuse paths, technical dependencies, and safe deployability. Fix cost helps organize execution; it does not make risk lower.

## 8. Separate priority levels from work status

Illustrative labels can be used:

| Label | Action meaning |
| --- | --- |
| P0 | Requires urgent action per confirmed conditions, prioritizing stopping impact and containing the situation |
| P1 | High risk requiring resolution before a decision milestone such as enabling or releasing related flows |
| P2 | Has a concrete plan, owner, deadline, and reassessment conditions |
| P3 | Low residual risk within evidenced scope, or monitored with clear reopening criteria |

These are lesson conventions, not SLA commitments applicable to every team. Organizations must define their own response practices and timelines.

Statuses such as newly discovered, investigating, fixing, pending deployment, or verified form a separate axis. An item blocked on dependencies can still be P1; never downgrade priority merely because it is hard to fix.

A merged PR not yet deployed does not necessarily reduce risk. A deployed fix without verifying bypass paths is likewise insufficient for closure.

## 9. Manage evidence confidence separately

Confidence can be recorded with descriptions such as:

- Reproduced through to final effect in a representative environment.
- Partially proved chain, with one condition remaining to verify.
- Inferred from design or code, without execution tests yet.
- Policy or data scope unclear.

Do not multiply risk scores by a small factor merely because full evidence is missing. That easily pushes a high-consequence hypothesis to the bottom precisely when it needs investigation.

Instead, retain the assumptions and create a bounded verification task:

~~~text
Decision question:
  Does the worker re-check the total amount before charging?

Why it matters:
  If yes, impact may stop at an invalid record.
  If no, the path issuing goods under wrong payment obligations stays open.

How to verify:
  End-to-end test using test data and a simulated payment system.

Results to record:
  Facts observed, scope checked, and effect on the assessment.
~~~

Prioritize investigating questions that could substantially alter treatment decisions. Do not run a lengthy study of every detail when sufficient evidence already justifies blocking a serious impact path.

## 10. Select mitigations by abuse chain and root cause

Proper prioritization followed by surface-level patches will not reduce risk as expected. For each case, separate three categories of work.

### 10.1. Prevent or bound immediate impact

Depending on context, you can:

- Keep affected effect-creating flows closed or temporarily paused.
- Restrict which actors or object scopes may use the feature.
- Route certain decisions through an authoritative review workflow.
- Enforce hard budgets or limits at write points.
- Disable a dangerous configuration or unnecessary permission.

Measures must sit on the authoritative path. Hiding buttons, adding frontend warnings, or asking users not to send concurrent requests are not sufficient barriers for a critical invariant.

Check impact on legitimate users and in-flight flows. For instance, halting new refund commands should not break verifying outcomes of already-submitted commands.

Temporary measures require an owner, scope, expiration, and retirement criteria. If a protective feature flag gets turned back on, risk can revert to its previous level.

### 10.2. Fix the mechanism breaking the invariant

| Root-cause group | Fix direction to consider |
| --- | --- |
| Client-decided price or entitlement | Compute or lock server-side, bind content and scope |
| Broken object-level authorization | Enforce tenant, relationship, action, and returned-data checks |
| Skipping approval steps | State machine and decisions bound to exact content version |
| Budget contention | Atomically reserve or deduct entitlements on shared state |
| Retries causing extra effects | Idempotency combined with business uniqueness and aggregate budgets |
| Admin privilege abuse | Permission scoping, separation of duties, and policy-change controls |
| Resource exhaustion | Cost-based budgets, concurrency caps, and duration limits |
| Unknown external outcomes | Stable command IDs, pending states, reconciliation, and duplicate handling |

Do not pick solutions solely from a bug name. "Duplicate request" may mean retrying one intent or submitting distinct intents consuming the same budget. The two situations require different additional constraints.

### 10.3. Verify residual risk and needed recovery

After fixing, gaps may still remain:

- Other API paths or workers not yet sharing the control.
- Bad data created beforehand.
- External commands with unresolved outcomes.
- Propagation delay for permission or policy changes.
- Subject scopes not covered by current limits.
- Controls causing false positives requiring tuning.

Distinguish preventing new bugs from repairing past consequences. Code changes do not automatically rebalance ledgers, recall exported data, or handle externally succeeded commands.

## 11. What must completion evidence prove?

A remediation task should have completion criteria written before coding begins.

| Abuse case | Evidence blocking the abuse path | Additional areas to check |
| --- | --- | --- |
| AC-01: client price | Order total and snapshot are server-determined; client data cannot expand benefits | Discounts, address changes, stale quotes, and other order-creation paths |
| AC-02: cross-tenant | Unrelated actor cannot read files or data via affected path | Listings, caches, download links, batches, and notifications |
| AC-03: concurrent spend | Concurrency tests prevent new spend entitlements from exceeding budget | Multi-instance, retries, holds, and other write paths |
| AC-04: threshold change | Content cannot go live without independent policy approval | Post-approval edits, legacy background versions, rollbacks, and emergency permissions |
| AC-06: report export | Resource budgets enforced across multiple jobs and actors within scope | Running jobs, cancellations, timeouts, and per-report-type costs |

A useful evidence package typically records:

- Application version and relevant configuration.
- Actors, relationships, and test conditions.
- Scope of APIs, jobs, or services tested.
- Observed invariants and final states.
- Remaining assumptions or limitations.
- Post-mitigation risk assessment.

For Java applications, mocked repositories can verify a logic branch yet do not prove database locks, uniqueness, or rollbacks. Transaction-dependent risks require integration tests with proper storage semantics.

A valuable test case must reach the exact prohibited outcome. For double-spend, inspect balances, holds, and ledger entries after transactions, rather than merely asserting an exception was thrown.

Do not expand testing endlessly once evidence suffices for the decision scope. If a new path or flawed assumption emerges, update scope and verify the affected part.

### 11.1. Examples of updating risk after mitigation

- AC-01 hides only the price field in the UI: the API path remains intact, giving no basis to lower risk.
- AC-03 adds an in-JVM lock while production runs multiple instances: contention handling is not yet proved.
- AC-04 adds only configuration-change logging: improves investigation without blocking self-expansion of authority.
- AC-06 enforces cost budgets and concurrency caps on shared workers: scale or residual impact can be updated per measured results.

If the described path is fully blocked, record that with evidence instead of arbitrarily setting every component to 1. Other unverified risks must still be tracked separately.

## 12. Ordering execution within the same priority group

Among items that must all be resolved before release, consider:

1. Which mitigation immediately stops the largest impact path?
2. Which fix point protects multiple paths sharing the same root cause?
3. Are there dependencies that must land first for controls to take effect?
4. Which change is safest to deploy, observe, and roll back?
5. Which part needs early clarification to avoid building against the wrong policy?

For example, fixing a shared object-authorization mechanism can protect many endpoints. Still, check paths that bypass the shared mechanism. Creating a helper check function does not prove every caller invokes it.

For race conditions, introducing an authoritative budget-reservation primitive can be more valuable than scattering pre-write checks across individual controllers.

A quick fix should not be prioritized merely because it closes many tickets. Evaluate the number of abuse paths closed and actual risk reduced.

### 12.1. Implementation cost and risk are two separate axes

A time-consuming task can still be high priority. Until fixed, an explicit decision is needed: restrict exposure, delay opening the flow, or accept residual risk under proper authority.

Do not downgrade severity just to fit a sprint plan. Conversely, do not ignore a mitigation's impact on legitimate operations. Decisions should present options with impacts and evidence so asset owners choose on solid grounds.

If multiple risks decrease only when a shared change ships, track that dependency. Partial merges are insufficient to declare everything safe.

## 13. Prioritization records and reassessment triggers

A self-contained record may include:

| Field | Content to record |
| --- | --- |
| ID and title | Prohibited outcome, not just technical bug name |
| Asset and owner | Who holds responsibility for deciding on consequences |
| Actor and conditions | Initial permissions, relationships, resources, or required facts |
| Flow and deviation | Valid chain, abuse path, and broken invariant |
| Exposure scope | Whether feature is live, tenants, objects, and time window |
| Evidence | What is confirmed, what assumptions remain |
| Existing controls | Which controls block, limit, or only detect |
| Assessment | Components, rationale, uncertainty range, and escalation rules |
| Plan | Temporary mitigation, root-cause fix, dependencies, and owner |
| Completion | Testing, deployment, recovery, and residual risk criteria |
| Acceptance if any | Authoritative approver, scope, rationale, and expiration |
| Reopen triggers | Events or changes forcing reassessment |

Risk acceptance is not a way to erase an issue from history. It requires an accountable person, scope, and review date. An engineer running out of time does not confer authority to accept consequences on behalf of the asset owner.

Events that can change priority:

- Feature opens to more actors or tenants.
- Transaction values or campaign budgets increase.
- Evidence shows the abuse path is easier than expected.
- A control is removed, expires, or fails to cover a new path.
- Automation, real-world impact, or repeated related attempts appear.
- Business policy changes.
- New data proves lower impact or that the path is already blocked.
- Architecture shifts from single-instance to multi-instance, or moves processing to queues.

Reassess when facts change decisions, not merely to adjust scores so a dashboard looks fresh.

## 14. Common mistakes that distort prioritization

| Mistake | Consequence | Correction |
| --- | --- | --- |
| Looking only at technical difficulty | Misses simple paths causing major harm | Tie to assets and final outcomes |
| Requires login so defaults to low | Overlooks malicious customers and authorized actors | Evaluate from the defined actor's position |
| Few admins so not worth worrying | Ignores ability to alter decision conditions | Evaluate cascading impact and separation of duties |
| Always fix highest score first | Ignores active impact or release milestones | Apply escalation rules and context beyond scores |
| Not reproduced yet so treated as low | Pushes high-consequence hypotheses to the back | Prioritize investigation by information value |
| Has logs so treated as blocked | Loss still happens before alerts fire | Distinguish prevention, detection, and recovery |
| Has rate limit so abuse is impossible | Confuses velocity with total benefits | Check scope, windows, and hard budgets |
| Has idempotency so no duplicate effects | New keys may still consume the same entitlement | Verify business uniqueness and aggregate invariants |
| Fixing many small tickets is better | Counts tasks rather than reduced risk | Group by root cause and protection scope |
| Merged so close | Code not live yet or bypass paths remain | Verify deployment and business outcomes |

## 15. Self-check exercises

### Exercise 1: same score, different action

Two abuse cases both score 21. One sits in an unreleased feature; the other is currently creating erroneous transactions in a live environment.

**Suggested answer:** scores do not dictate full urgency. The case causing active impact needs urgent handling per evidence and incident workflow; the unreleased one can serve as a release blocker. Both need explicit owners and concrete mitigations.

### Exercise 2: actor holds configuration privileges

A team downgrades a self-changing-limits bug because "doing it requires an admin account and strong authentication." Meanwhile, policy requires editors not to self-publish changes.

**Suggested answer:** evaluate from the described actor's vantage point. A configuration editor can be the source of abuse; strong authentication does not stop that person themselves. Lacking independent approval can affect future decisions, so evaluate that impact and scale.

### Exercise 3: coupon lacks clear rules

A user creates two accounts and claims a promotion twice. The team has not agreed whether the campaign limits per account or per person.

**Suggested answer:** insufficient basis to conclude a policy violation. Prioritize clarifying eligibility criteria, available evidence, and potentially affected budget. Exposure can be bounded via an authoritative decision while clarifying, without arbitrarily attributing fraudulent intent to the user.

### Exercise 4: fixing with an in-JVM lock

A concurrent-spend bug is fixed with an in-memory lock. Unit tests all pass, yet production runs multiple instances and another job also updates balances.

**Suggested answer:** no evidence yet that the invariant holds on shared data. Use an appropriate concurrency mechanism at the authoritative boundary and test related write paths. Do not downgrade risk merely because single-process tests passed.

## 16. Key takeaways

Abuse case prioritization starts from actors, assets, invariants, and effect-producing chains. Impact, exploitability, scale, and urgency should be described separately, with explicit evidence and assumptions.

Scores help organize discussion yet never replace policy, evidence, or decision accountability. Uncertain cases need targeted verification tasks; unclear policies need business-owner clarification; cases with severe active impact need action matched to real urgency.

The core question is: **If you can fix only a few things first, which choice reduces the greatest business risk in the current context, and what evidence proves the risk has genuinely decreased?**
