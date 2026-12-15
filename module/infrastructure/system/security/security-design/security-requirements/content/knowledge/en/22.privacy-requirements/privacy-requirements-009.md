# Privacy impact assessment

## 1. Why Can a Secure System Still Cause Privacy Impact?

An attendance application encrypts its database, uses TLS, and enforces access controls as designed. However, the app collects employees' locations continuously, even outside working hours; managers can use that history to infer personal routines.

There need not be a security vulnerability or compromised account in this scenario. Privacy impact can stem directly from the designed feature and legitimately granted permissions.

A **Privacy impact assessment**, commonly abbreviated PIA, is a structured evaluation activity aimed at understanding how data processing affects people, identifying options to reduce impact, and making informed decisions prior to or during the deployment lifecycle.

In the security requirements module, outputs must go further than a comment saying "there is a risk." A PIA must help establish a traceability chain:

```text
Business objective
    -> data processing activity
    -> potential impact on people
    -> design decisions and controls
    -> measurable requirements
    -> test evidence
    -> residual risk and deployment decision
```

Lesson learning objectives:

- Scope a PIA from processing activities rather than merely a list of databases.
- Distinguish privacy risks from information security risks.
- Analyze necessity, proportionality, and lower-impact alternatives.
- Write impact scenarios specifying affected people, causes, and concrete consequences.
- Translate planned measures into requirements with owners and test oracles.
- Distinguish expected risk reduction from evidence-verified risk reduction.
- Maintain the assessment when purposes, data, vendors, or architecture change.

This lesson presents product and engineering specification methods. Document names, triggers for mandatory assessment, consultation workflows, and decision authorities vary across organizations and applicable contexts. Context- and region-dependent rules must be confirmed as project inputs; never infer from having a document titled "PIA" that all related obligations are satisfied.

## 2. Distinguishing PIA from Related Activities

| Activity | Core Question | Typical Outputs Needed |
| --- | --- | --- |
| Threat modeling | Which actors or conditions make the system violate security goals? | Threat scenarios, trust boundaries, controls |
| Security assessment | Are security controls designed and implemented properly? | Findings, evidence, remediation requirements |
| PIA | How could processing affect people and what should change? | Impact analysis, alternatives, requirements, decisions |
| Applicable policy review | Which conditions or limits govern the processing activity? | Confirmed policy requirements and decisions |
| Functional testing | Does the system fulfill its specified contract? | Results against oracles and coverage scope |
| Privacy notice | What must affected people learn, and at what point? | Copy, delivery boundaries, and matching evidence |

These activities share information without replacing one another.

Encryption mitigates certain data-exposure threats. It does not prove continuous collection is necessary. A thorough notice improves transparency without making every processing purpose appropriate. Clicking consent also does not erase requirements for authorization, accuracy, or retention limits.

In some organizations, the term DPIA refers to a process with specific triggers and rules. When encountering that term, check the project's applicable definition rather than assuming PIA and DPIA are always identical or always distinct by a fixed formula.

## 3. Screening When Assessment Is Needed and Depth of Analysis

Start a PIA while alternatives remain changeable, not after database schemas and integration contracts are frozen.

A screening step can ask:

- Is there a new purpose or new use for existing data?
- Does it track behavior, location, or link activities across contexts?
- Is there data capable of causing major harm if misused or further inferred?
- Are there groups who struggle to refuse, understand info, or contest decisions?
- Are there evaluations, rankings, or decisions altering someone's opportunities?
- Is there sharing with new parties, expanded access scope, or changed processing locations?
- Is there increased scale, retention duration, or data linkability?
- Is there technology new to the organization or lacking behavioral evidence for a component?
- Are there complaints, incidents, or findings showing old assumptions no longer hold?

These are analytical signals, not an automated checklist deciding legal duties.

Screening outputs need rationale, scope, accountable owner, and open unknowns. Never store merely a "PIA not needed" checkbox.

