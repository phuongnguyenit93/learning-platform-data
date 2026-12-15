# NIST SP 800-63

A service portal can authenticate very strongly yet still bind an account to the wrong person. Another system can verify identity carefully, only to let an attacker take over the account through the login or recovery flow. When using SSO, an application may also accept incorrect information from the identity provider. These failures occur at different links in IAM.

NIST SP 800-63, **Digital Identity Guidelines**, provides a framework for describing and evaluating those links. This lesson uses **Revision 4**, the final version published on July 31, 2025, which supersedes Revision 3. Its primary scope is human identities accessing online services; the levels in this document should not be arbitrarily applied as a certification scheme for service accounts or workload identities. Version details are verified at [the NIST SP 800-63-4 publication page](https://csrc.nist.gov/pubs/sp/800/63/4/final).

## 1. Reading the Right Part of the Document Suite

The guidelines consist of a foundational document and three specialized parts:

| Document | IAM Design Focus |
|---|---|
| SP 800-63-4 | Identity model and risk management for selecting assurance levels |
| SP 800-63A-4 | Identity proofing and enrollment: establishing and verifying identity |
| SP 800-63B-4 | Authentication and authenticator management: proving control over an authenticator |
| SP 800-63C-4 | Federation and assertions: transmitting identity and authentication results across parties |

This is the structure of the [Digital Identity Guidelines published by NIST](https://csrc.nist.gov/pubs/sp/800/63/4/final). In practice, the user onboarding team must often coordinate with the login team and the SSO integration team, because a change at the entry point can affect how applications consume identity downstream.

For example, the `email` field may appear across all three teams, yet each team asks a different question: how is this address collected and verified, who currently controls the account holding it, and which applications are permitted to trust that information from the IdP? A single email format check cannot answer all three questions.

## 2. Three Independent Assurance Dimensions

During design discussions, the three questions can be phrased as follows:

| Dimension | Question to Answer | Illustrative Failure |
|---|---|---|
| IAL — Identity Assurance Level | How reliably is the account bound to a real-world identity? | The registrant uses a stolen identity |
| AAL — Authentication Assurance Level | How strongly does the authentication event prove control over the authenticator? | An attacker signs in using a compromised secret |
| FAL — Federation Assurance Level | How well are the transmission and consumption of results protected across federation? | An assertion is injected into the wrong transaction |

The names and scopes of the three dimensions are defined in [SP 800-63-4](https://pages.nist.gov/800-63-4/sp800-63.html). The scenarios in the table are illustrative examples, not an exhaustive classification criteria list.

Consider an account with a self-chosen display name that uses a strong hardware security key. That design may protect account continuity well: the returning user still controls the registered key. However, the key does not by itself prove that the display name is a legal name. Conversely, a thoroughly verified profile can still be taken over if the password is leaked.

In design documentation, each dimension should be recorded separately rather than using a vague label such as `identityLevel: high`. Do not sum the three numbers into a composite score, and do not infer the remaining dimensions from a single known dimension alone. In particular, RBAC/ABAC authorization still requires separate decisions: a trustworthy sign-in does not imply permission to modify every resource.

## 3. IAL: Assurance of Real-World Identity

Revision 4 clearly distinguishes **no identity proofing** from **IAL1**:

| Case | General Meaning |
|---|---|
| No identity proofing | No requirement to bind the account to a specific real-world person |
| IAL1 | Core attributes are validated against an authoritative or trusted source and bound to the applicant |
| IAL2 | Strengthens evidence, validation, and verification of the evidence holder |
| IAL3 | Adds an in-person attended proofing session with trained personnel and biometric capture |

Therefore, describing "IAL1 as merely user self-assertion without identity verification" does not match Revision 4. The levels and the no-proofing case are presented in [SP 800-63A-4, Identity Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63a.html).

For example, a technical forum that only needs to maintain accounts for storing posts might not need to know members' legal names. If the forum later launches a service issuing certificates under learners' legal names, the product team must re-evaluate the certificate issuance flow. Existing legacy forum accounts should not be silently treated as verified simply because they have existed for years.

An enrollment record used in this example can separate the states:

```text
accountCreated          = true
emailOwnershipConfirmed = true
identityProofingDone    = false
certificateEligible     = false
```

This is an illustrative application model, not a schema mandated by NIST. Separating states helps operations teams see the gap: confirming mailbox control is a useful event, but it does not automatically substitute for the identity proofing process required by the new service.

## 4. AAL: Assurance of the Authentication Event

The AAL levels can be summarized as follows:

| Level | Key Characteristics |
|---|---|
| AAL1 | Permits single-factor authentication |
| AAL2 | Requires two distinct factors; the application must offer a phishing-resistant option |
| AAL3 | Two factors, public-key cryptographic protocol, phishing-resistant, and non-exportable authentication keys |

Achieving a level also depends on detailed requirements and the authenticator lifecycle, not merely the number of steps on the login screen. See [SP 800-63B-4, Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b.html).

A screen that asks for a password followed by a server-verified PIN may still only be asking for two secrets of the same factor type. Counting two input fields is not enough to conclude there are two independent factors. Similarly, an "MFA enabled" label in an admin portal is only a starting point for investigation: you must know which method the specific login event under evaluation went through and whether that result remains suitable for the operation about to be performed.

For example, an admin portal may allow reading announcements after a standard sign-in, but require a fresh authentication event before changing organization-wide login settings. The design must clarify trigger conditions, how the new result is bound to the current session, and how to handle cases where the user does not complete it—not merely add a confirmation dialog and record that the assurance level has increased.

### Passwords and Passkeys Must Be Placed in Proper Context

Notable points in Revision 4 include that a password used as a single factor must be at least 15 characters long, no mandatory character composition rules should be imposed, periodic password rotation on a routine schedule should not be forced, and password managers as well as autofill must be permitted. This is only part of the requirements; see [the official NIST FAQ on Revision 4](https://pages.nist.gov/800-63-4-Implementation-Resources/faqs/).

Revision 4 also adds guidance for authenticators capable of synchronization, such as synced passkeys. NIST describes this change in [the announcement post for the updated guidelines](https://www.nist.gov/blogs/cybersecurity-insights/lets-get-digital-updated-digital-identity-guidelines-are-here). The product label "passkey" alone is therefore insufficient to select an assurance level for a given deployment: the engineering team must map the key characteristics, activation mechanism, and management procedures against the corresponding requirements.

In a design review, the question "does the user have a passkey yet?" should be made concrete as: "which sign-in path was actually used, is the key of a type permitted by policy, and is there any recovery path that invalidates that conclusion?"

## 5. FAL: Assurance When Using Federation

FAL evaluates a federation transaction between an Identity Provider (**IdP**) and a Relying Party (**RP**):

| Level | General Characteristics in Revision 4 |
|---|---|
| FAL1 | Assertion is audience-restricted; RP validates the audience and prevents replay |
| FAL2 | Adds assertion injection protection, RP-initiated transactions, single-RP audience, and a pre-established trust agreement |
| FAL3 | RP additionally verifies that the user controls the authenticator, via holder-of-key or a bound authenticator |

This is not the complete set of compliance conditions. See [SP 800-63C-4, Federation Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63c.html). Shorthand descriptions from older revisions should not be used to claim that encrypting an assertion alone satisfies Revision 4 FAL2.

In a hypothetical SSO integration, the IdP may authenticate the user very strongly while the RP handles the callback incorrectly. In that case, authentication quality at the IdP cannot fix a bug where the callback is bound to the wrong session at the RP. Design questions must follow the entire transaction path rather than checking only the provider's sign-in settings.

For the same reason, enabling OIDC or SAML does not by itself determine FAL. The integration team must provide evidence from actual configuration and observed behavior. A document that merely states `protocol: OIDC` does not yet explain which issuers the RP trusts, what transaction state it expects, or how it handles replayed callbacks.

## 6. Selecting Levels Based on Service Risk

SP 800-63-4 defines a risk management process: identify the service and user groups, assess impact, select initial levels, tailor with rationale, and then continuously evaluate and improve. The results are documented in a **Digital Identity Acceptance Statement — DIAS**, including selected levels and associated controls. Source: [SP 800-63-4, Digital Identity Risk Management](https://pages.nist.gov/800-63-4/sp800-63.html).

This mindset can be applied to an internal certificate management system. The levels below are **hypothetical options for discussion**, not a mandatory classification issued by NIST for every system of the same name.

| Hypothetical Function | Risks to Consider | Design Direction to Evaluate |
|---|---|---|
| Reading public documentation | No personal data or state-changing actions | May not require an account |
| Saving personal learning progress | Loss of history or unauthorized use of the account | Evaluate account protection; proofing not required by default |
| Receiving a certificate bearing a legal name | Issuing a certificate to the wrong person | Evaluate proofing needs and appropriate evidence |
| Approving certificates for others | Privilege abuse affecting multiple records | Separately evaluate approver authentication and scoped permissions |
| Signing in via a partner IdP | Trusting the wrong person, organization, or authentication outcome | Additionally evaluate federation transactions and partner agreements |

The design team can test a candidate profile such as `IAL2/AAL2/FAL2` for a defined function, then verify whether the impact assessment and actual implementation genuinely support that option. Writing the triad into a document does not prove the system satisfies it.

For example, if learners register using pseudonyms while approvers are staff who went through a separate vetting process, the two groups do not necessarily share the same assurance profile. If the service does not use federation, the design team also does not need to stand up an IdP just to fill in all three numbers.

## 7. From Design Decisions to Evidence

A useful decision record must allow others to understand the scope and re-verify it. The template below is for the certificate portal example; it is a project-team documentation suggestion, not a standard NIST form:

```yaml
service: internal-certificate-portal
userGroup: certificate-approvers
operation: approve-certificate
guidelineRevision: NIST-SP-800-63-4
proposedAssurance:
  ial: IAL2
  aal: AAL2
  fal: FAL2
decisionState: pending-evidence-review
evidenceNeeded:
  - staff-enrollment-process
  - permitted-authentication-paths
  - partner-federation-configuration
  - recovery-and-authenticator-change-process
authorizationPolicy: approval-scope-by-department
reviewOwner: identity-service-team
```

`proposedAssurance` intentionally represents an option requiring verification. Do not embed this record into a token so applications blindly assume every login meets the proposed level. In a real system, conclusions about each transaction must come from trusted components and evaluated policies.

When using an external provider, the RP should review the CSP/IdP's DIAS and evaluate whether any tailoring fits its own service. NIST also clarifies that NIST does not operate a certification program for these guidelines. Therefore, claims like "NIST compliant" must be clarified with respect to revision, scope, and evidence. See [NIST Implementation Resources FAQs](https://pages.nist.gov/800-63-4-Implementation-Resources/faqs/).

For example, the project team can ask the vendor to demonstrate one successful login flow, one lost-device recovery flow, and one rejected federation transaction. Asking this way turns broad claims into observable behavior. Specific test requests must be selected based on contract and design scope; those three examples alone should not be treated as a full compliance assessment.

## 8. Tracking the Full Identity Lifecycle

A practical way to apply the guidelines is to trace an account from creation through end of access. In the certificate portal example, the IAM team can create the following table to assign ownership and collect evidence:

| Event | Operational Question | Evidence the Application Can Record |
|---|---|---|
| Approver onboarding | Who approved binding the account to the employee record? | Workflow case ID and completion timestamp |
| New authenticator registration | Was the event performed by the legitimate account owner? | Operation type, confirmation method, and outcome |
| Device replacement or loss | Who determined the account is eligible to resume active use? | Case record, handler, and revoked authenticators |
| Partner sign-in | Which source did the application trust the result from? | Source identifier and transaction validation result |
| Department transfer | Are the previous approval permissions still valid? | Scoped grant/revocation decision |
| Offboarding | Have the account, sessions, and related permissions been handled? | Account closure result and follow-up actions |

These are implementation questions for the illustrative scenario. The table connects identity design with authorization and auditing without treating them as the same function. For instance, an employee can still authenticate under the right identity after changing departments, yet approval permissions for the former department must be reviewed.

When designing logs, store only data needed for investigation and operations. A record reference ID is usually more useful than copying ID document images into every login event. The project team must define who can read the evidence, retention periods, and how errors are handled; collecting more data does not automatically yield stronger assurance conclusions.

## 9. Common Misconceptions in IAM Projects

| Claim | How to Verify Against a Concrete Scenario |
|---|---|
| "MFA is enabled, so the user profile must have the real name" | Check which enrollment flow verified the legal name |
| "The user was proofed, so every login is secure" | Check the method and context of the specific access event under review |
| "The vendor supports high assurance, so every app meets that level" | Check integration paths, configurations, and application exceptions |
| "SSO succeeded, so certificate approval is permitted" | Check permissions, department, and record scope next |
| "Recovery flows are rarely used, so we can review them later" | Test a lost-device scenario before accepting the design |
| "One compliance label covers all revisions" | Explicitly state the revision and assessment scope in the decision |

For example, a department head's account that signed in successfully and has a trusted identity profile must still be denied when attempting to approve a record outside its assigned scope. If the application permits that action, raising authentication requirements will not fix the root cause: the authorization policy or permission check is flawed.

## 10. Practice Exercises

### Scenario 1: Transitioning from Forum Accounts to Certificate Issuance

A system already confirms email ownership and protects sign-in with MFA. The product team wants to use self-declared names from legacy profiles to print certificates under legal names. What must be asked before implementation?

**Hint:** Separate account-continuity requirements from requirements to know real-world identity. Identify the consequences of misissued certificates, the recipient population, existing evidence, and the process gaps to fill. Do not treat MFA presence as evidence that names were proofed.

### Scenario 2: SSO Partner Claims "High Security"

A vendor provides a marketing brochure that does not specify the revision, recovery flows, or application-specific federation configuration. Can the integration team finalize the assurance level immediately?

**Hint:** There is not yet sufficient basis for that decision. Clarify which functions the claim applies to, obtain appropriate documentation and evidence, and evaluate how the RP actually uses the service. Platform capabilities and deployed configuration are two separate things that must be reconciled.

### Scenario 3: Valid Sign-In, Out-of-Scope Action

An approver uses an organization-approved authentication method, yet can edit another department's record by changing the record ID in the request. Where should the investigation start?

**Hint:** Inspect server-side access controls and the relationship between the approver and the record. This illustrates that identity assurance supports access decisions, while permission to perform the operation must still be enforced independently.

These exercises help use NIST SP 800-63 as a tool for asking targeted questions and organizing evidence: clearly defining what is being assured, at which step, for which user group, and on what basis.
