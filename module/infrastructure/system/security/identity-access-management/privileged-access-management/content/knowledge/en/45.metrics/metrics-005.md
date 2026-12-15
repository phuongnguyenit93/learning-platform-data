# MFA coverage

## 1. What question does MFA coverage answer in PAM?

In Privileged Access Management, **MFA coverage** is the degree of multi-factor authentication protection across a defined set of privileged identities or privileged access routes. A meaningful metric must answer: who can obtain administrative privileges, through which routes, and whether those routes actually enforce the MFA requirement on the accessor.

Suppose all administrators have enrolled an authenticator app. The PAM portal requires MFA, yet several servers still allow administrative accounts to log in directly with passwords. MFA enrollment may reach 100%, while enforcement protecting privileged access still has gaps. Therefore, the metric name must match what was actually measured: enrollment, policy assignment, verified enforcement, or assurance of observed real-world sessions.

In a PAM context, MFA coverage supports three decisions:

- Prioritizing remediation for high-privilege accounts and access routes that lack protection.
- Determining how far MFA deployment has progressed from configuration to real operation.
- Providing traceable evidence for access reviews, audits, or incident investigations.

This metric does not replace least privilege, JIT/JEA, vaulting, credential rotation, or session monitoring. An account with MFA can still hold excessive privileges; a vault-managed credential can still be used over an access route that does not enforce MFA. Controls must be measured individually and read together.

## 2. Concepts that must be distinguished

MFA requires combining independent authentication factor categories, such as something the user knows and something the user possesses. Entering a password followed by a PIN from the same knowledge category does not by itself constitute MFA. On the other hand, how many prompt screens an interface displays is insufficient to determine an authentication method's assurance level; examine the mechanism and evidence of the method itself.

| Concept | What is measured | What is not yet proven |
|---|---|---|
| MFA enrollment | Identity has registered a policy-compliant method | Privileged access routes force the use of that method |
| Policy assignment | Identity or group is assigned an MFA-requiring policy | The policy actually applies to all routes, resources, and contexts needing protection |
| Verified enforcement | Fresh evidence shows the MFA requirement is enforced | All historical sessions were protected or no uninventoried identities exist |
| Observed session assurance | Actual sessions or privilege grants have evidence of compliant authentication | Unused or unlogged routes are protected |
| Phishing-resistant MFA coverage | Portion of scope protected by methods meeting defined phishing-resistant criteria | All methods labeled MFA provide equal assurance |

For example, a password paired with an OTP code may satisfy one MFA policy, yet OTP codes can be relayed in a phishing attack. Accordingly, dashboards should not rebrand "MFA enabled" as "phishing-resistant" without evaluating the method's properties.

Conversely, not seeing a fresh MFA prompt on every application does not prove that route lacks MFA. An application may receive authentication context from an Identity Provider (IdP). Inspect the passed assurance level, session binding integrity, authentication age, and how the application or PAM enforces the requirement, rather than counting challenge screens.

## 3. Defining the denominator before calculating percentages

### 3.1. Writing a clear measurement contract

An operationally usable definition is:

> At the reporting cutoff, measure the percentage of human accounts retaining the ability to exercise special privileges—including standing privileges and privileges eligible for JIT activation—for which all inventoried in-scope privileged access routes have valid evidence of policy-compliant MFA enforcement.

This definition must accompany environment scope, resource types, how privileged accounts are identified, evidence freshness criteria, and exception handling. This is an illustrative measurement choice, not the sole definition for every organization.

If the organization measures only currently active privileges, label it "active privileged access." If measuring eligible-to-activate privileges too, label it to reflect the eligible portion. Do not switch back and forth between the two sets when comparing trends.

### 3.2. Entities typically requiring inventory

Depending on scope, the measured set may include administrative accounts for directories, operating systems, databases, network devices, cloud platforms, sensitive applications, and the PAM system itself. Vendor admin accounts, local accounts, federated accounts, and emergency accounts must also be evaluated if they can still perform in-scope interactive access.