Assessment depth must match impact. Changing a button color need not follow the same workflow as adding location tracking. Yet a small UI tweak can carry major impact if it makes declining a new purpose harder.

## 4. Locking Scope, Objectives, and Affected Groups

### 4.1. Business Objectives Must Be Specific Enough to Test Necessity

"Improve efficiency" is too vague to justify collecting precise location.

A clearer objective:

> Confirm an employee performs clock-in at an assigned shift's authorized workplace within the shift window.

This objective allows asking whether full-day movement history is required. If the organization wants to evaluate productivity, that is a separate purpose needing independent description and assessment.

Never use one umbrella purpose name to bundle attendance, dispatch, internal ads, and behavioral ranking into a single need.

### 4.2. Minimum Scope of an Assessment

| Component | Details to Specify |
| --- | --- |
| Feature | Which flows, APIs, jobs, and configs are assessed |
| Version | Build or architectural revision and matching policies |
| People groups | Employees, customers, non-account holders, or people appearing in documents |
| Data | Directly supplied, observed, inferred, and derived data |
| Participants | Operations teams, partners, vendors, and output viewers |
| Purposes | Which goal each activity serves |
| Locations and environments | Devices, services, storage, and processing locations in scope |
| Lifecycle | Collection, use, sharing, storage, deletion, backup, recovery |
| Out of scope | Unassessed parts and rationale; never hide relevant dependencies |
| Assumptions | What is assumed true and its confirming source |
| Owners | Who supplies info, implements changes, and decides |

Scope must cover derived data. A boolean "present at site" flag can still relate to an individual even without storing full coordinates.

### 4.3. Affected People Are Not Only Account Users

A support document may contain colleagues' or customers' data. A location app can reveal where a user lives and their associations with others.

Identify both directly and indirectly affected groups. Never assume the UI operator can speak for everyone appearing in the data.

## 5. Diagramming Data Flows Clearly Enough to Spot Impact Sites

A diagram for the hypothetical attendance case:

```text
Employee device
    | clock-in action, device data, location info per design
    v
Attendance API
    |                         |
    v                         v
Business database        Logs / traces / queues
    |
    +--> Manager screen
    |
    +--> Reports or analytics service
    |
    +--> Backups --> recovery environment
```

This diagram is only a starting point. For each arrow, ask:

- Which fields are actually sent, not just documented?
- Who can read or modify them?
- Can recipients reuse data for other purposes?
- Are there caches, replicas, temp files, or history tables?
- Does data enter logs when requests fail?
- Do retry jobs extend retention or resend externally?
- When deleted in the primary system, which copies persist?
- Can restores bring expired data back into serving?

SDKs, observability libraries, and support tools belong in the flow if they receive data. Never omit them from a PIA simply because they sit outside the primary database.

Transformations like hashing IDs, swapping names for codes, or dropping fields do not prove data no longer relates to an individual. Evaluate linkability, auxiliary data, and the context of parties with access.

## 6. Gathering Evidence and Input Without Creating Extra Risk

Inputs can draw from:

- Business descriptions and architectures.
- Data inventories, deployment configs, and access controls.
- Observing requests in controlled environments.
- Retention policies and recovery procedures.
- Service terms, settings, and vendor capabilities.
- Interviews with product, ops, support, and suitable representatives of affected groups.
- Relevant incidents, feedback, and test evidence.

Separate **claimed**, **configured**, and **observed**. A vendor claiming support for disabling payload logging does not prove the project's tenant actually enabled that config.

Consultation must suit power dynamics between parties. In workplace settings, "no issues" stated in front of managers does not prove employees feel free to raise concerns.

You do not need real full-organization location history to prove continuous tracking is risky. Use synthetic data, de-identified examples, and lower-collection consultation methods.

Interview notes or feedback records themselves can hold sensitive info. Limit readership, retention, and granularity before filing them in assessment records.

## 7. Testing Necessity and Proportionality

### 7.1. Three Questions to Answer Separately

