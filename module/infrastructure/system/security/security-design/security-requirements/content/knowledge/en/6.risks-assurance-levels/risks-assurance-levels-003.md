# Likelihood and Impact

## 1. Two Foundational Questions in Security Risk Assessment

When a system is exposed to compromise, the development team must answer two distinct questions:

- **Likelihood:** within a defined time horizon and set of conditions, how likely is the scenario to occur?
- **Impact:** if that scenario occurs, how severe will the consequences be for data, operations, people, and the organization?

For example, an API might allow a user to read another customer's records. Internet exposure, how authorization is checked, and error detection capabilities affect likelihood. The type of data read, number of affected individuals, and ability to remediate consequences affect impact.

These two components help the team set priorities, choose security requirements, and determine the level of evidence to gather. They do not by themselves prove a system is secure, nor do they replace describing the scenario accurately.

In security requirements design, the necessary chain is:

**Assets -> threat scenario -> likelihood and impact -> treatment decision -> requirements -> verification -> risk reassessment.**

This lesson uses hypothetical scales, timelines, and figures to illustrate the method. They are not mandatory thresholds for every organization.

## 2. Assessing a Concrete Scenario

### 2.1. Defining the Object Under Assessment

Statements like "API risk is high" or "weak passwords have huge impact" lack the information needed for consistent evaluation. A scenario should state:

| Component | Question |
|---|---|
| Assets and business function | Which data or function needs protection? |
| Actor and conditions | Who or what could initiate the event? |
| Path and weakness | Which components and boundaries does the scenario traverse? |
| Undesired event | Which action or state counts as having occurred? |
| Consequences | How are confidentiality, integrity, availability, or business operations affected? |
| Scope and timeframe | Which environment, version, user group, and assessment horizon? |
| Existing controls | Which measures are active, and how strong is the evidence? |
| Assumptions and uncertainty | What is unknown or could alter the outcome? |

A phrasing template:

> Within [scope and timeframe], [actor] could via [path and conditions] cause [event], leading to [consequences], while [controls and assumptions] apply.

### 2.2. End-to-End Scenario

Consider an order management platform serving multiple companies sharing the service. Each company is a **tenant** with its own data and users.

Scenario **RISK-003**:

> Over the next 12 months, an account from tenant A could modify an object ID or query scope in the API to unauthorizedly read order data belonging to tenant B. The impact under review is returning cross-tenant data via read APIs, potentially repeatable to harvest multiple records. The system currently authenticates users, but object-level and tenant-level authorization coverage has not been fully verified.

Scope includes single-order read APIs, batch APIs, and search APIs capable of returning the same data. Export functionality and global administrative privileges require separate scenarios if attack conditions or consequences differ significantly.

The event being assessed is **at least one unauthorized cross-tenant data return within 12 months**, not merely someone sending a probing request.

```mermaid
flowchart LR
    A["Tenant A account"] --> B["Modify object ID or scope"]
    B --> C["Incomplete tenant or authorization check"]
    C --> D["API returns tenant B data"]
    D --> E["Data exposure and business impact"]
```

This is a chain of assumptions requiring verification. User authentication at the start of the chain does not automatically prevent reading the wrong tenant at the end.

### 2.3. Keeping the Same Scenario When Assessing Both Components

Likelihood and impact must refer to the same event and consequence scope. Do not pair the high likelihood of "someone trying to change an ID" with the worst-case consequence of "the entire database being downloaded" without proving the path between them.

If consequence scopes differ widely, split into:

- One unauthorized read of a single record.
- Repeated exploitation to harvest many records.
- Admin privilege takeover and access to all data.

Scenarios may be related without inherently sharing the same likelihood. When splitting, avoid counting the impact of the same incident multiple times.

## 3. Assessing Likelihood

### 3.1. Likelihood Requires a Time Horizon

"10% likelihood" is not clear enough. You must know whether it is 10% in one day, one year, or the entire system lifecycle, and for which specific event.

A testable phrasing is:

> Estimate the likelihood of at least one unauthorized cross-tenant API data return within 12 months, given the described architecture, usage scale, and controls.

Changing the time horizon can change probability. Do not simply multiply a monthly probability by 12 to derive an annual probability; calculation depends on the event model, conditions, and relationship between time periods.