Do not take only the list of accounts onboarded into PAM as the denominator. That approach omits the very unmanaged access at issue. The privileged catalog should be reconciled from identity management sources, resource-level entitlements, and infrastructure inventories within the declared scope.

Handling rules to align on:

| Entity | Handling in human-account metric |
|---|---|
| Administrators with standing privileges | Include if the account retains in-scope access capability |
| Users with JIT-eligible privileges | Include if the contract covers activation eligibility; check both activation and privilege usage routes |
| Infrequently used but still enabled accounts | Do not exclude merely due to no recent logins |
| Vendor accounts with privileges | Include per scope; do not treat vendor status as an exemption from measurement |
| Break-glass accounts | Maintain separate visibility; an approved exception does not automatically convert into MFA-covered |
| Disabled accounts | Exclude only after verifying no related access capability remains, including live sessions or credentials |
| Service accounts or workload identities | Classify separately if genuinely machine-to-machine only; do not default to MFA-covered |
| Accounts labeled service that still allow interactive human login | Evaluate that interactive route; do not exclude based solely on name or label |

For machine accounts, appropriate controls may be workload identity, short-lived credentials, source restrictions, vaulting, and secret rotation. Those controls require separate metrics. Dumping all machine accounts into the user MFA denominator makes the rate hard to interpret; marking them all compliant produces false results.

### 3.3. Choosing the counting unit and avoiding double-counting

One person may have a standard work account, a directory admin account, and a cloud admin account. When measuring by account, those three objects must not be merged merely due to sharing an email address. When measuring by person, conclude a person is covered only when all relevant accounts and special privileges meet the definition's conditions.

Identities should have stable keys tied to the identity source and account object, such as `source_system + principal_id`. Do not use display name as a unique key. Synced or federated accounts require mapping rules so the same object is neither double-counted nor inadvertently merged with a different account.

## 4. Measuring by access route to expose gaps

One account can access the same resource via multiple routes. The route unit can be modeled as:

```text
Account + resource/resource group + privilege + access route + applicable conditions
```

For example, account `admin-demo` may use the PAM portal to open a session to a server and may also use a direct administrative route. Both routes must be evaluated separately.

| Illustrative access route | Questions to verify | Possible outcomes |
|---|---|---|
| IdP -> PAM -> privileged session | Is MFA required, bound to the right identity, and at the right assurance level before granting a session? | Can be covered if the evidence chain is complete |
| IdP -> cloud console | Does policy apply to the right roles, apps, and sign-in conditions? | May differ from policies applied to PAM |
| Direct local login | Is this route blocked or does it have verified equivalent MFA control? | Can be a gap even when the PAM portal passes |
| MFA method recovery or reset | Does the workflow allow regaining admin privileges while bypassing required assurance? | Can create a bypass path |
| Credential checkout from vault | Are credential retrieval and usability outside controlled sessions evaluated? | MFA at checkout is insufficient to prove all subsequent uses |
| JIT activation then privilege use | Is MFA evidence at activation still valid for privilege usage under policy? | May require session binding, timeouts, or re-authentication |

A direct access route blocked by an effective control may no longer be a usable route. Excluding that route requires evidence of the block and its effective timestamp, not merely design documentation. If unsure whether a route remains usable, keep its status undetermined and create a reconciliation task.

To assess end-to-end coverage, verify that users cannot reach special privileges via another route failing MFA requirements. Every system does not need to emit its own MFA prompt; the requirement is that the access chain binds to valid authentication context and has no bypass route within inventoried scope.

## 5. Primary formulas and status rules

### 5.1. Three states per entity

At time `t`, let `S(t)` be the set of in-scope accounts. For each account, classify:

