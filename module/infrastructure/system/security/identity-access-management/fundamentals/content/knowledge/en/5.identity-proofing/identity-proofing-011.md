# Fraud Detection

## Lesson Objectives

In identity proofing, systems must evaluate whether a registrant is actually the subject they claim to be. Bad actors may submit another person's data, altered evidence, or multiple coordinated applications. **Fraud detection** helps identify such indicators so enrollment workflows can take appropriate action.

Fraud detection is not merely spotting one incorrect field. An application with accurate data can still be submitted by an impersonator; an application with discrepancies can also belong to a legitimate user encountering input typos or missing evidence.

After this lesson, you will be able to:

- Explain the role of fraud detection in identity proofing and IAM.
- Distinguish risk signals, fraud suspicion, and confirmed fraud conclusions.
- Combine multiple signal sources without treating a single indicator as definitive proof.
- Design decisions to proceed, request supplements, await review, or block actions per policy.
- Evaluate errors, protect data, and manage manual review.

## 1. What Problem Does Fraud Detection Solve?

**Fraud detection in identity proofing** is the process of collecting and analyzing indicators showing that an application, evidence, or behavior may involve identity deception or abuse of the enrollment workflow.

This process helps answer:

- Are there signs the registrant is using someone else's identity?
- Does evidence show signs of alteration, reuse, or detachment from the current registration attempt?
- Might multiple applications belong to a coordinated fraudulent registration campaign?
- Is there unusual activity needing supplemental verification or manual review?

Results are typically a **scoped risk assessment**, not absolute truth about the registrant. Certainty depends on signal quality, source coverage, and investigation capacity.

### Three Concepts to Keep Separate

| Concept | Meaning | Example |
|---|---|---|
| Risk signal | An observation that may relate to fraud yet has alternative explanations | Multiple applications submitted from the same network in a short span |
| Fraud suspicion | Aggregated signals sufficient to require policy action | Evidence shows anomalies alongside multiple linked applications |
| Confirmed fraud conclusion | Grounded confirmation under organizational workflow and authority | Investigation confirms the application used stolen evidence for impersonation |

Do not store an unverified signal as a permanent label like `isFraudster=true` on a human record. Labels must reflect conclusion status, rationale, scope, and reviewability.

## 2. Position in the IAM Control Chain

Fraud detection supports identity proofing without replacing other activities.

| Activity | Primary Question | Limitation to Remember |
|---|---|---|
| Attribute validation | Is the attribute confirmed by an appropriate source? | Accurate data may have been obtained and used by someone else |
| Evidence checking | Is the evidence trustworthy and valid for this purpose? | Genuine evidence does not prove the submitter is its subject |
| Applicant verification | Is the registrant the person to whom the evidence or record refers? | A single check may not cover every spoofing vector |
| Fraud detection | Are there data or behavioral patterns suggesting fraud needing action? | No alert does not guarantee no fraud occurred |
| Authentication | Does the accessing party control the authenticator bound to the account? | MFA cannot fix enrolling the wrong subject from the start |
| Authorization | Which actions is the subject permitted in the current context? | Passing proofing does not automatically grant all privileges |

For example, an impersonator might register an account using stolen data from a real person and enable MFA on their own device. Subsequent logins may authenticate the registered device properly while the link between the account and the real-world person remains false.

Conversely, a legitimate person may use a new device, a shared network, or resubmit an application multiple times. Such signals require contextual evaluation rather than automatically treating them as fraudulent behavior.

## 3. Fraud Categories to Recognize

### 3.1. Impersonation Using a Real Person's Information

The registrant uses data or evidence belonging to someone else. Attributes may match trusted sources, so merely checking whether a name or ID exists is insufficient.

Protective measures must include binding the applicant to the right identity, verifying source and result integrity, and protecting subsequent authenticator linking.

### 3.2. Synthetic Identities

An application may combine real and fabricated information, or components from multiple different identities. Individual fields might appear valid while relationships among them lack support from appropriate sources.

Therefore, per-field cross-checking must pair with consistency checks and linkage to exact source records. Yet inconsistency is only an evaluation input; source errors or delayed syncs can also cause discrepancies.

### 3.3. Altered or Reused Evidence

Evidence may have modified content, be reused across applications, or arrive via channels not guaranteeing origin. Systems must check factors suited to the evidence type and capture workflow.

