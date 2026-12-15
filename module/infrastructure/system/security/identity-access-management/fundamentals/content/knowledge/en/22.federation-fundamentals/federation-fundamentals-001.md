# What is Identity Federation?

## 1. Concept and the Problem to Solve

**Identity federation** is a model in which a system accepts identity information or authentication results issued by another party, based on an established trust relationship and specific verification rules.

Instead of each application collecting and verifying user passwords on its own, the application can delegate authentication to a trusted identity provider. Afterward, the application verifies the received evidence, identifies the user, and applies its own access policies.

For example, the company An Phu uses an enterprise identity provider for employee sign-in. The company subscribes to an additional task management service. This service is configured to accept users from An Phu's identity provider.

When Mai opens the task management service:

- The service does not need to ask Mai to provide her corporate password to the service itself.
- Mai authenticates at the identity provider, or uses an existing session there if policy allows.
- The service receives the result according to the integrated protocol and verifies that result.
- The service maps Mai to the appropriate account and decides what Mai is allowed to do.

The core point is not "logging in with a single button," but **one party relying on verifiable statements made by another party about an identity within a defined scope of trust**.

Federation can take place between two organizations, such as partners accessing a collaboration portal, or between systems with separate administrative boundaries within the same organization. Two different companies are not required to have federation.

## 2. Components in the Model

| Component | Role |
| --- | --- |
| Subject | The user or identity being identified |
| Identity Provider — IdP | Manages authentication and issues identity information according to the protocol |
| Service Provider — SP or Relying Party — RP | The application relying on information provided by the issuing party |
| User agent | Typically a browser supporting redirect steps in the user sign-in flow |
| Assertion/token or protocol result | Message used to convey evidence and information according to protocol rules |
| Trust configuration | Defines which party is accepted, which keys are used for verification, the intended recipient, and related conditions |
| Application policy | Rules for identity mapping, session creation, and granting resource access |

The term SP is commonly encountered in SAML; RP is commonly encountered in OpenID Connect. These are corresponding roles in different contexts, which does not mean the message structures or verification methods of the two protocols are the same.

One product can play multiple roles. For example, an identity broker can receive identities from an upstream IdP and then issue results to downstream applications. In that case, each trust relationship must be understood individually, rather than looking only at the product name.

### 2.1. IdP Authentication Does Not Mean the IdP Decides All Permissions

An IdP can state that a subject has been authenticated and provide agreed-upon attributes. The application still must evaluate:

- Is this issuer accepted for this application or tenant?
- Is the subject linked to a valid account?
- Is that account allowed to use the application?
- Which resources may the subject act on, and with what permissions?

A valid authentication result does not automatically grant administrative privileges or permission to read all data.

### 2.2. Authentication Differs from Real-World Identity Proofing

If an IdP successfully authenticates an account, that proves the result within the scope of the IdP's authentication mechanisms and policies. It does not automatically prove that every profile attribute is a real-world verified fact.

The application needs to understand the origin and assurance level of the attributes. A self-edited display name does not carry the same meaning as an organization-controlled attribute.

## 3. How Is a Trust Relationship Established?

Federation requires a technical and governance agreement: which statements the receiving party accepts from which issuing party, and under what conditions.

That relationship can be viewed as four layers:

| Layer | Question to Answer |
| --- | --- |
| Issuer identification | Who is permitted to issue information that this application accepts? |
| Message verification | Which keys, algorithms, and protocol mechanisms are used to verify? |
| Scope of use | Which application is the message intended for, when is it valid, and which transaction is it bound to? |
| Meaning and policy | How are attributes interpreted, which account do they map to, and what permissions are granted? |

Public keys help the application verify the signature of the corresponding issuer. However, a message with a valid signature from an arbitrary party does not automatically become a trusted message for the application.

The application must start from an approved trust configuration. It should not take an issuer address or key location provided by an unverified message and treat that party as trusted on its own.

Configuration data typically relates to:

- The issuer ID and the application ID.
- Protocol endpoints and registered response-receiving addresses.
- Signature verification keys or metadata containing key information via a managed mechanism.
- Valid recipients and time conditions.
- Subject identification rules and permitted claims.
- Authentication context conditions when the application has specific requirements.

