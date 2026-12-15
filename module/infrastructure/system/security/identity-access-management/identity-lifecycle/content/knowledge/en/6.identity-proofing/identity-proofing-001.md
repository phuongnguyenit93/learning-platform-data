# What Is Identity Proofing?

**Identity proofing** (initial identity verification) is the process of collecting and examining evidence to establish confidence that a person registering is indeed who they claim to be. This is a critical step before an organization links an individual to an identity record, creates an account, and grants permissions in **Identity and Access Management (IAM)**. Identity proofing is especially important when a system cannot rely solely on a trusted registration event or when access carries high risk.

In the **Joiner–Mover–Leaver (JML)** lifecycle model, proofing is typically performed at the **Joiner** stage and may be required again when there are signs of fraud, changes to key identifying attributes, sensitive account recovery, or a move to a position with higher assurance requirements. Proofing establishes trust in an **identity**, whereas authenticating each login and making authorization decisions are related but separate processes.

## 1. Why Is Identity Proofing Needed?

Suppose someone submits a request to create an employee account under the name "Nguyễn An" and claims they are about to join the finance department. If IAM relies only on a name and an unverified email address, an impersonator could receive a valid account and subsequently be granted permissions. Identity proofing establishes a mechanism to cross-check between the **person**, the **evidence**, and an **authoritative source** before confirming the identity.

The main objectives include:

1. **Reduce identity spoofing:** prevent the wrong person from registering or taking over someone else's identity.
2. **Reduce duplicate or mislinked records:** detect situations where an individual already has an identity or two individuals are accidentally linked to the same record.
3. **Establish a trusted starting point for JML:** subsequent steps of account creation, role assignment, and revocation rely on a properly verified subject.
4. **Support traceability:** record the method, evidence source, outcome, and verification timestamp for review.
5. **Apply risk-proportionate controls:** an account that only reads public information generally does not require the same process as an account with administrative privileges over sensitive data.

**Proofing cannot absolutely guarantee that an identity will never be abused.** After proofing is complete, an account can still be compromised; therefore, it must be combined with strong authentication, least privilege, monitoring, and lifecycle management.

## 2. Distinguishing Proofing, Authentication, and Authorization

| Activity | Core Question | When Does It Occur? | Example |
| --- | --- | --- | --- |
| **Identity proofing** | Is the person registering really who they claim to be? | Initial registration or re-verification | Cross-checking evidence and HR sources |
| **Enrollment / binding** | How is an authentication method bound to a verified identity? | When setting up an account and authenticator | Registering a passkey or security key |
| **Authentication** | Does the subject of a login session control a valid authenticator? | Every login or re-authentication | Authenticating with passkey/MFA via an IdP |
| **Authorization** | Is the subject allowed to perform this action on this resource? | At the time of the access request | Allowing read access only to records in an assigned group |
| **Provisioning** | How are accounts and permissions delivered to target systems? | When granting, updating, or revoking | SCIM creating/disabling application accounts |

For example: HR verifies a new hire (proofing); the IdP registers a passkey for that person (enrollment); the employee uses the passkey to log in via SSO (authentication); the application checks RBAC/ABAC before opening a customer record (authorization). **A successful SSO login does not replace proofing or permission checks at the application.**

## 3. Basic Steps in an Identity Proofing Process

An intuitive model consists of three activities: **resolution** (determining that the claimed identity is unique within the required scope), **validation** (verifying that the evidence is valid and accurate against appropriate sources), and **verification** (establishing that the participating person is indeed the person associated with that evidence).

```mermaid
flowchart TD
    A[Receive identity registration request] --> B[Collect minimal attributes and evidence]
    B --> C[Identity resolution: match and detect duplicates]
    C --> D[Evidence validation: check validity]
    D --> E[Identity verification: bind person to evidence]
    E --> F{Meets policy assurance level?}
    F -->|Yes| G[Record result, create or link identity]
    F -->|No| H[Reject or escalate for additional verification]
    G --> I[Enroll authenticator and provision access per JML]
```

### 3.1 Collecting and Resolving the Record

The system receives the necessary attributes, such as name, employee ID, start date, organizational relationship, and contact information. A trusted source may be an HRIS/HCM, a contract management unit, or an individual verification mechanism appropriate to applicable regulations.

**Email or phone number should not be treated as the sole root identity.** They can be changed, reassigned, or controlled by someone else. When matching against existing records, avoid automatically merging two people simply because they share the same name.

### 3.2 Evidence Validation