A clean-looking document or high-resolution photo does not automatically prove authenticity. Conversely, low-quality images may stem from device or lighting conditions—insufficient to conclude fraud.

### 3.4. Spoofing in Remote Verification

In workflows using images, audio, or video, consider both spoofs presented in front of capture devices and data substituted along the path into the system. A liveness check does not automatically guarantee the whole capture channel or every spoof type is defended.

Solutions must be evaluated by their genuinely supported scope, combining capture-flow protection and how results bind to the exact session. Check failures may require an alternative support path for legitimate users.

### 3.5. Bulk Registration and Workflow Abuse

Many automated or coordinated applications may seek to exploit benefits, consume resources, or probe weak review steps. Frequency and cross-application linkage signals help detect this abuse.

Distinguish fraudulent registration from legitimate onboarding waves, such as hundreds of employees registering together at an office on one day. High frequency is a reason for extra evaluation, not an automatic conclusion.

### 3.6. Support, Recovery, or Account-Linking Abuse

Once an account is enrolled, bad actors may pivot to support requests, changing contact details, binding new authenticators, or linking an external identity.

These flows need controls commensurate with the action's consequences. If support channels allow bypassing all preceding checks, initial proofing quality cannot protect accounts long-term.

## 4. Signal Groups and How to Interpret Them

### 4.1. Signals from Data and Evidence

Examples include attribute cross-check results, consistency across application sections, responses from issuing sources, or evidence anomalies.

A key limitation is that sources can also be wrong, incomplete, or delayed in syncing. "Not found" or "mismatch" outcomes must be read per source meaning and coverage rather than defaulting to fraud.

### 4.2. Signals from Sessions and Interaction Flows

Examples include unusual submission speed, constantly changing critical info, repeated submission attempts, or check results not bound to the current session.

Some signals reflect operational errors or poor UX. Users may click again due to slow networks; browsers may retry requests after drops. Flows must handle duplicate requests consistently while separating unexplained behaviors for evaluation.

### 4.3. Signals from Devices and Networks

Device, network address, or connection environment details can aid frequency and context assessment. These signals are not definitive identifiers of a human being.

Legitimate scenarios like corporate networks, dorms, households, VPNs, or device changes can make many people look alike at the network layer. Therefore, do not auto-merge applications or conclude impersonation based solely on an IP address.

### 4.4. Linkage Signals Across Multiple Applications

Systems can detect the same contact details, evidence, or devices appearing across multiple applications. Relationship analysis helps spot clusters hard to see when reviewing applications individually.

Yet technical links do not prove a single fraudulent actor. A shared support device or family contact address can produce legitimate links. Linkage results require context and appropriate data-viewing permissions.

### 4.5. Signals from History and Investigation Feedback

Previously confirmed cases can help spot emerging patterns. However, know where labels came from, how thoroughly they were confirmed, and whether they remain relevant.

If every application ever flagged by the system gets labeled "fraud", training data echoes the system's own guesses. This feedback loop turns early mistakes into the basis for future decisions.

### Do Not Blindly Stack Signals

Three signals sharing the same root cause do not provide three independent pieces of evidence. For example, unusual network location, unusual ISP, and a new IP address can all stem from one connection change.

Policy must weigh signal reliability, independence, and scope. Do not turn total alert counts into certainty without understanding what they reflect.

## 5. Designing the Evaluation and Handling Flow

```mermaid
flowchart TD
    A[Receive registration application] --> B[Check input and bind session]
    B --> C[Collect signals from authorized sources]
    C --> D[Evaluate signal quality and freshness]
    D --> E[Apply rules or models per policy]
    E --> F{Risk-handling action}
    F -->|Proceed| G[Run remaining mandatory proofing steps]
    F -->|Supplement| H[Request appropriate check or evidence]
    F -->|Review| I[Manual handling queue]
    F -->|Block action| J[Pause or reject per policy]
    H --> K[Re-evaluate with new results]
    I --> K
    K --> E
    G --> L[Enrollment decision across all conditions]
```

### 5.1. Identify the Event and Asset to Protect

Every assessment must attach to a clear event: new application submission, sensitive info change, enrollment completion, or account recovery. Risks and handling actions may vary across events.

What needs protection must also stay clear: the subject's account, personal data, access permissions, or system processing capacity. Rate limits against bulk submissions may protect operational capacity without verifying identity.

### 5.2. Use Only Signals with Clear Provenance

