# Identity Assurance Level

## 1. What Question Does IAL Answer?

Identity Assurance Level (IAL) is the assurance level of the identity proofing process: how much basis an organization has to trust that an applicant is actually the individual behind the claimed identity. In IAM, an account may have a name, email, and phone number, yet those attributes do not by themselves prove the real-world identity of the person using it.

For example, someone creates an account under the name "Nguyen Minh An" and turns on MFA. MFA protects sign-in to the created account; it does not prove that the registrant is actually Nguyen Minh An. If the initial process binds the account to the wrong person, subsequent sign-ins may strongly authenticate the impersonator.

IAL focuses on human identities. When managing service accounts or workload identities, teams must evaluate issuance provenance, ownership, and workload binding; do not assign a human IAL directly to a process merely because the process uses a certificate.

This lesson uses NIST SP 800-63 Revision 4 as its reference baseline. The CSP, IdP, and RP roles are distinguished in [NIST's Digital Identity Model](https://pages.nist.gov/800-63-4/sp800-63/model/).

## 2. Distinguishing IAL, AAL, FAL, and Authorization

The three assurance dimensions address different problems:

| Concept | What Requires a Basis of Trust | Example Design Question |
| --- | --- | --- |
| IAL — Identity Assurance Level | Claimed identity and its binding to the applicant | Has this account been bound to the right individual? |
| AAL — Authentication Assurance Level | Control over the authenticator bound to the account | How did the person signing in prove control over the authenticator? |
| FAL — Federation Assurance Level | Transmission of authentication information and attributes across identity federation | Did the application receive the right assertion intended for it and for the right subject? |

Authorization answers yet another question: is the subject permitted to perform the action on a specific resource? Someone whose identity has been proofed must still satisfy RBAC, ABAC, tenant, data scope, and approval rules.

In a contractor portal example, an account with a passing proofing record whose contract has expired must still be denied access. Conversely, an MFA sign-in session is not qualified to perform workflows requiring a proofed identity if that proofing record is missing.

NIST allows assurance dimensions to be selected based on service needs; they are not a single number that must be equal across all dimensions. Risk-based selection for each function and user population is covered in [Digital Identity Risk Management](https://pages.nist.gov/800-63-4/sp800-63/dirm/).

## 3. The Proofing Chain: Resolution, Validation, Verification

A proofing process must distinguish three tasks:

1. **Identity resolution:** collecting sufficient evidence and attributes to distinguish an individual within the population the service serves.
2. **Identity validation:** checking whether the evidence is authentic, accurate, and valid, and whether attributes match an authoritative or trusted source.
3. **Identity verification:** establishing that the person undergoing the process is the individual associated with that evidence.

After successful proofing, enrollment establishes the subscriber record and binds authenticators to the account. This process is described in [Identity Proofing Overview](https://pages.nist.gov/800-63-4/sp800-63a/proofing/).

This can be understood through a hypothetical contractor profile:

- Two people with the same full name must be distinguished using appropriate attributes; finding a matching name string is insufficient to pick the right profile.
- A genuine document belonging to someone else can pass document authenticity checks. The step binding the presenter to the document can still fail.
- A readable photo does not prove that the document remains valid or that its data can be checked against a trusted source.
- If the account is bound to the wrong record after proofing, strong results in earlier steps cannot rescue the mis-provisioning.

Therefore, when reviewing a design, ask both "is the evidence trustworthy?" and "does this evidence belong to the person registering?" These two questions cannot substitute for one another.

## 4. The Three IAL Levels in Revision 4

| Level | General Characteristics |
| --- | --- |
| IAL1 | Performs identity proofing, validates core attributes, and binds the applicant to the identity. |
| IAL2 | Strengthens evidence, validation, and verification requirements; can be deployed remotely or on-site, with options using or not using automated biometric matching. |
| IAL3 | Conducted on-site and attended by a proofing agent; adds requirements for collecting, retaining, and comparing biometric information. |

The table is directional; implementations must be checked against all requirements of the target level. At IAL3, the agent may participate via a kiosk or CSP-controlled device under defined conditions; an arbitrary video call is not sufficient. See [NIST SP 800-63A-4 IAL Requirements](https://pages.nist.gov/800-63-4/sp800-63a/ial/).

### Common Pitfall: IAL1 Changed Across Revisions

In Revision 3, IAL1 allowed self-asserted attributes without validation or verification. This was stated in [NIST SP 800-63A, Section 4.3](https://pages.nist.gov/800-63-3/sp800-63a.html#sec4).

Revision 4 brings IAL1 into the scope of proofing with concrete requirements. Consequently, when reading older documentation or integrating a vendor, you must ask which standard revision applies. The label "IAL1" standing alone is insufficient to interpret a process.

A service that only needs a pseudonym and does not need to know real-world identity may require no identity proofing. Internal designs can represent this as `NOT_PROOFED` or `NOT_REQUIRED`, without treating those labels as an IAL level defined by NIST.

### Evidence Quality Is Not Just Quantity

A collection of multiple photos that are never checked against a source can still be untrustworthy. When choosing an approach, evaluate acceptable evidence types, issuing sources, validation methods, and presenter-binding mechanisms.

The design implication is not to use an internal rule like "two documents equal IAL2." A workflow must be evaluated against the full set of applicable conditions rather than inferring assurance from the number of fields filled or files uploaded.

## 5. Deriving IAL Requirements from Business Needs

First, determine whether the service genuinely needs real-world identity. If so, describe the harm when an impersonator registers successfully. You must consider impacts on users, the organization, and non-users affected even without directly using the service.

The design example below is an illustrative scenario, not a mandatory level-assignment table for every system:

| Function in Contractor Portal | Risk to Analyze | Design Direction |
| --- | --- | --- |
| Viewing public documentation | Minimal reliance on real identity | May not require proofing if no other needs apply |
| Submitting an account application | Receiving applications from impersonators | Treat only as a pending application; do not grant sensitive permissions yet |
| Viewing private contract records | Information disclosure to unauthorized parties | Set separate proofing, authentication, and authorization requirements |
| Requesting payment detail changes | Fraud and misdirected funds | Combine a sufficiently trusted identity profile, appropriate authentication, and business approval |

Within a single application, different user groups may require different assurance levels. Choosing a higher level also requires weighing the sensitive data collected, completion time, and the likelihood of falsely rejecting legitimate users. This is a trade-off that should be documented, not merely picking the maximum level and applying it everywhere.

## 6. Example: Binding Proofing Results to an IAM Account

Suppose an enterprise has a policy requiring a Revision 4 proofing record of at least IAL2 before a contractor can view contracts. An illustrative workflow:

1. Create a registration record with a stable internal identifier; the new account only has permission to complete registration.
2. The proofing service processes according to an evaluated policy and returns the result over an authenticated backend channel.
3. The backend verifies the source, reconciles the transaction ID, and binds the result to the right account.
4. Record the proofing result; do not accept an `ial` value from a form or browser-supplied parameter.
5. A separate process checks the contract, sponsoring unit, and resource permissions.
6. Upon access, the application simultaneously evaluates the identity record, authentication session quality, and current permissions.

The record below is an illustrative internal schema, not a standard OIDC claim set or a format mandated by NIST:

```json
{
  "subjectId": "contractor-7c92",
  "identityAssurance": {
    "framework": "NIST-SP-800-63-4",
    "ial": 2,
    "state": "VERIFIED",
    "providerId": "approved-csp-a",
    "policyId": "contractor-proofing-v3",
    "assessmentRef": "proofing-result-89ab",
    "proofedAt": "2026-11-20T08:15:00Z",
    "reviewAfter": "2027-11-20T08:15:00Z"
  }
}
```

In this example:

- `framework` identifies how to interpret the level; do not blindly compare labels from different revisions or standards.
- `providerId` and `assessmentRef` enable tracing the result back to its source.
- `policyId` indicates the procedure applied, useful when a vendor changes methods.
- `state` is the business state of the record, independent of the recorded level.
- `reviewAfter` is a review date per the enterprise policy in the example; it does not mean every IAL has a standard one-year expiration.

Do not stuff document images, national ID numbers, or biometric templates into access tokens just to prove proofing occurred. Applications typically only need the outcome, trusted source, and a controlled reference to the underlying record.

## 7. Applying IAL in Access Decisions

A contract-read policy can be expressed in pseudocode:

```text
evaluateContractRead(account, session, contract):
    if account.state != ACTIVE:
        return DENY_ACCOUNT_INACTIVE

    assurance = trustedAssuranceStore.lookup(account.subjectId)

    if assurance is missing:
        return REQUIRE_IDENTITY_PROOFING

    if assurance.framework != policy.acceptedFramework:
        return REQUIRE_ASSURANCE_REVIEW

    if assurance.providerId not in policy.approvedProviders:
        return DENY_UNTRUSTED_PROOFING_SOURCE

    if assurance.state != VERIFIED:
        return REQUIRE_ASSURANCE_REVIEW

    if assurance.ial < policy.minimumIal:
        return REQUIRE_HIGHER_IDENTITY_PROOFING

    if policy.requiresReview(assurance, account):
        return REQUIRE_ASSURANCE_REVIEW

    if not authenticationPolicy.accepts(session):
        return REQUIRE_STRONGER_AUTHENTICATION

    if not authorizationPolicy.canRead(account, contract):
        return DENY_INSUFFICIENT_PERMISSION

    return PERMIT
```

The result store in the example only ingests data after verifying the source and subject binding. The pseudocode omits protocol, storage, and concurrency details; it illustrates IAL's placement in the decision, not a production library.

The two outcomes `REQUIRE_HIGHER_IDENTITY_PROOFING` and `REQUIRE_STRONGER_AUTHENTICATION` lead to two distinct user journeys. A user lacking proofing must complete the appropriate identity verification process. A user with a qualifying profile whose authentication session is too weak must complete additional authentication per policy. Prompting for an extra OTP does not fix a missing identity proofing record.

## 8. SSO and Identity Federation

In SSO, an RP may receive assurance information from an IdP or related service. Trust decisions must rely on agreements and the agreed semantics of transmitted data, not merely on a valid token signature.

For instance, an IdP issues an internal claim `identity_verified=true`. The RP still needs to know whether "verified" means email verification, document check, or completion of a specific proofing workflow. If the parties have not agreed on the interpretation, the RP should not arbitrarily map this value to IAL2.

An integration design should clearly define:

- Which party performs proofing and which party is responsible for asserting the outcome.
- The standard, revision, and policy used for evaluation.
- How the subject at the RP is bound to the proofed record.
- How record suspension, revocation, or required re-review is communicated.
- The scope of attributes the RP genuinely needs to consume.

Also avoid merging accounts solely based on matching display names or untrusted emails. Incorrect account linking can let one person's proofing outcome be used by someone else.

## 9. Profile Lifecycle and Auditability

A proofing result must be managed throughout the account lifecycle. The CSP must maintain documentation on procedures, acceptable evidence, validation sources, fraud handling, exceptions, and re-proofing triggers. These requirements appear in [Identity Proofing Requirements](https://pages.nist.gov/800-63-4/sp800-63a/ial-general/).

In an illustrative design, a record can transition through these states:

```text
NOT_PROOFED -> IN_PROGRESS -> VERIFIED
                        `-> FAILED

VERIFIED -> REVIEW_REQUIRED
VERIFIED -> SUSPENDED
```

This is an internal state machine, not a NIST-mandated status list. The attained IAL and the usability status of the result are distinct attributes: a record that previously completed IAL2 can still be suspended when fraud is detected.

Scenarios needing clear handling policies include account recovery, identity link changes, detection of compromised evidence, and vendor procedure changes. Do not assume every event mandates re-proofing; evaluate applicable rules and the impact on the basis of trust.

Logs should answer: who or which system recorded the outcome, for which subject, under which policy, when, and based on what reference. Revoking permissions after a contractor leaves the organization must still occur, even if the prior proofing record remains intact.

## 10. Privacy and User Experience

Proofing can require processing highly sensitive data. A practical architecture should separate the evidence store from regular account stores, restrict access for record reviewers, protect data in transit and at rest, and enforce retention and deletion aligned with defined purposes.

Design pathways for users without suitable cameras, without default evidence types, or who encounter matching errors. Support channels must have clear procedures and authority; do not rely on "support staff felt it looked reasonable" to bypass published level requirements.

Tracking fraud rates, drop-off among legitimate users, and processing times helps uncover issues hidden by aggregate pass rates. These metrics should be interpreted per user group and proofing option, avoiding the assumption that more steps always mean greater effectiveness.

## 11. Pitfalls to Avoid

| Misconception | Correct Understanding |
| --- | --- |
| Enabling MFA raises an account's IAL | MFA pertains to authentication; proofing has separate processes and evidence |
| Verified email means real-world identity is known | Controlling a mailbox does not establish real-world identity |
| An IAL label means the same thing across all versions | Must identify the standard and revision, especially for IAL1 |
| Having document photos means proofing is complete | Must inspect validation, verification, and accurate account binding |
| High IAL automatically grants admin privileges | Privileges must be approved and enforced under separate authorization policies |
| Proofing results remain valid forever | Must manage status, impacting events, and review conditions |
| Services should store as much evidence as possible | Data must fit purpose, usage scope, and retention policies |

## 12. Self-Check Scenario

A contractor signs in with MFA and holds the `CONTRACT_READER` role, but their profile only records `emailVerified=true`. The application requires Revision 4 proofing of at least IAL2, and the contractor's contract is active.

The application does not yet have sufficient basis to allow access. MFA satisfies part of the authentication condition; the role satisfies part of the authorization condition; email verification does not prove the required proofing workflow was completed. The proper action is to direct the user to an accepted proofing workflow, then re-evaluate all conditions.

If the proofing record meets requirements yet the contract expires, the application must still deny read access. IAL tells us whom the account is bound to; the authorization lifecycle decides whether that individual is still permitted to use the resource.