### 3.2. Influencing Factors

| Factor | Questions to Consider | Usable Evidence |
|---|---|---|
| Exposure | Who can reach the attack surface? | Network flows, API inventory, account registration mechanism |
| Capability and motivation | What skills, permissions, and resources does the actor need? | Exploit path analysis, account prerequisites, data value |
| Exploitability | Does the weakness exist and can it be triggered? | Behavioral testing, code analysis, controlled reproduction |
| Prerequisites | Does it require guessing IDs, having an account, bypassing rate limits, or chaining bugs? | Test results and threat model |
| Preventive effectiveness | Do controls block the exact path? | Object-level, tenant-level, and alternate-path authorization tests |
| Detection and response | Is it detected and stopped before consequences expand? | Drills, logs, alert handling times |
| Rate of change | Do configuration, code, or permission changes easily reintroduce weaknesses? | Change history, recurring bugs, release check coverage |
| Observability quality | Are events and attempts visible? | Log coverage, retention duration, real detection capability |

Do not infer likelihood from a single factor. "On the Internet" does not mean guaranteed exploitation; "requires login" does not mean hard to occur if anyone can create an account or accounts are frequently compromised.

### 3.3. Distinguishing Attempts, Incident Frequency, and Probability

These three quantities are not the same:

- **Attempt count:** how many attack requests or actions are observed.
- **Incident frequency:** how many incidents per definition occur in a unit of time.
- **Probability:** likelihood that a defined event occurs within the chosen time horizon.

One million blocked requests do not prove that compromise probability is one million times higher than another system. That data must be placed in the context of control quality, traffic volume, detection capability, and incident definitions.

A successful exploit test proves an exploit path exists under test conditions. It does not by itself tell you the probability of a real incident in the coming year.

### 3.4. Conditions in an Attack Chain May Be Dependent

For two events A and B, the probability relation is:

**P(A and B) = P(A) × P(B | A).**

Here, P(B | A) is the probability of B given that A has occurred. Replacing it with P(B) is only valid with proper justification of independence.

For example, compromising an account and being able to use that account to read data might both depend on a misconfigured permission setup. Do not treat steps as independent and multiply guessed numbers to fabricate a precise-looking result.

When data is insufficient, describing conditions, estimate ranges, and uncertainty is usually more useful than a probability with many decimal places.

### 3.5. No Recorded Incidents Does Not Prove Low Likelihood

Distinguish among:

- No incidents occurred within sufficiently reliable observational data.
- Incidents occurred but went undetected.
- Indicators existed but were not investigated or classified.
- New system with too short an observation window.

For RISK-003, if logs do not record the caller's tenant and the target object's tenant, a history of "no cross-tenant access recorded" has limited value. Improve evidence instead of downgrading the assessment.

## 4. Assessing Impact

### 4.1. Impact Is the Consequence When the Scenario Occurs

Impact assessment must consider the defined event, data scope, and business context. Do not just ask "is the data sensitive?"—also determine how much data is exposed, who is affected, what it can be used for, and how far it can be remediated.

Common dimensions to examine:

| Impact Dimension | Example |
|---|---|
| Confidentiality and privacy | Exposure of contacts, order history, internal tenant info |
| Integrity | Altered data causing wrong shipping, reconciliation, or decisions |
| Availability | Inability to look up or process orders when needed |
| Operations | Process halts, manual workarounds, investigation, and recovery |
| Financial loss | Response, recovery, outage costs, and lost business |
| Commitments and applicable obligations | Failure to meet customer responsibilities or mandatory requirements |
| Reputation and relationships | Loss of trust, loss of customers or partners |
| People | Consequences to individuals or safety in relevant contexts |

Not every scenario has major impact across every dimension. Since RISK-003 is unauthorized data reading, do not add data-modification consequences unless a corresponding attack path exists.

### 4.2. Scope of Impact Matters More Than a Generic Label

Determine:

- Can one record, one tenant, or multiple tenants be affected?
- Is data exposed once or harvestable repeatedly?
- Are secrets included that enable further access expansion?
- How long do consequences last?
- Can the data be replaced, revoked, or corrected?
- Does the incident spill over to other systems or business functions?