- `COVERED`: route catalog is confirmed complete within scope, at least one usable route exists, and every route has valid MFA enforcement evidence.
- `GAP`: at least one known usable route fails MFA requirements, including routes with an approved exception.
- `UNKNOWN`: no confirmed gap found yet, but data is insufficient to conclude coverage—such as incomplete route catalog, expired evidence, or stale/stopped data source.

If an account has both a confirmed route lacking MFA and an undetermined route, the aggregate state is `GAP`, while retaining the missing-data flag at the route level. Do not let `UNKNOWN` conceal a known gap.

Let `C`, `G`, and `U` be the counts of accounts in the three states. When fully classified:

```text
N = |S(t)| = C + G + U

Verified MFA coverage (%) = 100 × C / N
Known gap rate (%)        = 100 × G / N
Unknown rate (%)          = 100 × U / N
```

`UNKNOWN` stays in the denominator but does not enter the verified numerator. This is a conservative disclosure of what is backed by evidence, not a claim that every unknown entity lacks MFA.

If `N = 0`, return `N/A` or empty alongside count 0. Do not automatically return 100%. If the entire inventory source was lost, likewise do not use an empty set from collection failure to conclude no privileged accounts remain.

### 5.2. Additional ratios requiring distinct names

```text
Enrollment coverage = accounts with an enrolled compliant method / N

Configured coverage = accounts assigned an MFA-requiring policy / N

Verified route coverage = verified compliant routes / total known usable routes

Observed assurance rate = activity units with compliant evidence /
                          total in-scope activity units in the period
```

Multiply the formulas above by 100 when displaying percentages. Each metric may require extra data conditions. Route-based rates reflect only the known route catalog; catalog completeness must be published separately. Activity-based rates must specify whether the unit is sessions, activations, or grants, while keeping records lacking evidence in the unknown group.

Do not take a simple average of rates from differently sized groups. Full-scope rates must be computed from total numerator divided by total denominator. A risk-weighted rate, if used, is a separate metric and must disclose its weights.

### 5.3. Assurance level is an independent measurement dimension

A system may enforce MFA yet still fail phishing-resistant requirements for the most sensitive accounts. In that case, publish both the verified MFA rate and the rate meeting required assurance—such as phishing-resistant coverage for a specific cohort.

If a cohort's official requirement is already phishing-resistant MFA, routes meeting only standard MFA must not count as passing in that compliance metric. The numerator definition must reflect the policy being measured, rather than changing labels on the same dataset.

## 6. Complete calculation example from inventory data

An illustrative organization inventories 134 accounts associated with special privileges:

- 100 human accounts retaining in-scope interactive access capability, including JIT-eligible accounts and emergency accounts.
- 30 machine identities verified as machine-to-machine only, tracked via a separate metric.
- 4 disabled accounts verified to hold no remaining usable privileges within the reporting scope.

The human-account metric denominator is 100. This is the result of evidence-backed classification, not taking 134 and arbitrarily subtracting groups where MFA is hard to deploy.

Among these 100 accounts, 92 have enrolled a suitable MFA method and 88 have an MFA-requiring policy configured. After reconciling all access routes and enforcement evidence, the results are:

| Risk tier | Total accounts | COVERED | GAP | UNKNOWN | Verified coverage |
|---|---:|---:|---:|---:|---:|
| Critical administration | 20 | 17 | 2 | 1 | 85% |
| Operational administration | 50 | 42 | 5 | 3 | 84% |
| Support and vendor | 30 | 21 | 5 | 4 | 70% |
| Full scope | 100 | 80 | 12 | 8 | 80% |

The ratios must be read accurately:

```text
Enrollment coverage     = 92 / 100 = 92%
Configured coverage     = 88 / 100 = 88%
Verified MFA coverage   = 80 / 100 = 80%
Known gap rate          = 12 / 100 = 12%
Unknown rate            =  8 / 100 =  8%
```

