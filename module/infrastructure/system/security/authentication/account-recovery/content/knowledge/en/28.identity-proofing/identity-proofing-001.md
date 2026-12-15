# Identity proofing levels

## 1. Objectives and scope

In the **Identity Proofing** chapter of the **SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY** module, identity proofing helps evaluate whether the requester is truly bound to the claimed identity. This problem becomes critical when a user loses their password, MFA, passkey, or authentication device and can no longer complete the normal authentication path.

A document photo, a support call, or a face-matching result does not represent the entire process on its own. It is necessary to know what the system checked, how it checked it, based on which sources, and what permissions the result is allowed to grant.

**Identity proofing levels** are assurance levels regarding the outcome of identity proofing. This lesson uses the term **Identity Assurance Level — IAL** from **NIST SP 800-63A-4** as a reference framework, and applies it to account recovery design.

Learning objectives:

- Distinguish IAL from authentication assurance level and business authorization.
- Understand the meaning of IAL1, IAL2, and IAL3 in the correct standard revision.
- Identify the required steps before assigning an assurance level label.
- Evaluate the linkage between the proofed individual and the account requiring recovery.
- Grant scoped recovery permissions and protect collected data.

The data models and scenarios in this lesson are illustrative designs. They do not self-certify that a product achieves an IAL or replace full verification against the standard's requirements.

## 2. Three independent questions: identity, authentication, and authorization

### 2.1. Which question does IAL answer?

Identity proofing examines the relationship between the requester and the claimed identity. For example, is the person presenting the evidence truly bound to the identity described by that evidence?

It differs from checking whether that person currently controls a valid authenticator. It also differs from deciding whether that person is allowed to change a recovery email or administer an organization.

| Aspect | Primary question | Example outcome |
| --- | --- | --- |
| Identity proofing, IAL | At what level of assurance is the requester bound to the claimed identity? | A proofing record meeting the level under the applied profile |
| Authentication, AAL | How does the interacting party prove control over an authenticator? | An authentication event accepted by the verifier |
| Federation, FAL | How is federated identity information protected and conveyed to the relying party? | An assertion meeting the appropriate federation profile |
| Authorization | What action can the subject perform on which resource? | Permission to re-enroll MFA for the specific account |
| Risk assessment | What risk-increasing or risk-mitigating signals exist in the context? | A new device requires additional verification |

The three axes IAL, AAL, and FAL are separated in NIST's digital identity guidelines; they are not a single unified score. [NIST SP 800-63-4 — Digital Identity Risk Management](https://pages.nist.gov/800-63-4/sp800-63/dirm/)

### 2.2. No automatic inference between outcomes

The following inferences lack sufficient basis:

- “MFA was used, so the real-world identity has been proofed.”
- “IAL2 was achieved, so the current session definitely belongs to that person.”
- “The document is valid, so the email of any account with the same name can be changed.”
- “A new passkey was successfully registered, so the permission to register it has been proven.”
- “The risk score is low, so a mandatory proofing step can be skipped.”

In recovery, decisions must be combined according to their proper roles: proofing, account linkage, enrollment authorization, subsequent authentication, and session control.

## 3. Always specify the revision when referring to IAL

### 3.1. A common point of confusion between Revision 3 and Revision 4

