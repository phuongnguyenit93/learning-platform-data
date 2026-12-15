# Policy Simulation in PAM

## Lesson Objectives

**Policy simulation** is evaluating an authorization policy against defined inputs to predict the decisions the policy will produce, before using it to enforce live access.

In Privileged Access Management (PAM), a small change to groups, resource trees, durations, or combining rules can open privileges to many privileged accounts. Simulation helps detect that impact while verifying that legitimate work can still proceed.

After this lesson, you can:

- Identify the inputs needed for a reproducible simulation run.
- Compare current and proposed policies on the same data.
- Design cases for allow, deny, missing data, and conflicts.
- Check actions, resources, conditions, and enforcement obligations alike.
- Distinguish replay, what-if testing, and parallel evaluation.
- Integrate simulation results into change, rollout, and privilege reconciliation processes.

Policy names, roles, data, and code snippets in this lesson are illustrative. No configuration is assumed compatible as-is with any specific PAM product.

## 1. Simulating to Answer Concrete Questions

Suppose a team wants to change privileges from:

> The operations group can request maintenance on all production hosts.

to:

> The payment operations group can request maintenance only on payment service assets, with grants up to 30 minutes and defined conditions.

Before rollout, one needs to know:

- Which people gain or lose access capability?
- Which assets fall within the new scope?
- Do inherited privileges or overlapping groups widen scope?
- Are locked users, expired grants, or missing approvals blocked?
- Do sessions require recording, restricted accounts, or secret non-disclosure?
- Can enforcement points fulfill these requirements?

Simulation can answer the policy-decision portion given supplied data. It does not by itself prove that the network, vault, session broker, and target host will enforce correctly.

An `ALLOW` result must be understood as:

> Given this policy, data, timestamp, and evaluation rules, the evaluator produces a permitting outcome along with accompanying conditions.

It should not be interpreted as "the user is guaranteed safe access under all circumstances."

## 2. Boundaries of Policy Simulation

| Activity | Purpose | Limitation |
|---|---|---|
| Structure or syntax validation | Detect policies invalid in representation | Does not prove permissions are right |
| Privilege graph analysis | Find direct, group, or inherited granting paths | Depends on model and data completeness |
| Single-request simulation | Predict decision for concrete inputs | Does not cover all scenarios |
| Historical data replay | Re-evaluate previously recorded requests | Does not fully reproduce the future |
| What-if simulation | Try varying attributes, time, or scope | Depends on assumption quality |
| Parallel evaluation | Compare current vs. proposed decisions on observed requests | Test decisions must not control live access |
| Integration testing | Verify decisions are enforced across components | Requires authorized environment and scope |

A feature named "dry run" is not automatically side-effect-free. One must know whether it calls granting APIs, reads secrets, sends approvals, or opens real sessions.

In simulation design, separate the evaluation path from the execution path. Simulation does not need to fetch real credential values, add group members, or create production grants to learn what a rule will decide.

## 3. Input Model of a Simulation Run

A decision usually depends on more than policy text.

```text
Policy and evaluator version
          +
Subject, groups, and privilege relationships
          +
Resource, asset tree, and attributes
          +
Specific action
          +
Authentication, device, and risk context
          +
Approvals, grants, time, and state
          |
          v
Decision + reasons + enforcement obligations
```

### 3.1. Subject

Appropriate data is needed on identity, tenant, groups, roles, status, and relationships such as management or delegation if used by policy.

Feeding only direct groups into simulation can miss privileges via nested groups. Conversely, importing a broader group set than reality can create false permits.

### 3.2. Resource and Action

Use domain-scoped resource identifiers, environment, and specific actions.

"Does the user have access?" is usually too vague. Ask instead:

> Can this subject open a log-reading profile session on this resource at this time?

or:

> Can this subject reveal this referenced credential?

Opening a session and receiving a password are distinct actions. The result for one action must not be reused as the result for every action on the same asset.

### 3.3. Time and Dynamic Data

Inputs must specify evaluation time, approval and grant states, authentication freshness, device posture, and signals used.

If simulation uses the current wall clock while fixtures hold old grants, results may change on every run. Pass explicit evaluation timestamps when the evaluator supports it.

A policy using "device compliant" state needs matching semantics and freshness, not just a favorably set flag in every sample.

### 3.4. Policies, Combining Algorithms, and Evaluators

The same input with different combining rules across allow, deny, inheritance, and exceptions can yield different decisions.

Record:

- Policy versions.
- Evaluator version or relevant configuration.
- Rule-combining method.
- Default outcome when no rule applies.
- Handling of errors, missing attributes, or indeterminate data.
- Role, profile, and action mappings.