The unweighted average of the three group rates is roughly 79.67%, different from the full-scope rate of 80%. The proper aggregation here is `(17 + 42 + 21) / (20 + 50 + 30)`.

Suppose 3 of the 12 `GAP` accounts hold active approved exceptions. They remain in the non-compliant group of the primary metric. You may additionally state "3 gaps with active temporary approval, 9 gaps without valid approval," but do not raise the numerator to 83. Risk acceptance changes handling, not the technical fact that the route fails MFA requirements.

Suppose further that 65 accounts in this set have evidence that all routes meet phishing-resistant MFA requirements. The corresponding rate is 65/100 = 65%. It does not contradict 80% standard MFA coverage, because the two numerators test two different assurance levels.

From these numbers, the priority action is not simply nudging the 8 unenrolled accounts. The two gaps in critical administration and one unknown critical account must be analyzed by privilege, exploitability, and exposure duration. The gap between 92% enrollment and 80% enforcement shows remaining work lies in policy, access routes, and evidence, not solely enrollment.

## 7. What evidence suffices for numerator inclusion?

### 7.1. Pairing configuration with actual behavior

A coverage record should combine multi-faceted evidence:

1. In-scope accounts and privileges identified from authoritative sources.
2. Effective policies requiring the right MFA level for the account, application, resource, and context.
3. Valid access flows demonstrating required assurance is met and bound to the right session or grant.
4. Planned negative tests confirming special privileges cannot be obtained without required MFA conditions.
5. Fallback, recovery, direct access, and exception routes reconciled.

Negative testing verifies the system denies access when protection criteria are unmet, not bypassing controls outside scope. In practice, use test accounts, test windows, and approved permissions; avoid locking accounts or disrupting emergency access needed for operations.

An "MFA enabled" screenshot does not prove all access routes are protected. A single success log line is also insufficient without knowing which policy applied, which identity was bound, and whether alternative routes remain unchecked.

### 7.2. Authentication context from IdP must be evaluated properly

In federated identity, PAM may rely on authentication assurance claims from an IdP. Verify the application validates those claims properly rather than trusting a label supplied by an untrusted party. Evaluation should cover:

- Whether the authentication context corresponds to the method and assurance level accepted by policy.
- Whether that context binds to the right account, receiving application, and granted session.
- Whether authentication age remains valid when opening a privileged session or activating privileges.
- Whether any condition causes policy to skip MFA, such as exclusion groups, legacy routes, or fallback modes.
- How sessions created prior to a policy change are handled.

Do not assume every login must generate a fresh MFA prompt. If policy allows reusing a session with valid assurance, that activity may meet requirements. Conversely, an accepted token or cookie does not by itself prove the session still satisfies time limits, identity binding, and required assurance levels.

### 7.3. Evidence has age and versions

Records must store `observed_at`, `collected_at`, source, related policy or configuration version, evaluation result, and evidence reference. Do not store merely an unsourced `mfa=true` flag.

Evidence age limits must follow internal policy and system change velocity. Illustrative example: an organization requires configuration collection within 24 hours and access-flow checks within 30 days. These two values are exercise choices, not default thresholds for every environment.

A flow check still within 30 days can become invalid early if policies, access routes, or identity federation settings change. When a change invalidates the prior conclusion, state transitions to `UNKNOWN` until replacement evidence arrives. If the change is confirmed to open a route without MFA, state becomes `GAP`.

If a log source stops reporting, do not keep tiles green indefinitely nor assume the control is definitely turned off. Publish missing-evidence status, collection lag, and last active source timestamp.

## 8. Data model for traceable metrics

Raw logs do not all belong in a dashboard table. They can be normalized into small datasets, provided every conclusion traces back to access-controlled evidence.

