# Audit Findings in IAM: Discovery, Evidence, and Remediation

> **Chapter:** Identity audit  
> **Lesson:** Audit finding  
> **Module:** SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE  
> **Context:** Identity lifecycle management in IAM following **Joiner–Mover–Leaver**, from verification, account creation, access provisioning, role changes, to review and revocation. Analysis spans **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing, and residual access**.

## 1. What Is an Audit Finding?

A company requires employee accounts at critical applications to be disabled within an approved timeframe after departure. While inspecting a sample of Leaver files, an auditor finds three SaaS accounts remain active past the revocation deadline, even though the IAM tool recorded commands as sent successfully. The auditor gathers policies, HRIS data, connector history, and target SaaS account statuses to determine discrepancies, impacts, and root causes.

The result can become an **audit finding**: a conclusion supported by **control criteria, factual evidence, and risk assessment**, identifying a discrepancy or weakness needing management, remediation, and tracking.

**In Identity and Access Management (IAM), an audit finding** is a determination that the design or operation of an identity/access control **fails to meet defined criteria**, or has a weakness preventing security, compliance, or operational objectives from meeting expectations.

An audit finding is not merely a SIEM alert, an anomalous log line, a screenshot, or subjective opinion. It is a **verifiable statement**: which control was expected, what condition was observed, what evidence proves it, what the impact is, what cause was identified, and who must resolve it.

### 1.1. Example of a Complete Finding Statement

> Under internal deprovisioning policy, Leaver accounts in critical applications must be revoked within the approved deadline. Inspecting 40 Leaver records during the period showed 5 records retained access in at least one application past the deadline; 2 of these held local SaaS roles unhandled by the SCIM workflow. HRIS evidence and target readback support the discrepancy; preliminary cause is an inventory missing local grants and lacking effective-access reconciliation. Risk: residual access could be used after employment ends. Recommendation: expand inventory, add revoke/readback for local grants, and verify remaining residual records.

The numbers above **are an illustrative scenario**, not an audit report of a real organization.

### 1.2. Learning Objectives

After this lesson, readers will be able to:

1. Distinguish audit findings from observations, events, alerts, incidents, and control deficiencies.
2. Write findings using **criteria–condition–cause–effect/risk**, with evidence and scope.
3. Gather appropriate evidence from HRIS, IdP, SCIM, SaaS, cloud IAM, and access reviews.
4. Assess severity based on risk level, elevated privileges, and controllability.
5. Identify root causes and write corrective action plans with owners, deadlines, and acceptance criteria.
6. Manage exceptions, compensating controls, and residual risk transparently.
7. Re-test and close findings only with sufficient scoped remediation evidence.
8. Measure finding trends, overdue items, repeat findings, and control effectiveness across the IAM lifecycle.

## 2. How Audit Findings Differ from Alerts, Observations, and Incidents

These concepts are related yet not interchangeable.

| Concept | Meaning | IAM Example |
|---|---|---|
| **Log event** | Record of an action or change | SCIM PATCH group membership receives HTTP 204 |
| **Alert** | Signal needing review per rule | A privileged permission remains active post-cutoff |
| **Observation** | Initial fact noted by an examiner | An account lacks visible revocation evidence |
| **Exception** | Case failing a rule or granted approved variance | Temporarily keeping an account per approval |
| **Control deficiency** | Flaw in control design or operation | Not reconciling local grants for Leavers |
| **Audit finding** | Conclusion with criteria, evidence, severity, and required action | 5/40 Leaver records revoked late due to missing inventory |
| **Security incident** | Event harming or threatening security requiring response | Leaver account performed unauthorized export |
| **Risk acceptance** | Governance decision accepting remaining risk with authority | Approving time-bound exception with compensating controls |
| **Corrective action** | Action resolving the cause/weakness | Adding connectors, auto-reconciliation, testing |
| **Follow-up / retest** | Verifying remediation took effect | Running Leaver tests and target readbacks across systems |

### 2.1. An Alert Is Not Automatically a Finding

SIEM reporting "privileged login after 18:00" is just a signal; it could be an approved on-call shift. Concluding a finding requires comparing against active criteria, identity/role scope, and evidence. Never write "violation" solely from unverified signals.

### 2.2. A Finding Does Not Mean an Attacker Exists

An overly broad permission bug may remain unexploited yet still be a finding worth fixing. Conversely, when evidence shows unauthorized access, trigger **incident response** immediately; never let the audit process delay active incident handling.

### 2.3. An Observation Can Become a Finding After Verification

For instance, an auditor sees `user.status=ACTIVE` without yet knowing if the account belongs to an approved service account or a Leaver employee. Check identity mapping, account type, and scope before drafting a formal finding.

### 2.4. Risk Acceptance Does Not Make a Finding Disappear

A risk owner may accept an exception per policy, yet finding history, evidence, expiration, and accountability must remain recorded. Never delete a finding from reports merely because it cannot be fixed right away.

## 3. Standard Framework for Writing an Audit Finding

An IAM finding can follow the **5C** structure or a similar variant:

| Component | Question to Answer | Illustrative Content |
|---|---|---|
| **Criteria** | What must be true, and based on which source? | Policy requires revoking Leavers before deadline |
| **Condition** | What in reality failed to meet it? | 5/40 accounts remained active past deadline |
| **Cause** | Why did the discrepancy occur? | Connector does not manage local roles |
| **Consequence/Effect** | What consequence or risk does the gap pose? | Residual access after Leaver |
| **Corrective action** | What must be done, by whom, when, and how proven? | Expand inventory, revoke grants, read back, test |

Add **scope, period, sample method, criteria version, severity, evidence references, control owner, management response, residual risk, and verification plan**.

### 3.1. Criteria Must Be Authoritative

Sources of criteria can include:

- Approved IAM/JML, Access Control policies, or deprovisioning procedures.
- Contractual, regulatory, or compliance obligations actually applicable to the organization.
- Published security architectures/policies with versions and effective dates.
- Governed SLA/SLO commitments, e.g., privilege revocation timeframes.
- System requirements such as SoD, least privilege, MFA, access recertification.
- Owner-approved internal control designs.

**Never invent a legal requirement or assume every company must revoke within 24 hours.** If an organization lacks a defined policy, the finding may concern **missing governance criteria/processes** rather than alleging breach of a non-existent SLA.

### 3.2. Condition Needs Verifiable Data

Do not write "many accounts have problems" when you can state **how many accounts in which sample, in which system, past threshold by how long**. Conclusions must fit the evidence; if you only tested 40 out of 400, do not extrapolate 5 defects into 50 across the enterprise without valid statistical methodology.

### 3.3. Cause Should Not Be Guesswork

"Because users are careless" rarely explains the mechanism. Examine source mappings, approval designs, SCIM capabilities, retries/races, owner assignments, configuration drift, risk acceptance, and review processes.

If a cause is not yet verified, record **"cause under verification"**, avoiding unsupported assertions. Contributing factors may be listed separately.

### 3.4. Effect Separates Actual from Potential

- **Observed impact:** evidence shows privileged actions occurred post-termination.
- **Potential risk:** active local role could permit unauthorized access, though no misuse was observed.

Never write "data was stolen" solely from residual access without exfiltration evidence.

### 3.5. Corrective Action Must Be Verifiable

"Remind teams to comply better" is usually insufficient. A solid plan contains:

- Scope: target connectors, user cohorts, grants.
- Immediate fix: revoke known residual permissions.
- Systemic fix: add inventory, desired-state checks, reviewer ownership.
- Owner and approver.
- Due date/SLA and dependencies.
- Evidence requirements.
- Retest methodology and acceptance criteria.
- Interim risk-mitigation measures until fixed.

## 4. Process for Creating a Finding from Practical Testing