Downloaded data cannot be recalled merely by shutting down the API. Conversely, restoring backups may support integrity and availability, yet it does not erase the consequences of data already disclosed.

### 4.3. Typical, Credibly Severe, and Extreme Impacts

Distinguish:

- Typical consequences under the conditions examined.
- Severe consequences with a plausible path of occurrence.
- Extreme scenarios requiring multiple unverified extra conditions.

The organization must choose a convention for decision-making and state it clearly. If using credibly severe consequences, state the path leading to them; do not assume the worst imaginable outcome for every scenario.

For RISK-003, multi-order harvesting feasibility requires examining ID predictability, search functionality, query limits, detection time, and data scope per response.

### 4.4. Avoiding Double-Counting Impact

Outage costs, manual workaround costs, and lost revenue can overlap. When aggregating, clearly indicate which components are already included within others.

If assessing across multiple dimensions, a policy rule selecting the highest rating can avoid averaging out a severe impact in one dimension. This is a decision rule requiring approval, not a natural measurement of loss.

## 5. Choosing Assessment Scales and Prioritization Rules

### 5.1. Qualitative Likelihood Scale

When data is insufficient to estimate probabilities, a qualitative scale can be used. Scales need guidance so teams interpret the same level consistently.

The table below is an illustrative scale for the same 12-month assessment window. Descriptions are bases for reasoning, not sufficient conditions for automatic level assignment.

| Level | Name | Typical Basis to Consider |
|---|---|---|
| L1 | Very low | Occurrence path requires rare or absent conditions; preventive controls have strong evidence across relevant scope |
| L2 | Low | Scenario remains feasible but limited by verified conditions or controls; uncertainty remains to monitor |
| L3 | Medium | Plausible occurrence path and access opportunity exist; evidence of exploitability or control effectiveness is incomplete |
| L4 | High | Exploit path is feasible, prerequisites easily met, and controls insufficiently effective in critical scope |
| L5 | Very high | Strong basis that scenario easily repeats under operating conditions, with frequent opportunity or clear signs of exploitation |

Do not default to L3 simply because it is "unknown." Missing data is an uncertainty attribute to record separately. If a well-supported level cannot yet be chosen, use a range and prioritize gathering evidence.

Levels L1–L5 are ordinal. They do not correspond to 1%, 2%, 3%, 4%, 5% or any probability. If an organization uses probability thresholds, it must clearly define ranges, estimation methods, and calibration data.

### 5.2. Qualitative Impact Scale

An impact scale should reflect business context and include examples distinguishing levels. The following table only illustrates how to build a scale; assigning a level must rely on substantiated consequences.

| Level | Name | Example Consequence Level |
|---|---|---|
| I1 | Negligible | Local discrepancy, easily handled in daily work, no significant consequences beyond a small scope |
| I2 | Minor | One group affected, bounded remediation needed, core operations continue and consequences are reversible |
| I3 | Significant | A key business function or customer group affected, requires organized response and recovery |
| I4 | Severe | Large customer scope, major disruption, or disclosure creating hard-to-remediate consequences, strongly impacting commitments and relationships |
| I5 | Critical | Widespread or prolonged impact, hard-to-reverse consequences, severe threat to operations or people in relevant context |

For practical use, the organization must add thresholds per dimension: outage duration, number of affected people or tenants, data types, costs, and recoverability. Do not borrow thresholds from another business without evaluating suitability.

In this example, the aggregation convention takes the highest level among dimensions with recorded plausible consequences. Not every dimension must reach I4 for a scenario to be rated I4.

### 5.3. Likelihood–Impact Matrix

A matrix helps consistently apply an approved prioritization rule. This is an illustrative matrix, not a probability formula.

| Likelihood \ Impact | I1 | I2 | I3 | I4 | I5 |
|---|---|---|---|---|---|
| L1 | Low | Low | Medium | Medium | High |
| L2 | Low | Medium | Medium | High | High |
| L3 | Medium | Medium | High | High | Very high |
| L4 | Medium | High | High | Very high | Very high |
| L5 | High | High | Very high | Very high | Very high |

This matrix reflects the choice that I5 consequences still warrant high priority even when likelihood is low. Another organization may choose different rules, but must explain and apply them consistently.