Do not assume every platform has a "deny always wins" rule. That must be established in the real model and verified.

## 4. Snapshots and Reproducibility

A simulation package can be described as follows:

```yaml
simulation_run:
  run_id: SIM-608
  baseline_policy: pam-maintenance-v12
  candidate_policy: pam-maintenance-v13
  evaluator_version: example-evaluator-4
  evaluation_time: "2026-12-07T20:10:00+07:00"
  input_snapshots:
    identities: identities-snapshot-22
    memberships: memberships-snapshot-19
    resources: resources-snapshot-31
    entitlement_graph: entitlements-snapshot-18
    approvals: approvals-snapshot-14
    grants: grants-snapshot-11
    authentication_contexts: authn-snapshot-09
  scenarios: maintenance-scenario-set-07
  execution_mode: decision_only
  side_effects_allowed: false
```

This is an illustrative manifest. Snapshot IDs do not prove data completeness; sources and extraction procedures must be documented.

### 4.1. Comparing on the Same Data

To understand policy impact, baseline and candidate should be evaluated on the same inputs and timestamp. If memberships or resource data change simultaneously, separate and explicitly document those changing dimensions.

If the goal is evaluating both policy changes and newly added assets, multiple runs can distinguish:

- Old policy with old data.
- New policy with old data.
- New policy with projected data.

Do not lump every discrepancy under one "due to new policy" label.

### 4.2. Protecting Simulation Data

Fixtures may contain identities, infrastructure layouts, approval decisions, or privileged account details. Apply access controls and data minimization appropriately.

Do not put passwords, tokens, cookies, or private keys into snapshots. If knowing which asset a secret belongs to is needed, use references and relationships instead of secret values.

Mock data should preserve important relationships. Anonymizing in ways that break group relationships or collide identifiers can render simulation results unrepresentative.

## 5. Designing a Valuable Scenario Suite

A good scenario suite does not include only users and assets certain to be permitted.

### 5.1. Categories to Cover

| Scenario Category | Example |
|---|---|
| Valid | Right person, resource, action, approval, and window |
| Wrong subject | User outside group, locked account, or other tenant |
| Wrong scope | Asset with same name in different environment, different service |
| Wrong action | Permitted to open session yet requests secret disclosure |
| Wrong time | Before window, right at boundary, past limit, or stale authentication |
| Missing data | Missing group, tag, approval, or required device state |
| Untrusted data | Self-declared attribute, unaccepted issuer |
| Conflicting privileges | One source permits, another denies or restricts |
| Inheritance and composite privileges | Nested groups or ancestor roles expanding access |
| Exceptions | Emergency access, delegation, and designed compensating conditions |
| Lifecycle | Canceled request, revoked grant, staff team transfer |
| Unenforceable obligations | Session recording required while gateway is unavailable |

There is no need to fuzz all possible values at the outset. Start with dimensions that change decisions and high-impact failure modes.

### 5.2. Invariants to Protect

An invariant is a property required to hold within the policy scope under review. Examples for routine maintenance flows:

- Locked accounts must not receive new grants.
- Resources outside the tenant and governed scope must not be accessed.
- Missing mandatory approval must not activate privileges.
- Session-open privileges must not automatically include secret disclosure.
- Grants must not exceed allowed durations.
- Unmet mandatory obligations must not execute as valid sessions.

If an emergency path has different rules, model it separately with clear conditions and accountability. Do not state an absolute invariant and then rely on implicit exceptions to explain away every deviation.

Testing many inputs against invariants helps uncover bugs, yet proves results only within the tested method and data. Do not assume the entire state space has been proven.

### 5.3. Expectations Need an Independent Basis

Baseline outcomes are not automatically the right answer. The old policy may have been overly broad or wrongly blocking valid users.

Expectations should rest on business requirements, approved policies, and resource/action analysis. Simply copying all old results as expectations causes the test suite to preserve old bugs.

Each scenario should have a clear purpose and criteria, for example:

```yaml
scenario:
  id: CASE-NO-SECRET-DISCLOSURE
  purpose: Session-open privileges must not turn into password retrieval privileges
  input:
    subject_id: person-041
    tenant_id: organization-01
    resource_id: asset-2041
    action: reveal_secret
    eligible_profile: service-restart-limited
    approval_status: approved
    grant_status: active
  expected:
    decision: DENY
    reason_category: action_not_entitled
```

This example is simplified. In real runs, values need appropriate sources and semantics; do not accept self-declared `approval_status: approved` as valid evidence.