~~~mermaid
flowchart TD
    A[Audit Scope & Criteria] --> B[Collect Evidence]
    B --> C[Validate Source, Identity & Completeness]
    C --> D{Does condition depart from criteria?}
    D -- No --> E[Document Tested Control / No Finding]
    D -- Yes --> F[Draft Observation]
    F --> G[Confirm Facts with Control Owner]
    G --> H[Root Cause & Risk Assessment]
    H --> I[Formal Finding & Management Response]
    I --> J[Corrective Action Plan]
    J --> K[Implement & Preserve Evidence]
    K --> L[Independent Retest]
    L --> M{Criteria Met and Residual Risk addressed?}
    M -- No --> N[OPEN / PARTIAL / ESCALATED]
    N --> J
    M -- Yes --> O[VERIFIED_CLOSED]
~~~

Processes can vary among internal audits, second-line compliance, external audits, or engineering control assessments. **Owner confirmation does not replace independent evidence** when a finding requires re-verification.

### 4.1. Defining the Audit Universe

Before sampling, know the universe:

- Workforce identities: employees, contractors, guests, partners.
- Non-human identities: service principals, workloads, integrations, robots.
- Targets: IdP, SaaS, source control, cloud, databases, PAM, legacy systems.
- Grants: group-derived, direct roles, ACLs, delegations, session/token paths.
- Events: Joiner, Mover, Leaver, request/approval, recertification, exception.
- Period: event effectiveAt, policy version, target system version.

If the audit universe omits direct grants and local accounts, a "no discrepancies" finding on an incomplete universe is misleading.

### 4.2. Selecting Controls and Expected Behavior

Example:

~~~text
Control ID: IAM-JML-LEAVER-07
Objective: Block Leaver access rights per approved cutoff
Trigger: Valid HRIS Leaver event
Scope: IdP + critical SaaS + cloud IAM
Evidence: lifecycle event, command history, target readback
Exception: Clear approval and expiration
~~~

This is an **illustrative control**, not a universal requirement or external standard ID.

### 4.3. Collecting and Reconciling Evidence

Reading IAM logs alone is insufficient; target readback is needed when concluding on effective permissions. Evidence sources require provenance, timestamps, identity mappings, tenant scope, collector actor/tool, and data status.

### 4.4. Engaging Management

Send draft observations for owners to confirm facts, business context, target capabilities, and exceptions. Management may supply counter-evidence. Auditors must evaluate independently, revising conclusions if new valid evidence warrants it, never forcing data into a preconceived finding.

### 4.5. Classifying and Tracking

Record severity/risk owner, corrective actions, dueAt, status, retest outcomes, and next review date. When immediate incidents emerge, trigger incident workflows simultaneously rather than waiting for audit close.

## 5. Audit Finding Scope Across the Identity Lifecycle

Findings typically fall into one or more categories:

| Domain | Discrepancy Pattern | Commonly Required Evidence |
|---|---|---|
| **Identity enrollment** | Account created lacking verification/sponsor | Requests, HRIS/contracts, approvals |
| **Joiner provisioning** | User holds access prior to effective date | EffectiveAt, target grants, policies |
| **Mover** | Old roles unremoved after duty change | Before/after grants, effective roles |
| **Leaver** | Accounts/sessions remain active past deadline | HRIS, IdP, target readback, access logs |
| **Access request** | Access granted lacking approval | Tickets, approvals, grant logs |
| **Role design** | Overly broad or conflicting roles | RBAC/ABAC policies, permissions, SoD |
| **Access recertification** | Reviewer auto-KEEP, missing owners | Campaign snapshots, reviewer decisions |
| **Privileged access** | Standing admin roles, no JIT/approval | PAM/IAM bindings, activations |
| **Non-human identity** | Orphan service principal, long-lived keys | Registry, owner, roles, credentials |
| **Federation/SSO** | Wrong principal/group mapping, missing MFA | IdP policies, token claims, RP configs |
| **Session management** | Sessions unrevoked upon Leaver | IdP/RP sessions, resource access |
| **Logging/audit** | Missing target evidence or dropped logs | Event traces, pipeline health |
| **Exception governance** | Expired exceptions un-reassessed | Exception register, owners, expiries |
| **Segregation of Duties** | One actor self-requests, approves, and grants | Approval/role/event history |

### 5.1. One Finding Can Involve Multiple Controls

A Leaver retaining cloud-admin may involve a late HRIS event, a connector missing IAM bindings, and a target incapable of instant token revocation. Distinguish the **primary finding**, **contributing control deficiencies**, and remediation actions to avoid duplicate tickets with fragmented ownership.

### 5.2. Do Not Force Everything into "User Management"

Non-human principals have no HR contracts. If a workload retains access post-decommission, findings should follow **service lifecycle and ownership**, never pretending an HRIS Leaver event exists.

## 6. Evidence: What Makes It Sufficient, Accurate, and Reproducible?

**Audit evidence** must relate directly to criteria, be sufficiently trustworthy, and have clear scope/timing. Extracted data should allow another examiner to understand the conclusion.

### 6.1. Common Evidence Source Groups

| Source | What It Can Prove | Limitations |
|---|---|---|
| **HRIS/contract events** | Personnel status/changes and cutoffs | Does not prove target revoked |
| **IdP logs** | Identity status, auth, group memberships | Misses local SaaS roles |
| **SCIM operation logs** | Requests/responses for Users/Groups | HTTP ACK does not replace effective access |
| **Target readback** | Account/grant state at target | May be stale or lack session visibility |
| **Cloud IAM inventory** | Principals/roles/policy bindings | Does not determine old tokens/sessions |
| **PAM records** | Privileged activations, session lifecycles | Misses local admins outside PAM |
| **Access review records** | Decisions, reviewers, justifications | REVOKE decision does not prove remediation |
| **Application/API audit logs** | Actual resource actions | May lack coverage/retention |
| **Change records** | Approvals, config/role edits | Closed ticket does not prove enforcement |
| **Security policy** | Criteria/control design | Must verify version/effectiveAt |

### 6.2. Provenance and Reliability

An evidence record should contain:

~~~text
evidenceId
sourceSystem / tenant
collectionMethod (API export / signed log / readback / observation)
subjectId / targetAccountId / resourceId
observedAt / collectedAt / ingestedAt
sourceVersion / queryParameters / asOf
collectorIdentity / toolVersion
integrityReference / checksum if appropriate
redactionClass / retentionPolicy
relatedControlId / findingId
~~~

Not every SaaS provides every field; explicitly note gaps instead of guessing values. Raw tokens, passwords, and private keys must never be copied into evidence packages.

### 6.3. Readback Matters More Than Command ACK When Concluding Revocation

An accepted SCIM PATCH `active=false` does not prove local sessions, refresh tokens, or direct ACLs are gone. If a finding says "access not revoked", specify the exact **access path** and actual-state evidence.

### 6.4. Point-in-Time Differs from Current Data

A 10:00 snapshot may show cloud-admin active; a 15:00 readback sees it gone. The two facts do not contradict. The finding can still be **overdue revocation** even if fixed later. Preserve both historical evidence and remediation readbacks.

### 6.5. Missing Logs Do Not Prove Zero Events

An application emits no audit logs for local tokens. Auditors cannot write "no misuse" merely because logs are empty. Open a finding for **insufficient logging/control evidence** if required by criteria, while stating conclusion limits.

### 6.6. Chain of Custody

In serious investigations, record who collected, transferred, read/edited, and preserved evidence; hashes/digital signatures, append-only stores, and independent access controls can be used. Hashes help detect tampering only under sound trust-chain design; they do not make evidence unforgeable on their own.

## 7. Audit Units, Samples, and Discrepancy Rates

Results vary widely depending on the **inspection unit**:

- One **identity** can own multiple target accounts.
- One **account** can carry multiple grants.
- One **grant** can come from multiple sources.
- One **Leaver workflow** can spawn multiple tasks.
- One **review campaign** can contain many review items.
- One **role** can affect thousands of subjects.

### 7.1. Define Units Before Counting

For example, auditing 40 Leaver workflows finds 5 workflows with at least one overdue target:

~~~text
Workflow exception rate = 5 / 40 * 100 = 12.5%
~~~

