# Proofing Reviews in the IAM Identity Lifecycle

> **Chapter: Identity proofing.** Proofing review is the activity of re-evaluating **the trustworthiness of identity verification** and the binding between a verified identity and the person owning or using an account. Its goal is to detect evidence that is no longer suitable, mislinked people, fraud, conflicting data, or changes that cause identity assurance to no longer meet requirements. In IAM under **Joiner–Mover–Leaver (JML)**, reviews must be driven by risk, lifecycle events, and audit evidence.

## Learning Objectives

After completing this lesson, you will be able to:

1. Explain **identity proofing review** and distinguish it from login authentication, access reviews, HR checks, and re-proofing.
2. Recognize **when** a review is needed: scheduled intervals, JML events, security incidents, identity disputes, account recovery, or sensitive access requests.
3. Build a workflow to review evidence, record consistency, account-linking quality, and required assurance levels.
4. Decide when source reconciliation suffices, when clarification is needed, and when full re-proofing with anti-spoofing and human oversight is required.
5. Design states, logs, access limits, personal data protections, and exception handling in an IAM workflow featuring IdP, SSO, SCIM, and RBAC/ABAC.

## 1. What Is a Proofing Review?

**Identity proofing** is the process of collecting and inspecting necessary evidence to establish that a claimed identity genuinely ties to a specific human within an organizationally accepted context. Depending on policy, it may involve verifying attributes from trusted sources, validating evidence validity, and **binding**—linking the workflow participant to the verified identity.

**Proofing review** is the activity of re-evaluating the outcome or trust basis of that process, such as:

- Was the profile verified using the right workflow and assurance level per policy at account creation?
- Does the evidence or source confirmation remain suitable for the current purpose?
- Are the worker ID, IAM identity, IdP User, and application accounts currently linked to **exactly one authorized individual**?
- Have new events lowered confidence, such as duplicate records, fraud alerts, changes to key ID documents/identifying attributes, or anomalous account recovery?
- Should we re-check partially, run full re-proofing, block a sensitive permission, or escalate to manual investigation?

A review may conclude by **retaining the trust level**, **updating evidence and attributes**, **requesting re-verification**, **applying proportionate access restrictions**, or **escalating to risk handling**. Never assume every review forces users to resubmit ID documents.

### Distinguishing From Other IAM Activities

| Activity | Question to Answer | Example |
| --- | --- | --- |
| **Initial identity proofing** | Is the identity applicant really who they claim to be? | Checking and matching records for a new hire. |
| **Proofing review** | Is the trust basis of an issued identity still complete and suitable? | Re-checking the HR–IAM link after spotting duplicate accounts. |
| **Re-proofing** | Must the identity verification step be re-executed to re-establish trust? | Starting re-verification when suspecting the account holder is not the rightful owner. |
| **Authentication** | Does the user executing a login session prove possession of the authenticator? | Logging into the IdP with passkey/MFA. |
| **Access review / recertification** | Does this person still need their granted roles and permissions? | Manager re-confirming access to the accounting app. |
| **Employment / eligibility verification** | Does this person still hold a valid work relationship or contract? | HR confirming a contract remains active. |
| **Account recovery** | How to restore account control to the rightful owner? | Recovering lost MFA and re-verifying when risk is high. |

These activities can trigger one another, yet their **purposes and evidence differ**. For instance, a strongly proofed person may still hold unnecessary admin privileges; good proofing does not replace access reviews. Conversely, a successful password reset does not prove initial proofing met required trust levels.

## 2. What Should Be Inspected in a Proofing Profile?

Reviews should examine **evidence and control outcomes** tied to establishing and maintaining identity, rather than looking solely at name, email, or a `verified=true` flag.

| Area to Inspect | Verification Questions | Example Findings |
| --- | --- | --- |
| **Source and identifiers** | Which source is authoritative for this person? Are IDs stable, scoped to the right namespace and tenant? | Two IAM profiles linked to one worker ID due to sync bugs. |
| **Proofing evidence** | Are method, outcome, timestamp, and acting person/system documented? | A privileged account lacking proof it ever completed required verification. |
| **Validity** | Is the evidence reliable enough and still fitting for the requested identity type/task? | A partner record confirmed by a sponsor whose contract expired. |
| **Binding** | Was the verified participant accurately bound to the source identity and accounts? | Manually linking an IdP User to the wrong HR record. |
| **Consistency** | Are there material conflicts across HR, IAM, IdP, and apps? | Duplicate employee IDs, mismatched start dates, recycled email. |
| **Assurance level** | Does the proofing outcome match the risk-based trust required for the operation? | Account created via email invite requesting access to highly sensitive data. |
| **Risk events** | Are there spoofing alerts, identity complaints, fraud, or suspicious recoveries? | A user reports never having requested an account under their name. |
| **Audit evidence** | Can we trace who reviewed, verdict, exceptions, and executed actions? | Record marked checked with no timestamp or accountable actor. |