Depending on the context, evidence may be a document issued by an authoritative body, information from a trusted electronic source, or confirmation through a properly designed internal process. Validation aims to verify integrity, valid features, currency, and consistency across sources.

A clear photo of a document is **not enough** to prove the document is genuine. Automated checks such as data extraction or tamper detection can assist, but error rates, spoofing potential, and handling procedures for uncertain cases must be evaluated.

### 3.3 Identity Verification of the Registrant

Even when a document is valid, there must still be a basis for linking the **participating person** to the identity on the evidence. Methods may include meeting an authorized verifier in person, supervised video under an appropriate procedure, or approved remote verification measures.

In remote channels, risks include stolen photos/documents, video replay, deepfakes, verifier impersonation attacks, and session redirection. Solutions must include attack detection measures, anomaly checks, retry limits, and escalation to human review when confidence is insufficient. **Biometric data should not be assumed impossible to spoof.**

### 3.4 Decision, Evidence Storage, and Account Enrollment

The result should specify which process was used to verify the identity, when, which sources or evidence types were checked, which assurance level was achieved, and what situations require re-verification. The organization can then create an identity or link to an existing one, enroll authentication methods at the **IdP**, and provision accounts according to policy.

Do not log identity documents, photos, biometric templates, or secret data into standard application logs. Raw evidence, if required to be retained, must be managed separately with appropriate purpose, retention period, access control, and protection mechanisms. Metadata or verification results may be stored instead of keeping unnecessary copies.

## 4. Identity Proofing Assurance Levels

Systems may apply different levels of verification depending on the impact if an identity is spoofed. In **NIST SP 800-63** terminology, *Identity Assurance Level (IAL)* refers to the level of confidence in the proofed identity; this must be distinguished from *Authenticator Assurance Level (AAL)* for the authentication process and *Federation Assurance Level (FAL)* for identity federation.

| Concept | Focuses On | Illustration |
| --- | --- | --- |
| IAL | Assurance level regarding the registrant's identity | Completeness of the proofing process and evidence |
| AAL | Strength of authenticating the subject's control of the account | Passkey/MFA and session anti-spoofing mechanisms |
| FAL | Assurance level when transmitting identity assertions via federation | How the IdP and relying party protect assertions |

**Do not infer IAL from enabling MFA.** An account with strong authentication can still be registered to the wrong person if initial proofing was weak. Conversely, thorough proofing paired with an easily stolen authenticator still carries the risk of account takeover.

Selecting an assurance level must be based on risk assessment, data sensitivity, access type, regulatory requirements, and implementation characteristics. Do not self-claim that a system "meets IAL2/IAL3" merely because it includes a document capture or facial recognition step; it must satisfy all corresponding requirements of the applicable standard and edition selected by the organization.

## 5. Identity Proofing in the Joiner–Mover–Leaver Lifecycle

### Joiner: Verify Before Provisioning

When a new person starts work, IAM can receive an event from the HR system, verify a stable identifier, cross-check evidence, and confirm the effective date. Only after all conditions are met does the system create or activate the account, enroll MFA/passkeys, and grant RBAC/ABAC permissions according to the actual role.

For example, a new hire joining the finance department must be accurately linked to an approved recruitment record. If that person shares a name with a former employee, the system must verify using an appropriate identifier; it must not automatically assign accounting permissions from the old record.

### Mover: Role Changes Do Not Automatically Require Re-Proofing

When an employee transfers from customer support to data analytics, attributes must be updated, roles reviewed, and old permissions revoked. **Not every title change requires re-proofing**, as the person may still be the same already-verified subject.

However, the process may require **step-up authentication** or additional proofing if new risks arise, identifying attributes are suspect, a sensitive authenticator needs replacement, or the person moves to a position requiring higher identity assurance. Distinguish between step-up authentication (stronger authentication in the current session) and re-proofing (re-examining identity basis).

### Leaver: Revoke Based on Relationship and Actual Access

When employment ends, the system revokes access based on an authoritative HR event, without requiring re-proofing before locking the account. IAM must disable the IdP and application accounts, handle active sessions/tokens, review privileged accounts, and reconcile revocation results at target systems.

If the person returns to the organization, IAM must decide when the existing record can be reused and when re-verification is required by policy. **All previous entitlements should not be automatically restored** merely because the same person is recognized.

## 6. Roles of IdP, SSO, SCIM, and RBAC/ABAC After Proofing