If 40 workflows correspond to 240 target accounts and 7 accounts are overdue:

~~~text
Target-account exception rate = 7 / 240 * 100 = 2.92%
~~~

Both numbers can be true yet **cannot substitute for each other**. Reports must state numerator, denominator, cohort, audit period, and risk level.

### 7.2. Never Count Retry Attempts as Independent Units

A connector removing one role across three retries does not create three findings or three residual permissions. Record operationIds and attemptIds separately, counting grants/accounts/workflows accurately per objective.

### 7.3. Sampling and Conclusion Boundaries

When sampling by risk (primarily privileged users), the exception rate reflects that sample, not the entire workforce automatically. Statistical extrapolation to the full population requires valid sampling/confidence design; this document does not assume every audit uses random sampling.

### 7.4. Null and UNKNOWN Are Not PASS

Target returns no session state data: observation is **UNKNOWN**. Never classify as compliant merely because no access was observed. Nor conclude a violation without evidence; report scope limitations/control evidence gaps and verification actions.

### 7.5. Segmenting by Risk

Alongside overall exceptions, report high/critical grants, production-admins, finance approvers, guests, and non-human accounts separately. Two critical findings can outweigh dozens of minor exceptions.

## 8. Root Cause Analysis: Finding the Real Cause

A good finding states a verifiable discrepancy; good corrective action fixes the **root cause** making discrepancies recur.

### 8.1. Example from Symptom to Cause

~~~text
Symptom:
  Leaver still holds Finance export access post-cutoff

Intermediate finding:
  IdP group removed, yet direct SaaS role remains active

Causal questions:
  Why wasn't the direct role in the revocation plan?
  Why did access inventory pull only IdP groups?
  Why did target readback check only account.active?
  Why didn't access review detect the local grant?
  Why didn't owner/policy require scope coverage?

Verifiable root cause:
  Inventory and connector design omitted local grants,
  and no control enforced effective-access reconciliation.
~~~

### 8.2. Five Whys Is Not a Rigid Five-Question Form

Ask "why" across layers to uncover design/process/control gaps without forcing exactly five iterations or stopping at individual human blame. Causal diagrams, process mapping, fault trees, or incident analysis can be used as suitable.

### 8.3. Distinguishing Root Cause and Contributing Factors

- **Root cause:** primary cause which, once fixed, prevents or drastically cuts recurrence.
- **Contributing factor:** raises likelihood/impact, e.g., connector retries lacking alerts or untrained owners.
- **Trigger:** specific event surfacing the issue, e.g., that day's Leaver.
- **Detection gap:** why systems missed it earlier, e.g., missing SIEM rule.

Multiple valid root causes may exist; each requires supporting evidence.

### 8.4. Corrective Actions Must Go Beyond the Audited Sample

Revoking the 5 discovered accounts is **immediate remediation**. If 400 other accounts went unchecked, **population-wide discovery** and connector/inventory fixes are still required. Never just "fix the auditor's sample".

### 8.5. Management Disagreement

Owners may challenge severity, scope, or cause using evidence. Record responses, verify documents, and adjust if valid. Never confuse disagreement over risk rating with evidence disproving the condition.

## 9. Severity and Prioritization of Audit Findings

No single severity table fits every organization. Use a versioned rubric approved by owners/risk functions.

| Factor | Question | Assessment Hint |
|---|---|---|
| **Data sensitivity** | Involves financial data, PII, secrets? | Critical data increases impact |
| **Privilege** | Admin, policy.write, credential.create, delete? | Can escalate privileges |
| **Scope** | Single user/tenant or many systems? | Blast radius |
| **Exploitability** | Can credentials/sessions actually be used? | Needs evidence, no guessing |
| **Residual duration** | How long stayed open post-cutoff? | Exposure window |
| **Frequency** | Isolated error or systemic across population? | Systemic weakness |
| **Compensating controls** | Gateway denies, session revokes, JIT? | Reduces risk if verified |
| **Detection/response** | Alerts, owners, clear SLOs? | Responsiveness |
| **Regulatory/contract** | Mandatory applicable criteria? | Check real sources, never fabricate |
| **Recurrence likelihood** | One-off fix or design flaw? | Root cause priority |

### 9.1. Illustrative Severity Examples

| Level | Fictional Scenario | Priority Direction |
|---|---|---|
| **Critical** | Leaver retains production-admin with usable credentials | Containment/incident path per policy |
| **High** | Batch of sensitive SaaS Leavers overdue, lacking verification | Prompt fix, appropriate owner tier |
| **Medium** | Some stale group memberships, low scope with other controls | Time-bound remediation and retest |
| **Low** | Minor missing audit evidence metadata, control still effective | Process and evidence quality fix |

Never assert every production-admin case must be Critical without assessing reality; the rubric, privilege state, and risk context decide.

### 9.2. Likelihood and Impact Require Basis

Even without observed exploitation, likelihood may remain high given exposure and credential viability. State **potential impact** and conditions clearly. Never infer exfiltration solely from an ACTIVE account.

### 9.3. Severity Can Change as Evidence Emerges

An initially Medium finding suspected as missing logs may shift upon readback revealing active credentials capable of dropping production databases. Re-rate via an audited workflow, keeping severity history rather than silently overwriting.

## 10. Typical Audit Finding: Leaver Retains Access

### 10.1. Illustrative Finding

| Element | Content |
|---|---|
| Finding ID | IAM-FIND-LEAVER-001 |
| Criteria | Leaver policy requires critical access revoked before approved cutoff |
| Scope | 40 Leaver workflows across three SaaS apps and one IdP |
| Condition | 5 workflows retained access past deadline; 2 had direct local roles |
| Evidence | HRIS effectiveAt, IAM commands, SCIM ACK, target readbacks |
| Root cause | Inventory excluded direct local grants; no effective-access reconciliation |
| Risk | Residual access usable after employment terminates |
| Action owner | IAM Engineering and Target Application Owners |
| Immediate fix | Revoke remaining permissions, evaluate sessions/tokens |
| Systemic fix | Expand inventory, add connectors, readbacks, monitoring |
| Retest | Test new cohort, alternate grant paths, and cutoffs |

Numbers are illustrative; real findings need actual evidence IDs and policy versions.

### 10.2. ACK Does Not Prove Access Vanished

SCIM PATCH `User.active=false` can succeed while local roles, sessions, API keys, or resource ACLs stay permitted per provider contract. Conclusions must cite **specific access paths**, not just HTTP 2xx responses.

### 10.3. No Logins Is Not Revocation Evidence

An account with zero post-Leaver logins can still violate active-account policies. Conversely, active accounts do not prove data theft occurred; separate **observed condition** from **potential impact**.

### 10.4. Accurate Time Measurement

~~~text
Leaver effectiveAt: 17:00
SCIM ACK:           17:01
Target role absent: 17:04 (readback observed)
Finding verified:   17:05
~~~

You may state time-to-verified was 5 minutes in this example; never claim the role was blocked at exactly 17:04 from a single observation point.

### 10.5. Retesting Must Extend Beyond the Original Sample

Revoking the 5 known grants is correction; if the connector still skips local roles for 400 other accounts, the cause persists. Population reviews, new discovery designs, and new Leaver testing are required.

## 11. Audit Finding: Mover Accumulates Old Access

Movers must update access when changing roles, teams, regions, projects, tenants, or levels.

### 11.1. Scenario

~~~text
Change: Finance -> Operations

Desired grants:
  finance.invoice.approve = REVOKED
  operations.dashboard.view = ACTIVE

Observed grants:
  finance.invoice.approve = ACTIVE    <-- Finding condition
  operations.dashboard.view = ACTIVE
~~~

### 11.2. Adding New Roles Does Not Complete a Mover

Workflows adding Operations groups while forgetting Finance groups cause **privilege accumulation**. Findings involve state reconciliation and SoD; globally disabling the user is rarely appropriate.

### 11.3. Evidence