1. **Is the objective concrete and confirmed?** Never evaluate collection against vague slogans.
2. **Are this data or processing method necessary for that goal?** Demonstrate real contribution, not mere engineering convenience.
3. **Is there an option achieving the goal with lower impact?** Compare effectiveness, security risks, UX, and cost.

Implementation cost is a factor, yet "we already installed this SDK" is never proof that everything the SDK collects is necessary.

### 7.2. Comparing Options Before Adding Controls

| Hypothetical Option | Value for Attendance | Impacts to Examine | Evidence Needed |
| --- | --- | --- | --- |
| Continuous all-day location | Far exceeds current objective | Off-shift tracking, routine inference | Necessity rationale and separate purpose if still proposed |
| Location at clock-in action | Ties to a single event | Still exposes exact presence point | Accuracy needs and proof of zero background collection |
| On-device check, send match outcome | Reduces server location data | Outcome still personal; client spoofable | Trustworthiness, anti-tamper, and actual payload checks |
| On-site code or verifier device | Can reduce GPS need | Code-sharing, replay, or accessibility risks | Threat model and anti-fraud verification tests |
| Controlled manual exception flow | Handles edge cases | Extra steps, potential secondary data | Volume, fairness, and access permissions |

Lower-collection options do not automatically satisfy every anti-fraud goal. If the server blindly trusts an "at site" boolean from clients, handle spoofing risks explicitly.

Conversely, spotting a spoofing risk in one option does not prove continuous tracking is the only choice. Keep comparing actual verification needs against each option's impact.

### 7.3. Never Use Notices to Replace Data Minimization

Disclosing "we track location all day" improves description without answering necessity. Check whether collection can be omitted, coarsened, throttled, or time-boxed before simply adding explanatory text.

## 8. Writing Impact Scenarios Instead of Bare Risk Labels

A usable scenario can follow the template:

> Because of condition or design X, actor or process Y can perform Z on data D, affecting group G and causing consequence H.

Example:

> Because attendance reports let managers view exact coordinates of all employees across months, authorized report viewers can infer personal routines unrelated to shift confirmation, causing loss of personal privacy and surveillance risks for employees.

This scenario names data, permissions, timeframe, affected people, and harm. It guides concrete mitigations far better than writing "privacy risk exists."

An initial scenario set:

| ID | Condition and Event | Affected Group | Potential Consequence |
| --- | --- | --- | --- |
| PR-01 | Background collection builds off-shift location history | Employees | Exposes routines, surveillance, loss of autonomy |
| PR-02 | Reporting permissions enable excessive inference | Employees | Data misused for evaluations outside original purpose |
| PR-03 | Bad location or clock auto-marks employee absent | Clock-in users | Lost pay/benefits or forced to contest erroneous decisions |
| PR-04 | Error logs capture full requests containing location | Employees | Actual access scope exceeds business design |
| PR-05 | Analytics joins identifiers across sources | Employees and contacts | Builds profiles outside contexts users expect |
| PR-06 | Restore brings expired records back to screens | Employees | Data exposure exceeds retention policy |
| PR-07 | Exception workflow demands excessive private details | Users hit by errors or lacking devices | Unequal burden and heavier collection than peers |

Not every scenario involves an attacker. A management policy, business algorithm, or default config can create impact too.

Distinguish organizational impacts from individual impacts. Complaint-handling costs are the organization's problem; mis-evaluation, lost opportunities, or exposed whereabouts are harms to the person. A PIA should never score solely by corporate financial loss.

## 9. Estimating Risk with Assumptions and Uncertainty

### 9.1. Distinguishing Three Risk States

- **Initial risk:** based on the design prior to proposed added mitigations, noting existing controls.
- **Expected residual risk:** estimate assuming planned mitigations deploy and work as intended.
- **Evidence-verified residual risk:** based on actual design and verification results within tested scope.

Never list "planned" controls and immediately mark the risk mitigated.

### 9.2. Example Internal Scale

An organization may use an ordinal 1–4 scale:

| Score | Likelihood | Impact on Individuals |
| --- | --- | --- |
| 1 | Unlikely under defined conditions, supported by controls and evidence | Minor inconvenience, narrow scope, quickly reversible |
| 2 | Plausible in certain real situations | Limited loss of control or harm, requires intervention to fix |
| 3 | Clear path or significant exposure frequency | Serious harm to opportunities, finances, reputation, or autonomy |
| 4 | Easy to occur or hard to control in current design | Very severe, lasting, hard-to-reverse harm or personal safety risk |

Descriptions must be calibrated to organizational context. Never treat this table as a universal mandate.

`R = L × I` can aid internal prioritization. Remember it operates on ordinal ranks, not quantitative probability times monetary loss. Dropping from 16 to 4 does not prove real risk fell 75%.

If vendor behavior is unknown, do not default `L = 1`. Record the unknown, working assumptions, and evidence required.

### 9.3. Do Not Let Low Composite Scores Hide Severe Consequences

A surveillance scenario may carry `I = 4`. After access limits, reviewers expect `L` to drop from 3 to 1, moving `R` from 12 to 4. The harm remains severe if triggered.

Decision rules can require separate review for any `I = 4` scenario regardless of composite score. Mandatory policy limits also cannot be waived merely because a product falls below a threshold.

Assessments must capture affected population size, vulnerable groups, detectability, remediability, and estimation confidence. Never collapse everything into one number and lose the explanation.

## 10. Selecting Controls by Cause of Impact

Prioritize avoiding or reducing processing before merely adding protective wrappers around collected data.

| Decision Type | Example in Attendance Case | Limitations to State |
| --- | --- | --- |
| Drop unnecessary activity | Do not collect location outside clock-in action | Must verify actual SDKs and background services |
| Minimize data | Omit full coordinates when coarser outcome suffices | Verify business accuracy and anti-spoofing |
| Limit purpose | Forbid using attendance data for behavioral rankings | Requires permission bindings, pipeline guards, change governance |
| Restrict access | Managers view only assigned teams and needed info | Exports, support tools, and batch jobs must also enforce |
| Shorten retention | Policy with clear clocks and cleanup jobs | Backups, history, and restores retain separate lifecycles |
| Increase transparency | Explain collection timing and exception paths | Does not replace necessity or authorization |
| Improve accuracy | Never infer "absent" from failing location sources | Needs controlled reconciliation and correction workflow |
| Mitigate harm | Offer appeal and review channels | Must measure turnaround time and availability |
| Protect data | Encryption, log filtering, separation of duties | Does not stop authorized users from excessive legitimate use |

Detective controls differ from preventive ones. Audits help catch anomalous access after the fact, yet do not guarantee unauthorized eyes never saw the data.

Vendor contracts must tie to configs, permissions, and evidence. A no-payload-retention clause fails if an SDK or service account still transmits and stores payloads by default.

## 11. Translating PIA Outcomes into Technical Requirements

### 11.1. Every Requirement Must State How It Is Accepted

Template wording:

> Within scope X and condition Y, component Z must exhibit behavior A; on failure it must do B; evidence C enables verification.

An illustrative derived requirement set:

| ID | Requirement | Related Risks | Test Oracle |
| --- | --- | --- | --- |
| PRV-LOC-01 | Official client never requests or sends location outside approved clock-in actions | PR-01 | Observe device permissions, background tasks, and requests off-shift, on open, on retry |
| PRV-DATA-01 | API accepts only permitted fields; out-of-schema location fields rejected without logging values | PR-01, PR-04 | Extra-field requests blocked; logs hold zero markers for rejected fields |
| PRV-ACCESS-01 | Reporting UI and APIs return only assigned-team data; exports enforce identical policy | PR-02 | Role, team, and tenant matrix including direct endpoint queries |
| PRV-PURPOSE-01 | Attendance pipeline never routes data to new analytics purposes without change review | PR-02, PR-05 | Inspect destinations, job permissions, configs, and feature flags |
| PRV-ACCURACY-01 | Verification source errors produce pending-review status, never auto-absent | PR-03 | Fault injection at data source and verify business states |
| PRV-LOG-01 | Logs, traces, and dead-letter queues omit full location or dropped sensitive payloads | PR-04 | Synthetic markers absent from forbidden channels |
| PRV-RET-01 | Expiry computes from policy clock; expired data leaves active serving | PR-06 | Fixtures spanning time boundaries, cleanup jobs, and read APIs |
| PRV-RESTORE-01 | Restored environments reapply deletions and expirations prior to opening serving paths | PR-06 | Restoring old fixtures resurrects zero expired records |
| PRV-EXCEPTION-01 | Error handling provides fallback not requiring excessive location history | PR-07 | Test lost location permission, offline, and missing device |

