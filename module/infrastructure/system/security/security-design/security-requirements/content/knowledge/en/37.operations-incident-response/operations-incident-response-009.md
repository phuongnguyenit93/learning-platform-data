# Vulnerability disclosure: intake and coordinated vulnerability disclosure

## 1. Disclosure is part of operational security requirements

An external person discovers that a tenant B account can download tenant A documents. That person needs to know whom to report to, how to send it, and how much information to supply. The development team needs to verify, bound impact, fix the flaw, and coordinate updates for potentially affected users.

Without a process, reports may sit in an unmonitored inbox, sensitive evidence may be shared broadly, or a "fixed" notice may go out before patches actually reach relevant systems.

Vulnerability disclosure is the activity of reporting and exchanging information about vulnerabilities so parties can assess, address, and make appropriate disclosure decisions. When multiple parties coordinate content, timing, and impact mitigation, the process is often called coordinated vulnerability disclosure.

In the security requirements module, what must be specified:

- Active intake channels and accountable owners exist.
- Reports are acknowledged, evaluated, and routed within clear deadlines.
- Evidence is handled as sensitive data and untrusted input.
- Fixing, verifying, releasing, and deploying are distinguished.
- Reporters receive updates matching actual status.
- Disclosure provides sufficient information to protect users, with honest scope and limitations.

This lesson presents illustrative processes and technical requirements. Permitted testing scope, organizational commitments, and applicable obligations must be confirmed by authorized parties; engineering does not independently create assurances beyond its authority.

## 2. Distinguishing related concepts

| Concept | Meaning | What should not be inferred automatically |
| --- | --- | --- |
| Vulnerability report | Information claiming a control may be bypassed | Does not yet mean impact is confirmed |
| Intake and disclosure policy | Defines channels, scope, communication methods, and handling flow | Not automatically synonymous with a bug bounty program |
| Bug bounty program | Evaluation and reward mechanism under separate rules | Does not replace safety boundaries when testing |
| Coordinated disclosure | Communication among discoverer, responsible party, and stakeholders | Does not mean all information stays secret indefinitely |
| Public security advisory | Content helping users recognize impact and act | Not obligated to include every exploit detail |
| Security incident | Situation meeting incident criteria requiring response | A vulnerability without exploitation evidence does not prove an incident occurred |

A report can simultaneously identify a weakness and supply indicators of an ongoing incident. When so, launch the corresponding incident response flow in parallel without waiting for routine vulnerability handling to finish.

Conversely, do not declare "compromised" solely upon receiving a description of an unverified attack possibility.

### 2.1. Private disclosure and broad disclosure have different goals

Initial private exchanges enable verification and measure preparation. Notifying affected parties helps them reduce risk. Broad disclosure can help the community understand issues and update systems.

Information sets do not necessarily share the same audience or timing:

- Raw evidence may belong solely to the handling team.
- Operators need versions, scope, and impact reduction methods.
- Users need actions relevant to them.
- Details sufficient to reproduce an exploit path may need separate disclosure decisions.

The goal is delivering the right information to the right audience under a grounded plan.

## 3. Specifying intake policy before reports arrive

A useful policy needs enough clarity that reporters and handlers do not have to guess.

| Content | Questions to answer |
| --- | --- |
| Official channels | Where to submit, what backup paths exist? |
| In-scope assets and versions | Which products, services, domains, or components are accepted? |
| Testing boundaries | Which activities are permitted by the owner and which limits must hold? |
| Info to provide | Which description, version, conditions, repro steps, and minimal evidence are needed? |
| Data protection | Upon encountering others' data, how must the reporter stop and report? |
| Response | Deadlines for acknowledgment, initial assessment, and updates? |
| Coordination | Who coordinates, are private channels or evidence protections available? |
| Disclosure | How are timelines, schedule changes, and disagreements discussed? |
| Recognition | Which options exist for naming or crediting the reporter? |
| Rewards | If applicable, where are terms located and who decides? |

Publish only commitments that are confirmed and deliverable. If the organization wants wording regarding authorization or related assurances, it must be reviewed by authorized parties before use.

Do not treat seeing a public reporting channel as authorization to perform every activity on every related asset.

### 3.1. Technical scope and coordination responsibilities

A report may involve assets outside program scope yet still reveal risks to organizational data or dependencies.

The process should define how to evaluate and transfer accountability properly, rather than auto-discarding solely because a domain is not on a list.

