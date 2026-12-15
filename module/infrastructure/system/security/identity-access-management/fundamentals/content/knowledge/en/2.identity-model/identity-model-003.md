# Verified identity

## Lesson objectives

In an identity and access management (IAM) system, users can declare their name, email, phone number, or the organization they belong to. The system must distinguish **declared information** from **information verified through a defined process**. This distinction affects sign-in, account recovery, identity linking, account provisioning, and access decisions.

This lesson helps you:

- Understand verified identity within the scope of an identity model.
- Distinguish identity proofing, attribute verification, authentication, and authorization.
- Describe a verification result by subject, attribute, evidence, verification source, and timestamp.
- Design a verification lifecycle without vaguely labeling an entire account as "verified."
- Recognize risks when relying on verified emails, data from identity providers, or stale evidence.

## 1. What does verified identity mean?

**A verified identity is an identity for which one or more claims about it have been verified according to a specific process and scope.** The value of the result depends on what was verified, how it was verified, who performed the verification, and the conditions under which that result is used.

Across different products, a "verified" label can carry different meanings. Therefore, it should not be treated as a status carrying the same assurance across all systems.

For example:

- An application checked that the user can receive a code at an email address.
- An enterprise reconciled the account against an HR record from an authoritative source.
- A workflow checked evidence to link the registrant to a real-world identity.
- A service verified that a workload can use the private key corresponding to an issued identity.

These outcomes are not equivalent. Verifying an email does not prove a legal name. Having an HR record does not automatically prove the person sending a request is that employee. Proving ability to use a key does not automatically prove all attributes of the organization owning the key.

A more useful phrasing than "the user is verified" is:

> Which claim did the system verify, about which subject, by which method, at what time, and for what purpose is it permitted to rely on that result?

### 1.1. A claim is the unit to understand clearly

A **claim** is an assertion about a subject, such as:

```text
identity-42 has contact email lan@example.invalid
identity-42 is an active employee of organization-a
workload-17 belongs to the invoice-processing application in production
```

Each claim has its own source and trust level. A display name entered by the user, an email that completed a challenge, and an employee status fetched from the HR system should not be treated as data with identical assurance.

Verified identity does not mean every claim on the profile has been verified. Nor does it mean the system knows every fact about the human or workload behind the account.

### 1.2. Verification always has limits

A verification result typically supports only a narrow conclusion:

```text
Completed a challenge sent to email X at time T.
```

It does not automatically support broader conclusions such as:

```text
This person's legal name matches the profile.
Email X has only a single user.
This person will always control email X.
This person has authority to administer the organization using X's domain.
```

Keeping evidence within its proper bounds is an essential requirement when incorporating verification results into IAM policies.

## 2. Distinguishing closely related concepts

| Concept | Primary question | Example | What cannot yet be inferred |
| --- | --- | --- | --- |
| Identity claim | Who does the subject say they are, and what attributes do they have? | Registrant enters email and full name | That those values are true |
| Attribute verification | Is there a basis to trust this specific attribute? | Completing a challenge sent via email | That real-world identity has been verified |
| Identity verification, often called identity proofing | Is there sufficient evidence linking the registrant to the claimed identity? | Process of checking evidence and binding it to the registrant | That all future sign-in sessions are secure |
| Authentication | Does the accessing party prove a relationship with the registered identity or credentials? | Signing in with a passkey, password, or suitable mechanism | That the person has all permissions in the system |
| Identity federation | Which claims can the application accept from an identity provider? | Signing in via an enterprise identity provider | That all attributes sent by that party are suitable for authorization |
| Authorization | Which actions may the subject perform on which resources? | Allowing reading records belonging to an assigned project | That real-world identity has been verified |

### 2.1. MFA does not mean real-world identity proofing

MFA increases the assurance of the authentication process according to the factors and mechanisms used. However, an account created under a fake name can still sign in with multiple factors.

Conversely, a person who has gone through an identity proofing process can still lose control of their credentials. Evidence at registration does not replace protecting sign-in, sessions, and account recovery.

Therefore, it is necessary to describe separately:

- Confidence that the identity is bound to the right subject.
- Confidence in the current authentication event or session.
- Confidence in the source and transmission of assertions across systems.

These dimensions are related, yet do not replace one another.

### 2.2. A valid signature does not turn every content into truth