HRIS role-change effectiveAt, desired entitlement catalog, before/after groups/ACLs, request approvals, target readbacks, and session/role caches if present.

### 11.4. RBAC and ABAC

In RBAC, old roles/grants must be removed. In ABAC, department/region/classification can change even when role names stay identical; stale attributes or authorization caches grant wrong access. Evidence must cover attribute sources/freshness and effective policy decisions.

### 11.5. Action

Compute desired-state diffs, revoke prior entitlements, check SoD, flag Movers lacking remove operations, verify targets, and bound approved migration overlaps.

## 12. Audit Finding: Joiner Opened Access Too Early

### 12.1. Difference Between Provision and Enable

Organizations may create preboarding accounts prior to start dates. That is not automatically a violation. If policy permits accounts in DISABLED status until start date, audit **when access becomes effective**, not just createdAt.

### 12.2. Condition and Criteria

A user opened production-data access prior to startDate despite policy requiring activation only at effectiveAt. Findings must reconcile HRIS startDate, target active/grant history, approvals, and policy versions.

### 12.3. Possible Causes

Provisioning skips effectiveAt checks; role inheritance activates immediately upon group addition; target connectors sync prematurely; or user/tenant mappings mismatch.

### 12.4. Corrective Action

Separate account creation from access activation, test boundary dates/timezones, enforce policies pre-grant, and reconcile before/on/after startDate.

## 13. Audit Finding: Access Recertification Completed Only on Paper

Access reviews let owners confirm whether permissions stay fit, yet button-click rates do not guarantee permissions were addressed.

| Condition | Cause/Risk | Evidence |
|---|---|---|
| Role outside campaign | Coverage gap | Inventory and snapshots |
| Reviewer holds the role when policy forbids self-review | SoD | Reviewer authority history |
| Auto-KEEP on overdue violating policy | Rubber-stamp review | Workflow rules |
| KEEP lacks justification for admin roles | Unclear business need | Decision evidence |
| REVOKE chosen yet grant stays active | Remediation gap | Decisions + target readbacks |
| Reviewer already Leaver | Invalid owner | HRIS and campaign assignments |
| Pending items dropped from denominator | Inflated completion | Immutable snapshots/exclusion audits |
| Service principals excluded from scope | Non-human coverage gap | NHI inventory |

### 13.1. Three Metrics That Must Be Separated

~~~text
Decision completion = valid decisions / in-scope items

Remediation completion =
  verified changed grants / grants requiring remediation

Coverage = reviewable grants included / eligible inventory grants
~~~

A 100% decision completion rate over 70% of inventory does not prove 100% of permissions were reviewed.

### 13.2. Review Quality Differs from Review Speed

Reviewers self-approving admin roles or auto-KEEPing all items to hit deadlines can trigger findings. Check authority, SoD, justifications, evidence, and risk-based follow-up.

### 13.3. Fix

Complete snapshots, explicit owners, reviewer validation, high-risk escalation, remediation verification, and audit trails for every exclusion.

## 14. Audit Finding: Non-Human Identity Lacks Owner or Is Over-Privileged

Workloads, integrations, service principals, and API keys belong in IAM audits despite lacking HRIS records.

| Condition | Possible Cause | Risk |
|---|---|---|
| Orphan service principal | Registry detached from deployments | No reviewer/retirement |
| Unowned API key | Missing credential inventory | Uncontrolled secrets |
| Dev runtime uses prod-admin | Shared principal | Cross-environment blast radius |
| Overbroad CI federation trust | Missing issuer/subject/audience binding | Unauthorized jobs mint tokens |
| Retired service still obtains new tokens | Unrevoked trust/STS | Residual access |
| Key rotated yet old key stays usable | Unverified rotation | Residual credentials |
| Human owner Leaver retains vault rights | Missing human JML | Credential abuse |
| Shared technical user across connectors | Vendor limitation | Hard attribution |

### 14.1. Human MFA Must Not Be Mechanically Applied to Machines

Workloads typically use mTLS, managed identities, federation, or client auth, not interactive OTPs. Audit criteria must suit principal type and purpose.

### 14.2. Short-Lived Tokens Do Not Reduce Standing Privileges Alone

A 5-minute token can be renewed endlessly if workload trust/roles remain active. Audit privilege bindings, issuer/subject trust, and issuance capability, not just token lifetime.

### 14.3. Departing Human Owners Do Not Mean Deleting Workloads

Backup services still needing to run require owner handover, revoking human admin grants, checking secret exports/rotation, and reviewing service roles—never blindly disabling machines.

### 14.4. Runtime Trust Is a Distinct Boundary

A Kubernetes ServiceAccount does not automatically hold cloud rights. Findings must check namespace/subject/issuer/audience mappings to cloud IAM principals, scopes, and targets.

## 15. Audit Finding: Federation, SSO, and Sessions

### 15.1. Commonly Reviewed Defects

- Improper SAML/OIDC issuer/audience/signature/token type validation.
- Unverified email-based account linking instead of trusted issuer+subject.
- IdP group mappings granting overly broad roles or wrong tenants.
- Missing MFA/step-up on privileged operations per policy.
- RP session reusing anonymous pre-login IDs.
- IdP disabled yet RP sessions not blocked within SLA.
- Residual tokens/refresh tokens/local roles.
- Partner federation trust unretired post-contract.
- Missing correlation between authentication and authorization audits.

### 15.2. Authentication Does Not Replace Authorization

IdP authenticates accurately yet the app reads stale groups and grants `finance.export`—that is a role mapping/cache bug. Password resets do not fix entitlement drift.

### 15.3. Example Session Fixation Finding

**Criteria:** local authenticated session IDs must not reuse predictable pre-auth identifiers.

**Condition:** app retains S0 after login callback; server maps S0 to the authenticated user.

**Cause:** custom auth callback bypasses session rotation strategy.

**Risk:** someone knowing S0 pre-login could hijack the user's session.

**Action:** rotate IDs, invalidate old-ID auth mappings, test across all nodes. Tests must use authorized test accounts, never others' real sessions.

### 15.4. Partner Federation

After partner contracts expire, trust connections may still mint new tokens even if guest accounts are disabled. Audits must cover partner issuer trust, credentials/authorization, and sessions/grants, not just human Leavers.

## 16. Audit Finding: Missing or Untrustworthy Evidence Logging

Two distinct findings exist:

- **Evidenced control failure:** direct grant truly remained active.
- **Evidence/control gap:** IAM holds only command ACKs, lacking data to verify targets.

Never infer the first discrepancy solely from the second's lack of data.

### 16.1. Common Issues

- Missing sourceEventId, workflowId, operationId, attemptId.
- Missing effectiveAt making SLA measurement impossible.
- Using emails instead of immutable subjectIds/target namespaces.
- Retries overwriting past failures.
- Missing observedAt/sourceVersion, causing stale evidence.
- Pipelines dropping events without health alerts.
- Logs edited/deleted without audit trails.
- Logging raw bearer tokens, passwords, or excessive PII.
- Failing to correlate principal, action, resource, and tenant.

### 16.2. Integrity and Privacy

Use append-only evidence stores, retention locks, hash chaining, and separated access permissions. Never claim a checksum alone makes logs immutable. Minimize PII, encrypt, enforce retention/legal hold, and audit log reads/exports themselves.

### 16.3. Fix

Canonical event schemas, producer trust, source-to-sink reconciliation, pipeline heartbeats, missing-evidence alerts, authorized evidence repositories, and end-to-end audit testing.

## 17. Data Model for Audit Findings

### 17.1. Fields to Manage

| Group | Information |
|---|---|
| Identity | findingId, title, findingType, status |
| Criteria | controlId, policyVersion, criteriaRef, effectiveDate |
| Scope | audit period, tenants, systems, population, sample method |
| Condition | observed facts, affectedItems, numerator/denominator |
| Evidence | evidenceRefs, sources, observedAt, provenance |
| Analysis | cause, contributing factors, actual impact, potential risk |
| Severity | rating, modelVersion, risk tier |
| Owners | control owner, action owner, risk owner, reviewer |
| CAPA | actions, dueAt, milestones, dependencies |
| Exceptions | exceptionRef, compensating controls, expiry |
| Verification | retestMethod, evidenceRef, tester, outcome |
| History | status transitions, timestamps, approvals |