Specific formats and fields depend on the protocol. An introductory article on federation does not replace the full implementation and validation rules of SAML or OIDC.

### 3.1. Trust Is Scoped and Not Automatically Transitive

If application A trusts company B's IdP, that does not mean A must trust every IdP that B has integrated with, or every attribute self-declared by B's users.

Similarly, a result issued for application A should not be accepted by application C merely because both know the IdP's key. The right issuer is one condition; the right recipient and intended purpose are separate conditions.

In a multi-tenant system, accepting the right IdP must also be bound to the right tenant. An account from one integrated organization does not automatically have the right to enter another organization's data on the same platform.

## 4. A Federated Sign-In Flow

The diagram below illustrates the flow at a conceptual level. A "protocol result" may be an assertion or a response requiring further processing; not every protocol sends the same type of token directly through the browser.

```mermaid
sequenceDiagram
    actor U as Mai
    participant B as Browser
    participant A as Application / SP / RP
    participant I as Trusted IdP
    U->>B: Open application
    B->>A: Request access
    A-->>B: Start sign-in transaction, redirect to IdP
    B->>I: Perform authentication request
    I->>I: Authenticate or evaluate existing session
    I-->>B: Protocol result for the application
    B->>A: Deliver result to configured receiving endpoint
    A->>A: Process protocol, verify evidence and transaction
    A->>A: Map identity, check permissions, create session
    A-->>B: Grant access within permitted scope
```

The process can be broken down into steps:

1. **The application receives an access request.** If there is no suitable application session yet, the application initiates a sign-in transaction.
2. **The application selects an allowed IdP.** Selection may be based on the tenant, enterprise configuration, or an organization-picker step. A user-entered email address may assist in locating an IdP, but does not establish a trust relationship on its own.
3. **The IdP evaluates the authentication request.** The IdP may require a password, MFA, or another mechanism; it may also use an existing session if protocol and policy conditions are met.
4. **The IdP issues the result for the application.** The result must be processed according to the proper protocol and transaction context.
5. **The application verifies the result.** In some flows, the application must also exchange a code over a server-side channel before obtaining identity information to verify.
6. **The application finds or creates an account link.** This must follow identification rules and account creation policies.
7. **The application applies authorization.** Successful authentication can still lead to access denial if the user has not been granted permissions.
8. **The application manages its own session.** Session lifetime and termination behavior must be defined, rather than assumed to match the IdP session.

The user does not necessarily re-enter a password at step 3 every time. However, avoiding password re-entry must be driven by a valid session and policy, not by the application skipping evidence verification.

## 5. What Do Assertion, Token, and Claim Mean?

A **claim** is a statement about a subject or related context. For example, an issuer may provide a subject identifier, authentication timestamp, or organizational attribute as agreed.

**Assertion** and **token** are ways of packaging information in specific protocols. These two terms should not be used to infer that all messages share the same structure, purpose, or interchangeability.

Concepts that typically need to be understood include:

| Concept | General Meaning |
| --- | --- |
| Issuer | Party issuing the information |
| Subject | The subject the information is about |
| Audience | The intended recipient or target consumer |
| Validity period | Time window or temporal conditions during which acceptance is permitted |
| Authentication context | Information about the authentication event or method, when provided by the protocol |
| Transaction binding | Data supporting the binding of a result to the corresponding sign-in transaction |
| Signature | Supports verification of the issuing source and integrity according to the mechanism used |

Field names and interpretation rules must follow the protocol. For example, one must not take an OIDC field name and assume it exists with the same rules inside a SAML assertion.

### 5.1. Signing Is Not Encryption

A signed message can usually still be read by any party that sees its contents. A signature does not conceal data on its own.

Encryption protects confidentiality within the scope of the encryption mechanism used. TLS protects data in transit, but does not automatically turn every token stored in a browser or log into a safe secret.

Therefore, released attributes should be minimized, and raw assertions, tokens, or codes used in transactions should be kept out of routine logs. A still-valid token may carry access value; logs must not become a distribution vector for it.

### 5.2. Decoding Content Does Not Mean Verified

