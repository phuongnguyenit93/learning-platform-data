# Closing Exceptions

In the **Risk Exceptions** chapter, closing an exception is the process of confirming that an exception has legitimately ended, deviation privileges have been terminated, and resulting risks have been remediated or transitioned to an approved governance mechanism. Closure requires solid grounds, accountable parties, verified outcomes, and evidence proving the organization no longer relies on that exception authority in ongoing operations.

In the **SECURITY_GOVERNANCE_RISK** module, exceptions typically allow an asset, system, process, or unit to temporarily deviate from policies, standards, or control requirements. Exceptions may be approved to keep operations running while resolving a constraint, yet they do not eliminate risk. Proper exception closure helps the organization restore compliance, update risk registers, revoke temporary privileges, maintain needed controls, and create evidence for governance decisions and audits.

## 1. What Is Exception Closure?

**Exception closure** is the activity of concluding a decision that permitted a controlled deviation from issued requirements. An exception record is closed once the organization verifies closure grounds, determines post-exception compliance status, addresses residual risk, and records the closure decision under proper authority.

An exception is typically opened when the organization cannot yet satisfy a requirement, such as:
- A legacy system not yet supporting multi-factor authentication (MFA).
- A server unable to apply patches within standard deadlines due to application dependencies.
- A vendor not yet finishing a contractual control.
- A team needing broader access during a period for specialized operations.
- A temporary control measure unable to deploy due to technical or resource limits.

Exceptions may be approved alongside compensating controls, owners, scope, and an expiry date. Closing an exception confirms the organization has terminated that deviation permission or replaced it with a valid new governance decision.

Closing an exception does not mean all related risks have vanished. For example, once a system upgrades to support MFA, account takeover risk may drop, yet still needs ongoing monitoring via other controls. The exception record can close while the linked risk record stays open.

## 2. Distinguishing Closure, Expiration, Revocation, and Renewal

These statuses are related but cannot be used interchangeably.

| Concept | Meaning | Governance Action |
|---|---|---|
| Closed | The exception workflow has ended with evidence verifying closure criteria | Record outcomes, verifier, closure date, and update linked records |
| Expired | The validity end date arrived; deviation privileges are no longer permitted under the old decision | Halt reliance on exception permission, assess compliance, and escalate if un-remediated |
| Revoked | Exception permission is withdrawn prior to expiry because conditions changed or became unacceptable | Notify, halt exempted behavior, and handle consequences |
| Renewed / Extended | Authorized tier approves a fresh period after re-assessment | Create a renewal decision or version with scope, rationale, and new expiry date |
| Withdrawn | Requester pulls the submission before the exception takes effect or before deployment | Log reason and confirm no actions rely on the request |
| Superseded | Old exception is replaced by a new decision or control mechanism | Link old record to replacement decision and ensure no scope gaps |

Expiration does not automatically prove an exception has been remediated. If the original requirement remains unmet, determine whether the system violates requirements, whether operations must halt, whether emergency measures apply, or whether a new decision is needed. Never continue relying on an expired exception as though it remained active.

Renewal is also not closure. Renewal keeps deviation privileges valid for a new period after re-evaluation and re-approval. If the goal is ending the exception, verify the requirement is met or a valid replacement decision exists.

## 3. Why Is an Exception Closure Process Needed?

Exceptions are normally created to handle temporary situations. Without a closure mechanism, exceptions can outlast expectations, compensating controls fall into disrepair, and original requirements get forgotten.

Managing exception closure helps organizations:

1. Ensure deviation permissions exist only within approved scope and validity.
2. Confirm policy or standard requirements are met once again.
3. Revoke temporary privileges, configurations, or mechanisms no longer needed.
4. Detect expired yet un-remediated exceptions.
5. Re-assess residual risk and identify owners for ongoing monitoring.
6. Prevent old exceptions from serving as precedents for new cases.
7. Supply evidence of remediation, decisions, and accountability.

A clear closure workflow also distinguishes three vital outcomes: exceptions closed as remediated; exceptions terminated because revoked or no longer applicable; and exceptions expired while requirements remain unmet. These three outcomes carry distinct compliance implications and must be logged separately.

## 4. Conditions for Closing an Exception