| Dataset | Illustrative fields | Purpose |
|---|---|---|
| Accounts in snapshot | `snapshot_id`, `principal_key`, identity type, status, `risk_tier`, owner | Lock the denominator and counting unit |
| Special privileges | account, resource, privilege, standing/eligible/active, validity timestamp | Explain why the account is in scope |
| Route catalog | account, `route_key`, route type, resource, usable flag, completeness status | Discover and manage access routes |
| Route evaluation | snapshot, `route_key`, `COVERED/GAP/UNKNOWN`, reason, evaluated timestamp | Rule-based status aggregation |
| Evidence | reference ID, source, observed/collected timestamp, policy version, expiration | Verify basis for conclusions |
| Exceptions | scope, reason, accountable owner, approver, expiration, compensating controls | Track approvals and gap remediation |

`route_key` must distinguish routes with different protection conditions. Do not merge a PAM-mediated route and a direct access route into one row merely because both reach the same host. If aggregating by resource group, have grounds proving group members share identical configuration and conditions; configuration drift on individual members must be detectable.

Each snapshot should have one record per account by chosen key, and one normalized result per route in the snapshot. Duplicates, conflicts, missing sources, or bad timestamps must be flagged prior to aggregation. Do not cherry-pick the "best-looking" record to inflate the numerator.

Illustrative evaluation record:

```json
{
  "snapshot_id": "demo-snapshot-01",
  "principal_key": "directory-demo:admin-017",
  "route_key": "admin-017:server-group-a:direct-admin",
  "required_assurance": "mfa",
  "state": "GAP",
  "reason": "DIRECT_ROUTE_DOES_NOT_ENFORCE_REQUIRED_MFA",
  "policy_revision": "demo-policy-4",
  "evidence_ref": "evidence-demo-204",
  "exception_ref": "exception-demo-08"
}
```

An exception reference does not flip `state` to `COVERED`. It adds remediation context for a known gap. Illustrative data contains no secrets, session tokens, recovery codes, or credential contents.

## 9. SQL aggregation example

The example below describes the aggregation layer after evidence evaluation. It is not a query reading raw logs of a specific PAM or IdP product.

Assume two tables:

- `privileged_subject_snapshot`: one row per account per snapshot; `in_scope` is determined per the measurement contract, `inventory_complete` confirms the route catalog is complete in scope.
- `privileged_route_snapshot`: one row per usable route per account per snapshot; `route_state` is evaluated to `COVERED`, `GAP`, or `UNKNOWN` based on evidence and required assurance.

Blocked routes verified as no longer usable are tracked in the master catalog but omitted from this example's usable-routes table. Parameter `:snapshot_id` selects a single snapshot. Parameter syntax must be adapted to the actual query engine.

```sql
WITH subject_state AS (
    SELECT
        s.snapshot_id,
        s.principal_key,
        s.risk_tier,
        CASE
            WHEN SUM(CASE WHEN r.route_state = 'GAP'
                          THEN 1 ELSE 0 END) > 0
                THEN 'GAP'
            WHEN s.inventory_complete IS NOT TRUE
                THEN 'UNKNOWN'
            WHEN COUNT(r.route_key) = 0
                THEN 'UNKNOWN'
            WHEN SUM(CASE WHEN r.route_state = 'COVERED'
                          THEN 1 ELSE 0 END) = COUNT(r.route_key)
                THEN 'COVERED'
            ELSE 'UNKNOWN'
        END AS state
    FROM privileged_subject_snapshot s
    LEFT JOIN privileged_route_snapshot r
      ON r.snapshot_id = s.snapshot_id
     AND r.principal_key = s.principal_key
    WHERE s.snapshot_id = :snapshot_id
      AND s.in_scope = TRUE
    GROUP BY
        s.snapshot_id,
        s.principal_key,
        s.risk_tier,
        s.inventory_complete
)
SELECT
    COUNT(*) AS total_subjects,
    COALESCE(SUM(CASE WHEN state = 'COVERED'
                      THEN 1 ELSE 0 END), 0) AS covered_subjects,
    COALESCE(SUM(CASE WHEN state = 'GAP'
                      THEN 1 ELSE 0 END), 0) AS gap_subjects,
    COALESCE(SUM(CASE WHEN state = 'UNKNOWN'
                      THEN 1 ELSE 0 END), 0) AS unknown_subjects,
    100.0 * COALESCE(SUM(CASE WHEN state = 'COVERED'
                              THEN 1 ELSE 0 END), 0)
          / NULLIF(COUNT(*), 0) AS verified_coverage_pct
FROM subject_state;
```