### 17.2. Simulated JSON

~~~json
{
  "findingId": "IAM-FIND-LEAVER-001",
  "title": "Residual local SaaS role post-Leaver",
  "auditId": "IAM-AUDIT-2026-Q4",
  "control": {
    "id": "IAM-JML-LEAVER-07",
    "version": "v3",
    "criteriaRef": "policy/iam-leaver/v3"
  },
  "scope": {
    "sampledWorkflows": 40,
    "exceptionWorkflows": 5,
    "sampleMethod": "risk-based",
    "targetSystems": ["finance-saas", "idp"]
  },
  "condition": "5/40 workflows retained overdue entitlements",
  "evidenceRefs": ["evidence/find001/role-a", "evidence/find001/role-b"],
  "rootCause": "Inventory excluded direct local roles",
  "severity": "HIGH",
  "severityModelVersion": "risk-model-v5",
  "status": "OPEN",
  "actions": [{
    "id": "ACT-001",
    "owner": "iam-engineering",
    "goal": "Local grant discovery + target readback",
    "acceptanceCriteria": "All in-scope grants reconciled",
    "dueAt": "2026-12-15T10:00:00Z"
  }],
  "schemaVersion": "1.0"
}
~~~

Schema and data are examples, not auditor/provider standards. Store raw evidence in a separate repository with versions/permissions; findings hold only references. Never store tokens/secrets/unneeded PII.

### 17.3. State History

~~~text
DRAFT -> VALIDATED -> OPEN -> ACTION_IN_PROGRESS
      -> READY_FOR_RETEST -> RETEST_FAILED
      -> ACTION_IN_PROGRESS -> READY_FOR_RETEST
      -> VERIFIED_CLOSED
~~~

Never delete failed retest attempts. Every transition records actor, time, reason, and evidence. Overdue is a time attribute of an OPEN finding, not necessarily an independent status.

## 18. Corrective Action Plan (CAPA)

### 18.1. Immediate Correction and Systemic Fix

- **Immediate:** revoke discovered grants, restrict credentials/sessions, handle incidents if any.
- **Systemic:** fix inventory, connectors, approvals, policies, reviews, monitoring, and regression tests.

### 18.2. Verifiable Actions

Replace "improve IAM" with concrete specifications: "Integrate direct-role discovery into the Finance SaaS Leaver workflow; remove non-compliant roles, read back, alert past deadlines; verify with new cohorts and test cases."

### 18.3. Role Assignments

| Role | Responsibility |
|---|---|
| Finding owner | Tracks finding and history |
| Control owner | Accountable for control effectiveness |
| Action owner | Implements fixes |
| Risk owner | Handles residual risk/exceptions |
| Target owner | Verifies target state |
| Independent tester | Re-tests acceptance criteria |
| Management sponsor | Resources and dependencies |

An owner marking DONE is not independent verification.

### 18.4. Deadlines, Dependencies, and Extensions

If vendor APIs or migrations are required, record milestones, interim controls, owners, approved extensions, and new deadlines. Never silently extend deadlines to polish overdue rates.

### 18.5. Fix the Cause, Not Just the Sample

Revoking five sampled accounts is correction; if connectors still omit local grants, recurrence will happen. CAPA must govern the full population and prove effectiveness in new periods.

## 19. Exceptions, Compensating Controls, and Residual Risk

Findings cannot always be fixed immediately: vendors may lack active-token revocation, migrations require dual access, or legacy apps lack APIs. Unresolved items must be risk-managed.

### 19.1. Exceptions Need Complete Details

| Field | Meaning |
|---|---|
| exceptionId, findingId | Links exception to audit |
| reason, scope | Why compliance is blocked and which permissions are affected |
| affectedSubjects/targets | Identities, tenants, systems, and grants |
| riskAssessment | Likelihood, impact, residual risk |
| riskOwner/approver | Authorized risk acceptor |
| acceptedAt/expiresAt | Clear expiration |
| compensatingControls | Verified risk-reducing measures |
| monitoring | Alerts, owner, review cadence |
| remediationPlan | Systemic fix steps and dependencies |
| evidenceRefs | Approvals and evidence |

### 19.2. Example Compensating Controls

SaaS lacks existing-access-token revocation. Depending on contract and threat model, consider short token TTLs, gateway denies, resource-side authorization checks, or blocking local accounts. **Test that measures actually block access paths**, rather than just writing "gateway enabled".

### 19.3. Risk Accepted Differs from Verified Closed

If a risk owner approves a time-bound exception, the finding persists with appropriate status/records and a re-review date. Never convert it to VERIFIED_CLOSED while root causes and control deficiencies remain unfixed.

### 19.4. Expired Exceptions and History

Upon expiration with the issue unresolved, escalate/renew with authority; never auto-renew or hide from dashboards. An exception approved today also does not erase prior-period violations.

## 20. Retesting and Finding Closure Criteria

Closing a finding requires evidence that corrective actions **actually satisfied the failed criteria**, not merely that a deployment ticket merged.

### 20.1. Acceptance Criteria for a Leaver Local Grant Finding

1. In-scope local grants appear in inventory.
2. Workflow revokes all non-compliant grants.
3. Readback proves grants/roles are absent at targets.
4. Sessions/tokens are handled per published capability/SLO.
5. Logs link sourceEventId, operationId, observedAt, and policyVersion.
6. Old Mover events do not re-grant access post-Leaver.
7. New Leaver cohorts pass control checks within tested scope.
8. SIEM alerts if targets go unverified past deadlines.

These criteria are illustrative; adjust per control and vendor, yet document reasons/approvals for every edit rather than silently lowering standards to pass.

### 20.2. Design vs. Operating Effectiveness

- **Design:** can the workflow/config meet the control objective?
- **Operating:** in live practice and authorized tests, does the control enforce effectively?

An approved commit or policy document is insufficient if target connectors still skip direct roles.

### 20.3. Re-Testing Within Defined Scope

Record tester, test cases, environment, sampled population, versions, evidenceRef, observedAt, and outcomes. Testing only `finance-saas` does not verify cloud IAM.

### 20.4. Negative and Regression Tests

Post-fix, verify valid users keep allowed actions, Leavers/Movers cannot perform revoked actions, cross-tenant requests are blocked, and IdP/SCIM workflows handle retries properly. Use test principals and authorized resources.

### 20.5. Failed Retests and Reopening

Preserve failed test attempts in history. If residual access reappears post-verified-closure, log recurrence/drift and reopen or create linked findings per policy; never rewrite history to erase prior failures.

### 20.6. Independent Verification

For high-risk findings, verification testers must be sufficiently independent of the fix implementer per organizational policy. External independence isn't strictly required; authority and objectivity are what matter.

## 21. Lifecycle Statuses of a Finding

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> VALIDATED: Sufficient criteria and evidence
    DRAFT --> DISMISSED: Out of scope or false positive
    VALIDATED --> OPEN: Finding published
    OPEN --> ACTION_IN_PROGRESS: Plan approved
    OPEN --> RISK_ACCEPTED: Valid exception
    ACTION_IN_PROGRESS --> READY_FOR_RETEST: Remediation evidence exists
    READY_FOR_RETEST --> VERIFIED_CLOSED: Retest PASSes
    READY_FOR_RETEST --> RETEST_FAILED: Retest FAILs
    RETEST_FAILED --> ACTION_IN_PROGRESS
    RISK_ACCEPTED --> ACTION_IN_PROGRESS: Root cause fix needed
    VERIFIED_CLOSED --> REOPENED: Recurrence / drift
    REOPENED --> ACTION_IN_PROGRESS
    VERIFIED_CLOSED --> [*]
    DISMISSED --> [*]
