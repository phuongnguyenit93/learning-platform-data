# Identity Assurance Level

## Lesson Objectives

A person can create an account under any name and then sign in with MFA. The system may have good evidence of account control, yet still lack an appropriate basis to assert that the name on the profile is that person's real-world identity.

**Identity Assurance Level — IAL** describes the assurance level of the identity proofing process: to what extent the claimed identity exists in the real world and how strongly the applicant is bound to that identity. This lesson uses **NIST SP 800-63A-4**, part of the Digital Identity Guidelines Revision 4 suite, as its reference framework. [NIST SP 800-63A-4](https://pages.nist.gov/800-63-4/sp800-63a.html)

After this lesson, you will be able to:

- Distinguish IAL from authentication assurance and federation assurance.
- Identify the key difference between how IAL1 is used in Revision 3 and Revision 4.
- Explain the objectives of resolution, validation, and verification.
- Select proofing requirements based on the risk of the service and user population.
- Use proofing results in IAM without turning them into automatic access permissions.

## 1. What Question Does IAL Answer?

IAL relates to **identity proofing**, the process of collecting and checking evidence for a claimed identity. It differs from a user self-entering a name into a profile or proving they can receive an email.

For example, account `principal-801` currently claims the name "Nguyễn Mai". There are at least three separate questions:

1. Is there any basis linking this account to the real-world identity claimed by the applicant?
2. Does the person signing in control the authenticator bound to the account?
3. Which resources is that account allowed to read, modify, or approve?

IAL focuses on the first question. A proofing result does not by itself fully answer the other two questions.

### Assurance Level Is Not a Probability Percentage

`IAL2` should not be interpreted as "99% certain this is the right person" without a separate measurement model as a basis. It is a level defined by requirements on the process and corresponding controls, not an arbitrary application score.

Similarly, do not infer a level number from the number of UI steps: photographing a document, taking a face photo, and entering an OTP do not automatically turn a flow into IAL3. What must be evaluated is whether the requirements of the reference framework are actually met.

## 2. IAL, AAL, and FAL Are Three Different Axes

| Axis | Primary Question | Component Examined |
|---|---|---|
| IAL — Identity Assurance Level | To what extent is the applicant bound to the claimed identity? | Identity proofing and enrollment process |
| AAL — Authentication Assurance Level | To what extent does the authentication event demonstrate control of the authenticator? | Authenticator and authentication transaction |
| FAL — Federation Assurance Level | To what extent are the transfer and use of identity assertions between parties protected? | Federation protocol and assertion |

AAL is covered in [NIST SP 800-63B-4](https://pages.nist.gov/800-63-4/sp800-63b.html); FAL is covered in [NIST SP 800-63C-4](https://pages.nist.gov/800-63-4/sp800-63c.html).

The three levels do not need to have the same number. Increasing authentication strength with an additional authentication step does not automatically complete a missing identity proofing process. Strongly protecting the assertion transport path also does not automatically improve the quality of evidence previously used by the identity source.

Design examples:

- A forum can allow pseudonyms while still protecting sign-in with MFA.
- A proofed account can still be compromised if the account recovery path is weak.
- An IdP with a strong process still needs a federation relationship properly configured and validated by the relying party.
- A subject who meets assurance requirements can still be denied an administrative role.

In design documentation, requirements should be recorded separately for each axis, along with the framework version, instead of using a generic label like "level 2 authenticated account".

## 3. Key Change to Remember: IAL1 in Revision 3 and Revision 4

In Revision 3, IAL1 does not require binding the applicant to a real-world identity; attributes may be self-asserted. This is a common interpretation found in older documentation. [NIST SP 800-63A, Revision 3, Section 2.2](https://pages.nist.gov/800-63-3/sp800-63a.html#sec2)

Revision 4 separates the **no identity proofing** case from IAL1. IAL1 in Revision 4 involves proofing activities; self-asserted account creation cannot be used to automatically conclude that IAL1 has been achieved. [NIST SP 800-63A-4, Identity Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63a.html)

Therefore, a record containing only `ial=1` lacks context. When integrating legacy systems or partners, it is necessary to know which revision the level belongs to, which process produced it, and which interpretation the relying party has accepted.

If a product uses internal labels such as "unverified" or "Level 0", it must clearly state that this is a product state and not automatically treat it as a standard NIST IAL.

## 4. IAL Levels in Revision 4

| Level | Key Points |
|---|---|
| IAL1 | Includes checks on evidence, core attributes, and binding to the applicant |
| IAL2 | Increased requirements for evidence, validation, and verification; has multiple pathways and does not mandate automated biometric comparison in all cases |
| IAL3 | On-site attended proofing, with additional biometric and process requirements |

At IAL3, the proofing agent may be physically co-located with the applicant or interact via a kiosk or device controlled by the Credential Service Provider (CSP). A random video call from home does not automatically satisfy this model. The table provides conceptual orientation; detailed requirements are in [NIST SP 800-63A-4, Section 4](https://pages.nist.gov/800-63-4/sp800-63a/ial/).

### Do Not Assign a Level Based Solely on Visible Technology

Feature names such as "eKYC", "AI facial recognition", "document scanning", or "verification video" are not sufficient to determine an IAL. They may be components of a process, but the deployer must also evaluate evidence sources, fraud detection, how results are bound to the account, and related requirements.

A vendor offering a selfie feature does not mean every configuration, exception handling path, or customer of theirs uses the same process. The integrator needs to know the exact service tier and configuration producing the result they will rely on.

## 5. Resolution, Validation, Verification, and Enrollment

NIST describes three proofing responsibilities:

- **Resolution:** collecting appropriate information to distinguish an identity within the served population.
- **Validation:** checking the authenticity, accuracy, and validity of evidence and attributes.
- **Verification:** checking that the person presenting the evidence is bound to the identity represented by the evidence.

Subsequently, enrollment establishes the account and binds an authenticator to the proofed identity according to the process. [NIST SP 800-63A-4, Identity Proofing Overview](https://pages.nist.gov/800-63-4/sp800-63a/proofing/)

```mermaid
flowchart TD
    A[Receive claimed identity] --> B[Resolution: distinguish identity]
    B --> C[Validation: check evidence and attributes]
    C --> D[Verification: bind applicant to identity]
    D --> E{Meets target process?}
    E -->|No| F[Do not recognize required level]
    E -->|Yes| G[Enrollment and account binding]
    G --> H[Authenticate on subsequent accesses]
    H --> I[Evaluate permissions per resource]
```

The diagram presents logical responsibilities; it does not require every product to have exact screens in that order.

### Examples Distinguishing Failures

The following examples aid design analysis and are not an exhaustive checklist for an IAL:

| Scenario | Responsibility Possibly Missing |
|---|---|
| Two profiles with the same name are treated as the same person | Identity resolution and conflict handling |
| An altered document image is accepted | Checking evidence validity |
| Valid data belonging to someone else is used to register | Checking the relationship between the applicant and the identity |
| Proofing process succeeds, but the result is attached to another account | Binding the result to the principal and transaction |
| A proofed account is taken over via weak recovery | Protecting the authenticator and account lifecycle |

Uploading an image does not mean the image has been validated. Validating a document image also does not automatically prove that the submitter is the person described by the document.

## 6. Selecting Levels Based on Risk and Real Need

NIST's risk management approach considers both the harm of misidentifying a person and the risks created by the identity system itself, such as data exposure or legitimate users being unable to complete the process. Selection must consider the corresponding service, user population, and functions. [NIST SP 800-63-4, Digital Identity Risk Management](https://pages.nist.gov/800-63-4/sp800-63/dirm/)

When designing an application, you can ask:

1. Does the function need to know a real-world identity, or just a stable account?
2. If person A uses person B's identity, how are users and the organization affected?
3. Which attributes genuinely need to be verified?
4. What protection and storage burdens does additional data create?
5. What barriers might legitimate users face, and is there a controlled support path?

Do not default all accounts to the same process. Also do not automatically assign "administrators are always IAL3" while skipping analysis of proofing needs and other assurance axes.

### Example: Certificate-Issuing Learning Portal

Suppose a platform has the following function groups. The table below is an illustrative business analysis, not a declaration of system compliance:

| Function | Need to Consider |
|---|---|
| Reading public content | May not require an account or real-world identity |
| Saving personal learning progress | Requires distinguishing accounts and protecting access; not necessarily real-world identity proofing |
| Issuing a certificate bound to a verified name | Requires a proofing process selected and evaluated according to misidentification risk |
| Administering the certificate list | Requires administrative permissions, appropriate authentication, and auditing; proofing requirements are evaluated separately |

If the organization decides the certificate-issuing function requires IAL2 under Revision 4, that is only the target requirement. The implementation team must select or build a suitable process and have a basis to confirm the result, rather than simply adding an `ial=2` field to the profile.

## 7. Storing Assurance Results with Provenance

An application needs to use proofing results as facts with provenance, semantics, and a lifecycle. A boolean field `identityVerified=true` makes it hard to explain what was checked and under which process.

The following model is an application design example, not a standard NIST schema:

```text
IdentityProofingRecord
  record_id
  principal_id
  framework
  framework_revision
  achieved_level
  status
  proofing_provider
  process_version
  completed_at
  review_due_at_if_required
  evidence_reference
```

Points to clarify:

- `principal_id` binds the result to the exact internal subject.
- `framework` and `framework_revision` prevent mixing levels with different semantics.
- `achieved_level` records only the substantiated level, separate from the requested level.
- `status` distinguishes in-progress, completed, unsuccessful, or no longer accepted under policy.
- `proofing_provider` and `process_version` identify the source and process.
- `evidence_reference` can point to a protected record, without requiring every API to hold copies of identity documents.

Not all IALs have the same fixed expiration period. Re-review, attribute updates, or re-proofing must be determined according to the applicable framework and service policy, rather than picking an arbitrary number and treating it as a universal requirement.

### Separating Processing State from Achieved Outcome

```text
requested_level = IAL2
workflow_status = PENDING
achieved_level = no accepted result yet
```

Requesting IAL2 does not prove IAL2 was achieved. A transport-level callback success also does not prove the proofing outcome succeeded. The receiver must verify the content, source, associated principal, and pending transaction.

## 8. Using IAL in Access Decisions

IAL can serve as an additional condition for business permissions. It does not replace membership, roles, resource relationships, or account status.

For example, a function allows requesting certificate issuance only when:

```text
Account is active
AND user has permission to request issuance
AND learning conditions are met
AND identity proofing result satisfies policy
AND current session satisfies authentication requirements
AND request is within the proper tenant scope.
```

Responsibility pseudocode:

```text
function requestCertificate(request):
    principal = requireAuthenticatedPrincipal(request)
    account = loadCurrentAccount(principal.id)
    requireAccountActive(account)

    course = loadCourseInAuthorizedTenant(principal, request.courseId)
    requirePermission(principal, "certificate:request", course)
    requireLearningConditionsSatisfied(principal, course)

    requirement = loadIdentityPolicy(course)
    proofing = loadAcceptedProofingRecord(principal.id)

    if not meetsIdentityProofingRequirement(proofing, requirement):
        return controlledProofingRequiredResponse()

    requireAuthenticationContext(
        principal,
        requirement.authenticationConditions
    )

    createCertificateRequest(principal, course, proofing.recordId)
```

`meetsIdentityProofingRequirement` must evaluate framework, version, accepted source, status, and relationship to the principal. Do not simply parse the string `IAL2` as a number and compare it against client-sent data.

In a real system, critical states must be checked consistently before committing business results. This example does not describe full concurrency handling, service failures, or anti-abuse controls.

### Step-Up Authentication Does Not Replace Proofing

If a user lacks an appropriate proofing result, prompting for an additional OTP does not add evidence about real-world identity. Conversely, sending a user through re-proofing does not automatically prove the existing session has not been hijacked.

The application must respond with the right type of deficit: require executing the proofing process, re-authenticating, requesting permissions, or denying per policy. Do not lump everything into a single "verify more" button without defining the goal.

## 9. IAL in SSO and Identity Federation

In a federation design, an application may receive assurance results or references from an accepted provider. The relying party needs to know which source has authority to confirm the process, which subject the data is bound to, and how the trust agreement interprets it.

Do not assume by default that:

- Every user signing in through the same IdP has the same proofing result.
- A confirmed email status equates to a proofed real-world identity.
- Any `acr` or `amr` value in OIDC automatically maps to a NIST IAL.
- A token with a valid signature makes every assertion about assurance level compliant with the application's policy.

These are integration analysis requirements: validating the protocol properly is one part, while accepting assurance semantics requires explicit configuration and agreement. If a specific profile uses claims to represent additional information, the exact definition of that profile must be used.

The relationship between the external subject and the internal principal must also be accurate. A good proofing result linked to the wrong account will not protect a function that requires the right person.

## 10. Lifecycle, Privacy, and Scope Limits

### Protection After Proofing

An account that has completed proofing still faces risks from leaked credentials, linking weak sign-in methods, improper recovery processes, or unauthorized data changes.

The system must manage these events with proper justification and audit trails. When fraud or mis-mapping is suspected, it may be necessary to restrict functionality, review records, or re-proof according to policy. Do not assert that an old result guarantees every future session belongs to the right person.

### Minimizing Data Where Unnecessary

An API that only needs to know an accepted result may not need to receive document images or biometric templates. Separating the evidence store from business APIs reduces the scope of people and systems that can view sensitive data.

It is necessary to define who can view records, who can modify statuses, how stored data is protected, and appropriate retention periods. Logs can record record IDs, results, sources, and principals rather than raw evidence, tokens, or secret authentication data.

Support paths for users encountering errors must have clear processes and responsibilities. Do not allow support staff to arbitrarily change `achieved_level` just because they received an email request.

### Do Not Assign Human IAL to Workloads or Devices

The identity proofing scope of SP 800-63A-4 is individuals. A service with a valid certificate should not be called "IAL2" based solely on machine authentication mechanisms. [Scope of NIST SP 800-63A-4](https://pages.nist.gov/800-63-4/sp800-63a.html)

For workloads or devices, separately describe the identity issuer, evidence, enrollment process, key protection, and authorization policy. Those properties are important for IAM, but they do not automatically equate to a human proofing level.

## 11. Scenarios to Analyze Yourself

| Scenario | Conclusion to Avoid | Appropriate Analysis |
|---|---|---|
| User enables MFA | Automatically raising IAL | Distinguish authentication mechanism changes from proofing results |
| Account has an `IAL1` label from a legacy system | Treating it as identical across all revisions | Check framework, revision, and source process |
| User uploads a document image | Treating proofing as complete | Identify which verification checks actually completed |
| API receives `ial=2` in the body | Using it to unlock sensitive features | Read authoritative results bound to the right principal |
| A proofed user suffers session hijacking | Assuming high IAL is sufficient security | Check sessions, authenticators, and recovery mechanisms |
| User has suitable assurance results but lacks a role | Granting permissions automatically because the person is known | Enforce RBAC, ABAC, and resource scopes separately |
| Vendor advertises eKYC | Assuming all their flows achieve the same level | Inspect the specific service, configuration, and process evidence used |

When using IAL in IAM design, tie the level to the framework, revision, process, and exact principal. Then combine that result with appropriate authentication, federation, and access control, rather than treating an assurance label as a guarantee for the entire account.