Key properties of the query:

- Starting from the in-scope account set with `LEFT JOIN` ensures accounts lacking route data do not vanish from the denominator.
- A single `GAP` route suffices to classify the account as having a gap, even when the route catalog is incomplete.
- An in-scope account with zero usable routes in the data lands in `UNKNOWN`, requiring reconciliation rather than assuming compliance.
- Passing requires both confirmed catalog completeness and every present route passing.
- Exceptions and accounts without logs are not filtered out of the denominator.
- `NULLIF` keeps the percentage empty when denominator is zero; `100.0` avoids integer division in percentage math.

This query depends on normalization accuracy. It cannot detect uninventoried accounts, missed routes, or flawed evidence evaluations. Unique key constraints, source reconciliation, and snapshot completeness checks are mandatory parts of the metrics system.

When slicing by risk tier, aggregate `subject_state` by `risk_tier`. Compute the full-scope percentage directly across all subject rows, rather than averaging rounded percentages from group charts.

## 10. Separating structural coverage from in-period activity

Point-in-time verified MFA coverage shows the verified protection status of the account set. An activity-based rate answers a different question: among sessions or privilege grants during the period, how many units have evidence meeting required authentication assurance?

Illustrative example of a period with 1,000 identified special privilege grants:

```text
Evidence meeting required authentication assurance: 930
Evidence failing requirement:                        20
Insufficient evidence to conclude:                   50

Observed assurance rate = 930 / 1,000 = 93%
```

The 93% result does not replace the 80% verified account coverage from the prior example. A small group may generate most valid activity, while remaining accounts rarely log in yet still possess unprotected routes.

For an activity-based rate to be meaningful, define:

- Whether counting grants, sessions, or access requests; do not mix units.
- Which keys correlate authentication events, JIT activations, and privileged sessions.
- How sessions spanning period boundaries and late-arriving events are handled.
- Which authentication context reuse cases are accepted by policy.
- Which sources provide total activity, avoiding using MFA logs alone as the denominator.

Counting "successful MFA events / MFA events" is the success rate of an authentication flow, not coverage of all privileged activity. Activities that bypass the MFA flow entirely may be completely absent from that dataset.

## 11. Exceptions, break-glass, and compensating controls

Some systems require emergency access when normal authentication components fail. Break-glass design must balance recovery capability and risk control, yet dashboards must still reflect the technical properties of the emergency route.

For an emergency route not meeting the measured MFA requirement:

- Record the gap and clearly distinguish active exceptions from expired ones.
- Store owner, scope, justification, approval, and review date.
- Track suitable compensating controls such as restricted usage locations, credential retrieval controls, immediate alerting, and post-use review.
- Evaluate credential revocation or rotation, session closure, and restoration of protective state after incidents.

Compensating controls help manage risk, but do not turn into MFA factors. Dual-person approval workflows, server-room cameras, or session alerts do not prove a login route satisfies multi-factor authentication.

If an additional metric for "policy-compliant or approved exception" is desired, give it a distinct name and display it beside the actual MFA rate. Do not use an exception-adjusted figure to represent MFA coverage without explanation.

Expired exceptions do not make access disappear on their own. Concrete action is required: approved renewal with reassessment, control remediation, or removing access per workflow. Dashboards must show gap age, exception age, and remediation ownership to prevent indefinite backlogs.

## 12. Dashboards serving operational decisions