~~~

### 21.1. Minimum Transitions

| Transition | Condition |
|---|---|
| DRAFT → VALIDATED | Verifiable criteria, condition, scope, and evidence |
| VALIDATED → OPEN | Severity, owner, management response recorded |
| OPEN → ACTION_IN_PROGRESS | Action plan, owner, due date, and milestones |
| ACTION_IN_PROGRESS → READY_FOR_RETEST | Fix implemented with evidence |
| READY_FOR_RETEST → VERIFIED_CLOSED | Retest passes acceptance criteria |
| READY_FOR_RETEST → RETEST_FAILED | Test outcome and failure reason recorded |
| OPEN → RISK_ACCEPTED | Risk owner approves scope, expiry, controls |
| VERIFIED_CLOSED → REOPENED | Evidenced recurrence, linked history |

### 21.2. Dismissed Is Not Deleting Traces

An observation may be dismissed upon valid counter-evidence; retain the decision and rationale without deleting the audit record.

### 21.3. Overdue Is an Attribute

A finding is simultaneously OPEN and overdue if past approved dueAt. Preserve originalDueAt and extension history without stealthily shifting deadlines.

### 21.4. Re-Rating Severity

When evidence reveals more sensitive access than estimated, raise severity per rubric. Record old/new values, authority, timestamp, and risk model version.

## 22. Case Study: Three-System IAM Leaver Audit

### 22.1. Context

An enterprise uses HRIS, IdP, Finance SaaS, and Cloud IAM. Policy requires Leaver access to critical applications to be revoked before cutoff with target-side evidence.

Auditors inspect **40 Leaver workflows** in-period, reconciling HRIS effectiveAt, IdP group statuses, connector operations, SaaS direct roles, and cloud IAM inventory. This is a **simulated scenario**.

### 22.2. Observed Results

| Inspection Unit | Count |
|---|---:|
| Leaver workflows in sample | 40 |
| Workflows with at least one overdue privilege | 5 |
| Target accounts in sample | 240 |
| Overdue target accounts | 7 |
| Workflows with unrevoked direct SaaS role | 2 |
| Workflows missing session termination evidence | 3 |

### 22.3. Two Rates with Different Denominators

~~~text
Workflow exception rate = 5 / 40 * 100 = 12.50%

Target-account exception rate = 7 / 240 * 100 = 2.92%
~~~

Risk-based samples do not extrapolate automatically to enterprise-wide rates. The two rates measure two distinct units.

### 22.4. A Specific Timeline

~~~text
subjectId: employee-1042
HRIS effectiveAt:             2026-11-03T10:00:00Z
SCIM group removal ACK:       2026-11-03T10:01:00Z
Target account active=false:  observed at 10:03
Direct finance.export role:   ACTIVE, observed 10:20
Role absent after correction: observed at 11:05
~~~

Simulated data shows ACK succeeded while a local role persisted past cutoff. Never assert exact enforcement timestamps solely from readback times.

### 22.5. Finding Statement

**Criteria:** Policy requires Leaver critical access revoked and verified by cutoff.

**Condition:** Five sampled workflows retained overdue access; two held direct roles outside SCIM group cleanup scope.

**Cause:** Inventory omitted direct local grants; verification checked only `account.active`.

**Risk:** Residual access usable post-termination; absent misuse evidence does not prove absent access.

**Action:** Revoke remaining rights, expand inventory/adapters, fix closure criteria, add monitoring, and retest.

### 22.6. CAPA and Accountability

| Action | Owner | Acceptance Evidence |
|---|---|---|
| Revoke overdue target grants | SaaS/Cloud Owner | Target readback |
| Sweep sessions/tokens | IdP and App Owners | Evidence or limitations/exceptions |
| Discover direct roles | IAM Engineering | Coverage report |
| Fix workflow and retry logic | IAM Platform | Integration regression tests |
| Alert high-risk overdue | Security Operations | Rule tests and dashboards |
| Independent re-test | Audit | Test report per acceptance criteria |

### 22.7. When to Close the Finding?

Never close merely because connector code merged. Verify grants are revoked, discovery covers scope, controls operate on new cohorts, and any residual exceptions have governed risks/owners/time-bounds per policy.

## 23. Dashboards and KPIs for Tracking Audit Findings

An effective dashboard does not just count closed tickets. It shows **severity, finding age, remaining risk, deadlines, scope, and retest results**.

| Metric | Interpretation | Common Mistake |
|---|---|---|
| Open findings | Unresolved findings count | Not segmented by risk |
| High/Critical open | Sensitive backlog | Masked by many closed Low items |
| Overdue findings | Unresolved past approved due date | Stealth deadline edits |
| Time-to-contain | Time to evidenced containment | Not systemic fixes |
| Time-to-action-complete | Owner finishes action items | Not verified closure |
| Time-to-verified-close | Time to passing retest | May include auditor queue wait |
| Repeat findings | Same root cause recurring | Needs consistent finding categorization |
| Exception aging | Duration residual risk accepted | Risk accepted is not zero risk |
| Evidence completeness | Criteria/condition/provenance complete | Does not prove control effectiveness |
| Audit universe coverage | Share of systems/grants tested | Few findings due to narrow scope |
| Residual access after cutoff | Grants still active against policy | Needs target readback |
| CAPA effectiveness | Whether new control operates well | Looking only at deployed code |

### 23.1. Three Meanings of Completion

~~~text
Action completion:
  Owner implemented planned changes.

Verification completion:
  Retest evaluated changes against criteria.

Finding closure:
  Finding reached VERIFIED_CLOSED with full-scope evidence.
~~~

An audit program with 100% action tickets DONE can still hold many OPEN findings due to failed tests or missing evidence.

### 23.2. Verified Closure Rate

~~~text
Verified Closure Rate (%) =
    findings in VERIFIED_CLOSED status in cohort
    / all in-scope findings in cohort
    * 100
~~~

Publish cohort, date cutoff, policy exclusions, denominator, and as-of date. When the denominator is 0, report N/A rather than displaying 100%.

### 23.3. Risk-Tier Breakdown

One OPEN production-admin finding can outweigh 20 closed low findings. Dashboards should show critical overdue counts, owners, scopes, residual access, and interim controls.

### 23.4. Fewer Findings Does Not Mean Stronger Controls

If cloud IAM or service principals were dropped from this period's audit universe, fewer findings may reflect poor audit coverage. Period-over-period comparisons must weigh population, sampling methods, test depth, criteria versions, and detection capability.

### 23.5. Consistent Repeat-Finding Definitions

Multiple occurrences of one root cause across SaaS apps can be grouped into a systemic finding or linked findings. Organizations need rules avoiding both double-counting and hiding multi-target impact.

## 24. Sample SQL for Finding Metrics

Assumes a PostgreSQL read model with one row per finding aggregated from immutable audit events. This is an analytical example, not a mandatory schema or implementation.

### 24.1. Backlog by Severity

~~~sql
SELECT
    severity,
    status,
    COUNT(*) AS finding_count
FROM iam_audit_findings
WHERE audit_program_id = :auditProgramId
  AND tenant_id = :authorizedTenantId
GROUP BY severity, status;
~~~

The viewer's tenant must be verified by backend authorization; never trust client-supplied arbitrary `tenantId` inputs.

### 24.2. Finding Overdue Findings

~~~sql
SELECT
    finding_id,
    control_id,
    severity,
    action_owner_id,
    original_due_at,
    approved_due_at,
    status
FROM iam_audit_findings
WHERE status NOT IN ('VERIFIED_CLOSED', 'DISMISSED')
  AND approved_due_at < :trustedAsOf
  AND tenant_id = :authorizedTenantId
ORDER BY severity_rank DESC, approved_due_at ASC;
~~~

Excluding or reporting `RISK_ACCEPTED` separately depends on policy; never assume risk acceptance cancels overdue status. Preserve `original_due_at` to trace extension history.