"High" or "Very high" does not by itself define who may approve a release. Corresponding governance policies are needed, such as decision authority, remediation deadlines, and conditions for continued operation.

### 5.4. Limitations of Multiplying Scores

Computing "risk score = likelihood score × impact score" can be used as an internal ranking rule if clearly defined by the organization. However:

- Ordinal scores are not probabilities or loss units.
- L4 does not inherently have double the likelihood of L2.
- Equal products do not prove two risks are equivalent.
- A single total score can mask a rare scenario with very large consequences.
- Replacing a 1–3 scale with 1–5 can change priority rankings even though reality has not changed.

If scores are used, retain the likelihood–impact pair, rationale, and uncertainty rather than keeping only the combined number.

### 5.5. When Quantitative Data Is Available

In a simple model with at most one event in the assessment horizon and zero loss if the event does not occur:

**Expected loss = P(event) × E[loss | event occurs].**

Purely hypothetical example: probability 0.1 and conditional average loss of 100 conventional units yield an expected loss of 10 units in that period.

A result of 10 does not mean every period loses exactly 10, nor does it fully capture the tail possibility of very large consequences. For repeatable incidents, overlapping consequences, or dependencies, a more suitable model is required. Do not substitute L3 for probability and I4 for loss and interpret their product as expected loss.

## 6. Recording Uncertainty and Confidence

### 6.1. Every Assessment Must Identify Unknowns

Common uncertainties include:

- Incomplete inventory of APIs, copies, or access paths.
- Untested batch and search queries.
- Unknown actual data returned on error conditions.
- Missing logs to assess exploitation activity.
- Unknown number of objects reachable through repeated access.
- Assumptions about controls not yet tested in the corresponding environment.

Ranges like "L2–L4, I3–I4" can be recorded with reasons. Do not take the midpoint to create an appearance of certainty.

### 6.2. Confidence Is Not Risk Level

A risk can be rated "High, low confidence" if consequences are severe but evidence is lacking. A "Low, high confidence" risk requires strong evidence for the defined scope and assumptions.

Confidence can be recorded by convention:

| Level | Evidence Characteristics |
|---|---|
| Low | Many critical assumptions, narrow test scope, or stale data |
| Medium | Direct evidence for part of the path, gaps remain affecting conclusion |
| High | Direct evidence matching version and scope; key assumptions tested |

"High" does not mean absolute certainty. Evidence still has boundaries and can lose relevance as the system evolves.

### 6.3. Reducing Uncertainty Through Concrete Tasks

For RISK-003, instead of writing "needs more testing," create tasks:

| Unknown | Action Required | Decision-Supporting Output |
|---|---|---|
| Which APIs can return orders? | Inventory read, batch, search, and alternate paths | Scoped list with owners |
| Are tenant permissions checked everywhere? | Test and review authorization enforcement points | Blocked paths, untested paths, paths with discrepancies |
| Can multiple records be harvested? | Controlled testing with synthetic data and safety limits | Substantiation of consequence scope |
| Do logs show cross-tenant access? | Generate synthetic events and verify visibility | Coverage and detection gaps |

Prioritize gathering evidence that can alter important decisions. You do not need to wait until all uncertainty disappears before implementing clear, feasible risk-reduction measures.

## 7. Distinguishing Pre-Treatment, Current, and Post-Treatment Risk

### 7.1. State Control Conventions Explicitly

Organizations may use "inherent risk" under different conventions. In this lesson:

- **Inherent risk:** assessment assuming selected controls for treating the scenario are excluded, while retaining the described system context.
- **Current risk:** assessment counting controls currently in effect, with available evidence.
- **Target risk:** expected level after completing proposed measures.
- **Verified residual risk:** assessment after measures are implemented and verified within the stated scope.

Record precisely which controls are excluded or included. Do not strip away all system properties and evaluate an irrelevant hypothetical situation.

### 7.2. Controls Can Affect the Two Components Differently