| Component | Role After Identity Is Verified | Limitations |
| --- | --- | --- |
| HRIS / authoritative source | Provides relationships, statuses, and JML events | Does not necessarily replace all proofing steps |
| IdP | Manages login identity, authenticators, and authentication sessions | Authenticating an account does not prove all permissions are valid |
| SSO | Allows login results to be used across trusted applications | Does not automatically revoke all application sessions on Mover/Leaver |
| SCIM / connector | Creates, updates, and disables accounts or groups | Depends on target application support and enforcement |
| RBAC / ABAC | Evaluates roles, attributes, actions, resources, and context | Cannot be replaced by a proofing result alone |
| Audit / IGA | Records decisions, reviews permissions, and verifies revocation | Must limit sensitive data in audit trails |

For **service accounts/workload identities**, the concept of proofing must be interpreted differently: non-human entities require verification of the owner, deployment source, workload identity, and system trust chain, rather than requesting personal ID documents. A human verification process should not be used to implicitly grant permissions to a service.

## 7. Practical Risks and Controls

| Risk | Manifestation | Suggested Controls |
| --- | --- | --- |
| Identity spoofing | Using someone else's document to register | Risk-appropriate multi-layered validation and verification |
| Duplicate or mismerged identity | Two people with the same name linked to one record | Stable identifiers, careful matching, and exception handling procedures |
| Stolen evidence | Document images leaked via email or logs | Minimize collection/retention, encrypt, enforce access control |
| Remote attacks | Deepfake or video replay | Attack detection checks, monitoring, and exception handling |
| Operator deception | Impersonating HR or support staff | Verify request source, separation of duties, training |
| Flawed recovery flow | Attackers taking over accounts via weak resets | Assurance-matched recovery, additional verification when needed |
| Proofing succeeds but wrong permissions | Right identity created but overly broad role assigned | Least privilege, RBAC/ABAC, approvals, SoD, and reviews |

Measuring effectiveness is not merely counting "approved" records, but also tracking re-verification rates, processing time, false rejection rates, identity linking errors, appeals, fraud signals, and privacy protection levels. The process needs a **controlled exception path** for people unable to complete a specific verification method, avoiding unnecessary exclusion of legitimate users.

## 8. Example Workflow for a New Employee

Suppose Linh joins the customer support team and needs access to the CRM:

1. **HR records:** `personId`, employment relationship, manager, and start date.
2. **Cross-check:** the proofing workflow verifies Linh matches the approved record, checks for duplicate identities, and records the result.
3. **Enrollment:** the IdP creates or links the account to Linh's identity and sets up a sufficiently strong authentication method.
4. **Authorization:** IAM assigns the support role, scoping data by team and effective date.
5. **Provisioning:** the system syncs the account/groups to the CRM via a connector or SCIM if supported.
6. **Verification:** the responsible person confirms Linh can access the required resources and has no out-of-scope permissions.
7. **Future changes:** when Linh transfers teams or leaves, IAM updates/revokes permissions and verifies no residual access remains.

In this flow, **proofing establishes the trustworthiness of the identity at entry**. Account management, authentication, and authorization steps are responsible for maintaining security throughout the lifecycle.

## 9. Self-Check Questions

**Scenario A:** A person takes a clear photo of an ID document and uploads it to the application. Can identity proofing be considered complete? **No.** It is necessary to evaluate the validity of the evidence and verify that the participant is indeed the person associated with the evidence, according to the required assurance level.

**Scenario B:** An employee has been thoroughly proofed but uses a weak password and has no MFA. Is IAM secure enough? **Not yet.** Proofing and authentication address different risks; an appropriate authentication mechanism is required.

**Scenario C:** An employee changes job titles but remains the same person with the same identifier. Is re-proofing mandatory? **Not by default.** Primarily, Mover processing and a new risk assessment are needed; re-proof only when required by policy or circumstances.

**Scenario D:** A former employee returns and requests reactivation of their exact old permissions. Should this be accepted because their previous record was verified? **No.** The new relationship and re-verification policy must be checked, and permissions must be granted according to current duties.

## Key Takeaways

**Identity proofing** establishes a trusted basis that a claimed identity belongs to the right person before creating or linking an account. This process includes **identity resolution, evidence validation, and identity verification**, designed according to appropriate risk levels and assurance requirements. In IAM, proofing works alongside **IdP, SSO, SCIM, RBAC/ABAC, auditing**, and the **Joiner–Mover–Leaver** lifecycle; it does not replace per-session authentication, per-request authorization, or access revocation when job context changes.