Before closing, identify the exception type and verify whether exit criteria are met. A record should only close with sufficient grounds under organizational procedures.

### 4.1. Original Requirement Met

Verify the exempted control or requirement has been deployed across the proper scope. For instance, if the exception allowed a system without MFA, confirm MFA is configured for the right accounts, authentication methods are tested, and no in-scope accounts were missed.

### 4.2. Controls Tested

Provide evidence showing controls are not merely installed, but functioning. Evidence may include test results, configuration reports, logs, sample transactions, or control owner attestations. If newly deployed controls remain untested, keep the record pending verification.

### 4.3. Compensating Controls Concluded Safely

Review compensating controls used during the exception period. If still needed after restoring the original requirement, transition them into formal operational controls or issue a replacement decision. Never remove compensating controls before primary controls are operating and verified.

### 4.4. Residual Risk Assessed

The risk owner must examine whether remediation alters likelihood, impact, and residual risk levels. Residual risk may persist and require management within a separate Risk Register record.

### 4.5. Temporary Privileges Revoked

If the exception granted special access, accounts, network ports, configurations, or procedures, verify they have been revoked or transitioned to formal mechanisms. Never merely close the system ticket while technical states remain open.

### 4.6. Related Records and Documentation Updated

Update exception status, Risk Register, control inventory, asset records, treatment plans, and relevant operational docs. If any documents reference the old exception, mark its status so users stop applying it.

### 4.7. Confirmation and Closure Decision Obtained

Identify executor, verifier, and authorized closure confirmer. Implementers should not self-confirm full outcomes on high-risk exceptions where workflows require independent verification.

## 5. End-to-End Exception Closure Workflow

### Step 1: Compile List of Due or Closure-Eligible Exceptions

Track exceptions nearing expiry, expired, having finished remediation plans, or no longer applicable. Identify records requiring closure, renewal, revocation, or other status transitions.

### Step 2: Verify Scope and Original Decision

Check exception ID, exempted requirement, assets, systems, units, owners, conditions, effective date, and expiry date. Confirm the active decision version and verify all changes were approved.

### Step 3: Confirm Remediation Status

Control owners and implementers provide evidence showing the original requirement is met or the exception no longer applies. If plans remain incomplete, clearly document remaining gaps and assess risk during the interim.

### Step 4: Inspect Compensating Controls and Temporary Privileges

Identify which measures continue, transition to formal controls, or may be removed. Check accounts, access rights, firewall rules, configurations, whitelists, or special mechanisms granted under the exception.

### Step 5: Assess Residual Risk

The risk owner re-evaluates scenarios and post-remediation risk. If risk still exceeds appetite or limits, establish a treatment plan or separate risk acceptance decision under proper authority.

### Step 6: Review Obligations and Related Records

Inspect legal requirements, contracts, notification duties, audit findings, and operational docs. Determine which records require updates, notices, or archiving.

### Step 7: Submit Closure Confirmation

Compile rationale, verification results, residual risk, completed actions, and ongoing monitoring items. Submit to the authorized tier to confirm closure per the delegation matrix.

### Step 8: Update Status and Notify

Once closure is recorded, update the exception system and linked registers. Notify the requester, asset owner, control owner, risk owner, and affected operational units.

### Step 9: Archive Records and Post-Closure Monitoring

Retain all evidence, decisions, and history. If new controls require observation over time, create or link post-closure monitoring activities with owners and review schedules.

Overall flow:

~~~mermaid
flowchart TD
    A["Exception nearing expiry or closure proposed"] --> B["Verify decision and scope"]
    B --> C["Check if original requirement met?"]
    C -->|Met| D["Verify controls and evidence"]
    C -->|Unmet| E["Assess risk and expiration standing"]
    D --> F["Review compensating controls and temporary access"]
    F --> G["Assess residual risk"]
    G --> H["Submit closure confirmation"]
    H -->|Confirmed| I["Update records and notify"]
    H -->|Insufficient basis| J["Supplement evidence or continue remediation"]
    J --> D
    E --> K{"Valid new decision?"}
    K -->|Renewal approved| L["Update validity and monitor"]
    K -->|No| M["Escalate and handle violation/disruption"]
    I --> N["Archive records and post-closure monitoring"]
~~~

## 6. Handling Expired Yet Un-Remediated Exceptions