Being able to read token fields or parse XML does not prove the content can be trusted. Verification must take place before using the content for identification or granting permissions.

Conceptually, the application must verify the right issuer, the right protection mechanism, the right recipient, time conditions, and transaction bindings according to the flow used. Replay prevention and transaction-mismatch checks must also follow the protocol, rather than checking only the signature.

## 6. Identifying the Same Person Across System Boundaries

An IdP refers to a subject within its own identifier space; the application needs to map that subject to an internal account.

For OIDC, the `issuer + subject` pair is a key basis for identifying a subject in the context of the issuer. A standalone subject value should not be used while ignoring the issuer.

In SAML, identifier semantics depend on the identifier type and the agreement between parties. A transient identifier should not be used as a persistent account key without appropriate design.

Illustrative example:

```text
Issuer: An Phu's IdP
Subject identifier at IdP: user-7391
                    |
                    v
Managed account link
                    |
                    v
User ID at application: app-user-208
```

The application does not need to use the same internal ID as the IdP. What must be preserved is a correct and stable link by design, even when display names or email addresses change.

### 6.1. Why Not Link Automatically Using Email Alone?

Emails can be changed, reassigned, or appear across multiple identity sources. The level of control over email and the meaning of a "verified" attribute also depend on the issuer and policy.

Suppose Mai already has a privileged account in the application using her corporate email. Another identity source sending the same email string does not mean a user signing in from that source is authorized to take over Mai's privileged account.

Account linking requires a process that ensures both the identity being linked and the authority of the party performing the link. Do not turn a matching attribute into proof of account ownership.

### 6.2. Attributes Used for Authorization Must Have a Managed Source

An application may map a group or department claim to internal permissions, but must determine:

- Which party has authority to assert that attribute.
- Whether the attribute is managed or user-editable.
- Which values are accepted for the tenant and application.
- Which internal permissions correspond to it, and with what scope.
- How existing permissions and sessions are updated when the attribute changes.

Trusting an IdP to authenticate users does not automatically mean allowing that IdP to grant arbitrary internal roles. A claim containing "admin" only has authorization value if corresponding trust and mapping rules exist.

## 7. How Are Federation, SSO, and Account Synchronization Different?

These concepts often appear together, yet solve different problems.

| Concept | Primary Goal | What It Does Not Guarantee on Its Own |
| --- | --- | --- |
| Federation | Allow a system to rely on identity information from a trusted party | Does not automatically provision accounts, assign permissions, or revoke all sessions |
| Single Sign-On — SSO | Reduce repeated user authentication across multiple applications | Does not necessarily involve multiple organizations or a specific federation model |
| Provisioning | Create and update accounts and permissions from an authoritative source | Is not evidence that the user was just authenticated |
| Password synchronization | Synchronize or maintain passwords across systems | Does not turn local sign-in into identity federation |
| Authorization | Decide which actions are permitted on which resources | Does not replace identity verification |

Federation is often the foundation for implementing SSO: after establishing an IdP session, a user can sign in to a second application without repeating the entire authentication interaction. However, the second application must still execute the protocol and verify the result intended for it.

There are also SSO solutions within a single administrative domain that do not require the same federation model as an external SaaS. Therefore, "has SSO" and "has federation" are not synonymous statements in every architecture.

Using the same password across multiple applications is not sufficient to demonstrate federation. If each application still directly receives and checks the password, the credential-handling boundary differs from relying on an IdP.

### 7.1. Federation Does Not Require Eliminating All Application Accounts

An application typically still needs an internal account to attach data, permissions, preferences, and activity logs. Federation changes how identity is proven at sign-in; it does not make user objects inside the application disappear.

An application may also retain local sign-in mechanisms for certain cases. Those paths must be managed separately so they do not create a bypass around enterprise controls.

## 8. Where SAML, OIDC, OAuth, and SCIM Fit

A foundational overview can be described as follows:

| Technology/Protocol | Relation to the Problem |
| --- | --- |
| SAML | Can use assertions to convey authentication and attribute information between IdP and SP in identity federation flows |
| OpenID Connect — OIDC | Provides an identity layer on top of OAuth 2.0, enabling an RP to receive information about user authentication |
| OAuth 2.0 | Authorization framework for accessing resources; not a complete user authentication protocol on its own |
| SCIM | Supports managing identity resources such as accounts and groups; belongs to the provisioning problem |