A signature or message-protection mechanism can help identify the issuer and detect tampering when verified properly within a configured trust relationship.

If the issuer lets users enter their full name without checking it, a properly signed token can still carry a self-declared full name. The relying party needs to know the meaning of the claim and the process the issuer actually applied.

In other words, you must distinguish **the message genuinely came from a trusted source** from **that source verified the assertion to the required level**.

## 3. Separating subject, login identifier, and verified attributes

In an identity model, a subject can have multiple sign-in methods and multiple contact attributes. One email should not be used as a proxy for all of these concepts.

Illustrative example:

```text
Internal subject: identity-42
├── Internal account: account-81
├── Link to identity provider: issuer-a + subject-963
├── Current email: lan@example.invalid
│   └── Verification result: verification-107
└── Membership: organization-a
    └── Authoritative source: organization-a's HR system
```

In this diagram:

- `identity-42` is the internal identifier to attach the subject's relationships.
- Email is a mutable attribute.
- The link to an identity provider is a separate login relationship.
- Organization membership is an assertion with its own lifecycle.
- The verification result must be bound to the exact attribute and value that were verified.

If the email changes, a new person should not be created merely because the email string changed. Nor may the old email's verification result be carried over unchanged to the new value.

### 3.1. One person can have multiple accounts

One person can use an employee account, a privileged admin account, and a test account. Verifying the relationship of one account does not automatically prove the relationships of the other accounts.

Conversely, two accounts having the same display name is not sufficient grounds to conclude they belong to the same person. Any decision to merge or link accounts requires an appropriate process and evidence.

### 3.2. Tenant membership is a separate relationship

In a multi-tenant application, verifying that a user controls an email does not by itself prove that person is permitted to join a specific tenant.

An email domain can serve as an input signal for an administrator-configured workflow, yet does not automatically grant admin privileges or membership. There must be an appropriate confirming source, such as a valid invitation, an HR system, or a tenant-approved federation configuration.

## 4. Common types of verification and scope of assurance

### 4.1. Email address or phone number verification

A challenge sent via email or phone can support the conclusion that the party completing the challenge has the ability to receive or use that channel at the time of the check, within the limitations of the mechanism used.

This result does not guarantee that the channel has only one user. Mailboxes can be shared or forwarded. Phone numbers can be reassigned. Channels can also be hijacked after verification.

Therefore, `emailVerified = true` must be understood as a result with a specific scope, bound to that exact email address. It should not be interpreted as "all information about the subject is trustworthy" or "this email can be used for every sensitive operation."

### 4.2. Real-world identity proofing

An identity proofing workflow may examine:

- Is the evidence appropriate and does it show signs of validity?
- Is the information in the evidence consistent with accepted sources?
- Is there sufficient basis to link the person participating in the workflow to the identity in the evidence?

Merely receiving a photo of a document does not by itself prove the above questions have been adequately answered. A capture may be inaccurate, no longer valid, or belong to someone else.

The level of evidence and process must match the intended use. A forum may only need an account and a contact channel; a sensitive access workflow may need stricter verification. There is no universal requirement that every IAM system collect personal identity documents.

### 4.3. Verifying organizational affiliation

The assertion "is an active employee" can rely on the enterprise's authoritative source. That relationship differs from a user merely having an email with the company's domain.

It must be clearly defined:

- Which source is authorized to confirm membership?
- Which organization or tenant does the assertion apply to?
- What is the update latency upon role transfer or offboarding?
- How does losing membership affect account provisioning and permissions?

A confirmation that was true at onboarding cannot replace managing current employment status.

### 4.4. Workload identity verification

For workloads, the subject can be a service, process, or automated job. Proving the ability to use the corresponding key can authenticate the relationship with the issued credentials.

To further trust that the workload belongs to the right application, environment, or infrastructure account, the system also needs a trusted provisioning mechanism and attribute source. A service name self-submitted by the workload is not sufficient evidence.

Even when a workload identity has been verified, its permissions must still be restricted by responsibility. A properly identified service is not thereby permitted to read every secret or access every tenant's data.

## 5. Modeling a verification result

An account-level `verified` flag easily loses essential context. Instead, verification results can be stored as objects with clear scope.

The example below is an illustrative application data model, not a mandatory standard schema:

```json
{
  "verificationId": "verification-107",
  "subjectId": "identity-42",
  "claimName": "email",
  "verifiedValue": "lan@example.invalid",
  "attributeVersion": 3,
  "status": "VERIFIED",
  "verifierId": "local-email-verification-service",
  "method": "email-challenge",
  "verifiedAt": "2026-11-01T08:30:00Z",
  "validUntil": null,
  "evidenceRef": "verification-event-8801"
}
```

| Field | Meaning |
| --- | --- |
| `subjectId` | Subject to which the result is attached |
| `claimName` and `verifiedValue` | Exact attribute and value that were verified |
| `attributeVersion` | Attribute version to detect results that no longer match current data |
| `status` | Status of the result under the application-defined lifecycle |
| `verifierId` | Component or organization that performed verification |
| `method` | Method used, with documented semantics |
| `verifiedAt` | Timestamp when verification completed |
| `validUntil` | Expiration time if mandated by policy |
| `evidenceRef` | Reference to separately managed trail or evidence |

`validUntil = null` in the example simply means no static expiration was set in this field. It does not mean the result is guaranteed to remain suitable forever. Value changes, revocation, or policy changes can still render the result unacceptable.

### 5.1. Separating evidence, result, and usage decision

These three components have distinct responsibilities:

1. **Evidence or trail**: what was checked and how the process unfolded.
2. **Verification result**: which assertion was accepted, about whom, and by which method.
3. **Usage decision**: whether that result is sufficient for the current operation.

A result may be sufficient to send routine notifications yet insufficient to link two accounts or recover administrative privileges. Usage policies should not be hidden inside a shared flag.

### 5.2. Recording assurance levels by explicit criteria

If the system uses labels such as `basic` or `enhanced`, it must document the concrete workflow and conditions for each label. Do not assume provider A's "level 2" is equivalent to provider B's "level 2."

The application must know which source is accepted for which claim types and requirements. Mapping assurance levels is part of trust policy, not simply comparing two matching strings.

## 6. Illustrative workflow: verifying and changing email

Suppose account `account-81` already has a verified email A. The user wants to change to email B.

The goal of the workflow is to prove the ability to receive challenges at **B**, bind the result accurately to the **subject changing the email**, and avoid corrupting A's status while B is still pending verification.

### 6.1. Separating current email and pending email

A state representation could be:

```text
subjectId: identity-42
activeEmail: lan-old@example.invalid
activeEmailVerification: verification-107
pendingEmail: lan-new@example.invalid
pendingEmailVersion: 4
pendingVerification: challenge-209
```

Do not overwrite A with B while keeping the `emailVerified = true` flag. That approach attaches A's result to the unverified value B.

Depending on the product, A may temporarily remain the active contact channel until the transition completes. Policy must clearly define when A stops being used and B begins being used for sign-in, notifications, or recovery.

### 6.2. Main steps

```mermaid
sequenceDiagram
    participant U as User
    participant A as Account Service
    participant M as New Email Channel
    participant V as Verification State Store
    U->>A: Request email change to B
    A->>A: Check session and change preconditions
    A->>V: Create challenge bound to subject, B, and version
    A->>M: Send time-limited challenge
    U->>A: Complete challenge
    A->>V: Verify proof, expiration, and usage status
    A->>A: Match B against current email change request
    A->>V: Consume challenge and record result consistently
    A-->>U: Notify transition outcome
```

In this workflow:

- The user does not set verification status themselves via payload.
- The challenge is bound to the exact subject, target value, purpose, and change version.
- Challenges have an expiration; incorrect attempts or resends must be controlled.
- Secret proof must be protected; for server-issued random tokens, an appropriate hash can be stored for comparison instead of storing the raw token.
- Marking as consumed and transitioning state must prevent replay or race conditions.

Whether re-authentication or step-up authentication is required before changing a critical channel depends on risk policy. Completing a challenge at B only proves ability to use B under that method; it does not by itself prove the requester has authority to modify the target account.

### 6.3. Pseudocode for the confirmation step

The following describes verification responsibilities, not complete source code or a requirement to use a specific technology:

```text
function confirmPendingEmail(presentedChallengeId, presentedProof):
    begin transaction:
        challenge = loadChallengeForConsistentUpdate(presentedChallengeId)

        require challenge exists
        require challenge.purpose == CHANGE_EMAIL
        require challenge.status == PENDING
        require challenge has not expired
        require challenge is not blocked by attempt policy
        require proofMatches(challenge, presentedProof)

        subject = loadSubjectForConsistentUpdate(challenge.subjectId)
        require subject is eligible for this change
        require subject.pendingEmail == challenge.targetValue
        require subject.pendingEmailVersion == challenge.attributeVersion

        enforceAccountPolicyForEmailChange(subject, challenge)
        enforceAddressConflictPolicy(subject, challenge.targetValue)

        result = createVerificationResult(
            subjectId = subject.id,
            claimName = "email",
            verifiedValue = challenge.targetValue,
            attributeVersion = challenge.attributeVersion
        )

        activateNewEmailAndBindResult(subject, result)
        markChallengeConsumed(challenge)
        recordVerificationOutcomeReliably()
    commit transaction
```

The `require` conditions only allow proceeding when checks succeed. Failure paths must neither change the email nor create a successful verification result; failed attempt counts must be recorded via an appropriate consistent mechanism.

The pseudocode omits challenge resend details, rate limiting, and error UI. Those responsibilities still need to be designed during implementation.

### 6.4. Why bind a version?

Suppose the user requests changing A to B, then changes their mind and requests A to C. The old confirmation link for B can still be opened later.

If the system only checks that the token is "valid" and marks the current email as verified, B's result could be mistakenly applied to C. Matching both value and version prevents that. Resend or address-change policies must also specify which old challenges are invalidated.

### 6.5. Challenge expiration differs from result expiration

A challenge has an expiration to limit the window for using pending proof. After completion, the verification result has its own lifecycle.

Do not use a single `expiresAt` field without distinguishing whether it is the expiration of the confirmation code, the verification result, or the login session. These three lifetimes serve three different purposes.

## 7. When accepting results from an identity provider

An application may receive claims from an identity provider via SSO or identity federation mechanisms. There are two layers of checks here:

1. Is the message properly accepted according to the protocol and trust relationship?
2. Do the claims inside the message have semantics and an assurance level suitable for the intended use?

### 7.1. Verify the message before using claims

Decoding a token to read JSON is not verifying the token. The receiving component must perform the protocol's verification procedure, typically using a suitable library and proper configuration.

Depending on the message type and flow, relevant checks may include issuer, intended audience, expiration, cryptographic protection, and binding to the initial login request. A valid signature from an issuer not trusted by the application is still not enough to accept the identity.

Do not take a field self-submitted by the client in JSON and treat it as a claim confirmed by the identity provider.

### 7.2. Understanding `email_verified` correctly

In OpenID Connect, you may encounter the `email_verified` claim. A value of `true` indicates that the identity provider asserts it performed an email-control verification step according to that claim's semantics.

When using this claim, the application still needs to know:

- Is the claim inside a properly verified message?
- Is the identity provider trusted for this type of assertion?
- Which email accompanies the result and does it match current data?
- Does the purpose being processed require stronger assurance than email verification?

Absence of the claim is not proof of verification. Nor does `email_verified = true` prove the user is a tenant administrator, an active employee, or holds the legal name on the profile.

This claim does not mean the entire identity underwent identity proofing. Nor does it automatically provide the email verification timestamp unless the message includes corresponding information under an agreed mechanism.

### 7.3. Using the issuer's identifier in the right scope

Applications typically map federated identities based on the issuer and the subject identifier provided by that issuer, rather than using email as the root key.

In the OIDC context, the `iss` and `sub` pair plays a key role in this mapping. However, subject identifiers may be scoped per application or group of applications depending on configuration. Do not assume one person always has the same `sub` across all clients.

Issuer boundaries and trust relationships must be preserved when mapping. Identical `sub` strings from two different issuers do not prove they are the same subject.

### 7.4. Do not automatically link accounts just because emails match

Suppose an internal account has email `lan@example.invalid`. Another issuer sends an identity with the same email. Matching email strings, even with a verified flag, does not by itself answer:

- Who has authority to assert the relationship with the internal account?
- Do both results share the same meaning, freshness, and trusted source?
- Could the email have been reassigned or shared?
- Which account's data or permissions would linking expose?