This situation requires special governance. Once expiry arrives, deviation authority under the old decision ends. If the original requirement remains unmet, never move the record to "Closed" as if remediated.

Take these steps:

1. Verify the exception truly expired without a new renewal decision.
2. Identify where the original requirement is being violated and which assets are impacted.
3. Immediately notify the risk owner, control owner, and management per workflow.
4. Assess options to halt operations, restrict scope, or apply emergency compensating controls.
5. Determine whether a new request is needed; if seeking renewal, re-assess and obtain approval before continuing reliance on deviation permissions.
6. Log the overdue state, root causes, exposure duration, and handling decision.
7. Monitor until the requirement is satisfied or the activity legitimately terminates.

A renewal approved after expiration should not retroactively legitimize the unauthorized gap unless applicable governance mechanisms explicitly allow it. Records must preserve true history for accountability.

If the requirement involves mandatory obligations, internal risk acceptance cannot automatically replace compliance duties. Escalate to Legal or appropriate functions while acting to minimize violations and impacts.

## 7. Distinguishing Exception Closure from Risk Closure

Exceptions and risks are frequently related yet constitute two distinct governance objects.

| Object | Closure Condition | Record Continues If |
|---|---|---|
| Exception | Deviation privilege ceased, results verified, and closure decision recorded | Need to monitor post-closure obligations, actions, or outcomes |
| Risk | Risk no longer applies, reduced appropriately, or handled per Risk Register closure criteria | Residual risk still requires monitoring or acceptance |
| Remediation action | Acceptance criteria met with evidence | Dependencies remain or additional testing needed |
| Compensating control | Replaced, terminated, or transitioned into formal control per decision | Still needed to maintain protection level |

For example, an exception allowing a server without MFA can close once MFA is deployed and tested. Account compromise risk still exists at some level and continues being managed in the Risk Register. Closing an exception does not automatically close the risk.

Conversely, an exception may be revoked because the organization retires a service. The exception record concludes, yet the organization must still handle remaining data, accounts, backups, and obligations during decommissioning.

## 8. Roles and Responsibilities in Exception Closure

| Role | Responsibility |
|---|---|
| Requester | Provides details on needs, remediation status, and requested evidence |
| Exception owner | Tracks conditions, scope, deadlines, and coordinates closure |
| Risk owner | Assesses residual risk, proposes treatment, and confirms monitoring ownership |
| Control owner | Verifies original requirement is met and controls operate |
| Asset / system owner | Confirms configs, privileges, asset scope, and operational changes |
| Implementation team | Executes remediation, removes temporary privileges, and provides evidence |
| InfoSec / GRC | Inspects records, completeness, validity, and approval workflows |
| Legal / Compliance | Reviews legal, contractual obligations, and high-compliance-risk expirations |
| Approver | Confirms closure, revocation, or next handling within authority |
| Internal audit | Independently assesses completeness and reliability of records within audit scope |

One person may fill multiple roles depending on organization size, yet clarify who implements, who verifies, and who approves. For exceptions affecting critical assets or high risk, require suitable independent verification to prevent self-certification.

## 9. What Must an Exception Closure Record Contain?

Closure records must contain enough detail for reviewers to understand why the exception was created, how it ended, and where residual risk is managed.

| Field | Information to Record |
|---|---|
| Exception ID | Unique exception identifier |
| Original decision details | Version, approver, effective date, and expiry date |
| Exempted requirement | Specific policy, standard, clause, or control |
| Scope | Assets, systems, data, units, and applicable subjects |
| Owners | Exception owner, risk owner, control owner, and asset owner |
| Remediation outcome | Description of completed actions and completion date |
| Verification evidence | Test results, configs, logs, minutes, or attestations |
| Compensating controls | Measures removed, kept, or transitioned into formal controls |
| Temporary privileges | Revoked/terminated access rights, configs, or special conditions |
| Risk assessment | Residual risk, owner, and linked Risk Register record |
| Compliance status | Compliant, non-compliant, no longer applicable, or superseded |
| Closure decision | Confirmer, date, grounds, and conditions |
| Notifications | Recipients, sent date, and key content |
| History | Before/after statuses, renewals, revocations, and related changes |