A useful dashboard pairs primary rates with absolute counts and data quality. For the 100-account example, an overview banner could be:

```text
Verified MFA coverage: 80% (80/100 accounts)
Known gaps: 12 accounts, of which 3 have active exceptions
Unknown: 8 accounts
Critical administration: 85% (17/20), 2 gaps, 1 unknown
Verified phishing-resistant assurance: 65% (65/100)
Snapshot and data freshness: displayed per source
```

Analytical slices should prioritize assignable attributes: owner, risk tier, environment, resource type, standing/eligible, route type, vendor/internal, and gap reason. An account with multiple failing routes should allow viewing details while still being counted once in the account percentage.

Action lists need affected accounts or routes, obtainable privileges, impact, owner, defect type, evidence, discovery timestamp, and internal due date. Do not expose secrets, tokens, or recovery codes on dashboards or metric labels.

In time-series metric systems, use bounded-cardinality labels like risk tier or route type for aggregated series. Account lists and detailed evidence belong in access-controlled stores. Putting rapidly changing account IDs or event IDs into every label increases storage cost and widens data exposure.

### 12.1. Distinguishing control changes from denominator changes

Day one has 80 compliant accounts out of 100: 80%. Next day, 20 unverified privileged accounts are discovered, making the ratio 80/120, about 66.67%.

The rate drop does not necessarily mean 20 existing accounts lost MFA. It can reflect a more complete inventory. Reports should separate newly discovered, newly covered, lost coverage, moved to unknown, and genuinely left scope.

If an account leaves the denominator because privileges were removed and access capability is gone, that is a risk-reducing change. If it leaves solely due to changing a report filter, publish the definition change and do not compare before/after series directly as if they were the same metric.

### 12.2. Targets and alerts must tie to cohorts

Targets may differ between critical administration and systems undergoing migration. Specific thresholds must be approved per organizational requirements; no single average percentage automatically proves all access is safe.

Beyond rate-drop alerts, consider actionable signals: a non-MFA route appearing in a critical tier, expired exceptions, overdue enforcement evidence, stale inventory sources, or newly discovered unassessed privileged accounts.

A 100% rate within measured scope still must be read alongside inventory completeness, required assurance level, and evidence freshness. Do not use that figure to conclude zero risk of session hijacking, privilege abuse, or credential exposure.

## 13. Measurement practices that easily mislead

| Measurement or presentation | Why it misleads | Clarification |
|---|---|---|
| Enrolled MFA counted as covered | Enrollment does not force every route to use MFA | Publish enrollment separately and measure enforcement |
| Only accounts onboarded to PAM | Omits unmanaged administration | Reconcile privileged set from in-scope sources |
| One passing route makes the account covered | Misses fallback or direct access routes | Aggregate requiring all protected routes to pass |
| No logs means exclude from denominator | Makes rarely used accounts or broken sources vanish | Keep in-scope entities and mark unknown |
| Approved exceptions counted as MFA | Mixes risk acceptance with control effectiveness | Keep technical gap, add exception label |
| All service accounts marked N/A | Interactive login paths may still exist | Verify usage type and measure interactive routes if present |
| Keeping old test results indefinitely | Policies and routes may have changed | Attach expiration and invalidation conditions to evidence |
| Using successful MFA count as activity denominator | Non-MFA accesses never appear | Build independent activity set then join auth evidence |
| Averaging group percentages | Small and large groups get equal weight | Aggregate from underlying numerators and denominators |
| Calling all MFA phishing-resistant | Assurance differs across methods | Define and measure required properties separately |
| Zero denominator displayed as 100% | Hides inventory failures or empty data | Display N/A, counts, and source status |

Another mistake is tracking only percentages without absolute gap counts. The percentage may rise because more covered accounts were added while an ultra-sensitive administrative route still lacks MFA. Remediation priority must inspect actual privileges and reachability, not only contribution to the overall percentage.

## 14. Practice exercise: from numbers to actionable tasks