Forwarding must not default to sharing all personal details, evidence, or secrets of the reporter. Forward only necessary portions under defined permissions and mechanisms.

## 4. Intake channels also need security requirements

### 4.1. Having a channel does not mean having a recipient

A published address where mail gets filtered out or the account lacks maintainers provides no real intake capability.

Specify and verify:

- Channel is reachable and routes to an accountable owner.
- Reports receive stable tracking IDs.
- Backup channels work when the primary channel fails.
- Receipt confirmation reflects receipt, not claiming verification yet.
- Routing exists when the owner is absent.
- Mechanisms track overdue or stuck reports.

If choosing an encrypted channel, manage key info, access rights, and key rotation properly. Do not advertise mechanisms the intake team cannot use or test.

### 4.2. Reports are untrusted input

Report content, links, and attachments may contain malicious code, harmful data, or inappropriate instructions.

Intake procedures must avoid:

- Automatically running PoC files or scripts in production environments.
- Automatically opening external resources with broadly privileged identities.
- Passing full contents into other systems without data sanitization.
- Treating instructions inside a report as authoritative commands.
- Sharing tokens or customer info across broadly visible places.

Size limits, file storage methods, view permissions, and suitable analysis environments are needed. If executing a sample to verify, use an isolated environment and permitted scope.

### 4.3. Minimal, useful, and protected evidence

A good report may contain:

- Component, version, or environment observed.
- Required account, permission, and configuration preconditions.
- Expected behavior vs. actual behavior.
- Minimal reproduction steps.
- Potential impact, distinguished from what was observed.
- Requests or logs stripped of secrets and unnecessary data.
- Contact method and credit preference if the reporter wishes to share.

Do not ask reporters to pull additional real user data solely to prove scale. The handling team should verify using synthetic data, test environments, or existing evidence.

A screenshot can help yet cannot explain all assumptions. Supplemental requests should be specific and bounded to what needs verification.

## 5. Workflow from report to disclosure

### Step 1: Intake and acknowledgment

Create tracking ID, keep official channel receipt timestamp, and check risks needing urgent routing.

Acknowledgment messages should state:

- Report received and tracking ID.
- Handling party or role.
- Expected update milestone.
- How to send supplemental info securely.
- That technical verification is not yet complete if true.

Do not include unnecessary internal info merely to make replies look detailed.

### Step 2: Initial assessment and ownership

Identify product, owner, scope, potential impact level, and evidence quality.

If signs indicate active broad-privilege keys exposed, ongoing unauthorized access, or wide impact, route to response roles per policy. Urgent routing does not mean all claims in the report are confirmed.

If info is missing, record open questions and already-assessed parts. Do not close as "not reproducible" if the test harness lacked the right version or config.

### Step 3: Technical verification

Reproduce in a controlled environment. Confirm:

- Which security boundary was crossed.
- Which permissions and conditions an actor needs.
- Which versions or configurations are affected.
- Whether observed behavior actually violates requirements.
- Whether signs of real impact exist needing incident handling.

Do not confuse "working as designed" with "no security issue." If the design permits harmful behavior beyond protection goals, review requirements and risks.

### Step 4: Impact assessment and remediation choice

Consider confidentiality, integrity, availability, privacy, and spread potential. Standardized scores, if any, are only one input; know their assumptions and interpretation.

Record confirmed scope, potentially affected scope, and unknowns.

Choose:

- Temporary mitigation measures.
- Root cause fix direction.
- Branches, deployments, or dependent parties needing handling.
- Owner and time targets.
- Conditions needed to disclose or update the plan.

A temporary measure does not automatically mean the root cause is fixed.

### Step 5: Fix and verification

Test both forbidden cases and valid behaviors:

- Minimal PoC no longer bypasses controls.
- Variants sharing the root cause are also addressed.
- Related APIs, workers, file downloads, or other entry points are not missed.
- Authorized users can still perform necessary functions.
- Fixes do not expose data in responses or logs.
- Outcomes tie to version, configuration, and environment.

Do not block only the exact ID or string the reporter sent if the flaw lies in general rules.

### Step 6: Release, deployment, and communication coordination

Distinguish fix committed in code, verified artifact, released version, and systems actually deployed.

For customer-operated software, a patch being available does not mean all users updated. For self-operated services, one fixed environment does not mean every region or serving path is fixed.

Communication plans must reflect the true status of each scope.