These requirements are illustrative; they do not imply a real project picked one specific location architecture.

If opting for on-device verification returning only an outcome, add security requirements for result integrity. Never let data minimization justify skipping client-spoofing defenses.

### 11.2. Putting Thresholds into Policies and Environments

"Delete promptly" or "handle disputes fast" are not measurable criteria. Lock down start clocks, durations, scopes, and exceptions.

For example, retention tests can use a fixture policy with a 7-day window to verify calculations and cleanup jobs. That does not set the production attendance retention period.

Actual business lifetimes must be locked by policy owners; tests then verify config accuracy, clocks, history, backups, and exception conditions.

## 12. Building a Risk Register and Reproducible Assessment Record

A minimal risk entry can include:

```text
riskId
assessmentId
processingActivity
systemRevision
affectedGroups
dataAndDerivedData
scenario
causesAndEnablingConditions
potentialHarms
existingControls
initialLikelihood
initialImpact
uncertainties
selectedMeasures
requirementIds
implementationOwner
evidenceReferences
verificationStatus
expectedResidualRisk
verifiedResidualRisk
decisionOwner
decisionAndConditions
reviewTriggers
```

Do not fill verified residual scores before evidence exists. Keep status pending and note who must supply which proof.

An illustrative record snippet:

```yaml
assessmentId: PIA-ATTENDANCE-01
revision: 3
scope:
  feature: mobile-attendance
  systemRevision: candidate-build-7
  processingPurpose: confirm-assigned-shift-attendance
riskIds:
  - PR-01
  - PR-03
  - PR-06
requiredEvidence:
  - test-background-location-collection
  - test-verification-source-failure
  - test-retention-after-restore
decision:
  state: HOLD_PENDING_EVIDENCE
  condition: required-tests-not-yet-verified
```

This is a structural example, not a completed assessment. Build IDs, test cases, and decisions here do not represent evidence from a live system.

Records must let reviewers identify exact evaluated copy and configs. An assessment lacking revision pins risks being reused for a heavily altered system.

## 13. Verifying Controls and Evaluating Residual Risk

### 13.1. Using Both Design Reviews and Behavioral Verification

| Evidence Type | Value | Limitations |
| --- | --- | --- |
| Diagrams and specs | Shows intent, boundaries, responsibilities | Does not prove live implementation |
| Configs and policies | Shows set ACLs, endpoints, lifetimes | May miss runtime branches or SDK defaults |
| Integration tests | Observes real flow across components | Covers only tested data, configs, and branches |
| Fault injection | Catches fallbacks, retries, unintended states | Must prove fault points actually triggered |
| Restore drills | Verifies post-recovery data and policies | Does not automatically cover every backup generation |
| User testing | Understands journey impacts and recourse | Results depend on sample and methodology |
| Post-launch monitoring | Spots real drift and trends | Does not substitute for preventive controls upfront |

Never test only happy paths. Error branches routinely dump payloads into logs, dead-letter queues, or linger longer than planned.

### 13.2. Minimum Test Matrix for the Illustrative Case