Exception records and evidence files may reside in separate systems, provided they link via unique identifiers with appropriate access controls. Do not retain sensitive details more broadly than needed.

## 10. Verifying Remediation Results and Control Effectiveness

Verification is the most critical step before closing an exception. An implementer reporting completion is merely an input; the organization must verify results satisfy the original requirement.

Depending on exception type, use:

- Checking actual configurations on systems.
- Running scans or technical tests to confirm controls.
- Reviewing account lists, privileges, and assigned groups.
- Inspecting logs to verify controlled behavior.
- Testing workflows or operational scenarios.
- Obtaining outcome confirmations from data or service owners.
- Reviewing evidence from vendors or independent parties.
- Reconciling against requirements in policies, standards, and technical specs.

Distinguish three levels:
1. **Implemented:** change has been applied.
2. **Verified:** evidence shows the change meets established criteria.
3. **Operating effectively:** control works under real conditions over an adequate window or test sample.

For some controls, config verification suffices to close an exception. For behavior- or process-dependent controls, an observation window or extra testing may be needed. Criteria must be set beforehand or approved by an authority; never alter criteria after viewing results just to achieve closure.

## 11. Managing Compensating Controls at Exception End

Compensating controls are applied to lower risk while the original requirement cannot yet be met. Upon closing an exception, decide explicitly for each control:

- **Remove:** if only needed during the exception and purposeless after remediation.
- **Maintain:** if still useful and suitable as part of normal operations.
- **Transition to formal control:** if the organization decides to keep the measure as part of control design.
- **Replace:** if a new control satisfies the protection objective better.
- **Continue conditional monitoring:** if an approved, time-bound transition buffer remains.

Never remove compensating controls before the original control operates and passes verification. Conversely, never leave temporary configurations active indefinitely without an owner, purpose, and review. Every change must follow change management and be documented.

## 12. Updating the Risk Register and Related Records

After closing an exception, review which records need updates. Related objects may include:

- Risk Register: update risk levels, treatment plans, residual risk, and exception links.
- Control Register: update control design, implementation, and effectiveness status.
- Asset Register: update asset status, owners, configs, or classification if changed.
- Treatment Plan: mark actions complete after verification, or record ongoing actions.
- Access Register / IAM: revoke temporary privileges, special accounts, or exception-granted access.
- Change Management: link deployed changes and test results.
- Vendor Register: update remediation status and vendor evidence.
- Policy / Standard Compliance: update compliance status for the original requirement.

Not every record requires changes in every case. Document which records apply and who owns updating them. If residual risk remains in the Risk Register, keep the risk record appropriately rather than deleting it upon exception closure.

## 13. Example: Closing an MFA Exception for a Legacy System

A unit operates a legacy system processing customer data. The system did not support MFA for admin accounts, so a 90-day exception was approved. The decision mandated restricting accounts, accessing via an intermediary server, log monitoring, and completing an upgrade prior to expiry.

**Preparing to close**

Before expiry, the exception owner checks the upgrade plan and requests the technical team to provide:
- In-scope admin account list.
- Post-upgrade MFA configuration.
- Login and account recovery test results.
- Change logs and verification scan results.
- List of temporary privileges needing revocation.

**Verification**

The control owner confirms MFA is enabled for all in-scope admin accounts, tests login across defined scenarios, and reconciles account lists. The asset owner confirms the system operates normally and no out-of-scope admin accounts were missed.

**Concluding compensating controls**

Operations identifies which intermediary servers and access source restrictions served solely for the exception. Where those measures remain useful for system defense, they transition into formal controls. Unneeded ones are removed via change management. Temporary privileges or accounts are revoked and verified.

**Assessment and closure approval**

The risk owner re-assesses account takeover risk. Residual risk updates in the Risk Register and stays monitored via IAM controls, monitoring, and access reviews. The authorized approver reviews evidence, confirms the original requirement is met, and approves closing the exception.

**Updating records**

The Exception Register records status Closed, closure date, grounds, approver, and evidence links. The Risk Register retains the residual risk record. Operations teams and stakeholders receive notice that exception permissions have ended.

If the upgrade does not finish before expiry, the exception must not be marked remediated. The organization must stop relying on old deviation permissions, assess impact, apply suitable measures, and consider a fresh decision only if justified and approved under proper authority.