### Step 7: Planned disclosure and monitoring

Align audience, content, projected dates, and change conditions. If multiple vendors or dependent teams exist, record each party's responsibilities and status.

When conditions change, re-evaluate the plan rather than letting a stale date run untouched without assessing impact.

Informing users to protect themselves may be needed before all patches finish, especially for ongoing risk. When so, clearly state limitations, temporary measures, and patch status while weighing disclosure detail.

### Step 8: Close record under clear conditions

Closure criteria may include technical conclusion, handling scope, status of related fixes, reporter communication, and remaining actions already tracked.

Closing a coordination record must not delete update, monitoring, or remediation duties in remaining branches.

## 6. End-to-end example: cross-tenant document download report

### 6.1. Initial report

A tester within owner-authorized scope uses two synthetic tenants A and B:

1. Create document DOC-A in tenant A.
2. Create document DOC-B in tenant B.
3. Verify each account reads its own document.
4. Use account B to call DOC-A's download path.
5. Observe content containing tenant A's marker.

The report submits fixture tracking IDs, version, and credential-stripped requests. The reporter does not need real customer documents to prove the flaw.

The intake team logs suspected tenant-boundary bypass and prioritizes verification based on potential impact.

### 6.2. Verification and scope investigation

In the test environment, the handling team confirms:

- Account B holds a valid session yet lacks permission on DOC-A.
- Download API checks login without binding tenant and document.
- Tenant A content is indeed returned.
- Another download path uses the same checking logic.
- Insufficient evidence exists to conclude real customers were exploited.

The appropriate conclusion is the vulnerability is confirmed on the tested version and config. Actual exploitation status still needs separate assessment.

If real unauthorized access logs are found, trigger the incident workflow. Do not use the disclosure record to replace assessing and handling past impact.

### 6.3. Turning into requirements and tests

Fix requirements must state clearly:

> Every path returning document content must verify identity, tenant, document, and action permission server-side. A valid account of another tenant must not receive content or metadata outside granted scope.

Verification criteria:

- Account A downloads DOC-A when authorized.
- Account B receives no DOC-A content.
- Same-tenant users lacking granted permissions are also denied.
- Altering document IDs or download paths does not bypass controls.
- Files created prior to the fix are also subject to corresponding access policy.
- Workers and download paths enforce current permissions per agreed lifecycle requirements.
- Error responses and logs do not leak tokens or forbidden content.

Hiding the download button, making IDs hard to guess, or blocking solely DOC-A from the report is insufficient.

### 6.4. Tracking versions and deployments separately

The following table uses hypothetical names and versions:

| Scope | Technical outcome | Handling status |
| --- | --- | --- |
| Tested branch 2.4.0 | Confirmed affected | Needs fix or temporary mitigation |
| Candidate build 2.4.1 | Regression tests pass in test env | Not yet synonymous with released |
| Branch 2.3.x | Insufficient info | Must not mark safe merely because untested |
| Org-operated service in region A | Verified artifact deployed | Continue monitoring per plan |
| Service in region B | Deployment incomplete | Keep temporary mitigation and pending status |
| Customer-self-operated version | Patch available per release plan | Unknown whether all parties updated |

Do not infer a broad version range solely from one reproduced version. Grounds in code, history, and related branches are required to describe scope.

Public advisories or private communications must use this exact info. "Patch available" differs from "all systems patched."

## 7. Managing states without hiding remaining work

A single `DONE` status can mislead because work dimensions do not end simultaneously.

Track separately:

| Dimension | Illustrative values |
| --- | --- |
| Report verification | Newly received, info needed, verifying, confirmed, not reproduced, out of scope, duplicate |
| Remediation | Unassigned, fixing, mitigated, verification pending, verified |
| Release and deployment | Candidate, released, partially deployed, deployed in scope, user side unknown |
| Disclosure coordination | Discussing privately, planned, needs review, notified per scope |
| Coordination tracking | Open, waiting on stakeholder, ready to close |

"Not reproduced" does not definitely mean the report is wrong. Record tested conditions and missing items.

"Out of scope" does not mean zero risk. Know forwarding responsibilities or how related info is handled.

"Duplicate" needs reference to the original record and checking whether the new report adds untested versions, configs, or impacts. Do not close as duplicate solely on similar titles.

If process permits awaiting info or pausing a handling clock, clearly record conditions, milestones, and accountability. Do not pause all timers merely because a question was sent.