## 6. Comparing Decisions: More Than ALLOW and DENY

### 6.1. Difference Matrix

| Baseline | Candidate | Investigation Direction |
|---|---|---|
| DENY | ALLOW | New access opened; verify whether this is an intended change |
| ALLOW | DENY | Access narrowed; check impact on legitimate work |
| ALLOW | ALLOW | Further compare scope, duration, and obligations |
| DENY | DENY | Check reasons and confirm both are not wrong for the same or different reason |
| ERROR/UNKNOWN | Any | Investigate data, evaluator, or handling rules |
| Any | ERROR/UNKNOWN | Do not treat as a clean denial to ignore errors |

Some evaluators have statuses like not applicable or indeterminate. Preserve original semantics and describe how enforcement points handle them; do not collapse all states into allow or deny just to make reports look cleaner.

If policy specifies evaluation errors must block actions, that remains an error requiring remediation, not proof that authorization rules are right.

### 6.2. Obligations and Enforcement Conditions

Two permitting results can differ in impact:

```yaml
baseline_result:
  decision: ALLOW
  resource_id: asset-2041
  action: open_session
  effective_profile: full_administrator
  duration_minutes: 120
  obligations: []

candidate_result:
  decision: ALLOW
  resource_id: asset-2041
  action: open_session
  effective_profile: service-restart-limited
  duration_minutes: 30
  obligations:
    - record_session
    - use_controlled_gateway
    - do_not_disclose_credential
```

The candidate in the example has substantially different technical scope. Still, verify that the restricted profile is mapped accurately and that enforcement points support the obligations.

Do not report "no privilege change" merely because both `decision` fields match.

### 6.3. Controlled Result Normalization

Order of unordered sets may be normalized for comparison. However, never reorder prioritized rules or strip meaningful conditions.

A difference record should include:

- Scenario ID and input references.
- Both policy versions.
- Complete outcomes and relevant reasons.
- Differing resources, actions, profiles, durations, and obligations.
- Independent expectation.
- Classification: intended, regression, data error, or unexplained.
- Confirmer and evidence when resolved.

### 6.4. Quantifying Blast Radius

Count scenarios changing decisions, principals, resources, or action types affected within the simulated set.

State the denominator clearly. "No unintended privilege expansion in 500 scenarios" does not mean "no unintended privilege expansion system-wide."

Replay sets also carry bias: previously blocked actions or never-requested operations may appear rarely. Add negative scenarios and deliberate what-if cases.

## 7. Recommended Simulation Workflow

### Step 1: Define the Change and Criteria

Describe the current issue, desired behavior, asset scope, and invariants to preserve. Split large changes into explainable parts when appropriate.

### Step 2: Prepare the Input Bundle

Obtain baseline policy, candidate policy, and needed snapshots. Check coverage, provenance, missing data, and timestamps.

Do not let simulation call granting services or fetch real secrets merely because the evaluator already has those integrations wired. Use read-only data or substitutes matching the semantics under evaluation.

### Step 3: Run the Same Scenario Suite

Conceptual pseudocode:

```text
for each scenario:
    fix inputs and evaluation timestamp
    old_result = evaluate(old_policy, inputs, snapshot)
    new_result = evaluate(new_policy, inputs, snapshot)

    preserve error or indeterminate states
    compare decision, scope, and obligations
    check each result against independent expectation
    record evidence and discrepancies
```

This is not code to implement an authorization engine. Evaluation rules must match the mechanism used in reality; a simplified model must have its limitations documented.

### Step 4: Investigate Discrepancies

Follow the explanation path: where the subject received privileges, which scope the resource belonged to, which rules applied, and which conditions decided the outcome.

Do not simply tweak fixtures until reports show zero errors. If test data is wrong, fix it with justification; if policy is wrong, fix policy; if requirements are unclear, clarify criteria before accepting outcomes.

### Step 5: Verify Enforcement Points

Select key paths for integration testing in an authorized environment: API, vault, broker, JIT, and targets.

Confirm limits are enforced and partial failures are surfaced. A policy requiring session recording fails its goal if the gateway does not record yet still permits access.

### Step 6: Decide Rollout and Monitor

Retain results, explained differences, limitations, and rollout plans. Simulation is an input to change approval, not a substitute for approval.

Post-deployment, compare real state and have procedures ready if unexpected effects arise.

## 8. Practical Scenario: Narrowing Production Maintenance Privileges

### 8.1. Change Objective

Current policy lets the operations group request maintenance across an overly broad set of production hosts. Proposed policy must:

- Allow only the payments team to request on payment service assets.
- Retain mandatory approval and time-bounded grants.
- Use a restricted profile instead of host-wide admin for this task.
- Grant no secret-disclosure privileges.
- Keep authentication, device, and session-path conditions.
- Block requests when mandatory attributes are missing.

To explain impact, resource-scope changes and profile changes can be tested separately, then tested together.

### 8.2. Sample Scenario Set

| ID | Key Inputs | Observed Baseline | Candidate Expectation |
|---|---|---|---|
| C1 | Right team, right payment asset, conditions met | ALLOW | ALLOW with restricted profile |
| C2 | Right team, reporting service asset | ALLOW | DENY as out of scope |
| C3 | Person outside allowed group | DENY | DENY |
| C4 | Right scope but missing approval | DENY | DENY |
| C5 | Grant expired before evaluation time | DENY | DENY |
| C6 | Requests secret reveal instead of opening session | DENY | DENY |
| C7 | Asset missing mandatory service tag | Actual behavior needs checking | Do not auto-allow via broad default |
| C8 | Same hostname but different tenant | DENY | DENY |
| C9 | Another inherited group still grants global admin | ALLOW from another source | Must be detected and handled per change objective |
| C10 | Mandatory recording condition unenforceable | Needs integration testing | Do not execute as fully compliant session |

C2 is an intentional narrowing change. C1 is not simply an unchanged ALLOW: profile and enforcement limits must change as intended.

C9 shows that editing one policy does not necessarily eliminate broad privileges if another source still grants them. Simulation needs sufficient privilege-graph visibility to spot that path.

### 8.3. Detecting Bugs from Missing-Data Conditions

Suppose candidate intends to check:

> Only assets carrying the payments service ID are permitted.

Yet actual configuration uses a default rule:

> If no service ID exists, treat as shared and allow operations group access.

C7 will catch this improper result. Fix missing-data handling or asset classification processes, then rerun affected scenarios and related invariants.

Do not alter test data by always attaching favorable tags to skip this branch.

### 8.4. Detecting Privilege Opening When Adding Assets

A new asset is tagged with the payment service. With dynamic scope, candidate may grant the team access immediately when other conditions are met.

Simulate that change to confirm:

- Who can edit tags.
- Whether approval scope is a static list or dynamic set.
- Whether existing grants automatically expand to the new asset.
- Whether execution accounts and profiles suit the new asset.

Do not conclude "policy didn't change so privileges didn't change." Source data can alter privileges while policy stays unchanged.

### 8.5. Scenario Conclusion

An acceptable outcome must explain every difference within evaluated scope, address remaining broad privilege sources, and document limitations.

If C9 still allows global administration counter to the objective, the report must not claim all privileges were narrowed. Candidate may be right within the edited policy while the effective-privilege goal remains unmet.

## 9. Replay, What-If, and Parallel Evaluation

### 9.1. Historical Replay

Replay is useful to see how a new policy would handle previously observed requests.

Decide which question is being asked:

- How would the new policy decide given the state when the old event occurred?
- Or how would the new policy decide those requests using current state?

Those are two different questions. If using current memberships for an old event, do not call the result an exact reconstruction of the past.

### 9.2. What-If Testing

One dimension can be varied at a time: expired grant, changed tenant, removed approval, stale authentication, or added inherited privilege source.

This tests boundaries and cases rare in logs. Keep other inputs realistic so you do not create an uninterpretable scenario.

For time intervals, test before, at, and after boundaries under defined semantics. Do not use a continuously shifting "current time" that makes results hard to explain.

### 9.3. Parallel Evaluation

A new policy can be evaluated alongside the enforcing policy on observed requests. Only the result selected by operational configuration drives live access.

The shadow evaluation path must avoid side effects: no auto-sending approvals, issuing grants, reading secrets, or opening sessions. Also control load so simulation does not degrade serving systems.

Parallel evaluation adds real traffic data, yet still misses actions absent from traffic and does not replace enforcement-point testing.

## 10. From Simulation Results to Rollout

A change record should link candidate policy, snapshots, scenario suite, results, reviewers, and rollout decision.

Acceptance criteria might include:

- Mandatory permit cases work as required.
- No unexplained privilege openings in the test set.
- Key invariants hold.
- Error or missing-data states are handled explicitly.
- Key obligations are verified at enforcement points.
- Monitoring, reconciliation, and incident-response plans are ready.

Criteria and thresholds must suit the specific change; no universal discrepancy rate guarantees safety.