In an OIDC flow using an authorization code, the response to the application may contain a code. The application processes the code according to the protocol via the appropriate endpoint to obtain the required result. A code is not an ID Token that can be read directly to identify a user.

An **ID Token** serves the RP in the OIDC authentication context. An **access token** serves resource server access according to its scopes and mechanisms. An ID Token must not be sent as an access token to an API just because both may appear in the same transaction.

Conversely, the existence of an access token does not on its own give an application all the information needed to conclude who just signed in, how, and in which transaction. Roles and token types must be used for their intended purposes.

A deployment can simultaneously use OIDC or SAML for sign-in, SCIM for account provisioning, and a separate authorization mechanism inside the application. There is no need to force one protocol to solve the entire IAM lifecycle.

## 9. Provisioning and Permission Lifecycle in a Federated Environment

### 9.1. Pre-Created Accounts and Accounts Created at Sign-In

There are two common models:

- **Pre-created:** accounts and required attributes are provisioned into the application before the user signs in.
- **Just-in-time account creation:** the application creates an account upon the first federated sign-in if policy allows.

Creating accounts at sign-in does not mean accepting everyone from every IdP. The application still needs conditions regarding tenant, eligible user groups, trusted attributes, and appropriate default permissions.

If an application pre-creates or creates broad administrative accounts for anyone who signs in successfully, federation may still work properly for authentication, while the authorization provisioning policy is wrong.

The term "JIT" here refers only to creating an account at sign-in time. It does not automatically mean privileged access is activated short-term under a privileged access management model.

### 9.2. When a User Changes Roles or Leaves the Company

If Mai transfers departments, the application might retain the old role if it only receives attribute updates on the next sign-in. In that case, synchronization mechanisms, permission sources, and when the application re-evaluates authorization must be reviewed.

If Mai leaves the company and her IdP account is disabled:

- New authentication through the IdP can be blocked according to the IdP's mechanisms and policies.
- The application account may still exist.
- Open application sessions may still be accepted.
- Previously issued tokens or credentials may have their own lifecycles.
- Local sign-in paths, if any remain, must be handled independently.

Therefore, federation must be paired with deprovisioning, session management, and permission revocation. Disabling an account in one place does not automatically prove that all forms of access at target systems have ended.

### 9.3. IdP Sessions and Application Sessions Are Distinct States

A person can sign out of application A while still having an IdP session. When reopening A, the IdP may authenticate based on the still-valid session, causing the user to appear signed back in without entering a password.

Similarly, signing out of the IdP does not automatically terminate session cookies across all applications. Coordinated sign-out capability depends on the protocol, products, and actual configuration.

Specific goals must be defined: terminating the current session of one application, terminating the IdP session, preventing new sign-ins, or revoking all related permissions. These goals may require different actions.

## 10. Example of Responsibility Split in an Enterprise Integration

An Phu integrates an external task management platform. Both parties agree on the following:

| Item | Illustrative Decision |
| --- | --- |
| Permitted issuer | Enterprise IdP registered for the An Phu tenant |
| User identification | Use protocol subject identifier and managed internal mapping |
| Received attributes | Only defined attributes needed for sign-in and operation |
| Application entry condition | User belongs to an authorized group and has a valid account |
| Authorization | Bounded mapping to application roles; never grant admin privileges by default from any claim |
| Account management | Pre-provisioned or created at sign-in per selected policy |
| Offboarding | Disable authentication source, handle target account, permissions, and sessions per procedure |
| Operations | Monitor errors, manage keys, configuration changes, and incident contacts |

When Mai signs in, the application first processes and verifies the protocol result against the trust configuration. Afterward, the mapping locates account `app-user-208`.

If the account has not been granted access to project workspace X, the application denies access to X even though authentication succeeded. This is a normal authorization outcome, not evidence that federation is broken.

If at the same time someone from a partner tenant signs in validly using a different IdP, the application must preserve tenant boundaries. The existence of two valid links does not allow mixing accounts or data between the two organizations.

