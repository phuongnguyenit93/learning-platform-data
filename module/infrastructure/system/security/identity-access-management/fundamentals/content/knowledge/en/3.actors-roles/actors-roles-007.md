# Credential Service Provider

## Lesson objectives

In the **Actors and roles** chapter, this lesson explains the role of the Credential Service Provider in an Identity and Access Management (IAM) system. After studying this lesson, you will be able to:

- Describe the responsibilities of a CSP from enrollment to managing the binding between accounts and authenticators.
- Distinguish credential, authenticator, identity evidence, and authentication output.
- Distinguish a CSP from a verifier, Identity Provider, Relying Party, and business authorization components.
- Trace scenarios of registration, adding authentication methods, recovery, and revocation.
- Recognize risks when an account has strong authenticators yet weak enrollment, binding, or recovery procedures.

## 1. What is a Credential Service Provider?

A **Credential Service Provider (CSP)** is a trusted party that manages enrollment and registration of authentication means for accounts of identity service users. In the NIST model, this responsibility includes required identity proofing, creating subscriber accounts, and binding authenticators to accounts. A CSP may be a third party or part of the service-providing system. [NIST SP 800-63-4 — Digital Identity Model](https://pages.nist.gov/800-63-4/sp800-63/model/)

The central question this role must answer is:

> Which subject does this account represent under the applied process, and which authenticators are recognized as login means for that account?

In this chapter, CSP stands for **Credential Service Provider**. This acronym does not mean Cloud Service Provider or Content Security Policy.

### Opening example

Company A gives employee Lan access to an invoice portal. Before the first login, the organization must create or enroll an account, check eligibility to receive an account, and register an authentication method for Lan.

Suppose Lan uses a security key managed by Lan’s device. The system must verify the registration process is valid and store the binding to the right account. If an attacker can register their own key to Lan’s account, subsequent signature checks may still succeed technically, yet who controls the account has changed.

The example shows protecting login is not only picking a good algorithm. Who can register, replace, and revoke authentication means for an account must also be protected.

## 2. Terms to distinguish

In casual usage, “credential” sometimes refers to a password, API key, or a set of login details. When reading the NIST model, a more precise meaning is needed: a credential is a structure binding an identity, via an identifier, to at least one authenticator. An authenticator is the means used to prove possession or control of an authentication factor. [NIST SP 800-63B-4 — Glossary](https://pages.nist.gov/800-63-4/sp800-63b/glossary/)

| Object | Role in a security key registration example |
| --- | --- |
| Identity evidence or verification info | Information verified to establish Lan is eligible to receive an account per process |
| Subscriber account | Identity service record used to manage Lan, related attributes, and registered methods |
| Authenticator | Means Lan uses to prove ability to use the security key |
| Credential binding info | Authoritative record linking the account to accepted authentication methods |
| Authenticator output | Output generated for an authentication transaction, such as a signed response to a challenge |
| Application session | Context the application establishes and maintains after accepting an authentication result |

The rows in the table are distinct objects. An ID document photo does not automatically become a login method. A user identifier is not proof they control an authenticator. An application session is also not the entire CSP credential record.

### A CSP does not necessarily hold the secrets of every authenticator

In an example using an asymmetric key pair managed by a device, the private key may reside inside the authenticator; the verifier uses the public key and corresponding registration data. “CSP manages credentials” should not be understood as “CSP must store a copy of every user’s private key”.

Different authenticator types have different storage needs. Designs must determine which data is secret, which data is for verification, and who may read or use it. A single storage model cannot be applied to every method.

## 3. How do CSP, verifier, IdP, and RP differ?

The roles below describe logical responsibilities. One product may fulfill multiple responsibilities or divide them across multiple components.

| Role | Core question in an illustrative architecture |
| --- | --- |
| CSP | Which accounts have been established, which authenticators are validly bound, and what is their status? |
| Verifier | Is the person logging in proving control of a valid authenticator for the account? |
| Identity Provider — IdP | In federation, what authentication result and information are provided to the application via assertion? |
| Relying Party — RP | Does the application accept the result, identify the principal, and establish access per its policy? |
| Business authorization component | Is that principal permitted to perform the action on the specific resource? |

In federation, the CSP manages accounts and related info, while the IdP bridges to the RP via assertions. Separating roles does not require them to be different providers. [NIST SP 800-63C-4 — Roles](https://pages.nist.gov/800-63-4/sp800-63c/Federation/#roles)

### Two illustrative layouts

**In a small application:** the same backend may manage accounts, register authentication methods, check logins, and provide business features. The roles still must be distinguished to know which part handles lost keys, which checks logins, and which protects invoices.

**In a federated architecture:** an organization operates an identity service combining CSP, verifier, and IdP. The invoice application acts as RP, receiving results per protocol and applying permissions on its data.

```mermaid
flowchart LR
    Person["User"] -->|"Enroll, register, replace methods"| CSP["CSP role"]
    CSP --> Account["Account and authenticator bindings"]
    Person -->|"Prove control"| Verifier["Verifier role"]
    Verifier -->|"Check status and binding"| Account
    Verifier --> IdP["IdP role in federation"]
    IdP -->|"Protocol assertion"| RP["Application: RP"]
    RP --> Policy["Resource authorization"]
```

The diagram depicts responsibility division in a typical architecture, not all messages of a protocol. In particular, do not infer that every authentication must make a synchronous network call to a separate CSP server.

### A CSP is not implicitly the place that grants all permissions

In the invoice example, the CSP can manage Lan’s account and login means. Permission to read company A’s invoices or approve a specific monetary amount still depends on memberships, roles, attributes, and business rules.

If the same product manages both identities and roles, the two operation types must still be separated. Registering an additional security key should not automatically make Lan an invoice approver. Revoking the accountant role also does not necessarily mean deleting Lan’s entire identity account.

## 4. Enrollment: from applicant to managed account

### 4.1. Identity proofing differs from login authentication

Identity proofing verifies a claimed identity according to the chosen process. Login authentication later verifies control over bound authenticators. The two processes answer different questions. NIST SP 800-63A-4 focuses on proofing and enrollment. [NIST SP 800-63A-4 — Identity Proofing and Enrollment](https://csrc.nist.gov/pubs/sp/800/63/A/4/final)

In company A’s example, HR data and enrollment procedures can serve as the basis to create employee accounts. If an application only confirms the registrant controls an email inbox, that result should not be described as having fully verified all employee details or business authority.

Not every service needs to collect the same types of personal evidence. Needs and assurance levels must be determined before selecting a process; do not assume every account must submit identity documents or biometric data.

### 4.2. An illustrative enrollment flow

1. Lan starts the process through an accepted channel, such as an invitation or employee portal.
2. The system determines enrollment eligibility, information to verify, and processing outcome.
3. The identity service creates a subscriber account or attaches the workflow to the appropriate account per anti-duplication policy.
4. An authenticator is registered and bound via a valid transaction.
5. The system finalizes state, logs the event, and provides needed info to the user.

This is an example of responsibility breakdown, not a complete checklist to claim compliance with a specific assurance level. Choices regarding evidence, exceptions, and checks must be determined by deployment context.

### 4.3. Unproofed accounts must be understood properly

A service may support accounts that have not undergone identity proofing, such as pseudonymous identities, and must clearly record that characteristic. An account profile does not prove real-world identity merely because it has name or date-of-birth fields. [NIST SP 800-63A-4 — Subscriber Accounts](https://pages.nist.gov/800-63-4/sp800-63a/accounts/)

For example, a display name “Lan — Chief Financial Officer” entered by the user cannot be used as evidence to grant invoice approval permissions. The source and verification process of attributes matter more than how a data field is displayed.

## 5. Authenticator binding is a security operation

**Authenticator binding** establishes the relationship between a specific authenticator and a subscriber account. An authenticator may be issued by the CSP or user-supplied and accepted by the CSP; therefore, binding should not be equated with the CSP manufacturing or issuing a device. [NIST SP 800-63B-4 — Authenticator Binding](https://pages.nist.gov/800-63-4/sp800-63b/events/#authenticator-binding)

### 5.1. Three things to prove in an add-key example

Suppose Lan is adding a new security key. The design needs to clarify:

- **Authority to operate:** does this transaction have sufficient basis to add a method to Lan’s exact account?
- **Control of the method:** does the acting party prove ability to use the new method per protocol?
- **Accurate binding:** is the verification result bound to the exact account and initiated transaction?

A transaction requiring only entering `userId` and uploading a public key lacks a basis for who is authorized to register. Conversely, merely having a login session does not replace all checks for the new method.

### 5.2. Pseudocode on separation of responsibilities

```text
function bindNewAuthenticator(request):
    actor = requireVerifiedPrincipal(request)
    account = loadSubscriberAccount(actor.accountId)
    require(account.canManageAuthenticators)

    transaction = requireBoundRegistrationTransaction(request, account.id)
    requireRegistrationAuthorization(account, actor, transaction)

    result = authenticatorLibrary.verifyRegistration(
        request.registrationResponse,
        transaction.expectedContext
    )
    requireAuthenticatorAcceptedByPolicy(result, account)

    binding = persistVerifiedBinding(account.id, result)
    completeTransactionOnce(transaction)
    recordAuthenticatorChange(actor, account.id, binding.id)
    scheduleIndependentNotification(account.id, binding.id)

    return permittedBindingMetadata(binding)
```

This is an illustrative model, not protocol implementation code or complete NIST criteria. Transaction completion and binding persistence must avoid partial states or unauthorized reuse. Do not hand-roll cryptographic verification solely from pseudocode.

The key point is that the target account is determined from a verified context or explicit administrative authority, not by trusting an account ID chosen by the client. If an administrator operates for someone else, actor and target account must be distinguished in permissions and logs.

## 6. What data does a CSP need to manage?

The model below separates data responsibilities; it does not require mapping directly into exact physical tables:

| Data group | Example in illustrative architecture | Purpose |
| --- | --- | --- |
| Subscriber account | Internal identifier, status, creation timestamp | Reference the right account across its lifecycle |
| Enrollment outcome | Completed procedure, confirming source, evidence reference when needed | Understand trust level and identity governance basis |
| Managed attributes | Verified information, update source, shareable level | Provide appropriate data to permitted parties |
| Authenticator bindings | Account, method identifier, type, and status | Determine which methods are still recognized |
| Verification data or related secrets | Public key or protected data per method type | Support authentication per the exact mechanism |
| Lifecycle events | Registration, replacement, loss report, revocation, recovery | Trace changes to account control |
| Contact and incident support info | Channels confirmed per process | Notifications and appropriate recovery support |

Two design extremes should be avoided: storing all received data “for later”, or keeping only method names without required status and change history. An appropriate design must suffice for verification and accountability while minimizing stored personal data and secrets.

### Illustrative data without secrets

```text
SubscriberAccount
    accountId: subscriber-482
    status: ACTIVE
    identityRecord: enrollment outcome reference

AuthenticatorBinding
    bindingId: binding-91
    accountId: subscriber-482
    type: PUBLIC_KEY_AUTHENTICATOR
    status: ACTIVE
    verificationDataRef: verification data reference
    boundAt: registration timestamp

AuthenticatorEvent
    actorId: subscriber-482
    targetBinding: binding-91
    eventType: BOUND
    transactionRef: verified transaction reference
```

Field names and statuses in the example are purely explanatory. Not every system uses the same storage type or credential representation. Normal APIs should return only necessary metadata, never private keys or directly usable recovery data.

## 7. Role of the CSP during a login

When Lan logs in, the verifier checks evidence from the authenticator and needs a basis regarding binding to an active account. The CSP provides or manages this foundational information; implementation may use local data or a separate component. [NIST SP 800-63-4 — Authentication Process](https://pages.nist.gov/800-63-4/sp800-63/model/#authentication-process)

In company A’s illustrative architecture:

1. Lan starts accessing the invoice application.
2. The authentication service issues a transaction suitable for the registered method.
3. Lan’s authenticator generates a response for the transaction.
4. The verifier checks the response, status, and relevant binding.
5. If federation is used, the IdP role issues results per trust relationship with the application.
6. The application verifies the result, identifies the principal, and applies permissions on invoices.

CSP, verifier, and IdP may reside in the same identity service. The steps above are separated to clarify responsibilities, not to assert a separate network call must occur for each step.

### A wrong binding can make accurate authentication dangerous

If an attacker’s key was wrongly bound to Lan’s account, a valid response from that key can pass cryptographic checks. The verifier cannot fix an enrollment mistake simply by checking signatures more carefully.

Conversely, a correct binding is also insufficient if the verifier accepts invalid responses or skips protocol conditions. Trust must be maintained from enrollment and method registration through authentication and result usage.

## 8. Managing the authenticator lifecycle

Initial registration only starts the lifecycle. Authentication management must also address replacement, loss, damage, suspected compromise, expiration, and method revocation. This is part of the authenticator management scope in NIST SP 800-63B-4. [NIST SP 800-63B-4 — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html)

The following table shows design scenarios for the illustrative system, not an exhaustive list of standard requirements:

| Event | Questions the system needs to answer |
| --- | --- |
| Add method | Who is allowed to add, to which account, and is the transaction bound? |
| Replace old method | Does the new method work yet, and until when is the old method still accepted? |
| Report lost or suspected compromise | Which bindings are affected, how must usability be stopped, and how is existing access handled? |
| Expiration per applied mechanism | Is replacement registration, data re-verification, or binding termination needed? |
| Close account | Which methods and sessions remain valid, and which data must be retained or deleted per policy? |

### 8.1. Method status and account status

Lan has two login methods. If one method is lost, the account may still be usable through the remaining method per policy. This differs from a scenario where the account is confirmed compromised and broader access must be stopped.

An illustrative binding state model:

```mermaid
stateDiagram-v2
    [*] --> Pending: Start registration
    Pending --> Active: Complete verification and save binding
    Pending --> Cancelled: Cancelled or invalid transaction
    Active --> Revoked: Reported lost, suspected compromise, or revoked
    Active --> Expired: Expired per applied mechanism
```

Not every type of authenticator has a fixed lifetime or uses these exact states. What must be preserved is that the system knows which methods are currently accepted and does not inadvertently reactivate a revoked binding.

### 8.2. Revoking a method does not automatically end all sessions

Suppose Lan reports a lost key after logging into several applications. Stopping acceptance of the key for new authentications is one part of handling; already-created sessions, tokens, and jobs may still have their own lifecycles.

The architecture needs to define how events propagate to verifiers, IdPs, and applications, how long status is cached, and which sessions must terminate. Changing one status in the CSP database should not be treated as proof that every access path was blocked immediately.

Similarly, employee departure may require terminating memberships or target application accounts, even if an authenticator remains valid for other services. Revocation of identity, methods, and business permissions must coordinate within the right scope.

## 9. Account recovery differs from regular login

Recovery handles scenarios where a user no longer controls enough authenticators to authenticate at the required level. Recovery methods and requirements depend on account profile and applied policy; it cannot be designed merely as a skip-authentication button. NIST also distinguishes recovery from changing a password when the user can still authenticate with another method. [NIST SP 800-63B-4 — Account Recovery](https://pages.nist.gov/800-63-4/sp800-63b/events/#account-recovery)

### Illustrative scenario

Lan loses all methods currently used to log in per organizational requirements. Support receives a request “please remove MFA”. If relying solely on the caller knowing a name, email, or employee ID, an attacker could gain permission to register a new method.

Procedures must define accepted recovery evidence, who has authority to process, how to match against existing accounts, and how to detect anomalous requests. Do not create a new account with the same email and transfer all permissions to it without a linking basis.

An illustrative design splits responsibilities into:

- Receiving the request and identifying the target account via a protected process.
- Checking defined recovery conditions, handling exceptions through explicit authority.
- Registering a replacement method via a valid transaction once eligible.
- Handling affected methods, sessions, and permissions per investigation findings and policy.
- Logging the event and sending necessary notifications so the account owner can detect unauthorized changes.

These steps show work decomposition; they do not by themselves form a recovery method achieving a specific assurance level. You should not assume “a support agent is involved” means protection is automatically higher than an automated process.

## 10. Three assurance facets should not be merged into one

In NIST guidance, **IAL** relates to identity proofing, **AAL** relates to authentication, and **FAL** relates to protecting federation. They describe different facets of the trust chain. [NIST SP 800-63-4 — Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63.html#assurance-levels)

| Perspective | Question to analyze an illustrative system |
| --- | --- |
| Established identity | What basis shows this account is tied to the claimed person under the required process? |
| Current authentication | How does the acting person prove control over the bound method? |
| Passing results to applications | How does the application verify the source, intended recipient, and linked transaction? |

For example, Lan has a security key with strong verification mechanisms, yet the key was registered to the wrong account. Improving the authentication protocol does not fix the initial binding error.

In another scenario, both account and method are right, yet the application accepts a login result sent for the wrong recipient. The problem lies in how results are accepted across system boundaries.

You should not self-declare an AAL, IAL, or FAL level merely because a product has MFA, public keys, or a certain token type. Meeting a specific level requires evaluating all conditions of the corresponding process. In this lesson, those labels help analyze responsibilities, not serve as certification claims for the example architecture.

## 11. CSP in the broader IAM picture

### 11.1. MFA and method selection

The CSP manages bound methods and necessary metadata about them. Login configuration and verifiers must use them according to policy. The number of registered methods does not equal the number of factors actually used in one authentication.

For example, Lan registers two methods yet uses only one single-factor method to log in. That login cannot be recorded as MFA merely because the profile has two method rows.

### 11.2. SSO, federation, and OAuth/OIDC

An identity service can combine roles to provide SSO. In a typical OIDC integration, the IdP role supplies login results to applications; the CSP supports the underlying account and method foundation. OAuth addresses resource access authorization, while OIDC provides an identity layer on top of OAuth.

If every component is called a CSP, the implementation team may not know who is responsible for verifying tokens at the application, who manages sessions, and who handles revocation. Responsibilities must be described by actual behavior, even if they reside in one product.

### 11.3. RBAC, ABAC, and least privilege

After authentication, the application still needs to check roles, memberships, attributes, and resources. The CSP confirming or managing an attribute does not implicitly give that attribute authority to control every policy.

For example, a user-editable department attribute should not become a path to self-grant administrative roles. An authoritative source for display names does not necessarily have authority over invoice approval limits.

### 11.4. Provisioning and workload identities

Creating accounts at target applications, synchronizing memberships, and granting permissions are related access lifecycle responsibilities, yet are not identical to registering authenticators. A successful account sync does not prove all authenticators are properly managed, and vice versa.

The CSP model presented here focuses on human identities. Workloads also need mechanisms to bind evidence to the right technical subject, with an owner and revocation lifecycle; do not assume every service storing API keys is a CSP under the full model above.

## 12. Protecting credential administration paths

APIs or interfaces for adding, replacing, and revoking methods can alter who controls an account. They must be treated as sensitive functions.

| Risk in example system | Control point to clarify |
| --- | --- |
| User passes arbitrary target account when registering a key | Bind target account to verified principal or administrative authority |
| Registration response is reused for another transaction | Verify context and complete transaction with anti-replay controls |
| Compromised session is used to add a new method | Additional authentication policy and conditions for sensitive changes |
| Support staff replaces method out of scope | Restricted administrative permissions, separating actor and target, controlled exception process |
| Deleting the last method locks the user out | Explicit handling of termination conditions, replacement, or transition to recovery |
| Revocation saved yet verifier uses stale cache | Define effective timing, invalidate caches, and verify access paths |
| Profiles or logs leak secrets | Restrict returned data, read permissions, and logged fields |

The points above are architectural analysis for the example. A good authentication library does not protect administrative APIs if those APIs skip permissions or allow changing the target account via parameters.

In particular, permission to manage other people’s credentials can become account takeover capability. Someone only permitted to view profiles should not implicitly be allowed to reset privileged users’ methods. Emergency operations, if any, need accountable owners and traceability.

## 13. Auditing and data protection

Important events must be linkable: under which process an account was enrolled, when a method was registered, who made changes, and when usability ended.

Example of an administrative event:

```text
actor: support-agent-19
target_account: subscriber-482
target_binding: binding-91
action: authenticator.revoke
reason: reported_loss
result: SUCCESS
transaction_ref: reference to approved workflow
```

The example excludes private keys, tokens, or recovery codes. Acting actor and target account are separate fields to avoid misattributing support actions to the user themselves.

Logs should reflect accurate outcomes: receiving a revocation request, saving the change, and verifying effective enforcement may be distinct events. A log saying “request received” is insufficient to prove the method is rejected everywhere.

A CSP may also hold sensitive personal data. Who may read it, intended use, sharing scope, and data retention or deletion upon account closure must be determined. Maintaining subscriber accounts and handling information after closing accounts are responsibilities addressed by NIST in account management. [NIST SP 800-63A-4 — Subscriber Account Management](https://pages.nist.gov/800-63-4/sp800-63a/accounts/)

Do not assume the invoice application needs a copy of the entire proofing dossier. If only an identifier and an approved set of attributes are needed, sharing can be limited to that level by design.

## 14. Comprehensive example: registering, using, and losing a method

Company A uses an identity service combining CSP, verifier, and IdP roles. The invoice application is an RP and manages business permissions separately.

1. **Enrolling Lan:** a workflow establishes the account per company-accepted sources and conditions. Membership in company A is managed according to Lan’s duties.
2. **Registering method:** Lan completes a transaction binding a security key to the account. The service records status and events, without binding an arbitrary key to a client-declared account ID.
3. **Logging in:** verifier checks evidence from the method; IdP delivers results to the application per protocol; application verifies and establishes a session.
4. **Reading invoices:** API checks read permission and the company owning the invoice. Login result does not allow Lan to read another company’s invoices.
5. **Reporting lost key:** service processes affected bindings. Related sessions and access artifacts are reviewed per incident policy, rather than assuming all ended.
6. **Registering replacement or recovery:** system uses the workflow matching Lan’s remaining authentication capabilities, recording actor, target account, and outcome.
7. **Transferring duties:** invoice permissions change per business needs; this does not automatically invalidate all of Lan’s authenticators across all services.

In each step, the question “which account is this method validly bound to?” belongs to the CSP’s core responsibility. “What does this login prove?” belongs to the verifier and authentication flow. “What may be done with the invoice?” belongs to the application’s policy and enforcement points.

## 15. Questions when defining the CSP role

When examining a system, look for concrete answers:

- Who enrolls and creates subscriber accounts; which source confirms each piece of identity info?
- Who can register, replace, or revoke authenticators, and how is that bound to the account?
- Where does the verifier obtain binding and status info; what is the designed update latency?
- When losing a method, how can the user still authenticate; when must it switch to recovery?
- How does revoking a method affect sessions, tokens, and target application accounts?
- Which attributes do CSP, IdP, and RP share; which party remains responsible for resource permission checks?
- Can actor, target account, executed changes, and actual effective state be traced without exposing secrets?

Answering these questions places the CSP in its proper position in IAM: protecting the account foundation and authenticator bindings, coordinated with authentication, federation, access lifecycle, and business authorization.