In some frameworks, **Identity Assurance Level (IAL)** denotes identity assurance based on proofing. Never self-assign high IAL merely because a user enabled MFA or exists in the IdP: **proofing assurance** and **authentication assurance** are two separate dimensions. When applying a specific IAL or assurance framework, define requirements and evidence strictly per organizational policy, standards, and workflows.

### Three Trust Layers That Must Connect

~~~mermaid
flowchart LR
    S["Authoritative identity source<br/>HR / partner / registration flow"] --> P["Identity proofing result<br/>Evidence, trust level, timestamp"]
    P --> I["Identity in IAM<br/>Stable ID and status"]
    I --> A["Accounts in IdP / applications"]
    A --> R["Sessions, groups, roles, and access"]
    P --> V["Risk-based proofing review"]
    I --> V
    A --> V
    V --> C["Conclusion and controlled actions"]
~~~

A broken link at any step can bind permissions to the **wrong person**. A User logging in successfully shows only that authentication accepted whoever controls the authenticator; it does not prove the HR record and initial identity evidence were connected accurately.

## 3. When Should a Proofing Review Be Triggered?

Combine **risk-based periodic reviews** with **event-driven reviews**. Frequency, trigger thresholds, and inspection rigor must be defined by organizational policy; no single cadence fits all identities.

| Trigger | What to Evaluate | Potentially Appropriate Action |
| --- | --- | --- |
| **Scheduled review due** | Does the profile still hold sufficient evidence, match the right person, and meet current mandates? | Reconcile records, assess risk; re-verify if missing or trust degraded. |
| **Joiner / rehire** | Was the right person verified; does the prior record validly link to the returning worker? | Match against source, proof per policy; never blindly resurrect all old rights. |
| **Mover** | Does the role/source change introduce higher identity trust mandates or ID conflicts? | Evaluate assurance level; re-proof when needed alongside separate access reviews. |
| **Leaver** | Are there accounts, identity links, or evidence to retain for audit and prevent wrongful reuse? | Revoke access; keep records per retention rules without delaying access locks. |
| **Sensitive access request** | Is current proofing trustworthy enough for intended operations/data? | Check prior to granting; mandate supplemental verification when policy requires. |
| **Account / MFA recovery** | Are there signs someone else is attempting identity takeover? | Tighten recovery controls; re-verify owner when risk is elevated. |
| **Fraud alert or duplicate profile** | Is identity spoofed, mislinked, source compromised, or data wrong? | Open investigation case, restrict risky activity, reconcile evidence manually. |
| **Data source migration** | Did an HR switch, IdP migration, or mapping change break identity integrity? | Reconcile identifiers and account sets against migration manifests. |
| **Identity / privacy dispute** | Does the subject repudiate or request corrections to identifying info? | Verify request, investigate under controls, fix authoritative source data. |

### Do Not Equate Mover With Mandatory Re-Proofing

An employee moving from support to accounting needs an **RBAC/ABAC access review and update**, yet if identification remains solid and new access demands no higher trust, re-collecting ID documents may be **unnecessary**. Conversely, when an account is nominated as a sensitive system administrator after only minimal onboarding checks, the workflow may need to verify identity assurance before granting access.

A Mover event is a **risk evaluation checkpoint**, not an automatic command to re-collect all personal data.

## 4. Risk-Based Proofing Review Workflow

A reference seven-step process executable by IAM/IGA workflows and security teams:

1. **Initiate review case.** Record identity, trigger event, scope, involved systems, operation sensitivity, and priority. Use immutable IDs; never open cases solely by display name.
2. **Verify source and data access permissions.** Identify HR, contractor systems, or authorized registration sources; verify the reviewer has valid rights to view evidence.
3. **Collect minimal data.** Query prior proofing metadata: method type, timestamp, outcome, source, recorded assurance level, policy version, account links. Open sensitive raw evidence only when genuinely required.
4. **Reconcile and assess risk.** Check identity integrity, duplicates, new events, anomalous sources, record age, fraud signals, and current assurance mandates.
5. **Select remediation.** Options include keeping as-is, verifying a single attribute, requiring re-proofing, routing to human assessment, pausing new grants, or restricting at-risk access paths per policy.
6. **Execute and verify.** Update trust status, evidence, and related flows; if restricting access, enforce at IdP/apps, revoke sessions where appropriate, and read back results.
7. **Close case and schedule follow-up.** Store verdict, rationale, actor, per-system results, exception expirations, and next review date; handle evidence data per retention schedule.

~~~mermaid
flowchart TD
    T["Event or periodic review"] --> K["Create review case<br/>Define scope, risk, and owner"]
    K --> E["Reconcile source, proofing metadata,<br/>and account links"]
    E --> D{"Evidence and trust level<br/>still meet policy?"}
    D -->|Yes| P["Confirm outcome<br/>write audit evidence"]
    D -->|Uncertain| M["Request clarification / human review"]
    D -->|No| R["Re-proofing or fraud handling<br/>per risk level"]
    M --> Q{"Resolved?"}
    Q -->|Yes| P
    Q -->|No| R
    R --> C["Control access/sessions as needed<br/>and verify target systems"]
    C --> H["Store conclusion, time-bound exceptions,<br/>follow-up plan"]
    P --> H
~~~

### Why Separate Reviewer From Subject Under Review?

If users can confirm their own identity, approve their own evidence, and grant themselves privileges, the system loses fraud control. For sensitive cases, enforce **separation of duties (SoD)** across requester, verifier, exception approver, and privilege granter. Reviewer actions must also be logged, including every view or export of identity evidence.

## 5. When Is Re-Proofing Needed and How Should It Work?

**Re-proofing** means re-executing part or all of identity verification under current policy to elevate or restore confidence. It may be necessary when:

- The initial profile lacked verification steps demanded by new permissions/operations.
- Evidence displays forgery signs, conflicts with authoritative sources, or faces disputes.
- Account takeover is suspected and standard recovery cannot establish ownership.
- An account merge/duplication or system migration degraded user–account mapping reliability.
- Prior proofing outcomes lack auditability or no longer satisfy policy for high-risk tasks.

Depending on risk, choose:

| Response Level | When Appropriate | Example |
| --- | --- | --- |
| **Data reconciliation** | Administrative changes occurred while core identity remains trustworthy. | Comparing HR ID and contract status after Mover. |
| **Single-attribute re-verification** | One access-impacting attribute is wrong or unclear. | Re-confirming sponsor and contract end date. |
| **Manual review** | Evidence conflicts, suspected forgery, or untrusted provenance. | Two records claiming one target account. |
| **Full re-proofing** | No remaining trust basis linking identity to user, or higher assurance needed. | Legacy onboarding cannot identify who actually completed checks. |
| **Fraud investigation / incident handling** | Signs of deliberate identity theft, trading, or forgery. | Someone denies ever registering an account opened in their name. |

**No single document set or check method fits everyone.** Evidence collection must be proportionate to risk, laws, and data policies. For remote verification, address document forgery, synthetic identities, deepfake videos, and workflow manipulation; countermeasures include checking trusted sources, validating evidence, and involving trained operators. Never promise that one biometric cue or automated match eliminates all fraud.

### Users Unable to Complete Standard Checks

Provide controlled alternative workflows for individuals unable to use automated methods, lacking default document types, or facing device, language, or accessibility barriers. Alternative flows must still meet appropriate assurance with operators, evidence, and exception limits; never treat personal data differences as automatic fraud indicators.

## 6. Review States and Decision Rules

An IAM system may employ an internal state machine as follows (state names are illustrative):

| State | Meaning | Next Action |
| --- | --- | --- |
| `NOT_DUE` | Not yet due and no open triggers. | Keep monitoring risk events. |
| `REVIEW_REQUIRED` | Trigger or scheduled cycle requires evaluation. | Assign owner, lock case scope. |
| `UNDER_REVIEW` | Reconciling evidence and sources. | Minimal collection, log actions. |
| `NEEDS_CLARIFICATION` | Unclear data or conflicting sources. | Request clarification, block automatic approval. |
| `REPROOFING_REQUIRED` | Identity re-verification required per policy. | Initiate appropriate re-proofing flow. |
| `VERIFIED` | Review passed requirements at assessment time. | Store evidence, schedule next periodic/event review. |
| `REJECTED` | Failed after required verification steps. | Apply risk controls, notify, and offer policy remediation. |
| `EXCEPTION_APPROVED` | Exception granted by authorized party. | Enforce scope, duration, accountable owner, and monitoring. |