Use simulated data or an authorized test environment. The goal is producing a report that explains every account in the denominator and every entity in the numerator, without needing to operate a specific product.

### Step 1: Lock the measurement contract

Specify snapshot timestamp, environment, account types, standing/eligible handling, required MFA level, counting unit, exception rules, and evidence expiration. Choose account as the unit to apply the lesson's formulas.

### Step 2: Prepare inventory and access routes

Create illustrative data for 10 human accounts with special privileges:

- 6 accounts with complete route catalogs and all routes verified passing.
- 1 account with a passing PAM route but a direct access route confirmed lacking MFA.
- 1 emergency account with a non-MFA route and an active exception.
- 1 account with only expired test evidence.
- 1 newly discovered account lacking a complete route catalog yet.

The last two have no confirmed gap yet and are classified `UNKNOWN`. The emergency account remains a `GAP` under the technical definition, even though its existence is temporarily approved.

### Step 3: Compute results and explain

```text
N = 10
C = 6
G = 2
U = 2

Verified MFA coverage = 60%
Known gap rate        = 20%
Unknown rate          = 20%
```

If the two unknowns and the emergency account were dropped from the denominator, the result becomes 6/7, roughly 85.71%. That number is no longer the metric defined for all 10 accounts and hides three entities requiring management.

### Step 4: Assign actions by root cause

For the direct access route, determine how to enforce equivalent controls or block the route via change management, then re-verify. For the emergency account, check exception expiration and compensating-control evidence. For expired evidence, re-collect or re-test the right routes. For the newly discovered account, complete privilege and route inventory before concluding coverage.

Do not close items solely with a policy-assignment screenshot. Transitioning to `COVERED` requires satisfying all route-catalog and evidence rules in the measurement contract.

### Step 5: Simulate changes and read trends

Suppose the direct-access account is remediated with all routes verified passing, and the expired-evidence account is successfully re-tested. Holding other conditions constant:

```text
C = 8, G = 1, U = 1, N = 10
Verified MFA coverage = 80%
```

If another privileged account with insufficient data is subsequently discovered, the denominator becomes 11 and the rate is 8/11, roughly 72.73%. The report must explain this as inventory expansion, rather than interpreting that the two remediations stopped working.

Deliverables of the exercise include the measurement contract, initial classification table of 10 accounts, route catalog, simulated evidence references, and an action list with owners. Percentages must be reproducible from that data.

## 15. Self-check questions

**All administrators have enrolled in MFA. Why can enforcement coverage still be low?** Because enrollment only proves capability to use a method. Policies may not yet cover the right scope, direct routes may remain, or evidence may be missing for some routes.

**How is an account with three passing routes and one failing route classified?** `GAP`. Counting three passing routes does not remove the ability to obtain privileges via the remaining route without meeting MFA.

**Does an account with no logins during the period count as covered?** No conclusion can be drawn from zero logins. The account may still belong to the denominator; evaluate configuration, access routes, and fresh evidence per definition.

**If PAM does not prompt for MFA again but accepts an IdP session with MFA, can it count as covered?** Potentially yes, if the evidence chain verifies assurance level, identity, application, auth age, and session binding all satisfy policy, and no in-scope bypass routes exist. You cannot conclude solely from the presence or absence of a challenge screen.

**Does an approved break-glass exception increase the numerator?** It does not increase the technical MFA numerator if that route does not satisfy MFA. It is reported as a gap with an active exception and must be governed through separate mechanisms.

**Is a session-based rate higher than an account-based rate a calculation bug?** Not necessarily. The two rates have different units and activity distributions. Inspect definitions and underlying data before comparing.

MFA coverage is valuable when readers can trace from a percentage to the account set, from accounts to access routes, and from each conclusion to fresh evidence. When those links are clear, the metric becomes a basis for closing privileged access protection gaps rather than just a number about MFA rollout.