In NIST SP 800-63A of Revision 3, IAL1 did not require linkage to a specific real-world identity. In **SP 800-63A-4**, “no identity proofing” is described separately; IAL1 now carries verification requirements. [NIST SP 800-63A, Revision 3 — Identity Assurance Levels](https://pages.nist.gov/800-63-3/sp800-63a.html#sec2), [NIST SP 800-63A-4 — Identity Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63a.html)

Therefore, the statement “IAL1 is merely self-asserted by the user” must not be used to describe IAL1 in Revision 4.

### 3.2. Consequences for legacy systems and data

If the database only stores:

~~~text
identity_level = IAL1
~~~

operations teams cannot tell what that label means. It could be a label from an older revision, an internal classification, or a valid conclusion under a new profile.

A result needs sufficient basis for interpretation:

~~~text
framework = NIST_SP_800_63A
framework_revision = 4
achieved_level = IAL1
proofing_profile = profile_reference
completed_at = timestamp
result_reference = assessment_reference
~~~

Do not upgrade all legacy IAL1 records to the new IAL1 using a string-replacement migration. If there is insufficient evidence about the process that was performed, the status must indicate missing information or require evaluation according to policy.

Similarly, a provider's labels such as “basic”, “advanced”, or “KYC tier 2” are not automatically equivalent to IAL2.

## 4. Overview of levels in SP 800-63A-4

| Level or status | General meaning | What must not be inferred |
| --- | --- | --- |
| No identity proofing performed | No proofing conclusion under an IAL | Does not mean the account cannot have MFA |
| IAL1 | Basis exists for the existence of the identity and a level of confidence in its linkage to the requester | No longer synonymous with purely self-asserted |
| IAL2 | Adds evidence, validation, and verification requirements to strengthen impersonation resistance | Does not mandate selfies in every implementation |
| IAL3 | Raises requirements, including on-site attended proofing by trained personnel and biometric collection | Not merely adding a video call to IAL2 |

Under SP 800-63A-4, IAL1 includes core attribute validation; IAL2 offers multiple verification paths, including non-biometric options; IAL3 requires on-site attended proofing. This is only a directional summary. To claim conformance to a level, the entire process and corresponding general requirements must be verified. [NIST SP 800-63A-4 — Identity Assurance Level Requirements](https://pages.nist.gov/800-63-4/sp800-63a/ial/)

This lesson does not turn this table into a checklist like “one document is IAL1, two documents is IAL2”. The number of uploaded files does not by itself demonstrate evidence quality or that the presenter truly owns the identity.

### 4.1. IAL1: a conditional proofing outcome

At this level, the system still needs to execute the steps of the selected profile. Merely sending an OTP to a new email or saving a user-entered full name is insufficient to self-assign a Revision 4 IAL1 label.

When used in recovery, the next question remains: which account does the proofed identity have a trustworthy linkage to? Successfully proofing the requester does not automatically answer that question.

### 4.2. IAL2: requires evaluating the specific execution path

Do not hard-code “IAL2 = document plus selfie”. A provider may support different paths, but the integrating system must know which profile was applied and what outcome was actually achieved.

If the service only returns “document passed” without a verification result or other mandatory steps, the application must not inferentially aggregate that into IAL2.

### 4.3. IAL3: cannot be replaced by a UI label

An “enhanced verification” button or a video call with a support agent is not enough to conclude IAL3 compliance.

The design team must control the process, personnel, environment, data, and the transition of the result to authorization. Higher cost or more manual steps do not automatically create a higher assurance level.

## 5. Steps that constitute a proofing outcome

### 5.1. Resolution, validation, and verification

| Step | Objective | Example questions |
| --- | --- | --- |
| Identity resolution | Distinguish an identity within the service population | Are there enough attributes to distinguish people with the same name? |
| Evidence validation | Assess whether evidence is authentic and valid under the process | Has data been altered, or is the issuing source trusted? |
| Attribute validation | Verify the accuracy of attributes | Do the attributes match an authoritative or trusted source? |
| Identity verification | Bind the participating individual to the identity in the evidence | Does the validated evidence actually belong to the person presenting it? |
| Enrollment and binding | Establish the record and bind authenticators according to existing permissions | Is the result being attached to the right record and right context? |

NIST separates checking evidence and attributes from verifying the linkage between the presenter and the identity. Evidence strength is categorized by defined properties, not by file extension or document name submitted by the client. [NIST SP 800-63A-4 — Identity Proofing Overview](https://pages.nist.gov/800-63-4/sp800-63a/proofing/)

### 5.2. Why a document photo is not enough

A photo can be:

- Taken of a genuine document belonging to someone else.
- An image obtained from a data breach.
- Edited or composited.
- Containing accurate attributes that are insufficient to distinguish two records.
- Submitted in a case for an account unrelated to that identity.

Accurate OCR text extraction only solves data extraction. It does not prove the document is genuine, the presenter is the right person, or recovery authorization is sufficient.

### 5.3. Evidence classification is not a user-selectable label

The terms FAIR, STRONG, and SUPERIOR in the standard represent groups of evidence requirements. Do not let the client select “SUPERIOR” and treat it as a verified attribute.

Also, do not count photos of the front and back of the same document as two independent pieces of evidence simply because they are two uploads.

The system must store the evaluation result from an authoritative process, along with enough information to explain the decision within permitted bounds.

## 6. Delivery method is not identical to assurance level

### 6.1. Dimensions to distinguish

A process can be described by:

- Remote or in-person.
- Attended or unattended by personnel.
- Using physical or digital evidence.
- With or without biometric comparison.
- How issuing sources and attributes are checked.
- How capture, transmission, and data processing are protected.

These dimensions describe how the process is carried out. Only when all corresponding conditions are met is there a basis to conclude an assurance level.

### 6.2. Human review does not automatically eliminate risk

Personnel can be deceived by forged evidence, stolen data, urgent narratives, or comparison mistakes. An attended process still requires appropriate guidance, permissions, data, and controls.

Conversely, an automated process is not automatically low-assurance simply because there is no video call. The profile and actual outcomes must be evaluated.

### 6.3. Biometrics is one component, not an overall conclusion

Face matching answers one specific question in the process. It does not by itself prove the image source is trusted, the input data was not swapped, or the account needing recovery belongs to that identity.

When using remote capture, injection attacks, presentation of fake photos or videos, data transfer between components, and handling of inconclusive results must be considered.

NIST's general requirements include protecting the proofing process, covering risks in remote data collection and processing. [NIST SP 800-63A-4 — General Requirements](https://pages.nist.gov/800-63-4/sp800-63a/ial-general/)

Do not force all users through an unsuitable method just to keep a “highest” label. Supported pathways are needed for cases where users cannot complete the primary method.

## 7. Choosing a level based on the consequences of the recovery decision

### 7.1. Identify what needs to be trusted

In account recovery, at least four questions should be separated:

~~~text
1. At what level has the requester's identity been proofed?
2. Does that identity have an acceptable linkage to the account in question?
3. What other recovery evidence is also being used?
4. What specific permissions can be granted after the decision?
~~~

Choosing a level simply because the system “already has a selfie API” starts from technology rather than the protection goal.

### 7.2. Illustrative product matrix

| Context | Problem to solve | Illustrative policy direction |
| --- | --- | --- |
| User still has a valid backup key | Can authenticate via an established path | Do not automatically require documents if an appropriate process suffices |
| Lost all MFA but has recovery evidence | Evaluate the defined recovery path | Do not make real-world proofing mandatory by default |
| Account has an identity bound under a clear profile | Data exists for re-comparison | Determine the level and steps to repeat per policy |
| Pseudonymous account without identity linkage | No basis to connect a document to the account | Do not grant permissions based solely on the name on a document |
| Administrative account with high impact | Must control admin privileges and organizational risk | Combine recovery, authorization, and appropriate approvals |
| Account with unauthorized information changes | Current profile data may have been altered | Inspect linkage sources and trusted history |

These rows do not assign a mandatory IAL to an account type. The organization must choose based on applicable requirements and risk analysis, and then fully implement the corresponding profile.

### 7.3. Required level and achieved level must be separate fields

For example:

~~~text
required_identity_level = IAL2
proofing_status = IN_PROGRESS
achieved_identity_level = null
~~~

Do not populate the achieved level with the required level when creating a case. Similarly, “provider supports IAL2” differs from “this specific case has completed an accepted IAL2 process”.

If evidence is missing, a verifier errors, or a record is awaiting review, the status must reflect that.

## 8. Linking the proofed person to an existing account

### 8.1. This is a separate security decision

Suppose the requester has proven they are Nguyen Van A. That does not indicate whether they are entitled to the account with username “nguyenvana”.

A system may have multiple people with the same name. Display name, contact email, or address fields in the account may also be self-asserted or altered by an attacker.

The linkage must come from validly established facts with provenance and sufficient distinctiveness for the context.

### 8.2. Linkage data may have changed

It is necessary to determine:

- Which attributes were proofed beforehand and under which profile.
- Which attributes are merely self-asserted data.
- What changes occurred during the suspected compromise window.
- Whether the new proofing result is being applied to the correct record.
- Whether there are conflicts, multiple records, or insufficient basis for comparison.

Do not automatically pick the first account with a matching name or date of birth. Also, do not expose all historical data so that a requester can learn how to answer correctly.

### 8.3. Unproofed accounts do not automatically have a document-based recovery path

A forum might only require a username and email at registration. Years later, a requester submits a genuine document and claims to be the account owner.

Even if proofing confirms a real-world identity, there is still no established linkage to the pseudonymous account. The product needs other recovery evidence or a process designed for that scenario.

This is a limitation of data and policy, not a bug that raising the requester's IAL can always fix.

## 9. Using proofing results in the recovery flow

### 9.1. A proofing result is an input, not an account-modification command

NIST describes repeating parts of proofing as one of the recovery methods, alongside other methods and their corresponding conditions. Not every recovery process requires collecting new documents. [NIST SP 800-63B-4 — Account Recovery](https://pages.nist.gov/800-63-4/sp800-63b/events/#account-recovery)

An illustrative flow:

~~~mermaid
flowchart TD
    A[Recovery request] --> B[Select policy and required level]
    B --> C[Collect and verify per profile]
    C --> D{Proofing conditions met?}
    D -->|No| E[Supplement, review, or terminate]
    D -->|Yes| F[Check linkage to account]
    F --> G{Sufficient recovery basis?}
    G -->|No| E
    G -->|Yes| H[Grant narrowly scoped permission for purpose]
    H --> I[Bind replacement authenticator]
    I --> J[Control sessions and complete]
~~~

There is no direct edge from “valid document photo” to “change all account information”.

### 9.2. Limiting permissions after the decision

A decision might only permit:

~~~text
purpose = REENROLL_MFA
account = A
recovery_case = R1
allowed_context = C1
expires_at = expiration per policy
single_use_for_enrollment = true
~~~

That grant does not authorize changing the recovery email, exporting data, creating API tokens, or transferring organization ownership.

If other permissions are needed, appropriate decisions and evidence are required. Do not use a global “identity_verified” flag to bypass all subsequent step-ups.

### 9.3. After proofing, authenticators and sessions still need handling

Binding a new authenticator requires the right granted permission and right context. The new authenticator must not self-legitimize its own enrollment permission.

After recovery, the scope for revoking sessions, refresh tokens, unauthorized credentials, and open recovery links must be determined. A high-level proofing record does not automatically invalidate an attacker's tokens.

When the user returns to the original action, the server must still check business permissions, target, current policy, and session state.

## 10. Storing results sufficient to explain assurance

### 10.1. Conceptual data model

~~~text
ProofingAssessment
    assessment_id
    recovery_case_id
    applicant_reference
    intended_account_reference
    framework
    framework_revision
    required_level
    achieved_level
    profile_id
    proofing_type
    status
    validation_result_references
    verification_result_reference
    account_linkage_decision_reference
    provider_reference
    policy_version
    completed_at
    invalidated_at
~~~

References are for controlled result traceability, not a requirement to copy all documents or biometric samples into application records.

The proofing timestamp must be distinguished from the user's most recent login timestamp. Evidence of identity in the past does not prove who holds the session today.

### 10.2. Do not let the client self-assert the achieved level

A request like the following is untrusted data only:

~~~json
{
  "case_id": "R1",
  "achieved_level": "IAL3",
  "document_checked": true
}
~~~

The backend must receive results from an authoritative component, verify authenticity, and bind them to the case, requester, and profile. Provider callbacks also need protection against replay, delayed results, and case swapping.

An unpredictable transaction ID does not replace signature verification or the integration's callback authentication mechanism.

### 10.3. Do not conflate missing results with failure

Statuses should distinguish:

~~~text
IN_PROGRESS
PASSED
NOT_MET
REVIEW_REQUIRED
DEPENDENCY_UNAVAILABLE
EXPIRED
INVALIDATED
~~~

A verifier timeout does not prove requester fraud. However, without mandatory results, recovery permission must remain ungranted.

Do not turn an outage into a reason to automatically downgrade the required level or skip verification.

## 11. Decision pseudocode

~~~text
evaluateRecoveryProofing(caller, caseId, assessmentReference):
    case = loadAuthorizedRecoveryCase(caller, caseId)
    requireCaseCurrentAndUsable(case)

    policy = resolveCurrentRecoveryPolicy(case)
    assessment = loadTrustedAssessment(assessmentReference)

    requireAssessmentBoundToCaseAndApplicant(assessment, case)
    requireAcceptedFrameworkRevisionAndProfile(assessment, policy)
    requireAssessmentCompletedSuccessfully(assessment)
    requireRequiredLevelMetUnderAcceptedProfile(assessment, policy)

    linkage = evaluateAccountLinkage(
        assessment, trustedAccountHistory(case.account)
    )
    requireLinkageAccepted(linkage)

    requireOtherRecoveryConditionsMet(case, policy)
    recheckSecurityStateAndCaseGeneration(case)

    atomicallyRecordDecisionAndIssueScopedRecoveryGrant(
        account = case.account,
        case = case,
        purpose = policy.allowedRecoveryPurpose,
        policyVersion = policy.version
    )
~~~

This is pseudocode illustrating responsibilities, not a complete production function.

Do not compare levels by lexicographical order of the strings “IAL1”, “IAL2”, “IAL3” while ignoring framework, revision, and profile. The acceptance relationship between outcomes must be defined by policy within a clearly understood requirement framework.

If policy, account linkage, or security state changes while waiting for a provider, re-evaluate before issuing an effective grant. A stale callback must not revive a canceled case.

## 12. Data protection and accessibility

### 12.1. Higher level is not a reason to collect everything

Proofing data can be sensitive and hard to replace if exposed. Clearly define:

- Which data is truly necessary for the profile and purpose.
- Which components are permitted to receive or view it.
- How long raw data, results, and audit records are retained.
- How deletion, access restriction, and incident handling work.
- What must be communicated to participants.

Do not put document photos or biometrics into logs, support tickets, or behavioral analytics by default.

For implementations required to retain a specific type of data under the applied profile, fulfill that requirement with proper safeguards; “minimization” does not mean dropping a mandatory step while still claiming the level.

### 12.2. Provide a pathway for users unable to complete

Users may lack a supported document type, suitable camera, stable connection, or ability to use a specific method.

The product must provide guidance and policy-permitted alternative paths. A support pathway must have basis and authority, rather than becoming an arbitrary requirement-bypass button.

Matching errors or missing data are insufficient to label a user as fraudulent. Record only the conclusion that the process actually supports.

### 12.3. Balancing protection and collection burden

Forcing high-level proofing for every password reset can increase costs, sensitive data exposure, and user drop-off without matching the risk being addressed.

Conversely, using a superficial check for every account-takeover decision can leave impersonation paths open.

The required level must derive from requirements and risk analysis. Experience and accessibility are improved within the set of options that still satisfy requirements.

## 13. Applied examples

### 13.1. Pseudonymous account and genuine document

An loses the email and TOTP for the account “blue-river”. An submits a genuine document bearing a legal name.

The proofing process may confirm An's identity, but if the account was never linked to this identity, the system lacks sufficient basis to grant account permissions solely because the document reaches a certain level.

Supported recovery evidence and other trustworthy relationships must be examined. Increasing photo quality or adding a selfie does not fabricate missing linkage history.

### 13.2. Proofed profile, but hijacked session

Binh previously completed an accepted proofing profile. Currently, an attacker holds the session and wants to add a passkey.

The account's “identity level” field describes a past identity result, not verification of the person sending the current request. Adding a passkey still requires current authorization and evidence.

### 13.3. Provider returns one successful step

The provider reports that Chi's document photo passed quality checks and OCR. The backend must not assign IAL2 if that is only a preprocessing result.

The application needs a clear result contract: overall assessment status, profile, case binding, and remaining missing conditions. An API name containing the word “verify” does not determine the assurance level.

### 13.4. Proofing requirements met, but insufficient for recovery

Dung meets the case's proofing requirements, but the account linkage has a conflict and the record still has a review condition.

The system keeps the case in an appropriate state and does not issue an enrollment grant prematurely. “Proofing passed” and “recovery approved” are two decisions with different meanings.

## 14. Verification scenarios during implementation

| Scenario | Expected outcome |
| --- | --- |
| Record only has IAL1 without revision | Do not interpret as a Revision 4 result |
| Client sends achieved_level | Do not trust as a proofing result |
| Provider only confirms OCR | Do not assign an IAL |
| Account has MFA but no proofing | Do not infer an identity level |
| Proofed account with suspected session hijack | Still verify current evidence and permissions |
| Two photos of the same document | Do not count as two independent pieces of evidence |
| Person with the same name requests recovery | Do not select account by name alone |
| Genuine document with no link to pseudonymous account | Do not grant account permissions |
| Process only has a video call | Do not call it IAL3 |
| Verification or validation missing | Do not conclude completion of required level |
| Callback belongs to another case | Reject based on context binding |
| Callback arrives after case expiration | Do not revive the case |
| Provider unavailable | Do not default to pass or downgrade level |
| Grant only for MFA re-enrollment | Do not use to export data or arbitrarily change email |
| Policy changes during proofing | Re-check before decision takes effect |
| Old sessions and tokens remain valid | Do not claim recovery removed all attacker access |
| Inspect logs and tickets | No sensitive proofing data beyond permitted scope |

This table serves as design criteria for the implementation team, not confirmation that any specific system has passed testing.

## 15. Key takeaways

- Always specify framework and revision when using IAL.
- IAL1 in SP 800-63A-4 includes proofing requirements; do not equate it with the old Revision 3 description.
- IAL, AAL, FAL, and authorization address different questions.
- Assurance level belongs to the entire accepted process, not a single document photo or match score.
- Proofing results must be connected to the right account with appropriate basis.
- Recovery permissions must be purpose-bound, time-limited, and server-verified.
- Data collection and user support must align with protection goals and applicable requirements.