Account linking requires a dedicated policy, such as proving control over the involved accounts or a controlled migration process. Email comparison should not automatically decide identity and permission merges.

## 8. Lifecycle of a verification result

Verification is a process that can change state. A local model might use:

| Status | Illustrative meaning |
| --- | --- |
| `PENDING` | Awaiting completion of the workflow |
| `VERIFIED` | Workflow completed and result accepted within the recorded scope |
| `FAILED` | An attempt failed to meet conditions |
| `EXPIRED` | Challenge or result expired per the corresponding object type and policy |
| `REVOKED` | Result was revoked or is no longer accepted |
| `SUPERSEDED` | Result was replaced by a newer version |

These names are illustrative design choices. It is not mandatory to share one status table for both challenges and results; they should usually be separated to avoid ambiguity.

### 8.1. Events that require re-evaluating a result

- The attribute value changes, such as changing an email.
- An authoritative source changes organizational membership.
- There are signs the account or contact channel was compromised.
- The verification source is no longer trusted for that claim type.
- The result is too stale for the requirements of the current operation.
- A prior workflow is discovered to have bound evidence to the wrong subject.

Not every event invalidates every claim. Changing an email does not invalidate a verified date of birth; leaving a job does not invalidate a name verification result. Updates must target the exact affected scope.

### 8.2. Retain history without treating history as current state

An old result may need to be retained for auditing. However, "was once verified" differs from "currently has an accepted result for this decision."

A good model allows distinguishing:

```text
Verified email A in the past.
Current email is B.
No accepted result exists for B yet.
```

If only a user-level `verifiedAt` field is used without binding to a value, the system easily misinterprets A's history as evidence for B.

### 8.3. Sessions and tokens can carry stale state

If sessions or tokens contain verified claims, updating the database does not automatically fix every existing copy.

Appropriate update or invalidation mechanisms must be defined: session lifetime, token lifetime, server-side status checks, or revocation mechanisms supported by the architecture. For sensitive decisions, you must know whether the application is using current data or a prior snapshot.

How a revoked result affects sessions, recovery channels, or permissions must be clearly defined. Do not assume all components synchronize instantaneously.

## 9. Using verified identity in access decisions

A verification result is a policy input, not a blanket access pass.

For example, an internal portal access rule might simultaneously require:

```text
Subject is authenticated as required for the operation.
Organizational membership is active, from an accepted source.
Subject has permission to perform action in the corresponding tenant.
Resource is within the scope granted to the subject.
Other session and context conditions are satisfied.
```

A verified email does not replace these conditions. RBAC can supply permissions via roles; ABAC can additionally examine claims and attributes. Whichever mechanism is used, the exact meaning and freshness of inputs must be preserved.

### 9.1. Insufficient evidence differs from failed verification

The system should distinguish:

- No verification result yet.
- Result expired or no longer matches the attribute.
- Result from a source not accepted for this purpose.
- Current workflow failed.
- Unable to retrieve data due to infrastructure error.

These situations may require different messages and handling. However, if an operation requires an accepted verification result, failing to determine that condition must not default to allowing access.

### 9.2. Confirmation authority must be controlled separately

If there is a manual verification workflow, approving a result is also a protected operation. It must be known who can view evidence, who can approve, which claim types they can approve, and within what scope.

Not every support agent should be granted the ability to directly edit `verified = true`. An administrative UI must still enforce server-side authorization checks, change reasons, and an appropriate audit trail.

## 10. Common design mistakes

| Mistake | Consequence | Handling principle |
| --- | --- | --- |
| Client sends `verified: true` and server saves it directly | Callers fabricate verification results | Only authorized components create or transition verification state |
| Changing email while keeping the verified flag | Result bound to the wrong value | Bind result to a specific value and version |
| Challenge not bound to subject or purpose | Using proof for another account or operation | Bind subject, value, purpose, and expiration |
| Verification token reused | Single proof triggers multiple unintended effects | Consume once with concurrency control |
| Trusting any token with a valid signature | Accepting inappropriate issuer or audience | Validate fully per protocol and trust configuration |
| Merging accounts on matching email | Wrongly merging identities, data, and permissions | Use an account-linking workflow with appropriate evidence |
| Granting broad permissions once verified | Privilege escalation beyond intended purpose | Still check action, resource, tenant, and permission conditions |
| Not updating when an employee leaves | Permissions based on a terminated relationship | Manage claim lifecycle and dependent permissions |
| Treating all verification results equally | Accepting weak evidence for strong requirements | Define policies by claim, source, method, and freshness |