### 10.1. Conceptual Data Example

```text
Verified authentication result:
    issuer          = Configured An Phu IdP
    subject         = user-7391
    recipient       = task management application
    transaction     = valid pending sign-in transaction

Internal mapping:
    An Phu IdP + user-7391 -> app-user-208

Application permissions:
    app-user-208 -> member of project A, view and update tasks permission
    app-user-208 -> no tenant administrator permission
```

This is a representation to understand the model, not a valid token, not a protocol schema, and not a substitute for a verification library.

## 11. Benefits, Limitations, and Operational Responsibilities

### 11.1. Benefits

Federation can reduce the number of places directly handling user credentials. Enterprise authentication policies can be enforced at the IdP, while external applications consume appropriate results instead of collecting corporate passwords.

Integration can also support SSO experiences and partner collaboration without forcing every application to maintain a separate set of passwords for the same users.

However, benefits regarding MFA or assurance levels are only meaningful when policies and authentication context genuinely satisfy the application's requirements. One cannot infer "has MFA" simply from using federation.

### 11.2. Dependencies and Blast Radius

The IdP can become a critical component for many applications. If the IdP suffers an outage, new sign-ins may fail; whether existing application sessions continue operating depends on the design.

If an issuer is compromised or a trust configuration is altered without authorization, many applications may be impacted. IdP administrative privileges, integration modification rights, signing keys, and authorization mappings must be managed as sensitive capabilities.

Integration errors must not be resolved by bypassing signature, recipient, or issuer checks. Connectivity loss or key errors must be diagnosed as operational issues, not turned into a mode that accepts all results.

### 11.3. Signing Keys and Configuration Changes

An issuer may rotate signing keys. The receiving party needs a trust update mechanism, with an appropriate transition process and key acceptance window.

Signing keys used for federation messages and certificates protecting TLS connections serve different roles. A website having a valid TLS certificate does not prove that any token from it is permitted to be accepted by the application.

When handling key incidents, the scope of impact and how to revoke trust procedurally must be assessed. Simply fetching a new key from a URL appearing inside an untrusted message can introduce a spoofed issuer into the trust model.

### 11.4. Monitoring and Data Protection

Logs should help distinguish:

- Authentication failure at the IdP.
- Invalid response or response not bound to the right transaction.
- Failure to map an account.
- Account ineligible to use the application.
- Successful authentication but lacking permission for the resource.
- Operational errors such as an unreachable endpoint or unsynchronized key configuration.

Log only the data needed for tracing, avoiding storing full tokens, assertions, codes, or sensitive attributes. It is also necessary to define who may view logs and which identity information is shared between parties.

Federation does not require sending the entire user profile to every application. Sharing only what is needed helps limit data exposure and reduce unnecessary coupling between systems.

## 12. Scenarios to Check Understanding

| Scenario | Correct Model-Level Conclusion |
| --- | --- |
| Message is properly signed but from an IdP not trusted by the application | A valid signature alone is insufficient to accept the identity |
| Token has the right issuer but was issued for another application | Must be rejected per the protocol's recipient rules, not reused arbitrarily |
| User authenticates successfully but has no assignment to the application | May not be allowed into the application; authentication and authorization are two decisions |
| Two IdPs send the same email address | Do not automatically conclude the two sign-in sessions belong to the same account |
| IdP sends an admin group, but mapping does not allow that group to grant internal roles | A claim does not automatically create administrative permissions |
| IdP account is disabled, but the application cookie is still valid | Session lifecycle and deprovisioning must be handled; do not look only at IdP status |
| SCIM is in place to create accounts | Not enough to conclude federated sign-in is in place |
| Federated sign-in is in place | Not enough to conclude account synchronization, permission revocation, and system-wide sign-out are in place |

Identity federation enables systems to coordinate around identity while maintaining clear boundaries of responsibility. The issuing party is responsible for the results and information it provides; the receiving party is responsible for verifying within the proper trust scope, mapping to the right account, and deciding appropriate access permissions. Provisioning, session management, and access governance mechanisms complete the lifecycle around that sign-in event.