| Case | Test Action | Pass Criteria |
| --- | --- | --- |
| TC-01 | Open app off-shift without clocking in | Zero location requests or transmissions outside permitted scope |
| TC-02 | Clock in under approved schema | Payload holds only needed fields; destination matches config |
| TC-03 | Send forbidden coordinate field via API | Cleanly rejected; coordinates absent from logs |
| TC-04 | Team A manager requests Team B data | APIs and exports return zero out-of-scope records |
| TC-05 | Verification source times out or sends malformed data | Enters pending-review state; no automated adverse ruling outside contract |
| TC-06 | Retry after network drop | Does not widen collected data or create out-of-lifecycle copies |
| TC-07 | Cleanup job meets records on both sides of expiry | Handled per policy and exceptions with completion evidence |
| TC-08 | Restore backup holding expired records | Records never return to active paths before expiry handling |
| TC-09 | Disable analytics sharing config | Zero active background sends outside config |
| TC-10 | User contests outcome or uses fallback path | Usable journey, right permissions, no extra unnecessary data collected |

Test data must be synthetic within a controlled environment. Real employee locations are unnecessary to run these cases.

### 13.3. Updating Risks Strictly Within Evidence Scope

If TC-01 passes on Android while iOS remains untested, never conclude "all clients abstain from background collection."

If vendor storage is unobservable directly, note limits and accepted alternative evidence—or keep the risk unverified. Never fold unknowns into PASS results.

Residual risk links to evidence and assumptions. When an assumption breaks, revisit conclusions built on it.

## 14. Launch Decisions and Managing Residual Risk

PIAs inform decisions; report authors do not hold unilateral authority to accept all impacts.

Roles must be clear:

| Role | Primary Responsibility |
| --- | --- |
| Business owner | Confirms goals, selects options, owns business changes |
| Technical owner | Designs, implements, supplies control evidence |
| Privacy or policy lead | Identifies applicable rules, reviews impacts, sets escalation rules |
| Security team | Analyzes threats, access controls, security safeguards |
| QA / testing team | Verifies against oracles, states evidence limits |
| Authorized decision-maker | Records decisions within delegated authority and escalation rules |

Outcomes may approve, approve with conditions, defer, redesign, or decline processing. Conditions require owners, due dates, and closure criteria.

Never record "risk accepted" to override a mandatory policy or external legal requirement. Accepting risk also never shifts consequences onto users merely because they received a notice.

Example pre-launch conditions for this case:

- Zero out-of-scope background collection remains.
- APIs, exports, and logs satisfy minimization and access requirements.
- Failure handling for verification sources verified.
- Approved retention policy and corresponding restore evidence exist.
- High-impact scenarios reviewed by authorized roles.
- Missing evidence explicitly noted; zero conclusions rest on disproven assumptions.

If deferring a new feature, specify deferred parts and status of existing functionality. Never leave a UI feature flag hiding a feature while a new background collection job runs.

## 15. Maintaining PIAs Across Development and Operations

### 15.1. Signals Triggering Re-Assessment

- Adding purposes or reusing data for different decisions.
- Adding fields, inferred data, or joining sources.
- Changing populations, scale, or ability to decline.
- Adding SDKs, vendors, recipients, or processing locations.
- Altering report permissions, export APIs, or support tools.
- Increasing retention or altering backup/restore procedures.
- Incidents, complaints, or metrics showing failing controls.
- Shifts in applicable policies or core design assumptions.

Adding an ID column to a report increases linkability without collecting new inputs. Triggers are therefore not solely "new input fields."

### 15.2. Integrating with Existing Change Workflows

Pull requests or feature proposals can require stating impacts on purposes, data, recipients, and retention. Deployment configs can link to matching PIA revisions when risk warrants.

In operations, metrics can track deletion job errors, out-of-pattern access, endpoint changes, or control states. Never create an invasive behavioral log store merely to prove privacy monitoring exists.

Periodic reviews do not replace immediate reaction to major changes. Conversely, avoid rewriting full documents for trivial edits; preserve revision links and rationale for chosen review depth.

### 15.3. Protecting Assessment Records Themselves