### 10.1. Account recovery can undermine all assurances

An account thoroughly verified at registration can still be taken over if the recovery workflow relies only on public information or an old channel that is no longer trustworthy.

The continuous lifecycle must be considered: registration, verification, binding credentials, sign-in, changing contact channels, and recovery. A weaker alternative path can allow someone else to take over the account without going through the initial process.

When support staff change channels or identity links, that workflow also requires evidence and authority commensurate with its impact.

### 10.2. Error messages and logs also need scoping

Overly detailed messages can disclose whether an email has an account or a person's verification status. The level of detail returned must fit the recipient and data-protection policies.

Internal logs may need reason codes for investigation, yet should not record verification codes, secret tokens, or full sensitive evidence. Verification results can contain personal data, so read permissions for these logs and records must also be controlled.

## 11. Protecting data during verification

Collecting more data does not automatically make a verification result more trustworthy. The system needs to know which check each piece of data serves and whether it truly needs to be retained.

Design decisions should cover:

- Collect only evidence suited to the purpose and required assurance level.
- Separate operationally used results from separately stored sensitive evidence.
- Restrict who can view, process, or modify evidence and results.
- Define retention periods and handling when the business need ends.
- Maintain trails for sensitive view, approval, or revocation operations.
- Provide a fallback path when normal methods cannot be completed, with clear criteria and controls.

Having an `evidenceRef` does not mean every service is allowed to retrieve the original evidence. Business services may only need the appropriate result, while documents or detailed data reside within a narrower access scope.

## 12. Comprehensive example

Lan creates an account on an enterprise collaboration portal. Consider the following steps:

| Step | What the system learns | What is not automatically inferred |
| --- | --- | --- |
| Lan enters full name and email | Has registrant-declared data | That full name or email has been verified |
| Lan completes email challenge | Has result regarding ability to use that email under the workflow | That Lan is an employee of the enterprise |
| HR source confirms Lan is active | Has assertion about relationship with the organization | That Lan may view all projects |
| Lan signs in with an MFA mechanism | Has additional assurance for the authentication event under the mechanism used | That every claim on the profile has been verified |
| Admin assigns role for project P | Has permissions within the assigned scope | That permissions automatically extend to project Q |
| Lan changes to a new email | Has an attribute change request | That the old email's result automatically applies to the new email |
| Lan leaves the company | HR relationship must be updated from the authoritative source | That sessions and permissions across all systems were revoked instantaneously |

The example shows that verification results, authentication status, organizational relationships, and access permissions must work together. Each component has its own source, timestamp, and lifecycle.

## 13. Self-check questions

### Question 1: Does a verified email prove a real name?

**Answer:** No. It supports a conclusion about the email under the method used. To trust that a full name has been verified, an appropriate result and process for that claim are required.

### Question 2: Does a properly signed token make `verified = true` trustworthy?

**Answer:** Not enough on its own. You must validate the message per protocol, check whether the source is trusted, what the `verified` claim means, and whether the verification process satisfies the purpose being handled.

### Question 3: Should two accounts with the same verified email be automatically merged?

**Answer:** You should not decide based solely on that match. Linking, asserting source, identity scope, and permissions for the involved accounts must be controlled. Emails can be shared, change owners, or be reassigned.

### Question 4: Is a verification from last year still usable?

**Answer:** It depends on the claim, changes that occurred, and freshness policy. You need to know whether the result still matches the current value, has not been revoked, and whether the current operation accepts that method and timestamp.

### Question 5: Can a workload that proved its private key read all secrets?

**Answer:** No. Proving the relationship with credentials helps identify the workload. Secret-reading permissions must still be restricted by workload identity, resource scope, and responsibilities.

## Conclusion

Verified identity must be understood through specific verified claims. A useful result must accurately bind subject, attribute, value, source, method, and timestamp, while having a lifecycle when data or trust relationships change.

By keeping these boundaries clear, a system can use verification results as inputs for sign-in, identity linking, account provisioning, and access policy. Authenticating the current session and checking resource permissions remain separate responsibilities to be enforced throughout the entire IAM lifecycle.