Proofing review state is **neither** IdP login state nor HR employment state. A User may be `UNDER_REVIEW` yet still retain partial work access while the case resolves; conversely, a `VERIFIED` account must still be revoked when HR emits a valid Leaver.

### Illustrative Decision Policy

The pseudocode below merely illustrates how policies connect. It is not a turnkey IdP/SCIM policy:

~~~text
WHEN a privileged access request arrives:
    CHECK identity.active and employmentEligibility
    CHECK proofing status and required assurance level

    IF proofing has serious unresolved suspicion:
        DENY automatic granting of new privileges
        OPEN review case and notify authorized personnel
    ELSE IF assurance level not yet met:
        REQUIRE appropriate re-proofing before considering grant
    ELSE:
        PROCEED to check RBAC/ABAC, approvals, SoD, expiration
        GRANT under least privilege and reconcile target

WHEN a valid Leaver arrives:
    REVOKE permissions per Leaver event, do not wait for proofing review
~~~

Suspected takeover of an active account demands separate incident response assessment, potentially needing immediate session termination or shortening. Controls must fit risk and have owners, avoiding both leaving dangerous paths open and arbitrarily locking out people over minor data typos.

## 7. Relationship With IdP, SSO, SCIM, RBAC/ABAC, and Service Accounts

| Component | Role in Managing Proofing Reviews | Limits to Recognize |
| --- | --- | --- |
| **HR / identity source** | Supplies employment info, source IDs, attributes, and JML events. | Valid HR record does not prove all identity proofing evidence itself. |
| **IAM / IGA** | Orchestrates review cases, approvals, evidence, states, and policies. | Internal confirmation flags require evidence sources, accountable actors, and timestamps. |
| **IdP** | Ties identities to authenticators, login policies, and groups. | Good MFA does not automatically upgrade initial proofing results. |
| **SSO (OIDC/SAML)** | Passes trusted authentication info to federated apps. | Apps should not treat arbitrary claims as proofing proof without source contracts/assurances. |
| **SCIM / provisioning** | Creates, updates, disables target Users and groups on request. | SCIM is not a protocol to inspect IDs or guarantee the logged-in user is the record owner. |
| **RBAC / ABAC** | Limits access by role, attribute, risk, and conditions. | Proofing state is one protected policy input; does not replace resource, tenant, or duration checks. |
| **PAM** | Manages time-bound privileged access and heightened approvals. | Passing proofing does not qualify an account for standing admin rights. |
| **Audit / monitoring** | Spots anomalies, correlates events, confirms execution, preserves trails. | Logs must not store ID scans, tokens, or unnecessary sensitive data. |

A sound design keeps review outcomes in IAM/IGA and exports **agreed trustworthy signals** to the IdP or policy engine only if apps truly need them. Signals need integrity protection, validity windows, and usage context. Never pass ID photos or full verification details freely to every app just to evaluate one access rule.

### Service Accounts and Workloads

**Human-style identity proofing must not be mechanically applied to service accounts.** For machine identities, the equivalent problem is verifying **the service is real, who is accountable, where the workload runs, and which source is authorized to create it**. Reviews focus on:

- Are business and technical owners still employed, assigned, and authorized?
- Does the machine account link to the right active app, environment, and workload?
- Are credentials, trust policies, federation bindings, certificates, or keys still scoped and unexpired?
- Are there orphan credentials/accounts from retired projects or departed owners?
- Upon owner change or decommissioning, were required permissions, keys, and sessions revoked?

For example, when a CI/CD job's developer resigns, do not force the "job" to submit a passport. Re-verify the **service owner**, machine identity issuer, permission scope, and credential state, revoking invalid trust links.

## 8. Data Protection and Evidence Quality

Proofing profiles can contain sensitive PII. Thus, effective reviews must simultaneously maintain **integrity, confidentiality, and auditability**.

### Minimal Collection and Retention