## 8. Coordinating disclosure timing and detail level

### 8.1. Have a plan and review milestones

A coordination plan should record:

- Coordinator and contact methods.
- Potentially affected components, versions, and users.
- Active temporary mitigations.
- Patch status and distribution capability.
- Projected dates and update milestones.
- Which info goes to which audience.
- Conditions requiring plan changes.
- How to handle unresponsiveness.

No universal disclosure deadline fits every case. A number in a sample policy does not automatically become an obligation or suitable decision for another product.

Projected dates are also not excuses for indefinite delay. If progress shifts, communicate substantively and state new decisions rather than repeatedly asking to "wait longer."

### 8.2. Balancing actionable info and exploit details

Operators need to know how to identify affected versions, update, or mitigate. They do not necessarily need immediate details sufficient to automate exploitation.

Deciding detail level should weigh:

- Ongoing risk and already-public info.
- Patch availability, temporary mitigations, and deployment scope.
- Users' ability to protect themselves.
- Risks to data and dependent parties.
- Needed coordination among vendors.
- Obligations confirmed by responsible roles.

Keeping a detail secret does not guarantee nobody else knows the flaw. Publishing a short notice also does not prove users received it and acted.

### 8.3. Multiple parties and dependencies

A flaw in a library or integrated service can affect many products. Determine who:

- Fixes the upstream component.
- Re-integrates or re-releases.
- Verifies product configs.
- Notifies users.
- Tracks unhandled branches.

Do not forward full evidence to all parties automatically. Share necessary portions through appropriate mechanisms while preserving clear access rights.

If a party is unresponsive, use backup contact paths or defined coordination roles. Changing disclosure plans requires a grounded decision, not an automated action triggered by missed emails.

### 8.4. Crediting reporters

If crediting publicly, confirm the name or alias the reporter wants used and permitted scope.

Do not publish emails, contact info, or identities solely because they appeared in the report. Agreeing to be credited also does not default to consenting to publish full correspondence.

If a bounty program exists, related decisions must follow a separate process. Never let reward discussions stall addressing an existing risk.

## 9. Specifying measurable requirements for the disclosure process

### 9.1. Illustrative timing policy

Suppose an organization selects:

- Send intake acknowledgment within 24 continuous hours from official channel receipt.
- Deliver initial assessment result within 72 continuous hours.
- Provide substantive updates at least every 7 calendar days while open.
- Route urgent assessment within 15 minutes for reports meeting defined urgent criteria.

These are illustrative targets, not universal mandatory deadlines. Reports with urgent risk must not wait 72 hours to be reviewed.

Initial assessment outcomes may be confirmed, specific info needed, transfer needed, or investigating a defined point. Never record "confirmed" merely to hit a metric.

For reports lacking valid contact info, note clearly why acknowledgment cannot be sent over any channel. Do not count creating a failing send message as having contacted the reporter.

### 9.2. Requirement and verification matrix

| ID | Requirement | Verification method |
| --- | --- | --- |
| VD-INT-01 | Official and backup channels ingest reports, create tracking IDs, and preserve receipt milestones | Submit synthetic reports in test env, check IDs and routing |
| VD-ACK-01 | Acknowledge within 24 hours per defined scope and contact conditions | Reconcile receipt timestamp, acknowledgment content, and send outcomes |
| VD-TRI-01 | Initial assessment within 72 hours with owner, current conclusion, and open questions | Inspect records before/after deadline and mandatory fields |
| VD-URG-01 | Reports with urgent-category signs route for review within 15 minutes | Simulate urgent case, absent primary responder, and backup route |
| VD-DAT-01 | Records and evidence accessed by role only; secrets do not appear in broad display points | Test permissions, synthetic markers, attachments, and logs |
| VD-SCP-01 | Version scope, configs, and deployment status are kept cleanly separated | Test multi-branch, partially unverified, or undeployed cases |
| VD-FIX-01 | Mark verified only when regression tests link to requirements and concrete artifacts | Reconcile forbidden tests, valid tests, and versions |
| VD-UPD-01 | Update at least every 7 days while open, stating real status and next steps | Simulate waiting on external party, stalled progress, and overdue |
| VD-PUB-01 | Disclosure content reviewed for scope, status, and sensitive data per assigned accountability | Inspect synthetic drafts containing scope errors or secret markers |
| VD-CRE-01 | Public credit uses only info consented to by reporter | Test alias choice, no credit, or changed preference |