| Control | Possible Primary Effect | Caveat to Watch |
|---|---|---|
| Tenant and object authorization checks | Reduces likelihood of unauthorized reads via controlled paths | Does not reduce data impact if another path still leaks |
| Restricting returned fields | Can reduce scope of exposed information | Must inspect all output paths and linkability |
| Separating data scope, reducing copies | Can limit consequence scope | Depends on degree of independence and shared permissions |
| Alerting and early response | Can limit exploitation duration and consequence scale | Must prove detection capability and response times |
| Backups and recovery | Reduces some integrity and availability consequences | Does not recall already disclosed data |
| Protecting authentication secrets | Reduces some account or service compromise paths | Does not fix authorization bugs for legitimate accounts |

Effects depend on the scenario. Do not mark both likelihood and impact as lowered merely because a control was added.

### 7.3. Example Updates to RISK-003

Suppose verification progresses as follows. This is an illustrative sequence, not test results of a real system examined in the lesson.

| State | Evidence and Assumptions | Rating on Illustrative Scale |
|---|---|---|
| Initial | User accounts and APIs exist; insufficient evidence on tenant permissions and read scope | Record range L2–L4, I3–I4; low confidence, needs verification |
| After reproduction | Batch API returns cross-tenant data with an ordinary account; repeatable across multiple records under test conditions | L4, I4, Very high; direct basis on exploit path, still separate uncertainty on real-world frequency |
| Treatment plan | Propose uniform authorization checks and additional tests | Target L2, I4; not yet recorded as verified residual |
| Post-implementation, verified | In-scope paths tested; discrepancies fixed; release checks and change monitoring in place | May propose L2, I4, High, with scope, limits, and review approver |

Impact remains I4 in this example because if data is still exposed via an unknown path, consequences remain severe. Reducing impact requires evidence of changed consequence scope, such as removing unnecessary data and verifying isolation.

Under the chosen matrix, L2–I4 is still "High." Thus, completing a bug fix does not automatically mean the risk is acceptable.

## 8. From Likelihood and Impact to Assurance Level

**Assurance level** describes the substantiated level of confidence that security requirements are met within a defined scope. It relates to completeness, quality, and independence of evidence.

Distinguish:

| Concept | Content |
|---|---|
| Likelihood | Possibility of scenario occurring under chosen conditions and timeframe |
| Impact | Consequences when scenario occurs |
| Risk assessment confidence | Substantiated certainty of likelihood and impact judgments |
| Requirement assurance level | Confidence generated by evidence that design and implementation meet requirements |

High risk typically requires deeper or more independent evidence before making decisions. However, do not assign a single "assurance level" to an entire system based solely on one risk score.

An internal evidence-planning approach might be:

| Decision Need | Ways to Strengthen Evidence |
|---|---|
| Processing paths with limited impact | Inspect requirements, configuration, and behavior in stated scope |
| Sensitive data or high privileges | Add threat modeling, negative cases, failures, permission changes, and alternate paths |
| Boundaries with severe consequences | Add independent review, scoped adversarial testing, drills, and evidence completeness checks |

This is an illustrative way to organize work, not certification level names under an external standard. The chosen level must tie to a specific decision, such as releasing a multi-tenant read API or accepting an exception.

## 9. Translating Assessment Results into Security Requirements

"Reduce cross-tenant access risk" is not enough to implement. Mandatory behaviors, conditions, limits, and verification methods must be written out.

A usable requirement template:

> For [asset and scope], when [condition], [system or role] must [behavior]. Limits are [objects, fields, duration, or threshold]. Evidence comprises [outputs]. Passes when [observable outcome].

### 9.1. Illustrative Requirements for RISK-003

The time limits below are hypothetical choices for this scenario. Feasibility and impact must be assessed before applying to a real system.