### 10.1. Scoped Rollout

Rollout can target an approved group of assets or subjects, observe outcomes, and expand. Rollout scope must be clear so it is known which policy actually governs a request.

Do not let an uncontrolled fallback automatically apply a broader policy when candidate denies. If an emergency path exists, it must be identified and governed by its own rules.

### 10.2. Rollback and Already-Issued Privileges

Reverting to an old policy changes only part of the decision logic. Grants, tokens, temporary accounts, or sessions created under candidate may still persist.

A rollback plan must determine:

- Which grants were issued while candidate applied.
- Whether they need revocation, shortening, or re-evaluation.
- Which sessions are active.
- How disclosed or changed credentials must be handled.
- Whether pending issuance or revocation jobs could run late.

Similarly, rolling out a narrowing policy does not guarantee direct target permissions were removed. Reconcile and enforce revocation separately.

### 10.3. Post-Change Monitoring

Reconcile live decisions against simulated scope—especially new errors, group drift, new assets, and conditions absent from fixtures.

If unexpected behavior appears, preserve evidence, address risky privileges, and investigate root cause. Do not merely update the scenario suite so reports look compliant after the fact.

## 11. Evidence of a Simulation Run

A report may include:

| Component | Content to Explain |
|---|---|
| Objective | Problem and desired behavior |
| Scope | Users, assets, actions, and time tested |
| Policy | Baseline, candidate, versions, and content references |
| Evaluator | Version, combining algorithm, and configuration |
| Data | Sources, snapshots, freshness, and gaps |
| Scenarios | Selection method and independent expectations |
| Outcomes | Decisions, profiles, durations, obligations, and errors |
| Differences | Classification as intended, regression, or unexplained |
| Execution tests | Verified paths and limitations |
| Change decision | Accountable owners and rollout conditions |
| Monitoring | Post-deployment reconciliation and remediation status |

If hashes are used for artifacts, they help verify exact data versions. They do not prove snapshots are complete or sources are trustworthy.

Reports and privilege data can be sensitive even without credentials. Apply access controls, protect integrity, and retain per appropriate lifecycle.

## 12. Common Mistakes

**Testing only permitted cases.** You cannot tell if a policy is too broad without cases that must be blocked.

**Using baseline as the right answer for all scenarios.** Old policies may contain bugs; expectations need an independent basis.

**Changing policy and data simultaneously without analysis.** Hard to determine what caused discrepancies.

**Comparing only ALLOW/DENY.** Broader profiles, longer durations, or lost obligations can be missed.

**Ignoring errors and missing data.** A hidden error can become a privilege-granting path when another integration applies different defaults.

**Simulating one role while ignoring the rest of the privilege graph.** Users may still receive the same privilege from another group or source.

**Treating replay as full coverage of the future.** Past traffic lacks every new asset, new behavior, or denied branch.

**Treating simulation results as replacing integration tests.** A right decision does not prove the vault and target enforce exact limits.

**Rolling back policy while forgetting active grants.** Already-issued privileges require separate lifecycles and revocation.

## 13. Self-Check

1. Why is a syntactically valid policy insufficient for deployment?
2. Which data must be pinned to compare baseline and candidate?
3. Why can ALLOW in both versions still represent a major privilege change?
4. What might a grant missing from replay indicate about coverage?
5. Why should test expectations not merely copy old outcomes?
6. What should happen when a mandatory resource tag is missing?
7. Does simulation prove a restricted profile actually blocks out-of-scope commands?
8. Does rollback automatically end already-created grants and sessions?

### Suggested Answers

1. Syntax does not prove right decisions, complete data, or working enforcement points.
2. Policies, evaluator, timestamp, and snapshots of subjects, resources, privileges, and relevant context.
3. Profile, resources, duration, and obligations can change even when the decision label stays the same.
4. Replay did not cover that scenario; what-if cases or suitable data sources must be added.
5. Because old policy may contain bugs or differ from new objectives.
6. Keep the missing state and handle per policy; do not widen access by default.
7. No. Integration testing and checking effective privileges within authorized scope are required.
8. No. Already-existing states must be evaluated and handled separately.

## Conclusion

Policy simulation makes PAM privilege changes analyzable and verifiable before enforcement. A valuable simulation run requires sourced inputs, clear timestamps, independent expectations, and full comparison of both decisions and accompanying limits.

Those results must connect to change approval, enforcement-point testing, post-rollout monitoring, and grant reconciliation. Keeping these boundaries clear lets simulation detect unintended privilege openings while honestly reporting what was tested and what remains unknown.