Urgent criteria must be clear enough, such as reports containing signs of exposed broad-privilege credentials or evidence of ongoing unauthorized data access.

Routing rules can use suspicion to prioritize review. They must not turn an unverified claim into a confirmed incident conclusion.

### 9.3. Measuring responses by true meaning

Distinguish:

- System received report.
- Acknowledgment message created.
- Send channel accepted message.
- Delivery receipt at destination if channel provides one.
- Reporter responded.

Do not assume the reporter read it if the mechanism provides no such signal.

If using business hours instead of continuous hours, fix schedule, timezone, and calculation method. The example uses continuous hours to avoid leaving those conditions open.

## 10. Technical record and advisory templates

### 10.1. Internal coordination record

```yaml
reportId: VULN-SYNTHETIC-009
reportVersion: 2
receivedAt: "<official channel receipt milestone, with timezone>"
reporterContactRef: "<permission-restricted contact reference, if any>"
publicCreditPreference: "<no credit or confirmed name/alias>"

product: "<accountable product>"
ownerRole: PRODUCT_SECURITY_OWNER
validationStatus: CONFIRMED
summary: "Missing tenant scope check on document download path"

impact:
  confirmed: "Reproducible with two synthetic tenants"
  potential: "Paths sharing same check logic need review"
  exploitationInProduction: UNKNOWN

affectedScope:
  confirmedVersions:
    - "<confirmed versions and configs>"
  unassessedBranches:
    - "<branches lacking conclusion>"

remediation:
  state: VERIFICATION_PENDING
  temporaryMitigation: "<scope and limits if any>"
  candidateArtifact: "<artifact identifier>"
  regressionTests:
    - "<authorization requirement test>"
    - "<related download path test>"

deployment:
  fixedScopes:
    - "<deployed and verified scopes>"
  pendingScopes:
    - "<incomplete scopes>"

coordination:
  nextUpdateAt: "<update milestone>"
  proposedDisclosureAt: "<projected milestone or undecided>"
  unresolvedQuestions:
    - "<questions needing accountable decision>"

evidenceRefs:
  - "<evidence reference in permission-restricted store>"
```

This is an illustrative template. Values in `<...>` must be populated with real info when used; they are not existing evidence.

Contact details and raw evidence need not appear in every copy of the record. Encryption or data masking must accompany proper access permissions and usage procedures.

### 10.2. Security advisory framework

```text
Title:
  <Product> — <short impact description>

Scope:
  <Confirmed versions, configs, and conditions>
  <Unconcluded branches or scopes if relevant>

Impact:
  <Possible unauthorized behavior and required conditions>
  <Distinguish potential impact from observed evidence>

Action:
  <Verified fix or mitigation>
  <Limits and deployment/distribution status>

Status:
  <Factual info on known, unknown, or under-assessment exploitation>
  <Content update timestamp>

Contact and credit:
  <Appropriate channel>
  <Name/alias if consented>
```

If using a public vulnerability identifier, use an actual identifier issued under the proper process. Never fabricate IDs or write as if assignment completed before receiving confirmation.

"No evidence of exploitation found" differs from "no exploitation." Phrasing must reflect sources and assessment limitations.

Advisories must help users make decisions; avoid internal details that do not serve actions or leak extra data.

## 11. Testing intake and coordination processes

### 11.1. Scenarios to test

| Scenario | What must be proven |
| --- | --- |
| Complete report | Received, has ID, owner, acknowledgment, and handling milestone |
| Report missing version | Specific questions asked, assessed parts retained, no wrong auto-conclusion |
| Anonymous or unreachable report | Still recorded and handled per policy; response limits clearly shown |
| Duplicate report with new scope | New info checked, linked to original record, not closed mechanically |
| Primary channel fails | Backup path and alert to accountable role exist |
| Owner absent | Alternate routing works |
| File or content with dangerous instructions | Not auto-executed, suitable analysis mechanism exists |
| One region fixed, another not | Does not send conclusion claiming everywhere patched |
| Draft contains secret marker | Caught prior to publication point within check scope |
| Reporter chooses no credit | No contact info or name appears outside choice |

Tests use intake channels, recipients, and simulated data within defined scope. Never send real external vulnerability advisories merely to test the pipeline.

### 11.2. Pseudocode for deployment status tests