| ID | Requirement | Verification and Evidence |
|---|---|---|
| LR-AUTH-01 | Every API in the order-reading scope must verify identity and session status server-side before returning data. Caller tenant must be derived from a trusted source, not taken from a self-declared header as the sole basis. | Test missing session, expired session, invalid token, and tampered tenant in request. Record results per inventoried path. |
| LR-AUTHZ-01 | Each read request must check permissions for action, tenant, and object. Batch, search, pagination, and relation-expansion APIs must not return records or fields outside authorized scope. | Use synthetic tenants and accounts; try swapping IDs, mixing objects in batch queries, and accessing via alternate paths. Compare contents plus side-channel info that could leak data. |
| LR-DATA-01 | Ordinary order-processing roles receive only the owner-approved field set for the business function. Full contact info requires separate permission; new storage model fields do not automatically appear in responses. | Inspect API responses, nested fields, errors, and downloaded files. Add a test field absent from output policy and confirm it is not returned. |
| LR-REV-01 | Within at most 5 minutes from when the authorization management system receives a valid revocation decision, corresponding read permissions must lose effect across in-scope paths, including existing sessions, tokens, and permission caches. | Open session before revocation, record start timestamp, and retry across each path after deadline. Record policy version and cache TTL configurations. |
| LR-LOG-01 | Access decisions must generate events containing identity, caller tenant, action, appropriate object or scope, outcome, timestamp, and request ID. Target scope is logged only when verified from a trusted source. Do not log tokens, entire orders, or full contact details. | Generate allow, deny, and error cases; use synthetic marker values to verify they are not logged outside structure. Check read, edit, and delete permissions on log store. |
| LR-DET-01 | Upon receiving 5 tenant-scope denial events for the same identity within a 5-minute window, detection must raise an alert within at most 60 seconds of the fifth event. On-call contact must acknowledge within at most 15 minutes of alert creation. | Generate synthetic event sequence, measure alert creation and acknowledgment time. Verify alert holds enough references for investigation without raw order data. |
| LR-FAIL-01 | If tenant or valid authorization policy cannot be verified, the system must not return order data under a default-allow branch. Cached policies must have an expiration and still satisfy LR-REV-01. | Disrupt dependency in test environment, use expired policy, and test failure branch. Outcome must not open permissions beyond approved design. |

LR-AUTH-01 handles identity conditions, whereas LR-AUTHZ-01 handles data permissions. A legitimately logged-in user still might not be allowed to read a specific order.

LR-DET-01 generates signals based on chosen thresholds; it does not prove every exploitation attempt is detected. Actors could act below the threshold or via an unlogged path. Record this limitation when assessing control effectiveness.

### 9.2. Linking Requirements to Both Risk Components

| Requirement | Rationale of Effect |
|---|---|
| LR-AUTH-01, LR-AUTHZ-01, LR-FAIL-01 | Aims to block unauthorized read paths, helping reduce likelihood if fully enforced and verified |
| LR-DATA-01 | Restricts data per response, potentially reducing part of impact if outputs and other paths are also controlled |
| LR-REV-01 | Limits how long stale permissions remain usable in revocation scenarios |
| LR-LOG-01, LR-DET-01 | Supports awareness and response; impact reduction depends on coverage and handling effectiveness |

Do not assign a fixed likelihood-reduction percentage to each requirement and add or multiply those percentages without an appropriate model and data.

### 9.3. Requirements, Tests, and Decisions Must Be Traceable

A traceability table should connect:

**RISK-003 -> assumptions and attack paths -> requirements -> enforcement points -> test scenarios -> evidence -> residual decision.**

For example, LR-AUTHZ-01 needs evidence across single-read, batch, and search APIs. A passing test on the single-read API is insufficient to conclude the entire requirement is met.

Evidence must record application version, policy, environment, test data, test identities, and limitations. Do not use real customer data when synthetic data suffices to prove behavior.

## 10. Decision-Making and Reassessment

### 10.1. Choosing Treatment Options

After establishing likelihood and impact, consider:

- **Avoid:** stop or change the activity creating the scenario, such as omitting a feature without clear need.
- **Reduce:** change design or operations to lower likelihood, impact, or both with supporting evidence.
- **Share or partially transfer consequences:** through appropriate agreements or mechanisms; understand retained responsibilities and remaining risk.
- **Accept:** an authorized party decides to proceed within stated scope, conditions, and duration.

Using a vendor does not make risk disappear. Internal acceptance does not remove applicable mandatory obligations either.

### 10.2. Minimum Decision Record

| Field | Content |
|---|---|
| Scenario and scope | Assets, paths, event, consequences, and timeframe |
| Assessment | Likelihood, impact, aggregation rules, and confidence |
| Basis | Direct evidence, observation sources, assumptions, and gaps |
| Measures | Requirements to implement, task owners, and due dates |
| Post-treatment assessment | Target level or verified residual level, clearly distinguished |
| Decision | Authorized approver, conditions for permission, and rationale |
| Validity | Decision date, expiration date, or review schedule |
| Reassessment triggers | What changes require revisiting the conclusion |