The server side must verify data from authorized sources, bound to the exact application and assessment attempt. Never trust browser-declared flags like `fraudCheckPassed=true` or `risk=LOW`.

When calling external evaluation services, verify response origin, integrity, timestamps, and correlation to the initiated request. A valid result for application A must not apply to application B or another organization.

### 5.3. Combine Rules and Models Under Control

Rules fit explicit business conditions; statistical models can help spot complex patterns. Both depend on data quality and need monitoring as environments shift.

A risk score is not automatically a fraud probability. Interpret it as a probability only when methodology and empirical validation support that reading. Do not display "90% sure fraud" just because a model returned 90 on an internal scale.

No single threshold fits every service. Action choices must balance false acceptance consequences, false rejection impact, review capacity, and business step requirements.

### 5.4. Keep Risk Assessment Separate from Proofing Conclusions

A design should separate at least three pieces of info:

| Information | Example | Meaning |
|---|---|---|
| Risk assessment | `REVIEW_REQUIRED` | Requires authorized person to review indicators |
| Proofing progress | `EVIDENCE_PENDING` | Still missing verification workflow conditions |
| Account status | `PENDING_ACTIVATION` | Account not yet cleared for normal usage |

`NO_ALERT` means only no alerts within the current evaluation scope. It does not replace checking attributes, evidence, verifying the applicant, or binding authenticators to the right subject.

Likewise, `REVIEW_REQUIRED` is not a "confirmed fraud" label. Illustrative statuses must be clearly interpreted so downstream apps do not misuse them.

### 5.5. Handling Missing Data and Source Outages

If an assessment service suffers an outage, the system lacks a result; there is no basis yet to conclude the applicant is fraudulent or safe.

Options include holding the application pending, bounded retries, or routing to a defined fallback plan. If permitting a limited onboarding area, separate that scope from permissions requiring completed proofing.

Never turn an unresponsive source into an automatic bypass for mandatory checks.

## 6. Assessment Data Example

This example uses dummy IDs and timestamps to illustrate storing an assessment needing review. This is not a mandatory protocol format or signal set.

```json
{
  "assessmentId": "assessment_demo_31",
  "applicationId": "app_demo_84",
  "organizationId": "org_demo_6",
  "eventType": "ENROLLMENT_SUBMITTED",
  "policyVersion": "proofing-fraud-v1",
  "assessmentStatus": "COMPLETE",
  "riskAction": "REVIEW_REQUIRED",
  "fraudConclusion": "UNCONFIRMED",
  "reasonCodes": [
    "EVIDENCE_CONSISTENCY_REVIEW",
    "RELATED_APPLICATIONS_REVIEW"
  ],
  "evidenceReferences": [
    "evidence_ref_demo_18"
  ],
  "assessedAt": "2026-01-15T08:00:00Z",
  "correlationId": "corr_demo_73"
}
```

Key points to keep clear:

- `assessmentStatus=COMPLETE` states the assessment finished processing, not that proofing succeeded.
- `riskAction` is the risk-handling action; `fraudConclusion` expresses the current conclusion level.
- `policyVersion` helps explain why the same data may lead to different actions when policy changes.
- `applicationId`, `organizationId`, and `eventType` preserve result scope.
- Reason codes serve handling and auditing without needing to hold full sensitive data.
- Evidence reference IDs can also link to personal data and must be protected.

Account activation decisions must be executed by the enrollment flow based on all conditions. Do not let a downstream app see `assessmentStatus=COMPLETE` and automatically grant permissions.

## 7. End-to-End Example: Employee Enrollment Portal

Suppose an enterprise runs a portal for new employees to register internal accounts. HR sources confirm employment relationships, while the proofing flow must bind the registrant to the exact record.

### Case A: Multiple Applications on the Same Network Yet Legitimate

The company holds an on-site onboarding session. Many people submit applications from the same network within a short window.

IP-only evaluation may trigger bulk alerts. When combined with onboarding session context, unique invitations, HR records, and individual verification outcomes, the system can handle them accurately.

Do not use "same IP" to merge accounts. Each person still needs separate subject identifiers and authenticators.

### Case B: Data Matches Yet Registrant Is Unverified

Name and employee ID match HR sources. However, signs appear requiring review of the link between the applicant and submitted evidence.

The system keeps "attributes matched" and "suspicion needs review" separate. The account is not activated normally until required conditions are resolved.