- Prefer storing **outcome metadata** (method, timestamp, verifier unit, case ID, status) instead of document scans when keeping raw content is unnecessary.
- Collect only data needed for policy-defined assurance; enforce purpose limitation and retention schedules.
- Encrypt data at rest and in transit, restrict viewers, and log every access or export of evidence.
- When ID images or biometrics are required, apply dedicated basis and safeguards; prevent leaks via logs, tickets, routine emails, or broad reports.
- Support fixing wrong details at authoritative sources and resyncing, keeping audit history per compliance needs.

### Technical Evidence and Business Evidence

A review case may need both:

1. **Technical evidence:** proofing service check outcomes, reference IDs, workflow version, account-link integrity, reconciliation outcomes.
2. **Business evidence:** HR sources, contractor sponsors, exception approvals, justification for requested access tiers, effective dates.

Record **references to evidence in controlled vaults**, rather than embedding raw payloads into every event. When sources fail or records collide, keep sufficient investigation trails and actor logs while avoiding duplicating personal data unnecessarily.

### Example Internal Review Record

This JSON is an illustrative design model, not an SCIM/OIDC payload or standard schema:

~~~json
{
  "reviewId": "prv-00842",
  "identityId": "iam-user-239",
  "sourcePersonRef": "HR:EMP-2039",
  "trigger": "REHIRE_IDENTITY_LINK_CHECK",
  "riskTier": "ELEVATED",
  "reviewState": "NEEDS_CLARIFICATION",
  "proofingEvidenceRef": "vault://proofing/case-441",
  "lastProofingMethod": "SUPERVISED_VERIFICATION",
  "policyVersion": "id-proofing-v3",
  "reviewOwnerRole": "IDENTITY_REVIEWER",
  "requestedAt": "2026-11-23T09:00:00+07:00",
  "accessDecision": "PRIVILEGE_GRANT_PENDING",
  "correlationId": "corr-445"
}
~~~

Never store any `proofingEvidenceRef` as a public URL exposing documents directly. `riskTier` and states in the example are internal conventions requiring concrete definitions and workflows in production.

## 9. Typical Scenarios and How to Handle Them

### Scenario A — Employee Rehired After a Long Absence

**Situation:** Minh worked at the company, resigned, and returned. HR creates a new contract record while the IdP holds the old disabled account. Minh's email matches the email used previously.

**Risk:** The system might mislink the new hire to the old account via email matching alone, or re-enable privileged rights before checking identity continuity.

**Handling:** Cross-check source identifiers per rehire policy, verify the returning individual validly corresponds to the prior record, review proofing history, and execute re-proofing if needed. Then grant **permissions matching current work**, never restoring all old roles verbatim; reconcile target accounts and log audits.

### Scenario B — Two Accounts Sharing One Worker ID

**Situation:** An IdP migration caused two Users to point to one `employeeId`; one account holds elevated privileges.

**Risk:** Access activity may be attributed to the wrong person; Mover or Leaver flows may revoke wrongly or miss permissions.

**Handling:** Pause **automated granting of extra sensitive access** on ambiguous links; open a case, reconcile identity against trusted sources, inspect mappings, proofing history, privileged accounts, and owners. Upon resolution, reconcile all involved accounts and audit active permissions. Never merge records solely by name/email.

### Scenario C — User Loses MFA and Requests Recovery

**Situation:** An employee requests an MFA reset via email. Concurrently, the system detects logins from an anomalous context.

**Risk:** An attacker may control the email channel and attempt account takeover via recovery.

**Handling:** Apply a risk-proportionate recovery workflow, heighten owner verification, and add monitoring and manual approvals when needed. Check sources, evidence, and outcomes; if compromise indicators exist, run session/credential incident handling. Post-recovery, never grant higher access than before.

### Scenario D — Mover to a Sensitive Position

**Situation:** Thảo transfers to financial operations and requests payment approval rights. Initial proofing included only minimal onboarding checks.

**Risk:** Identity trust level may fall below what sensitive operations demand.

**Handling:** Check assurance requirements for the new rights; if unmet, mandate supplemental proofing before granting privileges. Simultaneously verify SoD, RBAC/ABAC, resource owner approvals, and revoke unneeded old role access.

### Scenario E — Departing Employee With an Open Proofing Case

**Situation:** An's record awaits review due to duplicate data; HR emits a Leaver event effective today.

**Risk:** If the system waits for the proofing case to close before locking the account, An may continue accessing past their departure time.