## 14. Post-Closure Monitoring

Some risks emerge only after new controls operate for some time. Thus, closing records should include monitoring plans where appropriate.

Post-closure monitoring may include:
- Periodic checks on new control configurations or scope.
- Monitoring KRIs linked to the risk that triggered the exception.
- Reviewing access rights and privileged accounts.
- Checking for recurring bugs or incidents.
- Confirming compensating controls were properly transitioned or removed.
- Reviewing residual risk records and follow-on treatment plans.

Assign owners, durations, frequencies, and monitoring completion criteria. If evidence shows controls failed or the original requirement was not genuinely met, the organization may reopen the exception or create a new record linked to the old one per procedure.

## 15. Metrics for Measuring Exception Closure Effectiveness

Metrics should measure speed, verification quality, deadline adherence, and post-closure risk status.

| Metric | Reference Measurement | Meaning |
|---|---|---|
| On-time closure rate | Exceptions closed on or before due date / exceptions due in period | Measures ability to conclude exceptions |
| Unhandled expired exception rate | Expired exceptions with unmet requirements / total expired exceptions | Detects backlogged compliance risk |
| Closure rate with complete evidence | Closed records with complete evidence / total closed records | Measures record quality |
| Average time from remediation to closure | Total time from remediation completion to closure approval / record count | Spots verification and approval bottlenecks |
| Exception reopen rate | Reopened records / total closed in period | Evaluates remediation quality and closure criteria |
| Temporary privilege revocation rate | Revoked and verified temporary access / total access requiring revocation | Measures termination of deviation privileges |
| Residual risk update rate | Closed records with updated Risk Register links / total requiring update | Measures risk governance continuity |
| Repeat renewal rate | Exceptions renewed multiple times / total active exceptions | Detects prolonged issues or unrealistic plans |
| Notification completion rate | Closed records with stakeholder notifications / total closed | Measures coordination quality |

Clearly define denominators, measurement periods, data sources, and owners. For example, on-time closure rate must calculate over exceptions due in the period while separating remediated closures from expired un-remediated records. Never inflate closure rates by flipping unverified records to Closed.

## 16. Common Mistakes When Closing Exceptions

- **Treating expiry date as closure date:** exception permission expired while the original requirement remains unmet.
- **Closing immediately upon implementer completion notice:** skipping evidence or control effectiveness checks.
- **Removing compensating controls too early:** primary control is not yet operating while temporary safeguards are stripped away.
- **Failing to revoke temporary privileges:** record is closed while special access or configs remain live.
- **Closing the risk alongside the exception:** dropping residual risk that still requires ongoing tracking.
- **Confusing renewal with closure:** exception keeps being used while records show Closed.
- **Failing to preserve history:** deleting old expiry dates or prior decisions, breaking reconstruction.
- **Failing to update related records:** Risk Register, Control Register, or Access Register retain stale states.
- **Failing to notify operations:** users keep relying on terminated deviation permissions.
- **Closing without proper authority:** implementers self-certifying high-risk exceptions.
- **Ignoring mandatory obligations:** internal acceptance used in place of non-exemptible requirements.
- **Keeping exceptions alive indefinitely via renewals:** failing to tackle root causes and lacking real exit plans.

## 17. Pre-Closure Verification Checklist

Before confirming closure of an exception, check:

1. Have the original decision, scope, owners, and expiry date been verified?
2. Has the exempted policy or standard requirement been met once again?
3. Are implementation evidence and test results sufficient to confirm control operation?
4. Have compensating controls been removed, kept, or transitioned into formal controls per decision?
5. Have temporary access rights, configurations, and mechanisms been revoked or resolved?
6. Has residual risk been assessed and assigned an owner for ongoing monitoring?
7. Have related legal, contractual obligations, and audit findings been addressed?
8. Have the Risk Register, Control Register, Asset Register, and access records been updated as needed?
9. Does the closure confirmer hold proper authority and independence per workflow?
10. Have the decision, closure date, rationale, evidence, and notifications been fully retained?

Closing an exception confirms the organization has concluded a controlled deviation permission and handled its consequences. When original requirements are verified, temporary privileges are terminated, residual risk has an owner, and closure decisions rest on evidence, organizations maintain exception governance discipline and reliably demonstrate compliance standing.