### 24.3. Verified Closure Rate by Control

~~~sql
SELECT
    control_id,
    COUNT(*) AS total_findings,
    COUNT(*) FILTER (
        WHERE status = 'VERIFIED_CLOSED'
    ) AS closed_findings,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE status = 'VERIFIED_CLOSED'
        ) / NULLIF(COUNT(*), 0),
        2
    ) AS closed_pct
FROM iam_audit_findings
WHERE audit_id = :auditId
  AND tenant_id = :authorizedTenantId
GROUP BY control_id;
~~~

### 24.4. Calculating Time to Verified Closure

~~~sql
SELECT
    severity,
    COUNT(*) AS verified_count,
    AVG(
        EXTRACT(EPOCH FROM (verified_closed_at - opened_at))
    ) AS avg_seconds_to_verified_close
FROM iam_audit_findings
WHERE status = 'VERIFIED_CLOSED'
  AND verified_closed_at >= opened_at
  AND tenant_id = :authorizedTenantId
GROUP BY severity;
~~~

**Note on survivorship bias:** averaging only closed findings omits long-standing open findings from the average. Report alongside outstanding age, percentiles, and overdue counts.

### 24.5. Avoid Multiplying Findings on JOINs

One finding has many corrective actions, each with multiple retest attempts. A direct JOIN followed by `COUNT(*)` inflates row counts. Aggregate per `findingId` first or use a unique finding projection while retaining attempts separately.

### 24.6. Historical As-Of

A report ending Sept 30 must not use a November PASS retest to alter September's results unless under a published restatement rule. Store effective events and audit snapshots for reproducibility.

## 25. Java and Pseudocode for Finding Governance

### 25.1. Minimal Java Data Model

~~~java
import java.time.Instant;
import java.util.List;

record IdentityAuditFinding(
        String findingId,
        String controlId,
        String severity,
        String status,
        String actionOwnerId,
        Instant dueAt,
        List<String> evidenceRefs
) {
    IdentityAuditFinding {
        if (findingId == null || controlId == null
                || severity == null || status == null
                || dueAt == null) {
            throw new IllegalArgumentException("Missing finding fields");
        }
    }
}
~~~

This is an illustrative model lacking multi-tenant authorization, database persistence, lifecycle validation, policy/rating models, or audit history. Never deploy it alone as a production audit system.

### 25.2. Pseudocode for VERIFIED_CLOSED Transition

~~~text
function verifyAndCloseFinding(findingId, retest):
    finding = trustedStore.load(findingId)

    if finding.status not in {READY_FOR_RETEST, RETEST_FAILED}:
        return INVALID_TRANSITION

    if not reviewerAuthorized(retest.tester, finding):
        return DENY

    if not policyVersionAndCriteriaKnown(finding):
        return INVALID_CRITERIA

    if not allRequiredActionsImplemented(finding):
        return NOT_READY

    evidence = protectedEvidenceStore.resolve(retest.evidenceRefs)

    if not evidenceCoversScopeTimeAndCriteria(finding, evidence):
        return INSUFFICIENT_EVIDENCE

    if not independentRetestPasses(finding, evidence):
        appendAuditEvent(RETEST_FAILED, finding, evidence)
        return RETEST_FAILED

    appendAuditEvent(VERIFIED_CLOSED, finding, evidence)
    return VERIFIED_CLOSED
~~~

Enforce concurrency/versioning, SoD, exception approvals, evidence integrity, and transition history. Never allow clients to set `VERIFIED_CLOSED` directly bypassing the verification service.

### 25.3. Preserve History When a New Retest Passes

If the first retest FAILed and the second PASSed, both are crucial facts. Store append-only events with actor, timestamp, criteria version, and `evidenceRef`; read models can surface latest state.

### 25.4. Change Management and Releases

When an action owner reports a connector fix deployed, that is evidence of remediation implementation. Auditors must still re-test desired vs. actual target grants rather than inferring outcomes from CI pipeline statuses.

## 26. Anti-Patterns in Audit Finding Management

| Anti-Pattern | Consequence | Improvement |
|---|---|---|
| Turning alerts straight into findings | False positives | Verify criteria/evidence |
| Declaring violations without policies | Criteria lack basis | Cite versioned policies |
| Vague finding descriptions | Unclear what to fix | Condition with scope/counts/IDs |
| Blaming humans only | Fixes miss root causes | Analyze processes/systems |
| Relying solely on SCIM HTTP 204 | Illusion access is gone | Target effective-access verification |
| Inspecting IdP groups only | Misses local/direct grants | Comprehensive inventory |
| Counting retry attempts as multiple defects | Inflated metrics | Count right units |
| Using email as identity key | Confuses people/accounts | Immutable IDs/namespaces |
| Omitting sample methodology | Invalid extrapolation | Disclose populations/cohorts |
| Mixing actual impact with potential risk | Exaggerated findings | Separate observed/potential |
| Subjective severity ratings | Skewed prioritization | Versioned risk rubric |
| Fixing only sampled accounts | Recurrence | Systemic CAPA/population reviews |
| Fix owner self-closes findings | Lacks independent verification | Evidenced retests |
| Deleting failed retests | Lost audit trails | Append-only history |
| Non-expiring exceptions | Perpetual residual risk | Owners, expiries, monitoring |
| Altering deadlines for prettier KPIs | Distorted reporting | Preserve original/approved due dates |
| Omitting non-human identities | Orphaned service privileges | NHI registries and reviews |
| Ignoring tokens/sessions | Residual access post-Leaver | IdP/RP/target evidence |
| Logging raw tokens/PII | Audit data exposure | Redaction/least privilege |
| Measuring closed finding counts only | Masks critical backlog | Severity/coverage/SLOs |
| Grouping unrelated root causes blindly | Misdirected fixes | Causal analysis/evidence |
| Auto-closing findings upon deployment | Unproven controls | Re-tests and sign-offs |

### 26.1. Fixing Findings Is Not Fixing Numbers

A dashboard showing few findings does not mean access is safe. Focus on **effective controls, complete coverage, accurate entitlements, and traceable evidence**.

### 26.2. Do Not Turn Retrospective Audits into Fake Incidents

If a condition is solely missing evidence, do not assert a breach occurred. Conversely, if dangerous residual access is currently usable, escalate urgently per policy rather than waiting in a regular audit ticket queue.

## 27. Finding and CAPA Test Matrix

| Scenario | Expected Outcome |
|---|---|
| Observation lacks criteria | Do not publish formal finding yet |
| Criteria expired prior to audit period | Use exact version or adjust |
| User created early yet DISABLED per policy | Do not auto-flag Joiner violation |
| User holds production access pre-effectiveAt | Finding if violating control |
| Mover new role added, old role remains | Condition on residual entitlement |
| Leaver disabled at IdP yet SaaS local role remains | Condition per target scope |
| SCIM ACK without readback | Evidence gap/PENDING |
| Group A removed yet valid grant B remains | Evaluate expected access accurately |
| Direct role outside IdP | Include in inventory/condition |
| Reviewer self-KEEPs admin violating SoD | Invalid review decision |
| Unexecuted REVOKE decision | Remediation finding |
| Access review campaign omits service accounts | Coverage finding |
| Service principal owner Leaver | Reassign owner and review grants |
| Retired workload still mints new tokens | Residual trust/issuance finding |
| IdP session ended yet RP stays active | Re-evaluate per session SLA |
| Ambiguous email-based SAML/OIDC mapping | Investigate issuer/subject mapping |
| Missing API logs post-cutoff | Do not conclude zero misuse |
| Evidence source times out | UNKNOWN, not PASS |
| Auditor draws risk-based sample | Do not extrapolate enterprise rates baselessly |
| One account holds multiple grants | Count right audit unit |
| One finding spawns multiple action tickets | Do not multiply finding counts |
| Severity increases on new evidence | Preserve history and authority |
| CAPA addresses sampled accounts only | Fails systemic acceptance |
| CAPA deployed yet retest FAILs | Stay OPEN/RETEST_FAILED |
| Retest lacks target evidence | Not VERIFIED_CLOSED |
| Owner self-approves exception lacking authority | Reject/ESCALATE |
| Exception expired | Alert and re-evaluate |
| Risk accepted | Never misrepresent as resolved control |
| Closed finding sees access reappear | Link recurrence/REOPENED |
| Two tenants share local IDs | Do not merge identities |
| Dashboard lacks data due to pipeline failure | Alert pipeline gap |
| Finding logs altered/deleted | Tamper alert or integrity failure |
| Tenant A user reads Tenant B finding | Authorization DENY |
| Due date altered without approval | Detect and preserve original |
| Historical report as-of prior quarter | Exclude future retest events |
| Denominator equals 0 | Rate = N/A, not 100% |
| Critical finding remains OPEN | Highlight separately regardless of overall closure |