**Handling:** **Execute Leaver and revoke permissions at the effective time**, while retaining the evidence case to resolve duplicate records, linked accounts, and retention per policy. Separately assess whether other Users/accounts were impacted by the mis-mapping.

## 10. Auditing and Operational Metrics

An auditable review system must answer:

- **Who** triggered the review, and based on which event or schedule?
- **Which identities and accounts** are in scope, and what are the authoritative data sources?
- **Which evidence** was inspected, type/method, whose verdict, and which policy version?
- **Which risk** required clarification, re-proofing, access limits, or investigation?
- **Who** approved exceptions, for what scope and duration, and who owns follow-up?
- **Which systems** were updated, how were changes applied, and what discrepancies remain unresolved?

Metrics should be analyzed by risk level and identity type:

| Metric | What Issue Does It Detect? | Caveats When Interpreting |
| --- | --- | --- |
| Rate of profiles lacking valid evidence | Gaps in legacy proofing or migrations. | Segment by job role and required assurance. |
| Count of duplicate/uncertainly linked profiles | Risk of giving accounts to wrong people. | Prioritize profiles holding privileges or sensitive resources. |
| Review case resolution time | Speed of addressing identity risk. | Benchmark by severity; do not rush complex cases closed. |
| Count of overdue pending re-proofing cases | Unresolved access risk or blocked valid business needs. | Track user impact and interim controls. |
| Rate of exceptions still active past expiration | Weaknesses in revoking temporary controls. | Reconcile actual state and audit emergent rights. |
| Count of target accounts still mis-mapped post-handling | Effectiveness of IdP, SCIM, and connector updates. | Track per target system rather than just counting sent commands. |
| Successful appeal/overturn rate | Signs of inaccurate review verdicts. | May indicate needed improvements in workflows and accessibility. |

Provide **feedback, appeal, and correction** mechanisms when users are blocked by inaccurate data. For automated outcomes with significant impact, consider human review, explainable rationales, decision trails, and handling aligned with current data policies.

## 11. Self-Check Exercises

**Question 1.** An employee just switched departments while identity records remain unchanged, no fraud signals exist, and the new role needs no higher assurance. Must full re-proofing run?

*Hint:* Not by default. Execute Mover and access reviews to recompute permissions; require re-proofing only if triggers or specific assurance mandates apply.

**Question 2.** An account logged in via SSO with MFA. Can we conclude initial proofing is trustworthy enough for sensitive admin rights?

*Hint:* No. Authentication and proofing answer different questions; inspect proofing outcomes/evidence and policies governing that permission.

**Question 3.** A system detects two Users pointing to one HR ID, with one User holding high privileges. How should it respond?

*Hint:* Open a mapping review case, halt automated addition of sensitive rights, cross-check authoritative sources, evaluate active sessions and permissions, fix wrong links, and read back target systems.

**Question 4.** Why should ID document images not be pushed to all applications via provisioning?

*Hint:* Unnecessary for most access decisions and expands exposure of sensitive data. Keep evidence in controlled systems and share minimal trusted signals/statuses under trust agreements.

**Question 5.** During a proofing review, HR emits a valid Leaver. Which workflow takes priority?

*Hint:* Revoke access per Leaver at the effective timestamp; continue processing the proofing case to ensure all linked accounts are identified, investigated, and necessary evidence retained.

**Question 6.** For a service account running backup jobs, should document verification be performed on the account itself?

*Hint:* No. Review workload identity, owner, permissions, credentials, and service lifecycle; human proofing applies when verifying accountable human owners or authorized representatives.

## Key Takeaways

- **Proofing review** re-checks identity trustworthiness and person–account link quality; **authentication** checks login sessions, while **access review** checks needed permissions.
- Combine **risk-based review schedules** with **event triggers**; never assume Mover always requires re-submitting documents or that MFA replaces proofing.
- Reviews require authoritative sources, verifiable metadata/evidence, assurance assessment, re-proofing capability, independent approvals, time-bound exceptions, and outcome reconciliation.
- **IdP/SSO, SCIM, and RBAC/ABAC** support login, provisioning, and access enforcement; they use proofing outcomes properly only with clear bindings, trusted provenance, and explicit policies.
- Across **Joiner–Mover–Leaver**, keep access aligned with real state, revoke when needs end, and check residual access across all target accounts.
- Protect personal data via **minimal collection, evidence-viewing controls, retention limits, and audits**, paired with manual remediation paths for valid user appeals.