The risk owner must hold authority over the consequences being accepted. Technical teams can supply analysis and evidence, yet cannot substitute for the decision authority merely because implementation finished.

### 10.3. When Should Reassessment Occur?

Do not wait only for a fixed cycle. Trigger events may include:

- Adding new APIs, batch jobs, data exports, or integrations.
- Changing tenant models, identity systems, or permission policies.
- Collecting new fields, scaling up, or changing data recipients.
- Discovering new vulnerabilities, discrepancies, incidents, or exploit paths.
- Tests showing controls do not work as assumed.
- Changing vendors, deployment regions, or critical dependencies.
- Evidence becoming stale or no longer matching the release.

Track counts of inventoried and verified paths, permission revocation times, event coverage, and response times. These metrics support updating assessments; they do not automatically equate to incident probability.

### 10.4. Do Not Use Total Scores to Mask Hard Decisions

Two scenarios may sit in the same "High" cell yet need different treatments. One scenario happens frequently with recoverable consequences; another happens rarely with hard-to-reverse consequences.

Records must preserve the nature of consequences, affected people, uncertainty levels, and reasons for acceptance or prioritization. Matrices are decision-support tools, not automated approval mechanisms.

## 11. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Rating "system is high risk" with no scenario | Teams are scoring different events | Specify actor, path, event, consequences, and timeframe |
| Treating scan or probe counts as compromise probability | False conclusions on likelihood | Distinguish attempt counts, incidents, and probability |
| Omitting timeframe | Cannot compare or test assumptions | Use the same assessment horizon when comparing |
| Requiring login means low likelihood | Misses unauthorized actions by valid accounts | Analyze permissions by action and object |
| No incidents seen so rating very low | Ignores observation limits | Assess log coverage and detection capability |
| Using worst imaginable consequence | Impact lacks basis, hard to prioritize | State the path to credibly severe consequences |
| Pairing likelihood of mild event with consequences of another | Assessment inflated or inconsistent | Keep likelihood and impact on the same scenario |
| Multiplying attack steps as if independent | Produces unsubstantiated probabilities | Use conditional dependencies or record qualitatively |
| Taking L3 × I4 as expected loss | Ordinal scores misinterpreted as units | Separate internal ranking from quantitative models |
| Installing a control lowers both likelihood and impact | Overestimates effectiveness | State clearly which component the control affects |
| Recording target level as residual level | Decisions based on unexecuted work | Update only after implementation and verification |
| Using backups to reduce data leak impact | Misses irrevocable consequences | Separate confidentiality impact from integrity and availability |
| High risk yet only testing happy paths | Insufficient evidence for critical boundaries | Test denials, failures, alternate paths, and permission changes |
| Accepting every "High" the same way | Hides differing consequences and uncertainty | Preserve rationale and appropriate decision authority |

## 12. Practice Exercise

A service lets staff download order reports. Reports are generated by background jobs and stored for later download. Users can change assigned groups or have permissions revoked while a job is queued.

Tasks:

1. Write a scenario where a user receives an out-of-scope report after revocation.
2. Define the event counted as occurring and the assessment horizon.
3. List at least four factors affecting likelihood, separating knowns from assumptions.
4. Assess impact across data, number of people or tenants, forwardability, and remediation.
5. Select a likelihood–impact level or range on a defined scale; record confidence.
6. Write requirements to recheck permissions on job execution, file download, and expiration.
7. Describe tests for old sessions, queued jobs, old download links, and policy-source failure cases.
8. Record target risk and required evidence before proposing a residual rating.

Self-assessment questions:

- Is likelihood describing an attempt or an unauthorized data receipt?
- Are consequences from different scenarios being combined?
- Once a file is downloaded, what consequences can permission revocation still reduce?
- Which changes actually reduce likelihood, and which limit impact?
- Who holds authority to accept residual risk, and does the decision have an expiration?

A useful assessment helps readers understand the scenario, basis, and next decisions. Likelihood and impact deliver value when they lead to clear requirements, appropriate evidence, and accountable reassessment across the development lifecycle.