### 27.1. Testing Audit System Security

Audit tools also require RBAC/ABAC, tenant isolation, retention policies, evidence references, and action logging for auditors/owners. Never allow an action owner to edit IAM configs while silently deleting findings and evidence.

### 27.2. Testing Root-Cause Accuracy

A finding claiming "SCIM failed to revoke" may actually stem from direct target roles sitting outside SCIM scope. Retests must inspect grant sources and desired states to avoid patching the wrong module.

### 27.3. Testing with Non-Sensitive Data

Use authorized fixtures, principals, and systems; never touch real session tokens or production secrets just to demonstrate or verify finding logic.

## 28. Self-Assessment Exercises

### A. Overdue Leaver with No Login Logs

An account stays active post-cutoff with zero sign-ins observed.

**Handling:** If criteria mandate timely disablement, this remains a finding despite zero sign-ins. Do not assert data theft occurred. Collect account state, role/credential scope, policy, and timestamps, then require revocation/readback.

### B. Mover Retains Old Role via Nested Group

SCIM removes one group yet another nested group continues granting the role.

**Handling:** Finding on effective entitlement reconciliation and role mapping. Identify grant sources, fix policies/connectors, and test effective permissions.

### C. Recertification Campaign 100% KEEP

Reviewers finish all tasks on time, yet many privileged roles lack justifications.

**Handling:** High decision completion does not prove quality. Compare against reviewer authority/justification criteria, assess severity, and apply compensating controls.

### D. Unowned Job API Key

An integration keeps running while the key-creating engineer departed.

**Handling:** Verify workload business need, transfer ownership, revoke human vault access, review keys/trust/roles; do not unconditionally shut down production workloads.

### E. Control Owner Fixed Code

Ticket says "Merged" and "Deployed", lacking target readbacks.

**Handling:** Action may be implemented; finding is not VERIFIED_CLOSED until retests pass.

### F. Initial Severity Low, Later Found Cloud-Admin

New evidence reveals higher privileges than assumed.

**Handling:** Re-rate per rubric, preserve history, consider urgent containment, and update CAPA.

### G. Exception Due to Vendor Lacking Session Revoke

Risk owner approves interim controls for 30 days.

**Handling:** Record time-bound exception, test compensating control effectiveness, track expiry and fix plans; never delete historical finding.

### H. Auditor Missing Data from 30% of Systems

SIEM lacks logs from three SaaS apps.

**Handling:** Disclose scope limitation/evidence gap, never infer "no errors"; evaluate an auditability finding if required by policy, and fix pipelines/inventories.

## 29. Checklist for Writing and Closing IAM Audit Findings

1. **Problem:** Does the finding involve identity, entitlement, session, or logging?
2. **Criteria:** Are authoritative policies/controls and versions cited?
3. **Period:** Are effective dates and audit windows accurate?
4. **Population:** Is the full in-scope inventory known?
5. **Sampling:** Is methodology clearly stated without arbitrary extrapolation?
6. **Identity mapping:** Are immutable IDs and target namespaces used?
7. **Condition:** Are non-compliant behaviors/states stated measurably?
8. **Numerator/denominator:** Are counting units and cohorts defined?
9. **Evidence:** Are sources, timestamps, versions, collectors, and integrity present?
10. **Freshness:** Are target readbacks fresh enough and rightly scoped?
11. **Trust:** Are source logs and event producers trustworthy?
12. **Cause:** Is the root cause verified rather than subjective blame?
13. **Effect:** Is observed impact separated from potential risk?
14. **Severity:** Are versioned rubrics and risk factors applied?
15. **Owner:** Are finding, control, action, and risk owners clear?
16. **Management response:** Are owner confirmations/challenges and counter-evidence recorded?
17. **JML:** Are Joiner/Mover/Leaver evaluated by effectiveAt?
18. **IdP/SSO:** Are login and RP sessions treated separately?
19. **SCIM:** Are ACKs not substituted for target effectiveness?
20. **RBAC/ABAC:** Are roles, attributes, resources, tenants, and inherited rights checked?
21. **Non-human:** Are service principals/API keys/owners/trusts inventoried?
22. **Access review:** Are coverage, valid decisions, and remediation sufficient?
23. **Privilege:** Are JIT/PAM/admin SoD verified where appropriate?
24. **Residual access:** Are remaining effective access paths post-cutoff measured?
25. **Immediate correction:** Are known erroneous permissions remediated?
26. **Systemic CAPA:** Are primary root causes fixed?
27. **Acceptance criteria:** Are verifiable pass definitions stated?
28. **DueAt:** Are deadlines, dependencies, and extensions audited?
29. **Compensating controls:** Is effectiveness tested rather than merely described?
30. **Exceptions:** Approved, time-bound, and owned?
31. **Retests:** Are testers, methods, scopes, outcomes, and evidenceRefs recorded?
32. **Independent review:** Sufficient authority/objectivity per policy?
33. **History:** Are failed retests and severity edits preserved?
34. **Closure:** Never equate action DONE with finding VERIFIED_CLOSED?
35. **Reopen:** Do recurrences/drifts link back to original findings?
36. **Audit security:** No raw tokens/secrets/excess PII logged?
37. **Access control:** Do finding/evidence viewers hold tenant-scoped permissions?
38. **Retention:** Do logs and evidence follow applicable retention/legal policies?
39. **Dashboards:** Are Critical open, overdue, and coverage reported side-by-side?
40. **Reporting:** Are as-of dates, metric versions, and original cohorts preserved?
41. **Testing:** Are negative cases, out-of-order, stale roles, and timeouts tested?
42. **Governance:** Never silently alter criteria or denominators?
43. **Incident path:** Do dangerous usable permissions trigger immediate escalation?
44. **Outcomes:** Is there evidence risk actually decreased?

## 30. Summary

**An audit finding in Identity Audit** is a governed conclusion backed by **criteria, condition, evidence, cause, impact/risk, and corrective actions**. A useful finding does not merely "point out bugs", but clarifies **which control failed, who is accountable, and how remediation is proven**.

- **Criteria:** which requirements were genuinely effective during the audit period.
- **Condition:** reproducible discrepancies with accurate identities/entitlements/tenants/periods.
- **Evidence:** trustworthy, sufficiently scoped, with provenance.
- **Cause:** design, operational, mapping, or verifiability flaws.
- **Risk:** separating observed impacts from potential consequences.
- **CAPA:** remediating current discrepancies while preventing recurrence.
- **Retest:** verifying target and control effectiveness, never closing on gut feeling.

Within **Joiner–Mover–Leaver** IAM, audit findings can involve mistimed preboarding, residual Mover rights, unrevoked Leavers, rubber-stamp access recertifications, out-of-sync IdP/SSO/SCIM, overly broad RBAC/ABAC, orphaned service accounts, or logging lacking evidence.

**Key takeaway:** **A finding does not end when a ticket reads "Done"; it closes only when control criteria are proven met within authoritative scope, root causes are resolved, or residual risk is transparently governed.** Auditing adds value when it **reduces residual access and stops recurring gaps**, not when it merely boosts dashboard numbers.