This case shows accurate data is insufficient to rule out impersonation. Enabling MFA on the operator's device also does not replace the missing verification step.

### Case C: Evidence Hard to Read

An applicant uses an old device and photos turn out blurry. Tools cannot reliably assess evidence quality.

An appropriate outcome may request recapture or offer another support method. "Insufficient data to check" should not turn into "forgery detected".

If quality issues hit many users on similar devices, operations teams must review flow compatibility rather than merely raising blocking thresholds.

### Case D: Exception Through Support

An application lands in the review queue. The requester contacts support asking for immediate activation and binding of a new authenticator.

Support staff must operate within authority, verify grounds, and save audit trails. A caller knowing name, email, or employee ID does not prove account control.

If an exception occurs, specify which condition was met via an alternative method and who was authorized to decide. Do not merely flip the account straight to `ACTIVE` and consider the suspicion resolved.

## 8. Manual Review and Re-Evaluating Decisions

Review queues need sufficient info without granting privileges beyond duty. Reviewers need to know which signals to inspect, which data sources are permitted, and which conclusions can be issued.

A workflow may include:

1. Confirming the application and organizational scope under review.
2. Checking the basis of alerts and legitimate explanations.
3. Requesting supplemental data or verification steps if truly needed.
4. Recording decision, rationale, actor, and referenced evidence.
5. Routing the application to the appropriate step or closing per policy.

Permissions to view evidence, edit conclusions, and activate accounts should be restricted by duty. High-impact exceptions may need extra approvers per privilege-management policy.

Legitimate users need appropriate paths to fix errors, supplement data, or request re-evaluation. Notices should clarify next steps without leaking others' data or unnecessary internal details of detection mechanisms.

Manual decisions can also err. Track decision reversals, variance across reviewers, and downstream investigation outcomes. Do not treat every initial decision as immutable ground truth.

## 9. Measuring Effectiveness and Understanding Error Rates

### 9.1. Four Fundamental Outcomes

Suppose "positive" means the system flags suspicion. To measure quality, compare against grounded actual outcomes, even if those conclusions arrive later.

| Actual Outcome After Verification | System Flagged | System Did Not Flag |
|---|---|---|
| Fraud present | True positive, TP | False negative, FN |
| Legitimate | False positive, FP | True negative, TN |

- **Precision** = `TP / (TP + FP)`: among flagged applications, how many are actually fraudulent.
- **Recall** = `TP / (TP + FN)`: among genuinely fraudulent applications, how many were caught.
- **False positive rate** = `FP / (FP + TN)`: among legitimate applications, how many were erroneously flagged.

Each rate has a different denominator. "Share of flagged applications that are fraudulent" is not "share of legitimate users erroneously flagged".

### 9.2. Example When Fraud Represents a Small Share

Suppose there are 10,000 applications, and sufficient post-review confirms 100 fraudulent and 9,900 legitimate applications. The system accurately flags 80 fraudulent applications and erroneously flags 198 legitimate ones.

| Quantity | Value |
|---|---|
| TP | 80 |
| FN | 20 |
| FP | 198 |
| TN | 9,702 |
| Recall | `80 / 100 = 80%` |
| False positive rate | `198 / 9,900 = 2%` |
| Precision | `80 / 278 ≈ 28.8%` |

Even with a false positive rate among legitimate users of just 2%, most flagged applications in this example remain legitimate users. That is why an alert should normally trigger appropriate actions like review or supplementation rather than auto-assigning a fraud conclusion.

Numbers only illustrate calculation, not quality targets or thresholds for production systems.

### 9.3. Monitor Operational Impact Too

Beyond precision and recall, observe:

- Share of applications needing review and queue wait times.
- Number of legitimate users abandoning due to friction.
- Decisions overturned after supplementation or re-evaluation requests.
- Fraud discovered late after accounts activated.
- Source error rates, missing data, and variance across channels or device types.

Label data may be incomplete. Investigating only flagged applications makes it hard to know how much fraud slipped through unflagged groups. Evaluations must note this limit and use suitable post-audit sampling.

An alert spike may reflect a new fraud campaign, yet can also stem from failing sources, UI changes, delayed data syncs, or a concentrated onboarding wave. Investigate root causes before concluding.

## 10. Data Protection and Trust Boundaries

### 10.1. Collect Only Necessary Data