PIAs can detail architectures, weaknesses, vulnerable groups, and sensitive scenarios. Apply suitable ACLs, edit history, and retention limits.

Broadly shared summaries can outline decisions without personal details or exploitable specifics. Sanitizing public summaries must never hide issues from authorized reviewers.

## 16. Requirement Set for the PIA Process

These IDs turn assessment into a verifiable process, complementing derived product requirements above.

| ID | Process Requirement | Evidence |
| --- | --- | --- |
| PIA-01 | Screening runs on triggers and documents rationale for chosen review depth | Screening records, revisions, accountable owners |
| PIA-02 | Scope covers purposes, people groups, direct and derived data, recipients, and lifecycle | Confirmed inventories and diagrams |
| PIA-03 | Risk scenarios name conditions, activities, affected people, and harms | Causal risk register entries |
| PIA-04 | Lower-impact options evaluated alongside effectiveness and trade-off risks | Options comparison and selection rationale |
| PIA-05 | Scoring scales, assumptions, unknowns, and escalation rules documented | Methodology and explained scoring sheets |
| PIA-06 | Selected controls carry requirements, implementers, and verification criteria | Risk–requirement–owner–test mapping |
| PIA-07 | Unimplemented controls never mark risk as evidence-verified mitigated | Separate implementation, test, and residual states |
| PIA-08 | Decisions state scope, conditions, authority, and missing evidence | Decision records and closure checklists |
| PIA-09 | Material changes trigger re-review instead of reusing stale conclusions | Revision history and change-gate triggers |
| PIA-10 | Assessment records and evidence obey minimization and access controls | Record schemas, ACLs, retention policy |

"Having a PIA file" is not a sufficient oracle. Verify whether the record drove design changes, evidence, and decisions matching the deployed version.

## 17. Pitfalls That Devalue Assessments

| Pitfall | Why Insufficient | Improvement |
| --- | --- | --- |
| Listing only encryption and TLS | Misses over-collection, wrong purpose, adverse rulings | Analyze impacts of legitimate operations |
| Scoring only corporate financial risk | Ignores affected individuals | Name groups and personal harms |
| Scoring low because zero past incidents | Lack of incidents proves no low likelihood | Examine attack paths, permissions, exposure |
| Writing "notified" to close all risks | Transparency replaces neither necessity nor control | Reduce processing and verify causal controls |
| Treating hashed data as anonymous | May remain linkable or reversible | Evaluate auxiliary data and identifiability |
| Accepting risk with one checkbox | Fails to show scope and authority | Record decision, conditions, escalation |
| Assessing after architecture freezes | Hard to compare options and curb collection | Start early; update per revision |
| Closing mitigations when ticket assigned | Assignment is neither build nor verification | Bind closure to evidence |
| Skipping restore tests | Expired data can resurrect | Run restore drills reapplying lifecycle states |
| Creating detailed logs to prove minimization | Evidence opens a new sensitive store | Use synthetic markers and minimal telemetry |

## 18. Exercise: Building a Verifiable Assessment Record

A training platform wants to capture learning duration, interaction events, and device camera images to detect anomalies. Management wants to use the same data to rank employees. Data goes to an analytics vendor, reporting warehouse, and periodic backups.

Complete:

1. Separate purposes; identify which lack necessity justification.
2. Identify directly affected groups and people appearing indirectly in data.
3. Diagram flows covering devices, APIs, SDKs, logs, reports, vendors, and backups.
4. Compare at least three options achieving the goal with differing collection levels.
5. Write at least five impact scenarios, including one without an attacker and one involving bad data.
6. Select a scoring scale, list unknowns, and state escalation rules for severe impacts.
7. Translate three controls into requirements with oracles, observation points, and owners.
8. Design test cases for authorization, logging, retention, and restores.
9. Draft a conditional launch decision without marking missing evidence PASS.
10. List changes or events requiring re-evaluation.

Records must allow someone absent from discussions to see why options were chosen, who may be impacted, which controls were verified, and what remains unresolved.