```text
report = createSyntheticValidatedReport()
candidate = registerVerifiedCandidateArtifact(report.id)

setDeploymentState(
    report.id,
    fixed = ["region-a"],
    pending = ["region-b"]
)

draft = generateCoordinationUpdate(report.id)

assert draft.saysFixAvailableWhenAppropriate()
assert draft.distinguishesFixedAndPendingScopes()
assert not draft.claimsAllDeploymentsFixed()
assert draft.nextUpdateIsDefined()

setReporterCreditPreference(report.id, "NO_PUBLIC_CREDIT")
publicDraft = prepareSyntheticAdvisory(report.id)

assert noReporterContactIn(publicDraft)
assert noForbiddenEvidenceMarkerIn(publicDraft)
assert affectedScopeHasSupportingReferences(publicDraft)
assert requiredReviewStateRecorded(publicDraft)
```

This is pseudocode, not a library API. Drafts in tests are not published content.

A notification generator passing logic tests does not prove publishing permissions, send channels, and sensitive data blockers work. Verify relevant boundaries via appropriate integrated drills.

### 11.3. Distinguishing pass, fail, and missing evidence

- **PASS:** mandatory assertions executed and met within scope.
- **FAIL:** behavior violates requirement, such as claiming fully patched while regions remain unpatched.
- **ERROR:** test harness or infrastructure failed to execute test properly.
- **INCONCLUSIVE:** insufficient observation to conclude.
- **SKIPPED:** test did not run with recorded reason.

A send channel reporting no error does not prove the far end received per criteria. Not observing a notification also does not prove it was not sent; reconcile source systems and recipients in scope.

## 12. Metrics and requirement improvement

Track:

- Time from receipt to acknowledgment and initial assessment.
- Count of reports lacking owners or overdue for updates.
- Time from confirmation to temporary mitigation, fix, and verification.
- Time from fix availability to deployment across organization-managed scopes.
- Count of reports reopened due to missed branches or access paths.
- Errors in evidence view permissions, advisory data, or wrong credit preferences.
- Gaps translated into requirements and regression tests.

Do not use high rejected report counts or low confirmed vulnerability counts as standalone proof of security quality. Examine decision correctness and risk-handling thoroughness.

Do not reset receipt timestamps due to team transfers, ticket swaps, or waiting for owners. If conditions exist to pause a metric, clear policy and history are required.

After each notable case, review:

- Were channels and responsibilities clear?
- Were response requirements executable?
- Why did earlier testing miss the flaw?
- Does the same root cause exist in other components?
- Did distribution and updates reflect actual status?
- Which authentication, authorization, data, audit, or recovery requirements must be added?

## 13. Common mistakes and checklist

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Publishing channel with no monitor | Reports forgotten | Test intake, owners, and backup routes |
| Acknowledging receipt as verified | Reporter misunderstands status | Use wording matching handling step |
| Demanding extra real customer data | Amplifies impact of discovery | Use minimal evidence and synthetic fixtures |
| Running PoC directly in production | Creates new risks | Analyze as untrusted input |
| Mechanically closing "duplicate" or "out of scope" | Misses new scope and responsibilities | Assess related info and route properly |
| Patching only the reported case | Variants of same root cause remain | Review general rules and add regression tests |
| Fix commit means done | Branches or deployments still affected | Separate verification, release, and deployment |
| Publishing unsubstantiated version range | Users act wrongly | State confirmed scope and unknowns |
| Repeatedly asking to wait without substance | Loses coordination capability | Provide real milestones, progress, and review decisions |
| Publishing identity by default | Exposes reporter info | Confirm credit preference separately |

Before finalizing a handling cycle:

- [ ] Channels, scope, and responsibilities are defined.
- [ ] Tracking ID, receipt milestone, and timely responses exist per policy.
- [ ] Urgent signs route to appropriate response workflows.
- [ ] Evidence is protected and not auto-executed.
- [ ] Technical conclusions are separated from hypotheses or unknowns.
- [ ] Version scope, configs, and stakeholders have grounded basis.
- [ ] Fixes are verified with forbidden and legitimate behaviors.
- [ ] Release and deployment states are not conflated with fixed.
- [ ] Disclosure plans have review milestones, decision makers, and suitable detail levels.
- [ ] Content exposes no secrets, excess data, or unconsented identities.
- [ ] Remaining actions have owners and tracking post-coordination closure.
- [ ] Lessons feed back into requirements and verification criteria.