Fraud detection should not become an excuse to collect every reachable piece of data. Define each signal's purpose, who gets access, retention periods, and disposal once no longer needed.

Device details, cross-application links, evidence photos, or contact info can become sensitive when combined. Replacing with IDs or hashes does not automatically anonymize data; records can still link or infer about a person.

### 10.2. Protect Lookup and Assessment APIs

Only authorized components may query data or modify conclusions. Do not let APIs become tools letting outsiders probe whether someone registered, got flagged, or links to other applications.

External provider results also need access controls and scoped usage. Do not assume an external watchlist is accurate, complete, and always up to date.

### 10.3. Keep Trails While Limiting Raw Data

Audit events should record assessment ID, application, organization, action, policy version, reason codes, timestamp, and actor. Detailed evidence can stay in a separate repository if needed, with restricted read access.

Never write passwords, OTPs, secret keys, or access tokens into logs. Logs and evidence reference IDs need integrity protection and retention controls as data capable of impacting users.

### 10.4. Control Result Application

Retried requests or out-of-order responses must not let old results overwrite newer decisions. State transitions must check current application, assessment attempt, and conditions.

Blocking actions, account suspensions, or lifting restrictions must be enforced server-side. UI buttons being hidden or shown assist UX only, not access protection.

## 11. Connecting to Identity and Permission Lifecycles

### After Enrollment

An account that passed proofing can still be compromised or misused. Events like changing contact details, account recovery, or registering new authenticators require risk assessments suited to their own risks.

Full re-proofing is not necessarily required for every change. Select controls matching what needs proving, without letting weaker recovery paths become detours to privileged accounts.

### In SSO and Identity Federation

Applications need to understand the meaning of assurance details passed by identity providers. Successful federated sign-in does not guarantee all local enrollment or anti-fraud requirements of the application were met.

Linking external identities to existing privileged accounts must be controlled. Matching email or display name alone is insufficient to auto-merge accounts and transfer privileges.

### In Privilege Management

A risk alert can serve as an input to policies protecting sensitive operations. However, risk scores do not replace RBAC, ABAC, or privilege approvals. Low-alert accounts still receive only permissions needed for tasks.

When suspending or restricting an account, determine impacts across sessions, tokens, and connected systems per architecture. Flipping one flag in a profile that enforcement points do not read or refresh may fail to stop access.

### For Workload Identities

Workloads can also be registered or granted permissions under wrong owner info. Confirmation sources normally come from provisioning systems and runtime platforms rather than human evidence. Principles remain checking source, subject, scope, and needed permissions before issuing or binding credentials.

## 12. Common Design Mistakes

| Mistake | Consequence | Handling Direction |
|---|---|---|
| Treating no alerts as proofing passed | Skips mandatory verification steps | Keep fraud assessment separate from enrollment conditions |
| Treating one IP address as one human | Falsely blocks or merges users | Combine context and proper linking bases |
| Auto-labeling all evidence errors as fraud | Harms users hitting technical glitches | Distinguish poor quality, inconclusive, and suspicion |
| Trusting risk scores sent by browser | Controls bypassed by tampering requests | Server fetches and checks results from authorized sources |
| Skipping checks when sources fail | Creates bypasses to accounts or permissions | Maintain pending states and defined fallbacks |
| Letting support activate accounts arbitrarily | Nullifies preceding controls | Restrict authority, log reasons, and control exceptions |
| Measuring only blocked fraud counts | Misses impacted users or escaped fraud | Track error rates, wait times, and post-audit results |
| Using alerts themselves as confirmed fraud labels | Creates loops reinforcing errors | Track label provenance and update after investigation |
| Storing all data for investigation convenience | Increases leak and purpose-creep risks | Minimize data, separate evidence stores, and enforce authorization |

## 13. Key Takeaways

- Fraud detection identifies fraud signals and patterns; results typically carry uncertainty that must be expressed clearly.
- Risk signals, suspicion, and confirmed conclusions are three distinct levels of information.
- Source-matching data does not prove the applicant is the subject; lack of alerts also does not replace proofing steps.
- Decisions must rely on signal quality, context, currency, and degree of independence.
- Detection errors directly impact users and operations; precision, recall, and false-alert rates must be read with accurate denominators.
- Data controls, manual handling, exceptions, and account recovery are essential parts of anti-fraud mechanisms.
- Post-enrollment, access permissions must continue following current policies and the principle of least privilege.
